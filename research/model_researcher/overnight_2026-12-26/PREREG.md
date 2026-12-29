# MR-80 Preregistration — B-MKT-06 (Intra-Ladder Monotonicity & LOO Residual) + B-MKT-09 (Non-Linear Market-Residual GBDT Calibration)

**Date:** 2026-12-26 ~01:00 AM PT  
**Author:** Model Researcher (overnight deep pass)  
**Dataset:** `/tmp/mr_overnight_20261226/qtl_graded_near_tip.parquet` — 73,108 graded pre-tip Kalshi ticker-sides (`5–60 min` pre-tip, closest to `30 min`), 4 sports (NBA, NCAAB, NHL, NFL), 18 PT dates (Dec 3–25, 2026).

## Pre-registered Hypotheses (two-sided, strict zero-leakage)

### H1 — Intra-Ladder Coherence & LOO Monotone Residual (`B-MKT-06`)
Within every `(game_key, series, player_or_team, side)` ladder having `>= 3` quoted rungs near tip:
1. **Exact monotonicity violations:** rungs where `ask_YES(L_high) > ask_YES(L_low)` or `ask_NO(L_low) > ask_NO(L_high)` (strict arbitrage / stale-rung indicator).
2. **Leave-One-Rung-Out (LOO) monotone interpolation residual:** for interior rungs `j`, compute linear interpolation of neighbor midpoints `p_loo = interp(L_j; L_{j-1}, L_{j+1})` using strictly same-timestamp neighbor quotes on the same ladder, and define `ladder_resid = p_loo - ask`.
- **Test cells:** `ladder_resid >= +0.02`, `>= +0.03`, `>= +0.05`, overall and in late holdout (`>= Dec 16`), and by sport.
- **Economic metric:** exact Kalshi taker ROI with ceil fee `fee(a) = ceil(0.07 * a * (1 - a) * 100) / 100`, `cost = ask + fee(ask)`, `profit = (y - cost) / cost`.

### H2 — Non-Linear Market-Residual HistGBDT (`B-MKT-09`)
Strict expanding chronological walk-forward: for each test PT date `d >= 2026-12-10` (with strict late holdout `d >= 2026-12-16`), fit `HistGradientBoostingClassifier(max_iter=150, max_depth=4, min_samples_leaf=80, l2_regularization=5.0, learning_rate=0.05)` on all strictly prior dates `< d` using ONLY pre-tip causal features:
- `logit(mid)`, `ask`, `bid`, `spread = ask - bid`, `log1p(volume)`, `log1p(open_interest)`, `book_imb = (bid_sz - ask_sz)/(bid_sz + ask_sz + 1)`, `main_line_rank`, `ladder_resid_loo` (0 if unavailable), `model_minus_mid` (causal `model_age_min >= 0`, else NaN), `proj_minutes`, `is_yes`, `sport_code`, `market_type_code`.
- **Primary calibration metrics:** OOS `dB_vs_ask = Brier(p_gbdt) - Brier(ask)`, `dB_vs_mid = Brier(p_gbdt) - Brier(mid)`, `dB_vs_model = Brier(p_gbdt) - Brier(model_p)`, and `dLL_vs_mid` overall, by sport, in late holdout (`>= Dec 16`), and in targeted problem buckets (`NBA 95%+`, `NBA game lines`, `NCAAB game lines`, `NFL 80–90%`, `NBA low proj_minutes <= 24 YES props`).
- **Primary economic gate:** taker ROI after exact ceil fee at `p_gbdt - cost >= 0.01, 0.02, 0.03, 0.05` (all OOS dates and late holdout `>= Dec 16`).

## Promotion & Statistical Bars
- **Clustered uncertainty:** 95% bootstrap CIs (B=2000) clustered by `game_key` AND by `tip_pt` date.
- **Multiple testing:** Benjamini-Hochberg FDR `q_BH` across all tested economic cells.
- **Promotion bar (economic):** positive taker ROI after ceil fees with BOTH game-clustered and date-clustered 95% CI lower bounds `> 0`, `q_BH <= 0.05`, `n >= 100`, and positive point estimate in the late holdout (`>= Dec 16`).
- **Deployable-calibration-fix bar:** OOS `dB_vs_mid < 0` AND `dB_vs_model < 0` with game-clustered 95% CI upper bound `< 0` in BOTH full walk-forward and late holdout (`>= Dec 16`).
