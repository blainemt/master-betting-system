# Round 132 — holdout check and live-clock reliability

The strongest counterargument is that the clock replay has no synchronized Kalshi asks and no authenticated historical receipt times. Its apparent calibration improvement cannot establish an edge over a live price. Its rows are repeatedly sampled from the same games and were selected using later participation and box-score reconciliation. The frozen holdout check produced no new eligible binary settlements in the checked final-game paper candidates.

**Verdict: WAITING for further eligible holdout settlements. The clock-aware probability is closer to the pooled hit rate at each saved clock state in this exposed historical replay, but this does not certify a model or establish a market edge. No model or policy was promoted. Confidence: high in the checked counts and arithmetic, unknown for a live Kalshi edge.**

## Frozen November 29 holdout

At 8:13 p.m. Pacific, the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 new exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. The check covers included paper candidates from games marked final in the checked schedule, not a census of all markets or every potential capture. Recorded native asks are not fills. No ticket settlement was opened.

Of **4,622** included candidate sides in checked final games, **4,545** had been scored previously. All **77** remaining sides had finalized scalar results rather than binary YES/NO settlement and were excluded. All **43** distinct tickers were independently rechecked, with no change between checks. Thus all frozen slices have n=0 new sides and no new score estimates. The [candidate partition](absence_verification.json), [results](results.json), [independent verification](verification.json), and [schedule](schedule_check.json) give the scope. The original preregistration, frozen engine and config, and four forecast seals matched their recorded hashes ([freeze check](freeze_verification.json)). CURRENT 4 stays OPEN for later eligible settlements, without recounting earlier ticker-sides.

## Reliability and frozen live-clock paper test

The requested printed Model % reliability report was already completed and corrected today ([report](../reliability_2026-11-29/REPORT.md)); it was not rerun or counted as new work. It covers **4,174** previously held-out sides in **13** games on one date, with **0** live-timed model probabilities. Pooled 80–90% hit **322/382**; pooled 95%+ hit **22/41**. The sides are correlated and do not certify a rule.

The [frozen clock test](../live_clock_2026-11-29/PREREG.md) was scored in [round 125](../round_125/REPORT.md). That previously scored replay contains **484,280** historical snapshot observations from **1,232** NBA games, with **0** synchronized Kalshi asks. Its pooled clock-minus-ignore Brier was **−0.04876** and log loss **−0.13626**. These are exposed historical calibration observations, not new held-out Kalshi comparisons. The original replay lacks authenticated historical receipt times, uses regulation time as a possession proxy, cannot model live on-floor state, and conditions on later positive-minute appearances and PBP-to-box reconciliation.

This round reports pooled reliability at the four fixed clock states already in that replay. Each state contains the same **121,070** player-game-market combinations, **63,812** hits and **1,232** games; the hit rate is therefore the same in each row. Bias is mean predicted probability minus hit rate. The final column is clock bias minus ignore bias; intervals resample whole games **2,000** times. Negative values mean the clock estimate is lower, not automatically that it is better calibrated within every subgroup.

| State | Mean clock / ignore / hit | Clock bias / ignore bias | Paired bias difference [95% game bootstrap] |
|---|---|---|---|
| Q1 | 0.53658 / 0.56400 / 0.52707 | +0.00951 / +0.03693 | −0.02742 [−0.02853, −0.02629] |
| Q2 | 0.53793 / 0.61051 / 0.52707 | +0.01087 / +0.08345 | −0.07258 [−0.07395, −0.07121] |
| Q3 | 0.53199 / 0.66072 / 0.52707 | +0.00493 / +0.13366 | −0.12873 [−0.13054, −0.12698] |
| Q4, first event at or below 6:00 | 0.53313 / 0.68698 / 0.52707 | +0.00606 / +0.15992 | −0.15385 [−0.15574, −0.15193] |

Both estimates are above the pooled hit rate at every state, but the clock-aware means are closer. That can conceal offsetting subgroup errors; the intervals are for the difference in means, not for an improvement in absolute calibration, and do not account for replay selection or custody problems. The same combinations recur across states. This is a new summary of old rows, **0 newly scored live snapshots**, and **0 new timed live-ask comparisons**. [Code](clock_reliability.py), [results](clock_reliability.json), and [independent arithmetic check](clock_verification.json) document the calculation. No November 29 live ticket settlement was opened to fit or choose a rule.

Next, check later binary finalizations under the unchanged holdout and avoid recounting sides. For the clock rule, obtain authenticated pre-end player states with contemporaneously timed native live asks and later outcomes; test the unchanged rule on eligible sessions. Keep production and promotion gates unchanged. Paper only: no bets, orders, RFQs, spending, Firecrawl, or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
