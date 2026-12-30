# Alpha.19 · blok A · výsledky a předání / evidence and handoff

30. 12. 2026 · vývojová větev dev · [specifikace a kritéria](ALPHA19.md) · [pořadí práce A/B](ALPHA19_HANDOFF.md)

## Co bylo změněno

- Výchozí alpha.18 `2328c85e2881cd43e6ce61b168b215adbee6547e`. Schválená E00 a plán `613d10b34d460d28620ee42b0eda039769c3cdbd`.
- Katalogová transakce a porovnání `19a82017758af59596f77df6333a66d9f789bf63`. [Checks](https://github.com/zafodtom/resoneth/actions/runs/52756110470) a [Windows](https://github.com/zafodtom/resoneth/actions/runs/52756110440) prošly.
- Studio, průvodce, Worker a Singles `4cfb2ee174c0dcd5d4369cf532305c299de50511`. [Checks](https://github.com/zafodtom/resoneth/actions/runs/52757801917) a [Windows](https://github.com/zafodtom/resoneth/actions/runs/52757801827) prošly.
- Katalog, fronta, uložené vazby a diagnostika disků `bea46f4e22527f76e98f659c5fffde92e6175f6a`. [Checks](https://github.com/zafodtom/resoneth/actions/runs/52758625826) a [Windows](https://github.com/zafodtom/resoneth/actions/runs/52758625838) prošly.
- Ověření původních tagů na vyžádání, porovnání rozpracovaných údajů a obnova přes výpadek seznamů `f87683cf132a78c929be73b8936eca11993ef499`. [Checks](https://github.com/zafodtom/resoneth/actions/runs/52759316285) a [Windows](https://github.com/zafodtom/resoneth/actions/runs/52759316246) prošly na tomto kódu. Závěrečný stav CI ověřovat znovu na SHA včetně dokumentace.

Verze balíčků zůstává na alpha.18 do B. Žádné nové schéma, SQLite v8. Stejný protokol 1 a přehrávací řetězec. Bez nasazení nebo vydání. Stav „dokončeno“ znamená funkční rozsah v izolaci, praktické ověření vlastníkem je samostatné. „Částečně“ identifikuje konkrétní zbytek. „Zbývá“ je předáno B. „Blokováno“ vyžaduje chybějící důkaz.

## Matice 49 požadavků

| ID | Stav | Reprodukce, důkaz a zbývající práce |
|---|---|---|
| GUI-01 | částečně | Nové šířky dle typu tabulky. B porovná dlouhé názvy, prázdné místo a zarovnání na všech šířkách. |
| GUI-02 | dokončeno | Knihovna → Alba → Seznam. Místo Obsahu rok, počet skladeb a DR, včetně konfliktu. Technické filtry zůstaly. DR alba je informativní. |
| GUI-03 | dokončeno | Skladby bez čísla. Uvnitř alba, v historii i editorech se čísla zachovávají. |
| GUI-04 | zbývá | B porovná skutečné mezery mezi akcemi ve všech sekcích s playlistem. |
| GUI-05 | dokončeno | Společná lišta pro oba pohledy. Přepnout z dlaždic na seznam v Albech. |
| GUI-06 | částečně | Lišta má pružné šířky a zalamování. B doměří desktop s podžánrem i malé šířky. |
| GUI-07 | částečně | Společné pořadí hledání, žánru, formátu a řazení. B sjednotí přesné pozice a výšky při aktivaci filtrů. |
| GUI-08 | dokončeno | Zvolit rok, přepnout pohled, kliknout Rok a ověřit směr i select. Jeden stav pro oba způsoby. |
| GUI-09 | dokončeno | Přepínač mění jen rozložení. Dotaz, filtry, směr a výběr zůstávají při stejném URL dat. Výběr je viditelný v seznamu. |
| GUI-10 | částečně | Shodné TrackHead, TrackCols, TechnicalFilters a SortControls. Všechny playlisty používají Contents. B dotáhne rozdíly filtrů, dostupné formáty a styly. |
| GUI-11 | dokončeno | Spuštění přes nabídku Fronta. Oba režimy nahrazují frontu až po potvrzení. Náhodné spuštění u Neoblíbených zůstává nedostupné. |
| GUI-12 | dokončeno | Přidat, další, nahradit, nahradit a spustit postupně či náhodně. Test kontroluje jiný cíl, výběr, revizi, řazení a start v těle požadavku. |
| GUI-13 | dokončeno | Název v playlistu je textové tlačítko bez rámu se zachovaným otevřením a klávesnicí. |
| GUI-14 | částečně | Společné sloupce skladeb bez pořadí, DR bez zalomení. B ověří úzké tabulky, akce a minimální šířky. |
| GUI-15 | dokončeno | Ve Studiu sbalit a rozbalit Album 98 beze změny vybraného alba. Přímý vstup testován i pro stejnojmenné osoby. |
| GUI-16 | dokončeno | AlbumBranch řadí jediný disk přímo pod album, více disků oddělí. Test kořenů a konfliktů níže. |
| ST-01 | dokončeno | Upravit album → Získat údaje. Vedle externích skladeb jsou skutečné řádky z katalogu, místní názvy a délky. |
| ST-02 | dokončeno | Vzorek 14/11, nejednoznačnost, rozpor délky, pozice na více discích, ruční přiřazení a vazba 1:1. Změny návrhu se zohlední při dalším porovnání. |
| ST-03 | dokončeno | Volba hodnot po polích, vlastní text a skupiny. Hromadné názvy přeskočí ruční název, jednotlivá explicitní volba změní návrh. |
| ST-04 | dokončeno | Zkontrolovat změny a uložit. Atomická aktualizace podle stabilních ID. Změna verze, cizí ID a kolize odmítnuty, historie, fronta, hodnocení a playlist zachovány. |
| ST-05 | částečně | E00 schválena. Strom, záložky, editor, poznámky, technika, rok a oddělené profily jsou dostupné. B viz níže, zejména sjednocení vstupů a původu dat. |
| IMP-01 | částečně | Skupiny akcí v lištách, B doměří zalomení, šířky a hustotu. |
| IMP-02 | částečně | Sedm kroků, hlavička, navigace, stav a obnova. B prověří scroll, fokus, umístění a vnořené dialogy na mobilu. |
| IMP-03 | dokončeno | Krok 1 obsahuje tabulku původních údajů, cesta je v detailu. |
| IMP-04 | dokončeno | Zrušit vše zakáže pokračování, opětovný výběr vrátí vhodné skladby. |
| IMP-05 | dokončeno | Nový návrh předvybere FLAC. Neplatné položky je nutné vyřadit. Starší explicitní volbu nepřepisovat, DSD zápis blokován. |
| IMP-06 | dokončeno | Výběr k importu je v kroku 1 s počtem a souhrnem příloh, označení pro editaci v kroku 3. |
| IMP-07 | částečně | Dvě stejně široké hodnoty v jednom řádku, filtr rozdílů a stav výběru. B ověří čitelnost na úzkých displejích. |
| IMP-08 | dokončeno | Aktuální, ze zdroje, doplnit chybějící, ruční změna a přehled počtu. Převzetí mění jen návrh. |
| IMP-09 | dokončeno | Stejná pole ve spárovaných řádcích, číslování vyžaduje vlastní akci. Bez páru nelze převzít údaje skladby. |
| IMP-10 | částečně | Výsledky nesou dostupná rozlišení, ID a nesoulad počtů. Podrobnost záleží na adaptéru. B ověří shodné názvy a chybějící metadata každého zdroje na mocku. |
| IMP-11 | dokončeno | Chybějící externí hodnoty se nepřebírají. Ruční hodnoty chrání hromadná volba, detail lze zrušit. |
| IMP-12 | dokončeno | Jeden Compare se dvěma způsoby uložení. Studio přes změny alba, import přes kontrolovaný výběr návrhu. |
| IMP-13 | dokončeno | Jediná bezpečná shoda je předvybrána. Při kolizi zvolit profil, alternativní jméno nebo nového interpreta. Kontrola se opakuje nad revizí. |
| IMP-14 | dokončeno | Jméno a kontext diskografie místo interních ID. Zkontrolovat dvě stejnojmenné osoby. |
| IMP-15 | dokončeno | Sloučený krok 2, jeden návrh a práce bez poskytovatele. Další porovnání bere již upravené hodnoty. |
| IMP-16 | částečně | TrackGrid zobrazuje vybrané audio, identitu, čas, DR a detail. B zkontroluje rozměry a tabulku pro mobil. |
| IMP-17 | dokončeno | Tentýž TrackGrid v editoru fyzického alba i v průvodci. |
| IMP-18 | částečně | Modální detail, pohyb mezi skladbami, použít nebo zrušit. Přesnou pozici a fokus po návratu ve všech šířkách dotestovat v B. |
| IMP-19 | dokončeno | Označit vše pro úpravy nemění obsah importu. Hromadné kredity, žánr, rok, disk a samostatné přečíslování po discích. |
| IMP-20 | zbývá | Finální responzivní rozměry karet a náhledů patří B. |
| IMP-21 | částečně | Ovládání výběru, umístění a názvu je u souboru dle typu. B sjednotí geometrii karet. |
| IMP-22 | dokončeno | Hlavní JPG/PNG zahrne soubor, odebrání vyžaduje potvrzení návratu k automatice. Embedded a vzdálený obal zůstaly samostatné. |
| IMP-23 | částečně | Ověřené skupiny shodných a podobných obrázků, testy embedded a externí vazby. B ještě galerie s desítkami položek. |
| IMP-24 | dokončeno | Běžně nové album. Jen u vhodného kandidáta a vybraných materiálů lze zvolit novou podsložku Artwork. |
| IMP-25 | dokončeno | Importovat odesílá platný hash a revizi bez nativní otázky. Samostatná potvrzení odstranění zůstala. |
| IMP-26 | dokončeno | Fáze, skutečný počet nebo neurčitý průběh, čekání na Worker, indexaci a výsledek. |
| IMP-27 | dokončeno | Dvojklik, návrat, F5, mezera v souhrnu, pozdní odpověď a 504. Rozhoduje detail úlohy. |
| IMP-28 | dokončeno | Po registraci krok 7, ponechání, odklad, kontrola a explicitní odstranění. Návrat do knihovny, Studia či další import. |

Součet je 33 dokončených, 14 částečných a 2 zbývající požadavky. Nálezy Dotu níže se do 49 nezapočítávají.

## Zjištění Dotu a diagnostika

| ID | Stav po A | Důkaz nebo úkol pro B |
|---|---|---|
| N-01 / DATA-001 | blokováno pro konkrétní dvojice | Syntetické vstupy 23+26, 12+10 a 12+13. Společný kořen s CD1/CD2 se shodnými tagy vede ke stejnému kořeni, oddělené fyzické kořeny zůstávají různé. Disk 1 uvnitř CD2 vyvolá konflikt. To neurčuje skutečné původy dvojic A/B. Bez zásahu do resolveru či slučování. |
| N-02 | zbývá | B omezí ikonu měření v hlavičce Studia a ověří zalamování názvů při 390 px i desktopu. |
| N-03 | dokončeno v izolaci | Dokončený import čeká na rozhodnutí. Výslovné ponechání uzavře položku, zachová původní soubor i jeho kontrolní součet. |
| N-04 | dokončeno v izolaci | Před první odpovědí se zobrazuje výpustka. Prázdný stav až po načtení. Souhrn s přechodně prázdnými seznamy nezavře úlohu. |
| R-01 | zbývá | B změří scrollWidth a clientWidth uvnitř .playback a .timeline při 360 a 390 px. Test .transport nestačí. |
| R-02 | částečně | Opožděný stav simulovaného přehrávače, chybějící Worker a retry 504 v testech. B doplní střídání opožděných, neaktuálních a offline odpovědí. |
| TEXT-001 | částečně | Čas, počty a kHz využívají stávající formátování. B dohledá zbývající skloňování, tisíce, jednotky a prázdné výsledky. |

Pokud vlastník dodá anonymizované podklady, pro každý soubor porovnat relativní kořen a označení složky disku, album, albumartist, discnumber, disctotal, tracknumber, katalogové album_id, series, review a příznak ručního spojení. Pro stejná data napsat reprodukci nad dočasnou DB. Shodný název sám nikdy neopravňuje ke sloučení. Data z NAS nebyla vyžádána ani čtena.

### Původních 20 položek reportu alpha.18

Výchozí stav Dotu níže zůstává historickou evidencí. Nejde o nový běh Dotu nad alpha.19.

| Stav v reportu | ID | Návaznost |
|---|---|---|
| Opraveno (10) | BUG-002, BUG-003, BUG-004, UX-002, UX-003, UI-001, UI-002, UX-004, UX-007, IMP-001 | Regrese souhrnů, F5, článků, rozlišení alb, filtrů, navigace a oddělení originálů. Nové vady rozměrů se sledují zvlášť. |
| Částečně (6) | PERF-001, UX-001, CONS-001, CONS-002, DATA-001, TEXT-001 | B měření, načítání, stav zařízení, texty. DATA-001 má podmínku důkazu výše. |
| Neověřeno (4) | BUG-001, UX-005, UX-006, MISS-001 | A pokryla izolovaný náhled 504, výběr identity, práci s playlistem a obnovu originálů. B cíleně opakuje zpoždění při vytvoření playlistu, četné hosty, starší potvrzení identity a negativní scénáře. |

## Ověření A a akceptace

Na commitu `f87683c` dokončil GitHub Checks 321 testů Pythonu s výsledkem OK. Prošly také testy a sestavení Control, obě browser sady, syntetický benchmark 25 000 skladeb a izolovaný Compose test se změnou pracovní kopie FLAC a obnovou po restartu. Windows Player prošel samostatně. Na stejném kódu prošly lokálně oba kompletní browser skripty včetně mezery v souhrnu importu a F5 v kroku 7.

| Navigace do první vykreslené položky na CI | První měření (ms) | Medián dalších tří (ms) |
|---|---:|---:|
| Skladby | 178,3 | 154,1 |
| Alba | 248,8 | 271,0 |
| Interpreti | 381,8 | 384,5 |

Jde o `bench_alpha18_browser.py` na dočasném běžci, po inicializaci aplikace. Hodnoty nelze přímo srovnávat s měřením na NAS. B má zvlášť posoudit TTFB, vykreslení a souběh úloh.

Izolovaně proběhlo 82 testů příkazem `python -W ignore -m unittest test_alpha19 test_ingest test_alpha18 test_ingest_external` při PYTHONPATH obsahujícím kořen a tests. Včetně 11 případů alpha.19. TypeScript a produkční sestavení Control prošly. Lokální výběr Node obsahoval deset testů. Kompletní sada Node na GitHubu pro f87683c měla 13 úspěšných testů. Kontrola v Chromiu používá izolovaný server a syntetické přehrávače. Studio ověřilo výběr, ruční hodnotu proti návrhu poskytovatele, strom, řazení, přesměrování fronty a dva režimy přehrávání. Import ověřil kroky, zrušení detailu, návrat, zpoždění a opakování po 504. Test publikace používá syntetický FLAC, skutečnou smyčku Workeru, dvojklik a rozhodnutí o originálech. Neprovádí poslech.

Při opakování testu publikace se jednou neobjevilo Dokončení v limitu 45 s. Přesná příčina tohoto běhu nebyla zachycena. Zjištěnou možnost předčasného zavření na základě dvou seznamů jsme odstranili. Nový test vynutí chybějící úlohu v obou seznamech, ověří zobrazení výsledku i po F5 a jediný záznam v DB. Izolovaně prošel. V B opakovat i při pomalém přechodu mezi registrací a rozhodnutím.

| AT | Doloženo v izolaci nebo v předchozí evidenci | Zbývající ověření |
|---|---|---|
| AT-01 | test_alpha18, migrace v7, reference, záloha a obnova | B zopakovat otevření v8 a kontrolu identit. |
| AT-02 | test_disc_roots, test_disc_evidence, migrace více disků | N-01 pouze s podklady. |
| AT-03 | Typy cíle, volby osob a reindexace | Více hostů a vizuální rozlišení stejných jmen. |
| AT-04 | Sedm kroků, F5 a náhled 504 | Mobil, ztráta spojení při ukládání a návrat mezi zdroji. |
| AT-05 | Publikace, porovnání audia, konflikt, opakování, návrat ze stavu mezi přesuny | B zopakovat Compose včetně aktualizace. |
| AT-06 | Ponechání, standard, force, folder, změna složky, přerušení a obnova | Další negativní test legacy bez dokladu. |
| AT-07 | Katalog, řazení, strom a přímý vstup | Delší pohyb, scroll, F5 ve více otevřených větvích. |
| AT-08 | Identita výběru, revize, filtry, kopie a příkazy simulované fronty | Opožděná odpověď po založení seznamu. |
| AT-09 | Simulace stavu a výběru cíle | R-01 a R-02, fyzické přehrávače mimo rozsah. |
| AT-10 | DR regrese, přeměření a cache | B mobilní rozměry a souběh dlouhých úloh. |
| AT-11 | Syntetické konflikty a stávající kontroly | B cílená regrese duplicit a Neřešit. |
| AT-12 | Syntetický benchmark 25k v Checks | B měření před a po, oddělit API a vykreslení, uvést skutečný rozsah souběhu. |
| AT-13 | 21 kombinací ve třech pohledech a sedmi rozlišeních, další samostatné browser testy | B obrazová evidence, 360, 1440, modaly, vstupy a vnitřní scroll. |
| AT-14 | Evidence A, kontrola obou běhů na HEAD | B finální verze a balíček s kontrolou obsahu, otiskem, zálohou a rollbackem. Praktická akceptace vlastníkem zůstává otevřena. |

## Závěrečná kontrola zápisů A

Nad dokumentačním commitem `23ae86caf97feacbdf320a85937f7fb7b0ef589c` jsme doplnili kontrolu dostupnosti v revizi alba, odmítnutí dvou vazeb téhož poskytovatele v jedné transakci a ochranu při rozporu nového čísla disku s jednoznačnou složkou CD. Syntetický test upravuje současně dva řádky a ověřuje, že chyba druhého vrátí i první. Editace se nedotýká uloženého audia. Po doplnění těchto kontrol prošlo v izolaci všech 83 cílených testů, z toho 12 pro alpha.19.

Na následném syntetickém katalogu s 22 584 skladbami, 904 alby a 91 interprety prošly dvě stránky po 50 položkách bez překryvu pro název a DR skladeb, rok alb a počet alb interpreta. Při prvním porovnání 14/11 se stejně dlouhými skladbami si názvy „Píseň 1“ a „Píseň 11“ konkurovaly o stejný výsledek. Na commitu `add78eb519582c73a2eb7adf9f76c0642d1285ec` se tak navrhlo jen 10 jistých párů. Následná oprava rozlišuje číselné části názvů, upřednostňuje ověřenou identitu nahrávky a jednoznačnou shodu pozice a názvu. Při shodné síle více kandidátů je nutná ruční volba. Nová regrese zahrnuje i opačné pořadí vstupů.

Po opravě se v izolaci přes API s náhradou externího adaptéru spárovalo 11 položek, 3 bonusy zůstaly bez přiřazení a po uložení se změnil jen jeden vybraný řádek. Stará revize byla odmítnuta, kontrola cizích klíčů bez chyb. Po rozšíření na 13 případů alpha.19 prošlo 84 cílených testů.

Finální SHA je společný commit této evidence, Core a testu. Oba běhy pro tento SHA najde B v Actions podle hodnoty dev HEAD předané v chatu. Windows Player má filtr na cesty a u samostatného dokumentačního commitu se nespouští.

## Co musí převzít B

1. Načíst aktuální dev, porovnat s předaným SHA a oběma výstupy Actions. Ověřit i poslední dokumentační commit. Při rozdílu prohlédnout změny, nepřepisovat dev. Jako zdroj cíle použít E00 a registr, nikoli pouze součet splněných řádků.
2. Vedle matice dokončit detaily E00. Katalogové změny jsou jeden návrh. Encyklopedie, portréty a existující profily mají stále vlastní explicitní potvrzení. V editoru skladby jsou články ke čtení, jejich editace je ve Studiu. Sjednotit vstupy, nabídky zdrojů a rozlišení původu hodnot. Vybraná katalogová změna Studia je interní ruční přepis, samostatné propojení alba vyžaduje souhlas. Import uchovává původ od poskytovatele. Nezaměnit tyto mechanismy. Doplnit výběr podžánrů podle stávajícího číselníku, otestovat ruční přepsání více rozdílných hodnot, polohu stromu a návrat po expiraci. Uložení na serveru je hranicí obnovy při F5. Zavření může vyžadovat nejprve vyřešit chybu.
3. Pro běžnou publikaci zachovat atomický přesun adresáře. Doplnění existujících Singles je žurnálované po souborech. Během přerušení mohou být v cíli jednotlivé soubory před dokončením celé sady. Rezervace blokuje souběžnou indexaci. Při rozdílném inode, obsahu nebo kolizi nepokračovat násilím. Ověřit úklid prázdného pracovního adresáře až po zániku potřeby obnovy. Pro testy používat jen syntetické kopie.
4. Uzavřít B01–B07 podle [plánu](ALPHA19_HANDOFF.md). Plná regrese, dokumentace a změna verze patří B. Bez nasazení, merge, tagu nebo release. Neoznačovat úspěšné automatické testy za praktickou akceptaci.

**English.** A delivers a shared draft comparison and track grid, revision-checked catalog transactions, a seven-step import and journaled Singles append. The table separates implemented behavior from remaining UI work and unverified evidence. B owns the remaining checks, version and package. Recheck both workflows for the exact documentation-inclusive dev head. No production changes.
