# Alpha.18 · předání bloku A / block A evidence

29. 12. 2026 · dev · SQLite 8 · protocol 1 · [rozsah a stop gate](ALPHA18.md) · [akceptace](ACCEPTANCE_0.7-0.9.md)

## Co bylo ověřeno

- Start z dokumentace [2bb7d1b](https://github.com/zafodtom/resoneth/commit/2bb7d1bf447b7705f4452f072b6f1517ca7f49db) nad alpha.17, [Checks](https://github.com/zafodtom/resoneth/actions/runs/52571917080).
- První změny 3815af1. [Checks](https://github.com/zafodtom/resoneth/actions/runs/52574812857) prošly přes 302 testů Pythonu a Control, prohlížeč očekával v7. [Windows](https://github.com/zafodtom/resoneth/actions/runs/52574812803) prošel. Opraveno očekávání schématu i převod identity ze staré v1.
- Ověřený mezikrok [c9b477a31008886a2567313dba46d780df6b3e9d](https://github.com/zafodtom/resoneth/commit/c9b477a31008886a2567313dba46d780df6b3e9d) má [Checks PASS](https://github.com/zafodtom/resoneth/actions/runs/52576100125) včetně Studio, Touch, importu a izolovaného Compose a [Windows Player PASS](https://github.com/zafodtom/resoneth/actions/runs/52576100194).
- Následující změny zahrnují ochranu identity při opakovaném použití cesty, revizi katalogu během migrace, strom skladeb, výběr položek playlistu, sdílené řazení, překrytí DR a optimalizované SQL. Lokálně prošlo 33 cílených testů, 13 frontend testů, build a scénář importu s F5, publikací a ponecháním originálů. Běhy na předávacím commitu se ověřují po pushi v [historii dev](https://github.com/zafodtom/resoneth/commits/dev/). Při navázání ověřit oba běhy podle SHA tohoto commitu, nikoli pouze podle jména větve.

## Převod dat a hranice

Při otevření v7 Core validuje SQLite i cizí klíče, vytvoří samostatnou kopii přes SQLite backup včetně potvrzených transakcí WAL a ověří ji. Převod proběhne v transakci BEGIN IMMEDIATE. Nový katalog rozlišuje fyzická alba, číslo disku zůstává u skladby. Když je to možné, album přebírá ID dosavadní fyzické kolekce. Víc kořenů může jeden starý profil rozdělit. Jednoznačné sourozenecké disky lze spojit. Sporné či chráněné skupiny zůstávají oddělené ke kontrole. Titul ani externí ID nejsou klíč alba.

- album_migration uchovává převod starého alba a konkrétního nosiče, včetně historické preference. Aktivní releases, edition_keys a choices zanikají. Vypočtený release_id je kompatibilní alias album_id. Externí kategorie release zachovává identifikátor konkrétního nosiče na tomtéž albu.
- Převádějí se catalog, identities, ilustrace, profilové články, odkazy, fakta, potlačení polí a nastavení obalů či původu hodnot. Roles, aliases, úpravy, zdroje, nedostupnost, rating, historie, fronty, playlisty a DR zůstávají vázané na původní ID nebo otisk. migration_counts zachycuje počty v 18 tabulkách, rozdílové dotazy kontrolují úplnost mapování a finální validace integritu a FK.
- Rozpracované návrhy zůstávají. První potvrzení předchozího náhledu vyžádá nový výpočet. Potvrzené úlohy, plány, rezervace, události, receipt a důkazy o původních souborech se automaticky nepřepisují ani nepublikují znovu. Migrace nečte audio a nemanipuluje s IPC. Záloha databáze sama nepokrývá IPC a soubory.
- Syntetická v7 fixture má tři stopy, tři původní nosiče ve dvou kořenech, disky 1/2/1, tři vazby historie, fronty, hodnocení a playlistu. Test ověřuje návrat na v7 po vložené poruše, opakování, restart, zachování důkazů a revize, metadata a integritu. Viz [testy v8](../tests/test_alpha18.py), [Studio](../tests/test_studio.py), [import](../tests/test_ingest.py) a [prohlížeč](../tests/import_browser.py). Prohlížeč používá syntetický FLAC, substituci čtení tagů a skutečné izolované Core a Worker. Živé webové služby ani fyzické přehrávače nebyly součástí tohoto důkazu.

## Měření před a po

Izolovaný Linux, Python 3.12.16, SQLite 3.55.0. [bench_alpha17.py](../tests/bench_alpha17.py), 25 000 stop, 1 000 fyzických kolekcí, 1 000 poslechů, playlist 100 položek. TestClient, první volání zvlášť a medián tří dalších v ms. Sloupec SQL je počet příkazů v A. Běh A po změně vyhledávání a agregací. Host kolísal i bez souběžných testů.

| API | alpha.17 p50 | A první | A p50 | SQL |
|---|---:|---:|---:|---:|
| Skladby | 136,07 | 89,84 | 25,90 | 5 |
| Fyzická alba, dříve nosiče | 234,78 | 182,39 | 242,81 | 4 |
| Interpreti | 209,39 | 108,06 | 142,81 | 3 |
| Skladby FLAC | 87,67 | 42,21 | 97,35 | 5 |
| Hledání | 131,31 | 185,26 | 111,48 | 19 |
| Kontrola | 310,98 | 417,28 | 536,75 | 1 |
| Duplicity | 22,10 | 39,65 | 28,37 | 1 |
| Připravený náhled | 19,47 | 49,27 | 56,29 | 13 |
| Skladby při práci Workeru | 340,89 | 22,34 | 27,05 | 5 |
| Hledání při práci Workeru | 595,69 | 124,23 | 154,35 | 19 |
| Přehrávání při práci Workeru | 19,11 | 30,74 | 49,69 | 8 |
| Fronta při práci Workeru | 24,58 | 27,32 | 37,78 | 7 |

EXPLAIN pro první stránku použil pokrývající index tracks_by_title a PK catalog pro ověření členství. Skladby v A 20,98–28,03 ms po prvním požadavku, kontrola 533,75–603,61 ms. Výsledky kontroly, duplicit, náhledu a souběžných čtení přehrávače vyžadují další měření. Dávky Workeru 157 oproti 64 za dobu měřených volání, doba se liší. Náhled v obou verzích 4 průchody scandir a 0 otevření FLAC v měřeném úseku. Staging 2 volání file_hash, 1 inspect_flac, 0 analyze. Tato čísla nepředpovídají odezvu NAS ani dobu vykreslení GUI.

## Stav všech 46 požadavků a práce pro B

A znamená funkční rozsah bloku A, ověřený ve vybraných scénářích. A/B označuje částečnou implementaci s konkrétním zbývajícím úkolem. B jsou dosud otevřené práce. Praktická akceptace zůstává vlastníkovi.

| ID | Stav | Dodáno a zbývající ověření či úprava |
|---|---|---|
| E01-01 | A | Stabilní album, přesun a nová kolekce na staré cestě. |
| E01-02 | A | Skutečný rodič CD, čísla a konflikty, obaly. Ověřit atypické kombinace složek na kopii. |
| E01-03 | A | Čtyři typy a ruční přednost. |
| E01-04 | A | Společná registrace a indexace s uloženými kredity. |
| E01-05 | A | Migrace, inventář, rollback a opakování výše. |
| E01-06 | A | Jedno album, kompatibilní v1 a původ externích údajů. |
| E02-01 | A | Přehled závislý na stavu, souhrny návrhů. |
| E02-02 | A | Osm kroků, autosave, zavření a F5 v relaci. |
| E02-03 | A | Původní tagy, soubory a změny seskupení. |
| E02-04 | A | Jeden zvolený poskytovatel, pole, tracklist a oddělené ID. V B ověřit přechody mezi zdroji a konflikty v GUI. |
| E02-05 | A | Společná metadata, číslování a hromadné změny. |
| E02-06 | A | Obaly, portréty a materiály včetně samostatného cíle. |
| E02-07 | A | DR z tagu, cache a analýzy. |
| E02-08 | A | Revizní náhled, blokátory, publikace a receipt. |
| E02-09 | A | Odložit, ponechat či samostatně potvrdit rozsah odstranění. |
| E02-10 | A | Souběžné požadavky, opakování náhledu a obnova. |
| E02-11 | A | Alias, MBID, podobnost a rozhodnutí o kreditu před registrací. Ověřit v B prezentaci homonym a hostů v průřezu sekcemi. |
| E03-01 | A/B | Sdílené řazení. Dokončit společné sloupce, akce fronty, výběr, filtry a stránkování. |
| E03-02 | A/B | Počty a typy. Doladit karty, technické filtry a rozlišení stejných názvů. |
| E03-03 | A/B | Strom, cesta a výběr podle ID. Prověřit všechny vstupy, scroll a mobilní inspektor. |
| E03-04 | A/B | Systémové seznamy, kopie, výběr a řazení fronty. Doladit řádkové akce a stavy obnovy. |
| E03-05 | B | Sjednotit historii s katalogem včetně ikon, alba, času a průběhu. |
| E03-06 | A/B | Kontext a ochrana úprav. Dokončit návraty, chybějící cíle a filtry. |
| E04-01 | B | DR aktuální skladby u formátu v Playeru. |
| E04-02 | A/B | Stav podle zařízení. Dokončit R-01, R-02, změnu zařízení a RPL-01–05. |
| E04-03 | B | Rozložení čtyř panelů. |
| E04-04 | A/B | GET /api/v1/studio/tips/{artist,album,track}. Napojit nezávislé karty, obrázky, odkazy a frontu. |
| E04-05 | B | Rychlé akce, filtr kompilací, ikona 100. |
| E04-06 | A/B | Pět statistik bez vydání. Dokončit kompaktní zobrazení a nezávislé stavy. |
| E05-01 | A/B | Knihovní rozsah a režimy. Dokončit stránku ve stylu Indexace a detaily. |
| E05-02 | A/B | Akce nad albem. Ověřit obnovu po měření přímo ve Studiu. |
| E05-03 | A | Jednotný výpočet a Worker. |
| E05-04 | A | Zachování platného výsledku při chybě, priorita měření. |
| E05-05 | A/B | Fronta úloh a opětovné použití ověřeného měření. Dokončit globální indikaci, stop, chyby a přechody. |
| E05-06 | A | Kontrola a duplicity nad fyzickým albem. V B opakovat AT-11. |
| E06-01 | A/B | Indexy a hromadné dotazy. Prověřit náklady kontroly a filtrů. |
| E06-02 | A/B | Měření výše. Zopakovat s vykreslením a měřením variability. |
| E06-03 | A/B | Inkrementální sken a I/O náhledu. Doplnit měření dalších fází. |
| E06-04 | A/B | Revize, souběh a ochrana před zastaralým výsledkem. Dokončit audit opakovaných čtení. |
| E06-05 | B | TEXT-001, lokalizace, ikony a responzivita. |
| E07-01 | A/B | Izolovaná migrace a restart. Doplnit kombinovanou obnovu DB a IPC včetně přerušené publikace. |
| E07-02 | A/B | Klíčové regrese. V B dokončit celou matici AT-01–14. |
| E07-03 | A/B | API a část I/O. Doplnit render, fáze, odchylky a cílené regrese. |
| E07-04 | A/B | Studio, Touch, import a testy 21 kombinací. Doplnit 360 px, všech osm kroků, focus a témata. |
| E07-05 | A/B | Verze, dokumentace a CI A. Teprve v B finální audit, CI, ZIP Thor, SHA256 a postup obnovy. |
| E07-06 | Vlastník | B připraví retest Dot. Nasazení, knihovnu a fyzické přehrávače zkontroluje vlastník. |

**Stop A.** Po ručním přepnutí použít [pokyn pro B](ALPHA18_HANDOFF.md). Žádné nasazení, balíček pro NAS, merge, tag ani release v A.

**English.** Block A implements the physical album model, safe migration, guided import, catalog and rating playlist contracts, tip endpoints and shared DR lifecycle. The matrix lists the remaining UI, measurement, regression and packaging work for B. Benchmarks use synthetic fixtures. Hardware and production acceptance remain open.
