#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 ]] || { echo "Run with sudo on dedicated Raspberry Pi OS Lite"; exit 1; }
cd "$(dirname "$0")"
[[ $# == 2 ]] || { echo "Usage: sudo bash install-player.sh //SERVER/SHARE USER"; exit 1; }
apt-get update
apt-get install -y alsa-utils cifs-utils mpd mpc flac
bash configure-dac.sh
bash configure-storage.sh "$@"
bash configure-mpd.sh
echo "Reboot required for DAC overlay. Then run sudo bash check-player.sh."
