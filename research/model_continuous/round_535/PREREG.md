# Round 535 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-26 PT
**Work item:** Priority queue (a) / queue-top HARD RULE 2026-12-26 PT option (1) — full-season multi-season walk-forward **non-linear LightGBM residual challenger** against a calibrated closing-market logit baseline on the **NHL player-props contract panel** (`research/freebuff_runs/fs_nhl_contracts_features.parquet`), both markets (`player_points`, `player_shots_on_goal`), seasons 2023-24 → 2026-27 (bookmaker-close proxy).

## Queue assignment check (before scoring)

- No OPEN `## CURRENT` item is scoreable with new data this round.
  - CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
  - CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
  - CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked (standing orders Coaching lessons, commit `6f7d0d08e`).
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT, 5,267,947 bytes) ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled yet and rescoring Dec 19–25 is forbidden by the 2026-12-22 HARD RULE.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_535/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing was left to finish.

## Pivot rationale (new model class, cross-sport; not a new single raw column)

Rounds 511–530 were 19 straight single-factor linear-logit/Poisson residual tests on NHL skaters, all null against closing consensus (0 promotions). The 2026-12-26 HARD RULE stops narrow NHL skater linear-logit residues and pivots to non-linear GBDT / count-copula decompositions, microstructure shocks, or prospective shadow validation. Round 531 did the NFL player-props GBDT residual (leak-corrected challenger worse) and round 533 did the NBA player-props GBDT residual (challenger worse); round 534 did the post-Dec-18 microstructure shock (null). This round completes the non-linear GBDT residual sweep on a **third sport/market pair not yet tested**: **NHL skater points and shots-on-goal contracts**, using the same calibrated closing-market baseline. The question: do non-linear interactions among strictly-prior skater workload/role/rate features and pregame team/context features extract residual over-probability beyond what the calibrated **closing-market logit** baseline (`logit(market_p) + line`) already prices?

The challenger is LightGBM with fixed, pre-registered hyperparameters (no tuning on test outcomes). The baseline and challenger are fitted separately on each market and fold using training seasons only; test seasons are strictly later. To avoid leakage (cf. round 531 `route_proxy_prior` incident), only columns that are strictly prior-timed (built with `shift(1)` / rolling on shifted values in `fs_nhl_build.py`, or pregame team/context columns) enter the challenger. Current-game columns (`actual`, `y`, `outcome_match`, `actual_book`, `actual_over_decimal`, `actual_under_decimal`, `over_decimal`, `under_decimal`; box current-game `cur_toi`, `cur_pp_toi`, `cur_shifts`, `ppg`, `ev_seconds`, `sh_seconds`, `five_seconds`, `icf`, `iff`, `on_cf`, `on_ca`, `y_*`) are excluded.

## Novelty / prior-look disclosure

- New sample id `nhl_gbdt_nonlinear_residual_fs_wf_2023_2027`; `research/model_continuous/LOOK_LEDGER.jsonl` has **no existing look** on this sample id (planned 3 looks; checked with `look_ledger.check_planned_looks` before opening outcomes).
- Prior exposure (disclosed, not this test): rounds 511–530 tested single linear factors (and one Poisson box-score factor per round) on this same NHL contracts panel (10,275 test rows / 284 games, bookmaker-close proxy), all null; round 530 is the most recent. The Freebuff benchmark `fs_gbdt_nhl.py` (Dec 16 2026) fitted raw XGB/LightGBM on a *selected-leg* panel (738 legs across 2023-24..2026-27, different feature/selection pipeline) and is not this walk-forward all-rows residual contrast. The same prior-timed feature family is used here intentionally as the coach-directed non-linear pivot, not as a new raw column.
- Pre-registration was written after inspecting only schema, row counts, date ranges, missingness rates, key uniqueness, and a 10-row head of columns; **no outcome aggregate, calibration, or performance metric was computed before this file**.

## Data (read-only parquet)

`research/freebuff_runs/fs_nhl_contracts_features.parquet` — **14,298 contract rows**, 389 games, 4 seasons:
- 2023-24: 4,023 rows (103 dates)
- 2024-25: 3,035 rows (96 dates)
- 2025-26: 3,093 rows (92 dates)
- 2026-27: 4,147 rows (14 dates, 2026-10-07..2026-10-20)

Markets: `player_points` 7,572, `player_shots_on_goal` 6,726. One row per `(gid, pid, market, line)` (0 duplicate keys). **Outcome** `y = 1(actual > line)` = over (0 missing; matches `actual > line` on 14,298/14,298 rows). **Market comparator** `market_p` = bookmaker closing over probability (0 missing). `line` (0 missing; half-integer main lines plus a few alt lines), `modal` marks the main line (12,866 true / 1,432 alt). Test rows across the 3 chronological folds = 3,035 + 3,093 + 4,147 = **10,275 rows / 284 games** (96 games per fold).

## Fixed folds (strictly chronological; no test outcome enters any fit, hyperparameter or threshold)

- Fold 1: train `2023-24` → test `2024-25`
- Fold 2: train `2023-24` + `2024-25` → test `2025-26`
- Fold 3: train `2023-24` + `2024-25` + `2025-26` → test `2026-27`

Game (`gid`) sets are disjoint across train/test and between test folds (asserted in code).

## Models (fitted separately per market and fold; training seasons only)

- **Baseline (calibrated closing-market logit):** unpenalized logistic regression
  `y ~ 1 + logit(market_p) + line`
  fitted on all training-season rows of that market (IRLS).
- **Challenger (non-linear GBDT residual model):** LightGBM binary classifier on the fixed feature list below, with **time-based inner-series early stopping** on the most recent training season:
  - Inner-validation size: `n_val = max(1, ceil(0.20 * number of distinct dates in the most recent training season))`, and validation = the last `n_val` distinct dates in that season.
  - Fold 1 inner split: inner-train = 2023-24 dates strictly before the last `n_val` distinct 2023-24 dates; inner-validation = those last `n_val` dates.
  - Fold 2 inner split: inner-train = all 2023-24 rows + 2024-25 dates strictly before the last `n_val` distinct 2024-25 dates; inner-validation = those last `n_val` 2024-25 dates.
  - Fold 3 inner split: inner-train = all 2023-24 + 2024-25 rows + 2025-26 dates strictly before the last `n_val` distinct 2025-26 dates; inner-validation = those last `n_val` 2025-26 dates.
  - Fit with `n_estimators=2000`, `learning_rate=0.03`, `early_stopping_rounds=50`, `metric='binary_logloss'`, record `best_iteration`. **Refit** on **all** training-season rows of that market with `n_estimators=best_iteration` and the same other parameters. Predict only the test-season rows.
  - Fixed LightGBM parameters (no tuning on test outcomes): `objective='binary'`, `num_leaves=15`, `min_child_samples=100`, `subsample=0.8`, `subsample_freq=1`, `colsample_bytree=0.7`, `reg_lambda=10.0`, `min_split_gain=0.0`, `random_state=20261237`, `bagging_seed=20261237`, `feature_fraction_seed=20261237`, `n_jobs=1`, `deterministic=True`, `force_col_wise=True`, `verbose=-1`.

## Fixed challenger feature list (pre-registered before outcomes)

**Pregame market (4):**
`m_logit = logit(market_p)`, `line`, `modal` (0/1), `books`.

**Own-team pregame context (33):**
`pos_D`, `home`, `rest`, `b2b`, `three_in_four`, `tz_shift`, `east_shift`, `travel_km`, `trip_idx`, `homecoming`, `backup`, `goalie_b2b`, `g_workload`, `pdo10`, `sh10`, `shot_minus_goal`, `comeback`, `pull_secs`, `en_gf`, `en_ga`, `ppg_for`, `ppg_against`, `pens_drawn`, `block_rate`, `hits`, `fo_pct`, `miss_toi_F`, `miss_toi_D`, `bottom_share`, `rink_sog`, `divisional`, `close_p_ml`, `close_tot`.

**Opponent pregame context (31):**
`opp_rest`, `opp_b2b`, `opp_three_in_four`, `opp_tz_shift`, `opp_east_shift`, `opp_travel_km`, `opp_trip_idx`, `opp_homecoming`, `opp_backup`, `opp_goalie_b2b`, `opp_g_workload`, `opp_pdo10`, `opp_sh10`, `opp_shot_minus_goal`, `opp_comeback`, `opp_pull_secs`, `opp_en_gf`, `opp_en_ga`, `opp_ppg_for`, `opp_ppg_against`, `opp_pens_drawn`, `opp_block_rate`, `opp_hits`, `opp_fo_pct`, `opp_miss_toi_F`, `opp_miss_toi_D`, `opp_bottom_share`, `opp_rink_sog`, `opp_divisional`, `opp_close_p_ml`, `opp_close_tot`.

**Strictly-prior team and player form (37):**
`n_prior`, `team_rest_roll`, `team_gf10`, `team_ga10`, `team_sog_f10`, `team_sog_a10`, `opp_team_gf10`, `opp_team_ga10`, `opp_team_sog_f10`, `opp_team_sog_a10`, `player_rest`, `toi_prior`, `pp_toi_prior`, `pp_share_prior`, `shifts_prior`, `ppg_prior`, `pp_unit_prior`, `pp_unit_seconds_prior`, `toi_prior3`, `pp_toi_prior3`, `pp_share_prior3`, `toi_trend`, `pp_share_trend`, `goal_rate60_prior`, `goal_rate60_prior3`, `goal_rate60_career`, `assist_rate60_prior`, `assist_rate60_prior3`, `assist_rate60_career`, `point_rate60_prior`, `point_rate60_prior3`, `point_rate60_career`, `sog_rate60_prior`, `sog_rate60_prior3`, `sog_rate60_career`, `has_pp_history`, `pp_unit_share_prior`.

(Total unique features = 4 + 33 + 31 + 37 = 105; exact count printed by the script from the fixed list.)

## Leakage audit (mechanical, before any model fit)

Before fitting, compute for every included feature: Pearson `r` with current-game `actual` and `y`; exact-match fraction with `actual`, `y`. **Drop (write a PREREG_CORRECTION and rerun) any feature that triggers:**
- `|r| > 0.95` with `actual` or `y`, or
- binary feature (`<= 2` unique values) with exact-match `> 0.95` with `y`, or
- continuous feature (`> 2` unique values) with exact-match `> 0.99` with `actual`.

Also merge the box panel `research/freebuff_runs/fs_nhl_dataset.parquet` on `(gid, pid)` and check `toi_prior` vs current-game `cur_toi` and `sog_rate60_prior` vs current-game `y_sog`: flag exact-match `> 0.99` (a true prior feature should not exactly reproduce the current game). No feature change is allowed after test outcomes are opened.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `player_points_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline), all `player_points` test rows across all 3 folds; negative = challenger better.
2. `player_sog_dBrier_vs_cal_market` — same for `player_shots_on_goal`.
3. `pooled_dBrier_vs_cal_market` — same, both markets pooled.

Inference: 2,000-draw game-cluster (`gid`) percentile bootstrap (seed 20261237); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold rows, main-line-only slices (`modal==True`), per-line and position (`pos_D`) slices are **descriptive only** and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of result; this panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. A market edge would require a negative ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 in at least one market and a negative sign in all 3 folds, and would still need a separate real-Kalshi OOS test. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
