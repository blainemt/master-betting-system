# PREREG: IDEA-263 mid drift toward calibrated model p (paper only)

Written 2026-12-08 ~3:20 PM PT, before any slope was computed. Only coverage counts (legs, games, spans, book quality) were inspected to fix the design.

## Question
Does the Kalshi mid move toward our calibrated probability (cal_p) between a leg's first and last pre-tip tracker log, beyond what mean reversion of a noisy first mid produces?

## Counterarguments fixed up front
1. Exp 201 (Strategy Lab, `research/strategy_lab/exp201_scout205_drift.py`): raw drift beta 0.140 [0.064, 0.233] vs constant-target placebo 0.400 [0.307, 0.495]. The placebo regressor is (const - price_first); any noisy first price reverts toward its slice mean, so a positive slope alone is not evidence the market follows the model.
2. NBA/NHL props cal_p in the tracker is ask-anchored: `engine/alt_ladder.cal_prob` leg_prob = w*model + (1-w)*ask, w = 0.13 NBA, 0.35 NHL (verified: 2,607/2,607 NBA and 986/987 NHL same-model runs match this formula). cal_p changes inside a run when the ask moves (243/248 NBA, 88/90 NHL eligible legs). So for NBA/NHL the "cal p" target is mostly the first ask.
3. Forward tracker only logs legs with max(model_p, cal_p) >= 0.70, so it is a high-probability, selected pool.
4. NCAAB same-model_generated runs are short: median span about 1.0 h (75th pct about 1.1 h). Little time for the market to move.
5. NBA wide books: the |cal - mid| >= .05 filter on NBA props mostly picks wide-spread books (all 248 NBA eligible legs have first spread >= 5c), where the mid is a poor price.

## Data
- Primary: `research/forward_tracker/log.jsonl` (has cal_p, model_p, bid, ask, model_generated, logged_at, tip, game_id). `data/leg_prob_sidecar.jsonl` snapshot rows are copies of this log; not used separately.
- Secondary (descriptive only): quote-time snapshots `research/model_continuous/quote_time_log/log/snap_*.parquet`. They have model_p but no cal_p. Only NCAAB cal there is price-free (reliability buckets); NBA/NHL cal would need the ask. Reported as model_p drift, labeled "not cal_p".

## Leg construction (primary)
- Rows with bid, ask, cal_p present and logged_at < tip.
- Leg = (ticker, side). Group rows by exact `model_generated`. Keep groups with >= 2 rows; per leg keep the group with the longest span (last logged_at - first logged_at); ties: later group.
- first = earliest row, last = latest row in that group.
- mid = (bid + ask) / 2. Drop legs where bid <= 0 or ask >= 1 at first or last (empty/placeholder book).
- Gap filter: |cal_p_first - mid_first| >= 0.05.
- Target p = cal_p at the first log.
- Cluster = game_id (sport-scoped).

## Statistic
- y = mid_last - mid_first; x = cal_p_first - mid_first.
- Closure = OLS slope with intercept of y on x.
- Game-clustered percentile bootstrap, 2,000 draws, seed 20261203 (resample games with replacement). Report 95% CI primary; 90% CI alongside for comparability with Exp 201.

## Placebos (computed inside each bootstrap draw on the same resampled legs)
- P1 Exp 201 replication (PRIMARY placebo): replace the target with the sport-slice mean of mid_first (constant, no model info). x_P1 = mean(mid_first) - mid_first.
- P2 Ideas Bot spec: target = cal_p of a random other eligible leg in the same sport (one derangement per draw, seeded). x_P2 = cal_p_other - mid_first.
- P3 shuffled-gap: x_P3 = a random permutation of the leg's own gaps (cal_p_first - mid_first); expected ~0, sanity check only.
- "Above placebo" = closure - P1 > 0 with the 95% CI of (closure - P1) above 0; P2 reported the same way.

## Pass rule (per sport)
closure > 0.2 AND 95% CI lower bound > 0 AND closure above P1 (CI of difference > 0) AND >= 100 games.

## Pre-declared sensitivities (descriptive, cannot rescue a fail)
- S1: clean books only, spread <= 0.10 at first and last.
- S2: span >= 3 h (Exp 201's minimum).
- S3: target = model_p instead of cal_p (price-free target for NBA/NHL), same gap filter on model_p.
- S4: quote-time snapshots, model_p target, same rules (exact model_generated_utc).

## Labels
n_days < 14 -> TOO SHORT. Games < 100 -> cannot pass. Paper only; no live change.
