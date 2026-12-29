# FBQ-591: Live In-Game NFL Halftime Deficit (>=10 pts) Trailing-Script Pass-Volume Surge -> 2H QB/WR Rec-Yds YES & Lead-RB Carry-Drop NO

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'M_PLATT': False, 'M_SCRIPT': False, 'M_CLEAN': False, 'M_SCRIPT_CORE': False, 'M_FULL': False, 'M_LGBM': False, 'M_CATBOOST': False}; hist significant cells=0/56 |
| Beats Kalshi mid OOS on F1/F2 | **False** | no Kalshi-mid NFL prop baseline exists in historical book panel or F3 |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; 0 NFL prop series in quote_time_log; 0 NFL results rows; 5 derived dates / 0 settled |
| Live halftime `B1_live_market` benchmark | **Not eligible** | 0 live NFL player-prop quotes locally; halftime-state diagnostic is non-tradeable |
| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched tickers=0 |
| **Final verdict** | **NO EDGE** | formal cells=132, BH q<=0.05=0, Holm q<=0.05=0 |

## Coverage & Guardrails

- Clean rows=44,763; real-vig book market panel rows=30,870 (rec yds=20,914, rush yds=9,956), seasons={2023: 9267, 2024: 9995, 2025: 11608}; 35-70c band rows all seasons=29,396 across 561 games and 145 ET dates (F1 test band=9,375, F2 test band=11,580).
- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: []).
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap (both folds 0). Band mean ask=0.5318, mean market_p=0.4991, mean vig=0.0327.
- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B=2000 cluster bootstrap by gid and ET game date; BH+Holm over all 132 formal cells; Nov 28-29 2026 excluded rows in model panels=0.
- PBP play-by-play available seasons=[2023, 2024, 2025, 2026] (1040 games, 2080 team-games with halftime state); weekly stats seasons=[2023, 2024, 2025, 2026] (23,049 skill rows). All team/opponent/player script priors use only earlier dates/games per key; weekly and PBP player features use shift(1) EWM/smoothed priors.
- SQLite read-only audit: `file:data/odds_hist.db?mode=ro`; NFL prop markets=[{'market': 'player_reception_yds', 'rows': 63984}, {'market': 'player_receptions', 'rows': 57351}, {'market': 'player_rush_yds', 'rows': 23357}]. Derived parquet/csv only for modeling.

## First-Stage Mechanism: Halftime Deficit >=10 -> 2H Pass Surge (PBP 2023-2026)

| Comparison | Metric | n A | n B | Mean A | Mean B | Diff (A-B) | CI gid | p<=0 gid | CI date | p<=0 date |
|---|---|---|---|---|---|---|---|---|---|---|
| trail10 vs other | pass_oe_2 | 398 | 1682 | -2.252 | -1.022 | -1.230 | [-2.226, -0.218] | 0.9900 | [-2.384, -0.090] | 0.9815 |
| trail10 vs other | poe_2h_f | 398 | 1682 | -2.252 | -1.022 | -1.230 | [-2.227, -0.220] | 0.9890 | [-2.412, -0.107] | 0.9840 |
| trail10 vs other | poe_2h_minus_1h | 398 | 1682 | -0.896 | 0.118 | -1.014 | [-2.218, 0.143] | 0.9550 | [-2.319, 0.338] | 0.9320 |
| trail10 vs other | pass_rate_2h | 398 | 1682 | 0.694 | 0.572 | 0.123 | [0.109, 0.136] | 0.0005 | [0.109, 0.137] | 0.0005 |
| trail10 vs other | pass_rate_2h_minus_1h | 398 | 1682 | 0.053 | -0.029 | 0.082 | [0.068, 0.096] | 0.0005 | [0.068, 0.099] | 0.0005 |
| trail10 vs other | rush_rate_2h | 398 | 1682 | 0.306 | 0.428 | -0.123 | [-0.136, -0.109] | 1.0000 | [-0.138, -0.109] | 1.0000 |
| lead10 vs other | pass_oe_2 | 398 | 1682 | -0.637 | -1.404 | 0.767 | [-0.266, 1.890] | 0.0715 | [-0.382, 1.841] | 0.0970 |
| lead10 vs other | poe_2h_f | 398 | 1682 | -0.637 | -1.404 | 0.767 | [-0.296, 1.787] | 0.0850 | [-0.352, 1.896] | 0.0855 |
| lead10 vs other | pass_rate_2h | 398 | 1682 | 0.469 | 0.625 | -0.155 | [-0.170, -0.141] | 1.0000 | [-0.169, -0.142] | 1.0000 |
| lead10 vs other | rush_rate_2h | 398 | 1682 | 0.531 | 0.375 | 0.155 | [0.142, 0.169] | 0.0005 | [0.142, 0.168] | 0.0005 |
| lead10 vs other | pass_rate_2h_minus_1h | 398 | 1682 | -0.113 | 0.010 | -0.123 | [-0.138, -0.106] | 1.0000 | [-0.138, -0.109] | 1.0000 |

| Season | Trail10 n | Other n | 2H pass_oe diff | CI gid | p<=0 | 2H pass_rate diff | CI gid | p<=0 |
|---|---|---|---|---|---|---|---|---|
| 2023 | 109 | 435 | -1.660 | [-3.560, 0.293] | 0.9455 | 0.1093 | [0.0831, 0.1347] | 0.0005 |
| 2024 | 102 | 442 | -0.850 | [-2.711, 1.083] | 0.8096 | 0.1311 | [0.1070, 0.1561] | 0.0005 |
| 2025 | 100 | 444 | -1.219 | [-3.221, 0.622] | 0.8921 | 0.1287 | [0.1052, 0.1533] | 0.0005 |
| 2026 | 87 | 361 | -1.123 | [-3.453, 1.236] | 0.8271 | 0.1224 | [0.0928, 0.1524] | 0.0005 |

- **Lead-RB carry drop:** lead RB identified at halftime (most 1H carries) across 2080 team-games. Trailing>=10 vs not: 2H carries diff=-2.063 (CI gid=[-2.418, -1.674], p<=0=1.0000) -- trailing teams abandon the lead RB. Leading>=10 vs not: 2H carries diff=1.044 (CI gid=[0.646, 1.455], p<=0=0.0005); lead-RB 2H carry share diff=-0.0140 (CI gid=[-0.0390, 0.0105]); team 2H rush-rate diff=0.1554 (CI gid=[0.1411, 0.1684]).
- **WR/TE live lift:** trailing>=10 vs not, 2H targets diff=0.652 (CI gid=[0.525, 0.782], p<=0=0.0005); 2H receiving yards diff=3.389 (CI gid=[2.244, 4.570]).
- **QB live lift:** trailing>=10 vs not, 2H pass attempts diff=3.445 (CI gid=[2.547, 4.325], p<=0=0.0005); 2H pass yards diff=13.213 (CI gid=[6.354, 20.442]).
- **Interpretation:** the raw 2H pass-rate surge (+12.3pp) matches the stated +12-18pp hypothesis; nflverse `pass_oe` is already situation-adjusted (its xpass model includes score differential/time), so the residual pass_oe is slightly negative (-1.23pp). The source of the pass-volume surge is therefore the score state itself, which motivates a live-only entry rather than an ex-ante pregame model.

## Causal Pregame Script Feature Coverage (nonnull rate by season)

| Feature | 2023 | 2024 | 2025 |
|---|---|---|---|
| tf_team_trail10_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_team_lead10_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_team_2h_pass_oe_prior | 1.00 | 1.00 | 1.00 |
| tf_team_2h_pass_oe_trail10_prior | 1.00 | 1.00 | 1.00 |
| tf_team_2h_pass_oe_lead10_prior | 1.00 | 1.00 | 1.00 |
| tf_team_2h_pass_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_team_2h_pass_rate_trail10_prior | 1.00 | 1.00 | 1.00 |
| tf_team_2h_pass_rate_lead10_prior | 1.00 | 1.00 | 1.00 |
| tf_team_2h_rush_rate_lead10_prior | 1.00 | 1.00 | 1.00 |
| tf_team_trail10_poe_surge_prior | 1.00 | 1.00 | 1.00 |
| tf_team_trail10_pass_rate_surge_prior | 1.00 | 1.00 | 1.00 |
| tf_opp_lead10_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_opp_trail10_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_opp_2h_pass_oe_prior | 1.00 | 1.00 | 1.00 |
| pl_2h_tgt_share_prior | 0.91 | 0.99 | 0.99 |
| pl_1h_tgt_share_prior | 0.91 | 0.99 | 0.99 |
| pl_2h_rec_yds_prior | 0.91 | 0.99 | 0.99 |
| pl_1h_rec_yds_prior | 0.91 | 0.99 | 0.99 |
| pl_2h_carry_share_prior | 0.91 | 0.99 | 0.99 |
| pl_1h_carry_share_prior | 0.91 | 0.99 | 0.99 |
| pl_2h_carries_prior | 0.91 | 0.99 | 0.99 |
| pl_2h_rush_yds_prior | 0.91 | 0.99 | 0.99 |
| pl_2h_pass_att_prior | 0.91 | 0.99 | 0.99 |
| pl_2h_pass_yds_prior | 0.91 | 0.99 | 0.99 |
| pl_2h_tgt_share_trail10_prior | 1.00 | 1.00 | 1.00 |
| pl_2h_rec_yds_trail10_prior | 1.00 | 1.00 | 1.00 |
| pl_2h_carry_share_lead10_prior | 1.00 | 1.00 | 1.00 |
| pl_2h_carries_lead10_prior | 1.00 | 1.00 | 1.00 |
| pl_2h_pass_att_trail10_prior | 1.00 | 1.00 | 1.00 |
| pl_trail10_tgt_share_delta | 0.91 | 0.99 | 0.99 |
| pl_trail10_rec_yds_delta | 0.91 | 0.99 | 0.99 |
| pl_lead10_carry_share_delta | 0.91 | 0.99 | 0.99 |
| pl_lead10_carries_delta | 0.91 | 0.99 | 0.99 |

## F1/F2 Out-of-Sample vs `B1_market_close` (35-70c test band)

- `delta = B1 - model`; positive is better. M_PLATT: market logit only; M_SCRIPT: market logit + PBP script priors/composites; M_CLEAN: clean player lags; M_SCRIPT_CORE: + script priors; M_FULL: + script composites (fold-fit P(trail10/lead10), role interactions); M_LGBM/M_CATBOOST: nonlinear anchored models on M_FULL features.
- Models are strictly pregame (no halftime state used as feature); halftime-state diagnostics are reported separately and are non-tradeable.
- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.

| Fold | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_PLATT | 1f / 9375 | 0.2489 | 0.2489 | -0.0001 | [-0.0002, 0.0000] | 1.000 | [-0.0002, 0.0000] | 1.000 | -0.0002 | 1.000 | -0.0002 | 1.000 |
| F1 | M_SCRIPT | 46f / 9375 | 0.2489 | 0.2534 | -0.0045 | [-0.0071, -0.0018] | 1.000 | [-0.0068, -0.0019] | 1.000 | -0.0093 | 1.000 | -0.0093 | 1.000 |
| F1 | M_CLEAN | 34f / 9375 | 0.2489 | 0.2504 | -0.0016 | [-0.0034, 0.0003] | 1.000 | [-0.0034, 0.0004] | 1.000 | -0.0032 | 1.000 | -0.0032 | 1.000 |
| F1 | M_SCRIPT_CORE | 67f / 9375 | 0.2489 | 0.2543 | -0.0054 | [-0.0084, -0.0026] | 1.000 | [-0.0081, -0.0027] | 1.000 | -0.0113 | 1.000 | -0.0113 | 1.000 |
| F1 | M_FULL | 79f / 9375 | 0.2489 | 0.2552 | -0.0064 | [-0.0097, -0.0033] | 1.000 | [-0.0094, -0.0033] | 1.000 | -0.0134 | 1.000 | -0.0134 | 1.000 |
| F1 | M_LGBM | 79f / 9375 | 0.2489 | 0.2670 | -0.0181 | [-0.0234, -0.0131] | 1.000 | [-0.0239, -0.0133] | 1.000 | -0.0412 | 1.000 | -0.0412 | 1.000 |
| F1 | M_CATBOOST | 79f / 9375 | 0.2489 | 0.2565 | -0.0077 | [-0.0112, -0.0042] | 1.000 | [-0.0110, -0.0044] | 1.000 | -0.0163 | 1.000 | -0.0163 | 1.000 |
| F2 | M_PLATT | 1f / 11580 | 0.2495 | 0.2494 | 0.0001 | [0.0000, 0.0002] | 0.363 | [0.0000, 0.0002] | 0.231 | 0.0002 | 0.363 | 0.0002 | 0.231 |
| F2 | M_SCRIPT | 46f / 11580 | 0.2495 | 0.2522 | -0.0027 | [-0.0044, -0.0009] | 1.000 | [-0.0050, -0.0003] | 1.000 | -0.0054 | 1.000 | -0.0054 | 1.000 |
| F2 | M_CLEAN | 34f / 11580 | 0.2495 | 0.2496 | -0.0000 | [-0.0016, 0.0015] | 1.000 | [-0.0018, 0.0018] | 1.000 | -0.0001 | 1.000 | -0.0001 | 1.000 |
| F2 | M_SCRIPT_CORE | 67f / 11580 | 0.2495 | 0.2519 | -0.0024 | [-0.0045, -0.0003] | 1.000 | [-0.0047, 0.0000] | 1.000 | -0.0049 | 1.000 | -0.0049 | 1.000 |
| F2 | M_FULL | 79f / 11580 | 0.2495 | 0.2528 | -0.0032 | [-0.0055, -0.0009] | 1.000 | [-0.0059, -0.0004] | 1.000 | -0.0066 | 1.000 | -0.0066 | 1.000 |
| F2 | M_LGBM | 79f / 11580 | 0.2495 | 0.2584 | -0.0089 | [-0.0123, -0.0055] | 1.000 | [-0.0125, -0.0051] | 1.000 | -0.0190 | 1.000 | -0.0190 | 1.000 |
| F2 | M_CATBOOST | 79f / 11580 | 0.2495 | 0.2535 | -0.0039 | [-0.0066, -0.0012] | 1.000 | [-0.0067, -0.0010] | 1.000 | -0.0082 | 1.000 | -0.0082 | 1.000 |

### Hidden Lock Selection ROI (post-fee, one contract)

| Fold | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_PLATT | 0 | n/a | n/a | n/a | 1.0000 | 1.000 | n/a | 1.0000 | 1.000 |
| F1 | M_SCRIPT | 1655 | 0.5208 | -5.00% | [-0.1215, 0.0213] | 0.9210 | 1.000 | [-0.1175, 0.0253] | 0.9180 | 1.000 |
| F1 | M_CLEAN | 1676 | 0.5095 | -6.79% | [-0.1455, 0.0087] | 0.9595 | 1.000 | [-0.1399, 0.0076] | 0.9605 | 1.000 |
| F1 | M_SCRIPT_CORE | 2327 | 0.5208 | -5.16% | [-0.1113, 0.0071] | 0.9570 | 1.000 | [-0.1020, -0.0051] | 0.9895 | 1.000 |
| F1 | M_FULL | 2252 | 0.5138 | -6.45% | [-0.1223, -0.0056] | 0.9830 | 1.000 | [-0.1122, -0.0152] | 0.9940 | 1.000 |
| F1 | M_LGBM | 4517 | 0.4977 | -9.89% | [-0.1433, -0.0531] | 1.0000 | 1.000 | [-0.1447, -0.0521] | 1.0000 | 1.000 |
| F1 | M_CATBOOST | 3351 | 0.5040 | -8.37% | [-0.1299, -0.0340] | 0.9995 | 1.000 | [-0.1378, -0.0315] | 0.9995 | 1.000 |
| F2 | M_PLATT | 0 | n/a | n/a | n/a | 1.0000 | 1.000 | n/a | 1.0000 | 1.000 |
| F2 | M_SCRIPT | 1279 | 0.4347 | -21.17% | [-0.3019, -0.1185] | 1.0000 | 1.000 | [-0.3124, -0.1013] | 1.0000 | 1.000 |
| F2 | M_CLEAN | 1207 | 0.5377 | -2.73% | [-0.1223, 0.0614] | 0.7236 | 1.000 | [-0.1220, 0.0604] | 0.7256 | 1.000 |
| F2 | M_SCRIPT_CORE | 2112 | 0.4901 | -11.34% | [-0.1846, -0.0434] | 0.9995 | 1.000 | [-0.1838, -0.0435] | 1.0000 | 1.000 |
| F2 | M_FULL | 2211 | 0.4826 | -12.69% | [-0.1950, -0.0605] | 1.0000 | 1.000 | [-0.2027, -0.0592] | 1.0000 | 1.000 |
| F2 | M_LGBM | 2305 | 0.4751 | -14.50% | [-0.2050, -0.0867] | 1.0000 | 1.000 | [-0.1991, -0.0917] | 1.0000 | 1.000 |
| F2 | M_CATBOOST | 1225 | 0.4833 | -12.98% | [-0.2178, -0.0433] | 0.9975 | 1.000 | [-0.2239, -0.0452] | 1.0000 | 1.000 |

### Primary Variant Market and High-Script Subgroup Cells (35-70c test band)

| Fold | Variant | Market | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | dLL gid | q gid |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_FULL | player_reception_yds | 6352 | 0.2489 | 0.2547 | -0.0058 | [-0.0095, -0.0022] | 1.000 | -0.0121 | 1.000 |
| F1 | M_FULL | player_rush_yds | 3023 | 0.2488 | 0.2564 | -0.0076 | [-0.0134, -0.0015] | 1.000 | -0.0161 | 1.000 |
| F1 | M_FULL | high_script | 445 | 0.2499 | 0.2669 | -0.0169 | [-0.0344, 0.0005] | 1.000 | -0.0358 | 1.000 |
| F1 | M_LGBM | player_reception_yds | 6352 | 0.2489 | 0.2693 | -0.0204 | [-0.0267, -0.0139] | 1.000 | -0.0466 | 1.000 |
| F1 | M_LGBM | player_rush_yds | 3023 | 0.2488 | 0.2622 | -0.0134 | [-0.0217, -0.0053] | 1.000 | -0.0299 | 1.000 |
| F1 | M_LGBM | high_script | 445 | 0.2499 | 0.2906 | -0.0406 | [-0.0712, -0.0102] | 1.000 | -0.0901 | 1.000 |
| F2 | M_FULL | player_reception_yds | 7807 | 0.2495 | 0.2517 | -0.0022 | [-0.0049, 0.0005] | 1.000 | -0.0045 | 1.000 |
| F2 | M_FULL | player_rush_yds | 3773 | 0.2497 | 0.2550 | -0.0054 | [-0.0089, -0.0018] | 1.000 | -0.0109 | 1.000 |
| F2 | M_FULL | high_script | 541 | 0.2495 | 0.2569 | -0.0075 | [-0.0174, 0.0018] | 1.000 | -0.0153 | 1.000 |
| F2 | M_LGBM | player_reception_yds | 7807 | 0.2495 | 0.2555 | -0.0061 | [-0.0100, -0.0021] | 1.000 | -0.0129 | 1.000 |
| F2 | M_LGBM | player_rush_yds | 3773 | 0.2497 | 0.2644 | -0.0147 | [-0.0210, -0.0085] | 1.000 | -0.0316 | 1.000 |
| F2 | M_LGBM | high_script | 541 | 0.2495 | 0.2592 | -0.0098 | [-0.0273, 0.0080] | 1.000 | -0.0217 | 1.000 |

## Live Halftime-State Market Diagnostic (NON-TRADEABLE; pregame close only)

- Uses realized halftime state vs pregame `B1_market_close`; there are no live halftime NFL player-prop quotes locally, so this is a mechanism diagnostic and not a valid trade test.
- For rush-yds rows, outcome/price are flipped to the NO/under side (`1-y`, `1-market_p`).

| Subset | n | Hit rate | Mean market_p | Hit - market_p | CI gid | p<=0 gid | CI date | p<=0 date |
|---|---|---|---|---|---|---|---|---|
| rec_yes_trail10 | 3691 | 0.4538 | 0.4981 | -0.0443 | [-0.0739, -0.0152] | 0.9985 | [-0.0738, -0.0116] | 0.9985 |
| rec_yes_not_trail10 | 16246 | 0.5022 | 0.4994 | 0.0028 | [-0.0108, 0.0164] | 0.3463 | [-0.0127, 0.0186] | 0.3683 |
| rush_no_lead10 | 1756 | 0.4351 | 0.5005 | -0.0654 | [-0.1009, -0.0276] | 1.0000 | [-0.1031, -0.0276] | 0.9985 |
| rush_no_not_lead10 | 7703 | 0.5391 | 0.5013 | 0.0379 | [0.0178, 0.0573] | 0.0005 | [0.0167, 0.0594] | 0.0005 |

## F3 Dec-2026 Real-Ask Audit & 2026 Derived Prop Diagnostic

- Global `quote_time_log`: 2,984,314 rows, 65,572 tickers, 24 ET dates (snapshot ET dates=21), Nov 28-29 excluded rows=0; global 15+ dates/23k+ legs gate=True.
- NFL in `quote_time_log`: only ['KXNFLSPREAD', 'KXNFLTOTAL', 'KXNFLGAME'] (121,322 rows), NFL player-prop rows=0; `results.jsonl`: 30,802 rows, 30,437 yes/no, 0 NFL rows.
- Derived 2026 Kalshi player props: 3725 rows, 5 ET dates ['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28'], markets={'player_reception_yds': 1723, 'player_receptions': 989, 'player_rush_yds': 726, 'player_pass_yds': 287}, pregame_ok=3725, spread<=0.05 rows=2426, band 35-70c rows=1039, band+spread rows=838, settled rows=0.
- **F3 certifiable gate=False**: no 15+ ET-date settled NFL player-prop real-ask panel and no NFL Kalshi-mid baseline exist; no F3 taker ROI can be computed.

## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)

- `maker_fill_simulator.py` (`standardize_shadow_cache`) run on `shadow_sim.parquet`: 9,989 rows, sport counts {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, matched 2026 NFL prop tickers=0, `slate_dates_total`=10. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.

## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)

- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks (fallback_all_oos=False): n=4463, hit_rate=0.4983, brier_model=0.2569, log_loss=0.7073, ece_10bin=0.0936, roi_pre_fee=-6.15%, roi_post_fee=-9.55%, cluster95_gid=[-0.1420, -0.0510].
- Note: frozen evaluator `p_market` was set to executable ask for ROI; its ask-price Brier is not B1_market_close. B1 comparisons are the formal walk-forward cells above.
- `blind_recompute.py` claims path `blind_recompute_claims`: result=**PROMOTE_OK**, n_recomputed=4463, blocks=[], comparisons=[('n', 'MATCH'), ('hit_rate', 'MATCH'), ('brier_model', 'MATCH'), ('log_loss', 'MATCH'), ('roi_pre_fee', 'MATCH'), ('roi_post_fee', 'MATCH')].
- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.

## Why It Missed / Next Hypothesis

- **Why it missed:** The first-stage live mechanism is real (PBP 2H pass-rate +12.3pp for trailing>=10 teams; WR/TE 2H targets +0.65 and receiving yards +3.39; lead-RB 2H carries -2.06 when trailing>=10), but the tradable gate fails at two structural points: (1) no live NFL player-prop quote history exists locally, so B1_live_market/Kalshi-mid live benchmarks are unavailable; (2) F3 Dec-2026 has 0 NFL player-prop real asks and 0 NFL settled results, so the 15+ ET-date F3 gate cannot certify. The ex-ante pregame-script proxy is also a weak instrument for an in-game halftime shock, and market close already absorbs the pregame spread/implied-total script signal. The non-tradeable halftime-state diagnostic even shows the hypothesized sides underperforming pregame close (rec-Yds YES in trail10 games hit rate 0.454 vs market_p 0.498; rush-Yds NO in lead10 games hit rate 0.435 vs market_p 0.500), i.e. the market close already prices the catch-up script.
- **Next hypothesis:** Re-test when a 15+ ET-date settled NFL player-prop F3 panel and live halftime quotes accumulate; use in-game Kalshi 2H/remaining-yards markets (if captured) so the halftime entry is priced against the actual live quote rather than the pregame close.

## Limitations

- No live NFL player-prop quote history exists locally: quote_time_log has only NFL game lines (KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL), results.jsonl has 0 NFL rows, and shadow_sim has 0 NFL rows. B1_live_market and Kalshi-mid live baselines cannot be built.
- F3 Dec-2026 has no settled NFL player-prop real-ask panel (derived kalshi_2026 rows cover 5 ET dates, Dec 24-28, with 0 settled outcomes), so the F3 ROI gate cannot be certified.
- Local nflverse PBP covers 2023-2026 only (2020-2022 play-by-play is not present); weekly stats cover 2023-2026 in this study. Historical real-vig markets cover 2023-2025 seasons (F1/F2).
- No player_rush_att (carry) market exists in odds_hist.db or the clean panel; Lead-RB Carry-Drop NO is tested via the player_rush_yds UNDER/NO proxy and diagnosed with actual PBP carries.
- The halftime-state historical market diagnostic uses realized halftime state against the pregame close and is explicitly non-tradeable (lookahead vs pregame price); only the pregame-script F1/F2 cells and the PBP first-stage mechanism are gate-relevant.

## Artifacts

- `research/freebuff_runs/fbq591_live_nfl_halftime_deficit_pass_surge_props_attd.py`
- `research/freebuff_runs/fbq591_live_nfl_halftime_deficit_pass_surge_props_attd.json`
- `research/freebuff_runs/fbq591_live_nfl_halftime_deficit_pass_surge_props_attd.md`
- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.
