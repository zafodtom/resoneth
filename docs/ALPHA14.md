# Resoneth 0.9.0-alpha.14 — Import Workflow & Performance Refinement

Schválená koncepce. Vývoj na dev, bez vydání a nasazení. Nahrazuje konfliktní požadavky alpha.13; její bezpečnostní a nedokončené brány zůstávají evidované. Níže je autoritativní rozsah R01–R08, nikoli výčet dokončených funkcí.

## 1. Výchozí stav

Resoneth 0.9.0-alpha.13 je prakticky nasazen na NAS (Synology DS923+).

Podle praktické akceptace uživatele (neprováděno znovu v této etapě):
- Oddělení Core a Import Workeru.
- Core má hudební knihovnu pouze ke čtení.
- Worker má potřebná oprávnění k zápisu.
- Import běžného alba, 10 FLAC skladeb a dva obrázky.
- Zachování zakódovaných zvukových rámců u všech 10 skladeb.
- Automatická indexace a funkční přehrávání.
- Opakovaná detekce nevytváří nový aktivní návrh již importovaného alba.
- DR v2 odpovídá referenčním hodnotám u 32 skladeb a tří alb.

Zjištěné nedostatky:
- Vlastní import přibližně 300 MB trval 8–9 minut.
- Nedostatečné automatické doplňování metadat.
- Nepřehledný průběh importu.
- Nedostatečné rozlišení externích vydání.
- Nedostatečná práce s externími metadaty skladeb.
- Naměřené DR není plnohodnotně využíváno.
- Import je nevhodně umístěn ve Studiu.
- DSM nepodporuje použitý Docker CPU quota limit.

Poslední známý commit DR v2: `01114f0c96c5399dae7847706c17dc773a479e1e`. Před zahájením práce ověř skutečný aktuální stav větve dev.

## 2. Schválené požadavky

### R01 – Importní GUI

- Přesunout import ze Studia do Nástrojů, včetně odstranění původních odkazů.
- Import umístit na první pozici mezi nástroji.
- Hlavní obrazovka: seznam aktivních alb a pracovní prostor vybraného alba.
- Záložky Přehled, Metadata, Skladby, Vydání, Obaly.
- Žádný povinný průvodce krok za krokem.
- Správně připravené album lze importovat přímo z Přehledu.
- Automaticky ukládat rozpracované návrhy.
- Zachovat kontext při přepínání alb.
- Společná metadata alba oddělit od individuálních metadat skladeb.
- Kompaktní tabulka skladeb, individuální detail a hromadné úpravy.
- Detail skladby umožní přístup k metadatům, externím informacím, textům a technickým údajům.
- Zobrazovat Peak a RMS na dvě desetinná místa.
- Samostatná historie importů.
- České názvy stavů, skutečný průběh operací.
- Zachovat současné barevné režimy a vizuální identitu Resonethu.
- Responzivní rozložení.
- Zachovat všechny stávající funkce a rozpracované importy.

Schválené obrazovky S01–S08: rozcestník Nástrojů, hlavní importní obrazovka, metadata alba, skladby, externí vydání, obaly, náhled/průběh/dokončení, historie.

### R02 a R05 – Metadata a automatizace

- R02 je sloučeno s R05.
- Automaticky doplnit jednoznačně odvoditelného interpreta alba, název alba, čísla skladeb a disků, počty skladeb a disků, rok a žánr.
- Využívat existující tagy, názvy souborů a adresářovou strukturu.
- Nejednoznačné hodnoty nepředpokládat naslepo.
- Podporovat vícedisková alba, kompilace, soundtracky a hostující interprety.
- Společná metadata promítat do návrhů jednotlivých skladeb.
- Zachovat individuální úpravy.
- Normalizovat žánry pomocí existujícího systému aliasů.
- Nabízet existující interprety.
- Zachovat neznámé a uživatelské tagy.
- Chránit ručně upravené hodnoty před opakovanou analýzou a externími zdroji.
- Průběžně zobrazovat všechny blokátory a neblokující upozornění.
- Skutečný zápis do FLAC provést až při potvrzeném importu.

### R03 – Výkon a zjednodušení

Toto je hlavní technická priorita.

Neoptimalizuj zbytečné operace. Nejprve je identifikuj a odstraň.

- Auditovat skutečný průběh analýzy a importu.
- Běžné načítání metadat, kopírování, přejmenování a zápis tagů nesmí vyžadovat dekódování zvuku.
- Používat standardní souborové operace a Mutagen.
- Neprovádět opětovnou kompresi FLAC.
- Neopakovat DR, audio fingerprint ani jiné již provedené analýzy nezměněných souborů.
- Výpočetně náročné operace provádět pouze při skutečné potřebě konkrétní funkce.
- Kontrolu změny zdrojového souboru a bezpečnostní podmínky zachovat.
- Zachovat ochranu proti přepsání existujícího alba a zveřejnění neúplného importu.
- Hloubkovou kontrolu dekódovatelnosti a integrity ponechat jako samostatnou volitelnou funkci.
- Případná kontrola zakódovaných FLAC rámců nesmí vyžadovat dekódování PCM.
- Doplnit měření času jednotlivých operací.
- Prověřit paměťovou náročnost a efektivitu DR výpočtu.
- Nezavádět paralelizaci ani pokročilé řízení prostředků bez prokázané potřeby.

Cíl: vlastní import běžného alba po dokončení případné analýzy má trvat jednotky až nižší desítky sekund, nikoliv minuty. Jde o výkonnostní cíl, který musí být prakticky změřen na NAS.

### R04 – Dynamický rozsah

- Zachovat algoritmus resoneth-dr-v2 a jeho referenční testy.
- Zachovat existující DR tagy.
- Chybějící DR vypočítat jednorázově.
- Ukládat výsledky a využívat je bez opakovaného měření.
- Chybějící hodnoty zobrazovat z interní databáze v knihovně a přehrávači.
- Do výsledných importovaných FLAC doplňovat chybějící tagy `DYNAMIC RANGE` a `ALBUM DYNAMIC RANGE`.
- Ověřit správné sestavení album DR, nepoužívat nepodložený výpočet z neúplných dat.
- Existující hodnoty automaticky nepřepisovat při rozdílu oproti měření.
- Selhání měření DR samo o sobě neblokuje import.
- Existující knihovnu nepřepisovat.
- U DSD ukládat naměřené DR do databáze, nezavádět nový zápis DSD metadat.
- Umožnit dávkové měření skladeb bez DR.
- Prověřit efektivní blokové zpracování PCM, například NumPy, bez změny výsledků.
- Původ hodnoty zobrazovat v detailu a diagnostice.

### R06 – Externí vydání, skladby a obaly

- Sdílet mechanismy se Studiem, nevytvářet paralelní infrastrukturu.
- Respektovat společné nastavení poskytovatelů.
- Vyhledávat na vyžádání, import musí fungovat offline.
- Zobrazovat obal, rok, formát, zemi, vydavatelství, katalogové číslo, počet skladeb a odkaz na externí vydání, pokud jsou dostupné.
- Oddělit potvrzení identity vydání od převzetí metadat a obalu.
- Umožnit porovnání a individuální či hromadný výběr externích hodnot.
- Výchozí převzetí pouze chybějících údajů.
- Trvale ukládat potvrzená externí ID a původ hodnot.
- Neopakovat zbytečně již provedené požadavky na API.

Externí metadata skladeb:
- Název, interpret, hostující interpreti, číslo skladby a disku.
- Skladatel, autor textu, producent, další účinkující.
- Délka, ISRC a externí identifikátory.
- Texty skladeb a doplňkové informace pomocí existujících mechanismů.
- Dostupnost údajů závisí na konkrétním poskytovateli.
- Automatické párování lokálních a externích skladeb podle pořadí, disku, délky, názvu a interpreta.
- Párování bez dekódování zvuku.
- Ruční oprava nejednoznačného přiřazení.
- Hromadné i individuální převzetí názvů a ostatních údajů.
- Rozlišovat zapisované FLAC tagy a rozšířené informace interní databáze.

Obaly:
- Lokální, embedded a externí obrazové materiály.
- Náhled, výběr hlavního obalu, klasifikace, přejmenování a vyřazení obrázků.
- Hlavní obal `cover.jpg`, ostatní obrázky `Artwork/`.
- Zachovat embedded obrázky.
- Lokální obrázky zbytečně nepřekomprimovávat.
- Externí obrázek stáhnout až po výběru uživatele.
- Nikdy automaticky nenahradit existující kvalitní obal.

Cílový scénář: import alba s FLAC soubory pojmenovanými pouze 01.flac až 10.flac, bez použitelných metadat, s kompletní přípravou uvnitř Resonethu.

### R07 – Dokončení importu a duplicity

- Jeden souhrnný náhled všech plánovaných změn.
- Rozbalitelný seznam výsledných názvů souborů.
- Rychlá automatická kontrola duplicit podle dostupných metadat.
- Rozlišovat stejné album a odlišné vydání.
- Podrobnější porovnání zvuku pouze na vyžádání nebo z existujících výsledků.
- Porovnávat vydání, DR, formát, rozlišení a počet skladeb.
- Nepovažovat vyšší rozlišení nebo DR automaticky za důvod k nahrazení.
- Blokovat přepsání existujícího cílového adresáře.
- Skutečný průběh importu po operacích a souborech.
- Import pokračuje na pozadí při přechodu do jiných částí GUI.
- Po úspěchu zobrazit výsledek, cílové umístění, počty souborů, dobu a dostupný výsledek kontroly.
- Odkaz na album v knihovně.
- Nabídnout ponechání originálů, odstranění nebo pozdější rozhodnutí.
- Odstranění pouze po samostatném výslovném potvrzení a úspěšné indexaci.
- Odstranit pouze bezpečně identifikované, nezměněné a úspěšně importované zdrojové soubory.
- Zachovat neimportované soubory.
- Dokončené, zrušené a neúspěšné importy oddělit od aktivních návrhů.
- Bezpečná obnova po přerušení.
- Zachovat originály při chybě.
- Nezavádět redundantní mezilehlé zálohy běžného importu.
- Náhrada existujícího vydání zůstává deaktivována.

### R08 – Nasazení a provoz

Zachovat současnou architekturu Core + Import Worker.

Konfigurace NAS (konkrétní lokální cesty a identifikátory zůstávají v soukromé konfiguraci):
- Synology DS923+; zachovat oddělené projektové a datové adresáře.
- Oddělené persistentní adresáře import-requests a import-results.
- Core: hudba RO, data RW, requests RW, results RO.
- Worker: hudba RW, requests RO, results RW.
- UID/GID musí zůstat konfigurovatelné.
- Nepoužívat nekompatibilní CPU quota v základním Compose.
- Dokumentovat DSM ACL a správný postup nasazení.
- Zachovat HTTPS a stávající produkční konfiguraci.
- Zachovat databázi, fronty a importní návrhy při aktualizaci.
- Diagnostika dostupnosti Core, Workeru, adresářů a oprávnění v GUI.
- Diagnostické zápisy pouze do bezpečných dočasných souborů.
- Plynulé přehrávání během importu.
- Nepřidávat pokročilé výkonnostní profily bez praktického důvodu.

## 3. Implementační etapy

E00 – Načtení metodiky Trimenor, konsolidace specifikace, aktualizace projektové dokumentace.

E01 – Audit a zjednodušení importního mechanismu.

E02 – DR, optimalizace měření, zápis chybějících tagů a využití databázových hodnot.

E03 – Automatizace a editace metadat.

E04 – Externí vydání, metadata skladeb, párování a obaly.

E05 – Kompletní importní GUI.

E06 – Dokončení importu, duplicity, historie a originály.

E07 – DSM kompatibilita a provozní diagnostika.

E08 – Regresní testy a kompletní CI.

E09 – Praktická akceptace na NAS, až po samostatném schválení nasazení.

## 4. Akceptační scénáře

A01 – Aktualizace alpha.13.
A02 – Zachování databáze a front.
A03 – Import správně otagovaného alba.
A04 – Import alba bez metadat.
A05 – Import vícediskového alba.
A06 – Převzetí externích metadat skladeb.
A07 – Výpočet a zápis chybějících DR tagů.
A08 – Import během přehrávání.
A09 – Duplicity a různá vydání.
A10 – Restart během importu a bezpečná obnova.
A11 – Restart celého projektu a persistence.
A12 – Bezpečné odstranění originálů.
A13 – Ověření integrity výsledných zvukových dat.
A14 – Praktické měření výkonu.

Zachovat všechny dosavadní regresní testy a doplnit nové podle implementovaných požadavků.

## 5. Omezení

Mimo rozsah alpha.14:
- Náhrada existujících vydání.
- Zápis do souborů stávající knihovny.
- AI generování informací a překlady textů.
- Nepodložená paralelizace a komplikované řízení prostředků.
- Přepracování nesouvisejících částí aplikace.

Bez nasazení na NAS nebo Raspberry Pi, bez merge do main, bez tagu a vydání release, dokud uživatel tyto kroky samostatně neschválí.

## 6. Způsob práce

Nejprve ověř aktuální větev dev a skutečný stav dokumentace. Pokud ALPHA14.md dosud neexistuje, dokonči E00 na základě tohoto schváleného zadání.

Následně začni skutečnou implementaci. Pracuj po co největších bezpečných funkčních celcích. Prováděj skutečné změny zdrojových souborů, testů a dokumentace přes GitHub.

CI vyhodnocuj na konci větších celků, nikoliv po každé drobné změně.

Na konci každé pracovní série uveď skutečně provedené změny, commity, výsledky testů, blokátory a zbývající požadavky.

Nevydávej plánovanou práci za dokončenou. Nezastavuj se u pouhé analýzy, pokud je možné pokračovat skutečnou implementací.

## E00 — baseline and implementation audit

- Baseline dev 2665478dc64ffff34740e42d32b10760a36c6966, one commit ahead of the supplied DR v2 SHA. No ALPHA14.md existed at that head. Trimenor methodology and repository instructions checked.
- The worker formerly decoded each FLAC twice during staging (before and after Mutagen write), including both DR calculation and the decoder integrity test. Core and Worker additionally hash files and verify the whole staged/published tree. The first implementation keeps the safety hashes and removes the two unnecessary staging decodes; initial analysis is still mandatory. Source byte identity is checked before staging, during copy and before publication. Encoded frame fingerprint and STREAMINFO must match the verified analysis after a tag change. No re-encoding.
- Reanalyzing an unchanged draft reuses its verified current-method result only after comparing the actual source SHA256. Prior-method results or changed files are analyzed again. Stage receipts include elapsed copy/check, tags, frame check and total staging time; these are not NAS benchmarks.
- Remove CPU quota from import and disposable lab Compose; direction of mounts and separate identities unchanged.
- E01 partial: eliminate repeated staging decode and repeated unchanged-draft analysis. The initial analysis, catalog DR caching, optional deep integrity check and further redundant file I/O remain to audit. E07 partial (Compose compatibility). E02–E06, remaining E07, full E08 and E09 remain open. No version promotion in this first checkpoint.

English: Approved alpha.14 scope above. First implementation targets unnecessary decoding, unchanged-draft cache and DSM CPU quota compatibility. Preserve all publication and recovery boundaries. Existing library is never edited. No new release or physical acceptance claimed.

Local targeted tests: import 25 (23 pass, 2 skipped); DR 6 (5 pass, 1 skipped). Skips due to missing local Mutagen; CI with installed dependencies remains required.

## E01–E03 / druhý implementační checkpoint

- Předchozí SHA 3ac5333: Checks 52108037895 a Windows Player 52108037919 PASS.
- E01: běžná příprava otagovaného FLAC používá jediný průchod zakódovanými daty, SHA256 souboru i rámců, validaci STREAMINFO a metadata bounds. Neprokazuje plnou dekódovatelnost; náhled tuto skutečnost výslovně upozorňuje. Při chybějícím DR proběhne měření FFmpeg; volitelná hloubková kontrola může navíc využít flac --test. Zjištěné poškození blokuje import, nemožnost měření bez zjištěného poškození může použít pouze označenou kontrolu rámců. Při importu se zachovávají kontrolní podmínky, staging, journal, no-clobber a RO Core.
- E02: doplnění pouze chybějících standardních track DR tagů z v2 měření; album DR jen z úplné měřené skupiny se souvislým číslováním a odpovídajícími deklarovanými počty. Worker nezávisle odmítá změnu existujícího DR tagu. Knihovna, přehrávač a detail preferují skutečné tagy před aktuálním měřením podle audio identity. Změny stávající knihovny pouze v DB, nikdy v hudebních souborech. Opakované měření vydání používá cache po ověření aktuálního otisku; akce pro chybějící DR ve vybraném vydání. Globální dávka všech vydání zůstává otevřená.
- Worker/lab používají NumPy pro blokové zpracování PCM, fallback původní smyčka. Core a běžný přehrávač bez nové závislosti. Lokální syntetický test 6 s stereo 96 kHz: samotný Meter scalar 0,3929 s, vector 0,0367 s, obě DR 2, rozdíl v nezaokrouhleném výsledku přibližně 1,3e-12 dB. Nejde o měření NAS ani kompletního dekódování; zachovat reference a toleranci numeriky.
- E03: konzervativní doplnění návrhu z jednotných tagů, explicitní složky Artist - Album (rok), CD/Disc, číslovaných souborů a schválených aliasů žánru. Číselný název bez skutečného názvu skladby zůstane nevyplněný; žádná identita z holého názvu složky. Původní tagy v návrhu zachovány, odvozené pole má provenance. Rozhraní má oddělené běžné připravení a hloubkovou kontrolu, Peak/RMS na dvě desetinná místa.
- E01–E03 nyní částečně implementovány; zbývá praktické měření, další odstranění redundantní I/O, globální DR dávka, výběr existujících interpretů a úplný workflow společných metadat. E04–E06 a zbývající E07–E09 otevřené. Verze stále alpha.13 baseline do dalšího checkpointu; žádné nasazení ani release.

English: fast tagged-FLAC preparation proves encoded identity, not decodability. Optional deep analysis, current-method DR writeback only to new copies with complete album evidence, vectorized PCM with scalar fallback, read-only catalogue DR projection and conservative draft metadata inference. No real NAS benchmark yet.

Local targeted runs: import/metadata 32 (30 pass, 2 skipped), DR 7 (6 pass, 1 skipped), Studio 63 pass, Overview 3 pass. Final full CI pending.

### Série 3 – E04, porovnání vydání a skladeb

- Společný provider manager a stávající operace compare; detail je pouze dočasný náhled navázaný na návrh, revizi, zdroj a kandidáta. Opakované otevření téhož detailu v platném náhledu nevolá API.
- MusicBrainz, Discogs a iTunes: dostupné detaily vydání (rok, formát, země, vydavatelství, katalogové číslo, počet skladeb a odkaz) a seznam skutečných pozic, názvů, interpretů a délek. TheAudioDB zatím pouze potvrzení ID.
- Návrh jednoznačného párování z metadat bez dekódování, s ruční volbou a odmítnutím duplicitního mapování. Výběr názvu, interpreta, čísla disku/skladby jednotlivě nebo hromadný výběr názvů a interpretů. Výchozí režim doplňuje prázdné a nahradí pouze odvozené návrhy; ručně změněná i vymazaná pole chrání i při výslovném přepisování.
- Potvrzení ID vydání je nezávislé na převzetí hodnot. MusicBrainz recording ID lze samostatně potvrdit pro spárovanou skladbu; při publikaci zůstává v external_links. Vybraná metadata v návrhu, původ jednotlivých polí v potvrzeném plánu a katalogových settings; neupravené vstupy zůstávají nedotčeny.
- E04 zůstává otevřená: rozšířené role/ISRC, texty a další interní informace, volba a náhled lokálního/embedded/externího obalu, úplná akceptace poskytovatelů a reálný import.
- Ověření: čtyři offline testy párování/adaptérů, pět stávajících testů edition evidence, tři testy výběru importu a lokální TypeScript kontrola komponenty Import. Úplná CI po commitu.

## 7. Čtvrtá série – alpha.14 development candidate (E01–E08)

Výchozí SHA 71f80806: Checks 52126190590 a Windows Player 52126190613 PASS. Následující změny jsou kandidát na dev, nikoli nasazení nebo vydání.

| Etapa | Implementace / omezení |
|---|---|
| E01 | Staging již před kopírováním nečte celý vstup podruhé jen kvůli hash: kontrola metadata souboru, skutečná kopie se ověřuje proti manifestu, poté zůstávají publikace/no-clobber a kontrola dat. NAS benchmark otevřený. |
| E02 | Globální keyset dávka pouze pro chybějící DR u indexovaných FLAC/DSF, uložený kurzor a pause/resume/cancel. Živý katalog může změnit počet; zdrojová identita je ověřena před přijetím výsledku. Žádné tagy v existující knihovně. Pro potvrzení importu lze běžící DR dávku pozastavit; nezávodí s publikací. |
| E03 | Společná metadata, nabídka existujících interpretů, individuální detail a hromadné změny, ochrana individuálních ručních hodnot, autosave s revizí. |
| E04 | Rozšířené role MusicBrainz a Discogs, ISRC, náhled lokálního textu / LRCLIB na výslovnou žádost (externí text zůstává pouze v náhledu), potvrzená ID, náhledy obrázků a volba cover.jpg. Lokální JPG/JPEG mají zachované bajty, zvolený embedded JPEG je zkopírován beze změny nebo převeden jen v případě potřeby. Ostatní obrázky/PDF do Artwork, možnost přejmenování a vyřazení. CAA front-500 výhradně z potvrzeného MBID, s atribucí, hashově svázané s plánem; bez sítě Workeru. Nepřidáváme stahování Discogs ani iTunes artwork. Dostupnost externích vztahů a kvalita skutečných obrázků vyžaduje praktickou akceptaci. |
| E05 | Import první kartou a položkou v Nástrojích, nikoli ve Studiu. Pět pracovních záložek, tabulka skladeb, kontext návrhu a záložky, průběžný náhled blokátorů, úlohy a historie. Automatické uložení s krátkým debounce; bezprostřední opuštění stránky může zanechat poslední změnu jen v paměti aplikace, proto je viditelný stav uložení i ruční akce. |
| E06 | Průběh po skutečně zpracovaném souboru, historie a cílové vydání. Explicitní cleanup jen po Core commit receipt a platném journalu publikace, ověřený cílový strom, jednotlivé původní soubory ověřené velikostí, časem, SHA256, inode a bez symlinků/hardlinků. Neimportované a změněné soubory zůstávají, nemažou se adresáře; stav absent/retained/removed. Nejde o ochranu před nepřátelským procesem měnícím sdílený strom mezi kontrolou a unlink; při úklidu neprovádět souběžné zásahy jiným nástrojem. Náhrada existujícího vydání stále blokována. |
| E07 | Oddělené mounty a nastavitelná UID/GID zachovány; žádná CPU quota. Diagnostika Core/Worker dostupnosti a os.access oprávnění v GUI, heartbeat prokazuje zápis do results. Neprokazuje konkrétní DSM ACL / rename / skutečný výkon. |
| E08 | Python cílená regresní sada 117 testů: 114 PASS, 3 skip kvůli chybějícímu Mutagenu v lokálním prostředí. Následně 2 nové testy embedded cover a draft lyrics PASS; také samostatná kontrola cover/cleanup. Kompletní TypeScript a Vite build PASS. Nový izolovaný test GUI přidán do Checks; lokální Chromium wrapper nemá skutečný binární soubor, proto nebyl lokálně spuštěn. Úplná CI kandidáta musí být vyhodnocena až po commitu. |
| E09 | Otevřeno, vyžaduje samostatné schválení nasazení a praktické testy A01–A14 na izolované konfiguraci NAS. |

### DSM před akceptací

- Zálohujte samostatný datový adresář Core a ověřte obnovu do nového adresáře. Schéma zůstává 7, protokol 1. Neměňte produkční mounty, HTTPS/proxy, přehrávače ani sdílené fronty.
- V DSM vytvořte oddělené persistentní request/result adresáře; nastavte přesný neprivilegovaný UID/GID Workeru, společnou skupinu a ACL: Core hudba RO, data RW, requests RW, results RO; Worker hudba RW, requests RO, results RW. Žádný Docker socket, přístup k DB, provider tokenům nebo síti Workeru.
- Nejprve ověřte izolovaný Compose z [deployment/lab/README.md](../deployment/lab/README.md). Diagnostika je indikace dostupnosti, nikoli důkaz práv či souborové atomicity; na testovacích souborech prověřte no-clobber rename a ACL bez změny produkčních dat.
- Po schválení nasazení proveďte A01–A14 včetně restartu, nezměněných front, importu při přehrávání, porovnání DR a měření času; odstranění originálů testovat pouze na dočasných syntetických datech. Bez samostatného schválení nezasahovat do produkce.

English: alpha.14 dev candidate implements performance simplification, global missing-DR batch, album/track draft workspaces, source-bound credits, lyrics previews, bounded explicit cover selection, history/progress and separately authorized verified cleanup. SQLite v7 / protocol 1 remain unchanged. No real NAS ACL, performance, live provider, browser acceptance or deployment claimed. Full CI and physical acceptance remain gates.

## 8. Před nasazením / Preflight

Potvrzený import má přednost před zápisem výsledků měření. Před výměnou obou kontejnerů dokončete aktivní úlohy, zastavte služby a společně zálohujte aplikaci, konfiguraci, data i oba adresáře IPC. Zachovejte místní nastavení HTTPS, ACL a svazků. Zkontrolujte konfiguraci pomocí docker compose -f compose.yaml -f compose.import.yaml --profile import config --quiet. Ověřte zdraví Core i heartbeat Workeru a nejprve použijte kopii alba. Po přerušení úklidu zkontrolujte originály ručně. Starší žurnály bez identity souborů záměrně ponechají originály na místě.

Finish active jobs, stop both services and back up application, configuration, data and both IPC directories together. Preserve HTTPS, mounts and ACLs. Verify Core and Worker health before testing a copied album. Background measurements defer to confirmed imports. Interrupted cleanup requires manual inspection. Legacy journals without source identities retain originals. For rollback reconcile published files first, then restore matching application, database and IPC snapshots while stopped.
