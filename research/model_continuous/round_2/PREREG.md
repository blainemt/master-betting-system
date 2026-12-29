# Round 2 preregistration — P2 probability-path hygiene

Registered before examining outcomes for this round. Paper only. P1 remains blocked and the concurrent game-line backfill is out of scope.

## Question and scope

Identify active paths that admit or display NBA, NHL and NFL model probabilities for Kalshi builders, lists, paper tickets and the app, and trace Dabble and game-line paths where they share that code. Determine whether each path already applies its documented calibrated policy, uses raw values, is deliberately non-Kalshi, or cannot be established. Raw NBA probabilities at or above 0.95 must remain missing in the existing alt-ladder policy. A market fallback is a market estimate, not an independent model estimate. Do not change that treatment.

The challenger is the existing documented alt-ladder calibration policy applied to the *same contract side* as the baseline: NBA 0.13 model + 0.87 native ask for valid model probabilities below 0.95, otherwise ask; NHL 0.35 model + 0.65 ask; NFL ask. Missing, malformed, stale, non-native, post-start, or wrong-side asks must not be assumed valid. Other sports and non-Kalshi boards have no preregistered calibration here. Treat any scoring, ordering, ticket selection and eligibility changes as potentially consequential, not merely cosmetic.

## Independent evaluation

First find a frozen cohort with same-contract, same-side model probability and actual native Kalshi pregame ask, snapshot timestamp and settlement, with model and any fitted policy demonstrably fixed before outcomes. Evaluate only later games than the data used to choose the policy; use dates and evidence in source provenance, not inferred timestamps. Report exact eligible rows, unique events and dates, coverage/exclusions and base/challenger Brier and log loss vs realized outcomes and ask baseline, plus fee-aware paper economics when selection and costs are documented. Cluster uncertainty by game/date if sufficient; distinguish historical quotes from proven fills. No eligible cohort means zero OOS comparisons, not a positive or negative result.

Do not evaluate a re-created current game-line backfill in this round or open sealed holdouts. No optimization, direction changes, new thresholds, or selective sample cut after seeing outcomes. Do not describe an already-exposed validation cohort as independent OOS. Static code inspection and synthetic tests are diagnostic only.

## Implementation and acceptance

Inventory and trace actual call sites and data provenance. A production rewire requires evidence that the calibration is appropriate to that specific path and side, an independent real-Kalshi OOS comparison under the applicable existing promotion gates, and passing targeted tests showing correct missing, boundary, side and sport behavior without worsening results. Existing paths with no native ask, no authenticated probability provenance, or different board/settlement semantics are not safe to rewire to this policy by inference. Record blockers and leave production unchanged if those conditions cannot be established. No gate modifications, bets, orders, RFQs, spending, registry changes, or live database writes.

## Clarification before any round-specific outcome evaluation

The shorthand above overstated the scope of the prop blends. Inspection of `data/engine/alt_ladder_v1.json` shows the fixed challenger is NBA prop 0.13/0.87, NHL prop 0.35/0.65, NFL prop ask-only, and NBA/NHL/NFL game ask-only. Use the actual family-specific configured values and cap; do not apply the prop coefficients to game lines. This correction follows code/config inspection and the previously published replication report, before any new round-specific outcome evaluation.
