# Alpha.17 · evidence / implementation audit

Implementace na dev [060c5e8](https://github.com/zafodtom/resoneth/commit/060c5e8d43f2548f346827d1fb91beded53e4e26). Výchozí stav abee669. Praktická akceptace otevřena. [Thor](ALPHA17_THOR.md) · [Dot](ALPHA17_DOT.md) · [požadavky](ALPHA17.md).

## Měření / measurements

Linux x86_64, Python 3.12, SQLite 3.55.0, FastAPI TestClient, lokální dočasná DB. Stejný tests/bench_alpha17.py v obou stromech, PYTHONPATH=. python tests/bench_alpha17.py. 25 000 stop, 1 000 vydání, 18 FLAC pro náhled. Jedno zahřátí a medián tří dalších běhů. SQL je počet zachycených příkazů posledního běhu. Active znamená nepřetržité dávky inspect v jednom vlákně. Sdílené prostředí, malé rozdíly mohou být šum. Bez sítě, NAS a fyzického zvuku. Příčina původního 504 není prokázána.

| Operace | alpha.16 ms | alpha.17 ms | SQL před → po |
|---|---:|---:|---:|
| studio/catalog?view=tracks | 122.0 | 65.17 | 5 → 5 |
| studio/catalog?view=releases | 197.59 | 104.95 | 5 → 4 |
| studio/catalog?view=artists | 314.54 | 166.37 | 4 → 3 |
| studio/catalog?view=tracks&codec=FLAC | 111.0 | 75.3 | 5 → 5 |
| studio/find?q=pisen+17 | 106.43 | 91.99 | 19 → 19 |
| studio/album-tip?next_tip=true | 13.7 | 13.31 | 6 → 6 |
| players/dev/now-playing | 7.2 | 6.7 | 13 → 8 |
| players/dev/queue | 4.72 | 10.03 | 7 → 7 |
| manage/coverage | 44.75 | 50.57 | 1 → 1 |
| manage/review | 344.76 | 331.44 | 1 → 1 |
| manage/groups | 16.56 | 14.26 | 2 → 1 |
| manage/groups?q=pisen | 27.67 | 26.53 | 102 → 1 |
| candidates | 81.37 | 1.99 | 19 → 2 |
| blocked preview | 46.84 | 9.22 | 6 → 8 |
| prepared preview | 62.98 | 16.7 | 24 → 9 |
| active studio/catalog?view=tracks | 427.28 | 403.77 | 5 → 5 |
| active studio/find?q=pisen+17 | 481.9 | 445.03 | 19 → 19 |
| active players/dev/now-playing | 11.5 | 11.04 | 13 → 8 |
| active players/dev/queue | 10.78 | 12.18 | 7 → 7 |

EXPLAIN pro playlist_items.track_id přešel ze SCAN na SEARCH USING COVERING INDEX playlist_track. U obou náhledů klesl počet scandir z 55 na 4, zaznamenáno 0 otevření FLAC přes Path.open v obou verzích. U změny tagu přešla kontrola stagingu ze 3 volání file_hash a 1 fingerprint na 2 file_hash a 1 inspect_flac. Žádné volání analyze v tomto kroku. Počty volání nejsou měřením fyzických přenosů. Fronta a coverage v tomto vzorku zpomalily.

## Ověření / verification

297 Python tests passed, 13 frontend tests passed, TypeScript/Vite build and Studio/Import browser smoke passed locally. Chromium 158, 21 viewport checks across three modules. See tests/test_alpha17.py, tests/test_alpha11.py, tests/alpha17_browser.py and control/tests/format.test.ts. CI is tracked separately in [Actions](https://github.com/zafodtom/resoneth/actions). No production deployment or physical acceptance.

T = cílený test nebo kontrola uvedené části, M = měření, P = částečně ověřeno, C = ověřit podle předání konkrétního commitu. Žádná značka nenahrazuje akceptaci vlastníkem.

| ID | Stav | Doklad nebo omezení |
|---|---|---|
| E01-01 | M | Katalog, stránkování, indexy a skupiny v tabulce měření |
| E01-02 | T | Sdílení GET, invalidace zápisem, jeden náhled při čekání |
| E01-03 | M | Dávky otisků a čtení FLAC, viz měření |
| E01-04 | P | Náhled a providery mimo společný zámek, souběh měřen jen s analýzou |
| E01-05 | T | Souběžné a opožděné plány, HTTP 504 a retry |
| E01-06 | M | Dvě verze nad 25 000 stopami |
| E02-01 | T | Zadržená odpověď Playeru a Workeru |
| E02-02 | P | Poslední známý stav, zbývá delší odpojení zařízení |
| E02-03 | P | Stav náhledu a providerů, všechny externí odezvy neověřeny |
| E02-04 | T | Globální průběh bez soukromých dat, test progress |
| E02-05 | P | Náhled 504 ověřen, ostatní dočasné výpadky částečně |
| E02-06 | P | Obnova náhledu, dlouhodobé chyby prověřit na NAS |
| E02-07 | T | Blokovaný návrh, revize a souběžné potvrzení |
| E02-08 | P | Souběh syntetické analýzy bez poslechového testu |
| E03-01 | P | Kontext modulů, ne všechny kombinace sekcí a návratů |
| E03-02 | P | Cílené odkazy a přechody, ne všechny zdroje |
| E03-03 | T | F5 s filtrem a playlistem |
| E03-04 | P | Uložená sekce a Player, detail závisí na relaci |
| E03-05 | T | Historie prohlížeče v katalogu vpřed i zpět |
| E03-06 | P | Esc do Historie ověřen, víceúrovňový návrat prověřit |
| E03-07 | P | Filtr a obnovování nabídky, zbývají kombinace filtrů |
| E03-08 | P | Pozice podle revize, dlouhý reálný seznam neověřen |
| E03-09 | P | Odstranění výběru, souběžné změny z druhé relace neověřeny |
| E03-10 | P | Ochrana editace a revizí, ruční test zavření okna zbývá |
| E04-01 | T | Konfliktní CD, tagy a složky v test_alpha11 |
| E04-02 | T | Dvě CD a více vydání |
| E04-03 | P | Karty a souhrny, rozlišitelnost na reálných edicích ověřit |
| E04-04 | P | Disky v detailu, chybějící údaje zkontrolovat v knihovně |
| E04-05 | T | 13 + 12 skladeb ve frontě podle disku |
| E04-06 | T | Fallback obalu alba na poslední skladbě |
| E04-07 | P | Počty a agregace, ne všechny varianty původu DR |
| E04-08 | P | Společná akce, převzetí od živých providerů neověřeno |
| E04-09 | T | Konflikty bez plošné změny identit |
| E04-10 | P | Náhradní popisky, všechny datové kombinace neověřeny |
| E05-01 | T | Oddělené originály a prázdný stav |
| E05-02 | T | Přehled a pět záložek v import_browser |
| E05-03 | P | Blokovaný návrh a čekání, reálné fáze na NAS zbývají |
| E05-04 | T | Inventář bez zápisu a oddělené potvrzení |
| E05-05 | T | Legacy kontrola na obou stranách, záměna souboru a složky |
| E05-06 | T | 18 stop, různé identity a skladatel |
| E05-07 | P | Seskupení a blokace, zkontrolovat více souběžných příčin |
| E05-08 | T | Připravený plán a potvrzení v importních testech |
| E05-09 | T | Syntetická regrese Workeru, samostatný Compose běh v CI |
| E05-10 | T | Úklid pomocného stavu a obnova po chybě |
| E06-01 | T | Zadržené načtení po vytvoření druhého playlistu |
| E06-02 | P | Obnova ID a revize, kompletní cyklus RT-14 zopakovat |
| E06-03 | T | Skrytá volba a zachované náhodné přehrání |
| E06-04 | P | Překlady důvodů kontroly, ruční revize všech hlášení zbývá |
| E06-05 | T | Český formát, jednotky a plurál ve format.test |
| E06-06 | T | Nula a neznámý údaj ve format.test |
| E06-07 | P | Ikony a popisky, úplný audit přístupnosti zbývá |
| E06-08 | P | Technické údaje a DR, fyzické DSD neověřeno |
| E06-09 | P | Záhlaví a editace, zbývá kontrola dlouhých názvů |
| E06-10 | P | Základní kontrast pro dvě preference OS, ne každý prvek |
| E07-01 | T | Desktopové rozměry RT-11 |
| E07-02 | T | Kompaktní menu při 390 a 768 px |
| E07-03 | T | Mobilní panely Playeru |
| E07-04 | T | Přepínání panelů Studia |
| E07-05 | T | Import v sedmi rozměrech |
| E07-06 | P | Adaptivní katalog, nejdelší texty prakticky ověřit |
| E07-07 | P | Dialogy a lokální posun, dotyková klávesnice neověřena |
| E07-08 | T | 21 kombinací DOM a snímků, bez fyzické akceptace |
| E07-09 | T | Oddělený Touch, bez změn klientů |
| E08-01 | T | Rozšíření testů API, browser a frontend |
| E08-02 | M | Syntetický katalog, historie a playlist |
| E08-03 | M | SQL, API, preview a počty volání, bez měření bajtů NAS |
| E08-04 | M | Aktivní analýza, fronta a hledání |
| E08-05 | P | Lokální regrese, fyzické přehrávače neověřeny |
| E08-06 | T | Tato evidence a aktualizace dokumentace |
| E08-07 | C | Checks a Windows ověřit na posledním SHA |
| E08-08 | C | Postup Thor, ZIP podle posledního zeleného SHA |
| E08-09 | T | Připravený scénář Dot, provedení po nasazení |
