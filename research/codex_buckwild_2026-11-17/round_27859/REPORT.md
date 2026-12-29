# Round 27859 — running-back role mean reversion

## Head-coach review

R27858's arbitrary receiver shrink made both scores worse. Neither that test nor this one has authenticated market prices or a blind prospective sample. The string of historical exercises has not established a betting edge; the next practical drill needs frozen pregame availability, a stronger predictor and actual timed asks. The [preregistration](PREREG.md) considers five ideas and selects only the short-to-long role blend. Individual substantive critiques of every preceding round remain unfinished.

## Result

On **2,365 recorded running-back appearances** in **544 games**, blending short and long usage histories improved both proper scores relative to the three-appearance baseline. The binary event is at least 50% of offensive snaps **conditional on a positive recorded offensive-snap appearance**. Ten strictly previous appearances were required; the 2024 and 2025 seasons contribute 1,220 and 1,145 observations, from 139 players overall. Earlier appearances in either evaluation season update later forecasts. The files had 10,433 RB records, 1,732 excluded by eligibility and zero duplicate records. Mean baseline probability was **42.97%**, candidate **41.71%**, and the event occurred **38.10%** of the time.

| Metric | Short history | Blend | Blend − short | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.137099 | 0.129709 | −0.007390 | [−0.010034, −0.004805] | 0.000400 |
| Log loss | 0.444787 | 0.419924 | −0.024863 | [−0.031111, −0.018567] | 0.000400 |

Both differences met the frozen improvement rule; lower is better. The intervals use 5,000 whole-game bootstrap draws and are unadjusted; p-values are Holm-adjusted over the two comparisons. They do not capture recurring players, teams or dates, source revisions or the broader adaptive search. For the candidate's descriptive 70–90% band, **543 appearances** averaged **81.53%** predicted and **85.08%** observed. This band concerns snap share, not actual player-line market calibration.

The fixed 50/50 blend and simple baseline were not tuned in this round. The seasons are chronological out of fit but have been exposed to prior research, and no independent prospective holdout or time-certified injury and roster information was available. Both predictors condition on the player appearing; the outcome is not a player prop settlement. The overlapping short and long histories mean the result does not isolate an underlying mean-reversion mechanism. There are no matched Kalshi asks, fees, depth, fill records or settlement mapping, so market log loss, ask-based paper ROI and executable value are unavailable. No promotion or live wiring is justified.

## Custody and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27859_RB_ROLE_REVERSION_LOOK.jsonl) were committed as `b21da42ff` before scoring. The [implementation](study.py) and synthetic tests were committed as `0d7bb9a7e`; three tests passed for the equation, date isolation, position filter, duplicate exclusion and score direction. Source hashes matched before and after the single scoring run. [Results](results.json) and the [scored ledger entry](../../codex_manager/look_ledger/NFL_R27859_RB_ROLE_REVERSION_SCORED.jsonl) preserve the registered analysis. Conservatively, this is the **third and final broad NFL individual snap-share recency look**, following R27834 and R27857; the broad family is closed. No variants were scored.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only result; the shared scoreboard has unrelated working-tree changes and is not staged in this round. No 750x+ paper ticket or hit was produced, and its fill-adjusted joint chance and ROI are unavailable. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x.

The previously open as-of A1/A3/A4 coefficient protocol is formally reported **unfit and unscored**, with its existing 30-distinct-slate and source-coverage gates unchanged. No fwd_dec3 gate, sealed outcome, live database, real-bet file, placement code or protected process was accessed; no bet or order was placed. Free space was approximately 23 GiB at the final check, below the 25 GB trigger; this round created no bulky derived data eligible for compression, and deleted nothing. A comprehensive regrade was not performed in this single-item round.
