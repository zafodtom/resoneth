# Sokar Touch — 0.5.0

Current installation and acceptance are in the final sections below; ST-02/03 notes are historical development records.

ST-02B: independent Python standard-library HTTP server, no Core, MPD or pairing dependency. Run from repository root with PYTHONPATH=player/linux python3 -m resoneth_touch --port 8765. Open http://127.0.0.1:8765/ locally (Cog DRM). Stop with Ctrl+C. Stop any previous benchmark server first.

Only IPv4 loopback is bound; Host must match 127.0.0.1 and the actual port. Explicit route allowlist, no directory browsing, no arbitrary files or mutation API. /healthz reports HTTP service health only, not audio or Core health. Initial page explicitly indicates no player state connection. No credentials read. Assets are bundled with the package; future Ambient cache and state endpoints require explicit routes and separate validation. No external network calls.

Tests: PYTHONPATH=player/linux:. python -m unittest discover -s tests -p test_touch_server.py -v

ST-02C/E will integrate systemd and installation; ST-03/04 add actual player state and controls; ST-05/06 add Ambient. No deployment in ST-02B. Audible continuity deferred to ST-08.

## ST-02C/D — service templates
Two optional units: resoneth-touch.service and resoneth-kiosk.service. Both use a dedicated non-root resoneth-touch account, separate from the audio agent. Kiosk has video/render/input groups, private runtime and persistent home, D-Bus session, bounded HTTP readiness check and direct DRM. Both restart after five seconds, independently of MPD and Player Agent. Kiosk Wants HTTP but does not bind its lifetime to it. No audio group or MPD dependency. Server has no device access. ST-02E must create account, install package under /opt/resoneth-touch/resoneth_touch and readiness script at /opt/resoneth-touch/wait_http.py, install Cog and dbus-run-session, and explicitly enable units only on selected touch devices. No changes to existing audio units. Actual systemd DRM access without interactive login, sandbox compatibility and recovery after HTTP outage must be validated on Sokar; static tests are not hardware acceptance. If a browser error page persists after HTTP recovery, add bounded kiosk recovery in subsequent integration. Do not enable on Osiris.

## ST-02E — explicit installation/update
On Sokar only, from extracted source: sudo bash scripts/install-touch.sh --sokar. Requires connected DSI and video/render/input groups. Installs Python, Cog and dbus-daemon without a broad upgrade or package removals; APT can still update dependencies. Creates dedicated system account, stages and compiles source, stops only touch/kiosk, retains previous code at /opt/resoneth-touch.previous, installs units, enables and starts both, checks HTTP readiness. Re-run same command for update. Existing audio agent, MPD configuration and mount are not touched by the script. Stop any manual Cog or benchmark HTTP process first. Inspect systemctl status resoneth-touch resoneth-kiosk and journalctl -u resoneth-touch -u resoneth-kiosk -b. Disable with sudo systemctl disable --now resoneth-kiosk.service resoneth-touch.service. Previous code snapshot is not a full rollback (units and APT packages are not backed up); use previous source release to reinstall. No automatic rollback on failed start. Actual installation, DRM permissions and recovery must be verified on Sokar. Static CI tests do not execute privileged installation.

## ST-02F — manual acceptance gate
Install from a CI-passing pinned dev archive, not a moving branch. Before installation stop the manual benchmark Cog and HTTP server, record MPD and Player Agent MainPID/NRestarts, power and available memory. Run installer explicitly. Check both units individually, HTTP health with curl --noproxy '*' http://127.0.0.1:8765/healthz, ss -ltn for loopback binding, display and journal. Re-run installer and verify both services and unchanged audio PIDs. Kill kiosk main process with systemctl kill --signal=SIGKILL --kill-whom=main resoneth-kiosk.service and verify restart after 10 seconds. Repeat for HTTP service, verify health and display; persistent error page is a failure requiring correction. Reboot only after approval and verify automatic startup, no autoplay, power and audio service health. Physical audio listening remains deferred to ST-08. Record results separately; CI is not hardware acceptance. Installer now checks both units individually (multi-unit is-active succeeds if any is active) and refuses to continue after a loaded service fails to stop. Package changes and manual rollback limitations remain. No automatic deployment.

### AC-ST-02.04 correction
On Sokar, killing the D-Bus session main process left Cog alive until systemd's default 90-second stop timeout. Kiosk now explicitly uses TimeoutStopSec=5s and KillMode=control-group. Retest main-process crash and verify visible recovery and unchanged audio PIDs. Target recovery within 20 seconds under normal load; not yet measured after correction.

## ST-02 hardware acceptance — Sokar, 2026-12-21

Accepted by operator on Raspberry Pi 3B+ / Debian 13 / Cog 0.18.4 / WPE 2.48.3 / DSI 800x480, implementation commit `1d148eb846e236cae129bb4602fd694f234162d0` (CI 50913157678 passed).

- AC-ST-02.01–03: baseline, install, visible full-screen page passed; audio service PIDs unchanged.
- AC-ST-02.04: initial main-process crash exposed default 90 s shutdown timeout. After correction, crash 23:27:46, successful page load 23:27:58 (12 s); HTTP and audio PIDs unchanged. Operator confirmed display recovered.
- AC-ST-02.05: HTTP crash 23:32:59, service restarted 23:33:04, health HTTP 200 at 23:33:14. Kiosk and audio PIDs unchanged; display remained functional.
- AC-ST-02.06: repeated installer succeeded, previous application snapshot exists, audio PIDs and paused position unchanged.
- AC-ST-02.07: reboot, all four services enabled and active, zero restarts or failed units, page loaded before SSH login per operator confirmation. MPD retained 11 queued tracks; operator confirmed Core retained original 100 tracks. No autoplay. Exact resumed playback position not verified.
- Post-boot: 584 MiB available of 904 MiB RAM, zero swap used, 52.1 C, throttled=0x0.
- AC-ST-02.08: infrastructure accepted. Open follow-ups: Cog core dump during forced crash (review SD writes), dynamic UI reconnection after HTTP outage, subjective audio acceptance and exact resume position. Earlier anomalous raw touch coordinates remain a regression risk despite successful practical touch test. No NAS deployment or main merge.

Next: ST-03 touch layout and local assets.

## ST-03A — local demo layout
800x480 Czech dark layout, placeholder cover and sample metadata, seek and transport controls, rating, shuffle and random replacement demonstration. All controls affect only local demo state; no real commands, network requests or playback timer. Explicit DEMO label. CSS/JS served via allowlisted local routes with self-only script/style CSP. Installer stages all three assets. Physical touch target, glyph rendering, long text and layout acceptance pending on Sokar. Next ST-03B: practical layout review and refinements before ST-04 integration.

## ST-03C acceptance
CI #50932942207 passed. User confirmed the updated demo works on the physical 800x480 display, with a photograph showing the new icons, header, record placeholder and controls without visible clipping. Overall acceptance PASS; individual gesture measurements not recorded. ST-04 may proceed; keep the touch bridge and display configuration unchanged.

## 0.5.0 · ST-04–07 · aktuální postup / current procedure

Tato část nahrazuje starší instrukce pro demonstraci. Na NAS nejdříve zastav Core, zazálohuj celé datové úložiště včetně SQLite mimo projekt, zachovej místní .env a mapování svazků, vyměň zdroje, znovu sestav kontejner a spusť ho. Ověř v /api/v1/health verzi 0.5.0, touch 1, schema 3 a protocol 1. Vyčkej na připojení přehrávačů. Neprováděj novou indexaci ani párování.

On the previously accepted Sokar only, extract the same CI-passing commit. Run:

```bash
systemctl show mpd resoneth-player resoneth-touch-input -p Id -p MainPID -p NRestarts
sudo bash scripts/install-touch.sh --sokar
bash scripts/check-touch.sh
systemctl show mpd resoneth-player resoneth-touch-input -p Id -p MainPID -p NRestarts
```

The installer stages the code and tests the paired player's new endpoint before stopping the display. If synchronization fails, check Core version, network and Agent, then retry installation. Only the Core origin and paired UUID are exported, no token or music root. Reinstall Touch after re-pairing or a server address change. Leave the accepted input bridge, KMS, backlight, Player Agent, MPD and DAC untouched. No reboot required. For rollback to the accepted release candidate reinstall Touch from 2643696 and Core from 06d3810; for rollback to Core 0.4.0 disable the live Touch services first, keeping local config and data. Avoid downgrading during transfer recovery. Restoring a data backup discards newer changes.

### ST-04 · stav a příkazy / live controls

- Local 127.0.0.1:8765 only. GET /state reads the paired Core view every 1.5 s, with local elapsed interpolation. /healthz is process health only. POST /command checks Host, Origin, custom header, JSON and length. No caller-supplied upstream or player. No shell, Agent credentials, MPD access or Internet on Touch. Core remains trusted-LAN only, like Control. No public port forwarding.
- Core GET/POST /api/v1/players/{key}/touch. One master queue cursor, count and metadata snapshot, 400px JPEG covers. Before commands the Core player lock and live snapshot guard revision, entry and transport state. Reuses web playback and queue operations. A natural transition after the guard is still possible. An uncertain reply can follow an applied command, especially after queue persistence and before MPD sync. Refresh only, never automatic retry.
- Offline or synchronizing disables actions, marks last known state, retries reads and leaves audio alone. After cold start without Core there is no previous track. No offline MPD writes. Shuffle reorders the existing queue. Replacement requires explicit confirmation, chooses up to 100 distinct available tracks excluding dislikes and waits for Play. No eligible tracks leaves the queue intact.

### ST-05–07 · Ambient

Ve Studiu otevři Zařízení → Touch · Ambient, vyber Sokar, zapni spořič a ulož. Výchozí nečinnost 120 sekund, střídání po 60 minutách, při přehrávání zůstává ovládání. Volitelně lze spořič zapnout i při přehrávání. Změny se načítají každých 30 sekund. První klepnutí pouze probudí displej. Hodiny používají čas a časové pásmo Sokaru.

Opt-in only. Core uses Wikimedia Commons search on predefined nature, space and technology subjects, rotating in equal order after successful downloads. Results are not manually reviewed. Only public-domain, CC0 and selected CC BY / BY-SA metadata are accepted. Author, title, source and license in Studio, cropped image with credit on Touch. Keep original credit and license when reusing; check the linked source. No AI or API key. Allow HTTPS to commons.wikimedia.org, upload.wikimedia.org and thumb.wikimedia.org. No arbitrary URL input or redirects. Bounded thumbnail, JPEG 800x480, previous 60 page IDs excluded. One latest image per enabled display under the Core data directory and one local copy in /var/cache/resoneth-touch. No photo library mount. After failure, keep the last slide or clock only, retry after five minutes. Disabling hides the slide on next refresh, Core retains its last record. No download until enabled and polled.

### ST-08 · historický testovací plán / historical test plan

1. Po instalaci ověř služby a nezměněná PID zvuku a vstupu. Porovnej skladbu, obal, pořadí a celkovou délku fronty s webem.
2. Play, pauza, posun, další, předchozí, stop a znovu Play. Ověř zvuk a reakci na změny z webu. Osiris zůstává nezávislý.
3. Vyzkoušej oba palce, opakovaným klepnutím vrať původní hodnocení. Zapni a vypni promíchání.
4. Zruš potvrzení náhodné fronty. Skutečnou náhradu vyzkoušej jen po uložení původní fronty jako playlistu. Ověř počet, žádné automatické přehrání a následné Play.
5. Zapni Ambient, nastav krátkou nečinnost a zkontroluj fotografii, čas, datum, probuzení bez příkazu. Vrať běžné intervaly.
6. Při plánovaném výpadku Core ověř nedostupnost akcí a návrat bez opakování příkazu. Při nejbližším restartu zkontroluj obnovení bez autoplay. Poslech a dlouhodobá stabilita vyžadují skutečné zařízení.

## Final acceptance
See [ACCEPTANCE_0.5.md](ACCEPTANCE_0.5.md). Explicit pointer seek accepted on hardware; no need to reinstall the input bridge. Final ST-08F waived, not verified.

## Sokar Touch visual refinement / Vizuální úpravy (2026-12-23)
Owner approved ST-01–09, ST-11, ST-13–16. Eight controls in one row, web's 100 glyph, larger cover, clearer metadata and active states, DSD source format, local 24-hour clock, compact queue position, ambient title only with two-line limit and 18px inset, existing brand in upper right. ST-10 excluded (physical bezel); ST-12 Czech translations deferred. Photo provenance remains stored; applicable license obligations still apply to distribution. No Core, protocol, audio or input changes. Browser regression checks at 800×480 and 1024×600 added; CI and physical acceptance pending. / Schválené vizuální úpravy bez změny audia, Core a protokolu; fyzická akceptace a CI čekají.

## Sokar Touch follow-up ST-01 rev.2, ST-17–21
Physical acceptance of 05c0a62: 17 OK, ST-01 NOK (border), ST-11 unverified; all five functional checks OK. CI 51413119520 PASS. Dashed rectangular 100 button; silent successful commands, retain in-flight guard and errors without busy dimming. Player logo opens local power dialog, cancel or direct poweroff/reboot; ambient logo remains passive. Loopback POST with existing origin/header validation, strict action allowlist and one-shot guard; dedicated polkit logind authorization, no shell or Core changes. Physical power and visual acceptance pending. Installer adds polkitd if absent; uninstall authorization by removing /etc/polkit-1/rules.d/49-resoneth-touch-power.rules. No deployment.

## Follow-up acceptance 2026-12-23
Owner reported 10/10 OK for ST-01 rev.2, ST-17–21 and REG-01/02 on physical Sokar, including local reboot and shutdown. CI 51417877454 PASS (29dae9a). Optional boot splash documented in [SOKAR_SPLASH.md](SOKAR_SPLASH.md); independent of audio and Touch application.

## Sokar LCD ghosting investigation — 2026-12-24
ST-22–26 experimental scene isolation, hidden clock updates and forced repaint reverted at owner's request; physical tests did not resolve ghosting despite passing CI 51459529022 and 51460651939. Temporary renderer and clock relocation tests did not eliminate the original imprint; restore clock/date upper left. Direct RGB565 framebuffer test (800×480, 1600-byte stride), with Cog and terminal splash stopped, showed visible artifacts and owner reported residual rectangle corner after 120 seconds of geometric shapes followed by uniform gray. DSI mode 800×480 at 60.03 Hz, 30 MHz, no reported undervoltage/throttling. Suspect LCD retention/panel electronics or display driving compatibility; exact cause unconfirmed, Volumio comparison not performed. No boot, audio, input or Core changes. Close application workaround investigation; preserve approved Touch and splash functionality. Physical rollback acceptance pending.
