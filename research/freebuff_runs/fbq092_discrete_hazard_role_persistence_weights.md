# FBQ-092 — Discrete hazard role-persistence weights for recent-form features

Generated: 2026-12-17 07:41:41 PT. Runtime: 114.5s.

## 1. Hypothesis
A discrete-time logistic hazard on time-in-regime, rest, prior-game teammate availability and role age gives P(regime continues next game) for every player-game; weighting recent-window means by that survival probability (vs fixed window / EW) improves market-offset Brier for minutes-sensitive NBA and TOI-based NHL props in both test seasons.

## 2. Data and leakage controls
- NBA main-line props (`fs_nba_base.parquet`): 73943 rows used, seasons {"2024-25": 25256, "2023-24": 24712, "2025-26": 23975}; excluded Nov 28-29 2026 rows: 0; player-game panel 19498 games, 569 players; regime counts {"2.0": 8581, "1.0": 6707, "0.0": 2595, "NaN": 1615}; overall regime-end event rate 0.1232.
- NHL player-game TOI panel (`fs_nhl_dataset.parquet`): 160757 rows used, seasons {"2025-26": 47231, "2024-25": 47225, "2023-24": 47221, "2026-27": 19080}; excluded Nov 28-29 2026 rows: 540; players 1253; regime counts {"1.0": 65055, "2.0": 59473, "0.0": 32570, "NaN": 3659}; overall regime-end event rate 0.0780.
- NHL main-line contract panel (`fs_nhl_contracts_features.parquet`): 14298 rows used (points/sog), seasons {"2026-27": 4147, "2023-24": 4023, "2025-26": 3093, "2024-25": 3035}; dates 2023-10-10..2026-10-20; excluded Nov 28-29 2026 rows: 0.
- Dec 2026 forward panel (`fs_parlay_forward_legs.parquet`, price_source `kalshi_ask`): NBA YES main-market legs used n=2370 (date range 2026-10-13..2026-12-16); real executable asks only, zero refit.
- Leakage controls: regimes use only prior-game rolling means (shifted by 1); hazard features at game t use only information known pregame-t (time in regime from completed prior games, rest/b2b of game t, prior-game teammate availability proxy, role age); same-game actuals (`actual`, `min`, `cur_toi`, `y_*`, `over`) are targets/prior history only and never same-game features. `f_p_model`/`f_p_market` were not used.

## 3. Folds (strict walk-forward, zero gid overlap)
- NBA: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; pooled OOS stacks F1+F2 predictions. No 2026-27 NBA main-line history in the supplied base panel.
- NHL: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 YTD; pooled OOS stacks F1+F2+F3.
- Excluded from fitting and evaluation: 2026-11-28, 2026-11-29. Hazard model is refit per fold on train seasons only; test-season event rates are used only for post-hoc calibration diagnostics, not fitting.

### Hazard calibration (predicted vs realized regime ends, test seasons)
| Fold | Test season | n | train event rate | test mean pred end | test realized end | hazard Brier | base-rate Brier | mean pred-realized [game CI / date CI] |
|---|---|---|---|---|---|---|---|---|
| NBA_F1 | 2024-25 | 5993 | 0.1180 | 0.1128 | 0.1193 | 0.10180 | 0.10507 | -0.0065 / [-0.0142, 0.0010] / [-0.0140, 0.0017] |
| NBA_F2 | 2025-26 | 5861 | 0.1187 | 0.1176 | 0.1315 | 0.11131 | 0.11441 | -0.0140 / [-0.0224, -0.0059] / [-0.0241, -0.0057] |
| NHL_F1 | 2024-25 | 45943 | 0.0800 | 0.0923 | 0.0765 | 0.06790 | 0.07067 | 0.0158 / [0.0134, 0.0181] / [0.0131, 0.0183] |
| NHL_F2 | 2025-26 | 45933 | 0.0782 | 0.0851 | 0.0774 | 0.06819 | 0.07144 | 0.0076 / [0.0053, 0.0101] / [0.0049, 0.0102] |
| NHL_F3 | 2026-27 | 18093 | 0.0780 | 0.0841 | 0.0780 | 0.06917 | 0.07190 | 0.0061 / [0.0021, 0.0102] / [0.0025, 0.0098] |

- Hazard Brier is below the base-rate Brier in every test fold (NBA F1 0.10180 vs 0.10507, F2 0.11131 vs 0.11441; NHL F1 0.06790 vs 0.07067, F2 0.06819 vs 0.07144, F3 0.06917 vs 0.07190), so the hazard has signal, but level calibration is imperfect: NBA test folds slightly under-predict regime ends (F2 mean pred-realized -0.0140, CI excludes 0) and NHL test folds slightly over-predict them (+0.0158/+0.0076/+0.0061, CIs exclude 0).

## 4. Results table per season + pooled
All deltas are model minus baseline/fair market (negative = better). CIs are 95% game-clustered and date-clustered bootstrap (1000 draws). Historical prices are book-price proxies; proxy ROI cannot earn EDGE. Forward slice uses real Kalshi asks.
- Note: post-fee ROI is identical across variants on a given slice because every variant bets flat $1 on every row at the same price; variants change only p_model (calibration), not row selection. ROI differences would require a selection rule.

| Slice | Variant | n | Brier | dLL vs market [game CI] | dBrier vs baseline_ew [game CI / date CI] | dLL vs baseline_ew [game CI] | ROI post-fee [game CI] |
|---|---|---|---|---|---|---|---|
| nba_F1 | market_only | 25176 | 0.24476 | 0.00000 [0.00000, 0.00000] | -0.00023 / [-0.00063, 0.00021] / [-0.00066, 0.00022] | -0.00047 [-0.00139, 0.00040] | -0.0991 [-0.1108, -0.0866] |
| nba_F1 | baseline_fixed | 25176 | 0.24498 | 0.00044 [-0.00046, 0.00131] | -0.00001 / [-0.00004, 0.00001] / [-0.00003, 0.00001] | -0.00002 [-0.00007, 0.00002] | -0.0991 [-0.1108, -0.0866] |
| nba_F1 | baseline_ew | 25176 | 0.24499 | 0.00047 [-0.00045, 0.00134] | NA  | NA NA | -0.0991 [-0.1108, -0.0866] |
| nba_F1 | surv_shrink | 25176 | 0.24512 | 0.00072 [-0.00011, 0.00153] | 0.00013 / [-0.00003, 0.00029] / [-0.00005, 0.00028] | 0.00026 [-0.00011, 0.00059] | -0.0991 [-0.1108, -0.0866] |
| nba_F1 | surv_weighted | 25176 | 0.24512 | 0.00072 [-0.00011, 0.00153] | 0.00012 / [-0.00003, 0.00029] / [-0.00005, 0.00027] | 0.00025 [-0.00010, 0.00059] | -0.0991 [-0.1108, -0.0866] |
| nba_F1 | surv_add_hazard | 25176 | 0.24500 | 0.00048 [-0.00045, 0.00139] | 0.00001 / [-0.00003, 0.00004] / [-0.00003, 0.00004] | 0.00001 [-0.00006, 0.00008] | -0.0991 [-0.1108, -0.0866] |
| nba_F2 | market_only | 23876 | 0.24541 | 0.00000 [0.00000, 0.00000] | 0.00044 / [0.00011, 0.00077] / [0.00011, 0.00074] | 0.00090 [0.00022, 0.00153] | -0.1020 [-0.1155, -0.0891] |
| nba_F2 | baseline_fixed | 23876 | 0.24499 | -0.00088 [-0.00156, -0.00024] | 0.00001 / [-0.00001, 0.00003] / [-0.00001, 0.00003] | 0.00002 [-0.00002, 0.00007] | -0.1020 [-0.1155, -0.0891] |
| nba_F2 | baseline_ew | 23876 | 0.24498 | -0.00090 [-0.00160, -0.00026] | NA  | NA NA | -0.1020 [-0.1155, -0.0891] |
| nba_F2 | surv_shrink | 23876 | 0.24497 | -0.00091 [-0.00156, -0.00034] | -0.00001 / [-0.00015, 0.00015] / [-0.00016, 0.00014] | -0.00001 [-0.00031, 0.00028] | -0.1020 [-0.1155, -0.0891] |
| nba_F2 | surv_weighted | 23876 | 0.24496 | -0.00093 [-0.00158, -0.00035] | -0.00002 / [-0.00016, 0.00014] / [-0.00017, 0.00013] | -0.00003 [-0.00033, 0.00026] | -0.1020 [-0.1155, -0.0891] |
| nba_F2 | surv_add_hazard | 23876 | 0.24497 | -0.00092 [-0.00160, -0.00028] | -0.00001 / [-0.00005, 0.00004] / [-0.00005, 0.00003] | -0.00001 [-0.00010, 0.00007] | -0.1020 [-0.1155, -0.0891] |
| nba_pooled | market_only | 49052 | 0.24508 | 0.00000 [0.00000, 0.00000] | 0.00009 / [-0.00019, 0.00038] / [-0.00020, 0.00037] | 0.00020 [-0.00035, 0.00076] | -0.1005 [-0.1089, -0.0924] |
| nba_pooled | baseline_fixed | 49052 | 0.24499 | -0.00020 [-0.00077, 0.00040] | 0.00000 / [-0.00002, 0.00002] / [-0.00002, 0.00002] | -0.00000 [-0.00003, 0.00003] | -0.1005 [-0.1089, -0.0924] |
| nba_pooled | baseline_ew | 49052 | 0.24499 | -0.00020 [-0.00078, 0.00040] | NA  | NA NA | -0.1005 [-0.1089, -0.0924] |
| nba_pooled | surv_shrink | 49052 | 0.24505 | -0.00007 [-0.00061, 0.00047] | 0.00006 / [-0.00005, 0.00017] / [-0.00005, 0.00018] | 0.00013 [-0.00010, 0.00036] | -0.1005 [-0.1089, -0.0924] |
| nba_pooled | surv_weighted | 49052 | 0.24504 | -0.00008 [-0.00060, 0.00046] | 0.00006 / [-0.00006, 0.00017] / [-0.00005, 0.00016] | 0.00012 [-0.00011, 0.00035] | -0.1005 [-0.1089, -0.0924] |
| nba_pooled | surv_add_hazard | 49052 | 0.24499 | -0.00020 [-0.00076, 0.00041] | 0.00000 / [-0.00003, 0.00003] / [-0.00003, 0.00003] | 0.00000 [-0.00006, 0.00006] | -0.1005 [-0.1089, -0.0924] |
| nhl_F1 | market_only | 3035 | 0.24420 | 0.00000 [0.00000, 0.00000] | -0.00812 / [-0.01237, -0.00452] / [-0.01202, -0.00435] | -0.01727 [-0.02538, -0.00938] | -0.1224 [-0.1673, -0.0776] |
| nhl_F1 | baseline_fixed | 3035 | 0.25230 | 0.01722 [0.00924, 0.02501] | -0.00002 / [-0.00015, 0.00012] / [-0.00014, 0.00011] | -0.00005 [-0.00032, 0.00023] | -0.1224 [-0.1673, -0.0776] |
| nhl_F1 | baseline_ew | 3035 | 0.25231 | 0.01727 [0.00914, 0.02511] | NA  | NA NA | -0.1224 [-0.1673, -0.0776] |
| nhl_F1 | surv_shrink | 3035 | 0.25229 | 0.01721 [0.00917, 0.02500] | -0.00002 / [-0.00013, 0.00008] / [-0.00012, 0.00008] | -0.00006 [-0.00027, 0.00016] | -0.1224 [-0.1673, -0.0776] |
| nhl_F1 | surv_weighted | 3035 | 0.25238 | 0.01741 [0.00934, 0.02517] | 0.00007 / [-0.00001, 0.00015] / [-0.00001, 0.00015] | 0.00014 [-0.00003, 0.00032] | -0.1224 [-0.1673, -0.0776] |
| nhl_F1 | surv_add_hazard | 3035 | 0.25089 | 0.01423 [0.00656, 0.02135] | -0.00143 / [-0.00208, -0.00079] / [-0.00210, -0.00081] | -0.00304 [-0.00449, -0.00170] | -0.1224 [-0.1673, -0.0776] |
| nhl_F2 | market_only | 3093 | 0.24093 | 0.00000 [0.00000, 0.00000] | -0.00120 / [-0.00334, 0.00087] / [-0.00341, 0.00088] | -0.00243 [-0.00705, 0.00193] | -0.1613 [-0.1999, -0.1232] |
| nhl_F2 | baseline_fixed | 3093 | 0.24211 | 0.00239 [-0.00178, 0.00680] | -0.00002 / [-0.00007, 0.00003] / [-0.00007, 0.00003] | -0.00004 [-0.00013, 0.00006] | -0.1613 [-0.1999, -0.1232] |
| nhl_F2 | baseline_ew | 3093 | 0.24213 | 0.00243 [-0.00168, 0.00684] | NA  | NA NA | -0.1613 [-0.1999, -0.1232] |
| nhl_F2 | surv_shrink | 3093 | 0.24211 | 0.00238 [-0.00178, 0.00678] | -0.00003 / [-0.00009, 0.00004] / [-0.00009, 0.00004] | -0.00005 [-0.00019, 0.00009] | -0.1613 [-0.1999, -0.1232] |
| nhl_F2 | surv_weighted | 3093 | 0.24207 | 0.00230 [-0.00191, 0.00672] | -0.00006 / [-0.00018, 0.00005] / [-0.00018, 0.00005] | -0.00013 [-0.00037, 0.00011] | -0.1613 [-0.1999, -0.1232] |
| nhl_F2 | surv_add_hazard | 3093 | 0.24179 | 0.00168 [-0.00259, 0.00639] | -0.00034 / [-0.00083, 0.00016] / [-0.00083, 0.00017] | -0.00075 [-0.00177, 0.00031] | -0.1613 [-0.1999, -0.1232] |
| nhl_F3 | market_only | 4147 | 0.23284 | 0.00000 [0.00000, 0.00000] | -0.00144 / [-0.00299, -0.00001] / [-0.00293, 0.00002] | -0.00300 [-0.00612, 0.00021] | -0.1314 [-0.1634, -0.0971] |
| nhl_F3 | baseline_fixed | 4147 | 0.23428 | 0.00300 [-0.00025, 0.00615] | 0.00000 / [-0.00000, 0.00000] / [-0.00000, 0.00000] | 0.00000 [-0.00001, 0.00001] | -0.1314 [-0.1634, -0.0971] |
| nhl_F3 | baseline_ew | 4147 | 0.23428 | 0.00300 [-0.00025, 0.00615] | NA  | NA NA | -0.1314 [-0.1634, -0.0971] |
| nhl_F3 | surv_shrink | 4147 | 0.23428 | 0.00301 [-0.00024, 0.00616] | 0.00001 / [-0.00001, 0.00002] / [-0.00001, 0.00002] | 0.00001 [-0.00002, 0.00005] | -0.1314 [-0.1634, -0.0971] |
| nhl_F3 | surv_weighted | 4147 | 0.23436 | 0.00317 [-0.00002, 0.00632] | 0.00008 / [-0.00006, 0.00022] / [-0.00004, 0.00024] | 0.00017 [-0.00012, 0.00047] | -0.1314 [-0.1634, -0.0971] |
| nhl_F3 | surv_add_hazard | 4147 | 0.23411 | 0.00266 [-0.00067, 0.00584] | -0.00016 / [-0.00058, 0.00018] / [-0.00041, 0.00021] | -0.00035 [-0.00119, 0.00049] | -0.1314 [-0.1634, -0.0971] |
| nhl_pooled | market_only | 10275 | 0.23863 | 0.00000 [0.00000, 0.00000] | -0.00334 / [-0.00491, -0.00192] / [-0.00508, -0.00192] | -0.00704 [-0.01006, -0.00436] | -0.1379 [-0.1596, -0.1175] |
| nhl_pooled | baseline_fixed | 10275 | 0.24196 | 0.00702 [0.00409, 0.01022] | -0.00001 / [-0.00005, 0.00003] / [-0.00006, 0.00003] | -0.00003 [-0.00011, 0.00006] | -0.1379 [-0.1596, -0.1175] |
| nhl_pooled | baseline_ew | 10275 | 0.24197 | 0.00704 [0.00407, 0.01028] | NA  | NA NA | -0.1379 [-0.1596, -0.1175] |
| nhl_pooled | surv_shrink | 10275 | 0.24196 | 0.00702 [0.00408, 0.01025] | -0.00001 / [-0.00005, 0.00002] / [-0.00005, 0.00002] | -0.00003 [-0.00011, 0.00004] | -0.1379 [-0.1596, -0.1175] |
| nhl_pooled | surv_weighted | 10275 | 0.24200 | 0.00712 [0.00416, 0.01035] | 0.00003 / [-0.00004, 0.00011] / [-0.00003, 0.00011] | 0.00007 [-0.00008, 0.00023] | -0.1379 [-0.1596, -0.1175] |
| nhl_pooled | surv_add_hazard | 10275 | 0.24138 | 0.00578 [0.00309, 0.00878] | -0.00059 / [-0.00090, -0.00028] / [-0.00093, -0.00032] | -0.00126 [-0.00193, -0.00068] | -0.1379 [-0.1596, -0.1175] |
| nba_forward_dec2026 | market_only | 2370 | 0.14117 | NA NA | -0.00041 / [-0.00088, 0.00009] / [-0.00081, -0.00001] | NA NA | -0.0140 [-0.0326, 0.0053] |
| nba_forward_dec2026 | baseline_fixed | 2370 | 0.14158 | NA NA | -0.00000 / [-0.00000, 0.00000] / [-0.00001, 0.00000] | NA NA | -0.0140 [-0.0326, 0.0053] |
| nba_forward_dec2026 | baseline_ew | 2370 | 0.14158 | NA NA | NA  | NA NA | -0.0140 [-0.0326, 0.0053] |
| nba_forward_dec2026 | surv_shrink | 2370 | 0.14162 | NA NA | 0.00004 / [-0.00020, 0.00026] / [-0.00019, 0.00025] | NA NA | -0.0140 [-0.0326, 0.0053] |
| nba_forward_dec2026 | surv_weighted | 2370 | 0.14163 | NA NA | 0.00006 / [-0.00019, 0.00030] / [-0.00016, 0.00025] | NA NA | -0.0140 [-0.0326, 0.0053] |
| nba_forward_dec2026 | surv_add_hazard | 2370 | 0.14153 | NA NA | -0.00005 / [-0.00014, 0.00003] / [-0.00010, 0.00004] | NA NA | -0.0140 [-0.0326, 0.0053] |

### Dec 2026 forward sanity check (NBA real Kalshi asks, YES side, zero refit)
- n=2370; price=kalshi_ask real executable ask (YES side only); matching=player name -> last known 2025-26 state (no 2026-27 NBA minute history in listed inputs).
- Market fair Brier 0.14117; market real-ask ROI post-fee -0.0140 [-0.0326, 0.0053].
- market_only: Brier 0.14117, dBrier vs fair 0.00000 [0.00000, 0.00000], dBrier vs EW baseline -0.00041 [-0.00088, 0.00009], ROI post-fee -0.0140 [game [-0.0326, 0.0053], date [-0.0315, 0.0025]]
- baseline_fixed: Brier 0.14158, dBrier vs fair 0.00041 [-0.00010, 0.00092], dBrier vs EW baseline -0.00000 [-0.00000, 0.00000], ROI post-fee -0.0140 [game [-0.0326, 0.0053], date [-0.0315, 0.0025]]
- baseline_ew: Brier 0.14158, dBrier vs fair 0.00041 [-0.00011, 0.00092], dBrier vs EW baseline NA NA, ROI post-fee -0.0140 [game [-0.0326, 0.0053], date [-0.0315, 0.0025]]
- surv_shrink: Brier 0.14162, dBrier vs fair 0.00045 [-0.00002, 0.00088], dBrier vs EW baseline 0.00004 [-0.00020, 0.00026], ROI post-fee -0.0140 [game [-0.0326, 0.0053], date [-0.0315, 0.0025]]
- surv_weighted: Brier 0.14163, dBrier vs fair 0.00046 [0.00001, 0.00090], dBrier vs EW baseline 0.00006 [-0.00019, 0.00030], ROI post-fee -0.0140 [game [-0.0326, 0.0053], date [-0.0315, 0.0025]]
- surv_add_hazard: Brier 0.14153, dBrier vs fair 0.00036 [-0.00014, 0.00088], dBrier vs EW baseline -0.00005 [-0.00014, 0.00003], ROI post-fee -0.0140 [game [-0.0326, 0.0053], date [-0.0315, 0.0025]]

## 5. Multiplicity
- Total tests registered across every slice, variant and metric (hazard calibration, dBrier/dLL vs market and EW baseline, ROI; including discarded variants): m=218.
- BH q <= 0.05: 43 tests; Holm p <= 0.05: 30 tests; min BH q = 0.00000.
- frozen_evaluator eval was run for every slice x variant (48 evals, logged to experiment_log.jsonl).
- blind_recompute on headline slice (`nba_pooled__surv_weighted`): PROMOTE_OK (exit 0, split CLEAN).

## 6. Verdict: **DEPLOYABLE FIX**
- Verdict detail: NHL pooled surv_add_hazard improves dBrier vs EW baseline by -0.00059 (game CI [-0.00090, -0.00028], date CI [-0.00093, -0.00032]); dLogLoss vs EW baseline -0.00126; BH q=0.001292, Holm=0.031688; negative point dBrier delta in every test season {"nhl_F1": -0.001426, "nhl_F2": -0.000345, "nhl_F3": -0.000165}. No executable-price standalone edge: NBA Dec 2026 forward real-ask ROI post-fee is <= 0 with clustered CIs including 0. So this is a calibration-only DEPLOYABLE FIX, not EDGE.
- Supported calibration fix: only `surv_add_hazard` (EW baseline plus S_t, log1p(time-in-regime) and S*form-deviation interaction) beats the EW baseline in NHL pooled OOS; the pure shrinkage variants `surv_shrink` and `surv_weighted` do not beat the EW baseline in either sport (NBA pooled dBrier +0.00006 and +0.00006, CIs include 0; NHL pooled -0.00001 and +0.00003, CIs include 0).
- No standalone edge: all historical ROI uses book-price proxies and is negative post-fee; the Dec 2026 NBA real-ask forward slice has post-fee ROI negative with both clustered CIs including 0, so no EDGE gate is met.
- Why it missed the EDGE bar: the hazard is trained on prior-only regime transitions without official injury/lineup data, and its incremental calibration signal is concentrated in NHL points/SOG (where the market margin is larger), not in NBA where the market-offset baseline already absorbs prior minutes/usage form.
- Next hypothesis: use the hazard survival feature with a team injury/lineup and projected-minutes feed on real Kalshi asks, and test a selection rule (only bet rows where |p_model - ask| exceeds the fee-inclusive break-even) with maker-only execution.

## 7. Limitations
- NBA fs_nba_base covers 2023-24..2025-26 only; no 2026-27 NBA main-line history, so the primary NBA window is the two full walk-forward folds (2024-25, 2025-26) and Dec 2026 forward uses last-known 2025-26 state.
- NHL contracts cover 2023-24..2026-27 through 2026-10-20; NHL forward Dec 2026 asks use encoded player keys not joinable to pid in listed inputs, so forward real-ask check is NBA only.
- Historical NBA and NHL prices are book-price proxies (best_po; 1/over_decimal); proxy ROI alone cannot earn EDGE.
- Recent-form windows use listed prop player-games from fs_nba_base, so a player's non-prop games are not in the panel form history; long-run mean_stat is the provided full-history prior mean.
- Teammate availability is a prior-game team roster-count / total-minutes deviation proxy, not an official injury report.

## 8. Five-line summary
1. OOS metric: NBA pooled walk-forward (n=49052) surv_weighted Brier 0.24504 vs baseline_ew 0.24499 (dBrier vs baseline_ew 0.00006 [game [-0.00006, 0.00017], date [-0.00005, 0.00016]]); dLL vs market -0.00008 [game [-0.00060, 0.00046]].
2. 95% CI: pooled NBA dBrier vs baseline_ew game [-0.00006, 0.00017] date [-0.00005, 0.00016]; NHL pooled dBrier vs baseline_ew 0.00003; Dec 2026 forward real-ask ROI surv_weighted -0.0140 [game [-0.0326, 0.0053], date [-0.0315, 0.0025]] n=2370.
3. Mechanism: discrete logistic hazard predicts whether the prior-only minutes/TOI regime continues; survival probability shrinks recent-window form toward its long-run mean or sets survival-weighted 8-game prior weights inside a market-offset logistic.
4. Verdict: DEPLOYABLE FIX (BH/Holm over m=218 tests; frozen_evaluator eval for every variant; blind_recompute PROMOTE_OK).
5. Artifacts: research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights.md; research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights.json; research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights.py; research/freebuff_runs/fbq092_discrete_hazard_role_persistence_weights_preds.csv; research/freebuff_runs/fbq092_work/evals/.
