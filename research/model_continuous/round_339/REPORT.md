The strongest counterargument is that these games and Kalshi sides have already been studied repeatedly, and three periodic observations cannot prove what happened to the book between snapshots. **Verdict: this exposed sensitivity does not establish an edge or justify a model change. Confidence is high in the reproduced calculations and unknown for the underlying sequenced-book hypothesis.**

The [preregistration](PREREG.md) was committed as `27e6e4c05` before feature extraction and scoring. It examines whether an observed midpoint reversal interacts with displayed imbalance having the same sign in all three snapshots. The additive control includes midpoint movement, final imbalance and reversal; the two interaction signs use fixed, arbitrary coefficients. Neither coefficients nor signs were fitted. A quoted ask is not a verified fill; the snapshots do not establish continuous imbalance, quote update times or independent prequote model issuance.

The previously scored round 338 cohort supplied **1,580 reused YES sides across 50 games on 1 date**, with **624 hits**. This is **1,580 newly calculated exposed comparisons** and **0 newly sourced sides**. The upstream round 338 screen had excluded **3 of 1,583** earlier sides for fewer than three snapshots; this round did not rescreen or restore them. Of the 1,580 sides, **216** had an observed reversal, **743** had strictly same-sign imbalance at all three snapshots, and **68** had a nonzero interaction. These counts overlap, and repeated thresholds are not independent games.

| Forecast on the same sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.41682 | 0.15501 | 0.47015 |
| Recorded Kalshi ask | 0.43559 | 0.15375 | 0.46938 |
| Additive control | 0.41655 | 0.15477 | 0.46950 |
| Positive interaction | 0.41654 | 0.15477 | 0.46950 |
| Negative interaction | 0.41655 | 0.15477 | 0.46950 |

Lower scores are better. The table below gives paired differences and 95% whole-game bootstrap intervals from **5,000 draws**; negative means the first forecast scored better. These intervals omit date dependence, prior repeated research, original forecast custody, fees and execution uncertainty.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.001263 [−0.012058, +0.013221] | +0.000777 [−0.036829, +0.033811] |
| Control minus ask | +0.001024 [−0.012308, +0.012983] | +0.000127 [−0.037339, +0.032933] |
| Positive minus ask | +0.001022 [−0.012308, +0.012981] | +0.000124 [−0.037345, +0.032933] |
| Negative minus ask | +0.001025 [−0.012308, +0.012984] | +0.000130 [−0.037335, +0.032933] |
| Positive minus control | −0.00000121 [−0.00000408, +0.00000152] | −0.00000285 [−0.00000946, +0.00000372] |
| Negative minus control | +0.00000122 [−0.00000152, +0.00000410] | +0.00000287 [−0.00000371, +0.00000950] |

All combined-sample intervals include zero. The **724 spread sides across 50 games** have control-minus-ask Brier **+0.00275 [−0.01075, +0.01727]** and log loss **+0.00671 [−0.02946, +0.04593]**. The **856 total sides across 49 games** have control-minus-ask Brier **−0.00043 [−0.02190, +0.01784]** and log loss **−0.00544 [−0.06834, +0.04609]**. Both families share the same date. Full family scores, support and intervals are in [results.json](results.json).

The [analysis](analyze.py), [side evidence](rows.jsonl), [source hashes and results](results.json), and separately implemented [verifier](verify.py) reconstruct the features, scores and bootstrap intervals. The [verification](verification.json) checked **1,580 rows**, **3 source hashes** and **3 samples**. It inherits upstream settlement validation and does not independently authenticate historical receipt, quote execution or fill size.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. CURRENT 10d stops repeated [live-clock](../live_clock_2026-11-29/PREREG.md) checks pending new synchronized states and timed asks; **0 newly scored timed live-ask comparisons**. CURRENT 4 is blocked by the later queue instruction, so it was not reopened; **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or select a rule. CURRENT 6 waits for a new grade increment in the protected offload tree; CURRENT 9 waits for the independently owned union ledger. The CURRENT 13 next permitted poll was **6:54:27 AM Pacific December 2**; this round ended before it and scored **0 newly scored prospective comparisons**. These statements do not establish that no qualifying data could ever exist.

Next, the original quote-path hypothesis needs sequenced book events and authenticated prequote issuance, followed by a separately frozen, multi-date evaluation against timed, sized exact-side asks after fees. A distinct untested adjacent-threshold idea is in the [coaching note](COACH_AS_BLAINE.md), queue, backlog and playbook. The backlog and playbook already contained unrelated uncommitted edits, so their changes remain uncommitted. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 1,580 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 50 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
