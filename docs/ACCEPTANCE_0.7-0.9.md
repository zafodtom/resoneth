# Resoneth 0.7–0.9 · souhrnná akceptace / combined acceptance

**[Alpha.19 B · stav / evidence](ALPHA19_B.md)** · Matice 49 ID, AT-01–14, omezení, [Thor](ALPHA19_THOR.md) a [Dot](ALPHA19_DOT.md). Praktická akceptace alpha.19 je otevřená; kandidát musí projít oběma CI na přesném SHA. / Owner-only practical acceptance.

## Alpha.8 · Studio Preview · prakticky NEOVĚŘENO

Výchozí preview d5f373c prošlo [Checks](https://github.com/zafodtom/resoneth/actions/runs/51314784933) a [Windows](https://github.com/zafodtom/resoneth/actions/runs/51314784724). Předchozí 1a6062a odhalilo staré očekávání obnovy MB bez zapnutého adaptéru. Test nyní rozlišuje zapnutý a vypnutý zdroj. Následující rozšíření získávání údajů o edici ověřit na jeho vlastním SHA.

Testovat po záloze na zvoleném buildu dev. Zapsat SHA, zařízení, OK / CHYBA / NEOVĚŘENO a poznámku. Zachovat otevřené body alpha.7.

1. GUI-01–05. Otevřít /studio bez hráče, rozbalit dva interprety, přejít z diskografie na album a zpět. Zkontrolovat filtr a pozici. Ověřit i úpravu celého alba s jedinou edicí do 200 skladeb, zrušení potvrzení a zachování identit.
2. GUI-06–08. Ověřit přímý seznam skladeb, DR a souhrn, změnu žánru Enter, zrušení Esc, editaci v inspektoru a výběr pro dávku. Porovnat Knihovnu a původní soubor.
3. GUI-09–10. Získat údaje na albu bez ID. Potvrdit postupně dva zdroje bez nového hledání. Ověřit náhled, Wikidata, český článek a oddělenou edici. Opakovat s existujícími ID a po vypršení platnosti.
4. GUI-11. Před prvním hledáním ověřit vypnutý MB. Zkontrolovat diagnostiku, uložené vazby, zapnutí a vypnutí, restart, dávku bez MB.
5. GUI-12–13. Ověřit návrat do Studia, více disků, kompilaci, velkou knihovnu, přehrávání na NAS a všechna tři ovládání fronty.

Preview limits: page-local selection and 50-row paging, no global Undo, no persistent import of transient previews. The original administration remains accessible. Full S05–S09 acceptance and physical playback are pending.

## Alpha.7 · praktická akceptace a uzavření etapy (2026-12-23)

Vlastník schválil přechod k nové generaci GUI na základě praktických zkušeností. Funkční základ komunikace je dostatečný; nejde o bezvýhradnou akceptaci EXT-01–09 ani stabilní release.

- Živé vyhledávání a ruční potvrzení nezávislých ID Discogs, TheAudioDB, iTunes funguje. Detail interpreta, alba a vydání v editoru zobrazuje správné oddělené vazby. Načtení textových údajů a diskografie Discogs funguje; diskografie je omezený náhled, nikoli import do knihovny.
- Nezávislé Wikidata ID a český článek Wikipedia fungují; článek je uložen a viditelný v editoru. Fotografie interpreta není potvrzena. Commons odpovědi v logu patří spořiči, nikoli důkazu načtení fotografie interpreta.
- Diagnostika a JSON export prakticky ověřeny: 57 událostí, 50 HTTP 200, 7 HTTP 503 výhradně MusicBrainz. Discogs 16/16, TheAudioDB 10/10, iTunes 11/11, Wikidata 8/8, Wikipedia 2/2, Commons 2/2, MB 1/8. Všechny odezvy pod 1 s. MB ochranné intervaly 15 až 900 s, ostatní zdroje pokračovaly. Příčina 503 neprokázána. Export obsahuje bezpečné vybrané hlavičky, bez tokenů, URL a obsahu knihovny; nejde o úplný bezpečnostní audit. Surový export a snímky nezveřejňovat.
- GUI: potvrzení jednoho ID odstraní celý seznam kandidátů, nutno znovu hledat. Nejasné oddělení interpreta/alba/vydání, zavádějící „Zatím bez údajů“, duplicity, dlouhé nesbalené texty, surové značky Discogs, anglické klíče polí, nečleněná diskografie, nerelevantní kandidáti, varování o více silných shodách i mezi různými zdroji. Oddělit dočasné náhledy od uložených údajů. Rozdílný počet skladeb mezi vydáními není automaticky chyba alba.
- Neověřeno: trvalost diagnostiky po skutečném restartu Core, úplná dávka a její obnovení, izolovaná obnova migrace, souběh s přehráváním a zátěž NAS, kompletní provenance a trvalé využití externích polí, úplná fyzická regrese. Starší neověřené body zůstávají otevřené. Pracovní odhad praktické série 98 % není měřítkem úplnosti implementace.
- Další krok: revize S01–S09 a koncepční/vizuální návrh před implementací alpha.8; viz ROADMAP a UI_NEXT_S01-S09. Bez dalších oprav provizorního vzhledu, bez nasazení, merge či release.


**0.9.0-alpha.7 · Core a web na dev** · [Schválený rozsah / scope](PLAN_0.7-0.9.md). Schéma 5 a protokol 1. Akceptace na NAS čeká na uživatele.

## Alpha.7 · Studio S01/S02 · 2026-12-23

Výchozí 58a4fb5 prošel [Checks #348](https://github.com/zafodtom/resoneth/actions/runs/51192514791) se 169 Python testy a 6 JS testy a [Windows #97](https://github.com/zafodtom/resoneth/actions/runs/51192514725). Pro novou změnu ověřit samostatné CI.

1. Studio → Editor knihovny. Vyberte interpreta, zkontrolujte vlastní diskografii a v Encyklopedii vyzkoušejte externí zdroje u potvrzeného ID. Náhled externích alb nemění knihovnu.
2. V Metadatech a poznámkách zkontrolujte ruční hodnoty a jazyk. Vraťte se na Diskografii, otevřete album a zvolte Vydání. Výchozí seznam skladeb používá preferované vydání.
3. Kliknutím na skladbu otevřete inspektor. Upravte žánr a zkontrolujte změnu v Knihovně. Zaškrtnutím více skladeb v jedné stránce otevřete společný editor s náhledem.
4. Ověřte návrat šipkami, filtr, přechod na další stránku a původní přehled. Zkontrolujte při přehrávání na NAS.

Scope: this initial workspace has one active tree branch, pages of 50 records and page-local bulk selection. The dedicated metadata tab uses the existing manual article model. Full inline grid editing, artist merges, multi-album propagation, undo history and the wider navigation redesign remain outside this increment. Hardware and live providers are untested.

## Alpha.7 · závěrečná kontrola vývojové dávky / development checks

Výchozí 069cdf4 prošel [Checks #347](https://github.com/zafodtom/resoneth/actions/runs/51191035681) se 165 Python testy a 6 JS testy a [Windows #96](https://github.com/zafodtom/resoneth/actions/runs/51191035683). Nové změny prošly 109 lokálně dostupnými testy. Výsledky Actions se vztahují pouze k příslušnému commitu.

| AC-EXT | Evidence in development | Remaining field check |
|---|---|---|
| 01 | Schema migration, legacy links and snapshots | Restore isolated NAS snapshot |
| 02 | Player and queue regressions | Playback during live indexing |
| 03 | Mocked authentication, secret file precedence, recovery | Real operator credentials |
| 04 | Synthetic artist, album and track fixtures | Known reference albums |
| 05 | Contradictory catalog number, timing and order | Similar pressings and multi-disc editions |
| 06 | Ordered source fallback and identity guard | Real provider outage |
| 07 | Concurrent detail requests and shared retry windows | Concurrent services during playback |
| 08 | Missing, expired and pending field states | Inspect field counts for known records |
| 09 | Repeated incremental selection | Measure second pass on NAS |
| 10 | Persisted settings, cursor and reopened database | Interrupt and restart Core |
| 11 | Manual articles and rejected links survive re-evaluation | Verify personal notes |
| 12 | Secret and header filtering tests | Inspect actual sanitized export locally |
| 13 | Paged synthetic selection, scope and persisted retries | Full library batch |
| 14 | Local selection timing below | NAS CPU, memory, audio continuity |

[Konfigurace a provoz služeb / service setup](EXTERNAL_SERVICES.md). Nasazení, ostré API a fyzické přehrávače nejsou součástí tohoto výsledku.

## Alpha.7 · řízení požadavků a velké dávky / scheduling and batch selection

- Výchozí [0daa760](https://github.com/zafodtom/resoneth/commit/0daa760c3a6ee1d6b23ed46c47dcaceec788f3b0) prošel [Checks #346](https://github.com/zafodtom/resoneth/actions/runs/51189195060) se 160 Python testy, 6 JS testy, sestavením webu a kontrolou Studia v prohlížeči. [Windows #95](https://github.com/zafodtom/resoneth/actions/runs/51189194974) prošlo také.
- Nová dávka prošla 105 lokálně dostupnými testy. Testy pokrývají sdílený limit, čekání 91 s po HTTP 503, nezávislost služeb, zdrojově omezený výběr a obnovení dávky s 300 vydáními a 300 interprety po blocích 128, 128 a 44 vydání.
- One local SQLite sample with 3,000 synthetic Discogs links selected the same 256 release keys in 931 ms with individual queries and 7 ms with two pages. Selection only, no network, writes or playback. This is not a NAS throughput estimate.
- Open checks include real-provider throttling, long running batches, simultaneous playback and process restart on NAS. The approved S01–S09 design remains separate.

## Alpha.7 · porovnání vydání / edition review

Lokálně prošlo 83 testů Pythonu ve 13 modulech včetně porovnání, odmítnutí, obnovy, automatické kontroly, souběhu, databázové zálohy a redakce hlaviček. Lokální výběr vynechal test_foundation a nezahrnuje sestavení webu. Výsledek CI patří ke konkrétnímu SHA v Actions.

1. Na izolované kopii schématu 5 ověřit počty vazeb, historii a fronty před změnou a po ní. Ověřit obnovení zálohy bez dočasných hodnot Discogs.
2. Po nové indexaci porovnat dvě vydání s odlišným katalogovým číslem a pořadím stop. Odmítnout jedno ID, znovu načíst, ověřit vyřazení a vrátit odmítnuté pro danou entitu.
3. Prověřit automatické vazby a ručně zkontrolovat sporné výsledky. Spustit obohacení jen pro alba, pozastavit a pokračovat po restartu. Zkontrolovat, že vlastní články zůstaly zachované.
4. Při souběhu služeb ověřit odezvu přehrávání, čekání po HTTP 429 a export bez adres, názvů skladeb a tajných údajů. Dosud neověřeno s živými službami a velkou knihovnou.

Rollback · Stop Core, keep a separate copy of the current data and restore the pre-update snapshot to an isolated directory. Validate the copy with the previous Core build before switching back. Never overwrite the running database. Changes since the snapshot require separate reconciliation.

## Alpha.7 · předchozí výsledky / historical checks

- Dřívější commit dev `804379e5fb5aa41fca4d2e8836b30dce300273ea` · [Checks #246 PASS](https://github.com/zafodtom/resoneth/actions/runs/51150212947). CI provedlo 128 Python testů, 6 Node testů, TypeScript/Vite build a Studio browser smoke test.
- Zahrnutá regrese ověřuje načtení detailů z potvrzených ID Discogs/TheAudioDB, přímé zdroje, vynechání obrázků poskytovatelů a nulové zápisy do článků i evidence polí.
- [Windows Player #54 PASS](https://github.com/zafodtom/resoneth/actions/runs/51150205285) proběhl během sjednocení verze Core. V posledním commitu se změnila pouze analytická verze webu.
- Živá API, práva ke konkrétním záznamům, NAS a fyzické přehrávače ověřeny nebyly. Jde o vývojový build pro další akceptaci, nikoli vydání nebo potvrzení úplného rozsahu EXT-01–09.

## Alpha.6 · první test / first checks

**Lokální ověření alpha.6** · 116 testů Pythonu, 6 Node, TypeScript/Vite a scénář Studio/Touch v Chromiu prošly. Poskytovatelé byli simulováni. Živý NAS a vzdálené služby s alpha.6 zatím neověřeny.

1. Zachovat oddělená data, zálohu a vlastní .env. Sestavit a znovu vytvořit pouze službu core. Ověřit verzi v Systému. Bez vynucené úplné indexace.
2. Studio → Komunikace. Zopakovat jeden problémový dotaz v Encyklopedii nebo v detailu interpreta. Vrátit se k protokolu, zastavit zobrazení a exportovat JSON ještě před restartem. Ponechat všechny služby pro zachycení návazných volání. Zkontrolovat rozdíl mezi HTTP 429/503, čekáním Core, DNS, TLS a chybějící shodou.
3. Na malém vzorku ověřit Pokračovat, pauzu při čekání, náhled vydání a jeho odmítnutí, fotografii a zdroje. Před spuštěním nové dávky dokončit případnou původní úlohu.
4. Knihovna → album → ⓘ → Upravit ve Studiu. Ověřit také interpreta, vydání, stabilitu výběru a rozložení žánrů. Zkontrolovat všechny tři akce fronty včetně jiného cíle, dlouhou frontu, offline stav, záložky přehrávače, synchronizaci LRC a přelom měsíce v místním čase.

English · Rebuild Core only. Capture one failing request under Studio → Komunikace before restarting. Then verify retry, manual review, catalogue edits, one-off queue targets, playback and local calendar boundaries on the installation.

## Alpha.5 · pozorování uživatele / field evidence

- NAS a SQLite v4 naběhly. Úplná indexace 22 533 skladeb za přibližně 2 h 13 min bez chyb. Přírůstková kontrola 37 s bez opětovného čtení a chyb.
- Fungovaly jednotlivé i hromadné opravy tří skladeb, obnovení hodnot, přiřazení a reset dvou aliasů žánru. Uložení interpreta, českého životopisu, jednoduché shody alba a načtení časovaného textu se podařilo.
- Název s edicí zůstal bez shody po chybách. Fotografie a její zdroj nebyly potvrzeny. Historii alba se nepodařilo načíst. Dávka se opakovaně zastavila po dvou položkách ke kontrole, u jedné zůstalo deset návrhů. Příčina nedostupnosti služeb zatím nepotvrzena.
- Zobrazen přehled systému, kontrola vydání a skupiny statistik. Nahlášen běh jednoho fyzického přehrávače. Neověřeny přesnost statistik, časování textu, transport, další klienti, předávání, formáty, obnova zálohy, identity, preference vydání, obaly a úplný automatický průchod.

English · Scan, sample edits, genre reset and selected lookups succeeded. Repeated discovery pauses and incomplete media need diagnosis. Device availability does not establish playback acceptance.

## Alpha.5 · postup pro izolovaný test

1. Nejdříve proveď přípravu uvedenou níže. Zkus malou testovací knihovnu. Studio → Údržba → Identifikace vydání → Vyhledat k potvrzení. Už při vyhledání se odesílá interpret a album. Otevři návrh, rozbal propojení s MusicBrainz a ověř náhled před potvrzením. U jednotlivých položek lze hledat i z detailu skladby. Ruční potvrzení se týká právě vybrané entity.
2. Volitelně spusť automatické propojení. Jediný výsledek, jeden interpret, rok, album, nejméně dvě skladby, všechny pozice, názvy a délky do ±2 s. Kompilace, soundtracky a konflikty ponech ke kontrole. Vyzkoušej pauzu a pokračování po restartu. Nová dávka nahradí pozici pozastavené úlohy.
3. Na propojených položkách spusť Doplnit chybějící články a obrázky. Ověř v detailu interpreta životopis, fotografii a licenci, u alba historii a u vydání obal. Zkus také ruční načtení. Odpoj internet, zkontroluj lokální kopii, přednost vlastního obalu a poznámek. Při chybě sítě pokračuj po obnově spojení.
4. U skladby bez vlastního textu vyzkoušej ve webovém přehrávači LRCLIB, pauzu a posun. Text po zavření zmizí. Ověř také skladbu s vlastním LRC. Žádné hromadné načítání textů.

**Lokální evidence alpha.5** · 110 testů Pythonu, 6 Node, TypeScript/Vite a scénář Studio/Touch v Chromium prošly. Souběžný test odhalil nesoulad stavu a příznaku aktivity, po sjednocení pod zámkem celá sada Pythonu prošla. Poskytovatelé simulováni. Živé API, skutečné licence jednotlivých položek, fyzická zařízení a zatížení NAS neověřeny.

## Výsledky automatizace / evidence

| Dev | Checks | Windows Player | Zjištění |
|---|---|---|---|
| 84036eaf · Trimenor | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51059403693) | bez běhu | Pouze dokumentace |
| 80fcbd2 · 0.7 | [FAIL](https://github.com/zafodtom/resoneth/actions/runs/51059956079) | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51059956009) | Test přenosu očekával schéma v3 |
| 2bf8b12 · 0.8 | [FAIL](https://github.com/zafodtom/resoneth/actions/runs/51060486272) | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51060486188) | Prohlížeč čekal na text SQLite v3 |
| fbcf9c7 · 0.9 alpha.1 | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51060897880) | [FAIL](https://github.com/zafodtom/resoneth/actions/runs/51060897918) | Testovací projekt nezahrnoval Updates.cs |
| e4a9099 · alpha.2 | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51061551426) | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51061551415) | Opravené sestavení |
| fe00277 · alpha.3 | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51061986776) | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51061986740) | Prohlížeč ukládá poznámku i opravu názvu |
| 3897546 · alpha.4 | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51062517979) | [PASS](https://github.com/zafodtom/resoneth/actions/runs/51062517906) | MP3 Info/Xing a identita při ruční opravě |

Lokálně 22. 12. 2026 prošlo 105 testů Pythonu a 6 testů Node. Výchozí stav měl 93 testů Pythonu. Ověřena záloha přes CLI, práva 0600 pro obnovenou databázi i konfiguraci a odmítnutí přepsání adresáře. Porovnání otisků po úpravě tagů pomocí FFmpeg s kopírováním zvuku prošlo u jednoho FLAC a sedmi párů MP3. První pokus u MP3 odhalil přepsání rámce Info. Výsledek platí po opravě. DSF má syntetický test. MusicBrainz a chyby sítě mají simulované odpovědi. Živý přístup k poskytovateli, skutečný NAS, Windows audio a fyzické přehrávače nebyly v této dávce testovány.

## Příprava a návrat / staging and rollback

1. Použij zdroj z přesného commitu uvedeného výše. Zachovej původní zdroj, privátní `.env`, zálohu Synology a oddělený datový svazek. Nezveřejňuj konfigurační soubory, snímky ani historii. Počítej s místem na snímek, obnovenou kopii, automatickou zálohu před migrací a WAL. Adresář s hudbou zůstává pouze pro čtení.
2. Ze zdroje alpha.5 spusť na počítači s Pythonem 3.12 a lokální databází následující příkazy. Proměnné označují skutečný soubor databáze, soubor konfigurace, nový soukromý adresář snímku a jiný nový adresář obnovy. Pro běžící SQLite použij přímo místní svazek se soubory WAL. Nekopíruj osamocený soubor živé databáze přes SMB. Pro aktivní přechod nejprve zastav zápisy a Core.

   ```bash
   python -m core.backup snapshot "$DB" "$SNAPSHOT" --config "$CONFIG"
   python -m core.backup restore "$SNAPSHOT" "$ISOLATED"
   ```

3. Oba příkazy musí skončit úspěšně. Obnova používá kontrolní součty, SQLite quick_check a kontrolu cizích klíčů. Obnovuj pouze důvěryhodný snímek. Novou testovací konfiguraci připrav podle `.env.example`. Původní obnovenou konfiguraci nepoužívej přímo, odkazuje na původní svazky. Nastav RESONETH_DATA_DIR na obnovenou kopii a ověř práva UID/GID. Zvol jiný port, dostupnost jen na důvěryhodném testovacím rozhraní a izolaci od skutečných přehrávačů. Core nemá uživatelské přihlášení. Pro test změn souborů použij zvláštní malou testovací knihovnu a novou databázi. Nespouštěj sken neúplné knihovny proti kopii plného katalogu.
4. V samostatné složce sestav testovací projekt. V Container Manageru lze použít stejný compose.yaml. Uvedené příkazy jsou návod, v tomto běhu nebyly provedeny.

   ```bash
   docker compose --env-file "$TEST_ENV" -p resoneth-test build core
   docker compose --env-file "$TEST_ENV" -p resoneth-test up -d core
   docker compose --env-file "$TEST_ENV" -p resoneth-test ps
   ```

5. Ověř GET `/api/v1/health` se stavem ok, verzí 0.9.0-alpha.5, schema 4, protocol 1 a touch 1. Před změnami zkontroluj AC-01. Před přesuny spusť první indexaci v původním uspořádání. Vyčkej na dokončení. První vytvoření otisků přečte zvuková data. U běžné následné indexace ponech úplný sken vypnutý.
6. Teprve po akceptaci a zvláštním souhlasu s produkcí zopakuj zálohu aktuálních dat a postup s produkční konfigurací. Aktualizuj nejdřív Core. Dosavadní hráči používají protokol 1. Nový Agent je volitelný pro hlášení verze. Po záloze stavu na Pi použij `sudo bash scripts/install-agent.sh` na Sokaru a `sudo bash scripts/install-agent.sh --gpio` na Osirisu s existujícím GPIO. Zachovej párování, LCD, MPD, zvukovou konfiguraci a Touch. Na Windows použij ověřený instalátor příslušného sestavení. Při testu alpha pouze na testovacím profilu. Instalátor není podepsaný.
7. Při potížích zastav nový Core a uschovej jeho celý datový adresář. Obnov předchozí snímek do dalšího prázdného adresáře. Připoj ho se správnými právy ke zdroji původní verze a ověř zdraví, počty, fronty a párování. Starý Core nesmí otevřít v4. Nepřenášej staré WAL/SHM do obnovené kopie. Změny od okamžiku snímku se návratem samy nepřenesou. Samostatně zálohuj stav zařízení. CLI zahrnuje databázi a volitelně jeden soubor .env.

## Praktický protokol / owner checklist

U každého bodu zapiš OK, CHYBA nebo NEOVĚŘENO, zařízení, verzi a krátké pozorování. Všechny položky níže jsou zatím **NEOVĚŘENO**.

| ID | Zkouška | Očekávaný výsledek |
|---|---|---|
| AC-01 | Před migrací a po ní porovnat počty a vzorky ID | Stejné skladby, fronty včetně duplicit a pořadí, historie, hodnocení, playlisty, nastavení a zařízení |
| AC-02 | První a druhý sken, zrušení, restart, odpojený zdroj | Další sken přeskočí nezměněné soubory, přerušení nesmaže data, výpadek nevyprázdní katalog |
| AC-03 | Na testovací kopii přejmenovat skladbu, přesunout vydání, změnit tagy, vytvořit dvojí kopii | Jednoznačný přesun zachová UUID a vazby. Nejasné kopie se neslučují. Zmizelá skladba se označí až po průkazném skenu |
| AC-04 | Studio → Skladby → detail nebo výběr, náhled, změna, další sken, reset | Oprava přežije sken, reset ukáže zdroj, konfliktní náhled je odmítnut, hudební soubory se nezmění |
| AC-05 | Žánry, Údržba, preferované vydání, nahrání a reset obalu | Podžánry a aliasy zůstanou dostupné, správná edice, náhled i obal Touch, kontrola upravených polí a duplicit |
| AC-06 | Detail → Hudební encyklopedie, CS/EN, poznámky, MBID, odmítnutí a potvrzení, offline | Před potvrzením beze změny, po něm dostupné z cache, ruční hodnoty mají přednost. Automatická obnova pouze při zapnutí |
| AC-07 | Web → detail přehrávané skladby, LRC, text, tag, seek, pauza | Aktuální řádek sleduje čas hráče. Ověřit více časů a posun. Zkontrolovat původ, datum a místní fotografii |
| AC-08 | Systém → verze, diagnostika, GitHub, výpadek připojení | Starší verze označena jako nehlášená, žádná tajemství, po kontrole se nic neinstaluje |
| AC-09 | Ověřit vzorek statistik a samostatnou obnovu | Součet elapsed a počet událostí odpovídají výběru. Po obnově ověřit rovněž interní obaly, články a ruční metadata |
| AC-10 | Sokar, Osiris, Windows, fronta nad 100, přesun oběma směry, restart | Přehrávání, tři operace fronty, pozice, pauza, LCD, GPIO, Touch, FLAC a DSD bez regrese a bez autoplay po restartu |

## Otevřené hranice / known limits

- LIB-07 a SYS-05 vyžadují první sken před přesuny. Bez výchozího otisku nelze určit starý soubor. Úplný sken obnoví i změny se zachovanou velikostí a časem. Hash pracuje po 1 MiB, seznam cest a otisků v paměti roste s počtem souborů. Sken zapisuje po dávkách. Přerušený sken zopakuj. Ověř zátěž NAS při poslechu.
- Nativní FLAC, běžné MP3 a DSF mají oddělená metadata. Jiné formáty používají otisk celého souboru. Kombinace změny tagů a přesunu u nich nemá zaručenou shodu. Záměna chráněného obsahu na stejné cestě vyžaduje kontrolu. Před testem zastav přehrávání na této cestě. Dříve odeslané lokální okno nelze zpětně odvolat. Neexistuje automatické slučování nejednoznačných vazeb.
- Celé vydání zachovává identitu při jednoznačném přesunu se stejnou množinou skladeb a stejným albem. Rozdělení, sloučení, souběžná změna názvu a složky, kompilace nebo neúplná změna interpreta vyžadují ověření vazeb. Evidence ručních oprav je po poli, bez úplné historie verzí. Hromadně nejvýše 200 skladeb.
- INFO · Alpha.5 vyhledává podle metadat. Úplná diskografie a nativní panely jsou odložené. Externí obsah závisí na pokrytí zdrojů, jazykové variantě, dostupných licencích a přesnosti shody. Obrázky zvětšují databázi i snímky. Zkontroluj volné místo před větší dávkou.
- SYS-01 až SYS-04 pokrývají ruční kontrolu vydání, souhrn, místní zálohu a statistiky. Verze Control odpovídá balíčku Core. Ověř po obnovení prohlížeče. Statistiky používají aktuální metadata a UTC, nejvýše 100 skupin. Záloha není vzdálené administrační rozhraní. Neprovádí instalace ani obnovu přes běžící databázi.

**Release gate.** Keep dev. Resolve acceptance failures and explicitly review limitations and deferred tests with the owner. Reconcile component versions, update CHANGELOG, verify both workflows on the exact candidate and obtain release approval before main, stable tags or publication. Earlier 0.6 acceptance does not verify this build.


## 2026-12-23 — Alpha.9 Unified Experience
Owner approved [V01–V11 and E00–E06](UI_ALPHA9_V01-V11.md) as the next web GUI implementation scope. This supersedes conflicting earlier UI stage proposals. Alpha.8 was the implementation baseline; alpha.9 is implemented in part and undergoing acceptance. Preserve current History/statistics and themes; smart playlists, intelligent/AI selection and infrastructure expansion deferred. No deployment, merge or release authorized. All new AC-V checks pending.

### Alpha.9 implementation evidence — 2026-12-23

Development candidate `f2d0efb6f9d393bc48b84c2c62ab67536b6d368e`: [Checks #375 PASS](https://github.com/zafodtom/resoneth/actions/runs/51348484801). This supersedes the earlier statement that implementation has not started; it does not establish full acceptance.

| Area | Automated evidence / remaining owner check |
|---|---|
| V01–V02 | Navigation, overview and target selection implemented; verify actual devices and independent loading. |
| V03–V04 | Queue transfer and catalog browser scenarios; verify real playback, long queues and all catalog scopes. |
| V05–V06 | Studio navigation and simulated external lookup scenarios; verify real providers, identity, provenance and field comparison. |
| V07 | Six tool cards, quality/duplicate filters and stale-response guards; verify full library and multidisc cases. |
| V08 | Queue save, duplicate-name rejection, reorder and direct track append covered by browser regression; verify artist/album/release/history append and covers. |
| V09 | Existing history/statistics retained; verify actual totals. |
| V10 | Device settings persistence and communication UI; verify masked credentials, exported diagnostics and real rate limits. |
| V11 | Responsive browser checks and existing themes; verify usability on owner desktop and mobile. V11-02 remains deferred. |

All AC-V01–V11 owner checks remain **NEOVĚŘENO**. No NAS deployment, physical playback, live provider verification, merge or release performed in this series. Dedicated browser regressions for management and communication filters passed in Checks #381. Do not treat CI as owner acceptance.

### Alpha.9 candidate for owner review

Source candidate `652ec02b6ecd45c52b48c908a0c267544ffe1054`, [Checks #382 PASS](https://github.com/zafodtom/resoneth/actions/runs/51353561853). VERSION and Control package both report 0.9.0-alpha.9. Checks #381 covered accent-insensitive quality filtering and frozen communication search. The final source change closes the playlist picker on catalog context changes. Quality SQL partitions duplicate track numbers by release, disc and track; actual multidisc acceptance remains pending.

For isolated NAS testing use the exact source candidate, preserve the private configuration and persistent data, back up before rebuilding Core, and verify health/version and catalog counts. No player update is required by the web-only scope. Run AC-V01–V11 in UI_ALPHA9_V01-V11.md; all owner checks remain pending. Full per-requirement conformity, live provider behavior, NAS performance and Windows workflow on this exact candidate have not been established. No release promotion authorized.


## 2026-12-23 — Alpha.9 revision 2

Výchozí větev dev byla ověřena na `5d5a377` ([Checks](https://github.com/zafodtom/resoneth/actions/runs/51369833581) PASS). Po revizi platí [E07–E14](UI_ALPHA9_V01-V11.md). Starší záznamy o alpha.9 jsou historické.

### Evidence

- [6f9d8f4](https://github.com/zafodtom/resoneth/commit/6f9d8f41d25bfd78f87e55b1e420a75cee66b309) — lokální čtení, trvalý výběr, původ a záloha médií. Oba běhy [51372233929](https://github.com/zafodtom/resoneth/actions/runs/51372233929) a [51372234006](https://github.com/zafodtom/resoneth/actions/runs/51372234006) PASS.
- [62c72fd](https://github.com/zafodtom/resoneth/commit/62c72fdfb71cd5e5c5ca26aadaaffb6a6e8a920f) — integrace Control, profily a testy. [Checks](https://github.com/zafodtom/resoneth/actions/runs/51373891982) a [Windows](https://github.com/zafodtom/resoneth/actions/runs/51373891739) PASS.
- [ce6734c](https://github.com/zafodtom/resoneth/commit/ce6734c97c0e5e0cfeedaa01fc5cd0d6fa5956a3) — zdrojový kandidát. Dodatečné kontroly geometrie a nezávislého načítání, průběžný strom, potvrzení dočasného výběru. [Checks](https://github.com/zafodtom/resoneth/actions/runs/51374555880) PASS, [Windows Player](https://github.com/zafodtom/resoneth/actions/runs/51374555789) PASS.
- Lokálně prošlo 180 testů Pythonu, 9 testů Control, sestavení TypeScript/Vite a celý scénář tests/studio_browser.py v Chromiu včetně Touch. Ověřená shoda stromu zdrojů s GitHubem. Žádné nasazení ani povýšení verze.

### Měření

Pět střídavých běhů před a po na stejném lokálním Core, 1 000 syntetických skladeb, nový Chromium v každém běhu, produkční build. Měřeno od navigace nebo kliknutí po viditelný prvek. Časy zahrnují čekání Playwrightu. Rozptyl je velký, výsledky nejsou předpověď výkonu NAS.

| Medián v ms | 5d5a377 | ce6734c | Prvek |
|---|---:|---:|---|
| První Přehled | 417 | 472 | Statistiky knihovny |
| Knihovna | 232 | 229 | První tlačítko alba |
| Studio | 136 | 159 | Strom |
| Návrat na Přehled | 84 | 59 | Statistiky knihovny |

Studený Přehled a Studio v této sérii vyšly pomaleji. Přínos se projevil hlavně při návratu. Ve třech samostatných pětisekundových měřeních klidu na Přehledu byly před i po změně vždy dva požadavky. Při simulovaném zdržení Wikidata o 2,5 s s následnou chybou 502 odpověděly souběžné lokální GET článku, Přehledu, katalogu a přehrávačů za 7,3 / 5,2 / 3,1 / 12,0 ms (jeden pokus). Během zadržené odpovědi souhrnu se zobrazil tip a rychlé akce.

### Praktická akceptace vlastníka — otevřená

| Etapa | Automaticky nebo lokálně ověřeno | Ověřit v provozu |
|---|---|---|
| E07 | Návrat bez nového dotazu na tip, samostatné tlačítko a pomalý souhrn | První načtení na NAS a výpadky zařízení |
| E08 | LRC, výběr obou jazyků, pozastavení sledování, seek, přenos mezi simulovanými cíli, operace random_sample | Pauza, nový track, posun a 100 skladeb na živých přehrávačích |
| E09 | Sloupce a hlavičky, výběr, samostatné akce dlaždic, katalog a fronta | Chybějící obaly a dlouhé názvy ve skutečné sbírce |
| E10 | Procházení a úpravy s potvrzením, zachování kontextu | Dlouhé větve, multidisk a disk bez čísla po reindexaci |
| E11 | Offline čtení starého článku, různé jazyky, výběr faktů, záloha a obnova fotografie, nezměněný audio soubor | Záloha reálného objemu médií a aktualizace na NAS |
| E12 | Identita, náhled, konflikt revize, zrušení, izolace výpadků | Dostupnost poskytovatelů a pokrytí tříd Wikidata. Trvalý výběr probíhá po zdrojích, potvrzení ID alternativního zdroje je samostatný výslovný zápis. |
| E13 | Playlisty, vlastní obal, kopie a reset, úpravy pořadí, fronta, historie, profil Touch a filtrace komunikace | Nastavení skutečných slugů a kontrola živých služeb |
| E14 | Při 1440 × 900 řádky alb a skladeb 38 px, hlavička Studia 152 px, režimy prohlížeče cs-CZ/dark a en-US/light. | Web na výchozím commitu i kandidátu deklaruje dark a české ovládání. Samostatný světlý vzhled a plná anglická lokalizace UI nebyly prokázány. V11-02 zůstává odložený. |

EN: Source candidate ce6734c, 180 Python tests and 9 Control tests passed locally, production build and Chromium integration passed. No live NAS, player, language/theme or provider acceptance is implied. Browser timing medians above include automation overhead. AI, deployment, merge and release remain out of scope.

## Alpha.10 · postup ověření / owner checklist

Vývojová větev dev. Změny a omezení viz [F00–F08](ALPHA10.md). Praktické výsledky z alpha.9 se nepřenášejí. No physical deployment, real provider requests or live player verification in this development run.

### Před aktualizací
1. Ověřit SHA balíčku a výsledky Checks a Windows Player. Zachovat starý zdrojový adresář, .env a oddělené úložiště. Použít kopii dat. Hudba zůstává připojena jen pro čtení.
2. Ze stávajícího prostředí Core spustit příklad níže se dvěma dosud neexistujícími cíli. Záloha je privátní. Soubor .env uchovat odděleně.

```sh
python -m core.backup snapshot /data/resoneth.sqlite /data/before-alpha10
python -m core.backup restore /data/before-alpha10 /data/check-alpha10
```

3. Při schválené aktualizaci vytvořit projekt Container Manager z nového zdrojového adresáře. Zkontrolovat mapování dat, oprávnění a port. Pro izolovaný test použít obnovený adresář a jiný port. Nesdílet živou databázi mezi dvěma Core. První start doplní tabulky vybraných údajů a přehledu. Zkontrolovat /api/v1/health a stav systému.
4. Pro návrat zastavit zkušební Core. Použít předchozí obraz a nedotčenou původní složku dat, případně obnovit zálohu do nové složky. Nepřepisovat běžící SQLite. Novější ruční úpravy z testovací kopie se samy nepřenesou.

### Praktická akceptace · vše čeká na ověření
- [ ] F01 · Přepnout všech osm sekcí na 1440 a 1920 px, porovnat polohu menu s volbou přehrávače i bez ní. Zkontrolovat úzké okno, popisky a dialogy.
- [ ] F02 · Rozbalit a sbalit interpreta, žánr a rok. Otevřít album a skladbu. Filtr stromu nesmí měnit tabulku. Přepnout encyklopedii a zpět. Zkontrolovat výběr, řazení, poznámky a více vydání.
- [ ] F03 · Porovnat zobrazení interpreta, alba a skladby v obou sekcích. Ověřit českou i druhou jazykovou variantu, zdroje, přednost vlastní hodnoty a stav po restartu.
- [ ] F04 · Ověřit vyhledání při vypnuté službě a výpadku jiné služby, potvrzení ID, zrušení, konflikt dvou oken, žánry a styly. Ověřit vybrané hodnoty po 24 h i bez internetu.
- [ ] F05 · Vyzkoušet náhled a vrácení tagů, alias žánru, nové jméno, více skladeb, rozdílné délky a pozice na dvou discích. Zkontrolovat přiřazení před zápisem, opakovanou indexaci a nezměněné soubory.
- [ ] F06 · Kompilace, oblíbené, přímé přidání, další skladba, nahrazení, jiný cíl a playlist. Ověřit obaly a mozaiky, náhodný výběr, synchronizovaný text, seek, pauzu a přesun fronty.
- [ ] F07 · Změřit první i opakované otevření na NAS. Změnit hodnocení, přehrát skladbu, aktualizovat katalog. Porovnat diagnostiku v Systému. Ověřit denní tip, obnovení, souběh s přehráváním a restart.
- [ ] F08 · Znovu ověřit obnovu kopie včetně obrázků, front a ručních metadat. Otestovat Osiris, Sokar Touch, Hermiod a Seth. Ke každému výsledku doplnit SHA, zařízení a případné odchylky.

### Vývojové testy / development evidence
Local alpha.10 run: Python unittest 185 passed, Node 9 passed, tsc and Vite production build successful. Local browser wrapper missing Chromium binary. GitHub Checks runs the browser separately. CI includes additional concurrent Touch splash tests absent from the local baseline. Local synthetic 22,500-track projection build 33.75 ms, 1,000 in-process reads 0.45 ms in one run. Not HTTP latency, a NAS measurement or a performance guarantee. Temporary test databases only. Real provider behavior and hardware have not been tested.

## Alpha.10 · praktická akceptace vlastníka / owner smoke test

22 OK, 4 SKIP. Základní kontrola s výhradami. Přehled 3/3, GUI 3/3, Player 3/3, knihovna 3/3, Studio 4/4. Externí služby 3 OK a neověřené opakované stahování. Metadata 1 OK (žánry), přeskočena úplná editace a porovnání s Discogs. Systém 2 OK (snapshoty, Osiris a Sokar), Windows přeskočen. Obecný úspěch importu nevylučuje chybu výběru iTunes. Další výhrady zahrnují mozaiky, odsazení a vymazání hodnoty. Viz [alpha.11](ALPHA11.md). Hardware and untested cases require separate follow-up.

## 0.9.0-alpha.11 · Data & Experience Refinement · 24. 12. 2026

[Stav jednotlivých FIX](ALPHA11.md) · [Schéma a pravidla dat](../ARCHITECTURE.md) · [Rozsah služeb](EXTERNAL_SERVICES.md)

### Co bylo skutečně ověřeno

- Výchozí dev 18a0a42. Dokumentační audit 36fb299 před změnami kódu. Průběžný stav e365c8f prošel [Checks](https://github.com/zafodtom/resoneth/actions/runs/51666543217) i [Windows Player](https://github.com/zafodtom/resoneth/actions/runs/51666543220). Pro další změny vždy ověřit [oba běhy pro konkrétní SHA na dev](https://github.com/zafodtom/resoneth/actions?query=branch%3Adev).
- Python 200/200, Node 9/9, kontrola TypeScriptu a produkční sestavení Vite. Studio v Chromiu s lokálním Core, včetně přechodu mezi 25. a 26. nálezem a zpět a volby žánru v náhledu iTunes. Samostatný test Sokar Touch se simulovaným stavem pro 800 × 480 a 1024 × 600.
- Dočasné databáze. Vynucená chyba migrace zachovala v5, následný převod a dvě úplné indexace zachovaly UUID, vazby, záměrné vymazání, ruční životopis, frontu, playlist, hodnocení a historii. Kontrola cizích klíčů a izolovaná obnova v6 prošly. U čisté instalace dvě edice po 12 + 6 skladbách se syntetickými tagy. Testy rozlišují jmenovce podle ID, změněné skupiny a hledání bez diakritiky.
- Jedno místní měření s 25 000 syntetickými skladbami. Přepočet Přehledu 45,07 ms, tisíc čtení v procesu 0,77 ms bez přístupu k SQLite. Síť, dobu načtení na NAS a výkon skutečného SMB úložiště měření nezahrnuje.
- Osiris má automatické testy linuxového agenta a GPIO. Pro Seth se ověřuje kontrakt čtení Core v1 včetně stavu zařízení, položky fronty a metadat. Windows workflow sestavuje Hermiod a kontroluje komunikaci a inicializaci WPF. Na fyzických zařízeních se v tomto kroku nic nespouštělo. Živé identifikátory a licence služeb, skutečná DB a přehrávání na DAC zůstávají neověřené.

### Záloha, ověření kopie a návrat

Před budoucí zkouškou zastavit zápisy původního Core a zajistit dostatek prostoru na nezávislou zálohu, její obnovu a automatickou kopii SQLite. Zachovat i původní konfiguraci a oddělené soubory s klíči. Z prostředí s odpovídajícím kódem a závislostmi lze pro dosud nepoužité cílové adresáře použít tyto příkazy. Proměnné označují soubor databáze, soukromý adresář zálohy, soubor konfigurace a nový izolovaný adresář. Bez souboru konfigurace vynechat poslední parametr snapshotu.

```sh
python -m core.backup snapshot "$DB" "$SNAPSHOT" --config "$CONFIG"
python -m core.backup restore "$SNAPSHOT" "$ISOLATED_COPY"
```

Ověřit manifest a dostupnost portrétů. Záloha zbaví kopii dočasných hodnot Discogs, ponechá potvrzené údaje. Zkoušet s kopií a hudebním svazkem pouze pro čtení. Oddělit porty a zabránit připojení reálných hráčů k testovací kopii. Nespouštět dvě instance proti stejným datům. U čisté instalace použít další prázdný datový adresář. Nikdy kvůli přeindexaci nemazat původní databázi.

Při chybě zastavit nový Core. Zachovat neúspěšnou kopii pro diagnostiku. Pro návrat použít odpovídající starý Core a původní nedotčená data nebo obnovený předmigrační snapshot v novém adresáři. Nekombinovat WAL, SHM ani portréty z různých stavů. Ruční snížení user_version neobnoví odstraněné sloupce.

### Praktický protokol · dosud neprovedeno

U každého bodu zaznamenat SHA, zařízení, OK / CHYBA / SKIP a stručný rozdíl. Při ztrátě ruční hodnoty nebo vazby zastavit zkoušku a uchovat obě kopie.

- [ ] AC01 · Porovnat před a po migraci verzi schématu, počty skladeb, ruční popisy, playlisty, historii, hodnocení, párování, frontu a její pozici. Ověřit vytvoření zálohy v5.
- [ ] AC02 · V Nástrojích otevřít Indexaci a Pokročilé nastavení. Zapnout „Znovu číst tagy i u nezměněných souborů“, spustit kontrolu, po dokončení volbu vypnout. Opakovat běžný průchod. Porovnat s oddělenou čistou instalací.
- [ ] AC03 · Zkontrolovat album s hostem, kompilaci a klasiku. Otevřít stejný profil z různých skladeb. Ověřit skladatele a jmenovce.
- [ ] AC04 · U dvou edic se dvěma CD porovnat počty 12 + 6, časy, pořadí a frontu jen pro zvolené vydání. Označit případná chráněná starší CD k ruční kontrole.
- [ ] AC05 · Zkontrolovat ruční, vložený i složkový obal, mozaiku s pěti reálnými obaly z deseti, chybějící obal a mezeru v číslování.
- [ ] AC06 · Uložit, změnit a vymazat žánr, rok či skladatele. Ověřit po restartu a indexaci. Obnovit ze souboru pouze výslovně.
- [ ] AC07 · U povoleného zdroje vybrat jen žánr, ověřit cíl, atribuci a dostupnost po restartu bez sítě. Potvrdit konflikt druhého okna a nepřepisování prázdným výsledkem.
- [ ] AC08 · Vybrat skladby napříč alby a stránkami, zrušit náhled, poté potvrdit dávku. Porovnat filtry stromu a tabulky.
- [ ] AC09 · Filtrovat nálezy, otevřít konkrétní skladbu, zkontrolovat zvýraznění, opravit a přejít přes hranici stránky. Návrat zachová filtr a nejbližší pozici.
- [ ] AC10 · Potvrdit několik skupin shod, zkontrolovat po restartu, vrátit rozhodnutí a změnit členství na testovací sadě. Ověřit nové posouzení.
- [ ] AC11 · V historii filtrovat dny, přehrávač a ukončení. Porovnat přehrané procento a oba palce.
- [ ] AC12 · Změnit hodnocení a otevřít Oblíbené a Nelíbí se pod Playlisty. Ověřit samostatný filtr v Knihovně.
- [ ] AC13 · Ctrl+K, dotaz se stejnou shodou mezi interprety, alby a skladbami, dotaz bez diakritiky, role, šipky, Escape, návrat, fronta a playlist.
- [ ] AC14 · Přehrávač, 100 náhodných, uložení fronty, přechod do Studia, přesun na druhý přehrávač, pozice a nezávislé posouvání panelů.
- [ ] AC15 · Sokar dotyk, Osiris LCD a tlačítko, Hermiod připojení k Core a Seth aktuální skladba, obal a stav. Ověřit FLAC i DSD na stávajících výstupech.
- [ ] AC16 · Změřit první a opakovaný Přehled na NAS. Změnit hodnocení, zkontrolovat diagnostiku snapshotu a ověřit výsledky obou CI pro stejný commit.

EN · Local tests use synthetic media metadata, isolated databases and simulated services. Owner acceptance remains open. Test a verified copy first, retain the original installation for rollback and keep the music mount read-only.

### Alpha.11 · FIX-06/07/22/79 · doplnění praktické akceptace

- [ ] Na kopii plně přeindexovat dvě edice ve stejné složce s rozdílným EDITION. Porovnat počty, obaly, vazby a ruční údaje po druhém průchodu. U dříve smíšeného vydání ověřit, které edici připadly původní poznámky.
- [ ] Studio → cílové vydání → Obaly a média → Připojit další CD k tomuto vydání. Zkontrolovat názvy, složky a čísla. Vyzkoušet obsazené číslo, zrušení a zastaralý náhled. Potvrdit jen skutečně související disky. Zkontrolovat zálohu, pořadí, předvolbu, frontu a hodnocení po další indexaci.
- [ ] Ve dvou oknech změnit importovaný žánr. Očekávat odmítnutí starého uložení. Ověřit zdroj, příznak úpravy, vymazání a nedoložený původ staršího údaje.
- [ ] Zkontrolovat společné rozměry a nápovědy v tabulce, nabídce fronty a dialogu playlistu myší i klávesnicí.

Každé potvrzené spojení vytvoří vedle databáze vlastní soubor .pre-join-*.sqlite. Počítejte s místem na další kopii při každém spojení. Pro úplnou obnovu včetně externích fotografií zachovejte i běžný snapshot. Obnovujte do oddělené složky při zastaveném Core.

EN · Owner checks remain pending. Verify mixed legacy editions, backup space, conflict choices, repeat scans, stale edits and contextual actions on a private copy. Each join retains one database copy without the transient Discogs cache. Keep a full snapshot for separate media.

Lokálně 24. 12. 2026 prošlo 204 testů Pythonu, 9 testů Control, produkční sestavení a scénář Studia v Chromiu. Náhled konfliktů a zrušení v prohlížeči využily simulovanou odpověď. Skutečné spojení, kontrolu zálohy, odmítnutí neaktuálního náhledu a další indexaci ověřily testy Core na dočasné SQLite. / Local automation passed on synthetic data. Live acceptance is pending.

## DSD128 resampling (2026-12-26)

- Same MPD 0.25.2 binary/config, Pi 3B+ and Allo Boss PCM5122 on both reference players. DSD128 to PCM S24_LE, 384 kHz: output thread originally ~99–100% of one core with repeated silence-to-avoid-xrun warnings. Osiris distortion/silence. Forcing 176.4 kHz did not resolve overload and was reverted.
- Sokar SoXR High ~32% and Very High ~42%; Osiris Very High ~48% (45.5–51.7%). No new underrun warnings in measured post-change windows. Actual DSD128 output remains 384 kHz/24 bit. Osiris owner listening assessment satisfactory; Sokar listening deferred. Short samples only.
- Osiris FLAC test used direct output 96 kHz/24 bit, output thread 0–0.5%, no new warnings; exact bitwise identity not measured. No throttling during final sample.
- Both live configurations were adjusted manually before this repository fix. Pending: reboot verification with the new setting, clean installer, distribution MPD 0.24.4, full FLAC matrix/bitwise check, DSD64/256, long playback and Sokar listening. Separate Osiris storage failure remains outside this audio fix; do not infer a healthy SD card from a successful reboot.
- Regression tests lock the template, direct ALSA policy, existing Agent update boundary and Web source/output labels for DSD128 and PCM. CI to be verified on the exact commit.

## Alpha.13 — acceptance gates

E00 (2026-12-27): read-only source audit at dev 314167a9cb9df033f3763d3348ae6c47fac844bc. The exact code baseline [702fa6f / Checks 52029672584](https://github.com/zafodtom/resoneth/actions/runs/52029672584) and documentation baseline [Checks 52030269807](https://github.com/zafodtom/resoneth/actions/runs/52030269807) reported success. No alpha.13 code executed or test results claimed. See [S01–S09, T01–T07 and E01–E10](ALPHA13.md). All new gates below are pending; record exact commit, test environment, OK / CHYBA / SKIP and evidence, never infer physical pass from CI. Remaining alpha.12 checks are unchanged.

- [ ] AC13-01 · Clean v7 and v6 upgrade (including older supported schema), SQLite checked backup/isolated restore, forced rollback, unchanged IDs/FKs/FTS, current web/native protocol v1. Core and player music mounts RO; only opted-in restricted worker can write, cannot reach DB or provider tokens. Test with disposable bind mounts.
- [ ] AC13-02 · Incoming stability, pause/copy/interruption, multiple albums, split/merge, restart, reserved directories never indexed, source receipts and partial/unavailable storage; existing _Singles/OST/VariousArtists included.
- [ ] AC13-03 · Same album/different release, exact payload versus decoded identity, conflicting identity and missing track; no automatic replacement, no rating/playlist mapping without resolution.
- [ ] AC13-04 · Raw/effective/tag edits, multivalue and unknown metadata, preserved ReplayGain, embedded artwork, provider field and version conflict, offline/disabled, retention/attribution. Mock all external services; no paid calls.
- [ ] AC13-05 · Full audio integrity, damaged/truncated FLAC/DSF, before/after encoded and decoded/bitstream identity, tag roundtrip, DR reference track/album and version/licence proof, DSD analytic conversion, pause/resume and resource cap. Unsupported/uncertain must fail closed, not masquerade as success.
- [ ] AC13-06 · Deterministic preview tree, naming, cross-platform collisions, CD1/CD2, >99, _Singles, images/booklet materials, unselected remains, no CUE/M3U rewrite, no traversal/symlink/hardlink or overwrite.
- [ ] AC13-07 · Revalidate immutable plan/source/DB changes/space/permissions, double confirmation, cancel before critical phase, active play/pause/offline, player paths/windows, queued/transfer races, no automatic transport changes.
- [ ] AC13-08 · Fault injection each journal/rename/DB receipt/verify/cleanup transition, restart Core and worker, recovery/retry idempotent, same FS, no overwritten unknown path, preserved backup, explicit source cleanup and explicit restoration. Compare history, ratings, playlist items, queues and old/new identities byte-for-byte where invariant.
- [ ] AC13-09 · Studio browser flow, existing library/index/overview and unmodified HTTP/HTTPS, Core API v1, Linux/Windows/Touch/Seth contracts, full Python, Node/build and existing CI. Measure synthetic performance; NAS measurements separate.
- [ ] AC13-10 · On private restored DB and isolated share first: verify actual NAS ACL and same-FS/no-clobber semantics, first new album, compare file/DB inventories, then replacement/recovery. Live NAS, first real album, on-device playback and owner-supplied DR references require explicit owner approval; no production writes, tag or release authorized by E00.

### AC13 — initial implementation evidence

- Isolated local Python regression: 188 tests, OK, 1 skipped (Mutagen unavailable locally). Actual synthetic FLAC decode, manifest and additive workflow, stale plan, cancellation, publication/DB recovery, explicit rollback exercised. Existing software contracts exercised by the available regression suite; not physical results.
- Actual Mutagen tag roundtrip, full Control build/browser, Docker profile and real DSM ACL/rename/fsync behavior require further evidence. CI result must match exact candidate commit.
- AC13-01–10 are **not closed** as a whole; detailed partial coverage and isolated next steps in [ALPHA13](ALPHA13.md#implementation-candidate--e01e10). Replacement, reference DR and DSD writeback remain blocked; no real media writes, NAS deployment or physical acceptance performed.
- Follow-up isolated tests: synthetic canonical/truncated DSF layout; additive import snapshots existing device, queue, history, preference and playlist rows and confirms they remain unchanged. DSF status structural_only is not decoded-audio validation; still no import.
- CI initial candidate 4326639: Windows Player 52033858735 PASS; Checks 52033858730 FAIL (browser smoke could not reach Import alb from default editor). Python 226 tests OK with 6 skips including unavailable FFmpeg; Node 9/9 and TypeScript/Vite build passed. Follow-up fixes entry from Workspace and requires native audio tools in CI. Local full 190 tests OK (1 skip) before new full real-tag test; focused 14 import tests OK (2 Mutagen skips). Recheck exact follow-up SHA.

### AC13 — verified code checkpoint

- `ddbd68feb25262a433b41aa45c813b071a5a0ae1`: [Checks 52034424929 PASS](https://github.com/zafodtom/resoneth/actions/runs/52034424929), 229 Python tests without skips, 9 Node tests without skips, TypeScript/Vite build and Studio browser smoke PASS. Logs explicitly show real Mutagen staged tag-change end-to-end, preservation of unknown tags and decoded PCM, pre-existing user links and structural-only DSF fixture PASS. This supersedes the earlier browser failure and FFmpeg skips. Local 191 tests OK with 2 Mutagen skips, both covered in CI.
- [Windows Player 52033858735 PASS](https://github.com/zafodtom/resoneth/actions/runs/52033858735) on predecessor `4326639`; subsequent follow-up did not change Windows implementation. No physical Windows/NAS/audio playback acceptance inferred from CI.
- E10 isolated additive software milestone verified, but AC13-01–10 are not all closed. O01–O05 and missing S01–S09 functionality still block release/production writes. No NAS deployment or real library change.

### AC13 follow-up

Local 195 tests OK (two Mutagen skips). New isolated checks cover rejected rollback of a foreign byte-identical directory, additive Artwork on an existing release, explicitly selected MusicBrainz fields and DR report parsing. Tests use synthetic inputs and mock providers. The new Compose smoke uses disposable directories and a worker container only. Check Actions for actual result. DSM, hardware playback, replacement and recovery of replaced editions remain open.

### AC13 isolated worker and archive checks

024ec2e Windows Player 52088834509 PASS. Checks 52088834559 passed Python 233, Node 9, build, browser and container import/restart assertions, then failed while cleaning up the test directory owned by the separate worker UID. The test now uses the same umask as worker.main. Check the subsequent workflow for the final result.

Local focused suite 22 tests OK with two Mutagen skips. Additional evidence covers pause at track boundary across a Core restart, DSF analytical PCM on a synthetic fixture, release identity by confirmed ID, backup inventory, stale approval, recovery to staging and rejection of altered archived data. See [ALPHA13](ALPHA13.md) for limitations. Hardware and DSM remain untested.

### AC13 DR v1

Local analytical tests passed for known block energy and peaks, stereo averaging, silence, short tracks, incomplete albums, restart, immutable tags and cache invalidation by changed audio identity. Local generated FLAC fixture estimates in order 0, 10, 2, 14 and album 6. These are Resoneth results only. Reference component/version, independent readings and standard tag compatibility remain unverified. No production library touched.

### AC13 DR v2 calibration

Compared all four user-returned test FLACs with the generated originals. Original file SHA256 matched the initial manifest and audio frames matched after tagging. The DR Meter 1.0.8 page was supplied as reference. No plugin was executed here. V2 track results 0, 10, 11, 14 match all DYNAMIC RANGE values. Unrounded mean 8.73713 rounds to 9, matching ALBUM DYNAMIC RANGE in all files. V1 variable track was 2 and album 6. This is calibration on the same fixtures, not independent validation. No real library or writeback. O02 remains open for broader validation.

### AC13 · isolated deployment candidate

Dedicated [lab instructions](../deployment/lab/README.md) and standalone compose.lab.yaml with generated test media, loopback and project-owned Docker volumes. See the isolated-lab job for the exact build and preview result. DSM start, ACLs, physical players and owner approval remain pending. The default Compose configuration and production library are unchanged.

## Alpha.14 — acceptance

Approved A01–A14 in [ALPHA14](ALPHA14.md). Practical acceptance remains pending; first implementation includes regression tests for no decode during staging, unchanged-source analysis reuse and rejection of altered frames. No physical benchmark, deployment or release.

Second alpha.14 checkpoint: added quick vs deep analysis, frame proof, reference/vector DR checks, cache reuse, source-tag preservation, complete album DR plan and draft inference tests. Physical A01–A14, timing and full CI pending.

Alpha.14 E04 (série 3): offline testy porovnání pozic, nejednoznačnosti, opakování detailu bez API, ochrany ručního vymazání a odděleného potvrzení ID prošly. Reálné porovnání vydání, publikace importu a vizuální akceptace na NAS zatím neprovedeny.

Alpha.14 candidate (fourth series): 117 targeted regression cases (114 pass/3 local Mutagen skips), two later targeted embedded-cover/draft-lyrics cases pass; full frontend typecheck/build pass. Cleanup tests demonstrate explicit second confirmation, retained unselected and modified originals, refusal if target changed, and successful cleanup after catalog commit. Cover fixtures test selected local/embedded/CAA with no network. Global DR test verifies restart/pause/resume and read-only source. Browser smoke added; local Chromium executable unavailable. A01–A14 physical acceptance remains unperformed, especially live Synology ACL, pace and playback. No deployment/merge/release authorized.

Alpha.14 preflight / kontrola před nasazením — local focused suite 56 tests, 53 passed, 3 skipped. Includes interrupted cleanup, identical replacement protection and deferring catalog DR. DSM ACL, restart, mixed manual metadata editing, timing and physical acceptance remain open. Na NAS ověřit zejména zachování individuálních hodnot při hromadné editaci, restart a přístupová práva.

## Alpha.15 — independent Player GUI report

Report 2026-12-27: 44 PASS, 2 FAIL, 9 PARTIAL, 4 BLOCKED, 7 N/A; version and physical audio not verified. See [RPL-01–05 and retest](ALPHA15.md). No prior unperformed physical check is closed by this report. Alpha.14 A01–A14 remain open.

## Alpha.16 — current candidate and independent GUI audit (2026-12-28)
Exact code base 9f2a96f8823359f156e0f0f7397018e1698f6c91: [Checks 52168909052](https://github.com/zafodtom/resoneth/actions/runs/52168909052) PASS, 288 Python + 11 frontend, build, browser smoke and isolated Compose recovery. Owner reported NAS deployment and one successful album import; deployment SHA not independently verified. Dot observed Core/Control alpha.16: 95/115 consolidated groups practically or partly checked (62 functional, 26 with reservations, 7 error, 20 unchecked), 20 findings, no P0 observed. No final import, destructive cleanup, real metadata save or physical audio check by Dot. See [sanitized audit inventory and RT-01–14](ALPHA17.md). This does not close remaining AC-01–20 or prior physical tests.

## Alpha.17 — initial acceptance plan (historical)
[Approved E01–E08](ALPHA17.md) not implemented at documentation handoff. Baseline/benchmark, exact-head CI and targeted Dot retest pending. Owner performs NAS deployment and practical acceptance.

## 2026-12-28 · Alpha.17

[Evidence RT a omezení / test evidence](ALPHA17_RESULTS.md) · [Dot](ALPHA17_DOT.md) · [Thor](ALPHA17_THOR.md). Fyzická akceptace otevřena / owner acceptance pending.


## 2026-12-29 — Alpha.17 praktická akceptace
Alpha.17 e8c2b65b: [Checks PASS](https://github.com/zafodtom/resoneth/actions/runs/52324909102), [Windows PASS](https://github.com/zafodtom/resoneth/actions/runs/52324909181). 297 Python / 13 frontend, build, browser, isolated Compose recovery. Vlastník potvrdil aktualizaci NAS a základní funkčnost. Nezávislý Dot retest 29.12.2026 ověřil Core/Control alpha.17, protocol 1, DB v7, dostupný Worker, základní online/offline pohledy, reálný SHA instalace neověřen. Read-only GUI včetně 7 viewportů, bez zápisu, řízeného výpadku/zátěže, skutečné publikace/mazání a fyzického poslechu. Nejde o kompletní akceptaci všech 72 požadavků.

| Stav | Původní ID |
|---|---|
| Opraveno (11) | BUG-002, BUG-003, BUG-004, UX-002, UX-003, UI-001, UI-002, UX-004, UX-005, UX-007, IMP-001 |
| Částečně (7) | BUG-001, PERF-001, UX-001, CONS-001, CONS-002, DATA-001, TEXT-001 |
| Trvá beze změny (0) | — |
| Neověřeno (2) | UX-006, MISS-001 |

Nové R-01 (lokální overflow Player), R-02 (přechodný placeholder při pozastaveném Playeru), zbývá český formát a datové otázky disků. Odezva prakticky výrazně lepší, některé první/kolísavé časy katalogu a správy > cíle. Nereprodukovaný 504 bez řízené simulace není potvrzená příčina ani oprava pod zátěží. Vlastník přidal 11 praktických požadavků, schválil nové E01–E07 [alpha.18](ALPHA18.md) včetně revize importu/DB. Soukromá zpráva a screenshoty nekopírovány. Release alpha.17 nebyl schválen, plná fyzická akceptace otevřena. / Partial practical acceptance only, no release authorization.

## Alpha.18 — approved scope, acceptance pending (2026-12-29)
[46 requirements and acceptance matrix AT-01–14](ALPHA18.md), [two-block handoff](ALPHA18_HANDOFF.md). Base alpha.17 e8c2b65b, current documentation-only approval. A and B not started. At A gate record exact SHA, CI, v7→v8 migration and key fixture evidence, pending IDs before owner model switch. At B gate record all IDs and AT, benchmark and exact-head CI, pinned Thor ZIP and separate owner/Dot practical acceptance. No physical deployment, main merge, tag or release.

## 2026-12-29 · Alpha.18 A · izolované ověření / isolated verification

[Stav všech 46 ID, měření, omezení a přechod A → B](ALPHA18_A.md). [c9b477a31008886a2567313dba46d780df6b3e9d](https://github.com/zafodtom/resoneth/commit/c9b477a31008886a2567313dba46d780df6b3e9d) prošel [Checks](https://github.com/zafodtom/resoneth/actions/runs/52576100125) i [Windows Player](https://github.com/zafodtom/resoneth/actions/runs/52576100194). Po tomto mezikroku prošlo lokální cílené ověření včetně migrace s vynucenou chybou a importu syntetického FLAC přes osm kroků, F5, potvrzení publikace a ponechání originálů. Na předávacím SHA zkontrolovat znovu oba běhy. AT-01–14 jako celek, praktická akceptace NAS a zařízení a retest Dot zůstávají otevřené. No production migration or release.


## Alpha.18 B · candidate handoff

[Audit 46 ID and AT-01–14](ALPHA18_B.md). Block B follows the verified A checkpoint. Canonical person keys in catalog preserve legacy raw name links; playlist filter and selected item IDs share selection across copy and playback. Exact-head CI and archive evidence are supplied with the pinned candidate, not inferred from documentation. Owner-only migration and practical acceptance; no deployment, merge, tag or release.
