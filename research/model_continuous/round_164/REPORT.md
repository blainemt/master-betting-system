# Round 164 — frozen holdout and live-clock reliability

The strongest counterargument is that **there are no new real-Kalshi price comparisons**. The clock results reuse a selected, already-studied historical sample with no synchronized live asks. They do not establish a market edge or show what was available during a live game.

**Verdict: WAITING for further eligible November 29 holdout settlements and an authenticated live-ask comparison. No model or policy was promoted. Confidence: high in the verified counts and replay arithmetic; unknown whether the clock-aware estimate beats a live Kalshi ask.**

At 8:11 p.m. Pacific on November 30, the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons and 0 new exposed real-Kalshi comparisons**. Among 5,374 included paper candidate sides in final games returned by the checked schedules, 5,262 had already been scored. The other 112 sides represented 62 tickers with finalized scalar results, which the frozen binary rule excludes. A second public market request checked all 62 tickers and found no changes in status, result or settlement time. The original preregistration, production rule and configuration hashes, and four forecast seals matched the freeze. This covers the saved included candidates and returned schedules, not every Kalshi market; a recorded native ask is not a fill. CURRENT 4 remains OPEN. The [results](results.json), [candidate partition](absence_verification.json), [independent market recheck](verification.json), [schedules](schedule_check.json), and [freeze verification](freeze_verification.json) record the evidence.

The corrected [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already written for November 29, so I did not repeat it or count its observations as new.

For the [frozen clock paper test](../live_clock_2026-11-29/PREREG.md), I calculated the prescribed time-bucket and Fox-style reliability on the [round 158 corrected replay](../round_158/REPORT.md). It contains 16,572 previously scored snapshots, from 4,143 overlapping player-game-market records across 40 games; **0 snapshots have a live ask**. Each record has four snapshots and one shared final outcome. The clock calculation scales a prior-game Poisson mean by time remaining; the archived replay did not have an authenticated on-floor signal. The Q4 row is its last-six-minutes snapshot; there is no separate Q4 sample. The Fox-style cell overlaps the time buckets. Negative loss differences favor the clock-aware estimate over the clock-ignoring estimate.

| Historical cell | Snapshots / games | Hits | Mean clock p / ignore p | Clock minus ignore Brier [95% CI] | Clock minus ignore log loss [95% CI] |
|---|---:|---:|---:|---:|---:|
| Q1 | 4,143 / 40 | 2,297 | 0.5380 / 0.5622 | -0.02309 [-0.02897, -0.01710] | -0.06424 [-0.08656, -0.04183] |
| Q2 | 4,143 / 40 | 2,297 | 0.5471 / 0.6141 | -0.03693 [-0.04367, -0.03031] | -0.08786 [-0.11700, -0.05880] |
| Q3 | 4,143 / 40 | 2,297 | 0.5495 / 0.6730 | -0.05338 [-0.06303, -0.04397] | -0.12106 [-0.15999, -0.08341] |
| Q4, last six minutes | 4,143 / 40 | 2,297 | 0.5560 / 0.7038 | -0.07492 [-0.08578, -0.06427] | -0.20014 [-0.23869, -0.16172] |
| Current stat 0 and ignore p ≥ 0.80 | 547 / 40 | 266 | 0.6106 / 0.9039 | -0.19722 [-0.24715, -0.14278] | -0.66429 [-0.82783, -0.48982] |

The clock-aware estimate scored better in all five retrospective cells, but the apparent advantage is not an ask comparison. Intervals are 95% percentile intervals from 10,000 game-cluster resamples, weighted by snapshots. They address game sampling only: the replay is selected using final-box reconciliation and final participation, and archived event ordering and live information custody remain uncertain. The 40 games were previously selected and analyzed, so these cells are exposed diagnostics, not fresh held-out tests or certification. No November 29 live-ticket settlement was opened to fit or choose a rule. The [calculation](clock_reliability.py), [results](clock_reliability.json), and [independent verifier](clock_reliability_verification.json) preserve the source hash, counts, metrics and intervals; the verifier reproduced them within 1e-12.

Next, retain the frozen holdout and seek synchronized player-state observations and native live asks, together with defensible pregame rates and independently recorded settlements. Do not infer a quote time from a scan time or change live ranking on the unpriced replay. No production change, certification, bet, order, RFQ, spending, Firecrawl use or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 16572 previously scored unpriced historical snapshots across 40 games analyzed for reliability, and 0 models or policies promoted; confidence: high
