#!/bin/sh
set -e

systemctl daemon-reload
systemctl enable tuxedo-rainbow-wave.service
systemctl start tuxedo-rainbow-wave.service || true

echo "tuxedo-rainbow-wave enabled and started."
echo "Stop or adjust it with:"
echo "  systemctl stop tuxedo-rainbow-wave"
echo "  systemctl disable tuxedo-rainbow-wave"

