# Head coach: a valid warning is not a scored edge

Round 145 demonstrated that a sign-flip test can be badly miscalibrated for asymmetric binary payoffs, but it still left the original CBB cohorts unscored and their settlement rules unverified. The next drill is not another synthetic demonstration or another frozen slate: establish the original cohorts' rule and identity gates, then score only when the embargo and all-terminal conditions are met.

**Verdict: NEEDS_FORWARD_DATA.** The preregistered, outcome-blind review found no mismatches in its saved-metadata checks for **94 R137 contracts across 47 games**, but the archived rule text did not explicitly say whether overtime counts. That absence does not establish the opposite settlement rule. No rule or event identity has been independently certified; no real outcome, economic effect size, confidence interval or edge was measured. Confidence is high in the stated text and hash checks, conditional on the archive; unknown in official interpretation, actual fills and profitability. The [plan and coaching board](PREREG.md) were committed before the checks as `7759be8c9`.

## What the pregame archive says

The [local-only review](review_pregame.py) checked the SHA-256 of the frozen cohort, the linked compressed capture, and all **46/46** retained response bodies; source receipt times were before Dec 1 00:00 PT. For each selected ticker, the script looked for a unique archived market and unique scheduled game, compared event, series, title-team aliases, pregame schedule and start time, and checked whether the recorded subtitle, point threshold, game names and scheduled date matched the archived primary terms. **94/94 passed those programmed checks; 0 issues were reported.** These checks reuse the selector's underlying source data and some of its alias conventions: they are not independent proof that the matched teams or official terms are correct. An independently written short lookup reproduced the 94 unique tickers, 47 distinct game IDs and text counts; it is not independent external evidence.

| Archived text feature | CBB spreads, n=47 | CBB totals, n=47 |
|---|---:|---:|
| Explicit “overtime” / “over time” wording | 0 | 0 |
| Explicit “full game” / “full-game” / “entire game” wording | 0 | 0 |
| “Official final result” wording | 47 | 47 |
| Postponement, cancellation and “fair price” wording | 47 each | 47 each |

The final-result phrase appears in the postponement provision; it is not a separate ruling on overtime. In these saved terms, postponements beginning within 48 hours remain open, while cancellation or non-start within that interval resolves to a **fair price**, not necessarily zero or one. Do not silently treat a fair-price outcome as a losing binary contract or as a zero-return void. Obtain an independent, dated, product-specific interpretation, including overtime, nonbinary resolution and fee treatment, before grading. Exact lexical absence is not proof the rule excludes overtime, and the archive alone cannot authenticate current or historical official terms. [Machine-readable results](review_results.json) include the cohort and source hashes.

## Already-open registrations formally reported

| Protocol | Status and next gate |
|---|---|
| [R137 CBB width](../round_137/PREREG.md) | 94 contracts, four economic slots unscored. No selected outcome before **Dec 2, 2026 04:00 PT**, all selected markets terminal as determined without partial outcome exposure, and independent event identity and official-rule review keyed to cohort hash. One date cannot meet the ≥10-date inference gate. |
| [R138 CBB balanced width](../round_138/PREREG.md) | 92 contracts, four unscored slots. Failed book batches and a selector tie-break defect permanently prevent inference under this protocol. Same embargo, all-terminal and independent checks; any future score is descriptive only. This round did not recheck its archive. |
| [R139 V3 CBB totals](../round_139/PREREG_V3.md) | 94 pairs, two unscored slots across the same 47 recorded games on the exposed date. Same embargo, all-terminal and independent identity and rules review keyed to its own cohort hash. This round did not recheck its archive. |

Accounting: **three already-open registrations formally reported; zero scored or retired; zero new economic preregistrations or cohorts**. Ten economic slots remain unscored. R139 V1 and V2 enrolled no scoreable pairs. This round runs **m=0 economic tests**; BH/BY is inapplicable to the metadata checks and the original p=1 placeholders are not observed p-values. The frozen procedures' game clustering, separate multiple-testing families, `0.07 × P × (1 − P)` fee proxy and +1¢ stress remain unchanged. The original sign-flip inference has the separate failure described in [round 145](../round_145/REPORT.md); no frozen protocol has been edited to conceal it.

## Scoreboard and readiness

| Sport / market | Newly settled independent contracts | Model / ask log loss and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| CBB spreads | 0 | Unknown; no independent frozen model forecast or permitted settlement | Unknown / unknown |
| CBB totals | 0 | Unknown; no independent frozen model forecast or permitted settlement | Unknown / unknown |
| Other sport / market types | Not assessed | Unknown | Unknown |

The previously exposed mixed-sport Nov 13–15 selected-leg reference is **n=473**, model / ask log loss **0.375 / 0.313**, and observed / model / ask **89.6% / 79.8% / 90.6%**; it is not this cohort. Round-built ≥750x paper constructs / authenticated payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide totals, actual joint probability and fill haircut are unknown. Gross payout-implied chances before costs are **0.133333% at 750x** and **0.100000% at 1000x**.

## Next drill and handoff

After Dec 2 04:00 PT, first obtain an outcome-blind certificate that every selected market is terminal, plus an independently evidenced product-specific event/rule review tied to each cohort hash. If terminal status cannot be established without exposing partial results, keep the cohort sealed. Resolve the fair-price and overtime interpretation explicitly; report the original calculations and any authenticated fee or feasible-price sensitivity separately. A single exposed date remains descriptive, and the existing grader must not be invoked before its partial-read hazard is controlled. No predictive feature is promoted.

A local, unregistered [OURS] hypothesis for a later round: on neutral-site CBB tournaments, a team's second game in consecutive days after a late prior tip may shift totals relative to otherwise comparable early-finish teams, in either direction, because fatigue and foul/rotation tactics compete. Falsify with a forward, date-separated, game-clustered test against actual timed asks and settlement showing no stable signed improvement in held-out log loss and net return; actual schedule and rotation data must be available before a new preregistration. This is a sketch, not evidence or a new cohort; novelty across the archive is unverified.

The explicit round-only write boundary prevents editing the shared playbook, registry, integration map, feature universe, class outline and engine. C1.8, C3.2, C3.4 and C5.5 remain OPEN / SPEC as previously reported; no claim status is changed. The broad archive and all other-lane reports were not exhaustively read. No protected outcome was accessed and no bets, orders, RFQs, venue tickets, deletions, pushes or protected-service changes occurred.
