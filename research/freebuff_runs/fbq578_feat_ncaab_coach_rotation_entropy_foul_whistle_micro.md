# FBQ-578: NCAAB EB-Shrunk Rotation Entropy (Shannon/Herfindahl) + Starter Foul-Rate + Opponent FTR x Tempo Interactions (Branching FBQ-553)

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=True matched_spec=False (0 specs); F3 ROI both-cluster pass=False (both=0); maker shadow dates=10 (<15 diagnostic only)
- **Multiplicity:** formal tests=20 (with p=20); BH<=0.05=10; Holm<=0.05=5; family BH<=0.05=10
- **F3 coverage:** quote_time_log unique legs=65,534, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,802, settled dates=23; mapped legs=12,040; Nov 28-29 excluded (n=0); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** fs_parlay_legs NCAAB price sources={"book_game_contract": 68286}; translated_main_fair rows used=0; SQLite opened=none; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/player_box_*.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `fs_ncaab_features.parquet`, `fs_parlay_legs.parquet` (audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; no SQLite opened.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.
- Historical games: {"2023-24": 5443, "2024-25": 5761, "2025-26": 5703}; F3 2026-27 games=2757; OT rate hist=0.0577; EB-shrunk normalized rotation entropy hist=0.9338, 2026-27=0.9334; EB HHI hist=0.1251; EB starter fouls/40 hist=3.1076.
- Empirical-Bayes shrinkage k (games; sigma_within^2/sigma_between^2 from strictly prior seasons): {"2023": {"ent_norm": 5.0, "hhi": 5.0, "starter_fouls_p40": 5.0, "starters_4fouls_rate": 5.0, "fta_rate": 5.0, "pace": 5.0}, "2024": {"ent_norm": 3.488, "hhi": 0.723, "starter_fouls_p40": 2.7, "starters_4fouls_rate": 31.235, "fta_rate": 14.39, "pace": 1.633}, "2025": {"ent_norm": 4.461, "hhi": 0.71, "starter_fouls_p40": 3.124, "starters_4fouls_rate": 50.0, "fta_rate": 13.101, "pace": 1.734}, "2026": {"ent_norm": 3.292, "hhi": 0.695, "starter_fouls_p40": 3.335, "starters_4fouls_rate": 50.0, "fta_rate": 10.885, "pace": 1.884}, "2027": {"ent_norm": 3.152, "hhi": 0.683, "starter_fouls_p40": 3.269, "starters_4fouls_rate": 50.0, "fta_rate": 9.306, "pace": 1.848}}
- Real-vig audit: Historical F1/F2 use real-vig book closing lines from data/cbb/closing_lines.parquet (median over books, vig audited); banned translated_main_fair rows used=0; no SQLite opened.
- F3 outcome mapping: {"n_gks": 646, "n_games": 642, "n_mapped": 646, "match_score_min_kept": 1.3, "outcome_agreement_all": 1.0, "outcome_agreement_total": 1.0, "outcome_agreement_spread": 1.0, "n_legs_kept": 12040, "n_dates": 17, "n_alt": 10711}

## 2. Pre-Registered Model & Formal Test Battery
- `B1_market_close`: constant symmetric Student-t centered at the real-vig closing line (mu=0 residual, fitted sigma/df) for F1/F2; F3 market baseline is the real Kalshi yes ask.
- Primary index `Z_primary`: causal empirical-Bayes shrunk team rotation-entropy score (mean of -z(ent_norm), z(HHI), z(top5_share), -z(nused), -z(bench_share)) and starter foul-rate score (mean of z(starter_fouls_p40), z(starters_4fouls_rate), z(top5_fouls_p40)), each z-scored on training fold only, exposed to the opponent causal EB shrunk FTR x tempo interaction (z(opp_foul_draw_rate) * z(game_pace)). `Z_TOTAL` = mean exposure of both teams; `Z_HOME_ADV` = away minus home exposure. EB shrinkage uses variance components from strictly prior seasons; within-season shrinkage blends prior games toward the team/coach historical posterior (league mu).
- `M_BENCH_T`: `y_resid ~ t(mu=b*Z, sigma=exp(a0+a1*Z), nu)`; `M_BENCH_RESID_LOGIT`: `logit(p)=logit(p_B1)+b0+b1*Z+b2*Z*sign(delta)*I(|delta|>=8)`.
- Formal tests=8 historical OOS joint Brier+LogLoss (2 models x 2 markets x 2 folds) + 12 F3 real-ask taker ROI cells (2 models x 2 markets x 3 policies: edge_alt, edge_all, edge_alt_eb_inter where eb_interaction_high = |Z_primary| >= ALL_HIST q75; exact ceil taker fees; spread<=0.05). BH/Holm across all formal cells.

## 3. Final Model Parameters (fit 2023-24..2025-26)
| mkt | n_train | B1_sig | B1_df | a0 | a1 | b | df | logit_b0 | logit_b1 | logit_b2 |
|---|---|---|---|---|---|---|---|---|---|---|
| total | 16907 | 14.50 | 7.52 | 2.734 | 0.004 | -0.220 | 15.10 | 0.0421 | -0.0232 | 0.0098 |
| spread | 16907 | 9.91 | 7.54 | 2.376 | 0.002 | -0.205 | 26.16 | -0.0049 | -0.0317 | 0.0034 |

## 4. Historical OOS Results vs B1_market_close (F1/F2)
| mkt | fold | n_test | T_dBrier | T_dLogLoss | T_p | LOGIT_dBrier | LOGIT_dLogLoss | LOGIT_p |
|---|---|---|---|---|---|---|---|---|
| total | F1 | 5761 | 0.00001 | 0.00005 | 0.8856 | -0.00000 | -0.00007 | 0.9935 |
| spread | F1 | 5761 | 0.00001 | 0.00000 | 0.9705 | 0.00002 | 0.00006 | 0.4788 |
| total | F2 | 5703 | -0.00014 | -0.00041 | 0.0010 | 0.00004 | 0.00002 | 0.9275 |
| spread | F2 | 5703 | -0.00012 | -0.00040 | 0.0010 | -0.00002 | -0.00005 | 0.3468 |

## 5. Historical OOS Test Detail (clustered 95% CIs)
| mkt | fold | model | dBrier | CI_gid | CI_date | dLL | CI_LL_gid | p | q_BH | q_Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| total | F1 | M_BENCH_T | 0.00001 | [-0.00007, 0.00009] | [-0.00007, 0.00009] | 0.00005 | [-0.00018, 0.00028] | 0.8856 | 0.9935 | 1.0000 |
| total | F1 | M_BENCH_RESID_LOGIT | -0.00000 | [-0.00020, 0.00019] | [-0.00022, 0.00021] | -0.00007 | [-0.00060, 0.00043] | 0.9935 | 0.9935 | 1.0000 |
| spread | F1 | M_BENCH_T | 0.00001 | [-0.00006, 0.00007] | [-0.00006, 0.00008] | 0.00000 | [-0.00020, 0.00020] | 0.9705 | 0.9935 | 0.0720 |
| spread | F1 | M_BENCH_RESID_LOGIT | 0.00002 | [-0.00003, 0.00007] | [-0.00004, 0.00008] | 0.00006 | [-0.00008, 0.00020] | 0.4788 | 0.5985 | 0.0600 |
| total | F2 | M_BENCH_T | -0.00014 | [-0.00022, -0.00007] | [-0.00021, -0.00007] | -0.00041 | [-0.00062, -0.00022] | 0.0010 | 0.0100 | 1.0000 |
| total | F2 | M_BENCH_RESID_LOGIT | 0.00004 | [-0.00011, 0.00020] | [-0.00014, 0.00022] | 0.00002 | [-0.00043, 0.00043] | 0.9275 | 0.9935 | 0.0770 |
| spread | F2 | M_BENCH_T | -0.00012 | [-0.00018, -0.00007] | [-0.00018, -0.00007] | -0.00040 | [-0.00058, -0.00021] | 0.0010 | 0.0100 | 1.0000 |
| spread | F2 | M_BENCH_RESID_LOGIT | -0.00002 | [-0.00005, 0.00002] | [-0.00005, 0.00002] | -0.00005 | [-0.00013, 0.00005] | 0.3468 | 0.4624 | 0.0600 |

## 6. Alt-Tail ECE Diagnostics (descriptive only, not a gate qualifier)
| mkt | fold | cell | n | ECE_m | ECE_B1 | dECE | CI_gid | CI_date | p |
|---|---|---|---|---|---|---|---|---|---|
| total | F1 | delta>=+10 alt-OVER|M_BENCH_T | 46088 | 0.00286 | 0.00730 | -0.00444 | [-0.00450, 0.00389] | [-0.00450, 0.00381] | 0.2479 |
| total | F1 | delta>=+10 alt-OVER|M_BENCH_RESID_LOGIT | 46088 | 0.00125 | 0.00730 | -0.00605 | [-0.00842, 0.00782] | [-0.00843, 0.00788] | 0.4908 |
| spread | F1 | abs(delta)>=10 alt-blowout|M_BENCH_T | 92176 | 0.00378 | 0.00378 | 0.00001 | [-0.00177, 0.00111] | [-0.00186, 0.00101] | 0.8036 |
| spread | F1 | abs(delta)>=10 alt-blowout|M_BENCH_RESID_LOGIT | 92176 | 0.00396 | 0.00378 | 0.00019 | [-0.00029, 0.00039] | [-0.00034, 0.00039] | 0.5237 |
| total | F2 | delta>=+10 alt-OVER|M_BENCH_T | 45624 | 0.01921 | 0.02293 | -0.00372 | [-0.00375, -0.00369] | [-0.00376, -0.00368] | 0.0010 |
| total | F2 | delta>=+10 alt-OVER|M_BENCH_RESID_LOGIT | 45624 | 0.01629 | 0.02293 | -0.00664 | [-0.00665, -0.00663] | [-0.00665, -0.00662] | 0.0010 |
| spread | F2 | abs(delta)>=10 alt-blowout|M_BENCH_T | 91248 | 0.00226 | 0.00448 | -0.00222 | [-0.00284, -0.00002] | [-0.00283, -0.00001] | 0.0410 |
| spread | F2 | abs(delta)>=10 alt-blowout|M_BENCH_RESID_LOGIT | 91248 | 0.00474 | 0.00448 | 0.00026 | [-0.00024, 0.00050] | [-0.00025, 0.00049] | 0.6587 |

## 7. F3 Real-Ask Scoring Diagnostics (descriptive)
| mkt | pop | model | n | n_gk | n_dates | Brier_mkt | Brier_model | dBrier | dLogLoss |
|---|---|---|---|---|---|---|---|---|---|
| total | all | M_BENCH_T | 6530 | 634 | 17 | 0.1277 | 0.1405 | 0.01277 | 0.04150 |
| total | alt | M_BENCH_T | 5881 | 632 | 17 | 0.1182 | 0.1284 | 0.01024 | 0.03782 |
| total | all | M_BENCH_RESID_LOGIT | 6530 | 634 | 17 | 0.1277 | 0.1398 | 0.01210 | 0.03890 |
| total | alt | M_BENCH_RESID_LOGIT | 5881 | 632 | 17 | 0.1182 | 0.1277 | 0.00953 | 0.03500 |
| spread | all | M_BENCH_T | 5510 | 642 | 17 | 0.1072 | 0.1168 | 0.00959 | 0.03727 |
| spread | alt | M_BENCH_T | 4830 | 634 | 17 | 0.0917 | 0.0980 | 0.00635 | 0.03282 |
| spread | all | M_BENCH_RESID_LOGIT | 5510 | 642 | 17 | 0.1072 | 0.1164 | 0.00917 | 0.03424 |
| spread | alt | M_BENCH_RESID_LOGIT | 4830 | 634 | 17 | 0.0917 | 0.0976 | 0.00589 | 0.02939 |

## 8. F3 Real-Ask Taker ROI Arms (exact ceil taker fee, spread<=0.05)
| mkt | model | policy | n | gids | dates | avg_px | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| total | M_BENCH_T | edge_alt | 4450 | 566 | 17 | 0.466 | 0.445 | -7.1347% | [-11.10%, -2.88%] | [-10.34%, -3.48%] | 0.0100 |
| total | M_BENCH_T | edge_all | 5013 | 573 | 17 | 0.452 | 0.430 | -7.7747% | [-12.36%, -3.32%] | [-11.27%, -3.73%] | 0.0125 |
| total | M_BENCH_T | edge_alt_eb_inter | 1355 | 169 | 17 | 0.460 | 0.444 | -6.2057% | [-13.90%, +2.01%] | [-13.11%, +1.04%] | 0.2632 |
| total | M_BENCH_RESID_LOGIT | edge_alt | 4301 | 564 | 17 | 0.470 | 0.449 | -6.9696% | [-11.43%, -2.82%] | [-10.00%, -3.72%] | 0.0114 |
| total | M_BENCH_RESID_LOGIT | edge_all | 4854 | 573 | 17 | 0.455 | 0.432 | -7.8402% | [-12.12%, -3.46%] | [-11.12%, -4.01%] | 0.0100 |
| total | M_BENCH_RESID_LOGIT | edge_alt_eb_inter | 1295 | 167 | 17 | 0.464 | 0.453 | -5.1335% | [-12.91%, +2.93%] | [-12.00%, +1.58%] | 0.2899 |
| spread | M_BENCH_T | edge_alt | 2640 | 561 | 17 | 0.487 | 0.469 | -6.0748% | [-9.85%, -2.10%] | [-9.04%, -3.15%] | 0.0114 |
| spread | M_BENCH_T | edge_all | 3182 | 584 | 17 | 0.462 | 0.444 | -6.7962% | [-11.15%, -2.45%] | [-10.32%, -3.06%] | 0.0114 |
| spread | M_BENCH_T | edge_alt_eb_inter | 852 | 182 | 17 | 0.497 | 0.481 | -5.5452% | [-13.43%, +2.05%] | [-11.67%, +0.95%] | 0.2632 |
| spread | M_BENCH_RESID_LOGIT | edge_alt | 2562 | 569 | 17 | 0.485 | 0.470 | -5.6241% | [-9.74%, -1.77%] | [-8.78%, -2.54%] | 0.0140 |
| spread | M_BENCH_RESID_LOGIT | edge_all | 3097 | 588 | 17 | 0.460 | 0.444 | -6.4129% | [-10.77%, -1.97%] | [-9.94%, -2.73%] | 0.0133 |
| spread | M_BENCH_RESID_LOGIT | edge_alt_eb_inter | 822 | 185 | 17 | 0.494 | 0.481 | -5.2803% | [-13.17%, +2.48%] | [-11.69%, +0.69%] | 0.2899 |

## 9. Maker Fill-Conditional Simulation (shadow cache <15 ET dates = diagnostic only)
| arm | n | matched | fills_bid | fill_rate | y_fill | y_all | AS_bid | roi_bid | fills_1c | AS_1c | roi_1c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F3_ROI|NCAAB|total|M_BENCH_T|edge_alt | 4450 | 383 | 32 | 0.084 | 0.219 | 0.426 | -0.2068 | -37.9433% | 74 | -0.0877 | -20.3568% |
| F3_ROI|NCAAB|total|M_BENCH_T|edge_all | 5013 | 539 | 59 | 0.109 | 0.271 | 0.393 | -0.1221 | -27.4047% | 121 | -0.0710 | -20.9887% |
| F3_ROI|NCAAB|total|M_BENCH_T|edge_alt_eb_inter | 1355 | 116 | 11 | 0.095 | 0.182 | 0.431 | -0.2492 | -56.8966% | 26 | -0.0080 | -13.6578% |
| F3_ROI|NCAAB|total|M_BENCH_RESID_LOGIT|edge_alt | 4301 | 373 | 29 | 0.078 | 0.207 | 0.440 | -0.2328 | -40.0000% | 69 | -0.0919 | -20.5298% |
| F3_ROI|NCAAB|total|M_BENCH_RESID_LOGIT|edge_all | 4854 | 519 | 54 | 0.104 | 0.241 | 0.397 | -0.1562 | -34.4758% | 114 | -0.0811 | -23.8095% |
| F3_ROI|NCAAB|total|M_BENCH_RESID_LOGIT|edge_alt_eb_inter | 1295 | 113 | 10 | 0.088 | 0.200 | 0.460 | -0.2602 | -53.5963% | 24 | -0.0018 | -9.3904% |
| F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt | 2640 | 339 | 37 | 0.109 | 0.811 | 0.525 | 0.2857 | +40.9112% | 85 | 0.1573 | +21.8487% |
| F3_ROI|NCAAB|spread|M_BENCH_T|edge_all | 3182 | 536 | 63 | 0.118 | 0.683 | 0.457 | 0.2255 | +35.7323% | 125 | 0.1509 | +19.6474% |
| F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt_eb_inter | 852 | 114 | 14 | 0.123 | 0.786 | 0.561 | 0.2243 | +36.8159% | 28 | 0.1886 | +15.3213% |
| F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt | 2562 | 342 | 40 | 0.117 | 0.775 | 0.547 | 0.2282 | +31.7467% | 88 | 0.1350 | +19.0476% |
| F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_all | 3097 | 536 | 66 | 0.123 | 0.667 | 0.472 | 0.1947 | +29.7170% | 128 | 0.1374 | +17.6116% |
| F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt_eb_inter | 822 | 116 | 15 | 0.129 | 0.733 | 0.569 | 0.1644 | +26.8743% | 31 | 0.1730 | +14.8851% |
- Shadow cache rows=9989, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'] (10 ET dates, <15 => diagnostic only).

## 10. Mechanism 2x2 (ALL_HIST descriptive: high EB rotation concentration x high opp FTR x tempo)
| high_rotation_conc | high_ft_tempo | n | mean_tot_resid | sd_tot_resid | mean_abs_mar_resid | blowout15_rate | ot_rate | mean_fta_rate | mean_starter_fouls_p40 |
|---|---|---|---|---|---|---|---|---|---|
| False | False | 3808 | 1.038 | 16.567 | 8.862 | 0.3217 | 0.0570 | 0.3129 | 3.098 |
| False | True | 4641 | 0.204 | 16.752 | 8.875 | 0.3290 | 0.0558 | 0.3598 | 3.240 |
| True | False | 4641 | 0.895 | 16.471 | 8.870 | 0.3083 | 0.0593 | 0.3149 | 2.982 |
| True | True | 3809 | 0.828 | 16.273 | 8.809 | 0.2977 | 0.0588 | 0.3604 | 3.109 |

## 11. Creative t2735u Sweep (exploratory, no-claim, B=500 gid/date bootstrap)
| mkt | candidate | F1_dBrier | F2_dBrier | F1_dLL | F2_dLL | best_p_min |
|---|---|---|---|---|---|---|
| total | eb_pace_avg | -0.00011 | -0.00015 | -0.00035 | -0.00057 | 0.0319 |
| total | eb_ent_x_pace | -0.00010 | -0.00011 | -0.00034 | -0.00047 | 0.1477 |
| total | predicted_tempo | -0.00010 | -0.00016 | -0.00035 | -0.00061 | 0.0080 |
| total | eb_foul_x_pace | -0.00005 | -0.00009 | -0.00015 | -0.00031 | 0.1796 |
| total | eb_ft_miss_x_fta | -0.00009 | -0.00005 | -0.00024 | -0.00020 | 0.0639 |
| total | eb_foul_x_ft_tempo | -0.00005 | -0.00010 | -0.00011 | -0.00034 | 0.1158 |
| total | roll_fta_allowed_avg | -0.00004 | -0.00008 | -0.00011 | -0.00027 | 0.2515 |
| spread | b2b_any | -0.00004 | -0.00007 | -0.00011 | -0.00028 | 0.0679 |
| total | eb_ft_pct_avg | -0.00007 | -0.00003 | -0.00017 | -0.00018 | 0.3593 |
| total | eb_three_pa_rate_avg | -0.00003 | -0.00015 | -0.00007 | -0.00049 | 0.0200 |
| spread | eb_fta_allowed_avg | -0.00003 | -0.00010 | -0.00016 | -0.00034 | 0.0040 |
| total | roll_starter_fouls_p40_avg | -0.00003 | -0.00010 | -0.00007 | -0.00031 | 0.0838 |
- candidates tested=132, both-fold negative-Brier=44.

## 12. Frozen Evaluator / Blind Recompute
- frozen_evaluator: {"preds_rows": 12040, "variant": "F3_NCAAB_BENCH_T_YES_all", "guidance": "F3 all mapped real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee", "metrics": {"n": 12040, "brier": 0.12965603417243132, "brier_model": 0.12965603417243132, "brier_market": 0.11834153654485051, "brier_skill_vs_market": -0.09560884502537026, "log_loss": 0.42414466887571084, "ece_10bin": 0.05026521075342304, "roi_pre_fee": -0.09617521796715002, "roi_post_fee": -0.13645075318766492, "hit_rate": 0.39327242524916944, "p_value_roi_post_fee_le0": 0.9995002498750625}}
- blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 12040, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 12040, "claimed": 12040.0, "units": "count", "recomputed": 12040, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.12965603417243132, "claimed": 0.12965603417243132, "units": "fraction", "recomputed": 0.12965603417243132, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.42414466887571084, "claimed": 0.42414466887571084, "units": "fraction", "recomputed": 0.42414466887571084, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.13645075318766492, "claimed": -0.13645075318766492, "units": "fraction", "recomputed": -0.13645075318766492, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 12040, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.39327242524916944, "hit_rate_wilson95": [0.3845825301488417, 0.4020304032090798], "prob_source": "p_model", "n_prob": 12040, "brier": 0.12965603417243132, "log_loss": 0.42414466887571084, "ece_10bin": 0.05026521075342304, "brier_model": 0.12965603417243132, "brier_market": 0.11834153654485051, "brier_skill_vs_market": -0.09560884502537026, "log_loss_market": 0.38457859129891503, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 12040, "fees_total_usd": 561.5400000000001, "capital_pre_fee_usd": 12040.0, "pnl_pre_fee_usd": -1157.9496243244862, "pnl_post_fee_usd": -1719.489624324487, "roi_pre_fee": -0.09617521796715002, "roi_post_fee": -0.13645075318766492, "roi_one_contract_pre_fee": -0.03082726619603285, "roi_one_contract_post_fee": -0.06221467856838705, "roi_post_fee_boot95_row": [-0.17820404748715507, -0.09897126153242947], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.20613099414742334, -0.06974783353383965], "cluster_col": "gid", "n_clusters": 642, "n_effective_cluster": 608.9697702945674, "p_value_roi_post_fee_le0": 1.0, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 13. Gates, Why & Next
- **Verdict:** `NO EDGE`.
- **Why:** No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at BH q<=0.05 and/or no positive post-fee real-ask F3 taker ROI with both gid+ET-date CIs >0; maker shadow cache covers <15 ET dates so maker is diagnostic only.
- **Nearest historical cells:** total|F2|M_BENCH_T dBrier=-0.00014 p=0.0010 q=0.0100; spread|F2|M_BENCH_T dBrier=-0.00012 p=0.0010 q=0.0100; spread|F2|M_BENCH_RESID_LOGIT dBrier=-0.00002 p=0.3468 q=0.4624; total|F1|M_BENCH_RESID_LOGIT dBrier=-0.00000 p=0.9935 q=0.9935.
- **Nearest F3 taker arms:** F3_ROI|NCAAB|total|M_BENCH_RESID_LOGIT|edge_alt_eb_inter n=1295 ROI=-5.1335% p=0.2029 q=0.2899; F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt_eb_inter n=822 ROI=-5.2803% p=0.1899 q=0.2899; F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt_eb_inter n=852 ROI=-5.5452% p=0.1579 q=0.2632; F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt n=2562 ROI=-5.6241% p=0.0070 q=0.0140; F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt n=2640 ROI=-6.0748% p=0.0040 q=0.0114.
- **Next hypothesis:** No coach-id table exists locally, so team_id continuity is the coach proxy; if a coach table is added, test coach-change discontinuity in EB rotation entropy with half-season (1H/2H) player foul-trouble states from play-by-play, and re-test a forward shadow-fill maker arm once shadow cache includes 20+ ET dates of NCAAB total/spread quotes.
- **Limitations:** Coach is proxied by team_id continuity across seasons (no coach field in local cbb parquets). Rotation features are causal EB-shrunk team-game box metrics (strictly prior games + strictly prior seasons, variance-component k estimated from prior seasons only) and team z-scalers are fit on training folds only; historical F1/F2 gate uses closing-line-centered alt-rung grids (real-vig closing lines), while F3 ROI uses real Kalshi asks with exact ceil fees; maker shadow cache <15 ET dates and no live wiring. Creative t2735u sweep is exploratory diagnostics excluded from formal multiplicity/gate.
- **Artifacts:** script `fbq578_feat_ncaab_coach_rotation_entropy_foul_whistle_micro.py`, JSON `fbq578_feat_ncaab_coach_rotation_entropy_foul_whistle_micro.json`, MD `fbq578_feat_ncaab_coach_rotation_entropy_foul_whistle_micro.md` (runtime 87.5s).
