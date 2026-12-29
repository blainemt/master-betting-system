# FBQ-894: Q1 Two-Foul Bench Tendency from PBP -> Starter UNDER & Bench OVER Prop Tails

- Study: `FBQ894` | generated: 2026-12-28T22:51:55Z | seed: 8942026 | B=2000 game+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 855 | BH q<=0.05: 0 (beneficial 0) | Holm<=0.05: 0 (beneficial 0) | coverage gate=True

## Strongest Counterargument
Early fouls are largely unpredictable pregame; a team two-foul bench tendency only pays off conditional on the foul trouble actually happening, so a pregame-only signal may be tiny and mostly absorbed by the market. Sportsbook consensus_main closes already price player points/minutes; any residual faces exact taker fees, spread<=0.05 filter and clustered uncertainty. The Dec-11..Dec-26 F3 test window has 11 ET dates with main-line MR-80 prop rows (<15 required), so the >=15-date EDGE gate is not met.

## Data, Structural Gaps & Guardrails
- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main): rows=73,146 (raw 73,943, Nov 28-29 excluded 797), seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1284, dates=472; fair==ask rate=0.000000; avg vig (po+pu-1)=0.0685; banned `translated_main_fair` used=0 (available rows by source: {'translated_main_fair': 631421, 'consensus_main': 147886}).
- PBP Q1 two-foul bench extraction (read-only local PBP): 2023-24/2024-25 ESPN play-by-play cache, 2025-26 `summary_slim` JSON, 2026-27 raw summaries; team-game rows=8,070, player-game rows=72,877; games/season={'2023-24': 1231, '2024-25': 1230, '2025-26': 1230, '2026-27': 344}; Q1 foul-event coverage=0.991; two-foul reach coverage=0.345; overall two-foul bench rate=0.782; PBP foul events deduplicated by player+clock within Q1; margin_q3 carried for prior-season blowout-sensitivity context.
- **Coach identity limitation:** no head-coach names exist in local PBP/box JSON; two-foul bench tendency is a team-coach regime proxy (team identity, EB-shrunk, same limitation as FBQ-590/715/788). Mid-season coach changes are not separately identified.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=586, quote rows(all sports)=3,350,182; NBA prop quote tickers=28,343 across 21 ET dates; settled NBA prop tickers=16,566 across 19 ET dates; results finalized binary=33,913; entry sides near T-60=32,811 (16,417 tickers); main-line rows=6,167 (6,167 tickers, 19 ET dates); matched box rows=5,679, unmatched=488, DNP excluded=0; MR-80 excluded proj_minutes<=18: 320 (plus missing 0); B1 close matched rows=809; featured rows=5,359, tickers=5,359, ET dates=18, games=117, date range=['2026-12-03', '2026-12-26']; role fallback rows=411; ET quote-vs-box mismatches=0.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2026-12-03..2026-12-10 then expanding by ET date for test 2026-12-11..2026-12-31; zero game overlap; no Nov 28-29 fitting; ET slate dates converted from UTC timestamps to America/New_York.
- Guardrails: no synthetic-ask/translated_main_fair rows; real-vig consensus_main hist + real Kalshi asks F3; exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim (taker only, no shadow-fill claim); no naive independent SGP baseline; no secret/API/bets; read-only inputs (no SQLite opened).

## Q1 Two-Foul Bench Persistence (PBP raw, team-season and player-season)
| metric | corr 23-24->24-25 | corr 24-25->25-26 | corr 25-26->26-27 | sd 2025-26 |
|---|---|---|---|---|
| raw_two_foul_bench_rate | 0.377 | 0.114 | 0.647 | 0.117 |
| raw_reach2_pg | 0.575 | 0.644 | 0.119 | 0.115 |
| raw_starter_foul_rate | 0.650 | 0.689 | 0.226 | 0.280 |
| raw_first_foul_elapsed | 0.396 | 0.325 | 0.316 | 0.300 |
| raw_draw_fouls_pg | 0.266 | 0.394 | 0.374 | 0.391 |
| player_q1_fouls_pg | 0.436 | 0.505 | 0.364 | 0.172 |
| player_reach2_rate | 0.411 | 0.411 | 0.237 | 0.064 |

## Historical F1/F2 OOS vs B1_market_close (real-vig consensus, clustered B=2000)
| fold | cell | model | n_train | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | STARTER_UNDER | BASE | 13901 | 14795 | 161 | 0.00069 | 0.00139 | [+0.00046, +0.00227] | [+0.00051, +0.00226] | 0.9995 |
| F1 | STARTER_UNDER | FOUL | 13901 | 14795 | 161 | 0.00077 | 0.00156 | [+0.00036, +0.00273] | [+0.00036, +0.00280] | 0.9945 |
| F1 | STARTER_UNDER_BLOW | BASE | 6360 | 6625 | 118 | 0.00113 | 0.00227 | [+0.00038, +0.00421] | [+0.00049, +0.00417] | 0.9940 |
| F1 | STARTER_UNDER_BLOW | FOUL | 6360 | 6625 | 118 | 0.00123 | 0.00247 | [+0.00004, +0.00476] | [+0.00020, +0.00478] | 0.9825 |
| F1 | BENCH_OVER | BASE | 5254 | 6460 | 161 | 0.00114 | 0.00232 | [+0.00003, +0.00460] | [-0.00001, +0.00458] | 0.9765 |
| F1 | BENCH_OVER | FOUL | 5254 | 6460 | 161 | 0.00444 | 0.00928 | [+0.00518, +0.01341] | [+0.00489, +0.01378] | 1.0000 |
| F1 | BENCH_OVER_BLOW | BASE | 2312 | 2980 | 118 | 0.00583 | 0.01206 | [+0.00693, +0.01730] | [+0.00684, +0.01706] | 1.0000 |
| F1 | BENCH_OVER_BLOW | FOUL | 2312 | 2980 | 118 | 0.01169 | 0.02504 | [+0.01634, +0.03398] | [+0.01599, +0.03360] | 1.0000 |
| F2 | STARTER_UNDER | BASE | 28696 | 14399 | 159 | -0.00001 | -0.00004 | [-0.00064, +0.00058] | [-0.00067, +0.00059] | 0.4523 |
| F2 | STARTER_UNDER | FOUL | 28696 | 14399 | 159 | 0.00051 | 0.00103 | [+0.00001, +0.00209] | [-0.00002, +0.00216] | 0.9760 |
| F2 | STARTER_UNDER_BLOW | BASE | 12985 | 5556 | 114 | 0.00049 | 0.00098 | [-0.00071, +0.00269] | [-0.00059, +0.00257] | 0.8826 |
| F2 | STARTER_UNDER_BLOW | FOUL | 12985 | 5556 | 114 | 0.00110 | 0.00225 | [+0.00005, +0.00445] | [+0.00006, +0.00450] | 0.9785 |
| F2 | BENCH_OVER | BASE | 11714 | 5955 | 159 | 0.00038 | 0.00076 | [-0.00076, +0.00223] | [-0.00079, +0.00232] | 0.8306 |
| F2 | BENCH_OVER | FOUL | 11714 | 5955 | 159 | 0.00129 | 0.00264 | [+0.00054, +0.00476] | [+0.00054, +0.00475] | 0.9955 |
| F2 | BENCH_OVER_BLOW | BASE | 5292 | 2300 | 114 | 0.00133 | 0.00273 | [+0.00023, +0.00538] | [+0.00016, +0.00551] | 0.9830 |
| F2 | BENCH_OVER_BLOW | FOUL | 5292 | 2300 | 114 | 0.00351 | 0.00733 | [+0.00111, +0.01366] | [+0.00089, +0.01416] | 0.9915 |

Historical positive d values mean model worse than B1; negative means better.

## Historical F1/F2 Fee-Adjusted ROI (real-vig consensus implied ask proxy; exact taker fee; price-matched placebo)
| fold | cell | model+arm | n | dates | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | STARTER_UNDER | BASE + ALL | 14795 | 161 | 0.510 | 0.538 | -8.58% | [-10.29%, -6.88%] | [-10.31%, -6.86%] | -8.58% |
| F1 | STARTER_UNDER | BASE + EDGE0 | 269 | 102 | 0.498 | 0.545 | -11.88% | [-21.44%, -2.84%] | [-21.14%, -2.27%] | -8.09% |
| F1 | STARTER_UNDER | BASE + EDGE2 | 34 | 21 | 0.676 | 0.541 | +20.51% | [-10.05%, +49.33%] | [-13.36%, +47.27%] | -8.31% |
| F1 | STARTER_UNDER | FOUL + ALL | 14795 | 161 | 0.510 | 0.538 | -8.58% | [-10.22%, -7.00%] | [-10.32%, -6.87%] | -8.58% |
| F1 | STARTER_UNDER | FOUL + EDGE0 | 805 | 143 | 0.519 | 0.549 | -8.78% | [-14.48%, -3.01%] | [-14.36%, -3.14%] | -8.16% |
| F1 | STARTER_UNDER | FOUL + EDGE2 | 191 | 80 | 0.471 | 0.545 | -16.59% | [-29.15%, -3.63%] | [-28.93%, -4.36%] | -8.11% |
| F1 | STARTER_UNDER_BLOW | BASE + ALL | 6625 | 118 | 0.507 | 0.538 | -9.04% | [-11.39%, -6.69%] | [-11.43%, -6.59%] | -9.04% |
| F1 | STARTER_UNDER_BLOW | BASE + EDGE0 | 228 | 69 | 0.509 | 0.558 | -11.99% | [-23.56%, -0.71%] | [-23.10%, -0.37%] | -7.98% |
| F1 | STARTER_UNDER_BLOW | BASE + EDGE2 | 45 | 19 | 0.511 | 0.567 | -12.98% | [-45.27%, +14.99%] | [-46.56%, +14.97%] | -8.15% |
| F1 | STARTER_UNDER_BLOW | FOUL + ALL | 6625 | 118 | 0.507 | 0.538 | -9.04% | [-11.43%, -6.57%] | [-11.48%, -6.54%] | -9.04% |
| F1 | STARTER_UNDER_BLOW | FOUL + EDGE0 | 683 | 97 | 0.534 | 0.552 | -6.64% | [-13.89%, +0.68%] | [-13.52%, -0.35%] | -8.72% |
| F1 | STARTER_UNDER_BLOW | FOUL + EDGE2 | 297 | 78 | 0.562 | 0.555 | -2.14% | [-13.28%, +8.83%] | [-12.84%, +7.82%] | -8.87% |
| F1 | BENCH_OVER | BASE + ALL | 6460 | 161 | 0.471 | 0.527 | -13.94% | [-16.71%, -11.24%] | [-16.84%, -11.29%] | -13.94% |
| F1 | BENCH_OVER | BASE + EDGE0 | 235 | 91 | 0.447 | 0.518 | -16.97% | [-28.46%, -5.29%] | [-30.15%, -2.72%] | -14.92% |
| F1 | BENCH_OVER | BASE + EDGE2 | 51 | 36 | 0.471 | 0.528 | -14.12% | [-37.91%, +9.42%] | [-38.45%, +8.92%] | -14.93% |
| F1 | BENCH_OVER | FOUL + ALL | 6460 | 161 | 0.471 | 0.527 | -13.94% | [-16.69%, -11.19%] | [-16.76%, -11.09%] | -13.94% |
| F1 | BENCH_OVER | FOUL + EDGE0 | 1030 | 138 | 0.442 | 0.520 | -18.15% | [-24.51%, -11.76%] | [-24.17%, -11.75%] | -13.62% |
| F1 | BENCH_OVER | FOUL + EDGE2 | 647 | 125 | 0.465 | 0.521 | -13.99% | [-22.36%, -5.41%] | [-22.00%, -5.75%] | -14.31% |
| F1 | BENCH_OVER_BLOW | BASE + ALL | 2980 | 118 | 0.484 | 0.528 | -11.66% | [-16.00%, -7.70%] | [-15.89%, -7.32%] | -11.66% |
| F1 | BENCH_OVER_BLOW | BASE + EDGE0 | 319 | 66 | 0.445 | 0.516 | -16.92% | [-28.74%, -4.72%] | [-29.75%, -3.68%] | -12.06% |
| F1 | BENCH_OVER_BLOW | BASE + EDGE2 | 169 | 45 | 0.414 | 0.515 | -22.52% | [-40.84%, -5.47%] | [-40.54%, -3.90%] | -11.71% |
| F1 | BENCH_OVER_BLOW | FOUL + ALL | 2980 | 118 | 0.484 | 0.528 | -11.66% | [-15.82%, -7.24%] | [-15.89%, -7.42%] | -11.66% |
| F1 | BENCH_OVER_BLOW | FOUL + EDGE0 | 580 | 87 | 0.431 | 0.522 | -20.44% | [-28.61%, -11.11%] | [-29.42%, -11.53%] | -9.97% |
| F1 | BENCH_OVER_BLOW | FOUL + EDGE2 | 398 | 71 | 0.407 | 0.521 | -24.82% | [-34.59%, -13.81%] | [-36.02%, -14.21%] | -10.23% |
| F2 | STARTER_UNDER | BASE + ALL | 14399 | 159 | 0.515 | 0.539 | -7.81% | [-9.49%, -6.12%] | [-9.63%, -6.01%] | -7.81% |
| F2 | STARTER_UNDER | FOUL + ALL | 14399 | 159 | 0.515 | 0.539 | -7.81% | [-9.56%, -6.14%] | [-9.69%, -5.85%] | -7.81% |
| F2 | STARTER_UNDER | FOUL + EDGE0 | 308 | 102 | 0.523 | 0.536 | -5.92% | [-18.46%, +6.11%] | [-18.98%, +6.31%] | -7.50% |
| F2 | STARTER_UNDER | FOUL + EDGE2 | 46 | 33 | 0.609 | 0.533 | +10.00% | [-16.32%, +34.52%] | [-17.60%, +37.55%] | -7.48% |
| F2 | STARTER_UNDER_BLOW | BASE + ALL | 5556 | 114 | 0.509 | 0.540 | -9.03% | [-11.80%, -6.06%] | [-12.16%, -6.14%] | -9.03% |
| F2 | STARTER_UNDER_BLOW | BASE + EDGE0 | 43 | 20 | 0.512 | 0.549 | -10.02% | [-36.68%, +13.07%] | [-36.62%, +16.57%] | -8.16% |
| F2 | STARTER_UNDER_BLOW | FOUL + ALL | 5556 | 114 | 0.509 | 0.540 | -9.03% | [-11.87%, -6.09%] | [-12.06%, -6.05%] | -9.03% |
| F2 | STARTER_UNDER_BLOW | FOUL + EDGE0 | 287 | 64 | 0.502 | 0.542 | -10.77% | [-21.04%, +0.08%] | [-21.11%, -0.66%] | -8.65% |
| F2 | STARTER_UNDER_BLOW | FOUL + EDGE2 | 111 | 34 | 0.523 | 0.545 | -7.56% | [-23.91%, +10.52%] | [-25.51%, +11.30%] | -8.92% |
| F2 | BENCH_OVER | BASE + ALL | 5955 | 159 | 0.466 | 0.526 | -14.69% | [-17.35%, -11.89%] | [-17.34%, -12.02%] | -14.69% |
| F2 | BENCH_OVER | BASE + EDGE0 | 56 | 34 | 0.482 | 0.521 | -10.95% | [-34.21%, +15.12%] | [-34.42%, +15.85%] | -15.61% |
| F2 | BENCH_OVER | FOUL + ALL | 5955 | 159 | 0.466 | 0.526 | -14.69% | [-17.46%, -11.85%] | [-17.24%, -12.18%] | -14.69% |
| F2 | BENCH_OVER | FOUL + EDGE0 | 348 | 101 | 0.454 | 0.519 | -15.73% | [-25.97%, -5.05%] | [-26.42%, -4.57%] | -15.07% |
| F2 | BENCH_OVER | FOUL + EDGE2 | 79 | 39 | 0.468 | 0.517 | -12.70% | [-34.08%, +11.32%] | [-35.43%, +11.15%] | -15.47% |
| F2 | BENCH_OVER_BLOW | BASE + ALL | 2300 | 114 | 0.460 | 0.527 | -15.88% | [-20.72%, -11.45%] | [-20.20%, -11.06%] | -15.88% |
| F2 | BENCH_OVER_BLOW | BASE + EDGE0 | 19 | 12 | 0.316 | 0.502 | -39.47% | [-77.39%, +6.98%] | [-75.04%, +10.13%] | -16.80% |
| F2 | BENCH_OVER_BLOW | FOUL + ALL | 2300 | 114 | 0.460 | 0.527 | -15.88% | [-20.39%, -11.28%] | [-20.51%, -11.41%] | -15.88% |
| F2 | BENCH_OVER_BLOW | FOUL + EDGE0 | 325 | 65 | 0.483 | 0.524 | -11.25% | [-21.39%, -0.95%] | [-21.85%, -0.83%] | -17.01% |
| F2 | BENCH_OVER_BLOW | FOUL + EDGE2 | 182 | 45 | 0.500 | 0.524 | -8.10% | [-21.18%, +5.45%] | [-23.07%, +4.68%] | -16.69% |

## F3 Dec-2026 OOS vs Kalshi mid and B1_market_close (real asks, expanding ET-date walk-forward)
| cell | model | n | dates | dBrier_vs_mid | dLL_vs_mid | CI_gid_dLL | CI_date_dLL | dBrier_vs_B1close | dLL_vs_B1close | B1close_n |
|---|---|---|---|---|---|---|---|---|---|---|
| STARTER_UNDER | BASE | 476 | 11 | 0.01073 | 0.02346 | [+0.00417, +0.04345] | [+0.00137, +0.05316] | 0.01412 | 0.03080 | 338 |
| STARTER_UNDER | FOUL | 476 | 11 | 0.01569 | 0.03587 | [+0.01245, +0.06155] | [+0.00508, +0.07252] | 0.01771 | 0.04068 | 338 |
| STARTER_UNDER_BLOW | BASE | 118 | 7 | 0.04123 | 0.08959 | [+0.03288, +0.15899] | [+0.03412, +0.16688] | 0.03849 | 0.08415 | 99 |
| STARTER_UNDER_BLOW | FOUL | 118 | 7 | 0.02479 | 0.05815 | [-0.02178, +0.14120] | [-0.02944, +0.17198] | 0.01938 | 0.04811 | 99 |
| BENCH_OVER | BASE | 198 | 11 | 0.03633 | 0.09852 | [+0.00320, +0.20310] | [+0.01314, +0.21961] | 0.03495 | 0.09981 | 138 |
| BENCH_OVER | FOUL | 198 | 11 | 0.04807 | 0.13343 | [+0.02331, +0.25501] | [+0.02344, +0.25788] | 0.05324 | 0.15523 | 138 |
| BENCH_OVER_BLOW | BASE | 55 | 7 | -0.00458 | -0.01128 | [-0.02800, +0.00069] | [-0.03759, +0.00000] | -0.00797 | -0.01828 | 41 |
| BENCH_OVER_BLOW | FOUL | 55 | 7 | -0.00442 | -0.01410 | [-0.05836, +0.02783] | [-0.07208, +0.00147] | -0.00481 | -0.01430 | 41 |

## F3 Dec-2026 Real Kalshi Asks ROI (exact taker fee, DNP/MR-80/spread<=0.05, placebo price-matched)
| cell | model+arm | n | dates | games | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| STARTER_UNDER | BASE + ALL | 476 | 11 | 84 | 0.618 | 0.613 | -2.36% | [-9.02%, +4.16%] | [-10.35%, +4.67%] | -2.36% |
| STARTER_UNDER | BASE + EDGE0 | 189 | 11 | 58 | 0.598 | 0.609 | -4.99% | [-15.50%, +6.43%] | [-11.05%, +0.72%] | -0.40% |
| STARTER_UNDER | BASE + EDGE2 | 146 | 11 | 54 | 0.610 | 0.603 | -2.23% | [-13.98%, +9.38%] | [-9.25%, +3.85%] | -2.49% |
| STARTER_UNDER | FOUL + ALL | 476 | 11 | 84 | 0.618 | 0.613 | -2.36% | [-9.09%, +4.74%] | [-10.58%, +4.87%] | -2.36% |
| STARTER_UNDER | FOUL + EDGE0 | 197 | 11 | 59 | 0.619 | 0.620 | -3.17% | [-13.76%, +7.33%] | [-15.43%, +7.20%] | -0.37% |
| STARTER_UNDER | FOUL + EDGE2 | 174 | 11 | 56 | 0.615 | 0.617 | -3.53% | [-14.68%, +8.03%] | [-15.67%, +9.37%] | -0.58% |
| STARTER_UNDER_BLOW | BASE + ALL | 118 | 7 | 23 | 0.636 | 0.602 | +2.19% | [-12.21%, +17.71%] | [-11.49%, +14.70%] | +2.19% |
| STARTER_UNDER_BLOW | BASE + EDGE0 | 42 | 7 | 18 | 0.548 | 0.553 | -4.49% | [-27.29%, +22.03%] | [-25.16%, +17.65%] | +1.11% |
| STARTER_UNDER_BLOW | BASE + EDGE2 | 38 | 7 | 15 | 0.553 | 0.567 | -5.79% | [-29.67%, +21.58%] | [-28.44%, +17.07%] | -1.83% |
| STARTER_UNDER_BLOW | FOUL + ALL | 118 | 7 | 23 | 0.636 | 0.602 | +2.19% | [-12.15%, +17.67%] | [-11.47%, +14.71%] | +2.19% |
| STARTER_UNDER_BLOW | FOUL + EDGE0 | 67 | 7 | 21 | 0.627 | 0.575 | +5.29% | [-14.69%, +24.55%] | [-15.66%, +19.64%] | -5.57% |
| STARTER_UNDER_BLOW | FOUL + EDGE2 | 57 | 7 | 21 | 0.614 | 0.564 | +5.07% | [-18.63%, +28.71%] | [-12.91%, +20.41%] | -10.07% |
| BENCH_OVER | BASE + ALL | 198 | 11 | 71 | 0.540 | 0.526 | -1.03% | [-14.36%, +13.20%] | [-18.19%, +11.29%] | -1.03% |
| BENCH_OVER | BASE + EDGE0 | 76 | 10 | 40 | 0.474 | 0.537 | -14.93% | [-32.32%, +4.46%] | [-28.88%, -2.26%] | +7.36% |
| BENCH_OVER | BASE + EDGE2 | 60 | 9 | 32 | 0.483 | 0.541 | -13.79% | [-32.60%, +6.39%] | [-24.54%, -1.71%] | +4.40% |
| BENCH_OVER | FOUL + ALL | 198 | 11 | 71 | 0.540 | 0.526 | -1.03% | [-15.73%, +13.30%] | [-18.70%, +10.85%] | -1.03% |
| BENCH_OVER | FOUL + EDGE0 | 77 | 10 | 42 | 0.545 | 0.545 | -3.49% | [-21.73%, +15.35%] | [-18.43%, +9.23%] | +5.98% |
| BENCH_OVER | FOUL + EDGE2 | 71 | 10 | 38 | 0.535 | 0.538 | -4.11% | [-22.45%, +16.69%] | [-22.14%, +10.89%] | +5.45% |
| BENCH_OVER_BLOW | BASE + ALL | 55 | 7 | 17 | 0.509 | 0.529 | -7.28% | [-39.91%, +20.81%] | [-57.45%, +12.95%] | -7.28% |
| BENCH_OVER_BLOW | FOUL + ALL | 55 | 7 | 17 | 0.509 | 0.529 | -7.28% | [-38.56%, +20.79%] | [-56.12%, +11.66%] | -7.28% |

## Candidate Variable Discovery (univariate WF OOS, incremental vs BASE and vs market)
| candidate | fold | cell | U_vs_market_dLL | U_minus_BASE_dLL | inc_p | inc_BH_q |
|---|---|---|---|---|---|---|
| U_bench_rate | F1 | STARTER_UNDER | 0.00137 | -0.00002 | 0.2924 | 1.0000 |
| U_bench_rate | F1 | STARTER_UNDER_BLOW | 0.00222 | -0.00005 | 0.4483 | 1.0000 |
| U_bench_rate | F1 | BENCH_OVER | 0.00250 | 0.00018 | 0.9035 | 1.0000 |
| U_bench_rate | F1 | BENCH_OVER_BLOW | 0.01228 | 0.00022 | 0.6362 | 1.0000 |
| U_bench_rate | F2 | STARTER_UNDER | -0.00005 | -0.00001 | 0.1629 | 1.0000 |
| U_bench_rate | F2 | STARTER_UNDER_BLOW | 0.00097 | -0.00000 | 0.5052 | 1.0000 |
| U_bench_rate | F2 | BENCH_OVER | 0.00080 | 0.00004 | 0.8296 | 1.0000 |
| U_bench_rate | F2 | BENCH_OVER_BLOW | 0.00413 | 0.00140 | 0.9905 | 1.0000 |
| U_bench_rate | F3 | STARTER_UNDER | 0.02420 | 0.00074 | 0.8636 | 1.0000 |
| U_bench_rate | F3 | STARTER_UNDER_BLOW | 0.07244 | -0.01714 | 0.1059 | 1.0000 |
| U_bench_rate | F3 | BENCH_OVER | 0.09889 | 0.00037 | 0.5652 | 1.0000 |
| U_bench_rate | F3 | BENCH_OVER_BLOW | -0.01267 | -0.00139 | 0.4583 | 1.0000 |
| U_player_fouls | F1 | STARTER_UNDER | 0.00133 | -0.00006 | 0.1394 | 1.0000 |
| U_player_fouls | F1 | STARTER_UNDER_BLOW | 0.00234 | 0.00007 | 0.9405 | 1.0000 |
| U_player_fouls | F1 | BENCH_OVER | 0.00293 | 0.00061 | 0.9740 | 1.0000 |
| U_player_fouls | F1 | BENCH_OVER_BLOW | 0.01191 | -0.00015 | 0.1374 | 1.0000 |
| U_player_fouls | F2 | STARTER_UNDER | -0.00001 | 0.00002 | 0.6472 | 1.0000 |
| U_player_fouls | F2 | STARTER_UNDER_BLOW | 0.00096 | -0.00002 | 0.3318 | 1.0000 |
| U_player_fouls | F2 | BENCH_OVER | 0.00073 | -0.00003 | 0.3863 | 1.0000 |
| U_player_fouls | F2 | BENCH_OVER_BLOW | 0.00261 | -0.00013 | 0.3783 | 1.0000 |
| U_player_fouls | F3 | STARTER_UNDER | 0.02399 | 0.00053 | 0.9725 | 1.0000 |
| U_player_fouls | F3 | STARTER_UNDER_BLOW | 0.09174 | 0.00215 | 0.7791 | 1.0000 |
| U_player_fouls | F3 | BENCH_OVER | 0.10714 | 0.00862 | 0.8181 | 1.0000 |
| U_player_fouls | F3 | BENCH_OVER_BLOW | -0.01160 | -0.00032 | 0.1449 | 1.0000 |
| U_bench_x_pfoul | F1 | STARTER_UNDER | 0.00145 | 0.00006 | 0.8101 | 1.0000 |
| U_bench_x_pfoul | F1 | STARTER_UNDER_BLOW | 0.00239 | 0.00013 | 0.7461 | 1.0000 |
| U_bench_x_pfoul | F1 | BENCH_OVER | 0.00227 | -0.00005 | 0.3383 | 1.0000 |
| U_bench_x_pfoul | F1 | BENCH_OVER_BLOW | 0.01208 | 0.00002 | 0.8091 | 1.0000 |
| U_bench_x_pfoul | F2 | STARTER_UNDER | -0.00002 | 0.00001 | 0.5742 | 1.0000 |
| U_bench_x_pfoul | F2 | STARTER_UNDER_BLOW | 0.00099 | 0.00001 | 0.6407 | 1.0000 |
| U_bench_x_pfoul | F2 | BENCH_OVER | 0.00055 | -0.00021 | 0.2059 | 1.0000 |
| U_bench_x_pfoul | F2 | BENCH_OVER_BLOW | 0.00290 | 0.00016 | 0.5832 | 1.0000 |
| U_bench_x_pfoul | F3 | STARTER_UNDER | 0.02455 | 0.00109 | 0.7526 | 1.0000 |
| U_bench_x_pfoul | F3 | STARTER_UNDER_BLOW | 0.08761 | -0.00198 | 0.1519 | 1.0000 |
| U_bench_x_pfoul | F3 | BENCH_OVER | 0.10955 | 0.01103 | 0.9435 | 1.0000 |
| U_bench_x_pfoul | F3 | BENCH_OVER_BLOW | -0.00645 | 0.00482 | 1.0000 | 1.0000 |
| U_bench_x_preach | F1 | STARTER_UNDER | 0.00139 | 0.00001 | 0.5232 | 1.0000 |
| U_bench_x_preach | F1 | STARTER_UNDER_BLOW | 0.00216 | -0.00011 | 0.2774 | 1.0000 |
| U_bench_x_preach | F1 | BENCH_OVER | 0.00322 | 0.00090 | 0.9150 | 1.0000 |
| U_bench_x_preach | F1 | BENCH_OVER_BLOW | 0.01484 | 0.00278 | 0.9870 | 1.0000 |
| U_bench_x_preach | F2 | STARTER_UNDER | 0.00008 | 0.00012 | 0.8461 | 1.0000 |
| U_bench_x_preach | F2 | STARTER_UNDER_BLOW | 0.00099 | 0.00002 | 0.6407 | 1.0000 |
| U_bench_x_preach | F2 | BENCH_OVER | 0.00034 | -0.00042 | 0.1174 | 1.0000 |
| U_bench_x_preach | F2 | BENCH_OVER_BLOW | 0.00240 | -0.00033 | 0.2984 | 1.0000 |
| U_bench_x_preach | F3 | STARTER_UNDER | 0.02402 | 0.00056 | 0.6437 | 1.0000 |
| U_bench_x_preach | F3 | STARTER_UNDER_BLOW | 0.08419 | -0.00540 | 0.1204 | 1.0000 |
| U_bench_x_preach | F3 | BENCH_OVER | 0.11135 | 0.01283 | 0.9280 | 1.0000 |
| U_bench_x_preach | F3 | BENCH_OVER_BLOW | -0.00810 | 0.00318 | 1.0000 | 1.0000 |
| U_bench_x_preach_x_blow | F1 | STARTER_UNDER | 0.00145 | 0.00006 | 0.7481 | 1.0000 |
| U_bench_x_preach_x_blow | F1 | STARTER_UNDER_BLOW | 0.00248 | 0.00021 | 0.8521 | 1.0000 |
| U_bench_x_preach_x_blow | F1 | BENCH_OVER | 0.00227 | -0.00005 | 0.1249 | 1.0000 |
| U_bench_x_preach_x_blow | F1 | BENCH_OVER_BLOW | 0.01211 | 0.00005 | 0.8536 | 1.0000 |
| U_bench_x_preach_x_blow | F2 | STARTER_UNDER | -0.00005 | -0.00002 | 0.4168 | 1.0000 |
| U_bench_x_preach_x_blow | F2 | STARTER_UNDER_BLOW | 0.00097 | -0.00001 | 0.3348 | 1.0000 |
| U_bench_x_preach_x_blow | F2 | BENCH_OVER | 0.00060 | -0.00016 | 0.3238 | 1.0000 |
| U_bench_x_preach_x_blow | F2 | BENCH_OVER_BLOW | 0.00278 | 0.00004 | 0.5672 | 1.0000 |
| U_bench_x_preach_x_blow | F3 | STARTER_UNDER | 0.02448 | 0.00102 | 0.8561 | 1.0000 |
| U_bench_x_preach_x_blow | F3 | STARTER_UNDER_BLOW | 0.08843 | -0.00116 | 0.2669 | 1.0000 |
| U_bench_x_preach_x_blow | F3 | BENCH_OVER | 0.10575 | 0.00723 | 0.9730 | 1.0000 |
| U_bench_x_preach_x_blow | F3 | BENCH_OVER_BLOW | -0.00805 | 0.00323 | 1.0000 | 1.0000 |
| U_reach_x_pfoul | F1 | STARTER_UNDER | 0.00131 | -0.00008 | 0.1934 | 1.0000 |
| U_reach_x_pfoul | F1 | STARTER_UNDER_BLOW | 0.00222 | -0.00005 | 0.1519 | 1.0000 |
| U_reach_x_pfoul | F1 | BENCH_OVER | 0.00280 | 0.00048 | 0.9880 | 1.0000 |
| U_reach_x_pfoul | F1 | BENCH_OVER_BLOW | 0.01216 | 0.00010 | 0.7151 | 1.0000 |
| U_reach_x_pfoul | F2 | STARTER_UNDER | 0.00002 | 0.00006 | 0.7701 | 1.0000 |
| U_reach_x_pfoul | F2 | STARTER_UNDER_BLOW | 0.00096 | -0.00002 | 0.3473 | 1.0000 |
| U_reach_x_pfoul | F2 | BENCH_OVER | 0.00078 | 0.00002 | 0.5812 | 1.0000 |
| U_reach_x_pfoul | F2 | BENCH_OVER_BLOW | 0.00273 | 0.00000 | 0.5922 | 1.0000 |
| U_reach_x_pfoul | F3 | STARTER_UNDER | 0.02367 | 0.00021 | 0.6822 | 1.0000 |
| U_reach_x_pfoul | F3 | STARTER_UNDER_BLOW | 0.08838 | -0.00121 | 0.3903 | 1.0000 |
| U_reach_x_pfoul | F3 | BENCH_OVER | 0.10188 | 0.00336 | 0.9850 | 1.0000 |
| U_reach_x_pfoul | F3 | BENCH_OVER_BLOW | -0.01124 | 0.00004 | 0.6412 | 1.0000 |
| U_earlyfoul_x_pfoul | F1 | STARTER_UNDER | 0.00139 | -0.00000 | 0.4953 | 1.0000 |
| U_earlyfoul_x_pfoul | F1 | STARTER_UNDER_BLOW | 0.00242 | 0.00015 | 0.7601 | 1.0000 |
| U_earlyfoul_x_pfoul | F1 | BENCH_OVER | 0.00263 | 0.00031 | 0.9975 | 1.0000 |
| U_earlyfoul_x_pfoul | F1 | BENCH_OVER_BLOW | 0.01149 | -0.00057 | 0.1799 | 1.0000 |
| U_earlyfoul_x_pfoul | F2 | STARTER_UNDER | 0.00002 | 0.00006 | 0.7011 | 1.0000 |
| U_earlyfoul_x_pfoul | F2 | STARTER_UNDER_BLOW | 0.00110 | 0.00013 | 0.8441 | 1.0000 |
| U_earlyfoul_x_pfoul | F2 | BENCH_OVER | 0.00072 | -0.00005 | 0.4108 | 1.0000 |
| U_earlyfoul_x_pfoul | F2 | BENCH_OVER_BLOW | 0.00372 | 0.00099 | 0.7636 | 1.0000 |
| U_earlyfoul_x_pfoul | F3 | STARTER_UNDER | 0.02162 | -0.00183 | 0.3023 | 1.0000 |
| U_earlyfoul_x_pfoul | F3 | STARTER_UNDER_BLOW | 0.08263 | -0.00696 | 0.1999 | 1.0000 |
| U_earlyfoul_x_pfoul | F3 | BENCH_OVER | 0.09739 | -0.00113 | 0.4303 | 1.0000 |
| U_earlyfoul_x_pfoul | F3 | BENCH_OVER_BLOW | -0.01167 | -0.00039 | 0.4458 | 1.0000 |
| U_bench_x_pfoul_x_close | F1 | STARTER_UNDER | 0.00142 | 0.00003 | 0.8576 | 1.0000 |
| U_bench_x_pfoul_x_close | F1 | STARTER_UNDER_BLOW | 0.00219 | -0.00008 | 0.1664 | 1.0000 |
| U_bench_x_pfoul_x_close | F1 | BENCH_OVER | 0.00242 | 0.00009 | 0.7546 | 1.0000 |
| U_bench_x_pfoul_x_close | F1 | BENCH_OVER_BLOW | 0.01204 | -0.00002 | 0.4598 | 1.0000 |
| U_bench_x_pfoul_x_close | F2 | STARTER_UNDER | -0.00001 | 0.00003 | 0.7086 | 1.0000 |
| U_bench_x_pfoul_x_close | F2 | STARTER_UNDER_BLOW | 0.00098 | 0.00001 | 0.5567 | 1.0000 |
| U_bench_x_pfoul_x_close | F2 | BENCH_OVER | 0.00080 | 0.00004 | 0.8321 | 1.0000 |
| U_bench_x_pfoul_x_close | F2 | BENCH_OVER_BLOW | 0.00283 | 0.00009 | 0.5487 | 1.0000 |
| U_bench_x_pfoul_x_close | F3 | STARTER_UNDER | 0.02408 | 0.00062 | 0.6247 | 1.0000 |
| U_bench_x_pfoul_x_close | F3 | STARTER_UNDER_BLOW | 0.08885 | -0.00073 | 0.4163 | 1.0000 |
| U_bench_x_pfoul_x_close | F3 | BENCH_OVER | 0.11612 | 0.01761 | 0.9960 | 1.0000 |
| U_bench_x_pfoul_x_close | F3 | BENCH_OVER_BLOW | -0.01055 | 0.00072 | 1.0000 | 1.0000 |
| U_bench_x_pbench2 | F1 | STARTER_UNDER | 0.00141 | 0.00002 | 0.5642 | 1.0000 |
| U_bench_x_pbench2 | F1 | STARTER_UNDER_BLOW | 0.00222 | -0.00005 | 0.3373 | 1.0000 |
| U_bench_x_pbench2 | F1 | BENCH_OVER | 0.00233 | 0.00001 | 0.7971 | 1.0000 |
| U_bench_x_pbench2 | F1 | BENCH_OVER_BLOW | 0.01225 | 0.00019 | 0.6937 | 1.0000 |
| U_bench_x_pbench2 | F2 | STARTER_UNDER | 0.00006 | 0.00010 | 0.8056 | 1.0000 |
| U_bench_x_pbench2 | F2 | STARTER_UNDER_BLOW | 0.00100 | 0.00002 | 0.5527 | 1.0000 |
| U_bench_x_pbench2 | F2 | BENCH_OVER | 0.00038 | -0.00038 | 0.0660 | 1.0000 |
| U_bench_x_pbench2 | F2 | BENCH_OVER_BLOW | 0.00242 | -0.00031 | 0.1759 | 1.0000 |
| U_bench_x_pbench2 | F3 | STARTER_UNDER | 0.02442 | 0.00097 | 0.6392 | 1.0000 |
| U_bench_x_pbench2 | F3 | STARTER_UNDER_BLOW | 0.08555 | -0.00403 | 0.1249 | 1.0000 |
| U_bench_x_pbench2 | F3 | BENCH_OVER | 0.10244 | 0.00392 | 0.8776 | 1.0000 |
| U_bench_x_pbench2 | F3 | BENCH_OVER_BLOW | -0.01790 | -0.00662 | 0.2119 | 1.0000 |
| U_player_preach | F1 | STARTER_UNDER | 0.00139 | -0.00000 | 0.1174 | 1.0000 |
| U_player_preach | F1 | STARTER_UNDER_BLOW | 0.00257 | 0.00030 | 0.9585 | 1.0000 |
| U_player_preach | F1 | BENCH_OVER | 0.00230 | -0.00003 | 0.2144 | 1.0000 |
| U_player_preach | F1 | BENCH_OVER_BLOW | 0.01159 | -0.00047 | 0.1029 | 1.0000 |
| U_player_preach | F2 | STARTER_UNDER | -0.00006 | -0.00002 | 0.2469 | 1.0000 |
| U_player_preach | F2 | STARTER_UNDER_BLOW | 0.00104 | 0.00006 | 0.9080 | 1.0000 |
| U_player_preach | F2 | BENCH_OVER | 0.00065 | -0.00011 | 0.3123 | 1.0000 |
| U_player_preach | F2 | BENCH_OVER_BLOW | 0.00243 | -0.00030 | 0.3443 | 1.0000 |
| U_player_preach | F3 | STARTER_UNDER | 0.02413 | 0.00067 | 0.9995 | 1.0000 |
| U_player_preach | F3 | STARTER_UNDER_BLOW | 0.09110 | 0.00151 | 0.8431 | 1.0000 |
| U_player_preach | F3 | BENCH_OVER | 0.10600 | 0.00748 | 0.6747 | 1.0000 |
| U_player_preach | F3 | BENCH_OVER_BLOW | -0.01069 | 0.00059 | 0.8161 | 1.0000 |
| U_draw_x_pfoul | F1 | STARTER_UNDER | 0.00157 | 0.00018 | 0.8776 | 1.0000 |
| U_draw_x_pfoul | F1 | STARTER_UNDER_BLOW | 0.00222 | -0.00005 | 0.2469 | 1.0000 |
| U_draw_x_pfoul | F1 | BENCH_OVER | 0.00232 | -0.00000 | 0.4703 | 1.0000 |
| U_draw_x_pfoul | F1 | BENCH_OVER_BLOW | 0.01203 | -0.00003 | 0.4403 | 1.0000 |
| U_draw_x_pfoul | F2 | STARTER_UNDER | -0.00006 | -0.00002 | 0.3338 | 1.0000 |
| U_draw_x_pfoul | F2 | STARTER_UNDER_BLOW | 0.00098 | 0.00000 | 0.7486 | 1.0000 |
| U_draw_x_pfoul | F2 | BENCH_OVER | 0.00081 | 0.00005 | 0.6792 | 1.0000 |
| U_draw_x_pfoul | F2 | BENCH_OVER_BLOW | 0.00262 | -0.00011 | 0.3573 | 1.0000 |
| U_draw_x_pfoul | F3 | STARTER_UNDER | 0.02352 | 0.00006 | 0.5287 | 1.0000 |
| U_draw_x_pfoul | F3 | STARTER_UNDER_BLOW | 0.08841 | -0.00118 | 0.4633 | 1.0000 |
| U_draw_x_pfoul | F3 | BENCH_OVER | 0.10874 | 0.01022 | 0.9390 | 1.0000 |
| U_draw_x_pfoul | F3 | BENCH_OVER_BLOW | -0.01131 | -0.00003 | 0.5147 | 1.0000 |
| U_b2b_x_blow | F1 | STARTER_UNDER | 0.00140 | 0.00001 | 0.9485 | 1.0000 |
| U_b2b_x_blow | F1 | STARTER_UNDER_BLOW | 0.00276 | 0.00049 | 0.9645 | 1.0000 |
| U_b2b_x_blow | F1 | BENCH_OVER | 0.00246 | 0.00013 | 0.6212 | 1.0000 |
| U_b2b_x_blow | F1 | BENCH_OVER_BLOW | 0.01238 | 0.00032 | 0.6547 | 1.0000 |
| U_b2b_x_blow | F2 | STARTER_UNDER | 0.00005 | 0.00008 | 0.7541 | 1.0000 |
| U_b2b_x_blow | F2 | STARTER_UNDER_BLOW | 0.00098 | 0.00000 | 0.5377 | 1.0000 |
| U_b2b_x_blow | F2 | BENCH_OVER | 0.00074 | -0.00002 | 0.4683 | 1.0000 |
| U_b2b_x_blow | F2 | BENCH_OVER_BLOW | 0.00274 | 0.00000 | 0.5292 | 1.0000 |
| U_b2b_x_blow | F3 | STARTER_UNDER | 0.03075 | 0.00729 | 0.9965 | 1.0000 |
| U_b2b_x_blow | F3 | STARTER_UNDER_BLOW | 0.10403 | 0.01445 | 0.9965 | 1.0000 |
| U_b2b_x_blow | F3 | BENCH_OVER | 0.12815 | 0.02963 | 0.9825 | 1.0000 |
| U_b2b_x_blow | F3 | BENCH_OVER_BLOW | -0.01065 | 0.00063 | 0.8711 | 1.0000 |
| U_player_sens_x_blow | F1 | STARTER_UNDER | 0.00132 | -0.00007 | 0.1979 | 1.0000 |
| U_player_sens_x_blow | F1 | STARTER_UNDER_BLOW | 0.00225 | -0.00002 | 0.4593 | 1.0000 |
| U_player_sens_x_blow | F1 | BENCH_OVER | 0.00239 | 0.00007 | 0.7491 | 1.0000 |
| U_player_sens_x_blow | F1 | BENCH_OVER_BLOW | 0.01193 | -0.00013 | 0.3703 | 1.0000 |
| U_player_sens_x_blow | F2 | STARTER_UNDER | 0.00013 | 0.00016 | 0.9435 | 1.0000 |
| U_player_sens_x_blow | F2 | STARTER_UNDER_BLOW | 0.00094 | -0.00004 | 0.4023 | 1.0000 |
| U_player_sens_x_blow | F2 | BENCH_OVER | 0.00074 | -0.00003 | 0.0420 | 1.0000 |
| U_player_sens_x_blow | F2 | BENCH_OVER_BLOW | 0.00267 | -0.00006 | 0.4373 | 1.0000 |
| U_player_sens_x_blow | F3 | STARTER_UNDER | 0.02346 | -0.00000 | 0.2854 | 1.0000 |
| U_player_sens_x_blow | F3 | STARTER_UNDER_BLOW | 0.08959 | 0.00000 | 0.9850 | 1.0000 |
| U_player_sens_x_blow | F3 | BENCH_OVER | 0.09852 | 0.00000 | 0.9845 | 1.0000 |
| U_player_sens_x_blow | F3 | BENCH_OVER_BLOW | -0.01128 | -0.00000 | 0.1129 | 1.0000 |

## Pass/Fail Gate
- `EDGE`: False | F3 test max ET dates=11 (>=15 required: False) | ROI candidates passing=[]; hist FOUL B1 pass by cell={'STARTER_UNDER': {'BASE': False, 'FOUL': False}, 'STARTER_UNDER_BLOW': {'BASE': False, 'FOUL': False}, 'BENCH_OVER': {'BASE': False, 'FOUL': False}, 'BENCH_OVER_BLOW': {'BASE': False, 'FOUL': False}}; F3 FOUL beats Kalshi mid by cell={'STARTER_UNDER': False, 'STARTER_UNDER_BLOW': False, 'BENCH_OVER': False, 'BENCH_OVER_BLOW': False}; beats B1 close by cell={'STARTER_UNDER': False, 'STARTER_UNDER_BLOW': False, 'BENCH_OVER': False, 'BENCH_OVER_BLOW': False}.
- `DEPLOYABLE_FIX`: False | requires matched F1&F2 B1 calibration pass AND F3 Kalshi-mid calibration pass.
- `Verdict`: **NO EDGE** | confidence: moderate-high if NO EDGE on the pregame two-foul bench ROI hypothesis; low for live-only use and beyond Dec-2026.
- Frozen evaluator / blind recompute summary: {"preds_rows": 847, "variant": "F3_MAIN_STARTER_UNDER_BENCH_OVER_35_70_FOUL", "metrics": {"n": 847, "hit_rate": 0.5950413223140496, "brier": 0.24859400508385382, "log_loss": 0.7013173539597025, "brier_model": 0.24859400508385382, "brier_market": 0.22537579693034238, "brier_skill_vs_market": -0.10301997139776087, "ece_10bin": 0.0942811384741763, "roi_pre_fee": 0.029516903278521092, "roi_post_fee": -0.004916187881300741, "p_value_roi_post_fee_le0": 0.5517241379310345}} | blind={"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 847, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-11 .. 2026-12-26)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 847, "claimed": 847.0, "units": "count", "recomputed": 847, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5950413223140496, "claimed": 0.5950413223140496, "units": "fraction", "recomputed": 0.5950413223140496, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.24859400508385382, "claimed": 0.24859400508385382, "units": "fraction", "recomputed": 0.24859400508385382, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_market", "metric": "brier_market", "claimed_raw": 0.22537579693034238, "claimed": 0.22537579693034238, "units": "fraction", "recomputed": 0.22537579693034238, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.7013173539597025, "claimed": 0.7013173539597025, "units": "fraction", "recomputed": 0.7013173539597025, "diff": 0.0, "status": "MATCH"}], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: test)"]}

## Why It Missed (NO EDGE) & Next Branches
- **Mechanism is real but weakly persistent:** the raw Q1 two-foul bench rate is high (78.2% of starters who reach 2 Q1 fouls are benched for the rest of Q1), but team-season persistence is unstable across seasons (r = 0.38 / 0.11 / 0.65 for 23-24->24-25 / 24-25->25-26 / 25-26->26-27; SD 0.117 in 2025-26), so a prior-season team proxy is a noisy forecast of this season's coaching rule. Player Q1 foul rate is only moderately persistent (r = 0.44 / 0.51 / 0.36).
- **Pregame-only framing loses the condition:** the event (a starter reaching 2 Q1 fouls) is not known at T-60, so the pregame model can only place a small average tilt on all games; the FOUL model is worse than or equal to BASE and worse than B1_market_close / Kalshi mid on Brier and log-loss in every fold/cell (0/855 formal tests BH/Holm significant, 0 beneficial).
- **Market already prices minutes:** B1 consensus_main closes and Kalshi mids already absorb the average foul/bench effect; F3 taker ROI at real asks is negative after exact ceil fee in 16 of 20 model+arm cells (the 4 positive cells are all in the small STARTER_UNDER_BLOW cell, n=57-118 over 7 dates, with clustered CIs spanning zero), none pass the clustered CI/BH/Holm gate, and price-matched placebos show no consistent edge.
- **Window shortfall:** the Dec-11..Dec-26 F3 test window has only 7-11 ET dates with main-line MR-80 props (<15 required), so EDGE cannot be certified even if a cell were positive; full Dec quote_time_log/results coverage gate passed (19 ET dates, 32,811 entry sides).
- **Next branch 1 (live-only microstructure):** test the signal as a live in-game trigger using Q1 possession/play-by-play: P(rest-of-Q1 bench | 2nd foul at time t, score margin, player foul rate) vs live Kalshi prop quotes at the moment of the 2nd foul; requires live quote snapshots and a fill-conditional maker sim before any maker-ROI claim.
- **Next branch 2 (richer coach-regime state):** replace the one-season team proxy with a hierarchical coach/rotation model (multi-season EB prior + lineup-thinness/bench-quality and returning-coach continuity features), and test player-level Q1 foul propensity with availability/injury and referee-crew variables on a >=15-ET-date test window.

## What Could Not Be Checked / Notes
- Head-coach names are absent locally; two-foul bench tendency is a team-coach regime proxy (team identity, EB-shrunk). Mid-season coach changes are not isolated.
- F3 B1_market_close is available only for sharp close props from Dec 16 onward; 616/847 primary test-window rows match (earlier Dec dates have no sharp close rows and use Kalshi mid only). B1 close is real-vig sportsbook consensus, not a Kalshi quote.
- F3 test window 2026-12-11..2026-12-31 contains 7-11 ET dates with main-line MR-80 prop rows in the four cells; if below 15 ET dates, no EDGE can be certified regardless of ROI.
- PBP 2026-27 raw summaries run through Dec 25; F3 prior-season feature map uses 2025-26 only (strictly prior information). No head-coach labels were used; early-foul events are pregame-prior features, not live signals.
- No maker-ROI claim is made; no shadow-fill simulator claim; taker-only real-ask evaluation.
