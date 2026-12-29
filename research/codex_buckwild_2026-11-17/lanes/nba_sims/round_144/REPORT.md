# Head coach: R143 checked the books, but the grading path still accepts ambiguity

R143 showed that selected quotes match retained books, yet missing candidate books leave rung selection unresolved. It did not show a model edge. Drill the scoring boundary before any protected result is opened: a final-looking result must not silently turn an unknown or contradictory payout into a binary hit or loss. This round tests that boundary with fabricated inputs only; it does not improve the NBA model.

**Verdict: NEEDS_FORWARD_DATA.** No economic hypothesis was tested, no new preregistered cohort was opened, and no simulator or betting rule was promoted. The active lane already has three frozen unscored cohorts, so the Dec 1 two-cohort cap overrides the general instruction to create another prereg. Formally reporting existing cohorts does not count as grading or retirement, and cannot release the cap.

| Existing preregistration | Frozen selected contracts / physical games | Status |
|---|---:|---|
| R137 retry, prior projected minutes | 12 / 1 | WAITING; no outcome access until Dec 2, 10 AM PT, and finality for all selected games and markets. |
| R138 points simulation | 12 / 1 | WAITING; same gates, and below its inference threshold of 200 contracts and 30 games. |
| R140 downside-minutes mixture | 27 / 3 | WAITING; same gates, and below its inference threshold of 200 contracts and 30 games. |

The cohorts overlap and must not be added as independent observations. Dec 8–21 replication stays sealed. A passed clock alone is insufficient: verify independent game/player/market identity, exact contract terms and final results; resolve or disclose the missing-book interpretation from R142–R143; and preserve native settlement evidence. The post-embargo scorer should produce a descriptive result only where the original protocol permits it, not a promotion from these small cohorts.

## Synthetic settlement challenge

[The offline check](synthetic_settlement_check.py) extracts the actual payout parsing statements from each original grader into a synthetic-only harness. The [nine-fixture results](synthetic_results.json) and source hashes are reproducible with `python3 research/codex_buckwild_2026-11-17/lanes/nba_sims/round_144/synthetic_settlement_check.py`. All nine expected classifications pass for a separately written conservative review rule. The original R137, R138 and R140 parsers all behave identically on these fixtures:

- They accept a binary `result` with no numeric payout as binary; they also accept a null dollar field when a cents field is present, without inspecting that cents value.
- When both numeric fields are present but disagree, they accept a consistent dollar value without checking the conflicting cents value.
- They reject the fabricated fractional, nonfinite, and missing-result examples; they accept the three consistent binary examples.

The two-field and null examples expose how these scripts handle constructed ambiguity. They do **not** establish that a real Kalshi response has conflicting fields, that a missing numeric value invalidates a venue result, or that any enrolled contract was misgraded. A conservative review should retain missing, null, malformed, fractional or conflicting fields as ambiguous until independently resolved. The R141 offline finality guard already flags missing numeric payout but still does not compare both supplied numeric fields. Neither guard authenticates event-to-player identity, settlement rules, complete candidate selection, market execution or feed truth. The original grader retains only reduced game status information, so it cannot by itself supply a complete finality receipt. Do not run it blindly against the sealed cohorts. After the embargo, retain complete independently fetched native game and market receipts inside the then-current round, apply a reviewed conservative classification and the R141 normal-final checks, disclose any departures from the preregistered scorer and missing-book issue, and score only unambiguous binary records subject to the existing rules. Never modify the frozen preregs, cohorts or earlier grader.

## Scoreboard and parlay readiness

| Sport / market | Newly scored settled contracts | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA points R137/R138/R140 | 0 | Unknown; outcomes sealed | Unknown / unknown |
| NBA other props and game lines | Not assessed | Unknown | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown / unknown |

Number of economic tests run **0**; no effect size, confidence interval, p-value or corrected q-value can be estimated. Nine synthetic cases are not nine games, and are not economic tests. Previous exposed, selected mixed-sport Nov 13–15 reference: n=473, model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**. The older NBA lane reference reports ask/raw-model Brier **0.18101 / 0.1872** and a blend weight approximately zero; neither reference is independent validation of these cohorts.

Round-built 750x+ paper constructions / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, joint model probability, maker fill and haircut are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees; no calibrated joint estimate exists to compare. No 99%-versus-50% edge was established.

## Next drill

After Dec 2 at 10 AM PT, and only once every selected game and market is final, independently check full native settlement and identity against the original capture, make the payout-field treatment explicit, and grade each released cohort under its own preregistration; retain every ambiguous case for review. Do not open another economic prereg in this lane until the two-cohort restriction permits it. This round used no target outcomes and changed no pre-existing cohort, model, protected process or real-bet data. Paper only; no bets, orders, RFQs, venue tickets or pushes.
