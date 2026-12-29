The strongest counterargument is that this is an already-exposed, one-month college sample using a market-derived forecast; prior crowd size is not arena fill, referee behavior, or proof of causation. The candidate also lost to the ask and the simpler fitted comparator on both scores. **Verdict: no promotion; confidence high in the checked arithmetic, low in any general crowd or betting effect.**

We tested the open Scout 18 idea only in part. For home teams in non-neutral games, the feature was the average attendance at up to their three preceding home games in the same venue and season, scaled per 10,000 spectators. We fitted a penalized signed coefficient with the logit of the Kalshi YES midpoint as an offset, then applied it to one home-favorite spread rung per game. The [preregistration](PREREG.md) was committed as `fd47c7a38` before this round computed the feature or opened the spread outcomes. It does not test arena capacity, fill percentage, fouls, or free throws. It does not explain why any effect might arise.

The fit used **396 earlier games** on **15 UTC dates**, with **180 YES wins**. The fitted attendance coefficient was **−0.205776** in log-odds per 10,000 spectators; the fitted intercept was **0.034864**. The coefficient is penalized and is not a causal estimate. A separately fitted intercept-only comparator had intercept **−0.073908**. Historical receipt times are unverified, and this season was already examined, so the chronological split is not an independent held-out test.

The later diagnostic has **178 exposed real-Kalshi comparisons**, each a distinct home spread YES contract and game, over **9 UTC dates**, with **82 YES wins**. The median prior-attendance feature was **2,551.33**. The values below are Brier and log loss, where lower is better:

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Crowd-size candidate | 0.459115 | 0.247089 | 0.687240 |
| Intercept-only midpoint offset | 0.455464 | 0.245908 | 0.685118 |
| Recorded midpoint | 0.473399 | 0.246146 | 0.685396 |
| Recorded YES ask | 0.478708 | 0.246299 | 0.685643 |

Candidate minus ask was **+0.000789 Brier** and **+0.001597 log loss**; candidate minus intercept-only was **+0.001180** and **+0.002121**, respectively. The preregistered date-cluster interval was omitted because the test has fewer than 10 dates. This is not evidence that the small differences persist. The ask is the last available pre-start hourly candle observation, not an authenticated fill; no fee-adjusted return is claimed. Neither the candidate nor the simple baseline is the live production model.

Selection retained **755 games** with matching pre-start home spread quotes; **1** lacked a target venue and **180** had no eligible earlier same-team, same-venue attendance, leaving **574** fit-plus-test games. In those rows native market settlement and the available game-score comparison disagreed **0** times. [Cohort](cohort.json), [analysis](analyze.py), [source hashes and results](results.json), and [independent checks](verification.json) retain the calculations. The verifier checked all 574 saved game/quote joins, prior dates and attendance values, and recomputed the scores. It did not independently reconstruct selection and exclusions or authenticate historical receipt times, contract rules, and execution.

There are **0 new held-out OOS comparisons** under the Nov 29 protocol and **0 new timed live-ask comparisons**. The queue's newer instruction leaves the repeatedly checked Nov 29 holdout blocked; the reliability report already exists and the live-clock test belongs to its designated bot. No Nov 29 live-ticket settlement was opened. Next, test the original fill-rate and officiating mechanism only when historical arena capacity, prior attendance and exact prequote provenance are authenticated, and evaluate a genuinely frozen later cohort against sized asks and fees. Do not deploy this proxy. No production model or policy was promoted; no bets, orders, RFQs, spending, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 178 exposed real-Kalshi comparisons across 178 games and 9 UTC dates, 396 earlier fit games, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
