# Resoneth 0.9.0-alpha.19 – Stabilization & Refinement

Schváleno 30. 12. 2026 na dev po E00.1–3. Specifikace určuje cíl. Stav a ověření patří do [předání](ALPHA19_HANDOFF.md). Základ [alpha.18 B](ALPHA18_B.md), 2328c85e2881cd43e6ce61b168b215adbee6547e, úspěšné Checks 52623843438 a Windows 52623843513. Základní import prakticky vyzkoušen vlastníkem, akceptace částečná. Platí ochrany [alpha.18](ALPHA18.md) a Trimenor. Historická čísla kroků v registru označují původní obrazovky.

## E00.1 Studio

Sbalitelný levý strom a hlavní plocha bez stálého inspektoru. Oddělit šipku a výběr, souběžné větve, přímé vstupy, cestu a návrat včetně F5, výběru a scrollu. Interpret má diskografii včetně účastí, údaje, encyklopedii, obrázky a poznámky. Přejmenování osoby nesmí měnit kredity bez samostatného náhledu. Alias a shodu ukládat výslovně. Album má obal, typ, rok, parametry a DR, kompaktní měření a získání údajů. Záložky Skladby, Údaje alba, Encyklopedie, Obaly a materiály, Technické údaje a Poznámky. Oddělit katalogový a případný původní rok (YYYY), odstranit duplicitní editaci data v článku bez ztráty hodnot. Rozdílné hodnoty zachovat do explicitního sjednocení. Technika a původní tagy jen ke čtení, obaly jako interní preference.

Jeden návrh katalogových změn alba a jednotlivých skladeb s počty, rozdíly, zahodit, ochranou odchodu a jediným uložením v transakci po ověření verze a členství. Společný tabulkový editor v obou kontextech. Hromadně žánr/podžánr, rok, disk, interpret, kredity, explicitní přečíslování po discích, obnova původních údajů. Detail v modalu s identitou skladby, metadaty, autory, textem, encyklopedií, technikou a předchozí/další skladbou. Při zrušení detailu zachovat ostatní rozpracované změny.

## E00.2 Společné porovnání

Jeden poskytovatel na vyžádání, poslední volba podle objektu, upravitelný dotaz, načtení existující vazby nebo nový výběr. Výsledky s důvody shody a dostupnými náhledy. Album, skladby, interpret, informace o albu a obrázky podle možností zdroje, počty změn, filtr rozdílů. Jazykové varianty, zdroj, ID, licence a předchozí hodnoty zachovat. Stejná logika v návrhu importu a Studiu. Místní strana je vždy aktuální návrh, včetně předchozích poskytovatelů. Návrat z porovnání nic nemění, použití mění návrh, schválené hodnoty se uloží až při uložení Studia nebo dokončení importu. Oddělit potvrzení vazby, náhradu vazby a převzetí údajů. Chyba či expirace nesmí zahodit předchozí práci.

Jednoznačné páry 1:1, přednost důvěryhodné identity, dále disk, číslo, titul, délka a interpret. Nejisté vyžadují ruční volbu. Zobrazit i nepřiřazené na obou stranách. Volba názvů, interpretů a číslování zvlášť, délka jen pro porovnání. Hromadná volba přeskočí ruční hodnoty a oznámí počet. Převzetí nesmí přidat neexistující audio, změnit bonusy ani vytvořit kolizi.

## E00.3 Import

Vstupní seznam nových/rozpracovaných návrhů, originály a chyby. Analýzu automaticky využít, úpravy ukládat s revizí, při změně obnovit závislá data a plán. Zachovat krok, návrh a rozpracovanou úlohu při zavření/F5, nezopakovat akci. Rozlišit uloženo, ukládání a chybu.

1. Obsah importu. Jediný výběr audia, původní tagy, souhrn příloh. Rozdělení má vlastní režim. Spojení, kontrola, zrušení a bezpečné odstranění v pokročilých volbách.
2. Album a metadata. Sloučit původní 2/8 a 3/8, jednotný editovatelný návrh i offline, volitelný editor E00.2, typ a identity včetně seskupených hostů, po změně kreditu přepočítat. Případná změna sdíleného profilu vyžaduje informovaný výběr.
3. Skladby. Pouze zařazené skladby, checkbox pro úpravy, odkaz zpět na výběr a přístup k porovnání.
4. Obaly a soubory. Náhled, samostatné skupiny výběru, hlavní místní obrázek aktivuje zahrnutí, vyřazení vyžaduje novou volbu. Výchozí vynechání CUE, playlistů, videa a neznámých položek.
5. DR. Zachovat měření, cache, přeměření a pravidla zápisu.
6. Import. Aktuální plán, počty, cíl, vynechané soubory, duplicity, blokátory, skutečný průběh. Další samostatné album pouze po rozhodnutí. Artwork jen do nové podsložky zvoleného existujícího alba pro vhodné obrázky/PDF bez změny audia.
7. Dokončení. Po potvrzené registraci přechod do knihovny, Studia, na další import nebo rozhodnutí o originálech. Odložit, potvrdit ponechání, odstranit ověřené, pokročilé odstranění celé složky či vynucené po potvrzení rozsahu a identity. Žádné automatické mazání ani opakování. Po uzavření bez archivu.

Nové album a kompilace jednoho interpreta pod interpreta, Various Artists do VariousArtists, soundtrack do OST. Žádné přesuny již uložených alb. Singles je volba zařazení pod interpreta do _Singles, zachová čísla a individuální DR, nevyžaduje obal, nezapisuje album DR. Opakované přidání musí řešit kolizi po souborech, přesnou identitu rodiče, přerušení a bezpečnou obnovu bez přepisu stávajícího obsahu. Core jediným vlastníkem DB, zápis tagů výlučně Worker na ověřených nových kopiích, DSD zápis uzavřen.

## Registr 49 požadavků

## 3. E01 – společná knihovna a playlisty

### Knihovna

| ID | Požadavek |
|---|---|
| GUI-01 | Symetričtější, vyvážené rozložení sloupců v tabulkách. Textovým sloupcům poskytnout smysluplnou šířku, číselným přiměřeně úzkou; odstranit obrovské mezery a zbytečné ořezávání názvů. |
| GUI-02 | Odstranit sloupec Obsah v tabulce Alb (dlouhý název složky, opakovaný interpret/název, technická metadata); nahradit samostatnými sloupci Rok, Skladby a DR. Podrobnosti ponechat v detailu, technické filtry zachovat. |
| GUI-03 | Odstranit číslo skladby z globálního přehledu Skladeb, nikoli z dat, alba, disků nebo editoru. |
| GUI-04 | Jednotná malá mezera mezi akčními ikonami napříč aplikací. Vzor: současná vyhovující mezera v Playlistech (orientačně 4 px). |
| GUI-05 | Identická hlavička při seznamovém a dlaždicovém zobrazení, včetně ovládacích prvků a jejich polohy. |
| GUI-06 | Na desktopu související filtry a ovládání na jednom řádku, ne vysunutý přepínač na další řádek. Na úzkých displejích responzivní kompaktní řešení bez přetékání. |
| GUI-07 | Sjednotit pořadí, výšku a polohu společných filtrů v Interpretech, Albech a Skladbách; specifické filtry jen dle relevance. |
| GUI-08 | Stejné ovládání řazení v obou zobrazeních; kliknutí do hlavičky tabulky a řazení hlavičky synchronizovat. |
| GUI-09 | Při přechodu seznam/dlaždice zachovat hledání, filtry a řazení; neměnit sémantiku výběru bez důvodu. |

Cílové sloupce:
- Interpreti: výběr, Název, Alb, Skladby, Délka, akce fronty/stávající akce.
- Alba: výběr, Název, Interpret, Rok, Skladby, DR, Délka, akce.
- Skladby: výběr, Název, Interpret, Album, Délka, Formát, DR, akce.
- Text vlevo, číselné hodnoty a krátké údaje konzistentně, čitelné DR bez zalomení. Sloupce a hlavičky ve společném rozložení a stejné vizuální identitě.
- Vyhledávání vlevo, společné filtry následně, specifické filtry podle obsahu, řazení a přepínač vpravo. Zachovat abecedu, pevná záhlaví, výběr, hromadné akce, filtry, rychlé načítání. Nepřidávat nerelevantní filtry jen kvůli vizuální shodě.
- Návrh: společná komponenta hlaviček, tabulek a akcí místo samostatných nesynchronizovaných variant.

### Playlisty, Oblíbené a Neoblíbené

| ID | Požadavek |
|---|---|
| GUI-10 | Shodné hlavičky/filtry a tabulka Oblíbených, Neoblíbených a uživatelských playlistů, sjednocené s knihovnou skladeb. |
| GUI-11 | Odstranit redundantní samostatná tlačítka Přehrát a Náhodně a další duplicity, protože možnosti správy fronty již poskytují stejnou funkci. Před odstraněním ověřit funkční ekvivalenci. |
| GUI-12 | Zachovat stávající akce přidat do fronty, nahradit frontu včetně relevantních možností přehrávání a náhodného pořadí. |
| GUI-13 | Název skladby jako běžný klikací text stejně jako v knihovně, bez rámečku a pozadí tlačítka; zachovat původní navigaci a klávesnicovou dostupnost. |
| GUI-14 | Shodné rozložení sloupců s Knihovnou/Skladby, bez čísla pořadí; DR a další krátké hodnoty nezalamovat. |

Ponechat relevantní operace správy playlistů: nový, upravit, duplikovat, smazat, odebrat výběr; vestavěným seznamům nepřidávat neplatné akce. Zachovat hodnocení, členství, identitu a persistenci playlistů; neobnovovat ruční řazení odstraněné v alpha.18.

## 4. E02 – Studio a společný editor metadat

### Strom a hierarchie

| ID | Požadavek |
|---|---|
| GUI-15 | Obnovit samostatnou možnost rozbalení a sbalení jednotlivých alb ve stromu. Výběr uzlu a rozbalení mají jednoznačné ovládání. |
| GUI-16 | U skutečně jednodiskového alba nedělat mezilehlý uzel CD 1: skladby přímo pod albem. U vícediskového alba samostatné rozbalitelné disky; neodstranit čísla disků ze zdrojových dat. |

Zachovat navigaci z Playeru/Knihovny, otevření správného interpreta/alba/skladby a breadcrumb; stav stromu při editaci pokud možno nepřestavovat zbytečně.

### Externí metadata a úpravy

| ID | Požadavek |
|---|---|
| ST-01 | Zobrazit skutečné katalogové názvy skladeb vedle názvů z externího zdroje, nikoli prázdný lokální seznam a vzdálený seznam pouze jako informaci. |
| ST-02 | Navrhnout párování disk/číslo/délka/další dostupná metadata; zobrazit nejisté/nepřiřazené a umožnit ruční opravu. Žádné tiché nepřesné párování, zejména u bonusů a různého počtu skladeb. |
| ST-03 | Individuální i hromadný výběr hodnot k převzetí; editace přímo při porovnání. |
| ST-04 | Vybrané názvy a další schválené hodnoty uložit do skutečných záznamů správných skladeb, ne pouze do encyklopedických údajů alba. Nevybrané záznamy nezměnit; zachovat stabilní ID a respektovat hranice zápisu. |
| ST-05 | Podrobná koncepční revize editace interpreta, alba a skladby, včetně hromadných úprav, katalogových a encyklopedických údajů, externích zdrojů, obalů, duplicitních polí a rozložení editoru. |

Příklad: album s 11 skladbami. Dialog získávání údajů ukazuje seznam skladeb Discogs pouze pro čtení, přitom v lokálním albu existuje 11 skutečných skladeb. Cíl: porovnat konkrétní řádky, vybrat hodnoty a uložit do zvolených skladeb. V inspektoru je rok vydání dvakrát, jako katalogové pole i encyklopedický text. Ujasnit význam/zdroj a zamezit duplicitnímu editování; zachovat smysluplná encyklopedická data a jazyk.

Společný porovnávací editor má být použitelný v importu i Studiu; společný tabulkový editor skladeb rovněž. Nevyžadovat identický celý kontext: import pracuje s návrhem, Studio s existujícími daty; zápisová pravidla a potvrzení odpovídají scénáři. Opravit velké tlačítko DR (viz N-02).

## 5. E03 – importní průvodce: ergonomie, společný editor a průběh

Uživatel skutečně provedl import, průvodce má lepší základ než dříve. Neměnit princip bezpečného publikování ověřených kopií, řízení Workeru a práce s originály. Cílem je odstraňovat redundantní kroky a nejasnosti, nikoli přidat další vrstvu procesu.

| ID | Požadavek |
|---|---|
| IMP-01 | Na desktopu související tlačítka v jedné řadě, kompaktně, při malé šířce přístupné responzivně. |
| IMP-02 | Jednotný modal s hlavičkou, srozumitelným názvem, pořadím kroku, konzistentní šířkou, stálým umístěním Zpět/Pokračovat/Zavřít, scroll pouze tam, kde je nutný, a jednoznačným stavem návrhu. |

### Původní údaje (dosavadní 1/8)

| ID | Požadavek |
|---|---|
| IMP-03 | Dlouhý seznam cest a technických vět nahradit přehledným tabulkovým náhledem stávajících údajů. Cesta může být v detailu. |
| IMP-04 | Výběr všech / zrušit výběr všech skladeb jedním krokem. |
| IMP-05 | Standardně vybrat všechny rozpoznané audio skladby vhodné k importu nového alba, přitom respektovat již uloženou uživatelskou volbu a bezpečnostní omezení. |
| IMP-06 | Jasně sdělit, že jde o kontrolu obsahu a výběr toho, co importovat. Nemít prázdné checkboxy bez zřejmého účelu, rozlišit audio a přílohy. |

### Externí zdroje (dosavadní 2/8)

| ID | Požadavek |
|---|---|
| IMP-07 | Porovnání rozdělit na dvě stejně široké části: původní údaje a nově získaná data. Jednotlivé položky na stejných řádcích, zřetelně vybraná hodnota a rozdíly. |
| IMP-08 | Jednoduchá volba levá/pravá hodnota a možnost úpravy přímo v porovnání; hromadně všechny původní / ze zdroje / jen chybějící. Okamžitě zřejmý výsledný stav. |
| IMP-09 | Stejný princip i pro skutečné spárované skladby, zejména název, interpret, disk a číslo; srozumitelné ruční párování (viz ST-02). |
| IMP-10 | Rozlišit jinak stejně nazvané výsledky vyhledávání rokem, zemí, vydavatelstvím, katalogovým číslem, počtem skladeb a případně formátem. Nesouhlas počtu/informací označit; nezobrazovat „Zdroj nevrátil výsledek“, pokud výsledky existují. |
| IMP-11 | Nikdy automaticky nenahradit platný údaj prázdnou hodnotou externího zdroje. Přepsání ručně upravené hodnoty vyžaduje zřetelnou volbu; zrušení volby nesmí nepozorovaně měnit data. |
| IMP-12 | Stejný porovnávací editor v importu a Studiu; převzít funkční logiku i ergonomii, nikoli jen CSS. |

Příklad syntetický případ 14/11: lokálně 14 skladeb, vybraný výsledek Discogs pouze 11. Zachovat bonusové/nepřiřazené lokální skladby, nepřepsat jejich metadata nebo pořadí bez explicitní volby. Vyhledávání na vyžádání, práce s identitou i bez externího zdroje zůstává možná; přehledně odlišit potvrzení samotné identity od převzetí dat. Získaná data nezapisovat automaticky.

### Album (dosavadní 3/8)

| ID | Požadavek |
|---|---|
| IMP-13 | Jednoznačnou existující shodu interpreta předvybrat po ověření; u nejasné shody jasně nabídnout existujícího nebo nového interpreta, ruční řešení aliasu. |
| IMP-14 | Nezobrazovat interní ID interpreta v běžné volbě, pouze lidsky čitelné rozlišení; interní ID ponechat pro diagnostiku. |
| IMP-15 | Společná metadata vybírat/editovat v předcházejícím porovnání, případně je zde už pouze ověřit. Jeden autoritativní návrh hodnot, žádné dvojí vyplňování. |

Použít pravidla E00.3 a čtyři katalogové typy. Rok YYYY, zachovat fyzická alba bez samostatné entity Vydání.

### Skladby (dosavadní 4/8)

| ID | Požadavek |
|---|---|
| IMP-16 | Zachovat současný vhodný základ tabulky: disk, číslo, název, interpret, délka, DR, detail, smysluplný výběr; zpřehlednit a přizpůsobit rozměrům. |
| IMP-17 | Stejný princip tabulkového editoru také ve Studiu. |
| IMP-18 | Detail skladby jako samostatný přehledný modal, správný kontext skladby, uložit/zrušit, návrat bez ztráty návrhu a pozice. |
| IMP-19 | Zjednodušit hromadné změny; jasně oddělit výběr k importu od označení pro hromadnou editaci a zajistit select all tam, kde má význam. |

### Obaly a soubory (dosavadní 5/8)

| ID | Požadavek |
|---|---|
| IMP-20 | Pevná pravidelná responzivní mřížka karet a jednotné rozměry náhledů (bez deformace obsahu). |
| IMP-21 | Checkbox/radio, název souboru, umístění a volitelný výsledný název přímo u dané položky. |
| IMP-22 | Zřetelně rozlišit checkbox „Importovat tento soubor“ od jediné volby „Hlavní obal“; odlišit automatický, explicitní a embedded režim. |
| IMP-23 | Přehledné i s desítkami obrázků a doprovodných příloh; zachovat funkční volby zabudovaných a lokálních obalů, bezpečných cest a explicitně vyžádaného vzdáleného obalu. |

### Dynamický rozsah (dosavadní 6/8)

Vlastník považuje tento krok za vyhovující: informace a možnost přeměření. Není zapotřebí zásadní koncepční změna algoritmu. Zachovat funkční měření a pravidla zápisu naměřeného DR, existujících tagů a DB schválená v alpha.18; pravidla případně vysvětlit stručně (nepřepisovat platné hodnoty potichu). Kosmetické sjednocení ano. Regresní test sdíleného mechanismu zůstává součástí ověření.

### Import (dosavadní 7/8) a originály (8/8)

| ID | Požadavek |
|---|---|
| IMP-24 | Režim importu nabídnout pouze v relevantních případech. Pro běžný import přehledné „Nové album“; doplnění Artwork pouze pokud dává smysl a je zřejmý cíl. Zachovat podporovanou funkci, nejasnou volbu neskrýt bez analýzy. |
| IMP-25 | Odstranit dodatečné nativní potvrzení prohlížeče při kliknutí Importovat. Sám explicitní příkaz nad zobrazeným platným finálním plánem je potvrzením. Neodstraňovat serverové validace, blokery, no-clobber, potvrzení destruktivních operací ani důležité bezpečnostní hranice. |
| IMP-26 | Zobrazovat celkový skutečný stav a fázi importu (probíhá / čeká / dokončeno / chyba); při neznámém procentu navést indeterminate indikátor, ne vymyšlené procento. |
| IMP-27 | Rozlišit průběžná hlášení od konečného výsledku, čekání na reakci od práce Workeru; zamezit dvojímu spuštění a po návratu/F5 obnovit stav existující úlohy. Zobrazené fáze mají vycházet z backendu, nikoli z časovače v GUI. |
| IMP-28 | Po úspěšném publikování a indexaci nabídnout jednoznačný přechod k rozhodnutí o původních souborech. Žádné automatické fyzické mazání bez původních bezpečnostních podmínek/explicitního rozhodnutí. |

Praktický import ukázal časovou stopu Pracovní kopie → Čeká na indexaci → Publikace, ale uživatel nevěděl, zda ještě pracuje nebo skončil. Cíl: přehledný průběh řízený stavem skutečné úlohy, jasná akce po dokončení. Nativní potvrzení importu je nadbytečné, nikoli však ochrana při odstranění originálů. Zachovat oddělené chybové/nedokončené úlohy a záznamy originálů čekající na rozhodnutí, ne obnovovat zbytečnou historii dokončených úloh.

## 6. E04 – zjištění Dotu a cílená korekce dat

Dot provedl čtení v reálném Thor/Chrome. Core 0.9.0-alpha.18, SQLite v8, protocol 1, Worker dostupný. 22 584 skladeb, 1 631 alb, 647 interpretů, 0 nedostupných skladeb a 0 posledních chyb indexace. 22 235 s DR (98,5 %). 20 původních ID: 10 opraveno, 6 částečně, 4 neověřeno; mimo ně nová/zbývající pozorování. AT-01–14: 13 částečně, AT-05 neověřeno; žádná nová prokázaná P0/P1 GUI chyba. Praktický test vlastníka přidal důkaz provedení běžného importu, nikoli všech příslušných bezpečnostních scénářů.

| ID z reportu | Pozorování a požadavek |
|---|---|
| N-01 / DATA-001 | Dvojice A (23 a 26 skladeb) a B (CD1 12, CD2 10) se mohou chovat jako samostatná jednodisková alba. Neprokázaná příčina: ověřit skutečné fyzické kořeny, tagy, ID a resolver na syntetických datech/v autorizované read-only diagnostice dodané vlastníkem. Nehádat podle stejného názvu. Zachovat jiná fyzická vydání jako samostatná alba. Regresní známý správný případ C 25 skladeb/2 disky. |
| N-02 | Studio: absurdně velké tlačítko Změřit DR (mobil SVG 132×132 px, tlačítko 335×146; viditelné i na desktopu). Opravit rozměry ikony a tlačítka, mobilní tabulku se zalamováním názvu uprostřed slova. |
| N-03 | Originály: seznam Rozhodnout, detail Ponechány a současně volby. Jasně oddělit fyzicky zatím ponechané originály čekající na rozhodnutí od potvrzeného ponechání a zavřené úlohy. Nezaměňovat pozorování za prokázanou chybu úklidu. |
| N-04 | Při načítání krátce zobrazen počet originálů 0 místo následných 3. Použít neutrální načítání nebo dříve potvrzený údaj; nula je skutečný výsledek až po načtení. |
| R-01 | Player 360/390 má lokální přetečení .playback a .timeline o 4 px, viditelný vodorovný posuvník bez přetečení celého dokumentu. Opravit příčinu layoutu a testovat tyto kontejnery, ne pouze .transport či document. |
| R-02 | Běžné přepínání Playeru má již neutrální Načítám přehrávač…; při umělé pomalé/stale/offline odpovědi a Workeru stav ověřit izolovaně, ne zavádět skutečný výpadek domácích zařízení. |
| TEXT-001 | Lokalizace: „1 alb“, chybějící oddělovače tisíců, 44100 Hz místo 44,1 kHz, neznámé DR a nejasné úspěšně —. Sjednotit formátování, české skloňování a technické jednotky bez změny zdrojové hodnoty. |

Počty před a po migraci ani podobnost názvů nenahrazují kontrolu zachování všech identit. Žádné plošné sloučení alb, přepis skutečné knihovny ani vynucená migrace bez prokázané potřeby.

Další mezery z původních 20 ID a AT přebrat přesně z reportu a předání (zejména preview 504/retry, identity originálů, operace front/playlistů, externí data, DR, restart, rollback). Pokud v bezpečném scope nejdou ověřit, zaznamenat důvod a konkrétní praktický krok pro vlastníka.

## 7. E05 – výkon a stabilita

Odezva Dotu na skutečném NAS, mediány prvního/zahřátého zobrazení v sekundách (klientské GUI, ne čisté API):
- Skladby 1,464 / 0,832; dřívější první 5,581.
- Alba 2,513 / 1,467; Interpreti 1,122 / 1,394.
- Globální hledání 2,765 / 0,578; detail 0,951 / 1,126.
- Kontrola knihovny 1,396 / 1,569; duplicity 2,905 / 0,682.
- DSF filtr 0,534 / 0,170.

Neprovádět neodůvodněný plošný refaktor výkonu. Priorita: zachovat rychlost po sjednocení komponent, zabránit redundantnímu načítání, stale odpovědím, zbytečným dotazům a ztrátě pozice. Pokud měření ukáže problém, cíleně zlepšit první Alba/hledání, žádné fiktivní zrychlení či změna prahu. Testovat syntetický katalog rozsahem přibližně 22–23 tisíc skladeb, rozlišit API/TTFB a render; prověřit souběh simulovaného přehrávání, importu, indexace, knihovny, playlistu a DR; respektovat stávající resource limity.

## 8. E06 – regresní a akceptační kritéria

- Společné hlavičky v seznamu/dlaždicích: filtry na jednom řádku při běžné desktopové šířce, bez překrývání; malá okna mají čitelné responzivní ovládání. Filtry a řazení se zachovávají.
- Tabulky: sloupce podle E01, žádná skrytá ztráta funkce, 22k syntetických položek, výběr/hromadné akce a kontexty knihovny/playlistů fungují.
- Strom: interpret s více alby, jedno- a vícediskové album, opakovaná čísla disků/skladeb, rozbalení/sbalení, otevření skladby z jiného místa, F5/přechody.
- Společný editor: místní vs. externí hodnoty, prázdné/stejné/odlišné hodnoty, pouze chybějící, ruční editace, hromadná volba, odmítnutí přepsání, špatná shoda, bonusy 14 vs 11, více disků, ruční mapování, bezpečný zápis pouze vybraných polí a stabilní ID. Mock externích služeb; žádné zbytečné reálné dotazy.
- Import: video není potřeba, ale skutečný browser test průchodu všemi kroky, zpět, zavřít/obnovit návrh, výběr všech/některých skladeb, analogicky přílohy, více obalů, standardní a relevantní nestandardní režim, DR, preview, zobrazení průběhu jak úspěšného, tak chybového, dvojklik, restart/F5, rozhodnutí o originálech.
- Bezpečnostní regrese AT-01/05/06/08 zejména přesná identita, receipt, no-clobber, kolize, opakování, timeout 504, opožděná odpověď, restart, rollback, symlink/hardlink/path traversal, re-check, zachování dat/ID/rating/history/playlistů/DR. Výlučně syntetické izolované soubory/databáze; využít dosavadní testy a doplnit chybějící.
- U audio testů použít syntetické tóny/test fixtures, ověřit nezměněný audio payload u příslušných importních scénářů. Neměnit audiochain, MPD, ALSA, WASAPI, DSD ani protocol v1. Žádná skutečná reprodukce na domácích přehrávačích.
- Browser screenshoty a funkční průchod min. 360/390, 768, 1024, 1440, 1920 px, zahrnout viewporty z Dot reportu. Ověřit interní scroll Playeru a Studio, mobilní modaly, akce a focus. Skutečné klikání, ne pouze DOM snapshot.
- Rozlišit automatický test, izolovaný browser test, neprovedený hardware test a praktickou akceptaci vlastníkem. Nestačí tvrdit PASS na základě nevykonaného testu.
- Migrace: neprovádět další změnu schématu bez skutečné potřeby; pokud nutná, zdůvodnit a dodat zálohu/upgrade/rollback, zachování údajů a regresní test ze stávající v8 a případné podporované starší verze.


**English.** Approved scope on dev only. Keep SQLite v8, protocol v1, playback and isolation. Share the comparison and track editors, stage catalog changes transactionally, use a seven-step resumable wizard and explicit source decisions. All destructive and fault tests use synthetic fixtures. See the handoff for ownership and gates.
