# Library & Studio · 0.3.0-alpha.1

Vývojový prototyp na dev, bez nasazení. / Development prototype, no release or deployment.

## Rozsah / scope

- LIB-01/02/04, UI-01/02 · Přehled, interpret → album → vydání → skladby, vyhledávání FTS, filtry, řazení, přepínání zobrazení. Studio loads separately at /studio, 36 rows per catalog page.
- LIB-06, ADM-03/04 · Ruční přírůstková nebo úplná indexace, posledních 20 úloh, zastavení po dávce. Single local scan, no scheduler. Cancellation retains committed batches. Re-run interrupted scans manually.
- MET-01/03/05/06 · Výběr původních tagů po novém načtení, technické parametry, vazby žánrů, kontrola chybějících polí, DR z tagů, rozpory u vydání. No waveform analysis or inferred album average. Validate DR methodology separately. Legacy fallback values cannot be distinguished from tags until full rescan.
- LIS-01/02/03 · Historie, čas podle zařízení a důvodu ukončení, hodnocení, oblíbené, ruční playlisty. Likes are favorites, skips stay neutral. Queue append uses existing revision checks and skips unavailable playlist items.
- ADM-01 · Core a stav zařízení, stávající párování a analytika. Existing LAN trust model and WS v1.
- Mimo rozsah / deferred: LIB-03/05/07, MET-02/04/07/08/09, LIS-04/05, ADM-02/05/06, UI-03.

## Databáze / database

Core requires a single writer process and local storage. Keep the existing music mount read-only.
Start with a consistent copy in a separate data directory. Never run two Core instances against one database.
Check available space for a full copy plus schema and WAL growth. On v1 startup Core checks SQLite and foreign keys,
uses SQLite backup to create a private sibling *.v1-<random>.sqlite, verifies it, then adds the catalog in one transaction.
Treat copies as private. Keep Synology backups. Do not copy a live SQLite file in isolation.
Verify the backup independently before rollout. Failure before commit leaves v1. Later rollback requires stopping Core,
preserving the entire v2 data directory and starting the matching old Core with the verified v1 snapshot in a clean directory,
without v2 WAL/SHM. New writes since the snapshot will not be present there.

Česky: před přechodem ověřit obnovu oddělené kopie, volné místo a shodu UUID, front, historie, hodnocení a zařízení.
Nikdy nevracet samotný soubor do adresáře s aktivním WAL. Starší Core databázi v2 neotevře.

Tables and constraints are in core/catalog.py. Album identity uses normalized album artist and title.
Release identity additionally uses the relative folder, folding common CD/Disc/Disk number directories.
Compilation flags and OST labels are hints. Same-name albums can merge, different title tags can split releases.
A moved file can get a new ID. Only a successful nonempty scan with overlap can mark missing tracks.
An incomplete but readable mount may still affect availability. Existing queue entries are retained and may be unplayable.
No automatic deletion. Empty or disconnected sources leave availability unchanged.

## API a akceptace / API and acceptance

See /docs for request schemas. Under /api/v1/studio use GET overview, jobs, catalog, tracks/{id}, genres,
playlists and playlists/{id}. Catalog view is artists, albums, releases, tracks or history.
Use offset and limit (1–100), q, artist, album and release IDs (artist uses its credit text), genre, codec, status, sort, desc.
GET catalog returns total and items. PUT settings selects full scan, POST /api/v1/library/scan starts it,
POST jobs/{id}/cancel requests cancellation. PUT genres maps an existing alias.
POST playlists creates a list. PUT playlists/{id} requires revision, action and optional value.
A stale revision returns 409. All writes require JSON and X-Resoneth: 1.

Automaticky: testy migrace a návratu po chybě, API, prohlížeč nad syntetickými daty.
Prakticky čeká: oddělená kopie knihovny, shoda po obnově, české a vícediskové tagy FLAC/DSD, odezva na NAS,
fronta během indexace a vzhled na skutečném telefonu. Bez výslovného souhlasu nenasazovat.
