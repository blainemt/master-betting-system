# FBQ-269: Latent Minutes-Shock Mixture Model for Same-Player NO Lift

**Verdict: NO EDGE**

Research only. Read-only derived files were used. No SQLite database was opened. No live orders/RFQs/APIs were called. No credential files were read. No git commit or push.

## 1. Hypothesis
A two-component latent minutes-shock mixture:

`P(all NO | X) = p_shock(X) * P(all NO | shock) + (1 - p_shock(X)) * prod_j P(NO_j | normal)`

where `p_shock(X)` is fitted strictly from lagged pregame features (past games only): `min_mean, min_cv, shock_frac, pct_min24, p_pf36, abs_spread, b2b, rest_days, starter_pf`. Shock label in training is realized `min_actual < 0.75 * lagged min_mean`. The mixture is compared with the FBQ-248 static usage-tier lift baseline on OOS joint log-loss and Brier, and top-decile shock-risk same-player NO bundles are tested for post-fee ROI under Kalshi taker fee, `H=0.7705`, and the FBQ-215/248 empirical NBA ask-gap distribution (F3 uses real asks).

## 2. Data and fixed split
- `fs_nba_base.parquet`: 73,146 legs across seasons {'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}.
- F1: train 2023-24 -> test 2024-25. F2: train 2023-24..2024-25 -> test 2025-26. Zero `gid` overlap; dates ['11-28', '11-29'] excluded.
- F3: zero-refit Dec 2026 real-ask forward sanity check (`fs_parlay_forward_legs.parquet`). The forward panel has no 2026-27 lagged minutes features; F3 shock risk uses last-known 2025-26 player features by name and is therefore a secondary approximation.
- Ask-gap pool: fs_parlay_forward_legs.parquet NBA all-side forward gap=ask-f_p_model, n=7,146, dates 2026-12-01..2026-12-16, mean=0.0045, median=0.0035, q90=0.0148.

## 3. Fold details
| Fold | Train seasons | Test season | Shock AUC (test diag) | Shock rate train fit | Mean p_shock test | Train bundles | Test bundles |
|---|---|---|---:|---:|---:|---:|---:|
| F1_2024-25 | 2023-24 | 2024-25 | 0.694 | 0.109 | 0.1098 | 63,459 | 65,078 |
| F2_2025-26 | 2023-24, 2024-25 | 2025-26 | 0.690 | 0.115 | 0.1115 | 128,537 | 59,633 |

## 4. OOS proper-score comparison: mixture vs static usage-tier lift
Difference is `mixture - static baseline`; negative means mixture is better. CIs are 95% cluster bootstrap (B=1,000) by date and game; p is one-sided for improvement; BH/Holm applied across all tests in the study.
| Fold | K | Metric | Baseline | n | Mixture | Baseline | Diff | Date CI | Game CI | q_BH date | q_BH gid |
|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|
| F1_2024-25 | 2 | brier | static_tier+spread | 36,116 | 0.2106 | 0.2105 | +0.0001 | [-0.0004, +0.0006] | [-0.0004, +0.0005] | 1.000 | 1.000 |
| F1_2024-25 | 2 | log_loss | static_tier+spread | 36,116 | 0.6112 | 0.6111 | +0.0001 | [-0.0010, +0.0012] | [-0.0009, +0.0011] | 1.000 | 1.000 |
| F1_2024-25 | 3 | brier | static_tier+spread | 23,307 | 0.1608 | 0.1607 | +0.0001 | [-0.0003, +0.0006] | [-0.0003, +0.0006] | 1.000 | 1.000 |
| F1_2024-25 | 3 | log_loss | static_tier+spread | 23,307 | 0.5008 | 0.5007 | +0.0001 | [-0.0011, +0.0015] | [-0.0012, +0.0014] | 1.000 | 1.000 |
| F1_2024-25 | 4 | brier | static_tier+spread | 5,655 | 0.1221 | 0.1219 | +0.0001 | [-0.0003, +0.0006] | [-0.0003, +0.0006] | 1.000 | 1.000 |
| F1_2024-25 | 4 | log_loss | static_tier+spread | 5,655 | 0.4084 | 0.4084 | +0.0000 | [-0.0015, +0.0017] | [-0.0015, +0.0015] | 1.000 | 1.000 |
| F1_2024-25 | pooled | brier | static_tier+spread | 65,078 | 0.1850 | 0.1849 | +0.0001 | [-0.0004, +0.0005] | [-0.0004, +0.0006] | 1.000 | 1.000 |
| F1_2024-25 | pooled | log_loss | static_tier+spread | 65,078 | 0.5540 | 0.5539 | +0.0001 | [-0.0011, +0.0012] | [-0.0011, +0.0012] | 1.000 | 1.000 |
| F2_2025-26 | 2 | brier | static_tier+spread | 33,343 | 0.2122 | 0.2121 | +0.0001 | [-0.0003, +0.0005] | [-0.0003, +0.0005] | 1.000 | 1.000 |
| F2_2025-26 | 2 | log_loss | static_tier+spread | 33,343 | 0.6148 | 0.6145 | +0.0003 | [-0.0006, +0.0012] | [-0.0007, +0.0012] | 1.000 | 1.000 |
| F2_2025-26 | 3 | brier | static_tier+spread | 21,200 | 0.1643 | 0.1641 | +0.0002 | [-0.0002, +0.0006] | [-0.0002, +0.0007] | 1.000 | 1.000 |
| F2_2025-26 | 3 | log_loss | static_tier+spread | 21,200 | 0.5090 | 0.5083 | +0.0007 | [-0.0003, +0.0018] | [-0.0005, +0.0018] | 1.000 | 1.000 |
| F2_2025-26 | 4 | brier | static_tier+spread | 5,090 | 0.1283 | 0.1280 | +0.0003 | [-0.0001, +0.0007] | [-0.0001, +0.0007] | 1.000 | 1.000 |
| F2_2025-26 | 4 | log_loss | static_tier+spread | 5,090 | 0.4237 | 0.4226 | +0.0011 | [-0.0001, +0.0025] | [-0.0004, +0.0025] | 1.000 | 1.000 |
| F2_2025-26 | pooled | brier | static_tier+spread | 59,633 | 0.1880 | 0.1878 | +0.0002 | [-0.0002, +0.0006] | [-0.0002, +0.0006] | 1.000 | 1.000 |
| F2_2025-26 | pooled | log_loss | static_tier+spread | 59,633 | 0.5609 | 0.5604 | +0.0005 | [-0.0005, +0.0015] | [-0.0006, +0.0015] | 1.000 | 1.000 |

Static tier-only baseline sensitivity (all 24 fold/K/metric cells pass): **False**.

## 5. Top-decile shock-risk NO bundle ROI (F1/F2, H=0.7705, taker fee + ask-gap)
Top decile = top 10% of test bundles of each K by predicted `p_shock(X)`. `tau=1.00` means no ask-gap cap; other tau cap `max_i(ask_i - p_no_i) <= tau`. Cost = product of ask legs / H + exact taker fee `ceil(0.07*p*(1-p)*100)/100`. Static low_stable cells use the same ask-gap injection for comparison.
| Fold | K | Variant | tau | n | ROI | Date CI | Game CI | q_BH date | q_BH gid | maker ROI |
|---|---:|---|---:|---:|---:|---|---|---:|---:|---:|
| F1_2024-25 | 2 | mixture_top_decile_shock | 0.00 | 313 | -1.54% | [-18.72%, +13.83%] | [-18.84%, +15.57%] | 1.000 | 1.000 | +1.37% |
| F1_2024-25 | 2 | mixture_top_decile_shock | 0.01 | 2395 | -2.84% | [-10.61%, +5.55%] | [-11.41%, +5.41%] | 1.000 | 1.000 | -0.05% |
| F1_2024-25 | 2 | mixture_top_decile_shock | 0.02 | 3205 | -7.61% | [-15.23%, +0.94%] | [-15.34%, +1.02%] | 1.000 | 1.000 | -4.99% |
| F1_2024-25 | 2 | mixture_top_decile_shock | 0.03 | 3383 | -6.45% | [-14.01%, +2.03%] | [-14.36%, +2.13%] | 1.000 | 1.000 | -3.80% |
| F1_2024-25 | 2 | mixture_top_decile_shock | 1.00 | 3616 | -6.95% | [-14.58%, +0.95%] | [-14.55%, +1.51%] | 1.000 | 1.000 | -4.32% |
| F1_2024-25 | 2 | static_low_stable | 0.00 | 1670 | -2.62% | [-8.81%, +3.85%] | [-9.82%, +4.53%] | 1.000 | 1.000 | +0.26% |
| F1_2024-25 | 2 | static_low_stable | 0.01 | 12485 | -6.79% | [-9.69%, -3.69%] | [-10.09%, -3.60%] | 1.000 | 1.000 | -4.11% |
| F1_2024-25 | 2 | static_low_stable | 0.02 | 16898 | -8.22% | [-10.89%, -5.31%] | [-11.31%, -5.03%] | 1.000 | 1.000 | -5.60% |
| F1_2024-25 | 2 | static_low_stable | 0.03 | 17706 | -8.75% | [-11.64%, -6.07%] | [-11.69%, -5.42%] | 1.000 | 1.000 | -6.15% |
| F1_2024-25 | 2 | static_low_stable | 1.00 | 19034 | -9.22% | [-11.94%, -6.58%] | [-12.13%, -6.28%] | 1.000 | 1.000 | -6.65% |
| F1_2024-25 | 3 | mixture_top_decile_shock | 0.00 | 62 | +34.96% | [-29.00%, +107.23%] | [-24.68%, +102.51%] | 0.483 | 0.437 | +38.07% |
| F1_2024-25 | 3 | mixture_top_decile_shock | 0.01 | 1280 | +26.95% | [+9.05%, +44.02%] | [+7.79%, +46.32%] | 0.020 | 0.016 | +30.27% |
| F1_2024-25 | 3 | mixture_top_decile_shock | 0.02 | 1956 | +25.81% | [+10.11%, +41.61%] | [+8.90%, +41.91%] | 0.005 | 0.012 | +29.09% |
| F1_2024-25 | 3 | mixture_top_decile_shock | 0.03 | 2092 | +24.00% | [+7.90%, +40.73%] | [+8.04%, +40.60%] | 0.009 | 0.009 | +27.29% |
| F1_2024-25 | 3 | mixture_top_decile_shock | 1.00 | 2333 | +22.21% | [+7.04%, +37.68%] | [+5.24%, +38.59%] | 0.016 | 0.012 | +25.54% |
| F1_2024-25 | 3 | static_low_stable | 0.00 | 308 | +41.59% | [+12.24%, +70.54%] | [+13.64%, +72.00%] | 0.009 | 0.009 | +44.76% |
| F1_2024-25 | 3 | static_low_stable | 0.01 | 6441 | +21.43% | [+14.79%, +28.01%] | [+14.48%, +28.97%] | 0.005 | 0.005 | +24.46% |
| F1_2024-25 | 3 | static_low_stable | 0.02 | 10084 | +19.96% | [+13.73%, +25.95%] | [+13.07%, +26.60%] | 0.005 | 0.005 | +23.04% |
| F1_2024-25 | 3 | static_low_stable | 0.03 | 10906 | +18.83% | [+12.76%, +24.98%] | [+12.51%, +25.27%] | 0.005 | 0.005 | +21.91% |
| F1_2024-25 | 3 | static_low_stable | 1.00 | 12064 | +17.61% | [+12.34%, +23.47%] | [+11.19%, +23.91%] | 0.005 | 0.005 | +20.76% |
| F1_2024-25 | 4 | mixture_top_decile_shock | 0.01 | 271 | +73.83% | [+32.15%, +117.97%] | [+29.46%, +126.79%] | 0.005 | 0.005 | +73.83% |
| F1_2024-25 | 4 | mixture_top_decile_shock | 0.02 | 434 | +89.06% | [+56.73%, +125.40%] | [+54.79%, +126.97%] | 0.005 | 0.005 | +89.10% |
| F1_2024-25 | 4 | mixture_top_decile_shock | 0.03 | 480 | +71.84% | [+43.21%, +102.13%] | [+35.17%, +106.24%] | 0.005 | 0.005 | +71.84% |
| F1_2024-25 | 4 | mixture_top_decile_shock | 1.00 | 566 | +70.32% | [+42.09%, +99.34%] | [+42.29%, +102.90%] | 0.005 | 0.005 | +70.41% |
| F1_2024-25 | 4 | static_low_stable | 0.00 | 24 | +107.30% | [-22.44%, +270.41%] | [-53.04%, +303.46%] | 0.269 | 0.365 | +107.30% |
| F1_2024-25 | 4 | static_low_stable | 0.01 | 1264 | +62.56% | [+41.50%, +82.74%] | [+43.87%, +81.50%] | 0.005 | 0.005 | +62.64% |
| F1_2024-25 | 4 | static_low_stable | 0.02 | 2287 | +66.59% | [+53.33%, +81.30%] | [+52.09%, +82.55%] | 0.005 | 0.005 | +66.67% |
| F1_2024-25 | 4 | static_low_stable | 0.03 | 2474 | +66.60% | [+52.76%, +81.35%] | [+51.46%, +80.82%] | 0.005 | 0.005 | +66.68% |
| F1_2024-25 | 4 | static_low_stable | 1.00 | 2879 | +63.93% | [+52.27%, +76.61%] | [+50.73%, +77.74%] | 0.005 | 0.005 | +64.00% |
| F2_2025-26 | 2 | mixture_top_decile_shock | 0.00 | 319 | +1.20% | [-15.64%, +17.84%] | [-16.21%, +18.16%] | 1.000 | 1.000 | +4.21% |
| F2_2025-26 | 2 | mixture_top_decile_shock | 0.01 | 2201 | -9.92% | [-18.02%, -2.42%] | [-17.44%, -1.53%] | 1.000 | 1.000 | -7.32% |
| F2_2025-26 | 2 | mixture_top_decile_shock | 0.02 | 2985 | -12.73% | [-20.61%, -4.68%] | [-20.38%, -4.70%] | 1.000 | 1.000 | -10.22% |
| F2_2025-26 | 2 | mixture_top_decile_shock | 0.03 | 3102 | -11.99% | [-20.20%, -4.40%] | [-19.72%, -4.56%] | 1.000 | 1.000 | -9.47% |
| F2_2025-26 | 2 | mixture_top_decile_shock | 1.00 | 3336 | -13.18% | [-20.45%, -5.58%] | [-20.41%, -6.17%] | 1.000 | 1.000 | -10.71% |
| F2_2025-26 | 2 | static_low_stable | 0.00 | 1477 | -5.84% | [-13.40%, +0.75%] | [-12.59%, +1.72%] | 1.000 | 1.000 | -3.02% |
| F2_2025-26 | 2 | static_low_stable | 0.01 | 11139 | -7.89% | [-11.38%, -4.28%] | [-11.62%, -4.23%] | 1.000 | 1.000 | -5.21% |
| F2_2025-26 | 2 | static_low_stable | 0.02 | 15101 | -8.37% | [-11.63%, -5.20%] | [-11.77%, -4.88%] | 1.000 | 1.000 | -5.73% |
| F2_2025-26 | 2 | static_low_stable | 0.03 | 15792 | -8.65% | [-11.82%, -5.44%] | [-12.35%, -5.22%] | 1.000 | 1.000 | -6.02% |
| F2_2025-26 | 2 | static_low_stable | 1.00 | 16941 | -9.18% | [-12.54%, -6.03%] | [-12.92%, -5.85%] | 1.000 | 1.000 | -6.59% |
| F2_2025-26 | 3 | mixture_top_decile_shock | 0.00 | 66 | -16.98% | [-63.88%, +35.16%] | [-65.03%, +37.98%] | 1.000 | 1.000 | -14.93% |
| F2_2025-26 | 3 | mixture_top_decile_shock | 0.01 | 1188 | +8.20% | [-7.88%, +26.75%] | [-7.89%, +25.07%] | 0.511 | 0.486 | +10.87% |
| F2_2025-26 | 3 | mixture_top_decile_shock | 0.02 | 1768 | +5.09% | [-8.67%, +20.85%] | [-9.84%, +20.86%] | 0.695 | 0.695 | +7.79% |
| F2_2025-26 | 3 | mixture_top_decile_shock | 0.03 | 1933 | +7.46% | [-6.75%, +21.46%] | [-8.27%, +22.36%] | 0.483 | 0.524 | +10.25% |
| F2_2025-26 | 3 | mixture_top_decile_shock | 1.00 | 2121 | +5.18% | [-9.07%, +19.67%] | [-9.39%, +18.85%] | 0.695 | 0.695 | +7.99% |
| F2_2025-26 | 3 | static_low_stable | 0.00 | 254 | +59.86% | [+28.52%, +93.36%] | [+27.22%, +94.26%] | 0.005 | 0.009 | +63.02% |
| F2_2025-26 | 3 | static_low_stable | 0.01 | 5587 | +24.16% | [+17.57%, +31.29%] | [+16.55%, +31.59%] | 0.005 | 0.005 | +27.23% |
| F2_2025-26 | 3 | static_low_stable | 0.02 | 8651 | +20.17% | [+13.46%, +26.70%] | [+13.02%, +27.19%] | 0.005 | 0.005 | +23.19% |
| F2_2025-26 | 3 | static_low_stable | 0.03 | 9418 | +20.01% | [+13.14%, +26.51%] | [+12.68%, +27.32%] | 0.005 | 0.005 | +23.07% |
| F2_2025-26 | 3 | static_low_stable | 1.00 | 10431 | +18.90% | [+12.58%, +25.12%] | [+12.67%, +25.79%] | 0.005 | 0.005 | +22.00% |
| F2_2025-26 | 4 | mixture_top_decile_shock | 0.01 | 226 | +49.76% | [+7.22%, +91.69%] | [+6.12%, +95.61%] | 0.048 | 0.040 | +49.76% |
| F2_2025-26 | 4 | mixture_top_decile_shock | 0.02 | 396 | +25.58% | [-7.33%, +59.55%] | [-6.96%, +59.28%] | 0.220 | 0.220 | +25.61% |
| F2_2025-26 | 4 | mixture_top_decile_shock | 0.03 | 455 | +29.28% | [-1.72%, +61.76%] | [-1.53%, +61.98%] | 0.121 | 0.117 | +29.31% |
| F2_2025-26 | 4 | mixture_top_decile_shock | 1.00 | 509 | +35.00% | [+7.91%, +62.14%] | [+4.98%, +65.73%] | 0.034 | 0.040 | +35.06% |
| F2_2025-26 | 4 | static_low_stable | 0.00 | 22 | +56.42% | [-100.00%, +233.38%] | [-100.00%, +239.34%] | 0.695 | 0.676 | +56.42% |
| F2_2025-26 | 4 | static_low_stable | 0.01 | 1082 | +81.30% | [+60.72%, +104.87%] | [+59.06%, +102.18%] | 0.005 | 0.005 | +81.31% |
| F2_2025-26 | 4 | static_low_stable | 0.02 | 1915 | +69.52% | [+53.22%, +85.49%] | [+53.43%, +85.62%] | 0.005 | 0.005 | +69.54% |
| F2_2025-26 | 4 | static_low_stable | 0.03 | 2145 | +67.18% | [+52.55%, +81.67%] | [+51.80%, +83.20%] | 0.005 | 0.005 | +67.19% |
| F2_2025-26 | 4 | static_low_stable | 1.00 | 2436 | +68.04% | [+54.46%, +82.44%] | [+54.19%, +81.73%] | 0.005 | 0.005 | +68.07% |

## 6. Pass/Fail gate cells (K=2,3 top-decile shock risk)
| K | tau | F1 ROI [date CI] q | F2 ROI [date CI] q | F3 ROI [date CI] | F1 ok | F2 ok | F3 non-neg | edge pass |
|---:|---:|---|---|---|---|---|---|---|
| 2 | 0.00 | -1.54% [-18.72%, +13.83%] q 1.000 | +1.20% [-15.64%, +17.84%] q 1.000 | -35.34% [-48.02%, -18.54%] | False | False | False | False |
| 2 | 0.01 | -2.84% [-10.61%, +5.55%] q 1.000 | -9.92% [-18.02%, -2.42%] q 1.000 | -30.17% [-39.80%, -22.04%] | False | False | False | False |
| 2 | 0.02 | -7.61% [-15.23%, +0.94%] q 1.000 | -12.73% [-20.61%, -4.68%] q 1.000 | -28.66% [-36.96%, -20.76%] | False | False | False | False |
| 2 | 0.03 | -6.45% [-14.01%, +2.03%] q 1.000 | -11.99% [-20.20%, -4.40%] q 1.000 | -28.71% [-36.91%, -21.15%] | False | False | False | False |
| 2 | 1.00 | -6.95% [-14.58%, +0.95%] q 1.000 | -13.18% [-20.45%, -5.58%] q 1.000 | -30.16% [-37.74%, -22.09%] | False | False | False | False |
| 3 | 0.00 | +34.96% [-29.00%, +107.23%] q 0.483 | -16.98% [-63.88%, +35.16%] q 1.000 | n/a | False | False | False | False |
| 3 | 0.01 | +26.95% [+9.05%, +44.02%] q 0.020 | +8.20% [-7.88%, +26.75%] q 0.511 | -35.79% [-55.55%, -19.00%] | True | False | False | False |
| 3 | 0.02 | +25.81% [+10.11%, +41.61%] q 0.005 | +5.09% [-8.67%, +20.85%] q 0.695 | -34.62% [-52.29%, -19.20%] | True | False | False | False |
| 3 | 0.03 | +24.00% [+7.90%, +40.73%] q 0.009 | +7.46% [-6.75%, +21.46%] q 0.483 | -33.29% [-48.31%, -16.98%] | True | False | False | False |
| 3 | 1.00 | +22.21% [+7.04%, +37.68%] q 0.016 | +5.18% [-9.07%, +19.67%] q 0.695 | -34.33% [-47.91%, -20.59%] | True | False | False | False |

## 7. F3 zero-refit Dec 2026 real-ask sanity check
- NBA Dec 2026 forward legs have no 2026-27 lagged minutes features. Shock risk uses last-known 2025-26 player features mapped by normalized name (unknown players imputed to training medians), abs_spread=training median, rest_days=training median, b2b=0. Zero-refit model fitted on all historical seasons (2023-24..2025-26); Dec outcomes are not used for fitting.
- NO bundle counts: {'K2': 3523, 'K3': 2158, 'K4': 512}; known-player feature coverage: 0.937.
| K | tau | n_selected | n | ROI | Date CI | Game CI | maker ROI |
|---:|---:|---:|---:|---:|---|---|---:|
| 2 | 0.00 | 358 | 42 | -35.34% | [-48.02%, -18.54%] | [-55.58%, -9.80%] | -34.51% |
| 2 | 0.01 | 358 | 225 | -30.17% | [-39.80%, -22.04%] | [-44.24%, -17.19%] | -29.82% |
| 2 | 0.02 | 358 | 318 | -28.66% | [-36.96%, -20.76%] | [-39.26%, -18.59%] | -28.34% |
| 2 | 0.03 | 358 | 339 | -28.71% | [-36.91%, -21.15%] | [-40.02%, -18.41%] | -28.39% |
| 2 | 1.00 | 358 | 358 | -30.16% | [-37.74%, -22.09%] | [-40.35%, -19.93%] | -29.85% |
| 3 | 0.01 | 219 | 118 | -35.79% | [-55.55%, -19.00%] | [-59.38%, -11.20%] | -35.21% |
| 3 | 0.02 | 219 | 188 | -34.62% | [-52.29%, -19.20%] | [-52.09%, -17.43%] | -34.02% |
| 3 | 0.03 | 219 | 207 | -33.29% | [-48.31%, -16.98%] | [-50.91%, -15.82%] | -32.67% |
| 3 | 1.00 | 219 | 219 | -34.33% | [-47.91%, -20.59%] | [-51.11%, -18.07%] | -33.70% |
| 4 | 0.00 | 52 | 0 | n/a | n/a | n/a | n/a |
| 4 | 0.01 | 52 | 24 | -45.46% | [-83.38%, -14.72%] | [-83.22%, -4.55%] | -44.71% |
| 4 | 0.02 | 52 | 43 | -42.83% | [-71.12%, -10.29%] | [-71.23%, -15.02%] | -41.97% |
| 4 | 0.03 | 52 | 49 | -39.59% | [-63.85%, -15.13%] | [-64.14%, -14.28%] | -38.67% |
| 4 | 1.00 | 52 | 52 | -39.10% | [-60.92%, -11.22%] | [-64.28%, -13.93%] | -38.15% |

## 8. Frozen evaluator and multiplicity
- Frozen evaluator OOS F1+F2 primary mixture: {'variant': 'fbq269_primary_mixture_oos_F1F2', 'status': 'ok', 'n': 124711, 'hit_rate': 0.2611317365749613, 'brier_model': 0.18646641348478218, 'brier_market': 0.19182166642963733, 'brier_skill_vs_market': 0.027917873118986414, 'log_loss_model': None, 'log_loss_market': 0.5756973210314434, 'roi_pre_fee': 0.3366752614458001, 'roi_post_fee': 0.23707434868050078, 'roi_post_fee_ci_cluster': [0.2095610908595188, 0.26492728163317614], 'p_value_roi_post_fee_le0': 0.000999000999000999, 'metrics_json': 'fbq269_work/eval/fbq269_primary_mixture_oos_F1F2_metrics.json'}
- Frozen evaluator OOS F1+F2 static baseline: {'variant': 'fbq269_static_baseline_oos_F1F2', 'status': 'ok', 'n': 124711, 'hit_rate': 0.2611317365749613, 'brier_model': 0.1863238716757862, 'brier_market': 0.19182166642963733, 'brier_skill_vs_market': 0.028660968576601276, 'log_loss_model': None, 'log_loss_market': 0.5756973210314434, 'roi_pre_fee': 0.3366752614458001, 'roi_post_fee': 0.23707434868050078, 'roi_post_fee_ci_cluster': [0.2095610908595188, 0.26492728163317614], 'p_value_roi_post_fee_le0': 0.000999000999000999, 'metrics_json': 'fbq269_work/eval/fbq269_static_baseline_oos_F1F2_metrics.json'}
- Total tests in BH/Holm registry: 103; BH<=0.05 date: 28; Holm<=0.05 date: 0.

## 9. Verdict
**NO EDGE** — DEPLOYABLE_FIX=False (static tier-only sensitivity=False), EDGE=False.

Limitations: F3 lacks 2026-27 lagged minutes features and uses last-known 2025-26 player features; historical ask-gap is injected from the NBA forward panel distribution rather than observed historical Kalshi combo asks; same-player bundles overlap within player-games; cluster bootstrap accounts for game/date dependence only; outcome of realized minutes shock is used only as a training label.
