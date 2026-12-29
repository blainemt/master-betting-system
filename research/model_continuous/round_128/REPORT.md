# Round 128 — partial holdout settlement and clock evidence

The strongest counterargument is that the 37 new paper sides all come from one game, include 16 opposite-side ticker pairs, and were selected by which markets had finalized at the check. They are not independent bets or a complete game sample. The live-clock replay has no synchronized live asks and cannot establish a Kalshi edge.

**Verdict: the recorded model and frozen production rule both scored worse than the recorded Kalshi ask on this small partial slice. Nothing was promoted. Confidence: high in the checked counts and arithmetic, low in generalizing the slice, and unknown for a live-clock edge.**

## November 29 frozen holdout

At 8:00 p.m. Pacific, **37 newly finalized held-out OOS paper-side comparisons** from Clippers at Warriors met the [unchanged holdout protocol](../holdout_2026-11-29/PREREG.md). They are additional to sides scored in earlier rounds. This round scored **0 exposed real-Kalshi comparisons** and **0 ticket-associated comparisons**. The prices are recorded native Kalshi asks, not fills.

| Frozen slice | Sides / games / dates | Hits | Mean model / R_prod / ask | Model minus ask Brier / log loss | R_prod minus ask Brier / log loss |
|---|---:|---:|---|---|---|
| Other NBA props, p < 0.95 | 37 / 1 / 1 | 17 | 0.44156 / 0.45267 / 0.45432 | +0.00659 / +0.03425 | +0.00042 / +0.00253 |
| NBA props p ≥ 0.95 | 0 / 0 / 0 | — | — | — | — |
| NHL points NO | 0 / 0 / 0 | — | — | — | — |
| NFL props p 0.80–0.90 | 0 / 0 / 0 | — | — | — | — |
| Other eligible sport/market slices | 0 / 0 / 0 | — | — | — | — |

Positive differences mean worse than the ask. Log loss clips probabilities to [0.001, 0.999]. Date- or game-clustered intervals cannot be estimated from one game and date. The 37 sides had 21 underlying market results NO and 16 YES; this describes the selected subset, not the full game's outcome distribution.

The checked final games contained 4,622 included paper candidate sides; 4,411 were already scored. Of the 211 remaining sides, 37 qualified and 174 did not: 77 finalized scalar results, 85 active, and 12 determined but not finalized. All 119 distinct checked tickers were independently re-requested; no excluded status or result changed at that check. The [schedule](schedule_check.json), [candidate partition](absence_verification.json), [results](results.json), and [independent verification](verification.json) record the scope and arithmetic. Schedule and candidate coverage are not a census of all Kalshi markets; college schedule coverage may be incomplete.

The original holdout commit, frozen engine/config hashes, and four forecast seals matched ([freeze verification](freeze_verification.json)). The candidate freeze observed model probabilities at 10:59 a.m. Pacific after T0, and the native asks were observed before the 5:30 p.m. start. The underlying NBA forecast was generated at 6:29 p.m. Pacific on November 28, before T0: this meets the written observation-time rule but is not a newly generated post-T0 forecast. CURRENT 4 remains OPEN for subsequent eligible settlements. Do not recount these sides.

## Printed probability reliability and clock-aware paper test

The requested printed Model % reliability analysis was already completed and corrected today in the [reliability report](../reliability_2026-11-29/REPORT.md); it was not rerun or counted as new. It used 4,174 previously scored sides across 13 games on one date, with 0 live-timed model probabilities. The pooled 80–90% bucket hit 322/382, and the 95%+ bucket hit 22/41. Repeated correlated sides limit inference.

The [frozen clock paper test](../live_clock_2026-11-29/PREREG.md) was run in [round 125](../round_125/REPORT.md) and independently checked in [round 126](../round_126/REPORT.md). Its exposed historical replay covered 484,280 snapshot-side observations in 1,232 NBA games, with 0 synchronized live asks. Clock-aware minus clock-ignoring Brier was −0.04876, game-clustered 95% interval [−0.04992, −0.04759]; log loss was −0.13626 [−0.14026, −0.13201]. These are previously scored calibration observations, not new held-out Kalshi comparisons. The archived replay lacks authenticated historical receipt times, uses regulation time as a possession proxy, cannot model live on-floor state, and conditions on later box appearance and PBP reconciliation. Its intervals do not resolve those biases.

This round inspected the `nov29_live40plus` collector source without opening ticket receipts or settlements. Its ESPN batch timestamp is set before sequential network requests; its market writer does not add quote receipt times, and its candidate writer retains neither snapshot nor quote timestamps. The [source check](clock_source_check.json) therefore establishes no synchronized join in this scoped source: **0 new scored live snapshots and 0 new timed live-ask comparisons**. This is not proof that no suitable data exist elsewhere. No November 29 live ticket settlement was opened for fitting or rule choice.

Next, check remaining candidates as they finalize without recounting ticker-side pairs. Obtain authenticated pre-end player states, required remaining possessions or plays, and contemporaneously timestamped native live asks, then score the frozen clock rule on eligible sessions. Keep production and promotion gates unchanged. Paper only; no bets, orders, RFQs, spending, Firecrawl calls or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 37 new held-out OOS real-Kalshi paper-side comparisons across 1 game, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high.
