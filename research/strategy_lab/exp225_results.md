# Exp 225 results (IDEA-295, dose-response on Scout #236), run 2026-12-09T04:08:23-08:00
Spec exp225_SPEC_idea295.md (hash in exp225_SHA256.txt). Paper only. Window ('2026-12-03', '2026-12-08'), settled legs only. Barred Nov 28-29: no tracker data exists there.

Tracker: {'n_rows_used': 71525, 'n_unique_legs_early': 8391, 'n_unique_legs_late': 7097, 'n_legs_both_quotes_narrow': 2139}; settled window legs (all late asks) 2109

## #236 dedupe / clustering check (scout236 definition, all settled)
```
{
 "unique_legs_with_both_quotes": 2139,
 "settled": 2109,
 "log_rows_used": 71525,
 "rows_per_unique_early_leg": 8.52,
 "faded<=-4 ask>=0.70": {
  "n": 88,
  "n_games": 37,
  "legs_per_game": 2.38,
  "hit_minus_mid_pp": 13.03,
  "se_iid_pp": 2.88,
  "se_game_clustered_pp": 2.8,
  "design_effect_se_ratio": 0.97,
  "CI95_game_pp": [
   7.35,
   18.32
  ],
  "tickers_with_both_sides": 0,
  "n_dates": 6,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08"
 },
 "steamed>=+4 ask>=0.70": {
  "n": 95,
  "n_games": 41,
  "legs_per_game": 2.32,
  "hit_minus_mid_pp": -4.27,
  "se_iid_pp": 4.26,
  "se_game_clustered_pp": 5.48,
  "design_effect_se_ratio": 1.29,
  "CI95_game_pp": [
   -15.02,
   6.48
  ],
  "tickers_with_both_sides": 0,
  "n_dates": 6,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08"
 },
 "faded<=-4 all asks": {
  "n": 121,
  "n_games": 51,
  "legs_per_game": 2.37,
  "hit_minus_mid_pp": 8.36,
  "se_iid_pp": 3.51,
  "se_game_clustered_pp": 4.1,
  "design_effect_se_ratio": 1.17,
  "CI95_game_pp": [
   -0.45,
   15.63
  ],
  "tickers_with_both_sides": 0,
  "n_dates": 6,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08"
 }
}
```

## PRIMARY
### late ask [0.70,0.99), Dec 3-8
date_min 2026-12-03, date_max 2026-12-08, n_days 6, n 1895, n_games 188 -> TOO SHORT (n_days<14)

| bin | n | games | hit | late mid c | late ask c | e at ask after fees, c [95% game CI] | e vs mid, pp [95% game CI] |
|---|---|---|---|---|---|---|---|
| B1 d<=-6 | 23 | 13 | 100.0% | 77.4 | 78.0 | +20.78 [+19.13, +22.74] | +22.63 [+20.89, +24.71] |
| B2 -6<d<=-4 | 65 | 32 | 89.2% | 79.6 | 80.4 | +7.77 [+0.80, +14.60] | +9.63 [+2.65, +16.52] |
| B3 -4<d<=-2 | 210 | 70 | 80.5% | 81.7 | 82.5 | -3.05 [-9.26, +2.58] | -1.26 [-7.48, +4.34] |
| B4 flat -2<d<+2 | 1260 | 151 | 85.9% | 85.1 | 86.0 | -0.91 [-2.68, +1.14] | +0.79 [-0.98, +2.84] |
| B5 +2<=d<+4 | 242 | 66 | 79.3% | 83.1 | 83.9 | -5.50 [-10.53, -0.35] | -3.79 [-8.78, +1.34] |
| B6 +4<=d<+6 | 70 | 35 | 75.7% | 82.5 | 83.4 | -8.65 [-23.31, +3.39] | -6.81 [-21.46, +5.15] |
| B7 d>=+6 | 25 | 17 | 84.0% | 81.2 | 82.0 | +1.04 [-9.64, +17.20] | +2.82 [-7.76, +18.80] |
| POOL fade4+ (B1+B2) | 88 | 37 | 92.0% | 79.0 | 79.8 | +11.17 [+5.54, +16.41] | +13.03 [+7.35, +18.32] |
| POOL fade2-4 (B3) | 210 | 70 | 80.5% | 81.7 | 82.5 | -3.05 [-9.26, +2.58] | -1.26 [-7.48, +4.34] |
| POOL flat (B4) | 1260 | 151 | 85.9% | 85.1 | 86.0 | -0.91 [-2.68, +1.14] | +0.79 [-0.98, +2.84] |
| POOL steam4+ (B6+B7) | 95 | 41 | 77.9% | 82.2 | 83.0 | -6.10 [-16.86, +4.62] | -4.27 [-15.02, +6.48] |
| ALL | 1895 | 188 | 84.3% | 84.0 | 84.9 | -1.43 [-3.27, +0.21] | +0.29 [-1.55, +1.95] |

Slope (OLS e cents per 1c of drift, drift clipped +-10c, game-bootstrap CI): -1.1401 [-1.8640, -0.2693]; slope vs mid (pp per c): -1.1470 [-1.8750, -0.2773]; Spearman bins -0.607
Ordering flat < fade2-4 < fade4+: {'e_flat_c': -0.91, 'e_fade2_4_c': -3.05, 'e_fade4plus_c': 11.17, 'holds': False}
B3 minus flat (c): {'diff': -2.14, 'CI95_game': [-8.62, 3.47], 'exp156_prior': '-0.85c [-2.47, +0.74] (2c fallers vs flat; not like-for-like: different window and price band)'}
fade4+ minus flat (c): {'diff': 12.08, 'CI95_game': [5.97, 17.99]}
**Verdict rule: NOT SUPPORTED** (n_days 6: TOO SHORT); faded bin e>0 with CI lower>0 at ask: True

## Injury tag (fade 4c+ legs, late ask >=0.70)
```
{
 "tagged": {
  "n": 0
 },
 "untagged": {
  "n": 72,
  "n_games": 23,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08",
  "n_days": 6,
  "flag": "TOO SHORT (n_days<14)",
  "hit": 0.9306,
  "late_mid": 0.7974,
  "late_ask": 0.8051,
  "e_ask_c": 11.47,
  "e_ask_CI95_game_c": [
   6.35,
   16.84
  ],
  "e_vs_mid_pp": 13.32,
  "e_vs_mid_CI95_game_pp": [
   8.22,
   18.71
  ]
 },
 "no_data": {
  "n": 16,
  "n_games": 14,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08",
  "n_days": 4,
  "flag": "TOO SHORT (n_days<14)",
  "hit": 0.875,
  "late_mid": 0.7578,
  "late_ask": 0.7644,
  "e_ask_c": 9.82,
  "e_ask_CI95_game_c": [
   -9.35,
   23.29
  ],
  "e_vs_mid_pp": 11.72,
  "e_vs_mid_CI95_game_pp": [
   -7.47,
   25.29
  ]
 }
}
{
 "player_props": {
  "n": 72,
  "n_games": 23,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08",
  "n_days": 6,
  "flag": "TOO SHORT (n_days<14)",
  "hit": 0.9306,
  "late_mid": 0.7974,
  "late_ask": 0.8051,
  "e_ask_c": 11.47,
  "e_ask_CI95_game_c": [
   6.35,
   16.84
  ],
  "e_vs_mid_pp": 13.32,
  "e_vs_mid_CI95_game_pp": [
   8.22,
   18.71
  ]
 },
 "team_markets": {
  "n": 16,
  "n_games": 14,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08",
  "n_days": 4,
  "flag": "TOO SHORT (n_days<14)",
  "hit": 0.875,
  "late_mid": 0.7578,
  "late_ask": 0.7644,
  "e_ask_c": 9.82,
  "e_ask_CI95_game_c": [
   -9.35,
   23.29
  ],
  "e_vs_mid_pp": 11.72,
  "e_vs_mid_CI95_game_pp": [
   -7.47,
   25.29
  ]
 }
}
```

## V-295a
```
{
 "removed": {
  "n": 63,
  "n_games": 33,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08",
  "n_days": 6,
  "flag": "TOO SHORT (n_days<14)",
  "hit": 0.7937,
  "late_mid": 0.8617,
  "late_ask": 0.8714,
  "e_ask_c": -8.54,
  "e_ask_CI95_game_c": [
   -22.54,
   3.6
  ],
  "e_vs_mid_pp": -6.81,
  "e_vs_mid_CI95_game_pp": [
   -20.8,
   5.32
  ]
 },
 "kept": {
  "n": 1325,
  "n_games": 159,
  "date_min": "2026-12-03",
  "date_max": "2026-12-08",
  "n_days": 6,
  "flag": "TOO SHORT (n_days<14)",
  "hit": 0.8808,
  "late_mid": 0.878,
  "late_ask": 0.8871,
  "e_ask_c": -1.31,
  "e_ask_CI95_game_c": [
   -3.15,
   0.56
  ],
  "e_vs_mid_pp": 0.28,
  "e_vs_mid_CI95_game_pp": [
   -1.58,
   2.13
  ]
 },
 "removed_minus_kept_c": {
  "diff": -7.23,
  "CI95_game": [
   -21.96,
   5.51
  ]
 },
 "supported": false
}
```

## V-295b NHL points
### NHL player_points, late ask [0.70,0.99)
date_min 2026-12-03, date_max 2026-12-08, n_days 6, n 258, n_games 38 -> TOO SHORT (n_days<14)

| bin | n | games | hit | late mid c | late ask c | e at ask after fees, c [95% game CI] | e vs mid, pp [95% game CI] |
|---|---|---|---|---|---|---|---|
| B1 d<=-6 | 0 | | | | | | | |
| B2 -6<d<=-4 | 5 | 5 | 100.0% | 78.9 | 79.6 | +19.31 [+12.59, +26.02] | +21.10 [+14.20, +28.00] |
| B3 -4<d<=-2 | 38 | 20 | 76.3% | 81.8 | 82.5 | -7.18 [-24.46, +6.92] | -5.47 [-22.69, +8.72] |
| B4 flat -2<d<+2 | 205 | 37 | 84.9% | 82.7 | 83.5 | +0.42 [-6.49, +6.78] | +2.20 [-4.77, +8.56] |
| B5 +2<=d<+4 | 9 | 9 | 66.7% | 79.8 | 80.4 | -14.83 [-46.68, +13.62] | -13.17 [-44.78, +14.94] |
| B6 +4<=d<+6 | 1 | 1 | 100.0% | 83.5 | 84.0 | +15.06 [+15.06, +15.06] | +16.50 [+16.50, +16.50] |
| B7 d>=+6 | 0 | | | | | | | |
| POOL fade4+ (B1+B2) | 5 | 5 | 100.0% | 78.9 | 79.6 | +19.31 [+12.59, +26.02] | +21.10 [+14.20, +28.00] |
| POOL fade2-4 (B3) | 38 | 20 | 76.3% | 81.8 | 82.5 | -7.18 [-24.46, +6.92] | -5.47 [-22.69, +8.72] |
| POOL flat (B4) | 205 | 37 | 84.9% | 82.7 | 83.5 | +0.42 [-6.49, +6.78] | +2.20 [-4.77, +8.56] |
| POOL steam4+ (B6+B7) | 1 | 1 | 100.0% | 83.5 | 84.0 | +15.06 [+15.06, +15.06] | +16.50 [+16.50, +16.50] |
| ALL | 258 | 38 | 83.3% | 82.4 | 83.2 | -0.81 [-6.59, +4.84] | +0.95 [-4.85, +6.63] |

Slope (OLS e cents per 1c of drift, drift clipped +-10c, game-bootstrap CI): -2.1832 [-5.7349, +1.1340]; slope vs mid (pp per c): -2.1869 [-5.7538, +1.1514]; Spearman bins -0.8
Ordering flat < fade2-4 < fade4+: {'e_flat_c': 0.42, 'e_fade2_4_c': -7.18, 'e_fade4plus_c': 19.31, 'holds': False}
B3 minus flat (c): {'diff': -7.6, 'CI95_game': [-25.02, 7.58], 'exp156_prior': '-0.85c [-2.47, +0.74] (2c fallers vs flat; not like-for-like: different window and price band)'}
fade4+ minus flat (c): {'diff': 18.89, 'CI95_game': [9.93, 28.8]}
**Verdict rule: NOT SUPPORTED** (n_days 6: TOO SHORT); faded bin e>0 with CI lower>0 at ask: True

## Context: all late asks
### late ask <0.99 (context)
date_min 2026-12-03, date_max 2026-12-08, n_days 6, n 2082, n_games 208 -> TOO SHORT (n_days<14)

| bin | n | games | hit | late mid c | late ask c | e at ask after fees, c [95% game CI] | e vs mid, pp [95% game CI] |
|---|---|---|---|---|---|---|---|
| B1 d<=-6 | 39 | 19 | 89.7% | 69.4 | 70.0 | +18.40 [+5.92, +26.37] | +20.37 [+7.86, +28.34] |
| B2 -6<d<=-4 | 82 | 45 | 78.0% | 75.4 | 76.1 | +0.71 [-8.58, +8.74] | +2.64 [-6.65, +10.70] |
| B3 -4<d<=-2 | 246 | 79 | 77.2% | 78.8 | 79.6 | -3.39 [-9.07, +2.00] | -1.54 [-7.22, +3.85] |
| B4 flat -2<d<+2 | 1350 | 160 | 83.9% | 83.6 | 84.5 | -1.49 [-3.37, +0.47] | +0.25 [-1.68, +2.22] |
| B5 +2<=d<+4 | 257 | 71 | 77.8% | 81.9 | 82.7 | -5.82 [-11.19, -0.91] | -4.07 [-9.41, +0.79] |
| B6 +4<=d<+6 | 78 | 40 | 73.1% | 80.5 | 81.4 | -9.28 [-22.33, +1.24] | -7.40 [-20.54, +3.09] |
| B7 d>=+6 | 30 | 21 | 80.0% | 77.6 | 78.4 | +0.53 [-11.30, +15.40] | +2.38 [-9.36, +17.22] |
| POOL fade4+ (B1+B2) | 121 | 51 | 81.8% | 73.5 | 74.2 | +6.41 [-2.38, +13.70] | +8.36 [-0.45, +15.63] |
| POOL fade2-4 (B3) | 246 | 79 | 77.2% | 78.8 | 79.6 | -3.39 [-9.07, +2.00] | -1.54 [-7.22, +3.85] |
| POOL flat (B4) | 1350 | 160 | 83.9% | 83.6 | 84.5 | -1.49 [-3.37, +0.47] | +0.25 [-1.68, +2.22] |
| POOL steam4+ (B6+B7) | 108 | 49 | 75.0% | 79.7 | 80.5 | -6.56 [-17.83, +2.77] | -4.69 [-15.95, +4.62] |
| ALL | 2082 | 208 | 81.8% | 82.0 | 82.9 | -2.05 [-3.88, -0.41] | -0.28 [-2.11, +1.35] |

Slope (OLS e cents per 1c of drift, drift clipped +-10c, game-bootstrap CI): -1.0627 [-1.8970, -0.0277]; slope vs mid (pp per c): -1.0755 [-1.9063, -0.0358]; Spearman bins -0.607
Ordering flat < fade2-4 < fade4+: {'e_flat_c': -1.49, 'e_fade2_4_c': -3.39, 'e_fade4plus_c': 6.41, 'holds': False}
B3 minus flat (c): {'diff': -1.91, 'CI95_game': [-7.92, 3.57], 'exp156_prior': '-0.85c [-2.47, +0.74] (2c fallers vs flat; not like-for-like: different window and price band)'}
fade4+ minus flat (c): {'diff': 7.9, 'CI95_game': [-1.82, 15.61]}
**Verdict rule: NOT SUPPORTED** (n_days 6: TOO SHORT); faded bin e>0 with CI lower>0 at ask: False

## Mix by bin
```
{
 "B1": {
  "ncaab/spread": 1,
  "ncaab/total": 4,
  "nba/player_rebounds": 3,
  "nba/player_points": 6,
  "nba/player_assists": 7,
  "ncaab/moneyline": 1,
  "nba/player_threes": 1
 },
 "B2": {
  "ncaab/spread": 5,
  "ncaab/total": 4,
  "nba/player_points": 22,
  "nba/player_assists": 13,
  "nba/player_rebounds": 8,
  "nba/player_threes": 7,
  "ncaab/moneyline": 1,
  "nhl/player_points": 5
 },
 "B3": {
  "ncaab/moneyline": 5,
  "ncaab/spread": 20,
  "ncaab/total": 14,
  "nba/player_points": 34,
  "nba/player_rebounds": 35,
  "nba/player_assists": 20,
  "nba/player_threes": 44,
  "nhl/player_points": 38
 },
 "B4": {
  "ncaab/moneyline": 19,
  "ncaab/spread": 112,
  "ncaab/total": 57,
  "nba/player_points": 225,
  "nba/player_rebounds": 183,
  "nba/player_assists": 142,
  "nba/player_threes": 317,
  "nhl/player_points": 205
 },
 "B5": {
  "ncaab/spread": 34,
  "ncaab/total": 12,
  "nba/player_points": 66,
  "nba/player_rebounds": 50,
  "nba/player_assists": 21,
  "nba/player_threes": 41,
  "nhl/player_points": 9,
  "ncaab/moneyline": 9
 },
 "B6": {
  "ncaab/spread": 14,
  "ncaab/total": 9,
  "nba/player_points": 11,
  "nba/player_threes": 14,
  "nba/player_rebounds": 10,
  "nba/player_assists": 10,
  "ncaab/moneyline": 1,
  "nhl/player_points": 1
 },
 "B7": {
  "ncaab/spread": 3,
  "ncaab/moneyline": 3,
  "nba/player_assists": 6,
  "nba/player_rebounds": 5,
  "nba/player_points": 5,
  "nba/player_threes": 3
 }
}
```
