# FBQ-592 - Live In-Game NHL P3 1-Goal Game (10:00..4:00 Left) x Coach Empty-Net Pull-Time Aggressiveness -> Live Alt-Total OVER & Favorite -1.5

Generated: 2026-12-25T22:20:46Z  |  Seed: 592  |  B=2000  |  Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Data & coverage

- Global quote_time_log audit: rows=2,985,974, unique legs=65,572, games=1,094, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,802, settled ET dates=23.
- Global full F3 coverage gate (15+ ET dates / 23k+ legs): **True**.
- F3 pregame real Kalshi panel: tickers=1,507, games=118, ET dates=16 (2026-12-03..2026-12-22), side legs=3,014; band counts=`{"35_70": {"n": 733, "n_games": 118, "n_dates": 16, "yes": 344, "no": 389}, "ALL_VALID": {"n": 2609, "n_games": 118, "n_dates": 16, "yes": 1298, "no": 1311}}`; Nov 28-29 excluded.
- Settlement validation (box final scores vs Kalshi settled JSON; FBQ-496 style): `{"panel_total": {"n": 498, "agree": 498, "rate": 1.0}, "panel_spread": {"n": 320, "agree": 320, "rate": 1.0}, "all_mapped_total": {"n": 1000, "agree": 1000, "rate": 1.0}, "all_mapped_spread": {"n": 1000, "agree": 1000, "rate": 1.0}}`.
- Historical F1/F2: games=3,932 per fold; PBP states=31,303 across 1,886 games; zero gid overlap in folds.
- Live capture: P3 1-goal states=321 games=31 ET dates=10 (2026-12-10..2026-12-23); anchored states=321.
- Live real Kalshi ladder quotes: rows=95 games=5 ET dates=3 (2026-12-10..2026-12-12); live coverage gate=False (<15 ET dates).

## 2. Historical OOS live-state results (F1/F2) vs B1_live_market

| Fold | Target | Model | n states | games | dates | B1 Brier | Model Brier | dBrier | dBrier CI(gid) | dBrier CI(date) | dLogLoss |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| F1 | y_next | coach | 10,904 | 634 | 171 | 0.20128 | 0.20495 | -0.00367 | [-0.0099, +0.0023] | [-0.0099, +0.0023] | -0.00960 |
| F1 | y_next | pbp | 10,904 | 634 | 171 | 0.20128 | 0.24548 | -0.04420 | [-0.0595, -0.0282] | [-0.0588, -0.0300] | -0.09289 |
| F1 | y_next | full | 10,904 | 634 | 171 | 0.20128 | 0.25375 | -0.05247 | [-0.0711, -0.0344] | [-0.0717, -0.0339] | -0.11505 |
| F1 | y_fav15 | coach | 10,904 | 634 | 171 | 0.25619 | 0.26276 | -0.00657 | [-0.0169, +0.0040] | [-0.0165, +0.0030] | -0.01682 |
| F1 | y_fav15 | pbp | 10,904 | 634 | 171 | 0.25619 | 0.29018 | -0.03399 | [-0.0460, -0.0227] | [-0.0446, -0.0224] | -0.09661 |
| F1 | y_fav15 | full | 10,904 | 634 | 171 | 0.25619 | 0.28972 | -0.03352 | [-0.0475, -0.0209] | [-0.0477, -0.0203] | -0.10025 |
| F1 | y_plus2 | coach | 10,904 | 634 | 171 | 0.24344 | 0.25007 | -0.00664 | [-0.0138, +0.0000] | [-0.0129, -0.0003] | -0.01425 |
| F1 | y_plus2 | pbp | 10,904 | 634 | 171 | 0.24344 | 0.24925 | -0.00581 | [-0.0137, +0.0020] | [-0.0137, +0.0016] | -0.01296 |
| F1 | y_plus2 | full | 10,904 | 634 | 171 | 0.24344 | 0.25542 | -0.01198 | [-0.0228, -0.0012] | [-0.0221, -0.0024] | -0.02752 |
| F2 | y_next | coach | 11,078 | 669 | 156 | 0.18136 | 0.18423 | -0.00287 | [-0.0073, +0.0015] | [-0.0070, +0.0014] | -0.00668 |
| F2 | y_next | pbp | 11,078 | 669 | 156 | 0.18136 | 0.18461 | -0.00325 | [-0.0068, +0.0006] | [-0.0067, +0.0004] | -0.00680 |
| F2 | y_next | full | 11,078 | 669 | 156 | 0.18136 | 0.18834 | -0.00698 | [-0.0134, -0.0005] | [-0.0131, -0.0008] | -0.01507 |
| F2 | y_fav15 | coach | 11,078 | 669 | 156 | 0.24808 | 0.25043 | -0.00235 | [-0.0091, +0.0041] | [-0.0093, +0.0043] | -0.00501 |
| F2 | y_fav15 | pbp | 11,078 | 669 | 156 | 0.24808 | 0.24934 | -0.00125 | [-0.0039, +0.0014] | [-0.0039, +0.0015] | -0.00280 |
| F2 | y_fav15 | full | 11,078 | 669 | 156 | 0.24808 | 0.25109 | -0.00301 | [-0.0107, +0.0042] | [-0.0101, +0.0035] | -0.00684 |
| F2 | y_plus2 | coach | 11,078 | 669 | 156 | 0.24863 | 0.25269 | -0.00406 | [-0.0079, -0.0001] | [-0.0076, -0.0003] | -0.00862 |
| F2 | y_plus2 | pbp | 11,078 | 669 | 156 | 0.24863 | 0.25582 | -0.00718 | [-0.0123, -0.0025] | [-0.0118, -0.0025] | -0.01534 |
| F2 | y_plus2 | full | 11,078 | 669 | 156 | 0.24863 | 0.25954 | -0.01090 | [-0.0175, -0.0050] | [-0.0168, -0.0052] | -0.02379 |

## 3. Historical OOS pregame ticker results (F1/F2) vs B1_market_close

| Fold | Market | Model | n tickers | games | dates | B1 Brier | Model Brier | dBrier | dBrier CI(gid) | dBrier CI(date) |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| F1 | total | coach | 10,515 | 1312 | 178 | 0.15260 | 0.15296 | -0.00036 | [-0.0012, +0.0005] | [-0.0012, +0.0005] |
| F1 | total | full | 10,515 | 1312 | 178 | 0.15260 | 0.15396 | -0.00136 | [-0.0030, +0.0004] | [-0.0032, +0.0005] |
| F1 | spread | coach | 5,248 | 1312 | 178 | 0.17994 | 0.18004 | -0.00010 | [-0.0008, +0.0007] | [-0.0009, +0.0007] |
| F1 | spread | full | 5,248 | 1312 | 178 | 0.17994 | 0.18064 | -0.00069 | [-0.0020, +0.0006] | [-0.0019, +0.0005] |
| F2 | total | coach | 10,496 | 1312 | 167 | 0.14882 | 0.14886 | -0.00005 | [-0.0006, +0.0005] | [-0.0006, +0.0006] |
| F2 | total | full | 10,496 | 1312 | 167 | 0.14882 | 0.14939 | -0.00057 | [-0.0014, +0.0003] | [-0.0015, +0.0003] |
| F2 | spread | coach | 5,248 | 1312 | 167 | 0.17698 | 0.17659 | 0.00039 | [-0.0002, +0.0010] | [-0.0002, +0.0011] |
| F2 | spread | full | 5,248 | 1312 | 167 | 0.17698 | 0.17715 | -0.00017 | [-0.0010, +0.0007] | [-0.0011, +0.0007] |

## 4. F3 Dec-2026 pregame real Kalshi ask results

| Band | Market | Model | Arm | n | dates | ask | hit | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | dLogLoss |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | total | coach | ALL | 493 | 16 | 0.5127 | 0.5030 | -0.0557 | [-0.0723, -0.0403] | [-0.0715, -0.0400] | -0.00051 | -0.00100 |
| 35_70 | total | coach | YES | 243 | 16 | 0.5277 | 0.5514 | 0.0068 | [-0.1308, +0.1461] | [-0.0957, +0.1325] | -0.00063 | -0.00125 |
| 35_70 | total | coach | NO | 250 | 16 | 0.4982 | 0.4560 | -0.1200 | [-0.2815, +0.0336] | [-0.2756, -0.0104] | -0.00040 | -0.00076 |
| 35_70 | total | coach | EDGE_ASK | 57 | 13 | 0.5454 | 0.5263 | -0.0692 | [-0.3523, +0.2085] | [-0.2975, +0.1171] | -0.00342 | -0.00696 |
| 35_70 | total | coach | EDGE_MID | 81 | 14 | 0.5426 | 0.5679 | 0.0094 | [-0.2339, +0.2405] | [-0.1918, +0.1515] | -0.00081 | -0.00147 |
| 35_70 | total | full | ALL | 493 | 16 | 0.5127 | 0.5030 | -0.0557 | [-0.0725, -0.0405] | [-0.0708, -0.0387] | 0.00036 | 0.00095 |
| 35_70 | total | full | YES | 243 | 16 | 0.5277 | 0.5514 | 0.0068 | [-0.1321, +0.1445] | [-0.0990, +0.1408] | 0.00011 | 0.00038 |
| 35_70 | total | full | NO | 250 | 16 | 0.4982 | 0.4560 | -0.1200 | [-0.2717, +0.0359] | [-0.2582, -0.0114] | 0.00060 | 0.00150 |
| 35_70 | total | full | EDGE_ASK | 107 | 15 | 0.5281 | 0.5701 | 0.0401 | [-0.1730, +0.2494] | [-0.1277, +0.2083] | 0.00052 | 0.00130 |
| 35_70 | total | full | EDGE_MID | 129 | 16 | 0.5320 | 0.5736 | 0.0392 | [-0.1609, +0.2336] | [-0.1085, +0.2023] | 0.00065 | 0.00149 |
| 35_70 | spread | coach | ALL | 240 | 16 | 0.5337 | 0.5250 | -0.0518 | [-0.0952, -0.0091] | [-0.0927, -0.0080] | -0.00189 | -0.00401 |
| 35_70 | spread | coach | YES | 101 | 16 | 0.4158 | 0.4356 | -0.0005 | [-0.2405, +0.2424] | [-0.2602, +0.2463] | -0.00235 | -0.00495 |
| 35_70 | spread | coach | NO | 139 | 16 | 0.6193 | 0.5899 | -0.0772 | [-0.2183, +0.0614] | [-0.2417, +0.1073] | -0.00155 | -0.00333 |
| 35_70 | spread | coach | EDGE_ASK | 43 | 16 | 0.5481 | 0.5116 | -0.0995 | [-0.3464, +0.1589] | [-0.3758, +0.1696] | -0.00507 | -0.01069 |
| 35_70 | spread | coach | EDGE_MID | 60 | 16 | 0.5588 | 0.5333 | -0.0786 | [-0.2924, +0.1246] | [-0.3049, +0.1385] | -0.00361 | -0.00784 |
| 35_70 | spread | full | ALL | 240 | 16 | 0.5337 | 0.5250 | -0.0518 | [-0.0976, -0.0100] | [-0.0943, -0.0048] | -0.00164 | -0.00339 |
| 35_70 | spread | full | YES | 101 | 16 | 0.4158 | 0.4356 | -0.0005 | [-0.2261, +0.2399] | [-0.2706, +0.2305] | -0.00208 | -0.00429 |
| 35_70 | spread | full | NO | 139 | 16 | 0.6193 | 0.5899 | -0.0772 | [-0.2229, +0.0574] | [-0.2365, +0.0923] | -0.00132 | -0.00274 |
| 35_70 | spread | full | EDGE_ASK | 59 | 16 | 0.5569 | 0.5424 | -0.0599 | [-0.2840, +0.1655] | [-0.3113, +0.1591] | -0.00446 | -0.00924 |
| 35_70 | spread | full | EDGE_MID | 77 | 16 | 0.5703 | 0.5714 | -0.0319 | [-0.2131, +0.1572] | [-0.2629, +0.1583] | -0.00294 | -0.00618 |
| ALL_VALID | total | coach | ALL | 1,666 | 16 | 0.5010 | 0.4958 | -0.0416 | [-0.0432, -0.0391] | [-0.0433, -0.0395] | -0.00044 | -0.00136 |
| ALL_VALID | total | coach | YES | 826 | 16 | 0.4745 | 0.4806 | -0.0210 | [-0.1313, +0.0863] | [-0.0959, +0.0842] | -0.00044 | -0.00139 |
| ALL_VALID | total | coach | NO | 840 | 16 | 0.5271 | 0.5107 | -0.0600 | [-0.1582, +0.0385] | [-0.1501, +0.0096] | -0.00044 | -0.00133 |
| ALL_VALID | total | coach | EDGE_ASK | 81 | 13 | 0.5144 | 0.4938 | -0.0756 | [-0.3356, +0.1960] | [-0.2876, +0.1308] | -0.00348 | -0.00786 |
| ALL_VALID | total | coach | EDGE_MID | 137 | 14 | 0.5185 | 0.5182 | -0.0361 | [-0.2671, +0.1953] | [-0.1956, +0.1402] | -0.00169 | -0.00484 |
| ALL_VALID | total | full | ALL | 1,666 | 16 | 0.5010 | 0.4958 | -0.0416 | [-0.0432, -0.0388] | [-0.0432, -0.0394] | 0.00036 | 0.00096 |
| ALL_VALID | total | full | YES | 826 | 16 | 0.4745 | 0.4806 | -0.0210 | [-0.1286, +0.0852] | [-0.0947, +0.0714] | 0.00037 | 0.00098 |
| ALL_VALID | total | full | NO | 840 | 16 | 0.5271 | 0.5107 | -0.0600 | [-0.1572, +0.0448] | [-0.1432, +0.0084] | 0.00036 | 0.00094 |
| ALL_VALID | total | full | EDGE_ASK | 206 | 15 | 0.5138 | 0.5631 | 0.0572 | [-0.1209, +0.2477] | [-0.0822, +0.2104] | 0.00149 | 0.00387 |
| ALL_VALID | total | full | EDGE_MID | 274 | 16 | 0.5311 | 0.5803 | 0.0562 | [-0.0936, +0.2139] | [-0.0656, +0.1995] | 0.00157 | 0.00416 |
| ALL_VALID | spread | coach | ALL | 943 | 16 | 0.5048 | 0.4995 | -0.0433 | [-0.0439, -0.0428] | [-0.0438, -0.0429] | -0.00080 | -0.00223 |
| ALL_VALID | spread | coach | YES | 472 | 16 | 0.2551 | 0.2479 | -0.0906 | [-0.2364, +0.0673] | [-0.2306, +0.0451] | -0.00080 | -0.00224 |
| ALL_VALID | spread | coach | NO | 471 | 16 | 0.7550 | 0.7516 | -0.0266 | [-0.0816, +0.0276] | [-0.0731, +0.0241] | -0.00080 | -0.00223 |
| ALL_VALID | spread | coach | EDGE_ASK | 121 | 16 | 0.4569 | 0.4628 | -0.0273 | [-0.1979, +0.1488] | [-0.2945, +0.2013] | -0.00111 | -0.00184 |
| ALL_VALID | spread | coach | EDGE_MID | 168 | 16 | 0.4569 | 0.4583 | -0.0363 | [-0.1948, +0.1286] | [-0.2634, +0.1666] | -0.00088 | -0.00185 |
| ALL_VALID | spread | full | ALL | 943 | 16 | 0.5048 | 0.4995 | -0.0433 | [-0.0439, -0.0429] | [-0.0438, -0.0429] | -0.00087 | -0.00251 |
| ALL_VALID | spread | full | YES | 472 | 16 | 0.2551 | 0.2479 | -0.0906 | [-0.2446, +0.0600] | [-0.2398, +0.0440] | -0.00087 | -0.00252 |
| ALL_VALID | spread | full | NO | 471 | 16 | 0.7550 | 0.7516 | -0.0266 | [-0.0770, +0.0263] | [-0.0759, +0.0227] | -0.00087 | -0.00250 |
| ALL_VALID | spread | full | EDGE_ASK | 161 | 16 | 0.4504 | 0.4348 | -0.0725 | [-0.2365, +0.0950] | [-0.2940, +0.1370] | -0.00284 | -0.00703 |
| ALL_VALID | spread | full | EDGE_MID | 210 | 16 | 0.4458 | 0.4571 | -0.0144 | [-0.1640, +0.1318] | [-0.1992, +0.1492] | -0.00118 | -0.00281 |

## 5. F3 live capture panel (state model vs B1_live_market + live Kalshi asks)

- Live state probability OOS (anchor-ok states=321): `{"coach": {"y_next": {"n_states": 321, "n_games": 31, "n_dates": 10, "brier_b1": 0.143376, "brier_model": 0.149699, "dBrier": -0.006324, "dLogLoss": -0.014611, "ci_gid": [-0.01693446338847146, 0.0033571878568414678], "ci_date": [-0.012644767211821515, 0.0005323378825005798], "p_gid": 0.9000499750124937, "p_date": 0.9695152423788106}, "y_fav15": {"n_states": 321, "n_games": 31, "n_dates": 10, "brier_b1": 0.236516, "brier_model": 0.224575, "dBrier": 0.011941, "dLogLoss": 0.024252, "ci_gid": [-0.014640075769759855, 0.034996739599945544], "ci_date": [-0.0213712106380739, 0.04203873044987357], "p_gid": 0.17891054472763618, "p_date": 0.24537731134432783}, "y_plus2": {"n_states": 321, "n_games": 31, "n_dates": 10, "brier_b1": 0.248584, "brier_model": 0.249384, "dBrier": -0.0008, "dLogLoss": -0.001722, "ci_gid": [-0.012535882401043122, 0.00962492105809422], "ci_date": [-0.012268808123257044, 0.01064081975648642], "p_gid": 0.5322338830584707, "p_date": 0.5632183908045977}}, "pbp": {"y_next": {"n_states": 321, "n_games": 31, "n_dates": 10, "brier_b1": 0.143376, "brier_model": 0.143647, "dBrier": -0.000271, "dLogLoss": -0.001209, "ci_gid": [-0.004148986373284738, 0.003147638269265832], "ci_date": [-0.005864997075030757, 0.00447507290889203], "p_gid": 0.5537231384307846, "p_date": 0.5287356321839081}, "y_fav15": {"n_states": 321, "n_games": 31, "n_dates": 10, "brier_b1": 0.236516, "brier_model": 0.240908, "dBrier": -0.004392, "dLogLoss": -0.008959, "ci_gid": [-0.008147749125236251, -0.0007812669528126885], "ci_date": [-0.0076006385158076195, 0.0002154009294134278], "p_gid": 0.988505747`
- Live Kalshi quote cells: `{"alt_total_next": {"coach": {"n": 52, "n_games": 5, "n_dates": 3, "hit": 1.0, "mean_ask": 0.75077, "taker_roi_ceil": 0.297405, "roi_ci_gid": [0.25545280553982197, 0.37808401867081565], "roi_ci_date": [0.26582278481012656, 0.44092219020172907], "dBrier": -0.016055, "dLogLoss": -0.046505, "q_bh_gid": 1.0}, "pbp": {"n": 52, "n_games": 5, "n_dates": 3, "hit": 1.0, "mean_ask": 0.75077, "taker_roi_ceil": 0.297405, "roi_ci_gid": [0.2554585152838428, 0.36569186016092475], "roi_ci_date": [0.26582278481012656, 0.44092219020172907], "dBrier": 0.008953, "dLogLoss": 0.014285, "q_bh_gid": 1.0}, "full": {"n": 52, "n_games": 5, "n_dates": 3, "hit": 1.0, "mean_ask": 0.75077, "taker_roi_ceil": 0.297405, "roi_ci_gid": [0.2541806020066889, 0.3870094722598105], "roi_ci_date": [0.26582278481012656, 0.44092219020172907], "dBrier": -0.009612, "dLogLoss": -0.032081, "q_bh_gid": 1.0}}, "fav15": {"coach": {"n": 43, "n_games": 5, "n_dates": 3, "hit": 0.23256, "mean_ask": 0.41256, "taker_roi_ceil": -0.462366, "roi_ci_gid": [-1.0, 0.7732073900204424], "roi_ci_date": [-1.0, 1.4630541871921179], "dBrier": 0.08317, "dLogLoss": 0.184701, "q_bh_gid": 0.034411}, "pbp": {"n": 43, "n_games": 5, "n_dates": 3, "hit": 0.23256, "mean_ask": 0.41256, "taker_roi_ceil": -0.462366, "roi_ci_gid": [-1.0, 0.7730496453900705], "roi_ci_date": [-1.0, 1.4630541871921179], "dBrier": 0.018493, "dLogLoss": 0.04826, "q_bh_gid": 1.0}, "full": {"n": 43, "n_games": 5, "n_dates": 3, "hit": 0.23256, "mean_ask": 0.41256, "taker_roi_ceil": -0.462366, "roi_ci_gid": [-1.0, 0.7732073900204425], "roi_ci_date": [-1.0, 1.4630541871921179], "d`

## 6. t2735u creative PBP/coach features

- New creative candidates: `{"new_creative": ["pbp_p3_goal_rate", "pbp_p3_sog_rate", "pbp_trail_pulled", "pbp_last_goal_age", "pbp_turnover_net", "trail_pull_aggr", "trail_fpr_mean1", "lead_fpr_mean1", "trail_early_rate1", "lead_en_for", "trail_ea_gf", "en_x_early"], "source": "local PBP situationCode/goal/play events + causal coach traits", "n_cells": 48, "top10": [{"feature": "lead_en_for", "fold": "F2", "target": "y_fav15", "n": 11078, "dBrier": 0.001435, "dLogLoss": 0.002948, "ci_gid": [-0.000570766564069722, 0.003322221068159526], "p_gid": 0.08595702148925537, "p_date": 0.06846576711644178}, {"feature": "lead_fpr_mean1", "fold": "F1", "target": "y_fav15", "n": 10904, "dBrier": 0.001108, "dLogLoss": 0.001851, "ci_gid": [-0.0023693895594832583, 0.0046632595104786016], "p_gid": 0.27636181909045476, "p_date": 0.28085957021489255}, {"feature": "trail_ea_gf", "fold": "F2", "target": "y_next", "n": 11078, "dBrier": 0.000691, "dLogLoss": 0.001775, "ci_gid": [-3.387395884797997e-05, 0.0014134334042449604], "p_gid": 0.031484257871064465, "p_date": 0.019490254872563718}, {"feature": "trail_ea_gf", "fold": "F2", "target": "y_fav15", "n": 11078, "dBrier": 0.000467, "dLogLoss": 0.000963, "ci_gid": [-0.0005256429396242816, 0.0015232371196207458], "p_gid": 0.17791104447776113, "p_date": 0.1969015492253873}, {"feature": "trail_pull_aggr", "fold": "F1", "target": "y_fav15", "n": 10904, "dBrier": 0.000284, "dLogLoss": 0.000585, "ci_gid": [-0.0005567991230648939, 0.001069486528512691], "p_gid": 0.2478760619690155, "p_`

## 7. Maker fill-conditional diagnostic

- `{"available": true, "source": "fbq404_work/shadow_sim.parquet", "n_rows_total": 9989, "n_rows_nhl": 564, "nhl_series_counts": {"KXNHLPTS": 564}, "panel_tickers": 1507, "live_tickers": 10, "overlap_rows_nhl_panel": 0, "overlap_rows_kxnhl_game_series": 0, "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"], "maker_claim": false, "note": "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with FBQ-592 game-line panels. maker_fill_simulator was run per CoS-064 Guardrail 3; no maker-priced ROI/EDGE claim is made.", "generic_shadow_cell": {"n": 9989, "n_fill": 1260, "fill_rate": 0.126139, "y_all": 0.505656, "y_fill": 0.526984, "adverse_vs_all": 0.021328, "roi_fill_ceil": -0.009739, "roi_uncond_ceil": -0.002455, "p_roi_fill_pos_gid": 0.645177}}`

## 8. Multiplicity, gates & verdict

- Formal cells: **241**; BH q<=0.05 (gid/date): **7/11**; Holm <=0.05 (gid/date): **0/0**.
- Gates: EDGE=False, DEPLOYABLE_FIX=False, verdict=**NO EDGE**; hist_live_deploy_hits=0, f3_pregame_prob_hits=0, f3_live_prob_hits=0, live_taker_15date_hits=0; full_f3_coverage_gate=True, f3_live_coverage_gate=False.
- Gate note: EDGE requires beating B1_live_market OOS on F1 & F2 dBrier/dLogLoss (clustered 95% CI > 0, BH q<=0.05, n>=20) AND positive net-of-fee taker ROI on 15+ ET-date live F3 real Kalshi asks (plus F3 coverage gate). Local live Kalshi ladder batches cover only 3 ET dates (Dec 9-13 captures), so live quote coverage gate is false; maker overlap zero.

## 9. Frozen evaluator + blind recompute

- Primary row variant: `FBQ592_F3_full_35_70_POOLED_ALL` (733 rows, 16 dates)
- frozen_evaluator: `{"preds_rows": 733, "variant": "FBQ592_F3_full_35_70_POOLED_ALL", "n_dates": 16, "metrics": {"n": 733, "n_priced": 733, "hit_rate": 0.5102319236016372, "roi_pre_fee": -0.027305786190714245, "roi_post_fee": -0.06367308137916602, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.23712823619622292, "brier_market": 0.23690477489768075, "brier_skill_vs_market": -0.0009432536707572048, "log_loss": 0.6668460210543993}}`
- blind_recompute: `{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 733, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 733, "claimed": 733.0, "units": "count", "recomputed": 733, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5102319236016372, "claimed": 0.5102319236016372, "units": "fraction", "recomputed": 0.5102319236016372, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.06367308137916602, "claimed": -0.06367308137916602, "units": "fraction", "recomputed": -0.06367308137916602, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.23712823619622292, "claimed": 0.23712823619622292, "units": "fraction", "recomputed": 0.23712823619622292, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recogniz`
- Temp prediction CSV/JSON deleted after evaluation; no raw prediction dumps retained.

## 10. Guardrail audit & reproducibility

- Real-vig closing anchors only for F1/F2 (`games_analysis.pkl` close_tot/close_p_over/close_p_ml); `translated_main_fair` rows used = 0; no synthetic-ask ROI claim.
- F3 pregame uses real Kalshi asks from quote_time_log (spread<=0.05, asks in (0,1), exact ceil taker fees), ET `slate_date` from game_start_utc, Nov 28-29 excluded, global 15+ ET dates / 23k+ legs coverage gate checked; outcomes from box final scores validated against Kalshi settled JSON.
- Live F3 uses real Dec-2026 live Kalshi ladder asks from joined_ladder batches (latest prior batch <=300s, spread<=0.05, exact ceil taker fees); only 3 ET dates available (Dec 9-13 captures) so live 15-date quote coverage gate is false and no live F3 ROI/EDGE claim is made.
- Maker diagnostic ran `maker_fill_simulator.py` standardization on `fbq404_work/shadow_sim.parquet`; zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim.
- Historical PBP cache 2026-27 covers through Dec 3; causal coach traits for F3/live use games strictly before each ET slate_date. Coach identity absent locally; franchise team is proxy. Local schemas have no coach id; team trait shrinkage K=15 toward league prior.
- No SQLite database opened or written; read-only derived parquet/pkl/json/gz PBP cache only; no live wiring/bets/APIs/secrets/git push.

- Script: `research/freebuff_runs/fbq592_live_nhl_p3_one_goal_game_coach_pull_time_over.py`; metrics JSON: `fbq592_live_nhl_p3_one_goal_game_coach_pull_time_over.json`; report: `fbq592_live_nhl_p3_one_goal_game_coach_pull_time_over.md`; 5-line summary appended to `MASTER_FINDINGS.md`.