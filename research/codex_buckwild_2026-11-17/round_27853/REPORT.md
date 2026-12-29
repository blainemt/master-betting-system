# Round 27853 — soccer draw-rate recency equation

## Head-coach review

R27852's fixed positive dependence did not pass its improvement gate. Repeated historical studies on reused matches without actual prices have not demonstrated a betting edge. The next useful drill is a genuinely independent, timestamped market test; changing model targets does not create fresh evidence. Individual substantive reviews of every earlier report remain incomplete. Five candidate ideas and the one selected are recorded in the [preregistration](PREREG.md).

## Walk-forward result

The fixed half-life-four candidate **did not improve** on an equal-weight draw-frequency baseline. For each match, both models average the teams' respective smoothed historical draw rates from up to ten preceding matches. The candidate weights newer games more heavily; this also increases the prior's relative weight, so the comparison does not isolate recency. Only earlier games at least two UTC dates before the target are used; earlier evaluation games may update later predictions. The sample is exposed and unpriced, and the earlier season is initialization rather than a scored holdout.

The evaluation included **736 matches**: 366 in 2021–22 and 370 in 2022–23; 24 of 760 lacked the required histories. The baseline averaged **27.20%**, the candidate **30.25%**, and draws occurred **23.23%** of the time. There were no candidate probabilities in the 70–90% band.

| Metric | Equal-weight baseline | Recency candidate | Candidate − baseline | 95% match-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.186038 | 0.188689 | +0.002651 | [−0.000244, +0.005591] | 0.1500 |
| Log loss | 0.561307 | 0.566282 | +0.004974 | [−0.002756, +0.012482] | 0.2052 |

Lower is better. Neither difference passes the two-comparison Holm threshold; the intervals are unadjusted percentile intervals from 5,000 whole-match resamples. They do not account separately for shared teams or dates, source corrections, or the wider adaptive search. This does not prove that form never matters. A prior mean of 50% with a relatively small effective sample contributes to both models' overprediction, and the candidate's greater prior weight is a plausible contributing mechanism, not an identified cause.

No authenticated exact-side Kalshi asks, fees, settlement terms, depth or fills were joined. Market log loss, executable edge, ask-based ROI, and prospective performance are unknown. The model is not promoted or wired live.

## Custody, closure and verification

The [protocol](PREREG.md), source manifest and [planned look](../../codex_manager/look_ledger/EPL_R27853_DRAW_RECENCY_LOOK.jsonl) were committed as `1be6793c8` before scoring. The [implementation](study.py) and three passing synthetic tests were committed as `a0a9162e8`. They check weighting order, minimum history, two-day lag, same-day isolation, and invalid scoring samples. The source hashes and strict completed, balanced-season validation passed before the single score; hashes were checked again afterward. Exact metrics are in [results.json](results.json), and the [scored ledger record](../../codex_manager/look_ledger/EPL_R27853_DRAW_RECENCY_SCORED.jsonl) closes the broad 2021–23 EPL match cohort after its third overlapping look. Do not rescore it or any subset. The family is conservatively the second broad draw-target look; unindexed earlier research cannot be excluded.

The as-of A1/A3/A4 coefficient study remains unfit and unscored under its original coverage and 30-slate gates; this report neither waives nor retires it. No fwd_dec3 gate check, sealed outcome, live database, real-bet file, placement code or protected process was accessed. No bets, orders or tickets were placed. Disk free space fell to 6.5 GB during the round, below the 25 GB trigger; this round created no bulky derived files eligible for compression. No files were deleted or other processes' files altered.

## Scoreboard and parlay readiness

The [round scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only result. There was no priced 750x+ paper ticket, fill-adjusted joint estimate, paper ROI or new hit. Fair gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. This single-item round did not regrade all settled legs or fully review every prior round.
