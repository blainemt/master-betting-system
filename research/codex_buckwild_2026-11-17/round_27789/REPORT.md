# Round 27789 — college player assist/rebound joint probabilities

## Coach's review
R27788 improved one assist threshold and worsened another on exposed historical appearances with no prices. That is a useful model comparison, not a betting edge. Prior rounds have often recycled samples, selected weak baselines, or mistaken status updates for progress. The [protocol](PREREG.md) considered six ideas and selected the same-player cross-stat dependence idea from IDEAS_BANK.md. The individual critique of every prior report remains unfinished. The planned look and fixed protocol were committed as `05873ec92` before scoring.

## Historical result
For each eligible college player appearance in encoded regular seasons 2025 and 2026, the two marginal probabilities use at most the previous ten eligible appearances, minimum seven, strictly before the date, with one success and one failure added for smoothing. Encoded seasons 2023–24 supply initial history; earlier evaluation-season appearances can inform later forecasts. The baseline multiplies the 3+ assists and 6+ rebounds marginal probabilities. The candidate adds fixed positive dependence using `pq × (1 + 0.5 × (1 − p) × (1 − q))`. It is an FGM adaptation of the idea bank's same-player cross-stat floor dependence idea, not a fitted minutes model. The chosen coefficient is assumed, not estimated.

**211,850 appearances, 6,718 players, 12,359 games**: encoded 2025 has 106,231 and 2026 has 105,619 appearances. These archives were previously researched; this is chronological prior-only prediction, not an independently blinded holdout. Of 799,664 input rows, 305,740 were invalid or ineligible, 42 duplicate player-date rows were removed, and 282,032 were initial-history or insufficient-history rows. Source hashes and counts are in [results.json](results.json).

| Metric | Independent baseline | Positive-dependence candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.049913 | 0.050472 | +0.000559 | [+0.000522, +0.000595] | 0.000400 |
| Log loss | 0.188148 | 0.190785 | +0.002637 | [+0.002437, +0.002832] | 0.000400 |

Lower loss is better. Both adjusted comparisons favor the independent baseline, so the fixed positive-dependence candidate **fails** the preregistered improvement rule. The intervals are unadjusted percentile intervals from 5,000 whole-game bootstrap draws; the two-sided p-values are Holm-adjusted across the two scores. Shared players, teams and dates are not separately clustered, and Holm does not account for the wider adaptive research history.

Mean predicted joint probability was **6.72%** for independence and **7.84%** for the candidate versus **5.76%** observed. Mean assist probability was **25.40%** versus **21.06%** observed, and mean rebound probability was **24.46%** versus **19.85%** observed. Thus overestimated marginals plausibly contribute to the candidate's worse score; the experiment does not identify the true cross-stat dependence or establish that all positive-dependence models fail. In the candidate's selected 70–90% band, 81 forecasts averaged **74.41%** and hit **61.73%**. These correlated, model-selected cases are descriptive and thin.

A recorded appearance is not a prospectively known lineup, and receipt times, corrections, exchange contract terms, voids, prices, fees, depth and fills are not authenticated. Market log loss and paper ROI are unavailable. No promotion or live wiring. Count this conservatively as the **third and final look** on the overlapping college player appearance sample used by R27787 and R27788, despite distinct targets. The planned and scored ledger records identify the distinct family and this overlap; older unindexed work cannot be excluded.

## Scoreboard and operations

The shared scoreboard entry and [standalone copy](SCOREBOARD_ENTRY.md) report the model scores and calibration. No priced 750x+ paper ticket or paper hit was created; joint ticket chance and fill-adjusted EV are unknown. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. Three synthetic tests passed for strictly prior history and duplicate dates, probability bounds and Holm adjustment, and whole-game bootstrap output. [Study code](study.py) refuses to score after the scored record exists.

The as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its original 30-slate and coverage requirements. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, placement code or protected process was accessed. The requested complete regrade and individual critique of every prior round were not performed within this single-item round. Available disk was approximately 3.8 GiB, below 25 GiB; this round produced no bulky derived files to compress, and no other process's files were altered or deleted.
