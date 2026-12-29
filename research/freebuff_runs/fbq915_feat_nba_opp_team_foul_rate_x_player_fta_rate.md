# FBQ-915: Player FTA/FGA x Opponent Team Foul Rate Interaction for NBA PTS Overs
- Study: `FBQ915` | generated: 2026-12-29T01:16:31Z | seed: 9152026 | B=2000 game+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); confidence: high against EDGE on available data: historical F1/F2 OOS (n~19k, 320+ ET dates) plus F3 point estimates show no incremental log-loss gain and negative real-ask ROI; F3 test window has only 12 ET dates (11 for 35-70c), below the 15-date gate
- Formal tests: 491 | BH q<=0.05: 0 (beneficial 0) | Holm<=0.05: 0 (beneficial 0) | F3 full coverage gate=True

## Strongest Counterargument
Markets already price FTA-heavy scorers and opponent foul propensity; the interaction is noisy at game level and mostly absorbed by the real-vig consensus/Kalshi mid. Any residual faces exact taker fees, spread<=0.05, and clustered uncertainty, while the Dec-2026 test window has only 11 ET dates for the 35-70c PTS cell (below the required 15 ET dates).

## Objective / Hypothesis
- Creative variable t2735u-d/c: rolling (player FTA/FGA) x (opponent team PF per 100 possessions) adds OOS log-loss gain over mid for PTS overs.
- Counterargument tested head-on: interaction is insignificant OOS, does not beat the market mid or B1_market_close, and does not produce positive fee-adjusted ROI.

## Data, Structural Gaps & Guardrails
- Historical F1/F2 panel: real-vig consensus_main only (`research/runpod_gpu/batch16_build/data/fs_nba_base.parquet` stat=pts); rows=19,141 (raw 19,347, Nov 28-29 excluded 206), seasons={'2024-25': 6499, '2023-24': 6356, '2025-26': 6286}, games=1284, dates=472; fair==ask rate=0.000000; avg vig (po+pu-1)=0.0677; banned `translated_main_fair` used=0; feature coverage=0.9830; prior_n>=3 rate=0.9835.
- Box feature build (strictly prior games): player-game rows=89,596, seasons={'2025-26': 26565, '2023-24': 26309, '2024-25': 26231, '2026-27': 10491}; team-game rows=8,342; raw 2026-27 box games=478 over 65 ET dates (2026-10-20..2026-12-27), player rows=12,488.
- Feature distribution: p_fta_fga mean=0.2538 sd=0.0959; opp_pf100 mean=19.0597 sd=1.9379; interaction mean=0.0551 sd=0.3329.
- Season-to-season persistence (Pearson corr): 2023-24->2024-25=0.526; 2024-25->2025-26=0.627; 2025-26->2026-27=0.538; player_FTA/FGA_2023-24->2024-25=0.786; player_FTA/FGA_2024-25->2025-26=0.810; player_FTA/FGA_2025-26->2026-27=0.736
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBAPTS only): quote files=591, quote rows=3,382,982; results finalized binary=33,913; Dec joined legs=33,724 over 22 ET dates; NBA PTS settled tickers=4,345 over 19 ET dates (full 15+ date/23k+ leg gate=True).
- F3 panel: entry sides=1,681; main-line YES matched box=1,681 over 19 ET dates and 129 games (2026-12-03..2026-12-27); unmatched=0; DNP excluded=0; ET quote-vs-box mismatches=0; ask 35-70 rows=320 over 18 ET dates; B1 close matched=269 over 8 dates; test window rows(all)=1226 over 12 ET dates, ask35-70 test rows=222 over 11 ET dates.
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2026-12-03..2026-12-10 then expanding ET-date walk-forward for test 2026-12-11..2026-12-27; zero game overlap; no Nov 28-29 fitting; ET slate_date from UTC->America/New_York; only real-vig consensus_main (historical) and real Kalshi asks (F3); exact taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded; no maker-ROI claim; no SQLite opened; no bets/APIs/secrets.
- F3 cell training sufficiency: insufficient expanding train rows (<60) for ['F3_HIGH_INTERACTION']; these cells are reported as insufficient and excluded from OOS model/ROI tests.

## Historical F1/F2 OOS vs Market Mid (real-vig consensus, clustered B=2000)
| fold | cell | model | n_train | n_test | dates | dBrier_vs_mid | dLogLoss_vs_mid | CI_date_dLL | p_cons |
|---|---|---|---|---|---|---|---|---|---|
| F1 | H_ALL_PTS_OVER | BASE | 6050 | 6492 | 161 | 0.00059 | 0.00119 | [-0.00002, 0.00234] | 0.9740 |
| F1 | H_ALL_PTS_OVER | C_INTERACTION | 6050 | 6492 | 161 | 0.00071 | 0.00143 | [0.00020, 0.00272] | 0.9880 |
| F1 | H_ALL_PTS_OVER | FULL | 6050 | 6492 | 161 | 0.00078 | 0.00155 | [0.00022, 0.00282] | 0.9905 |
| F1 | H_ASK35_70 | BASE | 6043 | 6492 | 161 | 0.00059 | 0.00118 | [0.00006, 0.00231] | 0.9805 |
| F1 | H_ASK35_70 | C_INTERACTION | 6043 | 6492 | 161 | 0.00071 | 0.00142 | [0.00016, 0.00265] | 0.9860 |
| F1 | H_ASK35_70 | FULL | 6043 | 6492 | 161 | 0.00076 | 0.00153 | [0.00022, 0.00286] | 0.9890 |
| F1 | H_STARTER_OVER | BASE | 3950 | 4150 | 161 | 0.00035 | 0.00069 | [-0.00102, 0.00250] | 0.7876 |
| F1 | H_STARTER_OVER | C_INTERACTION | 3950 | 4150 | 161 | 0.00040 | 0.00079 | [-0.00088, 0.00267] | 0.8101 |
| F1 | H_STARTER_OVER | FULL | 3950 | 4150 | 161 | 0.00056 | 0.00111 | [-0.00081, 0.00305] | 0.8631 |
| F1 | H_HIGH_INTERACTION | BASE | 2419 | 2632 | 161 | 0.00227 | 0.00462 | [0.00102, 0.00798] | 0.9950 |
| F1 | H_HIGH_INTERACTION | C_INTERACTION | 2419 | 2632 | 161 | 0.00238 | 0.00483 | [0.00128, 0.00839] | 0.9965 |
| F1 | H_HIGH_INTERACTION | FULL | 2419 | 2632 | 161 | 0.00268 | 0.00545 | [0.00176, 0.00926] | 0.9975 |
| F2 | H_ALL_PTS_OVER | BASE | 12542 | 6274 | 159 | 0.00037 | 0.00074 | [0.00001, 0.00150] | 0.9760 |
| F2 | H_ALL_PTS_OVER | C_INTERACTION | 12542 | 6274 | 159 | 0.00039 | 0.00078 | [0.00003, 0.00150] | 0.9785 |
| F2 | H_ALL_PTS_OVER | FULL | 12542 | 6274 | 159 | 0.00051 | 0.00102 | [0.00025, 0.00186] | 0.9955 |
| F2 | H_ASK35_70 | BASE | 12535 | 6266 | 159 | 0.00035 | 0.00070 | [-0.00003, 0.00145] | 0.9705 |
| F2 | H_ASK35_70 | C_INTERACTION | 12535 | 6266 | 159 | 0.00037 | 0.00075 | [-0.00001, 0.00154] | 0.9700 |
| F2 | H_ASK35_70 | FULL | 12535 | 6266 | 159 | 0.00050 | 0.00100 | [0.00020, 0.00179] | 0.9950 |
| F2 | H_STARTER_OVER | BASE | 8100 | 3965 | 159 | 0.00072 | 0.00145 | [0.00004, 0.00280] | 0.9775 |
| F2 | H_STARTER_OVER | C_INTERACTION | 8100 | 3965 | 159 | 0.00077 | 0.00154 | [0.00015, 0.00293] | 0.9840 |
| F2 | H_STARTER_OVER | FULL | 8100 | 3965 | 159 | 0.00076 | 0.00152 | [0.00001, 0.00299] | 0.9765 |
| F2 | H_HIGH_INTERACTION | BASE | 5051 | 1848 | 158 | 0.00094 | 0.00188 | [0.00008, 0.00364] | 0.9795 |
| F2 | H_HIGH_INTERACTION | C_INTERACTION | 5051 | 1848 | 158 | 0.00083 | 0.00167 | [-0.00015, 0.00368] | 0.9620 |
| F2 | H_HIGH_INTERACTION | FULL | 5051 | 1848 | 158 | 0.00165 | 0.00335 | [0.00091, 0.00588] | 0.9970 |

Positive d values mean model worse than market mid; negative means better.

## Historical F1/F2 Incremental Candidate vs BASE (OOS, clustered B=2000)
| fold | cell | candidate | dLL_vs_BASE | dBrier_vs_BASE | CI_date_dLL | p_cons |
|---|---|---|---|---|---|---|
| F1 | H_ALL_PTS_OVER | C_P_FTA_FGA | 0.00008 | 0.00004 | [-0.00021, 0.00038] | 0.6932 |
| F1 | H_ALL_PTS_OVER | C_OPP_PF100 | 0.00001 | 0.00000 | [-0.00005, 0.00007] | 0.6302 |
| F1 | H_ALL_PTS_OVER | C_INTERACTION | 0.00024 | 0.00012 | [-0.00018, 0.00064] | 0.8856 |
| F1 | H_ALL_PTS_OVER | C_INTERACTION_RAW | 0.00007 | 0.00003 | [-0.00019, 0.00032] | 0.6837 |
| F1 | H_ALL_PTS_OVER | C_FTA36 | 0.00011 | 0.00005 | [-0.00007, 0.00030] | 0.8791 |
| F1 | H_ALL_PTS_OVER | C_FTA36_X_OPP_PF | 0.00007 | 0.00004 | [-0.00008, 0.00023] | 0.8321 |
| F1 | H_ALL_PTS_OVER | C_FTA_DRAW_X_OPP_PF | 0.00003 | 0.00002 | [-0.00012, 0.00018] | 0.6707 |
| F1 | H_ALL_PTS_OVER | C_FGA_VOL_X_OPP_PF | 0.00015 | 0.00008 | [-0.00015, 0.00043] | 0.8791 |
| F1 | H_ASK35_70 | C_P_FTA_FGA | 0.00009 | 0.00004 | [-0.00020, 0.00039] | 0.7261 |
| F1 | H_ASK35_70 | C_OPP_PF100 | 0.00001 | 0.00000 | [-0.00004, 0.00006] | 0.6007 |
| F1 | H_ASK35_70 | C_INTERACTION | 0.00024 | 0.00012 | [-0.00018, 0.00062] | 0.8646 |
| F1 | H_ASK35_70 | C_INTERACTION_RAW | 0.00007 | 0.00003 | [-0.00019, 0.00033] | 0.6942 |
| F1 | H_ASK35_70 | C_FTA36 | 0.00011 | 0.00005 | [-0.00007, 0.00029] | 0.8781 |
| F1 | H_ASK35_70 | C_FTA36_X_OPP_PF | 0.00007 | 0.00004 | [-0.00008, 0.00023] | 0.8351 |
| F1 | H_ASK35_70 | C_FTA_DRAW_X_OPP_PF | 0.00003 | 0.00002 | [-0.00011, 0.00018] | 0.6762 |
| F1 | H_ASK35_70 | C_FGA_VOL_X_OPP_PF | 0.00015 | 0.00008 | [-0.00012, 0.00043] | 0.8651 |
| F1 | H_STARTER_OVER | C_P_FTA_FGA | 0.00002 | 0.00001 | [-0.00014, 0.00020] | 0.6232 |
| F1 | H_STARTER_OVER | C_OPP_PF100 | 0.00003 | 0.00002 | [-0.00045, 0.00050] | 0.5442 |
| F1 | H_STARTER_OVER | C_INTERACTION | 0.00010 | 0.00005 | [-0.00034, 0.00050] | 0.6777 |
| F1 | H_STARTER_OVER | C_INTERACTION_RAW | -0.00000 | -0.00000 | [-0.00000, 0.00000] | 0.3638 |
| F1 | H_STARTER_OVER | C_FTA36 | 0.00008 | 0.00004 | [-0.00009, 0.00025] | 0.8161 |
| F1 | H_STARTER_OVER | C_FTA36_X_OPP_PF | -0.00001 | -0.00000 | [-0.00002, 0.00001] | 0.2709 |
| F1 | H_STARTER_OVER | C_FTA_DRAW_X_OPP_PF | -0.00001 | -0.00001 | [-0.00007, 0.00004] | 0.3193 |
| F1 | H_STARTER_OVER | C_FGA_VOL_X_OPP_PF | 0.00024 | 0.00012 | [-0.00026, 0.00072] | 0.8306 |
| F1 | H_HIGH_INTERACTION | C_P_FTA_FGA | 0.00000 | 0.00000 | [-0.00001, 0.00002] | 0.6872 |
| F1 | H_HIGH_INTERACTION | C_OPP_PF100 | 0.00074 | 0.00037 | [-0.00026, 0.00175] | 0.9280 |
| F1 | H_HIGH_INTERACTION | C_INTERACTION | 0.00021 | 0.00010 | [-0.00089, 0.00131] | 0.6587 |
| F1 | H_HIGH_INTERACTION | C_INTERACTION_RAW | 0.00003 | 0.00002 | [-0.00022, 0.00029] | 0.6152 |
| F1 | H_HIGH_INTERACTION | C_FTA36 | 0.00012 | 0.00006 | [-0.00023, 0.00047] | 0.7511 |
| F1 | H_HIGH_INTERACTION | C_FTA36_X_OPP_PF | 0.00003 | 0.00002 | [-0.00022, 0.00027] | 0.6272 |
| F1 | H_HIGH_INTERACTION | C_FTA_DRAW_X_OPP_PF | -0.00000 | -0.00000 | [-0.00006, 0.00005] | 0.4393 |
| F1 | H_HIGH_INTERACTION | C_FGA_VOL_X_OPP_PF | 0.00008 | 0.00004 | [-0.00054, 0.00069] | 0.6107 |
| F2 | H_ALL_PTS_OVER | C_P_FTA_FGA | 0.00013 | 0.00006 | [-0.00003, 0.00027] | 0.9485 |
| F2 | H_ALL_PTS_OVER | C_OPP_PF100 | 0.00001 | 0.00000 | [-0.00005, 0.00007] | 0.5902 |
| F2 | H_ALL_PTS_OVER | C_INTERACTION | 0.00004 | 0.00002 | [-0.00009, 0.00017] | 0.7596 |
| F2 | H_ALL_PTS_OVER | C_INTERACTION_RAW | 0.00015 | 0.00008 | [-0.00001, 0.00033] | 0.9680 |
| F2 | H_ALL_PTS_OVER | C_FTA36 | -0.00002 | -0.00001 | [-0.00004, 0.00001] | 0.0920 |
| F2 | H_ALL_PTS_OVER | C_FTA36_X_OPP_PF | -0.00000 | -0.00000 | [-0.00001, 0.00000] | 0.0405 |
| F2 | H_ALL_PTS_OVER | C_FTA_DRAW_X_OPP_PF | 0.00004 | 0.00002 | [-0.00002, 0.00010] | 0.9320 |
| F2 | H_ALL_PTS_OVER | C_FGA_VOL_X_OPP_PF | -0.00002 | -0.00001 | [-0.00005, 0.00002] | 0.2204 |
| F2 | H_ASK35_70 | C_P_FTA_FGA | 0.00013 | 0.00007 | [-0.00003, 0.00029] | 0.9545 |
| F2 | H_ASK35_70 | C_OPP_PF100 | 0.00001 | 0.00000 | [-0.00005, 0.00006] | 0.5842 |
| F2 | H_ASK35_70 | C_INTERACTION | 0.00004 | 0.00002 | [-0.00009, 0.00017] | 0.7621 |
| F2 | H_ASK35_70 | C_INTERACTION_RAW | 0.00015 | 0.00008 | [-0.00003, 0.00032] | 0.9655 |
| F2 | H_ASK35_70 | C_FTA36 | -0.00002 | -0.00001 | [-0.00004, 0.00001] | 0.0760 |
| F2 | H_ASK35_70 | C_FTA36_X_OPP_PF | -0.00000 | -0.00000 | [-0.00001, 0.00000] | 0.0420 |
| F2 | H_ASK35_70 | C_FTA_DRAW_X_OPP_PF | 0.00004 | 0.00002 | [-0.00001, 0.00010] | 0.9380 |
| F2 | H_ASK35_70 | C_FGA_VOL_X_OPP_PF | -0.00002 | -0.00001 | [-0.00006, 0.00002] | 0.1824 |
| F2 | H_STARTER_OVER | C_P_FTA_FGA | 0.00003 | 0.00001 | [-0.00003, 0.00009] | 0.8616 |
| F2 | H_STARTER_OVER | C_OPP_PF100 | 0.00000 | 0.00000 | [-0.00025, 0.00025] | 0.4943 |
| F2 | H_STARTER_OVER | C_INTERACTION | 0.00009 | 0.00004 | [-0.00010, 0.00029] | 0.8471 |
| F2 | H_STARTER_OVER | C_INTERACTION_RAW | -0.00003 | -0.00002 | [-0.00009, 0.00003] | 0.1704 |
| F2 | H_STARTER_OVER | C_FTA36 | -0.00009 | -0.00004 | [-0.00023, 0.00006] | 0.1199 |
| F2 | H_STARTER_OVER | C_FTA36_X_OPP_PF | -0.00013 | -0.00006 | [-0.00035, 0.00009] | 0.1349 |
| F2 | H_STARTER_OVER | C_FTA_DRAW_X_OPP_PF | -0.00012 | -0.00006 | [-0.00032, 0.00008] | 0.1219 |
| F2 | H_STARTER_OVER | C_FGA_VOL_X_OPP_PF | -0.00011 | -0.00006 | [-0.00032, 0.00010] | 0.1264 |
| F2 | H_HIGH_INTERACTION | C_P_FTA_FGA | -0.00010 | -0.00005 | [-0.00022, 0.00002] | 0.0630 |
| F2 | H_HIGH_INTERACTION | C_OPP_PF100 | 0.00000 | -0.00000 | [-0.00073, 0.00068] | 0.5022 |
| F2 | H_HIGH_INTERACTION | C_INTERACTION | -0.00021 | -0.00011 | [-0.00103, 0.00057] | 0.3183 |
| F2 | H_HIGH_INTERACTION | C_INTERACTION_RAW | -0.00020 | -0.00010 | [-0.00052, 0.00010] | 0.1009 |
| F2 | H_HIGH_INTERACTION | C_FTA36 | 0.00011 | 0.00005 | [-0.00008, 0.00031] | 0.8716 |
| F2 | H_HIGH_INTERACTION | C_FTA36_X_OPP_PF | 0.00019 | 0.00010 | [-0.00010, 0.00051] | 0.8976 |
| F2 | H_HIGH_INTERACTION | C_FTA_DRAW_X_OPP_PF | -0.00010 | -0.00005 | [-0.00025, 0.00005] | 0.0925 |
| F2 | H_HIGH_INTERACTION | C_FGA_VOL_X_OPP_PF | 0.00024 | 0.00012 | [-0.00035, 0.00081] | 0.8056 |

## Historical F1/F2 Fee-Adjusted ROI (real-vig consensus implied ask proxy; exact taker fee; price-matched placebo)
| fold | cell | model+arm | n | dates | hit | mean_ask | ROI_post_fee | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|
| F1 | H_ALL_PTS_OVER | BASE|ALL | 6492 | 161 | 0.484 | 0.534 | -12.77% | [-14.67%, -10.90%] | -12.77% |
| F1 | H_ALL_PTS_OVER | BASE|EDGE0 | 65 | 46 | 0.508 | 0.539 | -9.19% | [-26.36%, 7.50%] | -12.86% |
| F1 | H_ALL_PTS_OVER | C_INTERACTION|ALL | 6492 | 161 | 0.484 | 0.534 | -12.77% | [-14.65%, -10.93%] | -12.77% |
| F1 | H_ALL_PTS_OVER | C_INTERACTION|EDGE0 | 103 | 64 | 0.544 | 0.538 | -2.60% | [-18.40%, 13.87%] | -13.02% |
| F1 | H_ALL_PTS_OVER | C_INTERACTION|EDGE2 | 12 | 10 | 0.417 | 0.537 | -25.20% | [-83.88%, 34.33%] | -13.19% |
| F1 | H_ALL_PTS_OVER | FULL|ALL | 6492 | 161 | 0.484 | 0.534 | -12.77% | [-14.49%, -10.99%] | -12.77% |
| F1 | H_ALL_PTS_OVER | FULL|EDGE0 | 111 | 63 | 0.495 | 0.539 | -11.30% | [-27.66%, 4.34%] | -12.77% |
| F1 | H_ALL_PTS_OVER | FULL|EDGE2 | 11 | 10 | 0.455 | 0.531 | -17.56% | [-69.87%, 44.72%] | -14.12% |
| F1 | H_ASK35_70 | BASE|ALL | 6492 | 161 | 0.484 | 0.534 | -12.77% | [-14.60%, -10.86%] | -12.77% |
| F1 | H_ASK35_70 | BASE|EDGE0 | 63 | 46 | 0.508 | 0.540 | -9.25% | [-25.74%, 7.30%] | -12.90% |
| F1 | H_ASK35_70 | C_INTERACTION|ALL | 6492 | 161 | 0.484 | 0.534 | -12.77% | [-14.63%, -10.95%] | -12.77% |
| F1 | H_ASK35_70 | C_INTERACTION|EDGE0 | 102 | 64 | 0.529 | 0.538 | -5.14% | [-21.27%, 10.69%] | -13.02% |
| F1 | H_ASK35_70 | C_INTERACTION|EDGE2 | 11 | 10 | 0.364 | 0.535 | -34.51% | [-84.01%, 25.31%] | -13.61% |
| F1 | H_ASK35_70 | FULL|ALL | 6492 | 161 | 0.484 | 0.534 | -12.77% | [-14.62%, -11.03%] | -12.77% |
| F1 | H_ASK35_70 | FULL|EDGE0 | 106 | 63 | 0.519 | 0.539 | -7.24% | [-22.48%, 9.97%] | -12.79% |
| F1 | H_ASK35_70 | FULL|EDGE2 | 11 | 10 | 0.455 | 0.531 | -17.56% | [-71.64%, 44.97%] | -14.12% |
| F1 | H_STARTER_OVER | BASE|ALL | 4150 | 161 | 0.491 | 0.534 | -11.38% | [-13.71%, -8.84%] | -11.38% |
| F1 | H_STARTER_OVER | BASE|EDGE0 | 143 | 83 | 0.566 | 0.539 | 1.34% | [-13.80%, 16.97%] | -11.55% |
| F1 | H_STARTER_OVER | BASE|EDGE2 | 32 | 26 | 0.750 | 0.542 | 33.48% | [5.32%, 58.20%] | -11.59% |
| F1 | H_STARTER_OVER | C_INTERACTION|ALL | 4150 | 161 | 0.491 | 0.534 | -11.38% | [-13.96%, -9.00%] | -11.38% |
| F1 | H_STARTER_OVER | C_INTERACTION|EDGE0 | 140 | 81 | 0.557 | 0.537 | 0.01% | [-14.73%, 14.04%] | -11.59% |
| F1 | H_STARTER_OVER | C_INTERACTION|EDGE2 | 33 | 25 | 0.697 | 0.537 | 25.02% | [-2.94%, 50.66%] | -11.69% |
| F1 | H_STARTER_OVER | FULL|ALL | 4150 | 161 | 0.491 | 0.534 | -11.38% | [-13.78%, -8.61%] | -11.38% |
| F1 | H_STARTER_OVER | FULL|EDGE0 | 169 | 89 | 0.580 | 0.539 | 3.81% | [-8.46%, 17.09%] | -11.89% |
| F1 | H_STARTER_OVER | FULL|EDGE2 | 45 | 36 | 0.667 | 0.538 | 19.43% | [-5.32%, 42.00%] | -12.09% |
| F1 | H_HIGH_INTERACTION | BASE|ALL | 2632 | 161 | 0.481 | 0.535 | -13.39% | [-16.44%, -10.29%] | -13.39% |
| F1 | H_HIGH_INTERACTION | BASE|EDGE0 | 248 | 98 | 0.440 | 0.539 | -21.43% | [-32.46%, -10.99%] | -12.36% |
| F1 | H_HIGH_INTERACTION | BASE|EDGE2 | 106 | 64 | 0.472 | 0.536 | -15.20% | [-32.58%, 3.90%] | -13.31% |
| F1 | H_HIGH_INTERACTION | C_INTERACTION|ALL | 2632 | 161 | 0.481 | 0.535 | -13.39% | [-16.25%, -10.42%] | -13.39% |
| F1 | H_HIGH_INTERACTION | C_INTERACTION|EDGE0 | 308 | 106 | 0.471 | 0.538 | -15.56% | [-24.59%, -6.63%] | -12.98% |
| F1 | H_HIGH_INTERACTION | C_INTERACTION|EDGE2 | 128 | 68 | 0.445 | 0.537 | -20.11% | [-35.20%, -3.78%] | -13.03% |
| F1 | H_HIGH_INTERACTION | FULL|ALL | 2632 | 161 | 0.481 | 0.535 | -13.39% | [-16.47%, -10.45%] | -13.39% |
| F1 | H_HIGH_INTERACTION | FULL|EDGE0 | 400 | 117 | 0.468 | 0.536 | -15.94% | [-23.58%, -7.83%] | -12.87% |
| F1 | H_HIGH_INTERACTION | FULL|EDGE2 | 201 | 92 | 0.478 | 0.535 | -13.98% | [-27.35%, -1.46%] | -13.37% |
| F2 | H_ALL_PTS_OVER | BASE|ALL | 6274 | 159 | 0.489 | 0.533 | -11.57% | [-13.61%, -9.60%] | -11.57% |
| F2 | H_ALL_PTS_OVER | C_INTERACTION|ALL | 6274 | 159 | 0.489 | 0.533 | -11.57% | [-13.58%, -9.51%] | -11.57% |
| F2 | H_ALL_PTS_OVER | FULL|ALL | 6274 | 159 | 0.489 | 0.533 | -11.57% | [-13.64%, -9.49%] | -11.57% |
| F2 | H_ASK35_70 | BASE|ALL | 6266 | 159 | 0.489 | 0.533 | -11.64% | [-13.65%, -9.58%] | -11.64% |
| F2 | H_ASK35_70 | C_INTERACTION|ALL | 6266 | 159 | 0.489 | 0.533 | -11.64% | [-13.61%, -9.68%] | -11.64% |
| F2 | H_ASK35_70 | FULL|ALL | 6266 | 159 | 0.489 | 0.533 | -11.64% | [-13.64%, -9.52%] | -11.64% |
| F2 | H_STARTER_OVER | BASE|ALL | 3965 | 159 | 0.494 | 0.533 | -10.71% | [-13.52%, -7.84%] | -10.71% |
| F2 | H_STARTER_OVER | C_INTERACTION|ALL | 3965 | 159 | 0.494 | 0.533 | -10.71% | [-13.43%, -7.84%] | -10.71% |
| F2 | H_STARTER_OVER | FULL|ALL | 3965 | 159 | 0.494 | 0.533 | -10.71% | [-13.43%, -7.96%] | -10.71% |
| F2 | H_STARTER_OVER | FULL|EDGE0 | 21 | 20 | 0.476 | 0.532 | -13.77% | [-53.12%, 28.10%] | -10.08% |
| F2 | H_HIGH_INTERACTION | BASE|ALL | 1848 | 158 | 0.483 | 0.533 | -12.62% | [-16.58%, -8.78%] | -12.62% |
| F2 | H_HIGH_INTERACTION | C_INTERACTION|ALL | 1848 | 158 | 0.483 | 0.533 | -12.62% | [-16.46%, -8.78%] | -12.62% |
| F2 | H_HIGH_INTERACTION | C_INTERACTION|EDGE0 | 12 | 9 | 0.250 | 0.538 | -55.16% | [-100.00%, -8.32%] | -11.84% |
| F2 | H_HIGH_INTERACTION | FULL|ALL | 1848 | 158 | 0.483 | 0.533 | -12.62% | [-16.65%, -8.83%] | -12.62% |
| F2 | H_HIGH_INTERACTION | FULL|EDGE0 | 54 | 40 | 0.389 | 0.535 | -29.93% | [-52.23%, -4.81%] | -11.87% |
| F2 | H_HIGH_INTERACTION | FULL|EDGE2 | 29 | 22 | 0.379 | 0.533 | -31.44% | [-61.02%, 1.22%] | -11.97% |

## F3 Dec-2026 OOS vs Kalshi Mid and B1_market_close (real asks, expanding ET-date walk-forward)
| cell | model | n_test | dates | dBrier_vs_mid | dLL_vs_mid | CI_date_dLL | p_cons | B1close_n | dBrier_vs_B1 | dLL_vs_B1 |
|---|---|---|---|---|---|---|---|---|---|---|
| F3_ALL_PTS_OVER | BASE | 1226 | 12 | 0.00226 | 0.00579 | [0.00106, 0.01257] | 0.9945 | 269 | 0.00297 | 0.00676 |
| F3_ALL_PTS_OVER | C_INTERACTION | 1226 | 12 | 0.00274 | 0.00701 | [0.00226, 0.01388] | 0.9995 | 269 | 0.00344 | 0.00791 |
| F3_ALL_PTS_OVER | FULL | 1226 | 12 | 0.00325 | 0.00897 | [0.00288, 0.01828] | 1.0000 | 269 | 0.00532 | 0.01265 |
| F3_ASK35_70 | BASE | 222 | 11 | 0.01036 | 0.02513 | [0.00632, 0.05573] | 0.9970 | 137 | 0.00746 | 0.01911 |
| F3_ASK35_70 | C_INTERACTION | 222 | 11 | 0.01244 | 0.02980 | [0.00931, 0.05829] | 0.9985 | 137 | 0.00980 | 0.02438 |
| F3_ASK35_70 | FULL | 222 | 11 | 0.01695 | 0.04159 | [0.01289, 0.08153] | 0.9995 | 137 | 0.01335 | 0.03327 |
| F3_STARTER_OVER | BASE | 135 | 11 | 0.02070 | 0.05580 | [-0.00412, 0.10894] | 0.9745 | 89 | 0.02302 | 0.06051 |
| F3_STARTER_OVER | C_INTERACTION | 135 | 11 | 0.02276 | 0.06109 | [0.00010, 0.11497] | 0.9825 | 89 | 0.02389 | 0.06318 |
| F3_STARTER_OVER | FULL | 135 | 11 | 0.03028 | 0.08225 | [0.01999, 0.14446] | 0.9985 | 89 | 0.02972 | 0.07924 |

## F3 Dec-2026 Incremental Candidate vs BASE (test window, real Kalshi mid)
| cell | candidate | dLL_vs_BASE | dBrier_vs_BASE | CI_date_dLL | p_cons |
|---|---|---|---|---|---|
| F3_ALL_PTS_OVER | C_P_FTA_FGA | 0.00045 | 0.00025 | [-0.00112, 0.00185] | 0.7251 |
| F3_ALL_PTS_OVER | C_OPP_PF100 | 0.00017 | 0.00008 | [-0.00092, 0.00095] | 0.6657 |
| F3_ALL_PTS_OVER | C_INTERACTION | 0.00122 | 0.00049 | [-0.00140, 0.00400] | 0.8311 |
| F3_ALL_PTS_OVER | C_INTERACTION_RAW | 0.00065 | 0.00031 | [-0.00061, 0.00202] | 0.8221 |
| F3_ALL_PTS_OVER | C_FTA36 | 0.00143 | 0.00055 | [-0.00006, 0.00359] | 0.9970 |
| F3_ALL_PTS_OVER | C_FTA36_X_OPP_PF | 0.00164 | 0.00060 | [-0.00049, 0.00479] | 0.9915 |
| F3_ALL_PTS_OVER | C_FTA_DRAW_X_OPP_PF | 0.00128 | 0.00046 | [-0.00014, 0.00308] | 0.9990 |
| F3_ALL_PTS_OVER | C_FGA_VOL_X_OPP_PF | -0.00067 | -0.00042 | [-0.00223, 0.00116] | 0.2954 |
| F3_ASK35_70 | C_P_FTA_FGA | 0.00255 | 0.00105 | [-0.00110, 0.00613] | 0.9100 |
| F3_ASK35_70 | C_OPP_PF100 | 0.00266 | 0.00127 | [-0.00474, 0.01146] | 0.7976 |
| F3_ASK35_70 | C_INTERACTION | 0.00467 | 0.00208 | [-0.00045, 0.01078] | 0.9810 |
| F3_ASK35_70 | C_INTERACTION_RAW | 0.00356 | 0.00140 | [-0.00128, 0.00899] | 0.9200 |
| F3_ASK35_70 | C_FTA36 | 0.00348 | 0.00140 | [-0.00049, 0.00847] | 0.9555 |
| F3_ASK35_70 | C_FTA36_X_OPP_PF | 0.00493 | 0.00196 | [-0.00090, 0.01202] | 0.9585 |
| F3_ASK35_70 | C_FTA_DRAW_X_OPP_PF | 0.00422 | 0.00161 | [-0.00014, 0.00961] | 0.9710 |
| F3_ASK35_70 | C_FGA_VOL_X_OPP_PF | 0.00320 | 0.00122 | [-0.00141, 0.00959] | 0.9140 |
| F3_STARTER_OVER | C_P_FTA_FGA | 0.00130 | 0.00060 | [-0.00287, 0.00747] | 0.6902 |
| F3_STARTER_OVER | C_OPP_PF100 | 0.01028 | 0.00374 | [-0.00533, 0.02954] | 0.9695 |
| F3_STARTER_OVER | C_INTERACTION | 0.00529 | 0.00206 | [0.00173, 0.01097] | 1.0000 |
| F3_STARTER_OVER | C_INTERACTION_RAW | 0.00218 | 0.00078 | [-0.00168, 0.00741] | 0.8431 |
| F3_STARTER_OVER | C_FTA36 | 0.00242 | 0.00107 | [-0.00053, 0.00581] | 0.9390 |
| F3_STARTER_OVER | C_FTA36_X_OPP_PF | 0.00394 | 0.00160 | [0.00053, 0.00773] | 0.9875 |
| F3_STARTER_OVER | C_FTA_DRAW_X_OPP_PF | 0.00443 | 0.00170 | [0.00004, 0.00950] | 0.9765 |
| F3_STARTER_OVER | C_FGA_VOL_X_OPP_PF | 0.00588 | 0.00218 | [0.00028, 0.01228] | 0.9820 |

## F3 Dec-2026 Real Kalshi Asks ROI (exact taker fee, DNP/MR-80/spread<=0.05, placebo price-matched)
| cell | model+arm | n | dates | games | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | placebo_ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| F3_ALL_PTS_OVER | BASE|ALL | 1226 | 12 | 96 | 0.422 | 0.442 | -8.58% | [-12.70%, -4.37%] | [-12.26%, -5.00%] | -8.58% |
| F3_ALL_PTS_OVER | BASE|EDGE0 | 356 | 11 | 58 | 0.463 | 0.496 | -10.04% | [-18.66%, -1.62%] | [-19.80%, -2.85%] | -7.19% |
| F3_ALL_PTS_OVER | BASE|EDGE2 | 182 | 10 | 40 | 0.456 | 0.492 | -10.79% | [-23.62%, 1.51%] | [-20.13%, -5.18%] | -8.86% |
| F3_ALL_PTS_OVER | C_INTERACTION|ALL | 1226 | 12 | 96 | 0.422 | 0.442 | -8.58% | [-12.99%, -4.42%] | [-12.15%, -4.75%] | -8.58% |
| F3_ALL_PTS_OVER | C_INTERACTION|EDGE0 | 364 | 11 | 70 | 0.451 | 0.477 | -9.14% | [-17.66%, -1.11%] | [-15.40%, -4.44%] | -7.37% |
| F3_ALL_PTS_OVER | C_INTERACTION|EDGE2 | 210 | 11 | 44 | 0.452 | 0.477 | -8.88% | [-22.33%, 4.11%] | [-19.33%, -4.53%] | -8.90% |
| F3_ALL_PTS_OVER | FULL|ALL | 1226 | 12 | 96 | 0.422 | 0.442 | -8.58% | [-12.77%, -4.48%] | [-12.36%, -4.95%] | -8.58% |
| F3_ALL_PTS_OVER | FULL|EDGE0 | 418 | 12 | 84 | 0.502 | 0.529 | -8.38% | [-16.29%, -0.76%] | [-14.13%, -4.17%] | -6.44% |
| F3_ALL_PTS_OVER | FULL|EDGE2 | 260 | 12 | 63 | 0.523 | 0.541 | -6.57% | [-17.30%, 3.85%] | [-16.68%, 3.36%] | -7.48% |
| F3_ASK35_70 | BASE|ALL | 222 | 11 | 79 | 0.441 | 0.485 | -12.58% | [-26.13%, 1.65%] | [-30.27%, 3.04%] | -12.58% |
| F3_ASK35_70 | BASE|EDGE0 | 64 | 9 | 34 | 0.422 | 0.496 | -18.18% | [-47.92%, 13.47%] | [-42.71%, 0.28%] | -10.97% |
| F3_ASK35_70 | BASE|EDGE2 | 50 | 7 | 27 | 0.400 | 0.481 | -20.13% | [-59.98%, 16.55%] | [-48.19%, -1.51%] | -10.59% |
| F3_ASK35_70 | C_INTERACTION|ALL | 222 | 11 | 79 | 0.441 | 0.485 | -12.58% | [-26.87%, 1.33%] | [-28.57%, 2.61%] | -12.58% |
| F3_ASK35_70 | C_INTERACTION|EDGE0 | 65 | 10 | 35 | 0.431 | 0.491 | -15.76% | [-48.70%, 14.64%] | [-43.72%, 6.25%] | -13.22% |
| F3_ASK35_70 | C_INTERACTION|EDGE2 | 55 | 9 | 29 | 0.382 | 0.485 | -24.46% | [-60.65%, 10.42%] | [-53.27%, -3.87%] | -12.05% |
| F3_ASK35_70 | FULL|ALL | 222 | 11 | 79 | 0.441 | 0.485 | -12.58% | [-26.39%, 1.95%] | [-28.37%, 3.09%] | -12.58% |
| F3_ASK35_70 | FULL|EDGE0 | 83 | 10 | 43 | 0.386 | 0.493 | -24.83% | [-50.10%, 0.63%] | [-52.06%, -5.04%] | -2.59% |
| F3_ASK35_70 | FULL|EDGE2 | 57 | 10 | 30 | 0.351 | 0.479 | -29.70% | [-63.05%, 4.20%] | [-64.54%, -8.60%] | -7.90% |
| F3_STARTER_OVER | BASE|ALL | 135 | 11 | 70 | 0.430 | 0.473 | -12.94% | [-28.52%, 2.24%] | [-27.47%, 4.61%] | -12.94% |
| F3_STARTER_OVER | BASE|EDGE0 | 58 | 11 | 43 | 0.466 | 0.518 | -13.46% | [-36.25%, 9.07%] | [-31.27%, 12.83%] | -18.43% |
| F3_STARTER_OVER | BASE|EDGE2 | 43 | 10 | 32 | 0.488 | 0.536 | -12.21% | [-36.97%, 13.10%] | [-33.06%, 23.04%] | -24.86% |
| F3_STARTER_OVER | C_INTERACTION|ALL | 135 | 11 | 70 | 0.430 | 0.473 | -12.94% | [-28.36%, 3.19%] | [-27.87%, 3.19%] | -12.94% |
| F3_STARTER_OVER | C_INTERACTION|EDGE0 | 58 | 11 | 42 | 0.466 | 0.522 | -14.04% | [-36.06%, 9.56%] | [-30.68%, 13.23%] | -22.48% |
| F3_STARTER_OVER | C_INTERACTION|EDGE2 | 43 | 10 | 30 | 0.442 | 0.533 | -20.10% | [-45.54%, 4.17%] | [-38.56%, 15.23%] | -15.40% |
| F3_STARTER_OVER | FULL|ALL | 135 | 11 | 70 | 0.430 | 0.473 | -12.94% | [-29.35%, 2.57%] | [-28.24%, 2.83%] | -12.94% |
| F3_STARTER_OVER | FULL|EDGE0 | 53 | 10 | 39 | 0.472 | 0.523 | -13.16% | [-38.13%, 10.09%] | [-29.79%, 12.47%] | -18.72% |
| F3_STARTER_OVER | FULL|EDGE2 | 48 | 10 | 35 | 0.438 | 0.518 | -18.70% | [-44.54%, 7.49%] | [-36.60%, 8.93%] | -8.63% |

## Feature Discovery (candidate definitions and WF OOS incremental log-loss)
| Candidate | Definition | F1 dLL vs BASE | F2 dLL vs BASE | F3 dLL vs BASE |
|---|---|---:|---:|---:|
| C_P_FTA_FGA | player prior-10 mean (sum FTA + 30*0.27)/(sum FGA + 30) EB FTA/FGA | 0.00009 | 0.00013 | 0.00255 |
| C_OPP_PF100 | opponent team prior-10 mean PF per 100 possessions | 0.00001 | 0.00001 | 0.00266 |
| C_INTERACTION | primary centered interaction (p_fta_fga-0.27)*(opp_pf100-22) | 0.00024 | 0.00004 | 0.00467 |
| C_INTERACTION_RAW | raw product p_fta_fga*opp_pf100 | 0.00007 | 0.00015 | 0.00356 |
| C_FTA36 | player prior-10 mean FTA per 36 minutes | 0.00011 | -0.00002 | 0.00348 |
| C_FTA36_X_OPP_PF | prior_fta36 * opp_pf100 | 0.00007 | -0.00000 | 0.00493 |
| C_FTA_DRAW_X_OPP_PF | prior-10 mean FTA per game * opp_pf100 | 0.00003 | 0.00004 | 0.00422 |
| C_FGA_VOL_X_OPP_PF | prior-10 mean FGA per game * opp_pf100 | 0.00015 | -0.00002 | 0.00320 |

Pre-registered interaction threshold (F1-train q60) = 0.1423.

## Multiplicity, Primary Cell & Gates
- Ledger: 491 formal tests across families {'hist_score_vs_mid': 160, 'hist_increment_vs_base': 128, 'f3_score_vs_mid': 60, 'hist_roi': 50, 'f3_increment_vs_base': 48, 'f3_roi': 27, 'f3_score_vs_b1_close': 18}; BH q<=0.05: 0 (beneficial 0); Holm<=0.05: 0 (beneficial 0); min BH q=1.0000; min Holm q=1.0000.
- Primary F3 cell/model/arm: F3_ASK35_70 / C_INTERACTION / ALL: n=222 over 11 ET dates and 79 games; hit=0.441; mean_ask=0.485; ROI_post_fee=-12.58%; CI_gid=[-26.87%, 1.33%]; CI_date=[-28.57%, 2.61%]; placebo_ROI=-12.58%.
- Primary vs mid: dBrier=0.01244, dLogLoss=0.02980 (CI_date [0.00931, 0.05829]); vs B1_market_close (n=137): dBrier=0.00980, dLogLoss=0.02438 (CI_date [0.00869, 0.04469]).
- Primary interaction incremental vs BASE: dLogLoss=0.00467 (CI_date [-0.00045, 0.01078], p_cons=0.9810).
- Gate checklist: `{"full_f3_coverage_15dates_23klegs": true, "coverage_gate": true, "hist_f1_f2_ran": true, "primary_cell": "F3_ASK35_70", "primary_model": "C_INTERACTION", "primary_f3_roi_positive": false, "primary_f3_ci_gid_lower_gt0": false, "primary_f3_ci_date_lower_gt0": false, "primary_f3_n_ge_50": true, "primary_f3_dates_ge_15": false, "f3_test_dates_all": 12, "f3_test_dates_ask35_70": 11, "primary_bh_q_le_005": false, "primary_holm_le_005": false, "beats_mid_brier": false, "beats_mid_logloss": false, "beats_mid_logloss_ci": false, "beats_b1_close_brier": false, "beats_b1_close_logloss": false, "beats_b1_close_logloss_ci": false, "primary_increment_vs_base_dll": 0.004671185903106345, "f3_insufficient_cells": ["F3_HIGH_INTERACTION"], "deploy_cells": [], "EDGE": false, "DEPLOYABLE_FIX": false, "verdict": "NO EDGE"}`

## Why It Missed & Next Branches
- Why NO EDGE: the interaction adds no OOS log-loss gain over BASE in F1/F2/F3 (point estimates positive/worse), the model is worse than the market mid and, where matched, B1_market_close; F3 real-ask ROI is -12.58% with date-clustered CI including zero, n=222 over only 11 ET dates (<15), and no test survives BH/Holm (BH q<=0.05 count=0).
- Next branch 1: forward-log pregame player prop snapshots over >=15 settled ET dates with full starter/rotation/injury state to test interaction conditional on projected minutes and role.
- Next branch 2: ref-crew/opponent foul-rate state conditional on game-script (close-game second-half) with in-play or alternating-line props rather than pregame main-line PTS overs.

## Frozen Evaluator / Blind Recompute
- Independent run on primary F3 predictions (p_market=real ask): frozen_evaluator variant=FBQ915_PTS_OVER_35_70_INTERACTION_F3_OOS, preds_rows=222, metrics={"n": 222, "hit_rate": 0.44144144144144143, "brier": 0.25672538328355815, "log_loss": 0.7115737457533114, "brier_model": 0.25672538328355815, "brier_market": 0.24476396396396397, "brier_skill_vs_market": -0.04886920086551316, "ece_10bin": 0.10034993901034903, "roi_pre_fee": -0.0897269180754226, "roi_post_fee": -0.1257805530776093, "p_value_roi_post_fee_le0": 0.9585207396301849}; blind_recompute={"result": "REPRO_OK_NO_EDGE", "tol": 0.01, "n_recomputed": 222, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-12 .. 2026-12-27)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 222, "claimed": 222.0, "units": "count", "recomputed": 222, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.44144144144144143, "claimed": 0.44144144144144143, "units": "fraction", "recomputed": 0.44144144144144143, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.25672538328355815, "claimed": 0.25672538328355815, "units": "fraction", "recomputed": 0.25672538328355815, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_market", "metric": "brier_market", "claimed_raw": 0.24476396396396397, "claimed": 0.24476396396396397, "units": "fraction", "recomputed": 0.24476396396396397, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.7115737457533114, "claimed": 0.7115737457533114, "units": "fraction", "recomputed": 0.7115737457533114, "diff": 0.0, "status": "MATCH"}], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_wf_oos)"]}; temp prediction files deleted.

## Artifacts & Hygiene
- Artifacts: `fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.py`, `fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.json`, `fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.md`; OOS predictions CSV kept=False (verdict not EDGE/DEPLOYABLE FIX); temp frozen/blind prediction files deleted; work dir deleted; no SQLite opened, no bets/APIs/secrets, no tracked report overwritten, no git commit/push.
