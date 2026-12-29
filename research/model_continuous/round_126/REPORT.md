# Round 126 — 46 newly finalized holdout sides and a clock-replay check

The strongest counterargument to the apparent improvement is that all 46 new sides are from one game and only include markets already finalized at the cutoff. Eighteen ticker pairs are opposite sides of the same market. This is a selected, dependent slice; it cannot establish a durable edge or justify promotion. The clock-aware evidence is historical and has no synchronized live Kalshi asks.

**Verdict: the recorded model and frozen production rule each scored better than the recorded ask on this small new slice, but neither is certified. No model or policy was promoted. Confidence: high in the checked arithmetic and timing, low that this one-game result generalizes; unknown whether the clock model beats a live ask.**

## Frozen November 29 holdout

At 7:53 p.m. Pacific, 46 newly settled paper-side comparisons from Clippers at Warriors met the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). These are separate from the 88 sides of the same game scored in round 125. There were **0 newly scored exposed real-Kalshi comparisons**, **46 new held-out OOS paper-side comparisons**, and **0 ticket-associated comparisons independently scored**. The prices are recorded native Kalshi asks, not fills.

| Preregistered slice | Sides / games / dates | Hits | Mean model / R_prod / ask | Model minus ask Brier / log loss | R_prod minus ask Brier / log loss |
|---|---:|---:|---|---|---|
| Other NBA props, p < 0.95 | 46 / 1 / 1 | 20 | 0.41617 / 0.42631 / 0.42783 | −0.00730 / −0.02013 | −0.00132 / −0.00442 |
| NBA props p ≥ 0.95 | 0 / 0 / 0 | — | — | — | — |
| NHL points NO | 0 / 0 / 0 | — | — | — | — |
| NFL props p 0.80–0.90 | 0 / 0 / 0 | — | — | — | — |
| Other eligible sport/market slices | 0 / 0 / 0 | — | — | — | — |

Negative differences favor the model or rule; log loss clips probabilities to [0.001, 0.999]. One game and one date cannot support game- or date-clustered intervals. The 46 sides include 18 opposite-side ticker pairs; 38 sides have underlying market result NO and eight YES. Those outcome counts describe the selected subset, not all game markets.

The checked final games had 4,622 included candidate sides; 4,262 had already been scored. Of the remaining 360 sides, 46 qualified and 314 did not: 77 had finalized scalar results, 188 were active, and 49 were determined but not finalized. All 204 distinct tickers were independently rechecked; no excluded status or result changed at that check. The [schedule](schedule_check.json), [overlap partition](absence_verification.json), [results](results.json), and [independent verification](verification.json) show the scope and calculations. Schedule and candidate coverage are not a census of all Kalshi markets; college schedule coverage may be incomplete.

The holdout's original commit, frozen engine/config hashes, and four forecast seals matched ([freeze verification](freeze_verification.json)). The model probability was observed in the 10:59 a.m. PT candidate freeze after T0 and the ask before the 5:30 p.m. PT start. The underlying NBA forecast had been generated at 6:29 p.m. PT on November 28, before T0: this meets the written observation-time rule but is not a forecast newly generated after T0. CURRENT 4 remains OPEN for later eligible settlements; don't count these sides again.

## Reliability and clock-aware live probability

The requested printed-Model-% reliability analysis was already written today in the [corrected report](../reliability_2026-11-29/REPORT.md); it was not rerun or counted as new evidence. It used 4,174 previously scored sides from 13 games on one date and had 0 live-timed model probabilities. It found 322 hits out of 382 sides in the pooled 80–90% bucket and 22 hits out of 41 in the pooled 95%+ bucket. Those correlated sides do not establish an independent calibration sample.

The [frozen clock paper test](../live_clock_2026-11-29/PREREG.md) was already run in [round 125](../round_125/REPORT.md). That exposed historical replay had 484,280 snapshots across 1,232 NBA games, with 0 synchronized live asks; p_clock minus p_ignore Brier was −0.04876 and log loss −0.13626. This round did not count those previously scored snapshots again or locate a newly eligible timed snapshot-and-ask comparison. The replay reconstructed event prefixes from archived play-by-play, did not authenticate historical wall-clock receipt times, uses regulation time as a possession proxy, and conditions on final box reconciliation and eventual positive-minute appearances. It is calibration evidence, not a live Kalshi edge or held-out OOS.

This round independently recomputed both probability formulas and paired losses on all 484,280 saved rows, checked monotonic current counts and traced 300 sampled player-market snapshots across 272 games back to their archived event prefixes ([verification code](verify_clock.py), [results](clock_verification.json)). One source game's Q2 “End Period” marker showed 0.3 seconds remaining, affecting 89 Q2 snapshot rows; the replay used the recorded 24.005 minutes remaining. That exception and the lack of authenticated live timestamps limit interpretation; the check does not establish original live receipt times or independently prove all prefixes.

Next, recheck newly finalized qualifying paper candidates without recounting prior pairs. For the clock rule, obtain or find authenticated pre-end player snapshots paired with contemporaneous live asks, then score the frozen rule on subsequent sessions. Leave production and promotion gates unchanged. Paper only; no bets, orders, RFQs, spending, Firecrawl calls, or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 46 new held-out OOS real-Kalshi paper-side comparisons across 1 game, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high.
