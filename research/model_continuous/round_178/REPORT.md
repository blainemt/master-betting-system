# Round 178 — remaining allowance in hypothetical NBA joints

The strongest counterargument is that the apparent improvement uses already-studied games, overlapping player rungs and no actual combo prices. Matching also excludes pairs using the final box and grade agreement. These results cannot establish a market edge or justify a production change. **Verdict: the exposed paper diagnostic is complete; do not promote. Confidence: high in the independently checked calculations and matched counts, low in generalizing the score difference, and unknown against an actual combo ask.**

The [preregistered](PREREG.md) candidate asks how much space remains for a player's other statistics under a PRA threshold. For each integer component value between two thresholds, it evaluates the empirical training distribution of the other components and averages those chances uniformly across the interval. That uniform assumption and the pooled distribution are unproven; the result is a heuristic, not a guaranteed coherent joint probability.

On November 23–25, the matched training set contained **459 triads, 821 distinct sides, 192 player-games and 22 games** across **3 dates**. There were **188 interval hits**, of which **33** were joint hits. The same-sample pooled conditional comparator is therefore **33/188 = 0.175532**. Training triads overlap, so these are not 188 independent player observations.

On November 27, the matched test set contained **230 hypothetical pairs, 449 distinct individual sides, 111 player-games and 11 games**, all on **1 date**. It had **107 interval hits** and **20 joint hits**. The pairs comprise **226 points/PRA, 3 assists/PRA and 1 rebounds/PRA**. Of all 718 source triads across training and test, **689 matched**, **28 had no unique box match**, and **1 had a box/grade mismatch**. A match required the same date, teams, inferred player identity and agreement with all three recorded grades. The box-to-grade selection uses outcomes and can bias this subset. Identity, historical forecast timing, settlement and contract/void compatibility were not independently authenticated.

| Hypothetical joint forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Independent product | 0.221382 | 0.090898 | 0.330965 |
| Original interval cap | 0.219561 | 0.090167 | 0.328676 |
| Matched-training pooled conditional | 0.064356 | 0.076185 | 0.270028 |
| Remaining allowance | 0.065175 | 0.074328 | 0.256187 |

Allowance minus pooled conditional was **−0.001857 Brier** and **−0.013841 log loss**; negative favors allowance on this exposed sample. Allowance minus the original cap was **−0.015839 Brier** and **−0.072490 log loss**. The test date was already exposed to earlier work, and there is no defensible date-cluster confidence interval from one date. Side asks do not establish a joint ask or fill.

The **449 exposed individual-side real-Kalshi comparisons** had **333 hits**. Recorded model p averaged **0.678081**, with Brier **0.192568** and log loss **0.568468**. The recorded same-side ask averaged **0.731715**, with Brier **0.181274** and log loss **0.541515**. Model minus ask was **+0.011294 Brier** and **+0.026953 log loss**, worse on both. These sides were previously studied, are a selected subset of the round 177 sides, and are not new independent evidence. The joint forecast does not change the individual probabilities.

The [analysis](analyze.py), [matched cohort](cohort.json), [results](results.json) and [independent rejoin and verifier](verify.py) preserve the calculations; its [checks](verification.json) passed. The verification establishes reconstruction and arithmetic, not historical custody or executability.

The November 29 holdout is marked BLOCKED in the current queue after repeated checks; it was not reopened. The printed reliability analysis was already written, and the frozen clock test was previously run on corrected unpriced historical snapshots: round 158 reports **16,572 snapshots across 40 games, 0 live asks**, and clock-minus-ignore Brier **−0.04708**, log loss **−0.11832**. Those are prior exposed unpriced results, not new live-ask comparisons or evidence of a market edge. No November 29 live-ticket settlements were opened for fitting or rule selection.

Next, test a fixed conditional distribution on fresh independently timed compatible forecasts and actual sized combo asks, with fees and game/date clustering. No model or policy was promoted; no bets, orders, RFQs, spending, Firecrawl calls or production changes were made.

VERDICT_SUMMARY: DONE with 449 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 230 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
