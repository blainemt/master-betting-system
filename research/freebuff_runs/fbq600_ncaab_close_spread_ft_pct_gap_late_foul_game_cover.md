# FBQ-600: NCAAB Close-Spread (|spread|<=4.5) Free-Throw % Asymmetry: Elite-FT Favorite Closing Out Foul-Game Covers & Alt-Overs

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=False matched_vs_B1=False (0 specs); F3 vs Kalshi mid pass=False (0 tests); matched both baselines=False; F3 ROI both-cluster pass=False (0); maker shadow dates=10 (<15 diagnostic only)
- **Multiplicity:** formal tests=16 (with p=16); BH<=0.05=0; Holm<=0.05=0; family BH<=0.05=2
- **F3 coverage:** quote_time_log unique legs=65,573, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,802, settled dates=23; mapped close-spread legs=3,770; Nov 28-29 excluded (n=0); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** fs_parlay_legs NCAAB price sources={'book_game_contract': 68286}; translated_main_fair rows used=0; SQLite opened=none; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); no live/API/secrets/bets/git commit/push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/player_box_*.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `fs_parlay_legs.parquet` (audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; no SQLite opened.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.
- Historical games: {'2023-24': 5443, '2024-25': 5761, '2025-26': 5703}; close-spread (|spread|<=4.5) games: {'2023-24': 2248, '2024-25': 2354, '2025-26': 2320}; F3 2026-27 games=2757; close45 rate hist=0.4094; mean FT% gap (fav-dog)=0.0022 (sd=0.0581); >=10pp gap rate=0.0491; OT rate close=0.0747.
- Real-vig audit: Historical F1/F2 use real-vig book closing lines from data/cbb/closing_lines.parquet (median over books, vig audited, frac vig>1=0.99927042); banned translated_main_fair rows used=0; no SQLite opened.
- F3 outcome mapping: {"match_score_min_kept": 1.3, "n_alt": 10711, "n_close45": 3770, "n_dates": 17, "n_games": 642, "n_gks": 646, "n_legs_kept": 12040, "n_mapped": 646, "outcome_agreement_all": 1.0, "outcome_agreement_spread": 1.0, "outcome_agreement_total": 1.0}

## 2. Pre-Registered FT-Asymmetry Equation & 16-Test Battery
- `B1_market_close`: constant symmetric Student-t residual around the real-vig closing line (`y_resid = t(0, sigma_b1, nu_b1)`), fit on training-fold close-spread games only; F3 market baseline is real Kalshi mid (score) / real Kalshi yes ask (taker ROI).
- `M_FT_SHIFT` (primary): `y_i ~ t(mu_i, sigma_b1, nu_b1)`, `mu_i = b0 + b1*ft_gap_z_i`, where `ft_gap = favorite 10-game shrunk FT% - underdog 10-game shrunk FT%` (strictly pre-tip causal rolling priors, z-scored on training fold only). `y_tot = total - close_total`; `y_fav = favorite_margin - |close_spread|`.
- `M_FT_ASYM_MS` (creative t2735u variant): B1-anchored location-scale t; `mu_i = Xb` with `[ft_gap, gap10>=10pp, rotation FT gap, favorite prior close-game FTA, favorite prior opponent fouls drawn, avg FT%, FTA-rate gap]`; `sigma_i = sigma_b1*exp(Wg)` with `[|ft_gap|, close-game FTA exposure]`; all causal pre-tip priors.
- Historical OOS close-game pseudo-legs: total alt-OVER offsets `+4,+6,+8,+10,+12,+14`; favorite alt-cover at `-3.5` and `-5.5` points. F3 arms: mapped close-spread real Kalshi total alt-OVER legs and favorite alt-cover `-3.5/-5.5` legs.
- 16 formal tests: 8 historical OOS joint Brier+LogLoss IUT vs B1_market_close (2 models x 2 markets x 2 folds), 4 F3 score tests vs Kalshi mid (2 models x 2 markets), 4 F3 real-ask taker ROI cells (2 models x 2 markets, edge>=0.01, exact ceil taker fee). BH/Holm across all 16.

## 3. Final Model Parameters (fit 2023-24..2025-26 close-spread games)
| mkt | model | n_train | B1_sig | B1_df | b (mu coefs) | g (log-scale) | nll |
|---|---|---|---|---|---|---|---|
| total | M_FT_SHIFT | 6922 | 12.32 | 2.37 | -0.206,-0.060 | - | -25984.2 |
| total | M_FT_ASYM_MS | 6922 | 12.32 | 2.37 | -0.209,0.078,-0.033,-0.170,-0.208,0.032,0.149,0.346 | 0.004,0.016 | -25981.4 |
| spread | M_FT_SHIFT | 6922 | 8.31 | 2.37 | -0.595,0.161 | - | -23149.8 |
| spread | M_FT_ASYM_MS | 6922 | 8.31 | 2.37 | -0.612,0.360,0.301,-0.261,-0.063,0.002,-0.065,0.102 | 0.009,-0.017 | -23147.5 |

## 4. Historical OOS Results vs B1_market_close (F1/F2, close-spread)
| mkt | fold | model | n_games | n_legs | dBrier | CI_Brier_gid | dLogLoss | CI_LL_gid | p_joint | mu_mean | mu_sd |
|---|---|---|---|---|---|---|---|---|---|---|---|
| total | F1 | M_FT_SHIFT | 2354 | 14124 | -0.00004 | [-0.00018, 0.00011] | -0.00009 | [-0.00047, 0.00026] | 0.6177 | 0.0991 | 0.1857 |
| total | F1 | M_FT_ASYM_MS | 2354 | 14124 | -0.00008 | [-0.00053, 0.00035] | -0.00014 | [-0.00128, 0.00087] | 0.8046 | 0.1320 | 0.5740 |
| spread | F1 | M_FT_SHIFT | 2354 | 4708 | 0.00005 | [-0.00077, 0.00083] | 0.00017 | [-0.00147, 0.00185] | 0.8866 | -0.4233 | 0.3206 |
| spread | F1 | M_FT_ASYM_MS | 2354 | 4708 | 0.00056 | [-0.00028, 0.00143] | 0.00126 | [-0.00062, 0.00324] | 0.2049 | -0.3845 | 0.3964 |
| total | F2 | M_FT_SHIFT | 2320 | 13920 | -0.00000 | [-0.00003, 0.00002] | -0.00001 | [-0.00006, 0.00004] | 0.7616 | -0.0010 | 0.0288 |
| total | F2 | M_FT_ASYM_MS | 2320 | 13920 | 0.00003 | [-0.00029, 0.00033] | 0.00010 | [-0.00066, 0.00087] | 0.8806 | 0.0403 | 0.4266 |
| spread | F2 | M_FT_SHIFT | 2320 | 4640 | 0.00012 | [-0.00071, 0.00090] | 0.00026 | [-0.00145, 0.00210] | 0.8286 | -0.4715 | 0.2429 |
| spread | F2 | M_FT_ASYM_MS | 2320 | 4640 | 0.00017 | [-0.00065, 0.00097] | 0.00036 | [-0.00130, 0.00199] | 0.6797 | -0.4562 | 0.2372 |

## 5. Historical OOS Test Detail (clustered 95% CIs)
| mkt | fold | model | dBrier | CI_gid | CI_date | dLL | CI_LL_gid | p | q_BH | q_Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| total | F1 | M_FT_SHIFT | -0.00004 | [-0.00018, 0.00011] | [-0.00018, 0.00011] | -0.00009 | [-0.00047, 0.00026] | 0.6177 | 0.9457 | 1.0000 |
| total | F1 | M_FT_ASYM_MS | -0.00008 | [-0.00053, 0.00035] | [-0.00052, 0.00036] | -0.00014 | [-0.00128, 0.00087] | 0.8046 | 0.9457 | 0.1049 |
| spread | F1 | M_FT_SHIFT | 0.00005 | [-0.00077, 0.00083] | [-0.00081, 0.00088] | 0.00017 | [-0.00147, 0.00185] | 0.8866 | 0.9457 | 1.0000 |
| spread | F1 | M_FT_ASYM_MS | 0.00056 | [-0.00028, 0.00143] | [-0.00026, 0.00136] | 0.00126 | [-0.00062, 0.00324] | 0.2049 | 0.4683 | 1.0000 |
| total | F2 | M_FT_SHIFT | -0.00000 | [-0.00003, 0.00002] | [-0.00003, 0.00002] | -0.00001 | [-0.00006, 0.00004] | 0.7616 | 0.9457 | 0.9515 |
| total | F2 | M_FT_ASYM_MS | 0.00003 | [-0.00029, 0.00033] | [-0.00026, 0.00032] | 0.00010 | [-0.00066, 0.00087] | 0.8806 | 0.9457 | 1.0000 |
| spread | F2 | M_FT_SHIFT | 0.00012 | [-0.00071, 0.00090] | [-0.00068, 0.00090] | 0.00026 | [-0.00145, 0.00210] | 0.8286 | 0.9457 | 1.0000 |
| spread | F2 | M_FT_ASYM_MS | 0.00017 | [-0.00065, 0.00097] | [-0.00059, 0.00091] | 0.00036 | [-0.00130, 0.00199] | 0.6797 | 0.9457 | 0.0640 |

## 6. Alt-Tail ECE Diagnostics (descriptive only, not a gate qualifier)
| mkt | model | cell | n | ECE_m | ECE_B1 | dECE | CI_gid | CI_date | p |
|---|---|---|---|---|---|---|---|---|---|
| total | M_FT_SHIFT | alt-OVER +4..+14 | 28044 | 0.02069 | 0.02174 | -0.00105 | [-0.00113, -0.00091] | [-0.00122, -0.00083] | 0.0100 |
| spread | M_FT_SHIFT | favorite alt cover -3.5/-5.5 | 9348 | 0.01326 | 0.01057 | 0.00269 | [-0.01248, 0.01766] | [-0.01263, 0.01742] | 0.7536 |
| total | M_FT_ASYM_MS | alt-OVER +4..+14 | 28044 | 0.01941 | 0.02174 | -0.00233 | [-0.00260, -0.00049] | [-0.00259, -0.00060] | 0.0110 |
| spread | M_FT_ASYM_MS | favorite alt cover -3.5/-5.5 | 9348 | 0.01288 | 0.01057 | 0.00230 | [-0.01155, 0.01610] | [-0.00968, 0.01589] | 0.6997 |

## 7. F3 Real-Ask Scoring Diagnostics (descriptive)
| cell | n | gks | dates | Brier_mid | Brier_SHIFT | Brier_MS | dBSHIFT_mid | dLLSHIFT_mid | dBMS_mid | dLLMS_mid |
|---|---|---|---|---|---|---|---|---|---|---|
| spread|close_all | 1682 | 202 | 16 | 0.11175 | 0.11894 | 0.11893 | 0.00720 | 0.02519 | 0.00719 | 0.02557 |
| spread|close_arm | 34 | 31 | 13 | 0.26059 | 0.26211 | 0.26119 | 0.00152 | 0.00264 | 0.00059 | 0.00055 |
| total|close_all | 2088 | 202 | 16 | 0.12902 | 0.14182 | 0.14248 | 0.01280 | 0.03643 | 0.01345 | 0.03816 |
| total|close_arm | 872 | 201 | 16 | 0.09859 | 0.10817 | 0.10834 | 0.00958 | 0.03523 | 0.00975 | 0.03590 |

## 8. F3 Formal Score Tests vs Kalshi mid (and descriptive vs B1)
| mkt | model | n | gks | dates | dBrier_mid | CI_gid | dLL_mid | CI_LL_gid | p_mid | q_BH | dBrier_B1 | dLL_B1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| total | M_FT_SHIFT | 872 | 201 | 16 | 0.00958 | [0.00290, 0.01588] | 0.03523 | [0.01131, 0.06236] | 0.0040 | 0.0560 | -0.00033 | -0.00063 |
| total | M_FT_ASYM_MS | 872 | 201 | 16 | 0.00975 | [0.00334, 0.01637] | 0.03590 | [0.01016, 0.06174] | 0.0070 | 0.0560 | -0.00016 | 0.00005 |
| spread | M_FT_SHIFT | 77 | 71 | 13 | 0.02298 | [-0.00517, 0.05024] | 0.04963 | [-0.00932, 0.10939] | 0.1419 | 0.3785 | 0.00536 | 0.01132 |
| spread | M_FT_ASYM_MS | 77 | 71 | 13 | 0.02271 | [-0.00711, 0.04916] | 0.04899 | [-0.01183, 0.10638] | 0.1419 | 0.3785 | 0.00509 | 0.01068 |

## 9. F3 Real-Ask Taker ROI (real Kalshi asks, exact ceil taker fee, spread<=0.05)
| mkt | model | n | gks | dates | avg_px | hit | ROI | CI_gid | CI_date | p | q_BH | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| total | M_FT_SHIFT | 567 | 171 | 15 | 0.549 | 0.517 | -0.0809 | [-17.3507%, +0.6652%] | [-17.8654%, -1.3523%] | 0.0680 | 0.3238 | ok |
| total | M_FT_ASYM_MS | 569 | 172 | 15 | 0.550 | 0.517 | -0.0827 | [-18.0169%, +1.0270%] | [-17.9724%, -0.9807%] | 0.0810 | 0.3238 | ok |
| spread | M_FT_SHIFT | 52 | 51 | 12 | 0.350 | 0.385 | 0.0411 | [-29.9947%, +42.4665%] | [-27.5061%, +47.9017%] | 0.8516 | 0.9457 | ok |
| spread | M_FT_ASYM_MS | 51 | 50 | 13 | 0.353 | 0.373 | -0.0000 | [-34.3434%, +37.8819%] | [-39.0638%, +45.0343%] | 0.9925 | 0.9925 | ok |

## 10. Maker Fill-Conditional Simulation (FBQ-404 shadow_sim via maker_fill_simulator)
- Shadow cache rows=9989, NCAAB rows=3889, series={'KXNCAAMBTOTAL': 1758, 'KXNCAAMBSPREAD': 1743, 'KXNCAAMBGAME': 388}, ET dates=10 (['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); maker claim allowed=False.
| arm | n_trades | n_match | cov | status | n_fill_bid | fill_rate | roi_bid | AS_bid | n_fill_1c | roi_1c | AS_1c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F3_ROI|NCAAB|total|M_FT_SHIFT|edge_alt | 567 | 55 | 0.097 | ok | 3 | 0.055 | - | - | 6 | - | - |
| F3_ROI|NCAAB|total|M_FT_ASYM_MS|edge_alt | 569 | 55 | 0.097 | ok | 2 | 0.036 | - | - | 6 | - | - |
| F3_ROI|NCAAB|spread|M_FT_SHIFT|edge_alt | 52 | 15 | 0.288 | no_overlap | None | - | - | - | None | - | - |
| F3_ROI|NCAAB|spread|M_FT_ASYM_MS|edge_alt | 51 | 13 | 0.255 | no_overlap | None | - | - | - | None | - | - |
- Note: Maker fill-conditional simulation uses FBQ-404 shadow_sim cache; cache covers 10 ET dates (<15), so maker results are diagnostic only.

## 11. Mechanism Audit (historical close-spread games, descriptive)
| split | high | n | ft_gap_mean | mean_tot_resid | sd_tot | P_tot>=+6 | P_tot>=+10 | mean_fav_resid | P_fav>-3.5 | P_fav>-5.5 | OT |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ft_gap_ge_10pp | False | 6582 | -0.0041 | 0.597 | 16.875 | 0.3519 | 0.2654 | -0.822 | 0.4646 | 0.3813 | 0.0747 |
| ft_gap_ge_10pp | True | 340 | 0.1229 | 0.937 | 16.981 | 0.3294 | 0.2794 | 0.209 | 0.5029 | 0.4088 | 0.0735 |
| fav_ft_hi | False | 3472 | -0.0290 | 0.556 | 16.722 | 0.3488 | 0.2604 | -0.964 | 0.4577 | 0.3710 | 0.0737 |
| fav_ft_hi | True | 3450 | 0.0333 | 0.671 | 17.038 | 0.3528 | 0.2719 | -0.577 | 0.4754 | 0.3945 | 0.0757 |

## 12. Frozen Evaluator + Blind Recompute (primary F3 predictions)
- rows=3770, variant=F3_NCAAB_CLOSE45_FT_SHIFT_YES_all, metrics={"n": 3770, "brier": 0.13161626, "brier_model": 0.13161626, "brier_market": 0.1216243, "brier_skill_vs_market": -0.08215431, "log_loss": 0.42445964, "ece_10bin": 0.03844605, "roi_pre_fee": -0.10564099, "roi_post_fee": -0.14751238, "hit_rate": 0.35092838, "p_value_roi_post_fee_le0": 0.992004}
- blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 3770, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 3770, "claimed": 3770.0, "units": "count", "recomputed": 3770, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.13161626, "claimed": 0.13161626, "units": "fraction", "recomputed": 0.13161626, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.42445964, "claimed": 0.42445964, "units": "fraction", "recomputed": 0.42445964, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.14751238, "claimed": -0.14751238, "units": "fraction", "recomputed": -0.14751238, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 3770, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.35092838, "hit_rate_wilson95": [0.33585246, 0.36630779], "prob_source": "p_model", "n_prob": 3770, "brier": 0.13161626, "log_loss": 0.42445964, "ece_10bin": 0.03844605, "brier_model": 0.13161626, "brier_market": 0.1216243, "brier_skill_vs_market": -0.08215431, "log_loss_market": 0.39513131, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 3770, "fees_total_usd": 185.17, "capital_pre_fee_usd": 3770.0, "pnl_pre_fee_usd": -398.26652639, "pnl_post_fee_usd": -583.43652639, "roi_pre_fee": -0.10564099, "roi_post_fee": -0.14751238, "roi_one_contract_pre_fee": -0.04911812, "roi_one_contract_post_fee": -0.0828105, "roi_post_fee_boot95_row": [-0.2184271, -0.07275079], "p_value_roi_post_fee_le0_row": 0.999001, "roi_post_fee_boot95_cluster": [-0.25389714, -0.01948571], "cluster_col": "gid", "n_clusters": 202, "n_effective_cluster": 195.28042648, "p_value_roi_post_fee_le0": 0.99100899, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-22 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 13. Gates, Why & Next
- **Verdict:** `NO EDGE`.
- **Why:** No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close AND F3 Kalshi-mid beat reached BH q<=0.05, and/or no positive post-fee real-ask F3 taker ROI passed both gid and ET-date 95% CIs >0 with BH q<=0.05. Nearest F3 taker arms=[{"id": "F3_ROI|NCAAB|spread|M_FT_SHIFT|edge_alt", "n": 52, "roi": 0.0411, "ci_gid": [-0.2999474959612278, 0.42466450555962215], "ci_date": [-0.27506103025246437, 0.47901655922133707], "q_bh": 0.9456605030817925}, {"id": "F3_ROI|NCAAB|spread|M_FT_ASYM_MS|edge_alt", "n": 51, "roi": -0.0, "ci_gid": [-0.34343434343434337, 0.37881889828174986], "ci_date": [-0.3906382258337565, 0.45034277352952434], "q_bh": 0.992503748125937}, {"id": "F3_ROI|NCAAB|total|M_FT_SHIFT|edge_alt", "n": 567, "roi": -0.0809, "ci_gid": [-0.1735072607680798, 0.006651874174536362], "ci_date": [-0.17865423624230095, -0.013522642925218575], "q_bh": 0.3238380809595202}, {"id": "F3_ROI|NCAAB|total|M_FT_ASYM_MS|edge_alt", "n": 569, "roi": -0.0827, "ci_gid": [-0.18016878199658037, 0.010270100075122433], "ci_date": [-0.17972393461648092, -0.009806572727654306], "q_bh": 0.3238380809595202}]; nearest hist cells=[{"id": "HIST|NCAAB|total|F1|M_FT_ASYM_MS|joint_Brier+LogLoss|B1_market_close", "delta_brier": -8e-05, "delta_logloss": -0.00014, "p": 0.8045977011494253, "q": 0.9456605030817925}, {"id": "HIST|NCAAB|total|F1|M_FT_SHIFT|joint_Brier+LogLoss|B1_market_close", "delta_brier": -4e-05, "delta_logloss": -9e-05, "p": 0.6176911544227887, "q": 0.9456605030817925}, {"id": "HIST|NCAAB|total|F2|M_FT_SHIFT|joint_Brier+LogLoss|B1_market_close", "delta_brier": -0.0, "delta_logloss": -1e-05, "p": 0.7616191904047976, "q": 0.9456605030817925}, {"id": "HIST|NCAAB|total|F2|M_FT_ASYM_MS|joint_Brier+LogLoss|B1_market_close", "delta_brier": 3e-05, "delta_logloss": 0.0001, "p": 0.88055972013993, "q": 0.9456605030817925}].
- **Next hypothesis:** Capture NCAAB play-by-play T-1:30 margin/foul/FT states so late intentional-foul exposure is observed rather than proxied by pre-tip rolling FT%; also collect 20+ ET dates of NCAAB Kalshi total/spread shadow fills to certify a maker arm.
- **Limitations:** No NCAAB play-by-play exists locally, so the final-90-second intentional-foul mechanism is proxied by strictly pre-tip causal 10-game rolling team/player-box FT% asymmetry and close-game prior exposure; historical close-spread alt legs are closing-line-centered pseudo-thresholds (-3.5/-5.5 favorite cover and +4..+14 alt-OVER) because no historical real alt NCAAB quotes exist. Historical Kalshi mid is unavailable, so F1/F2 are benchmarked vs real-vig B1_market_close only; F3 is benchmarked vs both B1 and real Kalshi mid with real asks / exact ceil fees. Maker shadow cache covers 10 ET dates (<15) and is diagnostic only. No live wiring.
- **Artifacts:** script `fbq600_ncaab_close_spread_ft_pct_gap_late_foul_game_cover.py`, JSON `fbq600_ncaab_close_spread_ft_pct_gap_late_foul_game_cover.json`, MD `fbq600_ncaab_close_spread_ft_pct_gap_late_foul_game_cover.md` (runtime 40.5s).
