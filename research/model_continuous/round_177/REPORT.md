# Round 177 — conditional contribution to a hypothetical joint

The strongest counterargument is that these outcomes were already studied, the pairs overlap, and there are no actual combo asks. The conditional forecast improved on the original cap, but a previously tested uniform-shrink forecast scored better on this same exposed sample. Neither result establishes a tradable edge. **Verdict: the paper diagnostic is complete; do not promote. Confidence: high in the reconstructed arithmetic, low in generalizing the one-date result, unknown against actual combo prices.**

The [preregistered](PREREG.md) calculation estimated the chance that PRA stays below the higher threshold given that the component lies between its two thresholds. On November 23–25, 34 of 197 interval hits were also joint hits, giving a pooled fraction of **0.172589**. These came from **474 overlapping triads**, **845 distinct recorded sides**, **22 games**, and **3 dates**. The fraction was multiplied by the recorded low-to-high component probability gap and capped by the original independent product. It is a heuristic, not a verified coherent bound.

On November 27, the test had **244 hypothetical pairs**, **472 distinct individual sides**, **116 player-games**, **11 games**, and **1 date**. There were 113 interval hits and 21 joint hits; 240 pairs were points/PRA, 3 assists/PRA, and 1 rebounds/PRA. The candidate changed all 244 probabilities relative to the original cap. Training and test had no component probability ordering, interval-grade or joint-implies-interval violations. Many pairs share players and rungs, so 244 is not an independent sample size.

| Hypothetical pair forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Independent product | 0.222347 | 0.092059 | 0.333150 |
| Original interval cap | 0.219665 | 0.090845 | 0.329631 |
| Round 176 fitted interval cap | 0.221255 | 0.091574 | 0.331732 |
| Conditional contribution | 0.062663 | 0.075586 | 0.268413 |

Conditional minus original cap was **−0.015259 Brier** and **−0.061217 log loss**. For post-hoc context, the independently reproduced round 175 uniform-shrink joint scored **0.074092 Brier** and **0.263660 log loss** on exactly these same 244 pairs. Conditional minus uniform was **+0.001494 Brier** and **+0.004754 log loss**. That comparator was added after the current test and is not independent confirmation. One date does not support a date-clustered confidence interval.

The **472 exposed individual-side real-Kalshi comparisons** had **348 hits**. Recorded model p averaged **0.677765** and had Brier **0.198616** and log loss **0.584386**; recorded same-side asks averaged **0.731547** with Brier **0.184054** and log loss **0.547852**. Model minus ask was **+0.014562 Brier** and **+0.036534 log loss**, worse on both. These are previously studied sides, not new independent evidence, and the joint-only candidate does not change them. Recorded asks are not fills, and individual asks cannot establish a combo price. Synchronized issuance, contract and void compatibility, and settlement custody were not independently authenticated.

The [analysis](analyze.py), [saved cohort](cohort.json), [results](results.json), and [independent reconstruction](verify.py) preserve the calculations. The [verifier](verification.json) rebuilt the cohort from the round 25 source, checked logical constraints and scores, independently checked the earlier interval fit, and reproduced the post-hoc uniform comparison. It does not establish historical custody.

The next useful test requires a newly frozen later cohort, independently timestamped compatible forecasts and native sized combo asks, final settlements, fees, and clustered uncertainty. Do not adopt the candidate. The reliability report already exists; the newer queue leaves the holdout blocked and assigns clock work to the Live-Game Model bot. No Nov 29 live-ticket outcomes were opened. There were no production changes, bets, orders, RFQs, or spending.

VERDICT_SUMMARY: DONE with 472 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 244 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
