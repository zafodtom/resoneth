#!/usr/bin/env bash
# Explicit opt-in; never install or restart the audio stack.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run using sudo" >&2; exit 1; }
[[ $# -eq 1 && "$1" == "--sokar" ]] || { echo "Usage: sudo bash scripts/install-touch.sh --sokar" >&2; exit 1; }
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
APP=/opt/resoneth-touch
SRC="$ROOT/player/linux/resoneth_touch"
UNITS="$ROOT/deployment/raspberry-pi"
for file in "$SRC/client.py" "$SRC/__init__.py" "$SRC/__main__.py" "$SRC/wait_http.py" "$SRC/assets/index.html" "$SRC/assets/touch.css" "$SRC/assets/touch.js" "$UNITS/resoneth-touch.service" "$UNITS/resoneth-kiosk.service"; do
    [[ -f "$file" ]] || { echo "Missing source: $file" >&2; exit 1; }
done
[[ -d /sys/class/drm ]] || { echo "DRM unavailable" >&2; exit 1; }
connected=false
for status in /sys/class/drm/card*-DSI-*/status; do
    if [[ -f "$status" && "$(cat "$status")" == connected ]]; then connected=true; fi
done
[[ "$connected" == true ]] || { echo "No connected DSI display" >&2; exit 1; }
for group in video render input; do getent group "$group" >/dev/null; done
# Avoid broad OS upgrades and package removals.
if ! command -v cog >/dev/null || ! command -v dbus-run-session >/dev/null || ! command -v python3 >/dev/null; then
    apt-get update
    apt-get install -y --no-install-recommends --no-remove python3 cog dbus-daemon
fi
command -v cog >/dev/null
command -v dbus-run-session >/dev/null
if ! getent passwd resoneth-touch >/dev/null; then
    useradd --system --user-group --home-dir /var/lib/resoneth-kiosk --no-create-home --shell /usr/sbin/nologin resoneth-touch
fi
getent group resoneth-touch >/dev/null
# Prepare all files before stopping the running presentation services.
stage="$(mktemp -d /opt/.resoneth-touch.XXXXXX)"
trap 'rm -rf -- "$stage"' EXIT
chmod 755 "$stage"
install -d -m 755 "$stage/resoneth_touch/assets"
install -m 644 "$SRC/"*.py "$stage/resoneth_touch/"
install -m 644 "$SRC/assets/index.html" "$SRC/assets/touch.css" "$SRC/assets/touch.js" "$stage/resoneth_touch/assets/"
install -m 644 "$SRC/wait_http.py" "$stage/wait_http.py"
python3 -m compileall -q "$stage"
# Extract only the existing pairing's non-secret origin and UUID. No credential sharing.
(
    cd "$stage"
    /usr/bin/python3 -EsB - <<'PYTHON'
import json
from pathlib import Path
from resoneth_touch.client import settings, Core

config = settings(json.loads(Path("/var/lib/resoneth-player/config.json").read_bytes()))
core = Core(config)
status, _, data = core.request(core.path)
if status != 200 or not json.loads(data).get("ready"):
    raise SystemExit("Update Core first and wait for the paired player to synchronize. Touch unchanged.")
Path("resoneth_touch/connection.json").write_text(json.dumps(config))
PYTHON
)
chown root:resoneth-touch "$stage/resoneth_touch/connection.json"
chmod 640 "$stage/resoneth_touch/connection.json"
# Narrow local logind authorization; keep NoNewPrivileges.
if ! command -v polkitd >/dev/null && [[ ! -x /usr/lib/polkit-1/polkitd ]]; then
    apt-get update
    apt-get install -y --no-install-recommends --no-remove polkitd
fi
install -d -m 755 /etc/polkit-1/rules.d
install -m 644 "$UNITS/49-resoneth-touch-power.rules" /etc/polkit-1/rules.d/
# Keep one previous code snapshot for manual recovery.
[[ ! -L "$APP" && ! -L "$APP.previous" ]] || { echo "Unexpected symlink" >&2; exit 1; }
for unit in resoneth-kiosk.service resoneth-touch.service; do
    if [[ "$(systemctl show -p LoadState --value "$unit")" != not-found ]]; then
        systemctl stop "$unit"
    fi
done
if [[ -d "$APP" ]]; then
    rm -rf -- "$APP.previous"
    mv -- "$APP" "$APP.previous"
fi
mv -- "$stage" "$APP"
install -m 644 "$UNITS/resoneth-touch.service" "$UNITS/resoneth-kiosk.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable resoneth-touch.service resoneth-kiosk.service
systemctl start resoneth-touch.service
/usr/bin/python3 -EsB "$APP/wait_http.py"
systemctl start resoneth-kiosk.service
systemctl is-active resoneth-touch.service
systemctl is-active resoneth-kiosk.service
echo "Touch installed; verify display and journal locally."
