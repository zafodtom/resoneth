# Resoneth 0.5.0 — acceptance / akceptace
2026-12-22. Owner approved functional acceptance and release. This is not a claim of exhaustive hardware validation.

## Verified
- ST-01: direct DRM Cog/WPE display and short benchmark, MPD active; no listening test.
- ST-02: kiosk and HTTP install/reinstall, forced process recovery and reboot accepted; audio service PIDs unchanged during UI updates. Exact resumed position not verified.
- ST-03: clone DSI touch bridge accepted before and after reboot (0d5ee27, CI 50930716062); layout accepted (04ab6c5).
- ST-04–07: Core and Touch release candidate 06d3810, CI 50936600378 passed; installed and synchronized on reference hardware. Five services active, no failed units, throttled=0x0, 482 MiB available RAM, no swap used.
- ST-08A: cover, metadata, technical format, time, queue position, layout and readability OK.
- ST-08B: play/pause, stop, previous and next OK. Native seek failed; first correction 0fda82d remained unreliable. Explicit pointer slider 2643696 (CI 50940390710 passed): repeated taps playing/paused, forward/back drag, hold/release, web time agreement, appearance and response all OK.
- ST-08C: like/dislike/neutral and bidirectional web synchronization OK.
- ST-08D: shuffle on/off, replace with 100 random tracks, no autoplay OK.
- ST-08E: Studio settings, automatic activation, photo, clock/date, attribution and appearance OK. First touch wakes only and remote Play wakes OK.

## Waived / neověřeno
Owner explicitly accepted the release without further ST-08F tests. Final integrated reboot, queue/position restoration, Core outage and reconnect, offline cached photo, rotation, long-duration stability and subjective sound quality not verified in final configuration. Earlier infrastructure reboot/recovery tests do not substitute for these. Known forced-crash Cog core dump and natural transition race remain documented limitations. No claim of exact restart position restoration; architecture specifies no autoplay and restart from first track.

## Upgrade
Core first: stop container, back up persistent data consistently, preserve .env and mounts, replace source and rebuild. Verify health version 0.5.0, schema 3, protocol 1, touch 1. Then install Touch on previously accepted Sokar from the same release with sudo bash scripts/install-touch.sh --sokar and bash scripts/check-touch.sh. No Agent/Osiris/input bridge update, no re-pair or reindex, no reboot required. See SOKAR_TOUCH.md. No automatic production deployment.
