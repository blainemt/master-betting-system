# Round 129 — partial holdout settlement and clock replay sensitivity

The strongest counterargument is that the 25 new sides come from one game, include 12 opposite-side ticker pairs, and were selected by which markets had finalized at the check. They are neither independent bets nor the complete game. The clock replay has no synchronized Kalshi asks and cannot establish an edge over the market.

**Verdict: the recorded model and frozen production rule both scored worse than the recorded ask on this small partial slice. Nothing was promoted. Confidence: high in the checked counts and arithmetic, low in generalizing the slice, and unknown for a live-clock edge.**

## Frozen November 29 holdout

At 8:03 p.m. Pacific, **25 newly finalized held-out OOS paper-side comparisons** from Clippers at Warriors met the [unchanged holdout protocol](../holdout_2026-11-29/PREREG.md). They are additional to the sides scored in prior rounds. This round scored **0 exposed real-Kalshi comparisons** and **0 ticket-associated comparisons**. The recorded native Kalshi asks are not fills.

| Frozen slice | Sides / games / dates | Hits | Mean model / R_prod / ask | Model minus ask Brier / log loss | R_prod minus ask Brier / log loss |
|---|---:|---:|---|---|---|
| Other NBA props, p < 0.95 | 25 / 1 / 1 | 12 | 0.48138 / 0.49340 / 0.49520 | +0.01145 / +0.01855 | +0.00066 / +0.00113 |
| NBA props p ≥ 0.95 | 0 / 0 / 0 | — | — | — | — |
| NHL player-points NO | 0 / 0 / 0 | — | — | — | — |
| NFL props p 0.80–0.90 | 0 / 0 / 0 | — | — | — | — |
| Other eligible sport/market slices | 0 / 0 / 0 | — | — | — | — |

Positive differences mean worse than the ask. Log loss clips probabilities to [0.001, 0.999]. Date- or game-clustered intervals cannot be estimated from one game and date. The 25 sides had 13 underlying market results NO and 12 YES; that describes this selected subset, not the full game.

The checked final games contained 4,622 included paper candidate sides; 4,448 were already scored. Of the 174 remaining sides, 25 qualified and 149 did not: 77 finalized scalar results, 32 active, and 40 determined but not finalized. All 98 distinct checked tickers were independently re-requested; no excluded status or result changed at that verification. The [schedule](schedule_check.json), [candidate partition](absence_verification.json), [results](results.json), and [independent verification](verification.json) record the scope and calculations. Candidate and schedule coverage are not a census of all Kalshi markets; college schedule coverage may be incomplete.

The original holdout commit, frozen engine/config hashes, and four forecast seals matched ([freeze verification](freeze_verification.json)). The candidate freeze observed the model probabilities at 10:59 a.m. Pacific after T0, and the native asks were observed before the 5:30 p.m. start. The underlying NBA forecast was generated at 6:29 p.m. Pacific on November 28, before T0: it meets the written observation-time rule but was not newly generated after T0. CURRENT 4 remains OPEN for subsequent eligible settlements. Do not recount these sides.

## Printed probability reliability and frozen live-clock paper test

The requested printed Model % reliability analysis was already completed and corrected today in the [reliability report](../reliability_2026-11-29/REPORT.md); it was not rerun or counted as new. It used 4,174 previously scored sides across 13 games on one date, with 0 live-timed model probabilities. The pooled 80–90% bucket hit 322/382, and the 95%+ bucket hit 22/41. Repeated correlated sides limit inference.

The [frozen clock paper test](../live_clock_2026-11-29/PREREG.md) was run in [round 125](../round_125/REPORT.md) and independently checked in [round 126](../round_126/REPORT.md). Its exposed historical replay covered 484,280 snapshot-side observations in 1,232 NBA games, with 0 synchronized live asks. Clock-aware minus clock-ignoring Brier was −0.04876, game-clustered 95% interval [−0.04992, −0.04759]; log loss was −0.13626 [−0.14026, −0.13201]. These are previously scored calibration observations, not new held-out Kalshi comparisons.

As an exploratory sensitivity check on those same rows, weighting each game equally gave clock-minus-ignore Brier −0.04835 and log loss −0.13544; clock-aware Brier was lower in 1,229 of 1,232 games and log loss lower in 1,205. Game sizes ranged from 200 to 564 replay rows. The [calculation](clock_game_weight.py) and [independent recomputation](clock_independent_verification.json) agree. This changes the weighting, not the evidence base: archived replay lacks authenticated receipt times, uses regulation time as a possession proxy, cannot model live on-floor state, and conditions on later box appearance and PBP reconciliation. Those biases and the lack of asks remain. **0 new scored live snapshots and 0 new timed live-ask comparisons** were added. No November 29 live ticket settlement was opened to fit or choose a rule.

Next, check remaining candidates as they finalize without recounting ticker-side pairs. Obtain authenticated pre-end player states with the required remaining possessions or plays and contemporaneously timestamped native live asks, then score the frozen clock rule on eligible sessions. Keep production and promotion gates unchanged. Paper only: no bets, orders, RFQs, spending, Firecrawl calls or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 25 new held-out OOS real-Kalshi paper-side comparisons across 1 game, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high.
