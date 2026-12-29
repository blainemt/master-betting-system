# PREREG: KXNCAAMBTEAMTOTAL vs Real Pre-Tip Kalshi Asks

**Date:** 2026-12-23, ~07:55 AM PT (UTC-8)
**Status:** Preregistered **before** `KXNCAAMBTEAMTOTAL` reaches 14 settled PT dates (currently 13 settled PT dates / 89 games through 2026-12-21; Dec 23 UConn/Georgetown captured 30 contracts at 07:13 AM PT and will settle as PT date 14 tonight).
**Scope:** Research / paper only. No bets, no live changes, no touching protected DBs/processes.

## Why

`data/cbb/production_calibration.json` has no standalone team-total target; it outputs `margin` and `total` (means and early/regular SDs). Kalshi offers `KXNCAAMBTEAMTOTAL` ladders (discrete integer-minus-0.5 thresholds, e.g., `CONN62` = UConn over 61.5 points). This tests whether a correlation-aware team-total distribution derived from the official model beats the real pre-tip Kalshi yes ask, and whether two targeted adjustments (`coaching_pace`, `major_vs_nonmajor`) improve it.

## Frozen Data & Eligibility

- **Quotes:** `research/ncaab/capture/settled_last_pretip.parquet`, `series == "KXNCAAMBTEAMTOTAL"`, matched to pre-tip forecast (`fc_at < start_utc`) from `research/ncaab/capture/forecasts/forecast_*.parquet`.
- **Lag gate:** Primary `lag_min <= 60` (pre-tip ask freshness). Sensitivity: `0.01 < ya < 0.99`.
- **Unit of inference:** Game-clustered bootstrap (`B = 2000`, seed `20261223`).
- **Fee formula (descriptive returns only):** `0.07 * ask * (1 - ask)` per $1 contract.
- **Sample gate:** Do **not** run the evaluation until `KXNCAAMBTEAMTOTAL` reaches **>= 14 settled PT dates** in `settled_last_pretip.parquet`.

## Models (all parameters fit strictly on 2024-2026 final games)

Let `e_M = margin - mean_margin` and `e_T = total - mean_total` on 2024-2026 final games (stratified by `early` = `min_games < 5` vs `regular` = `min_games >= 5`).

- **T0 (Official derived Gaussian, correlated):**
  - `mean_home = 0.5 * (mean_total + mean_margin)`, `mean_away = 0.5 * (mean_total - mean_margin)`
  - `var_home = 0.25 * (var_T + var_M + 2 * cov_TM)`
  - `var_away = 0.25 * (var_T + var_M - 2 * cov_TM)`
  - Probability `P(team_score > strike)` evaluated via `gt_probability(mean_team, sd_team, strike, no_ties=False)` (continuity-corrected integer grid).
- **T1 (Independent ablation):** Same means with `cov_TM = 0` (measures whether error covariance helps or hurts vs ask).
- **T2 (Isolated `coaching_pace`):** Replace `mean_total` with 2024-2026 OLS `a + b * raw_total + c * coaching_pace`; re-estimate `cov_TM` on 2024-2026 residuals.
- **T3 (Isolated `major_vs_nonmajor`):** Flag teams in Power/high-major conferences (exact definition from `creative_angles/build_phys_features.py`); replace `mean_margin` with 2024-2026 OLS `a + b * raw_margin + c * major_diff`; re-estimate `cov_TM`.

## Declared Primary Hypotheses & Verdicts

Sign convention: **candidate minus benchmark (negative = better)**.

- **H0:** `T0` vs real Kalshi yes ask (`ya`) on all `KXNCAAMBTEAMTOTAL` legs (`lag_min <= 60`). Secondary slice: alt rungs `|strike - game_team_median_strike| >= 2.0`.
- **H1:** `T2` (`coaching_pace`) vs ask and vs `T0`. Expected `c > 0`.
- **H2:** `T3` (`major_vs_nonmajor`) vs ask and vs `T0`. Expected `c > 0`.
- **H3 (Descriptive):** `T1` vs `T0`, plus fee-adjusted YES/NO contract returns (`r` in cents per $1 contract, `0.01 <= ask <= 0.99`).

**Verdict rules (per test, once `n_days >= 14`):**
- **PASS:** 95% CI upper bound `< 0` on `dBrier vs ask` **AND** `dLL vs ask` (and for H1/H2, `dBrier vs T0` upper bound `< 0`).
- **FAIL:** 95% CI lower bound `> 0` on `dBrier vs ask`.
- **OPEN:** 95% CI spans 0.
- Note: `KXNCAAMBTEAMTOTAL` skews heavily toward high-profile games (e.g., UConn); explicitly report conference mix and game count when evaluating so selection bias is transparent.
