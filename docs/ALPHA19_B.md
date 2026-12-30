# Resoneth 0.9.0-alpha.19 · blok B · Stabilization & Refinement

Rozsah [ALPHA19.md](ALPHA19.md), [plán A/B](ALPHA19_HANDOFF.md), [důkazy A](ALPHA19_A.md).
Výchozí stav B: dev `0fc3d739fc57b1bca8f9f8f626e76c462ea73d7f`, oba přesné běhy [Checks 52797012756](https://github.com/zafodtom/resoneth/actions/runs/52797012756) a [Windows 52797012779](https://github.com/zafodtom/resoneth/actions/runs/52797012779) PASS. Mezikrok B: `7eff540806582e1309bca9b80c3eb341ee1e491a`. Následující evidence rozlišuje implementaci od akceptace. Finální CI a balíček kontrolovat na dokumentačně úplném SHA předaném vlastníkovi v chatu; žádný jiný commit nenahrazuje gate.

## Registr 49 požadavků

D = implementace dokončena, I = cílená izolovaná evidence z A nebo B; U = dosud nutné ověření praktického použití a finální CI. U neznamená neimplementováno. Přesné podmínky A se nemění. Všechny reálné zápisy a poruchové zkoušky vlastníka musí proběhnout pouze v syntetické knihovně.

| ID | Stav implementace | Důkaz / změna a omezení |
|---|---|---|
| GUI-01 | D/U | Vyvážené textové/číselné sloupce; společný colgroup skladeb a vnitřní horizontální scroll. |
| GUI-02 | D/I | Knihovna → Alba → Seznam. Místo Obsahu rok, počet skladeb a DR, včetně konfliktu. Technické filtry zůstaly. DR alba je informativní. |
| GUI-03 | D/I | Skladby bez čísla. Uvnitř alba, v historii i editorech se čísla zachovávají. |
| GUI-04 | D/U | Společná catalog-actions, mezery 4 px a akce 32 px; dlaždice zachovávají existující akce. |
| GUI-05 | D/I | Společná lišta pro oba pohledy. Přepnout z dlaždic na seznam v Albech. |
| GUI-06 | D/U | Kompaktní ovladače 34 px, krátké Bit/kHz/DR, jedna lišta až do nezbytného zalomení. |
| GUI-07 | D/U | Společný formát, technické filtry a reset na konci filtrů; řazení oddělené. |
| GUI-08 | D/I | Zvolit rok, přepnout pohled, kliknout Rok a ověřit směr i select. Jeden stav pro oba způsoby. |
| GUI-09 | D/I | Přepínač mění jen rozložení. Dotaz, filtry, směr a výběr zůstávají při stejném URL dat. Výběr je viditelný v seznamu. |
| GUI-10 | D/U | Playlisty mají stejný aktuální číselník formátů jako knihovna, shodná pole a styl. |
| GUI-11 | D/I | Spuštění přes nabídku Fronta. Oba režimy nahrazují frontu až po potvrzení. Náhodné spuštění u Neoblíbených zůstává nedostupné. |
| GUI-12 | D/I | Přidat, další, nahradit, nahradit a spustit postupně či náhodně. Test kontroluje jiný cíl, výběr, revizi, řazení a start v těle požadavku. |
| GUI-13 | D/I | Název v playlistu je textové tlačítko bez rámu se zachovaným otevřením a klávesnicí. |
| GUI-14 | D/U | Společné hlavičky bez zalomení, DR a dostupné sloupce v posuvné tabulce. |
| GUI-15 | D/I | Ve Studiu sbalit a rozbalit Album 98 beze změny vybraného alba. Přímý vstup testován i pro stejnojmenné osoby. |
| GUI-16 | D/I | AlbumBranch řadí jediný disk přímo pod album, více disků oddělí. Test kořenů a konfliktů níže. |
| ST-01 | D/I | Upravit album → Získat údaje. Vedle externích skladeb jsou skutečné řádky z katalogu, místní názvy a délky. |
| ST-02 | D/I | Vzorek 14/11, nejednoznačnost, rozpor délky, pozice na více discích, ruční přiřazení a vazba 1:1. Změny návrhu se zohlední při dalším porovnání. |
| ST-03 | D/I | Volba hodnot po polích, vlastní text a skupiny. Hromadné názvy přeskočí ruční název, jednotlivá explicitní volba změní návrh. |
| ST-04 | D/I | Zkontrolovat změny a uložit. Atomická aktualizace podle stabilních ID. Změna verze, cizí ID a kolize odmítnuty, historie, fronta, hodnocení a playlist zachovány. |
| ST-05 | D/U | Společné žánrové nabídky, čtyřmístné roky, lokalizované rozlišení katalog / ruční / poskytovatel. Encyklopedie oddělena. |
| IMP-01 | D/U | Kompaktní lišty a checkbox/radio u položky. |
| IMP-02 | D/U | Rozměr modalu 96 vw na mobilu, sticky hlavička/patička, samostatný scroll tabulek. |
| IMP-03 | D/I | Krok 1 obsahuje tabulku původních údajů, cesta je v detailu. |
| IMP-04 | D/I | Zrušit vše zakáže pokračování, opětovný výběr vrátí vhodné skladby. |
| IMP-05 | D/I | Nový návrh předvybere FLAC. Neplatné položky je nutné vyřadit. Starší explicitní volbu nepřepisovat, DSD zápis blokován. |
| IMP-06 | D/I | Výběr k importu je v kroku 1 s počtem a souhrnem příloh, označení pro editaci v kroku 3. |
| IMP-07 | D/U | Srovnání v řádcích, mobilní mřížka a zalamování hodnot. |
| IMP-08 | D/I | Aktuální, ze zdroje, doplnit chybějící, ruční změna a přehled počtu. Převzetí mění jen návrh. |
| IMP-09 | D/I | Stejná pole ve spárovaných řádcích, číslování vyžaduje vlastní akci. Bez páru nelze převzít údaje skladby. |
| IMP-10 | D/U | Zachovány identita, label, katalogové číslo, země, počet a pořadí podle dostupnosti poskytovatele; nevyplněné hodnoty nejsou vymyšleny. |
| IMP-11 | D/I | Chybějící externí hodnoty se nepřebírají. Ruční hodnoty chrání hromadná volba, detail lze zrušit. |
| IMP-12 | D/I | Jeden Compare se dvěma způsoby uložení. Studio přes změny alba, import přes kontrolovaný výběr návrhu. |
| IMP-13 | D/I | Jediná bezpečná shoda je předvybrána. Při kolizi zvolit profil, alternativní jméno nebo nového interpreta. Kontrola se opakuje nad revizí. |
| IMP-14 | D/I | Jméno a kontext diskografie místo interních ID. Zkontrolovat dvě stejnojmenné osoby. |
| IMP-15 | D/I | Sloučený krok 2, jeden návrh a práce bez poskytovatele. Další porovnání bere již upravené hodnoty. |
| IMP-16 | D/U | Konstantní číselné sloupce, pružný název a interpret, přímo v tabulce. |
| IMP-17 | D/I | Tentýž TrackGrid v editoru fyzického alba i v průvodci. |
| IMP-18 | D/U | Návrat k původnímu tlačítku bez přesunu stránky, korektní zrušení detailu a předchozí/další. |
| IMP-19 | D/I | Označit vše pro úpravy nemění obsah importu. Hromadné kredity, žánr, rok, disk a samostatné přečíslování po discích. |
| IMP-20 | D/U | Pravidelné karty, čtvercové nedeformované náhledy, přílohy bez obrázku mají stejný prostor. |
| IMP-21 | D/U | Výběr a hlavní obal mají inline indikátory, umístění a název zůstávají u položky. |
| IMP-22 | D/I | Hlavní JPG/PNG zahrne soubor, odebrání vyžaduje potvrzení návratu k automatice. Embedded a vzdálený obal zůstaly samostatné. |
| IMP-23 | D/U | Jednoprůchodová deduplikace vložených obalů podle digestu a stavu výběru; browser fixture rozšířen o 20 příloh. |
| IMP-24 | D/I | Běžně nové album. Jen u vhodného kandidáta a vybraných materiálů lze zvolit novou podsložku Artwork. |
| IMP-25 | D/I | Importovat odesílá platný hash a revizi bez nativní otázky. Samostatná potvrzení odstranění zůstala. |
| IMP-26 | D/I | Fáze, skutečný počet nebo neurčitý průběh, čekání na Worker, indexaci a výsledek. |
| IMP-27 | D/I | Dvojklik, návrat, F5, mezera v souhrnu, pozdní odpověď a 504. Rozhoduje detail úlohy. |
| IMP-28 | D/I | Po registraci krok 7, ponechání, odklad, kontrola a explicitní odstranění. Návrat do knihovny, Studia či další import. |

## Nálezy Dotu mimo registr

| ID | Stav | Evidence / zbývá |
|---|---|---|
| N-01 / DATA-001 | BLOKOVÁNO pro reálné dvojice | Syntetická kontrola fyzických kořenů a diskových tagů v A. Bez anonymizovaných cest, albumartist/album, discnumber, disctotal, tracknumber a ID původ konkrétních dvojic nelze prokázat. Neslučovat podle názvu. |
| N-02 | D/U | Velikost ikony tlačítka DR 17 px, běžné zalamování názvů, kontrola Studio 390/1024/1440. |
| N-03/N-04 | D/I | Rozhodnutí o originálech, F5, prázdný/pomalý souhrn, stav z detailu úlohy v A; znovu CI. |
| R-01 | D/U | Rozsah timeline bez implicitního margin, vnitřní šířky playback/timeline/transport při 360/390 v browser testu. |
| R-02 | D/U | Nové připojení nezačíná uloženým starým stavem; chybová odpověď zneplatní ovládání, následná autoritativní odpověď obnoví stav. Browser test 504 → offline → pause. |
| TEXT-001 | D/U | Český počet alb/interpretů/skladeb, kHz, neznámý DR a stav měření. Hodnoty DB se nezměnily. |

Původních 20 nálezů Dotu: historické stavy v ALPHA19_A.md. BUG-002/003/004, UX-002/003/004/007, UI-001/002, IMP-001 – izolované funkční pokrytí A a opakování B. PERF-001, UX-001, CONS-001/002, TEXT-001 – benchmark, načítání a rozměry B, provozní výsledek na NAS otevřený. BUG-001, UX-005/006, MISS-001 – respektovat zprávy A, regresi přidávání playlistů, více osob a návrat po zpoždění; manuální kontrola nemusí být úplná. DATA-001 je blokováno, viz výše. Nový Dot nebyl spuštěn na soukromé infrastruktuře.

## Výkon a ověření

Izolovaně: 84 cílených testů Pythonu (alpha19, ingest, alpha18, ingest_external) PASS před rozšířením testu retirement; 10 dostupných Node testů PASS a TypeScript/Vite PASS; po doplnění retirement prošlo 85 cílených testů (včetně 14 alpha.19) a zvlášť preflight guard. Lokální úplný pokus byl nad neúplným exportem zdrojů: 251 testů, 9 chyb a 1 selhání kvůli chybějícím instalačním souborům, player/linux modulům a skriptům (nejde o PASS celého projektu). Úplná sada je na GitHubu, kde Actions má celý checkout, skutečný ffmpeg/flac, browser, Compose a Windows runner. Původní neúplný lokální export byl následně doplněn přes autorizované GitHub blob čtení. Pro mezikrok `a618dac756905061a1f63ea7e1c0c346e218a859` všech 283 souborů odpovídalo vzdáleným blob SHA, znovusestavený git tree `808bc501ed3bfa25d1dd70ab300c30a9296e69c3` i celý Git commit měly shodný hash. Zdrojový ZIP vytvořen a kontrolován skriptem, nikoli odhadnut z lokálního výřezu. Kompletní Node sada v tomto ověřeném checkoutu 13/13 a build PASS. Chromium se podařilo obnovit z lokální závislosti; Studio browser a Import browser (včetně galerie, F5, 504, publikace a ponechání originálů) prošly. Kompletní první Python běh z ověřeného checkoutu: 325 testů, jedna chyba v existujícím testu `test_mpd_stream_command_timeout` při 50 ms limitu úspěšného loopback připojení v zatíženém prostředí. Opraven **test**, nikoli MPD/audio: nezávislý delší limit pro úspěšný handshake, explicitní zablokování odpovědi na status a kontrola skutečného zachycení příkazu; cílené opakování PASS. Na následném přesném SHA `17424f41b198ae3e258074e25f7e579f1e187e75` prošlo **325/325 testů Pythonu** a **13/13 Node**, TypeScript i Vite, Studio i Import browser a 36 kombinací geometrické regrese včetně plných popisků hlaviček; ověřený ZIP měl 283 shodných blobů a módů. Poslední vizuální retest odhalil přilepené popisky volby obalu na 360 px, proto je závěrečná úprava odděluje do samostatné skupiny a zmenšuje mobilní hlavičku průvodce; nové DOM ověření měří tři nepřekrývající se popisky. Na závěrečném SHA znovu provést celý gate. Vlastní prostředí nemá Docker CLI/daemon ani Windows runner; odpovídající gate zůstává v Actions. První dva nové běhy B byly při záznamu stále queued, bez výsledku; zelené A je nenahrazuje.

B syntetický benchmark 25k (Python 3.12 / SQLite 3.55.0). Níže první volání, medián 3 následujících v ms, SQL. Běh souběžně s vývojovými testy v izolovaném prostředí, nikoli měření NAS ani přesný A/B experiment.

| API | První | p50 | SQL |
|---|---:|---:|---:|
| skladby | 70,97 | 9,03 | 5 |
| alba | 116,10 | 114,67 | 4 |
| interpreti | 197,31 | 217,07 | 3 |
| FLAC | 35,26 | 34,86 | 5 |
| hledání | 129,37 | 103,56 | 19 |
| kontrola | 529,24 | 458,65 | 1 |
| duplicity | 28,66 | 26,92 | 1 |
| připravený preview | 49,06 | 60,94 | 13 |
| skladby při Workeru | 41,96 | 34,27 | 5 |
| hledání při Workeru | 131,75 | 309,02 | 19 |
| now-playing při Workeru | 51,99 | 49,06 | 8 |
| fronta při Workeru | 29,07 | 35,06 | 7 |

72 syntetických Worker dávek; preview (blokovaný i připravený): 4 scandir, 0 otevření FLAC. Staging: 2 file_hash, 1 inspect_flac, 0 analyze. Zachována integrita. V B lineární filtrace obalů, recyklace dostupných formátů ze snapshotu knihovny, zamezení zobrazení starého transportu jako aktuálního. Nedělat zásahy do audio pipeline kvůli benchmarku. CI měří API, HTTP TTFB katalogu a první vykreslený řádek zvlášť. Stejný lokální host, 25k fixture a browser, navigace→první viditelný řádek/karta, medián 3 opakování:

| Pohled | A (ms) | B mezikrok (ms) | B geometrická regrese (ms) | HTTP TTFB B geometrické měření (4 pokusy, ms) |
|---|---:|---:|---:|---|
| Skladby | 586,3 | 267,6 | 456,4 | 71,5 / 39,5 / 48,8 / 21,0 |
| Alba | 1149,2 | 559,9 | 1059,3 | 215,3 / 117,5 / 235,3 / 346,6 |
| Interpreti | 1994,6 | 1309,7 | 1438,8 | 1171,0 / 506,2 / 798,2 / 287,0 |

Vliv proměnlivého zatížení hostu je patrný; nejde o kontrolovanou procentní úsporu ani garantovanou latenci NAS. Geometrická regrese 9 rozlišení × 4 pohledy (36 kombinací), shoda hlaviček a buněk globální tabulky, dokument bez horizontálního přetečení. Na snímku 1440 px byl zkrácený popisek Formát a na 360 px select řazení; poslední úprava rozšiřuje sloupec Formát a odstraňuje zbytečné padding hlaviček, kontrola nezkrácených popisků součástí benchmarku. Syntetické screenshoty 360/1440 a importní detail jsou automaticky uloženy do odděleného Actions artefaktu, ne do zdrojové verze. Windows workflow reaguje i na VERSION a tento akceptační dokument, aby dokumentační SHA nemohl obejít finální gate.

## AT-01–14

| AT | Automatizovaná evidence | Praktická mez |
|---|---|---|
| 01 | v7/v8 migrace A, integrita a v8 reopen Core v izolovaném kontejneru | skutečný inventář vlastník |
| 02 | rozdílné kořeny, disc tags a konflikty test_alpha19 | produkční dvojice N-01 blokovány |
| 03 | identity, alternativy, Singles; backend regresní sada | shodné názvy a četní hosté v konkrétní knihovně |
| 04 | sedm kroků, F5, 504, mobilní detail, návrat fokusu | skutečné zpoždění proxy |
| 05 | syntetický FLAC/Worker/Compose, restart a porovnání integrity | skutečná ACL vlastníka |
| 06 | oddělená rozhodnutí, legacy, selhání, obnova, bezpečné retirement prázdného ověřeného adresáře; nevyřízený marker blokuje preflight | žádný destruktivní test na NAS |
| 07 | řazení, strom, ID, přímé otevření, posuvné tabulky | posouvání velké skutečné knihovny |
| 08 | playlisty, filtry, výběr, revize, kopie a příkazy fronty | dlouhé souběhy vlastníka |
| 09 | syntetické now-playing, zpožděný/pomalý/offline stav | fyzické přehrávače mimo rozsah |
| 10 | DR regrese, cache, compact Studio | dlouhé DR na konkrétním NAS neprovést bez vlastníka |
| 11 | review, duplicity, Neřešit | reálná identita alb neodvozovat z názvu |
| 12 | 25k benchmark, souběh Workeru, HTTP TTFB a vykreslení | odezva NAS/proxy otevřená |
| 13 | browser rozlišení, nested modaly, vnitřní scroll, galerie | ne všechny možné interaktivní kombinace |
| 14 | zdrojový ZIP a manifest ze skutečného SHA, SHA-256, preflight a rollback | praktická akceptace čeká na vlastníka |

[Thor upgrade a rollback](ALPHA19_THOR.md) · [Dot read-only](ALPHA19_DOT.md). Bez změn audio konfigurace, protokolu, schématu, mountů, vlastnického PC/NAS, main, tagu nebo release. GitHub Actions uchovává archiv s SHA-256 a manifestem jako dočasný artefakt. Kandidáta používat pouze po PASS Checks a Windows na přesném SHA.

**English.** Final B scope and evidence. Shared ergonomics and UI consistency, artwork, focus, localized metadata, player state, isolated archive and rollback. Synthetic CI is separate from practical acceptance, and the specific real disc mismatch remains blocked on owner-provided evidence.
