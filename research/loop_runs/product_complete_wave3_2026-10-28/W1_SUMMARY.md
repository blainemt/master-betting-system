# W1 — HC paper lineup admission

Implemented in `hc_scanner.py` only: pregame paper rows accept explicit boolean `True` from frozen `pregame_starter` or `in_lineup`, unless either field or `starter` is explicitly `False`. Source field names are retained in `hc_lineup_evidence`. Missing/null evidence, truthy strings/numbers, historical starter rates and core status cannot supply confirmation. Input snapshots are not mutated. Live rows and shared `engine/parlay_rules.py` admission remain unchanged.

Model ≥89%, ask ≤90¢, model-minus-ask gap ≤15 points, blowout/bench/B2B restrictions, player/game caps and joint/EV floors remain enforced. HC runbook section documents the paper interpretation.

## Verification

`python3 -m pytest -q tests/test_hc_scanner.py tests/test_parlay_rules.py`: **58 passed**. Coverage includes populated 2/3/4/5-leg paper tickets from each frozen evidence field, absent/conflicting/nonboolean evidence, live isolation, no mutation, unchanged shared admission, and other safety gates. Existing offline/UI escape tests pass.

Read-only scan: `python3 -m hc_scanner --db data/master.db --date 2026-10-28` (equivalent `load_frozen`/`scan` calls used for detailed counts). No network, Odds API, orders, ticket logging, refreshes or database writes.

## October 28 result

300 frozen rows considered; **0 admitted; no 2–5-leg paper tickets**. No search truncation or ticket-level failures: no legs reached ticket search. The lineup fix reduces lineup rejections from **300 to 256**, recognizing all **44** explicit pregame starter rows. All 44 have null `in_lineup`; the other 256 lack both frozen evidence fields.

Remaining leg failures, ranked (overlap allowed, repeated list rows included):

| Gate | Rows |
| --- | ---: |
| Starter/confirmed lineup evidence missing | 256 |
| Model probability outside [0.89, 1] or missing | 240 |
| Ask outside (0, 0.90] or missing | 214 |
| Current/projected blowout | 49 |
| Bench or back-to-back | 10 |
| Model-minus-ask gap >0.15 | 0 |

Exact disjoint blockers among the 44 lineup-confirmed rows: **24 ask-only**, **18 ask plus model**, **2 model-only**. Thus even the two confirmed rows passing ask fail Model ≥89%; no legal tickets can be produced from this freeze without changing evidence or weakening a required gate.

Latest frozen source versions read: `list:alt50:all` v11; `list:alt50:nba` v9; `list:alt50:nfl` v1; `list:alt50:nhl` v1; `list:daily_top50` v2; `list:top100_all:nba` v8; `list:top100_all:nhl` v5; `list:top50_props:nba` v1. Source creation times range from 2026-10-28 16:15:07 to 17:57:23 UTC. These counts describe those immutable versions, not a refreshed board.
