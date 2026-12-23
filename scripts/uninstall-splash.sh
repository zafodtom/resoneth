#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 && $# == 1 && $1 == --sokar ]] || exit 1
[[ $(hostname | tr '[:upper:]' '[:lower:]') == sokar ]] || exit 1
if [[ -f /etc/systemd/system/resoneth-splash.service ]]; then
    systemctl disable --now resoneth-splash.service
fi
rm -f /etc/systemd/system/resoneth-splash.service /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf
B=/var/lib/resoneth-fbi-v3-backup
if [[ -f "$B/complete" ]]; then
    cp -a "$B/config.txt" "$B/cmdline.txt" /boot/firmware/
    for unit in getty@tty1.service getty@tty2.service; do
        state=$(cat "$B/$unit.state")
        systemctl unmask "$unit"
        case "$state" in
            masked) systemctl mask "$unit" ;;
            enabled) systemctl enable "$unit" ;;
            *) systemctl disable "$unit" ;;
        esac
    done
    mv "$B" "$B.restored.$(date +%s)"
fi
systemctl daemon-reload
echo "Splash removed from boot; image retained."
