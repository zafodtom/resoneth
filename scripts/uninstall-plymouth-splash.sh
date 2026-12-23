#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 && $# == 1 && $1 == --sokar ]] || exit 1
[[ $(hostname | tr '[:upper:]' '[:lower:]') == sokar ]] || exit 1
B=/var/lib/resoneth-splash-backup
[[ -f "$B/config.txt" && -f "$B/cmdline.txt" && -s "$B/theme" ]] || exit 1
cp -a "$B/"{config.txt,cmdline.txt} /boot/firmware/
plymouth-set-default-theme "$(cat "$B/theme")"
for unit in getty@tty1.service getty@tty2.service resoneth-splash.service plymouth-quit.service plymouth-quit-wait.service; do
    state=$(cat "$B/$unit.state")
    systemctl unmask "$unit"
    case "$state" in
        enabled) systemctl enable "$unit";;
        disabled) systemctl disable "$unit";;
        masked) systemctl mask "$unit";;
        static|indirect|generated|not-found|"") ;;
        *) echo "Review original unit state: $unit $state";;
    esac
done
if [[ -f "$B/90-splash.conf" ]]; then
    cp -a "$B/90-splash.conf" /etc/systemd/system/resoneth-kiosk.service.d/
else
    rm -f /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf
fi
systemctl daemon-reload
update-initramfs -u -k "$(uname -r)"
mv "$B" "$B.restored.$(date +%s)"
echo "Previous configuration restored; reboot manually."
