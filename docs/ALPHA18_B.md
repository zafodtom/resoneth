# Alpha.18 · blok B · kandidát a evidence

29. 12. 2026 · dev · SQLite 8 · protocol 1 · [schválených 46 požadavků a AT](ALPHA18.md) · [A evidence](ALPHA18_A.md) · [Thor](ALPHA18_THOR.md) · [Dot](ALPHA18_DOT.md).

## Výchozí gate A

Před zahájením B ověřeno dev [51d9c93eebfb4bfe680f659dfa663a350314c54a](https://github.com/zafodtom/resoneth/commit/51d9c93eebfb4bfe680f659dfa663a350314c54a), [Checks PASS](https://github.com/zafodtom/resoneth/actions/runs/52615683575) (306 Python, 13 frontend, browser, Compose), [Windows PASS](https://github.com/zafodtom/resoneth/actions/runs/52615683397). Toto není důkaz nového kandidáta B.

## Zelený mezikrok B

[941308a4d2dd61f61356f633851a0ebe1d560a8d](https://github.com/zafodtom/resoneth/commit/941308a4d2dd61f61356f633851a0ebe1d560a8d) · [Checks PASS](https://github.com/zafodtom/resoneth/actions/runs/52622446186) · [Windows PASS](https://github.com/zafodtom/resoneth/actions/runs/52622446300). 309 Python testů (47,288 s), 13 frontend testů, Vite, Studio/Touch/import browser, celý 25k benchmark a izolovaný Compose včetně staged FLAC change a restart recovery. Windows včetně WPF, test live protokolu a sestavení per-user instalátoru. Při závěrečném auditu následně doplněny číselné DR filtry (07 = 7), převod legacy odkazů na konkrétní album bez hádání, Player→Studio podle role/osoby a album-only DR poll bez přepočtu pokrytí. Nové cílené testy: 11/11 lokálně; přidaný scénář prohlížeče R-01/R-02 a homonymní Player→Studio. Tyto změny vyžadují **nové** oba běhy. Samotný mezikrok není finální pinned kandidát.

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
| E03-06 | Č | Zachování pohledů a výběru, F5, ochrana; legacy link na konkrétní album ověřen; ne všechny přímé odkazy/fallbacky samostatně otestované. |
| E04-01 | I | DR stopy vedle audio formátu, neznámý —. |
| E04-02 | Č | Loading není falešné připraveno; CSS transport a stav per-player, nový test zpožděné pauzy/DR a úzkého transportu i přímého Studio odkazu; NAS/Dot retest otevřený. |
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
| E06-02 | Č | Benchmark na 25k syntetických datech a samostatný render benchmark; cíle NAS nejsou prokázány. |
| E06-03 | Č | Inkrementální indexace a počty I/O preview/staging; úplný rozpad všech fází není samostatně změřen. |
| E06-04 | I | Revize, sdílená in-flight čtení, ochrana výběru a zastaralých odpovědí. |
| E06-05 | Č | Lokalizované počty, jednotky a ikony, responzivita; komplexní TEXT-001 a světlý režim vyžadují praktický retest. |
| E07-01 | I | Migrační failure/retry/restart a syntetická obnova DB/IPC, produkční preflight a rollback dokumentovány. |
| E07-02 | Č | Stávající a doplněné regrese; celkový CI gate, živé providery a hardware nejsou součástí. |
| E07-03 | Č | A baseline a opakované API/render měření na 25k; původní lokální a CI hosty nelze přímo srovnávat, zařízení NAS neověřeno. |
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

Plný benchmark mezikroku B na GitHub runneru, Python 3.12 / SQLite 3.46.1: první volání / p50 dalších tří v ms. A med. z [A záznamu](ALPHA18_A.md) pochází z jiného hostu a SQLite verze, proto nejde o kontrolované procentuální zrychlení. V zájmu reprodukovatelnosti finální Checks opakuje API benchmark i nové [render měření](../tests/bench_alpha18_browser.py).

| API | A p50 (jiný host) | B první | B p50 | SQL | B opakování (ms) |
|---|---:|---:|---:|---:|---|
| Skladby | 25,90 | 16,61 | 4,41 | 5 | 4,53/4,21/4,41 |
| Alba | 242,81 | 53,72 | 54,60 | 4 | 52,54/54,60/55,68 |
| Interpreti | 142,81 | 88,44 | 86,42 | 3 | 87,60/86,42/85,45 |
| Skladby FLAC | 97,35 | 9,82 | 9,63 | 5 | 9,63/9,92/9,53 |
| Hledání | 111,48 | 35,91 | 35,30 | 25 | 34,39/35,30/36,06 |
| Tip na album | — | 23,76 | 21,14 | 8 | 21,25/21,14/21,07 |
| Kontrola | 536,75 | 111,01 | 111,21 | 1 | 111,23/111,21/110,04 |
| Duplicity | 28,37 | 10,16 | 8,01 | 1 | 8,13/8,01/7,81 |
| Připravený preview | 56,29 | 23,63 | 23,85 | 13 | 23,42/23,85/23,96 |
| Skladby při Workeru | 27,05 | 9,11 | 7,77 | 5 | 7,77/8,08/7,32 |
| Hledání při Workeru | 154,35 | 50,98 | 45,33 | 25 | 45,47/45,11/45,33 |
| Přehrávání při Workeru | 49,69 | 6,28 | 5,92 | 8 | 5,92/6,06/5,83 |
| Fronta při Workeru | 37,78 | 5,29 | 4,87 | 7 | 5,46/4,77/4,87 |

EXPLAIN: SCAN covering index tracks_by_title, indexed lookup catalog(track_id). 48 syntetických Worker dávek za dobu souběžného měření. Preview blokované/připravené shodně 4 scandir a 0 otevření FLAC; staging 2 file_hash, 1 inspect_flac, 0 analyze. Plný log v odkazu Checks výše.

Lokální render před finálním CI, stejných 25k + kanonické role, 1366×768, navigace v čerstvém dokumentu až po viditelný první řádek/kartu (nikoli API čas): Skladby 619,5/474,4/381,5/305,7 ms (p50 381,5), Alba 723,8/829,1/780,9/632,2 ms (p50 780,9), Interpreti 1226,2/1295,1/1525,1/1558,0 ms (p50 1525,1). Na všech osmi šířkách 360–1920 DOM test Přehledu, Alb a Playeru bez horizontálního posuvu dokumentu (24 kombinací, výška 844/900 při předběžném běhu). Nový CI skript používá přesná rozlišení z AT-13. Není to fyzický NAS ani měření všech interaktivních stavů.

### Předběžné lokální API měření před změnou identit

Lokální Python 3.12.16/SQLite 3.55.0: 25k předběžně (první, medián 3 dalších ms) Skladby 84,06/13,88; fyzická alba 189,17/115,70; interpreti 106,67/95,75; FLAC 49,54/24,68; vyhledávání 64,84/64,99; kontrola 406,16/272,09; duplicity 14,23 p50 (viz výpis běhu, nepoužívat jako NAS výkon). Náhled blokovaný 4 scandir a 0 otevření FLAC. Tento běh byl **před** konečným přechodem na canonical person key a bez lokálního CLI flac, proto připravený preview a zbytek benchmarku nedokončil. CI instalovala ffmpeg i flac a plný benchmark i testy prošly na 941308a; opakovat na novém SHA. Kompletní lokální Python běh 308 testů (36 fail, 4 error, 3 skipped) zablokovala chybějící utilita flac: ověřená integrita nebyla dostupná. Nejde o PASS; žádné obcházení ověřování. Cílené Studio 64 PASS, alpha.18 9 PASS, frontend 13 PASS, TypeScript/Vite PASS, opakovaný Studio browser PASS po opravě překrytí akce DR (stav před posledními drobnostmi). Finální důkaz musí být na přesném SHA.

**English.** B refines shared catalog and playlists, canonical artist selection, three overview tips, Player DR and DR lifecycle UI. The audit distinguishes implementation, partial evidence and owner-only acceptance. Local audio verification lacks the genuine flac executable; CI uses actual tools. Owner-only preflight, matched DB/IPC backup and rollback, no production deployment or release.
