# Alpha.18 · blok B · kandidát a evidence

29. 12. 2026 · dev · SQLite 8 · protocol 1 · [schválených 46 požadavků a AT](ALPHA18.md) · [A evidence](ALPHA18_A.md) · [Thor](ALPHA18_THOR.md) · [Dot](ALPHA18_DOT.md).

## Výchozí gate A

Před zahájením B ověřeno dev [51d9c93eebfb4bfe680f659dfa663a350314c54a](https://github.com/zafodtom/resoneth/commit/51d9c93eebfb4bfe680f659dfa663a350314c54a), [Checks PASS](https://github.com/zafodtom/resoneth/actions/runs/52615683575) (306 Python, 13 frontend, browser, Compose), [Windows PASS](https://github.com/zafodtom/resoneth/actions/runs/52615683397). Toto není důkaz nového kandidáta B.

## Implementace a audit všech ID

Stav **I** = implementováno; důkaz konkrétního scénáře v testech, ne úplná praktická akceptace. **Č** = částečný důkaz nebo zbylá slabina. **V** = výhradně vlastník/Dot. Celá sada je podmíněna PASS na přesném výsledném SHA, výsledky tohoto commitu teprve vzniknou po pushi; nejde o release. Pro SHA/výsledky a kontrolní součet konkrétního balíčku platí samostatný předávací záznam a [Actions](https://github.com/zafodtom/resoneth/actions).

| ID | Stav | Implementace / omezení |
|---|---|---|
| E01-01 | I | Stabilní fyzické album, v8, přemapování staré cesty a identita. |
| E01-02 | I | Skutečný rodič vícediskového alba, obal a disk; nejednoznačné kombinace zůstávají ke kontrole. |
| E01-03 | I | Čtyři typy, ruční přednost. |
| E01-04 | I | Společná registrace/indexace a uložené kredity. |
| E01-05 | I | SQLite backup, transakce, integrity/FK, inventář, idempotence; nový test obnovení páru DB/IPC. |
| E01-06 | I | Aktivní model bez Vydání, kompatibilní v1 alias a externí nosičové údaje. |
| E02-01 | I | Stavové sekce a souhrny úloh. |
| E02-02 | I | Osmikrokový modal, autosave, zavření a F5. |
| E02-03 | I | Zdrojové tagy a změna rozdělení. |
| E02-04 | Č | Jeden provider, výběr polí/tracklistu a oddělené ID; živé poskytovatele a všechny kombinace ověřit prakticky. |
| E02-05 | I | Společná metadata, číslování a hromadné změny. |
| E02-06 | I | Obaly, portréty, materiály a samostatný cíl. |
| E02-07 | I | DR z tagů, cache a měření. |
| E02-08 | I | Revizní plán, blocker, publikace a receipt. |
| E02-09 | I | Samostatná volba zachovat, odložit či potvrdit rozsah odstranění. |
| E02-10 | I | Revize, souběh, opakování a obnova. |
| E02-11 | I | Identita před importem a katalog/search/Studio používají konkrétní role/osoby; homonymní řádky oddělené, legacy textové linky kompatibilní. |
| E03-01 | I | Katalog a playlisty: sort headers, výběr a akce fronty, stránkování. |
| E03-02 | Č | Počty Alb/Skladeb, rok, formát, typ, bit/rate/DR a žánry; technické nabídky obsahují standardní hodnoty (ne úplné dynamické facety), roční filtr přesná shoda. |
| E03-03 | I | Strom interpret–album–disk–skladba, breadcrumb, person key, mobilní panely, ochrana změn. |
| E03-04 | I | Rating playlisty, výběr položek, kopie výběru, revize; stejný search/filter/sort pro čtení, kopii a frontu; žádné manuální pořadí v UI. |
| E03-05 | I | Historie s vlastním sloupcem Album a Poslech, čas, délka, průběh, důvod, ikony a fronta. |
| E03-06 | Č | Zachování pohledů a výběru, F5, ochrana; ne všechny přímé/staré odkazy a fallbacky samostatně otestované. |
| E04-01 | I | DR stopy vedle audio formátu, neznámý —. |
| E04-02 | Č | Loading není falešné připraveno; CSS transport a stav per-player, cílený retest R-01/02 na NAS/Dot. |
| E04-03 | I | Čtyři stejně široké panely, zalomení na menších obrazovkách. |
| E04-04 | Č | Tři samostatné asynchronní tipy, obrázky, odkazy a akce; portréty/obrázky a změna dostupnosti během dne prakticky ověřit. |
| E04-05 | I | Kompilace podle typu, systémové Oblíbené a ikona 100. |
| E04-06 | I | Zařízení, pět statistik, délka, formáty, poslech a dostupnost. |
| E05-01 | I | Nástroje DR s pokrytím, doplněním a pokročilým přeměřením, progress/pause/stop. |
| E05-02 | I | Akce DR nad albem a refresh po měření; stav bez přesměrování. |
| E05-03 | I | Jeden výpočet a Worker. |
| E05-04 | I | Priorita platného DR, neúspěšné měření nezničí předchozí hodnotu. |
| E05-05 | I | Čekající úlohy, sdílený cyklus, aktivní i pozastavená úloha viditelná globálně. |
| E05-06 | I | Kontrola a duplicity bez automatického smazání variant. |
| E06-01 | I | Indexy, dávkování DR, užší review window rows, identitní agregace. |
| E06-02 | Č | Benchmark na 25k syntetických datech; cíle NAS a úplné GUI měření nejsou prokázány. |
| E06-03 | Č | Inkrementální indexace a počty I/O preview/staging; úplný rozpad všech fází není samostatně změřen. |
| E06-04 | I | Revize, sdílená in-flight čtení, ochrana výběru a zastaralých odpovědí. |
| E06-05 | Č | Lokalizované počty, jednotky a ikony, responzivita; komplexní TEXT-001 a světlý režim vyžadují praktický retest. |
| E07-01 | I | Migrační failure/retry/restart a syntetická obnova DB/IPC, produkční preflight a rollback dokumentovány. |
| E07-02 | Č | Stávající a doplněné regrese; celkový CI gate, živé providery a hardware nejsou součástí. |
| E07-03 | Č | A baseline a opakované měření na 25k; skutečné NAS/render časy oddělené. |
| E07-04 | Č | Studio, Player, import, desktop/mobile DOM testy; všechny kroky × viewport × téma × focus nejsou úplně pokryté. |
| E07-05 | Č | Verze, dokumentace, preflight, exact-commit build/CI/archiv podle předání po pushi. |
| E07-06 | V | Nasazení, skutečná knihovna a audio zařízení, Dot po nasazení. |

## Matice AT

| AT | Důkaz / co zůstává |
|---|---|
| 01 | test_alpha18: legacy counts, rollback a fault, restart, receipt, oddělený snapshot DB/IPC; není produkční migrace. |
| 02 | test_alpha18, test_studio/tests indexace: vícediskové kořeny, přesuny, metadata, různé varianty; atypické skutečné složky owner. |
| 03 | test_alpha18: alias/explicit role, homonymy v katalogu/search/queue, test_studio typy a počty. |
| 04 | import_browser: syntetický osm kroků, resume a publikace; různí živí provideři a všechny konflikty nejsou ověřeny. |
| 05 | test_ingest, ingest_container, import_browser: bezpečné flow, publikace/receipt a poruchové scénáře; skutečná ACL owner. |
| 06 | test_ingest, test_alpha17: explicitní úklid, legacy, nahrazení, restart. Jen syntetická data. |
| 07 | test_studio, test_alpha18, studio_browser: page/ID, detail, strom a kontext; všechny kombinace navigace samostatně ne. |
| 08 | test_alpha18: systémový seznam, revize, výběr a filtrování/copy/queue; studio_browser: GUI playlist. |
| 09 | testy transportu a fronty, studio_browser; reálné zpoždění na NAS/fyzické přehrávače owner. |
| 10 | test_dynamic_range, test_alpha18, test_ingest: platnost/cache, stop a překrytí; reálná dlouhá knihovna owner. |
| 11 | test_studio, test_alpha11: review/duplicates/Neřešit, syntetický test. |
| 12 | bench_alpha17.py v CI; vyhodnocení A/B a skutečná odezva v NAS odděleně. |
| 13 | studio_browser, import_browser, Touch a Windows; 360 transport, ne úplný kartézský součin všech UI stavů. |
| 14 | HEAD a Checks/Windows z předání, ZIP/SHA256, [Thor](ALPHA18_THOR.md); owner akceptace a [Dot](ALPHA18_DOT.md) otevřeny. |

## Měření a lokální omezení

Lokální Python 3.12.16/SQLite 3.55.0: 25k předběžně (první, medián 3 dalších ms) Skladby 84,06/13,88; fyzická alba 189,17/115,70; interpreti 106,67/95,75; FLAC 49,54/24,68; vyhledávání 64,84/64,99; kontrola 406,16/272,09; duplicity (viz log)/14,23 (viz výpis běhu, nepoužívat jako NAS výkon). Náhled blokovaný 4 scandir a 0 otevření FLAC. Tento běh byl **před** konečným přechodem na canonical person key a bez lokálního CLI flac, proto připravený preview a zbytek benchmarku nedokončil. Finální CI instaluje ffmpeg i flac a běží celý benchmark jako samostatný krok. Kompletní lokální Python běh 308 testů (36 fail, 4 error, 3 skipped) zablokovala chybějící utilita flac: ověřená integrita nebyla dostupná. Nejde o PASS; žádné obcházení ověřování. Cílené Studio 64 PASS, alpha.18 9 PASS, frontend 13 PASS, TypeScript/Vite PASS, opakovaný Studio browser PASS po opravě překrytí akce DR (stav před posledními drobnostmi). Finální důkaz musí být na přesném SHA.

**English.** B refines shared catalog and playlists, canonical artist selection, three overview tips, Player DR and DR lifecycle UI. The audit distinguishes implementation, partial evidence and owner-only acceptance. Local audio verification lacks the genuine flac executable; CI uses actual tools. Owner-only preflight, matched DB/IPC backup and rollback, no production deployment or release.
