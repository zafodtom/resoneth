# Alpha.9 – Unified Experience (2026-12-23)
Schválený cíl vlastníka, nikoli implementace nebo PASS. Navazuje na S01–S09 a má přednost při rozporu v rozsahu GUI. Web only. Zachovat funkční alpha.8, API, identity, data, audio, fronty, read-only media, validaci, licence a limity poskytovatelů. Žádné placené API, AI, deploy ani merge. Níže konsolidace dostupné evidence revize; přesné číslování dílčích bodů tam, kde není dostupné, není rekonstruováno jako historický fakt.

## V01 Globální rámec
Společná navigace Přehled / Player / Knihovna / Studio / Nástroje / Playlisty / Historie / Systém. Vlastní kompaktní výběr cílového přehrávače, jednotné SVG ikony play/pause/stop/offline bez textu stavu. Zachovat hybridní klientský cíl a jednorázovou výjimku; správa nezávislá na cíli. Žádný miniplayer nyní.

## V02 Přehled
Pevný dashboard, karty přehrávačů, rychlé ovládání, objevování a náhodný tip na album, souhrny knihovny a dostupných dat. Technické údaje přesunout do příslušných nástrojů/systému. Nejprve vykreslit kostru, nezávisle načítat panely, izolovat chyby; polling nesmí měnit tip ani blokovat stránku.

## V03 Player
Zachovat funkční transport, frontu, posuvník, shuffle, transfer a kontextové akce. Odstranit technický balast. V03-04 samostatná ikonová akce fronty vedle transportu dle existujícího kontraktu; ověřit přesný význam v dosavadní implementaci, nehádat. V03-06 a sledování aktuální skladby nejprve ověřit, neduplikovat. Zachovat ochranu aktuální položky, revize, obnovu a chování při výpadku. 

## V04 Knihovna
Poslechový katalog, nikoli editor. Interpreti/alba/skladby/žánry, rychlé hledání, řazení bez diakritiky, abeceda, pevné hlavičky, přehledné dlaždice a tabulky, průběžné načítání. Společné akce Přidat / Přehrát jako další / Vyčistit a přidat; správný rozsah entity a cílový player. Přechod do Studia na stejnou entitu. Jedno běžné album bez nuceného výběru vydání, více vydání zachovat.

## V05 Studio
Strom vlevo, centrální pracovní plocha, kontextový inspektor vpravo. Přímá editace interpreta/alba/skladby, interní hodnoty před zdrojovými, bezpečná validace a revize; neobcházet preview digest. Encyklopedie oddělená od zdrojů. V05-09 standardní tlačítka 32–36 px; V05-10 kompaktní hlavička cca 150–180 px; V05-11 SVG 16–20 px; V05-12 maximalizovat tabulku; V05-13 odstranit duplicitní údaje inspektoru; V05-14 pevná hlavička stromu s hledáním/abecedou; V05-15 jasně označit vybranou skladbu v inspektoru. Zachovat výběr, scroll a filtry. Nezavádět nový Undo engine nebo migraci bez ověření rozsahu.

## V06 Externí informace
V06-01–08: jedna akce získání informací, průběh, identita pouze při potřebě, bezpečné porovnání, společná encyklopedie, obaly, technické informace odděleně, minimum kroků. V06-09 modal automaticky hledá s předvyplněným editovatelným dotazem; kandidáti s obalem a základními údaji, slučovat poskytovatele pouze při spolehlivé shodě, ruční výběr zdroje volitelný, potvrzenou identitu nepoptávat znovu, nenutit edici. V06-10 tentýž modal přejde na porovnání stávající/externí hodnoty po polích; klikací volba, výchozí jen chybějící, existující chráněny, hromadná volba, nenápadný původ. V06-11 cca 1000–1200 px, max 95 % šířky a 90 % výšky, pevná hlavička/patička, scroll obsahu, ztmavení pozadí, Escape zruší nepotvrzené, obnovit pouze dotčená data. V06-12 univerzální dialog interpret/album/skladba, zachovat kontext Studia. Zachovat potvrzené/odmítnuté ID, kandidáty po potvrzení, provenance, expiraci, licence, rate limits, částečné chyby. MusicBrainz volitelný default off, Discogs/iTunes/TheAudioDB dle existujícího kontraktu. Inspirace Stash pouze interakční princip, nikoli obsah či kopie UI.

## V07 Nástroje
V07-01 karty Indexace, Kontrola knihovny, Duplicity, Dynamický rozsah, Doplnění informací, Správa žánrů. V07-02 skupiny problémů podle typu/interpreta/alba, hledání/filtry, přímý odkaz do Studia; ověřit podezření na falešné duplicity čísel u multidisků. V07-03 samostatná indexace, průběh a počty, pokročilé údaje/historie sbalené, stav úlohy i mimo stránku. V07-04 budoucí dávkové doplnění: náhled rozsahu, pozadí, limity, nejednoznačnosti ke kontrole; nyní organizovat existující engine, nebudovat nový. V07-05 Studio objektové, Nástroje úkolové, Systém provozní.

## V08 Playlisty
V08-01 dva panely, seznam s hledáním a obsah bez inspektoru. V08-02 dialog vytvoření/editace, název, volitelný popis, obal, přejmenování, duplikace, smazání s potvrzením. V08-03 místní mozaika obalů/default ikona/vlastní obal podle dostupné funkcionality. V08-04 přidávání z entity, multi-select, fronty a historie (bez redesignu historie), výběr cíle, výchozí ochrana před duplicitami, uložit frontu do nového/existujícího playlistu. V08-05 drag reorder, multiselect, odstranění, uložit pořadí, dočasné řazení není změna pořadí bez explicitní akce. V08-06 Play a Random nahradí frontu a spustí, přidat/next používají společné akce, globální cíl, playlist nezávislý na frontě. V08-07 oblíbené z binárního hodnocení skladeb. V08-08 žádné smart playlisty ani jejich model/UI, M3U později. Audit existujícího API; minimální potřebné rozšíření pouze v rámci schváleného UX.

## V09 Historie – odloženo
Zachovat současnou historii a statistiky. Schválený budoucí koncept: V09-01 dvě stránky; V09-02 chronologická tabulka po dnech, čas/skladba/interpret/album/player/doba/progress/akce; V09-03 default 7 dní, časové a player filtry, hledání, dokončeno/část/skip; V09-04 společné kontextové akce; V09-05 souhrny a grafy aktivity, top interpreti/alba/žánry/playery; V09-06 týden/měsíc/rok/vše; V09-07 skutečný poslech, pauza stejná relace, transfer jen při spolehlivé vazbě, výpadek neúplný, krátké události nepočítat automaticky jako plný poslech; V09-08 nezávislé načítání, serverové agregace a paging. Celé až s inteligentním a AI výběrem hudby.

## V10 Systém
Pouze reorganizace existujících funkcí: zařízení a jejich stav/nastavení, externí služby a bezpečně maskované klíče, diagnostika komunikace, dostupné aktualizace a systémové údaje. Tabulka volání čas/služba/operace/HTTP/výsledek/odezva/čekání/hlavičky; žádné secrets, jasné časové jednotky. Oddělit provozní údaje od Playeru/Studia. Žádná nová infrastruktura, zálohovací engine či vzdálená správa nad rámec existujícího.

## V11 Sjednocení a výkon
V11-01 jednotný vizuální systém; V11-02 odloženo, zachovat současné light/dark; V11-03 standardní ovládací prvky; V11-04 SVG ikony; V11-05 společné tabulky/seznamy; V11-06 dialogy; V11-07 efektivní plocha; V11-08 nezávislé načítání; V11-09 optimalizace komunikace, deduplikace požadavků, omezení pollingu, stale-response guards; V11-10 zachování kontextu; V11-11 pouze web. Žádný redesign Windows/Sokar, žádné smart/AI funkce. Samostatný backlog: screensaver pouze popis (respektovat povinnou atribuci), Windows random dialog a auto-update installer, Osiris long press s potvrzením; nepatří automaticky do alpha.9.

## E00–E06 – schválený celek
Pracovní mapování etap pro implementaci (ověřit proti dostupné starší evidenci): E00 audit aktuálního dev, komponent/API, baseline CI a regresí; E01 společný rámec, komponenty a Přehled; E02 Player a Knihovna; E03 Studio a externí modal; E04 Nástroje, Playlisty a organizace Systému; E05 výkon, integrace a zachování kontextu; E06 regresní testy, CZ/EN, dokumentace, verze alpha.9, commit a CI. Historii zachovat. Preferovat refaktor a reuse, ne plošný přepis. Maximální souvislá práce, bez potvrzení každé podetapy; zastavit při skutečné blokaci nebo nutnosti změnit rozsah. Praktická akceptace a rc.1 až následně.

## Akceptace (vše nové NEPROVEDENO)
AC-V01: navigace, stavové ikony a cílení dvou klientů bez nechtěného přepnutí.
AC-V02: kostra ihned, pomalý/chybující panel neblokuje ostatní, tip stabilní.
AC-V03: Play/Pause/Stop/Next/Previous/seek, queue follow, shuffle, transfer, offline a restart bez regresí.
AC-V04: velký katalog, diakritika, sort, filtry, tři akce fronty, multidisk a kompilace.
AC-V05: kompaktní hlavička, strom, inspektor, správná entita, editace a konflikt, zachování kontextu.
AC-V06: potvrzená i neznámá identita, nejednoznačnost, výpadek provideru, MB off, výběr polí, cancel bez zápisu, zachování ručních hodnot a původu.
AC-V07: indexace a navigace z problémů, multidisk bez falešné duplicity, žádné mazání, běh úlohy mimo stránku.
AC-V08: vytvořit/editovat, uložit frontu, pořadí a duplicity, správný player, oblíbené, žádný smart model.
AC-V09: původní historie/statistiky funkční beze změny.
AC-V10: existující systémové funkce dostupné, maskování klíčů, diagnostika bez úniku.
AC-V11: jednotné prvky, obě současná témata, CZ/EN, desktop/responzivita, žádný stale overwrite, nezávislé load/error stavy; změřit před/po na NAS bez vymyšlených čísel.
AC-E06: CI, datové a API regrese, zachování UUID, front a read-only souborů; praktické testy zvlášť. Žádné automatické PASS.

## Vizuální archiv
Zachovat existující [S01 rev.2](ui-next/S01-rev2.png) a [S02](ui-next/S02.png). Nové chatové V01–V11 makety a screenshoty praktické revize nejsou v tomto zápisu dostupné jako ověřené přenositelné soubory; nepředstírat archivaci. Text výše zachycuje dostupné požadavky, nikoli pixelově přesné makety. Ukázková data nejsou reálná evidence. Nevkládat soukromé screenshoty knihovny do public repo.

English summary: approved web-only consolidation of existing functionality, compact consistent components, progressive independent loading, shared playback targeting, object-first Studio and two-step external metadata modal, task-oriented tools and playlists. Keep existing history, themes, audio and client contracts. Smart/AI features and infrastructure expansion deferred. No implementation or acceptance claimed.
