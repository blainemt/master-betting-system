# FBQ-531: Unified Pace-Shock x 3PA-Variance x Intentional-Foul Volatility Index for Alt-Total & Alt-Spread Student-t Scale (NBA & NCAAB)

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=True matched_spec=False (0 specs); alt-tail ECE (diagnostic only, not a gate qualifier) pass=True (1 specs); F3 ROI both-cluster pass=False (both=0)
- **Multiplicity:** formal tests=16 (with p=16); BH<=0.05=5; Holm<=0.05=4; family BH<=0.05=6
- **F3 coverage:** quote_time_log unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled dates=22; mapped legs=18,475; Nov 28-29 excluded (n=0); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** fs_parlay_legs real-vig audit price sources={"book_game_contract": 68286}; translated_main_fair rows used=0; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); read-only SQLite only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/team_box_*.parquet`, `fs_ncaab_features.parquet`, `fs_parlay_legs.parquet`, `nba_espn_2023_2026.csv`, `data/nba_factors/team_games.pkl`, NBA box JSONs, Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; `data/odds_hist.db` (`?mode=ro`) audit only.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.
- Historical games: {"NCAAB": {"2024-25": 5761, "2025-26": 5703, "2023-24": 5443}, "NBA": {"2023-24": 1228, "2025-26": 1225, "2024-25": 1224}}; observed OT rates: {"NCAAB": 0.0576684213639321, "NBA": 0.04704922491161273}.
- Real-vig audit: NCAAB fs_parlay_legs game total/spread rows are book_game_contract with ask > fair (vig present); NBA fs_parlay_legs has only player-prop rows (no game total/spread rows); translated_main_fair game-line rows=0. Banned translated_main_fair/zero-vig rows are never used for ROI or EDGE claims.
- F3 outcome mapping: {"NCAAB": {"n_gks": 646, "n_games": 642, "n_mapped": 646, "match_score_min_kept": 1.3, "outcome_agreement_all": 1.0, "outcome_agreement_total": 1.0, "outcome_agreement_spread": 1.0, "n_legs_kept": 12040, "n_dates": 17, "n_alt": 10711}, "NBA": {"n_gks": 104, "n_games": 104, "n_mapped": 104, "n_unmapped": 0, "n_legs_kept": 6435, "n_dates": 16, "n_alt": 6042}}

## 2. Pre-Registered Model & 16-Test Battery
- B1_market_close baseline: constant symmetric Student-t centered at the closing line (`mu=0` residual, fitted sigma/df) for historical F1/F2; for F3 the market baseline is the real Kalshi yes ask.
- Primary VOL_HET_T model: `sigma_i = exp(a0 + a1*V_i)`, `nu_i = 2 + exp(b0 + b1*V_i)`, where `V_i` is the standardized equal-weight composite of 4 causal domains (tempo mismatch/CV/SD, 3PA-rate variance/mismatch, foul/FT-rate variance, close-spread foul-game/OТ rate), standardized on training fold only.
- 16 pre-registered formal tests: 8 historical OOS joint Brier+LogLoss IUT (2 sports x 2 markets x 2 folds), 4 alt-tail ECE (delta>=+10 alt-OVER totals; |spread|<=4 close spreads), 4 F3 real-ask taker ROI (edge>=0.01 on alt legs). BH/Holm across all 16.

## 3. Final Model Parameters (fit 2023-24..2025-26)
| sport | mkt | n_train | B1_sig | B1_df | a0 | a1 | b0 | b1 |
|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 19140 | 14.52 | 7.52 | 2.737 | -0.007 | 2.594 | -0.121 |
| NCAAB | spread | 19140 | 9.97 | 7.54 | 2.386 | 0.002 | 3.387 | 0.467 |
| NBA | total | 3677 | 15.93 | 7.57 | 2.878 | -0.014 | 5.000 | 0.105 |
| NBA | spread | 3677 | 11.98 | 7.50 | 2.546 | 0.005 | 2.589 | 0.078 |

## 4. Historical OOS Results vs B1_market_close (F1/F2)
| sport | mkt | fold | n_test | dBrier | CI_Brier_gid | dLogLoss | CI_LL_gid | p_joint |
|---|---|---|---|---|---|---|---|---|
| NCAAB | total | F1 | 5761 | 0.00001 | [-0.00003, 0.00005] | 0.00004 | [-0.00009, 0.00018] | 0.6117 |
| NCAAB | spread | F1 | 5761 | -0.00000 | [-0.00005, 0.00004] | -0.00001 | [-0.00021, 0.00018] | 0.8926 |
| NCAAB | total | F2 | 5703 | -0.00012 | [-0.00015, -0.00008] | -0.00036 | [-0.00048, -0.00025] | 0.0010 |
| NCAAB | spread | F2 | 5703 | -0.00010 | [-0.00015, -0.00004] | -0.00033 | [-0.00051, -0.00017] | 0.0030 |
| NBA | total | F1 | 1224 | -0.00003 | [-0.00022, 0.00016] | -0.00001 | [-0.00063, 0.00065] | 0.9865 |
| NBA | spread | F1 | 1224 | 0.00012 | [-0.00002, 0.00026] | 0.00045 | [-0.00006, 0.00096] | 0.1089 |
| NBA | total | F2 | 1225 | -0.00017 | [-0.00035, 0.00000] | -0.00056 | [-0.00106, -0.00004] | 0.0540 |
| NBA | spread | F2 | 1225 | -0.00004 | [-0.00012, 0.00004] | -0.00014 | [-0.00040, 0.00012] | 0.3998 |

## 5. Alt-Tail ECE Tests (F1+F2 pooled OOS)
| sport | mkt | cell | n | ECE_model | ECE_B1 | dECE | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | delta>=+10 alt-OVER | 91712 | 0.01097 | 0.01508 | -0.00411 | [-0.00413, -0.00408] | [-0.00418, -0.00399] | 0.0010 | 0.0080 |
| NCAAB | spread | abs(spread)<=4 close | 93600 | 0.00443 | 0.00723 | -0.00281 | [-0.00435, 0.00016] | [-0.00433, 0.00018] | 0.0770 | 0.1231 |
| NBA | total | delta>=+10 alt-OVER | 19592 | 0.01185 | 0.01992 | -0.00807 | [-0.00828, -0.00182] | [-0.00833, -0.00108] | 0.0440 | 0.0960 |
| NBA | spread | abs(spread)<=4 close | 18075 | 0.01269 | 0.01569 | -0.00300 | [-0.00509, 0.00029] | [-0.00509, 0.00002] | 0.2699 | 0.3598 |

## 6. F3 Real-Ask Scoring Diagnostics (descriptive, not formal tests)
| sport | mkt | n_legs | n_games | n_dates | Brier_mkt | Brier_vol | LL_mkt | LL_vol | dBrier | dLL |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | spread | 3422 | 104 | 16 | 0.1598 | 0.1608 | 0.4867 | 0.4905 | 0.00097 | 0.00384 |
| NBA | total | 3013 | 104 | 16 | 0.1572 | 0.1583 | 0.4797 | 0.4822 | 0.00107 | 0.00252 |
| NCAAB | spread | 5510 | 642 | 17 | 0.1072 | 0.1168 | 0.3487 | 0.3861 | 0.00961 | 0.03743 |
| NCAAB | total | 6530 | 634 | 17 | 0.1277 | 0.1406 | 0.4149 | 0.4566 | 0.01285 | 0.04170 |

## 7. F3 Real-Ask Taker ROI (pre-registered 4 tests)
| sport | mkt | n_legs | n_dates | avg_px | hit | ROI_net | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 4443 | 17 | 0.467 | 0.445 | -7.2632% | [-11.41%, -2.93%] | [-10.37%, -3.58%] | 0.0030 | 0.0120 |
| NCAAB | spread | 2648 | 17 | 0.486 | 0.469 | -5.9404% | [-9.64%, -2.14%] | [-9.03%, -2.84%] | 0.0050 | 0.0160 |
| NBA | total | 60 | 11 | 0.167 | 0.083 | -53.5747% | [-91.35%, -0.11%] | [-87.75%, +0.28%] | 0.0540 | 0.0960 |
| NBA | spread | 182 | 13 | 0.603 | 0.445 | -28.4705% | [-51.03%, -3.38%] | [-45.23%, -13.01%] | 0.0300 | 0.0800 |

## 8. Maker Fill-Conditional Diagnostics (shadow_sim, adverse selection priced)
| arm | n_trades | n_matched | n_fill_bid | fill_rate | y_fill | y_all | AS_vs_all | ROI_fill | CI_gid |
|---|---|---|---|---|---|---|---|---|---|
| F3_ROI/NCAAB/total/VOL_HET_T/edge_alt | 4443 | 385 | 32 | 0.083 | 0.219 | 0.426 | -0.207 | -37.9433% | [-71.27%, -1.60%] |
| F3_ROI/NCAAB/spread/VOL_HET_T/edge_alt | 2648 | 332 | 35 | 0.105 | 0.800 | 0.530 | 0.270 | +45.3036% | [+15.83%, +83.49%] |
| F3_ROI/NBA/total/VOL_HET_T/edge_alt | 60 | 0 | None | - | - | - | - | - | - |
| F3_ROI/NBA/spread/VOL_HET_T/edge_alt | 182 | 0 | None | - | - | - | - | - | - |

## 9. Creative t2735u Candidate Diagnostic (no-claim, F1/F2 WF)
- Candidates tested=74; pass both F1&F2 all metrics (gid p<=0.05)=0.
| sport | mkt | candidate | mean_dBrier | mean_dLogLoss | pass_both_folds |
|---|---|---|---|---|---|
| NBA | spread | close_spread_foul | -0.00004 | -0.00012 | False |
| NBA | total | pace_foul | -0.00004 | -0.00014 | False |
| NBA | spread | fta_vol_x_pacem | -0.00003 | -0.00019 | False |
| NBA | total | close_spread_foul | -0.00003 | -0.00010 | False |
| NBA | total | fta_vol | -0.00003 | -0.00009 | False |
| NBA | total | fta_vol_x_pacem | -0.00003 | -0.00009 | False |
| NCAAB | total | pace_foul | -0.00003 | -0.00009 | False |
| NBA | total | rest_x_pace | -0.00003 | -0.00008 | False |
| NBA | total | fouls_poss | -0.00002 | -0.00009 | False |
| NBA | total | tpa_vol_x_pacem | -0.00002 | -0.00008 | False |

## 10. Frozen Evaluator / Blind Recompute
- frozen_evaluator: {"preds_rows": 18475, "variant": "F3_NCAAB_NBA_VOL_HET_T_YES_all", "guidance": "F3 all mapped real Kalshi NCAAB+NBA total/spread legs; p_market=real yes ask; taker fee", "metrics": {"n": 18475, "brier": 0.14013034870388627, "brier_model": 0.14013034870388627, "brier_market": 0.13236753450608932, "brier_skill_vs_market": -0.05864590759934285, "log_loss": 0.44602593750421815, "ece_10bin": 0.030237223935405323, "roi_pre_fee": -0.05584950207689595, "roi_post_fee": -0.09844487100760672, "hit_rate": 0.3869012178619756, "p_value_roi_post_fee_le0": 0.9950024987506247}}
- blind_recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 18475, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 18475, "claimed": 18475.0, "units": "count", "recomputed": 18475, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.14013034870388627, "claimed": 0.14013034870388627, "units": "fraction", "recomputed": 0.14013034870388627, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.44602593750421815, "claimed": 0.44602593750421815, "units": "fraction", "recomputed": 0.44602593750421815, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.09844487100760672, "claimed": -0.09844487100760672, "units": "fraction", "recomputed": -0.09844487100760672, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 18475, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.3869012178619756, "hit_rate_wilson95": [0.37990244464480855, 0.3939470139745143], "prob_source": "p_model", "n_prob": 18475, "brier": 0.14013034870388627, "log_loss": 0.44602593750421815, "ece_10bin": 0.030237223935405323, "brier_model": 0.14013034870388627, "brier_market": 0.13236753450608932, "brier_skill_vs_market": -0.05864590759934285, "log_loss_market": 0.4189996132281759, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 18475, "fees_total_usd": 872.8800000000001, "capital_pre_fee_usd": 18475.0, "pnl_pre_fee_usd": -1031.8195508706526, "pnl_post_fee_usd": -1904.6995508706536, "roi_pre_fee": -0.05584950207689595, "roi_post_fee": -0.09844487100760672, "roi_one_contract_pre_fee": -0.024856074868352847, "roi_one_contract_post_fee": -0.05871570264476133, "roi_post_fee_boot95_row": [-0.13092002249850515, -0.06753734515261063], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.1649258525493985, -0.029436533326681925], "cluster_col": "gid", "n_clusters": 746, "n_effective_cluster": 536.4806571826899, "p_value_roi_post_fee_le0": 0.997002997002997, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 11. Gates, Why & Next
- **Verdict:** `NO EDGE`.
- **Why:** No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close reached BH q<=0.05 (NCAAB total/spread pass in F2 only; F1 fails) and no fill-conditional AS reduction was established (maker shadow cache <15 dates and no NBA game lines). Pooled alt-tail ECE for NCAAB total is favorable (q<=0.05) but is diagnostic only under the strict gate. F3 real-ask taker ROI arms do not pass both gid+date CIs >0 with BH q<=0.05 (all negative). Nearest F3 taker ROI arms=[{"id": "F3_ROI|NCAAB|spread|VOL_HET_T|edge_alt", "n": 2648, "roi": -0.0594, "ci_gid": [-0.09635306792092167, -0.021357697116244707], "ci_date": [-0.09026944045275571, -0.028402067749807768], "q_bh": 0.015992003998001}, {"id": "F3_ROI|NCAAB|total|VOL_HET_T|edge_alt", "n": 4443, "roi": -0.0726, "ci_gid": [-0.11406500596952993, -0.02934264946230711], "ci_date": [-0.10368073695046995, -0.03584268950323324], "q_bh": 0.01199400299850075}, {"id": "F3_ROI|NBA|spread|VOL_HET_T|edge_alt", "n": 182, "roi": -0.2847, "ci_gid": [-0.5103455604392251, -0.033830609580697314], "ci_date": [-0.45229730222054876, -0.1300576644281341], "q_bh": 0.079960019990005}, {"id": "F3_ROI|NBA|total|VOL_HET_T|edge_alt", "n": 60, "roi": -0.5357, "ci_gid": [-0.9135133571136053, -0.001109877913429547], "ci_date": [-0.8774547303621572, 0.002834148042555936], "q_bh": 0.09595202398800601}].
- **Next hypothesis:** Pre-register a forward shadow-fill maker test on the volatility-index sigma/df residual cells once the shadow cache includes 20+ ET dates of NBA/NCAAB game total/spread quotes; test a joint pace-shock x 3PA-variance x foul x close-game interaction index with market-anchored scale calibration from Kalshi rung dispersion.
- **Limitations:** Volatility index uses causal 10-game team-box rolling priors standardized on training folds only; F3 NBA game-line outcomes come from ET-dated box scores, NCAAB F3 legs were outcome-validated against results.jsonl. Historical F1/F2 gate uses closing-line-centered alt-rung grids (real-vig closing lines), while F3 ROI uses real Kalshi asks with exact ceil fees; maker shadow cache covers <15 ET dates and no NBA total/spread tickers, so maker results are diagnostic only. Creative t2735u sweep is exploratory diagnostics, no-claim and excluded from the 16-test gate battery.
- **Artifacts:** script `fbq531_nba_ncaab_custom_pace_3pa_foul_volatility_index.py`, JSON `fbq531_nba_ncaab_custom_pace_3pa_foul_volatility_index.json`, MD `fbq531_nba_ncaab_custom_pace_3pa_foul_volatility_index.md`.
