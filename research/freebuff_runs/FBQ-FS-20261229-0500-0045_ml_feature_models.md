# FBQ-FS-20261229-0500-0045 - ml_feature_models (ALL)

- **Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- **Resolution:** Strongest counterargument: 8 calibration cells survive global BH+Holm (baselines: {'served_model': 8}); 0 of them beat fitted base_fit or raw market_raw. No ROI cell survives the gate.
- **Study / family / sport:** FBQ-FS-20261229-0500-0045 / ml_feature_models / ALL (NBA, NHL, NCAAB)
- **Data cutoff:** <= 2026-12-26 (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)
- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.

## 1. Hypothesis and new variants

New variants build on remaining untested audit rows for the ml_feature_models family (not the FBQ-368/FBQ-145/FBQ-42 variants already tested in study 0018). All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows.

| Variant | Inspiration | Features (all strictly causal/prior) |
|---|---|---|
| CROSS_STAT | FBQ-8, FBQ-419, CoS-050 | Prior cross-stat rolling levels/trends/volatility and per-minute rates for all stats (NBA pts/reb/ast/tpm; NHL goals/ast/pts/sog), plus NBA physicality (fga/fta/tov/pf/stl/blk) |
| ALT_CURVE | FBQ-504, FBQ-419 | Alt-rung curve geometry from pregame mid only: rung offset/distance to main, group size, local probability slope/logit slope, curvature and local density |
| MODEL_ASK_SHRINK | IDEA-376 | Signed served-model vs mid/ask shrinkage terms: signed/abs/squared gap, sign, gap x mid, model-ask gap, spread |
| DNP_VOID | FBQ-713 | Prior played/DNP rate, last-3/last-10 played rate, starter rate, minutes level/vol, games played, proj_minus_box minutes, injury flag and proj_minutes |

Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features with feature-missing indicators and median-0 imputation in train folds. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.

## 2. Data provenance, guardrails and F3 coverage

- **F3 (Dec-2026):** full multi-date quote_time_log + results derived F3 panel (not a single-date combos file). After cutoff: **21 ET dates**, **64,441 side legs**; **27,532 contract rows** after side pairing and real-ask filters. Gates (15+ dates, 23k+ legs) PASS.
- **Historical:** NBA player_assists/points/rebounds/threes from `data/projection_cache/nba_*_scored.pkl` (real-vig consensus main, books>=2, overround 1.02-1.35); NHL player_points/player_shots_on_goal from `data/projection_cache/nhl_contracts.pkl`. Historical asks are real-vig consensus asks, not real Kalshi asks; Kalshi taker fee applied as fee sensitivity and labelled separately from F3 real asks. Historical NBA box from `research/freebuff_runs/fbq793_work/inputs/box_all.parquet`.
- **Real-ask / fee rules:** F3 uses real Kalshi asks (both sides, spread<=0.05, ask 0.05..0.97) and exact Kalshi taker fee `ceil(7*C*P*(1-P)*100)/100`; flat 1-contract mean ROI. No synthetic `translated_main_fair` ROI/edge claims. No maker-priced claim, so no maker fill simulation is claimed.
- **ET dates:** F3 slate dates come from `game_start_utc` converted to America/New_York (fraction matching ET audit printed in leakage checks); no UTC `[:10]` slicing.
- **Near-miss definition:** historical main = modal line per (game, player, market); F3 main = pregame yes-mid closest to 0.5 in rung group (or no-line game row); near-miss = adjacent rung in sorted unique lines. Inverse side = NO/under side (`main_no`, `near_miss_no`).
- **Data hygiene:** only derived parquet/pkl/csv/JSON files were read; no DB files opened. All new files are inside `/workspace/master-betting/research/freebuff_runs/`; target report names were checked with `git ls-files --error-unmatch` and are not tracked.

## 3. Walk-forward splits and leakage checks

| Dataset | Folds audited | Test period / folds | Game overlap | Max date |
|---|---|---|---|---|
| hist_nba | 8 | 2024-25 and 2025-26 seasons | [0] | 2026-04-12 |
| hist_nhl | 6 | 2024-25, 2025-26, 2026-27 partial | [0] | 2026-10-20 |
| f3 | 21 | Canonical Design B folds capped <=2026-12-26 | [0] | 2026-12-26 |

- **Leakage checks:** max F3 date `2026-12-26` <= cutoff; F3 ET-date match fraction `1.0`; all split game overlaps = 0; every training row precedes test rows.
- **Feature causality:** cross-stat/physicality/availability features use strictly prior dates/games; alt-rung geometry uses pregame mid only; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used
- **Feature coverage (fraction non-null):** hist_nba: ac_abs_line_dist=1.000, ac_abs_offset=1.000, ac_curvature=0.014, ac_group_n=1.000, ac_is_main=1.000, ac_line_dist=1.000, ac_local_density=0.371, ac_logit_slope=0.371, ac_mid_vs_main=1.000, ac_rung_offset=1.000, ac_slope=0.371, ac_step_next=0.193, ac_step_prev=0.193, av_dnp_rate=1.000, av_last10_played=1.000, av_last3_played=1.000, md_gp_prior=1.000, ss_min_level=0.990, ss_min_vol=0.971, ss_played_rate=0.990, ss_starter_rate=0.990, xs_ast_level=1.000, xs_ast_rate=1.000, xs_ast_track=1.000, xs_ast_vol=0.998, xs_phys_blk=1.000, xs_phys_fga=1.000, xs_phys_fta=1.000, xs_phys_index=1.000, xs_phys_pf=1.000, xs_phys_stl=1.000, xs_phys_tov=1.000, xs_pts_level=1.000, xs_pts_rate=1.000, xs_pts_track=1.000, xs_pts_vol=0.998, xs_reb_level=1.000, xs_reb_rate=1.000, xs_reb_track=1.000, xs_reb_vol=0.998, xs_tpm_level=1.000, xs_tpm_rate=1.000, xs_tpm_track=1.000, xs_tpm_vol=0.998; hist_nhl: ac_abs_line_dist=1.000, ac_abs_offset=1.000, ac_group_n=1.000, ac_is_main=1.000, ac_line_dist=1.000, ac_local_density=0.134, ac_logit_slope=0.134, ac_mid_vs_main=1.000, ac_rung_offset=1.000, ac_slope=0.134, ac_step_next=0.067, ac_step_prev=0.067, xs_pts_level=0.915, xs_pts_track=0.915, xs_pts_vol=0.771, xs_sog_level=0.893, xs_sog_track=0.893, xs_sog_vol=0.732; f3: ac_abs_line_dist=1.000, ac_abs_offset=1.000, ac_curvature=0.405, ac_group_n=1.000, ac_is_main=1.000, ac_line_dist=1.000, ac_local_density=0.904, ac_logit_slope=0.904, ac_mid_vs_main=1.000, ac_rung_offset=1.000, ac_slope=0.904, ac_step_next=0.654, ac_step_prev=0.654, av_dnp_rate=0.510, av_injury_flag=0.513, av_last10_played=0.510, av_last3_played=0.510, av_proj_minutes=0.513, ma_abs_gap=0.909, ma_gap=0.909, ma_gap_sq=0.909, ma_gap_x_mid=0.909, ma_model_minus_ask=0.909, ma_model_minus_ask_abs=0.909, ma_sign=0.909, ma_spread=1.000, md_gp_prior=0.598, md_proj_minus_box_min=0.473, ss_min_level=0.556, ss_min_vol=0.481, ss_played_rate=0.556, ss_starter_rate=0.556, xs_ast_level=0.510, xs_ast_rate=0.510, xs_ast_track=0.510, xs_ast_vol=0.504, xs_goals_level=0.086, xs_goals_rate=0.086, xs_goals_track=0.086, xs_goals_vol=0.086, xs_phys_blk=0.510, xs_phys_index=0.510, xs_phys_stl=0.510, xs_pts_level=0.510, xs_pts_rate=0.510, xs_pts_track=0.510, xs_pts_vol=0.504, xs_reb_level=0.510, xs_reb_rate=0.510, xs_reb_track=0.510, xs_reb_vol=0.504, xs_sog_level=0.086, xs_sog_rate=0.086, xs_sog_track=0.086, xs_sog_vol=0.086, xs_tpm_level=0.510, xs_tpm_rate=0.510, xs_tpm_track=0.510, xs_tpm_vol=0.504

## 4. OOS calibration results (pooled ALL groups)

Full 145-row summary is in `calibration_summary.csv`; 1244 paired calibration cells are in `multiple_testing_ledger_calibration.csv`.

### 4.1 Subset `main_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | CROSS_STAT | 46299 | 0.2456 | 0.2452 | 0.2454 | 0.6843 | 0.6833 | 0.0052 |
| hist_nba | ALT_CURVE | 46299 | 0.2451 | 0.2452 | 0.2454 | 0.6833 | 0.6833 | 0.0042 |
| hist_nba | DNP_VOID | 46299 | 0.2454 | 0.2452 | 0.2454 | 0.6837 | 0.6833 | 0.0035 |
| hist_nhl | CROSS_STAT | 9032 | 0.2427 | 0.2421 | 0.2422 | 0.6783 | 0.6770 | 0.0139 |
| hist_nhl | ALT_CURVE | 9032 | 0.2422 | 0.2421 | 0.2422 | 0.6773 | 0.6770 | 0.0075 |
| f3 | CROSS_STAT | 6295 | 0.1753 | 0.1700 | 0.1694 | 0.5333 | 0.5181 | 0.0274 |
| f3 | ALT_CURVE | 7676 | 0.1771 | 0.1750 | 0.1741 | 0.5363 | 0.5292 | 0.0146 |
| f3 | MODEL_ASK_SHRINK | 7676 | 0.1774 | 0.1750 | 0.1741 | 0.5362 | 0.5292 | 0.0152 |
| f3 | DNP_VOID | 6295 | 0.1722 | 0.1700 | 0.1694 | 0.5240 | 0.5181 | 0.0175 |

### 4.2 Subset `near_miss_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | CROSS_STAT | 7277 | 0.2445 | 0.2437 | 0.2441 | 0.6820 | 0.6804 | 0.0100 |
| hist_nba | ALT_CURVE | 7277 | 0.2438 | 0.2437 | 0.2441 | 0.6807 | 0.6804 | 0.0111 |
| hist_nba | DNP_VOID | 7277 | 0.2438 | 0.2437 | 0.2441 | 0.6807 | 0.6804 | 0.0055 |
| hist_nhl | CROSS_STAT | 161 | 0.2220 | 0.2211 | 0.2225 | 0.6363 | 0.6344 | 0.0897 |
| hist_nhl | ALT_CURVE | 161 | 0.2210 | 0.2211 | 0.2225 | 0.6354 | 0.6344 | 0.0545 |
| f3 | CROSS_STAT | 6523 | 0.1214 | 0.1186 | 0.1184 | 0.4055 | 0.3947 | 0.0231 |
| f3 | ALT_CURVE | 8478 | 0.1308 | 0.1293 | 0.1286 | 0.4248 | 0.4200 | 0.0136 |
| f3 | MODEL_ASK_SHRINK | 8478 | 0.1305 | 0.1293 | 0.1286 | 0.4237 | 0.4200 | 0.0161 |
| f3 | DNP_VOID | 6523 | 0.1208 | 0.1186 | 0.1184 | 0.4026 | 0.3947 | 0.0180 |

**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**
- **1244 calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = 0.00000234.
- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): 8**; **0** versus fitted `base_fit` or raw `market_raw`.

| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |
|---|---|---|---|---|---|---:|---:|---|---:|---:|
| f3 | ALL | ALT_CURVE | near_miss_no | brier | served_model | 7956 | -0.00409 | [-0.00618, -0.00222] | 0.00145 | 0.04233 |
| f3 | KXNCAAMBSPREAD | ALT_CURVE | near_miss_no | logloss | served_model | 732 | -0.07255 | [-0.10255, -0.03919] | 0.00145 | 0.01614 |
| f3 | ALL | ALT_CURVE | near_miss_yes | brier | served_model | 7956 | -0.00409 | [-0.00601, -0.00211] | 0.00145 | 0.04233 |
| f3 | KXNCAAMBSPREAD | ALT_CURVE | near_miss_yes | logloss | served_model | 732 | -0.07255 | [-0.10236, -0.03760] | 0.00145 | 0.01614 |
| f3 | ALL | MODEL_ASK_SHRINK | near_miss_no | logloss | served_model | 7956 | -0.01342 | [-0.01983, -0.00833] | 0.00145 | 0.02813 |
| f3 | KXNCAAMBSPREAD | MODEL_ASK_SHRINK | near_miss_no | logloss | served_model | 732 | -0.07374 | [-0.10609, -0.04010] | 0.00145 | 0.04153 |
| f3 | ALL | MODEL_ASK_SHRINK | near_miss_yes | logloss | served_model | 7956 | -0.01342 | [-0.01960, -0.00767] | 0.00145 | 0.02813 |
| f3 | KXNCAAMBSPREAD | MODEL_ASK_SHRINK | near_miss_yes | logloss | served_model | 732 | -0.07374 | [-0.10891, -0.04160] | 0.00145 | 0.04153 |

- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): 17**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.

## 5. ROI at real asks / consensus asks, near-miss lines and inverse side

ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All 158 ROI cells are in `multiple_testing_ledger_roi.csv`.
- **ROI multiple-testing result:** 29 of 158 cells have positive point ROI; **0** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).

### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)

| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| f3 | ALT_CURVE | main_no | 1816 | -4.31 | [-9.3, -0.8] | 0.972 | 0.323 | 1.000 |
| f3 | ALT_CURVE | main_yes | 1836 | -6.02 | [-12.3, -0.9] | 0.984 | 0.183 | 1.000 |
| f3 | ALT_CURVE | near_miss_no | 1950 | -6.73 | [-12.1, -0.8] | 0.996 | 0.625 | 1.000 |
| f3 | ALT_CURVE | near_miss_yes | 2409 | -5.66 | [-12.0, 0.9] | 1.000 | 0.108 | 1.000 |
| f3 | CROSS_STAT | main_no | 1717 | -4.04 | [-8.2, -0.7] | 0.996 | 0.442 | 1.000 |
| f3 | CROSS_STAT | main_yes | 2106 | -13.52 | [-19.0, -8.1] | 1.000 | 0.797 | 1.000 |
| f3 | CROSS_STAT | near_miss_no | 1575 | -5.08 | [-12.0, 1.5] | 0.940 | 0.470 | 1.000 |
| f3 | CROSS_STAT | near_miss_yes | 2139 | -8.28 | [-15.0, -2.6] | 1.000 | 0.311 | 1.000 |
| f3 | DNP_VOID | main_no | 1398 | -3.69 | [-7.7, 0.5] | 0.972 | 0.462 | 1.000 |
| f3 | DNP_VOID | main_yes | 2021 | -3.11 | [-9.1, 3.7] | 0.853 | 0.012 | 0.976 |
| f3 | DNP_VOID | near_miss_no | 1285 | -2.24 | [-9.3, 5.5] | 0.733 | 0.187 | 0.903 |
| f3 | DNP_VOID | near_miss_yes | 2039 | -3.31 | [-10.1, 4.9] | 0.876 | 0.048 | 0.982 |
| f3 | MODEL_ASK_SHRINK | main_no | 1329 | -8.00 | [-12.3, -3.4] | 1.000 | 0.845 | 1.000 |
| f3 | MODEL_ASK_SHRINK | main_yes | 1865 | -12.31 | [-18.7, -6.1] | 1.000 | 0.657 | 1.000 |
| f3 | MODEL_ASK_SHRINK | near_miss_no | 1492 | -8.74 | [-13.1, -3.8] | 1.000 | 0.861 | 1.000 |
| f3 | MODEL_ASK_SHRINK | near_miss_yes | 1806 | -5.77 | [-12.7, 2.1] | 0.964 | 0.124 | 1.000 |
| hist_nba | ALT_CURVE | main_no | 416 | -2.42 | [-10.8, 4.1] | 0.737 | 0.151 | 0.903 |
| hist_nba | ALT_CURVE | near_miss_no | 958 | -2.07 | [-8.2, 3.9] | 0.749 | 0.080 | 0.917 |
| hist_nba | CROSS_STAT | main_no | 3816 | -6.91 | [-9.8, -4.1] | 1.000 | 0.466 | 1.000 |
| hist_nba | CROSS_STAT | main_yes | 439 | -19.38 | [-28.4, -11.3] | 1.000 | 0.944 | 1.000 |
| hist_nba | CROSS_STAT | near_miss_no | 667 | -3.94 | [-10.7, 2.8] | 0.869 | 0.183 | 0.979 |
| hist_nba | CROSS_STAT | near_miss_yes | 96 | -20.35 | [-38.7, -1.3] | 0.996 | 0.781 | 1.000 |
| hist_nba | DNP_VOID | main_no | 205 | -16.95 | [-30.1, -3.2] | 0.996 | 0.932 | 1.000 |
| hist_nba | DNP_VOID | near_miss_no | 40 | 28.99 | [-1.4, 59.6] | 0.036 | 0.016 | 0.123 |
| hist_nhl | ALT_CURVE | main_no | 35 | 7.11 | [-33.3, 48.1] | 0.363 | 0.203 | 0.592 |
| hist_nhl | ALT_CURVE | main_yes | 7 | -32.36 | [-100.0, 35.3] | 0.701 | 0.602 | 0.890 |
| hist_nhl | ALT_CURVE | near_miss_no | 84 | 6.95 | [-9.7, 21.4] | 0.223 | 0.478 | 0.428 |
| hist_nhl | ALT_CURVE | near_miss_yes | 54 | -9.76 | [-29.3, 9.7] | 0.841 | 0.566 | 0.974 |
| hist_nhl | CROSS_STAT | main_no | 430 | -22.56 | [-31.4, -13.1] | 1.000 | 1.000 | 1.000 |
| hist_nhl | CROSS_STAT | main_yes | 9 | -10.12 | [-66.1, 32.6] | 0.653 | 0.494 | 0.857 |

**Near-miss and inverse-side reading:** 0 near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range -8.28% to -3.31%; near-miss no ROI range -8.74% to -2.24%. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.

## 6. Multiple-testing ledger and frozen evaluator

- **Local global ledger:** 1244 calibration cells + 158 ROI cells = 1402 tested cells; BH and Holm applied globally across both sets.
- **Frozen evaluator variant-level log rows:** 36 calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.
- Frozen evaluator outcomes: 36/36 evaluated; label sanity FAIL = 0; median n = 7476; max n = 46299.
- **Blind recompute check:** `blind_recompute.py` on temporary F3 ALT_CURVE main_yes predictions (deleted after check) returned rc=0; result = `REPRO_OK_NO_EDGE`. Full compact record in `blind_recompute_summary.json`.

## 7. Why the family did not produce an edge

1. The market-anchored base already captures most signal; added cross-stat, alt-curve, model-ask shrinkage or availability features do not beat fitted base or raw market calibration after multiple-testing correction.
2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.
3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.

## 8. Files and disk hygiene

| File | Purpose |
|---|---|
| `FBQ-FS-20261229-0500-0045_ml_feature_models.md` | This report |
| `FBQ-FS-20261229-0500-0045_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |
| `fbq_fs_20261229_0500_0045_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |
| `fbq_fs_20261229_0500_0045_work/bench_new.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |
| `fbq_fs_20261229_0500_0045_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |
| `fbq_fs_20261229_0500_0045_work/build_inputs_summary.json` | Input coverage summary |
| `fbq_fs_20261229_0500_0045_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |
| `fbq_fs_20261229_0500_0045_work/calibration_summary.csv` | 145-row calibration summary |
| `fbq_fs_20261229_0500_0045_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |
| `fbq_fs_20261229_0500_0045_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |
| `fbq_fs_20261229_0500_0045_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |
| `fbq_fs_20261229_0500_0045_work/blind_recompute_summary.json` | Blind recompute record |

**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.

## 9. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. New causal ML variants tested on ALL sports: CROSS_STAT, ALT_CURVE, MODEL_ASK_SHRINK, DNP_VOID (4 variants; 1244 calibration cells, 158 ROI cells).
3. F3 real-ask panel: 21 ET dates / 64,441 side legs / 27,532 contract rows; OOS folds test 17 ET dates / 21,977 contract rows; historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.
4. Calibration: 8 BH+Holm beneficial survivors (0 vs fitted base or raw market); 17 significant harmful cells.
5. ROI/near-miss: 0/158 ROI cells pass the gate; near-miss yes/no and inverse-side cells survive only if listed above.
6. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted, no SQLite/live/credential/git actions.
