# Exp 241 (2026-12-09T10:14:01-08:00) placed-leg decomposition; cells counted 37

## NBA
counts {'placed_nba_priced': 1507, 'no_start_in_db_window': 122, 'placed_after_tip': 61, 'unsettled_or_scalar': 12, 'dropped_ladder_cell_lt20': 206, 'ask_outside_.50-.99': 10, 'ladder_entries_settled_ask_50_99': 258899, 'ladder_entries_unsettled_or_scalar': 9418, 'matched_M': 1096}
S0 baseline -3.31c; means {'P': 0.97, 'S0': -3.31, 'S1': -2.99, 'S2': -2.35, 'S3': -2.18, 'S4': -2.44}; M lead mean 3.96h buckets {'3-6': 372, '6-12': 211, '0-3': 502, '24+': 11}
M cell {'label': 'NBA placed matched M', 'n': 1096, 'n_games': 135, 'date_min': '2026-10-21', 'date_max': '2026-11-28', 'n_days': 20, 'flag': 'ok', 'hit': 0.8741, 'ask': 0.8564, 'e_ask_c': 0.97, 'e_CI95_game_c': [-1.2, 3.04]}
- stat_side_mix S1-S0: +0.32c [0.21, 0.44] excludes0=True
- rung_mix S2-S1: +0.64c [0.58, 0.71] excludes0=True
- ask_band_mix S3-S2: +0.17c [0.09, 0.26] excludes0=True
- lead_time S4-S3: -0.26c [-0.43, -0.13] excludes0=True
- within_cell_selection P-S4: +3.41c [1.29, 5.46] excludes0=True
- total P-S0: +4.28c [2.11, 6.36] excludes0=True
  cell {'series': 'KXNBAREB', 'side': 'yes', 'rung_pos': 'LOWEST', 'lead_bucket': '0-3', 'n_placed': 110, 'games': 34, 'placed_e_c': 4.72, 'ladder_S4_e_c': -0.79, 'ladder_cell_all_asks_e_c': -0.7, 'ladder_n': 3058, 'placed_mean_ask': 0.911}
  cell {'series': 'KXNBA3PT', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '0-3', 'n_placed': 65, 'games': 22, 'placed_e_c': -0.34, 'ladder_S4_e_c': -3.47, 'ladder_cell_all_asks_e_c': -3.53, 'ladder_n': 8750, 'placed_mean_ask': 0.89}
  cell {'series': 'KXNBAREB', 'side': 'yes', 'rung_pos': 'LOWEST', 'lead_bucket': '3-6', 'n_placed': 59, 'games': 23, 'placed_e_c': 5.36, 'ladder_S4_e_c': -1.25, 'ladder_cell_all_asks_e_c': -1.31, 'ladder_n': 2705, 'placed_mean_ask': 0.889}
  cell {'series': 'KXNBAAST', 'side': 'yes', 'rung_pos': 'LOWEST', 'lead_bucket': '0-3', 'n_placed': 52, 'games': 28, 'placed_e_c': 5.84, 'ladder_S4_e_c': -1.49, 'ladder_cell_all_asks_e_c': -1.15, 'ladder_n': 2351, 'placed_mean_ask': 0.897}
  cell {'series': 'KXNBAREB', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '0-3', 'n_placed': 47, 'games': 19, 'placed_e_c': -6.17, 'ladder_S4_e_c': -2.17, 'ladder_cell_all_asks_e_c': -2.55, 'ladder_n': 7175, 'placed_mean_ask': 0.884}
  cell {'series': 'KXNBA3PT', 'side': 'yes', 'rung_pos': 'LOWEST', 'lead_bucket': '0-3', 'n_placed': 44, 'games': 18, 'placed_e_c': -0.15, 'ladder_S4_e_c': -2.75, 'ladder_cell_all_asks_e_c': -2.81, 'ladder_n': 2597, 'placed_mean_ask': 0.857}
  cell {'series': 'KXNBAAST', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '0-3', 'n_placed': 40, 'games': 20, 'placed_e_c': -4.62, 'ladder_S4_e_c': -2.8, 'ladder_cell_all_asks_e_c': -2.74, 'ladder_n': 5557, 'placed_mean_ask': 0.89}
  cell {'series': 'KXNBAPTS', 'side': 'yes', 'rung_pos': 'LOWEST', 'lead_bucket': '3-6', 'n_placed': 39, 'games': 16, 'placed_e_c': 10.57, 'ladder_S4_e_c': -2.69, 'ladder_cell_all_asks_e_c': -3.37, 'ladder_n': 2520, 'placed_mean_ask': 0.834}
  cell {'series': 'KXNBA3PT', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '3-6', 'n_placed': 38, 'games': 11, 'placed_e_c': -10.5, 'ladder_S4_e_c': -2.65, 'ladder_cell_all_asks_e_c': -2.83, 'ladder_n': 7770, 'placed_mean_ask': 0.888}
  cell {'series': 'KXNBASPREAD', 'side': 'no', 'rung_pos': 'n/a', 'lead_bucket': '0-3', 'n_placed': 36, 'games': 21, 'placed_e_c': -8.68, 'ladder_S4_e_c': -1.83, 'ladder_cell_all_asks_e_c': -2.27, 'ladder_n': 6637, 'placed_mean_ask': 0.827}
  cell {'series': 'KXNBAPTS', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '3-6', 'n_placed': 35, 'games': 13, 'placed_e_c': 0.4, 'ladder_S4_e_c': -1.92, 'ladder_cell_all_asks_e_c': -2.01, 'ladder_n': 6071, 'placed_mean_ask': 0.904}
## V311a_NHL
counts {'placed_nhl_priced': 1011, 'no_start_in_db_window': 279, 'unsettled_or_scalar': 17, 'dropped_ladder_cell_lt20': 34, 'placed_after_tip': 29, 'ask_outside_.50-.99': 2, 'ladder_entries_settled_ask_50_99': 80053, 'ladder_entries_unsettled_or_scalar': 1052, 'matched_M': 650}
S0 baseline -2.35c; means {'P': 0.16, 'S0': -2.35, 'S1': -2.28, 'S2': -2.24, 'S3': -1.87, 'S4': -2.05}; M lead mean 4.04h buckets {'0-3': 247, '3-6': 268, '6-12': 129, '24+': 6}
M cell {'label': 'NHL placed matched M', 'n': 650, 'n_games': 130, 'date_min': '2026-10-22', 'date_max': '2026-11-28', 'n_days': 16, 'flag': 'ok', 'hit': 0.8446, 'ask': 0.8338, 'e_ask_c': 0.16, 'e_CI95_game_c': [-2.85, 3.04]}
- stat_side_mix S1-S0: +0.07c [-0.03, 0.17] excludes0=False
- rung_mix S2-S1: +0.04c [-0.13, 0.13] excludes0=False
- ask_band_mix S3-S2: +0.36c [0.24, 0.53] excludes0=True
- lead_time S4-S3: -0.17c [-0.3, -0.05] excludes0=True
- within_cell_selection P-S4: +2.20c [-0.77, 5.08] excludes0=False
- total P-S0: +2.51c [-0.5, 5.39] excludes0=False
  cell {'series': 'KXNHLPTS', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '3-6', 'n_placed': 192, 'games': 30, 'placed_e_c': 3.38, 'ladder_S4_e_c': -1.74, 'ladder_cell_all_asks_e_c': -2.03, 'ladder_n': 5456, 'placed_mean_ask': 0.859}
  cell {'series': 'KXNHLPTS', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '0-3', 'n_placed': 146, 'games': 33, 'placed_e_c': 1.94, 'ladder_S4_e_c': -1.99, 'ladder_cell_all_asks_e_c': -2.41, 'ladder_n': 5402, 'placed_mean_ask': 0.863}
  cell {'series': 'KXNHLPTS', 'side': 'no', 'rung_pos': 'HIGHER', 'lead_bucket': '6-12', 'n_placed': 64, 'games': 8, 'placed_e_c': -1.07, 'ladder_S4_e_c': -2.86, 'ladder_cell_all_asks_e_c': -3.43, 'ladder_n': 5279, 'placed_mean_ask': 0.845}
  cell {'series': 'KXNHLGOAL', 'side': 'no', 'rung_pos': 'LOWEST', 'lead_bucket': '0-3', 'n_placed': 51, 'games': 8, 'placed_e_c': -3.68, 'ladder_S4_e_c': -2.69, 'ladder_cell_all_asks_e_c': -2.31, 'ladder_n': 7302, 'placed_mean_ask': 0.852}

shares exp237: {"label": "Exp 237 priced settled placed legs", "n_legs": 3582, "misses": 734, "e_sum_c": -6810.9, "NFL": {"n_legs": 772, "share_of_legs": 0.2155, "misses": 224, "share_of_misses": 0.3052, "e_sum_c": -2804.7, "share_of_e_deficit": 0.4118, "mean_e_c": -3.63}, "CFB": {"n_legs": 278, "share_of_legs": 0.0776, "misses": 85, "share_of_misses": 0.1158, "e_sum_c": -1807.3, "share_of_e_deficit": 0.2653, "mean_e_c": -6.5}, "NFL+CFB": {"n_legs": 1050, "share_of_legs": 0.2931, "misses": 309, "share_of_misses": 0.421, "e_sum_c": -4612.0, "share_of_e_deficit": 0.6771, "mean_e_c": -4.39}}
shares union: {"label": "Union Exp 237 + Exp 233 placed legs (all dates)", "n_legs": 5378, "misses": 1228, "e_sum_c": -26010.7, "NFL": {"n_legs": 942, "share_of_legs": 0.1752, "misses": 368, "share_of_misses": 0.2997, "e_sum_c": -13986.0, "share_of_e_deficit": 0.5377, "mean_e_c": -14.85}, "CFB": {"n_legs": 278, "share_of_legs": 0.0517, "misses": 85, "share_of_misses": 0.0692, "e_sum_c": -1807.3, "share_of_e_deficit": 0.0695, "mean_e_c": -6.5}, "NFL+CFB": {"n_legs": 1220, "share_of_legs": 0.2269, "misses": 453, "share_of_misses": 0.3689, "e_sum_c": -15793.2, "share_of_e_deficit": 0.6072, "mean_e_c": -12.95}}
exp233 descriptive: {"nba": {"label": "Exp 233 placed nba legs (Nov 30-Dec 8, descriptive)", "n": 823, "n_games": 37, "date_min": "2026-10-21", "date_max": "2026-12-08", "n_days": 7, "flag": "TOO SHORT (n_days<14)", "hit": 0.7485, "ask": 0.8107, "e_ask_c": -7.2, "e_CI95_game_c": [-11.95, -2.41]}, "nhl": {"label": "Exp 233 placed nhl legs (Nov 30-Dec 8, descriptive)", "n": 342, "n_games": 32, "date_min": "2026-12-01", "date_max": "2026-12-08", "n_days": 5, "flag": "TOO SHORT (n_days<14)", "hit": 0.8158, "ask": 0.8208, "e_ask_c": -1.46, "e_CI95_game_c": [-6.98, 4.07]}}
