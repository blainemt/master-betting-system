# Round 27883 — halftime deficit and comeback probability

## Coach review

R27882's team-specific comeback adjustment did not reliably improve its pooled baseline, and no timed executable market prices supported it. Across the broader program, repeating exposed history, comparing to weak benchmarks, and missing quote custody have not established a betting edge. A substantive critique of every individual prior round remains unfinished. This round's [preregistration](PREREG.md) lists five candidate drills and selects the halftime deficit equation for backlog item B-MAT-07.

## Historical walk-forward result

For Italian league matches in which one team trailed at halftime, the candidate predicts whether that team draws or wins at full time. It groups a one-goal deficit separately from a deficit of two or more, shrinking each group's past recovery rate toward the earlier league-wide rate. The baseline uses the league-wide rate alone. Every match on a date is forecast before any result from that date enters the history. Two earlier seasons initialize the counts; the evaluation uses 2023–24 and 2024–25, with earlier evaluation dates updating later predictions.

| Metric | Pooled baseline | Deficit candidate | Candidate − baseline | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.214752 | 0.198193 | −0.016559 | [−0.023815, −0.009265] | 0.000400 |
| Log loss | 0.621144 | 0.576484 | −0.044660 | [−0.064816, −0.023778] | 0.000400 |

Lower is better. Both comparisons met the registered Holm-adjusted criterion. The **432** evaluated games included 223 in 2023–24 and 209 in 2024–25; **134 recovered**. The candidate averaged **29.03%** versus a **31.02%** observed rate. For a one-goal deficit, 123 of 316 recovered; for a larger deficit, 11 of 116 recovered. These group results are descriptive. No candidate forecasts fell in the inclusive 70–90% band.

This shows that score margin adds information relative to a pooled model that ignores it; it does **not** establish value over a competent live model or market. The archive and evaluation games had been exposed in prior research, although fits use earlier dates only. The 5,000-draw bootstrap resamples games and does not separately account for shared teams, dates, training-history uncertainty, source revisions, or the large adaptive search. Intervals are unadjusted; Holm covers the two declared comparisons. Ten 2024–25 fixtures lacked finals and were excluded under the frozen protocol, potentially biasing results. Retrospective halftime data lack independent live receipt timestamps.

## Custody and economics

The [protocol](PREREG.md), [input hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/SOCCER_R27883_DEFICIT_LOOK.jsonl) were committed as `8743d3fdb` before scoring; the [scorer](study.py) and [synthetic tests](test_study.py) were committed as `9cd38614f` before the one attempt. Three tests passed for halftime-deficit classification, schedule validation, prior-only group arithmetic, same-date isolation and loss/Holm behavior. The [results](results.json) and [scored ledger entry](../../codex_manager/look_ledger/SOCCER_R27883_DEFICIT_SCORED.jsonl) record the second scored look on this historical sample and, conservatively, the broad comeback family. The distinct team-specific R27882 result remains unchanged. Unindexed older research cannot be ruled out.

No matched Kalshi asks, authenticated contract settlement, fees, depth or fills were available. Market log loss, ROI at ask and executable ticket EV are unavailable. No 750x+ paper ticket was built or graded; gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. No model is promoted or wired. The as-of A1/A3/A4 coefficient study remains formally unfit and unscored under its original 30-slate and coverage gates; this round neither checks, waives nor retires it. No sealed outcomes, live database, real-bet data, placement code, protected process, bet or order was accessed. This one-item round did not broadly regrade settled legs.

The shared scoreboard had unrelated working-tree changes, so the entry was appended there and is also available as [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md); the shared file is excluded from this commit to avoid including other work. Disk was below 25 GiB; this round created no bulky derived files eligible for compression. No files were deleted.
