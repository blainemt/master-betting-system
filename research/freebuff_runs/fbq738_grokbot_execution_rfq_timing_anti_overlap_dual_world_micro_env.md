# FBQ-738 — Execution & Portfolio Microstructure Suite

Run: 2026-12-26T16:34:24.955641-05:00 | elapsed 798.9s | B=2000 | MC_R=200 | seed=7382026

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- Read-only derived parquet/jsonl inputs (DuckDB in-memory); zero SQLite opened or written; zero API calls/bets/live wiring/secrets; `translated_main_fair` used=0; Nov 28-29 excluded; DNP/scalar excluded; exact Kalshi ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; spread<=0.05.
- ET `slate_date` alignment for F3: quote_time_log game_start_utc -> America/New_York date; box-score JSON timestamps converted to ET before any join.
- F3 coverage gate (>=15 ET dates, >=23k YES legs): True (YES legs=28629, YES dates=20, pregame ET dates=25, ingame rows=0)
- F3 per-sport coverage: {'NBA': {'sport': 'NBA', 'rows': 13519, 'dates': 17, 'gate': True}, 'NHL': {'sport': 'NHL', 'rows': 2102, 'dates': 14, 'gate': False}, 'NCAAB': {'sport': 'NCAAB', 'rows': 13008, 'dates': 19, 'gate': True}}

## 1. Kalshi RFQ timing & liquidity windows

- In-game windows: quote_time_log contains 0 in-game rows (pregame filter); halftime/TV-timeout windows unavailable -> fail-closed for in-game claims
- Liquidity curve by minutes-to-tip window (pregame):

| sport | window | n | median_spread_c | mean_spread_c | pct_1c | pct_5c | med_size |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | OPEN | 32136 | 4.00 | 8.10 | 0.236 | 0.611 | 30.0 |
| NBA | T120 | 29420 | 1.00 | 1.56 | 0.654 | 0.992 | 506.7 |
| NBA | T30 | 29507 | 2.00 | 2.10 | 0.497 | 0.969 | 539.0 |
| NBA | T60 | 29838 | 1.00 | 1.65 | 0.617 | 0.988 | 570.0 |
| NCAAB | OPEN | 23405 | 17.00 | 25.88 | 0.033 | 0.167 | 73.0 |
| NCAAB | T120 | 19211 | 2.00 | 2.63 | 0.399 | 0.962 | 513.0 |
| NCAAB | T15 | 263 | 1.00 | 1.76 | 0.620 | 0.981 | 863.4 |
| NCAAB | T30 | 20190 | 1.00 | 2.11 | 0.519 | 0.972 | 661.0 |
| NCAAB | T60 | 20190 | 2.00 | 2.32 | 0.472 | 0.968 | 582.3 |
| NFL | OPEN | 2234 | 1.00 | 1.48 | 0.649 | 0.998 | 3224.0 |
| NFL | T120 | 1631 | 1.00 | 1.06 | 0.937 | 1.000 | 23335.2 |
| NFL | T15 | 421 | 1.00 | 1.06 | 0.936 | 1.000 | 47429.7 |
| NFL | T30 | 1585 | 1.00 | 1.04 | 0.960 | 1.000 | 29881.6 |
| NFL | T60 | 1631 | 1.00 | 1.05 | 0.950 | 1.000 | 26870.3 |
| NHL | OPEN | 7741 | 2.00 | 3.36 | 0.274 | 0.901 | 139.0 |
| NHL | T120 | 7004 | 1.00 | 1.50 | 0.656 | 0.995 | 189.0 |
| NHL | T15 | 63 | 2.00 | 2.24 | 0.397 | 0.968 | 35.0 |
| NHL | T30 | 6968 | 1.00 | 1.64 | 0.621 | 0.992 | 212.0 |
| NHL | T60 | 6965 | 1.00 | 1.45 | 0.694 | 0.997 | 206.0 |

| timing cell | n | n_dates | roi | ci_gid | ci_date | p_cons | q_bh | p_holm | global_pass |
|---|---:|---:|---:|---|---|---:|---:|---:|---|
| M1_TIMING_OPEN_ROI | 12032 | 20 | -0.0881 | [-0.1121, -0.0634] | [-0.1116, -0.0663] | 1.0000 | 1.0000 | 1.0000 | False |
| M1_TIMING_T120_ROI | 26867 | 18 | -0.0615 | [-0.0782, -0.0443] | [-0.0753, -0.0476] | 1.0000 | 1.0000 | 1.0000 | False |
| M1_TIMING_T60_ROI | 28085 | 18 | -0.0610 | [-0.0784, -0.0434] | [-0.0760, -0.0468] | 1.0000 | 1.0000 | 1.0000 | False |
| M1_TIMING_T30_ROI | 27781 | 18 | -0.0592 | [-0.0770, -0.0426] | [-0.0717, -0.0459] | 1.0000 | 1.0000 | 1.0000 | False |
| M1_TIMING_T15_ROI | 148 | 3 | -0.4145 | [-0.7274, -0.0696] | [-0.8888, -0.2974] | 1.0000 | 1.0000 | 1.0000 | False |
| M1_TIMING_DIFF_T120_vs_OPEN | 11748 | None | None | [0.0016, 0.0081] | [0.0014, 0.0100] | 0.0045 | 0.0253 | 0.5667 | False |
| M1_TIMING_DIFF_T60_vs_OPEN | 11815 | None | None | [0.0012, 0.0078] | [0.0006, 0.0092] | 0.0165 | 0.0836 | 1.0000 | False |
| M1_TIMING_DIFF_T30_vs_OPEN | 11559 | None | None | [0.0006, 0.0082] | [-0.0002, 0.0101] | 0.0310 | 0.1308 | 1.0000 | False |

- Spread tighten T30-OPEN: 0.488c n=11559 dates=18 ci_date=[0.2742, 0.7931] p=0.0005 q_bh=0.0040 p_holm=0.0670
- Maker diagnostic: ran=True source=fbq404_work/shadow_sim.parquet ET_dates=10 maker_claim_allowed=False E[y|ask_crosses_bid_pretip]=0.5270 n=1260 fill_rate_at_L=0.1261 | shadow_sim covers 10 ET dates (<15 required): diagnostic only, never a maker ROI/EDGE claim

## 2. Portfolio anti-overlap across daily slips

| panel | N | dates | ROI naive | ROI anti | ROI diff | CI_date ROI diff | DD naive | DD anti | DD impr | CI_boot DD | p_dd | q_dd | cov naive | cov anti | cov red | CI_date cov | q_cov | fallback |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|
| F3 | 10 | 20 | -0.0253 | -0.0265 | -0.0012 | [-0.0037, 0.0012] | 19.31 | 20.18 | -0.87 | [-2.85, 0.94] | 0.8133 | 1.0000 | 0.0554 | 0.0000 | 0.0554 | [0.0387, 0.0749] | 0.0010 | 0.000 |
| F3 | 15 | 20 | -0.0272 | -0.0253 | 0.0019 | [0.0003, 0.0036] | 30.71 | 28.98 | 1.73 | [0.16, 4.12] | 0.0138 | 0.0723 | 0.0821 | 0.0135 | 0.0685 | [0.0475, 0.0927] | 0.0010 | 0.000 |
| F3 | 20 | 20 | -0.0263 | -0.0271 | -0.0008 | [-0.0029, 0.0012] | 39.75 | 41.24 | -1.49 | [-4.53, 1.83] | 0.7695 | 1.0000 | 0.1063 | 0.0272 | 0.0791 | [0.0522, 0.1029] | 0.0010 | 0.000 |
| F3 | 25 | 20 | -0.0261 | -0.0259 | 0.0002 | [-0.0014, 0.0016] | 49.32 | 49.17 | 0.15 | [-2.73, 3.19] | 0.4182 | 0.8707 | 0.1296 | 0.0362 | 0.0934 | [0.0649, 0.1223] | 0.0010 | 0.000 |
| F1 | 10 | 190 | -0.0611 | -0.0543 | 0.0068 | [0.0031, 0.0105] | 460.31 | 409.06 | 51.25 | [21.37, 79.11] | 0.0004 | 0.0034 | 0.1484 | 0.0693 | 0.0792 | [0.0683, 0.0898] | 0.0010 | 0.000 |
| F1 | 15 | 184 | -0.0608 | -0.0541 | 0.0067 | [0.0028, 0.0106] | 665.82 | 592.96 | 72.86 | [30.96, 116.82] | 0.0004 | 0.0034 | 0.1989 | 0.1066 | 0.0923 | [0.0773, 0.1060] | 0.0010 | 0.041 |
| F1 | 20 | 175 | -0.0595 | -0.0521 | 0.0073 | [0.0040, 0.0110] | 819.66 | 718.58 | 101.08 | [52.70, 151.88] | 0.0002 | 0.0019 | 0.2284 | 0.1166 | 0.1118 | [0.0977, 0.1262] | 0.0010 | 0.017 |
| F1 | 25 | 171 | -0.0591 | -0.0514 | 0.0076 | [0.0044, 0.0111] | 995.74 | 864.35 | 131.39 | [74.77, 189.00] | 0.0001 | 0.0010 | 0.2639 | 0.1529 | 0.1110 | [0.0951, 0.1266] | 0.0010 | 0.012 |
| F2 | 10 | 190 | -0.0649 | -0.0613 | 0.0036 | [-0.0004, 0.0077] | 492.56 | 464.97 | 27.59 | [-3.63, 57.91] | 0.0386 | 0.1504 | 0.1508 | 0.0716 | 0.0791 | [0.0681, 0.0891] | 0.0010 | 0.000 |
| F2 | 15 | 185 | -0.0651 | -0.0592 | 0.0059 | [0.0018, 0.0104] | 721.89 | 655.71 | 66.19 | [18.85, 111.91] | 0.0024 | 0.0140 | 0.2061 | 0.1196 | 0.0865 | [0.0709, 0.1011] | 0.0010 | 0.031 |
| F2 | 20 | 180 | -0.0670 | -0.0612 | 0.0058 | [0.0022, 0.0098] | 966.04 | 883.60 | 82.43 | [30.38, 138.73] | 0.0010 | 0.0063 | 0.2478 | 0.1504 | 0.0973 | [0.0819, 0.1124] | 0.0010 | 0.039 |
| F2 | 25 | 167 | -0.0655 | -0.0597 | 0.0058 | [0.0023, 0.0095] | 1082.85 | 985.34 | 97.51 | [38.30, 155.35] | 0.0006 | 0.0043 | 0.2680 | 0.1644 | 0.1037 | [0.0870, 0.1204] | 0.0010 | 0.023 |

- Anti-overlap panel passes (DD+cov global BH/Holm & ROI non-inferior): {'F3': [], 'F1': [20, 25], 'F2': []}

## 3. Dual-world questionable-player beneficiary module

- {"p_plays_by_status": {"all_3seasons": {"Questionable": 0.45095168374816985, "Doubtful": 0.009426551453260016, "Probable": 0.9114766940853898}, "2023-24": {"Questionable": 0.44930340557275544, "Doubtful": 0.01238390092879257, "Probable": 0.9072426937738246}, "2023-24..2024-25": {"Questionable": 0.4462470680218921, "Doubtful": 0.011816838995568686, "Probable": 0.9099941554646406}}, "injury_uncertain_rows_hist": 11572, "injury_uncertain_players": 673, "pair_table_rows_all": 81412, "pair_table_rows_2324": 32212, "pair_table_rows_h1": 21372, "pair_table_rows_2324_2425": 57164, "hist_nba_rows": 72946, "hist_nba_dw_active_rows": 22899, "hist_nba_dw_active_dates": 374, "f3_uncertain_q_rows": 49, "f3_uncertain_q_players": 36, "f3_nba_rows": 13519, "f3_nba_dw_active_rows": 1130, "f3_nba_dw_active_dates": 14}

## 4. Physical micro-environment layer & creative variables

| cell | sport | n | dates | dBrier | CI_gid | CI_date | p | q_bh | p_holm | pass_dbrier | ROI_sel | q_bh_roi | pass_roi |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---|
| M3_DW_DELTA_HIST_F1 | NBA | 24979 | 161 | 0.000214 | [-0.000045, 0.000461] | [-0.000045, 0.000455] | 0.0950 | 0.2723 | 1.0000 | False | -0.1262 (n=24979) | 1.0000 | False |
| M3_DW_DELTA_HIST_F2 | NBA | 23446 | 159 | 0.000247 | [-0.000007, 0.000504] | [0.000011, 0.000483] | 0.0570 | 0.2014 | 1.0000 | False | -0.1283 (n=23446) | 1.0000 | False |
| M3_DW_DELTA_F3 | NBA | 13519 | 17 | -0.000121 | [-0.000311, 0.000076] | [-0.000303, 0.000042] | 0.2249 | 0.5259 | 1.0000 | False | -0.0552 (n=13519) | 1.0000 | False |
| M3_DW_HASQ_HIST_F1 | NBA | 24979 | 161 | 0.000216 | [-0.000040, 0.000452] | [-0.000015, 0.000453] | 0.0910 | 0.2711 | 1.0000 | False | -0.1262 (n=24979) | 1.0000 | False |
| M3_DW_HASQ_HIST_F2 | NBA | 23446 | 159 | 0.000282 | [0.000050, 0.000523] | [0.000034, 0.000522] | 0.0240 | 0.1105 | 1.0000 | False | -0.1283 (n=23446) | 1.0000 | False |
| M3_DW_HASQ_F3 | NBA | 13519 | 17 | -0.000141 | [-0.000365, 0.000076] | [-0.000341, 0.000041] | 0.1939 | 0.4754 | 1.0000 | False | -0.0552 (n=13519) | 1.0000 | False |
| M3_DW_NQ_HIST_F1 | NBA | 24979 | 161 | 0.000211 | [-0.000038, 0.000448] | [-0.000016, 0.000439] | 0.0980 | 0.2757 | 1.0000 | False | -0.1262 (n=24979) | 1.0000 | False |
| M3_DW_NQ_HIST_F2 | NBA | 23446 | 159 | 0.000276 | [0.000039, 0.000505] | [0.000026, 0.000521] | 0.0340 | 0.1359 | 1.0000 | False | -0.1283 (n=23446) | 1.0000 | False |
| M3_DW_NQ_F3 | NBA | 13519 | 17 | -0.000133 | [-0.000348, 0.000067] | [-0.000326, 0.000042] | 0.2109 | 0.5009 | 1.0000 | False | -0.0552 (n=13519) | 1.0000 | False |
| M3_DW_DELTA_X_NQ_HIST_F1 | NBA | 24979 | 161 | 0.000191 | [-0.000057, 0.000438] | [-0.000055, 0.000433] | 0.1399 | 0.3667 | 1.0000 | False | -0.1262 (n=24979) | 1.0000 | False |
| M3_DW_DELTA_X_NQ_HIST_F2 | NBA | 23446 | 159 | 0.000260 | [0.000027, 0.000513] | [0.000012, 0.000484] | 0.0450 | 0.1709 | 1.0000 | False | -0.1283 (n=23446) | 1.0000 | False |
| M3_DW_DELTA_X_NQ_F3 | NBA | 13519 | 17 | -0.000121 | [-0.000319, 0.000072] | [-0.000314, 0.000043] | 0.2089 | 0.5009 | 1.0000 | False | -0.0552 (n=13519) | 1.0000 | False |
| M4_NBA_ALT_VISITOR_HIST_F1 | NBA | 24979 | 161 | 0.000254 | [-0.000016, 0.000516] | [0.000010, 0.000499] | 0.0700 | 0.2363 | 1.0000 | False | -0.1262 (n=24979) | 1.0000 | False |
| M4_NBA_ALT_VISITOR_HIST_F2 | NBA | 23446 | 159 | 0.000192 | [-0.000064, 0.000443] | [-0.000065, 0.000437] | 0.1379 | 0.3667 | 1.0000 | False | -0.1283 (n=23446) | 1.0000 | False |
| M4_NBA_ALT_VISITOR_F3 | NBA | 13519 | 17 | -0.000139 | [-0.000326, 0.000060] | [-0.000326, 0.000032] | 0.1769 | 0.4408 | 1.0000 | False | -0.0552 (n=13519) | 1.0000 | False |
| M4_NBA_B2B_HIST_F1 | NBA | 24979 | 161 | 0.000228 | [-0.000014, 0.000483] | [-0.000013, 0.000466] | 0.0690 | 0.2363 | 1.0000 | False | -0.1262 (n=24979) | 1.0000 | False |
| M4_NBA_B2B_HIST_F2 | NBA | 23446 | 159 | 0.000292 | [0.000041, 0.000542] | [0.000040, 0.000547] | 0.0240 | 0.1105 | 1.0000 | False | -0.1283 (n=23446) | 1.0000 | False |
| M4_NBA_B2B_F3 | NBA | 13519 | 17 | -0.000092 | [-0.000297, 0.000121] | [-0.000264, 0.000046] | 0.3808 | 0.8039 | 1.0000 | False | -0.0552 (n=13519) | 1.0000 | False |
| M4_CV_ROAD_B2B_TZ_HIST_F1 | NBA | 24979 | 161 | 0.000180 | [-0.000082, 0.000443] | [-0.000057, 0.000430] | 0.1569 | 0.4043 | 1.0000 | False | -0.1262 (n=24979) | 1.0000 | False |
| M4_CV_ROAD_B2B_TZ_HIST_F2 | NBA | 23446 | 159 | 0.000285 | [0.000040, 0.000530] | [0.000047, 0.000532] | 0.0240 | 0.1105 | 1.0000 | False | -0.1283 (n=23446) | 1.0000 | False |
| M4_CV_ROAD_B2B_TZ_F3 | NBA | 13519 | 17 | -0.000116 | [-0.000310, 0.000083] | [-0.000293, 0.000052] | 0.2639 | 0.5986 | 1.0000 | False | -0.0552 (n=13519) | 1.0000 | False |
| M4_NHL_ALT_VISITOR_F3 | NHL | 2102 | 14 | -0.001024 | [-0.002173, 0.000022] | [-0.001616, -0.000520] | 0.0540 | 0.1953 | 1.0000 | False | -0.6507 (n=52) | 1.0000 | False |
| M4_NHL_B2B_HIST_F1 | NHL | 3005 | 95 | 0.000013 | [-0.001263, 0.001405] | [-0.001392, 0.001309] | 0.9945 | 1.0000 | 1.0000 | False | -0.1204 (n=3005) | 1.0000 | False |
| M4_NHL_B2B_HIST_F2 | NHL | 3061 | 91 | 0.001125 | [0.000117, 0.002173] | [0.000123, 0.002220] | 0.0340 | 0.1359 | 1.0000 | False | -0.1629 (n=3061) | 1.0000 | False |
| M4_NHL_B2B_F3 | NHL | 2084 | 14 | -0.000081 | [-0.000817, 0.000687] | [-0.000646, 0.000454] | 0.8646 | 1.0000 | 1.0000 | False | -0.1365 (n=2084) | 1.0000 | False |
| M4_NHL_HOME_HIST_F1 | NHL | 3005 | 95 | -0.000177 | [-0.001359, 0.001065] | [-0.001369, 0.001054] | 0.7546 | 1.0000 | 1.0000 | False | -0.1204 (n=3005) | 1.0000 | False |
| M4_NHL_HOME_HIST_F2 | NHL | 3061 | 91 | 0.000863 | [-0.000049, 0.001806] | [-0.000071, 0.001798] | 0.0840 | 0.2659 | 1.0000 | False | -0.1629 (n=3061) | 1.0000 | False |
| M4_NHL_HOME_F3 | NHL | 2084 | 14 | -0.000174 | [-0.000952, 0.000654] | [-0.000892, 0.000517] | 0.7056 | 1.0000 | 1.0000 | False | -0.1365 (n=2084) | 1.0000 | False |
| M4_NHL_RINK_HOME_HIST_F1 | NHL | 3005 | 95 | -0.000310 | [-0.001492, 0.000842] | [-0.001581, 0.000922] | 0.6177 | 1.0000 | 1.0000 | False | -0.1204 (n=3005) | 1.0000 | False |
| M4_NHL_RINK_HOME_HIST_F2 | NHL | 3061 | 91 | 0.000904 | [0.000041, 0.001749] | [0.000008, 0.001822] | 0.0500 | 0.1853 | 1.0000 | False | -0.1629 (n=3061) | 1.0000 | False |
| M4_NHL_RINK_HOME_F3 | NHL | 2102 | 14 | -0.000184 | [-0.001025, 0.000632] | [-0.000860, 0.000460] | 0.6567 | 1.0000 | 1.0000 | False | -0.1300 (n=2102) | 1.0000 | False |
| M4_CV_RINK_HOME_REST_HIST_F1 | NHL | 3005 | 95 | -0.000660 | [-0.001970, 0.000686] | [-0.001990, 0.000654] | 0.3598 | 0.7703 | 1.0000 | False | -0.1204 (n=3005) | 1.0000 | False |
| M4_CV_RINK_HOME_REST_HIST_F2 | NHL | 3061 | 91 | 0.001037 | [0.000110, 0.001917] | [0.000182, 0.001928] | 0.0290 | 0.1259 | 1.0000 | False | -0.1629 (n=3061) | 1.0000 | False |
| M4_CV_RINK_HOME_REST_F3 | NHL | 2102 | 14 | -0.000114 | [-0.000877, 0.000675] | [-0.000736, 0.000494] | 0.8146 | 1.0000 | 1.0000 | False | -0.1300 (n=2102) | 1.0000 | False |
| M4_NFL_WIND15_HIST_F1 | NFL | 13172 | 49 | -0.000326 | [-0.000789, 0.000074] | [-0.000807, 0.000082] | 0.1359 | 0.3667 | 1.0000 | False | -0.1077 (n=13172) | 1.0000 | False |
| M4_NFL_WIND15_HIST_F2 | NFL | 14584 | 48 | 0.000053 | [-0.000120, 0.000215] | [-0.000124, 0.000216] | 0.5517 | 1.0000 | 1.0000 | False | -0.1360 (n=14584) | 1.0000 | False |
| M4_NFL_OUTDOOR_HIST_F1 | NFL | 13172 | 49 | -0.000038 | [-0.000762, 0.000653] | [-0.000646, 0.000574] | 0.9185 | 1.0000 | 1.0000 | False | -0.1077 (n=13172) | 1.0000 | False |
| M4_NFL_OUTDOOR_HIST_F2 | NFL | 14584 | 48 | 0.000095 | [-0.000557, 0.000729] | [-0.000589, 0.000764] | 0.7646 | 1.0000 | 1.0000 | False | -0.1360 (n=14584) | 1.0000 | False |
| M4_NFL_BAD_WEATHER_HIST_F1 | NFL | 13172 | 49 | -0.000359 | [-0.000777, 0.000047] | [-0.000803, 0.000043] | 0.0840 | 0.2659 | 1.0000 | False | -0.1077 (n=13172) | 1.0000 | False |
| M4_NFL_BAD_WEATHER_HIST_F2 | NFL | 14584 | 48 | -0.000003 | [-0.000042, 0.000034] | [-0.000043, 0.000036] | 0.8576 | 1.0000 | 1.0000 | False | -0.1360 (n=14584) | 1.0000 | False |
| M4_NFL_WIND_PASS_STACK_HIST_F1 | NFL | 13172 | 49 | -0.000295 | [-0.000718, 0.000115] | [-0.000795, 0.000126] | 0.1749 | 0.4408 | 1.0000 | False | -0.1077 (n=13172) | 1.0000 | False |
| M4_NFL_WIND_PASS_STACK_HIST_F2 | NFL | 14584 | 48 | 0.000054 | [-0.000175, 0.000282] | [-0.000191, 0.000273] | 0.7026 | 1.0000 | 1.0000 | False | -0.1360 (n=14584) | 1.0000 | False |
| M4_CV_WIND_COLD_OUTDOOR_HIST_F2 | NFL | 14584 | 48 | -0.000685 | [-0.001772, 0.000026] | [-0.001733, 0.000026] | 0.2739 | 0.6122 | 1.0000 | False | -0.4537 (n=143) | None | False |
| M4_NCAAB_NEUTRAL_HIST_F2 | NCAAB | 16716 | 145 | -0.000122 | [-0.000264, 0.000021] | [-0.000252, 0.000010] | 0.0930 | 0.2717 | 1.0000 | False | -0.0777 (n=16716) | 1.0000 | False |
| M4_NCAAB_CONF_HIST_F2 | NCAAB | 16716 | 145 | -0.000114 | [-0.000249, 0.000015] | [-0.000249, 0.000018] | 0.0910 | 0.2711 | 1.0000 | False | -0.0777 (n=16716) | 1.0000 | False |
| M4_NCAAB_EARLY_HIST_F2 | NCAAB | 16716 | 145 | -0.000118 | [-0.000254, 0.000015] | [-0.000261, 0.000023] | 0.0900 | 0.2711 | 1.0000 | False | -0.0777 (n=16716) | 1.0000 | False |
| M4_CV_CONT_DIFF_HIST_F2 | NCAAB | 16716 | 145 | -0.000106 | [-0.000225, 0.000018] | [-0.000232, 0.000022] | 0.1089 | 0.3011 | 1.0000 | False | -0.0777 (n=16716) | 1.0000 | False |
| M4_CV_NEUTRAL_CONF_HIST_F2 | NCAAB | 16716 | 145 | -0.000066 | [-0.000198, 0.000064] | [-0.000190, 0.000061] | 0.3418 | 0.7530 | 1.0000 | False | -0.0777 (n=16716) | 1.0000 | False |

- Creative vars: `cv_wind_cold_outdoor` (outdoor x wind>=15 x cold<=32), `cv_road_b2b_tz` (road x B2B x |tz|), `cv_rink_home_rest` (home x not-B2B x rink SOG), `dw_delta_z_x_nq` (dual-world delta z x uncertain teammate count), `cv_cont_diff` (home-away continuity), `cv_neutral_conf` (neutral x conference).

## 5. Multiplicity, frozen evaluation & verdict

- Global tests=152 BH<=0.05=28 Holm<=0.05=16 CI>0+global pass=16
- Predictive arms passing full dual-baseline gate: []
- Module 1 ROI pass tests: []; spread pass: []
- Module 2 deployable=False; panel_ok={'F3': [], 'F1': [20, 25], 'F2': []}
- Verdict notes: ['best historical dBrier=0.0011 (M4_NHL_B2B F2)', 'best F3 dBrier_mid=-0.0001 (M4_NHL_B2B n=2084 dates=14)', 'predictive arms passing full dual-baseline gate=0', 'no execution-timing ROI or portfolio risk-improvement arm passes CI>0 + global BH/Holm + dual-baseline gates']
- Strongest counterargument: risk/execution improvements do not create predictive EV over the market; EDGE requires an arm to beat BOTH B1_market_close (F1/F2) and Kalshi mid/ask (F3) with game/date-clustered CI>0 and global BH/Holm<=0.05. Predictive pass arms=0; F3 NHL dates=14 (<15 fail-closed for NHL F3).
- frozen_evaluator: ran=True rows=15621 metrics={"n": 15621, "brier": 0.13552082982902747, "brier_model": 0.13552082982902747, "brier_market": 0.13542770629281095, "brier_skill_vs_market": -0.0006876254406551485, "log_loss": 0.43367581391148197, "ece_10bin": 0.013221913562808519, "roi_pre_fee": -0.05515429338739169, "roi_post_fee": -0.09902581286149899, "hit_rate": 0.36726201907688366, "p_value_roi_post_fee_le0": 1.0} blind_recompute={"result": "REPRO_OK_NO_EDGE", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 15621, "checked": true, "corr": 0.6462328541845734, "brier": 0.13542770629281095, "brier_inverse": 0.5851684399206196, "std_p_mkt": 0.3082286453733009, "diagnostic": "label sanity OK: n=15621, corr(p_mkt, y)=0.646233, brier(p_mkt, 
- Temp frozen files deleted=True; retained preds CSV=False; work dir deleted=True.
- Artifacts: `fbq738_grokbot_execution_rfq_timing_anti_overlap_dual_world_micro_env.md`, `fbq738_grokbot_execution_rfq_timing_anti_overlap_dual_world_micro_env.json`, `fbq738_grokbot_execution_rfq_timing_anti_overlap_dual_world_micro_env.py`, 5-line append to `MASTER_FINDINGS.md`.
