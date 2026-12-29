# FBQ-461: FBQ-457 Child #2 — Cross-League Heteroscedastic Student-t / Skew-t Alt Game-Line Totals & Spreads (NBA, NHL, NFL)

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates detail:** hist F1=True F2=True matched_spec=True (14 specs); tail bust matched=False (0 specs); |Delta_AS| reduction pass=False (n=0); F3 ROI both-cluster pass=False (both=0, gid-only=0)
- **Multiplicity:** tests=2670 (with p=2670); BH<=0.05=278; Holm<=0.05=0; family BH<=0.05=313
- **F3 coverage:** quote_time_log unique legs=65,022, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled dates=22; mapped game-line legs=9,279; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05.
- **Guardrails:** fs_parlay_legs NBA/NHL/NFL game total/spread rows=[]; translated_main_fair game-line rows=0; odds_hist.db read-only prop-only audit; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); zero overlap with NBA/NHL/NFL game-line series; no maker ROI claim; read-only SQLite only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `nba_espn_2023_2026.csv`, `fs_nhl_dataset.parquet`, `fs_parlay_legs.parquet`, `data/raw/nfl_games.csv`, NBA/NHL box JSONs, Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; `data/odds_hist.db` (`?mode=ro`) audit only.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.
- Historical games by sport/season: {"NBA": {"2023-24": 1228, "2024-25": 1224, "2025-26": 1225}, "NHL": {"2023-24": 1308, "2024-25": 1312, "2025-26": 1312}, "NFL": {"2023-24": 272, "2024-25": 272, "2025-26": 272}}
- Real-vig audit: fs_parlay_legs has only NBA/NHL/NFL player-prop rows (no game total/spread rows; translated_main_fair game-line rows=0). Historical F1/F2 game-line gate uses closing/implied market line B1 constant Student-t; F3 ROI uses real Kalshi asks only. Banned translated_main_fair/zero-vig rows are never used for ROI or EDGE claims.
- F3 outcome mapping (ET date + team pair + score validation): {"NBA": {"n_gks": 104, "n_mapped": 104, "n_unmapped": 0, "n_legs": 6435, "n_games": 104, "n_dates": 16, "n_alt": 6042, "result_res_agreement": null, "espn_summary_score_validation": {"source": "data/raw/nba_v2/summary", "n_matched": 132, "n_agree_scores_home_away": 132, "n_flipped": 0, "agreement_rate": 1.0}}, "NHL": {"n_gks": 118, "n_mapped": 118, "n_unmapped": 0, "n_legs": 1507, "n_games": 118, "n_dates": 16, "n_alt": 917, "result_res_agreement": null}, "NFL": {"n_gks": 31, "n_mapped": 30, "n_unmapped": 1, "n_legs": 1337, "n_games": 30, "n_dates": 7, "n_alt": 1180, "result_res_agreement": null}}
- Independent score validation: {"nba_box_vs_espn_summary": {"source": "data/raw/nba_v2/summary", "n_matched": 132, "n_agree_scores_home_away": 132, "n_flipped": 0, "agreement_rate": 1.0}, "results_jsonl_settled_tickers_for_our_series": {"KXNBATOTAL": 0, "KXNBASPREAD": 0, "KXNHLTOTAL": 0, "KXNHLSPREAD": 0, "KXNFLTOTAL": 0, "KXNFLSPREAD": 0}}

## 2. Driver Groups & t2735u Creative Candidates
- **NBA PRIOR_FBQ457:** ['pace', 'pace_sd', 'three_pa_rate', 'fta_rate', 'total_sd', 'ot_rate', 'abs_spread', 'spread_mismatch', 'mismatch_x_pace']
- **NBA TEMPO:** ['pace', 'pace_sd', 'pace_mismatch', 'pace_cv', 'pace_product', 'rest_x_pace']
- **NBA THREE:** ['three_pa_rate', 'three_pa_allowed', 'three_pa_match', 'three_pa_mismatch', 'three_pa_vol', 'three_pa_x_pace']
- **NBA FOUL_FT:** ['fta_rate', 'fta_allowed', 'fta_match', 'fta_vol', 'fouls_pg', 'fouls_drawn_pg', 'fouls_poss', 'foul_vol']
- **NBA EFF_CREATIVE:** ['net_rtg', 'def_rtg', 'opp3pa_rate', 'blk_pg', 'stl_pg', 'reb_pg', 'ast_rate', 'tov_rate', 'tov_vol', 'oreb_pct', 'close_rate', 'blowout_rate', 'margin_sd']
- **NBA REST_SITE:** ['rest_diff', 'b2b_any', 'three_in_four_any', 'early_any', 'rest_x_pace']
- **NBA SPREAD_BLOWOUT:** ['abs_spread', 'spread_sq', 'big_spread', 'spread_mismatch', 'mismatch_x_pace', 'spread_x_pace', 'blowout_rate', 'blowout_pace_x']
- **NBA MARKET_CONTROL:** ['total_line']
- **NBA T2735U_CREATIVE:** ['pace_mismatch', 'pace_product', 'rest_x_pace', 'three_pa_x_pace', 'net_rtg', 'def_rtg', 'opp3pa_rate', 'blk_pg', 'stl_pg', 'reb_pg', 'ast_rate', 'tov_rate', 'tov_vol', 'oreb_pct', 'margin_sd', 'close_rate', 'blowout_rate', 'spread_x_pace', 'blowout_pace_x', 'fta_match', 'fta_vol', 'foul_vol', 'three_pa_vol', 'three_pa_mismatch', 'three_pa_allowed']
- **NBA t2735u invented candidates tested:** ['pace_mismatch', 'pace_product', 'rest_x_pace', 'three_pa_x_pace', 'net_rtg', 'def_rtg', 'opp3pa_rate', 'blk_pg', 'stl_pg', 'reb_pg', 'ast_rate', 'tov_rate', 'tov_vol', 'oreb_pct', 'margin_sd', 'close_rate', 'blowout_rate', 'spread_x_pace', 'blowout_pace_x', 'fta_match', 'fta_vol', 'foul_vol', 'three_pa_vol', 'three_pa_mismatch', 'three_pa_allowed']
- **NHL PRIOR_FBQ457:** ['pace', 'pace_sd', 'shots_rate', 'pens_rate', 'total_sd', 'ot_rate', 'abs_spread', 'spread_mismatch', 'mismatch_x_pace']
- **NHL TEMPO:** ['pace', 'pace_sd', 'pace_mismatch', 'pace_cv', 'pace_product', 'rest_x_pace', 'schedule_density']
- **NHL SHOTS_FINISH:** ['shots_rate', 'shots_allowed', 'shot_match', 'shot_vol', 'shooting_pct', 'save_pct', 'pdo', 'shot_x_pace']
- **NHL SPECIAL_TEAMS:** ['ppg_for', 'ppg_against', 'pp_match', 'pens_rate', 'hits_pg', 'blocks_pg']
- **NHL VARIANCE_TAIL:** ['total_sd', 'total_mean', 'margin_sd', 'close_rate', 'blowout_rate', 'ot_rate']
- **NHL REST_SITE:** ['rest_diff', 'b2b_any', 'three_in_four_any', 'early_any']
- **NHL SPREAD_BLOWOUT:** ['abs_spread', 'spread_sq', 'big_spread', 'spread_mismatch', 'mismatch_x_pace', 'spread_x_pace', 'blowout_pace_x']
- **NHL MARKET_CONTROL:** ['total_line']
- **NHL T2735U_CREATIVE:** ['pace_mismatch', 'pace_product', 'rest_x_pace', 'schedule_density', 'shot_match', 'shot_vol', 'shot_x_pace', 'shooting_pct', 'save_pct', 'pdo', 'pp_match', 'ppg_for', 'ppg_against', 'hits_pg', 'blocks_pg', 'close_rate', 'blowout_rate', 'margin_sd', 'three_in_four_any', 'early_any', 'spread_x_pace', 'blowout_pace_x', 'pace_cv']
- **NHL t2735u invented candidates tested:** ['pace_mismatch', 'pace_product', 'rest_x_pace', 'schedule_density', 'shot_match', 'shot_vol', 'shot_x_pace', 'shooting_pct', 'save_pct', 'pdo', 'pp_match', 'ppg_for', 'ppg_against', 'hits_pg', 'blocks_pg', 'close_rate', 'blowout_rate', 'margin_sd', 'three_in_four_any', 'early_any', 'spread_x_pace', 'blowout_pace_x', 'pace_cv']
- **NFL PRIOR_FBQ457:** ['total_mean', 'total_sd', 'scoring_sum', 'margin_sd', 'pass_rate', 'abs_spread', 'spread_mismatch', 'mismatch_x_total', 'total_vs_prior']
- **NFL WEATHER:** ['wind', 'temp', 'bad_weather', 'wind_ge10', 'wind_ge15', 'cold_le32', 'dome', 'roof_open', 'weather_missing', 'wind_x_total', 'cold_x_total', 'spread_x_wind']
- **NFL KEY_NUMBERS:** ['near_key_total', 'near_key_spread', 'key_total_prox', 'key_spread_prox', 'key_x_wind', 'key_total_x_bad', 'total_line', 'abs_spread', 'spread_sq', 'big_spread']
- **NFL SCORING_VOL:** ['total_mean', 'total_sd', 'scoring_mean', 'scoring_allowed', 'scoring_sum', 'margin_sd', 'close_rate', 'one_score_rate', 'blowout_rate', 'win_rate', 'total_vs_prior']
- **NFL PASS_CONTEXT:** ['pass_rate', 'pass_mismatch', 'rest_diff', 'short_week_any', 'schedule_density']
- **NFL REST_SITE:** ['rest_diff', 'short_week_any', 'early_any', 'div_game', 'primetime', 'altitude_any', 'altitude_home', 'weather_missing']
- **NFL SPREAD_BLOWOUT:** ['abs_spread', 'spread_sq', 'big_spread', 'spread_mismatch', 'mismatch_x_total', 'total_vs_prior']
- **NFL MARKET_CONTROL:** ['total_line']
- **NFL T2735U_CREATIVE:** ['pass_rate', 'pass_mismatch', 'near_key_total', 'near_key_spread', 'key_total_prox', 'key_spread_prox', 'key_x_wind', 'key_total_x_bad', 'wind', 'temp', 'bad_weather', 'wind_ge10', 'wind_ge15', 'cold_le32', 'dome', 'roof_open', 'weather_missing', 'wind_x_total', 'cold_x_total', 'spread_x_wind', 'total_vs_prior', 'scoring_sum', 'close_rate', 'one_score_rate', 'blowout_rate', 'div_game', 'primetime', 'altitude_any', 'rest_diff', 'short_week_any', 'schedule_density', 'early_any']
- **NFL t2735u invented candidates tested:** ['pass_rate', 'pass_mismatch', 'near_key_total', 'near_key_spread', 'key_total_prox', 'key_spread_prox', 'key_x_wind', 'key_total_x_bad', 'wind', 'temp', 'bad_weather', 'wind_ge10', 'wind_ge15', 'cold_le32', 'dome', 'roof_open', 'weather_missing', 'wind_x_total', 'cold_x_total', 'spread_x_wind', 'total_vs_prior', 'scoring_sum', 'close_rate', 'one_score_rate', 'blowout_rate', 'div_game', 'primetime', 'altitude_any', 'rest_diff', 'short_week_any', 'schedule_density', 'early_any']

## 3. Historical OOS Driver Decomposition (F1/F2, vs closing/implied-line B1 const Student-t)
Negative delta = model loss lower than B1. Specs include PRIOR, driver groups, T2735U_CREATIVE, FULL, PRIOR_SKEW, FULL_SKEW.
| sport | spec | kind | mkt | fold | n_tr | n_te | sig0 | df | lam | dBrier | q_BH | dLogLoss | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | PRIOR_FBQ457 | t | total | F1 | 1228 | 1224 | 15.82 | 7.51 | 1.000 | 0.00030 | 0.0758 | 0.00114 | 0.0328 |
| NBA | T2735U_CREATIVE | t | total | F1 | 1228 | 1224 | 15.77 | 7.61 | 1.000 | 0.00047 | 0.0480 | 0.00200 | 0.0328 |
| NBA | FULL | t | total | F1 | 1228 | 1224 | 15.72 | 7.40 | 1.000 | 0.00118 | 0.0140 | 0.00502 | 0.0140 |
| NBA | FULL_SKEW | skew | total | F1 | 1228 | 1224 | 15.72 | 7.38 | 1.017 | 0.00121 | 0.0140 | 0.00521 | 0.0140 |
| NBA | PRIOR_FBQ457 | t | total | F2 | 2452 | 1225 | 15.90 | 7.66 | 1.000 | -0.00015 | 0.1064 | -0.00055 | 0.1264 |
| NBA | T2735U_CREATIVE | t | total | F2 | 2452 | 1225 | 15.75 | 7.62 | 1.000 | 0.00009 | 0.7475 | 0.00027 | 0.7875 |
| NBA | FULL | t | total | F2 | 2452 | 1225 | 15.84 | 7.71 | 1.000 | 0.00018 | 0.4393 | 0.00063 | 0.4878 |
| NBA | FULL_SKEW | skew | total | F2 | 2452 | 1225 | 15.81 | 7.73 | 1.011 | 0.00017 | 0.5637 | 0.00056 | 0.6430 |
| NBA | PRIOR_FBQ457 | t | spread | F1 | 1228 | 1224 | 11.78 | 7.49 | 1.000 | 0.00064 | 0.0407 | 0.00244 | 0.0140 |
| NBA | T2735U_CREATIVE | t | spread | F1 | 1228 | 1224 | 11.80 | 7.35 | 1.000 | 0.00098 | 0.0140 | 0.00425 | 0.0140 |
| NBA | FULL | t | spread | F1 | 1228 | 1224 | 11.73 | 7.20 | 1.000 | 0.00111 | 0.0140 | 0.00457 | 0.0140 |
| NBA | FULL_SKEW | skew | spread | F1 | 1228 | 1224 | 11.71 | 7.05 | 1.031 | 0.00117 | 0.0140 | 0.00479 | 0.0140 |
| NBA | PRIOR_FBQ457 | t | spread | F2 | 2452 | 1225 | 11.79 | 7.55 | 1.000 | -0.00005 | 0.8139 | -0.00016 | 0.8720 |
| NBA | T2735U_CREATIVE | t | spread | F2 | 2452 | 1225 | 11.85 | 7.41 | 1.000 | -0.00003 | 0.9750 | 0.00002 | 1.0000 |
| NBA | FULL | t | spread | F2 | 2452 | 1225 | 11.80 | 7.32 | 1.000 | 0.00007 | 0.9195 | 0.00047 | 0.8546 |
| NBA | FULL_SKEW | skew | spread | F2 | 2452 | 1225 | 11.81 | 7.33 | 1.006 | 0.00006 | 0.9362 | 0.00042 | 0.8670 |
| NHL | PRIOR_FBQ457 | t | total | F1 | 1308 | 1312 | 2.06 | 7.54 | 1.000 | 0.00021 | 0.0245 | 0.00026 | 0.7683 |
| NHL | T2735U_CREATIVE | t | total | F1 | 1308 | 1312 | 2.07 | 7.38 | 1.000 | 0.00013 | 0.3793 | 0.00012 | 0.9561 |
| NHL | FULL | t | total | F1 | 1308 | 1312 | 2.06 | 7.29 | 1.000 | 0.00020 | 0.1264 | 0.00037 | 0.7475 |
| NHL | FULL_SKEW | skew | total | F1 | 1308 | 1312 | 2.06 | 7.28 | 1.015 | 0.00023 | 0.1118 | 0.00035 | 0.7640 |
| NHL | PRIOR_FBQ457 | t | total | F2 | 2620 | 1312 | 2.08 | 7.57 | 1.000 | 0.00003 | 0.6447 | 0.00016 | 0.6542 |
| NHL | T2735U_CREATIVE | t | total | F2 | 2620 | 1312 | 2.08 | 7.48 | 1.000 | 0.00013 | 0.1929 | 0.00062 | 0.2721 |
| NHL | FULL | t | total | F2 | 2620 | 1312 | 2.09 | 7.59 | 1.000 | 0.00018 | 0.1064 | 0.00115 | 0.0140 |
| NHL | FULL_SKEW | skew | total | F2 | 2620 | 1312 | 2.09 | 7.60 | 1.065 | 0.00034 | 0.0691 | 0.00129 | 0.1823 |
| NHL | PRIOR_FBQ457 | t | spread | F1 | 1308 | 1312 | 2.36 | 7.76 | 1.000 | 0.00018 | 0.1435 | 0.00067 | 0.2691 |
| NHL | T2735U_CREATIVE | t | spread | F1 | 1308 | 1312 | 2.32 | 7.70 | 1.000 | 0.00018 | 0.2943 | 0.00033 | 0.7875 |
| NHL | FULL | t | spread | F1 | 1308 | 1312 | 2.34 | 7.67 | 1.000 | 0.00025 | 0.0956 | 0.00088 | 0.2771 |
| NHL | FULL_SKEW | skew | spread | F1 | 1308 | 1312 | 2.34 | 7.60 | 0.977 | 0.00031 | 0.0543 | 0.00116 | 0.1619 |
| NHL | PRIOR_FBQ457 | t | spread | F2 | 2620 | 1312 | 2.35 | 7.75 | 1.000 | 0.00001 | 0.9849 | 0.00017 | 0.8105 |
| NHL | T2735U_CREATIVE | t | spread | F2 | 2620 | 1312 | 2.33 | 7.69 | 1.000 | 0.00003 | 0.9398 | 0.00058 | 0.4393 |
| NHL | FULL | t | spread | F2 | 2620 | 1312 | 2.33 | 7.76 | 1.000 | 0.00005 | 0.8670 | 0.00061 | 0.4587 |
| NHL | FULL_SKEW | skew | spread | F2 | 2620 | 1312 | 2.34 | 7.75 | 0.976 | 0.00002 | 0.9626 | 0.00051 | 0.6611 |
| NFL | PRIOR_FBQ457 | t | total | F1 | 272 | 272 | 11.38 | 7.30 | 1.000 | 0.00015 | 0.8132 | 0.00104 | 0.7416 |
| NFL | T2735U_CREATIVE | t | total | F1 | 272 | 272 | 11.06 | 6.75 | 1.000 | 0.00176 | 0.0328 | 0.00656 | 0.2610 |
| NFL | FULL | t | total | F1 | 272 | 272 | 10.93 | 6.56 | 1.000 | 0.00216 | 0.0480 | 0.00844 | 0.2000 |
| NFL | FULL_SKEW | skew | total | F1 | 272 | 272 | 10.96 | 6.63 | 1.198 | 0.00225 | 0.2721 | 0.00939 | 0.3144 |
| NFL | PRIOR_FBQ457 | t | total | F2 | 544 | 272 | 11.11 | 7.29 | 1.000 | -0.00006 | 0.9658 | -0.00038 | 0.9149 |
| NFL | T2735U_CREATIVE | t | total | F2 | 544 | 272 | 10.97 | 6.97 | 1.000 | 0.00106 | 0.2550 | 0.00570 | 0.1895 |
| NFL | FULL | t | total | F2 | 544 | 272 | 10.82 | 6.39 | 1.000 | 0.00093 | 0.4506 | 0.00545 | 0.3749 |
| NFL | FULL_SKEW | skew | total | F2 | 544 | 272 | 10.88 | 6.97 | 1.111 | 0.00066 | 0.7463 | 0.00357 | 0.7296 |
| NFL | PRIOR_FBQ457 | t | spread | F1 | 272 | 272 | 14.93 | 6.71 | 1.000 | -0.00279 | 0.0140 | -0.00808 | 0.0543 |
| NFL | T2735U_CREATIVE | t | spread | F1 | 272 | 272 | 14.89 | 6.36 | 1.000 | 0.00382 | 0.0407 | 0.01580 | 0.0407 |
| NFL | FULL | t | spread | F1 | 272 | 272 | 14.12 | 6.44 | 1.000 | 0.00171 | 0.5740 | 0.01060 | 0.2348 |
| NFL | FULL_SKEW | skew | spread | F1 | 272 | 272 | 14.06 | 6.43 | 1.019 | 0.00150 | 0.6200 | 0.00976 | 0.2974 |
| NFL | PRIOR_FBQ457 | t | spread | F2 | 544 | 272 | 15.05 | 6.96 | 1.000 | -0.00651 | 0.0140 | -0.01931 | 0.0140 |
| NFL | T2735U_CREATIVE | t | spread | F2 | 544 | 272 | 15.32 | 6.74 | 1.000 | -0.00380 | 0.0140 | -0.01155 | 0.0140 |
| NFL | FULL | t | spread | F2 | 544 | 272 | 14.71 | 6.73 | 1.000 | -0.00532 | 0.0140 | -0.01504 | 0.0245 |
| NFL | FULL_SKEW | skew | spread | F2 | 544 | 272 | 14.61 | 6.88 | 1.053 | -0.00564 | 0.0140 | -0.01550 | 0.0245 |
- Significant improving hist tests (any cell, BH q<=0.05, CI upper<0): 73
  - HIST|NBA|TEMPO|total|F2|brier|all|gid: delta=-0.00017 CI=[-0.00029, -0.00006] q_BH=0.0480
  - HIST|NBA|TEMPO|total|F2|brier|all|date: delta=-0.00017 CI=[-0.00028, -0.00006] q_BH=0.0328
  - HIST|NBA|TEMPO|total|F2|logloss|all|date: delta=-0.00062 CI=[-0.00100, -0.00024] q_BH=0.0140
  - HIST|NHL|MARKET_CONTROL|total|F1|brier|band35_65|gid: delta=-0.00008 CI=[-0.00011, -0.00006] q_BH=0.0140
  - HIST|NHL|MARKET_CONTROL|total|F1|logloss|band35_65|gid: delta=-0.00018 CI=[-0.00023, -0.00012] q_BH=0.0140
  - HIST|NHL|MARKET_CONTROL|total|F2|brier|band35_65|gid: delta=-0.00005 CI=[-0.00006, -0.00004] q_BH=0.0140
  - HIST|NHL|MARKET_CONTROL|total|F2|logloss|band35_65|gid: delta=-0.00011 CI=[-0.00013, -0.00008] q_BH=0.0140
  - HIST|NHL|SPREAD_BLOWOUT|spread|F1|brier|band35_65|gid: delta=-0.00012 CI=[-0.00015, -0.00009] q_BH=0.0140
  - HIST|NHL|SPREAD_BLOWOUT|spread|F1|logloss|band35_65|gid: delta=-0.00024 CI=[-0.00030, -0.00018] q_BH=0.0140
  - HIST|NHL|PRIOR_FBQ457|spread|F2|brier|band35_65|gid: delta=-0.00012 CI=[-0.00015, -0.00008] q_BH=0.0140
  - HIST|NHL|PRIOR_FBQ457|spread|F2|logloss|band35_65|gid: delta=-0.00024 CI=[-0.00030, -0.00017] q_BH=0.0140
  - HIST|NHL|SPREAD_BLOWOUT|spread|F2|brier|band35_65|gid: delta=-0.00024 CI=[-0.00026, -0.00022] q_BH=0.0140
  - HIST|NHL|SPREAD_BLOWOUT|spread|F2|logloss|band35_65|gid: delta=-0.00049 CI=[-0.00053, -0.00045] q_BH=0.0140
  - HIST|NHL|T2735U_CREATIVE|spread|F2|brier|band35_65|gid: delta=-0.00011 CI=[-0.00016, -0.00006] q_BH=0.0140
  - HIST|NHL|T2735U_CREATIVE|spread|F2|logloss|band35_65|gid: delta=-0.00023 CI=[-0.00033, -0.00013] q_BH=0.0140

## 4. F3 Real-Ask Scoring & Rung Diagnostics (15+ ET dates, real Kalshi asks)
| series | sport | mkt | legs | games | dates | alt | sig_FULL | sig_B1 | sig_mkt | real_sd | mid | p_FULL | yes_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBATOTAL | NBA | total | 3013 | 104 | 16 | 2909 | 15.91 | 15.96 | 17.37 | 16.97 | 0.507 | 0.503 | 0.521 |
| KXNBASPREAD | NBA | spread | 3422 | 104 | 16 | 3133 | 11.79 | 12.00 | 13.07 | 15.43 | 0.254 | 0.247 | 0.246 |
| KXNHLTOTAL | NHL | total | 1035 | 118 | 16 | 681 | 2.21 | 2.08 | 2.39 | 2.51 | 0.572 | 0.562 | 0.581 |
| KXNHLSPREAD | NHL | spread | 472 | 118 | 16 | 236 | 2.19 | 2.34 | 3.33 | 2.71 | 0.250 | 0.248 | 0.248 |
| KXNFLTOTAL | NFL | total | 570 | 30 | 7 | 493 | 12.48 | 11.22 | 12.51 | 14.89 | 0.490 | 0.484 | 0.542 |
| KXNFLSPREAD | NFL | spread | 767 | 30 | 7 | 687 | 13.41 | 15.95 | 11.59 | 11.87 | 0.291 | 0.312 | 0.283 |
- F3 significant improving scoring tests (vs B1 const or real Kalshi mid): 3 (see JSON tests).
  - F3SCORE|NBA|spread|PRIOR_FBQ457|B1_CLOSING_CONST_T|logloss|band35_65|gid: delta=-0.00092 CI=[-0.00160, -0.00030] q_BH=0.0328
  - F3SCORE|NBA|spread|PRIOR_SKEW|B1_CLOSING_CONST_T|brier|band35_65|gid: delta=-0.00049 CI=[-0.00084, -0.00017] q_BH=0.0480
  - F3SCORE|NBA|spread|PRIOR_SKEW|B1_CLOSING_CONST_T|logloss|band35_65|gid: delta=-0.00110 CI=[-0.00188, -0.00036] q_BH=0.0328

## 5. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee; spread<=0.05)
- Policy definitions: `yes` buys YES on every leg in the regime/price band (not model-edge-conditioned); `no` buys NO on every leg; `edge` picks the better side only when model_p - ask - fee > 0.01 (model-conditioned). Arms pool total+spread legs within a sport/regime/band; market_mix is stored in JSON.
| arm | n | games | dates | avg_px | hit | ROI | CI_gid | CI_date | p_gid | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| NFL|margin_sd_hi|70-92|no|p_FULL | 24 | 5 | 3 | 0.204 | 0.500 | +125.9887% | [-0.00%, +256.35%] | [+58.73%, +466.04%] | 0.0640 | 0.2755 |
| NFL|close_rate_hi|35-65|edge|p_FULL | 22 | 7 | 2 | 0.468 | 0.682 | +39.6648% | [+6.38%, +71.12%] | - | 0.0270 | 0.1619 |
| NHL|ppg_for_hi|35-65|edge|p_FULL | 38 | 20 | 13 | 0.514 | 0.737 | +38.0671% | [+6.52%, +65.33%] | [+4.85%, +63.76%] | 0.0200 | 0.1355 |
| NBA|net_rtg_hi|70-92|no|p_FULL | 231 | 27 | 13 | 0.190 | 0.268 | +30.7190% | [-29.05%, +95.77%] | [-29.23%, +92.77%] | 0.3388 | 0.7079 |
| NFL|total_sd_hi|70-92|edge|p_FULL | 37 | 14 | 6 | 0.197 | 0.270 | +26.7427% | [-83.37%, +120.21%] | [-86.03%, +111.27%] | 0.6477 | 0.8932 |
| NHL|shot_vol_hi|35-65|yes|p_FULL | 74 | 28 | 13 | 0.501 | 0.649 | +24.4168% | [-2.54%, +51.47%] | [+0.87%, +49.94%] | 0.0730 | 0.2943 |
| NHL|pdo_hi|70-92|edge|p_FULL | 42 | 25 | 14 | 0.236 | 0.310 | +23.9276% | [-39.64%, +93.91%] | [-49.29%, +101.58%] | 0.5247 | 0.8280 |
| NFL|near_key_total|35-65|edge|p_FULL | 66 | 23 | 5 | 0.450 | 0.576 | +22.4621% | [-11.80%, +53.30%] | [-53.92%, +55.79%] | 0.1779 | 0.4964 |
| NBA|spread_mismatch_hi|70-92|no|p_FULL | 259 | 31 | 13 | 0.191 | 0.251 | +21.3592% | [-27.54%, +76.44%] | [-29.04%, +62.79%] | 0.4158 | 0.7557 |
| NFL|all|70-92|edge|p_FULL_SKEW | 54 | 17 | 6 | 0.289 | 0.370 | +21.1387% | [-37.47%, +93.20%] | [-34.64%, +83.91%] | 0.4908 | 0.8021 |
| NFL|alt|70-92|edge|p_FULL_SKEW | 54 | 17 | 6 | 0.289 | 0.370 | +21.1387% | [-38.18%, +96.77%] | [-35.97%, +81.28%] | 0.5227 | 0.8268 |
| NFL|all|35-65|edge|p_FULL_SKEW | 79 | 27 | 6 | 0.446 | 0.557 | +19.4354% | [-11.56%, +51.96%] | [-73.96%, +50.93%] | 0.2239 | 0.5666 |
| NHL|close_rate_hi|70-92|no|p_FULL | 90 | 45 | 14 | 0.168 | 0.211 | +16.2080% | [-39.95%, +83.55%] | [-31.79%, +83.22%] | 0.5727 | 0.8552 |
| NFL|all|35-65|edge|p_FULL | 80 | 27 | 6 | 0.455 | 0.550 | +15.6981% | [-15.85%, +45.62%] | [-63.44%, +46.78%] | 0.3168 | 0.6833 |
| NFL|close_rate_hi|70-92|no|p_FULL | 34 | 9 | 3 | 0.189 | 0.235 | +15.2738% | [-100.00%, +147.17%] | [-100.00%, +170.27%] | 0.8536 | 0.9748 |
| NBA|all|70-92|edge|p_FULL_SKEW | 38 | 19 | 8 | 0.447 | 0.526 | +14.0251% | [-13.11%, +34.09%] | [-6.25%, +22.95%] | 0.2519 | 0.6059 |
| NBA|alt|70-92|edge|p_FULL_SKEW | 38 | 19 | 8 | 0.447 | 0.526 | +14.0251% | [-11.25%, +34.85%] | [-5.93%, +22.82%] | 0.2239 | 0.5666 |
| NFL|dome|35-65|yes|p_FULL | 97 | 7 | 4 | 0.499 | 0.588 | +13.3201% | [-22.99%, +51.28%] | [-31.74%, +36.46%] | 0.4838 | 0.7990 |
| NFL|total_sd_hi|35-65|edge|p_FULL | 50 | 16 | 5 | 0.461 | 0.540 | +12.3128% | [-30.72%, +55.08%] | [-72.32%, +49.07%] | 0.5717 | 0.8547 |
| NHL|ppg_for_hi|35-65|yes|p_FULL | 56 | 20 | 13 | 0.506 | 0.589 | +12.0924% | [-14.86%, +37.04%] | [-18.38%, +33.33%] | 0.3628 | 0.7287 |
| NHL|pace_hi|35-65|yes|p_FULL | 28 | 9 | 9 | 0.526 | 0.607 | +11.1111% | [-37.00%, +60.17%] | [-39.81%, +59.79%] | 0.6357 | 0.8845 |
| NBA|close_rate_hi|70-92|edge|p_FULL | 27 | 10 | 7 | 0.254 | 0.296 | +11.1111% | [-100.00%, +73.34%] | [-100.00%, +59.57%] | 0.7946 | 0.9561 |
| NHL|pdo_hi|70-92|no|p_FULL | 89 | 44 | 14 | 0.168 | 0.202 | +10.7692% | [-43.00%, +71.68%] | [-51.77%, +65.98%] | 0.7066 | 0.9195 |
| NFL|total_sd_hi|70-92|no|p_FULL | 78 | 18 | 6 | 0.194 | 0.231 | +9.6224% | [-60.08%, +90.83%] | [-47.60%, +101.02%] | 0.8026 | 0.9578 |
| NBA|pace_hi|70-92|yes|p_FULL | 51 | 6 | 5 | 0.827 | 0.922 | +9.5061% | [+2.35%, +16.17%] | [+3.40%, +18.34%] | 0.0060 | 0.0543 |
- Formal F3 taker ROI arms=194 (full list in JSON tests). F3 ROI both-cluster pass arms=0: []
  - Closest both-CI-positive ROI arm: ROI|NBA|pace_hi|70-92|yes|p_FULL|taker | n=51 legs / 6 games / 5 ET dates; market_mix={'total': 47, 'spread': 4}; policy=yes; model_conditioned=False; avg_price=0.827 hit=0.922 ROI=+9.5061% CI_gid=[+2.35%, +16.17%] (p=0.0060, q_BH=0.0543) CI_date=[+3.40%, +18.34%] (p=0.0010, q_BH=0.0140); passes both BS q<=0.05=False.

## 6. Maker Fill-Conditional Sim (FBQ-404 shadow_sim cache; strict ask_crosses_bid_pretip)
- maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache contains NCAAB totals/spreads and NBA/NHL props only; NBA/NHL/NFL game total/spread series have zero overlap, so no maker ROI claim is made. shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']; matched arms=0; shadow series=['KXNBA3PT', 'KXNBAAST', 'KXNBAPTS', 'KXNBAREB', 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNHLPTS']

## 7. Tail Bust & Adverse-Selection Reduction Tests
| id | n | delta_bust | CI | p | q_BH |
|---|---|---|---|---|---|
| TAIL|NBA|PRIOR_FBQ457|total|F1|bust|p>=0.80|gid | 12674 | 0.00788 | [0.00531, 0.01066] | 0.0010 | 0.0140 |
| TAIL|NBA|TEMPO|total|F1|bust|p>=0.80|gid | 12862 | 0.01018 | [0.00770, 0.01262] | 0.0010 | 0.0140 |
| TAIL|NBA|THREE|total|F1|bust|p>=0.80|gid | 12636 | 0.00713 | [0.00485, 0.00959] | 0.0010 | 0.0140 |
| TAIL|NBA|FOUL_FT|total|F1|bust|p>=0.80|gid | 12698 | 0.00510 | [0.00283, 0.00741] | 0.0010 | 0.0140 |
| TAIL|NBA|EFF_CREATIVE|total|F1|bust|p>=0.80|gid | 13205 | 0.00901 | [0.00656, 0.01139] | 0.0010 | 0.0140 |
| TAIL|NBA|REST_SITE|total|F1|bust|p>=0.80|gid | 12538 | 0.00342 | [0.00135, 0.00547] | 0.0050 | 0.0480 |
| TAIL|NBA|SPREAD_BLOWOUT|total|F1|bust|p>=0.80|gid | 12863 | 0.00734 | [0.00496, 0.00985] | 0.0010 | 0.0140 |
| TAIL|NBA|MARKET_CONTROL|total|F1|bust|p>=0.80|gid | 12860 | 0.00770 | [0.00527, 0.01018] | 0.0010 | 0.0140 |
| TAIL|NBA|T2735U_CREATIVE|total|F1|bust|p>=0.80|gid | 13019 | 0.00936 | [0.00612, 0.01237] | 0.0010 | 0.0140 |
| TAIL|NBA|FULL|total|F1|bust|p>=0.80|gid | 12951 | 0.01175 | [0.00765, 0.01569] | 0.0010 | 0.0140 |
| TAIL|NBA|PRIOR_SKEW|total|F1|bust|p>=0.80|gid | 12776 | 0.00971 | [0.00713, 0.01216] | 0.0010 | 0.0140 |
| TAIL|NBA|FULL_SKEW|total|F1|bust|p>=0.80|gid | 13151 | 0.01404 | [0.00987, 0.01816] | 0.0010 | 0.0140 |
| TAIL|NBA|PRIOR_FBQ457|total|F2|bust|p>=0.80|gid | 12548 | 0.00275 | [0.00088, 0.00485] | 0.0060 | 0.0543 |
| TAIL|NBA|TEMPO|total|F2|bust|p>=0.80|gid | 12637 | 0.00529 | [0.00303, 0.00770] | 0.0010 | 0.0140 |
| TAIL|NBA|THREE|total|F2|bust|p>=0.80|gid | 12877 | 0.01087 | [0.00826, 0.01350] | 0.0010 | 0.0140 |
| TAIL|NBA|FOUL_FT|total|F2|bust|p>=0.80|gid | 12627 | 0.00442 | [0.00243, 0.00683] | 0.0010 | 0.0140 |
| TAIL|NBA|EFF_CREATIVE|total|F2|bust|p>=0.80|gid | 13118 | 0.01218 | [0.00955, 0.01487] | 0.0010 | 0.0140 |
| TAIL|NBA|REST_SITE|total|F2|bust|p>=0.80|gid | 12621 | 0.00623 | [0.00404, 0.00843] | 0.0010 | 0.0140 |
| TAIL|NBA|SPREAD_BLOWOUT|total|F2|bust|p>=0.80|gid | 12788 | 0.00864 | [0.00606, 0.01123] | 0.0010 | 0.0140 |
| TAIL|NBA|MARKET_CONTROL|total|F2|bust|p>=0.80|gid | 12573 | 0.00333 | [0.00135, 0.00545] | 0.0020 | 0.0245 |
| TAIL|NBA|T2735U_CREATIVE|total|F2|bust|p>=0.80|gid | 12941 | 0.00959 | [0.00699, 0.01224] | 0.0010 | 0.0140 |
| TAIL|NBA|FULL|total|F2|bust|p>=0.80|gid | 12881 | 0.00931 | [0.00660, 0.01206] | 0.0010 | 0.0140 |
| TAIL|NBA|PRIOR_SKEW|total|F2|bust|p>=0.80|gid | 12682 | 0.00409 | [0.00200, 0.00641] | 0.0010 | 0.0140 |
| TAIL|NBA|FULL_SKEW|total|F2|bust|p>=0.80|gid | 12976 | 0.01065 | [0.00776, 0.01363] | 0.0010 | 0.0140 |
| TAIL|NBA|THREE|spread|F1|bust|p>=0.80|gid | 11926 | -0.00433 | [-0.00671, -0.00207] | 0.0010 | 0.0140 |
| TAIL|NBA|SPREAD_BLOWOUT|spread|F1|bust|p>=0.80|gid | 12481 | 0.00361 | [0.00170, 0.00557] | 0.0010 | 0.0140 |
| TAIL|NBA|EFF_CREATIVE|spread|F2|bust|p>=0.80|gid | 12498 | 0.00279 | [0.00060, 0.00484] | 0.0060 | 0.0543 |
| TAIL|NBA|T2735U_CREATIVE|spread|F2|bust|p>=0.80|gid | 12568 | 0.00322 | [0.00070, 0.00564] | 0.0110 | 0.0887 |
| TAIL|NBA|FULL|spread|F2|bust|p>=0.80|gid | 12619 | 0.00340 | [0.00040, 0.00666] | 0.0260 | 0.1595 |
| TAIL|NBA|PRIOR_SKEW|spread|F2|bust|p>=0.80|gid | 12438 | 0.00168 | [0.00015, 0.00339] | 0.0340 | 0.1859 |
| TAIL|NBA|FULL_SKEW|spread|F2|bust|p>=0.80|gid | 12634 | 0.00356 | [0.00056, 0.00648] | 0.0210 | 0.1398 |
| TAIL|NHL|REST_SITE|total|F1|bust|p>=0.80|gid | 23603 | -0.00027 | [-0.00061, -0.00002] | 0.0240 | 0.1511 |
| TAIL|NHL|T2735U_CREATIVE|total|F1|bust|p>=0.80|gid | 23557 | -0.00062 | [-0.00120, -0.00015] | 0.0070 | 0.0619 |
| TAIL|NHL|VARIANCE_TAIL|total|F2|bust|p>=0.80|gid | 23566 | -0.00059 | [-0.00114, -0.00015] | 0.0110 | 0.0887 |
| TAIL|NHL|REST_SITE|total|F2|bust|p>=0.80|gid | 23529 | -0.00100 | [-0.00166, -0.00041] | 0.0030 | 0.0328 |
| TAIL|NHL|T2735U_CREATIVE|total|F2|bust|p>=0.80|gid | 23511 | -0.00117 | [-0.00191, -0.00051] | 0.0010 | 0.0140 |
| TAIL|NHL|FULL|total|F2|bust|p>=0.80|gid | 23471 | -0.00114 | [-0.00196, -0.00046] | 0.0010 | 0.0140 |
| TAIL|NHL|PRIOR_FBQ457|spread|F1|bust|p>=0.80|gid | 16124 | 0.00658 | [0.00482, 0.00849] | 0.0010 | 0.0140 |
| TAIL|NHL|TEMPO|spread|F1|bust|p>=0.80|gid | 16062 | 0.00526 | [0.00356, 0.00699] | 0.0010 | 0.0140 |
| TAIL|NHL|SHOTS_FINISH|spread|F1|bust|p>=0.80|gid | 15963 | 0.00295 | [0.00153, 0.00444] | 0.0010 | 0.0140 |
| TAIL|NHL|SPECIAL_TEAMS|spread|F1|bust|p>=0.80|gid | 15863 | 0.00246 | [0.00131, 0.00365] | 0.0010 | 0.0140 |
| TAIL|NHL|VARIANCE_TAIL|spread|F1|bust|p>=0.80|gid | 15938 | 0.00295 | [0.00163, 0.00425] | 0.0010 | 0.0140 |
| TAIL|NHL|REST_SITE|spread|F1|bust|p>=0.80|gid | 15905 | 0.00242 | [0.00118, 0.00372] | 0.0010 | 0.0140 |
| TAIL|NHL|T2735U_CREATIVE|spread|F1|bust|p>=0.80|gid | 16269 | 0.00940 | [0.00723, 0.01155] | 0.0010 | 0.0140 |
| TAIL|NHL|FULL|spread|F1|bust|p>=0.80|gid | 16228 | 0.00815 | [0.00613, 0.01030] | 0.0010 | 0.0140 |
| TAIL|NHL|PRIOR_SKEW|spread|F1|bust|p>=0.80|gid | 15904 | 0.00267 | [0.00136, 0.00410] | 0.0010 | 0.0140 |
| TAIL|NHL|FULL_SKEW|spread|F1|bust|p>=0.80|gid | 16035 | 0.00419 | [0.00242, 0.00597] | 0.0010 | 0.0140 |
| TAIL|NHL|PRIOR_FBQ457|spread|F2|bust|p>=0.80|gid | 15927 | 0.00316 | [0.00178, 0.00456] | 0.0010 | 0.0140 |
| TAIL|NHL|SHOTS_FINISH|spread|F2|bust|p>=0.80|gid | 15954 | 0.00361 | [0.00218, 0.00505] | 0.0010 | 0.0140 |
| TAIL|NHL|SPECIAL_TEAMS|spread|F2|bust|p>=0.80|gid | 15827 | 0.00138 | [0.00047, 0.00238] | 0.0010 | 0.0140 |
| TAIL|NHL|VARIANCE_TAIL|spread|F2|bust|p>=0.80|gid | 15975 | 0.00387 | [0.00241, 0.00550] | 0.0010 | 0.0140 |
| TAIL|NHL|REST_SITE|spread|F2|bust|p>=0.80|gid | 15812 | 0.00129 | [0.00042, 0.00222] | 0.0020 | 0.0245 |
| TAIL|NHL|SPREAD_BLOWOUT|spread|F2|bust|p>=0.80|gid | 15803 | 0.00101 | [0.00025, 0.00187] | 0.0080 | 0.0691 |
| TAIL|NHL|T2735U_CREATIVE|spread|F2|bust|p>=0.80|gid | 15993 | 0.00380 | [0.00235, 0.00543] | 0.0010 | 0.0140 |
| TAIL|NHL|FULL|spread|F2|bust|p>=0.80|gid | 16009 | 0.00424 | [0.00266, 0.00590] | 0.0010 | 0.0140 |
| TAIL|NHL|PRIOR_SKEW|spread|F2|bust|p>=0.80|gid | 15815 | 0.00151 | [0.00055, 0.00248] | 0.0010 | 0.0140 |
| TAIL|NHL|FULL_SKEW|spread|F2|bust|p>=0.80|gid | 15868 | 0.00218 | [0.00097, 0.00348] | 0.0010 | 0.0140 |
| TAIL|NFL|PRIOR_FBQ457|total|F1|bust|p>=0.80|gid | 3940 | 0.00897 | [0.00494, 0.01298] | 0.0010 | 0.0140 |
| TAIL|NFL|WEATHER|total|F1|bust|p>=0.80|gid | 3912 | 0.00504 | [0.00039, 0.01052] | 0.0350 | 0.1895 |
| TAIL|NFL|KEY_NUMBERS|total|F1|bust|p>=0.80|gid | 3910 | 0.00611 | [0.00058, 0.01170] | 0.0300 | 0.1714 |
| TAIL|NFL|SCORING_VOL|total|F1|bust|p>=0.80|gid | 3920 | 0.00624 | [0.00256, 0.00996] | 0.0020 | 0.0245 |
| TAIL|NFL|REST_SITE|total|F1|bust|p>=0.80|gid | 3907 | 0.00671 | [0.00231, 0.01113] | 0.0050 | 0.0480 |
| TAIL|NFL|SPREAD_BLOWOUT|total|F1|bust|p>=0.80|gid | 3915 | 0.00692 | [0.00248, 0.01202] | 0.0060 | 0.0543 |
| TAIL|NFL|MARKET_CONTROL|total|F1|bust|p>=0.80|gid | 3914 | 0.00746 | [0.00403, 0.01112] | 0.0010 | 0.0140 |
| TAIL|NFL|T2735U_CREATIVE|total|F1|bust|p>=0.80|gid | 3938 | 0.00954 | [0.00174, 0.01734] | 0.0120 | 0.0956 |
| TAIL|NFL|PRIOR_SKEW|total|F1|bust|p>=0.80|gid | 4113 | 0.01486 | [0.00936, 0.02094] | 0.0010 | 0.0140 |
| TAIL|NFL|FULL_SKEW|total|F1|bust|p>=0.80|gid | 4147 | 0.02076 | [0.01057, 0.03039] | 0.0010 | 0.0140 |
| TAIL|NFL|PRIOR_FBQ457|total|F2|bust|p>=0.80|gid | 4188 | -0.01005 | [-0.01446, -0.00583] | 0.0010 | 0.0140 |
| TAIL|NFL|KEY_NUMBERS|total|F2|bust|p>=0.80|gid | 4212 | -0.00609 | [-0.01020, -0.00205] | 0.0050 | 0.0480 |
| TAIL|NFL|SCORING_VOL|total|F2|bust|p>=0.80|gid | 4175 | -0.01003 | [-0.01464, -0.00545] | 0.0010 | 0.0140 |
| TAIL|NFL|PASS_CONTEXT|total|F2|bust|p>=0.80|gid | 4257 | -0.00502 | [-0.00899, -0.00168] | 0.0020 | 0.0245 |
| TAIL|NFL|REST_SITE|total|F2|bust|p>=0.80|gid | 4244 | -0.00448 | [-0.00855, -0.00083] | 0.0180 | 0.1264 |
| TAIL|NFL|SPREAD_BLOWOUT|total|F2|bust|p>=0.80|gid | 4179 | -0.01169 | [-0.01650, -0.00751] | 0.0010 | 0.0140 |
| TAIL|NFL|MARKET_CONTROL|total|F2|bust|p>=0.80|gid | 4229 | -0.00532 | [-0.00898, -0.00201] | 0.0010 | 0.0140 |
| TAIL|NFL|WEATHER|spread|F1|bust|p>=0.80|gid | 1750 | 0.02553 | [0.00906, 0.04187] | 0.0040 | 0.0407 |
| TAIL|NFL|PASS_CONTEXT|spread|F1|bust|p>=0.80|gid | 1756 | 0.01933 | [0.00427, 0.03499] | 0.0150 | 0.1118 |
| TAIL|NFL|PRIOR_SKEW|spread|F1|bust|p>=0.80|gid | 1911 | 0.02181 | [0.00721, 0.03577] | 0.0060 | 0.0543 |
- No |Delta_AS| reduction test reached q_BH<=0.20.

## 8. Frozen Evaluator / Blind Recompute & Limitations
- Frozen evaluator variant: F3_CROSS_LEAGUE_FULL_YES_all; metrics={"n": 9279, "brier": 0.16025348932592035, "brier_model": 0.16025348932592035, "brier_market": 0.15835518913676042, "brier_skill_vs_market": -0.011987609623076434, "log_loss": 0.48946710748913974, "ece_10bin": 0.013955017697323515, "roi_pre_fee": 0.01645603052114524, "roi_post_fee": -0.02953016227436966, "hit_rate": 0.39411574523116716, "p_value_roi_post_fee_le0": 0.7151424287856072}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 9279, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 9279, "claimed": 9279.0, "units": "count", "recomputed": 9279, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.16025348932592035, "claimed": 0.16025348932592035, "units": "fraction", "recomputed": 0.16025348932592035, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.48946710748913974, "clai
- **Verdict interpretation / why it missed (if any):** DEPLOYABLE_FIX gate met via matched F1&F2 OOS improvements (NFL spread PRIOR_FBQ457/PRIOR_SKEW/SPREAD_BLOWOUT and NHL total/spread band35_65 MARKET_CONTROL/SPREAD_BLOWOUT vs closing/implied-line B1 const Student-t; BH q<=0.05). EDGE=False: no F3 real-ask taker or maker arm passed both gid and ET-date cluster CIs >0 AND global BH q<=0.05; closest both-CI-positive arm={"arm": "ROI|NBA|pace_hi|70-92|yes|p_FULL|taker", "n": 51, "n_games": 6, "n_dates": 5, "avg_price": 0.8268627450980391, "hit_rate": 0.9215686274509803, "roi": 0.09506057781919851, "ci_gid": [0.023454157782515993, 0.16167163457568948], "ci_date": [0.034034268834320903, 0.18343195266272191], "p_gid": 0.005997001499250375, "p_date": 0.0009995002498750624, "q_bh_gid": 0.054277945772876264, "q_bh_date": 0.014045608774560087, "q_holm_gid": 1.0, "q_holm_date": 1.0, "market_mix": {"total": 47, "spread": 4}, "policy": "yes", "model_conditioned": false, "passes_both_bh": false}. Tail-bust and |Delta_AS| gates also did not pass; maker game-line overlap is zero.
- **Next hypothesis:** Test market-anchored variance scaling (log sigma on implied Kalshi rung dispersion) and skew-t/point-mass NHL empty-net and NFL key-number models with a pre-registered forward shadow-fill maker test on game-line series once the shadow cache includes game total/spread quotes over 20+ ET dates.
- F3 outcomes for NBA/NHL/NFL game totals/spreads are mapped from NBA/NHL box JSONs and data/raw/nfl_games.csv on ET slate_date + team pair matching. Independent NBA validation vs ESPN summaries: {"source": "data/raw/nba_v2/summary", "n_matched": 132, "n_agree_scores_home_away": 132, "n_flipped": 0, "agreement_rate": 1.0}. results.jsonl contains zero settled NBA/NHL/NFL game total/spread tickers ({"KXNBATOTAL": 0, "KXNBASPREAD": 0, "KXNHLTOTAL": 0, "KXNHLSPREAD": 0, "KXNFLTOTAL": 0, "KXNFLSPREAD": 0}), so outcomes use official box/nfl_games scores; quote_time_log + results.jsonl coverage gate is reported separately.
- Historical F1/F2 game-line gate compares each league model vs closing/implied-line-centered constant-sigma Student-t B1 (B1_CLOSING_CONST_T) on alt-rung grids: NBA uses ESPN DraftKings/ESPN BET closing lines; NHL uses fs_nhl_dataset close_tot + close_p_ml implied margin (calibrated scale 1.8 as in FBQ-457); NFL uses nfl_games closing total/spread. No synthetic translated_main_fair rows are used.
- fs_parlay_legs has zero NBA/NHL/NFL game total/spread rows (only player props); odds_hist.db has only player-prop markets and no Dec-2026 window; no local real-vig game-line alt ladder exists for F1/F2, so historical scoring uses closing-line B1.
- F3 NBA/NHL market main lines are inferred from real Kalshi pregame rungs (rung with mid closest to 0.50); NFL F3 total/spread lines also use Kalshi main rungs when available, fallback to nfl_games line. These are pregame market centers used for feature/center construction; ROI uses real asks and exact ceil taker fees.
- F3 NBA features use causal rolling priors from NBA box JSONs (Nov 19-Dec 24, 2026) because data/nba_factors/team_games.pkl ends 2026-10-20; early Dec games have ~6-8 prior games, so n_prior is lower than historical full-season windows. NHL F3 features use nhl_box JSONs (Oct 16-Dec 22, 2026) with OT/SO flags unavailable (median-imputed). NFL F3 weather is mostly missing in Dec-2026 data/raw/nfl_games.csv (weather_missing flag carries this) and pass rate comes from fs_nfl_dataset causal ewm5 where covered.
- Maker fill-conditional simulation uses FBQ-404 shadow_sim cache (dates 2026-12-08..2026-12-21; NCAAB game totals/spreads and NBA/NHL props only) so NBA/NHL/NFL game total/spread maker arms have zero ticker overlap; no maker ROI/EDGE claim is made and raw shadow_quotes.db is not touched.
- F3 ROI near-miss / fragility caveat: pass-arm details=[]; closest both-CI-positive arm={"arm": "ROI|NBA|pace_hi|70-92|yes|p_FULL|taker", "n": 51, "n_games": 6, "n_dates": 5, "avg_price": 0.8268627450980391, "hit_rate": 0.9215686274509803, "roi": 0.09506057781919851, "ci_gid": [0.023454157782515993, 0.16167163457568948], "ci_date": [0.034034268834320903, 0.18343195266272191], "p_gid": 0.005997001499250375, "p_date": 0.0009995002498750624, "q_bh_gid": 0.054277945772876264, "q_bh_date": 0.014045608774560087, "q_holm_gid": 1.0, "q_holm_date": 1.0, "market_mix": {"total": 47, "spread": 4}, "policy": "yes", "model_conditioned": false, "passes_both_bh": false}. The nearest arm uses only a few games/ET dates and is a buy-YES price-band policy (not edge-conditioned on model_p); global Holm q<=0.05 count=0; no deployment claim is made from it.
- Multiplicity/cluster note: matched F1&F2 hist cells are keyed by (sport, spec, market, metric, band, cluster). NFL spread PRIOR_FBQ457 and SPREAD_BLOWOUT pass Brier+log-loss in both gid and date clusters; PRIOR_SKEW passes Brier both clusters and log-loss gid; NHL MARKET_CONTROL total and SPREAD_BLOWOUT spread pass Brier+log-loss in band35_65 gid cluster (date cluster not significant).
- All formal cells (hist scoring F1/F2, F3 scoring, ROI, tail bust, AS) enter the global BH/Holm multiplicity family; many regimes/bands have small n or low fill counts, so CIs are wide. Heteroscedastic Student-t/skew-t models keep location mu=0 (centered on market line/residual 0) and model variance/tail shape only, not line direction.

## 9. Artifacts
- Script: `fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.py`; Metrics: `fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.json`; Report: `fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction dumps and work caches deleted; no SQLite writes/live/API/secrets/git push.
