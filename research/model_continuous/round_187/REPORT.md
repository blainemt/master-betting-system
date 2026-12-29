The strongest counterargument is that the games and prices were already studied, and the familiarity proxy lost to the recorded ask on both scores. No target game was between same-conference teams, so this does not test the stated conference effect. **Verdict: do not promote. Confidence is high in the checked arithmetic; the general familiarity effect and market value are unknown.**

The [preregistered](PREREG.md) paper test asks whether prior meetings between the same teams change the association of home-crowd variability with home-spread outcomes. The proxy is whether the teams met in either of the two prior seasons; it does not measure returning players, coaching continuity or actual familiarity. The candidate adds its interaction with recent home-crowd variation to a midpoint-offset logistic model. The simpler comparator contains the same main effects without the interaction. Both were fitted only on the earlier portion of the already-exposed cohort. Neither is the production model.

The fit used **207 games across 13 UTC dates**, including **96 YES wins** and **71 games with a previous meeting**. The later sample had **162 exposed real-Kalshi home-spread YES comparisons across 162 games and 9 UTC dates**, with **77 YES wins** and **60 games with a previous meeting**. There were **0 target-identity exclusions** in either split. The archived conference metadata classifies all **369** targets as different-conference games, so the conference hypothesis remains unmeasured. The fitted interaction coefficient was **−0.053035** in the preregistered units; it is penalized and not a causal effect.

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Prior-meeting interaction | 0.471324 | 0.252683 | 0.698939 |
| Simpler comparator | 0.471353 | 0.252728 | 0.699031 |
| Recorded midpoint | 0.473673 | 0.246971 | 0.687165 |
| Recorded YES ask | 0.479012 | 0.246980 | 0.687111 |

Lower scores are better. Candidate minus comparator was **−0.00004489 Brier and −0.00009219 log loss**. Candidate minus ask was **+0.00570245 Brier and +0.01182773 log loss**, worse on both. Date-cluster intervals were omitted because the preregistration required at least 10 test dates. The ask is a pre-start hourly-candle observation, not a verified executable fill; no fee-adjusted return is claimed.

The [cohort](cohort.json), [archived game extract](games_snapshot.csv), [analysis](analyze.py), [results](results.json) and [independent verification](verification.json) preserve the calculations. The verifier checked all 369 target joins, earlier-meeting lists, source rows, prior-crowd dates, fit gradients, test probabilities and scores. It did not independently reconstruct the original cohort selection, establish archive completeness or historical data receipt times, verify the exact contract rules, or prove execution. The archive and same-season outcome history may have been revised after the games.

The printed Model % [reliability report](../reliability_2026-11-29/REPORT.md) already exists. The previously completed [live-clock replay](../round_158/REPORT.md) has **16,572 previously scored unpriced snapshots across 40 games** and **0 timed live asks**; this round did not rescore them. The November 29 holdout is blocked in the current queue and was not reopened. No November 29 live-ticket settlements were opened to fit or choose a rule.

There were **0 new held-out OOS comparisons** and **0 new timed live-ask comparisons**. For the actual conference question, first obtain a cohort containing both conference and non-conference games with authenticated historical memberships and prior attendance, then freeze and score a later priced cohort. No model or policy was promoted; no production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes occurred.

VERDICT_SUMMARY: DONE with 162 exposed real-Kalshi comparisons across 162 games and 9 UTC dates, 207 earlier fit games, 0 same-conference games among 369 fit and test games, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
