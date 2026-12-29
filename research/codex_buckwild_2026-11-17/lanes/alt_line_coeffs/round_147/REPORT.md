# Round 147 — exploratory points-plus-rebounds coefficients

## Head-coach review

Round 146 found no useful blocks interaction and provided no evidence against market prices. This round tested a distinct composite outcome, but reused an exposed set of historical games. Better scores against a simple baseline are a research lead, not a priced betting edge.

## NEEDS_FORWARD_DATA — form and matchup improve a weak baseline

The retrospective monthly walk-forward scored **37,136** manufactured 15+ and 25+ player points-plus-rebounds events from **955 games**. YES and NO are complements, so each binary event is counted once. The comparison is candidate minus baseline: negative means better. The 95% intervals resample entire games and are pointwise; Holm-adjusted p-values cover eight planned feature-by-score comparisons, including unavailable coaching tests.

| Term | Log-loss change [95% CI]; Holm p | Brier change [95% CI]; Holm p |
|---|---:|---:|
| Back-to-back | −0.000051 [−0.000126, +0.000025]; 0.5472 | −0.000054 [−0.000081, −0.000027]; 0.0040 |
| Recent form | −0.000344 [−0.000410, −0.000274]; 0.0040 | −0.000112 [−0.000135, −0.000088]; 0.0040 |
| Opponent environment | −0.001101 [−0.001501, −0.000701]; 0.0040 | −0.000560 [−0.000699, −0.000422]; 0.0040 |
| Coaching | Unavailable | Unavailable |

Recent form and opponent environment meet the preregistered criterion for both scores; fatigue meets it for Brier alone. Baseline log loss was **0.383669** and Brier **0.120296**. The last-fold coefficients, on the log-odds scale, were fatigue **−0.0494** [−0.0935, +0.0017], form **+0.1847** [+0.1526, +0.2177], and matchup **+0.2179** [+0.1612, +0.2668]. Intervals use 200 successful training-game bootstrap refits each. These are conditional associations, not causal effects.

The source contained 23,894 valid appearances in 1,189 mapped games. Five held-month folds from December through April used earlier training dates and a two-day historical-input lag; November lacked enough training data. The opponent proxy can reflect pace, shot selection, rebounds, roster composition and incomplete boxes. The schedule proxy may miss games, and archive receipt and revision times are unauthenticated. The baseline conditions on an appearance and does not handle DNPs, actual listed rungs or settlement. Score intervals condition on fitted predictions and omit retraining uncertainty, repeated-player, team and date dependence, and the broader adaptive search. These results are exposed and do not independently confirm earlier work.

No authenticated contemporaneous Kalshi asks, fills or contract terms were available. Market log loss, calibration against actual prices, fee-adjusted ROI, one-cent stress, and 750x+ ticket EV are **unknown**. No paper tickets were constructed or graded this round. Nothing is promoted or wired into a live system.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `5f6162182`; the exploratory look was registered before scoring. The [scorer](study.py), [synthetic tests](test_study.py), and planned registration were committed as `12021166b` before the single scoring run. All five synthetic tests passed. [Results](results.json) retain fold estimates and the source hash. [Look records](LOOK_RECORDS.jsonl) include the score and closure: this was the third conservative look on the overlapping 2003–04 game sample, which is now **closed**. The shared ledger contains the same records alongside unrelated working-tree entries.

Next, seek independently timestamped, price-matched prospective evidence with an availability-aware, stronger baseline. Do not reuse this closed sample or treat the proxy as proven defense.
