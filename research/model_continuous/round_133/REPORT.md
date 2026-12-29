# Round 133 — holdout check and zero-stat clock diagnostic

The strongest counterargument is that the clock replay has no synchronized Kalshi asks or authenticated historical receipt times. Its apparent improvement is on selected, previously exposed observations and cannot show a live betting edge. The holdout check found no newly eligible binary settlements among the checked final-game paper candidates.

**Verdict: WAITING for additional qualifying holdout settlements. The clock-aware estimate has lower paired losses in the frozen zero-current-stat cell, but neither a market edge nor a production change is supported. No model or policy was promoted. Confidence: high in the checked counts and arithmetic, unknown whether the clock rule beats live Kalshi prices.**

## Frozen November 29 holdout

At 8:16 p.m. Pacific, the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. This checks included paper candidates from games marked final in the returned schedules, not every possible capture or market; some games were still in progress and college schedule coverage may be incomplete. Native recorded asks are not fills.

Of **4,622** included candidate sides in the checked final games, **4,545** had already been scored. All **77** remaining sides had finalized scalar results, not the binary YES/NO result required to score, and were excluded. The **43** distinct tickers were independently requested again and none changed between checks. Every frozen slice has n=0 new sides. The [candidate partition](absence_verification.json), [results](results.json), [verification](verification.json), and [schedule](schedule_check.json) record the scope. The first preregistration commit, frozen rule hashes and four forecast seals matched ([freeze check](freeze_verification.json)). CURRENT 4 remains OPEN for later eligible settlements; do not recount ticker-side pairs.

## Reliability and frozen live-clock paper test

The requested printed Model % reliability study was already completed and corrected today ([report](../reliability_2026-11-29/REPORT.md)); it was not rerun or counted as new. It covered **4,174** previously held-out sides from **13** games on one date, with **0** live-timed model probabilities. The pooled 80–90% bucket hit **322/382**; the 95%+ bucket hit **22/41**. Correlated sides limit interpretation.

The [frozen clock test](../live_clock_2026-11-29/PREREG.md) was scored in [round 125](../round_125/REPORT.md). Its previously scored replay contains **484,280** historical snapshots from **1,232** NBA games and **0** synchronized Kalshi asks. Pooled clock-minus-ignore Brier was **−0.04876**, and log loss **−0.13626**. These are exposed historical calibration observations, not held-out Kalshi comparisons. The replay lacks authenticated historical receipt times, uses regulation time as a possession proxy, cannot model live on-floor state, and conditions on later positive-minute appearance and PBP-to-box reconciliation.

This round summarizes the protocol's fixed Fox-style cell: current stat = 0 and clock-ignoring probability ≥ 0.80. The five market splits and their thresholds were fixed in round 125. Negative paired loss differences favor the clock estimate. Intervals resample whole games 2,000 times; repeated player-game observations across clock states remain correlated. Results are a new summary of old rows, not a new test of a live ask.

| Market | Snapshots / games | Hits | Mean clock / ignore | Clock − ignore Brier [95% game bootstrap] | Clock − ignore log loss [95% game bootstrap] |
|---|---:|---:|---|---|---|
| All | 16,507 / 1,224 | 8,022 | 0.60665 / 0.90065 | −0.19895 [−0.20761, −0.19003] | −0.68013 [−0.71072, −0.64974] |
| Points 10+ | 1,337 / 675 | 540 | 0.56079 / 0.92463 | −0.26905 [−0.29793, −0.23816] | −1.09046 [−1.20571, −0.97568] |
| Rebounds 2+ | 9,871 / 1,207 | 5,065 | 0.62120 / 0.90289 | −0.17970 [−0.19035, −0.16929] | −0.61675 [−0.65150, −0.58107] |
| Assists 2+ | 4,179 / 1,045 | 2,053 | 0.61618 / 0.89615 | −0.19646 [−0.21188, −0.18036] | −0.62473 [−0.67488, −0.57347] |
| Threes 2+ | 606 / 271 | 245 | 0.51794 / 0.83280 | −0.20160 [−0.24050, −0.15862] | −0.50998 [−0.60695, −0.40238] |
| Points + rebounds + assists 15+ | 514 / 325 | 119 | 0.47364 / 0.91198 | −0.40352 [−0.44099, −0.36102] | −1.48098 [−1.63356, −1.32953] |

The intervals cover game sampling variation in this replay, not selection, timing, or model misspecification. The large pooled difference is partly a consequence of conditioning on a high clock-ignoring probability after the player has accumulated nothing; it does not imply a similar advantage across live opportunities. There are **0 newly scored snapshots** and **0 new timed live-ask comparisons** this round. [Code](clock_cell.py), [results](clock_cell.json), and [independent arithmetic and bootstrap check](clock_verification.json) document the calculation. No November 29 live ticket settlement was opened to fit or choose a rule.

Next, check later eligible binary settlements under the unchanged holdout without recounting sides. For the clock rule, evaluate the unchanged method on authenticated pre-end player states paired with contemporaneous native live asks and later settlements. Keep production and promotion gates unchanged. Paper only: no bets, orders, RFQs, spending, Firecrawl, or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 16507 previously scored clock-cell observations across 1224 games with 0 asks and clock-minus-ignore Brier −0.19895 and log loss −0.68013, and 0 models or policies promoted; confidence: high
