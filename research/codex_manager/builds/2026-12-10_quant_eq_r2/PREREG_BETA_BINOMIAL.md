# Preregistration: team-total beta-binomial market-prior shrinkage

Status: frozen forward paper study. No outcome from the new sample has been opened.

## Hypothesis and scope

For binary team-total alternate contracts whose archived, pre-decision model probability is in [0.70, 0.90), a team-specific history of same-bucket contract hits, shrunk toward the exact-side ask, may improve log loss and Brier score versus both the archived model probability and the exact-side ask. The target is team totals, not player props. This is not W43's player exact-line history with a model-probability prior, and it is not B1's linear model-to-ask shrink.

The scored side is the contract side as captured (YES or NO). Include NBA, NCAAB, NHL, and NFL team-total alternate thresholds. Each league is a separate hypothesis family under the look-ledger rule.

## Equation

Let `q` be the exact-side ask at the decision time. For the team's earlier, settled rows matching sport, team, over/under direction, exact contract side, and the fixed market bucket, deduplicate to at most one row per game by retaining the lexicographically smallest contract ID; let `h` be hits and `n` be trials. The bucket is `floor((alt_threshold - main_team_total_at_decision) / 2)`; the main line must have been observed by the decision time.

Use the fixed prior `Beta(20*q, 20*(1-q))`. The posterior predictive probability is:

`p_bb = (h + 20*q) / (n + 20)`.

No coefficient or bucket width is fit after the freeze. History from any earlier as-of probability band can train the equation; scoring is restricted to archived model p in [0.70, 0.90).

## Sample and data gates

Sample: new, separately identified paper captures for individual contracts tipping on or after 2026-12-12 PT. Use the archived `model_p_asof` field and its timestamp; do not reconstruct p with a later serving function. Required fields include round-2 capture ID, empty protected-cohort ID, `record_kind=single_contract`, sport, game/event ID, contract ID, team ID, direction, YES/NO side, alternate and main team-total thresholds, decision and tip times, as-of model p/time/version, exact-side ask/time/available size, binary settlement and availability time, and final team count. No live database is read by the scorer.

Use only write-once round-2 captures with a `quant_eq_r2_` capture ID and no protected-cohort ID. Exclude player props, parlay legs, live rows, and any output from a sealed or separately frozen cohort. To avoid known windows, exclude NBA rows before Dec 18 PT and NCAAB team-total rows before Dec 17 PT. Decisions must be at least 30 minutes before tip; quote and model timestamps must not follow the decision; settlement availability must follow tip. Nonbinary, void, push, DNP, postponed, and ungraded rows are listed as exclusions, not coerced to wins or losses.

The first look is blocked until the manifest certifies that every eligible game is settled or explicitly excluded and the paired team-total sample has at least 500 settled binary rows in the p band, 100 unique games, and 30 distinct PT tip dates. At least 100 one-contract executable asks across 30 games are needed for an ROI decision; otherwise ROI is reported unavailable and promotion is impossible.

## Chronological procedure

Evaluate tip dates in ascending Pacific date order. For a row on date `d`, use training rows only from strictly earlier Pacific tip dates whose settlement-availability timestamp is strictly before that row's decision timestamp. Never train within the same date or from the current game. The scorer reports the number of cold-start rows and scores only rows for which the required archived inputs exist. The primary comparison uses the identical scored rows for `p_bb`, archived model p, and exact-side ask.

## Metrics and multiplicity

Report candidate-minus-baseline log loss and Brier for both baselines: archived model p and exact-side ask. Negative deltas favor the candidate. Use 10,000 game-cluster bootstrap resamples (fixed seed 20261212) for paired 95% intervals; games, not contracts, are resampled. Compute two-sided game-cluster sign-flip p-values with 10,000 draws. The joint Holm family has 10 tests: two equations × two baselines × two proper scores, plus one after-fee ROI test per equation.

For one executable contract per eligible row, use the archived exact-side ask `a`, the frozen fee `0.07*a*(1-a)`, profit `settled_y - a - fee`, and ROI `sum(profit)/sum(a+fee)`. A quote is executable only with at least one contract available at that ask. Bootstrap ROI by game. Report missing executable asks and never substitute mid or opposite-side quotes.

## Decision rule and interpretation

No promotion unless both log loss and Brier improve versus both baselines with Holm-adjusted p < 0.05 and game-clustered 95% intervals below zero, and after-fee ROI has a 95% lower bound above zero on the required executable-ask sample. Any score is specific to this forward sample and remains paper research; it does not authorize a live change.

