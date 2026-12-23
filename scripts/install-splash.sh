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
B=/var/lib/resoneth-fbi-v3-backup
[[ ! -e /var/lib/resoneth-splash-backup ]] || { echo "Restore Plymouth migration first"; exit 1; }
[[ -f /boot/firmware/config.txt && -f /boot/firmware/cmdline.txt ]] || exit 1
command -v chvt >/dev/null
if [[ ! -e "$B" ]]; then
    install -d -m 700 "$B"
    cp -a /boot/firmware/{config.txt,cmdline.txt} "$B/"
    for unit in getty@tty1.service getty@tty2.service; do
        systemctl is-enabled "$unit" > "$B/$unit.state" 2>/dev/null || true
    done
    touch "$B/complete"
fi
[[ -f "$B/complete" ]] || exit 1
trap 'echo "Installation failed: run uninstall-splash.sh --sokar before reboot" >&2' ERR
systemctl disable resoneth-splash.service 2>/dev/null || true
install -d -m 755 /opt/resoneth-splash /etc/systemd/system/resoneth-kiosk.service.d
if [[ ! "$2" -ef /opt/resoneth-splash/sokar.png ]]; then
    install -m 644 "$2" /opt/resoneth-splash/sokar.png
fi
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
install -m 644 "$ROOT/deployment/raspberry-pi/resoneth-splash.service" /etc/systemd/system/
install -m 644 "$ROOT/deployment/raspberry-pi/splash-kiosk.conf" /etc/systemd/system/resoneth-kiosk.service.d/90-splash.conf
install -m 644 "$ROOT/deployment/raspberry-pi/sokar-terminal.py" /opt/resoneth-splash/
install -m 644 "$ROOT/deployment/raspberry-pi/resoneth-terminal-splash.service" /etc/systemd/system/
# Retire the local prototype without touching unrelated kiosk overrides.
systemctl stop sokar-splash-test.service 2>/dev/null || true
rm -f /etc/systemd/system/resoneth-kiosk.service.d/99-splash-test.conf /etc/systemd/system/sokar-splash-test.service
python3 - <<'PY'
from pathlib import Path
p = Path("/boot/firmware/config.txt")
s = p.read_text()
if not s.rstrip().endswith("[all]\ndisable_splash=1"):
    p.write_text(s.rstrip() + "\n\n[all]\ndisable_splash=1\n")
p = Path("/boot/firmware/cmdline.txt")
args = p.read_text().split()
args = [a for a in args if a not in ("console=tty1", "console=tty2", "console=tty3", "splash") and not a.startswith(("loglevel=", "systemd.show_status=", "vt.global_cursor_default="))]
args += ["console=tty3", "loglevel=3", "systemd.show_status=false", "vt.global_cursor_default=0"]
for a in ("quiet", "logo.nologo"):
    if a not in args:
        args.append(a)
p.write_text(" ".join(args) + "\n")
PY
systemctl mask getty@tty1.service
systemctl enable getty@tty2.service
systemctl daemon-reload
systemctl enable resoneth-splash.service
echo "Installed. Reboot manually to test."
