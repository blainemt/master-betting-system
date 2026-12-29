# Head coach: better rung selection still needs a complete book

Round 137 captured genuine CBB quotes but picked the first ticker lexicographically, producing extreme total-line prices. It also had just one ungraded date. This round preregistered midpoint-balanced selection, captured a new native book, and checked the selection. The drill exposed two failed book batches and one tie-break error. That is real progress in evidence custody, not an edge; next, capture a complete multi-date cohort with integer price arithmetic and independent event/rule review.

**Verdict: NEEDS_FORWARD_DATA.** The new CBB adaptation of C1.8 enrolled 92 quoted contracts from 47 games for Dec 1: 47 spreads and 45 totals. Quote outcomes remain embargoed until Dec 2 4:00 a.m. PT, and no outcome was accessed. Two failed orderbook batches and one selection tie-break defect permanently make this cohort ineligible for inference under its protocol, even after settlement. A future descriptive report must label these defects. C1.8 remains OPEN/SPEC; nothing is promoted or wired.

## Capture and what it establishes

The [protocol](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed in `2643291c7`; both [capture](capture.py) and [selection](screen.py) code, including the intended near-even rule, were committed before retrieving new books, the final selection code in `5e3768d72`. On Nov 30 PT the GET-only run requested 1,725 target-date books in batches; metadata pagination completed for both families, but two batches failed with remote disconnect and timeout. It retained 45 successful responses and errors in [compressed receipts](capture_2026-12-01.json.gz), with local request timestamps and hashes. Selection used contemporaneous books and a separately retrieved schedule; no accounts, orders or RFQs were accessed.

| CBB market | Contracts / games | Mean YES bid / ask | Mean midpoint | Mean width | Wide ≥8¢ |
|---|---:|---:|---:|---:|---:|
| Spread | 47 / 47 | 46.85¢ / 52.89¢ | 49.87¢ | 6.04¢ | 4 |
| Total | 45 / 45 | 45.56¢ / 53.62¢ | 49.59¢ | 8.07¢ | 3 |

There were 1,316 eligible quoted rungs after filtering, 18 unmatched or ambiguous events, 112 markets without sufficient book size, and 45 markets without a book. Counts are at different funnel levels. Books must be noncrossed, each side show size ≥1, and have receipt at least an hour before matched scheduled start. Displayed depth is not a fill. Group composition is unrepresentative: selecting near 50¢ and requiring both sides selects on price and liquidity; width effects would remain observational and confounded. Some missing rungs could have been closer to 50¢ than the selected one.

[Verification](verification.json) checked 45 receipt hashes, each of the 92 selected prices, sizes, game/family uniqueness and timing, and replayed eligible selection with integer midpoint comparisons. One selection differed from the preregistered lexicographic tie-break because binary floating-point comparisons split a mathematical tie: `KXNCAAMBTOTAL-26DEC01RICHECU-151` was selected instead of `KXNCAAMBTOTAL-26DEC01RICHECU-149`. The frozen cohort was not changed. The selection check shares the original eligibility code; it does not independently establish complete eligibility, actual clock synchronization, team identity, contract rules, fills, or final settlements.

The [future grader](grade_after_settlement.py) refused to request results before the embargo. It requires a separately documented rule and identity review linked to the frozen cohort hash, and independent certification that all selected contracts are terminal without accessing outcomes, before it will fetch; if that cannot be established without exposing outcomes, do not run it; its other logic is not independently validated. It produces descriptive results only, with the incomplete-sample warning. No task has been scheduled. Do not use this grader to infer that official settlement, pushes, voids or corrections are handled correctly without review.

## Honest scoreboard

| Sport / market | Newly captured / settled | Model vs ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| CBB spreads | 47 / 0 | Unknown; no independent forecast or settlement | Unknown / unknown |
| CBB totals | 45 / 0 | Unknown; no independent forecast or settlement | Unknown / unknown |
| Other sport / market | Not assessed | Unknown | Unknown |

Four two-sided economic slots were preregistered; **0 tests run**. Under the registered conservative convention the unscored slots have p=1 and BH/BY q=1; those are placeholders, not observed significance results. Effect sizes and confidence intervals are unavailable. Earlier selected Nov 13–15 mixed-sport reference: 473 legs, model/ask log loss .375/.313 and hit/model/ask 89.6%/79.8%/90.6%; it is not this cohort. The running scoreboard receives this round's entry separately; its pre-existing unrelated modifications are not included in this round's commits.

Round-built 750x+ paper constructs, authenticated maker payouts, established positive EV, settled tickets and hits are all **0**; full-day counts are unknown. Gross break-even joint probability is **0.133333% at 750x** and **0.100000% at 1000x**. A calibrated joint, actual fill haircut and EV gap are unknown. There is no established 99%-versus-50% opportunity.

## Next drill and boundaries

After the embargo, a reviewer can independently check identity, official terms and every terminal result before descriptive scoring; never present the incomplete sample as inferential evidence. For a new study, preregister a complete multi-date capture and use integer-cent comparisons with test cases for exact ties, then reserve an untouched forward replication. Price balance improves comparability but cannot remove liquidity selection bias.

The original C1.8 and other priority claims were not scored. [Playbook handoff](PLAYBOOK_HANDOFF.md) records the new contrarian candidate and source distinctions; the explicit round-only write boundary prevented changes to shared playbook/registry/integration/feature universe. The hundreds of historical main-loop reports and all other-lane/literature updates were not exhaustively read; no novelty or comprehensive review is claimed. No sealed pool was intentionally opened. No bets, orders, RFQs, tickets, pushes, deletions or protected-service changes occurred.
