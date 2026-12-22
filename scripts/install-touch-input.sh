#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -eq 0 && $# -eq 1 && "$1" == "--sokar" ]] || { echo "Usage: sudo bash scripts/install-touch-input.sh --sokar"; exit 1; }
[[ "$(hostname | tr '[:upper:]' '[:lower:]')" == sokar ]]
[[ -d /sys/bus/i2c/devices/10-0045 && ! -e /sys/bus/i2c/devices/10-0038 ]]
! grep -q '^N: Name="raspberrypi-ts"' /proc/bus/input/devices
grep -qx '800x480' /sys/class/drm/card*-DSI-*/modes
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
apt-get install -y --no-install-recommends --no-remove python3-smbus2 python3-evdev
modprobe i2c-dev
modprobe uinput
test -c /dev/i2c-10
test -c /dev/uinput
install -d -m 755 /opt/resoneth-touch-input
install -m 644 "$ROOT/player/linux/resoneth_touch/input_bridge.py" /opt/resoneth-touch-input/
install -m 644 "$ROOT/deployment/raspberry-pi/resoneth-touch-input.service" /etc/systemd/system/
printf '%s\n' i2c-dev uinput > /etc/modules-load.d/resoneth-touch-input.conf
systemctl daemon-reload
systemctl enable --now resoneth-touch-input.service
systemctl restart resoneth-touch-input.service
sleep 2
systemctl is-active resoneth-touch-input.service
systemctl restart resoneth-kiosk.service
