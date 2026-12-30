# Current approved roadmap

**[Alpha.19 B · stav / evidence](docs/ALPHA19_B.md)** · 0.9.0-alpha.19 na dev; SQLite v8, protocol 1. [Thor candidate & rollback](docs/ALPHA19_THOR.md). Praktická akceptace a nasazení pouze vlastníkem. / Candidate requires both exact-SHA checks. No merge, tag or release.

**Aktivní plán / Active scope 2026-12-30** · [alpha.19 Stabilization & Refinement](docs/ALPHA19.md) · [A/B](docs/ALPHA19_HANDOFF.md). E00 schváleno. Sdílený editor, sedm kroků, Singles bez přepisu. SQLite v8, protocol v1, dev only. Alpha.18 is the implementation baseline. Older scope and step counts are historical where superseded.


**Výchozí rozsah / Baseline** · [0.9.0-alpha.18 · Library & Workflow Simplification](docs/ALPHA18.md) · SQLite v8 · protokol 1 · [blok A a otevřená práce B / status](docs/ALPHA18_A.md). [Astra High → Sol High handoff](docs/ALPHA18_HANDOFF.md). Previous baseline alpha.17 e8c2b65b, deployed by owner, partial practical acceptance.


**Historical alpha.11 baseline** · SQLite v6, identity a role, multidisk, encyklopedie, Studio, kontrola, historie, vyhledávání a Player. Po FIX-06/07/22/79 zbývají částečné FIX-14/18/20/42. Další krok je [praktická akceptace](docs/ACCEPTANCE_0.7-0.9.md) na kopii knihovny. / Development candidate, owner validation pending.

**Historical · 0.9.0-alpha.9** · [approved scope](docs/PLAN_0.7-0.9.md) · [implementation, CI, open limitations and practical checks](docs/ACCEPTANCE_0.7-0.9.md). Trimenor integrated. Stable baseline on main remains 0.6.0. No merge or deployment. Studio nyní porovnává konkrétní vydání, eviduje odmítnutí a umí prověřit automatické vazby. Parallel provider search, per-provider retry batches and scoped enrichment implemented. Shared transport scheduling, optional source controls, artist discography previews and per-field coverage are implemented. [Provider setup](docs/EXTERNAL_SERVICES.md). Practical communication acceptance closed with reservations; remaining release checks stay open. Keep [previous Windows gaps](docs/ACCEPTANCE_0.6.md) open.

## Future UI concept / budoucí koncepce GUI

[Resoneth S01–S09](docs/UI_NEXT_S01-S09.md) – odsouhlasený cílový návrh, makety S01 rev. 2 a S02, koncepční revize. Zahájena základní kostra S01 a S02 ve Studiu včetně metadat a externích služeb. Aktuální schválený rozsah je [alpha.9 V01–V11 / E00–E06](docs/UI_ALPHA9_V01-V11.md); starší mapování etap je historické. / Studio workspace foundation only. Player and Library retained.

## Next approved direction (2026-12-23)

Alpha.7 communication foundation accepted for transition, not stable release. Alpha.8 Studio preview in progress, GUI-01–13 authorized. See UI_NEXT_S01-S09 and acceptance for limits. Alpha.9: approved Unified Experience web consolidation; rc.1: full practical acceptance; 0.9.0: separate release approval. MusicBrainz is optional and disabled by default; preserve existing IDs and optional CAA dependencies. No required workflow may depend on MB. Keep Player and Library functional while redesigning Studio first. Separate final encyclopedia content from source search, confirmation and diagnostics. See acceptance record and UI concept.

## Historical roadmap / původní plán

Earlier proposals and stage priorities below are historical. The current plan and recorded acceptance take precedence.

## 1 Audio Foundation — development acceptance complete
DSD128 maintenance: SoXR Very High configuration integrated in dev after device tests; [extended audio acceptance](docs/ACCEPTANCE_0.7-0.9.md#dsd128-resampling-2026-12-26) remains open. No production deployment by this commit.
Čistá samostatná microSD, Raspberry Pi OS Lite, MPD, ALSA Allo Boss, SMB read-only. Zachovat původní Volumio SD nedotčenou. Zjistit skutečný OS/kernel/MPD a ověřit syntax konfigurace. Idempotentní instalační skript, dokumentace a základní diagnostika. Akceptace: FLAC běžné/hi-res bez zbytečné konverze, skutečný ALSA hw_params, DSD64 do PCM, gapless album, bez soft volume, stabilní playback, ověřit MPD input_cache a paměť, výpadek SMB/reconnect, restart bez autoplay. Neprovádět rozsáhlé benchmarky. Žádná závislost na Volumiu.
## 2 Core & Player — dual-player functional acceptance complete
FastAPI/SQLite, Docker Compose, persistent oddělený, registrace, WS, REST, Master Queue a krátká MPD queue, historie, restore, Web Playback. Základní index celé knihovny nutný pro standardní přehrávání. Akceptace: dlouhá fronta >100 a celá knihovna, rychlé stránkování, změny pořadí, refill, restart Core bez přerušení, outage dohrát/stop, restart Player čeká, transfer pozice, více než dvě zóny bez hardcodingu, deduplikace událostí.
## 3 GUI / hardware
Aktuální dev 0.2.1: nejprve doladit Web Playback (kontext, rychlé hledání, ovládání), potom samostatné rozhraní Sokar; první praktická akceptace 12/12; poslední před opravami 36/42 OK, 2 chyby, 3 přeskočeno, 1 neověřeno. UI-004, shuffle a MPD recovery opraveny, CI OK; společná praktická akceptace a experiment MPD 0.25.2 viz [plán](docs/ACCEPTANCE_0.2.1.md).
Aktuální priorita GUI: Web Playback → rozšířená metadata a informační panely → Sokar Touch; Osiris LCD/GPIO a Windows Player následně. Základní Web Studio již existuje; pokročilé Studio zůstává později. Windows realizovat až po stabilním Linux/Core, neblokuje knihovnu a doporučování. Akceptace: landscape/portrait, Quick Play, URL player, CZ/EN, témata, analytics default off a export, krátký/dlouhý GPIO bez dvojí akce, dlouhý stisk při nedostupném Core nesmaže frontu, pád GUI nepřeruší hudbu. Windows backend ověřit samostatně.
Před lokálním GUI: rozšířená metadata, informační panely, texty a AI překlady do češtiny pouze na vyžádání, ukládání dle licencí a evidence nákladů.
## 4 Music Library
Plný model, FTS, inkrementální sken, metadata/obaly cache, preferované release, žánry, playlisty, historie. Akceptace: rychlá dostupnost celé knihovny před analýzou, zachování ID po přesunu, NAS outage nevymaže DB, kompilace/vícedisková alba, offline základ, externí metadata nepřepisují ruční.
## 5 Intelligent Playback
Lokální engine, adaptive diversity, thumbs, Quick Play, auto continuation, AI validované fronty, vztahy a náklady. Akceptace: skip neutral, dislike vyloučen ze všech random, offline smart random, AI pouze existující ID, sdílená historie a per-player režim.
## 6 Audio Intelligence / advanced Studio
Technická analýza, DR kompatibilita, import, dávkové změny, audit, tag editor. Remote Worker následně pro hromadnou analýzu, až potom BPM/key/energy/embeddings. Akceptace: reference foobar, podezření s důvody, žádný zápis bez souhlasu, import vždy potvrzen, audio payload zachován, jobs obnovitelné, žádná analýza na Pi.
## 7 Production
Centrální aktualizace, diagnostika ZIP, systemd recovery, Seth API, ověření NAS backup/restore, dokumentace a releases podle potřeby. Akceptace: source replacement zachová data, update bez GitHub na Pi, kompatibilita a autenticita, chybový log, žádné secrets v exportu, omezené privilege, trusted LAN. Žádný povinný registry/image/rollback.
Pracovní cíle, ne naměřené: Core ~300 MB, Osiris ~150 MB, Sokar ~220 MB bez audio cache; LAN control ~200ms, search ~100ms, player start ~30s, 100k tracks jako budoucí test. Měřit přiměřeně, nepřidávat složitost kvůli číslům.

UI-009: measure manual transitions, optimize cursor updates, direct Agent selection, integrate safe fallback, then refine web timeline. Deploy only after ongoing stability acceptance.

## Priorita / priority · 0.3.0-alpha.1
Před lokálním GUI následuje [Library & Studio](docs/STUDIO_0.3.md). UI-009 prakticky přijato vlastníkem (6/6). Test MPD 0.25.2, opakovatelná instalace a uzavření 0.2.1 zůstávají otevřené.
Studio prototype precedes dedicated hardware UI. Validate migration and restore on an isolated copy before any approved rollout.

## 0.3.0-alpha.2 · Studio
Vývoj na dev. Ověřit změny katalogu, fronty, žánrů a indexace podle [akceptace](docs/STUDIO_0.3.md).
Pending practical acceptance and separate rollout approval. Keep the 13 deferred features out of this iteration.

## 0.3.0 · Release candidate
Library & Studio development complete; alpha.4 follow-up CI #50797187627 passed. Final NAS acceptance before main merge, v0.3.0 tag and GitHub Release. No schema/protocol change. Deferred Studio features remain backlog.

## 0.4.0 · Multi-Player & Osiris (functional acceptance complete)
Separate Raspberry Pi OS SD, DAC/ALSA/MPD/SMB baseline, second Agent registration, independent queues and shared history, character LCD with large paused clock, physical play/pause, transfer queue and position without synchronization, outage/restart acceptance. Preserve Sokar and original Volumio SD. Sokar touch UI follows; advanced Studio and intelligent selection deferred.

Deferred UI-010: group queue save-as-playlist and clear buttons at right of queue header. Cosmetic only, not a 0.3.0 release blocker.

### Osiris LCD · dev
[Implementace LCD](docs/OSIRIS_LCD.md) připravena k ověření na Osirisu. Tlačítko zůstává samostatným krokem.
Display maintenance candidate; HTTPS accepted, final maintenance CI and remaining GUI acceptance pending on-device acceptance. GPIO remains separate.

### Osiris OS-08B · dev
[Volitelné GPIO Play/Pause](docs/OSIRIS_GPIO.md) a ochrana přesunu fronty připraveny pro následnou akceptaci. Dlouhý stisk pro random/replace odložen. Nejprve kompatibilní Core, následně opt-in Agent pouze na vybraném zařízení. LCD beze změny. / GPIO and transfer fencing implementation; on-device acceptance and deployment pending.

### OS-09 · dev
[Přesun poslechu](docs/OS09_TRANSFER.md) připraven k praktické akceptaci v obou směrech.
Ověřit obnovu, pozici, shuffle, pauzu a GPIO na fyzických přehrávačích. Deployment and dual-player acceptance pending.

## Next iteration: Sokar Touch (scope to be approved)
0.4.0 functional acceptance complete; remaining checks and backlog in [acceptance](docs/ACCEPTANCE_0.4.md). No synchronized multiroom.

## 0.5.0 · Sokar Touch & Ambient
Functional acceptance complete; owner waived remaining ST-08F checks. See [acceptance](docs/ACCEPTANCE_0.5.md). Next iteration requires separate scope approval. Advanced Studio and intelligent playback remain backlog.

## Windows Player · working target 0.6.0
[WP-00–07](docs/WINDOWS.md) · vývojová verze, bez akceptace na Windows.
Next: audio fidelity, offline recovery, hardware checks and packaging. Core stays at 0.5.0.


## 2026-12-23 — Alpha.9 Unified Experience
Owner approved [V01–V11 and E00–E06](docs/UI_ALPHA9_V01-V11.md) as the next web GUI implementation scope. This supersedes conflicting earlier UI stage proposals. Alpha.8 was the implementation baseline; alpha.9 implementation is in progress with green Checks #376. Full scope audit and owner acceptance remain pending. Preserve current History/statistics and themes; smart playlists, intelligent/AI selection and infrastructure expansion deferred. No deployment, merge or release authorized. All new AC-V checks pending.


## 2026-12-23 — Alpha.9 revision 2
Dev candidate for [E07–E14](docs/UI_ALPHA9_V01-V11.md). Next step is owner acceptance on a backed-up test instance, subject to separate deployment approval. See [measurements and remaining checks](docs/ACCEPTANCE_0.7-0.9.md). AI-ENC and V11-02 remain deferred.

## Sokar Touch visual refinement / Vizuální úpravy (2026-12-23)
Owner approved ST-01–09, ST-11, ST-13–16. Eight controls in one row, web's 100 glyph, larger cover, clearer metadata and active states, DSD source format, local 24-hour clock, compact queue position, ambient title only with two-line limit and 18px inset, existing brand in upper right. ST-10 excluded (physical bezel); ST-12 Czech translations deferred. Photo provenance remains stored; applicable license obligations still apply to distribution. No Core, protocol, audio or input changes. Browser regression checks at 800×480 and 1024×600 added; CI and physical acceptance pending. / Schválené vizuální úpravy bez změny audia, Core a protokolu; fyzická akceptace a CI čekají.

## 2026-12-23 · Alpha.10
Aktuální plán / active scope [F00–F08](docs/ALPHA10.md) supersedes conflicting alpha.9 UI and selected catalog retention decisions. Preserve Touch. Implementation authorized on dev only.


## Sokar splash — 2026-12-23
Plymouth physical acceptance NOK; recovered and retired. Approved Seth-derived fbi generation 3 implemented on dev; physical reboot acceptance pending. See [Sokar splash](docs/SOKAR_SPLASH.md). No deployment or release.

## Sokar Splash final — 2026-12-23
Owner approved terminal v3 (original large glyph, SOKAR/RESONETH, animated indeterminate indicator, by zafod; no initialization caption). Graphic fbi boot physically verified: no rainbow, console or login; service started 17.9 s, stopped cleanly 22.4 s, Touch loaded 44.4 s; four main services active, zero failed units. Terminal prototype visible for 21 seconds; Unicode and layout verified on LCD, final v3 visually approved. Early tty experiment blocked boot and was recovered using systemd.mask; do not repeat or add early console hooks. Optional installer migrates prototype to bounded nonblocking terminal service after graphic stop; no new dependencies, no audio changes. Integrated installer/reboot and repeat playback acceptance remain pending. / Finální vzhled schválen, integrovaná instalace a opakovaný restart dosud neověřeny.


## Alpha.12 — HTTPS maintenance (2026-12-27)

HTTPS-01–06 owner-approved stabilization before alpha.13; implementation on dev, [contract and manual setup](docs/CORE_PLAYER.md#https-behind-a-trusted-reverse-proxy-alpha12--https-0106), [acceptance status](docs/ALPHA12.md). No schema/audio/client changes, deployment, merge or release. Alpha.13 and deferred items remain outside this correction.

## Alpha.13 — Library Ingest & Quality Management (E00)

[Schválené S01–S09 a technický plán E01–E10](docs/ALPHA13.md). E00 source audit completed: baseline 314167a, code 702fa6f, Checks 52029672584 and 52030269807 PASS. Initial implementation follows below. Original plan: E01 (additive schema migration and opt-in Import Worker), then E02–E10 according to the gates in ALPHA13. No media write, deployment, merge or release; DR, DSF, ACL and playback safety verification remain open. See [acceptance gates](docs/ACCEPTANCE_0.7-0.9.md#alpha13--acceptance-gates).

### Alpha.13 — current development checkpoint

E01–E09 have an additive FLAC import candidate and E10 isolated regression evidence; see [detailed coverage and blockers](docs/ALPHA13.md#implementation-candidate--e01e10). Continue missing S01–S09 functionality and CI verification before any production import. E10 physical acceptance is not complete. Never interpret the version bump as release acceptance.

## Alpha.14 — current development

[Approved R01–R08 and E00–E09](docs/ALPHA14.md). First checkpoint E00 / partial E01 and E07: remove repeated PCM decoding during staging, reuse verified unchanged draft analysis, remove CPU quota. Remaining scope and physical acceptance open.

Second checkpoint: E01–E03 further implemented (quick/deep, DR, metadata inference), see [ALPHA14](docs/ALPHA14.md). E04–E06 next; complete A01–A14 after explicit deployment authorization.

- Alpha.14 E04 (série 3, rozpracováno): srovnání vydání/skladeb, párování a výběr základních externích metadat implementovány; rozšířené kredity, ISRC a výběr obalů otevřené.

- Alpha.14 fourth series: E01–E08 development candidate with remaining full CI, live providers, visual and physical A01–A14 acceptance; no deployment. E09 explicitly deferred until approval. Consult [ALPHA14](docs/ALPHA14.md#7-čtvrtá-série--alpha14-development-candidate-e01e08) for limitations.

## Alpha.15 — Player acceptance corrections

[Scope and retest](docs/ALPHA15.md): fixes RPL-01–05 and small usability changes from the independent GUI report. Alpha.14 import acceptance remains open. / Dev-only candidate; no deployment or release.


## Alpha.16 — Import Workflow Refactoring (dev)
[Audit, progress and remaining gates](docs/ALPHA16_IMPORT_REFACTORING.md). Verify synthetic recovery and actual NAS performance before deployment. / Vývoj na dev, praktické ověření otevřené. Ověřit obnovu po přerušení a upozornění na podobné obaly. / Retest interrupted cleanup and artwork hints.

## Alpha.17 — GUI Quality & Performance Refinement (historical implemented baseline)
[Authoritative scope E01–E08](docs/ALPHA17.md): 72 requirements based on independent GUI audit, 20 findings and owner review. Measure baseline, optimize Core/API/import, fix state/navigation, improve catalogue/discs, source decisions and playlists, unify Czech UI and responsive Control, regressions and NAS handoff. Alpha.17 e8c2b65b is the executable baseline, Checks and Windows PASS, owner deployed and reported basic functionality, Dot retest partially accepted. [Evidence](docs/ACCEPTANCE_0.7-0.9.md#2026-12-29--alpha17-praktická-akceptace). No deploy/main/tag/release by assistant.


## Alpha.18 — Library & Workflow Simplification (approved 2026-12-29)
[Authoritative E01–E07](docs/ALPHA18.md) · 46 approved requirements. [A evidence and remaining B scope](docs/ALPHA18_A.md). E01 physical album identity/multidisc and SQLite v8 migration; E02 resumable single-album wizard and disambiguation against the existing artist DB; E03 shared catalog UI/playlist/history and hierarchy; E04 Player and overview; E05 DR; E06 performance/consistency; E07 migration/regression/CI/Thor ZIP and owner acceptance. A GPT-6.3 Astra High: architecture/functional implementation and tested dev checkpoint, explicit stop. B GPT-6.2 Sol High after owner's manual switch in the same chat: remaining work and verified candidate. [Handoff](docs/ALPHA18_HANDOFF.md). No production deployment by assistant, no main merge or release.


## Alpha.18 B · candidate handoff

[Audit 46 ID and AT-01–14](docs/ALPHA18_B.md). Block B follows the verified A checkpoint. Canonical person keys in catalog preserve legacy raw name links; playlist filter and selected item IDs share selection across copy and playback. Exact-head CI and archive evidence are supplied with the pinned candidate, not inferred from documentation. Owner-only migration and practical acceptance; no deployment, merge, tag or release.
