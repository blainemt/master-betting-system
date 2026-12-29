The strongest counterargument is that these sides were already studied, and a timeout at the same game-clock time does not identify which team called it or what the shooter did during it. The interaction intervals cross zero. **Verdict: this diagnostic gives no basis for a model change. Confidence is high in the checked calculation and unknown for the original coaching hypothesis.**

The [preregistration](PREREG.md) was committed as `1f5dae421` before feature extraction and scoring. It specifies an exposed proxy: a player's prior free-throw make rate after a same-clock timeout compared with their other prior attempts. The fixed additive control and opposite-signed interaction sensitivities use arbitrary coefficients; no direction was fitted. This does not measure timeout ownership, wall-clock duration, foul context or causation.

Of **84** reused ticket-associated NBA player-points sides, **76** qualified across **38 games** and **11 dates**, with **64 hits**, **51 YES** and **25 NO**; **8** failed the fixed attempt thresholds. Each qualifying player's available prior history had **1–9** timeout-associated attempts and **14–173** ordinary attempts. The interaction was nonzero on **75** sides. These are newly calculated **exposed** comparisons, not newly sourced sides or held-out OOS. The recorded asks are not verified individual fills; fees and execution are not included.

| Forecast on the same 76 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.82500 | 0.11833 | 0.38047 |
| Recorded Kalshi ask | 0.80066 | 0.11361 | 0.37670 |
| Additive control | 0.82413 | 0.11902 | 0.38247 |
| Positive interaction | 0.82446 | 0.11918 | 0.38284 |
| Negative interaction | 0.82378 | 0.11887 | 0.38211 |

Lower scores are better. Paired differences use 95% game-cluster bootstrap intervals:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | +0.004713 [−0.013353, +0.026678] | +0.003764 [−0.044712, +0.058950] |
| Control minus ask | +0.005407 [−0.012861, +0.027458] | +0.005767 [−0.043716, +0.061491] |
| Positive minus ask | +0.005566 [−0.012607, +0.027545] | +0.006142 [−0.043108, +0.061528] |
| Negative minus ask | +0.005254 [−0.013026, +0.027635] | +0.005412 [−0.044263, +0.061176] |
| Positive minus control | +0.000159 [−0.000191, +0.000618] | +0.000375 [−0.000524, +0.001526] |
| Negative minus control | −0.000153 [−0.000612, +0.000200] | −0.000355 [−0.001497, +0.000547] |

The **5,000** paired whole-game draws do not account for date dependence, repeated research, selection, feed completeness or execution uncertainty. The parser found **5,584 timeout records** in **467** unique named historical game files and **0** unparseable free-throw records under the stated parser; that does not establish feed completeness. The [analysis](analyze.py), [rows](rows.jsonl), [all-side support](support.jsonl), [results and source hashes](results.json), and separately written [verifier](verify.py) preserve the calculation. The [verification](verification.json) reconstructed **84 source sides** and **76 scored sides**, checked **469 input hashes**, and reproduced historical counts, probabilities, scores and intervals. It did not independently authenticate original settlements, asks, fills, feed completeness or prequote custody.

The December 1 frozen-cohort [poll](poll.json) began at **5:54:14 AM Pacific December 2**. It found **0 newly eligible priced games** and **0 newly eligible unpriced games**; **3 away** and **2 home** identities failed the existing grader. The cumulative score was not rewritten. The [next poll](NOTES.md) is no earlier than **6:24:15 AM Pacific December 2**. There were **0 newly scored prospective comparisons** this round.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d until new synchronized player states and timed asks: **0 newly scored timed live-ask comparisons**. CURRENT 4 was already blocked by the later queue instruction following repeated waiting; it was not reopened. Thus there are **0 newly scored qualifying November 29 held-out OOS comparisons** this round. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6 waits during protected-source offload and CURRENT 9 waits for the separately owned union ledger.

Next, do not repeat this sparse proxy as a test of the original hypothesis. An actual test needs authenticated timeout ownership, free-throw sequences, shooter and foul context, coach continuity and prequote custody, with a separately frozen later cohort against timed, sized exact-side asks after costs. A new untested idea is recorded in the [coaching note](COACH_AS_BLAINE.md), queue and shared backlog. The backlog and playbook had unrelated uncommitted changes; their additions are left uncommitted to avoid committing another job's work. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. Nothing was promoted.

VERDICT_SUMMARY: DONE with 76 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 38 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
