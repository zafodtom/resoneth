# Sokar Touch — 0.5.0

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
