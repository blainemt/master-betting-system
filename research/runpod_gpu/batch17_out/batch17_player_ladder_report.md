# Batch 17 — Within-player ladder survival, relative value & executable middles (batch17_v1)

Generated 2026-12-27 03:51 PT. GPU: NVIDIA RTX 2000 Ada Generation. Smoke: False. Runtime 227.7 s.
Script SHA-256: b9a8082719823284b0534ceda47b16530e29378cbc30bbedde1e6d850cdc7d6a
Date range: 2026-12-03 .. 2026-12-26. Cutoff OK (all < 2026-12-27): True. Forward start: 2026-12-20.

**Result: 0 promoted, 13 paper leads, 22 rejected** across 35 predeclared strategies.

## Universe
- prop_contracts_settled_or_listed: 31081
- contracts_by_sport: {"NBA": 25178, "NHL": 5903}
- contracts_by_series: {"KXNBA3PT": 6957, "KXNBAREB": 6742, "KXNBAPTS": 6165, "KXNHLPTS": 5903, "KXNBAAST": 5314}
- graded_contracts: 28796
- graded_by_sport: {"NBA": 23095, "NHL": 5701}
- grade_sources: {"box": 28097, "nan": 1980, "box_agrees": 674, "dnp_void": 305, "graded": 24, "box_conflicts": 1}
- void_dnp_contracts: 306
- decision_ladders_ge2: 8655
- decision_ladders_ge3: 6973
- decision_ladders_by_series_ge2: {"KXNHLPTS": 2425, "KXNBAPTS": 1684, "KXNBAREB": 1637, "KXNBAAST": 1482, "KXNBA3PT": 1427}
- decision_ladders_by_series_ge3: {"KXNBAPTS": 1677, "KXNBAREB": 1633, "KXNBA3PT": 1418, "KXNBAAST": 1349, "KXNHLPTS": 896}
- decision_rungs: 30684
- decision_rungs_graded: 28421
- rungs_with_loo: 27320
- decision_rule_counts: {"latest_snapshot_ge30min_to_tip": 8540, "latest_snapshot_available": 132}
- rung_bucket_counts: {"right_tail_10_34": 10491, "core_mid_35_59": 6703, "longshot_lt10": 5218, "upper_mid_60_79": 4341, "safe_ge80": 3931}
- ladder_size_distribution: {"2": 1682, "3": 2534, "4": 2571, "5": 1774, "6": 94}
- snapshots: 490

## Stage A — executable ladder monotonicity, arbitrage, middles
- pair_observations: 808915
- ladder_snapshots: 150982
- ladders: 8665
- strict_monotonicity_arb_middle_cost_lt_1: 0
- strict_arb_distinct_pairs: 0
- strict_arb_distinct_ladders: 0
- middle_cost_gross_lt_1_before_fees: 0
- short_middle_cost_lt_1_NOT_guaranteed: 800267
- yes_ask_monotonicity_violations: 986
- no_ask_monotonicity_violations: 803
- midpoint_only_violations: 213
- midpoint_violations_total: 708
- ask_violations_that_are_executable_arbs: 0
- min_middle_cost_allin: 1.012065
- middle_cost_allin_quantiles: {"0.01": 1.077105, "0.05": 1.149621, "0.1": 1.188277, "0.25": 1.272981, "0.5": 1.399617}
### Middles: all_snapshot_pair_observations
| cost bucket | n | middle hit | mean cost | mean payoff | EV | t_min |
|---|---|---|---|---|---|---|
| [0.00,1.00) | 0 | NA | NA | NA | NA | NA |
| [1.00,1.02) | 56 | 0.0000 | 1.0124 | 1.0000 | -0.0124 | -58.44 |
| [1.02,1.05) | 1752 | 0.0257 | 1.0393 | 1.0257 | -0.0136 | -1.04 |
| [1.05,1.10) | 11199 | 0.0480 | 1.0775 | 1.0480 | -0.0295 | -5.66 |
| [1.10,1.20) | 75415 | 0.1355 | 1.1615 | 1.1355 | -0.0259 | -5.27 |
| [1.20,1.40) | 289323 | 0.2604 | 1.3022 | 1.2604 | -0.0418 | -13.76 |
| [1.40,3.00) | 373994 | 0.5647 | 1.6033 | 1.5647 | -0.0386 | -6.23 |
### Middles: last_pregame_snapshot_per_pair
| cost bucket | n | middle hit | mean cost | mean payoff | EV | t_min |
|---|---|---|---|---|---|---|
| [0.00,1.00) | 0 | NA | NA | NA | NA | NA |
| [1.00,1.02) | 4 | 0.0000 | 1.0124 | 1.0000 | -0.0124 | -36.91 |
| [1.02,1.05) | 146 | 0.0411 | 1.0393 | 1.0411 | 0.0018 | 0.09 |
| [1.05,1.10) | 713 | 0.0505 | 1.0782 | 1.0505 | -0.0277 | -7.89 |
| [1.10,1.20) | 4277 | 0.1305 | 1.1609 | 1.1305 | -0.0304 | -6.62 |
| [1.20,1.40) | 15751 | 0.2622 | 1.3032 | 1.2622 | -0.0410 | -13.45 |
| [1.40,3.00) | 19990 | 0.5703 | 1.6023 | 1.5703 | -0.0320 | -5.41 |
### Middles: adjacent_pairs_last_snapshot
| cost bucket | n | middle hit | mean cost | mean payoff | EV | t_min |
|---|---|---|---|---|---|---|
| [0.00,1.00) | 0 | NA | NA | NA | NA | NA |
| [1.00,1.02) | 4 | 0.0000 | 1.0124 | 1.0000 | -0.0124 | -36.91 |
| [1.02,1.05) | 138 | 0.0362 | 1.0397 | 1.0362 | -0.0035 | -0.26 |
| [1.05,1.10) | 693 | 0.0519 | 1.0783 | 1.0519 | -0.0263 | -7.26 |
| [1.10,1.20) | 3944 | 0.1278 | 1.1613 | 1.1278 | -0.0335 | -7.39 |
| [1.20,1.40) | 13634 | 0.2558 | 1.2987 | 1.2558 | -0.0428 | -16.60 |
| [1.40,3.00) | 2107 | 0.4082 | 1.4457 | 1.4082 | -0.0376 | -3.28 |
- middle_by_series_decision: [{"series": "KXNBA3PT", "n": 12155, "middle_hit_rate": 0.373838, "mean_cost": 1.401786, "ev": -0.027948, "min_cost": 1.012065}, {"series": "KXNBAAST", "n": 6468, "middle_hit_rate": 0.421459, "mean_cost": 1.451967, "ev": -0.030508, "min_cost": 1.033381}, {"series": "KXNBAPTS", "n": 7852, "middle_hit_rate": 0.393148, "mean_cost": 1.443277, "ev": -0.050128, "min_cost": 1.075845}, {"series": "KXNBAREB", "n": 10098, "middle_hit_rate": 0.426718, "mean_cost": 1.462676, "ev": -0.035958, "min_cost": 1.044018}, {"series": "KXNHLPTS", "n": 4308, "middle_hit_rate": 0.339833, "mean_cost": 1.372692, "ev": -0.032859, "min_cost": 1.098225}]

## Stage B — OOS accuracy vs Kalshi ask by rung bucket
| bucket | n | hit | mean YES ask | Brier ask | Brier ens | Brier xgb | Brier cat | Brier nn | Brier loo | NO Brier ask | NO Brier ens |
|---|---|---|---|---|---|---|---|---|---|---|---|
| safe_ge80 | 3008 | 0.8727 | 0.8828 | 0.1089 | 0.1107 | 0.1096 | 0.1095 | 0.1215 | 0.1111 | 0.1087 | 0.1103 |
| upper_mid_60_79 | 3202 | 0.6977 | 0.6934 | 0.2080 | 0.2133 | 0.2146 | 0.2133 | 0.2245 | 0.2135 | 0.2086 | 0.2134 |
| core_mid_35_59 | 4799 | 0.4461 | 0.4657 | 0.2436 | 0.2496 | 0.2512 | 0.2497 | 0.2588 | 0.2468 | 0.2433 | 0.2487 |
| right_tail_10_34 | 7557 | 0.1817 | 0.1996 | 0.1443 | 0.1454 | 0.1459 | 0.1451 | 0.1499 | 0.1485 | 0.1440 | 0.1454 |
| longshot_lt10 | 3822 | 0.0481 | 0.0602 | 0.0459 | 0.0457 | 0.0460 | 0.0455 | 0.0462 | 0.0462 | 0.0458 | 0.0457 |
Overall OOS rungs 22388: YES Brier ask 0.1531, ensemble 0.1558, loo 0.1554; log-loss ask 0.4705, ensemble 0.4768.

Ladder residual bins (mid - leave-one-rung-out implied):
- (-1.0, -0.05]: n=1076 hit=0.4331 mid=0.4290 loo=0.5057 YES EV=-0.0213 NO EV=-0.0293
- (-0.05, -0.02]: n=2866 hit=0.4316 mid=0.4344 loo=0.4659 YES EV=-0.0235 NO EV=-0.0177
- (-0.02, 0.02]: n=11949 hit=0.3315 mid=0.3325 loo=0.3322 YES EV=-0.0195 NO EV=-0.0171
- (0.02, 0.05]: n=2705 hit=0.4791 mid=0.4865 loo=0.4545 YES EV=-0.0286 NO EV=-0.0138
- (0.05, 1.0]: n=1768 hit=0.6505 mid=0.6527 loo=0.5421 YES EV=-0.0255 NO EV=-0.0214

## Stage C — strategies (real Kalshi asks + fee 0.07*P*(1-P))
| strategy | status | n all | EV all | n WF | EV WF | t WF | n fwd | W/L fwd | EV fwd | t fwd | Bonf p | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RT01_yes_10_35_ens_edge2 | REJECT | 1670 | -0.0109 | 1165 | -0.0118 | -1.18 | 505 | 117/388 | -0.0088 | -0.59 | 1.0000 | 0.9990 |
| RT02_yes_10_35_ens_edge4 | REJECT | 1018 | -0.0086 | 773 | -0.0087 | -0.56 | 245 | 60/185 | -0.0085 | -0.25 | 1.0000 | 0.9990 |
| RT03_yes_10_35_loo_edge3 | REJECT | 640 | -0.0209 | 388 | -0.0293 | -2.32 | 252 | 49/203 | -0.0080 | -0.34 | 1.0000 | 0.9990 |
| RT04_yes_10_35_loo_edge5 | REJECT | 282 | -0.0308 | 160 | -0.0303 | -1.37 | 122 | 24/98 | -0.0313 | -2.27 | 1.0000 | 0.9990 |
| RT05_yes_10_35_ens2_highdisp | REJECT | 900 | -0.0122 | 599 | -0.0079 | -0.74 | 301 | 65/236 | -0.0206 | -0.90 | 1.0000 | 0.9990 |
| RT06_yes_10_35_xgb_edge3 | REJECT | 1461 | -0.0160 | 961 | -0.0135 | -1.19 | 500 | 108/392 | -0.0209 | -1.56 | 1.0000 | 0.9990 |
| RT07_yes_10_35_nn_edge3 | REJECT | 1767 | -0.0163 | 1354 | -0.0149 | -1.46 | 413 | 92/321 | -0.0207 | -1.37 | 1.0000 | 0.9990 |
| RT08_yes_10_35_cat_edge3 | REJECT | 1235 | -0.0128 | 846 | -0.0117 | -0.80 | 389 | 89/300 | -0.0152 | -0.96 | 1.0000 | 0.9990 |
| RT09_yes_10_35_all | REJECT | 9741 | -0.0264 | 6859 | -0.0218 | -6.23 | 2882 | 502/2380 | -0.0374 | -6.74 | 1.0000 | 0.9990 |
| RT10_yes_lt10_ens_edge2 | PAPER_LEAD | 225 | 0.0106 | 178 | -0.0118 | -0.68 | 47 | 8/39 | 0.0955 | 1.21 | 1.0000 | 0.8545 |
| SF11_no_safe_ens_edge2 | PAPER_LEAD | 364 | -0.0053 | 268 | -0.0207 | -0.97 | 96 | 20/76 | 0.0377 | 1.10 | 1.0000 | 0.8545 |
| SF12_no_safe_ens_edge3 | PAPER_LEAD | 280 | -0.0062 | 223 | -0.0194 | -0.71 | 57 | 13/44 | 0.0454 | 0.69 | 1.0000 | 0.8545 |
| SF13_no_safe_loo_rich3 | REJECT | 1073 | -0.0162 | 703 | -0.0170 | -1.81 | 370 | 47/323 | -0.0147 | -1.91 | 1.0000 | 0.9990 |
| SF14_no_safe_ens2_minvol | PAPER_LEAD | 246 | -0.0007 | 177 | -0.0308 | -1.21 | 69 | 17/52 | 0.0763 | 1.90 | 1.0000 | 0.8545 |
| SF15_no_safe_ens2_dud | PAPER_LEAD | 95 | 0.0003 | 70 | -0.0220 | -0.60 | 25 | 6/19 | 0.0628 | 0.75 | 1.0000 | 0.8545 |
| SF16_no_safe_all | REJECT | 3631 | -0.0249 | 2426 | -0.0291 | -3.65 | 1205 | 156/1049 | -0.0165 | -1.86 | 1.0000 | 0.9990 |
| SF17_no_safe85_ens_edge2 | PAPER_LEAD | 206 | -0.0131 | 156 | -0.0252 | -0.91 | 50 | 8/42 | 0.0245 | 0.44 | 1.0000 | 0.9458 |
| SF18_no_safe_b2b_ens_edge1 | REJECT | 44 | -0.0142 | 12 | -0.0392 | -0.36 | 32 | 5/27 | -0.0048 | -0.19 | 1.0000 | 0.9990 |
| MR19_yes_mid_loo3 | PAPER_LEAD | 466 | -0.0197 | 296 | -0.0468 | -1.62 | 170 | 94/76 | 0.0274 | 0.68 | 1.0000 | 0.8545 |
| MR20_yes_mid_loo5 | PAPER_LEAD | 239 | 0.0015 | 146 | -0.0331 | -1.21 | 93 | 53/40 | 0.0556 | 1.15 | 1.0000 | 0.8545 |
| MR21_no_mid_loo3 | REJECT | 888 | -0.0185 | 533 | -0.0226 | -1.29 | 355 | 183/172 | -0.0124 | -0.43 | 1.0000 | 0.9990 |
| MR22_no_mid_loo5 | REJECT | 488 | -0.0178 | 297 | 0.0024 | 0.10 | 191 | 88/103 | -0.0493 | -1.39 | 1.0000 | 0.9990 |
| MR23_yes_mid_ens3 | REJECT | 1606 | -0.0328 | 1043 | -0.0270 | -1.61 | 563 | 266/297 | -0.0434 | -3.79 | 1.0000 | 0.9990 |
| MR24_no_mid_ens3 | PAPER_LEAD | 1724 | -0.0061 | 1219 | -0.0131 | -1.08 | 505 | 282/223 | 0.0109 | 0.40 | 1.0000 | 0.9458 |
| MR25_yes_upper_loo3 | REJECT | 405 | -0.0072 | 257 | -0.0040 | -0.30 | 148 | 102/46 | -0.0127 | -0.35 | 1.0000 | 0.9990 |
| MR26_no_upper_loo3 | REJECT | 607 | -0.0352 | 376 | -0.0550 | -2.43 | 231 | 77/154 | -0.0030 | -0.14 | 1.0000 | 0.9990 |
| MR27_yes_mid_ens3_loo3 | PAPER_LEAD | 139 | 0.0400 | 90 | 0.0303 | 0.44 | 49 | 29/20 | 0.0579 | 1.02 | 1.0000 | 0.8545 |
| MR28_no_mid_ens3_loo3 | PAPER_LEAD | 257 | -0.0103 | 189 | -0.0205 | -0.57 | 68 | 38/30 | 0.0181 | 0.28 | 1.0000 | 0.9796 |
| LM29_middle_adj_cost_le100 | REJECT | 0 | NA | 0 | NA | NA | 0 | 0/0 | NA | NA | NA | NA |
| LM30_middle_adj_cost_le102 | REJECT | 2 | -0.0127 | 2 | -0.0127 | NA | 0 | 0/0 | NA | NA | NA | NA |
| LM31_middle_adj_cost_le105 | PAPER_LEAD | 112 | 0.0053 | 79 | -0.0133 | -0.78 | 33 | 3/30 | 0.0498 | 0.95 | 1.0000 | 0.8545 |
| LM32_middle_any_cost_le102 | REJECT | 2 | -0.0127 | 2 | -0.0127 | NA | 0 | 0/0 | NA | NA | NA | NA |
| LM33_middle_any_cost_le105 | PAPER_LEAD | 116 | 0.0126 | 81 | -0.0137 | -0.84 | 35 | 4/31 | 0.0736 | 1.10 | 1.0000 | 0.8545 |
| LM34_middle_any_cost_le110 | REJECT | 777 | -0.0260 | 526 | -0.0325 | -5.70 | 251 | 15/236 | -0.0124 | -1.54 | 1.0000 | 0.9990 |
| LM35_middle_adj_cheapest_per_ladder | REJECT | 8042 | -0.0387 | 5667 | -0.0340 | -6.44 | 2375 | 369/2006 | -0.0498 | -7.27 | 1.0000 | 0.9990 |

## Monte Carlo: 49333979 GPU trials completed (requested 6000000) on cuda
- RT01_yes_10_35_ens_edge2: n=1670 boot mean -0.0104 p05 -0.0225 p95 0.0045 P(EV>0) 0.105 dd p95 28.467
- RT02_yes_10_35_ens_edge4: n=1018 boot mean -0.0077 p05 -0.0289 p95 0.0173 P(EV>0) 0.264 dd p95 22.425
- RT03_yes_10_35_loo_edge3: n=640 boot mean -0.0204 p05 -0.0383 p95 0.0009 P(EV>0) 0.056 dd p95 18.954
- RT04_yes_10_35_loo_edge5: n=282 boot mean -0.0297 p05 -0.0501 p95 -0.0056 P(EV>0) 0.026 dd p95 10.948
- RT05_yes_10_35_ens2_highdisp: n=900 boot mean -0.0118 p05 -0.0299 p95 0.0042 P(EV>0) 0.120 dd p95 17.289
- RT06_yes_10_35_xgb_edge3: n=1461 boot mean -0.0153 p05 -0.0287 p95 -0.0018 P(EV>0) 0.039 dd p95 30.660
- RT07_yes_10_35_nn_edge3: n=1767 boot mean -0.0160 p05 -0.0296 p95 -0.0012 P(EV>0) 0.042 dd p95 37.312
- RT08_yes_10_35_cat_edge3: n=1235 boot mean -0.0126 p05 -0.0302 p95 0.0063 P(EV>0) 0.133 dd p95 26.794
- RT09_yes_10_35_all: n=9741 boot mean -0.0264 p05 -0.0321 p95 -0.0208 P(EV>0) 0.000 dd p95 261.182
- RT10_yes_lt10_ens_edge2: n=225 boot mean 0.0119 p05 -0.0215 p95 0.0495 P(EV>0) 0.697 dd p95 4.655
- SF11_no_safe_ens_edge2: n=364 boot mean -0.0025 p05 -0.0344 p95 0.0311 P(EV>0) 0.449 dd p95 8.465
- SF12_no_safe_ens_edge3: n=280 boot mean -0.0014 p05 -0.0431 p95 0.0476 P(EV>0) 0.453 dd p95 9.197
- SF13_no_safe_loo_rich3: n=1073 boot mean -0.0161 p05 -0.0265 p95 -0.0051 P(EV>0) 0.009 dd p95 20.723
- SF14_no_safe_ens2_minvol: n=246 boot mean 0.0027 p05 -0.0387 p95 0.0501 P(EV>0) 0.516 dd p95 7.770
- SF15_no_safe_ens2_dud: n=95 boot mean 0.0028 p05 -0.0478 p95 0.0630 P(EV>0) 0.492 dd p95 4.031
- SF16_no_safe_all: n=3631 boot mean -0.0249 p05 -0.0368 p95 -0.0144 P(EV>0) 0.000 dd p95 95.699
- SF17_no_safe85_ens_edge2: n=206 boot mean -0.0083 p05 -0.0513 p95 0.0463 P(EV>0) 0.367 dd p95 9.136
- SF18_no_safe_b2b_ens_edge1: n=44 boot mean -0.0216 p05 -0.1176 p95 0.0460 P(EV>0) 0.371 dd p95 1.832
- MR19_yes_mid_loo3: n=466 boot mean -0.0185 p05 -0.0580 p95 0.0239 P(EV>0) 0.205 dd p95 19.634
- MR20_yes_mid_loo5: n=239 boot mean 0.0044 p05 -0.0351 p95 0.0475 P(EV>0) 0.551 dd p95 7.533
- MR21_no_mid_loo3: n=888 boot mean -0.0199 p05 -0.0532 p95 0.0078 P(EV>0) 0.130 dd p95 26.890
- MR22_no_mid_loo5: n=488 boot mean -0.0198 p05 -0.0474 p95 0.0056 P(EV>0) 0.099 dd p95 14.209
- MR23_yes_mid_ens3: n=1606 boot mean -0.0319 p05 -0.0488 p95 -0.0130 P(EV>0) 0.003 dd p95 61.003
- MR24_no_mid_ens3: n=1724 boot mean -0.0060 p05 -0.0240 p95 0.0117 P(EV>0) 0.294 dd p95 29.658
- MR25_yes_upper_loo3: n=405 boot mean -0.0051 p05 -0.0364 p95 0.0254 P(EV>0) 0.390 dd p95 9.452
- MR26_no_upper_loo3: n=607 boot mean -0.0325 p05 -0.0624 p95 0.0011 P(EV>0) 0.055 dd p95 29.116
- MR27_yes_mid_ens3_loo3: n=139 boot mean 0.0396 p05 -0.0352 p95 0.1082 P(EV>0) 0.834 dd p95 5.655
- MR28_no_mid_ens3_loo3: n=257 boot mean -0.0088 p05 -0.0660 p95 0.0419 P(EV>0) 0.410 dd p95 11.581
- LM31_middle_adj_cost_le105: n=112 boot mean 0.0063 p05 -0.0219 p95 0.0398 P(EV>0) 0.599 dd p95 2.288
- LM33_middle_any_cost_le105: n=116 boot mean 0.0137 p05 -0.0197 p95 0.0546 P(EV>0) 0.698 dd p95 2.376
- LM34_middle_any_cost_le110: n=777 boot mean -0.0259 p05 -0.0345 p95 -0.0175 P(EV>0) 0.000 dd p95 21.836
- LM35_middle_adj_cheapest_per_ladder: n=8042 boot mean -0.0387 p05 -0.0466 p95 -0.0308 P(EV>0) 0.000 dd p95 320.263

## Notes
- Prices are recorded pregame Kalshi snapshot yes/no bids and asks only; no fabricated quotes and no fs_parlay_legs prices.
- Guaranteed ladder arbitrage is YES(k_low)_ask + NO(k_high)_ask + fees < 1.00 (pays $1 normally and $2 inside the middle). YES(k_high)+NO(k_low) is the short-middle and is not guaranteed.
- Ladder middle = buy YES(k_low) and NO(k_high); payoff $2 if k_low <= stat < k_high else $1. Strategy middles use each ladder's decision snapshot.
- Decision snapshot = latest pregame snapshot with >= 30 minutes to tip, else latest available.
- Leave-one-rung-out survival fit chooses among Poisson, negative binomial (Gamma-Poisson) and zero-inflated Poisson on the player's other rungs using midpoint probabilities.
- Historical player features use only box-score games strictly before the game date.
- Outcomes settled from NBA/NHL box scores (DNP = void, excluded); recorded graded results used only when box mapping fails.
- Walk-forward expanding date blocks; model strategies evaluated only on out-of-sample folds.
- Monte Carlo = GPU date-cluster bootstrap and date-order drawdown permutations of real settled bets.
- Middle wins/losses counted by pnl > 0 / <= 0.
- No LightGBM. Research/paper only; no bets placed.
