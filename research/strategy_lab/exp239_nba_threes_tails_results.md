# Exp 239 (2026-12-09T09:37:41-08:00) Scout #247 NBA threes tails, Oct 21-Dec 2 ladder snapshots, last snapshot 0<lead<=6h
counts {'candidate_sides': 23052, 'no_yes_no_result_scalar_or_unknown': 865, 'settled_sides': 22187}; snapshot tickers 49828

- threes YES low rung (1+): n 1067 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 87.4% mid 85.8 ask 88.0c | hit-mid +1.58pp game [-0.5, 3.59] date [0.01, 3.21] | e -1.43c game [-3.53, 0.55] date [-3.01, 0.21]
- threes NO (scout: all rungs): n 5137 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 89.7% mid 90.6 ask 92.6c | hit-mid -0.90pp game [-1.74, -0.01] date [-1.85, 0.04] | e -3.29c game [-4.16, -2.4] date [-4.25, -2.3]
- control points YES: n 1166 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 87.2% mid 85.6 ask 87.2c | hit-mid +1.58pp game [-0.4, 3.62] date [-0.41, 3.48] | e -0.78c game [-2.72, 1.2] date [-2.73, 1.09]
- control points NO: n 3831 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 89.3% mid 89.0 ask 90.6c | hit-mid +0.28pp game [-0.64, 1.22] date [-0.66, 1.23] | e -1.87c game [-2.81, -0.92] date [-2.77, -0.96]
- control rebounds YES: n 2427 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 90.4% mid 87.4 ask 90.2c | hit-mid +3.07pp game [1.77, 4.32] date [1.58, 4.55] | e -0.35c game [-1.62, 0.9] date [-1.79, 1.06]
- control rebounds NO: n 3662 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 89.6% mid 89.1 ask 91.0c | hit-mid +0.51pp game [-0.56, 1.57] date [-0.54, 1.61] | e -1.97c game [-3.05, -0.9] date [-3.08, -0.77]
- control assists YES: n 1337 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 90.0% mid 87.8 ask 90.5c | hit-mid +2.27pp game [0.58, 3.86] date [0.87, 3.84] | e -1.02c game [-2.72, 0.56] date [-2.34, 0.52]
- control assists NO: n 3480 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 90.4% mid 90.6 ask 92.5c | hit-mid -0.21pp game [-1.19, 0.73] date [-1.33, 0.69] | e -2.52c game [-3.49, -1.58] date [-3.55, -1.62]
- sensitivity threes YES rung <=2: n 1141 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 87.1% mid 85.6 ask 87.8c | hit-mid +1.54pp game [-0.58, 3.52] date [-0.18, 3.32] | e -1.43c game [-3.53, 0.54] date [-3.2, 0.36]
- sensitivity threes NO on highest rung for that player: n 2729 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 93.1% mid 93.3 ask 95.1c | hit-mid -0.15pp game [-1.05, 0.72] date [-1.13, 0.81] | e -2.30c game [-3.2, -1.41] date [-3.3, -1.27]
- descriptive threes YES all rungs: n 1147 games 241 dates 2026-10-21..2026-12-01 n_days 33  hit 87.0% mid 85.6 ask 87.8c | hit-mid +1.45pp game [-0.64, 3.46] date [-0.35, 3.33] | e -1.52c game [-3.56, 0.5] date [-3.3, 0.35]

VERDICT {"rule": "KILL if either threes side has hit minus mid point estimate <= 0", "verdict": "KILLED", "yes_hit_minus_mid": 1.58, "no_hit_minus_mid": -0.9, "shrunk_check": {"threes_YES": {"game_lower_CI_pp": -0.5, "date_lower_CI_pp": 0.01, "lower_CI_exceeds_plus1pp_game": false, "lower_CI_exceeds_plus1pp_date": false}, "threes_NO": {"game_lower_CI_pp": -1.74, "date_lower_CI_pp": -1.85, "lower_CI_exceeds_plus1pp_game": false, "lower_CI_exceeds_plus1pp_date": false}}}
m {'m_start': 4008, 'cells': 10, 'm_new': 4018}

Note on missing results: 865 candidate sides had no yes/no result; all 865 are Kalshi 'scalar' (finalized, result scalar; DNP fair-price settlements, see BUG-019): 855 from the exp229/exp230 caches and 10 confirmed by fresh public GETs. None are unfetched (the prewarm ran to completion), so they are correctly excluded, not voids created by the 400-GET cap.
