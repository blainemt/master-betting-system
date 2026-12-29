# Batch 16 — Positive-correlation same-game 2/3-leg copula & Kalshi combo-tax study (batch16_v1)

Generated 2026-12-27 03:31 PT. Research/paper only. Script SHA-256 `3f612315fef6467645d95d2a671e3bec24eddcd20a62e2eefafed9bc55ae33e4`. GPU: NVIDIA RTX 2000 Ada Generation.

Date range: 2026-10-21 .. 2026-12-26. Cutoff assertion: all dates < 2026-12-27: True.

## Universe

- ticket_legs_total: 18553
- ticket_legs_graded: 18332
- ticket_legs_with_real_ask: 15003
- snapshot_legs_total: 134690
- snapshot_legs_graded: 79264
- same_game_pairs_ticket: 40097
- same_game_pairs_snapshot: 28802
- same_game_pairs_total: 68899
- same_game_pairs_dedup: 55617
- same_game_triples_total: 226906
- same_game_triples_dedup: 193821
- pairs_by_archetype: {'opponent_pace': 18373, 'teammate': 17430, 'prop_total': 5255, 'same_player': 3617, 'prop_own_team': 2923, 'prop_opp_team': 2874, 'team_spread_total_opp': 1886, 'team_total_total_opp': 801, 'team_moneyline_total_opp': 785, 'team_spread_spread_same': 535, 'team_moneyline_moneyline_opp': 228, 'team_moneyline_spread_opp': 220, 'team_moneyline_spread_same': 201, 'team_moneyline_moneyline_same': 106, 'team_team_total_total_opp': 93, 'team_spread_spread_opp': 88, 'team_team_total_team_total_opp': 72, 'team_spread_team_total_same': 63, 'team_spread_team_total_opp': 61, 'team_moneyline_team_total_opp': 3, 'team_moneyline_team_total_same': 3}
- pairs_by_sport: {'NBA': 34642, 'NHL': 17312, 'NFL': 2662, 'NCAAB': 979, 'NCAAF': 22}
- grade_sources_ticket_legs: {'box_agrees': 9375, 'graded': 7165, 'score_agrees': 1172, 'box': 463, 'score': 91, 'box_conflicts': 90, 'dnp_void': 54}
- historical_pairs: 12475535
- historical_pairs_by_sport: {'NHL': 10472166, 'NBA': 1936262, 'NFL': 67107}
- real_combos: 563
- real_combos_with_same_game_pair: 477
- real_combos_2_3_legs: 6

## Kalshi combo correlation tax (real combo ask / prod(leg asks))

| segment | n | median ratio | mean ratio | median all-in ratio | share>1 | graded | wins | realized joint | mean prod ask | mean combo ask | realized/prod ask |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all_full_coverage_core6 | 409 | 1.6359 | 10.9458 | 1.7422 | 0.9535 | 318 | 7 | 0.0220 | 0.0436 | 0.0509 | 0.5051 |
| with_same_game_pair | 383 | 1.6649 | 9.0938 | 1.7707 | 0.9608 | 292 | 7 | 0.0240 | 0.0397 | 0.0478 | 0.6034 |
| no_same_game_pair | 26 | 1.1732 | 38.2273 | 1.2489 | 0.8462 | 26 | 0 | 0.0000 | 0.0868 | 0.0857 | 0.0000 |
| legs_2_3 | 6 | 1.0567 | 1.0772 | 1.1047 | 1.0000 | 6 | 1 | 0.1667 | 0.3252 | 0.3360 | 0.5125 |
| legs_4_10 | 25 | 1.1000 | 1.1016 | 1.1473 | 0.8400 | 25 | 4 | 0.1600 | 0.2277 | 0.2337 | 0.7027 |
| legs_11_30 | 162 | 1.4457 | 7.9909 | 1.5385 | 0.9506 | 136 | 2 | 0.0147 | 0.0357 | 0.0461 | 0.4118 |
| legs_31_plus | 216 | 1.9411 | 14.5754 | 2.0676 | 0.9676 | 151 | 0 | 0.0000 | 0.0090 | 0.0136 | 0.0000 |
| sg_share_lt_2pct | 39 | 1.2240 | 26.0078 | 1.3040 | 0.8718 | 38 | 0 | 0.0000 | 0.0606 | 0.0601 | 0.0000 |
| sg_share_2_6pct | 69 | 1.8853 | 2.1363 | 2.0062 | 0.9565 | 63 | 0 | 0.0000 | 0.0221 | 0.0285 | 0.0000 |
| sg_share_ge_6pct | 301 | 1.6520 | 11.0136 | 1.7599 | 0.9635 | 217 | 7 | 0.0323 | 0.0469 | 0.0558 | 0.6885 |

Regression log(price ratio) = {'intercept': -1.063368, 'sg_pair_share': 0.563996, 'log_leg_count': 0.50406}


Empirical tax multiplier used for stress (median combo_ask/prod_asks over combos with same-game pairs): 1.6649


## Historical tetrachoric rho by sport/archetype (history before cutoff)

| sport | archetype | rho | hist pairs |
|---|---|---|---|
| ALL | ['nfl_player_player'] | -0.020 | 62343 |
| ALL | ['opponent_pace'] | 0.000 | 5297149 |
| ALL | ['prop_opp_team'] | -0.190 | 769279 |
| ALL | ['prop_own_team'] | 0.190 | 769279 |
| ALL | ['prop_total'] | 0.180 | 351144 |
| ALL | ['same_player'] | 0.410 | 529205 |
| ALL | ['team_moneyline_moneyline_opp'] | -0.950 | 5970 |
| ALL | ['team_moneyline_spread_opp'] | -0.950 | 14938 |
| ALL | ['team_moneyline_spread_same'] | 0.950 | 14938 |
| ALL | ['team_moneyline_total'] | 0.000 | 11914 |
| ALL | ['team_spread_spread_opp'] | -0.950 | 10467 |
| ALL | ['team_spread_spread_same'] | 0.950 | 2998 |
| ALL | ['team_spread_total'] | 0.080 | 14886 |
| ALL | ['teammate'] | 0.090 | 4621025 |
| NBA | opponent_pace | 0.000 | 729085 |
| NBA | prop_opp_team | -0.110 | 197631 |
| NBA | prop_own_team | 0.090 | 197631 |
| NBA | prop_total | 0.080 | 65320 |
| NBA | same_player | 0.270 | 95705 |
| NBA | team_moneyline_moneyline_opp | -0.950 | 1499 |
| NBA | team_moneyline_spread_opp | -0.950 | 5996 |
| NBA | team_moneyline_spread_same | 0.950 | 5996 |
| NBA | team_moneyline_total | 0.000 | 2972 |
| NBA | team_spread_spread_opp | -0.950 | 5996 |
| NBA | team_spread_spread_same | 0.950 | 2998 |
| NBA | team_spread_total | 0.000 | 5944 |
| NBA | teammate | 0.010 | 619489 |
| NFL | nfl_player_player | -0.020 | 62343 |
| NFL | same_player | 0.750 | 4764 |
| NHL | opponent_pace | -0.010 | 4568064 |
| NHL | prop_opp_team | -0.230 | 571648 |
| NHL | prop_own_team | 0.230 | 571648 |
| NHL | prop_total | 0.220 | 285824 |
| NHL | same_player | 0.440 | 428736 |
| NHL | team_moneyline_moneyline_opp | -0.950 | 4471 |
| NHL | team_moneyline_spread_opp | -0.950 | 8942 |
| NHL | team_moneyline_spread_same | 0.950 | 8942 |
| NHL | team_moneyline_total | 0.000 | 8942 |
| NHL | team_spread_spread_opp | -0.950 | 4471 |
| NHL | team_spread_total | 0.160 | 8942 |
| NHL | teammate | 0.090 | 4001536 |

## Empirical same-game pair dependence (dedup pairs)

| sport | archetype | pairs | joint hit | mean prod ask | joint/prod ask | mean rho |
|---|---|---|---|---|---|---|
| NBA | opponent_pace | 12060 | 0.6152 | 0.6377 | 0.9647 | 0.000 |
| NBA | prop_opp_team | 1854 | 0.4547 | 0.4588 | 0.9910 | -0.005 |
| NBA | prop_own_team | 1883 | 0.4572 | 0.4635 | 0.9865 | 0.004 |
| NBA | prop_total | 2490 | 0.4245 | 0.4259 | 0.9968 | -0.001 |
| NBA | same_player | 2978 | 0.2653 | 0.3499 | 0.7582 | -0.009 |
| NBA | team_moneyline_moneyline_opp | 40 | 0.2750 | 0.2515 | 1.0932 | 0.142 |
| NBA | team_moneyline_spread_opp | 45 | 0.2000 | 0.2492 | 0.8027 | -0.063 |
| NBA | team_moneyline_spread_same | 41 | 0.1951 | 0.2665 | 0.7322 | -0.116 |
| NBA | team_moneyline_total_opp | 87 | 0.2529 | 0.2874 | 0.8800 | 0.000 |
| NBA | team_spread_spread_same | 337 | 0.1573 | 0.2519 | 0.6245 | -0.262 |
| NBA | team_spread_team_total_opp | 50 | 0.7800 | 0.7339 | 1.0628 | 0.000 |
| NBA | team_spread_team_total_same | 55 | 0.7455 | 0.7272 | 1.0251 | 0.000 |
| NBA | team_spread_total_opp | 836 | 0.2967 | 0.3182 | 0.9324 | 0.000 |
| NBA | team_team_total_team_total_opp | 68 | 0.7794 | 0.6953 | 1.1209 | 0.000 |
| NBA | team_team_total_total_opp | 73 | 0.6849 | 0.7372 | 0.9291 | 0.000 |
| NBA | team_total_total_opp | 217 | 0.1705 | 0.2550 | 0.6687 | 0.000 |
| NBA | teammate | 11492 | 0.6113 | 0.6296 | 0.9710 | 0.004 |
| NCAAB | team_moneyline_spread_opp | 38 | 0.8684 | 0.6869 | 1.2643 | 0.000 |
| NCAAB | team_moneyline_total_opp | 83 | 0.7349 | 0.7151 | 1.0277 | 0.000 |
| NCAAB | team_spread_spread_opp | 30 | 0.7000 | 0.7432 | 0.9419 | 0.000 |
| NCAAB | team_spread_spread_same | 101 | 0.7426 | 0.6571 | 1.1301 | 0.000 |
| NCAAB | team_spread_total_opp | 488 | 0.7131 | 0.7007 | 1.0178 | 0.000 |
| NCAAB | team_total_total_opp | 219 | 0.7169 | 0.6652 | 1.0777 | 0.000 |
| NFL | opponent_pace | 1161 | 0.6839 | 0.7325 | 0.9337 | 0.000 |
| NFL | prop_opp_team | 97 | 0.6907 | 0.7254 | 0.9522 | 0.000 |
| NFL | prop_own_team | 83 | 0.7349 | 0.7286 | 1.0087 | 0.000 |
| NFL | prop_total | 76 | 0.7895 | 0.7343 | 1.0752 | 0.000 |
| NFL | team_spread_total_opp | 44 | 0.7500 | 0.6937 | 1.0812 | 0.000 |
| NFL | teammate | 1122 | 0.6791 | 0.7364 | 0.9222 | 0.000 |
| NHL | opponent_pace | 5152 | 0.4204 | 0.4260 | 0.9869 | -0.003 |
| NHL | prop_opp_team | 923 | 0.2763 | 0.2964 | 0.9322 | -0.020 |
| NHL | prop_own_team | 957 | 0.3030 | 0.3062 | 0.9896 | 0.021 |
| NHL | prop_total | 2689 | 0.2990 | 0.2978 | 1.0040 | 0.009 |
| NHL | same_player | 639 | 0.0188 | 0.2601 | 0.0722 | -0.406 |
| NHL | team_moneyline_moneyline_opp | 184 | 0.2446 | 0.2515 | 0.9722 | 0.041 |
| NHL | team_moneyline_moneyline_same | 89 | 0.0000 | 0.2500 | 0.0000 | 0.000 |
| NHL | team_moneyline_spread_opp | 129 | 0.2481 | 0.2489 | 0.9965 | -0.007 |
| NHL | team_moneyline_spread_same | 130 | 0.2462 | 0.2498 | 0.9856 | -0.015 |
| NHL | team_moneyline_total_opp | 599 | 0.2404 | 0.2523 | 0.9529 | 0.000 |
| NHL | team_spread_spread_opp | 32 | 0.2188 | 0.2007 | 1.0900 | -0.059 |
| NHL | team_spread_spread_same | 82 | 0.0976 | 0.2377 | 0.4104 | 0.000 |
| NHL | team_spread_total_opp | 511 | 0.2818 | 0.2857 | 0.9864 | 0.000 |
| NHL | team_total_total_opp | 355 | 0.1324 | 0.2379 | 0.5566 | 0.000 |
| NHL | teammate | 4816 | 0.4234 | 0.4275 | 0.9905 | 0.030 |
| ALL | opponent_pace | 18373 | 0.5649 | 0.5843 | 0.9668 | -0.001 |
| ALL | prop_opp_team | 2874 | 0.4054 | 0.4156 | 0.9753 | -0.010 |
| ALL | prop_own_team | 2923 | 0.4146 | 0.4195 | 0.9884 | 0.010 |
| ALL | prop_total | 5255 | 0.3656 | 0.3648 | 1.0021 | 0.004 |
| ALL | same_player | 3617 | 0.2217 | 0.3340 | 0.6638 | -0.079 |
| ALL | team_moneyline_moneyline_opp | 228 | 0.2588 | 0.2592 | 0.9985 | 0.058 |
| ALL | team_moneyline_moneyline_same | 106 | 0.0000 | 0.2506 | 0.0000 | 0.000 |
| ALL | team_moneyline_spread_opp | 220 | 0.3545 | 0.3383 | 1.0479 | -0.017 |
| ALL | team_moneyline_spread_same | 201 | 0.2985 | 0.3086 | 0.9674 | -0.033 |
| ALL | team_moneyline_team_total_opp | 3 | 0.6667 | 0.7357 | 0.9062 | 0.000 |
| ALL | team_moneyline_team_total_same | 3 | 0.6667 | 0.6823 | 0.9771 | 0.000 |
| ALL | team_moneyline_total_opp | 785 | 0.2994 | 0.3133 | 0.9555 | 0.000 |
| ALL | team_spread_spread_opp | 88 | 0.4318 | 0.4547 | 0.9497 | -0.140 |
| ALL | team_spread_spread_same | 535 | 0.2710 | 0.3345 | 0.8102 | -0.165 |
| ALL | team_spread_team_total_opp | 61 | 0.7541 | 0.7410 | 1.0177 | 0.000 |
| ALL | team_spread_team_total_same | 63 | 0.7302 | 0.7283 | 1.0026 | 0.000 |
| ALL | team_spread_total_opp | 1886 | 0.4125 | 0.4190 | 0.9846 | 0.000 |
| ALL | team_team_total_team_total_opp | 72 | 0.7639 | 0.6945 | 1.0999 | 0.000 |
| ALL | team_team_total_total_opp | 93 | 0.7204 | 0.7447 | 0.9674 | 0.000 |
| ALL | team_total_total_opp | 801 | 0.3134 | 0.3656 | 0.8571 | 0.000 |
| ALL | teammate | 17430 | 0.5637 | 0.5806 | 0.9710 | 0.011 |

## Stage A — walk-forward joint-hit accuracy

Walk-forward folds: [{"cutoff": "2026-11-20", "block_end": "2026-11-25", "train_pairs_dedup": 4359, "test_pairs": 2109}, {"cutoff": "2026-11-26", "block_end": "2026-11-30", "train_pairs_dedup": 5772, "test_pairs": 3288}, {"cutoff": "2026-12-01", "block_end": "2026-12-05", "train_pairs_dedup": 8240, "test_pairs": 5796}, {"cutoff": "2026-12-06", "block_end": "2026-12-09", "train_pairs_dedup": 13612, "test_pairs": 5263}, {"cutoff": "2026-12-10", "block_end": "2026-12-13", "train_pairs_dedup": 18441, "test_pairs": 10068}, {"cutoff": "2026-12-14", "block_end": "2026-12-18", "train_pairs_dedup": 26760, "test_pairs": 9235}, {"cutoff": "2026-12-19", "block_end": "2026-12-22", "train_pairs_dedup": 35496, "test_pairs": 9677}, {"cutoff": "2026-12-23", "block_end": "2026-12-26", "train_pairs_dedup": 43701, "test_pairs": 17319}]

| segment | source | model | pairs | joint hit | mean pred | brier | logloss | Δ brier vs indep | Δ logloss vs indep |
|---|---|---|---|---|---|---|---|---|---|
| wf_oos_all | all | indep_prod_ask | 51258 | 0.4641 | 0.4894 | 0.17787 | 0.53923 | 0.00000 | 0.00000 |
| wf_oos_all | all | gauss_hist | 51258 | 0.4641 | 0.4879 | 0.17637 | 0.53451 | -0.00150 | -0.00472 |
| wf_oos_all | all | t_hist | 51258 | 0.4641 | 0.4933 | 0.17671 | 0.53571 | -0.00116 | -0.00352 |
| wf_oos_all | all | xgb | 51258 | 0.4641 | 0.4687 | 0.17821 | 0.53822 | 0.00034 | -0.00101 |
| wf_oos_all | all | cat | 51258 | 0.4641 | 0.4505 | 0.18038 | 0.54524 | 0.00251 | 0.00601 |
| wf_oos_all | all | nn | 51258 | 0.4641 | 0.4755 | 0.18211 | 0.54632 | 0.00425 | 0.00709 |
| wf_oos_all | all | ensemble | 51258 | 0.4641 | 0.4649 | 0.17772 | 0.53621 | -0.00015 | -0.00302 |
| wf_oos_all | ticket | indep_prod_ask | 22601 | 0.7436 | 0.7752 | 0.18324 | 0.55079 | 0.00000 | 0.00000 |
| wf_oos_all | ticket | gauss_hist | 22601 | 0.7436 | 0.7758 | 0.18327 | 0.55089 | 0.00003 | 0.00010 |
| wf_oos_all | ticket | t_hist | 22601 | 0.7436 | 0.7854 | 0.18397 | 0.55330 | 0.00073 | 0.00251 |
| wf_oos_all | ticket | xgb | 22601 | 0.7436 | 0.7486 | 0.18726 | 0.56213 | 0.00403 | 0.01134 |
| wf_oos_all | ticket | cat | 22601 | 0.7436 | 0.7268 | 0.19044 | 0.56869 | 0.00720 | 0.01790 |
| wf_oos_all | ticket | nn | 22601 | 0.7436 | 0.7359 | 0.18917 | 0.56592 | 0.00594 | 0.01513 |
| wf_oos_all | ticket | ensemble | 22601 | 0.7436 | 0.7371 | 0.18674 | 0.55951 | 0.00351 | 0.00872 |
| wf_oos_all | snapshot | indep_prod_ask | 28802 | 0.2463 | 0.2662 | 0.17379 | 0.53045 | 0.00000 | 0.00000 |
| wf_oos_all | snapshot | gauss_hist | 28802 | 0.2463 | 0.2632 | 0.17111 | 0.52197 | -0.00269 | -0.00848 |
| wf_oos_all | snapshot | t_hist | 28802 | 0.2463 | 0.2652 | 0.17115 | 0.52221 | -0.00264 | -0.00823 |
| wf_oos_all | snapshot | xgb | 28802 | 0.2463 | 0.2505 | 0.17126 | 0.51982 | -0.00254 | -0.01063 |
| wf_oos_all | snapshot | cat | 28802 | 0.2463 | 0.2350 | 0.17267 | 0.52725 | -0.00113 | -0.00319 |
| wf_oos_all | snapshot | nn | 28802 | 0.2463 | 0.2724 | 0.17671 | 0.53126 | 0.00292 | 0.00082 |
| wf_oos_all | snapshot | ensemble | 28802 | 0.2463 | 0.2526 | 0.17079 | 0.51831 | -0.00300 | -0.01214 |
| wf_oos_pre_forward | all | indep_prod_ask | 32236 | 0.4094 | 0.4324 | 0.17850 | 0.54159 | 0.00000 | 0.00000 |
| wf_oos_pre_forward | all | gauss_hist | 32236 | 0.4094 | 0.4307 | 0.17651 | 0.53526 | -0.00199 | -0.00633 |
| wf_oos_pre_forward | all | t_hist | 32236 | 0.4094 | 0.4352 | 0.17676 | 0.53623 | -0.00174 | -0.00536 |
| wf_oos_pre_forward | all | xgb | 32236 | 0.4094 | 0.4243 | 0.17854 | 0.53936 | 0.00003 | -0.00222 |
| wf_oos_pre_forward | all | cat | 32236 | 0.4094 | 0.4096 | 0.17997 | 0.54619 | 0.00146 | 0.00460 |
| wf_oos_pre_forward | all | nn | 32236 | 0.4094 | 0.4477 | 0.18281 | 0.54889 | 0.00430 | 0.00730 |
| wf_oos_pre_forward | all | ensemble | 32236 | 0.4094 | 0.4272 | 0.17749 | 0.53600 | -0.00102 | -0.00559 |
| wf_oos_pre_forward | ticket | indep_prod_ask | 10796 | 0.7337 | 0.7627 | 0.18855 | 0.56495 | 0.00000 | 0.00000 |
| wf_oos_pre_forward | ticket | gauss_hist | 10796 | 0.7337 | 0.7634 | 0.18859 | 0.56509 | 0.00004 | 0.00014 |
| wf_oos_pre_forward | ticket | t_hist | 10796 | 0.7337 | 0.7732 | 0.18926 | 0.56747 | 0.00072 | 0.00252 |
| wf_oos_pre_forward | ticket | xgb | 10796 | 0.7337 | 0.7662 | 0.19349 | 0.57949 | 0.00494 | 0.01454 |
| wf_oos_pre_forward | ticket | cat | 10796 | 0.7337 | 0.7634 | 0.19465 | 0.58171 | 0.00610 | 0.01676 |
| wf_oos_pre_forward | ticket | nn | 10796 | 0.7337 | 0.7751 | 0.19259 | 0.57983 | 0.00404 | 0.01488 |
| wf_oos_pre_forward | ticket | ensemble | 10796 | 0.7337 | 0.7682 | 0.19189 | 0.57415 | 0.00334 | 0.00920 |
| wf_oos_pre_forward | snapshot | indep_prod_ask | 21570 | 0.2490 | 0.2689 | 0.17365 | 0.53026 | 0.00000 | 0.00000 |
| wf_oos_pre_forward | snapshot | gauss_hist | 21570 | 0.2490 | 0.2659 | 0.17065 | 0.52073 | -0.00300 | -0.00953 |
| wf_oos_pre_forward | snapshot | t_hist | 21570 | 0.2490 | 0.2678 | 0.17070 | 0.52100 | -0.00296 | -0.00927 |
| wf_oos_pre_forward | snapshot | xgb | 21570 | 0.2490 | 0.2551 | 0.17125 | 0.51975 | -0.00240 | -0.01051 |
| wf_oos_pre_forward | snapshot | cat | 21570 | 0.2490 | 0.2345 | 0.17283 | 0.52892 | -0.00082 | -0.00134 |
| wf_oos_pre_forward | snapshot | nn | 21570 | 0.2490 | 0.2856 | 0.17805 | 0.53375 | 0.00440 | 0.00349 |
| wf_oos_pre_forward | snapshot | ensemble | 21570 | 0.2490 | 0.2584 | 0.17047 | 0.51738 | -0.00318 | -0.01289 |
| forward | all | indep_prod_ask | 19022 | 0.5569 | 0.5859 | 0.17679 | 0.53523 | 0.00000 | 0.00000 |
| forward | all | gauss_hist | 19022 | 0.5569 | 0.5850 | 0.17614 | 0.53325 | -0.00065 | -0.00198 |
| forward | all | t_hist | 19022 | 0.5569 | 0.5916 | 0.17661 | 0.53482 | -0.00018 | -0.00040 |
| forward | all | xgb | 19022 | 0.5569 | 0.5441 | 0.17766 | 0.53628 | 0.00086 | 0.00105 |
| forward | all | cat | 19022 | 0.5569 | 0.5198 | 0.18108 | 0.54363 | 0.00429 | 0.00840 |
| forward | all | nn | 19022 | 0.5569 | 0.5226 | 0.18094 | 0.54196 | 0.00415 | 0.00673 |
| forward | all | ensemble | 19022 | 0.5569 | 0.5288 | 0.17810 | 0.53657 | 0.00131 | 0.00134 |
| forward | ticket | indep_prod_ask | 11805 | 0.7526 | 0.7867 | 0.17838 | 0.53784 | 0.00000 | 0.00000 |
| forward | ticket | gauss_hist | 11805 | 0.7526 | 0.7871 | 0.17841 | 0.53791 | 0.00002 | 0.00007 |
| forward | ticket | t_hist | 11805 | 0.7526 | 0.7966 | 0.17913 | 0.54034 | 0.00075 | 0.00250 |
| forward | ticket | xgb | 11805 | 0.7526 | 0.7325 | 0.18157 | 0.54626 | 0.00319 | 0.00841 |
| forward | ticket | cat | 11805 | 0.7526 | 0.6933 | 0.18658 | 0.55678 | 0.00820 | 0.01894 |
| forward | ticket | nn | 11805 | 0.7526 | 0.7001 | 0.18605 | 0.55319 | 0.00766 | 0.01535 |
| forward | ticket | ensemble | 11805 | 0.7526 | 0.7087 | 0.18204 | 0.54612 | 0.00366 | 0.00829 |
| forward | snapshot | indep_prod_ask | 7232 | 0.2380 | 0.2583 | 0.17422 | 0.53099 | 0.00000 | 0.00000 |
| forward | snapshot | gauss_hist | 7232 | 0.2380 | 0.2555 | 0.17246 | 0.52566 | -0.00176 | -0.00533 |
| forward | snapshot | t_hist | 7232 | 0.2380 | 0.2573 | 0.17252 | 0.52584 | -0.00170 | -0.00515 |
| forward | snapshot | xgb | 7232 | 0.2380 | 0.2368 | 0.17127 | 0.52001 | -0.00294 | -0.01098 |
| forward | snapshot | cat | 7232 | 0.2380 | 0.2367 | 0.17216 | 0.52227 | -0.00205 | -0.00872 |
| forward | snapshot | nn | 7232 | 0.2380 | 0.2330 | 0.17270 | 0.52383 | -0.00152 | -0.00716 |
| forward | snapshot | ensemble | 7232 | 0.2380 | 0.2355 | 0.17173 | 0.52108 | -0.00248 | -0.00991 |

## Stage B — strategies

Constructed pairs are priced at APPROX_PROD_ASKS and stressed at +5/+10/+15% and the empirical combo tax, all plus fee 0.07*P*(1-P). They cannot be promoted. Real combos use REAL_COMBO_ASK (all-in cost incl. recorded fees).

| strategy | pricing | status | n all | wins | EV all | n fwd | fwd wins | fwd losses | fwd EV | fwd min clustered t | WF min clustered t | bonf p | BH q | EV +10% tax fwd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S01_2leg_all_rho15 | APPROX_PROD_ASKS | REJECT | 3010 | 892 | 0.0372 | 735 | 206 | 529 | 0.0197 | 1.32 | 2.74 | 1.0000 | 0.9996 | -0.0059 |
| S02_2leg_all_rho25 | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 952 | 320 | 0.0783 | 259 | 76 | 183 | 0.0324 | 1.00 | 3.67 | 1.0000 | 0.9996 | 0.0068 |
| S03_2leg_all_rho35 | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 402 | 168 | 0.1593 | 38 | 17 | 21 | 0.1835 | 4.04 | 7.65 | 0.4407 | 0.1007 | 0.1576 |
| S04_2leg_prop_team_rho15 | APPROX_PROD_ASKS | REJECT | 2058 | 572 | 0.0181 | 476 | 130 | 346 | 0.0128 | 0.75 | 1.08 | 1.0000 | 0.9996 | -0.0127 |
| S05_2leg_prop_team_rho25 | APPROX_PROD_ASKS | REJECT | 0 |  |  | 0 |  |  |  |  |  |  |  |  |
| S06_2leg_prop_own_team_rho15 | APPROX_PROD_ASKS | REJECT | 423 | 107 | -0.0061 | 107 | 17 | 90 | -0.0991 | -9.15 | 0.66 | 1.0000 | 0.9996 | -0.1245 |
| S07_2leg_prop_total_rho15 | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 1223 | 363 | 0.0366 | 273 | 89 | 184 | 0.0650 | 2.59 | 1.40 | 1.0000 | 0.7718 | 0.0394 |
| S08_2leg_teammate_rho15 | APPROX_PROD_ASKS | REJECT | 0 |  |  | 0 |  |  |  |  |  |  |  |  |
| S09_2leg_teammate_rho25 | APPROX_PROD_ASKS | REJECT | 0 |  |  | 0 |  |  |  |  |  |  |  |  |
| S10_2leg_opponent_rho15 | APPROX_PROD_ASKS | REJECT | 0 |  |  | 0 |  |  |  |  |  |  |  |  |
| S11_2leg_team_team_rho15 | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 402 | 168 | 0.1593 | 38 | 17 | 21 | 0.1835 | 4.04 | 7.65 | 0.4407 | 0.1007 | 0.1576 |
| S12_2leg_team_team_rho25 | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 402 | 168 | 0.1593 | 38 | 17 | 21 | 0.1835 | 4.04 | 7.65 | 0.4407 | 0.1007 | 0.1576 |
| S13_2leg_nba_rho15 | APPROX_PROD_ASKS | REJECT | 736 | 230 | 0.0536 | 232 | 64 | 168 | 0.0151 | 0.50 | 2.17 | 1.0000 | 0.9996 | -0.0105 |
| S14_2leg_nba_rho25 | APPROX_PROD_ASKS | REJECT | 736 | 230 | 0.0536 | 232 | 64 | 168 | 0.0151 | 0.50 | 2.17 | 1.0000 | 0.9996 | -0.0105 |
| S15_2leg_nhl_rho15 | APPROX_PROD_ASKS | REJECT | 2274 | 662 | 0.0319 | 503 | 142 | 361 | 0.0218 | 1.28 | 1.98 | 1.0000 | 0.9996 | -0.0037 |
| S16_2leg_nfl_rho15 | APPROX_PROD_ASKS | REJECT | 0 |  |  | 0 |  |  |  |  |  |  |  |  |
| S17_2leg_ncaaf_rho15 | APPROX_PROD_ASKS | REJECT | 0 |  |  | 0 |  |  |  |  |  |  |  |  |
| S18_2leg_model_edge2c | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 6412 | 1745 | 0.0036 | 1051 | 321 | 730 | 0.0378 | 2.24 | -0.35 | 1.0000 | 0.9996 | 0.0115 |
| S19_2leg_model_edge5c | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 2577 | 785 | 0.0291 | 285 | 93 | 192 | 0.0560 | 1.92 | 0.98 | 1.0000 | 0.8620 | 0.0295 |
| S20_2leg_gauss_edge3c | APPROX_PROD_ASKS | REJECT | 2996 | 889 | 0.0374 | 734 | 205 | 529 | 0.0187 | 1.23 | 2.75 | 1.0000 | 0.9996 | -0.0069 |
| S21_2leg_snapshot_rho15 | APPROX_PROD_ASKS | REJECT | 3000 | 887 | 0.0373 | 732 | 204 | 528 | 0.0191 | 1.29 | 2.76 | 1.0000 | 0.9996 | -0.0064 |
| S22_2leg_ticket_rho15 | APPROX_PROD_ASKS | REJECT | 10 | 5 | 0.0011 | 3 | 2 | 1 | 0.1728 | 0.53 | -0.55 | 1.0000 | 0.9996 | 0.1252 |
| S23_3leg_all_rho15 | APPROX_PROD_ASKS | REJECT | 498 | 109 | 0.0974 | 161 | 17 | 144 | -0.0162 | -0.69 | 2.27 | 1.0000 | 0.9996 | -0.0283 |
| S24_3leg_all_rho25 | APPROX_PROD_ASKS | REJECT | 496 | 109 | 0.0986 | 161 | 17 | 144 | -0.0162 | -0.69 | 2.29 | 1.0000 | 0.9996 | -0.0283 |
| S25_3leg_prop_team_rho15 | APPROX_PROD_ASKS | REJECT | 2 | 0 | -0.1802 | 0 | 0 | 0 |  |  |  |  |  |  |
| S26_3leg_nba_rho15 | APPROX_PROD_ASKS | REJECT | 424 | 85 | 0.0794 | 157 | 15 | 142 | -0.0257 | -1.17 | 1.77 | 1.0000 | 0.9996 | -0.0377 |
| S27_3leg_nhl_rho15 | APPROX_PROD_ASKS | REJECT | 74 | 24 | 0.2006 | 4 | 2 | 2 | 0.3536 |  | 3.25 |  |  | 0.3392 |
| S28_3leg_model_edge3c | APPROX_PROD_ASKS | PAPER_LEAD_APPROX_ONLY | 332 | 97 | 0.1634 | 41 | 7 | 34 | 0.0384 | 0.40 | 4.36 | 1.0000 | 0.9996 | 0.0253 |
| R29_real_combo_2_3leg_same_game | REAL_COMBO_ASK | REJECT | 4 | 1 | -0.0857 | 0 | 0 | 0 |  |  | -1.32 |  |  |  |
| R30_real_combo_sg_positive_rho | REAL_COMBO_ASK | REJECT | 79 | 1 | -0.0216 | 30 | 0 | 30 | -0.0053 | -9.26 | -2.05 | 1.0000 | 0.9996 |  |
| R31_real_combo_avoid_negative | REAL_COMBO_ASK | REJECT | 236 | 5 | -0.0400 | 19 | 0 | 19 | -0.1024 | -1.97 | -3.52 | 1.0000 | 0.9996 |  |
| R32_real_combo_sg_share_low_tax | REAL_COMBO_ASK | REJECT | 13 | 0 | -0.0378 | 2 | 0 | 2 | -0.1038 |  | -3.02 |  |  |  |
| R33_real_combo_no_protected_sg | REAL_COMBO_ASK | REJECT | 242 | 6 | -0.0270 | 5 | 0 | 5 | -0.0527 | -1.37 | -2.81 | 1.0000 | 0.9996 |  |
| R34_real_combo_all_baseline | REAL_COMBO_ASK | REJECT | 314 | 6 | -0.0349 | 47 | 0 | 47 | -0.0446 | -1.66 | -3.80 | 1.0000 | 0.9996 |  |
| R35_real_combo_short_le6 | REAL_COMBO_ASK | REJECT | 14 | 3 | -0.1382 | 0 | 0 | 0 |  |  | -1.29 |  |  |  |

## Stage C — GPU correlated Monte Carlo

```
{
 "requested_trials": 6000000,
 "pairs_all_midrange": {
  "label": "same_game_2leg_midrange",
  "n_pairs": 26934,
  "trials_per_pair": 200,
  "mc_mean_joint": 0.245831,
  "mean_prod_ask": 0.252159,
  "realized_joint": 0.233757,
  "mc_ev_after_fee_tax10": -0.045384,
  "realized_ev_after_fee_tax10": -0.057458,
  "realized_clustered_t_min": -18.237531,
  "boot_date_ci90": [
   -0.062637,
   -0.052187
  ],
  "max_drawdown_units": 1551.976318
 },
 "pairs_positive_rho25": {
  "label": "same_game_2leg_midrange_rho>=0.25",
  "n_pairs": 952,
  "trials_per_pair": 3151,
  "mc_mean_joint": 0.348421,
  "mean_prod_ask": 0.245168,
  "realized_joint": 0.336134,
  "mc_ev_after_fee_tax10": 0.065325,
  "realized_ev_after_fee_tax10": 0.053039,
  "realized_clustered_t_min": 2.213318,
  "boot_date_ci90": [
   0.01495,
   0.092187
  ],
  "max_drawdown_units": 7.855648
 },
 "triples_midrange": {
  "label": "same_game_3leg_midrange",
  "n_triples": 104432,
  "trials_per_triple": 200,
  "mc_mean_joint": 0.127643,
  "mean_prod_ask": 0.1241,
  "realized_joint": 0.09905,
  "realized_ev_after_fee_tax10": -0.04566,
  "realized_clustered_t_min": -18.770471
 },
 "real_combos": {
  "n_combos": 318,
  "trials_per_combo": 4716,
  "mc_joint_indep": 0.007302,
  "mc_joint_same_game_corr": 0.007302,
  "realized_joint": 0.022013,
  "mean_prod_leg_asks": 0.043583,
  "mean_combo_ask": 0.050887,
  "wins": 7,
  "realized_ev_per_dollar_at_combo_ask": -0.03122,
  "clustered_t_by_placed_date": -4.351146
 },
 "trials_completed": 124771952,
 "device": "cuda"
}
```

## Gate

{"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": true, "real_tradable_asks_only": true, "no_promotion_on_approx_prod_asks": true, "ncaab_never_promote": true}


Promoted: 0; paper leads: 8; rejected: 27.


## Notes

- Real leg asks = recorded side_ask / fill_price / legs_all ask on real Kalshi combo legs; snapshot asks = recorded pregame Kalshi snapshot asks. fs_parlay_legs used for outcomes only (historical correlation), never as prices.
- Constructed same-game pairs/triples are priced at product of leg asks (APPROX_PROD_ASKS) and cannot be promoted.
- Real combo ask = 1 / fill_price_or_mult (gross payout multiple); all-in = (stake+fees)/stake/multiple.
- Leg outcomes graded from NBA/NHL scores and box scores where mappable, otherwise from recorded graded results; DNP/void legs excluded.
- Walk-forward: expanding window by date blocks; rho from historical box scores strictly before the block start; supervised models trained on earlier graded Kalshi pairs only.
- No LightGBM. Research/paper only; no bets placed.

Runtime 257s.
