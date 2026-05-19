# TUXEDO Per-Key RGB — Rainbow Wave

A smooth left-to-right rainbow wave animation for the per-key RGB backlight on TUXEDO laptops.

---

## Installation

Download the latest package for your distribution from the [Releases](https://github.com/T-vK/tuxedo-rainbow-wave/releases) page and install it:

```bash
# Debian / Ubuntu
sudo dpkg -i tuxedo-rainbow-wave_*.deb

# Fedora / RHEL / openSUSE
sudo rpm -i tuxedo-rainbow-wave_*.rpm

# Arch Linux
sudo pacman -U tuxedo-rainbow-wave_*.pkg.tar.zst

# Alpine Linux
sudo apk add --allow-untrusted tuxedo-rainbow-wave_*.apk
```

The package will automatically enable and start the `tuxedo-rainbow-wave` systemd service. The animation begins at next boot and after every login without any further configuration.

---

## Configuration

All settings live in `/etc/tuxedo-rainbow-wave.conf`. Open it in your preferred editor:

```bash
sudo nano /etc/tuxedo-rainbow-wave.conf
```

Then restart the service to apply changes:

```bash
sudo systemctl restart tuxedo-rainbow-wave
```

### Available settings

| Setting | Default | Description |
|---------|---------|-------------|
| `fps` | `60` | Target animation frame rate |
| `speed` | `0.5` | Wave scroll speed — hue cycles per second |
| `waves` | `1.5` | Number of full rainbow cycles visible across the keyboard width at once |
| `brightness` | `1.0` | Brightness scale from `0.0` (off) to `1.0` (full) |

All lines in the config file are commented out by default (prefixed with `#`). Uncomment and change only the values you want to override.

### Example config

```ini
[wave]
fps        = 60
speed      = 0.8
waves      = 2
brightness = 0.7
```

---

## Service Management

```bash
# Check whether the service is running
sudo systemctl status tuxedo-rainbow-wave

# Stop the animation (until next boot)
sudo systemctl stop tuxedo-rainbow-wave

# Disable the animation permanently (survives reboots)
sudo systemctl disable tuxedo-rainbow-wave

# Re-enable and start it again
sudo systemctl enable --now tuxedo-rainbow-wave
```

---

## Requirements

- A TUXEDO laptop with the `ite_8291` per-key RGB driver loaded (shipped with `tuxedo-drivers`)
- A systemd-based Linux distribution

---

## Credits

The sysfs control mechanism used here is based on the open-source [TUXEDO Control Center](https://github.com/tuxedocomputers/tuxedo-control-center) (specifically its `KeyboardBacklightListener`) and the `ite_8291` driver in [`tuxedo-drivers`](https://github.com/tuxedocomputers/tuxedo-drivers).



