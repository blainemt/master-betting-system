# Exp 248 results: Scout #251 leg reuse, independent backfill legs (n 1209)
VERDICT: INCONCLUSIVE (UNDERPOWERED)

- A: {"label": "A ask<.80 reuse>=3", "n": 61, "games": 50, "dates": 12, "date_min": "2026-10-04", "date_max": "2026-11-28", "hit": 54.1, "ask": 65.7, "hit_minus_ask_pp": -11.61, "ci95_game": [-24.88, 1.27], "ci95_date": [-25.47, -0.6], "e_ask_c": -13.13}
- A_ref_reuse1: {"label": "ref ask<.80 reuse=1", "n": 560, "games": 287, "dates": 39, "date_min": "2026-10-03", "date_max": "2026-12-01", "hit": 61.07, "ask": 63.78, "hit_minus_ask_pp": -2.71, "ci95_game": [-6.85, 1.52], "ci95_date": [-6.54, 2.81], "e_ask_c": -4.24}
- B: {"label": "B contrast reuse>=3 - reuse=1, ask<.80", "n_a": 61, "n_b": 560, "contrast_pp": -8.9, "ci95_game": [-22.57, 4.46], "ci95_date": [-22.92, 1.92]}
- C: {"label": "C ask<.80 reuse>=4 (scout cell)", "n": 13, "games": 13, "dates": 4, "date_min": "2026-10-17", "date_max": "2026-11-28", "hit": 61.54, "ask": 73.31, "hit_minus_ask_pp": -11.77, "ci95_game": [-41.62, 13.23], "ci95_date": [-20.0, 1.87], "e_ask_c": -13.12}
- descriptive:
  - {"label": "lt80 reuse=1", "n": 560, "games": 287, "dates": 39, "date_min": "2026-10-03", "date_max": "2026-12-01", "hit": 61.07, "ask": 63.78, "hit_minus_ask_pp": -2.71, "ci95_game": [-6.96, 1.51], "ci95_date": [-6.49, 2.32], "e_ask_c": -4.24}
  - {"label": "lt80 reuse=2", "n": 109, "games": 89, "dates": 22, "date_min": "2026-10-04", "date_max": "2026-11-30", "hit": 53.21, "ask": 63.49, "hit_minus_ask_pp": -10.28, "ci95_game": [-19.48, -1.1], "ci95_date": [-24.72, 3.27], "e_ask_c": -11.82}
  - {"label": "lt80 reuse=3", "n": 48, "games": 40, "dates": 12, "date_min": "2026-10-04", "date_max": "2026-11-28", "hit": 52.08, "ask": 63.65, "hit_minus_ask_pp": -11.56, "ci95_game": [-26.41, 2.83], "ci95_date": [-27.57, 2.54], "e_ask_c": -13.13}
  - {"label": "lt80 reuse=4+", "n": 13, "games": 13, "dates": 4, "date_min": "2026-10-17", "date_max": "2026-11-28", "hit": 61.54, "ask": 73.31, "hit_minus_ask_pp": -11.77, "ci95_game": [-37.77, 13.31], "ci95_date": [-20.0, 1.87], "e_ask_c": -13.12}
  - {"label": "ge80 reuse=1", "n": 342, "games": 112, "dates": 22, "date_min": "2026-10-03", "date_max": "2026-11-29", "hit": 84.5, "ask": 87.86, "hit_minus_ask_pp": -3.35, "ci95_game": [-7.6, 0.62], "ci95_date": [-5.99, 2.96], "e_ask_c": -4.08}
  - {"label": "ge80 reuse=2", "n": 103, "games": 48, "dates": 13, "date_min": "2026-10-10", "date_max": "2026-11-29", "hit": 85.44, "ask": 88.88, "hit_minus_ask_pp": -3.45, "ci95_game": [-11.79, 3.47], "ci95_date": [-25.71, 4.53], "e_ask_c": -4.12}
  - {"label": "ge80 reuse=3", "n": 26, "games": 24, "dates": 9, "date_min": "2026-10-16", "date_max": "2026-11-28", "hit": 92.31, "ask": 87.31, "hit_minus_ask_pp": 5.0, "ci95_game": [-6.39, 12.96], "ci95_date": [-6.06, 11.5], "e_ask_c": 4.24}
  - {"label": "ge80 reuse=4+", "n": 8, "games": 8, "dates": 4, "date_min": "2026-10-16", "date_max": "2026-11-28", "hit": 50.0, "ask": 86.25, "hit_minus_ask_pp": -36.25, "ci95_game": [-72.62, -0.25], "ci95_date": [-86.5, -0.57], "e_ask_c": -37.07}
- spec curve: {"n": 15, "neg": 14, "neg_ci_clear": 1, "rng": [-12.08, 2.44]}
  - k>=2 cut<0.75 all: -8.49 [-18.31, 0.9] n_a 136
  - k>=2 cut<0.75 exNFLCFB: -4.6 [-23.64, 11.66] n_a 34
  - k>=2 cut<0.8 all: -8.05 [-16.33, 0.06] n_a 170
  - k>=2 cut<0.8 exNFLCFB: -4.55 [-18.95, 9.01] n_a 43
  - k>=2 cut<0.85 all: -8.71 [-16.1, -1.25] n_a 201
  - k>=2 cut<0.85 exNFLCFB: -5.94 [-19.0, 6.13] n_a 59
  - k>=3 cut<0.75 all: -7.38 [-22.85, 8.37] n_a 50
  - k>=3 cut<0.75 exNFLCFB: -0.52 [-29.13, 23.73] n_a 15
  - k>=3 cut<0.8 all: -8.9 [-22.84, 4.43] n_a 61
  - k>=3 cut<0.8 exNFLCFB: -0.09 [-26.96, 25.02] n_a 15
  - k>=3 cut<0.85 all: -9.94 [-22.84, 2.41] n_a 69
  - k>=3 cut<0.85 exNFLCFB: 2.44 [-22.17, 23.67] n_a 17
  - k>=4 cut<0.75 all: -0.42 [-49.22, 37.87] n_a 6
  - k>=4 cut<0.75 exNFLCFB: None None n_a 0
  - k>=4 cut<0.8 all: -9.06 [-39.78, 18.0] n_a 13
  - k>=4 cut<0.8 exNFLCFB: None None n_a 0
  - k>=4 cut<0.85 all: -12.08 [-39.68, 14.32] n_a 15
  - k>=4 cut<0.85 exNFLCFB: None None n_a 0

## Post-hoc (NOT in the spec, exploratory)
- Sport mix of A (ask<.80, reuse>=3): NFL 25 (-5.8pp), CFB 21 (-23.9), NBA 11 (-18.3), NHL 3 (+31.7), CBB 1. Reference reuse=1: CFB 104 (-1.7), NFL 187 (-1.5), NHL 132 (-3.5), NBA 137 (-4.4).
- Sport-stratified contrast (A minus reuse=1 within sport, weighted by A counts, 60 legs with a same-sport reference): -10.38pp. So the contrast is not just NFL/CFB mix, but the exNFLCFB spec-curve cells have n 15 and CIs of about +/-25pp.
