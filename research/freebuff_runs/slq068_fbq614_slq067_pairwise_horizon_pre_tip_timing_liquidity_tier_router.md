# SLQ-068 - Pairwise multi-horizon pre-tip timing & liquidity-tier router

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); **confidence: low**

## Strongest counterargument tested head-on
Even at full 18+ ET-date pairwise sample, waiting for spread compression (<=2c) selects against favorable early prices and loses to adverse drift on winning legs, giving a zero-sum timing wash or worse post-fee ROI once standardized to identical narrow ask bands and clustered by game and ET date.

## Method & guardrails
- F3 real Kalshi quote panel (NBA/NCAAB/NHL, no zero-vig/translated_main_fair, ET slate_date from UTC, Nov 28-29 excluded, DNP/scalar/void excluded): legs=60,446, ET dates=20 (2026-12-03..2026-12-25), n_excl={"nov28_29_quote_rows": 0, "nov28_29_ticker_sides": 0, "result_missing_quote_rows": 1534743, "result_missing_ticker_sides": 66480, "results_scalar_void_excluded": 365, "results_other": 12, "translated_main_fair_rows_used": 0}
- Coverage gate (>=15 ET dates, >=23k legs): pass=True; exact taker fee ceil(0.07*p*(1-p)*100)/100.
- Pairwise cohorts (no triple-window intersection): P1=T-4h..2h vs T-75..45m; P2=T-75..45m vs T-20..5m; P3=first-seen vs T-20..5m. Formal claims require n_days>=14 and n>=30.
- Bootstrap B=2000, game- and ET-date-clustered 95% CIs; BH and Holm across the full grid (234 tests, 214 formal-valid).

## Pairwise cohort coverage (before / after spread<=5c)
| pair | cohort | n | games | days | dates | sport | mgroup |
|---|---|---|---|---|---|---|---|
| P1_T4h_T60m | unfiltered | 51,736 | 760 | 17 | 2026-12-03..2026-12-23 | {"NBA": 25970, "NCAAB": 21844, "NHL": 3922} | {"props": 29892, "game_lines": 21844} |
| P1_T4h_T60m | spread<=5c | 49,932 | 750 | 17 | 2026-12-03..2026-12-23 | {"NBA": 25536, "NCAAB": 20502, "NHL": 3894} | {"props": 29430, "game_lines": 20502} |
| P2_T60m_T15m | unfiltered | 21,248 | 305 | 17 | 2026-12-03..2026-12-23 | {"NBA": 10882, "NCAAB": 9184, "NHL": 1182} | {"props": 12064, "game_lines": 9184} |
| P2_T60m_T15m | spread<=5c | 20,526 | 302 | 17 | 2026-12-03..2026-12-23 | {"NBA": 10438, "NCAAB": 8908, "NHL": 1180} | {"props": 11618, "game_lines": 8908} |
| P3_firstseen_T15m | unfiltered | 21,816 | 314 | 17 | 2026-12-03..2026-12-23 | {"NBA": 11040, "NCAAB": 9594, "NHL": 1182} | {"props": 12222, "game_lines": 9594} |
| P3_firstseen_T15m | spread<=5c | 9,238 | 251 | 17 | 2026-12-03..2026-12-23 | {"NBA": 6962, "NCAAB": 1220, "NHL": 1056} | {"props": 8018, "game_lines": 1220} |

## Paired timing results - ALL stratum (spread<=5c)
| pair | metric (A-B) | est | CI gid | CI date | p | BH q | Holm p | n | status |
|---|---|---|---|---|---|---|---|---|---|
| P1_T4h_T60m | spread_c_diff | 0.158 | [0.114, 0.203] | [0.084, 0.235] | 0.0020 | 0.0051 | 0.3138 | 49932 | OK |
| P1_T4h_T60m | ask_c_diff | 0.079 | [0.058, 0.101] | [0.041, 0.118] | 0.0010 | 0.0030 | 0.2339 | 49932 | OK |
| P1_T4h_T60m | fee_c_diff | 0.003 | [0.001, 0.004] | [0.001, 0.004] | 0.0020 | 0.0051 | 0.3138 | 49932 | OK |
| P1_T4h_T60m | roi_postfee_diff | -0.004 | [-0.006, -0.002] | [-0.006, -0.002] | 0.0020 | 0.0051 | 0.3138 | 49932 | OK |
| P1_T4h_T60m | drag_c_diff | 0.082 | [0.059, 0.105] | [0.044, 0.120] | 0.0010 | 0.0030 | 0.2339 | 49932 | OK |
| P2_T60m_T15m | spread_c_diff | -0.065 | [-0.151, 0.023] | [-0.197, 0.063] | 0.3708 | 0.4464 | 1.0000 | 20526 | OK |
| P2_T60m_T15m | ask_c_diff | -0.033 | [-0.075, 0.011] | [-0.100, 0.032] | 0.3598 | 0.4385 | 1.0000 | 20526 | OK |
| P2_T60m_T15m | fee_c_diff | 0.002 | [-0.000, 0.004] | [0.000, 0.004] | 0.0660 | 0.1095 | 1.0000 | 20526 | OK |
| P2_T60m_T15m | roi_postfee_diff | 0.002 | [-0.000, 0.004] | [-0.001, 0.004] | 0.1559 | 0.2146 | 1.0000 | 20526 | OK |
| P2_T60m_T15m | drag_c_diff | -0.031 | [-0.073, 0.012] | [-0.095, 0.038] | 0.3598 | 0.4385 | 1.0000 | 20526 | OK |
| P3_firstseen_T15m | spread_c_diff | 0.504 | [0.288, 0.747] | [0.137, 0.877] | 0.0060 | 0.0136 | 0.7976 | 9238 | OK |
| P3_firstseen_T15m | ask_c_diff | 0.252 | [0.140, 0.377] | [0.078, 0.457] | 0.0050 | 0.0116 | 0.6947 | 9238 | OK |
| P3_firstseen_T15m | fee_c_diff | 0.009 | [0.003, 0.016] | [0.005, 0.014] | 0.0020 | 0.0051 | 0.3138 | 9238 | OK |
| P3_firstseen_T15m | roi_postfee_diff | -0.007 | [-0.014, 0.001] | [-0.015, 0.001] | 0.0980 | 0.1528 | 1.0000 | 9238 | OK |
| P3_firstseen_T15m | drag_c_diff | 0.261 | [0.149, 0.385] | [0.069, 0.456] | 0.0050 | 0.0116 | 0.6947 | 9238 | OK |

### Key strata (significant or largest effects, all pairs)
| pair | stratum | metric | est | CI gid | p | BH q | n | days | status |
|---|---|---|---|---|---|---|---|---|---|
| P1_T4h_T60m | A_minus_B[ALL] | ask_c_diff | 0.079 | [0.058, 0.101] | 0.0010 | 0.0030 | 49932 | 17 | OK |
| P1_T4h_T60m | A_minus_B[ALL] | drag_c_diff | 0.082 | [0.059, 0.105] | 0.0010 | 0.0030 | 49932 | 17 | OK |
| P1_T4h_T60m | A_minus_B[SPORT:NBA] | fee_c_diff | 0.005 | [0.003, 0.008] | 0.0010 | 0.0030 | 25536 | 16 | OK |
| P1_T4h_T60m | A_minus_B[SPORT:NCAAB] | spread_c_diff | 0.415 | [0.383, 0.443] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[SPORT:NCAAB] | ask_c_diff | 0.207 | [0.192, 0.222] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[SPORT:NCAAB] | roi_postfee_diff | -0.008 | [-0.011, -0.004] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[SPORT:NCAAB] | drag_c_diff | 0.208 | [0.193, 0.223] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[MTYPE:game_lines] | spread_c_diff | 0.415 | [0.385, 0.442] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[MTYPE:game_lines] | ask_c_diff | 0.207 | [0.193, 0.222] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[MTYPE:game_lines] | roi_postfee_diff | -0.008 | [-0.011, -0.005] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[MTYPE:game_lines] | drag_c_diff | 0.208 | [0.193, 0.223] | 0.0010 | 0.0030 | 20502 | 17 | OK |
| P1_T4h_T60m | A_minus_B[BAND:<35c] | spread_c_diff | 0.162 | [0.112, 0.211] | 0.0010 | 0.0030 | 23084 | 17 | OK |
| P1_T4h_T60m | A_minus_B[BAND:<35c] | ask_c_diff | 0.119 | [0.086, 0.150] | 0.0010 | 0.0030 | 23084 | 17 | OK |
| P1_T4h_T60m | A_minus_B[BAND:<35c] | drag_c_diff | 0.124 | [0.092, 0.157] | 0.0010 | 0.0030 | 23084 | 17 | OK |
| P1_T4h_T60m | A_minus_B[BAND:65-82c] | fee_c_diff | 0.015 | [0.012, 0.019] | 0.0010 | 0.0030 | 7864 | 17 | OK |
| P1_T4h_T60m | A_minus_B[BAND:83-95c] | spread_c_diff | 0.173 | [0.124, 0.227] | 0.0010 | 0.0030 | 11892 | 17 | OK |
| P1_T4h_T60m | A_minus_B[BAND:83-95c] | fee_c_diff | -0.008 | [-0.012, -0.004] | 0.0010 | 0.0030 | 11892 | 17 | OK |
| P2_T60m_T15m | A_minus_B[SPORT:NBA] | spread_c_diff | -0.323 | [-0.466, -0.186] | 0.0010 | 0.0030 | 10438 | 11 | TOO SHORT |
| P2_T60m_T15m | A_minus_B[SPORT:NBA] | ask_c_diff | -0.162 | [-0.234, -0.096] | 0.0010 | 0.0030 | 10438 | 11 | TOO SHORT |
| P2_T60m_T15m | A_minus_B[SPORT:NBA] | roi_postfee_diff | 0.006 | [0.003, 0.009] | 0.0010 | 0.0030 | 10438 | 11 | TOO SHORT |
| P2_T60m_T15m | A_minus_B[SPORT:NCAAB] | spread_c_diff | 0.270 | [0.225, 0.313] | 0.0010 | 0.0030 | 8908 | 17 | OK |
| P2_T60m_T15m | A_minus_B[SPORT:NCAAB] | ask_c_diff | 0.135 | [0.112, 0.158] | 0.0010 | 0.0030 | 8908 | 17 | OK |
| P2_T60m_T15m | A_minus_B[SPORT:NCAAB] | drag_c_diff | 0.133 | [0.112, 0.157] | 0.0010 | 0.0030 | 8908 | 17 | OK |
| P2_T60m_T15m | A_minus_B[MTYPE:props] | spread_c_diff | -0.323 | [-0.449, -0.199] | 0.0010 | 0.0030 | 11618 | 15 | OK |
| P2_T60m_T15m | A_minus_B[MTYPE:props] | ask_c_diff | -0.161 | [-0.223, -0.098] | 0.0010 | 0.0030 | 11618 | 15 | OK |

## Liquidity-tier timing routers R1-R5
- R1 always-early (T-4h..2h in P1, first-seen in P3); R2 always-T-60m; R3 always-T-15m; R4 adaptive: cross at early window if spread<=2c else at late/T-15m; R5 = R4 + skip waiting legs whose mid moved >=3c against entry between anchors.

| pair | n | games | days | R5 fill | R5 skip | skip legs ROI@B | ROI early | ROI T60/T15 | ROI R4 |
|---|---|---|---|---|---|---|---|---|---|
| P1_T4h_T60m | 49,932 | 750 | 17 | 0.994 | 0.006 | 0.064 | -0.1034 | -0.0996 | -0.0979 |
| P2_T60m_T15m | 20,526 | 302 | 17 | 0.997 | 0.003 | -0.379 | -0.0978 | -0.0997 | -0.0955 |
| P3_firstseen_T15m | 9,238 | 251 | 17 | 0.949 | 0.051 | -0.091 | -0.1128 | -0.1063 | -0.1018 |

**Router decomposition (filled legs; negative net_drag_change = improvement):**

| pair | contrast | spread savings c | adverse drift c | net ask change c | net drag change c | net drag $ | router ROI | control ROI |
|---|---|---|---|---|---|---|---|---|
| P1_T4h_T60m | R4_vs_A | 0.30 | 0.00 | -0.15 | -0.15 | -0.0015 | -0.0979 | -0.1034 |
| P1_T4h_T60m | R4_vs_B | 0.14 | 0.00 | -0.07 | -0.07 | -0.0007 | -0.0979 | -0.0996 |
| P1_T4h_T60m | R5_vs_A | 0.30 | 0.03 | -0.12 | -0.12 | -0.0012 | -0.0990 | -0.1036 |
| P1_T4h_T60m | R5_vs_B | 0.14 | 0.00 | -0.07 | -0.07 | -0.0007 | -0.0990 | -0.1006 |
| P2_T60m_T15m | R4_vs_A | 0.19 | 0.00 | -0.10 | -0.10 | -0.0010 | -0.0955 | -0.0978 |
| P2_T60m_T15m | R4_vs_B | 0.26 | 0.00 | -0.13 | -0.13 | -0.0013 | -0.0955 | -0.0997 |
| P2_T60m_T15m | R5_vs_A | 0.19 | 0.01 | -0.08 | -0.08 | -0.0008 | -0.0948 | -0.0969 |
| P2_T60m_T15m | R5_vs_B | 0.26 | 0.00 | -0.13 | -0.13 | -0.0013 | -0.0948 | -0.0990 |
| P3_firstseen_T15m | R4_vs_A | 0.77 | -0.01 | -0.40 | -0.40 | -0.0040 | -0.1018 | -0.1128 |
| P3_firstseen_T15m | R4_vs_B | 0.27 | -0.01 | -0.15 | -0.14 | -0.0014 | -0.1018 | -0.1063 |
| P3_firstseen_T15m | R5_vs_A | 0.73 | 0.28 | -0.08 | -0.08 | -0.0008 | -0.1024 | -0.1059 |
| P3_firstseen_T15m | R5_vs_B | 0.28 | -0.02 | -0.16 | -0.15 | -0.0015 | -0.1024 | -0.1071 |

### Router formal tests (band-standardized vs raw, BH/Holm across full grid)
| pair | contrast | metric | est | CI gid | p | BH q | Holm p | n | days | status |
|---|---|---|---|---|---|---|---|---|---|---|
| P1_T4h_T60m | R4_vs_A[raw_filled] | drag_c_diff_raw | -0.1488 | [-0.1635, -0.1358] | 0.0010 | 0.0030 | 0.2339 | 49932 | 17 | OK |
| P1_T4h_T60m | R4_vs_A[raw_filled] | roi_diff_raw | 0.0055 | [0.0042, 0.0069] | 0.0010 | 0.0030 | 0.2339 | 49932 | 17 | OK |
| P1_T4h_T60m | R4_vs_A[std_control_bandmix] | drag_c_diff_std | -0.1516 | [-0.1667, -0.1378] | 0.0010 | 0.0030 | 0.2339 | 46043 | 17 | OK |
| P1_T4h_T60m | R4_vs_A[std_control_bandmix] | roi_diff_std | 0.0058 | [0.0044, 0.0074] | 0.0010 | 0.0030 | 0.2339 | 46043 | 17 | OK |
| P1_T4h_T60m | R4_vs_B[raw_filled] | drag_c_diff_raw | -0.0669 | [-0.0797, -0.0546] | 0.0010 | 0.0030 | 0.2339 | 49932 | 17 | OK |
| P1_T4h_T60m | R4_vs_B[std_control_bandmix] | drag_c_diff_std | -0.0638 | [-0.0758, -0.0521] | 0.0010 | 0.0030 | 0.2339 | 46064 | 17 | OK |
| P1_T4h_T60m | R5_vs_A[raw_filled] | drag_c_diff_raw | -0.1160 | [-0.1316, -0.1012] | 0.0010 | 0.0030 | 0.2339 | 49612 | 17 | OK |
| P1_T4h_T60m | R5_vs_A[raw_filled] | roi_diff_raw | 0.0047 | [0.0034, 0.0060] | 0.0010 | 0.0030 | 0.2339 | 49612 | 17 | OK |
| P1_T4h_T60m | R5_vs_A[std_control_bandmix] | drag_c_diff_std | -0.1166 | [-0.1333, -0.1021] | 0.0010 | 0.0030 | 0.2339 | 45730 | 17 | OK |
| P1_T4h_T60m | R5_vs_A[std_control_bandmix] | roi_diff_std | 0.0049 | [0.0035, 0.0064] | 0.0010 | 0.0030 | 0.2339 | 45730 | 17 | OK |
| P1_T4h_T60m | R5_vs_B[raw_filled] | drag_c_diff_raw | -0.0674 | [-0.0796, -0.0549] | 0.0010 | 0.0030 | 0.2339 | 49612 | 17 | OK |
| P1_T4h_T60m | R5_vs_B[std_control_bandmix] | drag_c_diff_std | -0.0642 | [-0.0767, -0.0524] | 0.0010 | 0.0030 | 0.2339 | 45744 | 17 | OK |
| P1_T4h_T60m | R5_vs_B[portfolio_roi_incl_skips] | portfolio_roi_diff | -0.0014 | [-0.0023, -0.0007] | 0.0010 | 0.0030 | 0.2339 | 49612 | 17 | OK |
| P2_T60m_T15m | R4_vs_A[raw_filled] | drag_c_diff_raw | -0.0957 | [-0.1187, -0.0739] | 0.0010 | 0.0030 | 0.2339 | 20526 | 17 | OK |
| P2_T60m_T15m | R4_vs_A[std_control_bandmix] | drag_c_diff_std | -0.0936 | [-0.1191, -0.0730] | 0.0010 | 0.0030 | 0.2339 | 18884 | 17 | OK |
| P2_T60m_T15m | R4_vs_B[raw_filled] | drag_c_diff_raw | -0.1264 | [-0.1503, -0.1017] | 0.0010 | 0.0030 | 0.2339 | 20526 | 17 | OK |
| P2_T60m_T15m | R4_vs_B[raw_filled] | roi_diff_raw | 0.0042 | [0.0029, 0.0055] | 0.0010 | 0.0030 | 0.2339 | 20526 | 17 | OK |
| P2_T60m_T15m | R4_vs_B[std_control_bandmix] | drag_c_diff_std | -0.1234 | [-0.1479, -0.0988] | 0.0010 | 0.0030 | 0.2339 | 18855 | 17 | OK |
| P2_T60m_T15m | R4_vs_B[std_control_bandmix] | roi_diff_std | 0.0045 | [0.0030, 0.0059] | 0.0010 | 0.0030 | 0.2339 | 18855 | 17 | OK |
| P2_T60m_T15m | R5_vs_A[raw_filled] | drag_c_diff_raw | -0.0830 | [-0.1073, -0.0615] | 0.0010 | 0.0030 | 0.2339 | 20473 | 17 | OK |
| P2_T60m_T15m | R5_vs_A[std_control_bandmix] | drag_c_diff_std | -0.0800 | [-0.1036, -0.0595] | 0.0010 | 0.0030 | 0.2339 | 18833 | 17 | OK |
| P2_T60m_T15m | R5_vs_B[raw_filled] | drag_c_diff_raw | -0.1268 | [-0.1511, -0.1025] | 0.0010 | 0.0030 | 0.2339 | 20473 | 17 | OK |
| P2_T60m_T15m | R5_vs_B[raw_filled] | roi_diff_raw | 0.0042 | [0.0029, 0.0055] | 0.0010 | 0.0030 | 0.2339 | 20473 | 17 | OK |
| P2_T60m_T15m | R5_vs_B[std_control_bandmix] | drag_c_diff_std | -0.1234 | [-0.1477, -0.1004] | 0.0010 | 0.0030 | 0.2339 | 18802 | 17 | OK |
| P2_T60m_T15m | R5_vs_B[std_control_bandmix] | roi_diff_std | 0.0045 | [0.0030, 0.0060] | 0.0010 | 0.0030 | 0.2339 | 18802 | 17 | OK |
| P3_firstseen_T15m | R4_vs_A[raw_filled] | drag_c_diff_raw | -0.4030 | [-0.4934, -0.3259] | 0.0010 | 0.0030 | 0.2339 | 9238 | 17 | OK |
| P3_firstseen_T15m | R4_vs_A[std_control_bandmix] | drag_c_diff_std | -0.3984 | [-0.4819, -0.3187] | 0.0010 | 0.0030 | 0.2339 | 8512 | 17 | OK |
| P3_firstseen_T15m | R4_vs_B[raw_filled] | drag_c_diff_raw | -0.1417 | [-0.1921, -0.0926] | 0.0010 | 0.0030 | 0.2339 | 9238 | 17 | OK |
| P3_firstseen_T15m | R4_vs_B[raw_filled] | roi_diff_raw | 0.0044 | [0.0017, 0.0075] | 0.0010 | 0.0030 | 0.2339 | 9238 | 17 | OK |
| P3_firstseen_T15m | R4_vs_B[std_control_bandmix] | drag_c_diff_std | -0.1386 | [-0.1923, -0.0884] | 0.0010 | 0.0030 | 0.2339 | 8537 | 17 | OK |

## Alpha-decay counterargument test (positive early pre-fee edge)
| pair | early edge >= | n | days | edge A c | edge B c | spread A c | spread B c | comp n | comp dEdge c | nocomp dEdge c | comp ROI B-A | corr dSpread/dMid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P1_T4h_T60m | 2.0 | 12070 | 17 | 7.61 | 7.45 | 1.71 | 1.63 | 3460 | 0.31 | -0.35 | 0.0225 | 0.013 |
| P1_T4h_T60m | 4.0 | 8132 | 17 | 9.88 | 9.66 | 1.69 | 1.59 | 2365 | 0.22 | -0.39 | 0.0261 | 0.024 |
| P2_T60m_T15m | 2.0 | 5831 | 17 | 7.54 | 7.39 | 1.66 | 1.79 | 1251 | 0.42 | -0.30 | 0.0122 | 0.006 |
| P2_T60m_T15m | 4.0 | 3927 | 17 | 9.77 | 9.60 | 1.60 | 1.73 | 812 | 0.34 | -0.30 | 0.0088 | 0.013 |
| P3_firstseen_T15m | 2.0 | 1599 | 17 | 6.30 | 5.90 | 2.15 | 1.96 | 701 | -0.26 | -0.51 | 0.0210 | -0.075 |
| P3_firstseen_T15m | 4.0 | 990 | 17 | 8.37 | 7.83 | 2.16 | 1.90 | 449 | -0.52 | -0.55 | 0.0339 | -0.051 |

## Maker diagnostic (FBQ-400 simulator, shadow_sim.parquet; NOT a maker ROI claim if n_days<14)
- n=9,989, games=435, ET dates=10 (2026-12-08..2026-12-21), status=TOO SHORT (diagnostic only); ask_crosses_bid_rate=0.1261
| arm | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill_ceil | roi_uncond_ceil |
|---|---|---|---|---|---|---|
| bid | 0.1261 | 0.5057 | 0.5270 | 0.0213 | -0.0097 | -0.0025 |
| bid1c | 0.2511 | 0.5057 | 0.5104 | 0.0047 | -0.0178 | -0.0116 |

## Multiplicity, noise floor & verdict
- Full tested grid=234 tests; BH sig (formal)=110; Holm sig (formal)=0.
- XRES-033 noise floor passes: 0 (drag: local control CI half-width; ROI: external Delta_control=0.1073, threshold=0.2146, per-contrast values in JSON).
- **Verdict: NO EDGE; confidence: low.** EDGE=False; DEPLOYABLE_FIX=False.
- Guardrails: read-only SQLite unused; real Kalshi yes/no asks only; zero translated_main_fair rows; ET slate_date joins; Nov 28-29 excluded; DNP excluded; exact ceil fees; maker diagnostic-only (n_days=10<14); no live wiring/orders/secrets/bets/git push.
