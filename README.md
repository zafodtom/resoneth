# Resoneth — Open High Fidelity

**[Alpha.19 B · stav / evidence](docs/ALPHA19_B.md)** · 0.9.0-alpha.19 na dev; SQLite v8, protocol 1. [Thor candidate & rollback](docs/ALPHA19_THOR.md). Praktická akceptace a nasazení pouze vlastníkem. / Candidate requires both exact-SHA checks. No merge, tag or release.

**Aktivní plán / Active scope 2026-12-30** · [alpha.19 Stabilization & Refinement](docs/ALPHA19.md) · [A/B](docs/ALPHA19_HANDOFF.md). E00 schváleno. Sdílený editor, sedm kroků, Singles bez přepisu. SQLite v8, protocol v1, dev only. Alpha.18 is the implementation baseline. Older scope and step counts are historical where superseded.


**Výchozí rozsah / Baseline** · [0.9.0-alpha.18 · Library & Workflow Simplification](docs/ALPHA18.md) · SQLite v8 · protokol 1 · [stav B a akceptace](docs/ALPHA18_B.md). [Astra High → Sol High handoff](docs/ALPHA18_HANDOFF.md). Previous baseline alpha.17 e8c2b65b, deployed by owner, partial practical acceptance.


Personal-first, local-first high-fidelity music system. Architecture approved 2026-12-19; Audio Foundation manual baseline verified; installer re-run verified on reference player. No dependency on Volumio. Public source is a convenience, not a commitment to support third parties.

Česky: vlastní lehký hudební systém pro NAS, Raspberry Pi a Windows. Prioritou je kvalita zvuku, stabilita a jednoduché používání.

Read [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), [ROADMAP.md](ROADMAP.md), [AGENTS.md](AGENTS.md) and [docs/HARDWARE.md](docs/HARDWARE.md) before development. Czech specification is authoritative; maintain English documentation alongside implementation. License decision pending dependency review (Apache-2.0 preferred). See [Player setup](docs/PLAYER_SETUP.md) for verified baseline and remaining clean-install acceptance.

Version 0.2.0: [Core and Player setup](docs/CORE_PLAYER.md). For optional HTTPS on alpha.12 see [trusted reverse proxy configuration and acceptance](docs/CORE_PLAYER.md#https-behind-a-trusted-reverse-proxy-alpha12--https-0106). Single-player NAS integration accepted; see [acceptance results](docs/ACCEPTANCE_0.2.md). Historical single-player baseline.

Historical 0.2.1: [combined acceptance and MPD experiment](docs/ACCEPTANCE_0.2.1.md).

Previous version 0.4.0 · Multi-Player & Osiris. Dual-player functional acceptance completed by the owner; see [acceptance and upgrade notes](docs/ACCEPTANCE_0.4.md). SQLite v3 and protocol 1 unchanged. Long-duration and acoustic handoff checks remain deferred.

Previous version 0.5.0 · [Sokar Touch and optional Ambient](docs/SOKAR_TOUCH.md). Functional acceptance complete; remaining checks explicitly waived by owner, see [acceptance](docs/ACCEPTANCE_0.5.md). Upgrade Core first, then Sokar Touch only. Existing Agents unchanged.

Stable baseline 0.6.0 · [Windows Player](docs/WINDOWS.md) — Windows x64. Functional acceptance completed; see [acceptance and deferred tests](docs/ACCEPTANCE_0.6.md).

Vývoj / Development · [alpha.18 approved scope](docs/ALPHA18.md) · alpha.17 executable baseline, basic owner deployment confirmed, [partial practical acceptance](docs/ACCEPTANCE_0.7-0.9.md#2026-12-29--alpha17-praktická-akceptace). [Roadmap](ROADMAP.md)

Před prvním otevřením v6 vytvořte úplnou zálohu dat Core a ověřte obnovu do nového adresáře. Po migraci proveďte úplnou indexaci. / Take and verify an independent snapshot before upgrading. Keep media read-only and rescan all tags once after migration.


### Import workflow

The alpha.17 baseline prepares stable incoming folders, edits tracks and manages pending source decisions separately from active jobs. See [implementation status and limits](docs/ALPHA16_IMPORT_REFACTORING.md#14-audit-a-průběh--implementation-evidence). One owner-reported album import succeeded on NAS; full physical acceptance remains open. See [alpha.17 audit summary](docs/ALPHA17.md#2-výchozí-evidence--audit-evidence).


### Current architecture (alpha.18)
A physical album has a stable ID and root directory, including its discs. The separate Release entity and standalone Compilations view were removed. A resumable modal import wizard and shared catalog GUI are implemented. [Specification and migration boundaries](docs/ALPHA18.md). See [Thor preflight and rollback](docs/ALPHA18_THOR.md) and [Dot retest](docs/ALPHA18_DOT.md). Owner practical acceptance remains open.


## Alpha.18 B · candidate handoff

[Audit 46 ID and AT-01–14](docs/ALPHA18_B.md). Block B follows the verified A checkpoint. Canonical person keys in catalog preserve legacy raw name links; playlist filter and selected item IDs share selection across copy and playback. Exact-head CI and archive evidence are supplied with the pinned candidate, not inferred from documentation. Owner-only migration and practical acceptance; no deployment, merge, tag or release.
