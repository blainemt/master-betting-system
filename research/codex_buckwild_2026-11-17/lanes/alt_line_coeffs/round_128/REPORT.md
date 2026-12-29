# Round 128 — exploratory NBA rebound coefficients

## Head-coach review

Round 127 found no useful assist matchup interaction and exhausted its overlapping sample. That work had no executable prices. This round tests three distinct rebound coefficients in a separate historical season, but better scores against a simple baseline still do not establish a market edge.

## NEEDS_FORWARD_DATA — small historical improvements, no market test

In an **exposed, exploratory, unpriced** 2020–21 NBA appearance sample, player recent rebound form and an opponent rebounds-allowed proxy improved both log loss and Brier against the prior-history baseline after Holm correction. Back-to-back fatigue improved Brier but not log loss. Coaching could not be estimated because a dated historical coaching source was unavailable. These findings apply to the fixed specifications below; they are not a claim that any factor is causal or profitable.

Predictions for 5+ and 10+ rebounds were generated in four expanding monthly folds, February–May 2021. Fatigue and form each scored **32,292 binary threshold events across 792 games**; matchup scored **32,248 events across 791 games** because its feature was missing for one game. The same event's YES and NO are exact complements and count once. Differences are candidate minus its matched baseline; negative favors the candidate. Intervals are unadjusted 95% paired game-cluster bootstrap intervals, conditional on the fitted predictions; p-values are Holm-adjusted over all eight planned factor-by-metric tests, including the unavailable coaching comparisons.

| Term | Metric | Baseline | Candidate | Difference [95% game CI] | Holm p |
|---|---|---:|---:|---:|---:|
| Back-to-back | Log loss | 0.358221 | 0.358189 | −0.000032 [−0.000178, +0.000118] | 1.0000 |
| Back-to-back | Brier | 0.113055 | 0.112980 | −0.000075 [−0.000128, −0.000021] | 0.0240 |
| Recent form | Log loss | 0.358221 | 0.358067 | −0.000154 [−0.000194, −0.000116] | 0.0040 |
| Recent form | Brier | 0.113055 | 0.113002 | −0.000053 [−0.000067, −0.000038] | 0.0040 |
| Opponent rebounds allowed | Log loss | 0.357549 | 0.357210 | −0.000339 [−0.000493, −0.000178] | 0.0040 |
| Opponent rebounds allowed | Brier | 0.112821 | 0.112686 | −0.000135 [−0.000195, −0.000075] | 0.0040 |

The final training fold's ridge-shrunk coefficients were **−0.0562** for fatigue (95% conditional training-game bootstrap CI **[−0.1126, +0.0003]**), **+0.1173** for form (**[+0.0852, +0.1562]**), and **+0.1747** for matchup (**[+0.1144, +0.2355]**), each from 200 successful refits. These are coefficients on a log-odds scale, not probability-point changes; matchup's unit is 15 opponent rebounds allowed per game. [Results](results.json) include fold counts, estimates and source hash.

## Limits and next drill

This archive is retrospective and cannot establish when data or corrections were available before tip, whether lineups and appearances were known, or whether manufactured thresholds match actual settlement rules. The opponent proxy aggregates recorded player rebounds and may reflect incomplete boxes, game pace or other team effects. Previous-day team appearances are a schedule proxy. Forecasts condition on a player appearing. The simple normal baseline, short season, fixed penalty, exposure to prior research, and unmeasured dependence across players, teams and dates limit inference; game bootstrap score intervals also do not include fitting or adaptive-search uncertainty.

There are no matched Kalshi asks, executable sizes, fills or authenticated contracts. Market log loss, calibration by chosen side, fee-adjusted ROI, +1-cent stress, joint ticket probabilities and 750x+ ticket EV are unknown. Zero tickets were built or graded. No model or coefficient was promoted or wired. Follow up only on a separately eligible, timestamped and priced forward sample, under its existing gates and look caps; do not equate these small historical gains to a market advantage.

The [protocol](PREREG.md) was committed as `8e34af75d`, then its planned look appended to the shared ledger before source download. [Scorer](study.py), [synthetic tests](test_study.py) and planned local record were committed as `609016f28` before scoring. Four tests passed. [Look records](LOOK_RECORDS.jsonl) preserve planned and scored entries; the shared ledger has unrelated uncommitted changes, so those were not committed. The source parquet is retained locally for reproduction. No forward gate, sealed cohort, live database, real-bet data, placement code or protected process was accessed.
