# Round 140 — exploratory NBA turnover interactions

## Head-coach review

Round 139 produced small, mixed form and matchup improvements against a weak count baseline, without market prices; that is not a trading edge. This drill asks whether interactions add predictive value beyond main effects. The sample was already exposed, so even a positive result would need independent prospective confirmation.

## NOT_GO — neither interaction improves the nested model

On 2005–06 historical NBA appearances, the monthly walk-forward evaluated 38,980 manufactured 2+ and 4+ turnover events from 1,004 games. The comparison is interaction model minus its main-effects comparator; negative is better. YES and NO are complements, so each event counts once. Confidence intervals resample games; p-values are Holm-adjusted over four prespecified interaction-by-score tests.

| Interaction | Log-loss delta [95% game-clustered CI]; Holm p | Brier delta [95% game-clustered CI]; Holm p |
|---|---:|---:|
| Back-to-back × recent turnover form | +0.00000235 [−0.00000079, +0.00000551]; 0.4178 | +0.00000070 [−0.00000035, +0.00000181]; 0.4178 |
| Opponent turnovers forced × baseline-favorite orientation | +0.00007395 [−0.00001183, +0.00016620]; 0.4178 | +0.00003101 [−0.00000566, +0.00006770]; 0.4178 |

Final-fold interaction coefficients were +0.00312 [−0.01618, +0.01967] and −0.01385 [−0.06449, +0.03466], respectively; intervals are from 200 successful training-game bootstrap refits each. The baseline-favorite orientation separates thresholds according to the original probability; it is not evidence of an actual selected YES/NO side advantage. Neither coefficient establishes a causal effect. The two main-effects comparators had log loss 0.417561 / 0.415734 and Brier 0.133771 / 0.133413, respectively. The first month could not be scored for lack of training data; December through April were scored.

The source contains 24,500 valid player appearances in 1,218 mapped games. The retrospective archive has no authenticated receipt or revision times. Predictions condition on appearance, not DNP or void rules; inferred team games and opponent turnover sums may be incomplete. The weak baseline and adaptive, exposed sample limit interpretation. Game-clustered intervals condition on fitted predictions and do not capture all training uncertainty or repeated-player, team and date dependence; Holm does not correct prior adaptive research.

No contemporaneous authenticated Kalshi asks, fills, compatible settlement terms or joint ticket prices are available. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV cannot be calculated. No paper ticket was built, and no model or coefficient was promoted or wired. The next useful drill is an eligible, independently priced prospective sample with a stronger baseline, subject to all seals and family/sample caps.

## Custody and verification

[Preregistration](PREREG.md) was committed as `73f96f562`; the planned exploratory look was registered before scoring. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `c3c19686a` before the run. Four tests passed, including feature no-lookahead, fold chronology, complements and ledger checks. [Results](results.json) and [look records](LOOK_RECORDS.jsonl) preserve source and result hashes, folds and registration. This is the second identified look on this sample and the first for each interaction family; no season or window resets any family cap. Unindexed overlap cannot be ruled out.
