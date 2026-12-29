# Round 111 — exploratory college team-total coefficients

## Head-coach review

Round 110 scored two NBA terms and found no adjusted improvement; its coaching and matchup terms were unavailable. Training coefficient significance alone was not proof of predictive benefit. This round tested one distinct college team-total study and kept the market conclusion separate.

## Result: opponent-defense proxy and recent form survive against a simple baseline

On the exposed November 1–24, 2026 college sample, **opponents' prior points allowed improved both scores**, and recent scoring form produced a much smaller improvement. Back-to-back did not improve either score after adjustment. Coaching could not be tested: no dated historical coaching source was established. This is one out-of-fit season fold, not a blind or multi-season validation, and these are manufactured team-total thresholds without recorded market prices.

The table reports candidate minus the unchanged normal baseline; negative means better. Intervals are unadjusted 95% whole-game bootstrap intervals; p-values are Holm-adjusted across all eight prespecified family-by-metric comparisons, including unavailable coaching as p=1.

| Term | Metric | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|
| Back-to-back | Log loss | +0.000158 | [−0.000479, +0.000834] | 1.0000 |
| Back-to-back | Brier | +0.000127 | [−0.000129, +0.000381] | 1.0000 |
| Recent form | Log loss | −0.0000202 | [−0.0000305, −0.0000104] | 0.0020 |
| Recent form | Brier | −0.00000881 | [−0.00001287, −0.00000469] | 0.0016 |
| Opponent points allowed | Log loss | −0.015905 | [−0.021925, −0.010337] | 0.0016 |
| Opponent points allowed | Brier | −0.006228 | [−0.008481, −0.004095] | 0.0016 |

Fatigue and form used **4,882 threshold events in 1,350 games**, with base log loss 0.609955 and Brier 0.206640. The matchup comparison had sufficient opponent history for **4,364 events in 1,091 games**, with base log loss 0.582873 and Brier 0.196623. Each event is one team and one 65+ or 80+ scoring threshold; complementary NO probabilities have identical proper scores and are not counted as independent evidence. The training set contained 43,082 events from 11,199 games; the matchup feature had 41,368 training events in 10,342 games.

The fitted logit-scale coefficients and training-game-bootstrap 95% intervals were: back-to-back **−0.1967 [−0.2573, −0.1403]**; relative EWM form **+0.0205 [+0.0065, +0.0341]**; opponent points-allowed proxy **+1.0299 [+0.9772, +1.0822]**. The matchup covariate is prior opponent average points allowed, centered at 70 and divided by 20; these are conditional associations, not causal effects or direct probability-point changes. All coefficient intervals met the 450-success gate (500, 500 and 498 of 500 fits). Score intervals condition on the fitted coefficients.

## Limits that matter

The baseline knows the team's recent scores but not its opponent's historical scoring defense, so the matchup result shows value against a deliberately simple comparator, not against a model that already accounts for opposing defense. Prior allowed points also mix opponent quality and pace. Recent form's numerical improvement is very small. The 2023–24 training data and the 2026 evaluation data have a two-season gap: for early 2026 games, the predeclared rolling history can include scores from 2024. That stale history and a 10-point standard-deviation floor make the baseline unrealistic for current use and may amplify the matchup improvement. The evaluation season was previously exposed, and these results do not correct for the broader adaptive research program.

The retrospective boxes do not authenticate original knowledge times, corrections, lineups, actual sportsbook or exchange thresholds, or settlement. The two-calendar-day score lag prevents direct target or previous-day outcome use, but the previous-day game used as a fatigue flag is only a retrospective schedule proxy. Whole-game resampling does not separately account for shared dates, recurring teams, training uncertainty or source revisions. No matched Kalshi asks, fees, fills, calibration bucket, paper ROI, or 750x+ ticket economics were measured. No model is promoted or wired live.

## Custody and next drill

The [preregistration](PREREG.md) and coaching drill were committed as `9db58f449`, and the exploratory look was registered before opening selected outcome columns. The [scorer](study.py) and four passing [synthetic tests](test_study.py) were committed as `c6d027172` before the single scoring run. Tests cover target/previous-day outcome isolation, complementary scoring, Holm arithmetic, fit and game resampling, and malformed reciprocal game records. [Results](results.json) include selected-row hashes and counts. The selected input hash is for the selected columns and rows, not a full-file snapshot; source revisions can prevent reproduction.

Count this as the **third and final conservative overlapping look on the early-November 2026 games**, after the college live-clock and live-total studies; do not score another variant or shifted window on that sample. The previously closed 2025–26 college team-score and player-appearance evaluations were not rescored. The shared ledger had pre-existing edits, so the planned and scored records were appended without committing unrelated work. No fwd_dec3 gate, as-of forward fit, sealed cohort outcome, live database, real-bet file, placement code, or protected process was accessed. No paper ticket was built or graded.

The next meaningful test needs a separately eligible forward sample, authentic prior-season and schedule coverage, dated coaching history, a stronger opponent-aware baseline, and timed asks. Respect all family and sample caps; do not recycle this exposed window to improve the score.
