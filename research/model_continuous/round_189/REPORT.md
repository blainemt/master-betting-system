The strongest counterargument is that these games and prices were already studied, and the proposed matchup feature does not observe actual shared possessions. It assumes returning players' minutes mix independently; it therefore cannot measure who actually faced whom. The candidate was worse than the recorded Kalshi ask on both scores. **Verdict: do not promote. Confidence: high in the checked arithmetic; the real matchup effect and market value are unknown.**

This [preregistered](PREREG.md) paper diagnostic used the existing CBB home-spread YES cohort. For each earlier head-to-head meeting, it multiplied the home and away fractions of each team's latest earlier-game minutes played by athletes who appeared in that meeting. This is a random-pair proxy, not a measured opponent-pair share. The midpoint-offset comparator includes a meeting indicator and the home-minus-away continuity difference from round 188; the candidate adds the product. Both were fitted on earlier games from the already exposed season, with fixed L2 regularization. Neither is the production model.

The fit used **207 games over 13 UTC dates**, with **96 YES wins** and **71 games with a prior meeting**. The test used **162 exposed real-Kalshi comparisons across 162 games and 9 UTC dates**, with **77 YES wins** and **60 games with a prior meeting**. Median product among games with a prior meeting was **0.01930** in the fit and **0.03498** in the test. The candidate's product coefficient was **−0.04006**; it is penalized and not a causal effect.

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Pair-continuity proxy | 0.467022 | 0.250490 | 0.694821 |
| Simpler continuity comparator | 0.467077 | 0.250523 | 0.694892 |
| Recorded midpoint | 0.473673 | 0.246971 | 0.687165 |
| Recorded YES ask | 0.479012 | 0.246980 | 0.687111 |

Lower scores are better. Candidate minus comparator was **−0.00003228 Brier and −0.00007126 log loss**; candidate minus ask was **+0.00351006 Brier and +0.00770940 log loss**. The preregistration required at least 10 test dates for date-cluster intervals, so none were calculated. These small differences have no reported uncertainty and the test does not establish improvement. The ask is an hourly-candle observation, not proof of an executable fill; no fee-adjusted return is claimed.

The [cohort](cohort.json), [analysis](analyze.py), [results and source hash](results.json), and [independent check](verify.py) preserve the calculations. The verifier checked all **369** source rows, reconstructing prior participant shares, fit gradients, predictions and scores. It did not reconstruct the original price selection, prove archive completeness or historical receipt times, establish actual opposing-player stints, verify exact contract rules, or prove execution. Archived participation may have been revised.

The printed Model % [reliability report](../reliability_2026-11-29/REPORT.md) and [live-clock paper test](../round_158/REPORT.md) were already completed and were not rerun. The November 29 holdout is blocked in the current queue and was not reopened. No November 29 live-ticket settlements were opened to fit or select a rule.

There were **0 new held-out OOS comparisons** and **0 new timed live-ask comparisons**. To test the actual idea, authenticate earlier opposing-player stints and pregame availability, freeze the model before a fresh cohort, and compare it with sized native asks and fees across enough dates to assess uncertainty. No model or policy was promoted; no production change, bet, order, RFQ, spending, Firecrawl call or live database write occurred.

VERDICT_SUMMARY: DONE with 162 exposed real-Kalshi comparisons across 162 games and 9 UTC dates, 207 earlier fit games, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
