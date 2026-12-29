# Exp 246 (2026-12-09T11:05:42-08:00) scout249 proj_min back-check; cells 20
counts {'unjoined_player': 361, 'prediction_generated_after_start': 21, 'settled_universe': 6077, 'joined': 5695}
VERDICT {'primary': 'INCONCLUSIVE', 'freeze_forward_shadow': False}

- bins_hit_minus_mid_pp [0,24): {"label": "proj_min [0,24) hit-mid", "n": 860, "n_games": 209, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "flag": "ok", "hit": 0.8779, "mid": 0.8612, "ask": 0.8867, "mean_proj_min": 21.12, "value": 1.67, "CI95_game": [-0.61, 3.88], "CI95_date": [-1.05, 4.6]}
- bins_hit_minus_mid_pp [24,30): {"label": "proj_min [24,30) hit-mid", "n": 1694, "n_games": 225, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "flag": "ok", "hit": 0.8937, "mid": 0.8648, "ask": 0.8887, "mean_proj_min": 27.5, "value": 2.9, "CI95_game": [1.37, 4.38], "CI95_date": [0.94, 4.75]}
- bins_hit_minus_mid_pp [30,34): {"label": "proj_min [30,34) hit-mid", "n": 2457, "n_games": 227, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "flag": "ok", "hit": 0.8893, "mid": 0.8719, "ask": 0.8952, "mean_proj_min": 31.98, "value": 1.74, "CI95_game": [0.18, 3.19], "CI95_date": [0.43, 3.08]}
- bins_hit_minus_mid_pp [34,inf): {"label": "proj_min [34,inf) hit-mid", "n": 684, "n_games": 124, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "flag": "ok", "hit": 0.8933, "mid": 0.872, "ask": 0.8945, "mean_proj_min": 35.25, "value": 2.13, "CI95_game": [-0.68, 4.9], "CI95_date": [-0.5, 4.77]}
- e_at_ask_c 34+: {"label": "34+ e at ask", "n": 684, "n_games": 124, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "flag": "ok", "hit": 0.8933, "mid": 0.872, "ask": 0.8945, "mean_proj_min": 35.25, "value": -0.77, "CI95_game": [-3.55, 1.94], "CI95_date": [-3.44, 1.87]}
- e_at_ask_c rest: {"label": "rest e at ask", "n": 5011, "n_games": 229, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "flag": "ok", "hit": 0.8888, "mid": 0.8677, "ask": 0.8916, "mean_proj_min": 28.6, "value": -0.93, "CI95_game": [-1.99, 0.02], "CI95_date": [-1.96, 0.08]}
- PRIMARY: {"label": "34+ minus rest hit-mid", "n_a": 684, "n_b": 5011, "n_games": 229, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "diff": 0.01, "CI95_game": [-3.01, 2.98], "CI95_date": [-2.97, 3.09]}
- e contrast: {"label": "34+ minus rest e at ask", "n_a": 684, "n_b": 5011, "n_games": 229, "date_min": "2026-10-28", "date_max": "2026-12-01", "n_days": 31, "diff": 0.17, "CI95_game": [-2.83, 3.05], "CI95_date": [-2.8, 3.16]}
- spec curve: same-sign 0.083, CI-clear 0.0, freeze-worthy False
  - th32 <= 3h all4: n 1878/3670 diff -0.6 game [-2.5, 1.25] date [-2.42, 1.15]
  - th32 <= 3h pts_reb_ast: n 1522/2960 diff -0.9 game [-2.99, 1.09] date [-2.76, 0.79]
  - th32 <= 6h all4: n 1915/3780 diff -0.34 game [-2.29, 1.42] date [-2.13, 1.43]
  - th32 <= 6h pts_reb_ast: n 1551/3050 diff -0.64 game [-2.73, 1.32] date [-2.48, 1.15]
  - th34 <= 3h all4: n 675/4873 diff -0.16 game [-3.14, 2.89] date [-3.21, 3.02]
  - th34 <= 3h pts_reb_ast: n 537/3945 diff -1.2 game [-4.42, 2.07] date [-4.51, 2.35]
  - th34 <= 6h all4: n 684/5011 diff 0.01 game [-3.01, 2.98] date [-2.97, 3.09]
  - th34 <= 6h pts_reb_ast: n 543/4058 diff -1.02 game [-4.37, 2.26] date [-4.37, 2.64]
  - th36 <= 3h all4: n 154/5394 diff -1.6 game [-7.89, 4.0] date [-6.81, 3.15]
  - th36 <= 3h pts_reb_ast: n 119/4363 diff -2.06 game [-9.52, 4.42] date [-8.06, 3.53]
  - th36 <= 6h all4: n 158/5537 diff -1.3 game [-7.2, 4.29] date [-6.12, 3.6]
  - th36 <= 6h pts_reb_ast: n 122/4479 diff -1.73 game [-8.51, 4.64] date [-7.44, 4.17]
