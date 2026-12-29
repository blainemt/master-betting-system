# Round 27885 — halftime tie and full-time draw

## Head-coach review

R27884 found no supported gain from adding venue to a deficit-aware comeback forecast. Its exposed history and missing timed asks leave the betting question unanswered. Across prior rounds, recycled samples, status-only repetition, weak baselines and absent execution evidence have not established an edge. A substantive individual critique of every prior round remains unfinished. The [preregistration](PREREG.md) lists five possible drills and selects the idea bank's halftime-to-full-time parity idea for one fixed test.

## Result: no reliable improvement

For Portuguese top-division soccer, predict whether the final score is tied. A league-wide expanding draw rate is the baseline; the candidate shrinks the prior draw rate for the current halftime state (tied or not tied) toward that baseline. All matches on a date are forecast before that date updates counts. The 2021–23 seasons initialize the model; the 2023–25 evaluation seasons are walked forward, with earlier evaluation dates updating later predictions.

| Metric | Baseline | Halftime model | Model − baseline | 95% match-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.188661 | 0.183862 | −0.004799 | [−0.010447, +0.001046] | 0.2040 |
| Log loss | 0.565076 | 0.552765 | −0.012312 | [−0.027693, +0.003575] | 0.2040 |

Lower is better; neither comparison meets the registered Holm-adjusted threshold. The test covered **612 matches**, 306 in each season, with **154 draws (25.16%)**. The candidate averaged **23.42%**, versus **23.58%** for the baseline. For matches tied at halftime, 85/252 (33.73%) ended drawn and the candidate averaged 33.35%; for matches not tied, 69/360 (19.17%) ended drawn and the candidate averaged 16.48%. These group counts are descriptive. There were no forecasts in the inclusive 70–90% band.

In 2023–24, 75/306 matches were draws, and baseline/candidate probabilities averaged 23.25%/23.07%. In 2024–25, 79/306 were draws and the averages were 23.91%/23.77%. All four 306-match source schedules passed coverage and ordered-pair validation; 78 halftime 0–0 scores were logically inferred from 0–0 finals, including 38 in evaluation. Exact source hashes and per-season coverage are in [results.json](results.json).

The baseline ignores the halftime score, so it is much weaker than a competent live market. The archive was retrospective and may have been exposed; held-out here means chronologically out of fit, not a sealed prospective test. The 5,000-draw match bootstrap does not separately account for shared teams, dates, fit uncertainty, provider revisions, or the wider adaptive search. The displayed intervals are unadjusted; Holm covers the two declared loss tests. Score-state receipt timestamps are not authenticated. No matched Kalshi asks, fees, depth, fills or contract settlement mapping were available, so market log loss, paper ROI and executable edge cannot be assessed. No model is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/SOCCER_R27885_HALFTIME_DRAW_LOOK.jsonl) were committed as `8edba9648` before source retrieval; the [runner](study.py) and [synthetic tests](test_study.py) were committed as `427805a6c` before the single attempt. Three tests passed for schedule/score validation, same-day isolation and score/Holm arithmetic. The [scored ledger entry](../../codex_manager/look_ledger/SOCCER_R27885_HALFTIME_DRAW_SCORED.jsonl) records the first identified scored look on this family and sample; older unindexed research cannot be ruled out. Four small downloaded source files are preserved for reproducibility. The season summaries above were computed from the same frozen predictions and add no new hypothesis tests.

The existing as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its 30-slate and coverage gates; the December 3–9 filenames cover fewer than 30 potential sport-date slates. The clock, NHL, and 70–90% reliability items were already reported in rounds 27761, 27760 and alt-line lane 74. This single-item round did not regrade all settled legs or check the fwd_dec3 gate. No sealed outcomes, live database, real-bet data, placement code or protected process was accessed, and no bet or order was placed.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only result. No priced 750x+ ticket, verified fill, joint probability or paper hit was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this study establishes neither. Disk had approximately 5.5 GiB free, below the 25 GB trigger. The round produced no bulky derived files of its own to compress; no files were deleted or other processes' files changed.
