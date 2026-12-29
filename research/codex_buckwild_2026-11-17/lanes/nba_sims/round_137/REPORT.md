# Head coach: R136's box proxy never faced the market

Round 136 found that a second missing-box proxy worsened both tested synthetic forecasts; it did not verify absence or score a real Kalshi ask. This round fixed the price-custody gap for one future game, but its role signal is stale and untrained. Twelve correlated rungs in one game cannot settle the direction or certify an edge. Next drill: collect fresh, timestamped same-day projected minutes and official status for many independent games, and freeze an independently estimated opportunity model before evaluating real native asks.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high in the preserved quote arithmetic; unknown in probability calibration, identity/settlement equivalence, execution and economic edge. No model or strategy was promoted.

## Prospective test

The [preregistration](PREREG.md) was committed as `a862fe6d7` before price requests. It fixes two opposite ±0.20 log-odds changes to the recorded YES midpoint, scaled by the player's most recently projected minutes; this is a hypothetical role scenario, not a trained simulator or validated probability. Discovery includes already-exposed research through Nov 30; the Dec 1 slate is forward validation, and Dec 8–21 is sealed. Two-sided game-cluster tests and BH/BY across two planned hypotheses are specified, but **zero tests have been scored**. A separately registered larger replication is required for promotion.

The first attempt failed before a Kalshi request due to a timestamp-key error. Its [receipt](receipt.json.gz) is retained. The [addendum](PREREG_ADDENDUM.md) and corrected code were committed as `a594c6a04` before the single retry. On Nov 30 **10:57 PM PT** the retry matched 5 of 8 pregame scheduled games to points events, and found eligible old projected-minutes names only for **Clippers–Suns**. It preserved **12** player/rung YES contracts and complementary NO asks from one orderbook response; both sides showed at least one contract of displayed size. The 12 projections came from the **Nov 29 6:11 PM PT** snapshot, not Dec 1 status. That is a lagged proxy, vulnerable to trades, injuries, role changes and stale forecasts. Missing event matches, missing rows, and the strict parser reduce coverage; the sample is not representative of the slate.

| NBA player points, 12 contracts / 1 game | Recorded mean |
|---|---:|
| YES midpoint / YES ask | 55.92% / 59.00% |
| Plus / minus scenario | 57.60% / 54.23% |
| Fee-proxy-positive selections, plus / minus | 0 / 0 |
| Settled outcomes | 0, pending |

The scenario means are assumptions, not expected hit rates or proven probabilities. The [receipt](retry_receipt.json.gz), [cohort](retry_summary.json), [code](capture.py), and [verification](verification.json) retain source rows, response hashes, quotes, time gates, arithmetic and screens. Verification reconstructs selected book levels and arithmetic, but does **not** reconstruct completeness, independently verify player/team identity, venue clocks, book persistence or contract rules. Displayed size is not a fill. Quote discovery was after preregistration; the scenarios use the quote midpoint, so they are not independent prequote model forecasts. No 99%-versus-50% gap was shown.

The game is not yet played. No outcomes or settlement were read. [grade.py](grade.py) blocks before **Dec 2, 10:00 AM PT**, requires committed unchanged receipts, a final game and all selected markets final, then records scalar/void outcomes separately and scores binary settlements. The pre-embargo refusal was checked. Its one-game guard suppresses clustered intervals, p-values and multiplicity claims as unestimable; the prereg's 200-contract/30-game replication requirement remains unmet. Model-versus-mid/ask Brier, log loss, decile calibration, blend weight, actual execution and paper ROI are all unknown. There are no selected fee-clearing legs, so their conditional ROI is undefined, including +1¢ stress.

## Scoreboard and ticket readiness

| Sport / market | New priced / newly graded | Scenario vs ask log loss and calibration | Paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA player points | 12 / 0, one game | Pending | Not estimable, 0 selections |
| NBA game lines | 0 / 0 | Not measured | Not measured |
| Other sports / markets | Not assessed | Not measured | Not measured |

New independent settled legs in 75–<85% and 85–<95% model buckets: **0 / 0**. Round-built 750x+ constructions / priced maker quotes / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**; full-day counts unknown. There is no calibrated joint chance or actual payout-implied chance. Gross breakeven is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. The older selected mixed-sport Nov 13–15 cohort (n=473, hit/model/ask 89.6%/79.8%/90.6%, model/ask log loss .375/.313) is an exposed reference, not validation of this new NBA scenario.

The requested correlated minutes/usage simulator, adaptive 10k–100k+ simulation, complete rung/game-line coverage and joint parlay scoring were not built. A scenario is not a simulator. The prior main-loop reports were indexed and hashed in [the manifest](prior_reports_manifest.json); the latest [round-799 film](../../../round_799/PRIOR_ROUND_REVIEW.md) provides mechanical triage of earlier reports, not a substitute for independent substantive review of all 708. No orders, RFQs, bets, venue tickets or pushes; protected pools and services were not touched.

Original OPEN claim: a past-game projected-minutes correction can add noise when the market already prices a player's current role, even though minutes remain causally important. Falsify either direction with fresh dated projections, fixed role distributions and independent matched-price forward cohorts.
