# Head coach: persistence did not repair an unauthenticated absence proxy

Round 135's single missing-box feature failed to improve either synthetic forecast, and it could not distinguish a real absence from a returning player, trade or missing data. This round drilled whether a disappearance persisting across two previous boxes added information. It made both scores slightly worse in both validation seasons. Stop treating another proxy refinement as an injury model; the next drill is authenticated timestamped pregame status and independent roster coverage.

**Verdict: NOT_GO for this development feature; NEEDS_FORWARD_DATA for a market edge.** Confidence is high in the arithmetic, moderate in this fixed comparison on this selected repeatedly exposed dataset, and unknown for actual market performance. Nothing is promoted. The [preregistration](PREREG.md) was committed as `b79000740` before testing.

## Test and results

For each eligible team-game, select the prior-five most-used player. The baseline uses that player's previous-five minutes, points, box appearance count and round 135's prior-box vacated-shot proxy. The challenger adds prior-three average field-goal attempts from other players who appeared in at least two of those three boxes and disappeared from both of the last two boxes. Fit appearance and conditional 20+ point logistic models on 2022–24; test their forecasts on 2024–26. A missing target box is synthetically coded as no appearance and zero points. The selected validation set contains **4,606 player-team observations, 2,310 games and 308 dates**; the new feature is nonzero on 2,696 observations. Fit has 4,620 observations. All predictors precede the outcome date, but these seasons were repeatedly examined before this round and are not independent prospective evidence.

| Synthetic endpoint | Observed / baseline / challenger | Baseline → challenger log loss | LL gain [95% game CI] | Baseline → challenger Brier | Brier gain [95% game CI] | Two-sided p / BH q / BY q |
|---|---:|---:|---:|---:|---:|---:|
| Box appearance | 92.66% / 93.73% / 93.74% | .260325 → .260588 | −.000263 [−.000683, +.000138] | .067568 → .067599 | −.000031 [−.000104, +.000039] | .2108 / .3664 / .5496 |
| 20+ points | 44.70% / 46.69% / 46.70% | .597691 → .597785 | −.000094 [−.000304, +.000105] | .205542 → .205575 | −.000032 [−.000120, +.000052] | .3664 / .3664 / .5496 |

Gain is baseline loss minus challenger loss; positive favors the new feature. Appearance log-loss gains were −.000347 and −.000179 for 2024–25 and 2025–26; scoring gains were −.000170 and −.000018. Date-cluster LL gain intervals were [−.000668, +.000158] and [−.000295, +.000108]. Both fail the preregistered gain, seasonal consistency and BY criteria. The correction covers **two tests in this round**, not the broader adaptive research history. These intervals condition on fitted models and do not account for recurrent players and teams, source error or selection; sign-flip testing assumes game-cluster sign symmetry. They do not rule out a true teammate-availability effect.

The missing-box proxy cannot establish who was injured, inactive, traded, rested, absent from the feed or back at tip. Completed-game integrity filters select the sample, and the historical minute encoding is not independently authenticated; 55 and 77 raw 2024–25 and 2025–26 records respectively have fractional components inconsistent with a literal `minute.second` interpretation. Whole minutes in 2022–24 are treated as floors. These source limitations can affect the focal-player choice and inputs. Synthetic no-appearance is not a verified contract loss or void.

[Study code](study.py), [forecasts](predictions.csv.gz) and [results](results.json) provide checksums and calibration deciles. An [independent rescore](verification.json) reproduces the scores and independently approximates sign-flip p-values; it does not rebuild features, refit, verify bootstrap intervals, authenticate clocks, or inspect real prices. The requested correlated minutes/usage Monte Carlo simulator, full-rung and game-line coverage, genuine sized-ask comparison and joint paper-ticket backtest were **not completed** by this focused historical test.

## Scoreboard and parlay readiness

| Sport / market | New independent priced legs | Model versus native mid / ask log loss, Brier, calibration and blend | Fee-adjusted paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA player props | 0 | Unknown | Unknown / unknown |
| NBA game lines | 0 | Unknown | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown / unknown |

New independent graded legs in the 75–<85% / 85–<95% model buckets: **0 / 0**. Round-built ≥750x paper constructions / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, actual fill haircut, model joint and payout-implied chance are unknown. Gross break-even is **0.133333% at 750x and 0.100000% at 1000x**, before fees. Future price checks must recompute the proxy fee `.07*q*(1-q)` at both actual ask and ask + 1¢. No executable 99%-versus-50% opportunity was verified.

Next round: locate independently timestamped pregame status and roster records with enough historical coverage; audit player/team mapping and status availability as of tip before constructing actual teammate-out exposure. If those records are missing, move to a different identified historical feature family rather than call another box omission an injury. Freeze future forecasts before games and evaluate exact-side sized native asks and authentic settlement. Original OPEN claim: **requiring a prior-box disappearance to persist may reduce return contamination yet still fail to help forecasts when the same criterion also selects trades and feed gaps.** Falsify either direction using dated statuses and complete independent rosters, predeclared exposure rules and clustered tests.

Paper only; no bets, orders, RFQs, venue tickets or pushes.
