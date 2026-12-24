# Resoneth 0.9.0-alpha.11 · Data & Experience Refinement

Schváleno pro dev 24. 12. 2026. Čísla FIX v tomto soupisu konkretizují dohodnutý rozsah. Stav dokládá [akceptace](ACCEPTANCE_0.7-0.9.md). Kód, CI a fyzické ověření jsou samostatné kroky.

## E00 · Audit dev 18a0a42

Checks 51467322430 prošly. Zachovat šest změn po alpha.10 včetně startu Sokaru. Store a backup kontrolují v5. tracks a catalog obsahují projekci, sources.original a edits hodnoty navíc. project obnovuje přepisy. Identita alba vychází z názvu a interpreta, vydání ze složky. Scan po dávkách používá otisk, přesun vyžaduje jednoznačnost. Složky s delším názvem CD se nerozpoznají. Přehled má vlastní revize a poslední úspěšný výsledek.

Encyclopedia vrací více zdrojů, vybraná fakta a cache odděleně. Token pro výběr faktů je omezen na Discogs. Studio a Workspace rozdělují editaci, validace odmítá prázdný řetězec. Management omezuje výpis na 100, u duplicit i 500 řádků. Studio sdílí tabulku historie s katalogem. FTS5 hledá skladby. Web používá i srdce, Touch a WPF již rozlišují palce. Zachovat API v1, MPD, GPIO, Windows audio a čtení ze Seth. Fyzické klienty audit zdrojů neověřuje.

## E01 · Katalog / Catalog

ARCH-01–10. Jedna aktuální hodnota na entitu, pole a jazyk. Uchovat původ, identifikátor zdroje, licenci a příznak ruční změny včetně vymazání. Soubory zůstávají pouze pro čtení. Potvrzený import vyžaduje náhled a výběr polí, prázdný výsledek nic nemaže. Životopis se sdílí podle identity. Přenos údajů od skladby nebo alba k osobě vyžaduje ověřený cíl. Bez AI.

ARCH-11–17. Katalog podle obalu, ALBUMARTIST, při absenci společný interpret nebo bezpečný kontext složky. Skladatel má samostatnou roli. Lidé i skupiny mohou mít více rolí a aliasy. Odlišit jmenovce, umožnit procházení podle skladatele, dirigenta, orchestru a dalších rolí. Díla odložena. Záloha před migrací, kontrola integrity a vazeb, zachovat UUID a uživatelská data.

## Závazné scénáře / Required outcomes

### E02–E04 · Opravy alpha.10

- FIX-01 · Mozaika preferuje skutečné obaly různých alb a doplní chybějící dlaždice.
- FIX-02 · Strom má jednotný krok 14–16 px a zarovnané šipky.
- FIX-03 · Nepovinný údaj lze uložit prázdný i po opětovné indexaci.
- FIX-04 · U iTunes a dalších zdrojů lze vybrat podporované popisné údaje.

### E02 · Indexace / Indexing

- FIX-05 · Rozpoznat DISCNUMBER, DISCTOTAL, TOTALDISCS i delší názvy složek s CD.
- FIX-06 · Oddělit album, vydání a disk bez slučování rozdílných edic.
- FIX-07 · Plná i opakovaná indexace zachová identitu, vazby a úpravy.
- FIX-08 · Zobrazit disky s počty a časy, ověřit 12 + 6 skladeb.
- FIX-09 · Obal ruční, vložený, standardní, pojmenovaný, nadřazený, sousední disk či Covers. Vyřadit zadní strany.
- FIX-10 · Řadit disk a číslo i při přidání do fronty.
- FIX-11 · Párovat položky vydání s ohledem na disk.
- FIX-12 · Regrese více disků, různých edic a opakovaného průchodu.
- FIX-13 · Diagnostika počtů, mezer, kolizí, délky a zdroje obalu.

### E03 · Encyklopedie / Knowledge

- FIX-14 · Inspektor a čtenář zobrazí stejné aktuální hodnoty.
- FIX-15 · Prověřit rozsah Discogs, iTunes, TheAudioDB, MB, Wikipedie, Wikidat a LRCLIB.
- FIX-16 · Každý údaj má určitý cíl od interpreta po skladbu.
- FIX-17 · Omezit duplicitní opis katalogu a seznamu skladeb.
- FIX-18 · Sjednotit kredity, členy, žánry a data.
- FIX-19 · Sdílet fotografii interpreta se zdrojem.
- FIX-20 · Rozlišit nepodporované, chybějící, nabízené a uložené údaje.
- FIX-21 · Čas nad hodinu v h:mm:ss, neznámý disk bez nuly.
- FIX-22 · Editace a smazání importu s původem, ochrana před starým náhledem.
- FIX-23 · Otestovat výběr, návrat, restart a čtení offline.

### E04 · Studio

- FIX-24 · Odstranit samostatný tabulkový editor a jeho odkazy.
- FIX-25 · Přenést hromadné změny s náhledem do Studia.
- FIX-26 · Umožnit globální výběr skladeb napříč alby.
- FIX-27 · Po převodu funkcí odstranit duplicitní implementaci.

### E05 · Kontrola / Review

- FIX-28 · Zobrazit všechny nálezy stránkovaně.
- FIX-29 · Oddělit chyby, varování a doporučení.
- FIX-30 · Seskupit podle příčiny a vydání.
- FIX-31 · Ukázat aktuální hodnotu, důvod a další krok.
- FIX-32 · Otevřít konkrétní album a skladbu ve Studiu.
- FIX-33 · Zvýraznit dotčený údaj.
- FIX-34 · Přejít na předchozí a další nález.
- FIX-35 · Vrátit se k filtrům a pozici.
- FIX-36 · Bezpečně znovu načíst technické parametry.
- FIX-37 · Nabídnout opravu metadat, obalu a hromadné změny.
- FIX-38 · Po uložení přepočítat stav.
- FIX-39 · Propojit kontrolu s duplicitami.

### E05 · Duplicity / Duplicates

- FIX-40 · Prověřit způsob výpočtu otisku.
- FIX-41 · Porovnávat celé skupiny.
- FIX-42 · Rozlišit kompilace, edice, podezřelé shody a kolize.
- FIX-43 · Porovnat cesty, DR a technickou kvalitu.
- FIX-44 · Uložit rozhodnutí V pořádku – ponechat.
- FIX-45 · Podporovat hromadné rozhodnutí.
- FIX-46 · Filtrovat čekající, přijaté a změněné a umožnit návrat.
- FIX-47 · Při změně členství nebo obsahu vyžádat revizi. Nic automaticky nemazat.

### E06 · Poslech / Listening

- FIX-48 · Kompaktní historie po místních dnech.
- FIX-49 · Filtr období.
- FIX-50 · Filtr přehrávače.
- FIX-51 · Hodnocení a důvod ukončení.
- FIX-52 · Textové hledání místo abecedy.
- FIX-53 · Graficky zobrazit poslechnutou část.
- FIX-54 · Sdílené hodnocení skladby, zelený a červený palec.
- FIX-55 · Přesunout oblíbené pod Playlisty.
- FIX-56 · Živý seznam oblíbených na místě.
- FIX-57 · Živý seznam negativně hodnocených a zachovaný filtr knihovny.
- FIX-58 · Sjednotit symboly Web, Touch a Hermiod.

### E07 · Vyhledávání / Search

- FIX-59 · Lupa ze všech sekcí.
- FIX-60 · Jeden dotaz na jedné stránce Knihovny.
- FIX-61 · Samostatné oddíly interpretů, alb a skladeb.
- FIX-62 · Osoby, skladatelé, žánry a playlisty.
- FIX-63 · Řazení přesná shoda, začátek, část, alias a souvislost.
- FIX-64 · Ignorovat velikost písmen i diakritiku.
- FIX-65 · Živé hledání se zpožděním bez přepsání novější odpovědi.
- FIX-66 · Omezený náhled a zobrazit vše.
- FIX-67 · Detail, fronta a přidání do playlistu.
- FIX-68 · Obnova dotazu a pozice, nezávislé filtry, lokální index.
- FIX-69 · Ctrl+K, šipky, Escape.

### E08 · Přehrávač / Player

- FIX-70 · Zvětšit obal.
- FIX-71 · Stav vedle parametrů zvuku.
- FIX-72 · Uložit frontu v záhlaví.
- FIX-73 · 100 náhodných v záhlaví fronty.
- FIX-74 · Přesun jednou ikonou a volbou cíle se zachováním pozice.
- FIX-75 · Získat informace u nadpisu.
- FIX-76 · Otevřít příslušný objekt ve Studiu.
- FIX-77 · Omezit nadbytečný blok zdrojů, zachovat atribuci.
- FIX-78 · Uspořádat informace a související alba.
- FIX-79 · Sjednotit velikosti ovladačů a nápovědy.
- FIX-80 · Stabilní rozvržení a samostatný posuv fronty a informací.
- FIX-81 · Sdílená kontextová encyklopedie.

## E09–E10 · Ověření / Verification

AC01 záloha a přechod z v5, AC02 čistá instalace a opakovaná indexace, AC03 role a stejný životopis, AC04 dvě edice a dvě CD, AC05 obaly a mezery, AC06 ruční změna i vymazání, AC07 import a offline čtení, AC08 Studio a dávka, AC09 návrat z kontroly, AC10 potvrzení a změna duplicity, AC11 historie a palce, AC12 živé playlisty, AC13 hledání a navigace, AC14 Player a fronta, AC15 Sokar, Osiris, Hermiod a Seth, AC16 Přehled na 25 tisících skladeb, regrese a CI. U každé kontroly doložit výsledek nebo uvést neověřeno.

English summary. E00 records the baseline. E01 protects identities and current values. E02–E05 cover reindexing, shared facts, editing and actionable checks. E06–E08 unify playback history, search and controls. E09 preserves client contracts. E10 verifies upgrades, clean installs, playback and performance. No paid calls, AI, deployment, merge, tag or release.
