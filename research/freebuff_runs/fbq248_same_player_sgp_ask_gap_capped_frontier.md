# FBQ-248: Same-Player Aligned K=3..4 Real-Ask-Filtered & Ask-Gap-Capped SGP Frontier (NBA & NHL)

**Verdict: NO EDGE**

Research only. Read-only inputs were used; no database was opened, no live orders/RFQs were sent, no credential files were read, and nothing was committed or pushed.

## 1. Hypothesis
Filtering same-player aligned K=3..4 SGP combos by (a) per-leg ask-over-fair surcharge cap `ask_i - p_fair_i <= tau`, `tau in {0.00, 0.01, 0.02, 0.03}` and (b) player usage/minutes-stability tier recovers positive post-fee, post-RFQ-haircut ROI on F1/F2 historical proxies and on F3 Dec 2026 real Kalshi asks.

## 2. Data and fixed split
- `fs_nba_base.parquet`: 73146 main-line legs; seasons {'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}. Same-player aligned tuples use all-over (YES) and all-under (NO) tuples across PTS/REB/AST/3PM.
- F1: train 2023-24 -> test 2024-25. F2: train 2023-24..2024-25 -> test 2025-26. Zero gid overlap by season split; Nov 28-29 excluded. F3: zero-refit Dec 2026 real Kalshi ask forward panel (`fs_parlay_forward_legs.parquet`).
- F3 NBA main-line same-player aligned ticket counts: {'2': 5792, '3': 3361, '4': 766}. F3 NHL counts: {'2': 7, '3': 0, '4': 0}.
- fs_parlay_legs NHL has only player_points and player_shots_on_goal (no historical goals prop); K=3..4 NHL historical not available. Dec 2026 F3 NHL has too few multi-market same-player groups for K>=2 CI.
- Historical consensus ask gap (NBA): over median 0.0338, under median 0.0343; direct retention at tau {'0.0': 0.0, '0.01': 0.00020506931342793863, '0.02': 0.004825964509337489, '0.03': 0.184042873157794}. These are vig-inclusive book consensus asks, not real Kalshi ask-over-fair gaps; therefore F1/F2 stress tests inject the FBQ-215 empirical real-ask gap distribution onto fair leg probabilities.

### FBQ-215 empirical ask-over-fair gap pools (forward panel, Nov train / Dec test)
| sport | Nov n | Nov mean | Nov q25 | Nov q50 | Nov q75 | Nov q90 | Dec n | Dec q50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 0 | n/a | n/a | n/a | n/a | n/a | 7146 | 0.0035 |
| NHL | 301 | -0.0117 | -0.0370 | -0.0210 | -0.0040 | 0.0299 | 367 | 0.0150 |

The F1/F2 injection uses the FBQ-215 empirical ask-over-fair gap distribution by sport from the forward panel (NBA has only Dec forward rows: n=7146; NHL n=668). This is an execution-stress distribution, not a model refit or outcome leakage.

## 3. Training-only empirical joint lift L(stat_tuple, usage_tier, spread_regime)
L = P(all K hit) / mean product of fair leg probabilities. Usage tier: high_stable if training-fold `min_mean >= median` and `pct_min24 >= median`, else low_stable. Spread regime: close if `|spread_proxy_home| <= training median`, else wide.
#### F1_2024-25 (train seasons {'min_mean_median': 27.2, 'pct_min24_median': 0.7666666666666667, 'abs_spread_median': 7.050000000000001})
| K | stat_tuple | side | usage_tier | spread_regime | n | q | mean prod p | L |
|---|---|---|---|---|---:|---:|---:|---:|
| 4 | pts+reb+ast+tpm | NO | low_stable | wide | 1445 | 0.1571 | 0.0652 | 2.411 |
| 4 | pts+reb+ast+tpm | NO | low_stable | close | 1457 | 0.1524 | 0.0651 | 2.341 |
| 4 | pts+reb+ast+tpm | NO | high_stable | close | 1280 | 0.1437 | 0.0637 | 2.256 |
| 4 | pts+reb+ast+tpm | NO | high_stable | wide | 1264 | 0.1424 | 0.0640 | 2.225 |
| 3 | pts+reb+tpm | NO | high_stable | wide | 1278 | 0.2527 | 0.1276 | 1.981 |
| 3 | pts+reb+tpm | NO | low_stable | close | 1536 | 0.2559 | 0.1292 | 1.981 |
| 3 | pts+reb+tpm | NO | low_stable | wide | 1543 | 0.2528 | 0.1297 | 1.949 |
| 4 | pts+reb+ast+tpm | YES | low_stable | wide | 1445 | 0.1142 | 0.0598 | 1.909 |
| 4 | pts+reb+ast+tpm | YES | low_stable | close | 1457 | 0.1119 | 0.0601 | 1.861 |
| 4 | pts+reb+ast+tpm | YES | high_stable | close | 1280 | 0.1109 | 0.0611 | 1.814 |
| 3 | pts+reb+tpm | NO | high_stable | close | 1299 | 0.2294 | 0.1267 | 1.811 |
| 3 | pts+ast+tpm | NO | low_stable | wide | 1446 | 0.2268 | 0.1297 | 1.749 |

#### F2_2025-26 (train seasons {'min_mean_median': 27.133333333333333, 'pct_min24_median': 0.7333333333333333, 'abs_spread_median': 7.175})
| K | stat_tuple | side | usage_tier | spread_regime | n | q | mean prod p | L |
|---|---|---|---|---|---:|---:|---:|---:|
| 4 | pts+reb+ast+tpm | NO | low_stable | wide | 2795 | 0.1596 | 0.0663 | 2.405 |
| 4 | pts+reb+ast+tpm | NO | low_stable | close | 2833 | 0.1578 | 0.0663 | 2.381 |
| 4 | pts+reb+ast+tpm | NO | high_stable | wide | 2727 | 0.1342 | 0.0647 | 2.076 |
| 4 | pts+reb+ast+tpm | NO | high_stable | close | 2746 | 0.1311 | 0.0645 | 2.034 |
| 3 | pts+reb+tpm | NO | low_stable | close | 2969 | 0.2607 | 0.1312 | 1.987 |
| 3 | pts+reb+tpm | NO | low_stable | wide | 2951 | 0.2484 | 0.1317 | 1.886 |
| 3 | pts+reb+tpm | NO | high_stable | wide | 2745 | 0.2342 | 0.1287 | 1.820 |
| 4 | pts+reb+ast+tpm | YES | low_stable | close | 2833 | 0.1070 | 0.0590 | 1.813 |
| 3 | pts+ast+tpm | NO | low_stable | wide | 2813 | 0.2360 | 0.1314 | 1.797 |
| 3 | pts+ast+tpm | NO | low_stable | close | 2843 | 0.2357 | 0.1312 | 1.796 |
| 4 | pts+reb+ast+tpm | YES | low_stable | wide | 2795 | 0.1048 | 0.0588 | 1.784 |
| 3 | pts+reb+tpm | NO | high_stable | close | 2768 | 0.2215 | 0.1278 | 1.732 |

## 4. F1/F2 OOS cells under ask-gap filtering (H=0.7705)
Cost = product of ask_i (historical fair + injected FBQ-215 gap) / H + exact taker fee; ask-gap filter keeps tickets with max_i(ask_i - p_fair_i) <= tau. Bootstraps B=1000, date- and game-clustered. BH/Holm correction is applied across all F1/F2 tested cells.
- Total F1/F2 NBA cells: 88; NHL cells: 8.
### Test season 2024-25 (top 12 point ROI cells)
| K | usage_tier | spread_regime | tau | n | retention | ROI | date CI | game CI | p date | BH q | log wealth | singles taker |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| 4 | low_stable | close | 0.03 | 2492 | 0.870 | +45.03% | [+31.75%, +58.85%] | [+31.10%, +58.31%] | 0.0010 | 0.005 | 0.00418 | -4.57% |
| 4 | low_stable | close | 0.02 | 2261 | 0.789 | +43.75% | [+29.63%, +59.81%] | [+28.95%, +58.91%] | 0.0010 | 0.005 | 0.00400 | -4.76% |
| 4 | low_stable | wide | 0.01 | 1309 | 0.452 | +42.76% | [+24.05%, +61.86%] | [+25.30%, +62.48%] | 0.0010 | 0.005 | 0.00342 | -4.84% |
| 4 | low_stable | wide | 0.02 | 2331 | 0.805 | +38.93% | [+26.24%, +51.44%] | [+24.87%, +52.08%] | 0.0010 | 0.005 | 0.00308 | -4.39% |
| 4 | low_stable | wide | 0.03 | 2549 | 0.881 | +38.30% | [+26.78%, +50.49%] | [+25.46%, +50.83%] | 0.0010 | 0.005 | 0.00308 | -4.59% |
| 4 | low_stable | close | 0.01 | 1238 | 0.432 | +34.06% | [+15.73%, +54.95%] | [+14.98%, +52.49%] | 0.0010 | 0.005 | 0.00319 | -6.22% |
| 4 | high_stable | wide | 0.01 | 1226 | 0.433 | +28.80% | [+9.75%, +48.93%] | [+9.85%, +49.47%] | 0.0040 | 0.017 | 0.00232 | -3.34% |
| 3 | low_stable | wide | 0.00 | 333 | 0.027 | +25.65% | [-1.15%, +53.89%] | [+0.96%, +54.71%] | 0.0360 | 0.096 | 0.00237 | -0.27% |
| 4 | high_stable | wide | 0.02 | 2232 | 0.788 | +23.80% | [+8.33%, +40.25%] | [+9.76%, +37.54%] | 0.0020 | 0.010 | 0.00176 | -4.63% |
| 4 | high_stable | wide | 0.03 | 2490 | 0.879 | +22.53% | [+8.87%, +36.44%] | [+10.17%, +34.84%] | 0.0010 | 0.005 | 0.00175 | -4.37% |
| 4 | high_stable | close | 0.02 | 2167 | 0.797 | +20.60% | [+7.20%, +33.36%] | [+7.97%, +35.18%] | 0.0030 | 0.013 | 0.00138 | -3.62% |
| 4 | high_stable | close | 0.03 | 2383 | 0.877 | +17.77% | [+4.92%, +31.02%] | [+3.65%, +31.56%] | 0.0030 | 0.013 | 0.00113 | -4.36% |

### Test season 2025-26 (top 12 point ROI cells)
| K | usage_tier | spread_regime | tau | n | retention | ROI | date CI | game CI | p date | BH q | log wealth | singles taker |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| 4 | low_stable | close | 0.01 | 1124 | 0.415 | +54.41% | [+32.60%, +78.13%] | [+32.50%, +79.33%] | 0.0010 | 0.005 | 0.00454 | -4.36% |
| 4 | low_stable | close | 0.03 | 2335 | 0.862 | +47.97% | [+35.16%, +61.07%] | [+33.70%, +62.11%] | 0.0010 | 0.005 | 0.00398 | -4.46% |
| 4 | low_stable | wide | 0.03 | 1893 | 0.875 | +43.66% | [+28.12%, +60.14%] | [+28.60%, +59.48%] | 0.0010 | 0.005 | 0.00370 | -5.19% |
| 4 | low_stable | close | 0.02 | 2107 | 0.778 | +42.39% | [+29.67%, +56.46%] | [+28.86%, +56.54%] | 0.0010 | 0.005 | 0.00345 | -4.72% |
| 4 | high_stable | close | 0.01 | 1346 | 0.429 | +39.65% | [+20.05%, +60.97%] | [+20.54%, +58.59%] | 0.0010 | 0.005 | 0.00337 | -1.96% |
| 4 | low_stable | wide | 0.02 | 1712 | 0.791 | +38.49% | [+21.92%, +54.57%] | [+22.65%, +54.80%] | 0.0010 | 0.005 | 0.00315 | -5.57% |
| 4 | high_stable | close | 0.02 | 2408 | 0.768 | +32.73% | [+18.62%, +46.71%] | [+18.15%, +48.16%] | 0.0010 | 0.005 | 0.00266 | -3.43% |
| 4 | high_stable | wide | 0.01 | 904 | 0.416 | +32.47% | [+7.97%, +55.00%] | [+11.31%, +55.64%] | 0.0060 | 0.021 | 0.00280 | -2.24% |
| 4 | high_stable | close | 0.03 | 2703 | 0.862 | +32.05% | [+19.95%, +46.29%] | [+18.09%, +45.56%] | 0.0010 | 0.005 | 0.00266 | -3.98% |
| 3 | low_stable | wide | 0.00 | 242 | 0.026 | +30.60% | [-0.27%, +65.67%] | [-0.82%, +63.98%] | 0.0270 | 0.074 | 0.00284 | -2.06% |
| 4 | low_stable | wide | 0.01 | 965 | 0.446 | +28.76% | [+3.47%, +53.22%] | [+7.47%, +53.24%] | 0.0110 | 0.033 | 0.00208 | -6.68% |
| 4 | high_stable | wide | 0.02 | 1735 | 0.798 | +24.60% | [+10.40%, +39.75%] | [+10.14%, +39.92%] | 0.0010 | 0.005 | 0.00205 | -3.38% |

### Pass/Fail gate cells
| K | tier | regime | tau | L_train | F1 ROI [date CI] | F1 q | F2 ROI [date CI] | F2 q | F3 NBA ROI @H=0.7705 | pass |
|---|---|---|---:|---:|---|---:|---|---:|---:|---|
| 4 | low_stable | close | 0.03 | 2.097 | +45.03% [+31.75%, +58.85%] | 0.005 | +47.97% [+35.16%, +61.07%] | 0.005 | -16.86% | False |
| 4 | low_stable | close | 0.02 | 2.097 | +43.75% [+29.63%, +59.81%] | 0.005 | +42.39% [+29.67%, +56.46%] | 0.005 | -17.48% | False |
| 4 | low_stable | wide | 0.01 | 2.095 | +42.76% [+24.05%, +61.86%] | 0.005 | +28.76% [+3.47%, +53.22%] | 0.033 | -15.47% | False |
| 4 | low_stable | wide | 0.02 | 2.095 | +38.93% [+26.24%, +51.44%] | 0.005 | +38.49% [+21.92%, +54.57%] | 0.005 | -17.48% | False |
| 4 | low_stable | wide | 0.03 | 2.095 | +38.30% [+26.78%, +50.49%] | 0.005 | +43.66% [+28.12%, +60.14%] | 0.005 | -16.86% | False |
| 4 | low_stable | close | 0.01 | 2.097 | +34.06% [+15.73%, +54.95%] | 0.005 | +54.41% [+32.60%, +78.13%] | 0.005 | -15.47% | False |
| 4 | high_stable | wide | 0.01 | 1.873 | +28.80% [+9.75%, +48.93%] | 0.017 | +32.47% [+7.97%, +55.00%] | 0.021 | -15.47% | False |
| 3 | low_stable | wide | 0.00 | 1.528 | +25.65% [-1.15%, +53.89%] | 0.096 | +30.60% [-0.27%, +65.67%] | 0.074 | -5.12% | False |
| 4 | high_stable | wide | 0.02 | 1.873 | +23.80% [+8.33%, +40.25%] | 0.010 | +24.60% [+10.40%, +39.75%] | 0.005 | -17.48% | False |
| 4 | high_stable | wide | 0.03 | 1.873 | +22.53% [+8.87%, +36.44%] | 0.005 | +21.46% [+7.41%, +34.92%] | 0.019 | -16.86% | False |
| 4 | high_stable | close | 0.02 | 1.881 | +20.60% [+7.20%, +33.36%] | 0.013 | +32.73% [+18.62%, +46.71%] | 0.005 | -17.48% | False |
| 4 | high_stable | close | 0.03 | 1.881 | +17.77% [+4.92%, +31.02%] | 0.013 | +32.05% [+19.95%, +46.29%] | 0.005 | -16.86% | False |
| 3 | high_stable | close | 0.00 | 1.414 | +16.53% [-7.52%, +40.94%] | 0.211 | -0.75% [-26.86%, +27.14%] | 1.000 | -5.12% | False |
| 4 | high_stable | close | 0.01 | 1.881 | +14.26% [-4.16%, +33.35%] | 0.162 | +39.65% [+20.05%, +60.97%] | 0.005 | -15.47% | False |
| 3 | low_stable | close | 0.01 | 1.526 | +9.98% [+2.32%, +17.82%] | 0.021 | +13.81% [+7.21%, +20.35%] | 0.005 | -18.53% | False |
| 3 | low_stable | close | 0.03 | 1.526 | +9.02% [+2.58%, +15.64%] | 0.019 | +9.69% [+4.28%, +15.81%] | 0.005 | -20.23% | False |
| 3 | low_stable | close | 0.00 | 1.526 | +8.51% [-14.41%, +33.83%] | 0.561 | +24.10% [-8.20%, +57.32%] | 0.187 | -5.12% | False |
| 3 | low_stable | close | 0.02 | 1.526 | +8.07% [+1.62%, +14.64%] | 0.023 | +10.70% [+4.86%, +16.29%] | 0.005 | -20.17% | False |
| 3 | low_stable | wide | 0.03 | 1.528 | +6.52% [+1.04%, +12.30%] | 0.035 | +8.11% [+1.92%, +14.74%] | 0.028 | -20.23% | False |
| 3 | low_stable | wide | 0.02 | 1.528 | +5.77% [+0.43%, +11.55%] | 0.059 | +8.19% [+1.59%, +15.30%] | 0.028 | -20.17% | False |

## 5. F3 Dec 2026 real-ask NBA same-player aligned results (H=0.7705)
Cost = product of real Kalshi asks / H + exact taker fee; filter keeps tickets with max_i(ask_i - f_p_model_i) <= tau. Unfiltered FBQ-216 reference uses fair-product / H + fee (FBQ-216 convention).
| K | tau | n | retention | filtered ROI | date CI | game CI | p date | log wealth | singles taker | FBQ-216 unfiltered fair ROI | improvement bps |
|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| 2 | 0.00 | 765 | 0.132 | -16.56% | [-24.33%, -10.44%] | [-22.99%, -9.84%] | 1.0000 | -0.00165 | n/a | -22.72% | +616.7 |
| 2 | 0.01 | 3860 | 0.666 | -21.57% | [-24.01%, -19.39%] | [-24.11%, -19.33%] | 1.0000 | -0.00214 | n/a | -22.72% | +115.1 |
| 2 | 0.02 | 5259 | 0.908 | -22.34% | [-23.77%, -20.95%] | [-24.16%, -20.54%] | 1.0000 | -0.00223 | n/a | -22.72% | +38.3 |
| 2 | 0.03 | 5550 | 0.958 | -22.62% | [-24.09%, -21.24%] | [-24.30%, -20.81%] | 1.0000 | -0.00225 | n/a | -22.72% | +10.7 |
| 3 | 0.00 | 224 | 0.067 | -5.12% | [-25.45%, +13.89%] | [-24.57%, +12.95%] | 0.6384 | -0.00040 | n/a | -20.56% | +1544.1 |
| 3 | 0.01 | 1931 | 0.575 | -18.53% | [-23.49%, -13.09%] | [-23.03%, -13.64%] | 1.0000 | -0.00176 | n/a | -20.56% | +202.7 |
| 3 | 0.02 | 2969 | 0.883 | -20.17% | [-22.30%, -18.01%] | [-23.59%, -16.55%] | 1.0000 | -0.00194 | n/a | -20.56% | +39.0 |
| 3 | 0.03 | 3215 | 0.957 | -20.23% | [-22.52%, -18.34%] | [-23.49%, -17.03%] | 1.0000 | -0.00196 | n/a | -20.56% | +33.2 |
| 4 | 0.00 | 31 | 0.040 | +20.22% | [-27.45%, +90.73%] | [-27.06%, +67.68%] | 0.2238 | 0.00243 | n/a | -17.11% | +3732.1 |
| 4 | 0.01 | 383 | 0.500 | -15.47% | [-24.24%, -5.73%] | [-24.10%, -6.80%] | 0.9980 | -0.00132 | n/a | -17.11% | +163.5 |
| 4 | 0.02 | 654 | 0.854 | -17.48% | [-20.77%, -13.21%] | [-22.85%, -12.03%] | 1.0000 | -0.00155 | n/a | -17.11% | -37.1 |
| 4 | 0.03 | 726 | 0.948 | -16.86% | [-20.42%, -12.75%] | [-22.22%, -11.66%] | 1.0000 | -0.00152 | n/a | -17.11% | +24.1 |

### Deployable-fix candidate scan (F3 NBA, H=0.7705)
| K | tau | F3 ROI [date CI] | retention | improvement vs unfiltered FBQ-216 (bps) | F1 positive cell | F2 positive cell | candidate |
|---:|---:|---|---:|---:|---|---|---|
| 2 | 0.00 | -16.56% [-24.33%, -10.44%] | 0.132 | +616.7 | False | False | False |
| 2 | 0.01 | -21.57% [-24.01%, -19.39%] | 0.666 | +115.1 | False | False | False |
| 2 | 0.02 | -22.34% [-23.77%, -20.95%] | 0.908 | +38.3 | False | False | False |
| 2 | 0.03 | -22.62% [-24.09%, -21.24%] | 0.958 | +10.7 | False | False | False |
| 3 | 0.00 | -5.12% [-25.45%, +13.89%] | 0.067 | +1544.1 | False | False | False |
| 3 | 0.01 | -18.53% [-23.49%, -13.09%] | 0.575 | +202.7 | True | True | False |
| 3 | 0.02 | -20.17% [-22.30%, -18.01%] | 0.883 | +39.0 | True | True | False |
| 3 | 0.03 | -20.23% [-22.52%, -18.34%] | 0.957 | +33.2 | True | True | False |
| 4 | 0.00 | +20.22% [-27.45%, +90.73%] | 0.040 | +3732.1 | False | False | False |
| 4 | 0.01 | -15.47% [-24.24%, -5.73%] | 0.500 | +163.5 | True | True | False |
| 4 | 0.02 | -17.48% [-20.77%, -13.21%] | 0.854 | -37.1 | True | True | False |
| 4 | 0.03 | -16.86% [-20.42%, -12.75%] | 0.948 | +24.1 | True | True | False |

## 6. Analytical break-even frontier (L_min, tau_max, H)
p_leg=0.50; ask_over_fair_mult uses empirical FBQ-215 NBA Nov gap draws retained by tau; cost = fair_prod * ask_over_fair_mult / H + taker fee; L_min = cost / fair_prod.
| K | tau | H | retention | ask/fair mult | L_min break-even | ROI at L=1 | ROI at L=2 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 0.00 | 0.7224 | 0.297 | 0.9687 | 1.421 | +181.51% | +463.01% |
| 2 | 0.00 | 0.7705 | 0.297 | 0.9687 | 1.337 | +199.13% | +498.26% |
| 2 | 0.00 | 0.8500 | 0.297 | 0.9687 | 1.220 | +227.97% | +555.94% |
| 2 | 0.00 | 1.0000 | 0.297 | 0.9687 | 1.049 | +281.43% | +662.86% |
| 2 | 0.01 | 0.7224 | 0.812 | 1.0004 | 1.465 | +173.08% | +446.16% |
| 2 | 0.01 | 0.7705 | 0.812 | 1.0004 | 1.378 | +190.21% | +480.42% |
| 2 | 0.01 | 0.8500 | 0.812 | 1.0004 | 1.257 | +218.25% | +536.49% |
| 2 | 0.01 | 1.0000 | 0.812 | 1.0004 | 1.080 | +270.25% | +640.50% |
| 2 | 0.02 | 0.7224 | 0.942 | 1.0078 | 1.475 | +171.17% | +442.35% |
| 2 | 0.02 | 0.7705 | 0.942 | 1.0078 | 1.388 | +188.19% | +476.38% |
| 2 | 0.02 | 0.8500 | 0.942 | 1.0078 | 1.266 | +216.04% | +532.09% |
| 2 | 0.02 | 1.0000 | 0.942 | 1.0078 | 1.088 | +267.71% | +635.43% |
| 2 | 0.03 | 0.7224 | 0.966 | 1.0097 | 1.478 | +170.70% | +441.41% |
| 2 | 0.03 | 0.7705 | 0.966 | 1.0097 | 1.390 | +187.69% | +475.38% |
| 2 | 0.03 | 0.8500 | 0.966 | 1.0097 | 1.268 | +215.50% | +531.00% |
| 2 | 0.03 | 1.0000 | 0.966 | 1.0097 | 1.090 | +267.09% | +634.18% |
| 3 | 0.00 | 0.7224 | 0.297 | 0.9537 | 1.400 | +471.35% | +1042.70% |
| 3 | 0.00 | 0.7705 | 0.297 | 0.9537 | 1.318 | +507.08% | +1114.16% |
| 3 | 0.00 | 0.8500 | 0.297 | 0.9537 | 1.202 | +565.55% | +1231.10% |
| 3 | 0.00 | 1.0000 | 0.297 | 0.9537 | 1.034 | +673.91% | +1447.83% |
| 3 | 0.01 | 0.7224 | 0.812 | 1.0002 | 1.545 | +417.93% | +935.87% |
| 3 | 0.01 | 0.7705 | 0.812 | 1.0002 | 1.378 | +480.48% | +1060.97% |
| 3 | 0.01 | 0.8500 | 0.812 | 1.0002 | 1.257 | +536.57% | +1173.13% |
| 3 | 0.01 | 1.0000 | 0.812 | 1.0002 | 1.080 | +640.58% | +1381.16% |
| 3 | 0.02 | 0.7224 | 0.942 | 1.0121 | 1.561 | +412.51% | +925.01% |
| 3 | 0.02 | 0.7705 | 0.942 | 1.0121 | 1.393 | +474.09% | +1048.19% |
| 3 | 0.02 | 0.8500 | 0.942 | 1.0121 | 1.271 | +529.60% | +1159.20% |
| 3 | 0.02 | 1.0000 | 0.942 | 1.0121 | 1.092 | +632.57% | +1365.13% |
| 3 | 0.03 | 0.7224 | 0.966 | 1.0152 | 1.565 | +411.07% | +922.13% |
| 3 | 0.03 | 0.7705 | 0.966 | 1.0152 | 1.398 | +472.40% | +1044.80% |
| 3 | 0.03 | 0.8500 | 0.966 | 1.0152 | 1.274 | +527.75% | +1155.51% |
| 3 | 0.03 | 1.0000 | 0.966 | 1.0152 | 1.095 | +630.44% | +1360.88% |
| 4 | 0.00 | 0.7224 | 0.297 | 0.9384 | 1.459 | +996.62% | +2093.24% |
| 4 | 0.00 | 0.7705 | 0.297 | 0.9384 | 1.378 | +1061.16% | +2222.31% |
| 4 | 0.00 | 0.8500 | 0.297 | 0.9384 | 1.264 | +1165.80% | +2431.60% |
| 4 | 0.00 | 1.0000 | 0.297 | 0.9384 | 1.098 | +1356.64% | +2813.28% |
| 4 | 0.01 | 0.7224 | 0.812 | 0.9998 | 1.544 | +936.25% | +1972.51% |
| 4 | 0.01 | 0.7705 | 0.812 | 0.9998 | 1.458 | +997.68% | +2095.36% |
| 4 | 0.01 | 0.8500 | 0.812 | 0.9998 | 1.336 | +1097.38% | +2294.75% |
| 4 | 0.01 | 1.0000 | 0.812 | 0.9998 | 1.160 | +1279.53% | +2659.06% |
| 4 | 0.02 | 0.7224 | 0.942 | 1.0153 | 1.565 | +922.06% | +1944.13% |
| 4 | 0.02 | 0.7705 | 0.942 | 1.0153 | 1.478 | +982.75% | +2065.50% |
| 4 | 0.02 | 0.8500 | 0.942 | 1.0153 | 1.354 | +1081.27% | +2262.54% |
| 4 | 0.02 | 1.0000 | 0.942 | 1.0153 | 1.175 | +1261.35% | +2622.70% |
| 4 | 0.03 | 0.7224 | 0.966 | 1.0194 | 1.571 | +918.36% | +1936.73% |
| 4 | 0.03 | 0.7705 | 0.966 | 1.0194 | 1.483 | +978.85% | +2057.71% |
| 4 | 0.03 | 0.8500 | 0.966 | 1.0194 | 1.359 | +1077.07% | +2254.13% |
| 4 | 0.03 | 1.0000 | 0.966 | 1.0194 | 1.179 | +1256.61% | +2613.21% |

## 7. Verdict and caveats
- **EDGE gate: False.** Requires a training-selected (K, tier, tau) cell with positive OOS ROI, date & game 95% CI > 0, BH q <= 0.05 in BOTH F1 and F2, and non-negative F3 real-ask ROI.
- **DEPLOYABLE FIX gate: False.** Requires a tau cap improving F3 real-ask SGP ROI over unfiltered FBQ-216 by >= +500 bps with positive F1/F2 replication.
- **Verdict: NO EDGE.**
- Caveats: historical `po`/`pu` are consensus book-proxy asks with ~3.4c vig, not executable Kalshi asks; F1/F2 ask-gap filtering uses the FBQ-215 real-ask gap distribution injected onto fair probabilities. F3 usage/minutes-stability tier is unavailable in the forward leg table, so F3 is evaluated on all same-player tickets by K and tau only. Historical NHL has only points and shots-on-goal (no goals prop, no K=3..4); F3 NHL Dec 2026 has too few aligned multi-market same-player tickets to support clustered inference. Same-player tuples are drawn from main lines only and are conditional on available stat combinations.
