# FBQ-903 - Pre-tip take-profit policy: sell a held single at the bid when bid rises x c above entry vs hold to settle

- **Verdict:** **NO EDGE** (confidence high on the Dec-2026 OOS test window; deployable_fix=False).
- **Generated:** 2026-12-28T23:55:37.709833+00:00 (research only; no bets, no RFQs, no DB writes, no git push).
- **Parent:** FBQ-863 (child); related FBQ-881 (staged rollover sell-at-bid) and FBQ-297 (early-CLV exit vs hold).

## 1. Strongest counterargument first

Selling a winner early at the bid pays the spread a second time plus a second taker fee, and a rising bid is itself good news about the side winning, so take-profit may cut exactly the winners whose drift was informative and lower fee-adjusted EV relative to holding to settlement. The data confirm this: at the frozen threshold (T=120, x*=2c) OOS test TP ROI is -3.42% vs hold -3.06% (delta -0.36%, CI [-1.14%, +0.49%]); every swept threshold has delta <= 0 vs hold, trigger rates fall from ~10.9% (1c) to ~0% (20c), and the price-matched P2 placebo difference is ~0 while the random-exit P1 diff is positive (take-profit beats selling at a random later snapshot, but not holding).

## 2. Design

- **Universe:** full multi-date `research/model_continuous/quote_time_log` real Kalshi pregame bid/ask joined to `results.jsonl`; spread <= 0.05; ask in [0.35, 0.80] (35-80c singles); settled yes/no only; both sides evaluated as separate $1-face contracts.
- **Entry:** first valid snapshot in `[T, T+45)` minutes_to_tip per (ticker, side); `T = 120` min primary, `T = 60 / 240` min sensitivity; require >= 1 later valid pregame quote for the rule to have a chance.
- **Take-profit rule:** at the first later pregame snapshot where `bid_cents >= entry_ask_cents + x`, sell at that bid; otherwise hold to settlement (payout 1 if the side wins). Threshold grid `x in [1, 2, 3, 4, 5, 7, 10, 15, 20]` cents, swept on train ET 2026-12-03..2026-12-10, frozen on best train fee-adjusted ROI among thresholds with >= 50 train triggers (reference x=5c), tested OOS ET 2026-12-11..2026-12-27.
- **Fees:** exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract on the entry ask and on the exit bid; hold pays no exit fee. Taker-only; no maker-ROI claim anywhere.
- **Placebos (every cell):** P1 random later-snapshot exit (20 draws average); P2 price-matched exit-price permutation within (ET date, 5c entry-ask bin) preserving the trigger set and exit-price distribution.
- **Statistics:** two-way cluster bootstrap (ET slate_date x game) B=2000; BH + Holm across the union family of all tested strategy, placebo and feature cells.
- **Historical walk-forward:** no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26 (only single closing asks and in-game snapshots), so historical folds are not estimable; the study is the Dec-2026 F3 test.

## 3. Data verification

- `quote_time_log` full pregame coverage: 3363718 rows, 76133 tickers, 27 ET dates (2026-12-03..2026-12-29); matched tickers in results.jsonl = 34194; F3 gate (>=15 ET dates, >=23k legs) = **PASS**.
- `results.jsonl`: 34399 rows, 34399 unique tickers; latest settled ET date in window = 2026-12-27.
- Band rows (35-80c, spread<=0.05, Dec 03-27): 1062272.
- Entry counts by T (valid quote -> settled result -> with later path): T=120: 46750 -> 12095 -> 12093, T=60: 49161 -> 12485 -> 12411, T=240: 43225 -> 10945 -> 10945.
- Path-coverage dropped (no later valid quote): T=120: 2, T=60: 74, T=240: 0.
- Test-window ET dates at primary T=120: 12 present -> ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27']; missing calendar dates (no eligible entry: archive coverage gap or unsettled/unmatched ticker): ['2026-12-14', '2026-12-15', '2026-12-19', '2026-12-20', '2026-12-24'].
- Raw tables: NBA games 3904, NHL games 4547, NFL games 1127, NBA box 6579, NHL box 17712, NBA injury 14430.

## 4. Main results - frozen threshold and sweep (fee-adjusted ROI, per $1 stake)

**Frozen threshold (chosen on train): T=120 min, x*=2c; train ROI -3.59%; OOS test ROI -3.42%, CI [-5.40%, -1.59%], n=7763, ET dates=12.**

### OOS test cells (2026-12-11..2026-12-27), every T and threshold

| T | x c | n | ET dates | trigger rate | TP ROI | TP CI95 | Hold ROI | Delta vs hold | Delta CI95 | P1 random exit diff | P1 CI | P2 price-matched diff | P2 CI | q_BH(roi) | q_Holm(roi) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 120 | 1 | 7763 | 12 | 10.9% | -3.93% | [-5.80%, -2.05%] | -3.06% | -0.86% | [-1.81%, +0.13%] | +4.44% | [+2.62%, +6.31%] | -0.00% | [-0.05%, +0.05%] | 1.000 | 1.000 |
| 120 | 2 | 7763 | 12 | 5.1% | -3.42% | [-5.40%, -1.59%] | -3.06% | -0.36% | [-1.14%, +0.49%] | +4.95% | [+3.03%, +6.84%] | -0.00% | [-0.05%, +0.05%] | 1.000 | 1.000 |
| 120 | 3 | 7763 | 12 | 2.8% | -3.31% | [-5.26%, -1.46%] | -3.06% | -0.25% | [-0.95%, +0.44%] | +5.06% | [+3.00%, +6.90%] | -0.00% | [-0.06%, +0.07%] | 1.000 | 1.000 |
| 120 | 4 | 7763 | 12 | 1.6% | -3.38% | [-5.22%, -1.59%] | -3.06% | -0.32% | [-0.84%, +0.13%] | +4.99% | [+3.02%, +6.74%] | -0.00% | [-0.03%, +0.03%] | 1.000 | 1.000 |
| 120 | 5 | 7763 | 12 | 1.0% | -3.22% | [-5.09%, -1.48%] | -3.06% | -0.15% | [-0.50%, +0.18%] | +5.15% | [+3.22%, +6.90%] | -0.00% | [-0.01%, +0.01%] | 1.000 | 1.000 |
| 120 | 7 | 7763 | 12 | 0.6% | -3.11% | [-4.94%, -1.42%] | -3.06% | -0.04% | [-0.26%, +0.16%] | +5.27% | [+3.46%, +7.04%] | -0.00% | [-0.01%, +0.01%] | 1.000 | 1.000 |
| 120 | 10 | 7763 | 12 | 0.3% | -3.08% | [-4.82%, -1.27%] | -3.06% | -0.02% | [-0.15%, +0.09%] | +5.29% | [+3.50%, +7.04%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |
| 120 | 15 | 7763 | 12 | 0.1% | -3.08% | [-4.90%, -1.38%] | -3.06% | -0.01% | [-0.11%, +0.08%] | +5.29% | [+3.49%, +7.13%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |
| 120 | 20 | 7763 | 12 | 0.0% | -3.08% | [-4.87%, -1.21%] | -3.06% | -0.01% | [-0.08%, +0.00%] | +5.29% | [+3.42%, +7.08%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |
| 60 | 1 | 7908 | 12 | 6.9% | -4.18% | [-5.96%, -2.30%] | -3.14% | -1.04% | [-1.94%, -0.13%] | +4.28% | [+2.37%, +6.09%] | -0.00% | [-0.07%, +0.06%] | 1.000 | 1.000 |
| 60 | 2 | 7908 | 12 | 3.1% | -3.67% | [-5.51%, -1.88%] | -3.14% | -0.53% | [-1.17%, +0.25%] | +4.79% | [+2.84%, +6.51%] | -0.00% | [-0.03%, +0.02%] | 1.000 | 1.000 |
| 60 | 3 | 7908 | 12 | 1.7% | -3.45% | [-5.17%, -1.86%] | -3.14% | -0.31% | [-0.78%, +0.23%] | +5.01% | [+3.15%, +6.76%] | -0.00% | [-0.04%, +0.03%] | 1.000 | 1.000 |
| 60 | 4 | 7908 | 12 | 0.9% | -3.33% | [-5.10%, -1.74%] | -3.14% | -0.19% | [-0.48%, +0.10%] | +5.12% | [+3.27%, +6.73%] | -0.00% | [-0.01%, +0.01%] | 1.000 | 1.000 |
| 60 | 5 | 7908 | 12 | 0.5% | -3.21% | [-5.04%, -1.58%] | -3.14% | -0.07% | [-0.28%, +0.15%] | +5.24% | [+3.46%, +6.89%] | -0.00% | [-0.01%, +0.00%] | 1.000 | 1.000 |
| 60 | 7 | 7908 | 12 | 0.3% | -3.19% | [-4.97%, -1.57%] | -3.14% | -0.05% | [-0.20%, +0.08%] | +5.27% | [+3.54%, +6.92%] | -0.00% | [-0.01%, +0.01%] | 1.000 | 1.000 |
| 60 | 10 | 7908 | 12 | 0.1% | -3.13% | [-4.80%, -1.50%] | -3.14% | +0.01% | [-0.10%, +0.11%] | +5.33% | [+3.59%, +6.95%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |
| 60 | 15 | 7908 | 12 | 0.1% | -3.17% | [-4.91%, -1.58%] | -3.14% | -0.03% | [-0.11%, +0.00%] | +5.29% | [+3.57%, +6.84%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |
| 60 | 20 | 7908 | 12 | 0.0% | -3.15% | [-4.72%, -1.44%] | -3.14% | -0.01% | [-0.07%, +0.00%] | +5.31% | [+3.38%, +6.93%] | -0.00% | [-0.00%, +0.00%] | 1.000 | 1.000 |
| 240 | 1 | 7072 | 12 | 15.9% | -3.90% | [-6.06%, -1.93%] | -2.72% | -1.18% | [-2.39%, +0.14%] | +4.43% | [+2.41%, +6.31%] | -0.01% | [-0.06%, +0.05%] | 1.000 | 1.000 |
| 240 | 2 | 7072 | 12 | 7.6% | -3.18% | [-5.30%, -1.18%] | -2.72% | -0.46% | [-1.38%, +0.46%] | +5.15% | [+3.01%, +7.01%] | -0.00% | [-0.07%, +0.06%] | 1.000 | 1.000 |
| 240 | 3 | 7072 | 12 | 4.0% | -2.97% | [-5.05%, -1.09%] | -2.72% | -0.25% | [-0.96%, +0.47%] | +5.36% | [+3.27%, +7.13%] | -0.00% | [-0.03%, +0.02%] | 1.000 | 1.000 |
| 240 | 4 | 7072 | 12 | 2.2% | -3.08% | [-5.09%, -1.22%] | -2.72% | -0.35% | [-0.93%, +0.19%] | +5.25% | [+3.06%, +7.14%] | -0.00% | [-0.03%, +0.02%] | 1.000 | 1.000 |
| 240 | 5 | 7072 | 12 | 1.2% | -2.90% | [-4.98%, -1.02%] | -2.72% | -0.17% | [-0.56%, +0.25%] | +5.43% | [+3.33%, +7.29%] | -0.00% | [-0.01%, +0.01%] | 1.000 | 1.000 |
| 240 | 7 | 7072 | 12 | 0.7% | -2.83% | [-4.91%, -0.92%] | -2.72% | -0.11% | [-0.39%, +0.14%] | +5.50% | [+3.43%, +7.30%] | -0.00% | [-0.00%, +0.00%] | 1.000 | 1.000 |
| 240 | 10 | 7072 | 12 | 0.3% | -2.74% | [-4.75%, -0.88%] | -2.72% | -0.02% | [-0.17%, +0.10%] | +5.59% | [+3.64%, +7.52%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |
| 240 | 15 | 7072 | 12 | 0.1% | -2.72% | [-4.76%, -0.86%] | -2.72% | +0.00% | [-0.08%, +0.09%] | +5.61% | [+3.56%, +7.42%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |
| 240 | 20 | 7072 | 12 | 0.0% | -2.74% | [-4.75%, -0.83%] | -2.72% | -0.01% | [-0.09%, +0.00%] | +5.59% | [+3.56%, +7.47%] | +0.00% | [+0.00%, +0.00%] | 1.000 | 1.000 |

### Frozen primary cell detail (T=120, x=2c)

| window | n | ET dates | games | trigger rate | TP ROI | TP CI95 | Hold ROI | Delta ROI | Delta CI95 | std TP | std Hold | log wealth TP | log wealth Hold | MaxDD TP | MaxDD Hold | closeout ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 4330 | 8 | 356 | 4.1% | -3.59% | [-6.09%, -1.05%] | -3.52% | -0.07% | [-0.84%, +0.75%] | 0.7297 | 0.7471 | -1.6699 | -1.6465 | -1.8041 | -1.7631 | -8.44% |
| test | 7763 | 12 | 454 | 5.1% | -3.42% | [-5.40%, -1.59%] | -3.06% | -0.36% | [-1.14%, +0.49%] | 0.7136 | 0.7375 | -2.8571 | -2.5906 | -2.8666 | -2.6033 | -8.39% |
| all | 12093 | 20 | 810 | 4.8% | -3.48% | [-4.97%, -1.97%] | -3.23% | -0.26% | [-0.83%, +0.36%] | 0.7194 | 0.7409 | -4.5269 | -4.2371 | -4.5670 | -4.2794 | -8.41% |

## 5. Placebos

- **P1 random later-snapshot exit** and **P2 price-matched exit-price permutation** are reported for every cell in the table above; the frozen primary test cell has P1 diff +4.95% (CI [+3.03%, +6.84%], p=0.0005) and P2 diff -0.00% (CI [-0.05%, +0.05%], p=0.5387).

## 6. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)

- New candidate features at entry: `entry_spread_c` (market microstructure), `entry_log_volume` (liquidity), `model_edge_pp` (model_p - mid), `rest_days` (team schedule/fatigue from nba/nhl/nfl games), `player_form_minus_line` (box trailing-5 stat mean minus line, opportunity quality/hidden luck), `starter_share5` (box rotation microstructure), `injury_flag` (injury-status ordinal).
- Direction learned on train (2026-12-03..12-10); signed Spearman OOS on test (2026-12-11..2026-12-27) with ET-date cluster bootstrap; BH/Holm over all feature x target cells plus strategy/placebo cells.

| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |
|---|---|---|---|---|---|---|
| entry_spread_c | tp_trigger | -0.047 | -1 | +0.040 | 0.0010 | 4330/7763 |
| entry_spread_c | delta_roi | -0.018 | -1 | -0.005 | 0.6803 | 4330/7763 |
| entry_log_volume | tp_trigger | +0.043 | +1 | +0.071 | 0.0010 | 4330/7763 |
| entry_log_volume | delta_roi | +0.004 | +1 | -0.001 | 0.5315 | 4330/7763 |
| model_edge_pp | tp_trigger | +0.025 | +1 | -0.018 | 0.7992 | 4094/6227 |
| model_edge_pp | delta_roi | -0.024 | -1 | +0.023 | 0.1379 | 4094/6227 |
| rest_days | tp_trigger | +0.107 | +1 | -0.081 | 1.0000 | 1936/4017 |
| rest_days | delta_roi | -0.042 | -1 | -0.023 | 0.8521 | 1936/4017 |
| player_form_minus_line | tp_trigger | +0.022 | +1 | -0.087 | 1.0000 | 1915/4577 |
| player_form_minus_line | delta_roi | +0.022 | +1 | +0.032 | 0.0599 | 1915/4577 |
| starter_share5 | tp_trigger | +0.005 | +1 | -0.081 | 1.0000 | 1922/4577 |
| starter_share5 | delta_roi | +0.037 | +1 | +0.038 | 0.0190 | 1922/4577 |
| injury_flag | tp_trigger | +0.077 | +1 | -0.021 | 0.9560 | 1976/3745 |
| injury_flag | delta_roi | -0.015 | -1 | -0.002 | 0.6304 | 1976/3745 |

- Feature cells passing BH q<=0.05: ['feat|entry_spread_c|tp_trigger|signed_rho>0', 'feat|entry_log_volume|tp_trigger|signed_rho>0']; passing Holm q<=0.05: none. The two BH-passing cells predict take-profit trigger incidence (spread and volume), not P&L (delta_roi OOS p>=0.53), so this is a process/activity lead only and not promoted.

## 7. Brier / log-loss gate

- {"n_legs": 6227, "brier_model": 0.21322436725478236, "brier_kalshi_mid": 0.20093974626625985, "brier_close_proxy": 0.19977733258390878, "logloss_model": 0.6242044991186448, "logloss_kalshi_mid": 0.5903178340325412, "logloss_close_proxy": 0.5875261429094106, "brier_delta_model_minus_mid": 0.01228462098852251, "brier_delta_model_minus_close": 0.013447034670873576, "model_beats_mid_brier": false, "model_beats_mid_logloss": false, "model_beats_close_brier": false, "model_beats_close_logloss": false, "b1_market_close_available": false, "b1_market_close_note": "no separate closing-price vintage exists beyond the latest pregame snapshot; B1_market_close proxy = last valid pregame mid (spread<=0.05), so the two-baseline Brier gate cannot be separately certified", "two_baseline_brier_gate_ok": false}

## 8. Multiple testing + gate

- Registered cells: 95; BH q<=0.05: 2; Holm q<=0.05: 0.
- EDGE gate components: {"oos_n_ge_50": true, "oos_et_dates_ge_15": false, "oos_roi_pos_ci_low_gt_0": false, "oos_beats_hold_ci_low_gt_0": false, "oos_beats_price_matched_placebo_ci_low_gt_0": false, "bh_q_le_0_05_frozen_roi": false, "holm_q_le_0_05_frozen_roi": false, "brier_two_baseline_gate_ok": false}.
- DEPLOYABLE FIX components: {"oos_var_ratio_lt_1": true, "oos_max_dd_improved": false, "oos_log_wealth_not_worse": false, "oos_delta_ci_low_gt_minus_2c": true}.

## 9. Verdict

**NO EDGE** - confidence high on the Dec-2026 OOS test window. The pre-tip take-profit rule at the bid did not clear the EDGE gate on the Dec-2026 OOS test window. At the frozen threshold (T=120, x*=2c) OOS test fee-adjusted ROI is -3.42% (95% two-way cluster CI [-5.40%, -1.59%]) vs hold -3.06%, delta -0.36% (CI [-1.14%, +0.49%]); n=7763 over 12 ET dates; BH q=1.000, Holm q=1.000; model beats both B1_market_close and Kalshi mid on Brier/log-loss = False. Why it missed: selling at the bid pays the spread a second time plus a second taker fee, and the rise trigger filters toward sides whose bid momentum is informative (winners continue to settle), so the take-profit policy cuts fee-adjusted ROI relative to holding to settlement; the frozen cell's real-minus-placebo difference is also not positive with CI lower bound > 0; and the test window has only 12 eligible ET dates (<15 required) because near-tip snapshots are missing in the quote archive on 2026-12-14 and 2026-12-19 and some dates have no settled matched tickers (12-15, 12-20, 12-24). Variance is only marginally lower (std ratio 0.968) while max drawdown and log-wealth worsen. Next branches: (A) test a stop-loss / adverse-move exit rule and a partial-lock-in (sell fraction recovering original cost) rule on the same bid paths; (B) test take-profit conditioned on model-to-market divergence (`model_p - mid` and stale-quote states) on a longer multi-month bid-path archive with >=15 OOS ET dates.

Artifacts: `research/freebuff_runs/fbq903_strat_pretip_take_profit_sell_at_bid.json`, `research/freebuff_runs/fbq903_strat_pretip_take_profit_sell_at_bid.md`, script `research/freebuff_runs/fbq903_strat_pretip_take_profit_sell_at_bid.py` (no _preds.csv retained: verdict is not EDGE/DEPLOYABLE FIX).
