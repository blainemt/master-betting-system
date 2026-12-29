# Round 27825 — walk-forward earned-run calibration

## Head-coach review

R27824 exposed a real weakness: its 70–90% predictions for 2+ earned runs were badly overconfident, even though the negative-binomial model beat Poisson. A comparison with a weak unpriced baseline is not a betting edge. The earlier run repeatedly mistook recycled historical samples, shifting windows and status checks for progress; individual substantive critiques of every previous round remain unfinished. This round's [preregistration](PREREG.md) considered six directions and chose one concrete calibration repair.

## Result

Monthly, threshold-specific Platt calibration of R27824's fixed negative-binomial probabilities improved all four preregistered proper scores on **8,856 recorded starting-pitcher appearances in 4,807 games**. The candidate was chosen after seeing R27824's results, and the same evaluation outcomes had already been examined. These seasons are chronologically out of fit at each prediction but **not a blind or independent holdout**. The comparison is against the uncalibrated historical model, not a market.

| Earned runs | Score | Baseline | Calibrated | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 2+ | Brier | 0.245161 | 0.234272 | −0.010889 | [−0.012986, −0.008853] | 0.000800 |
| 2+ | Log loss | 0.687927 | 0.661343 | −0.026584 | [−0.031648, −0.021569] | 0.000800 |
| 4+ | Brier | 0.206091 | 0.196827 | −0.009264 | [−0.011181, −0.007401] | 0.000800 |
| 4+ | Log loss | 0.619940 | 0.582440 | −0.037500 | [−0.044628, −0.030720] | 0.000800 |

Differences are calibrated minus baseline; lower is better. All four survive the preregistered four-test Holm rule. The 5,000 paired bootstrap draws resample whole games; intervals are unadjusted and do not separately cover repeated pitchers, shared dates, uncertainty from model refitting, or this broad adaptive research program.

The 2+ candidate averaged **63.26%** versus **62.10%** observed, and its inclusive 70–90% band contained just **77 starts**, averaging **70.89%** versus **70.13%** hits. R27824's corresponding uncalibrated band had 2,694 starts, so this is a materially different selected group, not a like-for-like proof that the original tail is fixed. For 4+, the candidate averaged **28.59%** versus **26.99%** observed and had no predictions in that band. These descriptive bands are not separate hypothesis tests.

The fixed model uses 5–10 prior starts; 2022 initializes histories, and 2023 provides initial calibration training. For each of 14 evaluation months in 2024–25, the separate 2+ and 4+ models fit only records before that month. Training grew from **4,262 to 12,450** starts. Starting status is known retrospectively; historical stat receipt times, lineup information, corrections and settlement terms were not authenticated. Thus the calendar split does not establish that all inputs were available at an actual pregame decision. The model omits workload, opponent and park. No matched Kalshi asks, fees, executable depth or fills were available, so market log loss, paper ROI, executable edge and joint-ticket EV are unknown. **No promotion or live wiring.**

## Custody and verification

The [protocol](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/MLB_R27825_STARTER_ER_CAL_LOOK.jsonl) were committed as `6d623f5cf` before scoring, and implementation followed as `8f38a3b59`. The [scored ledger entry](../../codex_manager/look_ledger/MLB_R27825_STARTER_ER_CAL_SCORED.jsonl) counts this as the second of three permitted looks at the R27824 sample and the first identified look in the calibration family; older unindexed research cannot be ruled out. The runner refuses to score again once its results or scored entry exist. The eight source hashes matched R27824 both before and after scoring, and its preparation code matched its committed version. Two synthetic checks passed for earlier-month training isolation and Holm adjustment; [results](results.json) include hashes and every fold coefficient.

The existing A1/A3/A4 as-of coefficient protocol remains formally unfit and unscored under its unchanged 30-distinct-slate and coverage gates. The requested college clock analysis, 70–90% player-line reliability curve and NHL v2 grade/v3 test were already completed in R27761, alt-line lane R74 and R27760 respectively; the curve and haircut excluded exactly 0.90. This round did not check the fwd_dec3 gate, inspect sealed outcomes, use a live database, read real-bet files, alter placement code or protected processes, or place orders.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records available model-only scores. The shared scoreboard had unrelated unstaged edits, so they are not staged. No priced 750x+ paper ticket or new paper hit was produced; gross break-even probabilities before costs are 0.1333% at 750x and 0.1000% at 1000x. Regrading all real/paper legs and individual critiques of all previous rounds remain unfinished. Available disk remained below the 25 GB trigger; this round created no bulky derived files of its own to compress, and deleted nothing.
