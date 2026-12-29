# Round 143 — holdout check and historical minutes sensitivity

The strongest counterargument is that the clock replay has no synchronized Kalshi asks or authenticated live receipt times, and today's minutes groups depend on the player's final playing time. The replay's apparent improvement cannot establish an edge over a live price or tell us which players will leave early.

**Verdict: WAITING for further eligible holdout settlements; no model or policy promoted. Confidence: high in the checked counts and arithmetic, unknown for a live Kalshi edge.**

At 3:32 a.m. Pacific on November 30, the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) produced **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. Earlier games were already scored; WAITING here means no new qualifying binary sides within the checked universe.

Returned final-game schedules had **5,374** included candidate sides: **5,262** were previously scored and the other **112** were finalized scalar results excluded under the binary-settlement rule. An independent re-request of all **62** distinct underlying tickers found no status or result changes. The schedule and included-candidate universe are not a census of all Kalshi markets; college schedule coverage may be incomplete. T0, the rule hashes, and all four forecast seals matched. A recorded native ask is not a verified fill. See [results](results.json), [market verification](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze verification](freeze_verification.json). CURRENT 4 remains OPEN.

The assigned [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) already exists; it was not rerun or counted as new. It used **4,174** previously scored sides from **13** games on one date and **0** live-timed model probabilities. Sides and rungs are dependent.

The frozen [clock paper test](../live_clock_2026-11-29/PREREG.md) was scored in [round 125](../round_125/REPORT.md): **484,280** historical snapshot observations across **1,232** NBA games and **166** dates, with **0** synchronized asks. This round adds **0** replay observations. Its pooled clock-minus-ignore Brier difference is **−0.04876** and clipped log-loss difference **−0.13626**. These are exposed historical calibration differences, not held-out OOS or real-Kalshi comparisons.

The fixed replay scales the remaining mean with team clock without observing whether the player is on the floor. To assess sensitivity to playing time, this round compared each player's final minutes with their own average in positive-minute appearances strictly before the game date. The groups use final minutes and are unavailable at the snapshot; negative loss differences favor the clock estimate.

| Final minutes vs prior average | Existing observations / games | Hits | Mean final / prior minutes | Clock minus ignore Brier / log loss |
|---|---:|---:|---:|---:|
| At most half | 53,984 / 1,035 | 3,708 | 5.05 / 16.82 | −0.12019 / −0.36960 |
| More than half through 1.5 times | 367,656 / 1,231 | 211,972 | 23.98 / 24.17 | −0.04452 / −0.12319 |
| More than 1.5 times | 62,640 / 1,114 | 39,568 | 27.17 / 14.20 | −0.01214 / −0.01189 |

The apparent gain is largest among unusually short appearances and much smaller among unusually long appearances. This split does not identify injuries, establish why minutes changed, or measure a rule that could be used live. Means are observation-weighted; the same player-game-market appears at four snapshots and games overlap between groups. The original replay excludes players who never appeared and unreconciled player-market records. It uses saved historical PBP prefixes and regulation time as a possession proxy, without reliable on-floor state, authenticated receipt times, or an ask. The [audit](minutes_audit.py) and [results](minutes_audit.json) reproduce the pooled losses; an [independent date-batched history and streaming calculation](verify_minutes.py) matched group counts, minute averages and losses ([verification](minutes_verification.json)). No November 29 live ticket settlements were opened.

Next, check later qualifying binary settlements under the unchanged holdout without recounting sides. Evaluate the frozen clock method on authenticated pre-end player states paired with contemporaneous native live asks and later settlements before making a market claim. Paper only; no bets, orders, RFQs, spending, Firecrawl, live database writes, or production changes.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks, 53984 observations in the at-most-half-prior-minutes group, and 0 models or policies promoted; confidence: high
