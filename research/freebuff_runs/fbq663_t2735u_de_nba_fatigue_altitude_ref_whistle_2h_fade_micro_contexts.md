# FBQ-663 (t2735u-d/e): NBA Physicality, Schedule & Ref Micro-Contexts

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research-only offline study. Zero live wiring. All bootstrap CIs are B=2000 game- and ET-date-clustered; formal tests have BH and Holm multiplicity correction across all cells.

## 1. Coverage & guardrails
- F3 quote_time_log + results.jsonl Dec-2026 real Kalshi bids/asks (spread<=0.05, pregame, ET slate_date, Nov 28-29 excluded): **56,779 ticker-sides**, 28,443 tickers, 109 games, **17 ET dates** (2026-12-03..2026-12-25). Gate >=15 dates & >=23k legs: **True**.
- F3 NBA player props settled panel rows=26,292; tickers=13,185; dates=17; games=105; box covered=1.000; DNP dropped=0; unsettled dropped=17016; STAR_PTS rows=2,152.
- Historical real-vig `consensus_main` F1/F2 rows=73,146 (PTS=19,141, STAR_PTS=4,490); seasons {'2023-24': 24582, '2024-25': 25016, '2025-26': 23548}; bad dates excluded=797; `translated_main_fair` used=**0**; fair==ask frac=0.0000; mean ask-fair=0.0339.
- DNP/scalar excluded: results map scalar rows=365; F3 scalar tickers excluded. Exact ceil taker fee `ceil(7*p*(1-p))/100`; H29 RFQ cut 1.0854 N/A for singles.
- F3 game-market diagnostic rows: totals=6,315, spreads=7,156, games=109, dates=17 (outcomes resolved from official box scores, not results.jsonl; diagnostic only).

## 2. Feature arms
- **FATIGUE_ROAD** (23): rest_days, b2b, three_in_four, four_in_six, five_in_eight, games_last7, travel_miles, tz_abs, trip_game_no, home_after_trip_len, day_after_ot, prev_ot, early_tip, rest_adv, opp_rest_days, opp_b2b, opp_three_in_four, opp_travel_miles, opp_trip_game_no, road_density, road_3in4, road_4in6, travel_x_b2b
- **ALTITUDE** (5): altitude_game, altitude_visitor, altitude_second_night, alt_x_b2b, alt_x_three4
- **REF_WHISTLE** (9): crew_whistle_z, crew_fta_rate_z, crew_pace48_z, crew_pts_tot_z, p_fta_rate, crew_x_pfta, crew_fta_x_pfta, crew_x_pace, crew_whistle_x_pace
- **AGE_WEIGHT_2H_FADE** (14): age30, age, weight, height, min_ewm10, min_last7, prev_min, player_days_since, star, min_load, age_load_pace, fade2h, weight_road, star_fatigue
- **INTERACTIONS** (14): fat_x_alt, alt_x_crew, fat_x_crew, crew_x_pfta, crew_fta_x_pfta, crew_x_pace, age_load_pace, fade2h, weight_road, star_fatigue, home_after_trip_x_age, road_density_x_pace, alt_2night_pace, crew_whistle_x_pace
- **ALL_CONTEXT** (66): rest_days, b2b, three_in_four, four_in_six, five_in_eight, games_last7, travel_miles, tz_abs, trip_game_no, home_after_trip_len, day_after_ot, prev_ot, early_tip, rest_adv, opp_rest_days, opp_b2b, opp_three_in_four, opp_travel_miles, opp_trip_game_no, road_density, road_3in4, road_4in6, travel_x_b2b, altitude_game, altitude_visitor, altitude_second_night, alt_x_b2b, alt_x_three4, crew_whistle_z, crew_fta_rate_z, crew_pace48_z, crew_pts_tot_z, p_fta_rate, crew_x_pfta, crew_fta_x_pfta, crew_x_pace, crew_whistle_x_pace, age30, age, weight, height, min_ewm10, min_last7, prev_min, player_days_since, star, min_load, age_load_pace, fade2h, weight_road, star_fatigue, fat_x_alt, alt_x_crew, fat_x_crew, home_after_trip_x_age, road_density_x_pace, alt_2night_pace, team_pace, opp_pace, pace_avg, pace_high, line_z, mean_stat, sd_stat, min_mean, n_prior

## 3. Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main; PTS)
| Fold | Scope | Arm | Estimator | n | dBrier | dBrier gid CI | dBrier date CI | dLL | dLL date CI | p_Brier | q_BH |
|---|---|---|---|---:|---:|---|---|---:|---|---:|---:|
| F1 | ALL_PTS | AGE_WEIGHT_2H_FADE | MONO_GBDT | 6499 | +0.000233 | [-0.000279,0.000737] | [-0.000297,0.000741] | +0.000466 | na | 0.8081 | 1.0000 |
| F1 | ALL_PTS | AGE_WEIGHT_2H_FADE | RESID_LOGIT | 6499 | +0.000689 | [-0.000031,0.001423] | [-0.000077,0.001406] | +0.001393 | na | 0.9685 | 1.0000 |
| F1 | ALL_PTS | ALL_CONTEXT | MONO_GBDT | 6499 | +0.000459 | [0.000011,0.000945] | [-0.000034,0.000946] | +0.000916 | na | 0.9775 | 1.0000 |
| F1 | ALL_PTS | ALL_CONTEXT | RESID_LOGIT | 6499 | +0.003424 | [0.001759,0.005343] | [0.001419,0.005787] | +0.008147 | na | 1.0000 | 1.0000 |
| F1 | ALL_PTS | ALTITUDE | MONO_GBDT | 6499 | -0.000211 | [-0.000377,-0.000039] | [-0.000383,-0.000033] | -0.000423 | na | 0.0080 | 0.8752 |
| F1 | ALL_PTS | ALTITUDE | RESID_LOGIT | 6499 | -0.000349 | [-0.000705,0.000008] | [-0.000713,0.000025] | -0.000702 | na | 0.0330 | 0.8752 |
| F1 | ALL_PTS | FATIGUE_ROAD | MONO_GBDT | 6499 | -0.000182 | [-0.000483,0.000113] | [-0.000499,0.000107] | -0.000366 | na | 0.1259 | 1.0000 |
| F1 | ALL_PTS | FATIGUE_ROAD | RESID_LOGIT | 6499 | +0.000375 | [-0.000360,0.001075] | [-0.000433,0.001094] | +0.000747 | na | 0.8546 | 1.0000 |
| F1 | ALL_PTS | INTERACTIONS | MONO_GBDT | 6499 | +0.000324 | [-0.000106,0.000756] | [-0.000139,0.000747] | +0.000646 | na | 0.9275 | 1.0000 |
| F1 | ALL_PTS | INTERACTIONS | RESID_LOGIT | 6499 | +0.000216 | [-0.000429,0.000845] | [-0.000463,0.000844] | +0.000450 | na | 0.7391 | 1.0000 |
| F1 | ALL_PTS | REF_WHISTLE | MONO_GBDT | 6499 | +0.000244 | [-0.000142,0.000625] | [-0.000141,0.000630] | +0.000486 | na | 0.8881 | 1.0000 |
| F1 | ALL_PTS | REF_WHISTLE | RESID_LOGIT | 6499 | -0.000182 | [-0.000694,0.000319] | [-0.000677,0.000316] | -0.000368 | na | 0.2469 | 1.0000 |
| F1 | STAR_PTS | AGE_WEIGHT_2H_FADE | MONO_GBDT | 1512 | +0.000407 | [-0.000869,0.001579] | [-0.000837,0.001679] | +0.000818 | na | 0.7406 | 1.0000 |
| F1 | STAR_PTS | AGE_WEIGHT_2H_FADE | RESID_LOGIT | 1512 | +0.001346 | [-0.001016,0.003688] | [-0.001194,0.003824] | +0.002730 | na | 0.8841 | 1.0000 |
| F1 | STAR_PTS | ALL_CONTEXT | MONO_GBDT | 1512 | +0.001129 | [-0.000044,0.002429] | [-0.000064,0.002367] | +0.002265 | na | 0.9710 | 1.0000 |
| F1 | STAR_PTS | ALL_CONTEXT | RESID_LOGIT | 1512 | +0.002778 | [-0.001233,0.006664] | [-0.000897,0.006612] | +0.006714 | na | 0.9235 | 1.0000 |
| F1 | STAR_PTS | ALTITUDE | MONO_GBDT | 1512 | -0.000126 | [-0.000562,0.000302] | [-0.000589,0.000331] | -0.000253 | na | 0.2914 | 1.0000 |
| F1 | STAR_PTS | ALTITUDE | RESID_LOGIT | 1512 | -0.000329 | [-0.001238,0.000599] | [-0.001279,0.000654] | -0.000663 | na | 0.2534 | 1.0000 |
| F1 | STAR_PTS | FATIGUE_ROAD | MONO_GBDT | 1512 | +0.000089 | [-0.000580,0.000792] | [-0.000739,0.000833] | +0.000178 | na | 0.6157 | 1.0000 |
| F1 | STAR_PTS | FATIGUE_ROAD | RESID_LOGIT | 1512 | -0.000918 | [-0.002688,0.000692] | [-0.003232,0.001033] | -0.001928 | na | 0.2029 | 1.0000 |
| F1 | STAR_PTS | INTERACTIONS | MONO_GBDT | 1512 | +0.000752 | [-0.000341,0.001893] | [-0.000377,0.001870] | +0.001505 | na | 0.9070 | 1.0000 |
| F1 | STAR_PTS | INTERACTIONS | RESID_LOGIT | 1512 | +0.000978 | [-0.000928,0.002879] | [-0.001073,0.002972] | +0.001961 | na | 0.8496 | 1.0000 |
| F1 | STAR_PTS | REF_WHISTLE | MONO_GBDT | 1512 | +0.000978 | [0.000100,0.001831] | [0.000140,0.001822] | +0.001960 | na | 0.9890 | 1.0000 |
| F1 | STAR_PTS | REF_WHISTLE | RESID_LOGIT | 1512 | +0.000366 | [-0.000821,0.001549] | [-0.000798,0.001465] | +0.000734 | na | 0.7196 | 1.0000 |
| F2 | ALL_PTS | AGE_WEIGHT_2H_FADE | MONO_GBDT | 6286 | +0.000123 | [-0.000212,0.000453] | [-0.000200,0.000462] | +0.000244 | na | 0.7696 | 1.0000 |
| F2 | ALL_PTS | AGE_WEIGHT_2H_FADE | RESID_LOGIT | 6286 | +0.000042 | [-0.000457,0.000526] | [-0.000429,0.000508] | +0.000086 | na | 0.5702 | 1.0000 |
| F2 | ALL_PTS | ALL_CONTEXT | MONO_GBDT | 6286 | -0.000046 | [-0.000376,0.000281] | [-0.000375,0.000282] | -0.000087 | na | 0.4088 | 1.0000 |
| F2 | ALL_PTS | ALL_CONTEXT | RESID_LOGIT | 6286 | +0.001375 | [0.000421,0.002394] | [0.000453,0.002358] | +0.002860 | na | 0.9995 | 1.0000 |
| F2 | ALL_PTS | ALTITUDE | MONO_GBDT | 6286 | -0.000104 | [-0.000298,0.000089] | [-0.000292,0.000090] | -0.000207 | na | 0.1624 | 1.0000 |
| F2 | ALL_PTS | ALTITUDE | RESID_LOGIT | 6286 | +0.000029 | [-0.000345,0.000432] | [-0.000361,0.000442] | +0.000065 | na | 0.5727 | 1.0000 |
| F2 | ALL_PTS | FATIGUE_ROAD | MONO_GBDT | 6286 | -0.000238 | [-0.000496,0.000018] | [-0.000468,0.000003] | -0.000476 | na | 0.0335 | 0.8752 |
| F2 | ALL_PTS | FATIGUE_ROAD | RESID_LOGIT | 6286 | +0.000496 | [-0.000053,0.001044] | [-0.000037,0.001020] | +0.001006 | na | 0.9660 | 1.0000 |
| F2 | ALL_PTS | INTERACTIONS | MONO_GBDT | 6286 | -0.000055 | [-0.000387,0.000273] | [-0.000357,0.000250] | -0.000111 | na | 0.3748 | 1.0000 |
| F2 | ALL_PTS | INTERACTIONS | RESID_LOGIT | 6286 | +0.000218 | [-0.000353,0.000886] | [-0.000364,0.000916] | +0.000500 | na | 0.7541 | 1.0000 |
| F2 | ALL_PTS | REF_WHISTLE | MONO_GBDT | 6286 | +0.000104 | [-0.000252,0.000453] | [-0.000236,0.000444] | +0.000209 | na | 0.7371 | 1.0000 |
| F2 | ALL_PTS | REF_WHISTLE | RESID_LOGIT | 6286 | +0.000052 | [-0.000390,0.000499] | [-0.000420,0.000528] | +0.000111 | na | 0.5947 | 1.0000 |
| F2 | STAR_PTS | AGE_WEIGHT_2H_FADE | MONO_GBDT | 1325 | +0.000061 | [-0.000829,0.000987] | [-0.000838,0.000993] | +0.000120 | na | 0.5537 | 1.0000 |
| F2 | STAR_PTS | AGE_WEIGHT_2H_FADE | RESID_LOGIT | 1325 | +0.000750 | [-0.000736,0.002119] | [-0.000605,0.002216] | +0.001504 | na | 0.8631 | 1.0000 |
| F2 | STAR_PTS | ALL_CONTEXT | MONO_GBDT | 1325 | +0.000564 | [-0.000275,0.001464] | [-0.000372,0.001496] | +0.001128 | na | 0.8886 | 1.0000 |
| F2 | STAR_PTS | ALL_CONTEXT | RESID_LOGIT | 1325 | +0.001944 | [-0.000271,0.004197] | [-0.000189,0.004237] | +0.003976 | na | 0.9625 | 1.0000 |
| F2 | STAR_PTS | ALTITUDE | MONO_GBDT | 1325 | -0.000010 | [-0.000484,0.000447] | [-0.000448,0.000423] | -0.000021 | na | 0.4828 | 1.0000 |
| F2 | STAR_PTS | ALTITUDE | RESID_LOGIT | 1325 | +0.000275 | [-0.000704,0.001232] | [-0.000661,0.001204] | +0.000550 | na | 0.7171 | 1.0000 |
| F2 | STAR_PTS | FATIGUE_ROAD | MONO_GBDT | 1325 | -0.000187 | [-0.000799,0.000420] | [-0.000791,0.000418] | -0.000376 | na | 0.2814 | 1.0000 |
| F2 | STAR_PTS | FATIGUE_ROAD | RESID_LOGIT | 1325 | +0.000548 | [-0.000941,0.002135] | [-0.000887,0.002100] | +0.001110 | na | 0.7611 | 1.0000 |
| F2 | STAR_PTS | INTERACTIONS | MONO_GBDT | 1325 | +0.000165 | [-0.000594,0.000921] | [-0.000623,0.001011] | +0.000330 | na | 0.6712 | 1.0000 |
| F2 | STAR_PTS | INTERACTIONS | RESID_LOGIT | 1325 | +0.000596 | [-0.000444,0.001633] | [-0.000473,0.001669] | +0.001197 | na | 0.8776 | 1.0000 |
| F2 | STAR_PTS | REF_WHISTLE | MONO_GBDT | 1325 | +0.000239 | [-0.000568,0.001063] | [-0.000600,0.001031] | +0.000476 | na | 0.7156 | 1.0000 |
| F2 | STAR_PTS | REF_WHISTLE | RESID_LOGIT | 1325 | +0.000078 | [-0.000974,0.001156] | [-0.000988,0.001164] | +0.000158 | na | 0.5547 | 1.0000 |

## 4. F3 Dec-2026 real Kalshi asks (props; vs Kalshi mid)
| Scope | Arm | Estimator | n | n dates | dBrier vs mid | dBrier date CI | dLL vs mid | p_Brier | q_BH |
|---|---|---|---:|---:|---:|---|---:|---:|---:|
| ALL_PTS | REF_WHISTLE | MONO_GBDT | 13154 | 17 | -0.000024 | [-0.000115,0.000088] | -0.000057 | 0.3393 | 1.0000 |
| ALL_PTS | AGE_WEIGHT_2H_FADE | MONO_GBDT | 13154 | 17 | -0.000004 | [-0.000065,0.000086] | -0.000008 | 0.4828 | 1.0000 |
| ALL_PTS | ALTITUDE | MONO_GBDT | 13154 | 17 | +0.000006 | [-0.000057,0.000085] | +0.000024 | 0.5487 | 1.0000 |
| ALL_PTS | INTERACTIONS | MONO_GBDT | 13154 | 17 | +0.000040 | [-0.000053,0.000143] | +0.000155 | 0.7866 | 1.0000 |
| ALL_PTS | FATIGUE_ROAD | MONO_GBDT | 13154 | 17 | +0.000042 | [-0.000178,0.000281] | +0.000011 | 0.6637 | 1.0000 |
| ALL_PTS | ALL_CONTEXT | MONO_GBDT | 13154 | 17 | +0.000056 | [-0.000111,0.000275] | +0.000170 | 0.7411 | 1.0000 |
| ALL_PTS | INTERACTIONS | RESID_LOGIT | 13154 | 17 | +0.000056 | [-0.000117,0.000277] | +0.000213 | 0.7166 | 1.0000 |
| ALL_PTS | AGE_WEIGHT_2H_FADE | RESID_LOGIT | 13154 | 17 | +0.000056 | [-0.000087,0.000257] | +0.000232 | 0.7521 | 1.0000 |
| ALL_PTS | FATIGUE_ROAD | RESID_LOGIT | 13154 | 17 | +0.000166 | [0.000042,0.000297] | +0.000479 | 0.9940 | 1.0000 |
| ALL_PTS | ALTITUDE | RESID_LOGIT | 13154 | 17 | +0.000175 | [-0.000005,0.000395] | +0.000564 | 0.9685 | 1.0000 |
| ALL_PTS | REF_WHISTLE | RESID_LOGIT | 13154 | 17 | +0.000409 | [0.000041,0.000957] | +0.001165 | 0.9945 | 1.0000 |
| ALL_PTS | ALL_CONTEXT | RESID_LOGIT | 13154 | 17 | +0.000547 | [0.000169,0.001036] | +0.001640 | 1.0000 | 1.0000 |
| STAR_PTS | REF_WHISTLE | MONO_GBDT | 4278 | 17 | -0.000013 | [-0.000298,0.000288] | +0.000047 | 0.4693 | 1.0000 |
| STAR_PTS | FATIGUE_ROAD | MONO_GBDT | 4278 | 17 | -0.000000 | [-0.000388,0.000403] | -0.000152 | 0.5142 | 1.0000 |
| STAR_PTS | ALL_CONTEXT | MONO_GBDT | 4278 | 17 | +0.000020 | [-0.000310,0.000450] | +0.000240 | 0.5502 | 1.0000 |
| STAR_PTS | INTERACTIONS | MONO_GBDT | 4278 | 17 | +0.000026 | [-0.000215,0.000280] | +0.000190 | 0.6132 | 1.0000 |
| STAR_PTS | AGE_WEIGHT_2H_FADE | MONO_GBDT | 4278 | 17 | +0.000040 | [-0.000219,0.000332] | +0.000167 | 0.6327 | 1.0000 |
| STAR_PTS | ALTITUDE | MONO_GBDT | 4278 | 17 | +0.000073 | [-0.000122,0.000312] | +0.000258 | 0.7991 | 1.0000 |
| STAR_PTS | INTERACTIONS | RESID_LOGIT | 4278 | 17 | +0.000130 | [-0.000237,0.000639] | +0.000460 | 0.7426 | 1.0000 |
| STAR_PTS | AGE_WEIGHT_2H_FADE | RESID_LOGIT | 4278 | 17 | +0.000210 | [-0.000213,0.000827] | +0.000780 | 0.8241 | 1.0000 |
| STAR_PTS | FATIGUE_ROAD | RESID_LOGIT | 4278 | 17 | +0.000260 | [-0.000111,0.000558] | +0.000783 | 0.9430 | 1.0000 |
| STAR_PTS | ALTITUDE | RESID_LOGIT | 4278 | 17 | +0.000564 | [0.000016,0.001264] | +0.001755 | 0.9880 | 1.0000 |
| STAR_PTS | REF_WHISTLE | RESID_LOGIT | 4278 | 17 | +0.000602 | [-0.000083,0.001616] | +0.001875 | 0.9650 | 1.0000 |
| STAR_PTS | ALL_CONTEXT | RESID_LOGIT | 4278 | 17 | +0.000918 | [0.000028,0.002074] | +0.002785 | 0.9895 | 1.0000 |

## 5. F3 taker ROI arms (exact ceil fees; EV>0.02 or EV>0 with n>=30)
| Scope | Arm | Estimator | Metric | n | dates | games | mean ask | hit | ROI | ROI gid CI | ROI date CI | p_ROI | q_BH |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|

## 6. NBA game totals/spreads diagnostic (F3 Kalshi ladders, box-resolved outcomes)
| Family | Fold | Scope | Arm | Metric | n | value | date CI | p | q_BH |
|---|---|---|---|---|---:|---:|---|---:|---:|
| GAME_HIST_DIAG | F1 | GAME_total_pts | PACE_BASE | rmse | 1225 | 18.083312 | na | na | na |
| GAME_HIST_DIAG | F1 | GAME_total_pts | CONTEXT | rmse | 1225 | 18.311937 | na | na | na |
| GAME_HIST_DIAG | F1 | GAME_home_margin | PACE_BASE | rmse | 1225 | 15.824285 | na | na | na |
| GAME_HIST_DIAG | F1 | GAME_home_margin | CONTEXT | rmse | 1225 | 16.072659 | na | na | na |
| GAME_HIST_DIAG | F2 | GAME_total_pts | PACE_BASE | rmse | 1225 | 17.764299 | na | na | na |
| GAME_HIST_DIAG | F2 | GAME_total_pts | CONTEXT | rmse | 1225 | 17.871358 | na | na | na |
| GAME_HIST_DIAG | F2 | GAME_home_margin | PACE_BASE | rmse | 1225 | 16.406721 | na | na | na |
| GAME_HIST_DIAG | F2 | GAME_home_margin | CONTEXT | rmse | 1225 | 16.463392 | na | na | na |
| F3_GAME_DIAG | F3 | KXNBATOTAL | ALL_CONTEXT | brier_vs_mid | 3157 | 0.010601 | [0.003586,0.019194] | 0.9970014992503748 | 1.0 |
| F3_GAME_DIAG | F3 | KXNBATOTAL | ALL_CONTEXT | ll_vs_mid | 3157 | 0.030343 | [0.009947,0.054403] | 0.9970014992503748 | 1.0 |
| F3_GAME_DIAG | F3 | KXNBASPREAD | ALL_CONTEXT | brier_vs_mid | 3578 | 0.010706 | [0.002485,0.023015] | 0.9950024987506247 | 1.0 |
| F3_GAME_DIAG | F3 | KXNBASPREAD | ALL_CONTEXT | ll_vs_mid | 3578 | 0.022999 | [0.003311,0.050772] | 0.992503748125937 | 1.0 |

## 7. Multiplicity & verdict
- Formal tests=180, finite p=148, BH q<=0.05=0, Holm p<=0.05=0; families={'HIST_OOS': 96, 'F3_PROPS': 48, 'F3_PROPS_ROI': 24, 'GAME_HIST_DIAG': 8, 'F3_GAME_DIAG': 4}.
- **EDGE=False**, **DEPLOYABLE_FIX=False**, **Verdict=NO EDGE**. Strict dual baseline requires F1/F2 beat B1_market_close AND Kalshi mid (Kalshi mid is structurally absent in F1/F2 historical consensus_main; zero evidence). F3 requires positive net-of-fee real-ask taker ROI with cluster CI>0 and BH q<=0.05; candidates=0.

## 8. Maker simulation diagnostic (guardrail 3)
- shadow_sim rows=5,536, NBA rows=5,536, ET dates=9 (2026-12-08..2026-12-21); diagnostic-only (<15 dates)=True.
- NBA_ALL [L_bid]: n=5536, dates=9, fill_rate=0.12229046242774566, y_all=0.5003612716763006, y_fill=0.5361890694239291, adverse_vs_all=0.035827797747628454, roi_fill_ceil=-3.61% dateCI=[-0.1031936620330213, 0.0199206588771878].
- NBA_ALL [L_1c]: n=5536, dates=9, fill_rate=0.638728323699422, y_all=0.5003612716763006, y_fill=0.5008484162895928, adverse_vs_all=0.0004871446132921342, roi_fill_ceil=-1.80% dateCI=[-0.027687405633720824, -0.005495884539776915].
- NBA_PTS [L_bid]: n=1480, dates=9, fill_rate=0.16216216216216217, y_all=0.5, y_fill=0.5458333333333333, adverse_vs_all=0.04583333333333328, roi_fill_ceil=-5.48% dateCI=[-0.20580788728236743, 0.02735136059863195].
- NBA_PTS [L_1c]: n=1480, dates=9, fill_rate=0.702027027027027, y_all=0.5, y_fill=0.5110683349374399, adverse_vs_all=0.011068334937439861, roi_fill_ceil=-1.45% dateCI=[-0.039942964893267506, 0.002873165808962735].
- NBA_STAR_PTS [L_bid]: n=510, dates=9, fill_rate=0.1803921568627451, y_all=0.5, y_fill=0.5108695652173914, adverse_vs_all=0.010869565217391353, roi_fill_ceil=-14.05% dateCI=[-0.33703156016816654, 0.019565012433266887].
- NBA_STAR_PTS [L_1c]: n=510, dates=9, fill_rate=0.7607843137254902, y_all=0.5, y_fill=0.5025773195876289, adverse_vs_all=0.002577319587628857, roi_fill_ceil=-1.98% dateCI=[-0.060147895323382654, 0.004242259003134007].
- NBA_STAR_FATIGUE [L_bid]: n=56, dates=4, fill_rate=0.21428571428571427, y_all=0.5, y_fill=0.5, adverse_vs_all=0.0, roi_fill_ceil=-25.74% dateCI=[-0.54337899543379, -0.11242603550295856].
- NBA_STAR_FATIGUE [L_1c]: n=56, dates=4, fill_rate=0.6428571428571429, y_all=0.5, y_fill=0.4722222222222222, adverse_vs_all=-0.02777777777777779, roi_fill_ceil=-15.97% dateCI=[-0.25434962717481363, -0.05956112852664575].
- NBA_ALTITUDE [L_bid]: n=126, dates=2, fill_rate=0.20634920634920634, y_all=0.5, y_fill=0.6923076923076923, adverse_vs_all=0.1923076923076923, roi_fill_ceil=+13.21% dateCI=[0.13207547169811318, 0.13207547169811318].
- NBA_ALTITUDE [L_1c]: n=126, dates=2, fill_rate=0.7142857142857143, y_all=0.5, y_fill=0.5444444444444444, adverse_vs_all=0.0444444444444444, roi_fill_ceil=+1.68% dateCI=[0.016260162601625997, 0.016949152542372874].
- NBA_HIGH_CREW [L_bid]: n=2388, dates=8, fill_rate=0.11725293132328309, y_all=0.5004187604690117, y_fill=0.5, adverse_vs_all=-0.00041876046901168085, roi_fill_ceil=-5.62% dateCI=[-0.14788004902144386, 0.026097657155834845].
- NBA_HIGH_CREW [L_1c]: n=2388, dates=8, fill_rate=0.6080402010050251, y_all=0.5004187604690117, y_fill=0.5027548209366391, adverse_vs_all=0.0023360604676274654, roi_fill_ceil=-1.69% dateCI=[-0.05006895562322434, -0.005008334138223333].
- NBA_AGE_LOAD_PACE [L_bid]: n=43, dates=4, fill_rate=0.06976744186046512, y_all=0.5116279069767442, y_fill=0.6666666666666666, adverse_vs_all=0.15503875968992242, roi_fill_ceil=+51.52% dateCI=[-1.0, 2.7037037037037033].
- NBA_AGE_LOAD_PACE [L_1c]: n=43, dates=4, fill_rate=0.5116279069767442, y_all=0.5116279069767442, y_fill=0.5, adverse_vs_all=-0.011627906976744207, roi_fill_ceil=+2.80% dateCI=[-0.06976744186046513, 0.7667844522968198].
- NBA_STAR_PTS_YES [L_bid]: n=255, dates=9, fill_rate=0.27058823529411763, y_all=0.6039215686274509, y_fill=0.5942028985507246, adverse_vs_all=-0.009718670076726332, roi_fill_ceil=-8.44% dateCI=[-0.3118398825405345, 0.06567154001316983].
- NBA_STAR_PTS_YES [L_1c]: n=255, dates=9, fill_rate=0.792156862745098, y_all=0.6039215686274509, y_fill=0.6039603960396039, adverse_vs_all=3.8827412152997454e-05, roi_fill_ceil=-1.53% dateCI=[-0.14977508851947677, 0.07817761233370879].

## 9. Frozen evaluator / blind recompute (primary F3 STAR_PTS ALL_CONTEXT RESID_LOGIT)
```json
{
 "ran": true,
 "returncode": 0,
 "n": 1077,
 "scope": "STAR_PTS",
 "arm": "ALL_CONTEXT",
 "estimator": "RESID_LOGIT",
 "n_dates": 16,
 "metrics": {
  "n": 1077,
  "hit_rate": 0.46146703806870937,
  "brier": 0.1510927446264344,
  "log_loss": 0.4753132675636194,
  "brier_market": 0.14927019498607244,
  "log_loss_market": 0.46942060851139616,
  "brier_skill_vs_market": -0.012209735778344832,
  "roi_post_fee": -0.035866107534207735,
  "roi_post_fee_boot95_cluster": [
   -0.15533531521855987,
   0.09872517615019372
  ],
  "p_value_roi_post_fee_le0": 0.7206396801599201,
  "date_min": "2026-12-03 00:00:00+00:00",
  "date_max": "2026-12-23 00:00:00+00:00"
 },
 "blind_result": {
  "returncode": 0,
  "result": "REPRO_OK_NO_EDGE",
  "blocks": [],
  "n_recomputed": 1077
 }
}
```

## 10. Data limits
- Local NBA historical market closes exist only for player props (`consensus_main`); no NBA game total/spread odds history, so the F1/F2 game-market dual-baseline test is structurally unavailable. F3 NBA game ladders (`KXNBATOTAL`/`KXNBASPREAD`) are quoted in quote_time_log but absent from results.jsonl; outcomes were resolved from official ET-dated box scores and reported as diagnostic only.
- `odds_hist.db` has NBA player-prop lines only; `shadow_quotes.db` raw quotes are unavailable (offloaded); maker simulation uses `fbq404_work/shadow_sim.parquet` (NBA 9 ET dates < 15 → diagnostic only).
