# FBQ-525: NBA Custom Stat: Multi-Game Confirmed Teammate-OUT (>=2g) Usage, Touch-Time & On/Off Pace Cascade Index
Generated: 2026-12-25T09:33:08.841299+00:00 | Seed: 5252026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Separate noisy single-game scratches from confirmed multi-game (>=2g) star/primary-handler OUT regimes; engineer pre-tip causal on/off usage-redistribution, assist-share absorption, touch-time proxy, and pace-shift cascade indices from prior box games and test 35-65c Hidden Lock YES/NO props and 75-89c alt-floor YES props strictly vs B1_market_close / real Kalshi ask.
- Counter-hypothesis: regime effects are already priced in the real-vig close/Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.

## Data & Fixed Split
- Historical F1/F2 real-vig `consensus_main` ONLY: total legs=949,971; banned translated_main_fair rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; featured legs=138,292; by_season={'2023-24': 44784, '2024-25': 48306, '2025-26': 45202}; Hidden Lock 35-65c rows=131,399; 75-89c main-line proxy rows=371; base join match=1.0000, line match=1.0000.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=492, quote rows=2,951,200; Dec ET settled dates=19, valid settled ticker-sides=57,444; NBA prop tickers=13,537 across 16 ET dates; entry ticker-sides=26,808; main-line sides=10,129; Hidden Lock 35-65c main sides=1,199; alt-floor 75-89c YES sides=1,765; matched box=26,808; DNP excluded=0; unmatched=0; featured OOS rows=25,886 over 16 ET dates and 104 games.
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; multi-date gate (15+ dates, 23k+ valid sides)=True.
- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).
- Pre-registered F1-train thresholds (q=0.67, n=44,784): cascade_index>=0.0000; assist_absorption_index>=0.0000; pace_shift_index>=0.0000.

## Empirical Box Coupling (Strictly Prior-Causal Regime vs Realized Player Outcomes)
- Confirmed multi-game OUT stay-out rate=0.782 vs single-game scratch stay-out rate=0.506; star stay-out=0.784; handler stay-out=0.787.
- cm_any_vs_base | min: n_hi=13658, n_lo=56182; delta=0.6433 CI_gid=[0.4579, 0.8374] CI_date=[0.4621, 0.8353]
- cm_any_vs_base | usg_share: n_hi=13658, n_lo=56182; delta=0.0024 CI_gid=[0.0016, 0.0033] CI_date=[0.0016, 0.0032]
- cm_any_vs_base | ast_share: n_hi=13658, n_lo=56182; delta=0.0029 CI_gid=[0.0021, 0.0038] CI_date=[0.0021, 0.0038]
- cm_any_vs_base | pts_rate: n_hi=13658, n_lo=56182; delta=-0.0036 CI_gid=[-0.0075, 0.0002] CI_date=[-0.0076, 0.0005]
- cm_any_vs_base | ast_rate: n_hi=13658, n_lo=56182; delta=-0.0013 CI_gid=[-0.0027, 0.0000] CI_date=[-0.0027, 0.0001]
- cm_any_vs_base | touch_rate: n_hi=13658, n_lo=56182; delta=0.0055 CI_gid=[0.0026, 0.0085] CI_date=[0.0021, 0.0088]
- scratch_only_vs_base | min: n_hi=10327, n_lo=56182; delta=0.3747 CI_gid=[0.1464, 0.5957] CI_date=[0.1797, 0.5824]
- scratch_only_vs_base | usg_share: n_hi=10327, n_lo=56182; delta=0.0016 CI_gid=[0.0007, 0.0026] CI_date=[0.0008, 0.0026]
- scratch_only_vs_base | ast_share: n_hi=10327, n_lo=56182; delta=0.0016 CI_gid=[0.0006, 0.0027] CI_date=[0.0007, 0.0026]
- scratch_only_vs_base | pts_rate: n_hi=10327, n_lo=56182; delta=0.0006 CI_gid=[-0.0036, 0.0049] CI_date=[-0.0039, 0.0051]
- scratch_only_vs_base | ast_rate: n_hi=10327, n_lo=56182; delta=0.0008 CI_gid=[-0.0008, 0.0024] CI_date=[-0.0007, 0.0022]
- scratch_only_vs_base | touch_rate: n_hi=10327, n_lo=56182; delta=0.0051 CI_gid=[0.0017, 0.0086] CI_date=[0.0014, 0.0089]
- cm_any_vs_scratch | min: n_hi=13658, n_lo=10327; delta=0.2685 CI_gid=[-0.0090, 0.5392] CI_date=[0.0134, 0.5325]
- cm_any_vs_scratch | usg_share: n_hi=13658, n_lo=10327; delta=0.0008 CI_gid=[-0.0003, 0.0020] CI_date=[-0.0003, 0.0019]
- cm_any_vs_scratch | ast_share: n_hi=13658, n_lo=10327; delta=0.0013 CI_gid=[0.0000, 0.0025] CI_date=[0.0001, 0.0025]
- cm_any_vs_scratch | pts_rate: n_hi=13658, n_lo=10327; delta=-0.0042 CI_gid=[-0.0093, 0.0014] CI_date=[-0.0095, 0.0008]
- cm_any_vs_scratch | ast_rate: n_hi=13658, n_lo=10327; delta=-0.0021 CI_gid=[-0.0041, -0.0002] CI_date=[-0.0040, -0.0002]
- cm_any_vs_scratch | touch_rate: n_hi=13658, n_lo=10327; delta=0.0004 CI_gid=[-0.0036, 0.0047] CI_date=[-0.0037, 0.0048]

## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary CASCADE_LOGIT)
| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | HL_ALL | 45803 | 0.2465 | 0.2465 | -0.0001 | [-0.0004, 0.0003] | [-0.0004, 0.0003] | -0.0001 | [-0.0008, 0.0006] | 0.8067 | 1.0000 |
| F1 | HL_MULTI_ANY | 8231 | 0.2462 | 0.2461 | -0.0001 | [-0.0009, 0.0007] | [-0.0008, 0.0006] | -0.0002 | [-0.0018, 0.0014] | 0.8067 | 0.2859 |
| F1 | HL_MULTI_STAR | 6079 | 0.2460 | 0.2460 | -0.0000 | [-0.0010, 0.0009] | [-0.0009, 0.0008] | -0.0001 | [-0.0020, 0.0018] | 0.8134 | 1.0000 |
| F1 | HL_MULTI_HANDLER | 5358 | 0.2455 | 0.2459 | 0.0004 | [-0.0006, 0.0014] | [-0.0006, 0.0014] | 0.0008 | [-0.0012, 0.0027] | 1.0000 | 1.0000 |
| F1 | HL_SCRATCH_ONLY | 5602 | 0.2456 | 0.2454 | -0.0002 | [-0.0012, 0.0008] | [-0.0012, 0.0008] | -0.0004 | [-0.0025, 0.0017] | 0.8067 | 1.0000 |
| F1 | HL_CASCADE | 45803 | 0.2465 | 0.2465 | -0.0001 | [-0.0004, 0.0003] | [-0.0004, 0.0002] | -0.0001 | [-0.0008, 0.0005] | 0.8067 | 1.0000 |
| F1 | HL_ASSIST_ABSORB | 45803 | 0.2465 | 0.2465 | -0.0001 | [-0.0004, 0.0003] | [-0.0004, 0.0003] | -0.0001 | [-0.0008, 0.0005] | 0.8067 | 1.0000 |
| F1 | HL_PACE_SHIFT | 45803 | 0.2465 | 0.2465 | -0.0001 | [-0.0004, 0.0003] | [-0.0004, 0.0003] | -0.0001 | [-0.0008, 0.0005] | 0.8067 | 1.0000 |
| F1 | HI_75_89 | 178 | 0.1652 | 0.1635 | -0.0017 | [-0.0044, 0.0013] | [-0.0045, 0.0013] | -0.0042 | [-0.0118, 0.0041] | 0.6289 | 1.0000 |
| F2 | HL_ALL | 43029 | 0.2464 | 0.2463 | -0.0001 | [-0.0004, 0.0001] | [-0.0004, 0.0002] | -0.0003 | [-0.0009, 0.0003] | 0.6289 | 1.0000 |
| F2 | HL_MULTI_ANY | 7574 | 0.2470 | 0.2473 | 0.0003 | [-0.0005, 0.0010] | [-0.0005, 0.0011] | 0.0005 | [-0.0010, 0.0021] | 1.0000 | 1.0000 |
| F2 | HL_MULTI_STAR | 5388 | 0.2476 | 0.2480 | 0.0003 | [-0.0006, 0.0012] | [-0.0005, 0.0012] | 0.0007 | [-0.0012, 0.0024] | 1.0000 | 1.0000 |
| F2 | HL_MULTI_HANDLER | 4597 | 0.2467 | 0.2466 | -0.0001 | [-0.0010, 0.0008] | [-0.0011, 0.0010] | -0.0001 | [-0.0020, 0.0017] | 0.8067 | 1.0000 |
| F2 | HL_SCRATCH_ONLY | 5559 | 0.2446 | 0.2439 | -0.0007 | [-0.0015, 0.0001] | [-0.0016, 0.0002] | -0.0014 | [-0.0031, 0.0003] | 0.4119 | 1.0000 |
| F2 | HL_CASCADE | 43029 | 0.2464 | 0.2463 | -0.0001 | [-0.0004, 0.0002] | [-0.0004, 0.0002] | -0.0003 | [-0.0009, 0.0003] | 0.6289 | 1.0000 |
| F2 | HL_ASSIST_ABSORB | 43029 | 0.2464 | 0.2463 | -0.0001 | [-0.0004, 0.0002] | [-0.0004, 0.0002] | -0.0003 | [-0.0009, 0.0003] | 0.6289 | 1.0000 |
| F2 | HL_PACE_SHIFT | 43029 | 0.2464 | 0.2463 | -0.0001 | [-0.0004, 0.0002] | [-0.0005, 0.0002] | -0.0003 | [-0.0009, 0.0003] | 0.6289 | 1.0000 |
| F2 | HI_75_89 | 83 | 0.1706 | 0.1693 | -0.0013 | [-0.0048, 0.0024] | [-0.0047, 0.0024] | -0.0035 | [-0.0129, 0.0063] | 0.6603 | 1.0000 |

## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit on HL_ALL; ranked by mean dBrier)
- multi_confirm_sep: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- cm_star_x_off_usg: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- cm_handler_x_off_ast_share: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- cm_touch_x_off_touch: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- cm_pos_overlap_x_off_usg: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- pace_cascade_index: mean_dBrier=0.00000, pass_both_folds_all_metrics=False

## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)
| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| ALL_35_65 | 1186 | 16 | 0.470 | 0.486 | 0.2326 | 0.2323 | -0.0003 | -6.96% | [-9.0%, -4.8%] | [-8.5%, -5.3%] | 1.0000 | 134 | +7.66% | [-7.5%, +21.1%] |
| HL_ALL | 1163 | 16 | 0.475 | 0.487 | 0.2330 | 0.2330 | 0.0000 | -6.36% | [-8.4%, -4.3%] | [-8.1%, -4.8%] | 1.0000 | 132 | +6.63% | [-8.4%, +19.8%] |
| HL_MULTI_ANY | 250 | 11 | 0.484 | 0.489 | 0.2292 | 0.2285 | -0.0007 | -4.95% | [-9.1%, -0.7%] | [-7.8%, -1.6%] | 1.0000 | 31 | +6.71% | [-22.2%, +30.7%] |
| HL_MULTI_STAR | 220 | 10 | 0.482 | 0.489 | 0.2330 | 0.2318 | -0.0012 | -5.41% | [-10.0%, -1.3%] | [-8.9%, -1.2%] | 1.0000 | 26 | +3.66% | [-30.3%, +28.5%] |
| HL_MULTI_HANDLER | 156 | 9 | 0.494 | 0.493 | 0.2341 | 0.2340 | -0.0001 | -3.75% | [-8.0%, +0.9%] | [-7.3%, -0.5%] | 1.0000 | 22 | +7.99% | [-29.6%, +34.2%] |
| HL_SCRATCH_ONLY | 132 | 11 | 0.500 | 0.483 | 0.2551 | 0.2552 | 0.0001 | -0.59% | [-6.8%, +6.9%] | [-5.1%, +5.2%] | 1.0000 | 16 | +3.20% | [-42.5%, +42.9%] |
| HL_CASCADE | 1163 | 16 | 0.475 | 0.487 | 0.2330 | 0.2330 | 0.0000 | -6.36% | [-8.4%, -4.2%] | [-8.1%, -4.9%] | 1.0000 | 132 | +6.63% | [-8.1%, +19.8%] |
| HL_ASSIST_ABSORB | 1163 | 16 | 0.475 | 0.487 | 0.2330 | 0.2330 | 0.0000 | -6.36% | [-8.6%, -4.3%] | [-8.0%, -4.9%] | 1.0000 | 132 | +6.63% | [-8.0%, +20.8%] |
| HL_PACE_SHIFT | 1163 | 16 | 0.475 | 0.487 | 0.2330 | 0.2330 | 0.0000 | -6.36% | [-8.5%, -4.3%] | [-8.0%, -4.8%] | 1.0000 | 132 | +6.63% | [-7.6%, +20.7%] |
| ALT_75_89 | 1726 | 16 | 0.840 | 0.838 | 0.1326 | 0.1327 | 0.0000 | -1.44% | [-3.7%, +0.8%] | [-3.6%, +1.0%] | 1.0000 | 43 | -11.53% | [-27.1%, +2.1%] |
| ALT_75_89_MULTI | 305 | 11 | 0.856 | 0.837 | 0.1229 | 0.1235 | 0.0007 | +0.55% | [-4.4%, +4.9%] | [-5.4%, +6.6%] | 0.8067 | 9 | -22.98% | [-61.3%, +13.2%] |
| ALT_NO_75_89 | 2413 | 16 | 0.831 | 0.843 | 0.1387 | 0.1392 | 0.0005 | -2.83% | [-4.6%, -1.2%] | [-4.7%, -1.5%] | 1.0000 | 953 | -1.86% | [-4.5%, +0.7%] |

## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, strict min ask <= L pre-tip, B=2000; diagnostic only: <15 ET dates, no maker-ROI EDGE claim)
- Shadow cache rows=5,536; NBA matched rows=5,346; dates=9 (2026-12-08..2026-12-21); DNP excluded=0; unmatched=0.
| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| SH_HL_ALL | bid | 396 | 75 | 0.189 | 0.440 | -0.0549 | -6.91% | [-38.5%, +23.4%] | [-38.5%, +34.0%] |
| SH_HL_ALL | bid1c | 396 | 121 | 0.306 | 0.455 | -0.0404 | -3.80% | [-22.2%, +14.4%] | [-23.5%, +20.9%] |
| SH_HL_MULTI_ANY | bid | 55 | 14 | 0.255 | 0.500 | 0.0091 | +0.86% | [-57.5%, +65.2%] | [-59.0%, +62.8%] |
| SH_HL_MULTI_ANY | bid1c | 55 | 21 | 0.382 | 0.619 | 0.1281 | +26.09% | [-2.9%, +70.0%] | [-2.2%, +63.0%] |
| SH_HL_MULTI_STAR | bid | 48 | 11 | 0.229 | 0.364 | -0.1364 | -25.23% | [-74.8%, +43.7%] | [-79.6%, +25.8%] |
| SH_HL_MULTI_STAR | bid1c | 48 | 18 | 0.375 | 0.556 | 0.0556 | +14.68% | [-7.8%, +58.4%] | [-10.8%, +35.4%] |
| SH_HL_MULTI_HANDLER | bid | 38 | 11 | 0.289 | 0.455 | -0.0191 | -9.58% | [-82.5%, +64.7%] | [-81.8%, +64.2%] |
| SH_HL_MULTI_HANDLER | bid1c | 38 | 15 | 0.395 | 0.600 | 0.1263 | +19.68% | [-14.8%, +72.4%] | [-9.8%, +65.4%] |
| SH_HL_SCRATCH_ONLY | bid | 30 | 12 | 0.400 | 0.750 | 0.2500 | +63.34% | [-36.9%, +104.1%] | [-36.9%, +104.2%] |
| SH_HL_SCRATCH_ONLY | bid1c | 30 | 13 | 0.433 | 0.769 | 0.2692 | +63.67% | [-24.8%, +102.3%] | [-24.8%, +102.3%] |
| SH_HL_CASCADE | bid | 396 | 75 | 0.189 | 0.440 | -0.0549 | -6.91% | [-38.7%, +22.5%] | [-38.1%, +33.9%] |
| SH_HL_CASCADE | bid1c | 396 | 121 | 0.306 | 0.455 | -0.0404 | -3.80% | [-23.4%, +13.8%] | [-22.8%, +20.1%] |
| SH_ALL_35_65 | bid | 409 | 77 | 0.188 | 0.442 | -0.0499 | -6.72% | [-37.2%, +22.7%] | [-34.1%, +32.3%] |
| SH_ALL_35_65 | bid1c | 409 | 126 | 0.308 | 0.452 | -0.0391 | -4.27% | [-22.8%, +14.6%] | [-22.7%, +20.2%] |
| SH_ALT_75_89 | bid | 298 | 61 | 0.205 | 0.820 | -0.0092 | -1.38% | [-12.1%, +9.1%] | [-8.7%, +3.5%] |
| SH_ALT_75_89 | bid1c | 298 | 101 | 0.339 | 0.842 | 0.0127 | +0.66% | [-6.8%, +8.5%] | [-6.1%, +7.9%] |

## Multiplicity, Pass/Fail Gate and Verdict
- Formal tests=151; BH q<=0.05=11; Holm q<=0.05=0; B=2000 gid and ET-date clustered bootstrap; conservative p=max(cluster p).
- Coverage gate=True; EDGE cells=[]; DEPLOYABLE_FIX cells=[]; maker reduction cells=[].
  - HL_ALL: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_MULTI_ANY: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_MULTI_STAR: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_MULTI_HANDLER: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_SCRATCH_ONLY: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_CASCADE: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_ASSIST_ABSORB: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HL_PACE_SHIFT: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
  - HI_75_89: F1_Brier=False F1_LL=False F2_Brier=False F2_LL=False prob_pass=False F3_ROI_pass=False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## Limitations
- Historical OUT regime is an absence proxy from prior played box participation (official pre-tip injury timestamps exist only from late Nov 2026; F3 uses box absence plus quote-time injury snapshot audit only). Rotation thresholds (>=5 appearances in prior 10 team games, median min>=12; star median usage share>=0.13; primary handler median ast>=3.0 and ast share>=0.18) are fixed pre-tip and causal.
- Historical F1/F2 ask is real-vig sportsbook consensus, not executable Kalshi ask; F3 ROI uses real Kalshi asks with exact ceil taker fees. Historical real-vig main-line feeds have zero 75-89c alt-floor quotes; alt floors are formal only on real Kalshi alt lines in F3. Historical 75-89c is a main-line side proxy.
- Touch-time is a box-score proxy (fga+0.44*fta+ast+tov per minute/game); PBP shot-location tracking is unavailable for 2023-24/2024-25 so box/team-game features are used consistently across all folds. Pace uses team_games pace historical and box possessions*240/team-minutes for 2026-27.
- Shadow maker cache covers 10 ET dates (<15), so maker simulation is diagnostic only and cannot satisfy the 15-date F3 maker gate.

## Artifacts and Compliance
- Artifacts: `fbq525_nba_custom_multigame_teammate_out_usage_pace_cascade.py`, `fbq525_nba_custom_multigame_teammate_out_usage_pace_cascade.json`, `fbq525_nba_custom_multigame_teammate_out_usage_pace_cascade.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Inputs read-only derived files: fs_nba_base.parquet, fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet, player_features.pkl, team_games.pkl, results.jsonl, shadow_sim.parquet, maker_fill_simulator.py; quote_time_log parquet logs and raw 2026-27 box JSON files. No SQLite database was opened; raw shadow quote DB is offloaded (shadow_sim.parquet cache used).
- Frozen evaluator on primary F3 OOS panel: n=1163, brier_model=0.2330, brier_market=0.2330, log_loss=0.6588, brier_skill_vs_market=-0.0000; blind_recompute=PROMOTE_OK (n_recomputed=1163).
- `translated_main_fair` rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; frozen_evaluator+blind_recompute run on primary F3 OOS predictions and temp prediction files deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.
