# Round 130 — partial holdout settlement and clock-replay selection

The strongest counterargument is that all 72 new sides come from one game, include 30 opposite-side ticker pairs, and were selected by which contracts finalized at this check. They are not independent bets or a complete game sample. The historical clock replay has no synchronized Kalshi asks and cannot establish a market edge.

**Verdict: the recorded model scored worse than the recorded ask on both metrics in this partial batch; the frozen production blend was slightly worse on Brier and slightly better on log loss. Nothing was promoted. Confidence: high in the checked counts and arithmetic, low in generalizing this batch, and unknown for a clock-aware edge over a live ask.**

## Frozen November 29 holdout

At 8:07 p.m. Pacific, **72 newly finalized held-out OOS paper-side comparisons** from Clippers at Warriors met the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). These are additional to the ticker-side pairs scored in earlier rounds. This round scored **0 exposed real-Kalshi comparisons** and **0 ticket-associated comparisons**. The recorded native Kalshi asks are not fills.

| Frozen slice | Sides / games / dates | Hits | Mean model / R_prod / ask | Model minus ask Brier / log loss | R_prod minus ask Brier / log loss |
|---|---:|---:|---|---|---|
| Other NBA props, p < 0.95 | 72 / 1 / 1 | 30 | 0.42749 / 0.43620 / 0.43750 | +0.00187 / +0.00189 | +0.00008 / −0.00022 |
| NBA props p ≥ 0.95 | 0 / 0 / 0 | — | — | — | — |
| NHL player-points NO | 0 / 0 / 0 | — | — | — | — |
| NFL props p 0.80–0.90 | 0 / 0 / 0 | — | — | — | — |
| Other eligible sport/market slices | 0 / 0 / 0 | — | — | — | — |

Positive differences mean worse than the ask; log loss clips probabilities to [0.001, 0.999]. Date- or game-clustered intervals cannot be estimated from one game and date. The 72 sides had 50 underlying market results NO and 22 YES; this is the selected batch, not the full game's distribution.

The checked final games contained 4,622 included paper candidate sides; 4,473 were already scored. Of the remaining 149, 72 qualified and 77 had finalized scalar results and were excluded. All 85 distinct checked tickers were independently re-requested; none of the excluded statuses or results changed at verification. The [schedule](schedule_check.json), [candidate partition](absence_verification.json), [results](results.json), and [independent verification](verification.json) record scope and arithmetic. Candidate and schedule coverage are not a census of all Kalshi markets; college schedule coverage may be incomplete.

The original holdout commit, frozen engine/config hashes and four forecast seals matched ([freeze check](freeze_verification.json)). The candidate freeze observed model probabilities at 10:59 a.m. Pacific after T0 and the native asks preceded the 5:30 p.m. start. The underlying NBA forecast was generated at 6:29 p.m. Pacific on November 28, before T0: it meets the written observation-time rule but was not newly generated after T0. CURRENT 4 remains OPEN for later eligible settlements; do not recount these sides.

## Reliability and frozen live-clock paper test

The requested printed Model % reliability study was already completed and corrected today in the [reliability report](../reliability_2026-11-29/REPORT.md); it was not rerun or counted as new. It used 4,174 previously scored sides from 13 games on one date, with 0 live-timed model probabilities. The pooled 80–90% bucket hit 322/382; the 95%+ bucket hit 22/41. Correlated sides limit interpretation.

The [frozen clock paper test](../live_clock_2026-11-29/PREREG.md) was run in [round 125](../round_125/REPORT.md) and checked in [round 126](../round_126/REPORT.md). Its exposed historical replay covered 484,280 snapshot observations in 1,232 NBA games with 0 synchronized live asks. Clock-aware minus clock-ignoring Brier was −0.04876 and log loss −0.13626. These are previously scored calibration observations, not new held-out Kalshi comparisons. The replay lacks authenticated historical receipt times, uses regulation time as a possession proxy, cannot model live on-floor state, and conditions on later positive-minute appearances and PBP reconciliation.

This round audited that reconciliation selection using the saved replay rows and its recorded exclusion counters ([code](clock_selection_audit.py), [results](clock_selection_audit.json)). Among 26,046 positive-minute player-games with at least five prior games in the replay's eligible games, final PBP versus box mismatches excluded 2,376 for points (9.12%), 2,356 for threes (9.05%) and 2,634 for PRA (10.11%); the corresponding counts were 199 for rebounds and 86 for assists. Zero-prior means were excluded separately. These are market-specific exclusions of potentially overlapping player-games, not evidence of their outcomes or a measured bias direction. Conditioning on a later match can distort apparent calibration. This check adds **0 new scored live snapshots and 0 new timed live-ask comparisons**. No November 29 live ticket settlement was opened to fit or choose a rule.

Next, check future qualifying finalizations without recounting ticker-side pairs. For the clock rule, obtain authenticated pre-end player states, required remaining possessions or plays, and contemporaneously timestamped native live asks; score the unchanged rule on eligible sessions. Keep production and promotion gates unchanged. Paper only: no bets, orders, RFQs, spending, Firecrawl calls or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 72 new held-out OOS real-Kalshi paper-side comparisons across 1 game, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high.
