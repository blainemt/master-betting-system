# Round 124 — college player points matchup by favored-side orientation

## Head-coach review

Round 123's spread interaction did not improve either score. Its exposed, unpriced findings do not prove a betting edge. Round 114 left the analogous college player-point matchup question unfinished; this round tested a coherent baseline-favored-side proxy on the remaining eligible overlapping 2021–22 sample look.

## NOT_GO — no predictive improvement

The interaction did not improve either score after Holm correction. The exploratory test scored **151,152 manufactured player-threshold events in 4,255 games**, on four monthly evaluation folds from December 2021 through March 2022. Each fit used earlier games with a two-calendar-day boundary. YES and NO are exact complements, counted once per event. Lower loss is better; differences are interaction minus comparator, with whole-game bootstrap 95% confidence intervals.

| Score | Comparator | Interaction | Difference [95% CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.32799618 | 0.32800951 | +0.00001334 [−0.00002834, +0.00005653] | 0.5332 |
| Brier | 0.10315686 | 0.10317342 | +0.00001657 [−0.00000043, +0.00003365] | 0.1169 |

The last fold's interaction coefficient was **−0.04847** on the logit scale, with conditional training-game bootstrap 95% CI **[−0.07653, −0.02075]** from 200 successful refits. That coefficient interval is conditional on the specified model and training fold; it does not establish an improvement in out-of-sample score. The comparator already included matchup and favored-side orientation. Fold counts and coefficients, source hashes and metrics are in [results.json](results.json).

## Limits and next drill

This is a baseline-favored-side proxy, not a direct estimate for independently market-selected YES and NO contracts. Opponent points allowed mixes defense, pace and schedule. Thresholds were manufactured; source receipt times, corrections, lineups and pregame player availability were not authenticated, and the study conditions on historical appearances. The normal baseline is simple, and score intervals condition on fitted predictions rather than covering all training uncertainty, date/team/player dependence or the larger adaptive search. The data were exposed, not a blind holdout.

No authenticated asks were available, so market log loss, fees, one-cent price stress, paper ROI, selected-leg calibration and 750x+ ticket EV could not be measured. No ticket was built or graded; no model was promoted or wired. The next useful drill requires an eligible, timestamped, priced cohort and a stronger baseline, subject to the look caps and embargoes.

The [preregistration](PREREG.md) was committed as `f793a9a18` and the planned look appended to the shared ledger before source outcomes were loaded. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `ab7f29d7d` before the single scoring run; all four tests passed. The look is recorded in [LOOK_RECORDS.jsonl](LOOK_RECORDS.jsonl) and the shared ledger. This third conservative overlapping game-sample look **closes the 2021–22 sample**; this is the first identified look for the player-points matchup-by-orientation family, counted across all windows. The shared ledger contained unrelated uncommitted changes, so its appended records remain in the working tree without including anyone else's work in a commit. No sealed cohort, forward gate, as-of fit, live database, real-bet file, placement code or protected process was accessed.
