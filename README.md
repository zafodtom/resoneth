# Resoneth — Open High Fidelity

**Aktuální rozsah / Current scope** · [0.9.0-alpha.15 · Player acceptance fixes](docs/ALPHA15.md) · dev candidate; [alpha.16 import refactoring specification](docs/ALPHA16_IMPORT_REFACTORING.md) approved for planning/audit only; no alpha.16 implementation or deployment yet.


Personal-first, local-first high-fidelity music system. Architecture approved 2026-12-19; Audio Foundation manual baseline verified; installer re-run verified on reference player. No dependency on Volumio. Public source is a convenience, not a commitment to support third parties.

Česky: vlastní lehký hudební systém pro NAS, Raspberry Pi a Windows. Prioritou je kvalita zvuku, stabilita a jednoduché používání.

Read [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), [ROADMAP.md](ROADMAP.md), [AGENTS.md](AGENTS.md) and [docs/HARDWARE.md](docs/HARDWARE.md) before development. Czech specification is authoritative; maintain English documentation alongside implementation. License decision pending dependency review (Apache-2.0 preferred). See [Player setup](docs/PLAYER_SETUP.md) for verified baseline and remaining clean-install acceptance.

Version 0.2.0: [Core and Player setup](docs/CORE_PLAYER.md). For optional HTTPS on alpha.12 see [trusted reverse proxy configuration and acceptance](docs/CORE_PLAYER.md#https-behind-a-trusted-reverse-proxy-alpha12--https-0106). Single-player NAS integration accepted; see [acceptance results](docs/ACCEPTANCE_0.2.md). Historical single-player baseline.

Historical 0.2.1: [combined acceptance and MPD experiment](docs/ACCEPTANCE_0.2.1.md).

Previous version 0.4.0 · Multi-Player & Osiris. Dual-player functional acceptance completed by the owner; see [acceptance and upgrade notes](docs/ACCEPTANCE_0.4.md). SQLite v3 and protocol 1 unchanged. Long-duration and acoustic handoff checks remain deferred.

Previous version 0.5.0 · [Sokar Touch and optional Ambient](docs/SOKAR_TOUCH.md). Functional acceptance complete; remaining checks explicitly waived by owner, see [acceptance](docs/ACCEPTANCE_0.5.md). Upgrade Core first, then Sokar Touch only. Existing Agents unchanged.

Stable baseline 0.6.0 · [Windows Player](docs/WINDOWS.md) — Windows x64. Functional acceptance completed; see [acceptance and deferred tests](docs/ACCEPTANCE_0.6.md).

Vývoj / Development · [alpha.14 approved scope and current development](docs/ALPHA14.md) · alpha.14 development candidate; previous [alpha.12](docs/ALPHA12.md) Checks 52029672584 PASS · [Roadmap](ROADMAP.md)

Před prvním otevřením v6 vytvořte úplnou zálohu dat Core a ověřte obnovu do nového adresáře. Po migraci proveďte úplnou indexaci. / Take and verify an independent snapshot before upgrading. Keep media read-only and rescan all tags once after migration.


### Import workflow

The existing alpha.14 import implementation remains the technical baseline. The newly approved [alpha.16 import refactoring specification](docs/ALPHA16_IMPORT_REFACTORING.md) consolidates the next audit and development scope. It is a specification only: CI, browser, NAS and physical acceptance remain separate gates. Core remains the only SQLite writer; the restricted Import Worker is the only component permitted to publish approved new imports. Existing releases are never replaced.
