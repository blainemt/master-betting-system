# FBQ-236 — NFL Same-Game Script Joint Correlation Matrix (QB Pass Yds x WR/TE Rec Yds x RB Rush Yds x Spread/Dome)

**Study:** FBQ-236 | **Pillar:** correlations | **Parents:** FBQ-211, FBQ-190
**Generated (PT):** 2026-12-22T22:18:45 | **Runtime:** 22.0s | **Verdict:** **NO EDGE**

## 1. Hypothesis
Empirical NFL same-game prop pairs conditioned on spread/total/dome exhibit large, stable joint hit-rate lift (L = 1.08-1.35 for QB+WR1/TE1 and leading-RB+Game-Under) that persists across F1 and F2 and exceeds empirical Kalshi RFQ combo pricing adjustments.

## 2. Data, proxy notes, and leakage audit
- `fbq006_nfl_props_dataset.parquet`: 41038 rows raw; 257 excluded for Nov 28-29; 14504 matched main-line legs used (markets: {'player_reception_yds': 6399, 'player_receptions': 6076, 'player_rush_yds': 2029}; positions: {'WR': 6538, 'RB': 5052, 'TE': 2914}; seasons: {'2023': 4336, '2024': 4850, '2025': 5318}). Outcomes verified in the derived panel.
- `fs_nfl_dataset.parquet`: team/opponent/player join; team pass-yards proxy = sum of teammates' receiving yards per team-game (3646 team-game rows; mean ~237 yards). **No `player_pass_yds` prop market exists in the derived historical panels** (fbq006 / fs_nfl_contracts_features / fs_parlay_legs contain only receiving yards, rush yards, receptions). Families (a)/(b) are therefore tested with WR/TE pass-catcher stacks and opposing top receivers as pass-game proxies; the literal QB-pass-yards leg is unavailable.
- `rfq_fills.csv` and `data/real_kalshi_combos.jsonl` (read-only): 22 NFL-containing RFQ fills (Nov 25-29 2026; median n_legs=34.5000, median fill/fair=0.5224; 9 after excluding Nov 28-29). Real combo tickets with complete leg prices: 26 all-sport and 15 NFL-containing; empirical Kalshi RFQ combo price / product(leg prices) median = 2.013101088935351 for NFL tickets (q25=1.0250, q75=5.1995). This RFQ multiplier is used on combo asks for the post-haircut ROI. NFL same-game pair instances found in 2026 combo legs: 114 (all multi-leg tickets, no clean 2-leg SGP price panel).
- No SQLite database was opened. No live systems, recorders, or credentials were touched. All historical prices are book `best_over_prob`/`best_under_prob` proxies, not executable Kalshi asks.
- Marginal calibration: per-market Platt scaling on train seasons only (FBQ-188 prior-fit style). Copula: Gaussian bivariate copula on calibrated marginals with family-level rho fitted on train seasons only. Zero test outcomes are used in fitting. No `gid` overlap between train and test.

## 3. Folds (strict chronological walk-forward)
| Fold | Train | Test | n train pairs | n test pairs | n test games | train max date | test min date | gid overlap | rho by family |
|---|---|---|---:|---:|---:|---|---|---:|---|
| F1 | 2023-24 | 2024-25 | 3079 | 3520 | 190 | 2024-01-07 | 2024-09-05 | 0 | same_team_pass_yds=-0.070, cross_team_pass_yds=-0.011, same_team_rb_pass_yds=+0.036, script_fav_rb_over_own_wr_under=-0.115, script_fav_rb_over_opp_wr_over=-0.030 |
| F2 | 2023-24+2024-25 | 2025-26 | 6599 | 3715 | 194 | 2025-01-05 | 2025-09-04 | 0 | same_team_pass_yds=-0.052, cross_team_pass_yds=+0.030, same_team_rb_pass_yds=+0.017, script_fav_rb_over_own_wr_under=-0.052, script_fav_rb_over_opp_wr_over=-0.049 |

## 4. Results

### 4.1 Family-level OOS lift, copula Brier, and post-haircut RFQ combo ROI (taker fee)
Lift = P(A&B) / (pA*pB) with train-calibrated marginals (slope bounded 0.25-1.5); lift_emp = empirical joint / empirical marginal product. ROI uses combo ask = product(book leg asks) x RFQ multiplier 2.013, exact taker fee. p is conservative max of game- and date-clustered bootstrap; q is BH over all 228 tests.
| Fold | Family | n | games | hit joint | mean p_ind | lift | CI95 game | CI95 date | q_BH lift | lift_emp | emp CI date | copula Brier | ind Brier | dBrier (cop-ind) | CI date dBrier | q_BH Brier | ROI RFQ | CI95 game | CI95 date | q_BH ROI |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|---:|---:|---|---:|---:|---|---|---:|
| F1 | same_team_pass_yds | 1106 | 190 | 0.2523 | 0.2704 | 0.933 | [0.8221, 1.0524] | [0.8071, 1.0629] | 1.0000 | 0.977 | [0.9190, 1.0364] | 0.188721 | 0.188999 | -0.000278 | [-0.0010, 0.0005] | 1.0000 | -56.29% | [-0.6137, -0.5018] | [-0.6184, -0.5099] | 1.0000 |
| F1 | cross_team_pass_yds | 556 | 186 | 0.2662 | 0.2718 | 0.979 | [0.8189, 1.1407] | [0.7803, 1.1802] | 1.0000 | 1.042 | [0.9599, 1.1380] | 0.194826 | 0.194843 | -0.000017 | [-0.0002, 0.0002] | 1.0000 | -54.00% | [-0.6217, -0.4617] | [-0.6239, -0.4474] | 1.0000 |
| F1 | same_team_rb_pass_yds | 1231 | 189 | 0.2453 | 0.2476 | 0.991 | [0.8650, 1.1091] | [0.8423, 1.1356] | 1.0000 | 1.000 | [0.9360, 1.0695] | 0.185355 | 0.185296 | 0.000059 | [-0.0004, 0.0005] | 1.0000 | -57.43% | [-0.6259, -0.5226] | [-0.6404, -0.5035] | 1.0000 |
| F1 | script_fav_rb_over_own_wr_under | 392 | 117 | 0.2143 | 0.2277 | 0.941 | [0.7211, 1.1853] | [0.7240, 1.1509] | 1.0000 | 0.998 | [0.8781, 1.1261] | 0.167891 | 0.168043 | -0.000152 | [-0.0020, 0.0015] | 1.0000 | -62.44% | [-0.7145, -0.5346] | [-0.7137, -0.5382] | 1.0000 |
| F1 | script_fav_rb_over_opp_wr_over | 235 | 118 | 0.2213 | 0.2481 | 0.892 | [0.6517, 1.1502] | [0.6140, 1.1926] | 1.0000 | 0.954 | [0.7900, 1.1029] | 0.173146 | 0.173378 | -0.000232 | [-0.0008, 0.0004] | 1.0000 | -61.69% | [-0.7262, -0.5095] | [-0.7346, -0.4972] | 1.0000 |
| F2 | same_team_pass_yds | 1136 | 194 | 0.2210 | 0.2561 | 0.863 | [0.7444, 0.9923] | [0.7623, 0.9622] | 1.0000 | 1.007 | [0.9503, 1.0715] | 0.172742 | 0.173256 | -0.000514 | [-0.0009, -0.0000] | 0.5467 | -61.62% | [-0.6636, -0.5644] | [-0.6600, -0.5655] | 1.0000 |
| F2 | cross_team_pass_yds | 574 | 192 | 0.2021 | 0.2562 | 0.789 | [0.6484, 0.9400] | [0.6893, 0.8961] | 1.0000 | 0.997 | [0.9035, 1.1026] | 0.164870 | 0.164336 | 0.000535 | [0.0003, 0.0008] | 0.2278 | -64.97% | [-0.7102, -0.5833] | [-0.6958, -0.6014] | 1.0000 |
| F2 | same_team_rb_pass_yds | 1330 | 194 | 0.2075 | 0.2415 | 0.859 | [0.7566, 0.9635] | [0.7686, 0.9473] | 1.0000 | 0.959 | [0.9002, 1.0171] | 0.165892 | 0.165697 | 0.000195 | [0.0001, 0.0003] | 0.2278 | -63.96% | [-0.6825, -0.5964] | [-0.6747, -0.5986] | 1.0000 |
| F2 | script_fav_rb_over_own_wr_under | 430 | 123 | 0.3047 | 0.2357 | 1.292 | [1.0586, 1.5235] | [1.0434, 1.5468] | 0.2657 | 1.011 | [0.9435, 1.0709] | 0.217263 | 0.216062 | 0.001201 | [0.0002, 0.0022] | 0.2278 | -46.98% | [-0.5669, -0.3683] | [-0.5699, -0.3579] | 1.0000 |
| F2 | script_fav_rb_over_opp_wr_over | 245 | 123 | 0.2531 | 0.2412 | 1.049 | [0.7983, 1.3153] | [0.8206, 1.2848] | 1.0000 | 1.021 | [0.8940, 1.1190] | 0.189516 | 0.189273 | 0.000243 | [-0.0007, 0.0011] | 1.0000 | -55.86% | [-0.6663, -0.4488] | [-0.6573, -0.4616] | 1.0000 |

### 4.2 Stratified lift by spread / total / dome regime (game- and date-clustered CI)
| Fold | Family | Stratum | n | games | lift | CI95 game | CI95 date | q_BH lift | ROI RFQ | q_BH ROI |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|
| F1 | same_team_pass_yds | spread_bucket=close | 397 | 69 | 0.857 | [0.6751, 1.0558] | [0.6669, 1.0349] | 1.0000 | -59.85% | 1.0000 |
| F1 | same_team_pass_yds | spread_bucket=mid | 501 | 85 | 0.929 | [0.7667, 1.0818] | [0.7885, 1.0863] | 1.0000 | -56.50% | 1.0000 |
| F1 | same_team_pass_yds | spread_bucket=big | 208 | 36 | 1.091 | [0.7949, 1.4070] | [0.7118, 1.4598] | 1.0000 | -49.00% | 1.0000 |
| F1 | same_team_pass_yds | total_bucket=low_total | 395 | 70 | 0.939 | [0.7747, 1.1099] | [0.8091, 1.0783] | 1.0000 | -56.11% | 1.0000 |
| F1 | same_team_pass_yds | total_bucket=high_total | 711 | 120 | 0.930 | [0.7730, 1.0877] | [0.7710, 1.0937] | 1.0000 | -56.40% | 1.0000 |
| F1 | same_team_pass_yds | dome_regime=dome | 315 | 54 | 0.914 | [0.6947, 1.1384] | [0.7041, 1.1431] | 1.0000 | -57.16% | 1.0000 |
| F1 | same_team_pass_yds | dome_regime=outdoor | 791 | 136 | 0.941 | [0.8029, 1.0830] | [0.8074, 1.0827] | 1.0000 | -55.95% | 1.0000 |
| F1 | cross_team_pass_yds | spread_bucket=close | 198 | 66 | 1.077 | [0.8157, 1.3746] | [0.7099, 1.4177] | 1.0000 | -49.40% | 1.0000 |
| F1 | cross_team_pass_yds | spread_bucket=mid | 254 | 85 | 0.852 | [0.6091, 1.0919] | [0.6314, 1.0707] | 1.0000 | -59.95% | 1.0000 |
| F1 | cross_team_pass_yds | spread_bucket=big | 104 | 35 | 1.104 | [0.7447, 1.5281] | [0.7152, 1.4761] | 1.0000 | -48.19% | 1.0000 |
| F1 | cross_team_pass_yds | total_bucket=low_total | 197 | 66 | 1.050 | [0.7641, 1.3485] | [0.7897, 1.3351] | 1.0000 | -50.91% | 1.0000 |
| F1 | cross_team_pass_yds | total_bucket=high_total | 359 | 120 | 0.941 | [0.7375, 1.1495] | [0.7402, 1.1894] | 1.0000 | -55.70% | 1.0000 |
| F1 | cross_team_pass_yds | dome_regime=dome | 159 | 53 | 1.132 | [0.8509, 1.4332] | [0.8222, 1.4207] | 1.0000 | -46.84% | 1.0000 |
| F1 | cross_team_pass_yds | dome_regime=outdoor | 397 | 133 | 0.918 | [0.7287, 1.1201] | [0.7192, 1.1261] | 1.0000 | -56.88% | 1.0000 |
| F1 | same_team_rb_pass_yds | spread_bucket=close | 440 | 68 | 1.056 | [0.8471, 1.2824] | [0.8231, 1.2943] | 1.0000 | -54.68% | 1.0000 |
| F1 | same_team_rb_pass_yds | spread_bucket=mid | 563 | 85 | 0.967 | [0.7895, 1.1472] | [0.7828, 1.1427] | 1.0000 | -58.42% | 1.0000 |
| F1 | same_team_rb_pass_yds | spread_bucket=big | 228 | 36 | 0.924 | [0.6752, 1.1831] | [0.6647, 1.1488] | 1.0000 | -60.30% | 1.0000 |
| F1 | same_team_rb_pass_yds | total_bucket=low_total | 456 | 69 | 1.036 | [0.8515, 1.2290] | [0.8502, 1.2190] | 1.0000 | -55.53% | 1.0000 |
| F1 | same_team_rb_pass_yds | total_bucket=high_total | 775 | 120 | 0.964 | [0.7974, 1.1233] | [0.7798, 1.1718] | 1.0000 | -58.55% | 1.0000 |
| F1 | same_team_rb_pass_yds | dome_regime=dome | 336 | 54 | 1.157 | [0.9383, 1.3671] | [0.9350, 1.3765] | 0.8760 | -50.37% | 1.0000 |
| F1 | same_team_rb_pass_yds | dome_regime=outdoor | 895 | 135 | 0.929 | [0.7906, 1.0782] | [0.7344, 1.1166] | 1.0000 | -60.07% | 1.0000 |
| F1 | script_fav_rb_over_own_wr_under | spread_bucket=mid | 280 | 82 | 1.006 | [0.7486, 1.3067] | [0.7506, 1.2565] | 1.0000 | -59.90% | 1.0000 |
| F1 | script_fav_rb_over_own_wr_under | spread_bucket=big | 112 | 35 | 0.780 | [0.4223, 1.1897] | [0.5162, 1.1271] | 1.0000 | -68.79% | 1.0000 |
| F1 | script_fav_rb_over_own_wr_under | total_bucket=low_total | 140 | 39 | 0.938 | [0.5928, 1.2625] | [0.6139, 1.2685] | 1.0000 | -62.50% | 1.0000 |
| F1 | script_fav_rb_over_own_wr_under | total_bucket=high_total | 252 | 78 | 0.943 | [0.6413, 1.2614] | [0.6586, 1.2056] | 1.0000 | -62.41% | 1.0000 |
| F1 | script_fav_rb_over_own_wr_under | dome_regime=dome | 90 | 29 | 0.931 | [0.5865, 1.3263] | [0.6179, 1.2885] | 1.0000 | -62.93% | 1.0000 |
| F1 | script_fav_rb_over_own_wr_under | dome_regime=outdoor | 302 | 88 | 0.944 | [0.6833, 1.2224] | [0.6708, 1.2187] | 1.0000 | -62.30% | 1.0000 |
| F1 | script_fav_rb_over_opp_wr_over | spread_bucket=mid | 164 | 82 | 0.908 | [0.6363, 1.2104] | [0.5896, 1.2486] | 1.0000 | -61.00% | 1.0000 |
| F1 | script_fav_rb_over_opp_wr_over | spread_bucket=big | 71 | 36 | 0.854 | [0.4455, 1.3374] | [0.3525, 1.3051] | 1.0000 | -63.28% | 1.0000 |
| F1 | script_fav_rb_over_opp_wr_over | total_bucket=low_total | 79 | 40 | 0.971 | [0.5536, 1.4377] | [0.5732, 1.4179] | 1.0000 | -58.51% | 1.0000 |
| F1 | script_fav_rb_over_opp_wr_over | total_bucket=high_total | 156 | 78 | 0.852 | [0.5431, 1.1612] | [0.5249, 1.1817] | 1.0000 | -63.31% | 1.0000 |
| F1 | script_fav_rb_over_opp_wr_over | dome_regime=dome | 60 | 30 | 1.212 | [0.6085, 1.8167] | [0.6440, 1.7715] | 1.0000 | -48.20% | 1.0000 |
| F1 | script_fav_rb_over_opp_wr_over | dome_regime=outdoor | 175 | 88 | 0.782 | [0.5066, 1.0572] | [0.5059, 1.0624] | 1.0000 | -66.33% | 1.0000 |
| F2 | same_team_pass_yds | spread_bucket=close | 396 | 67 | 0.907 | [0.6964, 1.1119] | [0.6937, 1.1124] | 1.0000 | -59.63% | 1.0000 |
| F2 | same_team_pass_yds | spread_bucket=mid | 498 | 84 | 0.879 | [0.6963, 1.0614] | [0.6704, 1.0936] | 1.0000 | -60.93% | 1.0000 |
| F2 | same_team_pass_yds | spread_bucket=big | 242 | 43 | 0.757 | [0.5417, 0.9734] | [0.5808, 0.9323] | 1.0000 | -66.30% | 1.0000 |
| F2 | same_team_pass_yds | total_bucket=low_total | 355 | 61 | 0.781 | [0.5905, 0.9629] | [0.6395, 0.9302] | 1.0000 | -65.22% | 1.0000 |
| F2 | same_team_pass_yds | total_bucket=high_total | 781 | 133 | 0.900 | [0.7549, 1.0649] | [0.7564, 1.0324] | 1.0000 | -59.99% | 1.0000 |
| F2 | same_team_pass_yds | dome_regime=dome | 347 | 60 | 1.102 | [0.8402, 1.3399] | [0.8496, 1.3386] | 1.0000 | -51.01% | 1.0000 |
| F2 | same_team_pass_yds | dome_regime=outdoor | 789 | 134 | 0.757 | [0.6309, 0.8830] | [0.6343, 0.8884] | 1.0000 | -66.30% | 1.0000 |
| F2 | cross_team_pass_yds | spread_bucket=close | 201 | 67 | 0.738 | [0.5044, 0.9916] | [0.5095, 0.9844] | 1.0000 | -67.25% | 1.0000 |
| F2 | cross_team_pass_yds | spread_bucket=mid | 252 | 84 | 0.914 | [0.6817, 1.1673] | [0.6651, 1.1581] | 1.0000 | -59.40% | 1.0000 |
| F2 | cross_team_pass_yds | spread_bucket=big | 121 | 41 | 0.612 | [0.3833, 0.8571] | [0.4100, 0.8151] | 1.0000 | -72.76% | 1.0000 |
| F2 | cross_team_pass_yds | total_bucket=low_total | 176 | 59 | 0.665 | [0.4177, 0.9400] | [0.4933, 0.8476] | 1.0000 | -70.41% | 1.0000 |
| F2 | cross_team_pass_yds | total_bucket=high_total | 398 | 133 | 0.844 | [0.6672, 1.0247] | [0.7073, 1.0006] | 1.0000 | -62.56% | 1.0000 |
| F2 | cross_team_pass_yds | dome_regime=dome | 175 | 59 | 1.004 | [0.7551, 1.2862] | [0.7387, 1.2611] | 1.0000 | -55.49% | 1.0000 |
| F2 | cross_team_pass_yds | dome_regime=outdoor | 399 | 133 | 0.695 | [0.5285, 0.8790] | [0.5493, 0.8576] | 1.0000 | -69.13% | 1.0000 |
| F2 | same_team_rb_pass_yds | spread_bucket=close | 472 | 67 | 0.771 | [0.6094, 0.9543] | [0.5766, 0.9789] | 1.0000 | -67.63% | 1.0000 |
| F2 | same_team_rb_pass_yds | spread_bucket=mid | 570 | 84 | 0.916 | [0.7556, 1.0664] | [0.7652, 1.0716] | 1.0000 | -61.59% | 1.0000 |
| F2 | same_team_rb_pass_yds | spread_bucket=big | 288 | 43 | 0.890 | [0.6734, 1.1217] | [0.6685, 1.0979] | 1.0000 | -62.62% | 1.0000 |
| F2 | same_team_rb_pass_yds | total_bucket=low_total | 416 | 61 | 0.725 | [0.5600, 0.9085] | [0.5472, 0.9267] | 1.0000 | -69.53% | 1.0000 |
| F2 | same_team_rb_pass_yds | total_bucket=high_total | 914 | 133 | 0.920 | [0.7956, 1.0423] | [0.7978, 1.0493] | 1.0000 | -61.42% | 1.0000 |
| F2 | same_team_rb_pass_yds | dome_regime=dome | 406 | 60 | 0.990 | [0.7888, 1.2101] | [0.8154, 1.1533] | 1.0000 | -58.54% | 1.0000 |
| F2 | same_team_rb_pass_yds | dome_regime=outdoor | 924 | 134 | 0.802 | [0.6781, 0.9293] | [0.6960, 0.9319] | 1.0000 | -66.34% | 1.0000 |
| F2 | script_fav_rb_over_own_wr_under | spread_bucket=mid | 290 | 83 | 1.269 | [0.9936, 1.5701] | [0.9891, 1.5428] | 0.4983 | -47.81% | 1.0000 |
| F2 | script_fav_rb_over_own_wr_under | spread_bucket=big | 140 | 40 | 1.341 | [0.9274, 1.8052] | [0.9986, 1.7458] | 0.5467 | -45.25% | 1.0000 |
| F2 | script_fav_rb_over_own_wr_under | total_bucket=low_total | 122 | 35 | 1.318 | [0.9165, 1.7751] | [0.9144, 1.7397] | 0.6932 | -45.92% | 1.0000 |
| F2 | script_fav_rb_over_own_wr_under | total_bucket=high_total | 308 | 88 | 1.282 | [0.9819, 1.5688] | [0.9998, 1.5889] | 0.4859 | -47.40% | 1.0000 |
| F2 | script_fav_rb_over_own_wr_under | dome_regime=dome | 112 | 32 | 0.839 | [0.5261, 1.2173] | [0.4691, 1.2065] | 1.0000 | -65.58% | 1.0000 |
| F2 | script_fav_rb_over_own_wr_under | dome_regime=outdoor | 318 | 91 | 1.451 | [1.1514, 1.7365] | [1.1145, 1.7908] | 0.2278 | -40.49% | 1.0000 |
| F2 | script_fav_rb_over_opp_wr_over | spread_bucket=mid | 166 | 83 | 1.050 | [0.7478, 1.3457] | [0.6691, 1.4026] | 1.0000 | -55.83% | 1.0000 |
| F2 | script_fav_rb_over_opp_wr_over | spread_bucket=big | 79 | 40 | 1.049 | [0.6223, 1.5501] | [0.6137, 1.5082] | 1.0000 | -55.94% | 1.0000 |
| F2 | script_fav_rb_over_opp_wr_over | total_bucket=low_total | 70 | 35 | 1.188 | [0.6539, 1.7814] | [0.6550, 1.7419] | 1.0000 | -50.13% | 1.0000 |
| F2 | script_fav_rb_over_opp_wr_over | total_bucket=high_total | 175 | 88 | 0.994 | [0.7284, 1.2999] | [0.7040, 1.2576] | 1.0000 | -58.15% | 1.0000 |
| F2 | script_fav_rb_over_opp_wr_over | dome_regime=dome | 63 | 32 | 1.187 | [0.6622, 1.8045] | [0.6689, 1.7109] | 1.0000 | -50.32% | 1.0000 |
| F2 | script_fav_rb_over_opp_wr_over | dome_regime=outdoor | 182 | 91 | 1.002 | [0.7288, 1.2979] | [0.7372, 1.2566] | 1.0000 | -57.79% | 1.0000 |

### 4.3 Pooled OOS per family (descriptive)
| Family | n | games | hit joint | lift | CI95 game | CI95 date | lift_emp | dBrier (cop-ind) | CI95 date | ROI RFQ | CI95 date |
|---|---:|---:|---:|---:|---|---|---:|---:|---|---:|---|
| same_team_pass_yds | 2242 | 384 | 0.2364 | 0.898 | [0.8127, 0.9781] | [0.8187, 0.9782] | 0.992 | -0.000398 | [-0.0008, 0.0001] | -58.99% | [-0.6289, -0.5511] |
| cross_team_pass_yds | 1130 | 378 | 0.2336 | 0.885 | [0.7690, 0.9936] | [0.7690, 1.0102] | 1.024 | 0.000263 | [0.0001, 0.0004] | -59.56% | [-0.6471, -0.5379] |
| same_team_rb_pass_yds | 2561 | 383 | 0.2257 | 0.923 | [0.8384, 0.9995] | [0.8355, 1.0117] | 0.980 | 0.000129 | [-0.0001, 0.0003] | -60.82% | [-0.6476, -0.5686] |
| script_fav_rb_over_own_wr_under | 822 | 240 | 0.2616 | 1.128 | [0.9537, 1.3070] | [0.9539, 1.3046] | 1.013 | 0.000556 | [-0.0005, 0.0015] | -54.33% | [-0.6119, -0.4739] |
| script_fav_rb_over_opp_wr_over | 480 | 241 | 0.2375 | 0.971 | [0.7954, 1.1698] | [0.7863, 1.1455] | 0.988 | 0.000011 | [-0.0005, 0.0006] | -58.73% | [-0.6641, -0.5108] |

### 4.4 Frozen evaluator variants (combo_rfq_ask entry, taker fee, contract stake)
| Variant | Status | n | Hit | Brier | Brier market | Brier skill | ROI post-fee | Cluster CI | p(ROI<=0) |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| f1_all_pairs | logged | 3520 | 0.2457 | 0.185148 | 0.281997 | 0.3434 | -57.37% | [-0.6106717318725423, -0.5316773847664232] | 1.0000 |
| f2_all_pairs | logged | 3715 | 0.2250 | 0.175333 | 0.283560 | 0.3817 | -60.91% | [-0.6459038713449772, -0.5713300615706458] | 1.0000 |
| pooled_all_pairs | logged | 7235 | 0.2351 | 0.180108 | 0.282800 | 0.3631 | -59.18% | [-0.6195411906007565, -0.5606965206241384] | 1.0000 |
| pooled_same_team_pass_yds | logged | 2242 | 0.2364 | 0.180624 | 0.282828 | 0.3614 | -58.99% | [-0.627911092226134, -0.5492499390851519] | 1.0000 |
| pooled_cross_team_pass_yds | logged | 1130 | 0.2336 | 0.179610 | 0.284049 | 0.3677 | -59.56% | [-0.6470695581343069, -0.5452966767314299] | 1.0000 |
| pooled_same_team_rb_pass_yds | logged | 2561 | 0.2257 | 0.175247 | 0.284040 | 0.3830 | -60.82% | [-0.6404826845258286, -0.5773174068353681] | 1.0000 |
| pooled_script_fav_rb_over_own_wr_under | logged | 822 | 0.2616 | 0.193718 | 0.277494 | 0.3019 | -54.33% | [-0.6102436265736498, -0.47492363567347173] | 1.0000 |
| pooled_script_fav_rb_over_opp_wr_over | logged | 480 | 0.2375 | 0.181502 | 0.282197 | 0.3568 | -58.73% | [-0.6656790958754427, -0.5105558791179836] | 1.0000 |

### 4.5 Multiplicity and gates
- Tests run across all lift, copula Brier-diff, and ROI cells: **228** ({'joint_lift': 76, 'copula_brier_diff': 76, 'roi_rfq_taker': 76}).
- BH q<=0.05 survivors: **0**; Holm survivors: **0**; min p=0.001998.
- EDGE gate (replicated lift>1.08 + positive post-haircut ROI in F1 and F2, clustered CI>0, BH q<=0.05): **False**.
- DEPLOYABLE FIX gate (copula beats independence in both folds): **False**.
- Blind recompute: **PROMOTE_OK** (rc=0).

### 4.6 Forward F3 (2026-27 real-ask panel)
- **Unavailable for NFL**: `fs_parlay_forward_legs.parquet` has 0 NFL rows. Real 2026 combo fills (Nov 21-28) are descriptive only and Nov 28-29 are excluded.

## 5. Mechanism and verdict
Joint hit-rate lift exists only weakly/instably and does not clear the Kalshi RFQ combo tax plus fee in both folds. No pair family meets the EDGE gate and no copula meets the DEPLOYABLE FIX gate in both folds.

## 6. Hard-rule and disk hygiene notes
- SQLite databases were never opened. No recorder/live model/order API was touched. No credential file was read.
- Temporary prediction CSVs were deleted immediately after frozen_evaluator/blind_recompute; only compact JSON, markdown, script, and per-variant eval JSONs remain in `fbq236_work/eval/`.

## 7. Artifacts
- `fbq236_nfl_gamescript_joint_correlation.py`
- `fbq236_nfl_gamescript_joint_correlation.json`
- `fbq236_nfl_gamescript_joint_correlation.md`
- `fbq236_work/eval/` (compact frozen-evaluator JSONs)
