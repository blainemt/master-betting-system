# Preregistration — quarterback passing-yard distribution shape

## Hypothesis and look

The external-models scan in IDEAS_BANK.md proposes heteroscedastic gamma player-prop distributions; its QB example covers attempts, not passing yards. This candidate tests the distinct passing-yards target. A gamma shape might improve or worsen tails versus a normal distribution with the same prior-only mean and variance. It is a historical paper study; no trading, promotion, protected processes, live databases, real-bet data, sealed cohorts or fwd_dec3 gate checks.

The prior QB attempts R27764 and QB sack study in lane round 75 used apparently identical 2024–25 QB appearance samples. Conservatively this is the third and final look on that overlapping sample, regardless of its different target. Family is `nfl|qb_passing_yards|gamma_vs_normal_fixed_cv`. Before any outcome data are read or scored, register this sample and family through the documented shared look-ledger path. A round-local copy alone does not update the shared ledger. If registration is not possible within the authorized write scope, do not score.

## Data, forecast and evaluation

Read local `data/raw/nfl_week_2020.csv` through `nfl_week_2025.csv` only. Regular-season quarterback rows need valid player and game IDs, numeric season/week, finite passing yards, and nonnegative integer passing attempts. Retain negative yards. Drop all members of duplicate player/game and player/season/week groups. For each quarterback, use the last eight strictly earlier recorded player-weeks, at least five, with prior mean attempts at least 15 and prior mean passing yards at least 50. Within a week, never use another current-week row. Test seasons 2024 and 2025; earlier seasons supply history only. Archives have been exposed in earlier research, and their source receipt times are not independently certified. A recorded appearance is not a verified pregame starter or listed contract.

For prior mean passing yards `mu`, use fixed `sigma=0.35*mu`, chosen as a prior hypothesis rather than estimated from test outcomes. The normal survival probability at 149.5 and 249.5 yards is compared with Gamma(shape=1/0.35², scale=mu*0.35²) survival at the same thresholds, for 150+ and 250+ yards. The distributions have the same mean and variance. No refitting, subgroup hypothesis tests, parameter tuning or sensitivity analysis. Clip probabilities to [0.001, 0.999] only for log loss.

Candidate minus baseline Brier and log loss, four comparisons, with two-sided centered bootstrap p-values, plus-one correction, Holm across all four and 5,000 whole-game bootstrap draws, seed 76076. Report unadjusted 95% percentile intervals, sample and game counts, year counts, source hashes, calibration for candidate probabilities in [0.70,0.90], and exclusion counts. Game clustering does not additionally address players or week-wide dependence. A separate sized, timestamped native-price forward sample is needed to assess fee-adjusted paper ROI and 1-cent stress; do not invent asks, fills or fees.

The as-of capture's A1/A3/A4 preregistration requires 30 distinct captured slates before fitting. That open prereg is formally reported as not fit or scored here, and remains subject to its frozen gates. This note does not alter it.
