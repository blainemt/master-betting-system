# Round 165 — holdout check and live-clock market splits

The strongest counterargument is that **there are no new comparisons against a real Kalshi price**. The clock results reuse selected, already-studied historical games without synchronized live asks. Better scores against a clock-ignoring estimate do not show that the clock-aware estimate beats the market or was available in real time.

**Verdict: WAITING for additional eligible November 29 holdout settlements and an authenticated live-ask clock comparison. No model or policy was promoted. Confidence: high in the checked counts and replay arithmetic; unknown whether the clock-aware estimate beats a live Kalshi ask.**

At 8:56 p.m. Pacific on November 30, the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons and 0 new exposed real-Kalshi comparisons**. Of 5,374 included candidate sides belonging to final games in the returned schedules, 5,262 had already been scored. The remaining 112 sides represented 62 distinct tickers with finalized scalar results, excluded by the frozen binary-settlement rule. A second public market request rechecked all 62 tickers and found no changes in status, result or settlement time. The original preregistration, production rule and configuration hashes and four forecast seals matched the freeze. This covers the included candidates and returned schedules, not every Kalshi market; a recorded native ask is not a fill. CURRENT 4 remains OPEN. The [results](results.json), [candidate partition](absence_verification.json), [independent recheck](verification.json), [schedules](schedule_check.json), and [freeze verification](freeze_verification.json) document the check.

The corrected [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) already existed for November 29; it was not rerun or counted as new.

For the [frozen clock paper test](../live_clock_2026-11-29/PREREG.md), I calculated its prescribed NBA market splits on the [round 158 corrected replay](../round_158/REPORT.md). These are **16,572 previously scored unpriced snapshots across 40 games**, with **0 live asks**. Each player-game-market record contributes four snapshots sharing one outcome, so the hits below are repeated snapshot outcomes, not independent bets. Negative differences favor the clock-aware estimate over the clock-ignoring estimate. Both are historical reconstructions; no new model was fitted.

| NBA historical market | Snapshots / records / games | Snapshot hits | Mean clock / ignore p | Clock minus ignore Brier [95% CI] | Clock minus ignore log loss [95% CI] |
|---|---:|---:|---:|---:|---:|
| Points 10+ | 3,360 / 840 / 40 | 1,664 | 0.4784 / 0.5453 | -0.04700 [-0.05738, -0.03684] | -0.11364 [-0.16211, -0.06587] |
| Rebounds 2+ | 3,352 / 838 / 40 | 2,628 | 0.7853 / 0.8804 | -0.03916 [-0.05065, -0.02756] | -0.11103 [-0.14680, -0.07490] |
| Assists 2+ | 3,364 / 841 / 40 | 1,896 | 0.5668 / 0.6860 | -0.04864 [-0.06063, -0.03720] | -0.11756 [-0.15257, -0.08189] |
| Threes 2+ | 3,176 / 794 / 40 | 1,144 | 0.3601 / 0.4819 | -0.04854 [-0.05665, -0.04052] | -0.11160 [-0.13447, -0.08849] |
| Points + rebounds + assists 15+ | 3,320 / 830 / 40 | 1,856 | 0.5379 / 0.5890 | -0.05216 [-0.06242, -0.04204] | -0.13763 [-0.18212, -0.09092] |

All five cells favor the clock estimate in this sample on both losses. Intervals are 95% percentile intervals from 10,000 joint game-cluster resamples, weighted by snapshots. They quantify game sampling only; selection on final participation and box-score reconciliation, uncertain historical event ordering and live information custody, and absent prices remain material limitations. These are exposed historical calibration diagnostics, **not held-out OOS or evidence of an edge over the ask**. The archived replay lacked an authenticated on-floor signal. No November 29 live-ticket settlements were opened for fitting or choosing a rule. The [calculation](clock_markets.py), [output](clock_markets.json), and [independent verifier](clock_verification.json) reproduce counts, point estimates and intervals to 1e-12.

Next, keep the frozen holdout open without recounting prior sides. The clock method needs synchronized player-state observations and native live asks, defensible pregame rates, and independently recorded outcomes before its market performance can be assessed. No production change, certification, bet, order, RFQ, spending, Firecrawl use or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 16572 previously scored unpriced historical snapshots across 40 games analyzed by market, and 0 models or policies promoted; confidence: high
