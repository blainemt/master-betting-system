# FBQ-586: Live In-Game NBA Early Foul-Trouble Micro-Shock (2nd Q1 / 3rd Q2 / 4th Q3)

- Study: `FBQ586` | stem: `fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock` | generated: 2026-12-25 16:30:25
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 299 | BH q<=0.05: 0 | Holm<=0.05: 0 | B=2000 gid/ET-date clustered bootstrap
- Coverage gates: F3 global pregame quote gate=True; **F3 live in-game player-prop quote gate=False**

## 1. Data Audit & Coverage
- NBA PBP parsed: 1690 games ({'2025-26': 1237, '2026-27': 453}), plays=822,778, foul events=67,186, triggers=5,801, subs=107,561, usage events=407,572; seasons={'2025-26': ['2025-10-21', '2026-10-20', 1237], '2026-27': ['2026-10-20', '2026-12-25', 453]}.
- Structural PBP gap: NBA PBP exists only for 2025-26 and 2026-27 locally; **no PBP for 2023-24 or 2024-25**, so F1/F2 test the pregame foul-trouble risk component only (pregame box priors vs B1 real-vig consensus); the live micro-shock mechanism is evaluated on PBP 2025-26 -> 2026-27 walk-forward and a labeled F3 diagnostic.
- Historical F1/F2 panel: `fs_nba_base.parquet` raw=73,943, Nov 28-29 excluded=797, YES+NO side rows=143,790, 35-70c band=141,722, games=1266, prior-match=1.000, roles={'BACKUP': 59710, 'STAR': 48138, 'COSTAR': 32863, 'OTHER': 1011}.
- Real-vig audit: consensus_main NBA rows=147886, nv_over match=73943/73943 (1.0000), max|nv_over-fair|=2.9801331180578927e-08; banned translated_main_fair NBA rows=631421 (fair==ask rows=631421), **used=0**.
- Live-quote audit: quote_time_log NBA rows=1354812, tickers=31599, pregame rows=1354812.0, **in-game rows=0.0**, min minutes_to_tip=16.71; joined/ladder markets contain only ML/SPREAD/TOTAL (no player props). No real live in-game prop quote exists locally.
- Global Dec-2026 F3 real Kalshi ask panel (all sports): {'rows': 922092, 'ticker_sides': 57450, 'et_dates': 22, 'date_min': '2026-12-03 00:00:00', 'date_max': '2026-12-25 00:00:00', 'nba_prop_rows': 494256, 'nba_prop_ticker_sides': 26823, 'nba_prop_et_dates': 18}.
- F3 NBA player-prop panel (pregame T-60m real asks, spread<=0.05, paired both sides, Nov 28-29 excluded): paired side rows=26802, tickers=13401, ET dates=18 (2026-12-03..2026-12-25), games=105, series={'KXNBAREB': 7580, 'KXNBA3PT': 7018, 'KXNBAPTS': 7000, 'KXNBAAST': 5204}; box unmatched side rows=3236, DNP excluded=14, box-vs-results agreement=0.9970278532608695; band side rows=1539, band tickers=936, band ET dates=16, band games=92.

## 2. Trigger Mechanism & Discrete-Time Hazard
- Triggers after Nov 28-29 exclusion: total=5698 (star=1462); prior-match=0.9977184977184977; by season/bucket={'2025-26': {'all': 4036, 'star': 1046, 'all_by_bucket': {'f2_q1': 1560, 'f3_q2': 1323, 'f4_q3': 1153}, 'star_by_bucket': {'f2_q1': 393, 'f3_q2': 339, 'f4_q3': 314}, 'star_pulled_120s': 0.7323135755258127, 'star_pulled_120s_by_bucket': {'f2_q1': 0.72264631043257, 'f3_q2': 0.7433628318584071, 'f4_q3': 0.732484076433121}}, '2026-27': {'all': 1662, 'star': 416, 'all_by_bucket': {'f2_q1': 593, 'f3_q2': 563, 'f4_q3': 506}, 'star_by_bucket': {'f3_q2': 143, 'f4_q3': 141, 'f2_q1': 132}, 'star_pulled_120s': 0.7644230769230769, 'star_pulled_120s_by_bucket': {'f2_q1': 0.7196969696969697, 'f3_q2': 0.7832167832167832, 'f4_q3': 0.7872340425531915}}}.

**Star early-foul-trouble pull hazard (next sub-out):**

| season | bucket | n | pull<=120s | pull<=180s | out_in_Q | med_horizon_s | cum_30s | cum_60s | cum_120s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-26 | f2_q1 | 393 | 0.723 | 0.794 | 0.911 | 296.0 | 0.542 | 0.618 | 0.736 |
| 2025-26 | f3_q2 | 339 | 0.743 | 0.794 | 0.853 | 186.0 | 0.663 | 0.704 | 0.790 |
| 2025-26 | f4_q3 | 314 | 0.732 | 0.809 | 0.959 | 360.0 | 0.581 | 0.640 | 0.705 |
| 2026-27 | f2_q1 | 132 | 0.720 | 0.811 | 0.894 | 304.5 | 0.525 | 0.541 | 0.737 |
| 2026-27 | f3_q2 | 143 | 0.783 | 0.825 | 0.867 | 177.0 | 0.710 | 0.707 | 0.811 |
| 2026-27 | f4_q3 | 141 | 0.787 | 0.858 | 0.957 | 399.0 | 0.570 | 0.638 | 0.767 |

- Discrete-time 30s-bin hazard model WF 2025-26 -> 2026-27: train_rows=11343, test_rows=4115, triggers=4028->1657, AUC=0.7538, Brier=0.1893 (const 0.2338), logloss=0.5618 (const 0.6609); top gain={'time_bin': 17522.74, 'time_sec': 5799.98, 'clock_sec': 4629.98, 'horizon_sec': 2527.9, 'prior_usage36': 2050.62, 'prior_starter_rate': 1550.64, 'bucket_f3_q2': 1289.18, 'prior_pf36': 1134.14}.
- OOS trigger-level P(pulled within 120s): n=1657, obs=0.772, pred=0.609, AUC=0.3388, Brier=0.2502; star-only={'n': 416, 'obs_rate': 0.7644230769230769, 'pred_mean': 0.631838188930169, 'auc': 0.32765370299063024, 'brier': 0.24437672438691968}.

## 3. Co-Star / Backup Usage Redistribution
- Off-floor teammate windows (star pull<=120s, window to next sub-in, cap 600s): team_windows=1049, player_windows=7025.

| role | n_windows | win_min | prior_usg36 | window_usg36 | delta | CI_gid | CI_date | p_le0_cons |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COSTAR | 1702 | 5.56 | 16.57 | 9.24 | -7.334 | [-7.905,-6.746] | [-7.933,-6.746] | 1.0000 |
| BACKUP | 5323 | 5.65 | 14.12 | 6.81 | -7.316 | [-7.575,-7.053] | [-7.565,-7.075] | 1.0000 |

**Full-game trigger vs control (2025-26 + 2026-27 PBP games):**

| metric | n | n_trig | n_ctrl | trig_mean | ctrl_mean | delta | CI_gid | CI_date | p_cons |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| STAR_min_trigger_minus_control | 3989 | 1035 | 2954 | 30.847 | 32.613 | -1.766 | [-2.139,-1.406] | [-2.171,-1.377] | 1.0000 |
| STAR_usg36_trigger_minus_control | 3989 | 1035 | 2954 | 20.027 | 20.517 | -0.490 | [-0.967,0.003] | [-0.943,-0.030] | 0.9810 |
| COSTAR_usg36_trigger_minus_control | 3070 | 1591 | 1479 | 15.816 | 16.462 | -0.647 | [-1.064,-0.275] | [-1.041,-0.258] | 0.9995 |
| BACKUP_usg36_trigger_minus_control | 8187 | 4632 | 3555 | 14.137 | 14.365 | -0.228 | [-0.544,0.078] | [-0.520,0.069] | 0.9345 |

## 4. Historical F1/F2 OOS vs B1 real-vig consensus
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; gid overlap=0/0.

| fold | cell | model | n | dBrier | CI_gid | dLogLoss | p_cons_LL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | ALL_BAND | M_HAZ_LOGIT | 49152 | -0.0001 | [-0.0004,0.0003] | -0.0001 | 0.3463 |
| F1 | ALL_BAND | M_LGBM | 49152 | 0.0001 | [-0.0002,0.0005] | 0.0003 | 0.7736 |
| F1 | ALL_BAND | M_COPULA | 49152 | -0.0002 | [-0.0003,-0.0001] | -0.0004 | 0.0030 |
| F1 | STAR_UNDER | M_HAZ_LOGIT | 8408 | 0.0003 | [-0.0004,0.0010] | 0.0005 | 0.7821 |
| F1 | STAR_UNDER | M_LGBM | 8408 | 0.0005 | [-0.0003,0.0014] | 0.0010 | 0.8566 |
| F1 | STAR_UNDER | M_COPULA | 8408 | -0.0000 | [-0.0002,0.0002] | -0.0000 | 0.4928 |
| F1 | COSTAR_OVER | M_HAZ_LOGIT | 5315 | -0.0000 | [-0.0005,0.0005] | -0.0000 | 0.4533 |
| F1 | COSTAR_OVER | M_LGBM | 5315 | -0.0001 | [-0.0008,0.0007] | -0.0002 | 0.4333 |
| F1 | COSTAR_OVER | M_COPULA | 5315 | -0.0001 | [-0.0005,0.0003] | -0.0002 | 0.3158 |
| F1 | BACKUP_OVER | M_HAZ_LOGIT | 10640 | -0.0003 | [-0.0008,0.0002] | -0.0006 | 0.1249 |
| F1 | BACKUP_OVER | M_LGBM | 10640 | -0.0003 | [-0.0008,0.0003] | -0.0006 | 0.1919 |
| F1 | BACKUP_OVER | M_COPULA | 10640 | -0.0004 | [-0.0007,-0.0001] | -0.0008 | 0.0020 |
| F1 | RISK_TOP_STAR_UNDER | M_HAZ_LOGIT | 3384 | -0.0001 | [-0.0011,0.0010] | -0.0001 | 0.4543 |
| F1 | RISK_TOP_STAR_UNDER | M_LGBM | 3384 | 0.0001 | [-0.0013,0.0015] | 0.0001 | 0.5422 |
| F1 | RISK_TOP_STAR_UNDER | M_COPULA | 3384 | -0.0001 | [-0.0006,0.0004] | -0.0002 | 0.3398 |
| F2 | ALL_BAND | M_HAZ_LOGIT | 46418 | -0.0003 | [-0.0006,-0.0001] | -0.0007 | 0.0060 |
| F2 | ALL_BAND | M_LGBM | 46418 | -0.0002 | [-0.0005,0.0001] | -0.0004 | 0.0990 |
| F2 | ALL_BAND | M_COPULA | 46418 | -0.0002 | [-0.0004,-0.0000] | -0.0004 | 0.0315 |
| F2 | STAR_UNDER | M_HAZ_LOGIT | 7436 | -0.0001 | [-0.0006,0.0003] | -0.0003 | 0.2969 |
| F2 | STAR_UNDER | M_LGBM | 7436 | 0.0001 | [-0.0005,0.0007] | 0.0001 | 0.5637 |
| F2 | STAR_UNDER | M_COPULA | 7436 | -0.0001 | [-0.0004,0.0002] | -0.0003 | 0.2029 |
| F2 | COSTAR_OVER | M_HAZ_LOGIT | 6104 | -0.0003 | [-0.0006,-0.0000] | -0.0006 | 0.0215 |
| F2 | COSTAR_OVER | M_LGBM | 6104 | 0.0002 | [-0.0005,0.0008] | 0.0003 | 0.7216 |
| F2 | COSTAR_OVER | M_COPULA | 6104 | -0.0002 | [-0.0006,0.0002] | -0.0004 | 0.1834 |
| F2 | BACKUP_OVER | M_HAZ_LOGIT | 9454 | -0.0005 | [-0.0011,-0.0000] | -0.0011 | 0.0220 |
| F2 | BACKUP_OVER | M_LGBM | 9454 | -0.0004 | [-0.0010,0.0002] | -0.0008 | 0.1204 |
| F2 | BACKUP_OVER | M_COPULA | 9454 | -0.0004 | [-0.0007,-0.0001] | -0.0008 | 0.0080 |
| F2 | RISK_TOP_STAR_UNDER | M_HAZ_LOGIT | 3567 | -0.0002 | [-0.0007,0.0004] | -0.0003 | 0.3038 |
| F2 | RISK_TOP_STAR_UNDER | M_LGBM | 3567 | 0.0000 | [-0.0010,0.0010] | 0.0000 | 0.5172 |
| F2 | RISK_TOP_STAR_UNDER | M_COPULA | 3567 | -0.0003 | [-0.0008,0.0003] | -0.0005 | 0.1829 |

- Full per-cell results for all 9 cells/models in JSON; hist pass cells (BOTH F1 & F2 Brier and logloss, CI<0, BH q<=0.05)=0.

## 5. F3 Dec-2026 Real Kalshi Ask Panel (pregame T-60m proxy)
- Band side rows=1539, tickers=936, ET dates=16, games=92, roles={'BACKUP': 574, 'STAR': 540, 'COSTAR': 423, 'OTHER': 2}. Models fitted on all hist 35-70c band rows, zero refit on F3; baseline = Kalshi mid (B1_live_market proxy), taker ROI uses real ask + exact ceil fee with spread<=0.05.

| cell | model | n | dBrier_vs_mid | dLogLoss_vs_mid | ROI_ALL | ROI_EDGE | n_EDGE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ALL_BAND | M_HAZ_LOGIT | 1539 | 0.0004 | 0.0009 | -0.0476 | -0.0276 | 33 |
| ALL_BAND | M_LGBM | 1539 | 0.0008 | 0.0017 | -0.0476 | -0.0427 | 166 |
| ALL_BAND | M_COPULA | 1539 | 0.0001 | 0.0002 | -0.0476 | 0.0082 | 47 |
| MAIN_BAND | M_HAZ_LOGIT | 1494 | 0.0005 | 0.0011 | -0.0490 | -0.0466 | 32 |
| MAIN_BAND | M_LGBM | 1494 | 0.0009 | 0.0020 | -0.0490 | -0.0366 | 162 |
| MAIN_BAND | M_COPULA | 1494 | 0.0002 | 0.0004 | -0.0490 | -0.0280 | 45 |
| STAR_UNDER | M_HAZ_LOGIT | 297 | 0.0010 | 0.0022 | -0.0825 | NA | 0 |
| STAR_UNDER | M_LGBM | 297 | 0.0013 | 0.0030 | -0.0825 | -0.0280 | 56 |
| STAR_UNDER | M_COPULA | 297 | 0.0002 | 0.0005 | -0.0825 | NA | 0 |
| COSTAR_OVER | M_HAZ_LOGIT | 188 | -0.0012 | -0.0026 | -0.1294 | NA | 0 |
| COSTAR_OVER | M_LGBM | 188 | 0.0008 | 0.0015 | -0.1294 | NA | 0 |
| COSTAR_OVER | M_COPULA | 188 | -0.0009 | -0.0020 | -0.1294 | NA | 0 |
| BACKUP_OVER | M_HAZ_LOGIT | 268 | 0.0014 | 0.0030 | -0.0038 | NA | 0 |
| BACKUP_OVER | M_LGBM | 268 | 0.0013 | 0.0030 | -0.0038 | NA | 0 |
| BACKUP_OVER | M_COPULA | 268 | 0.0009 | 0.0020 | -0.0038 | NA | 0 |
| STAR_OVER | M_HAZ_LOGIT | 243 | 0.0005 | 0.0011 | -0.0435 | NA | 0 |
| STAR_OVER | M_LGBM | 243 | 0.0007 | 0.0016 | -0.0435 | NA | 0 |
| STAR_OVER | M_COPULA | 243 | 0.0003 | 0.0005 | -0.0435 | NA | 0 |
| COSTAR_UNDER | M_HAZ_LOGIT | 235 | -0.0011 | -0.0024 | 0.0464 | NA | 0 |
| COSTAR_UNDER | M_LGBM | 235 | -0.0009 | -0.0021 | 0.0464 | 0.1105 | 30 |
| COSTAR_UNDER | M_COPULA | 235 | -0.0011 | -0.0025 | 0.0464 | 0.0204 | 14 |
| BACKUP_UNDER | M_HAZ_LOGIT | 306 | 0.0010 | 0.0022 | -0.0754 | -0.0276 | 33 |
| BACKUP_UNDER | M_LGBM | 306 | 0.0011 | 0.0025 | -0.0754 | -0.1118 | 80 |
| BACKUP_UNDER | M_COPULA | 306 | 0.0006 | 0.0015 | -0.0754 | -0.0135 | 32 |
| RISK_TOP_STAR_UNDER | M_HAZ_LOGIT | 166 | 0.0009 | 0.0021 | -0.0888 | NA | 0 |
| RISK_TOP_STAR_UNDER | M_LGBM | 166 | 0.0012 | 0.0030 | -0.0888 | -0.0205 | 54 |
| RISK_TOP_STAR_UNDER | M_COPULA | 166 | 0.0007 | 0.0016 | -0.0888 | NA | 0 |
| RISK_TOP_COSTAR_OVER | M_HAZ_LOGIT | 127 | -0.0012 | -0.0026 | -0.1121 | NA | 0 |
| RISK_TOP_COSTAR_OVER | M_LGBM | 127 | 0.0012 | 0.0024 | -0.1121 | NA | 0 |
| RISK_TOP_COSTAR_OVER | M_COPULA | 127 | -0.0006 | -0.0014 | -0.1121 | NA | 0 |

- F3 prob pass (Brier+logloss vs mid, CI<0, BH q<=0.05)=0; F3 taker ROI pass (15+ dates, CI>0, BH q<=0.05)=0.

## 6. F3 Live Early-Foul-Trigger Diagnostic (NON-TRADEABLE)
- quote_time_log NBA player-prop rows are 100% pregame (min minutes_to_tip 16.7; zero in-game rows) and live capture/joined markets contain no player props; this is a non-tradeable diagnostic using pregame T-60m asks as a stale-price proxy.

| cell | train_b | train_trig_n | F3_trig_n | F3_dates | hit | mean_ask | mean_mid | hit-mid | CI_date_hit-mid | dBrier_vs_mid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| STAR_UNDER | 0.215 | 1091 | 45 | 12 | 0.600 | 0.606 | 0.600 | -0.000 | [-0.222,0.187] | 0.0017 |
| COSTAR_OVER | -0.010 | 1594 | 58 | 11 | 0.397 | 0.486 | 0.479 | -0.083 | [-0.191,0.075] | -0.0004 |
| BACKUP_OVER | 0.009 | 2473 | 69 | 13 | 0.478 | 0.506 | 0.497 | -0.019 | [-0.126,0.084] | 0.0001 |

- Live-trigger mech pass (BH q<=0.05)=0; all labeled tradeable=False.

## 7. Maker Fill-Conditional Diagnostic
- FBQ-400 maker_fill_simulator fill-conditional diagnostic on shadow_sim.parquet; raw shadow_quotes.db absent; 9 ET dates (<15), so no maker ROI/EDGE claim is allowed; NBA prop rows=563, ET dates=9 (['2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']), games=42, series={'KXNBAPTS': 180, 'KXNBAREB': 141, 'KXNBAAST': 125, 'KXNBA3PT': 117}, role-matched rows=498, maker_claim_allowed=False.

| cell | variant | n | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | ROI_fill_ceil | ROI_uncond_ceil |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL_NBA_35_70 | bid | 563 | 100 | 0.178 | 0.531 | 0.460 | -0.0711 | -0.1026 | -0.0043 |
| ALL_NBA_35_70 | bid_1c | 563 | 166 | 0.295 | 0.531 | 0.482 | -0.0492 | -0.0672 | -0.0104 |
| ALL_NBA_35_70 | mid | 563 | 171 | 0.304 | 0.531 | 0.474 | -0.0574 | -0.0814 | -0.0111 |
| MAIN_BAND | bid | 476 | 89 | 0.187 | 0.519 | 0.472 | -0.0470 | -0.0814 | -0.0212 |
| MAIN_BAND | bid_1c | 476 | 144 | 0.303 | 0.519 | 0.486 | -0.0328 | -0.0607 | -0.0271 |
| MAIN_BAND | mid | 476 | 147 | 0.309 | 0.519 | 0.476 | -0.0427 | -0.0816 | -0.0278 |
| STAR_UNDER | bid | 115 | 14 | 0.122 | 0.557 | 0.571 | 0.0149 | -0.0431 | -0.0692 |
| STAR_UNDER | bid_1c | 115 | 22 | 0.191 | 0.557 | 0.500 | -0.0565 | -0.1571 | -0.0731 |
| STAR_UNDER | mid | 115 | 22 | 0.191 | 0.557 | 0.500 | -0.0565 | -0.1571 | -0.0735 |
| COSTAR_OVER | bid | 71 | 14 | 0.197 | 0.437 | 0.429 | -0.0080 | -0.1342 | -0.1317 |
| COSTAR_OVER | bid_1c | 71 | 24 | 0.338 | 0.437 | 0.417 | -0.0200 | -0.1783 | -0.1384 |
| COSTAR_OVER | mid | 71 | 25 | 0.352 | 0.437 | 0.400 | -0.0366 | -0.2181 | -0.1394 |
| BACKUP_OVER | bid | 59 | 16 | 0.271 | 0.475 | 0.375 | -0.0996 | -0.1404 | -0.0053 |
| BACKUP_OVER | bid_1c | 59 | 24 | 0.407 | 0.475 | 0.500 | 0.0254 | 0.1121 | -0.0130 |
| BACKUP_OVER | mid | 59 | 25 | 0.424 | 0.475 | 0.480 | 0.0054 | 0.0714 | -0.0134 |

## 8. Candidate Features (t2735u) & Multiplicity

| candidate | F1_dBrier | F2_dBrier | F3_dBrier |
| --- | --- | --- | --- |
| c_min_sd | 0.0000 | 0.0000 | -0.0000 |
| c_p20 | -0.0000 | -0.0000 | -0.0000 |
| c_pf36_sd | 0.0000 | -0.0000 | -0.0000 |
| c_usage36 | 0.0000 | 0.0000 | -0.0000 |
| c_starter_rate | 0.0000 | 0.0000 | -0.0000 |
| c_min_x_pf | -0.0000 | 0.0000 | 0.0000 |
| c_under_risk | -0.0002 | -0.0002 | 0.0001 |
| c_costar_usage | -0.0000 | -0.0000 | -0.0001 |
| c_backup_usage | -0.0001 | -0.0001 | 0.0003 |
| c_star_under_foul | 0.0001 | -0.0000 | 0.0002 |
| c_abs_line_z | 0.0000 | 0.0000 | -0.0000 |

- 11 box-derived candidate features tested univariately via offset logistic on F1/F2 and zero-refit F3; PBP team trigger-rate candidate evaluated separately (no 2023-24/2024-25 PBP history).
- Formal multiplicity: tests=299, strict_pre=20, BH q<=0.05=0, BH family q<=0.05=0, Holm<=0.05=0; by_family={'FBQ586_F3_LIVE_TRIGGER_MECH': {'n': 12, 'strict_pre': 0, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}, 'FBQ586_F3_PROB': {'n': 60, 'strict_pre': 0, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}, 'FBQ586_F3_ROI': {'n': 23, 'strict_pre': 0, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}, 'FBQ586_HIST_PROB': {'n': 108, 'strict_pre': 16, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}, 'FBQ586_MAKER': {'n': 30, 'strict_pre': 0, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}, 'FBQ586_T2735U': {'n': 66, 'strict_pre': 4, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}}.

## 9. Gates, Frozen Evaluation & Guardrails
- Gates: EDGE=False, DEPLOYABLE_FIX=False, verdict=NO EDGE; hist_prob_hits=[]; f3_prob_hits=[]; f3_roi_hits=[]; live_trigger_hits=[]; f3_live_quote_coverage_gate=False.
- frozen_evaluator: `{"preds_rows": 1539, "variant": "FBQ586_F3_M_HAZ_LOGIT_35_70_ALL", "n_dates": 16, "metrics": {"n": 1539, "n_priced": 1539, "hit_rate": 0.5380116959064327, "roi_pre_fee": -0.022805664712560535, "roi_post_fee": -0.05822473698251007, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.22766559451132065, "brier_market": 0.22733703703703703, "brier_skill_vs_market": -0.0014452439363414893, "log_loss": 0.6477297557851615}}`
- blind_recompute: `{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 1539, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 1539, "claimed": 1539.0, "units": "count", "recomputed": 1539, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5380116959064327, "claimed": 0.5380116959064327, "units": "fraction", "recomputed": 0.5380116959064327, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.05822473698251007, "claimed": -0.05822473698251007, "units": "fraction", "recomputed": -0.05822473698251007, "di`
- Guardrails: zero `translated_main_fair` (fair==ask) rows used; real-vig consensus_main for F1/F2; real Kalshi asks (pregame T-60m) with spread<=0.05 and exact ceil taker fees for F3; ET slate dates everywhere; Nov 28-29 excluded; DNP excluded; maker_fill_simulator.py run on shadow_sim.parquet; temp prediction dumps deleted; no SQLite opened/written; no live wiring/API/secrets/bets/git push.
- Limitations: (1) no NBA PBP for 2023-24/2024-25, so F1/F2 cannot test live hazard/usage mechanisms; (2) no live in-game NBA player-prop quotes exist locally, so live micro-shock ROI/EDGE is untestable and the F3 live-trigger piece uses stale pregame prices; (3) shadow_sim maker data cover only 9 ET dates (<15); (4) historical Kalshi mid is unavailable, so F1/F2 use real-vig consensus_main only.

## 10. Artifacts
- Script: `research/freebuff_runs/fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock.py`
- Metrics JSON: `research/freebuff_runs/fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock.json`
- Report: `research/freebuff_runs/fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock.md`
- MASTER_FINDINGS: 5-line verified summary appended (duplicate-guarded)
