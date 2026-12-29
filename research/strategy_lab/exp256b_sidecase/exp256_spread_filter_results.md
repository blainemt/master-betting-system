# Exp 256 (2026-12-09T13:10:39-08:00) spread<=2c filter on placed legs (no leg_grades); cells 130; verdict NOT PASS: no ledger
{"tickets": {"n": 334, "by_src": {"backfill": 225, "jsonl_row": 3, "receipt": 97, "placed_file": 9}, "with_time": 334}, "legs": {"counts": {"no_or_extreme_ask": 153, "spread_unknown": 1622, "unsettled_or_scalar": 38, "spread_known": 3639}, "n_unique_settled": 5261, "n_known": 3639, "spread_src": {"unknown:": 1622, "obs:snapshots": 2498, "receipt:": 1091, "obs:recorder": 50}, "known_by_sport": {"nba": 1795, "nhl": 943, "nfl": 445, "cbb": 456}, "all_by_sport": {"cfb": 278, "nfl": 924, "nhl": 1329, "nba": 2226, "cbb": 504}, "known_by_period": {"EARLY": 1873, "N2829": 567, "LATE": 1199}, "all_by_period": {"EARLY": 3331, "N2829": 708, "LATE": 1222}, "known_dates": ["2026-10-21", "2026-12-08"]}, "keep_counts": {"1c": {"kept": 1453, "dropped": 2186}, "2c": {"kept": 2538, "dropped": 1101}, "3c": {"kept": 3089, "dropped": 550}, "5c": {"kept": 3383, "dropped": 256}}, "pass_rule": {"spec_curve_freeze_worthy": false, "late_diff_CI_lower_gt0": false, "late_adjusted_wide_coef_CI_upper_lt0": false}, "corr_wide_ask": 0.133}
- ALL|pooled: kept 2538 dropped 1101 diff -0.79 game[-3.25, 1.74] date[-3.13, 1.54] 2026-10-21..2026-12-08 days 31 ok
    kept: n 2538 games 443 2026-10-21..2026-12-08 days 31 ok hit 0.8302 ask 0.8229 e -0.2 g[-1.93, 1.45] d[-1.59, 1.17]
    dropped: n 1101 games 309 2026-10-21..2026-12-08 days 29 ok hit 0.8692 ask 0.8552 e 0.59 g[-1.42, 2.46] d[-1.42, 2.32]
- ALL|yes: kept 1063 dropped 594 diff -1.62 game[-5.56, 2.07] date[-4.24, 1.44] 2026-10-21..2026-12-08 days 30 ok
    kept: n 1063 games 305 2026-10-21..2026-12-08 days 29 ok hit 0.8024 ask 0.7903 e 0.19 g[-2.79, 2.89] d[-2.77, 3.38]
    dropped: n 594 games 183 2026-10-21..2026-12-08 days 27 ok hit 0.8704 ask 0.8439 e 1.81 g[-0.85, 4.23] d[-1.31, 4.34]
- ALL|no: kept 1475 dropped 507 diff 0.36 game[-2.9, 3.77] date[-3.03, 3.77] 2026-10-21..2026-12-08 days 19 ok
    kept: n 1475 games 307 2026-10-21..2026-12-08 days 19 ok hit 0.8502 ask 0.8464 e -0.47 g[-2.69, 1.75] d[-2.25, 1.35]
    dropped: n 507 games 167 2026-10-29..2026-12-08 days 17 ok hit 0.8679 ask 0.8685 e -0.83 g[-3.86, 2.02] d[-3.2, 1.14]
- ALL|nba: kept 1178 dropped 617 diff -2.27 game[-5.56, 0.89] date[-5.58, 0.91] 2026-10-21..2026-12-08 days 27 ok
    kept: n 1178 games 141 2026-10-21..2026-12-08 days 26 ok hit 0.843 ask 0.8336 e 0.05 g[-2.47, 2.47] d[-1.9, 2.0]
    dropped: n 617 games 135 2026-10-21..2026-12-08 days 26 ok hit 0.8833 ask 0.852 e 2.32 g[-0.03, 4.54] d[0.15, 4.28]
- ALL|nhl: kept 703 dropped 240 diff 1.71 game[-3.99, 8.08] date[-2.03, 6.82] 2026-10-28..2026-12-08 days 21 ok
    kept: n 703 games 148 2026-10-28..2026-12-08 days 21 ok hit 0.8336 ask 0.8218 e 0.23 g[-3.05, 3.27] d[-3.71, 3.04]
    dropped: n 240 games 75 2026-10-29..2026-12-08 days 14 ok hit 0.8333 ask 0.8391 e -1.48 g[-6.59, 2.97] d[-6.47, 0.92]
- ALL|nfl: kept 310 dropped 135 diff 4.97 game[-2.27, 11.91] date[-3.67, 12.46] 2026-10-29..2026-11-29 days 14 ok
    kept: n 310 games 51 2026-10-29..2026-11-29 days 13 TOO SHORT (n_days<14) hit 0.8 ask 0.7654 e 2.39 g[-2.37, 6.66] d[-3.63, 5.82]
    dropped: n 135 games 35 2026-10-31..2026-11-29 days 8 TOO SHORT (n_days<14) hit 0.8519 ask 0.8705 e -2.58 g[-8.51, 2.98] d[-9.94, 3.55]
- ALL|cbb: kept 347 dropped 109 diff -3.54 game[-10.36, 3.65] date[-16.08, 5.51] 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14)
    kept: n 347 games 103 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8069 ask 0.8402 e -4.21 g[-9.97, 1.05] d[-9.99, -0.88]
    dropped: n 109 games 64 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8899 ask 0.8901 e -0.67 g[-7.34, 5.11] d[-9.58, 7.19]
- EARLY|pooled: kept 1180 dropped 693 diff -1.65 game[-4.96, 1.59] date[-4.4, 1.2] 2026-10-21..2026-12-01 days 25 ok
    kept: n 1180 games 259 2026-10-21..2026-12-01 days 25 ok hit 0.8271 ask 0.8187 e -0.07 g[-2.32, 2.01] d[-1.96, 1.52]
    dropped: n 693 games 184 2026-10-21..2026-12-01 days 23 ok hit 0.8846 ask 0.861 e 1.59 g[-1.0, 4.02] d[-0.61, 3.31]
- EARLY|yes: kept 525 dropped 365 diff -0.71 game[-5.2, 4.03] date[-5.31, 3.76] 2026-10-21..2026-12-01 days 24 ok
    kept: n 525 games 167 2026-10-21..2026-12-01 days 23 ok hit 0.8114 ask 0.7783 e 2.25 g[-1.14, 5.4] d[-1.86, 6.12]
    dropped: n 365 games 107 2026-10-21..2026-12-01 days 22 ok hit 0.8849 ask 0.8472 e 2.97 g[-0.54, 5.95] d[-0.02, 5.61]
- EARLY|no: kept 655 dropped 328 diff -1.98 game[-6.58, 2.64] date[-6.8, 3.62] 2026-10-21..2026-11-27 days 13 TOO SHORT (n_days<14)
    kept: n 655 games 169 2026-10-21..2026-11-27 days 13 TOO SHORT (n_days<14) hit 0.8397 ask 0.851 e -1.93 g[-5.22, 1.15] d[-4.66, 0.86]
    dropped: n 328 games 100 2026-10-29..2026-11-27 days 11 TOO SHORT (n_days<14) hit 0.8841 ask 0.8764 e 0.05 g[-3.62, 3.37] d[-3.54, 2.29]
- EARLY|nba: kept 682 dropped 454 diff -3.16 game[-7.03, 0.64] date[-6.95, 0.61] 2026-10-21..2026-12-01 days 22 ok
    kept: n 682 games 112 2026-10-21..2026-12-01 days 21 ok hit 0.8519 ask 0.8444 e -0.07 g[-2.81, 2.62] d[-2.49, 2.23]
    dropped: n 454 games 107 2026-10-21..2026-12-01 days 21 ok hit 0.8987 ask 0.86 e 3.09 g[0.27, 5.61] d[0.54, 5.46]
- EARLY|nhl: kept 290 dropped 164 diff 1.52 game[-5.67, 9.27] date[-5.7, 9.65] 2026-10-28..2026-12-01 days 16 ok
    kept: n 290 games 106 2026-10-28..2026-12-01 days 16 ok hit 0.8069 ask 0.8054 e -0.85 g[-5.6, 3.48] d[-6.66, 3.71]
    dropped: n 164 games 52 2026-10-29..2026-11-27 days 10 TOO SHORT (n_days<14) hit 0.8232 ask 0.8379 e -2.38 g[-8.74, 3.57] d[-9.21, 0.4]
- EARLY|nfl: kept 208 dropped 75 diff -0.09 game[-7.03, 7.05] date[-8.25, 11.0] 2026-10-29..2026-11-27 days 12 TOO SHORT (n_days<14)
    kept: n 208 games 41 2026-10-29..2026-11-27 days 11 TOO SHORT (n_days<14) hit 0.774 ask 0.7529 e 1.04 g[-4.77, 6.23] d[-7.55, 6.05]
    dropped: n 75 games 25 2026-10-31..2026-11-22 days 6 TOO SHORT (n_days<14) hit 0.9333 ask 0.9173 e 1.14 g[-4.98, 5.45] d[-11.95, 4.21]
- LATE|pooled: kept 992 dropped 207 diff 0.84 game[-3.79, 5.3] date[-3.11, 6.9] 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14)
    kept: n 992 games 146 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8216 ask 0.8275 e -1.53 g[-4.51, 1.54] d[-3.62, -0.22]
    dropped: n 207 games 89 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8454 ask 0.8612 e -2.36 g[-6.77, 1.61] d[-10.51, 1.1]
- LATE|yes: kept 366 dropped 137 diff -0.38 game[-6.97, 6.21] date[-6.08, 14.07] 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14)
    kept: n 366 games 116 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.7732 ask 0.7976 e -3.47 g[-9.55, 1.66] d[-10.93, 1.36]
    dropped: n 137 games 58 2026-12-02..2026-12-08 days 3 TOO SHORT (n_days<14) hit 0.8321 ask 0.8549 e -3.09 g[-8.55, 2.51] d[-25.0, 3.92]
- LATE|no: kept 626 dropped 70 diff 0.55 game[-6.27, 8.33] date[-0.49, 1.84] 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14)
    kept: n 626 games 111 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8498 ask 0.845 e -0.39 g[-4.19, 3.12] d[-1.8, 1.49]
    dropped: n 70 games 44 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8714 ask 0.8736 e -0.94 g[-8.14, 5.32] d[-2.09, 1.0]
- LATE|nba: kept 346 dropped 84 diff 3.85 game[-2.03, 9.5] date[2.46, 13.78] 2026-12-02..2026-12-08 days 3 TOO SHORT (n_days<14)
    kept: n 346 games 14 2026-12-02..2026-12-08 days 3 TOO SHORT (n_days<14) hit 0.8324 ask 0.817 e 0.58 g[-3.3, 4.35] d[-4.78, 3.48]
    dropped: n 84 games 15 2026-12-02..2026-12-08 days 3 TOO SHORT (n_days<14) hit 0.8095 ask 0.8332 e -3.27 g[-9.04, 2.3] d[-12.39, -1.82]
- LATE|cbb: kept 347 dropped 109 diff -3.54 game[-10.36, 3.65] date[-16.08, 5.51] 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14)
    kept: n 347 games 103 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8069 ask 0.8402 e -4.21 g[-9.97, 1.05] d[-9.99, -0.88]
    dropped: n 109 games 64 2026-12-02..2026-12-08 days 4 TOO SHORT (n_days<14) hit 0.8899 ask 0.8901 e -0.67 g[-7.34, 5.11] d[-9.58, 7.19]
- N2829|pooled: kept 366 dropped 201 diff 2.77 game[-4.59, 10.37] date[-2.44, 8.03] 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14)
    kept: n 366 games 38 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8634 ask 0.824 e 2.99 g[-2.54, 7.93] d[0.99, 5.53]
    dropped: n 201 games 36 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8408 ask 0.8292 e 0.22 g[-5.31, 5.22] d[-2.49, 3.43]
- N2829|yes: kept 172 dropped 92 diff -2.86 game[-12.92, 8.42] date[-4.58, 13.19] 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14)
    kept: n 172 games 22 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8372 ask 0.8109 e 1.66 g[-7.77, 10.11] d[0.14, 16.52]
    dropped: n 92 games 18 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8696 ask 0.8145 e 4.52 g[-1.74, 10.3] d[3.33, 4.72]
- N2829|no: kept 194 dropped 109 diff 7.59 game[-0.97, 16.86] date[7.59, 8.12] 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14)
    kept: n 194 games 27 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8866 ask 0.8356 e 4.17 g[-1.3, 9.09] d[3.72, 4.32]
    dropped: n 109 games 23 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8165 ask 0.8417 e -3.42 g[-10.85, 4.01] d[-4.4, -3.28]
- N2829|nba: kept 150 dropped 79 diff -4.41 game[-15.93, 8.18] date[-4.72, -3.55] 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14)
    kept: n 150 games 15 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8267 ask 0.8233 e -0.59 g[-10.94, 8.75] d[-1.15, 4.88]
    dropped: n 79 games 13 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8734 ask 0.8258 e 3.82 g[-2.52, 9.82] d[3.58, 8.43]
- N2829|nhl: kept 114 dropped 62 diff 2.96 game[-6.47, 14.28] date[2.96, 2.96] 2026-11-28..2026-11-28 days 1 TOO SHORT (n_days<14)
    kept: n 114 games 13 2026-11-28..2026-11-28 days 1 TOO SHORT (n_days<14) hit 0.9211 ask 0.8548 e 5.79 g[-0.41, 11.08] d[5.79, 5.79]
    dropped: n 62 games 13 2026-11-28..2026-11-28 days 1 TOO SHORT (n_days<14) hit 0.8871 ask 0.8502 e 2.83 g[-6.87, 11.21] d[2.83, 2.83]
- N2829|nfl: kept 102 dropped 60 diff 12.35 game[0.95, 22.98] date[2.43, 16.11] 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14)
    kept: n 102 games 10 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.8529 ask 0.7907 e 5.12 g[-2.92, 12.2] d[4.93, 5.22]
    dropped: n 60 games 10 2026-11-28..2026-11-29 days 2 TOO SHORT (n_days<14) hit 0.75 ask 0.812 e -7.23 g[-17.57, 3.52] d[-11.19, 2.78]
- band <.60|kept: n 157 games 74 2026-10-21..2026-12-08 days 18 ok hit 0.5924 ask 0.5134 e 6.22 g[-1.2, 13.14] d[-0.34, 12.54]
- band <.60|dropped: n 19 games 16 2026-10-21..2026-12-03 days 11 TOO SHORT (n_days<14) hit 0.5789 ask 0.5053 e 5.73 g[-18.53, 28.25] d[-10.42, 22.82]
- band .60-.80|kept: n 627 games 269 2026-10-21..2026-12-08 days 28 ok hit 0.7289 ask 0.7262 e -1.11 g[-5.17, 2.6] d[-5.89, 2.06]
- band .60-.80|dropped: n 217 games 120 2026-10-21..2026-12-08 days 23 ok hit 0.765 ask 0.7338 e 1.77 g[-3.77, 7.32] d[-2.5, 6.11]
- band .80-.90|kept: n 990 games 319 2026-10-28..2026-12-08 days 28 ok hit 0.8495 ask 0.8516 e -1.09 g[-3.49, 1.32] d[-3.35, 1.19]
- band .80-.90|dropped: n 433 games 201 2026-10-28..2026-12-08 days 26 ok hit 0.8545 ask 0.8495 e -0.39 g[-4.02, 2.86] d[-3.24, 2.17]
- band >=.90|kept: n 764 games 236 2026-10-28..2026-12-08 days 23 ok hit 0.9372 ask 0.9286 e 0.39 g[-1.37, 2.18] d[-1.01, 2.09]
- band >=.90|dropped: n 432 games 184 2026-10-28..2026-12-08 days 24 ok hit 0.9491 ask 0.9373 e 0.77 g[-1.4, 2.7] d[-1.53, 2.97]
controls: {"ALL": {"unadjusted": {"wide_minus_kept_c": 0.79, "CI95_game": [-1.79, 3.24]}, "adj_band_side": {"wide_coef_c": 0.91, "CI95_game": [-1.74, 3.51], "n": 3639, "games": 482}, "adj_band_side_sport": {"wide_coef_c": 0.68, "CI95_game": [-1.95, 3.19], "n": 3639, "games": 482}}, "LATE": {"unadjusted": {"wide_minus_kept_c": -0.84, "CI95_game": [-5.19, 3.68]}, "adj_band_side": {"wide_coef_c": -0.33, "CI95_game": [-4.95, 4.93], "n": 1199, "games": 149}, "adj_band_side_sport": {"wide_coef_c": -0.37, "CI95_game": [-5.05, 4.93], "n": 1199, "games": 149}}}
spec_curve: {"n_used": 44, "share_positive": 0.455, "share_CI_lower_gt0": 0.068, "freeze_worthy": false}
ticket_level: {"excluded": {"unsettled_or_scalar_leg": 33}, "n_tickets_settled": 301, "all": {"n_tickets": 301, "wins": 4, "stake": 773.02, "payout": 16.75, "leg_spread_known_share": 0.639, "roi_all": -0.978, "by_threshold": {"1c": {"survivors": 2, "wins": 1, "stake": 2.79, "payout": 2.14, "roi": -0.233}, "2c": {"survivors": 15, "wins": 1, "stake": 17.61, "payout": 2.14, "roi": -0.878}, "3c": {"survivors": 52, "wins": 1, "stake": 58.1, "payout": 2.14, "roi": -0.963}, "5c": {"survivors": 89, "wins": 4, "stake": 111.45, "payout": 16.75, "roi": -0.85}}, "n_all_legs_known": 140, "mean_leg_survival_share_2c_known_legs": 0.71}, "large>=10legs": {"n_tickets": 275, "wins": 2, "stake": 668.65, "payout": 12.72, "leg_spread_known_share": 0.629, "roi_all": -0.981, "by_threshold": {"1c": {"survivors": 0, "wins": 0, "stake": 0, "payout": 0, "roi": null}, "2c": {"survivors": 5, "wins": 0, "stake": 5.25, "payout": 0.0, "roi": -1.0}, "3c": {"survivors": 41, "wins": 0, "stake": 44.68, "payout": 0.0, "roi": -1.0}, "5c": {"survivors": 75, "wins": 2, "stake": 86.83, "payout": 12.72, "roi": -0.854}}, "n_all_legs_known": 123, "mean_leg_survival_share_2c_known_legs": 0.699}}
