# FBQ-FS-20261229-1819-0138 - ml_feature_models (ALL) - v2 refill

- **Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- **Resolution:** Strongest counterargument: 10 calibration cells survive global BH+Holm (baselines: {'served_model': 10}); 0 of them beat fitted base_fit or raw market_raw. No ROI cell survives the gate.
- **Study / family / sport:** FBQ-FS-20261229-1819-0138 / ml_feature_models / ALL (NBA, NHL, NCAAB)
- **Data cutoff:** <= 2026-12-26 (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)
- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.

## 1. Hypothesis and new variants

This is a **v2 refill** of study FBQ-FS-20261229-1819-0138: the v1 run (untracked report `FBQ-FS-20261229-1819-0138_ml_feature_models.md`, variants MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) is left untouched per the no-overwrite guard, and this refill tests four NEW stage-5 interaction variants not tested in 0018 (SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO), 0045 (CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID), 0066 (SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT), or 0138-v1. All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows, using the identical walk-forward protocol, datasets and gates as v1 for comparability.

| Variant | Inspiration | Features (all strictly causal/prior) |
|---|---|---|
| EB_X_ALT | EB bias (0018) x alt-rung geometry (0045), crossed at stage-5 | EB entity residual (strictly prior main-line outcomes only) x alt-rung slope / abs line distance / rung offset (pregame mid geometry only) |
| FORM_X_PRICE | Prior same-stat form (0018) x price curvature (0066), crossed | Prior stat track and innovation (strictly prior box/contract sequence) x logit(mid)^2, mid^2, ask-mid asymmetry (pregame quotes only) |
| REST_X_ALT | Schedule/rest (0066) x alt-rung geometry (0045), crossed | Prior player b2b / rest days / team close rate x alt-rung slope or abs line distance (all strictly prior dates or pregame geometry) |
| MODEL_X_VOL | Served-model gap (0045) x volatility (0045/0138-v1), crossed | Signed/abs served-model-vs-mid gap (pregame served model_p only) x prior points-stat vol and minutes vol (strictly prior sequences) |

Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features; per fold, features are train-median imputed and standardized using train-fold statistics only (`prep_fit_apply`), with a >=5% any-feature coverage gate and >=2% per-feature filter. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.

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
- **Feature causality:** stage-5 (v2) interaction features use strictly prior-only inputs, namely: EB entity residual x alt-rung geometry (ac_slope/ac_abs_line_dist/ac_rung_offset, pregame mid only); prior stat track/innovation x price curvature (pc_logit_sq/pc_mid_sq/pc_ask_asym, pregame quotes only); prior schedule (sr_b2b/sr_rest_days/tc_close_rate_prior) x alt-rung geometry; served model gap (ma_gap/ma_abs_gap, pregame) x prior cross-stat/minutes volatility (xs_pts_vol/ss_min_vol); alt-rung geometry uses pregame mid only; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used; new variants use strictly prior-only inputs (prior box/contract sequences, schedule flags, alt-rung slopes/curvatures, price half-spread, availability); no same-game/current outcome used
- **Feature coverage (fraction non-null):** hist_nba: iv2_eb_slope=0.371, iv2_eb_absdist=1.000, iv2_eb_offset=1.000, iv2_track_logit_sq=0.990, iv2_innov_mid_sq=0.946, iv2_innov_ask_asym=0.946, iv2_b2b_slope=0.362, iv2_rest_absdist=0.973, iv2_close_slope=0.371; hist_nhl: iv2_eb_slope=0.134, iv2_eb_absdist=1.000, iv2_eb_offset=1.000, iv2_track_logit_sq=0.917, iv2_innov_mid_sq=0.695, iv2_innov_ask_asym=0.695, iv2_b2b_slope=0.122, iv2_rest_absdist=0.926; f3: iv2_eb_slope=0.904, iv2_eb_absdist=1.000, iv2_eb_offset=1.000, iv2_track_logit_sq=0.463, iv2_innov_mid_sq=0.291, iv2_innov_ask_asym=0.291, iv2_b2b_slope=0.425, iv2_rest_absdist=0.498, iv2_close_slope=0.483, iv2_gap_ptsvol=0.504, iv2_gap_minvol=0.480, iv2_absgap_ptsvol=0.504

## 4. OOS calibration results (pooled ALL groups)

Full 144-row summary is in `calibration_summary.csv`; 1206 paired calibration cells are in `multiple_testing_ledger_calibration.csv`.

### 4.1 Subset `main_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | EB_X_ALT | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6833 | 0.6833 | 0.0040 |
| hist_nba | FORM_X_PRICE | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6833 | 0.6833 | 0.0039 |
| hist_nba | REST_X_ALT | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6833 | 0.6833 | 0.0041 |
| hist_nhl | EB_X_ALT | 9032 | 0.2421 | 0.2421 | 0.2422 | 0.6770 | 0.6770 | 0.0135 |
| hist_nhl | FORM_X_PRICE | 9032 | 0.2427 | 0.2421 | 0.2422 | 0.6782 | 0.6770 | 0.0144 |
| hist_nhl | REST_X_ALT | 9032 | 0.2421 | 0.2421 | 0.2422 | 0.6770 | 0.6770 | 0.0133 |
| f3 | EB_X_ALT | 7676 | 0.1781 | 0.1750 | 0.1741 | 0.5387 | 0.5292 | 0.0143 |
| f3 | FORM_X_PRICE | 4882 | 0.1793 | 0.1793 | 0.1785 | 0.5409 | 0.5409 | 0.0142 |
| f3 | REST_X_ALT | 6295 | 0.1707 | 0.1700 | 0.1694 | 0.5199 | 0.5181 | 0.0080 |
| f3 | MODEL_X_VOL | 6295 | 0.1713 | 0.1700 | 0.1694 | 0.5218 | 0.5181 | 0.0161 |

### 4.2 Subset `near_miss_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | EB_X_ALT | 7277 | 0.2438 | 0.2437 | 0.2441 | 0.6806 | 0.6804 | 0.0099 |
| hist_nba | FORM_X_PRICE | 7277 | 0.2437 | 0.2437 | 0.2441 | 0.6804 | 0.6804 | 0.0084 |
| hist_nba | REST_X_ALT | 7277 | 0.2443 | 0.2437 | 0.2441 | 0.6816 | 0.6804 | 0.0055 |
| hist_nhl | EB_X_ALT | 161 | 0.2234 | 0.2211 | 0.2225 | 0.6387 | 0.6344 | 0.0702 |
| hist_nhl | FORM_X_PRICE | 161 | 0.2214 | 0.2211 | 0.2225 | 0.6350 | 0.6344 | 0.0720 |
| hist_nhl | REST_X_ALT | 161 | 0.2253 | 0.2211 | 0.2225 | 0.6430 | 0.6344 | 0.0825 |
| f3 | EB_X_ALT | 8478 | 0.1321 | 0.1293 | 0.1286 | 0.4306 | 0.4200 | 0.0146 |
| f3 | FORM_X_PRICE | 6271 | 0.1202 | 0.1197 | 0.1196 | 0.3999 | 0.3978 | 0.0138 |
| f3 | REST_X_ALT | 6523 | 0.1202 | 0.1186 | 0.1184 | 0.4003 | 0.3947 | 0.0206 |
| f3 | MODEL_X_VOL | 6523 | 0.1195 | 0.1186 | 0.1184 | 0.3970 | 0.3947 | 0.0150 |

**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**
- **1206 calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = 0.00000020.
- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): 10**; **0** versus fitted `base_fit` or raw `market_raw`.

| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |
|---|---|---|---|---|---|---:|---:|---|---:|---:|
| f3 | KXNCAAMBSPREAD | EB_X_ALT | near_miss_no | brier | served_model | 732 | -0.02528 | [-0.03545, -0.01414] | 0.00336 | 0.03341 |
| f3 | KXNCAAMBSPREAD | EB_X_ALT | near_miss_no | logloss | served_model | 732 | -0.08040 | [-0.11876, -0.04849] | 0.00106 | 0.00844 |
| f3 | KXNCAAMBSPREAD | EB_X_ALT | near_miss_yes | brier | served_model | 732 | -0.02528 | [-0.03671, -0.01427] | 0.00336 | 0.03341 |
| f3 | KXNCAAMBSPREAD | EB_X_ALT | near_miss_yes | logloss | served_model | 732 | -0.08040 | [-0.11708, -0.04821] | 0.00106 | 0.00844 |
| f3 | ALL | FORM_X_PRICE | all_yes | brier | served_model | 12309 | -0.00365 | [-0.00500, -0.00206] | 0.00006 | 0.00031 |
| f3 | ALL | FORM_X_PRICE | all_yes | logloss | served_model | 12309 | -0.01006 | [-0.01423, -0.00696] | 0.00033 | 0.00200 |
| f3 | ALL | FORM_X_PRICE | main_no | brier | served_model | 4882 | -0.00490 | [-0.00646, -0.00282] | 0.00006 | 0.00029 |
| f3 | ALL | FORM_X_PRICE | main_no | logloss | served_model | 4882 | -0.01273 | [-0.01678, -0.00838] | 0.00006 | 0.00027 |
| f3 | ALL | FORM_X_PRICE | main_yes | brier | served_model | 4882 | -0.00490 | [-0.00674, -0.00282] | 0.00006 | 0.00029 |
| f3 | ALL | FORM_X_PRICE | main_yes | logloss | served_model | 4882 | -0.01273 | [-0.01743, -0.00786] | 0.00006 | 0.00027 |

- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): 0**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.

## 5. ROI at real asks / consensus asks, near-miss lines and inverse side

ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All 134 ROI cells are in `multiple_testing_ledger_roi.csv`.
- **ROI multiple-testing result:** 25 of 134 cells have positive point ROI; **0** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).

### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)

| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| f3 | EB_X_ALT | main_no | 1202 | -5.37 | [-10.5, -0.5] | 0.980 | 0.434 | 0.999 |
| f3 | EB_X_ALT | main_yes | 1491 | -8.46 | [-14.4, -1.7] | 0.996 | 0.371 | 1.000 |
| f3 | EB_X_ALT | near_miss_no | 1849 | -3.78 | [-10.1, 0.8] | 0.968 | 0.120 | 0.993 |
| f3 | EB_X_ALT | near_miss_yes | 1971 | -0.08 | [-6.6, 8.3] | 0.514 | 0.004 | 0.755 |
| f3 | FORM_X_PRICE | main_no | 495 | -2.23 | [-11.4, 7.3] | 0.761 | 0.371 | 0.902 |
| f3 | FORM_X_PRICE | main_yes | 1077 | -8.16 | [-16.1, -0.9] | 0.996 | 0.470 | 1.000 |
| f3 | FORM_X_PRICE | near_miss_no | 616 | -4.37 | [-13.4, 6.8] | 0.849 | 0.394 | 0.946 |
| f3 | FORM_X_PRICE | near_miss_yes | 1214 | -4.24 | [-14.0, 6.2] | 0.813 | 0.108 | 0.929 |
| f3 | MODEL_X_VOL | main_no | 454 | -4.31 | [-10.0, 1.0] | 0.916 | 0.610 | 0.984 |
| f3 | MODEL_X_VOL | main_yes | 1281 | -10.05 | [-18.5, -2.2] | 0.996 | 0.534 | 1.000 |
| f3 | MODEL_X_VOL | near_miss_no | 582 | -5.80 | [-12.5, 3.3] | 0.932 | 0.462 | 0.991 |
| f3 | MODEL_X_VOL | near_miss_yes | 1178 | -3.42 | [-11.9, 4.5] | 0.857 | 0.143 | 0.947 |
| f3 | REST_X_ALT | main_no | 1056 | -4.49 | [-9.7, 0.9] | 0.956 | 0.490 | 0.991 |
| f3 | REST_X_ALT | main_yes | 969 | -8.28 | [-16.4, 0.6] | 1.000 | 0.470 | 1.000 |
| f3 | REST_X_ALT | near_miss_no | 492 | -5.57 | [-16.0, 6.3] | 0.908 | 0.494 | 0.980 |
| f3 | REST_X_ALT | near_miss_yes | 1782 | -4.84 | [-13.7, 2.5] | 0.869 | 0.064 | 0.953 |
| hist_nba | EB_X_ALT | main_no | 19 | -31.41 | [-66.5, 16.2] | 0.912 | 0.789 | 0.982 |
| hist_nba | EB_X_ALT | near_miss_no | 6 | -6.11 | [-54.5, 41.7] | 0.701 | 0.693 | 0.870 |
| hist_nba | FORM_X_PRICE | main_no | 87 | -5.32 | [-27.1, 14.5] | 0.665 | 0.339 | 0.852 |
| hist_nba | FORM_X_PRICE | near_miss_no | 11 | 65.78 | [4.4, 125.1] | 0.012 | 0.016 | 0.093 |
| hist_nba | REST_X_ALT | main_no | 39 | 14.58 | [-14.4, 47.3] | 0.199 | 0.100 | 0.427 |
| hist_nba | REST_X_ALT | near_miss_no | 225 | 0.37 | [-10.4, 12.0] | 0.502 | 0.227 | 0.750 |
| hist_nba | REST_X_ALT | near_miss_yes | 33 | -13.76 | [-45.6, 16.3] | 0.757 | 0.522 | 0.902 |
| hist_nhl | EB_X_ALT | main_no | 11 | 1.99 | [-55.6, 50.6] | 0.498 | 0.398 | 0.747 |
| hist_nhl | EB_X_ALT | near_miss_no | 26 | -12.61 | [-46.3, 20.3] | 0.829 | 0.689 | 0.931 |
| hist_nhl | EB_X_ALT | near_miss_yes | 10 | -23.40 | [-83.1, 40.5] | 0.821 | 0.382 | 0.929 |
| hist_nhl | FORM_X_PRICE | main_no | 305 | -8.94 | [-20.9, 1.9] | 0.940 | 0.737 | 0.991 |
| hist_nhl | FORM_X_PRICE | main_yes | 59 | -19.05 | [-37.4, 1.1] | 0.976 | 0.677 | 0.998 |
| hist_nhl | REST_X_ALT | main_no | 7 | 9.22 | [-50.0, 52.4] | 0.343 | 0.331 | 0.605 |
| hist_nhl | REST_X_ALT | near_miss_no | 8 | -0.31 | [-55.1, 62.7] | 0.514 | 0.390 | 0.755 |
| hist_nhl | REST_X_ALT | near_miss_yes | 15 | -25.46 | [-80.1, 10.8] | 0.892 | 0.398 | 0.967 |

**Near-miss and inverse-side reading:** 0 near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range -4.84% to -0.08%; near-miss no ROI range -5.80% to -3.78%. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.

## 6. Multiple-testing ledger and frozen evaluator

- **Local global ledger:** 1206 calibration cells + 134 ROI cells = 1340 tested cells; BH and Holm applied globally across both sets.
- **Frozen evaluator variant-level log rows:** 40 calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.
- Frozen evaluator outcomes: 40/40 evaluated; label sanity FAIL = 0; median n = 7277; max n = 46299.
- **Blind recompute check:** `blind_recompute.py` on temporary F3 EB_X_ALT_f3_main_yes predictions (deleted after check) returned rc=0; result = `REPRO_OK_NO_EDGE`. Full compact record in `blind_recompute_summary.json`.

## 7. Why the family did not produce an edge

1. The market-anchored base already captures most signal; added stage-5 interaction features (EB residual x alt geometry, prior form x price curvature, schedule x alt geometry, served-model gap x volatility) do not beat fitted base or raw market calibration after multiple-testing correction. The v1 stage-4 variants (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) likewise produced no edge, so neither interaction stage rescues the family.
2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.
3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.

## 8. Files and disk hygiene

| File | Purpose |
|---|---|
| `FBQ-FS-20261229-1819-0138_ml_feature_models_v2.md` | This v2 refill report (v1 report left untouched) |
| `FBQ-FS-20261229-1819-0138_ml_feature_models_v2.json` | Compact final metrics JSON (sanitized, no non-finite values) |
| `fbq_fs_20261229_1819_0138_v2_work/prep_v2.py` | Copies v1 pipeline scripts into v2 work dir and patches to the 4 new stage-5 variants (asserted replacements; v1 untouched) |
| `fbq_fs_20261229_1819_0138_v2_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |
| `fbq_fs_20261229_1819_0138_v2_work/bench_wf.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |
| `fbq_fs_20261229_1819_0138_v2_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |
| `fbq_fs_20261229_1819_0138_v2_work/build_inputs_summary.json` | Input coverage summary |
| `fbq_fs_20261229_1819_0138_v2_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |
| `fbq_fs_20261229_1819_0138_v2_work/calibration_summary.csv` | 144-row calibration summary |
| `fbq_fs_20261229_1819_0138_v2_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |
| `fbq_fs_20261229_1819_0138_v2_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |
| `fbq_fs_20261229_1819_0138_v2_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |
| `fbq_fs_20261229_1819_0138_v2_work/blind_recompute_summary.json` | Blind recompute record |

**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.

## 9. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. New causal ML variants tested on ALL sports: EB_X_ALT, FORM_X_PRICE, REST_X_ALT, MODEL_X_VOL (4 variants; 1206 calibration cells, 134 ROI cells).
3. F3 real-ask OOS: 21 ET dates, 27,532 contract rows from full multi-date quote_time_log+results coverage (64,441 side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.
4. Calibration: 10 BH+Holm beneficial survivors (0 vs fitted base or raw market); 0 significant harmful cells.
5. ROI/near-miss: 0/134 ROI cells pass the gate; near-miss yes/no and inverse-side cells survive only if listed above.
6. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted, no SQLite/live/credential/git actions.
