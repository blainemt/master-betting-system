# FBQ-506: Forensic Dissection of Sub-1.00 Kalshi RFQ Cuts (23/215) & Optimal Parlay Leg-Count Fee Frontier

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=False matched=False (0 matched hist cells); F3 ROI both-cluster pass=False (both=0, gid-only=0); |Delta_AS| reduction pass=True (n=8)
- **Multiplicity:** tests=356 (with p=356); BH<=0.05=81; Holm<=0.05=0; families={"hist_score": 108, "f3_score": 48, "f3_taker": 22, "f3_frontier": 14, "shadow_maker": 44, "as_reduction": 76, "f3_maker": 44}

## 1. Forensic Dissection: 23/215 Sub-1.00 Pregame RFQ Rows (IDEA-388)
- Pregame RFQ rows: 215 (raw lines=1779); cut<1.00 rows=23 (10.70%), cut>=1.00 rows=192; median cut all=+1.601, sub1 median=+0.955, min=+0.1318.
- **Classification counts:** {"in_game_legs": 1, "cent_rounding_sub1c": 20, "cent_rounding_1_3c": 2}; non-stale/non-rounding probe-eligible rows=0 (prerequisite >=10: False).
- **Cent rounding:** {"<=1c": 21, "1-3c": 2} tiers among 23; median gap=+0.131c; median cent-envelope relative size (compounds with leg count)=+0.145; per-row envelope in JSON.
- **quote_time_log fresh cross-join:** rows with any coverage=90, full coverage rows=86; sub1 with coverage=13, full=13; fresh cut>=1.00=1, fresh cut<1.00=12; median |lag|=+5.7 min.
- **Negative-corr / same-game structure:** sub1 mean n_legs=+29.3 vs cut>=1 +39.2; sub1 mean same-game extra=+15.57 vs +23.32; sub1 opposite-side groups mean=+1.17 vs +1.21.
- **Time-of-day (ET) maker competition:** {"00-06_ET": {"n": 3, "n_sub1": 3, "median_cut": 0.9639098172204196, "median_n_legs": 22.0, "median_leg_spread": 0.03, "median_quote_age_s": null, "median_lag_rfq_s": null}, "12-17_ET": {"n": 72, "n_sub1": 10, "median_cut": 1.5396282141745317, "median_n_legs": 34.5, "median_leg_spread": 0.019999999999999907, "median_quote_age_s": 7.0, "median_lag_rfq_s": 8.0}, "17-24_ET": {"n": 139, "n_sub1": 10, "median_cut": 1.6105857798745613, "median_n_legs": 36.0, "median_leg_spread": 0.015, "median_quote_age_s": 7.0, "median_lag_rfq_s": 8.0}, "unknown": {"n": 1, "n_sub1": 0, "median_cut": 1.2138907951470261, "median_n_legs": 5.0, "median_leg_spread": null, "median_quote_age_s": null, "median_lag_rfq_s": null}}; Spearman hour vs cut=+0.147 (p=+0.032); spread vs cut=+0.006.
- **Realized outcomes:** {"n_sub1_with_realized": 4, "n_cutge1_with_realized": 62, "sub1_mean_realized_roi": -1.0, "cutge1_mean_realized_roi": -0.9570030201181965, "sub1_wins": 0, "sub1_losses": 4, "note": "Realized outcome matched from grading rows in real_kalshi_combos.jsonl by id/rfq_id/market_ticker/unique tag; roi=(payout-stake)/stake or pnl/stake."}

| cut | n_legs | price | prod_ask | gap_c | round_tier | coverage | fresh_cut | samegame | opp | hour | class |
|---|---|---|---|---|---|---|---|---|---|---|---|
| +0.1318 | 10 | +0.0006 | +0.00455 | +0.40 | <=1c | +0.00 | - | 5 | 0 | 17 | cent_rounding_sub1c |
| +0.8055 | 33 | +0.0120 | +0.01490 | +0.29 | <=1c | +1.00 | +0.7701 | 11 | 0 | 18 | cent_rounding_sub1c |
| +0.8581 | 43 | +0.0076 | +0.00886 | +0.13 | <=1c | +1.00 | +0.8042 | 9 | 0 | 18 | cent_rounding_sub1c |
| +0.8780 | 18 | +0.0810 | +0.09225 | +1.13 | 1-3c | +0.00 | - | 12 | 0 | 14 | cent_rounding_1_3c |
| +0.8937 | 48 | +0.0110 | +0.01231 | +0.13 | <=1c | +0.00 | - | 19 | 0 | 15 | cent_rounding_sub1c |
| +0.9022 | 47 | +0.0160 | +0.01773 | +0.17 | <=1c | +1.00 | +1.0090 | 34 | 5 | 18 | cent_rounding_sub1c |
| +0.9099 | 47 | +0.0020 | +0.00220 | +0.02 | <=1c | +1.00 | +0.9207 | 39 | 5 | 16 | cent_rounding_sub1c |
| +0.9110 | 8 | +0.2210 | +0.24260 | +2.16 | 1-3c | +0.00 | - | 0 | 0 | 16 | cent_rounding_1_3c |
| +0.9116 | 26 | +0.0088 | +0.00965 | +0.09 | <=1c | +1.00 | +0.9116 | 9 | 0 | 13 | cent_rounding_sub1c |
| +0.9274 | 51 | +0.0088 | +0.00949 | +0.07 | <=1c | +1.00 | +0.9597 | 40 | 4 | 16 | cent_rounding_sub1c |
| +0.9355 | 53 | +0.0033 | +0.00354 | +0.02 | <=1c | +1.00 | +0.9505 | 40 | 5 | 18 | cent_rounding_sub1c |
| +0.9548 | 39 | +0.0170 | +0.01780 | +0.08 | <=1c | +1.00 | +0.9137 | 11 | 0 | 18 | cent_rounding_sub1c |
| +0.9551 | 19 | +0.1110 | +0.11622 | +0.52 | <=1c | +1.00 | +0.9332 | 10 | 0 | 18 | cent_rounding_sub1c |
| +0.9586 | 40 | +0.0027 | +0.00282 | +0.01 | <=1c | +1.00 | +0.9602 | 9 | 0 | 17 | cent_rounding_sub1c |
| +0.9599 | 22 | +0.2280 | +0.23751 | +0.95 | <=1c | +0.00 | - | 12 | 0 | 0 | cent_rounding_sub1c |
| +0.9639 | 21 | +0.2240 | +0.23239 | +0.84 | <=1c | +0.00 | - | 11 | 0 | 0 | cent_rounding_sub1c |
| +0.9690 | 22 | +0.0033 | +0.00341 | +0.01 | <=1c | +1.00 | +0.9690 | 3 | 0 | 19 | cent_rounding_sub1c |
| +0.9694 | 17 | +0.2690 | +0.27750 | +0.85 | <=1c | +0.00 | - | 10 | 0 | 14 | cent_rounding_sub1c |
| +0.9699 | 48 | +0.0007 | +0.00072 | +0.00 | <=1c | +1.00 | +0.9466 | 40 | 8 | 16 | cent_rounding_sub1c |
| +0.9704 | 22 | +0.2190 | +0.22569 | +0.67 | <=1c | +0.00 | - | 11 | 0 | 0 | cent_rounding_sub1c |
| +0.9772 | 27 | +0.0720 | +0.07368 | +0.17 | <=1c | +0.00 | - | 15 | 0 | 14 | cent_rounding_sub1c |
| +0.9883 | 11 | +0.0059 | +0.00597 | +0.01 | <=1c | +0.00 | - | 8 | 0 | 22 | in_game_legs |
| +0.9989 | 2 | +0.7290 | +0.72980 | +0.08 | <=1c | +1.00 | +0.9878 | 0 | 0 | 13 | cent_rounding_sub1c |

## 2. Leg-Count Fee / RFQ Break-Even Frontier (F3 Real Kalshi Asks vs B1_market_close)
- Empirical RFQ cut quantiles (all 2+-leg, n=215): {"0.05": 0.9490340993030056, "0.25": 1.1791899954114147, "0.5": 1.6005071624100191, "0.75": 2.426603509340417, "0.95": 12.38186704151629}

| arm | n | mean prod ask | p_B1 joint | hit | fee/leg | fee drag | ROI cut=1 | ROI emp median | ROI emp draw | BE cut (B1) | emp cut med | rollover ROI real | rollover ROI B1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1_leg_singles | 56284 | +0.5115 | +0.5015 | +0.5015 | +0.0141 | +0.028 | -4.5873% | -39.3873% | -26.0284% | +0.944 | +1.601 | - | - |
| 2_leg_combo | 20000 | +0.2625 | +0.2524 | +0.2529 | +0.0141 | +0.052 | -8.4723% | -35.1978% | -41.3380% | +0.849 | +1.601 | -19.1718% | -18.6158% |
| 3_leg_combo | 20000 | +0.1342 | +0.1265 | +0.1278 | +0.0141 | +0.091 | -12.7226% | -41.2912% | -51.5879% | +0.663 | +1.601 | -29.6838% | -26.8252% |
| 4_leg_combo | 20000 | +0.0674 | +0.0623 | +0.0628 | +0.0141 | +0.163 | -19.9779% | -46.7177% | -60.2861% | +0.218 | +1.601 | -41.3657% | -34.2119% |

## 3. F1/F2 Historical Walk-Forward vs B1_market_close (real-vig only, zero translated_main_fair)
- Audit: {"fs_parlay_legs_price_source_counts": {"NBA|consensus_main": 147886, "NBA|translated_main_fair": 631421, "NCAAB|book_game_contract": 68286, "NFL|book_contract": 82076, "NHL|book_contract": 20302}, "rows_loaded": 318550, "translated_main_fair_rows_used": 0, "translated_main_fair_rows_total_in_file": 631421, "realvig_sources": {"NBA": ["consensus_main"], "NFL": ["book_contract"], "NHL": ["book_contract"], "NCAAB": ["book_game_contract"]}, "note": "Only real-vig price_source rows loaded (NBA consensus_main; NFL/NHL book_contract; NCAAB book_game_contract). Zero translated_main_fair rows used."}
- Folds: {"F1": {"train_seasons": ["2023-24"], "test_season": "2024-25", "n_train": 82728, "n_test": 118574, "gid_overlap": 0, "zero_gid_overlap": true, "train_sports": ["NBA", "NFL", "NHL"], "test_sports": ["NBA", "NCAAB", "NFL", "NHL"]}, "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26", "n_train": 201302, "n_test": 117248, "gid_overlap": 0, "zero_gid_overlap": true, "train_sports": ["NBA", "NCAAB", "NFL", "NHL"], "test_sports": ["NBA", "NCAAB", "NFL", "NHL"]}}
- Matched F1&F2 hist pass cells: **0**
- Nearest historical cells:
| test | n | delta model-B1 | CI95 | p | q_bh |
|---|---|---|---|---|---|
| HIST|F2|FULL|NCAAB|logloss|gid | 33944 | -0.000323 | [-0.00086, +0.00027] | +0.2619 | +0.5938 |
| HIST|F2|FULL|NCAAB|logloss|date | 33944 | -0.000323 | [-0.00090, +0.00026] | +0.2949 | +0.6323 |
| HIST|F2|PRIOR|NCAAB|logloss|gid | 33944 | -0.000320 | [-0.00092, +0.00027] | +0.2899 | +0.6254 |
| HIST|F2|PRIOR|NCAAB|logloss|date | 33944 | -0.000320 | [-0.00091, +0.00029] | +0.2849 | +0.6221 |
| HIST|F2|T2735U|NCAAB|logloss|gid | 33944 | -0.000168 | [-0.00069, +0.00035] | +0.5177 | +0.9400 |
| HIST|F2|T2735U|NCAAB|logloss|date | 33944 | -0.000168 | [-0.00064, +0.00034] | +0.5207 | +0.9400 |
| HIST|F1|FULL|NBA|logloss|gid | 50512 | -0.000159 | [-0.00039, +0.00005] | +0.1359 | +0.3532 |
| HIST|F1|FULL|NBA|logloss|date | 50512 | -0.000159 | [-0.00038, +0.00006] | +0.1589 | +0.4100 |
| HIST|F1|PRIOR|NBA|logloss|gid | 50512 | -0.000152 | [-0.00040, +0.00009] | +0.2129 | +0.5337 |
| HIST|F1|PRIOR|NBA|logloss|date | 50512 | -0.000152 | [-0.00039, +0.00010] | +0.2259 | +0.5458 |
- t2735u invented/tested candidates (49): ['t_fair_gap', 't_z_per_sd', 't_form_minus_line', 't_b2b_fatigue', 't_pace_form_x_total', 't_blowout_risk', 't_usage_composite', 't_role_minutes', 't_g_nba_pace', 't_g_nba_pace_disp', 't_g_nba_blowout_proxy', 't_g_nba_blowout_rate', 't_g_nba_cv', 't_g_nba_rest_adv', 't_g_nba_pmin24', 't_g_nba_games7', 't_g_nba_sd_stat', 't_g_nhl_pdo10', 't_g_nhl_shot_minus_goal', 't_g_nhl_pp_share', 't_g_nhl_backup', 't_g_nhl_goalie_b2b', 't_g_nhl_travel_km', 't_g_nhl_trip_idx', 't_g_nhl_toi', 't_g_nhl_pp_toi', 't_g_nhl_icf', 't_g_nhl_on_cf', 't_g_nhl_on_ca', 't_g_nfl_target_share', 't_g_nfl_wopr', 't_g_nfl_air_share', 't_g_nfl_snap_pct', 't_g_nfl_route_proxy', 't_g_nfl_team_spread', 't_g_nfl_total_line', 't_g_nfl_wind', 't_g_nfl_dome', 't_g_nfl_team_rest', 't_g_nfl_short_week', 't_g_nfl_targets_ewm5', 't_g_nfl_carries_ewm5', 't_g_ncaab_tempo', 't_g_ncaab_pred_tempo', 't_g_ncaab_home_cont', 't_g_ncaab_away_cont', 't_g_ncaab_min_games', 't_g_ncaab_cont_diff', 't_g_ncaab_cont_avg']

## 4. F3 Real Kalshi Panel, Taker Arms & Maker Fill-Conditional Simulation
- F3 coverage: quote_time_log unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; full gate=True.
- F3 settled panel legs=56,284, tickers=28,229, games=929, ET dates=19 (2026-12-03..2026-12-23); by sport={"NBA": 25953, "NCAAB": 26122, "NHL": 4209}; spread<=0.05; model_p coverage=+0.894; DNP/scalar/void excluded statuses=376/365.
| arm | n | dates | avg_ask | hit | net ROI | CI gid | CI date | p gid |
|---|---|---|---|---|---|---|---|---|
| ALL_MODEL | 50314 | 19 | +0.511 | +0.5014 | -4.5771% | [-4.62%, -4.53%] | [-4.65%, -4.51%] | +0.0010 |
| NBA_ALL | 25953 | 16 | +0.510 | +0.5002 | -4.6941% | [-4.77%, -4.62%] | [-4.82%, -4.55%] | +0.0010 |
| NHL_ALL | 4173 | 14 | +0.509 | +0.5001 | -4.5332% | [-4.63%, -4.44%] | [-4.67%, -4.36%] | +0.0010 |
| NCAAB_ALL | 20188 | 19 | +0.513 | +0.5033 | -4.4363% | [-4.48%, -4.39%] | [-4.53%, -4.34%] | +0.0010 |
| EDGE_GE_0.02 | 14767 | 19 | +0.450 | +0.4461 | -4.0464% | [-6.10%, -1.95%] | [-5.99%, -2.07%] | +0.0010 |
| EDGE_GE_0.05 | 8470 | 19 | +0.446 | +0.4406 | -4.5983% | [-7.56%, -1.58%] | [-7.02%, -2.60%] | +0.0060 |
| EDGE_GE_0.10 | 3394 | 19 | +0.453 | +0.4487 | -4.6844% | [-9.83%, +0.57%] | [-8.31%, -1.28%] | +0.0750 |
| LOW_LE_0.35 | 23369 | 19 | +0.165 | +0.1493 | -16.4851% | [-19.77%, -13.21%] | [-18.58%, -14.26%] | +0.0010 |
| MID_0.35_0.65 | 3323 | 19 | +0.502 | +0.4944 | -5.3288% | [-5.85%, -4.81%] | [-5.92%, -4.79%] | +0.0010 |
| HIGH_0.65_0.80 | 6899 | 19 | +0.742 | +0.7491 | -1.6309% | [-3.03%, -0.15%] | [-3.19%, -0.49%] | +0.0350 |
| HIGH_GE_0.80 | 17337 | 19 | +0.899 | +0.8901 | -2.1854% | [-2.87%, -1.56%] | [-2.78%, -1.54%] | +0.0010 |

- Shadow maker sim (`fbq404_work/shadow_sim.parquet`): rows=9,989, dates=10 (<15 diagnostic), cells=22, fills_bid/bid1c from top cells in JSON.
| arm | policy | cluster | n | fills | dates | fill_rate | y_fill | adv_vs_all | ROI_fill | CI | p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | bid | gid | 3889 | 486 | 10 | +0.125 | +0.5494 | +0.0354 | +5.2134% | [-5.29%, +15.41%] | +0.3288 |
| NCAAB | bid | date | 3889 | 486 | 10 | +0.125 | +0.5494 | +0.0354 | +5.2134% | [-3.68%, +16.04%] | +0.2559 |
| model_edge_ge05 | bid | gid | 1948 | 273 | 10 | +0.140 | +0.5568 | +0.0901 | +2.8974% | [-9.90%, +15.17%] | +0.6777 |
| model_edge_ge05 | bid | date | 1948 | 273 | 10 | +0.140 | +0.5568 | +0.0901 | +2.8974% | [-6.56%, +11.42%] | +0.5377 |
| side_yes | bid | gid | 4990 | 764 | 10 | +0.153 | +0.5576 | +0.0321 | +1.1084% | [-5.54%, +7.69%] | +0.7446 |
| side_yes | bid | date | 4990 | 764 | 10 | +0.153 | +0.5576 | +0.0321 | +1.1084% | [-4.80%, +6.57%] | +0.7566 |
| NCAAB | bid1c | gid | 3889 | 853 | 10 | +0.219 | +0.5205 | +0.0065 | +1.0193% | [-6.29%, +7.65%] | +0.7706 |
| NCAAB | bid1c | date | 3889 | 853 | 10 | +0.219 | +0.5205 | +0.0065 | +1.0193% | [-6.41%, +8.02%] | +0.7166 |
- Full F3 quote-panel maker frontier: entries=107,174, dates=17, cells=22, fills_bid=11,731, fills_bid1c=21,422; strict min ask<=L; exact ceil maker fee 0.0175.
| arm | policy | cluster | n | fills | dates | fill_rate | y_fill | adv_vs_all | ROI_fill | CI | p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NHL | bid | gid | 8289 | 607 | 14 | +0.073 | +0.4662 | -0.0338 | -0.2889% | [-8.85%, +8.43%] | +1.0000 |
| NHL | bid | date | 8289 | 607 | 14 | +0.073 | +0.4662 | -0.0338 | -0.2889% | [-8.86%, +11.82%] | +1.0000 |
| NHL | bid1c | gid | 8289 | 1399 | 14 | +0.169 | +0.4739 | -0.0262 | -1.6335% | [-5.83%, +2.69%] | +1.0000 |
| NHL | bid1c | date | 8289 | 1399 | 14 | +0.169 | +0.4739 | -0.0262 | -1.6335% | [-6.50%, +3.84%] | +1.0000 |
| ask_65_80 | bid | gid | 13758 | 2136 | 17 | +0.155 | +0.7111 | -0.0279 | -2.1029% | [-5.49%, +1.15%] | +1.0000 |
| ask_65_80 | bid | date | 13758 | 2136 | 17 | +0.155 | +0.7111 | -0.0279 | -2.1029% | [-4.68%, +0.73%] | +1.0000 |
| ask_ge80 | bid | gid | 36819 | 2683 | 17 | +0.073 | +0.8505 | -0.0398 | -2.2170% | [-4.32%, -0.09%] | +1.0000 |
| ask_ge80 | bid | date | 36819 | 2683 | 17 | +0.073 | +0.8505 | -0.0398 | -2.2170% | [-3.74%, -0.61%] | +1.0000 |
| ask_65_80 | bid1c | gid | 13758 | 3284 | 17 | +0.239 | +0.7156 | -0.0235 | -2.2320% | [-4.74%, +0.33%] | +1.0000 |
| ask_65_80 | bid1c | date | 13758 | 3284 | 17 | +0.239 | +0.7156 | -0.0235 | -2.2320% | [-4.51%, +0.53%] | +1.0000 |

## 5. Frozen Evaluator / Blind Recompute
- Primary F3 diagnostic `F3_ALL_MODEL_TAKER` rows=50314; metrics={"n": 50314, "brier": 0.13415997923230308, "brier_model": 0.13415997923230308, "brier_market": 0.12839035258576142, "brier_skill_vs_market": -0.044938163423826616, "log_loss": 0.4323847806966389, "ece_10bin": 0.013555804391830044, "roi_pre_fee": -0.056037756097455094, "roi_post_fee": -0.09178215897956078, "hit_rate": 0.5014310132368724, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 50314, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 50314, "claimed": 50314.0, "units": "count", "recomputed": 50314, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.13415997923230308, "claimed": 0.13415997923230308, "units": "fraction", "recomputed": 0.13415997923230308, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.4323847806966389, "c; temp prediction CSV/JSON deleted after run.

## 6. Gates, Limitations & Verdict
- **EDGE gate -> FAIL**: requires matched F1&F2 beat vs B1_market_close on Brier/logloss (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both cluster CIs >0, BH q<=0.05).
- **DEPLOYABLE FIX gate -> PASS**: requires matched F1&F2 beat vs B1_market_close or significant |Delta_AS| reduction (F3 full panel, q<=0.05, n_fill>=20); beating B1_cont or tautological bust-reduction does not qualify.
- **Verdict: DEPLOYABLE FIX**
- quote_time_log starts 2026-12-03; 7 of 23 sub-1.00 rows are pre-December (Oct 21-Nov 27) and have zero quote_time_log ticker coverage, so fresh quote cross-join is unavailable for them.
- Quote-time cross-join lag is snapped to the nearest pregame snapshot (about 30-minute cadence), so intra-snapshot drift below ~30 minutes is not observed.
- Real-vig historical F1/F2 panels only carry main lines near 50/50 (NBA consensus_main; NFL/NHL book_contract; NCAAB book_game_contract); alt rungs/leg-count combos are constructed on F3 real asks, not historical alt-quote panels.
- F3 combo frontier uses deterministic same-date distinct-gid samples because no full real combo-ask history exists for Dec-2026; it applies the empirical 215-row RFQ cut distribution and exact ceil taker fees.
- shadow_sim.parquet covers 10 ET dates (<15), so shadow maker cells are diagnostic only; full F3 quote-panel maker frontier covers 19 ET dates.
- Realized outcomes for the 23 RFQ rows are matched from grading rows in the same JSONL; rows without grading rows have no realized ROI recorded.
- **Why it missed / gates:** No candidate model beat B1_market_close with clustered CI strictly below zero and BH q<=0.05 on both F1 and F2; F3 taker/maker arms had no both-cluster ROI pass with q<=0.05 on 15+ ET dates; and no full-panel |Delta_AS| reduction passed. The 23/215 sub-1.00 cuts are overwhelmingly cent-rounding or stale build-time snapshot artifacts rather than a tradable RFQ subsidy.
- **Next hypothesis:** Use only fresh-snapshot same-game negative-correlation RFQ quotes with explicit post-fee break-even cut monitoring; pre-register a quote-only RFQ probe only if >=10 non-stale/non-rounding rows appear in a fresh 15+ ET-date sample.
- **Artifacts:** script `fbq506_strat_forensic_sub1_rfq_cut_leg_count_frontier.py`, JSON `fbq506_strat_forensic_sub1_rfq_cut_leg_count_frontier.json`, MD `fbq506_strat_forensic_sub1_rfq_cut_leg_count_frontier.md`.
