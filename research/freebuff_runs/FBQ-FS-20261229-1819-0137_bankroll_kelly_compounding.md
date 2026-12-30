# FBQ-FS-20261229-1819-0137 — bankroll_kelly_compounding walk-forward refill (ALL sports)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**
**Generated:** 2026-12-29  |  **Cutoff:** all data slate_date <= 2026-12-26  |  **Bootstrap B:** 400 (date cluster)  |  **Variants:** 10 (baselines + calibration + 7 new strategy groups)

Scope: hypothesis family `bankroll_kelly_compounding` (ALL sports; intake untested audit rows: 15; best variant so far: None; prior study FBQ-FS-20261229-1702-0113 left no certified edge). This refill predeclares NEW walk-forward variants not tested in the prior study: high-water-mark profit skim lockbox (N1), losing-streak cooldown circuit breaker (N2), same-game outcome-correlation adjusted fractional Kelly (N3), absorbing drawdown stop-loss floor (N4), online EWMA volatility-targeted Kelly (N5), near-miss rungs / inverse side / line-inversion monotonicity fade with role-split Kelly (N6), and $1-integer contract dust rounding (N7), plus baselines B0/B1 and OOS ask-band calibration (CAL). Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, `picks.py` untouched), no SQLite/DB opened, no credential reads, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line

- **Zero certified edges.** 881 ledger rows (764 formal strategy cells + 33 calibration/diagnostic cells) across 10 variants; **79 formal cells pass BH q <= 0.05** and **0 pass Holm**. 158 formal strategy cells had a positive point statistic; best positive cell: N6_near_miss_inverse ALL F2 ALL01-99 stat=0.0528 (n=10743, p=0.005, q=0.048).
- **Real-ask taker environment is negative-EV.** Flat-$1 post-fee all-leg ROI (B0): F1 -9.88% (n=108366); F2 -9.82% (n=109252); F3 -8.66% (n=57416). Every Kelly/fixed/bold policy sizes or abstains against this negative post-fee drift.
- **Fixed-2% baseline (B1, B0=$1000):** mean daily log wealth F1 -0.00996; F2 -0.01132; F3 -0.00507.
- **N1 profit-skim lockbox:** total log wealth F1 fixed2_skim10 -0.00996; F1 fixed2_skim25 -0.00996; F1 fixed2_skim50 -0.00996; F2 fixed2_skim10 -0.01132; F2 fixed2_skim25 -0.01132; F2 fixed2_skim50 -0.01132; F3 fixed2_skim10 -0.00506; F3 fixed2_skim25 -0.00504; F3 fixed2_skim50 -0.00504; paired skim-minus-base F1 skim10_minus_base 0.00000 (p=1.000, q=1.000); F1 skim25_minus_base 0.00000 (p=1.000, q=1.000); F1 skim50_minus_base 0.00000 (p=1.000, q=1.000); F2 skim10_minus_base 0.00000 (p=1.000, q=1.000); F2 skim25_minus_base 0.00000 (p=1.000, q=1.000); F2 skim50_minus_base 0.00000 (p=1.000, q=1.000); F3 skim10_minus_base 0.00000 (p=0.913, q=1.000); F3 skim25_minus_base 0.00003 (p=0.623, q=1.000); F3 skim50_minus_base 0.00002 (p=0.918, q=1.000). A lockbox converts bettable capital to cash; any improvement is cash avoidance, not edge.
- **N2 losing-streak cooldown:** ALL-sport mean daily log F1 streak2_skip1 -0.00754; F1 streak3_skip1 -0.00816; F1 streak2_skip2 -0.00521; F1 streak3_scale05 -0.00901; F2 streak2_skip1 -0.00804; F2 streak3_skip1 -0.00950; F2 streak2_skip2 -0.00579; F2 streak3_scale05 -0.00997; F3 streak2_skip1 -0.00368; F3 streak3_skip1 -0.00426; F3 streak2_skip2 -0.00362; F3 streak3_scale05 -0.00469; cooldown-minus-base diffs F1 streak2_skip1_minus_base 0.00242 (p=0.005); F1 streak3_skip1_minus_base 0.00180 (p=0.010); F1 streak2_skip2_minus_base 0.00475 (p=0.005); F1 streak3_scale05_minus_base 0.00095 (p=0.065); F2 streak2_skip1_minus_base 0.00328 (p=0.005); F2 streak3_skip1_minus_base 0.00182 (p=0.005); F2 streak2_skip2_minus_base 0.00553 (p=0.005); F2 streak3_scale05_minus_base 0.00135 (p=0.015); F3 streak2_skip1_minus_base 0.00139 (p=0.085); F3 streak3_skip1_minus_base 0.00080 (p=0.195); F3 streak2_skip2_minus_base 0.00145 (p=0.175); F3 streak3_scale05_minus_base 0.00038 (p=0.414); no cell certified.
- **N3 same-game covariance Kelly:** train-fold within-game ICC rho F1 ALL=0.035, F2 ALL=0.103, F3 ALL=0.091; covariance-minus-independent daily log diff F1 cov1.0_minus_ind -0.00010 (p=0.838); F1 cov2.0_minus_ind -0.00012 (p=0.673); F2 cov1.0_minus_ind 0.00014 (p=0.608); F2 cov2.0_minus_ind 0.00013 (p=0.713); F3 cov1.0_minus_ind -0.00417 (p=0.005); F3 cov2.0_minus_ind -0.00306 (p=0.145); no cell certified.
- **N4 absorbing stop-loss floor:** stop-minus-base daily log diff F1 stopdd30_minus_base 0.00814 (p=0.005); F1 stopdd50_minus_base 0.00642 (p=0.005); F1 stopdd70_minus_base 0.00377 (p=0.005); F2 stopdd30_minus_base 0.00948 (p=0.005); F2 stopdd50_minus_base 0.00775 (p=0.005); F2 stopdd70_minus_base 0.00513 (p=0.005); F3 stopdd30_minus_base 0.00000 (p=1.000); F3 stopdd50_minus_base 0.00000 (p=1.000); F3 stopdd70_minus_base 0.00000 (p=1.000); stopping only avoids future negative-EV flow when tripped and is not a positive edge.
- **N5 volatility-targeted Kelly:** vol-target-minus-constant daily log diff F1 voltgt100_minus_const -0.00020 (p=0.778); F1 voltgt150_minus_const -0.01413 (p=0.005); F1 voltgt200_minus_const -0.01482 (p=0.005); F2 voltgt100_minus_const 0.00003 (p=0.713); F2 voltgt150_minus_const -0.00103 (p=0.055); F2 voltgt200_minus_const -0.00111 (p=0.045); F3 voltgt100_minus_const 0.00035 (p=0.623); F3 voltgt150_minus_const -0.00020 (p=0.683); F3 voltgt200_minus_const -0.00054 (p=0.439); no cell certified.
- **N6 near-miss rungs and inverse side:** OOS real-ask post-fee flat-$1 ROI by role (main/near-miss) and side (yes/no): F1 yes nm=False -12.13% (n=5759); F1 yes nm=True -10.71% (n=6895); F1 no nm=False -7.14% (n=5759); F1 no nm=True -8.99% (n=6895); F2 yes nm=False -16.17% (n=4821); F2 yes nm=True -13.67% (n=5922); F2 no nm=False -4.12% (n=4821); F2 no nm=True -5.85% (n=5922); F3 yes nm=False -8.78% (n=7034); F3 yes nm=True -10.36% (n=10581); F3 no nm=False -5.80% (n=7034); F3 no nm=True -6.41% (n=10581). Line-inversion monotonicity rates F1: n=6895, inv>0=0.2042, inv>2c=0.0458; F2: n=5922, inv>0=0.2139, inv>2c=0.0301; F3: n=10581, inv>0=0.0001, inv>2c=0.0000; F3test: n=6742, inv>0=0.0000, inv>2c=0.0000. Near-minus-main calibrated-Kelly daily log diff F1 0.00003 (p=0.873); F2 -0.00005 (p=0.968); F3 0.00376 (p=0.753); no cell certified.
- **N7 $1-integer dust rounding:** min-one-minus-no-min-one daily log diff F1 fixed2_min1_minus_nomin1_B010 -0.01177 (p=0.005); F1 fixed2_min1_minus_nomin1_B025 -0.01613 (p=0.015); F1 fixed2_min1_minus_nomin1_B0100 -0.01308 (p=0.005); F1 kelly_min1_minus_nomin1_B025 -0.01475 (p=0.045); F1 kelly_min1_minus_nomin1_B0100 -0.01392 (p=0.015); F1 kelly_min1_minus_nomin1_B01000 -0.00272 (p=0.219); F2 fixed2_min1_minus_nomin1_B010 -0.01243 (p=0.005); F2 fixed2_min1_minus_nomin1_B025 -0.01705 (p=0.005); F2 fixed2_min1_minus_nomin1_B0100 -0.01083 (p=0.010); F2 kelly_min1_minus_nomin1_B025 -0.00584 (p=0.185); F2 kelly_min1_minus_nomin1_B0100 -0.00091 (p=0.289); F2 kelly_min1_minus_nomin1_B01000 -0.00002 (p=0.449); F3 fixed2_min1_minus_nomin1_B010 -0.02028 (p=0.145); F3 fixed2_min1_minus_nomin1_B025 -0.00724 (p=0.344); F3 fixed2_min1_minus_nomin1_B0100 0.00025 (p=0.988); F3 kelly_min1_minus_nomin1_B025 -0.00990 (p=0.519); F3 kelly_min1_minus_nomin1_B0100 -0.01428 (p=0.075); F3 kelly_min1_minus_nomin1_B01000 -0.00863 (p=0.005); no cell certified.

## 2. Pre-registered design, data coverage and guardrails

- Splits: T0 train 2023-24 (fit only), F1 test 2024-25, F2 test 2025-26, F3 Dec-2026 real-Kalshi holdout. Static rules have no fitted parameters; fitted variants use strictly prior seasons, and F3 fitted variants fit on F3fit dates <= 2026-12-11 (9 ET dates) and test on F3test dates >= 2026-12-12 (12 ET dates). F3 full-panel static diagnostics use all 21 ET dates.
- **CoS-064 synthetic-ask ban:** historical sources are real-vig `book_contract` / `book_game_contract` / `gh029_nba`; `translated_main_fair` zero-vig rows are never read. `fair_eq_ask_rate = 0.0` (yes) / `0.0` (no). F3 uses real Kalshi yes/no asks from `quote_time_log`-derived legs.
- **ET slate dates + full F3 coverage:** F3 dates are America/New_York game dates converted from UTC in staging; independent streaming audit of `quote_time_log` + `results.jsonl` gives gate `f3_global_gate_15dates_23klegs = true`.
- **No maker claim:** all ROI/EDGE metrics are taker-only with exact cent-rounded Kalshi fee `ceil(0.07*p*(1-p)*100)/100`; no maker/synthetic fill claim, so no `maker_fill_simulator` claim is made.
- **Compute offload (CoS-108):** full variant sweep ran on Agent37 Tier 2 via `agent37_runner.py run-batch` (memory 8 GB); local box only staged lightweight inputs and finalized logs/report.
- **No DB / no bets / no live edits; new files only under research/freebuff_runs/.**

### Data coverage

| split | side rows | date range |
|---|---|---|
| T0 | 77530 | 2023-09-07..2024-04-18 |
| F1 | 108366 | 2024-09-05..2025-04-17 |
| F2 | 109252 | 2025-09-04..2026-04-16 |
| F3fit | 22518 | 2026-12-03..2026-12-11 |
| F3test | 34898 | 2026-12-12..2026-12-26 |

- Unified legs: 176,282; F3 panel: 28,708 legs, 21 ET dates, 946 games; F3 by sport {'NBA': 14484, 'NCAAB': 11828, 'NHL': 2396}; model_p coverage on F3 legs 0.9053.
- Coverage audit: 35005 settled results; f3_global={'n_snapshots': 621, 'matched_pregame_leg_rows': 1019232, 'n_et_dates': 21, 'date_min': '2026-12-03', 'date_max': '2026-12-26', 'f3_global_gate_15dates_23klegs': True}.

## 3. Calibration (real asks; OOS hit vs ask, Brier, post-fee ROI)

| split | side | ask band | n | dates | mean ask | hit | hit-ask pp | Brier ask | ROI post-fee |
|---|---|---|---|---|---|---|---|---|---|
| F1 | yes | 001-20 | 26 | 16 | 0.1492 | 0.0385 | -11.08 | 0.0479 | -80.12% |
| F1 | yes | 20-35 | 1317 | 128 | 0.2882 | 0.2764 | -1.19 | 0.2010 | -8.09% |
| F1 | yes | 35-65 | 48102 | 198 | 0.5253 | 0.4861 | -3.92 | 0.2489 | -11.04% |
| F1 | yes | 65-80 | 2851 | 196 | 0.7098 | 0.6871 | -2.26 | 0.2130 | -5.67% |
| F1 | yes | 80-99 | 1887 | 155 | 0.8850 | 0.8659 | -1.91 | 0.1130 | -3.48% |
| F1 | no | 001-20 | 875 | 123 | 0.1481 | 0.0811 | -6.70 | 0.0781 | -50.51% |
| F1 | no | 20-35 | 2310 | 169 | 0.2819 | 0.2320 | -4.99 | 0.1774 | -23.33% |
| F1 | no | 35-65 | 47898 | 198 | 0.5259 | 0.5030 | -2.29 | 0.2480 | -8.02% |
| F1 | no | 65-80 | 2493 | 189 | 0.7019 | 0.6863 | -1.56 | 0.2137 | -4.75% |
| F1 | no | 80-99 | 607 | 85 | 0.8216 | 0.7183 | -10.33 | 0.2109 | -14.37% |
| F2 | yes | 001-20 | 7 | 7 | 0.1457 | 0.1429 | -0.29 | 0.1361 | +30.70% |
| F2 | yes | 20-35 | 206 | 103 | 0.3216 | 0.3010 | -2.06 | 0.2086 | -11.77% |
| F2 | yes | 35-65 | 50297 | 196 | 0.5257 | 0.4779 | -4.78 | 0.2493 | -12.65% |
| F2 | yes | 65-80 | 2468 | 189 | 0.7072 | 0.6633 | -4.39 | 0.2224 | -8.70% |
| F2 | yes | 80-99 | 1648 | 141 | 0.8912 | 0.8750 | -1.62 | 0.1062 | -3.12% |
| F2 | no | 001-20 | 972 | 131 | 0.1453 | 0.0854 | -5.99 | 0.0804 | -47.45% |
| F2 | no | 20-35 | 1713 | 144 | 0.2797 | 0.2370 | -4.27 | 0.1806 | -20.31% |
| F2 | no | 35-65 | 50006 | 196 | 0.5271 | 0.5132 | -1.39 | 0.2477 | -6.32% |
| F2 | no | 65-80 | 1920 | 188 | 0.6826 | 0.6682 | -1.43 | 0.2207 | -4.89% |
| F2 | no | 80-99 | 15 | 15 | 0.8633 | 0.8667 | 0.34 | 0.1269 | -0.23% |
| F3 | yes | 001-20 | 12597 | 21 | 0.1155 | 0.1034 | -1.21 | 0.0909 | -17.14% |
| F3 | yes | 20-35 | 5044 | 21 | 0.2687 | 0.2468 | -2.18 | 0.1847 | -13.16% |
| F3 | yes | 35-65 | 1996 | 21 | 0.4873 | 0.4860 | -0.13 | 0.2387 | -4.52% |
| F3 | yes | 65-80 | 3334 | 21 | 0.7419 | 0.7448 | 0.29 | 0.1887 | -1.83% |
| F3 | yes | 80-99 | 5737 | 21 | 0.8906 | 0.8792 | -1.14 | 0.1039 | -2.54% |
| F3 | no | 001-20 | 5427 | 21 | 0.1256 | 0.1163 | -0.93 | 0.1007 | -15.26% |
| F3 | no | 20-35 | 3584 | 21 | 0.2693 | 0.2497 | -1.96 | 0.1863 | -12.38% |
| F3 | no | 35-65 | 1984 | 21 | 0.5175 | 0.5035 | -1.40 | 0.2384 | -6.85% |
| F3 | no | 65-80 | 4687 | 21 | 0.7420 | 0.7480 | 0.61 | 0.1865 | -1.46% |
| F3 | no | 80-99 | 13026 | 21 | 0.9025 | 0.8930 | -0.95 | 0.0933 | -2.24% |

F3 live model_p calibration (real asks, exact fee):

| split | n | dates | mean ask | hit | hit-model pp | Brier ask | Brier model_p | ECE model_p |
|---|---|---|---|---|---|---|---|---|
| F3fit | 21294 | 9 | 0.5096 | 0.5000 | 0.00 | 0.1293 | 0.1347 | 0.0125 |
| F3test | 30684 | 11 | 0.5098 | 0.5000 | 0.00 | 0.1329 | 0.1384 | 0.0156 |
| F3 | 51978 | 20 | 0.5097 | 0.5000 | 0.00 | 0.1314 | 0.1369 | 0.0126 |

Near-miss vs main role calibration (real asks, exact fee, flat-$1):

| split | role | side | n | dates | mean ask | hit | hit-ask pp | Brier ask | ROI post-fee |
|---|---|---|---|---|---|---|---|---|---|
| F1 | main | yes | 5759 | 186 | 0.5101 | 0.4669 | -4.32 | 0.2488 | -12.13% |
| F1 | main | no | 5759 | 186 | 0.5531 | 0.5331 | -2.00 | 0.2472 | -7.14% |
| F1 | near_miss | yes | 6895 | 186 | 0.5303 | 0.4915 | -3.88 | 0.2397 | -10.71% |
| F1 | near_miss | no | 6895 | 186 | 0.5382 | 0.5085 | -2.98 | 0.2392 | -8.99% |
| F2 | main | yes | 4821 | 182 | 0.5024 | 0.4400 | -6.24 | 0.2473 | -16.17% |
| F2 | main | no | 4821 | 182 | 0.5626 | 0.5600 | -0.26 | 0.2434 | -4.12% |
| F2 | near_miss | yes | 5922 | 182 | 0.5491 | 0.4927 | -5.63 | 0.2501 | -13.67% |
| F2 | near_miss | no | 5922 | 182 | 0.5179 | 0.5073 | -1.06 | 0.2470 | -5.85% |
| F3 | main | yes | 7034 | 21 | 0.4253 | 0.4144 | -1.08 | 0.1889 | -8.78% |
| F3 | main | no | 7034 | 21 | 0.5921 | 0.5856 | -0.66 | 0.1888 | -5.80% |
| F3 | near_miss | yes | 10581 | 21 | 0.4095 | 0.3998 | -0.97 | 0.1270 | -10.36% |
| F3 | near_miss | no | 10581 | 21 | 0.6099 | 0.6002 | -0.97 | 0.1269 | -6.41% |

## 4. Variant summary (all tested variants counted)

| variant | cells | formal | q<=.05 | certified | best sport | best period | best type | best band | best stat | p |
|---|---|---|---|---|---|---|---|---|---|---|
| B0_all_legs_flat1 | 14 | 14 | 0 | False | NBA | F3 | TAKER_ROI | ALL01-99 | -0.0797 | 1.000 |
| B1_fixed2_bankroll | 14 | 14 | 0 | False | NFL | F1 | BANKROLL_LOGW | fixed2 | -0.0021 | 1.000 |
| CAL_oos_ask_band | 33 | 0 | 0 | False | ALL | F2 | CALIBRATION | 001-20 | 0.3070 | 0.382 |
| N1_profit_skim_lockbox | 84 | 84 | 2 | False | ALL | F3 | PROFIT_SKIM_DIFF | skim25_minus_base | 0.0000 | 0.623 |
| N2_losing_streak_cooldown | 112 | 112 | 23 | False | ALL | F2 | STREAK_DIFF | streak2_skip2_minus_base | 0.0055 | 0.005 |
| N3_covariance_kelly | 85 | 70 | 3 | False | NFL | F2 | BANKROLL_LOGW | ind_kelly | 0.0011 | 0.269 |
| N4_risk_of_ruin_stopfloor | 84 | 84 | 20 | False | ALL | F2 | STOPFLOOR_DIFF | stopdd30_minus_base | 0.0095 | 0.005 |
| N5_vol_target_kelly | 98 | 98 | 5 | False | NCAAB | F1 | VOLTARGET_DIFF | voltgt100_minus_const | 0.0108 | 0.005 |
| N6_near_miss_inverse | 105 | 86 | 6 | False | ALL | F2 | PAIRED_HIT_DIFF | ALL01-99 | 0.0528 | 0.005 |
| N7_integer_dust_rounding | 252 | 202 | 20 | False | NBA | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | 0.0058 | 0.888 |

## 5. Baselines (real asks, exact fees)

### B0_all_legs_flat1

| sport | period | type | band | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | TAKER_ROI | ALL01-99 | 108366 | 198 | -0.09885 | -0.10064 | -0.09705 | 1.0000 | 1.0000 | True |
| NBA | F1 | TAKER_ROI | ALL01-99 | 41964 | 161 | -0.09994 | -0.10130 | -0.09853 | 1.0000 | 1.0000 | True |
| NFL | F1 | TAKER_ROI | ALL01-99 | 27134 | 49 | -0.09742 | -0.10054 | -0.09445 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | TAKER_ROI | ALL01-99 | 33252 | 149 | -0.09987 | -0.10467 | -0.09529 | 1.0000 | 1.0000 | True |
| NHL | F1 | TAKER_ROI | ALL01-99 | 6016 | 95 | -0.09203 | -0.09720 | -0.08659 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | 109252 | 196 | -0.09820 | -0.09956 | -0.09692 | 1.0000 | 1.0000 | True |
| NBA | F2 | TAKER_ROI | ALL01-99 | 41164 | 157 | -0.09916 | -0.10069 | -0.09784 | 1.0000 | 1.0000 | True |
| NFL | F2 | TAKER_ROI | ALL01-99 | 29168 | 48 | -0.09825 | -0.09967 | -0.09708 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | TAKER_ROI | ALL01-99 | 32796 | 145 | -0.09694 | -0.10030 | -0.09382 | 1.0000 | 1.0000 | True |
| NHL | F2 | TAKER_ROI | ALL01-99 | 6124 | 91 | -0.09821 | -0.10416 | -0.09305 | 1.0000 | 1.0000 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | 57416 | 21 | -0.08659 | -0.09758 | -0.07700 | 1.0000 | 1.0000 | True |
| NBA | F3 | TAKER_ROI | ALL01-99 | 28968 | 18 | -0.07974 | -0.09801 | -0.05936 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | TAKER_ROI | ALL01-99 | 23656 | 19 | -0.09325 | -0.11342 | -0.06835 | 1.0000 | 1.0000 | True |
| NHL | F3 | TAKER_ROI | ALL01-99 | 4792 | 15 | -0.09518 | -0.14187 | -0.04945 | 1.0000 | 1.0000 | True |

### B1_fixed2_bankroll

| sport | period | type | band | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | fixed2 | 15125 | 198 | -0.00996 | -0.01185 | -0.00806 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2 | 12923 | 161 | -0.01009 | -0.01174 | -0.00855 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2 | 7225 | 49 | -0.00207 | -0.00285 | -0.00136 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2 | 13073 | 149 | -0.00667 | -0.00778 | -0.00572 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2 | 6016 | 95 | -0.00349 | -0.00409 | -0.00296 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2 | 13781 | 196 | -0.01132 | -0.01355 | -0.00899 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2 | 13046 | 157 | -0.00927 | -0.01116 | -0.00737 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2 | 6620 | 48 | -0.00315 | -0.00426 | -0.00215 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2 | 13156 | 145 | -0.00620 | -0.00728 | -0.00510 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2 | 6124 | 91 | -0.00351 | -0.00409 | -0.00295 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2 | 4658 | 21 | -0.00507 | -0.01016 | -0.00035 | 0.9850 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2 | 4395 | 18 | -0.00427 | -0.00638 | -0.00164 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2 | 4710 | 19 | -0.00499 | -0.00943 | -0.00049 | 0.9825 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2 | 3267 | 15 | -0.00598 | -0.00894 | -0.00265 | 1.0000 | 1.0000 | True |

## 6. New variants — detailed OOS results

### N1_profit_skim_lockbox

High-water-mark profit skim: move 10/25/50% of new peak gains to a non-wagered lockbox reserve; compare total log wealth vs fixed-2%.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 15125 | 198 | -0.00996 | -0.01208 | -0.00763 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 15125 | 198 | -0.00996 | -0.01216 | -0.00789 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 15125 | 198 | -0.00996 | -0.01182 | -0.00791 | 1.0000 | 1.0000 | True |
| ALL | F1 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F1 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F1 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 13781 | 196 | -0.01132 | -0.01361 | -0.00922 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 13781 | 196 | -0.01132 | -0.01349 | -0.00881 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 13781 | 196 | -0.01132 | -0.01361 | -0.00898 | 1.0000 | 1.0000 | True |
| ALL | F2 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F2 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F2 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 4644 | 21 | -0.00506 | -0.00979 | -0.00073 | 0.9875 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 4637 | 21 | -0.00504 | -0.00998 | 0.00010 | 0.9676 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 4631 | 21 | -0.00504 | -0.00917 | -0.00084 | 0.9925 | 1.0000 | True |
| ALL | F3 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 21 | 21 | 0.00000 | -0.00014 | 0.00012 | 0.9127 | 1.0000 | True |
| ALL | F3 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 21 | 21 | 0.00003 | -0.00011 | 0.00014 | 0.6234 | 1.0000 | True |
| ALL | F3 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 21 | 21 | 0.00002 | -0.00019 | 0.00023 | 0.9177 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 12923 | 161 | -0.01009 | -0.01158 | -0.00833 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 12923 | 161 | -0.01009 | -0.01176 | -0.00839 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 12923 | 161 | -0.01009 | -0.01204 | -0.00848 | 1.0000 | 1.0000 | True |
| NBA | F1 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 13046 | 157 | -0.00927 | -0.01104 | -0.00768 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 13046 | 157 | -0.00927 | -0.01104 | -0.00747 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 13046 | 157 | -0.00927 | -0.01120 | -0.00749 | 1.0000 | 1.0000 | True |
| NBA | F2 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 4398 | 18 | -0.00428 | -0.00630 | -0.00185 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 4396 | 18 | -0.00426 | -0.00677 | -0.00166 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 4392 | 18 | -0.00433 | -0.00663 | -0.00206 | 1.0000 | 1.0000 | True |
| NBA | F3 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 21 | 21 | -0.00001 | -0.00016 | 0.00013 | 0.8229 | 1.0000 | True |
| NBA | F3 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 21 | 21 | 0.00001 | -0.00015 | 0.00014 | 0.9327 | 1.0000 | True |
| NBA | F3 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 21 | 21 | -0.00006 | -0.00025 | 0.00014 | 0.5486 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 13073 | 149 | -0.00667 | -0.00767 | -0.00579 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 13073 | 149 | -0.00667 | -0.00764 | -0.00558 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 13073 | 149 | -0.00667 | -0.00776 | -0.00566 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 13156 | 145 | -0.00620 | -0.00730 | -0.00513 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 13156 | 145 | -0.00620 | -0.00725 | -0.00514 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 13156 | 145 | -0.00620 | -0.00759 | -0.00513 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 4710 | 19 | -0.00499 | -0.00943 | -0.00046 | 0.9825 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 4710 | 19 | -0.00499 | -0.00955 | -0.00083 | 0.9875 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 4710 | 19 | -0.00499 | -0.00892 | -0.00066 | 0.9900 | 1.0000 | True |
| NCAAB | F3 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 7225 | 49 | -0.00207 | -0.00282 | -0.00135 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 7225 | 49 | -0.00207 | -0.00290 | -0.00120 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 7225 | 49 | -0.00207 | -0.00290 | -0.00134 | 1.0000 | 1.0000 | True |
| NFL | F1 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F1 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F1 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 6620 | 48 | -0.00315 | -0.00424 | -0.00202 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 6620 | 48 | -0.00315 | -0.00419 | -0.00210 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 6620 | 48 | -0.00315 | -0.00428 | -0.00205 | 1.0000 | 1.0000 | True |
| NFL | F2 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 6016 | 95 | -0.00349 | -0.00415 | -0.00289 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 6016 | 95 | -0.00349 | -0.00407 | -0.00289 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 6016 | 95 | -0.00349 | -0.00414 | -0.00295 | 1.0000 | 1.0000 | True |
| NHL | F1 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 6124 | 91 | -0.00351 | -0.00408 | -0.00296 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 6124 | 91 | -0.00351 | -0.00414 | -0.00290 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 6124 | 91 | -0.00351 | -0.00412 | -0.00288 | 1.0000 | 1.0000 | True |
| NHL | F2 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_skim10 | both | False | False | 3267 | 15 | -0.00598 | -0.00886 | -0.00294 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_skim25 | both | False | False | 3267 | 15 | -0.00598 | -0.00926 | -0.00328 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_skim50 | both | False | False | 3267 | 15 | -0.00598 | -0.00940 | -0.00274 | 1.0000 | 1.0000 | True |
| NHL | F3 | PROFIT_SKIM_DIFF | skim10_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F3 | PROFIT_SKIM_DIFF | skim25_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 0.0050 | 0.0482 | True |
| NHL | F3 | PROFIT_SKIM_DIFF | skim50_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 0.0050 | 0.0482 | True |

### N2_losing_streak_cooldown

Losing-streak circuit breaker: after 2/3 consecutive losing betting days skip 1-2 dates or scale next slate 0.5x vs fixed-2%.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 12541 | 144 | -0.00754 | -0.00919 | -0.00589 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 11924 | 112 | -0.00521 | -0.00639 | -0.00410 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 14404 | 198 | -0.00901 | -0.01080 | -0.00720 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 13967 | 163 | -0.00816 | -0.00986 | -0.00656 | 1.0000 | 1.0000 | True |
| ALL | F1 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 198 | 198 | 0.00242 | 0.00126 | 0.00392 | 0.0050 | 0.0482 | True |
| ALL | F1 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 198 | 198 | 0.00475 | 0.00322 | 0.00660 | 0.0050 | 0.0482 | True |
| ALL | F1 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 198 | 198 | 0.00095 | -0.00004 | 0.00184 | 0.0648 | 0.4198 | True |
| ALL | F1 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 198 | 198 | 0.00180 | 0.00065 | 0.00311 | 0.0100 | 0.0897 | True |
| ALL | F2 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 12801 | 147 | -0.00804 | -0.01002 | -0.00640 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 11474 | 112 | -0.00579 | -0.00720 | -0.00456 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 13266 | 196 | -0.00997 | -0.01216 | -0.00792 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 12490 | 162 | -0.00950 | -0.01149 | -0.00746 | 1.0000 | 1.0000 | True |
| ALL | F2 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 196 | 196 | 0.00328 | 0.00159 | 0.00501 | 0.0050 | 0.0482 | True |
| ALL | F2 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 196 | 196 | 0.00553 | 0.00341 | 0.00776 | 0.0050 | 0.0482 | True |
| ALL | F2 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 196 | 196 | 0.00135 | 0.00044 | 0.00238 | 0.0150 | 0.1229 | True |
| ALL | F2 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 196 | 196 | 0.00182 | 0.00071 | 0.00301 | 0.0050 | 0.0482 | True |
| ALL | F3 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 3872 | 17 | -0.00368 | -0.00799 | 0.00041 | 0.9476 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 2911 | 13 | -0.00362 | -0.00742 | 0.00023 | 0.9651 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 4466 | 21 | -0.00469 | -0.00984 | -0.00001 | 0.9751 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 4270 | 19 | -0.00426 | -0.00952 | 0.00051 | 0.9651 | 1.0000 | True |
| ALL | F3 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 21 | 21 | 0.00139 | -0.00001 | 0.00325 | 0.0848 | 0.5224 | True |
| ALL | F3 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 21 | 21 | 0.00145 | -0.00068 | 0.00362 | 0.1746 | 0.9262 | True |
| ALL | F3 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 21 | 21 | 0.00038 | -0.00019 | 0.00115 | 0.4140 | 1.0000 | True |
| ALL | F3 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 21 | 21 | 0.00080 | -0.00013 | 0.00205 | 0.1945 | 0.9907 | True |
| NBA | F1 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 11372 | 115 | -0.00657 | -0.00783 | -0.00544 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 9760 | 87 | -0.00480 | -0.00578 | -0.00391 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 12263 | 161 | -0.00829 | -0.00968 | -0.00702 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 12306 | 131 | -0.00740 | -0.00868 | -0.00597 | 1.0000 | 1.0000 | True |
| NBA | F1 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 198 | 198 | 0.00352 | 0.00225 | 0.00488 | 0.0050 | 0.0482 | True |
| NBA | F1 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 198 | 198 | 0.00530 | 0.00387 | 0.00688 | 0.0050 | 0.0482 | True |
| NBA | F1 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 198 | 198 | 0.00180 | 0.00093 | 0.00268 | 0.0050 | 0.0482 | True |
| NBA | F1 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 198 | 198 | 0.00269 | 0.00161 | 0.00385 | 0.0050 | 0.0482 | True |
| NBA | F2 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 10831 | 113 | -0.00721 | -0.00872 | -0.00557 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 9583 | 87 | -0.00593 | -0.00744 | -0.00465 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 12356 | 157 | -0.00841 | -0.01009 | -0.00669 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 12010 | 129 | -0.00768 | -0.00924 | -0.00602 | 1.0000 | 1.0000 | True |
| NBA | F2 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 196 | 196 | 0.00206 | 0.00081 | 0.00322 | 0.0050 | 0.0482 | True |
| NBA | F2 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 196 | 196 | 0.00334 | 0.00192 | 0.00479 | 0.0050 | 0.0482 | True |
| NBA | F2 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 196 | 196 | 0.00086 | 0.00016 | 0.00152 | 0.0200 | 0.1555 | True |
| NBA | F2 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 196 | 196 | 0.00159 | 0.00055 | 0.00274 | 0.0050 | 0.0482 | True |
| NBA | F3 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 3412 | 14 | -0.00419 | -0.00591 | -0.00235 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 3033 | 12 | -0.00254 | -0.00478 | -0.00022 | 0.9875 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 4092 | 18 | -0.00371 | -0.00607 | -0.00112 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 3736 | 15 | -0.00372 | -0.00597 | -0.00126 | 1.0000 | 1.0000 | True |
| NBA | F3 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 21 | 21 | 0.00008 | -0.00163 | 0.00175 | 0.9526 | 1.0000 | True |
| NBA | F3 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 21 | 21 | 0.00173 | 0.00027 | 0.00330 | 0.0349 | 0.2565 | True |
| NBA | F3 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 21 | 21 | 0.00056 | -0.00006 | 0.00136 | 0.0948 | 0.5569 | True |
| NBA | F3 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 21 | 21 | 0.00055 | -0.00031 | 0.00154 | 0.1596 | 0.8648 | True |
| NCAAB | F1 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 10249 | 103 | -0.00476 | -0.00576 | -0.00390 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 8626 | 79 | -0.00363 | -0.00450 | -0.00272 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 11933 | 149 | -0.00602 | -0.00694 | -0.00505 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 10987 | 117 | -0.00535 | -0.00636 | -0.00447 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 198 | 198 | 0.00191 | 0.00128 | 0.00255 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 198 | 198 | 0.00304 | 0.00228 | 0.00387 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 198 | 198 | 0.00065 | 0.00026 | 0.00108 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 198 | 198 | 0.00132 | 0.00068 | 0.00190 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 10146 | 101 | -0.00444 | -0.00536 | -0.00356 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 8312 | 79 | -0.00335 | -0.00408 | -0.00259 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 12415 | 145 | -0.00528 | -0.00616 | -0.00442 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 11104 | 113 | -0.00497 | -0.00592 | -0.00411 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 196 | 196 | 0.00175 | 0.00092 | 0.00259 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 196 | 196 | 0.00285 | 0.00191 | 0.00386 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 196 | 196 | 0.00092 | 0.00033 | 0.00145 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 196 | 196 | 0.00122 | 0.00057 | 0.00195 | 0.0050 | 0.0482 | True |
| NCAAB | F3 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 4148 | 16 | -0.00369 | -0.00762 | 0.00006 | 0.9676 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 3181 | 13 | -0.00520 | -0.00885 | -0.00146 | 0.9950 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 4556 | 19 | -0.00467 | -0.00917 | -0.00011 | 0.9776 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 4234 | 17 | -0.00438 | -0.00863 | -0.00005 | 0.9751 | 1.0000 | True |
| NCAAB | F3 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 21 | 21 | 0.00130 | -0.00029 | 0.00370 | 0.1796 | 0.9460 | True |
| NCAAB | F3 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 21 | 21 | -0.00021 | -0.00223 | 0.00212 | 0.7731 | 1.0000 | True |
| NCAAB | F3 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 21 | 21 | 0.00032 | -0.00006 | 0.00088 | 0.1247 | 0.7056 | True |
| NCAAB | F3 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 21 | 21 | 0.00060 | -0.00016 | 0.00181 | 0.2544 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 5917 | 39 | -0.00157 | -0.00225 | -0.00087 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 5944 | 39 | -0.00155 | -0.00225 | -0.00082 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 6956 | 49 | -0.00193 | -0.00269 | -0.00120 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 6722 | 45 | -0.00188 | -0.00263 | -0.00118 | 1.0000 | 1.0000 | True |
| NFL | F1 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 198 | 198 | 0.00050 | 0.00016 | 0.00088 | 0.0150 | 0.1229 | True |
| NFL | F1 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 198 | 198 | 0.00052 | 0.00018 | 0.00090 | 0.0050 | 0.0482 | True |
| NFL | F1 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 198 | 198 | 0.00014 | -0.00003 | 0.00032 | 0.1446 | 0.7950 | True |
| NFL | F1 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 198 | 198 | 0.00019 | -0.00001 | 0.00043 | 0.0599 | 0.3942 | True |
| NFL | F2 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 5433 | 38 | -0.00272 | -0.00370 | -0.00180 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 5006 | 34 | -0.00235 | -0.00331 | -0.00156 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 6121 | 48 | -0.00292 | -0.00388 | -0.00209 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 5948 | 42 | -0.00297 | -0.00409 | -0.00204 | 1.0000 | 1.0000 | True |
| NFL | F2 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 196 | 196 | 0.00044 | -0.00017 | 0.00118 | 0.1845 | 0.9591 | True |
| NFL | F2 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 196 | 196 | 0.00081 | 0.00012 | 0.00161 | 0.0200 | 0.1555 | True |
| NFL | F2 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 196 | 196 | 0.00023 | -0.00011 | 0.00064 | 0.2594 | 1.0000 | True |
| NFL | F2 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 196 | 196 | 0.00018 | -0.00014 | 0.00061 | 0.3192 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 5502 | 87 | -0.00316 | -0.00380 | -0.00263 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 3980 | 63 | -0.00213 | -0.00267 | -0.00164 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 5955 | 95 | -0.00338 | -0.00399 | -0.00284 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 5566 | 88 | -0.00321 | -0.00384 | -0.00265 | 1.0000 | 1.0000 | True |
| NHL | F1 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 198 | 198 | 0.00033 | 0.00007 | 0.00061 | 0.0100 | 0.0897 | True |
| NHL | F1 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 198 | 198 | 0.00136 | 0.00090 | 0.00186 | 0.0050 | 0.0482 | True |
| NHL | F1 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 198 | 198 | 0.00010 | -0.00001 | 0.00024 | 0.1247 | 0.7056 | True |
| NHL | F1 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 198 | 198 | 0.00028 | 0.00005 | 0.00052 | 0.0150 | 0.1229 | True |
| NHL | F2 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 5724 | 85 | -0.00329 | -0.00387 | -0.00275 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 4092 | 61 | -0.00239 | -0.00298 | -0.00191 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 6119 | 91 | -0.00349 | -0.00403 | -0.00294 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 5854 | 87 | -0.00346 | -0.00404 | -0.00292 | 1.0000 | 1.0000 | True |
| NHL | F2 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 196 | 196 | 0.00022 | 0.00002 | 0.00047 | 0.0299 | 0.2264 | True |
| NHL | F2 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 196 | 196 | 0.00112 | 0.00068 | 0.00160 | 0.0050 | 0.0482 | True |
| NHL | F2 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 196 | 196 | 0.00002 | -0.00007 | 0.00010 | 0.6933 | 1.0000 | True |
| NHL | F2 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 196 | 196 | 0.00004 | -0.00009 | 0.00021 | 0.6135 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | streak2_skip1 | both | False | False | 2684 | 12 | -0.00435 | -0.00746 | -0.00166 | 0.9975 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | streak2_skip2 | both | False | False | 2422 | 11 | -0.00436 | -0.00742 | -0.00169 | 0.9975 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | streak3_scale05 | both | False | False | 3218 | 15 | -0.00584 | -0.00893 | -0.00249 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | streak3_skip1 | both | False | False | 3007 | 14 | -0.00603 | -0.00894 | -0.00267 | 1.0000 | 1.0000 | True |
| NHL | F3 | STREAK_DIFF | streak2_skip1_minus_base | both | False | False | 21 | 21 | 0.00162 | 0.00008 | 0.00357 | 0.0549 | 0.3677 | True |
| NHL | F3 | STREAK_DIFF | streak2_skip2_minus_base | both | False | False | 21 | 21 | 0.00162 | -0.00002 | 0.00369 | 0.0648 | 0.4198 | True |
| NHL | F3 | STREAK_DIFF | streak3_scale05_minus_base | both | False | False | 21 | 21 | 0.00013 | -0.00004 | 0.00042 | 0.4638 | 1.0000 | True |
| NHL | F3 | STREAK_DIFF | streak3_skip1_minus_base | both | False | False | 21 | 21 | -0.00006 | -0.00017 | 0.00005 | 0.3641 | 1.0000 | True |

### N3_covariance_kelly

Same-game outcome-correlation adjusted fractional Kelly: scale game exposure by 1/(1+rho_mult*rho*(m-1)) using train-fold ICC rho vs independent Kelly (rho=0), phat walk-forward, B0=$1000.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 1002 | 162 | -0.02498 | -0.03360 | -0.01654 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 1004 | 162 | -0.02500 | -0.03363 | -0.01658 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | ind_kelly | both | False | False | 1002 | 162 | -0.02488 | -0.03333 | -0.01667 | 1.0000 | 1.0000 | True |
| ALL | F1 | COV_DIFF | cov1.0_minus_ind | both | False | False | 198 | 198 | -0.00010 | -0.00077 | 0.00030 | 0.8379 | 1.0000 | True |
| ALL | F1 | COV_DIFF | cov2.0_minus_ind | both | False | False | 198 | 198 | -0.00012 | -0.00070 | 0.00037 | 0.6733 | 1.0000 | True |
| ALL | F1 | COV_RHO_EST | same_game_icc | both | False | False | 38765 | 187 | 0.03487 | n/a | n/a | n/a | n/a | False |
| ALL | F2 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 1349 | 180 | -0.00258 | -0.00649 | 0.00161 | 0.8828 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 1349 | 180 | -0.00259 | -0.00634 | 0.00129 | 0.8903 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | ind_kelly | both | False | False | 1349 | 180 | -0.00272 | -0.00687 | 0.00196 | 0.8803 | 1.0000 | True |
| ALL | F2 | COV_DIFF | cov1.0_minus_ind | both | False | False | 196 | 196 | 0.00014 | -0.00043 | 0.00057 | 0.6085 | 1.0000 | True |
| ALL | F2 | COV_DIFF | cov2.0_minus_ind | both | False | False | 196 | 196 | 0.00013 | -0.00086 | 0.00086 | 0.7132 | 1.0000 | True |
| ALL | F2 | COV_RHO_EST | same_game_icc | both | False | False | 92948 | 385 | 0.10308 | n/a | n/a | n/a | n/a | False |
| ALL | F3 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 4897 | 12 | -0.01886 | -0.02376 | -0.01401 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 4792 | 12 | -0.01774 | -0.02314 | -0.01173 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | ind_kelly | both | False | False | 5159 | 12 | -0.01468 | -0.01889 | -0.01062 | 1.0000 | 1.0000 | True |
| ALL | F3 | COV_DIFF | cov1.0_minus_ind | both | False | False | 12 | 12 | -0.00417 | -0.00895 | -0.00108 | 0.0050 | 0.0482 | True |
| ALL | F3 | COV_DIFF | cov2.0_minus_ind | both | False | False | 12 | 12 | -0.00306 | -0.00770 | 0.00059 | 0.1446 | 0.7950 | True |
| ALL | F3 | COV_RHO_EST | same_game_icc | both | False | False | 11259 | 9 | 0.09091 | n/a | n/a | n/a | n/a | False |
| NBA | F1 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 38 | 37 | -0.00095 | -0.00294 | 0.00091 | 0.8454 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 38 | 37 | -0.00097 | -0.00295 | 0.00089 | 0.8504 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | ind_kelly | both | False | False | 38 | 37 | -0.00094 | -0.00293 | 0.00094 | 0.8379 | 1.0000 | True |
| NBA | F1 | COV_DIFF | cov1.0_minus_ind | both | False | False | 198 | 198 | -0.00002 | -0.00006 | 0.00000 | 0.2993 | 1.0000 | True |
| NBA | F1 | COV_DIFF | cov2.0_minus_ind | both | False | False | 198 | 198 | -0.00003 | -0.00008 | 0.00000 | 0.0848 | 0.5224 | True |
| NBA | F1 | COV_RHO_EST | same_game_icc | both | False | False | 38765 | 187 | 0.02725 | n/a | n/a | n/a | n/a | False |
| NBA | F2 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 113 | 73 | 0.00003 | -0.00007 | 0.00013 | 0.3591 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 113 | 73 | 0.00003 | -0.00007 | 0.00013 | 0.3591 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | ind_kelly | both | False | False | 113 | 73 | 0.00003 | -0.00007 | 0.00013 | 0.3591 | 1.0000 | True |
| NBA | F2 | COV_DIFF | cov1.0_minus_ind | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | COV_DIFF | cov2.0_minus_ind | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | COV_RHO_EST | same_game_icc | both | False | False | 92948 | 385 | 0.02694 | n/a | n/a | n/a | n/a | False |
| NBA | F3 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 4076 | 10 | -0.01256 | -0.01818 | -0.00630 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 4086 | 10 | -0.01233 | -0.01803 | -0.00615 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | ind_kelly | both | False | False | 4086 | 10 | -0.01231 | -0.01793 | -0.00626 | 1.0000 | 1.0000 | True |
| NBA | F3 | COV_DIFF | cov1.0_minus_ind | both | False | False | 12 | 12 | -0.00026 | -0.00076 | 0.00028 | 0.3691 | 1.0000 | True |
| NBA | F3 | COV_DIFF | cov2.0_minus_ind | both | False | False | 12 | 12 | -0.00003 | -0.00089 | 0.00076 | 0.9676 | 1.0000 | True |
| NBA | F3 | COV_RHO_EST | same_game_icc | both | False | False | 11259 | 9 | 0.00748 | n/a | n/a | n/a | n/a | False |
| NCAAB | F1 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 866 | 128 | -0.02201 | -0.02857 | -0.01561 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 866 | 128 | -0.02201 | -0.02857 | -0.01561 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | ind_kelly | both | False | False | 866 | 128 | -0.02201 | -0.02857 | -0.01561 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | COV_DIFF | cov1.0_minus_ind | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | COV_DIFF | cov2.0_minus_ind | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | COV_RHO_EST | same_game_icc | both | False | False | 38765 | 187 | 0.00000 | n/a | n/a | n/a | n/a | False |
| NCAAB | F2 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 821 | 130 | -0.00288 | -0.00593 | -0.00006 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 821 | 130 | -0.00288 | -0.00593 | -0.00006 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | ind_kelly | both | False | False | 821 | 130 | -0.00288 | -0.00593 | -0.00006 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | COV_DIFF | cov1.0_minus_ind | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | COV_DIFF | cov2.0_minus_ind | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | COV_RHO_EST | same_game_icc | both | False | False | 92948 | 385 | 0.39385 | n/a | n/a | n/a | n/a | False |
| NCAAB | F3 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 2757 | 10 | -0.01395 | -0.02185 | -0.00803 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 2747 | 10 | -0.01338 | -0.02140 | -0.00734 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | ind_kelly | both | False | False | 2769 | 10 | -0.01325 | -0.02018 | -0.00755 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | COV_DIFF | cov1.0_minus_ind | both | False | False | 12 | 12 | -0.00070 | -0.00190 | 0.00040 | 0.2095 | 1.0000 | True |
| NCAAB | F3 | COV_DIFF | cov2.0_minus_ind | both | False | False | 12 | 12 | -0.00013 | -0.00117 | 0.00102 | 0.8778 | 1.0000 | True |
| NCAAB | F3 | COV_RHO_EST | same_game_icc | both | False | False | 11259 | 9 | 0.13019 | n/a | n/a | n/a | n/a | False |
| NFL | F1 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 116 | 34 | -0.00234 | -0.00474 | -0.00063 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 116 | 34 | -0.00225 | -0.00453 | -0.00062 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | ind_kelly | both | False | False | 116 | 34 | -0.00246 | -0.00499 | -0.00069 | 1.0000 | 1.0000 | True |
| NFL | F1 | COV_DIFF | cov1.0_minus_ind | both | False | False | 198 | 198 | 0.00012 | 0.00003 | 0.00024 | 0.0050 | 0.0482 | True |
| NFL | F1 | COV_DIFF | cov2.0_minus_ind | both | False | False | 198 | 198 | 0.00021 | 0.00004 | 0.00044 | 0.0200 | 0.1555 | True |
| NFL | F1 | COV_RHO_EST | same_game_icc | both | False | False | 38765 | 187 | 0.04254 | n/a | n/a | n/a | n/a | False |
| NFL | F2 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 182 | 38 | 0.00100 | -0.00091 | 0.00436 | 0.2693 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 182 | 38 | 0.00088 | -0.00085 | 0.00396 | 0.2693 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | ind_kelly | both | False | False | 182 | 38 | 0.00112 | -0.00103 | 0.00479 | 0.2693 | 1.0000 | True |
| NFL | F2 | COV_DIFF | cov1.0_minus_ind | both | False | False | 196 | 196 | -0.00011 | -0.00050 | 0.00009 | 0.5835 | 1.0000 | True |
| NFL | F2 | COV_DIFF | cov2.0_minus_ind | both | False | False | 196 | 196 | -0.00024 | -0.00086 | 0.00013 | 0.5137 | 1.0000 | True |
| NFL | F2 | COV_RHO_EST | same_game_icc | both | False | False | 92948 | 385 | 0.04424 | n/a | n/a | n/a | n/a | False |
| NFL | F3 | COV_RHO_EST | same_game_icc | both | False | False | 11259 | 9 | 0.00000 | n/a | n/a | n/a | n/a | False |
| NHL | F1 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 53 | 36 | 0.00003 | -0.00078 | 0.00069 | 0.4838 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 53 | 36 | 0.00006 | -0.00072 | 0.00068 | 0.4489 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | ind_kelly | both | False | False | 53 | 36 | -0.00001 | -0.00084 | 0.00070 | 0.5287 | 1.0000 | True |
| NHL | F1 | COV_DIFF | cov1.0_minus_ind | both | False | False | 198 | 198 | 0.00004 | 0.00000 | 0.00009 | 0.0349 | 0.2565 | True |
| NHL | F1 | COV_DIFF | cov2.0_minus_ind | both | False | False | 198 | 198 | 0.00007 | 0.00001 | 0.00014 | 0.0449 | 0.3146 | True |
| NHL | F1 | COV_RHO_EST | same_game_icc | both | False | False | 38765 | 187 | 0.04509 | n/a | n/a | n/a | n/a | False |
| NHL | F2 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 233 | 84 | -0.00074 | -0.00160 | 0.00015 | 0.9327 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 233 | 84 | -0.00062 | -0.00139 | 0.00020 | 0.9152 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | ind_kelly | both | False | False | 233 | 84 | -0.00095 | -0.00197 | 0.00003 | 0.9651 | 1.0000 | True |
| NHL | F2 | COV_DIFF | cov1.0_minus_ind | both | False | False | 196 | 196 | 0.00021 | 0.00006 | 0.00038 | 0.0150 | 0.1229 | True |
| NHL | F2 | COV_DIFF | cov2.0_minus_ind | both | False | False | 196 | 196 | 0.00033 | 0.00010 | 0.00064 | 0.0050 | 0.0482 | True |
| NHL | F2 | COV_RHO_EST | same_game_icc | both | False | False | 92948 | 385 | 0.05240 | n/a | n/a | n/a | n/a | False |
| NHL | F3 | BANKROLL_LOGW | cov_rho1.0 | both | False | False | 585 | 6 | -0.02154 | -0.03790 | -0.00690 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | cov_rho2.0 | both | False | False | 585 | 6 | -0.02165 | -0.03807 | -0.00697 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | ind_kelly | both | False | False | 585 | 6 | -0.02129 | -0.03745 | -0.00674 | 1.0000 | 1.0000 | True |
| NHL | F3 | COV_DIFF | cov1.0_minus_ind | both | False | False | 12 | 12 | -0.00025 | -0.00068 | 0.00021 | 0.2793 | 1.0000 | True |
| NHL | F3 | COV_DIFF | cov2.0_minus_ind | both | False | False | 12 | 12 | -0.00036 | -0.00073 | -0.00002 | 0.0200 | 0.1555 | True |
| NHL | F3 | COV_RHO_EST | same_game_icc | both | False | False | 11259 | 9 | 0.09871 | n/a | n/a | n/a | n/a | False |

Train-fold within-game outcome ICC rho estimates:

| fold | ALL | NBA | NFL | NCAAB | NHL |
|---|---|---|---|---|---|
| F1 | 0.0349 | 0.0273 | 0.0425 | 0.0000 | 0.0451 |
| F2 | 0.1031 | 0.0269 | 0.0442 | 0.3939 | 0.0524 |
| F3 | 0.0909 | 0.0075 | 0.0000 | 0.1302 | 0.0987 |

### N4_risk_of_ruin_stopfloor

Absorbing stop-loss floor: halt betting permanently when bettable bankroll drawdown reaches 30/50/70% vs fixed-2%.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | stopdd30 | both | False | False | 5128 | 37 | -0.00182 | -0.00262 | -0.00107 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | stopdd50 | both | False | False | 8906 | 73 | -0.00353 | -0.00461 | -0.00237 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | stopdd70 | both | False | False | 12303 | 124 | -0.00619 | -0.00774 | -0.00468 | 1.0000 | 1.0000 | True |
| ALL | F1 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 198 | 198 | 0.00814 | 0.00603 | 0.01011 | 0.0050 | 0.0482 | True |
| ALL | F1 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 198 | 198 | 0.00642 | 0.00445 | 0.00846 | 0.0050 | 0.0482 | True |
| ALL | F1 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 198 | 198 | 0.00377 | 0.00210 | 0.00559 | 0.0050 | 0.0482 | True |
| ALL | F2 | BANKROLL_LOGW | stopdd30 | both | False | False | 3882 | 28 | -0.00184 | -0.00265 | -0.00111 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | stopdd50 | both | False | False | 7213 | 60 | -0.00357 | -0.00469 | -0.00249 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | stopdd70 | both | False | False | 11131 | 117 | -0.00619 | -0.00776 | -0.00459 | 1.0000 | 1.0000 | True |
| ALL | F2 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 196 | 196 | 0.00948 | 0.00706 | 0.01189 | 0.0050 | 0.0482 | True |
| ALL | F2 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 196 | 196 | 0.00775 | 0.00549 | 0.01007 | 0.0050 | 0.0482 | True |
| ALL | F2 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 196 | 196 | 0.00513 | 0.00322 | 0.00709 | 0.0050 | 0.0482 | True |
| ALL | F3 | BANKROLL_LOGW | stopdd30 | both | False | False | 4658 | 21 | -0.00507 | -0.01016 | -0.00035 | 0.9850 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | stopdd50 | both | False | False | 4658 | 21 | -0.00507 | -0.01016 | -0.00035 | 0.9850 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | stopdd70 | both | False | False | 4658 | 21 | -0.00507 | -0.01016 | -0.00035 | 0.9850 | 1.0000 | True |
| ALL | F3 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F3 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F3 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | stopdd30 | both | False | False | 5063 | 36 | -0.00186 | -0.00258 | -0.00127 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | stopdd50 | both | False | False | 8229 | 67 | -0.00359 | -0.00447 | -0.00275 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | stopdd70 | both | False | False | 10668 | 101 | -0.00610 | -0.00720 | -0.00502 | 1.0000 | 1.0000 | True |
| NBA | F1 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 198 | 198 | 0.00823 | 0.00685 | 0.00997 | 0.0050 | 0.0482 | True |
| NBA | F1 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 198 | 198 | 0.00650 | 0.00488 | 0.00828 | 0.0050 | 0.0482 | True |
| NBA | F1 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 198 | 198 | 0.00399 | 0.00257 | 0.00570 | 0.0050 | 0.0482 | True |
| NBA | F2 | BANKROLL_LOGW | stopdd30 | both | False | False | 4595 | 31 | -0.00182 | -0.00270 | -0.00109 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | stopdd50 | both | False | False | 7983 | 63 | -0.00354 | -0.00453 | -0.00268 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | stopdd70 | both | False | False | 11018 | 106 | -0.00619 | -0.00768 | -0.00490 | 1.0000 | 1.0000 | True |
| NBA | F2 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 196 | 196 | 0.00745 | 0.00567 | 0.00933 | 0.0050 | 0.0482 | True |
| NBA | F2 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 196 | 196 | 0.00573 | 0.00408 | 0.00743 | 0.0050 | 0.0482 | True |
| NBA | F2 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 196 | 196 | 0.00308 | 0.00174 | 0.00449 | 0.0050 | 0.0482 | True |
| NBA | F3 | BANKROLL_LOGW | stopdd30 | both | False | False | 4395 | 18 | -0.00427 | -0.00638 | -0.00164 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | stopdd50 | both | False | False | 4395 | 18 | -0.00427 | -0.00638 | -0.00164 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | stopdd70 | both | False | False | 4395 | 18 | -0.00427 | -0.00638 | -0.00164 | 1.0000 | 1.0000 | True |
| NBA | F3 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F3 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F3 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | stopdd30 | both | False | False | 5321 | 41 | -0.00182 | -0.00252 | -0.00124 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | stopdd50 | both | False | False | 9437 | 85 | -0.00351 | -0.00433 | -0.00272 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | stopdd70 | both | False | False | 12875 | 138 | -0.00609 | -0.00714 | -0.00523 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 198 | 198 | 0.00485 | 0.00385 | 0.00590 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 198 | 198 | 0.00316 | 0.00241 | 0.00409 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 198 | 198 | 0.00058 | 0.00020 | 0.00102 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | BANKROLL_LOGW | stopdd30 | both | False | False | 5801 | 45 | -0.00185 | -0.00242 | -0.00124 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | stopdd50 | both | False | False | 9793 | 87 | -0.00357 | -0.00434 | -0.00278 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | stopdd70 | both | False | False | 13156 | 145 | -0.00620 | -0.00728 | -0.00510 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 196 | 196 | 0.00435 | 0.00336 | 0.00543 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 196 | 196 | 0.00263 | 0.00170 | 0.00369 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | stopdd30 | both | False | False | 4710 | 19 | -0.00499 | -0.00943 | -0.00049 | 0.9825 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | stopdd50 | both | False | False | 4710 | 19 | -0.00499 | -0.00943 | -0.00049 | 0.9825 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | stopdd70 | both | False | False | 4710 | 19 | -0.00499 | -0.00943 | -0.00049 | 0.9825 | 1.0000 | True |
| NCAAB | F3 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | stopdd30 | both | False | False | 6722 | 45 | -0.00185 | -0.00254 | -0.00112 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | stopdd50 | both | False | False | 7225 | 49 | -0.00207 | -0.00285 | -0.00136 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | stopdd70 | both | False | False | 7225 | 49 | -0.00207 | -0.00285 | -0.00136 | 1.0000 | 1.0000 | True |
| NFL | F1 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 198 | 198 | 0.00022 | -0.00001 | 0.00050 | 0.1047 | 0.6062 | True |
| NFL | F1 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F1 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | stopdd30 | both | False | False | 4808 | 32 | -0.00193 | -0.00282 | -0.00112 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | stopdd50 | both | False | False | 6620 | 48 | -0.00315 | -0.00426 | -0.00215 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | stopdd70 | both | False | False | 6620 | 48 | -0.00315 | -0.00426 | -0.00215 | 1.0000 | 1.0000 | True |
| NFL | F2 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 196 | 196 | 0.00123 | 0.00057 | 0.00205 | 0.0050 | 0.0482 | True |
| NFL | F2 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | stopdd30 | both | False | False | 3154 | 51 | -0.00181 | -0.00236 | -0.00135 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | stopdd50 | both | False | False | 6016 | 95 | -0.00349 | -0.00409 | -0.00296 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | stopdd70 | both | False | False | 6016 | 95 | -0.00349 | -0.00409 | -0.00296 | 1.0000 | 1.0000 | True |
| NHL | F1 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 198 | 198 | 0.00168 | 0.00124 | 0.00218 | 0.0050 | 0.0482 | True |
| NHL | F1 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | stopdd30 | both | False | False | 2936 | 44 | -0.00182 | -0.00235 | -0.00137 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | stopdd50 | both | False | False | 6124 | 91 | -0.00351 | -0.00409 | -0.00295 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | stopdd70 | both | False | False | 6124 | 91 | -0.00351 | -0.00409 | -0.00295 | 1.0000 | 1.0000 | True |
| NHL | F2 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 196 | 196 | 0.00168 | 0.00127 | 0.00213 | 0.0050 | 0.0482 | True |
| NHL | F2 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | stopdd30 | both | False | False | 3267 | 15 | -0.00598 | -0.00894 | -0.00265 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | stopdd50 | both | False | False | 3267 | 15 | -0.00598 | -0.00894 | -0.00265 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | stopdd70 | both | False | False | 3267 | 15 | -0.00598 | -0.00894 | -0.00265 | 1.0000 | 1.0000 | True |
| NHL | F3 | STOPFLOOR_DIFF | stopdd30_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F3 | STOPFLOOR_DIFF | stopdd50_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F3 | STOPFLOOR_DIFF | stopdd70_minus_base | both | False | False | 21 | 21 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |

### N5_vol_target_kelly

Volatility-targeted fractional Kelly: online 5-date EWMA scaling of phat Kelly 0.5 to 1.0/1.5/2.0x median train daily return magnitude.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | const_kelly05 | both | False | False | 1002 | 162 | -0.02488 | -0.03333 | -0.01667 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | voltgt100 | both | False | False | 984 | 162 | -0.02508 | -0.03399 | -0.01643 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | voltgt150 | both | False | False | 769 | 135 | -0.03901 | -0.05165 | -0.02848 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | voltgt200 | both | False | False | 772 | 135 | -0.03970 | -0.05305 | -0.02887 | 1.0000 | 1.0000 | True |
| ALL | F1 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 198 | 198 | -0.00020 | -0.00218 | 0.00179 | 0.7781 | 1.0000 | True |
| ALL | F1 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 198 | 198 | -0.01413 | -0.02313 | -0.00421 | 0.0050 | 0.0482 | True |
| ALL | F1 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 198 | 198 | -0.01482 | -0.02454 | -0.00468 | 0.0050 | 0.0482 | True |
| ALL | F2 | BANKROLL_LOGW | const_kelly05 | both | False | False | 1349 | 180 | -0.00272 | -0.00687 | 0.00196 | 0.8803 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | voltgt100 | both | False | False | 1349 | 180 | -0.00269 | -0.00688 | 0.00213 | 0.8753 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | voltgt150 | both | False | False | 1349 | 180 | -0.00375 | -0.00820 | 0.00145 | 0.9102 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | voltgt200 | both | False | False | 1349 | 180 | -0.00384 | -0.00831 | 0.00137 | 0.9152 | 1.0000 | True |
| ALL | F2 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 196 | 196 | 0.00003 | -0.00012 | 0.00019 | 0.7132 | 1.0000 | True |
| ALL | F2 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 196 | 196 | -0.00103 | -0.00197 | -0.00000 | 0.0549 | 0.3677 | True |
| ALL | F2 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 196 | 196 | -0.00111 | -0.00228 | -0.00006 | 0.0449 | 0.3146 | True |
| ALL | F3 | BANKROLL_LOGW | const_kelly05 | both | False | False | 5159 | 12 | -0.01468 | -0.01889 | -0.01062 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | voltgt100 | both | False | False | 5161 | 12 | -0.01433 | -0.01837 | -0.01033 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | voltgt150 | both | False | False | 5194 | 12 | -0.01488 | -0.01876 | -0.01134 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | voltgt200 | both | False | False | 5180 | 12 | -0.01522 | -0.02009 | -0.01054 | 1.0000 | 1.0000 | True |
| ALL | F3 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 12 | 12 | 0.00035 | -0.00110 | 0.00151 | 0.6234 | 1.0000 | True |
| ALL | F3 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 12 | 12 | -0.00020 | -0.00115 | 0.00106 | 0.6833 | 1.0000 | True |
| ALL | F3 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 12 | 12 | -0.00054 | -0.00189 | 0.00091 | 0.4389 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | const_kelly05 | both | False | False | 38 | 37 | -0.00094 | -0.00293 | 0.00094 | 0.8379 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | voltgt100 | both | False | False | 38 | 37 | -0.00077 | -0.00285 | 0.00146 | 0.7656 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | voltgt150 | both | False | False | 38 | 37 | -0.00136 | -0.00425 | 0.00136 | 0.8429 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | voltgt200 | both | False | False | 38 | 37 | -0.00136 | -0.00428 | 0.00141 | 0.8329 | 1.0000 | True |
| NBA | F1 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 198 | 198 | 0.00017 | -0.00019 | 0.00075 | 0.6085 | 1.0000 | True |
| NBA | F1 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 198 | 198 | -0.00043 | -0.00127 | 0.00051 | 0.3691 | 1.0000 | True |
| NBA | F1 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 198 | 198 | -0.00042 | -0.00139 | 0.00055 | 0.3441 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | const_kelly05 | both | False | False | 113 | 73 | 0.00003 | -0.00007 | 0.00013 | 0.3591 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | voltgt100 | both | False | False | 113 | 73 | 0.00002 | -0.00008 | 0.00013 | 0.3641 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | voltgt150 | both | False | False | 113 | 73 | 0.00005 | -0.00010 | 0.00020 | 0.3067 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | voltgt200 | both | False | False | 113 | 73 | 0.00005 | -0.00010 | 0.00020 | 0.2993 | 1.0000 | True |
| NBA | F2 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 196 | 196 | -0.00000 | -0.00002 | 0.00002 | 0.8728 | 1.0000 | True |
| NBA | F2 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 196 | 196 | 0.00002 | -0.00004 | 0.00007 | 0.3541 | 1.0000 | True |
| NBA | F2 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 196 | 196 | 0.00002 | -0.00002 | 0.00008 | 0.3491 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | const_kelly05 | both | False | False | 4086 | 10 | -0.01231 | -0.01793 | -0.00626 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | voltgt100 | both | False | False | 4054 | 10 | -0.01282 | -0.01826 | -0.00672 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | voltgt150 | both | False | False | 4096 | 10 | -0.01288 | -0.01844 | -0.00668 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | voltgt200 | both | False | False | 4101 | 10 | -0.01227 | -0.01873 | -0.00591 | 1.0000 | 1.0000 | True |
| NBA | F3 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 12 | 12 | -0.00051 | -0.00168 | 0.00045 | 0.3092 | 1.0000 | True |
| NBA | F3 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 12 | 12 | -0.00057 | -0.00109 | -0.00011 | 0.0150 | 0.1229 | True |
| NBA | F3 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 12 | 12 | 0.00004 | -0.00138 | 0.00167 | 0.9626 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | const_kelly05 | both | False | False | 866 | 128 | -0.02201 | -0.02857 | -0.01561 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | voltgt100 | both | False | False | 876 | 128 | -0.01120 | -0.01474 | -0.00793 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | voltgt150 | both | False | False | 876 | 128 | -0.01659 | -0.02135 | -0.01193 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | voltgt200 | both | False | False | 857 | 128 | -0.02247 | -0.02875 | -0.01629 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 198 | 198 | 0.01081 | 0.00786 | 0.01468 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 198 | 198 | 0.00542 | 0.00336 | 0.00754 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 198 | 198 | -0.00046 | -0.00179 | 0.00086 | 0.4289 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | const_kelly05 | both | False | False | 821 | 130 | -0.00288 | -0.00593 | -0.00006 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | voltgt100 | both | False | False | 821 | 130 | -0.00278 | -0.00574 | 0.00006 | 0.9676 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | voltgt150 | both | False | False | 821 | 130 | -0.00326 | -0.00675 | -0.00001 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | voltgt200 | both | False | False | 821 | 130 | -0.00333 | -0.00687 | -0.00006 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 196 | 196 | 0.00010 | -0.00016 | 0.00040 | 0.4638 | 1.0000 | True |
| NCAAB | F2 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 196 | 196 | -0.00038 | -0.00110 | 0.00033 | 0.2693 | 1.0000 | True |
| NCAAB | F2 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 196 | 196 | -0.00045 | -0.00119 | 0.00029 | 0.2344 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | const_kelly05 | both | False | False | 2769 | 10 | -0.01325 | -0.02018 | -0.00755 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | voltgt100 | both | False | False | 2781 | 10 | -0.01345 | -0.02081 | -0.00793 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | voltgt150 | both | False | False | 2768 | 10 | -0.01360 | -0.02204 | -0.00709 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | voltgt200 | both | False | False | 2764 | 10 | -0.01308 | -0.02147 | -0.00636 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 12 | 12 | -0.00019 | -0.00096 | 0.00047 | 0.5786 | 1.0000 | True |
| NCAAB | F3 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 12 | 12 | -0.00035 | -0.00272 | 0.00139 | 0.7631 | 1.0000 | True |
| NCAAB | F3 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 12 | 12 | 0.00017 | -0.00234 | 0.00225 | 0.8479 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | const_kelly05 | both | False | False | 116 | 34 | -0.00246 | -0.00499 | -0.00069 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | voltgt100 | both | False | False | 116 | 34 | -0.00280 | -0.00514 | -0.00086 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | voltgt150 | both | False | False | 116 | 34 | -0.00340 | -0.00690 | -0.00091 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | voltgt200 | both | False | False | 116 | 34 | -0.00354 | -0.00730 | -0.00092 | 1.0000 | 1.0000 | True |
| NFL | F1 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 198 | 198 | -0.00034 | -0.00074 | 0.00001 | 0.0599 | 0.3942 | True |
| NFL | F1 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 198 | 198 | -0.00094 | -0.00192 | -0.00029 | 0.0100 | 0.0897 | True |
| NFL | F1 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 198 | 198 | -0.00108 | -0.00245 | -0.00031 | 0.0050 | 0.0482 | True |
| NFL | F2 | BANKROLL_LOGW | const_kelly05 | both | False | False | 182 | 38 | 0.00112 | -0.00103 | 0.00479 | 0.2693 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | voltgt100 | both | False | False | 182 | 38 | 0.00131 | -0.00130 | 0.00579 | 0.2718 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | voltgt150 | both | False | False | 182 | 38 | 0.00125 | -0.00153 | 0.00592 | 0.2668 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | voltgt200 | both | False | False | 182 | 38 | 0.00125 | -0.00153 | 0.00592 | 0.2668 | 1.0000 | True |
| NFL | F2 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 196 | 196 | 0.00019 | -0.00041 | 0.00104 | 0.6334 | 1.0000 | True |
| NFL | F2 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 196 | 196 | 0.00013 | -0.00047 | 0.00105 | 0.7731 | 1.0000 | True |
| NFL | F2 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 196 | 196 | 0.00014 | -0.00052 | 0.00108 | 0.7731 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | const_kelly05 | both | False | False | 53 | 36 | -0.00001 | -0.00084 | 0.00070 | 0.5287 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | voltgt100 | both | False | False | 53 | 36 | -0.00003 | -0.00129 | 0.00097 | 0.5436 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | voltgt150 | both | False | False | 53 | 36 | -0.00002 | -0.00129 | 0.00104 | 0.5337 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | voltgt200 | both | False | False | 53 | 36 | -0.00002 | -0.00129 | 0.00104 | 0.5337 | 1.0000 | True |
| NHL | F1 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 198 | 198 | -0.00003 | -0.00039 | 0.00034 | 0.9925 | 1.0000 | True |
| NHL | F1 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 198 | 198 | -0.00001 | -0.00045 | 0.00037 | 0.9077 | 1.0000 | True |
| NHL | F1 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 198 | 198 | -0.00001 | -0.00039 | 0.00036 | 0.9975 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | const_kelly05 | both | False | False | 233 | 84 | -0.00095 | -0.00197 | 0.00003 | 0.9651 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | voltgt100 | both | False | False | 233 | 84 | -0.00115 | -0.00252 | 0.00022 | 0.9327 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | voltgt150 | both | False | False | 233 | 84 | -0.00145 | -0.00301 | 0.00005 | 0.9601 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | voltgt200 | both | False | False | 233 | 84 | -0.00145 | -0.00302 | 0.00005 | 0.9601 | 1.0000 | True |
| NHL | F2 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 196 | 196 | -0.00020 | -0.00064 | 0.00022 | 0.2993 | 1.0000 | True |
| NHL | F2 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 196 | 196 | -0.00049 | -0.00106 | -0.00001 | 0.0549 | 0.3677 | True |
| NHL | F2 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 196 | 196 | -0.00050 | -0.00111 | 0.00004 | 0.0748 | 0.4724 | True |
| NHL | F3 | BANKROLL_LOGW | const_kelly05 | both | False | False | 585 | 6 | -0.02129 | -0.03745 | -0.00674 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | voltgt100 | both | False | False | 585 | 6 | -0.01932 | -0.03336 | -0.00577 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | voltgt150 | both | False | False | 585 | 6 | -0.02067 | -0.03477 | -0.00665 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | voltgt200 | both | False | False | 585 | 6 | -0.02357 | -0.03955 | -0.00742 | 1.0000 | 1.0000 | True |
| NHL | F3 | VOLTARGET_DIFF | voltgt100_minus_const | both | False | False | 12 | 12 | 0.00197 | -0.00141 | 0.00507 | 0.2494 | 1.0000 | True |
| NHL | F3 | VOLTARGET_DIFF | voltgt150_minus_const | both | False | False | 12 | 12 | 0.00062 | -0.00195 | 0.00294 | 0.6633 | 1.0000 | True |
| NHL | F3 | VOLTARGET_DIFF | voltgt200_minus_const | both | False | False | 12 | 12 | -0.00228 | -0.00485 | 0.00020 | 0.0948 | 0.5569 | True |

Vol-target EWMA summaries recorded for 9 fold x target cells (full per-date multipliers in JSON `vol_target_info`).

### N6_near_miss_inverse

Near-miss rungs and inverse side: main vs near-miss role calibration, line-inversion monotonicity fade, exact inverse check, paired near-minus-main hit/gap diffs, and walk-forward phat Kelly by role/side.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | inv_gt0_fixed2 | fade | True | True | 1408 | 55 | -0.00469 | -0.01054 | 0.00045 | 0.9676 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | inv_gt2_fixed2 | fade | True | True | 316 | 49 | -0.00844 | -0.01738 | 0.00120 | 0.9377 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | main_both_kelly | both | False | False | 26 | 18 | -0.00008 | -0.00042 | 0.00019 | 0.7382 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | main_yes_kelly | yes | False | False | 23 | 15 | -0.00018 | -0.00049 | 0.00007 | 0.9077 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | near_both_kelly | both | True | False | 48 | 24 | -0.00006 | -0.00040 | 0.00027 | 0.6209 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | near_miss_no_kelly | no | True | True | 37 | 21 | 0.00008 | -0.00021 | 0.00041 | 0.3067 | 1.0000 | True |
| ALL | F1 | EXACT_INVERSE | ALL01-99 | both | False | True | 54183 | 198 | -0.10106 | n/a | n/a | n/a | n/a | False |
| ALL | F1 | NM_INVERSE_DIFF | near_minus_main_kelly | both | True | False | 198 | 198 | 0.00003 | -0.00030 | 0.00045 | 0.8728 | 1.0000 | True |
| ALL | F1 | PAIRED_GAP_DIFF | ALL01-99 | yes | True | False | 12654 | 186 | 0.00437 | -0.00288 | 0.01130 | 0.2394 | 1.0000 | True |
| ALL | F1 | PAIRED_GAP_DIFF | ALL01-99 | no | True | True | 12654 | 186 | -0.00975 | -0.01740 | -0.00223 | 0.0050 | 0.0482 | True |
| ALL | F1 | PAIRED_HIT_DIFF | ALL01-99 | yes | True | False | 12654 | 186 | 0.02459 | 0.01421 | 0.03635 | 0.0050 | 0.0482 | True |
| ALL | F1 | PAIRED_HIT_DIFF | ALL01-99 | no | True | True | 12654 | 186 | -0.02459 | -0.03641 | -0.01470 | 0.0050 | 0.0482 | True |
| ALL | F1 | TAKER_ROI | ALL01-99 | yes | False | False | 5759 | 186 | -0.12125 | -0.15211 | -0.09357 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | ALL01-99 | yes | True | False | 6895 | 186 | -0.10713 | -0.14474 | -0.07306 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | ALL01-99 | no | False | True | 5759 | 186 | -0.07137 | -0.09592 | -0.04530 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | ALL01-99 | no | True | True | 6895 | 186 | -0.08991 | -0.11995 | -0.05758 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | inv_gt0_fade | fade | True | True | 1408 | 55 | -0.04549 | -0.09007 | -0.00220 | 0.9825 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | inv_gt2_fade | fade | True | True | 316 | 49 | -0.11570 | -0.20242 | -0.02210 | 0.9950 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | inv_gt0_fixed2 | fade | True | True | 1267 | 48 | -0.00765 | -0.01442 | -0.00117 | 0.9900 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | inv_gt2_fixed2 | fade | True | True | 178 | 40 | -0.00182 | -0.01010 | 0.00571 | 0.6933 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | main_both_kelly | both | False | False | 93 | 56 | -0.00037 | -0.00087 | 0.00007 | 0.9401 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | main_yes_kelly | yes | False | False | 91 | 55 | -0.00032 | -0.00076 | 0.00010 | 0.9177 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | near_both_kelly | both | True | False | 128 | 64 | -0.00042 | -0.00113 | 0.00032 | 0.8728 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | near_miss_no_kelly | no | True | True | 80 | 53 | -0.00041 | -0.00096 | 0.00009 | 0.9401 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | near_miss_yes_kelly | yes | True | False | 48 | 28 | -0.00001 | -0.00046 | 0.00048 | 0.5436 | 1.0000 | True |
| ALL | F2 | EXACT_INVERSE | ALL01-99 | both | False | True | 54626 | 196 | -0.11762 | n/a | n/a | n/a | n/a | False |
| ALL | F2 | NM_INVERSE_DIFF | near_minus_main_kelly | both | True | False | 196 | 196 | -0.00005 | -0.00089 | 0.00077 | 0.9676 | 1.0000 | True |
| ALL | F2 | PAIRED_GAP_DIFF | ALL01-99 | yes | True | False | 10743 | 182 | 0.00610 | -0.00098 | 0.01371 | 0.0948 | 0.5569 | True |
| ALL | F2 | PAIRED_GAP_DIFF | ALL01-99 | no | True | True | 10743 | 182 | -0.00801 | -0.01547 | -0.00072 | 0.0249 | 0.1905 | True |
| ALL | F2 | PAIRED_HIT_DIFF | ALL01-99 | yes | True | False | 10743 | 182 | 0.05279 | 0.04341 | 0.06676 | 0.0050 | 0.0482 | True |
| ALL | F2 | PAIRED_HIT_DIFF | ALL01-99 | no | True | True | 10743 | 182 | -0.05279 | -0.06714 | -0.04248 | 0.0050 | 0.0482 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | yes | False | False | 4821 | 182 | -0.16169 | -0.18791 | -0.13796 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | yes | True | False | 5922 | 182 | -0.13667 | -0.15746 | -0.11308 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | no | False | True | 4821 | 182 | -0.04122 | -0.06483 | -0.02339 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | no | True | True | 5922 | 182 | -0.05850 | -0.08478 | -0.03636 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | inv_gt0_fade | fade | True | True | 1267 | 48 | -0.02856 | -0.07289 | 0.00864 | 0.9152 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | inv_gt2_fade | fade | True | True | 178 | 40 | -0.01317 | -0.14013 | 0.10858 | 0.5686 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | main_both_kelly | both | False | False | 2439 | 12 | -0.02032 | -0.04290 | -0.00714 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | main_no_kelly | no | False | True | 1419 | 12 | -0.00766 | -0.01988 | 0.00595 | 0.8653 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | main_yes_kelly | yes | False | False | 1056 | 12 | -0.01803 | -0.05318 | 0.00515 | 0.8978 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | near_both_kelly | both | True | False | 3291 | 12 | -0.01657 | -0.02017 | -0.01299 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | near_miss_no_kelly | no | True | True | 1683 | 12 | -0.00666 | -0.01537 | 0.00230 | 0.9451 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | near_miss_yes_kelly | yes | True | False | 1890 | 12 | -0.02052 | -0.02948 | -0.01076 | 1.0000 | 1.0000 | True |
| ALL | F3 | EXACT_INVERSE | ALL01-99 | both | False | True | 28708 | 21 | -0.06229 | n/a | n/a | n/a | n/a | False |
| ALL | F3 | NM_INVERSE_DIFF | near_minus_main_kelly | both | True | False | 12 | 12 | 0.00376 | -0.01039 | 0.02489 | 0.7531 | 1.0000 | True |
| ALL | F3 | PAIRED_GAP_DIFF | ALL01-99 | yes | True | False | 17615 | 21 | 0.00116 | -0.00963 | 0.00902 | 0.8579 | 1.0000 | True |
| ALL | F3 | PAIRED_GAP_DIFF | ALL01-99 | no | True | True | 17615 | 21 | -0.00315 | -0.01155 | 0.00684 | 0.5935 | 1.0000 | True |
| ALL | F3 | PAIRED_HIT_DIFF | ALL01-99 | yes | True | False | 17615 | 21 | -0.01464 | -0.02438 | -0.00397 | 0.0050 | 0.0482 | True |
| ALL | F3 | PAIRED_HIT_DIFF | ALL01-99 | no | True | True | 17615 | 21 | 0.01464 | 0.00299 | 0.02625 | 0.0100 | 0.0897 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | yes | False | False | 7034 | 21 | -0.08784 | -0.11775 | -0.04881 | 1.0000 | 1.0000 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | yes | True | False | 10581 | 21 | -0.10357 | -0.14147 | -0.07058 | 1.0000 | 1.0000 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | no | False | True | 7034 | 21 | -0.05798 | -0.08289 | -0.03761 | 1.0000 | 1.0000 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | no | True | True | 10581 | 21 | -0.06406 | -0.09080 | -0.03773 | 1.0000 | 1.0000 | True |
| NBA | F1 | TAKER_ROI | ALL01-99 | yes | False | False | 1300 | 157 | -0.14544 | -0.18921 | -0.09459 | 1.0000 | 1.0000 | True |
| NBA | F1 | TAKER_ROI | ALL01-99 | yes | True | False | 1300 | 157 | -0.11030 | -0.15334 | -0.06418 | 1.0000 | 1.0000 | True |
| NBA | F1 | TAKER_ROI | ALL01-99 | no | False | True | 1300 | 157 | -0.05595 | -0.09835 | -0.00471 | 0.9950 | 1.0000 | True |
| NBA | F1 | TAKER_ROI | ALL01-99 | no | True | True | 1300 | 157 | -0.07911 | -0.13418 | -0.03253 | 1.0000 | 1.0000 | True |
| NBA | F2 | TAKER_ROI | ALL01-99 | yes | False | False | 934 | 152 | -0.19536 | -0.26002 | -0.12578 | 1.0000 | 1.0000 | True |
| NBA | F2 | TAKER_ROI | ALL01-99 | yes | True | False | 934 | 152 | -0.12753 | -0.17988 | -0.06954 | 1.0000 | 1.0000 | True |
| NBA | F2 | TAKER_ROI | ALL01-99 | no | False | True | 934 | 152 | -0.01825 | -0.06841 | 0.03543 | 0.7830 | 1.0000 | True |
| NBA | F2 | TAKER_ROI | ALL01-99 | no | True | True | 934 | 152 | -0.06104 | -0.12461 | 0.00722 | 0.9726 | 1.0000 | True |
| NBA | F3 | TAKER_ROI | ALL01-99 | yes | False | False | 4862 | 18 | -0.09105 | -0.12889 | -0.04986 | 1.0000 | 1.0000 | True |
| NBA | F3 | TAKER_ROI | ALL01-99 | yes | True | False | 7452 | 18 | -0.10101 | -0.14279 | -0.05904 | 1.0000 | 1.0000 | True |
| NBA | F3 | TAKER_ROI | ALL01-99 | no | False | True | 4862 | 18 | -0.06195 | -0.08876 | -0.03641 | 1.0000 | 1.0000 | True |
| NBA | F3 | TAKER_ROI | ALL01-99 | no | True | True | 7452 | 18 | -0.07015 | -0.10385 | -0.03760 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | TAKER_ROI | ALL01-99 | yes | False | False | 1838 | 19 | -0.09252 | -0.15140 | -0.03374 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | TAKER_ROI | ALL01-99 | yes | True | False | 2771 | 19 | -0.10878 | -0.17652 | -0.02469 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | TAKER_ROI | ALL01-99 | no | False | True | 1838 | 19 | -0.04193 | -0.08457 | -0.00872 | 0.9925 | 1.0000 | True |
| NCAAB | F3 | TAKER_ROI | ALL01-99 | no | True | True | 2771 | 19 | -0.04993 | -0.10348 | -0.01292 | 1.0000 | 1.0000 | True |
| NFL | F1 | TAKER_ROI | ALL01-99 | yes | False | False | 4316 | 49 | -0.11020 | -0.14426 | -0.07125 | 1.0000 | 1.0000 | True |
| NFL | F1 | TAKER_ROI | ALL01-99 | yes | True | False | 5452 | 49 | -0.10609 | -0.14924 | -0.06572 | 1.0000 | 1.0000 | True |
| NFL | F1 | TAKER_ROI | ALL01-99 | no | False | True | 4316 | 49 | -0.07841 | -0.11628 | -0.03932 | 1.0000 | 1.0000 | True |
| NFL | F1 | TAKER_ROI | ALL01-99 | no | True | True | 5452 | 49 | -0.09312 | -0.13148 | -0.05731 | 1.0000 | 1.0000 | True |
| NFL | F2 | TAKER_ROI | ALL01-99 | yes | False | False | 3721 | 48 | -0.14901 | -0.17428 | -0.12200 | 1.0000 | 1.0000 | True |
| NFL | F2 | TAKER_ROI | ALL01-99 | yes | True | False | 4822 | 48 | -0.14033 | -0.16645 | -0.11072 | 1.0000 | 1.0000 | True |
| NFL | F2 | TAKER_ROI | ALL01-99 | no | False | True | 3721 | 48 | -0.04829 | -0.07530 | -0.02118 | 1.0000 | 1.0000 | True |
| NFL | F2 | TAKER_ROI | ALL01-99 | no | True | True | 4822 | 48 | -0.05607 | -0.08450 | -0.03250 | 1.0000 | 1.0000 | True |
| NHL | F1 | TAKER_ROI | ALL01-99 | yes | False | False | 143 | 72 | -0.23370 | -0.41786 | -0.03114 | 0.9950 | 1.0000 | True |
| NHL | F1 | TAKER_ROI | ALL01-99 | yes | True | False | 143 | 72 | -0.11812 | -0.24612 | 0.02632 | 0.9601 | 1.0000 | True |
| NHL | F1 | TAKER_ROI | ALL01-99 | no | False | True | 143 | 72 | 0.00165 | -0.13041 | 0.11922 | 0.4913 | 1.0000 | True |
| NHL | F1 | TAKER_ROI | ALL01-99 | no | True | True | 143 | 72 | -0.06607 | -0.26871 | 0.15704 | 0.7057 | 1.0000 | True |
| NHL | F2 | TAKER_ROI | ALL01-99 | yes | False | False | 166 | 72 | -0.25566 | -0.40026 | -0.10967 | 1.0000 | 1.0000 | True |
| NHL | F2 | TAKER_ROI | ALL01-99 | yes | True | False | 166 | 72 | -0.08120 | -0.18926 | 0.02361 | 0.9451 | 1.0000 | True |
| NHL | F2 | TAKER_ROI | ALL01-99 | no | False | True | 166 | 72 | -0.01108 | -0.10688 | 0.07160 | 0.6209 | 1.0000 | True |
| NHL | F2 | TAKER_ROI | ALL01-99 | no | True | True | 166 | 72 | -0.11435 | -0.29218 | 0.06470 | 0.8978 | 1.0000 | True |
| NHL | F3 | TAKER_ROI | ALL01-99 | yes | False | False | 334 | 15 | -0.01587 | -0.15354 | 0.17549 | 0.5561 | 1.0000 | True |
| NHL | F3 | TAKER_ROI | ALL01-99 | yes | True | False | 358 | 15 | -0.11605 | -0.38522 | 0.25507 | 0.7731 | 1.0000 | True |
| NHL | F3 | TAKER_ROI | ALL01-99 | no | False | True | 334 | 15 | -0.08855 | -0.17161 | -0.03175 | 0.9975 | 1.0000 | True |
| NHL | F3 | TAKER_ROI | ALL01-99 | no | True | True | 358 | 15 | -0.04585 | -0.11867 | 0.02114 | 0.9551 | 1.0000 | True |

Line-inversion monotonicity diagnostics (near-miss YES ask vs main YES ask):

| split | near pairs | dates | inv>0 | inv>2c | inv>5c | mean gap |
|---|---|---|---|---|---|---|
| F1 | 6895 | 186 | 0.2042 | 0.0458 | 0.0007 | -0.0845 |
| F2 | 5922 | 182 | 0.2139 | 0.0301 | 0.0008 | -0.0553 |
| F3 | 10581 | 21 | 0.0001 | 0.0000 | 0.0000 | -0.3399 |
| F3test | 6742 | 12 | 0.0000 | 0.0000 | 0.0000 | -0.3518 |

### N7_integer_dust_rounding

$1-integer contract dust rounding: allow_min_one=True vs False for fixed-2% and phat Kelly at $10/$25/$100/$1000 bankrolls.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 96 | 76 | -0.01177 | -0.01875 | -0.00427 | 0.9975 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 1133 | 198 | -0.01305 | -0.02055 | -0.00697 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 245 | 133 | -0.01600 | -0.02687 | -0.00540 | 0.9975 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 610 | 106 | -0.02690 | -0.03833 | -0.01631 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 1002 | 162 | -0.02488 | -0.03333 | -0.01667 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 406 | 89 | -0.02103 | -0.03394 | -0.00830 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 361 | 87 | -0.01298 | -0.01718 | -0.00857 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 757 | 140 | -0.02216 | -0.02896 | -0.01590 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly_nomin1_B025 | both | False | False | 169 | 55 | -0.00628 | -0.00966 | -0.00322 | 1.0000 | 1.0000 | True |
| ALL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 198 | 198 | -0.01177 | -0.02008 | -0.00408 | 0.0050 | 0.0482 | True |
| ALL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | -0.01308 | -0.02015 | -0.00596 | 0.0050 | 0.0482 | True |
| ALL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.01613 | -0.02633 | -0.00440 | 0.0150 | 0.1229 | True |
| ALL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | -0.01392 | -0.02367 | -0.00334 | 0.0150 | 0.1229 | True |
| ALL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 198 | 198 | -0.00272 | -0.00768 | 0.00170 | 0.2195 | 1.0000 | True |
| ALL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.01475 | -0.02667 | -0.00108 | 0.0449 | 0.3146 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 124 | 93 | -0.01243 | -0.01902 | -0.00587 | 0.9975 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 1688 | 196 | -0.01083 | -0.01763 | -0.00460 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 387 | 155 | -0.01705 | -0.02526 | -0.00874 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 1285 | 180 | -0.00318 | -0.00695 | 0.00142 | 0.9177 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 1349 | 180 | -0.00272 | -0.00687 | 0.00196 | 0.8803 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 858 | 180 | -0.00624 | -0.01489 | 0.00295 | 0.9052 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 656 | 154 | -0.00226 | -0.00598 | 0.00195 | 0.8728 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 1304 | 179 | -0.00270 | -0.00685 | 0.00203 | 0.8753 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly_nomin1_B025 | both | False | False | 180 | 94 | -0.00041 | -0.00327 | 0.00317 | 0.6160 | 1.0000 | True |
| ALL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 196 | 196 | -0.01243 | -0.01984 | -0.00326 | 0.0050 | 0.0482 | True |
| ALL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.01083 | -0.01734 | -0.00493 | 0.0100 | 0.0897 | True |
| ALL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.01705 | -0.02457 | -0.00852 | 0.0050 | 0.0482 | True |
| ALL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.00091 | -0.00292 | 0.00074 | 0.2893 | 1.0000 | True |
| ALL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 196 | 196 | -0.00002 | -0.00009 | 0.00003 | 0.4489 | 1.0000 | True |
| ALL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.00584 | -0.01435 | 0.00289 | 0.1845 | 0.9591 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 52 | 12 | -0.02028 | -0.05479 | 0.01352 | 0.8828 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 323 | 12 | 0.00025 | -0.01129 | 0.01210 | 0.4339 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 93 | 12 | -0.00724 | -0.02100 | 0.00746 | 0.8055 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 575 | 12 | -0.01485 | -0.02718 | 0.00069 | 0.9701 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 5159 | 12 | -0.01468 | -0.01889 | -0.01062 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 182 | 12 | -0.00990 | -0.03743 | 0.01898 | 0.7556 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 31 | 3 | -0.00057 | -0.00134 | 0.00000 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 1456 | 12 | -0.00606 | -0.01062 | -0.00179 | 1.0000 | 1.0000 | True |
| ALL | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 12 | 12 | -0.02028 | -0.05813 | 0.00713 | 0.1446 | 0.7950 | True |
| ALL | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | 0.00025 | -0.01199 | 0.01165 | 0.9875 | 1.0000 | True |
| ALL | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.00724 | -0.02121 | 0.00662 | 0.3441 | 1.0000 | True |
| ALL | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | -0.01428 | -0.02883 | 0.00143 | 0.0748 | 0.4724 | True |
| ALL | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 12 | 12 | -0.00863 | -0.01283 | -0.00508 | 0.0050 | 0.0482 | True |
| ALL | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.00990 | -0.03865 | 0.02145 | 0.5187 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 137 | 121 | -0.00710 | -0.01580 | 0.00187 | 0.9501 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 1164 | 161 | -0.01193 | -0.01733 | -0.00714 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 292 | 139 | -0.00974 | -0.01746 | -0.00241 | 0.9925 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 38 | 37 | -0.00088 | -0.00275 | 0.00082 | 0.8404 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 38 | 37 | -0.00094 | -0.00293 | 0.00094 | 0.8379 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 38 | 37 | -0.00104 | -0.00266 | 0.00043 | 0.9177 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 38 | 37 | -0.00088 | -0.00275 | 0.00082 | 0.8404 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 38 | 37 | -0.00094 | -0.00293 | 0.00094 | 0.8379 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly_nomin1_B025 | both | False | False | 26 | 26 | -0.00101 | -0.00240 | 0.00022 | 0.9501 | 1.0000 | True |
| NBA | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 198 | 198 | -0.00710 | -0.01495 | 0.00074 | 0.0798 | 0.4997 | True |
| NBA | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | -0.01193 | -0.01673 | -0.00646 | 0.0050 | 0.0482 | True |
| NBA | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.00974 | -0.01729 | -0.00359 | 0.0150 | 0.1229 | True |
| NBA | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.00003 | -0.00071 | 0.00077 | 0.9177 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 85 | 80 | -0.00534 | -0.01187 | 0.00181 | 0.9401 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 1164 | 157 | -0.01254 | -0.01826 | -0.00717 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 236 | 111 | -0.01012 | -0.01700 | -0.00210 | 0.9975 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 113 | 73 | 0.00002 | -0.00049 | 0.00053 | 0.5137 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 113 | 73 | 0.00003 | -0.00007 | 0.00013 | 0.3591 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 113 | 73 | 0.00009 | -0.00187 | 0.00206 | 0.5137 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 101 | 66 | 0.00004 | -0.00006 | 0.00013 | 0.2768 | 1.0000 | True |
| NBA | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 196 | 196 | -0.00534 | -0.01234 | 0.00208 | 0.1696 | 0.9060 | True |
| NBA | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.01254 | -0.01771 | -0.00755 | 0.0050 | 0.0482 | True |
| NBA | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.01012 | -0.01653 | -0.00313 | 0.0050 | 0.0482 | True |
| NBA | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | 0.00002 | -0.00045 | 0.00054 | 0.9825 | 1.0000 | True |
| NBA | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 196 | 196 | -0.00001 | -0.00003 | 0.00001 | 0.2943 | 1.0000 | True |
| NBA | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | 0.00009 | -0.00176 | 0.00216 | 0.9676 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 38 | 10 | 0.00579 | -0.02978 | 0.05171 | 0.3940 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 242 | 10 | -0.00657 | -0.01529 | 0.00279 | 0.9077 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 79 | 10 | -0.01077 | -0.02756 | 0.00796 | 0.8554 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 635 | 10 | -0.00578 | -0.01652 | 0.00336 | 0.9002 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 4086 | 10 | -0.01231 | -0.01793 | -0.00626 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 173 | 10 | -0.00326 | -0.03493 | 0.02020 | 0.6110 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 23 | 4 | -0.00088 | -0.00156 | -0.00020 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 1816 | 10 | -0.00512 | -0.00988 | -0.00011 | 0.9800 | 1.0000 | True |
| NBA | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 12 | 12 | 0.00579 | -0.02983 | 0.05110 | 0.8878 | 1.0000 | True |
| NBA | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | -0.00657 | -0.01679 | 0.00304 | 0.1945 | 0.9907 | True |
| NBA | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.01077 | -0.02908 | 0.00832 | 0.2594 | 1.0000 | True |
| NBA | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | -0.00490 | -0.01575 | 0.00527 | 0.3541 | 1.0000 | True |
| NBA | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 12 | 12 | -0.00719 | -0.01093 | -0.00352 | 0.0050 | 0.0482 | True |
| NBA | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.00326 | -0.02764 | 0.02544 | 0.7531 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 237 | 136 | -0.00730 | -0.01710 | 0.00127 | 0.9377 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 1737 | 149 | -0.00580 | -0.00926 | -0.00295 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 439 | 136 | -0.01186 | -0.01879 | -0.00609 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_nomin1_B0100 | both | False | False | 115 | 28 | -0.00043 | -0.00083 | -0.00006 | 0.9925 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 625 | 109 | -0.02822 | -0.03848 | -0.02019 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 866 | 128 | -0.02201 | -0.02857 | -0.01561 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 326 | 55 | -0.02043 | -0.02833 | -0.01273 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 369 | 83 | -0.01301 | -0.01779 | -0.00871 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 669 | 118 | -0.02040 | -0.02702 | -0.01393 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly_nomin1_B025 | both | False | False | 201 | 54 | -0.00600 | -0.00892 | -0.00298 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 198 | 198 | -0.00730 | -0.01650 | 0.00171 | 0.1347 | 0.7565 | True |
| NCAAB | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | -0.00537 | -0.00875 | -0.00208 | 0.0100 | 0.0897 | True |
| NCAAB | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.01199 | -0.01773 | -0.00588 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | -0.01521 | -0.02359 | -0.00668 | 0.0050 | 0.0482 | True |
| NCAAB | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 198 | 198 | -0.00161 | -0.00288 | -0.00044 | 0.0200 | 0.1555 | True |
| NCAAB | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.01443 | -0.02228 | -0.00744 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 115 | 69 | -0.01234 | -0.01836 | -0.00579 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 1330 | 145 | -0.00979 | -0.01374 | -0.00613 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 265 | 116 | -0.01682 | -0.02417 | -0.00853 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_nomin1_B0100 | both | False | False | 118 | 28 | -0.00064 | -0.00101 | -0.00030 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 765 | 130 | -0.00301 | -0.00596 | -0.00013 | 0.9776 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 821 | 130 | -0.00288 | -0.00593 | -0.00006 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 579 | 130 | -0.00246 | -0.00726 | 0.00257 | 0.8204 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 410 | 117 | -0.00291 | -0.00546 | -0.00044 | 0.9850 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 809 | 130 | -0.00288 | -0.00593 | -0.00006 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly_nomin1_B025 | both | False | False | 132 | 75 | -0.00086 | -0.00251 | 0.00085 | 0.8653 | 1.0000 | True |
| NCAAB | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 196 | 196 | -0.01227 | -0.01825 | -0.00542 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.00916 | -0.01304 | -0.00533 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.01669 | -0.02519 | -0.00927 | 0.0050 | 0.0482 | True |
| NCAAB | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.00010 | -0.00152 | 0.00117 | 0.9526 | 1.0000 | True |
| NCAAB | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 196 | 196 | 0.00000 | -0.00001 | 0.00003 | 0.6683 | 1.0000 | True |
| NCAAB | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.00160 | -0.00556 | 0.00290 | 0.5037 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 47 | 10 | -0.02634 | -0.05921 | 0.00348 | 0.9501 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 271 | 10 | 0.00233 | -0.00806 | 0.01303 | 0.3042 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 78 | 10 | -0.00893 | -0.02121 | 0.00309 | 0.8903 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 464 | 10 | -0.01403 | -0.02775 | 0.00188 | 0.9626 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 2769 | 10 | -0.01325 | -0.02018 | -0.00755 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 159 | 10 | -0.00537 | -0.02688 | 0.02205 | 0.6509 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 47 | 3 | -0.00202 | -0.00519 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 1535 | 10 | -0.01029 | -0.01742 | -0.00444 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 12 | 12 | -0.02634 | -0.05679 | 0.00209 | 0.0698 | 0.4483 | True |
| NCAAB | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | 0.00233 | -0.00823 | 0.01229 | 0.6384 | 1.0000 | True |
| NCAAB | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.00893 | -0.02071 | 0.00276 | 0.1496 | 0.8165 | True |
| NCAAB | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | -0.01201 | -0.02569 | 0.00303 | 0.0998 | 0.5818 | True |
| NCAAB | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 12 | 12 | -0.00296 | -0.00550 | -0.00087 | 0.0050 | 0.0482 | True |
| NCAAB | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.00537 | -0.02963 | 0.02270 | 0.6035 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 65 | 49 | -0.00219 | -0.00711 | 0.00323 | 0.7631 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 691 | 49 | -0.00313 | -0.00621 | 0.00045 | 0.9601 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 165 | 49 | -0.00222 | -0.00825 | 0.00330 | 0.7756 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 116 | 34 | -0.00224 | -0.00454 | -0.00056 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 116 | 34 | -0.00246 | -0.00499 | -0.00069 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 116 | 34 | -0.00208 | -0.00540 | 0.00084 | 0.9102 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 45 | 23 | -0.00240 | -0.00466 | -0.00079 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 109 | 33 | -0.00246 | -0.00499 | -0.00068 | 1.0000 | 1.0000 | True |
| NFL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 198 | 198 | -0.00219 | -0.00695 | 0.00238 | 0.4090 | 1.0000 | True |
| NFL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | -0.00313 | -0.00645 | -0.00007 | 0.0549 | 0.3677 | True |
| NFL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.00222 | -0.00725 | 0.00324 | 0.5087 | 1.0000 | True |
| NFL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | 0.00015 | -0.00040 | 0.00082 | 0.6234 | 1.0000 | True |
| NFL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 198 | 198 | -0.00000 | -0.00002 | 0.00001 | 0.6683 | 1.0000 | True |
| NFL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.00016 | -0.00245 | 0.00228 | 0.8828 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 105 | 48 | 0.00409 | -0.00021 | 0.00893 | 0.0324 | 0.2428 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 750 | 48 | -0.00136 | -0.00430 | 0.00170 | 0.7382 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 207 | 48 | 0.00189 | -0.00256 | 0.00660 | 0.1895 | 0.9784 | True |
| NFL | F2 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 182 | 38 | 0.00092 | -0.00117 | 0.00435 | 0.2993 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 182 | 38 | 0.00112 | -0.00103 | 0.00479 | 0.2693 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 178 | 38 | 0.00021 | -0.00304 | 0.00403 | 0.4963 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 93 | 33 | 0.00116 | -0.00095 | 0.00467 | 0.2843 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 174 | 38 | 0.00112 | -0.00103 | 0.00478 | 0.2693 | 1.0000 | True |
| NFL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 196 | 196 | 0.00409 | -0.00059 | 0.00875 | 0.0948 | 0.5569 | True |
| NFL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.00136 | -0.00451 | 0.00167 | 0.4339 | 1.0000 | True |
| NFL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | 0.00189 | -0.00350 | 0.00693 | 0.4389 | 1.0000 | True |
| NFL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.00023 | -0.00066 | 0.00021 | 0.2993 | 1.0000 | True |
| NFL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 196 | 196 | 0.00000 | -0.00001 | 0.00001 | 0.7431 | 1.0000 | True |
| NFL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.00079 | -0.00327 | 0.00127 | 0.5835 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 78 | 72 | -0.00499 | -0.01309 | 0.00321 | 0.8853 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 959 | 95 | -0.00522 | -0.00868 | -0.00207 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 179 | 95 | -0.00697 | -0.01407 | 0.00015 | 0.9701 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 53 | 36 | 0.00005 | -0.00059 | 0.00059 | 0.4564 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 53 | 36 | -0.00001 | -0.00084 | 0.00070 | 0.5287 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 53 | 36 | 0.00000 | -0.00125 | 0.00107 | 0.5062 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 43 | 30 | -0.00003 | -0.00067 | 0.00052 | 0.5561 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 53 | 36 | -0.00001 | -0.00084 | 0.00070 | 0.5287 | 1.0000 | True |
| NHL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 198 | 198 | -0.00499 | -0.01292 | 0.00315 | 0.2544 | 1.0000 | True |
| NHL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | -0.00520 | -0.00825 | -0.00209 | 0.0050 | 0.0482 | True |
| NHL | F1 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.00697 | -0.01427 | -0.00044 | 0.0399 | 0.2903 | True |
| NHL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 198 | 198 | 0.00008 | -0.00003 | 0.00019 | 0.1696 | 0.9060 | True |
| NHL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 198 | 198 | -0.00009 | -0.00136 | 0.00101 | 0.9327 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 29 | 26 | -0.00650 | -0.01108 | -0.00152 | 0.9925 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 1030 | 91 | -0.00536 | -0.00846 | -0.00202 | 0.9975 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 236 | 91 | -0.00415 | -0.00913 | 0.00130 | 0.9177 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 233 | 84 | -0.00136 | -0.00227 | -0.00046 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 233 | 84 | -0.00095 | -0.00197 | 0.00003 | 0.9651 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 205 | 84 | -0.00794 | -0.01593 | 0.00085 | 0.9526 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 133 | 73 | -0.00061 | -0.00148 | 0.00022 | 0.9027 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 223 | 84 | -0.00097 | -0.00198 | 0.00002 | 0.9701 | 1.0000 | True |
| NHL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 196 | 196 | -0.00650 | -0.01079 | -0.00232 | 0.0050 | 0.0482 | True |
| NHL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.00536 | -0.00838 | -0.00268 | 0.0050 | 0.0482 | True |
| NHL | F2 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.00415 | -0.00963 | 0.00049 | 0.1097 | 0.6303 | True |
| NHL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 196 | 196 | -0.00076 | -0.00128 | -0.00028 | 0.0050 | 0.0482 | True |
| NHL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 196 | 196 | 0.00001 | 0.00000 | 0.00003 | 0.0449 | 0.3146 | True |
| NHL | F2 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 196 | 196 | -0.00753 | -0.01698 | 0.00106 | 0.0948 | 0.5569 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_min1_B010 | both | False | False | 24 | 6 | -0.02566 | -0.06046 | 0.00834 | 0.9252 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_min1_B0100 | both | False | False | 256 | 6 | -0.00896 | -0.02306 | 0.00486 | 0.8778 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_min1_B025 | both | False | False | 66 | 6 | -0.00594 | -0.02410 | 0.01590 | 0.7107 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | kelly_min1_B0100 | both | False | False | 480 | 6 | -0.02551 | -0.04670 | -0.00729 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | kelly_min1_B01000 | both | False | False | 585 | 6 | -0.02129 | -0.03745 | -0.00674 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | kelly_min1_B025 | both | False | False | 171 | 6 | -0.03412 | -0.06852 | -0.00445 | 0.9900 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | kelly_nomin1_B0100 | both | False | False | 181 | 6 | -0.01340 | -0.02731 | -0.00229 | 0.9800 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | kelly_nomin1_B01000 | both | False | False | 530 | 6 | -0.02114 | -0.03710 | -0.00687 | 1.0000 | 1.0000 | True |
| NHL | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B010 | both | False | False | 12 | 12 | -0.02566 | -0.05883 | 0.00307 | 0.0948 | 0.5569 | True |
| NHL | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | -0.00891 | -0.02649 | 0.00338 | 0.2494 | 1.0000 | True |
| NHL | F3 | DUST_DIFF | fixed2_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.00594 | -0.02333 | 0.01294 | 0.5885 | 1.0000 | True |
| NHL | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B0100 | both | False | False | 12 | 12 | -0.01211 | -0.02448 | -0.00034 | 0.0549 | 0.3677 | True |
| NHL | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B01000 | both | False | False | 12 | 12 | -0.00015 | -0.00059 | 0.00007 | 0.2594 | 1.0000 | True |
| NHL | F3 | DUST_DIFF | kelly_min1_minus_nomin1_B025 | both | False | False | 12 | 12 | -0.03176 | -0.06707 | -0.00403 | 0.0249 | 0.1905 | True |

## 7. Intake audit-row coverage and refill positioning

- Prior study FBQ-FS-20261229-1702-0113 covered the 15 intake audit rows and left 0 certified edges. This refill does not repeat G1-G9 strategy cells; it tests seven new bankroll-Kelly compounding mechanisms against the same frozen real-ask splits.
- Audit rows relevant to these mechanisms: DISC-010 (venue halt risk -> N4 absorbing stop floor), FBQ-352 (drawdown policy -> N1/N2/N4), FBQ-378/485 (regime/shrinkage -> N3/N5), FBQ-709 (block-diagonal covariance -> N3), XRES-35 (bankruptcy/ensemble -> N2/N7), FBQ-317/711 (discrete bankroll compounding -> N1/N4/N7), FBQ-239 (cross-sport pooling is unchanged; not retested here).
- Near-miss lines and their inverse side are explicitly tested in N6 (role calibration, line-inversion fade, exact inverse check, paired near-minus-main hit/gap diffs, and role-split calibrated Kelly bankroll).

## 8. Multiple testing and canonical validation

- Ledger: `FBQ-FS-20261229-1819-0137_multiple_testing_ledger.csv` — 881 rows; formal strategy cells 764, calibration/diagnostic cells 33. BH and Holm q-values computed globally over formal strategy cells; every tested variant/cell is counted. 79 formal cells pass BH q <= 0.05 and 0 pass Holm; 0 certified (requires stat>0, CI_lo>0, q_bh<=0.05 and Holm<=0.05). BH-significant cells are mostly paired policy/skip/inversion checks that avoid negative-EV flow; none survives Holm.
- Frozen evaluator logged 9 variant-level representative slices to append-only `research/freebuff_runs/experiment_log.jsonl` (family `bankroll_kelly_compounding`, status discard, liquidity taker, fee standard, stake dollar).
- Blind recompute on headline baseline cell `B0_all_legs_flat1` (F3 full, all legs/sports): result=REPRO_OK_NO_EDGE (cli_rc=0, reproduction_ok=True). Claimed: {"headline_B0_all_legs_flat1_F3": {"n": 57416, "hit_rate": 0.5, "brier": 0.1315840619339557, "roi_post_fee": -0.08659462153134413}}.
- Disk hygiene: eval_preds.parquet and all temp/raw prediction dumps were deleted after logging/blind recompute (2 paths removed); no raw prediction dumps remain. Shared input parquets were not modified.

## 9. Leakage checks

- Cutoff 2026-12-26: max date used 2026-12-26; all dates <= cutoff True; F3 panel <= cutoff True.
- Historical sources real-vig only: ['book_contract', 'book_game_contract', 'gh029_nba']; translated_main_fair used=False; fair_eq_ask_rate yes/no = 0.0000 / 0.0000.
- Chronological folds: all=True; train/test gid overlap zero across folds=True.
  - F1: train ['T0'] max 2024-04-18 < test 2024-09-05..2025-04-17 (rows train=77,530 test=108,366; gid_overlap=0).
  - F2: train ['T0', 'F1'] max 2025-04-17 < test 2025-09-04..2026-04-16 (rows train=185,896 test=109,252; gid_overlap=0).
  - F3: train ['F3fit'] max 2026-12-11 < test 2026-12-12..2026-12-26 (rows train=22,518 test=34,898; gid_overlap=0).
- F3 coverage gate: {'n_snapshots': 621, 'matched_pregame_leg_rows': 1019232, 'n_et_dates': 21, 'date_min': '2026-12-03', 'date_max': '2026-12-26', 'f3_global_gate_15dates_23klegs': True}; panel {'legs': 28708, 'dates': 21, 'games': 946}.

## 10. Limitations and interpretation

- Historical prices are real-vig book consensus ask (no live bid series); F3 uses real Kalshi asks. No maker fill claim is made.
- F3 walk-forward fitted variants use 9 fit dates (<=2026-12-11) and 12 test dates (2026-12-12..2026-12-26); F3 full panel has 21 ET dates / 28,708 legs. F3 model_p is absent on 2026-12-19, so model_p variants use 11 active dates.
- N3 same-game rho is estimated as an outcome ICC from historical rungs and may differ by market type; N5 vol targeting uses prior-date outcomes only for its EWMA.
- Near-miss line-inversion events are rare in F3 real Kalshi asks (exchange rungs are almost monotone), so the F3 inversion fade cell is tiny/diagnostic.
- Post-fee returns at real asks are negative on all-leg streams; Kelly sizing at delta_p=0 correctly bets zero or minimal size; no positive calibrated edge survives.

## 11. Files

- Report: `research/freebuff_runs/FBQ-FS-20261229-1819-0137_bankroll_kelly_compounding.md`
- Compact JSON: `research/freebuff_runs/FBQ-FS-20261229-1819-0137_bankroll_kelly_compounding.json`
- Ledger: `research/freebuff_runs/FBQ-FS-20261229-1819-0137_multiple_testing_ledger.csv`
- Calibration: `research/freebuff_runs/FBQ-FS-20261229-1819-0137_calibration_summary.csv`
- Variant summary: `research/freebuff_runs/FBQ-FS-20261229-1819-0137_variant_summary.csv`
- Work scripts/inputs: `research/freebuff_runs/fbq_fs_20261229_1819_0137_bankroll_work/`

