# Wave12 ticket backtest — paper only; NOT-READY

Frozen Wave11 earliest-contract history; source/timing cohorts overlap and are never pooled. PT event nights include only captured nights, not an all-calendar opportunity denominator. All captures enter selection; missing grades stay missing. Best independent-model ticket per size is selected before inspecting outcomes using the unchanged scanner (pool limit 30). Numeric gate is p≥.89, ask≤.90, p−ask≤.15; props additionally require captured starter and confirmed-lineup flags. Full eligibility also retains all risk, identity, uniqueness, game-cap, joint-floor and EV gates. Archived flags do not independently prove timely recorder evidence or simultaneous executable quotes.

| Source/timing | Size | Nights with full ticket / captured nights | Graded | Wins | Hit rate | Realized net / $1 |
|---|---:|---:|---:|---:|---:|---:|
| list_snapshots/pregame | 2 | 0/4 | 0 | 0 | None | None |
| list_snapshots/pregame | 3 | 0/4 | 0 | 0 | None | None |
| list_snapshots/pregame | 4 | 0/4 | 0 | 0 | None | None |
| live_scans_v1/live | 2 | 1/1 | 1 | 1 | 1.0 | 0.12189044590391407 |
| live_scans_v1/live | 3 | 0/1 | 0 | 0 | None | None |
| live_scans_v1/live | 4 | 0/1 | 0 | 0 | None | None |
| pick_log/post_start | 2 | 0/2 | 0 | 0 | None | None |
| pick_log/post_start | 3 | 0/2 | 0 | 0 | None | None |
| pick_log/post_start | 4 | 0/2 | 0 | 0 | None | None |
| pick_log/pregame | 2 | 0/5 | 0 | 0 | None | None |
| pick_log/pregame | 3 | 0/5 | 0 | 0 | None | None |
| pick_log/pregame | 4 | 0/5 | 0 | 0 | None | None |

| Source/timing/night | Captures | Binary | Numeric | Numeric + role | Full admitted |
|---|---:|---:|---:|---:|---:|
| list_snapshots/pregame/2026-10-21 | 455 | 413 | 23 | 0 | 0 |
| list_snapshots/pregame/2026-10-22 | 69 | 69 | 0 | 0 | 0 |
| list_snapshots/pregame/2026-10-28 | 318 | 0 | 0 | 0 | 0 |
| list_snapshots/pregame/2026-10-29 | 11 | 0 | 0 | 0 | 0 |
| live_scans_v1/live/2026-10-21 | 818 | 818 | 10 | 9 | 2 |
| pick_log/post_start/2026-10-20 | 799 | 666 | 0 | 0 | 0 |
| pick_log/post_start/2026-10-21 | 3 | 3 | 0 | 0 | 0 |
| pick_log/pregame/2026-10-21 | 5199 | 4128 | 0 | 0 | 0 |
| pick_log/pregame/2026-10-22 | 2267 | 1881 | 0 | 0 | 0 |
| pick_log/pregame/2026-10-23 | 90 | 90 | 0 | 0 | 0 |
| pick_log/pregame/2026-10-28 | 3487 | 0 | 0 | 0 | 0 |
| pick_log/pregame/2026-10-29 | 86 | 0 | 0 | 0 | 0 |

## W6 counterfactual confirmation

Frozen 28-leg fixture: baseline admits 0; synthetic starter/in_lineup flags admit 28. No outcomes or confirmation records are invented. This reproduces the scanner-stage W6 pool, not its recorder integration proof.

| Size | Valid combinations | Independent hit | Same-game dependence hit | All-dependence hit bounds | EV independent | EV same-game | EV bounds |
|---|---:|---:|---:|---|---:|---:|---|
| 2 | 364 | 96.3251% | 96.3251% | 96.3093%–96.8037% | 5.6377% | 5.6377% | 5.6204%–6.1626% |
| 3 | 3012 | 93.1120% | 96.1864% | 92.9736%–96.6644% | 17.3724% | 21.2479% | 17.1980%–21.8504% |
| 4 | 15453 | 88.3168% | 91.6863% | 87.8237%–94.8501% | 29.4510% | 34.3898% | 28.7283%–39.0272% |

Independent joint p is the product of model marginals. Same-game common-uniform assumes perfectly positively dependent successes inside each game (joint=min p), with independent games. Fréchet bounds allow arbitrary dependence across all legs and preserve the same marginals; neither scenario is a fitted correlation estimate. Bounds reflect dependence only, not model calibration error. Positive association can raise all-hit probability; this does not validate the model.

EV = joint p × estimated payout multiple − 1, net per $1, using production fitted markup and displayed fee. The production EV gate excludes the displayed fee; a passing ticket can have negative fee-inclusive EV. Quotes are estimates, not historical RFQs. Synthetic tickets have no empirical hit rate. Overlapping tickets/nights are not independent trials; no significance claims or annualized returns are justified. Zero eligible tickets means no ticket-level validation, not a measured zero hit rate.

Numeric + role counts describe leg availability only; size_possible in JSON is a count-only upper bound, before duplicate-player, game-cap, risk and EV exclusions. Full-rule structural counts and actual selected tickets are separate. Unknown dates, if present, are not inferred.

Full ticket identities, probability scenarios, per-night counts and input SHA256s: `research/cal89/w12_ticket_backtest.json`.

Reproduce: `python3 -m research.cal89.ticket_backtest`
