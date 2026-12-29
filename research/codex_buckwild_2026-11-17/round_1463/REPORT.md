# Round 1463 — NBA possession-efficiency extension

## Head-coach review
R1462 finally produced date-isolated game forecasts, but it did not clear the multiple-testing bar against Elo and it could not establish an injury feed or game closing prices. The next drill added information the baseline lacked: trailing offense and defense per possession. The result did not improve the baseline; do not promote it. Prior rounds repeatedly rescored closed prop samples or wrote status-only reports; neither establishes a new edge. This is exposed historical development, not a fresh forward test.

## Result
On 3,186 NBA games from January 4, 2024 through April 12, 2026, with at least 500 strictly earlier warmup games and a separate fit for each date, extended-model / R1462 / Elo log loss was **0.60880 / 0.60819 / 0.61508**; Brier was **0.21056 / 0.21035 / 0.21342**. Lower is better. Differences below are extended minus comparator.

| Comparison | Difference | Game-bootstrap simultaneous 95% interval | Holm-adjusted p |
|---|---:|---:|---:|
| Log loss vs R1462 | +0.00062 | [-0.00168, +0.00290] | 1.000 |
| Brier vs R1462 | +0.00021 | [-0.00076, +0.00116] | 1.000 |
| Log loss vs Elo | -0.00628 | [-0.01549, +0.00268] | 0.356 |
| Brier vs Elo | -0.00286 | [-0.00658, +0.00105] | 0.266 |

R1462's original Elo-comparison p-values become **0.266** (log loss) and **0.246** (Brier) after adjustment over the combined ten-test family, including four unavailable price tests assigned p=1. This supersedes the four-test p-values quoted in that earlier report for interpretation of the combined family. Intervals use conservative 99.5% marginal percentile limits for familywise 95% coverage, rather than Holm inversion; the 10,000 game bootstrap resamples do not account for shared teams, dates, or overlapping model fits. Previous research and model selection overlap this exposed history, so even the ten-test correction is not a comprehensive correction for all research choices.

Both-side descriptive calibration: 70–80% forecasts averaged **74.69%** and hit **520/718 (72.42%)**; 80–90% averaged **84.30%** and hit **405/488 (82.99%)**. Season log loss extended / R1462 / Elo: 2023–24 partial **0.62809 / 0.62803 / 0.62307** (724 games), 2024–25 **0.60667 / 0.60611 / 0.61712** (1,231), 2025–26 **0.59959 / 0.59859 / 0.60834** (1,231). These bins and season values are descriptive, not independent tests.

The new predictors use the preceding 20 team games, with five fixed pseudo-games, and only preceding dates' points and possessions. The rest, back-to-back, travel, Elo and training rules are inherited from R1462. This is possession normalization, **not a fully opponent-adjusted offense/defense model**; Elo supplies an indirect opponent-strength signal. Travel is approximate scheduled-city distance, not observed flights. No verified historical pre-tip injury inputs were established; treating eventual absences as known would leak information. The work therefore does not fulfill the requested injury component.

The read-only `data/odds_hist.db` NBA market inventory contains only player points, rebounds, assists and threes. It has no NBA game-moneyline closing prices. A valid de-vigged closing comparison cannot be computed from it. No authenticated Kalshi game ask, fee, order-book depth or fill was joined, so paper ROI, joint chance at fill and 750x expected value are **unavailable**. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No market-edge or parlay-readiness claim follows.

## Custody and verification
The protocol and second-look ledger registration preceded scoring. The previous and current scored IDs, outcomes, dates and Elo forecasts were validated one-to-one. The date-isolation test passed: changing a game's score and possessions leaves its own features unchanged while altering later features. All fit preprocessing uses training dates only. `score.py` reproduces the results with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`; the local SQLite connection is read-only. NHL v1 includes four Dec 4 games that have not started, NHL v2 cannot be assessed before Dec 6 noon PT, and the CBB cohort has 14-date, 200-game and seal requirements. The Dec 3 forward cohorts remain embargoed until noon PT. No forward cohort was opened in this round.
