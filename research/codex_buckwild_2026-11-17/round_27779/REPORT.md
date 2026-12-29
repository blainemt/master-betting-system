# Round 27779 — chronological calibration of goalie saves

## Head-coach review

R27778 improved on a simple Poisson baseline but left substantial calibration error; the data were exposed, and no prices were available. Earlier rounds recycled historical windows and treated status reports as progress. The drill is to test a specified improvement with earlier-only fits, count the overlapping look honestly, and keep predictive improvement separate from executable edge. A substantive individual critique of every prior round remains unfinished.

Six alternatives are in the [preregistration](PREREG.md). The selected test adapts the idea bank's proposed negative-binomial plus Platt calibration to NHL goalie saves. R27778's observed errors motivated the choice, so this is an exposed-data follow-up, not a blind replication. The preregistration and planned look were committed as `2278cbf4b` before running the study.

## Walk-forward comparison

The baseline uses R27778's fixed negative-binomial probabilities for 25+ and 30+ saves. For each threshold, a separate regularized logistic calibration is fit using only earlier game dates, beginning with the earlier 2023–24 season, then updated after each 2024–25 date. Same-date observations never enter their own fit. The evaluation comprises **2,539 goalie starts in 1,311 games**, October 4, 2024–April 17, 2025. The seasons and sample were previously researched. The stored game date is used as the ordering proxy; exact outcome availability times were not independently certified.

| Threshold | Metric | Raw | Calibrated | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 25+ saves | Brier | 0.250534 | 0.250905 | +0.000371 | [−0.002933, +0.003540] | 1.0000 |
| 25+ saves | Log loss | 0.694645 | 0.695062 | +0.000418 | [−0.006388, +0.006941] | 1.0000 |
| 30+ saves | Brier | 0.185234 | 0.181228 | −0.004007 | [−0.005095, −0.002910] | 0.0008 |
| 30+ saves | Log loss | 0.557201 | 0.548473 | −0.008728 | [−0.011126, −0.006267] | 0.0008 |

Differences are calibrated minus raw; lower is better. The 30+ comparisons survive Holm correction over the four preregistered comparisons; neither 25+ comparison does. Intervals are unadjusted percentile intervals from 5,000 whole-game resamples. Game clustering retains both goalies from a game but does not separately address repeated goalies or shared date and team effects; finite simulation limits p-value resolution.

Calibration remains imperfect: for 25+, raw mean **46.82%**, calibrated mean **55.14%**, observed **49.98%**; for 30+, raw **30.61%**, calibrated **28.40%**, observed **23.40%**. The calibrated 70–90% band contains four 25+ forecasts (71.78% mean, 75% hits) and no 30+ forecasts, far too little for inference. Improving proper scores did not remove average error in this evaluation season.

This goalie-start sample overlaps R27776 and R27778 and is now **closed at three sample looks**; no new variant or window may be scored on it. The earlier 2023–24 season and prior 2024–25 dates train the calibrator; each predicted game's data are held out from its own fit, but the evaluation season and choice of calibration were already exposed to prior results. Starting-goalie identification is retrospective, and source receipt, contractual voids, Kalshi asks, fees and fills are not verified. Market log loss, paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody, scoreboard and checks

[Study code](study.py), [results and source hash](results.json), and planned and scored ledger records preserve the fixed design. Two synthetic tests passed for the minimum training rule, finite calibration and exclusion of the entire current date. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27779/study.py` against the recorded input hash; the code checks that the preregistration, planned look and reused preparation code match their committed revisions.

The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) records the NHL goalie-save metrics; no priced 750x+ ticket or paper hit was created. Gross fair break-even chances before costs are 0.1333% at 750x and 0.1000% at 1000x. No joint probability or fill-adjusted EV is available. The shared scoreboard contains extensive unrelated working-tree changes, so only this round's appended entry and its scoped copy belong to this work.

The outstanding A1/A3/A4 as-of coefficient preregistration is formally reported, unfit and unscored; its 30-distinct-slate and coverage gates remain in force. The fwd_dec3 gate was not checked. No sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed. Disk was about 3.9 GiB free at inspection, below the 25 GB trigger; this round created no bulky derived files of its own to compress. No files were deleted.
