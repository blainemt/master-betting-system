# FBQ-574: Direct PBP Spatial Corner-3 Allowed, Backup-Center Rim-Protection Drop-Off & Star Drive-and-Kick Assisted-3PM -> Role-Player 3PM and Rim-Scorer PTS
Generated: 2026-12-25T18:08:16.892186+00:00 | Seed: 5742026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Branching FBQ-550 (where box opp_def_3pa_share10 vs true PBP corner-3 allowed had r=0.037, while box star drive-and-kick gravity vs star-assisted 3PM had r=0.551): replace box proxies with direct PBP shot-zone geometry (corner-3 allowed, rim protection, backup-center rim-protection drop-off, star drive-and-kick assisted-3PM) and test role-player 3PM and rim-scorer PTS props strictly over logit(B1_market_close) / real Kalshi ask.
- Counter-hypothesis: direct PBP spatial features are already priced in the real-vig close / Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.

## Data & Fixed Split
- Historical F1/F2 real-vig `consensus_main` ONLY: total legs=949,971; banned translated_main_fair rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; featured legs=71,196; by_season={'2023-24': 22992, '2024-25': 24712, '2025-26': 23492}; by_market={'pts': 37652, 'tpm': 33544}; YES 35-70 rows=34,861; role 3PM YES 35-70 rows=9,496; rim-scorer PTS YES 35-70 rows=7,274; base join match=1.0000, line match=1.0000.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBA3PT + KXNBAPTS): quote files=496, quote rows=2,963,834; Dec ET settled dates=19, valid settled ticker-sides=57,444; NBA 3PT tickers=3,539 across 16 ET dates; NBA PTS tickers=3,535 across 16 ET dates; entry sides=14,025; main-line YES 35-70 sides=426; all-line YES 35-70 sides=450; matched box=14,025; DNP excluded=0; unmatched=0; featured OOS rows=14,025 over 16 ET dates and 104 games; by_market={'pts': 7004, 'tpm': 7021}.
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; multi-date gate (15+ dates, 23k+ valid sides)=True.
- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).
- Pre-registered F1-train thresholds (q=0.6, n_t3=3,057, n_pts=2,427): opp_pbp_def_c3_share10>=0.3196; star_pbp_ast3pm_rate10>=2.3299; pbp_backup_rim_dropoff10>=0.0006 (3PM) / >=0.0018 (PTS); opp_pbp_rim_fg10>=0.6332; star_drive_kick_gravity>=2.3299.

## Feature Engineering & True-PBP Sources (Strictly Prior-Causal)
- Direct PBP aggregate shot zones (`espn.jsonl`, 2023-24..2025-26): 7,390 team-games and 75,170 player-games; team prior-10 rim FG% allowed/frequency, 3PA share/rate allowed, 3PM rate allowed; player prior-10 rim share, rim FG%, 3PA share, rim attempts and 3PA per 36.
- Full-PBP text parse (2025-26 `summary_slim` + 2026-27 raw summaries): games=1,670, team-games=3,340, valid 5-man stint games=1,626; exact corner-3 (text distance <=23 ft, or corner coordinates in raw summaries), star-assisted 3PM (star = prior-10 team top-usage player), player assisted-3PM/corner-3 shares, and on-court backup-center rim-protection drop-off (rim FG% allowed with primary center on court minus with backup center on court).
- Direct corner-3 history (`player_shot.parquet`): 2023-24 full season plus early 2024-25 games; missing 2024-25 games use a causal carry-forward of each team's last observed PBP corner-3 share (no future data) multiplied by the direct PBP 3PA allowed rate. Pre-2025-26 backup-center drop-off falls back to causal box backup-center minute exposure x prior PBP soft-rim deviation; pre-2025-26 star-assisted 3PM falls back to the box star drive-and-kick proxy (r=0.551 with direct PBP in FBQ-550). These fallbacks are reported explicitly; the direct-only arm is evaluated within 2025-26 and on F3.
- Rim-scorer definition (strictly prior-10 PBP): prior min>=12, prior PBP rim attempt share>=0.35, prior PBP rim attempts>=2.5/game.
- Role-player 3PM definition: prior min>=12, prior usage share<0.13, prior 3PA>=1.5/game.
- Creative t2735u candidates tested univariate walk-forward vs B1 on T3_ROLE_YES_35_70 and PTS_RIM_YES_35_70: opp_pbp_def_c3_share10, opp_pbp_def_c3_rate10, opp_pbp_rim_fg10, opp_pbp_rim_freq10, pbp_backup_rim_dropoff10, star_pbp_ast3pm_rate10, player_pbp_rim_share10, role_x_opp_c3_share, role_x_corner3_rate, role_x_star_ast3, rim_x_opp_rim_fg, rim_x_backup_drop, rim_x_rim_freq, rim_x_star_grav.

## Empirical PBP Validation (2025-26 unless noted)
- Box opp_def_3pa_share10 vs true PBP opponent corner-3 share allowed corr=0.008 (n=23,492); box star_drive_kick_gravity vs true PBP star-assisted 3PM rate corr=0.603 (n=23,492).
- 2025-26 ROLE 3PM YES 35-70 hit rate high vs low true PBP opp corner-3 share allowed: delta=-0.0244 CI_gid=[-0.0598, 0.0114] CI_date=[-0.0608, 0.0110].
- 2025-26 RIM PTS YES 35-70 hit rate high vs low true PBP opponent rim FG% allowed: delta=0.0311 CI_gid=[-0.0072, 0.0685]; high vs low backup-center rim drop-off: delta=0.0171 CI_gid=[-0.0236, 0.0571].

## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary PBP_HYBRID_LOGIT)
| Fold | Cell | n | B1 Brier | Box Brier | Hybrid Brier | Hybrid dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | T3_YES_35_70 | 5565 | 0.2421 | 0.2469 | 0.2480 | 0.0059 | [0.0033, 0.0092] | [0.0026, 0.0102] | 0.0393 | [0.0145, 0.0716] | 1.0000 | 1.0000 |
| F1 | T3_HL_35_65 | 5143 | 0.2424 | 0.2472 | 0.2482 | 0.0057 | [0.0031, 0.0090] | [0.0027, 0.0098] | 0.0376 | [0.0128, 0.0703] | 1.0000 | 1.0000 |
| F1 | T3_ROLE_YES_35_70 | 3411 | 0.2415 | 0.2465 | 0.2473 | 0.0058 | [0.0027, 0.0094] | [0.0024, 0.0106] | 0.0382 | [0.0127, 0.0709] | 1.0000 | 1.0000 |
| F1 | T3_ROLE_HIGH_C3 | 1176 | 0.2449 | 0.2541 | 0.2556 | 0.0107 | [0.0047, 0.0186] | [0.0039, 0.0196] | 0.0685 | [0.0199, 0.1378] | 1.0000 | 1.0000 |
| F1 | T3_ROLE_STAR_AST3 | 1706 | 0.2425 | 0.2475 | 0.2484 | 0.0059 | [0.0025, 0.0094] | [0.0017, 0.0109] | 0.0361 | [0.0114, 0.0665] | 1.0000 | 1.0000 |
| F1 | T3_ROLE_BACKUP_DROP | 1362 | 0.2399 | 0.2447 | 0.2455 | 0.0055 | [0.0016, 0.0098] | [0.0012, 0.0106] | 0.0375 | [0.0106, 0.0727] | 1.0000 | 1.0000 |
| F1 | PTS_YES_35_70 | 6492 | 0.2491 | 0.2536 | 0.2551 | 0.0060 | [0.0035, 0.0090] | [0.0029, 0.0108] | 0.0339 | [0.0138, 0.0594] | 1.0000 | 1.0000 |
| F1 | PTS_HL_35_65 | 6492 | 0.2491 | 0.2536 | 0.2551 | 0.0060 | [0.0037, 0.0090] | [0.0028, 0.0107] | 0.0339 | [0.0128, 0.0603] | 1.0000 | 1.0000 |
| F1 | PTS_RIM_YES_35_70 | 2405 | 0.2485 | 0.2499 | 0.2526 | 0.0041 | [0.0018, 0.0063] | [0.0017, 0.0066] | 0.0201 | [0.0084, 0.0359] | 1.0000 | 1.0000 |
| F1 | PTS_RIM_SOFT_RIM | 875 | 0.2489 | 0.2501 | 0.2517 | 0.0028 | [-0.0018, 0.0074] | [-0.0017, 0.0069] | 0.0212 | [-0.0021, 0.0528] | 1.0000 | 1.0000 |
| F1 | PTS_RIM_BACKUP_DROP | 947 | 0.2481 | 0.2506 | 0.2545 | 0.0064 | [0.0024, 0.0106] | [0.0027, 0.0099] | 0.0278 | [0.0086, 0.0529] | 1.0000 | 1.0000 |
| F1 | PTS_RIM_STAR_GRAV | 1201 | 0.2482 | 0.2496 | 0.2519 | 0.0038 | [0.0004, 0.0073] | [0.0003, 0.0072] | 0.0165 | [0.0038, 0.0323] | 1.0000 | 1.0000 |
| F2 | T3_YES_35_70 | 5289 | 0.2416 | 0.2416 | 0.2434 | 0.0018 | [0.0005, 0.0030] | [0.0005, 0.0030] | 0.0037 | [0.0010, 0.0063] | 1.0000 | 1.0000 |
| F2 | T3_HL_35_65 | 4840 | 0.2421 | 0.2422 | 0.2439 | 0.0019 | [0.0006, 0.0033] | [0.0005, 0.0032] | 0.0040 | [0.0013, 0.0070] | 1.0000 | 1.0000 |
| F2 | T3_ROLE_YES_35_70 | 3028 | 0.2404 | 0.2399 | 0.2409 | 0.0005 | [-0.0009, 0.0019] | [-0.0008, 0.0019] | 0.0011 | [-0.0019, 0.0041] | 1.0000 | 1.0000 |
| F2 | T3_ROLE_HIGH_C3 | 75 | 0.2539 | 0.2578 | 0.2541 | 0.0002 | [-0.0084, 0.0090] | [-0.0096, 0.0087] | 0.0014 | [-0.0177, 0.0210] | 1.0000 | 1.0000 |
| F2 | T3_ROLE_STAR_AST3 | 1101 | 0.2402 | 0.2400 | 0.2408 | 0.0005 | [-0.0019, 0.0029] | [-0.0018, 0.0030] | 0.0011 | [-0.0041, 0.0061] | 1.0000 | 1.0000 |
| F2 | T3_ROLE_BACKUP_DROP | 1231 | 0.2422 | 0.2416 | 0.2439 | 0.0016 | [-0.0008, 0.0040] | [-0.0005, 0.0037] | 0.0034 | [-0.0018, 0.0084] | 1.0000 | 1.0000 |
| F2 | PTS_YES_35_70 | 6266 | 0.2494 | 0.2502 | 0.2499 | 0.0005 | [-0.0005, 0.0015] | [-0.0005, 0.0016] | 0.0010 | [-0.0009, 0.0030] | 1.0000 | 1.0000 |
| F2 | PTS_HL_35_65 | 6266 | 0.2494 | 0.2502 | 0.2499 | 0.0005 | [-0.0005, 0.0015] | [-0.0005, 0.0016] | 0.0010 | [-0.0010, 0.0030] | 1.0000 | 1.0000 |
| F2 | PTS_RIM_YES_35_70 | 2442 | 0.2500 | 0.2507 | 0.2508 | 0.0008 | [-0.0007, 0.0022] | [-0.0007, 0.0021] | 0.0016 | [-0.0014, 0.0045] | 1.0000 | 1.0000 |
| F2 | PTS_RIM_SOFT_RIM | 956 | 0.2503 | 0.2511 | 0.2521 | 0.0018 | [-0.0007, 0.0041] | [-0.0003, 0.0039] | 0.0036 | [-0.0013, 0.0083] | 1.0000 | 1.0000 |
| F2 | PTS_RIM_BACKUP_DROP | 988 | 0.2496 | 0.2511 | 0.2518 | 0.0022 | [-0.0002, 0.0049] | [-0.0001, 0.0045] | 0.0044 | [-0.0005, 0.0098] | 1.0000 | 1.0000 |
| F2 | PTS_RIM_STAR_GRAV | 1092 | 0.2501 | 0.2518 | 0.2509 | 0.0008 | [-0.0014, 0.0031] | [-0.0011, 0.0029] | 0.0018 | [-0.0028, 0.0064] | 1.0000 | 1.0000 |

## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit; ranked by mean dBrier)
- opp_pbp_def_c3_share10: mean_dBrier=-0.00006, pass_both_folds_all_metrics=False
- role_x_star_ast3: mean_dBrier=-0.00001, pass_both_folds_all_metrics=False
- star_pbp_ast3pm_rate10: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- opp_pbp_rim_fg10: mean_dBrier=0.00001, pass_both_folds_all_metrics=False
- rim_x_backup_drop: mean_dBrier=0.00003, pass_both_folds_all_metrics=False
- role_x_opp_c3_share: mean_dBrier=0.00006, pass_both_folds_all_metrics=False
- player_pbp_rim_share10: mean_dBrier=0.00007, pass_both_folds_all_metrics=False
- pbp_backup_rim_dropoff10: mean_dBrier=0.00010, pass_both_folds_all_metrics=False
- opp_pbp_def_c3_rate10: mean_dBrier=0.00011, pass_both_folds_all_metrics=False
- rim_x_rim_freq: mean_dBrier=0.00011, pass_both_folds_all_metrics=False

## Supplementary Direct-PBP Arm (hist_split_tpm; within-2025-26 chronological split; cut=2026-02-01, train n=3437, test n=2035)
- T3_YES_35_70: n=1984, dBrier=0.0034, CI_gid=[0.0005, 0.0062], CI_date=[0.0006, 0.0064], dLL=0.0071, CI_gid=[0.0009, 0.0130]
- T3_HL_35_65: n=1807, dBrier=0.0031, CI_gid=[-0.0001, 0.0064], CI_date=[0.0001, 0.0064], dLL=0.0067, CI_gid=[-0.0001, 0.0137]
- T3_ROLE_YES_35_70: n=1163, dBrier=0.0039, CI_gid=[0.0003, 0.0075], CI_date=[0.0005, 0.0076], dLL=0.0083, CI_gid=[0.0007, 0.0159]
- T3_ROLE_STAR_AST3: n=361, dBrier=0.0071, CI_gid=[0.0001, 0.0143], CI_date=[0.0001, 0.0144], dLL=0.0151, CI_gid=[0.0003, 0.0303]
- T3_ROLE_BACKUP_DROP: n=465, dBrier=0.0059, CI_gid=[0.0007, 0.0112], CI_date=[0.0011, 0.0108], dLL=0.0125, CI_gid=[0.0018, 0.0235]

## Supplementary Direct-PBP Arm (hist_split_pts; within-2025-26 chronological split; cut=2026-02-01, train n=3815, test n=2459)
- PTS_YES_35_70: n=2459, dBrier=0.0027, CI_gid=[0.0007, 0.0047], CI_date=[0.0008, 0.0046], dLL=0.0055, CI_gid=[0.0015, 0.0097]
- PTS_HL_35_65: n=2459, dBrier=0.0027, CI_gid=[0.0007, 0.0046], CI_date=[0.0007, 0.0046], dLL=0.0055, CI_gid=[0.0015, 0.0095]
- PTS_RIM_YES_35_70: n=937, dBrier=0.0026, CI_gid=[-0.0009, 0.0060], CI_date=[-0.0005, 0.0057], dLL=0.0052, CI_gid=[-0.0017, 0.0121]
- PTS_RIM_SOFT_RIM: n=435, dBrier=0.0005, CI_gid=[-0.0043, 0.0055], CI_date=[-0.0044, 0.0059], dLL=0.0011, CI_gid=[-0.0087, 0.0111]
- PTS_RIM_BACKUP_DROP: n=368, dBrier=0.0035, CI_gid=[-0.0018, 0.0090], CI_date=[-0.0022, 0.0091], dLL=0.0071, CI_gid=[-0.0037, 0.0183]
- PTS_RIM_STAR_GRAV: n=432, dBrier=0.0019, CI_gid=[-0.0038, 0.0079], CI_date=[-0.0033, 0.0072], dLL=0.0038, CI_gid=[-0.0078, 0.0161]

## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)
| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| T3_YES_35_70 | 172 | 16 | 0.541 | 0.525 | 0.2223 | 0.2260 | 0.0037 | -0.79% | [-12.90%, 10.68%] | [-20.54%, 14.26%] | 1.0000 | 78 | 3.44% | [-10.42%, 17.74%] |
| T3_HL_35_65 | 111 | 15 | 0.432 | 0.437 | 0.2357 | 0.2403 | 0.0046 | -5.36% | [-22.74%, 11.63%] | [-31.46%, 14.02%] | 1.0000 | 50 | 0.69% | [-25.90%, 24.17%] |
| T3_ROLE_YES_35_70 | 105 | 15 | 0.543 | 0.530 | 0.2286 | 0.2263 | -0.0023 | -1.30% | [-18.03%, 14.86%] | [-18.32%, 13.92%] | 1.0000 | 42 | 11.61% | [-11.68%, 32.54%] |
| T3_ROLE_HIGH_C3 | 48 | 13 | 0.646 | 0.520 | 0.2424 | 0.2308 | -0.0115 | 19.51% | [-2.79%, 41.29%] | [0.03%, 36.02%] | 1.0000 | 28 | 32.98% | [7.53%, 60.62%] |
| T3_ROLE_STAR_AST3 | 62 | 12 | 0.581 | 0.564 | 0.2253 | 0.2130 | -0.0123 | -0.55% | [-20.79%, 16.65%] | [-20.11%, 13.89%] | 1.0000 | 21 | 23.56% | [-3.06%, 49.13%] |
| T3_ROLE_BACKUP_DROP | 34 | 11 | 0.588 | 0.473 | 0.2124 | 0.2111 | -0.0013 | 19.40% | [-5.37%, 44.06%] | [-2.62%, 41.37%] | 1.0000 | 16 | 22.45% | [-24.13%, 66.67%] |
| PTS_YES_35_70 | 254 | 15 | 0.472 | 0.489 | 0.2368 | 0.2381 | 0.0013 | -7.14% | [-20.44%, 5.45%] | [-18.50%, 4.48%] | 1.0000 | 51 | -17.42% | [-41.28%, 6.85%] |
| PTS_HL_35_65 | 196 | 15 | 0.398 | 0.430 | 0.2468 | 0.2487 | 0.0020 | -11.47% | [-27.72%, 4.82%] | [-27.91%, 2.86%] | 1.0000 | 38 | -25.67% | [-55.14%, 6.56%] |
| PTS_RIM_YES_35_70 | 36 | 12 | 0.583 | 0.512 | 0.2186 | 0.2305 | 0.0119 | 9.72% | [-18.61%, 38.60%] | [-11.31%, 46.79%] | 1.0000 | 15 | -18.22% | [-64.50%, 33.50%] |
| PTS_RIM_BACKUP_DROP | 16 | 8 | 0.438 | 0.493 | 0.2405 | 0.2668 | 0.0263 | -14.74% | [-60.17%, 36.65%] | [-52.90%, 63.93%] | 1.0000 | 7 | -74.75% | [-100.00%, -23.27%] |
| PTS_RIM_STAR_GRAV | 19 | 9 | 0.632 | 0.538 | 0.2220 | 0.2286 | 0.0066 | 13.10% | [-24.57%, 51.03%] | [-18.43%, 39.70%] | 1.0000 | 8 | -17.01% | [-77.68%, 39.73%] |
| T3_ALL_LINES_YES_35_70 | 182 | 16 | 0.544 | 0.526 | 0.2195 | 0.2234 | 0.0039 | -0.46% | [-12.03%, 11.09%] | [-17.37%, 13.70%] | 1.0000 | 79 | 1.80% | [-14.25%, 17.92%] |
| T3_ALT_YES_35_70 | 10 | 5 | 0.600 | 0.552 | 0.1711 | 0.1788 | 0.0077 | 4.90% | [-36.26%, 65.29%] | [-34.99%, 62.04%] | 1.0000 | 1 | -100.00% | - |
| PTS_ALL_LINES_YES_35_70 | 268 | 15 | 0.481 | 0.497 | 0.2343 | 0.2348 | 0.0005 | -6.85% | [-19.03%, 5.36%] | [-17.99%, 3.58%] | 1.0000 | 55 | -15.11% | [-39.30%, 6.90%] |
| PTS_ALT_YES_35_70 | 14 | 6 | 0.643 | 0.641 | 0.1880 | 0.1736 | -0.0144 | -2.70% | [-41.45%, 27.06%] | [-53.60%, 18.92%] | 1.0000 | 4 | 6.76% | [-65.16%, 48.15%] |

## Supplementary Direct-PBP Arm F3 (train 2025-26 direct features; F3 PBP rows)
- T3_YES_35_70: n=172, dates=16, hit=0.541, mean ask=0.525, ROI_all=-0.79% CI_gid=[-12.50%, 10.78%] CI_date=[-20.49%, 13.79%], ROI_edge n=77 roi=0.60%
- T3_HL_35_65: n=111, dates=15, hit=0.432, mean ask=0.437, ROI_all=-5.36% CI_gid=[-22.79%, 12.41%] CI_date=[-29.96%, 15.63%], ROI_edge n=48 roi=2.90%
- T3_ROLE_YES_35_70: n=105, dates=15, hit=0.543, mean ask=0.530, ROI_all=-1.30% CI_gid=[-17.86%, 14.81%] CI_date=[-18.41%, 14.10%], ROI_edge n=43 roi=1.52%
- T3_ROLE_HIGH_C3: n=48, dates=13, hit=0.646, mean ask=0.520, ROI_all=19.51% CI_gid=[-1.81%, 42.81%] CI_date=[1.10%, 36.39%], ROI_edge n=29 roi=24.84%
- T3_ROLE_STAR_AST3: n=62, dates=12, hit=0.581, mean ask=0.564, ROI_all=-0.55% CI_gid=[-19.56%, 16.98%] CI_date=[-20.10%, 13.82%], ROI_edge n=23 roi=20.39%
- T3_ROLE_BACKUP_DROP: n=34, dates=11, hit=0.588, mean ask=0.473, ROI_all=19.40% CI_gid=[-3.91%, 44.27%] CI_date=[-1.55%, 41.30%], ROI_edge n=16 roi=36.05%
- PTS_YES_35_70: n=254, dates=15, hit=0.472, mean ask=0.489, ROI_all=-7.14% CI_gid=[-19.53%, 5.52%] CI_date=[-18.94%, 4.96%], ROI_edge n=62 roi=-16.46%
- PTS_HL_35_65: n=196, dates=15, hit=0.398, mean ask=0.430, ROI_all=-11.47% CI_gid=[-27.65%, 5.48%] CI_date=[-26.42%, 3.30%], ROI_edge n=47 roi=-21.66%
- PTS_RIM_YES_35_70: n=36, dates=12, hit=0.583, mean ask=0.512, ROI_all=9.72% CI_gid=[-17.41%, 36.41%] CI_date=[-12.44%, 48.37%], ROI_edge n=9 roi=-38.78%
- PTS_RIM_BACKUP_DROP: n=16, dates=8, hit=0.438, mean ask=0.493, ROI_all=-14.74% CI_gid=[-62.13%, 37.46%] CI_date=[-52.08%, 57.30%], ROI_edge n=6 roi=-65.64%
- PTS_RIM_STAR_GRAV: n=19, dates=9, hit=0.632, mean ask=0.538, ROI_all=13.10% CI_gid=[-27.01%, 47.61%] CI_date=[-16.67%, 39.77%], ROI_edge n=3 roi=-46.81%

## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3: shadow_sim.parquet; strict min ask <= L at bid and bid+1c)
- shadow cache rows=2,863; NBA matched rows=2,863; dates=9 (diagnostic <15 dates; not gate-qualifying).
- SH_T3_YES_35_70 | bid: n=56, fills=15, fill_rate=0.268, y_fill=0.333, y_all=0.518, AS=-0.1845 CI_gid=[-0.3935, 0.0386], ROI_fill=-31.88% CI_gid=[-75.53%, 14.29%]
- SH_T3_YES_35_70 | bid1c: n=56, fills=19, fill_rate=0.339, y_fill=0.368, y_all=0.518, AS=-0.1494 CI_gid=[-0.3347, 0.0487], ROI_fill=-20.81% CI_gid=[-63.77%, 25.80%]
- SH_T3_HL_35_65 | bid: n=35, fills=11, fill_rate=0.314, y_fill=0.273, y_all=0.400, AS=-0.1273 CI_gid=[-0.3707, 0.0954], ROI_fill=-34.78% CI_gid=[-100.00%, 29.27%]
- SH_T3_HL_35_65 | bid1c: n=35, fills=15, fill_rate=0.429, y_fill=0.333, y_all=0.400, AS=-0.0667 CI_gid=[-0.2620, 0.1204], ROI_fill=-17.90% CI_gid=[-69.24%, 43.31%]
- SH_T3_ROLE_YES_35_70 | bid: n=34, fills=10, fill_rate=0.294, y_fill=0.400, y_all=0.588, AS=-0.1882 CI_gid=[-0.4779, 0.0938], ROI_fill=-19.52% CI_gid=[-78.12%, 42.10%]
- SH_T3_ROLE_YES_35_70 | bid1c: n=34, fills=13, fill_rate=0.382, y_fill=0.462, y_all=0.588, AS=-0.1267 CI_gid=[-0.3764, 0.1079], ROI_fill=-1.15% CI_gid=[-60.18%, 60.72%]
- SH_T3_ROLE_HIGH_C3 | bid: n=17, fills=4, fill_rate=0.235, y_fill=0.750, y_all=0.706, AS=0.0441 CI_gid=[-0.4941, 0.4118], ROI_fill=41.51% CI_gid=[-100.00%, 161.44%]
- SH_T3_ROLE_HIGH_C3 | bid1c: n=17, fills=4, fill_rate=0.235, y_fill=0.750, y_all=0.706, AS=0.0441 CI_gid=[-0.5263, 0.4000], ROI_fill=41.51% CI_gid=[-100.00%, 161.44%]
- SH_T3_ROLE_STAR_AST3 | bid: n=16, fills=3, fill_rate=0.188, y_fill=0.333, y_all=0.625, AS=-0.2917 CI_gid=[-0.7500, 0.3125], ROI_fill=-9.91% CI_gid=[-100.00%, 156.41%]
- SH_T3_ROLE_STAR_AST3 | bid1c: n=16, fills=4, fill_rate=0.250, y_fill=0.500, y_all=0.625, AS=-0.1250 CI_gid=[-0.6667, 0.3571], ROI_fill=35.14% CI_gid=[-100.00%, 177.78%]
- SH_T3_ROLE_BACKUP_DROP | bid: n=10, fills=2, fill_rate=0.200, y_fill=0.500, y_all=0.700, AS=-0.2000 CI_gid=[-0.7778, 0.3636], ROI_fill=33.33% CI_gid=[-100.00%, 156.41%]
- SH_T3_ROLE_BACKUP_DROP | bid1c: n=10, fills=3, fill_rate=0.300, y_fill=0.667, y_all=0.700, AS=-0.0333 CI_gid=[-0.6154, 0.3636], ROI_fill=76.99% CI_gid=[-100.00%, 170.27%]
- SH_PTS_YES_35_70 | bid: n=83, fills=29, fill_rate=0.349, y_fill=0.379, y_all=0.422, AS=-0.0424 CI_gid=[-0.2462, 0.1321], ROI_fill=-20.46% CI_gid=[-65.33%, 24.13%]
- SH_PTS_YES_35_70 | bid1c: n=83, fills=45, fill_rate=0.542, y_fill=0.400, y_all=0.422, AS=-0.0217 CI_gid=[-0.1281, 0.0694], ROI_fill=-13.29% CI_gid=[-47.43%, 19.15%]
- SH_PTS_HL_35_65 | bid: n=71, fills=24, fill_rate=0.338, y_fill=0.292, y_all=0.366, AS=-0.0745 CI_gid=[-0.2784, 0.1111], ROI_fill=-32.76% CI_gid=[-83.30%, 23.46%]
- SH_PTS_HL_35_65 | bid1c: n=71, fills=39, fill_rate=0.549, y_fill=0.359, y_all=0.366, AS=-0.0072 CI_gid=[-0.1114, 0.0913], ROI_fill=-15.71% CI_gid=[-53.52%, 25.00%]
- SH_PTS_RIM_YES_35_70 | bid: n=15, fills=4, fill_rate=0.267, y_fill=1.000, y_all=0.600, AS=0.4000 CI_gid=[0.1462, 0.6111], ROI_fill=98.02% CI_gid=[42.86%, 181.69%]
- SH_PTS_RIM_YES_35_70 | bid1c: n=15, fills=4, fill_rate=0.267, y_fill=1.000, y_all=0.600, AS=0.4000 CI_gid=[0.1538, 0.6154], ROI_fill=97.04% CI_gid=[42.86%, 181.69%]
- SH_PTS_RIM_BACKUP_DROP | bid: n=6, fills=0, fill_rate=0.000, y_fill=-, y_all=0.333, AS=- CI_gid=-, ROI_fill=- CI_gid=-
- SH_PTS_RIM_BACKUP_DROP | bid1c: n=6, fills=0, fill_rate=0.000, y_fill=-, y_all=0.333, AS=- CI_gid=-, ROI_fill=- CI_gid=-
- SH_PTS_RIM_STAR_GRAV | bid: n=7, fills=3, fill_rate=0.429, y_fill=1.000, y_all=0.714, AS=0.2857 CI_gid=[0.0000, 0.5714], ROI_fill=79.64% CI_gid=[42.86%, 177.78%]
- SH_PTS_RIM_STAR_GRAV | bid1c: n=7, fills=3, fill_rate=0.429, y_fill=1.000, y_all=0.714, AS=0.2857 CI_gid=[0.0000, 0.5714], ROI_fill=78.57% CI_gid=[42.86%, 177.78%]
- SH_SH_HL_35_65 | bid: n=106, fills=35, fill_rate=0.330, y_fill=0.286, y_all=0.377, AS=-0.0916 CI_gid=[-0.2539, 0.0592], ROI_fill=-33.38% CI_gid=[-70.94%, 9.14%]
- SH_SH_HL_35_65 | bid1c: n=106, fills=54, fill_rate=0.509, y_fill=0.352, y_all=0.377, AS=-0.0255 CI_gid=[-0.1081, 0.0441], ROI_fill=-16.30% CI_gid=[-44.71%, 10.39%]
- SH_SH_ALL_tpm_YES_35_70 | bid: n=60, fills=15, fill_rate=0.250, y_fill=0.333, y_all=0.517, AS=-0.1833 CI_gid=[-0.3952, 0.0401], ROI_fill=-31.88% CI_gid=[-76.31%, 18.17%]
- SH_SH_ALL_tpm_YES_35_70 | bid1c: n=60, fills=21, fill_rate=0.350, y_fill=0.429, y_all=0.517, AS=-0.0881 CI_gid=[-0.2588, 0.0893], ROI_fill=-11.85% CI_gid=[-48.51%, 26.87%]
- SH_SH_ALL_pts_YES_35_70 | bid: n=89, fills=29, fill_rate=0.326, y_fill=0.379, y_all=0.427, AS=-0.0477 CI_gid=[-0.2454, 0.1406], ROI_fill=-20.46% CI_gid=[-64.82%, 24.55%]
- SH_SH_ALL_pts_YES_35_70 | bid1c: n=89, fills=47, fill_rate=0.528, y_fill=0.404, y_all=0.427, AS=-0.0227 CI_gid=[-0.1157, 0.0658], ROI_fill=-13.99% CI_gid=[-45.61%, 16.96%]

## Gates & Ruling
- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ featured dates)=True; formal tests=275; BH<=0.05=0; Holm<=0.05=0; EDGE=False; DEPLOYABLE_FIX=False; deck cells=[]; edge cells=[].
- Verdict: **NO EDGE**.

## Frozen Evaluator & Blind Recompute
- Frozen evaluator preds rows=426, variant=FBQ574_PBP_HYBRID_YES_35_70_PRIMARY_F3_OOS, metrics={"n": 426, "hit_rate": 0.5, "brier": 0.23323499854564453, "log_loss": 0.6590545127145057, "brier_model": 0.23323499854564453, "brier_market": 0.23094354460093897, "brier_skill_vs_market": -0.009922138974116423}; blind recompute result=PROMOTE_OK, n_recomputed=426.

## Limitations
- Full raw ESPN play-by-play for 2023-24 and 2024-25 is no longer on disk (offloaded); direct PBP history for those seasons is limited to aggregate shot zones (`espn.jsonl`) plus 2023-24/early-2024-25 `player_shot` corner-3 detail. 2024-25 corner-3 uses a causal carry-forward; backup-center stints and star-assisted 3PM are direct only for 2025-26 and 2026-27.
- F1/F2 primary `PBP_HYBRID_LOGIT` therefore uses direct PBP spatial features where present and documented causal fallbacks for missing pre-2025-26 text detail; the direct-only arm covers within-2025-26 and F3.
- F3 KXNBA3PT/KXNBAPTS main-line YES 35-70c cells are thinnish over 16 ET dates, so clustered CIs are wide and small cells are descriptive only.
- Shadow maker cache covers 10 ET dates (<15), so maker results are diagnostic and cannot qualify the EDGE gate.

## Artifacts
- Script `fbq574_feat_nba_true_pbp_spatial_corner3_rim_dropoff.py`; metrics `fbq574_feat_nba_true_pbp_spatial_corner3_rim_dropoff.json`; report `fbq574_feat_nba_true_pbp_spatial_corner3_rim_dropoff.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
