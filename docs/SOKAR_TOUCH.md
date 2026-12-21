# Sokar Touch — 0.5.0

ST-02B: independent Python standard-library HTTP server, no Core, MPD or pairing dependency. Run from repository root with PYTHONPATH=player/linux python3 -m resoneth_touch --port 8765. Open http://127.0.0.1:8765/ locally (Cog DRM). Stop with Ctrl+C. Stop any previous benchmark server first.

Only IPv4 loopback is bound; Host must match 127.0.0.1 and the actual port. Explicit route allowlist, no directory browsing, no arbitrary files or mutation API. /healthz reports HTTP service health only, not audio or Core health. Initial page explicitly indicates no player state connection. No credentials read. Assets are bundled with the package; future Ambient cache and state endpoints require explicit routes and separate validation. No external network calls.

Tests: PYTHONPATH=player/linux:. python -m unittest discover -s tests -p test_touch_server.py -v

ST-02C/E will integrate systemd and installation; ST-03/04 add actual player state and controls; ST-05/06 add Ambient. No deployment in ST-02B. Audible continuity deferred to ST-08.

## ST-02C/D — service templates
Two optional units: resoneth-touch.service and resoneth-kiosk.service. Both use a dedicated non-root resoneth-touch account, separate from the audio agent. Kiosk has video/render/input groups, private runtime and persistent home, D-Bus session, bounded HTTP readiness check and direct DRM. Both restart after five seconds, independently of MPD and Player Agent. Kiosk Wants HTTP but does not bind its lifetime to it. No audio group or MPD dependency. Server has no device access. ST-02E must create account, install package under /opt/resoneth-touch/resoneth_touch and readiness script at /opt/resoneth-touch/wait_http.py, install Cog and dbus-run-session, and explicitly enable units only on selected touch devices. No changes to existing audio units. Actual systemd DRM access without interactive login, sandbox compatibility and recovery after HTTP outage must be validated on Sokar; static tests are not hardware acceptance. If a browser error page persists after HTTP recovery, add bounded kiosk recovery in subsequent integration. Do not enable on Osiris.
