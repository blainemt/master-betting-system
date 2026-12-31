# FBQ-FS-20261229-1819-0138 - ml_feature_models (ALL) - v4 refill

- **Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- **Resolution:** Strongest counterargument: 3 calibration cells survive global BH+Holm (baselines: {'served_model': 3}); 0 of them beat fitted base_fit or raw market_raw. No ROI cell survives the gate.
- **Study / family / sport:** FBQ-FS-20261229-1819-0138 / ml_feature_models / ALL (NBA, NHL, NCAAB)
- **Data cutoff:** <= 2026-12-26 (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)
- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.

## 1. Hypothesis and new variants

This is a **v4 refill** of study FBQ-FS-20261229-1819-0138: the prior untracked v1 (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL), v2 (EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) and v3 (KALMAN_STATE/MIN_ACCEL/ALT_ASYM/EB_HIERARCH) reports are left untouched per the no-overwrite guard, and this refill tests four NEW stage-7 variants (usage share, calendar workload, peer rank, efficiency regression) not tested in 0018 (SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO), 0045 (CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID), 0066 (SCHEDULE_REST/PRICE_CURVATURE/LIQUIDITY_STRUCTURE/TEAM_CONTEXT), 0138-v1, 0138-v2 or 0138-v3. All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows, using the identical walk-forward protocol, datasets and gates as prior refills for comparability.

| Variant | Inspiration | Features (all strictly causal/prior) |
|---|---|---|
| USAGE_SHARE | FBQ-145 / role-usage ideas; player share of team production | Prior player share of team primary stat (pts/reb/ast/tpm/goals/sog) and team minutes from strictly prior box games: slow share level, fast-slow share track, prior standardized share innovation, prior minutes-share level |
| WORKLOAD | FBQ-121 / FBQ-42; calendar-window player load | Prior minutes summed over strictly prior 3-day and 7-day calendar windows (per-day load), load ratio to long-run minutes level, and load ratio x prior minutes volatility |
| PEER_RANK | CoS-050 / cross-sectional normalization; prior-only peer context | Cross-sectional percentile ranks within (date, series) of prior-only stat-vs-line, minutes-trend, stat-track and stat-vol features (feature-only ranks; no outcomes used) |
| EFF_REGRESSION | FBQ-419; shooting efficiency mean reversion | Recent-5 minus long-run prior FG%, 3P% and true-shooting% (strictly prior NBA box games), plus recent-minus-long prior shot-rate per minute |

Base model: `logit_mid` (historical), `logit_mid + logit_model + has_model` (F3). Candidate = fitted base + variant features; per fold, features are train-median imputed and standardized using train-fold statistics only (`prep_fit_apply`), with a >=5% any-feature coverage gate and >=2% per-feature filter. Every variant, dataset, group, subset, metric and baseline is counted in the ledgers below.

## 2. Data provenance, guardrails and F3 coverage

- **F3 (Dec-2026):** full multi-date quote_time_log + results derived F3 panel (`research/freebuff_runs/fbq880_work/f3_panel.parquet`, filtered <= 2026-12-26; not a single-date combos file). After cutoff: **21 ET dates**, **64,441 side legs**; **27,532 contract rows** after side pairing and real-ask filters. Gates (15+ dates, 23k+ legs) PASS. F3 box scores from `research/runpod_gpu/batch10_build/{nba,nhl}_box_player_games.parquet` (ET game dates).
- **Historical:** NBA player_assists/points/rebounds/threes from `data/projection_cache/nba_*_scored.pkl` (real-vig consensus main, books>=2, overround 1.02-1.35); NHL player_points/player_shots_on_goal from `data/projection_cache/nhl_contracts.pkl`. Historical asks are real-vig consensus asks, not real Kalshi asks; Kalshi taker fee applied as fee sensitivity and labelled separately from F3 real asks. Historical NBA box from `research/freebuff_runs/fbq491_work/box_all.pkl` (2023-24..2025-26, ET dates).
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
- **Feature causality:** stage-7 (v4) features use strictly prior-only inputs, namely: player share of team primary stat and team minutes computed from prior box games (slow level, fast-slow track, prior standardized innovation); calendar-window workload (prior minutes summed over prior 3/7 days divided by window, ratio to long-run minutes level, ratio x prior minutes volatility); cross-sectional peer percentile ranks within (date, series) of prior-only stat-vs-line, minutes-trend, stat-track and stat-vol features (no outcomes used); shooting-efficiency regression-to-mean (recent-5 minus long-run FG%, 3P% and true-shooting%, plus prior shot-rate track) from strictly prior NBA box games; all sequences shifted to exclude current game; no same-game/current outcome used; new variants use strictly prior-only inputs (prior box/contract sequences shifted to exclude current game, prior-date EB hierarchy, pregame mid-only alt geometry); no same-game/current outcome used
- **Feature coverage (fraction non-null):** hist_nba: iv4_share_level=1.000, iv4_share_track=1.000, iv4_share_innov=0.995, iv4_min_share_level=1.000, iv4_load3=0.902, iv4_load7=0.965, iv4_load_ratio3=0.902, iv4_load_ratio3_x_vol=0.901, iv4_peer_stat_line=0.971, iv4_peer_min_trend=0.990, iv4_peer_stat_track=0.990, iv4_peer_stat_vol=0.971, iv4_fg_hot=1.000, iv4_3p_hot=0.949, iv4_ts_hot=1.000, iv4_shot_rate_track=1.000; hist_nhl: iv4_peer_stat_line=0.769, iv4_peer_stat_track=0.917, iv4_peer_stat_vol=0.769; f3: iv4_share_level=0.510, iv4_share_track=0.510, iv4_share_innov=0.493, iv4_min_share_level=0.510, iv4_load3=0.405, iv4_load7=0.507, iv4_load_ratio3=0.405, iv4_load_ratio3_x_vol=0.401, iv4_peer_stat_line=0.369, iv4_peer_min_trend=0.556, iv4_peer_stat_track=0.463, iv4_peer_stat_vol=0.369

## 4. OOS calibration results (pooled ALL groups)

Full 116-row summary is in `calibration_summary.csv`; 932 paired calibration cells are in `multiple_testing_ledger_calibration.csv`.

### 4.1 Subset `main_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | USAGE_SHARE | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6834 | 0.6833 | 0.0037 |
| hist_nba | WORKLOAD | 46299 | 0.2453 | 0.2452 | 0.2454 | 0.6836 | 0.6833 | 0.0032 |
| hist_nba | PEER_RANK | 46299 | 0.2453 | 0.2452 | 0.2454 | 0.6836 | 0.6833 | 0.0038 |
| hist_nba | EFF_REGRESSION | 46299 | 0.2454 | 0.2452 | 0.2454 | 0.6838 | 0.6833 | 0.0049 |
| hist_nhl | PEER_RANK | 9032 | 0.2422 | 0.2421 | 0.2422 | 0.6773 | 0.6770 | 0.0156 |
| f3 | USAGE_SHARE | 4882 | 0.1804 | 0.1793 | 0.1785 | 0.5437 | 0.5409 | 0.0176 |
| f3 | WORKLOAD | 4882 | 0.1813 | 0.1793 | 0.1785 | 0.5465 | 0.5409 | 0.0195 |
| f3 | PEER_RANK | 6295 | 0.1709 | 0.1700 | 0.1694 | 0.5207 | 0.5181 | 0.0152 |

### 4.2 Subset `near_miss_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | USAGE_SHARE | 7277 | 0.2438 | 0.2437 | 0.2441 | 0.6805 | 0.6804 | 0.0049 |
| hist_nba | WORKLOAD | 7277 | 0.2439 | 0.2437 | 0.2441 | 0.6807 | 0.6804 | 0.0039 |
| hist_nba | PEER_RANK | 7277 | 0.2438 | 0.2437 | 0.2441 | 0.6806 | 0.6804 | 0.0085 |
| hist_nba | EFF_REGRESSION | 7277 | 0.2441 | 0.2437 | 0.2441 | 0.6813 | 0.6804 | 0.0086 |
| hist_nhl | PEER_RANK | 161 | 0.2209 | 0.2211 | 0.2225 | 0.6338 | 0.6344 | 0.0727 |
| f3 | USAGE_SHARE | 6271 | 0.1204 | 0.1197 | 0.1196 | 0.4002 | 0.3978 | 0.0124 |
| f3 | WORKLOAD | 6271 | 0.1205 | 0.1197 | 0.1196 | 0.4005 | 0.3978 | 0.0152 |
| f3 | PEER_RANK | 6523 | 0.1195 | 0.1186 | 0.1184 | 0.3982 | 0.3947 | 0.0128 |

**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**
- **932 calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = 0.00000793.
- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): 3**; **0** versus fitted `base_fit` or raw `market_raw`.

| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |
|---|---|---|---|---|---|---:|---:|---|---:|---:|
| f3 | ALL | USAGE_SHARE | all_yes | brier | served_model | 12309 | -0.00310 | [-0.00433, -0.00170] | 0.00344 | 0.01623 |
| f3 | KXNBAAST | USAGE_SHARE | all_yes | brier | served_model | 2341 | -0.00473 | [-0.00685, -0.00287] | 0.00344 | 0.00823 |
| f3 | KXNBAAST | USAGE_SHARE | all_yes | logloss | served_model | 2341 | -0.01316 | [-0.01849, -0.00709] | 0.00344 | 0.02817 |

- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): 10**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.

## 5. ROI at real asks / consensus asks, near-miss lines and inverse side

ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All 106 ROI cells are in `multiple_testing_ledger_roi.csv`.
- **ROI multiple-testing result:** 21 of 106 cells have positive point ROI; **0** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).

### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)

| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| f3 | PEER_RANK | main_no | 731 | -4.97 | [-11.7, 2.0] | 0.996 | 0.625 | 1.000 |
| f3 | PEER_RANK | main_yes | 1496 | -8.49 | [-15.4, -1.7] | 1.000 | 0.287 | 1.000 |
| f3 | PEER_RANK | near_miss_no | 721 | -1.85 | [-10.8, 7.2] | 0.729 | 0.179 | 0.875 |
| f3 | PEER_RANK | near_miss_yes | 1431 | -6.39 | [-14.9, 0.5] | 1.000 | 0.231 | 1.000 |
| f3 | USAGE_SHARE | main_no | 890 | -5.72 | [-11.9, 0.2] | 0.976 | 0.741 | 1.000 |
| f3 | USAGE_SHARE | main_yes | 1259 | -4.80 | [-12.4, 1.8] | 0.896 | 0.151 | 0.980 |
| f3 | USAGE_SHARE | near_miss_no | 803 | -4.79 | [-12.5, 2.9] | 0.912 | 0.371 | 0.985 |
| f3 | USAGE_SHARE | near_miss_yes | 1657 | -3.86 | [-9.8, 2.2] | 0.992 | 0.072 | 1.000 |
| f3 | WORKLOAD | main_no | 929 | -5.79 | [-10.8, 0.5] | 0.972 | 0.697 | 1.000 |
| f3 | WORKLOAD | main_yes | 1432 | -10.52 | [-18.0, -4.5] | 1.000 | 0.665 | 1.000 |
| f3 | WORKLOAD | near_miss_no | 932 | -1.30 | [-8.7, 9.0] | 0.602 | 0.120 | 0.757 |
| f3 | WORKLOAD | near_miss_yes | 1612 | -3.48 | [-10.6, 3.0] | 0.900 | 0.064 | 0.984 |
| hist_nba | EFF_REGRESSION | main_no | 1231 | -5.04 | [-9.6, 0.4] | 0.968 | 0.215 | 1.000 |
| hist_nba | EFF_REGRESSION | main_yes | 53 | -41.03 | [-62.2, -14.4] | 1.000 | 0.948 | 1.000 |
| hist_nba | EFF_REGRESSION | near_miss_no | 143 | -12.34 | [-29.5, 3.9] | 0.936 | 0.725 | 1.000 |
| hist_nba | EFF_REGRESSION | near_miss_yes | 7 | -73.16 | [-100.0, -19.5] | 0.996 | 0.936 | 1.000 |
| hist_nba | PEER_RANK | main_no | 186 | -5.09 | [-17.6, 6.0] | 0.789 | 0.351 | 0.915 |
| hist_nba | PEER_RANK | near_miss_no | 67 | 16.78 | [-7.8, 41.1] | 0.092 | 0.024 | 0.258 |
| hist_nba | USAGE_SHARE | main_no | 62 | -8.03 | [-32.0, 14.7] | 0.761 | 0.494 | 0.899 |
| hist_nba | USAGE_SHARE | near_miss_no | 12 | -25.38 | [-69.4, 22.8] | 0.829 | 0.761 | 0.939 |
| hist_nba | WORKLOAD | main_no | 599 | -9.33 | [-17.7, -1.2] | 1.000 | 0.677 | 1.000 |
| hist_nba | WORKLOAD | main_yes | 9 | -0.33 | [-60.0, 60.6] | 0.510 | 0.375 | 0.681 |
| hist_nba | WORKLOAD | near_miss_no | 150 | -2.86 | [-15.2, 10.8] | 0.645 | 0.311 | 0.796 |
| hist_nhl | PEER_RANK | main_no | 957 | -2.96 | [-8.0, 3.0] | 0.837 | 0.139 | 0.943 |

**Near-miss and inverse-side reading:** 0 near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range -6.39% to -3.48%; near-miss no ROI range -4.79% to -1.30%. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.

## 6. Multiple-testing ledger and frozen evaluator

- **Local global ledger:** 932 calibration cells + 106 ROI cells = 1038 tested cells; BH and Holm applied globally across both sets.
- **Frozen evaluator variant-level log rows:** 32 calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.
- Frozen evaluator outcomes: 32/32 evaluated; label sanity FAIL = 0; median n = 7277; max n = 46299.
- **Blind recompute check:** `blind_recompute.py` on temporary F3 USAGE_SHARE_f3_main_yes predictions (deleted after check) returned rc=0; result = `REPRO_OK_NO_EDGE`. Full compact record in `blind_recompute_summary.json`.

## 7. Why the family did not produce an edge

1. The market-anchored base already captures most signal; added stage-7 variants (usage share, calendar workload, peer rank, efficiency regression) do not beat fitted base or raw market calibration after multiple-testing correction. The prior v1 stage-4 (MIN_VOL_SCHED/STAT_CURV/PRICE_LIQ/EB_AVAIL), v2 stage-5 (EB_X_ALT/FORM_X_PRICE/REST_X_ALT/MODEL_X_VOL) and v3 stage-6 (KALMAN_STATE/MIN_ACCEL/ALT_ASYM/EB_HIERARCH) variants likewise produced no edge, so no tested refill stage rescues the family. Next branches: (a) event/lineup-level features (confirmed starting lineups, teammate injuries) rather than player-history transforms; (b) true executable multiple-book/timing microstructure signals with pre-tip quote paths.
2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.
3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.

## 8. Files and disk hygiene

| File | Purpose |
|---|---|
| `fbq-fs-20261229-1819-0138_ml_feature_models.md` | This v4 refill report (v1, v2 and v3 reports left untouched) |
| `fbq-fs-20261229-1819-0138_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |
| `fbq-fs-20261229-1819-0138_ml_feature_models.py` | Study script (v4 refill pipeline summary + copies of build/bench/finalize entrypoints) |
| `fbq_fs_20261229_1819_0138_v4_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |
| `fbq_fs_20261229_1819_0138_v4_work/bench_wf.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |
| `fbq_fs_20261229_1819_0138_v4_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |
| `fbq_fs_20261229_1819_0138_v4_work/build_inputs_summary.json` | Input coverage summary |
| `fbq_fs_20261229_1819_0138_v4_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |
| `fbq_fs_20261229_1819_0138_v4_work/calibration_summary.csv` | 116-row calibration summary |
| `fbq_fs_20261229_1819_0138_v4_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |
| `fbq_fs_20261229_1819_0138_v4_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |
| `fbq_fs_20261229_1819_0138_v4_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |
| `fbq_fs_20261229_1819_0138_v4_work/blind_recompute_summary.json` | Blind recompute record |

**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.

## 9. Five-line verified summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. New causal ML variants tested on ALL sports: USAGE_SHARE, WORKLOAD, PEER_RANK, EFF_REGRESSION (4 variants, 16 candidate features; 932 calibration cells, 106 ROI cells, all in BH+Holm ledger).
3. F3 real-ask OOS: 21 ET dates, 27,532 contract rows from full multi-date quote_time_log+results coverage (64,441 side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.
4. Calibration/ROI/near-miss: 3 BH+Holm calibration survivors (0 vs fitted base or raw market); 0/106 ROI cells pass the gate; 10 significant harmful cells.
5. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted; no SQLite opened, no live/credential/git actions.
