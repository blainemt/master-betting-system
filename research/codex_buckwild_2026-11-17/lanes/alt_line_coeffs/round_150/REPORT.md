# Round 150 — exploratory free-throw-attempt coefficients

## Head-coach review

Round 149 fixed a real as-of coaching versioning bug but delivered no empirical coefficient. Prior historical improvements used manufactured lines and weak baselines without asks, so they did not establish a tradable edge. This round scored a distinct target while keeping those limitations explicit.

## NOT_GO — no term met the improvement criterion

The **exposed, unpriced exploratory** monthly walk-forward scored 37,244 manufactured 2+ and 5+ free-throw-attempt events in 952 NBA games during December 2002–April 2003. Each YES/NO pair is one event because the forecasts and results are complements. Negative candidate-minus-baseline deltas favor the feature. Intervals are pointwise 95% paired game-cluster bootstrap intervals; the p-values use Holm correction across eight planned feature-by-score tests, including unavailable coaching.

| Term | Log-loss change [95% CI]; Holm p | Brier change [95% CI]; Holm p |
|---|---:|---:|
| Back-to-back | +0.000109 [−0.000021, +0.000242]; 0.5047 | +0.000043 [+0.000003, +0.000083]; 0.1919 |
| Recent form | −0.000019 [−0.000077, +0.000039]; 1.0000 | −0.000013 [−0.000033, +0.000007]; 0.7356 |
| Opponent attempts allowed | −0.000440 [−0.000787, −0.000098]; 0.1049 | −0.000151 [−0.000261, −0.000040]; 0.0560 |
| Coaching | Unavailable: authenticated dated assignments absent | Unavailable |

No term improved both scores at Holm-adjusted p < 0.05. The opponent-proxy intervals exclude zero before multiplicity adjustment, but the preregistered corrected criterion is not met. Baseline log loss was 0.530785 and Brier 0.165686. Final-fold coefficients on the log-odds scale, with conditional 95% training-game bootstrap intervals, were +0.0255 [−0.0462, +0.0892] for fatigue, +0.0599 [+0.0150, +0.1109] for form, and +0.1594 [+0.0910, +0.2222] per ten opponent attempts allowed (before clipping). Each used 200 successful refits. Coefficients are fitted associations, not causal effects or percentage-point changes; a training coefficient interval does not replace the held-month performance test.

The selected archive contained 23,939 valid recorded appearances across 1,189 mapped games before historical eligibility and held-month scoring. Earlier-month fits use a two-calendar-day outcome boundary. The simple Poisson baseline is neither the production model nor the market. The opponent term mixes foul tendency with pace, personnel and incomplete boxes. Schedule completeness, historical receipt times and revisions are not authenticated; the lag does not prove historical availability. Forecasts condition on player appearance and do not account for DNPs, actual listings or settlement rules. The game-cluster intervals condition on fitted forecasts and omit retraining uncertainty, repeated players/teams/dates, and the broader adaptive search. This older, exposed season is not independent prospective validation.

No authenticated Kalshi asks, fills or applicable contract terms were available, so market log loss, fee-adjusted paper ROI, one-cent stress, and 750x+ ticket economics are **unknown**. No paper ticket was built or graded and no coefficient was promoted or connected to live systems. The next meaningful test needs independently timestamped, price-matched prospective observations and a stronger frozen baseline, within the existing family and sample caps.

## Custody and verification

The [preregistration](PREREG.md) was committed as `056da7148` and the planned exploratory look was appended to the shared ledger before outcome access. The [scorer](study.py), [synthetic checks](test_study.py) and planned record were committed as `d797e69b0` before the single scoring run; all five tests passed. [Results](results.json), the selected archive and [look records](LOOK_RECORDS.jsonl) retain hashes and custody. The shared ledger contained unrelated working-tree changes; this round appended its own planned and scored entries without committing other lanes' changes. This is the first identified look for these three scored families and this sample; unindexed overlaps cannot be excluded. Coaching was planned but not scored. No forward gate, sealed cohort, live database, real-bet data, protected process or placement code was accessed.
