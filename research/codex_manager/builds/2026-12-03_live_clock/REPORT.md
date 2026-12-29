# Live-game clock model — December 3, 2026

## Result

The missing-summary blocker is fixed for the 19 eligible completed NBA games present in the event database at the run. The script fetched **17** ESPN final summaries; **2** were already on disk. An immediate second run wrote zero and reported all 19 already present. The script validates ESPN's final status, event ID and start time and creates files exclusively, so it cannot overwrite an existing summary. It fetches at a maximum of roughly one game per second, and uses the public ESPN summary endpoint. The two December 3 PT games in progress at the run were not fetched or graded. Re-run the script after games finish to pick up future eligible finals.

The first frozen v1 forward evaluation contains **19 games, 218 distinct game/quote timestamps, and 6,276 graded contract rows**. The many alternate lines are correlated observations, not 6,276 independent games. Nineteen games is too small for promotion or reliable slice conclusions. The comparison is paper-only, and v1 remains unpromoted.

## Frozen v1: forward scores

Cells are **log loss / Brier**; lower is better. `v1 / pregame` and `v1 / market` each use only their own matched contract rows, so the v1 values differ between columns. Pregame baseline is the last available pre-tip Kalshi probability for the same event, market, selection and line, using the frozen rule's ask/price/American-odds normalization. It is an unadjusted quote, not a de-vigged probability. Live market mid is calculated only from actual simultaneous opposite-side asks for the same contract, as `(yes ask + 1 − opposite ask)/2`, excluding crossed pairs. It is an indicative midpoint, not an executable fill. Last five minutes overlaps Q4. OT had no observations.

| Clock | Games | Quote times | Contract rows | v1 vs pregame: v1 | pregame | Matched rows | v1 vs market: v1 | market mid | Matched rows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 19 | 218 | 6,276 | .612 / .211 | .590 / .203 | 6,196 | .629 / .217 | .491 / .162 | 5,952 |
| Q1 | 12 | 39 | 1,462 | .653 / .222 | .492 / .163 | 1,462 | .660 / .225 | .523 / .174 | 1,408 |
| Q2 | 17 | 73 | 2,326 | .696 / .243 | .570 / .194 | 2,314 | .715 / .250 | .515 / .172 | 2,224 |
| Q3 | 17 | 51 | 1,397 | .579 / .201 | .636 / .220 | 1,373 | .602 / .210 | .459 / .151 | 1,322 |
| Q4 | 17 | 55 | 1,091 | .411 / .136 | .714 / .254 | 1,047 | .429 / .142 | .433 / .139 | 998 |
| Last 5 min | 10 | 26 | 436 | .391 / .130 | .781 / .279 | 405 | .420 / .140 | .410 / .131 | 378 |

For the frozen protocol's separate comparison against YES ask, all 6,276 rows score v1 **.608 / .209** versus ask **.473 / .156**. Game-clustered 90% bootstrap intervals for v1 minus ask are **[+.086, +.180]** log loss and **[+.036, +.069]** Brier (2,000 draws). These selected-game estimates are descriptive, and neither this interval nor an individual slice overrides the preregistered promotion gate.

The exact frozen `nearest_play` permits using the first play up to two minutes after a quote. This happened on **235 contract rows**, so those rows contain look-ahead and should not be interpreted as deployable real-time performance. Another **1,511** rows used a play more than 120 seconds old; the frozen rule only bounds staleness after the last play, not between plays. Excluding the first-play look-ahead gives v1 **.611 / .211** versus pregame **.594 / .204**, on 5,961 matched rows. Limiting to nonanticipating states at most 120 seconds old gives **.614 / .212** versus **.583 / .200**, on 4,458 matched rows. Neither sensitivity changes the frozen model or its primary protocol.

The ESPN source plays are not always sorted by wallclock; the evaluator sorts them stably by wallclock before passing them to the unchanged frozen join function, so the join can apply the frozen rule’s last-play-at-or-before-quote requirement. Data source: the timestamped after-start Kalshi quotes and event metadata already in `data/master.db`, opened SQLite read-only, joined to ESPN play wallclocks and final scores. All 19 final scores agreed between the summary and events. Of after-start quotes, 828 had no aligned play and were excluded. The separate `data/raw/game_lines_capture` receipts inspected contain ESPN rather than Kalshi data; no Kalshi API was called. Rows, market/clock slices, ask metrics, sample counts and exclusions are in `v1_forward_metrics.json` and `v1_forward_rows.jsonl.gz`.

## Candidate clock_emp_v2: historical 2025–26 OOS

Home moneyline only, one last play per regulation minute per game, excluding the final 0:00 state. Using 1,225 games and 63,438 snapshots, v1 scored **.48445 / .16523**, and candidate v2 scored **.48585 / .16519**. The candidate's log loss is slightly worse and Brier essentially tied. This does not establish an improvement. Ten files were excluded because the last recorded play's score did not agree with the final; two other slim files are from 2026–27 and were outside the OOS season.

| Model probability bin | Model | Snapshots | Games | Mean forecast | Home win rate |
|---|---|---:|---:|---:|---:|
| 70–80% | v1 | 5,841 | 846 | 73.51% | 76.12% |
| 70–80% | v2 | 5,139 | 841 | 74.95% | 75.68% |
| 80–90% | v1 | 3,890 | 760 | 84.65% | 84.27% |
| 80–90% | v2 | 4,827 | 729 | 85.06% | 84.44% |

Bins are model-specific, so their rows and games differ; repeated snapshots share game outcomes. The 2025–26 holdout comes from `data/nba_factors/summary_slim`, which contains plays with period, clock and score but no play wallclock. Thus this is an OOS **state** comparison, not a historical market-quote test.

The new candidate is logistic regression with margin, time remaining, and their interaction. It is fit to the frozen 2023–24 + 2024–25 v1 training artifact's time/margin-bin win counts, weighting wins and losses and using bin midpoints, without changing the artifact. The original 2,466 individual training summaries are no longer in the main on-disk summary directory, so the interaction uses aggregate bin midpoints rather than a fresh individual-play fit. Although foul text and team identifiers are present in the 2025–26 slim PBP, corresponding training-time foul/possession counts are absent from the frozen aggregates; no foul-bonus or possession features are fitted or claimed. Overtime, spreads and totals are outside this ML-only candidate. Model coefficients, exact method, exclusions and bin statistics are saved in `clock_emp_v2_candidate.json` and `v2_oos_metrics.json`.

`PREREG_NOTE.md` specifies a strictly prospective candidate test beginning with games starting after 6:45 PM PT on Dec 3; it is not a promotion. The other named embargoed cohorts were not scored.

## Reproduce

Run `python3 backfill_summaries.py`, `python3 evaluate_forward.py`, and `OPENBLAS_NUM_THREADS=1 python3 evaluate_v2.py` from this build directory or the repository root. The scripts use explicit absolute paths for inputs and outputs. The v1 module is imported; its main entry point is never run because it would overwrite the frozen training artifact. Outputs in this build are small and the source models are unchanged.
