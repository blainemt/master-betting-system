# Round 142 — exploratory NBA field-goal-makes coefficients

## Head-coach review

Round 141's opponent free-throw proxy beat a weak historical baseline, but fatigue worsened Brier, prices were missing and the exposed 2005–06 sample is now closed. That result did not show a betting edge. This round tested a distinct player-prop target on a separately registered historical sample; it does not independently validate round 141.

## NEEDS_FORWARD_DATA — recent form improves both scores against the simple baseline

The **exploratory, exposed, unpriced** 2004–05 monthly walk-forward scored 39,870 manufactured 3+ and 7+ field-goal-makes events in 1,018 games. YES and NO are exact complements, counted once per event; this does not test selected contracts. Delta is candidate minus the prior-appearance Poisson baseline; negative favors the candidate. Intervals resample whole games; p-values are Holm-adjusted across eight planned term-by-score comparisons, including unavailable coaching.

| Term | Log-loss delta [95% game-clustered CI]; Holm p | Brier delta [95% game-clustered CI]; Holm p |
|---|---:|---:|
| Back-to-back | −0.000046 [−0.000259, +0.000178]; 1.0000 | +0.000074 [+0.000001, +0.000147]; 0.2879 |
| Recent field-goal form | −0.000327 [−0.000396, −0.000264]; 0.0040 | −0.000099 [−0.000120, −0.000079]; 0.0040 |
| Opponent field goals allowed | +0.000071 [−0.000076, +0.000213]; 1.0000 | +0.000034 [−0.000019, +0.000089]; 1.0000 |
| Coaching identity | Unavailable: no authenticated dated assignments | Unavailable |

Recent form met the preregistered improvement criterion on both scores. Fatigue and matchup did not; an unadjusted interval excluding zero does not override the Holm decision. Baseline log loss and Brier were 0.438970 and 0.138312; the form candidate scored 0.438642 and 0.138213. Final-fold log-odds coefficients and conditional training-game bootstrap 95% intervals were +0.0622 [+0.0167, +0.1213] for back-to-back, +0.1793 [+0.1392, +0.2157] per unit of the defined form feature, and +0.0359 [+0.0066, +0.0672] per five opponent makes allowed, with 200 successful refits each. Coefficients describe fitted associations, not causal effects, and their confidence intervals are distinct from the held-month score comparisons.

The archive contained 24,915 valid player appearances across 1,228 mapped games before history and evaluation eligibility. December–April were evaluated after an initial training month. The baseline is deliberately simple, not the production model or market. The matchup proxy mixes pace, defense and completeness of player boxes. Forecasts condition on appearance and do not model DNPs or actual market settlement. Archive receipt and revision times are unauthenticated; the two-day lag reduces but cannot establish actual historical availability. Game-clustered intervals condition on fitted forecasts and omit retraining uncertainty, repeated-player, team and date dependence, and earlier adaptive research. The sample is exposed, and unindexed overlap cannot be excluded.

No authenticated contemporaneous Kalshi asks, fills or compatible settlement terms were available. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV cannot be calculated. No paper ticket was built and no coefficient was promoted or wired. The useful next step is independent, timestamped, price-matched prospective testing against a stronger baseline, subject to existing gates and family caps.

## Custody

The [preregistration](PREREG.md) was committed as `56f532660`, and the planned exploratory look was appended to the shared ledger before obtaining outcome data. The [scorer](study.py), [synthetic tests](test_study.py), and planned-record copy were committed as `045edddb4` before scoring; all five tests passed. The [results](results.json), selected source archive and [look records](LOOK_RECORDS.jsonl) preserve hashes, folds and custody. The shared ledger already had unrelated uncommitted records, so this round appended its planned and scored records without committing other lanes' changes; the round-local record copy is committed with this report.
