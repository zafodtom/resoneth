#!/usr/bin/env bash
# Resoneth stage 1: non-destructive baseline diagnostics on Raspberry Pi OS Lite.
set -u

echo "=== OS / KERNEL ==="
if [ -r /etc/os-release ]; then
  . /etc/os-release
  printf 'OS: %s\n' "${PRETTY_NAME:-unknown}"
fi
uname -r
echo "=== HARDWARE ==="
if command -v tr >/dev/null 2>&1 && [ -r /proc/device-tree/model ]; then
  tr -d '\000' </proc/device-tree/model
  printf '\n'
fi
echo "=== AUDIO ==="
if command -v aplay >/dev/null 2>&1; then
  aplay -l
else
  echo "aplay unavailable (alsa-utils not installed)"
fi
echo "=== MPD ==="
if command -v mpd >/dev/null 2>&1; then
  mpd --version | head -n 2
else
  echo "mpd not installed"
fi
echo "=== POWER ==="
if command -v vcgencmd >/dev/null 2>&1; then
  vcgencmd get_throttled
else
  echo "vcgencmd unavailable"
fi
echo "=== MEMORY ==="
free -h
echo "=== SMB ==="
if command -v findmnt >/dev/null 2>&1; then
  findmnt -t cifs -o TARGET,FSTYPE,OPTIONS | sed -E 's/(password|pass|username|user|credentials)=[^, ]+/\1=[redacted]/Ig'
fi
