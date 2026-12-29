# FBQ-643 — Double-ML Orthogonalized Residual Boosting Over logit(B1_market_close)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research-only offline study. Zero live wiring. Every candidate feature is orthogonalized against logit(market) on the training fold only before fitting ORTH_RIDGE / ORTH_LGBM / ORTH_MLP; RAW_LGBM is an un-orthogonalized ablation. B=2000 game- and ET-date-clustered bootstrap CIs; BH and Holm multiplicity correction across all formal cells.

## 1. Coverage & guardrail audit
- **NBA historical real-vig rows**: 146,292, games=1284, seasons=['2023-24', '2024-25', '2025-26'], dates=['2023-10-24', '2026-04-12'].
- **NHL historical real-vig rows**: 20,102, games=290, seasons=['2023-24', '2024-25', '2025-26'], dates=['2023-10-10', '2026-04-16'].
- **NFL historical real-vig rows**: 81,562, games=558, seasons=['2023-24', '2024-25', '2025-26'], dates=['2023-09-07', '2026-01-04'].
- **NCAAB historical real-vig rows**: 67,332, games=11334, seasons=['2024-25', '2025-26'], dates=['2024-11-04', '2026-04-06'].
- `translated_main_fair` rows used in any formal F1/F2 claim: **0** (audited rows present in legs: NBA 631,421, all excluded). NBA uses real-vig `consensus_main`; NHL/NFL use real-vig `book_contract`; NCAAB uses real-vig `book_game_contract`.
- Historical Kalshi mid availability: **False** (quote_time_log starts 2026-12-03; F1/F2 carry close fair only).
- F3 Dec-2026 `quote_time_log` + `results.jsonl` real Kalshi bids/asks (spread<=0.05, pregame, valid, ET `slate_date`): **57,456 ticker-sides**, 28,844 tickers, 933 games, **20 ET dates** (2026-12-03 00:00:00..2026-12-25 00:00:00). Gate >=15 dates & >=23k legs: **True**.
- F3 nearest-T-60 panel: 55,788 rows, 933 games, 20 ET dates; by sport {'NBA': 26294, 'NCAAB': 25274, 'NHL': 4220}. Scalar/DNP excluded: results `scalar`=365, `results_scalar_sv` rows=92. ET conversion from UTC timestamps; Nov 28-29 excluded.
- Leakage audit (FBQ-077 provenance): NFL `f_route` (same-game snap_pct * team_pass_rate) excluded and replaced by prior `route_proxy_ewm5`; NCAAB `f_tempo` (same-game) excluded and replaced by pregame `f_pred_tempo`; zero same-game features used in any model.
- `odds_hist.db` read-only audit: opened `?mode=ro` only; tables events/prop_lines are sportsbook prop lines (2023-09..2026-10), not Kalshi mid; no writes.

## 2. Double-ML orthogonalization audit
| Sport | Fold | Features | Mean R2 X_j ~ poly(logit_mkt) | Top collinear features (R2) |
|---|---|---:|---:|---|
| NBA | F1 | 44 | 0.055 | ask_gap(0.87), alt_implied_hit(0.22), prior_hit(0.17) |
| NBA | F2 | 44 | 0.055 | ask_gap(0.86), alt_implied_hit(0.22), prior_hit(0.19) |
| NHL | F1 | 40 | 0.088 | ask_gap(0.81), z_hit(0.76), logit_pmf(0.74) |
| NHL | F2 | 40 | 0.077 | ask_gap(0.83), z_hit(0.68), logit_pmf(0.67) |
| NFL | F1 | 28 | 0.040 | ask_gap(0.86), line_vs_modal(0.12), line_ewm_gap(0.05) |
| NFL | F2 | 28 | 0.039 | ask_gap(0.83), line_vs_modal(0.12), line_ewm_gap(0.04) |
| NCAAB | F2 | 18 | 0.060 | ask_gap(0.32), is_ml(0.25), side_no(0.18) |
| NBA | F3_train25-26 | 26 | 0.084 | ask_gap(0.87), prior_hit(0.19), logit_pmf(0.19) |
| NHL | F3_train25-26 | 40 | 0.067 | ask_gap(0.94), logit_pmf(0.51), z_hit(0.38) |

## 3. Historical F1/F2 OOS vs B1_market_close (real-vig close)
| Sport | Fold | Model | n | Brier delta | LL delta | Brier CI (gid / date) | LL CI (gid / date) | p_Brier | p_LL | q_BH(Brier) |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|
| NBA | F1 | ORTH_RIDGE | 50032 | -0.00015 | -0.00032 | [-0.00046,+0.00015] / [-0.00046,+0.00015] | [-0.00094,+0.00029] / [-0.00095,+0.00030] | 0.1674 | 0.1639 | 1.0 |
| NBA | F1 | ORTH_MLP | 50032 | +0.00191 | +0.00405 | [+0.00148,+0.00237] / [+0.00145,+0.00239] | [+0.00315,+0.00501] / [+0.00310,+0.00507] | 1.0000 | 1.0000 | 1.0 |
| NBA | F1 | ORTH_LGBM | 50032 | -0.00004 | -0.00009 | [-0.00034,+0.00024] / [-0.00034,+0.00026] | [-0.00068,+0.00050] / [-0.00070,+0.00054] | 0.3933 | 0.3958 | 1.0 |
| NBA | F1 | RAW_LGBM | 50032 | +0.00017 | +0.00046 | [-0.00016,+0.00050] / [-0.00013,+0.00049] | [-0.00024,+0.00115] / [-0.00018,+0.00113] | 0.8596 | 0.9170 | 1.0 |
| NBA | F2 | ORTH_RIDGE | 47096 | -0.00032 | -0.00065 | [-0.00061,-0.00002] / [-0.00060,-0.00003] | [-0.00124,-0.00003] / [-0.00123,-0.00006] | 0.0215 | 0.0210 | 0.3712429499535946 |
| NBA | F2 | ORTH_MLP | 47096 | +0.00065 | +0.00134 | [+0.00019,+0.00110] / [+0.00019,+0.00111] | [+0.00040,+0.00229] / [+0.00039,+0.00230] | 0.9970 | 0.9970 | 1.0 |
| NBA | F2 | ORTH_LGBM | 47096 | -0.00038 | -0.00078 | [-0.00065,-0.00010] / [-0.00065,-0.00009] | [-0.00133,-0.00021] / [-0.00133,-0.00017] | 0.0070 | 0.0080 | 0.3712429499535946 |
| NBA | F2 | RAW_LGBM | 47096 | -0.00028 | -0.00055 | [-0.00053,-0.00002] / [-0.00055,-0.00000] | [-0.00107,-0.00002] / [-0.00111,+0.00002] | 0.0250 | 0.0330 | 0.3712429499535946 |
| NHL | F1 | ORTH_RIDGE | 6016 | -0.00029 | -0.00054 | [-0.00143,+0.00082] / [-0.00139,+0.00089] | [-0.00288,+0.00179] / [-0.00282,+0.00192] | 0.3173 | 0.3348 | 1.0 |
| NHL | F1 | ORTH_MLP | 6016 | +0.00670 | +0.01486 | [+0.00480,+0.00861] / [+0.00479,+0.00874] | [+0.01067,+0.01904] / [+0.01084,+0.01936] | 1.0000 | 1.0000 | 1.0 |
| NHL | F1 | ORTH_LGBM | 6016 | +0.00089 | +0.00192 | [-0.00033,+0.00207] / [-0.00028,+0.00209] | [-0.00062,+0.00438] / [-0.00048,+0.00440] | 0.9280 | 0.9375 | 1.0 |
| NHL | F1 | RAW_LGBM | 6016 | +0.00018 | +0.00059 | [-0.00128,+0.00159] / [-0.00127,+0.00167] | [-0.00249,+0.00357] / [-0.00249,+0.00373] | 0.5952 | 0.6572 | 1.0 |
| NHL | F2 | ORTH_RIDGE | 6124 | -0.00079 | -0.00168 | [-0.00149,-0.00001] / [-0.00153,-0.00003] | [-0.00310,-0.00005] / [-0.00319,-0.00011] | 0.0250 | 0.0215 | 0.3712429499535946 |
| NHL | F2 | ORTH_MLP | 6124 | +0.00240 | +0.00488 | [+0.00090,+0.00381] / [+0.00089,+0.00377] | [+0.00179,+0.00781] / [+0.00178,+0.00776] | 1.0000 | 0.9995 | 1.0 |
| NHL | F2 | ORTH_LGBM | 6124 | -0.00094 | -0.00196 | [-0.00200,+0.00011] / [-0.00207,+0.00017] | [-0.00414,+0.00018] / [-0.00427,+0.00034] | 0.0465 | 0.0445 | 0.4833583208395802 |
| NHL | F2 | RAW_LGBM | 6124 | +0.00001 | -0.00004 | [-0.00118,+0.00128] / [-0.00128,+0.00123] | [-0.00247,+0.00262] / [-0.00267,+0.00249] | 0.5132 | 0.4908 | 1.0 |
| NFL | F1 | ORTH_RIDGE | 27136 | +0.00011 | +0.00023 | [-0.00006,+0.00029] / [-0.00007,+0.00032] | [-0.00018,+0.00062] / [-0.00018,+0.00068] | 0.9035 | 0.8766 | 1.0 |
| NFL | F1 | ORTH_MLP | 27136 | +0.01363 | +0.03173 | [+0.01039,+0.01678] / [+0.01111,+0.01635] | [+0.02480,+0.03880] / [+0.02605,+0.03752] | 1.0000 | 1.0000 | 1.0 |
| NFL | F1 | ORTH_LGBM | 27136 | -0.00010 | -0.00021 | [-0.00079,+0.00064] / [-0.00092,+0.00072] | [-0.00162,+0.00130] / [-0.00187,+0.00148] | 0.4043 | 0.4018 | 1.0 |
| NFL | F1 | RAW_LGBM | 27136 | -0.00019 | -0.00034 | [-0.00053,+0.00016] / [-0.00045,+0.00008] | [-0.00110,+0.00042] / [-0.00091,+0.00026] | 0.1399 | 0.1899 | 1.0 |
| NFL | F2 | ORTH_RIDGE | 29168 | -0.00002 | -0.00003 | [-0.00006,+0.00003] / [-0.00005,+0.00002] | [-0.00011,+0.00006] / [-0.00011,+0.00005] | 0.2289 | 0.2499 | 1.0 |
| NFL | F2 | ORTH_MLP | 29168 | +0.00779 | +0.01691 | [+0.00522,+0.01052] / [+0.00518,+0.01044] | [+0.01150,+0.02258] / [+0.01138,+0.02250] | 1.0000 | 1.0000 | 1.0 |
| NFL | F2 | ORTH_LGBM | 29168 | -0.00006 | -0.00012 | [-0.00073,+0.00060] / [-0.00089,+0.00073] | [-0.00147,+0.00123] / [-0.00178,+0.00148] | 0.4613 | 0.4628 | 1.0 |
| NFL | F2 | RAW_LGBM | 29168 | +0.00007 | +0.00014 | [-0.00013,+0.00026] / [-0.00014,+0.00029] | [-0.00025,+0.00052] / [-0.00028,+0.00055] | 0.7556 | 0.7496 | 1.0 |
| NCAAB | F2 | ORTH_RIDGE | 33432 | +0.00004 | -0.00012 | [-0.00011,+0.00020] / [-0.00010,+0.00018] | [-0.00065,+0.00040] / [-0.00063,+0.00037] | 0.7261 | 0.3323 | 1.0 |
| NCAAB | F2 | ORTH_MLP | 33432 | +0.00102 | +0.00235 | [+0.00063,+0.00141] / [+0.00062,+0.00147] | [+0.00148,+0.00324] / [+0.00147,+0.00334] | 1.0000 | 1.0000 | 1.0 |
| NCAAB | F2 | ORTH_LGBM | 33432 | +0.00009 | +0.00013 | [-0.00012,+0.00030] / [-0.00010,+0.00029] | [-0.00031,+0.00056] / [-0.00027,+0.00054] | 0.8181 | 0.7361 | 1.0 |
| NCAAB | F2 | RAW_LGBM | 33432 | +0.00024 | +0.00111 | [+0.00007,+0.00043] / [+0.00006,+0.00043] | [+0.00063,+0.00158] / [+0.00059,+0.00166] | 0.9960 | 1.0000 | 1.0 |

Negative deltas mean the model beats B1_market_close. NCAAB F1 is not estimable (no 2023-24 real-vig NCAAB panel). NFL local real-vig market closes cover 2023-2025 three seasons (2020-2022 prop market closes are absent locally), so NFL uses the full available multi-season chronological expanding WF F1/F2.

## 4. F3 Dec-2026 real Kalshi asks (nearest T-60, ET slate_date)
| Sport | Model | n | dates | vs Kalshi mid dBrier (CI) | vs Kalshi mid dLL (CI) | p_Brier | p_LL | vs B1 real ask dBrier (CI) | vs B1 real ask dLL (CI) |
|---|---|---:|---:|---|---|---:|---:|---|---|
| NBA | ORTH_RIDGE | 23158 | 17 | +0.00051 (+0.00012,+0.00090) | +0.00246 (+0.00118,+0.00372) | 0.9925 | 1.0000 | +0.00044 (+0.00006,+0.00083) | +0.00210 (+0.00086,+0.00334) |
| NBA | ORTH_MLP | 23158 | 17 | +0.01059 (+0.00926,+0.01177) | +0.03272 (+0.02877,+0.03649) | 1.0000 | 1.0000 | +0.01052 (+0.00929,+0.01167) | +0.03236 (+0.02866,+0.03611) |
| NBA | ORTH_LGBM | 23158 | 17 | -0.00007 (-0.00033,+0.00020) | -0.00016 (-0.00090,+0.00062) | 0.3038 | 0.3348 | -0.00014 (-0.00041,+0.00012) | -0.00052 (-0.00130,+0.00024) |
| NBA | RAW_LGBM | 23158 | 17 | +0.04986 (+0.04651,+0.05300) | +0.12839 (+0.11863,+0.13745) | 1.0000 | 1.0000 | +0.04979 (+0.04634,+0.05297) | +0.12803 (+0.11805,+0.13746) |
| NHL | ORTH_RIDGE | 3381 | 14 | +0.00621 (+0.00271,+0.01033) | +0.03093 (+0.01630,+0.04715) | 0.9990 | 1.0000 | +0.00613 (+0.00263,+0.01052) | +0.03052 (+0.01600,+0.04801) |
| NHL | ORTH_MLP | 3381 | 14 | +0.11396 (+0.10748,+0.12203) | +0.30322 (+0.29089,+0.31791) | 1.0000 | 1.0000 | +0.11388 (+0.10726,+0.12172) | +0.30281 (+0.28974,+0.31724) |
| NHL | ORTH_LGBM | 3381 | 14 | +0.00280 (+0.00102,+0.00527) | +0.00728 (+0.00207,+0.01469) | 0.9995 | 0.9975 | +0.00272 (+0.00093,+0.00535) | +0.00687 (+0.00161,+0.01467) |
| NHL | RAW_LGBM | 3381 | 14 | +0.04187 (+0.03603,+0.04749) | +0.10592 (+0.08974,+0.12153) | 1.0000 | 1.0000 | +0.04179 (+0.03560,+0.04769) | +0.10551 (+0.08856,+0.12217) |

## 5. F3 real-ask taker ROI arms (exact ceil fees; H29 1.0854 RFQ cut N/A for singles)
| Sport | Model | Arm | n | dates | mean ask | hit | ROI | ROI CI (gid / date) | p_ROI |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| NBA | ORTH_RIDGE | edge0 | 5196 | 17 | 0.6044 | 0.6059 | -0.01866 | [-0.0345,-0.0016] / [-0.0335,+0.0002] | 0.9850 |
| NBA | ORTH_RIDGE | edge1c | 2569 | 17 | 0.5120 | 0.5107 | -0.02570 | [-0.0516,-0.0006] / [-0.0560,+0.0002] | 0.9780 |
| NBA | ORTH_MLP | edge0 | 8462 | 17 | 0.3231 | 0.3122 | -0.07577 | [-0.0996,-0.0525] / [-0.0948,-0.0519] | 1.0000 |
| NBA | ORTH_MLP | edge1c | 7277 | 17 | 0.3269 | 0.3154 | -0.07704 | [-0.1025,-0.0515] / [-0.0973,-0.0509] | 1.0000 |
| NBA | ORTH_LGBM | edge0 | 979 | 16 | 0.7180 | 0.7365 | +0.00183 | [-0.0334,+0.0369] / [-0.0424,+0.0451] | 0.4548 |
| NBA | ORTH_LGBM | edge1c | 222 | 16 | 0.6774 | 0.7207 | +0.03486 | [-0.0531,+0.1314] / [-0.0345,+0.1284] | 0.2169 |
| NBA | RAW_LGBM | edge0 | 10742 | 17 | 0.1703 | 0.1563 | -0.15444 | [-0.1902,-0.1158] / [-0.1927,-0.1099] | 1.0000 |
| NBA | RAW_LGBM | edge1c | 10547 | 17 | 0.1675 | 0.1531 | -0.15838 | [-0.1968,-0.1220] / [-0.1978,-0.1151] | 1.0000 |
| NHL | ORTH_RIDGE | edge0 | 1727 | 14 | 0.7942 | 0.7898 | -0.02330 | [-0.0529,+0.0068] / [-0.0482,-0.0017] | 0.9825 |
| NHL | ORTH_RIDGE | edge1c | 1644 | 14 | 0.8023 | 0.7999 | -0.02049 | [-0.0530,+0.0131] / [-0.0458,+0.0042] | 0.9485 |
| NHL | ORTH_MLP | edge0 | 3351 | 14 | 0.5071 | 0.4993 | -0.04303 | [-0.0457,-0.0401] / [-0.0465,-0.0398] | 1.0000 |
| NHL | ORTH_MLP | edge1c | 3336 | 14 | 0.5062 | 0.4976 | -0.04455 | [-0.0476,-0.0414] / [-0.0479,-0.0414] | 1.0000 |
| NHL | ORTH_LGBM | edge0 | 1375 | 14 | 0.5496 | 0.5324 | -0.05665 | [-0.1049,-0.0116] / [-0.1069,-0.0147] | 0.9975 |
| NHL | ORTH_LGBM | edge1c | 1107 | 14 | 0.5507 | 0.5411 | -0.04331 | [-0.0979,+0.0096] / [-0.1018,+0.0053] | 0.9580 |
| NHL | RAW_LGBM | edge0 | 1457 | 14 | 0.1667 | 0.1469 | -0.18804 | [-0.3171,-0.0577] / [-0.2939,-0.0788] | 0.9995 |
| NHL | RAW_LGBM | edge1c | 1416 | 14 | 0.1631 | 0.1405 | -0.20673 | [-0.3411,-0.0700] / [-0.3147,-0.0889] | 1.0000 |

## 6. Maker adverse-selection simulation (diagnostic only: 10 shadow dates < 15)
- shadow_sim.parquet rows=9989, dates=10 (2026-12-08..2026-12-21), NBA props rows=5536; maker_claim_allowed=False (10 < 15 existing shadow dates). Ran via `maker_fill_simulator.py` (strict min ask <= L at bid and bid+1c).
| Arm | n | n_fill | fill rate | y_all | y_fill | adverse_vs_all | ROI fill ceil [date CI] |
|---|---:|---:|---:|---:|---:|---:|---|
| SHADOW/ALL/ALL/bid | 9989 | 1260 | 0.126 | 0.506 | 0.527 | +0.0213 | -0.0097 [-0.0487,+0.0334] |
| SHADOW/ALL/ALL/bid1c | 9989 | 2508 | 0.251 | 0.506 | 0.510 | +0.0047 | -0.0178 [-0.0463,+0.0123] |
| SHADOW/ALL/35_95/bid | 5658 | 865 | 0.153 | 0.718 | 0.667 | -0.0509 | -0.0043 [-0.0385,+0.0317] |
| SHADOW/ALL/35_95/bid1c | 5658 | 1552 | 0.274 | 0.718 | 0.699 | -0.0188 | -0.0089 [-0.0294,+0.0128] |
| SHADOW/ALL/80_95/bid | 2470 | 250 | 0.101 | 0.874 | 0.872 | -0.0025 | +0.0031 [-0.0201,+0.0220] |
| SHADOW/ALL/80_95/bid1c | 2470 | 618 | 0.250 | 0.874 | 0.874 | -0.0007 | -0.0022 [-0.0242,+0.0167] |
| SHADOW/ALL/05_20/bid | 2455 | 179 | 0.073 | 0.115 | 0.134 | +0.0188 | +0.0029 [-0.3297,+0.3575] |
| SHADOW/ALL/05_20/bid1c | 2455 | 525 | 0.214 | 0.115 | 0.122 | +0.0066 | -0.0527 [-0.2855,+0.1628] |
| SHADOW/NBA_PROPS/ALL/bid | 5536 | 677 | 0.122 | 0.500 | 0.536 | +0.0358 | -0.0361 [-0.1024,+0.0232] |
| SHADOW/NBA_PROPS/ALL/bid1c | 5536 | 1476 | 0.267 | 0.500 | 0.516 | +0.0152 | -0.0292 [-0.0675,+0.0098] |
| SHADOW/NBA_PROPS/35_95/bid | 2925 | 437 | 0.149 | 0.783 | 0.721 | -0.0624 | -0.0304 [-0.1080,+0.0186] |
| SHADOW/NBA_PROPS/35_95/bid1c | 2925 | 852 | 0.291 | 0.783 | 0.757 | -0.0262 | -0.0161 [-0.0590,+0.0196] |
| SHADOW/NBA_PROPS/80_95/bid | 1685 | 188 | 0.112 | 0.875 | 0.856 | -0.0184 | -0.0141 [-0.0544,+0.0127] |
| SHADOW/NBA_PROPS/80_95/bid1c | 1685 | 457 | 0.271 | 0.875 | 0.864 | -0.0104 | -0.0129 [-0.0433,+0.0107] |
| SHADOW/NBA_PROPS/05_20/bid | 1617 | 113 | 0.070 | 0.118 | 0.142 | +0.0241 | +0.0423 [-0.4208,+0.6476] |
| SHADOW/NBA_PROPS/05_20/bid1c | 1617 | 355 | 0.220 | 0.118 | 0.124 | +0.0064 | -0.0529 [-0.3090,+0.2542] |

## 7. Multiplicity, gates & verdict
- Formal tests: 104 (p available 104); pass BH q<=0.05 with direction+CI: 0; pass Holm: 0.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
  - Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be certified: local historical 2023-26 real-vig legs carry close fair only; Kalshi quote_time_log starts 2026-12-03. This is the same structural gap as FBQ-596/598/600/619/626/629/631.
  - Against B1_market_close alone, orth models with BH q<=0.05 on both Brier and log-loss: none.
  - F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): none; F3 taker ROI pass BH with 15+ ET dates: 0; any dates: 0.
  - Maker fill-conditional simulation diagnostic only: shadow_sim covers 10 ET dates (<15), maker_claim_allowed=False; adverse-selection pricing diagnostic is reported separately.

## 8. Frozen evaluator / blind recompute
- Primary F3 slice: F3 NBA props ORTH_LGBM nearest-T60 all sides, n=23158, dates=17. frozen_evaluator ran=True, rc=0; metrics={"n": 23158, "brier": 0.13324517521262133, "log_loss": 0.4278352189037109, "brier_market": 0.13338660506088607, "brier_skill_vs_market": 0.0010603002317974841, "ece_10bin": 0.0042151897921784915, "roi_post_fee": -0.08192550687988531, "roi_post_fee_boot95_cluster": [-0.10148631538327266, -0.06187379837526287], "p_value_roi_post_fee_le0": 1.0, "hit_rate": 0.49926591242767077, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-25 00:00:00+00:00"}; blind_recompute reproduction check={"result": "PROMOTE_OK", "reproduction_ok": true, "promotion_edge": "PASS", "n_recomputed": 23158} (reproduction check only; not an EDGE promotion).

## Output files
- `research/freebuff_runs/fbq643_ml_double_ml_orthogonalized_residual_over_market_logit.py`
- `research/freebuff_runs/fbq643_ml_double_ml_orthogonalized_residual_over_market_logit.json`
- `research/freebuff_runs/fbq643_ml_double_ml_orthogonalized_residual_over_market_logit.md`

Intermediate prediction dumps were deleted; only compact JSON/MD/script remain. No SQLite writes, no live wiring, no API calls, no bets, no secrets printed, no git push.
