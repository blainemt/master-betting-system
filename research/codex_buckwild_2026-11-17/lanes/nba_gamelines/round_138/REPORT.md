# Head-coach review: R137 captured prices but did not prove an edge

R137's moneyline scenarios were arbitrary, market-anchored adjustments, and five ungraded games could not establish either predictive accuracy or execution. The next drill was to reach actual alternate totals with a fixed two-sided schedule-fatigue hypothesis and stop treating screens as wins. This round committed that test and made one prospective public capture, but **the total-price cohort was empty**. That is a coverage failure, not evidence that fatigue matters or that no opportunities exist.

**Verdict: NEEDS_FORWARD_DATA. No model change or promotion.** The [coaching prompts](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `0b4462057` before quote access; the [capture](capture.py) and fixture were committed as `d657e675e`, with fixture correction `c8afb143a`. It assumes two opposite fixed ±0.10 shifts in log odds for each valid rung when either team is scheduled the previous Eastern date; the shift is neither trained nor a calibrated forecast. A pregame schedule is not evidence of actual participation, travel, injuries or workload.

At **Nov 30, 2026 11:36:43–11:36:46 PM PT**, the public schedule requests returned 14 target games on Dec 2–3 Eastern; seven had at least one team scheduled on the prior Eastern date. The single paginated native `KXNBATOTAL` open-markets response returned HTTP 200 and an empty continuation cursor. **Zero rows passed the target event-prefix filter**, so zero asks, displayed sizes, midpoint probabilities, or eligible total rungs were retained. The response was 632,102 bytes, but raw market response bytes and non-target records were not retained; the response hash cannot determine whether this was a listing/date issue or an event-identifier/filter issue. No claim that there were no listed totals is warranted. The saved [cohort](cohort.json) is 6 KB; it records sanitized schedules, exact request timing, response hashes, and failure counts. It does not contain scores or settlements.

The price-based economic test could not run: **0 of 4 fixed coefficient-by-side tests**, 0 graded games, 0 selected screens, and therefore no estimable hit rate, effect, confidence interval, p-value, BH/BY adjustment, log loss, calibration or paper ROI. A zero count of captured rows is not an observed zero opportunity rate. The local family was four planned tests; the actual run count was zero, and even complete local BH/BY would not account for the wider adaptive research family. +1¢ stress is defined but has no observed price to stress. Continuous 0.07×price×(1−price) is a proxy and actual fee and tick rounding remain unverified. Neither displayed size semantics nor quote freshness were authenticated.

## Scoreboard and parlay readiness

| Sport / market | Captured forward games / graded | Scenario vs market midpoint / ask log loss | Calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|---|
| NBA total, YES / NO | 0 / 0 | Unknown | Unknown | Unknown / unknown |
| NBA moneyline, spread, team total | 0 newly evaluated | Unknown | Unknown | Unknown / unknown |
| Other sports | Not evaluated | Unknown | Unknown | Unknown / unknown |

New independently graded 75–<85% / 85–<95% model legs: **0 / 0**; hit rates and ROI confidence intervals unknown. Round-built ≥750x paper tickets / authenticated payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, calibrated joint probability and maker fill haircut are unknown. Gross break-even joint probability is **0.133333% at 750x** and **0.100000% at 1000x**, before costs; no reliable joint estimate exists here. The previously reported mixed-sport selected-leg sample, n=473, observed 89.6% vs model 79.8% vs ask 90.6%, model/ask log loss .375/.313, is not a new NBA total-line test.

Two synthetic unit tests passed after correcting the time-gate fixture; these check arithmetic and event/time filtering, not the live source's schema, semantics, price freshness or execution. No held-out outcomes were inspected, no orders, bets, RFQs or venue tickets were placed, and no protected service or frozen data was altered.

## Next drill

Write a new protocol before a fresh request: capture a compact, sanitized inventory of non-result-bearing `KXNBATOTAL` ticker/event-ticker/date fields, including unmatched entries and page counts, to determine whether future-date listings or the event mapping are missing; authenticate the target market rules, side-specific depth and quote times. Once mapping is validated, separately commit a later forward slate for the fixed two-direction fatigue test. Build a genuinely independent team-level forecast before calling a scenario an edge, and extend coverage to spreads, team totals, injury and sportsbook-consensus inputs. The current-season holdout remains sealed; settlement scoring requires separate authorization. Do not reuse this empty capture as a scored test.
