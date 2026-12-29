# FBQ-484: FBQ-460 Child #1 - Parsimonious Overtime-Mixture + Skew-t Asymmetric-Blowout Equation for NCAAB & NBA Alt Totals/Spreads

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=False matched_spec=False (0 specs); alt-tail ECE pass=False (0 specs); F3 ROI both-cluster pass=False (both=0)
- **Multiplicity:** pre-registered tests=16 (with p=16); BH<=0.05=1; Holm<=0.05=1; family BH<=0.05=2
- **F3 coverage:** quote_time_log unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled dates=22; mapped legs=18,475 over ET dates; Nov 28-29 excluded (n=0); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** fs_parlay_legs real-vig audit price sources={"book_game_contract": 68286}; translated_main_fair rows used=0; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); read-only SQLite only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/team_box_*.parquet`, `fs_ncaab_features.parquet`, `fs_parlay_legs.parquet`, `nba_espn_2023_2026.csv`, `data/nba_factors/team_games.pkl`, NBA box JSONs, Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; `data/odds_hist.db` (`?mode=ro`) audit only.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.
- Historical games: {"NCAAB": {"2024-25": 5761, "2025-26": 5703, "2023-24": 5443}, "NBA": {"2023-24": 1228, "2025-26": 1225, "2024-25": 1224}}; observed OT rates: {"NCAAB": 0.0576684213639321, "NBA": 0.04704922491161273}.
- Real-vig audit: NCAAB fs_parlay_legs game total/spread rows are book_game_contract with ask > fair (vig present); NBA fs_parlay_legs has only player-prop rows (no game total/spread rows); translated_main_fair game-line rows=0. Banned translated_main_fair/zero-vig rows are never used for ROI or EDGE claims.
- F3 outcome mapping: {"NCAAB": {"n_gks": 646, "n_games": 642, "n_mapped": 646, "match_score_min_kept": 1.3, "outcome_agreement_all": 1.0, "outcome_agreement_total": 1.0, "outcome_agreement_spread": 1.0, "n_legs_kept": 12040, "n_dates": 17, "n_alt": 10711}, "NBA": {"n_gks": 104, "n_games": 104, "n_mapped": 104, "n_unmapped": 0, "n_legs_kept": 6435, "n_dates": 16, "n_alt": 6042}}
- Independent score validation: {"nba_box_vs_espn_summary": {"source": "data/raw/nba_v2/summary", "n_matched": 132, "n_agree_scores_home_away": 132, "n_flipped": 0, "agreement_rate": 1.0}}

## 2. Pre-Registered Model & 16-Test Battery
- Total: `P(Total>k) = (1-p_OT)*S_SkewT_reg(k; mu_reg, sigma, alpha, nu) + p_OT*S_Normal_OT(k; mu_reg+delta_OT, sigma_OT)`, `p_OT = sigmoid(b0 + b1*|spread| + b2*total_line + b3*foul_rate)`.
- Spread: analogous regulation skew-t + OT normal centered at the regulation-tie margin (0 at the market anchor, capturing 0-margin mass removal and 2-6 pt late-game dispersion).
- p_OT fitted by labeled logistic on observed OT (NCAAB periods>2, NBA periods>4); regulation skew-t by MLE on regulation games; OT normal moment fit on OT games; strictly training folds.
- 16 pre-registered tests: 8 historical OOS joint Brier+LogLoss IUT (2 sports x 2 markets x 2 folds), 4 alt-tail ECE (delta>=+10 alt-OVER totals; |spread|<=4 close spreads), 4 F3 real-ask taker ROI (edge>=0.01 on alt legs). BH/Holm across all 16.

## 3. Final Model Parameters (fit 2023-24..2025-26)
| sport | mkt | B1_sig | B1_df | mix_mu | mix_sig | mix_lam | mix_df | OT_delta | OT_c | OT_sig |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 14.50 | 7.52 | -0.500 | 15.014 | 1.016 | 24.65 | 20.27 | - | 19.37 |
| NCAAB | spread | 9.91 | 7.54 | 0.179 | 11.030 | 0.995 | 32.62 | - | 0.95 | 5.09 |
| NBA | total | 15.93 | 7.57 | -0.500 | 16.873 | 1.009 | 56.81 | 23.14 | - | 17.60 |
| NBA | spread | 11.98 | 7.50 | -0.000 | 13.167 | 0.992 | 19.52 | - | 0.80 | 5.28 |
- Final OT logistic betas: {"NCAAB": {"features": ["abs_spread", "total_line", "foul_rate"], "intercept": -2.895129491235109, "betas": [-0.5268206756509962, -0.06905916574756436, 0.028617967958125143], "ot_rate_train": 0.0576684213639321, "n": 16907}, "NBA": {"features": ["abs_spread", "total_line", "foul_rate"], "intercept": -3.0368822519088927, "betas": [-0.2344257236117832, -0.08413564344421323, 0.051904731294989], "ot_rate_train": 0.04704922491161273, "n": 3677}}

## 4. Historical OOS Results vs B1 (F1/F2)
| sport | mkt | fold | n_test | dBrier | CI_Brier_gid | dLogLoss | CI_LL_gid | p_joint |
|---|---|---|---|---|---|---|---|---|
| NCAAB | total | F1 | 5761 | 0.00007 | [-0.00012, 0.00026] | 0.00010 | [-0.00051, 0.00071] | 0.7466 |
| NCAAB | spread | F1 | 5761 | 0.00005 | [-0.00011, 0.00021] | 0.00013 | [-0.00031, 0.00055] | 0.6317 |
| NCAAB | total | F2 | 5703 | 0.00004 | [-0.00016, 0.00024] | -0.00003 | [-0.00065, 0.00058] | 0.9315 |
| NCAAB | spread | F2 | 5703 | -0.00006 | [-0.00023, 0.00011] | -0.00019 | [-0.00066, 0.00026] | 0.5027 |
| NBA | total | F1 | 1224 | 0.00013 | [-0.00020, 0.00043] | 0.00023 | [-0.00062, 0.00110] | 0.6227 |
| NBA | spread | F1 | 1224 | 0.00021 | [-0.00017, 0.00059] | 0.00053 | [-0.00038, 0.00143] | 0.2819 |
| NBA | total | F2 | 1225 | -0.00002 | [-0.00036, 0.00032] | -0.00031 | [-0.00131, 0.00067] | 0.9395 |
| NBA | spread | F2 | 1225 | 0.00032 | [-0.00009, 0.00077] | 0.00078 | [-0.00028, 0.00190] | 0.1779 |

## 5. Alt-Tail ECE Tests (F1+F2 pooled OOS)
| sport | mkt | cell | n | ECE_mix | ECE_B1 | dECE | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | delta>=+10 alt-OVER | 91712 | 0.00249 | 0.01508 | -0.01259 | [-0.01642, -0.00195] | [-0.01647, -0.00146] | 0.0260 | 0.1386 |
| NCAAB | spread | abs(spread)<=4 close | 78624 | 0.00843 | 0.00763 | 0.00080 | [-0.00448, 0.00532] | [-0.00461, 0.00564] | 0.8756 | 0.9975 |
| NBA | total | delta>=+10 alt-OVER | 19592 | 0.00815 | 0.01992 | -0.01177 | [-0.01201, 0.00096] | [-0.01219, -0.00020] | 0.0620 | 0.2479 |
| NBA | spread | abs(spread)<=4 close | 15183 | 0.01589 | 0.01650 | -0.00061 | [-0.00328, 0.00194] | [-0.00325, 0.00173] | 0.5647 | 0.9188 |

## 6. F3 Real-Ask Scoring Diagnostics (descriptive, not formal tests)
| sport | mkt | n_legs | n_games | n_dates | Brier_mix | Brier_B1 | Brier_mkt | LL_mix | LL_B1 | ECE_mix |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 6530 | 634 | 17 | 0.1402 | 0.1401 | 0.1275 | 0.4549 | 0.4547 | 0.0670 |
| NCAAB | spread | 5510 | 642 | 17 | 0.1162 | 0.1164 | 0.1071 | 0.3842 | 0.3828 | 0.0389 |
| NBA | total | 3013 | 104 | 16 | 0.1579 | 0.1585 | 0.1573 | 0.4811 | 0.4826 | 0.0187 |
| NBA | spread | 3422 | 104 | 16 | 0.1602 | 0.1609 | 0.1597 | 0.4894 | 0.4907 | 0.0267 |

## 7. F3 Real-Ask Taker ROI (pre-registered 4 tests)
| sport | mkt | n_legs | n_dates | avg_px | hit | ROI_net | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 4278 | 17 | 0.466 | 0.443 | -7.6100% | [-12.08%, -3.35%] | [-10.63%, -4.34%] | 0.0020 | 0.0320 |
| NCAAB | spread | 2612 | 17 | 0.477 | 0.462 | -5.6397% | [-9.65%, -1.74%] | [-9.48%, -2.59%] | 0.0090 | 0.0720 |
| NBA | total | 35 | 8 | 0.302 | 0.314 | -0.9901% | [-77.07%, +94.69%] | [-53.85%, +30.29%] | 0.9975 | 0.9975 |
| NBA | spread | 380 | 15 | 0.501 | 0.463 | -10.9762% | [-32.42%, +11.23%] | [-27.29%, +5.32%] | 0.3458 | 0.7905 |

## 8. Maker Fill-Conditional Diagnostics (shadow_sim, adverse selection priced)
| arm | n_trades | n_matched | n_fill_bid | fill_rate | y_fill | y_all | AS_vs_all | ROI_fill | CI_gid |
|---|---|---|---|---|---|---|---|---|---|
| F3_ROI/NCAAB/total/edge_alt | 4278 | 363 | 28 | 0.077 | 0.179 | 0.416 | -0.237 | -45.0549% | [-84.52%, -3.38%] |
| F3_ROI/NCAAB/spread/edge_alt | 2612 | 333 | 37 | 0.111 | 0.811 | 0.529 | 0.282 | +49.5513% | [+21.08%, +83.49%] |
| F3_ROI/NBA/total/edge_alt | 35 | 0 | None | - | - | - | - | - | - |
| F3_ROI/NBA/spread/edge_alt | 380 | 0 | None | - | - | - | - | - | - |

## 9. Creative p_OT Candidate Diagnostic (t2735u, no-claim)
| sport | fold | n_test | OT_rate | LL_base_pOT | LL_creative_pOT | Brier_base | Brier_creative |
|---|---|---|---|---|---|---|---|
| NCAAB | F1 | 5761 | 0.0562 | 0.21220 | 0.21265 | 0.05269 | 0.05275 |
| NCAAB | F2 | 5703 | 0.0568 | 0.21390 | 0.21389 | 0.05322 | 0.05323 |
| NBA | F1 | 1224 | 0.0490 | 0.19537 | 0.19818 | 0.04657 | 0.04704 |
| NBA | F2 | 1225 | 0.0441 | 0.17974 | 0.18082 | 0.04207 | 0.04220 |

## 10. Frozen Evaluator / Blind Recompute
- frozen_evaluator: {"preds_rows": 18475, "variant": "F3_NCAAB_NBA_MIX_YES_all", "guidance": "F3 all mapped real Kalshi NCAAB+NBA total/spread legs; p_market=real yes ask; taker fee", "metrics": {"n": 18475, "brier": 0.13964535612556228, "brier_model": 0.13964535612556228, "brier_market": 0.13236753450608932, "brier_skill_vs_market": -0.05498192322331241, "log_loss": 0.4444792906613334, "ece_10bin": 0.03339676655388101, "roi_pre_fee": -0.05584950207689595, "roi_post_fee": -0.09844487100760674, "hit_rate": 0.3869012178619756, "p_value_roi_post_fee_le0": 0.9985007496251874}}
- blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 18475, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 18475, "claimed": 18475.0, "units": "count", "recomputed": 18475, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.13964535612556228, "claimed": 0.13964535612556228, "units": "fraction", "recomputed": 0.13964535612556228, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.4444792906613334, "claimed": 0.4444792906613334, "units": "fraction", "recomputed": 0.4444792906613334, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.09844487100760674, "claimed": -0.09844487100760674, "units": "fraction", "recomputed": -0.09844487100760674, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 18475, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.3869012178619756, "hit_rate_wilson95": [0.37990244464480855, 0.3939470139745143], "prob_source": "p_model", "n_prob": 18475, "brier": 0.13964535612556228, "log_loss": 0.4444792906613334, "ece_10bin": 0.03339676655388101, "brier_model": 0.13964535612556228, "brier_market": 0.13236753450608932, "brier_skill_vs_market": -0.05498192322331241, "log_loss_market": 0.41899961322817586, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 18475, "fees_total_usd": 872.8800000000001, "capital_pre_fee_usd": 18475.0, "pnl_pre_fee_usd": -1031.8195508706526, "pnl_post_fee_usd": -1904.6995508706539, "roi_pre_fee": -0.05584950207689595, "roi_post_fee": -0.09844487100760674, "roi_one_contract_pre_fee": -0.024856074868352847, "roi_one_contract_post_fee": -0.058715702644761315, "roi_post_fee_boot95_row": [-0.132648247224173, -0.06601521213288275], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.16986714706758532, -0.033052247652297265], "cluster_col": "gid", "n_clusters": 746, "n_effective_cluster": 536.4806571826899, "p_value_roi_post_fee_le0": 0.998001998001998, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 11. Gates, Why & Next
- **Verdict:** `NO EDGE`.
- **Why:** No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1 reached BH q<=0.05 and no alt-tail ECE cell passed BH q<=0.05; F3 real-ask taker ROI arms do not pass both gid+date CIs >0 with BH q<=0.05 (NCAAB total/spread ROI is significantly NEGATIVE after fees). Nearest F3 taker ROI arms=[{"id": "F3_ROI|NBA|total|edge_alt", "n": 35, "roi": -0.0099, "ci_gid": [-0.7706748925130502, 0.9468602201201941], "ci_date": [-0.5385426214482126, 0.30294676056508885], "q_bh": 0.9975012493753124}, {"id": "F3_ROI|NCAAB|spread|edge_alt", "n": 2612, "roi": -0.0564, "ci_gid": [-0.09646485851713202, -0.017368812574844846], "ci_date": [-0.09483521939159653, -0.02590110782296756], "q_bh": 0.07196401799100449}, {"id": "F3_ROI|NCAAB|total|edge_alt", "n": 4278, "roi": -0.0761, "ci_gid": [-0.12077275011944874, -0.03352249026815929], "ci_date": [-0.1062881582590741, -0.04342380740985095], "q_bh": 0.031984007996002}, {"id": "F3_ROI|NBA|spread|edge_alt", "n": 380, "roi": -0.1098, "ci_gid": [-0.32423733706198427, 0.11230795589871057], "ci_date": [-0.2729299039993522, 0.05320469903317714], "q_bh": 0.7904619119011923}]. Maker fill-conditional diagnostic (shadow_sim, 10 ET dates <15, partial ticker coverage, low fill counts) positive bid-fill-ROI arms=[{"arm": "F3_ROI|NCAAB|spread|edge_alt", "n_matched": 333, "n_fill_bid": 37, "y_fill_bid": 0.8108108108108109, "y_all_bid": 0.5285285285285285, "roi_fill_bid": 0.4955134596211365, "ci_fill_bid_gid": [0.2108090761914034, 0.8348871539818099], "ci_fill_bid_date": [0.22949245800911586, 0.7792118429344955]}]; this is diagnostic only and cannot substitute for the failed F1/F2 historical gate.
- **Next hypothesis:** Pre-register a forward shadow-fill maker test on the OT-mixture p_OT residual cells once the shadow cache includes 20+ ET dates of game total/spread quotes; jointly test a discrete-integer OT point-mass correction and market-anchored σ scaling calibrated from Kalshi rung dispersion.
- **Limitations:** F3 NBA game-line outcomes come from box scores (results.jsonl has no settled NBA game-line tickers) and were validated against ESPN summaries; NCAAB F3 legs were outcome-validated against results.jsonl. The parsimonious mixture uses a single regulation skew-t + single OT normal with labeled OT logistic; it does not model heteroscedastic variance across teams and does not include a discrete integer grid. Historical F1/F2 gate uses closing-line-centered alt-rung grids (real-vig closing lines), while F3 ROI uses real Kalshi asks with exact ceil fees; maker sim shadow cache covers <15 ET dates so maker results are diagnostic only. Test battery is pre-registered at 16 tests, so power is limited by design.
- **Artifacts:** script `fbq484_fbq460_c1_overtime_mixture_skew_t_ncaab_nba_totals_spreads.py`, JSON `fbq484_fbq460_c1_overtime_mixture_skew_t_ncaab_nba_totals_spreads.json`, MD `fbq484_fbq460_c1_overtime_mixture_skew_t_ncaab_nba_totals_spreads.md`, prereg `fbq484_fbq460_c1_overtime_mixture_skew_t_ncaab_nba_totals_spreads_prereg.json`.
