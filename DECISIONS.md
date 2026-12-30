# Rozhodnutí / Decisions

**[Alpha.19 B · stav / evidence](docs/ALPHA19_B.md)** · 0.9.0-alpha.19 na dev; SQLite v8, protocol 1. [Thor candidate & rollback](docs/ALPHA19_THOR.md). Praktická akceptace a nasazení pouze vlastníkem. / Candidate requires both exact-SHA checks. No merge, tag or release.

**Aktivní plán / Active scope 2026-12-30** · [alpha.19 Stabilization & Refinement](docs/ALPHA19.md) · [A/B](docs/ALPHA19_HANDOFF.md). E00 schváleno. Sdílený editor, sedm kroků, Singles bez přepisu. SQLite v8, protocol v1, dev only. Alpha.18 is the implementation baseline. Older scope and step counts are historical where superseded.

Schváleno 2026-12-19. ARCHITECTURE.md je konsolidovaná specifikace; pozdější rozhodnutí mají přednost před staršími návrhy.

1. Personal-first, audio first, performance first, local first, non-destructive by default, independent playback, standard Linux. Veřejný repo pouze bonus, žádný závazek veřejné podpory.
2. Žádné Volumio v cílovém systému. Původní SD zachovat pouze pro návrat při vývoji. Oba Allo Boss PCM5122 ponechat, případně později Pi4 v hlavním playeru. SMB, MPD/ALSA, bez volume na Pi, bez Signal Path, adaptivní RAM cache, základní audio test.
3. Core Master Queue, krátká lokální MPD queue, Core outage dohrát/zastavit; restart čeká na Play první skladby, žádný autoplay; transfer mezi nezávislými zónami bez synchronizace.
4. Knihovna preferované vydání, metadata/obaly automaticky, žánry normalizovat DB s volitelným zápisem, thumbs pouze skladby, analýza chybějících údajů na pozadí.
5. Skip nikdy nesnižuje oblibu, dislikes mimo všechny random režimy, historie + hodnocení, adaptivní diversity, kvalita jen filtr, AI playlisty/doporučení/preference/vztahy, auto pokračování podobnou hudbou. Dynamický počet playerů.
6. Playback/Studio, standardní odkazy, URL player, aktuální/poslední skladba, Quick Play vždy volba, landscape PC/touch, portrait mobil primárně Playback, Studio dostupné bez samostatného GUI, CZ/EN dark/light/custom, LAN bez loginu. UI analytics default off, identita klienta vs cílový player, všechny Playback akce a zásadní Studio, bez GPIO. LCD současné info, GPIO17 short play/pause, long nahradit frontu náhodnou a hrát. Windows Player později.
7. Prvotní indexace celé knihovny před analýzou. DR Loudness War/TT DR, zachovat existující, doplnit chybějící, přepočet na vyžádání. Incoming automaticky analyzovat, import vždy ručně schválit, podezřelé označit a čekat, dávkové schválení nebo explicitní spuštění zápisů. Jednotné diskové číslování, pravidla odvodit a vylepšit. Remote Worker později, hlavně počáteční analýza, hudební charakteristika až po něm.
8. Source a persistent fyzicky oddělené; zálohy výhradně v gesci NAS (ověřit SQLite konzistenci). Párovací kód, ruční Player/OS update ze Studio, Pi bez GitHub, bez auto rollbacku, poslední telemetrie + významné události, ZIP diagnostika, restart/vypnutí/config/update, Studio + nenápadné Playback varování. Seth používá Core metadata.
9. Jeden public monorepo, main/dev/příležitostné feature/fix, společná release a komponentové verze, CZ/EN dokumentace, source ZIP + Docker build, skript Pi, image/instalátory jen podle vlastních potřeb. Apache 2.0 preferována po auditu závislostí, zatím není udělena licence. 
10. Název Resoneth a slogan schváleny; podobné ochranné známky Resonet (EU 018022375, překryv audio/software) a RESONETI (EU 019217705) znamenají potenciální riziko, nejde o právní clearance; nekomerční použití není automatická výjimka. Branding centralizovat pro případ přejmenování.

Otevřené: MPD cache a přesná konfigurace, gapless/bit-perfect/DSD test, DR algoritmus a licence, DSD analýza, lossless heuristiky, touch toolkit, Windows backend, DB/protocol schema, update signing, bezpečnost LAN, SQLite záloha, přesná pravidla tagů a názvů. Pracovní hodnoty 128/256 MiB cache, 10/5 queue, 1.5s long press, telemetry intervals a výkonové cíle nejsou změřené ani neměnné.

## 2026-12-20 — Stage 1 baseline
Core indexes library exclusively; MPD uses local file URIs over Unix socket, no local index. 128 MB input cache accepted on Sokar. Separate audio/control/storage health; never restart MPD solely for control timeout while ALSA runs. Native MPD restores paused position; final Core restart policy unchanged. See docs/PLAYER_SETUP.md for verified results and limitations.

## Stage 2 development preview
Initial Core/Agent/Control implementation in dev. SQLite schema v1 and WS protocol v1; working choices and acceptance gaps in docs/CORE_PLAYER.md. No changes to the verified audio template.

## Stage 2 practical acceptance
Single-player NAS/Core/Agent baseline accepted; retain audio configuration. See docs/ACCEPTANCE_0.2.md. Multi-player hardware validation remains pending. Version 0.2.0 is the single-player reference baseline.

## 0.2.1 — Web Playback refinement
Compact player, independently scrollable queue and four context/search tabs; search additions offer track/album/artist with append or insert, no automatic replacement. Artist scope matches track or album artist; album scope remains album + album artist. Use only indexed metadata; external enrichment and touch UI deferred. Physical acceptance pending.

## 0.2.1 — follow-up refinement
Initial 0.2.1 NAS acceptance: owner confirmed 12/12 checks. Show source format in hero, ALSA output in track details, and one emphasized player selector. Next: non-destructive search selection, current-queue shuffle, optimistic queue moves and drag/drop. Re-test after changes. Future lyrics and Czech AI translations on demand only, persistent reuse subject to source licensing; metadata enrichment before local touch UI.

Queue expansion loads all entries in revision-checked pages of 200; default pagination remains. Shuffle permutes upcoming entries once on activation; disabling retains resulting order. Manual moves use serialized revision-checked writes. Expanded drag has no automatic edge scrolling yet.

## 0.2.1 — second follow-up
Owner approved reversible shuffle: persist entry-ID baseline in queue context, restore upcoming entries only, preserve additions/removals and relative manual moves. Legacy shuffled queues cannot recover an absent baseline. Remove upcoming entries only, preserving current playback. Remove unsolicited whole-library shortcut. Fixed 48px virtual rows, four concurrent page requests, pointer preview and edge scrolling. Browser performance and touch acceptance pending.

## 0.2.1 — explicit Stop
Pause preserves position and protected prefix. Explicit Stop resets cursor to zero and unlocks all entries without changing order; Play locks the current entry again. Persist explicit reset in queue context, distinct from boot/reconnect or natural end. No return-to-current button requested. Practical acceptance pending.

## MPD-002 — process crash
Reference player MPD 0.24.4 exited with SIGSEGV after approximately five hours. Agent remained running; storage and DAC were available at diagnosis. Repeated undervoltage was observed, but causality is unknown; no backtrace available. Install a systemd recovery drop-in (Restart=on-failure, 5 s delay, five starts per 60 s). Do not restart on socket timeout alone. Recovery and root cause remain separate; physical crash recovery requires verification.

## UI-004 — queue follow
Owner reported delayed/missing scroll on Play and natural advance. Schedule follow before applying it in ordered layout effects; wait for matching queue revision/page, follow on resume, cancel pending follow on manual interaction. Unit regression coverage; browser acceptance pending.

## Queue regression fixes
Insert-next while shuffled is restored before the first still-upcoming entry in the sequential baseline (or at the beginning after explicit Stop). Explicit Stop discards any pending transfer seek. Regression checks use a deterministic reversed shuffle and verify pause/resume and zero-position restart. Physical acceptance pending.

## MPD recovery — local queue reconciliation
After Agent start or observed MPD control failure, verify ordered filenames and remap MPD IDs without changing playback when the window matches. If a stopped/paused window differs, invalidate local revision and let Core refill without autoplay. Defer repair of unknown actively playing audio until it stops. No service restart on control timeout. Physical acceptance pending; a restart entirely between polls may escape detection.

## 0.2.1 — combined acceptance
All three follow-up code commits passed CI. Record prior acceptance and MPD incidents in docs/ACCEPTANCE_0.2.1.md. MPD 0.25.2 is an isolated experiment, not installer default. Finish combined Core/Agent/audio acceptance before release; metadata and Sokar touch follow.

## 0.2.1 — UI-005
Jediné tlačítko Rozbalit/Sbalit v záhlaví fronty; zachovat existující obnovu pozice a blokování při načítání či úpravách. / Single expand/collapse control in the queue header; retain scroll anchoring and loading/edit guards. Practical acceptance pending.

## 0.2.1 — UI-006
Web now-playing polling 500 ms (previously 1800 ms), immediate refresh after transport and queue commands, isolated timeline animation at 100 ms and remount on queue entry change. Transport no longer forces full queue reload; revision/total changes still trigger it. Agent observation remains 2 s during MPD stability experiment; automatic transition latency remains bounded by upstream observation plus web polling, not measured yet. / Cílená optimalizace webu bez změny Agentu; praktická odezva a zatížení čekají na ověření.

## 0.2.1 — UI-007
Player Library tab shows matching tracks only after a meaningful search; empty or punctuation-only input does not browse the entire catalog. Hide stale results during query/page changes. Keep track/album/artist add menu and contextual artist/album panels; full library management belongs to Studio. / Knihovna Playeru pouze pro hledání skladeb; správa knihovny ve Studio. Practical acceptance pending.

## 0.2.1 — UI-008 (supersedes UI-005)
Always show the entire virtualized queue without user paging or expand/collapse. Keep internal 200-entry requests in batches of up to four, revision checks, auto-follow and queue editing. / Trvale rozbalená virtualizovaná fronta; interní dávkové načítání zachováno. Practical acceptance pending.

## 0.2.1 — UI-009.1
UI-007 and UI-008 accepted; UI-006 manual transition still slow, automatic transition unverified. Add monotonic timing for successful manual transitions in Core and sync/playid in Agent; fixed labels and durations only, no identifiers or paths. No playback behavior, protocol or audio configuration changes. Timing is local diagnostic output, not acoustic latency; physical measurement pending. / Diagnostika odezvy bez změny přehrávání; nasazení až po testu stability.

## 0.2.1 — UI-009.2
Cursor-only transport revisions update the queues row atomically with revision CAS, preserving queue entries and mode. Stop, select/next/previous and Play after Stop retain existing synchronization semantics. Regression test forbids entry writes and checks stale revision and context. / Změna pozice bez přepisu položek; Agent beze změny. Practical timing pending.

## 0.2.1 — UI-009.3
Agent-only select_local command verifies existing revision, target mapping and optional expected current entry, uses playid and confirms status before recording explicit history. No automatic retry or queue rebuild. Core does not call it yet; integration must reconcile cursor/revision and uncertain outcomes. / Přímý přechod připraven v Agentu, bez nasazení.

## 0.2.1 — UI-009.4
Agent advertises select_local in state envelopes; absent capability retains legacy transport. Active synchronized forward targets within local_remaining use verified explicit selection and existing revision, then set_cursor. Backward, stopped and outside-window selections retain sync/play. No fallback after attempted local selection: later observed state reconciles ambiguous outcomes. Integration regression checks Next and Previous. / Rychlá cesta pro dostupné dopředné cíle; bez nasazení.

## 0.2.1 — UI-009.5
Selection transport returns enriched now-playing state (existing state fields retained); frontend accepts it immediately, discards older in-flight polls, freezes timeline ticks during selection and preserves hero readability. Synchronous action guard prevents duplicate commands. Integration test simulates acknowledgement failure after applied local selection, without retry. / Bez nasazení; praktická odezva neověřena.

## 0.2.1 — UI-009.6
Final review: freeze displayed progress even when polling updates elapsed during a pending selection; use the latest observed session elapsed for explicit skip history and reject a stopped state before local selection. Remaining limitations: backward/outside-window transitions use legacy sync; natural MPD transitions are not atomic with command validation; real hardware and browser timing pending. No deployment until stability acceptance.

## 0.3.0-alpha.1 · Library & Studio
D-01 Album → Release → stávající skladba. D-02 interní katalog, soubory pouze pro čtení. D-03 hlavní žánr, podžánr a aliasy. D-04 nedostupnost místo mazání. D-05 zálohy Synology, kontrola konzistence před migrací. D-06 přepínatelné dlaždice a seznam, tabulka skladeb.
Core owns the derived catalog. Keep v1 track IDs and playback protocol, with no tag writes, Agent changes or automatic deployment. See [prototype scope](docs/STUDIO_0.3.md).

## 0.3.0-alpha.2
Album otevírá skladby jednoho vydání. Samostatná vydání a původní členění dat zůstávají. Žánry se mění jen interně.
SQLite v3 retains the v2 catalog and user data. Core owns selection expansion and retries failed job finalization. See [Studio](docs/STUDIO_0.3.md).

## 0.4.0 · Osiris LCD
Samostatná volitelná služba čte MPD a ověřuje pořadí skladby proti Core. Audio zůstává nezávislé.
Opt-in [display](docs/OSIRIS_LCD.md) uses system Python and the existing player contract. No global count from the local MPD window.

## 0.4.0 · OS-08B GPIO
GPIO17 active-high, 50 ms kernel debounce, unchanged bias, opt-in Agent module, one action on release. Long press random/replace deferred. Shared Agent command lock and Core guard fence both transfer participants; uncertain guard persists, reconnect reconciles before release. Offline only verified local playback after capability negotiation; no queue mutation. / Volitelné tlačítko, bez změny LCD; kompatibilní Core nutný pro aktivaci. See [GPIO](docs/OSIRIS_GPIO.md); practical acceptance pending.

## 0.4.0 · OS-09
Přesun zachová celou frontu a duplicity, nový cíl vyžaduje souhlas s nahrazením neprázdné fronty.
Zdroj po předání ponechá vlastní frontu. SQLite v3, dočasná rezervace v settings, bez automatického Play při obnově.
[Handoff](docs/OS09_TRANSFER.md) uses revision-bound consent, a staged MPD window, GPIO guards and an atomic destination commit. Paused destination capability required for silent paused handoff.

## 0.5.0-rc.1 · Sokar Touch
Volitelná místní služba je vázaná na UUID přehrávače. Příkazy ověřuje Core, při výpadku se neopakují. Náhodná náhrada bez autoplay. Spořič a externí přístup k fotografiím vyžadují zapnutí ve Studiu.
Core owns the queue and prepares attributed images. No Agent, audio or touch input changes. See [Touch](docs/SOKAR_TOUCH.md).

## 0.5.0 final acceptance
Cog/WPE DRM and separate loopback HTTP service accepted. Tested clone DSI uses opt-in I2C/uinput bridge; preserve working boot configuration. Explicit pointer slider replaces native range event ordering. Ambient opt-in, Wikimedia Commons, one latest cached photo per display (Core and local), not the earlier proposed multi-image cache. Owner waived remaining ST-08F tests; see docs/ACCEPTANCE_0.5.md. No Agent, schema or protocol changes in final promotion.

## Windows Player · WP-00
Schváleno: C#/.NET, WPF + WPF UI, malé okno podle Sokar Touch, bez hlasitosti, režimy Shared/Exclusive.
Cache 500 MB, nejvýše aktuální + 10, po ukončení smazat. Offline historie odděleně.
Technical preview: NAudio + Windows Media Foundation, protocol v1. DSD and gapless remain open.
See [Windows](docs/WINDOWS.md). No license grant or production deployment.

## 2026-12-22 — approved next batch
All D-01–D-12 approved with D-03 amendment: read-only by default, prepare future safe tag write-back. See [authoritative batch plan](docs/PLAN_0.7-0.9.md) for scope, precedence, no-AI/no-paid constraint and execution boundaries.

## 0.7 · identity and edits / identita a opravy
SQLite v4 retains track UUIDs and queue references. Compute SHA-256 in 1 MiB chunks on new/changed files or full scan. Exclude native FLAC metadata, DSF trailing tags and common MP3 ID3 blocks. Other formats use whole files. Match only a unique absent old path to a unique new signature. No guessing between copies. Establish baseline before moving files. Same path is assumed to be the same track for opaque formats. Changed native FLAC, DSF and MP3 payloads are quarantined as unavailable. Studio keeps per-field edits over scanned source values and validates the preview again in one transaction. Raw issues still describe source tags.

## 0.8 · sources / zdroje (historical, superseded by alpha.5)
Core alone looks up an explicit MBID. Confirm a preview before displaying cached MusicBrainz data. Use selected core facts only ([license](https://musicbrainz.org/doc/About/Data_License), [API](https://musicbrainz.org/doc/MusicBrainz_API), reviewed 2026-12-22). Non-commercial use, descriptive User-Agent, single process, at least 1.1 s between calls. No ratings, annotations, third-party lyrics or remote photos. Manual Czech fields precede English and neutral external facts. Local artist.jpg and UTF-8 lyric sidecars next to audio. Keep lyrics private. Automatic discovery and additional providers pending.

## 0.9 · operations / správa
Optional build field on v1 state envelopes. Older players remain supported and unreported versions stay unknown. Explicit latest stable release check only. No remote installation. Diagnostics use an allowlist. Snapshot and restore require local operator access, never a public download or remote replacement. Synology backup remains necessary. Statistics aggregate event elapsed values, grouping combined mapped genres once per event and dates in UTC.

## 2026-12-22 · audit 0.9.0-alpha.4
- Při přebalení MP3 může FFmpeg změnit délku a obsah úvodního servisního rámce Info i při shodě dekódovaného zvuku. Po ověření hlavičky, délky, značky a dalšího rámce se Info/Xing vynechává. Starší vývojové otisky MP3 se při příštím skenu přepočítají.
- Keep an edition key on exact membership moves. Keep manual group identity only for a complete unambiguous rename. No automatic transfer of notes between ambiguous matches. Edited fields survive reindexing. Uploaded images stay inside the Core backup. Confirmed MusicBrainz facts can optionally refresh on access after 30 days.
- Pilot Trimenor used one continuous session. The earlier TR-03 audit was not found in repository commit search. No duplicate audit archive or runtime dependency added. Schema assertions in Python and Playwright and the standalone Windows project source list must change with their contracts. [Test evidence and limitations](docs/ACCEPTANCE_0.7-0.9.md).

## 0.9.0-alpha.5 · dokončení encyklopedie / opt-in discovery
Owner selected follow-up D-01, D-02, D-03 and D-05 only (separate numbering from the original batch). No paid services, AI, tag writes or deployments. Studio requires a user action for search, batch identification, enrichment and lyric lookup. Default batch mode suggests only. A stricter optional mode links one exact release plus related entities atomically. No automatic fuzzy matching or replacement of conflicting IDs. Explicit previews remain available. No complete discography, native panels, system updater or extended identity work in this change.

Core sends names to [MusicBrainz](https://musicbrainz.org/doc/MusicBrainz_API), including names derived from folders when tags are absent. It sends confirmed IDs to retrieve relationships and [cover thumbnails](https://musicbrainz.org/doc/Cover_Art_Archive/API). [Wikidata](https://www.wikidata.org/wiki/Wikidata:Data_access) links to Czech then English Wikipedia. Keep revision attribution and mark abridged text under [Wikimedia terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use). [Commons](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) images require supported metadata. Respect individual rights to covers and lyrics. [LRCLIB](https://lrclib.net/docs) receives track, artist, album and duration only on request. No permanent external lyrics. Private LAN use only. No rights to redistribute media inferred from API access.

## 2026-12-22 · koncepční poznatek: Player / Library / Studio

**Stav: předběžně odsouhlasený cílový návrh organizace webového rozhraní; nikoli schválení implementace.**
Vlastník při probíhajícím ladění řady 0.7–0.9 připomíná dřívější dohodu: část funkcí již existuje, ale jejich umístění v rozhraní nemusí odpovídat zamýšlenému rozdělení. Konkrétní rozdíly proti aktuálnímu kódu zatím nebyly ověřeny. Tento záznam nemění rozsah ani priority [schválené dávky](docs/PLAN_0.7-0.9.md), nepřerušuje akceptaci a není pokynem k okamžitému refaktoringu. Starší dvoudílné uspořádání v ARCHITECTURE.md a UI-007 popisuje dosavadní koncepci; případné nahrazení aktivní specifikace až při schválení realizace.

### Cílové odpovědnosti
- **Player:** aktuální skladba, ovládání přehrávání, stav, fronta a výběr zařízení.
- **Library / Knihovna:** výběr hudby k poslechu – interpreti, alba, skladby, žánry, kompilace, oblíbené a uložené playlisty. Přehrávací akce směřují na aktuálně zvolené zařízení. Katalog je společný, ne samostatný per player.
- **Studio:** práce nezávislá na aktivním přehrávači – tvorba a editace playlistů, interní metadata a tagy, žánry a aliasy, vydání, obaly, indexace, audit a údržba, historie/statistiky, správa zařízení a nastavení. Budoucí evidence fyzické sbírky patří sem; nejde o schválení její implementace. Je možné sdílet detail interpreta/alba/skladby a nabídnout přechod z Library do odpovídajícího editoru Studia.

### Hybridní cílení akcí
- Player a Library sdílejí viditelně zvolený přehrávač; běžné operace nevyžadují další výběr cíle.
- Zachovat všechny tři existující operace: Přidat do fronty; Přehrát jako další; Vyčistit frontu a přidat (bez autoplay). Dostupné na příslušných úrovních katalogu a u playlistů.
- Doplňková kontextová akce „Odeslat do jiného přehrávače“ umožní jednorázově zvolit jiný cíl a příslušnou operaci; nemění aktivní zařízení ani jeho kontext. Konkrétní ergonomické provedení se teprve posoudí.
- Změna zařízení zachová otevřený katalog, vyhledávání, filtry, řazení a pozici. Klient si pamatuje vlastní zvolený player; výběr není globální stav Core. Každý příkaz má explicitní ID cílového zařízení. Studio není závislé na tomto výběru.
- Nedostupné zařízení nezablokuje společný katalog; nedostupné/neproveditelné akce mají jasnou zpětnou vazbu. Nikdy automaticky nepřesměrovat příkaz na jiný player.
- Znovu použít stávající API, katalogové a frontové komponenty, nehromadit duplicitní implementace. Zachovat stávající funkce, identitu dat, nezávislé fronty a ochrany souběhu. Sokar Touch zůstává svázaný s místním zařízením.
- Minipřehrávač, vysouvací panel fronty, automatický Follow Me a odesílání na více zařízení zároveň jsou odloženy.

Při pozdějším schvalování realizace nejprve porovnat aktuální navigaci a umístění existujících funkcí s tímto cílem, identifikovat nejmenší potřebné změny a připravit praktické testy dvou souběžných klientů a dvou nezávislých přehrávačů, jednorázového cílení, nedostupného cíle, zachování filtrů a všech tří frontových operací. Není předem stanovena verze ani termín.

**EN summary:** Owner provisionally agreed on a three-part web UI: Player (current device and queue), Library (shared catalog with playback actions targeting the selected device), Studio (device-independent library and system administration). A hybrid action menu allows a one-off alternative target without changing client selection. Preserve independent client context, existing queue semantics and shared components; no silent target fallback. Mini player and other expansions deferred. This is a design/acceptance observation only, not implementation authorization or a change to the active batch scope.

## 2026-12-22 · alpha.6 · první vlna / first pass

Po akceptaci alpha.5 uživatel schválil společnou úpravu Core a webu. Předchozí poznatek o rozhraní se tím v tomto rozsahu mění na rozhodnutí. Knihovna slouží k poslechu, Studio ke správě nezávislé na zařízení. Statistiky jsou dostupné v obou. Cíl v Knihovně a Přehrávači je společný. Výjimka platí pro jediné odeslání. Nedostupný cíl se automaticky nenahrazuje. Změny klientů, tlačítka a spořiče zůstávají odložené.

Approved Core/web split and shared client target with explicit one-off overrides. Temporary provider tracing uses bounded memory and no request bodies. Revisit retention after field diagnosis. No native client deployment or release approval.


## 2026-12-22 · cílová koncepce nové generace GUI S01–S09

Vlastník schválil koncepční směr a vizuální reference S01 rev. 2 a S02; autoritativní [specifikace S01–S09](docs/UI_NEXT_S01-S09.md) obsahuje rozhodnutí, širší globální navigaci, objektový editor, volitelný přenos hodnot, ruční porovnání externích dat, redukci žánrů a pevný Přehled. Pro cílovou budoucí navigaci rozvíjí a nahrazuje odpovídající organizační část staršího koncepčního poznatku Player/Library/Studio výše; realizovaná alpha.6, hybridní cílení a bezpečnostní kontrakty zůstávají platné. Návrhové etapy E01–E06 nejsou schválenou implementací. Aktuální dávka 0.7–0.9/EXT-01–09 se nemění. Žádné datum, verze, nasazení ani release nebyly schváleny.

EN: Approved future UI concept and two visual references recorded; proposed implementation stages require separate approval. No change to active development scope or current contracts.

## 2026-12-23 · Studio S01/S02

Zahájit základní pracovní plochu podle schválených maket, zachovat původní přehled, Player a Knihovnu. Editor používá stávající API katalogu, encyklopedie a správy metadat. U jednotlivých skladeb ukazuje rozdíl přímo ve formuláři a při uložení kontroluje serverový náhled a potvrzovací token. Hromadné změny mají samostatný krok potvrzení.

Scope limited to the Studio foundation. No deployment, identity merges, media writes or wider E01–E06 approval.


## 2026-12-23 · GUI-01–13 / Studio Preview

Schválená implementace první funkční verze podle revize [S01–S09](docs/UI_NEXT_S01-S09.md). Vlastník má zpravidla jednu edici, proto se naviguje přes album. Získání údajů má vyžadovat jednu akci a diagnostika má vlastní stránku. Původní omezení na kostru S01/S02 je historické.

One album by default, separate stored release identity, direct lookup and explicit confirmation. No deployment or merge approval.


## 2026-12-23 — Alpha.9 Unified Experience
Owner approved [V01–V11 and E00–E06](docs/UI_ALPHA9_V01-V11.md) as the next web GUI implementation scope. This supersedes conflicting earlier UI stage proposals. Alpha.8 remains the implementation baseline; alpha.9 is not implemented or accepted. Preserve current History/statistics and themes; smart playlists, intelligent/AI selection and infrastructure expansion deferred. No deployment, merge or release authorized. All new AC-V checks pending.


## 2026-12-23 — Alpha.9 revision 2
Owner approved revision 2 E07–E14: persistent selected encyclopedia information, not search dumps; no blanket expiry; explicit save and refresh, provider-specific rights, full lyrics tab and language variants. AI translation/research deferred. See [authoritative scope](docs/UI_ALPHA9_V01-V11.md#revize-2--e07e14-schválený-koncepční-cíl-2026-12-23).

### E11/E12 implementation decisions
Zachováváme schéma v5 a prioritu ručních hodnot. Nevybrané návrhy zůstávají pouze v paměti. Trvalý obsah a krátká mezipaměť poskytovatele mají oddělené ukládání. Automatické opakování na pozadí při poslechu je vypnuté. Touch je určen výslovným profilem, výchozí je Sokar.

EN: Reuse v5, separate selected articles from temporary provider caches and avoid scheduled provider requests. Touch uses an explicit profile. See [storage and provider contracts](ARCHITECTURE.md).

## Sokar Touch visual refinement / Vizuální úpravy (2026-12-23)
Owner approved ST-01–09, ST-11, ST-13–16. Eight controls in one row, web's 100 glyph, larger cover, clearer metadata and active states, DSD source format, local 24-hour clock, compact queue position, ambient title only with two-line limit and 18px inset, existing brand in upper right. ST-10 excluded (physical bezel); ST-12 Czech translations deferred. Photo provenance remains stored; applicable license obligations still apply to distribution. No Core, protocol, audio or input changes. Browser regression checks at 800×480 and 1024×600 added; CI and physical acceptance pending. / Schválené vizuální úpravy bez změny audia, Core a protokolu; fyzická akceptace a CI čekají.

## Sokar Touch follow-up ST-01 rev.2, ST-17–21
Physical acceptance of 05c0a62: 17 OK, ST-01 NOK (border), ST-11 unverified; all five functional checks OK. CI 51413119520 PASS. Dashed rectangular 100 button; silent successful commands, retain in-flight guard and errors without busy dimming. Player logo opens local power dialog, cancel or direct poweroff/reboot; ambient logo remains passive. Loopback POST with existing origin/header validation, strict action allowlist and one-shot guard; dedicated polkit logind authorization, no shell or Core changes. Physical power and visual acceptance pending. Installer adds polkitd if absent; uninstall authorization by removing /etc/polkit-1/rules.d/49-resoneth-touch-power.rules. No deployment.

## 2026-12-23 · Alpha.10
Aktuální plán / active scope [F00–F08](docs/ALPHA10.md) supersedes conflicting alpha.9 UI and selected catalog retention decisions. Preserve Touch. Implementation authorized on dev only.


## Sokar splash — 2026-12-23
Plymouth physical acceptance NOK; recovered and retired. Approved Seth-derived fbi generation 3 implemented on dev; physical reboot acceptance pending. See [Sokar splash](docs/SOKAR_SPLASH.md). No deployment or release.

## Sokar Splash final — 2026-12-23
Owner approved terminal v3 (original large glyph, SOKAR/RESONETH, animated indeterminate indicator, by zafod; no initialization caption). Graphic fbi boot physically verified: no rainbow, console or login; service started 17.9 s, stopped cleanly 22.4 s, Touch loaded 44.4 s; four main services active, zero failed units. Terminal prototype visible for 21 seconds; Unicode and layout verified on LCD, final v3 visually approved. Early tty experiment blocked boot and was recovered using systemd.mask; do not repeat or add early console hooks. Optional installer migrates prototype to bounded nonblocking terminal service after graphic stop; no new dependencies, no audio changes. Integrated installer/reboot and repeat playback acceptance remain pending. / Finální vzhled schválen, integrovaná instalace a opakovaný restart dosud neověřeny.

## Sokar LCD ghosting investigation — 2026-12-24
ST-22–26 experimental scene isolation, hidden clock updates and forced repaint reverted at owner's request; physical tests did not resolve ghosting despite passing CI 51459529022 and 51460651939. Temporary renderer and clock relocation tests did not eliminate the original imprint; restore clock/date upper left. Direct RGB565 framebuffer test (800×480, 1600-byte stride), with Cog and terminal splash stopped, showed visible artifacts and owner reported residual rectangle corner after 120 seconds of geometric shapes followed by uniform gray. DSI mode 800×480 at 60.03 Hz, 30 MHz, no reported undervoltage/throttling. Suspect LCD retention/panel electronics or display driving compatibility; exact cause unconfirmed, Volumio comparison not performed. No boot, audio, input or Core changes. Close application workaround investigation; preserve approved Touch and splash functionality. Physical rollback acceptance pending.

## 2026-12-24 · Alpha.11 · [schválené cíle / approved](docs/ALPHA11.md)

- A11-D1 Jediná aktuální hodnota, výslovné vymazání je změna. Ochrana při opakovaném čtení souborů nahrazuje vrstvení hodnot.
- A11-D2 Interpret na obalu určuje zařazení. Skladatel a další role zůstávají vyhledatelné i samostatně.
- A11-D3 Identita osoby sdílí biografii. Zápis ke spojenému objektu vyžaduje výslovnou volbu kvůli riziku záměny.
- A11-D4 Disk je část vydání. Nejednoznačné sloučení se nesmí provést na úkor uložených dat.
- A11-D5 Studio soustředí editaci. Kontrola musí zachovat souvislost opravy s nálezem.
- A11-D6 Uznání duplicity patří ke konkrétní skupině. Změna vyžaduje nové posouzení.
- A11-D7 Hodnocení náleží skladbě a vytváří živé seznamy. Hledání nevyžaduje předem znát druh výsledku.
- A11-D8 Preserve audio, read-only media, protocol v1 and user data. Future clean installation does not authorize resetting a live database.

### Alpha.11 · provedení / implementation

- A11-D9 Při přechodu z v5 se zachová aktuální katalog a zámky upravených polí. Původní stav zůstane v záloze a původní soubory zůstanou jen pro čtení. / Explicit reset rereads a checked source.
- A11-D10 Automatické seskupování se zastaví u nejednoznačných přesunů a chráněných starších vydání. / Keep annotated editions addressable over speculative regrouping.
- A11-D11 Globální hledání patří Knihovně. Lokální filtr je nezávislý a přidání do fronty má vždy cílové zařízení. / Search preserves local context and accepts an explicit player target.
- A11-D12 Rozdílný EDITION rozlišuje vydání i ve stejné složce. Spojení celého CD je výslovná volba s předností při další indexaci. / Distinct edition tags separate releases. Explicit disc membership survives rescans.
- A11-D13 U starých importů chybějící původ nedoplňovat podle dnešního propojení. / Never infer historic attribution from current provider links.

## AUDIO-DSD128 — explicit SoXR (2026-12-26)
Owner approved repository correction after physical DSD128 tests. Select SoXR Very High, two requested threads in the MPD installation template, without globally forcing PCM. Keep existing agent-only update non-disruptive; older configurations require explicit audio maintenance. No MPD replacement, NAS write, Core or Windows change. Actual evidence and gaps: [acceptance](docs/ACCEPTANCE_0.7-0.9.md#dsd128-resampling-2026-12-26); [setup](docs/PLAYER_SETUP.md).


## HTTPS-01–06 — alpha.12 maintenance (2026-12-27)

Owner approved reverse-proxy compatibility before alpha.13. Root cause: Core compared browser Origin to the internal HTTP scheme. Trust only explicit socket-peer IP addresses; preserve original authority or accept one overwritten forwarded host from a trusted peer. Disable Uvicorn's independent proxy processing; no trust in forwarded client identity or Referer, no cross-origin or CSRF exception, no forced HTTPS on direct clients. No deployment, merge or release. / Přesná konfigurace, oddělení proxy od přímých klientů a akceptace: [Core and Player setup](docs/CORE_PLAYER.md#https-behind-a-trusted-reverse-proxy-alpha12--https-0106).

## Alpha.13 — Library Ingest & Quality Management
Owner-approved S01–S09 consolidated in [ALPHA13.md](docs/ALPHA13.md). Supersedes earlier optional Core media-write proposals: only restricted Import Worker writes approved copies/imports; Core and Players remain read-only. No automatic replacement or deletion, no audio changes, preserve user links, durable recovery. DR compatibility and DSD tag safety must be validated before writing. E00 source audit and technical plan (T01–T07, O01–O05, E01–E10) recorded in [ALPHA13.md](docs/ALPHA13.md#e00--technický-audit-27-12-2026). Technical proposals are the working plan, not implemented behavior: Core exclusively owns the DB; opt-in worker IPC/journal/receipt; additive v7; fail-closed for uncertain active paths, unverified media edits and unsafe filesystem operations. Verify the open gates before writing; E01–E10 implementation not started. / Schválená koncepce zachována; audit uzavřen na úrovni zdrojového kódu, technické důkazy a samotná implementace čekají.

### Alpha.13 development candidate — technical implementation decisions

- Additive-only first implementation: publish only to absent destinations; copy, never delete incoming source; no replacement, old-release backup or restore operation until client safety and filesystem evidence exist. This is a conservative implementation boundary, not a change to approved S01–S09.
- Native FLAC full decode with STREAMINFO validation, canonical PCM and encoded payload hashes before/after staged tag writes. Peak/RMS/clipping are measurements, not TT DR; no generated DR tag and no DSD writeback.
- External lookups are explicit through existing provider policy; draft retains only confirmed external identifier, not transient provider results. Field/cover adoption remains subject to provenance and provider-policy checks.
- Import opt-in and separate worker IPC directories; no production RW grant until physical AC13 gates.

## Alpha.14 — approved scope

R01–R08 [approved](docs/ALPHA14.md). Prioritize removing unnecessary work rather than optimizing it. Keep Core and Players RO, dedicated Worker RW and additive import only. Verify byte identity and frame preservation rather than redetecting DR during tag editing; deep integrity is separate from the future ordinary import path. No default CPU quota. Reference DR v2 preserved, missing tags and optional measurement still pending.

Alpha.14 fourth series: keep Core/Worker and schema v7; no new services or privileges. Use a generated manifest member for explicitly chosen embedded/CAA JPEG, skip it in original cleanup. No automatic cleanup or replacement; separate positive confirmation after indexation. Keyset iteration for library-wide missing DR avoids a persistent huge track snapshot. Pause active DR batch before import publication. Physical DSM safety proof remains mandatory.

## Alpha.15 — Player acceptance corrections
Selected Player header uses the same observed transport state as Player. A transfer retains the accepted direct behavior; the UI explains that the receiving queue is replaced. Existing revision guards remain. Wikidata results use the same type check as preview, without automatic identity confirmation. / Upozornění na nahrazení fronty cíle bez nového dialogu; typ položky neprokazuje identitu.


## 2026-12-27 · Alpha.16 — Import Workflow Refactoring

Owner approved the consolidated import concept in [docs/ALPHA16_IMPORT_REFACTORING.md](docs/ALPHA16_IMPORT_REFACTORING.md). It supersedes conflicting alpha.14 design requirements but preserves the existing Core-only DB ownership, restricted Import Worker, no-clobber publication, audio-payload preservation, and recovery boundaries. Key decisions: import is a simple Tools workflow; year-only editing/display is global while existing precise source values are not destructively discarded; import can enrich the shared artist/album/track encyclopedia; source deletion is a separately confirmed operation and can be forced within safe path boundaries; completed import records are removed rather than archived; only failed/incomplete processes and minimal pending source-cleanup state remain. No AI enrichment/translation, production deployment, main merge, tag or release is authorized. Specification and implementation status must remain distinct.


### Alpha.16 · Pending originals / Původní soubory
On dev the background loop detaches completed jobs after the catalog transaction. A pending source decision uses existing v7 settings. Explicit keep retains a detection fingerprint only. Folder/force require a fresh tree or file snapshot and a matching published directory identity. Missing legacy evidence blocks deletion. No production authorization follows from a successful build.
Po indexaci je rozhodnutí o originálech samostatné. Změna obsahu od náhledu ruší potvrzení. Starší doklady bez identity složky neopravňují k odstranění.

## 2026-12-28 · Alpha.17 GUI Quality & Performance Refinement
Owner approved [72 requirements E01–E08](docs/ALPHA17.md). Prioritize measured performance fixes, state and navigation consistency, clear release/disc semantics, separate import source decisions, playlist selection, Czech terminology, responsive Control. Hide standalone Music Selection temporarily; keep 100 random in Overview/Player. Preserve Core/Worker safety and physical player architecture. Legacy source disposal: a missing old identity remains insufficient evidence; add explicitly confirmed, safely re-identified incoming folder workflow with fresh proof, never automatic deletion or bypass of path/identity/OS protections. This extends the previous legacy block only for newly verified evidence. No successful import archive; no AI or new infrastructure. Owner handles NAS deployment and tests; no main merge/tag/release without separate authorization. / Schválený rozsah, dosud bez implementace; rozhodující je ALPHA17.

## 2026-12-28 · Alpha.17

Náhled sdílí pouze probíhající stejný výpočet. U starých importů vyžadujeme shodu zdrojových identit i publikovaného cíle a nové potvrzení. / Share in-flight previews only. Revalidate legacy evidence independently in Core and Worker.


## 2026-12-29 · Alpha.18 approved decisions
Owner approved [ALPHA18](docs/ALPHA18.md) E01–E07 after practical feedback and independent retest. Supersedes historical mandatory release/edition hierarchy, preferred release choices, separate Compilations category, free five-tab import, playlist manual reordering, scattered DR UI. Physical album root and stable ID define collection, not normalized title, multi-CD grouped only on evidence, independent same-name collections retained. One album type (Album/Compilation/Various Artists/Soundtrack), explicit manual precedence. Single resolver for indexing and import, disambiguate existing artist identity and aliases before new creation. Migrate v7→v8 on synthetic tests, preserve track IDs, references, metadata, import evidence, no audio rewrite. New modal wizard one provider at a time, explicit field confirmation and publication/disposal, preserve security. Common catalog UI including system rating lists, full hierarchy in Studio. Track DR, three tips and compact Overview, whole-library DR in Tools and album DR in Studio, shared lifecycle. Two blocks in one new chat: GPT-6.3 Astra High commits functioning architecture and key functionality with exact-head evidence, then stops for owner's manual switch to GPT-6.2 Sol High to finish GUI, regression, CI and NAS package. No automatic model switch, production action, merge or release. / Schváleno, implementace dosud nezahájena; viz autoritativní specifikace.

## 2026-12-29 · Alpha.18 A implementation

Zachovat existující ID fyzické kolekce, kdykoli je jednoznačné. Oddělit nejasné skupiny ke kontrole a nechat v8 mapování jako důkaz. Obnovit náhled před prvním potvrzením starého návrhu. Neměnit potvrzené plány, rezervace ani receipt. Výběr v playlistu pracuje s ID položky, aby zachoval opakované skladby. Výpočet DR při překrytí dávek smí využít ověřený úspěch ze stejného cyklu.

Preserve physical identity across proven moves, keep ambiguous roots separate and retain v1 aliases. Invalidate pre-v8 previews at first confirmation. Existing recovery remains bound to its original evidence. See [A verification and B scope](docs/ALPHA18_A.md).


## Alpha.18 B · candidate handoff

[Audit 46 ID and AT-01–14](docs/ALPHA18_B.md). Block B follows the verified A checkpoint. Canonical person keys in catalog preserve legacy raw name links; playlist filter and selected item IDs share selection across copy and playback. Exact-head CI and archive evidence are supplied with the pinned candidate, not inferred from documentation. Owner-only migration and practical acceptance; no deployment, merge, tag or release.


## Alpha.19 B

Společná geometrie katalogu a playlistu, lokální scroll na úzkých displejích (nezatajovat technické sloupce), původ katalogového přepisu oddělit od identity poskytovatele. Prázdný staging append Singles lze odstranit až po explicitním IPC retirement, jen ověřený inode a prázdný adresář. / Shared geometry; internal scroll and verified empty-stage retirement only.
