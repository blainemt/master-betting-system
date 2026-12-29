# FBQ-566: Dynamic Kalman-Filter / State-Space Team Pace & Offensive/Defensive Rating Tracker vs Static Season Averages on Alt-Totals / Alt-Spreads

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=False matched_spec=False (0 specs); alt-tail ECE pass=False (0 specs); F3 ROI both-cluster pass=False (both=0)
- **Multiplicity:** pre-registered tests=16 (with p=16); BH<=0.05=2; Holm<=0.05=1; family BH<=0.05=2
- **F3 coverage:** quote_time_log unique legs=65,534, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,802, settled dates=23; mapped legs=18,475 over ET dates; Nov 28-29 excluded (n=0); real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** fs_parlay_legs real-vig audit translated_main_fair game-line rows used=0; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); read-only SQLite (?mode=ro) audit only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/team_box_*.parquet`, `data/nba_factors/team_games.pkl`, `nba_espn_2023_2026.csv`, NBA box JSONs (`data/raw/nba_box`, `data/raw/nba_v2/box`, `data/raw/nba_v2/summary`), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`; `data/odds_hist.db` (`?mode=ro`) audit only.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate_date), Nov 28-29 excluded, zero gid overlap.
- Historical games: {"NCAAB": {"2025-26": 6300, "2024-25": 6292, "2023-24": 6243}, "NBA": {"2023-24": 1231, "2025-26": 1231, "2024-25": 1230}}; NCAAB team-game corpus rows=43,160; NBA hist team-games=7,384; NBA 2026-27 team-games=906.
- Real-vig audit: NCAAB fs_parlay_legs game total/spread rows are book_game_contract with ask > fair (vig present); NBA fs_parlay_legs has only player-prop rows (no game total/spread rows); translated_main_fair game-line rows=0. Banned translated_main_fair/zero-vig rows are never used for ROI or EDGE claims. NCAAB closing-lines vig rows valid=16942 frac_vig_gt_1=0.9992
- F3 outcome mapping: {"NCAAB": {"n_gks": 646, "n_games": 642, "n_mapped": 646, "match_score_min_kept": 1.3, "outcome_agreement_all": 1.0, "outcome_agreement_total": 1.0, "outcome_agreement_spread": 1.0, "n_legs_kept": 12040, "n_dates": 17, "n_alt": 10711}, "NBA": {"n_gks": 107, "n_games": 104, "n_mapped": 104, "n_unmapped": 3, "n_legs_kept": 6435, "n_dates": 16, "n_alt": 6042}}
- Validation: NBA ESPN dates vs ET=1.0000; home code agree=1.0000; NBA 2026-27 box vs summary agreement=1.0000 (matched=342).

## 2. Pre-Registered Model & 16-Test Battery
- Causal diagonal Kalman random-walk state-space tracker per team for pace (possessions), offensive rating (pts/100 poss), defensive rating (opp pts/100 poss), 3PA rate (3PA/FGA). Process/observation variance ratio selected on the training fold only by one-step-ahead Gaussian predictive log-likelihood; pregame state for each game uses only prior games; season-start prior is the previous season's filtered end state (causal) or a fixed sport constant.
- Structural game expectation: `pace_g=(pace_h+pace_a)/2`; `eff_home=(off_h+def_a)/2`; `eff_away=(off_a+def_h)/2`; `total_struct=pace_g*(eff_home+eff_away)/100`; `margin_struct=pace_g*(eff_home-eff_away)/100`. Residual over B1_market_close calibrated by OLS on training fold; residuals fitted as symmetric Student-t on training only.
- 16 pre-registered tests: 8 historical OOS joint Brier+LogLoss IUT (2 sports x 2 markets x 2 folds) vs B1_market_close; 4 alt-tail ECE (delta>=+10 alt-OVER totals; |spread|<=4 close spreads) pooled F1+F2; 4 F3 real-ask taker ROI (edge>=0.01 on alt legs). BH/Holm across all 16. STATIC and CREATIVE variants are walk-forward diagnostics (t2735u).

## 3. Final Model Parameters (fit 2023-24..2025-26)
| sport | mkt | n_train | int | slope | model_sig | model_df | B1_sig | B1_df |
|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 16899 | 0.671 | 0.033 | 15.473 | 16.31 | 15.402 | 15.12 |
| NCAAB | spread | 16899 | -0.066 | -0.011 | 10.774 | 26.47 | 10.770 | 26.24 |
| NBA | total | 3677 | 0.547 | -0.084 | 17.769 | 150.41 | 17.780 | 150.41 |
| NBA | spread | 3677 | -0.153 | -0.032 | 12.771 | 15.44 | 12.767 | 15.36 |
- Final qratio selections: {"NCAAB": {"poss": 0.01, "off": 0.01, "defn": 0.01, "tpa_r": 0.01}, "NBA": {"poss": 0.01, "off": 0.01, "defn": 0.01, "tpa_r": 0.01}} (variance ratio q^2/r^2 per dimension).

## 4. Historical OOS Results vs B1_market_close (F1/F2)
| sport | mkt | fold | n_test | dBrier | CI_Brier_gid | dLogLoss | CI_LL_gid | p_joint |
|---|---|---|---|---|---|---|---|---|
| NCAAB | total | F1 | 5756 | 0.00020 | [-0.00009, 0.00048] | 0.00043 | [-0.00033, 0.00121] | 0.3008 |
| NCAAB | spread | F1 | 5756 | 0.00003 | [-0.00004, 0.00009] | 0.00003 | [-0.00016, 0.00022] | 0.7606 |
| NCAAB | total | F2 | 5703 | 0.00016 | [-0.00009, 0.00040] | 0.00023 | [-0.00045, 0.00085] | 0.4898 |
| NCAAB | spread | F2 | 5703 | 0.00006 | [0.00000, 0.00012] | 0.00014 | [-0.00004, 0.00032] | 0.1839 |
| NBA | total | F1 | 1224 | -0.00010 | [-0.00028, 0.00007] | -0.00024 | [-0.00069, 0.00021] | 0.3128 |
| NBA | spread | F1 | 1224 | 0.00012 | [-0.00019, 0.00041] | 0.00032 | [-0.00047, 0.00114] | 0.4748 |
| NBA | total | F2 | 1225 | -0.00004 | [-0.00040, 0.00035] | -0.00023 | [-0.00117, 0.00068] | 0.8646 |
| NBA | spread | F2 | 1225 | -0.00000 | [-0.00014, 0.00014] | -0.00003 | [-0.00039, 0.00033] | 0.9965 |

## 5. STATIC & CREATIVE Walk-Forward Diagnostics (non-formal)
| sport | mkt | fold | STATIC_slope | STATIC_dBrier_vs_B1 | STATIC_dLL_vs_B1 | KALMAN-STATIC_dBrier | p_K_vs_ST |
|---|---|---|---|---|---|---|---|
| NCAAB | total | F1 | 0.040 | 0.00017 | 0.00034 | 0.00003 | 0.3478 |
| NCAAB | spread | F1 | -0.019 | 0.00001 | -0.00001 | 0.00002 | 0.2949 |
| NCAAB | total | F2 | -0.003 | 0.00017 | 0.00027 | -0.00001 | 0.7936 |
| NCAAB | spread | F2 | -0.020 | 0.00006 | 0.00013 | 0.00000 | 0.7736 |
| NBA | total | F1 | -0.003 | -0.00008 | -0.00018 | -0.00003 | 0.3788 |
| NBA | spread | F1 | -0.096 | 0.00010 | 0.00025 | 0.00002 | 0.7966 |
| NBA | total | F2 | -0.050 | -0.00004 | -0.00022 | 0.00001 | 1.0000 |
| NBA | spread | F2 | -0.058 | -0.00004 | -0.00014 | 0.00004 | 0.6057 |
| sport | mkt | fold | CREATIVE_dBrier_vs_B1 | CREATIVE_dLL_vs_B1 | CREATIVE-KALMAN_dBrier | p_CR_vs_K |
|---|---|---|---|---|---|---|
| NCAAB | total | F1 | 0.00008 | 0.00011 | -0.00012 | 0.2459 |
| NCAAB | spread | F1 | -0.00005 | -0.00022 | -0.00008 | 0.2849 |
| NCAAB | total | F2 | 0.00038 | 0.00092 | 0.00022 | 0.0540 |
| NCAAB | spread | F2 | 0.00029 | 0.00069 | 0.00023 | 0.0370 |
| NBA | total | F1 | 0.00023 | 0.00055 | 0.00033 | 0.2789 |
| NBA | spread | F1 | 0.00041 | 0.00122 | 0.00029 | 0.3148 |
| NBA | total | F2 | 0.00018 | 0.00042 | 0.00022 | 0.1079 |
| NBA | spread | F2 | 0.00028 | 0.00073 | 0.00028 | 0.2189 |
- Creative single-candidate WF top-8 by |OOS corr with residual| (t2735u):
| sport | mkt | fold | candidate | OOS_corr | slope | dBrier_vs_B1 | p_joint |
|---|---|---|---|---|---|---|---|
| NBA | spread | F1 | pace_trend | 0.0635 | -0.1439 | 0.00017 | 0.0300 |
| NBA | total | F2 | def_trend | 0.0552 | -0.0481 | 0.00016 | 0.6097 |
| NBA | total | F2 | rest_diff | 0.0484 | -0.2713 | 0.00024 | 0.4038 |
| NBA | spread | F2 | tpa_trend | -0.0437 | 6.6532 | 0.00014 | 0.0520 |
| NBA | total | F2 | pace_trend | -0.0432 | 0.1400 | 0.00014 | 0.5787 |
| NBA | spread | F2 | b2b_any | -0.0432 | -0.3694 | -0.00009 | 0.2659 |
| NBA | total | F2 | tpa_trend | 0.0424 | 10.3265 | -0.00007 | 0.7396 |
| NBA | spread | F1 | rest_diff | 0.0377 | 0.3043 | -0.00008 | 0.4608 |

## 6. Alt-Tail ECE Tests (F1+F2 pooled OOS)
| sport | mkt | cell | n | ECE_model | ECE_B1 | dECE | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | delta>=+10 alt-OVER | 91672 | 0.00485 | 0.01091 | -0.00606 | [-0.01079, 0.00225] | [-0.01098, 0.00321] | 0.1749 | 0.6013 |
| NCAAB | spread | abs(spread)<=4 close | 78624 | 0.00563 | 0.00549 | 0.00013 | [-0.00038, 0.00076] | [-0.00040, 0.00078] | 0.5137 | 0.6850 |
| NBA | total | delta>=+10 alt-OVER | 19592 | 0.00602 | 0.01088 | -0.00486 | [-0.00554, 0.00580] | [-0.00561, 0.00527] | 0.4588 | 0.6850 |
| NBA | spread | abs(spread)<=4 close | 15183 | 0.01376 | 0.01330 | 0.00046 | [-0.00124, 0.00189] | [-0.00129, 0.00185] | 0.9865 | 0.9965 |

## 7. F3 Dec-2026 Real Kalshi Ask Scoring Diagnostics
| sport | mkt | n | games | dates | n_alt | model_Brier | B1_Brier | mkt_Brier | model_LL | mkt_LL | model_ECE | mkt_ECE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 6530 | 634 | 17 | 5881 | 0.13945 | 0.14059 | 0.12753 | 0.45282 | 0.41399 | 0.05831 | 0.01077 |
| NCAAB | spread | 5510 | 642 | 17 | 4830 | 0.11700 | 0.11677 | 0.10713 | 0.38645 | 0.34752 | 0.04654 | 0.00871 |
| NBA | total | 3013 | 104 | 16 | 2909 | 0.15821 | 0.15828 | 0.15730 | 0.48193 | 0.47946 | 0.02120 | 0.01999 |
| NBA | spread | 3422 | 104 | 16 | 3133 | 0.16077 | 0.16077 | 0.15969 | 0.49051 | 0.48718 | 0.03148 | 0.03278 |

## 8. F3 Real-Ask Taker ROI Arms (exact ceil fees, alt legs)
| sport | mkt | n | games | dates | avg_px | hit | ROI | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | total | 4231 | 551 | 17 | 0.468 | 0.447 | -0.0704 | [-11.54%, -2.68%] | [-9.58%, -3.93%] | 0.0030 | 0.0480 |
| NCAAB | spread | 2647 | 563 | 17 | 0.484 | 0.467 | -0.0595 | [-9.86%, -1.99%] | [-9.01%, -3.20%] | 0.0060 | 0.0480 |
| NBA | total | 83 | 26 | 10 | 0.294 | 0.241 | -0.2233 | [-72.69%, +26.55%] | [-64.39%, +9.38%] | 0.3618 | 0.6850 |
| NBA | spread | 236 | 54 | 14 | 0.606 | 0.521 | -0.1660 | [-40.57%, +8.10%] | [-29.72%, -1.20%] | 0.1879 | 0.6013 |

## 9. Maker Fill-Conditional Simulation & Frozen Evaluator
| arm | n_matched | n_fill_bid | fill_rate_bid | y_all_bid | y_fill_bid | adverse_vs_all | ROI_fill_bid | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|---|
| F3_ROI|NCAAB|total|edge_alt | 354 | 31 | 0.088 | 0.441 | 0.226 | -0.2149 | -0.3705 | [-73.98%, +1.22%] | [-64.74%, +20.49%] |
| F3_ROI|NCAAB|spread|edge_alt | 337 | 37 | 0.110 | 0.531 | 0.811 | 0.2797 | 0.4613 | [+20.35%, +79.88%] | [+24.38%, +69.74%] |
| F3_ROI|NBA|total|edge_alt | 0 | None | - | - | - | - | - | - | - |
| F3_ROI|NBA|spread|edge_alt | 0 | None | - | - | - | - | - | - | - |
- Frozen evaluator: rows=18475 variant=F3_NCAAB_NBA_KALMAN_YES_all metrics={"n": 18475, "brier": 0.13976429, "brier_model": 0.13976429, "brier_market": 0.13236753, "brier_skill_vs_market": -0.05588046, "log_loss": 0.44475265, "ece_10bin": 0.03063833, "roi_pre_fee": -0.0558495, "roi_post_fee": -0.09844487, "hit_rate": 0.38690122, "p_value_roi_post_fee_le0": 0.99750125}
- Blind recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 18475, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 18475, "claimed": 18475.0, "units": "count", "recomputed": 18475, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.13976429, "claimed": 0.13976429, "units": "fraction", "recomputed": 0.13976429, "diff": 0.0, "status": "MATCH"}, {"claim_path"

## 10. Gates, Why & Next
- **Verdict:** `NO EDGE`.
- **Why:** No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close reached BH q<=0.05 with clustered CIs excluding 0; no alt-tail ECE cell passed BH q<=0.05; F3 real-ask taker ROI arms do not pass both gid+date CIs >0 with BH q<=0.05. Nearest F3 taker ROI arms=[{"id": "F3_ROI|NCAAB|spread|edge_alt", "n": 2647, "roi": -0.0595, "ci_gid": [-0.09860903, -0.01985705], "ci_date": [-0.09008944, -0.03197458], "q_bh": 0.04797601}, {"id": "F3_ROI|NCAAB|total|edge_alt", "n": 4231, "roi": -0.0704, "ci_gid": [-0.11544341, -0.02681095], "ci_date": [-0.09575974, -0.039262], "q_bh": 0.04797601}, {"id": "F3_ROI|NBA|spread|edge_alt", "n": 236, "roi": -0.166, "ci_gid": [-0.40568891, 0.08101909], "ci_date": [-0.29715274, -0.01202517], "q_bh": 0.60129935}, {"id": "F3_ROI|NBA|total|edge_alt", "n": 83, "roi": -0.2233, "ci_gid": [-0.72694377, 0.26551864], "ci_date": [-0.64391691, 0.0938165], "q_bh": 0.68499084}]. Maker fill-conditional diagnostic (shadow_sim, 10 ET dates <15, partial ticker coverage) positive bid-fill-ROI arms=[{"arm": "F3_ROI|NCAAB|spread|edge_alt", "n_matched": 337, "n_fill_bid": 37, "y_fill_bid": 0.81081081, "y_all_bid": 0.53115727, "adverse_vs_all_bid": 0.27965354, "roi_fill_bid": 0.46127618, "ci_fill_bid_gid": [0.20354046, 0.79881047], "ci_fill_bid_date": [0.24377217, 0.69742748]}]; this is diagnostic only and cannot substitute for the failed F1/F2 historical gate.
- **Next hypothesis:** Pre-register a forward shadow-fill maker test on Kalman regime-shift residual cells once the shadow cache covers 20+ ET dates of game total/spread quotes; jointly test a hierarchical cross-team shrinkage Kalman model and a discrete integer total point-mass grid.
- **Limitations:** Historical F1/F2 benchmark uses real-vig closing lines (NCAAB data/cbb/closing_lines.parquet medians over books; NBA ESPN/DraftKings closing lines) centered B1 constant symmetric Student-t; F3 uses real Kalshi asks with exact ceil fees and Kalshi-derived main lines (no zero-vig fair rows). NCAAB F3 legs were outcome-validated against results.jsonl; NBA F3 game-line outcomes come from box scores (results.jsonl has no settled NBA game-line tickers) and were validated against nba_v2 summary. Kalman filters are diagonal/scalar per dimension with fold-selected variance ratio; they do not model cross-team covariance or hierarchical shrinkage across teams. Maker sim shadow cache covers <15 ET dates so maker results are diagnostic only. Formal battery is pre-registered at 16 tests, so power is limited by design.
- **Artifacts:** script `fbq566_eq_hierarchical_bayesian_team_pace_efficiency_kalman.py`, JSON `fbq566_eq_hierarchical_bayesian_team_pace_efficiency_kalman.json`, MD `fbq566_eq_hierarchical_bayesian_team_pace_efficiency_kalman.md`, prereg `fbq566_eq_hierarchical_bayesian_team_pace_efficiency_kalman_prereg.json`.
