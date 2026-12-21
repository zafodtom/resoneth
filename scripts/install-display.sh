#!/bin/bash
# Explicit opt-in on a paired Linux player with the verified 20x4 panel.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/resoneth-display
SRC="$ROOT/player/linux"
UNIT=resoneth-display.service
if [[ $EUID != 0 || ! -c /dev/i2c-1 || ! -s /var/lib/resoneth-player/config.json ]]; then
    echo "Requires root, I2C bus 1 and a paired Resoneth player." >&2
    exit 1
fi
id resoneth >/dev/null
getent group i2c >/dev/null
(cd "$SRC" && /usr/bin/python3 -EsB -c 'import smbus2, resoneth_display.__main__')
install -d -m 755 "$APP" "$APP/resoneth_display" "$APP/resoneth_player"
install -m 644 "$SRC/resoneth_display/"*.py "$APP/resoneth_display/"
install -m 644 "$SRC/resoneth_player/"{__init__,mpd}.py "$APP/resoneth_player/"
install -m 644 "$ROOT/deployment/raspberry-pi/$UNIT" /etc/systemd/system/
systemctl daemon-reload
systemctl enable "$UNIT"
systemctl restart "$UNIT"
sleep 4
systemctl is-active "$UNIT"
