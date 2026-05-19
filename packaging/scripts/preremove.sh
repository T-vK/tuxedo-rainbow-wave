#!/bin/sh
systemctl stop tuxedo-rainbow-wave.service || true
systemctl disable tuxedo-rainbow-wave.service || true
systemctl daemon-reload || true

