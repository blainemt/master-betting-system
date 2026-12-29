# Round 27857 — tight-end usage slope

## Head-coach review

R27856 delivered no score because its external source was inaccessible. That was a transparent abort, not evidence for a soccer model. Across the program, repeated status-only rounds and exposed historical forecasts without authenticated prices have not proved a betting edge. The [preregistration](PREREG.md) lists five possible directions and selects the usage-slope equation. Individual substantive critiques of every earlier round remain unfinished.

## Walk-forward result

On 3,043 recorded tight-end appearances across 544 games and 154 players, adding a fixed recent-usage slope improved prediction of whether the player would take at least half of offensive snaps, **conditional on appearing**. The evaluation covers 1,532 appearances in 2024 and 1,511 in 2025; each forecast used only preceding weeks, with earlier evaluation weeks allowed to update later forecasts. The full archive contained 10,465 TE rows, 780 excluded by eligibility and zero duplicate rows. The baseline averaged 44.21%, the candidate 44.32%, and the event occurred 43.08% of the time.

| Metric | No-slope baseline | Slope candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.141626 | 0.134905 | −0.006721 | [−0.009374, −0.004135] | 0.000400 |
| Log loss | 0.442834 | 0.426645 | −0.016189 | [−0.022542, −0.009898] | 0.000400 |

Lower is better. Both comparisons meet the fixed improvement criterion. The percentile intervals use 5,000 whole-game resamples and are not multiplicity-adjusted; the two p-values are Holm-adjusted. The study uses retrospective, previously exposed history, a fixed slope coefficient and a relatively simple baseline. Game clustering does not separately capture repeated players, shared weeks, source revisions, or the broader adaptive research search. The result cannot forecast inactive players, establish a causal role change, validate player-line probabilities or demonstrate an executable edge.

There are no matched Kalshi asks, fees, settlement terms, sizes or fills. Market log loss and ask-based paper ROI are unavailable. No promotion or live wiring is supported. A prospective, pregame, price-matched player-line study with verified player availability would be needed before practical use.

## Custody and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27857_TE_USAGE_SLOPE_LOOK.jsonl) were committed as `fe2b519aa` before scoring. The [implementation](study.py) passes two synthetic tests for the fixed equation, current-outcome exclusion and duplicate-week handling. [Results](results.json) and the [scored look](../../codex_manager/look_ledger/NFL_R27857_TE_USAGE_SLOPE_SCORED.jsonl) record the one registered analysis. The matching family and sample are at their first identified scored look; older unindexed work may exist. No additional variants were scored.

The scoreboard records a model-only NFL tight-end snap-share result. No 750x+ priced ticket, verified fill, paper hit, fill-adjusted joint chance or ROI was produced. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The as-of A1/A3/A4 coefficient study remains formally unfit and unscored under its existing gates; they were not waived. The earlier clock, NHL v2/v3 and player-line reliability work is recorded in R27761, R27760, the December 9 clock build and alt-line lane R74.

No fwd_dec3 gate, sealed outcome, live database, real-bet file, placement code or protected process was accessed; no bets or orders were placed. Disk was below 25 GB free during this round; it generated no bulky derived files eligible for compression, and nothing was deleted. A comprehensive regrade of settled legs was not performed in this single-item round.
