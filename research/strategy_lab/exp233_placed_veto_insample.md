# IN-SAMPLE DESCRIPTIVE (Nov 30-Dec 8 placed legs; not a test; the +12.91c was found here)
window ('2026-11-30', '2026-12-08'); placed legs with ask in window 1319; settled 1315; diagnostics {'placed_tickets': 334, 'tickets_with_leg_source': 109, 'unique_placed_legs_with_ask': 1806}
calibration status: {'n_legs': 1319, 'n_with_model_p': 1197, 'n_with_cal_p': 1146, 'n_cal_equals_model': 128, 'cal_fields': {None: 173, 'cal_p': 1144, 'p_cal': 2}, 'ask_fields': {'live_ask': 159, 'ask': 305, 'side_ask': 855}, 'model_sources': {'None': 1048, 'model (no book line)': 4, 'blend50(model,book_nb)': 130, 'model': 4, 'live_ingame': 58, 'market_fallback': 73, 'model_rerun_nba_2026-12-08_rerun.json': 2}, 'note': 'cal_p in the placement files is the placement-time calibrated/adjusted p (equals p_adj where both exist, Dec 3-8); it is NOT the master.db pick_log. Nov 30 legs carry no cal_p.'}
date counts: {'2026-11-30': 44, '2026-12-01': 49, '2026-12-02': 370, '2026-12-03': 389, '2026-12-04': 96, '2026-12-08': 367}

### IDEA-305 VETOED = model_p - side_ask >= 3pp (all legs, per unique placed leg)
p missing (not classifiable) 0
- VETOED: n 464 games 124 date_min 2026-11-30 date_max 2026-12-08 n_days 6 TOO SHORT hit 75.4% ask 77.7c e -3.46c [-8.98, +1.32]
- KEPT: n 729 games 150 date_min 2026-11-30 date_max 2026-12-08 n_days 6 TOO SHORT hit 85.6% ask 85.4c e -0.63c [-3.43, +2.11]
- KEPT minus VETOED: n kept/vetoed 729/464 diff +2.83c game CI [-2.34, 8.76] date CI [-1.16, 9.96]
- band .80-.86: VETOED n 107 games 64 date_min 2026-11-30 date_max 2026-12-08 n_days 5 TOO SHORT hit 82.2% ask 82.6c e -1.38c [-9.07, +6.01] | KEPT n 127 games 67 date_min 2026-11-30 date_max 2026-12-08 n_days 5 TOO SHORT hit 83.5% ask 83.1c e -0.65c [-7.82, +6.43] | KEPT-VETOED n kept/vetoed 127/107 diff +0.73c game CI [-8.41, 10.78] date CI [-5.69, 16.46]
- band .86-.92: VETOED n 102 games 62 date_min 2026-11-30 date_max 2026-12-08 n_days 6 TOO SHORT hit 85.3% ask 88.3c e -3.75c [-11.03, +2.98] | KEPT n 253 games 86 date_min 2026-11-30 date_max 2026-12-08 n_days 6 TOO SHORT hit 88.9% ask 88.6c e -0.37c [-4.10, +2.79] | KEPT-VETOED n kept/vetoed 253/102 diff +3.38c game CI [-3.67, 10.73] date CI [-5.91, 10.82]
- band .92-.99: VETOED n 13 games 12 date_min 2026-12-01 date_max 2026-12-08 n_days 5 TOO SHORT hit 76.9% ask 93.0c e -16.53c [-43.76, +6.62] | KEPT n 216 games 101 date_min 2026-11-30 date_max 2026-12-08 n_days 6 TOO SHORT hit 92.1% ask 93.4c e -1.71c [-5.63, +1.48] | KEPT-VETOED n kept/vetoed 216/13 diff +14.82c game CI [-9.62, 43.08] date CI [-8.31, 24.69]

### V-305b VETOED = cal_p - side_ask >= 3pp
p missing (not classifiable) 0
- VETOED: n 237 games 92 date_min 2026-12-02 date_max 2026-12-08 n_days 4 TOO SHORT hit 72.2% ask 76.4c e -5.48c [-13.87, +2.04]
- KEPT: n 905 games 152 date_min 2026-12-01 date_max 2026-12-08 n_days 5 TOO SHORT hit 83.5% ask 83.7c e -1.02c [-3.82, +1.72]
- KEPT minus VETOED: n kept/vetoed 905/237 diff +4.45c game CI [-2.9, 13.5] date CI [-6.26, 20.25]
- band .80-.86: VETOED n 42 games 33 date_min 2026-12-02 date_max 2026-12-08 n_days 4 TOO SHORT hit 71.4% ask 82.5c e -12.13c [-26.58, +1.00] | KEPT n 177 games 69 date_min 2026-12-02 date_max 2026-12-08 n_days 4 TOO SHORT hit 85.3% ask 83.0c e +1.32c [-4.81, +7.26] | KEPT-VETOED n kept/vetoed 177/42 diff +13.45c game CI [0.47, 28.11] date CI [11.16, 19.34]
- band .86-.92: VETOED n 36 games 21 date_min 2026-12-02 date_max 2026-12-08 n_days 3 TOO SHORT hit 80.6% ask 88.6c e -8.73c [-22.76, +3.39] | KEPT n 300 games 94 date_min 2026-12-01 date_max 2026-12-08 n_days 5 TOO SHORT hit 88.3% ask 88.5c e -0.92c [-5.12, +2.27] | KEPT-VETOED n kept/vetoed 300/36 diff +7.81c game CI [-3.97, 22.2] date CI [-13.35, 18.54]
- band .92-.99: VETOED n 14 games 12 date_min 2026-12-02 date_max 2026-12-08 n_days 4 TOO SHORT hit 78.6% ask 93.3c e -15.15c [-43.28, +6.25] | KEPT n 199 games 99 date_min 2026-12-01 date_max 2026-12-08 n_days 5 TOO SHORT hit 92.0% ask 93.3c e -1.78c [-5.77, +1.34] | KEPT-VETOED n kept/vetoed 199/14 diff +13.37c game CI [-9.85, 42.5] date CI [-8.23, 29.73]
