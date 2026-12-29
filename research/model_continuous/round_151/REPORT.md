# Round 151 — holdout check and clock-replay selection

The strongest counterargument to the historical clock result is that its sample was selected using information from after the game, and it contains no synchronized Kalshi asks. The reconciliation filter excluded a group with substantially different pregame probabilities and eventual hit rates. The observed calibration improvement cannot establish either a live-market edge or performance on all players.

**Verdict: WAITING for additional qualifying holdout settlements; no model or policy promoted. Confidence: high in the checked counts and reconstruction; unknown for a live Kalshi edge.**

At 9:12 a.m. Pacific on November 30, the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) produced **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 new exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. Among 5,374 saved included candidate sides in the returned final-game schedules, 5,262 had already been scored; the remaining 112 had finalized scalar results, excluded by the frozen binary-settlement rule. An independent second public-market request rechecked all 62 underlying tickers and found no status, result, or settlement-time changes. The original rule freeze, production-rule hashes, and four forecast seals matched. This check covers the saved candidates and returned schedules, not every Kalshi market; schedule coverage may be incomplete. The recorded native asks are not verified fills. See [results](results.json), [independent verification](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze verification](freeze_verification.json). CURRENT 4 remains OPEN.

The requested [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already completed and corrected for November 29. It covers 4,174 previously scored sides across 13 games on one date, with 0 live-timed model probabilities. Opposite sides and repeated rungs are dependent. It was not rerun or counted as new evidence.

The frozen [clock paper test](../live_clock_2026-11-29/PREREG.md), scored in [round 125](../round_125/REPORT.md), used 484,280 exposed historical snapshot observations across 1,232 NBA games and 166 dates, with 0 synchronized asks. Clock-minus-ignore Brier was −0.04876 and clipped log loss was −0.13626. Those are unpriced historical calibration comparisons, not held-out OOS or Kalshi-price comparisons; this round adds 0 replay observations.

For the preregistered selection diagnostic, I reconstructed the same 1,232 historical games, counted each player-game-market once, and compared the final box result for records retained by the original market-specific PBP-versus-box reconciliation with those it excluded. All records had eventual positive minutes, at least five earlier games of history, and a positive prior mean. The threshold is a fixed YES floor, not a Kalshi market ask. Games overlap between groups and markets.

| Historical YES floor | Reconciled and included: hits / player-game-markets; mean pregame p | Reconciliation-excluded: hits / player-game-markets; mean pregame p |
|---|---|---|
| Points 10+ | 10,810 / 23,669 (45.67%); 44.04% | 1,923 / 2,376 (80.93%); 61.72% |
| Threes 2+ | 6,838 / 22,212 (30.79%); 32.56% | 1,893 / 2,354 (80.42%); 50.90% |
| Points + rebounds + assists 15+ | 12,041 / 23,412 (51.43%); 49.99% | 2,108 / 2,634 (80.03%); 63.88% |
| Rebounds 2+ | 19,718 / 25,842 (76.30%); 80.10% | 187 / 199 (93.97%); 86.74% |
| Assists 2+ | 14,405 / 25,935 (55.54%); 55.46% | 71 / 86 (82.56%); 64.11% |

The excluded and included groups differ in their pregame probability distributions as well as their observed outcomes. This is evidence that the filter changes the sample; it does not isolate the cause, measure the direction or size of bias in the clock-minus-ignore comparison, or show what the excluded live probabilities would have been. No live-ticket settlements were opened. A separate reconstruction of prior-date player histories, box hits, and PBP totals verified the reconciliation flag and probability for all **128,719** player-game-market records; all **121,070** included keys and hits also matched the saved Q1 replay ([analysis](reconciliation_selection.py), [groups](reconciliation_selection.json), [rows](reconciliation_rows.csv.gz), [independent verification](verify_reconciliation.py), [verification output](reconciliation_verification.json)). The PBP archive and box scores are present-day historical files, not authenticated live receipts.

Next, check later qualifying binary settlements without recounting sides. Test the frozen clock method on authenticated pre-end player states paired with contemporaneous native asks and subsequent settlements before claiming a market edge. Paper only; no production change, promotion, bets, orders, RFQs, spending, Firecrawl, or live database writes.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks, 7649 reconciliation-excluded historical player-game-market records among 128719 checked, and 0 models or policies promoted; confidence: high
