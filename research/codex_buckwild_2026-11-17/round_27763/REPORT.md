# Round 27763 — NFL rushing-yard gamma tails

## Coach review

R27762's reception dispersion result improved on a weak Poisson comparator, but its archive was exposed and had no market prices or DNP accounting. Earlier rounds recycled data or reported waiting as progress. This round tests a different target and fixed equation, not a bet: a score improvement must still survive an independent priced forward test.

Five alternative ideas considered were possession-by-clock, goalie workload-by-time-zone, position-defense-by-form, fatigue-by-rotation, and same-player rushing/receiving dependence. The chosen idea was the idea bank's role-scaled gamma distribution for rushing yards (CV 0.56); it has enough local data to test. The as-of coefficient protocol requires 30 captured slates before fitting. R27760 and R27761 already tested NHL v3 and college clock, while the existing player-line study reports reliability and a proposed forward protocol. No as-of forward outcomes or gates were opened.

## Fixed distribution test

The preregistration and planned look were committed as `b3bddf905` before scoring. For RBs with a prior-only eight-recorded-game mean >=5 yards, both distributions have that mean and standard deviation 0.56 times the mean. Gamma is compared with normal at thresholds 20, 40 and 60 yards; both use P(Y >= threshold) from their continuous distributions. The candidate is the gamma distribution component of the idea-bank proposal; no calibration layer was fit. We retained negative actual yards when scoring the threshold outcomes.

The 2024–25 chronological test consists of **2,435 player-games from 544 games** (1,239 and 1,196 in the two seasons). The six earlier-to-current season files supply history; duplicate player/game and player/week rows removed: zero. The same player-games are evaluated at all three thresholds; they are not independent samples. These historical seasons are exposed to prior research, not a globally blind holdout.

| Rushing yards | Metric | Normal | Gamma | Gamma − normal | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 20+ | Brier | 0.177695 | 0.175037 | −0.002658 | [−0.004088, −0.001188] | 0.002400 |
| 20+ | Log loss | 0.571763 | 0.550360 | −0.021403 | [−0.029660, −0.013234] | 0.002400 |
| 40+ | Brier | 0.178155 | 0.175800 | −0.002355 | [−0.003668, −0.000963] | 0.002400 |
| 40+ | Log loss | 0.621706 | 0.585435 | −0.036271 | [−0.045921, −0.027011] | 0.002400 |
| 60+ | Brier | 0.149938 | 0.148805 | −0.001133 | [−0.002631, +0.000328] | 0.122376 |
| 60+ | Log loss | 0.540579 | 0.511988 | −0.028591 | [−0.038046, −0.020288] | 0.002400 |

Lower is better. Five of six comparisons survive Holm across the preregistered six; the 60+ Brier result does not. The 5,000-resample bootstrap resamples whole games; percentile intervals are unadjusted and do not capture repeated players across games or week-level dependence. P-value resolution is limited by the number of resamples.

Calibration is a clear warning: among candidate forecasts in [70%,90%), 20+ had **541 rows, mean 80.82%, hit 68.95%**; 40+ had 540, 78.73% vs 77.41%; 60+ had 97, 76.58% vs 69.07%. These are descriptive, threshold-specific groups with shared players and games, not a priced forward test or a proposed haircut. They show that improvement against this comparator does not establish calibration.

Weekly files condition on players with a recorded row; they do not establish inactives, injuries, void rules, actual player eligibility, pregame source availability, or the validity of a live contract. Gamma cannot represent negative rushing yards, although those outcomes were correctly below each tested threshold. There are no timestamped Kalshi asks, fees, or execution data. No model is promoted or wired live.

## Scoreboard and parlay readiness

NFL RB rushing-yard threshold 20+/40+/60+: gamma log loss **0.550360 / 0.585435 / 0.511988**; market log loss and ROI unavailable. The 70–90% calibration statistics are above. No priced 750x+ paper tickets or paper hits were created; model joint, fill, and paper ROI are unavailable. Gross payout break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x, before fees. This study does not establish either EV. Other sports and markets retain their prior scope. The shared scoreboard has unrelated working-tree edits; this round's entry is appended there and also saved separately for a clean commit.

## Reproduction and custody

Run `OPENBLAS_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27763/study.py`; source hashes and exact scores are in `results.json`. Two synthetic tests pass for prior-only history, duplicate exclusion, distribution parameters and Holm adjustment. The first test run exposed a synthetic fixture whose mean was below the preregistered eligibility threshold; the fixture was corrected, with no study change. No sealed outcomes, live databases, protected processes, placement code or real-bet files were accessed or changed. Disk has about 4.4 GB free, below 25 GB; this round made no bulky derived files to compress, and no files were deleted or another process's files archived.
