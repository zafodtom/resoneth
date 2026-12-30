# Development instructions

**[Alpha.19 B · stav / evidence](docs/ALPHA19_B.md)** · 0.9.0-alpha.19 na dev; SQLite v8, protocol 1. [Thor candidate & rollback](docs/ALPHA19_THOR.md). Praktická akceptace a nasazení pouze vlastníkem. / Candidate requires both exact-SHA checks. No merge, tag or release.

**Aktivní plán / Active scope 2026-12-30** · [alpha.19 Stabilization & Refinement](docs/ALPHA19.md) · [A/B](docs/ALPHA19_HANDOFF.md). E00 schváleno. Sdílený editor, sedm kroků, Singles bez přepisu. SQLite v8, protocol v1, dev only. Alpha.18 is the implementation baseline. Older scope and step counts are historical where superseded.


**Výchozí rozsah / Baseline** · [0.9.0-alpha.18 · Library & Workflow Simplification](docs/ALPHA18.md) · SQLite v8 · protokol 1 · [blok A a otevřená práce B / status](docs/ALPHA18_A.md). [Astra High → Sol High handoff](docs/ALPHA18_HANDOFF.md). Previous baseline alpha.17 e8c2b65b, deployed by owner, partial practical acceptance.

Read README, ARCHITECTURE, DECISIONS, ROADMAP and docs/HARDWARE before editing. Communicate in Czech; maintain CZ/EN documentation. Keep decisions and roadmap current; distinguish verified facts from proposals. No production deployment or destructive hardware/library changes without explicit approval. Preserve existing Volumio SD. No secrets, private IPs, real library paths, personal history or raw diagnostic dumps in public GitHub. Use sample config and local overrides. No fabricated test results. Prefer simple standard components, no speculative abstractions, no unnecessary dependencies or services. Tests for changed behavior; report actual results and blockers. Main stable, dev development, feature/fix when useful. No license grant until dependency audit and owner confirmation. No public support commitments. Proposed monorepo: core/, control/, player/linux/, player/windows/, worker/, protocol/, profiles/, branding/, deployment/docker/, deployment/raspberry-pi/, tests/, docs/, scripts/. Create implementation directories only when needed.

## Historical handoff (2026-12-23)
Read [current acceptance and open issues](docs/ACCEPTANCE_0.7-0.9.md) before further work. Alpha.7 practical communication acceptance is closed with reservations. Alpha.8 Studio preview is the baseline. Next approved implementation: [alpha.9 V01–V11 / E00–E06](docs/UI_ALPHA9_V01-V11.md). Read ROADMAP and docs/UI_NEXT_S01-S09.md. Keep the one-album workflow and separate diagnostics. Physical acceptance, deployment and release remain open.
Read [approved batch plan](docs/PLAN_0.7-0.9.md) before development and [Trimenor](https://github.com/zafodtom/trimenor/blob/main/docs/ai-workspace/METHODOLOGY.md) and [knowledge index](https://github.com/zafodtom/trimenor/blob/main/knowledge/README.md). This plan supersedes older stage priorities. After design approval, owner prefers maximum continuous implementation where feasible, subject to safety, actual CI and approval boundaries. Do not require a separate chat per alpha.

Use the plan for requirements, ARCHITECTURE for contracts, DECISIONS for rationale, ROADMAP for current status and acceptance links. Record evidence and untested cases in the applicable acceptance record, release changes in CHANGELOG. Verify dev head and CI before handoff. Trimenor is development guidance only.


## 2026-12-23 — Alpha.9 Unified Experience
Owner approved [V01–V11 and E00–E06](docs/UI_ALPHA9_V01-V11.md) as the next web GUI implementation scope. This supersedes conflicting earlier UI stage proposals. Alpha.8 remains the implementation baseline; alpha.9 is partially implemented and not accepted. Preserve current History/statistics and themes; smart playlists, intelligent/AI selection and infrastructure expansion deferred. No deployment, merge or release authorized. All new AC-V checks pending.


## 2026-12-23 — Alpha.9 revision 2
The current dev candidate covers E07–E14. Start with [acceptance evidence](docs/ACCEPTANCE_0.7-0.9.md) and [revision 2](docs/UI_ALPHA9_V01-V11.md). Validate the exact head and CI. Owner acceptance remains open. E11/E12 share the existing article store and explicit selection workflow. Keep ordinary reads offline, provider restrictions scoped, AI deferred, and audio and identities intact. No deployment, merge or release authorized.

## 2026-12-23 · Alpha.10
Aktuální plán / active scope [F00–F08](docs/ALPHA10.md) supersedes conflicting alpha.9 UI and selected catalog retention decisions. Preserve Touch. Implementation authorized on dev only.

## 2026-12-24 · Alpha.11 handoff

Verify dev SHA and Actions. Read [implementation audit](docs/ALPHA11.md) and [practical checks](docs/ACCEPTANCE_0.7-0.9.md). Preserve SQLite v6 and compatibility with API v1. Test on a private copy only. Ověření na skutečných zařízeních zůstává otevřené. Vydání ani nasazení není součástí tohoto kroku.


## Historical handoff — 2026-12-27 — Alpha.16 import refactoring

Before implementation, read [docs/ALPHA16_IMPORT_REFACTORING.md](docs/ALPHA16_IMPORT_REFACTORING.md), current [alpha.14 implementation history](docs/ALPHA14.md), ARCHITECTURE, DECISIONS and ROADMAP. Alpha.16 is approved as a specification, not yet as verified implementation. Audit current code and tests against every R01–R08 requirement, then implement the largest safe batches on dev. Preserve alpha.14 security boundaries and alpha.15 Player fixes. No deployment, merge to main, tag or release. Destructive cleanup tests only on synthetic data. Report actual tests and CI; never infer physical NAS acceptance from CI.

## Historical handoff — 2026-12-28 — Alpha.17
Read [ALPHA17](docs/ALPHA17.md), [alpha.16](docs/ALPHA16_IMPORT_REFACTORING.md), [alpha.15](docs/ALPHA15.md), README, ARCHITECTURE, DECISIONS, ROADMAP, docs/HARDWARE and the combined acceptance record. Verify current dev and CI first. Owner approved E01–E08 (72 requirements); implement in large continuous batches using synthetic data, with measurements before performance changes. Preserve audio, protocol v1, SQLite v7 and import security boundaries; no unsafe legacy deletion, no local owner machine/NAS operations. Owner will deploy and test; no merge to main, release or tag without distinct approval. The documentation commit does not change application version. Report actual results and provide a pinned NAS ZIP and targeted Dot retest after successful implementation.


## 2026-12-29 — Alpha.18 handoff (active)
[ALPHA18](docs/ALPHA18.md) is the authoritative approved scope E01–E07 (46 requirements). Read it and its linked baseline documentation before changing code. Previous alpha scopes are historical where superseded. Current executable alpha.17 e8c2b65b passed Checks and Windows, owner deployed and reported basic functionality, Dot partial practical acceptance. Owner explicitly chose two blocks in one development chat: GPT-6.3 Astra High (A) for core architectural and functional changes, commit/test/CI and stop at §10 gate, then manually switches to GPT-6.2 Sol High (B) for remaining implementation, refinement, regression, final exact-head CI and NAS ZIP. [Start and switch prompt](docs/ALPHA18_HANDOFF.md). No automatic model switch. Preserve protocol v1, audio, track IDs, data, source/staging/target safety, worker isolation/recovery and read-only ordinary library. Plan schema v8. Work only on dev in assistant isolation/GitHub, synthetic destructive testing only. Owner handles NAS deployment, no main merge/tag/release authorized. This approval documentation commit changes no implementation or app version.


## Alpha.18 B · candidate handoff

[Audit 46 ID and AT-01–14](docs/ALPHA18_B.md). Block B follows the verified A checkpoint. Canonical person keys in catalog preserve legacy raw name links; playlist filter and selected item IDs share selection across copy and playback. Exact-head CI and archive evidence are supplied with the pinned candidate, not inferred from documentation. Owner-only migration and practical acceptance; no deployment, merge, tag or release.
