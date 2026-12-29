# FBQ-692: NFL ATTD Sharp Filter -- Pure Goal-Line Bellcows vs Vultured Backfields (35-65c YES & 83-95c NO)

Research only. Zero live wiring. Read-only inputs only. Local Python/NumPy/SciPy/DuckDB compute.
Generated: 2026-12-26T11:24:11.278183+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | historical real-vig ATTD rows=0 (odds_hist NFL markets={'player_reception_yds': 63984, 'player_receptions': 57351, 'player_rush_yds': 23357}; ATTD rows=0); B1 unavailable |
| Beats Kalshi mid F1/F2 & F3 | **False** | historical NFL prop Kalshi mid absent; quote_time_log KXNFLTD rows=0; supplementary captures 6 ET dates (<15) |
| Positive net-of-fee real-ask ROI on 15+ ET-date Dec-2026 F3 | **False** | F3 gate=False (global Dec ET dates=24, KXNFLTD recorder rows=0; supplementary dates=6) |
| Fill-conditional maker AS / ROI | **Not eligible** | shadow_sim rows=9989 dates=10 NFL rows=0 |
| **Final verdict** | **NO EDGE** | formal cells=25, BH q<=0.05=7, Holm q<=0.05=7 |

## 2. Coverage & CoS-064 Guardrails

- Global Dec-2026 F3 coverage: quote_time_log pregame legs=132982 over 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=31540 tickers=31540; global gate(15+ dates, 23k+ legs)=True; Nov 28-29 excluded.
- NFL KXNFLTD recorder coverage: quote_time_log KXNFLTD rows=0, results.jsonl NFL rows=0 / KXNFLTD=0 -> recorder_present=False. Supplementary real-ask captures: Dec-17 capture (329 markets/16 events) + exp254 snapshots (Dec 10, Dec 25; 81 matched tickers, 66 with results) -> valid panel n=352 over 6 ET dates (2026-12-10,2026-12-17,2026-12-19,2026-12-20,2026-12-21,2026-12-25); **15+ ET-date F3 gate=False**.
- Real-vig ATTD market check: odds_hist.db NFL markets={'player_reception_yds': 63984, 'player_receptions': 57351, 'player_rush_yds': 23357}; ATTD/touchdown rows=0; fs_parlay_legs NFL rows=82076 / touchdown rows=0 -> B1_market_close available=False; translated_main_fair rows used=0.
- PBP coverage: local PBP exists 2023-2026 only (no 2020-2022 PBP locally). Outcome-only 2020-2026 weekly panel classified RB1 by prior weighted carries: 2020 rb1_hit=0.4121; 2021 rb1_hit=0.4320; 2022 rb1_hit=0.4022; 2023 rb1_hit=0.4062; 2024 rb1_hit=0.4338; 2025 rb1_hit=0.3879; 2026 rb1_hit=0.4467.
- F3 exclusions: spread>0.05=2, price invalid=0, unmatched/unresolved=24, non-skill=0, DNP excluded; exact ceil taker fee applied.

## 3. Features (strictly lagged) and model

- Label: anytime TD = rushing_tds + receiving_tds >= 1. PBP 2023-2026 REG; weekly stats through 2026 wk16 as played; pregame spread/total/roof; snap counts lagged only.
- RB1 rule: top RB on each team-week by strictly prior weighted inside-5 carries (tiebreak prior carries, prior targets). Vulture flag = non-RB1 inside-5 carry share >= 0.35 (QB + backup RB competing); bellcow flag = non-RB1 share < 0.35; weak RZ run defense flag = opponent prior i5 rush TD allowed rate >= 0.35.
- Core (35): car_pg, tgt_pg, touch_pg, td_pg, snap_pct, rz_car_pg, rz_tgt_pg, i10_touch_pg, i5_car_pg, i2_car_pg, gl_car_pg, short_car_pg, rz_carry_share, rz_tgt_share, rz_touch_share, i10_touch_share, td_share_prior, td_per_touch, n_prior_games_log, is_qb, is_rb, is_wr, is_te, team_implied_total, team_spread, total_line, home_flag, abs_spread, dome, off_td_pg, off_rz_td_rate, def_td_allowed_pg, def_rush_td_allowed_pg, def_rec_td_allowed_pg, def_rz_td_allowed_rate.
- Vulture/RB1 block (35): i5_car_share, i5_touch_share, i2_carry_share, gl_carry_share, gl_touch_share, short_yard_share, i5_td_rate, qb_i5_rush_share, qb_i5_rush_td_share, qb_i2_rush_share, qb_sneak_share, rb2_i5_share, rb2_short_share, def_rz_rush_td_allowed_rate, def_i5_rush_td_allowed_rate, def_rz_rec_td_allowed_rate, is_rb1, rb1_i5_car_share, rb1_nonrb1_i5_share, rb1_vulture_flag, rb1_bellcow_flag, rb1_qb_i5_share, rb1_nonrb1_nonqb_i5_share, rb1_weak_rz_flag, rb1_weak_rz_rz_flag, is_rb1_x_nonrb1_i5_share, is_rb1_x_bellcow, is_rb1_x_weak_rz, is_rb1_x_bellcow_x_weak_rz, is_rb1_x_vulture, is_qb_x_qb_i5_rush_share, is_qb_x_qb_sneak_share, is_rb_x_rb2_i5_share, is_rb_x_short_yard_share, is_rb_x_i5_car_share.
- RB1-specific model features (42): car_pg, tgt_pg, touch_pg, td_pg, snap_pct, rz_car_pg, i5_car_pg, i2_car_pg, gl_car_pg, short_car_pg, rz_carry_share, i5_car_share, gl_carry_share, short_yard_share, i5_td_rate, td_share_prior, td_per_touch, n_prior_games_log, rb1_i5_car_share, rb1_nonrb1_i5_share, rb1_vulture_flag, rb1_bellcow_flag, rb1_qb_i5_share, rb1_nonrb1_nonqb_i5_share, rb1_weak_rz_flag, qb_i5_rush_share, rb2_i5_share, qb_sneak_share, def_rz_rush_td_allowed_rate, def_i5_rush_td_allowed_rate, def_rz_td_allowed_rate, team_implied_total, team_spread, total_line, home_flag, abs_spread, dome, off_td_pg, off_rz_td_rate, def_td_allowed_pg, def_rush_td_allowed_pg, def_rec_td_allowed_pg.
- Creative t2735u candidates (25): c_team_i5_pass_rate, c_team_rz_pass_rate, c_off_rz_rush_td_rate, c_off_rz_rec_td_rate, c_opp_rz_pass_share, c_snap_x_i5_share, c_is_te_x_rz_tgt_share, c_is_wr_x_rz_tgt_share, c_i5_rec_td_pg, c_gl_touch_pg, c_short_car_pg, c_rb1_i5_share_x_implied, c_rb1_nonrb1_i5_share_x_spread, c_rb1_bellcow_x_weakrz, c_rb1_vulture_x_strongrz, c_rb1_td_rate_x_i5share, c_rb1_team_i5_pass_rate, c_rb1_snap_x_i5share, c_rb1_car_x_weakrz, c_rb1_gl_share_x_weakrz, c_rb1_short_share_x_implied, c_rb1_qb_share_x_short, c_rb1_rb2_share_x_gl, c_rb1_opp_rz_td_x_i5share, c_rb1_i5_td_rate_x_weakrz.
- Model: Stage-1 team TD Poisson + Stage-2 player TD Poisson (log lambda_team offset) on PRIMARY_FEATURES; separate RB1-only Stage-2 model; train-only Platt calibration. F1 trains 2023, F2 trains 2023-2024 (zero gid overlap).

## 4. F1/F2 OOS calibration & mechanism (B=2000 game/date clustered bootstrap)

| Fold | Model | n | games | Hit | Base | Brier model | Brier base | dBrier [gid CI] | p | LogLoss model | dLL [gid CI] | ECE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 2024 | PRIMARY | 5785 | 272 | 0.1901 | 0.1840 | 0.1383 | 0.1540 | 0.0157 [0.0122, 0.0194] | 0.00050 | 0.4356 | 0.0509 [0.0420, 0.0604] | 0.0162 |
| F1 2024 | RB1_ONLY | 544 | 272 | 0.4301 | 0.4110 | 0.2420 | 0.2455 | 0.0034 [-0.0081, 0.0157] | 0.28836 | 0.6812 | 0.0029 [-0.0242, 0.0299] | 0.0581 |
| F2 2025 | PRIMARY | 5977 | 272 | 0.1834 | 0.1872 | 0.1361 | 0.1498 | 0.0137 [0.0106, 0.0167] | 0.00050 | 0.4323 | 0.0442 [0.0355, 0.0523] | 0.0152 |
| F2 2025 | RB1_ONLY | 544 | 272 | 0.4062 | 0.4209 | 0.2339 | 0.2414 | 0.0075 [-0.0037, 0.0190] | 0.10545 | 0.6608 | 0.0151 [-0.0090, 0.0394] | 0.0521 |
- B1_market_close is unavailable on F1/F2 (zero real-vig ATTD rows), so these rows are calibration evidence only, not a market-beat claim.

| Fold | RB1 subset | n | Hit rate | Mean model p | Brier |
|---|---|---|---|---|---|
| F1 2024 | rb1_all | 544 | 0.4301 | 0.4713 | 0.2420 |
| F1 2024 | rb1_vulture | 426 | 0.4155 | 0.4616 | 0.2430 |
| F1 2024 | rb1_bellcow | 118 | 0.4831 | 0.5064 | 0.2387 |
| F1 2024 | rb1_bellcow_weakrz | 53 | 0.4528 | 0.4938 | 0.2496 |
| F1 2024 | rb1_vulture_strongrz | 247 | 0.4818 | 0.4782 | 0.2547 |
| F2 2025 | rb1_all | 544 | 0.4062 | 0.4583 | 0.2339 |
| F2 2025 | rb1_vulture | 478 | 0.3912 | 0.4489 | 0.2346 |
| F2 2025 | rb1_bellcow | 66 | 0.5152 | 0.5265 | 0.2288 |
| F2 2025 | rb1_bellcow_weakrz | 17 | 0.4706 | 0.4372 | 0.2330 |
| F2 2025 | rb1_vulture_strongrz | 273 | 0.4469 | 0.4899 | 0.2425 |
- Mechanism hit-rate differences: F1 vulture-bellcow=-0.0676 (CI [-0.1739, 0.0309], p_vulture_lower=0.0880); F1 weakRZ-strongRZ bellcow=-0.0549 (CI [-0.2412, 0.1185], p=0.7396); F2 vulture-bellcow=-0.1239 (CI [-0.2563, -0.0049], p_vulture_lower=0.0205); F2 weakRZ-strongRZ bellcow=-0.0600 (CI [-0.3477, 0.2369], p=0.6532).

- Ablations F1+F2: no-vulture vs primary dBrier=-0.0004 CI [-0.0011, 0.0002] p=0.91954; +creative vs primary dBrier=-0.0003 CI [-0.0007, 0.0001] p=0.89905; creative univariate WF hits=38/50.

## 5. F3 Dec-2026 supplementary real-ask diagnostic (non-certifying; 6 ET dates < 15)

- Model vs real ask: n=352 dates=6 dBrier=-0.0111 CI [-0.0178, -0.0045] p=1.00000; dLL=-0.0364 CI [-0.0581, -0.0164] p=0.99950.
- Model vs Kalshi mid: n=352 dates=6 dBrier=-0.0107 CI [-0.0172, -0.0040] p=0.99900; dLL=-0.0358 CI [-0.0602, -0.0147] p=1.00000.

| Arm | Side | n | games | dates | Hit | mean ask | mean ask+fee | ROI post-fee [gid CI] | ROI CI date | p_roi | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|
| target_rb1_vulture_no_83_95 | no | 3 | 3 | 2 | 1.0000 | 0.9100 | 0.9200 | 0.0913 [0.0417, 0.1905] | [0.0417, 0.1905] | 0.00050 | 0.0018 |
| target_rb1_bellcow_weakrz_yes_35_65 | yes | 2 | 2 | 1 | 0.5000 | 0.5500 | 0.5700 | -0.0566 [-1.0000, 0.8868] | [n/a, n/a] | 0.72014 | 1.0000 |
| rb1_yes_35_65 | yes | 25 | 17 | 5 | 0.4000 | 0.4996 | 0.5196 | -0.2188 [-0.6410, 0.2315] | [-0.5191, -0.1583] | 0.83658 | n/a |
| rb1_no_83_95 | no | 3 | 3 | 2 | 1.0000 | 0.9100 | 0.9200 | 0.0913 [0.0417, 0.1905] | [0.0417, 0.1905] | 0.00050 | n/a |
| rb1_bellcow_yes_35_65 | yes | 2 | 2 | 1 | 0.5000 | 0.5500 | 0.5700 | -0.0566 [-1.0000, 0.8868] | [n/a, n/a] | 0.72014 | n/a |
| rb1_vulture_yes_35_65 | yes | 23 | 17 | 5 | 0.3913 | 0.4952 | 0.5152 | -0.2329 [-0.6715, 0.2641] | [-0.5037, -0.1645] | 0.82259 | n/a |
| all_valid_yes | yes | 352 | 19 | 6 | 0.2244 | 0.2078 | 0.2224 | -0.0286 [-0.2329, 0.1935] | [-0.2422, 0.1794] | 0.60270 | n/a |
| no_ceiling | no | 233 | 19 | 6 | 0.8627 | 0.9082 | 0.9186 | -0.0623 [-0.1161, -0.0154] | [-0.1127, -0.0064] | 0.99750 | n/a |
| model_selected_yes | yes | 176 | 19 | 6 | 0.1364 | 0.1390 | 0.1516 | -0.2010 [-0.5133, 0.1541] | [-0.6710, 0.0069] | 0.87406 | n/a |

## 6. Maker simulation check

- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9989 dates=10 sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564} NFL rows=0 / KXNFLTD rows=0 -> available=False. shadow_sim contains no NFL/KXNFLTD rows (NCAAB/NBA/NHL only); fill-conditional maker sim and |Delta_AS| are not estimable. No maker ROI claim is made.

- Full shadow_sim diagnostic (not NFL, not a claim): n=9989 dates=10 fill_rate=0.1261 y_fill=0.5270 adverse_vs_all=0.0213 roi_fill_ceil=-0.0097 CI_gid=[-0.0608, 0.0414] CI_gid_ADV=[-0.0137, 0.0554].

## 7. Verification (frozen_evaluator + blind_recompute)

- frozen_evaluator rows=352 dates=6 metrics={'n': 352, 'n_priced': 352, 'hit_rate': 0.22443181818181818, 'roi_pre_fee': 0.05148897981613588, 'roi_post_fee': -0.008640361871488356, 'p_value_roi_post_fee_le0': 0.5262368815592204, 'brier_model': 0.16403359492117997, 'brier_market': 0.15297073863636365, 'brier_skill_vs_market': -0.07232008149685765, 'log_loss': 0.504560228033691}.
- blind_recompute result=REPRO_OK_NO_EDGE (reproduction check only; no EDGE); temp prediction/eval dumps deleted.

## 8. Diagnosis & next steps

- F1/F2 have zero historical real-vig ATTD rows (odds_hist.db NFL markets are reception_yds/receptions/rush_yds only; fs_parlay_legs has zero touchdown rows) and no historical Kalshi mid, so B1_market_close is unavailable and the mandatory F1/F2 dual-baseline beat gate cannot pass. KXNFLTD is absent from quote_time_log and results.jsonl (0 rows); supplementary Dec-2026 real-ask captures cover only 6 ET dates (<15-date F3 gate). shadow_sim has 0 NFL rows so maker sim is not estimable. Local PBP exists for 2023-2026 only (no 2020-2022 PBP locally; 2020-2026 weekly outcome-only panel used for coverage).
- Restore KXNFLTD real quotes into quote_time_log/results.jsonl across 15+ ET dates (or add historical ATTD market closes to odds_hist.db) so the mandatory dual-baseline and 15+ date F3 gates become testable; then re-test the RB1 vulture/bellcow filter and maker fill-conditional adverse selection.
