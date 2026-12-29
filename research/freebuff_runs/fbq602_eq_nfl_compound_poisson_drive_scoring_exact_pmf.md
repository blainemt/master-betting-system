# FBQ-602: NFL Exact Compound-Poisson Drive-Scoring PMF (Drives x {0,3,6,7,8} Points/Drive) for Exact Score, Alt-Spread & Alt-Total Pricing

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring; zero bets; no API/secrets; no SQLite writes.

## 1. Data, Split & Structural Limits
- Historical games: `data/raw/nfl_games.csv` REG 2020-2026, n=1,887, scored=1,840; seasons={'2020-21': 256, '2021-22': 272, '2022-23': 271, '2023-24': 272, '2024-25': 272, '2025-26': 272, '2026-27': 272}. F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; multi-season expanding WF folds M1-M5 2020-2025; zero gid overlap; Nov 28-29 excluded.
- PBP drive outcomes: PBP play-by-play gzip files (2023-2026) in `research/nfl_specialist/ns9_cos028/raw/` (fixed_drive score deltas) drives=22,862, games=1,040; PBP drive-level data starts 2023, so PBP-enriched variants cover F1/F2/F3 while CP_NW variants cover the 2020-2025 multi-fold WF.
- Causal nfl_week priors: `data/raw/nfl_week_*.csv` team-game scoring/plays/TO/pat/2pt strictly prior-date rolling <=10 games; side rows=3,774 (PBP prior share=0.568).
- Structural limits reported honestly: (a) historical Kalshi mid for NFL 2023-2025 does not exist locally (quote_time_log begins 2026-12-03), so the strict 'beat BOTH B1 and Kalshi mid on F1/F2' gate is unverifiable historically; (b) KXNFLSPREAD/KXNFLTOTAL F3 spans 8 ET dates (<15) while global F3 coverage gate=True; (c) shadow_sim has zero KXNFL rows so no maker claim.

## 2. Exact Compound-Poisson Drive-Scoring PMF
Team score PMF is the exact compound-Poisson discrete distribution `G(z)=exp(lambda*(sum_k p_k z^k - 1))`, `k in {0,3,6,7,8}`, evaluated on unit roots and inverted with an exact discrete FFT (no Monte Carlo, no simulation noise). Home+away score -> total PMF; home-away score -> margin PMF via FFT convolution. `CP_NW` uses causal nfl_week scoring/plays proxies; `CP_PBP` fits causal expected drives (PoissonRegressor on prior-drive features) and drive-outcome multinomial (LogisticRegression on prior drive rates + context) on the train fold only; `CP_*_CREATIVE` adds t2735u creative features (2pt aggression/league trend, pace x pass, pass/TO mismatch, dome x pass, opponent scoring allowed).

### Exact drive-outcome shares (PBP fixed_drive score deltas)
| season | P(0) | P(3) | P(6) | P(7) | P(8) |
|---|---|---|---|---|---|
| 2023-24 | 0.6515 | 0.1483 | 0.0163 | 0.1731 | 0.0107 |
| 2024-25 | 0.6189 | 0.1571 | 0.0229 | 0.1926 | 0.0084 |
| 2025-26 | 0.6123 | 0.1597 | 0.0206 | 0.1975 | 0.0100 |
| 2026-27 | 0.6158 | 0.1595 | 0.0194 | 0.1956 | 0.0097 |

### Key-number mass (REG 2023-2025; exact FFT PMF vs empirical, final-fit diagnostic)
| season | n | mean_total | sd_total | P|m|=3 | P|m|=6 | P|m|=7 | P|m|=10 | P|m|=14 | P(key totals) |
|---|---|---|---|---|---|---|---|---|---|
| 2023-24 | 272 | 43.54 | 13.68 | 0.1397 | 0.0551 | 0.0809 | 0.0368 | 0.0735 | 0.3088 |
| 2024-25 | 272 | 45.82 | 13.11 | 0.1360 | 0.1029 | 0.0735 | 0.0515 | 0.0184 | 0.3051 |
| 2025-26 | 272 | 46.03 | 13.81 | 0.1507 | 0.0404 | 0.0956 | 0.0368 | 0.0404 | 0.2684 |
| MODEL_FFT | 816 | - | - | 0.0597 | 0.0456 | 0.0588 | 0.0515 | 0.0417 | 0.2061 |

## 3. F1/F2 OOS Scoring vs B1_market_close (clustered 95% CI, BH q)
- Hist formal tests=524 total; BH<=0.05=139, Holm<=0.05=0.
- B1 pass F1=False F2=False matched=False cells=0; historical Kalshi-mid baseline available=False; strict both-baseline pass=False.
| fold | market | variant | n_alt_legs | brier | brier_B1 | delta_brier | delta_logloss |
|---|---|---|---|---|---|---|---|
| F1 | total | CP_NW_BASE | 6528 | 0.20928 | 0.19945 | 0.00982 | 0.02232 |
| F1 | total | CP_NW_CREATIVE | 6528 | 0.21188 | 0.19945 | 0.01242 | 0.02758 |
| F1 | total | CP_PBP | 6528 | 0.22791 | 0.19945 | 0.02846 | 0.06696 |
| F1 | total | CP_PBP_CREATIVE | 6528 | 0.22075 | 0.19945 | 0.02130 | 0.04865 |
| F1 | spread | CP_NW_BASE | 7478 | 0.17810 | 0.16055 | 0.01755 | 0.04677 |
| F1 | spread | CP_NW_CREATIVE | 7478 | 0.18034 | 0.16055 | 0.01979 | 0.05246 |
| F1 | spread | CP_PBP | 7478 | 0.17393 | 0.16055 | 0.01338 | 0.03544 |
| F1 | spread | CP_PBP_CREATIVE | 7478 | 0.17905 | 0.16055 | 0.01849 | 0.04875 |
| F2 | total | CP_NW_BASE | 6528 | 0.21544 | 0.20796 | 0.00748 | 0.01659 |
| F2 | total | CP_NW_CREATIVE | 6528 | 0.22577 | 0.20796 | 0.01780 | 0.03867 |
| F2 | total | CP_PBP | 6528 | 0.21114 | 0.20796 | 0.00318 | 0.00648 |
| F2 | total | CP_PBP_CREATIVE | 6528 | 0.21119 | 0.20796 | 0.00323 | 0.00663 |
| F2 | spread | CP_NW_BASE | 7413 | 0.17888 | 0.15942 | 0.01946 | 0.05329 |
| F2 | spread | CP_NW_CREATIVE | 7413 | 0.17837 | 0.15942 | 0.01895 | 0.05230 |
| F2 | spread | CP_PBP | 7413 | 0.17837 | 0.15942 | 0.01895 | 0.05154 |
| F2 | spread | CP_PBP_CREATIVE | 7413 | 0.17848 | 0.15942 | 0.01906 | 0.05170 |

### Multi-season expanding WF 2020-2025 (CP_NW variants vs B1_market_close)
| fold | train | test | market | variant | n | brier | brier_B1 | delta_brier | delta_logloss |
|---|---|---|---|---|---|---|---|---|---|
| M1 | 2020-21 | 2021-22 | total | CP_NW_BASE | 6528 | 0.22035 | 0.21471 | 0.00564 | 0.01156 |
| M1 | 2020-21 | 2021-22 | total | CP_NW_CREATIVE | 6528 | 0.24205 | 0.21471 | 0.02734 | 0.06253 |
| M1 | 2020-21 | 2021-22 | spread | CP_NW_BASE | 7481 | 0.18711 | 0.17508 | 0.01203 | 0.02870 |
| M1 | 2020-21 | 2021-22 | spread | CP_NW_CREATIVE | 7481 | 0.18769 | 0.17508 | 0.01261 | 0.03035 |
| M2 | 2020-21,2021-22 | 2022-23 | total | CP_NW_BASE | 6504 | 0.20956 | 0.20416 | 0.00541 | 0.01166 |
| M2 | 2020-21,2021-22 | 2022-23 | total | CP_NW_CREATIVE | 6504 | 0.23544 | 0.20416 | 0.03128 | 0.06925 |
| M2 | 2020-21,2021-22 | 2022-23 | spread | CP_NW_BASE | 7456 | 0.17549 | 0.16000 | 0.01549 | 0.04298 |
| M2 | 2020-21,2021-22 | 2022-23 | spread | CP_NW_CREATIVE | 7456 | 0.17840 | 0.16000 | 0.01839 | 0.05021 |
| M3 | 2020-21,2021-22,2022-23 | 2023-24 | total | CP_NW_BASE | 6528 | 0.21058 | 0.20472 | 0.00586 | 0.01351 |
| M3 | 2020-21,2021-22,2022-23 | 2023-24 | total | CP_NW_CREATIVE | 6528 | 0.22835 | 0.20472 | 0.02362 | 0.05379 |
| M3 | 2020-21,2021-22,2022-23 | 2023-24 | spread | CP_NW_BASE | 7480 | 0.18098 | 0.16645 | 0.01453 | 0.03935 |
| M3 | 2020-21,2021-22,2022-23 | 2023-24 | spread | CP_NW_CREATIVE | 7480 | 0.18162 | 0.16645 | 0.01517 | 0.04144 |
| M4 | 2020-21,2021-22,2022-23,2023-24 | 2024-25 | total | CP_NW_BASE | 6528 | 0.20928 | 0.19972 | 0.00956 | 0.02150 |
| M4 | 2020-21,2021-22,2022-23,2023-24 | 2024-25 | total | CP_NW_CREATIVE | 6528 | 0.21188 | 0.19972 | 0.01216 | 0.02676 |
| M4 | 2020-21,2021-22,2022-23,2023-24 | 2024-25 | spread | CP_NW_BASE | 7478 | 0.17810 | 0.15809 | 0.02001 | 0.05433 |
| M4 | 2020-21,2021-22,2022-23,2023-24 | 2024-25 | spread | CP_NW_CREATIVE | 7478 | 0.18034 | 0.15809 | 0.02225 | 0.06001 |
| M5 | 2020-21,2021-22,2022-23,2023-24,2024-25 | 2025-26 | total | CP_NW_BASE | 6528 | 0.21544 | 0.20762 | 0.00782 | 0.01757 |
| M5 | 2020-21,2021-22,2022-23,2023-24,2024-25 | 2025-26 | total | CP_NW_CREATIVE | 6528 | 0.22577 | 0.20762 | 0.01814 | 0.03965 |
| M5 | 2020-21,2021-22,2022-23,2023-24,2024-25 | 2025-26 | spread | CP_NW_BASE | 7413 | 0.17888 | 0.15888 | 0.02000 | 0.05472 |
| M5 | 2020-21,2021-22,2022-23,2023-24,2024-25 | 2025-26 | spread | CP_NW_CREATIVE | 7413 | 0.17837 | 0.15888 | 0.01949 | 0.05373 |

### BH<=0.10 hist/multi cells (improvement = delta<0)
| id | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|
| HIST|CP_PBP|total|F1|brier|all_alt|gid|B1_market_close | 6528 | 0.02846 | [0.01792,0.03961] | 0.0010 | 0.0060 |
| HIST|CP_PBP|total|F1|brier|all_alt|date|B1_market_close | 6528 | 0.02846 | [0.01740,0.03890] | 0.0010 | 0.0060 |
| HIST|CP_PBP|total|F1|brier|band35_70|gid|B1_market_close | 2839 | 0.03336 | [0.01958,0.04821] | 0.0010 | 0.0060 |
| HIST|CP_PBP|total|F1|brier|band75_90|gid|B1_market_close | 1088 | 0.04360 | [0.02590,0.06064] | 0.0010 | 0.0060 |
| HIST|CP_PBP|total|F1|logloss|all_alt|gid|B1_market_close | 6528 | 0.06696 | [0.04111,0.09437] | 0.0010 | 0.0060 |
| HIST|CP_PBP|total|F1|logloss|all_alt|date|B1_market_close | 6528 | 0.06696 | [0.04038,0.09029] | 0.0010 | 0.0060 |
| HIST|CP_PBP|total|F1|logloss|band35_70|gid|B1_market_close | 2839 | 0.07308 | [0.04363,0.10483] | 0.0010 | 0.0060 |
| HIST|CP_PBP|total|F1|logloss|band75_90|gid|B1_market_close | 1088 | 0.09922 | [0.06045,0.13934] | 0.0010 | 0.0060 |
| HIST|CP_PBP_CREATIVE|total|F1|brier|all_alt|gid|B1_market_close | 6528 | 0.02130 | [0.01087,0.03196] | 0.0010 | 0.0060 |
| HIST|CP_PBP_CREATIVE|total|F1|brier|all_alt|date|B1_market_close | 6528 | 0.02130 | [0.01062,0.03182] | 0.0010 | 0.0060 |
| HIST|CP_PBP_CREATIVE|total|F1|logloss|all_alt|gid|B1_market_close | 6528 | 0.04865 | [0.02344,0.07369] | 0.0010 | 0.0060 |
| HIST|CP_NW_BASE|spread|F1|brier|all_alt|gid|B1_market_close | 7478 | 0.01755 | [0.00899,0.02629] | 0.0010 | 0.0060 |
| HIST|CP_NW_BASE|spread|F1|brier|all_alt|date|B1_market_close | 7478 | 0.01755 | [0.01038,0.02507] | 0.0010 | 0.0060 |
| HIST|CP_NW_BASE|spread|F1|logloss|all_alt|gid|B1_market_close | 7478 | 0.04677 | [0.02560,0.06688] | 0.0010 | 0.0060 |
| HIST|CP_NW_BASE|spread|F1|logloss|all_alt|date|B1_market_close | 7478 | 0.04677 | [0.02762,0.06658] | 0.0010 | 0.0060 |
| HIST|CP_NW_CREATIVE|spread|F1|brier|all_alt|gid|B1_market_close | 7478 | 0.01979 | [0.01143,0.02799] | 0.0010 | 0.0060 |
| HIST|CP_NW_CREATIVE|spread|F1|brier|all_alt|date|B1_market_close | 7478 | 0.01979 | [0.01292,0.02685] | 0.0010 | 0.0060 |
| HIST|CP_NW_CREATIVE|spread|F1|logloss|all_alt|gid|B1_market_close | 7478 | 0.05246 | [0.03010,0.07453] | 0.0010 | 0.0060 |
| HIST|CP_NW_CREATIVE|spread|F1|logloss|all_alt|date|B1_market_close | 7478 | 0.05246 | [0.03286,0.07235] | 0.0010 | 0.0060 |
| HIST|CP_PBP|spread|F1|brier|all_alt|date|B1_market_close | 7478 | 0.01338 | [0.00629,0.02062] | 0.0010 | 0.0060 |
| HIST|CP_PBP_CREATIVE|spread|F1|brier|all_alt|gid|B1_market_close | 7478 | 0.01849 | [0.00942,0.02689] | 0.0010 | 0.0060 |
| HIST|CP_PBP_CREATIVE|spread|F1|brier|all_alt|date|B1_market_close | 7478 | 0.01849 | [0.01080,0.02620] | 0.0010 | 0.0060 |
| HIST|CP_PBP_CREATIVE|spread|F1|logloss|all_alt|gid|B1_market_close | 7478 | 0.04875 | [0.02668,0.07074] | 0.0010 | 0.0060 |
| HIST|CP_PBP_CREATIVE|spread|F1|logloss|all_alt|date|B1_market_close | 7478 | 0.04875 | [0.02891,0.07023] | 0.0010 | 0.0060 |
| HIST|CP_NW_BASE|spread|F2|brier|all_alt|gid|B1_market_close | 7413 | 0.01946 | [0.01169,0.02748] | 0.0010 | 0.0060 |

## 4. F3 Dec-2026 Real Kalshi Asks (ET slate_date, full coverage gate)
- Global F3 coverage gate=True: quote_time_log 2,989,318 rows / 65,583 legs / 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl 30,802 rows / 23 dates.
- KXNFL series: {'KXNFLSPREAD': {'rows': 869, 'tickers': 869, 'games': 34, 'et_dates': 9, 'date_min': '2026-12-03', 'date_max': '2026-12-25'}, 'KXNFLTOTAL': {'rows': 646, 'tickers': 646, 'games': 34, 'et_dates': 9, 'date_min': '2026-12-03', 'date_max': '2026-12-25'}}; mapped tickers=1515, game-keys mapped=32, scored=29, dropped unsettled=132, alt legs=1251, ET dates=8 (2026-12-03..2026-12-24).

### F3 scoring vs BOTH B1_market_close and Kalshi mid (alt rungs)
| variant | market | band | n | brier | brier_B1 | brier_mid | logloss | logloss_B1 | logloss_mid |
|---|---|---|---|---|---|---|---|---|---|
| CP_NW_BASE | total | all_alt | 527 | 0.17911 | 0.17091 | 0.17004 | 0.53430 | 0.51554 | 0.51206 |
| CP_NW_BASE | total | ya35_70 | 193 | 0.24467 | 0.23694 | 0.23575 | 0.68178 | 0.66662 | 0.66413 |
| CP_NW_BASE | total | ya75_90 | 72 | 0.15113 | 0.14358 | 0.14186 | 0.48290 | 0.46753 | 0.46047 |
| CP_NW_BASE | spread | all_alt | 724 | 0.18244 | 0.15825 | 0.15828 | 0.55026 | 0.48368 | 0.48605 |
| CP_NW_BASE | spread | ya35_70 | 205 | 0.26064 | 0.23151 | 0.22873 | 0.71895 | 0.65545 | 0.64961 |
| CP_NW_BASE | spread | ya75_90 | 20 | 0.24703 | 0.17400 | 0.18668 | 0.68722 | 0.52046 | 0.55800 |
| CP_NW_CREATIVE | total | all_alt | 527 | 0.18555 | 0.17091 | 0.17004 | 0.55200 | 0.51554 | 0.51206 |
| CP_NW_CREATIVE | total | ya35_70 | 193 | 0.23323 | 0.23694 | 0.23575 | 0.66028 | 0.66662 | 0.66413 |
| CP_NW_CREATIVE | total | ya75_90 | 72 | 0.14297 | 0.14358 | 0.14186 | 0.47350 | 0.46753 | 0.46047 |
| CP_NW_CREATIVE | spread | all_alt | 724 | 0.18343 | 0.15825 | 0.15828 | 0.55233 | 0.48368 | 0.48605 |
| CP_NW_CREATIVE | spread | ya35_70 | 205 | 0.25968 | 0.23151 | 0.22873 | 0.71525 | 0.65545 | 0.64961 |
| CP_NW_CREATIVE | spread | ya75_90 | 20 | 0.23052 | 0.17400 | 0.18668 | 0.65362 | 0.52046 | 0.55800 |
| CP_PBP | total | all_alt | 527 | 0.17993 | 0.17091 | 0.17004 | 0.53536 | 0.51554 | 0.51206 |
| CP_PBP | total | ya35_70 | 193 | 0.25199 | 0.23694 | 0.23575 | 0.69722 | 0.66662 | 0.66413 |
| CP_PBP | total | ya75_90 | 72 | 0.15437 | 0.14358 | 0.14186 | 0.49323 | 0.46753 | 0.46047 |
| CP_PBP | spread | all_alt | 724 | 0.18692 | 0.15825 | 0.15828 | 0.56268 | 0.48368 | 0.48605 |
| CP_PBP | spread | ya35_70 | 205 | 0.26614 | 0.23151 | 0.22873 | 0.73066 | 0.65545 | 0.64961 |
| CP_PBP | spread | ya75_90 | 20 | 0.23935 | 0.17400 | 0.18668 | 0.67132 | 0.52046 | 0.55800 |
| CP_PBP_CREATIVE | total | all_alt | 527 | 0.18089 | 0.17091 | 0.17004 | 0.53686 | 0.51554 | 0.51206 |
| CP_PBP_CREATIVE | total | ya35_70 | 193 | 0.25496 | 0.23694 | 0.23575 | 0.70320 | 0.66662 | 0.66413 |
| CP_PBP_CREATIVE | total | ya75_90 | 72 | 0.15574 | 0.14358 | 0.14186 | 0.49493 | 0.46753 | 0.46047 |
| CP_PBP_CREATIVE | spread | all_alt | 724 | 0.18765 | 0.15825 | 0.15828 | 0.56481 | 0.48368 | 0.48605 |
| CP_PBP_CREATIVE | spread | ya35_70 | 205 | 0.26816 | 0.23151 | 0.22873 | 0.73485 | 0.65545 | 0.64961 |
| CP_PBP_CREATIVE | spread | ya75_90 | 20 | 0.23897 | 0.17400 | 0.18668 | 0.67052 | 0.52046 | 0.55800 |
- F3 score pass vs B1=False (0); vs Kalshi mid=False (0); vs BOTH=False (0).

### F3 real-ask taker ROI arms (exact ceil 0.07 fee; spread<=0.05; alt rungs)
| arm | n | games | dates | avg_price | hit_rate | roi_post_fee |
|---|---|---|---|---|---|---|
| CP_NW_BASE|ALL_ALT|35_70|edge | 297 | 29 | 8 | 0.494 | 0.481 | -6.31% |
| CP_NW_BASE|ALL_ALT|35_70|no | 415 | 29 | 8 | 0.541 | 0.487 | -13.30% |
| CP_NW_BASE|ALL_ALT|35_70|yes | 398 | 29 | 8 | 0.506 | 0.555 | 5.59% |
| CP_NW_BASE|ALL_ALT|75_90|edge | 53 | 19 | 6 | 0.814 | 0.792 | -4.52% |
| CP_NW_BASE|ALL_ALT|75_90|no | 342 | 29 | 8 | 0.830 | 0.822 | -2.65% |
| CP_NW_BASE|ALL_ALT|75_90|yes | 92 | 29 | 8 | 0.824 | 0.815 | -2.87% |
| CP_NW_BASE|spread|35_70|edge | 165 | 29 | 8 | 0.505 | 0.448 | -14.58% |
| CP_NW_BASE|spread|35_70|no | 217 | 29 | 8 | 0.555 | 0.558 | -3.07% |
| CP_NW_BASE|spread|35_70|yes | 205 | 29 | 8 | 0.496 | 0.507 | -1.65% |
| CP_NW_BASE|spread|75_90|edge | 30 | 13 | 5 | 0.811 | 0.800 | -3.23% |
| CP_NW_BASE|spread|75_90|no | 253 | 29 | 8 | 0.830 | 0.830 | -1.69% |
| CP_NW_BASE|spread|75_90|yes | 20 | 7 | 4 | 0.808 | 0.750 | -9.09% |
| CP_NW_BASE|total|35_70|edge | 132 | 28 | 8 | 0.480 | 0.523 | 4.55% |
| CP_NW_BASE|total|35_70|no | 198 | 29 | 8 | 0.526 | 0.409 | -25.12% |
| CP_NW_BASE|total|35_70|yes | 193 | 29 | 8 | 0.517 | 0.606 | 12.98% |
| CP_NW_BASE|total|75_90|edge | 23 | 10 | 5 | 0.819 | 0.783 | -6.20% |
| CP_NW_BASE|total|75_90|no | 89 | 29 | 8 | 0.829 | 0.798 | -5.37% |
| CP_NW_BASE|total|75_90|yes | 72 | 29 | 8 | 0.829 | 0.833 | -1.19% |
| CP_PBP_CREATIVE|ALL_ALT|35_70|edge | 303 | 29 | 8 | 0.490 | 0.403 | -21.11% |
| CP_PBP_CREATIVE|ALL_ALT|35_70|no | 415 | 29 | 8 | 0.541 | 0.487 | -13.30% |
| CP_PBP_CREATIVE|ALL_ALT|35_70|yes | 398 | 29 | 8 | 0.506 | 0.555 | 5.59% |
| CP_PBP_CREATIVE|ALL_ALT|75_90|edge | 50 | 18 | 6 | 0.805 | 0.720 | -12.37% |
| CP_PBP_CREATIVE|ALL_ALT|75_90|no | 342 | 29 | 8 | 0.830 | 0.822 | -2.65% |
| CP_PBP_CREATIVE|ALL_ALT|75_90|yes | 92 | 29 | 8 | 0.824 | 0.815 | -2.87% |
| CP_PBP_CREATIVE|spread|35_70|edge | 159 | 29 | 8 | 0.503 | 0.409 | -21.86% |
| CP_PBP_CREATIVE|spread|35_70|no | 217 | 29 | 8 | 0.555 | 0.558 | -3.07% |
| CP_PBP_CREATIVE|spread|35_70|yes | 205 | 29 | 8 | 0.496 | 0.507 | -1.65% |
| CP_PBP_CREATIVE|spread|75_90|edge | 34 | 14 | 6 | 0.806 | 0.676 | -17.80% |
| CP_PBP_CREATIVE|spread|75_90|no | 253 | 29 | 8 | 0.830 | 0.830 | -1.69% |
| CP_PBP_CREATIVE|spread|75_90|yes | 20 | 7 | 4 | 0.808 | 0.750 | -9.09% |
| CP_PBP_CREATIVE|total|35_70|edge | 144 | 27 | 8 | 0.476 | 0.396 | -20.24% |
| CP_PBP_CREATIVE|total|35_70|no | 198 | 29 | 8 | 0.526 | 0.409 | -25.12% |
| CP_PBP_CREATIVE|total|35_70|yes | 193 | 29 | 8 | 0.517 | 0.606 | 12.98% |
| CP_PBP_CREATIVE|total|75_90|edge | 16 | 9 | 5 | 0.802 | 0.812 | -0.76% |
| CP_PBP_CREATIVE|total|75_90|no | 89 | 29 | 8 | 0.829 | 0.798 | -5.37% |
| CP_PBP_CREATIVE|total|75_90|yes | 72 | 29 | 8 | 0.829 | 0.833 | -1.19% |
| CP_PBP|ALL_ALT|35_70|edge | 313 | 29 | 8 | 0.490 | 0.412 | -19.16% |
| CP_PBP|ALL_ALT|35_70|no | 415 | 29 | 8 | 0.541 | 0.487 | -13.30% |
| CP_PBP|ALL_ALT|35_70|yes | 398 | 29 | 8 | 0.506 | 0.555 | 5.59% |
| CP_PBP|ALL_ALT|75_90|edge | 45 | 17 | 6 | 0.805 | 0.733 | -10.76% |
| CP_PBP|ALL_ALT|75_90|no | 342 | 29 | 8 | 0.830 | 0.822 | -2.65% |
| CP_PBP|ALL_ALT|75_90|yes | 92 | 29 | 8 | 0.824 | 0.815 | -2.87% |
| CP_PBP|spread|35_70|edge | 157 | 29 | 8 | 0.503 | 0.414 | -20.90% |
| CP_PBP|spread|35_70|no | 217 | 29 | 8 | 0.555 | 0.558 | -3.07% |
| CP_PBP|spread|35_70|yes | 205 | 29 | 8 | 0.496 | 0.507 | -1.65% |
| CP_PBP|spread|75_90|edge | 31 | 11 | 6 | 0.808 | 0.677 | -17.87% |
| CP_PBP|spread|75_90|no | 253 | 29 | 8 | 0.830 | 0.830 | -1.69% |
| CP_PBP|spread|75_90|yes | 20 | 7 | 4 | 0.808 | 0.750 | -9.09% |
| CP_PBP|total|35_70|edge | 156 | 29 | 8 | 0.476 | 0.410 | -17.32% |
| CP_PBP|total|35_70|no | 198 | 29 | 8 | 0.526 | 0.409 | -25.12% |
| CP_PBP|total|35_70|yes | 193 | 29 | 8 | 0.517 | 0.606 | 12.98% |
| CP_PBP|total|75_90|edge | 14 | 8 | 4 | 0.799 | 0.857 | 5.17% |
| CP_PBP|total|75_90|no | 89 | 29 | 8 | 0.829 | 0.798 | -5.37% |
| CP_PBP|total|75_90|yes | 72 | 29 | 8 | 0.829 | 0.833 | -1.19% |
- F3 ROI both-cluster pass=False (both=0, gid-only=0); roots=[].

## 5. Maker Fill-Conditional Simulation & Multiplicity
- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: score_rows=9989, matched_trades=0, matched_arms=0, maker_tests=0.
- shadow_sim dates=10, series=['KXNBA3PT', 'KXNBAAST', 'KXNBAPTS', 'KXNBAREB', 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNHLPTS']. maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache holds NCAAB totals/spreads and NBA/NHL props only; KXNFLSPREAD/KXNFLTOTAL have zero overlap, so no maker ROI or |Delta_AS| claim is made.
- |Delta_AS| reduction pass=False (n=0).
- Multiplicity: Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored; total tests=524, with p=524, BH<=0.05=139, Holm<=0.05=0, family BH<=0.05=160.

## 6. Frozen Evaluator / Blind Recompute & Guardrails
- Frozen evaluator variant: F3_NFL_CP_PBP_CREATIVE_alt_all; metrics={"n": 1251, "brier": 0.18480568, "brier_model": 0.18480568, "brier_market": 0.16308305, "brier_skill_vs_market": -0.1331998, "log_loss": 0.55303169, "ece_10bin": 0.04315174, "roi_pre_fee": 0.01620884, "roi_post_fee": -0.03106083, "hit_rate": 0.38689049, "p_value_roi_post_fee_le0": 0.61669165}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 1251, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-24)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 1251, "claimed": 1251.0, "units": "count", "recomputed": 1251, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.18480568, "claimed": 0.18480568, "units": "fraction", "recomputed": 0.18480568, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.55303169, "claimed": 0.55303169, "units": "fraction
- Real-vig audit: fs_parlay_legs has only NFL player-prop rows (no game total/spread rows; translated_main_fair game-line rows=0). F1/F2 uses real closing lines from data/raw/nfl_games.csv; F3 ROI uses real Kalshi asks only. Banned translated_main_fair / zero-vig synthetic rows are never used for ROI or EDGE claims. (translated_main_fair game-line rows=0).
- Guardrails: zero translated_main_fair rows; ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; full multi-date Dec-2026 quote_time_log + results.jsonl coverage gate; zero SQLite writes (odds_hist.db opened ?mode=ro audit only); read-only derived inputs; no live wiring/bets/API/secrets/git push; temp prediction dumps deleted.

## 7. Verdict & Why
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).
- **The exact compound-Poisson drive-scoring PMF did not certify the strict both-baseline gate: historical Kalshi mid is unavailable for F1/F2 (only B1_market_close can be tested), KXNFLSPREAD/KXNFLTOTAL F3 spans only 8 ET dates (<15), and F3 real-ask net-of-fee ROI both-cluster pass=False (n=0); no maker overlap (shadow_sim zero KXNFL rows). F1/F2 B1 beat pass=False (cells=0).**
- Gate note: EDGE requires beating BOTH B1_market_close AND Kalshi mid on F1/F2 OOS Brier/logloss (clustered CI, BH q<=0.05) AND positive real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both gid & date CIs>0, q<=0.05). Historical Kalshi mid for NFL 2023-2025 is absent locally, and KXNFLSPREAD/KXNFLTOTAL F3 spans 9 ET dates (<15), so strict both-gate cannot be certified.

## 8. Artifacts
- Script: `fbq602_eq_nfl_compound_poisson_drive_scoring_exact_pmf.py`; Metrics: `fbq602_eq_nfl_compound_poisson_drive_scoring_exact_pmf.json`; Report: `fbq602_eq_nfl_compound_poisson_drive_scoring_exact_pmf.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
