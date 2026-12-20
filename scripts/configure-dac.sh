#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 ]]
f=/boot/firmware/config.txt
[[ -f $f ]]
[[ -e $f.resoneth-original ]] || cp -a "$f" "$f.resoneth-original"
sed -i -E 's/^dtparam=audio=on$/dtparam=audio=off/' "$f"
if ! grep -qx 'dtoverlay=allo-boss-dac-pcm512x-audio' "$f"; then
    printf '\n[all]\ndtoverlay=allo-boss-dac-pcm512x-audio\n' >> "$f"
fi
echo "After reboot verify mixer levels; disable Deemphasis and store ALSA state."
