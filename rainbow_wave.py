#!/usr/bin/env python3
"""
Continuous RGB rainbow wave animation for TUXEDO per-key keyboard backlight.
Driver: ite_8291  |  Keys: 126 (6 rows × 21 columns)  |  Requires root.

The hardware matrix is 6 rows × 21 columns.  Sysfs index i maps to:
  column = i % 21   (0 = leftmost,  20 = rightmost)
  row    = i // 21  (0 = bottom row, 5 = top/Fn row)

For a left-to-right wave every key in the same column shares one hue, so
the wave appears as smooth vertical colour bands scrolling across the keyboard.

Configuration precedence (lowest → highest):
  1. Hardcoded defaults
  2. /etc/rainbow-wave.conf  (or path given to --config)
  3. CLI flags

Usage: sudo python3 rainbow_wave.py [--config PATH] [--fps N] [--speed S] [--waves W] [--brightness B]
"""

import os, sys, time, signal, argparse, configparser

BASE     = "/sys/class/leds"
NUM_KEYS = 126
NUM_COLS = 21  # physical columns (horizontal positions)

# Pre-built lookup: sector → (r_base, g_base, b_base, r_slope, g_slope, b_slope)
# Each sector covers hue [i/6, (i+1)/6).  Multiplied out so inner loop is pure arithmetic.
_SECTORS = [
    # i  r      g      b      dr     dg     db
    (255,   0,   0,     0,   255,     0),  # 0: red → yellow
    (255, 255,   0,  -255,     0,     0),  # 1: yellow → green
    (  0, 255,   0,     0,     0,   255),  # 2: green → cyan
    (  0, 255, 255,     0,  -255,     0),  # 3: cyan → blue
    (  0,   0, 255,   255,     0,     0),  # 4: blue → magenta
    (255,   0, 255,     0,     0,  -255),  # 5: magenta → red
]

def hue_to_rgb_bytes(h: float, brightness: float) -> bytes:
    """Convert hue [0, 1) at full saturation, scaled by brightness [0, 1], to b'R G B'."""
    h6  = h * 6.0
    sec = int(h6) % 6
    f   = h6 - int(h6)          # fractional part within sector, [0,1)
    r0, g0, b0, dr, dg, db = _SECTORS[sec]
    r = int((r0 + int(dr * f)) * brightness)
    g = int((g0 + int(dg * f)) * brightness)
    b = int((b0 + int(db * f)) * brightness)
    return f"{r} {g} {b}".encode()


DEFAULT_CONFIG = "/etc/rainbow-wave.conf"

# Hardcoded fallback defaults
DEFAULTS = {
    "fps":        24.0,
    "speed":      0.5,
    "waves":      1.5,
    "brightness": 1.0,
}


def load_config(path: str) -> dict:
    """Read an INI config file and return a dict of recognised float values.
    Missing or unreadable files are silently ignored so the service starts
    even when the config file has not been customised yet."""
    cfg = configparser.ConfigParser()
    try:
        cfg.read(path)
    except configparser.Error:
        return {}
    section = "wave"
    result = {}
    if cfg.has_section(section):
        for key in ("fps", "speed", "waves", "brightness"):
            if cfg.has_option(section, key):
                try:
                    result[key] = float(cfg.get(section, key))
                except ValueError:
                    pass
    return result


def parse_args():
    p = argparse.ArgumentParser(description="Left-to-right rainbow wave for TUXEDO keyboard LEDs")
    p.add_argument("--config",     default=DEFAULT_CONFIG,
                   help=f"Path to config file (default: {DEFAULT_CONFIG})")
    p.add_argument("--fps",        type=float, default=None, help="Target frames per second (default: 60)")
    p.add_argument("--speed",      type=float, default=None, help="Hue cycles per second (default: 0.5)")
    p.add_argument("--waves",      type=float, default=None, help="Rainbow cycles visible across keyboard width (default: 1.5)")
    p.add_argument("--brightness", type=float, default=None, help="Brightness from 0.0 (off) to 1.0 (full, default)")
    return p.parse_args()


def main():
    args = parse_args()

    # Merge: hardcoded defaults → config file → CLI flags
    file_cfg = load_config(args.config)
    fps        = args.fps        if args.fps        is not None else file_cfg.get("fps",        DEFAULTS["fps"])
    speed      = args.speed      if args.speed      is not None else file_cfg.get("speed",      DEFAULTS["speed"])
    waves      = args.waves      if args.waves      is not None else file_cfg.get("waves",      DEFAULTS["waves"])
    brightness = args.brightness if args.brightness is not None else file_cfg.get("brightness", DEFAULTS["brightness"])
    brightness = max(0.0, min(1.0, brightness))

    # Build sysfs paths in sorted order (key 0 = rgb:kbd_backlight, 1..125 = rgb:kbd_backlight_N)
    def led_name(i):
        return "rgb:kbd_backlight" if i == 0 else f"rgb:kbd_backlight_{i}"

    def led_path(i, attr="multi_intensity"):
        return f"{BASE}/{led_name(i)}/{attr}"

    buf_path = f"{BASE}/rgb:kbd_backlight/device/controls/buffer_input"

    def open_fds(retry=False):
        """Open (or re-open) all LED file descriptors. Returns (key_fds, buf_fd).
        If retry=True, waits up to 30 s for the driver to re-bind after a reset."""
        deadline = time.monotonic() + (30.0 if retry else 0.0)
        while True:
            try:
                kfds = [os.open(led_path(i), os.O_WRONLY) for i in range(NUM_KEYS)]
                bfd  = os.open(buf_path, os.O_WRONLY)
                return kfds, bfd
            except PermissionError:
                print(f"\nPermission denied. Run as root:\n  sudo python3 {sys.argv[0]}")
                sys.exit(1)
            except (FileNotFoundError, OSError):
                if time.monotonic() < deadline:
                    time.sleep(2.0)
                    continue
                if not retry:
                    import traceback; traceback.print_exc()
                    print("Is the ite_8291 driver loaded?")
                    sys.exit(1)
                raise

    def close_fds(kfds, bfd):
        for fd in kfds:
            try: os.close(fd)
            except OSError: pass
        try: os.close(bfd)
        except OSError: pass

    print(f"Opening {NUM_KEYS} LED file descriptors...", end=" ", flush=True)
    key_fds, buf_fd = open_fds()
    print("done.")

    # Set every LED's hardware brightness to its maximum so the driver's
    # internal multiplier (effective = multi_intensity * brightness / max_brightness)
    # is always 1.0.  Our software --brightness flag scales multi_intensity instead.
    print("Setting hardware brightness to maximum...", end=" ", flush=True)
    for i in range(NUM_KEYS):
        try:
            max_br = int(open(led_path(i, "max_brightness")).read().strip())
            with open(led_path(i, "brightness"), "w") as f:
                f.write(str(max_br))
        except OSError:
            pass
    print("done.")

    def cleanup(sig=None, frame=None):
        print("\nCleaning up...")
        close_fds(key_fds, buf_fd)
        sys.exit(0)

    signal.signal(signal.SIGINT,  cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    frame_dur   = 1.0 / fps
    # Hue offset per physical column (wave spans NUM_COLS columns left→right)
    hue_per_col = waves / NUM_COLS
    # Pre-compute column index for every LED once (column = physical X position)
    led_col     = [i % NUM_COLS for i in range(NUM_KEYS)]
    t0          = time.monotonic()

    print(f"Running left-to-right wave at {fps} FPS  |  speed={speed}  |  waves={waves}  |  brightness={brightness}")
    print("Press Ctrl+C to stop.")

    while True:
        t        = time.monotonic()
        base_hue = (t - t0) * speed  # advances the wave forward in time

        # os.pwrite(fd, data, offset) always writes at offset 0 without
        # changing the fd position — sysfs requires ppos==0 per write.
        try:
            # --- begin atomic frame ---
            os.pwrite(buf_fd, b'1', 0)
            for i in range(NUM_KEYS):
                os.pwrite(key_fds[i], hue_to_rgb_bytes((base_hue - led_col[i] * hue_per_col) % 1.0, brightness), 0)
            os.pwrite(buf_fd, b'0', 0)
            # --- end atomic frame ---
        except OSError as e:
            if e.errno == 19:  # ENODEV — device was reset (e.g. USB suspend/resume)
                print("\nDevice reset detected, waiting for driver to re-bind...", end=" ", flush=True)
                close_fds(key_fds, buf_fd)
                key_fds, buf_fd = open_fds(retry=True)
                t0 = time.monotonic()  # reset animation clock
                print("done.")
                continue
            raise

        elapsed   = time.monotonic() - t
        remaining = frame_dur - elapsed
        if remaining > 0:
            time.sleep(remaining)


if __name__ == "__main__":
    main()

