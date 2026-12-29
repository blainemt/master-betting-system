# Round 27785 — reception isotonic calibration

## Head coach

R27784 improved minutes forecasting on exposed appearances but had no authenticated prices or DNP modeling; a better score is not a betting edge. Earlier rounds too often recycled data or reported status instead of progress. This round tests one fixed calibration equation and closes its historical family. An individual critique of every earlier report remains unfinished. The preregistration lists six hypotheses and selects the idea bank's isotonic layer.

## Result

The [preregistration](PREREG.md) and planned look were committed as `a10e3d765` before reading the historical outcomes. The candidate fits an increasing isotonic map to the existing negative-binomial reception forecast; the comparator is the earlier regularized Platt map. Each is fit separately per threshold on strictly earlier season-weeks, with the current week held out. The eligible 2024–25 evaluation includes **9,634 player-games in 544 games**, 4,749 in 2024 and 4,885 in 2025. Each fit used 16,511–25,858 prior rows. No weeks were omitted. Historical receipt times and corrections are not independently verified.

| Receptions | Metric | Platt | Isotonic | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | .141547 | .140168 | −.001379 | [−.001934, −.000855] | .00120 |
| 1+ | Log loss | .442292 | .431088 | −.011204 | [−.015095, −.007412] | .00120 |
| 3+ | Brier | .158702 | .158094 | −.000607 | [−.001082, −.000109] | .04139 |
| 3+ | Log loss | .484320 | .481009 | −.003311 | [−.005813, −.000788] | .03679 |
| 5+ | Brier | .098513 | .098234 | −.000279 | [−.000689, +.000136] | .35953 |
| 5+ | Log loss | .315836 | .315362 | −.000473 | [−.001889, +.000943] | .50470 |

Differences are candidate minus comparator; lower is better. The first four survive Holm adjustment across the six fixed comparisons; the 5+ comparisons do not. Intervals are unadjusted percentiles from 5,000 whole-game bootstrap draws; they do not separately account for players repeated across games or shared weekly shocks, and adjusted p-values do not account for the broader research search. At 1+, 3+, and 5+, isotonic predictions in the inclusive 70–90% band averaged **82.36%, 79.85%, and 72.47%**, versus **82.95%, 80.08%, and 72.49%** hits, on **3,008, 1,220, and 189** selected rows respectively. These dependent, model-selected rows are descriptive, not an independent reliability test.

The weeks are held out from their own fits but the seasons and sample were already exposed in R27762 and R27782; this is not a blind replication. Weekly records condition on appearance and do not establish pregame availability, inactives, settlement and void rules, or contemporaneous data receipt. No matching Kalshi ask, fill, fees, or ticket joint was available. No promotion or live wiring. This is the **third and final** registered look for the shared reception family and sample; do not run variants, calibrations or new windows on that closed family.

## Custody and scoreboard

The exact code, source hashes, counts and full metrics are in [study.py](study.py) and [results.json](results.json); the result JSON calls the comparator `platt` and the candidate `isotonic`. The output labels were clarified after scoring without changing any computed values. The runner checks the committed preregistration and exact prior look count before it opens input data; after the scored ledger entry is recorded, it intentionally refuses to rescore. Two synthetic tests passed for same-week outcome isolation, earlier-only rolling inputs and Holm adjustment. A post-registration guard check refused to open inputs for a repeat score.

NFL player receptions: model and comparator losses, 70–90% calibration and unavailable market/ROI are recorded in [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md) and appended to the shared scoreboard. No priced 750x+ ticket or hit was built; joint probability and fill-adjusted EV are unknown. Gross fair break-even is 0.1333% at 750x or 0.1000% at 1000x before fees.

The already-open as-of coaching/form/matchup preregistration remains unfit and unscored: its original requirement of 30 distinct captured slates and adequate coverage is unchanged. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed. Available disk fell from about 20 GiB to 3.8 GiB during the round, below the 25 GB threshold; this round made no bulky derived files to compress and deleted nothing.
