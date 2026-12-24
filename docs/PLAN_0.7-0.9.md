# Approved development batch 0.7.0–0.9.0 / Schválený plán

**Aktuální rozsah / Current scope** · [0.9.0-alpha.11 · E00–E10](ALPHA11.md) · dev only. Earlier conflicting targets below are historical.

Owner approval 2026-12-22. This document supersedes conflicting older roadmap priorities, not historical acceptance records.
Baseline: 0.6.0 commit 9c0792689f76404250cf8c868d33d8ec18502749; dev and main CI passed (Checks 180/181, Windows 16/17). Owner reports release published; publication and actual update notification not independently verified here. See ACCEPTANCE_0.6.md and WINDOWS.md. Do not mark deferred tests passed.

## Workflow
First read current Trimenor methodology at https://github.com/zafodtom/trimenor and check any previous integration audit. Integrate minimally, consolidate current knowledge, requirements, decisions and handoff; avoid duplicate documents. Then audit actual code and implement the entire approved batch through 0.9.0 in one continuous development session where feasible, not one chat per alpha. Owner intends to use a stronger model. Do not stop merely for routine implementation choices; record them. Escalate material scope/security/data-loss decisions and genuine blockers. Automated tests and CI at logical milestones; preserve dev and stable main. No production deployment or destructive library operations without explicit approval. Do not claim physical acceptance, release publication or CI success without evidence. Intermediate release promotion requires applicable acceptance/approval; continue compatible development on dev if physical testing is unavailable. No paid services, AI or subscriptions in this batch.

## 0.7.0 Library Management
- LIB-07 stable file identity first: preserve existing track IDs, history, ratings, playlists and queues across moves, renames, tag edits; distinguish duplicates and ambiguous matches; missing files marked unavailable, not deleted.
- SYS-05 incremental indexing, bounded resource usage, no overwrite of manual edits, safe interrupted jobs.
- LIB-01 internal metadata editor; preserve original values, provenance and reset.
- LIB-02 bulk editing with preview and validation.
- LIB-03 genre/subgenre/aliases, merge and rename.
- LIB-04 cover management.
- LIB-05 duplicate detection, no automatic deletion.
- LIB-06 album/release model and preferred edition.
- LIB-08 metadata quality checks.
- Consistent SQLite backups before migrations, restore tests on isolated copies.
- Prepare future write-back of approved corrected/enriched tags to originals; default music mount remains read-only. Design field selection, preview, backup, format-specific validation, audio payload preservation, identity preservation and explicit NAS write permission. Actual production write-back activation not authorized by this plan; clarify if needed.
- Prepare stable artist/album/release/track/file entities for 0.8.0. Original metadata, manual overrides and external enrichment separate; manual overrides take precedence. Existing playback contract preserved where possible.

## 0.8.0 Music Encyclopedia
INFO-01 artist biography, photos, origin, members, activity, discography; INFO-02 album/release history, dates, label, producer, credits; INFO-03 track authors, performers, versions; INFO-04 plain and synchronized LRC lyrics including local/embedded sources; INFO-05 external IDs; INFO-06 manual match confirmation; INFO-07 automatic/manual enrichment; INFO-08 local cache/offline; INFO-09 provenance, timestamp, language; INFO-10 Studio/web player and appropriate player integration; INFO-11 personal notes; INFO-12 discography outside owned library.
Core alone accesses external providers; prefer Czech, fallback English. External data never overwrites manual edits automatically. Candidate providers MusicBrainz, Discogs, Wikipedia/Wikidata, Cover Art Archive, Wikimedia Commons, Last.fm, LRCLIB; verify current API terms, licensing, attribution, rate limits and caching rights before selecting. No AI, paid services or subscriptions. Respect lyrics copyright; do not assume public API grants redistribution rights.

## 0.9.0 System Management
SYS-01 central version/update overview and controlled update workflow (not unattended remote overwrite by default); SYS-02 central diagnostics (redact secrets); SYS-03 backup and restore for DB/config/internal metadata/enrichment, consistent snapshots and isolated restore tests; SYS-04 listening statistics by artist/album/genre/device/time. Respect existing NAS backup strategy and component compatibility.

## Deferred backlog
LIB-09 audio analysis, LIB-10 metadata import/export; PLAY-01–07 intelligent random/repetition/diversity/favorites/smart playlists/recommendations/auto refill; MOB-01–05 Android; WIN-01–07 gapless, queue editor, mini player, automatic install, output details, native DSD/DoP, outage tests; RPI-01–05 touch/ambient/LCD/GPIO/optimization; SYS-06 extended physical tests. Existing defects and acceptance gaps remain tracked. No synchronized multiroom. 
## Acceptance
At each version update docs, changelog, version metadata, actual test evidence and remaining risks. Regression tests for migration, identity, queue/history preservation, provider failures and permissions. Do not expose private paths, listening history, tokens or diagnostics in public repo. Alpha numbering is flexible; combine work when safe. Final handoff reports actual commits, CI, releases, deployment instructions and unverified checks.


## 0.9.0-alpha.7 — Multi-Provider Metadata Engine (owner approved 2026-12-22)
Baseline dev e9f565d9f28e0a615a64b4e43723b6bbfb0e9413. Core/web only; no NAS deployment, player updates, main merge or stable release.
- EXT-01 audit provider terms, code and migration; document restrictions.
- EXT-02 multiple provider IDs per entity and entity kind, field provenance, timestamps, expiry, independent information status, confirmed/rejected candidates, persistent job checkpoints; preserve legacy links and manual data.
- EXT-03 shared provider interface, independent queues, bounded cache, deduplication, manual priority, rate limits, fallback and circuit breaker (15s/30s/120s/300s/900s, honor longer Retry-After). No global stall.
- EXT-04 Discogs, TheAudioDB, iTunes, independent Wikipedia/Wikidata; retain MB, Commons, CAA, LRCLIB. Defer AcoustID, Last.fm and Fanart.
- EXT-05 rank candidates by artist/title/track list/count/duration/year/type/catalog identifiers; distinguish absent evidence from contradictions. Separate album and edition. Working weights 20/20/25/10/10/5/5/5; provisional thresholds 95 and 75, hard contradictions and ambiguous editions prevent auto-link. Auto-link off by default.
- EXT-06 independent encyclopedia jobs: incremental, missing, failed, stale, full refresh, re-evaluate automatic identities; selectable scope; preserve manual confirmations/rejections, resume checkpoint after restart, no automatic bulk start after install. Local index never waits for network. Default renewal proposals: IDs no expiry, edition/history 365d, biography/photos 180d, discography 90d, missing facts 30d, missing identity 7d, artwork and lyrics on demand; provider restrictions override.
- EXT-07 Studio provider settings, priorities, secret input server-side only, individual tests, completeness, review and progress.
- EXT-08 permanent communication diagnostics, counts, allowlisted safe headers, actual retry countdown, User-Agent, error categories, sanitized export.
- EXT-09 regression/migration tests, exact commit CI, documentation, changelog, version reconciliation and rollback instructions. Acceptance AC-EXT-01–14: migration, playback/index, authentication, reference matches, wrong editions, fallback, independent queues, missing fields, repeat scan, restart, manual data, secret redaction, bulk, performance.
Updated target (owner approved 2026-12-23; implementation pending): MusicBrainz optional, disabled by default, preserve existing IDs and optional CAA paths. No required workflow depends on MB. Default search order: artist Discogs/TheAudioDB/Wikidata; album Discogs/TheAudioDB/iTunes; edition Discogs (iTunes digital only); discography Discogs/TheAudioDB; optional MB when enabled; history and biography Wikipedia CS/EN/TheAudioDB; photos Commons/TheAudioDB; covers local/CAA, other sources only if rights allow; lyrics local/LRCLIB on demand. Reuse verified cross IDs; do not treat cross IDs as proof of exact edition. Default MB and Discogs 30 requests/min, iTunes 20 calls/min and TheAudioDB according to current API documentation; obey stricter provider limits. No paid services, AI, original file writes or secret export.
### EXT-06/07/09 integration progress
- iTunes identification and lookup are connected to Studio candidate review, manual confirmation, source-attributed transient details and alternative-ID verification. iTunes data is not automatically confirmed, and promotional artwork/audio is never requested or returned.
- Coverage added for provider connectivity without secret disclosure, confirmed iTunes detail attribution, and the candidate-to-confirmation-to-detail path. Exact CI result for the resulting commits is pending.
- This closes the missing iTunes integration path for manual album/digital-edition identification. It does not complete EXT-04 independent Wikipedia/Wikidata, EXT-05 weighted cross-provider ranking, durable alternative-provider batch field enrichment, configurable provider priorities/secrets, or permanent EXT-08 diagnostics.

### Provider terms review (2026-12-22, partial)
- https://support.discogs.com/hc/en-us/articles/360009334593-API-Terms-of-Use (terms last updated 2025-05-27, checked 2026-12-22): release titles, dates, formats, track listings, barcodes and credits are listed as CC0; user data and images have separate restrictions. Displayed content must be no more than six hours older than Discogs and storage may last only as long as needed for the service. Show the required Discogs notice and direct link beside data. Keep API responses transient, do not persist provider payloads or images, and keep user-confirmed identity separate. Durable imported fields remain disabled.
- https://www.theaudiodb.com/docs_terms_of_use.php (terms last updated 2025-01-07, checked 2026-12-22): official API content may be copied/modified, but notices must remain; free access is for development projects and cannot be used to publish app-store apps; third-party material still requires rights. The terms page does not specify a numeric request quota, so keep conservative limits and do not infer unlimited bulk access. Preserve source notices and links, and exclude artwork without verified reuse rights.
- https://performance-partners.apple.com/search-api (checked 2026-12-22): ID-based lookup supports mappings. Artwork, previews and other promotional content may be used only to promote the corresponding store item, with required placement/link conditions; previews cannot be downloaded or cached. Keep Resoneth's Apple integration to identification and text fields; do not retain or show promotional media.
- https://foundation.wikimedia.org/wiki/Legal%3ADeveloper_app_guidelines (checked 2026-12-22): Wikipedia text reuse requires attribution/linking and changes to be marked; redistributed derivatives carry the same-license requirement. Commons image licenses vary by file. Keep article attribution, source revision/page links and image license/credit together; do not treat Commons availability as a blanket image license.
- Existing provider terms, exact free quotas and durable caching permissions still need review before enabling new bulk integrations.
Status: approved plan; partial implementation in progress. The most recent code tip passed Checks #246. The complete EXT-01–09 scope is not yet verified.

### EXT-06 – dílčí implementace evidence polí
Dávka MusicBrainz eviduje výsledek jednotlivých polí v external_fields; nenalezený údaj má 30denní interval, úspěšný 180denní, chyba zůstává ihned způsobilá k opakování. Změna identity ruší evidenci. Ruční načtení interval obchází. Nejde zatím o šest režimů ani obohacování alternativních ID. Existující články a obrázky dávka nadále nepřepisuje.

### EXT-06/07 – ověření alternativních vazeb
Studio umožňuje ruční i dávkové ověření uložených ID Discogs/TheAudioDB/iTunes; výsledek se eviduje jako verification v external_fields, bez ukládání odpovědi. GET /api/v1/discovery/providers vrací pouze názvy a dostupnost konfigurace, nikoli tokeny. Dávkové využití a import obsahu nejsou dokončeny. Kandidát není připraven k akceptaci.

### EXT-06 – alternativní vazby v dávce
Výběr dávky zahrnuje i entity s potvrzeným Discogs/TheAudioDB ID bez MusicBrainz. Ověření respektuje platnost evidence; neukládá obsah odpovědi. Nedostupné vazby zůstávají zachovány. Čekající poskytovatel se zatím přeskočí do další dávky. Import obsahu a nezávislé plánování poskytovatelů zbývají.


### EXT-06/07/08 – obsah potvrzených externích vazeb (průběžný stav)
Studio a detail Encyklopedie načítají údaje na vyžádání z potvrzených ID Discogs, TheAudioDB a iTunes. Náhled je označen poskytovatelem a přímým odkazem. Odpovědi jsou omezené na textová metadata a zůstávají pouze v běhu požadavku a otevřené stránce; neukládají se do článků, evidence úplnosti ani souborů. Obrázky poskytovatelů se nezobrazují. Core sdílí jeden správce požadavků pro kandidáty, ověření vazeb a náhledy, aby se uplatnila společná sazba a jistič. Checks #278 on commit dd8dd2e64e5e996b548f48fa6268960c62d97a6f passed Python (132 tests) and Node/build; Studio browser smoke also passed in #287 after the Studio description update. The overall EXT-01–09 scope remains incomplete.


### EXT-07/08 – stav nastavení poskytovatelů
Studio nově zobrazuje stav aktivace MusicBrainz, Discogs, TheAudioDB a iTunes a nabízí individuální test připojení. Testy používají pevné dotazy, ne údaje z knihovny, a vrací pouze stav a čekání; tokeny zůstávají v soukromé konfiguraci Core. To dokončuje pouze bezpečný základ nastavení. Změny priorit a přihlašovacích údajů přímo ve Studiu, detailní evidence úplnosti a úplná provozní diagnostika zůstávají otevřené.


### EXT-08 – trvalá diagnostika komunikace
Core nyní uchovává nejvýše 1 000 bezpečných událostí komunikace v databázi, takže historie přežije restart. Rozhraní vrací posledních 250, vymazání odstraní i trvalé záznamy. Ukládají se pouze čas, poskytovatel, typ operace, výsledek, HTTP stav, čekání a odezva; žádná URL, hlavičky, payloady ani tajné údaje. Přidán test obnovení po otevření databáze a vymazání. Checks #286 prošlo celé na commit 2966c673a0504496c7e2b3999db71d13b2901487; UI textová úprava na e6fee9ca1ba497e0b6194c7a9bd2bcb67e7f7d1c prošla Pythonem v #287, další kroky CI ještě běží.


### EXT-07 – priority hledání kandidátů
Studio umožňuje měnit pořadí poskytovatelů odděleně pro interpreta, album a vydání. Core validuje, že každý povolený zdroj je v pořadí právě jednou, a ukládá nastavení do databáze. Priorita mění pouze hledání kandidátů; automatické potvrzení MusicBrainz zůstává samostatné. Test pokrývá výchozí pořadí, validaci, trvalé uložení a skutečné předání pořadí hledání. Checks #294: Python a Node/build passed; Studio browser smoke is running.


### EXT-05 – dílčí společné bodování kandidátů
Kandidáti z providerů mají skóre, vážené pokrytí dostupných údajů, seznam potvrzujících polí a významných rozporů. Používají se plánované váhy pro interpreta/název/tracklist/počet/délku/rok/typ/katalogové ID. Chybějící údaje nevytvářejí rozpor ani srážku; skóre se normalizuje podle dostupného pokrytí. Výsledky se řadí uvnitř poskytovatele, potvrzení zůstává ruční. Tracklist, délka, typ a katalogové ID se zatím započtou jen tehdy, když oba zdroje potřebné hodnoty poskytují, což dnes u většiny providerů nenastává. Checks #314: Python tests passed; Node/build and Studio smoke pending.


### EXT-05 – CI oprava skóre kandidátů
Checks #314 a #317 potvrdily chybu TypeScriptu při zúžení volitelných polí shod a rozporů; backendové testy v #314 prošly. Typ kandidáta nyní odpovídá odpovědi Core, která tato pole vždy vrací jako seznamy. Checks #318 na commit `1d1fdcee7eb37667f0bf18664b681638ef794de5` prošly celé: Python testy, Node testy, TypeScript build a Studio browser smoke. Skórování je stále částečné podle dostupnosti dat poskytovatelů a celý EXT-01–09 zůstává otevřený.



### EXT-01–09 – pracovní stav po Checks #320
Odhad vyjadřuje pokrytí schválených podbodů implementací a testy, nikoli míru akceptace nebo připravenost vydání. Čísla jsou orientační a při dokončování se upraví.

| Bod | Odhad | Hotovo | Zbývá hlavně |
| --- | ---: | --- | --- |
| EXT-01 | 55% | Částečný audit API a termínů, omezení zapsána. | Kompletní audit kódu, schématu/migrace, cache a všech zdrojových licencí. |
| EXT-02 | 55% | Více potvrzených externích vazeb, evidence polí s časem/platností, trvalý checkpoint dávky. | Důsledná evidence původu hodnot, zamítnutých kandidátů a nezávislý stav polí napříč zdroji; migrační a ochranné testy. |
| EXT-03 | 55% | Společný správce, limity, čekání/jistič, omezená cache, pořadí kandidátů. | Nezávislé fronty a prokázaný fallback bez blokování ostatních poskytovatelů. |
| EXT-04 | 60% | MusicBrainz, Discogs, TheAudioDB, iTunes a propojení na Wikipedia/Wikidata/Commons/CAA/LRCLIB. | Wikipedia/Wikidata nejsou nezávislou vyhledávací cestou; dokončit další povolené zdroje a jejich licenční práci. |
| EXT-05 | 60% | Vážené skóre, pokrytí, shodná a konfliktní pole, řazení uvnitř zdroje. | Většina kandidátů postrádá vstupní tracklist/délku/typ/katalogové číslo; dokončit tvrdé rozpory, prahy 95/75 a přesná vydání. |
| EXT-06 | 45% | Režimy dávky, evidence úplnosti, kontrola potvrzených alternativních ID, pokračování checkpointu. | Skutečné získávání a bezpečné ukládání/ruční přijetí polí alternativních zdrojů, selektivní rozsah, obnovení automatických identit a test restartu. |
| EXT-07 | 65% | Stav poskytovatelů, bezpečné testy, ruční revize, priority dle typu entity a částečná úplnost. | Konfigurace tajných údajů přes zabezpečený tok, detailní přehled polí a použitelné řízení rozsahu dávky. |
| EXT-08 | 55% | Trvalý omezený log, bezpečné události a vymazání, viditelné čekání/chyby. | Souhrnné počty, bezpečný allowlist hlaviček, úplný retry countdown, evidence User-Agentu a sanitizovaný export. |
| EXT-09 | 50% | Nové integrační/regresní testy, dokumentace a opakovaně zelené CI #318–320. | Kompletní migrace/regrese podle AC-EXT-01–14, testy obnovy a zátěže, závěrečný audit a akceptace vlastníkem. |

Orientační průměr bodů: **56% implementační pokrytí**. To neznamená 56% hotový produkt; klíčový import alternativních dat a závěrečná akceptace chybí. Checks #318, #319 a #320 prošly na uvedených commitech; poslední běh #320 odpovídá SHA f4c4ef1abcb13d35c163b22f04bbc882734ad52c. Žádný NAS deployment ani merge do main.

### EXT-01–09 – kontrola po pěti pokračováních
Odhad pokrytí implementace, nikoli akceptace. EXT-01 55% (0), EXT-02 55% (0), EXT-03 56% (+1), EXT-04 60% (0), EXT-05 60% (0), EXT-06 48% (+3), EXT-07 65% (0), EXT-08 55% (0), EXT-09 51% (+1). Průměr 56,1% (dříve 55,6%). Přibylo rozlišení retry/expired jednotlivých vazeb a regresní test, oprava výběru poskytovatelů vydání. Pokus sjednotit minimální konfiguraci pod správce způsobil tři selhání testů; původní cesta obnovena v c7ecd02fa76c24ca1b9ad7c89d1da0dddddbc915, Checks 51167560122 a Windows 51167560178 PASS. Commit 4d7cd5d9600592131ef5ee93892a441ede956c25 předává nastavené priority také dávce s více poskytovateli; CI dosud neověřeno. Nezávislé fronty, jednotná minimální konfigurace a trvalé obohacení alternativními zdroji stále chybí. Bez nasazení a merge.

### EXT – druhá série pěti pokračování
Pracovní odhad implementace (nikoli akceptace): EXT-01 55% (0), EXT-02 60% (+5), EXT-03 56% (0), EXT-04 63% (+3), EXT-05 60% (0), EXT-06 58% (+10), EXT-07 65% (0), EXT-08 55% (0), EXT-09 53% (+2). Průměr 58,3% oproti 56,1%. Potvrzené alternativní identity: detailní evidence, Discogs omezená faktická cache 6h, zobrazení chybějících polí s atribucí, expirace při startu a otevření encyklopedie. c9929e0 Checks 51170136129 a Windows 51170136171 PASS. Nový commit 26ad527a7a401c993d520b627009e6f1878d0c38 přidává minutové čištění a nezávislé hledání kandidátů Wikidata CZ/EN s testem; CI neověřeno. Zbývá potvrzení QID, UI, nezávislé získání článku Wikipedia, integrace do dávky, úplná ochrana cache při změně ID a zálohách, nezávislé fronty a praktická akceptace. Bez nasazení a merge.

#### EXT-04/06 – nezávislá Wikimedia cesta
Potvrzené Wikidata QID lze získat bez MBID, článek CZ/EN s revizním odkazem se ukládá odděleně od ručních údajů. Dávka zahrnuje i samostatné QID, respektuje platnost článku a při chybě Wikimedia pokračuje další položkou. Testy simulují poskytovatele; praktické ověření dosud neprovedeno. Nezávislé fronty všech poskytovatelů zůstávají otevřené.

#### EXT-03/08 – izolace transportu
MetadataManager poskytuje omezené paralelní volání nezávislých poskytovatelů (max. 4), zachovává samostatný rate limit a circuit breaker. API provider-status vrací aktivitu, počet selhání a skutečnou zbývající čekací dobu bez tajných údajů. Trvalé fronty a integrace paralelního volání do dávky zatím zbývají.

#### EXT-03/06/08 – paralelní detail a čekající evidence
Obohacování alternativních potvrzených identit používá paralelní manager. Čekání se ukládá do external_fields jako pending s termínem dalšího pokusu, dočasná chyba respektuje retry. Další inkrementální dávka nebo režim opakování může položku znovu zpracovat; automatický plánovač opakování po dokončení dávky zatím chybí. Studio zobrazuje živé stavy a zbývající čekání. Test persistence doplněn, CI čeká.

#### EXT – třetí série pěti pokračování
Odhad implementace: EXT-01 55%, EXT-02 62%, EXT-03 65%, EXT-04 70%, EXT-05 60%, EXT-06 68%, EXT-07 68%, EXT-08 62%, EXT-09 56%. Průměr 62,9% (předchozí série 58,3%, 56,1%; výchozí 55,6%). Nejde o akceptaci. CI 888a8bd: 148 Python a 6 JS testů, build a Windows PASS, browser FAIL na touch seek. Nová změna čeká v testu na HTTP odpověď bez oslabení kontroly. Minutový plánovač obnovuje splatné detailní požadavky po restartu, max. 20 entit na průchod; neřeší všechny poskytovatele ani konečný limit počtu pokusů. Nové CI neověřeno. Bez nasazení.

#### EXT-03/06/08 – omezení opakování
Trvalá evidence skutečných neúspěšných detailních pokusů podle entity, poskytovatele a potvrzeného ID; po šesti chybách automatický plánovač položku vynechá. Studio zobrazuje čekající, chybné a vyčerpané požadavky a umožňuje ruční reset. Čekání na rate limit se nepočítá jako selhání. Test persistence doplněn. CI a praktická akceptace dosud neověřeny; ostatní typy externích operací ještě nepoužívají tento mechanismus.

#### EXT · porovnání vydání a nezávislé opakování / edition comparison and retries

Vývoj na dev po 313115e. Odhad implementace před CI podle jednotlivých oblastí EXT-01 až EXT-09 je 55, 85, 81, 83, 92, 84, 80, 87 a 82 %. Prostý průměr je 81 %. Praktická akceptace zůstává otevřená.

- Porovnání pracuje s krátkodobým náhledem a kontrolou změny místní knihovny. Pro nový údaj o nosiči a katalogovém čísle je potřeba nová indexace. Automatické propojení vyžaduje jediné přesné vydání MusicBrainz a silnou shodu. Ostatní zdroje vyžadují ruční potvrzení.
- Každá aktivní alternativní služba má samostatný průchod až 20 splatnými detaily. Opakování ručního požadavku má třísekundové okno po čekání v manageru. Nepřerušuje rozpracovaný požadavek.
- New checks cover incomplete remote track lists, ordering, individual durations, Unicode, rejection, restoration, changed automatic identities, concurrent retries and sanitized diagnostics. The backup excludes temporary Discogs field values. Credentials remain in the Core environment.
- Remaining work includes review of provider permissions and live quotas, legacy direct calls outside the shared scheduler, real reference albums and multi-service load and restart acceptance. No deployment, stable merge or release.

#### EXT-03/06/08 · sdílené řízení HTTP / shared HTTP scheduling

- Jeden aktivní HTTP požadavek na službu. Vyhledávání, testy připojení a přímé načítání v encyklopedii používají stejné omezení. Čekání na obsazenou službu v manageru nezvyšuje počet chyb. Při dočasné chybě se použije delší z hodnot Retry-After a 15, 30, 120, 300 či 900 sekund podle počtu selhání.
- Omezení HTTP jsou v paměti procesu. V SQLite se nadále ukládají termíny odložených detailů a pozice dávky. Obnova používá poslední zpracovaný klíč. Nové údaje před touto pozicí zpracuje následná dávka.
- TheAudioDB documents 30 free requests/minute at https://www.theaudiodb.com/free_music_api and MusicBrainz documents one request/second at https://musicbrainz.org/doc/Web_Service. Core uses a two-second minimum interval for both. These rate checks do not establish redistribution rights.
- The current service status and scoped batch operations are independent of Studio layout. Future [S06 comparisons](UI_NEXT_S01-S09.md) can reuse these operations. No E01–E06 UI implementation started.

#### EXT-01–09 · provozní nastavení a vyhodnocení / service controls and evidence

[Service setup](EXTERNAL_SERVICES.md) records provider-specific limits, source references and retention boundaries. [Acceptance](ACCEPTANCE_0.7-0.9.md) maps the 14 practical checks to existing evidence and open tests. Optional service settings persist in SQLite. Credentials remain server-side. The coverage API separates link counts from per-field states. Confirmed-ID text requests run concurrently. Artist discography previews use a bounded, ordered fallback and discard results after identity changes. The UI concept remains a separate approved direction. Live credentials, physical playback and NAS-scale verification remain open.


## 2026-12-23 — Alpha.9 Unified Experience
Owner approved [V01–V11 and E00–E06](UI_ALPHA9_V01-V11.md) as the next web GUI implementation scope. This supersedes conflicting earlier UI stage proposals. Alpha.8 was the implementation baseline; alpha.9 implementation is in progress with green Checks #376. Full scope audit and owner acceptance remain pending. Preserve current History/statistics and themes; smart playlists, intelligent/AI selection and infrastructure expansion deferred. No deployment, merge or release authorized. All new AC-V checks pending.


## 2026-12-23 — Alpha.9 revision 2
Next approved design: [revision 2 E07–E14](UI_ALPHA9_V01-V11.md). This supersedes conflicting GUI and encyclopedia retention goals; preserve provider-specific rights. See [current candidate and acceptance evidence](ACCEPTANCE_0.7-0.9.md).

## 2026-12-24 · Alpha.11

E00–E10 · [Audit FIX-01 až FIX-81](ALPHA11.md) a [ověření AC01–AC16](ACCEPTANCE_0.7-0.9.md). Stav implementace a fyzické akceptace se eviduje odděleně. / Implementation and physical verification have separate status. No release authorization.
