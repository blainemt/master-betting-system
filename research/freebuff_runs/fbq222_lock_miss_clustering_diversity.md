# FBQ-222: Same-slate lock-miss clustering forensics & anti-correlated diversity constraints

**Verdict: NO EDGE**  
(DEPLOYABLE FIX=False, EDGE=False)

## Hypothesis
Simultaneous 95%+ lock misses concentrate in structural clusters (same game blowout benching, same team collapse, same player foul/injury). A diversity-constrained ticket constructor (max-1 per team/game, script/stat diversity) should cut joint busts and raise out-of-sample all-K survival vs greedy highest-p_cal.

## Data and fixed split
- Historical panel: `fs_parlay_legs.parquet + fs_nba_base.parquet (NBA)`; raw rows=949,971; Nov 28-29 excluded=10,147; clean NBA rows=770,828 (2023-10-24..2026-04-12); team join coverage=1.000, spread coverage=1.000.
- Calibrated marginal p = `fair` (F1/F2) and `p` (F3); miss = 1-hit; q = 1-p. Slate = single calendar date; NBA only for F1/F2 (team/spread join).

| Fold | Train seasons | Test season | n train legs | n test legs | Train max date | Test min date | gid overlap |
|---|---|---|---:|---:|---|---|---:|
| F1 | 2023-24 | 2024-25 | 247,704 | 267,500 | 2024-04-14 | 2024-10-22 | 0 |
| F2 | 2023-24,2024-25 | 2025-26 | 515,204 | 255,624 | 2025-04-13 | 2025-10-21 | 0 |

- F3 forward secondary: `corr_legs.parquet (2026-27 forward real-ask panel)` n=59,616, dates=43, games=1889, 2026-11-01..2026-12-16, sport mix {'NCAAB': 51799, 'NBA': 7146, 'NHL': 671}; mean ask p=0.772, hit rate=0.759.

## 1. Pair miss-ratio forensics (exact unordered-pair sums)
Ratio = observed P(both miss) / independence P(both miss) using calibrated p; 95% CIs are 1,000-draw date-clustered bootstraps. Strata partition all same-date pairs.

| Fold | Pool | Scope | n legs | n dates | Total pair miss ratio |
|---|---|---|---:|---:|---:|
| F1 | P90 | test | 69,409 | 161 | 1.839 |
| F1 | P95 | test | 42,121 | 161 | 2.935 |
| F2 | P90 | test | 65,776 | 159 | 1.825 |
| F2 | P95 | test | 39,923 | 159 | 2.887 |

Stratified pair miss ratios (OOS test seasons, pool P90 / P95):

| Fold | Pool | Stratum | n pairs | obs both-miss | exp both-miss | miss ratio | 95% date CI | p(ratio<=1) | share of excess |
|---|---|---|---:|---:|---:|---:|---|---:|---:|
| F1 | P90 | same_player | 359,485 | 0.0092 | 0.0018 | 5.060 | [4.605, 5.577] | 0.0010 | 0.096 |
| F1 | P90 | same_team_diff_player | 2,462,186 | 0.0032 | 0.0019 | 1.739 | [1.582, 1.905] | 0.0010 | 0.123 |
| F1 | P90 | same_game_opponent | 2,789,384 | 0.0032 | 0.0019 | 1.741 | [1.567, 1.906] | 0.0010 | 0.139 |
| F1 | P90 | cross_game_same_stat | 3,418,881 | 0.0032 | 0.0018 | 1.773 | [1.587, 1.988] | 0.0010 | 0.172 |
| F1 | P90 | cross_game_diff_stat | 8,629,137 | 0.0034 | 0.0019 | 1.795 | [1.637, 1.967] | 0.0010 | 0.470 |
| F1 | P95 | same_player | 128,155 | 0.0056 | 0.0005 | 10.866 | [9.281, 12.443] | 0.0010 | 0.099 |
| F1 | P95 | same_team_diff_player | 906,913 | 0.0014 | 0.0005 | 2.682 | [2.329, 3.049] | 0.0010 | 0.122 |
| F1 | P95 | same_game_opponent | 1,027,905 | 0.0014 | 0.0005 | 2.634 | [2.273, 2.999] | 0.0010 | 0.134 |
| F1 | P95 | cross_game_same_stat | 1,365,998 | 0.0015 | 0.0005 | 2.924 | [2.432, 3.577] | 0.0010 | 0.204 |
| F1 | P95 | cross_game_diff_stat | 3,064,645 | 0.0015 | 0.0005 | 2.792 | [2.374, 3.191] | 0.0010 | 0.442 |
| F2 | P90 | same_player | 336,188 | 0.0095 | 0.0018 | 5.249 | [4.774, 5.759] | 0.0010 | 0.108 |
| F2 | P90 | same_team_diff_player | 2,252,412 | 0.0032 | 0.0019 | 1.741 | [1.591, 1.904] | 0.0010 | 0.130 |
| F2 | P90 | same_game_opponent | 2,549,004 | 0.0032 | 0.0019 | 1.696 | [1.538, 1.842] | 0.0010 | 0.138 |
| F2 | P90 | cross_game_same_stat | 3,008,014 | 0.0031 | 0.0018 | 1.729 | [1.552, 1.909] | 0.0010 | 0.164 |
| F2 | P90 | cross_game_diff_stat | 7,436,944 | 0.0034 | 0.0019 | 1.782 | [1.613, 1.967] | 0.0010 | 0.460 |
| F2 | P95 | same_player | 119,818 | 0.0056 | 0.0005 | 10.753 | [9.339, 12.161] | 0.0010 | 0.106 |
| F2 | P95 | same_team_diff_player | 829,705 | 0.0014 | 0.0005 | 2.611 | [2.214, 3.005] | 0.0010 | 0.124 |
| F2 | P95 | same_game_opponent | 940,972 | 0.0014 | 0.0005 | 2.682 | [2.341, 3.029] | 0.0010 | 0.146 |
| F2 | P95 | cross_game_same_stat | 1,205,291 | 0.0014 | 0.0005 | 2.755 | [2.245, 3.258] | 0.0010 | 0.191 |
| F2 | P95 | cross_game_diff_stat | 2,641,383 | 0.0015 | 0.0005 | 2.757 | [2.348, 3.225] | 0.0010 | 0.433 |

Favorite blowout spread buckets (|spread_proxy_home|; all pairs and same-game pairs):

| Fold | Pool | Bucket | n legs | All-pair ratio | Same-game ratio | Cross-game ratio | same-game n pairs |
|---|---|---|---:|---:|---:|---:|---:|
| F1 | P90 | low_lt4 | 20,561 | 1.930 | 1.964 | 1.868 | 1,671,348 |
| F1 | P90 | mid_4_8 | 17,854 | 1.703 | 1.747 | 1.628 | 1,442,275 |
| F1 | P90 | high_ge8 | 30,994 | 1.996 | 2.054 | 1.938 | 2,497,432 |
| F1 | P95 | low_lt4 | 12,442 | 2.872 | 3.002 | 2.639 | 610,070 |
| F1 | P95 | mid_4_8 | 10,828 | 2.893 | 3.024 | 2.670 | 529,245 |
| F1 | P95 | high_ge8 | 18,851 | 3.220 | 3.333 | 3.104 | 923,658 |
| F2 | P90 | low_lt4 | 22,333 | 1.848 | 2.015 | 1.631 | 1,773,154 |
| F2 | P90 | mid_4_8 | 17,863 | 1.977 | 2.098 | 1.726 | 1,397,678 |
| F2 | P90 | high_ge8 | 25,580 | 1.725 | 1.768 | 1.671 | 1,966,772 |
| F2 | P95 | low_lt4 | 13,609 | 3.036 | 3.242 | 2.765 | 657,537 |
| F2 | P95 | mid_4_8 | 10,830 | 3.333 | 3.516 | 2.950 | 513,473 |
| F2 | P95 | high_ge8 | 15,484 | 2.514 | 2.811 | 2.136 | 719,485 |

**Top structural drivers (by share of total pair-miss excess, pooled test seasons):**
1. `cross_game_diff_stat`: miss ratio=1.879, excess share=0.460
2. `cross_game_same_stat`: miss ratio=1.865, excess share=0.174
3. `same_game_opponent`: miss ratio=1.808, excess share=0.139
4. `same_team_diff_player`: miss ratio=1.826, excess share=0.125
5. `same_player`: miss ratio=5.673, excess share=0.102

**Ranked by per-pair miss ratio:** `same_player`=5.67; `cross_game_diff_stat`=1.88; `cross_game_same_stat`=1.87; `same_team_diff_player`=1.83; `same_game_opponent`=1.81. Same-player pairs are the most extreme; all strata sit above 1 (common same-date shock).

## 2. Ticket construction backtest (F1/F2 NBA)
Ticket cost = product of per-leg (ask + exact Kalshi taker fee); ROI = sum(all_hit - cost)/sum(cost). `team_bal`/`game_bal` use the minimal feasible cap `ceil(K/n_teams_or_games)` because F1/F2 NBA slates hold only ~2.7 games/date (max 6). Strict-cap fraction shows how often the cap is literally max-1.

### F1 P90 test-season tickets

| K | variant | n dates | eff team cap | eff game cap | survival | Δ survival vs greedy [95% date CI] | miss-var [95% CI] | ROI taker | mean same-game pairs |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 6 | team_bal | 129 | 1.42 | 2.54 | 0.8992 | 0.0000 [-0.0388, 0.0390] | 0.000 [-0.032, 0.034] | -0.1253 | 4.57 vs 6.11 |
| 6 | game_bal | 129 | 1.42 | 2.54 | 0.8915 | -0.0078 [-0.0310, 0.0155] | -0.016 [-0.072, 0.022] | -0.1332 | 4.43 vs 6.11 |
| 6 | anti_corr | 129 | 1.42 | 2.54 | 0.8760 | -0.0233 [-0.0775, 0.0310] | 0.018 [-0.023, 0.061] | -0.1448 | 4.35 vs 6.11 |
| 10 | team_bal | 121 | 2.45 | 4.42 | 0.8182 | -0.0083 [-0.0413, 0.0248] | 0.005 [-0.056, 0.076] | -0.2176 | 16.21 vs 18.61 |
| 10 | game_bal | 121 | 2.45 | 4.42 | 0.8347 | 0.0083 [-0.0165, 0.0331] | -0.027 [-0.076, 0.006] | -0.2021 | 15.84 vs 18.61 |
| 10 | anti_corr | 121 | 2.45 | 4.42 | 0.8017 | -0.0248 [-0.0826, 0.0331] | 0.015 [-0.059, 0.077] | -0.2252 | 15.62 vs 18.61 |
| 16 | team_bal | 101 | 3.47 | 6.92 | 0.6931 | -0.0198 [-0.0792, 0.0396] | 0.026 [-0.059, 0.129] | -0.3511 | 45.79 vs 50.35 |
| 16 | game_bal | 101 | 3.47 | 6.92 | 0.7228 | 0.0099 [-0.0198, 0.0396] | -0.003 [-0.016, 0.009] | -0.3244 | 45.83 vs 50.35 |
| 16 | anti_corr | 101 | 3.47 | 6.92 | 0.6436 | -0.0693 [-0.1683, 0.0297] | 0.144 [0.034, 0.268] | -0.3683 | 45.65 vs 50.35 |
| 25 | team_bal | 95 | 6.08 | 11.17 | 0.5895 | 0.0000 [-0.0421, 0.0421] | 0.062 [-0.046, 0.184] | -0.4635 | 122.39 vs 126.97 |
| 25 | game_bal | 95 | 6.08 | 11.17 | 0.6000 | 0.0105 [-0.0316, 0.0526] | 0.145 [-0.000, 0.330] | -0.4542 | 121.11 vs 126.97 |
| 25 | anti_corr | 95 | 6.08 | 11.17 | 0.5263 | -0.0632 [-0.1579, 0.0316] | 0.269 [0.084, 0.451] | -0.4885 | 120.51 vs 126.97 |
| 40 | team_bal | 64 | 8.05 | 16.08 | 0.4062 | 0.0312 [-0.0312, 0.0938] | 0.012 [-0.133, 0.118] | -0.6395 | 299.20 vs 307.39 |
| 40 | game_bal | 64 | 8.05 | 16.08 | 0.3906 | 0.0156 [-0.0469, 0.0781] | 0.012 [-0.040, 0.070] | -0.6547 | 299.17 vs 307.39 |
| 40 | anti_corr | 64 | 8.05 | 16.08 | 0.2656 | -0.1094 [-0.2500, 0.0312] | 0.425 [-0.006, 0.847] | -0.6914 | 299.05 vs 307.39 |

### F1 P95 test-season tickets

| K | variant | n dates | eff team cap | eff game cap | survival | Δ survival vs greedy [95% date CI] | miss-var [95% CI] | ROI taker | mean same-game pairs |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 6 | team_bal | 129 | 1.42 | 2.54 | 0.8992 | 0.0000 [-0.0388, 0.0390] | 0.000 [-0.032, 0.034] | -0.1253 | 4.57 vs 6.11 |
| 6 | game_bal | 129 | 1.42 | 2.54 | 0.8915 | -0.0078 [-0.0310, 0.0155] | -0.016 [-0.072, 0.022] | -0.1332 | 4.43 vs 6.11 |
| 6 | anti_corr | 129 | 1.42 | 2.54 | 0.8760 | -0.0233 [-0.0775, 0.0310] | 0.018 [-0.023, 0.061] | -0.1448 | 4.35 vs 6.11 |
| 10 | team_bal | 121 | 2.45 | 4.42 | 0.8182 | -0.0083 [-0.0413, 0.0248] | 0.005 [-0.056, 0.076] | -0.2176 | 16.21 vs 18.61 |
| 10 | game_bal | 121 | 2.45 | 4.42 | 0.8347 | 0.0083 [-0.0165, 0.0331] | -0.027 [-0.076, 0.006] | -0.2021 | 15.84 vs 18.61 |
| 10 | anti_corr | 121 | 2.45 | 4.42 | 0.8099 | -0.0165 [-0.0744, 0.0496] | -0.011 [-0.071, 0.044] | -0.2191 | 15.62 vs 18.61 |
| 16 | team_bal | 85 | 3.24 | 6.46 | 0.6588 | -0.0353 [-0.1059, 0.0235] | 0.032 [-0.071, 0.159] | -0.3838 | 41.86 vs 46.79 |
| 16 | game_bal | 85 | 3.24 | 6.46 | 0.7059 | 0.0118 [-0.0235, 0.0474] | -0.003 [-0.019, 0.007] | -0.3408 | 41.89 vs 46.79 |
| 16 | anti_corr | 85 | 3.24 | 6.46 | 0.6000 | -0.0941 [-0.2000, 0.0118] | 0.159 [0.027, 0.308] | -0.4209 | 41.68 vs 46.79 |
| 25 | team_bal | 92 | 5.99 | 10.98 | 0.5870 | 0.0000 [-0.0435, 0.0435] | 0.064 [-0.064, 0.192] | -0.4660 | 119.95 vs 124.37 |
| 25 | game_bal | 92 | 5.99 | 10.98 | 0.5978 | 0.0109 [-0.0326, 0.0652] | 0.150 [0.000, 0.340] | -0.4564 | 118.66 vs 124.37 |
| 25 | anti_corr | 92 | 5.99 | 10.98 | 0.5435 | -0.0435 [-0.1413, 0.0543] | 0.306 [0.099, 0.480] | -0.4822 | 118.04 vs 124.37 |
| 40 | team_bal | 25 | 5.92 | 11.80 | 0.4000 | 0.0000 [-0.1200, 0.1200] | 0.000 [-0.106, 0.115] | -0.6519 | 215.48 vs 225.24 |
| 40 | game_bal | 25 | 5.92 | 11.80 | 0.4000 | 0.0000 [-0.1600, 0.1600] | 0.000 [-0.160, 0.157] | -0.6531 | 215.24 vs 225.24 |
| 40 | anti_corr | 25 | 5.92 | 11.80 | 0.3200 | -0.0800 [-0.2800, 0.0800] | 0.522 [-0.080, 1.040] | -0.6758 | 215.24 vs 225.24 |

### F2 P90 test-season tickets

| K | variant | n dates | eff team cap | eff game cap | survival | Δ survival vs greedy [95% date CI] | miss-var [95% CI] | ROI taker | mean same-game pairs |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 6 | team_bal | 141 | 1.48 | 2.67 | 0.9078 | -0.0213 [-0.0496, 0.0000] | 0.017 [-0.043, 0.081] | -0.1169 | 4.95 vs 6.28 |
| 6 | game_bal | 141 | 1.48 | 2.67 | 0.9078 | -0.0213 [-0.0496, 0.0000] | 0.017 [-0.041, 0.072] | -0.1172 | 4.84 vs 6.28 |
| 6 | anti_corr | 141 | 1.48 | 2.67 | 0.9220 | -0.0071 [-0.0426, 0.0215] | 0.040 [-0.068, 0.175] | -0.0994 | 4.77 vs 6.28 |
| 10 | team_bal | 134 | 2.57 | 4.66 | 0.8433 | -0.0299 [-0.0746, 0.0075] | 0.038 [-0.005, 0.099] | -0.1933 | 17.46 vs 19.43 |
| 10 | game_bal | 134 | 2.57 | 4.66 | 0.8731 | 0.0000 [-0.0299, 0.0299] | 0.054 [-0.019, 0.189] | -0.1650 | 17.11 vs 19.43 |
| 10 | anti_corr | 134 | 2.57 | 4.66 | 0.8657 | -0.0075 [-0.0597, 0.0448] | 0.059 [-0.045, 0.166] | -0.1624 | 16.82 vs 19.43 |
| 16 | team_bal | 111 | 3.60 | 7.21 | 0.7387 | -0.0090 [-0.0631, 0.0450] | 0.043 [-0.015, 0.144] | -0.3077 | 47.97 vs 52.58 |
| 16 | game_bal | 111 | 3.60 | 7.21 | 0.7477 | 0.0000 [-0.0541, 0.0450] | 0.039 [-0.016, 0.122] | -0.3001 | 48.05 vs 52.58 |
| 16 | anti_corr | 111 | 3.60 | 7.21 | 0.7027 | -0.0450 [-0.1171, 0.0270] | 0.191 [0.036, 0.355] | -0.3115 | 47.97 vs 52.58 |
| 25 | team_bal | 114 | 6.36 | 11.72 | 0.5965 | 0.0175 [-0.0263, 0.0702] | -0.068 [-0.135, -0.015] | -0.4550 | 129.37 vs 133.75 |
| 25 | game_bal | 114 | 6.36 | 11.72 | 0.5877 | 0.0088 [-0.0265, 0.0439] | 0.001 [-0.075, 0.088] | -0.4632 | 128.22 vs 133.75 |
| 25 | anti_corr | 114 | 6.36 | 11.72 | 0.5526 | -0.0263 [-0.1140, 0.0614] | 0.143 [-0.007, 0.305] | -0.4622 | 127.70 vs 133.75 |
| 40 | team_bal | 73 | 8.36 | 16.71 | 0.3836 | -0.0274 [-0.0959, 0.0411] | 0.038 [-0.070, 0.172] | -0.6591 | 310.99 vs 319.89 |
| 40 | game_bal | 73 | 8.36 | 16.71 | 0.4247 | 0.0137 [-0.0414, 0.0822] | -0.017 [-0.222, 0.148] | -0.6240 | 311.01 vs 319.89 |
| 40 | anti_corr | 73 | 8.36 | 16.71 | 0.2192 | -0.1918 [-0.3014, -0.0685] | 0.488 [-0.014, 0.951] | -0.7453 | 310.89 vs 319.89 |

### F2 P95 test-season tickets

| K | variant | n dates | eff team cap | eff game cap | survival | Δ survival vs greedy [95% date CI] | miss-var [95% CI] | ROI taker | mean same-game pairs |
|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 6 | team_bal | 141 | 1.48 | 2.67 | 0.9078 | -0.0213 [-0.0496, 0.0000] | 0.017 [-0.043, 0.081] | -0.1169 | 4.95 vs 6.28 |
| 6 | game_bal | 141 | 1.48 | 2.67 | 0.9078 | -0.0213 [-0.0496, 0.0000] | 0.017 [-0.041, 0.072] | -0.1172 | 4.84 vs 6.28 |
| 6 | anti_corr | 141 | 1.48 | 2.67 | 0.9220 | -0.0071 [-0.0426, 0.0215] | 0.040 [-0.068, 0.175] | -0.1001 | 4.78 vs 6.28 |
| 10 | team_bal | 134 | 2.57 | 4.66 | 0.8433 | -0.0299 [-0.0746, 0.0075] | 0.038 [-0.005, 0.099] | -0.1933 | 17.46 vs 19.43 |
| 10 | game_bal | 134 | 2.57 | 4.66 | 0.8731 | 0.0000 [-0.0299, 0.0299] | 0.054 [-0.019, 0.189] | -0.1650 | 17.11 vs 19.43 |
| 10 | anti_corr | 134 | 2.57 | 4.66 | 0.8582 | -0.0149 [-0.0672, 0.0373] | 0.083 [-0.010, 0.188] | -0.1717 | 16.82 vs 19.43 |
| 16 | team_bal | 100 | 3.47 | 6.94 | 0.7300 | -0.0200 [-0.0900, 0.0400] | 0.051 [-0.009, 0.145] | -0.3162 | 45.74 vs 50.60 |
| 16 | game_bal | 100 | 3.47 | 6.94 | 0.7600 | 0.0100 [-0.0400, 0.0602] | 0.040 [-0.019, 0.132] | -0.2890 | 45.83 vs 50.60 |
| 16 | anti_corr | 100 | 3.47 | 6.94 | 0.6900 | -0.0600 [-0.1400, 0.0300] | 0.170 [0.043, 0.311] | -0.3324 | 45.69 vs 50.60 |
| 25 | team_bal | 109 | 6.28 | 11.55 | 0.5963 | 0.0183 [-0.0275, 0.0642] | -0.072 [-0.148, -0.012] | -0.4555 | 127.14 vs 131.50 |
| 25 | game_bal | 109 | 6.28 | 11.55 | 0.5872 | 0.0092 [-0.0275, 0.0550] | 0.001 [-0.074, 0.109] | -0.4641 | 125.97 vs 131.50 |
| 25 | anti_corr | 109 | 6.28 | 11.55 | 0.5505 | -0.0275 [-0.1193, 0.0550] | 0.154 [-0.038, 0.379] | -0.4742 | 125.52 vs 131.50 |
| 40 | team_bal | 16 | 7.69 | 15.38 | 0.2500 | -0.0625 [-0.2516, 0.1250] | -0.059 [-0.317, 0.219] | -0.7779 | 287.50 vs 296.50 |
| 40 | game_bal | 16 | 7.69 | 15.38 | 0.3125 | 0.0000 [-0.1875, 0.1875] | 0.066 [-0.141, 0.270] | -0.7238 | 287.50 vs 296.50 |
| 40 | anti_corr | 16 | 7.69 | 15.38 | 0.3125 | 0.0000 [-0.2500, 0.2500] | 0.781 [0.332, 1.207] | -0.6739 | 287.50 vs 296.50 |

## 3. F3 forward secondary (2026-27 full slate, strict-cap feasible)

### F3 P90

| K | variant | n dates | eff team cap | eff game cap | survival | Δ survival vs greedy [95% date CI] | miss-var diff [95% CI] | ROI taker |
|---|---|---:|---:|---:|---:|---|---|---:|
| 6 | team_bal | 25 | 1.00 | 1.00 | 0.8800 | 0.0000 [-0.1600, 0.1600] | 0.000 [-0.109, 0.122] | -0.0658 |
| 6 | game_bal | 25 | 1.00 | 1.00 | 0.8400 | -0.0400 [-0.2000, 0.1200] | 0.029 [-0.096, 0.134] | -0.1036 |
| 6 | anti_corr | 25 | 1.00 | 1.00 | 0.8000 | -0.0800 [-0.2800, 0.1200] | 0.054 [-0.067, 0.179] | -0.0952 |
| 10 | team_bal | 14 | 1.00 | 1.00 | 0.6429 | 0.0000 [-0.2143, 0.2143] | -0.429 [-1.251, 0.061] | -0.2785 |
| 10 | game_bal | 14 | 1.00 | 1.00 | 0.5714 | -0.0714 [-0.2143, 0.0000] | -0.015 [-0.138, 0.061] | -0.3534 |
| 10 | anti_corr | 14 | 1.00 | 1.00 | 0.4286 | -0.2143 [-0.4286, 0.0000] | -0.219 [-1.077, 0.474] | -0.4212 |
| 16 | team_bal | 2 | 1.00 | 1.50 | 0.5000 | 0.0000 [0.0000, 0.0000] | -4.000 [-4.000, 0.000] | -0.3408 |
| 16 | game_bal | 2 | 1.00 | 1.50 | 0.5000 | 0.0000 [0.0000, 0.0000] | -4.000 [-4.000, 0.000] | -0.2766 |
| 16 | anti_corr | 2 | 1.00 | 1.50 | 0.5000 | 0.0000 [0.0000, 0.0000] | -6.000 [-6.000, 0.000] | -0.2361 |
| 25 | team_bal | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.2187 |
| 25 | game_bal | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.2187 |
| 25 | anti_corr | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.2187 |
| 40 | team_bal | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.5785 |
| 40 | game_bal | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.5785 |
| 40 | anti_corr | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.5785 |

### F3 P95

| K | variant | n dates | eff team cap | eff game cap | survival | Δ survival vs greedy [95% date CI] | miss-var diff [95% CI] | ROI taker |
|---|---|---:|---:|---:|---:|---|---|---:|
| 6 | team_bal | 16 | 1.06 | 1.12 | 0.8125 | -0.0625 [-0.2500, 0.1250] | -0.125 [-0.457, 0.152] | -0.1434 |
| 6 | game_bal | 16 | 1.06 | 1.12 | 0.7500 | -0.1250 [-0.3125, 0.1250] | -0.090 [-0.410, 0.215] | -0.2142 |
| 6 | anti_corr | 16 | 1.06 | 1.12 | 0.7500 | -0.1250 [-0.3750, 0.0641] | -0.090 [-0.434, 0.188] | -0.1534 |
| 10 | team_bal | 6 | 1.00 | 1.00 | 0.6667 | -0.1667 [-0.5000, 0.0000] | -0.667 [-1.444, 0.250] | -0.2558 |
| 10 | game_bal | 6 | 1.00 | 1.00 | 0.6667 | -0.1667 [-0.5000, 0.0000] | -0.667 [-1.417, 0.250] | -0.2580 |
| 10 | anti_corr | 6 | 1.00 | 1.00 | 0.5000 | -0.3333 [-0.6667, 0.0000] | -0.694 [-1.528, 0.250] | -0.3383 |
| 16 | team_bal | 2 | 1.50 | 1.50 | 0.5000 | 0.0000 [0.0000, 0.0000] | -1.750 [-1.750, 0.000] | -0.4268 |
| 16 | game_bal | 2 | 1.50 | 1.50 | 0.5000 | 0.0000 [0.0000, 0.0000] | -1.750 [-1.750, 0.000] | -0.3959 |
| 16 | anti_corr | 2 | 1.50 | 1.50 | 0.5000 | 0.0000 [0.0000, 0.0000] | -1.750 [-1.750, 0.000] | -0.4072 |
| 25 | team_bal | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.2187 |
| 25 | game_bal | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.2187 |
| 25 | anti_corr | 1 | 1.00 | 2.00 | 1.0000 | 0.0000 [0.0000, 0.0000] | 0.000 [0.000, 0.000] | 0.2187 |
| 40 | - | 0 | - | - | - | infeasible | - | - |

## 4. Multiplicity and gate
- Registered tests: 349; BH q<=0.05: 108; Holm p<=0.05: 0; min BH q=0.003594; min Holm p=0.348651.
- Vote counts: DEPLOYABLE FIX=False, EDGE=False. Passing cells (both folds survival CI>0 + variance CI<0 + BH q<=0.05): 0.

## 5. Frozen evaluator and blind recompute
Frozen harness runs on ticket-level rows with price = pre-fee ticket price (product of leg asks) and harness taker fee; exact cent-rounded per-leg-fee ROI is in sections 2-3.
- Headline ticket variant `FBQ222_game_bal_P90_K40_ticket`: n=137, hit_rate=0.4088, ROI_post_fee=-0.4694, brier=0.3650, log_loss=0.9585, p_value_roi=NA.
- frozen `FBQ222_game_bal_P90_K40_ticket`: rc=0, tail=['  },', '  "logged_to": null', '}']
- blind `FBQ222_game_bal_P90_K40_ticket`: rc=0, stdout=    },
    "hit_rate": 0.40875912408759124,
    "hit_rate_wilson95": [
      0.3300202944904852,
      0.4924751538715798
    ],
    "prob_source": "p_model",
    "n_prob": 137,
    "brier": 0.3650129037992196,
    "log_loss": 0.9584773574655606,
    "ece_10bin": 0.3483444142032569,
    "brier_model": 0.3650129037992196,
    "brier_market": 0.3650129037992196,
    "brier_skill_vs_market": 0.0,
    "log_loss_market": 0.9584773574655606,
    "stake": "flat_$1",
    "liquidity_default": "taker",
  

## Limitations
- F1/F2 NBA panel holds only ~2.7 games/date (max 6), so strict max-1-per-game cannot build K>=6 same-date tickets; balanced caps are used and reported with effective cap values. F3 forward full-slate panel runs the strict construction.
- `fair` (F1/F2) and `p` (F3) are historical market/consensus probabilities; asks are translated proxy/real-ask prices. No live orders, no SQLite, no betting APIs.
- One ticket per feasible date per variant; expectation and variance comparisons use common feasible dates and 1,000-draw date-clustered bootstraps.
- F3 forward panel has only 43 cleaned dates (25 common feasible P90 dates at K=6, and 1-2 dates at K>=16), so F3 is a low-power strict-cap secondary check, not a gate fold.
- Exact Kalshi per-leg cent-rounded fees make cost>1 for high-K all-lock tickets (e.g., K=6 greedy mean cost ~1.03, K=40 ~1.14), so greedy and diversity tickets both lose money on average even at high hit rates; diversity does not fix fee drag.

## Artifacts
- `fbq222_lock_miss_clustering_diversity.py`
- `fbq222_lock_miss_clustering_diversity.json`
- `fbq222_lock_miss_clustering_diversity.md`
- `fbq222_work/eval/` (compact frozen-evaluator JSONs; raw prediction CSVs deleted)
