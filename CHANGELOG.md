# Changelog

## 0.9.0-alpha.19 · Stabilization & Refinement · dev

- Sdílený transakční editor alba a skladeb, porovnávání poskytovatelů a sedmikrokový import s odděleným rozhodnutím o originálech.
- Bezpečné append Singles s žurnálem, shodná geometrie knihovny a playlistů, kompaktní filtry, vnořené dialogy, galerie a stav Playeru.
- Shared metadata drafts, safe Singles append and retirement, responsive UI, catalog/playlist filters, localized values. SQLite v8, protocol 1; audio unchanged.
- [Evidence and remaining acceptance](docs/ALPHA19_B.md), [Thor upgrade and rollback](docs/ALPHA19_THOR.md). No deployment, merge or release.

## 0.9.0-alpha.18 · dev · blocks A/B

- SQLite v8 a fyzická alba, typy, více disků, vazby interpretů a obnova ze starších verzí.
- Osmikrokový import s jedním zdrojem, potvrzením publikace a samostatným rozhodnutím o originálech.
- Strom Studia, systémové playlisty podle hodnocení, API tří tipů, DR pro album i knihovnu a index prvního zobrazení skladeb.
- Tři nezávislé tipy; DR u Playeru, knihovny a alba; jednotná historie a filtrovaný výběr/kopie playlistu, oddělená identita homonym. / Three tips, shared filters and playlist selection, canonical artist keys, Player/DR UI.
- Physical album migration, resumable import, shared playlist selection and DR lifecycle. [A/B verification](docs/ALPHA18_B.md). No deployment or release.

## 0.9.0-alpha.17 · dev

- Rychlejší katalog a náhled importu, samostatné originály, obnova pohledů, playlisty, vícedisková alba a mobilní Control.
- Catalog and preview performance, independent cleanup, navigation, playlists, multidisc and responsive Control. [Evidence](docs/ALPHA17_RESULTS.md). Protocol 1, SQLite v7.

## 0.9.0-alpha.16 · dev
- Obnova po přerušení úklidu bez automatického pokračování v mazání. / Interrupted cleanup requires a fresh decision.
- Import v Nástrojích: příprava na pozadí, úpravy skladeb, rok, porovnání zdrojů, PNG, vložené obaly, CUE/LRC a samostatná správa originálů.
- Background preparation, inline bulk edits, shared profiles, artwork policies, scoped cleanup and progress. Physical acceptance pending.

## 0.9.0-alpha.15 · Player acceptance fixes · dev candidate

- Synchronize selected device header and Player state; prepared duration and unknown queue count.
- Filter Wikidata candidates with preview-compatible type checks; localize provider errors, counts and formats.
- Distinguish search editions and explain replacement of destination queues. Preserve alpha.14 import and schema/protocol.
- [Acceptance and remaining physical checks](docs/ALPHA15.md).

## 0.9.0-alpha.13 · Library Ingest & Quality Management · dev candidate

- Resoneth DR v2 track and album estimates calibrated on four synthetic tagged FLACs during ingest and on-demand read-only catalog measurement. Existing DR tags remain independent pending reference validation.

- SQLite v7 additive import schema, working directory exclusions and scan/backup gates.
- Opt-in isolated Import Worker, persistent drafts, explicit preview/confirmation, candidate comparison and verified staged FLAC tag editing; Studio import workspace.
- No-clobber additive publication, durable receipts, reconciliation and explicit pre-commit rollback; source files retained. Read-only canonical DSF structural checks (not decoded integrity or write approval).
- Not complete: verified DR, DSD writeback, replacement, old-release backup/restore, full provider/material workflow and physical NAS/Player acceptance. Default library remains read-only.

## 0.9.0-alpha.12 · GUI Refinement & Stabilization · dev

- Queue controls, playlist dialog review, lyrics search and reader cleanup.
- Dynamic title, favicon, shared random sample icon and player-scoped errors.
- Compact overview and history, provider priority drag ordering, contextual Studio entry.
- Linux audio maintenance: select SoXR Very High with two requested threads for required resampling; retain direct ALSA and unforced PCM format. DSD128 playback improvement physically measured on both reference players, Osiris listening accepted; extended acceptance pending. / Oprava převzorkování DSD128 bez vynucení výstupu PCM.
- HTTPS reverse proxy: explicit trusted socket peers, Origin/Host and JSON guards retained, WebSocket Origin protection and unchanged direct HTTP; [configuration](docs/CORE_PLAYER.md#https-behind-a-trusted-reverse-proxy-alpha12--https-0106). / Oprava HTTPS přes reverzní proxy, bez povinné migrace klientů.
- Browser regression assertions added; CI and owner acceptance pending. SQLite v6 and API v1 unchanged.

## 0.9.0-alpha.11 · Data & Experience Refinement · dev

- Edice ve společné složce, řízené sloučení CD ve Studiu se zálohou, původ a ochrana změn importovaných polí, sjednocení kontextových tlačítek.
- EN · Edition-aware indexing, reviewed disc joins, field attribution and conflict protection, shared sizing and hints for web actions.
- SQLite v6 se zálohou, ruční prázdné hodnoty, identity a role. Rozpoznání CD a edic, výběr obalů a přehrání konkrétního vydání.
- Sdílené profily a výběr dostupných údajů z více služeb, úpravy po polích, kontrola revize. Studio přebírá hromadnou editaci.
- Nálezy vedou k opravě ve Studiu. Rozhodnutí u shodných otisků lze vrátit. Změna skupiny vyžaduje novou kontrolu.
- Historie po dnech, palce, živé seznamy pod Playlisty a šest oddílů globálního vyhledávání přes Ctrl+K. Přehrávač má ovládání fronty v záhlaví.
- EN · Development build only. Schema upgrade requires a private snapshot. Read the [audit](docs/ALPHA11.md) and [verification and recovery notes](docs/ACCEPTANCE_0.7-0.9.md) before practical acceptance.

## 0.9.0-alpha.10 · dev
- Stabilní navigace, úpravy v inspektoru, strom podle žánru a roku, fronta a playlisty. Tabulkový editor je v Nástrojích.
- Vlastní výběr katalogových údajů a názvů skladeb, trvalé uložení potvrzených hodnot a hlídání konfliktů. Nové interní tagy a kontrola nových žánrů.
- Přehled v RAM a SQLite, diagnostika a denní kontrola. Živá předvolba indexace.
- EN: See [scope](docs/ALPHA10.md) and [verification and upgrade](docs/ACCEPTANCE_0.7-0.9.md). Development candidate only.

## 0.9.0-alpha.9 · Unified Experience / dev
- Revize 2 přidává stálý tip, kompaktní katalog a strom, výběr 100 skladeb, úplný text s LRC, český překlad a volitelné mapování, výběr údajů do místní encyklopedie a zálohu fotografií. Přibyl vlastní obal playlistu a nastavení kompatibilních displejů.
- Revision 2 adds local-only article reads, explicit field selection with provenance, licensed portrait backup, a full lyrics tab, playlist covers and device-specific Touch settings. Owner acceptance remains open.

- Unified web navigation, overview player cards, target selection, library and Studio workspace.
- Playlist management, queue saving, direct catalog/history append and revision-checked ordering.
- Separate library tools, system settings and communication diagnostics; improved filtering and request-state handling.
- Czech UI; existing themes and history retained. Checks #375 and #376 passed; owner acceptance and remaining targeted regressions pending. No deployment or release.

## 0.9.0-alpha.8 · Studio Preview / dev
- Osm sekcí, samostatné Studio, strom interpreta, detail alba s preferovaným vydáním, bezpečná úprava celého alba s jedinou edicí (do 200 skladeb), editace žánru přímo v tabulce, oddělené poznámky, encyklopedie a získávání údajů.
- One-action lookup for confirmed and missing links, independent candidate confirmation and opt-in MusicBrainz. Preserves stored identities, read-only media, protocol 1 and schema 5. NAS acceptance pending.

## 0.9.0-alpha.7 · development
- Studio → Editor knihovny přidává pracovní plochu S01/S02, prohlížení po větvích, diskografii interpreta, základní editaci skladeb a přístup k externím údajům.
- The new Studio workspace uses existing catalog and revision-checked editing APIs. The original dashboard, Library, Player and media files are unchanged.
- Studio umožňuje zapnout a vypnout volitelné služby, opakovat ověření po chybě přihlášení a filtrovat úplnost jednotlivých polí podle zdroje.
- Added a server-side Discogs token file option, parallel confirmed-ID detail loading and a transient artist discography preview with ordered fallback. See [setup and source notes](docs/EXTERNAL_SERVICES.md).
- Společné řízení požadavků pro vyhledávání, testy služeb a přímé načítání. Studio zobrazuje stav i pro Wikidata, Wikipedii, Commons, Cover Art Archive a LRCLIB.
- Enrichment checks source-specific deadlines, skips exhausted detail retries and reads 128 keys at a time. Progress is still saved after each entity. Missing Wikidata mappings are checked again after seven days.
- Studio porovnává skladby, časy, formát a katalogové číslo. Umožňuje odmítnout a obnovit kandidáty, zvolit rozsah obohacení a zkontrolovat změněná automatická propojení.
- Search configured providers concurrently. Reserve a short retry window for manual requests, retry due details independently per provider and strip transient Discogs values from SQLite snapshots.
- Show event counts, retry countdowns, numeric quota headers and the client product in diagnostics. Keep authorization, URLs and response contents out of the export.
- Confirmed Discogs, TheAudioDB and iTunes IDs can load bounded text details on demand in Encyclopedia and Studio, with provider attribution and direct source links. iTunes album/digital-edition candidates can be reviewed and manually confirmed.
- Raw provider payloads stay transient and never replace manual articles or saved enrichment. Core shares request limiting and outage protection across discovery and on-demand details.
- Studio shows provider configuration and offers connection tests with fixed non-library queries. API tests return status only; credentials remain in private Core environment configuration.
- Integration coverage verifies iTunes provider checks without secret disclosure, candidate confirmation, confirmed-ID display, attribution, omitted artwork and non-persistence.
- Communication diagnostics persist a bounded privacy-safe history across Core restarts; Studio shows the latest 250 entries and can clear the persisted log.
- Studio can set separate candidate-provider priorities for artists, albums and releases. The setting affects manual lookup order only; MusicBrainz automatic confirmation rules stay unchanged.
- Provider candidates show an evidence-weighted score, coverage and matching/conflicting fields. Missing evidence is excluded from scoring and all alternative IDs still require manual confirmation. Full EXT-01–09 verification and owner acceptance remain in progress.

## 0.9.0-alpha.6 · Web a diagnostika / Web and diagnostics

- Přehrávač, Knihovna a Studio. Volba cíle pro jednu akci, údaje přímo na záložkách, kontextové detaily, hromadné úpravy v dialogu, správa žánrů, duplicity a místní čas statistik.
- Studio → Komunikace. Posledních 250 událostí v RAM, filtr a export. Automatické opakování dočasných chyb dávky a porovnání kandidátů.
- Core and web only. Three views, temporary queue targets, catalogue editing, local statistics, provider diagnostics, review and bounded retry. Existing database schema and native clients unchanged.

## 0.9.0-alpha.5 · Hudební encyklopedie / Music discovery
- Studio search, review queue, opt-in exact edition links, resumable enrichment, Wikipedia introductions, attributed portraits and fallback covers. On-demand LRCLIB text and LRC in Studio and web Playback. Schema 4 and player protocol 1 unchanged. No production acceptance.

## 0.9.0-alpha.4 · Identity regression fixes
- Ignore validated MP3 Xing/Info seek frames. Preserve notes through complete manual artist and non-compilation album renames to unused names, including reset.

## 0.9.0-alpha.3 · Acceptance build
- Internal edition cover uploads and reset, quality after overrides, browser editing flow, bulk rollback, preferred release and additional signature tests.

## 0.9.0-alpha.2 · Audit
- Preserve edition identity on complete unambiguous directory moves. Protect native payload replacements. Opt-in refresh of confirmed MusicBrainz facts after 30 days. Include version helper in Windows test build.

## 0.9.0-alpha.1 · System Management
- System overview, component build reporting, manual release check, statistics and private snapshot/isolated restore CLI.

## 0.8.0-alpha.1 · Music Encyclopedia
- Local CZ/EN articles and notes, MusicBrainz ID preview and offline copy, sidecar/embedded lyrics, synchronized web lines.

## 0.7.0-alpha.1 · Library Management
- SQLite v4, incremental signatures, internal field previews and reset, genre merge, release and cover selection, duplicate report. First baseline scan required.

## 0.6.0 — Windows Player
- WPF Windows player, WASAPI shared/exclusive, disk cache, DSD-to-PCM, tray and media controls.
- Custom smooth seek, readable tooltips and verified settings persistence.
- Stable GitHub release checks at startup and from tray; user installs manually. Simple copyable diagnostics.
- Alpha.4 practical audio and UI acceptance recorded in docs/ACCEPTANCE_0.6.md. Gapless and remaining resilience tests deferred; RC acceptance 6/6 OK. No Core/Linux changes.


## 0.5.0 — 2026-12-22 · Sokar Touch & Ambient
- Live controls, guarded seek, ratings, reversible shuffle and confirmed random replacement without autoplay. Exclude dislikes from Studio random samples too.
- Optional Ambient with Core-prepared photos, offline cache, clock and Studio settings. Core and Touch update only, no migration from 0.4.0. Functional acceptance complete; final stability, offline and acoustic checks waived, not verified. See docs/ACCEPTANCE_0.5.md.
- Optional independent Cog/WPE kiosk and loopback HTTP service, opt-in I2C/uinput bridge for the tested clone DSI panel, explicit pointer seek with regression coverage.

## 0.4.0 — 2026-12-21
- Independent Osiris and Sokar playback, shared library and history.
- Osiris 20×4 LCD, large idle clock, opt-in GPIO Play/Pause.
- Full queue handoff in all nine source/destination state combinations, no confirmation, web follows destination; revision checks, GPIO fencing and rollback retained.
- Functional acceptance completed; deferred acoustic, outage and endurance checks documented in docs/ACCEPTANCE_0.4.md.
- SQLite v3 and protocol 1 unchanged. Upgrade Core and both Agents from older releases; OS-09E installations need only Core version refresh.

## 0.3.0 — release candidate (pending final NAS acceptance)
- Consolidates Library & Studio alpha.1–4: catalog, indexing, genres, metadata/DR checks, history, ratings, playlists, bulk queue operations, random selection and album tip, queue-to-playlist and responsive navigation.
- SQLite v3 and protocol 1 unchanged from alpha.4; no Agent update or reindex required.
- Practical acceptance: update 13/13 OK; 45 passed, 1 failed, 12 not verified. See docs/STUDIO_0.3.md.
- Compact album tip, save icon, non-layout-shifting confirmation and inline playlist dialog errors. Practical retest pending.

## 0.3.0-alpha.4 — development
- Preserve Studio navigation and scroll across Player switches; compact icon queue menu and Czech historical scan messages.
- Bulk selection across filtered catalog pages with three queue operations; grouped artist/release selection in one Core request.
- Studio music selection: up to 100 distinct available random tracks, no autoplay; random album tip on overview entry.
- Save the entire Core queue as a new playlist, preserving actual order and duplicates with revision check and atomic rollback; offline supported.
- Shared responsive header with unchanged logo, segmented navigation and device availability.
- SQLite v3 and protocol v1 unchanged; no Agent update. NAS acceptance pending.

## 0.3.0-alpha.3 — development
- Studio: accent-insensitive catalog ordering, sticky sortable headers and separate track number, artist, format and DR columns.
- Three queue operations: append, insert next and replace without explicit autoplay; genre-scoped artist and release selections.
- Genre browsing, filtered editions, compact artwork mosaics and track detail, Czech status labels and compact dashboard.
- SQLite schema v3 and protocol v1 unchanged. Practical acceptance pending; no NAS deployment or main merge.


## 0.2.1 — development
- Compact Web Playback, SVG controls, smooth estimated progress and readable source/output formats.
- Context tabs (artist, album, track, library); search can append or insert track, album or artist.
- Distinguish unavailable MPD control from running ALSA audio. No audio/agent or protocol changes.
- Initial NAS acceptance 12/12; follow-up: source-only hero, single player selector, non-destructive track selection, queue shuffle toggle, optimistic moves, pointer drag/drop and expandable queue.
- Follow-up acceptance: 28 passed, 1 failed, 6 not verified. Removed unsolicited whole-library shortcut; added upcoming-entry removal, reversible shuffle, drag preview/edge scrolling and virtualized rows. Second practical acceptance: 34 passed, 8 skipped, no failed checks. Final UI refinements preserve queue viewport on expand/collapse and reserve a fixed saving indicator in the header; re-test pending.

## 0.2.0 — 2026-12-20
- Verified single-player Core, Linux Agent and web playback baseline.
- Read-only NAS catalog, incremental scan, master queue and bounded MPD window.
- Pairing, reconnect, history, ratings and basic Studio.
- See docs/ACCEPTANCE_0.2.md for practical results and limitations.
- Multi-player hardware, display, clean installation and longer outages remain pending.
- Promotion changes version labels and documentation only; protocol remains v1.

## Sokar Touch visual refinement / Vizuální úpravy (2026-12-23)
Owner approved ST-01–09, ST-11, ST-13–16. Eight controls in one row, web's 100 glyph, larger cover, clearer metadata and active states, DSD source format, local 24-hour clock, compact queue position, ambient title only with two-line limit and 18px inset, existing brand in upper right. ST-10 excluded (physical bezel); ST-12 Czech translations deferred. Photo provenance remains stored; applicable license obligations still apply to distribution. No Core, protocol, audio or input changes. Browser regression checks at 800×480 and 1024×600 added; CI and physical acceptance pending. / Schválené vizuální úpravy bez změny audia, Core a protokolu; fyzická akceptace a CI čekají.

## Sokar Touch follow-up ST-01 rev.2, ST-17–21
Physical acceptance of 05c0a62: 17 OK, ST-01 NOK (border), ST-11 unverified; all five functional checks OK. CI 51413119520 PASS. Dashed rectangular 100 button; silent successful commands, retain in-flight guard and errors without busy dimming. Player logo opens local power dialog, cancel or direct poweroff/reboot; ambient logo remains passive. Loopback POST with existing origin/header validation, strict action allowlist and one-shot guard; dedicated polkit logind authorization, no shell or Core changes. Physical power and visual acceptance pending. Installer adds polkitd if absent; uninstall authorization by removing /etc/polkit-1/rules.d/49-resoneth-touch-power.rules. No deployment.

## Sokar Splash final — 2026-12-23
Owner approved terminal v3 (original large glyph, SOKAR/RESONETH, animated indeterminate indicator, by zafod; no initialization caption). Graphic fbi boot physically verified: no rainbow, console or login; service started 17.9 s, stopped cleanly 22.4 s, Touch loaded 44.4 s; four main services active, zero failed units. Terminal prototype visible for 21 seconds; Unicode and layout verified on LCD, final v3 visually approved. Early tty experiment blocked boot and was recovered using systemd.mask; do not repeat or add early console hooks. Optional installer migrates prototype to bounded nonblocking terminal service after graphic stop; no new dependencies, no audio changes. Integrated installer/reboot and repeat playback acceptance remain pending. / Finální vzhled schválen, integrovaná instalace a opakovaný restart dosud neověřeny.

## Sokar LCD ghosting investigation — 2026-12-24
ST-22–26 experimental scene isolation, hidden clock updates and forced repaint reverted at owner's request; physical tests did not resolve ghosting despite passing CI 51459529022 and 51460651939. Temporary renderer and clock relocation tests did not eliminate the original imprint; restore clock/date upper left. Direct RGB565 framebuffer test (800×480, 1600-byte stride), with Cog and terminal splash stopped, showed visible artifacts and owner reported residual rectangle corner after 120 seconds of geometric shapes followed by uniform gray. DSI mode 800×480 at 60.03 Hz, 30 MHz, no reported undervoltage/throttling. Suspect LCD retention/panel electronics or display driving compatibility; exact cause unconfirmed, Volumio comparison not performed. No boot, audio, input or Core changes. Close application workaround investigation; preserve approved Touch and splash functionality. Physical rollback acceptance pending.

## Unreleased — alpha.14 development

- Preflight / kontrola před nasazením — stale preview rejection, background analysis serialization, one-shot cleanup with original file identity and mixed album field editing. Older journals retain sources.

- Reuse previously verified PCM evidence for confirmed FLAC import; verify encoded payload and STREAMINFO after tag edits without decoding again.
- Reuse unchanged verified draft analysis by source SHA256; include staging operation timings in durable receipts.
- Remove CPU quota from the opt-in Worker Compose for DSM compatibility. No production deployment.
- Fast encoded FLAC preparation when DR tags are complete; optional deep validation.
- Worker-only vectorized DR measurement, missing-tag writeback to new FLAC copies, read-only catalogue DR fallback and provenance.
- Infer conservative draft metadata from existing tags, explicit folder/track conventions and assigned genre aliases.

- Alpha.14 development / série 3: importní porovnání externích vydání a pozic skladeb, ruční mapování, bezpečný výběr faktických metadat a nezávislé potvrzení identity (MusicBrainz recording ID). E04 částečně; rozšířené kredity a obaly zbývají.

- 0.9.0-alpha.14 development candidate: Tools-first import workspace, autosaved shared metadata, compact tracks, explicit licensed-source cover selection, local/embedded artwork, track credits, transient lyrics lookup, global missing-DR batch, actual file progress, import history and separately confirmed source cleanup. Current candidate not deployed or released.


## Alpha.18 B · candidate handoff

[Audit 46 ID and AT-01–14](docs/ALPHA18_B.md). Block B follows the verified A checkpoint. Canonical person keys in catalog preserve legacy raw name links; playlist filter and selected item IDs share selection across copy and playback. Exact-head CI and archive evidence are supplied with the pinned candidate, not inferred from documentation. Owner-only migration and practical acceptance; no deployment, merge, tag or release.
