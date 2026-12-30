# FBQ-FS-20261229-2011-0161 — bankroll_kelly_compounding walk-forward refill (ALL sports)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**
**Generated:** 2026-12-29  |  **Cutoff:** all data slate_date <= 2026-12-26  |  **Bootstrap B:** 400 (date cluster)  |  **Variants:** 9 (baselines + calibration + 6 new strategy groups)

Scope: hypothesis family `bankroll_kelly_compounding` (ALL sports; intake untested audit rows: 15; best variant so far: None; prior studies FBQ-FS-20261229-1702-0113 and FBQ-FS-20261229-1819-0137 left no certified edge). This refill predeclares NEW walk-forward variants not tested in those studies: fee-aware discrete integer Kelly optimisation (N8), continuous proportional drawdown throttle (N9), martingale / anti-martingale staking (N10), per-bet / slate risk-limit cap grid (N11), walk-forward logistic calibration with edge deadzone (N12), and near-miss adjacent-rung locked-pair dutchbook plus inverse-side line-inversion fade and role/side calibration (N13), plus baselines B0/B1 and OOS ask-band calibration (CAL). Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, `picks.py` untouched), no SQLite/DB opened, no credential reads, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line

- **Zero certified edges.** 779 ledger rows (624 formal strategy cells + 36 calibration/diagnostic cells) across 9 variants; **90 formal cells pass BH q <= 0.05** and **0 pass Holm**. 150 formal strategy cells had a positive point statistic; best positive cell: N11_risk_cap_grid NHL F3 capbet10_capslate10_minus_default stat=0.0141 (n=12, p=0.005, q=0.035).
- **Real-ask taker environment is negative-EV.** Flat-$1 post-fee all-leg ROI (B0): F1 -9.88% (n=108366); F2 -9.82% (n=109252); F3 -8.66% (n=57416). Every Kelly/fixed/bold policy sizes or abstains against this negative post-fee drift.
- **Fixed-2% baseline (B1, B0=$1000):** mean daily log wealth F1 -0.00996; F2 -0.01132; F3 -0.00507.
- **N8 fee-aware discrete integer Kelly:** int-minus-continuous full-Kelly daily log diff F1 int_minus_cont_B01000 0.00864 (p=0.070); F1 int_minus_cont_B0100 0.00837 (p=0.025); F2 int_minus_cont_B01000 -0.00072 (p=0.579); F2 int_minus_cont_B0100 -0.00136 (p=0.469); F3 int_minus_cont_B01000 -0.01926 (p=0.504); F3 int_minus_cont_B0100 -0.02234 (p=0.399); continuous and integer-Kelly paths both size only when calibrated edge clears exact fees; no cell certified.
- **N9 continuous drawdown throttle:** throttle-minus-base daily log diff F1 fixed2_throttlek2_minus_base 0.00421 (p=0.005); F1 fixed2_throttlek5_minus_base 0.00610 (p=0.005); F1 fixed2_throttlek10_minus_base 0.00692 (p=0.005); F1 kelly05_throttlek2_minus_base 0.00630 (p=0.010); F1 kelly05_throttlek5_minus_base 0.01190 (p=0.005); F2 fixed2_throttlek2_minus_base 0.00533 (p=0.005); F2 fixed2_throttlek5_minus_base 0.00703 (p=0.005); F2 fixed2_throttlek10_minus_base 0.00816 (p=0.005); F2 kelly05_throttlek2_minus_base 0.00081 (p=0.135); F2 kelly05_throttlek5_minus_base 0.00129 (p=0.165); F3 fixed2_throttlek2_minus_base 0.00138 (p=0.005); F3 fixed2_throttlek5_minus_base 0.00174 (p=0.005); F3 fixed2_throttlek10_minus_base 0.00186 (p=0.050); F3 kelly05_throttlek2_minus_base 0.00054 (p=0.299); F3 kelly05_throttlek5_minus_base 0.00129 (p=0.110); continuous proportional scaling only reduces exposure into negative-EV flow; no cell certified.
- **N10 martingale / anti-martingale:** fixed-2% mean daily log F1 martingale_x2_cap4 -0.03766; F1 martingale_x15_cap4 -0.02336; F1 antimartingale_x15_cap4 -0.01119; F1 antimartingale_x2_cap4 -0.01350; F2 martingale_x2_cap4 -0.02819; F2 martingale_x15_cap4 -0.02636; F2 antimartingale_x15_cap4 -0.01350; F2 antimartingale_x2_cap4 -0.01360; F3 martingale_x2_cap4 -0.02082; F3 martingale_x15_cap4 -0.01739; F3 antimartingale_x15_cap4 -0.00656; F3 antimartingale_x2_cap4 -0.00930; policy-minus-base diffs F1 martingale_x2_cap4_minus_base -0.02771 (p=0.005); F1 martingale_x15_cap4_minus_base -0.01340 (p=0.005); F1 antimartingale_x15_cap4_minus_base -0.00123 (p=0.020); F1 antimartingale_x2_cap4_minus_base -0.00354 (p=0.005); F2 martingale_x2_cap4_minus_base -0.01687 (p=0.010); F2 martingale_x15_cap4_minus_base -0.01504 (p=0.005); F2 antimartingale_x15_cap4_minus_base -0.00218 (p=0.015); F2 antimartingale_x2_cap4_minus_base -0.00228 (p=0.020); F3 martingale_x2_cap4_minus_base -0.01575 (p=0.005); F3 martingale_x15_cap4_minus_base -0.01232 (p=0.005); F3 antimartingale_x15_cap4_minus_base -0.00149 (p=0.200); F3 antimartingale_x2_cap4_minus_base -0.00423 (p=0.050); no cell certified.
- **N11 risk-limit cap grid:** cap-cell-minus-default daily log diff F1 capbet2_capslate10_minus_default 0.00593 (p=0.025); F1 capbet2_capslate25_minus_default 0.00182 (p=0.214); F1 capbet2_capslate50_minus_default -0.00106 (p=0.683); F1 capbet5_capslate10_minus_default 0.00507 (p=0.020); F1 capbet5_capslate50_minus_default -0.00174 (p=0.419); F1 capbet10_capslate10_minus_default 0.00507 (p=0.035); F1 capbet10_capslate25_minus_default 0.00005 (p=0.913); F1 capbet10_capslate50_minus_default -0.00174 (p=0.429); F2 capbet2_capslate10_minus_default 0.00088 (p=0.479); F2 capbet2_capslate25_minus_default 0.00043 (p=0.663); F2 capbet2_capslate50_minus_default 0.00043 (p=0.549); F2 capbet5_capslate10_minus_default 0.00102 (p=0.404); F2 capbet5_capslate50_minus_default -0.00058 (p=0.244); F2 capbet10_capslate10_minus_default 0.00123 (p=0.274); F2 capbet10_capslate25_minus_default 0.00009 (p=0.798); F2 capbet10_capslate50_minus_default -0.00055 (p=0.464); F3 capbet2_capslate10_minus_default 0.01007 (p=0.005); F3 capbet2_capslate25_minus_default -0.00240 (p=0.160); F3 capbet2_capslate50_minus_default -0.02119 (p=0.005); F3 capbet5_capslate10_minus_default 0.00966 (p=0.005); F3 capbet5_capslate50_minus_default -0.01591 (p=0.005); F3 capbet10_capslate10_minus_default 0.00991 (p=0.005); F3 capbet10_capslate25_minus_default 0.00066 (p=0.489); F3 capbet10_capslate50_minus_default -0.01153 (p=0.005); no cell certified.
- **N12 logistic calibration + deadzone:** pooled logistic beta F1=[-0.132269414279696, 0.9366428669958213, 77530] (n=77530); F2=[-0.13286653511130675, 0.9866426711713859, 185896] (n=185896); F3=[-0.07334766806130988, 1.0163117194435471, 22518] (n=22518); deadzone-minus-zero daily log diff F1 logit_dz001_minus_dz000 0.00002 (p=0.663); F1 logit_dz002_minus_dz000 0.00061 (p=0.005); F2 logit_dz001_minus_dz000 -0.00015 (p=0.783); F2 logit_dz002_minus_dz000 -0.00015 (p=0.708); F3 logit_dz001_minus_dz000 0.00000 (p=1.000); F3 logit_dz002_minus_dz000 0.00000 (p=1.000); selected flat-$1 ROI F1 logit_dz000 -77.51% (n=23); F1 logit_dz001 -100.00% (n=12); F1 logit_dz002 n/a (n=0); F2 logit_dz000 +203.74% (n=3); F2 logit_dz001 n/a (n=0); F2 logit_dz002 n/a (n=0); F3 logit_dz000 n/a (n=0); F3 logit_dz001 n/a (n=0); F3 logit_dz002 n/a (n=0); no cell certified.
- **N13 near-miss dutchbook + inverse side:** adjacent-rung locked-pair stats F1: n=6895, locked=1.0000, arb_rate=0.000000, min_cost=1.0400; F2: n=5922, locked=1.0000, arb_rate=0.000000, min_cost=1.0400; F3: n=10581, locked=1.0000, arb_rate=0.000000, min_cost=1.0300; F3test: n=6742, locked=1.0000, arb_rate=0.000000, min_cost=1.0300; pair mean profit F1 -0.10039 (p=1.000); F2 -0.09298 (p=1.000); F3 -0.04699 (p=1.000); role/side & inverse-fade flat-$1 ROI F1 fade nm=True inv_gt0_inverse_fade -4.55% (n=1408); F1 fade nm=True inv_gt2_inverse_fade -11.57% (n=316); F2 fade nm=True inv_gt0_inverse_fade -2.86% (n=1267); F2 fade nm=True inv_gt2_inverse_fade -1.32% (n=178); F3 fade nm=True inv_gt0_inverse_fade -100.00% (n=1); F1 yes nm=False ALL01-99 -12.13% (n=5759); F1 no nm=False ALL01-99 -7.14% (n=5759); F1 yes nm=True ALL01-99 -10.71% (n=6895); F1 no nm=True ALL01-99 -8.99% (n=6895); F2 yes nm=False ALL01-99 -16.17% (n=4821); F2 no nm=False ALL01-99 -4.12% (n=4821); F2 yes nm=True ALL01-99 -13.67% (n=5922); F2 no nm=True ALL01-99 -5.85% (n=5922); F3 yes nm=False ALL01-99 -8.78% (n=7034); F3 no nm=False ALL01-99 -5.80% (n=7034); F3 yes nm=True ALL01-99 -10.36% (n=10581); F3 no nm=True ALL01-99 -6.41% (n=10581); no cell certified.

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
| N10_martingale_antimartingale | 112 | 112 | 26 | False | NHL | F1 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | 0.0000 | 1.000 |
| N11_risk_cap_grid | 238 | 238 | 23 | False | NHL | F3 | CAPGRID_DIFF | capbet10_capslate10_minus_default | 0.0141 | 0.005 |
| N12_logistic_deadzone | 115 | 2 | 0 | False | ALL | F1 | BANKROLL_LOGW | logit_dz000 | -0.0006 | 1.000 |
| N13_nearmiss_dutchbook | 29 | 20 | 0 | False | ALL | F2 | TAKER_ROI | inv_gt2_inverse_fade | -0.0132 | 0.601 |
| N8_discrete_fee_kelly | 84 | 84 | 2 | False | ALL | F1 | INTKELLY_DIFF | int_minus_cont_B01000 | 0.0086 | 0.070 |
| N9_drawdown_throttle | 140 | 140 | 39 | False | ALL | F1 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | 0.0119 | 0.005 |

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
| ALL | F1 | BANKROLL_LOGW | fixed2 | 15125 | 198 | -0.00996 | -0.01215 | -0.00814 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2 | 12923 | 161 | -0.01009 | -0.01167 | -0.00847 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2 | 7225 | 49 | -0.00207 | -0.00281 | -0.00127 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2 | 13073 | 149 | -0.00667 | -0.00769 | -0.00565 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2 | 6016 | 95 | -0.00349 | -0.00413 | -0.00291 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2 | 13781 | 196 | -0.01132 | -0.01339 | -0.00912 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2 | 13046 | 157 | -0.00927 | -0.01100 | -0.00736 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2 | 6620 | 48 | -0.00315 | -0.00427 | -0.00217 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2 | 13156 | 145 | -0.00620 | -0.00737 | -0.00524 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2 | 6124 | 91 | -0.00351 | -0.00409 | -0.00288 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2 | 4658 | 21 | -0.00507 | -0.00983 | -0.00032 | 0.9800 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2 | 4395 | 18 | -0.00427 | -0.00653 | -0.00207 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2 | 4710 | 19 | -0.00499 | -0.00962 | -0.00085 | 0.9875 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2 | 3267 | 15 | -0.00598 | -0.00906 | -0.00291 | 1.0000 | 1.0000 | True |

## 6. New variants — detailed OOS results

### N8_discrete_fee_kelly

Fee-aware discrete integer Kelly optimisation: per-bet integer contracts maximising exact expected log utility with Kalshi fees vs continuous full Kelly 1.0, B0=$100/$1000.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 384 | 68 | -0.02761 | -0.03672 | -0.01869 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 594 | 100 | -0.03938 | -0.05098 | -0.02741 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 247 | 63 | -0.01924 | -0.02929 | -0.01037 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 382 | 81 | -0.03074 | -0.04287 | -0.02063 | 1.0000 | 1.0000 | True |
| ALL | F1 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 198 | 198 | 0.00837 | 0.00098 | 0.01678 | 0.0249 | 0.1353 | True |
| ALL | F1 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 198 | 198 | 0.00864 | -0.00047 | 0.01752 | 0.0698 | 0.3352 | True |
| ALL | F2 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 1292 | 180 | -0.00431 | -0.00875 | 0.00018 | 0.9651 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 1349 | 180 | -0.00454 | -0.00970 | 0.00029 | 0.9551 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 892 | 171 | -0.00567 | -0.01271 | 0.00184 | 0.9476 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 1017 | 180 | -0.00526 | -0.01237 | 0.00169 | 0.9077 | 1.0000 | True |
| ALL | F2 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 196 | 196 | -0.00136 | -0.00499 | 0.00259 | 0.4688 | 1.0000 | True |
| ALL | F2 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 196 | 196 | -0.00072 | -0.00351 | 0.00191 | 0.5786 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 576 | 12 | -0.01485 | -0.02982 | -0.00031 | 0.9850 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 5186 | 12 | -0.01586 | -0.02212 | -0.01079 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 83 | 12 | -0.03719 | -0.08786 | 0.02004 | 0.9177 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 80 | 12 | -0.03513 | -0.09127 | 0.03045 | 0.8728 | 1.0000 | True |
| ALL | F3 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 12 | 12 | -0.02234 | -0.07961 | 0.02962 | 0.3990 | 1.0000 | True |
| ALL | F3 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 12 | 12 | -0.01926 | -0.07993 | 0.03824 | 0.5037 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 38 | 37 | -0.00149 | -0.00504 | 0.00202 | 0.8080 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 38 | 37 | -0.00151 | -0.00521 | 0.00218 | 0.8005 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 38 | 37 | -0.00174 | -0.00587 | 0.00227 | 0.8105 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 38 | 37 | -0.00175 | -0.00599 | 0.00248 | 0.8005 | 1.0000 | True |
| NBA | F1 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 198 | 198 | -0.00025 | -0.00087 | 0.00060 | 0.5985 | 1.0000 | True |
| NBA | F1 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 198 | 198 | -0.00023 | -0.00085 | 0.00054 | 0.5337 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 113 | 73 | 0.00002 | -0.00048 | 0.00061 | 0.4913 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 113 | 73 | 0.00007 | -0.00017 | 0.00034 | 0.3092 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 101 | 67 | -0.00007 | -0.00108 | 0.00076 | 0.5486 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 113 | 73 | 0.00012 | -0.00105 | 0.00127 | 0.4464 | 1.0000 | True |
| NBA | F2 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 196 | 196 | -0.00009 | -0.00081 | 0.00060 | 0.8778 | 1.0000 | True |
| NBA | F2 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 196 | 196 | 0.00005 | -0.00087 | 0.00103 | 0.9377 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 637 | 10 | -0.00401 | -0.01599 | 0.00711 | 0.7032 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 4065 | 10 | -0.01207 | -0.02007 | -0.00396 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 75 | 10 | -0.01379 | -0.06107 | 0.03610 | 0.7357 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 70 | 10 | -0.00978 | -0.05668 | 0.04345 | 0.6833 | 1.0000 | True |
| NBA | F3 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 12 | 12 | -0.00978 | -0.06123 | 0.04281 | 0.7431 | 1.0000 | True |
| NBA | F3 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 12 | 12 | 0.00228 | -0.05171 | 0.04919 | 0.9526 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 359 | 58 | -0.02700 | -0.03643 | -0.01794 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 608 | 105 | -0.03853 | -0.05057 | -0.02757 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 222 | 49 | -0.01955 | -0.02887 | -0.01210 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 325 | 67 | -0.03042 | -0.04220 | -0.02108 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 198 | 198 | 0.00745 | 0.00057 | 0.01468 | 0.0299 | 0.1610 | True |
| NCAAB | F1 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 198 | 198 | 0.00810 | -0.00067 | 0.01695 | 0.0798 | 0.3772 | True |
| NCAAB | F2 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 782 | 130 | -0.00398 | -0.00743 | -0.00114 | 0.9975 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 821 | 130 | -0.00356 | -0.00708 | -0.00024 | 0.9900 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 569 | 127 | -0.00404 | -0.00836 | -0.00008 | 0.9776 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 598 | 130 | -0.00280 | -0.00735 | 0.00156 | 0.8903 | 1.0000 | True |
| NCAAB | F2 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 196 | 196 | -0.00005 | -0.00250 | 0.00211 | 0.9825 | 1.0000 | True |
| NCAAB | F2 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 196 | 196 | 0.00076 | -0.00118 | 0.00264 | 0.3791 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 480 | 10 | -0.01372 | -0.02839 | -0.00081 | 0.9800 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 2790 | 10 | -0.01375 | -0.02399 | -0.00689 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 70 | 10 | -0.09545 | -0.14638 | -0.04159 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 67 | 10 | -0.10904 | -0.17396 | -0.04597 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 12 | 12 | -0.08173 | -0.14146 | -0.02116 | 0.0050 | 0.0346 | True |
| NCAAB | F3 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 12 | 12 | -0.09529 | -0.16363 | -0.04236 | 0.0050 | 0.0346 | True |
| NFL | F1 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 116 | 34 | -0.00369 | -0.00742 | -0.00117 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 116 | 34 | -0.00385 | -0.00788 | -0.00119 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 99 | 31 | -0.00404 | -0.00827 | -0.00133 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 110 | 34 | -0.00393 | -0.00830 | -0.00084 | 0.9950 | 1.0000 | True |
| NFL | F1 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 198 | 198 | -0.00035 | -0.00106 | 0.00032 | 0.3242 | 1.0000 | True |
| NFL | F1 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 198 | 198 | -0.00008 | -0.00072 | 0.00071 | 0.7830 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 182 | 38 | 0.00120 | -0.00187 | 0.00572 | 0.3342 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 182 | 38 | 0.00124 | -0.00190 | 0.00581 | 0.3192 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 170 | 38 | 0.00047 | -0.00303 | 0.00517 | 0.4489 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 181 | 38 | 0.00091 | -0.00276 | 0.00588 | 0.3865 | 1.0000 | True |
| NFL | F2 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 196 | 196 | -0.00073 | -0.00156 | 0.00007 | 0.0948 | 0.4285 | True |
| NFL | F2 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 196 | 196 | -0.00032 | -0.00122 | 0.00054 | 0.5636 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 53 | 36 | -0.00013 | -0.00168 | 0.00137 | 0.5337 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 53 | 36 | -0.00005 | -0.00169 | 0.00151 | 0.4938 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 53 | 36 | 0.00006 | -0.00209 | 0.00204 | 0.4489 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 53 | 36 | -0.00010 | -0.00245 | 0.00193 | 0.5037 | 1.0000 | True |
| NHL | F1 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 198 | 198 | 0.00019 | -0.00056 | 0.00084 | 0.5586 | 1.0000 | True |
| NHL | F1 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 198 | 198 | -0.00004 | -0.00078 | 0.00057 | 0.9426 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 233 | 84 | -0.00187 | -0.00365 | -0.00026 | 0.9850 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 233 | 84 | -0.00202 | -0.00432 | -0.00005 | 0.9776 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 210 | 83 | -0.00307 | -0.00622 | -0.00050 | 0.9875 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 233 | 84 | -0.00352 | -0.00674 | -0.00046 | 0.9900 | 1.0000 | True |
| NHL | F2 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 196 | 196 | -0.00120 | -0.00257 | 0.00027 | 0.1147 | 0.4971 | True |
| NHL | F2 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 196 | 196 | -0.00150 | -0.00282 | -0.00033 | 0.0200 | 0.1132 | True |
| NHL | F3 | BANKROLL_LOGW | cont_kelly100_B0100 | both | False | False | 457 | 6 | -0.03551 | -0.06375 | -0.01064 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | cont_kelly100_B01000 | both | False | False | 585 | 6 | -0.03183 | -0.05424 | -0.00897 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | int_kelly100_B0100 | both | False | False | 40 | 6 | -0.03347 | -0.08309 | 0.00117 | 0.9601 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | int_kelly100_B01000 | both | False | False | 41 | 6 | -0.03049 | -0.08082 | 0.00242 | 0.9426 | 1.0000 | True |
| NHL | F3 | INTKELLY_DIFF | int_minus_cont_B0100 | both | False | False | 12 | 12 | 0.00204 | -0.03357 | 0.03164 | 0.8579 | 1.0000 | True |
| NHL | F3 | INTKELLY_DIFF | int_minus_cont_B01000 | both | False | False | 12 | 12 | 0.00134 | -0.03832 | 0.03050 | 0.8229 | 1.0000 | True |

Discrete fee-aware integer Kelly vs continuous full-Kelly terminals:

| fold/B0 | cont terminal | int terminal | cont pos | int pos | cont ROI staked | int ROI staked |
|---|---|---|---|---|---|---|
| F1_B01000 | 0.4109 | 2.2722 | 594 | 382 | -0.46329 | -0.37080 |
| F1_B0100 | 0.4228 | 2.2162 | 384 | 247 | -0.43564 | -0.43309 |
| F2_B01000 | 410.4783 | 356.5395 | 1349 | 1017 | -0.03651 | -0.03205 |
| F2_B0100 | 42.9411 | 32.8942 | 1292 | 892 | -0.03643 | -0.03910 |
| F3_B01000 | 826.6500 | 656.0600 | 5186 | 80 | -0.06370 | -0.15599 |
| F3_B0100 | 83.6800 | 64.0000 | 576 | 83 | -0.05843 | -0.16216 |

### N9_drawdown_throttle

Continuous proportional drawdown throttle: stake/cap scale 1/(1+k*dd_now) for k=2/5/10 on fixed-2% and k=2/5 on calibrated Kelly.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 7990 | 198 | -0.00304 | -0.00385 | -0.00222 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 11450 | 198 | -0.00575 | -0.00701 | -0.00456 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 9862 | 198 | -0.00386 | -0.00483 | -0.00298 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 994 | 162 | -0.01858 | -0.02373 | -0.01313 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 1015 | 162 | -0.01298 | -0.01660 | -0.00926 | 1.0000 | 1.0000 | True |
| ALL | F1 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 198 | 198 | 0.00692 | 0.00542 | 0.00851 | 0.0050 | 0.0346 | True |
| ALL | F1 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00421 | 0.00305 | 0.00541 | 0.0050 | 0.0346 | True |
| ALL | F1 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00610 | 0.00458 | 0.00742 | 0.0050 | 0.0346 | True |
| ALL | F1 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00630 | 0.00123 | 0.01197 | 0.0100 | 0.0629 | True |
| ALL | F1 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 198 | 198 | 0.01190 | 0.00623 | 0.01862 | 0.0050 | 0.0346 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 7219 | 196 | -0.00316 | -0.00398 | -0.00234 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 11139 | 196 | -0.00599 | -0.00728 | -0.00474 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 8812 | 196 | -0.00429 | -0.00527 | -0.00331 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 1349 | 180 | -0.00191 | -0.00521 | 0.00177 | 0.8454 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 1349 | 180 | -0.00143 | -0.00421 | 0.00169 | 0.8304 | 1.0000 | True |
| ALL | F2 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 196 | 196 | 0.00816 | 0.00637 | 0.01011 | 0.0050 | 0.0346 | True |
| ALL | F2 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00533 | 0.00408 | 0.00666 | 0.0050 | 0.0346 | True |
| ALL | F2 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00703 | 0.00537 | 0.00888 | 0.0050 | 0.0346 | True |
| ALL | F2 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00081 | -0.00015 | 0.00189 | 0.1347 | 0.5755 | True |
| ALL | F2 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00129 | -0.00040 | 0.00314 | 0.1646 | 0.6893 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 3345 | 21 | -0.00321 | -0.00692 | 0.00032 | 0.9576 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 4230 | 21 | -0.00369 | -0.00864 | 0.00111 | 0.9501 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 3835 | 21 | -0.00333 | -0.00778 | 0.00096 | 0.9426 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 4666 | 12 | -0.00785 | -0.01177 | -0.00459 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 4235 | 12 | -0.00710 | -0.01053 | -0.00425 | 1.0000 | 1.0000 | True |
| ALL | F3 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 21 | 21 | 0.00186 | 0.00010 | 0.00362 | 0.0499 | 0.2510 | True |
| ALL | F3 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 21 | 21 | 0.00138 | 0.00058 | 0.00223 | 0.0050 | 0.0346 | True |
| ALL | F3 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00174 | 0.00081 | 0.00287 | 0.0050 | 0.0346 | True |
| ALL | F3 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 21 | 21 | 0.00054 | -0.00053 | 0.00177 | 0.2993 | 1.0000 | True |
| ALL | F3 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00129 | -0.00013 | 0.00318 | 0.1097 | 0.4822 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 5972 | 161 | -0.00307 | -0.00374 | -0.00240 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 9852 | 161 | -0.00567 | -0.00651 | -0.00474 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 7855 | 161 | -0.00409 | -0.00481 | -0.00343 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 38 | 37 | -0.00091 | -0.00298 | 0.00122 | 0.8055 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 38 | 37 | -0.00081 | -0.00274 | 0.00108 | 0.8055 | 1.0000 | True |
| NBA | F1 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 198 | 198 | 0.00703 | 0.00576 | 0.00845 | 0.0050 | 0.0346 | True |
| NBA | F1 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00442 | 0.00340 | 0.00546 | 0.0050 | 0.0346 | True |
| NBA | F1 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00601 | 0.00477 | 0.00721 | 0.0050 | 0.0346 | True |
| NBA | F1 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00003 | -0.00001 | 0.00009 | 0.3441 | 1.0000 | True |
| NBA | F1 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00012 | -0.00019 | 0.00041 | 0.3691 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 6472 | 157 | -0.00290 | -0.00350 | -0.00219 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 10134 | 157 | -0.00522 | -0.00618 | -0.00411 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 8220 | 157 | -0.00369 | -0.00445 | -0.00283 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 196 | 196 | 0.00637 | 0.00486 | 0.00783 | 0.0050 | 0.0346 | True |
| NBA | F2 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00405 | 0.00315 | 0.00501 | 0.0050 | 0.0346 | True |
| NBA | F2 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00558 | 0.00432 | 0.00702 | 0.0050 | 0.0346 | True |
| NBA | F2 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 3489 | 18 | -0.00282 | -0.00489 | -0.00085 | 0.9900 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 4098 | 18 | -0.00369 | -0.00579 | -0.00142 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 3832 | 18 | -0.00301 | -0.00510 | -0.00088 | 0.9900 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 3760 | 10 | -0.00721 | -0.01116 | -0.00300 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 3472 | 10 | -0.00655 | -0.00990 | -0.00287 | 1.0000 | 1.0000 | True |
| NBA | F3 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 21 | 21 | 0.00145 | 0.00056 | 0.00237 | 0.0100 | 0.0629 | True |
| NBA | F3 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 21 | 21 | 0.00058 | 0.00019 | 0.00095 | 0.0100 | 0.0629 | True |
| NBA | F3 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00126 | 0.00051 | 0.00191 | 0.0050 | 0.0346 | True |
| NBA | F3 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 21 | 21 | -0.00017 | -0.00106 | 0.00050 | 0.7082 | 1.0000 | True |
| NBA | F3 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00048 | -0.00127 | 0.00186 | 0.6384 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 7350 | 149 | -0.00212 | -0.00262 | -0.00164 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 10243 | 149 | -0.00414 | -0.00483 | -0.00348 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 8703 | 149 | -0.00294 | -0.00356 | -0.00238 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 823 | 128 | -0.01752 | -0.02284 | -0.01244 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 821 | 128 | -0.01268 | -0.01638 | -0.00905 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 198 | 198 | 0.00454 | 0.00377 | 0.00538 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00252 | 0.00189 | 0.00312 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00373 | 0.00304 | 0.00444 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00449 | 0.00190 | 0.00758 | 0.0100 | 0.0629 | True |
| NCAAB | F1 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00933 | 0.00480 | 0.01355 | 0.0050 | 0.0346 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 6620 | 145 | -0.00220 | -0.00273 | -0.00172 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 10160 | 145 | -0.00389 | -0.00473 | -0.00314 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 8173 | 145 | -0.00290 | -0.00357 | -0.00227 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 821 | 130 | -0.00207 | -0.00434 | -0.00011 | 0.9751 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 821 | 130 | -0.00154 | -0.00346 | 0.00018 | 0.9551 | 1.0000 | True |
| NCAAB | F2 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 196 | 196 | 0.00400 | 0.00323 | 0.00483 | 0.0050 | 0.0346 | True |
| NCAAB | F2 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00231 | 0.00163 | 0.00292 | 0.0050 | 0.0346 | True |
| NCAAB | F2 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00330 | 0.00257 | 0.00411 | 0.0050 | 0.0346 | True |
| NCAAB | F2 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00081 | -0.00006 | 0.00188 | 0.0798 | 0.3772 | True |
| NCAAB | F2 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00134 | -0.00000 | 0.00274 | 0.0549 | 0.2717 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 3410 | 19 | -0.00321 | -0.00658 | -0.00022 | 0.9825 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 4283 | 19 | -0.00378 | -0.00764 | 0.00006 | 0.9701 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 3871 | 19 | -0.00354 | -0.00751 | 0.00011 | 0.9726 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 2669 | 10 | -0.00711 | -0.01171 | -0.00359 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 2561 | 10 | -0.00642 | -0.01089 | -0.00313 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 21 | 21 | 0.00177 | 0.00010 | 0.00363 | 0.0449 | 0.2334 | True |
| NCAAB | F3 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 21 | 21 | 0.00121 | 0.00037 | 0.00211 | 0.0050 | 0.0346 | True |
| NCAAB | F3 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00145 | 0.00004 | 0.00280 | 0.0499 | 0.2510 | True |
| NCAAB | F3 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 21 | 21 | 0.00047 | -0.00025 | 0.00134 | 0.2444 | 0.9713 | True |
| NCAAB | F3 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00115 | 0.00017 | 0.00238 | 0.0349 | 0.1831 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 4254 | 49 | -0.00126 | -0.00188 | -0.00067 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 5789 | 49 | -0.00200 | -0.00278 | -0.00122 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 4992 | 49 | -0.00161 | -0.00226 | -0.00099 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 116 | 34 | -0.00233 | -0.00494 | -0.00068 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 116 | 34 | -0.00204 | -0.00462 | -0.00053 | 1.0000 | 1.0000 | True |
| NFL | F1 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 198 | 198 | 0.00081 | 0.00005 | 0.00145 | 0.0249 | 0.1353 | True |
| NFL | F1 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00007 | -0.00037 | 0.00057 | 0.7631 | 1.0000 | True |
| NFL | F1 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00046 | -0.00007 | 0.00096 | 0.0948 | 0.4285 | True |
| NFL | F1 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00013 | -0.00000 | 0.00029 | 0.0948 | 0.4285 | True |
| NFL | F1 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00043 | 0.00012 | 0.00086 | 0.0050 | 0.0346 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 3296 | 48 | -0.00133 | -0.00206 | -0.00064 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 5219 | 48 | -0.00209 | -0.00305 | -0.00114 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 4031 | 48 | -0.00168 | -0.00258 | -0.00083 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 182 | 38 | 0.00112 | -0.00106 | 0.00465 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 182 | 38 | 0.00112 | -0.00106 | 0.00465 | 0.3042 | 1.0000 | True |
| NFL | F2 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 196 | 196 | 0.00182 | 0.00096 | 0.00275 | 0.0050 | 0.0346 | True |
| NFL | F2 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00107 | 0.00038 | 0.00172 | 0.0050 | 0.0346 | True |
| NFL | F2 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00148 | 0.00063 | 0.00229 | 0.0050 | 0.0346 | True |
| NFL | F2 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 4975 | 95 | -0.00175 | -0.00216 | -0.00137 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 5985 | 95 | -0.00249 | -0.00291 | -0.00206 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 5591 | 95 | -0.00213 | -0.00253 | -0.00177 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 53 | 36 | -0.00001 | -0.00081 | 0.00077 | 0.4788 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 53 | 36 | -0.00001 | -0.00080 | 0.00077 | 0.4788 | 1.0000 | True |
| NHL | F1 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 198 | 198 | 0.00174 | 0.00132 | 0.00217 | 0.0050 | 0.0346 | True |
| NHL | F1 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 198 | 198 | 0.00100 | 0.00069 | 0.00128 | 0.0050 | 0.0346 | True |
| NHL | F1 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00136 | 0.00098 | 0.00172 | 0.0050 | 0.0346 | True |
| NHL | F1 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 198 | 198 | -0.00000 | -0.00000 | 0.00000 | 0.4339 | 1.0000 | True |
| NHL | F1 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 198 | 198 | 0.00000 | -0.00001 | 0.00001 | 0.9576 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 4614 | 91 | -0.00210 | -0.00253 | -0.00164 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 6025 | 91 | -0.00273 | -0.00319 | -0.00225 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 5514 | 91 | -0.00221 | -0.00265 | -0.00177 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 196 | 196 | 0.00141 | 0.00097 | 0.00186 | 0.0050 | 0.0346 | True |
| NHL | F2 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00077 | 0.00049 | 0.00106 | 0.0050 | 0.0346 | True |
| NHL | F2 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00129 | 0.00090 | 0.00166 | 0.0050 | 0.0346 | True |
| NHL | F2 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_throttlek10 | both | False | False | 2973 | 15 | -0.00484 | -0.00764 | -0.00230 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_throttlek2 | both | False | False | 3198 | 15 | -0.00519 | -0.00833 | -0.00226 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | fixed2_throttlek5 | both | False | False | 3125 | 15 | -0.00479 | -0.00768 | -0.00214 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | kelly05_throttlek2 | both | False | False | 585 | 6 | -0.01080 | -0.01968 | -0.00331 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | kelly05_throttlek5 | both | False | False | 585 | 6 | -0.01016 | -0.01810 | -0.00334 | 1.0000 | 1.0000 | True |
| NHL | F3 | THROTTLE_DIFF | fixed2_throttlek10_minus_base | both | False | False | 21 | 21 | 0.00114 | 0.00037 | 0.00220 | 0.0050 | 0.0346 | True |
| NHL | F3 | THROTTLE_DIFF | fixed2_throttlek2_minus_base | both | False | False | 21 | 21 | 0.00079 | 0.00038 | 0.00124 | 0.0050 | 0.0346 | True |
| NHL | F3 | THROTTLE_DIFF | fixed2_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00118 | 0.00055 | 0.00186 | 0.0050 | 0.0346 | True |
| NHL | F3 | THROTTLE_DIFF | kelly05_throttlek2_minus_base | both | False | False | 21 | 21 | 0.00136 | 0.00025 | 0.00280 | 0.0050 | 0.0346 | True |
| NHL | F3 | THROTTLE_DIFF | kelly05_throttlek5_minus_base | both | False | False | 21 | 21 | 0.00201 | 0.00031 | 0.00418 | 0.0050 | 0.0346 | True |

### N10_martingale_antimartingale

Post-outcome stake multipliers on fixed-2%: martingale (double/1.5x after losing day) and anti-martingale (1.5x/2x after winning day), cap 4x, reset on opposite outcome.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 15765 | 198 | -0.01119 | -0.01365 | -0.00886 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 15821 | 198 | -0.01350 | -0.01685 | -0.01057 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 12550 | 198 | -0.02336 | -0.03253 | -0.01656 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 10981 | 167 | -0.03766 | -0.05234 | -0.02296 | 1.0000 | 1.0000 | True |
| ALL | F1 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.00123 | -0.00228 | -0.00009 | 0.0200 | 0.1132 | True |
| ALL | F1 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.00354 | -0.00573 | -0.00193 | 0.0050 | 0.0346 | True |
| ALL | F1 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.01340 | -0.02031 | -0.00618 | 0.0050 | 0.0346 | True |
| ALL | F1 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.02771 | -0.04487 | -0.01324 | 0.0050 | 0.0346 | True |
| ALL | F2 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 14319 | 196 | -0.01350 | -0.01662 | -0.01067 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 15080 | 196 | -0.01360 | -0.01618 | -0.01100 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 12001 | 196 | -0.02636 | -0.03390 | -0.01724 | 1.0000 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 11916 | 196 | -0.02819 | -0.04067 | -0.01609 | 1.0000 | 1.0000 | True |
| ALL | F2 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.00218 | -0.00456 | -0.00041 | 0.0150 | 0.0889 | True |
| ALL | F2 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.00228 | -0.00403 | -0.00048 | 0.0200 | 0.1132 | True |
| ALL | F2 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.01504 | -0.02372 | -0.00708 | 0.0050 | 0.0346 | True |
| ALL | F2 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.01687 | -0.02995 | -0.00605 | 0.0100 | 0.0629 | True |
| ALL | F3 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 6072 | 21 | -0.00656 | -0.01219 | -0.00141 | 0.9875 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 7307 | 21 | -0.00930 | -0.01683 | -0.00212 | 0.9975 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 11775 | 21 | -0.01739 | -0.02659 | -0.00713 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 13052 | 21 | -0.02082 | -0.03054 | -0.00924 | 1.0000 | 1.0000 | True |
| ALL | F3 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.00149 | -0.00407 | 0.00062 | 0.1995 | 0.8190 | True |
| ALL | F3 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.00423 | -0.00931 | -0.00021 | 0.0499 | 0.2510 | True |
| ALL | F3 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.01232 | -0.01902 | -0.00645 | 0.0050 | 0.0346 | True |
| ALL | F3 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.01575 | -0.02382 | -0.00722 | 0.0050 | 0.0346 | True |
| NBA | F1 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 13083 | 161 | -0.01067 | -0.01245 | -0.00898 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 13092 | 161 | -0.01161 | -0.01384 | -0.00956 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 13208 | 149 | -0.02924 | -0.03687 | -0.02021 | 1.0000 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 13116 | 120 | -0.03060 | -0.03909 | -0.02227 | 1.0000 | 1.0000 | True |
| NBA | F1 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.00057 | -0.00122 | 0.00007 | 0.0848 | 0.3978 | True |
| NBA | F1 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.00151 | -0.00307 | -0.00031 | 0.0150 | 0.0889 | True |
| NBA | F1 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.01914 | -0.02869 | -0.01100 | 0.0050 | 0.0346 | True |
| NBA | F1 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.02051 | -0.03000 | -0.01311 | 0.0050 | 0.0346 | True |
| NBA | F2 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 13390 | 157 | -0.01040 | -0.01244 | -0.00809 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 13976 | 157 | -0.01135 | -0.01367 | -0.00905 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 14329 | 157 | -0.02260 | -0.02850 | -0.01633 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 14194 | 157 | -0.02826 | -0.03648 | -0.01966 | 1.0000 | 1.0000 | True |
| NBA | F2 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.00113 | -0.00196 | -0.00039 | 0.0100 | 0.0629 | True |
| NBA | F2 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.00208 | -0.00343 | -0.00087 | 0.0050 | 0.0346 | True |
| NBA | F2 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.01333 | -0.01848 | -0.00871 | 0.0050 | 0.0346 | True |
| NBA | F2 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.01899 | -0.02624 | -0.01143 | 0.0050 | 0.0346 | True |
| NBA | F3 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 4758 | 18 | -0.00463 | -0.00698 | -0.00219 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 5046 | 18 | -0.00527 | -0.00776 | -0.00262 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 6887 | 18 | -0.00959 | -0.01640 | -0.00509 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 7906 | 18 | -0.01090 | -0.01689 | -0.00551 | 1.0000 | 1.0000 | True |
| NBA | F3 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.00036 | -0.00098 | 0.00038 | 0.3441 | 1.0000 | True |
| NBA | F3 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.00100 | -0.00229 | 0.00003 | 0.0698 | 0.3352 | True |
| NBA | F3 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.00532 | -0.01050 | -0.00160 | 0.0050 | 0.0346 | True |
| NBA | F3 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.00663 | -0.01199 | -0.00230 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 13519 | 149 | -0.00681 | -0.00785 | -0.00577 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 13603 | 149 | -0.00727 | -0.00834 | -0.00615 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 13232 | 149 | -0.01791 | -0.02306 | -0.01344 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 13356 | 149 | -0.01998 | -0.02571 | -0.01445 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.00015 | -0.00045 | 0.00012 | 0.3042 | 1.0000 | True |
| NCAAB | F1 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.00060 | -0.00111 | -0.00014 | 0.0150 | 0.0889 | True |
| NCAAB | F1 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.01125 | -0.01561 | -0.00718 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.01332 | -0.01802 | -0.00807 | 0.0050 | 0.0346 | True |
| NCAAB | F2 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 13495 | 145 | -0.00634 | -0.00746 | -0.00539 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 13766 | 145 | -0.00647 | -0.00769 | -0.00544 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 12410 | 145 | -0.02053 | -0.02550 | -0.01621 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 12211 | 145 | -0.02521 | -0.03161 | -0.01970 | 1.0000 | 1.0000 | True |
| NCAAB | F2 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.00014 | -0.00053 | 0.00021 | 0.4589 | 1.0000 | True |
| NCAAB | F2 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.00027 | -0.00073 | 0.00024 | 0.3292 | 1.0000 | True |
| NCAAB | F2 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.01433 | -0.01828 | -0.01044 | 0.0050 | 0.0346 | True |
| NCAAB | F2 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.01901 | -0.02482 | -0.01348 | 0.0050 | 0.0346 | True |
| NCAAB | F3 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 5786 | 19 | -0.00552 | -0.01014 | -0.00081 | 0.9900 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 6944 | 19 | -0.00883 | -0.01606 | -0.00153 | 0.9950 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 8251 | 19 | -0.01703 | -0.02592 | -0.00918 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 10944 | 19 | -0.02692 | -0.03676 | -0.01666 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.00053 | -0.00196 | 0.00099 | 0.4788 | 1.0000 | True |
| NCAAB | F3 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.00384 | -0.00941 | 0.00072 | 0.1097 | 0.4822 | True |
| NCAAB | F3 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.01204 | -0.01801 | -0.00657 | 0.0050 | 0.0346 | True |
| NCAAB | F3 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.02193 | -0.03137 | -0.01476 | 0.0050 | 0.0346 | True |
| NFL | F1 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 7444 | 49 | -0.00216 | -0.00292 | -0.00140 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 7661 | 49 | -0.00215 | -0.00293 | -0.00136 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 8305 | 49 | -0.00323 | -0.00449 | -0.00195 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 8239 | 49 | -0.00436 | -0.00636 | -0.00265 | 1.0000 | 1.0000 | True |
| NFL | F1 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.00009 | -0.00035 | 0.00012 | 0.5636 | 1.0000 | True |
| NFL | F1 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.00008 | -0.00030 | 0.00011 | 0.4838 | 1.0000 | True |
| NFL | F1 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.00116 | -0.00222 | -0.00034 | 0.0150 | 0.0889 | True |
| NFL | F1 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.00229 | -0.00404 | -0.00103 | 0.0050 | 0.0346 | True |
| NFL | F2 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 6623 | 48 | -0.00320 | -0.00431 | -0.00223 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 6611 | 48 | -0.00321 | -0.00433 | -0.00223 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 7687 | 48 | -0.00492 | -0.00681 | -0.00315 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 7959 | 48 | -0.00541 | -0.00745 | -0.00339 | 1.0000 | 1.0000 | True |
| NFL | F2 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.00005 | -0.00037 | 0.00014 | 0.8379 | 1.0000 | True |
| NFL | F2 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.00005 | -0.00035 | 0.00013 | 0.8329 | 1.0000 | True |
| NFL | F2 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.00176 | -0.00328 | -0.00049 | 0.0050 | 0.0346 | True |
| NFL | F2 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.00225 | -0.00389 | -0.00074 | 0.0050 | 0.0346 | True |
| NHL | F1 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 6016 | 95 | -0.00349 | -0.00413 | -0.00291 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 6016 | 95 | -0.00349 | -0.00413 | -0.00291 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 6016 | 95 | -0.00411 | -0.00505 | -0.00331 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 6016 | 95 | -0.00469 | -0.00596 | -0.00370 | 1.0000 | 1.0000 | True |
| NHL | F1 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 198 | 198 | -0.00062 | -0.00117 | -0.00020 | 0.0050 | 0.0346 | True |
| NHL | F1 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 198 | 198 | -0.00120 | -0.00202 | -0.00048 | 0.0050 | 0.0346 | True |
| NHL | F2 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 6124 | 91 | -0.00351 | -0.00409 | -0.00288 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 6124 | 91 | -0.00351 | -0.00409 | -0.00288 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 6124 | 91 | -0.00428 | -0.00506 | -0.00350 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 6123 | 91 | -0.00495 | -0.00603 | -0.00402 | 1.0000 | 1.0000 | True |
| NHL | F2 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 196 | 196 | -0.00077 | -0.00120 | -0.00037 | 0.0050 | 0.0346 | True |
| NHL | F2 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 196 | 196 | -0.00145 | -0.00220 | -0.00078 | 0.0050 | 0.0346 | True |
| NHL | F3 | BANKROLL_LOGW | antimartingale_x15_cap4 | both | False | False | 3414 | 15 | -0.00647 | -0.01034 | -0.00288 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | antimartingale_x2_cap4 | both | False | False | 3530 | 15 | -0.00749 | -0.01339 | -0.00284 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | martingale_x15_cap4 | both | False | False | 3646 | 15 | -0.00777 | -0.01230 | -0.00343 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | martingale_x2_cap4 | both | False | False | 3797 | 15 | -0.01069 | -0.01763 | -0.00368 | 0.9975 | 1.0000 | True |
| NHL | F3 | MARTINGALE_DIFF | antimartingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.00050 | -0.00186 | 0.00039 | 0.4489 | 1.0000 | True |
| NHL | F3 | MARTINGALE_DIFF | antimartingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.00151 | -0.00532 | 0.00067 | 0.5786 | 1.0000 | True |
| NHL | F3 | MARTINGALE_DIFF | martingale_x15_cap4_minus_base | both | False | False | 21 | 21 | -0.00179 | -0.00398 | -0.00004 | 0.0499 | 0.2510 | True |
| NHL | F3 | MARTINGALE_DIFF | martingale_x2_cap4_minus_base | both | False | False | 21 | 21 | -0.00471 | -0.01015 | 0.00003 | 0.0599 | 0.2941 | True |

### N11_risk_cap_grid

Risk-limit cap architecture grid on calibrated Kelly 0.5: per-bet cap 2/5/10% x slate cap 10/25/50%, paired vs default 5%/25%.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 997 | 162 | -0.01981 | -0.02523 | -0.01449 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 1010 | 162 | -0.02483 | -0.03484 | -0.01739 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 1042 | 162 | -0.02662 | -0.03892 | -0.01683 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 1011 | 162 | -0.01895 | -0.02417 | -0.01373 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 1039 | 162 | -0.02306 | -0.03057 | -0.01649 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 1071 | 162 | -0.02594 | -0.03530 | -0.01777 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 998 | 162 | -0.01981 | -0.02523 | -0.01449 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 1002 | 162 | -0.02488 | -0.03473 | -0.01763 | 1.0000 | 1.0000 | True |
| ALL | F1 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 1043 | 162 | -0.02662 | -0.03870 | -0.01702 | 1.0000 | 1.0000 | True |
| ALL | F1 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 198 | 198 | 0.00507 | 0.00039 | 0.00938 | 0.0349 | 0.1831 | True |
| ALL | F1 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 198 | 198 | 0.00005 | -0.00052 | 0.00080 | 0.9127 | 1.0000 | True |
| ALL | F1 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 198 | 198 | -0.00174 | -0.00592 | 0.00240 | 0.4289 | 1.0000 | True |
| ALL | F1 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 198 | 198 | 0.00593 | 0.00140 | 0.01052 | 0.0249 | 0.1353 | True |
| ALL | F1 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 198 | 198 | 0.00182 | -0.00103 | 0.00435 | 0.2145 | 0.8747 | True |
| ALL | F1 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 198 | 198 | -0.00106 | -0.00553 | 0.00250 | 0.6833 | 1.0000 | True |
| ALL | F1 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 198 | 198 | 0.00507 | 0.00076 | 0.00946 | 0.0200 | 0.1132 | True |
| ALL | F1 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 198 | 198 | -0.00174 | -0.00599 | 0.00217 | 0.4190 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 1349 | 180 | -0.00149 | -0.00398 | 0.00092 | 0.8803 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 1349 | 180 | -0.00263 | -0.00676 | 0.00135 | 0.8728 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 1349 | 180 | -0.00327 | -0.00831 | 0.00127 | 0.8928 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 1349 | 180 | -0.00184 | -0.00418 | 0.00019 | 0.9501 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 1349 | 180 | -0.00230 | -0.00514 | 0.00037 | 0.9476 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 1349 | 180 | -0.00230 | -0.00515 | 0.00038 | 0.9476 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 1349 | 180 | -0.00170 | -0.00422 | 0.00077 | 0.9127 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 1349 | 180 | -0.00272 | -0.00680 | 0.00139 | 0.8853 | 1.0000 | True |
| ALL | F2 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 1349 | 180 | -0.00330 | -0.00802 | 0.00125 | 0.9127 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 196 | 196 | 0.00123 | -0.00108 | 0.00321 | 0.2743 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 196 | 196 | 0.00009 | -0.00061 | 0.00071 | 0.7980 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 196 | 196 | -0.00055 | -0.00210 | 0.00051 | 0.4638 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 196 | 196 | 0.00088 | -0.00200 | 0.00358 | 0.4788 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 196 | 196 | 0.00043 | -0.00158 | 0.00204 | 0.6633 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 196 | 196 | 0.00043 | -0.00132 | 0.00217 | 0.5486 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 196 | 196 | 0.00102 | -0.00120 | 0.00317 | 0.4040 | 1.0000 | True |
| ALL | F2 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 196 | 196 | -0.00058 | -0.00176 | 0.00025 | 0.2444 | 0.9713 | True |
| ALL | F3 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 2395 | 12 | -0.00477 | -0.00766 | -0.00177 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 5117 | 12 | -0.01402 | -0.01879 | -0.00986 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 7474 | 12 | -0.02621 | -0.03612 | -0.01793 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 2539 | 12 | -0.00462 | -0.00763 | -0.00135 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 5254 | 12 | -0.01709 | -0.02420 | -0.01123 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 7342 | 12 | -0.03588 | -0.04805 | -0.02380 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 2431 | 12 | -0.00503 | -0.00755 | -0.00256 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 5159 | 12 | -0.01468 | -0.01928 | -0.01115 | 1.0000 | 1.0000 | True |
| ALL | F3 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 7516 | 12 | -0.03060 | -0.03906 | -0.02341 | 1.0000 | 1.0000 | True |
| ALL | F3 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 12 | 12 | 0.00991 | 0.00678 | 0.01345 | 0.0050 | 0.0346 | True |
| ALL | F3 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 12 | 12 | 0.00066 | -0.00101 | 0.00253 | 0.4888 | 1.0000 | True |
| ALL | F3 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 12 | 12 | -0.01153 | -0.01781 | -0.00463 | 0.0050 | 0.0346 | True |
| ALL | F3 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 12 | 12 | 0.01007 | 0.00739 | 0.01296 | 0.0050 | 0.0346 | True |
| ALL | F3 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 12 | 12 | -0.00240 | -0.00559 | 0.00093 | 0.1596 | 0.6729 | True |
| ALL | F3 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 12 | 12 | -0.02119 | -0.03054 | -0.01046 | 0.0050 | 0.0346 | True |
| ALL | F3 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 12 | 12 | 0.00966 | 0.00629 | 0.01327 | 0.0050 | 0.0346 | True |
| ALL | F3 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 12 | 12 | -0.01591 | -0.02091 | -0.01011 | 0.0050 | 0.0346 | True |
| NBA | F1 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 38 | 37 | -0.00094 | -0.00300 | 0.00121 | 0.8155 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 38 | 37 | -0.00094 | -0.00300 | 0.00121 | 0.8155 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 38 | 37 | -0.00094 | -0.00300 | 0.00121 | 0.8155 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 38 | 37 | -0.00053 | -0.00225 | 0.00118 | 0.7257 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 38 | 37 | -0.00053 | -0.00225 | 0.00118 | 0.7257 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 38 | 37 | -0.00053 | -0.00225 | 0.00118 | 0.7257 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 38 | 37 | -0.00094 | -0.00300 | 0.00121 | 0.8155 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 38 | 37 | -0.00094 | -0.00300 | 0.00121 | 0.8155 | 1.0000 | True |
| NBA | F1 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 38 | 37 | -0.00094 | -0.00300 | 0.00121 | 0.8155 | 1.0000 | True |
| NBA | F1 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 198 | 198 | 0.00041 | -0.00011 | 0.00089 | 0.1197 | 0.5151 | True |
| NBA | F1 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 198 | 198 | 0.00041 | -0.00004 | 0.00089 | 0.0898 | 0.4181 | True |
| NBA | F1 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 198 | 198 | 0.00041 | -0.00008 | 0.00090 | 0.0998 | 0.4478 | True |
| NBA | F1 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F1 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 113 | 73 | 0.00003 | -0.00008 | 0.00014 | 0.3367 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F2 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 2199 | 10 | -0.00512 | -0.00743 | -0.00250 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 4007 | 10 | -0.01260 | -0.01880 | -0.00644 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 5106 | 10 | -0.01825 | -0.03016 | -0.00700 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 2265 | 10 | -0.00423 | -0.00755 | -0.00072 | 0.9925 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 4027 | 10 | -0.01138 | -0.01975 | -0.00290 | 0.9975 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 5122 | 10 | -0.02121 | -0.04016 | -0.00277 | 0.9875 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 2234 | 10 | -0.00512 | -0.00741 | -0.00251 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 4086 | 10 | -0.01231 | -0.01867 | -0.00618 | 1.0000 | 1.0000 | True |
| NBA | F3 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 5165 | 10 | -0.01916 | -0.03169 | -0.00641 | 1.0000 | 1.0000 | True |
| NBA | F3 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 12 | 12 | 0.00719 | 0.00203 | 0.01135 | 0.0200 | 0.1132 | True |
| NBA | F3 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 12 | 12 | -0.00029 | -0.00162 | 0.00101 | 0.6983 | 1.0000 | True |
| NBA | F3 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 12 | 12 | -0.00594 | -0.01160 | -0.00090 | 0.0249 | 0.1353 | True |
| NBA | F3 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 12 | 12 | 0.00808 | 0.00340 | 0.01221 | 0.0050 | 0.0346 | True |
| NBA | F3 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 12 | 12 | 0.00093 | -0.00297 | 0.00532 | 0.7332 | 1.0000 | True |
| NBA | F3 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 12 | 12 | -0.00890 | -0.02432 | 0.00570 | 0.2394 | 0.9638 | True |
| NBA | F3 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 12 | 12 | 0.00718 | 0.00277 | 0.01156 | 0.0150 | 0.0889 | True |
| NBA | F3 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 12 | 12 | -0.00685 | -0.01335 | -0.00015 | 0.0549 | 0.2717 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 828 | 128 | -0.01753 | -0.02273 | -0.01259 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 866 | 128 | -0.02201 | -0.02941 | -0.01626 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 878 | 128 | -0.02208 | -0.02939 | -0.01624 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 825 | 128 | -0.01758 | -0.02284 | -0.01279 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 866 | 128 | -0.02217 | -0.02946 | -0.01636 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 878 | 128 | -0.02198 | -0.02896 | -0.01613 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 828 | 128 | -0.01753 | -0.02273 | -0.01259 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 866 | 128 | -0.02201 | -0.02941 | -0.01626 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 878 | 128 | -0.02208 | -0.02939 | -0.01624 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 198 | 198 | 0.00448 | 0.00169 | 0.00730 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 198 | 198 | -0.00007 | -0.00097 | 0.00087 | 0.8379 | 1.0000 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 198 | 198 | 0.00443 | 0.00210 | 0.00710 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 198 | 198 | -0.00016 | -0.00057 | 0.00024 | 0.4738 | 1.0000 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 198 | 198 | 0.00003 | -0.00083 | 0.00097 | 0.9776 | 1.0000 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 198 | 198 | 0.00448 | 0.00215 | 0.00723 | 0.0050 | 0.0346 | True |
| NCAAB | F1 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 198 | 198 | -0.00007 | -0.00088 | 0.00081 | 0.9127 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 821 | 130 | -0.00122 | -0.00320 | 0.00062 | 0.9002 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 821 | 130 | -0.00277 | -0.00591 | 0.00018 | 0.9676 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 821 | 130 | -0.00347 | -0.00739 | -0.00014 | 0.9800 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 821 | 130 | -0.00135 | -0.00280 | 0.00003 | 0.9726 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 821 | 130 | -0.00199 | -0.00374 | -0.00038 | 0.9925 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 821 | 130 | -0.00199 | -0.00378 | -0.00031 | 0.9950 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 821 | 130 | -0.00138 | -0.00327 | 0.00044 | 0.9426 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 821 | 130 | -0.00288 | -0.00572 | -0.00015 | 0.9825 | 1.0000 | True |
| NCAAB | F2 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 821 | 130 | -0.00352 | -0.00724 | -0.00053 | 0.9900 | 1.0000 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 196 | 196 | 0.00166 | 0.00049 | 0.00315 | 0.0150 | 0.0889 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 196 | 196 | 0.00011 | -0.00062 | 0.00063 | 0.7731 | 1.0000 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 196 | 196 | -0.00059 | -0.00197 | 0.00056 | 0.3741 | 1.0000 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 196 | 196 | 0.00153 | -0.00004 | 0.00324 | 0.0698 | 0.3352 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 196 | 196 | 0.00089 | -0.00074 | 0.00239 | 0.2594 | 1.0000 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 196 | 196 | 0.00089 | -0.00058 | 0.00258 | 0.3042 | 1.0000 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 196 | 196 | 0.00150 | 0.00044 | 0.00288 | 0.0100 | 0.0629 | True |
| NCAAB | F2 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 196 | 196 | -0.00064 | -0.00182 | 0.00018 | 0.2294 | 0.9296 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 1591 | 10 | -0.00371 | -0.00667 | -0.00114 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 2696 | 10 | -0.01128 | -0.01739 | -0.00611 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 3317 | 10 | -0.02185 | -0.03399 | -0.01177 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 1706 | 10 | -0.00382 | -0.00876 | -0.00016 | 0.9850 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 2771 | 10 | -0.01475 | -0.02640 | -0.00718 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 3314 | 10 | -0.02743 | -0.05189 | -0.01165 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 1630 | 10 | -0.00433 | -0.00848 | -0.00106 | 0.9975 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 2769 | 10 | -0.01325 | -0.02115 | -0.00782 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 3369 | 10 | -0.02557 | -0.04174 | -0.01390 | 1.0000 | 1.0000 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 12 | 12 | 0.00954 | 0.00569 | 0.01395 | 0.0050 | 0.0346 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 12 | 12 | 0.00197 | -0.00023 | 0.00479 | 0.0948 | 0.4285 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 12 | 12 | -0.00859 | -0.01470 | -0.00231 | 0.0249 | 0.1353 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 12 | 12 | 0.00943 | 0.00630 | 0.01270 | 0.0050 | 0.0346 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 12 | 12 | -0.00150 | -0.00551 | 0.00219 | 0.5087 | 1.0000 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 12 | 12 | -0.01418 | -0.03025 | -0.00261 | 0.0100 | 0.0629 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 12 | 12 | 0.00893 | 0.00537 | 0.01256 | 0.0050 | 0.0346 | True |
| NCAAB | F3 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 12 | 12 | -0.01232 | -0.01882 | -0.00583 | 0.0050 | 0.0346 | True |
| NFL | F1 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 116 | 34 | -0.00203 | -0.00370 | -0.00076 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 116 | 34 | -0.00246 | -0.00509 | -0.00075 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 116 | 34 | -0.00246 | -0.00509 | -0.00075 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 116 | 34 | -0.00152 | -0.00306 | -0.00050 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 116 | 34 | -0.00181 | -0.00403 | -0.00049 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 116 | 34 | -0.00181 | -0.00403 | -0.00049 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 116 | 34 | -0.00203 | -0.00370 | -0.00076 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 116 | 34 | -0.00246 | -0.00509 | -0.00075 | 1.0000 | 1.0000 | True |
| NFL | F1 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 116 | 34 | -0.00246 | -0.00509 | -0.00075 | 1.0000 | 1.0000 | True |
| NFL | F1 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 198 | 198 | 0.00043 | -0.00001 | 0.00133 | 0.3491 | 1.0000 | True |
| NFL | F1 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F1 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F1 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 198 | 198 | 0.00094 | 0.00016 | 0.00206 | 0.0050 | 0.0346 | True |
| NFL | F1 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 198 | 198 | 0.00065 | 0.00024 | 0.00118 | 0.0050 | 0.0346 | True |
| NFL | F1 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 198 | 198 | 0.00065 | 0.00023 | 0.00118 | 0.0050 | 0.0346 | True |
| NFL | F1 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 198 | 198 | 0.00043 | -0.00002 | 0.00132 | 0.3541 | 1.0000 | True |
| NFL | F1 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 182 | 38 | 0.00111 | -0.00106 | 0.00461 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 182 | 38 | 0.00112 | -0.00106 | 0.00465 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 182 | 38 | 0.00112 | -0.00106 | 0.00465 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 182 | 38 | 0.00060 | -0.00083 | 0.00267 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 182 | 38 | 0.00060 | -0.00083 | 0.00267 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 182 | 38 | 0.00060 | -0.00083 | 0.00267 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 182 | 38 | 0.00111 | -0.00106 | 0.00461 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 182 | 38 | 0.00112 | -0.00106 | 0.00465 | 0.3042 | 1.0000 | True |
| NFL | F2 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 182 | 38 | 0.00112 | -0.00106 | 0.00465 | 0.3042 | 1.0000 | True |
| NFL | F2 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 196 | 196 | -0.00001 | -0.00004 | 0.00000 | 0.1696 | 0.7054 | True |
| NFL | F2 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NFL | F2 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 196 | 196 | -0.00052 | -0.00244 | 0.00030 | 0.8030 | 1.0000 | True |
| NFL | F2 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 196 | 196 | -0.00052 | -0.00193 | 0.00035 | 0.7182 | 1.0000 | True |
| NFL | F2 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 196 | 196 | -0.00052 | -0.00200 | 0.00029 | 0.6983 | 1.0000 | True |
| NFL | F2 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 196 | 196 | -0.00001 | -0.00004 | 0.00000 | 0.1845 | 0.7626 | True |
| NFL | F2 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 53 | 36 | -0.00000 | -0.00081 | 0.00078 | 0.4788 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 53 | 36 | -0.00000 | -0.00081 | 0.00078 | 0.4788 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 53 | 36 | -0.00000 | -0.00081 | 0.00078 | 0.4788 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 53 | 36 | -0.00004 | -0.00084 | 0.00072 | 0.5037 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 53 | 36 | -0.00004 | -0.00084 | 0.00072 | 0.5037 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 53 | 36 | -0.00004 | -0.00084 | 0.00072 | 0.5037 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 53 | 36 | -0.00001 | -0.00081 | 0.00077 | 0.4788 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 53 | 36 | -0.00001 | -0.00081 | 0.00077 | 0.4788 | 1.0000 | True |
| NHL | F1 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 53 | 36 | -0.00001 | -0.00081 | 0.00077 | 0.4788 | 1.0000 | True |
| NHL | F1 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 198 | 198 | 0.00000 | -0.00000 | 0.00001 | 0.4239 | 1.0000 | True |
| NHL | F1 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 198 | 198 | 0.00000 | -0.00000 | 0.00001 | 0.4439 | 1.0000 | True |
| NHL | F1 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 198 | 198 | 0.00000 | -0.00000 | 0.00001 | 0.4788 | 1.0000 | True |
| NHL | F1 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 198 | 198 | -0.00003 | -0.00007 | 0.00001 | 0.1546 | 0.6563 | True |
| NHL | F1 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 198 | 198 | -0.00003 | -0.00007 | 0.00000 | 0.1097 | 0.4822 | True |
| NHL | F1 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 198 | 198 | -0.00003 | -0.00007 | 0.00001 | 0.1147 | 0.4971 | True |
| NHL | F1 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F1 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 198 | 198 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 233 | 84 | -0.00095 | -0.00207 | 0.00002 | 0.9676 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F2 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 196 | 196 | 0.00000 | 0.00000 | 0.00000 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet10_capslate10 | both | False | False | 585 | 6 | -0.00718 | -0.01205 | -0.00225 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet10_capslate25 | both | False | False | 585 | 6 | -0.01719 | -0.02902 | -0.00521 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet10_capslate50 | both | False | False | 585 | 6 | -0.03605 | -0.06132 | -0.01074 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet2_capslate10 | both | False | False | 585 | 6 | -0.01357 | -0.02305 | -0.00398 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet2_capslate25 | both | False | False | 585 | 6 | -0.03510 | -0.05980 | -0.01023 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet2_capslate50 | both | False | False | 585 | 6 | -0.07435 | -0.12700 | -0.02103 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet5_capslate10 | both | False | False | 585 | 6 | -0.00889 | -0.01490 | -0.00281 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet5_capslate25 | both | False | False | 585 | 6 | -0.02129 | -0.03619 | -0.00570 | 1.0000 | 1.0000 | True |
| NHL | F3 | BANKROLL_LOGW | capbet5_capslate50 | both | False | False | 585 | 6 | -0.04359 | -0.07451 | -0.01163 | 1.0000 | 1.0000 | True |
| NHL | F3 | CAPGRID_DIFF | capbet10_capslate10_minus_default | both | False | False | 12 | 12 | 0.01411 | 0.00479 | 0.02461 | 0.0050 | 0.0346 | True |
| NHL | F3 | CAPGRID_DIFF | capbet10_capslate25_minus_default | both | False | False | 12 | 12 | 0.00410 | 0.00082 | 0.00786 | 0.0349 | 0.1831 | True |
| NHL | F3 | CAPGRID_DIFF | capbet10_capslate50_minus_default | both | False | False | 12 | 12 | -0.01476 | -0.02655 | -0.00398 | 0.0050 | 0.0346 | True |
| NHL | F3 | CAPGRID_DIFF | capbet2_capslate10_minus_default | both | False | False | 12 | 12 | 0.00772 | 0.00237 | 0.01468 | 0.0050 | 0.0346 | True |
| NHL | F3 | CAPGRID_DIFF | capbet2_capslate25_minus_default | both | False | False | 12 | 12 | -0.01381 | -0.02432 | -0.00493 | 0.0050 | 0.0346 | True |
| NHL | F3 | CAPGRID_DIFF | capbet2_capslate50_minus_default | both | False | False | 12 | 12 | -0.05306 | -0.08861 | -0.01719 | 0.0100 | 0.0629 | True |
| NHL | F3 | CAPGRID_DIFF | capbet5_capslate10_minus_default | both | False | False | 12 | 12 | 0.01240 | 0.00418 | 0.02249 | 0.0050 | 0.0346 | True |
| NHL | F3 | CAPGRID_DIFF | capbet5_capslate50_minus_default | both | False | False | 12 | 12 | -0.02230 | -0.04063 | -0.00781 | 0.0050 | 0.0346 | True |

### N12_logistic_deadzone

Walk-forward per-sport + pooled logistic calibration of market ask (fit on strictly prior splits) with edge deadzone 0/1/2c and fractional Kelly 0.5, plus selected flat-$1 ROI.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | BANKROLL_LOGW | logit_dz000 | both | False | False | 23 | 11 | -0.00061 | -0.00128 | -0.00017 | 1.0000 | 1.0000 | True |
| ALL | F1 | MODEL_CALIBRATION | ALL01-99 | both | False | False | 108366 | 198 | 0.23973 | n/a | n/a | n/a | n/a | False |
| ALL | F2 | MODEL_CALIBRATION | ALL01-99 | both | False | False | 109252 | 196 | 0.24165 | n/a | n/a | n/a | n/a | False |
| ALL | F3 | MODEL_CALIBRATION | ALL01-99 | both | False | False | 34898 | 12 | 0.13212 | n/a | n/a | n/a | n/a | False |
| NFL | F1 | BANKROLL_LOGW | logit_dz000 | both | False | False | 23 | 11 | -0.00061 | -0.00128 | -0.00017 | 1.0000 | 1.0000 | True |

Walk-forward logistic calibration fits (strictly prior splits; pooled beta):

| fold | n train | n test | a | b | Brier ask | Brier logit | edge>0 rate |
|---|---|---|---|---|---|---|---|
| F1 | 77530 | 108366 | -0.1323 | 0.9366 | 0.24064 | 0.23973 | 0.0002 |
| F2 | 185896 | 109252 | -0.1329 | 0.9866 | 0.24259 | 0.24165 | 0.0000 |
| F3 | 22518 | 34898 | -0.0733 | 1.0163 | 0.13216 | 0.13212 | 0.0000 |

### N13_nearmiss_dutchbook

Near-miss adjacent-rung locked-pair dutchbook (YES higher-prob rung + NO lower-prob rung, orientation learned from prior seasons) plus inverse-side line-inversion fade and role/side calibration.

| sport | period | type | band | side | near_miss | inverse | n | dates | stat | CI lo | CI hi | p | q_BH | formal |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | F1 | DUTCHBOOK_PAIR_PROFIT | ALL01-99 | both | True | True | 6895 | 186 | -0.10039 | -0.10775 | -0.09453 | 1.0000 | 1.0000 | True |
| ALL | F1 | EXACT_INVERSE | ALL01-99 | both | False | True | 6895 | 186 | -0.08449 | n/a | n/a | n/a | n/a | False |
| ALL | F1 | TAKER_ROI | ALL01-99 | yes | False | False | 5759 | 186 | -0.12125 | -0.15413 | -0.09031 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | ALL01-99 | no | False | True | 5759 | 186 | -0.07137 | -0.09625 | -0.03855 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | ALL01-99 | yes | True | False | 6895 | 186 | -0.10713 | -0.14277 | -0.07105 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | ALL01-99 | no | True | True | 6895 | 186 | -0.08991 | -0.12008 | -0.05650 | 1.0000 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | inv_gt0_inverse_fade | fade | True | True | 1408 | 55 | -0.04549 | -0.09475 | 0.00007 | 0.9800 | 1.0000 | True |
| ALL | F1 | TAKER_ROI | inv_gt2_inverse_fade | fade | True | True | 316 | 49 | -0.11570 | -0.19992 | -0.01976 | 0.9975 | 1.0000 | True |
| ALL | F2 | DUTCHBOOK_PAIR_PROFIT | ALL01-99 | both | True | True | 5922 | 182 | -0.09298 | -0.09862 | -0.08675 | 1.0000 | 1.0000 | True |
| ALL | F2 | EXACT_INVERSE | ALL01-99 | both | False | True | 5922 | 182 | -0.05533 | n/a | n/a | n/a | n/a | False |
| ALL | F2 | TAKER_ROI | ALL01-99 | yes | False | False | 4821 | 182 | -0.16169 | -0.18494 | -0.13952 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | no | False | True | 4821 | 182 | -0.04122 | -0.06107 | -0.01916 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | yes | True | False | 5922 | 182 | -0.13667 | -0.15798 | -0.11281 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | ALL01-99 | no | True | True | 5922 | 182 | -0.05850 | -0.07932 | -0.03654 | 1.0000 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | inv_gt0_inverse_fade | fade | True | True | 1267 | 48 | -0.02856 | -0.07412 | 0.00998 | 0.9302 | 1.0000 | True |
| ALL | F2 | TAKER_ROI | inv_gt2_inverse_fade | fade | True | True | 178 | 40 | -0.01317 | -0.13953 | 0.11025 | 0.6010 | 1.0000 | True |
| ALL | F3 | DUTCHBOOK_PAIR_PROFIT | ALL01-99 | both | True | True | 10581 | 21 | -0.04699 | -0.05507 | -0.03938 | 1.0000 | 1.0000 | True |
| ALL | F3 | EXACT_INVERSE | ALL01-99 | both | False | True | 10581 | 21 | -0.33987 | n/a | n/a | n/a | n/a | False |
| ALL | F3 | TAKER_ROI | ALL01-99 | yes | False | False | 7034 | 21 | -0.08784 | -0.12067 | -0.04444 | 1.0000 | 1.0000 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | no | False | True | 7034 | 21 | -0.05798 | -0.07751 | -0.03700 | 1.0000 | 1.0000 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | yes | True | False | 10581 | 21 | -0.10357 | -0.13495 | -0.06314 | 1.0000 | 1.0000 | True |
| ALL | F3 | TAKER_ROI | ALL01-99 | no | True | True | 10581 | 21 | -0.06406 | -0.09209 | -0.03625 | 1.0000 | 1.0000 | True |
| ALL | F3test | DUTCHBOOK_PAIR_PROFIT | ALL01-99 | both | True | True | 6742 | 12 | -0.05124 | -0.06108 | -0.04251 | 1.0000 | 1.0000 | True |
| ALL | F3test | EXACT_INVERSE | ALL01-99 | both | False | True | 6742 | 12 | -0.35179 | n/a | n/a | n/a | n/a | False |

Near-miss adjacent-rung locked-pair diagnostics (orientation learned on prior seasons):

| split | pairs | dates | locked payout>=1 | arb rate | min cost | mean cost | mean profit |
|---|---|---|---|---|---|---|---|
| F1 | 6895 | 186 | 1.00000 | 0.000000 | 1.0400 | 1.1909 | -0.10039 |
| F2 | 5922 | 182 | 1.00000 | 0.000000 | 1.0400 | 1.1612 | -0.09298 |
| F3 | 10581 | 21 | 1.00000 | 0.000000 | 1.0300 | 1.3908 | -0.04699 |
| F3test | 6742 | 12 | 1.00000 | 0.000000 | 1.0300 | 1.4031 | -0.05124 |

Line-inversion monotonicity diagnostics (near-miss YES ask vs main YES ask):

| split | near pairs | dates | inv>0 | inv>2c | inv>5c | mean gap |
|---|---|---|---|---|---|---|
| F1 | 6895 | 186 | 0.2042 | 0.0458 | 0.0007 | -0.0845 |
| F2 | 5922 | 182 | 0.2139 | 0.0301 | 0.0008 | -0.0553 |
| F3 | 10581 | 21 | 0.0001 | 0.0000 | 0.0000 | -0.3399 |
| F3test | 6742 | 12 | 0.0000 | 0.0000 | 0.0000 | -0.3518 |

## 7. Intake audit-row coverage and refill positioning

- Prior studies FBQ-FS-20261229-1702-0113 (G1-G9) and FBQ-FS-20261229-1819-0137 (N1-N7) covered the 15 intake audit rows and left 0 certified edges. This refill does not repeat G1-G9 or N1-N7 strategy cells; it tests six new bankroll-Kelly compounding mechanisms against the same frozen real-ask splits.
- Audit rows relevant to these mechanisms: FBQ-317/711 and FBQ-352 (discrete bankroll and drawdown policy -> N8/N9/N10/N11), FBQ-378/485 (regime/shrinkage -> N9/N12), XRES-35 (bankruptcy/recovery staking -> N10), FBQ-239 (cross-sport pooling unchanged), and FBQ-132/239 near-miss line role and inverse side -> N13 locked-pair dutchbook, line-inversion inverse-side fade and role/side calibration.
- Near-miss lines and their inverse side are explicitly tested in N13: adjacent-rung locked-pair dutchbook (YES higher-probability rung + NO lower-probability rung, orientation learned from strictly prior seasons), inverse-side fade on line inversions, exact inverse pair diagnostic, and main vs near-miss YES/NO flat-$1 calibration.

## 8. Multiple testing and canonical validation

- Ledger: `FBQ-FS-20261229-2011-0161_multiple_testing_ledger.csv` — 779 rows; formal strategy cells 624, calibration/diagnostic cells 36. BH and Holm q-values computed globally over formal strategy cells; every tested variant/cell is counted. 90 formal cells pass BH q <= 0.05 and 0 pass Holm; 0 certified (requires stat>0, CI_lo>0, q_bh<=0.05 and Holm<=0.05). BH-significant cells are mostly paired policy/skip/inversion checks that avoid negative-EV flow; none survives Holm.
- Frozen evaluator logged 8 variant-level representative slices to append-only `research/freebuff_runs/experiment_log.jsonl` (family `bankroll_kelly_compounding`, status discard, liquidity taker, fee standard, stake dollar).
- Blind recompute on headline baseline cell `B0_all_legs_flat1` (F3 full, all legs/sports): result=REPRO_OK_NO_EDGE (cli_rc=0, reproduction_ok=True). Claimed: {"headline_B0_all_legs_flat1_F3": {"n": 57416, "hit_rate": 0.5, "brier": 0.1315840619339557, "roi_post_fee": -0.08659462153134413}}.
- Disk hygiene: eval_preds.parquet and all temp/raw prediction dumps were deleted after logging/blind recompute (3 paths removed); no raw prediction dumps remain. Shared input parquets were not modified.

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
- Discrete integer Kelly uses a per-bet expected-log-utility search under caps; drawdown throttle uses peak-to-current bettable bankroll; martingale/anti-martingale multipliers reset on opposite outcomes; logistic calibration fits strictly on prior splits.
- Near-miss line-inversion events are rare in F3 real Kalshi asks (exchange rungs are almost monotone), so the F3 inversion fade cell is tiny/diagnostic.
- Post-fee returns at real asks are negative on all-leg streams; Kelly sizing at delta_p=0 correctly bets zero or minimal size; no positive calibrated edge survives.

## 11. Files

- Report: `research/freebuff_runs/FBQ-FS-20261229-2011-0161_bankroll_kelly_compounding.md`
- Compact JSON: `research/freebuff_runs/FBQ-FS-20261229-2011-0161_bankroll_kelly_compounding.json`
- Ledger: `research/freebuff_runs/FBQ-FS-20261229-2011-0161_multiple_testing_ledger.csv`
- Calibration: `research/freebuff_runs/FBQ-FS-20261229-2011-0161_calibration_summary.csv`
- Variant summary: `research/freebuff_runs/FBQ-FS-20261229-2011-0161_variant_summary.csv`
- Work scripts/inputs: `research/freebuff_runs/fbq_fs_20261229_2011_0161_bankroll_work/`

