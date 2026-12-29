# Round 131 — holdout check and clock replay sensitivity

The strongest counterargument is that the clock result has no synchronized Kalshi asks and comes from a reconstructed, already-exposed archive. Removing already-decided states merely rescales its paired loss difference; it does not create new evidence that the model beats a market. The holdout check found no new qualifying binary sides in the checked final-game paper candidates.

**Verdict: WAITING for further eligible holdout settlements; the clock model has no demonstrated live-ask edge. No model or policy was promoted. Confidence: high in the checked counts and arithmetic, unknown whether the clock rule beats a live Kalshi ask.**

## Frozen November 29 holdout

At 8:10 p.m. Pacific, the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md) produced **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 new exposed real-Kalshi comparisons**, and **0 new ticket-associated comparisons**. The check used recorded native asks, not fills, and considered the included November 29 paper candidates from games marked final in the checked schedule. This is not a census of every market: schedule coverage can be incomplete and some games were still in progress.

Of 4,622 included candidate sides in the checked final games, 4,545 had already been scored. All 77 remaining sides had finalized scalar results, not the required binary YES/NO settlement, and were excluded. The 43 distinct tickers were independently requested again; none changed between the scoring and verification checks. All preregistered slices therefore have n=0 new sides and no new Brier or log-loss estimate. [Candidate partition](absence_verification.json), [results](results.json), [verification](verification.json), and [schedule](schedule_check.json) record the scope. The original preregistration, frozen production rule and four forecast seals matched their recorded hashes ([freeze check](freeze_verification.json)). CURRENT 4 remains OPEN; check later qualifying finalizations without recounting sides.

## Reliability and live clock

The requested printed Model % reliability report had already been written and corrected today ([report](../reliability_2026-11-29/REPORT.md)); it was not rerun or counted as new. It used 4,174 previously held-out sides in 13 games on one date, with 0 live-timed model probabilities. Pooled 80–90% hit 322/382; pooled 95%+ hit 22/41. These sides are correlated and cannot certify a rule.

The [frozen live-clock paper test](../live_clock_2026-11-29/PREREG.md) was previously scored in [round 125](../round_125/REPORT.md): 484,280 historical snapshot observations from 1,232 NBA games, with 0 synchronized Kalshi asks. The replay is exposed historical calibration, not held-out Kalshi evidence. Its source lacks authenticated historical receipt times, uses regulation time as a possession proxy, and conditions on later positive-minute appearances and final PBP/box reconciliation. It cannot establish an edge over a live ask.

This round examined the previously scored rows when the line was not yet reached. Of 484,280 observations, 157,820 already had current stat at or above the line; both probabilities were 1 and the two losses identical. Among the remaining **326,460 observations from 1,232 games**, 97,428 eventually hit. Clock-minus-ignore Brier was **−0.07234** (game-cluster bootstrap 95% interval **[−0.07404, −0.07077]**) and log loss **−0.20214** (**[−0.20806, −0.19639]**), with 2,000 game-cluster draws. At the game level, clock had lower total Brier loss in 1,229 games and higher loss in 3; for log loss the counts were 1,205 and 27. These game counts reuse the same modeled replay and do not remove the selection or timestamp limitations.

Because all excluded states have zero paired difference, the unresolved-only averages are the original pooled differences divided by the unresolved fraction: the larger magnitudes are mechanical, not a separate replication. The [diagnostic](clock_diagnostic.py), [results](clock_diagnostic.json), and independent [vectorized arithmetic check](clock_verification.json) make this explicit. This round added **0 newly scored live snapshots** and **0 new timed live-ask comparisons**. No November 29 live ticket settlement was opened to fit or select a rule.

Next, continue the frozen holdout as eligible binary settlements arrive. For the clock rule, obtain authenticated pre-end player states paired with contemporaneous native live asks and evaluate the unchanged rule on later eligible sessions. Keep production and promotion gates unchanged. Paper only: no bets, orders, RFQs, spending, Firecrawl or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high.
