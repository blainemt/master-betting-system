# Round 121 — NBA matchup × baseline-favorite orientation

## Head-coach review

Round 120 compared fatigue × form with the right main-effects baseline and found no useful gain. It still had no executable prices. This round tested a distinct matchup interaction with the same discipline, including coherent complementary probabilities. The result is not a market edge.

## NOT_GO — no improvement on either score

In an **EXPLORATORY, exposed and unpriced** 2023–24 NBA appearance sample, the candidate interacted the opponent's prior scoring-allowed proxy with the side favored by the base probability. Against a nested model with both main effects, the interaction **worsened both average scores**. The five monthly evaluation folds from December through April comprised **39,136 manufactured threshold events in 958 games**; November was used for initial training. Events are 10+ and 20+ player points conditional on appearing. Each NO forecast is the complement of YES, so a pair is counted once.

Differences are interaction minus nested; negative would favor the interaction. Intervals are unadjusted 95% paired game-bootstrap intervals, and p-values are Holm-adjusted across the two registered metrics.

| Metric | Nested | Interaction | Difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.39060988 | 0.39063554 | +0.00002566 [−0.00000007, +0.00005152] | 0.1012 |
| Brier | 0.12438233 | 0.12439192 | +0.00000959 [+0.00000001, +0.00001926] | 0.1012 |

The unchanged history baseline scored 0.39110161 log loss and 0.12434411 Brier. The last-fold interaction coefficient was +0.01049 on the logit scale, with a 95% training-game-bootstrap interval [−0.04157, +0.06133] from 199 successful refits out of 200. It is a ridge-shrunk conditional association, not a causal effect. Fold coefficients, exclusions and the selected-column source hash are in [results.json](results.json).

## Limits and next drill

The indicator is whether the **baseline favors YES**, not an observed market-side selection. This test does not identify a YES-versus-NO trading advantage. The matchup proxy combines recorded points allowed with pace and opponent quality; incomplete player logs can distort it. The source is retrospective and cannot authenticate pregame feature receipt, injury information or score corrections. The paired game bootstrap conditions on fitted forecasts and does not capture all player, team, date, fitting or adaptive-search uncertainty. The reported intervals are not multiplicity-adjusted.

No matched Kalshi asks, actual settlement contracts, fills or fees were available, so market log loss, +1-cent stress, paper ROI and 750x+ ticket EV are unknown. No ticket was built or graded, and no model was promoted or wired. A meaningful future side test needs an independently frozen, priced side-selection rule and timestamped features. The 2023 sample has now had **three conservative overlapping looks and is closed**; do not retest it or bypass any family cap or forward seal.

The [preregistration](PREREG.md) was committed as `dbd69f951`, the planned exploratory look was registered before reading the selected historical outcomes, and the [scorer](study.py), [synthetic checks](test_study.py) and local planned record were committed as `cf4aad8e9` before the single score. Three tests passed for date boundaries, target and prior-day isolation, fit, complements and Holm arithmetic. The [look records](LOOK_RECORDS.jsonl) preserve the planned and scored shared-ledger entries; the shared ledger had unrelated working-tree edits, which were left intact. No forward gate, sealed cohort, live database, real-bet file, placement code or protected process was accessed.
