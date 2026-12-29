# FBQ-642: NCAAB Shot-Diet Geometry — High-3PA Variance Shooters vs Paint-Packing Defenses -> Fat-Tail Alt-Spread & Alt-Total Dispersion

Seed=6422026 B=2000 study=FBQ-642 (research only, zero live wiring)

## 1. Data & Fixed Split

- Historical NCAAB causal games: rows=18800, seasons={'2023-24': 5345, '2024-25': 5687, '2025-26': 5643, '2026-27': 2125}, closing matched=18800, F1 train=2023-24 -> test=2024-25, F2 train=2023-24..2024-25 -> test=2025-26; zero gid overlap.
- F3 real Kalshi NCAAB TOTAL/SPREAD: settled tickers=12663 over 19 ET dates; ticker-sides=25326; valid joined rows=12427 over 19 ET dates / 676 games; outcome agreement=0.9924; gates dates>=15=True legs>=23k=True.
- Global quote_time_log+results coverage: {'settled_tickers': 30253, 'et_dates': 20, 'gate_15_dates_23k_legs': True}; Nov 28-29 excluded; ET slate_date joins (UTC -> America/New_York); translated_main_fair rows used=0.
- Real-vig audit (fs_parlay_legs NCAAB): price_source=[{'price_source': 'book_game_contract', 'n': 68286, 'fair': 0.4999999959370463, 'ask': 0.5256312375510331, 'vig': 0.025631241613986843, 'fair_eq_ask': 0.0}]; translated_main_fair used=0.

## 2. Variance-Lift Quantification (high vs low 3PA shot-diet cohorts)

Empirical residual variance ratio (top tercile vs bottom tercile of pregame `three_pa_match`; residual centered on closing line):

| fold | market | n_hi | n_lo | sd_hi | sd_lo | var_ratio_hi/lo | CI |
|---|---|---|---|---|---|---|---|
| F1 | total | 1732 | 1732 | 16.378 | 16.053 | 1.0410 | [0.9611, 1.1307] |
| F1 | spread | 1732 | 1732 | 11.382 | 10.781 | 1.1146 | [1.0378, 1.2099] |
| F2 | total | 1712 | 1712 | 17.009 | 16.633 | 1.0458 | [0.9692, 1.1326] |
| F2 | spread | 1712 | 1712 | 11.833 | 10.539 | 1.2607 | [1.1766, 1.3633] |
| F3 | total | 225 | 225 | 17.058 | 16.244 | 1.1027 | [0.8869, 1.3827] |
| F3 | spread | 225 | 225 | 11.932 | 11.465 | 1.0832 | [0.9064, 1.3204] |

## 3. Historical F1/F2 Expanding WF (alt-rung Brier/log-loss vs B1_market_close)

Baseline `B1_market_close` = closing-line-centered constant-sigma Student-t fit on the training fold; model = heteroscedastic Student-t with sigmoid-free log-linear sigma on causal features; alt-rung grid deltas = [-10, -8, -6, -4, -2, 0, 2, 4, 6, 8, 10] points around the closing total/spread line; gid/ET-date clustered B=2000 bootstrap; BH/Holm across all formal cells.

| fold | market | spec | metric | n_rows | delta(model-B1) | CI_gid | p_gid | q_BH | CI_date | p_date |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | total | SHOT_DIET | brier | 57167 | 0.000013 | [-0.0000, 0.0000] | 0.7961 | 0.9915 | [-0.0000, 0.0000] | 0.7661 |
| F1 | total | SHOT_DIET | logloss | 57167 | 0.000033 | [-0.0000, 0.0001] | 0.8056 | 0.9915 | [-0.0000, 0.0001] | 0.8126 |
| F1 | total | PAINT_PACK | brier | 57167 | 0.000044 | [-0.0000, 0.0001] | 0.9735 | 0.9915 | [0.0000, 0.0001] | 0.9860 |
| F1 | total | PAINT_PACK | logloss | 57167 | 0.000103 | [-0.0000, 0.0002] | 0.9685 | 0.9915 | [0.0000, 0.0002] | 0.9860 |
| F1 | total | FOUL_DISCIPLINE | brier | 57167 | -0.000024 | [-0.0001, 0.0000] | 0.2429 | 0.9915 | [-0.0001, 0.0000] | 0.2249 |
| F1 | total | FOUL_DISCIPLINE | logloss | 57167 | -0.000059 | [-0.0002, 0.0001] | 0.2199 | 0.9915 | [-0.0002, 0.0001] | 0.2179 |
| F1 | total | TEMPO | brier | 57167 | -0.000026 | [-0.0001, 0.0000] | 0.2509 | 0.9915 | [-0.0001, 0.0000] | 0.2344 |
| F1 | total | TEMPO | logloss | 57167 | -0.000061 | [-0.0002, 0.0001] | 0.2304 | 0.9915 | [-0.0002, 0.0001] | 0.2079 |
| F1 | total | SHOT_PAINT_INTERACTION | brier | 57167 | 0.000060 | [0.0000, 0.0001] | 0.9940 | 0.9940 | [0.0000, 0.0001] | 0.9965 |
| F1 | total | SHOT_PAINT_INTERACTION | logloss | 57167 | 0.000142 | [0.0000, 0.0003] | 0.9930 | 0.9940 | [0.0000, 0.0002] | 0.9965 |
| F1 | total | T2735U_CREATIVE | brier | 57167 | -0.000033 | [-0.0001, 0.0001] | 0.2219 | 0.9915 | [-0.0001, 0.0001] | 0.2134 |
| F1 | total | T2735U_CREATIVE | logloss | 57167 | -0.000080 | [-0.0003, 0.0001] | 0.2199 | 0.9915 | [-0.0003, 0.0001] | 0.2234 |
| F1 | total | FULL | brier | 57167 | 0.000004 | [-0.0001, 0.0001] | 0.5387 | 0.9915 | [-0.0001, 0.0001] | 0.5387 |
| F1 | total | FULL | logloss | 57167 | 0.000010 | [-0.0002, 0.0003] | 0.5487 | 0.9915 | [-0.0003, 0.0002] | 0.5437 |
| F1 | spread | SHOT_DIET | brier | 57167 | 0.000024 | [-0.0000, 0.0001] | 0.8516 | 0.9915 | [-0.0000, 0.0001] | 0.8451 |
| F1 | spread | SHOT_DIET | logloss | 57167 | 0.000066 | [-0.0001, 0.0002] | 0.8651 | 0.9915 | [-0.0001, 0.0002] | 0.8396 |
| F1 | spread | PAINT_PACK | brier | 57167 | 0.000026 | [-0.0000, 0.0001] | 0.8861 | 0.9915 | [-0.0000, 0.0001] | 0.8876 |
| F1 | spread | PAINT_PACK | logloss | 57167 | 0.000066 | [-0.0001, 0.0002] | 0.8771 | 0.9915 | [-0.0000, 0.0002] | 0.8771 |
| F1 | spread | FOUL_DISCIPLINE | brier | 57167 | 0.000074 | [-0.0000, 0.0002] | 0.9685 | 0.9915 | [0.0000, 0.0001] | 0.9755 |
| F1 | spread | FOUL_DISCIPLINE | logloss | 57167 | 0.000199 | [-0.0000, 0.0004] | 0.9710 | 0.9915 | [0.0000, 0.0004] | 0.9785 |
| F1 | spread | TEMPO | brier | 57167 | 0.000029 | [-0.0000, 0.0001] | 0.9345 | 0.9915 | [-0.0000, 0.0001] | 0.9175 |
| F1 | spread | TEMPO | logloss | 57167 | 0.000075 | [-0.0000, 0.0002] | 0.9170 | 0.9915 | [-0.0000, 0.0002] | 0.9130 |
| F1 | spread | SHOT_PAINT_INTERACTION | brier | 57167 | 0.000041 | [-0.0000, 0.0001] | 0.9380 | 0.9915 | [-0.0000, 0.0001] | 0.9400 |
| F1 | spread | SHOT_PAINT_INTERACTION | logloss | 57167 | 0.000107 | [-0.0000, 0.0002] | 0.9300 | 0.9915 | [-0.0000, 0.0003] | 0.9410 |
| F1 | spread | T2735U_CREATIVE | brier | 57167 | 0.000067 | [-0.0000, 0.0002] | 0.9345 | 0.9915 | [-0.0000, 0.0001] | 0.9455 |
| F1 | spread | T2735U_CREATIVE | logloss | 57167 | 0.000166 | [-0.0001, 0.0004] | 0.9065 | 0.9915 | [-0.0001, 0.0004] | 0.9095 |
| F1 | spread | FULL | brier | 57167 | 0.000083 | [-0.0000, 0.0002] | 0.9105 | 0.9915 | [-0.0000, 0.0002] | 0.9440 |
| F1 | spread | FULL | logloss | 57167 | 0.000219 | [-0.0001, 0.0006] | 0.8826 | 0.9915 | [-0.0001, 0.0005] | 0.9355 |
| F2 | total | SHOT_DIET | brier | 56485 | -0.000008 | [-0.0000, 0.0000] | 0.2509 | 0.9915 | [-0.0000, 0.0000] | 0.2624 |
| F2 | total | SHOT_DIET | logloss | 56485 | -0.000020 | [-0.0001, 0.0000] | 0.2494 | 0.9915 | [-0.0001, 0.0000] | 0.2634 |
| F2 | total | PAINT_PACK | brier | 56485 | -0.000014 | [-0.0000, 0.0000] | 0.0965 | 0.9915 | [-0.0000, 0.0000] | 0.1099 |
| F2 | total | PAINT_PACK | logloss | 56485 | -0.000034 | [-0.0001, 0.0000] | 0.0930 | 0.9915 | [-0.0001, 0.0000] | 0.1239 |
| F2 | total | FOUL_DISCIPLINE | brier | 56485 | 0.000052 | [-0.0000, 0.0001] | 0.9530 | 0.9915 | [-0.0000, 0.0001] | 0.9075 |
| F2 | total | FOUL_DISCIPLINE | logloss | 56485 | 0.000128 | [-0.0000, 0.0003] | 0.9490 | 0.9915 | [-0.0000, 0.0003] | 0.9215 |
| F2 | total | TEMPO | brier | 56485 | 0.000028 | [-0.0000, 0.0001] | 0.8116 | 0.9915 | [-0.0000, 0.0001] | 0.7746 |
| F2 | total | TEMPO | logloss | 56485 | 0.000069 | [-0.0001, 0.0002] | 0.8361 | 0.9915 | [-0.0001, 0.0002] | 0.7756 |
| F2 | total | SHOT_PAINT_INTERACTION | brier | 56485 | -0.000011 | [-0.0000, 0.0000] | 0.1594 | 0.9915 | [-0.0000, 0.0000] | 0.1719 |
| F2 | total | SHOT_PAINT_INTERACTION | logloss | 56485 | -0.000027 | [-0.0001, 0.0000] | 0.1409 | 0.9915 | [-0.0001, 0.0000] | 0.1684 |
| F2 | total | T2735U_CREATIVE | brier | 56485 | -0.000021 | [-0.0001, 0.0000] | 0.2844 | 0.9915 | [-0.0001, 0.0001] | 0.3073 |
| F2 | total | T2735U_CREATIVE | logloss | 56485 | -0.000044 | [-0.0002, 0.0001] | 0.3293 | 0.9915 | [-0.0002, 0.0002] | 0.3248 |
| F2 | total | FULL | brier | 56485 | 0.000014 | [-0.0001, 0.0001] | 0.6207 | 0.9915 | [-0.0001, 0.0001] | 0.6017 |
| F2 | total | FULL | logloss | 56485 | 0.000038 | [-0.0002, 0.0002] | 0.6312 | 0.9915 | [-0.0002, 0.0003] | 0.6017 |
| F2 | spread | SHOT_DIET | brier | 56485 | -0.000041 | [-0.0001, 0.0000] | 0.0730 | 0.9915 | [-0.0001, 0.0000] | 0.0640 |
| F2 | spread | SHOT_DIET | logloss | 56485 | -0.000115 | [-0.0002, 0.0000] | 0.0690 | 0.9915 | [-0.0003, 0.0000] | 0.0510 |
| F2 | spread | PAINT_PACK | brier | 56485 | -0.000056 | [-0.0001, -0.0000] | 0.0010 | 0.0825 | [-0.0001, -0.0000] | 0.0020 |
| F2 | spread | PAINT_PACK | logloss | 56485 | -0.000160 | [-0.0003, -0.0001] | 0.0015 | 0.0825 | [-0.0003, -0.0001] | 0.0010 |
| F2 | spread | FOUL_DISCIPLINE | brier | 56485 | 0.000036 | [-0.0000, 0.0001] | 0.8736 | 0.9915 | [-0.0000, 0.0001] | 0.8826 |
| F2 | spread | FOUL_DISCIPLINE | logloss | 56485 | 0.000112 | [-0.0001, 0.0003] | 0.9005 | 0.9915 | [-0.0000, 0.0003] | 0.9130 |
| F2 | spread | TEMPO | brier | 56485 | -0.000061 | [-0.0001, -0.0000] | 0.0090 | 0.2474 | [-0.0001, -0.0000] | 0.0120 |
| F2 | spread | TEMPO | logloss | 56485 | -0.000175 | [-0.0003, -0.0000] | 0.0085 | 0.2474 | [-0.0003, -0.0000] | 0.0120 |
| F2 | spread | SHOT_PAINT_INTERACTION | brier | 56485 | -0.000035 | [-0.0001, 0.0000] | 0.0830 | 0.9915 | [-0.0001, 0.0000] | 0.0525 |
| F2 | spread | SHOT_PAINT_INTERACTION | logloss | 56485 | -0.000098 | [-0.0002, 0.0000] | 0.0735 | 0.9915 | [-0.0002, 0.0000] | 0.0640 |
| F2 | spread | T2735U_CREATIVE | brier | 56485 | -0.000018 | [-0.0001, 0.0001] | 0.3228 | 0.9915 | [-0.0001, 0.0001] | 0.3443 |
| F2 | spread | T2735U_CREATIVE | logloss | 56485 | -0.000052 | [-0.0003, 0.0002] | 0.3348 | 0.9915 | [-0.0003, 0.0002] | 0.3623 |
| F2 | spread | FULL | brier | 56485 | 0.000049 | [-0.0001, 0.0002] | 0.8271 | 0.9915 | [-0.0001, 0.0002] | 0.7926 |
| F2 | spread | FULL | logloss | 56485 | 0.000157 | [-0.0001, 0.0005] | 0.8466 | 0.9915 | [-0.0002, 0.0005] | 0.8221 |

## 4. F3 Dec-2026 Real Kalshi (model vs Kalshi mid; ET slate_date)

| spec | group | n | brier_mid | brier_model | dBrier | CI_gid | p_gid | q_BH | dLogLoss | p_ll |
|---|---|---|---|---|---|---|---|---|---|---|
| SHOT_DIET | ALL | 12427 | 0.11733 | 0.11746 | 0.000128 | [-0.0005, 0.0008] | 0.6447 | 0.9915 | -0.000013 | 0.4983 |
| SHOT_DIET | TOTAL | 6603 | 0.12770 | 0.12795 | 0.000255 | [-0.0005, 0.0011] | 0.7321 | 0.9915 | 0.000340 | 0.6087 |
| SHOT_DIET | SPREAD | 5824 | 0.10558 | 0.10557 | -0.000017 | [-0.0009, 0.0009] | 0.4923 | 0.9915 | -0.000413 | 0.4063 |
| PAINT_PACK | ALL | 12427 | 0.11733 | 0.11741 | 0.000075 | [-0.0005, 0.0007] | 0.6142 | 0.9915 | -0.000170 | 0.4278 |
| PAINT_PACK | TOTAL | 6603 | 0.12770 | 0.12786 | 0.000170 | [-0.0006, 0.0010] | 0.6357 | 0.9915 | 0.000202 | 0.5472 |
| PAINT_PACK | SPREAD | 5824 | 0.10558 | 0.10555 | -0.000033 | [-0.0009, 0.0009] | 0.4573 | 0.9915 | -0.000592 | 0.3523 |
| FOUL_DISCIPLINE | ALL | 12427 | 0.11733 | 0.11750 | 0.000170 | [-0.0004, 0.0008] | 0.6997 | 0.9915 | 0.000153 | 0.5592 |
| FOUL_DISCIPLINE | TOTAL | 6603 | 0.12770 | 0.12804 | 0.000349 | [-0.0004, 0.0012] | 0.7931 | 0.9915 | 0.000971 | 0.7631 |
| FOUL_DISCIPLINE | SPREAD | 5824 | 0.10558 | 0.10555 | -0.000032 | [-0.0009, 0.0009] | 0.4498 | 0.9915 | -0.000774 | 0.3288 |
| TEMPO | ALL | 12427 | 0.11733 | 0.11747 | 0.000136 | [-0.0005, 0.0007] | 0.6557 | 0.9915 | 0.000188 | 0.5947 |
| TEMPO | TOTAL | 6603 | 0.12770 | 0.12797 | 0.000271 | [-0.0005, 0.0011] | 0.7406 | 0.9915 | 0.000813 | 0.7291 |
| TEMPO | SPREAD | 5824 | 0.10558 | 0.10557 | -0.000018 | [-0.0009, 0.0009] | 0.4868 | 0.9915 | -0.000521 | 0.3648 |
| SHOT_PAINT_INTERACTION | ALL | 12427 | 0.11733 | 0.11742 | 0.000084 | [-0.0005, 0.0007] | 0.5877 | 0.9915 | -0.000142 | 0.4658 |
| SHOT_PAINT_INTERACTION | TOTAL | 6603 | 0.12770 | 0.12789 | 0.000192 | [-0.0006, 0.0010] | 0.6707 | 0.9915 | 0.000248 | 0.5547 |
| SHOT_PAINT_INTERACTION | SPREAD | 5824 | 0.10558 | 0.10554 | -0.000039 | [-0.0009, 0.0009] | 0.4743 | 0.9915 | -0.000584 | 0.3538 |
| T2735U_CREATIVE | ALL | 12427 | 0.11733 | 0.11755 | 0.000216 | [-0.0003, 0.0008] | 0.7681 | 0.9915 | 0.000666 | 0.7416 |
| T2735U_CREATIVE | TOTAL | 6603 | 0.12770 | 0.12805 | 0.000354 | [-0.0004, 0.0012] | 0.7921 | 0.9915 | 0.001329 | 0.8456 |
| T2735U_CREATIVE | SPREAD | 5824 | 0.10558 | 0.10564 | 0.000059 | [-0.0008, 0.0009] | 0.5477 | 0.9915 | -0.000085 | 0.4543 |
| FULL | ALL | 12427 | 0.11733 | 0.11764 | 0.000307 | [-0.0003, 0.0009] | 0.8581 | 0.9915 | 0.000943 | 0.7766 |
| FULL | TOTAL | 6603 | 0.12770 | 0.12827 | 0.000573 | [-0.0002, 0.0015] | 0.9025 | 0.9915 | 0.002106 | 0.9295 |
| FULL | SPREAD | 5824 | 0.10558 | 0.10559 | 0.000005 | [-0.0009, 0.0009] | 0.5302 | 0.9915 | -0.000376 | 0.4103 |

## 5. F3 Real-Ask Taker ROI Arms (exact ceil taker fees, real Kalshi asks)

| arm | n | n_games | n_dates | mean_ask | hit_rate | roi_net | CI_gid | p_gid | CI_date | p_date | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| naive_all_yes | 12427 | - | - | 0.4016 | - | -0.0628 | [-0.0925, -0.0329] | 1.0000 | [-0.0900, -0.0220] | 0.9990 | - |
| SHOT_DIET|e>0.0 | 6466 | 673 | 19 | 0.5844 | 0.5923 | -0.0112 | [-0.0373, 0.0121] | 0.8241 | [-0.0440, 0.0137] | 0.8031 | - |
| SHOT_DIET|e>0.02 | 1440 | 478 | 19 | 0.6330 | 0.6500 | 0.0011 | [-0.0447, 0.0434] | 0.4638 | [-0.0599, 0.0614] | 0.4918 | - |
| SHOT_DIET|e>0.05 | 284 | 105 | 17 | 0.5933 | 0.6021 | -0.0134 | [-0.1303, 0.0878] | 0.5922 | [-0.1223, 0.1066] | 0.6057 | - |
| SHOT_PAINT_INTERACTION|e>0.0 | 6448 | 671 | 19 | 0.5808 | 0.5910 | -0.0075 | [-0.0320, 0.0164] | 0.7216 | [-0.0370, 0.0157] | 0.7176 | - |
| SHOT_PAINT_INTERACTION|e>0.02 | 1446 | 476 | 19 | 0.6228 | 0.6376 | -0.0025 | [-0.0472, 0.0430] | 0.5477 | [-0.0610, 0.0533] | 0.5432 | - |
| SHOT_PAINT_INTERACTION|e>0.05 | 271 | 100 | 17 | 0.5858 | 0.5904 | -0.0205 | [-0.1414, 0.0880] | 0.6372 | [-0.1338, 0.1103] | 0.6292 | - |
| T2735U_CREATIVE|e>0.0 | 6368 | 673 | 19 | 0.5743 | 0.5777 | -0.0190 | [-0.0437, 0.0049] | 0.9355 | [-0.0431, 0.0003] | 0.9745 | - |
| T2735U_CREATIVE|e>0.02 | 1445 | 470 | 19 | 0.6309 | 0.6284 | -0.0293 | [-0.0736, 0.0151] | 0.9020 | [-0.0731, 0.0115] | 0.9100 | - |
| T2735U_CREATIVE|e>0.05 | 286 | 109 | 17 | 0.6002 | 0.6154 | -0.0028 | [-0.1123, 0.0983] | 0.5297 | [-0.1076, 0.1089] | 0.5632 | - |
| FULL|e>0.0 | 6779 | 674 | 19 | 0.6015 | 0.6026 | -0.0217 | [-0.0455, 0.0006] | 0.9705 | [-0.0486, -0.0019] | 0.9830 | - |
| FULL|e>0.02 | 1690 | 520 | 19 | 0.6463 | 0.6550 | -0.0110 | [-0.0545, 0.0287] | 0.7111 | [-0.0496, 0.0250] | 0.7376 | - |
| FULL|e>0.05 | 330 | 137 | 19 | 0.6289 | 0.6394 | -0.0101 | [-0.1000, 0.0799] | 0.5802 | [-0.1128, 0.0982] | 0.5912 | - |

## 6. Maker Fill-Conditional Simulation (shadow_sim.parquet; diagnostic)

Rows=3501, games=323, ET dates=10, maker_claim_allowed=False (<15 ET dates -> diagnostic only; no maker ROI/EDGE claim). Fill rule: min future ask <= L (bid or bid+1c), E[y | ask_crosses_bid_pretip] adverse selection reported.

| variant | series | side | n | n_fill | fill_rate | y_all | y_fill | y_unfilled | adverse_vs_unfilled | CI_gid | roi_fill_ceil | p_roi_pos |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bid | KXNCAAMBSPREAD | no | 880 | 129 | 0.1466 | 0.5432 | 0.6279 | 0.5286 | 0.0993 | [-0.0011, 0.1986] | 0.0475 | 0.3008 |
| bid | KXNCAAMBSPREAD | yes | 863 | 117 | 0.1356 | 0.4832 | 0.6068 | 0.4638 | 0.1430 | [0.0160, 0.2645] | 0.1829 | 0.0545 |
| bid | KXNCAAMBTOTAL | no | 887 | 112 | 0.1263 | 0.5445 | 0.3750 | 0.5690 | -0.1940 | [-0.3083, -0.0678] | -0.1489 | 0.8966 |
| bid | KXNCAAMBTOTAL | yes | 871 | 94 | 0.1079 | 0.4753 | 0.5957 | 0.4607 | 0.1350 | [-0.0288, 0.2881] | 0.1417 | 0.1354 |
| bid1c | KXNCAAMBSPREAD | no | 880 | 218 | 0.2477 | 0.5432 | 0.5780 | 0.5317 | 0.0463 | [-0.0395, 0.1300] | -0.0156 | 0.6067 |
| bid1c | KXNCAAMBSPREAD | yes | 863 | 219 | 0.2538 | 0.4832 | 0.5708 | 0.4534 | 0.1174 | [0.0296, 0.2083] | 0.1141 | 0.0625 |
| bid1c | KXNCAAMBTOTAL | no | 887 | 219 | 0.2469 | 0.5445 | 0.4064 | 0.5898 | -0.1834 | [-0.2702, -0.0956] | -0.1059 | 0.8991 |
| bid1c | KXNCAAMBTOTAL | yes | 871 | 161 | 0.1848 | 0.4753 | 0.5342 | 0.4620 | 0.0722 | [-0.0440, 0.1817] | 0.0651 | 0.2469 |

## 7. Creative t2735u Candidate Variables WF Test

`T2735U_CREATIVE` includes player-box 3PA concentration (HHI, top-1 share, starter share, shooter count), 3PA x pace, 3PA x volatility, paint x 3PA, foul x close, foul x pace, chaos (steals+blocks)/poss, turnover/assist rates, offensive rebounds, fast-break/turnover points, close/blowout/rest/B2B flags. See its HIST_ALT and F3 rows above.

## 8. Guardrails (CoS-064)

- translated_main_fair / synthetic zero-vig rows used=0; real-vig NCAAB historical source audited (book_game_contract ask > fair); F3 real Kalshi asks only.
- ET slate_date joins from UTC game_start_utc -> America/New_York; raw UTC date slicing not used; Nov 28-29 excluded; full multi-date quote_time_log + results.jsonl coverage reported.
- Maker-priced diagnostics run through maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched); <15 ET dates -> no maker ROI claim.
- Exact Kalshi ceil taker fees ceil(0.07*p*(1-p)*100)/100; spread <= 0.05; DNP scalar/rows excluded; H29 1.0854 RFQ cut N/A for singles.
- B=2000 game- and ET-date-clustered bootstrap CIs; BH + Holm multiplicity across all formal cells; no SQLite writes; no live wiring/API/secrets/bets/git commit/push.

## 9. Verification

- frozen_evaluator: primary F3 spec=SHOT_PAINT_INTERACTION n=12427 brier_market=0.117333 brier_model=0.117416 brier_skill_vs_market=-0.000713 log_loss=0.380662.
- blind_recompute: result=REPRO_OK_NO_EDGE reproduction_ok=True promotion_edge=FAIL brier_skill_vs_market=-0.000713 split=CLEAN.
- Temp prediction dumps / work caches deleted after verification; only script/JSON/MD/MASTER append remain.

## 10. Verdict

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Historical specs beating B1_market_close on F1&F2 (both clusters, q<=0.05): []; F3 specs beating Kalshi mid: []; matched=[]; F3 real-ask ROI pass arms=0.
- Strict dual-baseline note (Pass 178): historical Kalshi mid is not available locally (quote_time_log starts 2026-12-03), so the mandatory F1/F2 dual-baseline (B1_market_close AND Kalshi mid) gate cannot be certified; strict EDGE=False and DEPLOYABLE_FIX=False.

