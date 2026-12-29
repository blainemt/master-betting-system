# FBQ-829: Right-tail ceiling YES T5 — NBA high-alt rebounds (10+/12+/14+) and assists (8+/10+/12+) breakouts

Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | seed=8292026 | B=2000 gid/ET-date clustered bootstrap | runtime=48.1s

## 0. Strongest counterargument first
- The historical high-alt rebound/assist ladders are thin (odds_hist collapsed real-vig rungs: 1,149 featured player-rung rows vs 32,221 normal-line rows). Parent studies FBQ-674 (rebound missed-shot-pool FFT) and FBQ-662 (potential assists / rebound cannibalization) both returned NO EDGE, and FBQ-792 is not present locally (comparison INCONCLUSIVE/unavailable). High-rung YES props carry wide vig and low liquidity, so any apparent breakout signal must survive harsh multiplicity and both B1_market_close and Kalshi-mid baselines. We did not find a cell that clears the dual-baseline + real-ask ROI gate.

## 1. Hypothesis & design
- Right-tail YES high-alt rungs: rebounds 10+/12+/14+ (odds_hist lines 9.5-10.5 / 11.5-12.5 / >=13.5) and assists 8+/10+/12+ (lines 7.5-8.5 / 9.5-10.5 / >=11.5), plus normal main lines.
- Rebound mechanism: expected missed shots (own + opponent FGA x (1-FG%) prior 10), pace, player rebound share (prior 10), lagged teammate-rebounder-out proxy, opponent size proxy (opponent big-minute share, OREB/DREB rates, height proxy).
- Assist mechanism: prior assists, potential-assist proxy (team assisted-FG share x player assist share x projected team FGM), pace, teammate eFG, usage concentration, opponent drop-coverage proxy (box assisted-FG/2PA allowed + PBP 2025-26/2026-27 rim FG% allowed and assisted-rim rate).
- Count-tail models fitted on strictly-prior box player-games: negative binomial (NB2), Poisson-lognormal (15-node Gauss-Hermite), zero-inflated hurdle NB2; raw and market-anchored (logistic residual over logit(market)); predictions monotonic across lines per player-game (PAV decreasing).
- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 Dec-2026 frozen prior-season fit (no refit on F3). Zero gid overlap; Nov 28-29 excluded; proj_minutes <=18 excluded (MR-80); ET slate_date joins; DNP/unmatched excluded.
- Baselines: F1/F2 real-vig consensus_main close fair + real-vig odds_hist high-alt no-vig median (fair != ask; zero translated_main_fair rows used); F3 Kalshi mid and real YES asks (spread<=0.05, exact ceil taker fee).

## 2. Data & guardrail audit
| Audit | Value |
|---|---|
| NBA translated_main_fair rows available (BANNED, unused) | 631,421 |
| NBA consensus_main rows | 147,886 |
| consensus_main fair==ask rate after filter | 0.000000 |
| translated_main_fair rows used | 0 |
| Historical main-line featured rows / seasons | 32,221 / {'2024-25': 11164, '2025-26': 10601, '2023-24': 10456} |
| Historical high-alt featured rows / seasons | 1,149 / {'2023-24': 733, '2024-25': 265, '2025-26': 151} |
| Historical high-alt by rung | {'reb_10+': 426, 'ast_8+': 257, 'reb_12+': 238, 'ast_10+': 103, 'reb_14+': 85, 'ast_12+': 40} |
| odds_hist event map / player map | 1.0000 / 0.9908 |
| F3 quote_time_log unique legs / ET dates | 69,540 / 25 |
| F3 matched high+normal rows / tickers / ET dates / games | 3,227 / 3,227 / 16 / 104 |
| F3 high-rung ET dates / rows | 16 / 820 |
| F3 unmatched box / DNP excluded | 334 / 0 |
| F3 ET date mismatch quote vs box | 0 |
| F3 outcome box agreement | 0.9994 |
| F3 coverage gate (15+ ET dates, 23k+ legs) | True |
| PBP feature coverage by season | {'2023-24': 0.0, '2024-25': 0.0, '2025-26': 0.9622811970638058, '2026-27': 0.7582218646283818} |
| FBQ-792 comparison | NOT AVAILABLE LOCALLY (INCONCLUSIVE) |

## 3. Count-model fit audit
- F1: reb: n_fit=16266, mean_actual=5.0017, mean_mu=4.9636, r=13.4128, pi0=0.0003, sigma2=0.0719; ast: n_fit=16266, mean_actual=3.2743, mean_mu=3.1779, r=11.5931, pi0=0.0000, sigma2=0.0827
- F2: reb: n_fit=33711, mean_actual=4.9779, mean_mu=4.9551, r=13.1679, pi0=0.0021, sigma2=0.0732; ast: n_fit=33711, mean_actual=3.2197, mean_mu=3.1515, r=11.8161, pi0=0.0000, sigma2=0.0812
- F3: reb: n_fit=51627, mean_actual=4.9136, mean_mu=4.8993, r=12.8296, pi0=0.0027, sigma2=0.0751; ast: n_fit=51627, mean_actual=3.1772, mean_mu=3.1186, r=11.5739, pi0=0.0000, sigma2=0.0829

## 4. Formal multiplicity & gates
- Formal tests=212, with p=212, BH q<=0.05=0, Holm q<=0.05=0, family BH=0.
- Hist F1 pass=False, F2 pass=False, matched F1&F2 specs=[].
- F3 Kalshi-mid score pass=False (0 cells); F3 real-ask taker ROI pass=False (0 arms); maker shadow dates=10 (<15 diagnostic); maker AS pass=False.

## 5. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)
| Fold | Best cell | n | dBrier | dLogLoss | CI_gid_B | q_BH |
|---|---|---|---|---|---|---|
| F1 | ast/ANCHOR_NB2_FEAT/high_all | 90 | -0.0027 | -0.0055 | [-0.0071,0.0021] | 1.0000 |
| F2 | reb/ANCHOR_HURDLE/high_all | 81 | -0.0030 | -0.0060 | [-0.0091,0.0030] | 1.0000 |

Top formal historical score cells (by BH q then p):

## 6. F3 Dec-2026 real Kalshi (Kalshi mid score / real YES ask taker ROI)
| id | n | dates | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|
| F3_ROI|ast|RAW_PL|all | 493 | 16 | 0.3083 | 4.32% | [-7.83%, 16.63%] | [-7.00%, 13.96%] | 1.0000 |
| F3_ROI|ast|RAW_HURDLE|all | 498 | 16 | 0.3052 | 4.00% | [-8.19%, 16.23%] | [-7.96%, 13.33%] | 1.0000 |
| F3_ROI|ast|RAW_NB2|all | 498 | 16 | 0.3052 | 4.00% | [-8.15%, 16.07%] | [-8.93%, 13.47%] | 1.0000 |
| F3_ROI|ast|RAW_PL|high_all | 141 | 16 | 0.1418 | 14.42% | [-32.89%, 60.77%] | [-23.08%, 40.39%] | 1.0000 |
| F3_ROI|ast|RAW_PL|normal | 352 | 16 | 0.3750 | 2.95% | [-8.29%, 13.64%] | [-7.79%, 11.96%] | 1.0000 |
| F3_ROI|ast|RAW_HURDLE|normal | 354 | 16 | 0.3729 | 2.93% | [-8.50%, 13.85%] | [-8.12%, 11.98%] | 1.0000 |
| F3_ROI|ast|RAW_NB2|high_all | 144 | 16 | 0.1389 | 11.67% | [-32.84%, 59.73%] | [-24.30%, 37.05%] | 1.0000 |
| F3_ROI|ast|RAW_HURDLE|high_all | 144 | 16 | 0.1389 | 11.67% | [-32.36%, 59.22%] | [-24.86%, 37.35%] | 1.0000 |
| F3_ROI|ast|RAW_NB2|normal | 354 | 16 | 0.3729 | 2.93% | [-8.02%, 13.62%] | [-8.43%, 11.73%] | 1.0000 |
| F3_ROI|reb|RAW_HURDLE|reb_10+ | 54 | 14 | 0.2222 | 10.60% | [-46.93%, 70.62%] | [-40.83%, 76.48%] | 1.0000 |

## 7. Right-tail accounting (every rung family; candidate model = ANCHOR_NB2)
| Fold | Mkt | Rung | n | P-G | Games | Dates | Hit | MeanYES | Hit-Px | Fee | ROI_yes | Pred | SlopeTop | BrierM | BrierB | dBrier | EmpSkew | MktSkew | Exceed | PlacH-Px | Cand-Plac | Stake$ | PnL$ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | reb | normal | 5622 | 5622 | 433 | 160 | 0.4870 | 0.4954 | -0.0084 | 0.0200 | -0.1126 | 0.4689 | 0.8396 | 0.2463 | 0.2463 | -0.0000 | 1.1616 | 0.0186 | 0.9831 | -0.0226 | 0.0143 | 3085.4914 | -347.4914 |
| F1 | reb | reb_10+ | 105 | 105 | 96 | 76 | 0.4762 | 0.4911 | -0.0149 | 0.0200 | -0.1239 | 0.4534 | 3.4363 | 0.2476 | 0.2464 | 0.0012 | -0.0027 | 0.0358 | 0.9696 | -0.0016 | -0.0134 | 57.0733 | -7.0733 |
| F1 | reb | reb_12+ | 61 | 61 | 59 | 50 | 0.4918 | 0.4703 | 0.0215 | 0.0200 | -0.0571 | 0.4307 | 10.4591 | 0.2556 | 0.2538 | 0.0018 | -0.1140 | 0.1198 | 1.0457 | -0.0931 | 0.1146 | 31.8183 | -1.8183 |
| F1 | reb | reb_14+ | 9 | 9 | 9 | 9 | 0.2222 | 0.4641 | -0.2419 | 0.0200 | -0.5705 | 0.4134 | - | 0.2055 | 0.2336 | -0.0282 | 0.9487 | 0.1442 | 0.4788 | -0.0255 | -0.2165 | 4.6561 | -2.6561 |
| F1 | ast | normal | 5542 | 5542 | 433 | 160 | 0.4827 | 0.4949 | -0.0122 | 0.0200 | -0.1212 | 0.4863 | 1.9436 | 0.2448 | 0.2449 | -0.0002 | 1.3622 | 0.0206 | 0.9753 | -0.0588 | 0.0465 | 3043.8195 | -368.8195 |
| F1 | ast | ast_8+ | 59 | 59 | 57 | 51 | 0.4068 | 0.4807 | -0.0739 | 0.0200 | -0.2366 | 0.4777 | -16.6955 | 0.2408 | 0.2416 | -0.0008 | -0.0148 | 0.0781 | 0.8462 | -0.1208 | 0.0469 | 31.4363 | -7.4363 |
| F1 | ast | ast_10+ | 26 | 26 | 25 | 23 | 0.4231 | 0.4796 | -0.0565 | 0.0200 | -0.2051 | 0.4777 | - | 0.2551 | 0.2548 | 0.0003 | 0.1300 | 0.0826 | 0.8821 | -0.1349 | 0.0784 | 13.8378 | -2.8378 |
| F1 | ast | ast_12+ | 5 | 5 | 5 | 5 | 0.8000 | 0.4588 | 0.3412 | 0.0200 | 0.5680 | 0.4638 | - | 0.2623 | 0.2683 | -0.0061 | - | 0.1659 | 1.7438 | 0.1332 | 0.2080 | 2.5510 | 1.4490 |
| F2 | reb | normal | 5479 | 5479 | 428 | 159 | 0.4784 | 0.4931 | -0.0147 | 0.0200 | -0.1251 | 0.4778 | 1.6889 | 0.2468 | 0.2468 | -0.0001 | 1.1193 | 0.0281 | 0.9702 | -0.0393 | 0.0246 | 2995.6655 | -374.6655 |
| F2 | reb | reb_10+ | 54 | 54 | 50 | 44 | 0.4815 | 0.4855 | -0.0040 | 0.0200 | -0.1059 | 0.4614 | 2.9721 | 0.2463 | 0.2460 | 0.0003 | 0.3362 | 0.0583 | 0.9917 | -0.0027 | -0.0014 | 29.0810 | -3.0810 |
| F2 | reb | reb_12+ | 24 | 24 | 24 | 24 | 0.3333 | 0.4730 | -0.1397 | 0.0200 | -0.3653 | 0.4477 | - | 0.2247 | 0.2318 | -0.0071 | -0.0783 | 0.1086 | 0.7047 | 0.1101 | -0.2498 | 12.6047 | -4.6047 |
| F2 | reb | reb_14+ | 3 | 3 | 3 | 3 | 0.0000 | 0.4535 | -0.4535 | 0.0200 | -1.0000 | 0.4197 | - | 0.1762 | 0.2057 | -0.0294 | - | 0.1868 | 0.0000 | -0.4599 | 0.0064 | 1.5127 | -1.5127 |
| F2 | ast | normal | 5122 | 5122 | 428 | 159 | 0.4809 | 0.4952 | -0.0144 | 0.0200 | -0.1249 | 0.4845 | 0.7086 | 0.2447 | 0.2446 | 0.0000 | 1.2285 | 0.0194 | 0.9710 | -0.1027 | 0.0883 | 2814.5788 | -351.5788 |
| F2 | ast | ast_8+ | 58 | 58 | 57 | 51 | 0.4310 | 0.4472 | -0.0162 | 0.0200 | -0.1344 | 0.4418 | -1.3807 | 0.2494 | 0.2486 | 0.0008 | 0.8057 | 0.2134 | 0.9638 | -0.1177 | 0.1015 | 28.8822 | -3.8822 |
| F2 | ast | ast_10+ | 11 | 11 | 11 | 11 | 0.2727 | 0.4656 | -0.1929 | 0.0200 | -0.4724 | 0.4625 | - | 0.2316 | 0.2308 | 0.0008 | 0.7589 | 0.1391 | 0.5858 | -0.0968 | -0.0960 | 5.6857 | -2.6857 |
| F2 | ast | ast_12+ | 1 | 1 | 1 | 1 | 0.0000 | 0.5152 | -0.5152 | 0.0200 | -1.0000 | 0.5359 | - | 0.2872 | 0.2654 | 0.0218 | - | -0.0608 | 0.0000 | -0.5358 | 0.0206 | 0.5705 | -0.5705 |
| F3 | reb | normal | 1261 | 1261 | 104 | 16 | 0.4401 | 0.4619 | -0.0218 | 0.0190 | -0.0848 | 0.4431 | 0.9315 | 0.1907 | 0.1908 | -0.0001 | 1.1504 | 0.2261 | 0.9687 | -0.0778 | 0.0560 | 606.4100 | -51.4100 |
| F3 | reb | reb_10+ | 162 | 162 | 82 | 16 | 0.1914 | 0.2469 | -0.0556 | 0.0159 | -0.2720 | 0.2289 | 2.0556 | 0.1198 | 0.1212 | -0.0013 | 0.7429 | 1.4404 | 0.8018 | 0.0007 | -0.0563 | 42.5800 | -11.5800 |
| F3 | reb | reb_12+ | 153 | 153 | 81 | 16 | 0.1503 | 0.1401 | 0.0102 | 0.0117 | -0.0099 | 0.1254 | 0.9669 | 0.1241 | 0.1235 | 0.0006 | 0.5320 | 2.3101 | 1.1386 | -0.0267 | 0.0369 | 23.2300 | -0.2300 |
| F3 | reb | reb_14+ | 103 | 92 | 71 | 16 | 0.1553 | 0.1717 | -0.0164 | 0.0143 | -0.1649 | 0.1550 | -1.5873 | 0.1325 | 0.1326 | -0.0001 | 0.0598 | 1.9027 | 0.9437 | 0.0003 | -0.0167 | 19.1600 | -3.1600 |
| F3 | ast | normal | 1146 | 1146 | 104 | 16 | 0.3700 | 0.3684 | 0.0016 | 0.0167 | -0.0394 | 0.3524 | 1.0618 | 0.1585 | 0.1583 | 0.0003 | 1.2942 | 0.8771 | 1.0263 | -0.0180 | 0.0195 | 441.3700 | -17.3700 |
| F3 | ast | ast_8+ | 258 | 258 | 101 | 16 | 0.1163 | 0.1202 | -0.0039 | 0.0120 | -0.1205 | 0.1082 | 0.4496 | 0.1021 | 0.1021 | -0.0000 | 0.9269 | 2.8860 | 1.0290 | 0.0221 | -0.0260 | 34.1100 | -4.1100 |
| F3 | ast | ast_10+ | 82 | 82 | 63 | 16 | 0.2195 | 0.1688 | 0.0507 | 0.0138 | 0.2024 | 0.1548 | 5.5555 | 0.1706 | 0.1697 | 0.0009 | 0.8542 | 1.9230 | 1.3611 | 0.0251 | 0.0256 | 14.9700 | 3.0300 |
| F3 | ast | ast_12+ | 62 | 61 | 52 | 14 | 0.1129 | 0.1074 | 0.0055 | 0.0106 | -0.0437 | 0.0942 | -10.9396 | 0.0977 | 0.0974 | 0.0003 | 0.2591 | 2.8451 | 1.1447 | 0.0177 | -0.0123 | 7.3200 | -0.3200 |

### Candidate top-tercile feature cells vs price-matched placebo
| Fold | Mkt | Rung | Feature | n | Hit | MeanPx | Hit-Px | ROI | Plac_Hit-Px | Plac_ROI | Cand-Plac_Hit-Px | Cand-Plac_ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | reb | normal | reb_chances_x_share | 1872 | 0.5000 | 0.4961 | 0.0039 | -0.0899 | -0.0148 | -0.1245 | 0.0187 | 0.0346 |
| F1 | reb | reb_10+ | reb_chances_x_share | 35 | 0.4571 | 0.4950 | -0.0379 | -0.1644 | 0.1302 | 0.1399 | -0.1681 | -0.3043 |
| F1 | reb | reb_12+ | reb_chances_x_share | 20 | 0.6000 | 0.4935 | 0.1065 | 0.0956 | -0.0063 | -0.1058 | 0.1127 | 0.2014 |
| F1 | ast | normal | ast_pot_x_pace | 1846 | 0.4724 | 0.4944 | -0.0221 | -0.1373 | -0.0259 | -0.1469 | 0.0038 | 0.0095 |
| F1 | ast | ast_8+ | ast_pot_x_pace | 20 | 0.4000 | 0.5197 | -0.1197 | -0.3030 | -0.0230 | -0.1329 | -0.0966 | -0.1702 |
| F2 | reb | normal | reb_chances_x_share | 1825 | 0.4822 | 0.4944 | -0.0122 | -0.1205 | -0.0019 | -0.1015 | -0.0104 | -0.0190 |
| F2 | reb | reb_10+ | reb_chances_x_share | 18 | 0.5000 | 0.5125 | -0.0125 | -0.1193 | -0.0693 | -0.2181 | 0.0569 | 0.0988 |
| F2 | ast | normal | ast_pot_x_pace | 1706 | 0.4959 | 0.4970 | -0.0011 | -0.1000 | -0.0254 | -0.1446 | 0.0243 | 0.0446 |
| F2 | ast | ast_8+ | ast_pot_x_pace | 19 | 0.5789 | 0.4625 | 0.1165 | 0.1250 | -0.0874 | -0.2734 | 0.2038 | 0.3984 |
| F3 | reb | normal | reb_chances_x_share | 420 | 0.4690 | 0.4620 | 0.0070 | -0.0262 | -0.0841 | -0.2151 | 0.0911 | 0.1888 |
| F3 | reb | reb_10+ | reb_chances_x_share | 54 | 0.3889 | 0.3746 | 0.0143 | -0.0113 | -0.1179 | -0.5633 | 0.1322 | 0.5520 |
| F3 | reb | reb_12+ | reb_chances_x_share | 51 | 0.1373 | 0.1578 | -0.0206 | -0.1963 | 0.0624 | 0.3049 | -0.0829 | -0.5012 |
| F3 | reb | reb_14+ | reb_chances_x_share | 34 | 0.1765 | 0.1926 | -0.0162 | -0.1537 | -0.1187 | -0.6815 | 0.1026 | 0.5278 |
| F3 | ast | normal | ast_pot_x_pace | 382 | 0.4450 | 0.4380 | 0.0071 | -0.0257 | -0.0177 | -0.0799 | 0.0248 | 0.0543 |
| F3 | ast | ast_8+ | ast_pot_x_pace | 86 | 0.1512 | 0.1623 | -0.0112 | -0.1430 | -0.0025 | -0.0984 | -0.0086 | -0.0446 |
| F3 | ast | ast_10+ | ast_pot_x_pace | 27 | 0.3333 | 0.1919 | 0.1415 | 0.6071 | 0.0725 | 0.2987 | 0.0690 | 0.3084 |
| F3 | ast | ast_12+ | ast_pot_x_pace | 21 | 0.2381 | 0.1162 | 0.1219 | 0.8727 | -0.0200 | -0.2481 | 0.1419 | 1.1208 |

## 8. Feature discovery (invented candidates, strict WF OOS, BH/Holm)
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| T2735U_HIST|F1|ast|cand_ast_usage_x_share | 5632 | -0.0000 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 1.0000 |
| T2735U_HIST|F1|ast|cand_ast_pot_x_pace | 5632 | -0.0000 | -0.0001 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 1.0000 |
| T2735U_HIST|F1|ast|cand_ast_drop_x_share | 5632 | -0.0000 | -0.0000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 1.0000 |
| T2735U_HIST|F1|ast|cand_ast_efg_x_pace_share | 5632 | -0.0000 | -0.0001 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 1.0000 |
| T2735U_HIST|F1|reb|cand_reb_smallball_x_share | 5797 | -0.0000 | -0.0001 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 1.0000 |
| T2735U_HIST|F1|reb|cand_reb_tout_x_share | 5797 | -0.0000 | -0.0001 | [-0.0001, 0.0000] | [-0.0001, 0.0000] | 1.0000 |
| T2735U_HIST|F2|reb|cand_reb_dreb_channel | 5560 | -0.0000 | -0.0001 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| T2735U_HIST|F2|reb|cand_reb_chances_x_share | 5560 | -0.0000 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| T2735U_PBP_F3|ast|cand_pbp_drop_x_ast_share | 337 | -0.0001 | -0.0002 | [-0.0003, 0.0002] | [-0.0002, 0.0001] | 1.0000 |
| T2735U_PBP_WF25|reb|cand_pbp_reb_rim_share | 2784 | -0.0000 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| T2735U_PBP_WF25|reb|cand_pbp_drop_x_reb_share | 2784 | -0.0000 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| T2735U_HIST|F2|reb|cand_reb_oreb_channel | 5560 | -0.0000 | -0.0000 | [-0.0001, 0.0000] | [-0.0000, 0.0000] | 1.0000 |
| T2735U_PBP_WF25|ast|cand_pbp_ast_rim_share | 2479 | -0.0000 | -0.0000 | [-0.0002, 0.0001] | [-0.0002, 0.0001] | 1.0000 |
| T2735U_HIST|F2|reb|cand_reb_smallball_x_share | 5560 | 0.0000 | 0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| T2735U_PBP_F3|reb|cand_pbp_reb_rim_share | 338 | 0.0001 | 0.0001 | [-0.0004, 0.0005] | [-0.0003, 0.0005] | 1.0000 |
| T2735U_HIST|F2|ast|cand_ast_usage_x_share | 5192 | 0.0000 | 0.0001 | [-0.0001, 0.0002] | [-0.0001, 0.0002] | 1.0000 |
| T2735U_PBP_F3|reb|cand_pbp_drop_x_reb_share | 338 | 0.0001 | 0.0001 | [-0.0003, 0.0005] | [-0.0002, 0.0004] | 1.0000 |
| T2735U_PBP_F3|ast|cand_pbp_ast_rim_share | 337 | 0.0000 | 0.0001 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 1.0000 |
| T2735U_HIST|F2|ast|cand_ast_efg_x_pace_share | 5192 | 0.0001 | 0.0001 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 1.0000 |
| T2735U_HIST|F2|ast|cand_ast_drop_x_share | 5192 | 0.0001 | 0.0001 | [-0.0001, 0.0002] | [-0.0001, 0.0002] | 1.0000 |

- PBP candidate notes: [{"market": "reb", "cand": "cand_pbp_drop_x_reb_share", "status": "ok_pbp", "n_f3": 338, "d_brier": 7.93223905577274e-05, "d_ll": 0.00012745405900178646}, {"market": "reb", "cand": "cand_pbp_drop_x_reb_share", "f1_f2": "INCONCLUSIVE_NO_PBP_2023_25", "hist_2025_26_coverage": 0.9598920863309353}, {"market": "reb", "cand": "cand_pbp_reb_rim_share", "status": "ok_pbp", "n_f3": 338, "d_brier": 7.025940804021183e-05, "d_ll": 7.413469540336074e-05}, {"market": "reb", "cand": "cand_pbp_reb_rim_share", "f1_f2": "INCONCLUSIVE_NO_PBP_2023_25", "hist_2025_26_coverage": 0.9598920863309353}, {"market": "ast", "cand": "cand_pbp_drop_x_ast_share", "status": "ok_pbp", "n_f3": 337, "d_brier": -5.366180858246044e-05, "d_ll": -0.00019695634695524828}, {"market": "ast", "cand": "cand_pbp_drop_x_ast_share", "f1_f2": "INCONCLUSIVE_NO_PBP_2023_25", "hist_2025_26_coverage": 0.9583975346687211}, {"market": "ast", "cand": "cand_pbp_ast_rim_share", "status": "ok_pbp", "n_f3": 337, "d_brier": 2.5102329596582928e-05, "d_ll": 7.939463875670188e-05}, {"market": "ast", "cand": "cand_pbp_ast_rim_share", "f1_f2": "INCONCLUSIVE_NO_PBP_2023_25", "hist_2025_26_coverage": 0.9697611710323575}]

## 9. Maker fill-conditional diagnostic (shadow_sim; 10 ET dates < 15)
- shadow_cache_rows=9,989, shadow_nba_rows=5,536, shadow_dates=10 (<15 diagnostic only; no maker claim).
| tag | n_matched | n_fill | fill_rate | y_fill | y_all | adverse_vs_all | roi_fill_ceil |
|---|---|---|---|---|---|---|---|
| bid | 105 | 18 | 0.1714 | 0.2778 | 0.1619 | 0.1159 | 0.1601 |
| bid1c | 105 | 32 | 0.3048 | 0.2188 | 0.1619 | 0.0568 | 0.0853 |

## 10. Verification (frozen evaluator / blind recompute)
- frozen_evaluator rows=3227, variant=ANCHOR_NB2, metrics={"n": 3227, "brier": 0.1613326309571618, "brier_model": 0.1613326309571618, "brier_market": 0.16132051440966844, "brier_skill_vs_market": -7.510853494174796e-05, "log_loss": 0.4988980312005319, "ece_10bin": 0.02239878582254962, "roi_pre_fee": -0.025153575583966633, "roi_post_fee": -0.07210336267490013, "hit_rate": 0.3421134180353269, "p_value_roi_post_fee_le0": 0.9725137431284357}
- blind_recompute result=REPRO_OK_NO_EDGE

## 11. Artifacts & guardrails
- Script: `fbq829_rt_nba_high_alt_reb_ast_ceiling_breakout_yes.py`; Metrics: `fbq829_rt_nba_high_alt_reb_ast_ceiling_breakout_yes.json`; Report: `fbq829_rt_nba_high_alt_reb_ast_ceiling_breakout_yes.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- OOS prediction panel: deleted per FBQ-667 hygiene (non-EDGE verdict).
- Research only; no bets/API/secrets/live wiring; read-only SQLite (URI ?mode=ro); no translated_main_fair used; ET slate_date joins; Nov 28-29 excluded; MR-80 proj_minutes<=18 excluded.
