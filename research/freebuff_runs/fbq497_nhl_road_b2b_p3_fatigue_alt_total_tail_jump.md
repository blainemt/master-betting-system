# FBQ-497: NHL Road B2B + 3-in-4 Third-Period Collapse — Alt-Total OVER & Favorite -1.5/-2.5 Tail Pricing

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist matched=False (F1=False, F2=False; pass tests=0); F3 taker both-cluster pass=False (arms=0); maker pass=False (arms=0); |Delta_AS| pass=False (n=0)
- **Multiplicity:** tests=638 (with p=638); BH<=0.05=58; Holm<=0.05=0; family BH<=0.05=74
- **F3 coverage:** quote_time_log unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; NHL panel KXNHLTOTAL/KXNHLSPREAD games=118, dates=16; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil taker fee; DNP excluded.
- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical B1_market_close uses real closing total/ML/puck-line lines from games_analysis.pkl; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (rows=9989, dates=10, matched arms=0); raw shadow_quotes.db not touched; read-only SQLite ?mode=ro audit only; no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Inputs: `research/nhl_factors/games_analysis.pkl` (closing totals/ML/puck line + outcomes 2023-24..2025-26), `data/projection_cache/nhl_situ/team_games.pkl` + `data/raw/nhl_box/*.json` (2026-27 season game log, ET slate_date), `fs_nhl_dataset.parquet` (validation), `data/odds_hist.db` (read-only inventory), `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap (train/test seasons disjoint).
- Real-vig audit: {"source": "data/odds_hist.db (read-only URI ?mode=ro)", "note": "Inventory only; no translated_main_fair or synthetic fair==ask rows used.", "tables": ["events", "prop_lines", "ledger", "runs"], "prop_markets": [{"sport": "basketball_nba", "market": "player_points", "rows": 147187, "dmin": "2023-10-24T23:30:00Z", "dmax": "2026-04-12T22:10:00Z"}, {"sport": "basketball_nba", "market": "player_rebounds", "rows": 124261, "dmin": "2023-10-24T23:30:00Z", "dmax": "2026-04-12T22:10:00Z"}, {"sport": "basketball_nba", "market": "player_threes", "rows": 117853, "dmin": "2023-10-24T23:30:00Z", "dmax": "2026-04-12T22:10:00Z"}, {"sport": "basketball_nba", "market": "player_assists", "rows": 91091, "dmin": "2023-10-24T23:30:00Z", "dmax": "2026-04-12T22:10:00Z"}, {"sport": "americanfootball_nfl", "market": "player_reception_yds", "rows": 63984, "dmin": "2023-09-08T00:20:00Z", "dmax": "2026-01-04T21:25:
- B1_market_close anchors: total={"sigma": 2.2139823, "nu": 20.0, "n": 3932, "nll": 8888.80247554, "converged": true}; spread={"nu": 80.0, "n": 3782, "n_filtered": 3782, "nll": 8907.63124127}
- Causal feature groups: core=22, trap=12, en/history=14, creative_t2735u=36 (all strictly pre-tip rolling/schedule/goalie features; historical EN/pull/trail2 unavailable in Dec-2026 box files -> train-median imputed).
- t2735u creative variables: {"feature_groups": {"core": ["road_b2b", "road_backup", "home_rested", "home_pace", "road_pace", "pace_comb", "road_tot_sd", "game_tot_sd", "rest_diff", "road_3in4", "road_games7", "road_b2b_x_backup", "road_b2b_x_home_rested", "road_b2b_x_home_pace", "road_backup_x_home_pace", "home_rested_x_home_pace", "trap3", "trap4_pace", "road_b2b_x_tot_sd", "trap3_x_tot_sd", "road_b2b_x_road_en_ga", "home_rested_x_home_en_gf"], "trap": ["road_b2b", "road_backup", "home_rested", "home_pace", "road_pace", "road_b2b_x_backup", "road_b2b_x_home_rested", "road_b2b_x_home_pace", "road_backup_x_home_pace", "home_rested_x_home_pace", "trap3", "trap4_pace"], "en_history": ["road_en_ga10", "road_pull10", "road_trail2_rate", "road_lead2_rate", "home_en_gf10", "home_lead2_rate", "road_save_pct10", "road_sh_pct10", "road_pp_against10", "home_pp_for10", "road_close_rate10", "road_blowout_rate10", "road_gf10", "home_gf10"], "creative_t2735u": ["road_b2b", "road_backup", "home_rested", "home_pace", "road_pace", "road_b2b_x_backup", "road_b2b_x_home_rested", "road_b2b_x_home_pace", "road_backup_x_home_pace", "home_rested_x_home_pace", "trap3", "trap4_pace", "pace_comb", "road_tot_sd", "game_tot_sd", "rest_diff", "road_3in4", "road_games7", "road_b2b_x_tot_sd", "trap3_x_tot_sd", "road_b2b_x_road_en_ga", "home_rested_x_home_en_gf", "road_en_ga10", "road_pull10", "road_trail2_rate", "road_lead2_rate", "home_en_gf10", "home_lead2_rate", "road_save_pct10", "road_sh_pct10", "road_pp_against10", "home_pp_for10", "road_close_rate10", "road_blowout_rate10", "road_gf10", "home_gf10"]}, "specs": {"CALIB_ONLY": {"features": [], "tail": false, "l2": 2.0}, "ROAD_B2B": {"features": ["road_b2b"], "tail": false, "l2": 2.0}, "B2B_BACKUP_REST": {"features": ["road_b2b", "road_backup", "home_rested", "road_b2b_x_backup", "road_b2b_x_home_rested"], "tail": false, "l2": 2.0}, "B2B_HOME_PACE": {"features": ["road_b2b", "home_pace", "road_b2b_x_home_pace", "home_rested_x_home_pace"], "tail": false, "l2": 2.0}, "PACE_ENVIRONMENT": {"features": ["pace_comb", "game_tot_sd", "road_pace", "home_pace"], "tail": false, "l2": 2.0}, "FATIGUE_TRAP": {"features": ["road_b2b", "road_backup", "home_rested", "home_pace", "road_pace", "road_b2b_x_backup", "road_b2b_x_home_rested", "road_b2b_x_home_pace", "road_backup_x_home_pace", "home_rested_x_home_pace", "trap3", "trap4_pace"], "tail": false, "l2": 3.0}, "FATIGUE_TRAP_TAIL": {"features": ["road_b2b", "road_backup", "home_rested", "home_pace", "road_pace", "road_b2b_x_backup", "road_b2b_x_home_rested", "road_b2b_x_home_pace", "road_backup_x_home_pace", "home_rested_x_home_pace", "trap3", "trap4_pace"], "tail": true, "l2": 3.0}, "CREATIVE_T2735U": {"features": ["road_b2b", "road_backup", "home_rested", "home_pace", "road_pace", "road_b2b_x_backup", "road_b2b_x_home_rested", "road_b2b_x_home_pace", "road_backup_x_home_pace", "home_rested_x_home_pace", "trap3", "trap4_pace", "pace_comb", "road_tot_sd", "game_tot_sd", "rest_diff", "road_3in4", "road_games7", "road_b2b_x_tot_sd", "trap3_x_tot_sd", "road_b2b_x_road_en_ga", "home_rested_x_home_en_gf", "road_en_ga10", "road_pull10", "road_trail2_rate", "road_lead2_rate", "home_en_gf10", "home_lead2_rate", "road_save_pct10", "road_sh_pct10", "road_pp_against10", "home_pp_for10", "road_close_rate10", "road_blowout_rate10", "road_gf10", "home_gf10"], "tail": false, "l2": 5.0}}, "primary_spec": "FATIGUE_TRAP", "note": "Creative variables interact road B2B, backup goalie, rested high-pace home opponent, historical EN-against/pull/trail2 and total dispersion; all pre-tip and fold-scaled."}
- Data limitation: local sources have final scores + empty-net/pull-sec indicators historically, but no period-by-period goal splits or 2026-27 EN/pull data; the 3rd-period/empty-net mechanism is tested via right-tail totals, favorite margin tails and pre-tip schedule/goalie/pace/EN-rolling proxies.

## 2. Historical Road-B2B Descriptive Summary (2023-24..2025-26)
| regime | games | mean_total | P(over6.5) | P(over7.5) | mean_|margin| | P(fav-1.5) | P(fav-2.5) | home_pace | road_en_ga10 |
|---|---|---|---|---|---|---|---|---|---|
| all | 3932 | 6.187 | 44.9390% | 24.8474% | 2.260 | 37.4272% | 25.6750% | 57.78 | 0.1876 |
| road_b2b | 784 | 6.145 | 44.6429% | 24.1071% | 2.270 | 39.3377% | 27.0199% | 57.65 | 0.1817 |
| road_b2b_backup | 524 | 6.181 | 44.6565% | 25.3817% | 2.284 | 38.8889% | 26.5873% | 57.54 | 0.1821 |
| road_b2b_home_rested | 214 | 6.168 | 45.7944% | 21.4953% | 2.093 | 35.0962% | 22.5962% | 57.63 | 0.1935 |
| fatigue_trap | 133 | 6.180 | 44.3609% | 24.8120% | 1.895 | 31.0078% | 16.2791% | 57.59 | 0.2052 |
| fatigue_trap_pace | 39 | 6.641 | 58.9744% | 28.2051% | 1.872 | 25.6410% | 12.8205% | 61.97 | 0.1998 |
| road_b2b_high_pace | 245 | 6.535 | 51.0204% | 28.9796% | 2.429 | 42.1941% | 31.2236% | 62.01 | 0.1700 |

## 3. Historical OOS F1/F2 Summaries (alt rungs vs B1_market_close)
| market | fold | spec | n_train | n_test | base_brier | model_brier | base_ll | model_ll | mean_p_b1 | mean_p_model |
|---|---|---|---|---|---|---|---|---|---|---|
| total | F1 | CALIB_ONLY | 1308 | 1312 | 0.21656 | 0.21677 | 0.62388 | 0.62459 | 0.330 | 0.317 |
| total | F1 | ROAD_B2B | 1308 | 1312 | 0.21656 | 0.21670 | 0.62388 | 0.62439 | 0.330 | 0.316 |
| total | F1 | B2B_BACKUP_REST | 1308 | 1312 | 0.21656 | 0.21706 | 0.62388 | 0.62517 | 0.330 | 0.321 |
| total | F1 | B2B_HOME_PACE | 1308 | 1312 | 0.21656 | 0.21721 | 0.62388 | 0.62581 | 0.330 | 0.306 |
| total | F1 | PACE_ENVIRONMENT | 1308 | 1312 | 0.21656 | 0.21723 | 0.62388 | 0.62598 | 0.330 | 0.307 |
| total | F1 | FATIGUE_TRAP | 1308 | 1312 | 0.21656 | 0.21818 | 0.62388 | 0.62805 | 0.330 | 0.315 |
| total | F1 | FATIGUE_TRAP_TAIL | 1308 | 1312 | 0.21656 | 0.21923 | 0.62388 | 0.63105 | 0.330 | 0.313 |
| total | F1 | CREATIVE_T2735U | 1308 | 1312 | 0.21656 | 0.21905 | 0.62388 | 0.63051 | 0.330 | 0.315 |
| total | F2 | CALIB_ONLY | 2620 | 1312 | 0.21881 | 0.21897 | 0.62821 | 0.62858 | 0.350 | 0.344 |
| total | F2 | ROAD_B2B | 2620 | 1312 | 0.21881 | 0.21900 | 0.62821 | 0.62858 | 0.350 | 0.343 |
| total | F2 | B2B_BACKUP_REST | 2620 | 1312 | 0.21881 | 0.21935 | 0.62821 | 0.62942 | 0.350 | 0.347 |
| total | F2 | B2B_HOME_PACE | 2620 | 1312 | 0.21881 | 0.21904 | 0.62821 | 0.62864 | 0.350 | 0.345 |
| total | F2 | PACE_ENVIRONMENT | 2620 | 1312 | 0.21881 | 0.21845 | 0.62821 | 0.62744 | 0.350 | 0.351 |
| total | F2 | FATIGUE_TRAP | 2620 | 1312 | 0.21881 | 0.21909 | 0.62821 | 0.62879 | 0.350 | 0.354 |
| total | F2 | FATIGUE_TRAP_TAIL | 2620 | 1312 | 0.21881 | 0.21942 | 0.62821 | 0.62964 | 0.350 | 0.357 |
| total | F2 | CREATIVE_T2735U | 2620 | 1312 | 0.21881 | 0.22098 | 0.62821 | 0.63307 | 0.350 | 0.344 |
| spread | F1 | CALIB_ONLY | 1263 | 1261 | 0.21492 | 0.21546 | 0.61997 | 0.62107 | 0.322 | 0.352 |
| spread | F1 | ROAD_B2B | 1263 | 1261 | 0.21492 | 0.21536 | 0.61997 | 0.62091 | 0.322 | 0.353 |
| spread | F1 | B2B_BACKUP_REST | 1263 | 1261 | 0.21492 | 0.21597 | 0.61997 | 0.62223 | 0.322 | 0.351 |
| spread | F1 | B2B_HOME_PACE | 1263 | 1261 | 0.21492 | 0.21544 | 0.61997 | 0.62106 | 0.322 | 0.354 |
| spread | F1 | PACE_ENVIRONMENT | 1263 | 1261 | 0.21492 | 0.21516 | 0.61997 | 0.62037 | 0.322 | 0.356 |
| spread | F1 | FATIGUE_TRAP | 1263 | 1261 | 0.21492 | 0.21611 | 0.61997 | 0.62259 | 0.322 | 0.354 |
| spread | F1 | FATIGUE_TRAP_TAIL | 1263 | 1261 | 0.21492 | 0.21721 | 0.61997 | 0.62642 | 0.322 | 0.352 |
| spread | F1 | CREATIVE_T2735U | 1263 | 1261 | 0.21492 | 0.21736 | 0.61997 | 0.62513 | 0.322 | 0.362 |
| spread | F2 | CALIB_ONLY | 2524 | 1258 | 0.19562 | 0.19793 | 0.57831 | 0.58369 | 0.305 | 0.334 |
| spread | F2 | ROAD_B2B | 2524 | 1258 | 0.19562 | 0.19815 | 0.57831 | 0.58415 | 0.305 | 0.334 |
| spread | F2 | B2B_BACKUP_REST | 2524 | 1258 | 0.19562 | 0.19844 | 0.57831 | 0.58475 | 0.305 | 0.333 |
| spread | F2 | B2B_HOME_PACE | 2524 | 1258 | 0.19562 | 0.19865 | 0.57831 | 0.58527 | 0.305 | 0.336 |
| spread | F2 | PACE_ENVIRONMENT | 2524 | 1258 | 0.19562 | 0.19812 | 0.57831 | 0.58405 | 0.305 | 0.339 |
| spread | F2 | FATIGUE_TRAP | 2524 | 1258 | 0.19562 | 0.19893 | 0.57831 | 0.58585 | 0.305 | 0.337 |
| spread | F2 | FATIGUE_TRAP_TAIL | 2524 | 1258 | 0.19562 | 0.19911 | 0.57831 | 0.58625 | 0.305 | 0.337 |
| spread | F2 | CREATIVE_T2735U | 2524 | 1258 | 0.19562 | 0.20045 | 0.57831 | 0.58921 | 0.305 | 0.339 |
- Matched F1&F2 hist cells passing vs B1_market_close (BH q<=0.05): 0; both metrics=0; both clusters=0
- Significant improving hist tests (any cell, BH q<=0.05, CI upper<0): 0

## 4. F3 Dec-2026 Real Kalshi Panel (ET slate_date, real asks)
- Coverage by series: {"KXNHLTOTAL": {"settled_rows": 1043, "tickers": 1043, "games": 118, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-22", "results_jsonl_settled_tickers": 0}, "KXNHLSPREAD": {"settled_rows": 472, "tickers": 472, "games": 118, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-22", "results_jsonl_settled_tickers": 0}, "KXNHLGAME": {"settled_rows": 236, "tickers": 236, "games": 118, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-22", "results_jsonl_settled_tickers": 0}}
- Mapping: {"n_gks": 118, "n_mapped": 118, "n_unmapped": 0, "date_offsets": {"0": 118}, "fav_source": {"moneyline": 118}, "main_total_missing": 0, "fav_missing": 0, "p_fav_pl15_missing": 0}
- Legs: {"n_total_core": 236, "n_total_ge65": 472, "n_spread_core": 236, "n_combined_core": 472, "games": 118, "dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-22", "core_totals_by_line": {"6.5": 118, "7.5": 118}, "spread_by_line": {"1.5": 118, "2.5": 118}, "outcome_yes_rate_total_core": 0.38135593, "outcome_yes_rate_spread_core": 0.36016949, "dnp_excluded": 0, "note": "All mapped F3 games are finalized box games; no DNP legs for game total/spread markets."}
| market | spec | legs | games | dates | ask | mid | p_b1 | p_model | yes_rate | ask_brier | model_brier | ask_ll | model_ll |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| total | CALIB_ONLY | 472 | 118 | 16 | 0.260 | 0.255 | 0.248 | 0.249 | 0.263 | 0.17211 | 0.17364 | 0.52153 | 0.52657 |
| total | FATIGUE_TRAP | 472 | 118 | 16 | 0.260 | 0.255 | 0.248 | 0.258 | 0.263 | 0.17211 | 0.17509 | 0.52153 | 0.52980 |
| spread | CALIB_ONLY | 236 | 118 | 16 | 0.333 | 0.328 | 0.321 | 0.341 | 0.360 | 0.22216 | 0.22197 | 0.63570 | 0.63525 |
| spread | FATIGUE_TRAP | 236 | 118 | 16 | 0.333 | 0.328 | 0.321 | 0.333 | 0.360 | 0.22216 | 0.22288 | 0.63570 | 0.63761 |

## 5. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee; spread<=0.05)
| arm | n | games | dates | avg_price | hit | ROI | CI_gid | CI_date | q_BH_gid |
|---|---|---|---|---|---|---|---|---|---|
| road_b2b_backup|spread_core|yes | 42 | 21 | 10 | 0.350 | 0.500 | 34.9614% | [-16.0877%, 85.1880%] | [-6.9255%, 81.2901%] | 0.4466 |
| road_b2b|spread_core|yes | 50 | 25 | 10 | 0.351 | 0.460 | 24.0561% | [-22.9510%, 71.1125%] | [-10.8198%, 55.1914%] | 0.5571 |
| road_b2b_backup|combined_core|yes | 84 | 21 | 10 | 0.367 | 0.452 | 17.0311% | [-21.0260%, 55.9518%] | [-5.3718%, 49.0957%] | 0.5933 |
| road_b2b|combined_core|yes | 100 | 25 | 10 | 0.368 | 0.450 | 16.0093% | [-18.5447%, 50.6151%] | [-5.5828%, 38.7586%] | 0.5810 |
| road_b2b|tot_ge65|yes | 100 | 25 | 10 | 0.268 | 0.310 | 8.9248% | [-35.8604%, 59.4101%] | [-24.8419%, 40.1321%] | 0.8045 |
| road_b2b|tot_core|yes | 50 | 25 | 10 | 0.385 | 0.440 | 8.6420% | [-33.4374%, 53.6937%] | [-19.4574%, 36.3652%] | 0.7954 |
| all|spread_core|yes | 236 | 118 | 16 | 0.333 | 0.360 | 2.0898% | [-19.7624%, 25.5189%] | [-23.6180%, 27.6531%] | 0.9169 |
| road_b2b_backup|tot_core|yes | 42 | 21 | 10 | 0.383 | 0.405 | 0.5322% | [-41.5640%, 43.5815%] | [-26.4342%, 31.8690%] | 0.9701 |
| all|combined_core|yes | 472 | 118 | 16 | 0.354 | 0.371 | -0.9901% | [-16.8523%, 15.7577%] | [-17.0307%, 14.3319%] | 0.9361 |
| road_b2b_backup|tot_ge65|yes | 84 | 21 | 10 | 0.265 | 0.274 | -3.0354% | [-48.8752%, 48.8895%] | [-31.3728%, 26.7196%] | 0.9169 |
| all|tot_core|yes | 236 | 118 | 16 | 0.376 | 0.381 | -3.7330% | [-23.7109%, 15.2424%] | [-16.3327%, 12.5129%] | 0.7980 |
| all|tot_ge65|no | 472 | 118 | 16 | 0.751 | 0.737 | -3.9099% | [-12.2088%, 3.6628%] | [-10.2033%, 1.2403%] | 0.5651 |
| road_b2b_backup|tot_ge65|no | 84 | 21 | 10 | 0.745 | 0.726 | -4.7173% | [-23.9653%, 12.8881%] | [-15.2728%, 5.4169%] | 0.7372 |
| all|tot_ge65|yes | 472 | 118 | 16 | 0.260 | 0.263 | -5.0827% | [-26.7066%, 17.6120%] | [-20.6568%, 13.6517%] | 0.7640 |
| all|tot_core|no | 236 | 118 | 16 | 0.634 | 0.619 | -5.4404% | [-17.1099%, 6.2040%] | [-15.1084%, 2.4912%] | 0.5718 |
| road_b2b|combined_core|edge | 38 | 22 | 10 | 0.488 | 0.474 | -6.7358% | [-43.0240%, 27.1440%] | [-52.3242%, 27.3314%] | 0.7640 |
| all|combined_core|no | 472 | 118 | 16 | 0.656 | 0.629 | -6.9024% | [-15.7327%, 1.6507%] | [-14.9940%, 2.5936%] | 0.3831 |
| road_b2b_backup|tot_core|no | 42 | 21 | 10 | 0.628 | 0.595 | -8.0882% | [-36.4759%, 19.6290%] | [-26.7877%, 8.1948%] | 0.6925 |
| all|spread_core|no | 236 | 118 | 16 | 0.678 | 0.640 | -8.2736% | [-20.1813%, 2.9815%] | [-20.5863%, 5.1213%] | 0.3924 |
| road_b2b|tot_ge65|no | 100 | 25 | 10 | 0.743 | 0.690 | -9.1866% | [-27.5468%, 7.4413%] | [-20.9261%, 2.8946%] | 0.5332 |
| road_b2b|tot_ge65|edge | 32 | 19 | 9 | 0.671 | 0.625 | -9.2147% | [-42.3578%, 18.2935%] | [-42.5623%, 22.7705%] | 0.6925 |
| all|tot_ge65|edge | 135 | 101 | 16 | 0.517 | 0.474 | -11.2590% | [-27.6975%, 4.1032%] | [-28.9414%, 10.3451%] | 0.4078 |
| road_b2b|tot_core|no | 50 | 25 | 10 | 0.625 | 0.560 | -13.2052% | [-40.8284%, 11.7323%] | [-29.4505%, 3.7222%] | 0.5534 |
| all|spread_core|edge | 31 | 26 | 14 | 0.437 | 0.387 | -15.3738% | [-54.6547%, 25.2648%] | [-55.4968%, 15.0767%] | 0.6391 |
| road_b2b|combined_core|no | 100 | 25 | 10 | 0.642 | 0.550 | -16.9811% | [-37.7699%, 2.4714%] | [-31.0821%, -4.4580%] | 0.3436 |
| all|combined_core|edge | 126 | 92 | 16 | 0.401 | 0.349 | -17.0906% | [-37.0611%, 2.8477%] | [-36.0467%, 3.8947%] | 0.3436 |
| road_b2b_backup|combined_core|no | 84 | 21 | 10 | 0.644 | 0.548 | -17.5184% | [-39.0359%, 4.9363%] | [-37.1244%, -3.4592%] | 0.3782 |
| all|tot_core|edge | 95 | 80 | 16 | 0.389 | 0.337 | -17.7166% | [-40.6769%, 5.3774%] | [-41.2894%, 15.2502%] | 0.3831 |
| road_b2b|spread_core|no | 50 | 25 | 10 | 0.660 | 0.540 | -20.5649% | [-46.1582%, 6.3498%] | [-39.5644%, -2.5201%] | 0.3924 |
| road_b2b_backup|combined_core|edge | 32 | 19 | 10 | 0.493 | 0.406 | -20.7800% | [-58.5971%, 12.6142%] | [-65.2101%, 16.7895%] | 0.4473 |
- F3 taker pass arms (both clusters, BH q<=0.05): []

## 6. Maker Fill-Conditional Sim & Frozen Verification
- shadow_sim: rows=9989, dates=10, series={"KXNCAAMBTOTAL": 1758, "KXNCAAMBSPREAD": 1743, "KXNBAREB": 1693, "KXNBAPTS": 1480, "KXNBA3PT": 1383, "KXNBAAST": 980, "KXNHLPTS": 564, "KXNCAAMBGAME": 388}
- Generic shadow cell (context only): {"limit_col": "L_bid", "fill_col": "fill_bid", "n": 9989, "n_fill": 1260, "fill_rate": 0.12613875, "y_all": 0.50565622, "y_fill": 0.52698413, "adverse_vs_all": 0.02132791, "roi_fill_ceil": -0.00973857, "roi_uncond_ceil": -0.00245486, "ci_gid": [-0.06375191, 0.04128848], "ci_date": [-0.04810568, 0.03154948], "p_pos_gid": 0.64567716, "p_pos_date": 0.70514743}
- Arm overlap: matched arms=0, total matched rows=0 (NHL total/spread series absent from shadow cache -> no maker ROI claim).
- Frozen evaluator: variant=F3_NHL_CORE_TOTAL_SPREAD_FATIGUE_TRAP, rows=472, metrics={"n": 472, "brier": 0.22448318, "brier_model": 0.22448318, "brier_market": 0.22200233, "brier_skill_vs_market": -0.01117486, "log_loss": 0.64086719, "ece_10bin": 0.05466797, "roi_pre_fee": 0.04652029, "roi_post_fee": -0.00331401, "hit_rate": 0.37076271, "p_value_roi_post_fee_le0": 0.52123938}
- Blind recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 472, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 472, "claimed": 472.0, "units": "count", "recomputed": 472, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.22448318, "claimed": 0.22448318, "units": "fraction", "recomputed": 0.22448318, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.64086719, "claimed": 0.64086719, "units": "fraction", "recomputed": 0.64086719, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.00331401, "claimed": -0.00331401, "units": "fraction", "recomputed": -0.00331401, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 472, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.37076271, "hit_rate_wilson

## 7. Verdict, Mechanism & Limitations
- **NO EDGE**: No matched F1&F2 Brier/logloss cell beat B1_market_close with clustered CI upper<0 and BH q<=0.05 (hist pass tests=0, matched cells=0); F3 real-ask taker arms did not pass both clusters with ROI CI>0 and BH q<=0.05 (taker both-cluster pass arms=[]; best arm=road_b2b_backup|spread_core|yes ROI=0.3496143958868894); maker overlap zero for NHL total/spread shadow rows; |Delta_AS| reduction not available.
- Next hypothesis: Test period-level (P3) goals and empty-net events directly with a local NHL PBP/period table and 2026-27 EN/pull tracking, and test the same road-B2B x backup-goalie x rested-high-pace-home interaction on live 2H/P3 derivative markets where the third-period mechanism is observable.
- Limitations: ["No period-by-period scoring or 2026-27 empty-net/pull-sec rows locally: third-period surge is inferred from final totals/margins and pre-tip schedule/goalie/pace + historical EN rolling proxies; EN features are train-median imputed in F3.", "Historical alt-line closing probabilities are not quoted directly; B1_market_close is a Student-t market-anchor distribution matching real closing total/over and ML/puck-line probabilities, calibrated on train seasons only.", "games_analysis close_pl_fav_home disagrees with ML favorite on ~2.5% of historical games; those rows are excluded from spread tests rather than mis-specified.", "shadow_sim.parquet has zero KXNHLTOTAL/KXNHLSPREAD rows, so fill-conditional maker ROI and |Delta_AS| cannot be tested for this study's F3 markets.", "F3 NHL total/spread outcomes come from official box JSONs (results.jsonl has no settled KXNHLTOTAL/KXNHLSPREAD tickers); mapping validated on ET slate_date + team pair and box score agreement."]
- Artifacts: script `research/freebuff_runs/fbq497_nhl_road_b2b_p3_fatigue_alt_total_tail_jump.py`, JSON `research/freebuff_runs/fbq497_nhl_road_b2b_p3_fatigue_alt_total_tail_jump.json`, MD `research/freebuff_runs/fbq497_nhl_road_b2b_p3_fatigue_alt_total_tail_jump.md`; temp prediction dumps deleted; no SQLite writes/live wiring/API/secrets/bets/git push.