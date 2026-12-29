# 01_NFL-04: NFL spreads, totals & Kalshi KXNFLSPREAD NO-side favorite cushions walk-forward

Research only. Zero live wiring. Live DBs read-only (`file:...?mode=ro`). No bets, no orders, no external sends. Local `nice -n 15` run.

Generated: 2026-12-25T02:06:58.853603+00:00

**Verdict: NO EDGE**
- Model does not beat the real-vig market on F1 AND F2 (game-clustered B=2000 CI / BH-Holm q / point delta fail).
- Reached ECE > 0.03 on at least one fold/market.
- F3 post-vig / post exact-ceil-fee selected-leg ROI CI is not > 0 (or too few selected legs).
- Raw model is significantly worse than market on at least one F1/F2 metric (delta CI upper > 0).
- Raw model ECE > 0.03 on at least one F1/F2 market.

## 1. Data and guardrails
- Games: `data/raw/nfl_games.csv` REG 2020-2026, n=1887 rows (1839 scored). Seasons: {'2020': 256, '2021': 272, '2022': 271, '2023': 272, '2024': 272, '2025': 272, '2026': 224}.
- Strictly lagged pregame features: 22 margin / 22 total features (team EPA/play & pass EPA, pass/dropback rate, lagged QB CPOE, trench physicality priors 2023+, PROE/snap tactical priors 2023-2025, rest, div_game, dome, temp, wind). Observed coverage: phys 0.543, PROE 0.296.
- Leakage guard: All team features use prior games only (rolling 6, shift(1)); weekly QB CPOE lagged; physicality/tactical priors are prior-only; no closing line or market price enters the model. Expanding walk-forward by week: train seasons < test season plus earlier weeks only.
- No synthetic asks: F1/F2/F3 history uses real two-way vigged closing lines (`nfl_games.csv`, devigged); F3 live uses real Kalshi asks from `quote_time_log` (no `translated_main_fair` rows anywhere).
- Exact Kalshi ceil fee `ceil(0.07*P*(1-P)*100)/100`; quote spread <= 0.05; pregame only; ET `slate_date` computed from kickoff UTC -> America/New_York before joining game `gameday` (mismatches=0).
- No maker-ROI claim is made in this study (default evaluation is taker at the real ask; no maker fill simulation invoked).
- F3 coverage is the full available multi-date game-line capture: 11 ET dates in `quote_time_log` (9 dates settled through Dec 21; 2 dates Dec 24-25 are week-16 and unsettled). Game-line ladders do not reach the 15+ date / 23k+ leg prop-series volume; actual counts are reported, no padding, and no single-date `real_kalshi_combos.jsonl` is used.
- Dec-2026 Kalshi quote_time_log coverage: 484 snap files, 114326 rows across KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME, 11 PT dates / 11 ET dates, 111 events, 1725 tickers. Rows by series: {'KXNFLSPREAD': 62918, 'KXNFLTOTAL': 46512, 'KXNFLGAME': 4896}.
- Kalshi F3 mapping/filter exclusions: not-pregame/post-start=0, invalid quote=134, spread>0.05=0, unmapped game=0, unmapped team=0; graded rows=2946 (33 games, 9 ET dates: ['2026-12-03', '2026-12-06', '2026-12-07', '2026-12-10', '2026-12-13', '2026-12-14', '2026-12-17', '2026-12-19', '2026-12-21']); unsettled excluded=356 rows (4 games). `results.jsonl` has 0 settled KXNFL rows (scores from `nfl_games.csv` used for graded events).
- `data/snapshots.db` `kalshi_ladder_snapshot` (read-only): {'KXNFLSPREAD': {'rows': 9048, 'tickers': 407, 'min_fetched': '2026-12-23T08:01:31.795674+00:00', 'max_fetched': '2026-12-25T01:54:52.599936+00:00'}, 'KXNFLTOTAL': {'rows': 6707, 'tickers': 304, 'min_fetched': '2026-12-23T08:01:33.767026+00:00', 'max_fetched': '2026-12-25T01:54:54.627517+00:00'}} (Dec 23-24 fetches; Dec 24-25 week-16 games unsettled, excluded from ROI).

## 2. Discrete margin/total PMF and key-number calibration
- Model: RidgeCV on lagged features, refit expanding by week (seasons before test plus earlier test weeks only).
- PMF: kernel Nadaraya-Watson conditional discrete distribution of integer outcomes given predicted mean (h=2.5, adaptive h=4 if effective n < 15), preserving key-number mass at |margin|=3 and 7 from training outcomes.
- Totals use the same discrete kernel on total points.

### Key numbers F1 (n=272 games)
| metric | mean model | empirical | diff (emp-pred) | 95% CI | within CI |
|---|---:|---:|---:|---|---|
| P(|margin|=3) | 0.1464 | 0.1360 | -0.0103 | [-0.0513, +0.0312] | True |
| P(|margin|=7) | 0.0724 | 0.0735 | +0.0011 | [-0.0285, +0.0330] | True |
| P(home margin=+3) | 0.0682 | 0.0662 | -0.0020 | [-0.0314, +0.0305] | True |
| P(home margin=+7) | 0.0369 | 0.0331 | -0.0039 | [-0.0228, +0.0188] | True |

### Key numbers F2 (n=272 games)
| metric | mean model | empirical | diff (emp-pred) | 95% CI | within CI |
|---|---:|---:|---:|---|---|
| P(|margin|=3) | 0.1455 | 0.1507 | +0.0052 | [-0.0369, +0.0469] | True |
| P(|margin|=7) | 0.0736 | 0.0956 | +0.0220 | [-0.0112, +0.0585] | True |
| P(home margin=+3) | 0.0696 | 0.0846 | +0.0149 | [-0.0173, +0.0482] | True |
| P(home margin=+7) | 0.0379 | 0.0478 | +0.0098 | [-0.0124, +0.0360] | True |

### Key numbers F3 (n=224 games)
| metric | mean model | empirical | diff (emp-pred) | 95% CI | within CI |
|---|---:|---:|---:|---|---|
| P(|margin|=3) | 0.1455 | 0.1607 | +0.0152 | [-0.0309, +0.0638] | True |
| P(|margin|=7) | 0.0766 | 0.0759 | -0.0007 | [-0.0331, +0.0358] | True |
| P(home margin=+3) | 0.0701 | 0.0714 | +0.0013 | [-0.0301, +0.0365] | True |
| P(home margin=+7) | 0.0395 | 0.0402 | +0.0007 | [-0.0219, +0.0274] | True |

## 3. Walk-forward results F1/F2 vs vig-adjusted closing market
### F1 (test games=272)
| variant | market | n_legs | Brier mkt | Brier model | dBrier [95% CI] | Brier q(BH/Holm) | logloss mkt | logloss model | dLL [95% CI] | ECE mkt/model |
|---|---|---:|---:|---:|---|---|---:|---:|---|---|
| raw | spread | 536 | 0.2511 | 0.2673 | +0.0163 [-0.0006, +0.0343] | 0.168 / 0.693 | 0.6953 | 0.7314 | +0.0361 [-0.0008, +0.0758] | 0.028/0.124 |
| anchored | spread | 536 | 0.2511 | 0.2508 | -0.0003 [-0.0025, +0.0020] | 0.909 / 1.000 | 0.6953 | 0.6947 | -0.0006 [-0.0050, +0.0040] | 0.028/0.031 |
| raw | total | 538 | 0.2498 | 0.2576 | +0.0078 [-0.0035, +0.0195] | 0.368 / 1.000 | 0.6927 | 0.7092 | +0.0165 [-0.0070, +0.0408] | 0.037/0.063 |
| anchored | total | 538 | 0.2498 | 0.2497 | -0.0000 [-0.0006, +0.0005] | 0.909 / 1.000 | 0.6927 | 0.6926 | -0.0001 [-0.0012, +0.0011] | 0.037/0.021 |

### F2 (test games=272)
| variant | market | n_legs | Brier mkt | Brier model | dBrier [95% CI] | Brier q(BH/Holm) | logloss mkt | logloss model | dLL [95% CI] | ECE mkt/model |
|---|---|---:|---:|---:|---|---|---:|---:|---|---|
| raw | spread | 542 | 0.2496 | 0.2673 | +0.0177 [+0.0016, +0.0341] | 0.128 / 0.432 | 0.6923 | 0.7307 | +0.0384 [+0.0037, +0.0740] | 0.015/0.121 |
| anchored | spread | 542 | 0.2496 | 0.2497 | +0.0001 [-0.0018, +0.0022] | 0.909 / 1.000 | 0.6923 | 0.6926 | +0.0003 [-0.0036, +0.0044] | 0.015/0.028 |
| raw | total | 544 | 0.2504 | 0.2630 | +0.0126 [+0.0011, +0.0251] | 0.128 / 0.434 | 0.6940 | 0.7202 | +0.0263 [+0.0021, +0.0522] | 0.016/0.094 |
| anchored | total | 544 | 0.2504 | 0.2507 | +0.0003 [-0.0006, +0.0012] | 0.909 / 1.000 | 0.6940 | 0.6945 | +0.0005 [-0.0012, +0.0023] | 0.016/0.013 |

- Market-anchored shrink k fitted on train seasons only (LOO kernel): {'F1': {'spread': 0.125, 'total': 0.05}, 'F2': {'spread': 0.125, 'total': 0.075}, 'F3': {'spread': 0.1, 'total': 0.05}}

## 4. F3: 2026 REG weeks 1-15 + Dec-2026 real Kalshi asks
### F3 2026 weeks 1-15 closing-line comparison (n_games=224)
| variant | market | n_legs | Brier mkt | Brier model | dBrier [95% CI] | logloss mkt | logloss model | ECE mkt/model |
|---|---|---:|---:|---:|---|---:|---:|---|
| raw | spread | 434 | 0.2496 | 0.2660 | +0.0164 [-0.0001, +0.0322] | 0.6924 | 0.7280 | 0.008/0.113 |
| anchored | spread | 434 | 0.2496 | 0.2499 | +0.0002 [-0.0014, +0.0018] | 0.6924 | 0.6929 | 0.008/0.001 |
| raw | total | 448 | 0.2502 | 0.2788 | +0.0286 [+0.0146, +0.0435] | 0.6935 | 0.7540 | 0.009/0.162 |
| anchored | total | 448 | 0.2502 | 0.2510 | +0.0008 [+0.0002, +0.0016] | 0.6935 | 0.6952 | 0.009/0.059 |

### F3 post-vig / post exact-ceil-fee ROI (selected model-edge legs)
| threshold | series | n | games | hit | ROI post-fee | 95% CI | p(ROI<=0) | mean edge |
|---|---|---:|---:|---:|---:|---|---:|---:|
| thr_0.03 | book_spread | 165 | 165 | 0.497 | -4.78% | [-18.90%, +10.07%] | 0.729 | +12.26% |
| thr_0.03 | book_total | 177 | 177 | 0.407 | -22.14% | [-36.22%, -8.22%] | 0.999 | +11.03% |
| thr_0.03 | book_all | 342 | 215 | 0.450 | -13.77% | [-23.58%, -3.72%] | 0.995 | +11.62% |
| thr_0.03 | kalshi_spread_all | 571 | 31 | 0.317 | -15.82% | [-40.23%, +10.87%] | 0.877 | +10.64% |
| thr_0.03 | kalshi_total_all | 340 | 24 | 0.444 | +2.62% | [-27.61%, +34.34%] | 0.441 | +10.75% |
| thr_0.03 | kalshi_cushion_A | 3 | 1 | 0.333 | -54.95% | [-54.95%, -54.95%] | 1.000 | +4.94% |
| thr_0.03 | kalshi_cushion_B | 10 | 4 | 0.400 | -1.72% | [-100.00%, +110.53%] | 0.524 | +6.17% |
| thr_0.03 | kalshi_cushion_all | 13 | 4 | 0.385 | -20.51% | [-77.22%, +110.53%] | 0.660 | +5.89% |
| thr_0.03 | kalshi_all | 911 | 32 | 0.364 | -8.33% | [-26.75%, +11.74%] | 0.797 | +10.68% |
| thr_0.03 | pooled_selected | 1253 | 216 | 0.388 | -10.97% | [-23.02%, +1.20%] | 0.966 | - |
| thr_0.05 | book_spread | 147 | 147 | 0.497 | -4.74% | [-20.42%, +11.31%] | 0.706 | +13.25% |
| thr_0.05 | book_total | 149 | 149 | 0.423 | -18.97% | [-34.00%, -3.75%] | 0.995 | +12.36% |
| thr_0.05 | book_all | 296 | 200 | 0.459 | -11.90% | [-22.35%, -0.83%] | 0.984 | +12.80% |
| thr_0.05 | kalshi_spread_all | 464 | 26 | 0.295 | -19.85% | [-46.67%, +9.97%] | 0.906 | +12.17% |
| thr_0.05 | kalshi_total_all | 278 | 20 | 0.424 | -1.27% | [-36.57%, +34.41%] | 0.549 | +12.25% |
| thr_0.05 | kalshi_cushion_A | 1 | 1 | 0.000 | -100.00% | [-100.00%, -100.00%] | 1.000 | +6.17% |
| thr_0.05 | kalshi_cushion_B | 8 | 3 | 0.375 | -10.18% | [-100.00%, +92.31%] | 0.730 | +6.71% |
| thr_0.05 | kalshi_cushion_all | 9 | 3 | 0.333 | -26.65% | [-100.00%, +92.31%] | 0.730 | +6.65% |
| thr_0.05 | kalshi_all | 742 | 30 | 0.344 | -12.20% | [-33.31%, +10.22%] | 0.867 | +12.20% |
| thr_0.05 | pooled_selected | 1038 | 201 | 0.377 | -12.05% | [-25.23%, +1.20%] | 0.963 | - |

### Dec-2026 KXNFLSPREAD cushion legs (all legs, unselected, post exact fee)
| family | n | games | mean model | mean ask | mean fee | hit | mean edge post-fee | ROI all | 95% CI all |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NO_underdog_gt_3.5_fav_plus_3.5 | 33 | 33 | 0.714 | 0.804 | 0.016 | 0.818 | -0.1067 | -0.26% | [-16.64%, +13.80%] |
| NO_underdog_gt_6.5_fav_plus_6.5 | 33 | 33 | 0.786 | 0.856 | 0.014 | 0.818 | -0.0836 | -5.96% | [-21.49%, +7.42%] |
| NO_underdog_gt_7.5_fav_plus_7.5 | 33 | 33 | 0.819 | 0.888 | 0.011 | 0.879 | -0.0804 | -2.29% | [-15.80%, +8.47%] |
| YES_fav_gt_3.5 | 33 | 33 | 0.459 | 0.571 | 0.019 | 0.545 | -0.1317 | -7.64% | [-35.69%, +17.89%] |
| YES_fav_gt_6.5 | 33 | 33 | 0.367 | 0.484 | 0.020 | 0.485 | -0.1374 | -3.85% | [-35.11%, +28.45%] |
| YES_fav_gt_7.5 | 33 | 33 | 0.320 | 0.423 | 0.020 | 0.455 | -0.1229 | +2.53% | [-33.98%, +40.66%] |
| kalshi_spread_all_legs_unselected | 1692 | 33 | 0.500 | 0.505 | - | 0.500 | - | -4.08% | [-4.12%, -4.03%] |
| kalshi_total_all_legs_unselected | 1254 | 33 | 0.500 | 0.505 | - | 0.500 | - | -4.17% | [-4.21%, -4.14%] |

## 5. Pass/fail gate
- `EDGE`: {'beats_market_f1_f2': False, 'ece_le_0.03': False, 'f3_roi_positive_ci': False}
- `CERTIFICATION CANDIDATE`: {'not_worse_f1_f2_within_ci': False, 'ece_le_0.03': False, 'key_number_calibration_within_ci': True}
- Beat detail: {'F1_spread': {'brier_ok': False, 'logloss_ok': False}, 'F1_total': {'brier_ok': False, 'logloss_ok': False}, 'F2_spread': {'brier_ok': False, 'logloss_ok': False}, 'F2_total': {'brier_ok': False, 'logloss_ok': False}}
- Key-number gate checks: {'F1_abs3': True, 'F1_abs7': True, 'F2_abs3': True, 'F2_abs7': True}
- Verdict: **NO EDGE**.

## 6. Why it missed / Next hypothesis
### Why it missed
- Lagged team EPA/CPOE/physicality/PROE features are a much noisier estimate of the closing spread/total than the closing line itself (F1/F2 mean OOS margin RMSE 13.42 vs market 12.44; total RMSE 13.20 vs market 12.87).
- The discrete kernel PMF preserves key-number mass but inherits the weaker mean predictor, so spread/total Brier and log-loss trail the vig-adjusted closing market on F1 and F2.
- The market-anchored shrink diagnostic confirms the raw model carries little incremental information beyond the closing line (k fitted on prior seasons is small), so it cannot beat the market after vig.
- On Dec-2026 real Kalshi asks, only games through Dec 21 are settled; Dec 24-25 week-16 games are ungraded, and cushion legs are high-ask (NO) defensive prices whose post-fee edge is small or negative.
### Next hypothesis
- Treat the closing spread/total as the base rate, model only the residual key-number shape and injury/QB-news surprise with timestamped pregame snapshots rather than trying to recreate the line from rolling team EPA.
- Test whether KXNFLSPREAD NO-side favorite cushions at 0.85+ ask have a defensive post-fee floor after the full multi-date Dec-2026 + January settlement sample grows; under CoS-064 require real asks, exact ceil fees, spread <= 0.05, and game-clustered CIs.
- Add opponent-adjusted EPA/play, QB starter change flags and injury/weather surprise relative to the closing line, and evaluate calibration (ECE) and key-number mass separately from point accuracy.

## 7. Artifacts and hygiene
- Script: `research/freebuff_runs/nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.py`
- Report: `research/freebuff_runs/nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.md`
- Metrics: `research/freebuff_runs/nfl-04_game_lines_spreads_totals_fav_cushion_walkforward.json`
- OOS predictions parquet: raw OOS prediction dump removed after frozen_evaluator + blind recompute (verdict NO EDGE, not a certified EDGE winner)
- OOS rows=6344 (graded=5988); frozen_evaluator metrics: {'n': 5988, 'brier_model': 0.22338393327417122, 'brier_market': 0.20698686544506412, 'log_loss': 0.6361811150121989, 'ece_10bin': 0.05524562670704493}
- Blind recompute: result=PROMOTE_OK; blocks=[]; recomputed={'n': 5988, 'hit_rate': 0.5, 'log_loss': 0.6361811150121989, 'ece_10bin': 0.05524562670704493, 'brier_model': 0.22338393327417122, 'brier_market': 0.20698686544506412}
- Runtime: 13.8s. No tracked source edits, no DB writes, no git commit/push.
