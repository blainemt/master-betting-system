The strongest counterargument is that three periodically sampled quotes cannot establish the intervening book sequence, continuous price, trades, cancellations or executable liquidity. These same college games have already been studied repeatedly. **Verdict: the observed depth-recovery proxy gives no evidence of a usable edge or a reason to change the model. Confidence is high in the verified arithmetic and unknown for the underlying market mechanism.**

The [preregistration](PREREG.md) was committed as `7458c19ce` before the recovery feature and scores were calculated. It used the last three available pregame snapshots ending at the previously recorded quote. A same-price fall followed by a rise in displayed bid or ask size is only an observed proxy for recovery; the quotes are recorded Kalshi asks, not verified fills. The fixed coefficients in the additive control and the two opposite-signed interactions were arbitrary, with no fitting or sign selection.

Of **1,583** previously examined YES sides, **1,580** were eligible across **50 games** and **1 date**, with **624 hits**. Three had fewer than three available snapshots. There were **79** sides with observed bid-size recovery, **90** with ask-size recovery and **47** with a nonzero interaction; recovery counts may overlap. These are **1,580 newly calculated exposed comparisons on reused sides**, not new independent games or held-out OOS comparisons. There were **0 newly sourced sides**.

| Forecast on the same 1,580 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.41682 | 0.15501 | 0.47015 |
| Recorded ask | 0.43559 | 0.15375 | 0.46938 |
| Additive control | 0.41615 | 0.15507 | 0.47241 |
| Positive interaction | 0.41616 | 0.15507 | 0.47242 |
| Negative interaction | 0.41614 | 0.15507 | 0.47241 |

Lower scores are better. Paired differences use **5,000** whole-game bootstrap draws; intervals condition on the fixed predictions and do not account for same-date dependence, repeated research, model issuance custody, fees or execution.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.001263 [−0.012547, +0.013065] | +0.000777 [−0.038013, +0.033369] |
| Control minus ask | +0.001324 [−0.012512, +0.012999] | +0.003039 [−0.036774, +0.035815] |
| Positive minus ask | +0.001326 [−0.012512, +0.012999] | +0.003043 [−0.036765, +0.035822] |
| Negative minus ask | +0.001321 [−0.012512, +0.012998] | +0.003035 [−0.036782, +0.035815] |
| Positive minus control | +0.00000217 [−0.00000171, +0.00000676] | +0.00000443 [−0.00000514, +0.00001516] |
| Negative minus control | −0.00000212 [−0.00000665, +0.00000174] | −0.00000427 [−0.00001498, +0.00000531] |

The interaction is tiny in this fixed test and its intervals include zero. For **724 spread sides across 50 games**, control minus ask was Brier **+0.00233 [−0.01113, +0.01716]** and log loss **+0.00607 [−0.02913, +0.04537]**. For **856 total sides across 49 games**, it was **+0.00047 [−0.02210, +0.01893]** and **+0.00047 [−0.06573, +0.05330]**. Both families share the same date. All family-level sensitivity scores and intervals are in [results.json](results.json); the [segment scoreboard](../SEGMENT_SCOREBOARD.md) remains OPEN.

The [analysis](analyze.py), [side evidence with the three snapshots](rows.jsonl), [source fingerprints and results](results.json), and separately implemented [verification](verify.py) reproduce joins, exclusions, feature calculations, scores and intervals. The [verification result](verification.json) covers all **1,580** sides and **3** source hashes. It inherits the earlier settlement verification and does not authenticate historical quote update sequence, model issuance, full book coverage or fills.

The December 1 frozen-cohort [poll](poll.json) began at **6:24:26 AM Pacific on December 2**. It found **0 newly eligible priced games** and **0 newly eligible unpriced games**; **3 away** and **2 home** identities failed the existing grader. The cumulative score was not rewritten; the next poll is no earlier than **6:54:27 AM Pacific**. There were **0 newly scored prospective comparisons**.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d until new synchronized player states and timed asks exist; **0 newly scored timed live-ask comparisons**. CURRENT 4 remains blocked by the later queue instruction, so there were **0 newly scored qualifying November 29 held-out OOS comparisons**. The CURRENT 6 grade hash remains unchanged from round 310, and CURRENT 9 waits for the separately owned union ledger. No November 29 live-ticket settlements were opened to fit or choose a rule.

Do not promote either sensitivity. Test actual recovery only with sequenced quote updates and trades, authenticated prequote forecast issuance, and a separately frozen later cohort with timed, sized exact-side asks and fees. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 1,580 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 50 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
