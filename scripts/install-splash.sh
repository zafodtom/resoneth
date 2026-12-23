#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 && $# == 2 && $1 == --sokar ]] || { echo "Usage: sudo bash scripts/install-splash.sh --sokar IMAGE.png"; exit 1; }
[[ $(hostname | tr '[:upper:]' '[:lower:]') == sokar ]] || exit 1
[[ $(cat /sys/class/graphics/fb0/virtual_size) == 800,480 ]] || exit 1
[[ -f "$2" ]] || exit 1
python3 - "$2" <<'PY'
import struct, sys
with open(sys.argv[1], "rb") as f:
    header = f.read(24)
if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR" or struct.unpack(">II", header[16:24]) != (800,480):
    raise SystemExit("Expected 800x480 PNG")
PY
systemctl cat resoneth-kiosk.service >/dev/null
if ! command -v fbi >/dev/null; then
    apt-get update
    apt-get install -y --no-install-recommends --no-remove fbi
fi
install -d -m 755 /opt/resoneth-splash /etc/systemd/system/resoneth-kiosk.service.d
install -m 644 "$2" /opt/resoneth-splash/sokar.png
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
install -m 644 "$ROOT/deployment/raspberry-pi/resoneth-splash.service" /etc/systemd/system/
install -m 644 "$ROOT/deployment/raspberry-pi/splash-kiosk.conf" /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf
systemctl daemon-reload
systemctl enable resoneth-splash.service
echo "Installed. Reboot manually to test."
