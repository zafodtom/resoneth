# Resoneth 0.9.0-alpha.16 — Import Workflow Refactoring

**Stav:** historická specifikace a implementační evidence alpha.16; kandidát připraven, jeden import na NAS uživatelem úspěšně proveden, úplná akceptace otevřena. Aktivní další rozsah: [alpha.17](ALPHA17.md).  
**Základ:** dev `5d05171841d1add411fd43f0e010f1f90e76e5e8` (alpha.15).  
**Předchozí rozsah:** [alpha.14](ALPHA14.md) — importní implementace a její bezpečnostní hranice zůstávají výchozím technickým základem.  
**Rozsah:** R01–R09, implementace pouze na `dev`; bez nasazení, merge do `main`, tagu nebo release bez samostatného schválení.

Tento dokument konsoliduje nové koncepční rozhodnutí uživatele. V případě rozporu nahrazuje odpovídající návrhové části alpha.14; existující implementační a bezpečnostní kontrakty alpha.14 se zachovávají, pokud nejsou výslovně změněny níže. Neznamená to, že jsou požadavky již implementovány nebo akceptovány.

## 1. Cíl

Běžný tok: uživatel zkopíruje album do vstupní složky `_nove`; Resoneth jej automaticky detekuje a připraví; uživatel zkontroluje nebo upraví metadata, skladby, externí informace a soubory; potvrdí import; Core zapíše album do katalogu a knihovny; importní proces se po úspěšném dokončení odstraní. Uživatel může následně samostatně rozhodnout o odstranění zdrojů.

Import je součástí Nástrojů, nikoliv Studia. Nesmí se z něj stát paralelní katalog, druhá encyklopedie, archiv úspěšných operací ani univerzální administrační systém.

## 2. Závazné architektonické hranice

- Zachovat Core jako jediného vlastníka a zapisovatele SQLite databáze.
- Zachovat samostatný omezený Import Worker, jeho oddělené IPC adresáře, identity a mounty.
- Core a přehrávače nemají získat zápis do hudební knihovny. Zápis do cílové knihovny provádí pouze Import Worker v rámci potvrzeného importu.
- Zachovat protokol v1 a SQLite schema v7, pokud audit neprokáže nezbytnou kompatibilní aditivní změnu. Žádná destruktivní migrace.
- Zachovat read-only chování běžného přehrávání a indexace.
- Zachovat no-clobber, bezpečné cesty, ochranu proti symlinkům/hardlinkům, manifesty, journal/receipt a ověření identity zdrojů i cílových souborů.
- Nepřepisovat existující vydání ani album. Náhrada zůstává mimo rozsah.
- Žádné překódování ani rekomprese audia.
- Externí služby nejsou podmínkou importu.
- Žádné placené AI požadavky ani AI generování/překlady v této etapě.
- Nepřidávat služby, závislosti, paralelizaci ani obecné abstrakce bez prokázané potřeby.
- Žádné produkční nasazení, změna produkčních ACL/mountů, mazání produkčních dat, merge do main nebo release v rámci této specifikace.

## 3. R01 — Bezpečnost a správa zdrojových souborů

### Požadavky

- R01-01: Import musí bezpečně rozlišit vstupní zdroj, staging a cílovou knihovnu.
- R01-02: Zdroje se během přípravy návrhu nemění.
- R01-03: Po potvrzení importu se kopírují soubory; audio payload se nepřekóduje.
- R01-04: Odstranění zdrojů je samostatná operace, nikdy automatický vedlejší účinek importu.
- R01-05: Uživatel může odstranit úspěšně importované originály i tehdy, když bezpečnostní ověření nahlásí nesoulad.
- R01-06: Nabídnout standardní odstranění ověřených originálů, vynucené odstranění importovaných originálů a výslovně potvrzené odstranění celé vstupní složky.
- R01-07: Vynucení obchází aplikační kontrolu shody, nikoliv bezpečnost hranic cesty, oprávnění OS ani ochranu cílové knihovny.
- R01-08: Odstranění celé složky zahrnuje i neimportované soubory pouze po samostatném jasném potvrzení.
- R01-09: Nikdy nemaže cílové album, jiné vstupní složky, nadřazené adresáře ani soubory mimo přesně identifikovaný zdrojový adresář.
- R01-10: Při částečném selhání eviduje skutečně odstraněné a zbývající soubory; opakování je bezpečné.
- R01-11: Zachovat existující ochranu proti symlinkům/hardlinkům a závodním změnám; při nejisté identitě cesty odmítnout nebezpečné mazání a nabídnout bezpečný postup nápravy.
- R01-12: Po odstranění zdrojů se aktualizuje pouze stav pomocné importní operace, nikoliv metadata ani existence importovaného alba.

### Akceptace

Testovat standardní, vynucené i úplné odstranění na syntetických datech; změněný zdroj, chybějící zdroj, částečný unlink, neimportovaný soubor, symlink, hardlink, neplatnou cestu a pokus o zásah do cílové knihovny. Žádný destruktivní test na produkční knihovně.

## 4. R02 — Pracovní postup a GUI

- R02-01: Import je první položkou v Nástrojích; odstranit staré vstupy do importu ze Studia.
- R02-02: Hlavní obrazovka má seznam aktivních návrhů a pracovní plochu vybraného alba.
- R02-03: Zachovat volný pohyb mezi sekcemi, žádný povinný lineární průvodce.
- R02-04: Návrhy se automaticky ukládají; stav uložení je viditelný.
- R02-05: Přepínání alb a sekcí zachovává kontext.
- R02-06: Resoneth automaticky vyhledává nové složky a připravuje návrhy na pozadí. Interval a detekce dokončeného kopírování musí být konfigurovatelné a ověřené proti NAS; návrhových 60 sekund není nepodmíněný výkonový závazek.
- R02-07: Příprava probíhá podle skutečného stavu souborů, bez opakovaného zpracování nezměněných dat.
- R02-08: Hlavní pracovní sekce: Přehled, Metadata, Skladby, Externí zdroje, Obaly a soubory.
- R02-09: Připravené album lze potvrdit přímo z Přehledu.
- R02-10: Pokročilé a méně časté operace přesunout do kontextových nabídek, nikoliv odstranit.
- R02-11: Běžná editace musí být přístupná bez diagnostických nebo administrativních panelů.
- R02-12: Jednoznačné stavy: čeká na soubory, připravuje se, rozpracováno, připraveno, vyžaduje pozornost, importuje se, dokončeno, selhalo, pozastaveno.
- R02-13: Dokončený proces se z aktivního seznamu odstraní; album je nadále dostupné v knihovně.
- R02-14: Umožnit práci na jiném návrhu během běžícího importu, pokud to stávající worker a bezpečnostní kontrakty dovolují.
- R02-15: Zachovat responzivitu, současné barevné režimy a vizuální identitu Resonethu.

## 5. R03 — Metadata alba a globální rok

- R03-01: Import používá společné katalogové a editační mechanismy Resonethu; žádný paralelní editor.
- R03-02: Společná metadata alba jsou oddělena od individuálních metadat skladeb.
- R03-03: Uživatelské rozhraní v celém Resonethu zadává a zobrazuje pouze rok vydání ve formátu YYYY. Platí pro Import, Studio, Knihovnu, Player, vyhledávání, filtry a další relevantní obrazovky.
- R03-04: Rok původního vydání je samostatný údaj, rovněž pouze YYYY.
- R03-05: Existující přesná data v databázi, tagu nebo externím zdroji se nesmějí destruktivně ztratit jen kvůli zjednodušení GUI. Interní zachování přesné hodnoty a zobrazovaný/editovaný rok musí být konzistentně definovány.
- R03-06: Pro cílovou cestu se používá pouze rok.
- R03-07: Využít existující katalog žánrů, podžánrů a aliasů; neznámou hodnotu automaticky nezakládat bez rozhodnutí uživatele.
- R03-08: Zachovat vydavatelství, katalogové číslo, označení vydání a typ alba.
- R03-09: Rozdílné hodnoty skladeb zobrazit jako rozdílné; sjednocení je výslovná hromadná akce.
- R03-10: Rozlišovat Album Artist od Track Artist, zejména u kompilací a soundtracků.
- R03-11: Ruční hodnoty mají přednost; zobrazit původ a umožnit návrat k původní hodnotě.
- R03-12: Neznámé a nepodporované tagy zachovat.
- R03-13: Během přípravy návrhu neměnit zdrojové soubory; tagy se zapisují až na cílové kopie při potvrzeném importu.

## 6. R04 — Skladby

- R04-01: Kompaktní tabulka s pevným záhlavím, stabilním řazením a dostatečným prostorem pro názvy.
- R04-02: Základní údaje editovat přímo v tabulce: číslo disku, číslo skladby, název a interpret.
- R04-03: Rozšířené údaje otevřít v detailu skladby; nepoužívat univerzální editor všech tagů.
- R04-04: Výběr pro editaci je nezávislý na výběru souboru pro import.
- R04-05: Hromadně upravit vybrané skladby: interpret, žánr/podžánr, číslování a disk; vždy zobrazit rozsah a potvrdit změnu.
- R04-06: Vícedisková alba seskupit podle disků; umožnit přesun mezi disky a přečíslování.
- R04-07: Zachovat individuální interprety, hosty, kredity a další rozdíly.
- R04-08: Rozdělení vybraných skladeb do samostatného návrhu zachovat.
- R04-09: Délka, kodek, vzorkovací frekvence, bitová hloubka a DR jsou technické údaje pouze pro čtení.
- R04-10: Délku zobrazit m:ss, neznámé hodnoty pomlčkou.
- R04-11: Při přejmenování audio souboru aktualizovat navázané LRC/CUE odkazy pouze v rámci explicitně připraveného importu.
- R04-12: Změna názvu, pořadí nebo běžných tagů nesmí spouštět nové audio měření.

## 7. R05 — Externí zdroje a encyklopedie

### Poskytovatelé a vydání

- R05-01: Sdílet existující provider manager, adaptéry, pravidla, limity, cache a ukládání výsledků se Studiem.
- R05-02: Zachovat Discogs, MusicBrainz, iTunes a TheAudioDB podle skutečné podpory jejich adaptérů; neprezentovat nedostupná pole jako garantovaná.
- R05-03: Vyhledávání probíhá na vyžádání, s editovatelným interpretem, albem, rokem a výběrem zdrojů.
- R05-04: Jednotný seznam výsledků s dostupnými rozlišovacími údaji: rok, země, formát, vydavatelství, katalogové číslo, počet skladeb, obal a externí odkaz.
- R05-05: Doporučení výsledku není potvrzením identity. Potvrzení externího ID je samostatná operace.
- R05-06: Převzetí metadat je oddělené od potvrzení identity vydání.
- R05-07: Výchozí převzetí doplňuje chybějící hodnoty; existující nebo ručně upravené hodnoty nepřepisovat bez explicitního výběru.
- R05-08: Zobrazit porovnání lokálních a externích hodnot, rozdíly, možnost zobrazit jen rozdíly a individuální/hromadný výběr.
- R05-09: Trvale ukládat potvrzené identifikátory a původ potvrzených hodnot; dočasný náhled nesmí být zaměněn za potvrzená metadata.
- R05-10: Externí požadavek nesmí být opakován při pouhé změně lokálního textu; využívat platné uložené výsledky.

### Metadata skladeb

- R05-11: Párovat lokální a externí skladby podle disku, pozice, názvu, interpreta a délky; nepoužívat pouze pořadí.
- R05-12: Nejednoznačné párování vyžaduje ruční opravu; zabránit přiřazení jedné externí skladby více lokálním skladbám.
- R05-13: Umožnit individuální i hromadné převzetí názvů, interpretů, čísel a dostupných kreditů.
- R05-14: Podporovat skladatele, autora textu, producenta, další účinkující, ISRC a externí ID pouze tam, kde je zdroj skutečně poskytuje.
- R05-15: Délka z externího zdroje slouží k porovnání, nikoliv k přepsání skutečné délky audio souboru.
- R05-16: Rozdílný počet skladeb mezi lokálním souborem a vydáním nesmí automaticky blokovat import.

### Encyklopedie

- R05-17: V importu umožnit vyhledat a doplnit informace o interpretovi, albu jako díle a jednotlivých skladbách.
- R05-18: Rozlišit entitu interpreta, logické album/dílo, konkrétní vydání a skladbu/recording.
- R05-19: Pro interpreta podporovat životopis, fotografii, zemi původu, historii, členy skupiny a externí odkazy podle dostupnosti a práv.
- R05-20: Pro album podporovat popis, historii vzniku, zajímavosti a grafické materiály.
- R05-21: Pro skladbu podporovat dostupné kredity, texty a doplňující informace; externí texty respektují existující pravidla ukládání a práv.
- R05-22: Před převzetím porovnat existující encyklopedická data s novými návrhy; nabídnout individuální výběr doplnění/aktualizace.
- R05-23: Používat výhradně společnou encyklopedii Resonethu; nevytvářet paralelní importní encyklopedii.
- R05-24: Zamezit duplicitám; nejisté identity neslučovat automaticky.
- R05-25: Zachovat ručně upravené informace a evidovat zdroj/provenienci jednotlivých údajů.
- R05-26: Nové entity se ukládají společně s potvrzeným importem, aby nevznikaly osiřelé záznamy. Aktualizaci již existující entity lze provést samostatně po výslovném potvrzení.
- R05-27: Encyklopedická aktualizace nesmí vyžadovat přepis FLAC, nové DR měření ani opakovanou indexaci audio dat.
- R05-28: Import zůstává plně funkční i bez externích služeb a bez úplné encyklopedie.
- R05-29: AI generování, výzkum a překlady jsou mimo rozsah této etapy.

## 8. R06 — Obaly a doprovodné soubory

- R06-01: Rozlišovat embedded obaly, samostatné lokální obrázky a externí obrázky.
- R06-02: Seskupovat skutečně identické obrázky podle obsahu a zobrazit počet výskytů a původ.
- R06-03: U podobných, ale neidentických obrázků pouze upozornit na možnou duplicitu; neslučovat automaticky.
- R06-04: Zobrazit náhled, rozlišení, formát a velikost.
- R06-05: Nabídnout výchozí hlavní obal podle lokálního cover souboru, označení předního obalu a dostupného embedded obalu; výběr lze změnit.
- R06-06: Externí obal nikdy automaticky nenahradí existující lokální obal.
- R06-07: Výchozí politika embedded obrázků je zachovat původní; volitelně doplnit chybějící přední obal, sjednotit přední obaly nebo odstranit embedded obaly. Každá změna je výslovná.
- R06-08: Audio payload musí zůstat identický; změny se týkají pouze tagů/obrázkových bloků na cílových kopiích.
- R06-09: Zachovat původní bajty lokálních obrázků; nepřekomprimovávat ani nepřevádět bez potřeby a souhlasu.
- R06-10: Podporovat bezpečný hlavní obal v dostupných formátech. Ověřit současný kontrakt, který v alpha.14 omezuje vybraný cover na JPG/JPEG; rozšíření formátů je implementační úkol, ne předpoklad.
- R06-11: Ostatní obrázky a PDF umístit do Artwork; TXT/NFO a vybrané doprovodné materiály do kořene alba.
- R06-12: Výchozí výběr souborů podle typu; systémové soubory skrýt do souhrnné skupiny a standardně neimportovat.
- R06-13: Videoklipy standardně neimportovat; uživatel je může výslovně zahrnout do samostatné složky Video.
- R06-14: Umožnit změnit výběr, bezpečný název a cílové umístění před importem.
- R06-15: Při přejmenování skladeb správně aktualizovat vazby CUE a názvy/přiřazení LRC; pokud nelze bezpečně určit vazbu, upozornit a ponechat původní soubor.
- R06-16: Umožnit přiřadit obrázek k interpretovi nebo albu v existující encyklopedii.
- R06-17: Před potvrzením zobrazit výslednou adresářovou strukturu.

## 9. R07 — Příprava, výkon a potvrzení

- R07-01: Příprava běžného alba načítá metadata, technické parametry a strukturu; neprovádí úplné dekódování pouze kvůli kopírování nebo změně tagů.
- R07-02: Rozlišit běžnou kontrolu, kontrolu před importem a volitelnou hloubkovou kontrolu integrity.
- R07-03: Běžná kontrola nesmí být prezentována jako důkaz plné dekódovatelnosti audia.
- R07-04: Zachovat stávající ověřené DR v2, reference a bezpečnostní kontroly. DR načíst z platných tagů nebo cache; chybějící DR změřit jednou.
- R07-05: Změna metadat, názvu souboru nebo pořadí nesmí vyvolat nové měření DR. Nové měření vyžaduje změněný audio obsah nebo výslovný požadavek.
- R07-06: Opakované použití výsledků je dovoleno jen po ověření identity zdrojového audio obsahu podle stávajícího kontraktu.
- R07-07: Automaticky aktualizovat cílovou cestu, výsledné názvy souborů, tag plán a náhled.
- R07-08: Před importem ověřit cílovou cestu, konflikty, dostupnost NAS, oprávnění a dostupné místo.
- R07-09: Nikdy automaticky nepřepisovat existující album/vydání; nabídnout bezpečné varianty podle současného podporovaného modelu nebo import odmítnout.
- R07-10: Jeden souhrn plánovaných změn a operací před potvrzením.
- R07-11: Po potvrzení zobrazit skutečný průběh po fázích a souborech.
- R07-12: Import pokračuje na pozadí při navigaci v GUI.
- R07-13: Jednotlivé fáze časově měřit: kontrola, kopírování, zápis tagů, artwork/doprovodné soubory, publikace DB a indexace.
- R07-14: Bezpečně obnovit přerušené operace; opakování musí být idempotentní.
- R07-15: Dávkovat databázové zápisy a provést potřebnou indexaci pouze jednou po dokončení.
- R07-16: Zachovat nezávislost Workeru a hranice oprávnění.
- R07-17: DR selhání samo o sobě neblokuje import, pokud nebyla zjištěna integritní chyba; stav a nejistota musí být viditelné.
- R07-18: Výkon vyhodnotit měřením na NAS; cíl je jednotky až nižší desítky sekund pro samotné kopírování/zápis běžného alba po dokončení nutné analýzy. Nejde o garantovaný limit.
- R07-19: Nezavádět další hashování, čtení, dekódování nebo paralelizaci bez doložené bezpečnostní či funkční potřeby.

## 10. R08 — Nedokončené a chybové procesy; bez archivu úspěchů

- R08-01: Uživatelský přehled zobrazuje pouze nedokončené a chybové procesy.
- R08-02: Po úspěšném dokončení importu a potvrzení výsledku v hlavní databázi se importní proces odstraní. Album, vydání, skladby, metadata, obaly a encyklopedická data zůstávají v hlavním katalogu.
- R08-03: Nezavádět dlouhodobý archiv úspěšných importů, importní statistiky ani historii již dokončených operací.
- R08-04: Nedokončené a chybové procesy zachovat po restartu Core/Workeru a umožnit bezpečnou obnovu nebo zrušení.
- R08-05: Konkrétní chyby a částečně dokončené fáze musí být uživateli srozumitelně zobrazeny.
- R08-06: Správa zdrojů po importu je samostatná krátkodobá operace. Pokud uživatel zvolí „rozhodnout později“, zachovat pouze minimální stav nutný k bezpečnému dohledání zdrojové složky a jejích souborů; nejde o historii importu.
- R08-07: Po odstranění zdrojů nebo výslovném rozhodnutí ponechat je, pomocný stav správy zdrojů odstranit.
- R08-08: Umožnit odstranit návrh bez zdrojových souborů, odstranit návrh včetně zdrojů nebo znovu načíst vstupní složku.
- R08-09: Zrušení návrhu nikdy nesmí odstranit již importované album.
- R08-10: Nedokončené procesy nesmí být automaticky navždy ponechány jako aktivní; nabídnout bezpečné pokračování, zrušení nebo odstranění.
- R08-11: Po úspěšném dokončení a uzavření případné správy originálů nezůstává žádný záznam importního procesu.

## 11. R09 — Konsolidace a akceptace

### Implementační celky

1. **Základ, stavy a bezpečnost:** audit současného návrhového modelu, automatická detekce, obnova, mazání a minimální evidence.
2. **Metadata a skladby:** globální rok, společná metadata, editace skladeb, hromadné změny.
3. **Externí zdroje a encyklopedie:** sdílené adaptéry, vydání, párování skladeb a obohacení existujících entit.
4. **Artwork a soubory:** seskupení obalů, výběr hlavního obalu, klasifikace souborů, CUE/LRC.
5. **Příprava a dokončení:** výkon, souhrn, kopírování, zápis tagů, publikace a obnova.
6. **Regrese a akceptace:** kompletní testy, CI, následná samostatně schválená praktická akceptace na izolovaných datech NAS.

### Akceptační scénáře

- AC-01: Standardně otagované album s DR a embedded obaly — rychlá příprava bez zbytečného dekódování.
- AC-02: Album bez metadat — úplná editace v Resonethu.
- AC-03: Album bez DR — jednorázové měření a opětovné použití.
- AC-04: Změna metadat — bez opakovaného měření DR.
- AC-05: Vícediskové album a kompilace — správné disky, pořadí a individuální interpreti.
- AC-06: Externí metadata z více zdrojů — porovnání, selektivní převzetí a provenance.
- AC-07: Aktualizace encyklopedie interpreta a alba — bez duplicit a bez změny FLAC, pokud se tagy nemění.
- AC-08: Embedded, lokální a externí obaly — správný výběr a zachování kvality.
- AC-09: CUE/LRC — odkazy zůstávají funkční po přejmenování.
- AC-10: Existující cílové album — žádné automatické přepsání.
- AC-11: Výpadek Workeru/Core/NAS v jednotlivých fázích — bezpečná obnova.
- AC-12: Import během přehrávání — bez výpadku audio provozu.
- AC-13: Standardní, vynucené a úplné odstranění zdrojů — pouze na syntetických datech.
- AC-14: Částečné odstranění a opakování — přesná evidence zbylých souborů.
- AC-15: Import bez internetu — plně funkční základní cesta.
- AC-16: Úspěšný import — proces odstraněn, album dostupné v knihovně.
- AC-17: Selhání importu — proces zůstává v chybových procesech s konkrétním důvodem.
- AC-18: Restart Core/Workeru — nedokončená operace zachována.
- AC-19: Audio payload — shoda před a po zápisu tagů.
- AC-20: NAS benchmark — oddělené časy kopírování, zápisu tagů, publikace a indexace.

## 12. Auditní baseline a známé rozdíly

Audit proveden read-only na dev `5d05171841d1add411fd43f0e010f1f90e76e5e8`, 2026-12-27.

### Ověřené skutečnosti ze zdrojového kódu a dokumentace

- Alpha.14 již obsahuje rozsáhlý importní mechanismus: `core/ingest.py`, `worker/ingest.py`, sdílené souborové funkce, provider compare, návrhy, přípravu, publikaci a oddělené čištění zdrojů.
- Core obsahuje `FIELDS_EDIT` včetně `date` a `originaldate`; pomocná funkce `year()` již umí z některých přesných dat odvodit rok. To samo o sobě nedokazuje globální rok-only GUI ani jednotné ukládání.
- Detekce vstupních složek obsahuje stabilizační interval 60 sekund. Jeho chování a zatížení je třeba ověřit prakticky na NAS.
- Importní model již rozlišuje stavy návrhů a revize; změna zdroje může invalidovat starý návrh.
- Příprava Workeru již rozlišuje režimy inspect/measure/deep a používá existující DR/cache mechanismy. Je nutné ověřit, zda všechny změny metadat a obalů skutečně nevyvolávají zbytečné opakování analýz.
- Externí vydání a skladby již používají existující provider manager a compare workflow; alpha.14 dokumentuje omezení skutečné podpory jednotlivých poskytovatelů.
- Encyklopedie již existuje jako společná Core komponenta (`core/encyclopedia.py`); import ji nesmí duplikovat.
- Alpha.14 dokumentuje výběr lokálního/embedded/CAA artworku, avšak některé cesty jsou omezeny na JPG/JPEG a vyžadují praktické ověření.
- Současný `core/ingest.py` obsahuje stavové hodnoty `completed`, `cancelled`, `failed` a `rolled_back`; aktuální seznam návrhů obsahuje i terminální záznamy. To je třeba sladit s novým pravidlem bez archivu úspěchů.
- Současná alpha.14 implementace a testy nejsou důkazem fyzické akceptace DSM ACL, NAS výkonu, skutečných externích providerů nebo mazání na produkčních datech.

### Dosud neověřeno

- Kompletní aktuální chování všech importních GUI obrazovek v prohlížeči.
- Kompletní cesta mazání včetně všech okrajových případů a souběžných změn.
- Přesný obsah a zachování všech FLAC tagů při zápisu.
- Globální dopad roku-only na API, databázi, Player, Studio, Knihovnu a externí zdroje.
- Plné propojení importu s encyklopedií interpreta a alba.
- Skutečné seskupování identických obrázků a politika duplicit.
- CUE/LRC přejmenování a jejich kompatibilita s Playerem.
- Reálný výkon na NAS a dopad souběžného přehrávání.
- Úplná CI aktuálního alpha.15 head a fyzická akceptace.

## 13. Implementační pravidla a hranice

- Před každým implementačním celkem znovu ověřit aktuální dev SHA, dokumentaci, testy a CI.
- Zachovat metodiku Trimenor 1.0: projektový GitHub je autoritativní projektová paměť; odlišovat schválený cíl, implementaci a ověřený výsledek; pracovat po největších bezpečných celcích; nepředstírat výsledky.
- Aktualizovat související projektovou dokumentaci, rozhodnutí a roadmapu. Nepřidávat duplicitní dokumenty pro stav, který patří do tohoto souboru.
- Ověřit cílené testy a kompletní CI po větších celcích. CI nenahrazuje NAS/Player akceptaci.
- Pracovat na `dev`; neprovádět merge, tag, release ani produkční nasazení.
- Praktické testy destruktivního mazání provádět výhradně na dočasných syntetických datech.
- Žádná změna schématu, protokolu, ACL, mountů nebo produkční konfigurace bez konkrétního technického zdůvodnění a příslušného schválení.

## 14. Audit a průběh / Implementation evidence

Baseline ffa64a0, Checks 52157513930 success. API paths below relative to /api/v1/import. Tests in tests/test_ingest.py unless noted. Partial means implementation exists but coverage or requirements remain open. No NAS acceptance inferred.

| Scope | Code, endpoint, UI | Evidence and remaining work |
|---|---|---|
| R01 01–12 | worker/ingest.py stage/publish/cleanup, jobs/{id}/cleanup, Import.tsx | additive, identity-bound, test_cleanup_*; force, folder and retry missing at baseline |
| R02 01–15 | main.py import_loop, ingest.py discover, drafts, Studio.tsx Tools / Import.tsx | partial, detection only at baseline. Added configurable scan/stability (15/60 s, 5–86400), prepare_next; test_automatic_once_and_precise_year |
| R03 01–13 | ingest.py edit, PATCH drafts/{id}, metadata, library.read_tags | partial, preserve precise dates on unchanged year, global editors and aliases require review |
| R04 01–12 | edit/split, tracks, worker.write_tags | independent bulk selection, inline editing, disc order; test_discovery_version_and_split and tag tests, browser pending |
| R05 01–29 | external, external/detail, external/select, Import.tsx, encyclopedia.py | partial, test_external_track_selection_and_manual_protection; search overrides and year filter, comparison. Article integration open |
| R06 01–17 | preview, artwork, ingest_shared, stage | partial, PNG, opt-in Video, scoped LRC and UTF-8 CUE mapping. test_cue_mapping_and_video_opt_in; embedded policies open |
| R07 01–19 | analyze, preview, confirm, tick, job_detail, worker/analysis.py | partial, test_quick_preparation_never_decodes_tagged_source, test_confirmed_import_does_not_decode_again, tests/ingest_container.py; NAS timings pending |
| R08 01–11 | drafts/jobs, import_schema v7 (core/ingest_schema.py), Import.tsx | terminal drafts filtered, lifecycle pending. test_scan_reservation_and_explicit_recovery |

AC-01–20: fyzická akceptace neprovedena / physical acceptance pending.

### Development update / Stav vývoje
- bff49c4, 75aca86: scheduled preparation, files and editor. Initial Checks failed on syntax, then a CUE test fixture.
- b4eaf52: source decisions via GET /sources and POST /sources/{id}, finished-job removal after catalog commit. Regression exposed a simulated clock mismatch.
- 333841f: Python and control build passed, including tagged fast path, payload checks and synthetic source tests. Shared Article / SourceDialog for existing catalog entities and confirmed imports. PNG and embedded policies. No automatic external identity confirmation in UI.
- Follow-up: reload and genre suggestions, global progress, retire consumed IPC across separate permissions, partial unlink regression. Preflight in scripts/alpha16-preflight.sh. No DSM or playback evidence.
- 458f01c: Checks 52163172112 PASS (279 Python, 11 frontend, browser including import, isolated Compose recovery), Windows 52163172167 PASS. This evidence is scoped to the commit.
- Further dev work: preserve failed legacy cleanup status, require a fresh exact folder preview for disposal of an independent draft, allow safe placement and names for attachments, reuse a renamed file only after full hash verification. Synthetic tests include two discs with duplicate basenames.
- 5a5a01e: Checks 52163634122 and Windows 52163634085 PASS (283 Python tests). Synthetic multidisc CUE/LRC, rename, draft disposal and legacy cleanup regression passed.
- New subject selection uses Studio's Wikidata/Wikipedia text preview, explicit field confirmation and the shared articles, external_links and provenance stores inside the Core transaction. Existing or ambiguous entities are skipped with a warning and can be reviewed in SourceDialog. JPEG portraits use the shared artist image key, PNG cover preference is honored by the Player.
- Follow-up to edb6c57 / Doplnění: po přerušení Worker obnoví původní jméno jen při shodě identity a volné cestě. Před dalším mazáním je vyžadováno nové rozhodnutí. Při kolizi zkontrolujte oba soubory včetně skrytého .resoneth-* a vyřešte konflikt před dalším úklidem.
- Recovery never continues deletion. Synthetic tests cover an interrupted rename and an occupied original name. Artwork hints compare small RGB samples of newly inspected images up to 12 MP with similar aspect ratio. Only byte-identical images are grouped. Updated year display in Studio and Player and localized phase timings. Browser test includes exact and similar images.
- Open: verify all GUI variants, date projection across providers, real artwork quality, full NAS acceptance. DSD write remains blocked by the existing unverified writer gate. Use only a synthetic library for testing.

### DSM / Provozní kontrola
Run the preflight from a privileged SSH session. It discovers one matching live pair, checks effective access and creates a new SQLite backup with isolated restore. The idle check covers active and failed cleanup on both the live database and the restored snapshot. Zastaví se také při nedokončeném odstranění návrhu nebo originálů. Před aktualizací znovu ověřte nečinnost, online kontrola nezastavuje automatickou přípravu. A readable ACL does not prove scoped delete rights. Any STOP, unknown mount, missing ACL evidence, pending work, non-v7 schema, or mismatched identities blocks rollout.
For isolated testing use a separate Compose project and unique unused loopback port, four fresh bind directories and no production environment or mounts. Verify docker compose config and inspect mounts before staging fixtures. Run AC-01–20 above and check the phase sums and player continuity. Never point destructive fixtures at production.
After approval drain jobs and stop both services. Preserve old image IDs, Compose, .env, data including WAL, both IPC folders, ACLs and a verified snapshot of the music share. Validate the candidate config without changing local settings, update both containers together and verify /api/v1/health and /api/v1/import/status. Do not start new imports until verified. On failure stop both, reconcile any published files with the journal before restoring the matched images, configuration, database and IPC snapshot. Never remove published albums as rollback.

### Handoff 2026-12-28
9f2a96f: [Checks 52168909052](https://github.com/zafodtom/resoneth/actions/runs/52168909052) PASS (288 Python, 11 frontend, build, browser, isolated Compose recovery). Owner reported deployment and one successful album import; exact deployed SHA not independently confirmed. Independent GUI audit found performance and ergonomics issues; see [alpha.17](ALPHA17.md). All other unverified physical acceptance cases remain open. No new implementation in the documentation handoff.
