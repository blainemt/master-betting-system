# FBQ-988 — Kalshi-vs-sportsbook divergence at entry on real legs

**Verdict: NO EDGE**  |  **Confidence: High** (deterministic gate failure; main caveat is only 8 usable ET dates)  |  Research only — no bets, no live changes.

**Strongest counterargument first:** the market may already price this signal and fees/spread may exceed any advantage. That is what happened: legs priced cheaper than de-vigged book fair hit **75.9%** versus an **82.7%** average ask and lost **9.84% post-fee**, while book fair was dominated by Kalshi mid on Brier and log-loss.

## Objective

Test whether Blaine's real Kalshi parlay legs with side ask below the nearest prior de-vigged sportsbook probability hit more often than the ask implies, after exact Kalshi taker fees. Preregistered primary test: `div = fair_sel - real_ask > 0` on pregame, settled hit/miss legs with a prior Kalshi quote, quote spread <= 0.05, ask in (0,1), void/unfinalized excluded (graded hit/miss only), fee `ceil(0.07*p*(1-p)*100)/100`, ROI at real asks. Both directions and buckets reported; all cells enter BH/Holm multiplicity.

## Data and sample

- Real legs: 24,067 dedup legs; 23,753 settled hit/miss (void/unfinalized excluded). Game legs event-matched and settled with ask: 1,953; joined to derived real-vig book fair: 559; pregame settled: 447; prior Kalshi quote: 531/559 (28 missing, mostly Dec24/25 before earliest quote snapshot); primary game after quote+spread filter: 419 over 8 ET dates.

- Props matched to exact main-line sharp props: 146; pregame settled with prior quote and spread <=0.05: 43 (mostly live in-game tickets otherwise). Combined primary: **462 legs / 78 tickets / 101 games / 8 ET dates**. Sports: {'nba': 223, 'nhl': 123, 'ncaab': 101, 'nfl': 15}; markets: {'total': 200, 'spread': 191, 'moneyline': 28, 'prop_points': 22, 'prop_assists': 14, 'prop_threes': 5, 'prop_rebounds': 2}; sources: {'game_main_derived': 419, 'prop_main_exact': 43}.

- Real ask range 0.56–0.99; quote spread max 0.04; effective spread (real ask - entry bid) max 0.03; fee mean 0.0137. Exact-point alternate book fair available on 6/419 game primary legs; abs diff mean 0.0006 max 0.0035; using it did not change primary div>0 n/ROI.

- ET-date coverage (primary): 2026-12-08, 2026-12-11, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-23, 2026-12-25. Dates are ET slate dates converted from UTC game starts.

| ET date | n | hit | avg ask | avg div | ROI post | source mix |
|---|---:|---:|---:|---:|---:|---|
| 2026-12-08 | 10 | 1.0000 | 0.8740 | -0.0044 | 13.27% | {'game_main_derived': 10} |
| 2026-12-11 | 66 | 1.0000 | 0.9170 | -0.0076 | 7.96% | {'game_main_derived': 66} |
| 2026-12-16 | 17 | 0.9412 | 0.9235 | -0.0022 | 0.83% | {'game_main_derived': 17} |
| 2026-12-17 | 101 | 0.6337 | 0.6946 | -0.0090 | -11.53% | {'game_main_derived': 71, 'prop_main_exact': 30} |
| 2026-12-18 | 24 | 0.8750 | 0.8354 | -0.0107 | 3.19% | {'game_main_derived': 24} |
| 2026-12-21 | 149 | 0.8389 | 0.8727 | -0.0108 | -5.18% | {'game_main_derived': 149} |
| 2026-12-23 | 62 | 0.7419 | 0.8237 | -0.0107 | -11.87% | {'game_main_derived': 62} |
| 2026-12-25 | 33 | 0.8485 | 0.7967 | -0.0168 | 4.75% | {'game_main_derived': 20, 'prop_main_exact': 13} |


## Primary ROI results

Bootstrap: 600 resamples; `p_used` = max(ET-date cluster one-sided p_ROI<=0, game-cluster one-sided p_ROI<=0); q_BH/Holm across all 73 tested cells (ROI + calibration + features).

| cell | n | dates | games | hit | avg ask | div mean | ROI pre | ROI post | CI game | CI date | p_used | q_BH | Holm | placebo p_perm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| ALL | 462 | 8 | 101 | 0.8139 | 0.8280 | -0.0099 | -1.71% | -3.37% | [-10.70%, 2.48%] | [-7.75%, 3.60%] | 0.865 | 1.000 | 1.000 | NA |
| DIV_GT_0_PRIMARY | 137 | 8 | 58 | 0.7591 | 0.8267 | 0.0123 | -8.18% | -9.84% | [-22.80%, 1.95%] | [-22.49%, 4.24%] | 0.937 | 1.000 | 1.000 | 99.834% |
| DIV_LE_0 | 325 | 8 | 93 | 0.8369 | 0.8286 | -0.0193 | 1.01% | -0.65% | [-7.97%, 5.53%] | [-4.72%, 4.98%] | 0.592 | 1.000 | 1.000 | 0.998% |
| DIV_GT_0_LE_1C | 71 | 7 | 32 | 0.7465 | 0.8206 | 0.0047 | -9.03% | -10.74% | [-31.61%, 9.38%] | [-36.27%, 9.60%] | 0.849 | 1.000 | 1.000 | 89.018% |
| DIV_GT_1C_LE_2C | 40 | 7 | 22 | 0.8250 | 0.8547 | 0.0135 | -3.48% | -4.91% | [-27.69%, 11.00%] | [-14.42%, 11.53%] | 0.735 | 1.000 | 1.000 | 70.383% |
| DIV_GT_2C_LE_3C | 16 | 4 | 13 | 0.6875 | 0.8131 | 0.0245 | -15.45% | -17.37% | [-52.49%, 8.29%] | [-80.18%, 15.17%] | 0.894 | 1.000 | 1.000 | 97.671% |
| DIV_GT_3C | 10 | 3 | 7 | 0.7000 | 0.7800 | 0.0417 | -10.26% | -12.18% | [-49.20%, 9.78%] | [-45.92%, 20.41%] | 0.820 | 1.000 | 1.000 | 97.504% |
| DIV_LT_NEG1C | 233 | 8 | 79 | 0.8455 | 0.8252 | -0.0251 | 2.45% | 0.79% | [-7.44%, 8.11%] | [-3.64%, 6.91%] | 0.426 | 0.888 | 1.000 | NA |
| DIV_NEG1C_TO_0 | 92 | 8 | 45 | 0.8152 | 0.8371 | -0.0045 | -2.61% | -4.22% | [-20.87%, 7.21%] | [-10.90%, 6.08%] | 0.825 | 1.000 | 1.000 | NA |
| ALL_MKT_moneyline | 28 | 4 | 19 | 0.7143 | 0.7611 | -0.0124 | -6.15% | -8.40% | [-39.54%, 19.54%] | [-28.36%, 17.59%] | 0.794 | 1.000 | 1.000 | NA |
| POS_MKT_moneyline | 3 | 1 | 3 | 0.3333 | 0.6433 | 0.0181 | -48.19% | -51.30% | [-103.16%, 48.48%] | [NA, NA] | 0.955 | 1.000 | 1.000 | NA |
| ALL_MKT_prop_assists | 14 | 2 | 4 | 0.4286 | 0.6714 | -0.0349 | -36.17% | -39.15% | [-93.03%, 50.31%] | [-47.50%, -27.82%] | 1.000 | 1.000 | 1.000 | NA |
| ALL_MKT_prop_points | 22 | 1 | 5 | 0.7273 | 0.6355 | -0.0219 | 14.45% | 11.30% | [-63.78%, 58.25%] | [NA, NA] | 0.363 | 0.872 | 1.000 | NA |
| POS_MKT_prop_points | 6 | 1 | 2 | 0.6667 | 0.6033 | 0.0069 | 10.50% | 7.18% | [-103.08%, 68.97%] | [NA, NA] | 0.265 | 0.806 | 1.000 | NA |
| ALL_MKT_prop_rebounds | 2 | 1 | 1 | 0.0000 | 0.6600 | 0.0275 | -100.00% | -103.03% | [NA, NA] | [NA, NA] | NA | NA | NA | NA |
| POS_MKT_prop_rebounds | 2 | 1 | 1 | 0.0000 | 0.6600 | 0.0275 | -100.00% | -103.03% | [NA, NA] | [NA, NA] | NA | NA | NA | NA |
| ALL_MKT_prop_threes | 5 | 1 | 1 | 1.0000 | 0.7000 | -0.0292 | 42.86% | 40.00% | [NA, NA] | [NA, NA] | NA | NA | NA | NA |
| ALL_MKT_spread | 191 | 8 | 89 | 0.8010 | 0.8480 | -0.0048 | -5.54% | -7.04% | [-18.33%, 1.91%] | [-14.46%, 9.01%] | 0.910 | 1.000 | 1.000 | NA |
| POS_MKT_spread | 75 | 7 | 47 | 0.6933 | 0.8273 | 0.0142 | -16.20% | -17.87% | [-35.40%, 2.23%] | [-35.50%, 0.46%] | 0.970 | 1.000 | 1.000 | NA |
| ALL_MKT_total | 200 | 8 | 89 | 0.8800 | 0.8553 | -0.0113 | 2.88% | 1.39% | [-5.58%, 6.92%] | [-9.05%, 7.80%] | 0.394 | 0.872 | 1.000 | NA |
| POS_MKT_total | 51 | 6 | 21 | 0.9216 | 0.8694 | 0.0092 | 6.00% | 4.58% | [-7.95%, 11.60%] | [-19.24%, 11.97%] | 0.211 | 0.806 | 1.000 | NA |
| ALL_SPORT_nba | 223 | 7 | 36 | 0.8206 | 0.8314 | -0.0135 | -1.30% | -2.99% | [-14.46%, 6.01%] | [-22.31%, 8.16%] | 0.722 | 1.000 | 1.000 | NA |
| POS_SPORT_nba | 41 | 6 | 15 | 0.7073 | 0.8327 | 0.0119 | -15.06% | -16.84% | [-48.96%, 5.20%] | [-69.07%, 10.83%] | 0.907 | 1.000 | 1.000 | NA |
| ALL_SPORT_ncaab | 101 | 3 | 41 | 0.7624 | 0.8377 | -0.0070 | -8.99% | -10.57% | [-20.59%, -0.84%] | [-26.26%, 0.83%] | 0.980 | 1.000 | 1.000 | NA |
| POS_SPORT_ncaab | 34 | 3 | 24 | 0.7647 | 0.8279 | 0.0178 | -7.64% | -9.31% | [-27.81%, 8.04%] | [-27.05%, 7.61%] | 0.812 | 1.000 | 1.000 | NA |
| ALL_SPORT_nfl | 15 | 3 | 3 | 0.8000 | 0.8187 | -0.0148 | -2.28% | -3.83% | [-27.84%, 60.66%] | [-43.11%, 60.66%] | 0.720 | 1.000 | 1.000 | NA |
| POS_SPORT_nfl | 6 | 2 | 2 | 1.0000 | 0.7867 | 0.0066 | 27.12% | 25.42% | [11.86%, 66.10%] | [11.86%, 66.10%] | 0.002 | 0.121 | 0.121 | NA |
| ALL_SPORT_nhl | 123 | 5 | 21 | 0.8455 | 0.8150 | -0.0052 | 3.74% | 2.05% | [-12.92%, 18.39%] | [-18.66%, 17.13%] | 0.413 | 0.886 | 1.000 | NA |
| POS_SPORT_nhl | 56 | 5 | 17 | 0.7679 | 0.8259 | 0.0099 | -7.03% | -8.61% | [-27.39%, 15.90%] | [-26.06%, 12.76%] | 0.709 | 1.000 | 1.000 | NA |
| ALL_SRC_game_main_derived | 419 | 8 | 99 | 0.8329 | 0.8457 | -0.0084 | -1.51% | -3.06% | [-10.03%, 2.71%] | [-7.99%, 4.29%] | 0.837 | 1.000 | 1.000 | NA |
| POS_SRC_game_main_derived | 129 | 8 | 56 | 0.7752 | 0.8397 | 0.0123 | -7.68% | -9.28% | [-22.01%, 2.28%] | [-23.37%, 9.37%] | 0.935 | 1.000 | 1.000 | NA |
| ALL_SRC_prop_main_exact | 43 | 2 | 8 | 0.6279 | 0.6558 | -0.0247 | -4.26% | -7.30% | [-59.57%, 41.46%] | [-12.15%, -5.11%] | 1.000 | 1.000 | 1.000 | NA |
| POS_SRC_prop_main_exact | 8 | 2 | 3 | 0.5000 | 0.6175 | 0.0120 | -19.03% | -22.27% | [-103.08%, 68.97%] | [-103.03%, 7.18%] | 0.740 | 1.000 | 1.000 | NA |


Primary positive-divergence cell **DIV_GT_0_PRIMARY** fails every edge threshold: ROI pre-fee **-8.18%**, post-fee **-9.84%**, game-cluster 95% CI **[-22.80%, +1.95%]**, date-cluster 95% CI **[-22.49%, +4.24%]**, ticket-cluster CI **[-19.77%, -1.34%]**, p_used **0.937**, BH q and Holm **1.000**, price-matched placebo p_perm **0.998** (real -9.84% vs placebo mean -2.48%). Opposite-direction cell DIV_LE_0 was also negative post-fee (-0.65%, p_used 0.592), so neither side shows executable edge. The only nominal p<0.05 cell before corrected multiplicity was POS_SPORT_nfl (n=6, 2 dates, 2 games), which after the full 73-cell ledger has q=0.121 / Holm=0.121 and fails the 15-date gate.


### Placebo and exact sensitivity

| cell | real ROI post | placebo mean ROI | placebo p_perm |
|---|---:|---:|---:|
| DIV_GT_0_PRIMARY | -9.84% | -2.48% | 0.998 |
| DIV_GT_0_LE_1C | -10.74% | -3.16% | 0.890 |
| DIV_GT_1C_LE_2C | -4.91% | -1.47% | 0.704 |
| DIV_GT_2C_LE_3C | -17.37% | -2.02% | 0.977 |
| DIV_GT_3C | -12.18% | -2.76% | 0.975 |
| DIV_LE_0 | -0.65% | -3.94% | 0.010 |


Placebo shuffles `fair_sel` within ET-date x market-type x source blocks (600 permutations), preserving asks, fees and outcomes. Primary real cell is worse than placebo; no positive-edge signal.


## Calibration vs Kalshi mid and B1_market_close

- B1 close matched **454/462** legs (419/419 game; 35/43 props; 8 props missing because closing sharp line moved off the Kalshi threshold).


| sample | metric | fair | mid | ask | B1 close | fair - mid (CI game) | p_used | fair - B1 (CI game) | p_used |
|---|---|---:|---:|---:|---:|---|---:|---|---:|
| ALL | brier | 0.14268 | 0.14024 | 0.14035 | NA | 0.00244 [0.00061, 0.00450] | 0.0504 | NA | NA |
| ALL | logloss | 0.44898 | 0.44179 | 0.44164 | NA | 0.00719 [0.00161, 0.01366] | 0.0346 | NA | NA |
| DIV_GT_0 | brier | 0.17877 | 0.17520 | 0.17620 | NA | 0.00357 [-0.00035, 0.00820] | 0.2199 | NA | NA |
| DIV_GT_0 | logloss | 0.53514 | 0.52501 | 0.52764 | NA | 0.01014 [-0.00468, 0.02740] | 0.2807 | NA | NA |
| B1_AVAIL | brier | 0.14326 | 0.14106 | 0.14122 | 0.14198 | 0.00220 [0.00050, 0.00425] | 0.0553 | 0.00127 [-0.00066, 0.00307] | 0.1742 |
| B1_AVAIL | logloss | 0.44979 | 0.44314 | 0.44312 | 0.44695 | 0.00665 [0.00126, 0.01292] | 0.0386 | 0.00284 [-0.00249, 0.00798] | 0.2812 |


Book fair is worse than Kalshi mid on Brier and log-loss in the full sample (fair-mid Brier +0.00244, p_used 0.050; logloss +0.00719, p_used 0.035) and is not better than B1 close (full available Brier fair-B1 +0.00127, p_used 0.174; logloss +0.00284, p_used 0.281). On the primary positive-divergence subset, fair is also worse than mid numerically. The calibration gate fails.


## Multiplicity

- Global ledger: **73** cells = 30 ROI + 24 calibration + 19 feature cells. BH/Holm significant cells: **0**. No ROI cell has q_BH<=0.05 or Holm<=0.05 after full correction (minimum q_BH=0.121 for POS_SPORT_nfl n=6; most ROI q_BH=1.0).


## Mandatory feature discovery (PBP + DuckDB)

11 invented candidates (8 NFL PBP features tested on spread and total = 16 cells; 3 NBA prop-market microstructure features from read-only odds_hist.db = 3 cells; 19 feature cells total, all included in global BH/Holm). Verified source columns are recorded per row. NFL features use strict expanding-date WF OOS within 2026-27 (feature_mart PBP only has 2026; no future games/features); NBA features use expanding-season WF (train 2023-24 -> test 2024-25; train 2023-25 -> test 2025-26; zero event overlap).

| cell | source columns / description | metric | n | dates | games | loss base -> model | delta | CI game | p_used | q_BH | Holm |
|---|---|---|---:|---:|---:|---|---:|---|---:|---:|---:|
| nfl_pass_oe_diff / spread | NFL pass_oe prior-6 team-game shrunk mean, home-away; source research/feature_mart/pbp/nfl_plays.parquet columns posteam,defteam,play_type,pass_oe,game_date,game_id | brier | 92 | 24 | 92 | 0.26681 -> 0.26684 | 0.000030 | [-0.01170, 0.01205] | 0.9966 | 1.000 | 1.000 |
| nfl_pass_oe_diff / total | NFL pass_oe prior-6 team-game shrunk mean, home-away; source research/feature_mart/pbp/nfl_plays.parquet columns posteam,defteam,play_type,pass_oe,game_date,game_id | brier | 106 | 26 | 106 | 0.24983 -> 0.25181 | 0.001988 | [-0.00268, 0.00664] | 0.4379 | 0.888 | 1.000 |
| nfl_early_down_pass_diff / spread | NFL early-down (1st/2nd) pass share prior-6 shrunk, home-away; nfl_plays columns down,pass_attempt,play_type,game_date | brier | 92 | 24 | 92 | 0.26681 -> 0.26874 | 0.001934 | [-0.01117, 0.01560] | 0.7733 | 1.000 | 1.000 |
| nfl_early_down_pass_diff / total | NFL early-down (1st/2nd) pass share prior-6 shrunk, home-away; nfl_plays columns down,pass_attempt,play_type,game_date | brier | 106 | 26 | 106 | 0.24983 -> 0.24992 | 0.000092 | [-0.00456, 0.00496] | 0.9723 | 1.000 | 1.000 |
| nfl_air_yards_per_att_diff / spread | NFL air yards per pass attempt prior-6 shrunk, home-away; nfl_plays columns air_yards,pass_attempt,play_type,game_date | brier | 92 | 24 | 92 | 0.26681 -> 0.26843 | 0.001615 | [-0.00098, 0.00399] | 0.2044 | 0.806 | 1.000 |
| nfl_air_yards_per_att_diff / total | NFL air yards per pass attempt prior-6 shrunk, home-away; nfl_plays columns air_yards,pass_attempt,play_type,game_date | brier | 106 | 26 | 106 | 0.24983 -> 0.25006 | 0.000229 | [-0.00174, 0.00221] | 0.8222 | 1.000 | 1.000 |
| nfl_redzone_pass_share_diff / spread | NFL red-zone pass share prior-6 shrunk, home-away; nfl_team_opportunity columns team_red_zone_passes,team_red_zone_plays,game_date,team | brier | 92 | 24 | 92 | 0.26681 -> 0.28007 | 0.013255 | [-0.00923, 0.03532] | 0.2223 | 0.806 | 1.000 |
| nfl_redzone_pass_share_diff / total | NFL red-zone pass share prior-6 shrunk, home-away; nfl_team_opportunity columns team_red_zone_passes,team_red_zone_plays,game_date,team | brier | 106 | 26 | 106 | 0.24983 -> 0.24749 | -0.002336 | [-0.01181, 0.00857] | 0.6633 | 1.000 | 1.000 |
| nfl_finish_luck_diff / spread | NFL finish luck (TD rate - EPA/6.5) prior-6 shrunk, home-away; nfl_plays columns touchdown,epa,play_type,game_date | brier | 92 | 24 | 92 | 0.26681 -> 0.26543 | -0.001382 | [-0.01149, 0.01016] | 0.7979 | 1.000 | 1.000 |
| nfl_finish_luck_diff / total | NFL finish luck (TD rate - EPA/6.5) prior-6 shrunk, home-away; nfl_plays columns touchdown,epa,play_type,game_date | brier | 106 | 26 | 106 | 0.24983 -> 0.25106 | 0.001237 | [-0.00645, 0.00819] | 0.7824 | 1.000 | 1.000 |
| nfl_def_pressure_diff / spread | NFL defensive (sacks+INT)/dropback prior-6 shrunk, home-away; nfl_plays columns sack,interception,qb_dropback,play_type,game_date | brier | 92 | 24 | 92 | 0.26681 -> 0.26777 | 0.000959 | [-0.00290, 0.00548] | 0.7361 | 1.000 | 1.000 |
| nfl_def_pressure_diff / total | NFL defensive (sacks+INT)/dropback prior-6 shrunk, home-away; nfl_plays columns sack,interception,qb_dropback,play_type,game_date | brier | 106 | 26 | 106 | 0.24983 -> 0.25049 | 0.000663 | [-0.00627, 0.00790] | 0.8607 | 1.000 | 1.000 |
| nfl_field_pos_diff / spread | NFL offensive mean yardline_100 prior-6 shrunk, home-away; nfl_plays column yardline_100,play_type,game_date | brier | 92 | 24 | 92 | 0.26681 -> 0.26908 | 0.002273 | [-0.00034, 0.00482] | 0.1765 | 0.806 | 1.000 |
| nfl_field_pos_diff / total | NFL offensive mean yardline_100 prior-6 shrunk, home-away; nfl_plays column yardline_100,play_type,game_date | brier | 106 | 26 | 106 | 0.24983 -> 0.25541 | 0.005582 | [-0.00026, 0.01150] | 0.1459 | 0.806 | 1.000 |
| nfl_pace_total / spread | NFL offensive scrimmage plays per game prior-6 shrunk, home+away; nfl_plays play_type,game_date,game_id | brier | 92 | 24 | 92 | 0.26681 -> 0.26830 | 0.001485 | [-0.00801, 0.01086] | 0.7606 | 1.000 | 1.000 |
| nfl_pace_total / total | NFL offensive scrimmage plays per game prior-6 shrunk, home+away; nfl_plays play_type,game_date,game_id | brier | 106 | 26 | 106 | 0.24983 -> 0.25080 | 0.000970 | [-0.00115, 0.00321] | 0.3876 | 0.872 | 1.000 |
| odds_nba_prop_vig / NBA_props | NBA player-prop market mixture vig (median overround-1 at latest pregame snapshot across books at event/market); source data/odds_hist.db prop_lines columns snapshot_ts,commence_time,book,market,player,line,over_price,under_price | brier | 96944 | 320 | 862 | 0.24501 -> 0.24501 | -0.000000 | [-0.00000, 0.00000] | 0.8580 | 0.806 | 1.000 |
| odds_nba_prop_dispersion / NBA_props | NBA player-prop cross-book dispersion of de-vigged over probability at latest snapshot (avg within player/line std across books); source data/odds_hist.db prop_lines columns snapshot_ts,book,over_price,under_price,market,player,line | brier | 96786 | 320 | 858 | 0.24502 -> 0.24502 | 0.000000 | [-0.00000, 0.00000] | 0.6782 | 0.872 | 1.000 |
| odds_nba_prop_steam_aligned / NBA_props | NBA player-prop consensus de-vig over-prob movement latest-minus-earliest snapshot at event/market averaged across players, aligned to leg side (+YES/-NO); source data/odds_hist.db prop_lines snapshot_ts,commence_time,over_price,under_price | brier | 96944 | 320 | 862 | 0.24501 -> 0.24505 | 0.000042 | [0.00001, 0.00008] | 0.0157 | 0.343 | 0.986 |


No invented feature significantly improves OOS loss after BH/Holm; the only p<0.05 raw feature cell (NBA prop steam aligned, p=0.0137) is in the wrong direction (loss delta +8.9e-05, worse) and not significant after correction. See JSON for all Brier/log-loss p-values, CIs, source columns and descriptions.


## Design B folds and F3 secondary check

| fold / cell | n | dates | hit | avg ask | div mean | ROI pre | ROI post |
|---|---:|---:|---:|---:|---:|---:|---:|
| fold1_all | 76 | 2 | 1.0000 | 0.9113 | -0.0072 | 9.73% | 8.63% |
| fold1_div_gt_0 | 22 | 2 | 1.0000 | 0.9105 | 0.0079 | 9.84% | 8.74% |
| fold2_all | 142 | 3 | 0.7113 | 0.7458 | -0.0085 | -4.63% | -6.91% |
| fold2_div_gt_0 | 48 | 3 | 0.7083 | 0.7427 | 0.0143 | -4.63% | -6.90% |
| fold3_all | 244 | 3 | 0.8156 | 0.8500 | -0.0116 | -4.05% | -5.57% |
| fold3_div_gt_0 | 67 | 3 | 0.7164 | 0.8594 | 0.0123 | -16.64% | -18.13% |


Fold directions are inconsistent (fold1 positive, folds 2 and 3 negative for both all and div>0); the consistency gate fails. F3 coverage audit (CoS-064 G2): quote_time_log 652 snapshot files, 3,829,532 pregame rows / 85,261 tickers / 29 ET dates / 1,224 games; settled overlap 37,522 tickers / 25 ET dates; coverage gate pass = **True**. However, the real-leg divergence sample inside Design B test windows spans only 8 ET dates (<15) and quote_time_log contains no real-leg entry fills/book fair, so the F3 secondary execution check for this hypothesis is INCONCLUSIVE/limited; it cannot rescue an EDGE verdict.


## Gate checks

| gate requirement | result |
|---|---|
| fee_adjusted_roi_post_fee_gt_0 | FAIL |
| both_ci_lower_bounds_gt_0 | FAIL |
| bh_q_le_05_and_holm_le_05 | FAIL |
| n_ge_50_bets | PASS |
| n_ge_15_et_dates | FAIL |
| consistent_direction_across_folds | FAIL |
| beats_market_close_B1_brier_and_logloss | FAIL |
| beats_kalshi_mid_brier_and_logloss | FAIL |
| price_matched_placebo_not_beaten_by_real | PASS |


INCONCLUSIVE (joined legs <50) does not apply: 462 joined pregame legs >=50. Verdict: **NO EDGE**.


## Why no edge and limitations

- Only 8 usable pregame ET dates (Dec 8,11,16,17,18,21,23,25) after strict event matching, prior quote and spread filters; >=15-date EDGE gate structurally unreachable with current book snapshot coverage (Dec 1-26 only; Dec22 all live; Dec26-27 unmatched/missing; 28/559 game legs lack prior quote).

- Spread/total book fair derived from real-vig de-vigged book main lines via documented normal sigma calibrated on pre-2026-07 closing lines; exact alternate-point book rows existed on only 6/419 primary game legs (fair abs diff mean 0.0006, max 0.0035; no change in primary sign/ROI).

- Book B1 close matched 454/462 primary legs; 8 props missing because closing sharp line moved off the Kalshi threshold.

- Real Kalshi legs have no multi-season history before Sep 2026; full multi-season real-leg WF impossible. PBP feature_mart only contains 2026 season for NFL and tiny snapshots for other sports, so PBP features were WF tested chronologically within 2026; DuckDB odds_hist NBA prop features were tested multi-season 2023-24..2025-26.

- Matched props were mostly live in-game tickets (only 43/146 matched props were pregame settled); live legs excluded per brief.


The book-fair cheap signal is not merely absent after fees; it is negatively related to realized hit rate in this sample, while Kalshi quotes/mid out-calibrate book consensus. The strongest counterargument — market already prices it — is confirmed.


## Next branches (2)

1. Capture >=15 pregame ET dates of 5-minute-aligned book snapshots including exact alternate spread/total lines plus true entry bid/ask timestamps, then re-run the same preregistered divergence test with exact-point fair and >=50 bets/date coverage.

2. Test whether true Kalshi execution (bid-side fills/queue or wider real asks) or maker fill-conditional behavior changes the negative result, but do not make maker-ROI claims until shadow_quotes.db is populated and a fill-conditional simulation is run.


## Artifacts

- Report: `research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.md`
- Metrics: `research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.json`
- Script: `research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.py`
- Supporting work: `research/freebuff_runs/fbq988_work/` (all derived parquets, joins, bootstrap, feature discovery, ledger; no `_preds.csv` because verdict is not EDGE/DEPLOYABLE FIX).
