# Round 342 — defensive-three-seconds and close-shot-label sensitivity

The strongest counterargument is that the feature's supposedly field-goal-attempt denominator is contaminated: the preregistered substring `shot` also matches `shot clock turnover`. Moreover, the selected sides were studied repeatedly, and player-point outcomes do not test the original team-total hypothesis. **Verdict: this test does not establish an edge; do not use or repeat this proxy. Confidence: high in the reproduced calculations and the identified label error; unknown about the original hypothesis.**

The [preregistration](PREREG.md) was committed as `d03df650f` before this feature was extracted or scored. It specified an earlier opponent defensive-three-seconds count per 100 opponent shot-labeled events, interacted with the earlier player-team share of those events labeled layup or dunk. It interpreted the recorded whistle team as defense and the labels as attempts; neither interpretation was independently authenticated. There is no possession, shot-location, lineup, current forecast issuance, historical receipt-time or fill proof. The recorded side-level Kalshi ticket asks are not verified fills. The fixed coefficients and two interaction signs are arbitrary sensitivities, not fitted parameters.

The [post-score label audit](label_audit.json) found **675** feed-labeled `shot clock turnover` events among **88,295** identified-team events matching the frozen filter across **491** unique historical game files. These are unique-file event counts, not the number of contaminated observations in each side's history. Other non-attempt labels have not been ruled out. The calculation was left as preregistered; a corrected denominator chosen after seeing outcomes would be a different, exposed analysis. The stated denominator in the preregistration is therefore incorrect, and the sensitivity does not measure the intended rate.

All **84** previously studied selected NBA player-points sides qualified, across **39 games** and **11 dates**; **70** hit. There were **57 YES** and **27 NO** sides, **0 newly sourced sides**, and **0 held-out OOS comparisons**. The opponent histories had **0–6** matching whistles and **1,687–1,896** identified shot-labeled events per side; the player-team histories had **406–729** layup/dunk-labeled events out of **1,501–1,892** shot-labeled events. **74** sides had at least one matching whistle. Histories overlap heavily. These are **84 newly calculated exposed comparisons** on reused real-Kalshi sides, not independent fresh games.

| Forecast on the same 84 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded Kalshi ask | 0.80179 | 0.12366 | 0.40345 |
| Additive control | 0.82841 | 0.12696 | 0.40562 |
| Positive sensitivity | 0.82854 | 0.12697 | 0.40570 |
| Negative sensitivity | 0.82827 | 0.12695 | 0.40554 |

Lower scores are better. Paired differences and 95% intervals use **5,000** whole-game bootstrap draws; negative favors the first forecast. They do not address same-date dependence, repeated selection, label error, timing, fees or execution.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.003602 [−0.012484, +0.023711] | +0.002969 [−0.040134, +0.052996] |
| Control minus ask | +0.003301 [−0.012501, +0.022963] | +0.002165 [−0.039784, +0.051200] |
| Positive minus ask | +0.003308 [−0.012483, +0.023006] | +0.002248 [−0.039616, +0.051330] |
| Negative minus ask | +0.003294 [−0.012502, +0.022917] | +0.002084 [−0.039968, +0.051102] |
| Positive minus control | +0.000007 [−0.000057, +0.000080] | +0.000083 [−0.000121, +0.000322] |
| Negative minus control | −0.000007 [−0.000079, +0.000058] | −0.000081 [−0.000319, +0.000123] |

All intervals cross zero. The [analysis](analyze.py), [support](support.jsonl), [side evidence](rows.jsonl), [results and hashes](results.json), and independently written [verifier](verify.py) retain the calculation. The [verification](verification.json) reconstructs all **84** sides, feature values and intervals, and checks **493** input hashes. It confirms reproduction of the frozen rule; it does not independently authenticate the source settlements, asks, fills, feed completeness or historical custody. The [scoreboard](../SEGMENT_SCOREBOARD.md) remains OPEN.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock paper test](../live_clock_2026-11-29/REPORT.md) was run previously; CURRENT 10d stops repeats until new timed asks exist. This round scored **0 timed live-ask comparisons**. The November 29 holdout is BLOCKED under the later queue instruction and was not re-audited; this round scored **0 qualifying November 29 held-out OOS comparisons**. CURRENT 6's grade hash matches round 310, CURRENT 9 waits for the separately owned union ledger, and CURRENT 13 was not due when this round selected work; its next permitted poll was **6:54:27 AM Pacific December 2**, and this round did not poll it. This round scored **0 new prospective comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, validate event types and whistle ownership before defining any new opportunity rate; the original hypothesis requires authenticated possessions, shot locations and prequote custody, followed by a separately frozen multi-date team-scoring cohort against timed, sized exact-side asks after fees. A distinct untested idea is in the [coaching note](COACH_AS_BLAINE.md), queue, shared backlog and [playbook claim](../../playbook/model_continuous_round_342.md). The backlog had unrelated uncommitted changes before this round, so the appended lead is left uncommitted rather than including another job's work. No bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
