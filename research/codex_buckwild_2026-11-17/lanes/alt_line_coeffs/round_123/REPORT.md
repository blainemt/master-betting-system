# Round 123 — college spread matchup and baseline-favored side

## Head-coach review

Round 122's matchup proxy beat a weak team-total baseline, but that is no proof of a market edge. This round tested a different question: whether matchup magnitude changes the probability assigned to the baseline-favored side **after** accounting for the matchup differential and favored-side orientation. The prior findings and this test are exposed, unpriced historical work.

## NOT_GO — no improvement in this exploratory interaction

On **6,740 manufactured alternate-spread events in 3,370 games**, the interaction did not improve either score. Negative differences favor the interaction; intervals resample whole games and p-values use Holm adjustment across the two metrics.

| Score | Comparator | With interaction | Difference [95% game-clustered CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.455431 | 0.455493 | +0.000062 [−0.000112, +0.000240] | 1.000 |
| Brier | 0.145751 | 0.145757 | +0.000006 [−0.000069, +0.000084] | 1.000 |

The final monthly interaction logit coefficient was **+0.0570**, with conditional training-game bootstrap 95% interval **[−0.0157, +0.1386]** (200 successful refits). Fold coefficients and all counts are in [results.json](results.json). The coefficient is an association for this specific ridge model, not a causal or probability-point effect.

The exposed 2021–22 archive provided January–March 2022 out-of-fold evaluations, with prior months used for fitting and a two-calendar-day training boundary. November and December had too few eligible training games and were not scored. The comparison includes an opponent scoring-allowed differential and baseline-favored-side indicator; the candidate adds their coherent magnitude interaction. Both sides of a binary event are complementary and count once. Team reversal and spread reversal preserve complementary forecasts. This is a proxy based on which side the model favors, not a test of independently selected YES and NO contracts.

## Limits and next drill

The historical data have no authenticated contemporaneous timestamp, lineup, market contract or execution price. Opponent scoring allowed mixes pace, defense and schedule. The normal spread baseline is simple, and the event thresholds are manufactured. The 2021–22 schedule also included pandemic disruptions. Intervals condition on fitted forecasts and do not account for all repeated-team/date dependence, fitting uncertainty or the adaptive search. The score is the second conservative look on the overlapping 2021–22 game sample; the broader NCAAB spread matchup-by-side/orientation family has one identified scored look. Do not treat a new season as resetting either cap.

Market log loss, fees, one-cent price stress, paper ROI and 750x+ ticket EV are unavailable. No ticket was built or graded, and no model was promoted or wired. A meaningful subsequent step requires a separately eligible timestamped, priced cohort and a stronger baseline, subject to the ledger and embargoes.

The [preregistration](PREREG.md) was committed as `f8d97f2ef` and the planned look was appended to the shared ledger before scoring. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `8ebe8c57c` before the single run; three tests passed for timing isolation, complementary reversal, fit, date cutoff and Holm arithmetic. Both [local look records](LOOK_RECORDS.jsonl) preserve the registration, while unrelated shared-ledger work remains uncommitted and intact. No sealed cohort, forward gate, as-of fit, live database, real-bet file, placement code or protected process was accessed.
