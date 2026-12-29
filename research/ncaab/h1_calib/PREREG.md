# PREREG: First-Half (1H) Distributional Calibration — Heteroskedasticity, Student-t Tails, and Covariates

**Date:** 2026-12-23, ~07:55 AM PT (UTC-8)
**Status:** Preregistered **before** fitting or scoring any calibration candidate.
**Scope:** Research / paper only. No bets, no live model edits, no touching protected DBs/processes.

## Motivation

In `research/ncaab/h1_look/RESULTS.md` (Dec 22, 2026), `KXNCAAMB1HSPREAD` and `KXNCAAMB1HTOTAL` were at statistical parity with the real pre-tip Kalshi yes ask (`OPEN`: `+0.00009` and `-0.00009` Brier vs ask), much closer than full-game markets (`SPREAD +0.0142`, `TOTAL +0.0058`, both `FAIL`). In that 190-game Kalshi slice, empirical 1H total residual SD was `10.79` vs official predicted `10.07`.

The official 1H model (`research/cbb/model.py`, `data/cbb/production_calibration.json`) uses:
- Mean: linear in `raw_margin` (`h1_margin`) or `raw_total` (`h1_total`) only (no `predicted_tempo`, no `neutral`).
- Scale: binary Gaussian SD (`early` if `min_games < 5`, else `regular`), ignoring heteroskedasticity across expected scoring pace, mismatch size, or smooth team-experience decay, and assuming Gaussian (thin) tails on alt ladders.

This tests whether fixing 1H distributional calibration (fit **strictly on 2024-2026** final games) improves (A) 2027 out-of-sample actuals scoring and (B) real pre-tip Kalshi ask pricing on `KXNCAAMB1HSPREAD`, `KXNCAAMB1HTOTAL`, and `KXNCAAMB1H`.

## Training & Evaluation Data

- **Training (fit ONLY here):** Final games with `season in {2024, 2025, 2026}` from `research/ncaab/capture/forecast_scratch/features.parquet` with non-null `raw_margin`, `raw_total`, `min_games`, `predicted_tempo`, `neutral`, `h1_margin`, `h1_total`.
- **OOS Actuals (Eval A):** Final games with `season == 2027` in `features.parquet` (excluding any non-final rows). Note: prior-to-game predictions in `features.parquet` are strictly as-of (`before = sg[sg.game_day < day]`).
- **OOS Kalshi Asks (Eval B):** `research/ncaab/capture/settled_last_pretip.parquet` merged to latest pre-tip forecast (`fc_at < start_utc`) from `forecast_*.parquet`, `lag_min <= 60`. Series: `KXNCAAMB1HSPREAD`, `KXNCAAMB1HTOTAL`, `KXNCAAMB1H`.
  - Alt-rung slice: `|strike - game_series_median_strike| >= 2.0`.
  - Extreme-tail slice (descriptive): `ya <= 0.15` or `ya >= 0.85`.
  - Sensitivity: `0.01 < ya < 0.99`.

## Candidate Models (all fit strictly on 2024-2026)

Let `y_M = h1_margin`, `y_T = h1_total`. Standardize covariates using 2024-2026 training mean/SD only.

- **C0 (Official Baseline):** Official `mean_h1_*`, `sd_h1_*` (binary `min_games < 5`), Gaussian continuity-corrected `gt_probability(..., no_ties=False)` (and `eq_probability` for `TIE`).
- **C1 (Heteroskedastic Gaussian SD):** Keep official mean fixed; fit log-linear SD by Gaussian MLE on 2024-2026 residuals:
  - `h1_total`: `log(sd) = b0 + b1 * I(min_games < 5) + b2 * z(raw_total) + b3 * min(min_games, 15) / 15`
  - `h1_margin`: `log(sd) = b0 + b1 * I(min_games < 5) + b2 * z(|raw_margin|) + b3 * min(min_games, 15) / 15`
- **C2 (Student-t tails, official early/regular scale):** Keep official mean fixed; fit Student-t `df` (bounded `[2.5, 200]`) and global scale multiplier `k` jointly by MLE on 2024-2026 standardized residuals `(y - mean_off) / sd_off`. Evaluate discrete probabilities via Student-t CDF at continuity-corrected cutpoints (`strike + 0.5` for `>`, `[-0.5, +0.5]` for 1H `TIE`).
- **C3 (Heteroskedastic Student-t):** Fit `(b0, b1, b2, b3, df)` jointly by Student-t MLE on 2024-2026 residuals using the exact C1 log-scale covariate spec.
- **C4 (Covariate Mean + Official SD):** OLS on 2024-2026 for mean adding `neutral` and `predicted_tempo`:
  - `h1_total ~ 1 + raw_total + predicted_tempo + neutral`
  - `h1_margin ~ 1 + raw_margin + neutral + raw_margin:neutral`
  Recompute residual `early`/`regular` Gaussian SDs on 2024-2026.

## Primary Tests & Verdict Rules

Sign convention: **candidate minus benchmark (negative = better)**. Game-clustered bootstrap (`B = 2000`, seed `20261223`).

1. **Eval A (2027 actuals, no Kalshi ask):** Mean per-game discrete negative log-likelihood (`NLL`) and CRPS-equivalent / z-score SD calibration (`Var(z)` vs 1.0, plus residual SD by `min_games` bucket `0-4, 5-8, 9+` and predicted-SD tercile). Compare C1..C4 vs C0 (`dNLL_2027`).
2. **Eval B (Kalshi asks, `lag_min <= 60`):** For each of `C1..C4` on `KXNCAAMB1HSPREAD` and `KXNCAAMB1HTOTAL` (plus `KXNCAAMB1H` for margin models C1–C4):
   - Report `dBrier vs ask`, `dLL vs ask`, `dBrier vs C0`, `dLL vs C0`, each with 95% game-clustered CI.
   - **PASS (edge vs ask):** `n_days >= 14` AND 95% CI upper bound `< 0` on `dBrier vs ask` AND `dLL vs ask` AND `dBrier vs C0`.
   - **BEAT_OFF (calibration improvement only, not yet edge vs ask):** 95% CI upper bound `< 0` on `dBrier vs C0` while `dBrier vs ask` CI spans 0 (`OPEN`) or exceeds 0 (`FAIL`).
   - **FAIL (vs ask):** 95% CI lower bound `> 0` on `dBrier vs ask`.
   - **OPEN (vs ask):** 95% CI spans 0 on `dBrier vs ask`.

## Multiplicity Note

4 candidates × 2 primary Kalshi markets = 8 primary vs-ask comparisons (plus 4 on `KXNCAAMB1H`). Any marginal single-cell result will be labeled thin and verified for sign consistency across 2027 actuals NLL, alt rungs, and early/late date halves before claiming anything.
