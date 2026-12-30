# FBQ-FS-20261229-1819-0138 - ml_feature_models (ALL)

- **Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- **Resolution:** Strongest counterargument: 6 calibration cells survive global BH+Holm (baselines: {'served_model': 6}); 0 of them beat fitted base_fit or raw market_raw. No ROI cell survives the gate.
- **Study / family / sport:** FBQ-FS-20261229-1819-0138 / ml_feature_models / ALL (NBA, NHL, NCAAB)
- **Data cutoff:** <= 2026-12-26 (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)
- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.

## 1. Hypothesis and new variants

New variants build on remaining untested audit rows for the ml_feature_models family (not the SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO variants tested in study 0018, CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID tested in study 0045, or SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT tested in study 0066). All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows.

| Variant | Inspiration | Features (all strictly causal/prior) |
|---|---|---|
| MIN_VOL_SCHED | FBQ-121 second-order; minutes-uncertainty x schedule regimes | Prior minutes vol x b2b / team blowout / team close flags (strictly prior inputs) |
| STAT_CURV | FBQ-504 / FBQ-419 second-order; cross-stat vol x alt-rung slope/curvature | Cross-stat sequence vol x alt-rung slope and curvature (pregame mid only) |
| PRICE_LIQ | FBQ-419 microstructure second-order; half-spread x tte / spread | Half-spread x minutes-to-tip and half-spread x spread (pregame quotes only) |
| EB_AVAIL | FBQ-713 / FBQ-145 second-order; EB residual x availability | Empirical-Bayes residual x DNP / injury flag (strictly prior outcomes only) |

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
- **Feature causality:** stage-4 interaction features use strictly prior-only inputs (prior box/contract sequences, schedule flags, alt-rung slopes/curvatures, price half-spread, availability); alt-rung geometry uses pregame mid only; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used
- **Feature coverage (fraction non-null):** hist_nba: iv_minvol_b2b=0.945, iv_minvol_blowout=0.971, iv_minvol_close=0.971, iv_statvol_slope=0.371, iv_statvol_curv=0.014, iv_eb_resid_dnp=1.000; hist_nhl: iv_statvol_slope=0.084; f3: iv_minvol_b2b=0.402, iv_minvol_blowout=0.406, iv_minvol_close=0.406, iv_statvol_slope=0.475, iv_statvol_curv=0.135, iv_halfspread_tte=1.000, iv_halfspread_spread=1.000, iv_eb_resid_dnp=0.510, iv_eb_resid_injury=0.513

## 4. OOS calibration results (pooled ALL groups)

Full 123-row summary is in `calibration_summary.csv`; 1060 paired calibration cells are in `multiple_testing_ledger_calibration.csv`.

### 4.1 Subset `main_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | MIN_VOL_SCHED | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6833 | 0.6833 | 0.0035 |
| hist_nba | STAT_CURV | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6833 | 0.6833 | 0.0039 |
| hist_nba | EB_AVAIL | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6833 | 0.6833 | 0.0042 |
| hist_nhl | STAT_CURV | 2922 | 0.2467 | 0.2468 | 0.2469 | 0.6865 | 0.6866 | 0.0147 |
| f3 | MIN_VOL_SCHED | 6295 | 0.1707 | 0.1700 | 0.1694 | 0.5196 | 0.5181 | 0.0140 |
| f3 | STAT_CURV | 4882 | 0.1797 | 0.1793 | 0.1785 | 0.5422 | 0.5409 | 0.0184 |
| f3 | PRICE_LIQ | 7676 | 0.1806 | 0.1750 | 0.1741 | 0.5709 | 0.5292 | 0.0211 |
| f3 | EB_AVAIL | 4882 | 0.1811 | 0.1793 | 0.1785 | 0.5482 | 0.5409 | 0.0203 |

### 4.2 Subset `near_miss_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | MIN_VOL_SCHED | 7277 | 0.2437 | 0.2437 | 0.2441 | 0.6804 | 0.6804 | 0.0095 |
| hist_nba | STAT_CURV | 7277 | 0.2437 | 0.2437 | 0.2441 | 0.6805 | 0.6804 | 0.0071 |
| hist_nba | EB_AVAIL | 7277 | 0.2437 | 0.2437 | 0.2441 | 0.6804 | 0.6804 | 0.0084 |
| hist_nhl | STAT_CURV | 127 | 0.2290 | 0.2276 | 0.2283 | 0.6495 | 0.6476 | 0.0469 |
| f3 | MIN_VOL_SCHED | 6523 | 0.1196 | 0.1186 | 0.1184 | 0.3979 | 0.3947 | 0.0115 |
| f3 | STAT_CURV | 6271 | 0.1202 | 0.1197 | 0.1196 | 0.3993 | 0.3978 | 0.0132 |
| f3 | PRICE_LIQ | 8478 | 0.1330 | 0.1293 | 0.1286 | 0.4478 | 0.4200 | 0.0141 |
| f3 | EB_AVAIL | 6271 | 0.1210 | 0.1197 | 0.1196 | 0.4041 | 0.3978 | 0.0137 |

**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**
- **1060 calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = 0.00000099.
- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): 6**; **0** versus fitted `base_fit` or raw `market_raw`.

| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |
|---|---|---|---|---|---|---:|---:|---|---:|---:|
| f3 | ALL | STAT_CURV | all_yes | brier | served_model | 12309 | -0.00350 | [-0.00488, -0.00205] | 0.00116 | 0.00116 |
| f3 | ALL | STAT_CURV | all_yes | logloss | served_model | 12309 | -0.00983 | [-0.01418, -0.00601] | 0.00131 | 0.00261 |
| f3 | ALL | STAT_CURV | main_no | brier | served_model | 4882 | -0.00450 | [-0.00597, -0.00268] | 0.00222 | 0.00887 |
| f3 | ALL | STAT_CURV | main_no | logloss | served_model | 4882 | -0.01142 | [-0.01604, -0.00610] | 0.00223 | 0.01331 |
| f3 | ALL | STAT_CURV | main_yes | brier | served_model | 4882 | -0.00450 | [-0.00639, -0.00262] | 0.00222 | 0.00887 |
| f3 | ALL | STAT_CURV | main_yes | logloss | served_model | 4882 | -0.01142 | [-0.01614, -0.00620] | 0.00223 | 0.01331 |

- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): 0**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.

## 5. ROI at real asks / consensus asks, near-miss lines and inverse side

ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All 111 ROI cells are in `multiple_testing_ledger_roi.csv`.
- **ROI multiple-testing result:** 27 of 111 cells have positive point ROI; **0** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).

### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)

| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| f3 | EB_AVAIL | main_no | 463 | -4.86 | [-14.4, 3.3] | 0.996 | 0.681 | 1.000 |
| f3 | EB_AVAIL | main_yes | 1019 | -11.37 | [-20.1, -3.3] | 1.000 | 0.801 | 1.000 |
| f3 | EB_AVAIL | near_miss_no | 509 | -3.02 | [-11.4, 4.9] | 0.853 | 0.335 | 0.978 |
| f3 | EB_AVAIL | near_miss_yes | 1050 | 1.04 | [-8.7, 10.4] | 0.426 | 0.020 | 0.682 |
| f3 | MIN_VOL_SCHED | main_no | 759 | -4.81 | [-11.4, 1.0] | 0.944 | 0.594 | 1.000 |
| f3 | MIN_VOL_SCHED | main_yes | 1326 | -5.24 | [-12.1, 2.2] | 0.980 | 0.104 | 1.000 |
| f3 | MIN_VOL_SCHED | near_miss_no | 756 | -3.35 | [-11.9, 6.1] | 0.821 | 0.279 | 0.958 |
| f3 | MIN_VOL_SCHED | near_miss_yes | 1201 | -0.32 | [-8.9, 6.9] | 0.582 | 0.028 | 0.811 |
| f3 | PRICE_LIQ | main_no | 1408 | -6.52 | [-10.7, -2.3] | 1.000 | 0.725 | 1.000 |
| f3 | PRICE_LIQ | main_yes | 1838 | -8.09 | [-15.1, -0.8] | 0.988 | 0.223 | 1.000 |
| f3 | PRICE_LIQ | near_miss_no | 1355 | -4.76 | [-10.0, 1.0] | 0.972 | 0.299 | 1.000 |
| f3 | PRICE_LIQ | near_miss_yes | 1594 | -1.30 | [-10.2, 6.4] | 0.673 | 0.020 | 0.885 |
| f3 | STAT_CURV | main_no | 681 | -3.32 | [-9.4, 2.9] | 0.841 | 0.442 | 0.974 |
| f3 | STAT_CURV | main_yes | 1311 | -7.62 | [-15.0, -1.6] | 0.996 | 0.470 | 1.000 |
| f3 | STAT_CURV | near_miss_no | 713 | -4.08 | [-12.0, 2.6] | 0.849 | 0.390 | 0.976 |
| f3 | STAT_CURV | near_miss_yes | 1312 | -2.37 | [-10.4, 6.6] | 0.785 | 0.036 | 0.943 |
| hist_nba | MIN_VOL_SCHED | main_no | 496 | -6.83 | [-15.3, 1.0] | 0.980 | 0.430 | 1.000 |
| hist_nba | MIN_VOL_SCHED | near_miss_no | 53 | -2.70 | [-26.3, 22.0] | 0.534 | 0.398 | 0.778 |
| hist_nba | STAT_CURV | main_no | 43 | -26.23 | [-51.5, 1.1] | 0.960 | 0.880 | 1.000 |
| hist_nba | STAT_CURV | near_miss_no | 54 | 0.63 | [-28.2, 27.0] | 0.502 | 0.315 | 0.749 |
| hist_nhl | STAT_CURV | main_no | 34 | -15.18 | [-46.6, 23.1] | 0.849 | 0.725 | 0.976 |
| hist_nhl | STAT_CURV | main_yes | 14 | 10.77 | [-37.1, 60.3] | 0.382 | 0.155 | 0.637 |
| hist_nhl | STAT_CURV | near_miss_no | 36 | 9.15 | [-21.1, 39.9] | 0.319 | 0.171 | 0.562 |
| hist_nhl | STAT_CURV | near_miss_yes | 19 | -9.18 | [-47.1, 28.7] | 0.669 | 0.343 | 0.885 |

**Near-miss and inverse-side reading:** 0 near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range -2.37% to 1.04%; near-miss no ROI range -4.76% to -3.02%. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.

## 6. Multiple-testing ledger and frozen evaluator

- **Local global ledger:** 1060 calibration cells + 111 ROI cells = 1171 tested cells; BH and Holm applied globally across both sets.
- **Frozen evaluator variant-level log rows:** 32 calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.
- Frozen evaluator outcomes: 32/32 evaluated; label sanity FAIL = 0; median n = 6900; max n = 46299.
- **Blind recompute check:** `blind_recompute.py` on temporary F3 MIN_VOL_SCHED_f3_main_yes predictions (deleted after check) returned rc=0; result = `REPRO_OK_NO_EDGE`. Full compact record in `blind_recompute_summary.json`.

## 7. Why the family did not produce an edge

1. The market-anchored base already captures most signal; added stage-4 interaction features (minutes-uncertainty x schedule regimes, cross-stat vol x alt-rung slope/curvature, half-spread x tte/spread, EB residual x availability) do not beat fitted base or raw market calibration after multiple-testing correction.
2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.
3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.

## 8. Files and disk hygiene

| File | Purpose |
|---|---|
| `FBQ-FS-20261229-1819-0138_ml_feature_models.md` | This report |
| `FBQ-FS-20261229-1819-0138_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |
| `fbq_fs_20261229_1819_0138_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |
| `fbq_fs_20261229_1819_0138_work/bench_wf.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |
| `fbq_fs_20261229_1819_0138_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |
| `fbq_fs_20261229_1819_0138_work/build_inputs_summary.json` | Input coverage summary |
| `fbq_fs_20261229_1819_0138_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |
| `fbq_fs_20261229_1819_0138_work/calibration_summary.csv` | 123-row calibration summary |
| `fbq_fs_20261229_1819_0138_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |
| `fbq_fs_20261229_1819_0138_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |
| `fbq_fs_20261229_1819_0138_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |
| `fbq_fs_20261229_1819_0138_work/blind_recompute_summary.json` | Blind recompute record |

**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.

## 9. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. New causal ML variants tested on ALL sports: MIN_VOL_SCHED, STAT_CURV, PRICE_LIQ, EB_AVAIL (4 variants; 1060 calibration cells, 111 ROI cells).
3. F3 real-ask OOS: 21 ET dates, 27,532 contract rows from full multi-date quote_time_log+results coverage (64,441 side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.
4. Calibration: 6 BH+Holm beneficial survivors (0 vs fitted base or raw market); 0 significant harmful cells.
5. ROI/near-miss: 0/111 ROI cells pass the gate; near-miss yes/no and inverse-side cells survive only if listed above.
6. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted, no SQLite/live/credential/git actions.
