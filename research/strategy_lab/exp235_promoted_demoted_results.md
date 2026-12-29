# Exp 235 results (2026-12-09T09:07:47-08:00), m {'m_start': 3912, 'cells': 49, 'm_new': 3961}
## VERDICTS
{
 "IDEA307": "UNDERPOWERED (PROMOTED < 30 games or BM undefined)",
 "tracker_replicates": false,
 "PROMOTED_is_driver_of_V305b": false,
 "driver_parts": {
  "promoted_share_of_vetoed": 0.0,
  "kept_minus_vetoed_full": 4.45,
  "kept_minus_vetoed_exPROMOTED": 4.44,
  "shrink_ge_50pct_or_nonpositive": false
 },
 "V307b_DEMOTED_beat_ask": {
  "placed": false,
  "tracker": false
 }
}

## PLACED (Nov 30-Dec 8; settled 1315, usable both-p 1142, p missing 173; dates {'2026-12-01': 49, '2026-12-02': 370, '2026-12-03': 389, '2026-12-04': 96, '2026-12-08': 238})
### placed arms
counts {'usable': 1142, 'PROMOTED': 1, 'DEMOTED': 135, 'OTHER': 1006, 'ask_gt_99_excluded_from_BM': 0}
- PROMOTED_opg: n 1 games 1 dates 2026-12-02..2026-12-02 n_days 1 TOO SHORT hit 100.0% ask 84.0c e +15.06c [+15.06, +15.06]
- OTHER_opg: n 158 games 158 dates 2026-12-01..2026-12-08 n_days 5 TOO SHORT hit 82.9% ask 83.3c e -1.31c [-7.11, +4.29]
- DEMOTED_opg: n 83 games 83 dates 2026-12-02..2026-12-08 n_days 4 TOO SHORT hit 80.7% ask 81.4c e -1.67c [-10.42, +6.52]
- PROMOTED_all: n 1 games 1 dates 2026-12-02..2026-12-02 n_days 1 TOO SHORT hit 100.0% ask 84.0c e +15.06c [+15.06, +15.06]
- OTHER_all: n 1006 games 158 dates 2026-12-01..2026-12-08 n_days 5 TOO SHORT hit 81.7% ask 82.3c e -1.50c [-4.64, +1.36]
- DEMOTED_all: n 135 games 83 dates 2026-12-02..2026-12-08 n_days 4 TOO SHORT hit 77.0% ask 81.4c e -5.40c [-12.26, +1.96]
- BM_PROMOTED_minus_OTHER_opg: n/a arm < 10 legs in bands
- BM_PROMOTED_minus_OTHER_all: n/a arm < 10 legs in bands
- BM_DEMOTED_minus_OTHER_opg: n 83/158 diff +0.02c CI [-11.08, 11.65] per-band {'<.80': {'n_target': 38, 'n_other': 47, 'target_e_c': 2.62, 'other_e_c': 3.78}, '.80-.86': {'n_target': 22, 'n_other': 22, 'target_e_c': -1.86, 'other_e_c': -11.3}, '.86-.92': {'n_target': 12, 'n_other': 47, 'target_e_c': -14.13, 'other_e_c': 0.12}, '.92-.99': {'n_target': 11, 'n_other': 42, 'target_e_c': -2.55, 'other_e_c': -3.38}}
- BM_DEMOTED_minus_OTHER_all: n 135/1006 diff -4.31c CI [-11.05, 3.58] per-band {'<.80': {'n_target': 56, 'n_other': 318, 'target_e_c': -4.87, 'other_e_c': -1.62}, '.80-.86': {'n_target': 45, 'n_other': 173, 'target_e_c': -8.09, 'other_e_c': 0.43}, '.86-.92': {'n_target': 18, 'n_other': 318, 'target_e_c': -5.51, 'other_e_c': -1.55}, '.92-.99': {'n_target': 16, 'n_other': 197, 'target_e_c': 0.47, 'other_e_c': -2.92}}
- per-band PROMOTED-OTHER opg: <.80: n/a arm < 10 legs; .80-.86: n/a arm < 10 legs; .86-.92: n/a arm < 10 legs; .92-.99: n/a arm < 10 legs
### overlap with V-305b (vB = cal_p-ask>=3pp)
- PROMOTED&vetoed: n=0
- PROMOTED&kept: n 1 games 1 dates 2026-12-02..2026-12-02 n_days 1 TOO SHORT hit 100.0% ask 84.0c e +15.06c [+15.06, +15.06]
- nonPROMOTED&vetoed: n 237 games 92 dates 2026-12-02..2026-12-08 n_days 4 TOO SHORT hit 72.2% ask 76.4c e -5.48c [-13.87, +2.04]
- nonPROMOTED&kept: n 904 games 152 dates 2026-12-01..2026-12-08 n_days 5 TOO SHORT hit 83.5% ask 83.7c e -1.04c [-3.82, +1.71]
- V305b_KEPT_minus_VETOED_full: n 905/237 diff +4.45c CI [-2.9, 13.5]
- V305b_KEPT_minus_VETOED_exPROMOTED: n 904/237 diff +4.44c CI [-2.9, 13.5]
- BM_PROMOTED_minus_OTHER_among_notvetoed: n/a arm < 10 legs in bands
- counts: {'vetoed': 237, 'promoted_in_vetoed': 0, 'promoted_share_of_vetoed': 0.0, 'promoted_total': 1, 'promoted_vetoed_share_of_promoted': 0.0}
### by shrink_cell
- PROMOTED|none: n 1 games 1 dates 2026-12-02..2026-12-02 n_days 1 TOO SHORT hit 100.0% ask 84.0c e +15.06c [+15.06, +15.06]
- DEMOTED|all_ge080:nhl|player_points|no|0.80-0.85: n 37 games 22 dates 2026-12-03..2026-12-08 n_days 3 TOO SHORT hit 73.0% ask 77.9c e -6.10c [-17.90, +5.82]
- DEMOTED|cbb_reliability_bucket: n 8 games 7 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 75.0% ask 76.9c e -3.09c [-40.42, +24.56]
- DEMOTED|cbb_reliability_regular: n 51 games 40 dates 2026-12-03..2026-12-08 n_days 3 TOO SHORT hit 84.3% ask 85.4c e -1.96c [-13.72, +7.20]
- DEMOTED|fallback:nba|player_assists|yes|0.80-0.85: n 2 games 1 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 100.0% ask 82.5c e +16.49c [+16.49, +16.49]
- DEMOTED|fallback:nba|player_points|yes|0.80-0.85: n 3 games 2 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 33.3% ask 80.3c e -48.10c [-76.31, -33.99]
- DEMOTED|fallback:nba|player_rebounds|yes|0.80-0.85: n 3 games 3 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 66.7% ask 80.7c e -15.08c [-78.24, +20.80]
- DEMOTED|family_bin:nba|player_rebounds|no|0.90-0.95: n 2 games 2 dates 2026-12-03..2026-12-08 n_days 2 TOO SHORT hit 100.0% ask 91.0c e +8.44c [+4.67, +12.21]
- DEMOTED|family_bin:nba|player_threes|no|0.80-0.85: n 1 games 1 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 100.0% ask 84.0c e +15.06c [+15.06, +15.06]
- DEMOTED|family_ge080:nba|player_assists|no|0.80-0.85: n 3 games 2 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 33.3% ask 84.7c e -52.24c [-84.46, +12.21]
- DEMOTED|league_bin:nba|player_points|yes|0.90-0.95: n 1 games 1 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 100.0% ask 87.0c e +12.21c [+12.21, +12.21]
- DEMOTED|league_bin:nba|player_threes|yes|0.90-0.95: n 2 games 1 dates 2026-12-08..2026-12-08 n_days 1 TOO SHORT hit 100.0% ask 92.0c e +7.48c [+7.48, +7.48]
- DEMOTED|league_ge080:nba|player_rebounds|no|0.80-0.85: n 5 games 3 dates 2026-12-03..2026-12-03 n_days 1 TOO SHORT hit 20.0% ask 81.4c e -62.45c [-81.12, -34.94]
- DEMOTED|none: n 17 games 13 dates 2026-12-02..2026-12-08 n_days 2 TOO SHORT hit 88.2% ask 75.9c e +11.08c [-4.20, +23.56]

## TRACKER (near-tip, ask>=.70; settled 6248; dates 2026-12-03..2026-12-08 n_days 6)
### tracker arms
counts {'usable': 6248, 'PROMOTED': 273, 'DEMOTED': 347, 'OTHER': 5628, 'ask_gt_99_excluded_from_BM': 0}
- PROMOTED_opg: n 25 games 25 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 88.0% ask 84.5c e +2.57c [-10.27, +14.61]
- OTHER_opg: n 311 games 311 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 83.0% ask 87.1c e -4.88c [-8.95, -1.09]
- DEMOTED_opg: n 210 games 210 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 81.4% ask 82.4c e -1.95c [-7.00, +2.96]
- PROMOTED_all: n 273 games 25 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 82.8% ask 84.5c e -2.63c [-6.74, +1.47]
- OTHER_all: n 5628 games 311 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 86.4% ask 86.8c e -1.13c [-2.36, -0.01]
- DEMOTED_all: n 347 games 210 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 79.8% ask 80.9c e -2.08c [-6.35, +1.98]
- BM_PROMOTED_minus_OTHER_opg: n 25/311 diff +9.26c CI [-8.11, 24.39] per-band {'.70-.80': {'n_target': 0, 'n_other': 64, 'target_e_c': None, 'other_e_c': -9.11}, '.80-.86': {'n_target': 16, 'n_other': 49, 'target_e_c': 3.93, 'other_e_c': -10.03}, '.86-.92': {'n_target': 9, 'n_other': 88, 'target_e_c': 0.15, 'other_e_c': -0.76}, '.92-.99': {'n_target': 0, 'n_other': 110, 'target_e_c': None, 'other_e_c': -3.43}}
- BM_PROMOTED_minus_OTHER_all: n 273/5628 diff -1.83c CI [-6.64, 2.63] per-band {'.70-.80': {'n_target': 0, 'n_other': 1181, 'target_e_c': None, 'other_e_c': -0.81}, '.80-.86': {'n_target': 186, 'n_other': 973, 'target_e_c': -3.16, 'other_e_c': -0.7}, '.86-.92': {'n_target': 80, 'n_other': 1538, 'target_e_c': -2.12, 'other_e_c': -0.95}, '.92-.99': {'n_target': 7, 'n_other': 1936, 'target_e_c': 5.61, 'other_e_c': -1.68}}
- BM_DEMOTED_minus_OTHER_opg: n 210/311 diff +4.61c CI [-3.12, 12.13] per-band {'.70-.80': {'n_target': 95, 'n_other': 64, 'target_e_c': -4.94, 'other_e_c': -9.11}, '.80-.86': {'n_target': 37, 'n_other': 49, 'target_e_c': 2.63, 'other_e_c': -10.03}, '.86-.92': {'n_target': 47, 'n_other': 88, 'target_e_c': -3.73, 'other_e_c': -0.76}, '.92-.99': {'n_target': 31, 'n_other': 110, 'target_e_c': 4.46, 'other_e_c': -3.43}}
- BM_DEMOTED_minus_OTHER_all: n 347/5628 diff -1.17c CI [-5.65, 3.12] per-band {'.70-.80': {'n_target': 197, 'n_other': 1181, 'target_e_c': -4.65, 'other_e_c': -0.81}, '.80-.86': {'n_target': 53, 'n_other': 973, 'target_e_c': 6.81, 'other_e_c': -0.7}, '.86-.92': {'n_target': 58, 'n_other': 1538, 'target_e_c': -2.74, 'other_e_c': -0.95}, '.92-.99': {'n_target': 39, 'n_other': 1936, 'target_e_c': -0.24, 'other_e_c': -1.68}}
### by cal_method
- PROMOTED|alt_ladder_v1.leg_prob: n 273 games 25 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 82.8% ask 84.5c e -2.63c [-6.74, +1.47]
- DEMOTED|alt_ladder_v1.leg_prob: n 136 games 51 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 73.5% ask 75.6c e -3.33c [-11.52, +4.12]
- DEMOTED|cbb_rel:moneyline: n 16 games 16 dates 2026-12-03..2026-12-08 n_days 4 TOO SHORT hit 81.2% ask 80.6c e -0.38c [-21.87, +15.98]
- DEMOTED|cbb_rel:synthetic_alt_spread: n 195 games 154 dates 2026-12-03..2026-12-08 n_days 6 TOO SHORT hit 84.1% ask 84.6c e -1.35c [-6.22, +3.47]
### scout #245 composition (counts)
{'raised_gt3pp': 1019, 'by_cal_method': {'alt_ladder_v1.leg_prob': 968, 'cbb_rel:synthetic_alt_total': 51}, 'alt_ladder_v1_share': 0.95, 'PROMOTED_share_of_raised': 0.2434, 'games_raised': 86}
