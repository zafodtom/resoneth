# Resoneth — Open High Fidelity

Personal-first, local-first high-fidelity music system. Architecture approved 2026-12-19; Audio Foundation manual baseline verified; installer re-run verified on reference player. No dependency on Volumio. Public source is a convenience, not a commitment to support third parties.

Česky: vlastní lehký hudební systém pro NAS, Raspberry Pi a později Windows. Prioritou je kvalita zvuku, stabilita a jednoduché používání.

Read [ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), [ROADMAP.md](ROADMAP.md), [AGENTS.md](AGENTS.md) and [docs/HARDWARE.md](docs/HARDWARE.md) before development. Czech specification is authoritative; maintain English documentation alongside implementation. License decision pending dependency review (Apache-2.0 preferred). See [Player setup](docs/PLAYER_SETUP.md) for verified baseline and remaining clean-install acceptance.

Version 0.2.0: [Core and Player setup](docs/CORE_PLAYER.md). Single-player NAS integration accepted; see [acceptance results](docs/ACCEPTANCE_0.2.md). Stable single-player development baseline; multi-player acceptance pending.

Development 0.2.1: [combined acceptance and MPD experiment](docs/ACCEPTANCE_0.2.1.md). Not yet released.

Release candidate [0.3.0 · Library & Studio](docs/STUDIO_0.3.md). SQLite v3 and protocol 1 unchanged from alpha.4; no Player Agent update or reindex required. Final NAS acceptance pending before merge/tag/release. Back up the entire stopped data directory before upgrade.
