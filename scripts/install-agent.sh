#!/usr/bin/env bash
# Install/update only Player Agent, not MPD audio configuration or NAS mount.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run using sudo"; exit 1; }
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
APP=/opt/resoneth-player
STATE=/var/lib/resoneth-player
GPIO_DROPIN=/etc/systemd/system/resoneth-player.service.d/gpio.conf
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != "--gpio" ) ]]; then
    echo "Usage: sudo bash scripts/install-agent.sh [--gpio]" >&2
    exit 1
fi
if [[ ! -S /run/mpd/socket ]]; then
    echo "Complete Audio Foundation and start MPD before installing the Agent."
    exit 1
fi
if ! getent passwd resoneth >/dev/null; then
    useradd --system --user-group --home-dir "$STATE" --no-create-home --shell /usr/sbin/nologin resoneth
fi
usermod -aG audio resoneth
apt-get update
apt-get install -y python3-venv
install -d -m 755 "$APP" "$APP/resoneth_player" "$APP/protocol"
install -d -o resoneth -g resoneth -m 700 "$STATE"
if [[ "${1:-}" == "--gpio" || -f "$GPIO_DROPIN" ]]; then
    apt-get install -y python3-libgpiod
    getent group gpio >/dev/null
    python3 -m venv --system-site-packages "$APP/.venv"
    "$APP/.venv/bin/python" -c 'import gpiod; assert callable(gpiod.request_lines)'
    install -d -m 755 "$(dirname "$GPIO_DROPIN")"
    install -m 644 "$ROOT/deployment/raspberry-pi/resoneth-player-gpio.conf" "$GPIO_DROPIN"
else
    python3 -m venv "$APP/.venv"
fi
"$APP/.venv/bin/python" -m pip install -r "$ROOT/player/linux/requirements.txt"
systemctl stop resoneth-player.service 2>/dev/null || true
install -m 644 "$ROOT/player/linux/resoneth_player/"*.py "$APP/resoneth_player/"
install -m 644 "$ROOT/protocol/"*.py "$APP/protocol/"
install -m 644 "$ROOT/deployment/raspberry-pi/resoneth-player.service" /etc/systemd/system/
install -d -m 755 /etc/systemd/system/mpd.service.d
install -m 644 "$ROOT/deployment/raspberry-pi/mpd-socket-permissions.conf" /etc/systemd/system/mpd.service.d/resoneth-socket.conf
install -m 644 "$ROOT/deployment/raspberry-pi/mpd-recovery.conf" /etc/systemd/system/mpd.service.d/resoneth-recovery.conf
# Apply immediately without restarting playback. The drop-in reapplies on next MPD start.
chgrp audio /run/mpd/socket
chmod 0660 /run/mpd/socket
systemctl daemon-reload
systemctl enable resoneth-player.service
if [[ -f "$STATE/config.json" ]]; then
    systemctl start resoneth-player.service
else
    echo "Installed. Generate a pairing code in Core Studio, then:"
    echo "cd $APP"
    echo "sudo -u resoneth $APP/.venv/bin/python -m resoneth_player pair http://CORE_HOST:8080 --name PLAYER_NAME"
    echo "sudo systemctl start resoneth-player.service"
fi
