#!/usr/bin/env bash
set -u
bash "$(dirname "$0")/audio-baseline.sh"
echo "=== SERVICES ==="
systemctl is-active mpd.service mnt-resoneth-music.automount
systemctl --failed
echo "=== MPD ==="
timeout 5s mpc -h /run/mpd/socket status
timeout 5s mpc -h /run/mpd/socket outputs
echo "=== ALSA ==="
cat /proc/asound/BossDAC/pcm0p/sub0/{hw_params,status}
echo "=== NAS ==="
timeout 15s ls /mnt/resoneth/music >/dev/null && echo "NAS OK"
echo "=== SOCKET ==="
ls -l /run/mpd/socket
ss -ltn | grep ':6600 ' || true
