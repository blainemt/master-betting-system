# FBQ-FS-20261228-1733-0018 - ml_feature_models (ALL)

- **Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- **Resolution:** Strongest counterargument: 14 calibration cells survive global BH+Holm, all versus the served F3 model (`served_model`, min q_BH 0.0007, min Holm 0.0084). None of these beats the fitted base logistic or raw market: 0 beneficial cells vs base_fit/market_raw. On common F3 main_yes rows (n = 7,263), the served model has Brier 0.17943 vs base 0.17355 and market mid 0.17285, so the survivor edge is mostly the served model's miscalibration. No ROI cell survives the gate.
- **Study / family / sport:** FBQ-FS-20261228-1733-0018 / ml_feature_models / ALL (NBA, NHL, NCAAB)
- **Data cutoff:** <= 2026-12-26 (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)
- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.

## 1. Hypothesis and new variants

Inspired by untested audit rows FBQ-368 (player-trajectory state-space / role-form shifts), FBQ-145 (persistent player identity/market bias), and FBQ-42 (minutes drift). All models are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows.

| Variant | Inspiration | Features (all strictly causal/prior) |
|---|---|---|
| SS_FORM | FBQ-368 | Player state-space feature form: prior stat relative to line, trend z, innovation; prior box-minute level/trend/vol, played/starter rates |
| EB_BIAS | FBQ-145 | Empirical-Bayes shrunk prior outcome-minus-market residual by player entity and by series, with prior sample sizes |
| MIN_DRIFT | FBQ-42 | Prior 3-game vs 10-game minutes drift, starter-rate drift, prior games played, late-game minutes interaction, projection minus prior box minutes where available |
| SS_COMBO | combined | Union of SS_FORM + EB_BIAS + MIN_DRIFT features |

Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features with feature-missing indicators and median-0 imputation in train folds. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.

## 2. Data provenance, guardrails and F3 coverage

- **F3 (Dec-2026):** built from the full multi-date quote_time_log + results JSONL derived F3 panel (not a single-date combos file). After cutoff: **21 ET dates** (2026-12-03..2026-12-26), **64,441 side legs**, 32,229 tickers; **27,532 contract rows** with line roles main 9,524 / near_miss 10,272 / far_alt 7,736. Gates (15+ dates, 23k+ legs) PASS. The source F3 panel has 22 ET dates/67,455 side legs through 2026-12-27; date 2026-12-27 was excluded by the study cutoff, leaving 21 dates/64,441 side legs.
- **F3 OOS coverage:** canonical Design B folds 1-3 (train 12-03..12-06 / test 12-07..12-13; train 12-03..12-13 / test 12-14..12-19; train 12-03..12-19 / test 12-21..12-26) give **17 OOS ET dates** and 21,977 contract observations (43,954 side legs; variant eligibility varies with missing features).
- **Historical:** NBA player_assists/points/rebounds/threes from NBA projection caches (four player-market scored pkl files) (real-vig consensus main, books>=2, overround 1.02-1.35); NHL player_points/player_shots_on_goal from `data/projection_cache/nhl_contracts.pkl`. Historical asks are real-vig consensus asks, not real Kalshi asks; Kalshi taker fee applied as fee sensitivity and labelled separately from F3 real asks.
- **Real-ask / fee rules:** F3 uses real Kalshi asks (both sides, spread<=0.05, ask 0.05..0.97) and exact Kalshi taker fee `ceil(7*C*P*(1-P)*100)/100`; flat 1-contract mean ROI. No synthetic `translated_main_fair` ROI/edge claims. No maker-priced claim, so no maker fill simulation is claimed.
- **ET dates:** F3 slate dates come from `game_start_utc` converted to America/New_York (fraction matching ET audit = 1.0); no UTC `[:10]` slicing.
- **Near-miss definition:** historical main = modal line per (game, player); F3 main = pregame yes-mid closest to 0.5 in rung group (or no-line game row); near-miss = adjacent rung in sorted unique lines. Inverse side = NO/under side (`main_no`, `near_miss_no`).
- **Data hygiene:** only derived parquet/pkl/csv/JSON files were read; no DB files opened. All new files are inside `/workspace/master-betting/research/freebuff_runs/`; target report names were checked with `git ls-files --error-unmatch` and are not tracked.

## 3. Walk-forward splits and leakage checks

| Dataset | Folds audited | Test period / folds | Game overlap | Max date |
|---|---|---|---|---|
| hist_nba | 8 (4 markets x 2 seasons) | 2024-25 and 2025-26 seasons (test dates 2024-10-22..2026-04-12) | 0 in all 8 | 2026-04-12 |
| hist_nhl | 6 (2 markets x 3 seasons) | 2024-25, 2025-26, 2026-27 partial (through 2026-10-20) | 0 in all 6 | 2026-10-20 |
| f3 | 21 (7 series x 3 folds) | Canonical Design B folds capped <=2026-12-26; OOS 2026-12-07..2026-12-26 | 0 in all 21 | 2026-12-26 |

- **Leakage checks:** max F3 date `2026-12-26` <= cutoff; F3 ET-date match fraction `1.0`; train/test game overlap is 0 for all 8 NBA, 6 NHL and 21 F3 folds; every training row precedes test rows.
- **Feature causality:** box/actual state and minutes use strict prior dates/games (shifted); EB bias uses strictly prior dates only and has zero on first date (entity_n=0 at first appearance); no same-game/current outcome enters any feature; line roles are set from pregame yes-mid only, never outcomes.
- **Historical caveat:** `md_proj_minus_box_min` is unavailable in historical files (coverage 0.0), so historical MIN_DRIFT uses box minutes only; historical NHL box minutes/starter features are unavailable (coverage 0.0), so NHL SS_FORM uses stat state-space features only and EB_BIAS/SS_COMBO rely on applicable features. F3 coverage: SS stat 0.287-0.369, minutes 0.473-0.598, EB 1.0; missingness is handled in-fold.

## 4. OOS calibration results (pooled ALL groups)

Full 168-row summary is in `calibration_summary.csv`; 1,396 paired calibration cells are in `multiple_testing_ledger_calibration.csv`.

### 4.1 Subset `main_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | SS_FORM | 46299 | 0.2455 | 0.2452 | 0.2454 | 0.6840 | 0.6833 | 0.0044 |
| hist_nba | EB_BIAS | 46299 | 0.2454 | 0.2452 | 0.2454 | 0.6837 | 0.6833 | 0.0087 |
| hist_nba | MIN_DRIFT | 46299 | 0.2453 | 0.2452 | 0.2454 | 0.6837 | 0.6833 | 0.0044 |
| hist_nba | SS_COMBO | 46299 | 0.2459 | 0.2452 | 0.2454 | 0.6848 | 0.6833 | 0.0091 |
| hist_nhl | SS_FORM | 9032 | 0.2423 | 0.2421 | 0.2422 | 0.6775 | 0.6770 | 0.0129 |
| hist_nhl | EB_BIAS | 9032 | 0.2426 | 0.2421 | 0.2422 | 0.6781 | 0.6770 | 0.0163 |
| hist_nhl | SS_COMBO | 9032 | 0.2429 | 0.2421 | 0.2422 | 0.6787 | 0.6770 | 0.0154 |
| f3 | SS_FORM | 6295 | 0.1716 | 0.1700 | 0.1694 | 0.5219 | 0.5181 | 0.0172 |
| f3 | EB_BIAS | 7676 | 0.1811 | 0.1750 | 0.1741 | 0.5483 | 0.5292 | 0.0207 |
| f3 | MIN_DRIFT | 6295 | 0.1706 | 0.1700 | 0.1694 | 0.5201 | 0.5181 | 0.0185 |
| f3 | SS_COMBO | 7676 | 0.1834 | 0.1750 | 0.1741 | 0.5564 | 0.5292 | 0.0272 |

### 4.2 Subset `near_miss_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | SS_FORM | 7277 | 0.2437 | 0.2437 | 0.2441 | 0.6803 | 0.6804 | 0.0045 |
| hist_nba | EB_BIAS | 7277 | 0.2440 | 0.2437 | 0.2441 | 0.6811 | 0.6804 | 0.0120 |
| hist_nba | MIN_DRIFT | 7277 | 0.2441 | 0.2437 | 0.2441 | 0.6812 | 0.6804 | 0.0096 |
| hist_nba | SS_COMBO | 7277 | 0.2444 | 0.2437 | 0.2441 | 0.6818 | 0.6804 | 0.0100 |
| hist_nhl | SS_FORM | 161 | 0.2196 | 0.2211 | 0.2225 | 0.6310 | 0.6344 | 0.0660 |
| hist_nhl | EB_BIAS | 161 | 0.2212 | 0.2211 | 0.2225 | 0.6347 | 0.6344 | 0.0980 |
| hist_nhl | SS_COMBO | 161 | 0.2186 | 0.2211 | 0.2225 | 0.6289 | 0.6344 | 0.0647 |
| f3 | SS_FORM | 6523 | 0.1202 | 0.1186 | 0.1184 | 0.4006 | 0.3947 | 0.0175 |
| f3 | EB_BIAS | 8478 | 0.1338 | 0.1293 | 0.1286 | 0.4363 | 0.4200 | 0.0205 |
| f3 | MIN_DRIFT | 6523 | 0.1188 | 0.1186 | 0.1184 | 0.3954 | 0.3947 | 0.0118 |
| f3 | SS_COMBO | 8478 | 0.1354 | 0.1293 | 0.1286 | 0.4428 | 0.4200 | 0.0261 |

**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**
- **1396 calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = 0.00000002.
- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): 14**. All 14 are versus `served_model` only; **0** are versus fitted `base_fit` or raw `market_raw`. On common F3 main_yes rows (n = 7,263): served model Brier 0.17943 / LogLoss 0.54240 vs fitted base 0.17355 / 0.52608 vs market mid 0.17285 / 0.52454.

| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |
|---|---|---|---|---|---|---:|---:|---|---:|---:|
| f3 | KXNCAAMBSPREAD | EB_BIAS | near_miss_no | brier | served_model | 732 | -0.02522 | [-0.03517, -0.01443] | 0.00136 | 0.03371 |
| f3 | KXNCAAMBSPREAD | EB_BIAS | near_miss_no | logloss | served_model | 732 | -0.08019 | [-0.11471, -0.04729] | 0.00071 | 0.00842 |
| f3 | KXNCAAMBSPREAD | EB_BIAS | near_miss_yes | brier | served_model | 732 | -0.02522 | [-0.03763, -0.01539] | 0.00136 | 0.03371 |
| f3 | KXNCAAMBSPREAD | EB_BIAS | near_miss_yes | logloss | served_model | 732 | -0.08019 | [-0.11502, -0.05009] | 0.00071 | 0.00842 |
| f3 | ALL | MIN_DRIFT | all_yes | brier | served_model | 13957 | -0.00322 | [-0.00457, -0.00182] | 0.00091 | 0.01168 |
| f3 | ALL | MIN_DRIFT | all_yes | logloss | served_model | 13957 | -0.00927 | [-0.01304, -0.00461] | 0.00105 | 0.01667 |
| f3 | ALL | MIN_DRIFT | near_miss_no | brier | served_model | 6518 | -0.00325 | [-0.00474, -0.00174] | 0.00136 | 0.03475 |
| f3 | ALL | MIN_DRIFT | near_miss_no | logloss | served_model | 6518 | -0.01035 | [-0.01529, -0.00579] | 0.00117 | 0.02313 |
| f3 | ALL | MIN_DRIFT | near_miss_yes | brier | served_model | 6518 | -0.00325 | [-0.00482, -0.00185] | 0.00136 | 0.03475 |
| f3 | ALL | MIN_DRIFT | near_miss_yes | logloss | served_model | 6518 | -0.01035 | [-0.01559, -0.00578] | 0.00117 | 0.02313 |
| f3 | KXNCAAMBSPREAD | SS_COMBO | near_miss_no | brier | served_model | 732 | -0.02522 | [-0.03636, -0.01471] | 0.00136 | 0.03371 |
| f3 | KXNCAAMBSPREAD | SS_COMBO | near_miss_no | logloss | served_model | 732 | -0.08019 | [-0.11569, -0.04684] | 0.00071 | 0.00842 |
| f3 | KXNCAAMBSPREAD | SS_COMBO | near_miss_yes | brier | served_model | 732 | -0.02522 | [-0.03521, -0.01383] | 0.00136 | 0.03371 |
| f3 | KXNCAAMBSPREAD | SS_COMBO | near_miss_yes | logloss | served_model | 732 | -0.08019 | [-0.10741, -0.04306] | 0.00071 | 0.00842 |

- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): 12**; most are SS_COMBO/EB_BIAS on F3 and NBA historical, showing that added features overfit or add noise relative to the market-anchored base.

## 5. ROI at real asks / consensus asks, near-miss lines and inverse side

ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All 176 ROI cells are in `multiple_testing_ledger_roi.csv`.
- **ROI multiple-testing result:** 42 of 176 cells have positive point ROI; **0** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).
- Only 1 ROI cell has q_BH <= 0.05: f3 / KXNHLPTS / MIN_DRIFT / near_miss_no with n_bets = 6, ROI = 11.98%, q_BH = 0.0423, Holm = 1.0000, placebo p = 0.096; it fails n_bets >= 50, Holm <= 0.05 and placebo p <= 0.05 (6 bets), so it is noise.

### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)

| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| f3 | EB_BIAS | main_no | 2589 | -7.46 | [-11.1, -3.8] | 1.000 | 0.825 | 1.000 |
| f3 | EB_BIAS | main_yes | 1514 | -9.14 | [-17.2, -0.7] | 0.996 | 0.239 | 1.000 |
| f3 | EB_BIAS | near_miss_no | 2925 | -6.45 | [-11.9, -1.7] | 0.992 | 0.486 | 1.000 |
| f3 | EB_BIAS | near_miss_yes | 1208 | -1.96 | [-9.0, 6.7] | 0.633 | 0.040 | 0.814 |
| f3 | MIN_DRIFT | main_no | 813 | -0.46 | [-6.1, 4.2] | 0.594 | 0.124 | 0.792 |
| f3 | MIN_DRIFT | main_yes | 1615 | -3.12 | [-10.0, 4.2] | 0.785 | 0.028 | 0.929 |
| f3 | MIN_DRIFT | near_miss_no | 744 | -1.37 | [-9.7, 7.4] | 0.590 | 0.191 | 0.791 |
| f3 | MIN_DRIFT | near_miss_yes | 1514 | -0.27 | [-10.2, 8.3] | 0.558 | 0.020 | 0.758 |
| f3 | SS_COMBO | main_no | 2988 | -4.76 | [-8.0, -1.5] | 0.996 | 0.386 | 1.000 |
| f3 | SS_COMBO | main_yes | 1975 | -9.33 | [-16.1, -0.4] | 1.000 | 0.251 | 1.000 |
| f3 | SS_COMBO | near_miss_no | 3279 | -7.32 | [-10.8, -2.7] | 0.996 | 0.625 | 1.000 |
| f3 | SS_COMBO | near_miss_yes | 1853 | 0.85 | [-6.6, 8.8] | 0.430 | 0.004 | 0.640 |
| f3 | SS_FORM | main_no | 1245 | -1.48 | [-5.5, 2.8] | 0.713 | 0.135 | 0.878 |
| f3 | SS_FORM | main_yes | 1795 | -3.60 | [-10.3, 3.6] | 0.952 | 0.012 | 0.997 |
| f3 | SS_FORM | near_miss_no | 1147 | -7.49 | [-14.0, 0.0] | 0.980 | 0.685 | 1.000 |
| f3 | SS_FORM | near_miss_yes | 1758 | -4.62 | [-11.9, 3.1] | 0.880 | 0.052 | 0.964 |
| hist_nba | EB_BIAS | main_no | 444 | -8.53 | [-18.1, 0.6] | 0.964 | 0.554 | 1.000 |
| hist_nba | EB_BIAS | near_miss_no | 90 | -8.49 | [-29.7, 10.2] | 0.789 | 0.510 | 0.931 |
| hist_nba | MIN_DRIFT | main_no | 1083 | -7.29 | [-12.5, -1.5] | 0.996 | 0.514 | 1.000 |
| hist_nba | MIN_DRIFT | main_yes | 112 | -30.49 | [-49.1, -10.9] | 1.000 | 0.980 | 1.000 |
| hist_nba | MIN_DRIFT | near_miss_no | 208 | 3.00 | [-10.2, 15.9] | 0.398 | 0.068 | 0.606 |
| hist_nba | MIN_DRIFT | near_miss_yes | 14 | -60.52 | [-87.6, -23.8] | 1.000 | 0.996 | 1.000 |
| hist_nba | SS_COMBO | main_no | 5660 | -7.59 | [-9.9, -5.5] | 1.000 | 0.645 | 1.000 |
| hist_nba | SS_COMBO | main_yes | 196 | -12.58 | [-25.4, 1.3] | 0.960 | 0.446 | 1.000 |
| hist_nba | SS_COMBO | near_miss_no | 998 | -5.73 | [-11.7, 0.4] | 0.964 | 0.339 | 1.000 |
| hist_nba | SS_COMBO | near_miss_yes | 16 | -21.27 | [-62.8, 40.1] | 0.829 | 0.514 | 0.943 |
| hist_nba | SS_FORM | main_no | 1967 | -9.38 | [-13.1, -5.3] | 1.000 | 0.825 | 1.000 |
| hist_nba | SS_FORM | main_yes | 19 | 11.52 | [-31.8, 50.9] | 0.303 | 0.127 | 0.502 |
| hist_nba | SS_FORM | near_miss_no | 318 | -5.96 | [-17.4, 4.2] | 0.900 | 0.426 | 0.970 |
| hist_nba | SS_FORM | near_miss_yes | 8 | 24.49 | [-41.9, 93.9] | 0.303 | 0.199 | 0.502 |
| hist_nhl | EB_BIAS | main_no | 25 | -24.90 | [-67.5, 12.7] | 0.956 | 0.853 | 0.999 |
| hist_nhl | EB_BIAS | main_yes | 56 | 8.88 | [-9.2, 31.5] | 0.179 | 0.032 | 0.372 |
| hist_nhl | SS_COMBO | main_no | 210 | -16.50 | [-31.2, -4.1] | 0.988 | 0.968 | 1.000 |
| hist_nhl | SS_COMBO | main_yes | 184 | -10.86 | [-21.6, 3.7] | 0.952 | 0.398 | 0.997 |
| hist_nhl | SS_COMBO | near_miss_no | 12 | 36.18 | [-15.1, 80.7] | 0.080 | 0.076 | 0.222 |
| hist_nhl | SS_FORM | main_no | 344 | -1.01 | [-10.6, 8.6] | 0.622 | 0.151 | 0.812 |
| hist_nhl | SS_FORM | main_yes | 29 | 13.33 | [-19.1, 49.6] | 0.227 | 0.056 | 0.414 |
| hist_nhl | SS_FORM | near_miss_no | 9 | 11.67 | [-38.3, 67.3] | 0.347 | 0.167 | 0.543 |

**Near-miss and inverse-side reading:** no near-miss yes or near-miss no cell survives multiple testing. Pooled F3 near-miss yes ROIs are between -4.62% and +0.85%; pooled F3 near-miss no ROIs are between -7.49% and -1.37%; historical subset betting counts are small except a few main_no/near_miss_no cells where point ROIs are negative or noisy. The inverse (NO/under) side does not rescue the family.

## 6. Multiple-testing ledger and frozen evaluator

- **Local global ledger:** 1396 calibration cells + 176 ROI cells = 1572 tested cells; BH and Holm applied globally across both sets.
- **Frozen evaluator variant-level log rows:** 44 calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.
- Frozen evaluator outcomes: 44/44 evaluated; label sanity FAIL = 0; median n = 7476; max n = 46299.
- **Blind recompute check:** `blind_recompute.py` on temporary F3 MIN_DRIFT main_yes predictions (deleted after check) returned rc=0; result = `REPRO_OK_NO_EDGE`; this confirms reproduction/no promotion edge. Full compact record in `blind_recompute_summary.json`.

## 7. Why the family did not produce an edge

1. The market-anchored base already captures most signal; candidate features either change probabilities by too little (hist_nba SS_COMBO delta ~ +0.0007 loss, significant but harmful) or add noise (F3 SS_COMBO/EB_BIAS worse than base and market).
2. The only survivors compare against the un-recalibrated served F3 model, which is less calibrated than the fitted base on the same rows; they are not a tradable edge over real asks.
3. After real Kalshi taker fees and selection, no ROI cell survives; near-miss and inverse NO sides are negative or insignificant.

## 8. Files and disk hygiene

All new artifacts are under `/workspace/master-betting/research/freebuff_runs/`; no git-tracked report was overwritten and no commit/push was made.

| Artifact | Purpose |
|---|---|
| `FBQ-FS-20261228-1733-0018_ml_feature_models.md` | This report |
| `FBQ-FS-20261228-1733-0018_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |
| `fbq_fs_20261228_1733_0018_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |
| `fbq_fs_20261228_1733_0018_work/bench_agent37.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |
| `fbq_fs_20261228_1733_0018_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |
| `fbq_fs_20261228_1733_0018_work/build_inputs_summary.json` | Input coverage summary |
| `fbq_fs_20261228_1733_0018_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |
| `fbq_fs_20261228_1733_0018_work/calibration_summary.csv` | 168-row calibration summary |
| `fbq_fs_20261228_1733_0018_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |
| `fbq_fs_20261228_1733_0018_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |
| `fbq_fs_20261228_1733_0018_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |
| `fbq_fs_20261228_1733_0018_work/blind_recompute_summary.json` | Blind recompute record |

**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.

## 9. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. New causal ML variants tested on ALL sports: SS_FORM, EB_BIAS, MIN_DRIFT, SS_COMBO (4 variants; 1396 calibration cells, 176 ROI cells).
3. F3 real-ask OOS: 17 ET dates, 21,977 contract observations from full multi-date quote_time_log+results coverage (21 dates/64,441 side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.
4. Calibration: 14 BH+Holm survivors all versus the mis-calibrated served F3 model; 0 versus fitted base or raw market; 12 significant harmful cells.
5. ROI/near-miss: 0/176 ROI cells pass the gate; near-miss yes/no and inverse-side cells do not survive real-ask + taker fee + placebo + BH/Holm.
6. Hygiene: frozen evaluator logged variant-level rows, blind recompute reproduced with no promotion edge, raw prediction dumps deleted, no SQLite/live/credential/git actions.
