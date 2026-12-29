The strongest counterargument is that all scored sides were already studied, and a same-clock substitution does not establish who entered, the active lineup, rebound intent, or a rebound opportunity. The interaction uses arbitrary coefficients and its intervals include zero. **Verdict: no demonstrated edge or basis for a model change; confidence is high in the independently reproduced arithmetic and unknown for the original coaching hypothesis.**

The [preregistration](PREREG.md) was committed as `204b58a93` before extracting features and rescoring. It compares an opponent defense's prior rate of same-clock substitutions before numbered final free throws with the player's prior missed-final-attempt rate. The additive control and opposite-signed interactions are fixed sensitivity probes, not fitted coefficients. They do not establish causal effects or test actual rebounder substitution. A recorded ask is not a verified fill.

Of **84** reused ticket-associated NBA points sides, **81** qualified across **39 ticker-identified games** and **11 dates**, with **68 hits**, **54 YES** and **27 NO**; **3** failed the fixed opportunity thresholds. These are **81 newly calculated exposed comparisons on reused real-Kalshi sides**, **0 newly sourced sides**, and **0 held-out OOS**. The opponent defensive opportunity count per included side ranged **216–310**, with **48–84** substitution-associated events. Player final-attempt counts ranged **10–97**, with **0–20** misses. The interaction was nonzero on **81** sides. The data are repeated histories, not independent opportunities or sides.

| Forecast on the same 81 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.82762 | 0.12312 | 0.39730 |
| Recorded Kalshi ask | 0.80667 | 0.12561 | 0.40793 |
| Additive control | 0.82914 | 0.12391 | 0.39867 |
| Positive interaction | 0.82912 | 0.12388 | 0.39846 |
| Negative interaction | 0.82915 | 0.12394 | 0.39888 |

Lower scores are better. Paired differences with 95% whole-game bootstrap intervals:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | −0.002493 [−0.015466, +0.014020] | −0.010634 [−0.047402, +0.033937] |
| Control minus ask | −0.001707 [−0.014951, +0.015053] | −0.009266 [−0.046872, +0.036015] |
| Positive minus ask | −0.001736 [−0.014959, +0.014901] | −0.009472 [−0.047298, +0.035631] |
| Negative minus ask | −0.001675 [−0.014865, +0.015076] | −0.009052 [−0.046418, +0.036378] |
| Positive minus control | −0.000029 [−0.000275, +0.000196] | −0.000206 [−0.000977, +0.000456] |
| Negative minus control | +0.000032 [−0.000194, +0.000276] | +0.000214 [−0.000449, +0.000987] |

All intervals cross zero. The **5,000** paired game-cluster draws omit date dependence, repeated research, selection, feed completeness, fees and execution uncertainty. Across **491 unique named historical game files**, the parser recognized **12,228** numbered final attempts and found **643** unparseable or unnumbered free-throw records. These are event records, not independent games, and missing attempts could bias both features. Historical dates alone do not establish that the sources were available before the quotes.

The [analysis](analyze.py), [rows](rows.jsonl), [all-side support](support.jsonl), [results and input hashes](results.json), and separately written [verifier](verify.py) preserve the calculation. The [verification](verification.json) reconstructed **84 source sides** and **81 scored sides**, checked **493 input hashes**, and independently reproduced historical counts, probabilities, scores and intervals. It did not independently authenticate original settlements, asks, fills, feed completeness or prequote custody.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock paper test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d pending new timed asks: **0 newly scored timed live-ask comparisons**. CURRENT 4 was already blocked under the later queue instruction and was not reopened, so there are **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6 waits during protected-source offload and CURRENT 9 for the separately owned union ledger. CURRENT 13 was not polled before its next permitted time of **6:24:15 AM Pacific December 2**; this round scored **0 prospective comparisons**.

Next, do not repeat this proxy as a test of the original claim. A useful test needs authenticated substitutions, actual lineups and rebound opportunities, coach continuity and prequote custody, followed by a separately frozen future cohort against timed, sized exact-side asks after fees. A new untested hypothesis is in the [coaching note](COACH_AS_BLAINE.md), queue and shared backlog. The backlog and playbook had unrelated uncommitted changes; their additions remain uncommitted to avoid incorporating another job's work. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. Nothing was promoted.

VERDICT_SUMMARY: DONE with 81 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
