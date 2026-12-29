The strongest counterargument is that two snapshots cannot tell whether displayed size fell because of trades, cancellations or hidden liquidity; they do not measure the original replenishment hypothesis. All sides are previously examined, correlated college markets from one date. **Verdict: this is no evidence of a usable edge or a reason to change the model. Confidence is high in the checked arithmetic and unknown for the original market mechanism.**

The [preregistration](PREREG.md) was committed as `9f748fff8` before computing the feature or scores. It measures displayed bid- and ask-size depletion at unchanged respective prices, conditional on increased reported market-wide volume. The additive control and both signs of the interaction with midpoint movement have fixed, arbitrary coefficients. Volume does not prove a trade at the quote, and the snapshots cannot identify event order, replenishment, actual execution or the model's issuance time. Prices are recorded Kalshi asks, not verified fills.

All **1,583** eligible, reused YES sides were scored across **50 games** on **1 date**, with **626 hits** and **0 exclusions**. There were **606** sides with reported volume growth, **118** with bid depletion, **121** with ask depletion, **211** with a nonzero net depletion feature and **65** with a nonzero interaction. The depletion counts overlap. These are **1,583 newly calculated exposed comparisons**, **0 newly sourced sides**, and **0 newly scored held-out OOS comparisons**. They are not 1,583 independent games.

| Forecast, same 1,583 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.41725 | 0.15473 | 0.46940 |
| Recorded ask | 0.43610 | 0.15347 | 0.46863 |
| Additive control | 0.41731 | 0.15449 | 0.46883 |
| Positive interaction | 0.41731 | 0.15450 | 0.46884 |
| Negative interaction | 0.41730 | 0.15449 | 0.46882 |

Lower scores are better. Paired 95% whole-game bootstrap intervals for the combined sample:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | +0.001253 [−0.012781, +0.013464] | +0.000768 [−0.038696, +0.034261] |
| Control minus ask | +0.001018 [−0.013074, +0.013284] | +0.000205 [−0.039438, +0.033714] |
| Positive minus ask | +0.001021 [−0.013072, +0.013289] | +0.000213 [−0.039434, +0.033721] |
| Negative minus ask | +0.001014 [−0.013079, +0.013279] | +0.000196 [−0.039443, +0.033707] |
| Positive minus control | +0.00000344 [+0.00000077, +0.00000665] | +0.00000844 [+0.00000165, +0.00001676] |
| Negative minus control | −0.00000344 [−0.00000665, −0.00000077] | −0.00000842 [−0.00001675, −0.00000164] |

The interaction has a tiny apparent difference from its arbitrary control, but neither sign demonstrates an advantage against the ask: all intervals versus the ask include zero. The **5,000** game-cluster draws condition on fixed predictions and omit same-date dependence, repeated research, feature selection, fees and execution uncertainty. For spreads, **724 sides across 50 games**, control minus ask was Brier **+0.00255 [−0.01090, +0.01712]** and log loss **+0.00655 [−0.02872, +0.04521]**. For totals, **859 sides across 49 games**, it was **−0.00027 [−0.02305, +0.01822]** and **−0.00515 [−0.07167, +0.04739]**. Both share the same single date. Full model and both sensitivity scores and intervals for each family are in [results.json](results.json).

The [analysis](analyze.py), [side evidence](rows.jsonl), [source hashes and results](results.json), and separately coded [verification](verify.py) preserve and reproduce the joins, features, predictions, scores and bootstrap intervals on all **1,583** sides. The [verification result](verification.json) inherits the earlier settlement validation; it does not independently authenticate settlements, update sequence, original forecast issuance, executable size or fills. The [segment scoreboard](../SEGMENT_SCOREBOARD.md) stays OPEN for these exposed diagnostics.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d pending new synchronized player states and timed asks: **0 newly scored timed live-ask comparisons**. CURRENT 4 remains blocked under the later queue instruction; it was not reopened, so there were **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6 waits for new grades: its grade file SHA-256 still matches round 310. CURRENT 9 waits for the separately owned union ledger. The CURRENT 13 poll was not due before the next allowed time, 6:24:15 AM Pacific December 2; **0 newly scored prospective comparisons**.

Do not promote either sensitivity. A useful test of recovery requires sequenced book and trade events, validated prequote forecast issuance, and a separately frozen later cohort with timed, sized exact-side asks and fees. A distinct, untested recovery lead is recorded in the [coaching note](COACH_AS_BLAINE.md), queue, shared backlog and playbook. The shared backlog and playbook already contained unrelated uncommitted changes; their additions are left uncommitted to avoid committing another job's work. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 1,583 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 50 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
