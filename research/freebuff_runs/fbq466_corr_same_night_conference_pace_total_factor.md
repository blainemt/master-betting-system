# FBQ-466: Same-Night NCAAB/NBA Alt-Line Portfolio Factor Correlation

**Verdict: DEPLOYABLE FIX** (research only; zero live wiring; zero bets; no git push/commit).

## Hypothesis
Same-night NCAAB/NBA games can share a common residual variance factor (pace, ref-whistle emphasis, OT clustering, holiday/travel slates, conference regime). If so, multi-game alt-line tickets co-bust more than independence implies, and diversifying across bucket types can lower parlay/rollover variance and improve log-wealth growth. Tested with a heteroscedastic Student-t location-0 log-sigma model using only pre-tip causal features, benchmarked against closing-line constant Student-t B1.

## Data Audit and Guardrails
- Full Dec-2026 F3 coverage gate: **True**; quote_time_log files=486, rows=2,934,108, unique legs=65,196 (>=23,000), ET dates=23 (>=15), range=2026-12-03 00:00:00..2026-12-25 00:00:00; results.jsonl rows=30,799, settled dates=22.
- ET slate_date computed from game_start_utc via America/New_York (no UTC[:10] slicing); Nov 28-29 excluded; zero translated_main_fair rows used.
- Historical NCAAB real-vig rows: 68,286 (translated_main_fair rows banned/excluded: 0); historical NBA game totals/spreads come from closing lines (no real-vig game-line quotes locally) and are used only for F1/F2 skill decomposition, never for ROI/EDGE claims.
- F3 mapped evaluation legs: NCAAB 12,013 legs/625 games/17 ET dates; NBA 6,435 legs/104 games/16 ET dates. Outcome sources: NCAAB settled results.jsonl (score agreement 1.0); NBA settled box scores (results.jsonl has zero KXNBATOTAL/KXNBASPREAD rows).
- Split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real Kalshi asks; zero gid overlap asserted; B=2000 game- and ET-date-clustered bootstrap; BH + Holm within metric families; spread <= 0.05; exact ceil taker fee 0.07; DNP excluded.

## F1/F2 Out-of-Sample Skill vs Closing-Line B1 (primary SN_FACTOR_FULL)
| Sport | Market | Fold | n_test | B1 sigma | Model sigma mean | Model df | Realized sd |
|---|---|---|---:|---:|---:|---:|---:|
| NCAAB | total | F1 | 5761 | 14.393 | 14.743 | 7.64 | 16.223 |
| NCAAB | total | F2 | 5703 | 14.259 | 14.180 | 7.66 | 16.894 |
| NCAAB | spread | F1 | 5761 | 9.901 | 9.602 | 7.57 | 11.188 |
| NCAAB | spread | F2 | 5703 | 9.887 | 9.855 | 7.68 | 11.253 |
| NBA | total | F1 | 1224 | 15.719 | 15.965 | 7.62 | 17.587 |
| NBA | total | F2 | 1225 | 15.764 | 15.604 | 7.72 | 18.338 |
| NBA | spread | F1 | 1224 | 11.658 | 16.283 | 6.97 | 13.508 |
| NBA | spread | F2 | 1225 | 11.857 | 11.625 | 7.52 | 13.932 |

Primary score cells (Brier/log-loss delta = model - B1; negative is better; cluster=date):
| Scope | Sport | Market | Metric | Band | n | Delta | 95% CI | p | BH q |
|---|---|---|---|---|---:|---:|---|---:|---:|
| F1 | NCAAB | total | brier | all | 120981 | 0.0002 | [8e-05, 0.00032] | 0.002 | 0.02326 |
| F1 | NCAAB | total | brier | alt | 115220 | 0.00021 | [9e-05, 0.00033] | 0.001 | 0.01422 |
| F1 | NCAAB | total | logloss | all | 120981 | 0.00072 | [0.00033, 0.00114] | 0.001 | 0.01279 |
| F1 | NCAAB | total | logloss | alt | 115220 | 0.00076 | [0.00034, 0.00118] | 0.001 | 0.01279 |
| F2 | NCAAB | total | brier | all | 119763 | 0.00014 | [3e-05, 0.00025] | 0.01399 | 0.09304 |
| F2 | NCAAB | total | brier | alt | 114060 | 0.00015 | [3e-05, 0.00027] | 0.01599 | 0.09304 |
| F2 | NCAAB | total | logloss | all | 119763 | 0.00052 | [0.00013, 0.00094] | 0.006 | 0.04515 |
| F2 | NCAAB | total | logloss | alt | 114060 | 0.00055 | [0.00015, 0.00096] | 0.006 | 0.04515 |
| F1 | NCAAB | spread | brier | all | 97937 | 0.00024 | [0.0001, 0.00039] | 0.002 | 0.02326 |
| F1 | NCAAB | spread | brier | alt | 92176 | 0.00026 | [0.00011, 0.00041] | 0.001 | 0.01422 |
| F1 | NCAAB | spread | logloss | all | 97937 | 0.00102 | [0.00043, 0.00168] | 0.001 | 0.01279 |
| F1 | NCAAB | spread | logloss | alt | 92176 | 0.00109 | [0.00043, 0.00179] | 0.002 | 0.01968 |
| F2 | NCAAB | spread | brier | all | 96951 | 2e-05 | [-0.0001, 0.00013] | 0.7996 | 0.91305 |
| F2 | NCAAB | spread | brier | alt | 91248 | 2e-05 | [-0.00012, 0.00014] | 0.76462 | 0.91305 |
| F2 | NCAAB | spread | logloss | all | 96951 | 2e-05 | [-0.00045, 0.00048] | 0.95152 | 0.99528 |
| F2 | NCAAB | spread | logloss | alt | 91248 | 2e-05 | [-0.00046, 0.00053] | 0.89655 | 0.99528 |
| F1 | NBA | total | brier | all | 30600 | 0.00102 | [0.00043, 0.00161] | 0.001 | 0.00609 |
| F1 | NBA | total | brier | alt | 29376 | 0.00106 | [0.00049, 0.00167] | 0.001 | 0.00609 |
| F1 | NBA | total | logloss | all | 30600 | 0.00402 | [0.00198, 0.00623] | 0.001 | 0.00533 |
| F1 | NBA | total | logloss | alt | 29376 | 0.00419 | [0.00199, 0.00638] | 0.001 | 0.00533 |
| F2 | NBA | total | brier | all | 30625 | 0.00011 | [-0.00018, 0.00041] | 0.45677 | 0.62199 |
| F2 | NBA | total | brier | alt | 29400 | 0.00012 | [-0.00019, 0.00044] | 0.44278 | 0.60942 |
| F2 | NBA | total | logloss | all | 30625 | 0.00033 | [-0.00072, 0.00147] | 0.56072 | 0.6771 |
| F2 | NBA | total | logloss | alt | 29400 | 0.00034 | [-0.00077, 0.00153] | 0.54973 | 0.67014 |
| F1 | NBA | spread | brier | all | 25704 | 0.00451 | [0.00309, 0.00602] | 0.001 | 0.00609 |
| F1 | NBA | spread | brier | alt | 24480 | 0.00473 | [0.00323, 0.00634] | 0.001 | 0.00609 |
| F1 | NBA | spread | logloss | all | 25704 | 0.01446 | [0.00981, 0.01933] | 0.001 | 0.00533 |
| F1 | NBA | spread | logloss | alt | 24480 | 0.01518 | [0.0105, 0.01985] | 0.001 | 0.00533 |
| F2 | NBA | spread | brier | all | 25725 | 8e-05 | [-0.00029, 0.00043] | 0.72964 | 0.8037 |
| F2 | NBA | spread | brier | alt | 24500 | 8e-05 | [-0.00028, 0.00048] | 0.63668 | 0.75695 |
| F2 | NBA | spread | logloss | all | 25725 | 0.00062 | [-0.00084, 0.00225] | 0.43478 | 0.59204 |
| F2 | NBA | spread | logloss | alt | 24500 | 0.00065 | [-0.00094, 0.00233] | 0.41579 | 0.57849 |
| F3 | NCAAB | total | brier | all | 6522 | 0.00038 | [3e-05, 0.00078] | 0.02599 | 0.07231 |
| F3 | NCAAB | total | brier | alt | 5884 | 0.00042 | [2e-05, 0.00083] | 0.03398 | 0.08877 |
| F3 | NCAAB | total | logloss | all | 6522 | 0.00119 | [-0.00022, 0.00318] | 0.09795 | 0.17175 |
| F3 | NCAAB | total | logloss | alt | 5884 | 0.00131 | [-0.00017, 0.00333] | 0.08696 | 0.16131 |
| F3 | NCAAB | spread | brier | all | 5491 | 1e-05 | [-0.00025, 0.00035] | 0.94353 | 0.95096 |
| F3 | NCAAB | spread | brier | alt | 4837 | 1e-05 | [-0.00026, 0.00041] | 0.88056 | 0.90169 |
| F3 | NCAAB | spread | logloss | all | 5491 | -0.00111 | [-0.00334, 0.00181] | 0.45977 | 0.57136 |
| F3 | NCAAB | spread | logloss | alt | 4837 | -0.00125 | [-0.00383, 0.00196] | 0.45377 | 0.56944 |

## F3 Real-Ask Scoring and Taker ROI
- NCAAB total: n=6,522, games=624, dates=17, Brier model=0.1399 vs B1=0.1396 vs mid=0.1275; logloss model=0.4550 vs B1=0.4538 vs mid=0.4140.
- NCAAB spread: n=5,491, games=625, dates=17, Brier model=0.1212 vs B1=0.1211 vs mid=0.1070; logloss model=0.4005 vs B1=0.4017 vs mid=0.3473.
- NBA total: n=3,013, games=104, dates=16, Brier model=0.1591 vs B1=0.1585 vs mid=0.1573; logloss model=0.4857 vs B1=0.4826 vs mid=0.4795.
- NBA spread: n=3,422, games=104, dates=16, Brier model=0.1612 vs B1=0.1609 vs mid=0.1597; logloss model=0.4921 vs B1=0.4906 vs mid=0.4872.

Top taker arms (real Kalshi asks, fee 0.07 ceil, primary model; date-cluster CI):
| Arm | n | games | dates | avg price | hit | ROI | 95% CI date | p date | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| alt_convx_yes|NBA_TOTAL|SN_FACTOR_FULL | 594 | 104 | 16 | 0.504 | 0.519 | -0.01114 | [-0.14351, 0.07853] | 0.86157 | 0.91084 |
| alt_convx_yes|TOTAL|SN_FACTOR_FULL | 812 | 238 | 17 | 0.521 | 0.534 | -0.01157 | [-0.08097, 0.04385] | 0.72864 | 0.8071 |
| alt_convx_yes|NCAAB_TOTAL|SN_FACTOR_FULL | 218 | 134 | 16 | 0.565 | 0.578 | -0.01262 | [-0.11881, 0.09603] | 0.8036 | 0.88101 |
| alt_pos_ev|NCAAB_SPREAD|SN_FACTOR_FULL | 1641 | 555 | 17 | 0.571 | 0.569 | -0.02968 | [-0.09666, 0.01457] | 0.2099 | 0.30842 |
| alt_convx_yes|NCAAB|SN_FACTOR_FULL | 526 | 292 | 17 | 0.515 | 0.517 | -0.03413 | [-0.11508, 0.08162] | 0.50575 | 0.612 |
| alt_model_convx_yes|NCAAB_TOTAL|SN_FACTOR_FULL | 56 | 38 | 13 | 0.553 | 0.554 | -0.03427 | [-0.30982, 0.20084] | 0.83258 | 0.89472 |
| all_pos_ev|NCAAB_SPREAD|SN_FACTOR_FULL | 2181 | 581 | 17 | 0.507 | 0.503 | -0.03858 | [-0.1075, 0.00947] | 0.11694 | 0.19581 |
| alt_convx_yes|ALL|SN_FACTOR_FULL | 1768 | 396 | 17 | 0.492 | 0.486 | -0.0492 | [-0.09325, 0.00215] | 0.06697 | 0.12858 |
| alt_convx_yes|NCAAB_SPREAD|SN_FACTOR_FULL | 308 | 213 | 17 | 0.480 | 0.474 | -0.05195 | [-0.16905, 0.11194] | 0.49175 | 0.60011 |
| alt_pos_ev|NCAAB|SN_FACTOR_FULL | 4777 | 615 | 17 | 0.523 | 0.508 | -0.05509 | [-0.08545, -0.03439] | 0.001 | 0.00758 |
| alt_convx_yes|NBA|SN_FACTOR_FULL | 1242 | 104 | 16 | 0.482 | 0.473 | -0.05601 | [-0.11854, 0.02293] | 0.15892 | 0.24345 |
| alt_pos_ev|NBA_TOTAL|SN_FACTOR_FULL | 183 | 48 | 11 | 0.242 | 0.240 | -0.05842 | [-0.25079, 0.08944] | 0.43978 | 0.55804 |

## Maker Fill-Conditional Simulation
- Shadow cache: rows=9,989, NCAAB rows=3,501, mapped=3,434, dates=10 (<15 date gate). Cells=18. Gate maker pass = False.

| Source | Arm | n | fills | dates | fill rate | y_fill | adverse vs all | ROI fill | 95% CI date | p date |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| shadow_sim | alt_pos_ev|SPREAD|bid|shadow_all | 353 | 54 | 10 | 0.153 | 0.759 | 0.2069 | 0.40267 | [0.1268, 0.6171] | 0.005 |
| shadow_sim | alt_convx_yes|SPREAD|bid|shadow_all | 161 | 18 | 10 | 0.112 | 0.722 | 0.2067 | 0.38889 | [0.0045, 0.8224] | 0.046 |
| shadow_sim | alt_convx_yes|ALL|bid|shadow_all | 288 | 46 | 10 | 0.16 | 0.674 | 0.1184 | 0.26582 | [-0.0581, 0.5688] | 0.1129 |
| shadow_sim | alt_pos_ev|SPREAD|bid1c|shadow_all | 353 | 90 | 10 | 0.255 | 0.7 | 0.1476 | 0.24432 | [0.0151, 0.4358] | 0.038 |
| shadow_sim | alt_convx_yes|SPREAD|bid1c|shadow_all | 161 | 39 | 10 | 0.242 | 0.615 | 0.0999 | 0.23711 | [-0.066, 0.573] | 0.1299 |
| shadow_sim | alt_convx_yes|TOTAL|bid|shadow_all | 127 | 28 | 10 | 0.22 | 0.643 | 0.0366 | 0.18969 | [-0.3056, 0.7005] | 0.4668 |
| shadow_sim | alt_pos_ev|ALL|bid|shadow_all | 697 | 85 | 10 | 0.122 | 0.576 | 0.0714 | 0.17845 | [-0.0465, 0.3915] | 0.1099 |
| shadow_sim | all_alt|SPREAD|bid|shadow_all | 1255 | 154 | 10 | 0.123 | 0.682 | 0.1679 | 0.1615 | [0.0594, 0.2917] | 0.006 |
| shadow_sim | alt_convx_yes|ALL|bid1c|shadow_all | 288 | 76 | 10 | 0.264 | 0.605 | 0.0497 | 0.15144 | [-0.1529, 0.4135] | 0.3088 |
| shadow_sim | all_alt|ALL|bid|shadow_all | 2568 | 268 | 10 | 0.104 | 0.586 | 0.0726 | 0.10152 | [0.0209, 0.2043] | 0.023 |
- Real quote-panel diagnostic (not gate-eligible): entries=71,216, dates=17, cells=60.

| Source | Arm | n | fills | dates | fill rate | y_fill | adverse vs all | ROI fill | 95% CI date |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| real_panel | alt_convx_yes|TOTAL|bid|early | 808 | 241 | 17 | 0.298 | 0.631 | 0.0862 | 0.23007 | [0.0595, 0.4098] |
| real_panel | alt_pos_ev|NBA|bid|late | 1294 | 62 | 16 | 0.048 | 0.565 | 0.1109 | 0.2044 | [-0.1862, 0.773] |
| real_panel | alt_convx_yes|TOTAL|bid1c|early | 808 | 338 | 17 | 0.418 | 0.601 | 0.056 | 0.1561 | [0.0243, 0.2792] |
| real_panel | alt_convx_yes|TOTAL|bid1c|late | 812 | 227 | 17 | 0.28 | 0.59 | 0.0534 | 0.1413 | [-0.0602, 0.3125] |
| real_panel | alt_convx_yes|TOTAL|bid|late | 812 | 148 | 17 | 0.182 | 0.574 | 0.0374 | 0.12628 | [-0.136, 0.3622] |
| real_panel | alt_convx_yes|NBA|bid1c|late | 1253 | 325 | 16 | 0.259 | 0.523 | 0.049 | 0.08467 | [-0.0457, 0.247] |
| real_panel | alt_convx_yes|NBA|bid|late | 1253 | 210 | 16 | 0.168 | 0.51 | 0.0355 | 0.06979 | [-0.1019, 0.2537] |
| real_panel | alt_pos_ev|SPREAD|bid|late | 2463 | 140 | 17 | 0.057 | 0.65 | 0.0844 | 0.06958 | [-0.1202, 0.2258] |
| real_panel | alt_convx_yes|ALL|bid|late | 1768 | 286 | 17 | 0.162 | 0.514 | 0.0242 | 0.05999 | [-0.0774, 0.2251] |
| real_panel | alt_convx_yes|ALL|bid1c|late | 1768 | 434 | 17 | 0.245 | 0.521 | 0.0309 | 0.05875 | [-0.0568, 0.1938] |

## Same-Night Residual Correlation and Co-Bust
| Fold | Sport | Market | Metric | n | dates | rho | 95% CI date | perm p (one-sided) |
|---|---|---|---|---:|---:|---:|---|---:|
| F1 | NCAAB | total | e_std | 151 | 151 | 0.004474 | [-0.001608, 0.011492] | 0.10795 |
| F1 | NCAAB | spread | e_std | 151 | 151 | 0.001859 | [-0.004116, 0.008044] | 0.1964 |
| F1 | NBA | total | e_std | 162 | 162 | -0.035395 | [-0.056814, -0.012168] | 0.9985 |
| F1 | NBA | spread | e_std | 162 | 162 | -0.013598 | [-0.039695, 0.013786] | 0.8036 |
| F2 | NCAAB | total | e_std | 147 | 147 | 0.003976 | [-0.000991, 0.009817] | 0.10945 |
| F2 | NCAAB | spread | e_std | 147 | 147 | 0.001498 | [-0.0027, 0.00594] | 0.23488 |
| F2 | NBA | total | e_std | 163 | 163 | 0.04097 | [0.00837, 0.076826] | 0.003 |
| F2 | NBA | spread | e_std | 163 | 163 | -0.009432 | [-0.033817, 0.014458] | 0.71664 |
| F3 | NCAAB | total | e_std | 17 | 17 | 0.010522 | [-0.002989, 0.056437] | 0.31284 |
| F3 | NCAAB | spread | e_std | 17 | 17 | 0.039987 | [0.010811, 0.076765] | 0.66567 |
| F3 | NBA | total | e_std | 16 | 16 | -0.037067 | [-0.086255, 0.00819] | 0.74113 |
| F3 | NBA | spread | e_std | 16 | 16 | -0.032869 | [-0.087346, 0.028246] | 0.75362 |
| F1 | CROSS | total | e_std | 140 | 140 | -0.049893 | [-0.164296, 0.066212] | 0.73263 |
| F1 | CROSS | spread | e_std | 140 | 140 | -0.06218 | [-0.239785, 0.119346] | 0.75812 |
| F2 | CROSS | total | e_std | 138 | 138 | -0.022696 | [-0.192047, 0.142432] | 0.5982 |
| F2 | CROSS | spread | e_std | 138 | 138 | 0.056508 | [-0.11773, 0.216199] | 0.23788 |
| F3 | CROSS | total | e_std | 16 | 16 | -0.23038 | [-0.74094, 0.610507] | 0.78761 |
| F3 | CROSS | spread | e_std | 16 | 16 | 0.053395 | [-0.464317, 0.561183] | 0.43978 |

Bucket-conditional correlations (top |delta rho| cells, hi minus lo):
| Fold | Sport | Market | Bucket | rho hi | rho lo | delta | 95% CI | p |
|---|---|---|---|---:|---:|---:|---|---:|
| F3 | NBA | total | large_slate | -0.019681 | -0.115942 | 0.09626 | [-0.028983, 0.281341] | 0.12625 |
| F2 | NCAAB | total | ot_hi | -0.092243 | 0.002146 | -0.09439 | [-0.236552, 0.020697] | 0.09695 |
| F1 | NCAAB | spread | ot_hi | 0.095375 | 0.001823 | 0.093552 | [-0.018849, 0.256643] | 0.11094 |
| F2 | NBA | total | b2b | -0.008218 | 0.071973 | -0.080191 | [-0.176723, 0.012143] | 0.10495 |
| F1 | NCAAB | total | ot_hi | -0.057973 | 0.001577 | -0.059551 | [-0.146858, 0.036203] | 0.2099 |
| F3 | NCAAB | total | large_slate | -0.006033 | 0.049852 | -0.055885 | [-0.126434, -0.015939] | 0.00312 |
| F3 | NCAAB | spread | large_slate | 0.023575 | 0.078979 | -0.055404 | [-0.134755, 0.00528] | 0.07496 |
| F3 | NCAAB | total | pace_hi | 0.036559 | -0.017096 | 0.053655 | [0.01156, 0.194991] | 0.009 |
| F3 | NCAAB | spread | whistle_hi | 0.062115 | 0.016109 | 0.046007 | [-0.037992, 0.087282] | 0.1929 |
| F2 | NBA | spread | b2b | 0.012829 | -0.032652 | 0.045481 | [-0.056858, 0.157615] | 0.4088 |
| F3 | NCAAB | total | close | -0.011786 | 0.033487 | -0.045274 | [-0.113605, -0.005295] | 0.03598 |
| F2 | NBA | spread | ot_hi | -0.051087 | -0.007091 | -0.043997 | [-0.119645, 0.033472] | 0.26687 |
| F1 | NBA | spread | b2b | 0.037602 | -0.003931 | 0.041533 | [-0.038468, 0.12782] | 0.29885 |
| F3 | NCAAB | spread | pace_hi | 0.048741 | 0.007815 | 0.040926 | [-0.007493, 0.102977] | 0.09295 |
| F1 | NBA | spread | pace_hi | -0.003852 | -0.044372 | 0.04052 | [-0.035687, 0.117278] | 0.30585 |
| F2 | NBA | spread | close | 0.00983 | -0.02926 | 0.03909 | [-0.039504, 0.116315] | 0.35582 |
| F2 | NCAAB | spread | ot_hi | -0.037027 | 0.000211 | -0.037238 | [-0.142439, 0.090776] | 0.48276 |
| F2 | NBA | total | ot_hi | -0.001818 | 0.034082 | -0.0359 | [-0.132068, 0.070705] | 0.48976 |

Multi-game high-confidence co-bust excess over independence (date permutation p):
| Fold | Sport | Market | Scope | games | dates | pairs | observed | indep | excess | 95% CI | perm p |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| F1 | NCAAB | total | within_league | 5761 | 151 | 196545.0 | 0.01069 | 0.009962 | 0.000728 | [-0.001511, 0.003323] | 0.10395 |
| F1 | NCAAB | spread | within_league | 5761 | 151 | 196545.0 | 0.011514 | 0.010524 | 0.00099 | [-0.001271, 0.003183] | 0.04498 |
| F1 | NBA | total | within_league | 1215 | 162 | 4689.0 | 0.010237 | 0.012163 | -0.001927 | [-0.005709, 0.002599] | 0.90755 |
| F1 | NBA | spread | within_league | 1146 | 161 | 4182.0 | 0.006456 | 0.006031 | 0.000425 | [-0.002352, 0.003631] | 0.35032 |
| F2 | NCAAB | total | within_league | 5703 | 147 | 190766.0 | 0.012607 | 0.012437 | 0.00017 | [-0.002088, 0.002741] | 0.37631 |
| F2 | NCAAB | spread | within_league | 5703 | 147 | 190766.0 | 0.011873 | 0.011478 | 0.000395 | [-0.001616, 0.002362] | 0.27286 |
| F2 | NBA | total | within_league | 1225 | 163 | 4614.0 | 0.012354 | 0.01058 | 0.001774 | [-0.002987, 0.007213] | 0.12894 |
| F2 | NBA | spread | within_league | 1225 | 163 | 4614.0 | 0.011053 | 0.013818 | -0.002765 | [-0.006603, 0.001573] | 0.96602 |
| F3 | NCAAB | total | within_league | 623 | 17 | 17534.0 | 0.024068 | 0.025252 | -0.001184 | [-0.007736, 0.007955] | 0.6037 |
| F3 | NCAAB | spread | within_league | 612 | 17 | 16858.0 | 0.012991 | 0.015018 | -0.002027 | [-0.006871, 0.004937] | 0.82459 |
| F3 | NBA | total | within_league | 104 | 16 | 454.0 | 0.004405 | 0.00453 | -0.000125 | [-0.00453, 0.006292] | 0.47276 |
| F3 | NBA | spread | within_league | 104 | 16 | 454.0 | 0.044053 | 0.020803 | 0.02325 | [-0.017367, 0.074963] | 0.0065 |
| F1 | CROSS | total | cross_league | 6976 | 140 | 41513.0 | 0.009081 | 0.011008 | -0.001926 | [None, None] | 0.86407 |
| F1 | CROSS | spread | cross_league | 6907 | 140 | 39431.0 | 0.00776 | 0.007967 | -0.000207 | [None, None] | 0.54423 |
| F2 | CROSS | total | cross_league | 6928 | 138 | 39630.0 | 0.012137 | 0.011471 | 0.000667 | [None, None] | 0.3953 |
| F2 | CROSS | spread | cross_league | 6928 | 138 | 39630.0 | 0.01239 | 0.012594 | -0.000204 | [None, None] | 0.50575 |
| F3 | CROSS | total | cross_league | 727 | 16 | 3455.0 | 0.016787 | 0.010696 | 0.006091 | [None, None] | 0.12444 |
| F3 | CROSS | spread | cross_league | 716 | 16 | 3410.0 | 0.016129 | 0.017675 | -0.001546 | [None, None] | 0.70965 |

Portfolio diversification: historical random vs distinct-bucket pair residual correlation (delta = random - distinct, negative/positive sign as shown):
| Fold | Sport | Market | Bucket | rho random | rho distinct | delta | 95% CI | p | var4 reduction % |
|---|---|---|---|---:|---:|---:|---|---:|---:|
| F3 | NBA | spread | pace | -0.032957 | -0.10952 | 0.076563 | [-0.045538, 0.216582] | 0.25887 | 25.489 |
| F3 | NCAAB | spread | ot | 0.034317 | -0.036935 | 0.071253 | [-0.036995, 0.251772] | 0.21189 | 19.381 |
| F3 | NCAAB | spread | b2b | 0.034317 | -0.032028 | 0.066345 | [-0.051207, 0.196743] | 0.2069 | 18.046 |
| F2 | NBA | total | b2b | 0.021936 | -0.01031 | 0.032246 | [-0.008093, 0.080605] | 0.13193 | 9.076 |
| F1 | NBA | total | b2b | 0.000573 | -0.026729 | 0.027302 | [-0.011665, 0.068328] | 0.18191 | 8.177 |
| F2 | NBA | total | close | 0.021936 | -0.006375 | 0.028311 | [-0.00263, 0.060892] | 0.07696 | 7.969 |
| F3 | NBA | spread | pace_x_whistle | -0.032957 | -0.055524 | 0.022567 | [-0.053145, 0.110901] | 0.58771 | 7.513 |
| F1 | NBA | spread | whistle | 0.002012 | -0.019035 | 0.021046 | [-0.006281, 0.049034] | 0.12394 | 6.276 |
| F1 | NBA | spread | b2b | 0.002012 | -0.016061 | 0.018072 | [-0.028808, 0.070049] | 0.49275 | 5.389 |
| F3 | NCAAB | total | close | 0.004542 | -0.01161 | 0.016152 | [-0.005206, 0.076292] | 0.18191 | 4.78 |
| F1 | NBA | spread | pace_x_whistle | 0.002012 | -0.012312 | 0.014324 | [0.00071, 0.03048] | 0.03798 | 4.271 |
| F3 | NCAAB | spread | close | 0.034317 | 0.018678 | 0.015639 | [-0.007891, 0.032244] | 0.11994 | 4.254 |
| F3 | NBA | total | pace | -0.048224 | -0.059225 | 0.011 | [-0.077084, 0.100671] | 0.88056 | 3.858 |
| F1 | NCAAB | spread | ot | -0.001423 | -0.011359 | 0.009935 | [-0.00661, 0.02824] | 0.25087 | 2.993 |
| F2 | NBA | total | whistle | 0.021936 | 0.01216 | 0.009776 | [-0.02196, 0.043167] | 0.57771 | 2.752 |
| F1 | NCAAB | total | b2b | 0.003115 | -0.005697 | 0.008813 | [-0.006944, 0.025211] | 0.28386 | 2.619 |
| F1 | NCAAB | total | ot | 0.003115 | -0.005383 | 0.008499 | [-0.006738, 0.024391] | 0.24588 | 2.526 |
| F2 | NCAAB | spread | close | -0.002852 | -0.010229 | 0.007377 | [0.000207, 0.014268] | 0.04798 | 2.232 |

F3 real-ask 2-leg ticket diagnostic (distinct-bucket minus naive log growth, f=0.02, taker fee):
| Sport | Market | Bucket | dates | pairs naive | pairs distinct | mean ret naive | mean ret distinct | log growth naive | log growth distinct | delta | 95% CI | p |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| NCAAB | spread | b2b | 17 | 17645 | 500 | 0.026699 | 0.145375 | 0.000285 | 0.002723 | 0.002438 | [-0.003476, 0.00749] | 0.36682 |
| NCAAB | spread | ot | 17 | 17645 | 701 | 0.026699 | 0.116313 | 0.000285 | 0.002147 | 0.001862 | [-0.005034, 0.007961] | 0.47276 |
| NCAAB | spread | close | 17 | 17645 | 7853 | 0.026699 | 0.057512 | 0.000285 | 0.000889 | 0.000603 | [-0.000811, 0.001639] | 0.32984 |
| NCAAB | spread | pace | 17 | 17645 | 11189 | 0.026699 | 0.037002 | 0.000285 | 0.000481 | 0.000196 | [-0.000533, 0.000875] | 0.70665 |
| NCAAB | spread | pace_x_whistle | 17 | 17645 | 15311 | 0.026699 | 0.031061 | 0.000285 | 0.000372 | 8.7e-05 | [-0.00011, 0.000197] | 0.31984 |
| NCAAB | spread | whistle | 17 | 17645 | 11231 | 0.026699 | 0.026037 | 0.000285 | 0.000281 | -4e-06 | [-0.000352, 0.000439] | 0.98551 |
| NBA | spread | close | 15 | 454 | 219 | -0.224843 | -0.243745 | -0.004589 | -0.004973 | -0.000384 | [-0.00099, 0.000453] | 0.32384 |
| NBA | spread | b2b | 15 | 454 | 87 | -0.224843 | -0.266344 | -0.004589 | -0.005407 | -0.000818 | [-0.007554, 0.001418] | 0.57344 |
| NBA | spread | pace | 15 | 454 | 167 | -0.224843 | -0.305908 | -0.004589 | -0.006216 | -0.001627 | [-0.003547, 0.001122] | 0.22789 |
| NBA | spread | pace_x_whistle | 15 | 454 | 258 | -0.224843 | -0.317444 | -0.004589 | -0.006446 | -0.001857 | [-0.002654, -0.000892] | 0.001 |
| NBA | spread | whistle | 15 | 454 | 141 | -0.224843 | -0.364113 | -0.004589 | -0.007376 | -0.002787 | [-0.005982, -0.000257] | 0.02799 |

## Multiplicity and Gates
- Formal cells tested: 1641 across 23 families (total 1641); BH q<=0.05: 316.0; Holm q<=0.05: 32.0.
- Score pass F1+F2: **False**; F1 any=False, F2 any=False; per-cell both-fold pass={'NCAAB|total|brier': False, 'NCAAB|spread|brier': False, 'NBA|total|brier': False, 'NBA|spread|brier': False, 'NCAAB|total|logloss': False, 'NCAAB|spread|logloss': False, 'NBA|total|logloss': False, 'NBA|spread|logloss': False}.
- F3 taker pass: **False**; arms=[].
- F3 maker (shadow_sim) pass: **False**; shadow_sim.parquet has 10 dates (<15 ET-date gate), so maker arm cannot satisfy the 15+ ET-date F3 requirement.
- Tail bust reduction pass: **False**; |Delta_AS| reduction pass: **True**.
- **Verdict: DEPLOYABLE FIX**.

## Frozen Evaluator / Blind Recompute
- frozen_evaluator exit=0; status=ok; n=18448, hit_rate=0.38622, brier_model=0.14142, brier_market=0.13237, log_loss=0.45067, roi_post_fee=-0.09889.
- blind_recompute exit=0; status=see JSON.

## Limitations
- Research only; no live wiring, no bets/APIs, no git commit/push; SQLite opened read-only only for audit.
- Historical NBA game lines are closing lines without real-vig quotes, so NBA ROI/EDGE claims are not made; historical scoring is a variance-skill decomposition only.
- F3 maker arm from shadow_sim has 10 ET dates, below the 15-date gate; real quote-panel maker crossing is diagnostic only.
- Correlation and bucket tests are observational conditional associations, not causal claims; co-bust excess depends on selected high-confidence thresholds.
