# Worker 1 — Freeze pipeline + history_n

Completed 2026-10-28. Local work only; Codex could not commit (`.git` read-only in sandbox). Orchestrator commits.

## Changes
- Wired `models.history_metadata.annotate` into Alt50, daily Top50 freeze, Props50/All100 (`top_lists`), Unders, and pregame/edge_log snapshot paths. New freezes carry `history_n`, `sample_size`, `rookie` (null unless known), `history_status`, `history_source`, `history_asof`, `history_season`. Low n never invents rookie=True. Existing snapshots not rewritten.
- Offline rebuild repairs Alt50 Markdown during backoff: prefers latest non-empty per sport tag, labels historical/not-reverified; empty states keep explicit reasons.
- Props50 empty Markdown now distinguishes missing Dabble candidate pool vs quote/model gate failures. No invented Dabble quotes.
- Unders: Oct 28 pool was 178 overs only; assists/threes qualification labels correct — no classifier change.
- Documented in `docs/FREEZE_PIPELINE.md` (history metadata + retained exports section).
- Tests: `tests/test_history_freeze.py` (4) + focused suite 90 passed / 5 subtests.

## Freeze counts at Worker 1 check (pre-backoff-clear rebuild)
| date | tag | n | history_n present |
|---|---|---:|---:|
| 2026-10-28 | alt50:all | 50 | 0 (pre-wiring snapshot) |
| 2026-10-28 | alt50:nba/nfl/nhl | 0 | — |
| 2026-10-28 | top100_all:nba | 100 | 0 |
| 2026-10-28 | top100_all:nhl | 40 | 0 |
| 2026-10-28 | unders | 0 | — |
| 2026-10-29 | top100_all:nfl | 10 | 0 |
| 2026-10-29 | others | 0 | — |

Rebuild during active Kalshi backoff skipped market work (expected). Post-backoff refresh+rebuild is orchestrated separately; new snapshots after that should include history fields.

## Blockers
- Kalshi HTTP backoff until ~2026-10-28T17:39:39Z blocked live refresh during Worker 1.
- Props50 needs authorized Dabble pregame captures.
- Unders empty until under contracts appear in qualifying markets.
- Git commit from Codex sandbox blocked; orchestrator commits.
