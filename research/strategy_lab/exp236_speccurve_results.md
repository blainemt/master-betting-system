# Exp 236 spec curve (2026-12-09T09:08:33-08:00); window ('2026-11-30', '2026-12-08'); placed settled legs 1315
summary {'n_specs': 36, 'n_undefined': 0, 'n_same_sign_positive': 30, 'n_opposite_sign': 6, 'n_CI_lower_gt0': 3, 'share_same_sign': 0.8333, 'share_opposite': 0.1667, 'share_CI_gt0': 0.0833, 'median_diff_c': 3.36, 'min_diff_c': -8.03, 'max_diff_c': 21.61}
VERDICT: NOT freeze-worthy (needs >=75% same sign AND >=25% CI>0)
reference exp233 spec: {'spec': 'model_p|U1_all|all_legs|3pp', 'p_source': 'model_p', 'universe': 'U1_all', 'rule': 'all_legs', 'gap_pp': 3, 'n_kept': 729, 'n_vetoed': 464, 'defined': True, 'diff_c': 2.83, 'ci': [-2.34, 8.76], 'games_kept': 150, 'games_vetoed': 124, 'kept_e_c': -0.63, 'vetoed_e_c': -3.46, 'date_min': '2026-11-30', 'date_max': '2026-12-08', 'n_days': 6, 'flag': 'TOO SHORT (n_days<14)'}

| spec | n kept/vetoed | kept e | vetoed e | KEPT-VETOED c | game CI | days |
|---|---|---|---|---|---|---|
| model_p|U1_all|all_legs|2pp | 635/558 | -0.42 | -3.22 | +2.80 | [-1.88, +8.12] | 6 TOO SHORT |
| model_p|U1_all|all_legs|3pp | 729/464 | -0.63 | -3.46 | +2.83 | [-2.34, +8.76] | 6 TOO SHORT |
| model_p|U1_all|all_legs|5pp | 910/283 | -1.10 | -3.73 | +2.62 | [-3.58, +9.33] | 6 TOO SHORT |
| model_p|U1_all|one_per_game|2pp | 143/129 | -2.33 | +0.38 | -2.71 | [-11.80, +6.76] | 6 TOO SHORT |
| model_p|U1_all|one_per_game|3pp | 150/124 | -1.47 | -1.83 | +0.36 | [-8.38, +8.94] | 6 TOO SHORT |
| model_p|U1_all|one_per_game|5pp | 156/105 | +0.86 | -2.67 | +3.53 | [-5.85, +13.34] | 6 TOO SHORT |
| model_p|U2_p_ge_80|all_legs|2pp | 515/402 | -1.65 | -2.64 | +0.99 | [-3.96, +6.59] | 6 TOO SHORT |
| model_p|U2_p_ge_80|all_legs|3pp | 590/327 | -1.08 | -3.90 | +2.83 | [-2.75, +8.75] | 6 TOO SHORT |
| model_p|U2_p_ge_80|all_legs|5pp | 718/199 | -1.27 | -5.02 | +3.75 | [-3.07, +11.22] | 6 TOO SHORT |
| model_p|U2_p_ge_80|one_per_game|2pp | 131/120 | -7.04 | +0.99 | -8.03 | [-16.63, +1.36] | 6 TOO SHORT |
| model_p|U2_p_ge_80|one_per_game|3pp | 138/115 | -4.51 | -2.38 | -2.13 | [-10.75, +6.60] | 6 TOO SHORT |
| model_p|U2_p_ge_80|one_per_game|5pp | 147/99 | -1.06 | -2.65 | +1.59 | [-7.26, +11.19] | 6 TOO SHORT |
| model_p|U3_ask_80_99|all_legs|2pp | 525/293 | -1.49 | -1.74 | +0.26 | [-4.99, +5.81] | 6 TOO SHORT |
| model_p|U3_ask_80_99|all_legs|3pp | 596/222 | -0.92 | -3.35 | +2.44 | [-3.40, +9.20] | 6 TOO SHORT |
| model_p|U3_ask_80_99|all_legs|5pp | 704/114 | -1.34 | -3.06 | +1.72 | [-6.07, +10.50] | 6 TOO SHORT |
| model_p|U3_ask_80_99|one_per_game|2pp | 133/104 | -5.87 | +0.35 | -6.22 | [-14.38, +1.70] | 6 TOO SHORT |
| model_p|U3_ask_80_99|one_per_game|3pp | 140/96 | -4.20 | -3.08 | -1.12 | [-9.45, +7.35] | 6 TOO SHORT |
| model_p|U3_ask_80_99|one_per_game|5pp | 146/73 | -2.05 | -0.39 | -1.66 | [-10.43, +7.20] | 6 TOO SHORT |
| cal_p|U1_all|all_legs|2pp | 844/298 | -0.59 | -5.79 | +5.20 | [-1.21, +13.09] | 5 TOO SHORT |
| cal_p|U1_all|all_legs|3pp | 905/237 | -1.02 | -5.48 | +4.45 | [-2.90, +13.50] | 5 TOO SHORT |
| cal_p|U1_all|all_legs|5pp | 996/146 | -1.54 | -4.73 | +3.19 | [-6.91, +14.85] | 5 TOO SHORT |
| cal_p|U1_all|one_per_game|2pp | 147/107 | +0.03 | -9.01 | +9.04 | [-0.96, +19.56] | 5 TOO SHORT |
| cal_p|U1_all|one_per_game|3pp | 152/92 | +0.02 | -7.47 | +7.49 | [-2.34, +18.44] | 5 TOO SHORT |
| cal_p|U1_all|one_per_game|5pp | 155/73 | -0.90 | -1.53 | +0.63 | [-10.45, +11.87] | 5 TOO SHORT |
| cal_p|U2_p_ge_80|all_legs|2pp | 554/179 | -0.04 | -7.20 | +7.16 | [-1.00, +15.87] | 5 TOO SHORT |
| cal_p|U2_p_ge_80|all_legs|3pp | 592/141 | +0.14 | -9.89 | +10.03 | [+0.79, +20.10] | 5 TOO SHORT |
| cal_p|U2_p_ge_80|all_legs|5pp | 651/82 | -0.20 | -14.46 | +14.26 | [-0.19, +28.40] | 5 TOO SHORT |
| cal_p|U2_p_ge_80|one_per_game|2pp | 131/87 | -2.98 | -11.02 | +8.03 | [-2.16, +18.16] | 5 TOO SHORT |
| cal_p|U2_p_ge_80|one_per_game|3pp | 135/70 | -1.08 | -12.74 | +11.66 | [+0.24, +22.57] | 5 TOO SHORT |
| cal_p|U2_p_ge_80|one_per_game|5pp | 142/49 | -0.93 | -11.23 | +10.30 | [-3.09, +23.61] | 5 TOO SHORT |
| cal_p|U3_ask_80_99|all_legs|2pp | 642/126 | -0.81 | -7.24 | +6.42 | [-2.31, +15.52] | 5 TOO SHORT |
| cal_p|U3_ask_80_99|all_legs|3pp | 676/92 | -0.59 | -11.26 | +10.67 | [-0.47, +22.15] | 5 TOO SHORT |
| cal_p|U3_ask_80_99|all_legs|5pp | 726/42 | -0.68 | -22.30 | +21.61 | [+1.07, +39.53] | 5 TOO SHORT |
| cal_p|U3_ask_80_99|one_per_game|2pp | 138/68 | -4.04 | -8.47 | +4.43 | [-5.70, +14.41] | 5 TOO SHORT |
| cal_p|U3_ask_80_99|one_per_game|3pp | 142/47 | -2.20 | -12.12 | +9.92 | [-1.66, +21.71] | 5 TOO SHORT |
| cal_p|U3_ask_80_99|one_per_game|5pp | 146/28 | -1.65 | -14.08 | +12.44 | [-3.33, +29.18] | 5 TOO SHORT |
