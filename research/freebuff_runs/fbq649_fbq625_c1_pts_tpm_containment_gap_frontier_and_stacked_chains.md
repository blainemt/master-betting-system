# FBQ-649: FBQ-625 Child #1 - PTS-3TPM Residual-Gap Frontier & 3-4 Leg Stacked Containment Chains

**Verdict: NO EDGE** (EDGE=False, EDGE_ACHIEVABLE_GATES=False, DEPLOYABLE_FIX=False; generated 2026-12-26T05:15:50.409923+00:00)

## Executive summary
- Gap frontier OOS (F1/F2 walk-forward vs B1_market_close): F1 B1 passes=52, F2 B1 passes=56 (of 456 formal tests; BH<=0.05=182, Holm<=0.05=0). Primary cell `ALL_oo` gate={'F1_B1_prob_pass': True, 'F2_B1_prob_pass': True, 'F1_CONST_CORR_pass': False, 'F2_CONST_CORR_pass': True, 'F3_KALSHI_MID_prob_pass': False, 'F3_KALSHI_DEVIG_B1PROXY_prob_pass': False, 'F3_CONST_CORR_prob_pass': False, 'F3_const_RFQ_ROI_pass': True, 'F3_pair2_or_ols_ROI_pass_diagnostic': True, 'deployable_prob_pass': False, 'cos088_corr_pass': False, 'edge_pass': False}
- F3 Dec-2026 real Kalshi asks: coverage gate=True (Dec settled ET dates=20, valid ticker-sides=58,148, matched legs=26824, dates=17); mid passes=10, devig-B1 passes=10, const-corr passes=21, const-1.0854 ROI passes=6. hist_kalshi_mid_available=False (strict F1/F2 dual baseline unmet by data availability).
- Stacked chains: chain4 (disjoint-game double-containment) F3 n=586 (oo) / 585 (uu); chain3 vine cells=4; RFQ cuts: const=1.0854, pair2 OO=1.0273 / UU=1.0335 (CoS-088 smear, diagnostic only), OLS n-leg from audit.
- Maker: shadow diagnostic available=True (dates=10, <15 => diagnostic only, no maker ROI claim). Frozen eval n=1172; blind=PROMOTE_OK.

## Data & fixed split
- Historical F1/F2 NBA: `fs_parlay_legs.parquet` real-vig `consensus_main` only joined to `fs_nba_base.parquet`; F1 train 2023-24 -> test 2024-25; F2 train <=2024-25 -> test 2025-26; Nov 28-29 excluded; translated_main_fair rows used=0.
- gap = PTS_line - 3*TPM_line with buckets <=4 / (4,8] / (8,12] / >12; player prior-3PA-share tercile edges from F1 train only (q1=0.3481, q2=0.5042).
- F3 Dec-2026: `quote_time_log` nearest T-60 entry + `results.jsonl`; ET slate_date from UTC->America/New_York; pregame/ask_valid/spread<=0.05; DNP excluded; main line by |mid-0.5|; asks in [0.05,0.95], product<0.98.
- Causal pbp_team script features (prior team games only, shift(1).rolling(5)): available=True, distinct_gids=1297; 2026-27 coverage partial (F1/F2 only use).

## Gap frontier F1/F2 OOS vs B1_market_close (walk-forward)
| fold | cell | n | dBrier vs B1 | dLL vs B1 | dBrier vs const-corr | M_train | gid CI95 |
|---|---|---|---|---|---|---|---|
| F1 | ALL_oo | 5842 | -0.01061 | -0.02689 | +0.00021 | +1.407 | [-0.0132, -0.0079] |
| F1 | GAP_le4_oo | 1473 | -0.01692 | -0.04309 | +0.00328 | +1.585 | [-0.0253, -0.0084] |
| F1 | GAP_b4_8_oo | 2037 | -0.00678 | -0.01782 | +0.00321 | +1.448 | [-0.0122, -0.0013] |
| F1 | GAP_b8_12_oo | 1130 | -0.00438 | -0.01234 | +0.00405 | +1.376 | [-0.0111, 0.0028] |
| F1 | GAP_gt12_oo | 1202 | -0.00547 | -0.01372 | +0.00016 | +1.220 | [-0.0095, -0.0015] |
| F1 | TER_low3pa_oo | 1516 | +0.00119 | +0.00117 | +0.00319 | +1.283 | [-0.0033, 0.0058] |
| F1 | TER_mid3pa_oo | 1895 | -0.01125 | -0.02795 | +0.00163 | +1.404 | [-0.0163, -0.0060] |
| F1 | TER_high3pa_oo | 2431 | -0.01325 | -0.03423 | +0.00334 | +1.526 | [-0.0188, -0.0077] |
| F1 | ALL_uu | 5842 | -0.02046 | -0.04914 | -0.00021 | +1.549 | [-0.0234, -0.0173] |
| F1 | GAP_le4_uu | 1473 | -0.02961 | -0.06916 | -0.00071 | +1.656 | [-0.0375, -0.0217] |
| F1 | GAP_b4_8_uu | 2037 | -0.01672 | -0.04120 | +0.00171 | +1.505 | [-0.0214, -0.0119] |
| F1 | GAP_b8_12_uu | 1130 | -0.01416 | -0.03401 | +0.00563 | +1.548 | [-0.0209, -0.0078] |
| F1 | GAP_gt12_uu | 1202 | -0.01231 | -0.03122 | +0.00167 | +1.502 | [-0.0198, -0.0044] |
| F1 | TER_low3pa_uu | 1516 | -0.00932 | -0.02235 | +0.00274 | +1.432 | [-0.0135, -0.0048] |
| F1 | TER_mid3pa_uu | 1895 | -0.01474 | -0.03441 | +0.00329 | +1.514 | [-0.0203, -0.0087] |
| F1 | TER_high3pa_uu | 2431 | -0.02743 | -0.06622 | +0.00159 | +1.709 | [-0.0342, -0.0213] |
| F2 | ALL_oo | 5476 | -0.01316 | -0.03302 | -0.00117 | +1.420 | [-0.0155, -0.0106] |
| F2 | GAP_le4_oo | 1260 | -0.01930 | -0.05010 | +0.00043 | +1.600 | [-0.0272, -0.0113] |
| F2 | GAP_b4_8_oo | 1748 | -0.01302 | -0.03177 | -0.00037 | +1.430 | [-0.0181, -0.0082] |
| F2 | GAP_b8_12_oo | 1234 | -0.01056 | -0.02703 | +0.00025 | +1.372 | [-0.0163, -0.0048] |
| F2 | GAP_gt12_oo | 1234 | -0.00641 | -0.01588 | +0.00002 | +1.268 | [-0.0100, -0.0028] |
| F2 | TER_low3pa_oo | 1527 | -0.00404 | -0.01108 | +0.00047 | +1.254 | [-0.0071, -0.0008] |
| F2 | TER_mid3pa_oo | 1912 | -0.01150 | -0.02890 | -0.00002 | +1.435 | [-0.0162, -0.0065] |
| F2 | TER_high3pa_oo | 2037 | -0.02121 | -0.05244 | -0.00100 | +1.529 | [-0.0270, -0.0154] |
| F2 | ALL_uu | 5476 | -0.02238 | -0.05352 | -0.00046 | +1.552 | [-0.0259, -0.0189] |
| F2 | GAP_le4_uu | 1260 | -0.03272 | -0.07667 | +0.00248 | +1.647 | [-0.0427, -0.0232] |
| F2 | GAP_b4_8_uu | 1748 | -0.02311 | -0.05547 | +0.00069 | +1.523 | [-0.0294, -0.0171] |
| F2 | GAP_b8_12_uu | 1234 | -0.01371 | -0.03379 | -0.00145 | +1.546 | [-0.0213, -0.0063] |
| F2 | GAP_gt12_uu | 1234 | -0.01523 | -0.03698 | +0.00132 | +1.490 | [-0.0229, -0.0073] |
| F2 | TER_low3pa_uu | 1527 | -0.01531 | -0.03620 | +0.00100 | +1.418 | [-0.0205, -0.0099] |
| F2 | TER_mid3pa_uu | 1912 | -0.02125 | -0.05220 | -0.00009 | +1.519 | [-0.0276, -0.0147] |
| F2 | TER_high3pa_uu | 2037 | -0.02790 | -0.06586 | -0.00071 | +1.692 | [-0.0353, -0.0206] |


### Creative variables WF-tested (univariate residual vs B1)
| variable | fold | n | dBrier vs B1 | dLL vs B1 | logit weight |
|---|---|---|---|---|---|
| contain_margin | F1 | 5842 | -0.01135 | -0.02836 | -0.160 |
| contain_margin | F2 | 5476 | -0.01268 | -0.03197 | -0.129 |
| prior_tpa_share | F1 | 5842 | -0.01192 | -0.02981 | +0.128 |
| prior_tpa_share | F2 | 5476 | -0.01314 | -0.03298 | +0.137 |
| prior_3p_pct | F1 | 5842 | -0.01096 | -0.02759 | -0.001 |
| prior_3p_pct | F2 | 5476 | -0.01206 | -0.03059 | -0.023 |
| teammate_abs_shock | F1 | 5842 | -0.01099 | -0.02764 | +0.025 |
| teammate_abs_shock | F2 | 5476 | -0.01213 | -0.03077 | +0.023 |
| prior_garbage_share | F1 | 5842 | -0.01083 | -0.02725 | +0.041 |
| prior_garbage_share | F2 | 5476 | -0.01216 | -0.03082 | +0.011 |
| prior_trail10_share | F1 | 5842 | -0.01099 | -0.02764 | +0.018 |
| prior_trail10_share | F2 | 5476 | -0.01211 | -0.03069 | +0.021 |


## Stacked chains hist (chain4 disjoint-game / chain3 same-player vine)
| chain | cell/side | fold | n | hit | dBrier vs B1 | dLL vs B1 |
|---|---|---|---|---|---|---|
| chain4 | oo | F1 | 2921 | 0.11674084217733653 | -0.00308 | -0.02443 |
| chain4 | oo | F2 | 2738 | 0.12490869247626005 | -0.00456 | -0.03131 |
| chain4 | uu | F1 | 2921 | 0.15953440602533378 | -0.00789 | -0.04819 |
| chain4 | uu | F2 | 2737 | 0.1691633175009134 | -0.01094 | -0.06111 |
| chain3_vine | CHAIN3_REB_oo | F1 | 5777 | 0.1879868443828977 | -0.00486 | -0.01979 |
| chain3_vine | CHAIN3_REB_oo | F2 | 5400 | 0.18981481481481483 | -0.00486 | -0.02009 |
| chain3_vine | CHAIN3_AST_oo | F1 | 5682 | 0.17705033438929954 | -0.00351 | -0.01471 |
| chain3_vine | CHAIN3_AST_oo | F2 | 5112 | 0.18192488262910797 | -0.00379 | -0.01578 |
| chain3_vine | CHAIN3_REB_uu | F1 | 5777 | 0.23524320581616756 | -0.00989 | -0.03775 |
| chain3_vine | CHAIN3_REB_uu | F2 | 5400 | 0.2427777777777778 | -0.01274 | -0.04638 |
| chain3_vine | CHAIN3_AST_uu | F1 | 5682 | 0.22474480816613868 | -0.00877 | -0.03273 |
| chain3_vine | CHAIN3_AST_uu | F2 | 5112 | 0.2323943661971831 | -0.01068 | -0.03945 |


## F3 Dec-2026 real Kalshi asks (frontier + chains)
| cell | chain | n | dates | dBrier mid | dBrier devig | dBrier const-corr | ROI const 1.0854 | ROI pair2 (diag) |
|---|---|---|---|---|---|---|---|---|
| GAP_b8_12_oo | chain2 | 233 | 16 | -0.01190 | -0.01190 | -0.00366 | +62.34% | +71.18% |
| CHAIN4_oo | chain4 | 586 | 16 | -0.00149 | -0.00149 | -0.00023 | +40.83% | +44.07% |
| TER_high3pa_oo | chain2 | 489 | 16 | -0.01299 | -0.01299 | +0.00259 | +25.02% | +31.88% |
| CHAIN3_REB_oo | chain3 | 1144 | 16 | -0.00320 | -0.00320 | -0.00202 | +24.42% | +29.27% |
| CHAIN4_uu | chain4 | 585 | 16 | -0.00075 | -0.00075 | +0.00296 | +21.04% | +22.84% |
| GAP_b4_8_oo | chain2 | 237 | 16 | -0.00814 | -0.00814 | -0.00079 | +18.16% | +24.53% |
| CHAIN3_AST_oo | chain3 | 1059 | 16 | -0.00249 | -0.00249 | +0.00014 | +17.46% | +22.01% |
| ALL_oo | chain2 | 1172 | 16 | -0.00442 | -0.00442 | +0.00117 | +16.57% | +22.89% |
| GAP_b4_8_uu | chain2 | 237 | 16 | -0.00864 | -0.00864 | -0.01336 | +14.74% | +20.25% |
| TER_mid3pa_oo | chain2 | 400 | 16 | -0.00043 | -0.00043 | -0.00461 | +13.92% | +20.03% |
| GAP_le4_uu | chain2 | 329 | 16 | -0.00151 | -0.00151 | -0.00065 | +12.96% | +18.45% |
| CHAIN3_REB_uu | chain3 | 1143 | 16 | -0.00399 | -0.00399 | -0.02361 | +11.10% | +14.61% |
| TER_high3pa_uu | chain2 | 488 | 16 | -0.00461 | -0.00461 | -0.01268 | +10.09% | +15.40% |
| GAP_le4_oo | chain2 | 330 | 16 | -0.00404 | -0.00404 | -0.00137 | +8.55% | +14.47% |
| GAP_gt12_oo | chain2 | 372 | 16 | -0.00329 | -0.00329 | -0.00138 | +5.90% | +11.61% |
| TER_low3pa_uu | chain2 | 283 | 16 | -0.00729 | -0.00729 | -0.01426 | +4.70% | +9.75% |
| ALL_uu | chain2 | 1171 | 16 | -0.00106 | -0.00106 | -0.01695 | +4.63% | +9.68% |
| GAP_gt12_uu | chain2 | 372 | 16 | +0.00432 | +0.00432 | -0.00413 | +2.79% | +7.71% |
| CHAIN3_AST_uu | chain3 | 1037 | 16 | -0.00086 | -0.00086 | -0.02162 | +1.59% | +4.80% |
| TER_low3pa_oo | chain2 | 283 | 16 | -0.00133 | -0.00133 | +0.00130 | +1.32% | +6.73% |
| TER_mid3pa_uu | chain2 | 400 | 16 | +0.00881 | +0.00881 | -0.02319 | -1.92% | +2.80% |
| GAP_b8_12_uu | chain2 | 233 | 16 | +0.01398 | +0.01398 | -0.03462 | -6.52% | -2.00% |


### F3 ROI clustered CIs (const 1.0854 arm = EDGE arm; pair2/OLS diagnostic)
| cell | arm | cut | n | dates | ROI | gid CI95 | date CI95 |
|---|---|---|---|---|---|---|---|
| GAP_b8_12_oo | RFQ_CONST_10854_ALL | 1.0854 | 233 | 16 | +62.34% | [0.241, 0.978] | [0.294, 0.979] |
| GAP_b8_12_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 233 | 16 | +71.18% | [0.324, 1.093] | [0.379, 1.076] |
| GAP_b8_12_oo | RFQ_OLS_N_ALL | 1.0000 | 233 | 16 | +75.55% | [0.367, 1.174] | [0.394, 1.119] |
| CHAIN4_oo | RFQ_CONST_10854_ALL | 1.0854 | 586 | 16 | +40.83% | [0.016, 0.810] | [-0.148, 1.054] |
| CHAIN4_oo | RFQ_PAIR2_POW_ALL | 1.0554 | 586 | 16 | +44.07% | [0.066, 0.872] | [-0.095, 1.063] |
| CHAIN4_oo | RFQ_OLS_N_ALL | 1.0000 | 586 | 16 | +50.43% | [0.079, 0.964] | [-0.054, 1.175] |
| TER_high3pa_oo | RFQ_CONST_10854_ALL | 1.0854 | 489 | 16 | +25.02% | [0.102, 0.400] | [0.099, 0.391] |
| TER_high3pa_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 489 | 16 | +31.88% | [0.162, 0.476] | [0.156, 0.472] |
| TER_high3pa_oo | RFQ_OLS_N_ALL | 1.0000 | 489 | 16 | +35.34% | [0.185, 0.516] | [0.179, 0.506] |
| CHAIN3_REB_oo | RFQ_CONST_10854_ALL | 1.0854 | 1144 | 16 | +24.42% | [0.072, 0.428] | [0.086, 0.430] |
| CHAIN3_REB_oo | RFQ_PAIR2_POW_ALL | 1.0413 | 1144 | 16 | +29.27% | [0.114, 0.483] | [0.134, 0.475] |
| CHAIN3_REB_oo | RFQ_OLS_N_ALL | 1.0000 | 1144 | 16 | +34.17% | [0.154, 0.533] | [0.177, 0.536] |
| CHAIN4_uu | RFQ_CONST_10854_ALL | 1.0854 | 585 | 16 | +21.04% | [0.008, 0.426] | [0.027, 0.430] |
| CHAIN4_uu | RFQ_PAIR2_POW_ALL | 1.0682 | 585 | 16 | +22.84% | [0.018, 0.448] | [0.048, 0.452] |
| CHAIN4_uu | RFQ_OLS_N_ALL | 1.0000 | 585 | 16 | +30.48% | [0.079, 0.537] | [0.116, 0.528] |
| GAP_b4_8_oo | RFQ_CONST_10854_ALL | 1.0854 | 237 | 16 | +18.16% | [-0.013, 0.385] | [-0.005, 0.371] |
| GAP_b4_8_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 237 | 16 | +24.53% | [0.025, 0.452] | [0.048, 0.445] |
| GAP_b4_8_oo | RFQ_OLS_N_ALL | 1.0000 | 237 | 16 | +27.81% | [0.074, 0.498] | [0.080, 0.489] |
| CHAIN3_AST_oo | RFQ_CONST_10854_ALL | 1.0854 | 1059 | 16 | +17.46% | [-0.004, 0.361] | [-0.003, 0.355] |
| CHAIN3_AST_oo | RFQ_PAIR2_POW_ALL | 1.0413 | 1059 | 16 | +22.01% | [0.034, 0.419] | [0.030, 0.408] |
| CHAIN3_AST_oo | RFQ_OLS_N_ALL | 1.0000 | 1059 | 16 | +26.56% | [0.074, 0.465] | [0.073, 0.458] |
| ALL_oo | RFQ_CONST_10854_ALL | 1.0854 | 1172 | 16 | +16.57% | [0.067, 0.272] | [0.070, 0.263] |
| ALL_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 1172 | 16 | +22.89% | [0.118, 0.334] | [0.134, 0.333] |
| ALL_oo | RFQ_OLS_N_ALL | 1.0000 | 1172 | 16 | +26.13% | [0.147, 0.369] | [0.162, 0.368] |
| GAP_b4_8_uu | RFQ_CONST_10854_ALL | 1.0854 | 237 | 16 | +14.74% | [0.013, 0.284] | [0.062, 0.236] |
| GAP_b4_8_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 237 | 16 | +20.25% | [0.057, 0.353] | [0.105, 0.300] |
| GAP_b4_8_uu | RFQ_OLS_N_ALL | 1.0000 | 237 | 16 | +24.13% | [0.097, 0.389] | [0.145, 0.337] |
| TER_mid3pa_oo | RFQ_CONST_10854_ALL | 1.0854 | 400 | 16 | +13.92% | [-0.044, 0.332] | [-0.103, 0.429] |
| TER_mid3pa_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 400 | 16 | +20.03% | [0.004, 0.399] | [-0.060, 0.532] |
| TER_mid3pa_oo | RFQ_OLS_N_ALL | 1.0000 | 400 | 16 | +23.24% | [0.028, 0.437] | [-0.037, 0.556] |
| GAP_le4_uu | RFQ_CONST_10854_ALL | 1.0854 | 329 | 16 | +12.96% | [-0.030, 0.308] | [-0.030, 0.337] |
| GAP_le4_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 329 | 16 | +18.45% | [0.014, 0.367] | [0.016, 0.395] |
| GAP_le4_uu | RFQ_OLS_N_ALL | 1.0000 | 329 | 16 | +22.28% | [0.039, 0.416] | [0.057, 0.466] |
| CHAIN3_REB_uu | RFQ_CONST_10854_ALL | 1.0854 | 1143 | 16 | +11.10% | [0.009, 0.214] | [0.037, 0.178] |
| CHAIN3_REB_uu | RFQ_PAIR2_POW_ALL | 1.0507 | 1143 | 16 | +14.61% | [0.042, 0.254] | [0.066, 0.218] |
| CHAIN3_REB_uu | RFQ_OLS_N_ALL | 1.0000 | 1143 | 16 | +20.20% | [0.095, 0.311] | [0.125, 0.278] |
| TER_high3pa_uu | RFQ_CONST_10854_ALL | 1.0854 | 488 | 16 | +10.09% | [-0.003, 0.207] | [-0.024, 0.253] |
| TER_high3pa_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 488 | 16 | +15.40% | [0.046, 0.260] | [0.022, 0.305] |
| TER_high3pa_uu | RFQ_OLS_N_ALL | 1.0000 | 488 | 16 | +19.12% | [0.081, 0.303] | [0.051, 0.345] |
| GAP_le4_oo | RFQ_CONST_10854_ALL | 1.0854 | 330 | 16 | +8.55% | [-0.068, 0.240] | [-0.047, 0.208] |
| GAP_le4_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 330 | 16 | +14.47% | [-0.024, 0.300] | [0.012, 0.286] |
| GAP_le4_oo | RFQ_OLS_N_ALL | 1.0000 | 330 | 16 | +17.50% | [0.006, 0.348] | [0.037, 0.310] |
| GAP_gt12_oo | RFQ_CONST_10854_ALL | 1.0854 | 372 | 16 | +5.90% | [-0.123, 0.263] | [-0.107, 0.219] |
| GAP_gt12_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 372 | 16 | +11.61% | [-0.079, 0.309] | [-0.054, 0.286] |
| GAP_gt12_oo | RFQ_OLS_N_ALL | 1.0000 | 372 | 16 | +14.58% | [-0.051, 0.346] | [-0.032, 0.332] |
| TER_low3pa_uu | RFQ_CONST_10854_ALL | 1.0854 | 283 | 16 | +4.70% | [-0.062, 0.160] | [-0.067, 0.159] |
| TER_low3pa_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 283 | 16 | +9.75% | [-0.011, 0.216] | [-0.019, 0.216] |
| TER_low3pa_uu | RFQ_OLS_N_ALL | 1.0000 | 283 | 16 | +13.32% | [0.012, 0.250] | [0.019, 0.257] |
| ALL_uu | RFQ_CONST_10854_ALL | 1.0854 | 1171 | 16 | +4.63% | [-0.010, 0.104] | [-0.009, 0.110] |
| ALL_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 1171 | 16 | +9.68% | [0.038, 0.156] | [0.037, 0.162] |
| ALL_uu | RFQ_OLS_N_ALL | 1.0000 | 1171 | 16 | +13.22% | [0.069, 0.193] | [0.073, 0.202] |
| GAP_gt12_uu | RFQ_CONST_10854_ALL | 1.0854 | 372 | 16 | +2.79% | [-0.079, 0.140] | [-0.064, 0.139] |
| GAP_gt12_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 372 | 16 | +7.71% | [-0.036, 0.188] | [-0.022, 0.189] |
| GAP_gt12_uu | RFQ_OLS_N_ALL | 1.0000 | 372 | 16 | +11.19% | [-0.003, 0.229] | [0.011, 0.235] |
| CHAIN3_AST_uu | RFQ_CONST_10854_ALL | 1.0854 | 1037 | 16 | +1.59% | [-0.083, 0.112] | [-0.046, 0.094] |
| CHAIN3_AST_uu | RFQ_PAIR2_POW_ALL | 1.0507 | 1037 | 16 | +4.80% | [-0.051, 0.154] | [-0.016, 0.126] |
| CHAIN3_AST_uu | RFQ_OLS_N_ALL | 1.0000 | 1037 | 16 | +9.94% | [-0.004, 0.202] | [0.035, 0.191] |
| TER_low3pa_oo | RFQ_CONST_10854_ALL | 1.0854 | 283 | 16 | +1.32% | [-0.183, 0.220] | [-0.160, 0.223] |
| TER_low3pa_oo | RFQ_PAIR2_POW_ALL | 1.0273 | 283 | 16 | +6.73% | [-0.143, 0.275] | [-0.110, 0.282] |
| TER_low3pa_oo | RFQ_OLS_N_ALL | 1.0000 | 283 | 16 | +9.51% | [-0.114, 0.312] | [-0.088, 0.325] |
| TER_mid3pa_uu | RFQ_CONST_10854_ALL | 1.0854 | 400 | 16 | -1.92% | [-0.151, 0.109] | [-0.171, 0.094] |
| TER_mid3pa_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 400 | 16 | +2.80% | [-0.099, 0.168] | [-0.123, 0.152] |
| TER_mid3pa_uu | RFQ_OLS_N_ALL | 1.0000 | 400 | 16 | +6.11% | [-0.083, 0.198] | [-0.098, 0.187] |
| GAP_b8_12_uu | RFQ_CONST_10854_ALL | 1.0854 | 233 | 16 | -6.52% | [-0.182, 0.059] | [-0.171, 0.047] |
| GAP_b8_12_uu | RFQ_PAIR2_POW_ALL | 1.0335 | 233 | 16 | -2.00% | [-0.140, 0.108] | [-0.128, 0.094] |
| GAP_b8_12_uu | RFQ_OLS_N_ALL | 1.0000 | 233 | 16 | +1.16% | [-0.113, 0.142] | [-0.103, 0.126] |


## Gate checks (CoS-088-aware)
| cell | F1 B1 | F2 B1 | F3 mid | F3 devig | F3 const-corr | F3 ROI const | EDGE pass |
|---|---|---|---|---|---|---|---|
| ALL_oo | True | True | False | False | False | True | False |
| CHAIN4_oo | True | True | False | False | False | False | False |
| CHAIN3_REB_oo | True | True | True | True | False | True | False |
| CHAIN3_AST_oo | True | True | True | True | False | False | False |
| GAP_le4_oo | True | True | False | False | False | False | False |
| GAP_b4_8_oo | True | True | False | False | False | False | False |
| GAP_b8_12_oo | False | True | True | True | True | True | False |
| GAP_gt12_oo | True | True | False | False | False | False | False |


- strict_f1f2_dual_baseline_available=False (historical Kalshi mid absent locally; dual baseline enforced on F3 only; Blindspots Pass 178 / 89b878857 documented as data limitation).
- RFQ pair2 arms diagnostic only (CoS-088: 0 genuine 2-leg SGP quotes on disk; pair2 = nth-root smear of multi-leg cross-game parlays).

## Frozen evaluator / blind recompute / maker diagnostic
{
  "frozen_evaluator": {
    "preds_rows": 1172,
    "variant": "FBQ649_PRIMARY_F3_OOS",
    "panel": "ALL_oo",
    "metrics": {
      "n": 1172,
      "hit_rate": 0.2636518771331058,
      "brier": 0.16136203103285593,
      "log_loss": 0.5001192124688779,
      "brier_model": 0.16136203103285593,
      "brier_market": 0.1620016226745002,
      "brier_skill_vs_market": 0.0039480570076100285,
      "roi_post_fee": 0.1657466401149323,
      "p_value_roi_post_fee_le0": 0.0009995002498750624
    }
  },
  "blind_recompute": {
    "result": "PROMOTE_OK",
    "tol": 0.01,
    "n_recomputed": 1172,
    "split": {
      "status": "CLEAN",
      "checks": [
        "dates parseable (2026-12-03 .. 2026-12-23)"
      ]
    },
    "comparisons": [
      {
        "claim_path": "n",
        "metric": "n",
        "claimed_raw": 1172,
        "claimed": 1172.0,
        "units": "count",
        "recomputed": 1172,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "hit_rate",
        "metric": "hit_rate",
        "claimed_raw": 0.2636518771331058,
        "claimed": 0.2636518771331058,
        "units": "fraction",
        "recomputed": 0.2636518771331058,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "brier_model",
        "metric": "brier_model",
        "claimed_raw": 0.16136203103285593,
        "claimed": 0.16136203103285593,
        "units": "fraction",
        "recomputed": 0.16136203103285593,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "roi_post_fee",
        "metric": "roi_post_fee",
        "claimed_raw": 0.1657466401149323,
        "claimed": 0.1657466401149323,
        "units": "fraction",
        "recomputed": 0.1657466401149323,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "log_loss",
        "metric": "log_loss",
        "claimed_raw": 0.5001192124688779,
        "claimed": 0.5001192124688779,
        "units": "fraction",
        "recomputed": 0.5001192124688779,
        "diff": 0.0,
        "status": "MATCH"
      }
    ],
    "blocks": [],
    "notes": [
      "split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"
    ]
  }
}
Shadow maker diagnostic (diagnostic only, no maker ROI claim): {"available": true, "shadow_cache_rows": 9989, "shadow_dates": ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"], "shadow_n_dates": 10, "diagnostic_only_lt15_dates": true, "schema_columns": ["ticker", "tid", "gid", "slate_date", "series", "sport", "side", "entry_ts", "tip_ts", "minutes_to_tip", "L", "ask", "bid", "spread", "hit", "model_p", "min_side_ask_pretip", "fill_at_L", "fill_at_L_plus_1c"], "rows_where_ask_le_bid_pretip": 0, "fill_conditional_hit_rate": null, "note": "No maker ROI/EDGE claim; shadow cache has fewer than 15 ET dates and no SGP pair fill labels. Maker ROI gate not claimed."}

## Guardrails
- Research only; no SQLite opened/written; no bets/APIs/secrets; no live processes touched; all writes under `research/freebuff_runs/`.
- `translated_main_fair` (fair==ask) rows strictly banned and used=0; F3 asks are real Kalshi quotes from quote_time_log; exact ceil taker fees.
- ET slate_date joins; Nov 28-29/DNP excluded; full F3 coverage gate reported; B=2000 gid/ET-date clustered bootstrap; BH+Holm across all formal tests.
- Maker ROI/EDGE not claimed; shadow diagnostic only (dates<15). Temp prediction dumps deleted after frozen evaluator/blind recompute.

## Why it missed and next hypothesis
- **Why it missed:** No cell cleared the achievable EDGE gates (F1+F2 vs B1 prob pass with clustered CI + BH q<=0.05, F3 vs Kalshi-mid AND devig-B1 prob pass, F3 positive post-fee ROI under the conservative constant 1.0854 cut with gid & ET-date clustered 95% CIs >0, AND OOS win vs the CoS-088 constant-correlation baseline M_train*mid). Additionally the strict F1/F2 dual baseline (B1 AND Kalshi mid) is not evaluable locally (hist_kalshi_mid_available=False). RFQ pair2 arms are CoS-088 smear diagnostics only (0 genuine 2-leg SGP quotes on disk) and never gate EDGE.
- **Next hypothesis:** Next: widen quote_time_log history so a true historical Kalshi mid baseline exists for F1/F2; if 15+ ET dates of genuine 2-leg same-player containment RFQ quotes appear in `data/real_kalshi_combos.jsonl`, re-run pair2 arms as primary; condition the gap frontier on PBP shot-type (pull-up vs catch-and-shoot) once multi-season player PBP is available.

## Artifacts
- Script: `fbq649_fbq625_c1_pts_tpm_containment_gap_frontier_and_stacked_chains.py`
- Metrics JSON: `fbq649_fbq625_c1_pts_tpm_containment_gap_frontier_and_stacked_chains.json`
- Report MD: `fbq649_fbq625_c1_pts_tpm_containment_gap_frontier_and_stacked_chains.md`
- Per-row F3 OOS predictions: `fbq649_fbq625_c1_pts_tpm_containment_gap_frontier_and_stacked_chains_preds.parquet`
