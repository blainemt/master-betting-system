# Round 533 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-26 PT
**Work item:** Priority queue (a) / queue-top HARD RULE 2026-12-26 PT option (1) — full-season multi-season walk-forward **non-linear LightGBM residual challenger** against a calibrated closing-market logit baseline on the **NBA player-props panel** (`research/freebuff_runs/fs_nba_base.parquet`), all 4 markets (points / rebounds / assists / threes), seasons 2023-24 → 2025-26 (bookmaker-close no-vig proxy).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled yet and rescoring Dec 19–25 is forbidden by the 2026-12-22 HARD RULE.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- `research/model_continuous/round_533/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing to finish first.

The 2026-12-26 PT HARD RULE pivots Round 532+ off narrow NHL skater linear-logit residuals to non-linear GBDT / count-copula decompositions, cross-sport hidden-lock shocks, or prospective shadow validation. Round 531 did the NFL GBDT (leak-corrected challenger worse than baseline) and recommended as next full-season work a non-linear GBDT with inner-time-series early stopping and a raw-market comparator on the `fs_nfl_*` / `fs_nba_*` panels. This round does that on the **NBA** panel.

## Novelty / prior-look disclosure

- New sample id `nba_gbdt_nonlinear_residual_fs_wf_2023_2026`; `research/model_continuous/LOOK_LEDGER.jsonl` has **no existing look** on this sample id (planned 3 looks, checked with `look_ledger.check_planned_looks` before opening outcomes).
- Prior exposure (disclosed, not this test): `research/freebuff_runs/fs_nba_eval.py` (Dec 16 2026) ran a walk-forward **logistic** main-line model and alt-line logistic model on this same panel with a narrower feature set; `research/freebuff_runs/fs_gbdt_nba_legs.csv` (Dec 16 2026) is a Freebuff GBDT benchmark on a *selected-leg* panel, not this all-rows residual contrast; `xres025/xres026/xres030/fbq166` used related prior-only NBA prop features on Kalshi leg panels. None is the pre-registered non-linear residual contrast below.
- Pre-registration was written after inspecting only schema, row counts, date ranges, missingness rates, key uniqueness, and a 10-row head of columns; **no outcome aggregate, calibration, or performance metric was computed before this file**.

## Data (read-only parquet)

`research/freebuff_runs/fs_nba_base.parquet` — **73,943 rows**, 1,297 games, 3 seasons: 2023-24 (24,712 rows; 2023-10-24..2024-04-14), 2024-25 (25,256; 2024-10-22..2025-04-13), 2025-26 (23,975; 2025-10-21..2026-04-12). Markets: `player_points` 19,347, `player_rebounds` 19,146, `player_assists` 18,195, `player_threes` 17,255. One row per `(gid, pid, market, stat)` (0 duplicate keys); every `gid` maps to exactly one season. Half-integer main lines only (integer lines were dropped in `fs_nba_build.py`).

- **Outcome** `y = 1(actual > line)` = `over` (0 missing).
- **Market comparator** `market_p = nv_over` (bookmaker closing consensus no-vig over probability; 0 missing; range 0.0507–0.7099).
- `line` (0 missing). `y` and `market_p` complete on all 73,943 rows.

## Fixed folds (strictly chronological; no test outcome enters any fit, hyperparameter or threshold)

- Fold 1: train `2023-24` → test `2024-25`
- Fold 2: train `2023-24` + `2024-25` → test `2025-26`

## Models (fitted separately per market and fold; training seasons only)

- **Baseline (calibrated closing-market logit):** unpenalized logistic regression
  `y ~ 1 + logit(nv_over) + line`
  fitted on all training-season rows of that market (IRLS).
- **Challenger (non-linear GBDT residual model):** LightGBM binary classifier on the fixed feature list below, with **time-based inner-series early stopping** on the most recent training season:
  - Inner-validation size: `n_val = max(1, ceil(0.20 * number of distinct dates in the most recent training season))`, and validation = the last `n_val` distinct dates in that season.
  - Fold 1 inner split: inner-train = 2023-24 dates strictly before the last `n_val` distinct 2023-24 dates; inner-validation = those last `n_val` dates.
  - Fold 2 inner split: inner-train = all 2023-24 rows + 2024-25 dates strictly before the last `n_val` distinct 2024-25 dates; inner-validation = those last `n_val` 2024-25 dates.
  - Fit with `n_estimators=2000`, `learning_rate=0.03`, `early_stopping_rounds=50`, `metric='binary_logloss'`, record `best_iteration`. **Refit** on **all** training-season rows of that market with `n_estimators=best_iteration` and the same other parameters. Predict only the test-season rows.
  - Fixed LightGBM parameters (no tuning on test outcomes): `objective='binary'`, `num_leaves=15`, `min_child_samples=100`, `subsample=0.8`, `subsample_freq=1`, `colsample_bytree=0.7`, `reg_lambda=10.0`, `min_split_gain=0.0`, `random_state=20261236`, `bagging_seed=20261236`, `feature_fraction_seed=20261236`, `n_jobs=1`, `deterministic=True`, `force_col_wise=True`, `verbose=-1`.

## Fixed challenger feature list (78 columns; pre-registered before outcomes)

**Pregame market (8):**
`m_logit = logit(nv_over)`, `line`, `lead_min`, `nbooks_all`, `has_move` (0/1), `open_minus_line = open_med - line`, `max_span`, `open_lead`.

**Strictly-prior player summary (41):**
`n_prior`, `mean_stat`, `med_stat`, `sd_stat`, `cv`, `z_mean`, `min_mean`, `min_sd`, `pct_min24`, `pct_min20`, `p_min_lt24`, `p_min_lt20`, `prior_over_main`,
`prior_hit_yes_1..6` (6), `prior_miss_yes_1..6` (6), `prior_hit_no_1..8` (8), `prior_miss_no_1..8` (8).

**Pregame context / as-of team traits (26 raw + 4 arch dummies = 29):**
`home`, `rest_days`, `b2b`, `three_in_four`, `four_in_six`, `five_in_eight`, `games_last7`, `travel_miles`, `tz_shift`, `opp_rest_days`, `opp_b2b`, `rest_adv`, `altitude_visitor`, `p_pf36`, `dvp_stat`, `pace_game`, `t_net_rtg`, `ot_net_rtg`, `t_blowout_game`, `t_garbage_game`, `rating_home`, `rating_away`, `spread_proxy_home`, `blowout_proxy`, `blowout_rate_prior`, plus fixed archetype dummies `arch_big`, `arch_creator`, `arch_shooter`, `arch_slasher` (from strictly-prior expanding per-36 archetype; `unknown` = all zeros).

Total challenger features = 8 + 41 + 25 + 4 = **78**.

**Explicitly excluded current-game / post-game / derived-outcome columns:** `actual`, `over`, `min`, `pts`, `reb`, `ast`, `tpm`, `pf_actual`, `min_actual`, `margin_actual`, `blowout_sens`, `starter_pf` (CLOSE_KNOWN target-game starter), `posg_pf` (target-game box-score listed position), all `hit_yes_*`, `hit_no_*`, `alt_line_*`, `p_implied_*`, `z_alt_*`, `prior_hit_*`/`prior_miss_*` are prior rates only, `best_po`, `best_pu`, `po`, `pu`, `move` (all-NaN; replaced by `open_minus_line`), plus identifiers (`event_id`, `gid`, `pid`, `date_et`, `season`, `market`, `stat`, `player`, `team`, `opp`, `h`, `a`).

## Mandatory pre-scoring leakage audit (mechanical; cannot be used to pick features by outcome performance)

Before the walk-forward fit, the scoring script audits every included feature against current-game columns:
1. exact-equality rate with `actual`, `over`, and any `hit_*` column (flag if > 0.50);
2. max |Pearson correlation| with `actual` and with `min` (flag if > 0.95);
3. verify `gid` sets are disjoint across train/test folds and dates are strictly ordered.
Any flagged feature is recorded and **dropped before scoring**, with a written `PREREG_CORRECTION.md` addendum (do not silently keep/drop). The audit is saved in the result JSON.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm); ΔBrier = mean[(p_challenger − y)² − (p_baseline − y)²] on pooled test rows, **negative = challenger better**:
1. `pooled_dBrier_vs_cal_market` — all 4 markets pooled, both folds (primary).
2. `scoring_markets_dBrier_vs_cal_market` — points + threes pooled test rows.
3. `non_scoring_markets_dBrier_vs_cal_market` — rebounds + assists pooled test rows.

Inference: 2,000-draw **game-cluster (`gid`) bootstrap** percentile 95% intervals (seed 20261236); two-sided normal-approximation p from bootstrap SD; Holm across the 3 looks. Per-market and per-fold scores, raw-market Brier (`nv_over` alone), log loss, and tercile descriptives are reported **descriptive only** and not used for the verdict.

**Decision rule:** no promotion of any model, blend, or production code regardless of result; this panel uses vig-free bookmaker closing consensus (`nv_over`), not Kalshi asks. A negative pooled ΔBrier with 95% CI excluding 0 at Holm p ≤ 0.05 and the same sign in both folds would only flag the feature set for a separate real-Kalshi OOS test. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
