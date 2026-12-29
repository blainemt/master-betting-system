# Round 27814 — quarterback rushing and sacks joint probability

## Head-coach review

R27813's fixed quarterback/receiver dependence adjustment did not improve its independent baseline, and its marginal errors and lack of prices prevent a betting conclusion. Earlier rounds repeatedly used exposed historical replays and status checks where independent evidence was needed. This round tests one fixed joint equation; a substantive individual critique of every prior round remains unfinished. The [preregistration](PREREG.md) considers five ideas and selects the idea-bank quarterback rushing/sacks relationship. The data have no designed-run label, so this is not a test of designed-run propensity or a causal mechanism.

## Registered comparison

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27814_QB_RUSH_SACKS_LOOK.jsonl) were committed as `e954bd9c5` before reading the chosen historical outcomes. For each team-game in 2024–25, select the recorded QB with the highest prior-eight-appearance mean passing attempts, requiring five earlier valid appearances. Predict **20+ rushing yards and 2+ sacks suffered** with two Beta(1,1)-smoothed prior event rates. The baseline multiplies those probabilities; the candidate uses `pq[1+0.5(1−p)(1−q)]`. The +0.5 association is fixed, not estimated.

The sample contains **1,033 team-games in 544 games** and 78 quarterbacks: 519 team-games in 2024 and 514 in 2025. The joint event occurred **248 times (24.01%)**; the independent baseline averaged **22.21%** and the candidate **24.14%**. The rushing marginal averaged 37.99% versus 35.91% observed; the sacks marginal averaged 56.24% versus 59.83% observed. Candidate forecasts in the 70–90% band appeared only three times (mean 72.72%, two hits), too few for a meaningful reliability claim.

| Metric | Independent | Candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.169231 | 0.168855 | −0.000376 | [−0.001584, +0.000756] | 0.5161 |
| Log loss | 0.521040 | 0.516750 | −0.004290 | [−0.008444, −0.000351] | 0.0776 |

Lower is better. **Neither comparison meets the prespecified Holm-adjusted 0.05 improvement criterion.** The log-loss interval is an unadjusted percentile interval, while its p-value accounts for the two comparisons; they should not be read as the same significance threshold. The 5,000-draw bootstrap clusters whole games, including both teams; its intervals do not account for common weeks, repeated quarterbacks, or the adaptive search across the research program. Better aggregate calibration of the candidate does not identify the true dependence: the fixed coefficient and marginals may both be misspecified.

The formula was fixed before this test and predictors use only earlier player-weeks, but these seasons and records were previously exposed to research and are not a globally blind holdout. Selection depends on actual recorded participation, so it is not an authenticated pregame lineup. Source receipt time, corrections, contract settlement and inactive rules were not verified. There are no matched Kalshi asks, fees, depth, or fills; market log loss, paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody and scoreboard

The [study](study.py) checks the committed registration and matching scored records and refuses to rescore; [results](results.json) include counts, exact estimates and source hashes. The [scored ledger entry](../../codex_manager/look_ledger/NFL_R27814_QB_RUSH_SACKS_SCORED.jsonl) records one scored family and sample look. All six source hashes matched after scoring. Three synthetic tests passed, covering prior-only inputs and selection, duplicate exclusion, probability and Holm arithmetic, and game clustering.

The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) records the result; no priced 750x+ paper ticket or paper hit was produced and fill-adjusted joint EV is unknown. Gross fair break-even chance is 0.1333% at 750x and 0.1000% at 1000x, before costs. The shared scoreboard contains unrelated working-tree changes, so those changes were not included in this round's commit. Broad regrading of settled legs remains unfinished.

The as-of A1/A3/A4 coefficient prereg remains unfit and unscored under its existing 30-slate and coverage gates. No fwd_dec3 gate check, sealed outcomes, live database, real-bet files, protected processes or placement code were accessed. Free disk fluctuated between approximately 5 and 22 GiB, below the 25 GB trigger; this round produced no bulky derived file to compress, and deleted nothing.
