# Round 131 — exploratory college team-total coefficients

## Head-coach review

Round 130's rebound interaction did not improve either score and closed that sample. Its lack of prices also meant it could not establish a betting edge. This round used the third and final identified look for each available college team-total coefficient family; its positive historical matchup result still needs an independently timed, priced forward test against a stronger comparator.

## NEEDS_FORWARD_DATA — matchup improves a weak historical baseline

For 2020–21 regular-season college games, three separately fitted offset-logit coefficients were refit on earlier months and evaluated in January–March 2021. The manufactured 65+ and 80+ team-total events count each YES/NO complement once. Negative differences favor the coefficient; intervals are unadjusted paired 95% whole-game bootstrap intervals, and p-values are Holm-adjusted across eight prespecified feature-by-score comparisons, including unavailable coaching as p=1.

| Feature | Events / games | Log-loss difference [95% CI]; Holm p | Brier difference [95% CI]; Holm p |
|---|---:|---|---|
| Back-to-back proxy | 10,932 / 2,801 | +0.000874 [−0.000084, +0.001820]; 0.444 | +0.000299 [−0.000059, +0.000650]; 0.472 |
| EWM3 recent form | 10,932 / 2,801 | −0.0000046 [−0.0000151, +0.0000054]; 1.000 | −0.0000015 [−0.0000058, +0.0000028]; 1.000 |
| Opponent points-allowed proxy | 10,660 / 2,665 | −0.019564 [−0.022985, −0.016190]; 0.0040 | −0.007358 [−0.008637, −0.006113]; 0.0040 |
| Coaching | unavailable | Dated coaching assignments unavailable | unavailable |

For matchup, baseline versus candidate log loss was 0.56534 versus 0.54578, and Brier was 0.18956 versus 0.18220. Its final-fold coefficient was +1.0318 on the log-odds scale per 20 points of the clipped opponent-allowed feature, with a training-game bootstrap 95% interval [0.9006, 1.1327]. The corresponding final-fold coefficients and training intervals were −0.1095 [−0.2241, −0.0051] for back-to-back, and +0.0313 [+0.0023, +0.0621] for form. These intervals concern training fits and do not override the held-month loss comparisons.

This source contains 8,566 raw team records, 8,384 valid team-game records and 12,616 assembled events; two conflicting games were removed. Selected-source SHA-256 is recorded in [results.json](results.json). The result is retrospective and exposed, not a blind forward validation: the archive does not authenticate receipt timing, corrections or contract availability. The comparator omits opponent and pace adjustments, and the whole-game score intervals condition on fitted predictions; repeated teams, shared dates, fit uncertainty and the larger adaptive search are not covered. There were no matched Kalshi asks, fees, fills or verified contracts, so market log loss, price stress, paper ROI and 750x+ ticket economics remain unknown. No model change was promoted or wired.

## Custody and next drill

The [protocol](PREREG.md) was committed as `4a276fe05` and registered before obtaining outcomes. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `b12d4d925` before scoring; three tests passed. [Look records](LOOK_RECORDS.jsonl) preserve the planned and scored registrations. This was the third scored family look for back-to-back, EWM3 form and opponent scoring allowed: **all three families are now closed across sample windows**. Coaching remained unavailable and unscored. Do not reopen those families or change windows to reset the count. Seek independent, timestamp-authenticated and priced prospective evidence under its own applicable gates, without touching sealed cohorts or the existing as-of fit.
