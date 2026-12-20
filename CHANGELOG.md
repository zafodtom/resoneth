# Changelog

## 0.2.1 — development
- Compact Web Playback, SVG controls, smooth estimated progress and readable source/output formats.
- Context tabs (artist, album, track, library); search can append or insert track, album or artist.
- Distinguish unavailable MPD control from running ALSA audio. No audio/agent or protocol changes.
- Initial NAS acceptance 12/12; follow-up: source-only hero, single player selector, non-destructive track selection, queue shuffle toggle, optimistic moves, pointer drag/drop and expandable queue.
- Follow-up acceptance: 28 passed, 1 failed, 6 not verified. Removed unsolicited whole-library shortcut; added upcoming-entry removal, reversible shuffle, drag preview/edge scrolling and virtualized rows. Second practical acceptance: 34 passed, 8 skipped, no failed checks. Final UI refinements preserve queue viewport on expand/collapse and reserve a fixed saving indicator in the header; re-test pending.

## 0.2.0 — 2026-12-20
- Verified single-player Core, Linux Agent and web playback baseline.
- Read-only NAS catalog, incremental scan, master queue and bounded MPD window.
- Pairing, reconnect, history, ratings and basic Studio.
- See docs/ACCEPTANCE_0.2.md for practical results and limitations.
- Multi-player hardware, display, clean installation and longer outages remain pending.
- Promotion changes version labels and documentation only; protocol remains v1.
