#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 && $# == 1 && $1 == --sokar ]] || exit 1
[[ $(hostname | tr '[:upper:]' '[:lower:]') == sokar ]] || exit 1
[[ $(cat /sys/class/graphics/fb0/virtual_size) == 800,480 ]] || exit 1
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
B=/var/lib/resoneth-splash-backup
IMG=/opt/resoneth-splash/sokar.png
[[ -s "$IMG" && -f /boot/firmware/config.txt && -f /boot/firmware/cmdline.txt ]] || exit 1
systemctl cat resoneth-kiosk.service >/dev/null
command -v update-initramfs >/dev/null
[[ ! -e "$B" ]] || { echo "Backup exists; restore before reinstalling"; exit 1; }
apt-get update
apt-get install -y --no-install-recommends --no-remove plymouth plymouth-themes
install -d -m 700 "$B"
cp -a /boot/firmware/{config.txt,cmdline.txt} "$B/"
plymouth-set-default-theme > "$B/theme"
for unit in getty@tty1.service getty@tty2.service resoneth-splash.service plymouth-quit.service plymouth-quit-wait.service; do
    systemctl is-enabled "$unit" > "$B/$unit.state" 2>/dev/null || true
done
if [[ -f /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf ]]; then
    cp -a /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf "$B/"
fi
trap 'echo "Migration failed; run sudo bash scripts/uninstall-plymouth-splash.sh --sokar before rebooting" >&2' ERR
install -d /usr/share/plymouth/themes/resoneth-sokar
install -m 644 "$IMG" /usr/share/plymouth/themes/resoneth-sokar/sokar.png
install -m 644 "$ROOT/deployment/raspberry-pi/plymouth/"* /usr/share/plymouth/themes/resoneth-sokar/
plymouth-set-default-theme resoneth-sokar
python3 - <<'PY'
from pathlib import Path
p=Path("/boot/firmware/config.txt")
p.write_text(p.read_text().rstrip()+"\n\n[all]\ndisable_splash=1\n")
p=Path("/boot/firmware/cmdline.txt")
args=p.read_text().split()
args=[a for a in args if a != "console=tty1" and not a.startswith("loglevel=")]
for a in ("quiet","splash","loglevel=3","vt.global_cursor_default=0"):
    if a not in args: args.append(a)
p.write_text(" ".join(args)+"\n")
PY
systemctl disable resoneth-splash.service
systemctl mask getty@tty1.service plymouth-quit.service plymouth-quit-wait.service
systemctl enable getty@tty2.service
install -m 644 "$ROOT/deployment/raspberry-pi/plymouth-kiosk.conf" /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf
systemctl daemon-reload
update-initramfs -u -k "$(uname -r)"
echo "Migration prepared; reboot manually. Backup: $B"
