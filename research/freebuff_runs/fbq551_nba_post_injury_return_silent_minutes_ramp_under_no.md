# FBQ-551: NBA Post-Injury Return Games (First 1-3 Games Back After >=5g Absence): Silent Minutes-Restriction Ramp -> Star PTS/REB/AST NO & Bench YES
Generated: 2026-12-25T14:31:53.257368+00:00 | Seed: 5512026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Stars returning from >=5-game injury/absence gaps play 4-8 fewer minutes than prior averages in games 1-3 back even without an official public minutes cap, shifting usage to secondary starters. Test the causal games-since-return x absence-length interaction (and two-sided staff/bench mechanism) strictly over logit(B1_market_close).
- Star NO hypothesis: returning star PTS/REB/AST NO sides are underpriced by the market close; Bench YES hypothesis: rotation non-star teammates' YES sides are underpriced. Counter-hypothesis: regime effects are already priced in real-vig close / real Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.

## Data & Fixed Split
- Historical F1/F2 real-vig `consensus_main` ONLY: total legs=949,971; banned translated_main_fair rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; featured legs=104,774; by_season={'2023-24': 35190, '2024-25': 35924, '2025-26': 33660}; base join match=1.0000; line match=1.0000; alt_dist nonzero=0.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=492, quote rows=2,951,200; Dec ET settled dates=19, valid settled ticker-sides=57,444; NBA prop tickers=9,998 across 16 ET dates; entry ticker-sides=19,787; main-line sides=7,783; matched box=19,787; DNP excluded=0; unmatched=0; featured OOS rows=19,119 over 16 ET dates and 104 games; featured star-return rows=43, bench-return rows=28.
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; multi-date gate (15+ dates, 23k+ valid sides)=True.
- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).
- Causal box features: strictly prior box games only. Rotation = >=5 appearances in prior 10 team games and median min>=12; star = rotation and (median min>=24 or prior usage share>=0.13). Return ramp gsr in {1,2,3} after entering gap >=5 team games; absence length carried across the ramp; team returning-star aggregates and bench teammate flag (rotation non-star teammate of a returning star).

## Empirical Box Coupling (Strictly Prior-Causal Return Regime vs Realized Box Outcomes)
| Comparison | Metric | n_high | n_low | Mean delta high | Mean delta low | Delta | CI_gid | CI_date | p_cons |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| star_ret_vs_star_normal | min | 137 | 34409 | -0.8861 | -0.2508 | -0.6353 | [-1.7685, 0.4629] | [-1.7851, 0.4943] | 0.8656 |
| star_ret_vs_star_normal | pts | 137 | 34409 | -0.2978 | -0.1347 | -0.1631 | [-1.5998, 1.2345] | [-1.5604, 1.1512] | 0.6112 |
| star_ret_vs_star_normal | reb | 137 | 34409 | 0.1533 | -0.0659 | 0.2191 | [-0.2481, 0.7324] | [-0.2645, 0.7184] | 0.1934 |
| star_ret_vs_star_normal | ast | 137 | 34409 | -0.0190 | 0.0049 | -0.0239 | [-0.3322, 0.3168] | [-0.3486, 0.2894] | 0.5807 |
| star_ret_vs_star_normal | usg | 137 | 34409 | -0.0032 | 0.0000 | -0.0033 | [-0.0090, 0.0028] | [-0.0094, 0.0024] | 0.8731 |
| star_g1_vs_star_normal | min | 52 | 34409 | -3.5577 | -0.2508 | -3.3069 | [-5.2129, -1.3875] | [-5.2280, -1.5303] | 1.0000 |
| star_g1_vs_star_normal | pts | 52 | 34409 | -2.0423 | -0.1347 | -1.9076 | [-3.8522, -0.0131] | [-3.9088, -0.0921] | 0.9765 |
| star_g1_vs_star_normal | reb | 52 | 34409 | -0.6769 | -0.0659 | -0.6111 | [-1.3373, 0.1616] | [-1.3114, 0.1177] | 0.9510 |
| star_g1_vs_star_normal | ast | 52 | 34409 | -0.1808 | 0.0049 | -0.1857 | [-0.6548, 0.3364] | [-0.6505, 0.3047] | 0.7846 |
| star_g1_vs_star_normal | usg | 52 | 34409 | -0.0092 | 0.0000 | -0.0092 | [-0.0187, 0.0007] | [-0.0197, 0.0007] | 0.9705 |
| star_g2_3_vs_star_normal | min | 85 | 34409 | 0.7482 | -0.2508 | 0.9990 | [-0.4330, 2.3484] | [-0.3655, 2.3760] | 0.0800 |
| star_g2_3_vs_star_normal | pts | 85 | 34409 | 0.7694 | -0.1347 | 0.9041 | [-0.8839, 2.7550] | [-0.8845, 2.7290] | 0.1659 |
| star_g2_3_vs_star_normal | reb | 85 | 34409 | 0.6612 | -0.0659 | 0.7270 | [0.0779, 1.3253] | [0.0976, 1.3492] | 0.0130 |
| star_g2_3_vs_star_normal | ast | 85 | 34409 | 0.0800 | 0.0049 | 0.0751 | [-0.3458, 0.4820] | [-0.3060, 0.4733] | 0.3693 |
| star_g2_3_vs_star_normal | usg | 85 | 34409 | 0.0004 | 0.0000 | 0.0004 | [-0.0069, 0.0081] | [-0.0069, 0.0080] | 0.4743 |
| bench_ret_vs_bench_normal | min | 413 | 21599 | -0.6783 | 0.5802 | -1.2585 | [-2.0242, -0.4544] | [-2.0411, -0.4420] | 0.9985 |
| bench_ret_vs_bench_normal | pts | 413 | 21599 | -0.0686 | 0.3593 | -0.4280 | [-0.9659, 0.1338] | [-0.9374, 0.1241] | 0.9375 |
| bench_ret_vs_bench_normal | reb | 413 | 21599 | -0.0443 | 0.1074 | -0.1517 | [-0.4150, 0.1299] | [-0.4017, 0.1204] | 0.8616 |
| bench_ret_vs_bench_normal | ast | 413 | 21599 | 0.0661 | 0.0703 | -0.0042 | [-0.1625, 0.1597] | [-0.1614, 0.1621] | 0.5302 |
| bench_ret_vs_bench_normal | usg | 413 | 21599 | -0.0020 | 0.0010 | -0.0030 | [-0.0061, 0.0005] | [-0.0065, 0.0006] | 0.9530 |

## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; positive dBrier/dL = improvement; primary CREATIVE_LOGIT, with RAMP_LOGIT in JSON)
| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | ALL_MAIN | 35924 | 0.2468 | 0.2471 | -0.0003 | [-0.0008, 0.0002] | [-0.0007, 0.0001] | -0.0006 | [-0.0017, 0.0003] | 1.0000 | 1.0000 |
| F1 | RET_ALL | 420 | 0.2457 | 0.2483 | -0.0026 | [-0.0153, 0.0106] | [-0.0146, 0.0112] | -0.0074 | [-0.0359, 0.0217] | 1.0000 | 1.0000 |
| F1 | STAR_RET_G1_3 | 100 | 0.2472 | 0.2584 | -0.0113 | [-0.0451, 0.0305] | [-0.0447, 0.0301] | -0.0309 | [-0.1083, 0.0664] | 1.0000 | 1.0000 |
| F1 | STAR_RET_NO | 50 | 0.2472 | 0.2584 | -0.0113 | [-0.0452, 0.0286] | [-0.0449, 0.0296] | -0.0309 | [-0.1093, 0.0596] | 1.0000 | 1.0000 |
| F1 | STAR_RET_G1 | 36 | 0.2576 | 0.2823 | -0.0247 | [-0.0449, -0.0052] | [-0.0452, -0.0050] | -0.0655 | [-0.1263, -0.0094] | 1.0000 | 1.0000 |
| F1 | STAR_RET_G2_3 | 64 | 0.2413 | 0.2450 | -0.0037 | [-0.0557, 0.0566] | [-0.0573, 0.0566] | -0.0114 | [-0.1307, 0.1247] | 1.0000 | 1.0000 |
| F1 | BENCH_RET_ALL | 190 | 0.2452 | 0.2601 | -0.0149 | [-0.0452, 0.0162] | [-0.0447, 0.0168] | -0.0316 | [-0.0973, 0.0358] | 1.0000 | 1.0000 |
| F1 | BENCH_RET_YES | 95 | 0.2452 | 0.2601 | -0.0149 | [-0.0468, 0.0162] | [-0.0459, 0.0169] | -0.0316 | [-0.1004, 0.0343] | 1.0000 | 1.0000 |
| F1 | RET_BENCH_UNION | 290 | 0.2459 | 0.2595 | -0.0136 | [-0.0360, 0.0136] | [-0.0352, 0.0143] | -0.0313 | [-0.0811, 0.0286] | 1.0000 | 1.0000 |
| F2 | ALL_MAIN | 33660 | 0.2470 | 0.2470 | 0.0000 | [-0.0004, 0.0004] | [-0.0003, 0.0004] | 0.0000 | [-0.0008, 0.0008] | 1.0000 | 1.0000 |
| F2 | RET_ALL | 382 | 0.2440 | 0.2430 | 0.0010 | [-0.0098, 0.0117] | [-0.0095, 0.0114] | 0.0005 | [-0.0234, 0.0238] | 1.0000 | 1.0000 |
| F2 | STAR_RET_G1_3 | 94 | 0.2547 | 0.2490 | 0.0057 | [-0.0260, 0.0374] | [-0.0264, 0.0373] | 0.0042 | [-0.0688, 0.0757] | 1.0000 | 1.0000 |
| F2 | STAR_RET_NO | 47 | 0.2547 | 0.2490 | 0.0057 | [-0.0261, 0.0376] | [-0.0259, 0.0377] | 0.0043 | [-0.0705, 0.0755] | 1.0000 | 1.0000 |
| F2 | STAR_RET_G1 | 30 | 0.2523 | 0.2557 | -0.0034 | [-0.0253, 0.0212] | [-0.0253, 0.0212] | -0.0086 | [-0.0568, 0.0442] | 1.0000 | 1.0000 |
| F2 | STAR_RET_G2_3 | 64 | 0.2558 | 0.2458 | 0.0100 | [-0.0370, 0.0539] | [-0.0346, 0.0558] | 0.0103 | [-0.1007, 0.1109] | 1.0000 | 1.0000 |
| F2 | BENCH_RET_ALL | 170 | 0.2469 | 0.2481 | -0.0012 | [-0.0062, 0.0044] | [-0.0065, 0.0044] | -0.0024 | [-0.0128, 0.0092] | 1.0000 | 1.0000 |
| F2 | BENCH_RET_YES | 85 | 0.2469 | 0.2481 | -0.0012 | [-0.0064, 0.0042] | [-0.0067, 0.0044] | -0.0024 | [-0.0130, 0.0089] | 1.0000 | 1.0000 |
| F2 | RET_BENCH_UNION | 264 | 0.2497 | 0.2484 | 0.0012 | [-0.0103, 0.0126] | [-0.0103, 0.0125] | -0.0000 | [-0.0275, 0.0254] | 1.0000 | 1.0000 |

## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit on RET_BENCH_UNION; positive dBrier = beats B1)
- star_ret_x_team_pace_under: mean_dBrier=0.00210, pass_both_folds_all_metrics=False
- star_ret_x_prior_min_under: mean_dBrier=0.00182, pass_both_folds_all_metrics=False
- star_ramp_decay_under: mean_dBrier=0.00060, pass_both_folds_all_metrics=False
- bench_x_prior_usg_over: mean_dBrier=0.00001, pass_both_folds_all_metrics=False
- star_ret_g1_b2b_under: mean_dBrier=-0.00000, pass_both_folds_all_metrics=False
- star_ret_x_abs_ge10_under: mean_dBrier=-0.00000, pass_both_folds_all_metrics=False
- bench_x_abs_ge10_over: mean_dBrier=-0.00000, pass_both_folds_all_metrics=False
- bench_prev_usage_gain_over: mean_dBrier=-0.00000, pass_both_folds_all_metrics=False
- bench_x_star_g1_over: mean_dBrier=-0.00030, pass_both_folds_all_metrics=False
- star_ret_prev_min_delta_under: mean_dBrier=-0.00090, pass_both_folds_all_metrics=False

## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)
| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| ALL_MAIN | 7503 | 16 | 0.500 | 0.507 | 0.1791 | 0.1796 | 0.0005 | -4.90% | [-5.0%, -4.8%] | [-5.0%, -4.8%] | 1.0000 | 741 | -1.40% | [-5.5%, +2.5%] |
| MAIN_35_65 | 947 | 16 | 0.474 | 0.487 | 0.2341 | 0.2347 | 0.0006 | -6.54% | [-8.7%, -4.3%] | [-8.1%, -5.2%] | 1.0000 | 136 | -1.33% | [-15.7%, +12.2%] |
| RET_ALL | 74 | 8 | 0.500 | 0.508 | 0.1417 | 0.1593 | 0.0176 | -4.64% | [-5.1%, -4.3%] | [-5.1%, -4.3%] | 1.0000 | 16 | -7.41% | [-38.5%, +21.7%] |
| STAR_RET_G1_3 | 18 | 3 | 0.500 | 0.509 | 0.1060 | 0.1638 | 0.0578 | -5.06% | [-6.2%, -4.2%] | [-6.2%, -4.2%] | 1.0000 | 8 | -20.00% | [-100.0%, +23.0%] |
| STAR_RET_NO | 9 | 3 | 0.333 | 0.470 | 0.1060 | 0.1638 | 0.0578 | -31.66% | [-100.0%, +7.0%] | [-100.0%, +7.0%] | - | 5 | -33.11% | [-100.0%, +22.7%] |
| STAR_RET_G2_3 | 18 | 3 | 0.500 | 0.509 | 0.1060 | 0.1638 | 0.0578 | -5.06% | [-6.2%, -4.2%] | [-6.2%, -4.2%] | 1.0000 | 8 | -20.00% | [-100.0%, +23.0%] |
| BENCH_RET_ALL | 16 | 3 | 0.500 | 0.511 | 0.2298 | 0.2371 | 0.0073 | -5.10% | [-5.7%, -4.8%] | [-5.7%, -4.8%] | 1.0000 | 1 | -100.00% | - |
| BENCH_RET_YES | 8 | 3 | 0.250 | 0.407 | 0.2298 | 0.2371 | 0.0073 | -41.00% | [-100.0%, +81.8%] | [-100.0%, +81.8%] | - | 1 | -100.00% | - |
| RET_BENCH_UNION | 34 | 5 | 0.500 | 0.510 | 0.1643 | 0.1983 | 0.0341 | -5.08% | [-5.7%, -4.5%] | [-5.7%, -4.5%] | 1.0000 | 9 | -22.18% | [-100.0%, +16.3%] |

## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, strict min ask <= L pre-tip, B=2000; diagnostic only: 10 ET dates <15, no maker-ROI EDGE claim)
- Shadow cache rows=4,153; NBA matched rows=4,017; dates=9 (2026-12-08..2026-12-21); DNP excluded=0; unmatched=0.
| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| SH_RET_ALL | bid | 30 | 2 | 0.067 | 1.000 | 0.5000 | +25.79% | [+20.5%, +31.6%] | [+20.5%, +31.6%] |
| SH_RET_ALL | bid1c | 30 | 6 | 0.200 | 0.667 | 0.1667 | +49.81% | [+3.1%, +150.0%] | [+16.3%, +150.0%] |
| SH_MAIN_ALL | bid | 1555 | 269 | 0.173 | 0.465 | -0.0356 | -9.39% | [-22.3%, +2.5%] | [-26.3%, +8.4%] |
| SH_MAIN_ALL | bid1c | 1555 | 457 | 0.294 | 0.499 | -0.0014 | -3.99% | [-11.8%, +4.2%] | [-13.1%, +7.3%] |
| SH_MAIN_35_65 | bid | 323 | 59 | 0.183 | 0.441 | -0.0547 | -6.31% | [-44.1%, +29.1%] | [-41.4%, +41.0%] |
| SH_MAIN_35_65 | bid1c | 323 | 97 | 0.300 | 0.464 | -0.0314 | -2.58% | [-23.3%, +18.4%] | [-27.9%, +29.3%] |

## Multiplicity, Pass/Fail Gate and Verdict
- Formal tests=122; BH q<=0.05=0; Holm q<=0.05=0; B=2000 gid and ET-date clustered bootstrap; conservative p=max(cluster p).
- Coverage gate=True; EDGE cells=[]; DEPLOYABLE_FIX cells=[]; deploy_pairs=[]; maker reduction cells=[].
  - ALL_MAIN: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - RET_ALL: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - STAR_RET_G1_3: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - STAR_RET_NO: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - STAR_RET_G1: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - STAR_RET_G2_3: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - BENCH_RET_ALL: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - BENCH_RET_YES: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
  - RET_BENCH_UNION: prob_pass_any=False models={'RAMP_LOGIT': False, 'CREATIVE_LOGIT': False} F3_ROI_pass=False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## Limitations
- Historical absence/return flags are derived from prior box participation (player missing from team box games), not official pre-tip injury timestamps; feature is strictly prior to the target game, and the panel conditions on player participation (DNP excluded in F3; historical legs all played). Public injury reports exist only from late Nov 2026; quote-time injury_status is stored as diagnostic only and not a model feature.
- Historical F1/F2 ask is real-vig sportsbook consensus, not executable Kalshi ask; F3 ROI uses real Kalshi asks with exact ceil taker fees. Historical real-vig main-line feeds have no alt lines (alt_dist nonzero=0).
- Star/rotation role definitions (prior 10 team games; rotation median min>=12; star median min>=24 or usage>=0.13) are fixed pre-tip and causal. F3 Dec-2026 star-return cell is small because early-season >=5-game absences are rare; any insufficient cell is underpowered.
- Absence length is a proxy for injury severity; no official minutes-cap label is available historically. Previous-return-game minutes delta is strictly prior for gsr>=2 and 0 for gsr=1.
- Shadow maker cache covers 10 ET dates (<15), so maker simulation is diagnostic only and cannot satisfy the 15-date F3 maker gate.

## Artifacts and Compliance
- Artifacts: `fbq551_nba_post_injury_return_silent_minutes_ramp_under_no.py`, `fbq551_nba_post_injury_return_silent_minutes_ramp_under_no.json`, `fbq551_nba_post_injury_return_silent_minutes_ramp_under_no.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Inputs read-only derived files: research/freebuff_runs/fs_nba_base.parquet, research/freebuff_runs/fs_parlay_legs.parquet, research/freebuff_runs/fs_parlay_forward_legs.parquet, data/nba_factors/player_features.pkl, data/nba_factors/team_games.pkl, research/forward_tracker/results.jsonl, research/freebuff_runs/fbq404_work/shadow_sim.parquet, research/freebuff_runs/maker_fill_simulator.py; quote_time_log parquet logs and raw 2026-27 box JSON files. No SQLite database was opened; shadow_sim.parquet cache used.
- Frozen evaluator on primary F3 OOS main-line panel: n=7503, brier_model=0.1796, brier_market=0.1791, log_loss=0.5414, brier_skill_vs_market=-0.0029; blind_recompute=PROMOTE_OK (n_recomputed=7503).
- `translated_main_fair` rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; frozen_evaluator+blind_recompute run on primary F3 OOS predictions and temp prediction files deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.
