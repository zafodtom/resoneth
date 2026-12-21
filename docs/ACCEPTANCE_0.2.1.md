# Resoneth 0.2.1 — praktická akceptace / practical acceptance

Development candidate, not released. / Vývojová verze, dosud nevydána.

## Dosavadní výsledky / previous results

Initial Web Playback acceptance: 12/12 passed. Second refinement: 34/42 passed, 8 skipped. Latest pre-fix acceptance (commit b4e0f70): 36 passed, 2 failed, 3 skipped, 1 unverified.

| Area | Passed | Failed | Skipped | Unverified |
|---|---:|---:|---:|---:|
| Deployment | 5 | 0 | 0 | 0 |
| Pause | 5 | 0 | 0 | 0 |
| Stop/Play | 9 | 0 | 0 | 0 |
| Queue follow | 6 | 2 | 0 | 0 |
| Queue ergonomics | 4 | 0 | 0 | 1 |
| Shuffle | 5 | 0 | 0 | 0 |
| Performance | 2 | 0 | 3 | 0 |
| Total | 36 | 2 | 3 | 1 |

UI-004: Play and natural transition did not reliably place the current track at the top. Collapse scroll position unverified. Full-library expansion, large-queue scrolling and large-queue Stop/Play skipped.

## Incidenty / incidents

2026-12-20, reference Pi, MPD 0.24.4:
- MPD-002-A: SIGSEGV after approximately five hours; agent remained active, socket refused connection, storage and DAC available. Manual recovery; added systemd restart-on-failure (5 s delay, five starts per 60 s).
- MPD-002-B: SIGSEGV; automatic service recovery in about eight seconds.
- MPD-002-C: SIGABRT with allocator error indicating corrupted heap metadata; automatic service recovery.
- Playback was observed after B and C, but whether explicit user action was required is unknown.
- No MPD core dump captured. Ordinary user Python abort test confirmed coredump mechanism works; MPD-specific cause of missing dumps unknown.
- Recurring undervoltage and touch timeouts observed; causality not established. Prior Volumio operation on same supply did not exhibit this crash pattern according to owner. Software and hardware hypotheses remain open.

## Experimental MPD 0.25.2

Built upstream source on arm64 Debian 13 using GCC 14, Meson 1.7, single-job build (~96 min). Source archive SHA256 6769b72126f1454ab50b99243bef257e2471f6f7a6193bb4ce0415a380a6cb25. GPG signature verified against imported key; independent key identity verification not established in this record. ALSA, FLAC, DSD, FFmpeg, io_uring and systemd support enabled. Native smbclient disabled; mounted CIFS storage remains in use. Some optional unused plugins differ from Debian package.

Installed separately at /opt/resoneth-mpd/0.25.2/bin/mpd; original /usr/bin/mpd and /etc/mpd.conf checksums unchanged. Local backup of MPD state, playlists, stickers, config and service overrides made before switch. Initial start failed because custom prefix did not find default config; corrected by explicit /etc/mpd.conf argument. Running executable, socket permissions and Agent connectivity verified. No audio or long-term stability acceptance yet. Standard installer remains unchanged. See [PLAYER_SETUP.md](PLAYER_SETUP.md).

## Opravy / fixes

- a73c44f: ordered layout effects for queue follow, page/revision guards, resume and manual interaction; CI 50676077903 passed.
- 3c1ab3b: deterministic shuffle restoration, clear pending seek on Stop, pause/resume and zero-time regression; CI 50676217107 passed.
- 854095b: reconcile MPD queue and IDs after control recovery, invalidate mismatched inactive queue, preserve unknown active audio; CI 50676534590 passed.
- Browser behavior and physical recovery remain pending. A restart entirely between polls can escape detection.

## Společný akceptační plán / combined acceptance plan

All checks below are pending for the combined candidate. Record PASS/FAIL/SKIP/UNVERIFIED, actual observations and candidate commit. Use test queues; preserve persistent Core data and existing configuration. Do not publish private paths, addresses, tokens, listening history or raw logs.

| ID | Test / expected result |
|---|---|
| A01 | Deploy pinned candidate Core and Agent; health/version, services and pairing OK; existing index/history/preferences retained. |
| A02 | Confirm running MPD 0.25.2, unchanged audio config, socket root:audio 0660, no failed units. |
| B01 | Search track/album/artist; append/insert non-destructively; explicit replacement plays selected scope. |
| B02 | Pause retains elapsed time, cursor, queue order and protected prefix; resume continues from position. |
| B03 | Stop resets cursor/time, unlocks every entry; reorder/remove first entry; Play starts new first at zero. |
| B04 | Seek, Next, Previous, selection, thumbs and history work; skip neutral. |
| C01 | Play and natural transition place current track in first visible row without extra interaction. |
| C02 | Next/Previous, page boundary and final row follow correctly; pause retains scroll, resume follows, Stop returns top. |
| C03 | Manual scroll/drag not interrupted; next natural advance follows again. |
| C04 | Expand/collapse preserves visible anchor; drag/edge scroll, rapid remove and stable saving indicator. |
| D01 | Shuffle stopped queue; disable restores original order; no lost/duplicated entries. |
| D02 | During playback shuffle only upcoming; insert/remove/move; disable restores surviving baseline with edits, audio uninterrupted. |
| E01 | >100 entries and full library: expand, scroll, Stop/Play, responsive controls; record RAM and observed delays. |
| E02 | Local MPD window/refill remains consistent across natural transitions; no unexpected interruption. |
| F01 | Real FLAC 16/44.1 and 24-bit hi-res; compare actual ALSA format/rate/channels, no software volume. |
| F02 | DSD64 -> PCM S24_LE stereo 352.8 kHz; four-channel FLAC -> stereo at source rate. |
| F03 | Same-format gapless album, audible continuity and ALSA trigger time; no claim of sample-level bit-perfect proof. |
| G01 | Agent restart during playback preserves audio, current entry and queue. |
| G02 | Core outage/reconnect preserves local playback and history; extended outage finishes local window then stops. |
| G03 | Controlled SMB interruption with rollback, audio/control/storage distinguished; no MPD restart solely on timeout. |
| G04 | Owner-approved controlled MPD service restart during test playback: compare actual playlist/IDs/revision, no unwanted autoplay, explicit Play works. |
| G05 | Host reboot: queue retained, no autoplay, explicit Play from start per policy. |
| H01 | Proposed 24–48 h normal listening observation: track transitions, MPD restart count, journal, RAM/swap, power flags; record actual playback duration and incidents. |

Release gate: CI successful, no unresolved blocking failures, UI-004 and skipped performance checks explicitly retested, MPD audio and recovery verified. Stability duration is a proposed observation window, not a guarantee. Clean install on another device, physical multi-player transfer, DSI/touch, power replacement and backup/restore remain separate pending work. Integrate MPD build into installer only after owner acceptance; no automatic production rollout.
