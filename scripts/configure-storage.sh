#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 && $# == 2 ]]
share=$1
user=$2
[[ $share =~ ^//[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ && $user != *$'\n'* && -n $user ]] || { echo "Invalid share/user (simple SMB share names only)"; exit 1; }
install -d -m 700 /etc/resoneth
mkdir -p /mnt/resoneth/music
cred=/etc/resoneth/smb-credentials
if [[ ! -f $cred ]]; then
    read -rsp "SMB password: " password; echo
    (umask 077; printf 'username=%s\npassword=%s\n' "$user" "$password" > "$cred")
    unset password
else
    grep -Fxq "username=$user" "$cred" || { echo "Existing credentials use another user"; exit 1; }
fi
chmod 600 "$cred"
entry="$share /mnt/resoneth/music cifs credentials=$cred,vers=3.1.1,ro,iocharset=utf8,file_mode=0444,dir_mode=0555,_netdev,nofail,x-systemd.automount,x-systemd.mount-timeout=15s 0 0"
if grep -Eq '^[^#[:space:]]+[[:space:]]+/mnt/resoneth/music[[:space:]]' /etc/fstab; then
    grep -Fxq "$entry" /etc/fstab || { echo "Existing mount differs; review fstab manually"; exit 1; }
else
    [[ -e /etc/fstab.resoneth-original ]] || cp -a /etc/fstab /etc/fstab.resoneth-original
    printf '\n%s\n' "$entry" >> /etc/fstab
fi
systemctl daemon-reload
systemctl start mnt-resoneth-music.automount
