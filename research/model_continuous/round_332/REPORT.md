The strongest counterargument is that these sides were repeatedly studied and the free-throw feed does not measure wall-clock review duration, so this cannot test the original long-stoppage hypothesis or establish an edge. Review-associated history is sparse and the probability adjustments are arbitrary. **Verdict: no basis for a model change; confidence is high in the verified arithmetic and low in generalizing the proxy.**

The [preregistration](PREREG.md) was committed as `dcf117669` before feature extraction and rescoring. It compares a player's earlier identified free throws immediately after a same-clock review or challenge with other earlier identified free throws. After the first free throw at a clock, subsequent throws are classified ordinary by the fixed operational rule. Neither category establishes interruption duration or foul context, and a recorded ask is not a verified fill. The additive control and the two opposite-signed interactions are fixed sensitivity probes, not fitted coefficients.

The source contained **84** previously studied ticket-associated NBA points sides. **54** passed the fixed attempt filters; **30** failed them. The resulting **54 newly calculated exposed comparisons on reused real-Kalshi sides** cover **36 ticker-identified games**, **10 dates**, **45 hits**, **33 YES** and **21 NO**. They are not newly sourced sides or held-out OOS. Of the 84 sides, **54** had at least one review-associated attempt and **83** had at least ten ordinary attempts. Within the selected sides, review-associated attempts ranged **1–5** and ordinary attempts **14–171**; the interaction was nonzero on **54** sides. These are repeated histories for potentially overlapping players and sides, not independent free throws.

| Forecast on the same sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.82059 | 0.13157 | 0.41829 |
| Recorded Kalshi ask | 0.79630 | 0.12208 | 0.40224 |
| Additive control | 0.81845 | 0.13328 | 0.42227 |
| Positive interaction | 0.81813 | 0.13334 | 0.42222 |
| Negative interaction | 0.81875 | 0.13322 | 0.42233 |

Lower is better. Paired differences and 95% whole-game bootstrap intervals:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | +0.009488 [−0.014741, +0.039187] | +0.016053 [−0.048307, +0.089980] |
| Control minus ask | +0.011198 [−0.012944, +0.040928] | +0.020033 [−0.044752, +0.094261] |
| Positive minus ask | +0.011262 [−0.012861, +0.041021] | +0.019985 [−0.044804, +0.093985] |
| Negative minus ask | +0.011139 [−0.013111, +0.041088] | +0.020094 [−0.044805, +0.094848] |
| Positive minus control | +0.000064 [−0.000228, +0.000342] | −0.000049 [−0.000931, +0.000764] |
| Negative minus control | −0.000059 [−0.000335, +0.000231] | +0.000060 [−0.000748, +0.000941] |

All intervals cross zero. The **5,000** paired game-cluster draws do not account for date dependence, repeated research, selection, uncertain historical custody, fill availability or fees. The parser found **1,303 review or challenge records** in **467** unique named historical game files and **0** unparseable free-throw records under the stated parser; this does not prove feed completeness or authenticate a review's duration.

The [analysis](analyze.py), [row evidence](rows.jsonl), [all-side support](support.jsonl), [results and input hashes](results.json), and separately written [verifier](verify.py) preserve the work. The [verification](verification.json) reconstructed **84 source sides** and **54 scored sides**, checked **469 input hashes**, and independently reproduced history counts, probabilities, scores and intervals. It did not independently authenticate original settlements, feed completeness, receipt times, asks or fills.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d until new synchronized player states and timed asks: **0 newly scored timed live-ask comparisons**. The November 29 holdout remains blocked under later queue direction and was not reopened: **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6 waits during the protected-source offload and CURRENT 9 waits for the separately owned union ledger. CURRENT 13's next poll was not due when this diagnostic was selected; this round did not poll it or score prospective comparisons. Its next eligible poll is after **5:39:50 AM Pacific December 2**, subject to the 30-minute gate and other jobs' subsequent polls.

The new defensive-timeout hypothesis is appended to the queue, shared backlog and playbook. The backlog and playbook had unrelated uncommitted changes, so their additions remain uncommitted to avoid incorporating another job's work. Do not repeat this proxy as a test of the original duration claim. The original claim requires authenticated wall-clock review duration, shooter and foul context, prequote custody, and a separately frozen later cohort against timed, sized exact-side asks after fees. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred.

VERDICT_SUMMARY: DONE with 54 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 36 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
