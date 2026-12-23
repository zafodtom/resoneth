#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 && $# == 1 && $1 == --sokar ]] || exit 1
[[ $(hostname | tr '[:upper:]' '[:lower:]') == sokar ]] || exit 1
if [[ -f /etc/systemd/system/resoneth-splash.service ]]; then
    systemctl disable --now resoneth-splash.service
fi
rm -f /etc/systemd/system/resoneth-splash.service /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf
systemctl daemon-reload
echo "Splash removed from boot; image retained."
