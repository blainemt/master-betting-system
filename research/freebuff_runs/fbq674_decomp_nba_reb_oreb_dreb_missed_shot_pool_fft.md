# FBQ-674: Exact NBA Rebound Decomposition (REB = OREB + DREB) from Expected Missed-Shot Pool (FFT PMF)

Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | seed=6742026 | B=2000 gid/ET-date clustered bootstrap | runtime=90.1s

## 1. Hypothesis & design
- Model NBA player rebounds as an exact discrete convolution `REB = OREB + DREB` via FFT of channel NB2/ZINB PMFs. Expected OREB is driven by the own-team missed-shot pool `FGA*(1-FG%)` projected from strictly-prior team offense x opponent defense and pace; expected DREB is driven by the opponent missed-shot pool. Long-rebound 3PA-fraction and teammate-cannibalization (shrinkage toward positional channel shares + teammate rebound-share competition) modulate each channel.
- Fixed chronological WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 KXNBAREB real Kalshi asks (17 ET dates). Excluded Nov 28-29; ET `slate_date` joins; DNP excluded.
- Baselines: F1/F2 real-vig `consensus_main` closing fair (`B1_market_close`, fair != ask; zero `translated_main_fair`); F3 Kalshi mid (`(yes_bid+yes_ask)/2`) and real YES/NO asks with exact ceil taker fee. No historical Kalshi mid exists locally, so F1/F2 use B1_market_close only (honest limitation).
- Models: `FFT_RAW` (uncalibrated structural PMF), `FFT_PLATT` (2-param Platt calibration on train seasons), `FFT_RESID_CORE`, `FFT_RESID_STRUCT`, `FFT_RESID_CREATIVE` (L2 logistic residual over `logit(market)`) and `FFT_PBP_STRUCT` (2025-26 PBP training diagnostic). t2735u invented box/PBP candidates WF-tested univariately.
- Structural parameters fitted per fold on prior-season box rows only: positional channel rates, empirical-Bayes shrinkage `k=8`, Poisson-regression long-3PA and teammate-cannibalization slopes, NB2 dispersion and zero-inflation. No test-season leakage; no test-game box stats used in features.

## 2. Data & guardrail audit
| Audit | Value |
|---|---|
| NBA consensus_main REB YES legs | 18,938 |
| NBA translated_main_fair rows available (BANNED, unused) | 631,421 |
| NBA consensus_main fair==ask rate after filter | 0.000000 |
| F3 quote_time_log unique legs / ET dates | 66,491 / 24 |
| F3 KXNBAREB tickers / ET dates / games | 3,790 / 17 / 105 |
| F3 KXNBAREB main-line YES | 1,334 |
| F3 unmatched box / DNP excluded | 0 / 0 |
| F3 ET date mismatch quote vs box | 0 |
| F3 coverage gate (15+ ET dates, 23k+ legs) | True |
| translated_main_fair rows used | 0 |
| Nov 28-29 excluded | Yes |

## 3. Structural decomposition fit audit
- F3 struct fit: n_fit=83,271; r_o=8.5634, r_d=18.8124, pi0_o=0.0152, pi0_d=0.0225; beta_o=[8.543684902467613e-05, 0.0097444535783892], beta_d=[0.17022788638656944, -0.010675145595723206]; Platt=[0.17562327485194082, -0.056021970189963806].
- F3 feature match share: 1.0000; PBP match share=1.0000; hist legs train=18,612; PBP 2025-26 train rows=5,846.
- F1: n_train=6,086, n_test=6,398, gid_overlap=0, r_o=7.2375, r_d=17.1916, beta_o=[-0.12076448562598012, 0.06355822156127702], beta_d=[0.2760639144537174, 0.05740940612176423].
- F2: n_train=12,484, n_test=6,128, gid_overlap=0, r_o=7.6368, r_d=18.8063, beta_o=[0.0005573642537468433, 0.02853144389471891], beta_d=[0.2805434783723083, 0.00276364237174143].

## 4. Formal multiplicity & gates
- Formal tests=84, with p=84, BH q<=0.05=0, Holm q<=0.05=0, family BH=0.
- Hist F1 pass=False, F2 pass=False, matched F1&F2 specs=[].
- F3 Kalshi-mid score pass=False (0 cells); F3 real-ask taker ROI pass=False (0 arms); maker shadow dates=10 (<15 diagnostic); maker AS pass=False.

## 5. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)
| Fold | Best model | n | dBrier | dLogLoss | q_BH |
|---|---|---|---|---|---|
| F1 | FFT_RESID_CORE | 6398 | 0.0001 | 0.0002 | 1.0000 |
| F2 | FFT_RESID_CORE | 6128 | 0.0004 | 0.0008 | 1.0000 |

Top formal hist score cells (by BH q then p):
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| HIST|reb|F1|FFT_RESID_CORE|vs_B1 | 6398 | 0.0001 | 0.0002 | [-0.0006, 0.0008] | [-0.0006, 0.0008] | 1.0000 |
| HIST|reb|F2|FFT_RESID_CORE|vs_B1 | 6128 | 0.0004 | 0.0008 | [-0.0001, 0.0010] | [-0.0001, 0.0009] | 1.0000 |
| HIST|reb|F2|FFT_RESID_STRUCT|vs_B1 | 6128 | 0.0015 | 0.0031 | [0.0007, 0.0024] | [0.0006, 0.0024] | 1.0000 |
| HIST|reb|F2|FFT_RESID_CREATIVE|vs_B1 | 6128 | 0.0020 | 0.0041 | [0.0009, 0.0031] | [0.0009, 0.0031] | 1.0000 |
| HIST|reb|F1|FFT_RESID_STRUCT|vs_B1 | 6398 | 0.0022 | 0.0046 | [0.0009, 0.0036] | [0.0008, 0.0037] | 1.0000 |
| HIST|reb|F1|FFT_RESID_CREATIVE|vs_B1 | 6398 | 0.0022 | 0.0046 | [0.0009, 0.0036] | [0.0009, 0.0036] | 1.0000 |
| HIST|reb|F2|FFT_PLATT|vs_B1 | 6128 | 0.0023 | 0.0045 | [0.0010, 0.0035] | [0.0011, 0.0034] | 1.0000 |
| HIST|reb|F1|FFT_PLATT|vs_B1 | 6398 | 0.0027 | 0.0057 | [0.0013, 0.0042] | [0.0013, 0.0042] | 1.0000 |
| HIST|reb|F2|FFT_RAW|vs_B1 | 6128 | 0.0152 | 0.0384 | [0.0117, 0.0186] | [0.0121, 0.0185] | 1.0000 |
| HIST|reb|F1|FFT_RAW|vs_B1 | 6398 | 0.0157 | 0.0435 | [0.0124, 0.0191] | [0.0125, 0.0191] | 1.0000 |

## 6. F3 Dec-2026 KXNBAREB real Kalshi (Kalshi mid score / real ask taker ROI)
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| F3_SCORE|FFT_PBP_STRUCT|main_yes | 1334 | -0.0007 | -0.0020 | [-0.0025, 0.0013] | [-0.0027, 0.0015] | 1.0000 |
| F3_SCORE|FFT_RESID_CORE|all_yes | 3790 | -0.0000 | -0.0001 | [-0.0004, 0.0004] | [-0.0005, 0.0004] | 1.0000 |
| F3_SCORE|FFT_RESID_STRUCT|main_yes | 1334 | 0.0004 | 0.0010 | [-0.0008, 0.0015] | [-0.0008, 0.0015] | 1.0000 |
| F3_SCORE|FFT_RESID_CORE|main_yes | 1334 | 0.0003 | 0.0008 | [-0.0006, 0.0011] | [-0.0004, 0.0009] | 1.0000 |
| F3_SCORE|FFT_RESID_STRUCT|all_yes | 3790 | 0.0002 | 0.0006 | [-0.0003, 0.0008] | [-0.0005, 0.0008] | 1.0000 |
| F3_SCORE|FFT_RESID_CREATIVE|main_yes | 1334 | 0.0006 | 0.0017 | [-0.0005, 0.0018] | [-0.0006, 0.0017] | 1.0000 |
| F3_SCORE|FFT_RESID_CREATIVE|all_yes | 3790 | 0.0004 | 0.0012 | [-0.0002, 0.0009] | [-0.0002, 0.0010] | 1.0000 |
| F3_SCORE|FFT_PBP_STRUCT|all_yes | 3790 | 0.0005 | 0.0020 | [-0.0005, 0.0015] | [-0.0004, 0.0014] | 1.0000 |
| F3_SCORE|FFT_RAW|main_yes | 1334 | 0.0095 | 0.0265 | [0.0041, 0.0149] | [0.0061, 0.0134] | 1.0000 |
| F3_SCORE|FFT_RAW|all_yes | 3790 | 0.0068 | 0.0216 | [0.0040, 0.0097] | [0.0050, 0.0087] | 1.0000 |
| id | n | dates | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|
| F3_ROI|FFT_PBP_STRUCT|main | 379 | 17 | 0.5145 | 2.82% | [-5.50%, 11.83%] | [-3.13%, 9.34%] | 1.0000 |
| F3_ROI|FFT_RESID_STRUCT|main | 196 | 16 | 0.7347 | -0.09% | [-9.05%, 8.24%] | [-9.66%, 11.31%] | 1.0000 |
| F3_ROI|FFT_RESID_STRUCT|all | 451 | 16 | 0.7894 | -0.37% | [-5.01%, 3.86%] | [-6.41%, 5.94%] | 1.0000 |
| F3_ROI|FFT_RESID_CREATIVE|main | 236 | 16 | 0.7203 | -2.21% | [-9.70%, 4.70%] | [-10.03%, 4.51%] | 1.0000 |
| F3_ROI|FFT_RESID_CORE|main | 33 | 10 | 0.6061 | -8.47% | [-33.66%, 15.16%] | [-38.61%, 12.49%] | 1.0000 |
| F3_ROI|FFT_RESID_CREATIVE|all | 537 | 16 | 0.7840 | -1.75% | [-6.08%, 2.24%] | [-6.39%, 1.68%] | 1.0000 |
| F3_ROI|FFT_PBP_STRUCT|all | 890 | 17 | 0.4090 | -2.68% | [-10.13%, 5.44%] | [-8.08%, 2.37%] | 1.0000 |
| F3_ROI|FFT_RESID_CORE|all | 80 | 14 | 0.6875 | -9.66% | [-22.87%, 3.79%] | [-29.80%, 4.65%] | 1.0000 |

## 7. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)
- shadow_cache_rows=9,989, shadow_nba_rows=5,536, shadow_dates=10 (<15 diagnostic only).
| arm | matched | n_fill_bid | y_fill_bid | adverse_bid | roi_fill_bid |
|---|---|---|---|---|---|
| F3_ROI|FFT_PBP_STRUCT|all | 219 | 16 | 0.4375 | 0.1087 | 17.45% |
| F3_ROI|FFT_PBP_STRUCT|main | 92 | 10 | 0.4000 | -0.0891 | 13.64% |
| F3_ROI|FFT_RESID_STRUCT|main | 37 | 5 | 0.8000 | 0.0432 | 11.73% |
| F3_ROI|FFT_RESID_CREATIVE|all | 118 | 15 | 0.8667 | 0.0785 | 8.97% |
| F3_ROI|FFT_RESID_STRUCT|all | 97 | 15 | 0.8667 | 0.0316 | 8.60% |

## 8. t2735u creative candidate variables
| id | n | dBrier | dLL | q_BH |
|---|---|---|---|---|
| T2735U_BOX|F1|cr_hhi_x_share | 6398 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F1|cr_long3_x_oreb_share | 6398 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F1|cr_poolpace_x_share | 6398 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F1|cr_b2b_x_pool | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_opp_miss_x_dreb_pp36 | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_pos_x_opplong3 | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_channel_x_linez | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_cannibal_x_tout | 6398 | 0.0001 | 0.0001 | 1.0000 |
| T2735U_BOX|F1|cr_oreb_pool_x_share | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_dreb_pool_x_share | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_long3_x_dreb_share | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_rest_x_reb36 | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_tout_x_oreb_rate | 6398 | 0.0001 | 0.0002 | 1.0000 |
| T2735U_BOX|F1|cr_miss_e_x_rate_diff | 6398 | 0.0001 | 0.0003 | 1.0000 |
| T2735U_BOX|F1|cr_cannibal_x_share | 6398 | 0.0003 | 0.0007 | 1.0000 |
| T2735U_PBP|2025-26|pbp_team_long_frac10 | 3005 | 0.0005 | 0.0010 | 1.0000 |
- PBP diagnostic coverage: 2025-26 legs=5,846; train/test rows=2,841/3,005.

## 9. Frozen evaluator + blind recompute (primary F3 predictions)
- primary variant=FFT_RESID_CREATIVE; preds_rows=3,790; metrics={"n": 3790, "brier": 0.13388082807347718, "brier_model": 0.13388082807347718, "brier_market": 0.13349955804749342, "brier_skill_vs_market": -0.002855964705501979, "log_loss": 0.4301514866776529, "ece_10bin": 0.01788700392423045, "roi_pre_fee": -0.019119863532129674, "roi_post_fee": -0.06056173264027544, "hit_rate": 0.43218997361477574, "p_value_roi_post_fee_le0": 0.936031984007996}
- blind_recompute result=REPRO_OK_NO_EDGE
- predictions parquet: deleted after evaluation per non-winner disk hygiene.

## 10. Why it missed / next hypothesis
- No matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close at clustered CI<0 & BH q<=0.05 and/or no F3 KXNBAREB model beat Kalshi mid on both Brier+LogLoss with BH q<=0.05 and/or no real-ask taker arm had positive post-fee ROI with both gid+date 95% CI>0 at BH q<=0.05. The missed-shot-pool rebound decomposition PMF is well calibrated but adds little over real-vig closing and Kalshi mid at the available line granularity.
- Next: Rebound decomposition residuals over market are near zero; if revisited, test in-game live rebound pace / foul-trouble states and exact PBP rebound locations with full multi-season PBP coverage and larger F3 samples.

## 11. Limitations & artifacts
- No historical 2023-26 Kalshi mid exists locally; F1/F2 probability gates use real-vig B1_market_close (consensus_main fair != ask), F3 uses Kalshi mid and real Kalshi asks.
- Teammate-cannibalization and absence shocks are proxied from strictly-prior box-score player shares and the immediately previous team-game roster (availability pre-tip unknown).
- PBP exact rebound features exist locally only for 2025-26 summary_slim and 2026-27 raw summaries through Dec-11; PBP diagnostics are within-2025-26 WF and a 2025-26-trained F3 variant only.
- Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.
- F3 KXNBAREB panel uses 17 ET dates and 3,790 paired real-ask tickers; global quote_time_log coverage is 66,491 legs / 24 ET dates.
- Script: `fbq674_decomp_nba_reb_oreb_dreb_missed_shot_pool_fft.py`; JSON: `fbq674_decomp_nba_reb_oreb_dreb_missed_shot_pool_fft.json`; Report: `fbq674_decomp_nba_reb_oreb_dreb_missed_shot_pool_fft.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Zero live wiring, zero bets/API/secrets; zero SQLite opened; all new files inside research/freebuff_runs/.
