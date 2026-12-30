# FBQ-926 - Pre-tip bid drop: is the opposite side underpriced at its real T-30 ask?

- **Verdict:** **NO EDGE** (confidence high on the Dec-2026 OOS test window; deployable_fix=False).
- **Generated:** 2026-12-29T05:30:50Z (research only; no bets, no RFQs, no DB writes, no git push).
- **Parent:** FBQ-903 (pre-tip take-profit sell-at-bid, NO EDGE); mirror sibling FBQ-925 (bid-rise continuation entry, NO EDGE).

## 1. Strongest counterargument first

A pre-tip bid drop is mostly spread widening or mechanical complement re-pricing, not information: the opposite side's ask moves in lockstep (no_ask = 1 - yes_bid at the same snapshot), so buying the opposite side after a drop pays the taker fee for exactly the price the market already moved to. The data confirm this lockstep: at the frozen threshold the mean trigger-side bid drop is 5.98c and the mean opposite-side ask rise is 5.98c (pass-through ratio 1.00; exact-cent lockstep on 100.0% of triggers; within 1c on 100.0%). Any apparent edge must survive the real ask, the exact taker fee, and the ask-cent-matched no-drop placebo.

## 2. Design

- **Universe:** full multi-date `research/model_continuous/quote_time_log` real Kalshi pregame bid/ask joined to `results.jsonl`; spread <= 0.05; settled yes/no finalized only (void/DNP excluded); both sides evaluated as trigger sides, each triggering a purchase of the opposite side as a $1-face contract at its own real ask.
- **Signal window (primary):** trigger-side start bid = first valid pregame quote with minutes_to_tip in [120, 165); entry = first valid pregame quote in [30, 75) (T-30). `bid_drop_c = bid(start) - bid(entry)` in integer cents. **Spread-widening events excluded:** start spread <= 0.05, entry spread <= 0.05, and entry spread <= start spread (an allow-widen sensitivity config is reported and counted in multiplicity).
- **Entry:** when `bid_drop_c >= X` on the trigger side, buy the **opposite side** (same ticker, other side) at its own real T-30 ask (valid ask, spread <= 0.05); pay exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` dollars; hold to settlement (payout 1 if the opposite side wins). Primary bought-side ask band [0.05, 0.95]; sensitivity windows 180->30, 90->30, 120->60 and sensitivity bands [0.35, 0.80], [0.10, 0.90] all reported and counted in multiplicity.
- **Sweep and freeze:** threshold grid `X in [1, 2, 3, 4, 5, 7, 10, 15, 20]` cents; swept on train ET 2026-12-03..2026-12-10; frozen on the best train fee-adjusted ROI among thresholds with >= 50 train triggers (primary config); tested OOS ET 2026-12-11..2026-12-27.
- **Placebo (every cell):** price-matched no-drop trigger sides (`bid_drop_c <= 0`, spread not widened), buying the opposite side at ask, matched within (ET slate_date, bought-side entry ask cent) to the triggered ask-cent distribution (5c-bin, date, global fallbacks), paired two-way cluster bootstrap (ET date x game).
- **Statistics:** two-way cluster bootstrap (ET slate_date x game) B=2000 primary / B=1000 sensitivity, one-sided p; date-cluster bootstrap for feature Spearman; BH + Holm across the union family of all tested strategy, placebo and feature cells.
- **Historical walk-forward:** no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26 (only single closing prices / in-game snapshots), so historical folds are not estimable; the study is the Dec-2026 F3 test.

## 3. Data verification

- `quote_time_log` full pregame coverage: 3426814 rows, 77236 tickers, 28 ET dates (2026-12-03 00:00:00..2026-12-30 00:00:00); matched tickers in results.jsonl = 33736; F3 gate (>=15 ET dates, >=23k legs) = **PASS**.
- `results.jsonl`: 34399 rows; finalized yes/no unique tickers = 33925; void/determined excluded = 474.
- Band rows (primary 5-95c, spread<=0.05, Dec 03-27): 2308240.
- Entry counts per config:
  - `W120_30_band05_95_nowiden`: valid quotes=114440, settled=55964, matched opposite=55470, spread-widen excluded=10674, after band=41259, ET dates=20
  - `W180_30_band05_95_nowiden`: valid quotes=110175, settled=53316, matched opposite=52906, spread-widen excluded=10576, after band=39180, ET dates=20
  - `W90_30_band05_95_nowiden`: valid quotes=120509, settled=57990, matched opposite=57414, spread-widen excluded=10562, after band=43075, ET dates=20
  - `W120_60_band05_95_nowiden`: valid quotes=114775, settled=56048, matched opposite=55560, spread-widen excluded=9870, after band=42110, ET dates=20
  - `W120_30_band35_80_nowiden`: valid quotes=114440, settled=55964, matched opposite=55470, spread-widen excluded=10674, after band=9877, ET dates=20
  - `W120_30_band10_90_nowiden`: valid quotes=114440, settled=55964, matched opposite=55470, spread-widen excluded=10674, after band=32594, ET dates=20
  - `W120_30_band05_95_allowwiden`: valid quotes=114440, settled=55964, matched opposite=55470, spread-widen excluded=0, after band=51131, ET dates=20
- Test-window ET dates at primary config: 12 present -> ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27']; missing calendar dates: ['2026-12-14', '2026-12-15', '2026-12-19', '2026-12-20', '2026-12-24'].
- Raw tables: NBA games 3904, NHL games 4547, NFL games 1127, NBA box 6579, NHL box 17712, NBA injury 14430, kalshi pregame snapshots 3028906.
- Historical season walk-forward: **not estimable** - no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26; kalshi_pregame_snapshots.parquet and quote_time_log only cover Dec-2026, box-score parquets start 2026-10/11, so historical season folds are not estimable.

## 4. Lockstep / spread-widening diagnostic

- **all primary entries** (trigger bid_drop >= 4c, n=311): mean trigger-side bid drop 5.98c; mean opposite ask rise 5.98c; mean opposite bid rise 6.29c; pass-through ratio 1.00; corr(drop, opposite ask rise) 1.000; exact-cent lockstep 100.0%, within 1c 100.0%, within 2c 100.0%; spread widened on 0.00% of triggers.
- **test-window primary entries** (trigger bid_drop >= 4c, n=211): mean trigger-side bid drop 5.76c; mean opposite ask rise 5.76c; mean opposite bid rise 6.09c; pass-through ratio 1.00; corr(drop, opposite ask rise) 1.000; exact-cent lockstep 100.0%, within 1c 100.0%, within 2c 100.0%; spread widened on 0.00% of triggers.
- Any positive drop (before threshold, n=6036): mean drop 1.50c, mean opposite ask rise 1.50c, corr 1.000, spread widened on 0.00%.

## 5. Main results - frozen threshold and sweep (fee-adjusted ROI, per $1 stake)

**Frozen threshold (chosen on train): W120_30_band05_95_nowiden (trigger bid window 120->30 min, bought-side band 0.05-0.95, nowiden=True), x*=4c; train ROI -0.29%; OOS test ROI +11.27%, CI [-20.85%, +43.78%], n=211, ET dates=12.**

### OOS test cells (2026-12-11..2026-12-27), every config and threshold

| config | x c | n | ET dates | trigger rate | ROI | ROI CI95 | Placebo ROI | Real-placebo diff | Diff CI95 | q_BH(roi) | q_Holm(roi) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| W120_30_band05_95_nowiden | 1 | 3923 | 12 | 15.05% | -4.52% | [-11.93%, +2.49%] | -8.07% | +3.54% | [-3.99%, +10.95%] | 1.000 | 1.000 |
| W120_30_band05_95_nowiden | 2 | 980 | 12 | 3.76% | -0.36% | [-17.37%, +18.98%] | -8.87% | +8.51% | [-9.13%, +28.25%] | 1.000 | 1.000 |
| W120_30_band05_95_nowiden | 3 | 407 | 12 | 1.56% | +5.57% | [-19.00%, +32.86%] | -9.29% | +14.86% | [-8.12%, +40.98%] | 0.930 | 1.000 |
| W120_30_band05_95_nowiden | 4 | 211 | 12 | 0.81% | +11.27% | [-20.85%, +43.78%] | -9.37% | +20.64% | [-10.87%, +53.61%] | 0.798 | 1.000 |
| W120_30_band05_95_nowiden | 5 | 119 | 11 | 0.46% | +16.83% | [-25.18%, +64.92%] | -10.57% | +27.40% | [-13.83%, +75.19%] | 0.798 | 1.000 |
| W120_30_band05_95_nowiden | 7 | 56 | 8 | 0.21% | +25.18% | [-42.56%, +110.79%] | -10.86% | +36.03% | [-23.83%, +119.58%] | 0.859 | 1.000 |
| W120_30_band05_95_nowiden | 10 | 18 | 7 | 0.07% | +13.21% | [-100.00%, +94.85%] | -12.19% | +25.40% | [-68.77%, +108.16%] | 0.930 | 1.000 |
| W120_30_band05_95_nowiden | 15 | 2 | 2 | 0.01% | +116.39% | [+0.00%, +185.71%] | -1.99% | +118.38% | [+0.00%, +204.08%] | 0.798 | 1.000 |
| W180_30_band05_95_nowiden | 1 | 4497 | 12 | 18.04% | -4.90% | [-11.74%, +2.32%] | -8.71% | +3.81% | [-3.39%, +12.51%] | 1.000 | 1.000 |
| W180_30_band05_95_nowiden | 2 | 1238 | 12 | 4.97% | -0.94% | [-15.61%, +14.93%] | -10.08% | +9.14% | [-5.51%, +25.40%] | 1.000 | 1.000 |
| W180_30_band05_95_nowiden | 3 | 467 | 12 | 1.87% | +4.12% | [-18.18%, +27.02%] | -11.87% | +15.99% | [-4.61%, +35.64%] | 0.930 | 1.000 |
| W180_30_band05_95_nowiden | 4 | 231 | 12 | 0.93% | +8.27% | [-24.25%, +40.84%] | -9.91% | +18.18% | [-13.15%, +53.26%] | 0.899 | 1.000 |
| W180_30_band05_95_nowiden | 5 | 115 | 10 | 0.46% | +17.21% | [-17.48%, +62.24%] | -12.07% | +29.28% | [-11.32%, +76.77%] | 0.798 | 1.000 |
| W180_30_band05_95_nowiden | 7 | 51 | 8 | 0.20% | +23.32% | [-28.76%, +79.68%] | -13.52% | +36.85% | [-14.25%, +103.39%] | 0.798 | 1.000 |
| W180_30_band05_95_nowiden | 10 | 16 | 7 | 0.06% | +18.20% | [-87.11%, +89.80%] | -14.76% | +32.96% | [-57.46%, +102.26%] | 0.930 | 1.000 |
| W180_30_band05_95_nowiden | 15 | 2 | 2 | 0.01% | +40.20% | [+0.00%, +47.06%] | -0.15% | +40.35% | [+0.00%, +51.28%] | 0.798 | 1.000 |
| W90_30_band05_95_nowiden | 1 | 3525 | 12 | 12.94% | -4.96% | [-13.97%, +3.64%] | -8.39% | +3.43% | [-5.78%, +12.39%] | 1.000 | 1.000 |
| W90_30_band05_95_nowiden | 2 | 825 | 12 | 3.03% | -1.76% | [-21.48%, +23.40%] | -8.98% | +7.22% | [-12.40%, +30.25%] | 1.000 | 1.000 |
| W90_30_band05_95_nowiden | 3 | 365 | 12 | 1.34% | +5.78% | [-22.37%, +34.87%] | -6.73% | +12.51% | [-13.52%, +40.17%] | 0.930 | 1.000 |
| W90_30_band05_95_nowiden | 4 | 198 | 12 | 0.73% | +9.85% | [-20.53%, +44.26%] | -7.10% | +16.96% | [-14.61%, +46.61%] | 0.853 | 1.000 |
| W90_30_band05_95_nowiden | 5 | 106 | 10 | 0.39% | +12.33% | [-30.45%, +53.45%] | -9.68% | +22.01% | [-20.33%, +62.45%] | 0.880 | 1.000 |
| W90_30_band05_95_nowiden | 7 | 51 | 8 | 0.19% | +25.40% | [-41.75%, +111.06%] | -8.03% | +33.43% | [-27.60%, +124.73%] | 0.853 | 1.000 |
| W90_30_band05_95_nowiden | 10 | 13 | 6 | 0.05% | -1.33% | [-100.00%, +82.79%] | +0.69% | -2.02% | [-76.39%, +57.60%] | 1.000 | 1.000 |
| W90_30_band05_95_nowiden | 15 | 1 | 1 | 0.00% | +47.06% | [n/a, n/a] | +14.38% | +32.68% | [n/a, n/a] | nan | nan |
| W120_60_band05_95_nowiden | 1 | 2741 | 12 | 10.31% | -3.02% | [-12.03%, +7.46%] | -8.12% | +5.10% | [-3.94%, +15.98%] | 1.000 | 1.000 |
| W120_60_band05_95_nowiden | 2 | 493 | 12 | 1.85% | +9.98% | [-11.49%, +33.28%] | -7.23% | +17.21% | [-6.57%, +40.93%] | 0.798 | 1.000 |
| W120_60_band05_95_nowiden | 3 | 171 | 12 | 0.64% | +11.94% | [-27.28%, +53.44%] | -5.80% | +17.75% | [-24.09%, +64.46%] | 0.899 | 1.000 |
| W120_60_band05_95_nowiden | 4 | 83 | 11 | 0.31% | +27.44% | [-30.53%, +91.00%] | -2.98% | +30.42% | [-31.20%, +94.19%] | 0.798 | 1.000 |
| W120_60_band05_95_nowiden | 5 | 48 | 8 | 0.18% | +31.72% | [-39.71%, +123.06%] | -5.59% | +37.31% | [-38.47%, +141.67%] | 0.798 | 1.000 |
| W120_60_band05_95_nowiden | 7 | 24 | 6 | 0.09% | +63.74% | [-52.94%, +199.86%] | -2.63% | +66.37% | [-42.79%, +210.51%] | 0.798 | 1.000 |
| W120_60_band05_95_nowiden | 10 | 9 | 5 | 0.03% | +29.29% | [-100.00%, +136.04%] | +16.87% | +12.42% | [-108.40%, +148.41%] | 0.930 | 1.000 |
| W120_60_band05_95_nowiden | 15 | 2 | 2 | 0.01% | -26.47% | [-100.00%, +47.06%] | +43.43% | -69.90% | [-181.82%, +42.02%] | 1.000 | 1.000 |
| W120_30_band35_80_nowiden | 1 | 1237 | 12 | 20.07% | +1.10% | [-6.93%, +9.13%] | -4.85% | +5.96% | [-2.54%, +14.34%] | 0.930 | 1.000 |
| W120_30_band35_80_nowiden | 2 | 396 | 12 | 6.42% | +2.09% | [-12.85%, +15.50%] | -6.58% | +8.67% | [-6.92%, +21.32%] | 0.930 | 1.000 |
| W120_30_band35_80_nowiden | 3 | 188 | 12 | 3.05% | +5.73% | [-23.75%, +28.00%] | -8.85% | +14.58% | [-10.17%, +36.24%] | 0.899 | 1.000 |
| W120_30_band35_80_nowiden | 4 | 109 | 12 | 1.77% | +5.81% | [-29.50%, +39.87%] | -9.79% | +15.59% | [-18.86%, +43.68%] | 0.930 | 1.000 |
| W120_30_band35_80_nowiden | 5 | 63 | 11 | 1.02% | +9.24% | [-28.27%, +46.06%] | -13.49% | +22.73% | [-8.96%, +60.80%] | 0.883 | 1.000 |
| W120_30_band35_80_nowiden | 7 | 35 | 8 | 0.57% | +5.82% | [-50.21%, +66.39%] | -10.95% | +16.78% | [-25.80%, +68.52%] | 0.954 | 1.000 |
| W120_30_band35_80_nowiden | 10 | 12 | 6 | 0.19% | -13.95% | [-100.00%, +70.17%] | -15.58% | +1.63% | [-78.89%, +83.13%] | 1.000 | 1.000 |
| W120_30_band35_80_nowiden | 15 | 1 | 1 | 0.02% | +47.06% | [n/a, n/a] | +14.38% | +32.68% | [n/a, n/a] | nan | nan |
| W120_30_band10_90_nowiden | 1 | 3413 | 12 | 16.69% | -2.95% | [-11.16%, +5.69%] | -7.88% | +4.94% | [-2.97%, +13.03%] | 1.000 | 1.000 |
| W120_30_band10_90_nowiden | 2 | 916 | 12 | 4.48% | +0.77% | [-17.56%, +21.95%] | -9.36% | +10.13% | [-7.59%, +29.07%] | 1.000 | 1.000 |
| W120_30_band10_90_nowiden | 3 | 385 | 12 | 1.88% | +6.05% | [-17.48%, +34.53%] | -9.71% | +15.76% | [-10.19%, +44.15%] | 0.930 | 1.000 |
| W120_30_band10_90_nowiden | 4 | 201 | 12 | 0.98% | +12.55% | [-20.85%, +44.13%] | -9.65% | +22.20% | [-10.65%, +57.02%] | 0.798 | 1.000 |
| W120_30_band10_90_nowiden | 5 | 111 | 11 | 0.54% | +19.48% | [-24.88%, +65.00%] | -11.06% | +30.53% | [-8.09%, +83.55%] | 0.798 | 1.000 |
| W120_30_band10_90_nowiden | 7 | 55 | 8 | 0.27% | +27.45% | [-41.56%, +105.37%] | -10.98% | +38.44% | [-24.16%, +115.82%] | 0.853 | 1.000 |
| W120_30_band10_90_nowiden | 10 | 18 | 7 | 0.09% | +13.21% | [-100.00%, +89.51%] | -12.19% | +25.40% | [-63.58%, +107.88%] | 0.930 | 1.000 |
| W120_30_band10_90_nowiden | 15 | 2 | 2 | 0.01% | +116.39% | [+0.00%, +185.71%] | -1.99% | +118.38% | [+0.00%, +204.08%] | 0.798 | 1.000 |
| W120_30_band05_95_allowwiden | 1 | 7525 | 12 | 22.94% | -7.98% | [-13.88%, -2.07%] | -9.15% | +1.17% | [-5.05%, +7.38%] | 1.000 | 1.000 |
| W120_30_band05_95_allowwiden | 2 | 2102 | 12 | 6.41% | -3.39% | [-14.49%, +8.36%] | -8.25% | +4.86% | [-6.07%, +17.07%] | 1.000 | 1.000 |
| W120_30_band05_95_allowwiden | 3 | 799 | 12 | 2.44% | -0.30% | [-16.87%, +20.79%] | -7.99% | +7.69% | [-7.86%, +25.27%] | 1.000 | 1.000 |
| W120_30_band05_95_allowwiden | 4 | 377 | 12 | 1.15% | +1.22% | [-22.74%, +31.76%] | -8.34% | +9.56% | [-15.31%, +42.14%] | 1.000 | 1.000 |
| W120_30_band05_95_allowwiden | 5 | 206 | 12 | 0.63% | +5.27% | [-28.64%, +55.65%] | -8.25% | +13.52% | [-18.47%, +65.02%] | 0.951 | 1.000 |
| W120_30_band05_95_allowwiden | 7 | 99 | 10 | 0.30% | +5.66% | [-40.88%, +83.82%] | -4.22% | +9.87% | [-33.63%, +73.93%] | 0.994 | 1.000 |
| W120_30_band05_95_allowwiden | 10 | 37 | 7 | 0.11% | -3.21% | [-72.77%, +74.04%] | -3.88% | +0.66% | [-55.99%, +67.59%] | 1.000 | 1.000 |
| W120_30_band05_95_allowwiden | 15 | 5 | 4 | 0.02% | +43.70% | [-100.00%, +185.71%] | -4.98% | +48.68% | [+0.00%, +178.57%] | 0.861 | 1.000 |
| W120_30_band05_95_allowwiden | 20 | 1 | 1 | 0.00% | -100.00% | [n/a, n/a] | +112.77% | -212.77% | [n/a, n/a] | nan | nan |

Frozen primary cell detail (train / test / all):

| split | n | ET dates | games | trigger rate | ROI | ROI CI95 | Placebo ROI | Real-placebo diff | Diff CI95 | std ROI | pnl/face | match L1 frac |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 100 | 6 | 25 | 0.66% | -0.29% | [-54.83%, +56.55%] | -7.80% | +7.52% | [-50.06%, +60.56%] | 1.297 | -0.0008 | 0.99 |
| test | 211 | 12 | 59 | 0.81% | +11.27% | [-20.85%, +43.78%] | -9.37% | +20.64% | [-10.87%, +53.61%] | 1.170 | +0.0391 | 1.00 |
| all | 311 | 18 | 84 | 0.75% | +7.55% | [-21.42%, +36.09%] | -8.87% | +16.42% | [-14.24%, +44.97%] | 1.211 | +0.0263 | 1.00 |

## 6. Placebos

- Every cell above is compared to the price-matched no-drop placebo (control pool `bid_drop_c <= 0`, spread not widened, buying the opposite side at ask, matched within ET date x bought-side entry ask cent to the triggered ask-cent distribution). Paired two-way cluster bootstrap CIs are reported in the last columns.
- Frozen test cell: real ROI +11.27%, placebo ROI -9.37%, real-minus-placebo +20.64% (95% CI [-10.87%, +53.61%], p=0.0945).

## 7. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)

- Candidate entry features on the opposite-side entry: `entry_spread_c` (bought-side spread), `spread_widen_c` (trigger spread widening), `ask_rise_c` (opposite ask momentum), `drop_speed_c_per_min` (new: trigger bid drop per minute), `lockstep_gap_c` (new: opposite ask rise minus trigger bid drop), `lockstep_ratio` (new: opposite ask rise / trigger drop, microstructure lockstep geometry), `entry_log_volume` (liquidity), `model_edge_pp` (model_p - mid for the bought side), `size_imbalance` (yes bid/ask size imbalance), `entry_mtt` (timing), `rest_days` (team schedule/fatigue), `b2b_flag` (new: back-to-back), `player_form_minus_line` (box trailing-5 form minus line), `starter_share5` (rotation microstructure), `dnp_share5` (new: box DNP share), `minutes_r5` (new: box minutes load), `injury_flag` (injury-status ordinal).
- Direction learned on train (2026-12-03..12-10); signed Spearman OOS on test (2026-12-11..12-27) with ET-date cluster bootstrap; BH/Holm over all feature x target cells plus strategy/placebo cells.

| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |
|---|---|---|---|---|---|---|
| entry_spread_c | roi | -0.108 | -1 | +0.063 | 0.0010 | 15194/26065 |
| entry_spread_c | trigger | -0.028 | -1 | +0.025 | 0.0030 | 15194/26065 |
| spread_widen_c | roi | +0.021 | +1 | +0.006 | 0.0060 | 15194/26065 |
| spread_widen_c | trigger | +0.013 | +1 | +0.005 | 0.2068 | 15194/26065 |
| ask_rise_c | roi | +0.030 | +1 | +0.050 | 0.0010 | 15194/26065 |
| ask_rise_c | trigger | +0.156 | +1 | +0.173 | 0.0010 | 15194/26065 |
| drop_speed_c_per_min | roi | +0.029 | +1 | +0.050 | 0.0010 | 15194/26065 |
| drop_speed_c_per_min | trigger | +0.155 | +1 | +0.171 | 0.0010 | 15194/26065 |
| lockstep_gap_c | roi | +0.007 | +1 | +0.000 | 1.0000 | 15194/26065 |
| lockstep_gap_c | trigger | +0.000 | +1 | +0.000 | 1.0000 | 15194/26065 |
| lockstep_ratio | roi | +0.030 | +1 | +0.050 | 0.0010 | 15194/26065 |
| lockstep_ratio | trigger | +0.135 | +1 | +0.148 | 0.0010 | 15194/26065 |
| entry_log_volume | roi | +0.071 | +1 | +0.076 | 0.0010 | 15194/26065 |
| entry_log_volume | trigger | +0.076 | +1 | +0.082 | 0.0010 | 15194/26065 |
| model_edge_pp | roi | +0.005 | +1 | -0.035 | 0.9890 | 14383/23709 |
| model_edge_pp | trigger | -0.073 | -1 | +0.056 | 0.0010 | 14383/23709 |
| size_imbalance | roi | -0.022 | -1 | +0.002 | 0.4146 | 15194/26065 |
| size_imbalance | trigger | -0.012 | -1 | +0.007 | 0.2238 | 15194/26065 |
| entry_mtt | roi | +0.010 | +1 | +0.003 | 0.1399 | 15194/26065 |
| entry_mtt | trigger | +0.025 | +1 | -0.020 | 0.9770 | 15194/26065 |
| rest_days | roi | -0.009 | -1 | +0.003 | 0.2438 | 6424/13492 |
| rest_days | trigger | +0.066 | +1 | -0.041 | 0.9530 | 6424/13492 |
| player_form_minus_line | roi | +0.051 | +1 | +0.042 | 0.0010 | 6337/15506 |
| player_form_minus_line | trigger | -0.008 | -1 | +0.013 | 0.0260 | 6337/15506 |
| starter_share5 | roi | -0.007 | -1 | +0.008 | 0.0010 | 6371/15506 |
| starter_share5 | trigger | -0.064 | -1 | +0.034 | 0.0040 | 6371/15506 |
| dnp_share5 | roi | +0.009 | +1 | +0.001 | 0.4476 | 6371/15506 |
| dnp_share5 | trigger | -0.010 | -1 | -0.037 | 0.9261 | 6371/15506 |
| minutes_r5 | roi | -0.006 | -1 | +0.010 | 0.0010 | 6371/15506 |
| minutes_r5 | trigger | -0.041 | -1 | +0.044 | 0.0010 | 6371/15506 |
| injury_flag | roi | -0.003 | -1 | +0.003 | 0.2078 | 6553/15687 |
| injury_flag | trigger | -0.005 | -1 | +0.004 | 0.3277 | 6553/15687 |
- Feature cells passing BH q<=0.05: ['entry_spread_c|roi', 'entry_spread_c|trigger', 'ask_rise_c|roi', 'ask_rise_c|trigger', 'drop_speed_c_per_min|roi', 'drop_speed_c_per_min|trigger', 'lockstep_ratio|roi', 'lockstep_ratio|trigger', 'entry_log_volume|roi', 'entry_log_volume|trigger', 'model_edge_pp|trigger', 'player_form_minus_line|roi', 'starter_share5|roi', 'minutes_r5|roi', 'minutes_r5|trigger']; passing Holm q<=0.05: ['none'].

## 8. Brier / log-loss gate

- {"b1_market_close_available": false, "b1_market_close_note": "no separate closing-price vintage exists beyond the latest pregame snapshot; B1_market_close proxy = last valid pregame mid (spread<=0.05), so the two-baseline Brier gate cannot be separately certified", "brier_close_proxy": 0.13799803398687163, "brier_delta_model_minus_close": 0.006597591471724895, "brier_delta_model_minus_mid": 0.006275828213821971, "brier_kalshi_mid": 0.13831979724477456, "brier_model": 0.14459562545859653, "logloss_close_proxy": 0.43918647537638406, "logloss_kalshi_mid": 0.44006795028060147, "logloss_model": 0.4612609295344121, "model_beats_close_brier": false, "model_beats_close_logloss": false, "model_beats_mid_brier": false, "model_beats_mid_logloss": false, "n_legs": 23156, "two_baseline_brier_gate_ok": false}

## 9. Multiple testing + gate

- Registered cells: 264; BH q<=0.05: 16; Holm q<=0.05: 0.
- EDGE gate components: {"bh_q_le_0_05_frozen_roi": false, "brier_two_baseline_gate_ok": false, "holm_q_le_0_05_frozen_roi": false, "oos_beats_price_matched_placebo_ci_low_gt_0": false, "oos_et_dates_ge_15": false, "oos_n_ge_50": true, "oos_roi_pos_ci_low_gt_0": false}
- DEPLOYABLE FIX components: {"calibration_beats_mid_and_close_proxy": false, "frozen_roi_ci_low_gt_minus_5pct": false, "no_edge": true, "two_baseline_brier_gate_ok": false}

## 10. Verdict

**NO EDGE** - confidence high on the Dec-2026 OOS test window. The pre-tip bid-drop opposite-side entry did not clear the EDGE gate on the Dec-2026 OOS test window. At the frozen threshold (W120_30_band05_95_nowiden, x*=4c) OOS test fee-adjusted ROI is +11.27% (95% two-way cluster CI [-20.85%, +43.78%]) vs price-matched no-drop placebo -9.37%, difference +20.64% (CI [-10.87%, +53.61%]); n=211 over 12 ET dates; BH q=0.798, Holm q=1.000; model beats both B1_market_close and Kalshi mid on Brier/log-loss = False. Why it missed: the frozen cell's OOS test ROI is +11.27% with 95% two-way cluster CI [-20.85%, +43.78%] (CI lower bound not > 0); the real-minus-price-matched-no-drop-placebo difference is +20.64% with CI [-10.87%, +53.61%] (not positive with CI lower bound > 0); multiplicity fails (frozen ROI q_BH=0.798, q_Holm=1.000 vs <=0.05); test window has 12 eligible ET dates (<15 required); the two-baseline Brier/log-loss gate cannot be certified (no separate B1_market_close vintage; model beats Kalshi mid on Brier=False, log-loss=False). Next branches: (A) test a continuous multi-snapshot bid-slope / order-flow score (bid drop speed plus spread-tightening and size imbalance) as a ranking/filter on the same T-30 opposite-side entry universe with a longer quote_time_log window (>=15 test ET dates); (B) test pre-tip limit-order entry at the bid (maker) on the opposite side with the empirical maker fill-conditional adverse-selection simulator (`fbq667_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) so fill adverse selection is priced in.

Artifacts: `research/freebuff_runs/fbq926_env_pretip_bid_drop_opposite_side_entry.json`, `research/freebuff_runs/fbq926_env_pretip_bid_drop_opposite_side_entry.md`, script `research/freebuff_runs/fbq926_env_pretip_bid_drop_opposite_side_entry.py` (no _preds.csv retained: verdict is not EDGE/DEPLOYABLE FIX).
