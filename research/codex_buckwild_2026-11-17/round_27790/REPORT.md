# Round 27790 — NFL punt-attempt distribution

## Head-coach review
R27789's positive-dependence joint forecast worsened both scores and had miscalibrated marginals and no prices. Earlier rounds too often recycled exposed data, used weak baselines or reported gate checks as progress. A complete individual critique of every previous report remains unfinished. The [preregistration](PREREG.md) considered six hypotheses and selected the punt-count component of the idea bank's punt propensity and count-distribution ideas. This is an unpriced model diagnostic, not evidence of a trading edge.

## Historical comparison
The planned look and exact protocol were committed as `b2a583f73` before the evaluation outcomes were loaded. For each recorded punter appearance, the prior-only mean uses up to eight previous regular-season appearances, at least five. The candidate negative binomial has variance μ + 0.15μ², compared with a Poisson distribution with the same mean. The dispersion and 3+ and 5+ thresholds were fixed in advance.

The chronological evaluation contains **1,025 appearances in 539 games**, with 509 appearances in 2024 and 516 in 2025. Earlier seasons supply history; previous weeks within the evaluation seasons can inform later predictions. These historical files were previously researched: holdout means each forecast uses earlier observations and fixed parameters, not that the source was independently blinded. There were zero duplicate player/game or player/week rows after eligibility filtering. [Results](results.json) record the input hashes, row exclusions, and all scores.

| Threshold | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 3+ punts | Brier | 0.198780 | 0.203109 | +0.004329 | [+0.000669, +0.007948] | 0.0384 |
| 3+ punts | Log loss | 0.585185 | 0.593581 | +0.008395 | [−0.001609, +0.018025] | 0.1006 |
| 5+ punts | Brier | 0.211986 | 0.209360 | −0.002626 | [−0.004277, −0.000941] | 0.0042 |
| 5+ punts | Log loss | 0.617221 | 0.610048 | −0.007173 | [−0.011309, −0.003007] | 0.0008 |

Differences are candidate minus baseline; lower is better. Both 5+ comparisons meet the preregistered Holm-adjusted improvement criterion. The 3+ Brier score significantly worsens; 3+ log loss does not survive correction. The unadjusted percentile intervals and centered p-values use 5,000 whole-game bootstrap resamples. This clustering does not separately account for repeated punters or common week shocks, and Holm does not correct for the wider adaptive research program. A simple Poisson comparator does not establish that the candidate is well calibrated or optimal.

For 3+ punts, 368 candidate predictions in the inclusive 70–90% band averaged **76.51%** and hit **79.62%**; the 5+ band had zero observations. This selected band is descriptive and correlated. The archive conditions on recorded appearances; availability and potential zero-punt omissions were not independently verified. Historical receipt times, market availability, prices, settlement rules, fees and fills are unknown. There is **no promotion or live wiring**.

## Verification, ledger and scoreboard
Two synthetic tests passed for earlier-only rolling inputs, duplicate-week removal, probability bounds and Holm adjustment. The [study](study.py) checks that its preregistration and planned look match their committed versions before loading data, and refuses to rescore once a scored record exists. The scored look is recorded in the shared look-ledger directory. The separate [scoreboard entry](SCOREBOARD_ENTRY.md) preserves this result; the shared scoreboard has pre-existing unrelated modifications and those are not staged. Market log loss and paper ROI are unavailable. No priced 750x+ ticket or paper hit was created; joint probability and fill-adjusted EV are unknown. Gross fair break-even is 0.1333% for 750x and 0.1000% for 1000x before costs.

The as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its original 30-slate and coverage requirements; this report does not retire or change it. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed. The complete regrade of settled real/paper legs was not performed within this single-item round. Disk was below 25 GB free; this round produced no bulky derived files to compress, and no other process's files were altered or deleted.
