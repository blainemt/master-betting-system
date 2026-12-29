# Round 27776 — goalie saves and goals allowed joint

## Head-coach review

R27775's receiver-under copula worsened log loss, and its poorly calibrated marginals and absence of market prices limited what could be learned about dependence. Many older rounds repeated exposed outcomes or gate-status reports; neither counts as independent evidence. The prereg lists six candidate ideas and selects one. A substantive individual critique of every prior round remains unfinished; this review addresses the immediate result and recurring failures.

## Registered historical result

The idea bank proposes a joint distribution for goalie saves and opponent goals after an empty-net adjustment. This paper study tests a narrower proxy: a starting goalie's **25+ saves and 3+ goals charged**, with goals charged calculated as shots against minus saves. It does not model team goals scored against a replacement goalie or empty net, nor establish exchange settlement rules. The starter was selected retrospectively, so the study conditions on who actually started rather than forecasting that decision.

The preregistration and look were committed as `2a3337f68` before scoring. For each goalie the two marginal probabilities use his prior 16 recorded starts, with at least eight and beta(1,1) smoothing; observations on the same date never enter one another's history. A fixed positive Gaussian copula (latent correlation +0.15) was compared with the product of those same marginals. Neither the copula parameter nor the thresholds were tuned on the test. Each prediction uses prior dates only, including earlier dates in the evaluation seasons. The fixed equation is evaluated on 2023–24 and 2024–25: **5,063 starter-games, 2,621 games, 92 goalies**. These historical data were previously exposed and are not a globally blind holdout.

| Metric | Independence | Positive copula | Copula − independence | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.206165 | 0.207588 | +0.001423 | [+0.000872, +0.001969] | 0.000400 |
| Log loss | 0.601797 | 0.604294 | +0.002497 | [+0.001077, +0.003885] | 0.000400 |

Lower is better. Both scores **worsened**, with both comparisons surviving the two-test Holm correction. The intervals are unadjusted percentile intervals from 5,000 whole-game resamples; game clustering does not address repeated goalie or shared date and team dependence. The resampling p-value resolution is limited by 5,000 draws.

The joint occurred **1,436/5,063 times (28.36%)**, against **31.11%** predicted by independence and **33.21%** by the copula. Marginal saves forecasts averaged **56.73%** versus **55.09%** observed; goals-charged forecasts averaged **54.16%** versus **54.59%** observed. The candidate's 70–90% band had just **3** observations, mean forecast **71.64%**, with zero hits; it is too small to interpret. The marginal mismatch and selection on actual starting status prevent a clean conclusion about the true dependence parameter; the result rejects this fixed candidate as an improvement on this baseline, not all positive dependence models.

The historical archive's box scores do not prove when information or starter status became available, who was listed on the market, whether a contract would be voided, or that either leg was fillable. No timestamped Kalshi ask, quote size, fee, fill or same-game combo price was joined. Consequently market log loss, paper ROI and executable parlay EV are unavailable. No promotion or live wiring.

## Custody and scoreboard

[Preregistration](PREREG.md), [study](study.py), [results and input hash](results.json), and planned/scored ledger entries record the comparison. The separate [scoreboard entry](SCOREBOARD_ENTRY.md) is appended to the shared scoreboard without staging its unrelated existing changes. No priced 750x+ paper tickets or hits were created; joint ticket chance and fill-adjusted EV are unavailable. Gross fair chances before costs are 0.1333% and 0.1000% for 750x and 1000x respectively.

The as-of A1/A3/A4 coefficient preregistration is formally reported but not scored; the original 30-distinct-slate and coverage conditions remain intact. No fwd_dec3 gate was checked and no sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed. The already-closed NHL game-winner family was not rescored.

Run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27776/study.py` against the recorded source hash. Two synthetic tests passed for copula arithmetic, prior-only histories and same-day duplicate exclusion. The filesystem had about 20 GiB free, below the 25 GB trigger; this round produced no bulky derived files to compress and deleted or archived no other process's files.
