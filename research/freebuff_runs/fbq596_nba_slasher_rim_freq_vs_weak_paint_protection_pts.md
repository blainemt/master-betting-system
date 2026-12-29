# FBQ-596: NBA Shot-Diet Geometry: High-Rim-Frequency Slashers vs Bottom-Quartile Paint-Protection Defenses -> PTS & FTA YES (35-70c)

- Study: `FBQ596` | generated: 2026-12-25T22:45:43Z | seed: 5962026 | B=2000 gid/ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 162 | BH q<=0.05: 0 | Holm<=0.05: 0 | coverage gate=True

## Strongest Counterargument
The market closing line already prices player scoring volume and opponent defense. The rim-diet interaction is a coarse box-score proxy (2PT makes + FT points share; box scores lack shot location for 2023-25), and the opponent paint FG% allowed is a noisy 15-game rolling estimate that the book consensus has already absorbed. Any residual signal must survive fees, spread, game/date clustered bootstrap and BH/Holm multiplicity across all formal cells; if it does not, the hypothesis is priced in.

## Data, Structural Gaps & Guardrails
- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main only): rows=73,146 (raw 73,943, Nov 28-29 excluded 797), seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1,284, date range=['2023-10-24', '2026-04-12'].
- Banned synthetic rows: `translated_main_fair` NBA rows available=631,421; **used=0**. Real-vig `consensus_main` rows available=147,886.
- **Structural gap 1 (FTA market):** local NBA player-prop markets exist only for pts/reb/ast/tpm (fs_nba_base stat counts pts/reb/ast/tpm; quote_time_log NBA series={'KXNBAGAME': 18384, 'KXNBAAST': 194822, 'KXNBAREB': 248964, 'KXNBASPREAD': 214764, 'KXNBAPTS': 228086, 'KXNBA3PT': 257782, 'KXNBATOTAL': 188790}). FTA rows in quote_time_log=0, FTA rows in results.jsonl=0. **FTA YES cannot be priced or scored locally**; FTA rate (fta/fga, ftm-based FT points share) is a causal rim-diet feature and the scoreable PTS YES + all-market YES cells are evaluated.
- **Structural gap 2 (historical Kalshi mid):** quote_time_log NBA starts 2026-12-03, so no Kalshi mid exists for 2023-26 NBA props. F1/F2 use B1_market_close (real-vig consensus nv_over); F3 uses real Kalshi mid + real Kalshi asks. The strict 'beat BOTH B1 and Kalshi mid on F1/F2' gate is unverifiable historically and is reported honestly.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=506, quote rows=2,987,636, unique legs=65,573, quote ET dates=24; results finalized binary=30,425; settled NBA Dec tickers=13,539, settled ET dates=17; paired entry tickers=13,400; matched box rows=13,398, DNP excluded=0, unmatched box=2; featured rows=13,398, tickers=13,398, main-line rows=5,062, ET dates=16 (2026-12-03..2026-12-23), games=104, rim-feature match=1.000, weak-paint match=1.000.
- ET slate-date audit: quote ET date vs box ET date mismatches=0; no UTC[:10] slicing on box/quote timestamps.
- Box/PBP coverage: historical box rows (player_features 2023-24..2025-26)=79,105; 2026-27 box games=453 over ET dates 62 (2026-10-20..2026-12-23); PBP shot-type validation games: 2025-26=1237, 2026-27=342.
- **Causal feature definitions:** slasher = prior 15-game rim-plus-FT points share (2*(fgm-tpm)+ftm)/pts >= 0.4; weak paint protector = prior 15-game opponent paint FG% allowed (owm non-3PT FGM/FGA) in the worst (top) league quartile on that date; all features strictly use games with date < target game date. No current-game information is used.

## Mechanism: Box Rim Proxy vs PBP Shot-Type + Quadrant Scoring
| season | players(>=50 att) | PBP rim share | box rim FGA share | box rim+FT pts share | r(rimFGA) | r(rim+FT) |
|---|---|---|---|---|---|---|
| 2025-26 | 452 | 0.341 | 0.571 | 0.631 | 0.814 | 0.816 |
| 2026-27 | 325 | 0.319 | 0.554 | 0.619 | 0.789 | 0.764 |

Historical pts YES 35-70c quadrants (slasher x weak paint defense):
| quadrant | n | games | over rate | mean B1 | mean(actual-line) | mean ask | ROI post-fee |
|---|---|---|---|---|---|---|---|
| slasher0_weak0 | 1449 | 762 | 0.484 | 0.500 | 0.41 | 0.534 | -12.60% |
| slasher0_weak1 | 516 | 361 | 0.494 | 0.501 | 0.61 | 0.535 | -11.01% |
| slasher1_weak0 | 12310 | 1180 | 0.484 | 0.500 | 0.21 | 0.534 | -12.54% |
| slasher1_weak1 | 4851 | 619 | 0.487 | 0.501 | 0.25 | 0.535 | -12.15% |
- Slasher x weak-paint vs other rows: act_minus_line: n_high=4851, n_low=14275, delta=-0.0031, CI_gid=[-0.1733, 0.1533], p_cons=0.5362; y: n_high=4851, n_low=14275, delta=0.0028, CI_gid=[-0.0108, 0.0171], p_cons=0.3383

## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered gid+ET-date B=2000)
| fold | cell | model | n_test | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|
| F1 | SLASH_WEAK_PTS_YES | M_BASE | 1673 | 0.00205 | 0.00418 | [0.0003, 0.0078] | [0.0006, 0.0079] | 0.9900 |
| F1 | SLASH_WEAK_PTS_YES | M_RIM | 1673 | 0.00286 | 0.00581 | [0.0013, 0.0106] | [0.0016, 0.0101] | 0.9995 |
| F1 | SLASH_WEAK_PTS_YES | M_DEF | 1673 | 0.00466 | 0.00950 | [0.0044, 0.0146] | [0.0045, 0.0144] | 1.0000 |
| F1 | SLASH_WEAK_PTS_YES | M_INTER | 1673 | 0.00547 | 0.01123 | [0.0053, 0.0170] | [0.0055, 0.0171] | 1.0000 |
| F1 | SLASH_WEAK_PTS_YES | M_CREATIVE | 1673 | 0.00582 | 0.01202 | [0.0050, 0.0190] | [0.0053, 0.0184] | 0.9995 |
| F1 | SLASH_WEAK_ALL_YES | M_BASE | 6314 | 0.00059 | 0.00122 | [-0.0004, 0.0028] | [-0.0005, 0.0031] | 0.9270 |
| F1 | SLASH_WEAK_ALL_YES | M_RIM | 6314 | 0.00047 | 0.00100 | [-0.0011, 0.0030] | [-0.0013, 0.0032] | 0.8181 |
| F1 | SLASH_WEAK_ALL_YES | M_DEF | 6314 | 0.00110 | 0.00230 | [-0.0000, 0.0047] | [-0.0001, 0.0047] | 0.9745 |
| F1 | SLASH_WEAK_ALL_YES | M_INTER | 6314 | 0.00094 | 0.00202 | [-0.0007, 0.0048] | [-0.0006, 0.0049] | 0.9305 |
| F1 | SLASH_WEAK_ALL_YES | M_CREATIVE | 6314 | 0.00125 | 0.00269 | [-0.0001, 0.0056] | [-0.0002, 0.0055] | 0.9720 |
| F1 | SLASH_ALL_PTS_YES | M_BASE | 5844 | 0.00053 | 0.00106 | [-0.0001, 0.0023] | [-0.0000, 0.0021] | 0.9735 |
| F1 | SLASH_ALL_PTS_YES | M_RIM | 5844 | 0.00078 | 0.00157 | [0.0001, 0.0030] | [0.0002, 0.0029] | 0.9855 |
| F1 | SLASH_ALL_PTS_YES | M_DEF | 5844 | 0.00158 | 0.00317 | [0.0017, 0.0046] | [0.0017, 0.0046] | 1.0000 |
| F1 | SLASH_ALL_PTS_YES | M_INTER | 5844 | 0.00190 | 0.00383 | [0.0021, 0.0056] | [0.0021, 0.0054] | 1.0000 |
| F1 | SLASH_ALL_PTS_YES | M_CREATIVE | 5844 | 0.00269 | 0.00544 | [0.0034, 0.0075] | [0.0033, 0.0075] | 1.0000 |
| F1 | WEAK_ALL_PTS_YES | M_BASE | 1849 | 0.00229 | 0.00464 | [0.0006, 0.0087] | [0.0009, 0.0086] | 0.9915 |
| F1 | WEAK_ALL_PTS_YES | M_RIM | 1849 | 0.00285 | 0.00577 | [0.0017, 0.0099] | [0.0020, 0.0099] | 0.9995 |
| F1 | WEAK_ALL_PTS_YES | M_DEF | 1849 | 0.00419 | 0.00855 | [0.0034, 0.0136] | [0.0039, 0.0138] | 0.9995 |
| F1 | WEAK_ALL_PTS_YES | M_INTER | 1849 | 0.00468 | 0.00959 | [0.0043, 0.0152] | [0.0043, 0.0153] | 1.0000 |
| F1 | WEAK_ALL_PTS_YES | M_CREATIVE | 1849 | 0.00508 | 0.01043 | [0.0042, 0.0170] | [0.0044, 0.0168] | 1.0000 |
| F2 | SLASH_WEAK_PTS_YES | M_BASE | 1385 | -0.00062 | -0.00125 | [-0.0037, 0.0012] | [-0.0037, 0.0012] | 0.1654 |
| F2 | SLASH_WEAK_PTS_YES | M_RIM | 1385 | -0.00016 | -0.00034 | [-0.0034, 0.0027] | [-0.0033, 0.0025] | 0.4238 |
| F2 | SLASH_WEAK_PTS_YES | M_DEF | 1385 | 0.00224 | 0.00449 | [0.0003, 0.0091] | [0.0001, 0.0090] | 0.9800 |
| F2 | SLASH_WEAK_PTS_YES | M_INTER | 1385 | 0.00316 | 0.00631 | [0.0012, 0.0114] | [0.0015, 0.0113] | 0.9950 |
| F2 | SLASH_WEAK_PTS_YES | M_CREATIVE | 1385 | 0.00353 | 0.00709 | [0.0007, 0.0134] | [0.0011, 0.0129] | 0.9865 |
| F2 | SLASH_WEAK_ALL_YES | M_BASE | 5135 | 0.00021 | 0.00045 | [-0.0008, 0.0019] | [-0.0009, 0.0019] | 0.7526 |
| F2 | SLASH_WEAK_ALL_YES | M_RIM | 5135 | 0.00052 | 0.00108 | [-0.0007, 0.0031] | [-0.0006, 0.0030] | 0.8771 |
| F2 | SLASH_WEAK_ALL_YES | M_DEF | 5135 | 0.00125 | 0.00255 | [0.0005, 0.0048] | [0.0005, 0.0045] | 0.9935 |
| F2 | SLASH_WEAK_ALL_YES | M_INTER | 5135 | 0.00169 | 0.00344 | [0.0009, 0.0061] | [0.0010, 0.0059] | 0.9985 |
| F2 | SLASH_WEAK_ALL_YES | M_CREATIVE | 5135 | 0.00197 | 0.00402 | [0.0012, 0.0070] | [0.0014, 0.0066] | 0.9995 |
| F2 | SLASH_ALL_PTS_YES | M_BASE | 5707 | 0.00038 | 0.00076 | [-0.0001, 0.0016] | [0.0000, 0.0015] | 0.9760 |
| F2 | SLASH_ALL_PTS_YES | M_RIM | 5707 | 0.00028 | 0.00056 | [-0.0005, 0.0016] | [-0.0005, 0.0017] | 0.8511 |
| F2 | SLASH_ALL_PTS_YES | M_DEF | 5707 | 0.00076 | 0.00153 | [0.0006, 0.0026] | [0.0006, 0.0025] | 0.9995 |
| F2 | SLASH_ALL_PTS_YES | M_INTER | 5707 | 0.00067 | 0.00134 | [0.0001, 0.0026] | [0.0002, 0.0025] | 0.9895 |
| F2 | SLASH_ALL_PTS_YES | M_CREATIVE | 5707 | 0.00079 | 0.00158 | [0.0004, 0.0028] | [0.0004, 0.0029] | 0.9945 |
| F2 | WEAK_ALL_PTS_YES | M_BASE | 1523 | -0.00022 | -0.00046 | [-0.0028, 0.0018] | [-0.0027, 0.0018] | 0.3623 |
| F2 | WEAK_ALL_PTS_YES | M_RIM | 1523 | -0.00004 | -0.00009 | [-0.0028, 0.0026] | [-0.0026, 0.0024] | 0.4683 |
| F2 | WEAK_ALL_PTS_YES | M_DEF | 1523 | 0.00351 | 0.00706 | [0.0024, 0.0119] | [0.0024, 0.0120] | 0.9985 |
| F2 | WEAK_ALL_PTS_YES | M_INTER | 1523 | 0.00460 | 0.00921 | [0.0038, 0.0143] | [0.0044, 0.0141] | 1.0000 |
| F2 | WEAK_ALL_PTS_YES | M_CREATIVE | 1523 | 0.00523 | 0.01053 | [0.0043, 0.0166] | [0.0049, 0.0168] | 1.0000 |

### t2735u creative candidate features (incremental over BASE+trigger, F1/F2)
| fold | cell | candidate | n | dBrier | dLogLoss | p_cons_LL |
|---|---|---|---|---|---|---|
| F2 | SLASH_WEAK_PTS_YES | p_ft_rate_accel | 1385 | -0.00090 | -0.00182 | 0.1049 |
| F2 | SLASH_WEAK_PTS_YES | p_rim_conv_x_d_paint_fg | 1385 | -0.00066 | -0.00134 | 0.1339 |
| F2 | SLASH_WEAK_PTS_YES | p_rim_share_accel | 1385 | -0.00063 | -0.00128 | 0.1739 |
| F2 | SLASH_WEAK_PTS_YES | p_home_x_slasher | 1385 | -0.00062 | -0.00125 | 0.1519 |
| F2 | SLASH_WEAK_PTS_YES | p_pace_x_slasher | 1385 | -0.00062 | -0.00125 | 0.1604 |
| F2 | SLASH_WEAK_PTS_YES | p_posg_C_x_weak | 1385 | -0.00061 | -0.00123 | 0.1569 |
| F2 | SLASH_WEAK_PTS_YES | p_rest_x_weak | 1385 | -0.00059 | -0.00120 | 0.1739 |
| F2 | SLASH_WEAK_PTS_YES | p_rim_att_x_d_rim_rate | 1385 | -0.00054 | -0.00109 | 0.2054 |
| F2 | SLASH_WEAK_PTS_YES | p_rim_pts_p36_x_weak | 1385 | -0.00051 | -0.00105 | 0.2254 |
| F2 | SLASH_WEAK_PTS_YES | p_rim_ft_share_sq | 1385 | -0.00051 | -0.00104 | 0.2404 |
| F2 | SLASH_WEAK_PTS_YES | p_posg_G_x_slasher | 1385 | -0.00047 | -0.00096 | 0.3033 |
| F2 | SLASH_WEAK_PTS_YES | p_rim_att_x_weak | 1385 | -0.00046 | -0.00093 | 0.2559 |
| F2 | SLASH_WEAK_PTS_YES | p_slasher_x_weak_x_rim_att | 1385 | -0.00046 | -0.00093 | 0.2484 |
| F2 | SLASH_WEAK_ALL_YES | p_ft_rate_accel | 5135 | 0.00005 | 0.00012 | 0.5617 |

### Historical ROI arms (real-vig consensus closing ask + exact ceil taker fee)
| fold | cell | arm | n | dates | hit | ROI | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|
| F2 | SLASH_WEAK_ALL_YES | M_INTER|ALL | 5135 | 113 | 0.492 | -10.25% | [-12.88%, -7.38%] | [-13.16%, -7.48%] |
| F2 | SLASH_WEAK_ALL_YES | M_CREATIVE|ALL | 5135 | 113 | 0.492 | -10.25% | [-12.98%, -7.47%] | [-13.05%, -7.35%] |
| F2 | SLASH_WEAK_ALL_YES | M_CREATIVE|EDGE02 | 53 | 18 | 0.491 | -10.50% | [-31.75%, 12.04%] | [-33.09%, 13.53%] |
| F2 | SLASH_ALL_PTS_YES | M_INTER|ALL | 5707 | 159 | 0.488 | -11.71% | [-13.86%, -9.48%] | [-13.93%, -9.55%] |
| F2 | SLASH_ALL_PTS_YES | M_CREATIVE|ALL | 5707 | 159 | 0.488 | -11.71% | [-13.84%, -9.68%] | [-13.98%, -9.45%] |
| F1 | WEAK_ALL_PTS_YES | M_INTER|EDGE02 | 359 | 93 | 0.490 | -11.87% | [-20.08%, -3.84%] | [-20.00%, -3.99%] |
| F1 | SLASH_WEAK_PTS_YES | M_CREATIVE|EDGE02 | 412 | 103 | 0.485 | -12.93% | [-20.96%, -4.90%] | [-21.53%, -5.09%] |
| F1 | SLASH_ALL_PTS_YES | M_INTER|ALL | 5844 | 161 | 0.482 | -13.11% | [-15.01%, -11.23%] | [-15.04%, -11.21%] |
| F1 | SLASH_ALL_PTS_YES | M_CREATIVE|ALL | 5844 | 161 | 0.482 | -13.11% | [-14.95%, -11.17%] | [-15.03%, -11.18%] |
| F1 | SLASH_WEAK_ALL_YES | M_INTER|ALL | 6314 | 125 | 0.476 | -13.29% | [-15.73%, -10.86%] | [-15.52%, -10.96%] |
| F1 | SLASH_WEAK_ALL_YES | M_CREATIVE|ALL | 6314 | 125 | 0.476 | -13.29% | [-15.63%, -10.81%] | [-15.56%, -11.01%] |
| F1 | WEAK_ALL_PTS_YES | M_INTER|ALL | 1849 | 125 | 0.478 | -13.99% | [-17.43%, -10.48%] | [-17.23%, -10.97%] |
| F1 | WEAK_ALL_PTS_YES | M_CREATIVE|ALL | 1849 | 125 | 0.478 | -13.99% | [-17.37%, -10.50%] | [-17.09%, -10.89%] |
| F1 | SLASH_WEAK_PTS_YES | M_INTER|ALL | 1673 | 125 | 0.476 | -14.18% | [-17.76%, -10.68%] | [-17.41%, -10.89%] |
| F1 | SLASH_WEAK_PTS_YES | M_CREATIVE|ALL | 1673 | 125 | 0.476 | -14.18% | [-17.60%, -10.66%] | [-17.44%, -10.99%] |
| F1 | SLASH_WEAK_PTS_YES | M_INTER|EDGE02 | 357 | 95 | 0.471 | -15.22% | [-24.73%, -6.45%] | [-23.73%, -6.90%] |

## F3 Dec-2026 Real Kalshi (YES 35-70c; Kalshi mid baseline + real ask taker ROI)
| cell | model | n | dates | hit | mean_ask | dBrier_vs_mid | dLL_vs_mid | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|---|---|
| SLASH_WEAK_PTS_YES | M_BASE | 78 | 13 | 0.513 | 0.473 | 0.01113 | 0.03480 | [-0.0644, 0.1379] | [-0.0775, 0.1454] | 0.7521 |
| SLASH_WEAK_PTS_YES | M_RIM | 78 | 13 | 0.513 | 0.473 | 0.01224 | 0.04068 | [-0.0614, 0.1477] | [-0.0720, 0.1510] | 0.7636 |
| SLASH_WEAK_PTS_YES | M_DEF | 78 | 13 | 0.513 | 0.473 | 0.02157 | 0.06394 | [-0.0609, 0.1893] | [-0.0700, 0.1942] | 0.8376 |
| SLASH_WEAK_PTS_YES | M_INTER | 78 | 13 | 0.513 | 0.473 | 0.02302 | 0.07263 | [-0.0654, 0.2010] | [-0.0754, 0.2099] | 0.8626 |
| SLASH_WEAK_PTS_YES | M_CREATIVE | 78 | 13 | 0.513 | 0.473 | 0.02082 | 0.07153 | [-0.0646, 0.2147] | [-0.0795, 0.2191] | 0.8516 |
| SLASH_WEAK_ALL_YES | M_BASE | 246 | 14 | 0.541 | 0.486 | -0.00664 | -0.01416 | [-0.0284, 0.0003] | [-0.0274, 0.0011] | 0.0320 |
| SLASH_WEAK_ALL_YES | M_RIM | 246 | 14 | 0.541 | 0.486 | -0.00477 | -0.01013 | [-0.0256, 0.0037] | [-0.0205, 0.0024] | 0.0815 |
| SLASH_WEAK_ALL_YES | M_DEF | 246 | 14 | 0.541 | 0.486 | -0.00794 | -0.01696 | [-0.0380, 0.0041] | [-0.0364, 0.0097] | 0.0920 |
| SLASH_WEAK_ALL_YES | M_INTER | 246 | 14 | 0.541 | 0.486 | -0.00619 | -0.01319 | [-0.0357, 0.0075] | [-0.0303, 0.0087] | 0.1089 |
| SLASH_WEAK_ALL_YES | M_CREATIVE | 246 | 14 | 0.541 | 0.486 | -0.00653 | -0.01398 | [-0.0377, 0.0101] | [-0.0332, 0.0087] | 0.1224 |
| SLASH_ALL_PTS_YES | M_BASE | 234 | 15 | 0.470 | 0.486 | 0.00475 | 0.00967 | [-0.0038, 0.0236] | [-0.0072, 0.0264] | 0.9195 |
| SLASH_ALL_PTS_YES | M_RIM | 234 | 15 | 0.470 | 0.486 | 0.00502 | 0.01023 | [-0.0030, 0.0239] | [-0.0063, 0.0270] | 0.9380 |
| SLASH_ALL_PTS_YES | M_DEF | 234 | 15 | 0.470 | 0.486 | 0.00380 | 0.00788 | [-0.0026, 0.0192] | [-0.0054, 0.0219] | 0.9245 |
| SLASH_ALL_PTS_YES | M_INTER | 234 | 15 | 0.470 | 0.486 | 0.00376 | 0.00778 | [-0.0018, 0.0182] | [-0.0051, 0.0207] | 0.9350 |
| SLASH_ALL_PTS_YES | M_CREATIVE | 234 | 15 | 0.470 | 0.486 | 0.00322 | 0.00666 | [-0.0023, 0.0160] | [-0.0052, 0.0185] | 0.9245 |
| WEAK_ALL_PTS_YES | M_BASE | 81 | 13 | 0.506 | 0.476 | -0.00074 | 0.00350 | [-0.0531, 0.0649] | [-0.0592, 0.0676] | 0.5392 |
| WEAK_ALL_PTS_YES | M_RIM | 81 | 13 | 0.506 | 0.476 | 0.00120 | 0.00928 | [-0.0559, 0.0765] | [-0.0614, 0.0801] | 0.6142 |
| WEAK_ALL_PTS_YES | M_DEF | 81 | 13 | 0.506 | 0.476 | 0.00552 | 0.02099 | [-0.0621, 0.1050] | [-0.0712, 0.1083] | 0.6797 |
| WEAK_ALL_PTS_YES | M_INTER | 81 | 13 | 0.506 | 0.476 | 0.01334 | 0.04500 | [-0.0483, 0.1494] | [-0.0613, 0.1552] | 0.8121 |
| WEAK_ALL_PTS_YES | M_CREATIVE | 81 | 13 | 0.506 | 0.476 | 0.01291 | 0.04790 | [-0.0576, 0.1595] | [-0.0712, 0.1713] | 0.7911 |

### F3 trigger / model-edge taker ROI arms (real Kalshi ask + exact ceil fee)
| cell | arm | n | dates | hit | ROI | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|
| SLASH_WEAK_PTS_YES | M_INTER|ALL | 78 | 13 | 0.513 | 4.11% | [-21.38%, 29.65%] | [-26.32%, 30.85%] |
| SLASH_WEAK_PTS_YES | M_INTER|EDGE02 | 64 | 13 | 0.516 | 5.26% | [-19.88%, 30.93%] | [-25.68%, 36.21%] |
| SLASH_WEAK_PTS_YES | M_CREATIVE|ALL | 78 | 13 | 0.513 | 4.11% | [-20.51%, 30.96%] | [-25.28%, 31.38%] |
| SLASH_WEAK_PTS_YES | M_CREATIVE|EDGE02 | 63 | 13 | 0.508 | 3.46% | [-23.24%, 29.10%] | [-24.77%, 36.30%] |
| SLASH_WEAK_ALL_YES | M_INTER|ALL | 246 | 14 | 0.541 | 6.84% | [-8.55%, 20.73%] | [-14.04%, 20.15%] |
| SLASH_WEAK_ALL_YES | M_INTER|EDGE02 | 164 | 14 | 0.543 | 10.42% | [-4.63%, 25.55%] | [-7.67%, 23.71%] |
| SLASH_WEAK_ALL_YES | M_CREATIVE|ALL | 246 | 14 | 0.541 | 6.84% | [-7.54%, 21.13%] | [-13.61%, 20.76%] |
| SLASH_WEAK_ALL_YES | M_CREATIVE|EDGE02 | 173 | 14 | 0.555 | 11.16% | [-4.38%, 26.36%] | [-7.35%, 25.11%] |
| SLASH_ALL_PTS_YES | M_INTER|ALL | 234 | 15 | 0.470 | -7.16% | [-19.71%, 5.87%] | [-19.74%, 6.89%] |
| SLASH_ALL_PTS_YES | M_INTER|EDGE02 | 59 | 15 | 0.508 | -4.61% | [-26.61%, 16.63%] | [-28.73%, 23.71%] |
| SLASH_ALL_PTS_YES | M_CREATIVE|ALL | 234 | 15 | 0.470 | -7.16% | [-19.90%, 6.59%] | [-19.80%, 6.51%] |
| SLASH_ALL_PTS_YES | M_CREATIVE|EDGE02 | 40 | 15 | 0.450 | -17.17% | [-42.14%, 6.39%] | [-39.92%, 8.74%] |
| WEAK_ALL_PTS_YES | M_INTER|ALL | 81 | 13 | 0.506 | 2.02% | [-21.30%, 25.17%] | [-27.29%, 26.51%] |
| WEAK_ALL_PTS_YES | M_INTER|EDGE02 | 64 | 13 | 0.516 | 3.68% | [-19.31%, 26.13%] | [-24.08%, 30.90%] |
| WEAK_ALL_PTS_YES | M_CREATIVE|ALL | 81 | 13 | 0.506 | 2.02% | [-21.97%, 25.39%] | [-25.07%, 26.63%] |
| WEAK_ALL_PTS_YES | M_CREATIVE|EDGE02 | 64 | 13 | 0.516 | 3.68% | [-19.50%, 27.22%] | [-22.81%, 32.46%] |

## Maker Fill-Conditional Diagnostic (CoS-064 Guardrail 3)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: shadow rows=5,536, NBA rows=5,536, matched F3 overlap rows=2,767, shadow ET dates=9 (<15 => diagnostic only).
| cell | n | dates | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | ROI_fill | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|---|---|
| SLASH_WEAK_PTS_YES | 30 | 6 | 11 | 0.367 | 0.467 | 0.455 | -0.0121 | -0.20% | [-100.00%, 96.08%] | [-77.17%, 123.21%] |
| SLASH_WEAK_ALL_YES | 97 | 7 | 19 | 0.196 | 0.546 | 0.474 | -0.0727 | 1.93% | [-77.80%, 68.49%] | [-78.25%, 71.17%] |
| SLASH_ALL_PTS_YES | 80 | 8 | 27 | 0.338 | 0.425 | 0.370 | -0.0546 | -22.00% | [-71.39%, 27.16%] | [-65.52%, 35.98%] |
| WEAK_ALL_PTS_YES | 30 | 6 | 11 | 0.367 | 0.467 | 0.455 | -0.0121 | -0.20% | [-100.00%, 100.00%] | [-77.17%, 123.21%] |
| ALL_NBA_PROPS_YES_35_70 | 279 | 9 | 70 | 0.251 | 0.484 | 0.414 | -0.0696 | -17.36% | [-49.06%, 15.84%] | [-48.71%, 23.82%] |

## Pass/Fail Gate
- `EDGE`: False | hist F1 pass=False, F2 pass=False, matched=False ([]); hist Kalshi-mid baseline available=False; hist both-baseline pass=False; F3 Kalshi-mid score pass=False (0 passing); F3 taker ROI pass=False (0 passing); maker ROI pass=False (0 passing).
- `DEPLOYABLE_FIX`: False | verdict=NO EDGE.
- Gate note: EDGE requires beating BOTH B1_market_close AND Kalshi mid on F1/F2 OOS plus positive net-of-fee F3 real-ask ROI (or fill-conditional maker ROI) with clustered 95% CI>0 and BH q<=0.05. No historical Kalshi mid exists for 2023-26 NBA props (quote_time_log starts 2026-12-03), so hist_pass_both_baselines is False and no EDGE/DEPLOYABLE FIX can be certified. No KXNBAFTA market history exists locally, so FTA YES cannot be scored; FTA rate is a causal feature and PTS/all-market YES arms are evaluated. Maker shadow_sim NBA covers 9 ET dates (<15) => diagnostic only.

## Why It Missed / Next Hypothesis
- **Why it missed:** the real-vig closing line already absorbs player scoring volume and opponent defense. The causal rim-diet and paint-protection residual models are worse than the no-feature offset on the F1/F2 OOS cells (M_INTER dBrier/dLL positive; no matched F1&F2 pass and BH q=1 across all formal tests). F3 cells are small (n=78..246; 13-15 ET dates) and every positive F3 ROI confidence interval spans zero; maker fills show adverse selection (y_fill < y_all) on n_fill=11..70. FTA YES has no local market or results to score.
- **Next hypothesis:** build shot-location rim-attempt and rim-FG%-allowed features directly from PBP play coordinates/text for 2025-26/2026-27 (larger sample) and combine with opponent big-man availability/injury context; accumulate more forward real-ask and Kalshi-mid dates (15+ per cell) so the strict B1 + Kalshi-mid gate is testable. If FTA props appear in the quote log, test the FTA-line arm directly.

## Verification & Artifacts
- frozen_evaluator variant=F3_FORMAL_YES_35_70_M_INTER, preds_rows=405, metrics={"n": 405, "hit_rate": 0.5037037037037037, "brier": 0.23400341046162063, "log_loss": 0.6650705818058741, "brier_model": 0.23400341046162063, "brier_market": 0.22998253086419754, "brier_skill_vs_market": -0.017483413119744107, "ece_10bin": 0.08556859162364652, "roi_pre_fee": 0.044252770597118116, "roi_post_fee": 0.002678725025189823, "p_value_roi_post_fee_le0": 0.48075962018990503}; blind_recompute result=PROMOTE_OK; temp prediction dumps deleted.
- Guardrails: translated_main_fair rows used=0; real-vig consensus_main hist + real Kalshi asks F3; spread<=0.05; exact ceil taker fee; DNP excluded; ET slate_date joins; Nov 28-29 excluded; maker sim run on shadow_sim; no SQLite opened/written; no live wiring/API/secrets/bets/git push.
- Artifacts: `fbq596_nba_slasher_rim_freq_vs_weak_paint_protection_pts.py`, `fbq596_nba_slasher_rim_freq_vs_weak_paint_protection_pts.json`, `fbq596_nba_slasher_rim_freq_vs_weak_paint_protection_pts.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
- Runtime: 30.2s.
