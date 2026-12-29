# Full-season NFL player-prop and alt-line edge study

**Scope:** all available player-game seasons 2020-2026 and all available prop-contract seasons 2023-2025. Only these three prop markets exist in the derived contracts: `player_receptions`, `player_reception_yds`, `player_rush_yds` (no other prop markets are present).

**Seasons that exist and do not exist (plain statement):**
- Player-game stats exist for every season from **2020 through 2026**. 2026 weekly files cover weeks 1-14 (through 2026-12-14); `nfl_raw.pkl` stops at 2026 week 6 (2026-10-19), so I added the 2026 weeks 7-14 rows from `nfl_week_2026.csv` and `snap_counts_2026.csv`.
- Prop contracts exist for **2023, 2024, and 2025 only** (dates 2023-09-07 to 2026-01-04; the 523 rows dated January 2026 belong to 2025-season games). There are **no prop contracts for 2020-2022** and **no 2026 book/Kalshi prop snapshot** in the derived files. 2026 is therefore a forward check only: 2026 stat accuracy plus the real Kalshi NFL legs in `data/real_bets/` (one dated slate, 2026-11-29).
- Player stats in the weekly files start in 2020; `nfl_games.csv` goes back to 1999 but has no player prop outcomes before 2020. No seasons after 2026 exist in the inputs.

**Strict chronological walk-forward design (no future data in training or features):**
- All player features are built only from games with an earlier date for that player (shifted rolling/EWM values: last game, 3-game mean, EWM span 5 and 10). No target-game usage, yards, receptions, or target/carry counts enter the features. Game context (spread, total, implied team total, abs spread, blowout flags, roof/dome, temperature, wind, rest, home/away, division, weekday) is known before kickoff.
- Test **2023**: mean/count models trained on 2020-2022 player-games. Tail classifiers trained on synthetic thresholds built from 2020-2022 player-games (no prior prop contracts exist). Residual-vs-market models are **not available for 2023** because there are no earlier prop contracts to train on.
- Test **2024**: mean/count models trained on 2020-2023; tail classifiers and residual-vs-market models trained on 2023 prop contracts only.
- Test **2025**: mean/count models trained on 2020-2024; tail classifiers and residual-vs-market models trained on 2023+2024 prop contracts only.
- **2026 forward**: mean/count models trained on 2020-2025; tail/residual models trained on 2023-2025 contracts; applied to 2026 stat rows and real Kalshi legs.

**Features (81 columns):** snap share (`snap_pct_*`), target/carry volume and shares (`targets_*`, `carries_*`, `target_share_*`), air yards/WOPR (`air_yards_share_*`, `wopr_*`, `receiving_air_yards_*`, `route_proxy_*`), game script/blowout (`team_spread`, `total_line`, `team_implied_total`, `abs_spread`, `abs_spread_ge7/10`, `is_favorite`), weather/dome/roof/wind (`dome`, `roof_open`, `roof_outdoors`, `temp_f`, `wind_mph`, `wind_ge10/15`, `cold_le32`, `bad_weather`), rest (`team_rest`, `player_rest_days`, `short_week`, `long_rest`), home/away (`home_flag`), position dummies. Target share, air-yards share, WOPR, route proxy, and snap share are lagged rolling features; all columns are strictly pregame.

**Models benchmarked (same splits for every model):**
- (a) Stat/count models: EWMA + NB/empirical tail; Poisson GLM; custom NB2 GLM (receptions); Gamma GLM (yards); Ridge/Gaussian (parametric); XGBoost L2 and Poisson; LightGBM L2 and Poisson.
- (b) Direct tail classifiers P(stat >= k): logistic baseline, XGBoost binary, LightGBM binary (trained on earlier contract lines; synthetic thresholds for 2023).
- (c) Monotone-constrained GBDTs: monotone in line (decreasing probability as line rises), minutes/snap share and usage features (increasing), plus monotone L2 regressors.
- (d) Residual-vs-market models: XGBoost/LightGBM regressors on `y - vig_free_market_p` and XGBoost/LightGBM classifiers with `market_p` as a feature. (No prior contracts for 2023, so these are unavailable OOS for 2023.)
- Reference only: shipped frozen v4 `C1` and `C2` columns (not refit here and not strictly walk-forward); `market` = vig-free `market_p`.
- Conventions: `market_p` and decimal prices are book-vig-free/book odds from the derived contract file, not Kalshi order-book asks. ROI uses the book implied side price `1/over_decimal` or `1/under_decimal` plus a Kalshi-style fee `ceil(7*p*(1-p))/100`. Edge is realised hit rate minus vig-free implied probability in percentage points. Confidence intervals are 95% game-clustered bootstrap intervals (bootstrap by game, B=300). BH correction is applied across the stated test family. Poisson log-link GBDTs failed on yards because some receiving/rushing yard outcomes are negative; yards use L2 regressors and Gamma/Ridge baselines instead.

## 1. Data inventory
| Season | Player-game rows | Prop contract rows | Prop markets / note |
| --- | --- | --- | --- |
| 2020 | 16774 | 0 | none (no prop odds in derived inputs) |
| 2021 | 18128 | 0 | none (no prop odds in derived inputs) |
| 2022 | 17981 | 0 | none (no prop odds in derived inputs) |
| 2023 | 17806 | 12629 | rec, rec yds, rush yds |
| 2024 | 18130 | 13825 | rec, rec yds, rush yds |
| 2025 | 18540 | 14584 | rec, rec yds, rush yds |
| 2026 | 14419 | 0 | none (no prop odds in derived inputs) |

Contract rows by season, market, and alt direction (relative to the modal line for each player-market-game):
| nfl_season | market | main | low | high | total |
| --- | --- | --- | --- | --- | --- |
| 2023 | Receiving yards | 2012 | 1910 | 2552 | 6474 |
| 2023 | Receptions | 1887 | 456 | 811 | 3154 |
| 2023 | Rushing yards | 927 | 928 | 1146 | 3001 |
| 2024 | Receiving yards | 2318 | 2098 | 2431 | 6847 |
| 2024 | Receptions | 2153 | 603 | 902 | 3658 |
| 2024 | Rushing yards | 1119 | 1030 | 1171 | 3320 |
| 2025 | Receiving yards | 2437 | 2756 | 2631 | 7824 |
| 2025 | Receptions | 2366 | 233 | 377 | 2976 |
| 2025 | Rushing yards | 1177 | 1403 | 1204 | 3784 |

Alt segments used below: `low_alt_yes` = YES/over on lines below the modal line; `high_alt_no` = NO/under on lines above the modal line. Modal/main-line rows were not counted in those two alt segments.

## 2. Filter scan across all 2023-2025 contracts (season-by-season and pooled)
Pooled OOS rows: **167** = 6 ALL baseline segment rows + **161** non-ALL market x segment x filter combinations with n>=20 (28 non-ALL filters + ALL, 2 alt segments, 3 markets). Season-specific rows are also in `fs_nfl_filters.csv` (469 season rows; some small cells skipped). The BH family is all 167 pooled rows; season-specific BH is stored in `q_season_family` in the CSV.

### 2.1 Baseline alt-segment economics (pooled 2023-2025, all filters off)
| market | segment | n | hit_rate | implied | ask | gap_pp | edge_pp | edge_ci_lo | edge_ci_hi | roi | p_value | q_pooled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Receptions | low_alt_yes | 1292 | 0.6664 | 0.6694 | 0.7156 | 4.62 | -0.30 | -2.69 | 2.10 | -0.0928 | 0.8174 | 0.9343 |
| Receptions | high_alt_no | 2090 | 0.6804 | 0.6869 | 0.7357 | 4.87 | -0.65 | -2.75 | 1.35 | -0.0978 | 0.5234 | 0.9284 |
| Receiving yards | low_alt_yes | 6764 | 0.5220 | 0.5193 | 0.5530 | 3.38 | 0.28 | -1.36 | 1.88 | -0.0888 | 0.7478 | 0.9284 |
| Receiving yards | high_alt_no | 7614 | 0.5566 | 0.5441 | 0.5809 | 3.68 | 1.25 | -0.29 | 2.72 | -0.0730 | 0.1144 | 0.9254 |
| Rushing yards | low_alt_yes | 3361 | 0.5094 | 0.5212 | 0.5552 | 3.40 | -1.18 | -3.08 | 0.84 | -0.1142 | 0.2720 | 0.9254 |
| Rushing yards | high_alt_no | 3521 | 0.5652 | 0.5451 | 0.5822 | 3.71 | 2.00 | 0.14 | 4.25 | -0.0608 | 0.0669 | 0.9254 |

Key fact: the book ask price averages about 3-5 percentage points above the vig-free implied probability, so every pooled alt segment loses money after fees even where realised hit rate is close to or slightly above vig-free implied.

### 2.2 Season-by-season alt segments (filters off)
| season | market | segment | n | hit_rate | implied | ask | edge_pp | edge_ci_lo | edge_ci_hi | roi | q_season_family |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 | Receptions | low_alt_yes | 456 | 0.6908 | 0.6952 | 0.7435 | -0.44 | -5.02 | 4.34 | -0.0923 | 0.9994 |
| 2023 | Receptions | high_alt_no | 811 | 0.7016 | 0.7167 | 0.7677 | -1.51 | -4.72 | 1.55 | -0.1054 | 0.9121 |
| 2023 | Receiving yards | low_alt_yes | 1910 | 0.5403 | 0.5279 | 0.5617 | 1.24 | -1.67 | 4.20 | -0.0709 | 0.9121 |
| 2023 | Receiving yards | high_alt_no | 2552 | 0.5611 | 0.5765 | 0.6161 | -1.54 | -4.05 | 1.25 | -0.1162 | 0.9121 |
| 2023 | Rushing yards | low_alt_yes | 928 | 0.5205 | 0.5339 | 0.5684 | -1.34 | -4.93 | 2.24 | -0.1150 | 0.9122 |
| 2023 | Rushing yards | high_alt_no | 1146 | 0.6108 | 0.5738 | 0.6130 | 3.70 | -0.53 | 7.48 | -0.0334 | 0.7705 |
| 2024 | Receptions | low_alt_yes | 603 | 0.6899 | 0.6788 | 0.7261 | 1.11 | -2.03 | 4.73 | -0.0751 | 0.9193 |
| 2024 | Receptions | high_alt_no | 902 | 0.6818 | 0.6853 | 0.7335 | -0.35 | -3.95 | 2.95 | -0.0947 | 0.9994 |
| 2024 | Receiving yards | low_alt_yes | 2098 | 0.5315 | 0.5226 | 0.5559 | 0.89 | -2.08 | 3.49 | -0.0770 | 0.9265 |
| 2024 | Receiving yards | high_alt_no | 2431 | 0.5467 | 0.5462 | 0.5832 | 0.05 | -2.78 | 2.60 | -0.0932 | 0.9994 |
| 2024 | Rushing yards | low_alt_yes | 1030 | 0.5126 | 0.5218 | 0.5551 | -0.91 | -4.74 | 3.23 | -0.1084 | 0.9791 |
| 2024 | Rushing yards | high_alt_no | 1171 | 0.5636 | 0.5541 | 0.5926 | 0.95 | -2.49 | 4.22 | -0.0794 | 0.9606 |
| 2025 | Receptions | low_alt_yes | 233 | 0.5579 | 0.5944 | 0.6336 | -3.65 | -9.74 | 2.68 | -0.1464 | 0.9121 |
| 2025 | Receptions | high_alt_no | 377 | 0.6313 | 0.6267 | 0.6719 | 0.46 | -4.61 | 5.40 | -0.0876 | 0.9994 |
| 2025 | Receiving yards | low_alt_yes | 2756 | 0.5022 | 0.5107 | 0.5448 | -0.85 | -3.51 | 1.43 | -0.1109 | 0.9132 |
| 2025 | Receiving yards | high_alt_no | 2631 | 0.5614 | 0.5108 | 0.5447 | 5.06 | 2.65 | 7.71 | -0.0058 | 0.0084 |
| 2025 | Rushing yards | low_alt_yes | 1403 | 0.4996 | 0.5123 | 0.5465 | -1.27 | -4.34 | 2.88 | -0.1180 | 0.9122 |
| 2025 | Rushing yards | high_alt_no | 1204 | 0.5233 | 0.5092 | 0.5428 | 1.41 | -2.13 | 4.99 | -0.0703 | 0.9122 |

### 2.3 Filter scan multiple-testing result
- Of the 161 non-ALL pooled filter tests (BH family = 167 pooled rows including ALL), 10 had raw two-sided bootstrap p<0.05, **0 passed BH q<0.05**, 30 had the same edge sign in 2023, 2024, and 2025, and **0 passed both BH q<0.05 and same-sign-in-all-3-seasons**. Minimum pooled BH q = **0.0656**.
- Therefore **no filter survives multiple-testing correction** and none survives the stated OOS rule. The largest raw pooled signals are shown below; all have q>0.05 and/or season instability.

Top raw pooled filters by |edge| (n>=100; season edges are 2023 / 2024 / 2025, percentage points):
| market | segment | filter | n | hit_rate | implied | ask | edge_pp | edge_ci_lo | edge_ci_hi | roi | p_value | q_pooled | season_edges | season_same_sign |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Rushing yards | high_alt_no | cold_le32 | 127 | 0.3622 | 0.5184 | 0.5532 | -15.62 | -27.57 | -4.02 | -0.3681 | 0.0078 | 0.2608 | NA / -13.3 / -18.0 | False |
| Rushing yards | low_alt_yes | cold_le32 | 138 | 0.6014 | 0.5173 | 0.5510 | 8.42 | -1.64 | 17.57 | 0.0534 | 0.1060 | 0.9254 | NA / +10.0 / +6.9 | False |
| Rushing yards | high_alt_no | short_rest | 235 | 0.5957 | 0.5309 | 0.5670 | 6.48 | -3.84 | 16.39 | 0.0154 | 0.2091 | 0.9254 | +9.2 / +1.9 / +10.6 | True |
| Rushing yards | high_alt_no | tshare_ge15 | 308 | 0.5909 | 0.5377 | 0.5739 | 5.32 | -2.33 | 12.03 | -0.0044 | 0.1619 | 0.9254 | +8.0 / +7.9 / +0.1 | True |
| Receptions | low_alt_yes | wopr_ge60 | 231 | 0.6147 | 0.6670 | 0.7133 | -5.22 | -11.47 | 1.11 | -0.1607 | 0.1153 | 0.9254 | -1.1 / -4.3 / -18.0 | True |
| Receiving yards | high_alt_no | wind_ge10 | 1492 | 0.5945 | 0.5459 | 0.5830 | 4.86 | 1.82 | 8.45 | -0.0132 | 0.0052 | 0.2175 | +3.1 / +3.7 / +7.9 | True |
| Receptions | high_alt_no | carries_ge15 | 149 | 0.7383 | 0.6903 | 0.7393 | 4.80 | -2.41 | 12.86 | -0.0259 | 0.2248 | 0.9254 | +10.6 / +6.6 / -9.5 | False |
| Rushing yards | high_alt_no | total_le42 | 1269 | 0.6020 | 0.5564 | 0.5945 | 4.57 | 1.25 | 8.09 | -0.0193 | 0.0129 | 0.3584 | +6.8 / +0.6 / +6.1 | True |
| Receiving yards | high_alt_no | spread_ge10 | 735 | 0.5837 | 0.5384 | 0.5750 | 4.52 | -0.01 | 9.40 | -0.0182 | 0.0748 | 0.9254 | +4.7 / -3.0 / +8.7 | False |
| Receptions | low_alt_yes | tshare_ge22 | 366 | 0.6257 | 0.6691 | 0.7155 | -4.34 | -8.97 | 0.85 | -0.1480 | 0.0937 | 0.9254 | -0.1 / -2.2 / -21.2 | True |
| Receiving yards | low_alt_yes | dome | 2002 | 0.5634 | 0.5208 | 0.5546 | 4.27 | 1.79 | 6.71 | -0.0193 | 0.0012 | 0.0656 | +5.5 / +2.2 / +4.9 | True |
| Receiving yards | high_alt_no | away | 3739 | 0.5841 | 0.5456 | 0.5825 | 3.86 | 1.58 | 6.24 | -0.0296 | 0.0008 | 0.0656 | +1.3 / +3.0 / +7.3 | True |

Specific notes on filters the prompt asked about:
- Weather/dome: `dome` low-alt YES receiving yards +4.27pp pooled (p=0.0012, **q=0.066**; 2023 +5.5, 2024 +2.2, 2025 +4.9) and `wind_ge10` high-alt NO receiving yards +4.86pp (p=0.0052, **q=0.218**; +3.1/+3.7/+7.9) are the closest raw weather signals, but both fail BH. `cold_le32` has very small n and unstable sign.
- Home/away: `away` high-alt NO receiving yards +3.86pp pooled (p=0.0008, **q=0.066**; +1.3/+3.0/+7.3), fails BH. Other home/away slices are small.
- Spread/total/blowout: rush `total_le42` high-alt NO +4.57pp (p=0.013, **q=0.358**; +6.8/+0.6/+6.1) and rush `underdog` high-alt NO +3.36pp (p=0.036, **q=0.696**); both fail BH. `spread_ge10` is not stable across seasons.
- Snap share/targets/carries/air yards/WOPR: no slice has BH q<0.05; small-n slices (e.g. carries>=15, wopr>=0.60) flip sign across seasons.
- Rest: short/long rest slices are small and not BH-significant.
- Important 2025-only anomaly: receiving-yards `high_alt_no` pooled edge is only +1.25pp (q=0.925), but 2025 alone is +5.06pp (season-family q=0.008; 2023 -1.54pp, 2024 +0.05pp). This is **not OOS across seasons** and should not be treated as a durable edge.

## 3. GBDT vs baselines vs market (strict walk-forward, Brier / log loss / calibration)
### 3.1 Best baseline vs best GBDT vs market by market-season
| Market | Season | Best baseline | Base Brier | Base LL | Best GBDT | GBDT Brier | GBDT LL | Market Brier | Market LL | Frozen C2 Brier | Base ECE | GBDT ECE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Receptions | 2023 | ridge_gauss | 0.2358 | 0.6695 | xgb_clf_mono | 0.2392 | 0.6764 | 0.2282 | 0.6475 | 0.2298 | 0.0583 | 0.0570 |
| Receptions | 2024 | glm_poisson | 0.2485 | 0.7008 | xgb_mkt | 0.2358 | 0.6647 | 0.2319 | 0.6560 | 0.2323 | 0.0781 | 0.0226 |
| Receptions | 2025 | baseline_logistic | 0.2499 | 0.6929 | lgb_mkt | 0.2420 | 0.6769 | 0.2414 | 0.6758 | 0.2414 | 0.0365 | 0.0205 |
| Receiving yards | 2023 | ridge_gauss | 0.2554 | 0.7126 | xgb_clf_mono | 0.2541 | 0.7067 | 0.2442 | 0.6815 | 0.2444 | 0.0792 | 0.0740 |
| Receiving yards | 2024 | baseline_logistic | 0.2534 | 0.7003 | lgb_mkt | 0.2486 | 0.6905 | 0.2460 | 0.6849 | 0.2462 | 0.0487 | 0.0347 |
| Receiving yards | 2025 | baseline_logistic | 0.2480 | 0.6892 | xgb_mkt | 0.2499 | 0.6930 | 0.2491 | 0.6914 | 0.2492 | 0.0171 | 0.0251 |
| Rushing yards | 2023 | baseline_logistic | 0.2744 | 0.7742 | xgb_clf_mono | 0.2560 | 0.7136 | 0.2401 | 0.6725 | 0.2406 | 0.1495 | 0.0835 |
| Rushing yards | 2024 | baseline_logistic | 0.2528 | 0.6992 | xgb_mkt | 0.2466 | 0.6863 | 0.2422 | 0.6765 | 0.2418 | 0.0410 | 0.0354 |
| Rushing yards | 2025 | baseline_logistic | 0.2519 | 0.6971 | xgb_mkt | 0.2547 | 0.7028 | 0.2496 | 0.6924 | 0.2494 | 0.0465 | 0.0439 |

### 3.2 Model head-to-head Brier and log loss (all three test seasons)
**Receptions**
| Model | Brier 2023 | Brier 2024 | Brier 2025 | LogLoss 2023 | LogLoss 2024 | LogLoss 2025 |
| --- | --- | --- | --- | --- | --- | --- |
| market | 0.2282 | 0.2319 | 0.2414 | 0.6475 | 0.6560 | 0.6758 |
| frozen_C2 | 0.2298 | 0.2323 | 0.2414 | 0.6508 | 0.6570 | 0.6757 |
| baseline_logistic | 0.2377 | 0.2537 | 0.2499 | 0.6744 | 0.7008 | 0.6929 |
| glm_poisson | 0.2429 | 0.2485 | 0.2518 | 0.6874 | 0.7008 | 0.7070 |
| glm_nb | 0.2431 | 0.2489 | 0.2523 | 0.6889 | 0.7021 | 0.7083 |
| ridge_gauss | 0.2358 | 0.2505 | 0.2575 | 0.6695 | 0.7061 | 0.7155 |
| xgb_l2 | 0.2416 | 0.2470 | 0.2507 | 0.6824 | 0.6936 | 0.7018 |
| lgb_l2 | 0.2465 | 0.2473 | 0.2521 | 0.6955 | 0.6939 | 0.7044 |
| xgb_poisson | 0.2397 | 0.2442 | 0.2507 | 0.6767 | 0.6866 | 0.7002 |
| lgb_poisson | 0.2431 | 0.2447 | 0.2512 | 0.6852 | 0.6874 | 0.7014 |
| xgb_l2_mono | 0.2443 | 0.2451 | 0.2518 | 0.6901 | 0.6895 | 0.7034 |
| lgb_l2_mono | 0.2507 | 0.2442 | 0.2526 | 0.7106 | 0.6876 | 0.7056 |
| xgb_clf | 0.2423 | 0.2507 | 0.2517 | 0.6812 | 0.6960 | 0.6973 |
| lgb_clf | 0.2492 | 0.2527 | 0.2541 | 0.6977 | 0.7017 | 0.7025 |
| xgb_clf_mono | 0.2392 | 0.2546 | 0.2532 | 0.6764 | 0.7035 | 0.7003 |
| lgb_clf_mono | 0.2461 | 0.2583 | 0.2585 | 0.6945 | 0.7124 | 0.7123 |
| xgb_resid | NA | 0.2382 | 0.2427 | NA | 0.6771 | 0.6787 |
| lgb_resid | NA | 0.2378 | 0.2429 | NA | 0.6733 | 0.6792 |
| xgb_mkt | NA | 0.2358 | 0.2426 | NA | 0.6647 | 0.6782 |
| lgb_mkt | NA | 0.2364 | 0.2420 | NA | 0.6664 | 0.6769 |

**Receiving yards**
| Model | Brier 2023 | Brier 2024 | Brier 2025 | LogLoss 2023 | LogLoss 2024 | LogLoss 2025 |
| --- | --- | --- | --- | --- | --- | --- |
| market | 0.2442 | 0.2460 | 0.2491 | 0.6815 | 0.6849 | 0.6914 |
| frozen_C2 | 0.2444 | 0.2462 | 0.2492 | 0.6817 | 0.6853 | 0.6916 |
| baseline_logistic | 0.2590 | 0.2534 | 0.2480 | 0.7228 | 0.7003 | 0.6892 |
| glm_poisson | 0.2774 | 0.2876 | 0.2839 | 0.7791 | 0.8029 | 0.7908 |
| glm_gamma | 0.2881 | 0.3045 | 0.3065 | 0.8140 | 0.8646 | 0.8734 |
| ridge_gauss | 0.2554 | 0.2673 | 0.2669 | 0.7126 | 0.7398 | 0.7354 |
| xgb_l2 | 0.2730 | 0.2932 | 0.2873 | 0.7612 | 0.8184 | 0.7923 |
| lgb_l2 | 0.2755 | 0.2949 | 0.2841 | 0.7658 | 0.8241 | 0.7840 |
| xgb_l2_mono | 0.2769 | 0.2991 | 0.2890 | 0.7677 | 0.8344 | 0.7950 |
| lgb_l2_mono | 0.2827 | 0.2970 | 0.2846 | 0.7819 | 0.8330 | 0.7846 |
| xgb_clf | 0.2583 | 0.2587 | 0.2554 | 0.7143 | 0.7127 | 0.7044 |
| lgb_clf | 0.2604 | 0.2616 | 0.2594 | 0.7204 | 0.7186 | 0.7135 |
| xgb_clf_mono | 0.2541 | 0.2606 | 0.2556 | 0.7067 | 0.7163 | 0.7052 |
| lgb_clf_mono | 0.2542 | 0.2653 | 0.2584 | 0.7078 | 0.7300 | 0.7115 |
| xgb_resid | NA | 0.2517 | 0.2514 | NA | 0.6979 | 0.6962 |
| lgb_resid | NA | 0.2489 | 0.2520 | NA | 0.6913 | 0.6974 |
| xgb_mkt | NA | 0.2511 | 0.2499 | NA | 0.6955 | 0.6930 |
| lgb_mkt | NA | 0.2486 | 0.2508 | NA | 0.6905 | 0.6948 |

**Rushing yards**
| Model | Brier 2023 | Brier 2024 | Brier 2025 | LogLoss 2023 | LogLoss 2024 | LogLoss 2025 |
| --- | --- | --- | --- | --- | --- | --- |
| market | 0.2401 | 0.2422 | 0.2496 | 0.6725 | 0.6765 | 0.6924 |
| frozen_C2 | 0.2406 | 0.2418 | 0.2494 | 0.6738 | 0.6755 | 0.6920 |
| baseline_logistic | 0.2744 | 0.2528 | 0.2519 | 0.7742 | 0.6992 | 0.6971 |
| glm_poisson | 0.3481 | 0.3473 | 0.3708 | 1.0308 | 1.0411 | 1.1440 |
| glm_gamma | 0.4165 | 0.3788 | 0.4265 | 1.3523 | 1.2627 | 1.4646 |
| ridge_gauss | 0.2759 | 0.2896 | 0.2820 | 0.7815 | 0.8292 | 0.8059 |
| xgb_l2 | 0.3559 | 0.3568 | 0.3590 | 1.0313 | 1.0442 | 1.0486 |
| lgb_l2 | 0.3486 | 0.3573 | 0.3615 | 1.0174 | 1.0494 | 1.0584 |
| xgb_l2_mono | 0.3485 | 0.3592 | 0.3668 | 1.0101 | 1.0454 | 1.0659 |
| lgb_l2_mono | 0.3393 | 0.3665 | 0.3665 | 0.9899 | 1.0649 | 1.0705 |
| xgb_clf | 0.2574 | 0.2612 | 0.2601 | 0.7129 | 0.7185 | 0.7142 |
| lgb_clf | 0.2622 | 0.2639 | 0.2654 | 0.7231 | 0.7253 | 0.7260 |
| xgb_clf_mono | 0.2560 | 0.2598 | 0.2605 | 0.7136 | 0.7157 | 0.7157 |
| lgb_clf_mono | 0.2606 | 0.2625 | 0.2615 | 0.7247 | 0.7221 | 0.7185 |
| xgb_resid | NA | 0.2476 | 0.2556 | NA | 0.6882 | 0.7052 |
| lgb_resid | NA | 0.2513 | 0.2558 | NA | 0.6985 | 0.7052 |
| xgb_mkt | NA | 0.2466 | 0.2547 | NA | 0.6863 | 0.7028 |
| lgb_mkt | NA | 0.2469 | 0.2547 | NA | 0.6869 | 0.7028 |

### 3.3 Calibration by price bucket (pooled 2023-2025, receiving yards; pred/obs)
| Price bucket | market n | market pred/obs | baseline_logistic n | baseline_logistic pred/obs | xgb_clf_mono n | xgb_clf_mono pred/obs | lgb_mkt n | lgb_mkt pred/obs | xgb_l2 n | xgb_l2 pred/obs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <.20 | 181 | 0.179/0.249 | 468 | 0.126/0.329 | 278 | 0.143/0.381 | 47 | 0.177/0.213 | 1610 | 0.146/0.402 |
| .20-.35 | 913 | 0.270/0.303 | 1380 | 0.296/0.421 | 2826 | 0.298/0.444 | 587 | 0.290/0.371 | 5158 | 0.272/0.452 |
| .35-.50 | 5634 | 0.481/0.457 | 10220 | 0.444/0.473 | 11128 | 0.434/0.491 | 6566 | 0.452/0.468 | 3141 | 0.450/0.493 |
| .50-.65 | 14165 | 0.508/0.509 | 8091 | 0.550/0.516 | 6313 | 0.552/0.499 | 7233 | 0.546/0.505 | 4706 | 0.576/0.496 |
| .65-.80 | 228 | 0.719/0.702 | 831 | 0.699/0.532 | 595 | 0.692/0.516 | 234 | 0.688/0.573 | 4150 | 0.719/0.523 |
| >=.80 | 24 | 0.818/0.750 | 155 | 0.866/0.619 | 5 | 0.819/0.800 | 4 | 0.820/1.000 | 2380 | 0.869/0.526 |

Pooled ECE (weighted across seasons; lower is better):
| Market | Model | Pooled ECE |
| --- | --- | --- |
| Receiving yards | market | 0.0095 |
| Receiving yards | frozen_C2 | 0.0154 |
| Receiving yards | xgb_mkt | 0.0312 |
| Receiving yards | lgb_mkt | 0.0330 |
| Receiving yards | lgb_resid | 0.0383 |
| Receiving yards | xgb_resid | 0.0436 |
| Receiving yards | baseline_logistic | 0.0485 |
| Receiving yards | xgb_clf_mono | 0.0734 |
| Receiving yards | xgb_l2 | 0.1648 |
| Receiving yards | lgb_l2 | 0.1669 |
| Receptions | market | 0.0087 |
| Receptions | frozen_C2 | 0.0170 |
| Receptions | lgb_mkt | 0.0218 |
| Receptions | xgb_mkt | 0.0225 |
| Receptions | lgb_resid | 0.0281 |
| Receptions | xgb_resid | 0.0294 |
| Receptions | baseline_logistic | 0.0461 |
| Receptions | xgb_clf_mono | 0.0517 |
| Receptions | xgb_l2 | 0.0573 |
| Receptions | lgb_l2 | 0.0694 |
| Rushing yards | frozen_C2 | 0.0081 |
| Rushing yards | market | 0.0190 |
| Rushing yards | xgb_resid | 0.0390 |
| Rushing yards | xgb_mkt | 0.0399 |
| Rushing yards | lgb_mkt | 0.0470 |
| Rushing yards | lgb_resid | 0.0521 |
| Rushing yards | xgb_clf_mono | 0.0733 |
| Rushing yards | baseline_logistic | 0.0752 |
| Rushing yards | lgb_l2 | 0.3195 |
| Rushing yards | xgb_l2 | 0.3224 |

Calibration reading: the vig-free market and frozen C2 are calibrated closest to observed outcomes (pooled ECE about 0.009-0.019 across markets depending on market/model; see table). Stat GBDT tails (for example `xgb_l2`) and direct monotone/classifier GBDTs are much more overconfident in extreme price buckets (predicted 0.85-0.87 versus observed about 0.53-0.56 in the >=0.80 bucket for receiving yards). Residual/market-feature GBDTs improve calibration over the raw stat GBDTs but still do not beat the market ECE in any market.

### 3.4 2026 forward stat accuracy (mean prediction; no 2026 prop odds in inputs)
| Market | Model | n | MAE | RMSE |
| --- | --- | --- | --- | --- |
| Receptions | xgb_l2_mono | 4725 | 1.0707 | 1.5709 |
| Receptions | lgb_l2_mono | 4725 | 1.0730 | 1.5679 |
| Receptions | xgb_l2 | 4725 | 1.0768 | 1.5659 |
| Receptions | ridge_gauss | 4725 | 1.0952 | 1.5732 |
| Receiving yards | xgb_l2_mono | 4725 | 14.0686 | 22.0111 |
| Receiving yards | lgb_l2_mono | 4725 | 14.1147 | 22.1085 |
| Receiving yards | xgb_l2 | 4725 | 14.1576 | 22.0353 |
| Receiving yards | ridge_gauss | 4725 | 14.3366 | 22.1236 |
| Rushing yards | xgb_l2_mono | 4725 | 6.6232 | 14.6256 |
| Rushing yards | lgb_l2_mono | 4725 | 6.7320 | 14.7335 |
| Rushing yards | lgb_l2 | 4725 | 6.7335 | 14.7103 |
| Rushing yards | ridge_gauss | 4725 | 6.8524 | 14.7224 |

The monotone XGBoost L2 mean model had the lowest 2026 MAE in all three markets, narrowly ahead of LightGBM monotone and unconstrained GBDTs. This is mean-accuracy only, not pricing edge against a market.

### 3.5 Model-selected legs, fee-adjusted ROI, and multiple testing
Selection rule: take the side (YES over or NO under) whose model probability exceeds vig-free market probability by more than 3 percentage points; ROI uses the book side price + Kalshi-style fee. All 478 selection rows are in `fs_nfl_model_selection.csv`; q-values are BH-corrected across that file.

- Models with positive fee-adjusted ROI in **all three** seasons (all-contracts segment): **0**.
- Best overall-segment selection by ROI per market-season (even the best is mostly negative):
| Market | Season | Model | n | Hit | Implied | Ask | Edge pp | Edge CI | ROI | ROI CI | q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Receptions | 2023 | ridge_gauss | 2540 | 0.5587 | 0.5239 | 0.5596 | 3.48 | 1.6 to 5.5 | -0.0348 | -6.758 to 0.018 | 0.0421 |
| Receptions | 2024 | xgb_mkt | 2470 | 0.5089 | 0.4806 | 0.5135 | 2.83 | 0.6 to 5.2 | -0.0461 | -8.739 to -0.219 | 0.2459 |
| Receptions | 2025 | xgb_l2 | 2337 | 0.5370 | 0.4987 | 0.5325 | 3.83 | 2.0 to 6.1 | -0.0280 | -6.082 to 1.382 | 0.0258 |
| Receiving yards | 2023 | frozen_C1 | 5121 | 0.5185 | 0.4896 | 0.5221 | 2.88 | 0.4 to 5.3 | -0.0433 | -8.889 to 0.227 | 0.2970 |
| Receiving yards | 2024 | frozen_C2 | 509 | 0.3143 | 0.2841 | 0.3056 | 3.03 | -1.0 to 7.7 | -0.0345 | -15.717 to 11.063 | 0.8168 |
| Receiving yards | 2025 | baseline_logistic | 4805 | 0.5401 | 0.4927 | 0.5252 | 4.74 | 2.3 to 7.2 | -0.0094 | -5.487 to 3.654 | 0.0258 |
| Rushing yards | 2023 | xgb_clf_mono | 2525 | 0.5228 | 0.4870 | 0.5193 | 3.57 | 0.8 to 6.3 | -0.0304 | -8.192 to 2.020 | 0.2258 |
| Rushing yards | 2024 | frozen_C2 | 445 | 0.6000 | 0.5420 | 0.5791 | 5.80 | -1.3 to 13.4 | 0.0022 | -11.610 to 12.964 | 0.6751 |
| Rushing yards | 2025 | frozen_C2 | 604 | 0.5298 | 0.4993 | 0.5322 | 3.05 | -3.9 to 9.1 | -0.0405 | -16.572 to 6.886 | 0.8880 |

Selection rows with BH q<0.05 (all segments in the selection family):
| season | Market | model | segment | n | hit_rate | implied | ask | edge_pp | edge_ci_lo | edge_ci_hi | roi | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025 | Receiving yards | lgb_l2 | high_alt_no | 1197 | 0.5940 | 0.5064 | 0.5397 | 8.76 | 5.41 | 12.35 | 0.0612 | 0.0007 |
| 2025 | Receiving yards | glm_poisson | high_alt_no | 1390 | 0.5734 | 0.5057 | 0.5390 | 6.77 | 3.62 | 9.65 | 0.0257 | 0.0021 |
| 2025 | Receiving yards | baseline_logistic | high_alt_no | 815 | 0.6025 | 0.5022 | 0.5352 | 10.02 | 5.57 | 14.00 | 0.0852 | 0.0021 |
| 2025 | Receiving yards | baseline_logistic | all | 4805 | 0.5401 | 0.4927 | 0.5252 | 4.74 | 2.26 | 7.25 | -0.0094 | 0.0258 |
| 2025 | Receiving yards | xgb_l2 | high_alt_no | 1143 | 0.5713 | 0.5065 | 0.5399 | 6.49 | 2.94 | 10.43 | 0.0204 | 0.0366 |
| 2025 | Receiving yards | lgb_l2_mono | high_alt_no | 1209 | 0.5724 | 0.5075 | 0.5411 | 6.48 | 3.24 | 10.47 | 0.0201 | 0.0366 |
| 2025 | Receiving yards | glm_gamma | high_alt_no | 1181 | 0.5656 | 0.5070 | 0.5404 | 5.87 | 2.04 | 9.07 | 0.0093 | 0.0455 |
| 2023 | Receptions | ridge_gauss | all | 2540 | 0.5587 | 0.5239 | 0.5596 | 3.48 | 1.58 | 5.49 | -0.0348 | 0.0421 |
| 2025 | Receptions | xgb_l2 | all | 2337 | 0.5370 | 0.4987 | 0.5325 | 3.83 | 2.02 | 6.13 | -0.0280 | 0.0258 |
| 2025 | Receptions | glm_poisson | all | 2464 | 0.5398 | 0.5031 | 0.5371 | 3.67 | 1.63 | 5.70 | -0.0311 | 0.0366 |

Reading the significant selection rows: the only positive-ROI q<0.05 cluster is receiving-yards `high_alt_no` in **2025** (for example lgb_l2: n=1197, hit 59.4% vs implied 50.6%, ROI +6.1%, q=0.0008; xgb_l2: ROI +2.0%, q=0.037). It is **not present in 2023 or 2024** (lgb_l2 high-alt-NO selection ROI -10.7% in 2023 and -10.2% in 2024; hitting 57.9% and 56.3% vs implied 59.0% and 56.8%), and it mirrors the 2025-only unconditional high-alt-NO anomaly above. It therefore **does not survive OOS across seasons**. The other q<0.05 rows with large n have negative fee-adjusted ROI (receptions 2023 ridge, 2025 glm_poisson/xgb_l2). No GBDT or baseline produced a robust positive-ROI selection in every test season.

**Head-to-head answer (Blaine's XGBoost question):** No. **No XGBoost or LightGBM model beat the best baseline AND the market on Brier/log loss in every test season** (2023, 2024, 2025), and in fact **no GBDT beat the vig-free market Brier in any of the nine market-season cells** (0 GBDT wins vs market). The closest GBDTs are the market-feature/residual models in 2024-2025 (they beat the simple GLM/logistic baselines on Brier in several cells), but they remain worse than `market_p` itself; 2023 classifiers/monotone GBDTs beat the simple baselines on receiving/rushing yards but still lose to the market. Baseline exceptions: `baseline_logistic` beat the market by a small amount in 1 cell(s) (Receiving yards 2025 (baseline_logistic, 0.2480 vs 0.2491)), which is not a consistent all-season win either. Monotone constraints helped the 2023 classifiers and the 2026 mean MAE, but did not consistently improve tail Brier/log loss in 2024-2025 and did not create a market edge.

## 4. 2026 forward check
Real NFL Kalshi player-prop legs found in `data/real_bets/` with player, line, side, and ask, graded against `nfl_week_2026.csv` outcomes. Unique legs after de-duplicating tickers: **65** across **10** games, all dated **2026-11-29**. All matched legs are NO side; there are no matching receptions prop legs with full line/ask fields.
| Market | Unique legs | Games | Side | Hit rate | Ask | Edge pp | Edge CI | ROI | ROI CI | Market Brier | Market LogLoss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Receiving yards | 40 | 8 | NO | 0.8250 | 0.8148 | 1.02 | -6.2 to 8.7 | -0.0060 | -9.396 to 8.680 | 0.1438 | 0.4604 |
| Rushing yards | 25 | 10 | NO | 0.6800 | 0.7976 | -11.76 | -35.0 to 11.4 | -0.1654 | -44.271 to 12.198 | 0.2442 | 0.7041 |

Forward model fit on those same legs (Brier/log loss on over outcome; selected rows also require model p_hit - ask > 3pp):
| Market | Model | n | Brier | LogLoss | ECE | Avg model p_hit |
| --- | --- | --- | --- | --- | --- | --- |
| Receiving yards | ridge_gauss | 40 | 0.1419 | 0.4499 | 0.0864 | 0.9114 |
| Receiving yards | ewma_nb | 40 | 0.1465 | 0.4764 | 0.0641 | 0.8891 |
| Receiving yards | lgb_l2 | 40 | 0.1486 | 0.4851 | 0.1010 | 0.9260 |
| Receiving yards | lgb_l2_mono | 40 | 0.1494 | 0.4899 | 0.0991 | 0.9241 |
| Rushing yards | lgb_mkt | 25 | 0.2182 | 0.6289 | 0.0466 | 0.7266 |
| Rushing yards | xgb_mkt | 25 | 0.2216 | 0.6364 | 0.0868 | 0.7375 |
| Rushing yards | xgb_clf | 25 | 0.2236 | 0.6398 | 0.0959 | 0.6145 |
| Rushing yards | xgb_clf_mono | 25 | 0.2257 | 0.6429 | 0.1301 | 0.5938 |

Forward selected legs (fee-adjusted ROI uses live_ask + Kalshi-style fee):
| Market | model | n_legs | n_games | hit_rate | ask | edge_pp | edge_ci_lo | edge_ci_hi | roi | model_p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Receiving yards | ewma_nb | 31 | 6 | 0.8065 | 0.8106 | -0.42 | -6.74 | 9.21 | -0.0242 | 0.9116 |
| Receiving yards | glm_poisson | 40 | 8 | 0.8250 | 0.8148 | 1.02 | -6.25 | 8.74 | -0.0060 | 0.9271 |
| Receiving yards | glm_gamma | 36 | 8 | 0.8056 | 0.8125 | -0.69 | -10.23 | 8.22 | -0.0272 | 0.9303 |
| Receiving yards | ridge_gauss | 32 | 8 | 0.8750 | 0.8137 | 6.13 | -3.44 | 14.44 | 0.0558 | 0.9318 |
| Receiving yards | xgb_l2 | 40 | 8 | 0.8250 | 0.8148 | 1.02 | -6.25 | 8.74 | -0.0060 | 0.9246 |
| Receiving yards | lgb_l2 | 40 | 8 | 0.8250 | 0.8148 | 1.02 | -6.25 | 8.74 | -0.0060 | 0.9260 |
| Receiving yards | xgb_l2_mono | 40 | 8 | 0.8250 | 0.8148 | 1.02 | -6.25 | 8.74 | -0.0060 | 0.9235 |
| Receiving yards | lgb_l2_mono | 40 | 8 | 0.8250 | 0.8148 | 1.02 | -6.25 | 8.74 | -0.0060 | 0.9241 |
| Rushing yards | ewma_nb | 25 | 10 | 0.6800 | 0.7976 | -11.76 | -34.95 | 11.43 | -0.1654 | 0.9516 |
| Rushing yards | glm_poisson | 24 | 10 | 0.6667 | 0.8050 | -13.83 | -35.41 | 8.72 | -0.1891 | 0.9484 |
| Rushing yards | ridge_gauss | 22 | 9 | 0.6364 | 0.8055 | -16.91 | -44.60 | 7.59 | -0.2261 | 0.9609 |
| Rushing yards | xgb_l2 | 24 | 10 | 0.6667 | 0.8050 | -13.83 | -35.41 | 8.72 | -0.1891 | 0.9537 |
| Rushing yards | lgb_l2 | 24 | 10 | 0.6667 | 0.8050 | -13.83 | -35.41 | 8.72 | -0.1891 | 0.9532 |
| Rushing yards | xgb_l2_mono | 24 | 10 | 0.6667 | 0.8050 | -13.83 | -35.41 | 8.72 | -0.1891 | 0.9563 |
| Rushing yards | lgb_l2_mono | 24 | 10 | 0.6667 | 0.8050 | -13.83 | -35.41 | 8.72 | -0.1891 | 0.9513 |

Caveats: the forward sample is one slate (2026-11-29), 10 games, 65 unique legs, wide clustered CIs, and mostly high-probability NO legs. Receiving-yards realised hit rate 82.5% vs ask 81.5% (ROI -0.6%); rushing-yards hit rate 68.0% vs ask 79.8% (ROI -16.5%). Model Brier wins on this tiny slate (for example lgb_mkt rush Brier 0.218 vs market 0.244, ridge_gauss receiving yards 0.142 vs market 0.144) are not statistically strong and do not validate a full 2026 season edge, which cannot be tested without 2026 prop odds.

## 5. Bottom line and limitations
- No filter (snap share, volume/shares, air yards/WOPR, spread/total/blowout, weather/dome/roof/wind, rest, home/away; low-alt YES or high-alt NO) survived BH correction across the pooled filter family (161 non-ALL tests; 167 pooled rows including ALL baselines); minimum q was 0.066. Raw signals (dome, away, wind>=10, low totals, underdog) are not OOS-stable and do not cover the book ask/vig + fee.
- No XGBoost or LightGBM model beat both the best baseline and the market on Brier/log loss in all three test seasons; no GBDT beat the market Brier in any market-season. Some 2024-2025 residual/market-feature GBDTs improve on simple baselines, and monotone XGBoost is best on 2026 mean MAE, but neither fact is a prop-pricing edge.
- Fee-adjusted ROI is negative in all pooled alt segments and for nearly all model selections. The one BH-significant positive-ROI cluster (2025 receiving-yards high-alt NO) is a 2025-only anomaly that fails in 2023 and 2024, so it does not survive OOS.
- Statistical caveats: 2023 tail classifiers use synthetic thresholds (no 2020-2022 prop odds); 2023 residual models do not exist; frozen C1/C2 are shipped reference forecasts, not strict walk-forward refits; contract prices are book odds, not Kalshi order-book asks; weather fields are missing for part of the sample (filled with medians/flags); negative yard plays prevent Poisson log-link GBDTs on yards; no injury/participation features were used; and 2026 has no prop market snapshot beyond the single Nov-29 real-leg slate.

## Files produced (all inside research/freebuff_runs/)
- `fs_nfl_build.py` — feature/contract dataset build (read-only inputs).
- `fs_nfl_dataset.parquet`, `fs_nfl_contracts_features.parquet`, `fs_nfl_dataset_summary.json` — prior-only features and contract join.
- `fs_nfl_eval.py` — walk-forward models, filter scan, bootstrap/BH, forward check.
- `fs_nfl_eval_log.txt`, `fs_nfl_eval.out` — run log.
- `fs_nfl_model_metrics.csv`, `fs_nfl_calibration.csv`, `fs_nfl_model_selection.csv`, `fs_nfl_filters.csv`, `fs_nfl_forward.csv`, `fs_nfl_forward_legs.csv` — full result tables.
- `fs_nfl_report.py` — this report generator.

## 6-line summary
1. Seasons present: player stats 2020-2026 (2026 through week 14); prop contracts 2023-2025 only; no 2020-2022 or 2026 prop odds, and 2026 forward check is only 65 real Kalshi legs on 2026-11-29.
2. Walk-forward tests: 2023 (mean models 2020-2022; synthetic tail thresholds), 2024 (trained through 2023 props), 2025 (trained through 2024 props); all features use earlier games only.
3. Filter scan: 161 non-ALL pooled filter tests (167 pooled rows including ALL) across low-alt YES and high-alt NO; 0 survive BH q<0.05 (min q 0.066) and 0 pass BH plus same-sign OOS across 2023, 2024, and 2025.
4. Alt segments lose after fees: pooled alt ROI ranges from -6% to -11% because book ask is 3-5pp above vig-free implied; no robust low-alt YES or high-alt NO filter edge was found.
5. GBDT benchmark: no XGBoost or LightGBM model beats both the best baseline and the market on Brier/log loss in every test season (and none beats market Brier in any market-season); 2024-2025 residual/market-feature GBDTs beat simple baselines only, and monotone XGBoost has the best 2026 stat MAE.
6. Model-selected fee-adjusted ROI is negative across seasons except a 2025-only receiving-yards high-alt-NO cluster that fails in 2023/2024; do not treat any tested NFL prop or alt-line edge as verified OOS after BH correction.
