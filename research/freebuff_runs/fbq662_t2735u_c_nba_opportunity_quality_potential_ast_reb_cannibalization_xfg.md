# FBQ-662: NBA Opportunity Quality & Hidden Box-Score Luck (Potential-vs-Realized AST, Rebound Cannibalization, xFG%-FG% Regression & PBP Candidates)

Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | seed=6622026 | B=2000 gid/ET-date clustered bootstrap | runtime=209.9s

## 1. Hypothesis & design
- Test strictly prior-game, second-order non-public PBP/box microstructure features as residuals over `logit(B1_market_close)`: (a) high-usage (>22% USG) teammate-out usage redistribution shock, (b) unassisted-FG / secondary-creator touch proxy, (c) contested vs uncontested rebound cannibalization, (d) Q1 2-foul benching sensitivity x opponent/referee whistle rate, (e) backup-center rim-protection drop-off, (f) fatigue 3-in-4/4-in-6 x opponent transition pace, (g) rim-vs-3PT shot-zone geometry.
- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real Kalshi asks (15+ ET dates). Excluded Nov 28-29; ET `slate_date` joins; DNP excluded.
- Data reality (reported honestly): local PBP event data exist for 2025-26 (`summary_slim`, 1237 games) and 2026-27 (`nba_v2/summary`, 342 games through Dec 11) only; no 2023-24/2024-25 PBP exists locally. Therefore fixed F1/F2 tests use causal box-score microstructure proxies for all 5 concept families over all seasons, while exact PBP features are tested on a within-2025-26 chronological WF diagnostic (train Oct-Dec 2025 -> test Jan-Apr 2026) and on Dec-2026 F3 (trained on 2025-26 PBP rows).
- Models: L2-penalized logistic residual over `logit(B1_market_close)` offset; variants = BASE, BOX_MICRO, BOX_CREATIVE, PBP_MICRO, PBP_CREATIVE, HYBRID. t2735u invented candidate variables tested univariately and in creative variants.

## 2. Data & guardrail audit
| Audit | Value |
|---|---|
| NBA historical consensus_main YES legs | 73,146 |
| NBA translated_main_fair rows available (BANNED, unused) | 631,421 |
| NBA consensus_main fair==ask rate after filter | 0.000000 |
| F3 quote_time_log unique legs / ET dates | 66,491 / 24 |
| F3 NBA featured tickers / ET dates / games | 13,400 / 17 / 105 |
| F3 NBA main-line YES / main-line YES 35-70 | 5,064 / 881 |
| F3 unmatched box / DNP excluded | 0 / 0 |
| F3 ET date mismatch quote vs box | 0 |
| F3 coverage gate (15+ ET dates, 23k+ legs) | True |
| translated_main_fair rows used | 0 |
| Nov 28-29 excluded | Yes |
| PBP feature coverage (hist rows) | 0.317 (2025-26 only) |
| PBP feature coverage (F3 rows) | 1.000 |

## 3. Formal multiplicity & gates
- Formal tests=217, with p=217, BH q<=0.05=0, Holm q<=0.05=0.
- Hist F1 pass=False, F2 pass=False, matched F1&F2 specs=0.
- F3 Kalshi-mid score pass=False (0 cells); F3 real-ask taker ROI pass=False (0 arms).
- Maker shadow dates=10 (<15 => diagnostic only); maker |Delta_AS| pass=False.
- Gate definition: EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close (real-vig consensus_main; clustered gid+date 95% CI <0; BH q<=0.05) AND F3 NBA model beats Kalshi mid on Brier+LogLoss (clustered CI<0, BH q<=0.05) AND positive net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (both gid+date 95% CI>0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 B1 pass AND F3 Kalshi-mid score pass. Maker shadow cache covers 10 ET dates (<15) so maker is diagnostic only.

## 4. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)
| Fold | Best model/market | n | dBrier | dLogLoss | q_BH |
|---|---|---|---|---|---|
| F1 | BASE/ast | 6241 | -0.0003 | -0.0006 | 1.0000 |
| F2 | BOX_MICRO/tpm | 5484 | -0.0005 | -0.0010 | 1.0000 |

Top formal hist score cells (by BH q then p):
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| HIST|ast|F1|BASE|vs_B1 | 6241 | -0.0003 | -0.0006 | [-0.0007, 0.0001] | [-0.0007, 0.0002] | 1.0000 |
| HIST|tpm|F2|BOX_MICRO|vs_B1 | 5484 | -0.0005 | -0.0010 | [-0.0013, 0.0003] | [-0.0013, 0.0003] | 1.0000 |
| HIST|tpm|F2|BASE|vs_B1 | 5484 | -0.0002 | -0.0004 | [-0.0006, 0.0002] | [-0.0006, 0.0002] | 1.0000 |
| HIST|tpm|F2|BOX_CREATIVE|vs_B1 | 5484 | -0.0004 | -0.0008 | [-0.0013, 0.0005] | [-0.0013, 0.0005] | 1.0000 |
| HIST|reb|F1|BASE|vs_B1 | 6405 | -0.0000 | -0.0001 | [-0.0007, 0.0006] | [-0.0007, 0.0006] | 1.0000 |
| HIST|ast|F2|BASE|vs_B1 | 5638 | 0.0001 | 0.0002 | [-0.0004, 0.0006] | [-0.0005, 0.0006] | 1.0000 |
| HIST|ast|F2|BOX_MICRO|vs_B1 | 5638 | 0.0001 | 0.0004 | [-0.0006, 0.0009] | [-0.0006, 0.0009] | 1.0000 |
| HIST|POOLED|F2|BASE|vs_B1 | 23548 | 0.0001 | 0.0001 | [-0.0002, 0.0003] | [-0.0001, 0.0003] | 1.0000 |
| HIST|ast|F2|BOX_CREATIVE|vs_B1 | 5638 | 0.0004 | 0.0009 | [-0.0004, 0.0012] | [-0.0004, 0.0012] | 1.0000 |
| HIST|POOLED|F2|BOX_MICRO|vs_B1 | 23548 | 0.0002 | 0.0004 | [-0.0001, 0.0005] | [-0.0001, 0.0005] | 1.0000 |

## 5. PBP-exact within-2025-26 chronological WF diagnostic
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| PBP_WF|ast|BASE|vs_B1 | 2597 | 0.0005 | 0.0012 | [-0.0005, 0.0016] | [-0.0004, 0.0015] | 1.0000 |
| PBP_WF|reb|BASE|vs_B1 | 3005 | 0.0010 | 0.0021 | [0.0000, 0.0021] | [-0.0001, 0.0023] | 1.0000 |
| PBP_WF|ast|PBP_CREATIVE|vs_B1 | 2597 | 0.0021 | 0.0044 | [0.0002, 0.0041] | [0.0000, 0.0042] | 1.0000 |
| PBP_WF|ast|PBP_MICRO|vs_B1 | 2597 | 0.0021 | 0.0044 | [0.0003, 0.0041] | [0.0003, 0.0040] | 1.0000 |
| PBP_WF|ast|HYBRID|vs_B1 | 2597 | 0.0040 | 0.0086 | [0.0016, 0.0065] | [0.0016, 0.0066] | 1.0000 |
| PBP_WF|reb|HYBRID|vs_B1 | 3005 | 0.0040 | 0.0085 | [0.0015, 0.0066] | [0.0015, 0.0065] | 1.0000 |
| PBP_WF|pts|BASE|vs_B1 | 3124 | 0.0018 | 0.0037 | [0.0008, 0.0029] | [0.0008, 0.0029] | 1.0000 |
| PBP_WF|tpm|BASE|vs_B1 | 2632 | 0.0026 | 0.0054 | [0.0012, 0.0040] | [0.0011, 0.0041] | 1.0000 |
| PBP_WF|POOLED|BASE|vs_B1 | 11358 | 0.0009 | 0.0017 | [0.0003, 0.0014] | [0.0004, 0.0013] | 1.0000 |
| PBP_WF|pts|PBP_MICRO|vs_B1 | 3124 | 0.0038 | 0.0076 | [0.0022, 0.0053] | [0.0023, 0.0053] | 1.0000 |

## 6. F3 Dec-2026 NBA real Kalshi (Kalshi mid score / real ask taker ROI)
Top F3 Kalshi-mid score cells:
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| F3_SCORE|ast|BASE|main_yes | 1185 | -0.0003 | -0.0007 | [-0.0009, 0.0003] | [-0.0010, 0.0003] | 1.0000 |
| F3_SCORE|ast|BASE|all_yes | 2601 | -0.0003 | -0.0006 | [-0.0006, 0.0001] | [-0.0007, 0.0002] | 1.0000 |
| F3_SCORE|POOLED|BASE|main_yes | 5064 | -0.0000 | -0.0001 | [-0.0004, 0.0003] | [-0.0003, 0.0002] | 1.0000 |
| F3_SCORE|tpm|BASE|all_yes | 3509 | -0.0000 | -0.0002 | [-0.0004, 0.0003] | [-0.0005, 0.0004] | 1.0000 |
| F3_SCORE|POOLED|BASE|all_yes | 13400 | -0.0000 | -0.0001 | [-0.0002, 0.0002] | [-0.0002, 0.0001] | 1.0000 |
| F3_SCORE|reb|BASE|all_yes | 3790 | -0.0000 | -0.0000 | [-0.0005, 0.0005] | [-0.0005, 0.0005] | 1.0000 |
| F3_SCORE|pts|BASE|main_yes | 1372 | 0.0000 | 0.0000 | [-0.0004, 0.0004] | [-0.0002, 0.0004] | 1.0000 |
| F3_SCORE|ast|BOX_MICRO|main_yes | 1185 | -0.0001 | 0.0002 | [-0.0008, 0.0008] | [-0.0010, 0.0008] | 1.0000 |

Top F3 real-ask taker ROI arms:
| id | n | dates | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|
| F3_ROI|ast|BOX_CREATIVE|main_35_70 | 45 | 13 | 0.6889 | 21.28% | [-2.12%, 42.11%] | [-21.08%, 48.53%] | 1.0000 |
| F3_ROI|ast|PBP_MICRO|main_35_70 | 76 | 14 | 0.6579 | 15.37% | [-1.88%, 31.17%] | [1.17%, 27.66%] | 1.0000 |
| F3_ROI|tpm|PBP_CREATIVE|main_35_70 | 59 | 14 | 0.6949 | 12.42% | [-6.22%, 30.98%] | [-3.82%, 31.76%] | 1.0000 |
| F3_ROI|ast|BOX_MICRO|main_35_70 | 41 | 12 | 0.6341 | 12.21% | [-10.22%, 32.22%] | [-31.77%, 36.40%] | 1.0000 |
| F3_ROI|tpm|HYBRID|main_35_70 | 80 | 14 | 0.6500 | 11.88% | [-4.98%, 29.93%] | [-3.65%, 28.57%] | 1.0000 |
| F3_ROI|ast|PBP_CREATIVE|main_35_70 | 79 | 14 | 0.6203 | 11.41% | [-7.29%, 29.97%] | [0.82%, 26.39%] | 1.0000 |
| F3_ROI|tpm|PBP_MICRO|main_35_70 | 59 | 14 | 0.6949 | 9.86% | [-10.10%, 28.02%] | [-8.42%, 32.54%] | 1.0000 |
| F3_ROI|tpm|BOX_CREATIVE|main_35_70 | 50 | 14 | 0.6200 | 7.45% | [-15.63%, 31.20%] | [-15.39%, 30.03%] | 1.0000 |

## 7. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)
- shadow_cache_rows=9,989, shadow_nba_rows=5,536, shadow_dates=10 (<15 diagnostic only).
| arm | matched | n_fill_bid | y_fill_bid | adverse_bid | roi_fill_bid |
|---|---|---|---|---|---|
| F3_ROI|POOLED|PBP_CREATIVE|all | 188 | 33 | 0.7273 | -0.0227 | 3.27% |
| F3_ROI|POOLED|PBP_CREATIVE|main | 103 | 18 | 0.6111 | -0.0491 | 1.57% |
| F3_ROI|POOLED|BOX_CREATIVE|main | 61 | 9 | 0.6667 | 0.0273 | -5.06% |
| F3_ROI|POOLED|HYBRID|all | 362 | 77 | 0.5974 | -0.0628 | -8.64% |
| F3_ROI|POOLED|BOX_CREATIVE|all | 117 | 25 | 0.6800 | -0.0209 | -8.65% |

## 8. t2735u creative candidate variables
| id | n | dBrier | dLL | q_BH |
|---|---|---|---|---|
| T2735U_BOX|F2|box_rim_geo_x_opp_paint | 23548 | 0.0000 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|box_backup_c_dropoff_x_rim | 23548 | 0.0000 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|box_tpa_x_opp_tpa | 23548 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|box_q1_foul_x_whistle | 23548 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|box_fatigue_x_opp_pace | 23548 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|box_c_out_x_reb | 23548 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|box_creator_x_teammate_out | 23548 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|box_foul_draw_x_opp_ota_crew | 23548 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F2|teammate_out_x_usg | 23548 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F2|box_usage_x_teammate_out | 23548 | 0.0001 | 0.0002 | 1.0000 |

## 9. Frozen evaluator + blind recompute (primary F3 predictions)
- primary variant=PBP_CREATIVE; preds_rows=13,400; metrics={"n": 13400, "brier": 0.13550988952653686, "brier_model": 0.13550988952653686, "brier_market": 0.13514781343283583, "brier_skill_vs_market": -0.002679111740723661, "log_loss": 0.434004765051186, "ece_10bin": 0.010527418808569895, "roi_pre_fee": -0.0015703845674845283, "roi_post_fee": -0.04643355113626466, "hit_rate": 0.3984328358208955, "p_value_roi_post_fee_le0": 0.9725137431284357}
- blind_recompute result=REPRO_OK_NO_EDGE
- predictions parquet: deleted after evaluation per non-winner disk hygiene.

## 10. Why it missed / next hypothesis
- No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at clustered CI<0 & BH q<=0.05 and/or no F3 NBA model beat Kalshi mid on both Brier+LogLoss with BH q<=0.05 and/or no real-ask taker arm had positive post-fee ROI with both gid+date 95% CI>0 at BH q<=0.05. Box-proxy microstructure features did not add residual signal over real-vig closing lines; PBP-exact features are only available from 2025-26 onward locally.
- Next: Non-public PBP microstructure features are largely absorbed by real-vig closing and Kalshi mid; if revisited, require full multi-season PBP coverage and test sparse pre-tip injury/lineup-confirmed absence states with larger sample sizes.

## 11. Limitations & artifacts
- Local PBP event data start in 2025-26; fixed F1/F2 folds use box-score microstructure proxies. Exact PBP features are evaluated on within-2025-26 chronological WF and F3 only.
- No historical 2023-26 Kalshi mid exists locally; F1/F2 calibration gates use real-vig B1_market_close (consensus_main fair != ask), F3 uses Kalshi mid and real Kalshi asks.
- Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.
- Teammate-out state is proxied by whether a high-usage (>22% USG) teammate missed the team's immediately previous game (strictly prior); true pre-tip injury reports are available only for 2026-27 partial dates and are not used for historical folds.
- PBP Q1 2-foul benching is parsed from play-by-play substitutions; players with zero PBP events are omitted from PBP rolling windows.
- Script: `fbq662_t2735u_c_nba_opportunity_quality_potential_ast_reb_cannibalization_xfg.py`; JSON: `fbq662_t2735u_c_nba_opportunity_quality_potential_ast_reb_cannibalization_xfg.json`; Report: `fbq662_t2735u_c_nba_opportunity_quality_potential_ast_reb_cannibalization_xfg.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Zero live wiring, zero bets/API/secrets; zero SQLite opened; all new files inside research/freebuff_runs/.
