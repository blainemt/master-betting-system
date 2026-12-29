# Round 137 — holdout check and clock-replay market uncertainty

The strongest counterargument is that the clock replay has **no synchronized Kalshi asks** and no authenticated pre-end live receipt times. Its favorable historical calibration cannot demonstrate a live betting edge. Its observations repeat players and games and are selected using later positive-minute appearance and final-stat reconciliation. The bootstrap does not cure these biases.

**Verdict: WAITING for additional qualifying holdout settlements. The existing clock replay favors the clock-aware estimate over the clock-ignoring estimate in each specified NBA market, but it is exposed historical calibration, not a held-out live-market comparison. Nothing was promoted. Confidence: high in the checked counts and calculations; unknown whether the clock estimate beats a live ask.**

## Frozen November 29 holdout

At 9:01 p.m. Pacific, the [frozen holdout protocol](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. The checked final games had 5,374 included paper candidate sides; 5,262 had already been scored in earlier rounds. All 112 remaining sides had finalized scalar results and were excluded under the binary-settlement rule. An independent recheck of all 62 distinct remaining tickers found no changed status or result. This is a check of included paper candidates in the returned schedules, not every Kalshi market; college schedule coverage may be incomplete. The rule hashes and four forecast seals matched. [Results](results.json), [independent verification](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze verification](freeze_verification.json) preserve the evidence. CURRENT 4 remains OPEN for later qualifying settlements; WAITING is not BLOCKED.

The requested [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) already existed today and was not rerun or counted as new. It covers 4,174 previously scored held-out sides across 13 games on one date, with 0 live-timed model probabilities; those sides are correlated.

## Frozen live-clock paper test

The [live-clock protocol](../live_clock_2026-11-29/PREREG.md) was previously scored in [round 125](../round_125/REPORT.md). This round computed game-clustered 95% bootstrap intervals for its five already specified NBA market splits, using 2,000 within-market game resamples and seed 137. Each row below reports clock-minus-ignore loss; negative favors the clock-aware estimate. The intervals are individual intervals, not simultaneous or corrected for multiple comparisons.

| YES market | Previously scored observations | Games | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|---:|---:|
| Points 10+ | 94,676 | 1,232 | −0.04581 [−0.04774, −0.04400] | −0.12936 [−0.13758, −0.12178] |
| Rebounds 2+ | 103,368 | 1,232 | −0.04993 [−0.05218, −0.04775] | −0.14350 [−0.15038, −0.13670] |
| Assists 2+ | 103,740 | 1,232 | −0.04718 [−0.04907, −0.04542] | −0.12309 [−0.12830, −0.11816] |
| Threes 2+ | 88,848 | 1,232 | −0.04678 [−0.04839, −0.04526] | −0.11720 [−0.12162, −0.11313] |
| Points + rebounds + assists 15+ | 93,648 | 1,232 | −0.05409 [−0.05602, −0.05212] | −0.16793 [−0.17578, −0.16029] |

These are **484,280 previously scored observations** across **1,232 games and 166 dates**, not new scores or independent wagers. The previously checked pooled clock-minus-ignore Brier was **−0.04876** and log loss **−0.13626**. There were **0 synchronized asks**, so model-minus-ask scores are unavailable. The replay uses regulation time as a possession proxy, cannot model on-floor state, and cannot authenticate original observation time; the intervals only resample games within this selected archive. No November 29 live ticket settlement was opened for this test. The [calculation](clock_markets.py), [results](clock_markets.json), and [independent verification](clock_verification.json) record the computations.

Next, check later qualifying binary settlements under the unchanged holdout and exclude previously scored sides. For a live-market conclusion, evaluate authenticated pre-end player states and contemporaneous native live asks with subsequent outcomes under the frozen protocol. Keep production and promotion gates unchanged. Paper only: no bets, orders, RFQs, spending, Firecrawl, or live database writes.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks and clock-minus-ignore Brier −0.04876 and log loss −0.13626, and 0 models or policies promoted; confidence: high
