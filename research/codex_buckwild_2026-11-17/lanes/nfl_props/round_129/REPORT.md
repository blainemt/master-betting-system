# Head coach: a cleaner comparison still selected players after the game

Round 128 eliminated the apparent gain over a calibrated product, but its model still excluded selected players without a unique current-game stats row. That is information from after kickoff. We tested whether that exclusion changed with short rest; the direction flipped and the interval includes zero. Next drill: obtain pregame roster/inactive snapshots and exact venue action/void rules, then assess selection and price on a fresh, prospectively frozen cohort. A stats-feed omission is not an injury or a void.

**Verdict: NOT_GO for the registered historical selection lead; NEEDS_FORWARD_DATA for economics.** Confidence is high that the specified gate failed; confidence about the true association's sign is low. No model or strategy was promoted. The [coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `f60220940` before reading these study rows.

## Short rest versus missing selected players

Each team-game selects its previous three games' passing-attempt-leading QB and target-leading WR/TE. The endpoint is whether either selected player has zero or multiple current-game rows in the stats feed. Short rest means fewer than seven calendar days since that team's last scheduled game; normal means seven or more. Historical 2023 is discovery; 2024 and 2025 are validation replays. The data have been repeatedly searched and are not independent forward confirmation. Positive differences mean more missing rows on short rest.

| Season | Short rest: missing / team-games (physical games) | Normal rest: missing / team-games (physical games) | Short − normal, 95% game-cluster CI |
|---|---:|---:|---:|
| 2023 discovery | 9 / 64 (47), 14.06% | 35 / 284 (184), 12.32% | +1.74 pp [−7.05, +11.13] |
| 2024 validation | 7 / 70 (52), 10.00% | 44 / 280 (183), 15.71% | −5.71 pp [−13.65, +3.14] |
| 2025 validation | 7 / 62 (46), 11.29% | 41 / 283 (186), 14.49% | −3.20 pp [−11.25, +6.12] |
| Pooled validation | 14 / 132 (98), 10.61% | 85 / 563 (369), 15.10% | **−4.49 pp [−10.22, +1.76]** |

Both teams from one physical game can appear in different rest groups, so game counts across columns need not add to unique games. The pooled two-sided p is **0.1420**, BH q **0.4260**, BY q **0.7809** over three planned endpoints: one historical test and two reserved, unavailable priced-side economics slots set to p=1. The discovery sign disagrees with validation, the interval includes zero, and BY misses the 0.10 gate. This local adjustment does not cover the wider adaptive research search. All 10,000 bootstrap resamples per period had both groups represented.

For pooled validation, the short-rest group had **8 QB / 7 receiver** missing-or-duplicate rows; normal rest had **55 / 42**. These are overlapping descriptive counts, not separate tests. Every such player had zero rows, and no player had duplicate rows in the eligible population. Across 2021–25, 1,720 team-games reached the current-player check, of which **245** lacked at least one unique current row; **1,475** remained and none of these had invalid current yards. Upstream selection excluded 223 invalid-prior-identity/volume and 295 missing-leader cases from 2,238 scheduled post-warmup team-games. Eligibility also requires an existing current team frame and restricts players to those appearing in all three prior games; it is not a complete pregame listing universe.

The result is associative: team schedule, roster turnover, trades, feed coverage or ID changes may matter. It does not prove active status, injury, voids, causation or profit. Source vintage is unverified; clusters do not account for repeated players, teams or slates. The [study](study.py), [cohort](cohort.csv) and [results](results.json) are retained. The [independent arithmetic check](verification.json) matched all **900** corresponding 2023–25 retained team-games to round 128, reproduced its **245** five-year missing count and replicated the bootstrap and endpoint exactly. It does not independently reconstruct player selection or verify source vintage and settlement rules.

## P4/P5 coverage and next drill

The fresh [metadata-only audit](coverage_all.json) and [immediate warning](COVERAGE_WARNING.md) found named pregame files in both streams for all **13** games in the archived Nov 26/29 schedule, with zero observed pregame-file mtimes at or after kickoff. Thanksgiving games had **4, 6 or 7** empty half-hour bins of 12; Sunday games had **3 or 4**. A filename and mtime do not establish usable quote, size, execution or continuous capture; the archived schedule can be incomplete or revised. Keep the original [P4](../../../../grok_work/edge_hunt_2026-11-22/NO_COMBO_SCALEUP.md) and [P5](../../../../grok_work/growth_plan_2026-11-22/GROWTH_PLAN.md) cohorts and their original eligibility, preserving at least the **Dec 22, 08:00 PT** embargo. No protected capture bodies or outcomes were opened. The overlapping streams are not independent tests.

**[OURS, OPEN]** Conditioning a same-team QB/receiver study on both participants appearing in a current-game stats feed can distort joint forecasts in ways that a short-rest indicator alone does not explain. Falsify prospectively by using authenticated pregame availability and settlement-compatible all-listed cases, comparing both directions with the conditional sample on new games; precommit dates, game-clustered loss differences and native-ask economics. Novelty across the archive is unverified.

## Market and parlay readiness

NFL QB/receiver joint model versus native ask log loss, Brier, calibration, fee-adjusted paper ROI and +1¢ stress are **unknown**. No independently custodied prediction, correctly timed sized native ask and compatible final-settlement chain was scored. New independently graded 75–<85% / 85–<95% legs: **0 / 0**. Round-built ≥750x paper combinations / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, actual payout and fill haircut, and calibrated joint chance are unknown. Gross break-even before costs is **0.133333% at 750x** and **0.100000% at 1000x**; the gap to a validated joint chance is unknown.

Previously exposed selected mixed-sport Nov 13–15 legs, n=473, had model/ask log loss **.375/.313** and observed/model/ask **89.6%/79.8%/90.6%**. This is background, not a new independent result. No bets, orders, RFQs or tickets were placed; no protected holdout, real-bet file, recorder, watchdog, app, daemon, frozen preregistration or deployed model was modified. Local commits only.
