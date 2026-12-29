# FBQ-577: Two-Regime Endgame Intentional-Foul Jump Mixture (Skellam Margin + T-2:00 Foul-Game Points) for NCAAB Alt-Totals & Alt-Spreads

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=True matched_spec=False (0 specs); alt-tail ECE (diagnostic only) pass=True (1 tests); F3 ROI both-cluster pass=False (both=0); maker shadow dates=10 (<15 diagnostic only)
- **Multiplicity:** formal tests=16 (with p=16); BH<=0.05=6; Holm<=0.05=3; family BH<=0.05=5
- **F3 coverage:** quote_time_log unique legs=65,481, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,799, settled dates=22; mapped legs=12,040; Nov 28-29 excluded (n=0); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** fs_parlay_legs NCAAB price sources={"book_game_contract": 68286}; translated_main_fair rows used=0; SQLite opened=none; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/player_box_*.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `fs_parlay_legs.parquet` (audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; no SQLite opened.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.
- Historical games: {"2023-24": 5443, "2024-25": 5761, "2025-26": 5703}; F3 2026-27 games=2757; OT rate hist=0.0577; close8 (|spread|<=8) rate hist=0.6182; mean FT%=0.7157; mean rotation (rot10)=8.03.
- Real-vig audit: Historical F1/F2 use real-vig book closing lines from data/cbb/closing_lines.parquet (median over books, vig audited); banned translated_main_fair rows used=0; no SQLite opened.
- F3 outcome mapping: {"n_gks": 646, "n_games": 642, "n_mapped": 646, "match_score_min_kept": 1.3, "outcome_agreement_all": 1.0, "outcome_agreement_total": 1.0, "outcome_agreement_spread": 1.0, "n_legs_kept": 12040, "n_dates": 17, "n_alt": 10711}

## 2. Pre-Registered Two-Regime Foul-Jump Equation & 16-Test Battery
- `B1_market_close`: constant symmetric Student-t centered at the real-vig closing line (`y_resid = t(0, sigma_b1, nu_b1)`); F3 market baseline is the real Kalshi yes ask.
- `M_FOUL_TMIX`: `f(y_i) = (1-w_i) t(y_i; 0, s0, nu0) + w_i t(y_i; mu_i, s1, nu1)`, with `j_i = 6 + 8*sigmoid(d0 + d1*FT_z + d2*Depth_z)` in [6,14] pts; total `mu_i = j_i`; spread `mu_i = -sign(spread_line_i)*0.3*j_i` (favorite-directed).
- `M_FOUL_SKELLAM` (primary): spread margin ~ `(1-w) Skellam(e_i; tau0) + w Skellam(e_i+mu_i; tau1)` with `e_i = -spread_line_i`, `lambda1 = max(e,0)+tau`, `lambda2 = max(-e,0)+tau`; total ~ `(1-w) t(y; 0, s0, nu0) + w*sum_{k=6..14} q_k(j_i) t(y-k; 0, s1, nu1)` with truncated Gaussian weights `q_k(j)` around `j_i`.
- Regime weight `w_i = sigmoid(G_i gamma)`, `G = [1, close8, FT_z, Depth_z, close8*FT_z, close8*Depth_z, FTR_z, Pace_z]`; `close8 = I(|spread_line|<=8)` is the pregame proxy for a 1-8 margin at T-2:00; FT% and bench depth (rot10) scale the jump; all causal 10-game priors are z-scored on the training fold only.
- 16 formal tests: 8 historical OOS joint Brier+LogLoss IUT (2 models x 2 markets x 2 folds), 4 pooled alt-tail ECE diagnostics (2 models x 2 markets), 4 F3 real-ask taker ROI cells (2 models x 2 markets, edge>=0.01 on alt legs, exact ceil taker fee). BH/Holm across all 16.

## 3. Final Model Parameters (fit 2023-24..2025-26)
| mkt | model | n_train | B1_sig | B1_df | s0 | nu0 | s1 | nu1 | tau0 | tau1 | gamma | delta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| total | M_FOUL_TMIX | 16907 | 14.50 | 7.52 | 15.25 | 100.0 | 23.37 | 100.0 | - | - | -2.79,0.25,0.39,-0.09,-0.29,0.10,-0.14,0.26 | 6.00,2.16,-0.60 |
| total | M_FOUL_SKELLAM | 16907 | 14.50 | 7.52 | 15.23 | 100.0 | 23.37 | 100.0 | - | - | -2.72,0.25,0.38,-0.10,-0.28,0.11,-0.13,0.26 | 6.00,2.32,-0.39 |
| spread | M_FOUL_TMIX | 16907 | 9.91 | 7.54 | 10.62 | 33.4 | 14.67 | 100.0 | - | - | -2.32,-3.29,-0.01,-0.25,1.90,1.16,-0.22,0.55 | 0.98,0.48,-6.00 |
| spread | M_FOUL_SKELLAM | 16907 | 9.91 | 7.54 | - | - | - | - | 54.0 | 128.7 | -2.93,0.06,-0.02,-0.37,0.34,0.64,-0.32,0.50 | -6.00,1.61,-1.97 |

## 4. Historical OOS Results vs B1_market_close (F1/F2)
| mkt | fold | model | n_test | dBrier | CI_Brier_gid | dLogLoss | CI_LL_gid | p_joint | w_mean | j_mean |
|---|---|---|---|---|---|---|---|---|---|---|
| total | F1 | M_FOUL_TMIX | 5761 | 0.00010 | [-0.00020, 0.00038] | 0.00019 | [-0.00061, 0.00103] | 0.6587 | 0.081 | 13.64 |
| total | F1 | M_FOUL_SKELLAM | 5761 | 0.00010 | [-0.00018, 0.00037] | 0.00018 | [-0.00065, 0.00100] | 0.6797 | 0.087 | 13.57 |
| spread | F1 | M_FOUL_TMIX | 5761 | 0.00011 | [-0.00002, 0.00023] | 0.00025 | [-0.00020, 0.00065] | 0.2839 | 0.082 | 8.55 |
| spread | F1 | M_FOUL_SKELLAM | 5761 | 0.00005 | [-0.00008, 0.00017] | 0.00001 | [-0.00044, 0.00047] | 0.9375 | 0.049 | 11.71 |
| total | F2 | M_FOUL_TMIX | 5703 | 0.00004 | [-0.00019, 0.00027] | -0.00009 | [-0.00085, 0.00063] | 0.8126 | 0.073 | 13.76 |
| total | F2 | M_FOUL_SKELLAM | 5703 | 0.00004 | [-0.00021, 0.00029] | -0.00009 | [-0.00080, 0.00065] | 0.8486 | 0.077 | 13.74 |
| spread | F2 | M_FOUL_TMIX | 5703 | -0.00007 | [-0.00017, 0.00003] | -0.00039 | [-0.00078, -0.00001] | 0.2609 | 0.049 | 13.10 |
| spread | F2 | M_FOUL_SKELLAM | 5703 | -0.00015 | [-0.00025, -0.00004] | -0.00065 | [-0.00110, -0.00022] | 0.0130 | 0.035 | 13.00 |

## 5. Historical OOS Test Detail (clustered 95% CIs)
| mkt | fold | model | dBrier | CI_gid | CI_date | dLL | CI_LL_gid | p | q_BH | q_Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| total | F1 | M_FOUL_TMIX | 0.00010 | [-0.00020, 0.00038] | [-0.00020, 0.00040] | 0.00019 | [-0.00061, 0.00103] | 0.6587 | 0.8365 | 0.4198 |
| total | F1 | M_FOUL_SKELLAM | 0.00010 | [-0.00018, 0.00037] | [-0.00022, 0.00042] | 0.00018 | [-0.00065, 0.00100] | 0.6797 | 0.8365 | 0.0300 |
| spread | F1 | M_FOUL_TMIX | 0.00011 | [-0.00002, 0.00023] | [-0.00001, 0.00023] | 0.00025 | [-0.00020, 0.00065] | 0.2839 | 0.4129 | 0.4858 |
| spread | F1 | M_FOUL_SKELLAM | 0.00005 | [-0.00008, 0.00017] | [-0.00008, 0.00018] | 0.00001 | [-0.00044, 0.00047] | 0.9375 | 0.9375 | 0.0420 |
| total | F2 | M_FOUL_TMIX | 0.00004 | [-0.00019, 0.00027] | [-0.00024, 0.00028] | -0.00009 | [-0.00085, 0.00063] | 0.8126 | 0.9051 | 0.0160 |
| total | F2 | M_FOUL_SKELLAM | 0.00004 | [-0.00021, 0.00029] | [-0.00022, 0.00031] | -0.00009 | [-0.00080, 0.00065] | 0.8486 | 0.9051 | 0.0520 |
| spread | F2 | M_FOUL_TMIX | -0.00007 | [-0.00017, 0.00003] | [-0.00020, 0.00005] | -0.00039 | [-0.00078, -0.00001] | 0.2609 | 0.4129 | 0.0960 |
| spread | F2 | M_FOUL_SKELLAM | -0.00015 | [-0.00025, -0.00004] | [-0.00026, -0.00003] | -0.00065 | [-0.00110, -0.00022] | 0.0130 | 0.0346 | 1.0000 |

## 6. Alt-Tail ECE Diagnostics (descriptive only, not a gate qualifier)
| mkt | model | cell | n | ECE_m | ECE_B1 | dECE | CI_gid | CI_date | p |
|---|---|---|---|---|---|---|---|---|---|
| total | M_FOUL_TMIX | delta>=+10 alt-OVER | 91712 | 0.00431 | 0.01508 | -0.01076 | [-0.01700, -0.00069] | [-0.01709, 0.00037] | 0.0570 |
| spread | M_FOUL_TMIX | abs(spread_line)<=4 close | 93600 | 0.00396 | 0.00723 | -0.00327 | [-0.00403, -0.00061] | [-0.00406, -0.00055] | 0.0080 |
| total | M_FOUL_SKELLAM | delta>=+10 alt-OVER | 91712 | 0.00430 | 0.01508 | -0.01078 | [-0.01695, -0.00063] | [-0.01694, 0.00018] | 0.0540 |
| spread | M_FOUL_SKELLAM | abs(spread_line)<=4 close | 93600 | 0.00365 | 0.00723 | -0.00359 | [-0.00459, -0.00039] | [-0.00460, -0.00014] | 0.0420 |

## 7. F3 Real-Ask Scoring Diagnostics (descriptive)
| mkt | pop | model | n | n_gk | n_dates | Brier_mkt | Brier_model | dBrier | dLogLoss |
|---|---|---|---|---|---|---|---|---|---|
| total | all | M_FOUL_TMIX | 6530 | 634 | 17 | 0.1277 | 0.1405 | 0.01275 | 0.04214 |
| total | alt | M_FOUL_TMIX | 5881 | 632 | 17 | 0.1182 | 0.1284 | 0.01025 | 0.03861 |
| total | all | M_FOUL_SKELLAM | 6530 | 634 | 17 | 0.1277 | 0.1405 | 0.01274 | 0.04213 |
| total | alt | M_FOUL_SKELLAM | 5881 | 632 | 17 | 0.1182 | 0.1284 | 0.01025 | 0.03860 |
| spread | all | M_FOUL_TMIX | 5510 | 642 | 17 | 0.1072 | 0.1167 | 0.00952 | 0.03637 |
| spread | alt | M_FOUL_TMIX | 4830 | 634 | 17 | 0.0917 | 0.0979 | 0.00626 | 0.03178 |
| spread | all | M_FOUL_SKELLAM | 5510 | 642 | 17 | 0.1072 | 0.1169 | 0.00972 | 0.03739 |
| spread | alt | M_FOUL_SKELLAM | 4830 | 634 | 17 | 0.0917 | 0.0982 | 0.00650 | 0.03298 |

## 8. F3 Real-Ask Taker ROI Arms (exact ceil taker fee, spread<=0.05)
| mkt | model | policy | n | gids | dates | avg_px | hit | ROI | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| total | M_FOUL_TMIX | edge_alt | 4310 | 553 | 17 | 0.474 | 0.452 | -7.0958% | [-11.66%, -2.75%] | [-9.59%, -4.15%] | 0.0020 | 0.0160 |
| total | M_FOUL_SKELLAM | edge_alt | 4310 | 553 | 17 | 0.474 | 0.452 | -7.1286% | [-11.37%, -2.97%] | [-9.67%, -3.83%] | 0.0010 | 0.0160 |
| spread | M_FOUL_TMIX | edge_alt | 2628 | 559 | 17 | 0.482 | 0.465 | -5.9404% | [-9.66%, -2.24%] | [-9.04%, -2.81%] | 0.0040 | 0.0160 |
| spread | M_FOUL_SKELLAM | edge_alt | 2605 | 539 | 17 | 0.465 | 0.446 | -6.6547% | [-10.63%, -2.59%] | [-10.16%, -3.44%] | 0.0030 | 0.0160 |

## 9. Maker Fill-Conditional Simulation (shadow cache <15 ET dates = diagnostic only)
| arm | n | matched | fills_bid | fill_rate | y_fill | y_all | AS_bid | roi_bid | fills_1c | AS_1c | roi_1c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F3_ROI|NCAAB|total|M_FOUL_TMIX|edge_alt | 4310 | 360 | 32 | 0.089 | 0.219 | 0.442 | -0.2229 | -37.4441% | 68 | -0.1034 | -19.7208% |
| F3_ROI|NCAAB|total|M_FOUL_SKELLAM|edge_alt | 4310 | 360 | 32 | 0.089 | 0.219 | 0.442 | -0.2229 | -37.4441% | 68 | -0.1034 | -19.7208% |
| F3_ROI|NCAAB|spread|M_FOUL_TMIX|edge_alt | 2628 | 326 | 38 | 0.117 | 0.816 | 0.537 | 0.2790 | +45.6083% | 83 | 0.1499 | +25.1647% |
| F3_ROI|NCAAB|spread|M_FOUL_SKELLAM|edge_alt | 2605 | 320 | 34 | 0.106 | 0.794 | 0.509 | 0.2847 | +48.4332% | 75 | 0.1573 | +27.1618% |
- Shadow cache rows=9989, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'] (10 ET dates, <15 => diagnostic only).

## 10. Mechanism 2x2 (ALL_HIST descriptive, close8 x FT%/depth split)
| split | close8 | high | n | mean_tot_resid | sd_tot_resid | P(tot>=+10) | P(tot>=+14) | P(|mar|>=10) | ot_rate |
|---|---|---|---|---|---|---|---|---|---|
| ft_pct_high | False | False | 3404 | 0.600 | 16.189 | 0.2814 | 0.2021 | 0.3746 | 0.0361 |
| ft_pct_high | False | True | 3051 | 1.568 | 16.361 | 0.2812 | 0.2104 | 0.3589 | 0.0351 |
| ft_pct_high | True | False | 5273 | 0.519 | 16.685 | 0.2649 | 0.1942 | 0.3609 | 0.0719 |
| ft_pct_high | True | True | 5179 | 0.516 | 16.672 | 0.2659 | 0.1941 | 0.3613 | 0.0707 |
| depth_high | False | False | 3032 | 1.601 | 16.329 | 0.2985 | 0.2210 | 0.3684 | 0.0386 |
| depth_high | False | True | 3423 | 0.576 | 16.217 | 0.2661 | 0.1928 | 0.3661 | 0.0330 |
| depth_high | True | False | 5529 | 0.662 | 16.582 | 0.2664 | 0.1928 | 0.3621 | 0.0700 |
| depth_high | True | True | 4923 | 0.356 | 16.785 | 0.2643 | 0.1956 | 0.3599 | 0.0727 |

## 11. Frozen Evaluator / Blind Recompute
- frozen_evaluator: {"preds_rows": 12040, "variant": "F3_NCAAB_FOUL_MIX_SKELLAM_YES_all", "guidance": "F3 all mapped real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee", "metrics": {"n": 12040, "brier": 0.12969994, "brier_model": 0.12969994, "brier_market": 0.11834154, "brier_skill_vs_market": -0.09597983, "log_loss": 0.42453935, "ece_10bin": 0.05183135, "roi_pre_fee": -0.09617522, "roi_post_fee": -0.13645075, "hit_rate": 0.39327243, "p_value_roi_post_fee_le0": 1.0}}
- blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 12040, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 12040, "claimed": 12040.0, "units": "count", "recomputed": 12040, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.12969994, "claimed": 0.12969994, "units": "fraction", "recomputed": 0.12969994, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.42453935, "claimed": 0.42453935, "units": "fraction", "recomputed": 0.42453935, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.13645075, "claimed": -0.13645075, "units": "fraction", "recomputed": -0.13645075, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 12040, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.39327243, "hit_rate_wilson95": [0.38458253, 0.4020304], "prob_source": "p_model", "n_prob": 12040, "brier": 0.12969994, "log_loss": 0.42453935, "ece_10bin": 0.05183135, "brier_model": 0.12969994, "brier_market": 0.11834154, "brier_skill_vs_market": -0.09597983, "log_loss_market": 0.38457859, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 12040, "fees_total_usd": 561.54, "capital_pre_fee_usd": 12040.0, "pnl_pre_fee_usd": -1157.94962432, "pnl_post_fee_usd": -1719.48962432, "roi_pre_fee": -0.09617522, "roi_post_fee": -0.13645075, "roi_one_contract_pre_fee": -0.03082727, "roi_one_contract_post_fee": -0.06221468, "roi_post_fee_boot95_row": [-0.17406836, -0.10011081], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.19531514, -0.06579316], "cluster_col": "gid", "n_clusters": 642, "n_effective_cluster": 608.96977029, "p_value_roi_post_fee_le0": 1.0, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 12. Gates, Why & Next
- **Verdict:** `NO EDGE`.
- **Why:** No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close reached BH q<=0.05 and/or no positive post-fee real-ask F3 taker ROI passed both gid and ET-date 95% CIs >0 with BH q<=0.05. Maker shadow cache covers 10 ET dates (<15), so maker fill-conditional results are diagnostic only. Nearest F3 taker arms=[{"id": "F3_ROI|NCAAB|spread|M_FOUL_TMIX|edge_alt", "n": 2628, "roi": -0.0594, "ci_gid": [-0.09660090433776286, -0.022416793545888238], "ci_date": [-0.09044154658531041, -0.028100895541986793], "q_bh": 0.015992003998001}, {"id": "F3_ROI|NCAAB|spread|M_FOUL_SKELLAM|edge_alt", "n": 2605, "roi": -0.0665, "ci_gid": [-0.10633349810034264, -0.02586533394520289], "ci_date": [-0.101596836014798, -0.0343539482436682], "q_bh": 0.015992003998001}, {"id": "F3_ROI|NCAAB|total|M_FOUL_TMIX|edge_alt", "n": 4310, "roi": -0.071, "ci_gid": [-0.11658071466928334, -0.02749191167818938], "ci_date": [-0.09585674708011611, -0.04145858139057809], "q_bh": 0.015992003998001}, {"id": "F3_ROI|NCAAB|total|M_FOUL_SKELLAM|edge_alt", "n": 4310, "roi": -0.0713, "ci_gid": [-0.11373878090251911, -0.029714979717337903], "ci_date": [-0.09665884342566904, -0.03826906665081152], "q_bh": 0.015992003998001}].
- **Nearest historical cells:** spread|F2|M_FOUL_SKELLAM dBrier=-0.00015 p=0.0130 q=0.0346; spread|F2|M_FOUL_TMIX dBrier=-0.00007 p=0.2609 q=0.4129; total|F2|M_FOUL_TMIX dBrier=0.00004 p=0.8126 q=0.9051; total|F2|M_FOUL_SKELLAM dBrier=0.00004 p=0.8486 q=0.9051.
- **Next hypothesis:** Capture NCAAB play-by-play T-2:00 margin/foul/FT states so regime membership can be observed instead of proxied by pregame close8, and run a forward shadow-fill maker arm once the shadow cache includes 20+ ET dates of NCAAB total/spread quotes.
- **Limitations:** Regime gate uses pregame causal 10-game rolling team-box/player-box priors (FT%, rotation depth, FTA rate, pace) z-scored on training folds only; T-2:00 margin 1-8 is proxied by the closing line |spread|<=8 because no NCAAB play-by-play data exists locally. Historical F1/F2 gate uses closing-line-centered alt-rung grids (real-vig closing lines), while F3 ROI uses real Kalshi asks with exact ceil fees; maker shadow cache covers 10 ET dates and is diagnostic only. No live wiring.
- **Artifacts:** script `fbq577_eq_ncaab_endgame_intentional_foul_regime_switch_totals.py`, JSON `fbq577_eq_ncaab_endgame_intentional_foul_regime_switch_totals.json`, MD `fbq577_eq_ncaab_endgame_intentional_foul_regime_switch_totals.md` (runtime 136.2s).
