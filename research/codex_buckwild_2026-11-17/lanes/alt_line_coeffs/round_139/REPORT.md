# Round 139 — exploratory NBA player turnovers

## Head-coach review

Round 138 found neither steals interaction improved the scores after adjustment, and its overlapping sample is closed. The weak count baseline and missing prices left no evidence of a tradable edge. This round tested a different turnover target on an earlier, separately identified historical sample; it remains exploratory and cannot establish an edge against the market.

## NEEDS_FORWARD_DATA — small, mixed score improvements

The exposed, unpriced 2005–06 NBA monthly walk-forward evaluated separate coefficients against prior-appearance Poisson predictions for manufactured 2+ and 4+ turnover events. YES and NO are exact complements, so each event is counted once. Delta is candidate minus baseline; negative favors the candidate. Intervals resample whole games. Holm p-values cover all eight planned term-by-score comparisons, including unavailable coaching.

| Term | Events / games | Log-loss delta [95% game-clustered CI]; Holm p | Brier delta [95% game-clustered CI]; Holm p |
|---|---:|---:|---:|
| Back-to-back | 38,980 / 1,004 | −0.00002194 [−0.00006325, +0.00001977]; 0.9055 | +0.00000896 [−0.00000628, +0.00002348]; 0.9055 |
| Recent turnover form | 38,980 / 1,004 | −0.00004103 [−0.00006796, −0.00001258]; 0.0245 | −0.00001338 [−0.00002357, −0.00000345]; 0.0540 |
| Opponent turnovers forced | 38,980 / 1,004 | −0.00050377 [−0.00092532, −0.00007283]; 0.1124 | −0.00023097 [−0.00037354, −0.00008760]; 0.0160 |
| Coaching identity | unavailable | Dated coaching assignments unavailable | Unavailable |

The recent-form log-loss improvement and matchup Brier improvement meet the prespecified per-metric criterion; the other score for each does not. The unadjusted 95% intervals and Holm-adjusted decisions answer different multiplicity questions. Baseline log loss and Brier were 0.41762357 and 0.13377485; form produced 0.41758254 / 0.13376147, and matchup 0.41711980 / 0.13354388.

Final-fold log-odds coefficients and conditional training-game bootstrap 95% intervals were +0.0269 [−0.0262, +0.0781] for back-to-back, +0.0644 [+0.0226, +0.0969] for form, and +0.1594 [+0.0917, +0.2180] for matchup, with 200 successful refits each. These describe fitted associations, not causal effects. Each feature has its own scale defined in the preregistration.

The archive contains 24,500 valid player appearances in 1,218 mapped games before history and evaluation eligibility. The baseline is a simple Poisson model, and opponent totals may reflect pace or incomplete boxes. Forecasts condition on appearance; DNP and void settlement rules are not modeled. Archive receipt and correction times are unauthenticated. The game-clustered score intervals condition on fitted predictions and omit all training uncertainty and repeated-player, team and date dependence. Holm does not account for earlier adaptive research, and unindexed sample overlap cannot be ruled out.

There are no authenticated contemporaneous Kalshi asks, fills or compatible settlement terms. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV cannot be estimated. No paper ticket was built, and no model or coefficient was promoted or wired. A future priced, timestamped prospective study with a stronger baseline is needed to assess whether the small associations matter.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `8d3c7ff0a`, and the exploratory look was registered before reading the archive. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `93276d0dd`; all four checks passed. [Results](results.json), the archived selected columns and [look records](LOOK_RECORDS.jsonl) preserve source hashes, folds and custody. This is the first identified scored look for this sample and the three available families; a different season does not reset their family caps. The next drill should seek a genuinely prospective price-matched sample or a distinct eligible hypothesis after checking both ledgers and all sample closures.
