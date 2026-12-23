# 0.9.0-alpha.10 · Stabilizace a výkon / Stabilization and performance

## F00 · 2026-12-23
Baseline dev 29dae9a, Checks 51417877454 PASS. Alpha.9 rev.2 and Touch are historical baselines. This is the implementation target, not test evidence.
Studio shares the catalog with Control. Workspace duplicates actions and root selection cannot close. SourcePanel has independent preview and review flows. Encyclopedia limits Discogs selection via discovery and a timed external_fields cache stripped by backup. Studio overview aggregates the full catalog on demand. Preserve offline reads, confirmed identities, manual priority, media and client contracts.

## Rozsah a akceptace / scope and acceptance
Order F03 → F04 → F05 → F02 → F06 → F01 → F07 → F08. Test each changed contract and log remaining work in ACCEPTANCE_0.7-0.9.
- F03 01–15: shared typed artist, album and track content, omit empty and ambiguous fields, compact attribution, preserve languages, provenance, notes and manual edits on migration.
- F04 01–18: explicit parallel discovery, independent results and errors, reuse IDs, modal mismatch, single save with conflict checks. Persist selected Discogs catalog facts including genres and styles separately from transient responses. No automatic external lookup at playback.
- F05 01–14: internal tags, genre suggestions, multi-edit and edition comparison by disc, position, title and duration. No implicit uncertain matches or audio writes.
- F02 01–20: collapsible lazy artist, genre and year trees, predictable filters, sortable year, album column, direct inspectors and stable selection across tabs.
- F06 01–17: unique active section, compact catalog, direct append, menu for queue and playlist operations, retain targets, mosaics, lyrics and transfers. Investigate artwork.
- F01 01–10: stable header, labelled controls, application dialogs, compact texts and navigation, retain themes.
- F07 01–21: RAM and SQLite snapshots by section, durable invalidation, background refresh with daily reconciliation, stable tip, live players separate, last-good fallback and timing with 22,500 tracks.
- F08 01–16: regression suite, migration and restore, client compatibility, CI, ZIP and owner checklist. Only dev. No deployment, merge, tag or release.

Mimo rozsah / deferred: AI, new themes, media redesign, file writes, synchronized rooms. Physical acceptance pending.
