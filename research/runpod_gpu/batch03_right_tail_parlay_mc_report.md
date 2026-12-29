# Runpod GPU Batch 03 — Right-Tail Breakout Alt-Lines + Correlated Parlay Copula / Kalshi Combo Monte Carlo

Generated 2026-12-27 05:19:09 PT. Research only; safe exported files only; core 6 sports (NCAAB shadow-only).

Device: NVIDIA GeForce RTX 4090 | torch 2.8.0+cu128 | trials simulated: 5,000,000

## Stage A — Right-tail breakout alt-line models

Right-tail breakout = YES player-prop alt line above the player's prior mean with alt_dist >= 1 (Batch 01 definition). Selection rule: model p − ask − Kalshi fee (0.07·ask·(1−ask)) > edge. EV = realized hit − ask − fee per $1 contract.

### walkforward_oos

| segment | n | hit | ask Brier | MLP Brier | XGB Brier | CatB Brier | Ens Brier | Ens+mkt Brier |
|---|---|---|---|---|---|---|---|---|
| any_right_tail|ALL | 292080 | 0.2319 | 0.13717 | 0.13589 | 0.13532 | 0.13524 | 0.13489 | 0.13539 |
| any_right_tail|NBA | 66547 | 0.5066 | 0.24454 | 0.24407 | 0.24287 | 0.24318 | 0.24304 | 0.24315 |
| any_right_tail|NFL | 26282 | 0.4675 | 0.24763 | 0.24117 | 0.24268 | 0.23962 | 0.23881 | 0.24158 |
| any_right_tail|NHL | 190787 | 0.1038 | 0.08421 | 0.08270 | 0.08248 | 0.08251 | 0.08236 | 0.08284 |
| any_right_tail|NCAAF | 8464 | 0.2264 | 0.14381 | 0.15732 | 0.14760 | 0.15095 | 0.14611 | 0.14300 |
| right_tail_breakout|ALL | 11480 | 0.6142 | 0.23154 | 0.23240 | 0.23081 | 0.23124 | 0.23105 | 0.23031 |
| right_tail_breakout|NBA | 11480 | 0.6142 | 0.23154 | 0.23240 | 0.23081 | 0.23124 | 0.23105 | 0.23031 |
| longshot_alt_yes_15_60|ALL | 94999 | 0.4729 | 0.24534 | 0.24386 | 0.24309 | 0.24272 | 0.24197 | 0.24270 |
| longshot_alt_yes_15_60|NBA | 59378 | 0.4883 | 0.24731 | 0.24671 | 0.24555 | 0.24586 | 0.24572 | 0.24596 |
| longshot_alt_yes_15_60|NFL | 26282 | 0.4675 | 0.24763 | 0.24117 | 0.24268 | 0.23962 | 0.23881 | 0.24158 |
| longshot_alt_yes_15_60|NHL | 4561 | 0.4297 | 0.24363 | 0.25170 | 0.24117 | 0.24105 | 0.24274 | 0.24254 |
| longshot_alt_yes_15_60|NCAAF | 4778 | 0.3514 | 0.20984 | 0.21569 | 0.21655 | 0.22240 | 0.21204 | 0.20853 |
| nhl_player_breakout|ALL | 186226 | 0.0958 | 0.08030 | 0.07856 | 0.07859 | 0.07863 | 0.07843 | 0.07893 |
| nhl_player_breakout|NHL | 186226 | 0.0958 | 0.08030 | 0.07856 | 0.07859 | 0.07863 | 0.07843 | 0.07893 |
| ncaaf_alt_longshot|ALL | 7696 | 0.1915 | 0.13384 | 0.14849 | 0.13646 | 0.13875 | 0.13561 | 0.13285 |
| ncaaf_alt_longshot|NCAAF | 7696 | 0.1915 | 0.13384 | 0.14849 | 0.13646 | 0.13875 | 0.13561 | 0.13285 |
| mlb_lower_floor_lt85|ALL | 2006 | 0.8305 | 0.14083 | 0.13917 | 0.13851 | 0.13908 | 0.13869 | 0.13950 |
| mlb_lower_floor_lt85|MLB | 2006 | 0.8305 | 0.14083 | 0.13917 | 0.13851 | 0.13908 | 0.13869 | 0.13950 |

### forward_2026_27

| segment | n | hit | ask Brier | MLP Brier | XGB Brier | CatB Brier | Ens Brier | Ens+mkt Brier |
|---|---|---|---|---|---|---|---|---|
| any_right_tail|ALL | 57 | 0.6491 | 0.23217 | 0.32063 | 0.23492 | 0.23754 | 0.25782 | 0.24344 |
| any_right_tail|NBA | 35 | 0.5714 | 0.23615 | 0.26447 | 0.23531 | 0.23283 | 0.24069 | 0.23750 |
| longshot_alt_yes_15_60|ALL | 57 | 0.6491 | 0.23217 | 0.32063 | 0.23492 | 0.23754 | 0.25782 | 0.24344 |
| longshot_alt_yes_15_60|NBA | 35 | 0.5714 | 0.23615 | 0.26447 | 0.23531 | 0.23283 | 0.24069 | 0.23750 |

### Promotion gate (clustered t >= 3.0 on walk-forward OOS AND 2026-27 forward holdout; NCAAB shadow-only)

| segment | sport | rule | WF n | WF EV/contract | WF ROI | WF min clustered t | Fwd n | Fwd EV | Fwd min clustered t | clears | note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nhl_player_breakout | ALL | ensemble_mkt_blend|edge>0.00 | 72516 | 0.0337 | 0.8698 | 24.97 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | ensemble_mkt_blend|edge>0.00 | 72516 | 0.0337 | 0.8698 | 24.97 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | ensemble_mkt_blend|edge>0.00 | 72589 | 0.0337 | 0.8689 | 24.94 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | ensemble|edge>0.02 | 39660 | 0.0539 | 1.0563 | 24.88 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | ensemble|edge>0.02 | 39660 | 0.0539 | 1.0563 | 24.88 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | ensemble|edge>0.02 | 39718 | 0.0538 | 1.0548 | 24.85 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | xgboost|edge>0.02 | 40949 | 0.0508 | 0.9920 | 24.19 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | xgboost|edge>0.02 | 40949 | 0.0508 | 0.9920 | 24.19 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | xgboost|edge>0.02 | 40949 | 0.0508 | 0.9920 | 24.19 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | torch_mlp|edge>0.02 | 40639 | 0.0515 | 0.9334 | 23.98 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | torch_mlp|edge>0.02 | 40639 | 0.0515 | 0.9334 | 23.98 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | catboost|edge>0.02 | 39803 | 0.0504 | 1.1634 | 23.56 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | catboost|edge>0.02 | 39803 | 0.0504 | 1.1634 | 23.56 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | catboost|edge>0.02 | 39804 | 0.0504 | 1.1633 | 23.56 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | xgboost|edge>0.05 | 18793 | 0.0776 | 1.0783 | 23.48 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | xgboost|edge>0.05 | 18793 | 0.0776 | 1.0783 | 23.48 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | xgboost|edge>0.05 | 18793 | 0.0776 | 1.0783 | 23.48 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | torch_mlp|edge>0.00 | 76985 | 0.0318 | 0.8224 | 23.06 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | torch_mlp|edge>0.00 | 76985 | 0.0318 | 0.8224 | 23.06 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | ensemble|edge>0.00 | 81349 | 0.0298 | 0.7717 | 22.90 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | ensemble|edge>0.00 | 81349 | 0.0298 | 0.7717 | 22.90 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | ensemble|edge>0.00 | 81541 | 0.0297 | 0.7698 | 22.82 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | torch_mlp|edge>0.05 | 19823 | 0.0764 | 0.9675 | 22.74 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | torch_mlp|edge>0.05 | 19823 | 0.0764 | 0.9675 | 22.74 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | ensemble|edge>0.05 | 17170 | 0.0817 | 1.0400 | 22.68 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | ensemble|edge>0.05 | 17161 | 0.0817 | 1.0404 | 22.66 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | ensemble|edge>0.05 | 17161 | 0.0817 | 1.0404 | 22.66 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | torch_mlp|edge>0.02 | 41656 | 0.0486 | 0.9069 | 22.61 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | ensemble_mkt_blend|edge>0.02 | 15221 | 0.0853 | 0.9133 | 22.49 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | ensemble_mkt_blend|edge>0.02 | 15212 | 0.0853 | 0.9137 | 22.49 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | ensemble_mkt_blend|edge>0.02 | 15212 | 0.0853 | 0.9137 | 22.49 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | xgboost|edge>0.00 | 79700 | 0.0295 | 0.7686 | 22.20 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | xgboost|edge>0.00 | 79700 | 0.0295 | 0.7686 | 22.20 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | xgboost|edge>0.00 | 79700 | 0.0295 | 0.7686 | 22.20 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | torch_mlp|edge>0.05 | 20438 | 0.0726 | 0.9351 | 21.57 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | catboost|edge>0.00 | 85522 | 0.0271 | 0.7069 | 21.47 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | ALL | catboost|edge>0.00 | 85519 | 0.0271 | 0.7069 | 21.46 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| nhl_player_breakout | NHL | catboost|edge>0.00 | 85519 | 0.0271 | 0.7069 | 21.46 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | NHL | torch_mlp|edge>0.00 | 78326 | 0.0299 | 0.8053 | 21.30 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |
| any_right_tail | ALL | xgboost|edge>0.00 | 85476 | 0.0285 | 0.7155 | 20.11 | - | - | - | no | no forward-holdout rows for this sport/segment: gate requires forward confirmation |

**Candidates clearing the gate: 0**

## Stage B — Correlation structure (residual correlations)

### source: hist

| pair type | pooled rho (pairs) | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|---|
| same_game_dual_props | -0.002 (10384069) | 0.002 (6038319) | -0.007 (2551525) | -0.013 (1380247) | - (0) | 0.027 (413978) | - (0) |
| same_game_player_team | - (0) | - (0) | - (0) | - (0) | - (0) | - (0) | - (0) |
| same_game_team_team | 0.193 (1636902) | - (0) | - (0) | - (0) | -0.199 (169960) | - (0) | 0.309 (1466942) |
| cross_game_same_slate | 0.002 (4717933) | 0.001 (1040661) | -0.003 (219390) | -0.016 (4040) | 0.001 (955846) | 0.013 (34211) | 0.003 (2463785) |
| cross_sport | -0.003 (143120) | -0.003 (130972) | -0.008 (39749) | -0.001 (27698) | -0.001 (73181) | - (0) | 0.010 (14640) |

### source: real_kalshi_combos

| pair type | pooled rho (pairs) | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|---|
| same_game_dual_props | 0.010 (24189) | -0.002 (18552) | -0.001 (1841) | 0.062 (3796) | - (0) | - (0) | - (0) |
| same_game_player_team | -0.008 (4282) | -0.032 (3195) | -0.103 (294) | 0.069 (793) | - (0) | - (0) | - (0) |
| same_game_team_team | 0.018 (1124) | 0.226 (617) | - (17) | -0.238 (126) | -0.225 (343) | - (21) | - (0) |
| cross_game_same_slate | 0.025 (245318) | 0.023 (163827) | 0.047 (8580) | 0.025 (39350) | 0.021 (33096) | -0.047 (465) | - (0) |
| cross_sport | 0.001 (127577) | -0.006 (84451) | 0.018 (18785) | 0.006 (89490) | -0.002 (60991) | -0.015 (1437) | - (0) |

Simulation rho used: {"same_game_dual_props": 0.0103, "same_game_player_team": -0.0083, "same_game_team_team": 0.0177, "cross_game_same_slate": 0.0245, "cross_sport": 0.0013} (sources: {"same_game_dual_props": "real_kalshi_combos", "same_game_player_team": "real_kalshi_combos", "same_game_team_team": "real_kalshi_combos", "cross_game_same_slate": "real_kalshi_combos", "cross_sport": "real_kalshi_combos"})

### Copula tail dependence λ (lower=upper for t)

| pair type | rho | df=3 | df=5 | df=8 | df=15 | Gaussian |
|---|---|---|---|---|---|---|
| same_game_dual_props | 0.010 | 0.1189 | 0.0516 | 0.0157 | 0.0011 | 0.0000 |
| same_game_player_team | -0.008 | 0.1139 | 0.0485 | 0.0144 | 0.0010 | 0.0000 |
| same_game_team_team | 0.018 | 0.1209 | 0.0528 | 0.0163 | 0.0012 | 0.0000 |
| cross_game_same_slate | 0.025 | 0.1227 | 0.0540 | 0.0168 | 0.0013 | 0.0000 |
| cross_sport | 0.001 | 0.1165 | 0.0500 | 0.0151 | 0.0010 | 0.0000 |

Real graded Kalshi combos: 419 tickets, realized all-hit 0.0167, mean independent-product (ask) 0.0417, mean legs/game 3.58, median legs 34

| legs | tickets | realized all-hit | indep product (ask) | legs/game |
|---|---|---|---|---|
| (0, 5] | 13 | 0.1538 | 0.2541 | 1.94 |
| (5, 10] | 16 | 0.1250 | 0.2216 | 1.85 |
| (10, 15] | 44 | 0.0227 | 0.1091 | 2.51 |
| (15, 20] | 40 | 0.0250 | 0.0738 | 3.24 |
| (20, 30] | 66 | 0.0152 | 0.0252 | 3.87 |
| (30, 200] | 240 | 0.0000 | 0.0051 | 3.96 |

Observed fill/posted multiple: n=221, median 0.584, p25 0.420, p75 0.758

## Kalshi combo grid — best structures per target (haircut 0.80 reference, realistic fills)

### target 50x

| mix | structure | copula df | floor | legs | payout | true joint | indep product | uplift | EV/$ | Kelly f |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA_only | independent | 3.0 | 0.9 | 2 | 40.0 | 0.95318 | 0.94839 | 1.005 | 37.127 | 0.9520 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 40.0 | 0.95245 | 0.94800 | 1.005 | 37.098 | 0.9512 |
| core_mixed | independent | 3.0 | 0.85 | 2 | 40.0 | 0.95165 | 0.94800 | 1.004 | 37.066 | 0.9504 |
| NBA_only | same_game_heavy | 5.0 | 0.9 | 2 | 40.0 | 0.95107 | 0.94839 | 1.003 | 37.043 | 0.9498 |
| NBA_NHL | same_slate_diversified | 3.0 | 0.85 | 2 | 40.0 | 0.95104 | 0.94800 | 1.003 | 37.042 | 0.9498 |
| core_mixed | same_game_heavy | 3.0 | 0.85 | 2 | 40.0 | 0.95104 | 0.94800 | 1.003 | 37.042 | 0.9498 |
| core_mixed | same_slate_diversified | 15.0 | 0.85 | 2 | 40.0 | 0.95046 | 0.94800 | 1.003 | 37.019 | 0.9492 |
| NBA_only | same_game_heavy | 8.0 | 0.9 | 2 | 40.0 | 0.95030 | 0.94839 | 1.002 | 37.012 | 0.9490 |

### target 100x

| mix | structure | copula df | floor | legs | payout | true joint | indep product | uplift | EV/$ | Kelly f |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA_only | independent | 3.0 | 0.9 | 2 | 80.0 | 0.95318 | 0.94839 | 1.005 | 75.255 | 0.9526 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 80.0 | 0.95245 | 0.94800 | 1.005 | 75.196 | 0.9518 |
| core_mixed | independent | 3.0 | 0.85 | 2 | 80.0 | 0.95165 | 0.94800 | 1.004 | 75.132 | 0.9510 |
| NBA_only | same_game_heavy | 5.0 | 0.9 | 2 | 80.0 | 0.95107 | 0.94839 | 1.003 | 75.086 | 0.9505 |
| NBA_NHL | same_slate_diversified | 3.0 | 0.85 | 2 | 80.0 | 0.95104 | 0.94800 | 1.003 | 75.083 | 0.9504 |
| core_mixed | same_game_heavy | 3.0 | 0.85 | 2 | 80.0 | 0.95104 | 0.94800 | 1.003 | 75.083 | 0.9504 |
| core_mixed | same_slate_diversified | 15.0 | 0.85 | 2 | 80.0 | 0.95046 | 0.94800 | 1.003 | 75.037 | 0.9498 |
| NBA_only | same_game_heavy | 8.0 | 0.9 | 2 | 80.0 | 0.95030 | 0.94839 | 1.002 | 75.024 | 0.9497 |

### target 250x

| mix | structure | copula df | floor | legs | payout | true joint | indep product | uplift | EV/$ | Kelly f |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA_only | independent | 3.0 | 0.9 | 2 | 200.0 | 0.95318 | 0.94839 | 1.005 | 189.637 | 0.9529 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 200.0 | 0.95245 | 0.94800 | 1.005 | 189.490 | 0.9522 |
| core_mixed | independent | 3.0 | 0.85 | 2 | 200.0 | 0.95165 | 0.94800 | 1.004 | 189.330 | 0.9514 |
| NBA_only | same_game_heavy | 5.0 | 0.9 | 2 | 200.0 | 0.95107 | 0.94839 | 1.003 | 189.214 | 0.9508 |
| NBA_NHL | same_slate_diversified | 3.0 | 0.85 | 2 | 200.0 | 0.95104 | 0.94800 | 1.003 | 189.208 | 0.9508 |
| core_mixed | same_game_heavy | 3.0 | 0.85 | 2 | 200.0 | 0.95104 | 0.94800 | 1.003 | 189.208 | 0.9508 |
| core_mixed | same_slate_diversified | 15.0 | 0.85 | 2 | 200.0 | 0.95046 | 0.94800 | 1.003 | 189.093 | 0.9502 |
| NBA_only | same_game_heavy | 8.0 | 0.9 | 2 | 200.0 | 0.95030 | 0.94839 | 1.002 | 189.061 | 0.9501 |

### target 500x

| mix | structure | copula df | floor | legs | payout | true joint | indep product | uplift | EV/$ | Kelly f |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA_only | independent | 3.0 | 0.9 | 2 | 400.0 | 0.95318 | 0.94839 | 1.005 | 380.274 | 0.9531 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 400.0 | 0.95245 | 0.94800 | 1.005 | 379.979 | 0.9523 |
| core_mixed | independent | 3.0 | 0.85 | 2 | 400.0 | 0.95165 | 0.94800 | 1.004 | 379.659 | 0.9515 |
| NBA_only | same_game_heavy | 5.0 | 0.9 | 2 | 400.0 | 0.95107 | 0.94839 | 1.003 | 379.429 | 0.9509 |
| NBA_NHL | same_slate_diversified | 3.0 | 0.85 | 2 | 400.0 | 0.95104 | 0.94800 | 1.003 | 379.416 | 0.9509 |
| core_mixed | same_game_heavy | 3.0 | 0.85 | 2 | 400.0 | 0.95104 | 0.94800 | 1.003 | 379.416 | 0.9509 |
| core_mixed | same_slate_diversified | 15.0 | 0.85 | 2 | 400.0 | 0.95046 | 0.94800 | 1.003 | 379.186 | 0.9503 |
| NBA_only | same_game_heavy | 8.0 | 0.9 | 2 | 400.0 | 0.95030 | 0.94839 | 1.002 | 379.122 | 0.9502 |

### target 1000x

| mix | structure | copula df | floor | legs | payout | true joint | indep product | uplift | EV/$ | Kelly f |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA_only | independent | 3.0 | 0.9 | 2 | 800.0 | 0.95318 | 0.94839 | 1.005 | 761.547 | 0.9531 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 800.0 | 0.95245 | 0.94800 | 1.005 | 760.958 | 0.9524 |
| core_mixed | independent | 3.0 | 0.85 | 2 | 800.0 | 0.95165 | 0.94800 | 1.004 | 760.318 | 0.9516 |
| NBA_only | same_game_heavy | 5.0 | 0.9 | 2 | 800.0 | 0.95107 | 0.94839 | 1.003 | 759.858 | 0.9510 |
| NBA_NHL | same_slate_diversified | 3.0 | 0.85 | 2 | 800.0 | 0.95104 | 0.94800 | 1.003 | 759.832 | 0.9510 |
| core_mixed | same_game_heavy | 3.0 | 0.85 | 2 | 800.0 | 0.95104 | 0.94800 | 1.003 | 759.832 | 0.9510 |
| core_mixed | same_slate_diversified | 15.0 | 0.85 | 2 | 800.0 | 0.95046 | 0.94800 | 1.003 | 759.371 | 0.9504 |
| NBA_only | same_game_heavy | 8.0 | 0.9 | 2 | 800.0 | 0.95030 | 0.94839 | 1.002 | 759.243 | 0.9502 |

## Correlation adjustment: true joint vs independent-product illusion (floor 0.80, Kalshi-typical structure, pooled)

| legs | indep product | t3.0 | t5.0 | t8.0 | t15.0 | tnan |
|---|---|---|---|---|---|---|
| 2 | 0.914868 | 1.003 | 1.002 | 1.002 | 1.003 | 0.998 |
| 3 | 0.856783 | 1.013 | 1.009 | 1.006 | 1.003 | 0.998 |
| 4 | 0.850892 | 1.018 | 1.012 | 1.008 | 1.004 | 0.999 |
| 5 | 0.845573 | 1.022 | 1.015 | 1.010 | 1.005 | 0.999 |
| 6 | 0.710171 | 1.046 | 1.034 | 1.023 | 1.016 | 1.001 |
| 7 | 0.692608 | 1.059 | 1.044 | 1.030 | 1.020 | 1.004 |
| 8 | 0.576974 | 1.100 | 1.074 | 1.049 | 1.037 | 1.008 |
| 9 | 0.568050 | 1.113 | 1.083 | 1.054 | 1.040 | 1.009 |
| 10 | 0.561604 | 1.123 | 1.091 | 1.060 | 1.044 | 1.010 |
| 12 | 0.419966 | 1.231 | 1.172 | 1.118 | 1.076 | 1.023 |
| 14 | 0.299383 | 1.397 | 1.291 | 1.197 | 1.131 | 1.043 |
| 16 | 0.230681 | 1.553 | 1.411 | 1.277 | 1.188 | 1.069 |
| 18 | 0.190609 | 1.732 | 1.537 | 1.353 | 1.233 | 1.079 |
| 20 | 0.146739 | 2.008 | 1.744 | 1.491 | 1.332 | 1.103 |
| 22 | 0.143791 | 2.048 | 1.776 | 1.515 | 1.350 | 1.105 |
| 25 | 0.106352 | 2.463 | 2.055 | 1.700 | 1.489 | 1.150 |
| 28 | 0.070789 | 3.141 | 2.525 | 1.996 | 1.686 | 1.219 |
| 30 | 0.055178 | 3.752 | 2.925 | 2.251 | 1.836 | 1.267 |
| 35 | 0.034466 | 5.425 | 4.010 | 2.920 | 2.254 | 1.373 |
| 40 | 0.021663 | 7.447 | 5.229 | 3.665 | 2.728 | 1.440 |

## Bankroll paths (GPU, 20k paths × 250 tickets, start $100, ruin = dip below $20)

| mix | structure | df | floor | legs | target | haircut | joint | EV/$ | flat $1 median | flat ruin | ¼Kelly median | ¼Kelly ruin |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA_only | independent | 3.0 | 0.9 | 2 | 1000 | 0.9 | 0.95318 | 856.866 | 214050.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 1000 | 0.9 | 0.95245 | 856.203 | 214050.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 1000 | 0.7 | 0.95318 | 666.229 | 166450.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 1000 | 0.7 | 0.95245 | 665.714 | 166450.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 500 | 0.9 | 0.95318 | 427.933 | 106950.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 500 | 0.9 | 0.95245 | 427.602 | 106950.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 500 | 0.7 | 0.95318 | 332.614 | 83150.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 500 | 0.7 | 0.95245 | 332.357 | 83150.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 250 | 0.9 | 0.95318 | 213.466 | 53625.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 250 | 0.9 | 0.95245 | 213.301 | 53400.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 250 | 0.7 | 0.95318 | 165.807 | 41500.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 250 | 0.7 | 0.95245 | 165.678 | 41500.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 100 | 0.9 | 0.95318 | 84.787 | 21270.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 100 | 0.9 | 0.95245 | 84.720 | 21270.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 100 | 0.7 | 0.95318 | 65.723 | 16510.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 100 | 0.7 | 0.95245 | 65.671 | 16510.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 50 | 0.9 | 0.95318 | 41.893 | 10560.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 50 | 0.9 | 0.95245 | 41.860 | 10560.0 | 0.000 | - | 0.000 |
| NBA_only | independent | 3.0 | 0.9 | 2 | 50 | 0.7 | 0.95318 | 32.361 | 8180.0 | 0.000 | - | 0.000 |
| NBA_NHL | same_game_heavy | 3.0 | 0.85 | 2 | 50 | 0.7 | 0.95245 | 32.336 | 8180.0 | 0.000 | - | 0.000 |

## Notes / caveats

- Stage A right-tail definition follows Batch 01 (YES prop alt, line > prior mean, alt_dist >= 1); forward file lacks f_mean so forward right-tail = YES prop alt_dist >= 1 with ask < 0.5.
- MLB walk-forward legs are floor-style (hit ~0.90); 'mlb_lower_floor_lt85' is the lower-priced MLB slice, not a true longshot breakout.
- NCAAB results are shadow-only and can never clear promotion.
- Kalshi fee approximated as 0.07*ask*(1-ask) per contract in Stage A; Stage B applies fill/fair haircuts 60-100% to the target multiple.
- Ticket leg probabilities are sampled from historical legs priced at/above each floor (market ask); joint hit rates are market-implied unless correlation residuals shift them.
- NHL player breakouts (>=2 points / >=4 SOG) from fs_nhl_dataset have no market price; the Poisson prior probability from prior rates is the baseline.