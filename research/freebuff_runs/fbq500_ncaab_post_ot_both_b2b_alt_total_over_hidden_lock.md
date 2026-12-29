# FBQ-500: NCAAB Hidden Locks (IDEA-386) - Post-OT Short-Rest & Both-B2B

## Verdict
- **verdict: NO EDGE** (research only; zero live wiring; no bets).
- EDGE flag: False; DEPLOYABLE_FIX flag: False; coverage gate: True; formal tests: 124 (hist 104, F3 20); BH q<=0.05: 2; Holm q<=0.05: 0.

## Hypothesis
Extend Exp 323 post-OT short-rest (+1.42 pt OVER) and both-B2B fatigue NCAAB total anomalies to KXNCAAMBTOTAL alt-OVER (35-70c and 75-85c YES) and hard UNDER veto (NO 35-70c/75-85c), separating FTA-foul fatigue vs defensive eFG drop-off, strictly vs B1_market_close / real Kalshi asks.

## Data, split and guardrails
- Historical causal dataset: 19,140 NCAAB games with closing lines; seasons {'2024-25': 5761, '2025-26': 5703, '2023-24': 5443, '2026-27': 2233}; dates 2023-11-06..2026-12-23; closing over/under odds nonnull=1.000.
- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; pre-registered mechanism cutoffs fitted on F1 train fatigue games (n=476): fta_rate p60=0.3513, fta_allowed p50=0.3257, def_efg p60=0.5034.
- F3 Dec-2026 real Kalshi asks (ET slate_date via America/New_York; Nov 28-29 excluded; spread <= 0.05; exact ceil taker fee 0.07; DNP excluded; zero translated_main_fair rows).
- F3 coverage: quote_time_log files=490, rows=2,945,500, unique legs=65,197, unique games=1,073, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799 over 22 settled ET dates; full_f3_coverage_gate=True.
- F3 settled KXNCAAMBTOTAL tickers=6,521, game_keys=639, mapped tickers=6,432, mapped games=627, mapped dates=17, alt tickers=6,431, mapping={'direct': 522, 'fuzzy': 108, 'unmapped': 9}, date_match_frac=0.998; reference lines={'closing_line': 6401, 'missing': 27, 'kalshi_main': 4}; panel tickers={'total_pivot_tickers': 10694, 'settled_tickers': 6521, 'unsettled_or_void_excluded': 4173} (unsettled/void/DNP excluded).
- F3 mapped trigger game/date counts (alt settled): games={'any_ot_short': 23, 'both_b2b': 3, 'fatigue_any': 26, 'fta_foul_tilt': 10, 'def_efg_dropoff': 12}, dates={'any_ot_short': 10, 'both_b2b': 2, 'fatigue_any': 11, 'fta_foul_tilt': 5, 'def_efg_dropoff': 6}; small samples: any_ot_short 23 games/10 dates, both_b2b 3 games/2 dates, so the 15-ET-date ROI gate is structurally unreachable for trigger arms.

## Models and B1_market_close baseline
- B1_market_close: closing total line + over/under American-odds de-vig shift + Student-t scale/df fit on train fold only; F3 final B1 sigma=15.404, df=15.12.
- F1: n_train=5,443, n_test=5,761, B1 sigma=15.254, df=13.89.
- F2: n_train=11,204, n_test=5,703, B1 sigma=15.018, df=12.80.
- FATIGUE_CORE location raw coefficients (pts): F1 intercept=0.629, {'any_ot_short': 0.35821927867463565, 'both_b2b': 1.492316428808505}; F2 intercept=0.504, {'any_ot_short': 0.7986849436788921, 'both_b2b': 0.08215544980278727}; F3 final intercept=0.452, {'any_ot_short': 0.7677756249181305, 'both_b2b': -0.0033396919992892933}.
- Pre-registered ablations: DRIFT_ONLY (intercept-only), FATIGUE_MECH (mechanism continuous), T2735U_CREATIVE (creative t2735u PBP/DuckDB candidates + invented interactions).

## Historical OOS F1/F2 vs B1_market_close (FATIGUE_CORE primary)
| fold | trigger | band | n | d_brier | CI_gid | CI_date | q_bh | d_ll | q_bh_ll |
|---|---|---|---|---|---|---|---|---|---|
| F1 | any_ot_short | 35_70 | 1959 | -0.000621 | [-0.003691, 0.002467] | [-0.003768, 0.002908] | 1.0000 | -0.001259 | 1.0000 |
| F1 | any_ot_short | 75_85 | 903 | 0.000413 | [-0.001303, 0.002280] | [-0.001567, 0.002625] | 1.0000 | 0.001538 | 1.0000 |
| F1 | both_b2b | 35_70 | 1478 | 0.004710 | [-0.001133, 0.010923] | [-0.001744, 0.010778] | 1.0000 | 0.010138 | 1.0000 |
| F1 | both_b2b | 75_85 | 681 | 0.003308 | [-0.000259, 0.006952] | [-0.000601, 0.007273] | 1.0000 | 0.011736 | 1.0000 |
| F1 | fatigue_any | 35_70 | 3159 | 0.000768 | [-0.002372, 0.003692] | [-0.002654, 0.004106] | 1.0000 | 0.001694 | 1.0000 |
| F1 | fatigue_any | 75_85 | 1455 | 0.001051 | [-0.000729, 0.002926] | [-0.000911, 0.003267] | 1.0000 | 0.003842 | 1.0000 |
| F1 | fta_foul_tilt | 35_70 | 885 | 0.003357 | [-0.002733, 0.009363] | [-0.003379, 0.010449] | 1.0000 | 0.007291 | 1.0000 |
| F1 | fta_foul_tilt | 75_85 | 402 | 0.000581 | [-0.002634, 0.003869] | [-0.002989, 0.004338] | 1.0000 | 0.002060 | 1.0000 |
| F1 | def_efg_dropoff | 35_70 | 1390 | -0.002230 | [-0.006308, 0.001964] | [-0.006132, 0.001857] | 1.0000 | -0.004845 | 1.0000 |
| F1 | def_efg_dropoff | 75_85 | 639 | -0.000334 | [-0.002770, 0.002231] | [-0.003131, 0.002556] | 1.0000 | -0.000788 | 1.0000 |
| F2 | any_ot_short | 35_70 | 1710 | -0.000523 | [-0.003632, 0.002698] | [-0.003633, 0.002391] | 1.0000 | -0.001181 | 1.0000 |
| F2 | any_ot_short | 75_85 | 802 | 0.000192 | [-0.001495, 0.002174] | [-0.001552, 0.001912] | 1.0000 | 0.000689 | 1.0000 |
| F2 | both_b2b | 35_70 | 1044 | 0.000565 | [-0.002060, 0.003174] | [-0.001737, 0.002638] | 1.0000 | 0.001226 | 1.0000 |
| F2 | both_b2b | 75_85 | 495 | 0.000009 | [-0.001402, 0.001404] | [-0.001225, 0.001068] | 1.0000 | -0.000084 | 1.0000 |
| F2 | fatigue_any | 35_70 | 2616 | -0.000088 | [-0.002335, 0.002119] | [-0.002215, 0.001954] | 1.0000 | -0.000215 | 1.0000 |
| F2 | fatigue_any | 75_85 | 1234 | 0.000326 | [-0.000993, 0.001650] | [-0.000860, 0.001468] | 1.0000 | 0.001091 | 1.0000 |
| F2 | fta_foul_tilt | 35_70 | 948 | 0.000331 | [-0.003230, 0.004197] | [-0.003769, 0.004228] | 1.0000 | 0.000635 | 1.0000 |
| F2 | fta_foul_tilt | 75_85 | 449 | -0.000366 | [-0.002244, 0.001755] | [-0.002223, 0.001673] | 1.0000 | -0.001306 | 1.0000 |
| F2 | def_efg_dropoff | 35_70 | 1314 | 0.000329 | [-0.002989, 0.003613] | [-0.002581, 0.003153] | 1.0000 | 0.000747 | 1.0000 |
| F2 | def_efg_dropoff | 75_85 | 621 | 0.000881 | [-0.001009, 0.002831] | [-0.000939, 0.002649] | 1.0000 | 0.002974 | 1.0000 |

### Ablations and mechanism models (F1/F2)
| model | fold | trigger | band | n | d_brier | CI_gid | q_bh | d_ll | q_bh_ll |
|---|---|---|---|---|---|---|---|---|---|
| DRIFT_ONLY | F1 | fatigue_any | 35_70 | 3159 | -0.000775 | [-0.002183, 0.000650] | 1.0000 | -0.001631 | 1.0000 |
| DRIFT_ONLY | F1 | fatigue_any | 75_85 | 1455 | 0.000069 | [-0.000762, 0.000892] | 1.0000 | 0.000248 | 1.0000 |
| DRIFT_ONLY | F2 | fatigue_any | 35_70 | 2616 | -0.000111 | [-0.001370, 0.001105] | 1.0000 | -0.000234 | 1.0000 |
| DRIFT_ONLY | F2 | fatigue_any | 75_85 | 1234 | 0.000167 | [-0.000586, 0.000947] | 1.0000 | 0.000537 | 1.0000 |
| FATIGUE_MECH | F1 | any_ot_short | 35_70 | 1959 | 0.005765 | [-0.000206, 0.012691] | 1.0000 | 0.012746 | 1.0000 |
| FATIGUE_MECH | F1 | any_ot_short | 75_85 | 903 | 0.003506 | [0.000055, 0.007112] | 1.0000 | 0.011595 | 1.0000 |
| FATIGUE_MECH | F1 | both_b2b | 35_70 | 1478 | 0.009127 | [0.001154, 0.017012] | 1.0000 | 0.019918 | 1.0000 |
| FATIGUE_MECH | F1 | both_b2b | 75_85 | 681 | 0.004680 | [0.000163, 0.009260] | 1.0000 | 0.017059 | 1.0000 |
| FATIGUE_MECH | F1 | fatigue_any | 35_70 | 3159 | 0.005660 | [0.000619, 0.010340] | 1.0000 | 0.012337 | 1.0000 |
| FATIGUE_MECH | F1 | fatigue_any | 75_85 | 1455 | 0.002890 | [0.000216, 0.005779] | 1.0000 | 0.009605 | 1.0000 |
| FATIGUE_MECH | F1 | fta_foul_tilt | 35_70 | 885 | 0.009314 | [-0.001414, 0.020077] | 1.0000 | 0.020461 | 1.0000 |
| FATIGUE_MECH | F1 | fta_foul_tilt | 75_85 | 402 | 0.002664 | [-0.002184, 0.008450] | 1.0000 | 0.009252 | 1.0000 |
| FATIGUE_MECH | F1 | def_efg_dropoff | 35_70 | 1390 | 0.003693 | [-0.001964, 0.009095] | 1.0000 | 0.007730 | 1.0000 |
| FATIGUE_MECH | F1 | def_efg_dropoff | 75_85 | 639 | 0.002441 | [-0.000750, 0.005855] | 1.0000 | 0.006666 | 1.0000 |
| FATIGUE_MECH | F2 | any_ot_short | 35_70 | 1710 | 0.003918 | [-0.000447, 0.008451] | 1.0000 | 0.008241 | 1.0000 |
| FATIGUE_MECH | F2 | any_ot_short | 75_85 | 802 | 0.001304 | [-0.001091, 0.003929] | 1.0000 | 0.004721 | 1.0000 |
| FATIGUE_MECH | F2 | both_b2b | 35_70 | 1044 | -0.002212 | [-0.006270, 0.001825] | 1.0000 | -0.004778 | 1.0000 |
| FATIGUE_MECH | F2 | both_b2b | 75_85 | 495 | -0.000917 | [-0.002844, 0.001326] | 1.0000 | -0.003509 | 1.0000 |
| FATIGUE_MECH | F2 | fatigue_any | 35_70 | 2616 | 0.001762 | [-0.001471, 0.005161] | 1.0000 | 0.003671 | 1.0000 |
| FATIGUE_MECH | F2 | fatigue_any | 75_85 | 1234 | 0.000692 | [-0.001155, 0.002567] | 1.0000 | 0.002395 | 1.0000 |
| FATIGUE_MECH | F2 | fta_foul_tilt | 35_70 | 948 | 0.002657 | [-0.003698, 0.008918] | 1.0000 | 0.005559 | 1.0000 |
| FATIGUE_MECH | F2 | fta_foul_tilt | 75_85 | 449 | 0.000307 | [-0.002817, 0.003690] | 1.0000 | 0.001112 | 1.0000 |
| FATIGUE_MECH | F2 | def_efg_dropoff | 35_70 | 1314 | 0.002230 | [-0.001175, 0.005749] | 1.0000 | 0.004877 | 1.0000 |
| FATIGUE_MECH | F2 | def_efg_dropoff | 75_85 | 621 | 0.001453 | [-0.000463, 0.003503] | 1.0000 | 0.005046 | 1.0000 |
| T2735U_CREATIVE | F1 | any_ot_short | 35_70 | 1959 | 0.006214 | [-0.000085, 0.012697] | 1.0000 | 0.013353 | 1.0000 |
| T2735U_CREATIVE | F1 | any_ot_short | 75_85 | 903 | 0.004091 | [0.000321, 0.007804] | 1.0000 | 0.014245 | 1.0000 |
| T2735U_CREATIVE | F1 | fatigue_any | 35_70 | 3159 | 0.006090 | [0.001409, 0.011177] | 1.0000 | 0.013073 | 1.0000 |
| T2735U_CREATIVE | F1 | fatigue_any | 75_85 | 1455 | 0.003136 | [0.000403, 0.005953] | 1.0000 | 0.010475 | 1.0000 |
| T2735U_CREATIVE | F2 | any_ot_short | 35_70 | 1710 | 0.002792 | [-0.002050, 0.007488] | 1.0000 | 0.005924 | 1.0000 |
| T2735U_CREATIVE | F2 | any_ot_short | 75_85 | 802 | 0.001570 | [-0.001062, 0.004392] | 1.0000 | 0.005894 | 1.0000 |
| T2735U_CREATIVE | F2 | fatigue_any | 35_70 | 2616 | 0.000291 | [-0.003357, 0.003770] | 1.0000 | 0.000672 | 1.0000 |
| T2735U_CREATIVE | F2 | fatigue_any | 75_85 | 1234 | 0.001135 | [-0.000880, 0.003194] | 1.0000 | 0.004241 | 1.0000 |

### Creative t2735u candidate variables (WF univariate, top by p)
| fold | feature | n_high | n_low | delta pts | CI_gid | CI_date | p | q_bh |
|---|---|---|---|---|---|---|---|---|
| F2 | rest_diff | 1373 | 4330 | 1.086 | [0.055, 2.136] | [-0.004, 2.182] | 0.0260 | 0.5997 |
| F1 | pace_trend | 1969 | 2754 | 0.915 | [-0.056, 1.881] | [0.044, 1.786] | 0.0355 | 0.5997 |
| F1 | three_pa_match | 3671 | 1936 | 0.809 | [-0.057, 1.658] | [-0.045, 1.616] | 0.0360 | 0.5997 |
| F1 | pace_vol_5 | 2199 | 3243 | 0.556 | [-0.330, 1.460] | [-0.346, 1.458] | 0.1104 | 0.7840 |
| F1 | fatigue_x_pace | 206 | 5401 | 1.417 | [-0.944, 3.629] | [-1.022, 3.845] | 0.1249 | 0.7840 |
| F1 | close_rate | 2120 | 3487 | 0.484 | [-0.422, 1.367] | [-0.322, 1.331] | 0.1359 | 0.7840 |
| F2 | fouls_pg | 3103 | 2454 | 0.548 | [-0.334, 1.465] | [-0.435, 1.489] | 0.1359 | 0.7840 |
| F1 | three_pa_vol | 2274 | 3168 | 0.532 | [-0.275, 1.414] | [-0.445, 1.503] | 0.1489 | 0.7840 |
| F1 | efg_match | 2813 | 2794 | 0.456 | [-0.410, 1.311] | [-0.323, 1.327] | 0.1539 | 0.7840 |
| F2 | three_pa_vol | 2276 | 3113 | 0.499 | [-0.395, 1.396] | [-0.314, 1.275] | 0.1569 | 0.7840 |
| F2 | three_pa_match | 3168 | 2389 | 0.440 | [-0.502, 1.356] | [-0.491, 1.296] | 0.1744 | 0.7840 |
| F2 | pace_vol_5 | 2115 | 3274 | 0.400 | [-0.503, 1.305] | [-0.411, 1.290] | 0.2049 | 0.7840 |

### Historical real-ask sensitivity (main-line book_game_contract ask, 2024-25/2025-26)
- price_source=book_game_contract; translated_main_fair rows=0; consensus_main rows=0; book_game_contract rows=22992; median ask-fair=0.0238; alt_dist values={'0.0': 22992}; note: main-line book contract ask (alt_dist=0); sensitivity only, not alt rungs.
| season | side | trigger | n | mean_ask | hit_rate | ROI | CI_gid | CI_date | p_le0 |
|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | YES | any_ot_short | 301 | 0.524 | 0.561 | +3.14% | [-6.72%, +13.08%] | [-7.07%, +13.20%] | 0.2784 |
| 2024-25 | YES | both_b2b | 227 | 0.524 | 0.476 | -12.60% | [-24.71%, -0.35%] | [-20.73%, -3.01%] | 0.9955 |
| 2024-25 | YES | fatigue_any | 485 | 0.524 | 0.522 | -4.16% | [-12.45%, +3.84%] | [-11.14%, +3.11%] | 0.8726 |
| 2024-25 | YES | fta_foul_tilt | 134 | 0.525 | 0.530 | -2.70% | [-17.88%, +12.30%] | [-17.10%, +12.09%] | 0.6392 |
| 2024-25 | YES | def_efg_dropoff | 213 | 0.524 | 0.535 | -1.68% | [-13.85%, +10.41%] | [-13.59%, +10.11%] | 0.6172 |
| 2024-25 | NO | any_ot_short | 301 | 0.523 | 0.439 | -19.25% | [-29.61%, -8.83%] | [-28.51%, -9.66%] | 1.0000 |
| 2024-25 | NO | both_b2b | 227 | 0.523 | 0.524 | -3.50% | [-14.84%, +8.55%] | [-13.06%, +4.85%] | 0.7901 |
| 2024-25 | NO | fatigue_any | 485 | 0.523 | 0.478 | -11.94% | [-19.94%, -3.70%] | [-19.21%, -5.05%] | 1.0000 |
| 2024-25 | NO | fta_foul_tilt | 134 | 0.523 | 0.470 | -13.43% | [-28.50%, +1.85%] | [-28.36%, +0.78%] | 0.9680 |
| 2024-25 | NO | def_efg_dropoff | 213 | 0.523 | 0.465 | -14.43% | [-26.54%, -2.34%] | [-26.09%, -3.45%] | 0.9950 |
| 2025-26 | YES | any_ot_short | 285 | 0.524 | 0.488 | -10.35% | [-20.72%, +0.10%] | [-21.26%, +1.21%] | 0.9715 |
| 2025-26 | YES | both_b2b | 174 | 0.523 | 0.437 | -19.53% | [-33.32%, -4.81%] | [-31.51%, -5.71%] | 0.9975 |
| 2025-26 | YES | fatigue_any | 436 | 0.524 | 0.472 | -13.09% | [-21.47%, -4.59%] | [-21.84%, -4.11%] | 0.9990 |
| 2025-26 | YES | fta_foul_tilt | 158 | 0.524 | 0.481 | -11.56% | [-26.67%, +2.48%] | [-26.34%, +3.74%] | 0.9385 |
| 2025-26 | YES | def_efg_dropoff | 219 | 0.524 | 0.457 | -16.12% | [-28.00%, -3.69%] | [-28.90%, -2.68%] | 0.9975 |
| 2025-26 | NO | any_ot_short | 285 | 0.523 | 0.512 | -5.71% | [-16.06%, +4.62%] | [-17.12%, +5.70%] | 0.8476 |
| 2025-26 | NO | both_b2b | 174 | 0.525 | 0.563 | +3.41% | [-10.36%, +17.11%] | [-9.89%, +15.55%] | 0.3213 |
| 2025-26 | NO | fatigue_any | 436 | 0.524 | 0.528 | -2.99% | [-11.35%, +6.23%] | [-12.66%, +5.23%] | 0.7746 |
| 2025-26 | NO | fta_foul_tilt | 158 | 0.524 | 0.519 | -4.54% | [-18.61%, +9.43%] | [-18.82%, +10.05%] | 0.7301 |
| 2025-26 | NO | def_efg_dropoff | 219 | 0.523 | 0.543 | +0.04% | [-11.82%, +11.84%] | [-12.93%, +12.95%] | 0.5137 |

## F3 Dec-2026 real Kalshi ask taker arms (alt rungs, net of exact ceil fee)
| trigger | arm | n | games | dates | mean_ask | hit_rate | ROI | CI_gid | CI_date | p_le0 | q_bh |
|---|---|---|---|---|---|---|---|---|---|---|---|
| any_ot_short | OVER_YES_35_70 | 17 | 11 | 5 | 0.574 | 0.412 | -30.69% | [-87.25%, +24.30%] | [-83.97%, -8.44%] | 1.0000 | 1.0000 |
| any_ot_short | OVER_YES_75_85 | 34 | 23 | 10 | 0.800 | 0.824 | +0.68% | [-17.66%, +15.23%] | [-11.08%, +12.18%] | 0.4383 | 1.0000 |
| any_ot_short | UNDER_NO_35_70 | 16 | 12 | 5 | 0.538 | 0.625 | +11.98% | [-41.25%, +63.52%] | [-31.19%, +56.06%] | 0.3273 | 1.0000 |
| any_ot_short | UNDER_NO_75_85 | 30 | 20 | 9 | 0.806 | 0.900 | +9.44% | [-7.00%, +21.35%] | [-10.10%, +19.35%] | 0.1359 | 1.0000 |
| both_b2b | OVER_YES_35_70 | 3 | 2 | 2 | 0.640 | 0.667 | +1.01% | [-100.00%, +50.38%] | [-100.00%, +50.38%] | 0.2534 | 1.0000 |
| both_b2b | OVER_YES_75_85 | 5 | 3 | 2 | 0.812 | 0.800 | -3.15% | [-39.76%, +22.70%] | [-20.00%, +22.70%] | 0.7556 | 1.0000 |
| both_b2b | UNDER_NO_35_70 | 2 | 2 | 2 | 0.390 | 0.500 | +21.95% | [-100.00%, +150.00%] | [-100.00%, +150.00%] | 0.2549 | 1.0000 |
| both_b2b | UNDER_NO_75_85 | 4 | 3 | 2 | 0.797 | 1.000 | +22.70% | [+19.05%, +24.22%] | [+22.45%, +23.46%] | 0.0005 | 0.0310 |
| fatigue_any | OVER_YES_35_70 | 20 | 13 | 6 | 0.584 | 0.450 | -25.50% | [-76.11%, +20.13%] | [-71.79%, +3.09%] | 0.9615 | 1.0000 |
| fatigue_any | OVER_YES_75_85 | 39 | 26 | 11 | 0.802 | 0.821 | +0.19% | [-16.53%, +15.09%] | [-9.43%, +10.32%] | 0.4803 | 1.0000 |
| fatigue_any | UNDER_NO_35_70 | 18 | 14 | 6 | 0.522 | 0.611 | +12.82% | [-39.27%, +61.48%] | [-36.91%, +48.94%] | 0.2904 | 1.0000 |
| fatigue_any | UNDER_NO_75_85 | 34 | 23 | 10 | 0.805 | 0.912 | +10.99% | [-3.50%, +21.75%] | [-4.86%, +19.54%] | 0.0655 | 1.0000 |
| fta_foul_tilt | OVER_YES_35_70 | 8 | 5 | 4 | 0.590 | 0.250 | -59.02% | [-100.00%, +14.29%] | [-100.00%, +30.43%] | 0.9625 | 1.0000 |
| fta_foul_tilt | OVER_YES_75_85 | 17 | 10 | 5 | 0.804 | 0.765 | -6.74% | [-35.65%, +21.16%] | [-19.15%, +24.03%] | 0.6887 | 1.0000 |
| fta_foul_tilt | UNDER_NO_35_70 | 7 | 6 | 4 | 0.489 | 0.857 | +68.54% | [+6.37%, +117.39%] | [-17.36%, +118.69%] | 0.0600 | 1.0000 |
| fta_foul_tilt | UNDER_NO_75_85 | 13 | 9 | 5 | 0.802 | 1.000 | +22.07% | [+20.36%, +23.46%] | [+20.87%, +24.03%] | 0.0005 | 0.0310 |
| def_efg_dropoff | OVER_YES_35_70 | 11 | 6 | 4 | 0.585 | 0.545 | -9.77% | [-82.73%, +47.06%] | [-41.97%, +35.14%] | 0.7061 | 1.0000 |
| def_efg_dropoff | OVER_YES_75_85 | 18 | 12 | 6 | 0.804 | 0.889 | +8.33% | [-19.39%, +22.66%] | [-9.96%, +23.18%] | 0.2724 | 1.0000 |
| def_efg_dropoff | UNDER_NO_35_70 | 11 | 8 | 4 | 0.528 | 0.636 | +16.09% | [-45.46%, +66.39%] | [-34.64%, +39.94%] | 0.2914 | 1.0000 |
| def_efg_dropoff | UNDER_NO_75_85 | 18 | 11 | 6 | 0.802 | 0.833 | +1.63% | [-30.44%, +21.87%] | [-29.51%, +18.11%] | 0.4723 | 1.0000 |
- F3 probability diagnostics vs real ask: {'all_mapped_alt_yes': {'n': 6315, 'hit_rate': 0.5122723673792557, 'mean_model': 0.5249854510327766, 'mean_market': 0.5312224861441014, 'brier_model': 0.12675215387843755, 'brier_market': 0.12641816310372128, 'd_brier': 0.00033399077471624037, 'logloss_model': 0.4126382669616176, 'logloss_market': 0.41155983957356823, 'd_ll': 0.0010784273880492553, 'n_clusters_gid': 614, 'ci_gid': {'d_brier': [-0.0006551597822824516, 0.001613521599323658], 'd_ll': [-0.0034879740783308978, 0.007778481121607771]}, 'p_gid': {'d_brier': 0.6831584207896052, 'd_ll': 0.5957021489255372}, 'n_clusters_date': 17, 'ci_date': {'d_brier': [-0.0007887541840655838, 0.0015790145008330514], 'd_ll': [-0.003478094375734001, 0.005882162321061531]}, 'p_date': {'d_brier': 0.7086456771614192, 'd_ll': 0.6426786606696652}, 'p_cons': {'d_brier': 0.7086456771614192, 'd_ll': 0.6426786606696652}, 'n_games': 614, 'n_dates': 17}, 'trigger_union_alt_yes_35_85': {'n': 67, 'hit_rate': 0.7313432835820896, 'mean_model': 0.745608420482469, 'mean_market': 0.726865671641791, 'brier_model': 0.16830571588215187, 'brier_market': 0.1646358208955224, 'd_brier': 0.0036698949866295003, 'logloss_model': 0.515407664352029, 'logloss_market': 0.5049117577621233, 'd_ll': 0.010495906589905657, 'n_clusters_gid': 25, 'ci_gid': {'d_brier': [-0.004373257401104138, 0.013413267345050096], 'd_ll': [-0.013075630666909789, 0.04194246167338206]}, 'p_gid': {'d_brier': 0.8115942028985508, 'd_ll': 0.7706146926536732}, 'n_clusters_date': 10, 'ci_date': {'d_brier': [-0.003095575118670573, 0.011333444531265597], 'd_ll': [-0.009537213536198309, 0.03549040189309752]}, 'p_date': {'d_brier': 0.8455772113943029, 'd_ll': 0.7876061969015492}, 'p_cons': {'d_brier': 0.8455772113943029, 'd_ll': 0.7876061969015492}, 'n_games': 25, 'n_dates': 10}}.
- Frozen evaluator primary F3 alt panel: rows=6315, variant=FATIGUE_CORE, n=6315, hit_rate=0.5123, brier_model=0.12675, brier_market=0.12642, log_loss=0.41264, roi_post_fee=-6.00%, roi_ci_cluster=[-9.67%, -2.31%]; blind_result=PROMOTE_OK, blind_n=6315.

## Maker fill-conditional simulation (shadow_sim.parquet)
- shadow NCAAB KXNCAAMBTOTAL rows=1758, dates=10, games=270, mapped rows=1731, mapping={'direct': 232, 'fuzzy': 35, 'unmapped': 3}; maker ROI pass=False, maker AS pass=False; note: Diagnostic maker sim; shadow_sim has 10 NCAAB dates (<15), so no maker ROI/EDGE claim. Fill-conditional adverse selection priced via L_bid/L_1c strict min ask <= L pre-tip..
- Active maker diagnostic cells are tiny (max n=13, max fills=6, max dates=4): fill-conditional adverse selection (`adverse_vs_all`) and ROI CIs are wide/undefined; all cells fail the required 15-ET-date and n_fill>=20 gate, so no maker ROI/EDGE claim is made even where a diagnostic bootstrap p-value is small.
| cell | n | dates | n_fill_bid | roi_fill_bid | CI_gid | CI_date | adverse_vs_all |
|---|---|---|---|---|---|---|---|
| any_ot_short|OVER_YES_35_70 | 11 | 4 | 0 | - | - | - | - |
| any_ot_short|OVER_YES_75_85 | 4 | 1 | 0 | - | - | - | - |
| any_ot_short|UNDER_NO_35_70 | 12 | 4 | 4 | +22.95% | [-100.00%, +57.48%] | [-100.00%, +53.06%] | 0.1667 |
| both_b2b|OVER_YES_35_70 | 1 | 1 | 0 | - | - | - | - |
| both_b2b|UNDER_NO_35_70 | 1 | 1 | 1 | +163.16% | - | - | 0.0000 |
| fatigue_any|OVER_YES_35_70 | 12 | 4 | 0 | - | - | - | - |
| fatigue_any|OVER_YES_75_85 | 4 | 1 | 0 | - | - | - | - |
| fatigue_any|UNDER_NO_35_70 | 13 | 4 | 5 | +41.84% | [-53.05%, +118.58%] | [+16.28%, +53.06%] | 0.1846 |
| fta_foul_tilt|OVER_YES_35_70 | 4 | 2 | 0 | - | - | - | - |
| fta_foul_tilt|OVER_YES_75_85 | 2 | 1 | 0 | - | - | - | - |
| fta_foul_tilt|UNDER_NO_35_70 | 5 | 2 | 2 | +86.92% | [+44.93%, +163.16%] | [+44.93%, +163.16%] | 0.0000 |
| def_efg_dropoff|OVER_YES_35_70 | 6 | 3 | 0 | - | - | - | - |
| def_efg_dropoff|OVER_YES_75_85 | 3 | 1 | 0 | - | - | - | - |
| def_efg_dropoff|UNDER_NO_35_70 | 8 | 3 | 3 | +53.06% | [+44.93%, +57.48%] | [+53.06%, +53.06%] | 0.3750 |

## Gate detail
- Trigger x band primary prob pass: none; edge cells: none.
- Per-cell pass flags: {'any_ot_short|35_70': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'any_ot_short|75_85': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'both_b2b|35_70': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'both_b2b|75_85': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'fatigue_any|35_70': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'fatigue_any|75_85': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'fta_foul_tilt|35_70': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'fta_foul_tilt|75_85': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'def_efg_dropoff|35_70': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}, 'def_efg_dropoff|75_85': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_taker_pass': False, 'F3_arms_pass': []}}.
- Maker tests (BH within maker diagnostic family): [{'cell': 'any_ot_short|OVER_YES_35_70', 'tag': 'bid', 'n': 11, 'n_games': 7, 'n_dates': 4, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'any_ot_short|OVER_YES_35_70', 'tag': 'bid1c', 'n': 11, 'n_games': 7, 'n_dates': 4, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'any_ot_short|OVER_YES_75_85', 'tag': 'bid', 'n': 4, 'n_games': 4, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'any_ot_short|OVER_YES_75_85', 'tag': 'bid1c', 'n': 4, 'n_games': 4, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'any_ot_short|UNDER_NO_35_70', 'tag': 'bid', 'n': 12, 'n_games': 8, 'n_dates': 4, 'n_fill': 4, 'p_raw': 0.2942430703624733, 'ci_gid': [-1.0, 0.5748031496062992], 'ci_date': [-1.0, 0.5306122448979592], 'roi_fill_ceil': 0.2295081967213115, 'adverse_vs_all': 0.16666666666666663, 'q_bh': 1.0}, {'cell': 'any_ot_short|UNDER_NO_35_70', 'tag': 'bid1c', 'n': 12, 'n_games': 8, 'n_dates': 4, 'n_fill': 5, 'p_raw': 0.44488977955911824, 'ci_gid': [-1.0, 0.5337423312883437], 'ci_date': [-1.0, 0.5151515151515152], 'roi_fill_ceil': 0.06382978723404258, 'adverse_vs_all': 0.016666666666666607, 'q_bh': 1.0}, {'cell': 'both_b2b|OVER_YES_35_70', 'tag': 'bid', 'n': 1, 'n_games': 1, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': None, 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'both_b2b|OVER_YES_35_70', 'tag': 'bid1c', 'n': 1, 'n_games': 1, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': None, 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'both_b2b|UNDER_NO_35_70', 'tag': 'bid', 'n': 1, 'n_games': 1, 'n_dates': 1, 'n_fill': 1, 'p_raw': 1.0, 'ci_gid': None, 'ci_date': None, 'roi_fill_ceil': 1.631578947368421, 'adverse_vs_all': 0.0, 'q_bh': 1.0}, {'cell': 'both_b2b|UNDER_NO_35_70', 'tag': 'bid1c', 'n': 1, 'n_games': 1, 'n_dates': 1, 'n_fill': 1, 'p_raw': 1.0, 'ci_gid': None, 'ci_date': None, 'roi_fill_ceil': 1.631578947368421, 'adverse_vs_all': 0.0, 'q_bh': 1.0}, {'cell': 'fatigue_any|OVER_YES_35_70', 'tag': 'bid', 'n': 12, 'n_games': 8, 'n_dates': 4, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fatigue_any|OVER_YES_35_70', 'tag': 'bid1c', 'n': 12, 'n_games': 8, 'n_dates': 4, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fatigue_any|OVER_YES_75_85', 'tag': 'bid', 'n': 4, 'n_games': 4, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fatigue_any|OVER_YES_75_85', 'tag': 'bid1c', 'n': 4, 'n_games': 4, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fatigue_any|UNDER_NO_35_70', 'tag': 'bid', 'n': 13, 'n_games': 9, 'n_dates': 4, 'n_fill': 5, 'p_raw': 0.1283987915407855, 'ci_gid': [-0.5305164319248826, 1.185792349726776], 'ci_date': [0.16279069767441862, 0.5306122448979592], 'roi_fill_ceil': 0.41843971631205684, 'adverse_vs_all': 0.18461538461538463, 'q_bh': 0.8987915407854986}, {'cell': 'fatigue_any|UNDER_NO_35_70', 'tag': 'bid1c', 'n': 13, 'n_games': 9, 'n_dates': 4, 'n_fill': 6, 'p_raw': 0.24486730095142714, 'ci_gid': [-1.0, 0.8518518518518519], 'ci_date': [-1.0, 0.5151515151515152], 'roi_fill_ceil': 0.25000000000000006, 'adverse_vs_all': 0.05128205128205121, 'q_bh': 1.0}, {'cell': 'fta_foul_tilt|OVER_YES_35_70', 'tag': 'bid', 'n': 4, 'n_games': 3, 'n_dates': 2, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fta_foul_tilt|OVER_YES_35_70', 'tag': 'bid1c', 'n': 4, 'n_games': 3, 'n_dates': 2, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fta_foul_tilt|OVER_YES_75_85', 'tag': 'bid', 'n': 2, 'n_games': 2, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fta_foul_tilt|OVER_YES_75_85', 'tag': 'bid1c', 'n': 2, 'n_games': 2, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'fta_foul_tilt|UNDER_NO_35_70', 'tag': 'bid', 'n': 5, 'n_games': 4, 'n_dates': 2, 'n_fill': 2, 'p_raw': 0.0005339028296849973, 'ci_gid': [0.4492753623188404, 1.631578947368421], 'ci_date': [0.44927536231884047, 1.631578947368421], 'roi_fill_ceil': 0.8691588785046728, 'adverse_vs_all': 0.0, 'q_bh': 0.006600660066006601}, {'cell': 'fta_foul_tilt|UNDER_NO_35_70', 'tag': 'bid1c', 'n': 5, 'n_games': 4, 'n_dates': 2, 'n_fill': 2, 'p_raw': 0.0005299417064122947, 'ci_gid': [0.42857142857142866, 1.631578947368421], 'ci_date': [0.42857142857142866, 1.631578947368421], 'roi_fill_ceil': 0.8518518518518519, 'adverse_vs_all': 0.0, 'q_bh': 0.006600660066006601}, {'cell': 'def_efg_dropoff|OVER_YES_35_70', 'tag': 'bid', 'n': 6, 'n_games': 4, 'n_dates': 3, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'def_efg_dropoff|OVER_YES_35_70', 'tag': 'bid1c', 'n': 6, 'n_games': 4, 'n_dates': 3, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': [None, None], 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'def_efg_dropoff|OVER_YES_75_85', 'tag': 'bid', 'n': 3, 'n_games': 3, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'def_efg_dropoff|OVER_YES_75_85', 'tag': 'bid1c', 'n': 3, 'n_games': 3, 'n_dates': 1, 'n_fill': 0, 'p_raw': 1.0, 'ci_gid': [None, None], 'ci_date': None, 'roi_fill_ceil': None, 'adverse_vs_all': None, 'q_bh': 1.0}, {'cell': 'def_efg_dropoff|UNDER_NO_35_70', 'tag': 'bid', 'n': 8, 'n_games': 5, 'n_dates': 3, 'n_fill': 3, 'p_raw': 0.0007072135785007072, 'ci_gid': [0.44927536231884047, 0.5748031496062992], 'ci_date': [0.5306122448979592, 0.5306122448979592], 'roi_fill_ceil': 0.5306122448979592, 'adverse_vs_all': 0.375, 'q_bh': 0.006600660066006601}, {'cell': 'def_efg_dropoff|UNDER_NO_35_70', 'tag': 'bid1c', 'n': 8, 'n_games': 5, 'n_dates': 3, 'n_fill': 4, 'p_raw': 0.25375453133091663, 'ci_gid': [-1.0, 0.5625000000000001], 'ci_date': [-1.0, 0.5151515151515152], 'roi_fill_ceil': 0.2820512820512821, 'adverse_vs_all': 0.125, 'q_bh': 1.0}].
- Hard UNDER veto note: hard UNDER veto tested as UNDER_NO 35-70 and 75-85 alt arms; requires same F1/F2 probability pass + F3 ROI gate.

## Artifacts
- Script: `fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.py`
- Metrics: `fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.json`
- Report: `fbq500_ncaab_post_ot_both_b2b_alt_total_over_hidden_lock.md`
- Shared tools/inputs: `fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py`, `maker_fill_simulator.py`, `frozen_evaluator.py`, `blind_recompute.py`, `verify_study_evidence.py`, `fs_parlay_legs.parquet`, `fbq404_work/shadow_sim.parquet`.
- Read-only SQLite not opened; raw prediction temp dumps deleted after frozen/blind evals; no bets/APIs/secrets/live wiring/git commit/push.
