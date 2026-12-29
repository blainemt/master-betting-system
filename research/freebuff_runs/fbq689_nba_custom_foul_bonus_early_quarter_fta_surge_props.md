# FBQ-689 (t2735u): NBA Team Foul-Bonus Trigger Rate x High-FTA Slasher Usage -> PTS & Game-Total Alt-OVER (35-70c)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research-only offline study. Zero live wiring. Bootstrap CIs are B=2000 game- and ET-date-clustered; formal tests have BH/Holm multiplicity control across all cells.

## 1. Coverage & guardrails
- Historical F1/F2 real-vig consensus_main panel rows=73,146 (Nov28-29 excluded=797, DNP/missing-min excluded=0, translated_main_fair used=0, banned available=631,421, fair==ask rate=0.0); seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}.
- F3 quote_time_log NBA pregame rows=1,368,492, ET dates=20, results.jsonl finalized binary=31,141; F3 props paired rows=3,622 over 17 ET dates / 107 games (range 2026-12-03..2026-12-25).
- F3 matching: box matched=3,622, unmatched=73, DNP excluded=0, ET quote-vs-box mismatch=0; crew cover=0.805, bonus cover=0.805, p_fta_p36 cover=1.000.
- F3 coverage gate (15+ ET dates, 23k+ legs): True; quote series NBA={'KXNBAGAME': 18884, 'KXNBAAST': 196594, 'KXNBAREB': 251162, 'KXNBASPREAD': 219186, 'KXNBAPTS': 230062, 'KXNBA3PT': 259928, 'KXNBATOTAL': 192676}.
- CoS-064: translated_main_fair banned (used=0); real-vig consensus_main only in F1/F2; real Kalshi asks/mid in F3; spread<=0.05; exact ceil taker fees; ET slate_date; DNP excluded; Nov 28-29 excluded; alt-rung translated proxies p_implied_yes_k never used.

## 2. Structural data reality (reported honestly)
- 2023-24/2024-25 NBA PBP text is unavailable locally (summary_slim starts 2025-10-21; raw nba_v2/summary starts 2026-10-20). PBP early-bonus trigger rate is therefore tested in a causal 2025-26 chronological auxiliary arm and on F3, while F1/F2 formal folds use box-score foul/FTA/slasher/crew features available for all seasons.
- No historical Kalshi mid exists for 2023-26 NBA props (quote_time_log NBA starts 2026-12-03). F1/F2 are scored vs real-vig B1_market_close only; the strict both-baseline (B1 + Kalshi mid) F1/F2 gate is unverifiable and never certified.
- Historical NBA game-total market odds are absent; F3 KXNBATOTAL outcomes are box-resolved (absent from results.jsonl) and reported as diagnostic only.
- shadow_sim NBA covers <15 ET dates; maker fills are diagnostic only.

## 3. Feature engineering (strictly causal)
- Team foul rate (`team_pf100_10`), opponent FTA drawn/allowed (`opp_fta_drawn100_10`, `opp_fta_allowed100_10`), pace (`pace_avg`) from team box scores, prior 10 games strictly before each game date.
- PBP early-bonus trigger rate (`bonus_def_10` = defense reaches 5 team fouls with >=4:00 left in a regulation quarter, prior 10 games; `bonus_off_10` = opponent's same rate, i.e. offense gets early bonus).
- Referee crew whistle/FTA Bayesian-shrunk prior as-of rates (`crew_whistle_z`, `crew_fta_rate_z`) from nba_games_refs.csv + 2026-27 officials.
- High-FTA slasher usage (`p_fta_p36_15`, `p_fta_rate_15`, `p_rim_ft_share_15`, `p_ft_pts_share_15`, `p_fta_p36_5`, trend) from prior 15/5 games box scores.
- Interactions: team foul rate x opp FTA draw, crew x foul, crew x opp FTA, slasher x opp FTA allowed, slasher x crew, slasher x foul pressure, PBP bonus x slasher.

## 4. Historical F1/F2 walk-forward vs B1_market_close (real-vig consensus_main)
| fold | cell | model | n | dBrier | CI_gid_Brier | dLL | CI_gid_LL |
|---|---|---|---|---|---|---|---|
| F1 | ALL_PTS_OVER_35_70 | M_FTA | 6499 | 0.00053 | [-0.00009, 0.00121] | 0.00107 | [-0.00018, 0.00244] |
| F1 | ALL_PTS_OVER_35_70 | M_TEAM | 6499 | 0.00063 | [0.00000, 0.00123] | 0.00127 | [0.00001, 0.00247] |
| F1 | ALL_PTS_OVER_35_70 | M_CREW | 6499 | 0.00070 | [-0.00001, 0.00138] | 0.00140 | [-0.00002, 0.00278] |
| F1 | ALL_PTS_OVER_35_70 | M_INTER | 6499 | 0.00089 | [0.00018, 0.00156] | 0.00178 | [0.00036, 0.00314] |
| F1 | ALL_PTS_OVER_35_70 | M_CREATIVE | 6499 | 0.00111 | [0.00042, 0.00182] | 0.00223 | [0.00084, 0.00366] |
| F1 | SLASHER_HI_PTS_OVER_35_70 | M_FTA | 1508 | 0.00087 | [-0.00067, 0.00251] | 0.00175 | [-0.00134, 0.00506] |
| F1 | SLASHER_HI_PTS_OVER_35_70 | M_TEAM | 1508 | 0.00076 | [-0.00081, 0.00232] | 0.00153 | [-0.00162, 0.00467] |
| F1 | SLASHER_HI_PTS_OVER_35_70 | M_CREW | 1508 | 0.00012 | [-0.00156, 0.00168] | 0.00025 | [-0.00314, 0.00338] |
| F1 | SLASHER_HI_PTS_OVER_35_70 | M_INTER | 1508 | 0.00051 | [-0.00116, 0.00217] | 0.00104 | [-0.00234, 0.00438] |
| F1 | SLASHER_HI_PTS_OVER_35_70 | M_CREATIVE | 1508 | 0.00058 | [-0.00116, 0.00229] | 0.00118 | [-0.00234, 0.00461] |
| F1 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_FTA | 415 | -0.00091 | [-0.00399, 0.00238] | -0.00181 | [-0.00801, 0.00479] |
| F1 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_TEAM | 415 | -0.00051 | [-0.00385, 0.00282] | -0.00101 | [-0.00775, 0.00569] |
| F1 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_CREW | 415 | -0.00045 | [-0.00358, 0.00283] | -0.00090 | [-0.00720, 0.00571] |
| F1 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_INTER | 415 | -0.00002 | [-0.00317, 0.00311] | -0.00004 | [-0.00639, 0.00627] |
| F1 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_CREATIVE | 415 | -0.00025 | [-0.00341, 0.00324] | -0.00049 | [-0.00683, 0.00653] |
| F1 | HIGH_CREW_PTS_OVER_35_70 | M_FTA | 2743 | -0.00020 | [-0.00124, 0.00078] | -0.00039 | [-0.00249, 0.00158] |
| F1 | HIGH_CREW_PTS_OVER_35_70 | M_TEAM | 2743 | 0.00009 | [-0.00092, 0.00110] | 0.00018 | [-0.00184, 0.00222] |
| F1 | HIGH_CREW_PTS_OVER_35_70 | M_CREW | 2743 | 0.00055 | [-0.00049, 0.00173] | 0.00111 | [-0.00097, 0.00348] |
| F1 | HIGH_CREW_PTS_OVER_35_70 | M_INTER | 2743 | 0.00069 | [-0.00047, 0.00187] | 0.00138 | [-0.00095, 0.00375] |
| F1 | HIGH_CREW_PTS_OVER_35_70 | M_CREATIVE | 2743 | 0.00079 | [-0.00043, 0.00197] | 0.00160 | [-0.00087, 0.00396] |
| F2 | ALL_PTS_OVER_35_70 | M_FTA | 6278 | 0.00038 | [0.00002, 0.00074] | 0.00076 | [0.00004, 0.00148] |
| F2 | ALL_PTS_OVER_35_70 | M_TEAM | 6278 | 0.00038 | [-0.00003, 0.00079] | 0.00076 | [-0.00005, 0.00157] |
| F2 | ALL_PTS_OVER_35_70 | M_CREW | 6278 | 0.00045 | [-0.00002, 0.00090] | 0.00090 | [-0.00004, 0.00180] |
| F2 | ALL_PTS_OVER_35_70 | M_INTER | 6278 | 0.00050 | [0.00003, 0.00099] | 0.00100 | [0.00007, 0.00199] |
| F2 | ALL_PTS_OVER_35_70 | M_CREATIVE | 6278 | 0.00062 | [0.00007, 0.00118] | 0.00125 | [0.00015, 0.00238] |
| F2 | SLASHER_HI_PTS_OVER_35_70 | M_FTA | 1748 | 0.00045 | [-0.00039, 0.00125] | 0.00089 | [-0.00079, 0.00250] |
| F2 | SLASHER_HI_PTS_OVER_35_70 | M_TEAM | 1748 | 0.00033 | [-0.00055, 0.00124] | 0.00066 | [-0.00111, 0.00248] |
| F2 | SLASHER_HI_PTS_OVER_35_70 | M_CREW | 1748 | 0.00070 | [-0.00026, 0.00170] | 0.00140 | [-0.00052, 0.00340] |
| F2 | SLASHER_HI_PTS_OVER_35_70 | M_INTER | 1748 | 0.00098 | [-0.00007, 0.00201] | 0.00196 | [-0.00014, 0.00403] |
| F2 | SLASHER_HI_PTS_OVER_35_70 | M_CREATIVE | 1748 | 0.00121 | [0.00001, 0.00247] | 0.00243 | [0.00001, 0.00496] |
| F2 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_FTA | 970 | 0.00075 | [-0.00038, 0.00189] | 0.00150 | [-0.00076, 0.00377] |
| F2 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_TEAM | 970 | 0.00069 | [-0.00059, 0.00199] | 0.00139 | [-0.00119, 0.00399] |
| F2 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_CREW | 970 | 0.00095 | [-0.00039, 0.00221] | 0.00191 | [-0.00079, 0.00443] |
| F2 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_INTER | 970 | 0.00137 | [-0.00021, 0.00291] | 0.00274 | [-0.00042, 0.00584] |
| F2 | SLASHER_FOULPRESS_PTS_OVER_35_70 | M_CREATIVE | 970 | 0.00184 | [0.00018, 0.00360] | 0.00370 | [0.00037, 0.00723] |
| F2 | HIGH_CREW_PTS_OVER_35_70 | M_FTA | 3318 | 0.00057 | [0.00006, 0.00107] | 0.00114 | [0.00012, 0.00215] |
| F2 | HIGH_CREW_PTS_OVER_35_70 | M_TEAM | 3318 | 0.00068 | [0.00014, 0.00121] | 0.00136 | [0.00028, 0.00243] |
| F2 | HIGH_CREW_PTS_OVER_35_70 | M_CREW | 3318 | 0.00070 | [0.00004, 0.00135] | 0.00141 | [0.00008, 0.00272] |
| F2 | HIGH_CREW_PTS_OVER_35_70 | M_INTER | 3318 | 0.00071 | [0.00001, 0.00144] | 0.00144 | [0.00002, 0.00290] |
| F2 | HIGH_CREW_PTS_OVER_35_70 | M_CREATIVE | 3318 | 0.00086 | [0.00010, 0.00166] | 0.00173 | [0.00020, 0.00334] |

### t2735u creative univariate candidates (F1/F2, ALL_PTS)
- F1: slasher_x_oppfta dBrier=0.00060 dLL=0.00121; foul_x_oppfta dBrier=0.00062 dLL=0.00125; crew_x_foul dBrier=0.00064 dLL=0.00128; crew_x_oppfta dBrier=0.00062 dLL=0.00126; slasher_x_crew dBrier=0.00063 dLL=0.00127; slasher_x_foulpress dBrier=0.00064 dLL=0.00129
- F2: slasher_x_oppfta dBrier=0.00050 dLL=0.00100; foul_x_oppfta dBrier=0.00035 dLL=0.00070; crew_x_foul dBrier=0.00035 dLL=0.00071; crew_x_oppfta dBrier=0.00035 dLL=0.00070; slasher_x_crew dBrier=0.00036 dLL=0.00072; slasher_x_foulpress dBrier=0.00038 dLL=0.00077

## 5. PBP early-bonus trigger causal auxiliary arm (2025-26 chronological split)
- available=True, rows=22560, split_date=2026-02-11, train=3926, test=2095, gid_overlap=0.
| cell | model | n | dBrier | CI_gid_LL | dLL |
|---|---|---|---|---|---|
| ALL_PTS_OVER_35_70 | M_SHARED_NO_PBP | 2095 | -0.00028 | [-0.00274, 0.00141] | -0.00057 |
| ALL_PTS_OVER_35_70 | M_PBP_BONUS | 2095 | -0.00049 | [-0.00304, 0.00119] | -0.00098 |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_SHARED_NO_PBP | 268 | -0.00017 | [-0.00575, 0.00491] | -0.00035 |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_PBP_BONUS | 268 | -0.00055 | [-0.00678, 0.00430] | -0.00112 |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_SHARED_NO_PBP | 1167 | -0.00075 | [-0.00415, 0.00096] | -0.00151 |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_PBP_BONUS | 1167 | -0.00069 | [-0.00383, 0.00089] | -0.00137 |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_SHARED_NO_PBP | 324 | -0.00113 | [-0.00739, 0.00265] | -0.00226 |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_PBP_BONUS | 324 | -0.00086 | [-0.00699, 0.00372] | -0.00171 |

## 6. F3 Dec-2026 real Kalshi props (alt-OVER 35-70c, exact ceil taker fees)
- yes-over rows=3622, dates=17, games=107, cell counts={'ALL_PTS_OVER_35_70': 283, 'ALT_PTS_OVER_35_70': 15, 'SLASHER_HI_PTS_OVER_35_70': 106, 'SLASHER_FOULPRESS_PTS_OVER_35_70': 89, 'BONUS_OFF_HI_PTS_OVER_35_70': 161, 'SLASHER_BONUS_OFF_PTS_OVER_35_70': 56}.
| cell | model | n | dBrier_vs_mid | CI_gid_Brier | dLL_vs_mid | CI_gid_LL | taker_ROI_ev02 |
|---|---|---|---|---|---|---|---|
| ALL_PTS_OVER_35_70 | M_FTA | 283 | 0.00048 | [-0.00059, 0.00157] | 0.00102 | [-0.00128, 0.00341] | - |
| ALL_PTS_OVER_35_70 | M_TEAM | 283 | -0.00100 | [-0.00273, 0.00067] | -0.00227 | [-0.00597, 0.00134] | - |
| ALL_PTS_OVER_35_70 | M_CREW | 283 | 0.03787 | [0.01703, 0.06125] | 0.08656 | [0.03865, 0.13978] | -0.1095 |
| ALL_PTS_OVER_35_70 | M_INTER | 283 | 0.02601 | [0.00600, 0.04864] | 0.06334 | [0.01641, 0.11743] | -0.0917 |
| ALL_PTS_OVER_35_70 | M_CREATIVE | 283 | 0.02966 | [0.00811, 0.05220] | 0.07247 | [0.02310, 0.12829] | -0.0946 |
| ALL_PTS_OVER_35_70 | M_PBP_BONUS | 283 | 0.10903 | [0.06939, 0.15223] | 0.30714 | [0.19934, 0.42813] | -0.1095 |
| SLASHER_HI_PTS_OVER_35_70 | M_FTA | 106 | -0.00035 | [-0.00202, 0.00143] | -0.00073 | [-0.00433, 0.00314] | - |
| SLASHER_HI_PTS_OVER_35_70 | M_TEAM | 106 | -0.00111 | [-0.00415, 0.00186] | -0.00234 | [-0.00891, 0.00409] | - |
| SLASHER_HI_PTS_OVER_35_70 | M_CREW | 106 | 0.03614 | [0.00109, 0.07403] | 0.07809 | [-0.00058, 0.16265] | -0.1650 |
| SLASHER_HI_PTS_OVER_35_70 | M_INTER | 106 | 0.00881 | [-0.01889, 0.03558] | 0.01841 | [-0.04361, 0.07567] | -0.1046 |
| SLASHER_HI_PTS_OVER_35_70 | M_CREATIVE | 106 | 0.01275 | [-0.01540, 0.04105] | 0.02636 | [-0.03586, 0.08835] | -0.0738 |
| SLASHER_HI_PTS_OVER_35_70 | M_PBP_BONUS | 106 | 0.12286 | [0.05208, 0.19559] | 0.32617 | [0.14266, 0.52154] | -0.1650 |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_FTA | 89 | -0.00019 | [-0.00197, 0.00169] | -0.00035 | [-0.00418, 0.00370] | - |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_TEAM | 89 | -0.00171 | [-0.00469, 0.00144] | -0.00358 | [-0.00994, 0.00305] | - |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_CREW | 89 | 0.04403 | [0.00247, 0.08820] | 0.09748 | [0.00391, 0.19299] | -0.1961 |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_INTER | 89 | 0.01218 | [-0.01920, 0.04451] | 0.02819 | [-0.03960, 0.09591] | -0.1290 |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_CREATIVE | 89 | 0.01607 | [-0.01650, 0.04913] | 0.03573 | [-0.03568, 0.10687] | -0.1179 |
| SLASHER_FOULPRESS_PTS_OVER_35_70 | M_PBP_BONUS | 89 | 0.13184 | [0.05322, 0.21257] | 0.35790 | [0.15245, 0.57867] | -0.1961 |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_FTA | 161 | 0.00047 | [-0.00076, 0.00187] | 0.00094 | [-0.00173, 0.00391] | - |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_TEAM | 161 | -0.00031 | [-0.00241, 0.00206] | -0.00079 | [-0.00531, 0.00421] | - |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_CREW | 161 | 0.04282 | [0.01213, 0.07536] | 0.09589 | [0.02499, 0.17504] | -0.0765 |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_INTER | 161 | 0.02416 | [-0.00263, 0.05646] | 0.05754 | [-0.00658, 0.13843] | -0.0567 |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_CREATIVE | 161 | 0.03218 | [0.00360, 0.06481] | 0.07649 | [0.00605, 0.16019] | -0.0633 |
| BONUS_OFF_HI_PTS_OVER_35_70 | M_PBP_BONUS | 161 | 0.12804 | [0.06807, 0.18751] | 0.35372 | [0.19570, 0.52822] | -0.0765 |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_FTA | 56 | -0.00026 | [-0.00280, 0.00225] | -0.00060 | [-0.00595, 0.00474] | - |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_TEAM | 56 | -0.00018 | [-0.00397, 0.00377] | -0.00045 | [-0.00868, 0.00803] | - |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_CREW | 56 | 0.04991 | [-0.00636, 0.10476] | 0.10604 | [-0.01942, 0.22662] | -0.2137 |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_INTER | 56 | 0.01117 | [-0.03123, 0.04948] | 0.01966 | [-0.07296, 0.10355] | -0.1481 |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_CREATIVE | 56 | 0.01854 | [-0.02360, 0.06064] | 0.03354 | [-0.05967, 0.12834] | -0.1294 |
| SLASHER_BONUS_OFF_PTS_OVER_35_70 | M_PBP_BONUS | 56 | 0.17388 | [0.08043, 0.27247] | 0.43450 | [0.18841, 0.70402] | -0.2137 |

## 7. F3 game totals diagnostic (KXNBATOTAL, box-resolved outcomes)
- rows_35_70=856, dates=17, games=107, sigma_total=19.72, bonus_game_thr=0.1875.
| cell | model | n | dBrier_vs_mid | dLL_vs_mid | taker_ROI_ev02 |
|---|---|---|---|---|---|
| ALL_TOT_OVER_35_70 | M_TOTAL_FT | 856 | 0.17875 | 1.82152 | -0.0053 |
| ALL_TOT_OVER_35_70 | M_TOTAL_PBP | 856 | 0.13841 | 0.71674 | 0.0026 |
| MAIN_TOT_OVER_35_70 | M_TOTAL_FT | 107 | 0.16106 | 1.73612 | 0.0561 |
| MAIN_TOT_OVER_35_70 | M_TOTAL_PBP | 107 | 0.12523 | 0.68308 | 0.0649 |
| BONUS_HI_TOT_OVER_35_70 | M_TOTAL_FT | 488 | 0.21770 | 2.21841 | -0.0081 |
| BONUS_HI_TOT_OVER_35_70 | M_TOTAL_PBP | 488 | 0.16735 | 0.81736 | -0.0081 |
- No historical NBA game-total market odds exist locally, so F1/F2 game-total baseline comparison is structurally unavailable; these are F3 diagnostic cells only.

## 8. Mechanism & PBP validation
- PBP validation: {"n_team_games": 3158, "mean_def_bonus_early_rate": 0.20052248258391386, "r_rate_vs_pf100": 0.5631112162884985, "r_rate_vs_fta100": 0.11951446742886128, "by_season_mean_rate": {"2025-26": 0.18937855402112103, "2026-27": 0.23994252873563218}}
- F3 bonus-trigger descriptive: cover_rows=223, bonus_hi_hit=0.4783, bonus_lo_hit=0.4194
- Hist quadrants: {"slasher0_foulpress0": {"n": 9028, "hit_rate": 0.48637571998227735, "mean_p_B1": 0.5000253868873938, "mean_p_fta_p36": 2.320528549847521}, "slasher0_foulpress1": {"n": 5312, "hit_rate": 0.4851280120481928, "mean_p_B1": 0.4998448826122571, "mean_p_fta_p36": 2.4249194405588637}, "slasher1_foulpress0": {"n": 2788, "hit_rate": 0.47453371592539456, "mean_p_B1": 0.5004214846299819, "mean_p_fta_p36": 5.96973700092378}, "slasher1_foulpress1": {"n": 1998, "hit_rate": 0.494994994994995, "mean_p_B1": 0.5002305117464999, "mean_p_fta_p36": 6.091619738420707}}

## 9. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)
- shadow NBA dates=9 (['2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']), matched rows=740, note=maker_fill_simulator.standardize_shadow_cache + cell_stats on shadow_sim; strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; shadow NBA dates<15 => diagnostic only.
- ALL_PTS_OVER_35_70: n=89, n_fill=29, fill_rate=0.326, y_all=0.4270, y_fill=0.3793, AS=-0.0477, roi_fill=-0.2046, CI_gid=[-0.6622, 0.2728]
- SLASHER_HI_PTS_OVER_35_70: n=35, n_fill=9, fill_rate=0.257, y_all=0.3143, y_fill=0.2222, AS=-0.0921, roi_fill=-0.5098, CI_gid=[-1.0000, 0.2270]
- SLASHER_FOULPRESS_PTS_OVER_35_70: n=31, n_fill=8, fill_rate=0.258, y_all=0.2903, y_fill=0.2500, AS=-0.0403, roi_fill=-0.4269, CI_gid=[-1.0000, 0.4085]
- BONUS_OFF_HI_PTS_OVER_35_70: n=65, n_fill=23, fill_rate=0.354, y_all=0.4462, y_fill=0.3913, AS=-0.0548, roi_fill=-0.1803, CI_gid=[-0.7500, 0.3406]

## 10. Pass/Fail Gate
- `EDGE`: False | hist F1 pass=False, F2 pass=False, matched=False ([]); hist Kalshi-mid baseline available=False; hist both-baseline pass=False; F3 Kalshi-mid score pass=False (0 passing); F3 taker ROI pass=False (0 passing); maker ROI pass=False (0 passing).
- `DEPLOYABLE_FIX`: False | verdict=NO EDGE.
- Gate note: EDGE requires beating BOTH B1_market_close AND Kalshi mid on F1/F2 OOS plus positive net-of-fee F3 real-ask ROI (or fill-conditional maker ROI) with clustered 95% CI>0 and BH q<=0.05. No historical Kalshi mid exists for 2023-26 NBA props (quote_time_log NBA starts 2026-12-03), so the strict both-baseline F1/F2 gate is unverifiable and never certified; F1/F2 are scored vs real-vig consensus_main B1_market_close and F3 vs real Kalshi mid using real asks and exact ceil fees.

## 11. Why It Missed / Next Hypothesis
- Formal tests=178, BH<=0.05=0, Holm<=0.05=0. The real-vig closing line and Kalshi mid already absorb team foul rates, FTA draw and crew whistle; residual models rarely beat both-cluster CIs at BH q<=0.05. F3 cells are small per cell and every selected positive ROI CI spans zero or fails multiplicity. The strict dual-baseline F1/F2 gate is structurally unavailable (no historical Kalshi mid).
- Next hypothesis: collect 2023-24/2024-25 PBP or buy historical Kalshi mid; run a forward shadow panel with 15+ ET dates of PBP early-bonus trigger features and explicitly test the bonus-trigger x slasher interaction on live KXNBATOTAL ladders.

## 12. Verification & Artifacts
- frozen_evaluator variant=FBQ689_F3_PTS_OVER_35_70_M_INTER, preds_rows=283, metrics={"n": 283, "hit_rate": 0.4734982332155477, "brier": 0.2588488831889024, "log_loss": 0.7214805215116024, "brier_model": 0.2588488831889024, "brier_market": 0.23283560070671375, "brier_skill_vs_market": -0.11172381888006777, "ece_10bin": 0.15884716518767555, "roi_pre_fee": -0.03856502242152463, "roi_post_fee": -0.07608508291102149, "p_value_roi_post_fee_le0": 0.8905547226386806}; blind_recompute result=REPRO_OK_NO_EDGE; temp prediction dumps deleted.
- Artifacts: `fbq689_nba_custom_foul_bonus_early_quarter_fta_surge_props.py`, `fbq689_nba_custom_foul_bonus_early_quarter_fta_surge_props.json`, `fbq689_nba_custom_foul_bonus_early_quarter_fta_surge_props.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
- Runtime: 19.4s.
