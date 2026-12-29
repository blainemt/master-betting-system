# Preregistration — NCAAB Rest Differential & Roster-Continuity Drift (`scout-2026-12-02-144`, `147`)

- **Written before**: any outcome joining, regression fitting, grid search, or 2026-27 scoring.
- **Author**: Codex Manager (Grok paper-only run during Codex outage).
- **Date**: 2026-12-23 PT.
- **Constraints**: Strictly read-only on `data/cbb/` and `research/cbb/`. Zero Kalshi calls, zero live DB reads, zero edits to production model/config/gates/sizing/fills, zero bets/RFQs, no push.
- **Note on remaining queue items**: `scout-2026-12-02-145` (travel/time-zone, needs Census Gazetteer) and `scout-2026-12-02-146` (new-coach tempo, needs ESPN core coaches API) are left for a subsequent run.

## Inputs (read-only)
- `data/cbb/games.parquet` (2023–2027; final games only for scoring)
- `data/cbb/closing_lines.parquet` (2024–2027 closing spreads & actual American odds)
- `data/cbb/features.parquet` (2023–2026 complete + 2027 through 2026-12-01; used ONLY for parity check)
- `data/cbb/participation.parquet`
- `data/cbb/roster_continuity_2027.csv`, `data/cbb/roster_continuity_snapshots.json` (strictly as-of by UTC cutoff, never backfilled)
- `data/cbb/production_calibration.json` (used to define baseline calibrated margin `cal_margin`)

## Data Split & Parity Check
- Burn-in: `2023` (no prior ratings or continuity).
- Train / diagnostic seasons: `2024, 2025, 2026`.
- Strict holdout: `2026-27` (all completed final games in `games.parquet` through 2026-12-23).
- Clean post-Dec-2 holdout slice: `2026-27` with `game_day >= 2026-12-03`.
- Parity check: extend `RatingEngineCopy` (from `research/codex_manager/ncaab_sigma_prior/run_tests.py`, `BASE_CONFIG`: `retention_floor=0.40, retention_continuity=0.40, prior_games=8.0, home_points=3.2`) through 2026-12-23 and assert exact parity vs `data/cbb/features.parquet` through 2026-12-01 (`max |raw_margin diff| < 1e-8`, `max |min_games diff| == 0`).

## Fixed High-Major Conference List (ESPN conference IDs, written prior to outcomes)
`HIGH_MAJOR_CONFS = {2, 4, 7, 8, 23}` (ACC=2, Big East=4, Big Ten=7, Big 12=8, SEC=23; Pac-12 disbanded after 2024). Any game where both `home_conference` and `away_conference` are in `HIGH_MAJOR_CONFS` is labeled `high_major`; all other D-I games are labeled `other`.

---

## Test 1 — `scout-2026-12-02-144`: NCAAB Rest Differential

### Feature Construction
- Compute each team's previous completed D-I-vs-D-I game date using ET calendar date (`pd.to_datetime(start_utc, utc=True).tz_convert("America/New_York").date()`).
- Primary gap: `gap = (curr_et_date - prev_et_date).days` over completed D-I-vs-D-I games (`final == True`, both `home_conference` and `away_conference` non-null). First game of a season has `gap = NaN` and is excluded from rest tests.
- Sensitivity check: `gap_all` including non-D-I completed games.
- **Primary Flag A**: team has `gap >= 3` (2+ days off) AND opponent has `gap == 1` (played the previous calendar day). Side = rested team. Also split `opp_gap == 0` separately (never pooled silently into Flag A).
- **Sensitivity Flag A2**: `gap >= 3` vs `opp_gap == 2` (1 day off) — diagnostic only.
- **Common-sense Null (Flag N)**: team has `gap >= 4` (3+ days off) AND opponent has `gap == 3` (2 days off).
- **Continuous predictor**: `rest_diff_clip = clip(home_gap - away_gap, -5, 5)`.
- **Signed Flag A**: `flag_a_signed = +1` if home rested & away `gap==1`, `-1` if away rested & home `gap==1`, else `0`.
- Number of rest definitions tried: **3** (`Flag A`, `Flag N`, `rest_diff_clip`), plus 1 sensitivity (`opp_gap==0` check). Primary Bonferroni factor = 2 (`Flag A` ATS, `rest_diff_clip` OLS vs close).

### Outcomes & Inference
1. **(a) ATS vs Closing Spread at Actual Odds**:
   - Closing margin from home perspective: `close_margin = -home_spread`. Pushes excluded.
   - Rested team covers if `rested_actual_margin > rested_close_margin`.
   - Profit per $1 risked uses actual American closing odds (`home_spread_odds` / `away_spread_odds`, fallback `-110` only if missing and explicitly counted).
   - Report `n`, W-L-P, ATS win%, Wilson 95% CI, average break-even implied prob, ROI per $1 with **game-date-clustered bootstrap 95% CI** (`N_BOOT=2000, SEED=20261223`).
   - Report by season (`2024, 2025, 2026`, pooled `2024-26`, holdout `2027`, `2027_post_dec2`) and site (`home_rested`, `away_rested`, `neutral_rested`).
2. **(b) OLS vs Close**:
   - `(actual_margin - close_margin) ~ 1 + rest_diff_clip + neutral + is_conf_game` (and separate model replacing `rest_diff_clip` with `flag_a_signed`).
   - Report home-team-clustered SEs AND date-clustered bootstrap 95% CIs.
3. **(c) OLS vs Model (`cal_margin`) & OOS Model Check**:
   - `(actual_margin - cal_margin) ~ 1 + rest_diff_clip + neutral + is_conf_game` (and `flag_a_signed`).
   - Fit `beta_rest` strictly on `2024–2026`; evaluate adding `beta_rest * rest_diff_clip` to `cal_margin` on `2026-27` holdout (ΔMAE, ΔRMSE, date-clustered bootstrap 95% CI).

### Kill Rule (#144)
- `FAIL_KILL` if:
  1. Pooled `2024–2026` Flag A ATS 95% CI includes 50.0%, OR
  2. Sign of Flag A ATS edge (win% − 50.0%) flips across seasons `2024 / 2025 / 2026`, OR
  3. Effect vanishes (`win% <= 50%` or CI includes 50%) when `opp_gap == 0` is separated from `opp_gap == 1`.
- `PASS` requires clearing all 3 bars above AND positive confirmation on `2026-27` holdout (ATS > 50% and consistent positive `beta_rest` vs model/close).

---

## Test 2 — `scout-2026-12-02-147`: NCAAB Roster-Continuity Drift & Carry-Over Refit

### Part A — Continuity Slope by Season & Game-Number Bucket
- Seasons evaluated: `2024, 2025, 2026` (source: `earlier_games_returning_minutes` + `unknown_league_prior`) and `2027` (source: as-of `current_roster_snapshot` + `unknown_league_prior`, explicitly noted as a different data source).
- Predictor: `cont_diff = home_continuity - away_continuity`.
- Game-number bucket using `min_games = min(home_games, away_games)` (prior completed games in current season, 0-indexed):
  - `1-5`: `min_games < 5`
  - `6-12`: `5 <= min_games < 12`
  - `13+`: `min_games >= 12`
- For each season and bucket (and `high_major` vs `other` split), regress:
  - `(actual_margin - cal_margin) ~ 1 + cont_diff`
  - `(actual_margin - close_margin) ~ 1 + cont_diff` (when closing line exists)
  - Report `n`, slope, home-team-clustered SE, and date-clustered bootstrap 95% CI.
- Also report season-by-season mean `continuity` (high-major vs other) to check whether continuity genuinely fell in 2026/2027.

### Part B — Refit Carry-Over Weights `(a, b)` in `retention = clip(a + b * continuity, 0, 1)`
- Fixed grid (16 pairs, baseline `(0.40, 0.40)` included):
  - `a in [0.20, 0.30, 0.40, 0.50]`
  - `b in [0.00, 0.20, 0.40, 0.60]`
- Strict walk-forward evaluation:
  - For each `(a, b)`, rebuild ratings across `2023–2027` with zero leakage.
  - Fit affine margin calibrator `(intercept, slope)` strictly on `2024–2025` games for that `(a, b)`.
  - Select best `(a, b)` strictly by `2024–2025` MAE (also report `2026` validation MAE to verify stability).
  - Score **baseline `(0.40, 0.40)`** vs **selected `(a*, b*)`** vs **pure-portal `(0.40, 0.00)`** on:
    - `2026` validation (all games, `min_games < 12`)
    - `2026-27` holdout (all games, `min_games < 12`, `2027_post_dec2`)
    - Paired ΔMAE, ΔRMSE with date-clustered bootstrap 95% CIs (`N_BOOT=2000, SEED=20261223`).

### Kill Rule (#147)
- `FAIL_KILL` (no model change) if:
  1. Continuity slope 95% CIs on `(actual_margin - cal_margin)` include `0` in every season and bucket, OR
  2. The `2026` early-season slope (`1-5` or `6-12`) is NOT below the `2024` slope.
- `PASS` requires a clear downward slope trend `2024 -> 2026` with a CI-clear gap AND a lower-`b` candidate `(a*, b*)` selected on `2024–2025` improving `2026` and `2026-27` MAE with bootstrap CI strictly below 0.
