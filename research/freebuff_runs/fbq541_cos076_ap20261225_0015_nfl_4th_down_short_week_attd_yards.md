# FBQ-541 / CoS-076: NFL Coaching 4th-Down Aggressiveness x Short-Week Core-Starter Touch Concentration -> ATTD & Rush/Rec-Yds YES (35-70c)

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'M_PLATT': False, 'M_CLEAN': False, 'M_4TH_CORE': False, 'M_FULL': False, 'M_LGBM': False, 'M_CATBOOST': False, 'M_HURDLE_GAMMA': False, 'M_NB': False}; hist significant cells=7/64 |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; 0 NFL prop series in quote_time_log; 0 NFL results rows; 5 derived dates / 0 settled |
| ATTD benchmark vs B1/real ask | **Not eligible** | 0 real ATTD market prices in allowed inputs |
| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched tickers=0 |
| **Final verdict** | **NO EDGE** | formal cells=176, BH q<=0.05=39, Holm q<=0.05=0 |

## Coverage & Guardrails

- Clean rows=44,763; real-vig book market panel rows=30,870 (rec yds=20,914, rush yds=9,956), seasons={2023: 9267, 2024: 9995, 2025: 11608}; 35-70c band rows all seasons=29,396 across 561 games and 145 ET dates (F1 test band=9,375, F2 test band=11,580).
- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: []).
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap (both folds 0). Band mean ask=0.5318, mean market_p=0.4991, mean vig=0.0327; short-week rows=2107.
- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B=2000 cluster bootstrap by gid and ET date; BH+Holm over all 176 formal cells; Nov 28-29 2026 excluded rows in model panels=0.
- PBP play-by-play available seasons=[2023, 2024, 2025, 2026] (1040 games, 14,873 4th-down opportunities); weekly stats seasons=[2020, 2021, 2022, 2023, 2024, 2025, 2026] (36,190 skill rows). All coach/team/defense/player priors use only earlier dates/games per key; weekly share and PBP RZ touch features use prior-5 EWM shift(1); Nov 28-29 2026 excluded.
- SQLite read-only audit: `file:data/odds_hist.db?mode=ro`; NFL prop markets=[{'market': 'player_reception_yds', 'rows': 63984}, {'market': 'player_receptions', 'rows': 57351}, {'market': 'player_rush_yds', 'rows': 23357}]; NFL TD rows=0. Derived parquet/csv only for modeling.

## Causal Feature Coverage (nonnull rate by season)

| Feature | 2023 | 2024 | 2025 |
|---|---|---|---|
| tf_coach_go_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_coach_short_go_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_coach_opp_go_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_coach_rz_go_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_coach_drive_ext_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_coach_go_excess_prior | 1.00 | 1.00 | 1.00 |
| tf_team_go_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_team_drive_ext_rate_prior | 1.00 | 1.00 | 1.00 |
| tf_opp_4th_weak_prior | 1.00 | 1.00 | 1.00 |
| tf_opp_3rd_weak_prior | 1.00 | 1.00 | 1.00 |
| short_week_flag | 1.00 | 1.00 | 1.00 |
| player_touch_share_prior5 | 0.89 | 0.90 | 0.90 |
| player_core_top2_prior | 0.90 | 0.90 | 0.90 |
| player_core_surge_prior | 0.89 | 0.90 | 0.90 |
| player_rz_touch_share_prior | 1.00 | 1.00 | 1.00 |
| player_pbp_rz_touch_ewm5 | 0.82 | 0.90 | 0.90 |
| short_week_x_core_conc | 0.89 | 0.90 | 0.90 |
| coach_go_x_core_conc | 0.89 | 0.90 | 0.90 |
| coach_go_x_opp_4th_weak | 1.00 | 1.00 | 1.00 |
| triple_coach_sw_core | 0.89 | 0.90 | 0.90 |
| triple_coach_sw_core_oppweak | 0.89 | 0.90 | 0.90 |
| drive_ext_x_core_rz | 1.00 | 1.00 | 1.00 |
| coach_short_go_x_sw | 1.00 | 1.00 | 1.00 |
| core_surge_x_sw | 0.89 | 0.90 | 0.90 |
| opp_weak_x_core_rz | 1.00 | 1.00 | 1.00 |
| short_week_x_opp_4th_weak | 1.00 | 1.00 | 1.00 |

## F1/F2 Out-of-Sample vs `B1_market_close` (35-70c test band)

- `delta = B1 - model`; positive is better. M_PLATT: market logit only; M_CLEAN: clean lags; M_4TH_CORE: + coach 4th-down/short-week/core/opp-weak; M_FULL: + creative interactions; M_LGBM/M_CATBOOST: nonlinear anchored models; M_HURDLE_GAMMA/M_NB: outlier-distribution outcome models anchored as residual over logit(B1_market_close).
- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.

| Fold | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_PLATT | 1f / 9375 | 0.24886 | 0.24894 | -0.00008 | [-0.00020, 0.00004] | 1.000 | [-0.00022, 0.00007] | 1.000 | -0.00016 | 1.000 | -0.00016 | 1.000 |
| F1 | M_CLEAN | 34f / 9375 | 0.24886 | 0.25042 | -0.00155 | [-0.00345, 0.00016] | 1.000 | [-0.00332, 0.00040] | 1.000 | -0.00318 | 1.000 | -0.00318 | 1.000 |
| F1 | M_4TH_CORE | 50f / 9375 | 0.24886 | 0.25111 | -0.00225 | [-0.00442, -0.00018] | 1.000 | [-0.00431, 0.00008] | 1.000 | -0.00461 | 1.000 | -0.00461 | 1.000 |
| F1 | M_FULL | 60f / 9375 | 0.24886 | 0.25174 | -0.00287 | [-0.00523, -0.00061] | 1.000 | [-0.00527, -0.00043] | 1.000 | -0.00593 | 1.000 | -0.00593 | 1.000 |
| F1 | M_LGBM | 60f / 9375 | 0.24886 | 0.25652 | -0.00766 | [-0.01173, -0.00378] | 1.000 | [-0.01134, -0.00386] | 1.000 | -0.01682 | 1.000 | -0.01682 | 1.000 |
| F1 | M_CATBOOST | 60f / 9375 | 0.24886 | 0.25165 | -0.00278 | [-0.00507, -0.00067] | 1.000 | [-0.00517, -0.00040] | 1.000 | -0.00589 | 1.000 | -0.00589 | 1.000 |
| F1 | M_HURDLE_GAMMA | 59f / 9375 | 0.24886 | 0.25140 | -0.00253 | [-0.00438, -0.00074] | 1.000 | [-0.00460, -0.00070] | 1.000 | -0.00519 | 1.000 | -0.00519 | 1.000 |
| F1 | M_NB | 59f / 9375 | 0.24886 | 0.25234 | -0.00348 | [-0.00545, -0.00144] | 1.000 | [-0.00552, -0.00153] | 1.000 | -0.00718 | 1.000 | -0.00718 | 1.000 |
| F2 | M_PLATT | 1f / 11580 | 0.24954 | 0.24942 | 0.00011 | [0.00002, 0.00021] | 0.057 | [0.00003, 0.00021] | 0.023 | 0.00023 | 0.045 | 0.00023 | 0.025 |
| F2 | M_CLEAN | 34f / 11580 | 0.24954 | 0.24959 | -0.00005 | [-0.00172, 0.00156] | 1.000 | [-0.00180, 0.00172] | 1.000 | -0.00008 | 1.000 | -0.00008 | 1.000 |
| F2 | M_4TH_CORE | 50f / 11580 | 0.24954 | 0.24927 | 0.00027 | [-0.00159, 0.00201] | 1.000 | [-0.00164, 0.00209] | 1.000 | 0.00053 | 1.000 | 0.00053 | 1.000 |
| F2 | M_FULL | 60f / 11580 | 0.24954 | 0.24929 | 0.00025 | [-0.00164, 0.00212] | 1.000 | [-0.00172, 0.00212] | 1.000 | 0.00051 | 1.000 | 0.00051 | 1.000 |
| F2 | M_LGBM | 60f / 11580 | 0.24954 | 0.25597 | -0.00643 | [-0.00976, -0.00312] | 1.000 | [-0.00965, -0.00312] | 1.000 | -0.01379 | 1.000 | -0.01379 | 1.000 |
| F2 | M_CATBOOST | 60f / 11580 | 0.24954 | 0.25238 | -0.00285 | [-0.00510, -0.00056] | 1.000 | [-0.00542, -0.00021] | 1.000 | -0.00602 | 1.000 | -0.00602 | 1.000 |
| F2 | M_HURDLE_GAMMA | 59f / 11580 | 0.24954 | 0.24845 | 0.00109 | [0.00006, 0.00207] | 0.076 | [0.00011, 0.00203] | 0.060 | 0.00219 | 0.071 | 0.00219 | 0.074 |
| F2 | M_NB | 59f / 11580 | 0.24954 | 0.24846 | 0.00107 | [0.00029, 0.00187] | 0.019 | [0.00026, 0.00186] | 0.027 | 0.00215 | 0.033 | 0.00215 | 0.035 |

### Hidden Lock Selection ROI (post-fee, one contract)

| Fold | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | M_PLATT | 0 | n/a | n/a | n/a | 1.0000 | 1.000 | n/a | 1.0000 | 1.000 |
| F1 | M_CLEAN | 1676 | 0.510 | -6.79% | [-0.1443, 0.0064] | 0.9625 | 1.000 | [-0.1406, 0.0082] | 0.9570 | 1.000 |
| F1 | M_4TH_CORE | 2405 | 0.507 | -7.45% | [-0.1372, -0.0164] | 0.9935 | 1.000 | [-0.1347, -0.0165] | 0.9895 | 1.000 |
| F1 | M_FULL | 2412 | 0.508 | -7.30% | [-0.1331, -0.0122] | 0.9920 | 1.000 | [-0.1328, -0.0158] | 0.9910 | 1.000 |
| F1 | M_LGBM | 3140 | 0.519 | -5.86% | [-0.1125, -0.0067] | 0.9860 | 1.000 | [-0.1090, -0.0083] | 0.9910 | 1.000 |
| F1 | M_CATBOOST | 2232 | 0.523 | -5.01% | [-0.1083, 0.0054] | 0.9635 | 1.000 | [-0.0988, 0.0032] | 0.9660 | 1.000 |
| F1 | M_HURDLE_GAMMA | 1541 | 0.495 | -9.59% | [-0.1670, -0.0248] | 0.9930 | 1.000 | [-0.1608, -0.0264] | 0.9945 | 1.000 |
| F1 | M_NB | 1642 | 0.491 | -10.17% | [-0.1680, -0.0274] | 0.9980 | 1.000 | [-0.1681, -0.0291] | 0.9965 | 1.000 |
| F2 | M_PLATT | 0 | n/a | n/a | n/a | 1.0000 | 1.000 | n/a | 1.0000 | 1.000 |
| F2 | M_CLEAN | 1207 | 0.538 | -2.73% | [-0.1139, 0.0592] | 0.7111 | 1.000 | [-0.1235, 0.0633] | 0.7271 | 1.000 |
| F2 | M_4TH_CORE | 1350 | 0.521 | -5.71% | [-0.1469, 0.0391] | 0.8836 | 1.000 | [-0.1456, 0.0194] | 0.9220 | 1.000 |
| F2 | M_FULL | 1459 | 0.528 | -4.69% | [-0.1330, 0.0389] | 0.8351 | 1.000 | [-0.1277, 0.0356] | 0.8731 | 1.000 |
| F2 | M_LGBM | 2588 | 0.505 | -8.91% | [-0.1516, -0.0234] | 0.9940 | 1.000 | [-0.1440, -0.0355] | 1.0000 | 1.000 |
| F2 | M_CATBOOST | 1606 | 0.515 | -7.40% | [-0.1567, 0.0115] | 0.9600 | 1.000 | [-0.1569, 0.0024] | 0.9670 | 1.000 |
| F2 | M_HURDLE_GAMMA | 339 | 0.519 | -3.88% | [-0.1534, 0.0878] | 0.7126 | 1.000 | [-0.1620, 0.1030] | 0.7121 | 1.000 |
| F2 | M_NB | 196 | 0.505 | -5.69% | [-0.2264, 0.1067] | 0.7566 | 1.000 | [-0.1995, 0.1151] | 0.7376 | 1.000 |

### Short-Week Subgroup Formal Cells (pre-specified primary variants)

| Fold | Variant | n | Metric | Cluster | delta | CI95 | q BH |
|---|---|---|---|---|---|---|---|
| F1 | M_FULL | 786 | brier | gid | -0.01243 | [-0.02517, 0.00193] | 1.000 |
| F1 | M_FULL | 786 | brier | date_et | -0.01243 | [-0.02508, 0.00260] | 1.000 |
| F1 | M_FULL | 786 | logloss | gid | -0.02589 | [-0.05257, 0.00406] | 1.000 |
| F1 | M_FULL | 786 | logloss | date_et | -0.02589 | [-0.05336, 0.00442] | 1.000 |
| F1 | M_LGBM | 786 | brier | gid | -0.01571 | [-0.03556, 0.00391] | 1.000 |
| F1 | M_LGBM | 786 | brier | date_et | -0.01571 | [-0.03608, 0.00514] | 1.000 |
| F1 | M_LGBM | 786 | logloss | gid | -0.03452 | [-0.07747, 0.00651] | 1.000 |
| F1 | M_LGBM | 786 | logloss | date_et | -0.03452 | [-0.07711, 0.01034] | 1.000 |
| F2 | M_FULL | 673 | brier | gid | -0.00528 | [-0.01199, 0.00192] | 1.000 |
| F2 | M_FULL | 673 | brier | date_et | -0.00528 | [-0.01243, 0.00373] | 1.000 |
| F2 | M_FULL | 673 | logloss | gid | -0.01072 | [-0.02482, 0.00479] | 1.000 |
| F2 | M_FULL | 673 | logloss | date_et | -0.01072 | [-0.02508, 0.00730] | 1.000 |
| F2 | M_LGBM | 673 | brier | gid | 0.00253 | [-0.00911, 0.01576] | 1.000 |
| F2 | M_LGBM | 673 | brier | date_et | 0.00253 | [-0.00963, 0.01784] | 1.000 |
| F2 | M_LGBM | 673 | logloss | gid | 0.00491 | [-0.01872, 0.03283] | 1.000 |
| F2 | M_LGBM | 673 | logloss | date_et | 0.00491 | [-0.02003, 0.03633] | 1.000 |

### Market-Specific Formal Cells (pre-specified primary variants)

| Fold | Variant | Market | n | Metric | Cluster | delta | CI95 | q BH |
|---|---|---|---|---|---|---|---|---|
| F1 | M_FULL | player_reception_yds | 6352 | brier | gid | -0.00225 | [-0.00504, 0.00054] | 1.000 |
| F1 | M_FULL | player_reception_yds | 6352 | brier | date_et | -0.00225 | [-0.00477, 0.00039] | 1.000 |
| F1 | M_FULL | player_reception_yds | 6352 | logloss | gid | -0.00463 | [-0.01044, 0.00108] | 1.000 |
| F1 | M_FULL | player_reception_yds | 6352 | logloss | date_et | -0.00463 | [-0.00979, 0.00075] | 1.000 |
| F1 | M_FULL | player_rush_yds | 3023 | brier | gid | -0.00419 | [-0.00776, -0.00060] | 1.000 |
| F1 | M_FULL | player_rush_yds | 3023 | brier | date_et | -0.00419 | [-0.00817, -0.00071] | 1.000 |
| F1 | M_FULL | player_rush_yds | 3023 | logloss | gid | -0.00866 | [-0.01560, -0.00118] | 1.000 |
| F1 | M_FULL | player_rush_yds | 3023 | logloss | date_et | -0.00866 | [-0.01700, -0.00169] | 1.000 |
| F1 | M_LGBM | player_reception_yds | 6352 | brier | gid | -0.00913 | [-0.01387, -0.00446] | 1.000 |
| F1 | M_LGBM | player_reception_yds | 6352 | brier | date_et | -0.00913 | [-0.01371, -0.00459] | 1.000 |
| F1 | M_LGBM | player_reception_yds | 6352 | logloss | gid | -0.01993 | [-0.02950, -0.01013] | 1.000 |
| F1 | M_LGBM | player_reception_yds | 6352 | logloss | date_et | -0.01993 | [-0.02889, -0.01070] | 1.000 |
| F1 | M_LGBM | player_rush_yds | 3023 | brier | gid | -0.00458 | [-0.01047, 0.00118] | 1.000 |
| F1 | M_LGBM | player_rush_yds | 3023 | brier | date_et | -0.00458 | [-0.01094, 0.00113] | 1.000 |
| F1 | M_LGBM | player_rush_yds | 3023 | logloss | gid | -0.01029 | [-0.02234, 0.00250] | 1.000 |
| F1 | M_LGBM | player_rush_yds | 3023 | logloss | date_et | -0.01029 | [-0.02382, 0.00143] | 1.000 |
| F2 | M_FULL | player_reception_yds | 7807 | brier | gid | 0.00177 | [-0.00019, 0.00381] | 0.168 |
| F2 | M_FULL | player_reception_yds | 7807 | brier | date_et | 0.00177 | [-0.00043, 0.00388] | 0.207 |
| F2 | M_FULL | player_reception_yds | 7807 | logloss | gid | 0.00357 | [-0.00063, 0.00759] | 0.207 |
| F2 | M_FULL | player_reception_yds | 7807 | logloss | date_et | 0.00357 | [-0.00082, 0.00786] | 0.207 |
| F2 | M_FULL | player_rush_yds | 3773 | brier | gid | -0.00289 | [-0.00617, 0.00051] | 1.000 |
| F2 | M_FULL | player_rush_yds | 3773 | brier | date_et | -0.00289 | [-0.00640, 0.00100] | 1.000 |
| F2 | M_FULL | player_rush_yds | 3773 | logloss | gid | -0.00584 | [-0.01261, 0.00123] | 1.000 |
| F2 | M_FULL | player_rush_yds | 3773 | logloss | date_et | -0.00584 | [-0.01285, 0.00144] | 1.000 |
| F2 | M_LGBM | player_reception_yds | 7807 | brier | gid | -0.00374 | [-0.00729, -0.00006] | 1.000 |
| F2 | M_LGBM | player_reception_yds | 7807 | brier | date_et | -0.00374 | [-0.00714, -0.00054] | 1.000 |
| F2 | M_LGBM | player_reception_yds | 7807 | logloss | gid | -0.00805 | [-0.01562, -0.00036] | 1.000 |
| F2 | M_LGBM | player_reception_yds | 7807 | logloss | date_et | -0.00805 | [-0.01489, -0.00173] | 1.000 |
| F2 | M_LGBM | player_rush_yds | 3773 | brier | gid | -0.01199 | [-0.01781, -0.00563] | 1.000 |
| F2 | M_LGBM | player_rush_yds | 3773 | brier | date_et | -0.01199 | [-0.01837, -0.00568] | 1.000 |
| F2 | M_LGBM | player_rush_yds | 3773 | logloss | gid | -0.02567 | [-0.03882, -0.01337] | 1.000 |
| F2 | M_LGBM | player_rush_yds | 3773 | logloss | date_et | -0.02567 | [-0.03873, -0.01167] | 1.000 |

Formal cells: 176 total (by family: {'attd_diag_no_market': 32, 'hist_b1': 64, 'market_b1': 32, 'selection_roi': 32, 'short_week_b1': 16}); BH q<=0.05=39, Holm q<=0.05=0. Strict F1&F2 both-metric/both-cluster BH pass variants: [].
- Positive-CI BH q<=0.05 cells: 39 total = 7 hist_b1 ([('F2', 'M_PLATT', 'brier', 'date_et'), ('F2', 'M_PLATT', 'logloss', 'gid'), ('F2', 'M_PLATT', 'logloss', 'date_et'), ('F2', 'M_NB', 'brier', 'gid'), ('F2', 'M_NB', 'brier', 'date_et'), ('F2', 'M_NB', 'logloss', 'gid'), ('F2', 'M_NB', 'logloss', 'date_et')]) + 32 ATTD diagnostic (vs position train base rate, not a market baseline) + 0 selection/short-week/market cells. F1 hist_b1 positive-CI BH cells=0; strict variant pass=none.

## ATTD Diagnostic (No Real Market Baseline Available)

- No real ATTD market prices exist in allowed inputs: `odds_hist.db` NFL prop markets are only receptions/receiving yards/rush yards; clean parquet has no ATTD; `quote_time_log` NFL series are only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL; `results.jsonl` has 0 NFL rows. ATTD is a causal calibration diagnostic vs train position base rate only, not B1/real-ask gate-eligible.

| Fold | Train->Test | n train | n test | Train TD rate | Test TD rate | Variant | Brier base | Brier mod | dBrier | CI gid | q gid | dLL gid | q gid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | [2023]->2024 | 5138 | 5200 | 0.1847 | 0.1946 | A_SCHED | 0.15535 | 0.13955 | 0.01580 | n/a | n/a | n/a | n/a |
| F1 | [2023]->2024 | 5138 | 5200 | 0.1847 | 0.1946 | A_CORE | 0.15535 | 0.13998 | 0.01537 | n/a | n/a | n/a | n/a |
| F1 | [2023]->2024 | 5138 | 5200 | 0.1847 | 0.1946 | A_FULL | 0.15535 | 0.14027 | 0.01509 | n/a | n/a | n/a | n/a |
| F1 | [2023]->2024 | 5138 | 5200 | 0.1847 | 0.1946 | A_LGBM | 0.15535 | 0.14224 | 0.01311 | n/a | n/a | n/a | n/a |
| F2 | [2023, 2024]->2025 | 10338 | 5373 | 0.1897 | 0.1874 | A_SCHED | 0.15159 | 0.13637 | 0.01522 | n/a | n/a | n/a | n/a |
| F2 | [2023, 2024]->2025 | 10338 | 5373 | 0.1897 | 0.1874 | A_CORE | 0.15159 | 0.13652 | 0.01507 | n/a | n/a | n/a | n/a |
| F2 | [2023, 2024]->2025 | 10338 | 5373 | 0.1897 | 0.1874 | A_FULL | 0.15159 | 0.13672 | 0.01487 | n/a | n/a | n/a | n/a |
| F2 | [2023, 2024]->2025 | 10338 | 5373 | 0.1897 | 0.1874 | A_LGBM | 0.15159 | 0.13766 | 0.01393 | n/a | n/a | n/a | n/a |

## F3 Dec-2026 Real-Ask Audit & 2026 Derived Prop Diagnostic

- Global `quote_time_log`: 2,951,200 rows, 65,198 tickers, 23 ET dates (snapshot ET dates=21), Nov 28-29 excluded rows=0; global 15+ dates/23k+ legs gate=True.
- NFL in `quote_time_log`: only ['KXNFLSPREAD', 'KXNFLTOTAL', 'KXNFLGAME'] (116,534 rows), NFL player-prop rows=0; `results.jsonl`: 30,799 rows, 30,434 yes/no, 0 NFL rows.
- Derived 2026 Kalshi player props: 3725 rows, 5 ET dates ['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28'], markets={'player_reception_yds': 1723, 'player_receptions': 989, 'player_rush_yds': 726, 'player_pass_yds': 287}, pregame_ok=3725, spread<=0.05 rows=2426, band 35-70c rows=1039, band+spread rows=838, settled rows=0.
- **F3 certifiable gate=False**: no 15+ ET-date settled NFL player-prop real-ask panel exists; no F3 taker ROI can be computed.

## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)

- `maker_fill_simulator.py` (`standardize_shadow_cache`) run on `shadow_sim.parquet`: 9,989 rows, sport counts {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, matched 2026 NFL prop tickers=0, `slate_dates_total`=10. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.

## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)

- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks (fallback_all_oos=False): n=3871, hit_rate=0.5154, brier_model=0.25457, log_loss=0.70268, ece_10bin=0.06726, roi_pre_fee=-2.78%, roi_post_fee=-6.31%, cluster95_gid=[-0.11388, -0.01299].
- Note: frozen evaluator `p_market` was set to executable ask for ROI; its ask-price Brier is not B1_market_close. B1 comparisons are the formal walk-forward cells above.
- `blind_recompute.py` claims path `blind_recompute_claims`: result=**PROMOTE_OK**, n_recomputed=3871, blocks=[], comparisons=[('n', 'MATCH'), ('hit_rate', 'MATCH'), ('brier_model', 'MATCH'), ('log_loss', 'MATCH'), ('roi_pre_fee', 'MATCH'), ('roi_post_fee', 'MATCH')].
- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.

## Why It Missed / Next Hypothesis

- **Why it missed:** Market-closing consensus already absorbs most team-level pace/coach and player-usage information in the 35-70c band; the 4th-down aggressiveness x short-week x touch-concentration interaction is a small, noisy residual and does not clear the strict both-fold/both-cluster BH q<=0.05 B1 bar. ATTD and F3 execution paths are blocked by missing real ATTD prices and missing 15+ ET-date settled NFL player-prop F3 quotes.
- **Next hypothesis:** Test the same causal coach 4th-down / drive-extension features on a market with real settleable NFL player-prop F3 quotes (once 15+ ET dates accumulate) or on team-level drive/play-count derivatives where 4th-down aggression has a direct mechanical effect; alternatively use in-game/live 4th-down coaching aggression vs pregame alt totals where the market anchor is slower.

## Limitations

- No real ATTD market prices exist in allowed local inputs; ATTD is calibration diagnostic only and cannot satisfy the mandatory B1_market_close/real-ask benchmark gate.
- F3 NFL player-prop real-ask coverage is only 5 ET dates Dec 24-28 with zero settled outcomes (and zero NFL prop series in quote_time_log; zero NFL rows in results.jsonl); F3 gate cannot certify.
- Local nflverse PBP full play-by-play covers 2023-2026 (not 2020-2022); coach/team 4th-down priors for 2023 early weeks use league-prior fallback, and 2024/2025 folds use full prior seasons.
- Historical asks are real-vig book 1/over_decimal rather than Kalshi asks; B1_market_close is real-vig consensus_main. No translated_main_fair rows used.
- shadow_sim.parquet contains 0 NFL rows; maker simulation and adverse-selection claims cannot be evaluated.
- Rushing yards can be negative; Hurdle-Gamma/NB models clamp actual yards at 0 for the outcome distribution while y = actual > line is unchanged.
- Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market field is ask-price Brier, not B1_market_close. Formal B1 comparisons are in walk_forward cells.

## Artifacts

- `research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.py`
- `research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.json`
- `research/freebuff_runs/fbq541_cos076_ap20261225_0015_nfl_4th_down_short_week_attd_yards.md`
- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.
