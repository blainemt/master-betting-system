# FBQ-518: NFL ATTD Hidden Locks -- Red-Zone Vulture Index, Inside-5 Carry Share & Short-Yardage TD Concentration

Research only. Zero live wiring. Read-only inputs only. Local Python/NumPy/SciPy compute.
Generated: 2026-12-25T08:33:09.017283+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Coverage and CoS-064 guardrails

- Global Dec-2026 F3 coverage: quote_time_log pregame legs=130396 over 23 ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30799 tickers=30799; global gate(15+ dates, 23k+ legs)=True; Nov 28-29 excluded.
- NFL KXNFLTD recorder coverage: quote_time_log KXNFLTD rows=0, results.jsonl NFL rows=0 / KXNFLTD=0 -> recorder_present=False. Only a Dec-17 2026 capture exists: 4 slate dates (2026-12-17,2026-12-19,2026-12-20,2026-12-21), 16 events, 297 player 1+ markets, 283 resolvable spread<=0.05; **15+ ET date F3 gate=False**.
- Real-vig ATTD market check: odds_hist.db NFL markets={'player_reception_yds': 63984, 'player_receptions': 57351, 'player_rush_yds': 23357}; ATTD/touchdown rows=0; fs_parlay_legs NFL rows=82076 / touchdown rows=0 -> B1_market_close available=False; translated_main_fair rows used=0.
- Kalshi F3 exclusions: spread>0.05=1, DNP/unresolvable=13, non-skill=0; snap-only played (y=0)=16; exact ceil taker fee applied.

## 2. Features (strictly lagged) and model

- Label: anytime TD = rushing_tds + receiving_tds >= 1. PBP 2023-2026 REG; weekly stats through 2026 wk15; games closing pregame spread/total/roof; snap counts lagged only.
- Core (35): car_pg, tgt_pg, touch_pg, td_pg, snap_pct, rz_car_pg, rz_tgt_pg, i10_touch_pg, i5_car_pg, i2_car_pg, gl_car_pg, short_car_pg, rz_carry_share, rz_tgt_share, rz_touch_share, i10_touch_share, td_share_prior, td_per_touch, n_prior_games_log, is_qb, is_rb, is_wr, is_te, team_implied_total, team_spread, total_line, home_flag, abs_spread, dome, off_td_pg, off_rz_td_rate, def_td_allowed_pg, def_rush_td_allowed_pg, def_rec_td_allowed_pg, def_rz_td_allowed_rate.
- Vulture Index (21): i5_car_share, i5_touch_share, i2_carry_share, gl_carry_share, gl_touch_share, short_yard_share, i5_td_rate, qb_i5_rush_share, qb_i5_rush_td_share, qb_i2_rush_share, qb_sneak_share, rb2_i5_share, rb2_short_share, def_rz_rush_td_allowed_rate, def_i5_rush_td_allowed_rate, def_rz_rec_td_allowed_rate, is_qb_x_qb_i5_rush_share, is_qb_x_qb_sneak_share, is_rb_x_rb2_i5_share, is_rb_x_short_yard_share, is_rb_x_i5_car_share.
- Creative t2735u candidates (11): c_team_i5_pass_rate, c_team_rz_pass_rate, c_off_rz_rush_td_rate, c_off_rz_rec_td_rate, c_opp_rz_pass_share, c_snap_x_i5_share, c_is_te_x_rz_tgt_share, c_is_wr_x_rz_tgt_share, c_i5_rec_td_pg, c_gl_touch_pg, c_short_car_pg.
- Model: Stage-1 team TD Poisson (implied total, spread, total, home, prior team scoring/RZ rate, opponent RZ TD allowed & rush/pass split); Stage-2 player TD Poisson with log(lambda_team) offset on lagged usage + Vulture Index + context; P(>=1)=1-exp(-lambda_p) with train-only Platt.

## 3. F1/F2 OOS calibration (B=2000 game/date clustered bootstrap)

| Fold | n | n_games | Hit rate | Base rate | Brier model | Brier base | dBrier vs base [gid CI] | p | LogLoss model | LogLoss base | ECE |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 2024 | 5785 | 272 | 0.1901 | 0.1840 | 0.1377 | 0.1540 | 0.0163 [0.0130, 0.0195] | 0.00050 | 0.4344 | 0.4866 | 0.0148 |
| F2 2025 | 5977 | 272 | 0.1834 | 0.1872 | 0.1364 | 0.1498 | 0.0134 [0.0103, 0.0164] | 0.00050 | 0.4331 | 0.4765 | 0.0162 |
- B1_market_close is unavailable on F1/F2 (zero real-vig ATTD rows), so the mandatory F1/F2 B1 beat gate cannot pass; these rows are calibration evidence only, not a market-beat claim.
- 2026 weekly expanding WF (wk[8, 9, 10, 11, 12, 13, 14, 15], n=2631, games=117): Brier model 0.1320 vs base 0.1513, dBrier 0.0193 CI [0.0150, 0.0236] p=0.00050.

## 4. F3 Dec-17 Kalshi real-ask diagnostic (supplementary; fails 15+ ET date gate)

| Arm | n | games | dates | hit | mean ask | mean(ask+fee) | edge | edge CI gid | edge CI date | ROI post-fee | ROI CI gid | ROI CI date | p_roi_gid | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| YES 35-65c | 53 | 16 | 4 | 0.4717 | 0.4615 | 0.4815 | -0.0098 | [-0.1106, 0.0837] | [-0.0780, 0.0541] | -0.0152 | [-0.2301, 0.1956] | [-0.2744, 0.1330] | 0.55722 | 0.90177 |
| YES 20-35c | 69 | 16 | 4 | 0.2609 | 0.2590 | 0.2790 | -0.0181 | [-0.0956, 0.0598] | [-0.1825, 0.0108] | -0.0309 | [-0.3189, 0.2786] | [-0.5370, 0.0663] | 0.57971 | 0.90177 |
| ALL YES | 283 | 16 | 4 | 0.2473 | 0.2263 | 0.2413 | 0.0061 | [-0.0270, 0.0398] | [-0.0049, 0.0431] | 0.0792 | [-0.1503, 0.2989] | [0.0151, 0.4490] | 0.26537 | 0.61919 |
- NO ceiling (no_ask>=0.80): n=178 hit_no=0.8258 mean(no_ask+fee)=0.9084 edge=-0.0826 CI [-0.1338, -0.0354] ROI=-0.0926 CI [-0.1524, -0.0393] p=1.00000.

- F3 model vs real ask: Brier model 0.1752 vs ask 0.1695, dBrier vs ask -0.0057 CI [-0.0117, 0.0005] p=0.96202; log-loss model 0.5344 vs ask 0.5162, dLL -0.0183 CI [-0.0358, 0.0010] p=0.96552; ECE 0.0552 (P(ECE>0.03)=0.98551).
- Frozen evaluator: rows=283 metrics={"n": 283, "n_priced": 283, "hit_rate": 0.24734982332155478, "roi_pre_fee": 0.165628248788055, "roi_post_fee": 0.10001598775183257, "p_value_roi_post_fee_le0": 0.19740129935032483, "brier_model": 0.17522656883342808, "brier_market": 0.16949717314487636, "brier_skill_vs_market": -0.033802308216990484, "log_loss": 0.5344151932136723}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 283, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-17 .. 2026-12-21)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 283, "claimed": 283.0, "units": "count", "recomputed": 283, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.24734982332155478, "claimed": 0.24734982332155478, "units": "fraction", "recomputed": 0.24734982332155478, "diff": 0.0, "status"; temp files deleted.

## 5. Ablations and creative t2735u candidates

- Vulture ablation F1+F2: Brier primary 0.1370 vs no-vulture 0.1367; dBrier -0.0003 CI [-0.0008, 0.0002] (date [-0.0007, 0.0001]) p=0.91204.
- Creative block ablation F1+F2: Brier primary 0.1370 vs +creative 0.1369; dBrier 0.0002 CI [-0.0002, 0.0005] p=0.14393.
- Creative univariate WF candidates (22 tests, BH/Holm): hits q<=0.05 & CI>0 = 13.
| Candidate | Fold | n | dBrier vs base | 95% CI | p | BH q |
|---|---|---|---|---|---|---|
| c_snap_x_i5_share | F1 | 5785 | 0.0054 | [0.0041, 0.0068] | 0.00050 | 0.00110 |
| c_snap_x_i5_share | F2 | 5977 | 0.0052 | [0.0039, 0.0067] | 0.00050 | 0.00110 |
| c_is_wr_x_rz_tgt_share | F1 | 5785 | 0.0021 | [0.0013, 0.0029] | 0.00050 | 0.00110 |
| c_is_wr_x_rz_tgt_share | F2 | 5977 | 0.0019 | [0.0011, 0.0028] | 0.00050 | 0.00110 |
| c_i5_rec_td_pg | F1 | 5785 | 0.0009 | [0.0006, 0.0012] | 0.00050 | 0.00110 |
| c_i5_rec_td_pg | F2 | 5977 | 0.0014 | [0.0010, 0.0018] | 0.00050 | 0.00110 |
| c_gl_touch_pg | F1 | 5785 | 0.0091 | [0.0075, 0.0107] | 0.00050 | 0.00110 |
| c_gl_touch_pg | F2 | 5977 | 0.0098 | [0.0080, 0.0117] | 0.00050 | 0.00110 |
| c_short_car_pg | F1 | 5785 | 0.0052 | [0.0037, 0.0067] | 0.00050 | 0.00110 |
| c_short_car_pg | F2 | 5977 | 0.0044 | [0.0029, 0.0060] | 0.00050 | 0.00110 |
| c_is_te_x_rz_tgt_share | F2 | 5977 | 0.0001 | [0.0000, 0.0002] | 0.00100 | 0.00200 |
| c_off_rz_rush_td_rate | F2 | 5977 | 0.0001 | [0.0000, 0.0002] | 0.00150 | 0.00275 |
| c_opp_rz_pass_share | F1 | 5785 | 0.0002 | [0.0000, 0.0003] | 0.00950 | 0.01607 |
| c_team_i5_pass_rate | F1 | 5785 | 0.0003 | [-0.0000, 0.0005] | 0.02799 | 0.04398 |
| c_team_rz_pass_rate | F2 | 5977 | 0.0002 | [-0.0000, 0.0004] | 0.05747 | 0.08429 |
| c_team_rz_pass_rate | F1 | 5785 | 0.0001 | [-0.0001, 0.0003] | 0.14393 | 0.19790 |
| c_opp_rz_pass_share | F2 | 5977 | 0.0001 | [-0.0001, 0.0002] | 0.16642 | 0.21536 |
| c_is_te_x_rz_tgt_share | F1 | 5785 | 0.0000 | [-0.0000, 0.0001] | 0.26937 | 0.32922 |

## 6. Maker fill-conditional simulation (CoS-064 G3)

- shadow_sim.parquet rows=9989 dates=10 sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}; NFL rows=0, KXNFLTD rows=0; available=False. shadow_sim contains no NFL/KXNFLTD rows (NCAAB/NBA/NHL only); shadow_quotes.db was offloaded, so fill-conditional maker sim and |Delta_AS| are not estimable. No maker ROI claim is made.

## 7. Formal cells with BH/Holm

| Cell | Fold | n | Estimate | 95% CI gid | 95% CI date | p gid | p date | BH q gid | BH q date | Holm p |
|---|---|---|---|---|---|---|---|---|---|---|
| C01_F1_brier_vs_base | F1 | 5785 | 0.0163 | [0.0130, 0.0195] | [0.0129, 0.0197] | 0.00050 | 0.00050 | 0.00175 | 0.00140 | 0.00700 |
| C02_F1_logloss_vs_base | F1 | 5785 | 0.0522 | [0.0431, 0.0604] | [0.0427, 0.0612] | 0.00050 | 0.00050 | 0.00175 | 0.00140 | 0.00700 |
| C03_F2_brier_vs_base | F2 | 5977 | 0.0134 | [0.0103, 0.0164] | [0.0103, 0.0162] | 0.00050 | 0.00050 | 0.00175 | 0.00140 | 0.00700 |
| C04_F2_logloss_vs_base | F2 | 5977 | 0.0434 | [0.0354, 0.0517] | [0.0346, 0.0519] | 0.00050 | 0.00050 | 0.00175 | 0.00140 | 0.00700 |
| C05_F3_brier_vs_real_ask | F3 | 283 | -0.0057 | [-0.0117, 0.0005] | [-0.0084, 0.0018] | 0.96202 | 0.88856 | 1.00000 | 1.00000 | 1.00000 |
| C06_F3_logloss_vs_real_ask | F3 | 283 | -0.0183 | [-0.0358, 0.0010] | [-0.0277, -0.0081] | 0.96552 | 1.00000 | 1.00000 | 1.00000 | 1.00000 |
| C07_F3_yes35_65_edge | F3 | 53 | -0.0098 | [-0.1106, 0.0837] | [-0.0780, 0.0541] | 0.57671 | 0.69565 | 0.90177 | 1.00000 | 1.00000 |
| C08_F3_yes35_65_roi | F3 | 53 | -0.0152 | [-0.2301, 0.1956] | [-0.2744, 0.1330] | 0.55722 | 0.72914 | 0.90177 | 1.00000 | 1.00000 |
| C09_F3_yes20_35_edge | F3 | 69 | -0.0181 | [-0.0956, 0.0598] | [-0.1825, 0.0108] | 0.67116 | 0.92904 | 0.93963 | 1.00000 | 1.00000 |
| C10_F3_yes20_35_roi | F3 | 69 | -0.0309 | [-0.3189, 0.2786] | [-0.5370, 0.0663] | 0.57971 | 0.68466 | 0.90177 | 1.00000 | 1.00000 |
| C11_F3_no_ceiling_roi | F3 | 178 | -0.0926 | [-0.1524, -0.0393] | [-0.1539, -0.0780] | 1.00000 | 1.00000 | 1.00000 | 1.00000 | 1.00000 |
| C12_vulture_ablation | F1+F2 | 11762 | -0.0003 | [-0.0008, 0.0002] | [-0.0007, 0.0001] | 0.91204 | 0.94053 | 1.00000 | 1.00000 | 1.00000 |
| C13_creative_block_ablation | F1+F2 | 11762 | 0.0002 | [-0.0002, 0.0005] | [-0.0001, 0.0005] | 0.14393 | 0.13393 | 0.40300 | 0.31251 | 1.00000 |
| C14_F3_all_yes_roi | F3 | 283 | 0.0792 | [-0.1503, 0.2989] | [0.0151, 0.4490] | 0.26537 | 0.00050 | 0.61919 | 0.00140 | 1.00000 |

## 8. Pass/fail gate

- `EDGE`: False. Requires F1 & F2 beat B1_market_close (both Brier/log-loss, CI>0, BH q<=0.05) AND positive net-of-fee real-ask taker or maker ROI on 15+ ET slate_date Dec-2026 F3.
- `DEPLOYABLE FIX`: False. Requires F1/F2 B1 beat or fill-conditional |Delta_AS| reduction with BH q<=0.05; beating base rate alone does not qualify.
- Requirements: {"f1_beats_b1": false, "f2_beats_b1": false, "f3_15_et_dates": false, "f3_positive_net_fee_roi_ci_bh": false}.

## 9. Diagnosis / why it missed

- F1/F2 have zero historical real-vig ATTD market rows (odds_hist.db NFL markets are reception_yds/receptions/rush_yds only; fs_parlay_legs has zero touchdown rows), so B1_market_close is not computable and the mandatory F1/F2 B1 beat gate fails. KXNFLTD is absent from quote_time_log and results.jsonl; only a single Dec-17 capture exists (4 ET slate dates, <15-date F3 gate), and shadow_sim has 0 NFL rows (maker sim not estimable).

## 10. Next hypothesis

- Restore KXNFLTD capture into quote_time_log/results.jsonl across 15+ ET dates (or add historical ATTD market closes to odds_hist.db) so the mandatory B1/F3 gates are testable; then re-test Vulture Index residual-over-market logit and maker fill-conditional adverse selection.

## 11. Artifacts

- Script: `research/freebuff_runs/fbq518_nfl_attd_vulture_index_goalline_carry_hidden_locks.py`
- Metrics: `research/freebuff_runs/fbq518_nfl_attd_vulture_index_goalline_carry_hidden_locks.json`
- Report: `research/freebuff_runs/fbq518_nfl_attd_vulture_index_goalline_carry_hidden_locks.md`
- No raw prediction dump kept (not an EDGE winner).
