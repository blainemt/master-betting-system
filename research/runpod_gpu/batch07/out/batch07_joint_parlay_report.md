# Runpod GPU Batch 07 — Joint Parlay Hit Probability & Lower-Tail Correlation Model (batch07_v1)

Generated 2026-12-27 08:07:29 PT. Research / paper only. Safe exported inputs only. Core 6 sports (NCAAB shadow-only).

- Script SHA-256: `61557e5da4e8cb31c55f95b899eee92f1356bd108fed37676446bd037183d776`
- Device: NVIDIA RTX 2000 Ada Generation | torch 2.8.0+cu128 | device cuda
- Holdout rule: all inputs filtered to event date < 2026-12-27; observed input date range 2026-09-23 .. 2026-12-26

## Inputs

| file | bytes | mtime | sha256 |
|---|---|---|---|
| kalshi_combo_tickets.parquet | 29991 | 2026-12-27 07:53:57 | b47c75ec3c4d37a8 |
| kalshi_combo_legs.parquet | 270518 | 2026-12-27 07:53:57 | 26113706e1d51c67 |
| kalshi_mult_rows.parquet | 41923 | 2026-12-27 07:53:58 | dd924a8b2e2f7dd3 |
| legs_all.jsonl | 9984710 | 2026-12-27 07:54:00 | 8c33520849c097e2 |
| real_ticket_legs_export.csv | 3576602 | 2026-12-27 07:54:02 | 29c02b2aa1c9212f |
| fs_parlay_forward_legs.parquet | 633839 | 2026-12-27 07:53:56 | cdb255c882867f3f |
| fs_parlay_legs.parquet | missing | - | - |
| fs_nhl_dataset.parquet | missing | - | - |

## Input date audit

| source | rows before | rows after | min date | max date |
|---|---|---|---|---|
| kalshi_combo_legs | 17881 | 17841 | 2026-09-23 | 2026-12-26 |
| fs_parlay_forward_legs | 59814 | 59271 | 2026-10-28 | 2026-12-16 |
| optimizer_leg_pool | 67141 | 66219 | 2026-10-21 | 2026-12-26 |

## Headline: real graded Kalshi combos

- batch03_definition_full_real_ask: tickets 411, realized all-hit 0.0170, mean prod(ask) 0.0354, wins 7
- model_universe_graded_complete_full_real_ask: tickets 386, realized all-hit 0.0181, mean prod(ask) 0.0365, wins 7

## Stage 1 — leg marginal models (walk-forward OOS)

Chosen calibrated marginal for joint models: **torch_leg**

| model | sport | n | hit | mean pred | mean ask | brier | brier ask | Δ brier | ask−hit gap |
|---|---|---|---|---|---|---|---|---|---|
| ask | ALL | 12355 | 0.8517 | 0.8669 | 0.8669 | 0.11919 | 0.11919 | 0.00000 | 0.0152 |
| ask | NBA | 7094 | 0.8599 | 0.8790 | 0.8790 | 0.11358 | 0.11358 | 0.00000 | 0.0191 |
| ask | NFL | 1213 | 0.7997 | 0.8197 | 0.8197 | 0.14893 | 0.14893 | 0.00000 | 0.0201 |
| ask | NHL | 2781 | 0.8583 | 0.8574 | 0.8574 | 0.11604 | 0.11604 | 0.00000 | -0.0009 |
| ask | NCAAB | 1235 | 0.8397 | 0.8642 | 0.8642 | 0.13014 | 0.13014 | 0.00000 | 0.0245 |
| ask | NCAAF | 32 | 0.9062 | 0.8991 | 0.8991 | 0.08532 | 0.08532 | 0.00000 | -0.0072 |
| cal_bin | ALL | 12355 | 0.8517 | 0.8704 | 0.8669 | 0.12026 | 0.11919 | -0.00107 | 0.0152 |
| cal_bin | NBA | 7094 | 0.8599 | 0.8862 | 0.8790 | 0.11477 | 0.11358 | -0.00119 | 0.0191 |
| cal_bin | NFL | 1213 | 0.7997 | 0.8088 | 0.8197 | 0.14960 | 0.14893 | -0.00067 | 0.0201 |
| cal_bin | NHL | 2781 | 0.8583 | 0.8590 | 0.8574 | 0.11709 | 0.11604 | -0.00105 | -0.0009 |
| cal_bin | NCAAB | 1235 | 0.8397 | 0.8652 | 0.8642 | 0.13097 | 0.13014 | -0.00083 | 0.0245 |
| cal_bin | NCAAF | 32 | 0.9062 | 0.9014 | 0.8991 | 0.08660 | 0.08532 | -0.00128 | -0.0072 |
| xgb_cuda | ALL | 12355 | 0.8517 | 0.8576 | 0.8669 | 0.12540 | 0.11919 | -0.00621 | 0.0152 |
| xgb_cuda | NBA | 7094 | 0.8599 | 0.8815 | 0.8790 | 0.11770 | 0.11358 | -0.00412 | 0.0191 |
| xgb_cuda | NFL | 1213 | 0.7997 | 0.7439 | 0.8197 | 0.16025 | 0.14893 | -0.01132 | 0.0201 |
| xgb_cuda | NHL | 2781 | 0.8583 | 0.8394 | 0.8574 | 0.12673 | 0.11604 | -0.01069 | -0.0009 |
| xgb_cuda | NCAAB | 1235 | 0.8397 | 0.8718 | 0.8642 | 0.13352 | 0.13014 | -0.00338 | 0.0245 |
| xgb_cuda | NCAAF | 32 | 0.9062 | 0.9097 | 0.8991 | 0.08165 | 0.08532 | 0.00367 | -0.0072 |
| cat_gpu | ALL | 12355 | 0.8517 | 0.8557 | 0.8669 | 0.12376 | 0.11919 | -0.00457 | 0.0152 |
| cat_gpu | NBA | 7094 | 0.8599 | 0.8774 | 0.8790 | 0.11748 | 0.11358 | -0.00390 | 0.0191 |
| cat_gpu | NFL | 1213 | 0.7997 | 0.7590 | 0.8197 | 0.15927 | 0.14893 | -0.01034 | 0.0201 |
| cat_gpu | NHL | 2781 | 0.8583 | 0.8470 | 0.8574 | 0.11875 | 0.11604 | -0.00271 | -0.0009 |
| cat_gpu | NCAAB | 1235 | 0.8397 | 0.8501 | 0.8642 | 0.13554 | 0.13014 | -0.00540 | 0.0245 |
| cat_gpu | NCAAF | 32 | 0.9062 | 0.6609 | 0.8991 | 0.14934 | 0.08532 | -0.06403 | -0.0072 |
| torch_leg | ALL | 12355 | 0.8517 | 0.8497 | 0.8669 | 0.11934 | 0.11919 | -0.00015 | 0.0152 |
| torch_leg | NBA | 7094 | 0.8599 | 0.8541 | 0.8790 | 0.11466 | 0.11358 | -0.00108 | 0.0191 |
| torch_leg | NFL | 1213 | 0.7997 | 0.7925 | 0.8197 | 0.14385 | 0.14893 | 0.00507 | 0.0201 |
| torch_leg | NHL | 2781 | 0.8583 | 0.8552 | 0.8574 | 0.11611 | 0.11604 | -0.00007 | -0.0009 |
| torch_leg | NCAAB | 1235 | 0.8397 | 0.8669 | 0.8642 | 0.13028 | 0.13014 | -0.00014 | 0.0245 |
| torch_leg | NCAAF | 32 | 0.9062 | 0.8913 | 0.8991 | 0.08537 | 0.08532 | -0.00006 | -0.0072 |

## Stage 2 — ticket joint models (walk-forward OOS)

| segment | model | tickets | wins | realized | mean pred | pred−real | brier | logloss | Δ brier vs prod(ask) | Δ logloss |
|---|---|---|---|---|---|---|---|---|---|---|
| wf_oos_all | prod_ask | 304 | 4 | 0.0132 | 0.0332 | 0.0200 | 0.01563 | 0.0524 | -0.00000 | 0.0000 |
| wf_oos_all | prod_cal | 304 | 4 | 0.0132 | 0.0319 | 0.0188 | 0.01547 | 0.0513 | 0.00016 | 0.0011 |
| wf_oos_all | prod_cal_bin | 304 | 4 | 0.0132 | 0.0406 | 0.0274 | 0.01726 | 0.0605 | -0.00163 | -0.0081 |
| wf_oos_all | prod_xgb_cuda | 304 | 4 | 0.0132 | 0.0431 | 0.0299 | 0.01707 | 0.0601 | -0.00145 | -0.0077 |
| wf_oos_all | prod_cat_gpu | 304 | 4 | 0.0132 | 0.0426 | 0.0295 | 0.01768 | 0.0640 | -0.00205 | -0.0115 |
| wf_oos_all | prod_torch_leg | 304 | 4 | 0.0132 | 0.0319 | 0.0188 | 0.01547 | 0.0513 | 0.00016 | 0.0011 |
| wf_oos_all | gauss_ask | 304 | 4 | 0.0132 | 0.0340 | 0.0208 | 0.01568 | 0.0532 | -0.00005 | -0.0008 |
| wf_oos_all | gauss_cal | 304 | 4 | 0.0132 | 0.0327 | 0.0196 | 0.01555 | 0.0521 | 0.00008 | 0.0003 |
| wf_oos_all | gauss_same_game_only | 304 | 4 | 0.0132 | 0.0325 | 0.0194 | 0.01555 | 0.0519 | 0.00008 | 0.0005 |
| wf_oos_all | gauss_cross_game_only | 304 | 4 | 0.0132 | 0.0321 | 0.0189 | 0.01543 | 0.0514 | 0.00020 | 0.0011 |
| wf_oos_all | t_df2.5 | 304 | 4 | 0.0132 | 0.1193 | 0.1062 | 0.03325 | 0.1444 | -0.01763 | -0.0920 |
| wf_oos_all | t_df3.0 | 304 | 4 | 0.0132 | 0.1035 | 0.0904 | 0.02834 | 0.1258 | -0.01271 | -0.0733 |
| wf_oos_all | t_df5.0 | 304 | 4 | 0.0132 | 0.0723 | 0.0592 | 0.02073 | 0.0911 | -0.00510 | -0.0386 |
| wf_oos_all | t_df8.0 | 304 | 4 | 0.0132 | 0.0558 | 0.0426 | 0.01788 | 0.0738 | -0.00225 | -0.0213 |
| wf_oos_all | t_df15.0 | 304 | 4 | 0.0132 | 0.0440 | 0.0309 | 0.01641 | 0.0622 | -0.00078 | -0.0097 |
| wf_oos_all | clayton_pairs | 304 | 4 | 0.0132 | 0.0362 | 0.0230 | 0.01550 | 0.0543 | 0.00013 | -0.0019 |
| wf_oos_all | clayton_mle | 304 | 4 | 0.0132 | 0.0322 | 0.0190 | 0.01547 | 0.0516 | 0.00015 | 0.0009 |
| wf_oos_all | factor_shock | 304 | 4 | 0.0132 | 0.0336 | 0.0205 | 0.01551 | 0.0526 | 0.00011 | -0.0002 |
| wf_oos_all | neural_joint | 304 | 4 | 0.0132 | 0.0137 | 0.0005 | 0.01907 | 0.1231 | -0.00344 | -0.0707 |
| wf_oos_all | xgb_joint | 304 | 4 | 0.0132 | 0.0231 | 0.0099 | 0.01450 | 0.0455 | 0.00113 | 0.0069 |
| wf_oos_pre_forward | prod_ask | 141 | 3 | 0.0213 | 0.0423 | 0.0211 | 0.02539 | 0.0751 | -0.00000 | 0.0000 |
| wf_oos_pre_forward | prod_cal | 141 | 3 | 0.0213 | 0.0433 | 0.0220 | 0.02594 | 0.0772 | -0.00055 | -0.0021 |
| wf_oos_pre_forward | prod_cal_bin | 141 | 3 | 0.0213 | 0.0533 | 0.0320 | 0.02839 | 0.0878 | -0.00300 | -0.0127 |
| wf_oos_pre_forward | prod_xgb_cuda | 141 | 3 | 0.0213 | 0.0551 | 0.0339 | 0.02794 | 0.0842 | -0.00254 | -0.0091 |
| wf_oos_pre_forward | prod_cat_gpu | 141 | 3 | 0.0213 | 0.0577 | 0.0364 | 0.02814 | 0.0910 | -0.00274 | -0.0159 |
| wf_oos_pre_forward | prod_torch_leg | 141 | 3 | 0.0213 | 0.0433 | 0.0220 | 0.02594 | 0.0772 | -0.00055 | -0.0021 |
| wf_oos_pre_forward | gauss_ask | 141 | 3 | 0.0213 | 0.0433 | 0.0221 | 0.02543 | 0.0760 | -0.00003 | -0.0009 |
| wf_oos_pre_forward | gauss_cal | 141 | 3 | 0.0213 | 0.0444 | 0.0231 | 0.02607 | 0.0784 | -0.00068 | -0.0032 |
| wf_oos_pre_forward | gauss_same_game_only | 141 | 3 | 0.0213 | 0.0439 | 0.0226 | 0.02598 | 0.0777 | -0.00059 | -0.0026 |
| wf_oos_pre_forward | gauss_cross_game_only | 141 | 3 | 0.0213 | 0.0440 | 0.0227 | 0.02590 | 0.0776 | -0.00051 | -0.0025 |
| wf_oos_pre_forward | t_df2.5 | 141 | 3 | 0.0213 | 0.1199 | 0.0986 | 0.03857 | 0.1521 | -0.01318 | -0.0770 |
| wf_oos_pre_forward | t_df3.0 | 141 | 3 | 0.0213 | 0.1062 | 0.0849 | 0.03486 | 0.1367 | -0.00947 | -0.0616 |
| wf_oos_pre_forward | t_df5.0 | 141 | 3 | 0.0213 | 0.0793 | 0.0580 | 0.02923 | 0.1082 | -0.00383 | -0.0331 |
| wf_oos_pre_forward | t_df8.0 | 141 | 3 | 0.0213 | 0.0652 | 0.0440 | 0.02726 | 0.0946 | -0.00186 | -0.0195 |
| wf_oos_pre_forward | t_df15.0 | 141 | 3 | 0.0213 | 0.0548 | 0.0335 | 0.02629 | 0.0855 | -0.00090 | -0.0104 |
| wf_oos_pre_forward | clayton_pairs | 141 | 3 | 0.0213 | 0.0485 | 0.0273 | 0.02556 | 0.0796 | -0.00017 | -0.0045 |
| wf_oos_pre_forward | clayton_mle | 141 | 3 | 0.0213 | 0.0435 | 0.0223 | 0.02591 | 0.0774 | -0.00052 | -0.0022 |
| wf_oos_pre_forward | factor_shock | 141 | 3 | 0.0213 | 0.0458 | 0.0246 | 0.02590 | 0.0788 | -0.00050 | -0.0037 |
| wf_oos_pre_forward | neural_joint | 141 | 3 | 0.0213 | 0.0269 | 0.0057 | 0.03812 | 0.2579 | -0.01273 | -0.1828 |
| wf_oos_pre_forward | xgb_joint | 141 | 3 | 0.0213 | 0.0367 | 0.0154 | 0.02489 | 0.0733 | 0.00050 | 0.0018 |
| forward | prod_ask | 163 | 1 | 0.0061 | 0.0253 | 0.0191 | 0.00718 | 0.0328 | 0.00000 | 0.0000 |
| forward | prod_cal | 163 | 1 | 0.0061 | 0.0221 | 0.0160 | 0.00641 | 0.0290 | 0.00077 | 0.0039 |
| forward | prod_cal_bin | 163 | 1 | 0.0061 | 0.0296 | 0.0235 | 0.00763 | 0.0369 | -0.00044 | -0.0040 |
| forward | prod_xgb_cuda | 163 | 1 | 0.0061 | 0.0326 | 0.0265 | 0.00768 | 0.0393 | -0.00050 | -0.0064 |
| forward | prod_cat_gpu | 163 | 1 | 0.0061 | 0.0296 | 0.0235 | 0.00864 | 0.0406 | -0.00146 | -0.0077 |
| forward | prod_torch_leg | 163 | 1 | 0.0061 | 0.0221 | 0.0160 | 0.00641 | 0.0290 | 0.00077 | 0.0039 |
| forward | gauss_ask | 163 | 1 | 0.0061 | 0.0259 | 0.0198 | 0.00725 | 0.0335 | -0.00007 | -0.0007 |
| forward | gauss_cal | 163 | 1 | 0.0061 | 0.0227 | 0.0165 | 0.00645 | 0.0295 | 0.00073 | 0.0034 |
| forward | gauss_same_game_only | 163 | 1 | 0.0061 | 0.0227 | 0.0166 | 0.00652 | 0.0296 | 0.00066 | 0.0032 |
| forward | gauss_cross_game_only | 163 | 1 | 0.0061 | 0.0218 | 0.0157 | 0.00638 | 0.0287 | 0.00080 | 0.0041 |
| forward | t_df2.5 | 163 | 1 | 0.0061 | 0.1189 | 0.1127 | 0.02865 | 0.1378 | -0.02147 | -0.1049 |
| forward | t_df3.0 | 163 | 1 | 0.0061 | 0.1012 | 0.0951 | 0.02269 | 0.1164 | -0.01551 | -0.0835 |
| forward | t_df5.0 | 163 | 1 | 0.0061 | 0.0663 | 0.0602 | 0.01338 | 0.0762 | -0.00620 | -0.0434 |
| forward | t_df8.0 | 163 | 1 | 0.0061 | 0.0476 | 0.0415 | 0.00976 | 0.0557 | -0.00258 | -0.0229 |
| forward | t_df15.0 | 163 | 1 | 0.0061 | 0.0347 | 0.0286 | 0.00787 | 0.0420 | -0.00069 | -0.0092 |
| forward | clayton_pairs | 163 | 1 | 0.0061 | 0.0255 | 0.0194 | 0.00679 | 0.0325 | 0.00039 | 0.0003 |
| forward | clayton_mle | 163 | 1 | 0.0061 | 0.0224 | 0.0163 | 0.00644 | 0.0293 | 0.00074 | 0.0035 |
| forward | factor_shock | 163 | 1 | 0.0061 | 0.0230 | 0.0169 | 0.00653 | 0.0300 | 0.00065 | 0.0029 |
| forward | neural_joint | 163 | 1 | 0.0061 | 0.0021 | -0.0040 | 0.00259 | 0.0064 | 0.00459 | 0.0264 |
| forward | xgb_joint | 163 | 1 | 0.0061 | 0.0113 | 0.0051 | 0.00551 | 0.0215 | 0.00167 | 0.0113 |

Folds:

- fold 0: test 2026-11-15..2026-11-25, train tickets 82 (max last date 2026-11-14), test tickets 42, wins 2
- fold 1: test 2026-11-26..2026-12-01, train tickets 124 (max last date 2026-11-25), test tickets 45, wins 1
- fold 2: test 2026-12-02..2026-12-09, train tickets 169 (max last date 2026-12-01), test tickets 71, wins 0
- fold 3: test 2026-12-10..2026-12-17, train tickets 240 (max last date 2026-12-09), test tickets 62, wins 1
- fold 4: test 2026-12-18..2026-12-25, train tickets 301 (max last date 2026-12-17), test tickets 84, wins 0

Dependence estimates (last fold, training tickets only):

| pair type | pairs | residual corr (cal) | co-bust lift | both-hit ratio |
|---|---|---|---|---|
| same_team_props | 10211 | 0.0238 | 1.304 | 0.968 |
| same_game_other | 13972 | 0.0232 | 1.254 | 0.978 |
| cross_game_same_sport | 110784 | -0.0024 | 1.161 | 0.993 |
| cross_sport | 55871 | 0.0004 | 1.103 | 0.964 |

Factor loadings: {"slate": 0.019556014043323536, "sport": 0.0, "game": 0.15316386575229107}

Clayton theta (pairs) 0.009, ticket-MLE theta 0.001

## Stage 3 — gap decomposition

### wf_oos_all: 304 tickets, 4 wins

- mean prod(ask) 0.0332 → realized 0.0132; gap 0.0200
- a_marginal_miscalibration: 0.0013 (0.063 of gap)
- b_same_game_correlation_drag: -0.0006 (-0.030 of gap)
- c_cross_game_slate_shock_drag: -0.0002 (-0.011 of gap)
- d_residual_incl_lower_tail_and_model_error: 0.0196 (0.978 of gap)

| legs | tickets | wins | realized | prod ask | prod cal | SG-only | full gauss | factor | clayton | neural | (a) | (b) | (c) | (d) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| (0, 5] | 5 | 0 | 0.0000 | 0.2214 | 0.2233 | 0.2254 | 0.2248 | 0.2252 | 0.2231 | 0.1666 | -0.0019 | -0.0021 | 0.0005 | 0.2248 |
| (10, 15] | 23 | 0 | 0.0000 | 0.0479 | 0.0439 | 0.0443 | 0.0443 | 0.0451 | 0.0442 | 0.0001 | 0.0041 | -0.0004 | 0.0000 | 0.0443 |
| (15, 20] | 27 | 0 | 0.0000 | 0.0395 | 0.0392 | 0.0401 | 0.0404 | 0.0419 | 0.0398 | 0.0000 | 0.0003 | -0.0009 | -0.0003 | 0.0404 |
| (20, 30] | 54 | 2 | 0.0370 | 0.0243 | 0.0236 | 0.0242 | 0.0247 | 0.0265 | 0.0239 | 0.0122 | 0.0006 | -0.0006 | -0.0005 | -0.0123 |
| (30, 200] | 181 | 0 | 0.0000 | 0.0079 | 0.0066 | 0.0071 | 0.0073 | 0.0078 | 0.0069 | 0.0031 | 0.0013 | -0.0005 | -0.0002 | 0.0073 |
| (5, 10] | 14 | 2 | 0.1429 | 0.2906 | 0.2896 | 0.2907 | 0.2906 | 0.2914 | 0.2890 | 0.1500 | 0.0010 | -0.0011 | 0.0001 | 0.1477 |

### wf_oos_pre_forward: 141 tickets, 3 wins

- mean prod(ask) 0.0423 → realized 0.0213; gap 0.0211
- a_marginal_miscalibration: -0.0009 (-0.045 of gap)
- b_same_game_correlation_drag: -0.0006 (-0.029 of gap)
- c_cross_game_slate_shock_drag: -0.0005 (-0.025 of gap)
- d_residual_incl_lower_tail_and_model_error: 0.0231 (1.099 of gap)

| legs | tickets | wins | realized | prod ask | prod cal | SG-only | full gauss | factor | clayton | neural | (a) | (b) | (c) | (d) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| (0, 5] | 5 | 0 | 0.0000 | 0.2214 | 0.2233 | 0.2254 | 0.2248 | 0.2252 | 0.2231 | 0.1666 | -0.0019 | -0.0021 | 0.0005 | 0.2248 |
| (10, 15] | 15 | 0 | 0.0000 | 0.0260 | 0.0278 | 0.0277 | 0.0278 | 0.0288 | 0.0278 | 0.0001 | -0.0017 | 0.0001 | -0.0002 | 0.0278 |
| (15, 20] | 14 | 0 | 0.0000 | 0.0377 | 0.0396 | 0.0408 | 0.0417 | 0.0441 | 0.0402 | 0.0000 | -0.0019 | -0.0012 | -0.0010 | 0.0417 |
| (20, 30] | 37 | 2 | 0.0541 | 0.0306 | 0.0302 | 0.0310 | 0.0317 | 0.0341 | 0.0306 | 0.0178 | 0.0004 | -0.0008 | -0.0008 | -0.0223 |
| (30, 200] | 60 | 0 | 0.0000 | 0.0048 | 0.0052 | 0.0056 | 0.0062 | 0.0070 | 0.0055 | 0.0093 | -0.0004 | -0.0005 | -0.0006 | 0.0062 |
| (5, 10] | 10 | 1 | 0.1000 | 0.2521 | 0.2587 | 0.2593 | 0.2590 | 0.2604 | 0.2583 | 0.1749 | -0.0066 | -0.0006 | 0.0003 | 0.1590 |

### forward: 163 tickets, 1 wins

- mean prod(ask) 0.0253 → realized 0.0061; gap 0.0191
- a_marginal_miscalibration: 0.0032 (0.165 of gap)
- b_same_game_correlation_drag: -0.0006 (-0.031 of gap)
- c_cross_game_slate_shock_drag: 0.0001 (0.003 of gap)
- d_residual_incl_lower_tail_and_model_error: 0.0165 (0.863 of gap)

| legs | tickets | wins | realized | prod ask | prod cal | SG-only | full gauss | factor | clayton | neural | (a) | (b) | (c) | (d) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| (10, 15] | 8 | 0 | 0.0000 | 0.0890 | 0.0741 | 0.0755 | 0.0752 | 0.0758 | 0.0750 | 0.0000 | 0.0149 | -0.0014 | 0.0003 | 0.0752 |
| (15, 20] | 13 | 0 | 0.0000 | 0.0414 | 0.0388 | 0.0394 | 0.0390 | 0.0396 | 0.0394 | 0.0000 | 0.0026 | -0.0006 | 0.0004 | 0.0390 |
| (20, 30] | 17 | 0 | 0.0000 | 0.0104 | 0.0094 | 0.0095 | 0.0095 | 0.0099 | 0.0094 | 0.0000 | 0.0011 | -0.0002 | 0.0000 | 0.0095 |
| (30, 200] | 121 | 0 | 0.0000 | 0.0095 | 0.0073 | 0.0078 | 0.0078 | 0.0082 | 0.0076 | 0.0000 | 0.0022 | -0.0006 | 0.0000 | 0.0078 |
| (5, 10] | 4 | 1 | 0.2500 | 0.3867 | 0.3667 | 0.3691 | 0.3695 | 0.3689 | 0.3658 | 0.0875 | 0.0200 | -0.0024 | -0.0003 | 0.1195 |

## Stage 4 — real-Kalshi-price construction & filter optimizer

- CUDA MC trials simulated: 432000000 (target >= 6000000)
- rules evaluated: 1200; constructed tickets: 331495
- status counts: {"PROMOTE": 0, "SHADOW": 241, "REJECT": 959}
- pricing: P=prod(leg asks); fee=0.07*P*(1-P); cost=P+fee; net multiple=1/cost

| cfg | mix | max/game | leg cap | min ask | bust veto | tickets | wins | mean legs | payout net | realized hit | indep prod | EV all | WF EV | fwd n | fwd wins | fwd EV | fwd t | bonf p | BH q | MC EV gauss | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 470 | no_ncaab | 5 | 40 | 0.75 | 0.1 | 172 | 49 | 30.9 | 8.73 | 0.2849 | 0.2552 | 0.946 | 0.127 | 83 | 22 | 1.824 | 1.50 | 1.0000 | 0.8874 | -0.152 | SHADOW |
| 650 | nba_only | 3 | 40 | 0.75 | 0.1 | 122 | 47 | 22.7 | 5.64 | 0.3852 | 0.4227 | 0.640 | 0.071 | 58 | 16 | 1.267 | 0.96 | 1.0000 | 0.8874 | -0.171 | SHADOW |
| 949 | nba_nhl | 5 | 40 | 0.75 | 0.15 | 233 | 33 | 34.9 | 24.71 | 0.1416 | 0.1329 | 0.527 | 0.102 | 98 | 19 | 1.113 | 1.01 | 1.0000 | 0.8874 | -0.046 | SHADOW |
| 472 | no_ncaab | 5 | 40 | 0.8 | 0.15 | 234 | 32 | 35.5 | 24.90 | 0.1368 | 0.1319 | 0.581 | 0.205 | 98 | 19 | 1.103 | 0.84 | 1.0000 | 0.8874 | -0.004 | SHADOW |
| 1076 | nba_nfl | 2 | 40 | 0.85 | 0.1 | 125 | 67 | 18.3 | 3.02 | 0.5360 | 0.4786 | 0.416 | 0.028 | 55 | 29 | 0.909 | 1.69 | 1.0000 | 0.8874 | -0.146 | SHADOW |
| 708 | nba_only | 5 | 40 | 0.75 | None | 208 | 45 | 30.9 | 51.95 | 0.2163 | 0.2286 | 0.548 | 0.300 | 88 | 25 | 0.886 | 1.27 | 1.0000 | 0.8874 | -0.563 | SHADOW |
| 409 | no_ncaab | 3 | 40 | 0.75 | 0.15 | 234 | 44 | 29.9 | 19.47 | 0.1880 | 0.1871 | 0.818 | 0.777 | 98 | 26 | 0.876 | 1.22 | 1.0000 | 0.8874 | 0.004 | SHADOW |
| 1188 | nba_nfl | 5 | 40 | 0.75 | None | 211 | 42 | 31.6 | 54.45 | 0.1991 | 0.2272 | 0.486 | 0.226 | 89 | 25 | 0.842 | 1.08 | 1.0000 | 0.8874 | -0.542 | SHADOW |
| 889 | nba_nhl | 3 | 40 | 0.75 | 0.15 | 233 | 50 | 28.3 | 19.16 | 0.2146 | 0.2040 | 0.535 | 0.315 | 98 | 24 | 0.839 | 0.72 | 1.0000 | 0.8874 | -0.018 | SHADOW |
| 836 | nba_nhl | 2 | 40 | 0.85 | 0.1 | 166 | 81 | 17.9 | 3.81 | 0.4880 | 0.4305 | 0.624 | 0.412 | 83 | 35 | 0.835 | 1.20 | 1.0000 | 0.8874 | -0.103 | SHADOW |
| 719 | nba_only | 5 | 40 | 0.9 | 0.1 | 122 | 43 | 28.9 | 6.45 | 0.3525 | 0.3316 | 0.530 | 0.374 | 58 | 18 | 0.701 | 0.74 | 1.0000 | 0.8874 | -0.223 | SHADOW |
| 893 | nba_nhl | 3 | 40 | 0.8 | 0.1 | 166 | 63 | 24.9 | 7.58 | 0.3795 | 0.3335 | 0.419 | 0.141 | 83 | 27 | 0.697 | 0.82 | 1.0000 | 0.8874 | -0.131 | SHADOW |
| 833 | nba_nhl | 2 | 40 | 0.8 | 0.1 | 166 | 82 | 17.9 | 3.79 | 0.4940 | 0.4306 | 0.573 | 0.471 | 83 | 38 | 0.675 | 1.22 | 1.0000 | 0.8874 | -0.100 | SHADOW |
| 475 | no_ncaab | 5 | 40 | 0.85 | 0.15 | 234 | 30 | 35.4 | 24.14 | 0.1282 | 0.1329 | 0.302 | 0.039 | 98 | 20 | 0.668 | 0.97 | 1.0000 | 0.8874 | -0.012 | SHADOW |
| 350 | no_ncaab | 2 | 40 | 0.75 | 0.1 | 172 | 81 | 19.7 | 3.97 | 0.4709 | 0.4056 | 0.543 | 0.466 | 83 | 35 | 0.626 | 1.24 | 1.0000 | 0.8874 | -0.105 | SHADOW |
| 473 | no_ncaab | 5 | 40 | 0.8 | 0.1 | 172 | 48 | 30.9 | 8.52 | 0.2791 | 0.2557 | 0.553 | 0.505 | 83 | 21 | 0.604 | 0.92 | 1.0000 | 0.8874 | -0.158 | SHADOW |
| 659 | nba_only | 3 | 40 | 0.9 | 0.1 | 122 | 50 | 22.7 | 5.19 | 0.4098 | 0.4281 | 0.327 | 0.084 | 58 | 17 | 0.595 | 0.97 | 1.0000 | 0.8874 | -0.213 | SHADOW |
| 894 | nba_nhl | 3 | 40 | 0.85 | None | 244 | 56 | 27.3 | 17.88 | 0.2295 | 0.2279 | 0.524 | 0.498 | 103 | 29 | 0.558 | 0.88 | 1.0000 | 0.8874 | 0.016 | SHADOW |
| 956 | nba_nhl | 5 | 40 | 0.85 | 0.1 | 166 | 43 | 30.7 | 8.99 | 0.2590 | 0.2529 | 0.284 | 0.012 | 83 | 20 | 0.556 | 0.52 | 1.0000 | 0.8874 | -0.143 | SHADOW |
| 823 | nba_nhl | 2 | 25 | 0.85 | 0.15 | 263 | 96 | 18.2 | 5.13 | 0.3650 | 0.3343 | 0.297 | 0.150 | 103 | 53 | 0.526 | 1.42 | 1.0000 | 0.8874 | -0.038 | SHADOW |
| 824 | nba_nhl | 2 | 25 | 0.85 | 0.1 | 206 | 108 | 16.7 | 3.18 | 0.5243 | 0.4324 | 0.551 | 0.601 | 98 | 51 | 0.496 | 1.82 | 1.0000 | 0.8874 | -0.100 | SHADOW |
| 352 | no_ncaab | 2 | 40 | 0.8 | 0.15 | 234 | 61 | 22.6 | 10.22 | 0.2607 | 0.2707 | 0.328 | 0.226 | 98 | 36 | 0.470 | 0.68 | 1.0000 | 0.8874 | -0.038 | SHADOW |
| 354 | no_ncaab | 2 | 40 | 0.85 | None | 245 | 74 | 21.9 | 9.41 | 0.3020 | 0.2930 | 0.602 | 0.704 | 103 | 40 | 0.461 | 1.10 | 1.0000 | 0.8874 | 0.031 | SHADOW |
| 590 | nba_only | 2 | 40 | 0.75 | 0.1 | 119 | 66 | 16.0 | 2.78 | 0.5546 | 0.5194 | 0.241 | 0.077 | 55 | 27 | 0.431 | 0.81 | 1.0000 | 0.8874 | -0.140 | SHADOW |
| 1182 | nba_nfl | 5 | 25 | 0.85 | None | 220 | 80 | 20.6 | 4.38 | 0.3636 | 0.3620 | 0.206 | 0.027 | 98 | 49 | 0.430 | 0.83 | 1.0000 | 0.8874 | -0.468 | SHADOW |
| 816 | nba_nhl | 2 | 25 | 0.75 | None | 298 | 73 | 18.8 | 8.52 | 0.2450 | 0.2765 | 0.227 | 0.124 | 108 | 39 | 0.407 | 0.58 | 1.0000 | 0.8874 | -0.008 | SHADOW |
| 349 | no_ncaab | 2 | 40 | 0.75 | 0.15 | 234 | 66 | 22.6 | 10.17 | 0.2821 | 0.2689 | 0.479 | 0.536 | 98 | 39 | 0.400 | 0.85 | 1.0000 | 0.8874 | -0.028 | SHADOW |
| 1072 | nba_nfl | 2 | 40 | 0.8 | 0.15 | 171 | 78 | 18.5 | 3.62 | 0.4561 | 0.4147 | 0.230 | 0.083 | 80 | 43 | 0.396 | 0.64 | 1.0000 | 0.8874 | -0.358 | SHADOW |
| 999 | nba_nfl | 1 | 25 | 0.8 | None | 207 | 129 | 9.8 | 2.04 | 0.6232 | 0.5666 | 0.133 | 0.000 | 73 | 54 | 0.377 | 2.05 | 1.0000 | 0.8874 | -0.232 | SHADOW |
| 353 | no_ncaab | 2 | 40 | 0.8 | 0.1 | 172 | 64 | 19.7 | 3.95 | 0.3721 | 0.4080 | 0.197 | 0.032 | 83 | 26 | 0.373 | 0.35 | 1.0000 | 0.8874 | -0.104 | SHADOW |
| 348 | no_ncaab | 2 | 40 | 0.75 | None | 279 | 65 | 23.3 | 20.88 | 0.2330 | 0.2378 | 0.342 | 0.325 | 108 | 36 | 0.369 | 1.08 | 1.0000 | 0.8874 | -0.017 | SHADOW |
| 264 | no_ncaab | 1 | 15 | 0.75 | None | 317 | 158 | 10.9 | 2.95 | 0.4984 | 0.4495 | 0.156 | 0.054 | 108 | 72 | 0.355 | 1.10 | 1.0000 | 0.8874 | 0.000 | SHADOW |
| 416 | no_ncaab | 3 | 40 | 0.85 | 0.1 | 172 | 51 | 26.5 | 7.60 | 0.2965 | 0.3187 | 0.199 | 0.057 | 83 | 19 | 0.351 | 0.61 | 1.0000 | 0.8874 | -0.136 | SHADOW |
| 291 | no_ncaab | 1 | 40 | 0.8 | None | 257 | 134 | 12.5 | 3.54 | 0.5214 | 0.4399 | 0.345 | 0.369 | 103 | 66 | 0.308 | 1.33 | 1.0000 | 0.8874 | 0.032 | SHADOW |
| 942 | nba_nhl | 5 | 25 | 0.85 | None | 264 | 70 | 23.4 | 6.25 | 0.2652 | 0.2444 | 0.139 | 0.031 | 103 | 37 | 0.308 | 0.55 | 1.0000 | 0.8874 | -0.013 | SHADOW |
| 344 | no_ncaab | 2 | 25 | 0.85 | 0.1 | 212 | 94 | 17.5 | 3.20 | 0.4434 | 0.4233 | 0.201 | 0.104 | 103 | 48 | 0.305 | 0.76 | 1.0000 | 0.8874 | -0.099 | SHADOW |
| 759 | nba_nhl | 1 | 25 | 0.8 | None | 281 | 142 | 10.9 | 2.90 | 0.5053 | 0.4606 | 0.297 | 0.292 | 108 | 68 | 0.304 | 1.25 | 1.0000 | 0.8874 | 0.033 | SHADOW |
| 888 | nba_nhl | 3 | 40 | 0.75 | None | 278 | 42 | 29.2 | 66.56 | 0.1511 | 0.1723 | 0.118 | 0.006 | 108 | 26 | 0.295 | 0.61 | 1.0000 | 0.8874 | -0.038 | SHADOW |
| 288 | no_ncaab | 1 | 40 | 0.75 | None | 272 | 126 | 12.6 | 3.92 | 0.4632 | 0.4117 | 0.233 | 0.194 | 108 | 66 | 0.293 | 1.16 | 1.0000 | 0.8874 | 0.014 | SHADOW |
| 267 | no_ncaab | 1 | 15 | 0.8 | None | 312 | 156 | 10.9 | 2.85 | 0.5000 | 0.4577 | 0.330 | 0.350 | 108 | 63 | 0.292 | 1.04 | 1.0000 | 0.8874 | -0.007 | SHADOW |

## Promotion gate

{"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0, "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05, "positive_ev_after_fee": true, "real_market_asks_only": true, "ncaab_never_promote": true}

## Notes

- LightGBM is not imported or used. Leg models: GPU XGBoost (device=cuda), GPU CatBoost (task_type=GPU), GPU PyTorch residual nets (offset = market logit).
- Ticket slate date = earliest event date among legs; training tickets are purged unless their LAST leg date is before the test block start (no outcome leakage).
- Real ask = side_ask; when missing, the same market+side real Kalshi ask observed on another ticket is used and flagged; tickets without full real-ask coverage are excluded from real-price joint evaluation.
- Ticket win = every non-void leg hit (all_hit). Voids are dropped from the ticket.
- Clayton is oriented on busts (V = 1 - U) so it carries lower-tail joint-bust dependence; Gaussian/t copulas use the empirical residual correlation matrix by pair type (same-team props, same-game other, cross-game same sport, cross sport).
- Decomposition: (a) prod(ask) - prod(cal); (b) prod(cal) - Gaussian same-game-only; (c) Gaussian same-game-only - full Gaussian; (d) full Gaussian - realized. Components are sequential and signed; positive = drag.
- Optimizer pricing: P = prod(leg asks) of the constructed ticket, cost = P + 0.07*P*(1-P), net payout multiple = 1/cost. No fixed target multiple is paired with unrelated legs. pnl = payout-1 if all legs hit else -1.
- Optimizer pool = unique real Kalshi combo legs (market+side) + fs_parlay_forward_legs real kalshi_ask legs. Constructed tickets are counterfactual tickets replayed on realized outcomes.
- Clustered t for rules clusters by slate date and by source; min of the two.
- Realized game margins (legs_all) are used only as ex-post diagnostics, never as model inputs.
- NCAAB is shadow-only: any rule whose mix includes NCAAB cannot be PROMOTE.
- Forward segment = slate date >= 2026-12-08 and < 2026-12-27.
