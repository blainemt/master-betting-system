# FBQ-553: NCAAB Thin-Bench (<=7-Man Rotation) x High-Foul-Draw Opponent -> Late-Game Margin Blowout & Alt-Total Foul-Game Spike

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=True matched_spec=False (0 specs); F3 ROI both-cluster pass=False (both=0); maker shadow dates=10 (<15 diagnostic only)
- **Multiplicity:** formal tests=20 (with p=20); BH<=0.05=10; Holm<=0.05=6; family BH<=0.05=10
- **F3 coverage:** quote_time_log unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled dates=22; mapped legs=12,040; Nov 28-29 excluded (n=0); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** fs_parlay_legs NCAAB price sources={"book_game_contract": 68286}; translated_main_fair rows used=0; SQLite opened=none; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/player_box_*.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `fs_ncaab_features.parquet`, `fs_parlay_legs.parquet` (audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; no SQLite opened.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.
- Historical games: {"2023-24": 5443, "2024-25": 5761, "2025-26": 5703}; F3 2026-27 games=2757; OT rate hist=0.0577; thin-bench (rot10<=7) rate hist=0.1751, 2026-27=0.0614.
- Real-vig audit: Historical F1/F2 use real-vig book closing lines from data/cbb/closing_lines.parquet (median over books, vig audited); banned translated_main_fair rows used=0; no SQLite opened.
- F3 outcome mapping: {"n_gks": 646, "n_games": 642, "n_mapped": 646, "match_score_min_kept": 1.3, "outcome_agreement_all": 1.0, "outcome_agreement_total": 1.0, "outcome_agreement_spread": 1.0, "n_legs_kept": 12040, "n_dates": 17, "n_alt": 10711}

## 2. Pre-Registered Model & Formal Test Battery
- `B1_market_close`: constant symmetric Student-t centered at the real-vig closing line (mu=0 residual, fitted sigma/df) for F1/F2; F3 market baseline is the real Kalshi yes ask.
- Primary index `Z_primary`: causal 10-game player-box rolling thin-bench score (rot10, -bench_share, top7_share, -nused) and foul-trouble score (starter_fouls_p40, starters_4fouls_rate, top5_fouls_p40), each z-scored on training fold only, multiplied by opponent causal foul-draw z (FTA/FGA). `Z_TOTAL` = mean exposure of both teams; `Z_HOME_ADV` = away minus home exposure.
- `M_BENCH_T`: `y_resid ~ t(mu=b*Z, sigma=exp(a0+a1*Z), nu)`; `M_BENCH_RESID_LOGIT`: `logit(p)=logit(p_B1)+b0+b1*Z+b2*Z*sign(delta)*I(|delta|>=8)`.
- Formal tests=8 historical OOS joint Brier+LogLoss (2 models x 2 markets x 2 folds) + 12 F3 real-ask taker ROI cells (2 models x 2 markets x 3 policies: edge_alt, edge_all, edge_alt_thin_ftr; exact ceil taker fees; spread<=0.05). BH/Holm across all formal cells.

## 3. Final Model Parameters (fit 2023-24..2025-26)
| mkt | n_train | B1_sig | B1_df | a0 | a1 | b | df | logit_b0 | logit_b1 | logit_b2 |
|---|---|---|---|---|---|---|---|---|---|---|
| total | 16907 | 14.50 | 7.52 | 2.734 | -0.004 | -0.149 | 15.10 | 0.0421 | -0.0166 | -0.0067 |
| spread | 16907 | 9.91 | 7.54 | 2.377 | 0.006 | 0.007 | 26.28 | -0.0050 | 0.0015 | 0.0141 |

## 4. Historical OOS Results vs B1_market_close (F1/F2)
| mkt | fold | n_test | T_dBrier | T_dLogLoss | T_p | LOGIT_dBrier | LOGIT_dLogLoss | LOGIT_p |
|---|---|---|---|---|---|---|---|---|
| total | F1 | 5761 | 0.00002 | 0.00006 | 0.5257 | 0.00001 | -0.00003 | 0.9625 |
| spread | F1 | 5761 | -0.00001 | -0.00003 | 0.8306 | 0.00000 | 0.00002 | 0.8536 |
| total | F2 | 5703 | -0.00011 | -0.00035 | 0.0010 | 0.00007 | 0.00006 | 0.7766 |
| spread | F2 | 5703 | -0.00010 | -0.00032 | 0.0030 | 0.00001 | 0.00003 | 0.2769 |

## 5. Historical OOS Test Detail (clustered 95% CIs)
| mkt | fold | model | dBrier | CI_gid | CI_date | dLL | CI_LL_gid | p | q_BH | q_Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| total | F1 | M_BENCH_T | 0.00002 | [-0.00003, 0.00007] | [-0.00003, 0.00007] | 0.00006 | [-0.00009, 0.00021] | 0.5257 | 0.7511 | 0.9795 |
| total | F1 | M_BENCH_RESID_LOGIT | 0.00001 | [-0.00017, 0.00020] | [-0.00019, 0.00022] | -0.00003 | [-0.00053, 0.00047] | 0.9625 | 0.9625 | 1.0000 |
| spread | F1 | M_BENCH_T | -0.00001 | [-0.00006, 0.00005] | [-0.00007, 0.00005] | -0.00003 | [-0.00021, 0.00015] | 0.8306 | 0.9484 | 1.0000 |
| spread | F1 | M_BENCH_RESID_LOGIT | 0.00000 | [-0.00003, 0.00004] | [-0.00003, 0.00004] | 0.00002 | [-0.00008, 0.00013] | 0.8536 | 0.9484 | 0.0840 |
| total | F2 | M_BENCH_T | -0.00011 | [-0.00015, -0.00007] | [-0.00015, -0.00007] | -0.00035 | [-0.00047, -0.00023] | 0.0010 | 0.0067 | 1.0000 |
| total | F2 | M_BENCH_RESID_LOGIT | 0.00007 | [-0.00008, 0.00022] | [-0.00010, 0.00024] | 0.00006 | [-0.00034, 0.00047] | 0.7766 | 0.9484 | 0.0840 |
| spread | F2 | M_BENCH_T | -0.00010 | [-0.00015, -0.00004] | [-0.00016, -0.00004] | -0.00032 | [-0.00049, -0.00015] | 0.0030 | 0.0100 | 1.0000 |
| spread | F2 | M_BENCH_RESID_LOGIT | 0.00001 | [-0.00001, 0.00003] | [-0.00001, 0.00003] | 0.00003 | [-0.00003, 0.00010] | 0.2769 | 0.4259 | 0.0200 |

## 6. Alt-Tail ECE Diagnostics (descriptive only, not a gate qualifier)
| mkt | fold | cell | n | ECE_m | ECE_B1 | dECE | CI_gid | CI_date | p |
|---|---|---|---|---|---|---|---|---|---|
| total | F1 | delta>=+10 alt-OVER|M_BENCH_T | 46088 | 0.00288 | 0.00730 | -0.00442 | [-0.00445, 0.00345] | [-0.00445, 0.00396] | 0.2549 |
| total | F1 | delta>=+10 alt-OVER|M_BENCH_RESID_LOGIT | 46088 | 0.00128 | 0.00730 | -0.00602 | [-0.00847, 0.00763] | [-0.00848, 0.00783] | 0.4768 |
| spread | F1 | abs(delta)>=10 alt-blowout|M_BENCH_T | 92176 | 0.00380 | 0.00378 | 0.00002 | [-0.00175, 0.00144] | [-0.00195, 0.00110] | 0.9845 |
| spread | F1 | abs(delta)>=10 alt-blowout|M_BENCH_RESID_LOGIT | 92176 | 0.00397 | 0.00378 | 0.00020 | [-0.00020, 0.00050] | [-0.00018, 0.00047] | 0.2699 |
| total | F2 | delta>=+10 alt-OVER|M_BENCH_T | 45624 | 0.01910 | 0.02293 | -0.00383 | [-0.00384, -0.00382] | [-0.00385, -0.00381] | 0.0010 |
| total | F2 | delta>=+10 alt-OVER|M_BENCH_RESID_LOGIT | 45624 | 0.01634 | 0.02293 | -0.00659 | [-0.00660, -0.00658] | [-0.00661, -0.00657] | 0.0010 |
| spread | F2 | abs(delta)>=10 alt-blowout|M_BENCH_T | 91248 | 0.00226 | 0.00448 | -0.00222 | [-0.00285, 0.00000] | [-0.00284, -0.00000] | 0.0520 |
| spread | F2 | abs(delta)>=10 alt-blowout|M_BENCH_RESID_LOGIT | 91248 | 0.00474 | 0.00448 | 0.00026 | [-0.00027, 0.00038] | [-0.00027, 0.00046] | 0.6277 |

## 7. F3 Real-Ask Scoring Diagnostics (descriptive)
| mkt | pop | model | n | n_gk | n_dates | Brier_mkt | Brier_model | dBrier | dLogLoss |
|---|---|---|---|---|---|---|---|---|---|
| total | all | M_BENCH_T | 6530 | 634 | 17 | 0.1277 | 0.1406 | 0.01287 | 0.04179 |
| total | alt | M_BENCH_T | 5881 | 632 | 17 | 0.1182 | 0.1285 | 0.01033 | 0.03811 |
| total | all | M_BENCH_RESID_LOGIT | 6530 | 634 | 17 | 0.1277 | 0.1399 | 0.01219 | 0.03918 |
| total | alt | M_BENCH_RESID_LOGIT | 5881 | 632 | 17 | 0.1182 | 0.1278 | 0.00961 | 0.03528 |
| spread | all | M_BENCH_T | 5510 | 642 | 17 | 0.1072 | 0.1168 | 0.00957 | 0.03698 |
| spread | alt | M_BENCH_T | 4830 | 634 | 17 | 0.0917 | 0.0980 | 0.00632 | 0.03247 |
| spread | all | M_BENCH_RESID_LOGIT | 5510 | 642 | 17 | 0.1072 | 0.1163 | 0.00915 | 0.03403 |
| spread | alt | M_BENCH_RESID_LOGIT | 4830 | 634 | 17 | 0.0917 | 0.0975 | 0.00586 | 0.02914 |

## 8. F3 Real-Ask Taker ROI Arms (exact ceil taker fee, spread<=0.05)
| mkt | model | policy | n | gids | dates | avg_px | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| total | M_BENCH_T | edge_alt | 4440 | 566 | 17 | 0.467 | 0.445 | -7.3761% | [-11.60%, -3.21%] | [-10.49%, -3.79%] | 0.0080 |
| total | M_BENCH_T | edge_all | 5004 | 573 | 17 | 0.453 | 0.430 | -8.0135% | [-12.43%, -3.33%] | [-11.63%, -3.93%] | 0.0080 |
| total | M_BENCH_T | edge_alt_thin_ftr | 108 | 13 | 7 | 0.421 | 0.315 | -27.5053% | [-55.64%, +3.75%] | [-55.82%, +4.75%] | 0.1849 |
| total | M_BENCH_RESID_LOGIT | edge_alt | 4316 | 563 | 17 | 0.470 | 0.447 | -7.5459% | [-11.86%, -3.27%] | [-10.37%, -4.39%] | 0.0067 |
| total | M_BENCH_RESID_LOGIT | edge_all | 4875 | 573 | 17 | 0.455 | 0.431 | -8.2617% | [-12.98%, -3.47%] | [-11.30%, -4.60%] | 0.0067 |
| total | M_BENCH_RESID_LOGIT | edge_alt_thin_ftr | 106 | 13 | 7 | 0.419 | 0.311 | -27.9790% | [-56.65%, +1.56%] | [-58.49%, +4.75%] | 0.1781 |
| spread | M_BENCH_T | edge_alt | 2641 | 567 | 17 | 0.487 | 0.470 | -5.9504% | [-9.72%, -2.01%] | [-8.85%, -3.16%] | 0.0140 |
| spread | M_BENCH_T | edge_all | 3180 | 589 | 17 | 0.463 | 0.445 | -6.6536% | [-11.07%, -2.36%] | [-9.86%, -3.40%] | 0.0114 |
| spread | M_BENCH_T | edge_alt_thin_ftr | 69 | 13 | 7 | 0.506 | 0.507 | -2.1800% | [-29.47%, +27.99%] | [-30.95%, +29.60%] | 0.9595 |
| spread | M_BENCH_RESID_LOGIT | edge_alt | 2558 | 573 | 17 | 0.485 | 0.470 | -5.5567% | [-9.52%, -1.67%] | [-8.80%, -2.51%] | 0.0140 |
| spread | M_BENCH_RESID_LOGIT | edge_all | 3095 | 594 | 17 | 0.460 | 0.444 | -6.4765% | [-11.05%, -2.12%] | [-9.92%, -2.88%] | 0.0125 |
| spread | M_BENCH_RESID_LOGIT | edge_alt_thin_ftr | 69 | 13 | 7 | 0.502 | 0.493 | -4.3062% | [-32.24%, +25.00%] | [-28.64%, +23.49%] | 0.9484 |

## 9. Maker Fill-Conditional Simulation (shadow cache <15 ET dates = diagnostic only)
| arm | n | matched | fills_bid | fill_rate | y_fill | y_all | AS_bid | roi_bid | fills_1c | AS_1c | roi_1c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F3_ROI|NCAAB|total|M_BENCH_T|edge_alt | 4440 | 389 | 32 | 0.082 | 0.219 | 0.427 | -0.2080 | -37.9433% | 74 | -0.0889 | -21.0859% |
| F3_ROI|NCAAB|total|M_BENCH_T|edge_all | 5004 | 546 | 59 | 0.108 | 0.271 | 0.394 | -0.1226 | -27.4047% | 121 | -0.0715 | -21.4502% |
| F3_ROI|NCAAB|total|M_BENCH_T|edge_alt_thin_ftr | 108 | 9 | None | - | - | - | - | - | None | - | - |
| F3_ROI|NCAAB|total|M_BENCH_RESID_LOGIT|edge_alt | 4316 | 375 | 30 | 0.080 | 0.233 | 0.440 | -0.2067 | -34.0866% | 70 | -0.0829 | -19.1462% |
| F3_ROI|NCAAB|total|M_BENCH_RESID_LOGIT|edge_all | 4875 | 527 | 56 | 0.106 | 0.268 | 0.402 | -0.1344 | -28.2983% | 116 | -0.0747 | -21.5362% |
| F3_ROI|NCAAB|total|M_BENCH_RESID_LOGIT|edge_alt_thin_ftr | 106 | 9 | None | - | - | - | - | - | None | - | - |
| F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt | 2641 | 333 | 35 | 0.105 | 0.800 | 0.529 | 0.2715 | +45.3036% | 82 | 0.1422 | +22.6037% |
| F3_ROI|NCAAB|spread|M_BENCH_T|edge_all | 3180 | 526 | 59 | 0.112 | 0.695 | 0.460 | 0.2348 | +42.8571% | 118 | 0.1501 | +22.3449% |
| F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt_thin_ftr | 69 | 9 | None | - | - | - | - | - | None | - | - |
| F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt | 2558 | 336 | 39 | 0.116 | 0.795 | 0.551 | 0.2443 | +35.3712% | 83 | 0.1362 | +19.8738% |
| F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_all | 3095 | 532 | 65 | 0.122 | 0.677 | 0.470 | 0.2070 | +32.2513% | 121 | 0.1416 | +18.4379% |
| F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt_thin_ftr | 69 | 10 | None | - | - | - | - | - | None | - | - |
- Shadow cache rows=9989, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'] (10 ET dates, <15 => diagnostic only).

## 10. Mechanism 2x2 (ALL_HIST descriptive: thin-bench x high opp FTR)
| thin_bench | high_opp_ftr | n | mean_tot_resid | sd_tot_resid | mean_abs_mar_resid | blowout15_rate | ot_rate | mean_fta_rate |
|---|---|---|---|---|---|---|---|---|
| False | False | 6692 | 0.772 | 16.631 | 8.940 | 0.3143 | 0.0563 | 0.3047 |
| False | True | 6886 | 0.442 | 16.587 | 8.756 | 0.3132 | 0.0594 | 0.3888 |
| True | False | 1538 | 0.260 | 16.004 | 8.774 | 0.2731 | 0.0611 | 0.3039 |
| True | True | 1344 | 1.503 | 16.202 | 8.744 | 0.2857 | 0.0588 | 0.3876 |

## 11. Creative t2735u Sweep (exploratory, no-claim, B=500 gid/date bootstrap)
| mkt | candidate | F1_dBrier | F2_dBrier | F1_dLL | F2_dLL | best_p_min |
|---|---|---|---|---|---|---|
| total | fta_allowed_avg | -0.00004 | -0.00008 | -0.00011 | -0.00027 | 0.1876 |
| spread | b2b_any | -0.00004 | -0.00007 | -0.00011 | -0.00028 | 0.1038 |
| spread | thin_x_ftr_abs_spread | -0.00004 | -0.00012 | -0.00012 | -0.00039 | 0.0040 |
| total | starter_fouls_p40_avg | -0.00003 | -0.00010 | -0.00007 | -0.00031 | 0.0679 |
| total | pace_avg | -0.00002 | -0.00012 | -0.00010 | -0.00047 | 0.0200 |
| spread | thin_x_ftr_max | -0.00002 | -0.00012 | -0.00008 | -0.00039 | 0.0080 |
| spread | thin_any | -0.00002 | -0.00012 | -0.00007 | -0.00040 | 0.0040 |
| spread | thin_x_ftr_pace | -0.00002 | -0.00011 | -0.00007 | -0.00038 | 0.0040 |
| spread | thin_x_ftr_x_rot | -0.00002 | -0.00011 | -0.00007 | -0.00038 | 0.0040 |
| spread | thin_x_ftr | -0.00001 | -0.00011 | -0.00007 | -0.00038 | 0.0040 |
| spread | bench_share_min | -0.00001 | -0.00016 | -0.00004 | -0.00051 | 0.0080 |
| spread | thin_both | -0.00001 | -0.00009 | -0.00005 | -0.00030 | 0.0040 |
- candidates tested=72, both-fold negative-Brier=20.

## 12. Frozen Evaluator / Blind Recompute
- frozen_evaluator: {"preds_rows": 12040, "variant": "F3_NCAAB_BENCH_T_YES_all", "guidance": "F3 all mapped real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee", "metrics": {"n": 12040, "brier": 0.12970107627430555, "brier_model": 0.12970107627430555, "brier_market": 0.11834153654485051, "brier_skill_vs_market": -0.09598945612092735, "log_loss": 0.4241651662146963, "ece_10bin": 0.04666785901074702, "roi_pre_fee": -0.09617521796715002, "roi_post_fee": -0.1364507531876649, "hit_rate": 0.39327242524916944, "p_value_roi_post_fee_le0": 1.0}}
- blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 12040, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 12040, "claimed": 12040.0, "units": "count", "recomputed": 12040, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.12970107627430555, "claimed": 0.12970107627430555, "units": "fraction", "recomputed": 0.12970107627430555, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.4241651662146963, "claimed": 0.4241651662146963, "units": "fraction", "recomputed": 0.4241651662146963, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.1364507531876649, "claimed": -0.1364507531876649, "units": "fraction", "recomputed": -0.1364507531876649, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 12040, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.39327242524916944, "hit_rate_wilson95": [0.3845825301488417, 0.4020304032090798], "prob_source": "p_model", "n_prob": 12040, "brier": 0.12970107627430555, "log_loss": 0.4241651662146963, "ece_10bin": 0.04666785901074702, "brier_model": 0.12970107627430555, "brier_market": 0.11834153654485051, "brier_skill_vs_market": -0.09598945612092735, "log_loss_market": 0.384578591298915, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 12040, "fees_total_usd": 561.5400000000001, "capital_pre_fee_usd": 12040.0, "pnl_pre_fee_usd": -1157.9496243244862, "pnl_post_fee_usd": -1719.4896243244868, "roi_pre_fee": -0.09617521796715002, "roi_post_fee": -0.1364507531876649, "roi_one_contract_pre_fee": -0.03082726619603284, "roi_one_contract_post_fee": -0.06221467856838705, "roi_post_fee_boot95_row": [-0.1729881903813876, -0.09927337280525117], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.19973772255469754, -0.07026455436382263], "cluster_col": "gid", "n_clusters": 642, "n_effective_cluster": 608.9697702945674, "p_value_roi_post_fee_le0": 1.0, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 13. Gates, Why & Next
- **Verdict:** `NO EDGE`.
- **Why:** No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at BH q<=0.05 and/or no positive post-fee real-ask F3 taker ROI with both gid+ET-date CIs >0; maker shadow cache covers 10 ET dates (<15) so maker is diagnostic only.
- **Nearest historical cells:** total|F2|M_BENCH_T dBrier=-0.00011 p=0.0010 q=0.0067; spread|F2|M_BENCH_T dBrier=-0.00010 p=0.0030 q=0.0100; spread|F1|M_BENCH_T dBrier=-0.00001 p=0.8306 q=0.9484; spread|F1|M_BENCH_RESID_LOGIT dBrier=0.00000 p=0.8536 q=0.9484.
- **Nearest F3 taker arms:** F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt_thin_ftr n=69 ROI=-2.1800% p=0.9115 q=0.9595; F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt_thin_ftr n=69 ROI=-4.3062% p=0.8036 q=0.9484; F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_alt n=2558 ROI=-5.5567% p=0.0070 q=0.0140; F3_ROI|NCAAB|spread|M_BENCH_T|edge_alt n=2641 ROI=-5.9504% p=0.0070 q=0.0140; F3_ROI|NCAAB|spread|M_BENCH_RESID_LOGIT|edge_all n=3095 ROI=-6.4765% p=0.0050 q=0.0125.
- **Next hypothesis:** Test quarter-level (1H/2H) player foul-trouble states from play-by-play after 2026-27 PBP is captured, and test a forward shadow-fill maker arm once shadow cache includes 20+ ET dates of NCAAB total/spread quotes.
- **Limitations:** Rotation features use causal 10-game player-box rolling priors (within season, strictly prior games) standardized on training folds only; historical F1/F2 gate uses closing-line-centered alt-rung grids (real-vig closing lines), while F3 ROI uses real Kalshi asks with exact ceil fees; maker shadow cache <15 ET dates and no live wiring. Creative t2735u sweep is exploratory diagnostics excluded from formal multiplicity/gate.
- **Artifacts:** script `fbq553_ncaab_foul_trouble_thin_bench_7man_rotation_collapse.py`, JSON `fbq553_ncaab_foul_trouble_thin_bench_7man_rotation_collapse.json`, MD `fbq553_ncaab_foul_trouble_thin_bench_7man_rotation_collapse.md` (runtime 71.7s).
