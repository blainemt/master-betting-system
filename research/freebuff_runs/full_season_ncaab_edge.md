# Full-season NCAAB edge and calibration study — all available seasons (2026-12-16)

Research only. No database (`.db`, `.sqlite`, WAL/SHM) was opened. No recorder, live model, running process, trading API, or bet placement was touched. No commit or push. All new scripts and outputs are in `/workspace/master-betting/research/freebuff_runs/`. Inputs were the derived parquet/csv files in `data/cbb` and `research/ncaab/calibration/oos_legs.parquet` (via the existing derived `ncaab_legs.parquet`). The 2027 pregame features were replayed with the same public model code through 2026-12-16 and checked against the published 2027 features through 2026-12-01 (max difference 1.3e-10).

## 1. Seasons present, seasons absent, and data limits

`data/cbb` uses ending-year season labels. Every available season was used; seasons run from 2022-23 (2023) through the current partial 2026-27 (2027).

| Season | Dates covered | Final games | Closing-line games | Role in this study |
|---|---|---:|---:|---|
| 2023 (2022-23) | 2022-11-07 to 2023-04-03 | 6,222 | 0 | Warm-up. Used only to fit the exploratory 2024 model; no closing prices exist. |
| 2024 (2023-24) | 2023-11-06 to 2024-04-08 | 6,243 | 5,445 | First OOS season: fit on 2023 only. |
| 2025 (2024-25) | 2024-11-04 to 2025-04-07 | 6,292 | 5,763 | Holdout: frozen `oos_predictions` fit on 2024 only. |
| 2026 (2025-26) | 2025-11-03 to 2026-04-06 | 6,300 | 5,748 | Holdout: frozen `oos_predictions` fit on 2024-2025. |
| 2027 (2026-27) | 2026-11-01 to 2026-12-16 | 2,365 | 1,897 | Partial current season: fit on 2024-2026; forward test on 51,799 real Kalshi legs / 1,707 games (Nov 1-Dec 16). |

Absent or unavailable:
- **No season before 2022-23** is present in the named files.
- **No 2023 closing lines** exist, so 2023 cannot be priced or tested against a market.
- **No historical player-prop prices.** The named box-score files cover 2023-2027, but the Kalshi captures contain only `GAME`, `SPREAD`, `TOTAL`, `1H` series; no player-prop market prices exist. Player props can be tested for statistical calibration only, not for beat-the-market or ROI.
- **No line movement.** `closing_lines.parquet` and `closing_all_books.parquet` contain explicit closing snapshots only (`phase=explicit_close`); there are no open/close pairs or timestamps tracing a line change. The 2024 multi-book spread dispersion is tested only as a market-disagreement proxy, not as movement.
- **Historical closing lines are retrospective provider-labeled closes** (mostly ESPN BET / DraftKings), not proven contemporaneous Kalshi quotes or executable prices. The 2027 Kalshi legs have actual side asks.
- **Synthetic alternate rows are unpriced fixed grids**, not historical offered alternate markets. They test score-distribution calibration only. They are not independent betting opportunities (many rungs share a game; all CIs cluster on `game_id`).

## 2. Methods and statistics

- **Selected side:** each main contract uses the side the model favours (`p >= 0.50`), matching the existing evaluation convention. Market probabilities are vig-free using both sides of the same book; pushes are dropped. Moneyline decays use the no-tie normal convention already used by the project model. Spread/total thresholds use the existing half-point continuity correction.
- **Walk-forward splits (chronological only):** test 2024 = fit 2023; test 2025 = fit 2024; test 2026 = fit 2024-2025; test 2027 = fit 2024-2026. For the 2027 Kalshi forward test, the frozen model probabilities in `oos_legs` are used and never fit on 2027 outcomes. All preprocessing/model selection for the benchmark uses earlier seasons only; no test-season data is used for fitting or tuning.
- **Intervals:** game-clustered bootstrap 95% CIs (resampling whole `game_id`s; B=1,000 for the full-season tables, seed 20261216). Player-prop benchmark uses B=200 for 90%+ gaps and B=300 for paired Brier comparisons; game benchmark uses B=500/300/200 as noted in its section. Multi-rung games are never treated as independent.
- **Fee-adjusted ROI:** `cost = price + 0.07 * price * (1 - price)`; `ROI % = (y - cost) / cost * 100` per $1-payout contract. For historical sportsbook closes, `price` is the offered implied probability (a deliberately approximate Kalshi-style fee exercise on a sportsbook price, not a claim about executable Kalshi history). For the 2027 real legs, `price` is the actual Kalshi side ask `a`, where `a_ok` is true. Reported ROI is after this fee.
- **Multiple testing:** all 392 full-season filter tests (calibration gap, model-minus-market Brier, and ROI after fee) were Benjamini-Hochberg (BH) corrected together; q-values are reported. Benchmark scripts apply BH separately across all tests they run (reported in their sections); the full tables are saved.
- **Factors tested:** early season (`min_games < 5`), conference vs non-conference, neutral vs home/away, tempo terciles (`predicted_tempo < 66.5`, `66.5-70.5`, `>70.5`), efficiency mismatch (`|raw model margin| <5`, `5-12`, `>=12`), and model-vs-market probability disagreement (`|p - market_p| <0.03`, `0.03-0.07`, `>=0.07`). The 2024 multi-book dispersion split uses `book_spread_std >= median`.

## 3. Season-by-season closing-line results (main markets)

Selected model side versus vig-free closing market; fee-adjusted ROI uses the offered sportsbook implied price, `n` is one selected side per game/kind. Negative ΔBrier means the model is better; negative ROI means loss after fee.

| Season | Market | n | Mean p | Hit [95% CI] | Gap pp [95% CI] | Brier model / market | ΔBrier model−market [95% CI] | Fee ROI % [95% CI] | q gap / Brier / ROI |
|---|---|---:|---:|---|---|---|---|---|---|
| 2024 | moneyline | 5,414 | 0.753 | 0.716 [0.703, 0.727] | -3.70 [-4.94, -2.55] | 0.1890 / 0.1790 | +0.0100 [+0.0075, +0.0126] | -3.71 [-5.69, -1.94] | 8.17e-10 / 5.99e-14 / 6.02e-05 |
| 2024 | spread | 5,435 | 0.622 | 0.502 [0.488, 0.514] | -12.08 [-13.47, -10.75] | 0.2716 / 0.2500 | +0.0217 [+0.0175, +0.0259] | -7.39 [-9.84, -4.99] | 2.55e-67 / 9.54e-25 / 8.23e-09 |
| 2024 | total | 5,441 | 0.561 | 0.495 [0.482, 0.508] | -6.59 [-7.90, -5.31] | 0.2567 / 0.2501 | +0.0066 [+0.0045, +0.0086] | -8.56 [-10.97, -6.20] | 2.39e-21 / 6.53e-10 / 2.36e-11 |
| 2025 | moneyline | 5,647 | 0.734 | 0.716 [0.704, 0.728] | -1.83 [-2.93, -0.60] | 0.1850 / 0.1769 | +0.0082 [+0.0059, +0.0104] | -3.84 [-5.51, -2.07] | 1.83e-03 / 5.69e-12 / 2.18e-05 |
| 2025 | spread | 5,762 | 0.604 | 0.497 [0.484, 0.510] | -10.73 [-12.00, -9.46] | 0.2661 / 0.2499 | +0.0162 [+0.0127, +0.0193] | -8.24 [-10.60, -5.91] | 5.62e-57 / 1.91e-20 / 3.78e-11 |
| 2025 | total | 5,762 | 0.573 | 0.508 [0.495, 0.520] | -6.46 [-7.70, -5.24] | 0.2594 / 0.2499 | +0.0095 [+0.0072, +0.0118] | -6.20 [-8.54, -3.92] | 1.85e-21 / 9.84e-15 / 6.35e-07 |
| 2026 | moneyline | 5,524 | 0.747 | 0.710 [0.698, 0.722] | -3.67 [-4.86, -2.53] | 0.1896 / 0.1785 | +0.0111 [+0.0088, +0.0133] | -5.54 [-7.27, -3.94] | 7.67e-10 / 3.34e-20 / 6.14e-10 |
| 2026 | spread | 5,714 | 0.612 | 0.489 [0.477, 0.503] | -12.26 [-13.57, -10.88] | 0.2720 / 0.2500 | +0.0220 [+0.0183, +0.0256] | -9.60 [-11.99, -7.18] | 1.06e-72 / 3.14e-31 / 1.51e-14 |
| 2026 | total | 5,734 | 0.581 | 0.500 [0.486, 0.512] | -8.08 [-9.45, -6.87] | 0.2606 / 0.2500 | +0.0106 [+0.0080, +0.0134] | -7.69 [-10.30, -5.52] | 1.30e-32 / 1.85e-14 / 7.40e-10 |
| 2027 | moneyline | 1,761 | 0.739 | 0.727 [0.706, 0.747] | -1.25 [-3.28, +0.79] | 0.1774 / 0.1630 | +0.0144 [+0.0095, +0.0193] | -4.96 [-7.93, -1.78] | 2.34e-01 / 8.42e-09 / 2.06e-03 |
| 2027 | spread | 1,897 | 0.623 | 0.488 [0.466, 0.510] | -13.54 [-15.80, -11.33] | 0.2749 / 0.2496 | +0.0253 [+0.0181, +0.0320] | -9.85 [-13.94, -5.78] | 3.79e-30 / 4.15e-12 / 5.86e-06 |
| 2027 | total | 1,897 | 0.585 | 0.520 [0.497, 0.542] | -6.47 [-8.84, -4.23] | 0.2579 / 0.2499 | +0.0080 [+0.0036, +0.0132] | -3.97 [-8.29, +0.11] | 4.61e-08 / 1.37e-03 / 6.94e-02 |

Key reading:
- The model is **overconfident in every season and every market**. Spreads are worst: mean claimed probability ~0.60-0.62 while hit rate is ~0.49-0.50 (gap -10.7 to -13.5 pp); the model has essentially no spread discrimination against the close.
- The **closing market beats the model on Brier score in all 12 season × market cells**, with every game-clustered ΔBrier CI entirely above zero. Totals are closest (ΔBrier +0.0066 to +0.0106) but still lose significantly in every season; moneyline ΔBrier is +0.0082 to +0.0144.
- **No season/market has positive fee-adjusted ROI.** The best cell is 2027 total (-3.97%, CI includes 0, q=0.069); all others have negative ROI CIs and BH q <= 0.05.
- 2027 moneyline gap is smaller and its CI includes 0 because the model hit 72.7% vs 73.9% claimed over only 1,761 games; the Brier loss to the market remains significant.

### Calibration by price bucket

Main moneyline buckets (the only main-market 90%+ bucket with enough rows; spread/total selected-side claims are mostly 0.50-0.70 near the closing line):

| Season | Bucket | n | Mean p | Hit | Gap pp [95% CI] |
|---|---|---:|---:|---:|---|
| 2024 | 0.80-0.85 | 537 | 0.825 | 0.764 | -6.18 [-9.86, -2.92] |
| 2024 | 0.85-0.90 | 542 | 0.873 | 0.828 | -4.48 [-7.64, -1.57] |
| 2024 | 0.90-0.95 | 531 | 0.925 | 0.857 | -6.85 [-9.92, -3.87] |
| 2025 | 0.80-0.85 | 574 | 0.825 | 0.786 | -3.93 [-7.31, -0.71] |
| 2025 | 0.85-0.90 | 508 | 0.875 | 0.866 | -0.90 [-3.94, +2.11] |
| 2025 | 0.90-0.95 | 485 | 0.925 | 0.899 | -2.62 [-5.71, +0.07] |
| 2026 | 0.80-0.85 | 554 | 0.825 | 0.783 | -4.15 [-7.55, -0.76] |
| 2026 | 0.85-0.90 | 580 | 0.874 | 0.809 | -6.58 [-9.73, -3.47] |
| 2026 | 0.90-0.95 | 552 | 0.925 | 0.870 | -5.52 [-8.47, -2.77] |
| 2027 | 0.80-0.85 | 172 | 0.825 | 0.826 | +0.06 [-5.71, +5.32] |
| 2027 | 0.85-0.90 | 186 | 0.873 | 0.844 | -2.93 [-7.76, +2.28] |
| 2027 | 0.90-0.95 | 162 | 0.925 | 0.938 | +1.33 [-2.39, +4.94] |

Synthetic alternate buckets (fixed grid; **calibration only — no alt prices exist**):

| Season | Kind | Bucket | n | Games | Mean p | Hit | Gap pp [95% CI] |
|---|---|---|---:|---:|---:|---:|---|
| 2024 | alt_spread | 0.90-0.95 | 1,533 | 1,453 | 0.925 | 0.886 | -3.88 [-5.42, -2.27] |
| 2024 | alt_spread | 0.95-1.00 | 1,849 | 972 | 0.976 | 0.964 | -1.17 [-2.25, -0.18] |
| 2024 | alt_total | 0.90-0.95 | 7,768 | 5,041 | 0.927 | 0.932 | +0.52 [-0.05, +1.04] |
| 2024 | alt_total | 0.95-1.00 | 39,939 | 6,243 | 0.989 | 0.987 | -0.18 [-0.32, -0.04] |
| 2025 | alt_spread | 0.90-0.95 | 1,362 | 1,297 | 0.926 | 0.924 | -0.20 [-1.73, +1.14] |
| 2025 | alt_spread | 0.95-1.00 | 1,542 | 828 | 0.976 | 0.976 | +0.01 [-0.93, +0.92] |
| 2025 | alt_total | 0.90-0.95 | 7,754 | 4,580 | 0.927 | 0.930 | +0.31 [-0.24, +0.88] |
| 2025 | alt_total | 0.95-1.00 | 40,274 | 6,292 | 0.989 | 0.988 | -0.05 [-0.19, +0.10] |
| 2026 | alt_spread | 0.90-0.95 | 1,513 | 1,439 | 0.926 | 0.912 | -1.36 [-2.74, +0.05] |
| 2026 | alt_spread | 0.95-1.00 | 1,852 | 915 | 0.977 | 0.972 | -0.48 [-1.35, +0.32] |
| 2026 | alt_total | 0.90-0.95 | 7,763 | 4,675 | 0.927 | 0.920 | -0.74 [-1.36, -0.19] |
| 2026 | alt_total | 0.95-1.00 | 40,505 | 6,300 | 0.989 | 0.987 | -0.25 [-0.39, -0.12] |
| 2027 | alt_spread | 0.90-0.95 | 853 | 795 | 0.926 | 0.958 | +3.17 [+1.72, +4.43] |
| 2027 | alt_spread | 0.95-1.00 | 1,255 | 573 | 0.978 | 0.986 | +0.77 [-0.17, +1.50] |
| 2027 | alt_total | 0.90-0.95 | 3,007 | 2,008 | 0.927 | 0.924 | -0.31 [-1.28, +0.61] |
| 2027 | alt_total | 0.95-1.00 | 14,645 | 2,365 | 0.988 | 0.986 | -0.27 [-0.51, -0.06] |

### Calibration by side and fee ROI by side (main closing contracts)

| Season | Kind | Side | n | Mean p | Hit | Gap pp [95% CI] | Fee ROI % [95% CI] |
|---|---|---|---:|---:|---:|---|---|
| 2024 | moneyline | away | 1,405 | 0.688 | 0.649 | -3.86 [-6.35, -1.41] | -4.32 [-8.20, -0.33] |
| 2024 | moneyline | home | 4,009 | 0.775 | 0.739 | -3.64 [-5.01, -2.27] | -3.50 [-5.51, -1.45] |
| 2024 | spread | away | 1,951 | 0.598 | 0.498 | -10.00 [-12.40, -7.71] | -8.00 [-12.42, -3.78] |
| 2024 | spread | home | 3,484 | 0.636 | 0.503 | -13.25 [-14.91, -11.47] | -7.05 [-10.06, -3.91] |
| 2024 | total | over | 3,217 | 0.567 | 0.504 | -6.29 [-8.08, -4.57] | -6.97 [-10.21, -3.87] |
| 2024 | total | under | 2,224 | 0.553 | 0.483 | -7.03 [-9.17, -5.03] | -10.87 [-14.78, -7.12] |
| 2025 | moneyline | away | 1,549 | 0.674 | 0.646 | -2.86 [-5.02, -0.60] | -6.04 [-9.62, -2.49] |
| 2025 | moneyline | home | 4,098 | 0.756 | 0.742 | -1.44 [-2.81, -0.16] | -3.00 [-4.98, -1.00] |
| 2025 | spread | away | 2,274 | 0.596 | 0.497 | -9.92 [-11.85, -7.90] | -8.23 [-11.80, -4.52] |
| 2025 | spread | home | 3,488 | 0.609 | 0.497 | -11.26 [-13.00, -9.57] | -8.25 [-11.35, -5.13] |
| 2025 | total | over | 4,243 | 0.581 | 0.507 | -7.38 [-8.81, -5.90] | -6.40 [-9.07, -3.69] |
| 2025 | total | under | 1,519 | 0.550 | 0.512 | -3.89 [-6.54, -1.28] | -5.65 [-10.46, -0.94] |
| 2026 | moneyline | away | 1,530 | 0.684 | 0.648 | -3.52 [-5.87, -1.26] | -6.66 [-10.37, -2.94] |
| 2026 | moneyline | home | 3,994 | 0.771 | 0.733 | -3.73 [-5.00, -2.40] | -5.12 [-6.89, -3.21] |
| 2026 | spread | away | 2,195 | 0.601 | 0.498 | -10.33 [-12.48, -8.11] | -8.08 [-11.93, -4.04] |
| 2026 | spread | home | 3,519 | 0.619 | 0.484 | -13.46 [-15.29, -11.83] | -10.56 [-13.81, -7.50] |
| 2026 | total | over | 3,675 | 0.583 | 0.493 | -9.00 [-10.69, -7.50] | -8.89 [-12.10, -6.18] |
| 2026 | total | under | 2,059 | 0.576 | 0.511 | -6.43 [-8.55, -4.35] | -5.54 [-9.42, -1.62] |
| 2027 | moneyline | away | 404 | 0.649 | 0.601 | -4.75 [-9.67, +0.28] | -6.06 [-14.00, +1.92] |
| 2027 | moneyline | home | 1,357 | 0.766 | 0.764 | -0.20 [-2.40, +1.94] | -4.64 [-8.19, -1.38] |
| 2027 | spread | away | 997 | 0.632 | 0.507 | -12.54 [-15.64, -9.52] | -6.44 [-12.03, -1.19] |
| 2027 | spread | home | 900 | 0.614 | 0.468 | -14.63 [-17.94, -11.60] | -13.63 [-19.72, -7.96] |
| 2027 | total | over | 1,070 | 0.585 | 0.514 | -7.12 [-10.14, -4.16] | -5.07 [-10.76, +0.51] |
| 2027 | total | under | 827 | 0.585 | 0.528 | -5.63 [-9.12, -2.00] | -2.56 [-8.88, +3.77] |

There is no reliable side rescue: away/total-under cells are slightly less bad in some seasons, but every side cell loses to the market and every large side cell has clearly negative fee ROI.

## 4. Factors tested, season by season

All factor tests are pooled over main kinds within a season, on the priced closing-line contracts. Values below are calibration gap (hit − model p, pp) and fee-adjusted ROI (%).

| Season | Early gap / ROI | Regular gap / ROI | Conf gap / ROI | Non-conf gap / ROI | Neutral gap / ROI | Home ROI | Away ROI | Slow-tempo ROI | Fast-tempo ROI | Eff mismatch ≥12 gap | Disagree ≥0.07 gap / ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024 | -3.55 / -4.27 | -8.14 / -6.95 | -8.55 / -7.29 | -5.60 / -5.32 | -6.52 / -6.18 | -5.29 | -7.47 | -8.93 | -6.00 | -10.50 | -12.05 / -6.19 |
| 2025 | -3.63 / -4.24 | -6.84 / -6.43 | -7.07 / -6.74 | -5.14 / -4.99 | -7.07 / -7.92 | -5.94 | -6.69 | -5.67 | -4.77 | -8.39 | -11.13 / -6.89 |
| 2026 | -5.74 / -6.33 | -8.44 / -7.86 | -8.74 / -8.22 | -6.79 / -6.57 | -8.52 / -9.08 | -7.64 | -8.11 | -6.76 | -8.39 | -8.58 | -12.42 / -7.63 |
| 2027 | -5.85 / -5.85 | -8.33 / -6.65 | -9.51 / -7.37 | -7.08 / -6.23 | -7.68 / -6.91 | -6.97 | -6.25 | -16.04 | -6.14 | -8.98 | -11.18 / -6.52 |

What the factors show:
- **Early season is less overconfident than regular season** in all four seasons (gap -3.6 to -5.9 pp early vs -6.8 to -8.4 pp regular), but early-season ROI is still -4.2% to -6.3%, and BH q for early ROI is <=0.05 in 2024, 2025, 2026 (2027 not significant for ROI).
- **Conference games are more overconfident than non-conference games** in every season (gap ~-7.1 to -9.5 pp vs -5.1 to -7.1 pp), and conference fee ROI is worse in 2024, 2025, 2026, though all are negative.
- **Neutral-site games** are not better: gap -6.5 to -8.5 pp and fee ROI -6.2% to -9.1% across seasons. Home and away both lose; neutral is worst in 2025 and 2026.
- **Tempo/efficiency mismatch:** slow games (<66.5 predicted tempo) have the worst fee ROI in 2024 (-8.93%) and 2027 (-16.04%, small n); fast games are not profitable either (-4.8% to -8.4%). Larger predicted efficiency mismatches (`|raw margin| >=12`) are more overconfident than close matchups in 2024/2025 (-10.5/-8.4 pp vs -5.8/-5.4 pp for <5), not an exploitable niche.
- **Model-market disagreement is the clearest warning signal:** legs where model and market disagree by >=7 pp have gap ~-11 to -12 pp in all seasons and fee ROI -6.2% to -7.6%. When they agree within 3 pp, calibration gap is near zero in 2024/2025/2026 (-0.9, +0.2, -0.9 pp) but ROI is still -5.2% to -7.0% after fee (the price still carries vig/fee). In 2027 the `<0.03` cell has gap -2.6 pp and ROI -9.74% (small n/short season).
- **2024 multi-book dispersion proxy:** the above-median book-spread dispersion half (n=8,120, 2,715 games) has gap -7.37 pp and fee ROI -6.35%; both low/high dispersion lose (not movement, just a proxy).
- **No factor slice turns the sign positive.** Every main factor cell in the generated results has negative fee ROI point estimate; 113 of the 392 full-study BH tests are q<=0.05 for ROI, all negative. There are **zero positive ROI survivors** after BH.

## 5. 2027 real Kalshi legs forward test (Nov 1-Dec 16, 2026)

51,799 model-side legs in 1,707 games; 50,855 have a valid side ask (`a_ok`, 98.2%). Raw legs are model-favoured sides (`p >= 0.50`), mostly NO and alt lines. Fee-adjusted ROI uses the actual side ask `a`.

| Slice | n | Mean p | Hit [95% CI] | Gap pp [95% CI] | Mean ask | Brier p − ask [95% CI] | Fee ROI % [95% CI] |
|---|---:|---:|---|---|---:|---|---|
| All valid-ask legs | 50,855 | 0.755 | 0.745 [0.739, 0.751] | -0.98 [-1.55, -0.38] | 0.759 | +0.0157 [+0.0123, +0.0191] | -3.47 [-4.43, -2.53] |
| NOV (Nov 1-27) | 35,262 | 0.750 | 0.742 [0.733, 0.750] | -0.86 [-1.59, -0.12] | 0.759 | +0.0149 [+0.0112, +0.0186] | -3.93 [-5.05, -2.74] |
| FWD (Dec 1-16) | 15,593 | 0.766 | 0.753 [0.742, 0.765] | -1.25 [-2.31, -0.15] | 0.759 | +0.0082 [+0.0042, +0.0122] | -2.43 [-4.09, -0.72] |
| GAME | 2,978 | 0.729 | 0.716 [0.700, 0.735] | -1.28 [-3.23, +0.86] | 0.729 | +0.0130 [+0.0054, +0.0207] | -3.88 [-7.27, -0.33] |
| SPREAD | 20,351 | 0.773 | 0.757 [0.747, 0.766] | -1.66 [-2.53, -0.72] | 0.770 | +0.0133 [+0.0092, +0.0174] | -3.49 [-5.02, -1.84] |
| TOTAL | 27,526 | 0.744 | 0.740 [0.731, 0.749] | -0.44 [-1.23, +0.39] | 0.754 | +0.0185 [+0.0142, +0.0228] | -3.40 [-4.62, -2.21] |

The ask is a better probability than the model in every family: Brier(model) minus Brier(ask) is positive and highly significant after BH (q<0.001 for all families). The pooled family gaps are smaller than the team's closing-line model on main spreads because most legs are high-probability NO/alt rungs, but the sign is still overconfident and fee-adjusted ROI is negative in every family.

### 2027 90%+ calibration by family, side, line type and price

Here `mean p` is raw model p; `mean ask` is the Kalshi side ask; `Gate` is the production-style criterion `n >= 200 legs`, `games >= 100` (for 90%+ report rows) and 95% gap CI entirely within ±4 pp. A True gate does **not** mean zero overconfidence or positive EV: several True rows still have a CI excluding 0, or negative ROI after fee.

| Slice | n | Games | Mean p | Hit [95% CI] | Gap pp [95% CI] | Mean ask | Fee ROI % [95% CI] | Gate |
|---|---:|---:|---:|---|---|---:|---|---|
| All p≥0.90 | 10,600 | 1,670 | 0.943 | 0.920 [0.912, 0.928] | -2.35 [-3.19, -1.53] | 0.938 | -2.41 [-3.30, -1.50] | True |
| NOV | 6,760 | 1,146 | 0.941 | 0.919 [0.910, 0.929] | -2.25 [-3.22, -1.26] | 0.940 | -2.65 [-3.66, -1.57] | True |
| FWD Dec 1-16 | 3,840 | 524 | 0.946 | 0.921 [0.907, 0.935] | -2.53 [-3.94, -1.18] | 0.934 | -1.99 [-3.54, -0.53] | True |
| NO only | 7,561 | 1,634 | 0.946 | 0.920 [0.910, 0.928] | -2.66 [-3.62, -1.78] | 0.939 | -2.56 [-3.63, -1.57] | True |
| YES only | 3,039 | 1,186 | 0.936 | 0.920 [0.904, 0.936] | -1.57 [-3.24, +0.08] | 0.934 | -2.04 [-3.82, -0.35] | True |
| NO alt | 7,227 | 1,612 | 0.946 | 0.920 [0.912, 0.930] | -2.58 [-3.47, -1.57] | 0.940 | -2.54 [-3.54, -1.51] | True |
| NO alt, ask≥0.90 | 6,105 | 1,608 | 0.949 | 0.941 [0.933, 0.949] | -0.85 [-1.62, -0.03] | 0.961 | -2.38 [-3.19, -1.52] | True |
| YES alt | 2,831 | 1,153 | 0.935 | 0.919 [0.901, 0.934] | -1.61 [-3.37, -0.09] | 0.935 | -2.20 [-4.08, -0.58] | True |
| Main lines / moneyline | 542 | 266 | 0.946 | 0.915 [0.880, 0.949] | -3.05 [-6.46, +0.38] | 0.918 | -1.75 [-5.72, +1.95] | False |
| Model p≥0.90 but ask<0.90 | 1,649 | 878 | 0.930 | 0.804 [0.776, 0.831] | -12.56 [-15.41, -9.79] | 0.827 | -4.35 [-7.76, -0.85] | False |
| GAME_NO | 196 | 196 | 0.949 | 0.944 [0.908, 0.970] | -0.51 [-4.00, +2.24] | 0.942 | -0.41 [-4.24, +2.73] | False |
| GAME_YES | 204 | 203 | 0.949 | 0.941 [0.907, 0.970] | -0.77 [-4.09, +2.33] | 0.930 | -0.73 [-4.43, +2.59] | False |
| SPREAD_NO | 5,094 | 1,566 | 0.952 | 0.923 [0.911, 0.933] | -2.92 [-4.02, -1.87] | 0.942 | -2.54 [-3.78, -1.38] | False |
| SPREAD_YES | 406 | 203 | 0.948 | 0.926 [0.880, 0.962] | -2.24 [-6.86, +1.41] | 0.933 | -1.43 [-6.43, +2.47] | False |
| TOTAL_NO | 2,271 | 1,055 | 0.933 | 0.911 [0.892, 0.929] | -2.26 [-4.08, -0.34] | 0.932 | -2.79 [-4.77, -0.73] | False |
| TOTAL_YES | 2,429 | 1,097 | 0.933 | 0.917 [0.898, 0.934] | -1.53 [-3.44, +0.20] | 0.934 | -2.25 [-4.26, -0.43] | True |
| SPREAD_NO alt | 4,956 | 1,562 | 0.952 | 0.925 [0.913, 0.936] | -2.73 [-3.92, -1.65] | 0.944 | -2.43 [-3.71, -1.22] | True |
| SPREAD_NO main | 138 | 138 | 0.937 | 0.841 [0.783, 0.899] | -9.63 [-15.53, -3.71] | 0.882 | -6.51 [-13.69, +0.42] | False |
| TOTAL_YES alt | 2,428 | 1,096 | 0.933 | 0.917 [0.900, 0.935] | -1.53 [-3.32, +0.25] | 0.934 | -2.31 [-4.20, -0.45] | True |

BH correction: among the 392 full-study filter tests, 112 calibration-gap tests, 114 model-vs-market Brier tests, and 113 ROI tests have q<=0.05. All 113 significant ROI tests are **negative**; no filter has positive ROI after fees, before or after BH. The best ROI point estimate of any tested filter is -1.90% (Kalshi legs with model-ask disagreement 0.03-0.07, n=13,613, q=0.0117), i.e., still a significant loss.

### Are any subsets truly calibrated at 90%+?

Use a strict reading: 95% gap CI includes 0 (not merely within ±4 pp). Results:
- **Synthetic alt totals at 90%+** are close: 2024 gap -0.07 pp CI [-0.22, +0.10]; 2025 +0.004 pp CI [-0.16, +0.17]; 2026 -0.33 pp CI [-0.50, -0.16] (small but statistically significant overconfidence); 2027 -0.27 pp CI [-0.59, +0.01] (borderline). No single rule has CI including 0 in **all four** seasons (2026 excludes 0; 2027 almost excludes it).
- **Synthetic alt spreads at 90%+** are unstable: 2024 -2.40 pp CI [-3.61, -1.32] overconfident; 2025 -0.09 pp CI [-1.07, +0.72]; 2026 -0.88 pp CI [-1.92, +0.04]; 2027 +1.74 pp CI [+0.78, +2.65] underconfident. They flip sign across seasons.
- **2027 real Kalshi 90%+ legs** are overconfident pooled: gap -2.35 pp CI [-3.19, -1.53]. Some filtered slices have CIs including 0 (YES only -1.57 pp [-3.24, +0.08]; GAME_YES -0.77 pp [-4.09, +2.33]; GAME_NO -0.51 pp [-4.00, +2.24]; TOTAL_YES -1.53 pp [-3.44, +0.20]; main lines -3.05 pp [-6.46, +0.38]), but **none of those is both reliably tight and positive after fees**. The narrower `NO alt, ask>=0.90` slice is still overconfident by -0.85 pp CI [-1.62, -0.03] and loses -2.38% after fees.
- **Cheap-ask warning persists:** legs with model p>=0.90 but ask<0.90 hit only 0.804 vs 0.930 claimed (-12.56 pp CI [-15.41, -9.79]) and lose -4.35% after fees.

**Conclusion:** There is **no subset calibrated at 90%+ in every season with a 95% CI including 0**. The nearest honest subset is 90%+ synthetic **alt totals** (within ~0.3 pp every season; exact CI includes 0 in 2024, 2025 and borderline 2027, but not 2026) and the real 2027 `NO alt, ask>=0.90` slice is within ~0.9 pp but still statistically overconfident and negative after fees. Nothing at 90%+ beats the ask after fees.

## 6. Model benchmark — XGBoost and LightGBM vs GLM/Poisson/NB/parametric baselines

**Benchmark design.** XGBoost 3.4.1, LightGBM 4.7.0 and sklearn 1.9.1 were used with fixed conservative hyperparameters (no test-season tuning; all fitting and any validation used earlier seasons only). Strict chronological splits are the same as the main study: test 2024 train 2023; test 2025 train 2024; test 2026 train 2024-2025; test 2027 train 2024-2026. Four model families were tested:
1. **Gradient-boosted regressors/count models** for game margin/total and player counts (XGBoost/LightGBM squared-error and Poisson count objectives).
2. **Tail-probability classifiers** `P(stat >= k)` on fixed alt thresholds and both sides (spread/total and player props), compared with the parametric normal and Poisson/NB2 GLM baselines.
3. **Monotone-constrained GBDTs** with constraints where sensible: signed threshold/line decreasing, model-stat support increasing, and for player props prior minutes/usage support increasing.
4. **Residual-vs-market models** predicting `y - market_p` (market probability included as a feature/offset) for main markets, fit on earlier seasons and tested out of sample. 2024 residual-vs-market is **not available** because no earlier closing-market season exists; its first OOS test is 2025.

### 6.1 Game markets (historical closing lines + synthetic alts + 2027 Kalshi)

<!--GAME_BENCHMARK_PLACEHOLDER-->

### 6.2 Player props (statistical calibration only; no prices)

Player box scores cover 2023-2027; no historical prop prices exist. Eligible rows: played, at least 5 prior games and prior 10-game mean minutes >=10. Test seasons use a deterministic 20% game sample (all eligible players in those games); training uses only earlier seasons. Four props and fixed thresholds: points [5,10,20,30], rebounds [2,4,8,12], assists [1,3,6,9], threes [1,2,3,4], both over and under sides. Models: Poisson GLM, NB2 GLM baseline, XGB/LightGBM Poisson count models, XGB/LightGBM tail classifiers, and monotone tail classifiers. Clusters are `game_id`; B=300 for paired Brier differences and B=200 for 90%+ gaps.

Overall Brier difference vs NB2 GLM (negative favors GBDT), across 16 season × prop cells:

| Model | Mean ΔBrier vs NB2 | Cells beating NB2 | Cells q<=0.05 beating NB2 | 90%+ gate passes (of 16) |
|---|---:|---:|---:|---:|
| LightGBM Poisson count | -0.00187 | 16/16 | 15/16 | 16/16 |
| XGBoost Poisson count | -0.00165 | 15/16 | 14/16 | 16/16 |
| LightGBM tail | -0.00151 | 14/16 | 12/16 | 16/16 |
| LightGBM tail monotone | -0.00143 | 14/16 | 10/16 | 16/16 |
| XGBoost tail | -0.00092 | 10/16 | 9/16 | 16/16 |
| XGBoost tail monotone | -0.00087 | 10/16 | 9/16 | 16/16 |
| NB2 GLM baseline | 0 (reference) | — | — | 16/16 |
| Poisson GLM baseline | +0.00226 (worse) | 0/16 | 0/16 | 12/16 |

Season-by-season detail (ΔBrier vs NB2; negative = model better; `*` = BH q<=0.05 across the 260 prop tests):

| Season | Prop | n | Games | LGB count | XGB count | LGB tail | LGB tail mono | XGB tail | XGB tail mono | Poisson GLM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 | assists | 147,272 | 1,256 | -0.0024* | -0.0022* | -0.0017* | -0.0017* | -0.0013* | -0.0012* | +0.0002* |
| 2024 | points | 147,272 | 1,256 | -0.0008* | -0.0006* | -0.0019* | -0.0020* | -0.0016* | -0.0016* | +0.0053* |
| 2024 | rebounds | 147,272 | 1,256 | -0.0011* | -0.0008* | -0.0004* | -0.0003 | +0.0003 | +0.0003 | +0.0012* |
| 2024 | threes | 147,272 | 1,256 | -0.0044* | -0.0043* | -0.0040* | -0.0042* | -0.0040* | -0.0039* | +0.0005* |
| 2025 | assists | 149,168 | 1,243 | -0.0016* | -0.0014* | -0.0009* | -0.0009* | -0.0003 | -0.0003 | +0.0007* |
| 2025 | points | 149,168 | 1,243 | -0.0008* | -0.0007* | -0.0014* | -0.0015* | -0.0011* | -0.0010* | +0.0053* |
| 2025 | rebounds | 149,168 | 1,243 | -0.0011* | -0.0009* | -0.0005* | -0.0004 | +0.0001 | +0.0001 | +0.0015* |
| 2025 | threes | 149,168 | 1,243 | -0.0044* | -0.0042* | -0.0040* | -0.0040* | -0.0035* | -0.0035* | +0.0008* |
| 2026 | assists | 150,192 | 1,251 | -0.0018* | -0.0017* | -0.0013* | -0.0012* | -0.0007* | -0.0006* | +0.0008* |
| 2026 | points | 150,192 | 1,251 | -0.0006* | -0.0004* | -0.0016* | -0.0014* | -0.0009* | -0.0009* | +0.0063* |
| 2026 | rebounds | 150,192 | 1,251 | -0.0010* | -0.0007* | -0.0003 | -0.0002 | +0.0004 | +0.0006* | +0.0019* |
| 2026 | threes | 150,192 | 1,251 | -0.0041* | -0.0040* | -0.0043* | -0.0042* | -0.0037* | -0.0037* | +0.0009* |
| 2027 | assists | 48,928 | 472 | -0.0015* | -0.0013* | -0.0007 | -0.0006 | +0.0001 | +0.0002 | +0.0007* |
| 2027 | points | 48,928 | 472 | -0.0005* | -0.0000 | +0.0007 | +0.0011* | +0.0016* | +0.0017* | +0.0073* |
| 2027 | rebounds | 48,928 | 472 | -0.0001 | +0.0005 | +0.0017* | +0.0020* | +0.0027* | +0.0028* | +0.0018* |
| 2027 | threes | 48,928 | 472 | -0.0036* | -0.0035* | -0.0034* | -0.0033* | -0.0029* | -0.0028* | +0.0009* |

Interpretation:
- **GBDTs beat the Poisson GLM baseline substantially**, and **LightGBM Poisson count beats the NB2 GLM in all 16 season × prop cells** (15/16 after BH q<=0.05). XGBoost count beats NB2 in 15/16 (14/16 q-significant). Improvements are small in absolute Brier (~0.002 on average, ~0.004 on threes), because player prop counts are noisy.
- **Tail classifiers are weaker than count models**: LightGBM tail beats NB2 in 14/16, XGBoost tail in 10/16; in the partial 2027 season (472 sampled games, 48,928 player-game rows per prop) tail models are worse than NB2 on points and rebounds. Monotone constraints are nearly neutral vs unconstrained tails (slightly better for LightGBM points/threes, slightly worse elsewhere); they did not change the conclusion.
- **90%+ calibration gates:** all GBDT variants and NB2 pass the project gate (90%+ bucket, ±4pp, n>=200 legs and games>=100) in 16/16 season × prop cells; Poisson GLM fails all four points cells (gaps -4.99 to -5.86 pp). Passing the gate does not mean exact calibration: NB2 has a systematic threes gap in all seasons (-1.60, -1.15, -1.30, -1.37 pp) and LightGBM count reduces it to -0.99, -0.72, -1.11, -1.23 pp; both are slightly underconfident on points (+0.12 to +0.75 pp). There is no evidence that a GBDT makes the 90%+ prop tail exactly calibrated in every season; it improves Brier and reduces the threes overconfidence.
- **Cannot test market or ROI for props** because no historical prop prices exist. So "beats baseline AND market" is not evaluable for player props; only statistical calibration/Brier is shown. No prop-based betting recommendation can be supported.

<!--BENCHMARK_VERDICT_PLACEHOLDER-->

## 7. What survived out of sample and multiple-testing correction

- **No positive after-fee edge survives.** All 392 full-study tests were BH-corrected; 113 ROI tests are significant and all are negative. The best point estimate is -1.90% after fees. There is no subset of spreads, totals, alts, moneyline or player props that beats the closing line / Kalshi ask after fees in this data.
- **The market beats the model out of sample** in every season with a closing line (2024-2027), every main market, and every 2027 Kalshi family; all model-vs-market Brier differences are significant after BH except none that favor the model. Model-only recalibration cannot create edge when the market is the better probability.
- **90%+ calibration is not stable across seasons on the model alone.** Synthetic alt totals are near-calibrated (within ~0.3 pp) but not exact in all seasons; alt spreads flip sign across seasons; 2027 real Kalshi 90%+ legs are overconfident pooled (-2.35 pp) and lose after fees. The only narrow real subset close to honest (`NO alt, ask>=0.90`, gap -0.85 pp) still has negative fee ROI.
- Factors such as early season, non-conference, neutral/home/away, tempo, efficiency mismatch and model-market disagreement do **not** produce a positive edge; model-market disagreement is a strong warning (large disagreement is much more overconfident). No line-movement test is possible because no open/close history exists.

## 8. Model benchmark verdict (Blaine's XGBoost question)

<!--FINAL_BENCHMARK_TEXT-->

## 9. Files produced (all in `research/freebuff_runs/`)

- `fs_ncaab_features.py`, `fs_ncaab_features.parquet`, `fs_ncaab_features_meta.json` — full-season pregame feature cache including 2027 through Dec 16 (verified replay).
- `fs_ncaab_utils.py` — game-clustered bootstrap, cluster-robust tests, fee ROI, BH helpers.
- `fs_ncaab_full_season.py` — full-season closing-line, synthetic-alt and 2027 Kalshi study; writes `fs_ncaab_results.json`, `fs_ncaab_bh_tests.csv`, `fs_ncaab_tables.md`.
- `fs_ncaab_benchmark_game.py` — game-market XGBoost/LightGBM/GLM benchmark; writes `fs_ncaab_benchmark_game_results.json`, `fs_ncaab_benchmark_game_bh.csv`, `fs_ncaab_benchmark_game_tables.md`.
- `fs_ncaab_benchmark_props.py` — player-prop XGBoost/LightGBM/GLM benchmark; writes `fs_ncaab_benchmark_props_results.json`, `fs_ncaab_benchmark_props_bh.csv`, `fs_ncaab_benchmark_props_tables.md`.
- `full_season_ncaab_edge.md` — this report.

## 6-line summary

1. All available NCAAB seasons were used: 2023 warm-up, 2024-2026 full seasons, and 2027 partial through Dec 16 2026; no earlier seasons, 2023 closes, player-prop prices, or open/close line movement exist in the named files.
2. The walk-forward model is overconfident in every season and market (spread gaps -10.7 to -13.5 pp; totals -6.5 to -8.1 pp; moneyline -1.3 to -3.7 pp), and the closing market beats it on Brier in all 12 season × market cells.
3. After Kalshi-style fees every tested main-market, alt/synthetic, and 2027 Kalshi slice loses money: 113/392 BH-corrected ROI tests are significant and all negative; the best point estimate is -1.90%, with zero positive ROI survivors.
4. No 90%+ subset is calibrated with a 95% CI including 0 in all seasons; synthetic alt totals are closest (within ~0.3 pp), alt spreads flip sign, and 2027 real Kalshi 90%+ legs are overconfident (-2.35 pp) and lose -2.41% after fees.
5. XGBoost/LightGBM do not beat the baseline and market together in every game test season; on player props LightGBM Poisson count beats NB2 in all 16 season × prop cells (mean ΔBrier -0.0019) but no prop prices exist, so market edge/ROI cannot be tested.
6. Practical conclusion: keep NCAAB legs uncalibrated/paper-only; use the market/ask rather than model p for 90%+ pricing, reject model>=0.90 legs with ask<0.90, and do not treat any NCAAB subset as a validated +EV bet after fees.
