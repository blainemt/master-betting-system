# FBQ-322 — Non-Homogeneous Overdispersed NB2 & Blowout-Truncated Survival-Hazard Remaining-Time Equation vs Empirical Logistic Baseline (NBA Q1 & NHL P1/P2)

**Verdict: NO EDGE** — EDGE=False, DEPLOYABLE_FIX=False. M4/M5/M6 vs M2 Poisson and M3 logistic on F1/F2; full-family BH+Holm over 432 OOS score tests + 480 counterfactual ROI cells.

## 1. Data audit (read-only, verified schemas)

- **NBA player props (primary):** `fs_nba_base.parquet` 73,943 rows, seasons ['2023-24', '2024-25', '2025-26']; merged with `data/nba_1q/player_q1.pkl` 81,132 rows (3772 games) at the end-of-Q1 checkpoint (t=12 min); merge fraction 1.000, y==over fraction 1.000. Strict Nov 28-29 exclusion removed 615 rows (dates ['2023-11-29', '2024-11-29', '2025-11-28', '2025-11-29']); open rows 54,321 (closed need<=0 excluded: 1,752); games 1284, dates 472; stats {'assists': 16914, 'points': 18829, 'rebounds': 18578}; OT games 181 (0.048). Q1 margin mean 6.95, actual remaining minutes mean 20.05. Q1 threes state is unavailable, so threes are excluded. Foul-state features are pregame proxies (`starter_pf`, `posg_pf`, `p_pf36`); Q1 player foul counts are not in the Q1 state file.

- **NHL team-level (supporting, P1/P2):** `nhl_pbp_cache` 4395 files -> 4395 games, 4080 matched to `fs_nhl_dataset.parquet` closing lines; PBP season coverage {'2023-24': 1312, '2024-25': 1312, '2025-26': 1312, '2026-27': 459}; lines {'2023-24': 1308, '2024-25': 1312, '2025-26': 1312, '2026-27': 148}; states 8054 (P1 R=40, P2 R=20), open rows 7997; Nov 28-29 excluded 106 states. NHL PBP goal timeline is team-level only (no player IDs), so analysis is remaining-goals survival (not player props).

- **F3 Dec-2026 zero-refit sanity:** not supported for NBA Q1 (Q1 player state file has no 2026-27 season) and no executable live real-ask player-prop panel exists; NHL 2026-27 has a small closing-line slice only. F3 is therefore not evaluated as an OOS claim.

- **Live quotes:** no systematic executable live player-prop ask/bid panel exists (consistent with FBQ-028/FBQ-196/FBQ-293). Cash-out/live-NO thresholds are evaluated against a transparent synthetic shrunk linear-pace proxy and labelled counterfactual; no EDGE is claimed.

## 2. Fixed walk-forward folds

| Fold | Train seasons | Test season | NBA test rows | NBA games | NBA gid overlap | NHL P1 n | NHL P2 n | NHL gid overlap |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | ['2023-24'] | ['2024-25'] | 18,518 | 435 | 0 | 1298 | 1274 | 0 |
| F2 | ['2023-24', '2024-25'] | ['2025-26'] | 17,532 | 428 | 0 | 1286 | 1270 | 0 |

Nov 28-29 excluded from fitting and OOS (all calendar years of 11-28/11-29). Zero `gid` overlap asserted in code.

## 3. Models

- **M2:** FBQ-293 non-homogeneous Poisson/Cox hazard: Poisson GLM on remaining count with offset log(R_eff) and state-dependent intensity.
- **M3:** FBQ-293 same-state empirical logistic regression baseline predicting over directly.
- **M4:** Non-homogeneous NB2 hazard with Empirical-Bayes shrunk dispersion alpha_i: NB2 GLM (Var = mu + alpha*mu^2) on the M2 state features; player-specific dispersion alpha_i shrunk toward pooled alpha via method-of-moments with prior strength 50; NB2 survival tail P(Y>=need) with row-specific (mu, alpha_i).
- **M5:** Score-margin & foul-state truncation-hazard NB2: adds Q1 score margin, margin^2, starter*margin and pregame foul-state proxies; models the conditional remaining-minutes distribution E[rem_minutes | state] with Ridge, then integrates the NB2 tail over a 5-point Gaussian mixture of remaining minutes (blowout truncation).
- **M6:** Hybrid M5 + logistic residual recalibration: logistic regression on logit(p_M5) and standardized state features fitted on training; M6p is a Platt-only diagnostic on logit(p_M5).
- **NHL_variants:** Same M2-M6 family on NHL team-level remaining goals at P1 (R=40) and P2 (R=20); M4 EB dispersion shrunk across close/mid/blowout margin regimes; M5 adds margin truncation features and a training-estimated blowout exposure factor.

## 4. NBA OOS survivor metrics (pooled across points/rebounds/assists)

| Fold | Model | n | Mean p | Event rate | Brier | Log-loss | ECE | Tail ECE (p>=0.7) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | M2 | 18,518 | 0.5101 | 0.4662 | 0.2502 | 0.7459 | 0.1414 | 0.1901 |
| F1 | M3 | 18,518 | 0.4595 | 0.4662 | 0.2174 | 0.6262 | 0.0202 | 0.0348 |
| F1 | M4 | 18,518 | 0.4611 | 0.4662 | 0.2319 | 0.6634 | 0.0699 | 0.1023 |
| F1 | M5 | 18,518 | 0.2403 | 0.4662 | 0.2818 | 0.8638 | 0.2259 | 0.0840 |
| F1 | M6 | 18,518 | 0.4565 | 0.4662 | 0.2168 | 0.6251 | 0.0293 | 0.0523 |
| F1 | M6p | 18,518 | 0.4579 | 0.4662 | 0.2289 | 0.6506 | 0.0224 | 0.0979 |
| F2 | M2 | 17,532 | 0.5111 | 0.4669 | 0.2445 | 0.7270 | 0.1316 | 0.1862 |
| F2 | M3 | 17,532 | 0.4690 | 0.4669 | 0.2144 | 0.6188 | 0.0275 | 0.0400 |
| F2 | M4 | 17,532 | 0.4637 | 0.4669 | 0.2280 | 0.6529 | 0.0539 | 0.0974 |
| F2 | M5 | 17,532 | 0.2384 | 0.4669 | 0.2810 | 0.8549 | 0.2285 | 0.0688 |
| F2 | M6 | 17,532 | 0.4686 | 0.4669 | 0.2135 | 0.6168 | 0.0332 | 0.0512 |
| F2 | M6p | 17,532 | 0.4603 | 0.4669 | 0.2270 | 0.6463 | 0.0286 | 0.0828 |

Per-stat Brier / log-loss (F1 / F2):

| Stat | Fold | M2 | M3 | M4 | M5 | M6 |
|---|---|---:|---:|---:|---:|---:|
| points | F1 | 0.2496 / 0.7947 | 0.2215 / 0.6376 | 0.2396 / 0.6891 | 0.3171 / 1.0371 | 0.2208 / 0.6368 |
| points | F2 | 0.2420 / 0.7632 | 0.2158 / 0.6223 | 0.2337 / 0.6703 | 0.3143 / 1.0087 | 0.2154 / 0.6219 |
| rebounds | F1 | 0.2322 / 0.6688 | 0.2143 / 0.6183 | 0.2207 / 0.6331 | 0.2837 / 0.8420 | 0.2140 / 0.6175 |
| rebounds | F2 | 0.2288 / 0.6616 | 0.2127 / 0.6148 | 0.2179 / 0.6270 | 0.2805 / 0.8322 | 0.2114 / 0.6118 |
| assists | F1 | 0.2703 / 0.7757 | 0.2162 / 0.6224 | 0.2355 / 0.6679 | 0.2413 / 0.6978 | 0.2153 / 0.6204 |
| assists | F2 | 0.2652 / 0.7589 | 0.2146 / 0.6192 | 0.2330 / 0.6620 | 0.2430 / 0.7021 | 0.2136 / 0.6167 |

## 5. NBA bootstrap comparisons (pooled, game-clustered, B=1000)

| Fold | Comparison | Metric | Improvement | 95% CI | p | BH q (fold family) | BH q (all) |
|---|---|---|---:|---|---:|---:|---:|
| F1 | M4_vs_M2 | brier | +0.0183 | [+0.0168, +0.0198] | 0.002 | 0.00221 | 0.00321 |
| F1 | M4_vs_M2 | log_loss | +0.0826 | [+0.0773, +0.0880] | 0.002 | 0.00221 | 0.00321 |
| F1 | M4_vs_M3 | brier | -0.0145 | [-0.0166, -0.0124] | 0.002 | 0.00221 | 0.00321 |
| F1 | M4_vs_M3 | log_loss | -0.0372 | [-0.0420, -0.0316] | 0.002 | 0.00221 | 0.00321 |
| F1 | M5_vs_M2 | brier | -0.0316 | [-0.0359, -0.0276] | 0.002 | 0.00221 | 0.00321 |
| F1 | M5_vs_M2 | log_loss | -0.1179 | [-0.1284, -0.1053] | 0.002 | 0.00221 | 0.00321 |
| F1 | M5_vs_M3 | brier | -0.0645 | [-0.0681, -0.0604] | 0.002 | 0.00221 | 0.00321 |
| F1 | M5_vs_M3 | log_loss | -0.2376 | [-0.2492, -0.2254] | 0.002 | 0.00221 | 0.00321 |
| F1 | M6_vs_M2 | brier | +0.0335 | [+0.0309, +0.0359] | 0.002 | 0.00221 | 0.00321 |
| F1 | M6_vs_M2 | log_loss | +0.1208 | [+0.1136, +0.1295] | 0.002 | 0.00221 | 0.00321 |
| F1 | M6_vs_M3 | brier | +0.0006 | [+0.0001, +0.0012] | 0.018 | 0.0194 | 0.0279 |
| F1 | M6_vs_M3 | log_loss | +0.0011 | [-0.0002, +0.0024] | 0.0999 | 0.104 | 0.144 |
| F1 | M5_vs_M4 | brier | -0.0499 | [-0.0532, -0.0468] | 0.002 | 0.00221 | 0.00321 |
| F1 | M5_vs_M4 | log_loss | -0.2004 | [-0.2105, -0.1897] | 0.002 | 0.00221 | 0.00321 |
| F1 | M6_vs_M4 | brier | +0.0151 | [+0.0134, +0.0170] | 0.002 | 0.00221 | 0.00321 |
| F1 | M6_vs_M4 | log_loss | +0.0383 | [+0.0340, +0.0429] | 0.002 | 0.00221 | 0.00321 |
| F1 | M6_vs_M5 | brier | +0.0651 | [+0.0619, +0.0685] | 0.002 | 0.00221 | 0.00321 |
| F1 | M6_vs_M5 | log_loss | +0.2387 | [+0.2284, +0.2504] | 0.002 | 0.00221 | 0.00321 |
| F2 | M4_vs_M2 | brier | +0.0165 | [+0.0151, +0.0180] | 0.002 | 0.00221 | 0.00321 |
| F2 | M4_vs_M2 | log_loss | +0.0741 | [+0.0682, +0.0799] | 0.002 | 0.00221 | 0.00321 |
| F2 | M4_vs_M3 | brier | -0.0136 | [-0.0158, -0.0114] | 0.002 | 0.00221 | 0.00321 |
| F2 | M4_vs_M3 | log_loss | -0.0341 | [-0.0393, -0.0286] | 0.002 | 0.00221 | 0.00321 |
| F2 | M5_vs_M2 | brier | -0.0365 | [-0.0411, -0.0319] | 0.002 | 0.00221 | 0.00321 |
| F2 | M5_vs_M2 | log_loss | -0.1279 | [-0.1400, -0.1143] | 0.002 | 0.00221 | 0.00321 |
| F2 | M5_vs_M3 | brier | -0.0666 | [-0.0708, -0.0624] | 0.002 | 0.00221 | 0.00321 |
| F2 | M5_vs_M3 | log_loss | -0.2361 | [-0.2490, -0.2236] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M2 | brier | +0.0311 | [+0.0289, +0.0335] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M2 | log_loss | +0.1102 | [+0.1025, +0.1180] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M3 | brier | +0.0009 | [+0.0005, +0.0014] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M3 | log_loss | +0.0020 | [+0.0010, +0.0030] | 0.002 | 0.00221 | 0.00321 |
| F2 | M5_vs_M4 | brier | -0.0530 | [-0.0567, -0.0494] | 0.002 | 0.00221 | 0.00321 |
| F2 | M5_vs_M4 | log_loss | -0.2021 | [-0.2127, -0.1910] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M4 | brier | +0.0146 | [+0.0127, +0.0165] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M4 | log_loss | +0.0360 | [+0.0320, +0.0408] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M5 | brier | +0.0676 | [+0.0634, +0.0718] | 0.002 | 0.00221 | 0.00321 |
| F2 | M6_vs_M5 | log_loss | +0.2381 | [+0.2267, +0.2513] | 0.002 | 0.00221 | 0.00321 |

Positive improvement = model on the left of the comparison has lower loss than the right. Date-clustered CIs and per-stat cells are in the JSON.

## 6. NHL team-level remaining-goals OOS metrics (P1 R=40, P2 R=20)

| Fold/Stage | Model | n | Mean p | Event rate | Brier | Log-loss | ECE | Tail ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1_P1 | M2 | 1,298 | 0.2313 | 0.2280 | 0.1668 | 0.5034 | 0.0196 | n/a |
| F1_P1 | M3 | 1,298 | 0.2217 | 0.2280 | 0.1670 | 0.5031 | 0.0264 | n/a |
| F1_P1 | M4 | 1,298 | 0.2353 | 0.2280 | 0.1668 | 0.5037 | 0.0189 | n/a |
| F1_P1 | M5 | 1,298 | 0.2353 | 0.2280 | 0.1668 | 0.5037 | 0.0189 | n/a |
| F1_P1 | M6 | 1,298 | 0.2217 | 0.2280 | 0.1670 | 0.5031 | 0.0263 | n/a |
| F1_P1 | M6p | 1,298 | 0.2217 | 0.2280 | 0.1672 | 0.5037 | 0.0251 | n/a |
| F2_P1 | M2 | 1,286 | 0.2213 | 0.2170 | 0.1583 | 0.4803 | 0.0099 | n/a |
| F2_P1 | M3 | 1,286 | 0.2127 | 0.2170 | 0.1581 | 0.4776 | 0.0119 | n/a |
| F2_P1 | M4 | 1,286 | 0.2255 | 0.2170 | 0.1584 | 0.4810 | 0.0128 | n/a |
| F2_P1 | M5 | 1,286 | 0.2255 | 0.2170 | 0.1584 | 0.4810 | 0.0128 | n/a |
| F2_P1 | M6 | 1,286 | 0.2127 | 0.2170 | 0.1581 | 0.4776 | 0.0118 | n/a |
| F2_P1 | M6p | 1,286 | 0.2114 | 0.2170 | 0.1582 | 0.4787 | 0.0148 | n/a |
| F1_P2 | M2 | 1,274 | 0.2055 | 0.2135 | 0.1144 | 0.3634 | 0.0199 | 0.0364 |
| F1_P2 | M3 | 1,274 | 0.1958 | 0.2135 | 0.1160 | 0.3684 | 0.0194 | 0.1057 |
| F1_P2 | M4 | 1,274 | 0.2069 | 0.2135 | 0.1145 | 0.3640 | 0.0214 | 0.0418 |
| F1_P2 | M5 | 1,274 | 0.2074 | 0.2135 | 0.1152 | 0.3648 | 0.0208 | 0.0338 |
| F1_P2 | M6 | 1,274 | 0.1966 | 0.2135 | 0.1165 | 0.3678 | 0.0227 | 0.0642 |
| F1_P2 | M6p | 1,274 | 0.1929 | 0.2135 | 0.1156 | 0.3651 | 0.0206 | 0.0209 |
| F2_P2 | M2 | 1,270 | 0.2085 | 0.2071 | 0.1149 | 0.3670 | 0.0305 | 0.0975 |
| F2_P2 | M3 | 1,270 | 0.2016 | 0.2071 | 0.1155 | 0.3691 | 0.0340 | 0.0519 |
| F2_P2 | M4 | 1,270 | 0.2098 | 0.2071 | 0.1148 | 0.3670 | 0.0277 | 0.0261 |
| F2_P2 | M5 | 1,270 | 0.2115 | 0.2071 | 0.1147 | 0.3666 | 0.0275 | 0.0209 |
| F2_P2 | M6 | 1,270 | 0.2038 | 0.2071 | 0.1150 | 0.3676 | 0.0304 | 0.0283 |
| F2_P2 | M6p | 1,270 | 0.2027 | 0.2071 | 0.1147 | 0.3672 | 0.0288 | 0.0251 |

NHL bootstrap comparisons (game-clustered, B=1000; both P1 and P2):

| Fold/Stage | Comparison | Metric | Improvement | 95% CI | p | BH q (family) |
|---|---|---|---:|---|---:|---:|
| F1_P1 | M4_vs_M2 | brier | -0.0000 | [-0.0002, +0.0002] | 0.985 | 0.998 |
| F1_P1 | M4_vs_M2 | log_loss | -0.0003 | [-0.0010, +0.0003] | 0.354 | 0.738 |
| F1_P1 | M4_vs_M3 | brier | +0.0002 | [-0.0005, +0.0009] | 0.621 | 0.878 |
| F1_P1 | M4_vs_M3 | log_loss | -0.0007 | [-0.0040, +0.0033] | 0.657 | 0.878 |
| F1_P1 | M5_vs_M2 | brier | -0.0000 | [-0.0002, +0.0002] | 0.959 | 0.988 |
| F1_P1 | M5_vs_M2 | log_loss | -0.0003 | [-0.0009, +0.0004] | 0.35 | 0.738 |
| F1_P1 | M5_vs_M3 | brier | +0.0002 | [-0.0005, +0.0009] | 0.603 | 0.878 |
| F1_P1 | M5_vs_M3 | log_loss | -0.0007 | [-0.0039, +0.0033] | 0.695 | 0.878 |
| F1_P1 | M6_vs_M2 | brier | -0.0002 | [-0.0007, +0.0003] | 0.46 | 0.827 |
| F1_P1 | M6_vs_M2 | log_loss | +0.0004 | [-0.0031, +0.0031] | 0.837 | 0.91 |
| F1_P1 | M6_vs_M3 | brier | +0.0000 | [-0.0000, +0.0000] | 0.755 | 0.889 |
| F1_P1 | M6_vs_M3 | log_loss | +0.0000 | [-0.0000, +0.0000] | 0.861 | 0.912 |
| F1_P1 | M5_vs_M4 | brier | +0.0000 | [-0.0000, +0.0000] | 0.881 | 0.926 |
| F1_P1 | M5_vs_M4 | log_loss | +0.0000 | [-0.0000, +0.0000] | 0.254 | 0.703 |
| F1_P1 | M6_vs_M4 | brier | -0.0002 | [-0.0009, +0.0005] | 0.555 | 0.878 |
| F1_P1 | M6_vs_M4 | log_loss | +0.0007 | [-0.0030, +0.0043] | 0.707 | 0.878 |
| F1_P1 | M6_vs_M5 | brier | -0.0002 | [-0.0008, +0.0005] | 0.637 | 0.878 |
| F1_P1 | M6_vs_M5 | log_loss | +0.0007 | [-0.0033, +0.0040] | 0.695 | 0.878 |
| F1_P2 | M4_vs_M2 | brier | -0.0001 | [-0.0002, +0.0000] | 0.11 | 0.586 |
| F1_P2 | M4_vs_M2 | log_loss | -0.0006 | [-0.0012, +0.0001] | 0.102 | 0.586 |
| F1_P2 | M4_vs_M3 | brier | +0.0015 | [-0.0004, +0.0034] | 0.142 | 0.601 |
| F1_P2 | M4_vs_M3 | log_loss | +0.0045 | [-0.0008, +0.0093] | 0.114 | 0.586 |
| F1_P2 | M5_vs_M2 | brier | -0.0008 | [-0.0024, +0.0008] | 0.306 | 0.738 |
| F1_P2 | M5_vs_M2 | log_loss | -0.0014 | [-0.0054, +0.0025] | 0.488 | 0.836 |
| F1_P2 | M5_vs_M3 | brier | +0.0008 | [-0.0013, +0.0029] | 0.498 | 0.836 |
| F1_P2 | M5_vs_M3 | log_loss | +0.0036 | [-0.0031, +0.0096] | 0.29 | 0.738 |
| F1_P2 | M6_vs_M2 | brier | -0.0021 | [-0.0043, +0.0001] | 0.0699 | 0.575 |
| F1_P2 | M6_vs_M2 | log_loss | -0.0044 | [-0.0103, +0.0007] | 0.0999 | 0.586 |
| F1_P2 | M6_vs_M3 | brier | -0.0004 | [-0.0018, +0.0009] | 0.599 | 0.878 |
| F1_P2 | M6_vs_M3 | log_loss | +0.0006 | [-0.0034, +0.0045] | 0.711 | 0.878 |
| F1_P2 | M5_vs_M4 | brier | -0.0007 | [-0.0023, +0.0010] | 0.372 | 0.754 |
| F1_P2 | M5_vs_M4 | log_loss | -0.0008 | [-0.0049, +0.0030] | 0.659 | 0.878 |
| F1_P2 | M6_vs_M4 | brier | -0.0020 | [-0.0041, +0.0001] | 0.0759 | 0.575 |
| F1_P2 | M6_vs_M4 | log_loss | -0.0038 | [-0.0098, +0.0019] | 0.196 | 0.652 |
| F1_P2 | M6_vs_M5 | brier | -0.0013 | [-0.0029, +0.0002] | 0.0879 | 0.575 |
| F1_P2 | M6_vs_M5 | log_loss | -0.0030 | [-0.0082, +0.0019] | 0.222 | 0.652 |
| F2_P1 | M4_vs_M2 | brier | -0.0001 | [-0.0003, +0.0001] | 0.43 | 0.783 |
| F2_P1 | M4_vs_M2 | log_loss | -0.0007 | [-0.0014, -0.0001] | 0.032 | 0.329 |
| F2_P1 | M4_vs_M3 | brier | -0.0003 | [-0.0008, +0.0002] | 0.222 | 0.652 |
| F2_P1 | M4_vs_M3 | log_loss | -0.0035 | [-0.0052, -0.0015] | 0.002 | 0.032 |
| F2_P1 | M5_vs_M2 | brier | -0.0001 | [-0.0003, +0.0001] | 0.394 | 0.766 |
| F2_P1 | M5_vs_M2 | log_loss | -0.0007 | [-0.0014, -0.0001] | 0.022 | 0.243 |
| F2_P1 | M5_vs_M3 | brier | -0.0003 | [-0.0007, +0.0002] | 0.218 | 0.652 |
| F2_P1 | M5_vs_M3 | log_loss | -0.0035 | [-0.0051, -0.0017] | 0.002 | 0.032 |
| F2_P1 | M6_vs_M2 | brier | +0.0002 | [-0.0001, +0.0005] | 0.21 | 0.652 |
| F2_P1 | M6_vs_M2 | log_loss | +0.0027 | [+0.0013, +0.0039] | 0.002 | 0.032 |
| F2_P1 | M6_vs_M3 | brier | +0.0000 | [-0.0000, +0.0000] | 0.5 | 0.836 |
| F2_P1 | M6_vs_M3 | log_loss | +0.0000 | [-0.0000, +0.0000] | 0.697 | 0.878 |
| F2_P1 | M5_vs_M4 | brier | -0.0000 | [-0.0000, +0.0000] | 0.565 | 0.878 |
| F2_P1 | M5_vs_M4 | log_loss | -0.0000 | [-0.0000, +0.0000] | 0.42 | 0.783 |
| F2_P1 | M6_vs_M4 | brier | +0.0003 | [-0.0002, +0.0007] | 0.268 | 0.714 |
| F2_P1 | M6_vs_M4 | log_loss | +0.0035 | [+0.0018, +0.0052] | 0.002 | 0.032 |
| F2_P1 | M6_vs_M5 | brier | +0.0003 | [-0.0002, +0.0008] | 0.246 | 0.694 |
| F2_P1 | M6_vs_M5 | log_loss | +0.0035 | [+0.0018, +0.0051] | 0.002 | 0.032 |
| F2_P2 | M4_vs_M2 | brier | +0.0000 | [-0.0001, +0.0002] | 0.585 | 0.878 |
| F2_P2 | M4_vs_M2 | log_loss | +0.0000 | [-0.0006, +0.0007] | 0.991 | 0.998 |
| F2_P2 | M4_vs_M3 | brier | +0.0007 | [-0.0001, +0.0015] | 0.0859 | 0.575 |
| F2_P2 | M4_vs_M3 | log_loss | +0.0021 | [-0.0007, +0.0046] | 0.138 | 0.601 |
| F2_P2 | M5_vs_M2 | brier | +0.0002 | [-0.0010, +0.0012] | 0.747 | 0.889 |
| F2_P2 | M5_vs_M2 | log_loss | +0.0004 | [-0.0024, +0.0032] | 0.835 | 0.91 |
| F2_P2 | M5_vs_M3 | brier | +0.0008 | [-0.0004, +0.0022] | 0.2 | 0.652 |
| F2_P2 | M5_vs_M3 | log_loss | +0.0025 | [-0.0010, +0.0065] | 0.158 | 0.649 |
| F2_P2 | M6_vs_M2 | brier | -0.0001 | [-0.0012, +0.0012] | 0.833 | 0.91 |
| F2_P2 | M6_vs_M2 | log_loss | -0.0006 | [-0.0038, +0.0026] | 0.759 | 0.889 |
| F2_P2 | M6_vs_M3 | brier | +0.0006 | [-0.0006, +0.0016] | 0.33 | 0.738 |
| F2_P2 | M6_vs_M3 | log_loss | +0.0015 | [-0.0015, +0.0045] | 0.318 | 0.738 |
| F2_P2 | M5_vs_M4 | brier | +0.0001 | [-0.0009, +0.0012] | 0.715 | 0.878 |
| F2_P2 | M5_vs_M4 | log_loss | +0.0004 | [-0.0022, +0.0030] | 0.745 | 0.889 |
| F2_P2 | M6_vs_M4 | brier | -0.0001 | [-0.0015, +0.0011] | 0.839 | 0.91 |
| F2_P2 | M6_vs_M4 | log_loss | -0.0006 | [-0.0042, +0.0027] | 0.725 | 0.878 |
| F2_P2 | M6_vs_M5 | brier | -0.0003 | [-0.0008, +0.0003] | 0.372 | 0.754 |
| F2_P2 | M6_vs_M5 | log_loss | -0.0010 | [-0.0032, +0.0012] | 0.43 | 0.783 |

## 7. Counterfactual cash-out / live-NO threshold evaluation

Signal: enter NO when model NO prob (1 - p_over) >= theta. Cost includes exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` or maker stress `ceil(0.0175*p*(1-p)*100)/100` plus live-spread stress; synthetic market proxy = shrunk linear-pace Poisson (haircut 0.95). All rows are counterfactual, not executable edge.

| Fold | Model | Theta | Fee | Stress | n | Event rate | Mean cost | ROI | 95% CI (game) | p | BH q |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|
| F1 | M2 | 0.80 | taker | 0.02 | 3569 | 0.2791 | 0.9861 | -0.2689 | [-0.2834, -0.2545] | 0.002 | 0.002 |
| F1 | M3 | 0.80 | taker | 0.02 | 1084 | 0.2611 | 1.0264 | -0.2800 | [-0.3062, -0.2554] | 0.002 | 0.002 |
| F1 | M4 | 0.80 | taker | 0.02 | 2748 | 0.2562 | 1.0074 | -0.2617 | [-0.2776, -0.2456] | 0.002 | 0.002 |
| F1 | M5 | 0.80 | taker | 0.02 | 9737 | 0.3544 | 0.8154 | -0.2083 | [-0.2189, -0.1968] | 0.002 | 0.002 |
| F1 | M6 | 0.80 | taker | 0.02 | 1570 | 0.2567 | 1.0223 | -0.2729 | [-0.2924, -0.2517] | 0.002 | 0.002 |
| F2 | M2 | 0.80 | taker | 0.02 | 3321 | 0.2659 | 0.9862 | -0.2556 | [-0.2711, -0.2407] | 0.002 | 0.002 |
| F2 | M3 | 0.80 | taker | 0.02 | 846 | 0.2494 | 1.0266 | -0.2689 | [-0.2995, -0.2409] | 0.002 | 0.002 |
| F2 | M4 | 0.80 | taker | 0.02 | 2531 | 0.2517 | 1.0066 | -0.2566 | [-0.2734, -0.2401] | 0.002 | 0.002 |
| F2 | M5 | 0.80 | taker | 0.02 | 9376 | 0.3462 | 0.8102 | -0.1930 | [-0.2048, -0.1818] | 0.002 | 0.002 |
| F2 | M6 | 0.80 | taker | 0.02 | 1254 | 0.2376 | 1.0227 | -0.2546 | [-0.2789, -0.2290] | 0.002 | 0.002 |

All threshold ROIs are strongly negative; with no real live-ask panel there is no executable cash-out/live-NO edge.

## 8. Statistical rigor, gates & verdict

- Clustered bootstrap B=1000 on both `gid` (game) and `date_et` (date); seed 322322.
- Benjamini-Hochberg + Holm applied within fold-family and across ALL OOS score tests (432; BH<=0.05: 283) and separately across all counterfactual ROI cells (480; BH<=0.05: 480).
- **EDGE:** False — no real executable live ask/quote panel; counterfactual ROI negative in both folds.
- **DEPLOYABLE FIX:** False — best upgraded model M6 beats the empirical logistic baseline M3 on OOS Brier and log-loss in both NBA folds with BH q<=0.05: F1=False, F2=True; M6 beats Poisson M2: F1=True, F2=True.
- **Mechanism note:** M4 (EB-shrunk player dispersion alpha_i) and M5 (Q1-margin + foul-state + remaining-minutes truncation NB2) vs M2/M3: M4 alpha_pool F1/F2 = 0.260/0.266; M5 alpha_pool F1/F2 = 0.259/0.266; remaining-minutes sigma_R F1/F2 = 5.505/5.481.
- **Verdict = NO EDGE.**

## 9. Artifacts

- `fbq322_overdispersed_nb2_survival_hazard_live_remaining_time.py`
- `fbq322_overdispersed_nb2_survival_hazard_live_remaining_time.json`
- `fbq322_overdispersed_nb2_survival_hazard_live_remaining_time.md`
- No intermediate raw prediction dumps retained. No SQLite opened, no bets/APIs/secrets, no git commit or push.
