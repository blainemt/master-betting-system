# Round 27818 — batter strikeout form equation

## Head-coach review

R27817's relief-strikeout calibration improved a weak raw baseline on exposed history, but had no executable prices or pregame appearance selection. Earlier rounds too often mistook repetitive status reports, recycled samples and historical score gains for progress toward a betting edge. This round tests a different player event and closes the test it opens. Individual substantive critiques of every prior report remain unfinished. The [preregistration](PREREG.md) lists six candidate ideas and selects backlog B-FORM-01's half-life-four equation.

## Result

In 84,844 recorded starts across 4,850 games and 744 batters, the recent-weighted history performed worse than the equal-weight ten-start history for both 1+ and 2+ strikeouts on both proper scores. The fixed negative-binomial distribution and its dispersion were assumed, not fitted; actual starting status was known retrospectively. The 2024 and 2025 seasons were held out from fitting the fixed equation but have been previously exposed. Earlier seasons and earlier evaluation-season starts initialize and update each player's prior history. Same-date observations never enter the features.

| Event | Metric | Equal-weight baseline | Recent-weighted | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ strikeouts | Brier | 0.240971 | 0.243985 | +0.003014 | [+0.002693, +0.003342] | 0.000800 |
| 1+ strikeouts | Log loss | 0.678262 | 0.685627 | +0.007365 | [+0.006627, +0.008119] | 0.000800 |
| 2+ strikeouts | Brier | 0.173232 | 0.174968 | +0.001736 | [+0.001491, +0.001975] | 0.000800 |
| 2+ strikeouts | Log loss | 0.533602 | 0.540246 | +0.006644 | [+0.005821, +0.007467] | 0.000800 |

Lower is better. All four Holm-adjusted comparisons favor the baseline; **the candidate fails its prespecified improvement criterion**. Intervals use 5,000 whole-game bootstrap draws and are not adjusted for the four comparisons; the p-values are Holm-adjusted. Game clustering does not account separately for repeated batters or shared dates, adaptive research selection, or model uncertainty. Finite bootstrap resolution limits p-value precision. The fixed distribution ignores the finite number of plate appearances.

For 1+, recent-weighted mean probability was 54.08% versus a 62.01% hit rate; among the 11,204 observations in its 70–90% band, mean probability was 74.53% versus 71.54% hits. For 2+, mean prediction was 22.70% versus 22.30% hits; only two observations were in the 70–90% band. Calibration is descriptive, not a separate significance test. The sample excludes 3,698 duplicate batter-date rows; see [results](results.json) for full counts, season breakdown and input hashes.

There are no authenticated pregame lineups, point-in-time stat revisions, matched Kalshi asks, fees, depth, settlement or fills. Market log loss, paper ROI and executable edge are unavailable. The test does not establish that any of the five other ideas failed, and does not justify a model change or live wiring.

## Custody and scoreboard

The [planned look](../../codex_manager/look_ledger/MLB_R27818_BATTER_K_RECENCY_LOOK.jsonl) and protocol were committed as `10d1a8430` before this score; the [scored record](../../codex_manager/look_ledger/MLB_R27818_BATTER_K_RECENCY_SCORED.jsonl) records the first identified look in this family and sample. Searches did not find a matching registered family, but cannot exclude older unindexed research. [Code](study.py) verifies registration and refuses a repeat, and checks input hashes before and after scoring. Three synthetic tests passed, covering prior-only feature construction, duplicate-date exclusion, Holm adjustment and zero means.

The previously opened A1/A3/A4 as-of preregistration remains formally unfit and unscored under its original gates. This round did not check fwd_dec3, access sealed outcomes, live databases or real-bet data, alter placement code or protected processes, or place orders. No priced 750x+ paper ticket or paper hit was produced; joint probability and fill-adjusted EV are unknown. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. Regrading all settled legs remains unfinished. Disk was approximately 21 GiB free, below the 25 GiB trigger; this round produced no bulky derived artifact to compress and deleted nothing.
