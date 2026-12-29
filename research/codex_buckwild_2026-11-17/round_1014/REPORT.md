# Head coach: R1013 guarded one scoreboard and left the other exposed

R1013 found a real danger in the gate's game intervals and proposed a guard, but it did not apply it or score a settled market. The same unvalidated game key also reaches the loader's separate Brier comparison. Drill that path, then get back to precommitted native prices and complete settlement: neither a clean synthetic test nor another WAITING report beats the market.

## A second false-confidence path, demonstrated on fictional data

The [protocol](PREREG.md) was committed as `8750f2286` before this test. It names seven candidate mechanisms and opens zero new economic cohorts. This round formally reports the existing R929 real-ticket study and R790 college study; neither is scored, closed or retired by doing so. R929 remains **WAITING** for independent source and seal clearance. R790 remains **WAITING** through Dec 3 noon PT and its original full-finality and rule gates. This bounded check does not establish that every other cohort is ineligible.

The actual loader's `game_of` extracts the event suffix from a ticker. Its `brier_model_vs_price` clusters on that derived value and `game_clustered_mean_ci` falls back to the ticker for missing game IDs. The [test](test_brier_guard.py) supplies only fictional inputs, uses 2,000 draws and seed 1014, and calls those actual functions; no market data or outcome source is read. All figures in this table are invented fixtures, not betting performance. The intervals are differences in model and price Brier scores.

| Fictional input | True physical games in fixture | Original games reported | Original nominal 95% interval |
|---|---:|---:|---:|
| Two player-specific ticker suffixes, same game | 1 | 2 | [−0.21, +0.39] |
| Same rows, shared game identifier | 1 | 1 | [+0.09, +0.09] |
| Two distinct games | 2 | 2 | [−0.21, +0.39] |
| Two missing game identifiers, same game | 1 | 1 | [−0.21, +0.39] |

Thus the suffix case fabricates independence; the shared-key case gives a degenerate interval with only one cluster, and the missing-key case reports one game while its bootstrap uses two ticker fallbacks. This does not establish prevalence in actual data or measure a real model edge. The [full inputs and outputs](results.json) make the calculation reproducible.

A [proposed patch](proposed_brier_guard.patch) suppresses nonempty game counts and Brier confidence intervals until physical-game identity is validated, and updates the formatter to say why the interval is unavailable. It preserves model/price point estimates and empty-result behavior. It was tested in memory on all five fixtures and `git apply --check` passed; **the patch was not applied**. The shared loader's other uncertainty functions, upstream sources, and the separate R1013 gate guard still need review; suppressing this path is not a validated game-identity join. Do not enable mixed-source ingestion on this evidence.

## Market scoreboard and long tickets

The [attributable scoreboard entry](SCOREBOARD_ENTRY.md) carries the previously published selected, exposed, incomplete 476-side NBA/NHL reference, by sport and market: hit/model/ask **85.92% / 84.59% / 85.80%**, model/ask log loss **0.39956 / 0.37802**, and hypothetical recorded-ask plus unrounded one-contract fee-proxy ROI **−0.80%**. These figures are neither independent OOS evidence nor verified execution, and were not recalculated this round. **Live-tier only, understates historical loss (−$2.8k lifetime).**

Round-built 750x+ paper constructions / authenticated maker payouts / proven positive EV / newly settled priced tickets / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, calibrated joint probability, actual payout-implied chance and fill haircut are unknown. Gross break-even before costs is **0.133333% at 750x** and **0.100000% at 1000x**. No executable 99%-versus-50% opportunity was established. Zero new economic cohorts, newly scored cohorts, independent calibrated comparisons or model promotions.

## Film, limitations and disk

A byte-stream pass read **911** available direct numbered prior reports, **4,664,429 bytes**, path/NUL/content/NUL SHA-256 `33b4a53ee3c62193630e43cc21988203c415a12390d7de1b3b88bef9d24e4f65`; 102 of rounds 1–1013 were absent. The [prior coaching index](../round_1002/PRIOR_ROUND_REVIEW.md) is mechanical triage, supplemented by the recent reports. A byte pass is not a substantive individual scientific critique or replication of every round; that request remains incomplete. The comprehensive real/paper-leg regrade, latest independent OOS calibration, daily-grader repair, eligible real-price economic test and priced 750x system also remain incomplete. This diagnostic is not a substitute for them.

The final disk check showed **8,287,830,016 bytes** free, below 25 GB. This invocation created no bulky completed derived file eligible for space-saving compression, and freed no space. The shared scoreboard had other staged and unstaged changes; this round appended an attributable entry without committing their changes. The original named seals and H_SPREAD/R18F holdouts were respected; no R119 independent schedule audit was invented. No bets, orders, RFQs, venue tickets, account calls, deletions, pushes or protected-service changes occurred.

VERDICT_SUMMARY: separate real-ticket Brier path exhibits fabricated or degenerate game-cluster intervals in fictional fixtures; fail-closed patch proposed and tested, not applied. R929/R790 WAITING; 0 newly scored economic cohorts or promotions.
