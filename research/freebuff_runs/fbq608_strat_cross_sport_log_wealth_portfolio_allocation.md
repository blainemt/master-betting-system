# FBQ-608: Cross-Sport Bankroll Growth Engine — Joint Multi-Sport Fractional-Kelly & Exposure-Cap Optimization Under Empirical Slate Correlation

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Dual-baseline OOS gate:** F1 vs B1_market_close=False, F2=False (0/48 hist score tests BH-pass); historical Kalshi mid available=False -> strict both-baseline F1&F2=False; F3 Kalshi-mid score pass=False (0); F3 taker ROI both-cluster 15d=False (0); maker=False; |Delta_AS|=False (n=0).
- **Multiplicity:** formal tests=426 (with p=426); BH<=0.05=107; Holm<=0.05=0; dir-pass BH=16; families={'hist_score_NBA': 16, 'hist_score_NFL': 16, 'hist_score_NHL': 16, 'f3_roi_NBA': 12, 'f3_gap_NBA': 6, 'f3_cliff_NBA': 8, 'f3_roi_NFL': 12, 'f3_gap_NFL': 6, 'f3_cliff_NFL': 8, 'f3_roi_NHL': 6, 'f3_cliff_NHL': 4, 'f3_roi_NCAAB': 12, 'f3_gap_NCAAB': 6, 'f3_cliff_NCAAB': 8, 'f3_roi_ALL': 12, 'f3_gap_ALL': 6, 'f3_cliff_ALL': 8, 'f3_score_mid_NBA': 32, 'f3_score_mid_NFL': 32, 'f3_score_mid_NHL': 16, 'f3_score_mid_NCAAB': 32, 'f3_score_mid_ALL': 32, 'f3_arm_roi': 10, 'f3_growth': 26, 'f3_policy_roi': 2, 'f3_maker': 76, 'as_reduction': 6}
- **F3 coverage:** quote_time_log legs=65,606, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,802, settled dates=23; panel legs=46,551 over 33 ET dates; ET slate_date joins, Nov 28-29 excluded, DNP excluded, spread<=0.05, exact ceil taker fees.
- **Guardrails:** zero translated_main_fair / synthetic `fair == ask` ROI rows; real-vig `consensus_main`/`book_*` for F1/F2 and real Kalshi asks for F3; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic, shadow dates<15); read-only SQLite/derived only; no live wiring/API/secrets/bets/git push.

## 1. Data, Fixed Split, Coverage & Audits
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = full 15+ ET `slate_date` Dec-2026 real Kalshi asks (quote_time_log NBA/NHL/NCAAB + derived NFL Kalshi ladder weeks 8-13). Zero gid overlap enforced; Nov 28-29 excluded.
- Real-vig audits (zero translated_main_fair): {"NBA": {"sport": "NBA", "rows_consensus_main": 147886, "fair_eq_ask_rate": 0.0, "translated_main_fair_used": 0, "lines_joined_both_sides": 73146, "no_side_match_rate": 1.0, "sides_rows": 145610, "band80_95_rows": 33}, "NFL": {"sport": "NFL", "rows_source_book_2023_2025": 41038, "fair_eq_ask_rate": 0.0, "translated_main_fair_used": 0, "lines": 40781, "sides_rows": 78214, "band80_95_rows": 1}, "NHL": {"sport": "NHL", "rows_player_points_3seasons": 5331, "fair_eq_ask_rate": 0.0, "translated_main_fair_used": 0, "y_vs_actual_match": 1.0, "lines": 5277, "sides_rows": 10105, "band80_95_rows": 93}, "NCAAB": {"sport": "NCAAB", "rows_book_game_contract": 68286, "translated_main_fair_banned_rows": 0, "fair_eq_ask_rate": 0.0, "served_f_p_model_coverage": 1.0, "f_p_market_equals_fair": 1.0, "sides_rows": 66979, "band80_95_rows": 2762}}
- Historical Kalshi-mid availability audit: {"available": false, "odds_hist_kalshi_rows": 0, "shadow_sim_date_min": "2026-12-08", "shadow_sim_date_max": "2026-12-21", "shadow_sim_dates": 10, "notes": ["A historical Kalshi mid baseline for F1/F2 (2023-24..2025-26) requires settled Kalshi bid/ask history covering those seasons. odds_hist.db holds only US sportsbook prices (no Kalshi book) and the only Kalshi quote cache (shadow_sim.parquet) starts in Dec-2026, so historical Kalshi mid is unavailable for F1/F2."], "odds_hist_books": ["barstool", "betmgm", "betonlineag", "betrivers", "bovada", "draftkings", "fanatics", "fanduel", "mybookieag", "pointsbetus", "unibet_us", "williamhill_us", "wynnbet"]}
- F3 DNP audit: {"nba": {"box_2026_files": 453, "box_dates": 62, "box_player_games": 9943, "dnp_name_dates": 1903, "date_min": "2026-10-20", "date_max": "2026-12-23", "quote_player_rows_before_dnp": 26552, "quote_player_rows_kept_played": 26548, "dnp_or_unmatched_excluded": 4}, "nhl": {"nhl_box_files": 482, "nhl_box_dates": 66, "nhl_player_games": 17280, "date_min": "2026-10-16", "date_max": "2026-12-22", "quote_player_rows_before_dnp": 4232, "quote_player_rows_kept_played": 4090, "dnp_or_unmatched_excluded": 142}}
- F3 NFL ladder audit: {"ladder_rows_raw": 794275, "pre_tip_rows": 23748, "valid_spread_rows": 18892, "graded_before_dnp": 19636, "dnp_or_unmatched_excluded": 744, "n_tickers": 18892, "n_events": 76, "n_weeks": [8, 9, 10, 11, 12, 13], "et_dates": 19, "date_min": "2026-10-29", "date_max": "2026-12-07", "markets": {"PROP:player_pass_yds": 1266, "PROP:player_reception_yds": 8644, "PROP:player_receptions": 5343, "PROP:player_rush_yds": 3639}}
- t2735u creative variables WF-tested: {"NBA": ["t2735u_form_line_gap (f_mean - line)", "t2735u_form_z_line ((f_mean-line)/(f_sd+0.5))", "t2735u_usage_snap_gap (f_ewm5_usage - f_snap)", "t2735u_b2b_rest (f_b2b * rest<=1)", "t2735u_prior_miss_x_form (f_prior_miss * (f_mean-line))"], "NFL": ["t2735u_snap_gap (snap_pct_ewm5 - th_nfl_snap_mean10)", "t2735u_role_tgt_car (targets_ewm5 - carries_ewm5)", "t2735u_dud_x_snap (th_nfl_rec_dud50_12 * th_nfl_snap_mean10)", "t2735u_phys_trench_run (phys_nfl_phys_trench_run_mismatch)", "t2735u_role_flip10 (ta_nfl_role_flip_rate10)", "t2735u_pbp_tshare_ma5_prior / ays_ma5_prior / snap_ma5_prior / route_ma5_prior (nflverse fs_nfl_dataset 2020-2026, strict shift(1) rolling)", "t2735u_pbp_tshare_trend (ma5_prior - ma10_prior)"], "NHL": ["t2735u_toi_gap3 (toi_prior - toi_prior3)", "t2735u_ppshare_gap3 (pp_share_prior - pp_share_prior3)", "t2735u_rate_accel (point_rate60_prior - point_rate60_prior3)", "t2735u_b2b_toi (b2b * toi_prior)", "t2735u_pp_share_x_toi (pp_share_prior * toi_prior)"], "NCAAB": ["t2735u_implied_gap (f_implied - f_p_market)", "t2735u_tempo_gap (f_pred_tempo - f_pace)", "t2735u_b2b_rest (f_b2b * rest<=1)", "t2735u_close_ml_tot (f_close_ml/(f_close_tot+1))", "t2735u_abs_spread_tot (f_abs_spread/(f_close_tot+1))"], "F3_ex_ante": ["t2735u_line_gap (rolling mean_stat10/points_mean10/mean10 - line)", "t2735u_form_z ((line - rolling mean)/(rolling sd + 0.5))", "t2735u_rest_days / t2735u_b2b from ET box-score prior-game dates (UTC->America/New_York slate_date, strictly prior games only)"]}

## 2. Historical OOS F1/F2 (vs B1_market_close = real-vig devigged close)
| sport | fold | model | status | n_train | n_test | n_feat | hit | mkt_brier | model_brier | mkt_ll | model_ll |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | ResidLogit_base | ok | 24582 | 49816 | 9 | 0.499 | 0.2450 | 0.2449 | 0.6830 | 0.6829 |
| NBA | F1 | ResidLogit_creative | ok | 24582 | 49816 | 19 | 0.499 | 0.2450 | 0.2451 | 0.6830 | 0.6831 |
| NBA | F2 | ResidLogit_base | ok | 49598 | 46834 | 9 | 0.499 | 0.2456 | 0.2453 | 0.6842 | 0.6835 |
| NBA | F2 | ResidLogit_creative | ok | 49598 | 46834 | 19 | 0.499 | 0.2456 | 0.2452 | 0.6842 | 0.6835 |
| NFL | F1 | ResidLogit_base | ok | 12629 | 25713 | 14 | 0.488 | 0.2435 | 0.2437 | 0.6799 | 0.6802 |
| NFL | F1 | ResidLogit_creative | ok | 12629 | 25713 | 29 | 0.488 | 0.2435 | 0.2437 | 0.6799 | 0.6801 |
| NFL | F2 | ResidLogit_base | ok | 26197 | 29029 | 14 | 0.499 | 0.2479 | 0.2480 | 0.6889 | 0.6891 |
| NFL | F2 | ResidLogit_creative | ok | 26197 | 29029 | 29 | 0.499 | 0.2479 | 0.2483 | 0.6889 | 0.6897 |
| NHL | F1 | ResidLogit_base | ok | 2228 | 2981 | 11 | 0.498 | 0.2427 | 0.2442 | 0.6781 | 0.6814 |
| NHL | F1 | ResidLogit_creative | ok | 2228 | 2981 | 28 | 0.498 | 0.2427 | 0.2456 | 0.6781 | 0.6845 |
| NHL | F2 | ResidLogit_base | ok | 3725 | 3101 | 11 | 0.500 | 0.2393 | 0.2405 | 0.6714 | 0.6737 |
| NHL | F2 | ResidLogit_creative | ok | 3725 | 3101 | 28 | 0.500 | 0.2393 | 0.2414 | 0.6714 | 0.6756 |
| NCAAB | F1 | ResidLogit_base | skipped_insufficient_train_or_test | 0 | 33693 | None | NA | NA | NA | NA | NA |
| NCAAB | F1 | ResidLogit_creative | skipped_insufficient_train_or_test | 0 | 33693 | None | NA | NA | NA | NA | NA |
| NCAAB | F2 | ResidLogit_base | skipped_insufficient_train_or_test | 0 | 33286 | None | NA | NA | NA | NA | NA |
| NCAAB | F2 | ResidLogit_creative | skipped_insufficient_train_or_test | 0 | 33286 | None | NA | NA | NA | NA | NA |

### Historical OOS pass specs vs B1_market_close (clustered CI, BH q<=0.05)
- No historical OOS score test passed vs B1_market_close after BH control.
Top near-pass historical score tests (lowest q_BH):
| sport | fold | model | metric | band | cluster | n | delta | CI95 | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| NBA | F2 | ResidLogit_creative | brier | all | date | 46834 | -0.000345 | [-0.000641, -0.000054] | 0.0655 |
| NBA | F2 | ResidLogit_base | brier | all | gid | 46834 | -0.000302 | [-0.000563, -0.000048] | 0.0831 |
| NBA | F2 | ResidLogit_creative | logloss | all | date | 46834 | -0.000700 | [-0.001272, -0.000084] | 0.0852 |
| NBA | F2 | ResidLogit_creative | brier | all | gid | 46834 | -0.000345 | [-0.000628, -0.000054] | 0.0879 |
| NBA | F2 | ResidLogit_base | brier | all | date | 46834 | -0.000302 | [-0.000583, -0.000035] | 0.0924 |
| NBA | F2 | ResidLogit_base | logloss | all | gid | 46834 | -0.000623 | [-0.001184, -0.000069] | 0.0924 |
| NBA | F2 | ResidLogit_base | logloss | all | date | 46834 | -0.000623 | [-0.001128, -0.000064] | 0.1000 |
| NBA | F2 | ResidLogit_creative | logloss | all | gid | 46834 | -0.000700 | [-0.001301, -0.000081] | 0.1096 |
| NHL | F1 | ResidLogit_creative | brier | all | gid | 2981 | 0.002973 | [0.000089, 0.005833] | 0.1286 |
| NHL | F1 | ResidLogit_creative | brier | all | date | 2981 | 0.002973 | [0.000053, 0.005999] | 0.1327 |
| NHL | F1 | ResidLogit_creative | logloss | all | date | 2981 | 0.006330 | [0.000067, 0.012660] | 0.1327 |
| NHL | F1 | ResidLogit_creative | logloss | all | gid | 2981 | 0.006330 | [-0.000149, 0.012558] | 0.1573 |

## 3. Empirical Slate Correlation (cross-game & cross-sport covariance)
- **Pre-F3 (F1/F2-era book panels)** used for the correlation haircut: {"n_legs": 152530, "n_dates": 584, "n_games": 13466, "by_sport": {"NBA": 73146, "NCAAB": 33326, "NFL": 40781, "NHL": 5277}, "kappa_leg": 2.13213229, "kappa_leg_centered": 2.13213229, "rho_eff_leg": 0.00435132, "rho_eff_leg_centered": 0.00435132, "rho_within_by_sport": {"NBA": -0.407585, "NCAAB": -0.055166, "NFL": -0.137231}, "rho_within_pooled": -0.19999417, "rho_cross_pooled": 0.05896105, "cross_sport_corr": {"NBA|NCAAB": -0.060752, "NBA|NFL": -0.153458, "NBA|NHL": 0.058155, "NCAAB|NFL": 0.010052, "NCAAB|NHL": 0.28861, "NFL|NHL": 0.211159}, "rho_bar": -0.05, "n_eff_at_20": 20.0, "mean_legs_per_date": 261.18150685}
- **F3 Dec-2026 realized check (descriptive, not used for sizing):** {"n_legs": 46554, "n_dates": 33, "kappa_leg": 4.53851306, "rho_eff_leg": 0.00251007, "rho_within_by_sport": {"NBA": -0.175135, "NCAAB": -0.046307, "NFL": -0.171924, "NHL": -0.252584}, "rho_within_pooled": -0.16148771, "rho_cross_pooled": -0.3271281, "rho_bar": -0.05}
- The correlation haircut divides each leg's fractional-Kelly stake by `1 + (n_act - 1) * rho_bar` where `n_act` is the number of simultaneously active legs on that ET slate; this is the joint multi-sport exposure control.

## 4. Bankroll Growth Engine: $10 -> $1k -> $1M Discrete-Dollar Compounding
- Grid: 960 policy cells (cap_bet x cap_slate x kelly_fraction x mix x correlation-haircut x max-legs), exact integer-contract settlement with Kalshi ceil taker fees, bankroll start $10, chronological ET-date order.
- Grid objective (in-sample frontier, descriptive): {"path": "[ 10.     8.38  11.3   12.12  15.02  20.94  30.32  29.17  37.51  45.89\n  65.92  62.43  64.79  68.93  83.44  40.3   29.38  51.42  55.55  53.09\n  53.37  45.82  32.59  36.18  44.81  39.89  50.23  70.15  78.76  87.84\n  55.27  76.26 112.61 140.63]", "terminal": 140.63, "max_path": 140.63, "min_path": 8.38, "log_w": 2.64354723, "per_date_g": 0.08010749, "max_dd": 0.6478907, "n_bets": 330, "reach_1k": false, "reach_1m": false, "ruin": false, "stalled": false, "rec": null, "id": "K_lam1.0_cb0.25_cs1.0_singles_hc0_ml10"}
- Grid worst cell: {"path": "[10.   10.13 10.57 11.2  11.8  12.6  15.8  12.68 13.38 11.82 13.02 14.62\n 15.32 16.37 19.66 15.04 15.66 17.9  18.74  1.39  1.54  1.68  1.77  0.15\n  0.15  0.15  0.15  0.15  0.15  0.15  0.15  0.15  0.15  0.15]", "terminal": 0.15, "max_path": 19.66, "min_path": 0.15, "log_w": -4.19970508, "per_date_g": -0.12726379, "max_dd": 0.9923703, "n_bets": 23, "reach_1k": false, "reach_1m": false, "ruin": true, "stalled": false, "rec": null, "id": "K_lam1.0_cb1.0_cs1.0_rollover_hc0_ml10"}

### Pre-specified candidate policies (formal cells; B=2000 ET-date clustered bootstrap)
| policy | role | logW_T | W_T($) | per-date g | maxDD | n_bets | reach $1k | reach $1M | ruin | logW CI95 | P(reach1k) | P(reach1M) | P(ruin) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C01_K_lam0.25_cb0.1_cs0.5_singles_hc0_ml40 | candidate | 0.0825 | 10.86 | 0.00250 | 0.000 | 1 | False | False | False | [0.0000, 0.2005] | 0.0000 | 0.0000 | 0.0000 |
| C02_K_lam0.25_cb0.1_cs0.5_singles_hc1_ml40 | candidate | 0.0000 | 10.00 | 0.00000 | 0.000 | 0 | False | False | False | [-29.9336, 4.5761] | 0.0195 | 0.0000 | 0.0820 |
| C03_K_lam0.25_cb0.1_cs0.5_rollover_hc0_ml40 | candidate | -0.0899 | 9.14 | -0.00272 | 0.211 | 24 | False | False | False | [-0.5142, 0.2807] | 0.0000 | 0.0000 | 0.0000 |
| C04_K_lam0.25_cb0.1_cs0.5_rollover_hc1_ml40 | candidate | 0.0000 | 10.00 | 0.00000 | 0.000 | 0 | False | False | False | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 |
| C05_K_lam0.25_cb0.1_cs0.5_mixed_hc0_ml40 | candidate | -0.0899 | 9.14 | -0.00272 | 0.211 | 24 | False | False | False | [-0.5142, 0.2807] | 0.0000 | 0.0000 | 0.0000 |
| C06_K_lam0.25_cb0.1_cs0.5_mixed_hc1_ml40 | candidate | 0.0000 | 10.00 | 0.00000 | 0.000 | 0 | False | False | False | [-29.9336, 4.5761] | 0.0195 | 0.0000 | 0.0820 |
| C07_K_lam0.25_cb0.02_cs0.5_singles_hc0_ml40 | candidate | -0.1301 | 8.78 | -0.00394 | 0.183 | 44 | False | False | False | [-0.3769, 0.0248] | 0.0000 | 0.0000 | 0.0000 |
| C08_K_lam0.25_cb0.25_cs0.5_singles_hc0_ml40 | candidate | 0.0686 | 10.71 | 0.00208 | 0.014 | 2 | False | False | False | [-0.0408, 0.2005] | 0.0000 | 0.0000 | 0.0000 |
| C09_K_lam0.25_cb0.1_cs0.1_singles_hc0_ml40 | candidate | 0.0000 | 10.00 | 0.00000 | 0.000 | 0 | False | False | False | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 |
| C10_K_lam1.0_cb0.1_cs0.5_singles_hc0_ml40 | candidate | 0.0276 | 10.28 | 0.00084 | 0.103 | 27 | False | False | False | [-0.2231, 0.1664] | 0.0000 | 0.0000 | 0.0000 |
| C11_K_lam0.25_cb0.1_cs1.0_singles_hc0_ml100000 | candidate | 0.1337 | 11.43 | 0.00405 | 0.034 | 9 | False | False | False | [-0.0367, 0.6376] | 0.0000 | 0.0000 | 0.0000 |
| B_FLAT_MKT_2PCT | baseline | 0.1363 | 11.46 | 0.00413 | 0.090 | 21 | False | False | False | [-0.2549, 0.6065] | 0.0000 | 0.0000 | 0.0000 |
| B_KELLY_MKT_MID | baseline | 0.0000 | 10.00 | 0.00000 | 0.000 | 0 | False | False | False | [0.0000, 0.0000] | 0.0000 | 0.0000 | 0.0000 |
| B_FULLKELLY_UNCAPPED | baseline | 0.2859 | 13.31 | 0.00866 | 0.043 | 18 | False | False | False | [-0.0243, 0.8003] | 0.0000 | 0.0000 | 0.0000 |
| B_FLAT_MKT_2PCT_MODELFRAME | baseline | -0.0020 | 9.98 | -0.00006 | 0.154 | 18 | False | False | False | [-0.2459, 0.3710] | 0.0000 | 0.0000 | 0.0000 |

### Growth contrasts vs blind-market baseline (paired date bootstrap, BH across cells)
| policy | contrast | delta logW | CI95 | p | q_BH | pass |
|---|---|---|---|---|---|---|
| C01_K_lam0.25_cb0.1_cs0.5_singles_hc0_ml40 | vs_zero | 0.0825 | [0.0000, 0.2005] | 0.7286 | 0.9640 | False |
| C02_K_lam0.25_cb0.1_cs0.5_singles_hc1_ml40 | vs_zero | 0.0000 | [-29.9336, 4.5761] | 0.1649 | 0.3603 | False |
| C03_K_lam0.25_cb0.1_cs0.5_rollover_hc0_ml40 | vs_zero | -0.0899 | [-0.5142, 0.2807] | 0.8856 | 1.0000 | False |
| C04_K_lam0.25_cb0.1_cs0.5_rollover_hc1_ml40 | vs_zero | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | False |
| C05_K_lam0.25_cb0.1_cs0.5_mixed_hc0_ml40 | vs_zero | -0.0899 | [-0.5142, 0.2807] | 0.8856 | 1.0000 | False |
| C06_K_lam0.25_cb0.1_cs0.5_mixed_hc1_ml40 | vs_zero | 0.0000 | [-29.9336, 4.5761] | 0.1649 | 0.3603 | False |
| C07_K_lam0.25_cb0.02_cs0.5_singles_hc0_ml40 | vs_zero | -0.1301 | [-0.3769, 0.0248] | 0.0900 | 0.2281 | False |
| C08_K_lam0.25_cb0.25_cs0.5_singles_hc0_ml40 | vs_zero | 0.0686 | [-0.0408, 0.2005] | 0.7286 | 0.9640 | False |
| C09_K_lam0.25_cb0.1_cs0.1_singles_hc0_ml40 | vs_zero | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | False |
| C10_K_lam1.0_cb0.1_cs0.5_singles_hc0_ml40 | vs_zero | 0.0276 | [-0.2231, 0.1664] | 0.8236 | 1.0000 | False |
| C11_K_lam0.25_cb0.1_cs1.0_singles_hc0_ml100000 | vs_zero | 0.1337 | [-0.0367, 0.6376] | 0.7286 | 0.9640 | False |
| B_FLAT_MKT_2PCT | vs_zero | 0.1363 | [-0.2549, 0.6065] | 0.6547 | 0.9026 | False |
| B_KELLY_MKT_MID | vs_zero | 0.0000 | [0.0000, 0.0000] | 1.0000 | 1.0000 | False |
| B_FULLKELLY_UNCAPPED | vs_zero | 0.2859 | [-0.0243, 0.8003] | 0.2699 | 0.5221 | False |
| B_FLAT_MKT_2PCT_MODELFRAME | vs_zero | -0.0020 | [-0.2459, 0.3710] | 0.9125 | 1.0000 | False |
| C01_K_lam0.25_cb0.1_cs0.5_singles_hc0_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.0845 | [-0.3223, 0.3737] | 0.5697 | 0.8312 | False |
| C02_K_lam0.25_cb0.1_cs0.5_singles_hc1_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.0020 | [-30.0559, 4.6802] | 0.1649 | 0.3603 | False |
| C03_K_lam0.25_cb0.1_cs0.5_rollover_hc0_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | -0.0879 | [-0.6190, 0.4066] | 0.9305 | 1.0000 | False |
| C04_K_lam0.25_cb0.1_cs0.5_rollover_hc1_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.0020 | [-0.3710, 0.2459] | 0.9125 | 1.0000 | False |
| C05_K_lam0.25_cb0.1_cs0.5_mixed_hc0_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | -0.0879 | [-0.6190, 0.4066] | 0.9305 | 1.0000 | False |
| C06_K_lam0.25_cb0.1_cs0.5_mixed_hc1_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.0020 | [-30.0559, 4.6802] | 0.1649 | 0.3603 | False |
| C07_K_lam0.25_cb0.02_cs0.5_singles_hc0_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | -0.1281 | [-0.5626, 0.1680] | 0.4538 | 0.7322 | False |
| C08_K_lam0.25_cb0.25_cs0.5_singles_hc0_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.0706 | [-0.3394, 0.3632] | 0.6167 | 0.8728 | False |
| C09_K_lam0.25_cb0.1_cs0.1_singles_hc0_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.0020 | [-0.3710, 0.2459] | 0.9125 | 1.0000 | False |
| C10_K_lam1.0_cb0.1_cs0.5_singles_hc0_ml40 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.0296 | [-0.4481, 0.2838] | 0.9805 | 1.0000 | False |
| C11_K_lam0.25_cb0.1_cs1.0_singles_hc0_ml100000 | vs_B_FLAT_MKT_2PCT_MODELFRAME | 0.1357 | [-0.3218, 0.6712] | 0.4688 | 0.7451 | False |

### Optimal-policy answer (from the pre-specified formal cells)
- {"id": "C11_K_lam0.25_cb0.1_cs1.0_singles_hc0_ml100000", "role": "candidate", "policy": {"mode": "kelly", "p_source": "model", "lam": 0.25, "cap_bet": 0.1, "cap_slate": 1.0, "mix": "singles", "haircut": false, "max_legs": 100000, "id": "C11_K_lam0.25_cb0.1_cs1.0_singles_hc0_ml100000"}, "log_w": 0.13365638, "terminal": 11.43, "per_date_g": 0.00405019, "max_dd": 0.03381234, "n_bets": 9, "reach_1k": false, "reach_1m": false, "ruin": false, "n_dates": 33, "ci_log_w": [-0.03666398, 0.63763447], "p_reach_1k": 0.0, "p_reach_1m": 0.0, "p_ruin": 0.0}
- Implied calendar needed to reach targets at the selected policy's per-date growth: {"per_date_log_growth": 0.00405019, "dates_to_1k": 1137.0247396, "dates_to_1m": 2842.561849, "required_per_date_g_for_1k_over_24": 0.19188209, "required_per_date_g_for_1m_over_24": 0.47970523, "note": "None => non-positive observed log growth; $10->$1k->$1M is unreachable at the observed net-of-fee growth rate."}

## 5. F3 Real-Kalshi Band ROI Audit (reused FBQ-607 band/gap/cliff cells)
| sport | side | band | n | dates | hit | avg_ask | ROI | gid CI95 | date CI95 |
|---|---|---|---|---|---|---|---|---|---|
| NBA | yes | 80_82 | 498 | 16 | 0.7992 | 0.8099 | -3.69% | [-8.00%, 0.58%] | [-7.49%, -0.23%] |
| NBA | yes | 83_89 | 1331 | 16 | 0.8618 | 0.8604 | -0.99% | [-3.21%, 1.14%] | [-3.32%, 1.45%] |
| NBA | yes | 90_95 | 951 | 16 | 0.9096 | 0.9199 | -2.19% | [-4.52%, 0.00%] | [-3.57%, -0.77%] |
| NBA | no | 80_82 | 747 | 16 | 0.7738 | 0.8103 | -6.81% | [-10.39%, -3.15%] | [-11.76%, -2.33%] |
| NBA | no | 83_89 | 2272 | 16 | 0.8578 | 0.8621 | -1.63% | [-3.26%, 0.00%] | [-3.15%, -0.33%] |
| NBA | no | 90_95 | 2060 | 16 | 0.9175 | 0.9242 | -1.79% | [-3.11%, -0.56%] | [-2.72%, -0.72%] |
| NFL | yes | 80_82 | 360 | 19 | 0.7889 | 0.8103 | -4.98% | [-11.15%, 0.76%] | [-9.86%, -1.22%] |
| NFL | yes | 83_89 | 695 | 19 | 0.8216 | 0.8560 | -5.13% | [-9.28%, -0.83%] | [-8.46%, -0.97%] |
| NFL | yes | 90_95 | 141 | 17 | 0.8652 | 0.9140 | -6.36% | [-15.69%, 1.31%] | [-14.78%, 2.49%] |
| NFL | no | 80_82 | 807 | 19 | 0.8191 | 0.8106 | -1.39% | [-5.17%, 2.23%] | [-5.19%, 1.35%] |
| NFL | no | 83_89 | 2186 | 19 | 0.8568 | 0.8624 | -1.78% | [-4.27%, 0.49%] | [-3.60%, 0.55%] |
| NFL | no | 90_95 | 2940 | 19 | 0.9259 | 0.9275 | -1.24% | [-2.74%, 0.24%] | [-2.49%, 0.41%] |
| NHL | yes | 80_82 | 3 | 3 | 1.0000 | 0.8067 | 20.97% | [NA, NA] | [NA, NA] |
| NHL | yes | 83_89 | 2 | 2 | 1.0000 | 0.8450 | 16.96% | [NA, NA] | [NA, NA] |
| NHL | no | 80_82 | 182 | 14 | 0.8462 | 0.8097 | 1.99% | [-5.30%, 7.96%] | [-2.80%, 7.06%] |
| NHL | no | 83_89 | 592 | 14 | 0.8767 | 0.8613 | 0.62% | [-3.24%, 4.28%] | [-4.20%, 4.64%] |
| NHL | no | 90_95 | 548 | 14 | 0.9088 | 0.9218 | -2.47% | [-5.68%, 0.28%] | [-5.06%, -0.26%] |
| NCAAB | yes | 80_82 | 325 | 17 | 0.7969 | 0.8108 | -4.07% | [-9.41%, 1.06%] | [-7.36%, -1.01%] |
| NCAAB | yes | 83_89 | 899 | 17 | 0.8320 | 0.8614 | -4.51% | [-7.83%, -1.52%] | [-6.77%, -1.01%] |
| NCAAB | yes | 90_95 | 1252 | 17 | 0.9097 | 0.9265 | -2.85% | [-5.15%, -0.61%] | [-5.30%, -0.06%] |
| NCAAB | no | 80_82 | 362 | 17 | 0.8204 | 0.8108 | -1.25% | [-6.32%, 3.37%] | [-4.59%, 1.30%] |
| NCAAB | no | 83_89 | 1491 | 17 | 0.8571 | 0.8632 | -1.83% | [-4.20%, 0.44%] | [-4.31%, 0.28%] |
| NCAAB | no | 90_95 | 2008 | 17 | 0.9074 | 0.9258 | -3.04% | [-4.80%, -1.29%] | [-4.68%, -1.55%] |
| ALL | yes | 80_82 | 1186 | 33 | 0.7960 | 0.8102 | -4.13% | [-7.29%, -1.33%] | [-6.64%, -2.09%] |
| ALL | yes | 83_89 | 2927 | 33 | 0.8432 | 0.8596 | -3.04% | [-4.79%, -1.32%] | [-4.84%, -1.30%] |
| ALL | yes | 90_95 | 2344 | 31 | 0.9070 | 0.9231 | -2.79% | [-4.50%, -1.15%] | [-4.35%, -1.31%] |
| ALL | no | 80_82 | 2098 | 33 | 0.8055 | 0.8105 | -3.00% | [-5.18%, -0.86%] | [-5.28%, -0.94%] |
| ALL | no | 83_89 | 6541 | 33 | 0.8590 | 0.8623 | -1.52% | [-2.67%, -0.37%] | [-2.39%, -0.54%] |
| ALL | no | 90_95 | 7556 | 33 | 0.9174 | 0.9258 | -1.96% | [-2.84%, -1.10%] | [-2.62%, -1.16%] |

### Policy / feature-arm real-ask taker ROI (exact ceil fees, weighted by contracts)
| cell | family | n | dates | hit | avg_ask | ROI | gid CI95 | date CI95 | q_BH(gid) | q_BH(date) |
|---|---|---|---|---|---|---|---|---|---|---|
| 80_82 | f3_roi_NBA | 498 | 16 | 0.7992 | 0.8099 | -3.69% | [-8.00%, 0.58%] | 0.2168 |
| 83_89 | f3_roi_NBA | 1331 | 16 | 0.8618 | 0.8604 | -0.99% | [-3.21%, 1.14%] | 0.6701 |
| 90_95 | f3_roi_NBA | 951 | 16 | 0.9096 | 0.9199 | -2.19% | [-4.52%, 0.00%] | 0.1419 |
| 80_82 | f3_roi_NBA | 747 | 16 | 0.7738 | 0.8103 | -6.81% | [-10.39%, -3.15%] | 0.0086 |
| 83_89 | f3_roi_NBA | 2272 | 16 | 0.8578 | 0.8621 | -1.63% | [-3.26%, 0.00%] | 0.1419 |
| 90_95 | f3_roi_NBA | 2060 | 16 | 0.9175 | 0.9242 | -1.79% | [-3.11%, -0.56%] | 0.0133 |
| 80_82 | f3_roi_NFL | 360 | 19 | 0.7889 | 0.8103 | -4.98% | [-11.15%, 0.76%] | 0.2281 |
| 83_89 | f3_roi_NFL | 695 | 19 | 0.8216 | 0.8560 | -5.13% | [-9.28%, -0.83%] | 0.0624 |
| 90_95 | f3_roi_NFL | 141 | 17 | 0.8652 | 0.9140 | -6.36% | [-15.69%, 1.31%] | 0.3095 |
| 80_82 | f3_roi_NFL | 807 | 19 | 0.8191 | 0.8106 | -1.39% | [-5.17%, 2.23%] | 0.7443 |
| 83_89 | f3_roi_NFL | 2186 | 19 | 0.8568 | 0.8624 | -1.78% | [-4.27%, 0.49%] | 0.3101 |
| 90_95 | f3_roi_NFL | 2940 | 19 | 0.9259 | 0.9275 | -1.24% | [-2.74%, 0.24%] | 0.2579 |
| 80_82 | f3_roi_NHL | 182 | 14 | 0.8462 | 0.8097 | 1.99% | [-5.30%, 7.96%] | 0.8312 |
| 83_89 | f3_roi_NHL | 592 | 14 | 0.8767 | 0.8613 | 0.62% | [-3.24%, 4.28%] | 0.9600 |
| 90_95 | f3_roi_NHL | 548 | 14 | 0.9088 | 0.9218 | -2.47% | [-5.68%, 0.28%] | 0.2193 |
| 80_82 | f3_roi_NCAAB | 325 | 17 | 0.7969 | 0.8108 | -4.07% | [-9.41%, 1.06%] | 0.3107 |
| 83_89 | f3_roi_NCAAB | 899 | 17 | 0.8320 | 0.8614 | -4.51% | [-7.83%, -1.52%] | 0.0224 |
| 90_95 | f3_roi_NCAAB | 1252 | 17 | 0.9097 | 0.9265 | -2.85% | [-5.15%, -0.61%] | 0.0478 |
| 80_82 | f3_roi_NCAAB | 362 | 17 | 0.8204 | 0.8108 | -1.25% | [-6.32%, 3.37%] | 0.8714 |
| 83_89 | f3_roi_NCAAB | 1491 | 17 | 0.8571 | 0.8632 | -1.83% | [-4.20%, 0.44%] | 0.2613 |
| 90_95 | f3_roi_NCAAB | 2008 | 17 | 0.9074 | 0.9258 | -3.04% | [-4.80%, -1.29%] | 0.0086 |
| 80_82 | f3_roi_ALL | 1186 | 33 | 0.7960 | 0.8102 | -4.13% | [-7.29%, -1.33%] | 0.0260 |
| 83_89 | f3_roi_ALL | 2927 | 33 | 0.8432 | 0.8596 | -3.04% | [-4.79%, -1.32%] | 0.0086 |
| 90_95 | f3_roi_ALL | 2344 | 31 | 0.9070 | 0.9231 | -2.79% | [-4.50%, -1.15%] | 0.0133 |
| 80_82 | f3_roi_ALL | 2098 | 33 | 0.8055 | 0.8105 | -3.00% | [-5.18%, -0.86%] | 0.0133 |
| 83_89 | f3_roi_ALL | 6541 | 33 | 0.8590 | 0.8623 | -1.52% | [-2.67%, -0.37%] | 0.0379 |
| 90_95 | f3_roi_ALL | 7556 | 33 | 0.9174 | 0.9258 | -1.96% | [-2.84%, -1.10%] | 0.0086 |
| A_model_edge_pos | f3_arm_roi | 24648 | 33 | 0.6371 | 0.6398 | -4.68% | [-6.62%, -2.67%] | 0.0086 |
| A_edge_and_linegap | f3_arm_roi | 6411 | 33 | 0.4910 | 0.5013 | -6.04% | [-10.31%, -1.91%] | 0.0290 |
| A_edge_and_rest_ok | f3_arm_roi | 17020 | 33 | 0.5941 | 0.5996 | -5.43% | [-7.94%, -2.94%] | 0.0086 |
| A_edge_and_no_b2b | f3_arm_roi | 17020 | 33 | 0.5941 | 0.5996 | -5.43% | [-7.92%, -2.88%] | 0.0086 |
| A_edge_and_form_z_neg | f3_arm_roi | 6338 | 32 | 0.4905 | 0.5009 | -6.02% | [-10.49%, -1.54%] | 0.0290 |
| C07_K_lam0.25_cb0.02_cs0.5_singles_hc0_ml40 | f3_policy_roi | 44 | 14 | 0.0855 | 0.0842 | -22.28% | [-100.00%, 69.49%] | 0.8416 |

### F3 feature-arm audit (t2735u ex-ante features)
| arm | n | dates | games | hit | avg_ask | ROI | gid CI95 | date CI95 |
|---|---|---|---|---|---|---|---|---|
| A_model_edge_pos | 24648 | 33 | 812 | 0.4286 | 0.4343 | -4.68% | [NA, NA] | [NA, NA] |
| A_edge_and_linegap | 6411 | 33 | 226 | 0.3614 | 0.3674 | -6.04% | [NA, NA] | [NA, NA] |
| A_edge_and_rest_ok | 17020 | 33 | 274 | 0.4007 | 0.4079 | -5.43% | [NA, NA] | [NA, NA] |
| A_edge_and_no_b2b | 17020 | 33 | 274 | 0.4007 | 0.4079 | -5.43% | [NA, NA] | [NA, NA] |
| A_edge_and_form_z_neg | 6338 | 32 | 180 | 0.3607 | 0.3666 | -6.02% | [NA, NA] | [NA, NA] |

## 6. F3 Score Tests vs Kalshi Mid (Brier / log-loss)
| sport | side | band | model | n | dates | hit | brier_mid | brier_model | ll_mid | ll_model |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | yes | 80_95 | Served_model_p | 2780 | 16 | 0.8669 | 0.11334 | 0.11620 | 0.38349 | 0.39289 |
| NBA | yes | 80_82 | Served_model_p | 498 | 16 | 0.7992 | 0.16050 | 0.16204 | 0.50157 | 0.50525 |
| NBA | yes | 83_89 | Served_model_p | 1331 | 16 | 0.8618 | 0.11802 | 0.12200 | 0.39721 | 0.41069 |
| NBA | yes | 90_95 | Served_model_p | 951 | 16 | 0.9096 | 0.08210 | 0.08408 | 0.30246 | 0.30913 |
| NBA | no | 80_95 | Served_model_p | 5079 | 16 | 0.8697 | 0.11088 | 0.11287 | 0.37636 | 0.38339 |
| NBA | no | 80_82 | Served_model_p | 747 | 16 | 0.7738 | 0.17596 | 0.18106 | 0.53748 | 0.55243 |
| NBA | no | 83_89 | Served_model_p | 2272 | 16 | 0.8578 | 0.12149 | 0.12350 | 0.40695 | 0.41385 |
| NBA | no | 90_95 | Served_model_p | 2060 | 16 | 0.9175 | 0.07559 | 0.07642 | 0.28419 | 0.28849 |
| NFL | yes | 80_95 | NFL_ResidLogitHist | 1196 | 19 | 0.8169 | 0.14941 | 0.14926 | 0.47592 | 0.47520 |
| NFL | yes | 80_82 | NFL_ResidLogitHist | 360 | 19 | 0.7889 | 0.16725 | 0.16832 | 0.51765 | 0.52113 |
| NFL | yes | 83_89 | NFL_ResidLogitHist | 695 | 19 | 0.8216 | 0.14647 | 0.14593 | 0.46854 | 0.46694 |
| NFL | yes | 90_95 | NFL_ResidLogitHist | 141 | 17 | 0.8652 | 0.11833 | 0.11704 | 0.40568 | 0.39863 |
| NFL | no | 80_95 | NFL_ResidLogitHist | 5933 | 19 | 0.8859 | 0.09935 | 0.10005 | 0.34628 | 0.34924 |
| NFL | no | 80_82 | NFL_ResidLogitHist | 807 | 19 | 0.8191 | 0.14872 | 0.14989 | 0.47445 | 0.47777 |
| NFL | no | 83_89 | NFL_ResidLogitHist | 2186 | 19 | 0.8568 | 0.12244 | 0.12314 | 0.40974 | 0.41214 |
| NFL | no | 90_95 | NFL_ResidLogitHist | 2940 | 19 | 0.9259 | 0.06863 | 0.06921 | 0.26392 | 0.26718 |
| NHL | no | 80_95 | Served_model_p | 1300 | 14 | 0.8869 | 0.10059 | 0.10058 | 0.35353 | 0.35518 |
| NHL | no | 80_82 | Served_model_p | 177 | 14 | 0.8475 | 0.13049 | 0.13001 | 0.43132 | 0.43041 |
| NHL | no | 83_89 | Served_model_p | 585 | 14 | 0.8769 | 0.10937 | 0.10897 | 0.37869 | 0.37824 |
| NHL | no | 90_95 | Served_model_p | 538 | 14 | 0.9108 | 0.08120 | 0.08179 | 0.30059 | 0.30535 |
| NCAAB | yes | 80_95 | Served_model_p | 1959 | 17 | 0.8734 | 0.10848 | 0.11162 | 0.37002 | 0.38582 |
| NCAAB | yes | 80_82 | Served_model_p | 265 | 17 | 0.8075 | 0.15550 | 0.16232 | 0.49005 | 0.51863 |
| NCAAB | yes | 83_89 | Served_model_p | 718 | 17 | 0.8370 | 0.13652 | 0.13965 | 0.44503 | 0.46228 |
| NCAAB | yes | 90_95 | Served_model_p | 976 | 17 | 0.9180 | 0.07509 | 0.07723 | 0.28226 | 0.29352 |
| NCAAB | no | 80_95 | Served_model_p | 3089 | 17 | 0.8805 | 0.10387 | 0.10910 | 0.35954 | 0.38307 |
| NCAAB | no | 80_82 | Served_model_p | 299 | 17 | 0.8194 | 0.14859 | 0.16077 | 0.47419 | 0.52937 |
| NCAAB | no | 83_89 | Served_model_p | 1207 | 17 | 0.8558 | 0.12295 | 0.12763 | 0.41067 | 0.42961 |
| NCAAB | no | 90_95 | Served_model_p | 1583 | 17 | 0.9109 | 0.08088 | 0.08521 | 0.29890 | 0.31994 |
| ALL | yes | 80_95 | Mixed_model_p | 5940 | 33 | 0.8591 | 0.11893 | 0.12132 | 0.39751 | 0.40709 |
| ALL | yes | 80_82 | Mixed_model_p | 1126 | 33 | 0.7984 | 0.16116 | 0.16392 | 0.50325 | 0.51307 |
| ALL | yes | 83_89 | Mixed_model_p | 2746 | 33 | 0.8452 | 0.12999 | 0.13265 | 0.42761 | 0.43837 |
| ALL | yes | 90_95 | Mixed_model_p | 2068 | 31 | 0.9105 | 0.08126 | 0.08310 | 0.29996 | 0.30786 |
| ALL | no | 80_95 | Mixed_model_p | 15401 | 33 | 0.8796 | 0.10417 | 0.10614 | 0.35947 | 0.36779 |
| ALL | no | 80_82 | Mixed_model_p | 2030 | 33 | 0.8049 | 0.15714 | 0.16123 | 0.49385 | 0.50872 |
| ALL | no | 83_89 | Mixed_model_p | 6250 | 33 | 0.8589 | 0.12097 | 0.12281 | 0.40600 | 0.41296 |
| ALL | no | 90_95 | Mixed_model_p | 7121 | 33 | 0.9190 | 0.07432 | 0.07580 | 0.28033 | 0.28796 |

## 7. Maker Fill-Conditional Simulation & Adverse Selection (diagnostic only)
- shadow_sim.parquet rows=9989, ET dates=10 (<15 -> cannot support a maker EDGE claim); raw shadow_quotes.db not touched; maker_fill_simulator strict min ask<=L at bid and bid+1c; maker fee 0.0175 ceil.
| sport | side | band | variant | n | n_fill | fill_rate | y_all | y_fill | AS=adv_vs_all | ROI_fill | gid CI95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | yes | 80_82 | bid | 229 | 30 | 0.131 | 0.8122 | 0.8667 | 0.0544 | 7.48% | [-8.26%, 20.74%] |
| ALL | yes | 80_82 | bid1c | 229 | 59 | 0.258 | 0.8122 | 0.8475 | 0.0352 | 4.95% | [-7.28%, 15.00%] |
| ALL | yes | 83_89 | bid | 590 | 96 | 0.163 | 0.8475 | 0.8229 | -0.0245 | -4.31% | [-15.23%, 4.45%] |
| ALL | yes | 83_89 | bid1c | 590 | 197 | 0.334 | 0.8475 | 0.8528 | 0.0053 | -0.93% | [-6.55%, 4.51%] |
| ALL | yes | 90_95 | bid | 442 | 50 | 0.113 | 0.9118 | 0.9200 | 0.0082 | 0.83% | [-7.87%, 7.48%] |
| ALL | yes | 90_95 | bid1c | 442 | 102 | 0.231 | 0.9118 | 0.8824 | -0.0294 | -3.68% | [-12.03%, 3.76%] |
| ALL | no | 80_82 | bid | 92 | 9 | 0.098 | 0.7609 | 0.7778 | 0.0169 | -3.58% | [-43.95%, 24.80%] |
| ALL | no | 80_82 | bid1c | 92 | 23 | 0.250 | 0.7609 | 0.7826 | 0.0217 | -3.33% | [-25.85%, 16.37%] |
| ALL | no | 83_89 | bid | 518 | 35 | 0.068 | 0.8726 | 0.8857 | 0.0131 | 2.55% | [-10.78%, 12.68%] |
| ALL | no | 83_89 | bid1c | 518 | 109 | 0.210 | 0.8726 | 0.8899 | 0.0173 | 2.94% | [-3.97%, 9.08%] |
| ALL | no | 90_95 | bid | 599 | 30 | 0.050 | 0.9165 | 0.9667 | 0.0501 | 5.57% | [-3.19%, 9.80%] |
| ALL | no | 90_95 | bid1c | 599 | 128 | 0.214 | 0.9165 | 0.9141 | -0.0025 | -0.59% | [-6.58%, 4.42%] |
| NBA | yes | 80_82 | bid | 183 | 27 | 0.148 | 0.8251 | 0.8519 | 0.0267 | 5.70% | [-11.66%, 19.82%] |
| NBA | yes | 80_82 | bid1c | 183 | 52 | 0.284 | 0.8251 | 0.8462 | 0.0210 | 4.79% | [-8.56%, 15.58%] |
| NBA | yes | 83_89 | bid | 474 | 84 | 0.177 | 0.8439 | 0.8333 | -0.0105 | -3.06% | [-13.98%, 6.12%] |
| NBA | yes | 83_89 | bid1c | 474 | 168 | 0.354 | 0.8439 | 0.8512 | 0.0073 | -1.09% | [-7.08%, 4.51%] |
| NBA | yes | 90_95 | bid | 348 | 43 | 0.124 | 0.9138 | 0.9070 | -0.0068 | -0.41% | [-11.32%, 7.28%] |
| NBA | yes | 90_95 | bid1c | 348 | 86 | 0.247 | 0.9138 | 0.8721 | -0.0417 | -4.70% | [-13.78%, 3.85%] |
| NBA | no | 80_82 | bid | 41 | 3 | 0.073 | 0.7073 | 0.3333 | -0.3740 | -59.02% | [-100.00%, 23.46%] |
| NBA | no | 80_82 | bid1c | 41 | 9 | 0.220 | 0.7073 | 0.5556 | -0.1518 | -31.79% | [-69.51%, 5.63%] |
| NBA | no | 83_89 | bid | 294 | 13 | 0.044 | 0.8810 | 0.8462 | -0.0348 | -2.40% | [-27.23%, 15.44%] |
| NBA | no | 83_89 | bid1c | 294 | 55 | 0.187 | 0.8810 | 0.8727 | -0.0082 | 0.90% | [-9.99%, 10.70%] |
| NBA | no | 90_95 | bid | 345 | 18 | 0.052 | 0.9188 | 0.9444 | 0.0256 | 3.22% | [-11.51%, 10.06%] |
| NBA | no | 90_95 | bid1c | 345 | 87 | 0.252 | 0.9188 | 0.9195 | 0.0007 | -0.01% | [-6.82%, 5.59%] |
| NCAAB | yes | 80_82 | bid | 45 | 3 | 0.067 | 0.7556 | 1.0000 | 0.2444 | 23.46% | [21.95%, 25.00%] |
| NCAAB | yes | 80_82 | bid1c | 45 | 6 | 0.133 | 0.7556 | 0.8333 | 0.0778 | 3.09% | [-38.46%, 24.61%] |
| NCAAB | yes | 83_89 | bid | 116 | 12 | 0.103 | 0.8621 | 0.7500 | -0.1121 | -13.04% | [-44.18%, 15.09%] |
| NCAAB | yes | 83_89 | bid1c | 116 | 29 | 0.250 | 0.8621 | 0.8621 | 0.0000 | 0.04% | [-15.64%, 12.32%] |
| NCAAB | yes | 90_95 | bid | 94 | 7 | 0.074 | 0.9043 | 1.0000 | 0.0957 | 8.36% | [6.70%, 9.90%] |
| NCAAB | yes | 90_95 | bid1c | 94 | 16 | 0.170 | 0.9043 | 0.9375 | 0.0332 | 1.76% | [-11.02%, 9.19%] |
| NCAAB | no | 83_89 | bid | 147 | 18 | 0.122 | 0.8639 | 0.8889 | 0.0249 | 3.43% | [-15.53%, 16.41%] |
| NCAAB | no | 83_89 | bid1c | 147 | 38 | 0.259 | 0.8639 | 0.8684 | 0.0045 | 0.30% | [-12.43%, 11.71%] |
| NCAAB | no | 90_95 | bid | 194 | 8 | 0.041 | 0.9021 | 1.0000 | 0.0979 | 8.55% | [6.57%, 10.50%] |
| NCAAB | no | 90_95 | bid1c | 194 | 27 | 0.139 | 0.9021 | 0.8889 | -0.0132 | -3.61% | [-18.83%, 8.35%] |
| NHL | no | 83_89 | bid | 77 | 4 | 0.052 | 0.8571 | 1.0000 | 0.1429 | 14.61% | [12.36%, 19.90%] |
| NHL | no | 83_89 | bid1c | 77 | 16 | 0.208 | 0.8571 | 1.0000 | 0.1429 | 16.28% | [14.19%, 18.91%] |
| NHL | no | 90_95 | bid | 60 | 4 | 0.067 | 0.9500 | 1.0000 | 0.0500 | 10.19% | [9.89%, 10.80%] |
| NHL | no | 90_95 | bid1c | 60 | 14 | 0.233 | 0.9500 | 0.9286 | -0.0214 | 1.64% | [-19.92%, 10.16%] |

## 8. Frozen Evaluator / Blind Recompute
- F3_ALL_80_95_Model: n=21341, brier=0.11037, logloss=0.37873, roi_post_fee=-1.18%
- F3_NFL_80_95_ResidLogitHist: n=7129, brier=0.10831, logloss=0.37037, roi_post_fee=-1.20%
- F3_NBA_80_95_Served: n=7859, brier=0.11405, logloss=0.38675, roi_post_fee=-1.43%
- blind_recompute variant=F3_ALL_80_95_Model, status=None, comparisons=[('n', 'MATCH', 0.0), ('brier', 'MATCH', 0.0), ('log_loss', 'MATCH', 0.0), ('roi_post_fee', 'MATCH', 0.0)]

## 9. Why It Missed / Next Hypothesis / Limitations
- Verdict NO EDGE because the mandatory dual-baseline gate requires beating BOTH B1_market_close AND Kalshi mid on F1 & F2 OOS Brier/log-loss; historical Kalshi mid is unavailable (audited: odds_hist Kalshi rows=0, shadow_sim starts 2026-12-08), so strict both-baseline F1&F2 pass cannot be certified (historical_kalshi_mid_available=False, hist_both=False).
- Historical F1/F2 vs B1_market_close: F1 pass=False, F2 pass=False (0/48 tests BH-pass); top specs=[].
- Empirical slate correlation rho_bar=-0.0500 (within=-0.2000, cross=0.0590, kappa_leg=2.132) => a 20-leg simultaneous slate has ~20.0 independent bets; the correlation haircut and the simultaneous-slate cap are the binding controls, not the per-bet Kelly fraction.
- Best pre-specified policy C11_K_lam0.25_cb0.1_cs1.0_singles_hc0_ml100000 on F3 real asks: logW=0.1337 (W_T=$11.43 from $10), per-date g=0.00405, maxDD=0.034, n_bets=9, P(reach $1k)=0.0000, P(reach $1M)=0.0000, P(ruin)=0.0000; growth cells BH-pass 0/26.
- F3 real-ask taker ROI: cells passing both gid+date clustered BH on >=15 ET dates=0 (single-cluster passes=0); F3 Kalshi-mid score pass=False (0); maker pass=False (shadow ET dates=10<15 -> diagnostic only).
- Next hypothesis: Collect settled Kalshi bid/ask history for 2023-24..2025-26 (or a >=15 ET-date cross-sport maker shadow cache that includes NFL props) so the F1/F2 dual-baseline gate can actually be evaluated against Kalshi mid; in parallel test whether the empirical-slate-correlation haircut (rho_bar) transfers to a longer F3 window — the engine's binding constraint is net-of-fee edge per date, so the next signal hunt should target legs where model-vs-mid residual is large enough to clear the exact ceil taker fee at 80-95c, executed under the winning (cap_bet, cap_slate, mix) cell.
- Limitation: Historical Kalshi mid does not exist for F1/F2 in any allowed read-only source, so the strict both-baseline F1&F2 gate cannot be certified; F1/F2 are scored vs B1_market_close only and F3 vs real Kalshi mid_side.
- Limitation: The 960-cell cap/sizing grid is reported as an in-sample policy frontier; only the 11 candidates + 4 baselines (15 cells total) are structurally pre-specified BH-controlled tests, so the grid argmax must not be read as a verified optimal policy.
- Limitation: NFL multi-season expanding folds beyond 2023 are limited by price availability: nflverse PBP/feature history spans 2020-2026 (used for strict prior-only rolling features) but real book prices only exist for 2023-09-07..2026-01-04, so folds 2020/2021/2022 cannot be formed without market prices.
- Limitation: The empirical slate correlation is estimated on book-panel residuals (real-vig devig close) and applied to Kalshi asks; the F3 realized correlation is reported only as a descriptive forward check.
- Limitation: maker shadow_sim.parquet covers only 10 ET dates (NBA/NCAAB/NHL, no NFL), so maker fill-conditional results are diagnostic and cannot satisfy the 15+ ET-date maker gate.
- Limitation: F3 NBA/NHL DNP exclusion and rest/B2B features rely on raw box JSON name matching; unmatched players were excluded conservatively.
- Limitation: Starting bankroll <redacted> with integer-contract settlement means the floor(W*phi/c)=0 regime binds early; policies are therefore compared on log terminal wealth with an explicit stall/ruin flag rather than on mean wealth alone.

## Guardrails & Artifacts
- Artifacts: `fbq608_strat_cross_sport_log_wealth_portfolio_allocation.py`, `fbq608_strat_cross_sport_log_wealth_portfolio_allocation.json`, `fbq608_strat_cross_sport_log_wealth_portfolio_allocation.md`, appended summary in `MASTER_FINDINGS.md`; no raw prediction dumps kept; all new files under research/freebuff_runs/.
- Read-only derived parquet/JSON + quote_time_log + results.jsonl + fbq404_work/shadow_sim.parquet; no DB writes; no live processes/recorders/models touched; no bets/APIs/secrets/git push.
- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; translated_main_fair used=0; spread<=0.05; exact ceil fees; DNP excluded; historical Kalshi mid availability audited and reported.
