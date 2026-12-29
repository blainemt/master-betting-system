# Head coach: R142 found the selection gap but left two cohorts unchecked

R142's R140 audit made the eight missing books visible, but it left R137 and R138's equivalent custody question unanswered. This round checked those two cohorts and found the same problem: every selected rung matches the retained eligible books, but 13 listing observations across the two snapshots have no requested or saved book. The next drill is to resolve the written selection interpretation without changing the frozen rows, then independently authenticate final game and venue records and grade only after the registered embargo. This is an integrity result, not a model improvement.

**Verdict: NEEDS_FORWARD_DATA; no promotion.** At 4:22 AM PT Dec 1, the R137, R138 and R140 target games were still protected until Dec 2 at 10 AM PT and until every selected game and market is final. No target or sealed outcome was read. The three studies are formally reported below; none is scored or retired. The lane already has three unscored cohorts, so the later close-as-many-as-you-open rule and two-cohort cap prohibit another prereg. Accordingly, no new `PREREG.md`, economic cohort or target capture was created. This round ran **zero economic tests**, did not meet the economic-test goal, and has no fresh OOS model-versus-market estimate. It does not establish profitability or change the simulator.

| Existing prereg | Frozen points contracts / games | Status |
|---|---:|---|
| R137 minutes correction | 12 / 1 | WAITING: Dec 2 10 AM PT, all selected games and markets final, then independent identity and rules review |
| R138 points simulator | 12 / 1 | WAITING: same gates; fewer than the preregistered 200 contracts and 30 games needed for inference |
| R140 downside minutes mixture | 27 / 3 | WAITING: same gates; fewer than the preregistered 200 contracts and 30 games needed for inference |

These are overlapping samples, not 51 independent legs. A passed clock is necessary but not sufficient. R137's first attempt failed before querying Kalshi; its preregistered, separately committed retry is the only R137 selection audited here. R139 was already reported empty. No frozen files were changed.

## Pregame selection and quote audit

The [offline audit](audit_pregame.py) verifies compressed receipt and response hashes, reads only saved pregame schedule/listing/book responses, and compares each selected player's retained eligible books with the frozen choice. It independently checks the selected top-of-book asks, sizes, midpoint, response interval and at least 95 minutes between response end and scheduled tip. [Results and hashes](pregame_audit.json):

| Study | Selected players / games | Nearest midpoint among retained valid books | Selected quotes and timestamps match | Selected-player listed rungs without a book |
|---|---:|---:|---:|---:|
| R137 retry | 12 / 1 | 12 / 12 | 12 / 12 | 7 of 41 |
| R138 | 12 / 1 | 12 / 12 | 12 / 12 | 6 of 41 |

All 13 missing-book observations were **not requested** in their respective batch; each listing showed less than one unit of YES ask size. They are overlapping observations at different times, not 13 distinct players or independent failures. The saved books contain 33 valid and one invalid selected-player listing for R137, 34 valid and one invalid for R138. The retained responses establish the selected-book arithmetic only. A listing's size at one time cannot prove what a later unrequested order book would have shown; the unavailable books might or might not satisfy the written two-sided eligibility rule or change the nearest-mid selection. No gap count is an execution, a protocol-conclusive failure, or a measured economic effect. The audit does not verify eligibility for unselected players, independent player identity, all listing pages or historical input completeness. Response intervals are client observations, not verified exchange timestamps or proof of persistence or fills.

The R140 selected-player audit remains 27/27 among retained valid books, with eight unbooked listings; see [R142](../round_142/REPORT.md). R141's separate finality guard found that a Boolean completion field alone can accept abnormal-game fixtures; use authenticated provider status, scores and venue settlement and preserve voids or ambiguity for review. Future scoring must explicitly disclose the unresolved full-candidate selection interpretation rather than quietly repairing it.

## Scoreboard and parlay readiness

| Sport / market | New independent settled legs | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA points, R137/R138/R140 | 0 | Unknown: embargoed | Unknown / unknown |
| NBA other props and game lines | Not assessed | Unknown | Unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

No newly graded model 75–<85% or 85–<95% legs; hit rates, CIs and ROI are unavailable. The previously exposed selected mixed-sport Nov 13–15 sample (n=473) had model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**. The older lane NBA benchmark reports ask Brier **0.18101** vs raw model **0.1872**, blend weight approximately **0**. Neither is a new test or an independent validation of these cohorts.

Round-built ≥750x paper constructions / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket totals, actual fill haircut, calibrated joint probability and payout-implied chance at actual fill are unknown. Gross breakeven is **0.133333% at 750x**, **0.100000% at 1000x**, before costs. No executable 99%-versus-50% gap was established.

Future OPEN research question, not a new preregistration: Can a complete, simultaneous listing-plus-book capture show that a listing-size prefilter materially changes selected rungs, or does it leave them unchanged? Fix a timestamp tolerance and both-sided eligibility in advance, count all request failures and compare the two selection policies in both directions. Do not use missing books to infer their unseen state.

Paper only: no bets, orders, RFQs, tickets, pushes or protected-service edits. The 737 prior main-loop report streams were mechanically read and fingerprinted in [the manifest](main_reports_fingerprint.json); that is not a substantive review of each report.
