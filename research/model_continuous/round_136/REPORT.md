# Round 136 — held-out paper sides and clock-replay audit

The strongest counterargument is that 686 sides come from only two games on one date, and 302 pairs are opposite sides of the same market. These are selected paper candidates, not independent bets, and the recorded asks do not establish fills. The clock replay has no synchronized live Kalshi asks and cannot establish a market edge.

**Verdict: the recorded model was worse than the recorded ask on both scores across these newly eligible sides. The clock replay's earlier arithmetic checks out, but it is not a live-market test. Nothing was promoted. Confidence: high in the checked counts and arithmetic, low in generalizing from these games, and unknown for a clock-aware edge over a live ask.**

## Frozen November 29 holdout

At 8:57 p.m. Pacific, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) yielded **686 new held-out OOS real-Kalshi paper-side comparisons**, from **2 games on 1 date**: 367 Minnesota at Sacramento NBA prop sides and 319 Las Vegas at Cleveland NFL sides. These are additional to earlier rounds. There were **0 exposed real-Kalshi comparisons**, **0 ticket-associated comparisons**, and **0 new timed live-ask comparisons** this round. The native same-side pregame ask is a recorded price, not a fill.

| Frozen slice | Sides / games | Hits | Mean model / R_prod / ask | Model minus ask Brier / log loss | R_prod minus ask Brier / log loss |
|---|---:|---:|---|---|---|
| NBA props p ≥ 0.95 | 2 / 1 | 2 | 0.96806 / 0.88500 / 0.88500 | −0.01218 / −0.08969 | 0 / 0 |
| Other NBA props | 365 / 1 | 164 | 0.45278 / 0.46447 / 0.46622 | +0.02367 / +0.05410 | +0.00135 / +0.00317 |
| NFL props p 0.80–0.90 | 26 / 1 | 23 | 0.84329 / 0.80615 / 0.80615 | −0.00176 / −0.00194 | 0 / 0 |
| Other NFL props | 220 / 1 | 84 | 0.39304 / 0.40641 / 0.40641 | +0.00980 / +0.02242 | 0 / 0 |
| NFL game lines | 73 / 1 | 33 | 0.49465 / 0.46438 / 0.46438 | +0.05204 / +0.13323 | 0 / 0 |
| All new sides | 686 / 2 | 306 | 0.45438 / 0.46002 / 0.46095 | +0.02117 / +0.04982 | +0.00072 / +0.00169 |

NHL points NO and other NHL props have **0** new sides. Positive differences favor the ask. Log loss clips probabilities to [0.001, 0.999]. One date cannot produce the preregistered date-cluster interval. R_prod equals the ask by construction for NFL and NBA p ≥ 0.95; that is arithmetic, not skill. No slice is certified.

The returned schedules contained **5,374** included paper sides in final games; **4,576** were already scored. Of the **798** remaining, 686 met the binary-settlement rule and **112** had finalized scalar results and were excluded. All **446** distinct new-candidate tickers were independently rechecked; no excluded result or status changed. This is not a census of all markets and college schedule coverage may be incomplete. [Results](results.json), [independent verification](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze check](freeze_verification.json) preserve the evidence.

The original rule, engine/config hashes and four forecast seals matched. The paper freeze observed model p at 10:59 a.m. Pacific after T0; native asks were recorded at about 10:58 a.m., before both starts. The underlying NBA and NFL forecasts were generated on November 28 before T0, then observed in the post-T0 freeze; this satisfies the written observation-time rule but is not a newly generated post-T0 forecast. CURRENT 4 stays OPEN for later eligible settlements; do not recount these sides.

## Printed reliability and frozen clock paper test

The requested [printed reliability report](../reliability_2026-11-29/REPORT.md) was already completed today and was not rerun or counted as new. It covers **4,174** previously scored sides from **13** games on one date, with **0** live-timed model probabilities; pooled 80–90% hit **322/382**, and 95%+ hit **22/41**. Sides are correlated.

The [frozen live-clock test](../live_clock_2026-11-29/PREREG.md) was scored in [round 125](../round_125/REPORT.md). This round independently recomputed pooled losses from its saved rows: **484,280** previously scored observations, **1,232** games, **166** dates, **0** synchronized asks, clock-minus-ignore Brier **−0.04876** and log loss **−0.13626**. These match the original results; the [audit code](verify_clock.py) and [output](clock_verification.json) record the calculation. There were **0 newly scored replay observations**. This is an exposed historical calibration replay, not a held-out live-ask comparison. It lacks authenticated receipt times, uses regulation time as a possession proxy, cannot model live on-floor state, and conditions on later positive-minute appearance and PBP-to-box reconciliation. No November 29 live ticket settlement was opened for the clock test.

Next, score only later qualifying binary settlements under the unchanged holdout, excluding all prior ticker-sides. Test the frozen clock method on authenticated pre-end player states paired with contemporaneous native live asks and later settlements before claiming a market advantage. Keep production and promotion gates unchanged. Paper only; no bets, orders, RFQs, spending, Firecrawl or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 686 new held-out OOS real-Kalshi paper-side comparisons across 2 games, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games with 0 asks and clock-minus-ignore Brier −0.04876 and log loss −0.13626, and 0 models or policies promoted; confidence: high
