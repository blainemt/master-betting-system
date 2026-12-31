| Sport | Univ | ID | Rule | Dir | Discovery n / hit / price (edge) | Fold stability | BH q | Holdout n / hit / price (edge) | Verdict |
|---|---|---|---|---|---|---|---:|---|---|
| NFL | U1 | R3-U1-06 | `live=pregame & side=no & price>=0.90 & prot=false` | KEEP [pre-reg RT] | 88 / 97.73% / 92.62% (+5.10pp) | 3/3 | 0.004 | 1 / 100.00% / 94.00% (+6.00pp) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U1 | R3-U1-07 | `live=pregame & side=no & price>=0.90 & n_tickets>=2` | KEEP | 29 / 96.55% / 92.00% (+4.55pp) | 1/1 | 0.019 | not scored | **NOT CONFIRMED (not frozen)** |
| NFL | U1 | R3-U1-08 | `live=pregame & side=no & price>=0.90 & model_p present` | KEEP | 48 / 97.92% / 92.69% (+5.23pp) | 1/2 | 0.004 | not scored | **NOT CONFIRMED (not frozen)** |
| NFL | U1 | R3-U1-09 | `live=pregame & side=no & price>=0.90 & mtype=prop` | KEEP | 81 / 97.53% / 92.78% (+4.75pp) | 2/2 | 0.004 | 0 / — / — (no holdout rows) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U1 | R3-U1-11 | `prot=true & live=pregame & price>=0.90` | AVOID [pre-reg RT] | 42 / 80.95% / 91.43% (-10.48pp) | 1/1 | 0.235 | 8 / 100.00% / 92.75% (+7.25pp) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U1 | R3-U1-12 | `prot=true & live=not_pregame` | AVOID [pre-reg RT] | 54 / 72.22% / 86.13% (-13.91pp) | 2/2 | 0.064 | 4 / 100.00% / 92.50% (+7.50pp) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U1 | R3-U1-13 | `prot=true & mtype=prop_recyds & price<0.90` | AVOID | 33 / 63.64% / 85.21% (-21.58pp) | 2/2 | 0.041 | 7 / 71.43% / 87.14% (-15.71pp) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U1 | R3-U1-14 | `live=pregame & side=no & price=0.90-0.92` | KEEP [pre-reg RT] | 41 / 97.56% / 91.10% (+6.46pp) | 3/3 | 0.004 | 0 / — / — (no holdout rows) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U1 | R3-U1-15 | `live=pregame & side=no & price>=0.93` | KEEP [pre-reg RT] | 47 / 97.87% / 93.96% (+3.91pp) | 2/2 | 0.004 | 1 / 100.00% / 94.00% (+6.00pp) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U1 | R3-U1-16 | `side=no & prot=false & price>=0.90` | KEEP [pre-reg RT] | 141 / 93.62% / 92.49% (+1.13pp) | 3/3 | 0.645 | 3 / 100.00% / 93.33% (+6.67pp) | **INCONCLUSIVE (holdout n<10)** |
| NFL | U2 | R3-U2-01 | `series=KXNFLRECYDS & side=yes & quote_time>20m` | KEEP | 50 / 96.00% / 86.70% (+9.30pp) | 3/3 | 0.019 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-02 | `series=KXNFLRECYDS & side=yes & quote_time>=15m` | KEEP | 112 / 92.86% / 86.96% (+5.90pp) | 2/3 | 0.091 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-04 | `series=KXNFLRECYDS & side=yes & ask<=0.89 & quote_time>=20m` | KEEP | 67 / 94.03% / 86.54% (+7.49pp) | 2/3 | 0.052 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-05 | `series=KXNFLRECYDS & side=yes & quote_time>=20m & quote_width<=1c` | KEEP | 52 / 94.23% / 86.75% (+7.48pp) | 3/3 | 0.089 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-06 | `series=KXNFLRECYDS & side=yes & quote_time>=20m & month>=Nov` | KEEP | 43 / 100.00% / 86.88% (+13.12pp) | 2/2 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-08 | `series=KXNFLPASSYDS & side=yes & quote_time>20m` | KEEP | 46 / 95.65% / 88.46% (+7.20pp) | 2/2 | 0.089 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-09 | `series=KXNFLPASSYDS & side=yes & quote_time>=15m` | KEEP | 89 / 96.63% / 88.37% (+8.26pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-12 | `series=KXNFLPASSYDS & side=yes & quote_time>=20m & ask<=0.90` | KEEP | 52 / 96.15% / 87.56% (+8.60pp) | 2/2 | 0.023 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-14 | `leg_type=player_yes & quote_time>=20m` | KEEP | 325 / 92.00% / 88.12% (+3.88pp) | 3/3 | 0.076 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-15 | `leg_type=player_yes & quote_time>=20m & quote_width<=1c` | KEEP | 250 / 92.00% / 88.04% (+3.96pp) | 3/3 | 0.089 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-17 | `quote_at_30m & side=no` | AVOID | 455 / 87.69% / 90.93% (-3.24pp) | 3/3 | 0.028 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-19 | `quote_at_30m & side=no & ask>=0.91` | AVOID | 270 / 90.37% / 93.20% (-2.83pp) | 3/3 | 0.052 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-20 | `quote_at_30m & ask>=0.91` | AVOID | 282 / 90.78% / 93.13% (-2.35pp) | 3/3 | 0.099 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U2 | R3-U2-37 | `game_legs>=70 & side=yes` | KEEP | 465 / 91.40% / 88.08% (+3.32pp) | 3/3 | 0.064 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-01 | `rest<=6d & side=no` | AVOID | 202 / 74.26% / 83.97% (-9.72pp) | 3/3 | 0.008 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-02 | `rest=7d & side=no` | AVOID | 967 / 72.70% / 84.07% (-11.37pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-03 | `abs_spread<=3 & side=yes` | AVOID | 176 / 75.00% / 83.48% (-8.48pp) | 3/3 | 0.022 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-04 | `abs_spread>=7 & side=no` | AVOID | 346 / 73.41% / 84.04% (-10.63pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-06 | `wind<=5 & side=no` | AVOID | 871 / 72.56% / 84.22% (-11.65pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-07 | `wind>10 & side=no` | AVOID | 230 / 76.96% / 84.07% (-7.11pp) | 3/3 | 0.042 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-08 | `temp<=50 & side=no` | AVOID | 212 / 75.00% / 84.17% (-9.17pp) | 3/3 | 0.023 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-09 | `role_snap=mid & side=no` | AVOID | 475 / 71.79% / 83.97% (-12.18pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-10 | `role_route=high & side=no` | AVOID | 476 / 72.69% / 84.03% (-11.34pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-11 | `role_wopr=high & side=yes` | AVOID | 229 / 75.98% / 83.55% (-7.57pp) | 3/3 | 0.030 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-12 | `role_ewm5_usage=high & side=no` | AVOID | 426 / 74.18% / 84.26% (-10.08pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-13 | `alt_dist<=2 & side=no` | AVOID | 548 / 73.72% / 83.98% (-10.26pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-14 | `alt_dist>10 & side=no` | AVOID | 850 / 73.29% / 84.19% (-10.90pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-15 | `implied>=24.5 & side=no` | AVOID | 314 / 74.84% / 83.92% (-9.08pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
| NFL | U3 | R3-U3-16 | `line_vs_modal<=1 & side=yes` | AVOID | 446 / 75.56% / 83.44% (-7.88pp) | 3/3 | 0.004 | not scored | **INCONCLUSIVE (no holdout rows)** |
