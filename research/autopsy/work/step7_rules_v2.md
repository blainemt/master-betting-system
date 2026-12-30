| rule | split | tickets | actual wins kept | rescued | still lost | unknown (counted as loss) | no ticket (<2 legs) | median legs after | median implied mult after | actual P&L $ | counterfactual P&L $ (rescued paid at fair product of leg prices) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline (as placed) | train | 604 | 12 | 0 | 586 | 0 | 0 | 30.0 | 235x | -865.20 | -865.20 |
| baseline (as placed) | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 62 | 289x | -149.09 | -149.09 |
| baseline (as placed) | all | 655 | 12 | 0 | 637 | 0 | 0 | 33 | 254x | -1014.29 | -1014.29 |
| R01 drop legs priced < 90% | train | 604 | 10 | 101 | 353 | 0 | 140 | 18.0 | 4x | -865.20 | -368.76 |
| R01 drop legs priced < 90% | holdout | 51 | 0 | 1 | 35 | 9 | 6 | 63 | 139x | -149.09 | -203.79 |
| R01 drop legs priced < 90% | all | 655 | 10 | 102 | 388 | 9 | 146 | 19 | 4x | -1014.29 | -572.54 |
| R04 drop live legs | train | 604 | 11 | 4 | 558 | 0 | 31 | 28 | 190x | -865.20 | -942.47 |
| R04 drop live legs | holdout | 51 | 0 | 0 | 48 | 3 | 0 | 53 | 123x | -149.09 | -243.97 |
| R04 drop live legs | all | 655 | 11 | 4 | 606 | 3 | 31 | 30.0 | 179x | -1014.29 | -1186.45 |
| R05 drop NBA PRA props | train | 604 | 12 | 1 | 583 | 0 | 8 | 29.0 | 220x | -865.20 | -1010.27 |
| R05 drop NBA PRA props | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 60 | 251x | -149.09 | -243.97 |
| R05 drop NBA PRA props | all | 655 | 12 | 1 | 634 | 0 | 8 | 32 | 228x | -1014.29 | -1254.24 |
| R06 drop NFL yardage/TD/pass-TD props | train | 604 | 10 | 7 | 545 | 0 | 42 | 27.0 | 176x | -865.20 | -807.35 |
| R06 drop NFL yardage/TD/pass-TD props | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 57 | 186x | -149.09 | -243.97 |
| R06 drop NFL yardage/TD/pass-TD props | all | 655 | 10 | 7 | 596 | 0 | 42 | 30 | 178x | -1014.29 | -1051.33 |
| R07 drop CBB totals | train | 604 | 12 | 4 | 581 | 0 | 7 | 28 | 174x | -865.20 | -961.73 |
| R07 drop CBB totals | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 53 | 175x | -149.09 | -243.97 |
| R07 drop CBB totals | all | 655 | 12 | 4 | 632 | 0 | 7 | 30.0 | 174x | -1014.29 | -1205.71 |
| R12 model_p >= side_ask gate | train | 604 | 8 | 13 | 554 | 0 | 29 | 22 | 79x | -865.20 | 85.74 |
| R12 model_p >= side_ask gate | holdout | 51 | 0 | 1 | 46 | 1 | 3 | 40.0 | 60x | -149.09 | -215.18 |
| R12 model_p >= side_ask gate | all | 655 | 8 | 14 | 600 | 1 | 32 | 24 | 77x | -1014.29 | -129.44 |
| R14 drop YES NBA props L5 min < 25 | train | 604 | 11 | 8 | 576 | 0 | 9 | 29 | 162x | -865.20 | -553.17 |
| R14 drop YES NBA props L5 min < 25 | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 56 | 177x | -149.09 | -243.97 |
| R14 drop YES NBA props L5 min < 25 | all | 655 | 11 | 8 | 627 | 0 | 9 | 31.0 | 162x | -1014.29 | -797.14 |
| R15 drop YES NBA props bench (start rate < 0.5) | train | 604 | 12 | 2 | 584 | 0 | 6 | 29.0 | 159x | -865.20 | -715.13 |
| R15 drop YES NBA props bench (start rate < 0.5) | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 58 | 232x | -149.09 | -243.97 |
| R15 drop YES NBA props bench (start rate < 0.5) | all | 655 | 12 | 2 | 635 | 0 | 6 | 31 | 168x | -1014.29 | -959.10 |
| R19 drop same-player AST+REB stacks | train | 604 | 12 | 2 | 584 | 0 | 6 | 29.0 | 188x | -865.20 | -971.60 |
| R19 drop same-player AST+REB stacks | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 57 | 172x | -149.09 | -243.97 |
| R19 drop same-player AST+REB stacks | all | 655 | 12 | 2 | 635 | 0 | 6 | 31 | 179x | -1014.29 | -1215.58 |
| R18 drop all same-player multi-stat stacks | train | 604 | 12 | 17 | 569 | 0 | 6 | 25.0 | 142x | -865.20 | 3654.01 |
| R18 drop all same-player multi-stat stacks | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 48 | 113x | -149.09 | -243.97 |
| R18 drop all same-player multi-stat stacks | all | 655 | 12 | 17 | 620 | 0 | 6 | 26 | 136x | -1014.29 | 3410.04 |
| R23 drop legs with no recorded price | train | 604 | 8 | 1 | 441 | 0 | 154 | 34.0 | 232x | -865.20 | -232.90 |
| R23 drop legs with no recorded price | holdout | 51 | 0 | 0 | 51 | 0 | 0 | 62 | 304x | -149.09 | -243.97 |
| R23 drop legs with no recorded price | all | 655 | 8 | 1 | 492 | 0 | 154 | 35 | 254x | -1014.29 | -476.88 |
| C1 = R01+R04+R05+R06+R07 | train | 604 | 7 | 109 | 296 | 0 | 192 | 16.0 | 3x | -865.20 | -138.99 |
| C1 = R01+R04+R05+R06+R07 | holdout | 51 | 0 | 1 | 32 | 10 | 8 | 43 | 35x | -149.09 | -194.83 |
| C1 = R01+R04+R05+R06+R07 | all | 655 | 7 | 110 | 328 | 10 | 200 | 16 | 4x | -1014.29 | -333.82 |
| C4 = C1 + R19 | train | 604 | 7 | 114 | 290 | 0 | 193 | 15 | 3x | -865.20 | -41.06 |
| C4 = C1 + R19 | holdout | 51 | 0 | 5 | 28 | 10 | 8 | 43 | 27x | -149.09 | 618.99 |
| C4 = C1 + R19 | all | 655 | 7 | 119 | 318 | 10 | 201 | 16.0 | 3x | -1014.29 | 577.93 |
| C6 = C4 + R15 | train | 604 | 7 | 112 | 288 | 0 | 197 | 14 | 3x | -865.20 | -62.58 |
| C6 = C4 + R15 | holdout | 51 | 0 | 5 | 28 | 10 | 8 | 38 | 19x | -149.09 | 213.32 |
| C6 = C4 + R15 | all | 655 | 7 | 117 | 316 | 10 | 205 | 16.0 | 3x | -1014.29 | 150.75 |