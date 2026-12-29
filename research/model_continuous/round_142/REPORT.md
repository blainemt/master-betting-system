# Round 142 — holdout check and overtime audit

The strongest counterargument is that the historical clock replay has no synchronized Kalshi asks or authenticated live snapshot times. A better historical score does not show that the model beats the price, and dividing games by whether they eventually went to overtime is a retrospective diagnostic, not a rule usable at the snapshot.

**Verdict: WAITING for new qualifying holdout settlements; no model or policy promoted. Confidence: high in the checked counts and calculations; unknown for a live Kalshi edge.**

At 2:03 a.m. Pacific on November 30, the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) produced **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 new exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. Previously qualifying games did settle and were scored in earlier rounds; WAITING means there were no *new* eligible binary sides in this checked universe.

The returned final-game schedules contained **5,374** included candidate sides: **5,262** were previously scored, and the remaining **112** had finalized scalar results, excluded by the frozen binary-settlement rule. A second market request rechecked all **62** distinct underlying tickers with no status or result changes. Schedule and candidate coverage are not a census of all Kalshi markets; college schedule coverage may be incomplete. T0, rule hashes, and all four forecast seals matched. Recorded native asks are prices, not verified fills. See [results](results.json), [independent recheck](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze verification](freeze_verification.json). CURRENT 4 remains OPEN.

The assigned [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already written and was not rerun or counted as new evidence. It covers **4,174** previously scored sides from **13** games on one date and **0** live-timed model probabilities; opposite sides and rungs are dependent.

The frozen [clock paper test](../live_clock_2026-11-29/PREREG.md) was already scored in [round 125](../round_125/REPORT.md): **484,280** historical snapshot observations across **1,232** NBA games and **166** dates, with **0** synchronized asks. This round adds **0** replay observations. Its pooled clock-minus-ignore Brier difference is **−0.04876**, and clipped log-loss difference is **−0.13626**. These are exposed historical calibration differences, not held-out OOS or real-Kalshi price comparisons.

The fixed replay uses remaining regulation time but grades against final game statistics, which can include overtime. To assess that limitation, this round split the existing rows by whether the saved play-by-play records an overtime period. Negative differences favor the clock estimate:

| Game class, known only afterward | Existing observations / games | Hits | Clock minus ignore Brier / log loss |
|---|---:|---:|---:|
| Regulation only | 464,592 / 1,178 | 243,728 | −0.04905 / −0.13731 |
| Overtime | 19,688 / 54 | 11,520 | −0.04212 / −0.11169 |

Both descriptive groups favor the clock estimate against the clock-ignoring estimate; neither establishes a live market advantage. This split does not measure what would have happened without overtime and cannot be applied before the game ends. Observations repeat across four snapshots and share games. The replay also selects players who later appeared and reconciled to their final box, uses regulation time as a possession proxy, and lacks reliable on-floor status and authenticated historical receipt times. The [audit](overtime_audit.py) and [results](overtime_audit.json) reproduce the pooled score by weighting the two groups. An [independent streaming calculation](verify_overtime.py) matched every reported figure and found **0** disagreements between maximum-period and end-game-period classifications; **1** game had duplicate end-game markers in the same period ([verification](overtime_verification.json)). No November 29 live ticket settlements were opened.

Next, check later qualifying binary settlements under the unchanged holdout without recounting sides. Evaluate the frozen clock method on authenticated pre-end player states paired with contemporaneous native live asks and subsequent settlements before drawing a market conclusion. Paper only; no bets, orders, RFQs, spending, Firecrawl, live database writes, or production changes.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks, 19688 observations in 54 overtime games, and 0 models or policies promoted; confidence: high
