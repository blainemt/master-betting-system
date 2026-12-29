# Round 173 — unequal-threshold component bound

The strongest counterargument is that this is a previously studied, selected sample spanning only four dates, with no joint-market quotes. The improvement in a hypothetical joint score cannot show an edge over Kalshi or establish an executable trade. **Verdict: DONE as an exposed diagnostic; no promotion. Confidence: high in the independently checked counts and arithmetic, low in generalization and unknown for performance against joint asks.**

The [preregistered](PREREG.md) candidate uses a logical restriction on a same-player pair: if points, rebounds or assists are at least a higher threshold m, the player cannot simultaneously have PRA below m. When the lower component threshold k is below m, the joint probability of component ≥ k and PRA < m is therefore bounded by the difference between the component ≥ k and component ≥ m probabilities, assuming the marginal forecasts describe the same statistics and settlement rules. We capped the independent-product probability at that difference. This assumes the recorded marginal forecasts are coherent and does not prove that the cap is a calibrated joint model. The source already selected one side per ticker, so the needed opposite-side model probabilities and binary grades were obtained by complement; no opposite-side asks were invented.

The saved round 25 cohort produced **718 pair occurrences**, involving **1,317 distinct recorded-side legs, 313 player-games, 33 games and 4 dates**. There were **711 points**, **4 rebounds** and **3 assists** pair occurrences. The cap changed **75 of 718 pairs**; **0** bounds were negative. The joint hit was **55/718**. These are overlapping rungs and outcomes, not independent games.

| Hypothetical joint forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Independent product | 0.225038 | 0.089989 | 0.329905 |
| Capped product | 0.222434 | 0.088877 | 0.326555 |

Capped minus independent Brier was **−0.001112**, and log loss was **−0.003350**. Lower is better, but this was not compared to a real joint ask. The frozen protocol requires at least ten dates for date-cluster intervals, so no interval is reported.

On the **1,317 distinct original recorded sides**, the model mean probability was **0.682043**, recorded ask mean **0.729863**, and **967/1,317** sides hit. Model Brier was **0.194222** versus ask **0.185495**; model log loss was **0.573587** versus ask **0.551494**. Model minus ask was **+0.008727 Brier** and **+0.022093 log loss**: the model was worse on both. These are **1,317 exposed real-Kalshi individual-side comparisons**, not 718 joint-market comparisons or held-out evidence. Recorded asks, grades, exact simultaneous issuance, and historical settlement/void compatibility were not independently authenticated as executable prices or final settlements. The source's four dates are November 23, 24, 25 and 27; no November 29 live-ticket settlements were opened.

The [cohort](cohort.json), [results](results.json), source fingerprint and [independent reconstruction](verification.json) preserve the calculations. The checker rebuilt the triads from the original file using a separate join and independently reproduced the counts and scores.

The November 29 [reliability report](../reliability_2026-11-29/REPORT.md) already exists. The frozen [live-clock paper test](../live_clock_2026-11-29/PREREG.md) was previously run; the corrected [round 158 replay](../round_158/REPORT.md) used **16,572 exposed unpriced historical snapshots across 40 games and 0 live asks**. These are prior observations, not new comparisons this round. The repeatedly checked holdout is marked BLOCKED in the current queue and was not reopened; clock-model development is assigned to its own bot.

Next, if independently timed component forecasts, matching contract definitions and actual joint asks become available, freeze the bound before later games and test it with game- and date-level dependence and execution costs. The existing data do not justify a production change. No models or policies were promoted; no bets, orders, RFQs, spending or live-database writes were made.

VERDICT_SUMMARY: DONE with 1317 exposed real-Kalshi individual-side comparisons across 33 games and 4 dates, 718 hypothetical pairs with 75 changed by the cap, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
