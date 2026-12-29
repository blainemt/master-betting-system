# Preregistration: NHL game-spread Skellam score-difference model

Status: frozen forward paper study. No outcome from the new sample has been opened.

## Hypothesis and scope

For NHL game-spread alternate contracts whose archived, pre-decision model probability is in [0.70, 0.90), a pregame Poisson score-difference model may improve log loss and Brier score versus both the archived model probability and the exact-side ask. This is a distributional score-difference equation for NHL game spreads; it is not the exhausted NBA game-winner Elo/form/rest/travel family, not an NCAAB game-winner look, and not any B1-B6 transform.

The contract is the home team's spread with a half-goal handicap. YES means the home spread covers; NO is its complement. Pushes and nonbinary settlements are excluded.

## Equation

Before each tip date, use each team's most recent 20 settled NHL games strictly before that Pacific date. Let `gbar` be the league mean goals per team-game over prior unique games. Shrink each team's goals-for and goals-against means with five league-mean pseudo-games:

`GF_t = (sum_GF_t + 5*gbar) / (n_t + 5)`

`GA_t = (sum_GA_t + 5*gbar) / (n_t + 5)`.

For home team `H` and away team `A`, set `lambda_H = sqrt(GF_H * GA_A)` and `lambda_A = sqrt(GF_A * GA_H)`. Assume independent `H ~ Poisson(lambda_H)` and `A ~ Poisson(lambda_A)`. Their difference is Skellam. For home handicap `s` (required half-integer), let `c = floor(-s) + 1`; then `p_yes = P(H-A >= c)` and `p_no = 1-p_yes`. Use no current-game information. Require at least five earlier games for each team; otherwise mark a cold start and do not score that row.

## Sample and data gates

Sample: new, separately identified paper captures for individual NHL game-spread contracts tipping on or after 2026-12-12 PT. Use archived `model_p_asof` and its timestamp; do not reconstruct it from a later serving function. Required fields include round-2 capture ID, empty protected-cohort ID, `record_kind=single_contract`, NHL game/event and contract IDs, home/away team IDs, half-goal home handicap, decision and tip times, archived model p/time/version, exact-side ask/time/available size, binary settlement/availability time, and final home and away scores. No live database is read by the scorer.

Only write-once round-2 captures with `quant_eq_r2_` capture IDs and no protected-cohort ID are eligible. Exclude player props, parlay legs, live rows, and output from any sealed or separately frozen cohort. Decisions must be at least 30 minutes before tip; model and quote timestamps must not follow the decision; settlement availability must follow tip. Nonbinary, void, push, postponed, or ungraded rows are recorded as exclusions.

The first look is blocked until the manifest certifies that every eligible game is settled or explicitly excluded and there are at least 300 settled binary rows in the p band, 75 unique games, and 30 distinct PT tip dates. At least 100 one-contract executable asks across 30 games are needed for an ROI decision; otherwise ROI is unavailable and promotion is impossible.

## Chronological procedure

Evaluate tip dates in ascending Pacific date order. For a row on date `d`, estimate the league mean, team means, and Skellam probability only from unique NHL games on strictly earlier Pacific tip dates whose settlement-availability timestamp is strictly before the row's decision. Exclude the current game. Use no same-date outcomes. Score the identical paired rows against the archived model p and exact-side ask, reporting cold starts and exclusions.

## Metrics, multiplicity, and decision rule

Use the same metrics, ROI definition, 10,000 game-cluster bootstrap resamples (seed 20261212), sign-flip p-values, joint 10-test Holm family, and decision rule as `PREREG_BETA_BINOMIAL.md`: candidate-minus-baseline log loss and Brier versus model p and ask, plus one after-fee ROI test per equation. Negative score deltas favor Skellam. No promotion unless both scores improve against both baselines with Holm-adjusted p < 0.05 and game-clustered 95% intervals below zero, and after-fee ROI has a 95% lower bound above zero on the required executable-ask sample. Any result remains paper research and does not authorize a live change.

