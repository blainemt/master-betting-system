# Round 158 — holdout check and corrected live-clock replay

The strongest counterargument is that this round has **no new comparison with a real Kalshi ask**. The live-clock results below use already-seen, reconstructed historical plays, no synchronized ask and no proof that the present archive reproduces the information available during a game. Final-box reconciliation does not establish event ordering or live availability. The result cannot establish a tradable edge.

**Verdict: WAITING for further eligible November 29 holdout settlements. No model or policy promoted. Confidence: high in the checked counts and replay arithmetic; unknown whether the clock-aware method beats live Kalshi asks.**

At 3:08 p.m. Pacific on November 30, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 new exposed real-Kalshi comparisons** and **0 new timed live-ask comparisons**. Among 5,374 included candidate sides in the returned final-game schedules, 5,262 had already been scored. The other 112 sides, representing 62 distinct tickers, returned finalized scalar results and were excluded by the frozen binary-settlement rule. A second request checked all 62 tickers; none changed status, result or settlement time. The rule, production configuration and four forecast seals matched the freeze. This checks the saved candidates and returned schedules, not a guaranteed complete market census; an observed ask is not a fill. CURRENT 4 remains OPEN. See the [candidate partition](absence_verification.json), [results](results.json), [independent market check](verification.json), [schedules](schedule_check.json), and [freeze check](freeze_verification.json).

The corrected [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already written and was not repeated.

For the frozen [live-clock paper test](../live_clock_2026-11-29/PREREG.md), I reran the previously studied 40-game historical sample, substituting the saved, uniquely matched structured ESPN shot values into both the event prefixes and final-box reconciliation. All 4,803 made shots had a usable unique match. The original replay reproduced all 15,416 previously included sampled snapshots from round 125. On those same snapshots, **0 current-stat values changed**, so both probability scores and both loss differences stayed unchanged. The correction restored 289 player-game-market records, adding 1,156 snapshots; 34 records still failed reconciliation, and none moved from included to excluded. The four snapshots per record share an outcome, so they are not independent observations.

| Historical sample | Snapshots / games | Clock-aware minus clock-ignoring Brier | Clock-aware minus clock-ignoring log loss |
|---|---:|---:|---:|
| Original, paired included snapshots | 15,416 / 40 | -0.05024 | -0.13111 |
| Corrected, same paired snapshots | 15,416 / 40 | -0.05024 | -0.13111 |
| Corrected, all reconciled snapshots | 16,572 / 40 | -0.04708 | -0.11832 |

For the corrected all-reconciled sample, game-clustered 95% bootstrap intervals are [-0.05389, -0.03986] for the Brier difference and [-0.14518, -0.09008] for the log-loss difference. Negative values favor the clock-aware probability over the clock-ignoring probability in this retrospective calibration exercise. The changed aggregate is driven by including restored records, not changes to the paired snapshots. The sample is selected and exposed; the intervals do not repair missing live timestamps, same-source reconciliation, selection on final participation, or the lack of prices. **There were 0 live asks.** These are not held-out Kalshi comparisons, fill estimates, certification or a reason to alter live rankings.

The [replay](replay.py), [original](original_results.json) and [corrected](corrected_results.json) outputs, [snapshot rows](corrected_rows.csv.gz), and [independent verification](replay_verification.json) preserve the calculation. The verifier matched the original rows to round 125, independently recalculated probabilities and losses, and checked reconciliation transitions against round 157. Bootstrap draws resample games, not snapshots.

Next, continue the unchanged holdout check without recounting prior sides. For a market test, obtain player-state observations and native live asks with synchronized timestamps, and resolve event ordering before scoring. No November 29 live-ticket settlements were opened for fitting or choosing the rule. No production change, certification, bet, order, RFQ, spending, Firecrawl use or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 16572 corrected unpriced historical snapshots across 40 games including 1156 restored snapshots, and 0 models or policies promoted; confidence: high
