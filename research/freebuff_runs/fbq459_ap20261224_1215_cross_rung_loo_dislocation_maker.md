# FBQ-459 AP-2026-12-24-1215: Cross-Rung Leave-One-Out Ladder Dislocation & Uninformed-Flow Maker Positive-Selection Detector

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=False (B1_market F1=False F2=False; B1_main F1=False F2=False); F3 NCAAB ROI pass=False (n=0); F1/F2 tail bust pass=False (n=0 tests; not estimable because hist q in 0.42-0.55); |AS| reduction F1/F2 pass=False; F3 tail-bust descriptive only=True (n=2, accompanied by worse F3 Brier/logloss).
- **Multiplicity:** tests=158 (with p=158); BH<=0.05=49; Holm<=0.05=0; family BH<=0.05=51.
- **F3 coverage:** quote_time_log unique legs=64,984, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.

## 1. Data & Fixed Split
- Read-only inputs: `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl` (full 15+ ET dates), `fs_nba_base.parquet`, `fs_nhl_contracts_features.parquet`, `fs_nhl_dataset.parquet`, NBA/NHL box JSONs for DNP filter, `fbq404_work/shadow_sim.parquet` via `maker_fill_simulator.py`. No DB writes, no live/API/secrets/git push, no `translated_main_fair` rows.
- **Historical multi-season F1/F2 ladder panel:** `odds_hist.db` real-vig cross-book alt lines (devigged two-way median per line across books) for NBA PTS/AST/3PT and NHL PTS/SOG; ladders require >=3 distinct half-integer lines across books. Outcomes from `fs_nba_base` / `fs_nhl_*` (exact then normalised player match). Historical NCAAB game alt-line ladders are not present locally (only main closing lines), so F1/F2 OOS scoring of the LOO method is on the available real-vig prop ladders (the negative-control asset class); this is stated in limitations.
- **F3 Dec-2026:** real Kalshi `quote_time_log` ladders for KXNCAAMBTOTAL/SPREAD, KXNBATOTAL/SPREAD, KXNHLTOTAL/SPREAD and props KXNBA3PT/AST/PTS/REB + KXNHLPTS. Latest pre-tip snapshot per ticker (mtt 5-240 min) for signal; full snapshot sequence (mtt 2-2400) for prior-snapshot velocity and causal as-of maker features. Outcomes: NCAAB game + NBA/NHL props settled in `results.jsonl`; NBA/NHL game totals/spreads lack settled rows in `results.jsonl` (not scored, matching FBQ-457).
- Fixed folds: F1=`2023-24 -> 2024-25`; F2=`2023-24..2024-25 -> 2025-26`; F3=Dec-2026 real Kalshi asks (ET slate dates). Zero gid overlap across historical folds.

## 2. Method (Cross-Rung LOO Monotone-Convex Fair Curve)
- For each ladder snapshot (same game/series/team or player prefix), fit a strictly leave-one-rung-out monotone log-concave survival curve `log S(x)=a+b*x+0.5*c*x^2` (`b<=0`, `c<=0`) on all other rungs' real-vig mids, with `x=(line-line_min)/range` and curvature penalty `0.02*c^2` over a fixed grid. Held-out fair probability `p_loo`; dislocation `d = q_mid - p_loo` (positive=rich vs curve, negative=cheap). Only interior rungs (>=1 adjacent rung on each side) enter primary tests; edge extrapolations are excluded.
- **Velocity / uninformed-flow condition:** prior-snapshot own change `own_vel = q_t - q_prev`; adjacent-rung velocity `adj_vel` = mean of other rungs' `own_vel`; `adj_static = |adj_vel|<=0.01`; `single_rung_flow = own_vel - adj_vel`; cheap-side velocity `side_vel`; volume delta vs previous snapshot and single-rung volume spike (`vol_spike = vol_delta - adj_vol_delta`). Extra t2735u candidates stored/tested: `fit_rms`, `c_curv`, `b_slope`, `n_rungs`, `line_rel`, `vol_spike`, `model_disagree`, and arms conditioned on static-adjacent vs steam (|adj_vel|>0.01) and high/low single-rung volume spike.
- **Tests:** B=2000 cluster bootstrap (game `gid` and ET slate-date `sd`) 95% CIs; BH + Holm over all formal tests; family BH stored. Taker ROI uses real Kalshi yes/no asks, exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, spread<=0.05, DNP excluded. Maker uses `maker_fill_simulator.standardize_shadow_cache` + `cell_stats` on `fbq404_work/shadow_sim.parquet` (strict min ask <= L at bid and bid+1c, maker fee `ceil(0.0175*p*(1-p)*100)/100`) with as-of LOO features at latest snapshot <= `entry_ts`.

## 3. F1/F2 Historical Real-Vig OOS Results
Summary:
| fold | n_test_rungs | ladders | games | dates | mean|disl| | B1_market_brier | model_brier | B1_main_brier | B1_main_cov |
|---|---|---|---|---|---|---|---|---|---|
| F1 | 1524 | 1432 | 404 | 158 | 0.0192 | 0.24912 | 0.24916 | 0.24866 | 0.999 |
| F2 | 4397 | 3840 | 415 | 158 | 0.0199 | 0.24792 | 0.24808 | 0.24798 | 1.0 |

| id | n | games | dates | delta | CI | p | q_BH |
|---|---|---|---|---|---|---|---|
| HIST|F1|B1_market|brier|all_interior|gid | 1524 | 404 | 158 | 4e-05 | [-0.0012,0.0012] | 0.94753 | 0.98493 |
| HIST|F1|B1_market|brier|all_interior|date | 1524 | 404 | 158 | 4e-05 | [-0.0010,0.0011] | 0.94453 | 0.98493 |
| HIST|F1|B1_market|brier|alt_interior|gid | 565 | 280 | 137 | -0.00072 | [-0.0026,0.0012] | 0.44978 | 0.64604 |
| HIST|F1|B1_market|brier|high_disl|gid | 592 | 259 | 135 | 0.00083 | [-0.0020,0.0038] | 0.57571 | 0.7277 |
| HIST|F1|B1_market|logloss|all_interior|gid | 1524 | 404 | 158 | 9e-05 | [-0.0023,0.0024] | 0.90855 | 0.957 |
| HIST|F1|B1_market|logloss|all_interior|date | 1524 | 404 | 158 | 9e-05 | [-0.0021,0.0022] | 0.95752 | 0.98547 |
| HIST|F1|B1_market|logloss|alt_interior|gid | 565 | 280 | 137 | -0.00143 | [-0.0050,0.0026] | 0.45777 | 0.6516 |
| HIST|F1|B1_market|logloss|high_disl|gid | 592 | 259 | 135 | 0.0017 | [-0.0040,0.0076] | 0.57571 | 0.7277 |
| HIST|F1|B1_main|brier|all_interior|gid | 1523 | 404 | 158 | 0.00042 | [-0.0008,0.0017] | 0.53873 | 0.70288 |
| HIST|F1|B1_main|brier|all_interior|date | 1523 | 404 | 158 | 0.00042 | [-0.0009,0.0018] | 0.54873 | 0.70487 |
| HIST|F1|B1_main|brier|alt_interior|gid | 565 | 280 | 137 | 0.00034 | [-0.0016,0.0023] | 0.74163 | 0.82631 |
| HIST|F1|B1_main|brier|high_disl|gid | 591 | 259 | 135 | 0.0018 | [-0.0009,0.0048] | 0.2049 | 0.35189 |
| HIST|F1|B1_main|logloss|all_interior|gid | 1523 | 404 | 158 | 0.0009 | [-0.0017,0.0034] | 0.51974 | 0.69994 |
| HIST|F1|B1_main|logloss|all_interior|date | 1523 | 404 | 158 | 0.0009 | [-0.0017,0.0038] | 0.53073 | 0.70288 |
| HIST|F1|B1_main|logloss|alt_interior|gid | 565 | 280 | 137 | 0.00072 | [-0.0031,0.0046] | 0.73863 | 0.82631 |
| HIST|F1|B1_main|logloss|high_disl|gid | 591 | 259 | 135 | 0.00376 | [-0.0017,0.0096] | 0.2099 | 0.3566 |
| HIST|F2|B1_market|brier|all_interior|gid | 4397 | 415 | 158 | 0.00016 | [-0.0006,0.0009] | 0.70565 | 0.8198 |
| HIST|F2|B1_market|brier|all_interior|date | 4397 | 415 | 158 | 0.00016 | [-0.0007,0.0010] | 0.65367 | 0.80062 |
| HIST|F2|B1_market|brier|alt_interior|gid | 2085 | 410 | 156 | 8e-05 | [-0.0011,0.0012] | 0.86957 | 0.93463 |
| HIST|F2|B1_market|brier|high_disl|gid | 1838 | 405 | 156 | 0.00058 | [-0.0011,0.0024] | 0.50175 | 0.68936 |
| HIST|F2|B1_market|logloss|all_interior|gid | 4397 | 415 | 158 | 0.00033 | [-0.0012,0.0021] | 0.65367 | 0.80062 |
| HIST|F2|B1_market|logloss|all_interior|date | 4397 | 415 | 158 | 0.00033 | [-0.0013,0.0019] | 0.68066 | 0.8198 |
| HIST|F2|B1_market|logloss|alt_interior|gid | 2085 | 410 | 156 | 0.00016 | [-0.0021,0.0025] | 0.87856 | 0.93792 |
| HIST|F2|B1_market|logloss|high_disl|gid | 1838 | 405 | 156 | 0.00117 | [-0.0026,0.0046] | 0.54273 | 0.70288 |
| HIST|F2|B1_main|brier|all_interior|gid | 4396 | 415 | 158 | 0.00011 | [-0.0005,0.0007] | 0.70165 | 0.8198 |
| HIST|F2|B1_main|brier|all_interior|date | 4396 | 415 | 158 | 0.00011 | [-0.0005,0.0008] | 0.73863 | 0.82631 |
| HIST|F2|B1_main|brier|alt_interior|gid | 2084 | 410 | 156 | 0.00015 | [-0.0006,0.0008] | 0.69965 | 0.8198 |
| HIST|F2|B1_main|brier|high_disl|gid | 1838 | 405 | 156 | 0.00025 | [-0.0010,0.0016] | 0.69565 | 0.8198 |
| HIST|F2|B1_main|logloss|all_interior|gid | 4396 | 415 | 158 | 0.00023 | [-0.0010,0.0015] | 0.74263 | 0.82631 |
| HIST|F2|B1_main|logloss|all_interior|date | 4396 | 415 | 158 | 0.00023 | [-0.0011,0.0016] | 0.72764 | 0.82631 |
| HIST|F2|B1_main|logloss|alt_interior|gid | 2084 | 410 | 156 | 0.0003 | [-0.0012,0.0017] | 0.66467 | 0.80783 |
| HIST|F2|B1_main|logloss|high_disl|gid | 1838 | 405 | 156 | 0.00051 | [-0.0021,0.0030] | 0.69765 | 0.8198 |

## 4. F3 Dec-2026 Real Kalshi Ask Taker Arms
| id | sport | series | arm | cluster | n | games | dates | avg_px | hit | ROI | CI | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ROI|F3|NCAAB|ALL|BASE_NCAAB_YES_all_int|taker|gid | NCAAB | ALL | BASE_NCAAB_YES_all_int | gid | 9047 | 638 | 17 | 0.423 | 0.4116 | -0.059 | [-0.0931,-0.0243] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|BASE_NCAAB_YES_all_int|taker|sd | NCAAB | ALL | BASE_NCAAB_YES_all_int | sd | 9047 | 638 | 17 | 0.423 | 0.4116 | -0.059 | [-0.0942,-0.0053] | 0.03298 | 0.09475 |
| ROI|F3|NCAAB|ALL|BASE_NCAAB_alt_35_65_yes|taker|gid | NCAAB | ALL | BASE_NCAAB_alt_35_65_yes | gid | 774 | 428 | 17 | 0.5226 | 0.5284 | -0.0261 | [-0.1050,0.0492] | 0.52274 | 0.69994 |
| ROI|F3|NCAAB|ALL|BASE_NCAAB_alt_35_65_yes|taker|sd | NCAAB | ALL | BASE_NCAAB_alt_35_65_yes | sd | 774 | 428 | 17 | 0.5226 | 0.5284 | -0.0261 | [-0.0907,0.0370] | 0.44878 | 0.64604 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t02|taker|gid | NCAAB | ALL | LOO_cheap_both_t02 | gid | 4562 | 635 | 17 | 0.6517 | 0.6403 | -0.0402 | [-0.0618,-0.0199] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t02|taker|sd | NCAAB | ALL | LOO_cheap_both_t02 | sd | 4562 | 635 | 17 | 0.6517 | 0.6403 | -0.0402 | [-0.0580,-0.0238] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03|taker|gid | NCAAB | ALL | LOO_cheap_both_t03 | gid | 3324 | 633 | 17 | 0.682 | 0.6661 | -0.0448 | [-0.0699,-0.0215] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03|taker|sd | NCAAB | ALL | LOO_cheap_both_t03 | sd | 3324 | 633 | 17 | 0.682 | 0.6661 | -0.0448 | [-0.0655,-0.0268] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t05|taker|gid | NCAAB | ALL | LOO_cheap_both_t05 | gid | 1897 | 623 | 17 | 0.7274 | 0.7006 | -0.0553 | [-0.0831,-0.0263] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t05|taker|sd | NCAAB | ALL | LOO_cheap_both_t05 | sd | 1897 | 623 | 17 | 0.7274 | 0.7006 | -0.0553 | [-0.0752,-0.0299] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_band30_70|taker|gid | NCAAB | ALL | LOO_cheap_both_t03_band30_70 | gid | 1073 | 461 | 17 | 0.477 | 0.4585 | -0.0773 | [-0.1563,0.0057] | 0.07496 | 0.17165 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_band30_70|taker|sd | NCAAB | ALL | LOO_cheap_both_t03_band30_70 | sd | 1073 | 461 | 17 | 0.477 | 0.4585 | -0.0773 | [-0.1779,0.0165] | 0.10095 | 0.20714 |
| ROI|F3|NCAAB|ALL|LOO_cheap_yes_t03_35_65|taker|gid | NCAAB | ALL | LOO_cheap_yes_t03_35_65 | gid | 37 | 35 | 14 | 0.5659 | 0.4595 | -0.2159 | [-0.4721,0.0654] | 0.13493 | 0.25999 |
| ROI|F3|NCAAB|ALL|LOO_cheap_yes_t03_35_65|taker|sd | NCAAB | ALL | LOO_cheap_yes_t03_35_65 | sd | 37 | 35 | 14 | 0.5659 | 0.4595 | -0.2159 | [-0.5134,0.1676] | 0.25087 | 0.40039 |
| ROI|F3|NCAAB|ALL|LOO_cheap_no_t03_35_65|taker|gid | NCAAB | ALL | LOO_cheap_no_t03_35_65 | gid | 717 | 349 | 17 | 0.4832 | 0.4616 | -0.0826 | [-0.1769,0.0178] | 0.11894 | 0.23788 |
| ROI|F3|NCAAB|ALL|LOO_cheap_no_t03_35_65|taker|sd | NCAAB | ALL | LOO_cheap_no_t03_35_65 | sd | 717 | 349 | 17 | 0.4832 | 0.4616 | -0.0826 | [-0.1866,0.0203] | 0.10395 | 0.21056 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_static|taker|gid | NCAAB | ALL | LOO_cheap_both_t03_static | gid | 2893 | 586 | 17 | 0.68 | 0.6668 | -0.0411 | [-0.0671,-0.0145] | 0.005 | 0.01926 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_static|taker|sd | NCAAB | ALL | LOO_cheap_both_t03_static | sd | 2893 | 586 | 17 | 0.68 | 0.6668 | -0.0411 | [-0.0668,-0.0218] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_steam|taker|gid | NCAAB | ALL | LOO_cheap_both_t03_steam | gid | 431 | 125 | 16 | 0.6958 | 0.6613 | -0.0691 | [-0.1269,-0.0083] | 0.02699 | 0.08045 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_steam|taker|sd | NCAAB | ALL | LOO_cheap_both_t03_steam | sd | 431 | 125 | 16 | 0.6958 | 0.6613 | -0.0691 | [-0.1217,0.0069] | 0.08096 | 0.18016 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_sweep|taker|gid | NCAAB | ALL | LOO_cheap_both_t03_sweep | gid | 726 | 390 | 17 | 0.6422 | 0.6226 | -0.0541 | [-0.1127,0.0040] | 0.07296 | 0.16953 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_sweep|taker|sd | NCAAB | ALL | LOO_cheap_both_t03_sweep | sd | 726 | 390 | 17 | 0.6422 | 0.6226 | -0.0541 | [-0.0940,-0.0200] | 0.003 | 0.01247 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_static_volhigh|taker|gid | NCAAB | ALL | LOO_cheap_both_t03_static_volhigh | gid | 365 | 241 | 17 | 0.5144 | 0.4822 | -0.096 | [-0.2037,0.0022] | 0.05597 | 0.14739 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_static_volhigh|taker|sd | NCAAB | ALL | LOO_cheap_both_t03_static_volhigh | sd | 365 | 241 | 17 | 0.5144 | 0.4822 | -0.096 | [-0.1922,-0.0030] | 0.04398 | 0.12408 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_static_vollow|taker|gid | NCAAB | ALL | LOO_cheap_both_t03_static_vollow | gid | 2528 | 578 | 17 | 0.7039 | 0.6934 | -0.0353 | [-0.0602,-0.0114] | 0.003 | 0.01247 |
| ROI|F3|NCAAB|ALL|LOO_cheap_both_t03_static_vollow|taker|sd | NCAAB | ALL | LOO_cheap_both_t03_static_vollow | sd | 2528 | 578 | 17 | 0.7039 | 0.6934 | -0.0353 | [-0.0569,-0.0195] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|ALL|LOO_rich_both_t03|taker|gid | NCAAB | ALL | LOO_rich_both_t03 | gid | 3324 | 633 | 17 | 0.3349 | 0.3339 | -0.0473 | [-0.0973,0.0018] | 0.06497 | 0.15792 |
| ROI|F3|NCAAB|ALL|LOO_rich_both_t03|taker|sd | NCAAB | ALL | LOO_rich_both_t03 | sd | 3324 | 633 | 17 | 0.3349 | 0.3339 | -0.0473 | [-0.0824,-0.0089] | 0.01899 | 0.06001 |
| ROI|F3|NCAAB|KXNCAAMBTOTAL|LOO_cheap_both_t03_total_static|taker|gid | NCAAB | KXNCAAMBTOTAL | LOO_cheap_both_t03_total_static | gid | 1905 | 526 | 17 | 0.681 | 0.6625 | -0.0474 | [-0.0772,-0.0179] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|KXNCAAMBTOTAL|LOO_cheap_both_t03_total_static|taker|sd | NCAAB | KXNCAAMBTOTAL | LOO_cheap_both_t03_total_static | sd | 1905 | 526 | 17 | 0.681 | 0.6625 | -0.0474 | [-0.0737,-0.0249] | 0.001 | 0.00526 |
| ROI|F3|NCAAB|KXNCAAMBSPREAD|LOO_cheap_both_t03_spread_static|taker|gid | NCAAB | KXNCAAMBSPREAD | LOO_cheap_both_t03_spread_static | gid | 988 | 383 | 17 | 0.6779 | 0.6751 | -0.0291 | [-0.0806,0.0212] | 0.26087 | 0.41217 |
| ROI|F3|NCAAB|KXNCAAMBSPREAD|LOO_cheap_both_t03_spread_static|taker|sd | NCAAB | KXNCAAMBSPREAD | LOO_cheap_both_t03_spread_static | sd | 988 | 383 | 17 | 0.6779 | 0.6751 | -0.0291 | [-0.0856,0.0208] | 0.24388 | 0.39724 |
| ROI|F3|NBA+NHL|ALL_PROPS|BASE_PROPS_YES_all_int|taker|gid | NBA+NHL | ALL_PROPS | BASE_PROPS_YES_all_int | gid | 6297 | 202 | 17 | 0.3188 | 0.3076 | -0.0856 | [-0.1230,-0.0474] | 0.001 | 0.00526 |
| ROI|F3|NBA+NHL|ALL_PROPS|BASE_PROPS_YES_all_int|taker|sd | NBA+NHL | ALL_PROPS | BASE_PROPS_YES_all_int | sd | 6297 | 202 | 17 | 0.3188 | 0.3076 | -0.0856 | [-0.1207,-0.0510] | 0.001 | 0.00526 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02|taker|gid | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t02 | gid | 4581 | 202 | 17 | 0.639 | 0.6359 | -0.0329 | [-0.0543,-0.0105] | 0.003 | 0.01247 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02|taker|sd | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t02 | sd | 4581 | 202 | 17 | 0.639 | 0.6359 | -0.0329 | [-0.0521,-0.0134] | 0.002 | 0.00929 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03|taker|gid | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t03 | gid | 3608 | 200 | 17 | 0.6043 | 0.6028 | -0.0332 | [-0.0589,-0.0064] | 0.009 | 0.03158 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03|taker|sd | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t03 | sd | 3608 | 200 | 17 | 0.6043 | 0.6028 | -0.0332 | [-0.0580,-0.0081] | 0.008 | 0.02871 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t05|taker|gid | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t05 | gid | 1793 | 165 | 17 | 0.507 | 0.5059 | -0.0396 | [-0.0795,0.0022] | 0.06697 | 0.15792 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t05|taker|sd | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t05 | sd | 1793 | 165 | 17 | 0.507 | 0.5059 | -0.0396 | [-0.0813,0.0011] | 0.06097 | 0.15291 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03_static|taker|gid | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t03_static | gid | 3164 | 200 | 17 | 0.602 | 0.5999 | -0.0343 | [-0.0630,-0.0050] | 0.02799 | 0.08188 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03_static|taker|sd | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t03_static | sd | 3164 | 200 | 17 | 0.602 | 0.5999 | -0.0343 | [-0.0637,-0.0072] | 0.01099 | 0.03776 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03_sweep|taker|gid | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t03_sweep | gid | 747 | 160 | 17 | 0.5928 | 0.5676 | -0.0724 | [-0.1278,-0.0154] | 0.01199 | 0.03948 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03_sweep|taker|sd | NBA+NHL | ALL_PROPS | LOO_cheap_PROPS_t03_sweep | sd | 747 | 160 | 17 | 0.5928 | 0.5676 | -0.0724 | [-0.1147,-0.0401] | 0.001 | 0.00526 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_rich_PROPS_t03|taker|gid | NBA+NHL | ALL_PROPS | LOO_rich_PROPS_t03 | gid | 3608 | 200 | 17 | 0.4132 | 0.3972 | -0.082 | [-0.1184,-0.0423] | 0.001 | 0.00526 |
| ROI|F3|NBA+NHL|ALL_PROPS|LOO_rich_PROPS_t03|taker|sd | NBA+NHL | ALL_PROPS | LOO_rich_PROPS_t03 | sd | 3608 | 200 | 17 | 0.4132 | 0.3972 | -0.082 | [-0.1167,-0.0429] | 0.001 | 0.00526 |
| ROI|F3|NBA|NBA_PROPS|LOO_cheap_NBA_PROPS_t03|taker|gid | NBA | NBA_PROPS | LOO_cheap_NBA_PROPS_t03 | gid | 3168 | 104 | 16 | 0.5838 | 0.5811 | -0.0362 | [-0.0644,-0.0072] | 0.01399 | 0.04512 |
| ROI|F3|NBA|NBA_PROPS|LOO_cheap_NBA_PROPS_t03|taker|sd | NBA | NBA_PROPS | LOO_cheap_NBA_PROPS_t03 | sd | 3168 | 104 | 16 | 0.5838 | 0.5811 | -0.0362 | [-0.0647,-0.0078] | 0.01199 | 0.03948 |
| ROI|F3|NHL|KXNHLPTS|LOO_cheap_NHL_PTS_t03|taker|gid | NHL | KXNHLPTS | LOO_cheap_NHL_PTS_t03 | gid | 440 | 96 | 14 | 0.7526 | 0.7591 | -0.0162 | [-0.0870,0.0510] | 0.62669 | 0.78585 |
| ROI|F3|NHL|KXNHLPTS|LOO_cheap_NHL_PTS_t03|taker|sd | NHL | KXNHLPTS | LOO_cheap_NHL_PTS_t03 | sd | 440 | 96 | 14 | 0.7526 | 0.7591 | -0.0162 | [-0.0673,0.0320] | 0.47776 | 0.67398 |

## 5. F3 Scoring vs Real Kalshi Mid (B1)
| id | n | games | dates | delta | CI | p | q_BH |
|---|---|---|---|---|---|---|---|
| F3SCORE|NCAAB_GAMES|brier|all_interior|gid | 9047 | 638 | 17 | 0.0021 | [0.0013,0.0029] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|brier|all_interior|date | 9047 | 638 | 17 | 0.0021 | [0.0015,0.0027] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|brier|alt_interior|gid | 8801 | 637 | 17 | 0.002 | [0.0013,0.0028] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|brier|high_disl|gid | 4562 | 635 | 17 | 0.00425 | [0.0027,0.0059] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|brier|static_signal|gid | 3983 | 617 | 17 | 0.00394 | [0.0024,0.0057] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|logloss|all_interior|gid | 9047 | 638 | 17 | 0.04477 | [0.0318,0.0588] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|logloss|all_interior|date | 9047 | 638 | 17 | 0.04477 | [0.0285,0.0598] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|logloss|alt_interior|gid | 8801 | 637 | 17 | 0.04569 | [0.0322,0.0606] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|logloss|high_disl|gid | 4562 | 635 | 17 | 0.08935 | [0.0640,0.1168] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|logloss|static_signal|gid | 3983 | 617 | 17 | 0.07656 | [0.0520,0.1038] | 0.001 | 0.00526 |
| F3SCORE|NCAAB_GAMES|bust|tail|gid | 7534 | 634 | 17 | -0.00783 | [-0.0098,-0.0060] | 0.001 | 0.00526 |
| F3SCORE|NBA_NHL_PROPS|brier|all_interior|gid | 6297 | 202 | 17 | 0.00191 | [0.0007,0.0031] | 0.003 | 0.01247 |
| F3SCORE|NBA_NHL_PROPS|brier|all_interior|date | 6297 | 202 | 17 | 0.00191 | [0.0009,0.0030] | 0.001 | 0.00526 |
| F3SCORE|NBA_NHL_PROPS|brier|alt_interior|gid | 5116 | 202 | 17 | 0.00218 | [0.0010,0.0033] | 0.002 | 0.00929 |
| F3SCORE|NBA_NHL_PROPS|brier|high_disl|gid | 4581 | 202 | 17 | 0.00251 | [0.0008,0.0041] | 0.008 | 0.02871 |
| F3SCORE|NBA_NHL_PROPS|brier|static_signal|gid | 4025 | 202 | 17 | 0.00265 | [0.0010,0.0043] | 0.005 | 0.01926 |
| F3SCORE|NBA_NHL_PROPS|logloss|all_interior|gid | 6297 | 202 | 17 | 0.0048 | [0.0018,0.0079] | 0.004 | 0.0162 |
| F3SCORE|NBA_NHL_PROPS|logloss|all_interior|date | 6297 | 202 | 17 | 0.0048 | [0.0018,0.0079] | 0.002 | 0.00929 |
| F3SCORE|NBA_NHL_PROPS|logloss|alt_interior|gid | 5116 | 202 | 17 | 0.00548 | [0.0024,0.0086] | 0.001 | 0.00526 |
| F3SCORE|NBA_NHL_PROPS|logloss|high_disl|gid | 4581 | 202 | 17 | 0.00631 | [0.0025,0.0103] | 0.002 | 0.00929 |
| F3SCORE|NBA_NHL_PROPS|logloss|static_signal|gid | 4025 | 202 | 17 | 0.0066 | [0.0022,0.0107] | 0.008 | 0.02871 |
| F3SCORE|NBA_NHL_PROPS|bust|tail|gid | 5162 | 202 | 17 | -0.02538 | [-0.0295,-0.0212] | 0.001 | 0.00526 |

## 6. Maker Fill-Conditional Sim (FBQ-404 shadow_sim cache via maker_fill_simulator)
- Shadow cache rows: `9989`; as-of matched rows: `9601`; method: strict min ask <= L_pre-tip at bid/bid+1c, maker fee 0.0175 ceil, B=2000 gid/date cluster bootstrap, features as-of latest snapshot <= entry_ts.
| id | n | games | dates | fill | y_all | y_fill | AS | ROI_fill | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MAKER|NCAAB|ALL|BASE_NCAAB_all|bid|gid | 3501 | 323 | 10 | 0.1291 | 0.5119 | 0.5531 | 0.0412 | 0.0604 | [-0.0483,0.1685] | [-0.0384,0.1804] | 0.27286 | 0.42267 |
| MAKER|NCAAB|ALL|BASE_NCAAB_all|bid1c|gid | 3501 | 323 | 10 | 0.2334 | 0.5119 | 0.5214 | 0.0096 | 0.0131 | [-0.0549,0.0823] | [-0.0614,0.0849] | 0.72164 | 0.82631 |
| MAKER|NCAAB|ALL|BASE_NCAAB_alt_35_65_yes|bid|gid | 400 | 225 | 10 | 0.17 | 0.5625 | 0.6471 | 0.0846 | 0.2239 | [-0.0457,0.4671] | [-0.0799,0.5004] | 0.09795 | 0.20635 |
| MAKER|NCAAB|ALL|BASE_NCAAB_alt_35_65_yes|bid1c|gid | 400 | 225 | 10 | 0.2675 | 0.5625 | 0.6075 | 0.045 | 0.1566 | [-0.0574,0.3450] | [-0.1083,0.4097] | 0.14193 | 0.26568 |
| MAKER|NCAAB|ALL|FBQ457_winner_like_cheap|bid|gid | 28 | 26 | 9 | 0.1786 | 0.3571 | 0.2 | -0.1571 | -0.5833 | [-1.0000,0.4286] | [-1.0000,0.7544] | 0.21475 | 0.36097 |
| MAKER|NCAAB|ALL|FBQ457_winner_like_cheap|bid1c|gid | 28 | 26 | 9 | 0.2857 | 0.3571 | 0.25 | -0.1071 | -0.505 | [-1.0000,0.2308] | [-1.0000,0.2348] | 0.12394 | 0.24478 |
| MAKER|NCAAB|ALL|FBQ457_winner_like_notcheap|bid|gid | 372 | 217 | 10 | 0.1694 | 0.578 | 0.6825 | 0.1046 | 0.2817 | [-0.0034,0.5363] | [-0.0486,0.5704] | 0.05197 | 0.13918 |
| MAKER|NCAAB|ALL|FBQ457_winner_like_notcheap|bid1c|gid | 372 | 217 | 10 | 0.2661 | 0.578 | 0.6364 | 0.0584 | 0.2078 | [-0.0089,0.4122] | [-0.0786,0.4607] | 0.06097 | 0.15291 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02|bid|gid | 935 | 279 | 10 | 0.1668 | 0.477 | 0.4551 | -0.0219 | -0.1139 | [-0.2857,0.0569] | [-0.2889,0.0559] | 0.18791 | 0.32988 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02|bid1c|gid | 935 | 279 | 10 | 0.2824 | 0.477 | 0.4621 | -0.0149 | -0.124 | [-0.2506,0.0040] | [-0.2084,-0.0105] | 0.05697 | 0.14757 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t03|bid|gid | 763 | 258 | 10 | 0.1717 | 0.4679 | 0.4275 | -0.0404 | -0.1461 | [-0.3309,0.0521] | [-0.3073,0.0330] | 0.15392 | 0.27636 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t03|bid1c|gid | 763 | 258 | 10 | 0.287 | 0.4679 | 0.4475 | -0.0204 | -0.144 | [-0.2866,-0.0021] | [-0.2374,-0.0341] | 0.04698 | 0.13022 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02_static|bid|gid | 837 | 259 | 10 | 0.1637 | 0.4755 | 0.438 | -0.0376 | -0.1608 | [-0.3340,0.0199] | [-0.3630,0.0787] | 0.08396 | 0.18424 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02_static|bid1c|gid | 837 | 259 | 10 | 0.2748 | 0.4755 | 0.4522 | -0.0233 | -0.1547 | [-0.2947,-0.0196] | [-0.2492,-0.0162] | 0.02699 | 0.08045 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02_sweep|bid|gid | 215 | 148 | 10 | 0.1674 | 0.4465 | 0.3611 | -0.0854 | -0.2468 | [-0.5706,0.1260] | [-0.7230,0.3118] | 0.1989 | 0.34534 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02_sweep|bid1c|gid | 215 | 148 | 10 | 0.3302 | 0.4465 | 0.3803 | -0.0662 | -0.2681 | [-0.4917,-0.0266] | [-0.5870,0.0875] | 0.02699 | 0.08045 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02_35_65|bid|gid | 479 | 216 | 10 | 0.2067 | 0.4113 | 0.4242 | 0.013 | -0.1115 | [-0.3421,0.1379] | [-0.3038,0.2099] | 0.3958 | 0.58446 |
| MAKER|NCAAB|ALL|LOO_cheap_NCAAB_t02_35_65|bid1c|gid | 479 | 216 | 10 | 0.3048 | 0.4113 | 0.411 | -0.0003 | -0.153 | [-0.3525,0.0514] | [-0.3044,0.0991] | 0.14193 | 0.26568 |
| MAKER|NCAAB|ALL|LOO_rich_NCAAB_t02|bid|gid | 935 | 279 | 10 | 0.154 | 0.523 | 0.6319 | 0.1089 | 0.2297 | [0.0027,0.4245] | [-0.0173,0.4859] | 0.04998 | 0.13614 |
| MAKER|NCAAB|ALL|LOO_rich_NCAAB_t02|bid1c|gid | 935 | 279 | 10 | 0.2503 | 0.523 | 0.5684 | 0.0454 | 0.1594 | [-0.0131,0.3227] | [-0.0510,0.3622] | 0.07696 | 0.17371 |
| MAKER|NCAAB|ALL|LOO_rich_NCAAB_t02_static|bid|gid | 837 | 259 | 10 | 0.1374 | 0.5245 | 0.6261 | 0.1016 | 0.2325 | [-0.0313,0.4613] | [-0.0540,0.5145] | 0.08596 | 0.18604 |
| MAKER|NCAAB|ALL|LOO_rich_NCAAB_t02_static|bid1c|gid | 837 | 259 | 10 | 0.2342 | 0.5245 | 0.5663 | 0.0418 | 0.1709 | [-0.0112,0.3438] | [0.0005,0.3686] | 0.06497 | 0.15792 |
| MAKER|NCAAB|ALL|LOO_rich_NCAAB_t02_sweep|bid|gid | 215 | 148 | 10 | 0.0977 | 0.5535 | 0.6667 | 0.1132 | 0.3208 | [-0.0909,0.6950] | [-0.1623,0.7423] | 0.12794 | 0.24955 |
| MAKER|NCAAB|ALL|LOO_rich_NCAAB_t02_sweep|bid1c|gid | 215 | 148 | 10 | 0.2372 | 0.5535 | 0.5686 | 0.0151 | 0.1993 | [-0.0777,0.4784] | [-0.1711,0.4935] | 0.16092 | 0.28568 |
| MAKER|NBA+NHL|ALL_PROPS|BASE_PROPS_all|bid|gid | 6100 | 97 | 10 | 0.1269 | 0.5003 | 0.5129 | 0.0126 | -0.0474 | [-0.1060,0.0043] | [-0.1099,0.0137] | 0.06597 | 0.15792 |
| MAKER|NBA+NHL|ALL_PROPS|BASE_PROPS_all|bid1c|gid | 6100 | 97 | 10 | 0.2713 | 0.5003 | 0.5051 | 0.0048 | -0.0321 | [-0.0699,0.0054] | [-0.0686,0.0048] | 0.09095 | 0.1942 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02|bid|gid | 863 | 85 | 10 | 0.1078 | 0.5284 | 0.5484 | 0.02 | -0.0196 | [-0.1617,0.1079] | [-0.1667,0.0795] | 0.76662 | 0.84703 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02|bid1c|gid | 863 | 85 | 10 | 0.2317 | 0.5284 | 0.505 | -0.0234 | -0.065 | [-0.1786,0.0385] | [-0.1558,-0.0068] | 0.23288 | 0.38648 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03|bid|gid | 768 | 80 | 10 | 0.1107 | 0.5026 | 0.5412 | 0.0386 | 0.0022 | [-0.1516,0.1543] | [-0.1956,0.1235] | 0.96852 | 0.98726 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t03|bid1c|gid | 768 | 80 | 10 | 0.2318 | 0.5026 | 0.4831 | -0.0195 | -0.063 | [-0.1875,0.0502] | [-0.1683,0.0078] | 0.31884 | 0.4891 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02_static|bid|gid | 761 | 83 | 10 | 0.0986 | 0.5191 | 0.5467 | 0.0276 | -0.0175 | [-0.1851,0.1616] | [-0.2014,0.0975] | 0.82959 | 0.90832 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02_static|bid1c|gid | 761 | 83 | 10 | 0.2208 | 0.5191 | 0.4821 | -0.0369 | -0.0885 | [-0.2221,0.0267] | [-0.2189,-0.0111] | 0.14293 | 0.26568 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02_sweep|bid|gid | 166 | 53 | 10 | 0.0422 | 0.4699 | 0.2857 | -0.1842 | -0.5192 | [-1.0000,0.2821] | [-1.0000,0.3349] | 0.15108 | 0.27437 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_cheap_PROPS_t02_sweep|bid1c|gid | 166 | 53 | 10 | 0.1325 | 0.4699 | 0.4091 | -0.0608 | -0.2641 | [-0.5984,0.1121] | [-0.4786,0.0417] | 0.14993 | 0.27437 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_rich_PROPS_t02|bid|gid | 863 | 85 | 10 | 0.2607 | 0.4728 | 0.4667 | -0.0061 | -0.0737 | [-0.2139,0.0474] | [-0.2599,0.0856] | 0.24988 | 0.40039 |
| MAKER|NBA+NHL|ALL_PROPS|LOO_rich_PROPS_t02|bid1c|gid | 863 | 85 | 10 | 0.3928 | 0.4728 | 0.4749 | 0.0022 | -0.0421 | [-0.1523,0.0640] | [-0.1534,0.0667] | 0.42779 | 0.62584 |

Adverse-selection magnitude reduction tests (`|AS_arm| - |AS_base| < 0` = reduction):
| id | n | delta_abs_AS | CI | p | q_BH |
|---|---|---|---|---|---|
| AS_RED|NCAAB|BASE_NCAAB_all|vs|BASE_NCAAB_all|bid|gid | 3501 | -0.0005 | [-0.0791,0.0728] | 0.9935 | 0.9935 |
| AS_RED|NCAAB|BASE_NCAAB_alt_35_65_yes|vs|BASE_NCAAB_all|bid|gid | 400 | 0.0457 | [-0.0617,0.1786] | 0.51274 | 0.69839 |
| AS_RED|NCAAB|FBQ457_winner_like_cheap|vs|BASE_NCAAB_all|bid|gid | 28 | 0.1572 | [-0.0483,0.4397] | 0.23482 | 0.38648 |
| AS_RED|NCAAB|FBQ457_winner_like_notcheap|vs|BASE_NCAAB_all|bid|gid | 372 | 0.0647 | [-0.0531,0.1961] | 0.36382 | 0.54746 |
| AS_RED|NCAAB|LOO_cheap_NCAAB_t02|vs|BASE_NCAAB_all|bid|gid | 935 | -0.0051 | [-0.0773,0.0771] | 0.83358 | 0.90832 |
| AS_RED|NCAAB|LOO_cheap_NCAAB_t03|vs|BASE_NCAAB_all|bid|gid | 763 | 0.0057 | [-0.0751,0.1009] | 0.96052 | 0.98547 |
| AS_RED|NCAAB|LOO_cheap_NCAAB_t02_static|vs|BASE_NCAAB_all|bid|gid | 837 | 0.0025 | [-0.0763,0.0934] | 0.98451 | 0.9935 |
| AS_RED|NCAAB|LOO_cheap_NCAAB_t02_sweep|vs|BASE_NCAAB_all|bid|gid | 215 | 0.0506 | [-0.0614,0.1992] | 0.49075 | 0.68294 |
| AS_RED|NCAAB|LOO_cheap_NCAAB_t02_35_65|vs|BASE_NCAAB_all|bid|gid | 479 | -0.0021 | [-0.0752,0.0854] | 0.90855 | 0.957 |
| AS_RED|NCAAB|LOO_rich_NCAAB_t02|vs|BASE_NCAAB_all|bid|gid | 935 | 0.064 | [-0.0469,0.1729] | 0.27286 | 0.42267 |
| AS_RED|NCAAB|LOO_rich_NCAAB_t02_static|vs|BASE_NCAAB_all|bid|gid | 837 | 0.0588 | [-0.0513,0.1772] | 0.34583 | 0.52539 |
| AS_RED|NCAAB|LOO_rich_NCAAB_t02_sweep|vs|BASE_NCAAB_all|bid|gid | 215 | 0.0808 | [-0.0599,0.2605] | 0.37281 | 0.5557 |
| AS_RED|NBA+NHL|BASE_PROPS_all|vs|BASE_PROPS_all|bid|gid | 6100 | -0.0003 | [-0.0412,0.0418] | 0.9915 | 0.9935 |
| AS_RED|NBA+NHL|LOO_cheap_PROPS_t02|vs|BASE_PROPS_all|bid|gid | 863 | 0.0191 | [-0.0385,0.0992] | 0.63268 | 0.78712 |
| AS_RED|NBA+NHL|LOO_cheap_PROPS_t03|vs|BASE_PROPS_all|bid|gid | 768 | 0.0289 | [-0.0350,0.1130] | 0.49275 | 0.68294 |
| AS_RED|NBA+NHL|LOO_cheap_PROPS_t02_static|vs|BASE_PROPS_all|bid|gid | 761 | 0.028 | [-0.0340,0.1235] | 0.53673 | 0.70288 |
| AS_RED|NBA+NHL|LOO_cheap_PROPS_t02_sweep|vs|BASE_PROPS_all|bid|gid | 166 | 0.1988 | [-0.0106,0.4745] | 0.1002 | 0.20714 |
| AS_RED|NBA+NHL|LOO_rich_PROPS_t02|vs|BASE_PROPS_all|bid|gid | 863 | 0.0064 | [-0.0409,0.0648] | 0.85457 | 0.92481 |

## 7. Multiplicity & Frozen Evaluator / Blind Recompute
- Multiplicity: Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored; tests=158, BH<=0.05=49, Holm<=0.05=0.
- Frozen evaluator variants: ['F3_NCAAB_LOO_YES_all', 'F3_PROPS_LOO_YES_all']; blind_recompute result=PROMOTE_OK (temp prediction CSVs deleted).
- Significant improving F1/F2 tests vs B1: 0.
- Significant improving F3 scoring tests vs mid: 0.

## 8. Limitations
- Historical multi-season (F1/F2) real-vig alt-ladder coverage in local inputs is limited to odds_hist NBA/NHL prop lines: ladders require >=3 distinct lines across books; NBA player_points dominates (NBA assists/threes and NHL points/SOG are sparse). Historical NCAAB game alt-line ladders do not exist locally (only main closing lines), so the F1/F2 LOO scoring gate is evaluated on the available real-vig prop-ladder OOS sample, not on NCAAB game alt rungs.
- F3 real-ask settled evaluation is limited to series present in results.jsonl: KXNCAAMBTOTAL/KXNCAAMBSPREAD game legs and KXNBA3PT/AST/PTS/REB + KXNHLPTS props. KXNBATOTAL/KXNBASPREAD/KXNHLTOTAL/KXNHLSPREAD quotes exist in quote_time_log but have zero settled rows in results.jsonl and are not scored or assigned synthetic/as-if outcomes.
- Historical odds_hist quotes are mostly single-snapshot per event, so the adjacent-rung velocity condition is tested on F3 Dec-2026 path data; historical velocity conditioning is effectively static (adj_vel=0).
- F3 outcome settlement via results.jsonl is taken as the official settlement; NCAAB game tickers are not fuzzy-remapped to cbb scores in this study (unlike FBQ-457) because the method uses only Kalshi cross-rung quotes, not team box features.
- Maker simulation uses the FBQ-404 shadow_sim cache (dates 2026-12-08..2026-12-21) and only the overlapping F3 subset is fill-simulated; raw shadow_quotes.db was offloaded and is not touched. Maker cells are conditioned on as-of LOO features at the latest quote_time_log snapshot at/before entry_ts.
- B1_market (own-rung real-vig quote) is a strict benchmark; B1_main translates real-vig consensus_main using a train-season residual Gaussian. Historical F1/F2 real-vig rung probabilities lie in 0.42-0.55, so tail-bust tests are not estimable on F1/F2; the F3 tail-bust reduction is descriptive only and coincides with significantly worse F3 Brier/logloss (the LOO curve is under-confident/shrunk, not better calibrated). Small-sample clusters or low-fill maker cells can yield wide CIs; all formal tests are reported with BH/Holm.

## 9. Artifacts
- Script: `fbq459_ap20261224_1215_cross_rung_loo_dislocation_maker.py`; Metrics: `fbq459_ap20261224_1215_cross_rung_loo_dislocation_maker.json`; Report: `fbq459_ap20261224_1215_cross_rung_loo_dislocation_maker.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`; temp work caches and prediction CSVs deleted; real-vig/real-ask only, no `translated_main_fair` ROI/EDGE rows; ET `slate_date` joins; full 15+ date F3 coverage; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; read-only SQLite `?mode=ro` only; no live/API/secrets/git push.
