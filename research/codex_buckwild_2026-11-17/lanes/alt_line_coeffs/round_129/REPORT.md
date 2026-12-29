# Round 129 — exploratory rebound matchup interaction

## Head-coach review

Round 128 found small historical improvements in rebound forecasts from form and an opponent proxy, but had no executable prices or authenticated pregame availability. The next drill asked whether the opponent relationship changes with the baseline-favored side, with main effects included; stronger historical scores alone still cannot establish a market edge.

## NOT_GO for the interaction; NEEDS_FORWARD_DATA for economics

The matchup-by-baseline-orientation interaction did **not** improve either proper score in the exposed, unpriced 2020–21 NBA sample. Four monthly expanding walk-forward folds, February–May 2021, scored **32,248 threshold events across 791 games**. The baseline-favored side is a proxy, not an observed contract selection; complementary YES and NO outcomes count once. Differences are interaction model minus the nested main-effects comparator; negative would favor interaction. Intervals are paired 95% game-cluster bootstrap intervals conditional on the fitted predictions. Holm adjusts over both planned metrics.

| Metric | Prior-only baseline | Main effects | With interaction | Difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|---:|
| Log loss | 0.357549 | 0.356357 | 0.356378 | +0.0000209 [−0.0000288, +0.0000709] | 0.8366 |
| Brier | 0.112821 | 0.112697 | 0.112706 | +0.0000085 [−0.0000129, +0.0000295] | 0.8366 |

The final training fold's interaction coefficient was **−0.0286** log-odds per unit of the opponent proxy times orientation, with a training-game bootstrap 95% CI of **[−0.0735, +0.0195]** from 200 successful refits. A proxy unit is 15 opponent rebounds allowed per game before clipping. The interval is not a probability-point change. January had insufficient prior training data and was not scored. [Results](results.json) include each fold, counts, and source hash.

## Limits and next drill

These are manufactured thresholds on recorded appearances, not evidence of actual YES or NO contract selection. Opponent player-box totals can be incomplete and may reflect pace or team context. Historical source publication and correction times, available lineups, game settlement rules and no-action rules are unverified; the folds condition on players appearing. Game-cluster CIs do not capture all training, repeated-player/team/date, or adaptive-search uncertainty. This season was already examined in R128; the present result is exploratory, not a blind confirmation.

No matched ask, size or fill was available. Market log loss, fee-adjusted paper ROI, +1-cent stress, selected-side calibration, 750x+ ticket joint probability and ticket EV cannot be calculated. Zero tickets were built or graded. No coefficient or model was promoted or wired. A future study needs an independently eligible, timestamped, priced forward sample and must respect its existing gates and the family and sample look limits. Do not rerun this interaction by moving the season window.

The [protocol](PREREG.md) was committed as `0401647af` and the exploratory planned look was appended before accessing source rows. [Scorer](study.py), [synthetic tests](test_study.py), and local planned record were committed as `06863d484` before scoring; all three tests passed. The [look records](LOOK_RECORDS.jsonl) preserve planned and scored entries. The shared ledger contained unrelated concurrent changes, so the round's entries were appended without committing the other work. No forward gate, sealed cohort, live database, real-bet data, placement code or protected process was accessed.
