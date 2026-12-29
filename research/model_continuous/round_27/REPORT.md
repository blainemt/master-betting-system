# Round 27 — marginal disagreement and same-player joint forecasts

The strongest counterargument is decisive: the test is one previously examined night, with repeated player rungs and no independently verified pregame forecast or quote custody. It cannot establish future skill or a betting edge. The fixed disagreement interaction worsened both joint scores on that night; uncertainty spans improvement and deterioration. **Verdict: DONE as an exposed paper diagnostic; confidence: high in the checked arithmetic and no-promotion decision, low in the future effect.**

The [preregistration](PREREG.md) was committed as `2bff0fe74` before this round's scoring. We reused round 25's saved NBA paper-trial player-prop legs and same-player, opposite-side hypothetical pairs, selected on recorded exact-side asks. These are not necessarily ticket legs. Models were fit to **8,678 pair occurrences across 22 ticker-identified games and 3 dates**, November 23–25; November 27 was the chronological test. The test data were already exposed to prior research, so this is a chronological split of exposed data, not a prospective or independently verified held-out test. All **20** ordered stat-pair categories in training covered the test; **0** test pairs had an unseen category. Both fixed L2 logistic fits converged. The challenger adds the product of the YES and NO model-minus-ask differences, while the baseline already includes those differences, the two model probabilities and stat-pair controls. Both signs were allowed. No hyperparameters were tuned.

The original cohort contains **5,156 distinct real-Kalshi model probability versus recorded ask versus binary grade comparisons across 33 ticker-identified games and 4 dates**, including **3,313 training-period legs** and **1,843 test-date legs**. These are real-Kalshi comparisons under the queue definition; **0** are independently verified held-out OOS comparisons. They are paper candidates, and different rungs from the same player and game are dependent. The source grader and recorded ask were not independently authenticated here; an ask is not proof of a fill.

| Legs | Wins / n | Mean model / ask | Model minus ask Brier [95% CI] | Model minus ask log loss [95% CI] |
|---|---:|---:|---:|---:|
| All four dates | 3,771 / 5,156 | 0.70400 / 0.74014 | +0.00423 [+0.00230, +0.00553] | +0.01152 [+0.00566, +0.01551] |
| Training dates | 2,396 / 3,313 | 0.70631 / 0.73923 | +0.00434 [+0.00013, +0.00613] | +0.01187 [−0.00087, +0.01734] |
| November 27 test | 1,375 / 1,843 | 0.69985 / 0.74179 | +0.00404 [−0.00263, +0.00977] | +0.01088 [−0.00468, +0.02407] |

Positive means the recorded model scored worse than the ask. The pooled and training intervals resample dates; the test interval resamples games because there is only one test date. Few clusters make these intervals fragile and the test interval cannot represent night-to-night uncertainty.

The test contains **4,842 hypothetical pair occurrences across 142 player-games and 11 games**; **2,502** pairs had both legs win. The mean baseline joint prediction was **0.48147**, challenger **0.48306**, and observed joint win rate **2,502/4,842 = 0.51673**. Pair occurrences reuse legs and are not independent trials. The individual asks are real recorded prices, but the pairs are hypothetical: products of individual asks are not executable combo prices.

| Joint score | Baseline | Challenger | Challenger minus baseline [95% game CI] |
|---|---:|---:|---:|
| Brier | 0.23560 | 0.23622 | +0.00062 [−0.00084, +0.00260] |
| Log loss | 0.66337 | 0.66488 | +0.00151 [−0.00164, +0.00590] |

These 10,000-draw game-cluster intervals do not capture shared night effects, fitting uncertainty, previous exposure, or uncertainty in the underlying recorded grades. The penalty can change baseline coefficients when the interaction is added, so the comparison describes this fixed fitting procedure rather than an isolated causal coefficient. It does not prove disagreement is irrelevant in other specifications.

[Results](results.json), [analysis](analyze.py), and [test pair predictions](test_pairs.json.gz) record the source hash, model coefficients, selection, scores and bootstrap. [Independent verification](verify.py) reconstructed every pair and feature, checked chronology, approximate penalized-objective gradients, predictions, score arithmetic and intervals; round 25's verifier independently rechecked source fingerprints and pair construction. These checks do not establish original timestamps, identity, settlement provenance or fills. The NBA prop scoreboard remains OPEN. **No model or policy was promoted; production and certification gates remain unchanged.** Next use another eligible queue item. A future independent test needs forecasts frozen before games, multiple untouched dates, correctly graded exact sides and actual combo quotes before any economic claim. The [coach note](COACH_AS_BLAINE.md) records a separate logical-constraint lead. No bets, orders, RFQs, spending, Firecrawl calls or live database writes occurred.

VERDICT_SUMMARY: DONE; 5,156 exposed real-Kalshi leg comparisons across 33 games and 4 dates, 4,842 chronological-test hypothetical pairs on 1 previously exposed date, 0 independently verified held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
