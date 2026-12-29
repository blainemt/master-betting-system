# Round 141 — exploratory NBA made-free-throw coefficients

## Head-coach review

Round 140 found neither turnover interaction improved either score after Holm correction. A weak historical baseline and absent executable prices still left no evidence of an edge. This round scored a different prop target with the final permitted conservative look on the same exposed game sample. It does not independently validate the earlier turnover work.

## NEEDS_FORWARD_DATA — matchup proxy improves both scores; fatigue worsens Brier

The unpriced, exposed 2005–06 monthly walk-forward evaluated 38,980 manufactured 2+ and 4+ made-free-throw events from 1,004 games. YES and NO probabilities are complements, so each event counts once; this is not a test of selected trades. Deltas are candidate minus the prior-appearance Poisson baseline, so negative favors the candidate. Confidence intervals resample whole games; Holm p-values adjust eight prespecified term-by-score comparisons, including unavailable coaching.

| Term | Log-loss delta [95% game-clustered CI]; Holm p | Brier delta [95% game-clustered CI]; Holm p |
|---|---:|---:|
| Back-to-back | +0.0000830 [−0.0001208, +0.0002923]; 1.0000 | +0.0001327 [+0.0000622, +0.0002014]; 0.0040 |
| Recent made-free-throw form | −0.0000359 [−0.0000734, +0.0000028]; 0.2559 | −0.0000146 [−0.0000269, −0.0000029]; 0.0750 |
| Opponent free throws allowed | −0.0006344 [−0.0010616, −0.0002201]; 0.0150 | −0.0002454 [−0.0003766, −0.0001123]; 0.0070 |
| Coaching identity | Unavailable: no dated coaching assignments | Unavailable |

The opponent proxy meets the preregistered per-score improvement criterion for both metrics; fatigue significantly worsens Brier, while neither form comparison survives Holm. Unadjusted 95% intervals and Holm decisions differ because they answer different multiplicity questions. Baseline log loss and Brier were 0.546610 and 0.169185; the opponent candidate scored 0.545975 and 0.168940. Final-fold log-odds coefficients and conditional training-game bootstrap 95% intervals were +0.0411 [−0.0239, +0.1129] for back-to-back, +0.0931 [+0.0240, +0.1648] for form, and +0.1527 [+0.0847, +0.2075] for matchup, with 200 successful refits per coefficient. The feature scales are fixed in the [preregistration](PREREG.md); coefficients are associations, not causal effects.

The source contains 24,500 valid player appearances in 1,218 mapped games before history and evaluation eligibility. December through April were evaluated; the opening month lacked sufficient training. The baseline is deliberately simple, and the opponent proxy can reflect pace, opponent selection and incomplete player boxes. Predictions condition on appearance and do not model DNPs or actual market settlement. Archive receipt and revision times are unauthenticated. Game-clustered score intervals condition on fitted forecasts and omit retraining uncertainty and repeated-player, team and date dependence. Holm does not correct for earlier adaptive research; unindexed overlap cannot be excluded.

There are no authenticated contemporaneous Kalshi asks, fills or compatible settlement terms. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV cannot be calculated. No paper ticket was built, and no model or coefficient was promoted or wired. An independent timestamped, priced prospective comparison against a stronger baseline is needed before assessing practical value.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `2873d4336`, and the planned look was appended to the shared look ledger before accessing the source outcome column. The [scorer](study.py), [synthetic tests](test_study.py), and planned-record copy were committed as `3696b3dee` before scoring; five tests passed. [Results](results.json), the selected source archive and [look records](LOOK_RECORDS.jsonl) preserve hashes, folds and custody. This is the third conservative look across the overlapping 2005–06 games (rounds 139–141); that sample is now closed. The shared ledger already contained unrelated uncommitted records, so this round appended its records without committing anyone else's ledger changes; the round-local record copy is committed with this report. Future work should use an eligible, independent, prospective price-matched sample and obey family caps and all seals.
