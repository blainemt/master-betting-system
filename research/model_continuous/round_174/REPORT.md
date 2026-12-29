# Round 174 — reliability-weighted joint bound

The strongest counterargument is that the apparent improvement is on already studied, hypothetical pairs from a single date, with no actual joint quote. Worse, the weighted individual forecasts lost badly to the recorded individual asks. The transformation also squeezes the difference between the two component thresholds toward zero; the smaller joint estimate is a mechanical consequence of that choice, not proof that it captures dependence. **Verdict: exposed diagnostic complete; do not promote. Confidence: high in the independently checked arithmetic, low in generalizing the result, unknown against actual joint asks.**

The [preregistered](PREREG.md) test used round 173's same-player component/PRA triads. Earlier dates, November 23–25, supplied **845 distinct recorded-side legs in 22 games**, from 474 pair occurrences. Their model Brier of **0.191768** gives the fixed heuristic weight **0.232928** via `max(0, min(1, 1 - 4 * Brier))`. This is a score relative to a constant 50% forecast, not an independently established reliability coefficient. The test shrinks each marginal toward 50% with that weight, then computes the independent product and caps it using the difference between the lower and higher component thresholds.

The November 27 test contained **244 hypothetical pairs**, **472 distinct recorded-side legs**, **116 player-games**, **11 games** and **one date**. Of the pairs, 240 concern points, 3 assists and 1 rebounds; all have a PRA leg. The weighted cap changed **244/244** joint predictions relative to the unweighted cap; **0** raw bounds were negative. There were **21 joint hits**. Pairs and side legs reuse players, games and rungs, so these counts are not independent observations.

| Hypothetical joint forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Independent product | 0.222347 | 0.092059 | 0.333150 |
| Unweighted capped product | 0.219665 | 0.090845 | 0.329631 |
| Reliability-weighted capped product | 0.084571 | 0.074092 | 0.263660 |

Weighted minus unweighted cap was **−0.016752 Brier and −0.065971 log loss**. This is a score against reconstructed joint outcomes, not against a joint market price. One selected date and no joint asks make the direction and market value uncertain. No confidence interval is reported: the frozen minimum for date-cluster intervals was 10 test dates.

On those same **472 unique individual sides**, **348 hit**. These are **472 exposed real-Kalshi comparisons**, not 244 real-Kalshi joint comparisons and not held-out OOS. Each side uses its own recorded ask, never an inferred opposite-side price.

| Individual-side forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.677765 | 0.198616 | 0.584386 |
| Weighted model | 0.541406 | 0.229054 | 0.651003 |
| Recorded side ask | 0.731547 | 0.184054 | 0.547852 |

Model minus ask was **+0.014562 Brier and +0.036534 log loss**; weighted minus ask was **+0.044999 and +0.103151**. Positive is worse. Weighted minus original was **+0.030438 and +0.066617**. The side and joint outcomes were already seen in prior research; chronological fitting here does not turn them into held-out OOS. Recorded quotes, forecasts, final grades, simultaneous issuance and historical void compatibility were not independently authenticated as executable and synchronized.

The [cohort](cohort.json), [results](results.json), and [independent verifier](verify.py) retain the analysis. The verifier rebuilt triads from the round 25 source using a separate dataframe join, checked the date split, unique legs, weight, counts, scores, and that no high-component hit coincided with a PRA miss. It passed; it does not authenticate the underlying source records. The [November 29 reliability report](../reliability_2026-11-29/REPORT.md) was already written. The frozen live-clock replay was already done; the corrected [round 158 report](../round_158/REPORT.md) had no synchronized live asks and belongs to the Live-Game Model bot. Its observations are not new this round. CURRENT 4 remains blocked in the queue after repeated checks and was not re-audited. No November 29 live-ticket settlements were opened.

Next, do not use this weight for ticket construction. A useful later test needs genuinely earlier independent training, later sealed games, synchronized marginal forecasts, verified compatible contract rules, actual joint asks and costs. No models or policies were promoted; no production settings, live databases or daemons were changed. No bets, orders, RFQs or spending were made.

VERDICT_SUMMARY: DONE with 472 exposed real-Kalshi individual-side comparisons across 11 games and 1 date, 244 hypothetical pairs, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
