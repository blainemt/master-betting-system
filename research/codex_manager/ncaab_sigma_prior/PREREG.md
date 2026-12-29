# PREREG — NCAAB Sigma, Season-Start Prior, Poll Prior, Dated League Average (scout-2026-12-02-150, 151, 154, 155)

- **Registered:** 2026-12-23 PT (before fetching ESPN polls, building post-Dec-1 2026-27 features, fitting any variant, or reading any 2026-27 outcomes/residuals).
- **Source items:** `research/codex_manager/CODEX_WORK_QUEUE.md` (2026-12-02 11:05 PM PT), `research/scout/hypotheses.jsonl` IDs `scout-2026-12-02-150`, `-151`, `-154`, `-155`, `research/web_scout/EQUATIONS_RELAY_2026-12-03.txt`.
- **Constraints:** Read-only on `data/cbb/` and `research/cbb/` (no edits). No Kalshi calls, no live DB reads, no bets/RFQs, no live model/config changes, no push. Outputs stay under `research/codex_manager/ncaab_sigma_prior/`.

## Cohorts & Parity
- **Warmup season:** 2023 (used strictly to seed 2024 preseason ratings, never scored).
- **Train / Fit seasons:** **2024, 2025, 2026** (final box-valid games only). Leave-one-season-out (LOSO) diagnostics reported where applicable.
- **Holdout season:** **2026-27 only** (all final box-valid games in `data/cbb/games.parquet` as of 2026-12-23). Secondary clean-slice reporting: games with `start_utc >= 2026-12-03T00:00:00Z`.
- **Parity check:** Re-implementation of `research/cbb/model.py::RatingEngine` (read-only copy) must match `data/cbb/features.parquet` across 2024–2026 and 2026-27 through `2026-12-01` (max `|raw_margin diff| < 1e-6`, max `|raw_total diff| < 1e-6`, max `|min_games diff| == 0`).
- **Bootstrap:** Date-clustered bootstrap (B=2,000, seed=20261223) over `game_day` for all paired 95% CIs.
- **Wilson intervals:** Standard 95% Wilson score interval (`z = 1.959963984540054`) for reliability bins.

## Test #150 — Heteroskedastic / fat-tailed sigma
- **Baseline:** Production 2-group normal from affine-calibrated `mean_margin` fit on 2024–2026 (`early`: `min_games < 5`, `regular`: `min_games >= 5`, shrinkage weight 100 toward pooled residual variance, `gt_probability(..., no_ties=True)`).
- **Features:** `|mean_margin|`, `nonconf` (1 if `home_conference != away_conference` or either null, else 0), `tot_c = mean_total - mean(train mean_total)`, `early = 1[min_games < 5]`.
- **Models (4 variants total):**
  1. `base_2grp_normal` — baseline 2-group normal.
  2. `het_normal` — Gaussian MLE with `log sigma(x) = a + b*|mean_margin| + c*nonconf + d*tot_c + e*early`.
  3. `hom_t` — Student-t MLE with 2-group `sigma_early, sigma_regular` and single shared `nu > 2.1` (`log(nu - 2.1)` parameterized).
  4. `het_t` — Student-t MLE with `sigma(x) = exp(a + b*|mean_margin| + c*nonconf + d*tot_c + e*early)` and single shared `nu > 2.1`.
- **Probability mapping:** Zero-tie-adjusted `P(margin > 0 | margin != 0) = (S(0.5) - 0) / (1 - (F(0.5) - F(-0.5)))`, matching `gt_probability` continuity correction for both normal and Student-t CDFs.
- **Metrics on 2026-27 holdout:** ML log loss, ML Brier, paired `ΔLL = LL_cand - LL_base` (95% date-cluster CI), and favorite-side reliability bins `[0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1.00]` (N, pred, hit, diff, Wilson 95% CI). Also report LOSO 2024–2026 ML LL.
- **Kill rule:** `PASS` only if a candidate achieves lower 2026-27 ML log loss than `base_2grp_normal` with 95% date-cluster CI upper bound `< 0`, **OR** reduces `[0.80, 1.00]` favorite-side `|mean(p - y)|` by `>= 1.0 pp` without increasing ML LL (point estimate `ΔLL <= 0`). Otherwise `FAIL_KILL`.

## Test #151 — Season-start prior (conference mean target & `prior_games`)
- **Single-change variants on RatingEngine copy (5 total, refit affine margin calibrator strictly on 2024–2026 for each):**
  1. `pg8_global` — baseline (`prior_games=8`, shrink target `0.0`).
  2. `pg8_conf` — shrink target for known teams (`prev_counts >= 8`) = `(1 - retention)` shrunk toward previous-season **conference mean** `(offense, defense)` instead of D-I mean `0.0`; teams use their *current* season's conference if changed; if conference has `< 5` known teams from prior season, fall back to `0.0`. Specifically: `prior_o = retention * prev_o + (1 - retention) * conf_mean_o`, `prior_d = retention * prev_d + (1 - retention) * conf_mean_d`.
  3. `pg4_global` — `prior_games=4`, global target.
  4. `pg12_global` — `prior_games=12`, global target.
  5. `pg16_global` — `prior_games=16`, global target.
- **Metrics:** Fitted affine calibrator `intercept`, `slope` (distance to `1.0`), residual SDs (`early`, `regular`); 2026-27 margin MAE, RMSE, and ML LL overall and on `min_games <= 15` and `min_games < 5`, with paired `ΔMAE` 95% date-cluster CI vs `pg8_global`.
- **Kill rule:** `PASS` only if a single variant improves 2026-27 margin MAE vs `pg8_global` on both `min_games <= 15` and overall with 95% date-cluster CI upper bound `< 0`. Otherwise `FAIL_KILL`.

## Test #154 — Preseason AP poll prior (games 1–10)
- **Data source:** Public ESPN core API `https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/{year}/types/2/weeks/1/rankings/1` for `year in {2024, 2025, 2026, 2027}`, cached politely in `espn_polls/`.
- **Feature:** `poll_score = max(0, 26 - rank)` for ranked 1..25, `0.5` for `others` receiving votes, `0.0` otherwise. `poll_diff = poll_score(home_id) - poll_score(away_id)`.
- **Model (1 coefficient, primary):** On games with `min_games <= 10` and baseline calibrated margin residual `r = margin - mean_margin`, fit OLS `beta` (no intercept) in `r ~ beta * poll_diff` on 2024–2026 (plus LOSO across 2024, 2025, 2026 folds). Also report sensitivity with intercept and `min_games <= 15`.
- **Variant count:** 1 primary specification (`no-intercept, min_games <= 10`); 2 diagnostic sensitivities reported separately.
- **Kill rule:** `PASS` only if (a) `beta > 0` in every available LOSO fold (2024–2026), AND (b) on 2026-27 `min_games <= 10` holdout, adjusted margin `mean_margin + beta * poll_diff` reduces MAE vs baseline with 95% date-cluster CI upper bound `< 0`. Otherwise `FAIL_KILL` (or `PARTIAL_DATA` if ESPN lacks a required year).

## Test #155 — Dated league-average efficiency (vs constant 105.0)
- **Step 1 (diagnostic):** Baseline total residual `total_points - mean_total` by calendar week of season (week index relative to Nov 1 of season-1 year) across 2024–2026 and 2026-27, plus November vs December bias.
- **Step 2 (single-change RatingEngine variant, 1 variant vs baseline):**
  - `eff_asof(season, day)` = weighted average points per 100 possessions across strictly earlier final box-valid games in the current season (`home_score + away_score`) / (`2 * possessions`) * 100, shrunk with prior weight `w0 = 200` games toward the prior season's same-week-of-season average efficiency (falling back to prior season overall average, then `105.0` for 2023).
  - Replace constant `105.0` in both the ridge target `y` and `raw_total` formula with `eff_asof(season, day)`. Keep `prior_games=8`, global target, and tempo unchanged. Refit affine total calibrator on 2024–2026.
- **Metrics:** 2026-27 total MAE, RMSE, bias by week, and Nov-minus-Dec mean residual drift; paired `ΔMAE` 95% date-cluster CI vs baseline `105.0`.
- **Kill rule:** `PASS` only if 2026-27 total MAE improves over baseline `105.0` with 95% date-cluster CI upper bound `< 0` AND `|Nov_bias - Dec_bias|` shrinks. Otherwise `FAIL_KILL`.
