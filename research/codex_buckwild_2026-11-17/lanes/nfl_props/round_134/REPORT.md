# Head coach: stop training on knowing who showed up

Round 133's dispersion drill failed, but its bigger flaw was selecting the evaluation and training data using current-game player appearances. That can exclude the very outcomes a pregame forecast needs to cover. Round 134 compares training with and without that filter on the same preselected historical team-games. The full-sample model improved the replay, but missed the preregistered BY threshold; do not dress it up as a market edge. Next drill: independently timestamp active/inactive rosters and venue DNP/void rules, then preregister a genuinely future matched native-ask test. Do not re-tune this exposed sample.

**Verdict: NOT_GO** under the fixed developmental gate; **NEEDS_FORWARD_DATA** for any market or promotion claim. No model change. [Preregistration](PREREG.md), [coaching](COACH_PROMPTS.md) and [blind spots](FEATURE_UNIVERSE.md) were committed before scoring as `51bca6958`.

## Fixed historical test

Select the previous three games' passing-attempt-leading QB and target-leading WR/TE, using the same predictors as round 133. Both models make the same synthetic forecast that this receiver records at least 40 yards; the filtered model's training requires current QB and receiver rows, while the full model trains on every eligible preselected team-game. Both score all eligible preselected games. When the receiver has no current row, the statistical target is set to zero; an absent QB does not erase observed receiver yards. This is not evidence that an NFL player was inactive, that a listed Kalshi contract existed, or how a contract would settle.

| Period | Team-games / physical games | Filtered / full log loss | Gain, filtered minus full, 95% game-cluster CI |
|---|---:|---:|---:|
| 2023 discovery | 348 / 211 | .655931 / .642510 | +.013421 [+.001030, +.026218] |
| 2024 validation | 350 / 214 | .659042 / .650288 | +.008754 [−.001689, +.019499] |
| 2025 validation | 345 / 212 | .674602 / .665896 | +.008707 [−.002996, +.020784] |
| 2024–25 pooled validation | 695 / 426 | .666766 / .658036 | +.008731 [+.000971, +.016680] |

The full model improved each point estimate and pooled Brier (.232075 versus .235495). In pooled validation the hit rate was 60.43%, while filtered/full mean forecasts were 66.77%/62.81%. The pooled centered game-bootstrap two-sided p=.029797; BH q=.089391 and BY q=.163884 for three preregistered slots (one predictive test actually run, two unavailable price endpoints set to p=1). BY exceeds the .10 gate. These are heavily exposed seasons, so even a passing developmental gate would not constitute independent proof. The local multiplicity correction does not include prior adaptive research.

Of 695 pooled validation team-games, both players had current rows in 596; 63 lacked the selected QB row and 49 lacked the receiver row, with overlap. The full/filtered training sample sizes were 677/575 for 2023, 1,025/879 for 2024, and 1,375/1,178 for 2025. Across 2021–25, 1,720 of 2,238 scheduled team-games after warmup entered: 223 were excluded for invalid prior identity or volume and 295 for no eligible historical QB or receiver. Prior data revisions and true as-of availability are unverified. Missing current receiver rows may mean inactivity, a zero-target appearance, feed omission or other causes; mapping them to zero is a synthetic label and may be inappropriate for real settlement. The model lacks contemporaneous roster availability, and missing whole team frames remain excluded. Bootstrap CIs condition on these fitted forecasts and do not cover model fitting, repeated teams or players, or label uncertainty.

[Study](study.py), [scores](scored.csv.gz) and [results](results.json) provide the calculation. A separate [arithmetic and overlap audit](verification.json) reproduced pooled log-loss gain, matched all 900 round-133 present-player evaluation rows, and matched their historical features, targets and filtered forecasts exactly. It did not independently rebuild the cohort, refit models, verify source vintage or establish settlement.

## Forward coverage and market readiness

A new [metadata-only audit](COVERAGE_WARNING.md) found pregame-named files in both P4/P5 streams for the 13 archived November 26/29 games, but 4/6/7 Thanksgiving and 3–4 Sunday half-hour bins were empty. Polling phase, incomplete schedule and unverifiable quote validity or size limit the finding. No protected selections or outcomes were read; the original full-window/finality conditions and earliest December 22, 08:00 PT gate remain in force.

| Sport / market | Independent paired, priced, graded legs | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NFL receiver props | 0 | Unknown | Unknown / unknown |
| Other sports and markets | Not newly assessed | Unknown | Unknown |

New independent 75–<85% / 85–<95% legs: 0 / 0. Round-built >=750x paper tickets / authenticated maker prices / positive-EV tickets / settled tickets / hits: 0 / 0 / 0 / 0 / 0. Day-wide counts, calibrated joint chance, actual payout-implied chance and fill haircut are unknown. Gross 750x / 1000x payout-implied chances are .133333% / .100000% before fees. Earlier selected Nov 13–15 mixed-sport reference: n=473; model / ask log loss .375 / .313; hit / model / ask 89.6% / 79.8% / 90.6%; it is not evidence for this NFL feature. No bets, orders, RFQs or venue tickets were placed.

**[OURS, OPEN; novelty unverified]** Conditioning receiver-floor training on subsequent appearance can hide enough missing-participant risk to overstate pregame confidence. Falsifier: a prospectively frozen, availability-aware model fails to improve both log loss and Brier on independently settled new games and fails a separately registered, fee- and +1¢-stressed matched native-ask economic test. The zero-row proxy here is insufficient to establish this claim for real contracts.
