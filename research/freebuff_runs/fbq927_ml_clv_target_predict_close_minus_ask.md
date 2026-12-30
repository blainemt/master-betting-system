# FBQ-927: CLV target (close mid minus current ask) at T-120/T-60/T-30

Research only. Read-only derived inputs; no SQLite opened or written; no bets/RFQs/trading APIs; no live model/daemon edits; no git commit/push. New files only inside `research/freebuff_runs/`. Heavy model fits and bootstrap sweeps ran on Agent37 Tier 2 cloud sandboxes; local Python built the compact panels (DuckDB single-thread, 450 MB cap), ran frozen_evaluator/blind_recompute checks and formatted this report.

Generated: 2026-12-29T06:13:15.289297+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 0. Strongest counterargument first

- Drift in the Kalshi mid is mostly noise or already in the current ask: the primary T-30 LightGBM CLV target has OOS R2 0.1799 (vs naive-0 0.4714), top-decile realized CLV -0.0018 vs mean fee+spread cost 0.0255, and top-decile fee-adjusted ROI -6.35% vs price-matched placebo -6.36%; the fixed 2026-12-11..2026-12-27 window has only 12 usable settled ET dates (<15), so the fixed-split EDGE date gate fails by construction; top-decile CLV does beat the price-matched placebo (+0.68c, BH only q=0.0049, Holm 0.242) but stays below cost and no ROI cell clears global BH/Holm. The historical analog target (fair-ask) is dominated by book vig (ask/fair corr 0.9997; ask-only quadratic R2 0.88), so its high R2 is not drift skill.
- Explicit confidence: high for NO EDGE on OOS fee-adjusted ROI and CLV predictability in the Dec-2026 window; moderate for feature-discovery nulls because box-score/games coverage is partial (NCAAB/NFL have no local box tables) and the fixed F3 test window has only 12 usable settled ET dates (14 settled raw dates; 2026-12-14 and 2026-12-19 are NCAAB-only dates with no quote within 90 min of tip).
- F3 fixed-split status: test window 2026-12-11..2026-12-27 has 12 usable settled ET dates (<15 required) -> fixed-split F3 labelled **INCONCLUSIVE** for the EDGE date gate; canonical Design B (pre-registered in FBQ-911) has 16 usable pooled OOS ET dates (each date OOS once, >=15) and is reported separately. The raw settled window has 14 ET dates, but 2026-12-14 and 2026-12-19 are NCAAB-only dates whose latest pregame quote is 619+ and 769+ minutes before tip, so no true close_mid within 90 min of tip exists; those two dates are excluded from the CLV panel (full quote_time_log+results coverage audit remains 22 ET dates / 67,455 side-legs, gate PASS).

## 1. Verified data, guardrails, fixed split

| input (read-only derived) | verified rows / note |
|---|---|
| `quote_time_log` + `results.jsonl` full F3 settled audit | 67,455 side-legs, 33,736 tickers, 22 ET dates (2026-12-03 00:00:00..2026-12-27 00:00:00); gate(>=15 dates, >=23k legs)=True |
| F3 CLV panel (real Kalshi ask, spread<=0.05, ask in [0.05,0.97], close mid<=90min) | 168,611 rows; train 61,184 rows (<= 2026-12-10), test 107,427 rows (2026-12-11..2026-12-27, 12 ET dates); by horizon {'120': 53964, '60': 56541, '30': 58106} |
| `sharp_event_odds.parquet` B1 close | available on 5,142 rows (5,142 test rows); real-vig devigged player-prop close consensus |
| box/games tables (strict prior ET-date) | ET check {'NBA': {'box_games': 256, 'matched_rows': 6579, 'matched_games': 256, 'date_eq_et_frac': 1.0}, 'NHL': {'box_games': 492, 'matched_rows': 17712, 'matched_games': 492, 'date_eq_et_frac': 1.0}}; candidate coverage {'cand_box_stat_trend3_10': 97253, 'cand_box_stat_gap3': 98297, 'cand_box_minutes_cv5': 97253, 'cand_sched_rest_days': 98656, 'cand_sched_b2b': 98656} |
| historical analog | `nba_hist_legs` / `nhl_hist_legs` real-vig consensus_main (NBA) / book_contract (NHL; ask!=fair, translated_main_fair=0): 168,134 rows, seasons ['2023-24', '2024-25', '2025-26'], folds {'1': {'rows': 56576, 'dates': 175, 'games': 535}, '2': {'rows': 54136, 'dates': 173, 'games': 527}}; candidate coverage {'cand_hist_form_gap': 164078, 'cand_hist_rotation_cv': 164078, 'cand_hist_alt_dist_side': 168134, 'cand_hist_sched_fatigue': 168008} |

- **Guardrails:** exact taker fee `ceil(7*p*(1-p))/100`; real Kalshi asks only; spread<=0.05; settled yes/no only (DNP/void excluded); `translated_main_fair` used=0; no maker-ROI claim; no naive independent product baseline; no nth-root smear; ET slate_date from `game_start_utc` in America/New_York; chronological walk-forward; game- and ET-date-clustered 95% bootstrap CIs; BH and Holm across every p-value cell; Nov 28-29 rows=0; train/test game overlap=0.
- **Split:** F3 fixed train ET <= 2026-12-10, test 2026-12-11..2026-12-27 expanding WF by ET date (each test date fitted on all strictly earlier dates; 12 test dates, <15 -> fixed-split F3 INCONCLUSIVE). Historical expanding season WF: test 2024-25 (train 2023-24), test 2025-26 (train 2023-24..2024-25). Canonical Design B (FBQ-911) 3-fold rolling origin: 16 OOS ET dates.

## 2. Methods

- **Target:** `y_clv = close_mid - entry_ask`, where entry = first valid pregame snapshot at/before horizon h (`minutes_to_tip in [h, h+45]`) for h in {120, 60, 30}, and close_mid = latest valid pregame mid within 90 min of tip (spread<=0.05).
- **Features:** price/time/book-move (`mid`, ask/bid/spread changes vs prior snapshot, move since first snapshot, prior mid volatility/range, model gap change, minutes-to-tip, entry hour ET, logit(mid), half-spread, volumes/OI, line/main-line) plus 7 invented microstructure variables: `micro_book_pressure` (yes bid/ask size imbalance), `micro_quote_flicker` (mid direction flips per prior snapshot), `micro_quote_flat_share` (flat-quote share), `micro_size_churn` (order-size churn), `micro_spread_to_vol` (spread / prior mid vol), `micro_vol_accel` (volume rate acceleration), `micro_oi_flow_per_min` (open-interest flow per minute); sport and market dummies.
- **Models:** LightGBM (primary; 250 trees, lr 0.03, leaves 15, min_child 50, subsample/colsample 0.8, lambda 1) and Ridge (secondary; median impute + standardized, alpha=10). Expanding WF OOS for F3 fixed split and canonical Design B; season WF for historical analog; fixed chronological train<=2026-12-10 -> test for F3 feature-discovery add-one tests.
- **Trading cells:** top-decile predicted CLV (10% highest OOS predictions per split/horizon/model) bought at the real entry ask with exact taker fee; outcome ROI and realized CLV vs price-matched placebo (matched on ET date and entry ask cent, +-1c / date / cent / global fallbacks; 10 matched controls averaged).
- **Multiplicity:** one global ledger over every p-value cell (target MSE, Brier/logloss deltas vs mid/close/B1, top-decile CLV/ROI/profit, real-minus-placebo diffs, candidate add-one cells, historical cells); BH q and Holm across the full ledger.

## 3. Primary F3 results: fixed split (2026-12-11..2026-12-27, expanding WF)

Fixed test ET dates = 12 (`2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25, 2026-12-26, 2026-12-27`) -> **INCONCLUSIVE for the >=15-date EDGE gate**.

| horizon | model | n test | R2 (CLV) | R2 vs naive0 | Brier model | Brier mid | d Brier vs mid | d LL vs mid | top-decile pred CLV | realized CLV | fee+spread cost | CLV>cost frac | ROI % | placebo ROI % | ROI CI game lo | ROI CI date lo | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 120 | lgbm | 34555 | 0.09682 | 0.28359 | 0.13413 | 0.13420 | -0.00007 | -0.00023 | -0.0004 | -0.0003 | 0.0254 | 0.038 | -3.29 | -5.69 | -7.82 | -10.90 | 1.000 | 1.000 |
| 120 | ridge | 34555 | 0.08471 | 0.27398 | 0.13416 | 0.13420 | -0.00004 | -0.00011 | -0.0025 | -0.0017 | 0.0260 | 0.040 | -4.71 | -5.69 | -8.99 | -10.56 | 1.000 | 1.000 |
| 60 | lgbm | 35926 | 0.13604 | 0.36964 | 0.13415 | 0.13418 | -0.00003 | -0.00010 | -0.0005 | -0.0009 | 0.0255 | 0.027 | -3.73 | -6.78 | -8.07 | -8.09 | 1.000 | 1.000 |
| 60 | ridge | 35926 | 0.10086 | 0.34397 | 0.13417 | 0.13418 | -0.00001 | -0.00002 | -0.0031 | -0.0030 | 0.0252 | 0.023 | -1.18 | -4.86 | -5.00 | -5.89 | 1.000 | 1.000 |
| 30 | lgbm | 36946 | 0.17988 | 0.47139 | 0.13386 | 0.13389 | -0.00002 | -0.00007 | -0.0008 | -0.0018 | 0.0255 | 0.015 | -6.35 | -6.36 | -10.84 | -9.78 | 1.000 | 1.000 |
| 30 | ridge | 36946 | 0.15812 | 0.45736 | 0.13388 | 0.13389 | -0.00001 | -0.00004 | -0.0034 | -0.0033 | 0.0260 | 0.014 | -2.25 | -6.88 | -7.17 | -6.63 | 1.000 | 1.000 |

### Canonical Design B sensitivity (pre-registered 3-fold rolling origin, each ET date OOS once)

Pooled OOS ET dates = 16 (`2026-12-07, 2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25, 2026-12-26, 2026-12-27`), >=15 date gate satisfied for this sensitivity only.

| horizon | model | n test | R2 (CLV) | R2 vs naive0 | Brier model | Brier mid | d Brier vs mid | d LL vs mid | top-decile pred CLV | realized CLV | fee+spread cost | CLV>cost frac | ROI % | placebo ROI % | ROI CI game lo | ROI CI date lo | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 120 | lgbm | 44009 | 0.09273 | 0.27724 | 0.13468 | 0.13474 | -0.00005 | -0.00018 | -0.0009 | -0.0010 | 0.0255 | 0.038 | -2.74 | -7.28 | -6.97 | -7.83 | 1.000 | 1.000 |
| 120 | ridge | 44009 | 0.08476 | 0.27089 | 0.13470 | 0.13474 | -0.00003 | -0.00012 | -0.0028 | -0.0022 | 0.0261 | 0.037 | -4.43 | -4.76 | -8.66 | -10.04 | 1.000 | 1.000 |
| 60 | lgbm | 45611 | 0.14762 | 0.38710 | 0.13436 | 0.13440 | -0.00004 | -0.00012 | -0.0006 | -0.0009 | 0.0255 | 0.026 | -2.98 | -6.91 | -7.62 | -7.08 | 1.000 | 1.000 |
| 60 | ridge | 45611 | 0.11659 | 0.36478 | 0.13438 | 0.13440 | -0.00001 | -0.00006 | -0.0032 | -0.0036 | 0.0255 | 0.020 | -1.90 | -5.37 | -5.50 | -6.38 | 1.000 | 1.000 |
| 30 | lgbm | 46756 | 0.19283 | 0.48813 | 0.13418 | 0.13420 | -0.00002 | -0.00007 | -0.0008 | -0.0015 | 0.0254 | 0.013 | -5.12 | -7.89 | -9.89 | -8.86 | 1.000 | 1.000 |
| 30 | ridge | 46756 | 0.12998 | 0.44827 | 0.13420 | 0.13420 | -0.00001 | -0.00005 | -0.0031 | -0.0035 | 0.0258 | 0.013 | -2.96 | -7.10 | -7.33 | -6.59 | 1.000 | 1.000 |

## 4. Historical season walk-forward (2023-24..2025-26, real-vig consensus_main)

- **Caveat:** historical ask/fair are tightly coupled consensus book prices (corr 0.99968; ask-only quadratic R2 for y_clv = 0.881), so historical OOS R2 mostly reflects the deterministic vig/level relation, not price-drift skill. The historical top-decile realized CLV is negative and below the fee-only cost, so it also gives NO EDGE.

| model | n OOS | R2 (CLV) | Brier model | Brier close fair | top-decile realized CLV | fee+spread cost | ROI % | placebo ROI % | ROI CI game lo | ROI CI date lo | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lgbm | 110712 | 0.89788 | 0.24479 | 0.24479 | -0.0260 | 0.0200 | -14.16 | -8.11 | -16.36 | -16.37 | 1.000 | 1.000 |
| ridge | 110712 | 0.88860 | 0.24479 | 0.24479 | -0.0260 | 0.0200 | -13.42 | -12.26 | -15.58 | -15.52 | 1.000 | 1.000 |

- lgbm by test season: fold 1: n_sel=5658, realized CLV -0.0258, ROI -14.30%; fold 2: n_sel=5414, realized CLV -0.0262, ROI -14.45%
- ridge by test season: fold 1: n_sel=5658, realized CLV -0.0259, ROI -13.40%; fold 2: n_sel=5414, realized CLV -0.0262, ROI -13.32%

## 5. Feature discovery (WF OOS add-one candidates, global BH/Holm)

| candidate | split | metric | estimate | CI game lo | CI date lo | p | q_BH | Holm | n |
|---|---|---|---|---|---|---|---|---|---|
| micro_book_pressure | f3_fixed | micro_book_pressure_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.5425 | 1.000 | 1.000 | 36946 |
| micro_book_pressure | f3_fixed | micro_book_pressure_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.9670 | 1.000 | 1.000 | 36946 |
| micro_book_pressure | f3_fixed | micro_book_pressure_topdecile_clv | -0.00147 | -0.00215 | -0.00240 | 0.9990 | 1.000 | 1.000 | 3695 |
| micro_book_pressure | f3_fixed | micro_book_pressure_clv_minus_placebo | +0.00742 | +0.00669 | +0.00652 | 0.0010 | 0.005 | 0.242 | 3695 |
| micro_quote_flicker | f3_fixed | micro_quote_flicker_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.9291 | 1.000 | 1.000 | 36946 |
| micro_quote_flicker | f3_fixed | micro_quote_flicker_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.8911 | 1.000 | 1.000 | 36946 |
| micro_quote_flicker | f3_fixed | micro_quote_flicker_topdecile_clv | -0.00157 | -0.00226 | -0.00246 | 0.9990 | 1.000 | 1.000 | 3695 |
| micro_quote_flicker | f3_fixed | micro_quote_flicker_clv_minus_placebo | +0.00722 | +0.00651 | +0.00623 | 0.0010 | 0.005 | 0.242 | 3695 |
| micro_quote_flat_share | f3_fixed | micro_quote_flat_share_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.7962 | 1.000 | 1.000 | 36946 |
| micro_quote_flat_share | f3_fixed | micro_quote_flat_share_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.9361 | 1.000 | 1.000 | 36946 |
| micro_quote_flat_share | f3_fixed | micro_quote_flat_share_topdecile_clv | -0.00153 | -0.00225 | -0.00251 | 1.0000 | 1.000 | 1.000 | 3695 |
| micro_quote_flat_share | f3_fixed | micro_quote_flat_share_clv_minus_placebo | +0.00730 | +0.00652 | +0.00636 | 0.0010 | 0.005 | 0.242 | 3695 |
| micro_size_churn | f3_fixed | micro_size_churn_delta_mse | -0.00000 | -0.00000 | -0.00000 | 0.2727 | 0.702 | 1.000 | 36946 |
| micro_size_churn | f3_fixed | micro_size_churn_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.8581 | 1.000 | 1.000 | 36946 |
| micro_size_churn | f3_fixed | micro_size_churn_topdecile_clv | -0.00148 | -0.00221 | -0.00239 | 1.0000 | 1.000 | 1.000 | 3695 |
| micro_size_churn | f3_fixed | micro_size_churn_clv_minus_placebo | +0.00732 | +0.00658 | +0.00641 | 0.0010 | 0.005 | 0.242 | 3695 |
| micro_spread_to_vol | f3_fixed | micro_spread_to_vol_delta_mse | +0.00000 | -0.00000 | +0.00000 | 0.9750 | 1.000 | 1.000 | 36946 |
| micro_spread_to_vol | f3_fixed | micro_spread_to_vol_delta_brier | +0.00000 | +0.00000 | +0.00000 | 0.9960 | 1.000 | 1.000 | 36946 |
| micro_spread_to_vol | f3_fixed | micro_spread_to_vol_topdecile_clv | -0.00141 | -0.00212 | -0.00243 | 0.9990 | 1.000 | 1.000 | 3695 |
| micro_spread_to_vol | f3_fixed | micro_spread_to_vol_clv_minus_placebo | +0.00738 | +0.00670 | +0.00650 | 0.0010 | 0.005 | 0.242 | 3695 |
| micro_vol_accel | f3_fixed | micro_vol_accel_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.5005 | 1.000 | 1.000 | 36946 |
| micro_vol_accel | f3_fixed | micro_vol_accel_delta_brier | -0.00000 | -0.00000 | -0.00000 | 0.4066 | 0.940 | 1.000 | 36946 |
| micro_vol_accel | f3_fixed | micro_vol_accel_topdecile_clv | -0.00152 | -0.00218 | -0.00246 | 1.0000 | 1.000 | 1.000 | 3695 |
| micro_vol_accel | f3_fixed | micro_vol_accel_clv_minus_placebo | +0.00728 | +0.00656 | +0.00636 | 0.0010 | 0.005 | 0.242 | 3695 |
| micro_oi_flow_per_min | f3_fixed | micro_oi_flow_per_min_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.5844 | 1.000 | 1.000 | 36946 |
| micro_oi_flow_per_min | f3_fixed | micro_oi_flow_per_min_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.9301 | 1.000 | 1.000 | 36946 |
| micro_oi_flow_per_min | f3_fixed | micro_oi_flow_per_min_topdecile_clv | -0.00147 | -0.00215 | -0.00248 | 1.0000 | 1.000 | 1.000 | 3695 |
| micro_oi_flow_per_min | f3_fixed | micro_oi_flow_per_min_clv_minus_placebo | +0.00736 | +0.00664 | +0.00647 | 0.0010 | 0.005 | 0.242 | 3695 |
| cand_box_stat_trend3_10 | f3_fixed | cand_box_stat_trend3_10_delta_mse | -0.00000 | -0.00000 | -0.00000 | 0.4196 | 0.940 | 1.000 | 36946 |
| cand_box_stat_trend3_10 | f3_fixed | cand_box_stat_trend3_10_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.8192 | 1.000 | 1.000 | 36946 |
| cand_box_stat_trend3_10 | f3_fixed | cand_box_stat_trend3_10_topdecile_clv | -0.00150 | -0.00218 | -0.00242 | 1.0000 | 1.000 | 1.000 | 3695 |
| cand_box_stat_trend3_10 | f3_fixed | cand_box_stat_trend3_10_clv_minus_placebo | +0.00738 | +0.00669 | +0.00641 | 0.0010 | 0.005 | 0.242 | 3695 |
| cand_box_stat_gap3 | f3_fixed | cand_box_stat_gap3_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.7942 | 1.000 | 1.000 | 36946 |
| cand_box_stat_gap3 | f3_fixed | cand_box_stat_gap3_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.9481 | 1.000 | 1.000 | 36946 |
| cand_box_stat_gap3 | f3_fixed | cand_box_stat_gap3_topdecile_clv | -0.00155 | -0.00224 | -0.00248 | 0.9980 | 1.000 | 1.000 | 3695 |
| cand_box_stat_gap3 | f3_fixed | cand_box_stat_gap3_clv_minus_placebo | +0.00730 | +0.00660 | +0.00642 | 0.0010 | 0.005 | 0.242 | 3695 |
| cand_box_minutes_cv5 | f3_fixed | cand_box_minutes_cv5_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.5794 | 1.000 | 1.000 | 36946 |
| cand_box_minutes_cv5 | f3_fixed | cand_box_minutes_cv5_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.7572 | 1.000 | 1.000 | 36946 |
| cand_box_minutes_cv5 | f3_fixed | cand_box_minutes_cv5_topdecile_clv | -0.00158 | -0.00227 | -0.00254 | 1.0000 | 1.000 | 1.000 | 3695 |
| cand_box_minutes_cv5 | f3_fixed | cand_box_minutes_cv5_clv_minus_placebo | +0.00713 | +0.00641 | +0.00622 | 0.0010 | 0.005 | 0.242 | 3695 |
| cand_sched_rest_days | f3_fixed | cand_sched_rest_days_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.5594 | 1.000 | 1.000 | 36946 |
| cand_sched_rest_days | f3_fixed | cand_sched_rest_days_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.9431 | 1.000 | 1.000 | 36946 |
| cand_sched_rest_days | f3_fixed | cand_sched_rest_days_topdecile_clv | -0.00155 | -0.00224 | -0.00242 | 0.9990 | 1.000 | 1.000 | 3695 |
| cand_sched_rest_days | f3_fixed | cand_sched_rest_days_clv_minus_placebo | +0.00736 | +0.00659 | +0.00644 | 0.0010 | 0.005 | 0.242 | 3695 |
| cand_sched_b2b | f3_fixed | cand_sched_b2b_delta_mse | +0.00000 | -0.00000 | +0.00000 | 0.9830 | 1.000 | 1.000 | 36946 |
| cand_sched_b2b | f3_fixed | cand_sched_b2b_delta_brier | +0.00000 | +0.00000 | -0.00000 | 0.9890 | 1.000 | 1.000 | 36946 |
| cand_sched_b2b | f3_fixed | cand_sched_b2b_topdecile_clv | -0.00149 | -0.00222 | -0.00246 | 0.9990 | 1.000 | 1.000 | 3695 |
| cand_sched_b2b | f3_fixed | cand_sched_b2b_clv_minus_placebo | +0.00739 | +0.00668 | +0.00641 | 0.0010 | 0.005 | 0.242 | 3695 |
| cand_hist_form_gap | hist | cand_hist_form_gap_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.6074 | 1.000 | 1.000 | 110712 |
| cand_hist_form_gap | hist | cand_hist_form_gap_delta_brier | +0.00000 | -0.00000 | -0.00000 | 0.8991 | 1.000 | 1.000 | 110712 |
| cand_hist_form_gap | hist | cand_hist_form_gap_topdecile_clv | -0.02599 | -0.02607 | -0.02609 | 1.0000 | 1.000 | 1.000 | 11071 |
| cand_hist_form_gap | hist | cand_hist_form_gap_clv_minus_placebo | +0.00623 | +0.00610 | +0.00608 | 0.0010 | 0.005 | 0.242 | 11071 |
| cand_hist_rotation_cv | hist | cand_hist_rotation_cv_delta_mse | +0.00000 | +0.00000 | +0.00000 | 1.0000 | 1.000 | 1.000 | 110712 |
| cand_hist_rotation_cv | hist | cand_hist_rotation_cv_delta_brier | +0.00000 | +0.00000 | +0.00000 | 0.9870 | 1.000 | 1.000 | 110712 |
| cand_hist_rotation_cv | hist | cand_hist_rotation_cv_topdecile_clv | -0.02599 | -0.02607 | -0.02610 | 1.0000 | 1.000 | 1.000 | 11071 |
| cand_hist_rotation_cv | hist | cand_hist_rotation_cv_clv_minus_placebo | +0.00617 | +0.00603 | +0.00601 | 0.0010 | 0.005 | 0.242 | 11071 |
| cand_hist_alt_dist_side | hist | cand_hist_alt_dist_side_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.6903 | 1.000 | 1.000 | 110712 |
| cand_hist_alt_dist_side | hist | cand_hist_alt_dist_side_delta_brier | +0.00000 | -0.00000 | +0.00000 | 0.9820 | 1.000 | 1.000 | 110712 |
| cand_hist_alt_dist_side | hist | cand_hist_alt_dist_side_topdecile_clv | -0.02599 | -0.02607 | -0.02609 | 1.0000 | 1.000 | 1.000 | 11071 |
| cand_hist_alt_dist_side | hist | cand_hist_alt_dist_side_clv_minus_placebo | +0.00617 | +0.00605 | +0.00601 | 0.0010 | 0.005 | 0.242 | 11071 |
| cand_hist_sched_fatigue | hist | cand_hist_sched_fatigue_delta_mse | +0.00000 | -0.00000 | -0.00000 | 0.7852 | 1.000 | 1.000 | 110712 |
| cand_hist_sched_fatigue | hist | cand_hist_sched_fatigue_delta_brier | +0.00000 | +0.00000 | +0.00000 | 0.9830 | 1.000 | 1.000 | 110712 |
| cand_hist_sched_fatigue | hist | cand_hist_sched_fatigue_topdecile_clv | -0.02599 | -0.02607 | -0.02610 | 1.0000 | 1.000 | 1.000 | 11071 |
| cand_hist_sched_fatigue | hist | cand_hist_sched_fatigue_clv_minus_placebo | +0.00623 | +0.00609 | +0.00607 | 0.0010 | 0.005 | 0.242 | 11071 |

- New F3 microstructure variables (7) and box/games candidates (`cand_box_stat_trend3_10`, `cand_box_stat_gap3`, `cand_box_minutes_cv5`, `cand_sched_rest_days`, `cand_sched_b2b`); historical candidates (`cand_hist_form_gap`, `cand_hist_rotation_cv`, `cand_hist_alt_dist_side`, `cand_hist_sched_fatigue`). All cells are in the global ledger. No candidate's delta MSE or delta Brier clears global BH (let alone Holm); the only BH-significant candidate cells are top-decile-minus-placebo CLV diffs (+0.7c), nearly identical for every candidate and reflecting the base model/price matching rather than candidate-specific skill.

## 6. Multiplicity, frozen evaluation and gate

- Global ledger cells=242; BH q<=0.05=53; Holm<=0.05=0; beneficial-direction global BH cells=53.
- F3 fixed h30 LightGBM gate: {"split": "f3_fixed", "horizon": 30, "model": "lgbm", "n_bets_topdecile": 3695, "et_dates": 12, "roi_gt0_ci_lo_gt0": false, "roi_minus_placebo_ci_lo_gt0": false, "roi_bh_holm": false, "beats_mid_and_b1_brier_logloss": true, "n_ge_50": true, "dates_ge_15": false, "edge": false, "roi_estimate": -0.0634570026483126, "roi_ci_game_lo": -0.1084300747514201, "roi_ci_date_lo": -0.09784060244033325, "q_bh": 1.0, "p_holm": 1.0}
- F3 canonical Design B h30 LightGBM gate: {"split": "f3_canonB", "horizon": 30, "model": "lgbm", "n_bets_topdecile": 4676, "et_dates": 16, "roi_gt0_ci_lo_gt0": false, "roi_minus_placebo_ci_lo_gt0": false, "roi_bh_holm": false, "beats_mid_and_b1_brier_logloss": true, "n_ge_50": true, "dates_ge_15": true, "edge": false, "roi_estimate": -0.05123974926002758, "roi_ci_game_lo": -0.09891633785596336, "roi_ci_date_lo": -0.08861847466600492, "q_bh": 1.0, "p_holm": 1.0}
- Note: `beats_mid_and_b1_brier_logloss=True` is a point-estimate comparison only; `beats_mid_and_b1_significant_bh_holm=False` for both splits. Top-decile CLV beats the price-matched placebo under BH (q=0.0049) but fails Holm (0.242) and remains below fee+spread cost.
- frozen_evaluator on primary OOS rows (F3 fixed, h=30, LightGBM): {
 "n": 36946,
 "hit_rate": 0.4978346776376333,
 "brier": 0.13386047499748957,
 "log_loss": 0.42814029454842084,
 "brier_model": 0.13386047499748957,
 "brier_market": 0.13397965679640556,
 "brier_skill_vs_market": 0.0008895514570327334,
 "roi_pre_fee": -0.05301293219743904,
 "roi_post_fee": -0.08911168322998184,
 "roi_post_fee_boot95_cluster": [
  -0.10789044654106797,
  -0.07187265070040529
 ],
 "p_value_roi_post_fee_le0": 1.0,
 "cluster_col": "game_id",
 "n_clusters": 671
}
- frozen_evaluator top-decile subset cross-check: {
 "n": 3695,
 "hit_rate": 0.5997293640054128,
 "brier": 0.1486594806885027,
 "log_loss": 0.46516745042025887,
 "brier_model": 0.1486594806885027,
 "brier_market": 0.1487271718538566,
 "brier_skill_vs_market": 0.0004551365060608825,
 "roi_pre_fee": -0.021769331006201986,
 "roi_post_fee": -0.05284225701555897,
 "roi_post_fee_boot95_cluster": [
  -0.09309277098044759,
  -0.006464912249799828
 ],
 "p_value_roi_post_fee_le0": 0.9875311720698254
}
- blind_recompute result=PROMOTE_OK (reproduction_ok=True, brier_skill_vs_market=0.0008895514570327334, n_recomputed=36946)
- **Why it missed:** CLV OOS R2=0.17988 and realized top-decile CLV -0.0018 vs fee+spread cost 0.0255; top-decile CLV does beat the price-matched placebo by +0.00684 (BH q=0.0049, Holm 0.242) but that is far too small to cover the ~2.55c spread+fee cost, so fee-adjusted outcome ROI is -6.35% with both game- and ET-date-clustered CI lower bounds below 0 (q_BH=1.0, Holm=1.0); Brier/log-loss point estimates marginally beat Kalshi mid at h30 (dBrier -0.00002, p=0.117, q=0.377) and beat B1 on covered rows only on point estimates (dBrier -0.00156, game CI crosses 0; q=0.216, Holm=1.000); the h120 LightGBM Brier-vs-mid cell passes BH q=0.0049 but not Holm=1.0; fixed-split F3 has only 12 usable test ET dates (<15) so the fixed-split F3 is INCONCLUSIVE for the date gate; the historical target is vig-dominated (ask/fair corr 0.9997, ask-only R2 0.88) and its top-decile CLV is negative; no candidate delta MSE/Brier clears global BH/Holm.
- **Next branches if NO EDGE:** (1) extend the settled Dec-2026 window (or wait for Jan-2027) so the fixed 2026-12-11..latest split reaches >=15 ET dates, and re-test the Kalshi close-mid drift target with rolling-origin folds; (2) test cross-venue CLV (sharp consensus close minus Kalshi ask) as the target/signal with line-shopping, and test maker limit entry with FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet if any maker-ROI claim is made in future work.

## 7. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq927_ml_clv_target_predict_close_minus_ask.md`; metrics JSON: `/workspace/master-betting/research/freebuff_runs/fbq927_ml_clv_target_predict_close_minus_ask.json`; script: `fbq927_ml_clv_target_predict_close_minus_ask.py`. No `_preds.csv` kept because verdict is NO EDGE; transient OOS predictions used for frozen_evaluator/blind_recompute were deleted. All intermediate panels/agent37 outputs/worker files are removed from `research/freebuff_runs/fbq927_work/`; shared input parquets and other studies untouched; no existing tracked study report overwritten; MASTER_FINDINGS append-only; no git commit/push.
