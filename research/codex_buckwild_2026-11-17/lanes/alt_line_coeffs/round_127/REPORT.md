# Round 127 — NBA assists matchup by baseline-favored side

## Head-coach review

Round 126 showed no detectable predictive benefit from a fatigue-by-form interaction, and its forecasts were not priced. The drill here was a different interaction: compare opponent assist environment by the side favored by the baseline, while retaining both main effects and counting complementary YES and NO outcomes once.

## NOT_GO — interaction did not improve the scores

This **EXPLORATORY**, exposed and unpriced walk-forward test scored **36,342 manufactured 2+ and 5+ assist events across 912 games** in five monthly evaluation folds, December 2021 through April 2022. The nested comparator included the matchup proxy and baseline-favored orientation; the candidate added their interaction. Negative differences favor the interaction. Intervals are 95% paired game-cluster bootstrap intervals; p-values use Holm correction over the two metrics.

| Metric | Nested | Interaction | Difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.41745253 | 0.41745229 | −0.00000025 [−0.00002917, +0.00002661] | 1.000 |
| Brier | 0.13577491 | 0.13577540 | +0.00000049 [−0.00001108, +0.00001158] | 1.000 |

The baseline without these terms had log loss 0.42016246 and Brier 0.13674445. The last-fold interaction coefficient was **−0.01946** on the logit scale, with a conditional training-game-bootstrap 95% interval **[−0.06368, +0.02345]**, 200 successful refits. It is a ridge-shrunk association, not a percentage-point effect or causal estimate. [Results](results.json) contain fold counts, coefficients, source hash and exclusions.

## Limits and next drill

Baseline-favored orientation is not an independently chosen market side. Complementary YES and NO forecasts have identical proper scores, so this result does not identify a side-specific trading edge. These historical games and 2+/5+ thresholds are exposed and manufactured; forecasts condition on recorded appearances. Retrospective source data do not authenticate pregame receipt, availability, corrections, actual contract terms, or complete box scores. The matchup proxy can reflect pace and opponent quality. The intervals condition on fitted predictions and do not cover all fitting, repeated-player, team, date or adaptive-search uncertainty.

There were no matched asks, fills or verified contracts, so market log loss, fees, +1-cent stress, paper ROI, selected-leg calibration and 750x+ ticket EV are unknown. No model was promoted or wired. This was the **third conservative overlapping sample look** and closes `NBA-ASSISTS-2021-22-R125`; do not reuse it. A meaningful follow-up needs a separately eligible, timestamped and priced cohort, a frozen independent side-selection rule, and adherence to all gates and family caps.

The [protocol](PREREG.md) was committed as `a7c93f9a1`, and its planned look registered before scoring. The [scorer](study.py), [synthetic tests](test_study.py), and planned local record were committed as `0ea2c233e` before the run; all three tests passed. Both [look records](LOOK_RECORDS.jsonl) were appended to the shared ledger and preserved locally. The shared ledger contained unrelated working-tree changes and was not committed with them.
