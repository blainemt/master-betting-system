# Head coach: R141 protected the gate; it still did not verify the entry list

R141 exposed a finality weakness and correctly refused to look early, but it did not answer whether R140 chose the right rungs. This round checked the preserved pregame books: every frozen R140 choice is the nearest-midpoint choice among the retained valid books for that player, but eight listed rungs were never booked because of an upstream listing-size screen. Their book-time eligibility is unknown. Next drill: after the original embargo, obtain independently authenticated final game and venue records, resolve the selection-rule discrepancy before interpreting results, and score the unchanged cohorts only if their own gates pass. Never repair the frozen selection after seeing settlement.

**Verdict: NEEDS_FORWARD_DATA.** No outcome, economic hypothesis, calibration, blend or model improvement was scored this round. No model is promoted. Confidence is high in the selected-player retained-book arithmetic, but unknown in full cohort completeness, identity, venue settlement and the effect of the eight missing books. The audit uses only saved pregame responses, not outcomes. It is an integrity test, not evidence that any strategy beats the market.

## Three existing preregistrations formally reported

| Study | Frozen NBA points contracts / games | Status |
|---|---:|---|
| R137, projected-minutes midpoint corrections | 12 / 1 | WAITING: Dec 2 10 AM PT and all selected games and markets final |
| R138, 100,000-draw points simulation | 12 / 1 | WAITING: same gate |
| R140, asymmetric minutes mixture | 27 / 3 | WAITING: same gate |

These studies overlap; the counts must not be pooled as independent forecasts. Each is below its 200-contract/30-game promotion requirement; R138 and R140 also explicitly require those counts for inferential tests, and R137 has only one game. No target score or settlement was requested. R139 was an empty capture already reported, not a new sample. Three frozen unscored cohorts exceed the two-cohort limit, so **zero new preregs were opened**; a new PREREG.md would conflict with the later explicit close-as-many-as-you-open rule. Three previously opened preregs are formally reported above, none closed or represented as scored. The original registrations, cohorts and seals are unchanged.

## Pregame rung reconstruction

The independent [audit script](audit_r140_selection.py) reads the saved response bytes, checks all six response hashes and the compressed receipt hash, and reconstructs nearest-mid ordering for each already-selected player from preserved pregame books. It finds **27/27 matching selections**, three games, with **88 unique saved books**, of which **87** are valid under the stated two-sided book, depth and noncrossing checks. Across the 27 selected players there were **96 matching listed rungs**: 88 had a saved book and **8 had no saved book**. All eight missing-book listings had listing-side YES ask size below one. See the [machine-readable audit](r140_selection_audit.json).

R140's capture explicitly inherited a helper that applies a listing-side size filter before requesting books; the registration also says to choose from eligible two-sided books. These are not necessarily equivalent at different response times. No book was preserved for the eight skipped rungs, so their actual book-time depth, prices and whether they could have changed a selection are unknowable from this receipt. The audit neither establishes a protocol violation nor clears the more expansive book-only interpretation. Full candidate enumeration for players who were never selected, historical-player aggregation, schedule and player identity, listing timestamps, contractual terms, current injuries, persistence and execution were not independently verified. A signed-off scoring interpretation must preserve this limitation, not fabricate missing books.

## Scoreboard and parlay readiness

| Sport / market | New independent settled legs | Model / ask log loss and calibration | Paper ROI at ask + fee / +1 cent |
|---|---:|---|---|
| NBA points, R137/R138/R140 | 0 | Unknown; original cohorts embargoed | Unknown / unknown |
| NBA other props and game lines | Not assessed | Unknown | Unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

Newly graded model 75–<85% / 85–<95% legs: **0 / 0**; hit rates and confidence intervals unavailable. The older selected mixed-sport Nov 13–15 sample (n=473) reported model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**; it is not an NBA-specific validation of these studies. The previous lane's exposed 18,244-leg NBA benchmark reports ask Brier **0.18101** versus raw model **0.1872**, blend weight approximately **0**; it is not a new independent test.

This round's constructed ≥750x paper tickets / authenticated maker payouts / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide totals, calibrated model joint, payout-implied chance at actual fill and fill haircut are unknown. A fair gross 750x / 1000x ticket breaks even at **0.133333% / 0.100000%** before costs. No 99%-versus-50% executable gap was established.

Original OPEN hypothesis for a future independently preregistered study: when a listing snapshot temporarily shows sub-unit YES size, a later simultaneous two-sided book may be eligible and sometimes change nearest-mid rung selection, or it may add no eligible alternatives. Falsify in either direction with complete simultaneous listing and book receipts, a fixed time tolerance, predeclared rules, and game-clustered analysis. This round has no later books for those eight cases and provides no effect estimate.

Paper only; no orders, bets, RFQs, tickets or pushes. No protected service was touched and no target or sealed outcomes were opened. The 734 prior main-loop report byte streams were mechanically read and fingerprinted as `051d445029a3371702a0dafe288300ff297f670d422785fbf08883f812ce9a74`; that is not a substantive individual review of all reports.
