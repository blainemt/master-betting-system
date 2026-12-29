# FBQ-279 — Sharp-vs-Soft Book Directional Skew & Thin-vs-Liquid Book-Count Decomposition Inside FBQ-259 VETO30

## Hypothesis
Directional sharp-vs-soft skew and book-count liquidity regimes isolate where VETO30 avoids toxic adverse selection vs where sharp-above-retail skew identifies positive-ROI bets.

## Data / Method
- Sources (read-only): `data/odds_hist.db` via `file:/workspace/master-betting/data/odds_hist.db?mode=ro` (`prop_lines`), `fs_nba_base.parquet`, `fs_parlay_scored_nhl/nfl.parquet`, `fs_nhl/nfl_contracts_features.parquet`, `fs_parlay_forward_legs.parquet` (F3), FBQ-259 JSON reference.
- Folds (fixed, zero gid overlap asserted): F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded. F3 = Dec 2026 real-ask forward legs, zero-refit (F2 train thresholds).
- VA gate (FBQ-259 reproduction): Venn-Abers IVAP width fitted on train rows only; keep `va_width <= train q80`; pools p>=0.80/0.90; finite `std_p` required.
- Cross-book features (pre-tip `snapshot_ts <= commence_time`, latest per book-line, overround -0.05..0.5, no-vig implied prob): `std_p`, `iqr_p`, `n_books`, `p_cons`, `p_sharp` (mean over sharp books), `p_retail` (mean over retail books), `skew_p = p_sharp-p_retail`, `min_book_p - p_cons`.
- Sharp books present/used: ['betonlineag']; requested missing: ['Pinnacle', 'Circa', 'Bookmaker']. Retail books used: 12 books.
- Policies: BASELINE; VETO30_STD (top 30% std_p, train quantile); VETO30_SKEW_NEG (veto sharp<retail tercile); VETO30_STD_OR_NEGSKEW; BOOST_SHARP_GT_RETAIL (1.5/1.0/0.5 by skew tercile); VETO30_STD_AND_BOOST_SKEW; VETO30_STD_LIQUID_ONLY; SKEW_POS_ONLY; STD_VETO30_OR_THIN.
- Regimes: ALL, thin<=4, mid5-7, liquid>=8, skew terciles, and 2x3 intersections.
- Stats: paired date- and gid-clustered 95% bootstrap CIs (B=1000), one-sided p for >0; BH + Holm across all policy-vs-baseline regime tests. Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`.

## Coverage / Sanity
- Panel rows: 861036 by sport {'NBA': 809991, 'NFL': 40956, 'NHL': 10089}
- Dispersion rows: 111812; has skew: 87034
- Gid overlap checks (must be 0): {'NBA|F1': 0, 'NBA|F2': 0, 'NHL|F1': 0, 'NHL|F2': 0, 'NFL|F1': 0, 'NFL|F2': 0}

| sport | rows | std_cov | skew_cov | mean_n_books |
|---|---:|---:|---:|---:|
| NBA | 809991 | 0.927 | 0.799 | 6.05 |
| NHL | 10089 | 0.952 | 0.886 | 4.77 |
| NFL | 40956 | 0.936 | 0.894 | 7.06 |

## Key Results (POOL 0.90, ALL regime)
| tag | fold | policy | regime | n | ROI% taker | ROI date CI% | Sharpe | dROI vs base date CI% | dSharpe date CI | BH(absROI date) | BH(dROI date) | BH(dSharpe date) |
|---|---|---|---|---:|---:|---|---:|---|---|---:|---:|---:|
| POOLED | F1 | BASELINE | ALL | 118962 | -1.722 | [-1.828,-1.622] | -3.241 | NA | NA | NA | NA | NA |
| POOLED | F1 | VETO30_STD | ALL | 92451 | -1.642 | [-1.768,-1.514] | -0.725 | [+0.026,+0.138] | [+0.537,+4.859] | 1.0000 | 0.0326 | 0.0420 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | ALL | 69589 | -1.622 | [-1.747,-1.499] | -0.194 | [+0.014,+0.189] | [+0.983,+5.494] | 1.0000 | 0.0969 | 0.0231 |
| POOLED | F1 | BOOST_SHARP_GT_RETAIL | ALL | 118962 | -1.685 | [-1.801,-1.572] | -3.303 | [-0.002,+0.076] | [-0.793,+0.537] | 1.0000 | 0.2770 | 1.0000 |
| POOLED | F1 | VETO30_STD_AND_BOOST_SKEW | ALL | 92451 | -1.625 | [-1.751,-1.500] | -0.570 | [+0.038,+0.156] | [+0.842,+4.988] | 1.0000 | 0.0231 | 0.0420 |
| POOLED | F1 | STD_VETO30_OR_THIN | ALL | 53217 | -1.484 | [-1.658,-1.295] | -0.246 | [+0.120,+0.366] | [+1.105,+5.175] | 1.0000 | 0.0127 | 0.0127 |
| POOLED | F2 | BASELINE | ALL | 109957 | -1.682 | [-1.798,-1.554] | -0.610 | NA | NA | NA | NA | NA |
| POOLED | F2 | VETO30_STD | ALL | 51127 | -1.528 | [-1.673,-1.381] | -0.324 | [+0.032,+0.267] | [-0.101,+0.799] | 1.0000 | 0.0901 | 0.4901 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | ALL | 37635 | -1.555 | [-1.729,-1.398] | -0.946 | [-0.011,+0.270] | [-1.730,+1.056] | 1.0000 | 0.2609 | 1.0000 |
| POOLED | F2 | BOOST_SHARP_GT_RETAIL | ALL | 109957 | -1.741 | [-1.871,-1.604] | -1.011 | [-0.095,-0.022] | [-1.086,+0.050] | 1.0000 | 1.0000 | 1.0000 |
| POOLED | F2 | VETO30_STD_AND_BOOST_SKEW | ALL | 51127 | -1.551 | [-1.709,-1.403] | -0.455 | [+0.018,+0.250] | [-0.378,+0.799] | 1.0000 | 0.1107 | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | ALL | 33032 | -1.583 | [-1.772,-1.390] | -0.789 | [-0.051,+0.262] | [-1.061,+0.621] | 1.0000 | 0.6212 | 1.0000 |
| NBA | F1 | BASELINE | ALL | 118441 | -1.722 | [-1.840,-1.604] | -20.126 | NA | NA | NA | NA | NA |
| NBA | F1 | VETO30_STD | ALL | 91735 | -1.656 | [-1.779,-1.537] | -16.660 | [+0.011,+0.125] | [+1.528,+6.207] | 1.0000 | 0.0901 | 0.0127 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | ALL | 69230 | -1.651 | [-1.784,-1.520] | -16.367 | [-0.017,+0.157] | [+0.756,+7.785] | 1.0000 | 0.3951 | 0.1045 |
| NBA | F1 | BOOST_SHARP_GT_RETAIL | ALL | 118441 | -1.687 | [-1.796,-1.568] | -17.919 | [-0.002,+0.075] | [+0.261,+3.275] | 1.0000 | 0.2125 | 0.0829 |
| NBA | F1 | VETO30_STD_AND_BOOST_SKEW | ALL | 91735 | -1.643 | [-1.770,-1.516] | -16.106 | [+0.018,+0.140] | [+2.419,+6.618] | 1.0000 | 0.0596 | 0.0127 |
| NBA | F1 | STD_VETO30_OR_THIN | ALL | 52638 | -1.511 | [-1.687,-1.339] | -9.256 | [+0.093,+0.341] | [+7.952,+15.139] | 1.0000 | 0.0231 | 0.0127 |
| NBA | F2 | BASELINE | ALL | 109528 | -1.670 | [-1.785,-1.545] | -18.221 | NA | NA | NA | NA | NA |
| NBA | F2 | VETO30_STD | ALL | 50590 | -1.518 | [-1.654,-1.366] | -13.080 | [+0.038,+0.271] | [+2.806,+7.911] | 1.0000 | 0.0754 | 0.0127 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | ALL | 37266 | -1.562 | [-1.722,-1.396] | -11.042 | [-0.024,+0.241] | [+4.649,+9.779] | 1.0000 | 0.3610 | 0.0127 |
| NBA | F2 | BOOST_SHARP_GT_RETAIL | ALL | 109528 | -1.732 | [-1.866,-1.593] | -16.891 | [-0.099,-0.025] | [+0.285,+2.267] | 1.0000 | 1.0000 | 0.0676 |
| NBA | F2 | VETO30_STD_AND_BOOST_SKEW | ALL | 50590 | -1.542 | [-1.684,-1.396] | -12.683 | [+0.011,+0.247] | [+3.229,+8.106] | 1.0000 | 0.1493 | 0.0127 |
| NBA | F2 | STD_VETO30_OR_THIN | ALL | 32621 | -1.557 | [-1.735,-1.377] | -10.712 | [-0.034,+0.266] | [+4.890,+10.537] | 1.0000 | 0.3951 | 0.0127 |
| NFL | F1 | BASELINE | ALL | 519 | -1.154 | [-7.180,+4.838] | +0.343 | NA | NA | NA | NA | NA |
| NFL | F1 | VETO30_STD | ALL | 511 | -0.541 | [-6.734,+5.801] | +0.624 | [-0.014,+1.265] | [-0.063,+0.727] | 1.0000 | 0.2181 | 0.4543 |
| NFL | F1 | VETO30_STD_OR_NEGSKEW | ALL | 236 | -7.018 | [-14.473,-0.197] | -0.966 | [-12.629,+0.524] | [-5.916,+3.458] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F1 | BOOST_SHARP_GT_RETAIL | ALL | 519 | -3.323 | [-9.365,+2.612] | -0.566 | [-4.655,+0.159] | [-2.214,+0.199] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F1 | VETO30_STD_AND_BOOST_SKEW | ALL | 511 | -1.483 | [-7.208,+4.604] | +0.253 | [-1.445,+0.728] | [-0.701,+0.470] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F1 | STD_VETO30_OR_THIN | ALL | 479 | -1.474 | [-8.913,+5.407] | -1.334 | [-1.996,+1.176] | [-4.038,+0.366] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F2 | BASELINE | ALL | 426 | -6.822 | [-17.019,+2.036] | +1.017 | NA | NA | NA | NA | NA |
| NFL | F2 | VETO30_STD | ALL | 406 | -8.089 | [-18.873,+1.179] | +0.556 | [-2.050,-0.452] | [-1.571,+0.263] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F2 | VETO30_STD_OR_NEGSKEW | ALL | 171 | -14.748 | [-29.420,-1.766] | -3.981 | [-18.218,+2.611] | [-10.057,-0.835] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F2 | BOOST_SHARP_GT_RETAIL | ALL | 426 | -7.709 | [-17.875,+2.131] | +0.136 | [-3.797,+1.973] | [-1.956,-0.140] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F2 | VETO30_STD_AND_BOOST_SKEW | ALL | 406 | -9.052 | [-18.798,-0.482] | +0.156 | [-3.690,-0.960] | [-2.129,+0.056] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F2 | STD_VETO30_OR_THIN | ALL | 361 | -8.974 | [-20.353,+1.722] | +0.876 | [-4.473,+0.050] | [-2.434,+2.166] | 1.0000 | 1.0000 | 1.0000 |

## Key Results (POOL 0.90, Regime slices)
| tag | fold | policy | regime | n | ROI% taker | ROI date CI% | Sharpe | dROI vs base date CI% | dSharpe date CI | BH(absROI date) |
|---|---|---|---|---:|---:|---|---:|---|---|---:|
| POOLED | F1 | BASELINE | THIN<=4 | 42738 | -1.852 | [-2.004,-1.695] | -1.617 | NA | NA | NA |
| POOLED | F1 | BASELINE | LIQUID>=8 | 1237 | -5.457 | [-7.931,-3.200] | -4.622 | NA | NA | NA |
| POOLED | F1 | BASELINE | SKEW_NEG_sharp<retail | 35315 | -1.796 | [-1.989,-1.596] | -2.083 | NA | NA | NA |
| POOLED | F1 | BASELINE | SKEW_POS_sharp>retail | 35557 | -1.550 | [-1.744,-1.355] | -2.304 | NA | NA | NA |
| POOLED | F1 | BASELINE | LIQUID+SKEW_NEG | 530 | -8.667 | [-12.994,-4.745] | -4.471 | NA | NA | NA |
| POOLED | F1 | BASELINE | LIQUID+SKEW_POS | 485 | -5.137 | [-8.574,-1.513] | -3.484 | NA | NA | NA |
| POOLED | F1 | BASELINE | THIN+SKEW_NEG | 8338 | -1.908 | [-2.298,-1.520] | -3.658 | NA | NA | NA |
| POOLED | F1 | BASELINE | THIN+SKEW_POS | 7856 | -1.939 | [-2.340,-1.513] | -2.711 | NA | NA | NA |
| POOLED | F1 | VETO30_STD | THIN<=4 | 39234 | -1.854 | [-2.010,-1.688] | -1.599 | [-0.043,+0.039] | [-0.072,+0.151] | 1.0000 |
| POOLED | F1 | VETO30_STD | LIQUID>=8 | 1222 | -5.459 | [-7.696,-3.037] | -4.548 | [-0.201,+0.188] | [-0.030,+0.281] | 1.0000 |
| POOLED | F1 | VETO30_STD | SKEW_NEG_sharp<retail | 22862 | -1.707 | [-1.984,-1.462] | -0.958 | [-0.068,+0.243] | [+0.091,+2.109] | 1.0000 |
| POOLED | F1 | VETO30_STD | SKEW_POS_sharp>retail | 23667 | -1.436 | [-1.663,-1.210] | +0.798 | [-0.003,+0.228] | [+1.145,+4.872] | 1.0000 |
| POOLED | F1 | VETO30_STD | LIQUID+SKEW_NEG | 524 | -8.445 | [-13.004,-4.160] | -4.308 | [-0.166,+0.620] | [+0.000,+0.505] | 1.0000 |
| POOLED | F1 | VETO30_STD | LIQUID+SKEW_POS | 476 | -5.424 | [-8.971,-1.909] | -3.540 | [-0.482,-0.112] | [-0.211,+0.017] | 1.0000 |
| POOLED | F1 | VETO30_STD | THIN+SKEW_NEG | 7028 | -2.123 | [-2.589,-1.641] | -3.597 | [-0.367,-0.074] | [-0.402,+1.462] | 1.0000 |
| POOLED | F1 | VETO30_STD | THIN+SKEW_POS | 6773 | -1.833 | [-2.205,-1.426] | -2.764 | [-0.040,+0.250] | [-0.427,+0.558] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | THIN<=4 | 32206 | -1.796 | [-1.946,-1.637] | -1.059 | [-0.044,+0.170] | [-0.095,+1.486] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | LIQUID>=8 | 698 | -3.211 | [-5.714,-1.027] | -2.340 | [+0.274,+4.150] | [-0.716,+6.271] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.608,+1.991] | [-0.073,+4.157] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | SKEW_POS_sharp>retail | 23667 | -1.436 | [-1.671,-1.207] | +0.798 | [-0.000,+0.233] | [+1.192,+5.022] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+4.414,+12.801] | [+0.563,+8.035] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_POS | 476 | -5.424 | [-8.963,-1.956] | -3.540 | [-0.477,-0.112] | [-0.191,+0.019] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.514,+2.294] | [+2.886,+6.876] | 1.0000 |
| POOLED | F1 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_POS | 6773 | -1.833 | [-2.194,-1.443] | -2.764 | [-0.036,+0.243] | [-0.427,+0.510] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | THIN<=4 | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.696,+2.009] | [-0.786,+4.047] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | LIQUID>=8 | 1222 | -5.459 | [-8.013,-3.174] | -4.548 | [-0.208,+0.206] | [-0.031,+0.266] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | SKEW_NEG_sharp<retail | 15834 | -1.518 | [-1.785,-1.266] | -0.622 | [+0.078,+0.480] | [+0.444,+2.585] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | SKEW_POS_sharp>retail | 16894 | -1.274 | [-1.573,-0.958] | +0.501 | [+0.052,+0.478] | [+0.405,+4.913] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | LIQUID+SKEW_NEG | 524 | -8.445 | [-12.654,-4.302] | -4.308 | [-0.143,+0.615] | [+0.000,+0.500] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | LIQUID+SKEW_POS | 476 | -5.424 | [-8.952,-1.986] | -3.540 | [-0.481,-0.111] | [-0.209,+0.018] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.525,+2.322] | [+2.791,+6.802] | 1.0000 |
| POOLED | F1 | STD_VETO30_OR_THIN | THIN+SKEW_POS | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.514,+2.309] | [+0.224,+7.236] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | THIN<=4 | 7856 | -1.939 | [-2.325,-1.515] | -2.586 | [-0.431,+0.307] | [-5.061,+1.499] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | LIQUID>=8 | 485 | -5.137 | [-8.659,-1.742] | -3.344 | [-2.388,+2.920] | [-1.427,+4.694] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.589,+1.991] | [-0.273,+4.099] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | SKEW_POS_sharp>retail | 35557 | -1.550 | [-1.743,-1.357] | -2.304 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+4.446,+12.692] | [+0.498,+8.209] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | LIQUID+SKEW_POS | 485 | -5.137 | [-8.664,-1.740] | -3.484 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.488,+2.300] | [+2.876,+6.604] | 1.0000 |
| POOLED | F1 | SKEW_POS_ONLY | THIN+SKEW_POS | 7856 | -1.939 | [-2.356,-1.543] | -2.711 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| POOLED | F2 | BASELINE | THIN<=4 | 23515 | -1.598 | [-1.792,-1.409] | +0.380 | NA | NA | NA |
| POOLED | F2 | BASELINE | LIQUID>=8 | 18591 | -1.516 | [-1.770,-1.239] | -1.251 | NA | NA | NA |
| POOLED | F2 | BASELINE | SKEW_NEG_sharp<retail | 26078 | -1.412 | [-1.589,-1.235] | -1.236 | NA | NA | NA |
| POOLED | F2 | BASELINE | SKEW_POS_sharp>retail | 51170 | -1.830 | [-2.024,-1.639] | -2.490 | NA | NA | NA |
| POOLED | F2 | BASELINE | LIQUID+SKEW_NEG | 3795 | -1.264 | [-1.766,-0.816] | -1.373 | NA | NA | NA |
| POOLED | F2 | BASELINE | LIQUID+SKEW_POS | 11671 | -1.595 | [-1.938,-1.232] | -1.710 | NA | NA | NA |
| POOLED | F2 | BASELINE | THIN+SKEW_NEG | 5258 | -0.774 | [-1.108,-0.478] | +0.230 | NA | NA | NA |
| POOLED | F2 | BASELINE | THIN+SKEW_POS | 4668 | -1.724 | [-2.116,-1.296] | -0.889 | NA | NA | NA |
| POOLED | F2 | VETO30_STD | THIN<=4 | 18095 | -1.428 | [-1.622,-1.226] | +0.864 | [+0.048,+0.278] | [-0.109,+1.661] | 1.0000 |
| POOLED | F2 | VETO30_STD | LIQUID>=8 | 4916 | -1.677 | [-2.166,-1.198] | +0.215 | [-0.543,+0.222] | [+0.196,+3.372] | 1.0000 |
| POOLED | F2 | VETO30_STD | SKEW_NEG_sharp<retail | 13492 | -1.452 | [-1.705,-1.175] | -1.214 | [-0.234,+0.157] | [-0.812,+0.774] | 1.0000 |
| POOLED | F2 | VETO30_STD | SKEW_POS_sharp>retail | 10135 | -1.890 | [-2.224,-1.585] | -2.929 | [-0.349,+0.220] | [-1.663,+0.475] | 1.0000 |
| POOLED | F2 | VETO30_STD | LIQUID+SKEW_NEG | 1540 | -1.871 | [-2.738,-1.029] | -1.970 | [-1.217,-0.053] | [-2.000,+0.835] | 1.0000 |
| POOLED | F2 | VETO30_STD | LIQUID+SKEW_POS | 901 | -3.177 | [-4.281,-1.804] | -2.081 | [-2.704,-0.394] | [-2.054,+1.324] | 1.0000 |
| POOLED | F2 | VETO30_STD | THIN+SKEW_NEG | 3368 | -0.712 | [-1.094,-0.325] | -0.514 | [-0.126,+0.257] | [-2.905,+0.952] | 1.0000 |
| POOLED | F2 | VETO30_STD | THIN+SKEW_POS | 2845 | -1.607 | [-2.043,-1.091] | -0.462 | [-0.213,+0.412] | [-0.215,+1.552] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | THIN<=4 | 14727 | -1.592 | [-1.818,-1.369] | -0.054 | [-0.140,+0.144] | [-2.818,+1.119] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | LIQUID>=8 | 3376 | -1.588 | [-2.265,-0.861] | -0.074 | [-0.640,+0.513] | [-0.765,+3.790] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.236,+1.587] | [-1.259,+3.412] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | SKEW_POS_sharp>retail | 10135 | -1.890 | [-2.209,-1.544] | -2.929 | [-0.352,+0.251] | [-1.817,+0.480] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.781,+1.747] | [-1.720,+3.828] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_POS | 901 | -3.177 | [-4.420,-1.922] | -2.081 | [-2.736,-0.476] | [-1.996,+1.389] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.455,+1.081] | [-2.155,+3.702] | 1.0000 |
| POOLED | F2 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_POS | 2845 | -1.607 | [-2.069,-1.114] | -0.462 | [-0.208,+0.414] | [-0.234,+1.547] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | THIN<=4 | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.420,+1.783] | [-2.262,+3.522] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | LIQUID>=8 | 4916 | -1.677 | [-2.173,-1.175] | +0.215 | [-0.530,+0.221] | [+0.280,+3.286] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | SKEW_NEG_sharp<retail | 10124 | -1.701 | [-2.023,-1.384] | -1.385 | [-0.535,-0.048] | [-1.031,+0.687] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | SKEW_POS_sharp>retail | 7290 | -2.002 | [-2.437,-1.573] | -3.265 | [-0.547,+0.191] | [-2.291,+0.389] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | LIQUID+SKEW_NEG | 1540 | -1.871 | [-2.738,-1.045] | -1.970 | [-1.210,-0.008] | [-2.091,+0.994] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | LIQUID+SKEW_POS | 901 | -3.177 | [-4.399,-1.921] | -2.081 | [-2.642,-0.414] | [-1.950,+1.198] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.460,+1.098] | [-2.096,+3.787] | 1.0000 |
| POOLED | F2 | STD_VETO30_OR_THIN | THIN+SKEW_POS | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.325,+2.126] | [-1.262,+5.245] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | THIN<=4 | 4668 | -1.724 | [-2.140,-1.336] | -0.837 | [-0.464,+0.220] | [-5.462,+2.385] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | LIQUID>=8 | 11671 | -1.595 | [-1.955,-1.215] | -1.683 | [-0.284,+0.119] | [-3.476,+2.679] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.232,+1.580] | [-1.074,+3.505] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | SKEW_POS_sharp>retail | 51170 | -1.830 | [-2.045,-1.644] | -2.490 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.787,+1.742] | [-1.275,+3.712] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | LIQUID+SKEW_POS | 11671 | -1.595 | [-1.966,-1.247] | -1.710 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.490,+1.087] | [-2.029,+3.682] | 1.0000 |
| POOLED | F2 | SKEW_POS_ONLY | THIN+SKEW_POS | 4668 | -1.724 | [-2.140,-1.305] | -0.889 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| NBA | F1 | BASELINE | THIN<=4 | 42703 | -1.856 | [-2.022,-1.690] | -14.177 | NA | NA | NA |
| NBA | F1 | BASELINE | LIQUID>=8 | 1237 | -5.457 | [-7.738,-3.187] | -4.622 | NA | NA | NA |
| NBA | F1 | BASELINE | SKEW_NEG_sharp<retail | 35094 | -1.785 | [-1.974,-1.590] | -10.493 | NA | NA | NA |
| NBA | F1 | BASELINE | SKEW_POS_sharp>retail | 35618 | -1.544 | [-1.752,-1.346] | -6.426 | NA | NA | NA |
| NBA | F1 | BASELINE | LIQUID+SKEW_NEG | 522 | -9.027 | [-13.245,-4.302] | -4.592 | NA | NA | NA |
| NBA | F1 | BASELINE | LIQUID+SKEW_POS | 488 | -4.965 | [-8.489,-1.539] | -3.389 | NA | NA | NA |
| NBA | F1 | BASELINE | THIN+SKEW_NEG | 8320 | -1.876 | [-2.290,-1.476] | -5.681 | NA | NA | NA |
| NBA | F1 | BASELINE | THIN+SKEW_POS | 8001 | -1.974 | [-2.385,-1.575] | -4.217 | NA | NA | NA |
| NBA | F1 | VETO30_STD | THIN<=4 | 39097 | -1.848 | [-2.004,-1.689] | -13.239 | [-0.039,+0.053] | [-0.005,+2.056] | 1.0000 |
| NBA | F1 | VETO30_STD | LIQUID>=8 | 1220 | -5.477 | [-7.903,-3.322] | -4.562 | [-0.225,+0.179] | [-0.055,+0.254] | 1.0000 |
| NBA | F1 | VETO30_STD | SKEW_NEG_sharp<retail | 22505 | -1.671 | [-1.924,-1.408] | -7.833 | [-0.050,+0.260] | [+1.307,+4.613] | 1.0000 |
| NBA | F1 | VETO30_STD | SKEW_POS_sharp>retail | 23733 | -1.472 | [-1.696,-1.240] | -5.793 | [-0.043,+0.190] | [-0.100,+3.663] | 1.0000 |
| NBA | F1 | VETO30_STD | LIQUID+SKEW_NEG | 516 | -8.805 | [-13.086,-4.832] | -4.432 | [-0.139,+0.635] | [+0.000,+0.516] | 1.0000 |
| NBA | F1 | VETO30_STD | LIQUID+SKEW_POS | 477 | -5.292 | [-8.497,-1.744] | -3.350 | [-0.538,-0.144] | [-0.152,+0.277] | 1.0000 |
| NBA | F1 | VETO30_STD | THIN+SKEW_NEG | 6973 | -2.010 | [-2.489,-1.586] | -4.689 | [-0.246,-0.019] | [-0.254,+2.752] | 1.0000 |
| NBA | F1 | VETO30_STD | THIN+SKEW_POS | 6911 | -1.878 | [-2.280,-1.488] | -4.237 | [-0.048,+0.235] | [-0.388,+0.788] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | THIN<=4 | 32124 | -1.813 | [-1.975,-1.627] | -11.697 | [-0.060,+0.142] | [+0.116,+4.221] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | LIQUID>=8 | 704 | -3.028 | [-5.489,-0.507] | -2.123 | [+0.240,+4.556] | [-0.674,+6.172] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.592,+1.990] | [+8.548,+13.318] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | SKEW_POS_sharp>retail | 23733 | -1.472 | [-1.713,-1.241] | -5.793 | [-0.058,+0.184] | [-0.171,+3.703] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+4.658,+13.074] | [+0.602,+7.918] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_POS | 477 | -5.292 | [-8.698,-1.679] | -3.350 | [-0.534,-0.140] | [-0.154,+0.288] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.443,+2.285] | [+3.689,+7.715] | 1.0000 |
| NBA | F1 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_POS | 6911 | -1.878 | [-2.263,-1.480] | -4.237 | [-0.042,+0.243] | [-0.399,+0.817] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | THIN<=4 | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.695,+2.006] | [+11.738,+17.196] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | LIQUID>=8 | 1220 | -5.477 | [-7.735,-3.089] | -4.562 | [-0.219,+0.180] | [-0.051,+0.240] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | SKEW_NEG_sharp<retail | 15532 | -1.516 | [-1.782,-1.248] | -5.010 | [+0.058,+0.465] | [+2.882,+8.605] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | SKEW_POS_sharp>retail | 16822 | -1.302 | [-1.597,-1.007] | -4.506 | [+0.028,+0.449] | [+0.224,+7.894] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | LIQUID+SKEW_NEG | 516 | -8.805 | [-12.672,-4.357] | -4.432 | [-0.162,+0.623] | [+0.000,+0.521] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | LIQUID+SKEW_POS | 477 | -5.292 | [-8.735,-2.102] | -3.350 | [-0.516,-0.150] | [-0.160,+0.279] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.457,+2.316] | [+3.635,+7.625] | 1.0000 |
| NBA | F1 | STD_VETO30_OR_THIN | THIN+SKEW_POS | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.559,+2.388] | [+3.354,+7.816] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | THIN<=4 | 8001 | -1.974 | [-2.378,-1.531] | -4.119 | [-0.482,+0.259] | [+6.003,+12.727] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | LIQUID>=8 | 488 | -4.965 | [-8.191,-1.391] | -3.253 | [-2.116,+3.256] | [-1.629,+4.609] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.586,+1.985] | [+8.632,+13.287] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | SKEW_POS_sharp>retail | 35618 | -1.544 | [-1.722,-1.332] | -6.426 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+4.705,+13.383] | [+0.355,+8.475] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | LIQUID+SKEW_POS | 488 | -4.965 | [-8.409,-1.726] | -3.389 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.485,+2.274] | [+3.660,+7.614] | 1.0000 |
| NBA | F1 | SKEW_POS_ONLY | THIN+SKEW_POS | 8001 | -1.974 | [-2.400,-1.569] | -4.217 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| NBA | F2 | BASELINE | THIN<=4 | 23462 | -1.595 | [-1.771,-1.416] | -10.366 | NA | NA | NA |
| NBA | F2 | BASELINE | LIQUID>=8 | 18415 | -1.426 | [-1.685,-1.160] | -4.164 | NA | NA | NA |
| NBA | F2 | BASELINE | SKEW_NEG_sharp<retail | 25929 | -1.369 | [-1.545,-1.186] | -8.870 | NA | NA | NA |
| NBA | F2 | BASELINE | SKEW_POS_sharp>retail | 51182 | -1.811 | [-2.013,-1.621] | -12.773 | NA | NA | NA |
| NBA | F2 | BASELINE | LIQUID+SKEW_NEG | 3735 | -0.850 | [-1.274,-0.429] | -0.042 | NA | NA | NA |
| NBA | F2 | BASELINE | LIQUID+SKEW_POS | 11637 | -1.524 | [-1.907,-1.135] | -3.837 | NA | NA | NA |
| NBA | F2 | BASELINE | THIN+SKEW_NEG | 5246 | -0.776 | [-1.097,-0.465] | -2.639 | NA | NA | NA |
| NBA | F2 | BASELINE | THIN+SKEW_POS | 4669 | -1.765 | [-2.138,-1.377] | -4.925 | NA | NA | NA |
| NBA | F2 | VETO30_STD | THIN<=4 | 17969 | -1.448 | [-1.648,-1.244] | -8.780 | [+0.033,+0.259] | [+0.379,+3.060] | 1.0000 |
| NBA | F2 | VETO30_STD | LIQUID>=8 | 4756 | -1.297 | [-1.630,-0.950] | -2.594 | [-0.193,+0.452] | [-1.063,+4.244] | 1.0000 |
| NBA | F2 | VETO30_STD | SKEW_NEG_sharp<retail | 13324 | -1.392 | [-1.627,-1.167] | -6.634 | [-0.206,+0.149] | [+0.170,+4.514] | 1.0000 |
| NBA | F2 | VETO30_STD | SKEW_POS_sharp>retail | 10065 | -1.823 | [-2.113,-1.518] | -7.097 | [-0.301,+0.244] | [+3.456,+8.364] | 1.0000 |
| NBA | F2 | VETO30_STD | LIQUID+SKEW_NEG | 1486 | -0.903 | [-1.446,-0.385] | -2.412 | [-0.537,+0.452] | [-5.907,+0.593] | 1.0000 |
| NBA | F2 | VETO30_STD | LIQUID+SKEW_POS | 875 | -2.077 | [-2.958,-1.203] | -3.025 | [-1.423,+0.355] | [-2.036,+3.637] | 1.0000 |
| NBA | F2 | VETO30_STD | THIN+SKEW_NEG | 3330 | -0.713 | [-1.099,-0.314] | -2.262 | [-0.130,+0.280] | [-0.982,+1.931] | 1.0000 |
| NBA | F2 | VETO30_STD | THIN+SKEW_POS | 2813 | -1.707 | [-2.195,-1.219] | -3.944 | [-0.269,+0.350] | [-0.240,+2.872] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | THIN<=4 | 14639 | -1.614 | [-1.831,-1.400] | -8.064 | [-0.162,+0.115] | [+0.482,+3.671] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | LIQUID>=8 | 3270 | -1.476 | [-1.922,-1.018] | -2.939 | [-0.472,+0.405] | [-1.228,+3.901] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.200,+1.535] | [+7.035,+11.060] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | SKEW_POS_sharp>retail | 10065 | -1.823 | [-2.148,-1.500] | -7.097 | [-0.296,+0.260] | [+3.340,+8.242] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.443,+1.271] | [-3.425,+2.405] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | LIQUID+SKEW_POS | 875 | -2.077 | [-2.966,-1.210] | -3.025 | [-1.350,+0.298] | [-1.801,+3.871] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.470,+1.106] | [+0.276,+4.683] | 1.0000 |
| NBA | F2 | VETO30_STD_OR_NEGSKEW | THIN+SKEW_POS | 2813 | -1.707 | [-2.225,-1.242] | -3.944 | [-0.284,+0.369] | [-0.327,+2.785] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | THIN<=4 | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.419,+1.784] | [+8.664,+12.759] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | LIQUID>=8 | 4756 | -1.297 | [-1.604,-0.985] | -2.594 | [-0.201,+0.451] | [-1.139,+4.308] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | SKEW_NEG_sharp<retail | 9994 | -1.620 | [-1.923,-1.321] | -6.348 | [-0.483,-0.014] | [+0.446,+4.709] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | SKEW_POS_sharp>retail | 7252 | -1.869 | [-2.295,-1.470] | -5.639 | [-0.431,+0.297] | [+4.632,+9.821] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | LIQUID+SKEW_NEG | 1486 | -0.903 | [-1.459,-0.354] | -2.412 | [-0.537,+0.422] | [-5.918,+0.520] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | LIQUID+SKEW_POS | 875 | -2.077 | [-2.894,-1.178] | -3.025 | [-1.447,+0.312] | [-1.875,+3.616] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.465,+1.073] | [+0.374,+4.758] | 1.0000 |
| NBA | F2 | STD_VETO30_OR_THIN | THIN+SKEW_POS | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.385,+2.145] | [+3.737,+6.857] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | THIN<=4 | 4669 | -1.765 | [-2.155,-1.367] | -4.720 | [-0.521,+0.196] | [+3.536,+7.896] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | LIQUID>=8 | 11637 | -1.524 | [-1.890,-1.182] | -3.810 | [-0.304,+0.115] | [-0.704,+1.444] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | SKEW_NEG_sharp<retail | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+1.202,+1.553] | [+7.077,+11.116] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | SKEW_POS_sharp>retail | 51182 | -1.811 | [-1.997,-1.617] | -12.773 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | LIQUID+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.431,+1.251] | [-3.402,+2.300] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | LIQUID+SKEW_POS | 11637 | -1.524 | [-1.887,-1.161] | -3.837 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | THIN+SKEW_NEG | 0 | +0.000 | [+0.000,+0.000] | +0.000 | [+0.467,+1.065] | [+0.423,+4.789] | 1.0000 |
| NBA | F2 | SKEW_POS_ONLY | THIN+SKEW_POS | 4669 | -1.765 | [-2.149,-1.366] | -4.925 | [+0.000,+0.000] | [+0.000,+0.000] | 1.0000 |

## F3 Zero-Refit Real-Ask (Dec 2026) — secondary
- note: Zero-refit secondary: F2 train thresholds/VA applied to Dec 2026 real-ask forward legs. No NFL forward rows. Uses f_p_model as p for VA gate/pool; ask is real Kalshi ask.
- rows after join/gate inputs: 0 by sport {}

| tag | pool | policy | regime | n | n_active | ROI% taker | base ROI% | Sharpe |
|---|---:|---|---|---:|---:|---:|---:|---:|

## Verdict
- **DEPLOYABLE FIX**
- EDGE cells (abs ROI CI>0 both folds, BH q<=0.05, F3 non-negative): []
- DEPLOYABLE FIX cells (beats VETO30_STD on dROI+dSharpe both folds, BH q<=0.05): [{'tag': 'NBA', 'pool': 0.8, 'policy': 'STD_VETO30_OR_THIN', 'regime': 'THIN<=4', 'vs': 'VETO30_STD', 'details': [{'fold': 'F1', 'n': 49216, 'd_roi_mean': 0.014836560643526599, 'd_roi_ci95': [0.012965097430880061, 0.016864771840318808], 'd_roi_p': 0.000999000999000999, 'd_sh_mean': 8.568711622073392, 'd_sh_ci95': [4.964797316764788, 12.165459188400217], 'd_sh_p': 0.000999000999000999, 'd_roi_bh': 0.000999000999000999, 'd_sh_bh': 0.000999000999000999}, {'fold': 'F2', 'n': 26796, 'd_roi_mean': 0.012681685097869195, 'd_roi_ci95': [0.009904062446429442, 0.01538910207688753], 'd_roi_p': 0.000999000999000999, 'd_sh_mean': 5.581906193459038, 'd_sh_ci95': [3.2931303161011467, 7.78163034802698], 'd_sh_p': 0.000999000999000999, 'd_roi_bh': 0.000999000999000999, 'd_sh_bh': 0.000999000999000999}]}, {'tag': 'NBA', 'pool': 0.9, 'policy': 'STD_VETO30_OR_THIN', 'regime': 'THIN<=4', 'vs': 'VETO30_STD', 'details': [{'fold': 'F1', 'n': 42703, 'd_roi_mean': 0.018457886909703545, 'd_roi_ci95': [0.016863158336644923, 0.019996071393936877], 'd_roi_p': 0.000999000999000999, 'd_sh_mean': 13.403144247179814, 'd_sh_ci95': [10.911928190512436, 16.041679507882037], 'd_sh_p': 0.000999000999000999, 'd_roi_bh': 0.000999000999000999, 'd_sh_bh': 0.000999000999000999}, {'fold': 'F2', 'n': 23462, 'd_roi_mean': 0.0144810211478164, 'd_roi_ci95': [0.012389425439179466, 0.01648699310506404], 'd_roi_p': 0.000999000999000999, 'd_sh_mean': 8.980222479432115, 'd_sh_ci95': [7.143606918896187, 10.84259496592818], 'd_sh_p': 0.000999000999000999, 'd_roi_bh': 0.000999000999000999, 'd_sh_bh': 0.000999000999000999}]}]
- tests: 4672, BH<=0.05: 445, Holm<=0.05: 0, min BH q: 0.012682969204708336

## Limitations
- Only betonlineag matched requested sharp books; Pinnacle/Circa/Bookmaker absent in odds_hist. Sharp-vs-soft is betonlineag vs remaining retail books.
- Dispersion/skew computed at (event,market,player) across books using latest pre-tip snapshot per book-line (FBQ-259-compatible grouping); not re-quoted per alt line.
- Historical asks are market-implied proxies, not executable Kalshi asks (except F3 real-ask rows).
- NHL/NFL sample sizes small in gated folds; CIs wide.
- F3 forward legs lack NFL and have limited NHL; F3 is zero-refit secondary sanity check only.
- No raw prediction dumps retained.
