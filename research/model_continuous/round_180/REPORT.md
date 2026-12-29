# Round 180 — component-dependent remaining PRA

The strongest counterargument is that these overlapping player rungs and outcomes were already studied, and there are no actual combo asks. The candidate's small improvement over the pooled joint forecast therefore does not establish a market edge. **Verdict: exposed paper diagnostic complete; do not promote. Confidence: high in the verified arithmetic, low in generalizing the comparison, unknown against actual combo prices.**

The [preregistered](PREREG.md) diagnostic asks whether conditioning the other two PRA components on the exact value of the measured component changes a hypothetical same-player joint forecast. It uses the prior round's intermediate-rung probability masses and caps the resulting joint probability at the independent product. The conditional distribution is shrunk toward the pooled training distribution with a fixed 10 pseudo-observations per value; this is a heuristic, not a demonstrated coherent joint model.

Training comprises **188 interval triads across 22 games and 3 dates**, November 23–25, including repeated player rungs. The test comprises **89 hypothetical pairs across 67 player-games, 11 games and 1 date**, November 27; **17 pairs hit**. There are **87 points/PRA and 2 assists/PRA pairs**. Of **995 pair-by-component-value contributions**, **133** had no training observation at the exact value and thus used the pooled fallback. These counts are not independent player observations. Previous matching used final-box/grade agreement to select the cohort, so the results are exposed and selection can bias them.

| Hypothetical joint forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Independent product | 0.281030 | 0.156529 | 0.489803 |
| Pooled remaining-stat distribution | 0.149840 | 0.157699 | 0.495105 |
| Component-dependent distribution | 0.148993 | 0.156195 | 0.490792 |

Component-dependent minus pooled was **−0.001503 Brier** and **−0.004314 log loss**; negative favors the candidate. Against the independent product, it was **−0.000334 Brier** and **+0.000988 log loss**: better on Brier, worse on log loss. One date cannot support a date-clustered confidence interval. The same joint rule does not have a recorded native combo ask, so neither comparison is against a market price.

The **290 distinct exposed individual-side real-Kalshi comparisons** used by these pairs include intermediate rungs and had **213 hits**. Recorded model p averaged **0.673703**; Brier was **0.193462** and log loss **0.569364**. Recorded same-side ask averaged **0.728586**; Brier was **0.183658** and log loss **0.546015**. Model minus ask was **+0.009804 Brier** and **+0.023349 log loss**, worse on both. These are the same previously studied selected sides as round 179, not 290 new independent observations; the recorded asks are not verified fills. Forecast timing, player identity, settlement and void compatibility have not been independently authenticated.

The [analysis](analyze.py), [cohort with contributions](cohort.json), [results](results.json) and [independent verifier](verify.py) preserve the calculation. The [verification](verification.json) checked source hashes, cohort and sides, independently reconstructed probabilities, counts and scores; it does not establish custody. The earlier reliability report already exists, the frozen live-clock test was previously scored with zero timed live asks, and the queue marks CURRENT 4 blocked after repeated checks; none was rerun. No November 29 live-ticket settlement was opened to fit or choose a rule.

Next, test a fixed candidate only on independently frozen, compatible forecasts and actual sized joint asks with fees and game/date clustering. No model or policy was promoted, and no production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made.

VERDICT_SUMMARY: DONE with 290 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 89 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
