# Library & Studio · 0.3.0-alpha.3

Vývojový prototyp na dev, bez nasazení. / Development prototype, no release or deployment.

## Rozsah / scope

- LIB-01/02/04, UI-01/02 · Přehled, interpret → album → skladby s volbou vydání, vyhledávání FTS, filtry, řazení, přepínání zobrazení. Studio loads separately at /studio, 60 rows per virtualized batch.
- LIB-06, ADM-03/04 · Ruční přírůstková nebo úplná indexace, posledních 20 úloh, kontrola zastavení mezi soubory. Single local scan, no scheduler. Cancellation retains committed batches. Re-run interrupted scans manually.
- MET-01/03/05/06 · Výběr původních tagů po novém načtení, technické parametry, vazby žánrů, kontrola chybějících polí, DR z tagů, rozpory u vydání. No waveform analysis or inferred album average. Validate DR methodology separately. Legacy fallback values cannot be distinguished from tags until full rescan.
- LIS-01/02/03 · Historie, čas podle zařízení a důvodu ukončení, hodnocení, oblíbené, ruční playlisty. Likes are favorites, skips stay neutral. Queue append uses existing revision checks and skips unavailable playlist items.
- ADM-01 · Core a stav zařízení, stávající párování a analytika. Existing LAN trust model and WS v1.
- Mimo rozsah / deferred: LIB-03/05/07, MET-02/04/07/08/09, LIS-04/05, ADM-02/05/06, UI-03.

## Databáze / database

Core requires a single writer process and local storage. Keep the existing music mount read-only.
Start with a consistent copy in a separate data directory. Never run two Core instances against one database.
Check available space for a full copy plus schema and WAL growth. On v1 or v2 startup Core checks SQLite and foreign keys,
uses SQLite backup to create a private sibling *.v1-<random>.sqlite or *.v2-<random>.sqlite, verifies it, then upgrades to v3 in one transaction.
Treat copies as private. Keep Synology backups. Do not copy a live SQLite file in isolation.
Verify the backup independently before rollout. Failure before commit leaves the old version intact. Later rollback requires stopping Core,
preserving the entire v3 data directory and starting the matching old Core with the verified pre-upgrade snapshot in a clean directory,
without v3 WAL/SHM. New writes since the snapshot will not be present there.

Česky: před přechodem ověřit obnovu oddělené kopie, volné místo a shodu UUID, front, historie, hodnocení a zařízení.
Nikdy nevracet samotný soubor do adresáře s aktivním WAL. Starší Core databázi v3 neotevře.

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

## Alpha 2

- První spuštění nad v2 vytvoří ověřenou kopii vedle databáze. Pro návrat zastavte Core, uchovejte celý adresář v3 a obnovte ověřenou kopii v2 v čistém adresáři se starší verzí. Změny po migraci v kopii nebudou.
- SQLite v3 adds jobs.total, genre_tree and genre_map.assigned. No v2 catalog rebuild. Existing aliases with a subgenre or changed normalized name count as assigned. An explicit identical assignment in v2 is indistinguishable from an automatic default.
- Procházet zobrazí používané žánry. Ve Struktuře založte např. Rock / Art Rock. V Přiřadit žánry vyberte původní názvy, cíl a zkontrolujte počet různých skladeb. Obnovení vrací interní mapování podle tagů.
- GET/POST genre-tree lists or creates main/sub pairs. POST genres/preview counts distinct tracks for aliases. PUT genres/batch updates up to 900 aliases atomically using main/sub or reset. Catalog accepts letter (A–Z or #), genre (main) and optional sub. Artists return covers. Albums return default_release, the lowest available release ID in the selection, falling back to the lowest ID for unavailable albums.
- POST player queue shortcuts accept append only with queue revision and scope catalog_artist, release, mapped_genre (optional sub) or playlist (playlist_revision required). An album shortcut uses default_release. Artist shortcuts include all credited editions. The scope is the whole item, independent of text search. No automatic start.
- Indexace nejdřív spočítá soubory. Odhad vychází z průměru od začátku úlohy. Zastavení čeká na aktuální čtení nebo transakci. Při výpadku databáze Core opakuje uložení selhání, indexaci pak spusťte ručně.
- GET /api/v1/health reports the current SQLite schema version. Health checks open the existing database and check file/directory access. Failure returns 503. This does not guarantee free disk space or test a full write transaction.
- Praktická akceptace alpha.2 čeká na schválené nasazení. Ověřit volbu vydání, vícediskové pořadí, frontu během poslechu, mapování, návrat v dlouhém seznamu a zrušení indexace. Zbývají také hodnocení, oblíbené a trvalé uložení playlistů.

## Alpha.3 – aktualizace a akceptace

1. Zastavit Core v Container Manageru, ověřit konzistentní zálohu celého datového adresáře a možnost obnovy. Zachovat .env, vlastníka dat a read-only mount hudby. Nepouštět dva Core nad stejnou DB.
2. Nahradit celý zdrojový strom ověřeným commitem dev, znovu sestavit image a spustit stávající projekt. Nepřepisovat data ani konfiguraci. Ověřit health: 0.3.0-alpha.3, SQLite v3, protokol 1. Agent není nutné aktualizovat.
3. Ověřit počty skladeb, historii, hodnocení, playlisty, frontu a párování před/po. Při problému zastavit Core a obnovit předchozí image; při potřebě obnovy DB použít konzistentní zálohu do čistého adresáře.

### Akceptační scénáře (zatím neprovedené na NAS)

- A3-01: řazení Mňága/Mr/Münchner/Myrkur, oba směry a více stránek; číslo skladby, interpret, DR a formát samostatně; sticky hlavička a filtry, návrat na pozici.
- A3-02: append, insert next, replace u interpreta, alba, vydání, skladby, žánru a playlistu; zachování aktuální skladby u append/insert; replace bez explicitního autoplay; revizní konflikt.
- A3-03: žánr/podžánr → alba/interpreti/skladby; filtry, vydání, návrat; smíšený interpret a album přidají pouze skladby žánru.
- A3-04: 1–4 obaly, dlouhé názvy, kompaktní dlaždice, focus klávesnicí, detail desktop/mobil, cesta bez kopírovacího tlačítka, rozestupy.
- A3-05: české známé historické zprávy, mounted/closed a chybějící telemetrie, dashboard desktop/mobil.
- A3-06: přehrávání, restart, zachování dat, kontrola verze a návrat na předchozí image.

Nastavitelné šířky, viditelnost, pořadí a ukládání rozložení sloupců UI-A2-13 až 16 nejsou součástí alpha.3. Praktická akceptace není nahrazena CI.
