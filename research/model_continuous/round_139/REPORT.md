# Round 139 — frozen holdout and live-clock paper test

The strongest counterargument is that the clock replay has no synchronized Kalshi asks or authenticated historical live receipt times. Its favorable pooled score cannot establish an edge over the market. The apparent improvement is also asymmetric: the clock estimate scores better on eventual misses and worse on eventual hits. These outcome groups are descriptive, not a way to select a betting rule.

**Verdict: WAITING for additional eligible holdout settlements; no model or policy promoted. Confidence: high in the checked counts and arithmetic, unknown for a live Kalshi edge.**

## Frozen November 29 holdout

At 10:51 p.m. Pacific, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) produced **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, **0 ticket-associated comparisons**, and **0 new timed live-ask comparisons**. Earlier eligible games have settled and were scored in earlier rounds; WAITING here means no *new* qualifying binary-settled sides in the checked candidate universe, not that no eligible game has ever settled.

The checked final-game schedules contain **5,374** included candidate sides, of which **5,262** were previously scored; the remaining **112** had finalized scalar results and were excluded by the binary-settlement rule. The **62** distinct remaining tickers were independently rechecked, with no status or result changes. This is the included paper-candidate universe in the returned schedules, not a census of Kalshi markets; college schedule coverage may be incomplete. Recorded native asks are prices, not verified fills. The original first-commit T0, rule hashes, and four forecast seals matched. See [results](results.json), [independent recheck](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze check](freeze_verification.json). CURRENT 4 remains OPEN for later eligible settlements.

The assigned [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already written today and was not rerun or counted as new. It describes **4,174** previously scored sides from **13** games on one date and **0** live-timed model probabilities. Opposite sides and multiple rungs are dependent.

## Frozen live-clock paper test

The [frozen test](../live_clock_2026-11-29/PREREG.md) was scored on a reconstructed historical replay in [round 125](../round_125/REPORT.md). This round decomposes its **484,280 previously scored observations**, across **1,232** NBA games and **166** dates, by their eventual outcomes. There are **0** synchronized asks and **0 newly scored replay observations**. Brier and clipped log-loss differences are clock-aware minus clock-ignoring; negative favors clock-aware. The intervals resample whole games 2,000 times and weight observations within each outcome.

| Eventual result | Observations / games | Mean clock / ignore probability | Brier difference [95% game-cluster interval] | Log-loss difference [95% game-cluster interval] |
|---|---:|---:|---:|---:|
| Miss | 229,032 / 1,232 | 0.17631 / 0.35865 | −0.12685 [−0.12878, −0.12493] | −0.37442 [−0.38096, −0.36757] |
| Hit | 255,248 / 1,232 | 0.85667 / 0.87453 | +0.02130 [+0.02040, +0.02226] | +0.07744 [+0.07369, +0.08144] |

Weighting those two components by their observed frequencies reproduces the pooled Brier difference **−0.04876** and log-loss difference **−0.13626**. Those hit and miss comparisons condition on the eventual result and cannot be used to identify future winners or losers. Each player-game-market is repeated across four clock states; game clustering addresses part of that dependence but not archive selection, PBP-to-box reconciliation or later positive-minute appearance. The replay uses regulation time as a possession proxy and lacks a reliable live on-floor state; it is exposed historical calibration, not a held-out Kalshi comparison. [Calculation](clock_decomposition.py), [results](clock_decomposition.json), and [independent arithmetic check](clock_verification.json) document the calculation. No November 29 live ticket settlements were opened for this test.

Next, check later qualifying binary settlements under the unchanged holdout without recounting sides. Evaluate the frozen clock method on authenticated pre-end player states paired with contemporaneous native live asks and subsequent settlements before drawing a market conclusion. Paper only; no bets, orders, RFQs, spending, Firecrawl, live database writes, or production changes.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks and clock-minus-ignore Brier −0.04876 and log loss −0.13626, and 0 models or policies promoted; confidence: high
