The strongest counterargument is that all 84 sides were already studied, and the event feed does not establish lineup continuity, possession, coaching intent or reliable prequote custody. The coefficients are arbitrary. **Verdict: this diagnostic does not justify a market edge or a model change; confidence is high in the verified arithmetic and low in generalizing the proxy.**

The [preregistration](PREREG.md) was committed as `e81896cb1` before extracting challenge features or rescoring. It measures a team's prior same-clock substitutions after a team-identified challenge event and its opponent's prior quick made shots following opponents' challenge events. It does not split successful from unsuccessful reviews or establish that a substitution changed the active lineup. Challenge-associated team identity is not independently authenticated as the challenging team. An additive control and two opposite-signed interaction sensitivities make fixed, arbitrary adjustments to recorded model probabilities; they are not fitted models.

All **84 of 84** previously studied ticket-associated NBA player-points sides passed the filters: **39 ticker-identified games**, **11 dates**, **70 hits**, **57 YES** and **27 NO**. These are **84 newly calculated exposed sensitivity comparisons on reused real-Kalshi sides**, with **0 newly sourced sides**. They are not held-out OOS. Recorded asks are not verified individual fills. Across **491 unique named historical game files**, the parser collapsed **134** same-team, same-period, same-clock challenge records after the first and found **82** challenge records without a recognized team; this deduplication is operational and cannot prove that all collapsed records describe the same review.

The substitution feature ranged **0–0.33333**, with **6–22** challenge groups and **0–6** substitution responses per side. The subsequent-made-shot feature ranged **0–0.25000**, with **7–18** challenge groups and **0–3** subsequent makes per side. The interaction was nonzero for **52 of 84** sides. Historical dates alone do not prove the source was available before the quotes.

| Forecast on the same sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded Kalshi ask | 0.80179 | 0.12366 | 0.40345 |
| Additive control | 0.83359 | 0.12808 | 0.40802 |
| Positive interaction | 0.83402 | 0.12820 | 0.40828 |
| Negative interaction | 0.83316 | 0.12795 | 0.40776 |

Lower is better. Paired differences and 95% whole-game bootstrap intervals:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | +0.003602 [−0.012530, +0.024396] | +0.002969 [−0.039599, +0.055889] |
| Control minus ask | +0.004418 [−0.012082, +0.026076] | +0.004564 [−0.039808, +0.059154] |
| Positive minus ask | +0.004544 [−0.011994, +0.026314] | +0.004826 [−0.039776, +0.059973] |
| Negative minus ask | +0.004294 [−0.012202, +0.025850] | +0.004310 [−0.039931, +0.058610] |
| Positive minus control | +0.000126 [−0.000055, +0.000377] | +0.000263 [−0.000286, +0.000973] |
| Negative minus control | −0.000124 [−0.000377, +0.000059] | −0.000253 [−0.000964, +0.000295] |

All intervals cross zero. The **5,000** paired draws do not account for date dependence, repeated research, uncertain historical custody, fill availability or fees. Repeated sides within games are not independent evidence.

The [analysis](analyze.py), [row evidence](rows.jsonl), [support](support.jsonl), [results and input hashes](results.json), and separately written [verifier](verify.py) preserve the work. The [verification](verification.json) reconstructed **84 rows** over **780 unique game-team histories**, checked **493 input hashes**, and reproduced feature counts, duplicate and unidentified event totals, scores and intervals. It did not independently authenticate the original settlements, feed completeness, receipt times, asks or fills.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d pending new synchronized player states and timed asks: **0 newly scored timed live-ask comparisons**. The November 29 holdout remains blocked under later queue direction and was not reopened: **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6 waits during the protected-source offload, and CURRENT 9 waits for the separately owned union ledger. CURRENT 13 was not polled before its next permitted time, **5:39:50 AM Pacific December 2**, so this round produced **0 newly scored prospective comparisons**.

A new untested review-duration and free-throw hypothesis was appended to the queue, shared backlog and playbook. The backlog and playbook contained unrelated uncommitted changes and are left uncommitted to avoid incorporating another job's work. Do not repeat this proxy as a test of the original hypothesis. A useful test needs authenticated review outcomes, possessions, lineups, coaching continuity and prequote custody, and a separately frozen later cohort against timed, sized exact-side asks after fees. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred.

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
