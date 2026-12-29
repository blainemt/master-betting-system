# Round 154 — holdout check and live-clock timestamp audit

The strongest counterargument is that this round produced no new real-Kalshi comparison. The historical timestamp audit uses a present-day ESPN archive, not evidence of when the data arrived during a game, and it has no paired live Kalshi asks. It cannot establish that the clock-aware model beats the market.

**Verdict: WAITING for further qualifying November 29 holdout settlements; 0 models or policies promoted. Confidence: high in the checked counts; unknown for a live-market edge.**

At 11:53 a.m. Pacific on November 30, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) produced **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. Among the 5,374 included candidate sides in returned final-game schedules, 5,262 were already scored; all 112 remaining sides had finalized scalar results, which the frozen binary rule excludes. An independent re-request of the 62 underlying tickers found no subsequent changes. The frozen rule and configuration hashes, preregistration, and all four forecast seals matched. This check is limited to saved candidates and returned schedules, which might be incomplete; recorded asks do not prove fills. CURRENT 4 remains OPEN. The [results](results.json), [candidate partition](absence_verification.json), [independent recheck](verification.json), [schedules](schedule_check.json), and [freeze checks](freeze_verification.json) preserve the evidence.

The [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already completed and corrected, so it was not repeated. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) was scored in [round 125](../round_125/REPORT.md) on 484,280 previously exposed historical snapshots across 1,232 NBA games and 166 dates, with 0 synchronized asks. Its clock-minus-ignore Brier difference was −0.04876 and clipped log-loss difference was −0.13626. Those are unpriced historical calibration comparisons, not held-out Kalshi comparisons; this round added no replay scores. The replay also has known final-box selection and shot-parsing defects, so these numbers do not establish an edge.

For the assigned clock work, I checked full current ESPN play records for the same fixed 40-game sample used in round 153. One request timed out, leaving 39 games. For each available game, I matched the four actual replay snapshot markers to the full records using period, game clock, text and first participant, then compared archive wall-clock timestamps with full-record event order. All events were included, not just shots.

| Historical timestamp check | Result |
|---|---:|
| Full-record events with valid timestamps | 19,000 of 19,000 |
| Adjacent event pairs with valid timestamps | 18,961 |
| Adjacent pairs where the later-listed event has an earlier timestamp | 164, across all 39 games |
| Adjacent pairs sharing a timestamp | 2,345 |
| Replay snapshot markers uniquely matched with valid timestamps | 156 of 156; 0 unmatched or nonunique |
| Snapshots with a later-listed event at the same timestamp | 3 of 156, all Q4-last-six markers |
| Snapshots with a later-listed event at an earlier timestamp | 0 of 156 |

Thus the existence of a wall-clock field is insufficient to reconstruct an unambiguous event prefix by timestamp alone. The three tied snapshot timestamps each had one later-listed event at that timestamp. These results do not show whether the archived timestamp reflects live receipt, or whether any timed Kalshi ask was available. They also do not fix the replay's other defects or measure their effect on model accuracy. The [audit code](audit_timestamps.py), [minimal event records](timestamp_events.jsonl.gz), [snapshot matches](timestamp_snapshots.json), and [summary with response fingerprints](timestamp_audit.json) preserve the result. A separate [verification script](verify_timestamps.py) independently reconstructed the markers and counts and re-requested 2,423 event records in five sample games ([verification](timestamp_verification.json)).

Next, continue checking qualifying holdout settlements without recounting prior sides. For live-clock evaluation, require contemporaneously received state and synchronized native asks, and explicitly resolve event ordering and timestamps before scoring; do not treat retrospective archive timestamps as receipt proof. No November 29 live-ticket settlements were opened for this audit. No production change, certification, bet, order, RFQ, spending, Firecrawl use, or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks, 164 timestamp inversions among 18961 adjacent event pairs across 39 historical games, and 0 models or policies promoted; confidence: high
