# Head-coach review: stop mistaking repaired history for an edge

Round 136 fixed one team alias, but recovered none of the seven missing boxes and did not test a forecast against a real price. The drill was to freeze a schedule-load hypothesis, collect native NBA asks, and demand real forward results before calling it an edge. **Verdict: NEEDS_FORWARD_DATA; no model promotion.** Confidence is high in the saved arithmetic; confidence in quote execution and any predictive edge is unknown.

## The forward price observation

The [protocol](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed as `5137b28be` before capture; the [capture implementation and fixtures](capture.py) were committed as `3da83bac5`. In one public GET-only observation at **Nov 30, 2026 10:55:58–10:56:01 PM PT**, NBA schedules identified 14 games on Dec 2–3 ET, and native `KXNBAGAME` pagination returned 14 matching-date events. Nine games had symmetric preceding-day schedules, leaving **five eligible games**, all Dec 2 ET. Eligibility is based on schedules, not actual played games, minutes or travel. Each game contributes one reference contract and its two complementary sides.

Two fixed alternatives shift each reference midpoint's log odds by ±0.10 according to which side has the scheduled back-to-back. Those probabilities are **market-anchored scenarios**, not independently trained or calibrated model estimates. The equation and test dates were frozen before seeing the target quotes, but the numerical scenario necessarily uses the captured midpoint. The observed snapshots are indicative, not verified fills; reported size semantics, quote freshness, venue rules and exact fees remain unverified. All five reference markets' reported `updated_time` fields precede capture by about seven hours; their meaning for quote freshness is unknown.

| Fixed scenario and side | Games | Mean scenario probability | Mean side ask | Screens above ask + continuous fee |
|---|---:|---:|---:|---:|
| −0.10 × scheduled load, YES | 5 | 64.15% | 64.20% | 1 |
| −0.10 × scheduled load, NO | 5 | 35.85% | 38.20% | 0 |
| +0.10 × scheduled load, YES | 5 | 61.80% | 64.20% | 0 |
| +0.10 × scheduled load, NO | 5 | 38.20% | 38.20% | 1 |

The two screens are opposite sides of **the same game under opposite coefficients**, not two independent opportunities. Their hypothetical pre-stress profits were **+0.0683¢ and +0.0102¢ per contract** under their respective assumed probabilities and the continuous fee proxy. A one-cent-worse ask changes those to **−0.9674¢ and −0.9513¢**, recalculating the proxy fee. The coefficient was arbitrary and no observations establish it as accurate. Neither screen is evidence of value or an executable price. The fee proxy is `0.07 × ask × (1 − ask)`; actual fees and rounding were not authenticated.

The [sanitized cohort](cohort.json) retains the schedule fields, exact selected market fields, request timestamps, source-response hashes and analysis. It intentionally excludes schedule scores and results. [Independent saved-row arithmetic](verification.json), using [verify.py](verify.py), reproduces scenarios, screens, stress, the time gate and file hashes; it does not authenticate schedule identity, timestamps, price-size semantics, settlement or fills. The two synthetic tests passed. No historical box-score replay or sealed outcome was inspected.

## OOS and scoreboard

| Sport / market | Independent settled observations | Scenario vs midpoint / ask log loss and Brier | Calibration | Paper ROI at ask + fees / +1¢ |
|---|---:|---|---|---|
| NBA game moneyline, YES / NO | 0 | Unknown / unknown | Unknown | Unknown / unknown |
| NBA spreads, totals, team totals | 0 newly evaluated | Unknown | Unknown | Unknown |
| Other sports / markets | Not evaluated | Unknown | Unknown | Unknown |

There were **0/4** settled economic tests. CIs, p-values, BH/BY corrections, hit rates and realized paper returns cannot be computed. All five games belong to the protected 2026–27 season, so this round did not read or grade their outcomes; the standing season holdout is not opened by the prospective-price collection. Any future scoring requires separately authorized access and the protocol's complete settlement and rule checks. The four planned tests do not represent the full adaptive research family. The existing selected mixed-sport Nov 13–15 sample had n=473, model/ask log loss .375/.313 and observed/model/ask rates 89.6%/79.8%/90.6%; it is not an independent NBA result here.

New independently graded 75–<85% and 85–<95% model legs: **0 / 0**; hit rates and ROI intervals unknown. Round-built ≥750x paper tickets / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket totals, calibrated joint probability, actual payout-implied chance and fill haircut are unknown. Gross breakeven is **0.133333% at 750x** and **0.100000% at 1000x**, before fees; no model joint is available to measure the gap. This round does not supply the requested team-level all-rung model or autonomous watch.

## Next drill

Build a separately preregistered, independently custodied forward model that covers spreads and totals and uses verified schedule, actual workload and confirmed lineups. Authenticate quote updates, executable side depth and settlement rules. Use genuinely independent, authorized OOS outcomes over enough dates to test coefficients against both actual results and native asks, with date/game dependence and global multiplicity addressed. Keep the full candidate set and stop if sealed-data access would be needed. No bets, orders, RFQs or venue tickets were placed; no protected program was modified; commits are local only.
