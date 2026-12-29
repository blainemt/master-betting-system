# FBQ-388 — Live Q1-End NBA Regime-Conditioned Break-Even Spread Frontier & Market-Efficiency Blend on FBQ-361 M_HYB

**Verdict: DEPLOYABLE FIX (COUNTERFACTUAL STRESS SURVIVAL)** — DEPLOYABLE_FIX=True, COUNTERFACTUAL_STRESS_SURVIVAL=True (executable=False). Full-family BH+Holm over 4768 tests (64 OOS score tests + 4704 counterfactual ROI cells).

## 1. Data audit & FBQ-361 exact reproduction

- **Panel:** `fs_nba_base.parquet` 73,943 rows x `data/nba_1q/player_q1.pkl` 81,132 rows (Q1 checkpoint t=12 min); open rows 54,321, games 1284, dates 472, seasons ['2023-24', '2024-25', '2025-26']; Nov 28-29 excluded (['2023-11-29', '2024-11-29', '2025-11-28', '2025-11-29']).
- **Static environment:** spread_team mean 0.239, favorite fraction 0.510, B2B fraction 0.156, team Q1 margin mean 0.00; game totals derived from `player_q1` full-points sums for 3772 games.
- **Reproduction gate (asserted in code, tol 1e-9):**
| Fold | M_HYB Brier (this run) | FBQ-361 | M_HYB log-loss | FBQ-361 | train n | test n | gid overlap | date overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 0.216122979 | 0.216122979 | 0.622805236 | 0.622805236 | 18,271 | 18,518 | 0 | 0 |
| F2 | 0.212745698 | 0.212745698 | 0.614491286 | 0.614491286 | 36,789 | 17,532 | 0 | 0 |


## 2. Walk-forward folds

| Fold | Train seasons | Test season | Train n | Test n | Test games | Test dates | gid overlap | date overlap | R_eff |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | ['2023-24'] | ['2024-25'] | 18,271 | 18,518 | 435 | 161 | 0 | 0 | 36.2 |
| F2 | ['2023-24', '2024-25'] | ['2025-26'] | 36,789 | 17,532 | 428 | 159 | 0 | 0 | 36.2 |

Nov 28-29 excluded from fitting and OOS (all calendar years); zero gid/date overlap asserted in code.

## 3. Train-only environment fits

| Fold | total OLS coef (a, b) | train games | exp game total median | implied team total sd | q1 resid sd (pts/reb/ast) | hot | cold | high-total (train/test) |
|---|---|---:|---:|---:|---|---:|---:|---|
| F1 | -355.19, 5.797 | 421 | 228.96 | 6.482 | 2.90/1.17/0.91 | 0.284 | 0.306 | 0.501/0.349 |
| F2 | -385.61, 6.095 | 856 | 227.00 | 6.463 | 2.86/1.16/0.88 | 0.283 | 0.321 | 0.501/0.651 |

Implied team total = (train-fit expected game total from pregame pace + pregame expected team margin)/2; hot/cold Q1 = standardized Q1 output residual (train-only stat SD) >= +0.5 / <= -0.5.

## 4. Gate 1 — M_HYB_REG vs FBQ-361 M_HYB (pooled OOS)

Estimate = loss(M_HYB_REG) - loss(M_HYB); **CI < 0 = REG better**. BH within pre-registered `score_reg` family (8 tests).

| Fold | Metric | Cluster | n | delta | 95% CI | p | BH q | Holm | pass |
|---|---|---|---:|---:|---|---:|---:|---:|---|
| F1 | brier | game | 18,518 | -0.001783 | [-0.0022, -0.0013] | 0.0020 | 0.0020 | 0.0160 | YES |
| F1 | brier | date | 18,518 | -0.001783 | [-0.0023, -0.0013] | 0.0020 | 0.0020 | 0.0160 | YES |
| F1 | log_loss | game | 18,518 | -0.005011 | [-0.0062, -0.0037] | 0.0020 | 0.0020 | 0.0160 | YES |
| F1 | log_loss | date | 18,518 | -0.005011 | [-0.0063, -0.0037] | 0.0020 | 0.0020 | 0.0160 | YES |
| F2 | brier | game | 17,532 | -0.001416 | [-0.0020, -0.0009] | 0.0020 | 0.0020 | 0.0160 | YES |
| F2 | brier | date | 17,532 | -0.001416 | [-0.0020, -0.0009] | 0.0020 | 0.0020 | 0.0160 | YES |
| F2 | log_loss | game | 17,532 | -0.003955 | [-0.0054, -0.0026] | 0.0020 | 0.0020 | 0.0160 | YES |
| F2 | log_loss | date | 17,532 | -0.003955 | [-0.0053, -0.0026] | 0.0020 | 0.0020 | 0.0160 | YES |

**Gate DEPLOYABLE FIX passed = True** (both folds, both metrics, both clusters: CI<0 and BH q<=0.05).

### 4b. Regime-slice score tests (secondary `score_slices` family)

| Fold | Slice | Metric | Cluster | n | delta | 95% CI | BH q |
|---|---|---|---|---:|---:|---|---:|
| F1 | Blowout-Fav-HotQ1-NO | brier | game | 703 | -0.002567 | [-0.0054, +0.0002] | 0.1010 |
| F1 | Blowout-Dog-ColdQ1-YES | brier | game | 723 | +0.000179 | [-0.0020, +0.0025] | 0.8646 |
| F1 | B2B-Starter-NO | brier | game | 1,900 | -0.002912 | [-0.0044, -0.0013] | 0.0045 |
| F1 | CloseGame-MeanRev-YES | brier | game | 1,912 | -0.002917 | [-0.0046, -0.0013] | 0.0045 |
| F1 | CloseGame-MeanRev-NO | brier | game | 2,092 | -0.004104 | [-0.0058, -0.0022] | 0.0045 |
| F1 | HighTotal-YES | brier | game | 6,457 | -0.002007 | [-0.0029, -0.0012] | 0.0045 |
| F1 | LowTotal-NO | brier | game | 12,061 | -0.001663 | [-0.0022, -0.0010] | 0.0045 |
| F2 | Blowout-Fav-HotQ1-NO | brier | game | 584 | -0.004604 | [-0.0085, -0.0008] | 0.0384 |
| F2 | Blowout-Dog-ColdQ1-YES | brier | game | 572 | -0.002789 | [-0.0053, -0.0002] | 0.0587 |
| F2 | B2B-Starter-NO | brier | game | 1,728 | -0.001657 | [-0.0036, +0.0003] | 0.1282 |
| F2 | CloseGame-MeanRev-YES | brier | game | 1,963 | -0.001734 | [-0.0032, -0.0001] | 0.0514 |
| F2 | CloseGame-MeanRev-NO | brier | game | 2,005 | -0.001293 | [-0.0033, +0.0007] | 0.2457 |
| F2 | HighTotal-YES | brier | game | 11,411 | -0.001566 | [-0.0023, -0.0009] | 0.0045 |
| F2 | LowTotal-NO | brier | game | 6,121 | -0.001137 | [-0.0020, -0.0002] | 0.0245 |

## 5. OOS calibration (pooled)

| Fold | Model | n | Event rate | Mean p | Brier | Log-loss | ECE |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | P_LIN | 18,518 | 0.4662 | 0.4359 | 0.255346 | 0.925740 | 0.1887 |
| F1 | P_EB | 18,518 | 0.4662 | 0.4868 | 0.231443 | 0.687937 | 0.0908 |
| F1 | NB2_BASE | 18,518 | 0.4662 | 0.4611 | 0.231910 | 0.663380 | 0.0699 |
| F1 | M_HYB | 18,518 | 0.4662 | 0.4556 | 0.216123 | 0.622805 | 0.0187 |
| F1 | M_HYB_REG | 18,518 | 0.4662 | 0.4553 | 0.214340 | 0.617794 | 0.0155 |
| F2 | P_LIN | 17,532 | 0.4669 | 0.4473 | 0.250300 | 0.889346 | 0.1815 |
| F2 | P_EB | 17,532 | 0.4669 | 0.4958 | 0.229950 | 0.676162 | 0.0869 |
| F2 | NB2_BASE | 17,532 | 0.4669 | 0.4637 | 0.228023 | 0.652874 | 0.0539 |
| F2 | M_HYB | 17,532 | 0.4669 | 0.4695 | 0.212746 | 0.614491 | 0.0238 |
| F2 | M_HYB_REG | 17,532 | 0.4669 | 0.4689 | 0.211329 | 0.610536 | 0.0108 |

## 6. Break-even spread frontier s*(regime, market-maker proxy)

Counterfactual stress grid (explicitly **not live-ask-certified**). Ask side = clip(p_mkt_side + s, 0.01, 0.99); exact Kalshi taker ceil fee; selection = `model_gated` (M_HYB_REG side prob >= maker mid) unless noted. s* = largest half-spread with post-fee taker ROI >= 0 (linear interpolation; `right_censored` means ROI still >= 0 at 10c, the grid maximum).

### 6a. s* matrix (model_gated, taker fee) — how far the edge survives as the maker gets smarter

**F1** (values = s* in dollars; `>=0.10` = survives the full 10c grid)

| Regime | Side | w0.00 | w0.25 | w0.50 | w0.70 | w0.85 | P_EB | NB2_BASE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Blowout-Fav-HotQ1-NO | NO | >=0.10 | >=0.10 | >=0.10 | 0.054 | 0.022 | >=0.10 | 0.077 |
| Blowout-Dog-ColdQ1-YES | YES | >=0.10 | >=0.10 | >=0.10 | 0.089 | 0.072 | >=0.10 | >=0.10 |
| B2B-Starter-NO | NO | >=0.10 | >=0.10 | 0.070 | 0.032 | 0.017 | 0.081 | 0.095 |
| CloseGame-MeanRev-YES | YES | >=0.10 | >=0.10 | >=0.10 | 0.078 | 0.065 | 0.099 | >=0.10 |
| CloseGame-MeanRev-NO | NO | >=0.10 | >=0.10 | 0.054 | 0.018 | 0.011 | 0.066 | 0.049 |
| HighTotal-YES | YES | >=0.10 | >=0.10 | 0.076 | 0.039 | 0.021 | 0.084 | 0.085 |
| LowTotal-NO | NO | >=0.10 | >=0.10 | 0.059 | 0.020 | 0.002 | 0.085 | 0.091 |

**F2** (values = s* in dollars; `>=0.10` = survives the full 10c grid)

| Regime | Side | w0.00 | w0.25 | w0.50 | w0.70 | w0.85 | P_EB | NB2_BASE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Blowout-Fav-HotQ1-NO | NO | >=0.10 | 0.097 | 0.037 | 0.002 | 0.000 | 0.058 | 0.039 |
| Blowout-Dog-ColdQ1-YES | YES | >=0.10 | >=0.10 | 0.083 | 0.040 | 0.031 | 0.098 | 0.068 |
| B2B-Starter-NO | NO | >=0.10 | >=0.10 | 0.094 | 0.067 | 0.058 | >=0.10 | >=0.10 |
| CloseGame-MeanRev-YES | YES | >=0.10 | >=0.10 | 0.085 | 0.048 | 0.018 | 0.045 | 0.069 |
| CloseGame-MeanRev-NO | NO | >=0.10 | >=0.10 | 0.062 | 0.022 | 0.000 | 0.057 | 0.065 |
| HighTotal-YES | YES | >=0.10 | >=0.10 | 0.073 | 0.033 | 0.013 | 0.080 | 0.081 |
| LowTotal-NO | NO | >=0.10 | >=0.10 | 0.077 | 0.048 | 0.028 | >=0.10 | >=0.10 |

### 6b. Detail (model_gated, realistic/efficient proxies only)

| Fold | Regime | Side | Proxy | n | s* | s* 95% CI | ROI@0c | ROI@4c | ROI@10c | status |
|---|---|---|---|---:|---:|---|---:|---:|---:|---|
| F1 | Blowout-Dog-ColdQ1-YES | YES | NB2_BASE | 361 | 0.1000 | [+0.1000, +0.1000] | +0.6398 | +0.3243 | +0.0256 | right_censored |
| F1 | Blowout-Dog-ColdQ1-YES | YES | P_EB | 283 | 0.1000 | [+0.1000, +0.1000] | +0.8060 | +0.4659 | +0.1400 | right_censored |
| F1 | Blowout-Dog-ColdQ1-YES | YES | w0.50 | 667 | 0.1000 | [+0.1000, +0.1000] | +0.7734 | +0.4239 | +0.0986 | right_censored |
| F1 | Blowout-Fav-HotQ1-NO | NO | P_EB | 584 | 0.1000 | [+0.1000, +0.1000] | +0.6998 | +0.3985 | +0.1014 | right_censored |
| F1 | Blowout-Fav-HotQ1-NO | NO | w0.50 | 665 | 0.1000 | [+0.1000, +0.1000] | +0.4429 | +0.2268 | +0.0030 | right_censored |
| F1 | CloseGame-MeanRev-YES | YES | NB2_BASE | 1,273 | 0.1000 | [+0.1000, +0.1000] | +0.5606 | +0.2783 | +0.0038 | right_censored |
| F1 | CloseGame-MeanRev-YES | YES | w0.50 | 1,862 | 0.1000 | [+0.1000, +0.1000] | +0.6315 | +0.3305 | +0.0450 | right_censored |
| F2 | B2B-Starter-NO | NO | NB2_BASE | 648 | 0.1000 | [+0.1000, +0.1000] | +0.3186 | +0.1993 | +0.0566 | right_censored |
| F2 | B2B-Starter-NO | NO | P_EB | 945 | 0.1000 | [+0.1000, +0.1000] | +0.2694 | +0.1489 | +0.0062 | right_censored |
| F2 | LowTotal-NO | NO | NB2_BASE | 2,511 | 0.1000 | [+0.1000, +0.1000] | +0.2805 | +0.1657 | +0.0284 | right_censored |
| F2 | LowTotal-NO | NO | P_EB | 3,897 | 0.1000 | [+0.1000, +0.1000] | +0.2855 | +0.1655 | +0.0224 | right_censored |
| F1 | CloseGame-MeanRev-YES | YES | P_EB | 1,057 | 0.0995 | [+0.0721, +0.1000] | +0.5272 | +0.2584 | -0.0020 | interpolated |
| F2 | Blowout-Dog-ColdQ1-YES | YES | P_EB | 232 | 0.0980 | [+0.0396, +0.1000] | +0.5300 | +0.2567 | -0.0073 | interpolated |
| F1 | B2B-Starter-NO | NO | NB2_BASE | 790 | 0.0955 | [+0.0661, +0.1000] | +0.2192 | +0.1159 | -0.0087 | interpolated |
| F2 | B2B-Starter-NO | NO | w0.50 | 863 | 0.0941 | [+0.0607, +0.1000] | +0.3085 | +0.1552 | -0.0150 | interpolated |
| F1 | LowTotal-NO | NO | NB2_BASE | 5,495 | 0.0912 | [+0.0785, +0.1000] | +0.2129 | +0.1087 | -0.0170 | interpolated |
| F1 | Blowout-Dog-ColdQ1-YES | YES | w0.70 | 639 | 0.0890 | [+0.0547, +0.1000] | +0.4393 | +0.1991 | -0.0373 | interpolated |
| F1 | HighTotal-YES | YES | NB2_BASE | 3,726 | 0.0853 | [+0.0716, +0.0996] | +0.2262 | +0.1083 | -0.0310 | interpolated |
| F1 | LowTotal-NO | NO | P_EB | 7,493 | 0.0846 | [+0.0752, +0.0952] | +0.2164 | +0.1033 | -0.0317 | interpolated |
| F2 | CloseGame-MeanRev-YES | YES | w0.50 | 1,913 | 0.0845 | [+0.0629, +0.1000] | +0.4590 | +0.1972 | -0.0541 | interpolated |
| F1 | HighTotal-YES | YES | P_EB | 2,656 | 0.0836 | [+0.0641, +0.1000] | +0.2968 | +0.1348 | -0.0433 | interpolated |
| F2 | Blowout-Dog-ColdQ1-YES | YES | w0.50 | 551 | 0.0827 | [+0.0447, +0.1000] | +0.4862 | +0.2016 | -0.0643 | interpolated |
| F2 | HighTotal-YES | YES | NB2_BASE | 6,749 | 0.0807 | [+0.0701, +0.0909] | +0.2123 | +0.0966 | -0.0397 | interpolated |
| F1 | B2B-Starter-NO | NO | P_EB | 1,132 | 0.0805 | [+0.0527, +0.1000] | +0.2065 | +0.0944 | -0.0397 | interpolated |
| F2 | HighTotal-YES | YES | P_EB | 4,720 | 0.0801 | [+0.0647, +0.0959] | +0.2580 | +0.1142 | -0.0482 | interpolated |
| F1 | CloseGame-MeanRev-YES | YES | w0.70 | 1,733 | 0.0780 | [+0.0556, +0.1000] | +0.3528 | +0.1435 | -0.0678 | interpolated |
| F2 | LowTotal-NO | NO | w0.50 | 2,925 | 0.0773 | [+0.0611, +0.0935] | +0.2475 | +0.1055 | -0.0551 | interpolated |
| F1 | Blowout-Fav-HotQ1-NO | NO | NB2_BASE | 356 | 0.0768 | [+0.0296, +0.1000] | +0.3364 | +0.1365 | -0.0712 | interpolated |
| F1 | HighTotal-YES | YES | w0.50 | 3,425 | 0.0756 | [+0.0605, +0.0896] | +0.3118 | +0.1248 | -0.0708 | interpolated |
| F2 | HighTotal-YES | YES | w0.50 | 6,011 | 0.0728 | [+0.0601, +0.0850] | +0.2956 | +0.1131 | -0.0778 | interpolated |
| F1 | Blowout-Dog-ColdQ1-YES | YES | w0.85 | 533 | 0.0723 | [+0.0379, +0.1000] | +0.3151 | +0.1185 | -0.0850 | interpolated |
| F1 | B2B-Starter-NO | NO | w0.50 | 926 | 0.0704 | [+0.0389, +0.1000] | +0.2210 | +0.0842 | -0.0710 | interpolated |
| F2 | CloseGame-MeanRev-YES | YES | NB2_BASE | 1,357 | 0.0685 | [+0.0454, +0.0900] | +0.3574 | +0.1225 | -0.1088 | interpolated |
| F2 | Blowout-Dog-ColdQ1-YES | YES | NB2_BASE | 351 | 0.0680 | [+0.0275, +0.1000] | +0.3539 | +0.1206 | -0.1113 | interpolated |
| F2 | B2B-Starter-NO | NO | w0.70 | 838 | 0.0667 | [+0.0357, +0.1000] | +0.1758 | +0.0633 | -0.0699 | interpolated |
| F1 | CloseGame-MeanRev-NO | NO | P_EB | 1,560 | 0.0661 | [+0.0449, +0.0879] | +0.3563 | +0.1154 | -0.1210 | interpolated |
| F1 | CloseGame-MeanRev-YES | YES | w0.85 | 1,439 | 0.0653 | [+0.0420, +0.0889] | +0.2592 | +0.0856 | -0.0987 | interpolated |
| F2 | CloseGame-MeanRev-NO | NO | NB2_BASE | 650 | 0.0645 | [+0.0331, +0.0988] | +0.3203 | +0.1006 | -0.1186 | interpolated |
| F2 | CloseGame-MeanRev-NO | NO | w0.50 | 1,858 | 0.0624 | [+0.0424, +0.0801] | +0.3020 | +0.0899 | -0.1221 | interpolated |
| F1 | LowTotal-NO | NO | w0.50 | 5,566 | 0.0589 | [+0.0473, +0.0704] | +0.1845 | +0.0525 | -0.0976 | interpolated |
| F2 | B2B-Starter-NO | NO | w0.85 | 849 | 0.0582 | [+0.0234, +0.0932] | +0.1216 | +0.0349 | -0.0723 | interpolated |
| F2 | Blowout-Fav-HotQ1-NO | NO | P_EB | 414 | 0.0575 | [+0.0158, +0.0998] | +0.3452 | +0.0849 | -0.1625 | interpolated |
| F2 | CloseGame-MeanRev-NO | NO | P_EB | 1,383 | 0.0572 | [+0.0367, +0.0780] | +0.3199 | +0.0780 | -0.1554 | interpolated |
| F1 | Blowout-Fav-HotQ1-NO | NO | w0.70 | 602 | 0.0541 | [+0.0176, +0.0896] | +0.1893 | +0.0421 | -0.1184 | interpolated |
| F1 | CloseGame-MeanRev-NO | NO | w0.50 | 1,934 | 0.0538 | [+0.0349, +0.0740] | +0.2464 | +0.0525 | -0.1458 | interpolated |
| F1 | CloseGame-MeanRev-NO | NO | NB2_BASE | 721 | 0.0490 | [+0.0176, +0.0821] | +0.2264 | +0.0333 | -0.1617 | interpolated |
| F2 | CloseGame-MeanRev-YES | YES | w0.70 | 1,801 | 0.0484 | [+0.0275, +0.0708] | +0.2093 | +0.0293 | -0.1543 | interpolated |
| F2 | LowTotal-NO | NO | w0.70 | 2,868 | 0.0476 | [+0.0317, +0.0641] | +0.1255 | +0.0176 | -0.1097 | interpolated |

Full grid (all proxies, both selections, both fee modes, both clusters) is in the JSON `breakeven_frontier.cells` and `roi_cells`.

## 7. Gate 2 — counterfactual stress survival (taker, s >= 4c)

Pre-registered `roi_gate` family = regime x {NB2_BASE, w0.50} x s in {4c,6c,8c,10c} x F1/F2 x {game,date} x {regime_only, model_gated}, taker fee only.

- BH<=0.05 within `roi_gate`: 278/448; min BH q=0.003996.
- Cells passing in BOTH folds with CI>0 and BH q<=0.05: 26.
**Gate COUNTERFACTUAL_STRESS_SURVIVAL passed = True**

| Regime | Selection | Proxy | s | Cluster | F1 ROI | F1 CI | F1 BH q | F2 ROI | F2 CI | F2 BH q |
|---|---|---|---:|---|---:|---|---:|---:|---|---:|
| Blowout-Dog-ColdQ1-YES | model_gated | w0.50 | 0.04 | game | +0.4239 | [+0.2723, +0.6013] | 0.0040 | +0.2016 | [+0.0206, +0.3950] | 0.0366 |
| Blowout-Dog-ColdQ1-YES | model_gated | w0.50 | 0.04 | date | +0.4239 | [+0.2577, +0.5853] | 0.0040 | +0.2016 | [+0.0300, +0.3775] | 0.0339 |
| B2B-Starter-NO | model_gated | NB2_BASE | 0.04 | game | +0.1159 | [+0.0550, +0.1822] | 0.0040 | +0.1993 | [+0.1084, +0.2853] | 0.0040 |
| B2B-Starter-NO | model_gated | NB2_BASE | 0.04 | date | +0.1159 | [+0.0481, +0.1911] | 0.0040 | +0.1993 | [+0.1007, +0.3005] | 0.0040 |
| B2B-Starter-NO | model_gated | NB2_BASE | 0.06 | game | +0.0710 | [+0.0122, +0.1341] | 0.0483 | +0.1476 | [+0.0606, +0.2288] | 0.0075 |
| B2B-Starter-NO | model_gated | NB2_BASE | 0.06 | date | +0.0710 | [+0.0068, +0.1421] | 0.0425 | +0.1476 | [+0.0528, +0.2455] | 0.0075 |
| CloseGame-MeanRev-YES | regime_only | w0.50 | 0.04 | game | +0.3086 | [+0.2202, +0.4005] | 0.0040 | +0.1771 | [+0.0930, +0.2718] | 0.0040 |
| CloseGame-MeanRev-YES | regime_only | w0.50 | 0.04 | date | +0.3086 | [+0.2242, +0.4019] | 0.0040 | +0.1771 | [+0.0880, +0.2673] | 0.0040 |
| CloseGame-MeanRev-YES | model_gated | w0.50 | 0.04 | game | +0.3305 | [+0.2356, +0.4250] | 0.0040 | +0.1972 | [+0.1035, +0.2869] | 0.0040 |
| CloseGame-MeanRev-YES | model_gated | w0.50 | 0.04 | date | +0.3305 | [+0.2303, +0.4349] | 0.0040 | +0.1972 | [+0.1013, +0.2935] | 0.0040 |
| CloseGame-MeanRev-YES | model_gated | w0.50 | 0.06 | game | +0.2182 | [+0.1312, +0.3056] | 0.0040 | +0.0980 | [+0.0112, +0.1800] | 0.0366 |
| CloseGame-MeanRev-YES | model_gated | w0.50 | 0.06 | date | +0.2182 | [+0.1271, +0.3135] | 0.0040 | +0.0980 | [+0.0101, +0.1869] | 0.0454 |
| CloseGame-MeanRev-YES | model_gated | NB2_BASE | 0.04 | game | +0.2783 | [+0.1767, +0.3882] | 0.0040 | +0.1225 | [+0.0220, +0.2142] | 0.0274 |
| CloseGame-MeanRev-YES | model_gated | NB2_BASE | 0.04 | date | +0.2783 | [+0.1651, +0.3967] | 0.0040 | +0.1225 | [+0.0281, +0.2283] | 0.0274 |
| HighTotal-YES | model_gated | w0.50 | 0.04 | game | +0.1248 | [+0.0725, +0.1733] | 0.0040 | +0.1131 | [+0.0705, +0.1546] | 0.0040 |
| HighTotal-YES | model_gated | w0.50 | 0.04 | date | +0.1248 | [+0.0726, +0.1710] | 0.0040 | +0.1131 | [+0.0710, +0.1563] | 0.0040 |
| HighTotal-YES | model_gated | NB2_BASE | 0.04 | game | +0.1083 | [+0.0755, +0.1426] | 0.0040 | +0.0966 | [+0.0711, +0.1200] | 0.0040 |
| HighTotal-YES | model_gated | NB2_BASE | 0.04 | date | +0.1083 | [+0.0741, +0.1392] | 0.0040 | +0.0966 | [+0.0730, +0.1247] | 0.0040 |
| HighTotal-YES | model_gated | NB2_BASE | 0.06 | game | +0.0574 | [+0.0260, +0.0901] | 0.0040 | +0.0467 | [+0.0222, +0.0691] | 0.0040 |
| HighTotal-YES | model_gated | NB2_BASE | 0.06 | date | +0.0574 | [+0.0251, +0.0868] | 0.0040 | +0.0467 | [+0.0240, +0.0733] | 0.0040 |
| LowTotal-NO | model_gated | w0.50 | 0.04 | game | +0.0525 | [+0.0198, +0.0838] | 0.0040 | +0.1055 | [+0.0594, +0.1522] | 0.0040 |
| LowTotal-NO | model_gated | w0.50 | 0.04 | date | +0.0525 | [+0.0216, +0.0879] | 0.0040 | +0.1055 | [+0.0621, +0.1484] | 0.0040 |
| LowTotal-NO | model_gated | NB2_BASE | 0.04 | game | +0.1087 | [+0.0817, +0.1333] | 0.0040 | +0.1657 | [+0.1275, +0.2046] | 0.0040 |
| LowTotal-NO | model_gated | NB2_BASE | 0.04 | date | +0.1087 | [+0.0852, +0.1338] | 0.0040 | +0.1657 | [+0.1255, +0.2046] | 0.0040 |
| LowTotal-NO | model_gated | NB2_BASE | 0.06 | game | +0.0633 | [+0.0373, +0.0868] | 0.0040 | +0.1160 | [+0.0799, +0.1533] | 0.0040 |
| LowTotal-NO | model_gated | NB2_BASE | 0.06 | date | +0.0633 | [+0.0408, +0.0875] | 0.0040 | +0.1160 | [+0.0778, +0.1531] | 0.0040 |

## 8. Multiplicity & verdicts

- Full family: 4768 tests (64 score + 4704 ROI); BH<=0.05 3545, Holm<=0.05 0; min BH q=0.00322167, min Holm p=1.
- `score_reg` BH<=0.05: 8/8 (min q=0.001998); `roi_gate` BH<=0.05: 278/448 (min q=0.003996).
- **F3 Dec-2026 zero-refit:** status=`not_estimable_no_dec2026_q1_checkpoint_state` — fs_nba_base has no 2026-27 rows (max date 2026-04-12) and player_q1 Q1 checkpoint state ends 2026-10-30, so there is no Q1 landmark state for Dec-2026. Dec-2026 Kalshi asks do exist (fs_parlay_forward_legs price_source=kalshi_ask, full-game player props only, no Q1 checkpoint/margin state and no join to player_q1 Q1 states; fbq030_rows_dec2026 has asks but no player/gid key). Zero temporal overlap -> F3 zero-refit sanity not estimable.

## 9. Regime definitions (pre-registered)

- **Blowout-Fav-HotQ1-NO** -> buy NO
- **Blowout-Dog-ColdQ1-YES** -> buy YES
- **B2B-Starter-NO** -> buy NO
- **CloseGame-MeanRev-YES** -> buy YES
- **CloseGame-MeanRev-NO** -> buy NO
- **HighTotal-YES** -> buy YES
- **LowTotal-NO** -> buy NO

Features fed to the M_HYB recalibration layer: b2b, b2b_x_q1min, spread_bucket_4_8, spread_bucket_ge8, is_fav, implied_team_total_z, margin_x_spread, q1_z, hot_q1, cold_q1, high_total (all train-only fits; hot/cold cut = 0.5).

## 10. Artifacts & hygiene

- Script: `research/freebuff_runs/fbq388_live_q1_nba_regime_conditioned_breakeven_spread_frontier.py`
- JSON: `research/freebuff_runs/fbq388_live_q1_nba_regime_conditioned_breakeven_spread_frontier.json`
- Report: `research/freebuff_runs/fbq388_live_q1_nba_regime_conditioned_breakeven_spread_frontier.md`
- Read-only parquet/pkl inputs only; no SQLite opened; no bets/APIs/secrets/live processes; no raw prediction dumps written; no git push.
