# FBQ-FS-20261229-1819-0138 - ml_feature_models (ALL) - v3 refill

- **Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- **Resolution:** Strongest counterargument: 18 calibration cells survive global BH+Holm (baselines: {'served_model': 18}); 0 of them beat fitted base_fit or raw market_raw. No ROI cell survives the gate.
- **Study / family / sport:** FBQ-FS-20261229-1819-0138 / ml_feature_models / ALL (NBA, NHL, NCAAB)
- **Data cutoff:** <= 2026-12-26 (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)
- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.

## 1. Hypothesis and new variants

This is a **v3 refill** of study FBQ-FS-20261229-1819-0138: the untracked v1 (variants MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) and v2 (variants EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) reports are left untouched per the no-overwrite guard, and this refill tests four NEW stage-6 variants (Kalman state, minutes acceleration, alt-curve asymmetry, hierarchical empirical-Bayes) not tested in 0018 (SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO), 0045 (CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID), 0066 (SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT), 0138-v1, or 0138-v2. All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows, using the identical walk-forward protocol, datasets and gates as v1/v2 for comparability.

| Variant | Inspiration | Features (all strictly causal/prior) |
|---|---|---|
| KALMAN_STATE | FBQ-368 / FBQ-42; time-series state-space smoothing of prior player form | Causal local-linear-trend Kalman filter on prior player primary-stat sequence: level relative to line, trend z, prior standardized innovation, state sd (all strictly prior rows) |
| MIN_ACCEL | FBQ-42 / FBQ-368; second-order minutes regime acceleration | Prior minutes acceleration (m3-m10 drift change), m3/m10 ratio, shocked deviation from m3, and short/long minutes vol ratio (strictly prior rows) |
| ALT_ASYM | IDEA-375 / FBQ-504; alt-rung curve asymmetry/skew | Pregame mid-only up-slope minus down-slope, normalized skew ratio, and side-specific second-difference curvature across adjacent/gapped rungs |
| EB_HIERARCH | FBQ-145; hierarchical player identity across markets | Player-level empirical-Bayes prior residual across markets/rungs (parent), entity-minus-player and series-minus-player gaps, plus recent-5 prior-date player residual (strictly prior dates) |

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
- **Feature causality:** stage-6 (v3) features use strictly prior-only inputs, namely: local-linear-trend Kalman filter state on prior player stat sequence (level relative to line, trend z, prior standardized innovation, state sd); prior minutes acceleration/regime features (m3-m10 drift change, m3/m10 ratio, shocked deviation, short/long vol ratio); alt-rung curve asymmetry/skew and side-specific curvature from pregame mid only; hierarchical player-level empirical-Bayes prior residual across markets/rungs (parent) with entity-minus-player and series-minus-player gaps and recent-5 residual; all sequences shifted to exclude current game; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used; new variants use strictly prior-only inputs (prior box/contract sequences shifted to exclude current game, prior-date EB hierarchy, pregame mid-only alt geometry); no same-game/current outcome used
- **Feature coverage (fraction non-null):** hist_nba: iv3_kal_rel_line=0.990, iv3_kal_trend_z=0.990, iv3_kal_innov=0.990, iv3_kal_sd=0.990, iv3_min_accel=0.980, iv3_min_ratio=0.990, iv3_min_shock=0.990, iv3_min_volratio=1.000, iv3_alt_skew=0.014, iv3_alt_skew_rel=0.014, iv3_alt_up_curv=0.014, iv3_alt_dn_curv=0.014, iv3_ebh_player_resid=1.000, iv3_ebh_gap=1.000, iv3_ebh_series_gap=1.000, iv3_ebh_player_recent=1.000; hist_nhl: iv3_kal_rel_line=0.917, iv3_kal_trend_z=0.917, iv3_kal_innov=0.917, iv3_kal_sd=0.917, iv3_ebh_player_resid=1.000, iv3_ebh_gap=1.000, iv3_ebh_series_gap=1.000, iv3_ebh_player_recent=1.000; f3: iv3_kal_rel_line=0.556, iv3_kal_trend_z=0.556, iv3_kal_innov=0.556, iv3_kal_sd=0.556, iv3_min_accel=0.517, iv3_min_ratio=0.556, iv3_min_shock=0.555, iv3_min_volratio=0.598, iv3_alt_skew=0.405, iv3_alt_skew_rel=0.405, iv3_alt_up_curv=0.405, iv3_alt_dn_curv=0.405, iv3_ebh_player_resid=1.000, iv3_ebh_gap=1.000, iv3_ebh_series_gap=1.000, iv3_ebh_player_recent=1.000

## 4. OOS calibration results (pooled ALL groups)

Full 142-row summary is in `calibration_summary.csv`; 1214 paired calibration cells are in `multiple_testing_ledger_calibration.csv`.

### 4.1 Subset `main_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | KALMAN_STATE | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6834 | 0.6833 | 0.0044 |
| hist_nba | MIN_ACCEL | 46299 | 0.2453 | 0.2452 | 0.2454 | 0.6836 | 0.6833 | 0.0044 |
| hist_nba | EB_HIERARCH | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6835 | 0.6833 | 0.0048 |
| hist_nhl | KALMAN_STATE | 9032 | 0.2422 | 0.2421 | 0.2422 | 0.6773 | 0.6770 | 0.0172 |
| hist_nhl | EB_HIERARCH | 9032 | 0.2427 | 0.2421 | 0.2422 | 0.6783 | 0.6770 | 0.0163 |
| f3 | KALMAN_STATE | 6295 | 0.1714 | 0.1700 | 0.1694 | 0.5229 | 0.5181 | 0.0156 |
| f3 | MIN_ACCEL | 6295 | 0.1708 | 0.1700 | 0.1694 | 0.5206 | 0.5181 | 0.0208 |
| f3 | ALT_ASYM | 6263 | 0.1836 | 0.1833 | 0.1822 | 0.5500 | 0.5494 | 0.0113 |
| f3 | EB_HIERARCH | 7676 | 0.1829 | 0.1750 | 0.1741 | 0.5519 | 0.5292 | 0.0327 |

### 4.2 Subset `near_miss_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | KALMAN_STATE | 7277 | 0.2440 | 0.2437 | 0.2441 | 0.6810 | 0.6804 | 0.0030 |
| hist_nba | MIN_ACCEL | 7277 | 0.2437 | 0.2437 | 0.2441 | 0.6804 | 0.6804 | 0.0111 |
| hist_nba | EB_HIERARCH | 7277 | 0.2439 | 0.2437 | 0.2441 | 0.6807 | 0.6804 | 0.0055 |
| hist_nhl | KALMAN_STATE | 161 | 0.2208 | 0.2211 | 0.2225 | 0.6336 | 0.6344 | 0.0674 |
| hist_nhl | EB_HIERARCH | 161 | 0.2204 | 0.2211 | 0.2225 | 0.6329 | 0.6344 | 0.1070 |
| f3 | KALMAN_STATE | 6523 | 0.1196 | 0.1186 | 0.1184 | 0.3985 | 0.3947 | 0.0114 |
| f3 | MIN_ACCEL | 6523 | 0.1188 | 0.1186 | 0.1184 | 0.3955 | 0.3947 | 0.0106 |
| f3 | ALT_ASYM | 8226 | 0.1310 | 0.1305 | 0.1298 | 0.4249 | 0.4232 | 0.0132 |
| f3 | EB_HIERARCH | 8478 | 0.1356 | 0.1293 | 0.1286 | 0.4405 | 0.4200 | 0.0286 |

**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**
- **1214 calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = 0.00000000.
- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): 18**; **0** versus fitted `base_fit` or raw `market_raw`.

| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |
|---|---|---|---|---|---|---:|---:|---|---:|---:|
| f3 | ALL | ALT_ASYM | all_yes | brier | served_model | 18214 | -0.00547 | [-0.00733, -0.00367] | 0.00000 | 0.00002 |
| f3 | ALL | ALT_ASYM | all_yes | logloss | served_model | 18214 | -0.01812 | [-0.02468, -0.01233] | 0.00001 | 0.00003 |
| f3 | ALL | ALT_ASYM | main_no | brier | served_model | 5863 | -0.00678 | [-0.00904, -0.00468] | 0.00000 | 0.00001 |
| f3 | ALL | ALT_ASYM | main_no | logloss | served_model | 5863 | -0.01864 | [-0.02452, -0.01257] | 0.00000 | 0.00000 |
| f3 | ALL | ALT_ASYM | main_yes | brier | served_model | 5863 | -0.00678 | [-0.00899, -0.00485] | 0.00000 | 0.00001 |
| f3 | ALL | ALT_ASYM | main_yes | logloss | served_model | 5863 | -0.01864 | [-0.02492, -0.01301] | 0.00000 | 0.00000 |
| f3 | ALL | ALT_ASYM | near_miss_no | brier | served_model | 7709 | -0.00508 | [-0.00721, -0.00308] | 0.00009 | 0.00075 |
| f3 | KXNCAAMBSPREAD | ALT_ASYM | near_miss_no | brier | served_model | 732 | -0.02477 | [-0.03436, -0.01414] | 0.00257 | 0.04304 |
| f3 | ALL | ALT_ASYM | near_miss_no | logloss | served_model | 7709 | -0.01575 | [-0.02207, -0.00980] | 0.00011 | 0.00110 |
| f3 | KXNCAAMBSPREAD | ALT_ASYM | near_miss_no | logloss | served_model | 732 | -0.07869 | [-0.11672, -0.04603] | 0.00093 | 0.01186 |
| f3 | ALL | ALT_ASYM | near_miss_yes | brier | served_model | 7709 | -0.00508 | [-0.00709, -0.00330] | 0.00009 | 0.00075 |
| f3 | KXNCAAMBSPREAD | ALT_ASYM | near_miss_yes | brier | served_model | 732 | -0.02477 | [-0.03593, -0.01379] | 0.00257 | 0.04304 |
| f3 | ALL | ALT_ASYM | near_miss_yes | logloss | served_model | 7709 | -0.01575 | [-0.02122, -0.01057] | 0.00011 | 0.00110 |
| f3 | KXNCAAMBSPREAD | ALT_ASYM | near_miss_yes | logloss | served_model | 732 | -0.07869 | [-0.11503, -0.04766] | 0.00093 | 0.01186 |
| f3 | ALL | MIN_ACCEL | all_yes | brier | served_model | 13957 | -0.00313 | [-0.00457, -0.00155] | 0.00093 | 0.01195 |
| f3 | ALL | MIN_ACCEL | all_yes | logloss | served_model | 13957 | -0.00912 | [-0.01229, -0.00483] | 0.00155 | 0.02146 |
| f3 | ALL | MIN_ACCEL | near_miss_no | logloss | served_model | 6518 | -0.01015 | [-0.01478, -0.00523] | 0.00257 | 0.04573 |
| f3 | ALL | MIN_ACCEL | near_miss_yes | logloss | served_model | 6518 | -0.01015 | [-0.01468, -0.00534] | 0.00257 | 0.04573 |

- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): 0**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.

## 5. ROI at real asks / consensus asks, near-miss lines and inverse side

ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All 146 ROI cells are in `multiple_testing_ledger_roi.csv`.
- **ROI multiple-testing result:** 23 of 146 cells have positive point ROI; **0** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).

### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)

| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| f3 | ALT_ASYM | main_no | 1046 | -2.50 | [-8.6, 3.9] | 0.829 | 0.175 | 0.950 |
| f3 | ALT_ASYM | main_yes | 1335 | -6.20 | [-12.3, 0.3] | 0.980 | 0.311 | 1.000 |
| f3 | ALT_ASYM | near_miss_no | 1199 | -3.40 | [-9.3, 3.5] | 0.873 | 0.143 | 0.963 |
| f3 | ALT_ASYM | near_miss_yes | 1669 | -10.73 | [-16.8, -3.2] | 1.000 | 0.673 | 1.000 |
| f3 | EB_HIERARCH | main_no | 1327 | -4.56 | [-8.8, -0.3] | 0.996 | 0.446 | 1.000 |
| f3 | EB_HIERARCH | main_yes | 2666 | -9.74 | [-15.2, -4.3] | 1.000 | 0.426 | 1.000 |
| f3 | EB_HIERARCH | near_miss_no | 1303 | -5.72 | [-12.2, 2.3] | 0.968 | 0.406 | 0.999 |
| f3 | EB_HIERARCH | near_miss_yes | 2802 | -3.71 | [-9.8, 1.8] | 0.908 | 0.008 | 0.981 |
| f3 | KALMAN_STATE | main_no | 1104 | -2.86 | [-7.9, 2.0] | 0.920 | 0.414 | 0.986 |
| f3 | KALMAN_STATE | main_yes | 1670 | -7.95 | [-15.1, -0.3] | 0.996 | 0.251 | 1.000 |
| f3 | KALMAN_STATE | near_miss_no | 821 | -4.93 | [-14.7, 6.4] | 0.837 | 0.438 | 0.952 |
| f3 | KALMAN_STATE | near_miss_yes | 1537 | -3.83 | [-12.2, 3.9] | 0.916 | 0.048 | 0.986 |
| f3 | MIN_ACCEL | main_no | 873 | -7.90 | [-13.8, -1.9] | 1.000 | 0.920 | 1.000 |
| f3 | MIN_ACCEL | main_yes | 1544 | -7.90 | [-14.9, -0.3] | 0.992 | 0.231 | 1.000 |
| f3 | MIN_ACCEL | near_miss_no | 824 | -7.63 | [-15.7, 0.4] | 0.964 | 0.657 | 0.999 |
| f3 | MIN_ACCEL | near_miss_yes | 1367 | -6.46 | [-13.3, 1.3] | 0.944 | 0.247 | 0.997 |
| hist_nba | EB_HIERARCH | main_no | 535 | -6.31 | [-14.3, 1.3] | 0.920 | 0.386 | 0.986 |
| hist_nba | EB_HIERARCH | near_miss_no | 88 | 0.99 | [-16.7, 19.5] | 0.454 | 0.231 | 0.691 |
| hist_nba | KALMAN_STATE | main_no | 402 | -3.53 | [-13.0, 4.6] | 0.797 | 0.231 | 0.929 |
| hist_nba | KALMAN_STATE | near_miss_no | 85 | -12.06 | [-35.0, 9.5] | 0.888 | 0.649 | 0.971 |
| hist_nba | MIN_ACCEL | main_no | 1152 | -10.41 | [-15.1, -3.9] | 1.000 | 0.873 | 1.000 |
| hist_nba | MIN_ACCEL | main_yes | 12 | -17.02 | [-74.1, 32.8] | 0.797 | 0.610 | 0.929 |
| hist_nba | MIN_ACCEL | near_miss_no | 178 | 0.94 | [-11.4, 15.2] | 0.458 | 0.139 | 0.691 |
| hist_nhl | EB_HIERARCH | main_no | 972 | -5.44 | [-11.5, 0.3] | 0.964 | 0.498 | 0.999 |
| hist_nhl | EB_HIERARCH | main_yes | 80 | -8.81 | [-28.2, 11.9] | 0.833 | 0.343 | 0.950 |
| hist_nhl | EB_HIERARCH | near_miss_no | 6 | 83.05 | [15.3, 139.2] | 0.020 | 0.008 | 0.124 |
| hist_nhl | KALMAN_STATE | main_no | 238 | -5.62 | [-16.4, 5.7] | 0.857 | 0.410 | 0.963 |
| hist_nhl | KALMAN_STATE | main_yes | 50 | -12.54 | [-38.8, 14.8] | 0.829 | 0.506 | 0.950 |

**Near-miss and inverse-side reading:** 0 near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range -10.73% to -3.71%; near-miss no ROI range -7.63% to -3.40%. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.

## 6. Multiple-testing ledger and frozen evaluator

- **Local global ledger:** 1214 calibration cells + 146 ROI cells = 1360 tested cells; BH and Holm applied globally across both sets.
- **Frozen evaluator variant-level log rows:** 36 calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.
- Frozen evaluator outcomes: 36/36 evaluated; label sanity FAIL = 0; median n = 7277; max n = 46299.
- **Blind recompute check:** `blind_recompute.py` on temporary F3 KALMAN_STATE_f3_main_yes predictions (deleted after check) returned rc=0; result = `REPRO_OK_NO_EDGE`. Full compact record in `blind_recompute_summary.json`.

## 7. Why the family did not produce an edge

1. The market-anchored base already captures most signal; added stage-6 variants (Kalman state, minutes acceleration, alt-curve asymmetry, hierarchical empirical-Bayes) do not beat fitted base or raw market calibration after multiple-testing correction. The v1 stage-4 variants (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL) and v2 stage-5 interaction variants (EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) likewise produced no edge, so no tested refill stage rescues the family.
2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.
3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.

## 8. Files and disk hygiene

| File | Purpose |
|---|---|
| `FBQ-FS-20261229-1819-0138_ml_feature_models_v3.md` | This v3 refill report (v1 and v2 reports left untouched) |
| `FBQ-FS-20261229-1819-0138_ml_feature_models_v3.json` | Compact final metrics JSON (sanitized, no non-finite values) |
| `fbq_fs_20261229_1819_0138_v3_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |
| `fbq_fs_20261229_1819_0138_v3_work/bench_wf.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |
| `fbq_fs_20261229_1819_0138_v3_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |
| `fbq_fs_20261229_1819_0138_v3_work/build_inputs_summary.json` | Input coverage summary |
| `fbq_fs_20261229_1819_0138_v3_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |
| `fbq_fs_20261229_1819_0138_v3_work/calibration_summary.csv` | 142-row calibration summary |
| `fbq_fs_20261229_1819_0138_v3_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |
| `fbq_fs_20261229_1819_0138_v3_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |
| `fbq_fs_20261229_1819_0138_v3_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |
| `fbq_fs_20261229_1819_0138_v3_work/blind_recompute_summary.json` | Blind recompute record |

**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.

## 9. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. New causal ML variants tested on ALL sports: KALMAN_STATE, MIN_ACCEL, ALT_ASYM, EB_HIERARCH (4 variants; 1214 calibration cells, 146 ROI cells).
3. F3 real-ask OOS: 21 ET dates, 27,532 contract rows from full multi-date quote_time_log+results coverage (64,441 side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.
4. Calibration: 18 BH+Holm beneficial survivors (0 vs fitted base or raw market); 0 significant harmful cells.
5. ROI/near-miss: 0/146 ROI cells pass the gate; near-miss yes/no and inverse-side cells survive only if listed above.
6. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted, no SQLite/live/credential/git actions.
