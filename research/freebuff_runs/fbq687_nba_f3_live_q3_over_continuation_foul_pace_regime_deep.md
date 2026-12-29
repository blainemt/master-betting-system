# FBQ-687 — Deep Audit of NBA Live Q3 F3 Taker ROI Arms (FBQ-627 Follow-Up)

**VERDICT: NO EDGE**

Research only; zero live wiring; read-only inputs; no bets/API/git push. Every EDGE/DEPLOYABLE FIX claim must beat BOTH B1_market_close (or B1_live_market) AND Kalshi mid OOS with clustered 95% CI and BH q<=0.05.

## Scope, data, and CoS-064 guardrails
- Coverage gate: full F3 coverage=True; quote_time_log rows=3012304, unique legs=66491, ET dates=24; results.jsonl rows=31540, settled ET dates=24. ET slate_date joins via America/New_York; Nov 28-29 excluded; translated_main_fair rows used=0.
- F3 live NBA panel: rows=4062, unique lines=2031, events=89, ET dates=15 (2026-12-03 to 2026-12-23); spread<=0.05; DNP excluded; exact taker ceil fees; alt band rows=266 events=89.
- Historical F1/F2: Q1 early-continuation panel n={'2023-24': 1228, '2024-25': 1224, '2025-26': 1206}, gid-disjoint folds; full 1H PBP for 2023-24/2024-25 is unavailable locally, so F1/F2 use the Q1 proxy; historical Kalshi mid totals are unavailable locally (hist_kalshi_mid_baseline_available=False). Direct 1H PBP chronological N1/N2 within 2025-26 are supplementary.
- Real-vig audit: translated_main_fair total rows in parlay-leg table=631421, used=0.

## Exact FBQ-627 arm reproduction and nestedness
| arm | n | events | dates | avg_ask | hit | ROI | ROI CI gid | BH q |
|---|---|---|---|---|---|---|---|---|
| REG_pw_hi_alt_over_80_92_thr8 | 62 | 19 | 9 | 0.86630 | 0.95160 | 0.08376 | [0.03439, 0.12246] | 0.00852 |
| REG_luck3_lo_alt_over_80_92_thr8 | 23 | 7 | 6 | 0.86350 | 1.00000 | 0.14257 | [0.1378, 0.14723] | 0.00262 |
- Reproduction check: {"REG_pw_hi_alt_over_80_92_thr8": {"n": 62, "roi": 0.083762, "expected_n": 62, "expected_roi": 0.08376, "n_match": true, "roi_abs_diff": 2e-06}, "REG_luck3_lo_alt_over_80_92_thr8": {"n": 23, "roi": 0.142573, "expected_n": 23, "expected_roi": 0.14257, "n_match": true, "roi_abs_diff": 3e-06}}.
- Nestedness: pw_hi n=62, luck3_lo n=23, intersection=23, luck3_lo subset of pw_hi=True; pw_only=39. The two arms are not independent.

## Deep audit: stability, regime, foul-bonus, pace vs 3PT, spread/depth, fees
### REG_pw_hi_alt_over_80_92_thr8
- Leave-one-out stability: leave-one-slate_date ROI min=0.07198 max=0.11590 all_positive=True (folds=9); leave-one-event_id ROI min=0.07885 max=0.10219 all_positive=True (folds=19).
- Spread/depth: spread counts={'0.01': 41, '0.02': 16, '0.03': 1, '0.04': 3, '0.05': 1}; ladder lines median=29.0; spread<=1c n=41 ROI=0.09213; spread<=2c n=57 ROI=0.08000.
- Fees: exact ceil fee avg=0.01177 per contract; fee drag on cost=0.01341; pre-fee ROI approx=0.09849; net ROI=0.08376.
- Model mechanism: mean p_NBA627_CRE=0.78200 vs Kalshi mid=0.85880 and ask=0.86630; post-fee edge vs ask=-0.09600; hit=0.95160; break-even hit=0.87810. Model-implied probability is below ask/mid, so the positive arm ROI is not model-edge supported.
- Per-date ROI: 2026-12-07:0.12994(n=2), 2026-12-10:-0.05482(n=6), 2026-12-12:0.14548(n=10), 2026-12-13:0.13636(n=3), 2026-12-16:0.13852(n=6), 2026-12-18:0.14566(n=7), 2026-12-21:0.14007(n=7), 2026-12-22:0.14943(n=4), 2026-12-23:-0.00067(n=17).
### REG_luck3_lo_alt_over_80_92_thr8
- Leave-one-out stability: leave-one-slate_date ROI min=0.13977 max=0.14401 all_positive=True (folds=6); leave-one-event_id ROI min=0.13977 max=0.14482 all_positive=True (folds=7).
- Spread/depth: spread counts={'0.01': 18, '0.02': 2, '0.04': 3}; ladder lines median=29.0; spread<=1c n=18 ROI=0.14869; spread<=2c n=20 ROI=0.14351.
- Fees: exact ceil fee avg=0.01174 per contract; fee drag on cost=0.01341; pre-fee ROI approx=0.15811; net ROI=0.14257.
- Model mechanism: mean p_NBA627_CRE=0.81390 vs Kalshi mid=0.85610 and ask=0.86350; post-fee edge vs ask=-0.06130; hit=1.00000; break-even hit=0.87520. Model-implied probability is below ask/mid, so the positive arm ROI is not model-edge supported.
- Per-date ROI: 2026-12-10:0.14504(n=3), 2026-12-12:0.15607(n=4), 2026-12-13:0.13636(n=3), 2026-12-16:0.13852(n=6), 2026-12-18:0.13636(n=3), 2026-12-21:0.14286(n=4).
- Feature regime means (exact arms vs rest of alt band):
| regime | n | pre_fouls_h1 | pre_q2_bonus_any | pre_pen_any | cap_live_pace_rel | h1_pace_rel | h1_3pa_rel | bonus_early_any | q3_bonus_reached | ladder_lines |
|---|---|---|---|---|---|---|---|---|---|---|
| pw_hi | 62 | 21.85000 | 1.00000 | 0.23330 | 3.52710 | -7.08580 | 0.03710 | 0.58060 | 0.95000 | 29.50000 |
| luck3_lo | 23 | 24.52170 | 1.00000 | 0.13040 | 3.89780 | -6.44140 | 0.02480 | 1.00000 | 0.86960 | 29.52170 |
| alt_rest | 204 | 18.43580 | 0.78210 | 0.25700 | -0.15180 | -10.01010 | 0.02610 | 0.51470 | 0.82120 | 28.02450 |

## Event-comonotonic null simulation (family-wise small-sample check)
- Null=mid: family arms=41, B=2000; max observed ROI=0.25945; FW p(max_null>=max_obs)=0.37631; p(any arm>=luck3_lo ROI 0.14257)=0.87406; p_null(pw_hi)=0.12344, p_null(luck3_lo)=0.24838; null max mean=0.60586, 95th=2.15789.
- Null=cost: family arms=41, B=2000; max observed ROI=0.25945; FW p(max_null>=max_obs)=0.45827; p(any arm>=luck3_lo ROI 0.14257)=0.91204; p_null(pw_hi)=0.17991, p_null(luck3_lo)=0.28636; null max mean=0.74505, 95th=3.21053.

## Historical F1/F2 NBA validation (Q1 proxy) and N1/N2 1H PBP supplement
- F1/F2 cells (vs B1_MARKET_CLOSE and B1_LIVE_MARKET; Kalshi mid unavailable):
| fold | cell | n | actual_over | p_b1_close | p_b1_live | p_q1_FOUL | p_q1_CRE |
|---|---|---|---|---|---|---|---|
| F1 | ALL | 1224 | 0.49670 | 0.49010 | 0.50000 | 0.49510 | 0.53030 |
| F1 | thr8 | 202 | 0.44550 | 0.20790 | 0.50000 | 0.41290 | 0.52260 |
| F1 | thr12 | 95 | 0.42110 | 0.15480 | 0.50000 | 0.38630 | 0.49000 |
| F1 | thr15 | 50 | 0.46000 | 0.12100 | 0.50000 | 0.36580 | 0.41890 |
| F1 | bonus8 | 118 | 0.42370 | 0.20620 | 0.50000 | 0.43810 | 0.55510 |
| F1 | pw_hi8 | 109 | 0.41280 | 0.20320 | 0.50000 | 0.41770 | 0.54640 |
| F2 | ALL | 1206 | 0.46600 | 0.47000 | 0.50000 | 0.49840 | 0.49890 |
| F2 | thr8 | 231 | 0.53250 | 0.22480 | 0.50000 | 0.46630 | 0.50480 |
| F2 | thr12 | 104 | 0.57690 | 0.16780 | 0.50000 | 0.45100 | 0.49050 |
| F2 | thr15 | 59 | 0.54240 | 0.13720 | 0.50000 | 0.45180 | 0.47900 |
| F2 | bonus8 | 166 | 0.52410 | 0.21880 | 0.50000 | 0.47110 | 0.50430 |
| F2 | pw_hi8 | 140 | 0.51430 | 0.21570 | 0.50000 | 0.45500 | 0.49930 |
- Historical gate: F1 primary=False (4/8), F2 primary=False (4/8); both folds=False; Kalshi mid available=False; hist_gate_pass=False.
- N1/N2 within-2025-26 chronological 1H PBP supplement cells:
  - N1_within_2025_26 ALL: n=308, actual_over=0.49350, p_b1_close=0.51200, p_b1_live=0.50000, p_PF=0.47980, p_CRE=0.48150.
  - N1_within_2025_26 thr8: n=80, actual_over=0.40000, p_b1_close=0.19450, p_b1_live=0.50000, p_PF=0.44250, p_CRE=0.45560.
  - N1_within_2025_26 thr12: n=55, actual_over=0.40000, p_b1_close=0.14870, p_b1_live=0.50000, p_PF=0.43500, p_CRE=0.43910.
  - N1_within_2025_26 bonus8: n=36, actual_over=0.47220, p_b1_close=0.20850, p_b1_live=0.50000, p_PF=0.45280, p_CRE=0.50700.
  - N1_within_2025_26 pw_hi8: n=65, actual_over=0.38460, p_b1_close=0.19000, p_b1_live=0.50000, p_PF=0.43940, p_CRE=0.45490.
  - N1_within_2025_26 luck3_lo8: n=19, actual_over=0.42110, p_b1_close=0.22930, p_b1_live=0.50000, p_PF=0.47570, p_CRE=0.52010.
  - N2_within_2025_26 ALL: n=267, actual_over=0.52060, p_b1_close=0.47680, p_b1_live=0.50000, p_PF=0.48490, p_CRE=0.48690.
  - N2_within_2025_26 thr8: n=84, actual_over=0.53570, p_b1_close=0.21400, p_b1_live=0.50000, p_PF=0.46190, p_CRE=0.47280.
  - N2_within_2025_26 thr12: n=54, actual_over=0.51850, p_b1_close=0.16620, p_b1_live=0.50000, p_PF=0.45730, p_CRE=0.47510.
  - N2_within_2025_26 bonus8: n=38, actual_over=0.55260, p_b1_close=0.19770, p_b1_live=0.50000, p_PF=0.45360, p_CRE=0.50650.
  - N2_within_2025_26 pw_hi8: n=62, actual_over=0.56450, p_b1_close=0.20670, p_b1_live=0.50000, p_PF=0.45920, p_CRE=0.47020.
  - N2_within_2025_26 luck3_lo8: n=16, actual_over=0.50000, p_b1_close=0.24700, p_b1_live=0.50000, p_PF=0.48920, p_CRE=0.50650.

## F3 score tests vs KALSHI_MID and B1_LIVE_MARKET (OOS Dec-2026)
- Creative t2735u PBP/DuckDB candidate features WF-tested in NBA687_CRE (25 new features added to FBQ-627 features): `fb687_bonus_x_shock`, `fb687_bonus_q2_time_x_shock`, `fb687_fouls_min_x_shock`, `fb687_ftbonus_share_x_shock`, `fb687_q2foul_delta_x_shock`, `fb687_pace_x_3pa`, `fb687_fouls_x_3p`, `fb687_whistle_x_luck3`, `fb687_luck2_share`, `fb687_luck_ft_share`, `fb687_ext8`, `fb687_ext8_bonus`, `fb687_ext8_pw`, `fb687_abs_shock`, `fb687_shock_sq`, `fb687_pace_minus_3p`, `fb687_foul_bonus_rate`, `fb687_micro_decel_x_bonus`, `fb687_pts_share_x_bonus`, `fb687_pw_x_foul`, `fb687_struct_x_bonus`, `fb687_ftbonus_share`, `fb687_bonus_q2_team_count`, `fb687_fouls_per_min_h1`, `fb687_bonus_early_any`. Tested in F1/F2, N1/N2 and F3; no NBA687_CRE cell passes the dual-baseline gate.
| band | cell | spec | n | mean_mid | hit | p_model | brier_mid | brier_model | ll_mid | ll_model |
|---|---|---|---|---|---|---|---|---|---|---|
| main | ALL | NBA627_BASIC | 89 | 0.49930 | 0.48310 | 0.47720 | 0.24520 | 0.27904 | 0.68180 | 0.75634 |
| main | ALL | NBA627_DECOMP | 89 | 0.49930 | 0.48310 | 0.49550 | 0.24520 | 0.26897 | 0.68180 | 0.73163 |
| main | ALL | NBA627_PACEFOUL | 89 | 0.49930 | 0.48310 | 0.49440 | 0.24520 | 0.26966 | 0.68180 | 0.73401 |
| main | ALL | NBA627_LUCK | 89 | 0.49930 | 0.48310 | 0.49560 | 0.24520 | 0.26989 | 0.68180 | 0.73397 |
| main | ALL | NBA627_CRE | 89 | 0.49930 | 0.48310 | 0.49530 | 0.24520 | 0.27045 | 0.68180 | 0.73589 |
| main | ALL | NBA687_CRE | 89 | 0.49930 | 0.48310 | 0.49790 | 0.24520 | 0.26853 | 0.68180 | 0.73291 |
| main | thr12 | NBA627_BASIC | 12 | 0.50880 | 0.50000 | 0.32690 | 0.24184 | 0.31148 | 0.67690 | 0.83413 |
| main | thr12 | NBA627_DECOMP | 12 | 0.50880 | 0.50000 | 0.44350 | 0.24184 | 0.29306 | 0.67690 | 0.78232 |
| main | thr12 | NBA627_PACEFOUL | 12 | 0.50880 | 0.50000 | 0.44710 | 0.24184 | 0.28303 | 0.67690 | 0.76221 |
| main | thr12 | NBA627_LUCK | 12 | 0.50880 | 0.50000 | 0.45260 | 0.24184 | 0.29192 | 0.67690 | 0.78014 |
| main | thr12 | NBA627_CRE | 12 | 0.50880 | 0.50000 | 0.45060 | 0.24184 | 0.28393 | 0.67690 | 0.76397 |
| main | thr12 | NBA687_CRE | 12 | 0.50880 | 0.50000 | 0.45040 | 0.24184 | 0.28811 | 0.67690 | 0.77843 |
| alt | ALL | NBA627_BASIC | 266 | 0.85800 | 0.82330 | 0.77540 | 0.14369 | 0.16290 | 0.46043 | 0.50893 |
| alt | ALL | NBA627_DECOMP | 266 | 0.85800 | 0.82330 | 0.79980 | 0.14369 | 0.15235 | 0.46043 | 0.48069 |
| alt | ALL | NBA627_PACEFOUL | 266 | 0.85800 | 0.82330 | 0.79940 | 0.14369 | 0.15268 | 0.46043 | 0.48033 |
| alt | ALL | NBA627_LUCK | 266 | 0.85800 | 0.82330 | 0.80040 | 0.14369 | 0.15243 | 0.46043 | 0.48032 |
| alt | ALL | NBA627_CRE | 266 | 0.85800 | 0.82330 | 0.80040 | 0.14369 | 0.15301 | 0.46043 | 0.48099 |
| alt | ALL | NBA687_CRE | 266 | 0.85800 | 0.82330 | 0.80230 | 0.14369 | 0.15263 | 0.46043 | 0.47890 |
| alt | thr12 | NBA627_BASIC | 41 | 0.85940 | 0.95120 | 0.66240 | 0.05482 | 0.13068 | 0.23670 | 0.43923 |
| alt | thr12 | NBA627_DECOMP | 41 | 0.85940 | 0.95120 | 0.76240 | 0.05482 | 0.08431 | 0.23670 | 0.32631 |
| alt | thr12 | NBA627_PACEFOUL | 41 | 0.85940 | 0.95120 | 0.76850 | 0.05482 | 0.08123 | 0.23670 | 0.31652 |
| alt | thr12 | NBA627_LUCK | 41 | 0.85940 | 0.95120 | 0.77300 | 0.05482 | 0.08007 | 0.23670 | 0.31422 |
| alt | thr12 | NBA627_CRE | 41 | 0.85940 | 0.95120 | 0.77210 | 0.05482 | 0.08042 | 0.23670 | 0.31394 |
| alt | thr12 | NBA687_CRE | 41 | 0.85940 | 0.95120 | 0.77160 | 0.05482 | 0.08515 | 0.23670 | 0.32090 |
- F3 score pass (must beat BOTH Kalshi mid and B1_LIVE_MARKET with BH q<=0.05)=False; Kalshi-mid any pass=False.

## F3 taker ROI arms (real asks, exact ceil fees, spread<=0.05)
| arm | n | events | dates | avg_ask | hit | ROI | ROI CI gid | q_bh |
|---|---|---|---|---|---|---|---|---|
| MAIN_THR0 | 67 | 67 | 14 | 0.52240 | 0.50750 | -0.06439 | [-0.22181, 0.08707] | 1.00000 |
| MAIN_THR8 | 15 | 15 | 8 | 0.53800 | 0.66670 | 0.19474 | [-0.10834, 0.50303] | 0.23365 |
| ALT_THR0 | 266 | 83 | 14 | 0.86550 | 0.82330 | -0.06178 | [-0.12346, -0.00391] | 1.00000 |
| ALT_THR8 | 79 | 24 | 9 | 0.86590 | 0.91140 | 0.03821 | [-0.05579, 0.11207] | 0.40854 |
| ALT_THR12 | 41 | 12 | 6 | 0.86540 | 0.95120 | 0.08363 | [0.01883, 0.12836] | 0.03154 |
| EDGE_NBA627_PACEFOUL_main_over_50_65_thr0 | 22 | 22 | 12 | 0.52230 | 0.50000 | -0.07795 | [-0.36953, 0.18176] | 1.00000 |
| EDGE_NBA627_PACEFOUL_alt_over_80_92_thr0 | 14 | 7 | 5 | 0.84430 | 0.85710 | -0.00083 | [-0.24763, 0.16642] | 0.84101 |
| EDGE_NBA627_CRE_main_over_50_65_thr0 | 22 | 22 | 12 | 0.52230 | 0.50000 | -0.07795 | [-0.36692, 0.17698] | 1.00000 |
| EDGE_NBA627_CRE_alt_over_80_92_thr0 | 14 | 7 | 5 | 0.84430 | 0.85710 | -0.00083 | [-0.23796, 0.1696] | 0.84830 |
| REG_pw_hi_main_over_50_65_thr0 | 34 | 34 | 11 | 0.52530 | 0.58820 | 0.07875 | [-0.14078, 0.2982] | 0.52798 |
| REG_pw_hi_main_over_50_65_thr8 | 12 | 12 | 8 | 0.54170 | 0.66670 | 0.18694 | [-0.18488, 0.50538] | 0.33384 |
| REG_pw_lo_main_over_50_65_thr0 | 33 | 33 | 11 | 0.51940 | 0.42420 | -0.21348 | [-0.43796, 0.01107] | 1.00000 |
| REG_luck3_hi_main_over_50_65_thr0 | 31 | 31 | 9 | 0.52000 | 0.41940 | -0.22342 | [-0.43497, 0.01373] | 1.00000 |
| REG_luck3_hi_main_over_50_65_thr8 | 11 | 11 | 6 | 0.53360 | 0.54550 | -0.01478 | [-0.4235, 0.34385] | 0.92563 |
| REG_luck3_lo_main_over_50_65_thr0 | 36 | 36 | 12 | 0.52440 | 0.58330 | 0.07143 | [-0.13281, 0.27283] | 0.54820 |
| REG_pw_hi_alt_over_80_92_thr0 | 168 | 50 | 12 | 0.86610 | 0.86900 | -0.01044 | [-0.08222, 0.05297] | 0.94408 |
| REG_pw_hi_alt_over_80_92_thr8 | 62 | 19 | 9 | 0.86630 | 0.95160 | 0.08376 | [0.03439, 0.12246] | 0.00852 |
| REG_pw_lo_alt_over_80_92_thr0 | 98 | 33 | 11 | 0.86440 | 0.74490 | -0.14998 | [-0.26469, -0.03776] | 1.00000 |
| REG_pw_lo_alt_over_80_92_thr8 | 17 | 5 | 5 | 0.86470 | 0.76470 | -0.12810 | [-0.47216, 0.14033] | 1.00000 |
| REG_luck3_hi_alt_over_80_92_thr0 | 126 | 39 | 10 | 0.86620 | 0.80950 | -0.07826 | [-0.1724, 0.00703] | 1.00000 |
| REG_luck3_hi_alt_over_80_92_thr8 | 56 | 17 | 7 | 0.86700 | 0.87500 | -0.00447 | [-0.13034, 0.09053] | 0.86559 |
| REG_luck3_lo_alt_over_80_92_thr0 | 140 | 44 | 14 | 0.86490 | 0.83570 | -0.04692 | [-0.13778, 0.03097] | 1.00000 |
| REG_luck3_lo_alt_over_80_92_thr8 | 23 | 7 | 6 | 0.86350 | 1.00000 | 0.14257 | [0.1378, 0.14723] | 0.00262 |
| AUDIT_pw_pre_bonus_hi | 60 | 18 | 8 | 0.86600 | 0.95000 | 0.08221 | [0.03354, 0.12213] | 0.00466 |
| AUDIT_pw_pace_hi | 48 | 14 | 8 | 0.86540 | 0.95830 | 0.09238 | [0.04255, 0.13074] | 0.00262 |
| AUDIT_pw_pace_lo | 12 | 4 | 3 | 0.86830 | 0.91670 | 0.04167 | [-0.23821, 0.141] | 0.70621 |
| AUDIT_pw_spread_le2 | 57 | 18 | 8 | 0.86530 | 0.94740 | 0.08000 | [0.02721, 0.12105] | 0.01550 |
| AUDIT_pw_q3bonus | 57 | 17 | 8 | 0.86580 | 0.94740 | 0.07935 | [0.03013, 0.12146] | 0.01223 |
| AUDIT_pw_pbp_bonus | 36 | 11 | 8 | 0.86560 | 0.94440 | 0.07663 | [0.01522, 0.12734] | 0.03691 |
| AUDIT_pw_minus_luck | 39 | 12 | 7 | 0.86790 | 0.92310 | 0.04926 | [-0.02877, 0.11017] | 0.23553 |
| AUDIT_pw_3p_hi | 45 | 13 | 7 | 0.86400 | 0.95560 | 0.09054 | [0.0354, 0.13213] | 0.01223 |
| AUDIT_pw_3p_lo | 17 | 6 | 6 | 0.87240 | 0.94120 | 0.06596 | [-0.03182, 0.13559] | 0.22001 |
| AUDIT_pw_band78_94 | 80 | 19 | 9 | 0.86060 | 0.93750 | 0.07342 | [0.0081, 0.12441] | 0.05058 |
| AUDIT_luck_pre_bonus_hi | 23 | 7 | 6 | 0.86350 | 1.00000 | 0.14257 | [0.13783, 0.14708] | 0.00262 |
| AUDIT_luck_pace_hi | 16 | 5 | 4 | 0.86380 | 1.00000 | 0.14204 | [0.1355, 0.14824] | 0.00262 |
| AUDIT_luck_pace_lo | 7 | 2 | 2 | 0.86290 | 1.00000 | 0.14379 | [0.14286, 0.14504] | - |
| AUDIT_luck_spread_le2 | 20 | 6 | 5 | 0.86250 | 1.00000 | 0.14351 | [0.13818, 0.14845] | 0.00262 |
| AUDIT_luck_q3bonus | 20 | 6 | 5 | 0.86250 | 1.00000 | 0.14351 | [0.13828, 0.14853] | 0.00262 |
| AUDIT_luck_pbp_bonus | 23 | 7 | 6 | 0.86350 | 1.00000 | 0.14257 | [0.13787, 0.14703] | 0.00262 |
| AUDIT_luck_band78_94 | 30 | 7 | 6 | 0.85930 | 1.00000 | 0.14679 | [0.14239, 0.1518] | 0.00262 |
- F3 taker ROI pass=True; passing arms=[{'arm': 'ALT_THR12', 'n': 41, 'roi': 0.08363, 'ci': [0.01883, 0.12836], 'q_bh': 0.031536}, {'arm': 'REG_pw_hi_alt_over_80_92_thr8', 'n': 62, 'roi': 0.08376, 'ci': [0.03439, 0.12246], 'q_bh': 0.008516}, {'arm': 'REG_luck3_lo_alt_over_80_92_thr8', 'n': 23, 'roi': 0.14257, 'ci': [0.1378, 0.14723], 'q_bh': 0.002624}, {'arm': 'AUDIT_pw_pre_bonus_hi', 'n': 60, 'roi': 0.08221, 'ci': [0.03354, 0.12213], 'q_bh': 0.004657}, {'arm': 'AUDIT_pw_pace_hi', 'n': 48, 'roi': 0.09238, 'ci': [0.04255, 0.13074], 'q_bh': 0.002624}, {'arm': 'AUDIT_pw_spread_le2', 'n': 57, 'roi': 0.08, 'ci': [0.02721, 0.12105], 'q_bh': 0.015502}, {'arm': 'AUDIT_pw_q3bonus', 'n': 57, 'roi': 0.07935, 'ci': [0.03013, 0.12146], 'q_bh': 0.012228}, {'arm': 'AUDIT_pw_pbp_bonus', 'n': 36, 'roi': 0.07663, 'ci': [0.01522, 0.12734], 'q_bh': 0.036909}, {'arm': 'AUDIT_pw_3p_hi', 'n': 45, 'roi': 0.09054, 'ci': [0.0354, 0.13213], 'q_bh': 0.012228}, {'arm': 'AUDIT_luck_pre_bonus_hi', 'n': 23, 'roi': 0.14257, 'ci': [0.13783, 0.14708], 'q_bh': 0.002624}, {'arm': 'AUDIT_luck_pace_hi', 'n': 16, 'roi': 0.14204, 'ci': [0.1355, 0.14824], 'q_bh': 0.002624}, {'arm': 'AUDIT_luck_spread_le2', 'n': 20, 'roi': 0.14351, 'ci': [0.13818, 0.14845], 'q_bh': 0.002624}, {'arm': 'AUDIT_luck_q3bonus', 'n': 20, 'roi': 0.14351, 'ci': [0.13828, 0.14853], 'q_bh': 0.002624}, {'arm': 'AUDIT_luck_pbp_bonus', 'n': 23, 'roi': 0.14257, 'ci': [0.13787, 0.14703], 'q_bh': 0.002624}, {'arm': 'AUDIT_luck_band78_94', 'n': 30, 'roi': 0.14679, 'ci': [0.14239, 0.1518], 'q_bh': 0.002624}].

## Maker simulation (diagnostic only) and frozen/blind evaluation
- Maker simulation: shadow rows=9989, ET dates=10 (gate eligible=False), has KXNBATOTAL=False; maker_pass=False. E[y|ask_crosses_bid_pretip] and fill-conditional adverse selection per cell:
  - ALL bid: n=9989, n_fill=1260, fill_rate=0.12614, y_all=0.50566, y_fill=0.52698, adverse_vs_all=0.02133, roi_fill_ceil=-0.00974.
  - ALL bid1c: n=9989, n_fill=2508, fill_rate=0.25108, y_all=0.50566, y_fill=0.51037, adverse_vs_all=0.00471, roi_fill_ceil=-0.01782.
  - NBA_ALL bid: n=5536, n_fill=677, fill_rate=0.12229, y_all=0.50036, y_fill=0.53619, adverse_vs_all=0.03583, roi_fill_ceil=-0.03614.
  - NBA_ALL bid1c: n=5536, n_fill=1476, fill_rate=0.26662, y_all=0.50036, y_fill=0.51558, adverse_vs_all=0.01522, roi_fill_ceil=-0.02921.
  - NBA_TOTAL: empty_or_too_small (n=0).
  - NBA_TOTAL_YES_80_92: empty_or_too_small (n=0).
- frozen_evaluator: status=ok, variant=F3_REG_pw_hi_alt_over_80_92_thr8_NBA627_PACEFOUL, preds_rows=62, metrics={"n": 62, "hit_rate": 0.951613, "brier": 0.079896, "log_loss": 0.313285, "brier_model": 0.079896, "brier_market": 0.052582, "brier_skill_vs_market": -0.519454, "ece_10bin": 0.175838, "roi_pre_fee": 0.098492, "roi_post_fee": 0.083762, "roi_one_contract_post_fee": 0.083762, "p_value_roi_post_fee_le0": 0.013493}.
- blind_recompute: result=REPRO_OK_NO_EDGE, exit=0.

## Gates, multiplicity, and final verdict
- Formal tests=950, BH q<=0.05=289, Holm q<=0.05=0.
- EDGE=False, DEPLOYABLE_FIX=False, verdict=NO EDGE.
- Gate note: EDGE requires F1+F2 beating BOTH B1_close and Kalshi mid AND positive F3 taker/maker ROI (BH q<=0.05); DEPLOYABLE FIX requires F1+F2 both-baseline beat AND F3 Brier/log-loss or AS reduction (BH q<=0.05).
- Historical note: F1/F2 use Q1 early-continuation proxy because full 1H PBP is unavailable for 2023-24/2024-25; historical Kalshi mid totals are unavailable locally, so the mandatory BOTH-baselines (B1_close AND Kalshi mid) historical gate cannot be certified.
- Verification: `verify_study_evidence` PASS (exit 0, no failures; recorded in JSON `verify_study_evidence`); temp prediction dumps deleted; artifacts: `fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.py`, `fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.json`, `fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.md`.
