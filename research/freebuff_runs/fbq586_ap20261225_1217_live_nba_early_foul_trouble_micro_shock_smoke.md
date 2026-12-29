# FBQ-586: Live In-Game NBA Early Foul-Trouble Micro-Shock (2nd Q1 / 3rd Q2 / 4th Q3)

- Study: `FBQ586` | stem: `fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock_smoke` | generated: 2026-12-25 13:20:04
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 158 | BH q<=0.05: 0 | Holm<=0.05: 0 | B=2000 gid/ET-date clustered bootstrap
- Coverage gates: F3 global pregame quote gate=False; **F3 live in-game player-prop quote gate=False**

## 1. Data Audit & Coverage
- NBA PBP parsed: 50 games ({'2025-26': 25, '2026-27': 25}), plays=25,236, foul events=2,156, triggers=203, subs=3,461, usage events=12,289; seasons={'2025-26': ['2025-10-21', '2026-01-19', 25], '2026-27': ['2026-10-20', '2026-11-06', 25]}.
- Structural PBP gap: NBA PBP exists only for 2025-26 and 2026-27 locally; **no PBP for 2023-24 or 2024-25**, so F1/F2 test the pregame foul-trouble risk component only (pregame box priors vs B1 real-vig consensus); the live micro-shock mechanism is evaluated on PBP 2025-26 -> 2026-27 walk-forward and a labeled F3 diagnostic.
- Historical F1/F2 panel: `fs_nba_base.parquet` raw=73,943, Nov 28-29 excluded=797, YES+NO side rows=143,790, 35-70c band=141,722, games=1266, prior-match=1.000, roles={'BACKUP': 59710, 'STAR': 48138, 'COSTAR': 32863, 'OTHER': 1011}.
- Real-vig audit: consensus_main NBA rows=147886, nv_over match=73943/73943 (1.0000), max|nv_over-fair|=2.9801331180578927e-08; banned translated_main_fair NBA rows=631421 (fair==ask rows=631421), **used=0**.
- Live-quote audit: quote_time_log NBA rows=1347846, tickers=31576, pregame rows=1347846.0, **in-game rows=0.0**, min minutes_to_tip=16.71; joined/ladder markets contain only ML/SPREAD/TOTAL (no player props). No real live in-game prop quote exists locally.
- Global Dec-2026 F3 real Kalshi ask panel (all sports): {'error': 'Binder Error: Referenced column "snapshot_ts" not found in FROM clause!\nCandidate bindings: "snapshot_ts_pt", "snapshot_ts_utc", "snapshot_id", "sport", "injury_status"\n\nLINE 3:           SELECT ticker, series, sport, side, ask, bid, snapshot_ts,\n                                                     '}.
- F3 NBA player-prop panel (pregame T-60m real asks, spread<=0.05, paired both sides, Nov 28-29 excluded): paired side rows=None, tickers=None, ET dates=None (None..None), games=None, series=None; box unmatched side rows=None, DNP excluded=None, box-vs-results agreement=None; band side rows=None, band tickers=None, band ET dates=None, band games=None.

## 2. Trigger Mechanism & Discrete-Time Hazard
- Triggers after Nov 28-29 exclusion: total=203 (star=66); prior-match=1.0; by season/bucket={'2025-26': {'all': 107, 'star': 41, 'all_by_bucket': {'f2_q1': 44, 'f3_q2': 36, 'f4_q3': 27}, 'star_by_bucket': {'f2_q1': 17, 'f3_q2': 13, 'f4_q3': 11}, 'star_pulled_120s': 0.8048780487804879, 'star_pulled_120s_by_bucket': {'f2_q1': 0.9411764705882353, 'f3_q2': 0.5384615384615384, 'f4_q3': 0.9090909090909091}}, '2026-27': {'all': 96, 'star': 25, 'all_by_bucket': {'f2_q1': 38, 'f3_q2': 34, 'f4_q3': 24}, 'star_by_bucket': {'f3_q2': 11, 'f2_q1': 10, 'f4_q3': 4}, 'star_pulled_120s': 0.64, 'star_pulled_120s_by_bucket': {'f2_q1': 0.6, 'f3_q2': 0.5454545454545454, 'f4_q3': 1.0}}}.

**Star early-foul-trouble pull hazard (next sub-out):**

| season | bucket | n | pull<=120s | pull<=180s | out_in_Q | med_horizon_s | cum_30s | cum_60s | cum_120s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-26 | f2_q1 | 17 | 0.941 | 1.000 | 1.000 | 279.0 | 0.667 | 0.733 | 0.929 |
| 2025-26 | f3_q2 | 13 | 0.538 | 0.846 | 0.846 | 210.0 | 0.500 | 0.545 | 0.500 |
| 2025-26 | f4_q3 | 11 | 0.909 | 0.909 | 1.000 | 416.0 | 0.727 | 0.727 | 0.900 |
| 2026-27 | f2_q1 | 10 | 0.600 | 0.800 | 0.900 | 264.0 | 0.500 | 0.500 | 0.556 |
| 2026-27 | f3_q2 | 11 | 0.545 | 0.545 | 0.636 | 150.0 | 0.444 | 0.556 | 0.625 |
| 2026-27 | f4_q3 | 4 | 1.000 | 1.000 | 1.000 | 361.5 | 0.667 | 0.667 | 1.000 |

- Discrete-time 30s-bin hazard model WF 2025-26 -> 2026-27: train_rows=281, test_rows=265, triggers=107->96, AUC=0.5000, Brier=0.2171 (const 0.2171), logloss=0.6259 (const 0.6259); top gain={'bucket_f2_q1': 0.0, 'bucket_f3_q2': 0.0, 'bucket_f4_q3': 0.0, 'period': 0.0, 'clock_sec': 0.0, 'margin_abs': 0.0, 'is_star': 0.0, 'role_costar': 0.0}.
- OOS trigger-level P(pulled within 120s): n=96, obs=0.750, pred=0.519, AUC=0.0920, Brier=0.4072; star-only={'n': 25, 'obs_rate': 0.64, 'pred_mean': 0.5310311072559842, 'auc': 0.10069444444444448, 'brier': 0.44734525673906383}.

## 3. Co-Star / Backup Usage Redistribution
- Off-floor teammate windows (star pull<=120s, window to next sub-in, cap 600s): team_windows=46, player_windows=300.

| role | n_windows | win_min | prior_usg36 | window_usg36 | delta | CI_gid | CI_date | p_le0_cons |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| COSTAR | 75 | 5.63 | 16.58 | 9.06 | -7.519 | [-9.813,-4.946] | [-9.620,-5.037] | 1.0000 |
| BACKUP | 225 | 5.59 | 14.23 | 5.91 | -8.329 | [-9.512,-7.229] | [-9.334,-7.588] | 1.0000 |

**Full-game trigger vs control (2025-26 + 2026-27 PBP games):**

| metric | n | n_trig | n_ctrl | trig_mean | ctrl_mean | delta | CI_gid | CI_date | p_cons |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| STAR_min_trigger_minus_control | 170 | 46 | 124 | 31.565 | 32.734 | -1.169 | [-2.877,0.669] | [-3.260,0.529] | 0.8961 |
| STAR_usg36_trigger_minus_control | 170 | 46 | 124 | 19.198 | 20.062 | -0.864 | [-3.413,1.711] | [-3.874,1.335] | 0.7551 |
| COSTAR_usg36_trigger_minus_control | 118 | 65 | 53 | 15.935 | 16.126 | -0.191 | [-1.833,1.637] | [-1.497,1.531] | 0.6307 |
| BACKUP_usg36_trigger_minus_control | 310 | 192 | 118 | 14.463 | 13.863 | 0.600 | [-1.027,2.342] | [-1.093,1.845] | 0.2444 |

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
- Band side rows=None, tickers=None, ET dates=None, games=None, roles=None. Models fitted on all hist 35-70c band rows, zero refit on F3; baseline = Kalshi mid (B1_live_market proxy), taker ROI uses real ask + exact ceil fee with spread<=0.05.

| cell | model | n | dBrier_vs_mid | dLogLoss_vs_mid | ROI_ALL | ROI_EDGE | n_EDGE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ALL_BAND | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| ALL_BAND | M_LGBM | None | NA | NA | NA | NA | None |
| ALL_BAND | M_COPULA | None | NA | NA | NA | NA | None |
| MAIN_BAND | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| MAIN_BAND | M_LGBM | None | NA | NA | NA | NA | None |
| MAIN_BAND | M_COPULA | None | NA | NA | NA | NA | None |
| STAR_UNDER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| STAR_UNDER | M_LGBM | None | NA | NA | NA | NA | None |
| STAR_UNDER | M_COPULA | None | NA | NA | NA | NA | None |
| COSTAR_OVER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| COSTAR_OVER | M_LGBM | None | NA | NA | NA | NA | None |
| COSTAR_OVER | M_COPULA | None | NA | NA | NA | NA | None |
| BACKUP_OVER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| BACKUP_OVER | M_LGBM | None | NA | NA | NA | NA | None |
| BACKUP_OVER | M_COPULA | None | NA | NA | NA | NA | None |
| STAR_OVER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| STAR_OVER | M_LGBM | None | NA | NA | NA | NA | None |
| STAR_OVER | M_COPULA | None | NA | NA | NA | NA | None |
| COSTAR_UNDER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| COSTAR_UNDER | M_LGBM | None | NA | NA | NA | NA | None |
| COSTAR_UNDER | M_COPULA | None | NA | NA | NA | NA | None |
| BACKUP_UNDER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| BACKUP_UNDER | M_LGBM | None | NA | NA | NA | NA | None |
| BACKUP_UNDER | M_COPULA | None | NA | NA | NA | NA | None |
| RISK_TOP_STAR_UNDER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| RISK_TOP_STAR_UNDER | M_LGBM | None | NA | NA | NA | NA | None |
| RISK_TOP_STAR_UNDER | M_COPULA | None | NA | NA | NA | NA | None |
| RISK_TOP_COSTAR_OVER | M_HAZ_LOGIT | None | NA | NA | NA | NA | None |
| RISK_TOP_COSTAR_OVER | M_LGBM | None | NA | NA | NA | NA | None |
| RISK_TOP_COSTAR_OVER | M_COPULA | None | NA | NA | NA | NA | None |

- F3 prob pass (Brier+logloss vs mid, CI<0, BH q<=0.05)=0; F3 taker ROI pass (15+ dates, CI>0, BH q<=0.05)=0.

## 6. F3 Live Early-Foul-Trigger Diagnostic (NON-TRADEABLE)
- quote_time_log NBA player-prop rows are 100% pregame (min minutes_to_tip 16.7; zero in-game rows) and live capture/joined markets contain no player props; this is a non-tradeable diagnostic using pregame T-60m asks as a stale-price proxy.

| cell | train_b | train_trig_n | F3_trig_n | F3_dates | hit | mean_ask | mean_mid | hit-mid | CI_date_hit-mid | dBrier_vs_mid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| STAR_UNDER | NA | None | None | None | NA | NA | NA | NA | NA | NA |
| COSTAR_OVER | NA | None | None | None | NA | NA | NA | NA | NA | NA |
| BACKUP_OVER | NA | None | None | None | NA | NA | NA | NA | NA | NA |

- Live-trigger mech pass (BH q<=0.05)=0; all labeled tradeable=False.

## 7. Maker Fill-Conditional Diagnostic
- FBQ-400 maker_fill_simulator fill-conditional diagnostic on shadow_sim.parquet; raw shadow_quotes.db absent; 9 ET dates (<15), so no maker ROI/EDGE claim is allowed; NBA prop rows=563, ET dates=9 (['2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']), games=42, series={'KXNBAPTS': 180, 'KXNBAREB': 141, 'KXNBAAST': 125, 'KXNBA3PT': 117}, role-matched rows=0, maker_claim_allowed=False.

| cell | variant | n | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | ROI_fill_ceil | ROI_uncond_ceil |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL_NBA_35_70 | bid | 563 | 100 | 0.178 | 0.531 | 0.460 | -0.0711 | -0.1026 | -0.0043 |
| ALL_NBA_35_70 | bid_1c | 563 | 166 | 0.295 | 0.531 | 0.482 | -0.0492 | -0.0672 | -0.0104 |
| ALL_NBA_35_70 | mid | 563 | 171 | 0.304 | 0.531 | 0.474 | -0.0574 | -0.0814 | -0.0111 |

## 8. Candidate Features (t2735u) & Multiplicity

| candidate | F1_dBrier | F2_dBrier | F3_dBrier |
| --- | --- | --- | --- |
| c_min_sd | 0.0000 | 0.0000 | NA |
| c_p20 | -0.0000 | -0.0000 | NA |
| c_pf36_sd | 0.0000 | -0.0000 | NA |
| c_usage36 | 0.0000 | 0.0000 | NA |
| c_starter_rate | 0.0000 | 0.0000 | NA |
| c_min_x_pf | -0.0000 | 0.0000 | NA |
| c_under_risk | -0.0002 | -0.0002 | NA |
| c_costar_usage | -0.0000 | -0.0000 | NA |
| c_backup_usage | -0.0001 | -0.0001 | NA |
| c_star_under_foul | 0.0001 | -0.0000 | NA |
| c_abs_line_z | 0.0000 | 0.0000 | NA |

- 11 box-derived candidate features tested univariately via offset logistic on F1/F2 and zero-refit F3; PBP team trigger-rate candidate evaluated separately (no 2023-24/2024-25 PBP history).
- Formal multiplicity: tests=158, strict_pre=20, BH q<=0.05=0, BH family q<=0.05=0, Holm<=0.05=0; by_family={'FBQ586_HIST_PROB': {'n': 108, 'strict_pre': 16, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}, 'FBQ586_MAKER': {'n': 6, 'strict_pre': 0, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}, 'FBQ586_T2735U': {'n': 44, 'strict_pre': 4, 'bh_le_005': 0, 'bh_family_le_005': 0, 'holm_le_005': 0}}.

## 9. Gates, Frozen Evaluation & Guardrails
- Gates: EDGE=False, DEPLOYABLE_FIX=False, verdict=NO EDGE; hist_prob_hits=[]; f3_prob_hits=[]; f3_roi_hits=[]; live_trigger_hits=[]; f3_live_quote_coverage_gate=False.
- frozen_evaluator: `{"preds_rows": 0, "variant": null, "error": "no F3 primary predictions"}`
- blind_recompute: `null`
- Guardrails: zero `translated_main_fair` (fair==ask) rows used; real-vig consensus_main for F1/F2; real Kalshi asks (pregame T-60m) with spread<=0.05 and exact ceil taker fees for F3; ET slate dates everywhere; Nov 28-29 excluded; DNP excluded; maker_fill_simulator.py run on shadow_sim.parquet; temp prediction dumps deleted; no SQLite opened/written; no live wiring/API/secrets/bets/git push.
- Limitations: (1) no NBA PBP for 2023-24/2024-25, so F1/F2 cannot test live hazard/usage mechanisms; (2) no live in-game NBA player-prop quotes exist locally, so live micro-shock ROI/EDGE is untestable and the F3 live-trigger piece uses stale pregame prices; (3) shadow_sim maker data cover only 9 ET dates (<15); (4) historical Kalshi mid is unavailable, so F1/F2 use real-vig consensus_main only.

## 10. Artifacts
- Script: `research/freebuff_runs/fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock_smoke.py`
- Metrics JSON: `research/freebuff_runs/fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock_smoke.json`
- Report: `research/freebuff_runs/fbq586_ap20261225_1217_live_nba_early_foul_trouble_micro_shock_smoke.md`
- MASTER_FINDINGS: 5-line verified summary appended (duplicate-guarded)
