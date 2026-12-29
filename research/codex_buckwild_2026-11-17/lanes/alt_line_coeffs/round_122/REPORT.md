# Round 122 — exploratory college alternate team-total coefficients

## Head-coach review

Round 121 found no useful matchup-orientation interaction and exhausted its overlapping NBA sample. It could not establish a market advantage. This round used an earlier, different college season and tested individual coefficients with monthly walk-forward fits. The result still needs a strong baseline and timed prices before it can inform a betting decision.

## NEEDS_FORWARD_DATA — matchup proxy improves a simple baseline

For **2021–22 college team totals**, the opponent's prior points-allowed proxy improved both log loss and Brier after Holm correction. Back-to-back fatigue and EWM3 scoring form did not survive correction. Coaching could not be measured because dated assignments were unavailable. The study uses manufactured 65+ and 80+ thresholds, not actual contracts; NO is the complement of YES and is not counted twice.

Candidate minus base is shown below; negative favors the candidate. Intervals are unadjusted 95% paired game-cluster bootstrap intervals. P-values are Holm-adjusted across all eight family-by-score comparisons, including the two unavailable coaching comparisons as p=1. November 2021 supplied initialization; four monthly evaluation folds ran December through March.

| Term | Events / games | Log-loss difference [95% CI] | Holm p | Brier difference [95% CI] | Holm p |
|---|---:|---:|---:|---:|---:|
| Back-to-back | 17,542 / 4,492 | −0.000067 [−0.000301, +0.000179] | 1.000 | −0.000038 [−0.000124, +0.000052] | 1.000 |
| EWM3 form | 17,542 / 4,492 | −0.00000034 [−0.00000379, +0.00000322] | 1.000 | −0.00000032 [−0.00000170, +0.00000099] | 1.000 |
| Opponent scoring allowed | 17,116 / 4,279 | **−0.025799 [−0.028671, −0.022816]** | **0.0040** | **−0.009566 [−0.010645, −0.008385]** | **0.0040** |
| Coaching | unavailable | — | — | — | — |

For matchup, base log loss was 0.554309 versus 0.528510 for the candidate, and base Brier was 0.184741 versus 0.175175. The last-fold logit coefficient was **+1.1874**, with a training-game-bootstrap interval **[+1.1120, +1.2700]**. The corresponding fatigue coefficient was **−0.0781 [−0.1554, +0.0230]** and form was **+0.0200 [−0.0010, +0.0395]**. The matchup feature is prior opponent scoring allowed, centered at 70 and divided by 20; coefficients are conditional associations, not causal effects or direct probability-point changes. [Results](results.json) contain all fold coefficients and counts.

## Limits and next drill

The baseline uses a team's recent scoring but no opposing defense. The gain therefore shows that adding a broad opponent scoring proxy helps that deliberately simple baseline; it does not show that the proxy adds value to an opponent-aware model. Scoring allowed mixes defense, pace and opponent quality. The feature and outcome archive is retrospective, with no authenticated pregame receipt, correction history or lineup; back-to-back is inferred from recorded appearances. The 2021–22 season had pandemic-related schedule disruptions. Game-cluster intervals condition on fitted forecasts and do not account for all repeated teams, dates, training uncertainty or the broader adaptive search. The season is exposed, not an independently blinded holdout.

No matched timed Kalshi asks, actual contract settlement, fills or fees were available. Market log loss, +1-cent price stress, paper ROI and 750x+ ticket EV are unknown. No ticket was constructed or graded, and no model was promoted or wired. A meaningful next step is a separately eligible, timestamped, priced forward test against an opponent-aware baseline; respect the two identified scored looks per coefficient family and all sample caps.

The [preregistration](PREREG.md) was committed as `daeecd4de`; the planned exploratory look was registered before reading the selected outcomes. The [scorer](study.py), [synthetic tests](test_study.py), source archive and local planned record were committed as `762d77a82` before the single run. Three checks passed for outcome isolation, date boundaries, complementary sides, fitting, game clustering and Holm arithmetic. [Local ledger records](LOOK_RECORDS.jsonl) preserve both entries; unrelated shared-ledger work was left intact. No forward gate, as-of fit, sealed cohort, live database, real-bet file, placement code or protected process was accessed. No new market scoreboard result was available.
