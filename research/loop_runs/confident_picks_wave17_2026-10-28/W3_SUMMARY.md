# Wave17 W3 — joint ticket backtest

**NOT-READY.** Nine admitted graded legs (9/9), two games, one NBA live night (2026-10-21). Multiple historical graded nights were audited, but no other night supplies admitted legs. No admitted graded pregame or confirmed prop evidence.

Fresh ticket replay of all 13,939 frozen Wave15 rows under current clarification-aligned production rules. OUR model probability only: model≥89%, 0<ask≤90¢, model−ask≤15pp. All NBA participation, blowout, total-anchor and finished-combo gates apply unchanged. Each ticket has 2–4 legs, ≤1/player and ≤2/game. Enumerate every combination within source/timing/night without inspecting grades; never combine nights or sources.

| Source / timing / legs | Graded tickets | Hits | Joint hit | Mean product of model probabilities | Difference (pp) |
|---|---:|---:|---:|---:|---:|
| list_snapshots/pregame/2 | 0 | 0 | — | — | — |
| list_snapshots/pregame/3 | 0 | 0 | — | — | — |
| list_snapshots/pregame/4 | 0 | 0 | — | — | — |
| live_scans_v1/live/2 | 36 | 36 | 100.00% | 86.68% | +13.32 |
| live_scans_v1/live/3 | 70 | 70 | 100.00% | 80.57% | +19.43 |
| live_scans_v1/live/4 | 60 | 60 | 100.00% | 74.86% | +25.14 |
| pick_log/pregame/2 | 0 | 0 | — | — | — |
| pick_log/pregame/3 | 0 | 0 | — | — | — |
| pick_log/pregame/4 | 0 | 0 | — | — | — |
| real_kalshi/pregame/2 | 0 | 0 | — | — | — |
| real_kalshi/pregame/3 | 0 | 0 | — | — | — |
| real_kalshi/pregame/4 | 0 | 0 | — | — | — |

The same nine winning contracts generate all nonempty ticket samples. Alternate spread/total lines and shared games make these overlapping samples strongly dependent. Ticket count does not increase independent N: just one admitted night and two games. No independent-ticket confidence interval or evidence of model outperformance is claimed. The product assumes independence; observed joint success is compared on exactly the same fully graded tickets. Empty cohorts have null rates.

JSON records every captured night (including zero admission nights), all candidate/rejected/accepted counts, exact ticket legs, model products, outcomes and source/rule hashes. Missing grades remain ungraded. Frozen earliest-contract selection and grade-conflict exclusions are inherited; no new observations are claimed. Same-night captures do not prove quotes coexisted. Historical execution-price proxies and box-derived grades retain source limitations.

Readiness remains NOT-READY because admitted graded N is small and there is no multi-night admitted sample. Collect frozen model/ask/participation captures across future graded nights before assessing joint calibration. No rule changes, API calls, orders, or push; Odds API usage 0. The running Wave15 neartip collector was left untouched.

Reproduce: `python3 -m research.cal89.wave17_joint_backtest`. Validation: 44 offline tests passed (`tests/test_cal89_wave17_joint.py`, `tests/test_cal89_wave16.py`, `tests/test_parlay_rules.py`).

DONE
