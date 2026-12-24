# Resoneth 0.9.0-alpha.11 · Data & Experience Refinement

Schváleno pro dev 24. 12. 2026. Čísla FIX v tomto soupisu konkretizují dohodnutý rozsah. Stav dokládá [akceptace](ACCEPTANCE_0.7-0.9.md). Kód, CI a fyzické ověření jsou samostatné kroky.

## E00 · Audit dev 18a0a42

Checks 51467322430 prošly. Zachovat šest změn po alpha.10 včetně startu Sokaru. Store a backup kontrolují v5. tracks a catalog obsahují projekci, sources.original a edits hodnoty navíc. project obnovuje přepisy. Identita alba vychází z názvu a interpreta, vydání ze složky. Scan po dávkách používá otisk, přesun vyžaduje jednoznačnost. Složky s delším názvem CD se nerozpoznají. Přehled má vlastní revize a poslední úspěšný výsledek.

Encyclopedia vrací více zdrojů, vybraná fakta a cache odděleně. Token pro výběr faktů je omezen na Discogs. Studio a Workspace rozdělují editaci, validace odmítá prázdný řetězec. Management omezuje výpis na 100, u duplicit i 500 řádků. Studio sdílí tabulku historie s katalogem. FTS5 hledá skladby. Web používá i srdce, Touch a WPF již rozlišují palce. Zachovat API v1, MPD, GPIO, Windows audio a čtení ze Seth. Fyzické klienty audit zdrojů neověřuje.

## E01 · Katalog / Catalog

ARCH-01–10. Jedna aktuální hodnota na entitu, pole a jazyk. Uchovat původ, identifikátor zdroje, licenci a příznak ruční změny včetně vymazání. Soubory zůstávají pouze pro čtení. Potvrzený import vyžaduje náhled a výběr polí, prázdný výsledek nic nemaže. Životopis se sdílí podle identity. Přenos údajů od skladby nebo alba k osobě vyžaduje ověřený cíl. Bez AI.

ARCH-11–17. Katalog podle obalu, ALBUMARTIST, při absenci společný interpret nebo bezpečný kontext složky. Skladatel má samostatnou roli. Lidé i skupiny mohou mít více rolí a aliasy. Odlišit jmenovce, umožnit procházení podle skladatele, dirigenta, orchestru a dalších rolí. Díla odložena. Záloha před migrací, kontrola integrity a vazeb, zachovat UUID a uživatelská data.

## Audit implementace · 24. 12. 2026

**73 implementováno · 8 částečně · 0 bez implementace.** Zaškrtnutí značí přítomnost řešení v kódu. Nezaškrtnuté body uvádějí omezení. Ověření na NAS a fyzických klientech je samostatné. Číslování vychází z konsolidace E00 v tomto dokumentu. ARCH-01–17 se do součtu FIX nezapočítávají.

| Rozsah | Hlavní podklady pro kontrolu |
|---|---|
| FIX-01–04 | core/studio.py, control/src/Workspace.tsx, SourcePanel.tsx, tests/test_alpha11.py, tests/studio_browser.py |
| FIX-05–13 | core/catalog.py, library.py, main.py, edition_evidence.py, review.py, tests/test_alpha11.py |
| FIX-14–23 | core/encyclopedia.py, selection.py, discovery.py, control/src/Article.tsx, docs/EXTERNAL_SERVICES.md, tests/test_studio.py |
| FIX-24–27 | control/src/Studio.tsx, Workspace.tsx, Management.tsx, tests/studio_browser.py |
| FIX-28–39 | core/review.py, control/src/Management.tsx, Workspace.tsx, tests/test_alpha11.py, tests/studio_browser.py |
| FIX-40–47 | core/identity.py, review.py, control/src/Management.tsx, tests/test_alpha11.py |
| FIX-48–58 | core/studio.py, control/src/Studio.tsx, Playlists.tsx, touch.css, PlayerWindow.xaml.cs |
| FIX-59–69 | core/search.py, main.py, control/src/Find.tsx, main.tsx, Studio.tsx, tests/test_alpha11.py |
| FIX-70–81 | control/src/Playback.tsx, Article.tsx, style.css, tests/studio_browser.py, tests/test_transfer.py |

Praktické meze. Mozaiky doplní prázdné dlaždice, pokud nestačí reálné obaly. Výběr ze složek využívá názvy, nikoli rozpoznávání obsahu snímku. Dávka Studia má limit 200 skladeb. Seznam nálezů se načítá po 25 a rozhodnutí o duplicitách se vždy týká celé skupiny. Hledání obnoví dotaz a posun při návratu v otevřené aplikaci. Přihlášení nebo obnovení stránky tento stav neuchovává.

## Závazné scénáře / Required outcomes

### E02–E04 · Opravy alpha.10

- [x] FIX-01 · Mozaika preferuje skutečné obaly různých alb a doplní chybějící dlaždice.
- [x] FIX-02 · Strom má jednotný krok 14–16 px a zarovnané šipky.
- [x] FIX-03 · Nepovinný údaj lze uložit prázdný i po opětovné indexaci.
- [x] FIX-04 · U iTunes a dalších zdrojů lze vybrat podporované popisné údaje.

### E02 · Indexace / Indexing

- [x] FIX-05 · Rozpoznat DISCNUMBER, DISCTOTAL, TOTALDISCS i delší názvy složek s CD.
- [ ] FIX-06 · Oddělit album, vydání a disk bez slučování rozdílných edic. **Částečně.** Rozlišení funguje pro oddělené složky a rozpoznané disky. Různé edice se stejnou složkou a názvem nelze spolehlivě oddělit pouze podle tagu edice.
- [ ] FIX-07 · Plná i opakovaná indexace zachová identitu, vazby a úpravy. **Částečně.** Opakované čtení i jednoznačné přesuny jsou ošetřené. Původně oddělená anotovaná CD se záměrně nesloučí automaticky. Chybí řízené sloučení jejich konfliktů.
- [x] FIX-08 · Zobrazit disky s počty a časy, ověřit 12 + 6 skladeb.
- [x] FIX-09 · Obal ruční, vložený, standardní, pojmenovaný, nadřazený, sousední disk či Covers. Vyřadit zadní strany.
- [x] FIX-10 · Řadit disk a číslo i při přidání do fronty.
- [x] FIX-11 · Párovat položky vydání s ohledem na disk.
- [x] FIX-12 · Regrese více disků, různých edic a opakovaného průchodu.
- [x] FIX-13 · Diagnostika počtů, mezer, kolizí, délky a zdroje obalu.

### E03 · Encyklopedie / Knowledge

- [ ] FIX-14 · Inspektor a čtenář zobrazí stejné aktuální hodnoty. **Částečně.** Čtečka a formulář používají společné záznamy. Čtečka může kombinovat dostupné jazykové varianty, formulář upravuje jednotlivý jazyk.
- [x] FIX-15 · Prověřit rozsah Discogs, iTunes, TheAudioDB, MB, Wikipedie, Wikidat a LRCLIB.
- [x] FIX-16 · Každý údaj má určitý cíl od interpreta po skladbu.
- [x] FIX-17 · Omezit duplicitní opis katalogu a seznamu skladeb.
- [ ] FIX-18 · Sjednotit kredity, členy, žánry a data. **Částečně.** Názvy polí, osoby a role se sjednocují. Volné texty kreditů a členů se neproměňují automaticky ve vazby na konkrétní osobu a formáty dat zdrojů se liší.
- [x] FIX-19 · Sdílet fotografii interpreta se zdrojem.
- [ ] FIX-20 · Rozlišit nepodporované, chybějící, nabízené a uložené údaje. **Částečně.** Porovnání je úplné v dialogu Discogs, iTunes a TheAudioDB pro deklarovaná pole. Ostatní zdroje poskytují jen dostupné návrhy a stav služby.
- [x] FIX-21 · Čas nad hodinu v h:mm:ss, neznámý disk bez nuly.
- [ ] FIX-22 · Editace a smazání importu s původem, ochrana před starým náhledem. **Částečně.** Aktuální dialogy hlídají revize a zachovávají dostupnou atribuci. Staré údaje bez uloženého původu nelze zpětně doložit. Starší klient bez stamp používá režim revize celého ručního záznamu.
- [x] FIX-23 · Otestovat výběr, návrat, restart a čtení offline.

### E04 · Studio

- [x] FIX-24 · Odstranit samostatný tabulkový editor a jeho odkazy.
- [x] FIX-25 · Přenést hromadné změny s náhledem do Studia.
- [x] FIX-26 · Umožnit globální výběr skladeb napříč alby.
- [x] FIX-27 · Po převodu funkcí odstranit duplicitní implementaci.

### E05 · Kontrola / Review

- [x] FIX-28 · Zobrazit všechny nálezy stránkovaně.
- [x] FIX-29 · Oddělit chyby, varování a doporučení.
- [x] FIX-30 · Seskupit podle příčiny a vydání.
- [x] FIX-31 · Ukázat aktuální hodnotu, důvod a další krok.
- [x] FIX-32 · Otevřít konkrétní album a skladbu ve Studiu.
- [x] FIX-33 · Zvýraznit dotčený údaj.
- [x] FIX-34 · Přejít na předchozí a další nález.
- [x] FIX-35 · Vrátit se k filtrům a pozici.
- [x] FIX-36 · Bezpečně znovu načíst technické parametry.
- [x] FIX-37 · Nabídnout opravu metadat, obalu a hromadné změny.
- [x] FIX-38 · Po uložení přepočítat stav.
- [x] FIX-39 · Propojit kontrolu s duplicitami.

### E05 · Duplicity / Duplicates

- [x] FIX-40 · Prověřit způsob výpočtu otisku.
- [x] FIX-41 · Porovnávat celé skupiny.
- [ ] FIX-42 · Rozlišit kompilace, edice, podezřelé shody a kolize. **Částečně.** Typ shody se odhaduje z vydání, číslování, příznaku kompilace a technických parametrů. Chybí spolehlivé rozlišení různých masteringů stejné hudby bez shodného otisku.
- [x] FIX-43 · Porovnat cesty, DR a technickou kvalitu.
- [x] FIX-44 · Uložit rozhodnutí V pořádku – ponechat.
- [x] FIX-45 · Podporovat hromadné rozhodnutí.
- [x] FIX-46 · Filtrovat čekající, přijaté a změněné a umožnit návrat.
- [x] FIX-47 · Při změně členství nebo obsahu vyžádat revizi. Nic automaticky nemazat.

### E06 · Poslech / Listening

- [x] FIX-48 · Kompaktní historie po místních dnech.
- [x] FIX-49 · Filtr období.
- [x] FIX-50 · Filtr přehrávače.
- [x] FIX-51 · Hodnocení a důvod ukončení.
- [x] FIX-52 · Textové hledání místo abecedy.
- [x] FIX-53 · Graficky zobrazit poslechnutou část.
- [x] FIX-54 · Sdílené hodnocení skladby, zelený a červený palec.
- [x] FIX-55 · Přesunout oblíbené pod Playlisty.
- [x] FIX-56 · Živý seznam oblíbených na místě.
- [x] FIX-57 · Živý seznam negativně hodnocených a zachovaný filtr knihovny.
- [x] FIX-58 · Sjednotit symboly Web, Touch a Hermiod.

### E07 · Vyhledávání / Search

- [x] FIX-59 · Lupa ze všech sekcí.
- [x] FIX-60 · Jeden dotaz na jedné stránce Knihovny.
- [x] FIX-61 · Samostatné oddíly interpretů, alb a skladeb.
- [x] FIX-62 · Osoby, skladatelé, žánry a playlisty.
- [x] FIX-63 · Řazení přesná shoda, začátek, část, alias a souvislost.
- [x] FIX-64 · Ignorovat velikost písmen i diakritiku.
- [x] FIX-65 · Živé hledání se zpožděním bez přepsání novější odpovědi.
- [x] FIX-66 · Omezený náhled a zobrazit vše.
- [x] FIX-67 · Detail, fronta a přidání do playlistu.
- [x] FIX-68 · Obnova dotazu a pozice, nezávislé filtry, lokální index.
- [x] FIX-69 · Ctrl+K, šipky, Escape.

### E08 · Přehrávač / Player

- [x] FIX-70 · Zvětšit obal.
- [x] FIX-71 · Stav vedle parametrů zvuku.
- [x] FIX-72 · Uložit frontu v záhlaví.
- [x] FIX-73 · 100 náhodných v záhlaví fronty.
- [x] FIX-74 · Přesun jednou ikonou a volbou cíle se zachováním pozice.
- [x] FIX-75 · Získat informace u nadpisu.
- [x] FIX-76 · Otevřít příslušný objekt ve Studiu.
- [x] FIX-77 · Omezit nadbytečný blok zdrojů, zachovat atribuci.
- [x] FIX-78 · Uspořádat informace a související alba.
- [ ] FIX-79 · Sjednotit velikosti ovladačů a nápovědy. **Částečně.** Záhlaví a hlavní akce mají sladěné rozměry a nápovědy. Tlačítka v kontextových dialozích a tabulkách stále používají více velikostí.
- [x] FIX-80 · Stabilní rozvržení a samostatný posuv fronty a informací.
- [x] FIX-81 · Sdílená kontextová encyklopedie.

## E09–E10 · Ověření / Verification

AC01 záloha a přechod z v5, AC02 čistá instalace a opakovaná indexace, AC03 role a stejný životopis, AC04 dvě edice a dvě CD, AC05 obaly a mezery, AC06 ruční změna i vymazání, AC07 import a offline čtení, AC08 Studio a dávka, AC09 návrat z kontroly, AC10 potvrzení a změna duplicity, AC11 historie a palce, AC12 živé playlisty, AC13 hledání a navigace, AC14 Player a fronta, AC15 Sokar, Osiris, Hermiod a Seth, AC16 Přehled na 25 tisících skladeb, regrese a CI. U každé kontroly doložit výsledek nebo uvést neověřeno.

English summary. E00 records the baseline. E01 protects identities and current values. E02–E05 cover reindexing, shared facts, editing and actionable checks. E06–E08 unify playback history, search and controls. E09 preserves client contracts. E10 verifies upgrades, clean installs, playback and performance. No paid calls, AI, deployment, merge, tag or release.
