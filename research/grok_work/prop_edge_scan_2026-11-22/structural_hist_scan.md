# S1 Kalshi ladder consistency (same-snapshot adjacent rungs)
- nfl: adjacent rung pairs 11204; non-monotone mids 2 (0.02%); fee-inclusive arbs 0; non-monotone pairs: higher-rung residual minus lower-rung residual -0.8 pts (n=2)
- nba: adjacent rung pairs 38240; non-monotone mids 99 (0.26%); fee-inclusive arbs 0; non-monotone pairs: higher-rung residual minus lower-rung residual -19.0 pts (n=99)
- nhl: adjacent rung pairs 7661; non-monotone mids 0 (0.00%); fee-inclusive arbs 0
  (pairs counted only when both rungs come from the same snapshot; displayed size not checked)

# S2 NHL: game-total ladder vs sum of anytime-goal prices (one row per game)
- games 125; mean implied total 6.21; mean sum of listed anytime-goal prices 5.09 (33.7 players listed); ratio 0.821
  sum(goal-prop hit - mid): slope per +1.0 ratio -0.23 [95% CI -9.46, +9.28]; top-third-ratio games +0.654 vs bottom-third +0.537
  realized total - implied mean: slope per +1.0 ratio +3.07 [95% CI -6.71, +13.48]; top-third-ratio games +0.551 vs bottom-third +0.364
  sum(1+point hit - mid): slope per +1.0 ratio +4.17 [95% CI -10.32, +17.90]; top-third-ratio games +0.544 vs bottom-third +0.495
  overall goal-prop residual per game +0.506 (positive = anytime-goal YES underpriced)

# S3 Sportsbook props, older seasons (odds_hist.db): r = over hit - de-vigged consensus over prob (pts); ROI at best price across books
- NFL graded player-props 16742
  NFL player_reception_yds fair-over ALL: ALL n=6926 -0.03 [-1.25,+1.19] g=561 | DISC n=4527 +0.93 [-0.58,+2.43] | CONF(season>=2025) n=2399 -1.84 [-3.90,+0.22] | ROI best-price OVER -4.6% UNDER -4.6%
  NFL player_reception_yds fair-over 40-60: ALL n=6889 -0.00 [-1.23,+1.22] g=561 | DISC n=4507 +1.01 [-0.50,+2.52] | CONF(season>=2025) n=2382 -1.91 [-4.00,+0.17] | ROI best-price OVER -4.5% UNDER -4.6%
  NFL player_receptions fair-over ALL: ALL n=6519 -0.61 [-1.82,+0.61] g=561 | DISC n=4189 +0.23 [-1.28,+1.74] | CONF(season>=2025) n=2330 -2.10 [-4.16,-0.05] | ROI best-price OVER -4.6% UNDER -2.4%
  NFL player_receptions fair-over 15-40: ALL n=567 -1.99 [-5.85,+1.86] g=354 | DISC n=354 -4.81 [-9.67,+0.05] | CONF(season>=2025) n=213 +2.69 [-3.57,+8.94] | ROI best-price OVER -9.1% UNDER -1.7%
  NFL player_receptions fair-over 40-60: ALL n=5645 -0.62 [-1.95,+0.71] g=561 | DISC n=3636 +0.64 [-0.99,+2.26] | CONF(season>=2025) n=2009 -2.90 [-5.18,-0.62] | ROI best-price OVER -4.4% UNDER -2.1%
  NFL player_receptions fair-over 60-85: ALL n=307 +2.24 [-3.07,+7.54] g=224 | DISC n=199 +1.69 [-5.13,+8.51] | CONF(season>=2025) n=108 +3.23 [-5.19,+11.66] | ROI best-price OVER -1.3% UNDER -9.2%
  NFL player_rush_yds fair-over ALL: ALL n=3297 -2.38 [-4.03,-0.73] g=559 | DISC n=2130 -2.73 [-4.85,-0.62] | CONF(season>=2025) n=1167 -1.72 [-4.33,+0.89] | ROI best-price OVER -9.2% UNDER -0.0%
  NFL player_rush_yds fair-over 40-60: ALL n=3235 -2.26 [-3.93,-0.59] g=559 | DISC n=2082 -2.58 [-4.73,-0.44] | CONF(season>=2025) n=1153 -1.68 [-4.31,+0.96] | ROI best-price OVER -8.7% UNDER -0.1%
  NFL ALL fair-over ALL: ALL n=16742 -0.72 [-1.63,+0.19] g=561 | DISC n=10846 -0.06 [-1.19,+1.06] | CONF(season>=2025) n=5896 -1.92 [-3.46,-0.38] | ROI best-price OVER -5.5% UNDER -2.8%
  NFL ALL fair-over 15-40: ALL n=643 -2.54 [-6.05,+0.96] g=379 | DISC n=402 -5.39 [-9.80,-0.98] | CONF(season>=2025) n=241 +2.20 [-3.48,+7.88] | ROI best-price OVER -12.4% UNDER -1.4%
  NFL ALL fair-over 40-60: ALL n=15769 -0.69 [-1.62,+0.25] g=561 | DISC n=10225 +0.15 [-1.00,+1.29] | CONF(season>=2025) n=5544 -2.22 [-3.82,-0.62] | ROI best-price OVER -5.3% UNDER -2.8%
  NFL ALL fair-over 60-85: ALL n=315 +1.75 [-3.50,+7.00] g=228 | DISC n=206 +0.79 [-5.94,+7.52] | CONF(season>=2025) n=109 +3.57 [-4.80,+11.94] | ROI best-price OVER -2.1% UNDER -8.4%
- NBA graded player-props 76711 (season = start year)
  NBA player_assists fair-over ALL: ALL n=18681 -1.34 [-2.01,-0.67] g=1295 | DISC n=12847 -1.27 [-2.08,-0.47] | CONF(season>=2025) n=5834 -1.48 [-2.67,-0.30] | ROI best-price OVER -6.7% UNDER -1.8%
  NBA player_assists fair-over 15-40: ALL n=1664 +0.54 [-1.92,+3.00] g=951 | DISC n=1193 +0.11 [-2.78,+3.00] | CONF(season>=2025) n=471 +1.62 [-3.05,+6.29] | ROI best-price OVER -3.8% UNDER -6.7%
  NBA player_assists fair-over 40-60: ALL n=15870 -1.68 [-2.41,-0.95] g=1295 | DISC n=10781 -1.67 [-2.56,-0.78] | CONF(season>=2025) n=5089 -1.71 [-3.00,-0.43] | ROI best-price OVER -7.1% UNDER -0.8%
  NBA player_assists fair-over 60-85: ALL n=1147 +0.68 [-2.25,+3.61] g=737 | DISC n=873 +1.69 [-1.67,+5.06] | CONF(season>=2025) n=274 -2.55 [-8.50,+3.39] | ROI best-price OVER -5.3% UNDER -7.7%
  NBA player_points fair-over ALL: ALL n=20134 -1.51 [-2.14,-0.89] g=1297 | DISC n=13641 -1.74 [-2.51,-0.97] | CONF(season>=2025) n=6493 -1.04 [-2.13,+0.05] | ROI best-price OVER -6.5% UNDER -0.9%
  NBA player_points fair-over 40-60: ALL n=20070 -1.54 [-2.17,-0.91] g=1297 | DISC n=13598 -1.77 [-2.54,-1.00] | CONF(season>=2025) n=6472 -1.07 [-2.16,+0.01] | ROI best-price OVER -6.6% UNDER -0.9%
  NBA player_rebounds fair-over ALL: ALL n=19929 -2.01 [-2.68,-1.33] g=1295 | DISC n=13587 -2.16 [-2.99,-1.34] | CONF(season>=2025) n=6342 -1.68 [-2.86,-0.51] | ROI best-price OVER -7.3% UNDER +0.2%
  NBA player_rebounds fair-over 15-40: ALL n=320 -3.81 [-9.06,+1.43] g=282 | DISC n=187 -4.47 [-11.48,+2.54] | CONF(season>=2025) n=133 -2.89 [-10.82,+5.03] | ROI best-price OVER -14.4% UNDER +0.4%
  NBA player_rebounds fair-over 40-60: ALL n=19451 -1.96 [-2.65,-1.28] g=1295 | DISC n=13291 -2.13 [-2.97,-1.30] | CONF(season>=2025) n=6160 -1.59 [-2.78,-0.41] | ROI best-price OVER -7.2% UNDER +0.1%
  NBA player_rebounds fair-over 60-85: ALL n=158 -4.13 [-11.97,+3.70] g=148 | DISC n=109 -1.49 [-10.70,+7.72] | CONF(season>=2025) n=49 -10.01 [-24.82,+4.80] | ROI best-price OVER -11.8% UNDER +5.2%
  NBA player_threes fair-over ALL: ALL n=17967 -2.35 [-3.07,-1.63] g=1296 | DISC n=12288 -2.31 [-3.21,-1.41] | CONF(season>=2025) n=5679 -2.43 [-3.62,-1.23] | ROI best-price OVER -8.7% UNDER +0.5%
  NBA player_threes fair-over 15-40: ALL n=3557 -3.66 [-5.25,-2.07] g=1219 | DISC n=2326 -3.93 [-5.94,-1.92] | CONF(season>=2025) n=1231 -3.14 [-5.73,-0.56] | ROI best-price OVER -13.0% UNDER +0.8%
  NBA player_threes fair-over 40-60: ALL n=12462 -2.01 [-2.89,-1.13] g=1296 | DISC n=8607 -1.88 [-2.99,-0.78] | CONF(season>=2025) n=3855 -2.30 [-3.73,-0.87] | ROI best-price OVER -7.4% UNDER +0.3%
  NBA player_threes fair-over 60-85: ALL n=1933 -2.04 [-4.33,+0.25] g=995 | DISC n=1340 -2.16 [-4.99,+0.66] | CONF(season>=2025) n=593 -1.76 [-5.62,+2.10] | ROI best-price OVER -8.2% UNDER +1.2%
  NBA ALL fair-over ALL: ALL n=76711 -1.79 [-2.20,-1.39] g=1297 | DISC n=52363 -1.87 [-2.36,-1.37] | CONF(season>=2025) n=24348 -1.64 [-2.32,-0.95] | ROI best-price OVER -7.3% UNDER -0.5%
  NBA ALL fair-over 15-40: ALL n=5585 -2.33 [-3.61,-1.04] g=1278 | DISC n=3729 -2.60 [-4.18,-1.02] | CONF(season>=2025) n=1856 -1.78 [-4.00,+0.44] | ROI best-price OVER -10.1% UNDER -1.6%
  NBA ALL fair-over 40-60: ALL n=67853 -1.78 [-2.20,-1.36] g=1297 | DISC n=46277 -1.87 [-2.39,-1.36] | CONF(season>=2025) n=21576 -1.59 [-2.31,-0.88] | ROI best-price OVER -7.0% UNDER -0.3%
  NBA ALL fair-over 60-85: ALL n=3258 -1.12 [-2.85,+0.61] g=1165 | DISC n=2342 -0.60 [-2.66,+1.46] | CONF(season>=2025) n=916 -2.44 [-5.60,+0.73] | ROI best-price OVER -7.3% UNDER -2.0%
