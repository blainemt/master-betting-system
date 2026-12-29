# Round 179 — intermediate-rung mass for a hypothetical joint

The strongest counterargument is that the apparent improvement over uniform allocation uses already-studied, overlapping player rungs on one date and no actual combo prices. It also scores worse than the independent product on both measures. This is not evidence of a market edge. **Verdict: exposed paper diagnostic complete; do not promote. Confidence: high in the independently checked calculations, low in generalizing the comparison, unknown against actual combo asks.**

The [preregistered](PREREG.md) test uses recorded intermediate component forecasts to distribute the probability mass between two thresholds. It then combines that mass with the empirical distribution of the other PRA components from November 23–25. This assumes that distribution applies at each component value; it is a heuristic, not a proven joint model. The training distribution contains **188 interval observations**, with repeated player rungs.

On November 27, **89 hypothetical pairs** had intermediate rungs and passed the fixed probability-ordering check; **141** of the round 178 matched test pairs had no intermediate rung, and **0** were excluded for nonmonotonic model probabilities. The included pairs cover **67 player-games, 11 games and 1 date**, with **17 joint hits**. There are **87 points/PRA and 2 assists/PRA pairs**. Their intermediate rungs occur **106 times**, comprising **84 distinct recorded sides**; pairs and rungs overlap. Matching to final boxes and existing grades was inherited from round 178, so the cohort was selected using outcomes and is not an independent sample.

| Hypothetical joint forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Independent product | 0.281030 | 0.156529 | 0.489803 |
| Uniform interval allocation | 0.133620 | 0.159013 | 0.503017 |
| Intermediate-rung allocation | 0.149840 | 0.157699 | 0.495105 |

Intermediate-rung minus uniform was **−0.001315 Brier** and **−0.007912 log loss**; intermediate-rung minus independent product was **+0.001169** and **+0.005302**, worse on both. These are paired scores on the selected, exposed sample. One date cannot support a date-clustered confidence interval. No native combo ask was available, so these scores do not compare any joint prediction with a market price or demonstrate an executable trade.

The **290 distinct exposed individual-side real-Kalshi comparisons**, including the intermediate rungs, had **213 hits**. Recorded model probability averaged **0.673703**, with Brier **0.193462** and log loss **0.569364**. Recorded same-side Kalshi ask averaged **0.728586**, with Brier **0.183658** and log loss **0.546015**. Model minus ask was **+0.009804 Brier** and **+0.023349 log loss**, worse on both. These are previously studied sides, not fresh independent evidence; recorded asks are not verified fills. Historical forecast timing, player identity, official settlement and void compatibility remain unverified.

The [analysis](analyze.py), [cohort](cohort.json), [results](results.json) and separate [verifier](verify.py) preserve the work. The [verification](verification.json) independently rejoined the eligible source rungs, checked selection and counts, and recomputed interpolation, probabilities and scores; it does not establish data custody. The prior reliability report already exists, the frozen live-clock test was previously scored with no timed live asks, and the queue keeps CURRENT 4 blocked after repeated checks. Neither was rerun. No November 29 live-ticket settlements were opened to choose a rule.

Next, test any joint forecast only on independently frozen compatible forecasts and actual sized joint asks with fees and game/date clustering. No model or policy was promoted; no production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made.

VERDICT_SUMMARY: DONE with 290 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 89 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
