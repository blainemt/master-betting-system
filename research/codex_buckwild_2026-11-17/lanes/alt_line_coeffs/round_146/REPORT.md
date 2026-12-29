# Round 146 — exploratory NBA player-block interactions

## Head-coach review

Round 145's PRA fatigue interaction barely moved historical forecast scores and did not establish a priced edge. This round tested a distinct player-block interaction family on the same already-exposed 2003–04 games; it cannot turn that earlier finding into independent confirmation.

## NOT_GO — neither interaction survived

The unpriced, retrospective monthly walk-forward scored **37,136** manufactured 1+ and 2+ block events across **955 games**. Each binary event is counted once because YES and NO are exact complements. Differences are interaction model minus the corresponding main-effects model; negative is better. The paired intervals resample whole games; p-values are Holm-adjusted across all four planned comparisons. Intervals are pointwise, not multiplicity-adjusted.

| Interaction | Log-loss difference [95% game-clustered CI]; Holm p | Brier difference [95% game-clustered CI]; Holm p |
|---|---:|---:|
| Back-to-back × recent blocks form | −0.000000005 [−0.000001355, +0.000001352]; 1.000 | +0.000000026 [−0.000000495, +0.000000588]; 1.000 |
| Opponent blocks allowed × baseline-favored orientation | +0.000004673 [−0.000075961, +0.000084132]; 1.000 | +0.000004196 [−0.000027930, +0.000038222]; 1.000 |

The final-fold fatigue interaction coefficient was +0.0110 with a conditional training-game bootstrap 95% CI [−0.0103, +0.0327]; matchup orientation was −0.0294 [−0.0747, +0.0149]. Both used 200 successful refits. Coefficients are log-odds associations, not causal effects. Neither passes the preregistered score criterion. Baseline-favored orientation is a function of the baseline probability; it is not an observed selected YES/NO trade.

The source had 23,894 valid recorded appearances in 1,189 mapped games before history and held-month eligibility. December–April folds used only earlier training dates and a two-day lag on historical feature inputs. The prior-appearance Poisson baseline is simple, not a production forecast. Opponent blocks allowed can reflect pace, shot selection, player availability and incomplete boxes. The schedule proxy can miss games, and archive receipt and revision times are unauthenticated. Predictions condition on an appearance and do not model DNPs, actual offered lines, or settlement. Score intervals condition on fitted predictions and omit retraining, repeated-player, team and date dependence, and the wider adaptive search. Historical data are exposed, not a blind prospective validation.

No authenticated contemporaneous Kalshi asks, fills, or compatible contract terms were available. Market log loss, fee-adjusted ROI, one-cent stress, and 750x+ ticket EV cannot be estimated. No model was promoted or connected to live systems.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `0c2fd9ce1` and the planned exploratory look was registered before outcome access. The [scorer](study.py), [synthetic tests](test_study.py), and local registration record were committed as `8bf8ef904` before the one scoring run; all three synthetic tests passed. The [results](results.json), selected historical slice and [look records](LOOK_RECORDS.jsonl) preserve folds and hashes. The shared ledger already had unrelated working-tree edits; this round appended its two records without committing other lanes' changes. This was the second conservative look on the overlapping 2003–04 game sample; these interaction families each have one identified scored look. Next, seek independently timestamped, price-matched prospective evidence and a stronger baseline; do not interpret these results as proof of a trading edge.
