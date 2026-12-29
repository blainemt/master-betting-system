# Exp 231 results (IDEA-304, V-304a, cal_p source, V-283d), run 2026-12-26T20:54:48-08:00
Spec exp231_SPEC_veto_overlap.md (hash in exp231_SHA256.txt). m: 3773 + 70 = 3843 (V-283d adds 0)
Universe cal_p>=.80, ask<.99, settled near-tip<=3h: {'n_legs': 16753, 'n_games': 904, 'date_min': '2026-12-03', 'date_max': '2026-12-26', 'n_days': 20, 'flag': 'TOO SHORT (n_days<14)'}
Flag counts: {'vA': 2238, 'vB': 1230, 'vB2': 916, 'vA_and_vB': 904}

### Veto A (285: cal_p - ask >= 3pp)
- VETOED opg: n 571 games 571 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 80.9% ask 82.1c e -2.15c [-5.29, +0.99]
- KEPT opg: n 896 games 896 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 91.7% ask 91.6c e -0.38c [-2.18, +1.34]
- KEPT minus VETOED opg: n 896/571 games 896/571 diff +1.76c [-1.64, 5.21]
- VETOED all legs: n 2238 games 571 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 80.3% ask 81.8c e -2.38c [-5.15, +0.25]
- KEPT all legs: n 14515 games 896 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 89.2% ask 90.1c e -1.50c [-2.15, -0.82]
- KEPT minus VETOED all legs: n 14515/2238 games 896/571 diff +0.88c [-1.77, 3.58]
### Veto B (#240: cal_p>=.80 and market_p<.80)
- VETOED opg: n 613 games 613 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 73.6% ask 75.2c e -2.88c [-6.41, +0.59]
- KEPT opg: n 903 games 903 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 91.2% ask 91.0c e -0.34c [-2.03, +1.40]
- KEPT minus VETOED opg: n 903/613 games 903/613 diff +2.55c [-1.03, 6.28]
- VETOED all legs: n 1230 games 613 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 71.7% ask 74.2c e -3.76c [-7.11, -0.45]
- KEPT all legs: n 15523 games 903 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 89.3% ask 90.1c e -1.45c [-2.05, -0.83]
- KEPT minus VETOED all legs: n 15523/1230 games 903/613 diff +2.31c [-0.77, 5.48]
### V-304a: Veto B with ask in place of market p (ask<.80)
- VETOED opg: n 479 games 479 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 72.4% ask 73.3c e -2.18c [-6.31, +1.69]
- KEPT opg: n 904 games 904 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 91.0% ask 90.8c e -0.29c [-2.14, +1.55]
- KEPT minus VETOED opg: n 904/479 games 904/479 diff +1.88c [-2.09, 6.24]
- VETOED all legs: n 916 games 479 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 69.9% ask 72.0c e -3.52c [-7.77, +0.23]
- KEPT all legs: n 15837 games 904 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 89.1% ask 90.0c e -1.51c [-2.16, -0.86]
- KEPT minus VETOED all legs: n 15837/916 games 904/479 diff +2.01c [-1.83, 5.77]

### Overlap A vs B (cells partition the universe)
- A_only: legs 1334, games 504; opg n 504 games 504 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 86.9% ask 88.1c e -1.97c [-4.96, +0.92]; all legs n 1334 games 504 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 87.6% ask 88.3c e -1.49c [-3.94, +0.84]
- B_only: legs 326, games 211; opg n 211 games 211 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 80.1% ask 79.8c e -0.84c [-6.02, +4.47]; all legs n 326 games 211 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 77.3% ask 80.1c e -3.91c [-8.62, +1.21]
- both: legs 904, games 444; opg n 444 games 444 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 71.9% ask 73.2c e -2.70c [-7.00, +1.40]; all legs n 904 games 444 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 69.7% ask 72.0c e -3.70c [-7.83, +0.36]
- neither: legs 14189, games 895; opg n 895 games 895 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 92.1% ask 91.8c e -0.28c [-2.09, +1.46]; all legs n 14189 games 895 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 89.5% ask 90.3c e -1.44c [-2.07, -0.80]

### Overlap A vs B-ask (V-304a) (cells partition the universe)
- A_only: legs 1403, games 520; opg n 520 games 520 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 86.7% ask 87.6c e -1.64c [-4.34, +1.31]
- Bask_only: legs 81, games 74; opg n 74 games 74 date_min 2026-12-03 date_max 2026-12-26 n_days 18  hit 81.1% ask 78.9c e +1.02c [-7.12, +9.14]
- both: legs 835, games 424; opg n 424 games 424 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 71.5% ask 72.5c e -2.40c [-6.79, +1.82]
- neither: legs 14434, games 896; opg n 896 games 896 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 91.8% ask 91.7c e -0.38c [-2.18, +1.33]

### By window, KEPT minus VETOED (opg)
- IN_dec2_8 veto A: vetoed 184, kept 310: n 310/184 games 310/184 diff +4.01c [-2.07, 10.47]
- IN_dec2_8 veto B: vetoed 178, kept 311: n 311/178 games 311/178 diff +4.77c [-1.82, 11.8]
- IN_dec2_8 veto Bask: vetoed 145, kept 311: n 311/145 games 311/145 diff +4.37c [-2.8, 12.15]
- FWD_dec9plus veto A: vetoed 387, kept 586: n 586/387 games 586/387 diff +0.63c [-3.46, 4.65]
- FWD_dec9plus veto B: vetoed 435, kept 592: n 592/435 games 592/435 diff +1.59c [-2.74, 5.79]
- FWD_dec9plus veto Bask: vetoed 334, kept 593: n 593/334 games 593/334 diff +0.75c [-4.25, 5.53]

### Sensitivity: exp217 285 universe (ask .80-.95), Veto A
- VETOED opg: n 516 games 516 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 86.2% ask 87.4c e -1.87c [-4.83, +0.98]
- KEPT opg: n 845 games 845 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 89.9% ask 89.2c e +0.05c [-1.95, +2.10]
- KEPT minus VETOED opg: n 845/516 games 845/516 diff +1.91c [-1.48, 5.52]
- VETOED all legs: n 1343 games 516 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 86.8% ask 87.6c e -1.62c [-4.21, +0.70]
- KEPT all legs: n 11092 games 845 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 87.7% ask 88.2c e -1.27c [-2.02, -0.56]
- KEPT minus VETOED all legs: n 11092/1343 games 845/516 diff +0.35c [-2.16, 2.82]

## cal_p source check
Tracker cal_p minus raw model_p: {'n': 25517, 'mean': 0.0075, 'mean_abs': 0.0336, 'share_abs_gt_3pp': 0.381, 'share_equal': 0.001}
### Tracker Veto A with p=cal_p (universe n 16753, flagged 2238)
- VETOED opg: n 571 games 571 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 80.9% ask 82.1c e -2.15c [-5.29, +0.99]
- KEPT opg: n 896 games 896 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 91.7% ask 91.6c e -0.38c [-2.18, +1.34]
- KEPT minus VETOED opg: n 896/571 games 896/571 diff +1.76c [-1.64, 5.21]
- VETOED all legs: n 2238 games 571 date_min 2026-12-03 date_max 2026-12-26 n_days 19  hit 80.3% ask 81.8c e -2.38c [-5.15, +0.25]
- KEPT all legs: n 14515 games 896 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 89.2% ask 90.1c e -1.50c [-2.15, -0.82]
- KEPT minus VETOED all legs: n 14515/2238 games 896/571 diff +0.88c [-1.77, 3.58]
### Tracker Veto A with p=model_p (universe n 16508, flagged 4143)
- VETOED opg: n 783 games 783 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 79.8% ask 80.4c e -1.61c [-4.40, +0.99]
- KEPT opg: n 898 games 898 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 91.3% ask 92.0c e -1.14c [-3.00, +0.65]
- KEPT minus VETOED opg: n 898/783 games 898/783 diff +0.48c [-2.67, 3.76]
- VETOED all legs: n 4143 games 783 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 79.8% ask 80.2c e -1.41c [-3.25, +0.41]
- KEPT all legs: n 12365 games 898 date_min 2026-12-03 date_max 2026-12-26 n_days 20  hit 90.3% ask 91.2c e -1.45c [-2.12, -0.78]
- KEPT minus VETOED all legs: n 12365/4143 games 898/783 diff -0.04c [-1.94, 1.76]
### LG pick_log p, pre_Nov30: n 1974, p>=.80 n 1178, share p_cal==model_p 0.0, p_cal missing 0.997, flagged 388
- VETOED opg: n 124 games 124 date_min 2026-11-04 date_max 2026-11-29 n_days 11 TOO SHORT hit 83.9% ask 83.5c e -0.53c [-6.89, +5.67]
- KEPT opg: n 207 games 207 date_min 2026-11-04 date_max 2026-11-29 n_days 13 TOO SHORT hit 90.3% ask 88.4c e +1.25c [-2.98, +5.02]
- KEPT minus VETOED opg: n 207/124 games 207/124 diff +1.78c [-5.48, 8.93]
- VETOED all legs: n 388 games 124 date_min 2026-11-04 date_max 2026-11-29 n_days 11 TOO SHORT hit 82.0% ask 82.8c e -1.80c [-6.80, +3.04]
- KEPT all legs: n 790 games 207 date_min 2026-11-04 date_max 2026-11-29 n_days 13 TOO SHORT hit 89.9% ask 89.3c e -0.04c [-2.44, +2.23]
- KEPT minus VETOED all legs: n 790/388 games 207/124 diff +1.76c [-3.63, 7.16]
### LG pick_log p, from_Nov30: n 3682, p>=.80 n 3163, share p_cal==model_p 0.102, p_cal missing 0.24, flagged 296
- VETOED opg: n 127 games 127 date_min 2026-11-30 date_max 2026-12-26 n_days 14  hit 76.4% ask 83.6c e -8.16c [-15.71, -0.73]
- KEPT opg: n 260 games 260 date_min 2026-11-30 date_max 2026-12-26 n_days 17  hit 90.0% ask 89.2c e +0.17c [-3.27, +3.68]
- KEPT minus VETOED opg: n 260/127 games 260/127 diff +8.34c [0.79, 16.47]
- VETOED all legs: n 296 games 127 date_min 2026-11-30 date_max 2026-12-26 n_days 14  hit 77.7% ask 83.3c e -6.56c [-12.84, -0.72]
- KEPT all legs: n 2867 games 260 date_min 2026-11-30 date_max 2026-12-26 n_days 17  hit 89.5% ask 89.5c e -0.64c [-1.98, +0.68]
- KEPT minus VETOED all legs: n 2867/296 games 260/127 diff +5.92c [0.26, 11.91]

### Join LG x tracker
{
 "n": 1868,
 "n_games": 229,
 "mean_pick_minus_tracker_calp": -0.0097,
 "mean_abs": 0.0225,
 "corr": 0.817,
 "flag_cells_at_tracker_ask": {
  "pick_only": {
   "n": 138,
   "opg": {
    "n": 58,
    "n_games": 58,
    "date_min": "2026-12-03",
    "date_max": "2026-12-26",
    "n_days": 11,
    "flag": "TOO SHORT (n_days<14)",
    "hit": 0.8276,
    "late_mid": 0.8046,
    "late_ask": 0.8128,
    "e_ask_c": 0.45,
    "e_ask_CI95_game_c": [
     -9.26,
     9.7
    ],
    "e_vs_mid_pp": 2.3,
    "e_vs_mid_CI95_game_pp": [
     -7.44,
     11.54
    ],
    "label": "join pick_only opg"
   }
  },
  "tracker_only": {
   "n": 24,
   "opg": {
    "n": 19,
    "n_games": 19,
    "date_min": "2026-12-04",
    "date_max": "2026-12-09",
    "n_days": 3,
    "flag": "TOO SHORT (n_days<14)",
    "hit": 0.9474,
    "late_mid": 0.8605,
    "late_ask": 0.8684,
    "e_ask_c": 7.12,
    "e_ask_CI95_game_c": [
     -4.11,
     14.33
    ],
    "e_vs_mid_pp": 8.68,
    "e_vs_mid_CI95_game_pp": [
     -2.58,
     15.97
    ],
    "label": "join tracker_only opg"
   }
  },
  "both": {
   "n": 124,
   "opg": {
    "n": 76,
    "n_games": 76,
    "date_min": "2026-12-03",
    "date_max": "2026-12-17",
    "n_days": 6,
    "flag": "TOO SHORT (n_days<14)",
    "hit": 0.7105,
    "late_mid": 0.7705,
    "late_ask": 0.7787,
    "e_ask_c": -7.96,
    "e_ask_CI95_game_c": [
     -18.82,
     1.92
    ],
    "e_vs_mid_pp": -6.0,
    "e_vs_mid_CI95_game_pp": [
     -16.85,
     3.9
    ],
    "label": "join both opg"
   }
  },
  "neither": {
   "n": 1582,
   "opg": {
    "n": 211,
    "n_games": 211,
    "date_min": "2026-12-03",
    "date_max": "2026-12-26",
    "n_days": 13,
    "flag": "TOO SHORT (n_days<14)",
    "hit": 0.891,
    "late_mid": 0.8664,
    "late_ask": 0.876,
    "e_ask_c": 0.77,
    "e_ask_CI95_game_c": [
     -3.52,
     4.75
    ],
    "e_vs_mid_pp": 2.46,
    "e_vs_mid_CI95_game_pp": [
     -1.87,
     6.43
    ],
    "label": "join neither opg"
   }
  }
 }
}

## V-283d
{
 "ledger_283_forward_contrast_NO_minus_YES": {
  "label": "IDEA283 forward (read-only recompute)",
  "n_legs": 889,
  "n_games": 483,
  "n_days": 13,
  "date_min": "2026-12-09",
  "date_max": "2026-12-23",
  "flag": "TOO SHORT (n_days<14)",
  "n_A": 413,
  "n_B": 476,
  "games_A": 413,
  "games_B": 476,
  "dates": 13,
  "hit_A": 0.8668,
  "ask_A": 0.8777,
  "e_A_pp": -1.81,
  "hit_B": 0.7857,
  "ask_B": 0.7804,
  "e_B_pp": -0.6,
  "contrast_pp": -1.21,
  "CI95_pp": [
   -6.32,
   4.18
  ],
  "p_one_sided": 0.694
 },
 "under_lean_241_IN_dec2_8_scout241_own_window": {
  "NO": {
   "n": 984,
   "n_games": 240,
   "date_min": "2026-12-03",
   "date_max": "2026-12-08",
   "n_days": 6,
   "flag": "TOO SHORT (n_days<14)",
   "hit": 0.9136,
   "late_mid": 0.8646,
   "late_ask": 0.8802,
   "e_ask_c": 2.63,
   "e_ask_CI95_game_c": [
    -0.68,
    5.48
   ],
   "e_vs_mid_pp": 4.9,
   "e_vs_mid_CI95_game_pp": [
    1.57,
    7.74
   ],
   "hit_minus_mid_pp": 4.9,
   "hit_minus_mid_CI95_game_pp": [
    1.57,
    7.74
   ]
  },
  "YES": {
   "n": 1059,
   "n_games": 242,
   "date_min": "2026-12-03",
   "date_max": "2026-12-08",
   "n_days": 6,
   "flag": "TOO SHORT (n_days<14)",
   "hit": 0.8215,
   "late_mid": 0.8557,
   "late_ask": 0.8689,
   "e_ask_c": -5.5,
   "e_ask_CI95_game_c": [
    -9.94,
    -1.31
   ],
   "e_vs_mid_pp": -3.42,
   "e_vs_mid_CI95_game_pp": [
    -7.85,
    0.78
   ],
   "hit_minus_mid_pp": -3.42,
   "hit_minus_mid_CI95_game_pp": [
    -7.85,
    0.78
   ]
  },
  "diff": {
   "NO_minus_YES_hit_minus_mid_pp": 8.31,
   "CI95_game_pp": [
    2.58,
    14.18
   ]
  },
  "supported": null,
  "rule": "under lean supported iff NO-YES hit-mid CI lower >0 at >=300 legs per side and >=10 dates; else not enough",
  "evaluated": false
 },
 "under_lean_241_FWD_dec9plus": {
  "NO": {
   "n": 1541,
   "n_games": 415,
   "date_min": "2026-12-09",
   "date_max": "2026-12-23",
   "n_days": 12,
   "flag": "TOO SHORT (n_days<14)",
   "hit": 0.8631,
   "late_mid": 0.8681,
   "late_ask": 0.8822,
   "e_ask_c": -2.61,
   "e_ask_CI95_game_c": [
    -5.82,
    0.34
   ],
   "e_vs_mid_pp": -0.51,
   "e_vs_mid_CI95_game_pp": [
    -3.71,
    2.43
   ],
   "hit_minus_mid_pp": -0.51,
   "hit_minus_mid_CI95_game_pp": [
    -3.71,
    2.43
   ]
  },
  "YES": {
   "n": 1904,
   "n_games": 431,
   "date_min": "2026-12-09",
   "date_max": "2026-12-23",
   "n_days": 12,
   "flag": "TOO SHORT (n_days<14)",
   "hit": 0.8645,
   "late_mid": 0.8511,
   "late_ask": 0.865,
   "e_ask_c": -0.83,
   "e_ask_CI95_game_c": [
    -3.7,
    1.91
   ],
   "e_vs_mid_pp": 1.34,
   "e_vs_mid_CI95_game_pp": [
    -1.56,
    4.11
   ],
   "hit_minus_mid_pp": 1.34,
   "hit_minus_mid_CI95_game_pp": [
    -1.56,
    4.11
   ]
  },
  "diff": {
   "NO_minus_YES_hit_minus_mid_pp": -1.85,
   "CI95_game_pp": [
    -6.55,
    2.91
   ]
  },
  "supported": false,
  "rule": "under lean supported iff NO-YES hit-mid CI lower >0 at >=300 legs per side and >=10 dates; else not enough",
  "evaluated": true
 },
 "note": "V-283d adds 0 cells (counted once with IDEA-283 in Exp 217). Definition of #241: research/web_scout/scout241_yes_no_side.py (near-tip YES vs NO hit-mid at mid>=0.70; CBB totals under lean NO>YES). The IN window is scout #241 own sample (in-sample)."
}
