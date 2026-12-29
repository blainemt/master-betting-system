# Round 27819 — batter strikeout calibration

## Head-coach review

R27818's recent-weighted model lost to equal weights and underpredicted 1+ strikeouts on exposed, unpriced data. Earlier rounds too often treated status checks, weak comparisons or repeated historical results as progress toward a betting edge. This test addresses the observed probability error but cannot prove an executable advantage. An individual substantive critique of every earlier round remains unfinished. The [preregistration](PREREG.md) considers six ideas and selects the idea bank's negative-binomial plus Platt layer.

## Results

Fit separate logistic calibrators on **42,401** eligible batter starts in 2024 and evaluate **42,443** eligible starts in **2,425 games** in 2025. The 2025 season was held out from calibration fitting but already exposed in R27818; this adaptive study is not blind validation. Each raw input uses a batter's preceding five to ten starts on strictly earlier dates. Earlier 2025 outcomes can update later histories. Starting status and appearances are known retrospectively, and 3,698 duplicate batter-date rows were excluded across the source period.

| Event | Metric | Raw negative binomial | Calibrated | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ strikeouts | Brier | 0.240561 | 0.230414 | −0.010146 | [−0.011251, −0.009048] | 0.000800 |
| 1+ strikeouts | Log loss | 0.677759 | 0.653342 | −0.024417 | [−0.026978, −0.021897] | 0.000800 |
| 2+ strikeouts | Brier | 0.171114 | 0.168092 | −0.003021 | [−0.003551, −0.002491] | 0.000800 |
| 2+ strikeouts | Log loss | 0.527824 | 0.516394 | −0.011430 | [−0.013183, −0.009643] | 0.000800 |

Lower is better; all four differences satisfy the registered Holm-adjusted improvement criterion. The intervals are unadjusted percentile intervals from 5,000 whole-game bootstrap draws; the centered-bootstrap p-values are Holm-adjusted across four comparisons. They do not separately account for repeated batters, shared dates, calibration-fit uncertainty or the broader adaptive search. The comparator is an assumed, uncalibrated distribution, and its dispersion was not fitted.

For 1+, calibrated forecasts averaged **61.87%** versus **61.89%** observed; the 70–90% forecast band had **2,670 starts**, averaging **72.01%** versus **73.37%** observed. For 2+, mean forecast was **22.40%** versus **21.99%** observed; no forecast entered the 70–90% band. These are descriptive, selected and dependent observations, not proof of calibration. The fitted 1+ intercept/slope are 0.4189/0.4434 and 2+ −0.6963/0.4116; they are sample-specific research estimates.

No authenticated pregame lineup, historical corrections timeline, Kalshi ask, settlement terms, fee, depth or fill was established. Market log loss, paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody and checks

The [planned look](../../codex_manager/look_ledger/MLB_R27819_BATTER_PLATT_LOOK.jsonl) and protocol were committed as `eb58ec778` before outcome scoring. The [scored record](../../codex_manager/look_ledger/MLB_R27819_BATTER_PLATT_SCORED.jsonl) is the first identified look in this feature family and second on the overlapping sample; older unindexed work cannot be excluded. [Code](study.py) checks the committed protocol, source hashes and previous registrations and refuses repeat scoring; [results](results.json) include source hashes. Three synthetic tests passed, covering train/test isolation, insufficient training and finite Holm-adjusted results. sklearn emitted a penalty-deprecation warning but no convergence warning.

The as-of A1/A3/A4 preregistration remains unfit and unscored under its existing gates. This round did not check fwd_dec3, access sealed outcomes, live databases or real-bet files, alter protected processes or placement code, or place orders. No priced 750x+ paper ticket or paper hit was produced; joint probability, fill-adjusted EV and paper ROI are unknown. Gross break-even probability is 0.1333% at 750x and 0.1000% at 1000x before costs. The [scoreboard entry](SCOREBOARD_ENTRY.md) records the result. Broad regrading and individual critiques of all earlier rounds remain unfinished. Disk was approximately 21 GiB free, below 25 GiB; this round created no bulky derived files to compress and deleted nothing. The shared scoreboard already contained unrelated working-tree edits, so they are not staged.
