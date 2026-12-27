# Resoneth 0.9.0-alpha.12 — GUI Refinement & Stabilization

Implementation candidate committed; baseline Checks passed (5619f48, run 51933561915); maintenance Checks passed at 865d171 (run 52022997560); remaining GUI acceptance open; HTTPS accepted. Baseline alpha.11 08a52ca. Dev only; owner deployed HTTPS candidate; no merge, tag or release. Trimenor applies. Preserve SQLite v6, API v1, read-only audio, playback, queue, history, ratings, playlists and client compatibility.

## Requirements

- GUI-01: Align all queue header actions at right.
- GUI-02: Remove redundant source sections and artist sections in album/track reader; preserve required attribution and Studio provenance.
- GUI-03: Single lyrics search button; retain LRCLIB and synchronization.
- GUI-04: Remove queue up/down buttons; retain drag and removal.
- GUI-05: Browser title reflects selected player's track title, artist and playback state (track before artist).
- GUI-06: Favicon from existing Resoneth symbol.
- GUI-07: Save playlist dialog: destination, conditional new name, cancel/save; preserve order and always preserve duplicates; omit count/order text and duplicate checkbox.
- GUI-08: Clear stale errors on verified recovery, isolate player errors, retain ongoing errors and diagnostics.
- GUI-09: Shared 100 random tracks icon across web.
- GUI-10: Narrow album tip card, preserve cover and height, queue action beside cover; adjacent quick actions proposed in approved plan.
- GUI-11: Repair history columns, day group rows, sticky header, long names and compact rows; retain filters and ratings.
- GUI-12: Compact provider table, toggles, test actions, reorder priorities by drag; preserve configuration and communication behavior.
- GUI-13: Studio track entry resolves album artist, album, release and disc context, expands tree, selects track, clickable breadcrumb; preserve global track mode.

## Stages
E00 audit/docs; E01 GUI-05/06/08/09; E02 GUI-01/02/03/04/07; E03 GUI-10/11; E04 GUI-12; E05 GUI-13; E06 regression, version, documentation and final CI. Group implementation into substantial commits; evaluate CI at end.

## Acceptance (pending)
AC12-01 player layout; AC12-02 queue drag/remove/save/random; AC12-03 lyrics search and sync; AC12-04 title/favicon; AC12-05 new/existing playlist and order; AC12-06 recovery and persistent errors; AC12-07 overview layout and speed; AC12-08 history columns/day groups/filters/ratings; AC12-09 provider controls and priorities; AC12-10 Studio entry from all relevant screens; AC12-11 compilations/multidisc/releases; AC12-12 Osiris/Sokar/Hermiod/Seth compatibility; AC12-13 data and performance preservation. Browser layout regression tests required; physical acceptance separate.

## Deferred
DIAG-01–08 (batch retries, waiting reasons, job identity, duplicate requests, API error details, provider status semantics, error classification, statistics); FIX-14/18/20/42. No AI, paid requests, new lyrics providers, schema changes or unrelated audio changes. No deferred implementation.

Owner-approved maintenance exception (2026-12-26): explicit SoXR for the Linux Player template, direct ALSA preserved; [DSD128 acceptance](ACCEPTANCE_0.7-0.9.md#dsd128-resampling-2026-12-26). No version bump, production deployment or merge.

### Owner acceptance corrections (rev. 2)

- GUI-01: status text left of the three contiguous right-aligned queue actions.
- GUI-02: hide provenance and license details in player reading mode; retain them in Studio and storage. Review provider attribution obligations before public release.
- GUI-05/07: updated requirements above supersede the original defaults.
- GUI-11: shared explicit history columns, full-width day separators, populated browser geometry regression.
- Final CI and owner visual recheck required before deployment.

### Maintenance audit (2026-12-26)

- GUI-13: retain the selected album in the paginated artist tree and mark its ancestor album when a release is selected (2fb803d). Browser assertion added in a006cc7, responsive tree setup corrected in 2c4af98, and active artist expansion fixed in 865d171. Checks 52022997560 passed. Full out-of-page and release-entry acceptance remains open.
- GUI-08: inspected player-scoped action notices and clearing on a new action. Recovery scenarios still require verification; no speculative behavior change.
- FIX-14/18/20/42 and DIAG-01–08 remain explicitly deferred. No alpha.13 implementation.
- Baseline Checks 51933561915 passed at 5619f48. Do not transfer that result to later commits. Physical DSD and storage checks remain separate.

CZ: Oprava kontextu Studia a doplnění testu; CI 52022997560 úspěšné; praktická akceptace dosud neověřena.


### HTTPS-01–06 · owner-approved maintenance (2026-12-27)

- HTTPS-01: audited Core LAN guard (Origin compared to internal HTTP scheme; no Referer or CORS middleware), WebSocket host and bearer check, Docker launch, browser relative URLs and native client transport.
- HTTPS-02/03: explicit immediate socket-peer trust, strict forwarded scheme/authority, unchanged JSON mutation and host guards, exact semantic Origin including port; WebSocket Origin guard when present. Default trust disabled. No trust in X-Forwarded-For/Forwarded.
- HTTPS-04/05: preserve HTTP clients and private LAN; [deployment/configuration and compatibility audit](CORE_PLAYER.md#https-behind-a-trusted-reverse-proxy-alpha12--https-0106). No client or database migration.
- HTTPS-06: regression suite `tests/test_reverse_proxy.py` covers direct/proxied HTTP, trusted HTTPS, static assets, API mutations, redirects, host/scheme/port mismatches, malformed/duplicate headers, spoofed peer and headers, disabled trust and authenticated WebSocket. Local Python full suite: 213 tests passed before the additional entry-point regression; focused HTTPS suite: 8 tests passed after it. Frontend Node tests: 9 passed. CI and actual DSM topology/browser/device acceptance pending; record exact workflow result separately.
- Physical DSM, mixed content and all device checks are not yet verified. No auto-deployment, DSM change or merge.

### HTTPS shared-peer follow-up
Explicit HTTPS origin allowlist with actual Host matching for Docker shared gateway; no forwarded trust in this mode. Correct Core version constant to alpha.12. CI and physical DSM acceptance passed for 537a990. / Režim sdílené brány: CI a praktická akceptace úspěšné.

#### HTTPS final acceptance (2026-12-27)

- Tested implementation: 537a9901c8e237cbb9a218cb59af6ae99155ffcd. Checks run 52028286196 and Windows Player run 52028286181 completed successfully.
- Owner rebuilt and deployed Core; health reports alpha.12, protocol 1, schema 6, touch 1.
- Owner-provided PowerShell results: HTTPS same origin 200; foreign origin 403; HTTP proxy 200; direct HTTP 200; direct spoofed forwarded headers with HTTPS origin 403; incorrect origin port 403. All six expected outcomes passed.
- Owner subsequently confirmed all practical checklist items work. Individual browser redirect traces were not supplied; shared-peer mode does not attest TLS or rewrite internal scheme. Keep trusted proxy IPs empty for shared peers and Core private.
- HTTPS maintenance closed on owner acceptance. This does not close unrelated GUI, audio or storage acceptance items. No merge or release performed.

CZ: Všech šest síťových testů a praktická kontrola uživatelem úspěšné; HTTPS údržba uzavřena. Ostatní akceptační položky nejsou tímto automaticky uzavřeny.

### GUI-08 maintenance follow-up
Queue operation warnings and recoverable queue read errors separated in 12e7370. Browser regression for failed edit followed by successful authoritative reload added in 7cc92f6. Final Checks passed at 702fa6f (run 52029672584); physical GUI recovery acceptance remains open. No deferred features implemented.

### Maintenance closure
Development maintenance closed at tested code baseline 702fa6f13fdd504cba53fa3e3b1a89f19bc41385: Checks 52029672584 passed Python, frontend tests/build and Studio browser smoke including GUI-08. HTTPS owner acceptance recorded above. Remaining physical GUI and extended audio/storage checks remain open, not falsely marked passed. FIX-14/18/20/42 and DIAG-01–08 remain deferred. Next phase is documentation of owner-approved alpha.13, not implementation. No merge, tag or release.

CZ: Vývojová údržba uzavřena, CI úspěšné. Zbývající fyzické kontroly zůstávají otevřené; následuje specifikace alpha.13.
