# FBQ-FS-20261229-0739-0066 - ml_feature_models (ALL)

- **Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- **Resolution:** Strongest counterargument: 14 calibration cells survive global BH+Holm (baselines: {'served_model': 14}); 0 of them beat fitted base_fit or raw market_raw. No ROI cell survives the gate.
- **Study / family / sport:** FBQ-FS-20261229-0739-0066 / ml_feature_models / ALL (NBA, NHL, NCAAB)
- **Data cutoff:** <= 2026-12-26 (fit only on dates <= cutoff; F3 ET dates 2026-12-03..2026-12-26)
- **Mode:** research only; no bets, no trading APIs, no SQLite opened, no credential reads, no live model edits, no git commit/push.

## 1. Hypothesis and new variants

New variants build on remaining untested audit rows for the ml_feature_models family (not the SS_FORM/EB_BIAS/MIN_DRIFT/SS_COMBO variants tested in study 0018 or CROSS_STAT/ALT_CURVE/MODEL_ASK_SHRINK/DNP_VOID tested in study 0045). All are market-anchored causal logistic recalibrations (IRLS, L2=2) on contract over/yes rows.

| Variant | Inspiration | Features (all strictly causal/prior) |
|---|---|---|
| SCHEDULE_REST | FBQ-121, FBQ-42, schedule/rest audit rows | Player and team rest days, back-to-back, 3-in-4, 4-in-6 and 7d/14d game density from strictly prior dates; prior team blowout/close rates; minutes-uncertainty x b2b/blowout/close interactions |
| PRICE_CURVATURE | calibration_probability / SCRIBD modeling ideas, IDEA-375/376 | Pregame price nonlinearity only: mid^2, mid^3, logit^2, ask-mid asymmetry, mid-bid, half-spread and half-spread x mid interactions (favorite-longshot curvature) |
| LIQUIDITY_STRUCTURE | SCRIBD microstructure ideas, FBQ-419 | Pregame spread, spread/mid, spread squared, log volume, log open interest, minutes-to-tip, tte x spread, log books, consensus overround and overround x mid |
| TEAM_CONTEXT | FBQ-477, FBQ-8, CoS-050 | Prior team game-log context: pace/points, offense, defense, win rate, abs margin, blowout rate, close-game rate, games prior and opponent prior defense (NBA blowout>=15/close<=5; NHL blowout>=3/close<=1) |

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
- **Feature causality:** cross-stat/physicality/availability features use strictly prior dates/games; alt-rung geometry uses pregame mid only; model-ask shrinkage uses served pregame model_p and quotes only; no same-game/current outcome used; new variants use strictly prior dates/games for schedule/rest and team context (prior game logs only) and pregame quotes/mid/liquidity only for price curvature and liquidity; no same-game/current outcome used
- **Feature coverage (fraction non-null):** hist_nba: ml_books=1.000, ml_overround=1.000, ml_overround_dev=1.000, ml_overround_x_mid=1.000, pc_ask_asym=1.000, pc_ask_asym_x_mid=1.000, pc_ask_minus_mid=1.000, pc_logit_sq=1.000, pc_mid_cube=1.000, pc_mid_sq=1.000, sr_b2b=0.973, sr_g3in4_prior=0.973, sr_g4in6_prior=0.973, sr_games_14d_prior=0.973, sr_games_7d_prior=0.973, sr_min_vol_x_b2b=0.945, sr_min_vol_x_blowout=0.971, sr_min_vol_x_close=0.971, sr_rest_days=0.973, sr_team_b2b=0.986, sr_team_g3in4_prior=0.986, sr_team_g4in6_prior=0.986, sr_team_games_7d_prior=0.986, sr_team_rest_days=0.986, tc_abs_margin_prior=1.000, tc_blowout_rate_prior=1.000, tc_close_rate_prior=1.000, tc_games_prior=1.000, tc_opp_def_prior=1.000, tc_opp_pts_prior=1.000, tc_team_pts_prior=1.000, tc_total_prior=1.000, tc_win_rate_prior=1.000; hist_nhl: ml_books=1.000, ml_overround=1.000, ml_overround_dev=1.000, ml_overround_x_mid=1.000, pc_ask_asym=1.000, pc_ask_asym_x_mid=1.000, pc_ask_minus_mid=1.000, pc_logit_sq=1.000, pc_mid_cube=1.000, pc_mid_sq=1.000, sr_b2b=0.926, sr_g3in4_prior=0.926, sr_g4in6_prior=0.926, sr_games_14d_prior=0.926, sr_games_7d_prior=0.926, sr_rest_days=0.926; f3: ml_log1p_tte=1.000, ml_log_oi=1.000, ml_log_volume=1.000, ml_spread=1.000, ml_spread_over_mid=1.000, ml_spread_sq=1.000, ml_spread_x_mid=1.000, ml_tte=1.000, ml_tte_x_spread=1.000, pc_ask_asym=1.000, pc_ask_asym_x_mid=1.000, pc_ask_minus_mid=1.000, pc_half_spread=1.000, pc_half_spread_x_mid=1.000, pc_logit_sq=1.000, pc_mid_cube=1.000, pc_mid_minus_bid=1.000, pc_mid_sq=1.000, sr_b2b=0.498, sr_g3in4_prior=0.498, sr_g4in6_prior=0.498, sr_games_14d_prior=0.498, sr_games_7d_prior=0.498, sr_min_vol_x_b2b=0.402, sr_min_vol_x_blowout=0.406, sr_min_vol_x_close=0.406, sr_rest_days=0.498, sr_team_b2b=0.529, sr_team_g3in4_prior=0.529, sr_team_g4in6_prior=0.529, sr_team_games_7d_prior=0.529, sr_team_rest_days=0.529, tc_abs_margin_prior=0.513, tc_blowout_rate_prior=0.513, tc_close_rate_prior=0.513, tc_games_prior=0.513, tc_opp_def_prior=0.513, tc_opp_pts_prior=0.513, tc_team_pts_prior=0.513, tc_total_prior=0.513, tc_win_rate_prior=0.513

## 4. OOS calibration results (pooled ALL groups)

Full 165-row summary is in `calibration_summary.csv`; 1366 paired calibration cells are in `multiple_testing_ledger_calibration.csv`.

### 4.1 Subset `main_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | SCHEDULE_REST | 46299 | 0.2468 | 0.2452 | 0.2454 | 0.6875 | 0.6833 | 0.0085 |
| hist_nba | PRICE_CURVATURE | 46299 | 0.2452 | 0.2452 | 0.2454 | 0.6834 | 0.6833 | 0.0039 |
| hist_nba | LIQUIDITY_STRUCTURE | 46299 | 0.2451 | 0.2452 | 0.2454 | 0.6832 | 0.6833 | 0.0042 |
| hist_nba | TEAM_CONTEXT | 46299 | 0.2456 | 0.2452 | 0.2454 | 0.6843 | 0.6833 | 0.0089 |
| hist_nhl | SCHEDULE_REST | 9032 | 0.2462 | 0.2421 | 0.2422 | 0.6866 | 0.6770 | 0.0298 |
| hist_nhl | PRICE_CURVATURE | 9032 | 0.2423 | 0.2421 | 0.2422 | 0.6775 | 0.6770 | 0.0110 |
| hist_nhl | LIQUIDITY_STRUCTURE | 9032 | 0.2422 | 0.2421 | 0.2422 | 0.6773 | 0.6770 | 0.0152 |
| f3 | SCHEDULE_REST | 6295 | 0.1897 | 0.1700 | 0.1694 | 0.5797 | 0.5181 | 0.0523 |
| f3 | PRICE_CURVATURE | 7676 | 0.1755 | 0.1750 | 0.1741 | 0.5316 | 0.5292 | 0.0105 |
| f3 | LIQUIDITY_STRUCTURE | 7676 | 0.1814 | 0.1750 | 0.1741 | 0.6041 | 0.5292 | 0.0285 |
| f3 | TEAM_CONTEXT | 4882 | 0.1830 | 0.1793 | 0.1785 | 0.5514 | 0.5409 | 0.0356 |

### 4.2 Subset `near_miss_yes` (pooled ALL)

| Dataset | Variant | n | Brier model | Brier base | Brier market | LogLoss model | LogLoss base | ECE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hist_nba | SCHEDULE_REST | 7277 | 0.2448 | 0.2437 | 0.2441 | 0.6832 | 0.6804 | 0.0062 |
| hist_nba | PRICE_CURVATURE | 7277 | 0.2438 | 0.2437 | 0.2441 | 0.6806 | 0.6804 | 0.0023 |
| hist_nba | LIQUIDITY_STRUCTURE | 7277 | 0.2438 | 0.2437 | 0.2441 | 0.6805 | 0.6804 | 0.0047 |
| hist_nba | TEAM_CONTEXT | 7277 | 0.2447 | 0.2437 | 0.2441 | 0.6824 | 0.6804 | 0.0091 |
| hist_nhl | SCHEDULE_REST | 161 | 0.2180 | 0.2211 | 0.2225 | 0.6275 | 0.6344 | 0.0750 |
| hist_nhl | PRICE_CURVATURE | 161 | 0.2219 | 0.2211 | 0.2225 | 0.6362 | 0.6344 | 0.0883 |
| hist_nhl | LIQUIDITY_STRUCTURE | 161 | 0.2215 | 0.2211 | 0.2225 | 0.6351 | 0.6344 | 0.1164 |
| f3 | SCHEDULE_REST | 6523 | 0.1319 | 0.1186 | 0.1184 | 0.4452 | 0.3947 | 0.0364 |
| f3 | PRICE_CURVATURE | 8478 | 0.1296 | 0.1293 | 0.1286 | 0.4211 | 0.4200 | 0.0114 |
| f3 | LIQUIDITY_STRUCTURE | 8478 | 0.1334 | 0.1293 | 0.1286 | 0.4664 | 0.4200 | 0.0138 |
| f3 | TEAM_CONTEXT | 6271 | 0.1223 | 0.1197 | 0.1196 | 0.4082 | 0.3978 | 0.0267 |

**Paired calibration deltas (candidate loss minus baseline loss; negative = candidate better):**
- **1366 calibration cells** across 3 datasets x variants x 5 subsets x 2 metrics x 3 baselines (base_fit, market_raw, served_model), global BH + Holm applied across calibration + ROI cells. Minimum global q_BH = 0.00000003.
- **Beneficial survivors (negative delta, both game and date CI upper < 0, q_BH <= 0.05, Holm <= 0.05): 14**; **0** versus fitted `base_fit` or raw `market_raw`.

| Dataset | Group | Variant | Subset | Metric | Baseline | n | Delta | Game 95% CI | q_BH | Holm |
|---|---|---|---|---|---|---:|---:|---|---:|---:|
| f3 | ALL | PRICE_CURVATURE | all_yes | brier | served_model | 19862 | -0.00497 | [-0.00685, -0.00309] | 0.00002 | 0.00024 |
| f3 | ALL | PRICE_CURVATURE | all_yes | logloss | served_model | 19862 | -0.01604 | [-0.02214, -0.01135] | 0.00004 | 0.00081 |
| f3 | ALL | PRICE_CURVATURE | main_no | brier | served_model | 7263 | -0.00526 | [-0.00730, -0.00312] | 0.00003 | 0.00041 |
| f3 | KXNBAAST | PRICE_CURVATURE | main_no | brier | served_model | 1129 | -0.00637 | [-0.00963, -0.00395] | 0.00062 | 0.03194 |
| f3 | ALL | PRICE_CURVATURE | main_no | logloss | served_model | 7263 | -0.01366 | [-0.01932, -0.00853] | 0.00006 | 0.00162 |
| f3 | ALL | PRICE_CURVATURE | main_yes | brier | served_model | 7263 | -0.00526 | [-0.00693, -0.00344] | 0.00003 | 0.00041 |
| f3 | KXNBAAST | PRICE_CURVATURE | main_yes | brier | served_model | 1129 | -0.00637 | [-0.00923, -0.00350] | 0.00062 | 0.03194 |
| f3 | ALL | PRICE_CURVATURE | main_yes | logloss | served_model | 7263 | -0.01366 | [-0.01883, -0.00871] | 0.00006 | 0.00162 |
| f3 | ALL | PRICE_CURVATURE | near_miss_no | brier | served_model | 7956 | -0.00516 | [-0.00721, -0.00306] | 0.00004 | 0.00067 |
| f3 | ALL | PRICE_CURVATURE | near_miss_no | logloss | served_model | 7956 | -0.01603 | [-0.02200, -0.01088] | 0.00004 | 0.00066 |
| f3 | KXNCAAMBSPREAD | PRICE_CURVATURE | near_miss_no | logloss | served_model | 732 | -0.07834 | [-0.11596, -0.04613] | 0.00049 | 0.02320 |
| f3 | ALL | PRICE_CURVATURE | near_miss_yes | brier | served_model | 7956 | -0.00516 | [-0.00725, -0.00338] | 0.00004 | 0.00067 |
| f3 | ALL | PRICE_CURVATURE | near_miss_yes | logloss | served_model | 7956 | -0.01603 | [-0.02256, -0.00998] | 0.00004 | 0.00066 |
| f3 | KXNCAAMBSPREAD | PRICE_CURVATURE | near_miss_yes | logloss | served_model | 732 | -0.07834 | [-0.11354, -0.04623] | 0.00049 | 0.02320 |

- **Significant harmful cells (positive delta = candidate worse, q_BH <= 0.05 and Holm <= 0.05): 41**; most harmful survivors are against fitted base or market, showing added features overfit or add noise.

## 5. ROI at real asks / consensus asks, near-miss lines and inverse side

ROI rule: bet the side if `p_model > ask + exact taker fee`; flat 1-contract ROI percent; cluster bootstrap by game and date; placebo p swaps model signal. Historical rows use real-vig consensus main asks (not real Kalshi asks) and Kalshi taker fee sensitivity; F3 rows use real Kalshi asks. All 157 ROI cells are in `multiple_testing_ledger_roi.csv`.
- **ROI multiple-testing result:** 20 of 157 cells have positive point ROI; **0** pass the ROI gate (positive ROI, both game and date CI lower > 0, q_BH <= 0.05 and Holm <= 0.05).

### 5.1 Pooled ALL ROI by subset (main, main_no, near-miss, near-miss_no)

| Dataset | Variant | Subset | Bets | ROI % | Game 95% CI % | p | Placebo p | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| f3 | LIQUIDITY_STRUCTURE | main_no | 1931 | -5.08 | [-8.6, -1.5] | 0.996 | 0.773 | 1.000 |
| f3 | LIQUIDITY_STRUCTURE | main_yes | 2324 | -7.99 | [-14.4, -1.2] | 1.000 | 0.147 | 1.000 |
| f3 | LIQUIDITY_STRUCTURE | near_miss_no | 1723 | -6.75 | [-11.8, -1.0] | 0.992 | 0.629 | 1.000 |
| f3 | LIQUIDITY_STRUCTURE | near_miss_yes | 2155 | -9.82 | [-16.0, -3.7] | 1.000 | 0.287 | 1.000 |
| f3 | PRICE_CURVATURE | main_no | 1269 | -5.19 | [-10.3, -0.6] | 0.996 | 0.550 | 1.000 |
| f3 | PRICE_CURVATURE | main_yes | 1637 | -14.17 | [-20.5, -7.9] | 1.000 | 0.861 | 1.000 |
| f3 | PRICE_CURVATURE | near_miss_no | 1151 | -5.44 | [-12.0, 0.9] | 0.964 | 0.502 | 1.000 |
| f3 | PRICE_CURVATURE | near_miss_yes | 2242 | -3.94 | [-10.6, 3.5] | 0.873 | 0.020 | 0.981 |
| f3 | SCHEDULE_REST | main_no | 2250 | -6.38 | [-9.4, -3.3] | 1.000 | 0.845 | 1.000 |
| f3 | SCHEDULE_REST | main_yes | 2465 | -11.09 | [-17.6, -4.0] | 1.000 | 0.434 | 1.000 |
| f3 | SCHEDULE_REST | near_miss_no | 2168 | -6.93 | [-12.0, -1.7] | 0.996 | 0.717 | 1.000 |
| f3 | SCHEDULE_REST | near_miss_yes | 2250 | -5.01 | [-12.7, 2.8] | 0.924 | 0.064 | 1.000 |
| f3 | TEAM_CONTEXT | main_no | 2021 | -3.86 | [-7.8, 0.4] | 0.980 | 0.271 | 1.000 |
| f3 | TEAM_CONTEXT | main_yes | 947 | -12.17 | [-19.0, -4.2] | 1.000 | 0.765 | 1.000 |
| f3 | TEAM_CONTEXT | near_miss_no | 2477 | -6.88 | [-12.2, -0.5] | 0.992 | 0.506 | 1.000 |
| f3 | TEAM_CONTEXT | near_miss_yes | 999 | -11.00 | [-19.9, 0.3] | 0.992 | 0.538 | 1.000 |
| hist_nba | LIQUIDITY_STRUCTURE | main_no | 54 | -13.68 | [-36.8, 7.0] | 0.892 | 0.757 | 0.990 |
| hist_nba | LIQUIDITY_STRUCTURE | main_yes | 13 | -8.44 | [-63.2, 58.4] | 0.625 | 0.323 | 0.799 |
| hist_nba | LIQUIDITY_STRUCTURE | near_miss_no | 21 | -28.09 | [-62.2, 8.4] | 0.968 | 0.936 | 1.000 |
| hist_nba | PRICE_CURVATURE | main_no | 19 | -6.83 | [-59.9, 59.0] | 0.633 | 0.450 | 0.807 |
| hist_nba | PRICE_CURVATURE | near_miss_no | 7 | -4.91 | [-100.0, 86.2] | 0.618 | 0.470 | 0.791 |
| hist_nba | SCHEDULE_REST | main_no | 3085 | -5.16 | [-8.7, -2.5] | 1.000 | 0.143 | 1.000 |
| hist_nba | SCHEDULE_REST | main_yes | 568 | -10.06 | [-17.0, -3.0] | 1.000 | 0.179 | 1.000 |
| hist_nba | SCHEDULE_REST | near_miss_no | 389 | -6.49 | [-16.2, 3.7] | 0.936 | 0.430 | 1.000 |
| hist_nba | SCHEDULE_REST | near_miss_yes | 103 | -2.96 | [-19.6, 12.3] | 0.681 | 0.187 | 0.840 |
| hist_nba | TEAM_CONTEXT | main_no | 3352 | -8.23 | [-10.8, -5.9] | 1.000 | 0.813 | 1.000 |
| hist_nba | TEAM_CONTEXT | near_miss_no | 1201 | -6.65 | [-10.6, -1.7] | 0.996 | 0.438 | 1.000 |
| hist_nhl | LIQUIDITY_STRUCTURE | main_no | 89 | -12.12 | [-31.3, 5.9] | 0.880 | 0.761 | 0.988 |
| hist_nhl | LIQUIDITY_STRUCTURE | near_miss_no | 6 | -100.00 | [-100.0, -100.0] | 1.000 | 1.000 | 1.000 |
| hist_nhl | PRICE_CURVATURE | main_no | 175 | -27.38 | [-44.4, -11.9] | 1.000 | 1.000 | 1.000 |
| hist_nhl | SCHEDULE_REST | main_no | 818 | -11.68 | [-19.1, -4.1] | 1.000 | 0.960 | 1.000 |
| hist_nhl | SCHEDULE_REST | main_yes | 510 | -16.32 | [-26.3, -5.9] | 1.000 | 0.801 | 1.000 |
| hist_nhl | SCHEDULE_REST | near_miss_yes | 11 | 16.37 | [-31.0, 47.1] | 0.231 | 0.127 | 0.409 |

**Near-miss and inverse-side reading:** 0 near-miss yes/no cell(s) survive multiple testing. Pooled F3 near-miss yes ROI range -11.00% to -3.94%; near-miss no ROI range -6.93% to -5.44%. Historical subset betting counts vary and the inverse (NO/under) side is checked in the tables above; it does not rescue the family unless shown as a survivor.

## 6. Multiple-testing ledger and frozen evaluator

- **Local global ledger:** 1366 calibration cells + 157 ROI cells = 1523 tested cells; BH and Holm applied globally across both sets.
- **Frozen evaluator variant-level log rows:** 44 calls across datasets x variants x 4 subsets (main_yes/main_no/near_miss_yes/near_miss_no), appended to `experiment_log.jsonl`; compact results in `frozen_eval_summary.json`. All rows are `status=discard`; no row is promoted.
- Frozen evaluator outcomes: 44/44 evaluated; label sanity FAIL = 0; median n = 7476; max n = 46299.
- **Blind recompute check:** `blind_recompute.py` on temporary F3 PRICE_CURVATURE_f3_main_yes predictions (deleted after check) returned rc=0; result = `REPRO_OK_NO_EDGE`. Full compact record in `blind_recompute_summary.json`.

## 7. Why the family did not produce an edge

1. The market-anchored base already captures most signal; added schedule/rest x minutes-uncertainty, price-curvature, liquidity-structure or team-context features do not beat fitted base or raw market calibration after multiple-testing correction.
2. ROI cells price exact Kalshi taker fees on F3 real asks (and Kalshi fee sensitivity on historical consensus asks); no candidate clears positive ROI with both game and date CI lower > 0 plus BH/Holm and placebo gates.
3. Near-miss rungs and the inverse (NO/under) side do not produce a surviving cell.

## 8. Files and disk hygiene

| File | Purpose |
|---|---|
| `FBQ-FS-20261229-0739-0066_ml_feature_models.md` | This report |
| `FBQ-FS-20261229-0739-0066_ml_feature_models.json` | Compact final metrics JSON (sanitized, no non-finite values) |
| `fbq_fs_20261229_0739_0066_work/build_inputs.py` | Compact input builder (read-only sources; ET dates) |
| `fbq_fs_20261229_0739_0066_work/bench_v2.py` | Agent37 heavy compute script (WF folds, IRLS models, bootstrap, ledgers) |
| `fbq_fs_20261229_0739_0066_work/finalize.py` | Local frozen evaluator, blind recompute, report writer |
| `fbq_fs_20261229_0739_0066_work/build_inputs_summary.json` | Input coverage summary |
| `fbq_fs_20261229_0739_0066_work/bench_results.json` | Full Agent37 result JSON (calibration summary, cells, ROI cells, audits) |
| `fbq_fs_20261229_0739_0066_work/calibration_summary.csv` | 165-row calibration summary |
| `fbq_fs_20261229_0739_0066_work/multiple_testing_ledger_calibration.csv` | All calibration cells with BH/Holm |
| `fbq_fs_20261229_0739_0066_work/multiple_testing_ledger_roi.csv` | All ROI cells with BH/Holm/placebo |
| `fbq_fs_20261229_0739_0066_work/frozen_eval_summary.json` | Compact frozen evaluator variant-level logs |
| `fbq_fs_20261229_0739_0066_work/blind_recompute_summary.json` | Blind recompute record |

**Disk hygiene:** temporary raw prediction dumps (OOF prediction parquet files and temporary frozen-evaluator/blind prediction CSVs) were deleted after frozen evaluator and blind recompute finished. Compact result JSONs, ledgers, calibration summary, scripts and reports remain. Shared source parquets were never deleted; no DB files were opened.

## 9. Six-line summary

1. Verdict: NO EDGE; EDGE=False; no live model change and no bet.
2. New causal ML variants tested on ALL sports: SCHEDULE_REST, PRICE_CURVATURE, LIQUIDITY_STRUCTURE, TEAM_CONTEXT (4 variants; 1366 calibration cells, 157 ROI cells).
3. F3 real-ask OOS: 21 ET dates, 27,532 contract rows from full multi-date quote_time_log+results coverage (64,441 side legs before cutoff); historical OOS: NBA 2024-25/2025-26, NHL 2024-25..2026-27 partial; zero train/test game overlap.
4. Calibration: 14 BH+Holm beneficial survivors (0 vs fitted base or raw market); 41 significant harmful cells.
5. ROI/near-miss: 0/157 ROI cells pass the gate; near-miss yes/no and inverse-side cells survive only if listed above.
6. Hygiene: frozen evaluator logged variant-level rows, blind recompute checked, raw prediction dumps deleted, no SQLite/live/credential/git actions.
