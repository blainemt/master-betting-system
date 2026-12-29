# Round 157 — holdout check and historical shot reconciliation

The strongest counterargument is that this round produced no new comparison against a real Kalshi ask. The clock diagnostic uses the same provider's present-day archive and final box scores; a final match does not prove the event was available or ordered correctly during a game. It gives no evidence of a tradable edge.

**Verdict: WAITING for further eligible November 29 holdout settlements; 0 models or policies promoted. Confidence: high in the verified counts; unknown for a live-market edge.**

At 2:08 p.m. Pacific on November 30, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 new exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. Of 5,374 included candidate sides in the returned final-game schedules, 5,262 were already scored; the remaining 112 had finalized scalar results, excluded by the frozen binary-settlement rule. An independent second request checked all 62 underlying tickers and found no changes in status, result or settlement time. The frozen rule, production configuration and four forecast seals matched. This covers saved candidates and returned schedules, which may be incomplete; recorded asks do not establish fills. CURRENT 4 remains OPEN. See [results](results.json), [candidate partition](absence_verification.json), [independent market check](verification.json), [schedules](schedule_check.json), and [freeze check](freeze_verification.json).

The corrected [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already complete and was not repeated. The frozen [live-clock paper test](../live_clock_2026-11-29/PREREG.md) was previously scored in [round 125](../round_125/REPORT.md) on 484,280 exposed historical snapshots across 1,232 games and 166 dates, with 0 synchronized Kalshi asks. Those are unpriced historical calibration comparisons, not held-out Kalshi comparisons. This round added no replay probability scores.

I used the 40 historical games and shot matches fixed in [round 153](../round_153/REPORT.md) to measure one known defect in that replay. For each made shot, I replaced the description parser's value with the saved matching full ESPN record's `scoreValue`, then compared reconstructed final player stats against the same final boxes used in [round 151](../round_151/REPORT.md). This is a post-hoc final-reconciliation sensitivity, not a corrected live replay. The 4,803 made shots all had one usable structured match; 112 values changed. Every original reconciliation flag in the 4,177 player-game-market records matched round 151.

| Player-game-market records | Before: excluded | Excluded → included | Included → excluded | After: excluded |
|---|---:|---:|---:|---:|
| All 4,177 | 323 | 289 | 0 | 34 |
| Points: 846 | 103 | 97 | 0 | 6 |
| Rebounds: 846 | 8 | 0 | 0 | 8 |
| Assists: 845 | 4 | 0 | 0 | 4 |
| Made threes: 794 | 97 | 97 | 0 | 0 |
| Points + rebounds + assists: 846 | 111 | 95 | 0 | 16 |

These records overlap across markets and are not independent players or games. On this selected sample, structured shot values account for many final-box mismatches; other mismatches remain. The sample came from the same provider and was selected for earlier analysis, so the result cannot be generalized to the full replay or treated as independent confirmation. In particular, final reconciliation cannot validate in-game prefixes, archived timestamps or synchronized asks. No prediction formula was refit or rescored. The [script](structured_reconciliation.py), [record-level results](structured_rows.csv.gz), [summary](structured_reconciliation.json), and independent [verification](structured_verification.json) preserve the calculation. The verifier independently summed per-player shot corrections, checked box records and prior keys, and recalculated every transition.

Next, continue checking the unchanged holdout without recounting sides. For the clock test, obtain contemporaneous player-state receipts with synchronized native asks and resolve event order and shot values before measuring a market edge; do not use a final-box match as evidence of live availability. No November 29 live-ticket settlements were opened for the diagnostic. No production change, certification, bet, order, RFQ, spending, Firecrawl use, or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 289 of 323 excluded player-game-market records restored to final-box reconciliation in 40 sampled historical games, and 0 models or policies promoted; confidence: high
