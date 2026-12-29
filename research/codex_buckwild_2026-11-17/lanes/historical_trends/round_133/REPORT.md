# Head-coach review — round 132

Round 132's Denver back-to-back adjustment got worse against the closing book, and its nine-game training set was too small to carry much weight. It also added no new forecast or native-price leg. The drill this round was to test the broader visitor-back-to-back population with hundreds of games and capture new wind forecasts, while keeping history and prices honest. This improves the size of the predictive comparison; it still does not establish a priced Kalshi edge.

**Verdict: NOT_GO for the fixed NBA adjustment; NEEDS_FORWARD_DATA for NFL09 economics.** Confidence is moderate that this particular adjustment did not demonstrate improvement in this exposed validation sample; confidence in a general fatigue effect or a profitable native-Kalshi strategy is unknown. The [preregistration](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed as `8a15ee664` before outcomes and forecast collection. No model was promoted and no orders, RFQs or tickets were placed.

## NBA: broader back-to-back correction still lost to the book

For non-neutral NBA games with a recorded visitor game on the previous calendar day, the fixed prediction was the closing-book two-sided normalized home-win probability plus the average home-win residual learned from the 2021–22 archive. The untouched-in-this-round 2023–24 and 2024–25 seasons served as **exposed temporal validation**, not independent OOS promotion evidence. Season labels are starting years; all 2025 and later outcomes and the named sealed pools were excluded. The incomplete 2022–23 season was excluded entirely.

The sample had **247 discovery games** and **448 validation games across 202 dates**. The learned discovery adjustment was **−2.715 percentage points**. In validation, home teams won **263/448 = 58.705%**, versus average book probability **58.744%** and adjusted prediction **56.029%**.

| Validation metric | Closing-book baseline | Adjusted model | Book loss minus model loss, 95% date-cluster CI | Local BH / BY q |
|---|---:|---:|---:|---:|
| Brier loss | 0.19415 | 0.19487 | −0.00072 [−0.00299, +0.00162] | 0.859 / 1.000 |
| Log loss | 0.57185 | 0.57352 | −0.00167 [−0.00742, +0.00435] | 0.859 / 1.000 |

The validation home-win residual Y−book was **−0.039 percentage points**, 95% date-cluster CI **−4.340 to +4.149 points**, approximate two-sided p=.9922, BH q=.9922 and BY q=1.000. The score differences' point estimates favor the book, but both confidence intervals span zero. Three two-sided tests were preregistered; 10,000 seeded bootstraps resampled dates with games intact. The bootstrap sign p-values are approximate; intervals condition on the fitted discovery adjustment and omit its uncertainty. Dates do not fully capture repeated-team or season dependence. Local multiplicity correction does not account for the wider, adaptive lane search.

The source had 3,955 rows in the three permitted seasons; 3,779 regular non-neutral games; 695 with a unique visitor prior-day game and 695 usable after outcome and odds filters. No multiple prior-game matches or duplicated current identities were found. Season counts were 247, 219 and 229. Discovery uses SBR, validation ESPN; feed differences, incomplete schedules, team alias consistency, injuries and price-timestamp uncertainty limit inference. A positive prior-day record establishes an observed previous game, but the sample can still be selected by missing coverage. The condition includes games in which both teams played the preceding day; it is not an isolated travel or fatigue effect. Sportsbook closes are neither native Kalshi asks nor evidence of a fill.

[Study and small sample](study.py), [results](results.json), and [independent arithmetic and receipt verification](verification.json) preserve the calculation. The verifier checked 695 row-level probabilities and outcomes, loss aggregates, ten receipt hashes and two covering forecast periods. It does not independently verify the bootstrap, source completeness, original publication time, game identities or executable prices.

## New prospective wind custody

A public NFL schedule and NWS hourly forecasts were fetched after the preregistration, roughly 7:12 PM PT November 30. Six previously captured games were excluded. New approximate stadium-gridpoint observations:

| Game | Scheduled kickoff PT | Wind at kickoff | Receipt PT | Screen |
|---|---|---:|---|---|
| Cincinnati at Cleveland | Dec 6, 10:00 AM | 7 mph | Nov 30, 7:12 PM | Below 10 mph |
| LA Chargers at Tampa Bay | Dec 6, 10:00 AM | 6 mph | Nov 30, 7:12 PM | Below 10 mph |
| Dallas at Seattle | Dec 7, 5:15 PM | Unknown | Nov 30, 7:12 PM | Forecast horizon ended Dec 7, 7:00 AM PT |

The NWS period containing kickoff was used and both valid forecasts and receipts were well over three hours before kickoff. Forecasts nearly six days ahead can change; gridpoint forecasts are not field measurements, and NWS response generation is not proof of the initial publication time. The initial date-range schedule request failed HTTP 400; four individual date requests succeeded. Seattle was marked invalid because its kickoff was beyond the forecast horizon, rather than borrowing the last hour. No qualifying ≥10 mph forecast appeared, so under the fixed protocol no native total book was captured or economic leg enrolled. [Capture receipts and timestamps](capture_results.json) retain the exact source URLs, lead times, raw responses and hashes. Schedule and roof information are as supplied by ESPN; future changes require recheck.

## Economics, next drill and incomplete requirements

There are **zero newly graded independent native-priced legs**. NBA winner and NFL total model-versus-native-ask log loss, calibration, fee-adjusted ROI and +1¢ ROI remain **unknown**. This round built **zero** 750x+ paper tickets and observed zero such ticket settlements or hits; whole-day ticket totals, joint probability, payout-implied chance of any actual ticket, and maker fill haircut remain unknown. Gross pre-fee break-even is **0.133333% at 750x** and **0.100000% at 1000x**. See the [scoreboard entry](SCOREBOARD_ENTRY.md).

Next round: recapture Seattle when its kickoff enters the NWS hourly horizon and use a separately frozen native-price protocol for any qualifying wind game, with exact strike and contract terms, sized asks, per-contract `ceil_to_cent(0.07 × P × (1−P))` fee, and +1¢ stress. The existing wind economic gate remains **at least 40 independent eligible games and a positive 90% lower confidence bound** after stress; neither new low-wind game is an eligible under. Track them outside previously frozen cohorts. For NBA, a new feature such as travel distance or actual rest discrepancy needs a complete schedule and a new independently preregistered forward test; do not refit this residual until validation appears favorable.

The requested **five new Firecrawl-sourced trends and mechanical tests were not completed**. The prescribed credit-floor/daily accounting writes to shared files outside this round's authorized write scope, so no unaccounted billed calls were made. Historical public splits, MLB stadium wind, validated Pinnacle closes and authenticated historical forecast publication remain missing. No [LIT→OURS] claim was confirmed. The five proposed blind spots and original open hypothesis are in [coaching prompts](COACH_PROMPTS.md); the shared playbook and feature universe are outside this round's permitted write scope. All 672 then-present main-loop reports were read programmatically as bytes for archive coverage, not individually reviewed in detail; global novelty and full adaptive test count remain unknown.
