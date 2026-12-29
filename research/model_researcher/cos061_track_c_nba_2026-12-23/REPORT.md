# CoS-061 Track C — NBA Next-Gen Model Architectures & Hard Pass Gate Report

**Date:** 2026-12-23 (PT)  
**Scope:** Prototype and benchmark two non-rolling-average NBA player-prop architectures (**C1: Joint Correlated Game-Script Monte Carlo Simulator** and **C2: Causal Player-Trajectory Kalman State-Space & Regime-Shift Model**), their hybrid (**C1+C2**), and **Market-Anchored Residual** variants (**B1 + C1/C2**) against rolling-average baseline **B0** and closing market **B1**.  
**Live Wiring:** **0 live wiring** (strictly read-only research, `?mode=ro`, no production files touched).  
**Reproducibility:** `SEED=20261223`, `B=2000` game-clustered and date-clustered paired bootstraps, BH & Holm multiplicity adjustments, exact Kalshi taker ceil fee `ceil(7 * ask * (1 - ask)) / 100` (continuous `0.07 * ask * (1 - ask)` alongside). Peak RSS: **640.4 MB**, runtime: **384.7s** (`nice -n 15`, 2 threads).

---

## 1. Hard Pass Gate Verdict

- **Overall Verdict:** **`KILL` (DO NOT PROMOTE; 0 LIVE WIRING)** — **Confidence: High**
- **Lead Counterarguments & Key Findings:**
  1. **Standalone `C1`, `C2`, and `C1+C2` fail BOTH `B0` and `B1` across all three OOS folds (`F1`, `F2`, `F3`):** Without pre-tip lineup/injury/on-off redistribution inputs, boxscore-only generative and state-space models trail closing market `B1` by `+0.01025` to `+0.01577` Brier on full-season walk-forward folds (`p_game = 0.0010`, BH `0.0020`, Holm `0.0180`) and `+0.00689` to `+0.00886` Brier on Dec 3–22, 2026 real Kalshi asks (`F3`).
  2. **`C1+C2` hybrid beats both `C1` and `C2` standalone on both full-season folds (`F1` and `F2`):** Feeding C2's heteroskedastic state-space posteriors into C1's correlated game-script + `ecfa649fb` non-linear asymmetric Q4 blowout + pure left-tail Gamma(6) foul-out MC simulator cuts Brier by `-0.00171` to `-0.00353` and LogLoss by `-0.00759` to `-0.00938` vs either component alone — confirming the joint architecture works mechanically, but is starved of Track A/B pre-tip structural inputs.
  3. **Market-Anchored `B1 + C1/C2` fails the Hard Pass Gate despite tiny directional Brier/LL gains:**
     - Directional `delta_Brier vs B1` is negative in all three folds (`-0.00018` to `-0.00023` in F1, `-0.00030` to `-0.00033` in F2, `-0.00003` to `-0.00009` in F3), reaching BH significance only in F2 (`BH = 0.0216–0.0315`), **failing Holm** (`0.1079–0.1519`), and **crossing zero in F1 and F3**.
     - **Critical confounding check:** Fitted anchor coefficients show intercept `a ∈ [-0.10, -0.03]` and market slope `b_mkt ∈ [1.04, 1.15]`, while residual slope `b_res` is tiny (`0.01–0.07` on `pts`/`ast`/`tpm`, `0.10–0.17` on `reb`). Most of the F1/F2 Brier gain comes from re-calibrating `B1`'s intercept/slope rather than orthogonal `C1`/`C2` alpha.
     - **Real Kalshi taker ROI (`F3`, Dec 3–22, 2026, exact ceil fee) is negative across all models** at `edge > 0pp`: `C1` `-2.23%`, `C1+C2` `-3.53%`, `B1+C1` `-1.96%`, `B1+C2` `-0.61%` (game CI `[-3.47%, +2.09%]`), `B1+C1C2` `-1.16%` (game CI `[-4.28%, +1.94%]`). At `edge > 2pp`, `B1+C2` fires only `n=5` bets and `B1+C1C2` fires `n=1` bet (non-tradeable).

---

## 2. Architectures & Anti-Leakage Verification

- **Datasets & Expanding Walk-Forward Folds (zero `event_id` overlap verified by assertion):**
  - **F1:** Train `2023-24` (`n=24,712`) → Test `2024-25` (`n=25,256`, 439 games, 160 dates) on `research/freebuff_runs/fs_nba_base.parquet` across `pts`, `reb`, `ast`, `tpm` main lines vs closing vig-free book `nv_over` (`B1`).
  - **F2:** Train `2023-24 + 2024-25` (`n=49,968`) → Test `2025-26` (`n=23,975`, 435 games, 159 dates).
  - **F3 (Real Kalshi Asks, Zero-Refit):** Train strictly pre-Dec-3 (`2023-24..2025-26`) → Test Dec 3–22, 2026 settled NBA prop quotes from `research/forward_tracker/log.jsonl` + `results.jsonl` (`n=11,736` unique `(ticker, side)`, 89 games, 15 dates; 100.0% matched to 2026-27 ESPN boxscores in `data/raw/nba_v2/box/` and pre-tip spreads/totals in `data/game_lines.db`). Verified threshold semantics: 36/36 `actual == threshold` settled `yes` (`P(X >= threshold)` for YES, `P(X < threshold)` for NO).
- **C1 (`sim_c1.py`):** 3-layer vectorized float32 Monte Carlo simulator (`M=2000` draws/row) incorporating NBA Specialist PBP stint/scheme domain specs (**commit `ecfa649fb`**):
  1. Fat-tailed Student-t team margin around pre-tip `team_spread_proxy` (fitted `scale ≈ 14.48`, closely matching `ecfa649fb` empirical SD `14.18`) + close-game OT flag + correlated pace.
  2. Non-linear asymmetric Q4 blowout cutoff (`ecfa649fb`: starters keep full Q4 close, cut ~1.53m up 15–19, ~2.79m up 20–24, trailing teams pull earlier) + **pure LEFT-TAIL foul-out stopping-time truncation** (`T_6 ~ Gamma(6, 36/pf36)`, eliminating exposure-confounding endogeneity).
  3. Conditional Gamma-Poisson (Negative-Binomial) integer count draws fit via count MLE on training fold.
  - **Zero-leakage mutation test:** `max_diff = 0.000000000000` when mutating future actuals.
- **C2 (`statespace_c2.py`):** Causal date-by-date Kalman state-space filter tracking latent `(minutes, P_m)` and per-minute `(rate_s, P_r_s)` with adaptive innovation variance jumps `Q_t` on `team_change`, `starter_change`, `gap_days > 7` (injury/layoff return), `new_season`, and `surprise_z^2`, hierarchical empirical-Bayes `(posg, starter)` priors, heteroskedastic minutes-weighted rate noise `R_eff = R_r * (30 / max(min_t, 4))`, and exact discrete NegBin predictive CDF propagating both state uncertainty and count overdispersion.
  - **Zero-leakage mutation test:** `max_diff = 0.000000000000` when mutating 2025-26 actuals and checking 2024-25 states.

---

## 3. Verified OOS Results (Brier & LogLoss vs B0 and B1)

### Fold F1 — Test `2024-25` (`n=25,256`, 439 games, 160 dates, base rate `0.49596`)

| Model | Brier | LogLoss | ΔBrier vs B0 (game 95% CI) | ΔBrier vs B1 (game 95% CI) | ΔBrier vs B1 (date 95% CI) | ΔLL vs B1 (game 95% CI) | BH / Holm (Brier vs B1) |
|---|---:|---:|---|---|---|---|---|
| `B0_rolling` | 0.24798 | 0.68911 | — | +0.00322 [+0.00256, +0.00389] | +0.00322 [+0.00255, +0.00391] | +0.00669 [+0.00534, +0.00807] | — |
| `B1_market` | **0.24475** | **0.68242** | -0.00322 [-0.00389, -0.00256] | 0.00000 | 0.00000 | 0.00000 | — |
| `C1_mc` | 0.25870 | 0.71730 | +0.01072 [+0.00887, +0.01246] | +0.01394 [+0.01198, +0.01578] | +0.01394 [+0.01195, +0.01592] | +0.03488 [+0.02991, +0.03981] | 0.0020 / 0.0180 (worse) |
| `C2_statespace` | 0.26052 | 0.71909 | +0.01254 [+0.01083, +0.01425] | +0.01577 [+0.01397, +0.01759] | +0.01577 [+0.01394, +0.01754] | +0.03667 [+0.03235, +0.04105] | 0.0020 / 0.0180 (worse) |
| `C1C2_hybrid` | 0.25699 | 0.70971 | +0.00901 [+0.00744, +0.01053] | +0.01223 [+0.01063, +0.01380] | +0.01223 [+0.01058, +0.01383] | +0.02729 [+0.02364, +0.03097] | 0.0020 / 0.0180 (worse) |
| `B1_plus_C1` | 0.24458 | 0.68203 | -0.00340 [-0.00412, -0.00269] | -0.00018 [-0.00048, +0.00014] | -0.00018 [-0.00048, +0.00012] | -0.00039 [-0.00099, +0.00024] | 0.3154 / 1.0000 |
| `B1_plus_C2` | 0.24452 | 0.68191 | -0.00345 [-0.00417, -0.00275] | -0.00023 [-0.00053, +0.00007] | -0.00023 [-0.00052, +0.00006] | -0.00051 [-0.00112, +0.00008] | 0.1940 / 0.8756 |
| `B1_plus_C1C2` | 0.24453 | 0.68192 | -0.00345 [-0.00416, -0.00275] | -0.00023 [-0.00053, +0.00008] | -0.00023 [-0.00052, +0.00006] | -0.00050 [-0.00110, +0.00009] | 0.1940 / 0.8756 |

### Fold F2 — Test `2025-26` (`n=23,975`, 435 games, 159 dates, base rate `0.49101`)

| Model | Brier | LogLoss | ΔBrier vs B0 (game 95% CI) | ΔBrier vs B1 (game 95% CI) | ΔBrier vs B1 (date 95% CI) | ΔLL vs B1 (game 95% CI) | BH / Holm (Brier vs B1) |
|---|---:|---:|---|---|---|---|---|
| `B0_rolling` | 0.24769 | 0.68853 | — | +0.00232 [+0.00163, +0.00299] | +0.00232 [+0.00162, +0.00304] | +0.00474 [+0.00333, +0.00612] | — |
| `B1_market` | 0.24537 | 0.68378 | -0.00232 [-0.00299, -0.00163] | 0.00000 | 0.00000 | 0.00000 | — |
| `C1_mc` | 0.25784 | 0.71409 | +0.01015 [+0.00843, +0.01195] | +0.01247 [+0.01069, +0.01436] | +0.01247 [+0.01064, +0.01435] | +0.03030 [+0.02579, +0.03497] | 0.0020 / 0.0180 (worse) |
| `C2_statespace` | 0.25872 | 0.71473 | +0.01103 [+0.00916, +0.01293] | +0.01335 [+0.01141, +0.01529] | +0.01335 [+0.01134, +0.01534] | +0.03094 [+0.02651, +0.03556] | 0.0020 / 0.0180 (worse) |
| `C1C2_hybrid` | 0.25562 | 0.70657 | +0.00793 [+0.00626, +0.00961] | +0.01025 [+0.00849, +0.01194] | +0.01025 [+0.00851, +0.01202] | +0.02279 [+0.01889, +0.02664] | 0.0020 / 0.0180 (worse) |
| `B1_plus_C1` | **0.24504** | **0.68312** | -0.00265 [-0.00338, -0.00192] | -0.00033 [-0.00062, -0.00007] | -0.00033 [-0.00062, -0.00006] | -0.00067 [-0.00125, -0.00012] | 0.0216 / 0.1079 |
| `B1_plus_C2` | 0.24507 | 0.68316 | -0.00262 [-0.00335, -0.00191] | -0.00030 [-0.00059, -0.00005] | -0.00030 [-0.00057, -0.00004] | -0.00062 [-0.00121, -0.00009] | 0.0311 / 0.1519 |
| `B1_plus_C1C2` | 0.24507 | 0.68317 | -0.00262 [-0.00334, -0.00191] | -0.00030 [-0.00058, -0.00004] | -0.00030 [-0.00057, -0.00004] | -0.00061 [-0.00119, -0.00008] | 0.0315 / 0.1519 |

### Fold F3 — Real Kalshi Asks, Zero-Refit (`Dec 3–22, 2026`, `n=11,736`, 89 games, 15 dates)

| Model | Brier | LogLoss | ΔBrier vs B1 (game 95% CI) | ΔLL vs B1 (game 95% CI) | BH / Holm (Brier vs B1) |
|---|---:|---:|---|---|---|
| `B0_live_model_p` | 0.13812 | 0.44138 | +0.00337 [+0.00163, +0.00519] | +0.01016 [+0.00496, +0.01561] | — |
| `B0_live_cal_p` | 0.13632 | 0.43497 | +0.00156 [+0.00044, +0.00307] | +0.00374 [+0.00073, +0.00737] | — |
| `B1_kalshi_mid` | 0.13476 | 0.43123 | 0.00000 | 0.00000 | — |
| `C1_mc` | 0.14362 | 0.46123 | +0.00886 [+0.00648, +0.01149] | +0.03001 [+0.02263, +0.03781] | 0.0020 / 0.0180 (worse) |
| `C2_statespace` | 0.14165 | 0.45241 | +0.00689 [+0.00482, +0.00879] | +0.02118 [+0.01540, +0.02736] | 0.0020 / 0.0180 (worse) |
| `C1C2_hybrid` | 0.14293 | 0.45520 | +0.00817 [+0.00615, +0.01005] | +0.02397 [+0.01824, +0.02994] | 0.0020 / 0.0180 (worse) |
| `B1_plus_C1` | 0.13473 | 0.43130 | -0.00003 [-0.00025, +0.00019] | +0.00008 [-0.00063, +0.00078] | 0.7686 / 1.0000 |
| `B1_plus_C2` | 0.13467 | 0.43116 | -0.00009 [-0.00028, +0.00010] | -0.00007 [-0.00064, +0.00049] | 0.3873 / 1.0000 |
| `B1_plus_C1C2` | 0.13467 | 0.43113 | -0.00009 [-0.00027, +0.00008] | -0.00009 [-0.00065, +0.00046] | 0.3621 / 1.0000 |

### F3 Real Kalshi Taker ROI (Exact Ceil Fee & Continuous Fee)

| Model | Threshold | Bets (`n`) | Hit Rate | Mean Ask | Ceil-Fee ROI (game 95% CI) | Ceil-Fee ROI (date 95% CI) | Cont-Fee ROI |
|---|---|---:|---:|---:|---|---|---:|
| `B0_live_model_p` | edge > 0pp | 2,483 | 0.7704 | 0.7668 | -1.64% [-4.12%, +0.99%] | [-4.82%, +1.12%] | -1.03% |
| `B0_live_cal_p` | edge > 0pp | 183 | 0.6284 | 0.6321 | -3.35% [-16.64%, +9.95%] | [-10.29%, +2.98%] | -2.69% |
| `C1_mc` | edge > 0pp | 3,724 | 0.8048 | 0.8080 | -2.23% [-4.13%, -0.38%] | [-3.90%, -0.94%] | -1.67% |
| `C2_statespace` | edge > 2pp | 2,156 | 0.7639 | 0.7757 | -3.56% [-6.39%, -0.86%] | [-6.22%, -1.20%] | -2.96% |
| `C1C2_hybrid` | edge > 0pp | 1,904 | 0.7568 | 0.7677 | -3.53% [-6.27%, -0.79%] | [-6.08%, -1.38%] | -2.92% |
| `B1_plus_C1` | edge > 0pp | 854 | 0.8525 | 0.8583 | -1.96% [-4.68%, +0.69%] | [-4.56%, +0.31%] | -1.63% |
| `B1_plus_C2` | edge > 0pp | 781 | 0.8643 | 0.8586 | -0.61% [-3.47%, +2.09%] | [-3.31%, +1.60%] | -0.30% |
| `B1_plus_C1C2` | edge > 0pp | 703 | 0.8606 | 0.8598 | -1.16% [-4.28%, +1.94%] | [-3.88%, +1.36%] | -0.86% |

---

## 4. Exact Failure Modes & Concrete Handoff Specs (Matchup Engineer & Specialists)

1. **Why boxscore-only `C1`/`C2` lost to `B0_rolling` and `B1_market`:** `B0_rolling` conditions directly on `line`, implicitly shrinking away from large model-vs-market disagreements caused by pre-tip injury/lineup news. Pure boxscore-only `C1`/`C2` project minutes from prior games without knowing tonight's confirmed starters or teammate-OUT minutes/usage redistribution, causing large Brier penalties whenever lineups shift.
2. **Next-Step Spec for Matchup Engineer (Track A/B → `C1+C2 v2`):** Provide strictly causal pre-tip feature tables keyed by `(gid, pid)` across 2023-24..2026-27 containing:
   - `confirmed_starter_tonight` and `injury_status_minutes_cap`,
   - `teammate_out_min_delta` and `teammate_out_usage_delta` (on/off redistribution when high-usage teammates sit),
   - `coach_q4_pull_tendency` and `opp_scheme_rim_3pt_allowance`.
3. **Next-Step Spec for NBA/NHL/NFL Specialists:**
   - **NBA Specialist (`ecfa649fb`):** Build teammate-OUT on/off minutes & usage redistribution lookup tables to feed directly into `C1+C2` Layer 2/3.
   - **NHL/NFL Specialists:** Gate any Track C port on availability of pre-tip structural deployment inputs (NHL: confirmed goalie + PP1/EV1 deployment; NFL: active WR/RB/TE snap-share redistribution + weather/script) and benchmark market-anchored residuals strictly against a **re-calibrated `B1` (`a + b_mkt * logit(B1)`)** null so market calibration isn't conflated with model alpha.

---

## 5. Artifacts

- `data_prep.py` — Read-only causal loader for `fs_nba_base.parquet`, 2026-27 ESPN boxscores, `game_lines.db`, and `forward_tracker`.
- `statespace_c2.py` — Architecture C2 (Kalman state-space + regime shifts + NegBin predictive CDF + zero-leakage mutation test).
- `sim_c1.py` — Architecture C1 (Joint Correlated Game-Script MC Simulator with `ecfa649fb` physics + zero-leakage mutation test).
- `eval_track_c.py` — Full expanding walk-forward + F3 zero-refit evaluation with `B=2000` game/date-clustered CIs, BH/Holm, and Kalshi ceil/cont fee ROI.
- `results.json` — Complete machine-readable results.
