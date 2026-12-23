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

## Implementation map / stav implementace

The following IDs identify code paths and separate limited coverage from owner acceptance. No claim of 131 independently passed tests.

| IDs | Implementation and boundaries |
|---|---|
| F01-01–02,09–10 | Fixed desktop grid, stable font weight, compact catalog, existing branding. Narrow navigation can scroll. |
| F01-03–08 | Icon titles from accessible labels, book icon, modal confirmations, settings and batch labels, list formatting and sentence boundaries. Exhaustive icon and content review pending. |
| F02-01–09 | Lazy artists and albums, genre and year scopes, independent tree and table input. Tree text uses catalog search, alphabet uses credit initials. |
| F02-10–20 | Sortable year, album column, shared article form including notes, inspector and multi-selection. Album-wide scope limited to one edition and 200 tracks. Table editor now in Tools. |
| F03-01–15 | Reuse v5 articles and per-language manual values, selected facts and provenance. Preserve hidden dates. No AI. Attribution remains accessible. |
| F04-01–10,14–18 | SourceDialog and SourcePanel, parallel lookups and individual failures, revision checks, direct save. Provider coverage depends on settings and supported entities. |
| F04-11–13 | Durable opt-in Discogs fields, not blanket storage of API responses. Genres and styles remain encyclopedia facts until a user edits catalog tags. |
| F05-01–07,11–14 | TrackForm, AlbumForm and Editor. Title, artist, album, album artist, genre, year, disc, position, composer, lyricist and conductor. Genre suggestions and confirmation. Audio characteristics read-only. |
| F05-08–10 | Partial. Exact numeric Discogs edition positions, title similarity and duration delta. User selects changed titles. Other per-track tags use separate multi-edit. No guess for vinyl sides, indexes or collisions. |
| F06-01–13 | Filter-specific headings and activation, append and queue menu on library rows. Bulk, genre and playlist contexts keep dedicated controls. |
| F06-14–17 | Same-edition fallback bounded to two siblings. Retain mosaics, lyrics, queues and transfer contracts. Original missing-cover case on NAS unverified. |
| F07-01–18 | Durable revision triggers, background worker, last-good snapshots, offline daily tip, live status and diagnostics. Web client reads combined payload on the existing polling interval. |
| F07-19–21 | Synthetic benchmark and race tests. End-to-end NAS latency and playback during a real scan remain open. |
| F08-01–16 | See [acceptance and recovery](ACCEPTANCE_0.7-0.9.md). Physical verification and release actions remain outside this run. |
