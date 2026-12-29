# Head coach: stop polishing a tiny clock sample; test a real rotation mechanism

Round 134's rank correction failed on nine previously exposed validation games and proved no NBA forecasting or market edge. This round tested a larger, strictly lagged proxy for teammate shot opportunities disappearing. It did not improve log loss in the historical replay, and the season effects flipped. The next drill is to replace the proxy with timestamped pregame availability and independently complete rosters, then run a separately frozen, exact-contract forward market test.

**Verdict: NOT_GO for this historical feature; NEEDS_FORWARD_DATA for market economics.** Confidence is high in the verified score arithmetic, moderate that this fixed feature failed the specified replay, and unknown for an actual betting edge. No change was promoted. The [preregistration](PREREG.md) was committed as `8d94b6c9b` before the test.

## What was tested

For each team-game, select the most-used player in its preceding five recorded team games. The fixed feature sums the earlier four-game average field-goal attempts of other teammates who appeared in at least two of those four boxes and disappeared from the immediately preceding box. A fit on 2022–24 compared two logistic models: the baseline uses the focal player's previous-five minutes, points and appearance count; the challenger adds this feature. Separate appearance and conditional-scoring models give synthetic unconditional 20+ probabilities. Validation uses 2024–26: **4,606 team-player observations, 2,310 games, 308 dates**. Fit uses 4,620 observations; the feature was nonzero in 4,127 validation observations. All predictor games preceded the outcome date.

A missing box is not an authenticated absence: it could reflect rest, transaction, recording gaps or another cause, and the player could return before tip. A missing focal row is coded as zero in these synthetic outcomes, not as a verified injury, void or market settlement. Box integrity filters use completed games and can select the sample. The minute encodings are floored for 2022–24 and interpreted as minute.second for 2024–26, based on the prior round's limited source audit. This study does not establish independently complete rosters, the actual reason for a missing player, or an injury-driven usage effect. The historical periods have been inspected repeatedly; this is chronological development, not independent out-of-sample proof. The sealed 2026–27 season and named holdouts were not accessed.

| Synthetic outcome | Observed / baseline / challenger | Baseline → challenger log loss | Log-loss gain [95% game CI] | Baseline → challenger Brier | Brier gain [95% game CI] | Two-sided p / BH q / BY q |
|---|---:|---:|---:|---:|---:|---:|
| Box appearance | 92.66% / 93.81% / 93.73% | .260295 → .260325 | −.000029 [−.001537, +.001565] | .067689 → .067568 | +.000120 [−.000125, +.000387] | .9713 / .9713 / 1.0000 |
| 20+ points | 44.70% / 46.83% / 46.69% | .597652 → .597691 | −.000039 [−.001174, +.001104] | .205587 → .205542 | +.000044 [−.000447, +.000539] | .9461 / .9713 / 1.0000 |

Gain means baseline loss minus challenger loss. Appearance log-loss gains were +.000467 and −.000523 in 2024–25 and 2025–26, respectively; scoring gains were −.000307 and +.000227. Both failed the prespecified positive-both-seasons, log-loss, Brier and BY gate. Date-cluster log-loss intervals were [−.001451, +.001439] and [−.001201, +.001085]. The two-sided correction covers **two tests in this round**, not the wider history of adaptive research. Game and date intervals condition on fitted coefficients and omit repeated-player/team, source and selection uncertainty; sign-flip tests assume cluster sign symmetry. There is no evidence of a reliable feature benefit, but these intervals do not prove that no genuine teammate-out effect exists.

[Study code](study.py), [saved forecasts](predictions.csv.gz) and [results](results.json) contain per-decile calibration and source checksums. [Independent verification](verification.json) re-scores saved predictions and independently approximates sign-flip p-values; it does not rebuild the source, refit the models, recompute bootstrap intervals or authenticate prices. No Monte Carlo minutes/usage simulator, lineup verification, full-rung market evaluation or parlay joint simulation was completed; this is a focused historical feature test.

## Scoreboard and paper-ticket readiness

| Sport / market | New independent priced legs | Model versus native mid/ask log loss, Brier, calibration and blend | Fee-adjusted paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA player props | 0 | Unknown | Unknown / unknown |
| NBA game lines | 0 | Unknown | Unknown / unknown |
| Other sports / markets | Not assessed | Unknown | Unknown / unknown |

New independent graded legs in the 75–<85% / 85–<95% model buckets: **0 / 0**. Round-built ≥750x paper constructions / authenticated maker-priced / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, actual fill haircut, model joint probability and maker payout-implied probability remain unknown. Gross break-even requires **0.133333% at 750x and 0.100000% at 1000x**, before fees. For a future authenticated ask `q`, the preregistered fee proxy is `.07*q*(1-q)` and must be recomputed at `q+.01`. No 99%-versus-50% executable opportunity was verified.

Next round: acquire independently verifiable complete historic second-level boxes plus timestamped inactive and return designations, then construct actual teammate-out usage features with strict pregame timing. Reserve a new prospective cohort before games, match exact-side sized native asks, mids and settlement, and test calibrated model performance and joint outcomes against the market. Do not treat this null proxy as a null test of all lineup effects. Original unverified claim: **a prior-box disappearance proxy can dilute a true teammate-absence signal because returning players and recording gaps contaminate opposite sides of the same feature.** Falsify in either direction with dated official status and roster reconciliation, game-clustered comparisons, costs and a preregistered correction.

A mechanical inventory read 679 available main-loop reports; that is not a claim of substantive individual review. Paper only; no bets, orders, RFQs, venue tickets or pushes.
