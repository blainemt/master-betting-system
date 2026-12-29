# FBQ-754: Dabble 16-leg Hedge versus staged and mega Kalshi combos
**Verdict: NO EDGE**. OOS Brier/log-loss improvement over parent and market in both F1/F2: False. Fee-adjusted ROI CI>0 (both game- and date-cluster) on >=50 slips: False.
## Data, splits, and guardrails
- Historical real-vig panel: 310,108 legs after spread/filter; translated_main_fair used=0; NBA DNP excluded=0; Nov 28-29 excluded; exact ceil taker fee applied.
- F1: test rows=81,530 (190 ET dates, 720 games); sports={'NBA': 49814, 'NFL': 25713, 'NHL': 6003, 'NCAAB': 0}; train seasons=['2023-24'].
- F2: test rows=115,086 (196 ET dates, 6360 games); sports={'NBA': 46832, 'NCAAB': 33105, 'NFL': 29029, 'NHL': 6120}; train seasons=['2023-24', '2024-25'].
- F3 real Kalshi: 30,785 settled side rows, 15,703 tickers, 18 ET dates (2026-12-03..2026-12-25), 208 games; coverage gate=True (>=15 dates and >=23k legs); NBA DNP excluded=0.
- No SQLite database was opened/written; no maker-ROI claim (shadow_quotes.db is 0 bytes); no live wiring/bets/APIs.

## Predictive walk-forward results (real-vig market vs parent vs extended)
| Fold | Brier market | Brier parent | Brier extended | LogLoss market | LogLoss parent | LogLoss extended |
|---|---:|---:|---:|---:|---:|---:|
| F1 | 0.244512 | 0.244422 | 0.244460 | 0.681932 | 0.681748 | 0.681823 |
| F2 | 0.241112 | 0.240976 | 0.240980 | 0.673645 | 0.673351 | 0.673359 |

Clustered comparisons (difference = extended minus baseline; negative = better):

| Fold | Comparison | Metric | Cluster | Est | 95% CI | p | BH q | Holm q |
|---|---|---|---|---:|---:|---:|---:|---:|
| F1 | ext_vs_parent | brier | gid | 0.000037 | [0.000008, 0.000068] | 0.0120 | 0.0275 | 1.0000 |
| F1 | ext_vs_parent | brier | date | 0.000037 | [0.000001, 0.000072] | 0.0460 | 0.0833 | 1.0000 |
| F1 | ext_vs_parent | logloss | gid | 0.000075 | [0.000014, 0.000138] | 0.0120 | 0.0275 | 1.0000 |
| F1 | ext_vs_parent | logloss | date | 0.000075 | [-0.000001, 0.000147] | 0.0540 | 0.0970 | 1.0000 |
| F1 | ext_vs_market | brier | gid | -0.000053 | [-0.000240, 0.000142] | 0.5300 | 0.6939 | 1.0000 |
| F1 | ext_vs_market | brier | date | -0.000053 | [-0.000248, 0.000140] | 0.6000 | 0.7578 | 1.0000 |
| F1 | ext_vs_market | logloss | gid | -0.000109 | [-0.000491, 0.000287] | 0.5340 | 0.6939 | 1.0000 |
| F1 | ext_vs_market | logloss | date | -0.000109 | [-0.000507, 0.000282] | 0.6000 | 0.7578 | 1.0000 |
| F1 | parent_vs_market | brier | gid | -0.000090 | [-0.000267, 0.000098] | 0.3240 | 0.4920 | 1.0000 |
| F1 | parent_vs_market | brier | date | -0.000090 | [-0.000273, 0.000091] | 0.3360 | 0.5065 | 1.0000 |
| F1 | parent_vs_market | logloss | gid | -0.000184 | [-0.000544, 0.000193] | 0.3260 | 0.4932 | 1.0000 |
| F1 | parent_vs_market | logloss | date | -0.000184 | [-0.000556, 0.000184] | 0.3400 | 0.5088 | 1.0000 |
| F2 | ext_vs_parent | brier | gid | 0.000004 | [-0.000009, 0.000017] | 0.5120 | 0.6888 | 1.0000 |
| F2 | ext_vs_parent | brier | date | 0.000004 | [-0.000008, 0.000018] | 0.4480 | 0.6251 | 1.0000 |
| F2 | ext_vs_parent | logloss | gid | 0.000009 | [-0.000019, 0.000034] | 0.5280 | 0.6939 | 1.0000 |
| F2 | ext_vs_parent | logloss | date | 0.000009 | [-0.000017, 0.000037] | 0.4700 | 0.6514 | 1.0000 |
| F2 | ext_vs_market | brier | gid | -0.000132 | [-0.000250, -0.000016] | 0.0280 | 0.0593 | 1.0000 |
| F2 | ext_vs_market | brier | date | -0.000132 | [-0.000259, -0.000019] | 0.0280 | 0.0593 | 1.0000 |
| F2 | ext_vs_market | logloss | gid | -0.000285 | [-0.000530, -0.000048] | 0.0180 | 0.0400 | 1.0000 |
| F2 | ext_vs_market | logloss | date | -0.000285 | [-0.000543, -0.000054] | 0.0240 | 0.0516 | 1.0000 |
| F2 | parent_vs_market | brier | gid | -0.000136 | [-0.000253, -0.000021] | 0.0240 | 0.0516 | 1.0000 |
| F2 | parent_vs_market | brier | date | -0.000136 | [-0.000259, -0.000025] | 0.0240 | 0.0516 | 1.0000 |
| F2 | parent_vs_market | logloss | gid | -0.000294 | [-0.000536, -0.000060] | 0.0160 | 0.0361 | 1.0000 |
| F2 | parent_vs_market | logloss | date | -0.000294 | [-0.000545, -0.000071] | 0.0180 | 0.0400 | 1.0000 |
| F3frozen | ext_vs_mid | brier | gid | 0.000102 | [0.000092, 0.000111] | 0.0000 | 0.0000 | 0.0000 |
| F3frozen | ext_vs_mid | brier | date | 0.000102 | [0.000090, 0.000114] | 0.0000 | 0.0000 | 0.0000 |
| F3frozen | ext_vs_mid | logloss | gid | 0.000324 | [0.000287, 0.000357] | 0.0000 | 0.0000 | 0.0000 |
| F3frozen | ext_vs_mid | logloss | date | 0.000324 | [0.000287, 0.000359] | 0.0000 | 0.0000 | 0.0000 |
| F3frozen | ext_vs_parent | brier | gid | 0.000007 | [0.000005, 0.000008] | 0.0000 | 0.0000 | 0.0000 |
| F3frozen | ext_vs_parent | brier | date | 0.000007 | [0.000005, 0.000008] | 0.0000 | 0.0000 | 0.0000 |
| F3frozen | ext_vs_parent | logloss | gid | 0.000021 | [0.000018, 0.000024] | 0.0000 | 0.0000 | 0.0000 |
| F3frozen | ext_vs_parent | logloss | date | 0.000021 | [0.000018, 0.000024] | 0.0000 | 0.0000 | 0.0000 |

New candidate variable sweep vs parent (pooled test rows per sport/fold; Brier, gid cluster; p/q=0.0000 means bootstrap floor):

| Test key | Brier diff vs parent | 95% CI | p | BH q |
|---|---:|---:|---:|---:|
| F1|cand_NBA_new_close_rate|brier|gid | 2.071e-07 | [-1.628e-07, 5.985e-07] | 0.3060 | 0.4698 |
| F1|cand_NBA_new_foul_rate|brier|gid | 4.157e-08 | [-8.452e-08, 1.553e-07] | 0.4680 | 0.6508 |
| F1|cand_NBA_new_min_cv|brier|gid | 2.166e-07 | [1.200e-07, 3.155e-07] | 0.0000 | 0.0000 |
| F1|cand_NBA_new_shot3|brier|gid | 1.174e-07 | [-6.034e-08, 2.806e-07] | 0.1800 | 0.3010 |
| F1|cand_NBA_new_side_nearmiss|brier|gid | 1.585e-06 | [-4.173e-07, 3.691e-06] | 0.1280 | 0.2158 |
| F1|cand_NFL_new_close_rate|brier|gid | 4.013e-07 | [-9.074e-07, 1.706e-06] | 0.5480 | 0.7054 |
| F1|cand_NFL_new_side_nearmiss|brier|gid | 6.364e-05 | [2.023e-05, 1.049e-04] | 0.0040 | 0.0096 |
| F1|cand_NHL_new_close_rate|brier|gid | 1.256e-06 | [3.021e-07, 2.236e-06] | 0.0060 | 0.0140 |
| F1|cand_NHL_new_side_nearmiss|brier|gid | -3.774e-05 | [-1.038e-04, 2.097e-05] | 0.2200 | 0.3563 |
| F2|cand_NBA_new_close_rate|brier|gid | 2.818e-09 | [-2.536e-07, 2.371e-07] | 0.9780 | 1.0000 |
| F2|cand_NBA_new_foul_rate|brier|gid | 2.591e-08 | [-8.476e-08, 1.476e-07] | 0.6600 | 0.8161 |
| F2|cand_NBA_new_min_cv|brier|gid | 5.821e-08 | [-4.105e-08, 1.598e-07] | 0.2660 | 0.4193 |
| F2|cand_NBA_new_shot3|brier|gid | 2.070e-08 | [-8.546e-08, 1.342e-07] | 0.7000 | 0.8503 |
| F2|cand_NBA_new_side_nearmiss|brier|gid | 1.789e-06 | [-3.770e-06, 6.897e-06] | 0.5180 | 0.6901 |
| F2|cand_NFL_new_close_rate|brier|gid | 8.794e-08 | [-1.820e-07, 3.638e-07] | 0.5220 | 0.6910 |
| F2|cand_NFL_new_side_nearmiss|brier|gid | -9.738e-07 | [-3.541e-06, 1.479e-06] | 0.4740 | 0.6525 |
| F2|cand_NHL_new_close_rate|brier|gid | 4.936e-07 | [2.585e-07, 7.213e-07] | 0.0000 | 0.0000 |
| F2|cand_NHL_new_side_nearmiss|brier|gid | 5.513e-05 | [-1.088e-04, 2.095e-04] | 0.5180 | 0.6901 |
| F3frozen|cand_new_close_line|brier|gid | -6.945e-07 | [-7.895e-07, -6.019e-07] | 0.0000 | 0.0000 |
| F3frozen|cand_new_foul_rate|brier|gid | 7.972e-09 | [-1.901e-09, 1.776e-08] | 0.1200 | 0.2040 |
| F3frozen|cand_new_min_cv|brier|gid | 1.005e-07 | [9.370e-08, 1.072e-07] | 0.0000 | 0.0000 |
| F3frozen|cand_new_pbp_clutch|brier|gid | 1.173e-07 | [7.297e-08, 1.552e-07] | 0.0000 | 0.0000 |
| F3frozen|cand_new_pbp_three|brier|gid | 1.218e-07 | [8.498e-08, 1.593e-07] | 0.0000 | 0.0000 |
| F3frozen|cand_new_shot3|brier|gid | 7.772e-09 | [-1.159e-08, 2.714e-08] | 0.4820 | 0.6613 |
| F3frozen|cand_new_side_nearmiss_line|brier|gid | 4.206e-06 | [3.635e-06, 4.740e-06] | 0.0000 | 0.0000 |

## Dabble 16-leg Hedge vs staged/mega Kalshi combos (F1/F2, $100 budget per slate)
Recorded payout table only (no synthetic multiplier). One leg per game; one stat per player; min 2 teams. All P/L values are dollars per $100 budget; ROI = P/L / 100. Kalshi combo prices are synthetic products of independent cross-game real-vig asks + exact combo fee (not same-player SGP).

| Fold | Variant | Slates | Hedge P/L | Mega16 P/L | Singles16 P/L | Staged2 par P/L | Staged2 seq P/L | Hedge EV(model) | Mega EV(model) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | fair_even | 117 | -70.51 | -100.00 | -11.26 | 39.52 | -100.00 | -0.467 | -0.998 |
| F1 | market_p | 117 | 100433.76 | -43.07 | -3.31 | -15.36 | -44.35 | 626.444 | -0.635 |
| F1 | model_edge | 117 | -91.45 | -100.00 | -18.12 | -100.00 | -100.00 | -0.685 | -0.996 |
| F1 | model_p | 117 | 108720.09 | -37.96 | -3.23 | -25.07 | -39.35 | 627.999 | -0.631 |
| F1 | nearmiss_high | 117 | 32.91 | -100.00 | -8.46 | -79.87 | -99.99 | 5.552 | -0.967 |
| F1 | nearmiss_tilt | 117 | 81225.21 | -6.57 | -3.95 | -16.70 | -9.85 | 329.144 | -0.682 |
| F1 | standard_pick | 117 | -46.58 | -100.00 | -9.37 | -25.70 | -99.99 | 0.075 | -0.996 |
| F2 | fair_even | 117 | -76.92 | -100.00 | -8.25 | 106.06 | -100.00 | -0.482 | -0.999 |
| F2 | market_p | 117 | 97399.15 | -59.02 | -3.40 | -33.27 | -59.69 | 680.611 | -0.579 |
| F2 | model_edge | 117 | -88.03 | -100.00 | -11.39 | 167.48 | -100.00 | -0.765 | -0.997 |
| F2 | model_p | 117 | 105953.42 | 130.94 | -2.65 | -12.34 | 120.97 | 681.012 | -0.578 |
| F2 | nearmiss_high | 117 | 205.98 | -100.00 | -10.47 | -86.09 | -99.99 | 8.917 | -0.949 |
| F2 | nearmiss_tilt | 117 | 28336.75 | -85.60 | -5.54 | -29.13 | -85.76 | 378.940 | -0.649 |
| F2 | standard_pick | 117 | -65.81 | -100.00 | -11.71 | -41.51 | -99.99 | 0.118 | -0.996 |

Primary slate contrasts (model_p selection, paired difference per $100 budget):

| Fold | Variant | Contrast | Cluster | Est | 95% CI | p | BH q |
|---|---|---|---|---:|---:|---:|---:|
| F1 | fair_even | hedge_minus_mega | date | 0.2949 | [0.1154, 0.5342] | 0.0000 | 0.0000 |
| F1 | fair_even | hedge_minus_mega | anchor_gid | 0.2949 | [0.1153, 0.5087] | 0.0000 | 0.0000 |
| F1 | fair_even | hedge_minus_singles | date | -0.5925 | [-0.7516, -0.3776] | 0.0000 | 0.0000 |
| F1 | fair_even | hedge_minus_singles | anchor_gid | -0.5925 | [-0.7515, -0.3954] | 0.0000 | 0.0000 |
| F1 | fair_even | staged_par_minus_singles | date | 0.5078 | [-0.8944, 2.5981] | 0.8240 | 0.9559 |
| F1 | fair_even | staged_par_minus_singles | anchor_gid | 0.5078 | [-0.9027, 2.6164] | 0.8300 | 0.9602 |
| F1 | fair_even | staged_seq_minus_mega | date | 0.0000 | [0.0000, 0.0001] | 0.0000 | 0.0000 |
| F1 | fair_even | staged_seq_minus_mega | anchor_gid | 0.0000 | [0.0000, 0.0001] | 0.0000 | 0.0000 |
| F1 | model_edge | hedge_minus_mega | date | 0.0855 | [0.0470, 0.1325] | 0.0000 | 0.0000 |
| F1 | model_edge | hedge_minus_mega | anchor_gid | 0.0855 | [0.0427, 0.1368] | 0.0000 | 0.0000 |
| F1 | model_edge | hedge_minus_singles | date | -0.7333 | [-0.7709, -0.6931] | 0.0000 | 0.0000 |
| F1 | model_edge | hedge_minus_singles | anchor_gid | -0.7333 | [-0.7751, -0.6912] | 0.0000 | 0.0000 |
| F1 | model_edge | staged_par_minus_singles | date | -0.8188 | [-0.8628, -0.7745] | 0.0000 | 0.0000 |
| F1 | model_edge | staged_par_minus_singles | anchor_gid | -0.8188 | [-0.8634, -0.7754] | 0.0000 | 0.0000 |
| F1 | model_edge | staged_seq_minus_mega | date | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| F1 | model_edge | staged_seq_minus_mega | anchor_gid | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| F1 | model_p | hedge_minus_mega | date | 1087.5804 | [574.1661, 1602.1774] | 0.0000 | 0.0000 |
| F1 | model_p | hedge_minus_mega | anchor_gid | 1087.5804 | [580.2382, 1674.2190] | 0.0000 | 0.0000 |
| F1 | model_p | hedge_minus_singles | date | 1087.2332 | [573.5823, 1601.8990] | 0.0000 | 0.0000 |
| F1 | model_p | hedge_minus_singles | anchor_gid | 1087.2332 | [579.4676, 1674.1972] | 0.0000 | 0.0000 |
| F1 | model_p | staged_par_minus_singles | date | -0.2184 | [-0.3800, -0.0410] | 0.0280 | 0.0593 |
| F1 | model_p | staged_par_minus_singles | anchor_gid | -0.2184 | [-0.3751, -0.0517] | 0.0200 | 0.0442 |
| F1 | model_p | staged_seq_minus_mega | date | -0.0139 | [-0.0259, -0.0038] | 0.0000 | 0.0000 |
| F1 | model_p | staged_seq_minus_mega | anchor_gid | -0.0139 | [-0.0270, -0.0036] | 0.0000 | 0.0000 |
| F1 | nearmiss_tilt | hedge_minus_mega | date | 812.3178 | [382.9850, 1315.4057] | 0.0000 | 0.0000 |
| F1 | nearmiss_tilt | hedge_minus_mega | anchor_gid | 812.3178 | [386.3762, 1328.0660] | 0.0000 | 0.0000 |
| F1 | nearmiss_tilt | hedge_minus_singles | date | 812.2917 | [382.6052, 1315.8849] | 0.0000 | 0.0000 |
| F1 | nearmiss_tilt | hedge_minus_singles | anchor_gid | 812.2917 | [385.6622, 1328.6984] | 0.0000 | 0.0000 |
| F1 | nearmiss_tilt | staged_par_minus_singles | date | -0.1275 | [-0.3735, 0.1368] | 0.2940 | 0.4582 |
| F1 | nearmiss_tilt | staged_par_minus_singles | anchor_gid | -0.1275 | [-0.3509, 0.1463] | 0.3640 | 0.5369 |
| F1 | nearmiss_tilt | staged_seq_minus_mega | date | -0.0328 | [-0.0613, -0.0091] | 0.0000 | 0.0000 |
| F1 | nearmiss_tilt | staged_seq_minus_mega | anchor_gid | -0.0328 | [-0.0637, -0.0094] | 0.0000 | 0.0000 |
| F1 | standard_pick | hedge_minus_mega | date | 0.5342 | [0.2393, 0.8506] | 0.0000 | 0.0000 |
| F1 | standard_pick | hedge_minus_mega | anchor_gid | 0.5342 | [0.2691, 0.8675] | 0.0000 | 0.0000 |
| F1 | standard_pick | hedge_minus_singles | date | -0.3721 | [-0.6386, -0.0743] | 0.0180 | 0.0400 |
| F1 | standard_pick | hedge_minus_singles | anchor_gid | -0.3721 | [-0.6200, -0.0595] | 0.0120 | 0.0275 |
| F1 | standard_pick | staged_par_minus_singles | date | -0.1633 | [-0.9128, 1.0133] | 0.6520 | 0.8086 |
| F1 | standard_pick | staged_par_minus_singles | anchor_gid | -0.1633 | [-0.9174, 1.0071] | 0.6380 | 0.8009 |
| F1 | standard_pick | staged_seq_minus_mega | date | 0.0001 | [0.0000, 0.0001] | 0.0000 | 0.0000 |
| F1 | standard_pick | staged_seq_minus_mega | anchor_gid | 0.0001 | [0.0001, 0.0001] | 0.0000 | 0.0000 |
| F2 | fair_even | hedge_minus_mega | date | 0.2308 | [0.1325, 0.3504] | 0.0000 | 0.0000 |
| F2 | fair_even | hedge_minus_mega | anchor_gid | 0.2308 | [0.1368, 0.3504] | 0.0000 | 0.0000 |
| F2 | fair_even | hedge_minus_singles | date | -0.6867 | [-0.7657, -0.5872] | 0.0000 | 0.0000 |
| F2 | fair_even | hedge_minus_singles | anchor_gid | -0.6867 | [-0.7630, -0.5938] | 0.0000 | 0.0000 |
| F2 | fair_even | staged_par_minus_singles | date | 1.1430 | [-0.9109, 3.9056] | 0.4180 | 0.5994 |
| F2 | fair_even | staged_par_minus_singles | anchor_gid | 1.1430 | [-0.9014, 3.8493] | 0.3900 | 0.5632 |
| F2 | fair_even | staged_seq_minus_mega | date | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| F2 | fair_even | staged_seq_minus_mega | anchor_gid | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| F2 | model_edge | hedge_minus_mega | date | 0.1197 | [0.0470, 0.2179] | 0.0000 | 0.0000 |
| F2 | model_edge | hedge_minus_mega | anchor_gid | 0.1197 | [0.0513, 0.2009] | 0.0000 | 0.0000 |
| F2 | model_edge | hedge_minus_singles | date | -0.7664 | [-0.8340, -0.6830] | 0.0000 | 0.0000 |
| F2 | model_edge | hedge_minus_singles | anchor_gid | -0.7664 | [-0.8332, -0.6950] | 0.0000 | 0.0000 |
| F2 | model_edge | staged_par_minus_singles | date | 1.7888 | [-0.9153, 7.2334] | 0.6700 | 0.8211 |
| F2 | model_edge | staged_par_minus_singles | anchor_gid | 1.7888 | [-0.9151, 7.1405] | 0.7640 | 0.9088 |
| F2 | model_edge | staged_seq_minus_mega | date | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| F2 | model_edge | staged_seq_minus_mega | anchor_gid | 0.0000 | [0.0000, 0.0000] | 0.0000 | 0.0000 |
| F2 | model_p | hedge_minus_mega | date | 1058.2248 | [548.3123, 1653.9160] | 0.0000 | 0.0000 |
| F2 | model_p | hedge_minus_mega | anchor_gid | 1058.2248 | [547.1564, 1645.8289] | 0.0000 | 0.0000 |
| F2 | model_p | hedge_minus_singles | date | 1059.5607 | [547.5302, 1655.3816] | 0.0000 | 0.0000 |
| F2 | model_p | hedge_minus_singles | anchor_gid | 1059.5607 | [547.6543, 1650.9385] | 0.0000 | 0.0000 |
| F2 | model_p | staged_par_minus_singles | date | -0.0969 | [-0.4762, 0.4588] | 0.5900 | 0.7498 |
| F2 | model_p | staged_par_minus_singles | anchor_gid | -0.0969 | [-0.4727, 0.5141] | 0.6460 | 0.8060 |
| F2 | model_p | staged_seq_minus_mega | date | -0.0997 | [-0.2866, -0.0017] | 0.0000 | 0.0000 |
| F2 | model_p | staged_seq_minus_mega | anchor_gid | -0.0997 | [-0.2902, -0.0026] | 0.0020 | 0.0049 |
| F2 | nearmiss_tilt | hedge_minus_mega | date | 284.2235 | [34.2975, 622.6335] | 0.0000 | 0.0000 |
| F2 | nearmiss_tilt | hedge_minus_mega | anchor_gid | 284.2235 | [28.5346, 621.7100] | 0.0000 | 0.0000 |
| F2 | nearmiss_tilt | hedge_minus_singles | date | 283.4230 | [33.3470, 622.0024] | 0.0000 | 0.0000 |
| F2 | nearmiss_tilt | hedge_minus_singles | anchor_gid | 283.4230 | [27.5911, 621.0834] | 0.0000 | 0.0000 |
| F2 | nearmiss_tilt | staged_par_minus_singles | date | -0.2359 | [-0.6082, 0.3153] | 0.3160 | 0.4816 |
| F2 | nearmiss_tilt | staged_par_minus_singles | anchor_gid | -0.2359 | [-0.6143, 0.3668] | 0.3660 | 0.5379 |
| F2 | nearmiss_tilt | staged_seq_minus_mega | date | -0.0016 | [-0.0055, 0.0007] | 0.4380 | 0.6153 |
| F2 | nearmiss_tilt | staged_seq_minus_mega | anchor_gid | -0.0016 | [-0.0056, 0.0008] | 0.4260 | 0.6025 |
| F2 | standard_pick | hedge_minus_mega | date | 0.3419 | [0.1752, 0.5642] | 0.0000 | 0.0000 |
| F2 | standard_pick | hedge_minus_mega | anchor_gid | 0.3419 | [0.1752, 0.5685] | 0.0000 | 0.0000 |
| F2 | standard_pick | hedge_minus_singles | date | -0.5411 | [-0.6967, -0.3407] | 0.0000 | 0.0000 |
| F2 | standard_pick | hedge_minus_singles | anchor_gid | -0.5411 | [-0.6925, -0.3436] | 0.0000 | 0.0000 |
| F2 | standard_pick | staged_par_minus_singles | date | -0.2980 | [-0.9081, 0.8890] | 0.4900 | 0.6679 |
| F2 | standard_pick | staged_par_minus_singles | anchor_gid | -0.2980 | [-0.9115, 0.8810] | 0.5720 | 0.7314 |
| F2 | standard_pick | staged_seq_minus_mega | date | 0.0001 | [0.0001, 0.0001] | 0.0000 | 0.0000 |
| F2 | standard_pick | staged_seq_minus_mega | anchor_gid | 0.0001 | [0.0001, 0.0001] | 0.0000 | 0.0000 |

Note: `model_p` (and `nearmiss_tilt`) select legs with mean p_model ~0.78-0.81, far above the ~0.53 table break-even; their large positive Hedge P/L is a fixed-payout-table applicability artifact, not a deployable edge claim. `standard_pick` (fair 0.45-0.55) and `fair_even` are the table-applicable standard-pick approximations; `model_edge` is the prior-trained fee-adjusted edge selection.

### H1 conditional (near-miss / 1-2 miss likely) and H2 skip-slate rollover

- F1: prior-trained skip threshold=-0.0356; train median p=0.4995; high-probability slip cutoff (train p q75)=0.5323.
  - standard_pick: skipped 7/117 slates. Total P/L no-skip vs skip — Hedge: -5450.00 vs -5150.00; Mega: -11700.00 vs -11000.00; Singles: -1095.94 vs -1034.02.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=50, Hedge-Mega diff=80.99995486680909, mean P(k=1-2)=0.005173601780530952; low n=67, diff=32.83579116784467, mean P(k=1-2)=0.0038960743395466376; realized 1-2 misses n=0, Hedge P/L=None, Mega P/L=None.
  - fair_even: skipped 4/117 slates. Total P/L no-skip vs skip — Hedge: -8250.00 vs -7850.00; Mega: -11700.00 vs -11300.00; Singles: -1317.50 vs -1210.03.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=0, Hedge-Mega diff=None, mean P(k=1-2)=None; low n=117, diff=29.487166361559815, mean P(k=1-2)=0.00208858320901656; realized 1-2 misses n=0, Hedge P/L=None, Mega P/L=None.
  - model_edge: skipped 4/117 slates. Total P/L no-skip vs skip — Hedge: -10700.00 vs -10300.00; Mega: -11700.00 vs -11300.00; Singles: -2119.92 vs -2073.22.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=4, Hedge-Mega diff=12.499960381794786, mean P(k=1-2)=0.004779867278726444; low n=113, diff=8.407073582744003, mean P(k=1-2)=0.0010322283461427547; realized 1-2 misses n=0, Hedge P/L=None, Mega P/L=None.
  - model_p: skipped 4/117 slates. Total P/L no-skip vs skip — Hedge: 12720250.00 vs 12717050.00; Mega: -4440.84 vs -4040.88; Singles: -378.17 vs -368.45.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=117, Hedge-Mega diff=108758.04137549934, mean P(k=1-2)=0.3578806077479829; low n=0, diff=None, mean P(k=1-2)=None; realized 1-2 misses n=43, Hedge P/L=16341.860465116279, Mega P/L=-99.90162561093777.
  - nearmiss_tilt: skipped 4/117 slates. Total P/L no-skip vs skip — Hedge: 9503350.00 vs 9500150.00; Mega: -768.44 vs -368.47; Singles: -462.31 vs -452.58.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=117, Hedge-Mega diff=81231.7815035837, mean P(k=1-2)=0.28633560066120356; low n=0, diff=None, mean P(k=1-2)=None; realized 1-2 misses n=39, Hedge P/L=12515.384615384615, Mega P/L=-99.93826133438074.
- F2: prior-trained skip threshold=-0.0377; train median p=0.5002; high-probability slip cutoff (train p q75)=0.5273.
  - standard_pick: skipped 0/117 slates. Total P/L no-skip vs skip — Hedge: -7700.00 vs -7700.00; Mega: -11700.00 vs -11700.00; Singles: -1369.55 vs -1369.55.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=96, Hedge-Mega diff=31.249964100069523, mean P(k=1-2)=0.004858810274798859; low n=21, diff=47.61902385494304, mean P(k=1-2)=0.0035504697514889888; realized 1-2 misses n=0, Hedge P/L=None, Mega P/L=None.
  - fair_even: skipped 0/117 slates. Total P/L no-skip vs skip — Hedge: -9000.00 vs -9000.00; Mega: -11700.00 vs -11700.00; Singles: -965.23 vs -965.23.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=0, Hedge-Mega diff=None, mean P(k=1-2)=None; low n=117, diff=23.07690776291196, mean P(k=1-2)=0.0020218301937845475; realized 1-2 misses n=0, Hedge P/L=None, Mega P/L=None.
  - model_edge: skipped 0/117 slates. Total P/L no-skip vs skip — Hedge: -10300.00 vs -10300.00; Mega: -11700.00 vs -11700.00; Singles: -1332.95 vs -1332.95.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=0, Hedge-Mega diff=None, mean P(k=1-2)=None; low n=117, diff=11.965807987791836, mean P(k=1-2)=0.0008092235605320027; realized 1-2 misses n=0, Hedge P/L=None, Mega P/L=None.
  - model_p: skipped 0/117 slates. Total P/L no-skip vs skip — Hedge: 12396550.00 vs 12396550.00; Mega: 15320.14 vs 15320.14; Singles: -310.20 vs -310.20.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=117, Hedge-Mega diff=105822.47745726201, mean P(k=1-2)=0.36600722621865045; low n=0, diff=None, mean P(k=1-2)=None; realized 1-2 misses n=39, Hedge P/L=9566.666666666666, Mega P/L=-99.89586160147978.
  - nearmiss_tilt: skipped 0/117 slates. Total P/L no-skip vs skip — Hedge: 3315400.00 vs 3315400.00; Mega: -10014.75 vs -10014.75; Singles: -648.60 vs -648.60.
    - H1 high-prob (1-2 misses likely) vs low-prob: high n=117, Hedge-Mega diff=28422.348247876394, mean P(k=1-2)=0.2900259088861011; low n=0, diff=None, mean P(k=1-2)=None; realized 1-2 misses n=37, Hedge P/L=8116.216216216216, Mega P/L=-99.93721988285355.

## F3 Dec-2026 real Kalshi execution check (secondary)
- Flat taker reference ROI (all eligible legs, exact fees): -0.0927 (date CI [-0.1096, -0.0752], gid CI [-0.1101, -0.0748]).
- Kalshi mid Brier=0.13652, log-loss=0.43630; ask Brier=0.13665.
- Quote-log live model_p (n=30750): Brier model=0.14038 vs mid=0.13640.
- F3 16-leg slip coverage: 4 ET dates with >=16 distinct games; status=INCONCLUSIVE_TOO_FEW_SLATES (too few slates for inference; no F3 slip ROI claim).

### F3 frozen prior-season NBA model (2025-26 -> Dec-2026; box + PBP new variables)
- Rows: train=46832, F3 matched=26556 / 26594; extra features used=['new_close_line', 'new_side_nearmiss_line', 'new_shot3', 'new_min_cv', 'new_foul_rate', 'new_pbp_clutch', 'new_pbp_three'].
- Brier mid=0.13668, parent=0.13677, extended=0.13678; log-loss mid=0.43648, parent=0.43679, extended=0.43681.
| Frozen F3 comparison | Metric | Cluster | Est | 95% CI | p | BH q |
|---|---|---|---:|---:|---:|---:|
| ext_vs_mid | brier | gid | 0.000102 | [0.000092, 0.000111] | 0.0000 | 0.0000 |
| ext_vs_mid | brier | date | 0.000102 | [0.000090, 0.000114] | 0.0000 | 0.0000 |
| ext_vs_mid | logloss | gid | 0.000324 | [0.000287, 0.000357] | 0.0000 | 0.0000 |
| ext_vs_mid | logloss | date | 0.000324 | [0.000287, 0.000359] | 0.0000 | 0.0000 |
| ext_vs_parent | brier | gid | 0.000007 | [0.000005, 0.000008] | 0.0000 | 0.0000 |
| ext_vs_parent | brier | date | 0.000007 | [0.000005, 0.000008] | 0.0000 | 0.0000 |
| ext_vs_parent | logloss | gid | 0.000021 | [0.000018, 0.000024] | 0.0000 | 0.0000 |
| ext_vs_parent | logloss | date | 0.000021 | [0.000018, 0.000024] | 0.0000 | 0.0000 |
| parent_vs_mid | brier | gid | 0.000096 | [0.000086, 0.000104] | 0.0000 | 0.0000 |
| parent_vs_mid | brier | date | 0.000096 | [0.000085, 0.000106] | 0.0000 | 0.0000 |
| parent_vs_mid | logloss | gid | 0.000303 | [0.000267, 0.000334] | 0.0000 | 0.0000 |
| parent_vs_mid | logloss | date | 0.000303 | [0.000267, 0.000337] | 0.0000 | 0.0000 |

F3 frozen single-variable sweep vs parent (new PBP/box/DuckDB variables; best 10):

- F3frozen|cand_new_close_line|brier|gid: est=-0.000001, CI=[-0.000001,-0.000001], p=0.0000, BH q=0.0000
- F3frozen|cand_new_close_line|brier|date: est=-0.000001, CI=[-0.000001,-0.000001], p=0.0000, BH q=0.0000
- F3frozen|cand_new_close_line|logloss|gid: est=-0.000002, CI=[-0.000003,-0.000002], p=0.0000, BH q=0.0000
- F3frozen|cand_new_close_line|logloss|date: est=-0.000002, CI=[-0.000003,-0.000002], p=0.0000, BH q=0.0000
- F3frozen|cand_new_side_nearmiss_line|brier|gid: est=0.000004, CI=[0.000004,0.000005], p=0.0000, BH q=0.0000
- F3frozen|cand_new_side_nearmiss_line|brier|date: est=0.000004, CI=[0.000004,0.000005], p=0.0000, BH q=0.0000
- F3frozen|cand_new_side_nearmiss_line|logloss|gid: est=0.000014, CI=[0.000013,0.000016], p=0.0000, BH q=0.0000
- F3frozen|cand_new_side_nearmiss_line|logloss|date: est=0.000014, CI=[0.000012,0.000016], p=0.0000, BH q=0.0000
- F3frozen|cand_new_min_cv|logloss|date: est=0.000000, CI=[0.000000,0.000000], p=0.0000, BH q=0.0000
- F3frozen|cand_new_min_cv|logloss|gid: est=0.000000, CI=[0.000000,0.000000], p=0.0000, BH q=0.0000

## Archived real RFQ combos benchmark
- `data/real_kalshi_combos.jsonl`: 1932 lines, 96 with legs_file; SLQ-081 replay: 79 tickets over 7 ET dates, C ROI=-1.0, S_equal ROI=0.0. Status: INCONCLUSIVE_BENCHMARK_7_ET_DATES_ALL_LOSSES. Archived RFQ tickets are not same-leg matches to constructed 16-leg slips; historical mega-combo price is a synthetic independent cross-game product (not a same-player SGP/nth-root smear).

### Hypothesis verdicts
- **H1 (Dabble 16-leg Hedge vs same-leg Kalshi mega):** table-applicable standard_pick band: Hedge -46.58/$100 (F1) and -65.81/$100 (F2), Mega -100/-100; Hedge beats Mega mechanically (paired date-CI>0) because partial payouts survive <=6 misses, but Hedge is negative-EV in both folds (date CI<0). High-probability model_p slips (mean p_model ~0.81, F1 P(k=1-2) ~0.358) show large positive Hedge P/L (F1 108720/$100) but this relies on applying the fixed recorded table far above its ~0.529 independent-leg break-even probability; that is the table-applicability artifact, not a verified edge. H1 partial-payout mechanism supported; H1 positive-EV edge NOT supported.
- **H2 (fewer nonoverlapping two-stage combos beat equal-split singles and mega after fees/granularity):** standard_pick singles lose -9.37 (F1) and -11.71 (F2) per $100 vs staged_par -25.70/-41.51 and staged_seq -99.99/-99.99; equal-split singles beat staged/mega. On fair_even, staged_par has rare 8-leg jackpot-positive means (39.52/106.06) but paired CIs include 0 (p>=0.39) and staged_seq is ~-100%. H2 NOT supported.
- **Second-block H1 (forward near-miss frequency identifies Hedge-favoured legs):** prior near-miss/close features (DuckDB fs_parlay_legs) and box/PBP variables do not improve F1/F2 OOS Brier/log-loss vs parent, and F3 frozen prior-season PBP/box/near-miss variables also fail to improve (q_BH=0 with tiny positive diffs = worse); nearmiss_high slip selection has CI including 0 vs singles. NOT supported.
- **Second-block H2 (skip slates when no leg clears prior-trained fee-adjusted threshold):** standard_pick thresholds skip 7/117 (F1) and 0/117 (F2); F1 Hedge loss changes from -5450 to -5150 ($ +0.0256 per $1 budget, date CI [-0.0256, +0.0769], p=0.35), F2 no slates skipped. fair_even/model_edge skip 4 F1 slates (diff +0.0342, p=0.036 unadjusted) but zero F2 skips and does not survive global multiplicity; not consistent across folds. NOT supported / F2 untestable.

## Strongest counterargument and verdict detail
- Strongest counterargument: the recorded 16-leg Hedge table has an independent-leg break-even probability of 0.5290 per leg. Selecting high-probability legs (model_p variant, mean p_model ~0.81) makes Hedge appear enormously +EV under the fixed table, but those legs are far above standard-pick 50/50 odds; Dabble betslip multipliers are adjusted for correlated same-game/boosted/shielded picks and the fixed table is not a standing offer at arbitrary leg odds. Under the table-applicable near-even standard_pick band (fair 0.45-0.55), Hedge loses ~47% (F1) and ~66% (F2) per $100, still less than the all-or-nothing Mega (-100%) mechanically, but realized Hedge P/L is negative in both folds (CI<0); model EV is near break-even at the ~0.53 leg probability. Also, synthetic independent cross-game Kalshi combo products ignore RFQ cuts; actual archived RFQ prices cover only 7 ET dates and are all losses.
- Frozen verification: frozen_evaluator eval n=230166, Brier model=0.240286 vs market=0.240371, pooled ROI post-fee=-4.41%; blind_recompute reproduction=PROMOTE_OK (pooled-only, strict F1/F2 dual-baseline gate still NO EDGE).\n- Edges/gates: predictive_pass=False; roi_pass=False; n_tests=413; BH q<=0.05=187; Holm q<=0.05=161.
- Why it missed: see pass/fail cells in the JSON (no joint F1+F2 predictive and fee-adjusted ROI cluster gate). Next hypothesis: collect same-game correlated Dabble betslip multipliers and actual RFQ combo fills for 16-leg same-game slips, then test whether the observed betslip multiplier keeps positive EV at the selected leg probabilities.

## Artifacts
- `fbq754_strat_dabble16_vs_staged_kalshi_combos.py`, `fbq754_strat_dabble16_vs_staged_kalshi_combos.json`, `fbq754_strat_dabble16_vs_staged_kalshi_combos.md`, `fbq754_strat_dabble16_vs_staged_kalshi_combos_preds.csv` (generated for frozen_evaluator/blind_recompute; deleted after verification per non-winner disk hygiene).
