# Library & Studio · 0.3.0

Release candidate on dev; final NAS acceptance pending before release. Historical alpha acceptance sections retained.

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
- At alpha.2, POST player queue shortcuts accepted append only with queue revision and scope catalog_artist, release, mapped_genre (optional sub) or playlist (playlist_revision required). An album shortcut uses default_release. Artist shortcuts include all credited editions. The scope is the whole item, independent of text search. No automatic start.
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


## Alpha.4 – aktualizace a akceptace

Použijte stejný postup zálohy a úplné výměny zdrojového stromu jako u alpha.3. Zachovejte .env, celý datový adresář, UID/GID a read-only mount hudby. Zastavte Core před zálohou, ověřte možnost obnovy. Nepouštějte dva Core nad stejnou DB. V Container Manageru sestavte image z ověřeného commitu dev; health musí hlásit 0.3.0-alpha.4, SQLite v3, protokol 1. Agent se nemění. Nevyžaduje se nová indexace. Při návratu použijte předchozí image; pokud je nutná obnova dat, obnovte konzistentní zálohu do čistého adresáře, změny od zálohy budou ztraceny.

### Akceptace A4 (OK/NOK/N/A, poznámka u NOK)

- A4-01a: health, verze, schéma, protokol; porovnat počty katalogu, historie, hodnocení, playlistů, fronty a zařízení před/po.
- A4-01b: Studio → Player → Studio, zachovat sekci, filtry, řazení, pozici dlouhého seznamu; také zpět/vpřed prohlížeče.
- A4-01c: ikona fronty, tři operace, krátký popisek Vyčistit a přidat, Escape; české historické zprávy a stavy zařízení.
- A4-02a: zaškrtnout více skladeb přes stránky, zrušit výběr, změnit filtr; Vybrat vše respektuje filtr.
- A4-02b: interpreti, alba, vydání v seznamu; hromadné append/insert/replace, bez duplicit z překryvu skupin, respektovat žánr.
- A4-03a: Výběr hudby mimo Knihovnu; až 100 různých dostupných skladeb, tři operace, bez autoplay. Výběr nezohledňuje hodnocení ani historii.
- A4-03b: Tip na album při vstupu do Přehledu; obal, otevření a přidání vydání; polling tip nemění. Náhodný výběr může opakovat stejné album.
- A4-04a: uložit frontu A/B/A včetně již přehrané části, porovnat pořadí a duplicity, přehrávání se nezmění.
- A4-04b: uložit náhodně seřazenou frontu; návrat do Studia zobrazí nový playlist bez ruční obnovy.
- A4-04c: prázdná fronta, duplicitní název, změna revize během dialogu, zrušení; offline uložená fronta.
- A4-05a: logo, přepínač, aktivní stránka, výběr zařízení, online/offline, klávesnice; desktop, Sokar 1024×600 a mobil.
- A4-06a: restart Core, zachování dat a fronty, ruční spuštění, next/previous/seek; žádné zápisy do hudby.

POST /api/v1/studio/playlists/from-queue accepts name, device_id and revision. Returns id and total; stale revision or duplicate name returns 409. Entire persisted queue is copied in position order, including duplicates and unavailable tracks. No playback mutation. See recorded alpha.4 practical results below.


### Výsledky praktické akceptace alpha.4 (2026-12-21)

Nasazený commit: a17ebed57c59d9efe2108c85f322079b2ee66d8a. Kontrola aktualizace 13/13 OK (Core, SQLite, protokol, Sokar, katalog, historie, hodnocení, playlisty, fronta, hlavička).

| Skupina | OK | NOK | N/A |
|---|---:|---:|---:|
| AC-A4-01 Navigace a opravy | 8 | 0 | 0 |
| AC-A4-02 Hromadné operace | 11 | 0 | 0 |
| AC-A4-03 Náhodný výběr a tip | 10 | 1 | 1 |
| AC-A4-04 Playlist z fronty | 5 | 0 | 5 |
| AC-A4-05 Hlavička | 6 | 0 | 3 |
| AC-A4-06 Stabilita | 5 | 0 | 3 |
| Celkem | 45 | 1 | 12 |

Úspěšnost provedených kontrol 45/46 (97,8 %). N/A není potvrzený průchod. NOK AC-A4-03h: příliš velký obal tipu. Další poznatky u AC-A4-04: vzhled tlačítka uložení, posun fronty při potvrzení, chyba duplicitního názvu za dialogem. Duplicitní název je funkčně ošetřen.

Opravy na dev, dosud nenasazené: FIX-A4-01 obal 76 px a kompaktní karta; FIX-A4-02 tlačítko 32 px s ikonou uložení; FIX-A4-03 plovoucí potvrzení 3,5 s bez posunu fronty; FIX-A4-04 chyba uvnitř dialogu se zachováním názvu. CI #50796708180 commitu 99598b1c336f6648ef8f2ba7c68796db76f85224 prošlo včetně kontroly velikosti obalu, geometrie fronty a duplicitního názvu. Praktický retest oprav čeká na další sestavení.

Neověřeno prakticky: unikátnost náhodného výběru (03c); pořadí, duplicity, náhodné pořadí playlistu, prázdná fronta a konflikt revize (04b/c/d/i/j); Sokar, mobil, klávesnice (05g/h/i); restart Core, zachování fronty, ruční obnovení (06f/g/h). Bez změny schématu, protokolu a Agentu.


## 0.3.0 – závěrečná akceptace kandidáta

Výchozí opravy: commit 73025af1acb49e7ed022f6a053a6cbebc00b584c, CI #50797187627 PASS. Verze Core/UI 0.3.0, SQLite v3, protokol 1. Agent beze změny. Bez nové indexace. Před aktualizací zastavit Core, zálohovat celý datový adresář, zachovat .env a UID/GID, read-only hudbu; úplná výměna zdrojů a rebuild existujícího projektu.

- RC-01: health 0.3.0, schema 3, protocol 1; Sokar online, počty katalogu, historie, hodnocení, playlisty a fronta zachovány.
- RC-02: kompaktní obal tipu, otevření alba a operace fronty.
- RC-03: tlačítko uložení, plovoucí potvrzení bez posunu fronty, automatické zmizení.
- RC-04: duplicitní název uvnitř dialogu, zachování vstupu, oprava názvu a úspěšné uložení.
- RC-05: uložit frontu A/B/A, porovnat pořadí a duplicity playlistu; přehrávání nenarušeno.
- RC-06: restart Core, zachování fronty a pozice, ověřit stav přehrávání; ruční Play pokud zastaveno. Restart Core není restart Playeru.
- RC-07: Play/Pause, Next/Previous, seek, Studio návrat a filtry.

Teprve po schválení výsledků merge do main, tag v0.3.0 a GitHub Release. Zbývající mobil/Sokar UI a multi-player akceptace patří do dalších etap.

### Závěrečný výsledek (2026-12-21)
Kandidát 8408957f3cdf72dda8a9fb2cb2ed399156c011a2: CI #50802216020 PASS. Vlastník po nasazení uvádí celkově OK, RC-01 8/8 OK; ostatní jednotlivé kontroly nebyly samostatně vykázány. Přijato s neblokující kosmetickou výhradou UI-010: ikonu uložení fronty jako playlist přesunout vedle vyčištění fronty vpravo. Odloženo na pozdější vydání. Merge/tag/release čekají na potvrzení.
