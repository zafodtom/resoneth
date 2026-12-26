# Audio Foundation / instalace přehrávače
Reference: Sokar, Pi 3B+ rev1.3, 32 GB test SD, Raspberry Pi OS Lite arm64 Debian 13.8, kernel 6.18.65+rpt-rpi-v8, MPD 0.24.4. Old Volumio SD preserved.

## Install / instalace
Dedicated fresh OS only; scripts modify boot config, fstab and MPD and stop playback. Copy source ZIP to Pi; no GitHub credentials needed. Update OS first. Run:
```bash
sudo bash scripts/install-player.sh //SERVER/SHARE USER
sudo reboot
```
After reboot:
```bash
amixer -c BossDAC
sudo amixer -c BossDAC sset Deemphasis off
sudo alsactl store
sudo bash scripts/check-player.sh
export MPD_HOST=/run/mpd/socket
```
Verify digital/analogue gain 0 dB, no boost, no DSP. External amplifier controls volume. Credentials entered locally, root-only. Scripts preserve initial config backups, refuse conflicting storage entry. No automatic rollback. Installer re-run verified on existing reference system; fresh unattended/clean installation not yet verified. Do not run on existing production player without approval.

## Verified manual baseline / ruční akceptace
- Direct ALSA hw BossDAC, no mixer, no forced format, DoP off; MPD without music_directory/db_file/auto_update. Unix socket local file URI. No MPD TCP listener observed.
- Core alone indexes library; player receives relative paths, resolves within mounted root and passes local file URI to MPD. Agent must validate paths and restrict socket access.
- FLAC stereo 16/44.1 and 24-bit at 44.1/48/88.2/96/176.4/192/352.8/384 kHz matched ALSA hw_params; synthetic silence used for rate matrix. DSD64 decoded to S24_LE stereo 352.8 kHz. Four-channel 24/48 FLAC output stereo; downmix mechanism/quality not verified.
- Gapless two local same-format files: continuous ALSA RUNNING, unchanged trigger_time and increasing frame counters. No physical listening or bitwise comparison yet.
- 128 MB MPD input cache accepted, RSS increased about 42 MiB on album playback; available RAM about 676 MiB, swap zero. Exact prefetch and Linux cache contribution unknown.
- Temporary SMB block: ALSA remained running across track boundary, control timed out and returned Invalid argument; recovered without MPD restart. CIFS logged 180-second response timeout. Exact block duration not measured. Agent must distinguish audio/control/storage health, avoid restarting active audio, use bounded asynchronous control calls. Consider echo_interval tuning later.
- Reboot: 13 tracks retained, selected track 7 at 49 seconds paused, ALSA closed, NAS accessible, no failed units, 689 MiB available RAM. This is native MPD behavior; final Core policy remains first track from start on explicit Play, no autoplay.
- Deferred: physical audio test, exact bit-perfect verification, long-term stability, power supply (historical undervoltage), DSI display missing after reboot and touch timeouts, Unix socket mode 0666, installer clean-install acceptance. Do not publish raw logs or private paths.

## Installer acceptance — 2026-12-20
Downloaded public dev archive; all six shell scripts passed bash -n. Backed up boot, fstab, MPD config/state, credentials and ALSA state locally. Full installer re-run succeeded on configured Sokar; one DAC overlay and one mount entry, exact MPD template match, queue of 13 and paused position retained, NAS accessible, no failed units. Subsequent playback confirmed S16_LE stereo 44100 Hz, ALSA RUNNING, digital/analogue 0 dB, boost 0 dB, Deemphasis off, no overclock, pause functional. System RAM 219 MiB used / 685 MiB available, swap zero. MPDCONF unset warning non-blocking. Diagnostic output still includes private NAS address: do not publish raw output; redact before future export. Installer changes MPD config permissions to 0644 and restarts service; not a no-op. Clean installation and physical listening remain pending.

## Experimental MPD upgrade (0.25.2)
Reference player only; standard installer still uses distribution MPD. Separate binary under /opt/resoneth-mpd/0.25.2/bin/mpd, systemd drop-in overrides ExecStart with explicit /etc/mpd.conf. Original binary/config retained. Local pre-upgrade backup exists. Preserve recovery and socket drop-ins. Rollback requires stopping Agent and MPD/socket, removing only version override, restoring compatible backed-up state if needed, daemon-reload and restarting prior services. Do not overwrite newer state without a separate backup. See [combined acceptance](ACCEPTANCE_0.2.1.md). Audio and stability verification pending; no installer integration yet.

## Optional GPIO button / volitelné tlačítko
See [OS-08B](OSIRIS_GPIO.md) for compatible Core requirement, opt-in installation and config, GPIO permissions, offline/transfer policy and on-device acceptance. No GPIO dependency or access needed for default players.

## DSD128 resampling correction / oprava převzorkování (2026-12-26)

Default MPD template now selects SoXR explicitly, only when MPD needs sample-rate conversion. This does not impose an output rate, change DoP, enable a mixer, or modify originals. Tested with MPD 0.25.2 on both Pi 3B+ / Allo Boss PCM5122 players; both binaries were identical. Distribution MPD 0.24.4 advertises SoXR too, but this configuration has not been physically accepted on that version.

```conf
resampler {
    plugin "soxr"
    quality "very high"
    threads "2"
}
```

Existing players with the manually tested block in `/etc/mpd.conf` need no further change to survive normal reboots. Boot and agent-only updates do not regenerate MPD configuration. To check without changing playback:
```bash
sudo grep -A4 '^resampler[[:space:]]*{' /etc/mpd.conf
systemctl is-active mpd
systemctl show mpd -p ExecStart
```
Expect exactly one block matching the above. For an older installation without it, schedule maintenance: back up `/etc/mpd.conf`, add the block once (replace any existing resampler block rather than duplicating it), stop playback and restart MPD; restore the backup if startup fails. Keep other local options. The full Audio Foundation installer replaces the whole config from the template; do not use it just to migrate this setting. Agent-only installation intentionally leaves audio configuration untouched and must not interrupt playback for a resampler migration.

Evidence and remaining acceptance: [combined acceptance](ACCEPTANCE_0.7-0.9.md#dsd128-resampling-2026-12-26).
