# Round 135 — NBA made-threes interactions

## Head-coach review

Round 134's three small associations beat a simple baseline but provided no price comparison or evidence that combining features helped. This round tested the combinations against models already containing their main effects. The one marginal score improvement is too small and too exposed to justify a model change.

## NEEDS_FORWARD_DATA — one tiny exploratory score gain, no market evidence

An **exposed, unpriced, retrospective** 2018–19 NBA walk-forward tested manufactured 1+ and 3+ made-threes events. Monthly fits use earlier games only; YES and NO are complements and count as one event. The sample conditions on players appearing, and the normal-tail base is not the production model. Both interactions were compared against their own two-main-effect models. Negative differences favor adding the interaction; 95% intervals resample whole games, and p-values use Holm across the four planned interaction-by-score comparisons.

| Interaction | Events / games | Log-loss difference [95% CI]; Holm p | Brier difference [95% CI]; Holm p |
|---|---:|---:|---:|
| Back-to-back × recent form | 36,782 / 903 | −0.00000176 [−0.00000570, +0.00000212]; 0.7416 | −0.00000115 [−0.00000278, +0.00000045]; 0.4648 |
| Opponent threes allowed × baseline-favorite orientation | 36,690 / 901 | −0.00000386 [−0.00003422, +0.00002514]; 0.7946 | −0.00001498 [−0.00002671, −0.00000269]; 0.0480 |

For fatigue × form, the main-effects model had log loss 0.45882767 and Brier 0.14895267; the interaction model had 0.45882591 and 0.14895152. Its final-fold interaction coefficient was +0.01295 on the log-odds scale, with conditional training-game bootstrap interval [−0.00203, +0.02873]. Neither improvement survived the preregistered test.

For matchup × orientation, the main-effects model had log loss 0.45840009 and Brier 0.14872863; the interaction model had 0.45839624 and 0.14871366. Its final-fold interaction coefficient was +0.02017, interval [−0.02786, +0.06590]. The Brier gain narrowly meets the prespecified Holm criterion; log loss does not. Orientation indicates whether the **baseline** favors YES or NO. It is not a comparison of independently selected YES and NO contracts and does not establish a side-specific trading effect.

The coefficient intervals use 200 successful training-game refits each; the score intervals condition on fitted predictions and do not capture all training, repeated-player/team/date, source-revision or prior adaptive-search uncertainty. The 2018–19 data and sample have been examined before, the baseline is simple, and opponent totals can reflect pace and incomplete box scores. Previous archive receipt times and corrections are unauthenticated. These estimates are predictive associations, not causal fatigue or defensive effects.

No actual contract, contemporaneous ask, fill or settlement rule was available. Market log loss, selected-leg calibration, fees, one-cent price stress, paper ROI and 750x+ joint ticket EV cannot be computed. No priced ticket was built or graded, and nothing was promoted or wired.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `5d2824b14` and its exploratory look registered before results. The [scorer](study.py) and four synthetic tests in [test_study.py](test_study.py) were committed as `22e6a61b3` before the one scoring run; all tests passed. The [results](results.json) and [look records](LOOK_RECORDS.jsonl) retain the source hash, folds and ledger details. The shared ledger contains other agents' changes; this round appended its own records without committing theirs. This is the second scored look on the overlapping sample; it is not independent confirmation.

Next, investigate the matchup signal only in a genuinely prospective, timestamped and price-matched sample, against a stronger count model, after checking family and sample caps. Do not treat the Brier result as evidence of positive expected value.
