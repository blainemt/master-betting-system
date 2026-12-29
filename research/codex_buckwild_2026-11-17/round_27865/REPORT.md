# Round 27865 — component-conditioned remaining PRA

## Head-coach review

R27864's allowance model beat a pooled conditional forecast but assumed that points and remaining PRA components are independent. That comparison used previously exposed historical data and no authenticated market prices, so it did not show a betting edge. Repeated status-only rounds and unpriced searches have not established executable value. The [preregistration](PREREG.md) records five possible drills and this round's selected equation. Individual substantive critiques of every previous round remain unfinished.

## Result: no reliable improvement

The candidate uses a player's earlier points group to estimate whether rebounds plus assists fit below the remaining PRA allowance; the comparator is R27864's pooled allowance model. A fixed four-observation shrinkage pulls the group estimate toward the pooled estimate. For the joint event points ≥10 and points + rebounds + assists <20, the single chronological test contains **50,598 recorded appearances, 625 players and 2,462 games**, with 25,077 and 25,521 appearances in encoded seasons 2024 and 2025. The last 20 qualifying appearances at least two UTC dates before each target supplied history, with at least ten required. Earlier evaluation-season games could update subsequent predictions.

| Metric | Pooled allowance | Component-conditioned | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.098815 | 0.098783 | −0.000031 | [−0.000138, +0.000079] | 0.8154 |
| Log loss | 0.338634 | 0.338853 | +0.000219 | [−0.000285, +0.000752] | 0.8154 |

Difference is candidate minus baseline; lower is better. Neither registered comparison meets its Holm-adjusted improvement gate. Mean baseline forecast was **12.98%**, candidate **12.14%**, and the observed joint frequency **11.55%**. The candidate has no observations in the descriptive 70–90% band. The source contained 79,105 rows in the three seasons with no exclusions under the prespecified validity and duplicate checks. These results do not prove conditional dependence absent or quantify a causal effect; the fixed group and smoothing can miss other relationships. The 5,000-draw intervals cluster by game but do not separately capture repeated players, teams, dates, fitted-history uncertainty, historical corrections or the broader adaptive search.

The seasons and source were previously exposed, so the split is chronological out-of-fit research, not a blind prospective holdout. Eligibility conditions on a recorded appearance, not known game-day participation. Historical receipt times, injuries, compatible settlement rules and contract identity are unverified. No matched native Kalshi asks, depth, fees or fills were available, so market log loss, ask-based ROI and executable edge are unknown. No model is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/NBA_R27865_COMPONENT_PRA_LOOK.jsonl) were committed as `707b7e71c` before the test; the [scorer](study.py) and four passing synthetic tests were committed as `6d6d8280d` before scoring. They check the grouped equation, history boundary and target isolation, exclusions, game grouping and score arithmetic. The input hash matched before and after scoring. The [results](results.json) and [scored ledger record](../../codex_manager/look_ledger/NBA_R27865_COMPONENT_PRA_SCORED.jsonl) record the **third and final look** on the broad family and sample, both now closed; do not reopen them by changing the date window or variant. Unindexed older work cannot be ruled out.

The earlier as-of A1/A3/A4 coefficient prereg remains formally unfit and unscored under its original 30-slate and input-coverage gates; this report does not waive or retire it. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed; no bet or order was placed.

## Scoreboard and limits

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only comparison. No priced 750x+ paper ticket, verified joint price, fill or new paper hit was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this experiment does not establish those economics. The shared scoreboard contains unrelated working-tree edits, so the separate portable entry is committed without staging those edits. This single-item round did not regrade all settled legs.

Disk was below the 25 GB trigger, but this round produced no bulky derived files of its own to compress. Nothing was deleted or taken from another process.
