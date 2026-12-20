# 0.2.0-dev — practical acceptance / praktická akceptace

2026-12-20: owner confirmed all 11 planned single-player acceptance tests. Synology Core and Raspberry Pi 3B+ / Allo Boss reference player.

- Full index: 22,533 tracks, 587 artists, zero errors, 1127 s; unchanged rescan 84 s, zero changed/errors. Read-only library. NAS ACL required matching service UID/GID.
- Pairing, restricted Unix socket, playback, pause/resume, seek, next/previous, queue insert/append/reorder/clear, album/random, thumbs and history verified.
- Master queue 22,533 entries; MPD window 11 entries, refill verified.
- Host power cycle: web and queue retained, automatic reconnect, no autoplay, explicit Play starts at zero. Audible stereo confirmed, no reported crackles/dropouts.
- Agent restart and Core outage: playback continued, track transition, reconnect, actual position, control and history recovered.
- Actual ALSA: stereo FLAC 16/44.1 and 24/44.1; 24/48 four-channel source converted to stereo; DSD64 to stereo PCM 24/352.8. No claim of sample-level bit-perfect verification.
- T11: 60 s SMB interruption across track transition; audible playback continued, ALSA RUNNING and unchanged trigger time. MPD control temporarily unavailable (~54 s observed), recovered ~22 s after firewall restoration. Web disabled controls and displayed warning; owner confirmed all six recovery checks (track, position, warning cleared, controls enabled, pause/resume, queue retained). No restart required. RAM 315 MiB used, 589 MiB available, swap unused at end.

## Follow-up / otevřené body
- MPD-001: control stalls during SMB interruption; exact cause unverified. Preserve audio, do not restart MPD solely for control timeout.
- UI-001: amber degraded MPD indicator, keep agent connection indicator separate.
- UI-002: translate MPD control unavailable.
- UI-003: distinguish stale metadata from continuing audio.
- Longer outages beyond cache, clean installer on another device, multi-player physical transfer, display/touch, power supply, backup/restore and security hardening remain unverified. Trusted LAN only. No public support or license grant.

Single-player development baseline accepted, not a claim of full roadmap completion. The tested 0.2.0-dev baseline is promoted with version-label changes only; no new runtime behavior.
