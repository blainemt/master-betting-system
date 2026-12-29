# FBQ-526: NBA Circadian Jet-Lag, Cross-Country Travel & Early-Tip Fatigue Index -> 1Q/1H Scoring Drop & Veteran 2H Fade

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Engineered a causal Circadian & Travel Fatigue Index (tip hour in the team's home timezone / body clock, eastward timezone shift, West-team early East tip, 3-in-4 / 4-in-6 density, altitude Denver/Utah, prior-10-game age>=30 starter-minute share) and tested it strictly vs B1_market_close / real Kalshi asks on 1Q/1H alt-totals, full-game alt-totals/spreads, and veteran starter fade props on F1/F2/F3.

Artifacts: `fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.py`, `fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.json`, this report, and a 5-line verified summary in `MASTER_FINDINGS.md`.

## 1. Coverage and data audit
- **F3 coverage gate:** quote_time_log unique legs=65,198, ET dates=23 (2026-12-03..2026-12-25); results.jsonl rows=30,799, settled binary=30,434, settled ET dates=21; gate=True.
- **Guardrail 1 (real-vig):** fs_parlay_legs NBA audit `{'nba_rows': 779307, 'price_source_counts': {'translated_main_fair': 631421, 'consensus_main': 147886}, 'translated_main_fair_used': 0}`; translated_main_fair rows used=0. F1/F2 use real ESPN/DraftKings closing lines and real-vig consensus_main props; F3 uses real Kalshi asks only.
- **Historical games:** n=3,648 by season {'2023-24': 1216, '2024-25': 1220, '2025-26': 1212}; dropped missing close=1; Q1 outcome coverage by season {'2023-24': 1205, '2024-25': 1214, '2025-26': 1118}; 1H split coverage by season {'2023-24': 0, '2024-25': 0, '2025-26': 1206}; tip_et_hour cov=1.000; age30 share10 cov=0.963.
- **Q1 data validation:** team Q1 points summed from `player_q1.pkl` match 2025-26 summary linescores r=0.99998 (pre-validated offline); Q1 coverage by season {'2023-24': 1205, '2024-25': 1214, '2025-26': 1118}.
- **Historical consensus_main player props:** rows=146,289, seasons={'2023-24': 49163, '2024-25': 50030, '2025-26': 47096}, dates=472, games=1284, price_source={'consensus_main': 146289}.
- **F3 pregame real-ask panels:** TOTAL legs=6780 (games=117, dates=18); SPREAD legs=7697 (games=117, dates=18).
- **F3 pregame player props:** n=26817, dates=16, games=104, dnp_dropped=0, box_cov=1.000, circadian_join_cov=1.000, vet_starter_rows=4893.
- **F3 live halftime panel:** earliest period==3 snapshot per event; lines=4031, events=116, ET dates=19, markets={'TOTAL': 2476, 'SPREAD': 1555}, h1_join_cov=0.857.
- **Guardrail 2 (ET):** all UTC timestamps converted to America/New_York ET `slate_date`; Nov 28-29 excluded.
- **Circadian index definition:** circadian_index = max(0, 19.5 - tip_body_clock_hour)_hours + 0.75*eastward_tz + 0.5*three_in_four + 0.5*four_in_six + 1.0*altitude_visitor + 0.5*b2b; tip_body_clock_hour = tip ET hour shifted to the team's home timezone; west_early_east = West/Mountain home team on road tipping <=15.5 ET in East; age30_starter_share10 = prior-10-game share of starter minutes by age>=30 players.

## 2. Mechanism tests
### 2.1 2025-26 2H-minus-1H fade (games=1231)
- Conditional fade cells=42; negative-and-significant fade cells=0.
| outcome | feature | n | coef | CI95 (gid) | p |
|---|---|---|---|---|---|
| fade_total | veteran_x_early | 2450 | -3.451786 | [-7.7012, 1.0446] | 0.065 |
| fade_for | veteran_x_early | 2450 | -2.032471 | [-4.6548, 0.8575] | 0.077 |
| fade_for | age30_starter_share10 | 2360 | -1.339135 | [-3.7733, 1.1625] | 0.147 |
| fade_margin | age30_starter_share10 | 2360 | -1.892109 | [-6.0522, 1.9240] | 0.169 |
| fade_for | veteran_team | 2360 | -0.446971 | [-1.4254, 0.5359] | 0.191 |
| fade_total | veteran_team | 2360 | -0.418898 | [-1.6086, 0.7932] | 0.242 |
| fade_margin | veteran_team | 2360 | -0.475044 | [-1.9915, 1.0926] | 0.265 |
| fade_total | age30_starter_share10 | 2360 | -0.786161 | [-3.8800, 2.1193] | 0.306 |
| fade_margin | veteran_x_early | 2450 | -0.613157 | [-3.7300, 2.5674] | 0.335 |
| fade_total | early_body_clock | 2450 | -0.610166 | [-3.7899, 2.6377] | 0.375 |
| fade_total | body_clock_shift | 2450 | +0.060625 | [-0.3689, 0.4970] | 0.382 |
| fade_total | tip_body_clock_hour | 2450 | +0.060625 | [-0.3434, 0.4879] | 0.385 |

### 2.2 2024-26 1Q scoring drop (games with Q1 outcome)
- Q1 mechanism cells=26; negative-and-significant drop cells=0.
| outcome | feature | n | coef | CI95 (gid) | p |
|---|---|---|---|---|---|
| q1_margin | away_tip_body_clock_hour | 3537 | -0.105196 | [-0.2549, 0.0303] | 0.074 |
| q1_margin | away_veteran_team | 3413 | -0.246315 | [-0.8228, 0.3304] | 0.203 |
| q1_margin | away_age30_starter_share10 | 3413 | -0.021277 | [-1.4542, 1.4828] | 0.494 |
| q1_margin | away_west_early_east | 3537 | +0.011721 | [-2.8047, 2.8940] | 0.501 |
| q1_margin | away_veteran_x_early | 3537 | +0.002107 | [-1.8012, 1.9172] | 0.522 |
| q1_total | away_veteran_team | 3413 | +0.072407 | [-0.5475, 0.6534] | 0.580 |
| q1_total | circ_diff | 3522 | +0.020439 | [-0.1721, 0.2116] | 0.583 |
| q1_margin | away_early_body_clock | 3537 | +0.118838 | [-1.0500, 1.3061] | 0.584 |
| q1_total | away_circadian_index | 3537 | +0.012117 | [-0.1397, 0.1624] | 0.589 |
| q1_total | away_age30_starter_share10 | 3413 | +0.234597 | [-1.2117, 1.6113] | 0.616 |
| q1_total | away_early_body_clock | 3537 | +0.262603 | [-0.9025, 1.3654] | 0.655 |
| q1_total | away_veteran_x_circadian | 3537 | +0.075317 | [-0.2866, 0.4182] | 0.661 |

## 3. Historical F1/F2 OOS vs B1_market_close
### q1_total
| Fold | n_train_g | n_test_g | test dates | B1 Brier | B1 logloss | sigma | df |
|---|---|---|---|---|---|---|---|
| F1 | 1205 | 1214 | 163 | 0.2319 | 0.6561 | 8.096 | 25.0 |
| F2 | 2419 | 1118 | 163 | 0.2312 | 0.6549 | 8.067 | 25.0 |
| Fold | Feature | dBrier | dLogLoss | coef |
|---|---|---|---|---|
| F1 | away_t_q4_fade10 | -0.000851 | -0.001810 | +0.098072 |
| F1 | away_body_clock_shift | -0.000710 | -0.001534 | +0.071016 |
| F1 | away_tip_body_clock_hour | -0.000710 | -0.001534 | +0.071016 |
| F1 | away_alt_x_q4_fade | -0.000507 | -0.001086 | +0.031085 |
| F1 | away_t_q4_fade_trend | -0.000347 | -0.000749 | +0.031483 |
| F1 | away_altitude_visitor | -0.000329 | -0.000729 | +0.056042 |
| F2 | away_three_in4_x_starter_trunc | -0.000401 | -0.000863 | -0.066596 |
| F2 | away_circ_x_3in4 | -0.000247 | -0.000524 | +0.037556 |
| F2 | away_late_body_clock | -0.000231 | -0.000504 | +0.026948 |
| F2 | away_three_in_four | -0.000169 | -0.000351 | +0.039204 |
| F2 | away_veteran_x_alt | -0.000109 | -0.000235 | +0.045405 |
| F2 | home_t_q4_fade10 | -0.000096 | -0.000204 | +0.014046 |

### total
| Fold | n_train_g | n_test_g | test dates | B1 Brier | B1 logloss | sigma | df |
|---|---|---|---|---|---|---|---|
| F1 | 1216 | 1220 | 163 | 0.2416 | 0.6762 | 17.713 | 25.0 |
| F2 | 2436 | 1212 | 163 | 0.2416 | 0.6762 | 17.644 | 25.0 |
| Fold | Feature | dBrier | dLogLoss | coef |
|---|---|---|---|---|
| F1 | away_t_q4_fade10 | -0.000320 | -0.000656 | +0.017644 |
| F1 | away_altitude_visitor | -0.000288 | -0.000592 | +0.032164 |
| F1 | away_stack_alt30 | -0.000288 | -0.000592 | +0.032164 |
| F1 | away_three_in_four | -0.000182 | -0.000374 | -0.012669 |
| F1 | away_b2b | -0.000156 | -0.000320 | -0.013576 |
| F1 | home_early_body_clock | -0.000152 | -0.000315 | -0.018748 |
| F2 | away_altitude_visitor | -0.000638 | -0.001323 | +0.062638 |
| F2 | away_stack_alt30 | -0.000638 | -0.001323 | +0.062638 |
| F2 | away_alt_x_q4_fade | -0.000404 | -0.000868 | +0.060849 |
| F2 | home_circadian_index | -0.000348 | -0.000719 | -0.048876 |
| F2 | away_body_clock_shift | -0.000232 | -0.000479 | +0.036517 |
| F2 | away_tip_body_clock_hour | -0.000232 | -0.000479 | +0.036517 |

### spread
| Fold | n_train_g | n_test_g | test dates | B1 Brier | B1 logloss | sigma | df |
|---|---|---|---|---|---|---|---|
| F1 | 1216 | 1220 | 163 | 0.2323 | 0.6571 | 13.610 | 25.0 |
| F2 | 2436 | 1212 | 163 | 0.2339 | 0.6603 | 13.586 | 25.0 |
| Fold | Feature | dBrier | dLogLoss | coef |
|---|---|---|---|---|
| F1 | circ_diff | -0.000257 | -0.000538 | +0.071884 |
| F1 | rest_adv | -0.000221 | -0.000474 | +0.040619 |
| F1 | away_t_q4_fade_trend | -0.000205 | -0.000443 | -0.021018 |
| F1 | home_circadian_index | -0.000180 | -0.000368 | -0.038012 |
| F1 | home_b2b | -0.000146 | -0.000304 | -0.036138 |
| F1 | away_very_early_body_clock | -0.000145 | -0.000303 | -0.019875 |
| F2 | away_t_pace10 | -0.000279 | -0.000586 | +0.034771 |
| F2 | home_fatigue_stack | -0.000272 | -0.000590 | -0.045366 |
| F2 | circ_diff | -0.000266 | -0.000594 | +0.070293 |
| F2 | away_four_in_six | -0.000199 | -0.000420 | +0.030391 |
| F2 | home_b2b | -0.000138 | -0.000299 | -0.045526 |
| F2 | away_t_3p_trend | -0.000129 | -0.000283 | -0.015343 |

### Supplementary 2025-26 chronological split (1H total / Q1 total)
- **h1_total** (S25): n_test=516 games=516 dates=66 B1 Brier=0.2358 logloss=0.6643; top=[('away_two_plus_fatigue', -0.000407), ('away_circ_x_3in4', -0.0004), ('away_three_in_four', -0.000357), ('rest_adv', -0.000276), ('away_east2_x_q4_fade', -0.000276)]
- **q1_total** (S25): n_test=487 games=487 dates=66 B1 Brier=0.2297 logloss=0.6515; top=[('rest_adv', -0.001503), ('home_b2b', -0.001104), ('away_three_in4_x_starter_trunc', -0.00075), ('circ_diff', -0.000658), ('away_early_x_3in4', -0.000525)]

## 4. Historical consensus_main veteran fade props (F1/F2)
- **F1:** n_test=50030 games=435 dates=161 B1 Brier=0.2447 logloss=0.6823; top=[('four_in_six', -0.0), ('three_in_four', -0.0), ('veteran_x_alt', 0.0), ('altitude_visitor', 0.0), ('west_early_east', 0.0)]
- **F2:** n_test=47096 games=428 dates=159 B1 Brier=0.2454 logloss=0.6838; top=[('veteran_x_alt', 0.0), ('late_body_clock', 0.0), ('altitude_visitor', 0.0), ('west_early_east', 0.0), ('veteran_x_early', 0.0)]

Descriptive F1-F2 consensus_main under-side ROI (real-vig closing ask, exact ceil fee):
| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI |
|---|---|---|---|---|---|---|---|---|
| vet_starter_under_all | 9823 | 1089 | 464 | 0.528 | 0.540 | -5.60% | [-7.69%, -3.52%] | [-7.67%, -3.52%] |
| vet_starter_under_early_body | 1756 | 177 | 113 | 0.511 | 0.537 | -8.30% | [-13.20%, -2.92%] | [-13.14%, -2.85%] |
| vet_starter_under_3in4 | 2509 | 360 | 243 | 0.534 | 0.540 | -4.68% | [-8.24%, -0.98%] | [-8.45%, -0.78%] |
| vet_starter_under_altitude | 71 | 11 | 11 | 0.577 | 0.540 | +3.12% | [-20.81%, +28.54%] | [-20.93%, +28.31%] |
| vet_starter_under_fatigue_stack>=1 | 2572 | 370 | 250 | 0.535 | 0.540 | -4.51% | [-8.19%, -0.61%] | [-8.19%, -0.75%] |
| under_all | 73143 | 1284 | 472 | 0.523 | 0.541 | -6.70% | [-7.40%, -5.99%] | [-7.46%, -6.04%] |

## 5. F3 Dec-2026 real-ask taker arms (exact ceil 0.07 fee)
### Pregame KXNBATOTAL
- Unconditional: n=6780, games=117, dates=18, hit=0.500, mean_ask=0.508, ROI=-4.54% gidCI=[-4.60%, -4.47%] dateCI=[-4.69%, -4.39%].
| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI |
|---|---|---|---|---|---|---|---|---|
| model_best_tau00 | 133 | 5 | 4 | 0.301 | 0.292 | -2.30% | [-36.06%, +26.88%] | [-38.80%, +26.66%] |
| model_best_tau02 | 87 | 5 | 4 | 0.368 | 0.334 | +4.40% | [-29.96%, +30.95%] | [-34.10%, +30.65%] |
| model_fat_circ_top20_best_tau00 | 25 | 1 | 1 | 0.440 | 0.350 | +20.35% | NA | NA |
| model_fat_circ_ge3_best_tau00 | 25 | 1 | 1 | 0.440 | 0.350 | +20.35% | NA | NA |
| model_fat_away_altitude_visitor_best_tau00 | 133 | 5 | 4 | 0.301 | 0.292 | -2.30% | [-34.40%, +25.48%] | [-38.80%, +26.66%] |
| model_fat_away_veteran_team_best_tau00 | 26 | 1 | 1 | 0.423 | 0.280 | +42.86% | NA | NA |
| model_fat_away_fatigue_stack>=1_best_tau00 | 133 | 5 | 4 | 0.301 | 0.292 | -2.30% | [-34.47%, +25.25%] | [-38.80%, +26.66%] |
| under_fat_circ_top20 | 754 | 26 | 10 | 0.476 | 0.506 | -8.71% | [-25.61%, +7.02%] | [-21.84%, +5.76%] |
| under_fat_circ_ge3 | 638 | 22 | 10 | 0.494 | 0.510 | -6.14% | [-20.69%, +9.63%] | [-15.38%, +6.27%] |
| under_fat_away_early_body_clock | 87 | 3 | 2 | 0.379 | 0.499 | -26.27% | [-40.83%, -12.28%] | [-40.83%, -18.78%] |
| under_fat_away_west_early_east | 29 | 1 | 1 | 0.310 | 0.509 | -40.83% | NA | NA |
| under_fat_away_three_in_four | 521 | 18 | 7 | 0.582 | 0.505 | +11.66% | [-15.61%, +39.35%] | [-3.08%, +35.36%] |
| under_fat_away_altitude_visitor | 143 | 5 | 4 | 0.336 | 0.481 | -32.46% | [-69.90%, +5.51%] | [-77.19%, -9.97%] |
| under_fat_away_veteran_team | 1102 | 38 | 14 | 0.417 | 0.501 | -19.41% | [-33.19%, -4.62%] | [-33.23%, -4.49%] |
| under_fat_away_fatigue_stack>=1 | 1128 | 39 | 13 | 0.525 | 0.496 | +2.57% | [-13.50%, +19.88%] | [-6.51%, +12.03%] |
| under_fat_away_fatigue_stack>=2 | 347 | 12 | 5 | 0.550 | 0.503 | +6.13% | [-27.45%, +40.67%] | [-6.99%, +38.20%] |

### Pregame KXNBASPREAD
- Unconditional: n=7697, games=117, dates=18, hit=0.500, mean_ask=0.507, ROI=-4.39% gidCI=[-4.46%, -4.33%] dateCI=[-4.55%, -4.25%].
| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI |
|---|---|---|---|---|---|---|---|---|
| model_best_tau00 | 193 | 11 | 8 | 0.373 | 0.350 | +1.44% | [-16.10%, +17.51%] | [-18.02%, +13.05%] |
| model_best_tau02 | 22 | 2 | 2 | 0.545 | 0.403 | +28.89% | [+16.28%, +39.72%] | [+16.28%, +39.72%] |
| model_fat_circ_top20_best_tau00 | 193 | 11 | 8 | 0.373 | 0.350 | +1.44% | [-14.66%, +17.57%] | [-18.70%, +13.27%] |
| model_fat_circ_ge3_best_tau00 | 193 | 11 | 8 | 0.373 | 0.350 | +1.44% | [-15.15%, +17.84%] | [-19.81%, +13.27%] |
| model_fat_away_veteran_team_best_tau00 | 61 | 4 | 3 | 0.361 | 0.370 | -7.17% | [-40.25%, +35.79%] | [-54.48%, +21.40%] |
| model_fat_away_fatigue_stack>=1_best_tau00 | 142 | 8 | 7 | 0.345 | 0.344 | -4.78% | [-23.43%, +16.28%] | [-22.74%, +10.36%] |
| fade_away_fat_circ_top20 | 368 | 26 | 10 | 0.899 | 0.791 | +11.69% | [+1.48%, +22.03%] | [+1.85%, +20.13%] |
| fade_away_fat_circ_ge3 | 311 | 22 | 10 | 0.887 | 0.796 | +9.48% | [-2.69%, +21.23%] | [-0.35%, +18.66%] |
| fade_away_fat_away_early_body_clock | 45 | 3 | 2 | 0.822 | 0.778 | +3.73% | [-7.08%, +18.23%] | [+2.30%, +8.43%] |
| fade_away_fat_away_three_in_four | 263 | 18 | 7 | 0.779 | 0.773 | -1.12% | [-19.79%, +15.63%] | [-10.53%, +13.16%] |
| fade_away_fat_away_altitude_visitor | 70 | 5 | 4 | 0.729 | 0.760 | -6.08% | [-29.67%, +15.36%] | [-33.67%, +15.97%] |
| fade_away_fat_away_veteran_team | 661 | 38 | 14 | 0.711 | 0.738 | -5.66% | [-20.62%, +6.89%] | [-16.26%, +5.00%] |
| fade_away_fat_away_fatigue_stack>=1 | 560 | 39 | 13 | 0.793 | 0.779 | -0.17% | [-12.30%, +10.81%] | [-11.10%, +11.97%] |
| fade_away_fat_away_fatigue_stack>=2 | 158 | 12 | 5 | 0.816 | 0.810 | -0.91% | [-16.87%, +15.07%] | [-21.61%, +12.93%] |

### Pregame player props (veteran starter fade)
| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI |
|---|---|---|---|---|---|---|---|---|
| all_props | 26817 | 104 | 16 | 0.500 | 0.510 | -4.66% | [-4.73%, -4.59%] | [-4.77%, -4.53%] |
| under_all | 13407 | 104 | 16 | 0.602 | 0.613 | -4.21% | [-5.60%, -2.76%] | [-5.39%, -3.17%] |
| vet_starter_under_all | 2447 | 96 | 16 | 0.583 | 0.589 | -3.45% | [-6.93%, +0.18%] | [-6.74%, -0.49%] |
| vet_starter_under_early_body_clock | 89 | 3 | 2 | 0.596 | 0.622 | -6.48% | [-18.48%, -1.15%] | [-12.61%, -1.15%] |
| vet_starter_under_very_early_body_clock | 24 | 1 | 1 | 0.542 | 0.648 | -18.19% | NA | NA |
| vet_starter_under_west_early_east | 24 | 1 | 1 | 0.542 | 0.648 | -18.19% | NA | NA |
| vet_starter_under_three_in_four | 458 | 25 | 6 | 0.576 | 0.582 | -3.40% | [-11.44%, +4.75%] | [-7.07%, +2.69%] |
| vet_starter_under_altitude_visitor | 38 | 3 | 2 | 0.816 | 0.651 | +22.43% | [+7.99%, +50.48%] | [+7.99%, +39.98%] |
| vet_starter_under_b2b | 236 | 15 | 4 | 0.597 | 0.584 | -0.15% | [-11.82%, +13.53%] | [-19.90%, +13.73%] |
| vet_starter_under_fatigue_stack>=1 | 563 | 31 | 8 | 0.586 | 0.586 | -2.34% | [-9.38%, +5.53%] | [-7.25%, +8.54%] |
| vet_starter_under_circ_top20 | 496 | 26 | 10 | 0.581 | 0.598 | -5.17% | [-13.13%, +3.54%] | [-12.71%, +1.14%] |
| under_all_three_in_four | 2615 | 31 | 6 | 0.607 | 0.606 | -2.29% | [-5.81%, +1.46%] | [-3.25%, -0.54%] |
| under_all_altitude_visitor | 264 | 4 | 3 | 0.602 | 0.622 | -5.41% | [-9.74%, -0.94%] | [-11.78%, -2.32%] |
| under_all_early_body_clock | 408 | 4 | 2 | 0.586 | 0.612 | -6.47% | [-11.12%, +1.58%] | [-9.90%, -2.16%] |

### Live halftime (2H) TOTAL/SPREAD
- Unconditional: n=6908, games=98, dates=17, hit=0.500, mean_ask=0.507, ROI=-4.16% gidCI=[-4.25%, -4.08%] dateCI=[-4.27%, -4.06%].
| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI |
|---|---|---|---|---|---|---|---|---|
| best_side_tau00 | 2686 | 98 | 17 | 0.382 | 0.371 | -1.22% | [-12.61%, +9.35%] | [-14.63%, +9.11%] |
| best_side_tau02 | 2142 | 96 | 17 | 0.380 | 0.361 | +0.77% | [-12.48%, +14.12%] | [-15.59%, +13.39%] |
| total_best_tau00 | 1704 | 90 | 16 | 0.327 | 0.348 | -9.83% | [-22.87%, +3.57%] | [-25.07%, +2.85%] |
| total_best_tau02 | 1385 | 90 | 16 | 0.314 | 0.332 | -9.64% | [-26.21%, +6.56%] | [-28.35%, +4.90%] |
| spread_best_tau00 | 982 | 87 | 12 | 0.477 | 0.412 | +11.46% | [-4.90%, +26.86%] | [-3.77%, +22.88%] |
| spread_best_tau02 | 757 | 73 | 12 | 0.499 | 0.413 | +16.16% | [-3.90%, +35.61%] | [-2.11%, +29.48%] |
| fat_circ_top20_best_tau00 | 504 | 17 | 9 | 0.395 | 0.402 | -5.31% | [-27.10%, +15.68%] | [-23.25%, +13.81%] |
| fat_circ_ge3_best_tau00 | 567 | 19 | 9 | 0.402 | 0.409 | -5.30% | [-23.99%, +13.14%] | [-22.67%, +8.73%] |
| fat_away_early_body_clock_best_tau00 | 90 | 3 | 2 | 0.378 | 0.334 | +8.11% | [-42.36%, +25.73%] | [+0.69%, +19.24%] |
| fat_away_three_in_four_best_tau00 | 365 | 12 | 6 | 0.277 | 0.367 | -27.69% | [-58.73%, -0.34%] | [-70.00%, -7.63%] |
| fat_away_altitude_visitor_best_tau00 | 106 | 4 | 4 | 0.406 | 0.385 | +1.49% | [-32.00%, +31.67%] | [-32.00%, +31.67%] |
| fat_away_veteran_team_best_tau00 | 860 | 33 | 13 | 0.390 | 0.343 | +8.89% | [-8.84%, +26.81%] | [-7.82%, +20.26%] |
| fat_away_fatigue_stack>=1_best_tau00 | 844 | 29 | 11 | 0.392 | 0.396 | -4.59% | [-22.93%, +12.74%] | [-23.73%, +8.50%] |
| fat_away_fatigue_stack>=2_best_tau00 | 264 | 9 | 4 | 0.280 | 0.360 | -25.30% | [-70.36%, +8.98%] | [-82.03%, +5.93%] |
| fat_circ_top20_under_total | 421 | 16 | 8 | 0.504 | 0.552 | -11.09% | [-26.23%, +4.72%] | [-22.90%, -0.41%] |
| fat_circ_ge3_under_total | 471 | 18 | 8 | 0.520 | 0.548 | -7.51% | [-23.16%, +7.41%] | [-14.65%, +1.69%] |
| fat_away_early_body_clock_under_total | 82 | 3 | 2 | 0.366 | 0.508 | -29.96% | [-53.45%, +4.01%] | [-53.45%, -19.84%] |
| fat_away_three_in_four_under_total | 289 | 12 | 6 | 0.616 | 0.562 | +6.77% | [-16.12%, +31.96%] | [-13.02%, +32.20%] |
| fat_away_altitude_visitor_under_total | 94 | 4 | 4 | 0.436 | 0.448 | -5.64% | [-49.83%, +47.09%] | [-49.83%, +41.76%] |
| fat_away_veteran_team_under_total | 710 | 31 | 12 | 0.506 | 0.521 | -5.64% | [-19.94%, +8.41%] | [-19.38%, +12.55%] |
| fat_away_fatigue_stack>=1_under_total | 701 | 28 | 10 | 0.542 | 0.546 | -3.29% | [-17.61%, +10.34%] | [-13.32%, +11.52%] |
| fat_away_fatigue_stack>=2_under_total | 221 | 9 | 4 | 0.647 | 0.580 | +8.82% | [-22.23%, +37.05%] | [-12.13%, +32.62%] |

## 6. Guardrail-3 shadow maker diagnostic
- No maker-priced ROI or |Delta_AS| gate claim is made: shadow_sim cache has 10 ET dates (<15-date gate), so maker fill-conditional cells are diagnostic only.
- ok=True, shadow_cache_rows=9989, shadow ET dates=10, NBA rows=5536, NBA dates=9.
- **NBA_ALL**: n=5536, dates=9, fills(bid)=677, fill_rate=0.122, y_all=0.5004, y_fill=0.5362, AS=0.0358, ROI_fill=-3.61% gidCI=[-9.20%, +1.70%]; 1c fills=1476 ROI_fill_1c=-2.92%.
- **NBA_35_65_ALL**: n=419, dates=9, fills(bid)=80, fill_rate=0.191, y_all=0.4916, y_fill=0.4500, AS=-0.0416, ROI_fill=-4.94% gidCI=[-33.49%, +21.89%]; 1c fills=130 ROI_fill_1c=-2.42%.
- **NBA_80_92_YES**: n=881, dates=9, fills(bid)=143, fill_rate=0.162, y_all=0.8558, y_fill=0.8462, AS=-0.0097, ROI_fill=-1.55% gidCI=[-9.29%, +5.09%]; 1c fills=283 ROI_fill_1c=-1.53%.

## 7. Frozen evaluator + blind recompute
- Primary F3 prediction table: variant=f3_live_halftime_fade_model, raw_rc=0, blind_result=PROMOTE_OK, metrics={"n": 6908, "hit_rate": 0.5, "brier": 0.1319971197819767, "brier_model": 0.1319971197819767, "brier_market": 0.1264394614939201, "brier_skill_vs_market": -0.04395509299384237, "log_loss": 0.410910814520107, "log_loss_market": 0.39323036892320407, "ece_10bin": 0.028002111528973785, "roi_pre_fee": -0.013807832432988061, "roi_post_fee": -0.04158053193112923, "cluster_col": "gid", "n_clusters": 98}.
- Temp prediction CSV/claims deleted after evaluation; only compact JSON/MD/scripts remain.

## 8. Multiplicity and gate verdict
- Formal tests=1884 (finite p=1872); BH q<=0.05=0; Holm p<=0.05=0; B=2000 gid/ET-date clustered bootstrap.
- Hist F1 checks={'delta_brier|gid': False, 'delta_brier|date': False, 'delta_logloss|gid': False, 'delta_logloss|date': False, 'strict_same_task_feature': False}; F2 checks={'delta_brier|gid': False, 'delta_brier|date': False, 'delta_logloss|gid': False, 'delta_logloss|date': False, 'strict_same_task_feature': False}; hist_score_pass=False.
- F3 ROI pass=False; pass arms=[].
- Best F1/F2 dBrier=-0.001503 (SUPP25|S25|q1_total|rest_adv|delta_brier|gid, q_BH=1.000, n=2435); best F3 ROI=+42.86% (F3|f3_total|model_fat_away_veteran_team_best_tau00|gid, n=26, dates=1, q_BH=NA).
- **EDGE=False**, **DEPLOYABLE_FIX=False**, **Verdict=NO EDGE**.
- Diagnosis: Historical 1H team scores only exist locally for 2025-26 (2023-24/2024-25 absent); 1Q team outcomes are available for all 3 seasons via player_q1 PBP (validated r=0.99998 vs 2025-26 Q1 linescores; 2023-24 1205/1216, 2024-25 1214/1220, 2025-26 1118/1212 games). Q1 alt-total WF tests on F1/F2 + supplementary 2025-26 chronological 1H; 2H fade mechanism on 2025-26 + Dec-2026 F3 live halftime lines.

Guardrails: read-only derived inputs; odds_hist.db opened read-only via DuckDB; no live wiring/API/secrets/bets/git push.
