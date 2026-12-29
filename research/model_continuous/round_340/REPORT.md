# Round 340 — adjacent-rung depth disagreement

The strongest counterargument is that all these games and Kalshi sides have been studied repeatedly, and sampled books do not reveal intervening trades or cancellations, authentic model issuance, or executable fills. **Verdict: this exposed sensitivity does not establish an edge or justify a model change. Confidence: high in the reproduced arithmetic; unknown for the original sequenced-book hypothesis.**

The [preregistration](PREREG.md) was committed as `0e2c8b269` before extracting this round's feature or scoring outcomes. It pairs adjacent saved thresholds on the same event and, for spreads, the same team. It tests the lower-rung YES side against its recorded native Kalshi ask and settlement; its higher neighbor supplies a feature, not a second scored side in that pair. The fixed additive control includes average observed midpoint movement, opposing displayed imbalances and inverse spacing; two fixed, arbitrary interaction signs are scored without fitting or selection. The observations do not prove that no unsaved rung existed between the two, that the books were synchronized beyond the stipulated 60-second limit, or that an ask could be filled.

From 1,580 previously validated sides, 136 event/team groups yielded 1,444 candidate adjacent pairs; 2 failed the run/time requirement. The remaining **1,442 newly calculated exposed comparisons** reuse existing sides across **49 games on 1 date**, with **615 hits**, and **0 newly sourced sides**. The two families share games: **635 spread sides across 49 games** and **807 total sides across 49 games**. Strikes were 1 to 5 points apart. Opposite-sign latest displayed imbalance appeared in **522** pairs, average observed midpoint movement was nonzero in **1,205**, and the full interaction was nonzero in **440**. These support counts overlap.

| Forecast on the same 1,442 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.44950 | 0.16589 | 0.49873 |
| Recorded Kalshi ask | 0.46545 | 0.16272 | 0.49198 |
| Additive control | 0.45186 | 0.16591 | 0.49872 |
| Positive interaction | 0.45186 | 0.16591 | 0.49872 |
| Negative interaction | 0.45186 | 0.16591 | 0.49873 |

Lower scores are better. Paired differences and 95% intervals below use 5,000 whole-game bootstrap draws; negative favors the first forecast. They do not account for one-date dependence, repeated research, forecast custody, fees or execution.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.003163 [−0.010567, +0.015118] | +0.006750 [−0.030869, +0.039578] |
| Control minus ask | +0.003186 [−0.010423, +0.015108] | +0.006743 [−0.030890, +0.039765] |
| Positive minus ask | +0.003183 [−0.010429, +0.015107] | +0.006739 [−0.030895, +0.039763] |
| Negative minus ask | +0.003190 [−0.010419, +0.015108] | +0.006747 [−0.030885, +0.039767] |
| Positive minus control | −0.00000347 [−0.00000747, +0.00000001] | −0.00000410 [−0.00001268, +0.00000394] |
| Negative minus control | +0.00000357 [+0.00000003, +0.00000765] | +0.00000429 [−0.00000378, +0.00001287] |

All comparisons against the ask have intervals spanning zero for both scores. The negative interaction's Brier interval barely excludes zero, but its effect is approximately four millionths, its log-loss interval crosses zero, and the sample is repeatedly exposed; it is not a deployable finding. Model-minus-ask for spreads is Brier **+0.00305 [−0.01124, +0.01834]**, log loss **+0.00855 [−0.02901, +0.04810]**; for totals it is **+0.00325 [−0.01811, +0.02104]** and **+0.00534 [−0.05678, +0.05517]**. Full family results are in [results.json](results.json).

The [analysis](analyze.py), [paired-side evidence](rows.jsonl), and separately implemented [verification](verify.py) reconstruct the grouping, features, scores and bootstrap intervals. The [verification output](verification.json) checks all **1,580 source sides**, **136 groups**, **1,442 scored pairs** and **2 excluded pairs**. It inherits source settlement and snapshot validation rather than independently authenticating execution or forecast issuance. The segment [scoreboard](../SEGMENT_SCOREBOARD.md) remains OPEN.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists and is not new work. The frozen [live-clock paper test](../live_clock_2026-11-29/PREREG.md) has been run; the [prior corrected replay](../round_166/REPORT.md) compared clock and ignore without timed live asks. CURRENT 10d stops repeating those checks until new timed asks exist, so this round scored **0 timed live-ask comparisons**. The November 29 holdout is now BLOCKED under the queue's later instruction; it was not re-audited and this round scored **0 qualifying November 29 held-out OOS comparisons**. CURRENT 6 awaits new grades; CURRENT 9 awaits the independently owned union ledger; CURRENT 13's next permitted poll is 6:54:27 AM Pacific December 2 and requires the CURRENT 16 new-final gate. This round ended before that poll and scored **0 new prospective comparisons**. These are round-specific counts, not claims that qualifying data can never exist.

Next, test the original claim only with authenticated sequenced book events and prequote forecasts on a separately frozen multi-date cohort against timed sized exact-side asks after fees. A distinct untested hypothesis is in the [coaching note](COACH_AS_BLAINE.md), queue, backlog and playbook. The backlog and playbook already had unrelated uncommitted changes, so their additions remain uncommitted to avoid including others' work. No November 29 live-ticket settlement was opened to fit or choose a rule. No bets, orders, RFQs, spending, Firecrawl calls, live database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 1,442 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 49 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
