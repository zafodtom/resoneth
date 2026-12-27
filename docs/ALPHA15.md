# 0.9.0-alpha.15 — Player acceptance fixes

Baseline: alpha.14 `e0f85e4`, retaining import functionality, schema 7 and protocol 1. Independent GUI report received 2026-12-27: 44 PASS, 2 FAIL, 9 PARTIAL, 4 BLOCKED, 7 N/A; exact deployed version and physical sound were not verified. No personal library details reproduced here.

| ID | Change | Retest |
|---|---|---|
| RPL-01 | Selected device header uses the Player's current transport state, including degraded availability. | Next, Previous, pause, play, reload, switch devices. |
| RPL-02 | Wikidata search batches P31 type checks with the same conservative rules as preview; incompatible candidates excluded; localized preview errors. | Test multiple real songs/artists/albums, including ambiguous names, linked records, no matches and service outages. Do not infer identity merely from type. |
| RPL-03 | Prepared track uses catalog duration; stopped progress is zero. | Stop, empty queue and refill, then play and pause. |
| RPL-04 | Unknown queue count is shown as a dash; confirmed empty queue shows zero. | First load, reload and offline failure. |
| RPL-05 | Czech pluralization, provider format display and readable errors. | One/two/five candidates or selections, legacy cached format list. |
| UX-01/04 | Search year, edition, audio format and full path hint; complete titles on hover. | Multiple releases with same track names. |
| UX-02 | Confirm replacement of nonempty receiving queue; existing revision conflict protection remains. | Cancel and confirm on disposable queues. |

Desktop Player at 800 × 480 is lower priority; dedicated Touch remains unchanged. No new transport features or forced provider matches. No audio, schema, import protocol or native client change. No physical deployment, main merge or release.

Local checks: 11 Control unit tests passed; 2 focused Python tests passed (mock Wikidata and isolated SQLite search); TypeScript/Vite production build performed. Physical NAS/Player and existing alpha.14 A01–A14 acceptance remain open. Check Actions on this candidate before rollout.

CI follow-up: first isolated-lab run started both containers but failed on a stale alpha.14 literal in the health assertion; compare to the repository VERSION instead. The full Core unit suite and Control unit/build steps passed on that first candidate. Recheck the new commit's full CI.
