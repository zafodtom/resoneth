# Resoneth – koncepce nové generace rozhraní S01–S09

## Aktuální revize 2026-12-23 · alpha.8

Schválená první implementace GUI-01 až GUI-13 má přednost před staršími pokyny k čekání na návrh níže. Hlavním objektem je album. Strom vede z interpreta přímo přes album na skladby, samostatná větev vydání odpadá. Volbu edice ukázat jen u více verzí. ID alba a vydání zůstávají oddělená. Běžnou práci soustředit do Studia, provozní výpisy do Systému. Získat údaje má v jednom kroku načíst známé vazby a hledat chybějící. Potvrzení identity vyžaduje výběr uživatele. Nepřebírat automaticky cizí údaje do ručních hodnot.

Approved Studio preview supersedes the earlier design hold. Album-first navigation, one-action lookup and separate diagnostics. E01–E06 beyond this preview remain proposals. See the acceptance record for actual scope.

**Datum rozhodnutí:** 2026-12-22 · **Stav:** schválený směr návrhu. Dne 2026-12-23 schválena základní kostra S01 a S02.  
**Rozsah:** webové rozhraní Core, zejména Studio. Žádná rezervovaná verze ani termín.  
**Zdroj:** projektová diskuse vlastníka o novém Studiu, schválené makety S01 rev. 2 a S02; navazuje na rozhodnutí o Player/Library/Studio a realizovanou první vlnu alpha.6.  
**Přednost:** [aktivní plán 0.7–0.9](PLAN_0.7-0.9.md) a jeho akceptace zůstávají závazné pro probíhající vývoj. Tento dokument je autoritativní pro **budoucí cílovou koncepci**, ne pro současnou implementaci. Rozšíření nad základní kostru S01 a S02 vyžaduje samostatný souhlas.

## 1. Cíl a rozhodnutí

Studio dnes působí příliš jako druhá Knihovna. Cílem je prostředí pro správu dat podobné pracovnímu editoru/taggeru: nejprve vyberu objekt, vidím jeho kontext a vlastnosti a mohu rovnou pracovat; zároveň mohu vybrat sadu objektů a provést dávkovou změnu. Nejde o nové funkce za každou cenu, ale zejména o přirozené uspořádání již existujících funkcí.

| ID | Schválený požadavek / resolved direction |
|---|---|
| S-D01 | Společná horní navigace celého Resonethu; Studio je editor, Knihovna je místo pro výběr hudby k poslechu, Player je ovládání přehrávání. |
| S-D02 | Hybridní cílení fronty: výchozí právě zvolený přehrávač, jednorázová výjimka na jiný přehrávač; bez minipřehrávače. |
| S-D03 | Studio se stromem vlevo, centrální pracovní plochou a pravým kontextovým inspektorem. Jeden objekt i více objektů, žádná závislost na přehrávači. |
| S-D04 | Přímá editace prakticky všech zobrazených **editovatelných** hodnot tam, kde je vidím. Naměřené a odvozené údaje nejsou ruční tagy. |
| S-D05 | Dědičnost je volitelný nástroj editoru, nikoli trvalá dědičnost v databázi. Přenos hodnot lze zapnout i vypnout. |
| S-D06 | Odpadá povinná samostatná obrazovka náhledu běžných editací; práce má být plynulá i u více po sobě jdoucích operací. Zachovat validaci, možnost návratu a ochranu rizikových operací. |
| S-D07 | Při ručním obohacení porovnání stávajících a navržených údajů vedle sebe; uživatel rozhoduje, které hodnoty použije. Dávkové získávání má samostatná bezpečná pravidla. |
| S-D08 | Jednoduchá klasifikace žánr/podžánr, omezení množství kategorií, sjednocení synonym/aliasů. |
| S-D09 | Pevně navržené panely, upravované v kódu; žádný uživatelský konfigurátor dashboardu. Náhodný tip na album v Přehledu. |
| S-D10 | Postupný vývoj. Vizuální návaznost na S01 rev. 2 a S02; pracovní karty otevřených objektů zatím nevyžadovat. |

Následující S01–S09 konsolidují dohodnutou koncepci. Konkrétní ovládací prvky, datové kontrakty, výchozí hodnoty, bezpečnostní mechanismy a akceptační scénáře jsou návrhy realizace tam, kde nebyly výslovně dohodnuty. Nejsou tvrzením o existenci funkce ani povolením rozšířit aktivní rozsah.

## 2. Informační architektura a společný rámec

Horní navigace podle schválených maket:

| Sekce | Účel |
|---|---|
| Přehled | Pevný dashboard celého systému, stav, rychlé vstupy a náhodný tip na album. |
| Player | Stav právě vybraného zařízení, Now Playing, fronta, řízení poslechu. |
| Knihovna | Společný katalog, procházení interpreta/alba/vydání/skladby/žánru, oblíbené a playlisty k poslechu. |
| Studio | Objektový editor interních metadat, vztahů, obalů, encyklopedických informací a klasifikace. |
| Nástroje | Úlohově orientované hromadné kontroly a údržba, indexace, audit, dávkové obohacování. |
| Playlisty | Správa, tvorba, úprava pořadí a obsahu playlistů nezávisle na hráči; přehrávací nabídka může využít libovolný cíl. |
| Historie | Poslechová historie a statistiky, oddělené od historie změn metadat. |
| Systém | Zařízení, nastavení, verze, diagnostika a komunikace, zálohovací a provozní informace. |

Neštěpit data ani API podle navigačních položek. Knihovna a Studio mohou sdílet detail/komponentu, nikoli účel stránky. Přechod z Knihovny otevře stejný objekt ve Studiu; přechod zpět zachová kontext. Nástroje mohou otevřít výsledný objekt ve Studiu, nikoli zavádět druhý editor. Správa playlistu není fronta. Statistiky lze zobrazit na více místech, ale mají jeden zdroj dat.

**Hybridní cílení (zachování alpha.6):** Player a Knihovna používají viditelně zvolený cíl konkrétního klienta. Přidat do fronty, Přehrát jako další, Vyčistit frontu a přidat (bez autoplay). Jednorázové odeslání na jiný explicitní cíl nemění výběr klienta; při nedostupnosti nepřesměrovat. Zachovat nezávislé fronty, revizní kontrolu, otevřený katalog, filtry, řazení a pozici. Studio je nezávislé na zařízení. Sokar Touch zůstává místní, nativní klienty a minipřehrávač neměnit.

## 3. S01 – hlavní pracovní plocha (rev. 2)

![Schválený vizuální návrh S01 rev. 2](ui-next/S01-rev2.png)

**Schváleno:** tmavý kompaktní pracovní desktop, společná horní navigace, strom, pracovní plocha, kontextový inspektor a přímá editace. Rozvržení přímo v maketě, nikoli kopie Knihovny.

- Levý strom: Interpreti → alba → vydání → skladby; paralelní větve Alba, Vydání, Skladby, Kompilace, Žánry. Více cest k témuž objektu neznamená duplikát dat. Hledání, abeceda, rozbalování podle potřeby; pro velkou knihovnu vhodné postupné načítání/virtualizace.
- Střed: drobečková navigace, hlavička objektu s obalem a nejdůležitějšími údaji, záložky vlastností (Metadata, Skladby, Vydání, Obaly a média, Encyklopedie, Poznámky podle typu). Tabulka s řazením v hlavičce, filtry a výběrem řádků. Přímé editace v buňkách i v záhlaví.
- Pravý inspektor: detail právě vybrané položky (např. skladby v albu); při více zaškrtnutých položkách kontext společného výběru. Oddělit editovatelné a technické údaje. Případná duplicita hodnoty je synchronizovaný pohled, ne dva různé zdroje údajů.
- Stavový pruh: stav knihovny, agregované počty a stav operací/indexace. Nepřidávat dekorativní prvky ani živé vytěžování bez účelu.
- Jeden klik na řádek = fokus/detail, checkbox = výběr pro dávku; jasný počet vybraných. Návrh doplnit klávesnicí, zpět/vpřed, zachováním rozbalení stromu, filtrů a scrollu. Pracovní záložky více otevřených objektů zatím odloženy; záložky vlastností zůstávají.
- Šířky panelů a responzivní chování dopracovat před realizací. Pevná koncepce panelů neznamená povinné rozměry v pixelech; žádný editor rozmístění.

## 4. S02 – detail interpreta

![Schválený vizuální návrh S02](ui-next/S02.png)

**Schváleno:** vizuální návaznost na S01 rev. 2; v centrální ploše vybraný interpret, fotografie, základní údaje a diskografie; vpravo kontextový přehled a rychlé operace.

- Název/jméno, typ, země, období činnosti, hlavní žánr/podžánr, biografie; editace přímo v poli. Další vlastnosti podle typu interpreta (členové, související skupiny, externí ID, poznámky, fotografie).
- Diskografie: vlastní alba, vydání, skladby, DR jako dostupný technický údaj; externí diskografie jasně odlišena od vlastněné hudby. Výběr alba otevře jeho kontext; přechod do S03 bez ztráty místa. Více alb lze hromadně upravit.
- Záložky dle makety: Diskografie, Metadata, Encyklopedie, Obrázky, Souvislosti, Poznámky. Kontrola konzistence nebo získání údajů používá stejné služby jako Nástroje.
- Rychlá operace typu sloučit interpreta v maketě není automatický souhlas s destruktivní změnou identity; vyžaduje bezpečné řešení referencí a zvláštní potvrzení. Přidat album neznamená import nebo vytvoření fiktivních audio souborů.
- Návrh přenosu hodnot na vybraná související alba/vydání/skladby je popsán v S05.

## 5. S03 – detail alba a vydání

Zachovat logický rozdíl mezi albem a konkrétním vydáním. Jedno album může mít originál, remaster, různé země a vícediskové edice. Obě úrovně mají stabilní identitu, samostatná metadata a vizuální kontext, ne pouze jednu složku.

- Album: název, album artist, původní rok, klasifikace, historie, poznámky, diskografie a dostupná vydání.
- Vydání: konkrétní datum/rok, label, katalogové číslo, země, médium, disky, preferované vydání, skutečné soubory a technické parametry, obaly, booklet/doprovodná média pokud dostupná. Nevytvářet v této etapě nový subsystém fyzické sbírky nebo bookletů.
- V rámci vydání skladby v očíslované tabulce, výběr a přímá úprava; inspektor ukáže skladbu nebo výběr. Album a kompilace nesmí násilně sjednotit individuální track artist.
- Návrh: přepínač vydání zachová album a vybrané vlastnosti; ukazovat původ skutečné hodnoty, nezaměňovat údaje původního vydání a remasteru. Změna preferovaného vydání nesmí přepsat identitu ani historické fronty.

## 6. S04 – detail skladby

- Skladba: základní metadata (název, interpret, album, číslo skladby/disku, žánr/podžánr, rok), rozšířené údaje dle dostupnosti (autoři, kredity, externí identita, text, poznámky).
- Technické údaje ze souboru (formát, bitová hloubka, frekvence, kanály, délka, DR, velikost) jsou read-only, s uvedením zdroje a případně příkazem k nové analýze, pokud je podporován. Nenahrazovat skutečná měření uživatelskou hodnotou.
- Interní účinná hodnota je editovatelná přímo; původní tag, externí návrh a původ hodnoty lze zobrazit na vyžádání. Reset odstraňuje ruční override bezpečně, nikoli původní tag.
- Návrh: předchozí/další skladba v aktuálním kontextu, bez návratu do stromu; jednotná editace z tabulky i inspektoru. Ukázat stav dostupnosti, historii a případné stávající hodnocení (pouze binární hodnocení skladeb). Nevymýšlet hvězdičky pro alba/interprety.

## 7. S05 – přímá a hromadná editace, volitelný přenos hodnot

**Schválený princip:** editor pro jednotlivé objekty i dávky; dědičnost lze podle situace nastavit/vypnout a je pouze funkcí editoru; běžná editace bez povinného mezikroku náhledu.

### Přímá editace a výběr
- Klik/příslušná ikona aktivuje pole přímo v jeho kontextu. Používat odpovídající typ (datum, číslo, text, řízený seznam), ne jeden univerzální formulář. Změny mají jasný stav neuloženo/uloženo/chyba, možnost zrušení; navigace nedovolí tiše ztratit rozpracovaný zápis.
- Návrh: Enter/klik na Uložit potvrzuje jednoduché pole, Escape ruší; dlouhé texty explicitně uložit. Hromadný editor zobrazí počet a rozsah, společné či smíšené hodnoty, zaškrtnutí právě měněných polí. Nezaškrtnutá položka znamená beze změny, ne prázdný řetězec.
- Rozlišit výběr viditelné stránky, všech výsledků filtru a explicitních objektů. Při změně filtru jasně zobrazit případný skrytý výběr; deduplikovat překryv větví podle identity. Zachovat fokus a rozložení po dokončení.

### Dědičnost pouze jako editační operace
- Při úpravě interpreta/alba/vydání lze uživatelem zapnutou volbou přenést vybrané kompatibilní hodnoty na explicitně vybrané související entity. Vypnuto = změna pouze cílového objektu.
- Navržené režimy přenosu: jen chybějící údaje, jen údaje shodné s předchozí hodnotou, všechny zvolené (včetně případného přepsání explicitně vybraných hodnot). Zřetelně uvést rozsah, výchozí bezpečná volba pouze chybějící; zapamatování preference pro konkrétní kontext lze posoudit.
- Každá změna je normální uložená hodnota konkrétní entity; žádné dynamické odvozování v DB, trvalá vazba na rodiče ani skrytá kaskáda. Pozdější změna rodiče ani jeho odstranění již uložené hodnoty automaticky nezmění. Nelze automaticky přepisovat hostující interprety, údaje konkrétních edic, měřené parametry nebo ruční výjimky.

### Bez povinného viditelného náhledu, nikoli bez bezpečnosti
- Rutinní vratnou interní úpravu lze potvrdit jedním použitím, přímo v editoru nebo v dávkovém panelu. Povinné přeskakování na samostatný náhled před každou úpravou je zamítnuto.
- **Návrh technické realizace:** existující serverový preview digest, validace, kontrola revize a transakce zůstávají zachovány; budoucí UI může bezpečně provést ověření uvnitř jedné akce. Rozpor mezi aktuálním LIB-02 (preview) a novým UX řešit až ve schválené etapě, nikoli odstraňovat kontrolu v alpha.7.
- Návrh Undo: trvalá historie transakčních interních změn s předchozí/novou hodnotou, entitou, polem a časem; vrácení po kontrole, že nebyla mezitím uložena novější hodnota. Vrácení celé dávky jako operace, jasné konflikty. Redo a klávesové zkratky jsou návrhem; existence Undo není ověřena. Před odstraněním viditelného náhledu ověřit bezpečné vracení a souběh.
- Rizikové kroky (sloučení identit, destruktivní mazání, zásah do souborů, velká migrace) mají explicitní rozsah, náhled/potvrzení a příslušnou zálohu. Import, potvrzení externí identity a případný originální tag write-back mají vlastní bezpečnostní pravidla. Hudební soubory nadále read-only; tento návrh neaktivuje zápis.

## 8. S06 – porovnání a převzetí externích informací

**Schváleno:** při práci s jednou entitou zobrazit existující hodnoty vlevo a návrh externího zdroje vpravo, s volbou po jednotlivých polích. Inspirace je interakční princip ručního porovnání, nikoli převzetí cizího UI.

- Identifikace kandidáta a volba importovaných polí jsou oddělené kroky. Jasně označit typ entity, album versus vydání, identitu zdroje, kvalitu shody a případné rozpory. Potvrdit správnou identitu dříve, než se přenesou závislá data.
- Návrh tabulky: pole, stávající účinná hodnota, externí návrh, zdroj, volba převzít/zachovat. Rozdíly zvýraznit, shody volitelně skrýt. Nabídnout vybrat vše / jen chybějící / nic; pouze pro skutečně dostupné a dovolené údaje. Neexistující externí hodnota nesmí automaticky vymazat lokální.
- Návrh lze ručně upravit, výsledná ruční hodnota zůstává ruční. Informace o původu, jazyku, datu a licenčních omezeních; narativní texty, fotografie a obaly mají vlastní práva. Složité rozdíly lze nechat na později, uživatel neztrácí svůj kontext.
- Dávkové obohacení přes Nástroje: řízený rozsah, nezávislý stav identifikace a informací, kandidáti ke kontrole, průběh a chyby. Výchozí pouze návrhy nebo doplnění povolených chybějících údajů podle stávajících pravidel; automatická identifikace jen explicitním opt-in s přísnou shodou, nikdy při rozporech/nejednoznačnosti. Zachovat ruční hodnoty a potvrzené/odmítnuté vazby.
- Pokračovat na další položku, možnost přeskočit a vrátit se k nerozhodnutým. Žádné automatické volání v přehrávacích handlerech, žádný placený/API/AI nový rozsah. Zdroje, omezení cache, priorit a automatických režimů podléhají EXT-01–09; tato specifikace je nenahrazuje.

## 9. S07 – sjednocení žánrů

Jednoduchý řízený model hlavní žánr + podžánr (volitelný), snižovat množství podobných označení. Žádné hluboké hierarchie nebo desítky volných současných kategorií v editoru. Alias zdrojového označení směřuje do normalizované dvojice. Zobrazení přehledné v Knihovně, přímá oprava ve Studiu a hromadné sjednocení v Nástrojích.

- Návrh: seznam žánrů s počty, podžánry, přiřazenými aliasy a nepřiřazenými hodnotami; přejmenovat, přesunout, sloučit nebo přiřadit. Ukázat rozsah dopadu a příklady, nabídnout bezpečné převzetí a zpětnou kontrolu.
- Preferovaná jedna dvojice pro konkrétní objekt je cílová zjednodušená klasifikace. Stávající vícenásobné mapování a odlišné track/album/artist hodnoty se nesmí předčasně oříznout. Nejprve audit existujícího modelu, návrh konverze a explicitní řešení nejednoznačností. Původní tagy a jejich provenance zachovat; žádná automatická destruktivní migrace.
- Volitelný přenos S05, nikoli DB dědičnost. Nepředpokládat, že skladby alba nebo celá diskografie musí mít stejné zařazení.

## 10. S08 – Nástroje a hromadné operace

Pracovní úkoly na úrovni celé knihovny, filtrované části nebo vybraných entit mají jedno místo. Objektově související příkazy z editoru smějí otevřít stejnou službu se zvoleným rozsahem. Nástroje nesmí být třetí katalog ani druhý tagger.

- Indexace a přehled úloh; audit konzistence, chybějící metadata/obaly, duplicity, nepřístupné soubory; dávkové obohacování, sjednocování žánrů; případné technické kontroly/analýza jen v samostatně schváleném funkčním rozsahu.
- Výsledky s důvodem, závažností a rozsahem; filtry, výběr a otevírání odpovídajícího objektu ve Studiu. Duplicita/podezření není automatický důvod k odstranění. Odlišit zdrojové chyby od efektivně opravených dat.
- Návrh: společný přehled úloh Core, průběh a časy, počty hotovo/chyby/přeskočeno, omezení zdrojů, bezpečné zastavit/opakovat/pokračovat podle kontraktu konkrétní úlohy. Odchod z prohlížeče nezruší Core job. Nespouštět novou úlohu automaticky při instalaci. Nezduplikovat provider engine nebo persistentní checkpoint.
- Historie editačních operací a možnost bezpečného Undo se liší od historie poslechu (S05); žádný audit se nemá omylem stát příkazem k destruktivní opravě.
- Napojit již existující funkce; návrhy typu integrita audio, nové DR měření nebo rozšířený import zůstávají v backlogu, dokud nejsou samostatně schváleny (LIB-09/10).

## 11. S09 – Přehled Resonethu

**Schváleno:** pevný dashboard a náhodný tip na album. Žádný uživatelský editor panelů, změny rozložení se provádějí v kódu. Ne další kopie Knihovny.

Návrh obsahu pevných panelů: stav přehrávačů, základní počty knihovny, nově přidaná alba, poslední poslech, položky vyžadující pozornost, aktivní úlohy, souhrn poslechu a stav Core. Přehled odkazuje na odpovídající plnou sekci, nikoli vlastní paralelní administraci. Začít s existujícími daty; přesné rozmístění a množství panelů doladit při návrhu E01.
- Náhodný tip na dostupné album při vstupu/explicitní obnově, obal, interpret/název, otevřít detail a standardní akce fronty. Běžný polling tip nemění. Znovu použít stávající A4-03b; žádný nový doporučovací engine ani autoplay.
- Přehrávací kontext jen u relevantní akce, nikoli povinný výběr hráče při správě. Chybějící data nebo offline zařízení zobrazit přiměřeně, ne blokovat celý Přehled.
- Přesná vizuální maketa S09 nevznikla v této dokumentační revizi.

## 12. Výsledek koncepční revize

| Kontrola | Výsledek / závěr |
|---|---|
| R01 – objektový vs úkolový přístup | Studio objektové, Nástroje úkolové, společné služby. |
| R02 – pohodlí a bezpečnost editace | Žádný povinný viditelný preview rutinních úprav; zachovat validaci, transakce, konflikty, vratnost, zvláštní potvrzení rizik. |
| R03 – historie | Poslech oddělit od editačního auditu. Zobrazení může využívat stejné komponenty, nesmí směšovat významy. |
| R04 – Knihovna a Studio | Poslech vs správa, přechod na stejnou entitu; společná navigace. |
| R05 – dědičnost a hromadná práce | Explicitní volitelný přenos hodnot editoru, žádná DB kaskáda; bezpečný rozsah a návrat. |
| R06 – Přehled | Pevné panely, náhodný tip, zachovat hybridní operace fronty. |
| R07 – externí zdroje | Ruční porovnání po polích; dávkové zpracování jiným workflow, ne jiným datovým modelem. |
| R08 – žánry | Redukce na přehlednou dvojici a aliasy; migrace stávajících vícenásobných hodnot zatím nerozhodnuta. |

Revize je **koncepční**, nikoli audit implementace nebo akceptační test. Makety S01 a S02 byly vizuálně zkontrolovány a přeneseny beze změny; jejich ukázková čísla, obrázky, názvy a údaje jsou ilustrativní, ne evidence reálné knihovny nebo správnosti biografie. Není z nich odvozována licence k použití obalů/fotografií v běžícím produktu. S03–S09 jsou textové specifikace, nikoli další schválené archivované obrazové makety. Nezakládat další obrázky jen pro úplnost.

### Revize proti projektové dokumentaci (read-only)
Kontrolovaný základ dev: `8cdf77918154e8f6310c0cdecb0839f31df2f264` (EXT-06 alternativní identity v dávce). Zkontrolovány AGENTS, README, ARCHITECTURE, DECISIONS, ROADMAP, HARDWARE, STUDIO_0.3, PLAN_0.7-0.9 a ACCEPTANCE_0.7-0.9 a [metodika Trimenor](https://github.com/zafodtom/trimenor/blob/main/docs/ai-workspace/METHODOLOGY.md), [index znalostí](https://github.com/zafodtom/trimenor/blob/main/knowledge/README.md).
- Aktuální alpha.6 již realizuje základní rozdělení Player/Knihovna/Studio, sdílený klientský cíl a jednorázovou výjimku. ARCHITECTURE popisuje /, /library, /studio a existující /api/v1/manage, /info, /discovery a /system. Nová navigace je cílové rozšíření, nikoli tvrzení, že současné routy jsou chybné.
- Dřívější koncepční poznatek v DECISIONS je pro cílovou budoucí navigaci rozvinut tímto dokumentem; aktuálně platná alpha.6 se nemění. Funkční rozsah EXT-01–09, včetně probíhajícího EXT-06, zůstává prioritou podle schváleného plánu; stav implementace číst z něj a akceptace, nikoli z tohoto návrhu.
- LIB-02 vyžaduje náhled a validaci. Toto UX rozhodnutí mění pouze budoucí požadavek na viditelný mezikrok, ne oprávnění obejít serverovou validaci. Při schválení implementace sjednotit kontrakty a testy.
- ARCHITECTURE/DECISIONS zachovávají prioritu interních hodnot, oddělené zdrojové a externí vrstvy, identitu souborů, zálohu, LAN, read-only media, ochranu souběhu. Budoucí zjednodušení žánrů nesmí porušit tato pravidla.
- STUDIO_0.3 dokumentuje existující A4-03b tip na album a starší praktické výsledky, které lze využít při S09; nejde o nové akceptační ověření.
- Dokumentace a obrázky pouze v Resoneth; žádné kopírování projektového stavu do Trimenoru. Žádná změna aktivního plánu, architektury implementace, verze, akceptačního stavu, zdrojů nebo infrastruktury.

### Archiv vizuálních referencí
| Návrh | Originální název | Rozměry | SHA-256 originálu |
|---|---|---|---|
| [S01 rev. 2](ui-next/S01-rev2.png) | Editor hudební knihovny Resoneth.gridy.png | 1672 × 941 | 88bac97fba09b146fe032051fabb53ac39c29e01de273e287b9a666490ebac76 |
| [S02](ui-next/S02.png) | Tmavý editor hudební knihovny Resoneth.png | 1672 × 941 | 292cce3a5e1b8d368a8a4542049a044daf25f644aab86f8826753a21b62748dc |

## 13. Historické navrhované etapy E01–E06 (nahrazené revizí alpha.9)

**Nejsou součástí aktuální dávky, nemají přidělenou verzi a nesmí být spuštěny pouze na základě této evidence.** Nejprve uzavřít nebo podle vlastníka bezpečně přerušit aktuální práci. Po pověření načíst aktuální dev, vyhodnotit existující funkce a rozdíly proti S01–S09, dopracovat otevřené implementační otázky a upravit finální rozsah. Preferovat postupný refaktoring použitelných komponent a API, nikoli přepis celého GUI.

| Etapa | Návrh rozsahu | Podmínky a návrh výstupu |
|---|---|---|
| E01 | Společný rámec, horní navigace, odpovědnosti sekcí, pevný Přehled (S09) | Inventář rout a funkcí, sdílené cílení fronty. Neztratit dosavadní funkci, zpětnou navigaci a adresovatelnost; žádný mini player. |
| E02 | Studio: strom, centrální plocha, inspektor, detaily S01–S04 | Použít stabilní identitu entit, virtualizaci a společný katalog. Pracovní tok interpret → album → vydání → skladba, kvalitní fokus a filtry. |
| E03 | Přímá/hromadná editace, přenos hodnot, Undo a klasifikace S05/S07 | Audit modelu, validace a revize, plán případné migrace a vratnosti. Povinný náhled odstranit teprve při bezpečném kontraktu a testech. |
| E04 | Ruční externí porovnání S06 a integrace existujícího dávkového obohacování | Stav a výsledky EXT ověřit před použitím. Zachovat identitu, provenance, manuální volby a licence; nebudovat druhý engine. |
| E05 | Nástroje S08, Playlisty, Historie a Systém – přemístění dostupných funkcí | Propojit společné operace, výsledky a navigaci. Odložené algoritmy a nové systémové funkce pouze s explicitním schválením. |
| E06 | Integrace, testy, revize použitelnosti a stabilizace | Regrese přehrávání, dat, výkonu, poskytovatelů a souběhu; CZ/EN, desktop a základní responzivita; praktická akceptace a CI odděleně. Release/deploy až po novém souhlasu. |

Otevřené technické volby k E01/E02: přesné URL a kompatibilní přesměrování, šířky a sbalování panelů, mobilní zjednodušení, stav výběru a přístupnost. E03: hranice editovatelnosti, commit jednotlivých polí, granularita a retence Undo, pravidla přenosu a migrační mapa žánrů. E04: přesné UI hromadné revize a oprávnění providerů podle skutečné implementace. Nejde o další požadavky čekající na okamžitou realizaci.

## 14. Navrhované akceptační scénáře (vše neprovedeno)

| ID | Budoucí ověření |
|---|---|
| AC-S01 | Strom i tabulka otevřou stejnou identitu; zachování kontextu, filtry, velká knihovna, klávesnice, CZ/EN; výběr objektu a multi-select odlišeny. |
| AC-S02 | Úprava interpreta z hlavičky/inspektoru; změna viditelná všude, ostatní osoby/kapely nedotčeny. |
| AC-S03 | Více vydání, originál proti remasteru, kompilace/vícedisk, preferované vydání, nezměněné UUID a reference. |
| AC-S04 | Běžná editace skladby přímo a navigace mezi skladbami, zdrojový tag a měřené údaje nedotčeny. |
| AC-S05 | Jen vybraná pole/objekty, smíšené hodnoty, skrytý výběr, vypnutý vs zapnutý přenos, konflikty dvou klientů, vratnost dávky, žádná skrytá kaskáda ani zápis souboru. |
| AC-S06 | Správná identita, záměna vydání, ruční výběr hodnot a zachování ručních polí, chybějící údaje, přerušení dávky a provider error, offline dostupnost, bezpečný původ a licence. |
| AC-S07 | Alias, přejmenování/sloučení s evidencí dopadu, nejednoznačné původní mapování zachováno, žánrové filtry a fronta odpovídají klasifikaci. |
| AC-S08 | Úloha pokračuje bez otevřeného prohlížeče, výsledek vede do správného editoru, požadovaný rozsah, bez automatického mazání, žádné zablokování poslechu. |
| AC-S09 | Pevný Přehled, náhodný tip stabilní při pollingu, všechny tři frontové operace bez nechtěného autoplay, dva klienti/dva přehrávače, nedostupný cíl bez náhrady. |
| AC-S10 | Regrese původních playlistů, historie, hodnocení, front, metadat, indexace, nastavení a dostupnosti; výkon na skutečném NAS, ověření izolované zálohy při migraci. |

Testy musejí být po schválení a realizaci skutečně provedeny a evidovány v příslušném akceptačním dokumentu, s přesným commitem, CI a praktickými výsledky. Ze schváleného vzhledu nevzniká automaticky PASS.

## English summary

Approved future direction, not implementation authorization: shared top navigation (Overview, Player, Library, Studio, Tools, Playlists, History, System), hybrid client-local playback targeting, object-first Studio with tree, workspace and contextual inspector, inline editing, multi-selection, optional editor-only value propagation (no database inheritance), no mandatory visible preview for routine reversible internal edits, side-by-side external field comparison, simplified genre/subgenre and aliases, task-oriented tools and a fixed dashboard with a random album suggestion. Preserve all existing data, identity, manual overrides, queue semantics, read-only audio, provider limits and transaction/conflict protections. S01 rev.2 and S02 are approved visual references; other sections describe workflows. E01–E06 and acceptance checks are proposals, not active scope. Existing alpha.7 EXT work remains unchanged; no source changes, deployment, merge or release authorized by this record.


## Revize po praktické akceptaci alpha.7 (2026-12-23)

Schválený směr: začít novou generaci GUI, nikoli dále kosmeticky opravovat prototyp. Dosavadní S01–S09 a makety jsou výchozí podklad; konkrétní revize obrazovek vyžaduje schválení před implementací. Player a Library prozatím zachovat, nejprve Studio. Úplná evidence zkoušek a nedostatků je v [ACCEPTANCE_0.7-0.9.md](ACCEPTANCE_0.7-0.9.md).

- Oddělit výslednou encyklopedii (čitelné informace, média, diskografie) od správy zdrojů (ID, kandidáti, porovnání, potvrzení, odmítnutí, původ a platnost).
- Jasně oddělit interpreta, album a konkrétní vydání; neporovnávat různé edice jako totožné. Ukázat lokální vs externí hodnoty, rozdíly, pokrytí a konflikty; shody různých poskytovatelů nejsou samy o sobě nejednoznačnost.
- Zachovat výsledky po potvrzení jednoho ID; zobrazit stav jednotlivých zdrojů, nabídnout další potvrzení bez opakovaného hledání.
- Přehledné karty zdrojů, sbalitelné dlouhé texty, bezpečné formátování Discogs, členění diskografie, české popisky, skrýt nerelevantní kandidáty s možností rozbalení. Odstranit duplicity a zavádějící prázdné stavy.
- Rozlišovat ruční hodnoty, uložené externí hodnoty a dočasné náhledy; dodržet licence, atribuci a expiraci. Nezaměňovat funkční načtení s trvalým importem.
- MusicBrainz volitelný, výchozí vypnutí jako cílový stav; zachovat vazby a kompatibilitu. Diagnostika samostatně.
- Návrh etap alpha.8/alpha.9/rc.1 je v ROADMAP. Před kódem provést audit existujících komponent, datových kontraktů a návrh obrazovek včetně akceptačních kritérií.


## 2026-12-23 — Alpha.9 Unified Experience
Owner approved [V01–V11 and E00–E06](UI_ALPHA9_V01-V11.md) as the next web GUI implementation scope. This supersedes conflicting earlier UI stage proposals. Alpha.8 remains the implementation baseline; alpha.9 is not implemented or accepted. Preserve current History/statistics and themes; smart playlists, intelligent/AI selection and infrastructure expansion deferred. No deployment, merge or release authorized. All new AC-V checks pending.
