# Round 117 — college alt-spread fatigue × form interaction

## Head-coach review

Round 116's fatigue × form interaction failed on college team totals. Its unpriced retrospective data and simple baseline could not establish a market edge. This round tested a distinct spread interaction against a comparator that already contains both main effects.

## Verdict: NOT_GO for this fixed historical interaction

The interaction did **not improve** either proper score. The exposed 2022–23 sample provided **6,598 manufactured spread-threshold events from 3,299 games**, evaluated in three chronological monthly folds (January–March). November and December did not meet the minimum training size. Candidate minus main-effects comparator is shown below; negative favors the interaction.

| Score | Main effects | Plus interaction | Difference [95% game-cluster CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.476240755 | 0.476240760 | +0.00000000471 [+0.00000000046, +0.00000000912] | 0.0700 |
| Brier | 0.152769599 | 0.152769600 | +0.00000000191 [+0.00000000010, +0.00000000367] | 0.0700 |

Intervals are unadjusted percentile intervals, while p-values are Holm-adjusted across both comparisons; thus a nominal interval excluding zero is compatible with an adjusted p-value above 0.05. The last fold's interaction coefficient was **+0.0000794**, with a conditional training-game bootstrap 95% interval **[−0.002326, +0.002517]**, based on 463 successful refits out of 500. The small magnitude reflects the fixed ridge specification and feature scale; it does not rule out every possible interaction or imply a causal effect.

The interaction is the difference between the two teams' products of previous-day-game status and relative EWM3 scoring form. This signed construction reverses when teams swap. The baseline used prior scoring margins and manufactured −10.5/+10.5 thresholds; complementary NO forecasts are counted once per event. Each evaluation fold was trained only on earlier months with a two-day boundary. Game-cluster intervals keep thresholds from the same game together but condition on fitted predictions and omit training, repeated-team/date, and broader adaptive-search uncertainty.

## Limits and next drill

The source is exposed historical box-score data, not a blind or prospectively timestamped cohort. A prior-day game is a schedule proxy, not measured fatigue, and the data do not authenticate lineups, travel, venue, corrections, or market contract availability. The baseline lacks home and opponent-strength adjustment. No executable asks or fills were available, so market log loss, fees, one-cent stress, paper ROI and 750x+ ticket EV cannot be calculated. No ticket was built or graded, and no model was promoted. Further work needs an eligible independent, timestamped, priced cohort and a stronger baseline; do not rerun this scored look.

## Custody and verification

The [preregistration](PREREG.md) was committed as `b39bf3c9d`, and the exploratory look was registered before historical outcomes were read. The [scorer](study.py), [synthetic tests](test_study.py) and planned look record were committed as `fd0f31666` before the single score. Six synthetic tests passed, covering team reversal, target and previous-day score isolation, reciprocal games, complementary probabilities and Holm, training-month isolation, and degenerate fitting. [Results](results.json) contain fold coefficients, selected-column source hash, and exclusions; [look records](LOOK_RECORDS.jsonl) preserve planned and scored entries. Three conflicting team-games were excluded. This is the second conservative look on the overlapping round-116 game sample and the first recorded look for the spread interaction family. The shared ledger has other lanes' uncommitted entries, so the append is preserved locally and in the shared working ledger without committing other lanes' changes. The closed forward fit and gate, sealed cohorts, live databases, real-bet data, placement code and protected processes were not accessed. No new market scoreboard value exists.
