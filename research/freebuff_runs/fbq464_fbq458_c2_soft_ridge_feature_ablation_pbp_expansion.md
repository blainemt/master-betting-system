# FBQ-464 - FBQ-458 Child #2: Soft-Monotone Ridge Feature Ablation + PBP/DuckDB Micro-Feature Expansion

Generated: 2026-12-24T15:13:39.524363-08:00 | Seed: 4642026 | B=2000 | Verdict: **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True)

Research only. Read-only derived parquet/pkl/json; SQLite only via `?mode=ro` (not needed for pricing); no bets/APIs/secrets/live wiring. CoS-064 guardrails: `translated_main_fair` high-band rows used for probability/Brier/LogLoss ablation ONLY (zero ROI/EDGE); F1/F2 formal gate uses real-vig `consensus_main` only; F3 ROI uses real Kalshi asks (spread<=0.05, exact ceil fee, ET `slate_date`, DNP excluded); maker ROI uses `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.

## Part 1 - FBQ-458 37-Feature Ablation (translated high-band diagnostic, probability-only)

Panel n=318,166. Exact replication of FBQ-458 baseline (top decile dBrier/dLift):
| fold | decile | n | dBrier | dLogLoss | bust_red |
|---|---|---|---|---|---|
| F1 | top5% | 5699 | 0.000128 | 0.003917 | 0.0788 |
| F1 | top10% | 11598 | 0.000193 | 0.005252 | 0.0753 |
| F1 | top20% | 23047 | 0.000186 | 0.004396 | 0.0695 |
| F2 | top5% | 5524 | 0.000101 | 0.003277 | 0.0790 |
| F2 | top10% | 11004 | 0.000175 | 0.004814 | 0.0740 |
| F2 | top20% | 21617 | 0.000219 | 0.004754 | 0.0678 |

Top 15 features by mean drop-one OOS lift loss (positive = feature drives FBQ-458 lift):
| feature | F1_dBrier_loss | F2_dBrier_loss | mean_dBrier_loss | mean_dLL_loss | mean_bust_loss | coef_F1 | coef_F2 |
|---|---|---|---|---|---|---|---|
| f_logit_b1 | 0.000742 | 0.000534 | 0.000638 | 0.007831 | 0.0129 | 2.052 | 2.276 |
| f_prior_n | 0.000035 | -0.000002 | 0.000016 | 0.000309 | -0.0008 | 0.177 | 0.171 |
| f_3in4 | 0.000006 | 0.000012 | 0.000009 | 0.000203 | -0.0003 | 0.043 | 0.080 |
| f_phys_pf | 0.000011 | 0.000002 | 0.000007 | 0.000129 | -0.0002 | 0.024 | 0.027 |
| f_phys_rim | 0.000008 | 0.000004 | 0.000006 | 0.000126 | -0.0002 | 0.125 | 0.053 |
| f_rest | 0.000004 | 0.000008 | 0.000006 | 0.000150 | -0.0002 | 0.090 | 0.051 |
| f_cushion | 0.000007 | 0.000004 | 0.000005 | 0.000135 | -0.0003 | 0.248 | 0.098 |
| f_rest_adv | 0.000014 | -0.000003 | 0.000005 | 0.000132 | -0.0002 | 0.088 | 0.042 |
| f_travel | 0.000003 | 0.000003 | 0.000003 | 0.000070 | -0.0001 | 0.071 | 0.028 |
| f_pace | 0.000003 | 0.000003 | 0.000003 | 0.000071 | -0.0001 | 0.017 | 0.035 |
| f_opp_dreb | -0.000000 | 0.000006 | 0.000003 | 0.000055 | -0.0001 | 0.231 | 0.493 |
| f_opp_oreb | 0.000003 | 0.000002 | 0.000003 | 0.000062 | -0.0001 | 0.031 | 0.003 |
| f_opp_blk | 0.000003 | 0.000002 | 0.000003 | 0.000065 | -0.0001 | 0.192 | 0.226 |
| f_dvp | 0.000002 | 0.000002 | 0.000002 | 0.000032 | -0.0000 | 0.089 | 0.046 |
| f_min_stab | 0.000000 | 0.000003 | 0.000002 | 0.000049 | -0.0001 | 0.000 | 0.026 |

Group drop-one (mean per-decile lift loss on F1/F2):
| group | F1_group_dBrier_loss | F2_group_dBrier_loss | F1_group_dLL_loss | F2_group_dLL_loss | Shapley_brier_mean | Shapley_ll_mean |
|---|---|---|---|---|---|---|
| G1_market_cal | 0.000581 | 0.000386 | 0.006446 | 0.005900 | 0.001774 | 0.010285 |
| G2_history_role | 0.000016 | -0.000004 | 0.000304 | -0.000152 | 0.000165 | 0.001131 |
| G3_schedule_travel | 0.000005 | 0.000007 | 0.000038 | 0.000172 | -0.000019 | -0.000094 |
| G4_matchup_defense | -0.000001 | -0.000001 | 0.000001 | -0.000047 | 0.000046 | 0.000277 |
| G5_physicality | 0.000003 | -0.000002 | 0.000039 | -0.000093 | -0.000001 | 0.000017 |
| G6_interactions | 0.000001 | 0.000009 | 0.000019 | 0.000225 | 0.000147 | 0.001003 |

## Part 2 - Real-Vig Consensus Main Panel + 31 New PBP/DuckDB Micro-Features

Panel rows=146,292, games=1,284, dates=472, seasons={'2023-24': 49164, '2024-25': 50032, '2025-26': 47096}.
New causal micro-features (strictly pre-tip): `n_coach_q4_close`, `n_coach_q4_pull_lead`, `n_coach_q4_pull_trail`, `n_team_garbage_rate`, `n_team_blowout_rate`, `n_team_comeback_rate`, `n_team_close_rate`, `n_team_pace_prior`, `n_team_bench_share`, `n_team_top8share`, `n_team_height_vs_opp`, `n_opp_def_rtg`, `n_opp_fta_allow`, `n_opp_tov_forced`, `n_opp_blk_rate`, `n_opp_dreb_weak`, `n_backup_c_rim_dropoff`, `n_reb_cannibalization`, `n_reb_share_trend`, `n_ast_gap`, `n_ast_share_trend`, `n_min_trend`, `n_days_since_played`, `n_sched_4in6`, `n_sched_5in8`, `n_sched_games7`, `n_altitude_visitor`, `n_fatigue_x_usage`, `n_opp_fatigue_b2b`, `n_crew_fta`, `n_arena_ast`.

Walk-forward single-feature test (added to 37-feature baseline; positive = improves OOS):
| feature | F1_dLL_vs_M37 | F1_top10_dLL_delta | F2_dLL_vs_M37 | F2_top10_dLL_delta |
|---|---|---|---|---|
| n_coach_q4_close | 0.000027 | 0.000347 | 0.000022 | 0.000554 |
| n_coach_q4_pull_lead | -0.000021 | 0.000355 | 0.000068 | -0.000061 |
| n_coach_q4_pull_trail | 0.000038 | 0.000215 | 0.000017 | -0.000117 |
| n_team_garbage_rate | -0.000019 | 0.000405 | 0.000009 | -0.000143 |
| n_team_blowout_rate | -0.000140 | 0.000066 | 0.000004 | -0.000055 |
| n_team_comeback_rate | 0.000017 | 0.000231 | 0.000017 | -0.000012 |
| n_team_close_rate | 0.000011 | 0.000277 | 0.000017 | 0.000023 |
| n_team_pace_prior | 0.000042 | 0.000206 | 0.000027 | -0.000015 |
| n_team_bench_share | -0.000028 | 0.000057 | -0.000008 | -0.000160 |
| n_team_top8share | 0.000012 | 0.000103 | 0.000021 | 0.000017 |
| n_team_height_vs_opp | 0.000009 | 0.000175 | 0.000009 | 0.000003 |
| n_opp_def_rtg | 0.000015 | 0.000257 | 0.000024 | 0.000002 |
| n_opp_fta_allow | 0.000012 | 0.000105 | 0.000021 | 0.000018 |
| n_opp_tov_forced | 0.000013 | 0.000125 | 0.000021 | 0.000018 |
| n_opp_blk_rate | -0.000050 | 0.000232 | 0.000118 | -0.000057 |
| n_opp_dreb_weak | 0.000009 | 0.000284 | 0.000014 | 0.000076 |
| n_backup_c_rim_dropoff | 0.000051 | 0.000069 | 0.000032 | 0.000230 |
| n_reb_cannibalization | 0.000026 | 0.000071 | -0.000020 | -0.000335 |
| n_reb_share_trend | -0.000019 | 0.000339 | 0.000010 | -0.000041 |
| n_ast_gap | 0.000016 | 0.000232 | 0.000000 | -0.000001 |
| n_ast_share_trend | 0.000052 | 0.000361 | -0.000001 | 0.000134 |
| n_min_trend | 0.000002 | 0.000361 | 0.000020 | 0.000016 |
| n_days_since_played | -0.000024 | 0.000001 | 0.000034 | 0.000187 |
| n_sched_4in6 | 0.000013 | 0.000071 | 0.000051 | 0.000194 |
| n_sched_5in8 | 0.000019 | 0.000321 | 0.000021 | 0.000004 |
| n_sched_games7 | 0.000046 | 0.000275 | 0.000079 | -0.000028 |
| n_altitude_visitor | 0.000064 | -0.000159 | -0.000153 | -0.000440 |
| n_fatigue_x_usage | 0.000005 | 0.000093 | 0.000011 | -0.000065 |
| n_opp_fatigue_b2b | -0.000005 | 0.000093 | -0.000028 | -0.000457 |
| n_crew_fta | 0.000000 | 0.000000 | 0.000015 | -0.000016 |
| n_arena_ast | -0.000027 | 0.000129 | 0.000000 | -0.000001 |

Nested-CV pruning selection (inner time-series CV on outer training seasons only):
| outer | candidate | selected | inner_logloss | inner_brier | n_inner_val |
|---|---|---|---|---|---|
| F1 | S37 |  | 0.681784 | 0.244271 | 29390 |
| F1 | ALL |  | 0.682757 | 0.244736 | 29390 |
| F1 | F3AVAIL |  | 0.682402 | 0.244570 | 29390 |
| F1 | CORR |  | 0.682852 | 0.244783 | 29390 |
| F1 | TOP8 |  | 0.681641 | 0.244195 | 29390 |
| F1 | TOP16 | YES | 0.681576 | 0.244164 | 29390 |
| F1 | TOP16CORR |  | 0.681601 | 0.244177 | 29390 |
| F2 | S37 |  | 0.681976 | 0.244514 | 59426 |
| F2 | ALL |  | 0.682436 | 0.244739 | 59426 |
| F2 | F3AVAIL |  | 0.682373 | 0.244714 | 59426 |
| F2 | CORR |  | 0.682294 | 0.244669 | 59426 |
| F2 | TOP8 |  | 0.681850 | 0.244448 | 59426 |
| F2 | TOP16 |  | 0.681920 | 0.244484 | 59426 |
| F2 | TOP16CORR | YES | 0.681834 | 0.244442 | 59426 |
| F3 | S37 | YES | 0.682713 | 0.244864 | 87496 |
| F3 | ALL |  | 0.683012 | 0.245008 | 87496 |
| F3 | F3AVAIL |  | 0.682935 | 0.244973 | 87496 |
| F3 | CORR |  | 0.682966 | 0.244987 | 87496 |
| F3 | TOP8 |  | 0.682834 | 0.244922 | 87496 |
| F3 | TOP16 |  | 0.682788 | 0.244901 | 87496 |
| F3 | TOP16CORR |  | 0.682716 | 0.244867 | 87496 |

F1/F2 OOS model comparison vs B1 (real-vig consensus_main only):
| fold | model | slice | n | dBrier | dLogLoss | dBrier_CI_gid | bust_red | hit |
|---|---|---|---|---|---|---|---|---|
| F1 | M37 | full | 50032 | 0.000094 | 0.000209 |  |  |  |
| F1 | M37 | top5% | 2460 | 0.000680 | 0.001549 | [-0.000891, 0.002234] | 0.1663 | 0.6663 |
| F1 | M37 | top10% | 5068 | 0.000163 | 0.000414 | [-0.000805, 0.001099] | 0.1292 | 0.6292 |
| F1 | M37 | top20% | 10066 | 0.000160 | 0.000367 | [-0.000514, 0.000826] | 0.0982 | 0.5982 |
| F1 | Mexp | full | 50032 | -0.000013 | -0.000011 |  |  |  |
| F1 | Mexp | top5% | 2358 | 0.000850 | 0.001901 | [-0.000991, 0.002673] | 0.1701 | 0.6701 |
| F1 | Mexp | top10% | 4911 | 0.000192 | 0.000464 | [-0.000854, 0.001245] | 0.1325 | 0.6325 |
| F1 | Mexp | top20% | 9808 | -0.000200 | -0.000371 | [-0.000922, 0.000512] | 0.0996 | 0.5996 |
| F1 | Mpruned | full | 50032 | 0.000082 | 0.000181 |  |  |  |
| F1 | Mpruned | top5% | 2424 | 0.001679 | 0.003598 | [-0.000034, 0.003451] | 0.1762 | 0.6762 |
| F1 | Mpruned | top10% | 5005 | 0.000259 | 0.000590 | [-0.000740, 0.001296] | 0.1294 | 0.6294 |
| F1 | Mpruned | top20% | 9994 | -0.000003 | 0.000026 | [-0.000702, 0.000681] | 0.0972 | 0.5972 |
| F2 | M37 | full | 47096 | 0.000358 | 0.000728 |  |  |  |
| F2 | M37 | top5% | 2204 | 0.000509 | 0.001016 | [-0.001084, 0.001964] | 0.1556 | 0.6556 |
| F2 | M37 | top10% | 4555 | 0.000734 | 0.001499 | [-0.000104, 0.001557] | 0.1274 | 0.6274 |
| F2 | M37 | top20% | 9240 | 0.000669 | 0.001363 | [0.000107, 0.001200] | 0.1043 | 0.6043 |
| F2 | Mexp | full | 47096 | 0.000339 | 0.000680 |  |  |  |
| F2 | Mexp | top5% | 2134 | 0.000494 | 0.000889 | [-0.001142, 0.002259] | 0.1542 | 0.6542 |
| F2 | Mexp | top10% | 4456 | 0.001132 | 0.002271 | [0.000079, 0.002128] | 0.1311 | 0.6311 |
| F2 | Mexp | top20% | 9164 | 0.000610 | 0.001224 | [-0.000031, 0.001237] | 0.1014 | 0.6014 |
| F2 | Mpruned | full | 47096 | 0.000295 | 0.000591 |  |  |  |
| F2 | Mpruned | top5% | 2196 | 0.000244 | 0.000370 | [-0.001326, 0.001796] | 0.1512 | 0.6512 |
| F2 | Mpruned | top10% | 4466 | 0.000849 | 0.001687 | [-0.000110, 0.001850] | 0.1276 | 0.6276 |
| F2 | Mpruned | top20% | 9179 | 0.000595 | 0.001192 | [-0.000033, 0.001182] | 0.1009 | 0.6009 |

## Part 3 - F3 Dec-2026 Real Kalshi Asks (full multi-date coverage)

F3 legs=26,842, ET dates=16 (2026-12-03..2026-12-23), games=104, global results binary tickers=30,434, global ET dates=22, coverage gate=True, hist-F3 gid overlap=0, DNP dropped=0.
| model | slice | n | hit | mean_ask | taker_ROI_ceil | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|
| M37 | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.56%] |
| M37 | top5% | 1342 | 0.9449 | 0.9628 | -0.0287 | [-4.24%, -1.64%] | [-3.92%, -1.82%] |
| M37 | top10% | 2684 | 0.9329 | 0.9469 | -0.0251 | [-3.62%, -1.50%] | [-3.35%, -1.67%] |
| M37 | top20% | 5368 | 0.9113 | 0.9207 | -0.0208 | [-2.99%, -1.22%] | [-2.89%, -1.35%] |
| M37 | highband_top10 | 843 | 0.9502 | 0.9703 | -0.0308 | [-4.57%, -1.68%] | [-4.09%, -1.76%] |
| Mexp | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.56%] |
| Mexp | top5% | 1342 | 0.9434 | 0.9633 | -0.0307 | [-4.43%, -1.75%] | [-4.10%, -2.10%] |
| Mexp | top10% | 2684 | 0.9329 | 0.9470 | -0.0251 | [-3.61%, -1.51%] | [-3.43%, -1.54%] |
| Mexp | top20% | 5368 | 0.9113 | 0.9209 | -0.0211 | [-3.01%, -1.21%] | [-2.99%, -1.26%] |
| Mexp | highband_top10 | 843 | 0.9502 | 0.9709 | -0.0313 | [-4.67%, -1.65%] | [-4.15%, -1.83%] |
| Mpruned | full | 26842 | 0.5000 | 0.5101 | -0.0471 | [-4.78%, -4.63%] | [-4.83%, -4.56%] |
| Mpruned | top5% | 1342 | 0.9449 | 0.9628 | -0.0287 | [-4.24%, -1.64%] | [-3.92%, -1.82%] |
| Mpruned | top10% | 2684 | 0.9329 | 0.9469 | -0.0251 | [-3.62%, -1.50%] | [-3.35%, -1.67%] |
| Mpruned | top20% | 5368 | 0.9113 | 0.9207 | -0.0208 | [-2.99%, -1.22%] | [-2.89%, -1.35%] |
| Mpruned | highband_top10 | 843 | 0.9502 | 0.9703 | -0.0308 | [-4.57%, -1.68%] | [-4.09%, -1.76%] |

Maker fill-conditional sim (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`): matched NBA rows=5536, tickers=2770, games=64, dates=9 (too_short_15d=True).
| arm | limit | n | n_fill | fill_rate | y_all | y_fill | adv_vs_all | ROI_fill_ceil | CI_gid |
|---|---|---|---|---|---|---|---|---|---|
| full | bid | 5536 | 677 | 0.1223 | 0.5004 | 0.5362 | 0.0358 | -0.0361 | [-9.14%, 1.73%] |
| full | bid1c_passive | 5536 | 1476 | 0.2666 | 0.5004 | 0.5156 | 0.0152 | -0.0292 | [-6.82%, 1.02%] |
| top10 | bid | 397 | 28 | 0.0705 | 0.9295 | 0.9286 | -0.0009 | 0.0074 | [-10.35%, 8.56%] |
| top10 | bid1c_passive | 397 | 91 | 0.2292 | 0.9295 | 0.9341 | 0.0046 | 0.0039 | [-7.31%, 6.02%] |
| top20 | bid | 1008 | 96 | 0.0952 | 0.9107 | 0.8854 | -0.0253 | -0.0135 | [-9.69%, 5.20%] |
| top20 | bid1c_passive | 1008 | 250 | 0.2480 | 0.9107 | 0.8920 | -0.0187 | -0.0161 | [-6.85%, 2.98%] |
| hb10 | bid | 56 | 3 | 0.0536 | 0.9821 | 1.0000 | 0.0179 | 0.0638 | NA |
| hb10 | bid1c_passive | 56 | 14 | 0.2500 | 0.9821 | 1.0000 | 0.0179 | 0.0518 | [4.31%, 6.06%] |

Adverse-selection reduction (positive = |E[y|fill]-E[y|all]| smaller than all matched rows):
| arm|limit | diff_abs_AS_reduction | CI_gid | p_gid | CI_date |
|---|---|---|---|---|
| top10|bid | 0.0349 | [-0.0781, 0.0591] | 0.4813 | [-0.0825, 0.0596] |
| top10|bid1c_passive | 0.0106 | [-0.0510, 0.0306] | 0.5677 | [-0.0322, 0.0272] |
| top20|bid | 0.0105 | [-0.0706, 0.0643] | 0.4273 | [-0.0338, 0.0575] |
| top20|bid1c_passive | -0.0035 | [-0.0474, 0.0325] | 0.5567 | [-0.0473, 0.0272] |
| hb10|bid | 0.0180 | [-0.0334, 0.0679] | 0.2374 | [-0.0578, 0.0753] |
| hb10|bid1c_passive | -0.0026 | [-0.0510, 0.0370] | 0.4588 | [-0.0668, 0.0356] |

Frozen evaluator variant: F3_Mpruned_YES_all; metrics={"n": 26842.0, "brier": 0.135673, "brier_model": 0.135673, "brier_market": 0.13498, "brier_skill_vs_market": -0.005133, "log_loss": 0.436088, "ece_10bin": 0.019192, "roi_pre_fee": -0.046191, "roi_post_fee": -0.082315, "hit_rate": 0.5, "p_value_roi_post_fee_le0": 1.0}
blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 26842, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 26842.0, "claimed": 26842.0, "units": "count", "recomputed": 26842, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.135673, "claimed": 0.135673, "units": "fraction", "recomputed": 0.13567297635623507, "diff": -2.364376491814646e-08, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.436088, "claimed": 0.

## Multiplicity, Gate, Verdict & Limitations

Formal tests=86; BH q(gid)<=0.05=21; BH q(date)<=0.05=21; Holm p(gid)<=0.05=19; families={'F3_AS_REDUCTION': 6, 'F3_MAKER_ROI': 5, 'M37_F3_HIT_MINUS_B1': 3, 'M37_F3_TAKER_ROI': 3, 'M37_F3_TAKER_ROI_HB': 1, 'M37_HIST_BUST_RED': 6, 'M37_HIST_DBRIER': 6, 'M37_HIST_DLL': 6, 'Mexp_F3_HIT_MINUS_B1': 3, 'Mexp_F3_TAKER_ROI': 3, 'Mexp_F3_TAKER_ROI_HB': 1, 'Mexp_HIST_BUST_RED': 6, 'Mexp_HIST_DBRIER': 6, 'Mexp_HIST_DLL': 6, 'Mpruned_F3_HIT_MINUS_B1': 3, 'Mpruned_F3_TAKER_ROI': 3, 'Mpruned_F3_TAKER_ROI_HB': 1, 'Mpruned_HIST_BUST_RED': 6, 'Mpruned_HIST_DBRIER': 6, 'Mpruned_HIST_DLL': 6}.
Gate: primary=Mpruned; F1/F2 Brier-or-LL both-fold pass=False (strict same-decile dBrier+dLL=False); F1/F2 bust pass=True; F3 taker ROI pass=False; maker pass(15d)=False (shadow_dates=9); |Delta_AS| reduction pass=False; F3 coverage gate=True.
Per-model passes: {"M37": {"folds": {"F1": {"dBrier_sig": 0, "dLogLoss_sig": 0, "bust_red_sig": 3, "brier_or_ll_pass": false, "brier_and_ll_same_decile_pass": false, "bust_pass": true, "sig_hits": ["F1|M37|top5|bust_reduction_vs_all", "F1|M37|top10|bust_reduction_vs_all", "F1|M37|top20|bust_reduction_vs_all"]}, "F2": {"dBrier_sig": 1, "dLogLoss_sig": 1, "bust_red_sig": 3, "brier_or_ll_pass": true, "brier_and_ll_same_decile_pass": true, "bust_pass": true, "sig_hits": ["F2|M37|top20|dBrier", "F2|M37|top20|dLogLoss", "F2|M37|top5|bust_reduction_vs_all", "F2|M37|top10|bust_reduction_vs_all", "F2|M37|top20|bust_reduction_vs_all"]}}, "F3": {"taker_roi_sig": 0, "taker_roi_hb_sig": 0, "taker_roi_pass": false, "taker_roi_gid_only_pass": false, "sig_hits": []}}, "Mexp": {"folds": {"F1": {"dBrier_sig": 0, "dLogLoss_sig": 0, "bust_red_sig": 3, "brier_or_ll_pass": false, "brier_and_ll_same_decile_pass": false, "bust_pass": true, "sig_hits": ["F1|Mexp|top5|bust_reduction_vs_all", "F1|Mexp|top10|bust_reduction_vs_all", "F1|Mexp|top20|bust_reduction_vs_all"]}, "F2": {"dBrier_sig": 0, "dLogLoss_sig": 0, "bust_red_sig": 3, "brier_or_ll_pass": false, "brier_and_ll_same_decile_pass": false, "bust_pass": true, "sig_hits": ["F2|Mexp|top5|bust_reduction_vs_all", "F2|Mexp|top10|bust_reduction_vs_all", "F2|Mexp|top20|bust_reduction_vs_all"]}}, "F3": {"taker_roi_sig": 0, "taker_roi_hb_sig": 0, "taker_roi_pass": false, "taker_roi_gid_only_pass": false, "sig_hits": []}}, "Mpruned": {"folds": {"F1": {"dBrier_sig": 0, "dLogLoss_sig": 0, "bust_red_sig": 3, "brier_or_ll_pass": false, "brier_and_ll_same_decile_pass": false, "bust_pass": true, "sig_hits": ["F1|Mpruned|top5|bust_reduction_vs_all", "F1|Mpruned|top10|bust_reduction_vs_all", "F1|Mpruned|top20|bust_reduction_vs_all"]}, "F2": {"dBrier_sig": 0, "dLogLoss_sig": 
**Verdict: DEPLOYABLE FIX** (`EDGE=False`, `DEPLOYABLE_FIX=True`).
EDGE=False: F3 real-ask taker ROI did not pass clustered BH q<=0.05 (best Mpruned top10 ROI=-0.0251, CI_gid=[-3.62%, -1.50%]); maker cache has only 9 ET dates (<15), and |Delta_AS| reduction did not pass.
DEPLOYABLE_FIX rationale: driven by F1 & F2 top-decile realized tail-bust reduction vs all legs (`bust_reduction_vs_all`, all 3 deciles BH q<=0.05 in both folds, same metric definition as FBQ-458); direct OOS dBrier/dLogLoss vs B1 did NOT pass BH in both folds on real-vig consensus_main. No ROI claim is made from Part 1 translated_main_fair rows.

### Interpretation & limitations
- Part 1 high-band translated_main_fair rows are synthetic zero-vig (fair==ask): used only for Brier/LogLoss ablation attribution; no ROI or EDGE claim is derived from them.
- F1/F2 formal gate uses real-vig consensus_main main-line rows (fair near 0.50); top-decile selection is therefore over main-line near-coinflip props, not high-probability near-certain legs.
- Several new PBP/venue features (coach Q4 pull, Q4 starter minutes, backup-C rim drop-off, historical crew/arena, 3-in-4 x usage) have zero coverage in Dec-2026 F3 (legacy PBP tables end in 2025-26); F3 relies on player-history, matchup lookup, schedule-derived and 2026-27 box-prior features.
- 2026-27 box union (nba_box + nba_v2/box) covers Oct 20-Dec 23 2026; F3 box-derived priors use only prior games (strictly before ET slate_date).
- Shadow maker cache covers only 9 ET dates (8 for hb10; <15 required), so maker arms are auxiliary and cannot satisfy the 15-date EDGE maker gate; taker F3 uses all 16 ET dates. The only positive maker cell (hb10 bid1c_passive) has just 56 matched rows, 14 fills and 8 dates, so it is small-sample and not gate-eligible.
- Nested CV inner screen fits 1-parameter monotone logistic slopes on inner validation residuals; it is a screen inside the outer training seasons only (outer test labels never used for selection).

## Artifacts
- Script: `fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion.py`; JSON: `fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion.json`; Report: `fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction files and `fbq464_work/` removed.
