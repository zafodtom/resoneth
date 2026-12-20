#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 ]]
template="$(dirname "$0")/../player/config/mpd.conf.template"
[[ -f $template ]]
[[ -e /etc/mpd.conf.resoneth-original ]] || cp -a /etc/mpd.conf /etc/mpd.conf.resoneth-original
systemctl stop mpd.socket mpd.service
install -m 644 "$template" /etc/mpd.conf
systemctl enable mpd.service
systemctl disable mpd.socket
systemctl start mpd.service
