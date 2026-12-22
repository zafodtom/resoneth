# Windows Player 0.6.0 – acceptance

Hermiod, alpha.4: AC-WIN-06.1–10 all OK (FLAC 16/44.1, 24/96, 24/192, MP3, DSD conversion, WASAPI shared/exclusive, output selection, transitions, subjective quality). WIN-FIX-18.1–4 and 19.1–3, 19.5 OK. WIN-FIX-19.4 Core address migration not verified. Basic cache and UI accepted qualitatively. No bit-perfect or native DSD claim.

Owner deferred detailed cache, Core/SMB outage, handoff and remaining practical tests. Gapless implementation deferred. RC.1 adds release notification and simple diagnostics; practical acceptance 6/6 OK. Unsigned installer, manual installation from official GitHub release. No Core or Linux player changes in this RC.

Final RC.1 acceptance: RC-01–06 all OK per owner. Diagnostic: Core connected, WASAPI Shared, cache 5 files / 170.6 MB / 500 MB, ahead 10, library available, stopped. Actual newer-release notification remains unverified until a stable installer asset is published. CI RC.1 Checks #179 and Windows #15 passed. Final release CI tracked separately. No claim of exhaustive physical testing.
