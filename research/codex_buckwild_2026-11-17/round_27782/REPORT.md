# Round 27782 — chronological calibration of NFL reception counts

## Head-coach review

R27781's opposing-center copula failed both Holm-adjusted comparisons; retrospective player selection, marginal error and missing prices limit the conclusion. Earlier rounds too often recycled exposed samples, relied on weak comparators or substituted status for progress. This round takes the explicit negative-binomial plus Platt equation in the idea bank, tests it against the uncalibrated model and reports the limitations. A substantive individual critique of every earlier round remains unfinished. The [preregistration](PREREG.md) lists six alternatives and selects this one.

## Walk-forward comparison

The preregistration and planned look were committed as `227c3dc0e` before this study loaded outcomes. For receptions of 1+, 3+ and 5+, the baseline is R27762's negative-binomial model with variance mu + 0.15 mu², using a player's prior eight recorded appearances, minimum five. The candidate fits a separate regularized logistic calibration of its logit for each threshold on strictly earlier season-weeks; each week is predicted before its outcomes enter subsequent fits. Evaluation is **9,634 player-games in 544 games** over 2024 and 2025; prior years provide initial training, with 16,511 to 25,858 earlier player-games used per weekly fit. The source and sample are previously exposed; the evaluation weeks are held out from their own calibration fits, not independently blinded seasons. Statistics are assumed available by the following week; historical receipt times and corrections were not established.

| Receptions | Metric | Raw NB | Calibrated | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.141085 | 0.141547 | +0.000462 | [−0.000708, +0.001583] | 1.0000 |
| 1+ | Log loss | 0.449555 | 0.442292 | −0.007263 | [−0.012045, −0.002782] | 0.0080 |
| 3+ | Brier | 0.158458 | 0.158702 | +0.000244 | [−0.000277, +0.000790] | 1.0000 |
| 3+ | Log loss | 0.488611 | 0.484320 | −0.004292 | [−0.006854, −0.001751] | 0.0072 |
| 5+ | Brier | 0.098416 | 0.098513 | +0.000097 | [−0.000384, +0.000550] | 1.0000 |
| 5+ | Log loss | 0.317684 | 0.315836 | −0.001849 | [−0.003586, −0.000212] | 0.1312 |

Differences are calibrated minus raw; lower is better. **Only the 1+ and 3+ log-loss comparisons survive Holm correction across all six tests.** The unadjusted 5+ log-loss interval excludes zero, but its adjusted p-value does not meet the criterion. Intervals are unadjusted percentile intervals from 5,000 whole-game resamples; they do not separately account for repeated players or common week shocks. Choosing the follow-up after R27762 adds selection exposure not captured by the within-study correction.

At 1+, mean raw/calibrated prediction was **72.24% / 74.30%**, versus **73.69%** observed; at 3+, **35.03% / 36.39%** versus **36.01%**; at 5+, **16.07% / 15.93%** versus **15.61%**. In the candidate's inclusive 70–90% band, 1+ had 3,841 predictions averaging **81.47%** with **81.15%** hits; 3+ had 1,286 averaging **77.84%** with **82.50%** hits; 5+ had 40 averaging **73.77%** with **75.00%** hits. These selected, correlated subsets are descriptive, not an independent test or a basis for a haircut.

The weekly dataset conditions on a recorded appearance; prospective lineup selection, contract terms, voids and player availability are unverified. No contemporaneous Kalshi asks, depth, fees or fills were joined. Market log loss, paper ROI and executable edge are unknown. **No promotion or live wiring.** This is look 2 of 3 on the existing reception sample and conservatively on its existing family; neither a new window nor a renamed sample resets that count.

## Custody and scoreboard

[Study code](study.py), [results and source hashes](results.json), the planned and scored ledger records, and [scoreboard entry](SCOREBOARD_ENTRY.md) preserve the design and result. Three synthetic tests passed for duplicate-week removal, strictly prior means, same-week exclusion from fitting and Holm adjustment. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27782/study.py`; source hashes matter because the source files are not frozen by this round.

No priced 750x+ paper ticket or paper hit was created; joint probability and fill-adjusted ROI are unavailable. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The shared scoreboard already contains unrelated working-tree changes; the scoped entry is also preserved separately and those unrelated changes are not staged. The existing as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its original 30-slate and coverage gates. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, placement code or protected process was accessed. The filesystem was below 25 GB free; this round made no bulky derived files of its own to compress, and nothing was deleted.
