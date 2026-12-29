# Round 176 — interval-mass joint diagnostic

The strongest counterargument is that the sample and outcomes were already studied, the joint forecasts have no actual combo asks, and the fitted candidate worsened both joint scores versus the existing cap. An improvement in interval prediction is not evidence of a tradable edge. **Verdict: diagnostic done; do not promote. Confidence: high in the independently checked arithmetic, low in generalizing this one-date result, unknown against actual combo prices.**

The [preregistered](PREREG.md) calculation fits a single multiplier to the probability gap between two player-stat thresholds, then uses the estimated interval mass to cap the probability of a hypothetical component-and-PRA pair. Training used 474 overlapping triads, 845 distinct recorded sides and 22 games over November 23–25. It fitted **1.112867** using interval Brier loss. Test was November 27: **244 pairs**, **472 distinct individual sides**, **116 player-games**, **11 games**, and **one date**. Pairs were 240 points/PRA, 3 assists/PRA and 1 rebounds/PRA. The test had 113 interval hits and 21 joint hits. No component-probability ordering, interval-grade or PRA logical violations were observed. Reused sides and players make pairs dependent.

| Hypothetical joint probability | Mean p | Brier | Log loss |
|---|---:|---:|---:|
| Product of component and PRA marginal probabilities | 0.222347 | 0.092059 | 0.333150 |
| Original interval cap | 0.219665 | 0.090845 | 0.329631 |
| Fitted interval cap | 0.221255 | 0.091574 | 0.331732 |

The fitted cap changed **23 of 244** joint probabilities. Relative to the original cap, it worsened Brier by **+0.000729** and log loss by **+0.002101**. The interval forecast itself improved: Brier fell from **0.230654** to **0.223811**, and log loss from **0.658831** to **0.643113**. Thus a better interval score did not translate into a better capped joint score in this exposed sample. The multiplier exceeds 1, so the fitted mass can exceed the original marginal gap; it is not guaranteed to be a valid probability bound.

The same **472 exposed individual-side real-Kalshi comparisons** had **348 hits**. Recorded model p averaged **0.677765**, with Brier **0.198616** and log loss **0.584386**; recorded same-side ask averaged **0.731547**, with Brier **0.184054** and log loss **0.547852**. Model minus ask was **+0.014562 Brier** and **+0.036534 log loss**, worse on both. These are the same sides studied in rounds 174–175, rescored here, not new independent evidence. The joint-only candidate does not change individual forecasts. Side asks are not joint asks or verified fills. Issuance timing, contract/void compatibility and settlements were not independently authenticated. One date cannot support the preregistered date-cluster interval.

The [analysis](analyze.py), [cohort](cohort.json), [results](results.json) and [independent verifier](verify.py) preserve the calculation. The verifier reconstructed triads from the round 25 source through a separate dataframe join and used a separate piecewise numerical optimization; its [checks](verification.json) passed. This checks arithmetic and source reconstruction, not historical custody. The previously completed reliability report and unpriced frozen live-clock replay were not repeated; the newer queue keeps CURRENT 4 blocked and assigns clock work to the Live-Game Model bot. No November 29 live-ticket settlements were opened.

Next, leave the candidate out of production. A credible market test would need a separately frozen later cohort, compatible contract rules, synchronized forecasts and actual sized combo asks with costs; none was established here. No models or policies were promoted, and no bets, orders, RFQs or spending occurred.

VERDICT_SUMMARY: DONE with 472 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 244 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
