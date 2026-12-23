#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 && $# == 2 && $1 == --sokar ]] || { echo "Usage: sudo bash scripts/install-splash.sh --sokar IMAGE.png"; exit 1; }
[[ $(hostname | tr '[:upper:]' '[:lower:]') == sokar ]] || exit 1
[[ $(cat /sys/class/graphics/fb0/virtual_size) == 800,480 ]] || exit 1
[[ -f "$2" ]] || exit 1
systemctl cat resoneth-kiosk.service >/dev/null
apt-get update
apt-get install -y --no-install-recommends --no-remove fbi
install -d -m 755 /opt/resoneth-splash /etc/systemd/system/resoneth-kiosk.service.d
install -m 644 "$2" /opt/resoneth-splash/sokar.png
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
install -m 644 "$ROOT/deployment/raspberry-pi/resoneth-splash.service" /etc/systemd/system/
install -m 644 "$ROOT/deployment/raspberry-pi/splash-kiosk.conf" /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf
systemctl daemon-reload
systemctl enable resoneth-splash.service
echo "Installed. Reboot manually to test."
