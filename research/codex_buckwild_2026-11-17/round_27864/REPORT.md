# Round 27864 — remaining PRA allowance

## Head-coach review

R27863 beat a loose interval cap, which is a weak comparator. This round tests an actual alternative joint forecast against its pooled conditional model. Neither result establishes an executable edge; repeated exposed, unpriced comparisons and prior status-only loops are not a substitute for independent priced validation. Five candidate ideas and the fixed selected equation are in [PREREG.md](PREREG.md). Individual substantive critiques of every past round remain unfinished.

## Result

For points ≥10 and points + rebounds + assists <20, the candidate combines the prior distribution of points within 10–19 with a prior distribution of rebounds plus assists and the corresponding remaining allowance. The comparator is R27863's smoothed pooled conditional frequency. The candidate improved both scores on **50,598 recorded appearances, 625 players and 2,462 games**, with 25,077 appearances in encoded 2024 and 25,521 in 2025. Earlier appearances at least two UTC dates before each game supplied the last-20 history; earlier evaluation games could update later predictions. There were 79,105 source rows in the three encoded seasons and no exclusions under the fixed validity and duplicate checks.

| Metric | Pooled baseline | Allowance model | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.100314 | 0.098815 | −0.001499 | [−0.001716, −0.001275] | 0.000400 |
| Log loss | 0.345619 | 0.338634 | −0.006985 | [−0.007990, −0.005941] | 0.000400 |

Lower is better; difference is candidate minus baseline. Both pass the prespecified two-metric Holm gate. The mean baseline forecast was **12.86%**, candidate **12.98%**, and observed frequency **11.55%**. The candidate had zero observations in the descriptive 70–90% probability band. The 5,000 bootstrap draws resample whole games, but do not separately account for repeated players, teams or dates, fitted-history uncertainty, later source corrections, or the broader adaptive research search.

The fixed equation assumes the player's points and rebounds-plus-assists distributions are independent; improvement against this baseline does not validate that assumption or show it is the best joint model. This sample and the source were previously exposed; its date ordering is out-of-fit, not a blind prospective holdout. Eligibility conditions on recorded participation, which is not known in advance. Historical data receipt times, injuries, compatible contract rules and settlement were not authenticated. No matched Kalshi asks, depth, fees or fills were available, so market log loss, paper ROI and executable edge are unknown. Nothing is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md) and [planned record](../../codex_manager/look_ledger/NBA_R27864_COMPONENT_PRA_LOOK.jsonl) were committed as `6370cb60a` before scoring; the [scorer](study.py) and four passing synthetic tests were committed as `5bfb19aad` before the single run. The tests cover the formula, two-day cutoff, target-outcome isolation, exclusions, game grouping and scoring. The source hash matched before and after. The [results](results.json) and [scored ledger record](../../codex_manager/look_ledger/NBA_R27864_COMPONENT_PRA_SCORED.jsonl) record the second look on the same broad family and sample; a different window cannot reset the three-look cap. Unindexed earlier work cannot be ruled out.

The previously open as-of A1/A3/A4 coefficient prereg remains formally unfit and unscored under its existing 30-slate and input-coverage gates; this report neither waives nor retires it. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed. No bet or order was placed.

## Scoreboard and limits

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only comparison. There is no priced 750x+ paper ticket, verified fill, joint-ticket probability, paper ROI or new paper hit. Before costs, gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x; this study does not establish those economics. The shared scoreboard contains unrelated working-tree edits, so its appended entry is not included in this round's commit. This single-item round did not regrade all settled legs.

Free disk was below 25 GiB; this round created no bulky derived files of its own to compress. No files were deleted or other processes' files altered to free space.
