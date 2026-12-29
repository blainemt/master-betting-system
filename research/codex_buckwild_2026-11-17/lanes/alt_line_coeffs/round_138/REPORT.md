# Round 138 — exploratory NBA steals interactions

## Head-coach review

Round 137 found no first-order steals term that improved both scores after Holm adjustment; back-to-back worsened Brier. It had no executable prices. This round tested two distinct interactions on the already exposed games, not independent confirmation or a market edge.

## NEEDS_FORWARD_DATA — neither interaction survived

The retrospective, unpriced 2006–07 NBA monthly walk-forward compared each interaction against its own nested main-effects model for manufactured 1+ and 2+ steal events. YES and NO are exact complements and each binary event counts once, not as selected trades. Delta means interaction minus main-effects score; negative favors the interaction. Intervals resample games, and Holm adjusts the four planned interaction-by-score comparisons.

| Interaction | Events / games | Log-loss delta [95% game-clustered CI]; Holm p | Brier delta [95% game-clustered CI]; Holm p |
|---|---:|---:|---:|
| Back-to-back × recent form | 39,418 / 1,005 | −0.00000034 [−0.00000160, +0.00000097]; 1.000 | −0.00000012 [−0.00000062, +0.00000038]; 1.000 |
| Opponent steals allowed × baseline-favorite orientation | 39,418 / 1,005 | −0.00001050 [−0.00009646, +0.00007698]; 1.000 | −0.00001765 [−0.00005450, +0.00002128]; 1.000 |

For fatigue × form, nested and interaction log loss were 0.55741178 and 0.55741144; Brier was 0.18528446 and 0.18528434. The final-fold interaction coefficient was +0.00898, with conditional training-game bootstrap 95% CI [−0.01640, +0.03574] (199 successful refits). For matchup × orientation, nested and interaction log loss were 0.55313154 and 0.55312105; Brier was 0.18481843 and 0.18480077. The final-fold interaction coefficient was +0.01419 [−0.02696, +0.05088] (200 successful refits). These coefficients describe associations in the fitted model, not causation. Baseline-favorite orientation is a probability-region indicator, not an observed trading side.

The source has 24,851 valid appearances across 1,228 mapped games before historical eligibility. The simple prior-appearance Poisson baseline is not the production model. Opponent totals can reflect pace or incomplete boxes; forecasts condition on appearance and do not handle DNP/void rules. Archive receipt and correction times are unauthenticated. Game-clustered score intervals do not capture all retraining uncertainty or repeated-player, team and date dependence, and Holm does not correct for prior adaptive research.

No authenticated contemporaneous Kalshi asks, fills or compatible settlement terms are available. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV cannot be estimated. No ticket was built, model promoted or live system changed.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `f1c78f5c2`, and the exploratory look was registered before scoring. The [scorer](study.py) and [synthetic checks](test_study.py) were committed as `2f8b4b2fe`; all four checks passed. [Results](results.json) and [look records](LOOK_RECORDS.jsonl) preserve source hashes, folds and custody. The overlapping 2006–07 game sample is now conservatively closed at three looks, including the earlier game-winner study and R137; do not reuse it. Next test a genuinely fresh eligible family with timestamped, price-matched prospective observations after checking all family and sample caps.
