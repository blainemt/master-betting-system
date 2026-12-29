# FBQ-572: NFL Cold/Wind 4th-Down Go-Rate Spike -> Red-Zone TD-vs-FG Shift, Goal-Line RB/QB ATTD & Kicker FG-Under Mispricing

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring, zero SQLite opened)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'M_OFFSET': False, 'M_WX': False, 'M_WX_RZ': False, 'M_T2735U': False, 'M_LGBM': False}; hist significant cells=0/312 |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 ATTD/kicker (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; Kalshi NFL series=['KXNFLSPREAD', 'KXNFLTOTAL', 'KXNFLGAME']; ATTD/kicker series present=[]; NFL totals 12 ET dates/39 games; 0 NFL results rows |
| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched F3 NFL tickers=0 |
| **Final verdict** | **NO EDGE** | formal cells=478, BH q<=0.05=0, Holm q<=0.05=0 |

## Coverage & Guardrails

- Historical real-vig panel: 40,220 rows (seasons {2023: 12211, 2024: 13425, 2025: 14584}); 35-70c band 37,257 rows across 561 games and 145 ET dates.
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; gid overlap 0 / 0; zero translated_main_fair rows; historical ask = real-vig `1/over_decimal`, `B1_market_close` = real-vig consensus_main `market_p`.
- PBP 2023-2026: 180,121 plays, 1040 games; nfl_games REG 1999-2026 for scoring-composition diagnostics.
- Nov 28-29 excluded in F3; ET slate_date from UTC->America/New_York; exact ceil taker fee `ceil(0.07*C*P*(1-P)*100)/100`; DNP/unplayed excluded in F3 outcomes.
- Direct ATTD / kicker FG markets do not exist in allowed inputs (history: reception/rush yards & receptions only; Kalshi NFL: spread/total/moneyline only). Mechanism tests proceed from PBP; F1/F2 benchmark the available real-vig player-prop panel.

## Mechanism Diagnostics

- FG kicking-range shrinkage (fold-train logistic on outdoor PBP 2023-2025, n=2135 attempts, made rate=0.849): 22F+10mph: 1.96 yd; 22F+15mph: 2.98 yd; 12F+15mph: 3.92 yd.

| PBP 2023-2026 game-team outcome | Cold+wind mean | Warm/calm mean | Diff | 95% CI (game) | p(<=0) |
|---|---:|---:|---:|---|---:|
| 4th_down_go_opp_territory | 0.4406 | 0.2792 | 0.1614 | [0.0593, 0.2781] | 0.0035 |
| 4th_down_go_20_45_ydline | 0.4167 | 0.3107 | 0.1059 | [-0.0597, 0.3351] | 0.1045 |
| 4th_down_go_short_yardage | 0.8889 | 0.6328 | 0.2561 | [0.0951, 0.3771] | 0.0035 |
| red_zone_td_rate | 0.6578 | 0.5628 | 0.0950 | [-0.0709, 0.2445] | 0.1106 |
| red_zone_fg_rate | 0.2267 | 0.3002 | -0.0735 | [-0.2313, 0.1273] | 0.8269 |
| red_zone_pass_rate | 0.4384 | 0.5183 | -0.0799 | [-0.1992, 0.0345] | 0.9305 |
| goalline_rush_share | 0.5574 | 0.5503 | 0.0071 | [-0.1866, 0.2345] | 0.4582 |
| goalline_rb_rush_share | 0.7197 | 0.6681 | 0.0516 | [-0.1113, 0.2382] | 0.2664 |
| goalline_qb_rush_share | 0.0758 | 0.1279 | -0.0521 | [-0.1346, 0.0873] | 0.8107 |
| goalline_rush_td_share | 0.4848 | 0.4649 | 0.0200 | [-0.3044, 0.3503] | 0.4452 |
| goalline_pass_rate | 0.4426 | 0.4497 | -0.0071 | [-0.2345, 0.1866] | 0.5423 |
| pass_attempt_rate | 0.5232 | 0.5732 | -0.0500 | [-0.0898, -0.0084] | 0.9890 |
| pass_vs_rush_attempt_ratio | 1.2090 | 1.4981 | -0.2891 | [-0.4916, -0.0792] | 0.9955 |
| fg_attempts_per_drive | 0.1020 | 0.1628 | -0.0607 | [-0.1111, -0.0110] | 0.9885 |
| long_fg_attempts_per_drive | 0.0487 | 0.0793 | -0.0306 | [-0.0792, 0.0089] | 0.9315 |
| kicking_points_share | 0.1569 | 0.2726 | -0.1158 | [-0.2033, -0.0243] | 0.9940 |
| td_drives_per_drive | 0.2627 | 0.2269 | 0.0358 | [-0.0293, 0.1221] | 0.1929 |
| deep_pass_rate | 0.1595 | 0.1699 | -0.0103 | [-0.0641, 0.0649] | 0.6527 |
| turnover_rate | 0.0176 | 0.0193 | -0.0017 | [-0.0092, 0.0059] | 0.6802 |

- Cold-only and wind-only regime blocks (4th-down, RZ TD/FG, goal-line, FG attempts, kicking share):

| Regime | Metric | n | Regime mean | Other mean | Diff | 95% CI |
|---|---|---:|---:|---:|---:|---|
| cold_lt32_outdoor | 4th_down_go_20_45_ydline | 1823 | 0.3783 | 0.3097 | 0.0687 | [-0.0248, 0.1763] |
| cold_lt32_outdoor | red_zone_td_rate | 2034 | 0.5708 | 0.5633 | 0.0076 | [-0.0846, 0.0910] |
| cold_lt32_outdoor | red_zone_fg_rate | 2034 | 0.2580 | 0.3007 | -0.0427 | [-0.1196, 0.0377] |
| cold_lt32_outdoor | goalline_rb_rush_share | 1672 | 0.7093 | 0.6674 | 0.0419 | [-0.0890, 0.1672] |
| cold_lt32_outdoor | goalline_qb_rush_share | 1672 | 0.0185 | 0.1305 | -0.1120 | [-0.1372, -0.0764] |
| cold_lt32_outdoor | pass_vs_rush_attempt_ratio | 2080 | 1.3689 | 1.4994 | -0.1305 | [-0.2748, 0.0313] |
| cold_lt32_outdoor | fg_attempts_per_drive | 2080 | 0.1241 | 0.1633 | -0.0393 | [-0.0659, -0.0116] |
| cold_lt32_outdoor | long_fg_attempts_per_drive | 1845 | 0.0591 | 0.0796 | -0.0205 | [-0.0386, -0.0026] |
| cold_lt32_outdoor | kicking_points_share | 2080 | 0.2043 | 0.2736 | -0.0694 | [-0.1197, -0.0114] |
| wind_ge12_outdoor | 4th_down_go_20_45_ydline | 1823 | 0.3505 | 0.3071 | 0.0434 | [-0.0118, 0.1013] |
| wind_ge12_outdoor | red_zone_td_rate | 2034 | 0.5452 | 0.5655 | -0.0203 | [-0.0639, 0.0273] |
| wind_ge12_outdoor | red_zone_fg_rate | 2034 | 0.3100 | 0.2985 | 0.0116 | [-0.0323, 0.0554] |
| wind_ge12_outdoor | goalline_rb_rush_share | 1672 | 0.6882 | 0.6663 | 0.0219 | [-0.0425, 0.0864] |
| wind_ge12_outdoor | goalline_qb_rush_share | 1672 | 0.1345 | 0.1268 | 0.0077 | [-0.0350, 0.0530] |
| wind_ge12_outdoor | pass_vs_rush_attempt_ratio | 2080 | 1.4216 | 1.5045 | -0.0828 | [-0.1558, -0.0013] |
| wind_ge12_outdoor | fg_attempts_per_drive | 2080 | 0.1459 | 0.1642 | -0.0183 | [-0.0349, -0.0012] |
| wind_ge12_outdoor | long_fg_attempts_per_drive | 1845 | 0.0645 | 0.0808 | -0.0163 | [-0.0290, -0.0042] |
| wind_ge12_outdoor | kicking_points_share | 2080 | 0.2587 | 0.2733 | -0.0145 | [-0.0490, 0.0204] |
| cold_and_wind | 4th_down_go_20_45_ydline | 1823 | 0.4167 | 0.3107 | 0.1059 | [-0.0593, 0.3450] |
| cold_and_wind | red_zone_td_rate | 2034 | 0.6578 | 0.5628 | 0.0950 | [-0.0755, 0.2404] |
| cold_and_wind | red_zone_fg_rate | 2034 | 0.2267 | 0.3002 | -0.0735 | [-0.2245, 0.1204] |
| cold_and_wind | goalline_rb_rush_share | 1672 | 0.7197 | 0.6681 | 0.0516 | [-0.1123, 0.2414] |
| cold_and_wind | goalline_qb_rush_share | 1672 | 0.0758 | 0.1279 | -0.0521 | [-0.1335, 0.0872] |
| cold_and_wind | pass_vs_rush_attempt_ratio | 2080 | 1.2090 | 1.4981 | -0.2891 | [-0.4886, -0.0797] |
| cold_and_wind | fg_attempts_per_drive | 2080 | 0.1020 | 0.1628 | -0.0607 | [-0.1083, -0.0062] |
| cold_and_wind | long_fg_attempts_per_drive | 1845 | 0.0487 | 0.0793 | -0.0306 | [-0.0791, 0.0089] |
| cold_and_wind | kicking_points_share | 2080 | 0.1569 | 0.2726 | -0.1158 | [-0.1998, -0.0138] |

- Coach-aggression interaction blocks (high vs low coach prior):

| Contrast | n | High mean | Low mean | Diff | 95% CI | p(<=0) |
|---|---:|---:|---:|---:|---|---:|
| go4_mid|coldwind_highGoCoach_vs_low | 1823 | 0.2833 | 0.3117 | -0.0284 | [-0.2703, 0.2220] | 0.6291 |
| go4_mid|all_highGoCoach_vs_low | 1823 | 0.3195 | 0.3036 | 0.0159 | [-0.0169, 0.0476] | 0.1744 |
| rz_td|coldwind_highGoCoach_vs_low | 2034 | 0.6019 | 0.5633 | 0.0385 | [-0.2284, 0.2623] | 0.3820 |
| rz_pass|coldwind_highRZPassCoach_vs_low | 2042 | 0.4752 | 0.5179 | -0.0426 | [-0.1254, 0.0634] | 0.8379 |
| rz_td|coldwind_highRZPassCoach_vs_low | 2034 | 0.6944 | 0.5631 | 0.1314 | [-0.1130, 0.4366] | 0.1165 |
| gl_rb|coldwind_highRZPassCoach_vs_low | 1672 | 0.5500 | 0.6688 | -0.1188 | [-0.6479, 0.3301] | 0.7241 |
| fg_att_pd|coldwind_highGoCoach_vs_low | 2080 | 0.1296 | 0.1624 | -0.0328 | [-0.1081, 0.0161] | 0.9030 |

- Mechanism logits (standardized coefficients):
  - go4_mid_play_logit: n=3976, base_rate=0.309; cold_sev=0.180, wind10=0.261, cold_x_wind=0.008, coach_go_prior=0.131, cold_x_coach_go=-0.120, wind_x_coach_go=-0.171, ydstogo=-1.829, yardline_100=0.453
  - rz_td_drive_logit: n=6648, base_rate=0.571; cold_sev=0.171, wind10=0.087, cold_x_wind=0.071, coach_rz_pass=-0.047, cold_x_coach_rz_pass=-0.226, wind_x_coach_rz_pass=-0.130

- nfl_games 2018-2025 scoring composition (actual total minus closing total_line):
  - coldwind: n=20, mean_resid=2.25, var_resid=112.1 (base var=173.0, base resid=0.55).
  - cold_lt32_outdoor: n=63, mean_resid=-0.47, var_resid=127.6 (base var=173.8, base resid=0.60).
  - wind_ge12_outdoor: n=311, mean_resid=-1.51, var_resid=154.0 (base var=174.8, base resid=0.92).

## F1 / F2 Out-of-Sample vs `B1_market_close` (all real-vig rows; 35-70c ROI band)

- `delta = B1 - model`; positive is better. M_OFFSET: market logit recalibration only; M_WX: + base priors + freezing/wind/kicking-shrink; M_WX_RZ: + PBP RZ TD-vs-FG/goal-line/coach priors; M_T2735U: + creative interactions/composites; M_LGBM: nonlinear anchored on M_T2735U.

| Fold | Target | Variant | n | dBrier | dBrier CI(gid) | dBrier CI(date) | q_BH(Brier,gid) | dLogLoss(gid) |
|---|---|---|---:|---:|---|---|---:|---:|
| F1 | player_reception_yds_main | M_OFFSET | 2318 | -0.00046 | [-0.00134, 0.00040] | [-0.00148, 0.00057] | 1.000 | -0.00092 |
| F1 | player_reception_yds_main | M_WX | 2318 | -0.00164 | [-0.00451, 0.00111] | [-0.00451, 0.00140] | 1.000 | -0.00340 |
| F1 | player_reception_yds_main | M_WX_RZ | 2318 | -0.00120 | [-0.00426, 0.00192] | [-0.00462, 0.00222] | 1.000 | -0.00264 |
| F1 | player_reception_yds_main | M_T2735U | 2318 | -0.00103 | [-0.00443, 0.00187] | [-0.00442, 0.00260] | 1.000 | -0.00230 |
| F1 | player_reception_yds_main | M_LGBM | 2318 | -0.01696 | [-0.02217, -0.01153] | [-0.02249, -0.01116] | 1.000 | -0.03530 |
| F1 | player_reception_yds_alt | M_OFFSET | 4417 | -0.00045 | [-0.00135, 0.00045] | [-0.00114, 0.00019] | 1.000 | -0.00088 |
| F1 | player_reception_yds_alt | M_WX | 4417 | -0.00249 | [-0.00558, 0.00034] | [-0.00509, 0.00024] | 1.000 | -0.00499 |
| F1 | player_reception_yds_alt | M_WX_RZ | 4417 | -0.00299 | [-0.00687, 0.00070] | [-0.00611, 0.00036] | 1.000 | -0.00614 |
| F1 | player_reception_yds_alt | M_T2735U | 4417 | -0.00271 | [-0.00643, 0.00103] | [-0.00608, 0.00094] | 1.000 | -0.00566 |
| F1 | player_reception_yds_alt | M_LGBM | 4417 | -0.01406 | [-0.01993, -0.00860] | [-0.02059, -0.00805] | 1.000 | -0.02928 |
| F1 | player_receptions_main | M_OFFSET | 2151 | -0.00128 | [-0.00219, -0.00038] | [-0.00226, -0.00035] | 1.000 | -0.00264 |
| F1 | player_receptions_main | M_WX | 2151 | -0.00392 | [-0.00674, -0.00112] | [-0.00698, -0.00102] | 1.000 | -0.00820 |
| F1 | player_receptions_main | M_WX_RZ | 2151 | -0.00584 | [-0.00931, -0.00233] | [-0.01046, -0.00159] | 1.000 | -0.01243 |
| F1 | player_receptions_main | M_T2735U | 2151 | -0.00586 | [-0.00937, -0.00226] | [-0.01047, -0.00173] | 1.000 | -0.01247 |
| F1 | player_receptions_main | M_LGBM | 2151 | -0.01895 | [-0.02392, -0.01391] | [-0.02511, -0.01310] | 1.000 | -0.03982 |
| F1 | player_receptions_alt | M_OFFSET | 1279 | -0.00194 | [-0.00462, 0.00084] | [-0.00528, 0.00129] | 1.000 | -0.00397 |
| F1 | player_receptions_alt | M_WX | 1279 | -0.00726 | [-0.01249, -0.00129] | [-0.01401, -0.00087] | 1.000 | -0.01514 |
| F1 | player_receptions_alt | M_WX_RZ | 1279 | -0.00929 | [-0.01667, -0.00215] | [-0.01927, 0.00068] | 1.000 | -0.02038 |
| F1 | player_receptions_alt | M_T2735U | 1279 | -0.01093 | [-0.01815, -0.00344] | [-0.02066, -0.00040] | 1.000 | -0.02426 |
| F1 | player_receptions_alt | M_LGBM | 1279 | -0.00993 | [-0.01587, -0.00361] | [-0.01593, -0.00405] | 1.000 | -0.02122 |
| F1 | player_rush_yds_main | M_OFFSET | 1119 | -0.00171 | [-0.00382, 0.00010] | [-0.00459, 0.00065] | 1.000 | -0.00491 |
| F1 | player_rush_yds_main | M_WX | 1119 | -0.00698 | [-0.01096, -0.00281] | [-0.01141, -0.00285] | 1.000 | -0.01558 |
| F1 | player_rush_yds_main | M_WX_RZ | 1119 | -0.00489 | [-0.00988, 0.00007] | [-0.00967, 0.00014] | 1.000 | -0.01142 |
| F1 | player_rush_yds_main | M_T2735U | 1119 | -0.00496 | [-0.01021, 0.00002] | [-0.00964, -0.00017] | 1.000 | -0.01156 |
| F1 | player_rush_yds_main | M_LGBM | 1119 | -0.01991 | [-0.02651, -0.01371] | [-0.02681, -0.01396] | 1.000 | -0.04161 |
| F1 | player_rush_yds_alt | M_OFFSET | 2141 | -0.00062 | [-0.00244, 0.00110] | [-0.00252, 0.00134] | 1.000 | -0.00134 |
| F1 | player_rush_yds_alt | M_WX | 2141 | -0.01054 | [-0.01700, -0.00436] | [-0.01702, -0.00410] | 1.000 | -0.02251 |
| F1 | player_rush_yds_alt | M_WX_RZ | 2141 | -0.00738 | [-0.01512, -0.00022] | [-0.01475, -0.00108] | 1.000 | -0.01616 |
| F1 | player_rush_yds_alt | M_T2735U | 2141 | -0.00823 | [-0.01591, -0.00078] | [-0.01596, -0.00158] | 1.000 | -0.01820 |
| F1 | player_rush_yds_alt | M_LGBM | 2141 | -0.01293 | [-0.01992, -0.00590] | [-0.02048, -0.00590] | 1.000 | -0.02687 |
| F2 | player_reception_yds_main | M_OFFSET | 2437 | -0.00029 | [-0.00070, 0.00011] | [-0.00067, 0.00008] | 1.000 | -0.00061 |
| F2 | player_reception_yds_main | M_WX | 2437 | 0.00084 | [-0.00123, 0.00278] | [-0.00134, 0.00287] | 1.000 | 0.00163 |
| F2 | player_reception_yds_main | M_WX_RZ | 2437 | -0.00074 | [-0.00370, 0.00218] | [-0.00339, 0.00185] | 1.000 | -0.00176 |
| F2 | player_reception_yds_main | M_T2735U | 2437 | -0.00070 | [-0.00355, 0.00247] | [-0.00361, 0.00178] | 1.000 | -0.00165 |
| F2 | player_reception_yds_main | M_LGBM | 2437 | -0.01902 | [-0.02395, -0.01385] | [-0.02457, -0.01344] | 1.000 | -0.03921 |
| F2 | player_reception_yds_alt | M_OFFSET | 5387 | -0.00042 | [-0.00068, -0.00018] | [-0.00066, -0.00017] | 1.000 | -0.00086 |
| F2 | player_reception_yds_alt | M_WX | 5387 | -0.00125 | [-0.00419, 0.00154] | [-0.00474, 0.00212] | 1.000 | -0.00285 |
| F2 | player_reception_yds_alt | M_WX_RZ | 5387 | -0.00238 | [-0.00599, 0.00129] | [-0.00633, 0.00140] | 1.000 | -0.00530 |
| F2 | player_reception_yds_alt | M_T2735U | 5387 | -0.00145 | [-0.00494, 0.00192] | [-0.00508, 0.00223] | 1.000 | -0.00336 |
| F2 | player_reception_yds_alt | M_LGBM | 5387 | -0.02166 | [-0.02716, -0.01624] | [-0.02744, -0.01675] | 1.000 | -0.04472 |
| F2 | player_receptions_main | M_OFFSET | 2366 | -0.00016 | [-0.00028, -0.00005] | [-0.00026, -0.00005] | 1.000 | -0.00032 |
| F2 | player_receptions_main | M_WX | 2366 | -0.00038 | [-0.00252, 0.00173] | [-0.00239, 0.00156] | 1.000 | -0.00087 |
| F2 | player_receptions_main | M_WX_RZ | 2366 | -0.00126 | [-0.00402, 0.00138] | [-0.00377, 0.00126] | 1.000 | -0.00268 |
| F2 | player_receptions_main | M_T2735U | 2366 | -0.00246 | [-0.00543, 0.00037] | [-0.00543, 0.00048] | 1.000 | -0.00528 |
| F2 | player_receptions_main | M_LGBM | 2366 | -0.01982 | [-0.02495, -0.01465] | [-0.02441, -0.01429] | 1.000 | -0.04122 |
| F2 | player_receptions_alt | M_OFFSET | 610 | -0.00043 | [-0.00176, 0.00089] | [-0.00185, 0.00083] | 1.000 | -0.00104 |
| F2 | player_receptions_alt | M_WX | 610 | -0.00653 | [-0.01256, -0.00046] | [-0.01210, -0.00050] | 1.000 | -0.01376 |
| F2 | player_receptions_alt | M_WX_RZ | 610 | -0.00986 | [-0.01766, -0.00219] | [-0.01600, -0.00398] | 1.000 | -0.02231 |
| F2 | player_receptions_alt | M_T2735U | 610 | -0.01056 | [-0.01896, -0.00287] | [-0.01820, -0.00430] | 1.000 | -0.02410 |
| F2 | player_receptions_alt | M_LGBM | 610 | -0.01832 | [-0.02681, -0.00997] | [-0.02626, -0.01103] | 1.000 | -0.03853 |
| F2 | player_rush_yds_main | M_OFFSET | 1177 | 0.00032 | [-0.00126, 0.00182] | [-0.00128, 0.00187] | 1.000 | 0.00071 |
| F2 | player_rush_yds_main | M_WX | 1177 | -0.00288 | [-0.00619, 0.00058] | [-0.00671, 0.00084] | 1.000 | -0.00609 |
| F2 | player_rush_yds_main | M_WX_RZ | 1177 | -0.00383 | [-0.00930, 0.00161] | [-0.00922, 0.00141] | 1.000 | -0.00844 |
| F2 | player_rush_yds_main | M_T2735U | 1177 | -0.00444 | [-0.01020, 0.00139] | [-0.00974, 0.00075] | 1.000 | -0.01048 |
| F2 | player_rush_yds_main | M_LGBM | 1177 | -0.01851 | [-0.02499, -0.01215] | [-0.02485, -0.01213] | 1.000 | -0.03807 |
| F2 | player_rush_yds_alt | M_OFFSET | 2607 | 0.00018 | [-0.00093, 0.00134] | [-0.00125, 0.00145] | 1.000 | 0.00036 |
| F2 | player_rush_yds_alt | M_WX | 2607 | -0.00177 | [-0.00640, 0.00290] | [-0.00653, 0.00252] | 1.000 | -0.00382 |
| F2 | player_rush_yds_alt | M_WX_RZ | 2607 | -0.00172 | [-0.00815, 0.00490] | [-0.00959, 0.00559] | 1.000 | -0.00380 |
| F2 | player_rush_yds_alt | M_T2735U | 2607 | -0.00132 | [-0.00827, 0.00600] | [-0.00951, 0.00646] | 1.000 | -0.00291 |
| F2 | player_rush_yds_alt | M_LGBM | 2607 | -0.01822 | [-0.02617, -0.01046] | [-0.02740, -0.00928] | 1.000 | -0.03796 |

- Best Brier-delta cell: F2|player_reception_yds_main|M_WX|gid dBrier=0.00084 CI=[-0.00123, 0.00278] q_BH=1.0000.
- Best selection-ROI cell: F2|player_reception_yds_main|M_OFFSET|gid ROI=+57.38% CI=[+57.38%, +57.38%] q_BH=0.0597.

## F3 Dec-2026 Real Kalshi (Diagnostic; Gate Not Certifiable)

- Global quote_time_log: rows=2,960,924, tickers=65,478, ET dates=24; results.jsonl rows=30,799 (NFL rows=0).
- Global F3 coverage gate (15+ ET dates / 23k+ legs): **True**.
- NFL series in quote_time_log: ['KXNFLSPREAD', 'KXNFLTOTAL', 'KXNFLGAME']; ATTD/kicker series: NONE.
- NFL totals: 741 tickers / 39 games / 12 ET dates; settled 512 band rows / 34 games / 10 ET dates; settled weather games=3, freezing outdoor settled=0.
- F3 gate certifiable: **False**. Global quote_time_log/results Dec-2026 coverage passes 15+ ET dates & 23k+ rows, but the NFL F3 slice has game-level series only (KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME); KXNFLTD (ATTD) and kicker FG series do not exist in quote_time_log/results.jsonl (results.jsonl has 0 NFL rows), and NFL totals span 12 ET dates (<15), so the ATTD/kicker real-ask F3 gate cannot certify.
- Diagnostic totals model: n=512, dBrier=0.0025, dLogLoss=0.0051.
  - Arm F3_ALL_BAND_TAKER: n=512, dates=10, hit=0.510, ROI_post_fee=-5.50%, CI_gid=[-7.80%, -3.35%].
  - Arm F3_WX_EDGE_0.00: n=55, dates=8, hit=0.618, ROI_post_fee=+28.40%, CI_gid=[-25.33%, +68.75%].
  - Arm F3_WX_EDGE_0.02: n=12, dates=2, hit=0.833, ROI_post_fee=+73.31%, CI_gid=[+49.25%, +128.57%].

## Maker Simulation & Frozen Evaluator

- Maker sim: shadow_sim rows=9989, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0 -> no fill-conditional maker claim possible.
- frozen_evaluator: n=7087, brier_model=0.2529, roi_post_fee=-5.45%, fallback_all_band_rows=False.
- blind_recompute: result=PROMOTE_OK, blocks=[].

## Verdict

**NO EDGE** (EDGE=False, DEPLOYABLE FIX=False).
