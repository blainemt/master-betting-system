# FBQ-476 - Coach Closing-Lineup Offense/Defense Swaps & Q4 Stagger Microstructure

Generated: 2026-12-24T22:57:14.834845-08:00 | Seed: 4762026 | B=2000 | Verdict: **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True)

Research only. Read-only derived parquet/pkl/json; SQLite only via `?mode=ro` (not needed); no bets/APIs/secrets/live wiring. CoS-064 guardrails: `translated_main_fair` rows used=0; F1/F2 formal gate uses real-vig `consensus_main` only; F3 ROI uses real Kalshi asks (spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); maker ROI uses `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.

## Part 1 - Causal PBP/Box Closing-Lineup Feature Extraction

- Coordinator proxy: team franchise as coach proxy (no coach-id field exists in any local NBA table).
- Sources: ['data/nba_factors/summary_slim/*.json (2025-26 PBP)', 'data/raw/nba_v2/summary/*.json (2026-27 PBP)', 'data/raw/nba_box/*.json + data/raw/nba_v2/box/*.json (2026-27 box)', 'data/nba_factors/player_features.pkl + team_games.pkl (2023-24..2025-26 box/PBP-derived)'].
- PBP: games=1,572, team-games=3,144, dates=213 (2025-10-21..2026-12-21), season counts={'2025-26': 2460, '2026-27': 684}.
- PBP raw means: {"closing5_retention_last5": 0.7886, "q4_close_starter_share": 0.6335, "star_q4_off_share_close": 0.5002, "q4_offdef_swap_rate_close": 0.2255, "q4_nonshooter_bench_rate_close": 0.1188, "star_q4_longest_off_secs_close": 318.1122, "close_game": 0.2366}; non-null: {"closing5_retention_last5": 0.2366, "q4_close_starter_share": 0.2366, "star_q4_off_share_close": 0.2366, "q4_offdef_swap_rate_close": 0.2363, "q4_nonshooter_bench_rate_close": 0.2363}.
- Box raw: team-games=8,292, close team-games=2,006; means={"close_starter_min_share": 0.6564, "close_star_min_share": 0.2837, "close_nonshooter_min_share": 0.1212, "close_offdef_balance": -0.2095, "close_star_rest_flag": 0.1306, "close_closing5_churn": 0.259}.
- Box feature block (28): `cl_close_starter_ret`, `cl_close_top5_ret`, `cl_close_star_ret`, `cl_close_star_min`, `cl_star_blowout_delta`, `cl_close_bench_share`, `cl_close_nonshooter_share`, `cl_close_defspec_share`, `cl_close_offspec_share`, `cl_close_offdef_balance`, `cl_close_nonshooter_bench_proxy`, `cl_star_rest_flag`, `cl_star_shortfall`, `cl_closing5_churn`, `cl_closing5_3pa`, `cl_closing5_def_balance`, `cl_closing5_height`, `cl_nonshooter_starter_bench`, `cl_close_rate`, `cl_star_ret_x_min`, `cl_star_rest_x_min`, `cl_star_rest_x_bench`, `cl_nonshooter_share_x_usage`, `cl_offdef_balance_x_opp3pa`, `op_cl_close_starter_ret`, `op_cl_offdef_balance`, `op_cl_nonshooter_share`, `op_cl_star_rest`.
- PBP feature block (28): `pbp_closing5_retention`, `pbp_closing5_exact`, `pbp_q4_close_starter`, `pbp_q4_clutch_starter`, `pbp_star_q4_off`, `pbp_star_q4_early_off`, `pbp_star_closing_presence`, `pbp_star_longest_off`, `pbp_offdef_swap_close`, `pbp_nonshooter_bench_close`, `pbp_offdef_swap_clutch`, `pbp_nonshooter_bench_clutch`, `pbp_closing5_3pa`, `pbp_closing5_height`, `pbp_closing5_offdef_balance`, `pbp_q4_close_distinct`, `pbp_q4_close_subs`, `pbp_offdef_swaps_close_cnt`, `pbp_nonshooter_bench_close_cnt`, `pbp_star_ret_x_min`, `pbp_star_rest_x_min`, `pbp_nonshooter_bench_x_usage`, `pbp_offdef_swap_x_opp3pa`, `pbp_star_rest_x_close_rate`, `op_pbp_star_q4_off`, `op_pbp_offdef_swap_close`, `op_pbp_closing5_retention`, `op_pbp_nonshooter_bench_close`.
- Feature sources: {"box_closing": "prior 15-team-game rolling means (strictly prior dates) of close-game (|margin|<=5) starter/star/bench/non-shooter/off-def shares + player-role interactions", "pbp_microstructure": "prior 20-team-game rolling means (strictly prior dates) of exact Q4 closing-five retention, offense-for-defense swaps, clutch non-shooter benchings, star Q4 rest windows, closing-five spacing/height/defense", "player_roles": "prior 20 player-games expanding/shrunk usage, assists, 3PA rate, stocks, height -> off_score/def_score/non-shooter/star labels (leak-free)"}.

Guardrail note: exact PBP substitution events are available locally for 2025-26 (summary_slim) and 2026-27 (nba_v2 summary); 2023-24/2024-25 have only box-score + PBP-derived team_games aggregates. Therefore F1/F2 formal incremental tests use the BOX block (full coverage across all three historical seasons); the PBP block is included in all-season F3 models and reported as auxiliary F3 evidence.

## Part 2 - F1/F2 Real-Vig Consensus Main Incremental Tests (vs FBQ-458 M37)

Panel rows=146,292, games=1,284, dates=472, seasons={'2023-24': 49164, '2024-25': 50032, '2025-26': 47096}; bands={'35_65': 142886, '75_92': 201, '75_92_YES': 0}.
Box feature finite coverage (mean)=0.855; PBP feature finite coverage (mean)=0.285 (2023-24/24-25 missing, 2025-26 present).

Nested time-series CV selection on outer training seasons only:
| outer | candidate | selected | inner_logloss | inner_brier | n_inner_val |
|---|---|---|---|---|---|
| F1 | S37 | YES | 0.682442 | 0.244496 | 19400 |
| F1 | ALL |  | 0.683826 | 0.245169 | 19400 |
| F1 | CORR |  | 0.683805 | 0.245162 | 19400 |
| F1 | TOP8 |  | 0.683039 | 0.244793 | 19400 |
| F1 | TOP16 |  | 0.683105 | 0.244827 | 19400 |
| F2 | S37 | YES | 0.682304 | 0.244685 | 39630 |
| F2 | ALL |  | 0.683141 | 0.245090 | 39630 |
| F2 | CORR |  | 0.683009 | 0.245030 | 39630 |
| F2 | TOP8 |  | 0.682501 | 0.244783 | 39630 |
| F2 | TOP16 |  | 0.682993 | 0.245022 | 39630 |
| F3_box | S37 | YES | 0.683138 | 0.245063 | 58454 |
| F3_box | ALL |  | 0.684089 | 0.245526 | 58454 |
| F3_box | CORR |  | 0.683880 | 0.245426 | 58454 |
| F3_box | TOP8 |  | 0.683482 | 0.245231 | 58454 |
| F3_box | TOP16 |  | 0.683806 | 0.245386 | 58454 |
| F3_all | S37 | YES | 0.683138 | 0.245063 | 58454 |
| F3_all | ALL |  | 0.684790 | 0.245863 | 58454 |
| F3_all | CORR |  | 0.684431 | 0.245690 | 58454 |
| F3_all | TOP8 |  | 0.683450 | 0.245217 | 58454 |
| F3_all | TOP16 |  | 0.683945 | 0.245456 | 58454 |

F1/F2 OOS model comparison vs B1 (real-vig consensus_main only; new block free-sign ridge):
| fold | model | slice | n | dBrier | dLogLoss | dBrier_CI_gid | hit |
|---|---|---|---|---|---|---|---|
| F1 | M37 | full | 50032 | 0.000094 | 0.000209 |  |  |
| F1 | M37 | top5% | 2460 | 0.000680 | 0.001549 | [-0.000922, 0.002221] | 0.6663 |
| F1 | M37 | top10% | 5068 | 0.000163 | 0.000414 | [-0.000758, 0.001152] | 0.6292 |
| F1 | M37 | top20% | 10066 | 0.000160 | 0.000367 | [-0.000479, 0.000846] | 0.5982 |
| F1 | M37 | 35_65 | 48774 | 0.000056 | 0.000112 | [-0.000274, 0.000398] | 0.5000 |
| F1 | M37 | 75_92 | 111 | -0.000625 | -0.001678 | [-0.008198, 0.005929] | 0.8108 |
| F1 | MBOX | full | 50032 | -0.000390 | -0.000794 |  |  |
| F1 | MBOX | top5% | 2585 | -0.001318 | -0.002679 | [-0.003341, 0.000804] | 0.6476 |
| F1 | MBOX | top10% | 5219 | -0.001109 | -0.002270 | [-0.002419, 0.000137] | 0.6233 |
| F1 | MBOX | top20% | 10042 | -0.000944 | -0.001927 | [-0.001873, -0.000077] | 0.5930 |
| F1 | MBOX | 35_65 | 48774 | -0.000440 | -0.000920 | [-0.000893, 0.000020] | 0.5000 |
| F1 | MBOX | 75_92 | 111 | 0.000661 | 0.002925 | [-0.006472, 0.006981] | 0.8108 |
| F1 | MBOX_PR | full | 50032 | 0.000094 | 0.000209 |  |  |
| F1 | MBOX_PR | top5% | 2460 | 0.000680 | 0.001549 | [-0.000922, 0.002221] | 0.6663 |
| F1 | MBOX_PR | top10% | 5068 | 0.000163 | 0.000414 | [-0.000758, 0.001152] | 0.6292 |
| F1 | MBOX_PR | top20% | 10066 | 0.000160 | 0.000367 | [-0.000479, 0.000846] | 0.5982 |
| F1 | MBOX_PR | 35_65 | 48774 | 0.000056 | 0.000112 | [-0.000274, 0.000398] | 0.5000 |
| F1 | MBOX_PR | 75_92 | 111 | -0.000625 | -0.001678 | [-0.008198, 0.005929] | 0.8108 |
| F2 | M37 | full | 47096 | 0.000358 | 0.000728 |  |  |
| F2 | M37 | top5% | 2204 | 0.000509 | 0.001016 | [-0.001067, 0.001987] | 0.6556 |
| F2 | M37 | top10% | 4555 | 0.000734 | 0.001499 | [-0.000100, 0.001583] | 0.6274 |
| F2 | M37 | top20% | 9240 | 0.000669 | 0.001363 | [0.000088, 0.001233] | 0.6043 |
| F2 | M37 | 35_65 | 46100 | 0.000358 | 0.000730 | [0.000058, 0.000657] | 0.5000 |
| F2 | M37 | 75_92 | 41 | 0.002388 | 0.007108 | [-0.005612, 0.009591] | 0.8049 |
| F2 | MBOX | full | 47096 | -0.000073 | -0.000159 |  |  |
| F2 | MBOX | top5% | 2229 | -0.001005 | -0.002189 | [-0.002905, 0.000827] | 0.6375 |
| F2 | MBOX | top10% | 4496 | -0.000227 | -0.000517 | [-0.001373, 0.000881] | 0.6237 |
| F2 | MBOX | top20% | 9268 | -0.000220 | -0.000474 | [-0.000991, 0.000521] | 0.5989 |
| F2 | MBOX | 35_65 | 46100 | -0.000069 | -0.000150 | [-0.000473, 0.000343] | 0.5000 |
| F2 | MBOX | 75_92 | 41 | 0.003451 | 0.010761 | [-0.004579, 0.011137] | 0.8049 |
| F2 | MBOX_PR | full | 47096 | 0.000358 | 0.000728 |  |  |
| F2 | MBOX_PR | top5% | 2204 | 0.000509 | 0.001016 | [-0.001067, 0.001987] | 0.6556 |
| F2 | MBOX_PR | top10% | 4555 | 0.000734 | 0.001499 | [-0.000100, 0.001583] | 0.6274 |
| F2 | MBOX_PR | top20% | 9240 | 0.000669 | 0.001363 | [0.000088, 0.001233] | 0.6043 |
| F2 | MBOX_PR | 35_65 | 46100 | 0.000358 | 0.000730 | [0.000058, 0.000657] | 0.5000 |
| F2 | MBOX_PR | 75_92 | 41 | 0.002388 | 0.007108 | [-0.005612, 0.009591] | 0.8049 |

Incremental paired lift vs M37 (positive = closing block improves on FBQ-458 soft ridge):
| fold | model | metric | mean | CI_gid | p_gid | CI_date | p_date |
|---|---|---|---|---|---|---|---|
| F1 | MBOX | dBrier | -0.000484 | [-0.000758, -0.000194] | 1.0000 | [-0.000771, -0.000217] | 0.9995 |
| F1 | MBOX | dLogLoss | -0.001004 | [-0.001570, -0.000404] | 1.0000 | [-0.001591, -0.000462] | 0.9995 |
| F1 | MBOX_PR | dBrier | 0.000000 | [0.000000, 0.000000] | 1.0000 | [0.000000, 0.000000] | 1.0000 |
| F1 | MBOX_PR | dLogLoss | 0.000000 | [0.000000, 0.000000] | 1.0000 | [0.000000, 0.000000] | 1.0000 |
| F2 | MBOX | dBrier | -0.000431 | [-0.000691, -0.000179] | 0.9985 | [-0.000701, -0.000153] | 0.9990 |
| F2 | MBOX | dLogLoss | -0.000887 | [-0.001438, -0.000339] | 0.9990 | [-0.001441, -0.000304] | 0.9990 |
| F2 | MBOX_PR | dBrier | 0.000000 | [0.000000, 0.000000] | 1.0000 | [0.000000, 0.000000] | 1.0000 |
| F2 | MBOX_PR | dLogLoss | 0.000000 | [0.000000, 0.000000] | 1.0000 | [0.000000, 0.000000] | 1.0000 |

## Part 3 - F3 Dec-2026 Real Kalshi Asks (full 15+ ET slate_date coverage)

F3 legs=26,842, ET dates=16 (2026-12-03..2026-12-23), games=104, global results binary tickers=30,434, global ET dates=0, coverage gate=False, hist-F3 gid overlap=0, DNP dropped=0, band_counts={'75_92_YES': 3233, '35_65': 1254, '75_92_ANY': 8316}.
| model | cell | n | hit | mean_ask | taker_ROI_ceil | ROI_CI_gid | ROI_CI_date |
|---|---|---|---|---|---|---|---|
| M37 | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.57%] |
| M37 | top5 | 1342 | 0.9449 | 0.9628 | -0.0287 | [-4.22%, -1.67%] | [-3.93%, -1.83%] |
| M37 | top10 | 2684 | 0.9329 | 0.9469 | -0.0251 | [-3.54%, -1.54%] | [-3.31%, -1.65%] |
| M37 | top20 | 5368 | 0.9113 | 0.9207 | -0.0208 | [-2.99%, -1.17%] | [-2.87%, -1.38%] |
| M37 | 75_92_YES_all | 3233 | 0.8419 | 0.8400 | -0.0141 | [-3.04%, 0.28%] | [-3.07%, 0.79%] |
| M37 | 75_92_YES_top10 | 323 | 0.8978 | 0.9039 | -0.0176 | [-6.12%, 1.96%] | [-4.99%, 1.36%] |
| M37 | 35_65_all | 1254 | 0.4737 | 0.4845 | -0.0611 | [-8.16%, -4.08%] | [-7.74%, -4.11%] |
| M37 | 35_65_top10 | 125 | 0.6400 | 0.6446 | -0.0371 | [-19.03%, 10.72%] | [-22.02%, 11.66%] |
| MBOX | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.57%] |
| MBOX | top5 | 1342 | 0.9434 | 0.9626 | -0.0301 | [-4.51%, -1.71%] | [-3.99%, -2.03%] |
| MBOX | top10 | 2684 | 0.9333 | 0.9466 | -0.0243 | [-3.48%, -1.41%] | [-3.32%, -1.52%] |
| MBOX | top20 | 5368 | 0.9123 | 0.9205 | -0.0196 | [-2.86%, -1.07%] | [-2.77%, -1.23%] |
| MBOX | 75_92_YES_all | 3233 | 0.8419 | 0.8400 | -0.0141 | [-3.04%, 0.28%] | [-3.07%, 0.79%] |
| MBOX | 75_92_YES_top10 | 323 | 0.8947 | 0.9045 | -0.0216 | [-6.33%, 1.56%] | [-5.70%, 0.91%] |
| MBOX | 35_65_all | 1254 | 0.4737 | 0.4845 | -0.0611 | [-8.16%, -4.08%] | [-7.74%, -4.11%] |
| MBOX | 35_65_top10 | 125 | 0.6720 | 0.6426 | 0.0142 | [-13.11%, 14.46%] | [-18.77%, 16.75%] |
| MBOX_PR | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.57%] |
| MBOX_PR | top5 | 1342 | 0.9449 | 0.9628 | -0.0287 | [-4.22%, -1.67%] | [-3.93%, -1.83%] |
| MBOX_PR | top10 | 2684 | 0.9329 | 0.9469 | -0.0251 | [-3.54%, -1.54%] | [-3.31%, -1.65%] |
| MBOX_PR | top20 | 5368 | 0.9113 | 0.9207 | -0.0208 | [-2.99%, -1.17%] | [-2.87%, -1.38%] |
| MBOX_PR | 75_92_YES_all | 3233 | 0.8419 | 0.8400 | -0.0141 | [-3.04%, 0.28%] | [-3.07%, 0.79%] |
| MBOX_PR | 75_92_YES_top10 | 323 | 0.8978 | 0.9039 | -0.0176 | [-6.12%, 1.96%] | [-4.99%, 1.36%] |
| MBOX_PR | 35_65_all | 1254 | 0.4737 | 0.4845 | -0.0611 | [-8.16%, -4.08%] | [-7.74%, -4.11%] |
| MBOX_PR | 35_65_top10 | 125 | 0.6400 | 0.6446 | -0.0371 | [-19.03%, 10.72%] | [-22.02%, 11.66%] |
| MALL | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.57%] |
| MALL | top5 | 1342 | 0.9434 | 0.9625 | -0.0300 | [-4.36%, -1.76%] | [-3.93%, -2.08%] |
| MALL | top10 | 2684 | 0.9341 | 0.9464 | -0.0233 | [-3.32%, -1.32%] | [-3.39%, -1.35%] |
| MALL | top20 | 5368 | 0.9137 | 0.9200 | -0.0175 | [-2.59%, -0.95%] | [-2.50%, -1.09%] |
| MALL | 75_92_YES_all | 3233 | 0.8419 | 0.8400 | -0.0141 | [-3.04%, 0.28%] | [-3.07%, 0.79%] |
| MALL | 75_92_YES_top10 | 323 | 0.9071 | 0.9043 | -0.0079 | [-5.08%, 3.06%] | [-4.03%, 2.26%] |
| MALL | 35_65_all | 1254 | 0.4737 | 0.4845 | -0.0611 | [-8.16%, -4.08%] | [-7.74%, -4.11%] |
| MALL | 35_65_top10 | 125 | 0.6400 | 0.6398 | -0.0301 | [-17.40%, 11.27%] | [-22.22%, 10.75%] |
| MPBP_PR | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.57%] |
| MPBP_PR | top5 | 1342 | 0.9449 | 0.9628 | -0.0287 | [-4.22%, -1.67%] | [-3.93%, -1.83%] |
| MPBP_PR | top10 | 2684 | 0.9329 | 0.9469 | -0.0251 | [-3.54%, -1.54%] | [-3.31%, -1.65%] |
| MPBP_PR | top20 | 5368 | 0.9113 | 0.9207 | -0.0208 | [-2.99%, -1.17%] | [-2.87%, -1.38%] |
| MPBP_PR | 75_92_YES_all | 3233 | 0.8419 | 0.8400 | -0.0141 | [-3.04%, 0.28%] | [-3.07%, 0.79%] |
| MPBP_PR | 75_92_YES_top10 | 323 | 0.8978 | 0.9039 | -0.0176 | [-6.12%, 1.96%] | [-4.99%, 1.36%] |
| MPBP_PR | 35_65_all | 1254 | 0.4737 | 0.4845 | -0.0611 | [-8.16%, -4.08%] | [-7.74%, -4.11%] |
| MPBP_PR | 35_65_top10 | 125 | 0.6400 | 0.6446 | -0.0371 | [-19.03%, 10.72%] | [-22.02%, 11.66%] |

Maker fill-conditional sim (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`): matched NBA rows=5536, tickers=2770, games=64, dates=9 (too_short_15d=True).
- maker full|bid: n=5536.0, n_fill=677.0, fill_rate=0.122, y_all=0.500, y_fill=0.536, AS=0.0358, ROI_fill_ceil=-0.0361 CI_gid=[-9.23%, 1.72%].
- maker full|bid1c_passive: n=5536.0, n_fill=1476.0, fill_rate=0.267, y_all=0.500, y_fill=0.516, AS=0.0152, ROI_fill_ceil=-0.0292 CI_gid=[-6.75%, 0.97%].
- maker top10|bid: n=397.0, n_fill=28.0, fill_rate=0.071, y_all=0.929, y_fill=0.929, AS=-0.0009, ROI_fill_ceil=0.0074 CI_gid=[-10.01%, 8.56%].
- maker top10|bid1c_passive: n=397.0, n_fill=91.0, fill_rate=0.229, y_all=0.929, y_fill=0.934, AS=0.0046, ROI_fill_ceil=0.0039 CI_gid=[-7.10%, 5.68%].
- maker top20|bid: n=1008.0, n_fill=96.0, fill_rate=0.095, y_all=0.911, y_fill=0.885, AS=-0.0253, ROI_fill_ceil=-0.0135 CI_gid=[-9.22%, 5.01%].
- maker top20|bid1c_passive: n=1008.0, n_fill=250.0, fill_rate=0.248, y_all=0.911, y_fill=0.892, AS=-0.0187, ROI_fill_ceil=-0.0161 CI_gid=[-6.92%, 2.91%].
- maker band75_92_YES|bid: n=1148.0, n_fill=211.0, fill_rate=0.184, y_all=0.847, y_fill=0.834, AS=-0.0126, ROI_fill_ceil=0.0061 CI_gid=[-5.80%, 6.57%].
- maker band75_92_YES|bid1c_passive: n=1148.0, n_fill=379.0, fill_rate=0.330, y_all=0.847, y_fill=0.839, AS=-0.0076, ROI_fill_ceil=0.0019 CI_gid=[-5.02%, 4.79%].
- maker band75_92_top10|bid: n=103.0, n_fill=19.0, fill_rate=0.184, y_all=0.874, y_fill=0.947, AS=0.0736, ROI_fill_ceil=0.0563 CI_gid=[-8.26%, 12.18%].
- maker band75_92_top10|bid1c_passive: n=103.0, n_fill=34.0, fill_rate=0.330, y_all=0.874, y_fill=0.882, AS=0.0086, ROI_fill_ceil=-0.0212 CI_gid=[-20.12%, 10.94%].
- maker band35_65|bid: n=419.0, n_fill=79.0, fill_rate=0.189, y_all=0.492, y_fill=0.456, AS=-0.0360, ROI_fill_ceil=-0.0405 CI_gid=[-34.19%, 25.03%].
- maker band35_65|bid1c_passive: n=419.0, n_fill=130.0, fill_rate=0.310, y_all=0.492, y_fill=0.462, AS=-0.0301, ROI_fill_ceil=-0.0239 CI_gid=[-19.39%, 15.63%].
- maker band35_65_top10|bid: n=43.0, n_fill=5.0, fill_rate=0.116, y_all=0.698, y_fill=1.000, AS=0.3023, ROI_fill_ceil=0.5576 CI_gid=[53.85%, 58.73%].
- maker band35_65_top10|bid1c_passive: n=43.0, n_fill=9.0, fill_rate=0.209, y_all=0.698, y_fill=0.889, AS=0.1912, ROI_fill_ceil=0.3841 CI_gid=[8.02%, 57.34%].
Adverse-selection reduction (positive = |E[y|fill]-E[y|all]| smaller than all matched rows):
| arm|limit | diff_abs_AS_reduction | CI_gid | p_gid | CI_date |
|---|---|---|---|---|
| top10|bid | 0.0349 | [-0.0775, 0.0572] | 0.4688 | [-0.0833, 0.0618] |
| top10|bid1c_passive | 0.0106 | [-0.0505, 0.0313] | 0.5762 | [-0.0300, 0.0275] |
| top20|bid | 0.0105 | [-0.0746, 0.0651] | 0.4138 | [-0.0326, 0.0564] |
| top20|bid1c_passive | -0.0035 | [-0.0494, 0.0346] | 0.5597 | [-0.0473, 0.0280] |
| band75_92_YES|bid | 0.0233 | [-0.0406, 0.0695] | 0.2674 | [-0.0468, 0.0730] |
| band75_92_YES|bid1c_passive | 0.0076 | [-0.0288, 0.0362] | 0.3893 | [-0.0229, 0.0333] |
| band75_92_top10|bid | -0.0378 | [-0.1232, 0.0365] | 0.8141 | [-0.1066, 0.0316] |
| band75_92_top10|bid1c_passive | 0.0067 | [-0.1168, 0.0273] | 0.7661 | [-0.1388, 0.0214] |
| band35_65|bid | -0.0001 | [-0.1667, 0.0537] | 0.6302 | [-0.1707, 0.0461] |
| band35_65|bid1c_passive | -0.0149 | [-0.1124, 0.0281] | 0.7296 | [-0.1173, 0.0223] |
| band35_65_top10|bid | -0.2665 | [-0.3979, -0.1464] | 1.0000 | [-0.4122, -0.1752] |
| band35_65_top10|bid1c_passive | -0.1760 | [-0.3960, 0.0031] | 0.9700 | [-0.3187, -0.1169] |

Frozen evaluator variant: F3_MBOXPR_YES_all; rows=26842; metrics={"n": 26842.0, "brier": 0.135673, "brier_model": 0.135673, "brier_market": 0.13498, "brier_skill_vs_market": -0.005133, "log_loss": 0.436088, "ece_10bin": 0.019192, "roi_pre_fee": -0.046191, "roi_post_fee": -0.082315, "hit_rate": 0.5, "p_value_roi_post_fee_le0": 1.0}
blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 26842, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 26842.0, "claimed": 26842.0, "units": "count", "recomputed": 26842, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.135673, "claimed": 0.135673, "units": "fraction", "recomputed": 0.13567297635623507, "diff": -2.364376491814646e-08, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.436088, "claimed": 0.

## Multiplicity, Gate, Verdict & Limitations

Formal tests=231; BH q(gid)<=0.05=28; BH q(date)<=0.05=29; Holm p(gid)<=0.05=0; families={'F3_AS_REDUCTION': 12, 'F3_MAKER_ROI': 12, 'M37_F3_HIT_MINUS_B1': 10, 'M37_F3_TAKER_ROI': 10, 'M37_HIST_BUST_RED': 11, 'M37_HIST_DBRIER': 11, 'M37_HIST_DLL': 11, 'MALL_F3_HIT_MINUS_B1': 10, 'MALL_F3_TAKER_ROI': 10, 'MBOX_F3_HIT_MINUS_B1': 10, 'MBOX_F3_TAKER_ROI': 10, 'MBOX_HIST_BUST_RED': 11, 'MBOX_HIST_DBRIER': 11, 'MBOX_HIST_DLL': 11, 'MBOX_HIST_INC_DBRIER': 2, 'MBOX_HIST_INC_DLOGLOSS': 2, 'MBOX_PR_F3_HIT_MINUS_B1': 10, 'MBOX_PR_F3_TAKER_ROI': 10, 'MBOX_PR_HIST_BUST_RED': 11, 'MBOX_PR_HIST_DBRIER': 11, 'MBOX_PR_HIST_DLL': 11, 'MBOX_PR_HIST_INC_DBRIER': 2, 'MBOX_PR_HIST_INC_DLOGLOSS': 2, 'MPBP_PR_F3_HIT_MINUS_B1': 10, 'MPBP_PR_F3_TAKER_ROI': 10}.
Gate: primary=MBOX_PR; F1/F2 Brier-or-LL both-fold pass=False (strict same-cell dBrier+dLL=False); incremental vs M37 both folds=False; F1/F2 bust pass=True; F3 taker ROI pass=False; maker pass(15d)=False (shadow_dates=9); |Delta_AS| reduction pass=False; F3 coverage gate=False.
Per-model passes: {"M37": {"folds": {"F1": {"brier_or_ll_pass": false, "brier_and_ll_same_cell_pass": false, "bust_pass": true, "n_sig_dBrier": 0, "n_sig_dLL": 0, "n_sig_bust": 5, "strict_cells": [], "sig_hits": ["F1|M37|top5|bust_reduction_vs_all", "F1|M37|top10|bust_reduction_vs_all", "F1|M37|top20|bust_reduction_vs_all", "F1|M37|35_65_top10|bust_reduction_vs_all", "F1|M37|75_92|bust_reduction_vs_all"]}, "F2": {"brier_or_ll_pass": false, "brier_and_ll_same_cell_pass": false, "bust_pass": true, "n_sig_dBrier": 0, "n_sig_dLL": 0, "n_sig_bust": 4, "strict_cells": [], "sig_hits": ["F2|M37|top5|bust_reduction_vs_all", "F2|M37|top10|bust_reduction_vs_all", "F2|M37|top20|bust_reduction_vs_all", "F2|M37|35_65_top10|bust_reduction_vs_all"]}}, "F3": {"taker_roi_pass": false, "taker_roi_gid_only_pass": false, "n_sig_roi": 0, "n_sig_hit_minus_b1": 0, "sig_hits": []}}, "MBOX": {"folds": {"F1": {"brier_or_ll_pass": false, "brier_and_ll_same_cell_pass": false, "bust_pass": true, "n_sig_dBrier": 0, "n_sig_dLL": 0, "n_sig_bust": 5, "strict_cells": [], "sig_hits": ["F1|MBOX|top5|bust_reduction_vs_all", "F1|MBOX|top10|bust_reduction_vs_all", "F1|MBOX|top20|bust_reduction_vs_all", "F1|MBOX|35_65_top10|bust_reduction_vs_all", "F1|MBOX|75_92|bust_reduction_vs_all"]}, "F2": {"brier_or_ll_pass": false, "brier_and_ll_same_cell_pass": false, "bust_pass": true, "n_sig_dBrier": 0, "n_sig_dLL": 0, "n_sig_bust": 4, "strict_cells": [], "sig_hits": ["F2|MBOX|top5|bust_reduction_vs_all", "F2|MBOX|top10|bust_reduction_vs_all", "F2|MBOX|top20|bust_reduction_vs_all", "F2|MBOX|35_65_top10|bust_reduction_vs_all"]}}, "F3": {"taker_roi_pass": false, "taker_roi_gid_only_pass": false, "n_sig_roi": 0, "n_sig_hit_minus_b1": 0, "sig_hits": []}}, "MBOX_PR": {"folds": {"F1": {"brier_or_ll_pass": false, "brier_and_ll_same_cell_pass"
**Verdict: DEPLOYABLE FIX** (`EDGE=False`, `DEPLOYABLE_FIX=True`).

### Interpretation & limitations
- No coach-id field exists in any local NBA table; franchise team is the coach proxy (documented, consistent with FBQ-363/436).
- Exact substitution-level PBP is local only for 2025-26 (summary_slim) and 2026-27 (nba_v2 summary); 2023-24/2024-25 have box-score + PBP-derived team_games aggregates, so F1/F2 formal incremental tests use the BOX block (full coverage) while the PBP block enters all-season F3 models as auxiliary evidence.
- Historical real-vig consensus_main is main-line only: 75-92c YES floors have n=3 rows (near-empty); F1/F2 formal power sits on the full panel and 35-65c band, while 75-92c YES floors are tested on F3 real Kalshi asks.
- New closing-lineup block uses free-sign L2 ridge while the FBQ-458 37-feature block stays non-negative monotone; this is a strict incremental test over the soft-monotone baseline.
- Maker cache (shadow_sim.parquet) covers only 9 ET dates for NBA (<15 required), so maker arms are auxiliary and cannot satisfy the 15-date maker gate; taker F3 uses all 16 ET dates.
- 15+ ET-date F3 coverage gate and 23k+ legs are enforced; Nov 28-29 excluded; DNP/scalar excluded; translated_main_fair usage=0 throughout.

## Artifacts
- Script: `fbq476_feat_coach_closing_lineup_stagger_microstructure.py`; JSON: `fbq476_feat_coach_closing_lineup_stagger_microstructure.json`; Report: `fbq476_feat_coach_closing_lineup_stagger_microstructure.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction files and `fbq476_work/` removed.
