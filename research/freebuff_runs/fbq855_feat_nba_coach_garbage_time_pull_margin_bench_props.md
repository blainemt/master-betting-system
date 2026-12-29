# FBQ-855: Coach-Specific Garbage-Time Pull Margin from PBP -> Starter UNDER & Bench OVER Prop Tails

- Study: `FBQ855` | generated: 2026-12-28T03:57:57Z | seed: 8552026 | B=2000 game+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 630 | BH q<=0.05: 0 (beneficial 0) | Holm<=0.05: 0 (beneficial 0) | coverage gate=True

## Strongest Counterargument
Closing spread already prices blowout risk; PBP coach pull metrics have weak season-to-season persistence (raw pull-margin corr 0.17/-0.11/-0.08 across seasons), and any small residual faces exact taker fees, spread<=0.05 filter and clustered uncertainty. The fixed Dec-13..26 F3 test window has only 6-8 ET dates with main-line MR-80 prop rows (max 8; 14 calendar days), so the >=15-date EDGE gate is unreachable by construction.

## Data, Structural Gaps & Guardrails
- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main): rows=73,146 (raw 73,943, Nov 28-29 excluded 797), seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1284, dates=472; fair==ask rate=0.000000; avg vig (po+pu-1)=0.0685; banned `translated_main_fair` used=0 (available rows by source: {'consensus_main': 147886, 'translated_main_fair': 631421}).
- PBP coach-pull extraction (read-only local PBP): 2023-24/2024-25 ESPN play-by-play cache, 2025-26 `summary_slim` JSON, 2026-27 raw summaries; team-game rows=8,256, player-game rows=88,994; games/season={'2023-24': 1231, '2024-25': 1230, '2025-26': 1230, '2026-27': 437}; pull-event coverage=0.844; `margin_q3` matches `pbp_team.pkl` exactly on 2025-26 (r=1.000, mean abs diff=0.0).
- **Coach identity limitation:** no head-coach names exist in local PBP/box JSON; the coach is proxied by the team-coach regime (team identity, EB-shrunk), same limitation as FBQ-590/715/788. Coach changes mid-season are not separately identified.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=568, quote rows(all sports)=3,265,062; NBA prop quote tickers=27,533 across 20 ET dates; settled NBA prop tickers=14,250 across 17 ET dates; results finalized binary=31,141; entry sides near T-60=28,233 (14,126 tickers); main-line rows=5,315 (5,315 tickers, 17 ET dates); matched box rows=5,315, unmatched=0, DNP excluded=0; MR-80 excluded proj_minutes<=18: 305 (plus missing 0); B1 close matched rows=727; featured rows=5,010, tickers=5,010, ET dates=17, games=109, date range=['2026-12-03', '2026-12-25']; role fallback rows=381; ET quote-vs-box mismatches=0.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2026-12-03..2026-12-12 then expanding by ET date for test 2026-12-13..2026-12-26; zero game overlap; no Nov 28-29 fitting; ET slate dates converted from UTC timestamps to America/New_York.
- Guardrails: no synthetic-ask/translated_main_fair rows; real-vig consensus_main hist + real Kalshi asks F3; exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim (taker only, no shadow-fill claim); no naive independent SGP baseline; no secret/API/bets; read-only inputs (no SQLite opened).

## Coach Pull-Margin Persistence (PBP raw, team-season)
| metric | corr 23-24->24-25 | corr 24-25->25-26 | corr 25-26->26-27 | team sd 2025-26 |
|---|---|---|---|---|
| raw_pull_margin | 0.175 | -0.110 | -0.082 | 1.256 |
| raw_first_pull_clock | 0.384 | 0.394 | 0.047 | 1.860 |
| raw_pull_rate15 | -0.112 | 0.391 | -0.059 | 0.130 |
| raw_q4min_blow | 0.313 | 0.559 | 0.234 | 0.796 |
| raw_bench_q4 | 0.313 | 0.559 | 0.234 | 3.978 |

## Historical F1/F2 OOS vs B1_market_close (real-vig consensus, clustered B=2000)
| fold | cell | model | n_train | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | STARTER_UNDER | BASE | 13901 | 14795 | 161 | 0.00069 | 0.00139 | [+0.00054, +0.00228] | [+0.00054, +0.00228] | 0.9995 |
| F1 | STARTER_UNDER | COACH | 13901 | 14795 | 161 | 0.00093 | 0.00190 | [+0.00084, +0.00298] | [+0.00084, +0.00298] | 0.9995 |
| F1 | STARTER_UNDER_BLOW | BASE | 6360 | 6625 | 118 | 0.00113 | 0.00227 | [+0.00041, +0.00413] | [+0.00051, +0.00417] | 0.9940 |
| F1 | STARTER_UNDER_BLOW | COACH | 6360 | 6625 | 118 | 0.00141 | 0.00285 | [+0.00076, +0.00504] | [+0.00067, +0.00497] | 0.9955 |
| F1 | BENCH_OVER | BASE | 5254 | 6460 | 161 | 0.00114 | 0.00232 | [+0.00008, +0.00459] | [+0.00014, +0.00461] | 0.9795 |
| F1 | BENCH_OVER | COACH | 5254 | 6460 | 161 | 0.00309 | 0.00633 | [+0.00308, +0.00957] | [+0.00325, +0.00962] | 1.0000 |
| F1 | BENCH_OVER_BLOW | BASE | 2312 | 2980 | 118 | 0.00583 | 0.01206 | [+0.00674, +0.01724] | [+0.00690, +0.01733] | 1.0000 |
| F1 | BENCH_OVER_BLOW | COACH | 2312 | 2980 | 118 | 0.00711 | 0.01461 | [+0.00878, +0.02077] | [+0.00865, +0.02014] | 1.0000 |
| F2 | STARTER_UNDER | BASE | 28696 | 14399 | 159 | -0.00001 | -0.00004 | [-0.00064, +0.00062] | [-0.00067, +0.00057] | 0.4723 |
| F2 | STARTER_UNDER | COACH | 28696 | 14399 | 159 | 0.00004 | 0.00007 | [-0.00079, +0.00090] | [-0.00071, +0.00088] | 0.5772 |
| F2 | STARTER_UNDER_BLOW | BASE | 12985 | 5556 | 114 | 0.00049 | 0.00098 | [-0.00071, +0.00261] | [-0.00054, +0.00262] | 0.8841 |
| F2 | STARTER_UNDER_BLOW | COACH | 12985 | 5556 | 114 | 0.00058 | 0.00115 | [-0.00077, +0.00314] | [-0.00085, +0.00304] | 0.8881 |
| F2 | BENCH_OVER | BASE | 11714 | 5955 | 159 | 0.00038 | 0.00076 | [-0.00074, +0.00215] | [-0.00078, +0.00234] | 0.8501 |
| F2 | BENCH_OVER | COACH | 11714 | 5955 | 159 | 0.00076 | 0.00155 | [-0.00041, +0.00361] | [-0.00042, +0.00365] | 0.9330 |
| F2 | BENCH_OVER_BLOW | BASE | 5292 | 2300 | 114 | 0.00133 | 0.00273 | [+0.00019, +0.00539] | [+0.00009, +0.00565] | 0.9805 |
| F2 | BENCH_OVER_BLOW | COACH | 5292 | 2300 | 114 | 0.00148 | 0.00311 | [-0.00151, +0.00761] | [-0.00120, +0.00785] | 0.9120 |

Historical positive d values mean model worse than B1; negative means better.

## Historical F1/F2 Fee-Adjusted ROI (real-vig consensus implied ask proxy; exact taker fee; price-matched placebo)
| fold | cell | model+arm | n | dates | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | STARTER_UNDER | BASE + ALL | 14795 | 161 | 0.510 | 0.538 | -8.58% | [-10.32%, -6.88%] | [-10.42%, -6.85%] | -8.58% |
| F1 | STARTER_UNDER | BASE + EDGE0 | 269 | 102 | 0.498 | 0.545 | -11.88% | [-21.34%, -2.54%] | [-20.74%, -2.65%] | -8.09% |
| F1 | STARTER_UNDER | BASE + EDGE2 | 34 | 21 | 0.676 | 0.541 | +20.51% | [-10.50%, +49.98%] | [-12.91%, +45.79%] | -8.31% |
| F1 | STARTER_UNDER | COACH + ALL | 14795 | 161 | 0.510 | 0.538 | -8.58% | [-10.23%, -6.83%] | [-10.38%, -6.87%] | -8.58% |
| F1 | STARTER_UNDER | COACH + EDGE0 | 703 | 120 | 0.521 | 0.543 | -7.53% | [-14.48%, -0.72%] | [-13.79%, -1.01%] | -8.32% |
| F1 | STARTER_UNDER | COACH + EDGE2 | 216 | 61 | 0.542 | 0.543 | -3.76% | [-14.62%, +8.14%] | [-14.28%, +7.04%] | -8.36% |
| F1 | STARTER_UNDER_BLOW | BASE + ALL | 6625 | 118 | 0.507 | 0.538 | -9.04% | [-11.41%, -6.59%] | [-11.56%, -6.56%] | -9.04% |
| F1 | STARTER_UNDER_BLOW | BASE + EDGE0 | 228 | 69 | 0.509 | 0.558 | -11.99% | [-22.87%, -0.20%] | [-22.91%, -1.41%] | -7.98% |
| F1 | STARTER_UNDER_BLOW | BASE + EDGE2 | 45 | 19 | 0.511 | 0.567 | -12.98% | [-43.98%, +15.55%] | [-48.42%, +15.46%] | -8.15% |
| F1 | STARTER_UNDER_BLOW | COACH + ALL | 6625 | 118 | 0.507 | 0.538 | -9.04% | [-11.57%, -6.58%] | [-11.43%, -6.61%] | -9.04% |
| F1 | STARTER_UNDER_BLOW | COACH + EDGE0 | 515 | 75 | 0.526 | 0.549 | -7.51% | [-15.75%, +1.08%] | [-15.23%, +0.90%] | -8.49% |
| F1 | STARTER_UNDER_BLOW | COACH + EDGE2 | 196 | 49 | 0.561 | 0.551 | -1.74% | [-15.76%, +12.15%] | [-15.00%, +11.57%] | -8.41% |
| F1 | BENCH_OVER | BASE + ALL | 6460 | 161 | 0.471 | 0.527 | -13.94% | [-16.79%, -11.30%] | [-16.69%, -11.20%] | -13.94% |
| F1 | BENCH_OVER | BASE + EDGE0 | 235 | 91 | 0.447 | 0.518 | -16.97% | [-28.46%, -4.64%] | [-30.07%, -4.16%] | -14.92% |
| F1 | BENCH_OVER | BASE + EDGE2 | 51 | 36 | 0.471 | 0.528 | -14.12% | [-37.34%, +10.00%] | [-38.98%, +9.22%] | -14.93% |
| F1 | BENCH_OVER | COACH + ALL | 6460 | 161 | 0.471 | 0.527 | -13.94% | [-16.61%, -11.11%] | [-16.79%, -11.18%] | -13.94% |
| F1 | BENCH_OVER | COACH + EDGE0 | 794 | 119 | 0.438 | 0.514 | -17.87% | [-24.83%, -10.65%] | [-24.99%, -10.35%] | -14.18% |
| F1 | BENCH_OVER | COACH + EDGE2 | 412 | 91 | 0.459 | 0.512 | -13.70% | [-23.15%, -3.24%] | [-24.16%, -3.33%] | -15.03% |
| F1 | BENCH_OVER_BLOW | BASE + ALL | 2980 | 118 | 0.484 | 0.528 | -11.66% | [-15.55%, -7.39%] | [-15.82%, -7.44%] | -11.66% |
| F1 | BENCH_OVER_BLOW | BASE + EDGE0 | 319 | 66 | 0.445 | 0.516 | -16.92% | [-28.88%, -3.88%] | [-29.55%, -3.77%] | -12.06% |
| F1 | BENCH_OVER_BLOW | BASE + EDGE2 | 169 | 45 | 0.414 | 0.515 | -22.52% | [-40.74%, -6.02%] | [-40.32%, -4.35%] | -11.71% |
| F1 | BENCH_OVER_BLOW | COACH + ALL | 2980 | 118 | 0.484 | 0.528 | -11.66% | [-15.65%, -7.58%] | [-15.88%, -7.44%] | -11.66% |
| F1 | BENCH_OVER_BLOW | COACH + EDGE0 | 586 | 84 | 0.440 | 0.515 | -17.65% | [-26.44%, -9.07%] | [-26.05%, -9.08%] | -10.99% |
| F1 | BENCH_OVER_BLOW | COACH + EDGE2 | 372 | 67 | 0.438 | 0.512 | -17.68% | [-28.92%, -6.51%] | [-28.88%, -6.66%] | -11.69% |
| F2 | STARTER_UNDER | BASE + ALL | 14399 | 159 | 0.515 | 0.539 | -7.81% | [-9.47%, -5.98%] | [-9.67%, -5.95%] | -7.81% |
| F2 | STARTER_UNDER | COACH + ALL | 14399 | 159 | 0.515 | 0.539 | -7.81% | [-9.62%, -6.06%] | [-9.68%, -6.03%] | -7.81% |
| F2 | STARTER_UNDER | COACH + EDGE0 | 92 | 44 | 0.565 | 0.532 | +2.43% | [-19.26%, +23.93%] | [-18.32%, +24.78%] | -7.49% |
| F2 | STARTER_UNDER_BLOW | BASE + ALL | 5556 | 114 | 0.509 | 0.540 | -9.03% | [-11.81%, -6.11%] | [-12.16%, -6.24%] | -9.03% |
| F2 | STARTER_UNDER_BLOW | BASE + EDGE0 | 43 | 20 | 0.512 | 0.549 | -10.02% | [-36.70%, +12.81%] | [-38.44%, +17.32%] | -8.16% |
| F2 | STARTER_UNDER_BLOW | COACH + ALL | 5556 | 114 | 0.509 | 0.540 | -9.03% | [-11.85%, -6.28%] | [-12.08%, -6.09%] | -9.03% |
| F2 | STARTER_UNDER_BLOW | COACH + EDGE0 | 164 | 36 | 0.549 | 0.545 | -2.83% | [-19.23%, +12.51%] | [-19.57%, +12.58%] | -9.30% |
| F2 | STARTER_UNDER_BLOW | COACH + EDGE2 | 50 | 19 | 0.540 | 0.537 | -3.09% | [-26.73%, +24.66%] | [-25.55%, +26.29%] | -8.66% |
| F2 | BENCH_OVER | BASE + ALL | 5955 | 159 | 0.466 | 0.526 | -14.69% | [-17.42%, -12.03%] | [-17.16%, -12.04%] | -14.69% |
| F2 | BENCH_OVER | BASE + EDGE0 | 56 | 34 | 0.482 | 0.521 | -10.95% | [-35.42%, +14.08%] | [-33.40%, +17.16%] | -15.61% |
| F2 | BENCH_OVER | COACH + ALL | 5955 | 159 | 0.466 | 0.526 | -14.69% | [-17.40%, -11.88%] | [-17.24%, -11.82%] | -14.69% |
| F2 | BENCH_OVER | COACH + EDGE0 | 282 | 77 | 0.429 | 0.527 | -21.50% | [-32.86%, -9.90%] | [-32.91%, -10.06%] | -14.84% |
| F2 | BENCH_OVER | COACH + EDGE2 | 77 | 35 | 0.481 | 0.531 | -12.73% | [-31.45%, +8.92%] | [-31.95%, +7.04%] | -15.37% |
| F2 | BENCH_OVER_BLOW | BASE + ALL | 2300 | 114 | 0.460 | 0.527 | -15.88% | [-20.52%, -11.48%] | [-20.42%, -11.34%] | -15.88% |
| F2 | BENCH_OVER_BLOW | BASE + EDGE0 | 19 | 12 | 0.316 | 0.502 | -39.47% | [-77.10%, +9.14%] | [-74.35%, +10.08%] | -16.80% |
| F2 | BENCH_OVER_BLOW | COACH + ALL | 2300 | 114 | 0.460 | 0.527 | -15.88% | [-20.58%, -11.40%] | [-20.39%, -11.35%] | -15.88% |
| F2 | BENCH_OVER_BLOW | COACH + EDGE0 | 140 | 34 | 0.350 | 0.522 | -35.38% | [-50.16%, -20.71%] | [-49.92%, -20.77%] | -15.97% |
| F2 | BENCH_OVER_BLOW | COACH + EDGE2 | 43 | 13 | 0.349 | 0.528 | -36.34% | [-58.55%, -14.69%] | [-58.21%, -14.16%] | -15.96% |

## F3 Dec-2026 OOS vs Kalshi mid and B1_market_close (real asks, expanding ET-date walk-forward)
| cell | model | n | dates | dBrier_vs_mid | dLL_vs_mid | CI_gid_dLL | CI_date_dLL | dBrier_vs_B1close | dLL_vs_B1close | B1close_n |
|---|---|---|---|---|---|---|---|---|---|---|
| STARTER_UNDER | BASE | 374 | 8 | 0.01281 | 0.02811 | [+0.00513, +0.05578] | [-0.00002, +0.06485] | 0.01583 | 0.03454 | 301 |
| STARTER_UNDER | COACH | 374 | 8 | 0.01000 | 0.02230 | [-0.00260, +0.04900] | [-0.00628, +0.05090] | 0.01396 | 0.03127 | 301 |
| STARTER_UNDER_BLOW | BASE | 114 | 6 | 0.04672 | 0.10198 | [+0.04953, +0.17097] | [+0.05591, +0.18041] | 0.04504 | 0.09895 | 95 |
| STARTER_UNDER_BLOW | COACH | 114 | 6 | 0.02481 | 0.05818 | [+0.00086, +0.12958] | [-0.01054, +0.12377] | 0.02573 | 0.06253 | 95 |
| BENCH_OVER | BASE | 161 | 8 | 0.04472 | 0.12328 | [+0.00618, +0.26247] | [+0.01648, +0.27300] | 0.04344 | 0.12114 | 125 |
| BENCH_OVER | COACH | 161 | 8 | 0.05374 | 0.15036 | [+0.02632, +0.29807] | [+0.02385, +0.33215] | 0.05351 | 0.15376 | 125 |
| BENCH_OVER_BLOW | BASE | 51 | 6 | 0.00026 | -0.00023 | [-0.00423, +0.00378] | [-0.00091, +0.00000] | -0.00240 | -0.00580 | 37 |
| BENCH_OVER_BLOW | COACH | 51 | 6 | -0.00607 | -0.01476 | [-0.03616, -0.00091] | [-0.05792, +0.00000] | -0.00810 | -0.01841 | 37 |

## F3 Dec-2026 Real Kalshi Asks ROI (exact taker fee, DNP/MR-80/spread<=0.05, placebo price-matched)
| cell | model+arm | n | dates | games | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| STARTER_UNDER | BASE + ALL | 374 | 8 | 67 | 0.591 | 0.608 | -5.84% | [-13.61%, +1.88%] | [-15.89%, +2.12%] | -5.84% |
| STARTER_UNDER | BASE + EDGE0 | 144 | 8 | 41 | 0.569 | 0.606 | -9.02% | [-22.36%, +3.56%] | [-17.19%, -1.17%] | -2.63% |
| STARTER_UNDER | BASE + EDGE2 | 112 | 8 | 39 | 0.589 | 0.597 | -4.54% | [-18.36%, +8.38%] | [-14.04%, +2.04%] | -4.80% |
| STARTER_UNDER | COACH + ALL | 374 | 8 | 67 | 0.591 | 0.608 | -5.84% | [-13.48%, +2.34%] | [-15.18%, +2.23%] | -5.84% |
| STARTER_UNDER | COACH + EDGE0 | 148 | 7 | 41 | 0.608 | 0.611 | -3.59% | [-15.43%, +7.44%] | [-14.46%, +4.06%] | -5.54% |
| STARTER_UNDER | COACH + EDGE2 | 123 | 7 | 35 | 0.618 | 0.604 | -1.05% | [-12.91%, +9.14%] | [-11.08%, +7.07%] | -7.43% |
| STARTER_UNDER_BLOW | BASE + ALL | 114 | 6 | 22 | 0.623 | 0.602 | +0.17% | [-14.53%, +16.04%] | [-13.74%, +11.06%] | +0.17% |
| STARTER_UNDER_BLOW | BASE + EDGE0 | 40 | 6 | 17 | 0.525 | 0.554 | -8.58% | [-28.14%, +15.16%] | [-29.58%, +5.30%] | +2.35% |
| STARTER_UNDER_BLOW | BASE + EDGE2 | 34 | 6 | 14 | 0.500 | 0.562 | -14.05% | [-34.93%, +11.92%] | [-38.39%, +0.23%] | -0.07% |
| STARTER_UNDER_BLOW | COACH + ALL | 114 | 6 | 22 | 0.623 | 0.602 | +0.17% | [-14.24%, +14.68%] | [-13.73%, +11.52%] | +0.17% |
| STARTER_UNDER_BLOW | COACH + EDGE0 | 55 | 6 | 17 | 0.636 | 0.582 | +5.74% | [-12.00%, +22.72%] | [-18.83%, +20.08%] | -9.23% |
| STARTER_UNDER_BLOW | COACH + EDGE2 | 50 | 6 | 16 | 0.600 | 0.579 | +0.17% | [-20.03%, +18.90%] | [-26.24%, +14.65%] | -4.78% |
| BENCH_OVER | BASE + ALL | 161 | 8 | 58 | 0.571 | 0.533 | +3.30% | [-11.59%, +17.79%] | [-15.89%, +15.30%] | +3.30% |
| BENCH_OVER | BASE + EDGE0 | 64 | 8 | 33 | 0.484 | 0.542 | -13.86% | [-32.66%, +4.93%] | [-27.98%, -1.19%] | +16.39% |
| BENCH_OVER | BASE + EDGE2 | 48 | 8 | 29 | 0.479 | 0.538 | -14.18% | [-37.14%, +7.82%] | [-40.95%, +3.84%] | +11.02% |
| BENCH_OVER | COACH + ALL | 161 | 8 | 58 | 0.571 | 0.533 | +3.30% | [-11.33%, +18.11%] | [-16.56%, +15.42%] | +3.30% |
| BENCH_OVER | COACH + EDGE0 | 62 | 8 | 36 | 0.484 | 0.528 | -11.74% | [-30.17%, +6.28%] | [-29.75%, +0.59%] | +14.97% |
| BENCH_OVER | COACH + EDGE2 | 49 | 8 | 30 | 0.490 | 0.516 | -8.54% | [-29.05%, +10.65%] | [-27.80%, +12.47%] | +6.88% |
| BENCH_OVER_BLOW | BASE + ALL | 51 | 6 | 16 | 0.529 | 0.531 | -3.85% | [-38.68%, +24.50%] | [-56.71%, +15.41%] | -3.85% |
| BENCH_OVER_BLOW | COACH + ALL | 51 | 6 | 16 | 0.529 | 0.531 | -3.85% | [-38.20%, +25.20%] | [-55.58%, +16.61%] | -3.85% |

## Candidate Variable Discovery (univariate WF OOS, incremental vs BASE and vs market)
| candidate | fold | cell | U_vs_market_dLL | U_minus_BASE_dLL | inc_p | inc_BH_q |
|---|---|---|---|---|---|---|
| U_q4_resid_x_blow | F1 | STARTER_UNDER | 0.00139 | -0.00000 | 0.5042 | 1.0000 |
| U_q4_resid_x_blow | F1 | STARTER_UNDER_BLOW | 0.00225 | -0.00002 | 0.4943 | 1.0000 |
| U_q4_resid_x_blow | F1 | BENCH_OVER | 0.00277 | 0.00045 | 0.8106 | 1.0000 |
| U_q4_resid_x_blow | F1 | BENCH_OVER_BLOW | 0.01182 | -0.00024 | 0.3918 | 1.0000 |
| U_q4_resid_x_blow | F2 | STARTER_UNDER | -0.00005 | -0.00002 | 0.4173 | 1.0000 |
| U_q4_resid_x_blow | F2 | STARTER_UNDER_BLOW | 0.00098 | 0.00001 | 0.5147 | 1.0000 |
| U_q4_resid_x_blow | F2 | BENCH_OVER | 0.00092 | 0.00016 | 0.7266 | 1.0000 |
| U_q4_resid_x_blow | F2 | BENCH_OVER_BLOW | 0.00349 | 0.00076 | 0.7726 | 1.0000 |
| U_q4_resid_x_blow | F3 | STARTER_UNDER | 0.02433 | -0.00379 | 0.3023 | 1.0000 |
| U_q4_resid_x_blow | F3 | STARTER_UNDER_BLOW | 0.10121 | -0.00077 | 0.4438 | 1.0000 |
| U_q4_resid_x_blow | F3 | BENCH_OVER | 0.12070 | -0.00258 | 0.3288 | 1.0000 |
| U_q4_resid_x_blow | F3 | BENCH_OVER_BLOW | -0.00083 | -0.00060 | 0.3318 | 1.0000 |
| U_first_pull_x_blow | F1 | STARTER_UNDER | 0.00124 | -0.00015 | 0.0070 | 1.0000 |
| U_first_pull_x_blow | F1 | STARTER_UNDER_BLOW | 0.00209 | -0.00018 | 0.0350 | 1.0000 |
| U_first_pull_x_blow | F1 | BENCH_OVER | 0.00293 | 0.00061 | 0.9490 | 1.0000 |
| U_first_pull_x_blow | F1 | BENCH_OVER_BLOW | 0.01309 | 0.00103 | 0.9090 | 1.0000 |
| U_first_pull_x_blow | F2 | STARTER_UNDER | 0.00003 | 0.00006 | 0.6507 | 1.0000 |
| U_first_pull_x_blow | F2 | STARTER_UNDER_BLOW | 0.00144 | 0.00047 | 0.8576 | 1.0000 |
| U_first_pull_x_blow | F2 | BENCH_OVER | 0.00078 | 0.00002 | 0.6257 | 1.0000 |
| U_first_pull_x_blow | F2 | BENCH_OVER_BLOW | 0.00283 | 0.00010 | 0.6592 | 1.0000 |
| U_first_pull_x_blow | F3 | STARTER_UNDER | 0.02615 | -0.00197 | 0.2119 | 1.0000 |
| U_first_pull_x_blow | F3 | STARTER_UNDER_BLOW | 0.09843 | -0.00355 | 0.2224 | 1.0000 |
| U_first_pull_x_blow | F3 | BENCH_OVER | 0.12408 | 0.00080 | 0.6567 | 1.0000 |
| U_first_pull_x_blow | F3 | BENCH_OVER_BLOW | -0.01572 | -0.01549 | 0.3518 | 1.0000 |
| U_pull_margin_x_blow | F1 | STARTER_UNDER | 0.00152 | 0.00013 | 0.9670 | 1.0000 |
| U_pull_margin_x_blow | F1 | STARTER_UNDER_BLOW | 0.00247 | 0.00020 | 0.8671 | 1.0000 |
| U_pull_margin_x_blow | F1 | BENCH_OVER | 0.00208 | -0.00024 | 0.1334 | 1.0000 |
| U_pull_margin_x_blow | F1 | BENCH_OVER_BLOW | 0.01208 | 0.00002 | 0.5592 | 1.0000 |
| U_pull_margin_x_blow | F2 | STARTER_UNDER | -0.00004 | -0.00000 | 0.1994 | 1.0000 |
| U_pull_margin_x_blow | F2 | STARTER_UNDER_BLOW | 0.00089 | -0.00009 | 0.1444 | 1.0000 |
| U_pull_margin_x_blow | F2 | BENCH_OVER | 0.00088 | 0.00012 | 0.5942 | 1.0000 |
| U_pull_margin_x_blow | F2 | BENCH_OVER_BLOW | 0.00228 | -0.00045 | 0.2814 | 1.0000 |
| U_pull_margin_x_blow | F3 | STARTER_UNDER | 0.02655 | -0.00157 | 0.2234 | 1.0000 |
| U_pull_margin_x_blow | F3 | STARTER_UNDER_BLOW | 0.08552 | -0.01646 | 0.0980 | 1.0000 |
| U_pull_margin_x_blow | F3 | BENCH_OVER | 0.11542 | -0.00786 | 0.1859 | 1.0000 |
| U_pull_margin_x_blow | F3 | BENCH_OVER_BLOW | 0.00579 | 0.00603 | 1.0000 | 1.0000 |
| U_pull_rate_x_blow | F1 | STARTER_UNDER | 0.00138 | -0.00001 | 0.4708 | 1.0000 |
| U_pull_rate_x_blow | F1 | STARTER_UNDER_BLOW | 0.00234 | 0.00007 | 0.5722 | 1.0000 |
| U_pull_rate_x_blow | F1 | BENCH_OVER | 0.00255 | 0.00022 | 0.6937 | 1.0000 |
| U_pull_rate_x_blow | F1 | BENCH_OVER_BLOW | 0.01213 | 0.00008 | 0.5722 | 1.0000 |
| U_pull_rate_x_blow | F2 | STARTER_UNDER | -0.00009 | -0.00005 | 0.3438 | 1.0000 |
| U_pull_rate_x_blow | F2 | STARTER_UNDER_BLOW | 0.00088 | -0.00009 | 0.4128 | 1.0000 |
| U_pull_rate_x_blow | F2 | BENCH_OVER | 0.00078 | 0.00002 | 0.5287 | 1.0000 |
| U_pull_rate_x_blow | F2 | BENCH_OVER_BLOW | 0.00313 | 0.00040 | 0.6957 | 1.0000 |
| U_pull_rate_x_blow | F3 | STARTER_UNDER | 0.02851 | 0.00039 | 0.7411 | 1.0000 |
| U_pull_rate_x_blow | F3 | STARTER_UNDER_BLOW | 0.09725 | -0.00473 | 0.3348 | 1.0000 |
| U_pull_rate_x_blow | F3 | BENCH_OVER | 0.13663 | 0.01335 | 0.9850 | 1.0000 |
| U_pull_rate_x_blow | F3 | BENCH_OVER_BLOW | -0.00360 | -0.00337 | 0.3418 | 1.0000 |
| U_bench_q4_x_blow | F1 | STARTER_UNDER | 0.00142 | 0.00003 | 0.5692 | 1.0000 |
| U_bench_q4_x_blow | F1 | STARTER_UNDER_BLOW | 0.00241 | 0.00014 | 0.6587 | 1.0000 |
| U_bench_q4_x_blow | F1 | BENCH_OVER | 0.00273 | 0.00041 | 0.7771 | 1.0000 |
| U_bench_q4_x_blow | F1 | BENCH_OVER_BLOW | 0.01171 | -0.00035 | 0.3038 | 1.0000 |
| U_bench_q4_x_blow | F2 | STARTER_UNDER | -0.00004 | -0.00000 | 0.4893 | 1.0000 |
| U_bench_q4_x_blow | F2 | STARTER_UNDER_BLOW | 0.00101 | 0.00003 | 0.5457 | 1.0000 |
| U_bench_q4_x_blow | F2 | BENCH_OVER | 0.00101 | 0.00024 | 0.7616 | 1.0000 |
| U_bench_q4_x_blow | F2 | BENCH_OVER_BLOW | 0.00359 | 0.00086 | 0.7886 | 1.0000 |
| U_bench_q4_x_blow | F3 | STARTER_UNDER | 0.02258 | -0.00553 | 0.2379 | 1.0000 |
| U_bench_q4_x_blow | F3 | STARTER_UNDER_BLOW | 0.10118 | -0.00080 | 0.4458 | 1.0000 |
| U_bench_q4_x_blow | F3 | BENCH_OVER | 0.11794 | -0.00534 | 0.2224 | 1.0000 |
| U_bench_q4_x_blow | F3 | BENCH_OVER_BLOW | -0.00031 | -0.00008 | 0.3748 | 1.0000 |
| U_player_q4_blow | F1 | STARTER_UNDER | 0.00131 | -0.00008 | 0.1934 | 1.0000 |
| U_player_q4_blow | F1 | STARTER_UNDER_BLOW | 0.00232 | 0.00005 | 0.5567 | 1.0000 |
| U_player_q4_blow | F1 | BENCH_OVER | 0.00224 | -0.00008 | 0.3993 | 1.0000 |
| U_player_q4_blow | F1 | BENCH_OVER_BLOW | 0.01232 | 0.00026 | 0.7821 | 1.0000 |
| U_player_q4_blow | F2 | STARTER_UNDER | 0.00001 | 0.00004 | 0.5737 | 1.0000 |
| U_player_q4_blow | F2 | STARTER_UNDER_BLOW | 0.00044 | -0.00053 | 0.2634 | 1.0000 |
| U_player_q4_blow | F2 | BENCH_OVER | 0.00096 | 0.00020 | 0.7151 | 1.0000 |
| U_player_q4_blow | F2 | BENCH_OVER_BLOW | 0.00252 | -0.00021 | 0.4113 | 1.0000 |
| U_player_q4_blow | F3 | STARTER_UNDER | 0.02940 | 0.00129 | 0.7746 | 1.0000 |
| U_player_q4_blow | F3 | STARTER_UNDER_BLOW | 0.10526 | 0.00328 | 0.8521 | 1.0000 |
| U_player_q4_blow | F3 | BENCH_OVER | 0.12207 | -0.00121 | 0.4368 | 1.0000 |
| U_player_q4_blow | F3 | BENCH_OVER_BLOW | -0.00373 | -0.00350 | 0.3378 | 1.0000 |
| U_player_min_blow | F1 | STARTER_UNDER | 0.00137 | -0.00002 | 0.0305 | 1.0000 |
| U_player_min_blow | F1 | STARTER_UNDER_BLOW | 0.00205 | -0.00021 | 0.0670 | 1.0000 |
| U_player_min_blow | F1 | BENCH_OVER | 0.00231 | -0.00001 | 0.3378 | 1.0000 |
| U_player_min_blow | F1 | BENCH_OVER_BLOW | 0.01201 | -0.00005 | 0.4608 | 1.0000 |
| U_player_min_blow | F2 | STARTER_UNDER | -0.00004 | -0.00001 | 0.4723 | 1.0000 |
| U_player_min_blow | F2 | STARTER_UNDER_BLOW | 0.00053 | -0.00045 | 0.1389 | 1.0000 |
| U_player_min_blow | F2 | BENCH_OVER | 0.00083 | 0.00007 | 0.6992 | 1.0000 |
| U_player_min_blow | F2 | BENCH_OVER_BLOW | 0.00272 | -0.00002 | 0.1074 | 1.0000 |
| U_player_min_blow | F3 | STARTER_UNDER | 0.02809 | -0.00002 | 0.4643 | 1.0000 |
| U_player_min_blow | F3 | STARTER_UNDER_BLOW | 0.10219 | 0.00021 | 0.7721 | 1.0000 |
| U_player_min_blow | F3 | BENCH_OVER | 0.12547 | 0.00219 | 0.9635 | 1.0000 |
| U_player_min_blow | F3 | BENCH_OVER_BLOW | 0.00258 | 0.00281 | 1.0000 | 1.0000 |
| U_b2b_x_blow | F1 | STARTER_UNDER | 0.00140 | 0.00001 | 0.9660 | 1.0000 |
| U_b2b_x_blow | F1 | STARTER_UNDER_BLOW | 0.00276 | 0.00049 | 0.9600 | 1.0000 |
| U_b2b_x_blow | F1 | BENCH_OVER | 0.00246 | 0.00013 | 0.6082 | 1.0000 |
| U_b2b_x_blow | F1 | BENCH_OVER_BLOW | 0.01238 | 0.00032 | 0.6497 | 1.0000 |
| U_b2b_x_blow | F2 | STARTER_UNDER | 0.00005 | 0.00008 | 0.7531 | 1.0000 |
| U_b2b_x_blow | F2 | STARTER_UNDER_BLOW | 0.00098 | 0.00000 | 0.5172 | 1.0000 |
| U_b2b_x_blow | F2 | BENCH_OVER | 0.00074 | -0.00002 | 0.4673 | 1.0000 |
| U_b2b_x_blow | F2 | BENCH_OVER_BLOW | 0.00274 | 0.00000 | 0.5292 | 1.0000 |
| U_b2b_x_blow | F3 | STARTER_UNDER | 0.03766 | 0.00955 | 0.9955 | 1.0000 |
| U_b2b_x_blow | F3 | STARTER_UNDER_BLOW | 0.11660 | 0.01462 | 0.9970 | 1.0000 |
| U_b2b_x_blow | F3 | BENCH_OVER | 0.16112 | 0.03784 | 0.9680 | 1.0000 |
| U_b2b_x_blow | F3 | BENCH_OVER_BLOW | 0.00092 | 0.00115 | 1.0000 | 1.0000 |
| U_player_sens_x_blow | F1 | STARTER_UNDER | 0.00132 | -0.00007 | 0.1994 | 1.0000 |
| U_player_sens_x_blow | F1 | STARTER_UNDER_BLOW | 0.00225 | -0.00002 | 0.4598 | 1.0000 |
| U_player_sens_x_blow | F1 | BENCH_OVER | 0.00239 | 0.00007 | 0.7636 | 1.0000 |
| U_player_sens_x_blow | F1 | BENCH_OVER_BLOW | 0.01193 | -0.00013 | 0.3558 | 1.0000 |
| U_player_sens_x_blow | F2 | STARTER_UNDER | 0.00013 | 0.00016 | 0.9370 | 1.0000 |
| U_player_sens_x_blow | F2 | STARTER_UNDER_BLOW | 0.00094 | -0.00004 | 0.4043 | 1.0000 |
| U_player_sens_x_blow | F2 | BENCH_OVER | 0.00074 | -0.00003 | 0.0445 | 1.0000 |
| U_player_sens_x_blow | F2 | BENCH_OVER_BLOW | 0.00267 | -0.00006 | 0.4533 | 1.0000 |
| U_player_sens_x_blow | F3 | STARTER_UNDER | 0.02875 | 0.00064 | 0.9905 | 1.0000 |
| U_player_sens_x_blow | F3 | STARTER_UNDER_BLOW | 0.10273 | 0.00075 | 0.7516 | 1.0000 |
| U_player_sens_x_blow | F3 | BENCH_OVER | 0.12769 | 0.00441 | 0.8396 | 1.0000 |
| U_player_sens_x_blow | F3 | BENCH_OVER_BLOW | 0.00123 | 0.00146 | 1.0000 | 1.0000 |

## Pass/Fail Gate
- `EDGE`: False | F3 test max ET dates=8 (>=15 required: False) | ROI candidates passing=[]; hist COACH B1 pass by cell={'STARTER_UNDER': {'BASE': False, 'COACH': False}, 'STARTER_UNDER_BLOW': {'BASE': False, 'COACH': False}, 'BENCH_OVER': {'BASE': False, 'COACH': False}, 'BENCH_OVER_BLOW': {'BASE': False, 'COACH': False}}; F3 COACH beats Kalshi mid by cell={'STARTER_UNDER': False, 'STARTER_UNDER_BLOW': False, 'BENCH_OVER': False, 'BENCH_OVER_BLOW': False}; beats B1 close by cell={'STARTER_UNDER': False, 'STARTER_UNDER_BLOW': False, 'BENCH_OVER': False, 'BENCH_OVER_BLOW': False}.
- `DEPLOYABLE_FIX`: False | requires matched F1&F2 B1 calibration pass AND F3 Kalshi-mid calibration pass.
- `Verdict`: **NO EDGE** | confidence: moderate-high for NO EDGE on the coach-pull ROI hypothesis; low for generalizing beyond Dec-2026.
- Frozen evaluator / blind recompute summary: {"preds_rows": 700, "variant": "F3_MAIN_STARTER_UNDER_BENCH_OVER_35_70_COACH", "metrics": {"n": 700, "hit_rate": 0.5871428571428572, "brier": 0.24770734305513079, "log_loss": 0.699750300983872, "brier_model": 0.24770734305513079, "brier_market": 0.22640707142857147, "brier_skill_vs_market": -0.09407953334743469, "ece_10bin": 0.07671307956078419, "roi_pre_fee": 0.018637850698919402, "roi_post_fee": -0.01552170163840187, "p_value_roi_post_fee_le0": 0.6456771614192903}} | blind={"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 700, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-13 .. 2026-12-25)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 700, "claimed": 700.0, "units": "count", "recomputed": 700, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5871428571428572, "claimed": 0.5871428571428572, "units": "fraction", "recomputed": 0.5871428571428572, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.24770734305513079, "claimed": 0.24770734305513079, "units": "fraction", "recomputed": 0.24770734305513079, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_market", "metric": "brier_market", "claimed_raw": 0.22640707142857147, "claimed": 0.22640707142857147, "units": "fraction", "recomputed": 0.22640707142857147, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.699750300983872, "claimed": 0.699750300983872, "units": "fraction", "recomputed": 0.699750300983872, "diff": 0.0, "status": "MATCH"}], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: test)"]}

## What Could Not Be Checked / Notes
- Head-coach names are absent locally; coach effects are team-coach regime proxies. Mid-season coach changes are not isolated.
- F3 B1_market_close is available only for sharp close props from Dec 16 onward; 558/700 primary test-window rows match (Dec 13-15 have no sharp close rows and use Kalshi mid only). B1 close is real-vig sportsbook consensus, not a Kalshi quote.
- F3 test window Dec 13-26 contains 6-8 ET dates with main-line MR-80 prop rows in the four cells (14 calendar days max), below the 15-ET-date EDGE requirement; therefore no EDGE can be certified in this window regardless of ROI.
- PBP 2026-27 raw summaries run through Dec 25; Dec 26 prior-season coach map uses 2025-26 only (strictly prior-season feature map). No head-coach labels were used.
- No maker-ROI claim is made; no shadow-fill simulator claim; taker-only real-ask evaluation.
