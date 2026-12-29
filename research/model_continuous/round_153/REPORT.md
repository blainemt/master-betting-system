# Round 153 — holdout check and historical shot-value cross-check

The strongest counterargument is that this round produced no new real-Kalshi comparison. The historical shot check compares two representations of the same ESPN source, not independent shot records; neither the favorable clock replay nor the parser check proves a live-market edge.

**Verdict: WAITING for additional qualifying November 29 holdout settlements; no model or policy promoted. Confidence: high in the verified sample counts and same-source disagreement, unknown in any live Kalshi edge.**

At 11:01 a.m. Pacific on November 30, the unchanged [holdout](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. Of 5,374 included candidate sides in the returned final-game schedules, 5,262 were already scored and the remaining 112 had finalized scalar results, excluded under the frozen binary rule. A second request checked all 62 underlying tickers and found no status, result, or settlement-time changes. The frozen rule, engine/config hashes, and four forecast seals matched. This check covers saved candidates and returned schedules, not every market; schedule coverage may be incomplete. The recorded native asks are not verified fills. [Scoring results](results.json), [independent checks](verification.json), [candidate partition](absence_verification.json), [schedules](schedule_check.json), and [freeze checks](freeze_verification.json) contain the evidence. CURRENT 4 remains OPEN.

The [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already completed and corrected, so it was not rerun or counted as new evidence. The frozen [live-clock paper test](../live_clock_2026-11-29/PREREG.md), scored in [round 125](../round_125/REPORT.md), contains 484,280 exposed historical snapshots from 1,232 NBA games and 166 dates with **0 synchronized Kalshi asks**. Its clock-minus-ignore Brier difference was −0.04876 and clipped log-loss difference was −0.13626. These are unpriced historical calibration comparisons, not held-out OOS Kalshi comparisons. This round did not recompute those probabilities or add scored replay observations.

Round 152 found 2,719 made shots in the full historical replay universe where its description parser assigned two points but the saved scoreboard rose by three. To investigate, I retrieved the full, current public ESPN summaries for a fixed evenly spaced sample of 40 of the 1,232 games and matched the saved slim events on period, clock, exact text, and first athlete. All 40 retrievals succeeded. A single known example was inspected to identify the full-record schema before the sampling procedure was specified; its game is in the sample. The sample is therefore a deterministic diagnostic, not a blinded random validation.

| Check on the 40-game sample | Result |
|---|---:|
| Made-shot/free-throw events in the slim records | 4,803 |
| Unique matching full records | 4,803; 0 unmatched or nonunique |
| Round 152 score-jump candidates | 112 in 33 games |
| Candidates with full-record `scoreValue` = 3 | 112 of 112 |
| All matched events where description parser disagreed with `scoreValue` | 112 of 4,803 |
| Matched events with differing saved and current full scoreboard values | 0 |

The full records also marked all 112 candidates as three-point attempts. This corroborates the missing-three diagnosis for the sampled events. It does not prove that every one of the 2,719 full-universe candidates is correct, that the data were available in this form during the games, or that the final-box selection and other replay defects have been fixed. All 4,803 matched full records currently contain a wall-clock field, but a timestamp in a present-day archive does not establish a contemporaneous receipt or a matched live ask. Do not treat it as one.

The [cross-check script](shot_crosscheck.py), [minimal event rows](shot_crosscheck_rows.jsonl.gz), and [results with response fingerprints](shot_crosscheck.json) preserve the diagnostic. A separate verifier reconstructed all 4,803 slim records and re-requested 596 matched events across 5 fixed sample games ([verification](shot_verification.json), [script](verify_shots.py)). Next, use an independent historical shot source and evidence of actual contemporaneous state and native ask timing before relying on a corrected replay or claiming an edge; continue checking the unchanged holdout without recounting sides. No November 29 live-ticket settlements were opened, and no production change, certification, bet, order, RFQ, spending, Firecrawl use, or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks, 112 of 112 sampled candidate shots corroborated by the same source across 40 games, and 0 models or policies promoted; confidence: high
