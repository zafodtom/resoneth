# 0.4.0 · Multi-Player & Osiris
Functional acceptance recorded 2026-12-21 by owner, baseline c10ce104ef222109e6fe1961198cd810152ab0b7, CI #50894853617 PASS.

- Osiris Raspberry Pi 3 Model B rev 1.2, Allo Boss first generation, replacement SD and 5V/3A supply; FLAC through 96 kHz and DSD64 converted to PCM verified. Higher-rate samples not available.
- Both players use experimental MPD 0.25.2. Independent control verified; Sokar was not connected to speakers during dual-player tests.
- Osiris LCD and GPIO accepted, reboot without autoplay verified. Exact deployed clock glyph revision not recorded.
- OS-09C: 17/17; OS-09D: 23/23, stopped source identified as missing; OS-09E: owner confirmed all works.
- No synchronized playback. SQLite schema 3 and protocol 1 unchanged.

## Deferred / not verified
Long-duration 24–48h stability, acoustic handoff, physical mid-transfer failure and recovery, Core outage on Osiris, simultaneous playback during reboot, higher-rate FLAC/DSD, clean automated install, backup restoration on isolated copy. Simulated recovery tests are not physical acceptance.
Sokar historical undervoltage and touch I2C errors; FluidSynth masked for user, reboot persistence not separately verified. Installer competing audio service prevention and clearer ALSA busy diagnostics remain backlog. UI-010 cosmetic deferred.
These are limitations of functional acceptance, not claims of completed endurance or production certification.

## Upgrade
Stop Core, back up entire data directory outside project, preserve local compose/environment settings, replace sources, rebuild and start. No reindex or migration. From OS-09E only Core/web version refresh; older installations need current Agents on both devices and optional LCD/GPIO on Osiris per setup docs. Do not downgrade during pending transfer recovery. Verify health version 0.4.0, both online, library and queues preserved, manual playback and transfer.
