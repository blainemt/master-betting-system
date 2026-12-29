# Paper-trial frozen leg grading — Dec 1, 2026

## Cause and scope

**Confidence: high** that the paper-trial workflow stopped after the Nov 29 freeze in the context of Blaine's Nov 29 instruction that there was no more paper trial (BLAINE_STANDING_ORDERS.md, 11:50 AM PT); Strategy Lab Exp 89 explicitly describes the trial as paused on purpose. The precise scheduling or execution mechanism that stopped the job is **unknown**; the inspected files do not establish a crash or identify a disabled scheduler.

The workflow coupled grading the previous slate to the next day's trial: `_grade_day.py` grades the frozen candidate pool and tickets and writes both grade artifacts; `_ledger_update_20261129.py` consumes Nov 28 grades while adding the Nov 29 freeze. `_build_day_v15.py` builds and freezes a new day and refuses to overwrite existing tickets. The last ledger update is Nov 29; no Nov 30 or Dec 1 day directory exists. Stopping this daily workflow left the already frozen Nov 29 candidates ungraded at leg level. This one-off grades only, and does not restart the workflow.

## Results and gaps

| Slate (PT) | Frozen included candidate sides | Wins | Losses | Void | Unknown or pending | Rows written |
|---|---:|---:|---:|---:|---:|---:|
| 2026-11-29 | 5,374 | 2,348 | 2,914 | 112 | 0 | 5,262 |
| 2026-11-30 | unavailable | 0 | 0 | unavailable | unavailable | 0 |
| 2026-12-01 | unavailable | 0 | 0 | unavailable | unavailable | 0 |

Nov 30 and Dec 1 have no frozen paper-trial day directories or candidate files in the named days directory. Their candidate and settlement counts are unknown, not zero. No retrospective candidates or empty grade files were fabricated. The public-candle substitute mentioned in the Blindspots report is a different population and was not constructed in this grade-only job. The Nov 29 cohort must be shown separately from Exp 89's prospective verdict, as that experiment specifies; missing subsequent freezes remain a forward-data gap.

For Nov 29, all 5,374 included sides have a recorded quote time no later than the 10:59:18 PT candidate freeze, and the freeze and quote precede their recorded game start. All four forecast files match their frozen SHA-256 seals. The 5,374 sides map to 3,006 distinct tickers; the public Kalshi GET `/trade-api/v2/markets` returned all 3,006. Using `_grade_day.py`'s finalized/settled status and result rules, the 112 void sides are excluded from the new file, as requested; none were pending or unknown. Its rows preserve the grader's fields, including ticker, side, direction, league, market, market_type, ask, model_p, grade and actual; ask and model_p are copied from frozen candidates without recalculation. `actual` is the API's expiration value and may be null. No ticket grades or ledger updates were written.

## Frozen probability calibration, Nov 29 settled sides only

Buckets are left-inclusive, right-exclusive, except the final bucket includes 1.00. The 70–90% row overlaps the two component rows. Hit rate is wins divided by settled sides; percentages are rounded to two decimals. These are descriptive counts of correlated candidate sides, including multiple strikes and both sides, not independent games or bets.

| Frozen model_p | Settled sides | Wins | Mean model_p | Hit rate |
|---|---:|---:|---:|---:|
| 0–10% | 501 | 34 | 5.80% | 6.79% |
| 10–20% | 656 | 98 | 14.95% | 14.94% |
| 20–30% | 542 | 137 | 24.84% | 25.28% |
| 30–40% | 585 | 199 | 34.95% | 34.02% |
| 40–50% | 656 | 278 | 45.38% | 42.38% |
| 50–60% | 624 | 345 | 54.59% | 55.29% |
| 60–70% | 583 | 384 | 65.05% | 65.87% |
| 70–80% | 528 | 392 | 75.13% | 74.24% |
| 80–90% | 484 | 405 | 84.49% | 83.68% |
| 90–100% | 103 | 76 | 94.57% | 73.79% |
| **70–90% combined** | **1,012** | **797** | **79.61%** | **78.75%** |
| **All** | **5,262** | **2,348** | **45.36%** | **44.62%** |

Artifact: `data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/leg_grades_20261201T181604PT.json.gz`. The file was checked for unique ticker/side pairs, win/loss-only grades, and exact preservation of the frozen candidate fields. No claims of independent-sample statistical significance or prospective model improvement follow from this one slate.
