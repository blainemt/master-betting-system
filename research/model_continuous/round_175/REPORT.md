# Round 175 — endpoint-preserving marginal transform

The strongest counterargument is that this is an already-studied, one-date sample with dependent player rungs and no actual joint asks. The endpoint candidate also remains worse than the recorded individual-side asks on both scores. Its tiny gain on hypothetical joint predictions is not evidence of an edge. **Verdict: diagnostic complete; do not promote. Confidence: high in the reproduced arithmetic, low in generalizing it, unknown against actual combo asks.**

The [preregistered](PREREG.md) comparison uses the round 173 component/PRA triads and the round 174 date split. On November 23–25, 845 distinct recorded-side legs from 22 games, appearing in 474 triads, fit one pooled logit slope of **1.072179**. The prior Brier-based uniform-shrink weight was **0.232928**. The endpoint candidate is `logistic(1.072179 * logit(p))`, with input clipped to [0.001, 0.999]; the unclipped formula approaches 0 and 1, but clipping means the implementation does not reach those exact limits. The positive slope preserves complement symmetry and ordering. It is a probability-space constraint, not proof of a correct threshold distribution. The slope fit used earlier dates, but both dates and outcomes had already been studied, so neither split is a genuine holdout.

The November 27 test has **472 distinct sides from 11 games and 116 player-games**, assembled into **244 hypothetical pairs**: 240 points/PRA, 3 assists/PRA and 1 rebounds/PRA. There were 21 pair hits and no component-threshold probability ordering violations. The endpoint forecast changed 244 of 244 pair forecasts relative to either comparator. Reused legs and rungs make these observations dependent.

| Hypothetical pair forecast | Mean p | Brier | Log loss |
|---|---:|---:|---:|
| Original capped product | 0.219665 | 0.090845 | 0.329631 |
| Uniform-shrunk capped product | 0.084571 | 0.074092 | 0.263660 |
| Endpoint-transform capped product | 0.217573 | 0.090694 | 0.327559 |

Endpoint minus original is **−0.000150 Brier and −0.002071 log loss**; endpoint minus uniform shrink is **+0.016602 and +0.063900**, worse. The uniform rule is the previous round's fixed heuristic, not a comparably optimized fit. Neither comparison uses a joint Kalshi quote, and no joint-market edge, ROI or fill can be inferred.

The same 472 individual sides had **348 hits** and recorded exact-side Kalshi asks. These are **472 exposed real-Kalshi side comparisons**, not held-out OOS or real-Kalshi joint comparisons.

| Individual-side probability | Mean p | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.677765 | 0.198616 | 0.584386 |
| Uniform shrink | 0.541406 | 0.229054 | 0.651003 |
| Endpoint transform | 0.687345 | 0.198614 | 0.584777 |
| Recorded side ask | 0.731547 | 0.184054 | 0.547852 |

Endpoint minus ask is **+0.014560 Brier and +0.036924 log loss**, worse on both. Endpoint minus recorded model is **−0.000002 Brier and +0.000391 log loss**: almost no Brier change and worse log loss. Quotes are recorded asks, not verified fills; forecast/quote timing, contract compatibility and settlements were not independently authenticated here. There is only one test date, so the preregistered minimum for a date-cluster confidence interval is not met.

The [analysis](analyze.py), [saved cohort](cohort.json), [results](results.json) and [verification](verification.json) are reproducible. The independent [verifier](verify.py) reconstructed the rows from the round 25 source and used a separate derivative-root fit to check the slope, counts, ordering and scores; it passed. This verifies the computation, not source custody. The previously completed reliability and live-clock work was not rerun; CURRENT 4 remains blocked per the newer queue instruction. No Nov 29 live-ticket settlements were opened.

Next, leave the transform out of production. Only an independently frozen later cohort with synchronized marginal forecasts, compatible settlement rules and actual combo asks could evaluate market value. There were **0 new held-out OOS comparisons**, **0 new timed live-ask comparisons**, and **0 models or policies promoted**. No bets, orders, RFQs or spending were made.

VERDICT_SUMMARY: DONE with 472 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 244 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
