# FBQ-767 — Quantile Boosting on Opportunity Quality and Hidden Luck

Generated: 2026-12-27T02:03:45Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=1000 clustered bootstrap

Research only. Read-only derived parquet/pkl/json inputs; zero SQLite writes; no live wiring, bets, APIs, secrets or live processes. CoS-064 guardrails: real-vig `consensus_main` only (`translated_main_fair` used=0), ET `slate_date` joins, full F3 Dec-2026 coverage gate, spread<=0.05, DNP excluded, exact Kalshi ceil fee `ceil(7*p*(1-p))/100`, no maker-ROI claim.

## 1. Coverage & guardrails
- Historical NBA props real-vig panel: rows=72,946, seasons={'2023': 24521, '2024': 24979, '2025': 23446}, gids=1284; NO-leg join match=0.9934; spread<=0.05; Nov 28-29 excluded.
- Global F3 audit: quote files=538, pregame rows=3,106,890, unique legs=69,215, ET dates=25 (2026-12-03..2026-12-27); results rows=31,540, settled=31,153; gate(15+ dates, 23k+ legs)=True.
- F3 NBA panel: rows=1,867 (YES=938, NO=929), ET dates=17, Nov28-29 rows=0; main line chosen from all valid pregame quotes before outcome join (main-quote rows=12,362, settled main-line rows=1,867); translated_main_fair used=0; no maker-ROI claim (shadow_sim dates=10 < 15 diagnostic only).

## 2. H1 — Separated opportunity vs conversion-luck features on monotonic GBDT
| Fold | Model | Baseline | n | dBrier_improve | CI_date | CI_gid | dLogLoss_improve | q_BH | p_Holm |
|---|---|---|---:|---:|---|---|---:|---:|---:|
| F1 | M_PARENT_LOGIT | B1_market_close | 24,979 | -0.00001 | [-0.00029, +0.00026] | [-0.00030, +0.00027] | -0.00001 | 1.000 | 1.000 |
| F1 | M_PARENT_GBDT | B1_market_close | 24,979 | -0.00319 | [-0.00387, -0.00253] | [-0.00394, -0.00246] | -0.00654 | 0.000 | 0.000 |
| F1 | M_PARENT_GBDT | M_PARENT_LOGIT | 24,979 | -0.00318 | [-0.00390, -0.00245] | [-0.00391, -0.00245] | -0.00653 | 0.000 | 0.000 |
| F1 | M_COMP_GBDT | B1_market_close | 24,979 | -0.00354 | [-0.00430, -0.00285] | [-0.00431, -0.00279] | -0.00735 | 0.000 | 0.000 |
| F1 | M_COMP_GBDT | M_PARENT_LOGIT | 24,979 | -0.00352 | [-0.00434, -0.00282] | [-0.00432, -0.00279] | -0.00734 | 0.000 | 0.000 |
| F1 | M_SEP_LOGIT | B1_market_close | 24,979 | -0.00102 | [-0.00156, -0.00047] | [-0.00164, -0.00034] | -0.00215 | 0.010 | 0.244 |
| F1 | M_SEP_LOGIT | M_PARENT_LOGIT | 24,979 | -0.00100 | [-0.00156, -0.00048] | [-0.00164, -0.00036] | -0.00214 | 0.000 | 0.000 |
| F1 | M_SEP_GBDT | B1_market_close | 24,979 | -0.00316 | [-0.00387, -0.00244] | [-0.00390, -0.00239] | -0.00667 | 0.000 | 0.000 |
| F1 | M_SEP_GBDT | M_PARENT_LOGIT | 24,979 | -0.00315 | [-0.00392, -0.00240] | [-0.00395, -0.00233] | -0.00665 | 0.000 | 0.000 |
| F2 | M_PARENT_LOGIT | B1_market_close | 23,446 | +0.00015 | [-0.00013, +0.00044] | [-0.00012, +0.00043] | +0.00032 | 0.449 | 1.000 |
| F2 | M_PARENT_GBDT | B1_market_close | 23,446 | -0.00196 | [-0.00254, -0.00135] | [-0.00254, -0.00134] | -0.00403 | 0.000 | 0.000 |
| F2 | M_PARENT_GBDT | M_PARENT_LOGIT | 23,446 | -0.00211 | [-0.00268, -0.00155] | [-0.00264, -0.00154] | -0.00435 | 0.000 | 0.000 |
| F2 | M_COMP_GBDT | B1_market_close | 23,446 | -0.00191 | [-0.00251, -0.00134] | [-0.00255, -0.00129] | -0.00395 | 0.000 | 0.000 |
| F2 | M_COMP_GBDT | M_PARENT_LOGIT | 23,446 | -0.00207 | [-0.00273, -0.00144] | [-0.00273, -0.00137] | -0.00427 | 0.000 | 0.000 |
| F2 | M_SEP_LOGIT | B1_market_close | 23,446 | -0.00063 | [-0.00112, -0.00014] | [-0.00114, -0.00013] | -0.00134 | 0.037 | 0.928 |
| F2 | M_SEP_LOGIT | M_PARENT_LOGIT | 23,446 | -0.00079 | [-0.00125, -0.00031] | [-0.00125, -0.00029] | -0.00166 | 0.000 | 0.000 |
| F2 | M_SEP_GBDT | B1_market_close | 23,446 | -0.00146 | [-0.00208, -0.00082] | [-0.00207, -0.00088] | -0.00300 | 0.000 | 0.000 |
| F2 | M_SEP_GBDT | M_PARENT_LOGIT | 23,446 | -0.00161 | [-0.00222, -0.00099] | [-0.00221, -0.00100] | -0.00332 | 0.000 | 0.000 |
| F3 | M_PARENT_LOGIT | Kalshi_mid | 938 | +0.00004 | [-0.00062, +0.00086] | [-0.00080, +0.00097] | -0.00001 | 1.000 | 1.000 |
| F3 | M_PARENT_GBDT | Kalshi_mid | 938 | -0.00065 | [-0.00179, +0.00063] | [-0.00244, +0.00128] | -0.00129 | 0.623 | 1.000 |
| F3 | M_PARENT_GBDT | M_PARENT_LOGIT | 938 | -0.00069 | [-0.00195, +0.00066] | [-0.00235, +0.00106] | -0.00129 | 0.590 | 1.000 |
| F3 | M_COMP_GBDT | Kalshi_mid | 938 | -0.00077 | [-0.00267, +0.00133] | [-0.00311, +0.00153] | -0.00225 | 0.633 | 1.000 |
| F3 | M_COMP_GBDT | M_PARENT_LOGIT | 938 | -0.00081 | [-0.00280, +0.00118] | [-0.00281, +0.00120] | -0.00224 | 0.584 | 1.000 |
| F3 | M_SEP_LOGIT | Kalshi_mid | 938 | -0.00122 | [-0.00397, +0.00130] | [-0.00389, +0.00137] | -0.00297 | 0.509 | 1.000 |
| F3 | M_SEP_LOGIT | M_PARENT_LOGIT | 938 | -0.00126 | [-0.00345, +0.00069] | [-0.00333, +0.00088] | -0.00296 | 0.387 | 1.000 |
| F3 | M_SEP_GBDT | Kalshi_mid | 938 | -0.00228 | [-0.00509, +0.00064] | [-0.00481, +0.00033] | -0.00528 | 0.213 | 1.000 |
| F3 | M_SEP_GBDT | M_PARENT_LOGIT | 938 | -0.00231 | [-0.00479, +0.00004] | [-0.00471, +0.00010] | -0.00528 | 0.124 | 1.000 |

## 3. H2 — Quantile GBDT tail predictions vs mean predictions
| Fold | Comparison | n | dBrier_improve | CI_date | CI_gid | dLogLoss_improve | q_BH |
|---|---|---:|---:|---|---|---:|---:|
| F1 | F1_quantile_vs_M_SEP_GBDT_mean_all | 24,979 | +0.00131 | [+0.00069, +0.00196] | [+0.00068, +0.00196] | +0.00275 | 0.000 |
| F1 | F1_quantile_vs_mean_reg_gbdt_all | 24,979 | +0.00067 | [+0.00012, +0.00120] | [+0.00017, +0.00122] | +0.00137 | 0.033 |
| F1 | F1_quantile_vs_M_PARENT_LOGIT_all | 24,979 | -0.00184 | [-0.00240, -0.00127] | [-0.00237, -0.00125] | -0.00390 | 0.000 |
| F1 | F1_quantile_vs_market_all | 24,979 | -0.00185 | [-0.00240, -0.00129] | [-0.00238, -0.00127] | -0.00391 | 0.000 |
| F1 | F1_quantile_NO_vs_market | 24,800 | -0.00170 | [-0.00224, -0.00110] | [-0.00226, -0.00119] | -0.00353 | 0.000 |
| F1 | F1_M_SEP_GBDT_NO_vs_market | 24,800 | -0.00314 | [-0.00386, -0.00239] | [-0.00393, -0.00237] | -0.00659 | 0.000 |
| F1 | F1_quantile_NO_vs_mean | 24,800 | +0.00144 | [+0.00085, +0.00203] | [+0.00077, +0.00209] | +0.00306 | 0.000 |
| F1 | F1_NO_hidden_upside_auc | 24,800 | +0.00000 | n/a | n/a | +0.00000 | 1.000 |
| F2 | F2_quantile_vs_M_SEP_GBDT_mean_all | 23,446 | +0.00084 | [+0.00033, +0.00135] | [+0.00030, +0.00139] | +0.00172 | 0.005 |
| F2 | F2_quantile_vs_mean_reg_gbdt_all | 23,446 | +0.00039 | [-0.00008, +0.00086] | [-0.00010, +0.00090] | +0.00079 | 0.223 |
| F2 | F2_quantile_vs_M_PARENT_LOGIT_all | 23,446 | -0.00077 | [-0.00125, -0.00027] | [-0.00120, -0.00028] | -0.00160 | 0.005 |
| F2 | F2_quantile_vs_market_all | 23,446 | -0.00062 | [-0.00115, -0.00014] | [-0.00105, -0.00018] | -0.00128 | 0.033 |
| F2 | F2_quantile_NO_vs_market | 23,284 | -0.00059 | [-0.00107, -0.00012] | [-0.00104, -0.00011] | -0.00120 | 0.040 |
| F2 | F2_M_SEP_GBDT_NO_vs_market | 23,284 | -0.00149 | [-0.00214, -0.00085] | [-0.00211, -0.00086] | -0.00305 | 0.000 |
| F2 | F2_quantile_NO_vs_mean | 23,284 | +0.00090 | [+0.00040, +0.00139] | [+0.00032, +0.00145] | +0.00185 | 0.005 |
| F2 | F2_NO_hidden_upside_auc | 23,284 | +0.00000 | n/a | n/a | +0.00000 | 1.000 |
| F3 | F3_quantile_vs_M_SEP_GBDT_mean_all | 938 | -0.01253 | [-0.01889, -0.00524] | [-0.01858, -0.00657] | -0.02831 | 0.005 |
| F3 | F3_quantile_vs_mean_reg_gbdt_all | 938 | +0.00571 | [+0.00195, +0.00848] | [+0.00245, +0.00851] | +0.01166 | 0.005 |
| F3 | F3_quantile_vs_M_PARENT_LOGIT_all | 938 | -0.01484 | [-0.02013, -0.00825] | [-0.02053, -0.00943] | -0.03359 | 0.000 |
| F3 | F3_quantile_vs_market_all | 938 | -0.01480 | [-0.01946, -0.00857] | [-0.02043, -0.00946] | -0.03360 | 0.000 |
| F3 | F3_NO_hidden_upside_auc | 929 | +0.00000 | n/a | n/a | +0.00000 | 1.000 |
| F3 | F3_quantile_NO_vs_mid | 929 | -0.01413 | [-0.01875, -0.00847] | [-0.01952, -0.00902] | +0.00000 | 0.000 |
| F3 | F3_quantile_NO_vs_mean | 929 | -0.01182 | [-0.01807, -0.00521] | [-0.01839, -0.00599] | -0.02641 | 0.000 |

## 4. H3 — Conditional-on-price slope: opportunity vs conversion disagreement
| Fold | Test | n | beta_opp | beta_conv | delta(opp-conv) | CI_delta_date | CI_delta_gid | p_delta_cons | q_BH |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| F1 | full_opp_vs_conv | 24,979 | +0.5555 | +0.5223 | +0.0332 | [-1.61029, +1.67671] | [-1.64337, +1.70980] | 0.4845 | 1.000 |
| F1 | pbp_opp_vs_pbp_conv | 24,979 | +1.7208 | -0.7534 | +2.4742 | [-0.53154, +5.48003] | [-0.46523, +5.41372] | 0.0533 | 1.000 |
| F2 | full_opp_vs_conv | 23,446 | +0.4599 | +0.3102 | +0.1497 | [-1.81478, +2.11412] | [-1.97128, +2.27062] | 0.4450 | 1.000 |
| F2 | pbp_opp_vs_pbp_conv | 23,446 | -0.3210 | +1.2035 | -1.5245 | [-5.39446, +2.34542] | [-5.23222, +2.18317] | 0.7899 | 1.000 |
| F3 | full_opp_vs_conv | 938 | -1.3363 | +3.0674 | -4.4037 | [-14.82006, +6.01258] | [-16.31968, +7.51219] | 0.7963 | 1.000 |
| F3 | pbp_opp_vs_pbp_conv | 938 | -1.8987 | +3.7022 | -5.6009 | [-46.85017, +35.64845] | [-39.03364, +27.83191] | 0.6287 | 1.000 |

## 5. H4 — Price-band-specific shrinkage gate vs global weight
| Fold | Test | n | dBrier_improve vs global | CI_date | CI_gid | q_BH |
|---|---|---:|---:|---|---|---:|
| F1 | F1_band_vs_global | 24,979 | -0.00000 | [-0.00000, +0.00000] | [-0.00000, +0.00000] | 0.623 |
| F1 | F1_band_vs_unshrunk | 24,979 | +0.00321 | [+0.00262, +0.00381] | [+0.00257, +0.00383] | 0.000 |
| F1 | F1_band_vs_market | 24,979 | +0.00005 | [-0.00007, +0.00018] | [-0.00007, +0.00018] | 0.581 |
| F2 | F2_band_vs_global | 23,446 | -0.00003 | [-0.00005, -0.00000] | [-0.00005, -0.00000] | 0.095 |
| F2 | F2_band_vs_unshrunk | 23,446 | +0.00151 | [+0.00094, +0.00205] | [+0.00099, +0.00205] | 0.000 |
| F2 | F2_band_vs_market | 23,446 | +0.00005 | [-0.00004, +0.00013] | [-0.00003, +0.00012] | 0.426 |
| F3 | F3_band_vs_global | 938 | -0.00001 | [-0.00004, +0.00002] | [-0.00004, +0.00002] | 0.623 |
| F3 | F3_band_vs_unshrunk | 938 | +0.00216 | [-0.00028, +0.00451] | [-0.00003, +0.00430] | 0.158 |
| F3 | F3_band_vs_market | 938 | -0.00011 | [-0.00056, +0.00036] | [-0.00051, +0.00029] | 0.732 |

### Primary-model fee-adjusted ROI (real asks, exact ceil fee)
| Fold | Cell | n | hit | avg_ask | ROI_net_fee | CI_date | CI_gid | $staked | $P/L |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| F1 | all | 24,979 | 0.4772 | 0.5261 | -0.1292 | [-0.14076, -0.11787] | [-0.14111, -0.11720] | 13640.0 | -1721.0 |
| F1 | model_edge_pos | 5,045 | 0.4878 | 0.5347 | -0.1237 | [-0.14945, -0.09786] | [-0.15045, -0.09657] | 2798.5 | -337.5 |
| F1 | ask_35_70 | 24,644 | 0.4792 | 0.5281 | -0.1275 | [-0.13729, -0.11548] | [-0.13961, -0.11658] | 13508.5 | -1699.5 |
| F1 | edge_35_70 | 5,010 | 0.4888 | 0.5356 | -0.1226 | [-0.14715, -0.09628] | [-0.14934, -0.09596] | 2783.5 | -334.5 |
| F2 | all | 23,446 | 0.4762 | 0.5263 | -0.1303 | [-0.14396, -0.11842] | [-0.14331, -0.11762] | 12808.1 | -1643.1 |
| F2 | model_edge_pos | 3,292 | 0.4866 | 0.5310 | -0.1204 | [-0.15553, -0.08824] | [-0.15271, -0.08742] | 1813.9 | -211.9 |
| F2 | ask_35_70 | 23,230 | 0.4773 | 0.5272 | -0.1297 | [-0.14230, -0.11595] | [-0.14255, -0.11630] | 12710.5 | -1623.5 |
| F2 | edge_35_70 | 3,284 | 0.4866 | 0.5307 | -0.1199 | [-0.15262, -0.08624] | [-0.15167, -0.08802] | 1808.5 | -210.5 |
| F3 | all | 938 | 0.4446 | 0.4574 | -0.0891 | [-0.17878, -0.00759] | [-0.16482, -0.01972] | 447.4 | -30.4 |
| F3 | model_edge_pos | 141 | 0.4468 | 0.4932 | -0.1344 | [-0.31914, +0.10484] | [-0.31595, +0.06497] | 72.3 | -9.3 |
| F3 | ask_35_70 | 662 | 0.4879 | 0.4972 | -0.0625 | [-0.11157, -0.00737] | [-0.14104, +0.01470] | 342.4 | -19.4 |
| F3 | edge_35_70 | 115 | 0.4435 | 0.5039 | -0.1481 | [-0.31832, +0.01572] | [-0.32272, +0.03342] | 60.3 | -9.2 |

## 6. Feature discovery candidates (t2735u) — strict WF OOS, BH/Holm
| Fold | Candidate | n | dBrier_improve | CI_date | CI_gid | q_BH | p_Holm |
|---|---|---:|---:|---|---|---:|---:|
| F1 | c_pbp_opp_trend | 24,979 | +0.00008 | [-0.00006, +0.00023] | [-0.00004, +0.00022] | 0.401 | 1.000 |
| F1 | c_pbp_conv_luck | 24,979 | +0.00003 | [-0.00004, +0.00010] | [-0.00005, +0.00010] | 0.623 | 1.000 |
| F1 | c_pbp_interact | 24,979 | +0.00002 | [-0.00007, +0.00011] | [-0.00008, +0.00012] | 0.773 | 1.000 |
| F1 | c_pbp_shot_diet_share | 24,979 | +0.00002 | [-0.00002, +0.00005] | [-0.00002, +0.00005] | 0.535 | 1.000 |
| F1 | c_box_luck_vol | 24,979 | +0.00006 | [-0.00003, +0.00015] | [-0.00003, +0.00014] | 0.387 | 1.000 |
| F1 | c_pts_luck_vol | 24,979 | -0.00000 | [-0.00009, +0.00007] | [-0.00009, +0.00008] | 1.000 | 1.000 |
| F1 | c_rotation_fragility | 24,979 | -0.00010 | [-0.00020, +0.00001] | [-0.00021, +0.00001] | 0.202 | 1.000 |
| F1 | c_min_trend_vol | 24,979 | -0.00001 | [-0.00008, +0.00005] | [-0.00008, +0.00005] | 0.856 | 1.000 |
| F1 | c_fatigue_load | 24,979 | +0.00001 | [-0.00001, +0.00004] | [-0.00001, +0.00004] | 0.449 | 1.000 |
| F1 | c_mkt_width_edge | 24,979 | -0.00006 | [-0.00015, +0.00001] | [-0.00015, +0.00002] | 0.233 | 1.000 |
| F1 | c_line_gap_vol | 24,979 | +0.00000 | [-0.00002, +0.00002] | [-0.00002, +0.00002] | 1.000 | 1.000 |
| F1 | c_opp_minus_luck | 24,979 | +0.00003 | [-0.00008, +0.00012] | [-0.00007, +0.00013] | 0.732 | 1.000 |
| F2 | c_pbp_opp_trend | 23,446 | -0.00010 | [-0.00022, +0.00002] | [-0.00022, +0.00001] | 0.190 | 1.000 |
| F2 | c_pbp_conv_luck | 23,446 | +0.00001 | [-0.00009, +0.00009] | [-0.00008, +0.00010] | 0.953 | 1.000 |
| F2 | c_pbp_interact | 23,446 | -0.00002 | [-0.00012, +0.00008] | [-0.00011, +0.00008] | 0.815 | 1.000 |
| F2 | c_pbp_shot_diet_share | 23,446 | +0.00003 | [-0.00002, +0.00009] | [-0.00002, +0.00009] | 0.387 | 1.000 |
| F2 | c_box_luck_vol | 23,446 | -0.00007 | [-0.00017, +0.00004] | [-0.00018, +0.00005] | 0.428 | 1.000 |
| F2 | c_pts_luck_vol | 23,446 | -0.00002 | [-0.00008, +0.00003] | [-0.00007, +0.00002] | 0.511 | 1.000 |
| F2 | c_rotation_fragility | 23,446 | +0.00006 | [-0.00000, +0.00012] | [-0.00000, +0.00012] | 0.133 | 1.000 |
| F2 | c_min_trend_vol | 23,446 | -0.00001 | [-0.00006, +0.00004] | [-0.00006, +0.00003] | 0.732 | 1.000 |
| F2 | c_fatigue_load | 23,446 | -0.00000 | [-0.00003, +0.00002] | [-0.00003, +0.00002] | 1.000 | 1.000 |
| F2 | c_mkt_width_edge | 23,446 | -0.00002 | [-0.00007, +0.00003] | [-0.00007, +0.00003] | 0.623 | 1.000 |
| F2 | c_line_gap_vol | 23,446 | -0.00002 | [-0.00005, +0.00001] | [-0.00004, +0.00001] | 0.420 | 1.000 |
| F2 | c_opp_minus_luck | 23,446 | -0.00000 | [-0.00009, +0.00008] | [-0.00007, +0.00008] | 1.000 | 1.000 |

## 7. Multiplicity & verdict
- Formal tests=101, BH<=0.05=45, Holm<=0.05=35.
- Gates: H1=False, H2=True (risk_vs_mean={'F1': True, 'F2': True}, beats_parent_or_market={'F1': False, 'F2': False}), H3=False, H4=False; ROI gate F1/F2/F3={'F1': False, 'F2': False, 'F3': False}; EDGE=False; DEPLOYABLE_FIX=False.
- Interpretation: H2 tail separation is supported over the mean GBDT for NO-leg hidden-upside risk in F1/F2, but the quantile predictions lose to M_PARENT_LOGIT and market baselines in both folds and fail F3; H1 separated GBDT/logit also loses to parent and market. H3/H4 conditional and band-gate hypotheses are not supported after BH correction. Hence NO EDGE and no DEPLOYABLE_FIX.
- Frozen evaluator (F3 primary vs Kalshi mid): ran=True; metrics={"n": 938, "brier_model": 0.2168315835522254, "brier_market": 0.21455628997867804, "log_loss": 0.6229751967022197, "roi_post_fee": -0.06461589099171627}.

### Strongest counterarguments tested
- H1/H2: combined composites or mean predictions may already capture all signal; the separated/tail GBDT must beat both parent and market OOS with clustered CIs and BH q<=0.05. Results above are the direct answer.
- H3/H4: apparent conditional slope could be price-band calibration illusion and optimal shrinkage could be trivial shrink-to-market; tested with cluster-robust slopes, prior-season-only weight fitting, and direct dual-baseline benchmark.

## 8. Artifacts
- Script: `research/freebuff_runs/fbq767_ml_quantile_opportunity_luck_features.py`; JSON: `research/freebuff_runs/fbq767_ml_quantile_opportunity_luck_features.json`; report: `research/freebuff_runs/fbq767_ml_quantile_opportunity_luck_features.md`; per-row OOS predictions written=49363 rows, deleted_non_winner=True (disk hygiene).
