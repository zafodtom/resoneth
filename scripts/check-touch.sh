#!/usr/bin/env bash
# Read-only post-update check. Do not output identity, tokens, track names or paths.
set -euo pipefail
for unit in mpd resoneth-player resoneth-touch-input resoneth-touch resoneth-kiosk; do
    printf '%s ' "$unit"
    systemctl is-active "$unit"
done
python3 - <<'PY'
import json
from urllib.request import build_opener, ProxyHandler
opener = build_opener(ProxyHandler({}))
for path in ('/healthz','/state','/ambient'):
    with opener.open('http://127.0.0.1:8765'+path,timeout=12) as res:
        data=json.load(res)
    if path == '/state':
        print(path,{key:data[key] for key in ('ready','state','cursor','total','mode')})
        if not data['ready']:
            raise SystemExit('Player not synchronized')
    else:
        print(path,data['status'])
PY
if command -v vcgencmd >/dev/null; then vcgencmd get_throttled; fi
free -m
systemctl --failed --no-pager
