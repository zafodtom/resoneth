# Resoneth 0.9.0-alpha.17 — GUI Quality & Performance Refinement

Historický implementovaný baseline / historical implemented baseline. Alpha.17 e8c2b65b deployed by owner, partial practical acceptance on 2026-12-29. Approved next scope [ALPHA18](ALPHA18.md) supersedes conflicting decisions. [Acceptance](ACCEPTANCE_0.7-0.9.md#2026-12-29--alpha17-praktická-akceptace).

**Stav / Status (2026-12-28):** schválená koncepce E01–E08 (72 požadavků), kandidát na dev / implementation candidate, owner acceptance pending.
**Výchozí kód:** dev `9f2a96f8823359f156e0f0f7397018e1698f6c91`, Core/Control 0.9.0-alpha.16, protocol 1, SQLite v7. [Checks 52168909052](https://github.com/zafodtom/resoneth/actions/runs/52168909052) PASS: 288 Python tests, 11 frontend tests, frontend build, Studio/Import browser smoke, isolated Compose FLAC/restart recovery. Windows workflow was not run for this exact head.
**Podklady:** nezávislý GUI audit Dot z 28.12.2026 (25 minut praktické práce, soukromá zpráva RESONETH_ALPHA16_GUI_AUDIT.md), následná uživatelská revize E01–E08. Relevantní reprodukce a kritéria jsou konsolidována níže; soukromý originál se do veřejného repozitáře nekopíruje.
**Předchozí rozsah:** [alpha.16](ALPHA16_IMPORT_REFACTORING.md), [alpha.15](ALPHA15.md), [alpha.14](ALPHA14.md).

## 1. Cíl a hranice / Goal and boundaries

Stabilizovat existující aplikaci, odstranit potvrzené funkční chyby, zrychlit každodenní operace, sjednotit navigaci, stavy a prezentaci. Zachovat desktopovou koncepci, barevné režimy a doplnit praktickou responzivitu. Bez nové aplikace, zásadního redesignu, podnikových funkcí, AI, nových externích služeb či pokročilého hudebního výběru.

- Zachovat SQLite WAL, protokol 1, interní katalog, identity a precedence ručních metadat. Aditivní kompatibilní indexy podle měření; žádná destruktivní migrace ani plošný přepis katalogu bez samostatného rozhodnutí.
- Core jediný vlastník DB; běžná knihovna read-only, Import Worker oddělený a omezený. Zachovat source/staging/target isolation, no-clobber, cesty, identity, manifesty, journal/receipt, kontrolu souběhu a bezpečnou obnovu. Žádné automatické mazání, přepis existujících vydání nebo překódování. DSD zápis zůstává uzavřený dle alpha.16.
- Zachovat audio řetězec, Player funkčnost, Windows Player, Sokar Touch a další zařízení, žádná změna Seth Dashboardu. Responzivní změny pouze Control.
- Vývoj v dev přes GitHub a vlastní izolované prostředí asistenta; žádná práce na uživatelově PC, NAS nebo fyzických přehrávačích. Syntetická data pro testy zápisu/mazání. Uživatel sám nasazuje a prakticky testuje. Bez merge main, tagu, release či produkčního zásahu bez schválení.
- Instant jako výchozí režim podle [Trimenor](https://github.com/zafodtom/trimenor/blob/main/docs/ai-workspace/METHODOLOGY.md); pracovat po velkých celcích, bez opakovaného schvalování v odsouhlaseném rozsahu. Změny verze a CHANGELOG až při implementaci. Nezaměňovat schválený cíl, realizaci, CI a fyzickou akceptaci.

## 2. Výchozí evidence / Audit evidence

Uživatel oznámil nasazení alpha.16 a jeden skutečný úspěšný import alba. Dot ověřil Core/Control alpha.16, nikoli SHA nasazeného sestavení ani verzi jednotlivých Playerů. Zpráva obsahuje 115 konsolidovaných kontrolních skupin: 62 funkčních, 26 s výhradou, 7 chybných, 20 neověřených; 95 prakticky nebo částečně ověřených. Nejde o atomické automatizované testy. 20 nálezů, žádný P0 pozorován. Transport, vyhledávání bez diakritiky, testovací playlist a bezpečná blokace nepřipraveného importu ověřeny v GUI. Fyzický zvuk, reálné uložení metadat, finální import a mazání Dotem neověřeny; testovací playlist odstraněn a fronta obnovena podle zprávy. Screenshoty nebyly exportovány, důkazy jsou textové. Neúspěšná/čekající operace neprokazuje konkrétní serverovou příčinu.

| ID | Priorita / ověření | Pozorování a cílová oprava | Etapa |
|---|---|---|---|
| BUG-001 | P1 / jednou | Náhled po dvou 15s čekáních HTTP 504, později plán s 24 soubory a blokátory. Jednoznačný lifecycle, timeout/retry a výsledek; příčina neznámá. | E01,E02 |
| PERF-001 | P1 / reprodukováno | Vydání/skladby >13 s, globální hledání/tip >15 s, duplicity ~18 s, kontrola >30 s. Měřit server, DB, klient, NAS I/O, souběh Workeru. | E01 |
| UX-001 | P2 / reprodukováno | Externí hledání/náhled disabled, prázdný zdrojový dialog. Zobrazit konkrétní probíhající akci a konec. | E02 |
| BUG-002 | P2 / jednou | Studio detail vydání, hlavička undefined skladeb, tabulka 25. Správný počet nebo dočasný stav. | E04 |
| BUG-003 | P2 / reprodukováno | F5 resetuje Skladby na Alba, Studio detail na Interprety, filtr/řazení ztraceno. | E03 |
| CONS-001 | P2 / reprodukováno | Při výběru online Playeru krátké Offline před skutečným stavem. | E02 |
| CONS-002 | P2 / jednou | Import nejprve Worker nepovolený, poté dostupný. | E02 |
| BUG-004 | P2 / jednou | Modal alba doporučuje Získat údaje bez tlačítka. Přímá společná akce. | E04 |
| UX-002 | P2 / reprodukováno | Dvě karty/řádky CD1/CD2 nerozlišitelné, cesta oříznuta. Audit identity, lidské rozlišující údaje. | E04 |
| UX-003 | P2 / reprodukováno | Combobox Formát zprvu prázdný, později naplněn, výsledky stále čekají. | E01,E03 |
| UI-001 | P3 / jednou | Studio při 390 px tři sloupce, inspektor mimo obrazovku. | E07 |
| UI-002 | P3 / reprodukováno | Navigace při 390/768 px skrytá za horizontálním posuvem. | E07 |
| UX-004 | P2 / jednou | Originály otevírají detail hluboko pod plánem jiného alba; prázdné sekce pouze nadpis. | E05 |
| UX-005 | P3 / jednou | Výběr portrétu opakuje interpreta 18× podle skladeb. | E05 |
| DATA-001 | P2 / částečně | 25 skladeb, opakovaná čísla, prázdný disk, obal v Playeru ale ne ve Studiu. Tagy/identita vs prezentace neověřeny. | E04 |
| TEXT-001 | P3 / reprodukováno | Desetinné tečky, chybná pluralizace, raw duration/genre, počty bez jednotek. | E06 |
| UX-006 | P2 / jednou | Po vytvoření playlistu na chvíli vybrán starý seznam. | E06 |
| UX-007 | P3 / jednou | Návrat ze statistiky resetuje filtry; Esc z hledání vrací jinou obrazovku. | E03 |
| IMP-001 | P4 / návrh | Samostatný Výběr hudby má jen již dostupných 100 náhodných. Schváleno dočasně skrýt. | E06 |
| MISS-001 | P3 / částečně | Legacy import bez potvrzené identity složky blokuje i rozšířené mazání; schválen bezpečný nový re-check bez obcházení hranic. | E05 |

Další pozorování (diagnostické otázky, nikoli potvrzené vady): rozdíl žánrových součtů může být způsoben chybějícími tagy; některé délky 0; kumulovaný poslech může překročit délku skladby (seek); verze Playerů nehlášené. Prověřit v kontextu dotčených požadavků, neschvalovat nové funkce implicitně. Barevné režimy, všechny varianty příslušenství, CUE/LRC, reálný poskytovatel metadata apply, deep/DR, fyzická kvalita zvuku a všechny viewporty ve všech sekcích nebyly plně testovány.

## 3. E01 — Výkon Core, databáze a importu (6)

- E01-01: Optimalizovat SQL dotazy a indexy podle plánu a měření. Omezit opakované počítání, agregace a zbytečné enrichment; zachovat správné výsledky, filtrování, řazení, stránkování, revize a čerstvost po editaci/importu. SQLite ponechat.
- E01-02: Odstranit nadbytečné a souběžné požadavky GUI. Jeden aktivní polling na stejný zdroj, sdílení totožných čtení v rámci platných revizí, ignorování zastaralých odpovědí po přepnutí. Oddělit automatický a ruční náhled tak, aby nezpracovávaly stejný plán duplicitně.
- E01-03: Zjednodušit přípravu a provedení importu. Kandidáty hledat cíleně, dávkovat otisky, omezit opakovaný scandir/stat a úplné čtení. Pokud bezpečnostní kontrolu lze spojit s kopírováním/zápisem, odstranit nadbytečný průchod pouze při zachování důkazů shody, identity a obnovy. DR z tagu/cache, měřit chybějící jednou; změna metadat bez nového dekódování. Běžný preview bez úplného čtení audia.
- E01-04: Zachovat odezvu během analýz, importu, indexace a providerů. Zkrátit držení společných zámků bezpečnými snapshot/revize/revalidace kroky; běžná čtení a audio nepodmiňovat dlouhou operací, nezavádět další infrastrukturu.
- E01-05: Jednoznačné stavy timeoutu, chyby a pozdního výsledku; idempotentní retry podle identity návrhu/revize/voleb. Žádná dvojitá potvrzená operace, starý plán nesmí nahradit nový. Proxy timeout nezvyšovat bez diagnostiky.
- E01-06: Výkonnostní a regresní testy s ~25 000 syntetickými skladbami, baseline a srovnání po úpravách za stejných podmínek.

Read-only audit kódu na base: core/studio.py catalog počítá total a potom stránku ze stejného SQL; core/search.py více sekcí v jedné transakci; core/management.py quality/duplicates agregace; core/ingest.py candidates načítá vydání a porovnává otisky jednotlivými dotazy, preview a tick sdílí zámek; core/ingest_shared.py safe_path opakuje scandir; control/src/Import.tsx polling 3 s bez čekání na předchozí průchod, automatický i ruční POST preview. To jsou ověřená místa k profilování, ne doložené příčiny 504. Nepřidávat cache, vlákna ani služby bez prokázané potřeby.

Cíle (orientační, měřit; nikoli garance): přepnutí obrazovky ≤1 s, katalog ≤2 s, hledání, filtr a detail ≤1 s, další tip ≤2 s, náhled připraveného importu ≤2 s, kontrola knihovny/duplicity ≤3 s. Externí síť a audio analýza samostatně. Na NAS ověří uživatel.

## 4. E02 — Indikace práce, načítání a dostupnosti (8)

- E02-01: Rozlišit neznámý/loading, online/stav transportu, potvrzený offline, chybu komunikace. Worker: neznámá konfigurace, vypnuto, dostupný/nedostupný. Analogicky Core a providery.
- E02-02: Zachovat poslední potvrzený stav konkrétního zařízení během aktualizace; označit zastaralost při chybě, nepřenášet stav jiného zařízení, neblikat.
- E02-03: Krátké operace indikovat u akce (mírný debounce proti blikání), konkrétní název práce a výsledek, nikdy prázdný dialog bez vysvětlení.
- E02-04: Dlouhé operace viditelné ve stávajícím globálním stavovém prostoru, proklik na detail, skutečná fáze a soubor/počet. Procenta pouze z dostupných dat. Žádné falešné odhady.
- E02-05: Srozumitelná česká hlášení v kontextu akce; technický detail v diagnostice. Timeout/retry u dočasných chyb, globální pouze při výpadku Core.
- E02-06: Dočasná chyba po úspěšné obnově zmizí, závažná přetrvá do vyřešení. Krátká potvrzení, bez starých chyb.
- E02-07: Deaktivovat jen ovladače konfliktující s aktuální operací, chránit proti dvojkliku a změně nesprávného návrhu.
- E02-08: Povolit navigaci, Player a nezávislé úlohy v rámci bezpečných možností během čekání, analýz a importu.

## 5. E03 — Kontext, navigace a filtry (10)

- E03-01: Každá sekce vlastní kontext: Přehled poslední tip; Player zařízení, informační záložka, pozice fronty; Knihovna podsekce, hledání/filtr/řazení, list/karty a scroll; Studio interpret/album/vydání/skladba/záložka; Nástroje a podsekce; Import návrh/záložka; Playlist výběr; Historie rozsah/zařízení/filtr/řazení; Systém podsekce.
- E03-02: Běžné otevření modulu obnoví jeho poslední stav, cílený přechod z Playeru/katalogu/historie/hledání/diagnostiky otevře konkrétní entitu a má přednost.
- E03-03: F5 obnoví aktuální obrazovku, podsekci a bezpečně uložený výběr.
- E03-04: Nové otevření obnoví poslední sekci a základní kontext; přímý odkaz má přednost. Neuchovávat citlivé údaje ani přehrávat automaticky.
- E03-05: Správné browser back/forward a návrat z detailu bez resetu filtrů; stabilní odkazy na entitu.
- E03-06: Globální hledání jako dočasný pracovní prostor; Esc/zavření vrátí přesnou původní obrazovku, přidání do fronty zachová hledání, návrat z výsledku jej obnoví.
- E03-07: Jednotné filtry, viditelné aktivní hodnoty, individuální reset/reset všech, počty, řazení; oddělený stav načítání možností, žádné prázdné aktivní nabídky bez vysvětlení.
- E03-08: Obnovovat pozici dlouhého seznamu při nezměněném obsahu, srozumitelný fallback při změně dat.
- E03-09: Po smazání playlistu/změně katalogu/dokončení importu bezpečně otevřít nejbližší existující pohled, ne odkaz na odstraněnou úlohu.
- E03-10: Chránit rozpracované formuláře, zachovat autosave importu a detekci revizních konfliktů; neukládat nedokončené formuláře jako potvrzená data.

## 6. E04 — Knihovna, Studio a vícedisková alba (10)

- E04-01: Prověřit identity album/vydání/disk/skladba, původní tagy DISCNUMBER/TOTALDISCS, strukturu CD1/CD2 a ekvivalentní názvy, kolize a obal. Album jako dílo, vydání jako konkrétní edice, disk součást vydání.
- E04-02: Správné seskupení jednoznačných vícediskových vydání; při potvrzené příslušnosti metadata a struktury jedno vydání s více disky. Chybějící disk doplnit interně jen při spolehlivém důkazu, jinak zobrazit ke kontrole.
- E04-03: Karty i seznam vydání rozlišitelné bez hoveru: označení vydání, rok, počet disků/skladeb, formát, rozlišení, DR dle skutečných dat. Cesta v detailu/tooltipu. Neodvozovat Remaster/SACD pouze z formátu.
- E04-04: Seskupit skladby podle disku v seznamu alba/vydání/Knihovně/Studiu a příslušných pohledech, u neznámého disku jasný stav.
- E04-05: Deterministické pořadí disk/skladba při zobrazení a při přidání celého vydání do fronty; zachovat vybraný režim přehrávání.
- E04-06: Sdílený výběr obalu pro stejné vydání; správný fallback mezi albem a vydáním, žádný zástupný obrázek při dostupném skutečném obalu bez důvodu.
- E04-07: Opravit počty a souhrny (25 vs undefined), disky, délku, rok, formát, DR a jeho původ. Správná agregace, stáří a kontext.
- E04-08: Získat údaje přímo v informačním dialogu Playeru, Knihovny, Studia a importu pomocí existující společné encyklopedie/provider workflow; potvrzování identity a hodnot zůstává oddělené. Editace katalogu z Playeru/Knihovny přechodem do Studia, v importu jen v návrhu.
- E04-09: Nejednoznačné entity neslučovat automaticky. Žádný přepis FLAC; žádné automatické plošné sloučení existujících vydání bez důkazu nebo rozhodnutí vlastníka. Ověřit bezpečný dopad na historie/playlisty/fronty.
- E04-10: Konzistentní fallback pro chybějící/načítané údaje, nikdy literal undefined/null.

## 7. E05 — Import a správa originálů (10)

- E05-01: Tři oddělené oblasti Import alb (aktivní návrhy), Originály po importu (čekající rozhodnutí), Chybové/nedokončené úlohy; jasný prázdný stav. Detail originálů neotevírat pod plánem jiného alba.
- E05-02: Kompaktní Přehled alba s interpretem, rokem, počtem audio a doprovodných souborů, stavem a souhrnem; pokročilé kontroly rozbalit. Zachovat 5 záložek a volný pohyb, žádný povinný průvodce.
- E05-03: Jednoznačný stav přípravy/detekce/DR/naplánování, autosave, blokátory; konkrétní postup dalšího kroku.
- E05-04: Samostatný detail originálů s identitou složky a importovanými/neimportovanými soubory. Standardní odstranění, rozšířená force/folder a ponechat; celá složka samostatné potvrzení. Správa originálů není součástí aktuálního draftu.
- E05-05: Bezpečný nový re-check legacy importu bez staré ověřené identity složky. Explicitně vybrat a znovu ověřit přesnou existující vstupní složku a vazbu k dokončenému katalogovému importu, čerstvý snapshot/identity, explicitní potvrzení rozsahu. Starý záznam sám smí být pouze podnět k ověření, není povolením. Nedostatečné či rozporné důkazy, symlink/hardlink, záměna cesty nebo cíl mimo přesně vymezený _nove nadále blokují mazání. Bez automatického opakování starého pokusu, bez zásahu do cílového alba či jiných návrhů. Force obchází shodu importovaných originálů podle R01, nikdy hranice cesty/OS/identity.
- E05-06: Volba portrétu po unikátní prokazatelné entitě interpreta (album artist, track artist, hosté, kompilace, případně katalogizovaný skladatel u soundtracku). Neslučovat jen podle podobného jména; neztratit vazbu konkrétního snímku.
- E05-07: Seskupit blokátory stejné příčiny (např. 18 souborů čeká), detail položek dostupný. Blokátor znemožní import, upozornění neblokuje, informace bez zásahu.
- E05-08: Správně připravené album otevřít, zkontrolovat Přehled a potvrdit. Metadata/externí údaje/obaly volitelně upravit; zachovat aktuální čerstvý plán a explicitní potvrzení bez obcházení kontrol.
- E05-09: Zachovat bezpečnostní hranice alpha.14/16, source-staging-target, journaling, bezpečnou obnovu, ochranu souběhu, oddělené mazání, detail výsledků.
- E05-10: Po potvrzené publikaci odstranit úspěšný proces z aktivních; po rozhodnutí o originálech odstranit minimální pomocný stav. Žádný archiv úspěšných importů. Chyby/nedokončené procesy zůstanou obnovitelné.

## 8. E06 — Playlisty, terminologie a vizuální konzistence (10)

- E06-01: Po create zachovat stav ukládání a atomicky vybrat nový playlist podle vráceného ID, nikdy přechodně starý seznam.
- E06-02: Jednoznačná identita pro všechny playlistové mutace, revize a obnovení výběru; konzistentní kontextové nabídky, zachovat funkční životní cyklus.
- E06-03: Dočasně skrýt samostatnou obrazovku Výběr hudby v Knihovně; zachovat 100 náhodných v Playeru a Přehledu. Pokročilý/inteligentní výběr odložen.
- E06-04: Česká terminologie: Získat údaje, Upravit ve Studiu, Přidat do fronty, Přehrát jako další, Přehrát (zřetelné nahrazení fronty), Obnovit, Neřešit, Originály po importu; lokalizovat duration/genre.
- E06-05: Jednotné formátování českých čísel (22 566, 31,6 s), plurál (1 skladba, 3 skladby, 15 skladeb), m:ss skladba, h/min album, YYYY release/original year, kHz, bit, DR a jednotky souborů.
- E06-06: Skutečná nula vs neznámý údaj (—); neznámá délka není 0:00, známé nuly zůstanou.
- E06-07: Stejná ikona pro stejnou akci, zachovat 100 a palce, tooltip pro samostatné ikony; skutečné významy akcí a potvrzení.
- E06-08: Konzistentní FLAC/DSD/Hi-Res technické údaje a DR dle skutečných vlastností, ne implikace kvality/masteringu.
- E06-09: Statická záhlaví dlouhých seznamů, zarovnání, směr řazení, výběr, dlouhé názvy s plným detailem, kontextové nabídky, formuláře Uložit/Zrušit/obnovit původní hodnota a označení změny.
- E06-10: Zachovat současné barevné režimy a vizuální identitu; test dostupných režimů, jejich zachování a kontrast.

## 9. E07 — Responzivní rozhraní (9)

- E07-01: Zachovat desktopovou koncepci (≥1280, i 1024–1279 notebook); 1600+ desktop prioritní.
- E07-02: Pod 1024/tablet a na telefonu kompaktní přístupná navigace místo skrytých položek za horizontálním posuvem; viditelná aktuální sekce, přehrávač, hledání.
- E07-03: Mobilní Player: přehrávání, fronta, informace jako dostupné pohledy/záložky, obal, seek a hlavní ovládání; desktop současné panely.
- E07-04: Studio tři desktop sloupce, na menším notebooku sbalit strom/inspektor, na telefonu přepínat hlavní plochu a detail. Bez ztráty kontextu či neuložené editace.
- E07-05: Analogicky přizpůsobit složitý importní prostor.
- E07-06: Adaptivní katalog: název, interpret, obal prioritně, rok/délka/formát/hodnocení dále, DR/cesta/technické údaje dostupné v detailu. U složitých editačních tabulek lokální horizontální scroll přípustný.
- E07-07: Dialogy a formuláře dostupné na telefonu, přístupné ovladače a focus, bez rolování celým dokumentem do stran.
- E07-08: Test viewportů 390×844, 768×1024, 1024×768, 1280×720, 1366×768, 1600×900, 1920×1080; prioritně Player, Studio, Import, globální menu; desktop regrese, dostupné režimy. DOM/screenshot rozlišit od praktické akceptace.
- E07-09: Sokar Touch zůstává oddělený a neměněný; Seth Dashboard ani Windows Player neredesignovat. Žádná nová mobilní aplikace.

## 10. E08 — Regresní testy, CI a příprava NAS (9)

- E08-01: Zachovat existující a doplnit automatické testy dle matice RT níže (API timeouty/pozdní odpovědi, navigace, katalog, import, playlist, GUI).
- E08-02: Syntetický katalog ~25 000 skladeb v izolovaném prostředí, realistické více vydání, disky, různé tagy, DR, chybějící pole, playlisty/historie a přítomnost/absence Workeru. Bez kopie skutečné uživatelovy DB/media.
- E08-03: Měřit před/po na stejném datasetu a podmínkách: SQL/EXPLAIN, API, počet requestů, fáze náhledu, počet úplných čtení a I/O importu. Zaznamenat prostředí, opakování, latenci a omezení; nepředstírat NAS benchmark.
- E08-04: Test souběhu Workeru a běžné navigace, hledání, fronty, Playeru, bezpečnost a idempotence; skutečná audio kontinuita na NAS zůstává praktický test.
- E08-05: Zachovat datovou konzistenci a bezpečnostní hranice, regresní testy R01–R08, RPL-01–05, FLAC/DSD a DR, Windows/Osiris/Sokar kompatibilita bez změny audio řetězce.
- E08-06: Závěrečný audit každého ID E01-01–E08-09 včetně částečných a neověřených; aktualizovat specifikaci, roadmapu, rozhodnutí, CHANGELOG, akceptaci.
- E08-07: CI po větších funkčních celcích a na přesném výsledném commitu; Checks a relevantní Windows workflow (vyžádat při potřebě, uvést scope). Skutečné testy, počty, odkazy, žádná náhrada praktické akceptace.
- E08-08: Připravit NAS ZIP připnutý na výsledný ověřený SHA, sjednotit aplikační verze na alpha.17 při implementaci, upgrade/záloha/rollback se zachováním .env, Compose, DB, IPC, ACL a knihovny dle alpha.16. Žádné nasazení asistentem, žádná merge/release.
- E08-09: Připravit cílený retest Dotem původních 20 nálezů s porovnáním alpha.16/17, skutečným pokrytím a novými regresemi. Destruktivní testy jen na syntetických datech, uživatel samostatně provede NAS akceptaci.

## 11. Akceptační matice / Acceptance and regression

| RT | Funkční kritérium | Nálezy |
|---|---|---|
| RT-01 | Pomalý/zpožděný náhled, 504 a retry: jediný relevantní výsledek, žádná duplicitní potvrzená akce, stale odpověď ignorována, blokátory zachovány. | BUG-001,UX-001 |
| RT-02 | ~25k katalog, identické před/po měření, Worker idle/active, catalog/quality/duplicates/tip/search; facety dostupné nebo loading; žádný nekonečný loading. | PERF-001,UX-003 |
| RT-03 | F5, přímý odkaz, back/forward, Player→Studio, návrat z detailu/statistik/ESC, uložený filtr/scroll a vybraný Player; neuložený edit chráněn. | BUG-003,UX-007 |
| RT-04 | Zpožděný heartbeat/konfigurace, nikdy falešné Offline/nepovolený; skutečný offline oddělen. | CONS-001,CONS-002 |
| RT-05 | 25 skladeb, 2 CD, opakované tracknumber, chybějící disk a obal, různé edice; správná hlavička, pořadí a fallback; nejednoznačné neslučovat. | BUG-002,DATA-001,UX-002 |
| RT-06 | Prázdný článek: přímá existující společná akce Získat údaje, zpoždění/loading, offline, pouze explicitní převzetí. | BUG-004 |
| RT-07 | Oddělený detail originálů, prázdné stavy; legacy opětovná kontrola syntetického zdroje, záměna identity, symlink/hardlink, cíl, souběh, force/folder/keep, partial/restart. | UX-004,MISS-001 |
| RT-08 | 18 skladeb jednoho interpreta, hosté, různá jména/identity; deduplikace bezpečná, správná vazba snímku. | UX-005 |
| RT-09 | Formát 0/1/2/5, desetinné čárky, rok-only, časy, DR, unknown a české důvody kontroly. | TEXT-001 |
| RT-10 | Create při existujícím playlistu, atomický výběr nového ID, žádná akce na špatném seznamu, F5. | UX-006 |
| RT-11 | Screenshot/DOM 390–1920, mobilní menu, Player, panel Studio/import, dialogy, desktop a témata bez regresí. | UI-001,UI-002 |
| RT-12 | RPL: Stop délka, loading fronta —, přenos varuje o nahrazení, výsledky rozlišitelné, seek, transport, 100 funkční v Playeru/Přehledu. Výběr hudby skryt. | IMP-001,alpha.15 |
| RT-13 | Nepřipravený návrh má seskupené blokátory, potvrzení disabled; připravený explicitně potvrzen, no-clobber, audio payload shoda, odlišná správa originálů a idempotentní obnova. | BUG-001,UX-004,alpha.16 |
| RT-14 | Izolovaný playlist create/add/queue copy/rename/order/reload/remove pouze vlastní. | UX-006 |

## 12. Pořadí realizace a evidence / Handoff

1. Ověřit dev a baseline, přečíst AGENTS/README/ARCHITECTURE/DECISIONS/ROADMAP/HARDWARE a Trimenor; zavést měření (E01/E08).
2. Vyřešit změřené příčiny Core/API/Worker, následně společné lifecycle a stavový model E01/E02.
3. Navigace E03; poté E04 data a GUI, E05 import, E06 playlisty/formátování. E07 responzivita bez zásadního redesignu.
4. E08 cross-module regression, build/actions, závěrečný audit, přesný ZIP a předání. Nezastavovat mezi schválenými celky, pokud lze pokračovat bezpečně.
5. Uživatel nasadí, Dot/uživatel ověří 20 nálezů a vybrané neprovedené scénáře. Jakákoli praktická akceptace, main, tag a release jsou samostatné rozhodnutí.

Všechny E01–E08: [evidence po jednotlivých ID / implementation audit](ALPHA17_RESULTS.md). Jedna úspěšná praktická importní operace alpha.16 od vlastníka nemění ostatní neověřené AC-01–20. Při vývoji doplňovat skutečné důkazy (SHA, test, výsledek a zbývající omezení) do této sekce a [akceptace](ACCEPTANCE_0.7-0.9.md).

English summary: approved 72 requirements in eight implementation batches. Measure before optimizing; preserve SQLite and existing audio, catalog and Worker safety contracts. Fix state/navigation, release/disc display and identity diagnostics, independent source disposal, playlist selection and Czech formatting. Responsive Control only. Synthetic regression and benchmark, exact-head CI and NAS archive; no local machine/NAS operations or release by assistant. Owner controls deployment and physical acceptance.
