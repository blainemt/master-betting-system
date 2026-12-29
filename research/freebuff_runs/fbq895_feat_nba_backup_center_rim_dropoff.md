# FBQ-895: Opponent Backup-Center Rim-Protection Drop-Off Minutes -> Guard/Wing PTS and FTA

- Study: `FBQ-895` (t2735u-b, child of FBQ-AC1228-2R) | generated: 2026-12-28T23:18:38Z | seed: 8952026 | B=2000 game+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 774 | BH q<=0.05: 0 (beneficial 0) | Holm<=0.05: 0 (beneficial 0) | full-Dec coverage gate=True
- F3 test window 2026-12-11..2026-12-26: max ET dates=11 (>=15 required: False); B1 close matched test rows=852

## Bottom Line (strongest counterargument first)
- **Counterargument:** PBP on/off rim defense is noisy and only weakly persistent; closing consensus and Kalshi mids already price opponent defensive quality, pace, and expected center/backup minutes. The raw box coupling is null or slightly negative, so any pregame tilt is likely absorbed by the market and eaten by exact taker fees.
- PBP on/off rim drop-off empirical guard/wing box coupling (high vs low tercile): 2023-24 pts -0.227, FTA -0.023; 2024-25 pts -0.097; 2025-26 pts -0.133; 2026-27 pts -0.001. No consistent positive PTS or FTA effect.
- **Verdict:** **NO EDGE**; confidence: moderate-high for NO EDGE on the pregame PBP rim drop-off ROI hypothesis; low beyond Dec-2026 and for live-only use.

## Data & Fixed Split
- Historical F1/F2 real-vig consensus_main PTS guard/wing rows=16,138 (seasons {'2024-25': 5449, '2023-24': 5430, '2025-26': 5259}, games=1284, dates=472, fair==ask=0.000000, po+pu vig mean=0.0677, banned translated_main_fair used=0, date range=['2023-10-24', '2026-04-12']); pre-registered primary threshold (2023-24 p67)=0.06829; rim feature coverage=0.962.
- PBP team-date lookup rows=8,318 (with_primary=7,920, onoff_available=7,889, backup_rim_available=5,629); source: local PBP on-court caches 2023-24..2026-27 (valid reconstructed lineups, non-garbage), box from hist_players + players 2026-27. 2025-26 `summary_slim` PBP omits ~13% of rim attempts (all misses; season rim FG% 0.72 vs 0.62 in full-PBP seasons), so 2025-26 on/off gaps are attenuated toward zero (conservative for F2).
- F3 Dec-2026 real Kalshi KXNBAPTS: quote files=587, quote rows(all sports)=3,356,640; full-Dec settled all-sport sides=1,440,048 over 22 ET dates; settled NBA prop tickers=16,566 over 19 ET dates (33,132 ticker-sides); T-60 sides=8,614; main-line pre-box rows=1,544 (1,544 tickers, 18 ET dates); box-matched guard/wing rows=1,317, unmatched=0, DNP excluded=0, settlement-vs-box mismatches=0, ET quote-vs-box mismatches=0; B1 close matched rows=228; rim feature coverage=0.938; featured dates=18, games=117, range=['2026-12-03', '2026-12-26'].
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2026-12-03..2026-12-10 then expanding by ET date for test 2026-12-11..2026-12-26 (box coverage; Dec 27 settled results have no batch19 box and are excluded, and Dec 15/19 have no KXNBAPTS quotes); zero game overlap; Nov 28-29 excluded; ET slate dates converted from UTC via America/New_York.
- Guardrails: no translated_main_fair / synthetic-ask rows; real-vig consensus_main historical + real Kalshi asks F3; exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim; no naive independent SGP baseline; read-only derived inputs (no SQLite opened).

## PBP On/Off Rim FG% & Backup-C Minutes Persistence (team-season)
| metric | corr 23-24->24-25 | corr 24-25->25-26 | corr 25-26->26-27 | sd 2025-26 |
|---|---|---|---|---|
| onoff_gap | 0.487 | 0.457 | 0.282 | 0.029 |
| bk_min | 0.870 | 0.632 | 0.661 | 7.156 |
| rest_min | 0.887 | 0.795 | 0.726 | 3.347 |
| backup_rim_gap | 0.570 | 0.393 | 0.078 | 0.033 |
| team_rim_rate | 0.500 | 0.559 | 0.670 | 0.018 |

Season means: {"2023-24": {"onoff_gap": -0.002916758707579326, "bk_min": 10.166653392795078, "rest_min": 19.383279997390066, "backup_rim_gap": -0.014588733210251014, "team_rim_rate": 0.6109406590633214}, "2024-25": {"onoff_gap": 0.01143034102562524, "bk_min": 11.809972481730723, "rest_min": 19.269247926676496, "backup_rim_gap": 0.0037059931970596835, "team_rim_rate": 0.6167181287585337}, "2025-26": {"onoff_gap": 0.0011638608688740737, "bk_min": 14.752895210747123, "rest_min": 19.498893785447894, "backup_rim_gap": -0.006923251186712966, "team_rim_rate": 0.6461724816238127}, "2026-27": {"onoff_gap": 0.00915723500004589, "bk_min": 15.003039806790344, "rest_min": 20.36352734397098, "backup_rim_gap": 0.00013610893247381249, "team_rim_rate": 0.6857415871095016}}

## Empirical Box Coupling (guard/wing PTS and FTA, high vs low prior drop-off tercile)
| era|flag|stat | n | n_hi | n_lo | mean_hi | mean_lo | delta | CI_gid | CI_date | p_cons |
|---|---|---|---|---|---|---|---|---|---|
| 2023-24|high_drop|pts | 22675 | 5768 | 16907 | 10.600 | 10.827 | -0.227 | [-0.440, -0.020] | [-0.464, +0.005] | 0.9830 |
| 2023-24|high_drop|fta | 22675 | 5768 | 16907 | 1.975 | 1.998 | -0.023 | [-0.092, +0.046] | [-0.098, +0.048] | 0.7571 |
| 2023-24|high_onoff_gap|pts | 22675 | 6627 | 16048 | 10.839 | 10.741 | 0.099 | [-0.099, +0.303] | [-0.133, +0.332] | 0.2124 |
| 2023-24|high_onoff_gap|fta | 22675 | 6627 | 16048 | 2.002 | 1.988 | 0.015 | [-0.055, +0.087] | [-0.062, +0.098] | 0.3458 |
| 2023-24|high_backup_rim_gap|pts | 22675 | 3810 | 18865 | 10.399 | 10.844 | -0.445 | [-0.692, -0.212] | [-0.696, -0.189] | 1.0000 |
| 2023-24|high_backup_rim_gap|fta | 22675 | 3810 | 18865 | 1.926 | 2.005 | -0.079 | [-0.161, +0.001] | [-0.159, +0.003] | 0.9735 |
| 2024-25|high_drop|pts | 22370 | 7951 | 14419 | 10.745 | 10.842 | -0.097 | [-0.280, +0.085] | [-0.267, +0.082] | 0.8646 |
| 2024-25|high_drop|fta | 22370 | 7951 | 14419 | 1.988 | 2.023 | -0.035 | [-0.100, +0.033] | [-0.094, +0.021] | 0.8911 |
| 2024-25|high_onoff_gap|pts | 22370 | 7157 | 15213 | 10.715 | 10.851 | -0.136 | [-0.325, +0.059] | [-0.322, +0.047] | 0.9240 |
| 2024-25|high_onoff_gap|fta | 22370 | 7157 | 15213 | 1.973 | 2.029 | -0.055 | [-0.122, +0.010] | [-0.118, +0.008] | 0.9585 |
| 2024-25|high_backup_rim_gap|pts | 22370 | 5295 | 17075 | 10.776 | 10.818 | -0.042 | [-0.256, +0.179] | [-0.245, +0.148] | 0.6657 |
| 2024-25|high_backup_rim_gap|fta | 22370 | 5295 | 17075 | 1.998 | 2.015 | -0.017 | [-0.091, +0.055] | [-0.078, +0.050] | 0.7016 |
| 2025-26|high_drop|pts | 22594 | 8931 | 13663 | 10.733 | 10.866 | -0.133 | [-0.312, +0.041] | [-0.295, +0.033] | 0.9400 |
| 2025-26|high_drop|fta | 22594 | 8931 | 13663 | 2.124 | 2.143 | -0.019 | [-0.085, +0.047] | [-0.083, +0.049] | 0.7136 |
| 2025-26|high_onoff_gap|pts | 22594 | 7339 | 15255 | 10.743 | 10.847 | -0.105 | [-0.291, +0.070] | [-0.276, +0.057] | 0.8806 |
| 2025-26|high_onoff_gap|fta | 22594 | 7339 | 15255 | 2.126 | 2.141 | -0.015 | [-0.080, +0.050] | [-0.077, +0.045] | 0.7006 |
| 2025-26|high_backup_rim_gap|pts | 22594 | 5809 | 16785 | 10.681 | 10.859 | -0.178 | [-0.373, +0.014] | [-0.362, +0.024] | 0.9650 |
| 2025-26|high_backup_rim_gap|fta | 22594 | 5809 | 16785 | 2.122 | 2.141 | -0.019 | [-0.090, +0.053] | [-0.097, +0.057] | 0.7076 |
| 2026-27|high_drop|pts | 8517 | 3310 | 5207 | 10.537 | 10.538 | -0.001 | [-0.246, +0.267] | [-0.300, +0.288] | 0.5012 |
| 2026-27|high_drop|fta | 8517 | 3310 | 5207 | 2.206 | 2.162 | 0.044 | [-0.060, +0.151] | [-0.050, +0.140] | 0.2069 |
| 2026-27|high_onoff_gap|pts | 8517 | 2723 | 5794 | 10.486 | 10.562 | -0.076 | [-0.348, +0.178] | [-0.346, +0.191] | 0.7121 |
| 2026-27|high_onoff_gap|fta | 8517 | 2723 | 5794 | 2.131 | 2.201 | -0.070 | [-0.170, +0.041] | [-0.163, +0.021] | 0.9305 |
| 2026-27|high_backup_rim_gap|pts | 8517 | 2129 | 6388 | 10.476 | 10.558 | -0.082 | [-0.398, +0.228] | [-0.375, +0.185] | 0.7236 |
| 2026-27|high_backup_rim_gap|fta | 8517 | 2129 | 6388 | 2.213 | 2.168 | 0.045 | [-0.085, +0.171] | [-0.080, +0.172] | 0.2634 |

## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered B=2000)
| fold | cell | model | n_train | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | GW_OVER_ALL | BASE | 5430 | 5449 | 161 | 0.00172 | 0.00346 | [+0.00141, +0.00563] | [+0.00133, +0.00569] | 0.9995 |
| F1 | GW_OVER_ALL | RIM | 5430 | 5449 | 161 | 0.00216 | 0.00437 | [+0.00202, +0.00673] | [+0.00197, +0.00678] | 1.0000 |
| F1 | GW_OVER_ATTACK | BASE | 2686 | 2621 | 161 | 0.00218 | 0.00439 | [+0.00089, +0.00781] | [+0.00122, +0.00750] | 0.9965 |
| F1 | GW_OVER_ATTACK | RIM | 2686 | 2621 | 161 | 0.00283 | 0.00573 | [+0.00168, +0.00983] | [+0.00237, +0.00932] | 1.0000 |
| F1 | GW_OVER_GUARD | BASE | 3028 | 3170 | 161 | 0.00163 | 0.00331 | [+0.00076, +0.00592] | [+0.00065, +0.00598] | 0.9960 |
| F1 | GW_OVER_GUARD | RIM | 3028 | 3170 | 161 | 0.00235 | 0.00476 | [+0.00166, +0.00785] | [+0.00148, +0.00765] | 0.9995 |
| F1 | GW_OVER_WING | BASE | 2402 | 2279 | 161 | 0.00062 | 0.00126 | [-0.00294, +0.00548] | [-0.00364, +0.00600] | 0.7101 |
| F1 | GW_OVER_WING | RIM | 2402 | 2279 | 161 | 0.00039 | 0.00075 | [-0.00392, +0.00588] | [-0.00441, +0.00612] | 0.6252 |
| F1 | GW_OVER_HIGH_DROP | BASE | 1636 | 2041 | 136 | 0.00198 | 0.00399 | [-0.00033, +0.00828] | [-0.00008, +0.00818] | 0.9720 |
| F1 | GW_OVER_HIGH_DROP | RIM | 1636 | 2041 | 136 | 0.00250 | 0.00508 | [+0.00037, +0.00994] | [+0.00002, +0.00962] | 0.9815 |
| F1 | GW_UNDER_ALL | BASE | 5430 | 5449 | 161 | 0.00172 | 0.00346 | [+0.00126, +0.00555] | [+0.00136, +0.00560] | 1.0000 |
| F1 | GW_UNDER_ALL | RIM | 5430 | 5449 | 161 | 0.00216 | 0.00437 | [+0.00203, +0.00679] | [+0.00194, +0.00679] | 1.0000 |
| F2 | GW_OVER_ALL | BASE | 10879 | 5259 | 159 | 0.00034 | 0.00068 | [-0.00041, +0.00183] | [-0.00032, +0.00168] | 0.8946 |
| F2 | GW_OVER_ALL | RIM | 10879 | 5259 | 159 | 0.00062 | 0.00125 | [-0.00003, +0.00260] | [-0.00009, +0.00263] | 0.9690 |
| F2 | GW_OVER_ATTACK | BASE | 5307 | 2596 | 159 | 0.00044 | 0.00088 | [-0.00131, +0.00304] | [-0.00123, +0.00288] | 0.7936 |
| F2 | GW_OVER_ATTACK | RIM | 5307 | 2596 | 159 | 0.00108 | 0.00220 | [-0.00043, +0.00476] | [-0.00038, +0.00486] | 0.9485 |
| F2 | GW_OVER_GUARD | BASE | 6198 | 3156 | 159 | 0.00037 | 0.00074 | [-0.00031, +0.00180] | [-0.00034, +0.00189] | 0.9115 |
| F2 | GW_OVER_GUARD | RIM | 6198 | 3156 | 159 | 0.00083 | 0.00167 | [+0.00012, +0.00327] | [-0.00002, +0.00327] | 0.9830 |
| F2 | GW_OVER_WING | BASE | 4681 | 2103 | 158 | 0.00134 | 0.00275 | [-0.00074, +0.00644] | [-0.00041, +0.00621] | 0.9545 |
| F2 | GW_OVER_WING | RIM | 4681 | 2103 | 158 | 0.00251 | 0.00514 | [+0.00129, +0.00900] | [+0.00148, +0.00896] | 0.9975 |
| F2 | GW_OVER_HIGH_DROP | BASE | 3677 | 2071 | 147 | 0.00164 | 0.00330 | [+0.00108, +0.00563] | [+0.00119, +0.00533] | 0.9995 |
| F2 | GW_OVER_HIGH_DROP | RIM | 3677 | 2071 | 147 | 0.00244 | 0.00493 | [+0.00232, +0.00763] | [+0.00246, +0.00731] | 1.0000 |
| F2 | GW_UNDER_ALL | BASE | 10879 | 5259 | 159 | 0.00034 | 0.00068 | [-0.00043, +0.00180] | [-0.00039, +0.00172] | 0.8866 |
| F2 | GW_UNDER_ALL | RIM | 10879 | 5259 | 159 | 0.00062 | 0.00125 | [-0.00010, +0.00263] | [-0.00010, +0.00273] | 0.9645 |

Positive d = model worse than B1; negative = better.

## Historical F1/F2 Fee-Adjusted ROI (real-vig consensus implied ask proxy; exact taker fee; price-matched placebo)
| fold | cell | model+arm | n | dates | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | GW_OVER_ALL | BASE + ALL | 5449 | 161 | 0.485 | 0.534 | -12.47% | [-14.49%, -10.43%] | [-14.72%, -10.40%] | -12.47% |
| F1 | GW_OVER_ALL | BASE + EDGE0 | 427 | 135 | 0.461 | 0.535 | -16.84% | [-25.25%, -8.00%] | [-25.77%, -7.71%] | -12.13% |
| F1 | GW_OVER_ALL | BASE + EDGE2 | 102 | 68 | 0.529 | 0.531 | -3.89% | [-19.56%, +12.73%] | [-20.25%, +12.72%] | -13.47% |
| F1 | GW_OVER_ALL | RIM + ALL | 5449 | 161 | 0.485 | 0.534 | -12.47% | [-14.45%, -10.43%] | [-14.55%, -10.43%] | -12.47% |
| F1 | GW_OVER_ALL | RIM + EDGE0 | 693 | 143 | 0.475 | 0.535 | -14.54% | [-21.31%, -8.29%] | [-21.43%, -7.51%] | -11.88% |
| F1 | GW_OVER_ALL | RIM + EDGE2 | 303 | 108 | 0.485 | 0.534 | -12.42% | [-22.61%, -2.08%] | [-22.83%, -1.84%] | -12.59% |
| F1 | GW_OVER_ATTACK | BASE + ALL | 2621 | 161 | 0.487 | 0.533 | -11.96% | [-15.11%, -8.88%] | [-15.30%, -8.72%] | -11.96% |
| F1 | GW_OVER_ATTACK | BASE + EDGE0 | 339 | 135 | 0.507 | 0.537 | -8.88% | [-18.13%, +0.00%] | [-18.82%, +1.02%] | -12.29% |
| F1 | GW_OVER_ATTACK | BASE + EDGE2 | 174 | 95 | 0.540 | 0.535 | -2.59% | [-15.78%, +11.59%] | [-18.88%, +12.40%] | -12.28% |
| F1 | GW_OVER_ATTACK | RIM + ALL | 2621 | 161 | 0.487 | 0.533 | -11.96% | [-15.06%, -8.77%] | [-15.41%, -8.53%] | -11.96% |
| F1 | GW_OVER_ATTACK | RIM + EDGE0 | 496 | 139 | 0.494 | 0.536 | -11.09% | [-18.78%, -3.38%] | [-19.02%, -2.95%] | -12.31% |
| F1 | GW_OVER_ATTACK | RIM + EDGE2 | 302 | 120 | 0.510 | 0.537 | -8.47% | [-18.07%, +1.44%] | [-18.34%, +1.47%] | -12.16% |
| F1 | GW_OVER_GUARD | BASE + ALL | 3170 | 161 | 0.491 | 0.534 | -11.33% | [-14.06%, -8.56%] | [-14.41%, -8.56%] | -11.33% |
| F1 | GW_OVER_GUARD | BASE + EDGE0 | 208 | 110 | 0.495 | 0.537 | -11.03% | [-23.48%, +2.23%] | [-22.43%, +0.91%] | -10.54% |
| F1 | GW_OVER_GUARD | BASE + EDGE2 | 63 | 45 | 0.476 | 0.541 | -15.18% | [-35.43%, +6.40%] | [-36.71%, +6.50%] | -10.36% |
| F1 | GW_OVER_GUARD | RIM + ALL | 3170 | 161 | 0.491 | 0.534 | -11.33% | [-14.16%, -8.60%] | [-14.28%, -8.38%] | -11.33% |
| F1 | GW_OVER_GUARD | RIM + EDGE0 | 381 | 130 | 0.470 | 0.537 | -15.66% | [-24.47%, -6.61%] | [-24.48%, -7.19%] | -10.19% |
| F1 | GW_OVER_GUARD | RIM + EDGE2 | 162 | 87 | 0.475 | 0.538 | -14.86% | [-29.01%, -1.38%] | [-27.02%, -2.43%] | -11.07% |
| F1 | GW_OVER_WING | BASE + ALL | 2279 | 161 | 0.477 | 0.534 | -14.04% | [-17.53%, -10.33%] | [-17.89%, -10.22%] | -14.04% |
| F1 | GW_OVER_WING | BASE + EDGE0 | 322 | 124 | 0.457 | 0.536 | -17.96% | [-27.60%, -7.75%] | [-28.24%, -7.81%] | -12.87% |
| F1 | GW_OVER_WING | BASE + EDGE2 | 145 | 81 | 0.503 | 0.535 | -9.28% | [-23.42%, +7.21%] | [-25.83%, +5.68%] | -13.73% |
| F1 | GW_OVER_WING | RIM + ALL | 2279 | 161 | 0.477 | 0.534 | -14.04% | [-17.44%, -10.48%] | [-17.66%, -10.24%] | -14.04% |
| F1 | GW_OVER_WING | RIM + EDGE0 | 369 | 122 | 0.491 | 0.537 | -11.91% | [-20.70%, -2.79%] | [-21.64%, -2.21%] | -14.28% |
| F1 | GW_OVER_WING | RIM + EDGE2 | 193 | 87 | 0.518 | 0.535 | -6.70% | [-18.79%, +5.05%] | [-19.42%, +5.75%] | -14.09% |
| F1 | GW_OVER_HIGH_DROP | BASE + ALL | 2041 | 136 | 0.489 | 0.534 | -11.61% | [-15.36%, -7.84%] | [-15.09%, -7.87%] | -11.61% |
| F1 | GW_OVER_HIGH_DROP | BASE + EDGE0 | 210 | 91 | 0.495 | 0.537 | -11.05% | [-22.75%, +0.63%] | [-23.42%, +1.91%] | -11.38% |
| F1 | GW_OVER_HIGH_DROP | BASE + EDGE2 | 84 | 50 | 0.488 | 0.535 | -12.08% | [-29.37%, +5.46%] | [-30.96%, +9.14%] | -11.43% |
| F1 | GW_OVER_HIGH_DROP | RIM + ALL | 2041 | 136 | 0.489 | 0.534 | -11.61% | [-15.27%, -8.03%] | [-15.20%, -7.91%] | -11.61% |
| F1 | GW_OVER_HIGH_DROP | RIM + EDGE0 | 251 | 87 | 0.478 | 0.539 | -14.41% | [-24.53%, -4.10%] | [-24.87%, -3.54%] | -10.55% |
| F1 | GW_OVER_HIGH_DROP | RIM + EDGE2 | 139 | 55 | 0.511 | 0.536 | -8.17% | [-21.02%, +6.55%] | [-22.75%, +7.14%] | -11.77% |
| F1 | GW_UNDER_ALL | BASE + ALL | 5449 | 161 | 0.515 | 0.534 | -7.02% | [-9.07%, -5.04%] | [-9.10%, -4.89%] | -7.02% |
| F1 | GW_UNDER_ALL | BASE + EDGE0 | 528 | 140 | 0.511 | 0.535 | -7.80% | [-15.62%, -0.30%] | [-15.38%, -0.65%] | -6.94% |
| F1 | GW_UNDER_ALL | BASE + EDGE2 | 129 | 71 | 0.504 | 0.537 | -9.56% | [-25.23%, +6.02%] | [-27.69%, +6.34%] | -6.76% |
| F1 | GW_UNDER_ALL | RIM + ALL | 5449 | 161 | 0.515 | 0.534 | -7.02% | [-9.11%, -4.84%] | [-9.12%, -4.77%] | -7.02% |
| F1 | GW_UNDER_ALL | RIM + EDGE0 | 666 | 144 | 0.508 | 0.533 | -8.30% | [-15.31%, -1.45%] | [-15.38%, -1.20%] | -6.84% |
| F1 | GW_UNDER_ALL | RIM + EDGE2 | 245 | 101 | 0.510 | 0.535 | -8.15% | [-19.24%, +2.21%] | [-19.75%, +2.89%] | -6.84% |
| F2 | GW_OVER_ALL | BASE + ALL | 5259 | 159 | 0.487 | 0.533 | -11.97% | [-14.14%, -9.74%] | [-14.20%, -9.69%] | -11.97% |
| F2 | GW_OVER_ALL | BASE + EDGE0 | 13 | 13 | 0.769 | 0.533 | +39.04% | [-2.84%, +79.11%] | [-3.19%, +79.38%] | -11.77% |
| F2 | GW_OVER_ALL | RIM + ALL | 5259 | 159 | 0.487 | 0.533 | -11.97% | [-14.23%, -9.82%] | [-14.07%, -9.83%] | -11.97% |
| F2 | GW_OVER_ALL | RIM + EDGE0 | 118 | 53 | 0.483 | 0.533 | -12.72% | [-27.19%, +1.45%] | [-27.34%, +1.75%] | -11.23% |
| F2 | GW_OVER_ALL | RIM + EDGE2 | 25 | 13 | 0.400 | 0.539 | -28.43% | [-56.49%, +8.66%] | [-58.38%, +6.08%] | -11.03% |
| F2 | GW_OVER_ATTACK | BASE + ALL | 2596 | 159 | 0.480 | 0.533 | -13.13% | [-16.64%, -9.53%] | [-16.07%, -10.00%] | -13.13% |
| F2 | GW_OVER_ATTACK | BASE + EDGE0 | 56 | 46 | 0.500 | 0.540 | -10.67% | [-35.28%, +13.94%] | [-34.51%, +13.31%] | -12.15% |
| F2 | GW_OVER_ATTACK | RIM + ALL | 2596 | 159 | 0.480 | 0.533 | -13.13% | [-16.58%, -9.36%] | [-16.24%, -10.09%] | -13.13% |
| F2 | GW_OVER_ATTACK | RIM + EDGE0 | 154 | 84 | 0.481 | 0.536 | -13.58% | [-28.27%, -0.25%] | [-29.23%, -0.26%] | -12.56% |
| F2 | GW_OVER_ATTACK | RIM + EDGE2 | 42 | 28 | 0.405 | 0.537 | -27.36% | [-56.91%, +0.02%] | [-55.52%, +0.12%] | -12.51% |
| F2 | GW_OVER_GUARD | BASE + ALL | 3156 | 159 | 0.490 | 0.533 | -11.44% | [-14.46%, -8.51%] | [-14.51%, -8.47%] | -11.44% |
| F2 | GW_OVER_GUARD | RIM + ALL | 3156 | 159 | 0.490 | 0.533 | -11.44% | [-14.22%, -8.67%] | [-14.49%, -8.52%] | -11.44% |
| F2 | GW_OVER_GUARD | RIM + EDGE0 | 84 | 47 | 0.476 | 0.534 | -14.03% | [-29.98%, +3.27%] | [-30.50%, +2.04%] | -10.23% |
| F2 | GW_OVER_GUARD | RIM + EDGE2 | 32 | 15 | 0.406 | 0.532 | -26.44% | [-50.28%, +2.26%] | [-51.87%, +3.22%] | -8.34% |
| F2 | GW_OVER_WING | BASE + ALL | 2103 | 158 | 0.482 | 0.533 | -12.77% | [-16.70%, -8.93%] | [-16.54%, -8.78%] | -12.77% |
| F2 | GW_OVER_WING | BASE + EDGE0 | 196 | 91 | 0.490 | 0.533 | -11.35% | [-23.74%, +1.08%] | [-23.38%, +1.61%] | -12.10% |
| F2 | GW_OVER_WING | BASE + EDGE2 | 36 | 31 | 0.583 | 0.535 | +5.02% | [-22.30%, +32.23%] | [-22.15%, +31.94%] | -11.70% |
| F2 | GW_OVER_WING | RIM + ALL | 2103 | 158 | 0.482 | 0.533 | -12.77% | [-16.29%, -8.80%] | [-16.79%, -8.82%] | -12.77% |
| F2 | GW_OVER_WING | RIM + EDGE0 | 255 | 96 | 0.478 | 0.532 | -13.37% | [-23.45%, -2.86%] | [-23.90%, -3.19%] | -11.50% |
| F2 | GW_OVER_WING | RIM + EDGE2 | 100 | 59 | 0.500 | 0.536 | -10.00% | [-26.92%, +7.75%] | [-26.48%, +7.89%] | -11.79% |
| F2 | GW_OVER_HIGH_DROP | BASE + ALL | 2071 | 147 | 0.494 | 0.532 | -10.48% | [-13.79%, -7.17%] | [-13.64%, -7.42%] | -10.48% |
| F2 | GW_OVER_HIGH_DROP | BASE + EDGE0 | 52 | 37 | 0.538 | 0.530 | -2.14% | [-25.86%, +21.06%] | [-24.99%, +22.81%] | -10.48% |
| F2 | GW_OVER_HIGH_DROP | RIM + ALL | 2071 | 147 | 0.494 | 0.532 | -10.48% | [-13.87%, -7.25%] | [-13.75%, -7.26%] | -10.48% |
| F2 | GW_OVER_HIGH_DROP | RIM + EDGE0 | 149 | 60 | 0.443 | 0.534 | -20.06% | [-33.58%, -6.22%] | [-32.98%, -5.25%] | -10.26% |
| F2 | GW_OVER_HIGH_DROP | RIM + EDGE2 | 36 | 22 | 0.556 | 0.529 | +1.27% | [-38.01%, +41.31%] | [-38.97%, +41.99%] | -10.85% |
| F2 | GW_UNDER_ALL | BASE + ALL | 5259 | 159 | 0.513 | 0.534 | -7.32% | [-9.53%, -5.13%] | [-9.48%, -5.18%] | -7.32% |
| F2 | GW_UNDER_ALL | BASE + EDGE0 | 37 | 15 | 0.514 | 0.534 | -7.37% | [-43.77%, +18.57%] | [-43.72%, +18.51%] | -7.40% |
| F2 | GW_UNDER_ALL | RIM + ALL | 5259 | 159 | 0.513 | 0.534 | -7.32% | [-9.60%, -5.18%] | [-9.44%, -5.24%] | -7.32% |
| F2 | GW_UNDER_ALL | RIM + EDGE0 | 125 | 48 | 0.544 | 0.532 | -1.41% | [-17.92%, +14.40%] | [-16.77%, +13.50%] | -7.62% |
| F2 | GW_UNDER_ALL | RIM + EDGE2 | 30 | 9 | 0.600 | 0.535 | +8.07% | [-28.44%, +36.58%] | [-18.12%, +29.31%] | -7.51% |

## F3 Dec-2026 OOS vs Kalshi mid and B1_market_close (real asks, expanding ET-date walk-forward)
| cell | model | test_n | test_dates | dBrier_vs_mid | dLL_vs_mid | CI_gid_dLL | CI_date_dLL | dBrier_vs_B1close | dLL_vs_B1close | B1close_n |
|---|---|---|---|---|---|---|---|---|---|---|
| GW_OVER_ALL | BASE | 927 | 11 | 0.00365 | 0.00827 | [+0.00022, +0.01615] | [+0.00224, +0.01637] | 0.00861 | 0.01946 | 228 |
| GW_OVER_ALL | RIM | 927 | 11 | 0.00575 | 0.01402 | [+0.00459, +0.02393] | [+0.00867, +0.02134] | 0.00843 | 0.01883 | 228 |
| GW_OVER_ATTACK | BASE | 417 | 11 | 0.00513 | 0.01331 | [-0.00144, +0.02855] | [-0.00067, +0.03105] | 0.01210 | 0.02646 | 97 |
| GW_OVER_ATTACK | RIM | 417 | 11 | 0.01003 | 0.02623 | [+0.01008, +0.04337] | [+0.00676, +0.05034] | 0.01525 | 0.03406 | 97 |
| GW_OVER_GUARD | BASE | 467 | 11 | 0.00400 | 0.00706 | [-0.00990, +0.02337] | [-0.00296, +0.01850] | 0.01181 | 0.02459 | 114 |
| GW_OVER_GUARD | RIM | 467 | 11 | 0.00514 | 0.01048 | [-0.00618, +0.02804] | [-0.00156, +0.02255] | 0.00999 | 0.02063 | 114 |
| GW_OVER_WING | BASE | 460 | 11 | 0.00140 | 0.00275 | [-0.00980, +0.01445] | [-0.00477, +0.01201] | 0.00889 | 0.01915 | 114 |
| GW_OVER_WING | RIM | 460 | 11 | 0.00457 | 0.01066 | [-0.00581, +0.02738] | [-0.00273, +0.02343] | 0.01069 | 0.02343 | 114 |
| GW_OVER_HIGH_DROP | BASE | 313 | 10 | 0.00876 | 0.01571 | [-0.01028, +0.03982] | [-0.00336, +0.03247] | 0.04199 | 0.09909 | 71 |
| GW_OVER_HIGH_DROP | RIM | 313 | 10 | 0.01362 | 0.03014 | [+0.00324, +0.05683] | [+0.00737, +0.05354] | 0.04509 | 0.11182 | 71 |
| GW_UNDER_ALL | BASE | 920 | 11 | 0.00369 | 0.00834 | [+0.00036, +0.01694] | [+0.00236, +0.01682] | 0.00905 | 0.02028 | 228 |
| GW_UNDER_ALL | RIM | 920 | 11 | 0.00575 | 0.01397 | [+0.00428, +0.02403] | [+0.00862, +0.02120] | 0.00878 | 0.01943 | 228 |

## F3 Dec-2026 Real Kalshi Ask ROI (exact taker fee, DNP/spread<=0.05, price-matched placebo)
| cell | model+arm | n | dates | games | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| GW_OVER_ALL | BASE + ALL | 927 | 11 | 84 | 0.437 | 0.453 | -7.41% | [-12.32%, -2.75%] | [-11.84%, -3.12%] | -7.41% |
| GW_OVER_ALL | BASE + EDGE0 | 371 | 11 | 76 | 0.509 | 0.537 | -8.32% | [-16.95%, +0.09%] | [-17.91%, -1.34%] | -5.00% |
| GW_OVER_ALL | BASE + EDGE2 | 246 | 11 | 66 | 0.508 | 0.552 | -10.97% | [-21.61%, -1.33%] | [-25.43%, -2.86%] | -5.92% |
| GW_OVER_ALL | RIM + ALL | 927 | 11 | 84 | 0.437 | 0.453 | -7.41% | [-12.20%, -2.37%] | [-11.99%, -2.99%] | -7.41% |
| GW_OVER_ALL | RIM + EDGE0 | 374 | 11 | 74 | 0.473 | 0.522 | -12.45% | [-20.68%, -4.89%] | [-22.82%, -5.80%] | -3.40% |
| GW_OVER_ALL | RIM + EDGE2 | 278 | 11 | 66 | 0.471 | 0.524 | -13.29% | [-23.63%, -3.10%] | [-26.62%, -4.63%] | -2.30% |
| GW_OVER_ATTACK | BASE + ALL | 417 | 11 | 84 | 0.432 | 0.446 | -7.04% | [-15.48%, +0.82%] | [-15.25%, +0.94%] | -7.04% |
| GW_OVER_ATTACK | BASE + EDGE0 | 177 | 11 | 65 | 0.497 | 0.523 | -8.20% | [-21.04%, +4.32%] | [-18.42%, +5.62%] | -3.58% |
| GW_OVER_ATTACK | BASE + EDGE2 | 126 | 10 | 57 | 0.516 | 0.534 | -6.72% | [-20.64%, +6.35%] | [-21.14%, +14.77%] | -5.36% |
| GW_OVER_ATTACK | RIM + ALL | 417 | 11 | 84 | 0.432 | 0.446 | -7.04% | [-15.47%, +1.24%] | [-14.79%, +0.97%] | -7.04% |
| GW_OVER_ATTACK | RIM + EDGE0 | 175 | 10 | 62 | 0.474 | 0.516 | -11.32% | [-22.09%, -0.21%] | [-20.97%, +3.84%] | -0.51% |
| GW_OVER_ATTACK | RIM + EDGE2 | 135 | 9 | 54 | 0.489 | 0.533 | -11.49% | [-23.14%, +0.44%] | [-24.63%, +5.87%] | -4.10% |
| GW_OVER_GUARD | BASE + ALL | 467 | 11 | 84 | 0.424 | 0.433 | -6.07% | [-13.63%, +1.14%] | [-11.84%, -0.75%] | -6.07% |
| GW_OVER_GUARD | BASE + EDGE0 | 207 | 11 | 73 | 0.498 | 0.492 | -2.67% | [-15.10%, +9.50%] | [-8.96%, +4.86%] | -8.35% |
| GW_OVER_GUARD | BASE + EDGE2 | 153 | 11 | 63 | 0.523 | 0.502 | +0.16% | [-14.15%, +14.12%] | [-11.10%, +8.61%] | -8.44% |
| GW_OVER_GUARD | RIM + ALL | 467 | 11 | 84 | 0.424 | 0.433 | -6.07% | [-13.54%, +0.97%] | [-11.55%, -0.80%] | -6.07% |
| GW_OVER_GUARD | RIM + EDGE0 | 208 | 11 | 69 | 0.466 | 0.475 | -5.59% | [-17.62%, +6.36%] | [-13.08%, +2.81%] | -6.52% |
| GW_OVER_GUARD | RIM + EDGE2 | 164 | 11 | 65 | 0.488 | 0.483 | -2.88% | [-17.65%, +11.97%] | [-9.63%, +5.58%] | -6.25% |
| GW_OVER_WING | BASE + ALL | 460 | 11 | 84 | 0.450 | 0.474 | -8.65% | [-16.58%, -1.16%] | [-16.83%, -1.56%] | -8.65% |
| GW_OVER_WING | BASE + EDGE0 | 178 | 11 | 69 | 0.494 | 0.520 | -8.29% | [-20.53%, +4.51%] | [-14.77%, -4.39%] | -5.59% |
| GW_OVER_WING | BASE + EDGE2 | 96 | 11 | 51 | 0.490 | 0.521 | -9.42% | [-25.91%, +6.18%] | [-23.96%, +4.11%] | -5.50% |
| GW_OVER_WING | RIM + ALL | 460 | 11 | 84 | 0.450 | 0.474 | -8.65% | [-16.62%, -1.00%] | [-17.23%, -1.54%] | -8.65% |
| GW_OVER_WING | RIM + EDGE0 | 188 | 11 | 71 | 0.463 | 0.515 | -13.40% | [-26.29%, -1.63%] | [-25.47%, -4.37%] | +0.58% |
| GW_OVER_WING | RIM + EDGE2 | 135 | 11 | 60 | 0.459 | 0.524 | -15.36% | [-29.51%, -2.04%] | [-22.94%, -8.52%] | -0.51% |
| GW_OVER_HIGH_DROP | BASE + ALL | 313 | 10 | 49 | 0.444 | 0.447 | -4.68% | [-13.52%, +3.96%] | [-12.02%, +2.02%] | -4.68% |
| GW_OVER_HIGH_DROP | BASE + EDGE0 | 127 | 8 | 33 | 0.520 | 0.511 | -1.81% | [-18.61%, +12.30%] | [-14.06%, +7.71%] | +2.51% |
| GW_OVER_HIGH_DROP | BASE + EDGE2 | 114 | 7 | 29 | 0.553 | 0.509 | +4.81% | [-9.62%, +18.21%] | [-2.63%, +11.44%] | -4.31% |
| GW_OVER_HIGH_DROP | RIM + ALL | 313 | 10 | 49 | 0.444 | 0.447 | -4.68% | [-13.36%, +4.15%] | [-12.09%, +1.98%] | -4.68% |
| GW_OVER_HIGH_DROP | RIM + EDGE0 | 126 | 9 | 32 | 0.508 | 0.511 | -4.16% | [-20.30%, +8.72%] | [-19.83%, +6.75%] | +1.41% |
| GW_OVER_HIGH_DROP | RIM + EDGE2 | 114 | 8 | 30 | 0.509 | 0.508 | -3.46% | [-20.00%, +11.00%] | [-18.29%, +5.97%] | +2.52% |
| GW_UNDER_ALL | BASE + ALL | 920 | 11 | 84 | 0.560 | 0.560 | -3.29% | [-7.34%, +0.81%] | [-6.82%, +0.31%] | -3.29% |
| GW_UNDER_ALL | BASE + EDGE0 | 164 | 11 | 61 | 0.659 | 0.638 | +0.27% | [-8.40%, +9.37%] | [-11.17%, +10.21%] | -4.12% |
| GW_UNDER_ALL | BASE + EDGE2 | 61 | 10 | 32 | 0.672 | 0.650 | +0.47% | [-14.50%, +12.64%] | [-13.49%, +11.56%] | -3.92% |
| GW_UNDER_ALL | RIM + ALL | 920 | 11 | 84 | 0.560 | 0.560 | -3.29% | [-7.28%, +0.88%] | [-6.69%, +0.37%] | -3.29% |
| GW_UNDER_ALL | RIM + EDGE0 | 196 | 11 | 59 | 0.648 | 0.626 | +0.60% | [-6.82%, +7.78%] | [-8.74%, +9.01%] | -4.74% |
| GW_UNDER_ALL | RIM + EDGE2 | 102 | 11 | 50 | 0.618 | 0.614 | -2.45% | [-16.42%, +9.64%] | [-19.78%, +11.72%] | -5.00% |

## Candidate Variable Discovery (incremental WF OOS vs BASE and vs market)
| candidate | fold | n_cells | mean_inc_dLL_vs_BASE | n_cells_negative | min_inc_p | n_BH_sig |
|---|---|---|---|---|---|---|
| C_ONOFF_GAP | F1 | 6 | 0.00013 | 3 | 0.1729 | 0 |
| C_ONOFF_GAP | F2 | 6 | 0.00007 | 0 | 0.5537 | 0 |
| C_ONOFF_GAP | F3 | 6 | 0.00062 | 4 | 0.1474 | 0 |
| C_BACKUP_MIN | F1 | 6 | 0.00022 | 1 | 0.0175 | 0 |
| C_BACKUP_MIN | F2 | 6 | 0.00011 | 2 | 0.1484 | 0 |
| C_BACKUP_MIN | F3 | 6 | 0.00144 | 1 | 0.4518 | 0 |
| C_REST_MIN | F1 | 6 | 0.00005 | 1 | 0.4098 | 0 |
| C_REST_MIN | F2 | 6 | 0.00045 | 0 | 0.8466 | 0 |
| C_REST_MIN | F3 | 6 | 0.00200 | 0 | 0.5622 | 0 |
| C_BACKUP_RIM_GAP | F1 | 6 | 0.00009 | 1 | 0.4363 | 0 |
| C_BACKUP_RIM_GAP | F2 | 6 | 0.00015 | 0 | 0.5862 | 0 |
| C_BACKUP_RIM_GAP | F3 | 6 | 0.00091 | 0 | 0.5352 | 0 |
| C_BACKUP_RIM_DROPOFF | F1 | 6 | 0.00023 | 0 | 0.5732 | 0 |
| C_BACKUP_RIM_DROPOFF | F2 | 6 | 0.00015 | 0 | 0.5927 | 0 |
| C_BACKUP_RIM_DROPOFF | F3 | 6 | 0.00086 | 2 | 0.4103 | 0 |
| C_RIM_DROPOFF | F1 | 6 | 0.00000 | 2 | 0.0615 | 0 |
| C_RIM_DROPOFF | F2 | 6 | -0.00005 | 6 | 0.2844 | 0 |
| C_RIM_DROPOFF | F3 | 6 | 0.00056 | 3 | 0.2384 | 0 |
| C_DROPOFF_X_ATTACK | F1 | 6 | -0.00004 | 5 | 0.2309 | 0 |
| C_DROPOFF_X_ATTACK | F2 | 6 | 0.00003 | 4 | 0.1454 | 0 |
| C_DROPOFF_X_ATTACK | F3 | 6 | 0.00224 | 0 | 0.7646 | 0 |
| C_DROPOFF_X_GUARD | F1 | 6 | -0.00002 | 3 | 0.0680 | 0 |
| C_DROPOFF_X_GUARD | F2 | 6 | -0.00004 | 5 | 0.1674 | 0 |
| C_DROPOFF_X_GUARD | F3 | 6 | 0.00058 | 0 | 0.6267 | 0 |
| C_PAINT_FUNNEL_CROSS | F1 | 6 | 0.00000 | 2 | 0.0605 | 0 |
| C_PAINT_FUNNEL_CROSS | F2 | 6 | -0.00005 | 5 | 0.2659 | 0 |
| C_PAINT_FUNNEL_CROSS | F3 | 6 | 0.00045 | 3 | 0.2094 | 0 |
| C_STARTER_FOUL_CROSS | F1 | 6 | -0.00001 | 2 | 0.0620 | 0 |
| C_STARTER_FOUL_CROSS | F2 | 6 | -0.00009 | 5 | 0.1859 | 0 |
| C_STARTER_FOUL_CROSS | F3 | 6 | 0.00078 | 3 | 0.3438 | 0 |
| C_PLAYER_RIM_RATE_CROSS | F1 | 6 | 0.00015 | 0 | 0.5297 | 0 |
| C_PLAYER_RIM_RATE_CROSS | F2 | 6 | -0.00005 | 5 | 0.1484 | 0 |
| C_PLAYER_RIM_RATE_CROSS | F3 | 6 | 0.00053 | 2 | 0.2719 | 0 |
| C_SMALLBALL_CROSS | F1 | 6 | 0.00003 | 1 | 0.4933 | 0 |
| C_SMALLBALL_CROSS | F2 | 6 | 0.00006 | 3 | 0.3893 | 0 |
| C_SMALLBALL_CROSS | F3 | 6 | 0.00157 | 1 | 0.3048 | 0 |

Full per-cell test ledger is in JSON (`tests`).

## Pass/Fail Gate
- `EDGE`: False | F3 test max ET dates=11 (>=15 required: False) | ROI candidates passing=[]; hist RIM B1 pass by cell={'GW_OVER_ALL': {'BASE': False, 'RIM': False}, 'GW_OVER_ATTACK': {'BASE': False, 'RIM': False}, 'GW_OVER_GUARD': {'BASE': False, 'RIM': False}, 'GW_OVER_WING': {'BASE': False, 'RIM': False}, 'GW_OVER_HIGH_DROP': {'BASE': False, 'RIM': False}, 'GW_UNDER_ALL': {'BASE': False, 'RIM': False}}; F3 RIM beats Kalshi mid by cell={'GW_OVER_ALL': False, 'GW_OVER_ATTACK': False, 'GW_OVER_GUARD': False, 'GW_OVER_WING': False, 'GW_OVER_HIGH_DROP': False, 'GW_UNDER_ALL': False}; beats B1 close by cell={'GW_OVER_ALL': False, 'GW_OVER_ATTACK': False, 'GW_OVER_GUARD': False, 'GW_OVER_WING': False, 'GW_OVER_HIGH_DROP': False, 'GW_UNDER_ALL': False}.
- `DEPLOYABLE_FIX`: False | requires matched F1&F2 B1 calibration pass AND F3 Kalshi-mid calibration pass.
- `Verdict`: **NO EDGE** | confidence: moderate-high for NO EDGE on the pregame PBP rim drop-off ROI hypothesis; low beyond Dec-2026 and for live-only use.
- Frozen evaluator / blind recompute summary: {"preds_rows": 927, "variant": "F3_GW_OVER_ALL_RIM", "metrics": {"n": 927, "hit_rate": 0.4368932038834951, "brier": 0.19499974534459916, "log_loss": 0.5770349038571213, "brier_model": 0.19499974534459916, "brier_market": 0.1892458198489752, "brier_skill_vs_market": -0.030404505104608237, "ece_10bin": 0.04389336168458918, "roi_pre_fee": -0.018146114404160144, "roi_post_fee": -0.05817238933525575, "p_value_roi_post_fee_le0": 0.9865067466266867}} | blind={"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 927, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-11 .. 2026-12-26)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 927, "claimed": 927.0, "units": "count", "recomputed": 927, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.4368932038834951, "claimed": 0.4368932038834951, "units": "fraction", "recomputed": 0.4368932038834951, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.19499974534459916, "claimed": 0.19499974534459916, "units": "fraction", "recomputed": 0.19499974534459916, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_market", "metric": "brier_market", "claimed_raw": 0.1892458198489752, "claimed": 0.1892458198489752, "units": "fraction", "recomputed": 0.1892458198489752, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.5770349038571213, "claimed": 0.5770349038571213, "units": "fraction", "recomputed": 0.5770349038571213, "diff": 0.0, "status": "MATCH"}], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: test)"]}

## Why It Missed (NO EDGE) & Next Branches
- **Mechanism not monotone in the box:** high prior PBP rim drop-off does not raise guard/wing PTS or FTA; point estimates are near zero or negative across seasons, consistent with few true backup-center rim-protection states and heavy noise in on/off splits.
- **Persistence is weak:** team-season on/off rim gap persistence is modest (see table), and 2025-26 slim PBP omits misses, attenuating F2 features; a one-season prior proxy is a noisy forecast of this season's backup-C rim defense.
- **Market already prices defense and minutes:** B1 consensus_main closes and Kalshi mids absorb opponent defensive rating, pace, and expected center minutes; F3 RIM does not beat Kalshi mid / B1 close on Brier and log-loss in the tested cells.
- **Short F3 test window:** the Dec-11..Dec-26 box-covered test window has only the main-line guard/wing rows over 11 ET dates (max across cells; <15 required), so EDGE cannot be certified even if a cell were positive; F3 full-Dec coverage gate passed but the fixed test window is short.
- **Next branch 1 (live-only trigger):** test in-game backup-C minutes after starter C picks up 2 fouls or sits at the first stoppage using live PBP trigger + live Kalshi prop quotes; requires live snapshots and fill-conditional maker sim before any maker claim.
- **Next branch 2 (richer scheme/lineup geometry):** use player tracking / lineup-level rim protection (5-man unit rim FG% allowed with EB and multi-season hierarchical shrinkage) plus opponent guard rim-attack propensity, and test on a >=15-ET-date forward window.

## What Could Not Be Checked / Notes
- No Kalshi FTA prop market exists in the local Dec-2026 quote log; FTA was tested only as empirical box coupling, not as a tradable ROI claim.
- Dec 27 settled Kalshi results lack batch19 box coverage and were excluded from the DNP-checked F3 panel (would still be <15 ET dates with KXNBAPTS quotes); Dec 15/19 had no KXNBAPTS quote rows; Dec 20/24 had no NBA games.
- F3 B1_market_close is available only for sharp close player_points from Dec 16 onward; earlier Dec dates use Kalshi mid only. B1 close is real-vig sportsbook consensus, not a Kalshi quote.
- 2025-26 PBP source (`summary_slim`) omits ~13% of rim attempts (all misses); on/off gaps in 2025-26 are attenuated toward zero. 2023-24/2024-25 and 2026-27 use full PBP and match ~0.62 league rim FG%.
- No maker-ROI claim is made; taker-only real-ask evaluation. No SQLite opened; no secrets/bets/APIs.
