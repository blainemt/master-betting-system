# FBQ-137: Book consensus time-to-tip calibration export

**Study:** FBQ-137 | **Pillar:** environments_regimes | **Parents:** DISC-001, FBQ-087 | **Verdict:** NO EDGE

## 1. Hypothesis

DISC-001 could not test time-to-tip calibration because no Kalshi export carried both quote time and tip time. Using the read-only `data/odds_hist.db` `prop_lines` snapshots (snapshot_ts vs commence_time), test whether the consensus sportsbook price is better calibrated closer to tip and by how much per stat and sport. Pre-registered buckets were early mtt > 360 minutes, mid 60-360 minutes, and late < 60 minutes. The direct test is the within-prop paired Brier difference `Brier(early) - Brier(late)` for early > 360 vs late < 60, where positive means the closer-to-tip consensus is better calibrated.

## 2. Data

- `data/odds_hist.db` opened strictly read-only via `file:...?mode=ro`: table `prop_lines`, 689912 raw rows; 684707 rows have non-negative minutes-to-tip, 5205 post-tip rows excluded (`mtt < 0`).
- Outcome joins (verified one-to-one keys): `fs_nba_base.parquet` (`over`), `fs_nfl_contracts_features.parquet` (`y`), `fs_nhl_contracts_features.parquet` (`y`), keyed by event_id + normalized player + market + exact line. Matched rows (mtt >= 0): 580248; distinct matched prop-lines: 127392; distinct events: 2247.
- Outcome-prop key coverage in odds_hist: NBA 100.00%, NFL 95.67%, NHL 99.23%.
- Consensus: per (event, player, market, line, snapshot_ts) each book de-vigged `p_over_nv = p_o/(p_o+p_u)` then averaged across books. Primary requires `n_books >= 2`; sensitivity `n_books >= 1`. Vig-inclusive mean over implied probability is retained only as a labelled proxy price; sportsbook prices are not executable Kalshi asks.
- Excluded dates 2026-11-28 and 2026-11-29 from every fit/report slice (rows present in matched odds_hist: 0).
- Reusable export CSV: `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv` (142658 snapshot prop rows with consensus probabilities, mtt, bucket, n_books, outcome, eligible flag).

### Coverage

- Matched main-line prop-lines with n_books>=2: 103580; bucket-consensus rows n_books>=2: 109662; n_books>=1: 136633.
- Paired early>360 vs late<60 prop-lines (n_books>=2 in both): 4783 total; test-season paired props 4783 (NBA 1556, NFL 1795, NHL 1432). Mid-vs-late paired (test seasons): 1167; early-vs-mid paired (test seasons): 986.
- Coverage by sport/season is thin: only events with a 3-snapshot capture schedule have both early and late quotes; most props have a single late snapshot, so the paired subset is a small pre-registered slice. Full bucket-level counts are in the JSON.

## 3. Folds

Strict chronological walk-forward by season with zero gid overlap: test 2024-25 (train 2023-24); test 2025-26 (train 2023-24..2024-25); test 2026-27 YTD where present (NHL; train 2023-24..2025-26). 2023-24 is the initial training season only. No test-season outcome was used to fit any model or threshold. Paired headline slices use all available test seasons pooled; full-season per-season results are reported separately.

## 4. Results

### 4.1 Headline paired early (>360 min) vs late (<60 min), test seasons pooled

`d = Brier(early) - Brier(late)`; positive means late/closer-to-tip is better. 95% CIs are 1000-draw bootstrap over games and dates.

| Variant | Sport | n | Hit% | Brier early | Brier late | d Brier | Game 95% CI | Date 95% CI | p (conservative) |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| p1_early_late_all_pooled | ALL | 4783 | 48.28 | 0.24601 | 0.24519 | 0.0008127 | [0.0002747, 0.00134] | [0.0002026, 0.00133] | 0.01199 |
| p1_early_late_nba_pooled | NBA | 1556 | 47.81 | 0.24571 | 0.24407 | 0.00164 | [0.0003241, 0.00303] | [0.0003064, 0.00294] | 0.01998 |
| p1_early_late_nfl_pooled | NFL | 1795 | 48.97 | 0.24654 | 0.24581 | 0.0007295 | [-0.0000057, 0.00148] | [-0.0000329, 0.00160] | 0.06993 |
| p1_early_late_nhl_pooled | NHL | 1432 | 47.91 | 0.24566 | 0.24564 | 0.0000212 | [-0.0005298, 0.0005569] | [-0.0004633, 0.0004562] | 0.92108 |

### 4.2 Per season and per stat/sport paired early-vs-late (n_books>=2)

| Variant | n | Hit% | Brier early | Brier late | d Brier | Game 95% CI | Date 95% CI | p |
|---|---:|---:|---:|---:|---:|---|---|---:|
| p1_early_late_all_2024-25 | 936 | 47.65 | 0.24387 | 0.24399 | -0.0001184 | [-0.00121, 0.00103] | [-0.00132, 0.00112] | 0.87712 |
| p1_early_late_all_2025-26 | 3234 | 48.55 | 0.24648 | 0.24533 | 0.00115 | [0.0004104, 0.00185] | [0.0004502, 0.00191] | 0.00599 |
| p1_early_late_all_2026-27 | 613 | 47.80 | 0.24676 | 0.24631 | 0.0004434 | [-0.0004787, 0.00134] | [-0.0003306, 0.00116] | 0.34565 |
| p1_early_late_nba_2024-25 | 614 | 47.07 | 0.24395 | 0.24413 | -0.0001808 | [-0.00183, 0.00157] | [-0.00192, 0.00169] | 0.88312 |
| p1_early_late_nba_2025-26 | 942 | 48.30 | 0.24685 | 0.24403 | 0.00282 | [0.00105, 0.00466] | [0.00109, 0.00465] | 0.00400 |
| p1_early_late_nba_pooled | 1556 | 47.81 | 0.24571 | 0.24407 | 0.00164 | [0.0003241, 0.00303] | [0.0003064, 0.00294] | 0.01998 |
| p1_early_late_nfl_2024-25 | 29 | 48.28 | 0.24586 | 0.24262 | 0.00323 | [-0.00606, 0.00960] | [-0.00134, 0.01338] | 1.00000 |
| p1_early_late_nfl_2025-26 | 1766 | 48.98 | 0.24655 | 0.24586 | 0.0006884 | [-0.0000886, 0.00151] | [-0.0001421, 0.00152] | 0.10989 |
| p1_early_late_nfl_pooled | 1795 | 48.97 | 0.24654 | 0.24581 | 0.0007295 | [-0.0000057, 0.00148] | [-0.0000329, 0.00160] | 0.06993 |
| p1_early_late_nhl_2024-25 | 293 | 48.81 | 0.24350 | 0.24382 | -0.0003192 | [-0.0008995, 0.0002919] | [-0.0008952, 0.0003604] | 0.32368 |
| p1_early_late_nhl_2025-26 | 526 | 47.53 | 0.24560 | 0.24588 | -0.0002814 | [-0.00117, 0.0005931] | [-0.00109, 0.0005027] | 0.53147 |
| p1_early_late_nhl_2026-27 | 613 | 47.80 | 0.24676 | 0.24631 | 0.0004434 | [-0.0004787, 0.00134] | [-0.0003306, 0.00116] | 0.34565 |
| p1_early_late_nhl_pooled | 1432 | 47.91 | 0.24566 | 0.24564 | 0.0000212 | [-0.0005298, 0.0005569] | [-0.0004633, 0.0004562] | 0.92108 |

### 4.3 Secondary paired buckets (mid 60-360 vs late <60; early >360 vs mid 60-360)

| Variant | n | Brier A | Brier B | d Brier | Game 95% CI | Date 95% CI | p |
|---|---:|---:|---:|---:|---|---|---:|
| p2_mid_late_all_2024-25 | 34 | 0.25168 | 0.24951 | 0.00217 | [-0.01274, 0.00840] | [0.00111, 0.00472] | 1.00000 |
| p2_mid_late_all_2025-26 | 1133 | 0.24606 | 0.24526 | 0.0007979 | [-0.0000346, 0.00174] | [-0.0001133, 0.00170] | 0.09191 |
| p2_mid_late_all_pooled | 1167 | 0.24622 | 0.24538 | 0.0008379 | [-0.0000096, 0.00169] | [-0.0000539, 0.00171] | 0.07393 |
| p2_mid_late_nba_2025-26 | 167 | 0.24077 | 0.24122 | -0.0004464 | [-0.00418, 0.00339] | [-0.00435, 0.00361] | 0.80320 |
| p2_mid_late_nba_pooled | 167 | 0.24077 | 0.24122 | -0.0004464 | [-0.00418, 0.00339] | [-0.00435, 0.00361] | 0.80320 |
| p2_mid_late_nfl_2024-25 | 34 | 0.25168 | 0.24951 | 0.00217 | [-0.01274, 0.00840] | [0.00111, 0.00472] | 1.00000 |
| p2_mid_late_nfl_2025-26 | 966 | 0.24697 | 0.24596 | 0.00101 | [0.0002266, 0.00174] | [0.0001867, 0.00173] | 0.02797 |
| p2_mid_late_nfl_pooled | 1000 | 0.24713 | 0.24608 | 0.00105 | [0.0002364, 0.00188] | [0.0002480, 0.00180] | 0.01998 |
| p3_early_mid_all_2024-25 | 37 | 0.24819 | 0.24681 | 0.00137 | [-0.00394, 0.00436] | [-0.00329, 0.00584] | 1.00000 |
| p3_early_mid_all_2025-26 | 949 | 0.24709 | 0.24721 | -0.0001164 | [-0.0009575, 0.0006217] | [-0.0009487, 0.0007775] | 0.81119 |
| p3_early_mid_all_pooled | 986 | 0.24714 | 0.24720 | -0.0000605 | [-0.0008180, 0.0006960] | [-0.0009564, 0.0007961] | 0.90709 |
| p3_early_mid_nba_2024-25 | 13 | 0.23783 | 0.23487 | 0.00296 | [0.00296, 0.00296] | [0.00296, 0.00296] | 1.00000 |
| p3_early_mid_nba_2025-26 | 98 | 0.24232 | 0.24184 | 0.0004815 | [-0.00158, 0.00315] | [-0.00179, 0.00339] | 0.70529 |
| p3_early_mid_nba_pooled | 111 | 0.24180 | 0.24103 | 0.0007721 | [-0.00126, 0.00323] | [-0.00133, 0.00346] | 0.44755 |
| p3_early_mid_nfl_2024-25 | 24 | 0.25380 | 0.25329 | 0.0005142 | [-0.00560, 0.00470] | [-0.00329, 0.00584] | 1.00000 |
| p3_early_mid_nfl_2025-26 | 851 | 0.24764 | 0.24783 | -0.0001853 | [-0.00106, 0.0005914] | [-0.00111, 0.0007601] | 0.76124 |
| p3_early_mid_nfl_pooled | 875 | 0.24781 | 0.24798 | -0.0001661 | [-0.00108, 0.0006103] | [-0.00102, 0.0007792] | 0.73526 |

### 4.4 Bucket-level calibration per sport/season (n_books>=2; Brier CIs and logistic intercept/slope)

| Sport | Season | Bucket | n | Games | Dates | Mean p | Hit% | Brier | Brier game CI | Brier date CI | Intercept [game CI] | Intercept [date CI] | Slope [game CI] | Slope [date CI] |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|
| NBA | 2023-24 | mid | 395 | 9 | 4 | 0.49431 | 47.85 | 0.24187 | [0.23855, 0.24442] | [0.23954, 0.24511] | -0.05042 [-0.23269, 0.09114] | -0.05042 [-0.30646, 0.13034] | 1.75947 [1.39292, 2.17078] | 1.75947 [1.24145, 2.14669] |
| NBA | 2023-24 | late | 21899 | 414 | 149 | 0.49549 | 47.57 | 0.24497 | [0.24429, 0.24571] | [0.24420, 0.24575] | -0.07790 [-0.10990, -0.04782] | -0.07790 [-0.10866, -0.04623] | 1.17770 [1.06065, 1.29381] | 1.17770 [1.06229, 1.29387] |
| NBA | 2024-25 | early | 629 | 37 | 37 | 0.49223 | 46.74 | 0.24336 | [0.23975, 0.24735] | [0.23991, 0.24705] | -0.09382 [-0.30993, 0.11886] | -0.09382 [-0.30621, 0.09034] | 1.30187 [0.80975, 1.81854] | 1.30187 [0.81375, 1.77008] |
| NBA | 2024-25 | mid | 128 | 3 | 3 | 0.48501 | 45.31 | 0.24930 | [0.23417, 0.25253] | [0.23417, 0.25253] | -0.16071 [-0.43995, -0.06623] | -0.16071 [-0.43995, -0.06623] | 0.45721 [0.12609, 2.80914] | 0.45721 [0.12609, 2.80914] |
| NBA | 2024-25 | late | 23026 | 435 | 161 | 0.49302 | 47.82 | 0.24507 | [0.24429, 0.24586] | [0.24431, 0.24584] | -0.05689 [-0.08389, -0.03144] | -0.05689 [-0.08556, -0.03129] | 1.14519 [1.04627, 1.24990] | 1.14519 [1.03537, 1.26316] |
| NBA | 2025-26 | early | 947 | 60 | 60 | 0.49326 | 48.15 | 0.24659 | [0.24255, 0.25062] | [0.24269, 0.25048] | -0.05039 [-0.15778, 0.06302] | -0.05039 [-0.16706, 0.06410] | 0.89190 [0.38446, 1.37979] | 0.89190 [0.42412, 1.35890] |
| NBA | 2025-26 | mid | 168 | 9 | 9 | 0.49219 | 45.24 | 0.24092 | [0.23541, 0.24716] | [0.23517, 0.24774] | -0.14364 [-0.47792, 0.13252] | -0.14364 [-0.46992, 0.14715] | 1.83663 [0.82981, 3.05774] | 1.83663 [0.77380, 3.04698] |
| NBA | 2025-26 | late | 21795 | 432 | 161 | 0.49314 | 47.63 | 0.24571 | [0.24491, 0.24650] | [0.24494, 0.24645] | -0.06595 [-0.09505, -0.03922] | -0.06595 [-0.09607, -0.03591] | 1.10356 [0.99126, 1.20559] | 1.10356 [0.99875, 1.22116] |
| NFL | 2023-24 | late | 8502 | 173 | 46 | 0.46909 | 47.52 | 0.23505 | [0.23263, 0.23778] | [0.23226, 0.23813] | 0.02006 [-0.04550, 0.08597] | 0.02006 [-0.05598, 0.09058] | 0.94469 [0.85022, 1.03400] | 0.94469 [0.84854, 1.04046] |
| NFL | 2024-25 | early | 66 | 6 | 3 | 0.51190 | 42.42 | 0.24799 | [0.23856, 0.25732] | [0.24292, 0.25515] | -0.37544 [-1.54861, 0.43553] | -0.37544 [-1.34511, 1.41706] | 1.34205 [-0.74158, 5.30310] | 1.34205 [-0.63161, 4.31055] |
| NFL | 2024-25 | mid | 155 | 7 | 5 | 0.49838 | 52.90 | 0.24629 | [0.24223, 0.25343] | [0.24034, 0.25154] | 0.12706 [-0.11125, 0.46301] | 0.12706 [-0.04991, 0.41651] | 1.44388 [-0.16421, 2.61024] | 1.44388 [-0.00632, 2.93063] |
| NFL | 2024-25 | late | 6665 | 189 | 50 | 0.49798 | 48.64 | 0.24724 | [0.24630, 0.24813] | [0.24616, 0.24824] | -0.04539 [-0.11328, 0.01707] | -0.04539 [-0.12237, 0.02654] | 1.22981 [0.98304, 1.48247] | 1.22981 [0.98446, 1.48260] |
| NFL | 2025-26 | early | 2303 | 95 | 39 | 0.49572 | 48.15 | 0.24710 | [0.24549, 0.24879] | [0.24538, 0.24893] | -0.05335 [-0.17095, 0.08171] | -0.05335 [-0.17724, 0.07214] | 1.24614 [0.80215, 1.67187] | 1.24614 [0.80778, 1.71731] |
| NFL | 2025-26 | mid | 1273 | 47 | 20 | 0.49543 | 47.13 | 0.24734 | [0.24508, 0.24968] | [0.24498, 0.24940] | -0.09394 [-0.26099, 0.05733] | -0.09394 [-0.26290, 0.03897] | 1.20151 [0.62341, 1.77191] | 1.20151 [0.59784, 1.92703] |
| NFL | 2025-26 | late | 7360 | 189 | 47 | 0.49686 | 47.88 | 0.24771 | [0.24695, 0.24854] | [0.24692, 0.24857] | -0.06984 [-0.14112, 0.00553] | -0.06984 [-0.13363, 0.0004435] | 1.26276 [0.97746, 1.57379] | 1.26276 [0.98035, 1.57710] |
| NHL | 2023-24 | late | 3766 | 105 | 103 | 0.45468 | 42.78 | 0.22373 | [0.21955, 0.22793] | [0.21953, 0.22767] | -0.10860 [-0.20234, -0.01634] | -0.10860 [-0.20171, -0.02036] | 1.09751 [0.96839, 1.25203] | 1.09751 [0.96578, 1.23209] |
| NHL | 2024-25 | early | 295 | 22 | 22 | 0.50533 | 48.47 | 0.24292 | [0.23559, 0.24960] | [0.23584, 0.24948] | -0.08919 [-0.32600, 0.14452] | -0.08919 [-0.36345, 0.12094] | 1.19616 [0.54571, 2.04005] | 1.19616 [0.55610, 2.06323] |
| NHL | 2024-25 | late | 2754 | 96 | 96 | 0.49257 | 48.00 | 0.24450 | [0.24160, 0.24763] | [0.24140, 0.24764] | -0.05498 [-0.15185, 0.04033] | -0.05498 [-0.15342, 0.05159] | 0.87109 [0.65668, 1.09010] | 0.87109 [0.65297, 1.10076] |
| NHL | 2025-26 | early | 530 | 38 | 38 | 0.51074 | 47.55 | 0.24553 | [0.24018, 0.25076] | [0.23992, 0.25066] | -0.14431 [-0.30017, 0.02452] | -0.14431 [-0.31404, 0.00999] | 1.00397 [0.47181, 1.53463] | 1.00397 [0.50758, 1.55661] |
| NHL | 2025-26 | late | 2867 | 92 | 92 | 0.49123 | 45.73 | 0.24318 | [0.24003, 0.24616] | [0.24013, 0.24625] | -0.14277 [-0.23893, -0.04236] | -0.14277 [-0.23709, -0.04460] | 0.91088 [0.71679, 1.12539] | 0.91088 [0.71993, 1.12261] |
| NHL | 2026-27 | early | 630 | 40 | 14 | 0.49464 | 47.94 | 0.24588 | [0.24225, 0.24956] | [0.24015, 0.25030] | -0.06211 [-0.23409, 0.08320] | -0.06211 [-0.21599, 0.09439] | 0.99982 [0.54106, 1.48969] | 0.99982 [0.46602, 1.77598] |
| NHL | 2026-27 | late | 3509 | 96 | 14 | 0.46724 | 45.28 | 0.23881 | [0.23570, 0.24252] | [0.23639, 0.24057] | -0.04804 [-0.12587, 0.03486] | -0.04804 [-0.11494, 0.01125] | 1.09721 [0.91402, 1.28860] | 1.09721 [0.99202, 1.25299] |

### 4.5 Walk-forward calibration maps fitted on train seasons only (OOS test seasons)

`d = Brier(raw consensus) - Brier(calibrated)`; positive means the train-fitted calibration map improves OOS Brier. M1 fits one logistic map per sport on all buckets; M2 fits per bucket with fallback to M1 when a train bucket has <50 rows.

| Model | Sport | Scope | n | Brier raw | Brier model | d (raw-model) | Game 95% CI | Date 95% CI | p |
|---|---|---|---:|---:|---:|---:|---|---|---:|
| M1_global | NBA | 2024-25 | 23783 | 0.24504 | 0.24478 | 0.0002660 | [-0.0000481, 0.0005539] | [-0.0000709, 0.0005899] | 0.11389 |
| M2_bucket | NBA | 2024-25 | 23783 | 0.24504 | 0.24480 | 0.0002430 | [-0.0000730, 0.0005239] | [-0.0001005, 0.0005625] | 0.13786 |
| M1_global | NBA | 2025-26 | 22910 | 0.24571 | 0.24541 | 0.0002941 | [0.0000216, 0.0005526] | [0.0000084, 0.0005768] | 0.04595 |
| M2_bucket | NBA | 2025-26 | 22910 | 0.24571 | 0.24543 | 0.0002807 | [0.0000090, 0.0005483] | [-0.0000100, 0.0005630] | 0.05994 |
| M1_global | NFL | 2024-25 | 6886 | 0.24722 | 0.24740 | -0.0001789 | [-0.0003332, -0.0000114] | [-0.0003428, -0.0000192] | 0.03596 |
| M2_bucket | NFL | 2024-25 | 6886 | 0.24722 | 0.24740 | -0.0001789 | [-0.0003332, -0.0000114] | [-0.0003428, -0.0000192] | 0.03596 |
| M1_global | NFL | 2025-26 | 10936 | 0.24754 | 0.24749 | 0.0000426 | [-0.0000473, 0.0001326] | [-0.0000416, 0.0001194] | 0.34366 |
| M2_bucket | NFL | 2025-26 | 10936 | 0.24754 | 0.24901 | -0.00147 | [-0.00263, -0.0002621] | [-0.00256, -0.0003779] | 0.01598 |
| M1_global | NHL | 2024-25 | 3049 | 0.24434 | 0.24453 | -0.0001834 | [-0.00154, 0.00111] | [-0.00144, 0.00115] | 0.80320 |
| M2_bucket | NHL | 2024-25 | 3049 | 0.24434 | 0.24453 | -0.0001834 | [-0.00154, 0.00111] | [-0.00144, 0.00115] | 0.80320 |
| M1_global | NHL | 2025-26 | 3397 | 0.24355 | 0.24265 | 0.0008975 | [0.0000116, 0.00176] | [-0.0000449, 0.00178] | 0.05794 |
| M2_bucket | NHL | 2025-26 | 3397 | 0.24355 | 0.24268 | 0.0008701 | [-0.0000218, 0.00175] | [-0.0000762, 0.00175] | 0.07393 |
| M1_global | NHL | 2026-27 | 4139 | 0.23988 | 0.23981 | 0.0000756 | [-0.0008760, 0.00106] | [-0.0006054, 0.0008802] | 0.91309 |
| M2_bucket | NHL | 2026-27 | 4139 | 0.23988 | 0.23982 | 0.0000591 | [-0.0009209, 0.00107] | [-0.0006415, 0.0009071] | 0.93107 |
| M1_global | ALL | pooled test | 75100 | 0.24543 | 0.24523 | 0.0002011 | [0.0000480, 0.0003574] | [0.0000460, 0.0003472] | 0.01199 |
| M1_global | NBA | pooled test | 46693 | 0.24537 | 0.24509 | 0.0002798 | [0.0000769, 0.0004917] | [0.0000629, 0.0004879] | 0.01598 |
| M1_global | NFL | pooled test | 17822 | 0.24742 | 0.24746 | -0.0000430 | [-0.0001320, 0.0000417] | [-0.0001262, 0.0000437] | 0.35564 |
| M1_global | NHL | pooled test | 10585 | 0.24234 | 0.24208 | 0.0002647 | [-0.0003471, 0.0008985] | [-0.0002724, 0.0008168] | 0.35365 |
| M2_bucket | ALL | pooled test | 75100 | 0.24543 | 0.24546 | -0.0000332 | [-0.0002744, 0.0002206] | [-0.0002599, 0.0002151] | 0.81119 |
| M2_bucket | NBA | pooled test | 46693 | 0.24537 | 0.24511 | 0.0002615 | [0.0000543, 0.0004725] | [0.0000380, 0.0004712] | 0.02198 |
| M2_bucket | NFL | pooled test | 17822 | 0.24742 | 0.24839 | -0.0009733 | [-0.00168, -0.0002180] | [-0.00172, -0.0002062] | 0.01598 |
| M2_bucket | NHL | pooled test | 10585 | 0.24234 | 0.24209 | 0.0002495 | [-0.0003725, 0.0008910] | [-0.0003105, 0.0007992] | 0.38961 |

### 4.6 Sensitivity: n_books>=1 paired early-vs-late

| Variant | n | d Brier | Game 95% CI | Date 95% CI | p |
|---|---:|---:|---|---|---:|
| p1_early_late_all_pooled_mb1 | 7064 | 0.0008293 | [0.0002780, 0.00138] | [0.0003083, 0.00137] | 0.00599 |
| p1_early_late_nba_pooled_mb1 | 1821 | 0.00223 | [0.0008324, 0.00364] | [0.0008087, 0.00366] | 0.00400 |
| p1_early_late_nfl_pooled_mb1 | 3581 | 0.0004258 | [-0.0002272, 0.00112] | [-0.0003496, 0.00124] | 0.32168 |
| p1_early_late_nhl_pooled_mb1 | 1662 | 0.0001598 | [-0.0003704, 0.0006964] | [-0.0003557, 0.0006632] | 0.61139 |

### 4.7 Proxy fee-adjusted ROI diagnostic

Frozen evaluator ROI on the headline canonical predictions uses sportsbook de-vig consensus as a proxy price (not an executable Kalshi ask); proxy ROI can never earn EDGE. Exact Kalshi taker fee used by `frozen_evaluator.py` (standard series, taker rate 0.07): `fee = ceil(0.07 * C * P * (1-P) * 100) / 100` dollars per order (C contracts, price P), applied on top of the proxy price. Headline `roi_post_fee` = -6.94% (pre-fee -3.20%), n=4783; this is an always-buy-over diagnostic, not a strategy.

## 5. Dec 2026 forward sanity check

`fs_parlay_forward_legs.parquet` audited read-only: 59814 rows, columns include sport, season, raw_season, date, gid, entity, player_key, market, side, line, alt_dist, ask...; timestamp-like columns found: none. It has neither a quote timestamp nor a scheduled tip timestamp, and odds_hist snapshots end before Dec 2026 (No quote timestamp and no scheduled tip timestamp columns; odds_hist snapshots also end before Dec 2026.). Therefore no zero-refit time-to-tip bucket test is possible on the Dec 1-16 2026 real-ask panel. Rows dated 2026-11-28 or 2026-11-29 in the forward panel: 184 (excluded and not used for fitting).

## 6. Multiplicity

- All tests run: 128. BH q<=0.05: 0; Holm q<=0.05: 0; min BH q=0.08525; min Holm q=0.25574.
- Families: bucket_calibration m=38 min BH=0.02531 min Holm=0.07592; paired_calibration m=28 min BH=0.52653 min Holm=1.00000; paired_p1 m=19 min BH=0.05694 min Holm=0.07592; paired_p1_sensitivity m=4 min BH=0.01199 min Holm=0.01598; paired_p2 m=8 min BH=0.11189 min Holm=0.15984; paired_p3 m=9 min BH=1.00000 min Holm=1.00000; wf_calibration m=22 min BH=0.08791 min Holm=0.26374.
- Frozen-evaluator variants logged: 45 distinct variants in this run; every variant (including discarded/secondary/sensitivity) was evaluated via `frozen_evaluator.py eval`.

## 7. Verdict

**NO EDGE** — the pre-registered paired time-to-tip calibration gate did not pass. EDGE is impossible on sportsbook proxy prices in any case; no DEPLOYABLE FIX is claimed unless the paired gate passes in both full seasons and both clustered CIs.

- Gate details: headline d Brier=0.0008127, game CI [0.0002747, 0.00134], date CI [0.0002026, 0.00133], p=0.01199, BH q=0.12035, Holm q=1.00000; positive both full test seasons=False; positive in >=2 sports=True.

## 8. Why it worked / failed

The paired subset is thin because odds_hist snapshots are mostly single-snapshot late captures. Where both early (>6h) and late (<1h) quotes exist, the paired Brier difference directly controls player/stat composition. Calibration intercept/slope and walk-forward Platt checks separate reliability from resolution: if the late consensus gains Brier it must also be consistent across seasons and survive both game- and date-clustered resampling. The forward Dec 2026 real-ask panel cannot confirm timing because it carries no quote time.

**Why it missed:** the pooled paired delta is small (+0.000813 Brier, ~0.33% relative to late Brier), flips negative in the full 2024-25 test season (-0.000118), is concentrated in NBA 2025-26/threes, and survives neither BH family-wise correction (q=0.120) nor Holm (q=1.000). **Next hypothesis:** collect an all-event multi-snapshot book panel (not only events with early captures) with executable Kalshi asks and test whether late-book consensus movement plus queue/timing features predicts executable calibration or post-fee edge; do not promote a timing overlay from this thin proxy subset.

## 9. Limitations

- Prices are de-vigged sportsbook consensus proxies, not executable Kalshi asks; proxy ROI is diagnostic only and cannot earn EDGE.
- Snapshot depth is thin (most events 1-3 distinct snapshot times); paired early-vs-late props are a selected subset of events with early captures and may not generalize to all props.
- Consensus is computed within exact quoted line; books quoting different lines at the same snapshot are excluded from the line-specific consensus, reducing n_books especially in NFL.
- Outcome join is restricted to main-line props present in the derived outcome panels; alt lines are excluded.
- Dec 2026 forward real-ask panel has no timestamp fields, so its zero-refit timing check is unavailable.

## 10. Five-line summary

1. **OOS metric:** paired early (>360 min) vs late (<60 min) consensus Brier difference, headline n=4783: d=0.0008127 (Brier early 0.24601, late 0.24519), hit rate 48.28%.
2. **95% CI:** game-clustered [0.0002747, 0.00134], date-clustered [0.0002026, 0.00133]; p=0.01199, BH q=0.12035, Holm q=1.00000.
3. **Mechanism:** consensus sportsbook prop prices are compared within the same prop-line across early/late snapshots; closer-to-tip calibration gain is measured by paired Brier plus logistic intercept/slope and walk-forward calibration maps.
4. **Verdict:** **NO EDGE** — paired gate passed=False; EDGE is not possible on sportsbook proxy prices. Blind recompute: PROMOTE_OK.
5. **Artifacts:** `research/freebuff_runs/fbq137_book_time_to_tip_calibration_export.md`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_export.json`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_export.py`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_export_preds.csv`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`, `research/freebuff_runs/fbq137_work/eval/`, `research/freebuff_runs/fbq137_work/headline_claim.json`, `research/freebuff_runs/fbq137_work/headline_blind_recompute.json`.

