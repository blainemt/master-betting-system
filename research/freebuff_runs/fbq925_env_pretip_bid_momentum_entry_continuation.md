# FBQ-925 - Pre-tip bid-rise entry signal at the real T-30 ask vs price-matched no-rise placebo

- **Verdict:** **NO EDGE** (confidence high on the Dec-2026 OOS test window; deployable_fix=False).
- **Generated:** 2026-12-29T05:22:41Z (research only; no bets, no RFQs, no DB writes, no git push).
- **Parent:** FBQ-903 (pre-tip take-profit sell-at-bid, NO EDGE: bid momentum is informative), FBQ-906 (momentum-gated rollover re-entry, NO EDGE).

## 1. Strongest counterargument first

The bid rise is already reflected in the T-30 ask: by the time the bid has risen >= X cents, the ask is higher too, so buying at the T-30 ask pays the full spread plus a taker fee for information the market has already priced. If continuation is only at the rate implied by the ask, fee-adjusted ROI is negative and the price-matched no-rise placebo at the same ask cents has the same ROI. Any apparent edge must survive the real ask, the exact taker fee, and the ask-cent-matched no-rise placebo.

## 2. Design

- **Universe:** full multi-date `research/model_continuous/quote_time_log` real Kalshi pregame bid/ask joined to `results.jsonl`; spread <= 0.05; settled yes/no finalized only (void/DNP excluded); both sides evaluated as separate $1-face contracts.
- **Signal window (primary):** start bid = first valid pregame quote with minutes_to_tip in [120, 165); entry = first valid pregame quote with minutes_to_tip in [30, 75) (T-30 ask). `bid_rise_c = bid(entry) - bid(start)` in integer cents. Trigger if `bid_rise_c >= X`.
- **Entry:** buy the side at the T-30 real ask; pay exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` dollars; hold to settlement. Primary ask band [0.05, 0.95]; sensitivity windows 180->30, 90->30, 120->60 and sensitivity bands [0.35, 0.80], [0.10, 0.90] all reported and counted in multiplicity.
- **Sweep and freeze:** threshold grid `X in [1, 2, 3, 4, 5, 7, 10, 15, 20]` cents; swept on train ET 2026-12-03..2026-12-10; frozen on the best train fee-adjusted ROI among thresholds with >= 50 train triggers (primary config); tested OOS ET 2026-12-11..2026-12-27.
- **Placebo (every cell):** price-matched no-rise sides (`bid_rise_c <= 0`), matched within (ET slate_date, entry ask cent) to the triggered ask-cent distribution (5c-bin, date, global fallbacks), paired two-way cluster bootstrap (ET date x game).
- **Statistics:** two-way cluster bootstrap (ET slate_date x game) B=2000 primary / B=1000 sensitivity, one-sided p; date-cluster bootstrap for feature Spearman; BH + Holm across the union family of all tested strategy, placebo and feature cells.
- **Historical walk-forward:** no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26 (only single closing prices / in-game snapshots), so historical folds are not estimable; the study is the Dec-2026 F3 test.

## 3. Data verification

- `quote_time_log` full pregame coverage: 3426814 rows, 77236 tickers, 28 ET dates (2026-12-03 00:00:00..2026-12-30 00:00:00); matched tickers in results.jsonl = 33736; F3 gate (>=15 ET dates, >=23k legs) = **PASS**.
- `results.jsonl`: 34399 rows; finalized yes/no unique tickers = 33925; void/determined excluded = 474.
- Band rows (primary 5-95c, spread<=0.05, Dec 03-27): 2308240.
- Entry counts per config:
  - `W120_30_band05_95`: valid quotes=105057, matched settled=51615, ET dates=20
  - `W180_30_band05_95`: valid quotes=101260, matched settled=49372, ET dates=20
  - `W90_30_band05_95`: valid quotes=110641, matched settled=53373, ET dates=20
  - `W120_60_band05_95`: valid quotes=105359, matched settled=51714, ET dates=20
  - `W120_30_band35_80`: valid quotes=46081, matched settled=11910, ET dates=20
  - `W120_30_band10_90`: valid quotes=87908, matched settled=40816, ET dates=20
- Test-window ET dates at primary config: 12 present -> ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27']; missing calendar dates: ['2026-12-14', '2026-12-15', '2026-12-19', '2026-12-20', '2026-12-24'].
- Raw tables: NBA games 3904, NHL games 4547, NFL games 1127, NBA box 6579, NHL box 17712, NBA injury 14430, kalshi_pregame_snapshots 3028906 (2026-12-03..2026-12-26).
- Historical walk-forward estimable: False — no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26; kalshi_pregame_snapshots.parquet and quote_time_log only cover Dec-2026, box-score parquets start 2026-10/11, so historical season folds are not estimable.

## 4. F3 coverage gate (CoS-064 guardrail 2)

- gate_15_et_dates=True, gate_23k_legs=True, gate_pass=True.

## 5. Frozen threshold and train sweep (primary config)

**Frozen threshold: window 120->30 min, band [0.05, 0.95], x*=2c.**

| x c | train n | train ROI | train placebo | train diff | test n | test ET dates | trigger rate | test ROI | test CI95 | test placebo | test diff | test diff CI95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 4882 | -6.59% | -9.76% | +3.17% | 8194 | 12 | 24.84% | -3.85% | [-9.77%, +2.22%] | -9.77% | +5.91% | [-0.68%, +12.36%] |
| 2 | 1341 | -6.14% | -8.26% | +2.12% | 2141 | 12 | 6.49% | -0.46% | [-13.57%, +14.46%] | -9.66% | +9.20% | [-4.90%, +24.54%] |
| 3 | 421 | -10.63% | -6.85% | -3.78% | 778 | 12 | 2.36% | +0.82% | [-20.33%, +23.53%] | -9.35% | +10.17% | [-10.55%, +31.77%] |
| 4 | 164 | -9.95% | -10.29% | +0.34% | 360 | 12 | 1.09% | +10.84% | [-15.78%, +45.15%] | -9.39% | +20.23% | [-7.93%, +54.12%] |
| 5 | 81 | -16.14% | -10.26% | -5.89% | 205 | 12 | 0.62% | +6.24% | [-26.44%, +44.07%] | -10.25% | +16.50% | [-15.27%, +56.20%] |
| 7 | 40 | -28.47% | -10.14% | -18.33% | 90 | 8 | 0.27% | +8.54% | [-41.72%, +84.75%] | -6.46% | +14.99% | [-31.13%, +82.97%] |
| 10 | 13 | -26.95% | -10.15% | -16.80% | 33 | 7 | 0.10% | -3.84% | [-73.38%, +63.62%] | -4.41% | +0.57% | [-64.52%, +61.29%] |
| 15 | 9 | -40.92% | -24.23% | -16.69% | 4 | 3 | 0.01% | +79.62% | [+0.00%, +185.71%] | +26.94% | +52.68% | [+0.00%, +178.57%] |

## 6. Main results - all configs x thresholds (OOS test 2026-12-11..2026-12-27, fee-adjusted ROI per $1 stake)

| Config | x c | n | ET dates | trigger rate | ROI | ROI CI95 | Placebo ROI | Real-placebo diff | Diff CI95 | q_BH(roi) | q_Holm(roi) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| W120_30_band05_95 | 1 | 8194 | 12 | 24.84% | -3.85% | [-9.77%, +2.22%] | -9.77% | +5.91% | [-0.68%, +12.36%] | 1.000 | 1.000 |
| W120_30_band05_95 | 2 | 2141 | 12 | 6.49% | -0.46% | [-13.57%, +14.46%] | -9.66% | +9.20% | [-4.90%, +24.54%] | 0.951 | 1.000 |
| W120_30_band05_95 | 3 | 778 | 12 | 2.36% | +0.82% | [-20.33%, +23.53%] | -9.35% | +10.17% | [-10.55%, +31.77%] | 0.951 | 1.000 |
| W120_30_band05_95 | 4 | 360 | 12 | 1.09% | +10.84% | [-15.78%, +45.15%] | -9.39% | +20.23% | [-7.93%, +54.12%] | 0.878 | 1.000 |
| W120_30_band05_95 | 5 | 205 | 12 | 0.62% | +6.24% | [-26.44%, +44.07%] | -10.25% | +16.50% | [-15.27%, +56.20%] | 0.902 | 1.000 |
| W120_30_band05_95 | 7 | 90 | 8 | 0.27% | +8.54% | [-41.72%, +84.75%] | -6.46% | +14.99% | [-31.13%, +82.97%] | 0.950 | 1.000 |
| W120_30_band05_95 | 10 | 33 | 7 | 0.10% | -3.84% | [-73.38%, +63.62%] | -4.41% | +0.57% | [-64.52%, +61.29%] | 0.951 | 1.000 |
| W120_30_band05_95 | 15 | 4 | 3 | 0.01% | +79.62% | [+0.00%, +185.71%] | +26.94% | +52.68% | [+0.00%, +178.57%] | 0.434 | 1.000 |
| W180_30_band05_95 | 1 | 8738 | 12 | 27.33% | -6.19% | [-11.65%, -0.40%] | -9.69% | +3.50% | [-2.47%, +9.37%] | 1.000 | 1.000 |
| W180_30_band05_95 | 2 | 2513 | 12 | 7.86% | -1.68% | [-14.57%, +11.84%] | -9.50% | +7.82% | [-4.57%, +22.79%] | 0.951 | 1.000 |
| W180_30_band05_95 | 3 | 914 | 12 | 2.86% | +5.27% | [-15.83%, +26.49%] | -9.61% | +14.88% | [-4.41%, +36.07%] | 0.902 | 1.000 |
| W180_30_band05_95 | 4 | 421 | 12 | 1.32% | +10.62% | [-15.95%, +39.17%] | -8.36% | +18.98% | [-10.22%, +49.98%] | 0.878 | 1.000 |
| W180_30_band05_95 | 5 | 220 | 11 | 0.69% | +8.42% | [-25.11%, +40.61%] | -10.06% | +18.48% | [-16.61%, +57.88%] | 0.878 | 1.000 |
| W180_30_band05_95 | 7 | 90 | 8 | 0.28% | +9.86% | [-36.44%, +69.51%] | -3.81% | +13.66% | [-34.02%, +88.78%] | 0.902 | 1.000 |
| W180_30_band05_95 | 10 | 34 | 7 | 0.11% | +16.89% | [-42.47%, +89.00%] | -3.36% | +20.25% | [-36.33%, +88.05%] | 0.878 | 1.000 |
| W180_30_band05_95 | 15 | 7 | 4 | 0.02% | +58.34% | [+17.65%, +147.62%] | +10.64% | +47.70% | [+8.55%, +149.44%] | 0.127 | 1.000 |
| W180_30_band05_95 | 20 | 1 | 1 | 0.00% | +38.89% | [n/a, n/a] | -22.84% | +61.73% | [n/a, n/a] | nan | nan |
| W90_30_band05_95 | 1 | 7912 | 12 | 23.29% | -4.06% | [-10.37%, +1.82%] | -9.90% | +5.84% | [-1.21%, +12.58%] | 1.000 | 1.000 |
| W90_30_band05_95 | 2 | 1958 | 12 | 5.76% | -1.48% | [-15.48%, +13.79%] | -9.04% | +7.56% | [-6.22%, +21.62%] | 0.951 | 1.000 |
| W90_30_band05_95 | 3 | 707 | 12 | 2.08% | -1.45% | [-23.89%, +24.36%] | -9.41% | +7.96% | [-12.82%, +33.35%] | 0.951 | 1.000 |
| W90_30_band05_95 | 4 | 336 | 12 | 0.99% | +2.97% | [-26.19%, +36.31%] | -10.06% | +13.03% | [-14.96%, +45.29%] | 0.951 | 1.000 |
| W90_30_band05_95 | 5 | 187 | 12 | 0.55% | +8.67% | [-30.22%, +49.81%] | -10.72% | +19.39% | [-17.22%, +57.39%] | 0.902 | 1.000 |
| W90_30_band05_95 | 7 | 83 | 9 | 0.24% | +14.21% | [-39.38%, +91.78%] | -8.71% | +22.92% | [-29.34%, +96.83%] | 0.902 | 1.000 |
| W90_30_band05_95 | 10 | 30 | 8 | 0.09% | +17.46% | [-65.81%, +106.22%] | -6.89% | +24.35% | [-53.96%, +101.32%] | 0.878 | 1.000 |
| W90_30_band05_95 | 15 | 5 | 4 | 0.01% | +85.36% | [+0.00%, +185.71%] | -8.77% | +94.14% | [+28.68%, +200.00%] | 0.357 | 1.000 |
| W120_60_band05_95 | 1 | 6039 | 12 | 18.26% | -4.57% | [-11.30%, +2.96%] | -10.35% | +5.78% | [-1.46%, +12.87%] | 1.000 | 1.000 |
| W120_60_band05_95 | 2 | 1180 | 12 | 3.57% | +2.39% | [-13.53%, +24.08%] | -8.53% | +10.93% | [-6.94%, +33.43%] | 0.902 | 1.000 |
| W120_60_band05_95 | 3 | 377 | 12 | 1.14% | +8.76% | [-19.85%, +40.07%] | -6.98% | +15.73% | [-12.32%, +49.91%] | 0.878 | 1.000 |
| W120_60_band05_95 | 4 | 160 | 11 | 0.48% | +18.27% | [-23.54%, +69.52%] | -4.42% | +22.69% | [-21.63%, +78.60%] | 0.863 | 1.000 |
| W120_60_band05_95 | 5 | 85 | 9 | 0.26% | +21.93% | [-37.08%, +99.80%] | -2.70% | +24.64% | [-35.94%, +110.15%] | 0.878 | 1.000 |
| W120_60_band05_95 | 7 | 37 | 7 | 0.11% | +38.21% | [-51.69%, +165.84%] | +3.21% | +35.00% | [-51.44%, +173.92%] | 0.878 | 1.000 |
| W120_60_band05_95 | 10 | 13 | 6 | 0.04% | +17.88% | [-87.96%, +113.22%] | +11.68% | +6.20% | [-77.17%, +133.05%] | 0.902 | 1.000 |
| W120_60_band05_95 | 15 | 3 | 3 | 0.01% | -50.98% | [-100.00%, +47.06%] | +13.88% | -64.86% | [-181.82%, +32.68%] | 1.000 | 1.000 |
| W120_30_band35_80 | 1 | 2150 | 12 | 28.33% | -0.68% | [-6.28%, +4.93%] | -5.39% | +4.71% | [-1.17%, +10.84%] | 0.951 | 1.000 |
| W120_30_band35_80 | 2 | 720 | 12 | 9.49% | +4.24% | [-8.77%, +14.41%] | -5.71% | +9.95% | [+0.12%, +20.04%] | 0.878 | 1.000 |
| W120_30_band35_80 | 3 | 324 | 12 | 4.27% | +5.56% | [-16.31%, +24.38%] | -6.12% | +11.67% | [-6.87%, +28.48%] | 0.878 | 1.000 |
| W120_30_band35_80 | 4 | 169 | 12 | 2.23% | +2.44% | [-24.57%, +28.40%] | -7.86% | +10.30% | [-17.07%, +35.87%] | 0.951 | 1.000 |
| W120_30_band35_80 | 5 | 99 | 12 | 1.30% | +1.83% | [-30.11%, +37.75%] | -13.07% | +14.90% | [-22.68%, +51.91%] | 0.951 | 1.000 |
| W120_30_band35_80 | 7 | 52 | 8 | 0.69% | -2.10% | [-43.69%, +54.43%] | -8.42% | +6.32% | [-32.96%, +57.27%] | 0.951 | 1.000 |
| W120_30_band35_80 | 10 | 20 | 6 | 0.26% | -17.57% | [-100.00%, +69.54%] | -6.42% | -11.16% | [-101.97%, +66.42%] | 0.960 | 1.000 |
| W120_30_band35_80 | 15 | 2 | 2 | 0.03% | -26.47% | [-100.00%, +47.06%] | +71.74% | -98.21% | [-212.77%, +16.34%] | 0.960 | 1.000 |
| W120_30_band10_90 | 1 | 6661 | 12 | 25.59% | -2.52% | [-8.91%, +3.70%] | -9.53% | +7.02% | [+0.49%, +13.42%] | 0.988 | 1.000 |
| W120_30_band10_90 | 2 | 1898 | 12 | 7.29% | +2.18% | [-11.34%, +17.94%] | -9.62% | +11.79% | [-2.09%, +27.19%] | 0.931 | 1.000 |
| W120_30_band10_90 | 3 | 732 | 12 | 2.81% | +1.57% | [-19.66%, +24.17%] | -9.36% | +10.92% | [-8.50%, +32.75%] | 0.951 | 1.000 |
| W120_30_band10_90 | 4 | 347 | 12 | 1.33% | +9.34% | [-18.03%, +41.53%] | -9.42% | +18.76% | [-8.86%, +49.98%] | 0.878 | 1.000 |
| W120_30_band10_90 | 5 | 196 | 12 | 0.75% | +7.32% | [-26.38%, +46.99%] | -10.65% | +17.96% | [-12.75%, +54.20%] | 0.902 | 1.000 |
| W120_30_band10_90 | 7 | 88 | 8 | 0.34% | +9.81% | [-42.84%, +77.38%] | -6.52% | +16.33% | [-28.71%, +89.05%] | 0.951 | 1.000 |
| W120_30_band10_90 | 10 | 33 | 7 | 0.13% | -3.84% | [-71.51%, +64.09%] | -4.41% | +0.57% | [-59.48%, +63.86%] | 0.951 | 1.000 |
| W120_30_band10_90 | 15 | 4 | 3 | 0.02% | +79.62% | [+0.00%, +185.71%] | +26.94% | +52.68% | [+0.00%, +178.57%] | 0.421 | 1.000 |

Frozen primary cell detail (train / test / all):

| split | n | ET dates | games | trigger rate | ROI | ROI CI95 | Placebo ROI | Real-placebo diff | Diff CI95 | std ROI | pnl/face | match L1 frac |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 1341 | 8 | 296 | 7.20% | -6.14% | [-23.13%, +11.08%] | -8.26% | +2.12% | [-16.73%, +18.95%] | 1.505 | -0.0187 | 1.00 |
| test | 2141 | 12 | 333 | 6.49% | -0.46% | [-13.57%, +14.46%] | -9.66% | +9.20% | [-4.90%, +24.54%] | 1.418 | -0.0053 | 1.00 |
| all | 3482 | 20 | 629 | 6.75% | -2.65% | [-13.26%, +9.40%] | -9.12% | +6.47% | [-4.31%, +17.99%] | 1.452 | -0.0104 | 1.00 |

## 7. Placebos

- Every cell above is compared to the price-matched no-rise placebo (control pool `bid_rise_c <= 0` matched within ET date x entry ask cent to the triggered ask-cent distribution). Paired two-way cluster bootstrap CIs are reported in the last columns.
- Frozen test cell: real ROI -0.46%, placebo ROI -9.66%, real-minus-placebo +9.20% (95% CI [-4.90%, +24.54%], p=0.1119).

## 8. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)

- Candidate entry features: `entry_spread_c`, `ask_rise_c` (ask momentum), `spread_change_c` (spread tightening), `bid_velocity_c_per_min` (rise per minute), `entry_log_volume` (liquidity), `model_edge_pp` (model_p - mid), `size_imbalance` (yes bid/ask size imbalance), `entry_mtt` (timing), `rest_days` (team schedule/fatigue), `player_form_minus_line` (box trailing-5 form minus line), `starter_share5` (rotation microstructure), `injury_flag` (injury-status ordinal).
- Direction learned on train (2026-12-03..12-10); signed Spearman OOS on test (2026-12-11..12-27) with ET-date cluster bootstrap; BH/Holm over all feature x target cells plus strategy/placebo cells.

| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |
|---|---|---|---|---|---|---|
| entry_spread_c | roi | -0.113 | -1 | +0.055 | 0.0010 | 18631/32984 |
| entry_spread_c | trigger | -0.056 | -1 | +0.040 | 0.0070 | 18631/32984 |
| ask_rise_c | roi | +0.016 | +1 | +0.049 | 0.0010 | 18631/32984 |
| ask_rise_c | trigger | +0.295 | +1 | +0.342 | 0.0010 | 18631/32984 |
| spread_change_c | roi | -0.001 | -1 | -0.003 | 0.8402 | 18631/32984 |
| spread_change_c | trigger | +0.225 | +1 | +0.165 | 0.0010 | 18631/32984 |
| bid_velocity_c_per_min | roi | +0.017 | +1 | +0.053 | 0.0010 | 18631/32984 |
| bid_velocity_c_per_min | trigger | +0.485 | +1 | +0.460 | 0.0010 | 18631/32984 |
| entry_log_volume | roi | +0.073 | +1 | +0.074 | 0.0010 | 18631/32984 |
| entry_log_volume | trigger | +0.048 | +1 | +0.075 | 0.0010 | 18631/32984 |
| model_edge_pp | roi | -0.002 | -1 | +0.043 | 0.0070 | 17694/30241 |
| model_edge_pp | trigger | -0.074 | -1 | +0.077 | 0.0010 | 17694/30241 |
| size_imbalance | roi | -0.028 | -1 | +0.001 | 0.4845 | 18631/32984 |
| size_imbalance | trigger | +0.005 | +1 | +0.004 | 0.2627 | 18631/32984 |
| entry_mtt | roi | +0.006 | +1 | +0.001 | 0.3696 | 18631/32984 |
| entry_mtt | trigger | +0.011 | +1 | -0.029 | 0.9570 | 18631/32984 |
| rest_days | roi | -0.003 | -1 | +0.004 | 0.1139 | 8239/18240 |
| rest_days | trigger | +0.062 | +1 | -0.038 | 0.9870 | 8239/18240 |
| player_form_minus_line | roi | +0.056 | +1 | +0.044 | 0.0010 | 8143/20618 |
| player_form_minus_line | trigger | +0.003 | +1 | -0.023 | 0.9960 | 8143/20618 |
| starter_share5 | roi | -0.001 | -1 | +0.005 | 0.0010 | 8177/20618 |
| starter_share5 | trigger | -0.011 | -1 | +0.066 | 0.0010 | 8177/20618 |
| injury_flag | roi | -0.002 | -1 | +0.002 | 0.0969 | 8404/20859 |
| injury_flag | trigger | +0.029 | +1 | -0.001 | 0.5744 | 8404/20859 |
- Feature cells passing BH q<=0.05: ['entry_spread_c|roi', 'ask_rise_c|roi', 'ask_rise_c|trigger', 'spread_change_c|trigger', 'bid_velocity_c_per_min|roi', 'bid_velocity_c_per_min|trigger', 'entry_log_volume|roi', 'entry_log_volume|trigger', 'model_edge_pp|trigger', 'player_form_minus_line|roi', 'starter_share5|roi', 'starter_share5|trigger']; passing Holm q<=0.05: ['none'].

## 9. Brier / log-loss gate

- {"b1_market_close_available": false, "b1_market_close_note": "no separate closing-price vintage exists beyond the latest pregame snapshot; B1_market_close proxy = last valid pregame mid (spread<=0.05), so the two-baseline Brier gate cannot be separately certified", "brier_close_proxy": 0.1376836270240849, "brier_delta_model_minus_close": 0.006164153216666329, "brier_delta_model_minus_mid": 0.005859179750888677, "brier_kalshi_mid": 0.13798860048986256, "brier_model": 0.14384778024075123, "logloss_close_proxy": 0.43862057647235636, "logloss_kalshi_mid": 0.4394739687765019, "logloss_model": 0.45901600783485647, "model_beats_close_brier": false, "model_beats_close_logloss": false, "model_beats_mid_brier": false, "model_beats_mid_logloss": false, "n_legs": 29396, "two_baseline_brier_gate_ok": false}

## 10. Multiple testing + gate

- Registered cells: 228; BH q<=0.05: 15; Holm q<=0.05: 0.
- EDGE gate components: {"bh_q_le_0_05_frozen_roi": false, "brier_two_baseline_gate_ok": false, "holm_q_le_0_05_frozen_roi": false, "oos_beats_price_matched_placebo_ci_low_gt_0": false, "oos_et_dates_ge_15": false, "oos_n_ge_50": true, "oos_roi_pos_ci_low_gt_0": false}
- DEPLOYABLE FIX components: {"calibration_beats_mid_and_close_proxy": false, "frozen_roi_ci_low_gt_minus_5pct": false, "no_edge": true, "two_baseline_brier_gate_ok": false}

## 11. Verdict

**NO EDGE** - confidence high on the Dec-2026 OOS test window. The pre-tip bid-rise entry signal did not clear the EDGE gate on the Dec-2026 OOS test window. At the frozen threshold (120->30 min, x*=2c) OOS test fee-adjusted ROI is -0.46% (95% two-way cluster CI [-13.57%, +14.46%]) vs price-matched no-rise placebo -9.66%, difference +9.20% (CI [-4.90%, +24.54%]); n=2141 over 12 ET dates; BH q=0.951, Holm q=1.000; model beats both B1_market_close and Kalshi mid on Brier/log-loss = False. Why it missed: the frozen cell's OOS test ROI is -0.46% with 95% two-way cluster CI [-13.57%, +14.46%] (CI lower bound not > 0); the real-minus-price-matched-no-rise-placebo difference is +9.20% with CI [-4.90%, +24.54%] (not positive with CI lower bound > 0); multiplicity fails (frozen ROI q_BH=0.951, q_Holm=1.000 vs <=0.05); test window has 12 eligible ET dates (<15 required); the two-baseline Brier/log-loss gate cannot be certified (no separate B1_market_close vintage; model beats Kalshi mid on Brier=False, log-loss=False). Next branches: (A) test a continuous bid/ask order-flow score (multi-snapshot bid slope plus spread tightening and size imbalance) as a ranking/filter on the same T-30 entry universe with a longer quote_time_log window (>=15 test ET dates); (B) test pre-tip limit-order entry at the bid (maker) with the empirical maker fill-conditional adverse-selection simulator (`fbq667_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) so fill adverse selection is priced in.

Artifacts: `research/freebuff_runs/fbq925_env_pretip_bid_momentum_entry_continuation.json`, `research/freebuff_runs/fbq925_env_pretip_bid_momentum_entry_continuation.md`, script `research/freebuff_runs/fbq925_env_pretip_bid_momentum_entry_continuation.py` (no _preds.csv retained: verdict is not EDGE/DEPLOYABLE FIX).
