# FBQ-946 — Fractional-Kelly bankroll with a protected reserve and profit-only rollovers: $10 to $1M

Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates; Dec-2026 cutoff `slate_date <= 2026-12-27`; Nov 28-29, 2026 excluded. Primary fee rule: exact per-contract ceil taker fee `ceil(0.07*ask*(1-ask)*100 - 1e-12)/100`; `cost=ask+fee`; `ROI=(hit-cost)/cost`.
Generated: 2026-12-29T17:54:21.436543+00:00 | Preregistration: `research/freebuff_runs/fbq946_preregistration.json`

## Verdict — DEPLOYABLE FIX

- **Verdict: DEPLOYABLE FIX** (`EDGE=False`, `DEPLOYABLE_FIX=True`). Confidence: high against EDGE (negative real-ask OOS ROI, no positive-ROI cell passes BH/Holm, no significant model beat vs Kalshi mid; reserve mechanism conclusions are simulation/bootstrap-based, moderate confidence)
- **Strongest counterargument first:** The market already prices the signal and exact per-contract ceil fees plus the spread exceed any remaining advantage: F3 OOS all-leg real-ask ROI is -4.40% capital-weighted (-8.64% equal-weight; n=48945, 18 ET dates), positive-edge legs have n=0, and the calibrated model does not beat Kalshi mid significantly on Brier/log-loss (brier model 0.1332 vs mid 0.1333, p_date 0.703, p_game 0.463). A protected reserve therefore cannot create positive EV; it can only preserve capital and extend survival while lowering reach probability of $1M.

## 1. Data audit and guardrails

- **F3 real Kalshi panel:** 67,455 settled side-legs; valid (spread<=0.05, ask 0.05..0.99) 60,654 legs / 31,651 tickers / 972 games / 22 ET dates (2026-12-03..2026-12-27); sports {'NBA': 31199, 'NCAAB': 24349, 'NHL': 5106}; mean ask 0.5304, mid 0.5205, hit 0.5208, fee 0.0144, ROI -8.77%.
- **F3 coverage gate:** quote_time_log files=604, rows=3,472,104; results rows=34,399, settled tickers=33,925, matched tickers=31,651; gate_15_dates=True, gate_23k_legs=True -> **PASS=True**.
- **Historical real-vig panel:** `fs_parlay_legs.parquet` `price_source==consensus_main` only: 146,287 rows / 472 dates / 1,284 games; seasons {'2024-25': 50028, '2023-24': 49163, '2025-26': 47096}; markets {'pts': 38282, 'reb': 37876, 'ast': 35988, 'tpm': 34141}; translated_main_fair rows used = 0. Historical consensus asks are real-vig closing book prices (diagnostic, not executable Kalshi asks).
- **Historical folds:** expanding 2023-24 -> 2024-25 and 2023-24..2024-25 -> 2025-26. 2026-27 historical consensus is unavailable; Dec-2026 F3 is the secondary execution check.
- **Guardrails:** exact ceil taker fee; ET slate dates; zero translated_main_fair; no maker-ROI claim; no SQLite opened; no bets/RFQs/API calls/secrets; no tracked report overwritten; no git commit/push.

## 2. Preregistered primary F3 WF result (real asks, Design B folds)

- Design B folds: F1 train 2026-12-03..2026-12-06 -> test 2026-12-07..2026-12-13; F2 train 2026-12-03..2026-12-13 -> test 2026-12-14..2026-12-19; F3 train 2026-12-03..2026-12-19 -> test 2026-12-21..2026-12-27.
- OOS test rows n=48,945, ET dates 18, games 738. Zero game overlap asserted per fold.

| cell | n | dates | games | ask | cost | hit | ROI (cap-wt) | ROI (eq-wt) | ROI date 95% CI | ROI game 95% CI | p_date | p_game | placebo ROI | ROI-placebo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all_legs | 48,945 | 18 | 738 | 0.5311 | 0.5455 | 0.5215 | -4.40% | -8.64% | [-0.0458, -0.0423] | [-0.0448, -0.0432] | 1.354e-11 | 8.907e-30 | -2.65% | -1.76% |
| positive_edge | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |
| top_decile_edge | 4,895 | 17 | 623 | 0.8926 | 0.9026 | 0.8836 | -2.11% | -2.15% | [-0.0287, -0.0116] | [-0.0323, -0.0112] | 2.828e-04 | 1.672e-04 | -1.11% | -1.00% |

- ROI (cap-wt) is `sum(hit-cost)/sum(cost)` matching the frozen evaluator `roi_post_fee`; ROI (eq-wt) is the equal-weight mean of per-leg ROI. The gap reflects low-ask legs having much more negative percentage ROI.

| Design B fold | n | dates | games | ROI (cap-wt) | ROI (eq-wt) |
|---|---|---|---|---|---|
| 1 | 19,565 | 7 | 324 | -4.29% | -7.95% |
| 2 | 11,415 | 5 | 213 | -4.68% | -8.76% |
| 3 | 17,965 | 6 | 201 | -4.34% | -9.31% |

- **Calibration vs Kalshi mid:** Brier model 0.1332 vs mid 0.1333 (delta -1.111e-05, p_date 0.7030, p_game 0.4633); log-loss model 0.4262 vs mid 0.4262 (delta -1.065e-05, p_date 0.8415, p_game 0.5139).
- Beats Kalshi mid on both Brier and log-loss: point estimate **True**, statistically significant (both clusters p<0.05 on both metrics) **False**. B1_market_close: INCONCLUSIVE: historical real-vig consensus_main closes exist only through 2025-26 and Dec-2026 F3 has no full consensus_main baseline for these prop legs; Kalshi mid is the executable comparator here.

## 3. Historical full-season WF (real-vig consensus_main, diagnostic)

| test season | n | dates | games | Brier model | Brier B1 close | d Brier | p_date | p_game | log-loss model | log-loss B1 | d log-loss | p_date | p_game | ROI diagnostic (eq-wt) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | 50,028 | 161 | 435 | 0.2447 | 0.2448 | -6.099e-05 | 0.8164 | 0.3482 | 0.6823 | 0.6825 | -1.479e-04 | 0.6565 | 0.2808 | -10.05% |
| 2025-26 | 47,096 | 159 | 428 | 0.2454 | 0.2454 | -2.764e-05 | 0.9654 | 0.2812 | 0.6838 | 0.6838 | -5.575e-05 | 0.9916 | 0.3001 | -9.95% |

Historical ROI is not an executable claim (consensus closing book prices, not Kalshi asks).

## 4. Feature discovery (strict WF OOS, all included in BH/Holm)

- Local PBP limitation: research/feature_mart/pbp NBA covers 2026-12-20..26 and NHL 2026-03-28..29 only; cannot be fit on any Design B training fold; documented coverage limitation.
- Verified local tables used: box `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet`, schedule `research/runpod_gpu/batch19_build/data/nba_games.parquet,nhl_games.parquet`, prop lines `research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet`.

| feature | source | n | dates | Brier delta vs base cal | p_date | p_game | log-loss delta | p_date | p_game | fold Brier deltas |
|---|---|---|---|---|---|---|---|---|---|---|
| pbox_minutes_ewm3 | F3_designB | 27,397 | 15 | 7.988e-08 | 0.0093 | 2.499e-06 | 2.993e-07 | 0.2074 | 0.1369 | 2.452e-07, 8.336e-09, -4.235e-10 |
| pbox_prod_per_min_prior5 | F3_designB | 27,397 | 15 | 1.243e-07 | 0.0084 | 6.755e-06 | 7.436e-07 | 0.0352 | 0.0141 | 3.744e-07, 2.360e-08, -1.059e-09 |
| pbox_starter_prior5 | F3_designB | 27,397 | 15 | 7.667e-08 | 0.0162 | 9.482e-05 | 4.669e-07 | 0.0567 | 0.0435 | 2.331e-07, 3.038e-09, 3.790e-09 |
| team_rest_days_prior | F3_designB | 31,181 | 16 | 8.738e-08 | 0.0984 | 6.148e-05 | 4.275e-07 | 0.3989 | 0.1211 | 2.583e-07, -5.273e-09, -2.315e-10 |
| team_games_prev7d | F3_designB | 31,181 | 16 | 9.978e-08 | 0.0042 | 3.360e-04 | -1.382e-07 | 0.8160 | 0.8652 | 1.839e-07, -7.294e-08, 1.242e-07 |
| prop_book_count | historical_WF | 97,124 | 320 | 3.119e-12 | 0.9980 | 0.9962 | -9.587e-12 | 0.9928 | 0.9961 | -5.163e-13, 6.981e-12 |
| prop_vig_mean | historical_WF | 97,124 | 320 | 1.557e-11 | 0.9901 | 0.9840 | -2.368e-11 | 0.9774 | 0.9913 | 1.129e-13, 3.198e-11 |
| prop_line_dispersion | historical_WF | 89,222 | 320 | -2.589e-19 | 1.0000 | 1.0000 | -2.682e-19 | 1.0000 | 1.0000 | 0.00000, -2.776e-17 |

- Total feature formal tests: F3 20, historical 12; all included in the global ledger. No candidate is promoted to a betting rule.

## 5. Bankroll architecture simulation from $10 (joint daily losses, exact ceil fee)

- **Policies:** kelly_1_8, kelly_1_4, kelly_unc_shrunk_1_4, fixed_1_ladder, daily_rollover, reserve_sleeve_1_4, reserve_sleeve_rollover, reserve_sleeve_fixed_1_ladder.
- Start $10, goal $1,000,000, horizon 365 daily rounds, 2000 MC paths, up to 5 legs/day. Reserve definition: 50% initial reserve ($5), $5 working; 50% profit above working high-water swept daily; reserve never staked.
- **Regime notes:** measured = ET-date block bootstrap of actual F3 OOS test-date slates (real asks/outcomes, joint daily losses); placebo = same prices, outcomes sampled Bernoulli(ask) (price-matched zero-edge placebo); hypothetical = EXPLICITLY HYPOTHETICAL non-empirical stress cases: outcomes Bernoulli(ask+edge); historical_measured = diagnostic only: OOS consensus_main real-vig asks, not executable Kalshi asks.
- **Joint daily losses (F3 OOS test dates):** 18 dates, k/date 5.0, all-selected-legs-lose date share 0.00%, day ROI mean -9.59%, SD 16.83%, worst -36.40%, best 19.05%.
- **Joint daily losses (historical OOS dates):** 320 dates, k/date 5.0, all-lose date share 0.31%, day ROI mean -6.73%.

### 5.1 Measured real-price drag (F3, ET-date block bootstrap)

| policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med | P($100) | P($1k) | P($10k) | P($100k) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| kelly_1_8 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| kelly_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| kelly_unc_shrunk_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| fixed_1_ladder | 0.0000 | 23.85% | 0.476 | 0.463 | 0.000 | 0.968 | 95.24% | 0.00% | 0.00% | 0.00% | 0.00% |
| daily_rollover | 0.0000 | 100.00% | 0.009 | 0.009 | 0.007 | 0.010 | 99.92% | 0.00% | 0.00% | 0.00% | 0.00% |
| reserve_sleeve_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| reserve_sleeve_rollover | 0.0000 | 0.00% | 5.000 | 5.150 | 5.000 | 5.790 | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| reserve_sleeve_fixed_1_ladder | 0.0000 | 0.00% | 5.573 | 5.606 | 5.000 | 6.429 | 45.65% | 0.00% | 0.00% | 0.00% | 0.00% |

### 5.2 Price-matched zero-edge placebo (outcomes Bernoulli(ask), same prices)

| policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med |
|---|---|---|---|---|---|---|---|
| kelly_1_8 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% |
| kelly_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% |
| kelly_unc_shrunk_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% |
| fixed_1_ladder | 0.0000 | 23.70% | 0.572 | 2.259 | 0.000 | 16.873 | 96.27% |
| daily_rollover | 0.0000 | 96.85% | 0.009 | 0.025 | 0.005 | 0.010 | 99.94% |
| reserve_sleeve_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% |
| reserve_sleeve_rollover | 0.0000 | 0.00% | 5.843 | 7.161 | 5.000 | 13.674 | 50.00% |
| reserve_sleeve_fixed_1_ladder | 0.0000 | 0.00% | 6.468 | 7.549 | 5.000 | 13.240 | 46.89% |

### 5.3 Hypothetical-edge stress cases (EXPLICITLY HYPOTHETICAL, non-empirical)

Outcomes are sampled Bernoulli(ask + edge). These are not market ROI or EDGE claims; they show staking mechanics only.

| regime | policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med | median days to $100 | median days to $1k | median days to $10k |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hyp:0.02 | kelly_1_8 | 0.0000 | 0.00% | 11.860 | 11.960 | 9.365 | 14.973 | 10.65% | NA | NA | NA |
| hyp:0.02 | kelly_1_4 | 0.0000 | 0.00% | 13.770 | 14.293 | 8.568 | 21.975 | 20.61% | NA | NA | NA |
| hyp:0.02 | kelly_unc_shrunk_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | NA | NA | NA |
| hyp:0.02 | fixed_1_ladder | 0.0000 | 7.40% | 27.759 | 26.793 | 0.000 | 65.228 | 70.39% | 315.0 | NA | NA |
| hyp:0.02 | daily_rollover | 0.0000 | 40.65% | 0.072 | 200.179 | 0.006 | 145.931 | 99.91% | 91.0 | 211.0 | 261.0 |
| hyp:0.02 | reserve_sleeve_1_4 | 0.0000 | 0.00% | 11.756 | 11.874 | 9.359 | 14.849 | 10.30% | NA | NA | NA |
| hyp:0.02 | reserve_sleeve_rollover | 0.0000 | 0.00% | 9.486 | 24.241 | 5.010 | 71.376 | 49.96% | 200.0 | 293.0 | NA |
| hyp:0.02 | reserve_sleeve_fixed_1_ladder | 0.0000 | 0.00% | 8.431 | 16.871 | 5.337 | 56.895 | 45.92% | 315.0 | NA | NA |
| hyp:0.05 | kelly_1_8 | 0.0000 | 0.00% | 131.751 | 150.183 | 56.124 | 308.832 | 20.16% | 297.0 | NA | NA |
| hyp:0.05 | kelly_1_4 | 0.0000 | 0.00% | 1305.330 | 2187.544 | 229.874 | 7301.719 | 37.96% | 166.0 | 305.0 | 353.0 |
| hyp:0.05 | kelly_unc_shrunk_1_4 | 0.0000 | 0.00% | 50.762 | 53.294 | 30.059 | 85.625 | 12.83% | 354.5 | NA | NA |
| hyp:0.05 | fixed_1_ladder | 0.0000 | 0.10% | 97.233 | 96.944 | 64.924 | 129.387 | 27.50% | 318.0 | NA | NA |
| hyp:0.05 | daily_rollover | 0.3970 | 1.05% | 2.000e+05 | 4.599e+05 | 236.607 | 1.000e+06 | 89.54% | 67.0 | 144.0 | 214.0 |
| hyp:0.05 | reserve_sleeve_1_4 | 0.0000 | 0.00% | 118.321 | 135.190 | 49.547 | 283.253 | 18.98% | 303.0 | NA | NA |
| hyp:0.05 | reserve_sleeve_rollover | 5.000e-04 | 0.00% | 2008.664 | 1.350e+04 | 80.542 | 5.712e+04 | 45.12% | 137.0 | 255.0 | 311.0 |
| hyp:0.05 | reserve_sleeve_fixed_1_ladder | 0.0000 | 0.00% | 93.684 | 82.055 | 5.854 | 129.049 | 27.50% | 316.0 | NA | NA |
| hyp:0.10 | kelly_1_8 | 0.9375 | 0.00% | 1.000e+06 | 9.790e+05 | 8.686e+05 | 1.000e+06 | 20.44% | 65.0 | 130.0 | 195.0 |
| hyp:0.10 | kelly_1_4 | 1.0000 | 0.00% | 1.000e+06 | 1.000e+06 | 1.000e+06 | 1.000e+06 | 36.83% | 33.0 | 68.0 | 102.0 |
| hyp:0.10 | kelly_unc_shrunk_1_4 | 0.1740 | 0.00% | 4.931e+05 | 5.443e+05 | 1.369e+05 | 1.000e+06 | 17.21% | 77.5 | 156.0 | 233.0 |
| hyp:0.10 | fixed_1_ladder | 0.0000 | 0.00% | 206.589 | 207.138 | 179.370 | 235.672 | 10.34% | 167.0 | NA | NA |
| hyp:0.10 | daily_rollover | 1.0000 | 0.00% | 1.000e+06 | 1.000e+06 | 1.000e+06 | 1.000e+06 | 50.03% | 25.0 | 51.0 | 76.0 |
| hyp:0.10 | reserve_sleeve_1_4 | 0.8865 | 0.00% | 1.000e+06 | 9.596e+05 | 6.351e+05 | 1.000e+06 | 19.47% | 66.0 | 132.0 | 199.0 |
| hyp:0.10 | reserve_sleeve_rollover | 0.9990 | 0.00% | 1.000e+06 | 9.994e+05 | 1.000e+06 | 1.000e+06 | 27.75% | 48.0 | 97.0 | 146.0 |
| hyp:0.10 | reserve_sleeve_fixed_1_ladder | 0.0000 | 0.00% | 206.375 | 206.081 | 178.320 | 235.672 | 10.34% | 167.0 | NA | NA |

### 5.4 Historical measured-drag simulation (diagnostic consensus_main asks, not executable)

| policy | P($1M) | P(ruin) | median $ | mean $ | p05 | p95 | maxDD med | P($100) | P($1k) |
|---|---|---|---|---|---|---|---|---|---|
| kelly_1_8 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% |
| kelly_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% |
| kelly_unc_shrunk_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% |
| fixed_1_ladder | 0.0000 | 38.85% | 0.257 | 0.339 | 0.000 | 0.934 | 97.95% | 0.00% | 0.00% |
| daily_rollover | 0.0000 | 100.00% | 0.007 | 0.006 | 0.000 | 0.010 | 99.95% | 0.25% | 0.00% |
| reserve_sleeve_1_4 | 0.0000 | 0.00% | 10.000 | 10.000 | 10.000 | 10.000 | 0.00% | 0.00% | 0.00% |
| reserve_sleeve_rollover | 0.0000 | 0.00% | 5.368 | 5.979 | 5.000 | 8.948 | 50.00% | 0.00% | 0.00% |
| reserve_sleeve_fixed_1_ladder | 0.0000 | 0.00% | 5.955 | 6.402 | 5.000 | 9.476 | 48.14% | 0.00% | 0.00% |

### 5.5 Chronological empirical replay (no bootstrap)

| regime | policy | median $ | P(ruin) | P($1M) | maxDD med |
|---|---|---|---|---|---|
| f3 | kelly_1_8 | 10.000 | 0.00% | 0.0000 | 0.00% |
| f3 | kelly_1_4 | 10.000 | 0.00% | 0.0000 | 0.00% |
| f3 | kelly_unc_shrunk_1_4 | 10.000 | 0.00% | 0.0000 | 0.00% |
| f3 | fixed_1_ladder | 1.372 | 0.00% | 0.0000 | 86.28% |
| f3 | daily_rollover | 1.204 | 0.00% | 0.0000 | 87.96% |
| f3 | reserve_sleeve_1_4 | 10.000 | 0.00% | 0.0000 | 0.00% |
| f3 | reserve_sleeve_rollover | 5.602 | 0.00% | 0.0000 | 43.98% |
| f3 | reserve_sleeve_fixed_1_ladder | 5.323 | 0.00% | 0.0000 | 46.77% |
| historical | kelly_1_8 | 10.000 | 0.00% | 0.0000 | 0.00% |
| historical | kelly_1_4 | 10.000 | 0.00% | 0.0000 | 0.00% |
| historical | kelly_unc_shrunk_1_4 | 10.000 | 0.00% | 0.0000 | 0.00% |
| historical | fixed_1_ladder | 0.000 | 100.00% | 0.0000 | 100.00% |
| historical | daily_rollover | 0.008 | 100.00% | 0.0000 | 99.92% |
| historical | reserve_sleeve_1_4 | 10.000 | 0.00% | 0.0000 | 0.00% |
| historical | reserve_sleeve_rollover | 5.000 | 0.00% | 0.0000 | 50.00% |
| historical | reserve_sleeve_fixed_1_ladder | 5.589 | 0.00% | 0.0000 | 45.55% |

### 5.6 Reserve vs all-in paired comparisons (common random numbers)

| regime | comparison | median diff $ | median diff 95% CI | survival diff | survival diff 95% CI | P($1M) diff |
|---|---|---|---|---|---|---|
| f3_measured | reserve_sleeve_1_4_vs_kelly_1_4 | 0.000 | [0.000, 0.000] | 0.00% | [0.000, 0.000] | 0.00% |
| f3_measured | reserve_sleeve_rollover_vs_daily_rollover | 4.991 | [4.991, 4.991] | 100.00% | [1.000, 1.000] | 0.00% |
| f3_measured | reserve_sleeve_fixed_1_ladder_vs_fixed_1_ladder | 5.097 | [5.046, 5.198] | 23.85% | [0.220, 0.256] | 0.00% |
| f3_placebo | reserve_sleeve_1_4_vs_kelly_1_4 | 0.000 | [0.000, 0.000] | 0.00% | [0.000, 0.000] | 0.00% |
| f3_placebo | reserve_sleeve_rollover_vs_daily_rollover | 5.834 | [5.785, 5.989] | 96.85% | [0.961, 0.976] | 0.00% |
| f3_placebo | reserve_sleeve_fixed_1_ladder_vs_fixed_1_ladder | 5.895 | [5.820, 6.009] | 23.70% | [0.221, 0.257] | 0.00% |
| f3_hyp:0.02 | reserve_sleeve_1_4_vs_kelly_1_4 | -2.014 | [-2.117, -1.850] | 0.00% | [0.000, 0.000] | 0.00% |
| f3_hyp:0.02 | reserve_sleeve_rollover_vs_daily_rollover | 9.414 | [9.113, 9.856] | 40.65% | [0.382, 0.428] | 0.00% |
| f3_hyp:0.02 | reserve_sleeve_fixed_1_ladder_vs_fixed_1_ladder | -19.328 | [-20.691, -17.909] | 7.40% | [0.063, 0.085] | 0.00% |
| f3_hyp:0.05 | reserve_sleeve_1_4_vs_kelly_1_4 | -1187.009 | [-1261.858, -1099.111] | 0.00% | [0.000, 0.000] | 0.00% |
| f3_hyp:0.05 | reserve_sleeve_rollover_vs_daily_rollover | -1.980e+05 | [-2.649e+05, -1.615e+05] | 1.05% | [0.006, 0.016] | -39.65% |
| f3_hyp:0.05 | reserve_sleeve_fixed_1_ladder_vs_fixed_1_ladder | -3.549 | [-4.355, -2.673] | 0.10% | [0.000, 0.002] | 0.00% |
| f3_hyp:0.10 | reserve_sleeve_1_4_vs_kelly_1_4 | 0.000 | [0.000, 0.000] | 0.00% | [0.000, 0.000] | -11.35% |
| f3_hyp:0.10 | reserve_sleeve_rollover_vs_daily_rollover | 0.000 | [0.000, 0.000] | 0.00% | [0.000, 0.000] | -0.10% |
| f3_hyp:0.10 | reserve_sleeve_fixed_1_ladder_vs_fixed_1_ladder | -0.214 | [-0.336, -0.006] | 0.00% | [0.000, 0.000] | 0.00% |
| historical_measured | reserve_sleeve_1_4_vs_kelly_1_4 | 0.000 | [0.000, 0.000] | 0.00% | [0.000, 0.000] | 0.00% |
| historical_measured | reserve_sleeve_rollover_vs_daily_rollover | 5.360 | [5.321, 5.397] | 100.00% | [1.000, 1.000] | 0.00% |
| historical_measured | reserve_sleeve_fixed_1_ladder_vs_fixed_1_ladder | 5.698 | [5.629, 5.756] | 38.85% | [0.369, 0.409] | 0.00% |

- Deployable-fix reserve gate (reserve_sleeve_rollover vs daily_rollover in F3 measured AND historical measured): f3_measured pass=True; historical_measured pass=True -> **True**.

## 6. Multiple testing + gates

- Ledger: 52 tests (52 with finite p). Global BH q<=0.05 passes: 17; global Holm <=0.05 passes: 12; min BH q=8.989e-168, min Holm p=8.989e-168.
- Gates: n>=50 & >=15 ET dates = True; OOS ROI>0 with both cluster CI lower>0 = False; multiplicity pass = False; model beats Kalshi mid point = True; model beats Kalshi mid significant = False; historical beats B1 both folds point = True significant = False; fold ROI direction positive = False; Brier gate = False; F3 coverage gate = True; reserve process replicated = True.
- **EDGE=False, DEPLOYABLE_FIX=True -> DEPLOYABLE FIX.**
- **Why it missed EDGE:** Fee-adjusted OOS ROI at real F3 asks is negative for all primary cells (all-legs ROI -4.40% capital-weighted / -8.64% equal-weight, top-decile edge ROI -2.11%, positive-edge n=0); ROI clustered CI lower bounds are <=0, every fold ROI is negative (fold_direction_positive=False), and no positive-ROI cell passes global BH/Holm (the BH/Holm-passing cells are significantly negative; min BH q=0.000, min Holm p=0.000). The calibrated model only trivially beats Kalshi mid on point estimates (beats_mid_point=True, significant=False); historical B1 close deltas are also small and not significant across folds (consistent point=True, significant=False). Feature candidates do not improve calibration significantly in the beneficial direction (the passing game-cluster cells are tiny harmful Brier deltas for the F3 box features). Reserve sleeves improve survival/median in negative-EV measured drag only by withholding capital, not by creating edge.

## 7. Next branches

1. Test a real positive-EV signal first (fee-adjusted OOS ROI > 0 with clustered CIs and BH/Holm) before testing bankroll architecture; no staking rule can turn the measured negative F3 drag (-4.4% capital-weighted, -8.6% equal-weight) into positive reach probability.
2. Run a forward paper-trade of reserve-sleeve vs all-in daily rollover over >=15 new settled ET dates with real Kalshi asks and realized joint daily losses to verify the survival/median tradeoff outside bootstrap simulation.

## 8. Artifacts and hygiene

- Report: `/workspace/master-betting/research/freebuff_runs/fbq946_strat_fractional_kelly_reserve_rollover_10_to_1m.md`; metrics: `/workspace/master-betting/research/freebuff_runs/fbq946_strat_fractional_kelly_reserve_rollover_10_to_1m.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq946_strat_fractional_kelly_reserve_rollover_10_to_1m.py`; preregistration: `research/freebuff_runs/fbq946_preregistration.json`.
- OOS predictions kept: **True** (`/workspace/master-betting/research/freebuff_runs/fbq946_strat_fractional_kelly_reserve_rollover_10_to_1m_preds.csv`).
- Frozen evaluator ran=True rc=0 blind_rc=0 temp_deleted=True; metrics: {'n': 48945, 'hit_rate': 0.5214832975789151, 'brier': 0.13324131957251475, 'log_loss': 0.42618325308093724, 'brier_model': 0.13324131957251475, 'brier_market': 0.13337347226478702, 'brier_skill_vs_market': 0.0009908469055218694, 'ece_10bin': 0.0061942579124899776, 'roi_pre_fee': -0.018038786006013958, 'roi_post_fee': -0.04401450982521916, 'p_value_roi_post_fee_le0': 1.0}.
- Disk hygiene: temporary frozen-eval predictions/claims and work dir deleted; no shared input parquet deleted; no existing git-tracked study report overwritten (MASTER_FINDINGS appended only); no git commit/push.

