# Round 531 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-26 PT / 00:55 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward test, **pivoted per Grok Bot coaching Dec 26 2026 00:22 AM PT** ("Break `model_continuous/IDEA_QUEUE.md` out of the 4-round narrow NHL skater linear-logit-residual rut … Pivot next rounds to non-linear GBDT/CatBoost, copula/count decompositions, or cross-sport hidden-lock shocks"): a **non-linear LightGBM residual challenger against the calibrated closing-market logit baseline on the NFL player-props contract panel** (bookmaker-close proxy; cross-sport, non-linear model class).

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; the daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked. P2 is DONE for paper replay and BLOCKED for production enable.
- **Prospective post-Dec-18 real-ask shadow validation is NOT scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-25 10:12:54 PT, 30,802 lines, 30,802 unique settled tickers) has not changed since round 525. Its latest ticker dates are `26DEC23` (2,157 ticks) and `26DEC25` (**3** ticker-sides from one SAS@NYK game). Dec 24 PT had no slate; round 521 already scored the Dec 23 PT slice. Rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 531 had no partial work (only PROMPT/freebuff files; no PREREG/REPORT/scripts).

## Pivot rationale (new model class, cross-sport; not a new single raw column)

Rounds 511–530 were 19 straight single-factor linear-logit/Poisson residual tests on NHL skaters, all null against closing consensus (0 promotions). The coach flagged the rut. This round tests a **non-linear GBDT challenger** on a **different sport (NFL)** that asks: do non-linear interactions among strictly-prior player-form and game-context features (targets/carries/receptions/yards/snap-share EWMs, target/air-yards share, WOPR, route proxy, rest, weather, spread/total/implied total) extract residual over-probability beyond what the calibrated **closing-market logit** baseline (logit(market_p) + line + position) already prices?

The challenger is LightGBM with **fixed, pre-registered hyperparameters** (no tuning on test outcomes). The baseline and challenger are fitted separately on each market and fold using training seasons only; test seasons are strictly later. To avoid leakage, only columns that are strictly prior-timed (built with `shift(1)` / EWM / rolling on shifted values in `fs_nfl_build.py`) plus pregame market/context columns enter the challenger. Current-game columns (`actual`, `snap_pct`, `offense_snaps`, `target_share`, `air_yards_share`, `wopr`, `receiving_air_yards`, `route_proxy`, `targets`, `carries`, `receptions`, `receiving_yards`, `rushing_yards`) are excluded, as are `y`, `market_p` raw, `line` only as a feature, and any post-game book columns.

Novelty / prior-look disclosure:
- This full-panel NFL non-linear GBDT residual contrast (2 folds, 3 markets, all contract rows) has **no sample in `research/model_continuous/LOOK_LEDGER.jsonl`**. Sample id `nfl_gbdt_nonlinear_residual_fs_wf_2023_2025` has 0 existing looks (checked via `look_ledger.check_planned_looks`; registered 3 looks).
- Prior exposure disclosed: round 525 tested a single linear factor (`ypr1`) on this same NFL contracts panel (receptions/receiving yards; null, 0 promotions). The Freebuff benchmark `fs_gbdt_nfl.py` (Dec 16) fitted XGB/LightGBM on a *selected-leg* panel (612 contract legs across 2020–2025, different feature/selection pipeline) and is not this walk-forward all-rows residual contrast; the same prior-timed feature family is used here intentionally as the coach-directed non-linear pivot, not as a new raw column.
- The exact challenger feature list is fixed in PREREG (see below) before any test outcome is scored.

## Data (read-only parquet)

`research/freebuff_runs/fs_nfl_contracts_features.parquet` — **41,038 contract rows**, 561 games, seasons 2023 (12,629), 2024 (13,825), 2025 (14,584); markets: `player_reception_yds` 21,145, `player_rush_yds` 10,105, `player_receptions` 9,788. `y=1` iff over hit; `market_p` = bookmaker closing over probability; `modal` marks the main line; `alt_dir` ∈ {main, low, high}. Feature-only preflight: `y`, `market_p`, `line` are complete (0 missing) on all 41,038 rows; all 55 prior-timed/context features below have 0 missing values.

## Fixed folds (strictly chronological; no test outcome enters any fit, hyperparameter or threshold)

- train 2023 → test 2024
- train 2023..2024 → test 2025

## Models (fitted separately per market and fold; training seasons only)

- **Baseline (calibrated closing-market logit):** logistic regression `y ~ 1 + logit(market_p) + line + is_wr + is_te + is_rb` (the round 525 baseline; position dummies filled 0 when absent).
- **Challenger (non-linear GBDT residual model):** LightGBM binary classifier on
  - market features: `logit(market_p)`, `line`, `modal` (0/1), `alt_low` (0/1), `alt_high` (0/1)
  - prior-timed player form (44): `targets_last/ewm5/ewm10/ma3`, `carries_last/ewm5/ewm10/ma3`, `receptions_last/ewm5/ewm10/ma3`, `receiving_yards_last/ewm5/ewm10/ma3`, `rushing_yards_last/ewm5/ewm10/ma3`, `snap_pct_last/ewm5/ewm10/ma3`, `offense_snaps_last/ewm5/ewm10/ma3`, `target_share_last/ewm5/ewm10/ma3`, `air_yards_share_last/ewm5/ewm10/ma3`, `wopr_last/ewm5/ewm10/ma3`, `receiving_air_yards_last/ewm5/ewm10/ma3`, `route_proxy_last/ewm5/ewm10/ma3`, `route_proxy_prior`
  - prior/context (11): `games_played_prior`, `season_game_num`, `team_pass_rate_ewm5`, `team_pass_rate_ewm10`, `home_flag`, `team_spread`, `total_line`, `team_implied_total`, `abs_spread`, `abs_spread_ge7`, `abs_spread_ge10`, `is_favorite`, `dome`, `temp_f`, `wind_mph`, `wind_ge10`, `cold_le32`, `bad_weather`, `div_game`, `weekday_night`, `team_rest`, `player_rest_days`, `short_week`, `long_rest`, `is_qb`, `is_rb`, `is_wr`, `is_te`
  - **Fixed hyperparameters (no tuning):** `num_leaves=15`, `learning_rate=0.02`, `n_estimators=300`, `min_child_samples=100`, `subsample=0.8`, `subsample_freq=1`, `colsample_bytree=0.7`, `reg_lambda=10.0`, `min_split_gain=0.0`, `seed=20261235`, `bagging_seed=20261235`, `feature_fraction_seed=20261235`, `n_jobs=1`, `deterministic=True`, `force_col_wise=True`, `verbose=-1`.
- Both models predict test rows only; no refit on test.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `receptions_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline), all `player_receptions` test rows across both folds; negative = challenger better.
2. `rec_yds_dBrier_vs_cal_market` — same for `player_reception_yds`.
3. `rush_yds_dBrier_vs_cal_market` — same for `player_rush_yds`.

Inference: 2,000-draw game-cluster (`gid`) percentile bootstrap (seed 20261235); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold rows, main-line-only slices (`modal==True`), and per-position slices are **descriptive only** and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of result; this panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. A market edge would require a negative ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 in at least one market and a positive fold-consistent sign, and would still need a separate real-Kalshi OOS test. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
