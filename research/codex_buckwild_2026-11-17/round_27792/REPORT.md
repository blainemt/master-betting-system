# R27792 — linebacker tackle recency

## Head-coach review

R27791 improved a joint prediction against a simple independence baseline, but the marginal forecasts were badly calibrated, the games were exposed and prices were missing. Prior rounds too often recycle historical samples, compare weak baselines or confuse status checks with progress. The next drill is an independently priced forward test, not interpreting a better historical score as a bet. A substantive individual critique of every prior round remains unfinished. The [preregistration](PREREG.md) considered six hypotheses and fixed only the four-appearance recency equation, backlog B-FORM-01.

## Registered historical test

The preregistration and planned look were committed as `7cf1a0bd5` before historical outcomes were read. For each LB appearance, use the previous eight recorded tackle totals, at least five, from earlier season-weeks. The incumbent negative-binomial forecast uses their equal mean and variance `mu + 0.15 mu²`; the candidate uses the same distribution and weights the prior appearances with a four-appearance half-life. Both forecast at least 3 or at least 6 solo-plus-assisted tackles. There was no parameter or threshold search.

The 2024–25 evaluation has **4,873 appearances**, **296 players** and **544 games**; 2,200 and 2,673 appearances by season. Earlier appearances in those seasons may inform later predictions. Input hashes and the eligibility and game counts matched the R27772 sample exactly; this is its **second sample look of three**, and the first identified look on this feature family. The seasons and archive were previously exposed, so this is chronological out-of-fit evaluation, not an independently blinded holdout. Only recorded appearances are assessed; pregame availability, DNPs, tackles grading and contract settlement are not authenticated.

| Threshold | Metric | Equal-weight | Recency | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 3+ | Brier | 0.182391 | 0.179771 | −0.002620 | [−0.003890, −0.001337] | 0.000800 |
| 3+ | Log loss | 0.540817 | 0.534945 | −0.005872 | [−0.008972, −0.002775] | 0.000800 |
| 6+ | Brier | 0.131365 | 0.129217 | −0.002148 | [−0.003116, −0.001138] | 0.000800 |
| 6+ | Log loss | 0.423081 | 0.415217 | −0.007864 | [−0.011119, −0.004518] | 0.000800 |

Lower is better; all four improvements meet the predeclared Holm-adjusted criterion. The percentile intervals use 5,000 resampled games; intervals are unadjusted and do not separately account for repeated players, teams or week shocks. Holm covers these four comparisons, not the broader adaptive research history. There is no price, fee, fill, or economic comparison. **No promotion or live wiring.**

For 3+, candidate mean p was **55.22%** versus **56.02%** hits; its 70–90% band averaged **81.72%** versus **82.62%** hits, n=1,082. For 6+, candidate mean p was **24.04%** versus **26.27%** hits; its 70–90% band averaged **75.95%** versus **77.57%** hits, n=321. These are descriptive, dependent observations and not additional significance tests.

## Custody and validation

Two synthetic tests passed, exercising earlier-only history, recency weighting, probabilities and Holm adjustment. The first execution exposed a missing-value bug in the rolling recency calculation and stopped before reporting scores; it was corrected before the successful scored execution. [study.py](study.py) verifies committed preregistration and planned registration, checks the original cohort's input hashes and counts, and refuses a repeat score. Full counts, hashes, calibration and adjusted results are in [results.json](results.json).

The as-of coefficient preregistration remains unfit and unscored under its 30-slate and coverage requirements. No fwd_dec3 gate check, sealed outcome, live database, real-bet file, placement code or protected process was accessed. No timestamp-matched ask, market log loss, paper ROI or independently verified priced 750x+ ticket was available. Gross fair break-even at 750x/1000x is 0.1333%/0.1000% before fees; this study does not establish joint EV. No bulky derived artifact was created to compress; disk free was below 25 GB and unrelated files were not deleted or archived.
