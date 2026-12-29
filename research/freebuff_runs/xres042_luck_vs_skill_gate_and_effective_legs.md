# XRES-042 — Luck-vs-Skill Gate & Effective Independent Legs

Generated: 2026-12-27T17:36:51+00:00  
Mode: research only; all historical databases, live services, and betting endpoints were left untouched.

## Executive result

The audit scored **99 reported sport × market × side × price cells** using only model-selected bets (`model_p > executable ask + applicable fee`). Candidate-row calibration is reported separately from the selected-bet P&L.
Using the source-separated gates, 4 historical proxy cells and 3 F3 Kalshi cells meet the literal t / best-of rule. **4 of 7 formula-pass cells fail the prescribed stress test.** Historical passes are not executable Kalshi evidence; F3 passes are concentrated in small, fragile NCAAB high-price samples.

**Promotion recommendation:** keep the stated `t >= 3` and `Sharpe > best_of(tries)` threshold as necessary conditions. Do not treat a formula PASS as sufficient when the cell is stress-fragile or has only historical proxy prices. No robust, multi-date Kalshi segment is established here for routine promotion; cap exposure for all other cells.

## Data, coverage, and guardrails

- Unified candidate panel: 178,529 rows; sources: `{"f3_kalshi": 48471, "hist_realvig": 130058}`; date span 2024-10-13–2026-12-25.
- F3 h60 panel: 27,071 distinct legs, 18 ET dates, 49,022 model-scored side rows. Its source build has 2,995,618 raw quote rows, 1,293,346 settled pregame rows, 30,437 settled result tickers, and 20 ET slate dates (2026-12-03–2026-12-25). Coverage exceeds the 15-date / 23k-leg gate and uses quote/results-derived F3, not combo-only data.
- `slate_et` was used for F3 grouping; no raw UTC timestamp string slicing was used. Historical rows are precomputed OOS exports with their stored chronological folds; no random k-fold or refit was run.
- Historical coverage by sport: `{"NBA": 74778, "NCAAB": 41459, "NFL": 47896, "NHL": 14396}`. Core sports with no rows in the supplied OOS exports: NCAAF, MLB.
- Historical return price basis is real-vig book/consensus ask proxy (no Kalshi fee); F3 P&L uses real Kalshi side ask plus exact taker fee. No `translated_main_fair` or zero-vig synthetic ask was used for P&L.
- Brier/log-loss references: historical de-vigged sharp consensus fair; F3 real Kalshi mid. These are kept source-separated.

## Variant count and multiple-testing haircut

The canonical `experiment_log.jsonl` contains 9,918 registry rows and 5,576 distinct `(study_id, variant_id)` pairs. The primary `E[max Z]` is 3.705; the raw-row sensitivity is 3.850. The global all-study count is used as a conservative common familywise tries count because the ledger does not reliably map every old variant to one exact sport × market × side × price cell.
- `best_of(tries, years) = E[max of tries standard normals] / sqrt(years)`. Since annualized segment Sharpe is `t / sqrt(years)`, the comparison is equivalent to `t > E[max Z]` for the same tries count.
- The report includes all source-separated cells with at least 30 candidate rows. The compact rank summary below is by model-selected OOS bet count >=100; the JSON includes the lower-count cells too.

## Ranked source-separated segment results

`n` is selected bets / candidate rows. P&L is profit per unit cost (`hit / cost - 1`). `best_of` is an annualized Sharpe threshold; `Fragile=yes` means either removing the top five wins or adding one extra loss at 5× the worst loss makes average EV nonpositive.

| Segment | Price basis | n / candidates | Mean | SD | t | Trades needed (t=3) | Sharpe ann | best_of | Verdict | Fragile |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA / player_points / yes / <35 | Historical real-vig proxy | 2/8 | 212.50% | 3.54% | 85.000 | <1 (formula) | 663.19 | 28.91 | PASS | yes |
| NCAAB / total / yes / >=95 | F3 Kalshi ask + taker fee | 45/292 | 3.81% | 0.64% | 39.722 | <1 (formula) | 169.75 | 15.84 | PASS | yes |
| NCAAB / spread / yes / >=95 | F3 Kalshi ask + taker fee | 14/132 | 3.10% | 0.83% | 13.906 | <1 (formula) | 64.46 | 17.18 | PASS | yes |
| NFL / player_reception_yds / no / 35-65 | Historical real-vig proxy | 3339/12051 | 12.35% | 92.60% | 7.706 | 506.1 | 6.95 | 3.34 | PASS | no |
| NCAAB / moneyline / yes / >=95 | F3 Kalshi ask + taker fee | 6/47 | 2.57% | 0.89% | 7.090 | 1.1 | 32.87 | 17.18 | PASS | yes |
| NFL / player_rush_yds / no / 35-65 | Historical real-vig proxy | 2552/5794 | 11.09% | 93.19% | 6.012 | 635.5 | 5.42 | 3.34 | PASS | no |
| NFL / player_receptions / no / 35-65 | Historical real-vig proxy | 1079/4205 | 17.37% | 96.56% | 5.907 | 278.3 | 5.33 | 3.34 | PASS | no |
| NCAAB / total / yes / 35-65 | Historical real-vig proxy | 347/3893 | 11.61% | 94.16% | 2.296 | 592.3 | 4.24 | 6.85 | LUCK | no |
| NFL / player_receptions / no / 65-80 | Historical real-vig proxy | 190/871 | 10.09% | 61.02% | 2.280 | 329.0 | 2.06 | 3.34 | LUCK | no |
| NCAAB / total / no / 35-65 | Historical real-vig proxy | 827/3893 | 6.17% | 94.91% | 1.870 | 2128.9 | 3.45 | 6.85 | LUCK | no |
| NBA / player_threes / yes / 35-65 | F3 Kalshi ask + taker fee | 16/105 | 35.90% | 89.05% | 1.612 | 55.4 | 6.72 | 15.45 | LUCK | yes |
| NFL / player_rush_yds / yes / 35-65 | Historical real-vig proxy | 1530/5829 | 3.79% | 93.74% | 1.582 | 5504.2 | 1.43 | 3.34 | LUCK | no |
| NFL / player_receptions / yes / 65-80 | Historical real-vig proxy | 124/461 | 9.00% | 63.47% | 1.579 | 447.9 | 1.44 | 3.37 | LUCK | no |
| NFL / player_reception_yds / no / <35 | Historical real-vig proxy | 26/74 | 52.23% | 182.73% | 1.458 | 110.2 | 3.04 | 7.73 | LUCK | yes |
| NBA / player_assists / yes / 65-80 | F3 Kalshi ask + taker fee | 63/284 | 10.08% | 56.98% | 1.403 | 287.9 | 5.85 | 15.45 | LUCK | no |
| NFL / player_reception_yds / yes / <35 | Historical real-vig proxy | 109/259 | 16.13% | 171.01% | 0.985 | 1011.8 | 2.04 | 7.68 | LUCK | no |
| NBA / player_rebounds / no / 35-65 | F3 Kalshi ask + taker fee | 95/140 | 8.08% | 85.34% | 0.922 | 1005.1 | 3.85 | 15.45 | LUCK | no |
| NFL / player_receptions / yes / <35 | Historical real-vig proxy | 196/416 | 10.10% | 161.87% | 0.874 | 2310.9 | 0.81 | 3.45 | LUCK | no |
| NCAAB / total / yes / 65-80 | F3 Kalshi ask + taker fee | 534/716 | 2.15% | 58.68% | 0.845 | 6728.0 | 3.52 | 15.45 | LUCK | no |
| NCAAB / total / yes / 35-65 | F3 Kalshi ask + taker fee | 308/361 | 3.25% | 85.05% | 0.671 | 6154.7 | 2.80 | 15.45 | LUCK | no |
| NFL / player_reception_yds / no / 80-95 | Historical real-vig proxy | 9/162 | 7.85% | 40.49% | 0.582 | 239.4 | 0.57 | 3.64 | LUCK | yes |
| NHL / player_shots_on_goal / yes / 65-80 | Historical real-vig proxy | 8/214 | 14.32% | 70.56% | 0.574 | 218.6 | 1.01 | 6.49 | LUCK | yes |
| NCAAB / total / no / 80-95 | F3 Kalshi ask + taker fee | 157/1286 | 1.35% | 34.51% | 0.489 | 5914.4 | 2.09 | 15.84 | LUCK | yes |
| NCAAB / spread / yes / 35-65 | F3 Kalshi ask + taker fee | 151/495 | 3.32% | 92.39% | 0.442 | 6969.9 | 1.84 | 15.45 | LUCK | yes |
| NBA / player_rebounds / no / 80-95 | F3 Kalshi ask + taker fee | 216/1146 | 0.91% | 38.45% | 0.349 | 15955.4 | 1.46 | 15.45 | LUCK | yes |
| NBA / player_rebounds / yes / <35 | Historical real-vig proxy | 2/6 | 52.50% | 215.67% | 0.344 | 151.9 | 1.90 | 20.44 | LUCK | yes |
| NFL / player_receptions / no / 80-95 | Historical real-vig proxy | 13/116 | 4.39% | 46.34% | 0.341 | 1004.8 | 0.71 | 7.73 | LUCK | yes |
| NCAAB / total / no / 65-80 | F3 Kalshi ask + taker fee | 140/362 | 1.51% | 59.20% | 0.301 | 13861.3 | 1.29 | 15.84 | LUCK | yes |
| NBA / player_points / yes / 65-80 | F3 Kalshi ask + taker fee | 69/510 | 1.83% | 56.80% | 0.268 | 8667.8 | 1.12 | 15.45 | LUCK | yes |
| NFL / player_rush_yds / no / 80-95 | Historical real-vig proxy | 13/79 | 3.40% | 45.93% | 0.267 | 1638.4 | 0.60 | 8.35 | LUCK | yes |
| NHL / player_points / no / 80-95 | F3 Kalshi ask + taker fee | 786/1286 | 0.34% | 37.25% | 0.258 | 106570.4 | 1.13 | 16.25 | LUCK | yes |
| NBA / player_assists / no / 65-80 | F3 Kalshi ask + taker fee | 133/380 | 0.94% | 59.79% | 0.182 | 36102.5 | 0.76 | 15.45 | LUCK | yes |
| NBA / player_points / yes / 80-95 | F3 Kalshi ask + taker fee | 64/646 | 0.86% | 38.66% | 0.177 | 18284.3 | 0.74 | 15.45 | LUCK | yes |
| NFL / player_receptions / no / <35 | Historical real-vig proxy | 75/234 | 2.92% | 152.01% | 0.166 | 24389.8 | 0.34 | 7.68 | LUCK | yes |
| NFL / player_receptions / yes / 35-65 | Historical real-vig proxy | 1764/4476 | 0.39% | 100.97% | 0.162 | 608965.7 | 0.15 | 3.34 | LUCK | yes |
| NBA / player_assists / no / 80-95 | F3 Kalshi ask + taker fee | 167/917 | 0.46% | 38.44% | 0.155 | 62211.1 | 0.65 | 15.45 | LUCK | yes |
| NBA / player_threes / no / 35-65 | F3 Kalshi ask + taker fee | 44/91 | 1.94% | 83.18% | 0.155 | 16492.3 | 0.65 | 15.45 | LUCK | yes |
| NBA / player_assists / yes / 35-65 | F3 Kalshi ask + taker fee | 27/135 | 2.41% | 81.16% | 0.154 | 10236.7 | 0.64 | 15.45 | LUCK | yes |
| NBA / player_threes / yes / 80-95 | F3 Kalshi ask + taker fee | 84/607 | 0.65% | 39.51% | 0.150 | 33657.1 | 0.62 | 15.45 | LUCK | yes |
| NFL / player_rush_yds / yes / 65-80 | Historical real-vig proxy | 4/40 | 5.11% | 70.73% | 0.144 | 1723.0 | 0.39 | 10.01 | LUCK | yes |
| NHL / player_points / no / 35-65 | Historical real-vig proxy | 780/1947 | 0.53% | 108.34% | 0.138 | 369905.7 | 0.12 | 3.16 | LUCK | yes |
| NHL / player_points / yes / <35 | F3 Kalshi ask + taker fee | 84/1859 | 3.61% | 249.80% | 0.133 | 42994.3 | 0.58 | 16.25 | LUCK | yes |
| NBA / player_points / no / 35-65 | F3 Kalshi ask + taker fee | 109/149 | 0.55% | 86.72% | 0.066 | 224059.6 | 0.28 | 15.45 | LUCK | yes |
| NCAAB / moneyline / yes / 65-80 | F3 Kalshi ask + taker fee | 62/81 | 0.29% | 60.03% | 0.037 | 398787.8 | 0.16 | 15.45 | LUCK | yes |
| NBA / player_assists / yes / 80-95 | F3 Kalshi ask + taker fee | 23/468 | 0.19% | 39.86% | 0.023 | 393693.5 | 0.10 | 15.84 | LUCK | yes |
| NHL / player_points / no / <35 | Historical real-vig proxy | 6/7 | -1.33% | 152.85% | -0.021 | — | -0.02 | 4.16 | LUCK | no |
| NHL / player_points / yes / <35 | Historical real-vig proxy | 36/116 | -0.93% | 155.40% | -0.036 | — | -0.03 | 3.27 | LUCK | no |
| NFL / player_reception_yds / yes / 35-65 | Historical real-vig proxy | 4575/12103 | -0.16% | 93.53% | -0.113 | — | -0.10 | 3.34 | LUCK | no |
| NBA / player_assists / yes / 65-80 | Historical real-vig proxy | 483/580 | -0.94% | 69.24% | -0.297 | — | -0.25 | 3.11 | LUCK | no |
| NBA / player_threes / yes / 65-80 | F3 Kalshi ask + taker fee | 114/456 | -1.93% | 60.62% | -0.340 | — | -1.42 | 15.45 | LUCK | no |
| NCAAB / spread / yes / 65-80 | F3 Kalshi ask + taker fee | 114/166 | -2.06% | 61.75% | -0.357 | — | -1.49 | 15.45 | LUCK | no |
| NHL / player_shots_on_goal / no / 65-80 | Historical real-vig proxy | 10/185 | -9.07% | 78.27% | -0.366 | — | -0.33 | 3.29 | LUCK | no |
| NHL / player_shots_on_goal / yes / 35-65 | Historical real-vig proxy | 356/2321 | -2.12% | 105.45% | -0.379 | — | -0.32 | 3.16 | LUCK | no |
| NBA / player_rebounds / no / 65-80 | F3 Kalshi ask + taker fee | 278/680 | -1.38% | 59.84% | -0.386 | — | -1.61 | 15.45 | LUCK | no |
| NBA / player_rebounds / yes / 80-95 | F3 Kalshi ask + taker fee | 173/937 | -1.26% | 38.03% | -0.437 | — | -1.82 | 15.45 | LUCK | no |
| NFL / player_reception_yds / yes / 65-80 | Historical real-vig proxy | 26/93 | -6.15% | 69.88% | -0.449 | — | -0.94 | 7.73 | LUCK | no |
| NBA / player_points / no / <35 | F3 Kalshi ask + taker fee | 765/1155 | -3.64% | 209.55% | -0.480 | — | -2.00 | 15.45 | LUCK | no |
| NCAAB / total / no / 35-65 | F3 Kalshi ask + taker fee | 31/420 | -7.87% | 79.83% | -0.549 | — | -2.41 | 16.25 | LUCK | no |
| NHL / player_shots_on_goal / no / 35-65 | Historical real-vig proxy | 777/2350 | -2.05% | 102.58% | -0.556 | — | -0.47 | 3.16 | LUCK | no |
| NFL / player_rush_yds / no / 65-80 | Historical real-vig proxy | 37/115 | -6.35% | 66.27% | -0.583 | — | -0.54 | 3.41 | LUCK | no |
| NBA / player_rebounds / yes / 35-65 | F3 Kalshi ask + taker fee | 25/164 | -12.49% | 98.38% | -0.635 | — | -2.65 | 15.45 | LUCK | no |
| NHL / player_points / no / 35-65 | F3 Kalshi ask + taker fee | 80/81 | -6.45% | 79.24% | -0.728 | — | -3.19 | 16.25 | LUCK | no |
| NBA / player_assists / no / 35-65 | F3 Kalshi ask + taker fee | 68/121 | -7.46% | 84.28% | -0.730 | — | -3.12 | 15.84 | LUCK | no |
| NCAAB / moneyline / yes / 65-80 | Historical real-vig proxy | 496/1264 | -2.11% | 62.71% | -0.749 | — | -1.38 | 6.81 | LUCK | no |
| NBA / player_rebounds / yes / 65-80 | F3 Kalshi ask + taker fee | 113/463 | -4.48% | 61.91% | -0.769 | — | -3.21 | 15.45 | LUCK | no |
| NCAAB / spread / yes / 80-95 | F3 Kalshi ask + taker fee | 72/212 | -3.93% | 41.42% | -0.805 | — | -3.53 | 16.25 | LUCK | no |
| NHL / player_points / no / 65-80 | Historical real-vig proxy | 45/657 | -8.68% | 72.06% | -0.808 | — | -0.72 | 3.31 | LUCK | no |
| NCAAB / total / no / <35 | F3 Kalshi ask + taker fee | 308/2395 | -11.37% | 237.64% | -0.840 | — | -3.59 | 15.84 | LUCK | no |
| NFL / player_receptions / yes / 80-95 | Historical real-vig proxy | 5/73 | -26.84% | 66.79% | -0.899 | — | -2.27 | 9.38 | LUCK | no |
| NFL / player_reception_yds / yes / 80-95 | Historical real-vig proxy | 5/40 | -27.50% | 66.18% | -0.929 | — | -2.35 | 9.38 | LUCK | no |
| NCAAB / spread / yes / 35-65 | Historical real-vig proxy | 136/3893 | -9.18% | 95.33% | -1.122 | — | -2.08 | 6.88 | LUCK | no |
| NBA / player_rebounds / yes / 65-80 | Historical real-vig proxy | 50/59 | -12.15% | 75.55% | -1.137 | — | -0.94 | 3.08 | LUCK | no |
| NCAAB / moneyline / yes / 80-95 | Historical real-vig proxy | 159/970 | -4.56% | 48.19% | -1.194 | — | -2.26 | 7.01 | LUCK | no |
| NFL / player_rush_yds / yes / <35 | Historical real-vig proxy | 58/140 | -27.86% | 172.03% | -1.234 | — | -1.14 | 3.42 | LUCK | no |
| NBA / player_points / no / 65-80 | F3 Kalshi ask + taker fee | 292/648 | -4.50% | 62.15% | -1.236 | — | -5.15 | 15.45 | LUCK | no |
| NBA / player_threes / no / 65-80 | F3 Kalshi ask + taker fee | 229/641 | -5.15% | 62.77% | -1.241 | — | -5.18 | 15.45 | LUCK | no |
| NCAAB / moneyline / yes / 80-95 | F3 Kalshi ask + taker fee | 39/90 | -9.42% | 46.77% | -1.257 | — | -5.24 | 15.45 | LUCK | no |
| NCAAB / spread / no / 65-80 | F3 Kalshi ask + taker fee | 385/558 | -4.00% | 61.13% | -1.285 | — | -5.36 | 15.45 | LUCK | no |
| NBA / player_points / no / 80-95 | F3 Kalshi ask + taker fee | 255/1287 | -3.39% | 41.96% | -1.290 | — | -5.38 | 15.45 | LUCK | no |
| NCAAB / total / yes / 80-95 | F3 Kalshi ask + taker fee | 630/1402 | -2.01% | 37.98% | -1.326 | — | -5.53 | 15.45 | LUCK | no |
| NFL / player_rush_yds / no / <35 | Historical real-vig proxy | 22/34 | -38.64% | 134.56% | -1.347 | — | -2.91 | 8.02 | LUCK | no |
| NHL / player_points / no / <35 | F3 Kalshi ask + taker fee | 36/42 | -32.70% | 140.09% | -1.401 | — | -6.91 | 18.28 | LUCK | no |
| NCAAB / moneyline / yes / 35-65 | F3 Kalshi ask + taker fee | 56/58 | -16.99% | 87.95% | -1.446 | — | -6.18 | 15.84 | LUCK | no |
| NCAAB / spread / no / 80-95 | F3 Kalshi ask + taker fee | 586/1308 | -2.42% | 38.28% | -1.531 | — | -6.39 | 15.45 | LUCK | no |
| NBA / player_rebounds / no / <35 | F3 Kalshi ask + taker fee | 727/1461 | -12.42% | 215.12% | -1.557 | — | -6.21 | 14.77 | LUCK | no |
| NCAAB / spread / no / 35-65 | F3 Kalshi ask + taker fee | 304/473 | -8.07% | 90.25% | -1.559 | — | -6.50 | 15.45 | LUCK | no |
| NBA / player_threes / no / 80-95 | F3 Kalshi ask + taker fee | 288/1364 | -3.91% | 42.16% | -1.573 | — | -6.56 | 15.45 | LUCK | no |
| NBA / player_rebounds / yes / 35-65 | Historical real-vig proxy | 610/12480 | -5.61% | 84.13% | -1.646 | — | -1.36 | 3.06 | LUCK | no |
| NCAAB / total / yes / <35 | F3 Kalshi ask + taker fee | 1019/2057 | -14.36% | 275.47% | -1.664 | — | -6.94 | 15.45 | LUCK | no |
| NCAAB / spread / no / >=95 | F3 Kalshi ask + taker fee | 191/989 | -2.98% | 24.06% | -1.710 | — | -7.13 | 15.45 | LUCK | no |
| NBA / player_assists / no / <35 | F3 Kalshi ask + taker fee | 501/843 | -18.59% | 233.19% | -1.784 | — | -7.11 | 14.77 | LUCK | no |
| NBA / player_assists / yes / <35 | F3 Kalshi ask + taker fee | 818/1552 | -15.77% | 250.85% | -1.798 | — | -7.50 | 15.45 | LUCK | no |
| NCAAB / spread / no / 35-65 | Historical real-vig proxy | 646/3893 | -6.96% | 95.49% | -1.851 | — | -3.42 | 6.85 | LUCK | no |
| NBA / player_threes / no / <35 | F3 Kalshi ask + taker fee | 414/1050 | -17.88% | 191.00% | -1.905 | — | -7.94 | 15.45 | LUCK | no |
| NBA / player_threes / yes / <35 | F3 Kalshi ask + taker fee | 918/2272 | -16.19% | 255.82% | -1.918 | — | -8.00 | 15.45 | LUCK | no |
| NHL / player_points / no / 65-80 | F3 Kalshi ask + taker fee | 392/548 | -5.99% | 61.73% | -1.922 | — | -8.43 | 16.25 | LUCK | no |
| NBA / player_rebounds / yes / <35 | F3 Kalshi ask + taker fee | 955/2070 | -17.81% | 265.06% | -2.076 | — | -8.66 | 15.45 | LUCK | no |
| NBA / player_points / yes / <35 | F3 Kalshi ask + taker fee | 892/2089 | -17.62% | 245.82% | -2.140 | — | -8.93 | 15.45 | LUCK | no |
| NCAAB / moneyline / no / 35-65 | Historical real-vig proxy | 6/1860 | -69.33% | 75.12% | -2.261 | — | -4.63 | 7.59 | LUCK | no |
| NCAAB / moneyline / yes / 35-65 | Historical real-vig proxy | 578/1408 | -8.38% | 88.94% | -2.265 | — | -4.17 | 6.81 | LUCK | no |
| NFL / player_reception_yds / no / 65-80 | Historical real-vig proxy | 37/208 | -26.12% | 69.39% | -2.289 | — | -2.13 | 3.46 | LUCK | no |
| NHL / player_points / yes / 35-65 | Historical real-vig proxy | 322/2228 | -14.78% | 113.85% | -2.330 | — | -1.99 | 3.17 | LUCK | no |
| NBA / player_points / yes / 35-65 | Historical real-vig proxy | 484/12777 | -10.31% | 91.48% | -2.480 | — | -2.06 | 3.07 | LUCK | no |
| NBA / player_threes / yes / <35 | Historical real-vig proxy | 165/383 | -27.65% | 138.32% | -2.568 | — | -2.15 | 3.11 | LUCK | no |
| NCAAB / spread / yes / <35 | F3 Kalshi ask + taker fee | 949/3163 | -24.53% | 282.76% | -2.673 | — | -11.15 | 15.45 | LUCK | no |
| NBA / player_points / yes / 35-65 | F3 Kalshi ask + taker fee | 23/189 | -53.01% | 82.93% | -3.066 | — | -12.78 | 15.45 | LUCK | no |
| NCAAB / moneyline / no / <35 | F3 Kalshi ask + taker fee | 89/239 | -62.33% | 183.79% | -3.200 | — | -13.34 | 15.45 | LUCK | no |
| NHL / player_points / yes / 65-80 | Historical real-vig proxy | 6/279 | -76.67% | 57.15% | -3.286 | — | -3.14 | 3.54 | LUCK | no |
| NBA / player_threes / yes / 65-80 | Historical real-vig proxy | 679/973 | -9.83% | 71.80% | -3.568 | — | -2.95 | 3.06 | LUCK | no |
| NCAAB / spread / no / <35 | F3 Kalshi ask + taker fee | 209/535 | -53.18% | 186.85% | -4.115 | — | -17.16 | 15.45 | LUCK | no |
| NBA / player_assists / yes / 35-65 | Historical real-vig proxy | 2773/11292 | -8.79% | 95.01% | -4.872 | — | -4.01 | 3.05 | LUCK | no |
| NBA / player_threes / yes / 35-65 | Historical real-vig proxy | 1935/9999 | -12.31% | 97.23% | -5.570 | — | -4.60 | 3.06 | LUCK | no |
| NCAAB / moneyline / yes / >=95 | Historical real-vig proxy | 0/209 | — | — | — | — | — | — | LUCK | no |
| NHL / player_points / no / 80-95 | Historical real-vig proxy | 0/12 | — | — | — | — | — | — | LUCK | no |
| NBA / player_assists / yes / <35 | Historical real-vig proxy | 0/7 | — | — | — | — | — | — | LUCK | no |
| NCAAB / moneyline / no / 35-65 | F3 Kalshi ask + taker fee | 0/67 | — | — | — | — | — | — | LUCK | no |
| NHL / player_points / yes / 35-65 | F3 Kalshi ask + taker fee | 0/138 | — | — | — | — | — | — | LUCK | no |
| NHL / player_points / yes / 65-80 | F3 Kalshi ask + taker fee | 1/36 | 36.99% | 0.00% | — | — | — | 70.82 | LUCK | yes |
| NCAAB / moneyline / no / <35 | Historical real-vig proxy | 0/1986 | — | — | — | — | — | — | LUCK | no |
| NBA / player_assists / no / >=95 | F3 Kalshi ask + taker fee | 0/252 | — | — | — | — | — | — | LUCK | no |
| NBA / player_assists / yes / >=95 | F3 Kalshi ask + taker fee | 0/101 | — | — | — | — | — | — | LUCK | no |
| NBA / player_points / no / >=95 | F3 Kalshi ask + taker fee | 0/198 | — | — | — | — | — | — | LUCK | no |
| NBA / player_rebounds / no / >=95 | F3 Kalshi ask + taker fee | 0/274 | — | — | — | — | — | — | LUCK | no |
| NBA / player_rebounds / yes / >=95 | F3 Kalshi ask + taker fee | 0/76 | — | — | — | — | — | — | LUCK | no |
| NBA / player_threes / no / >=95 | F3 Kalshi ask + taker fee | 0/279 | — | — | — | — | — | — | LUCK | no |
| NCAAB / total / no / >=95 | F3 Kalshi ask + taker fee | 1/276 | 4.17% | 0.00% | — | — | — | 70.82 | LUCK | yes |
| NHL / player_points / no / >=95 | F3 Kalshi ask + taker fee | 0/81 | — | — | — | — | — | — | LUCK | no |

### Calibration by candidate cell (not filtered to selected bets)

Brier/log-loss are computed over the full candidate cell. Lower is better; `ΔBrier` is reference minus model, so positive favors model. Historical reference is sharp de-vigged consensus; F3 reference is Kalshi mid.

| Segment | Reference | Candidate n | Model Brier | Reference Brier | Model LL | Reference LL | Δ Brier |
|---|---|---|---|---|---|---|---|
| NBA / player_assists / no / 35-65 | real Kalshi mid | 121 | 0.23508 | 0.21931 | 0.66704 | 0.63066 | -0.01577 |
| NBA / player_assists / no / 65-80 | real Kalshi mid | 380 | 0.18797 | 0.18344 | 0.56500 | 0.55332 | -0.00452 |
| NBA / player_assists / no / 80-95 | real Kalshi mid | 917 | 0.12378 | 0.12304 | 0.41045 | 0.40801 | -0.00074 |
| NBA / player_assists / no / <35 | real Kalshi mid | 843 | 0.12900 | 0.12228 | 0.42053 | 0.40278 | -0.00672 |
| NBA / player_assists / no / >=95 | real Kalshi mid | 252 | 0.04321 | 0.04150 | 0.19060 | 0.17725 | -0.00171 |
| NBA / player_assists / yes / 35-65 | real Kalshi mid | 135 | 0.22620 | 0.21124 | 0.64911 | 0.61397 | -0.01495 |
| NBA / player_assists / yes / 35-65 | de-vigged sharp consensus | 11292 | 0.24702 | 0.24574 | 0.68724 | 0.68460 | -0.00127 |
| NBA / player_assists / yes / 65-80 | real Kalshi mid | 284 | 0.18360 | 0.17144 | 0.55422 | 0.52656 | -0.01216 |
| NBA / player_assists / yes / 65-80 | de-vigged sharp consensus | 580 | 0.22705 | 0.22569 | 0.64733 | 0.64369 | -0.00137 |
| NBA / player_assists / yes / 80-95 | real Kalshi mid | 468 | 0.12301 | 0.11915 | 0.41223 | 0.40180 | -0.00386 |
| NBA / player_assists / yes / <35 | real Kalshi mid | 1552 | 0.12264 | 0.12072 | 0.40229 | 0.39494 | -0.00193 |
| NBA / player_assists / yes / <35 | de-vigged sharp consensus | 7 | 0.20286 | 0.20326 | 0.59523 | 0.59627 | 0.00040 |
| NBA / player_assists / yes / >=95 | real Kalshi mid | 101 | 0.02349 | 0.02002 | 0.13248 | 0.10546 | -0.00347 |
| NBA / player_points / no / 35-65 | real Kalshi mid | 149 | 0.26787 | 0.24408 | 0.74097 | 0.68108 | -0.02378 |
| NBA / player_points / no / 65-80 | real Kalshi mid | 648 | 0.20384 | 0.19769 | 0.60032 | 0.58383 | -0.00615 |
| NBA / player_points / no / 80-95 | real Kalshi mid | 1287 | 0.11418 | 0.11124 | 0.38791 | 0.37841 | -0.00294 |
| NBA / player_points / no / <35 | real Kalshi mid | 1155 | 0.15958 | 0.15520 | 0.49766 | 0.48597 | -0.00438 |
| NBA / player_points / no / >=95 | real Kalshi mid | 198 | 0.05803 | 0.05665 | 0.23504 | 0.22536 | -0.00138 |
| NBA / player_points / yes / 35-65 | real Kalshi mid | 189 | 0.27359 | 0.24736 | 0.75187 | 0.68794 | -0.02624 |
| NBA / player_points / yes / 35-65 | de-vigged sharp consensus | 12777 | 0.24980 | 0.24924 | 0.69275 | 0.69161 | -0.00056 |
| NBA / player_points / yes / 65-80 | real Kalshi mid | 510 | 0.19504 | 0.19250 | 0.57802 | 0.57288 | -0.00254 |
| NBA / player_points / yes / 80-95 | real Kalshi mid | 646 | 0.13292 | 0.12803 | 0.43808 | 0.42404 | -0.00489 |
| NBA / player_points / yes / <35 | real Kalshi mid | 2089 | 0.13258 | 0.12911 | 0.43013 | 0.41892 | -0.00348 |
| NBA / player_points / yes / <35 | de-vigged sharp consensus | 8 | 0.32659 | 0.33541 | 0.85500 | 0.87547 | 0.00881 |
| NBA / player_rebounds / no / 35-65 | real Kalshi mid | 140 | 0.23730 | 0.23362 | 0.66820 | 0.66013 | -0.00368 |
| NBA / player_rebounds / no / 65-80 | real Kalshi mid | 680 | 0.18518 | 0.17980 | 0.55846 | 0.54495 | -0.00538 |
| NBA / player_rebounds / no / 80-95 | real Kalshi mid | 1146 | 0.11052 | 0.10874 | 0.37733 | 0.37032 | -0.00178 |
| NBA / player_rebounds / no / <35 | real Kalshi mid | 1461 | 0.13821 | 0.13423 | 0.44360 | 0.43117 | -0.00398 |
| NBA / player_rebounds / no / >=95 | real Kalshi mid | 274 | 0.05865 | 0.05848 | 0.23463 | 0.23617 | -0.00017 |
| NBA / player_rebounds / yes / 35-65 | real Kalshi mid | 164 | 0.22964 | 0.22606 | 0.65094 | 0.64447 | -0.00358 |
| NBA / player_rebounds / yes / 35-65 | de-vigged sharp consensus | 12480 | 0.24655 | 0.24646 | 0.68622 | 0.68602 | -0.00010 |
| NBA / player_rebounds / yes / 65-80 | real Kalshi mid | 463 | 0.20366 | 0.19580 | 0.60008 | 0.58021 | -0.00786 |
| NBA / player_rebounds / yes / 65-80 | de-vigged sharp consensus | 59 | 0.25868 | 0.24840 | 0.71458 | 0.69049 | -0.01028 |
| NBA / player_rebounds / yes / 80-95 | real Kalshi mid | 937 | 0.11297 | 0.11072 | 0.38298 | 0.37406 | -0.00225 |
| NBA / player_rebounds / yes / <35 | real Kalshi mid | 2070 | 0.12538 | 0.12281 | 0.41109 | 0.40337 | -0.00257 |
| NBA / player_rebounds / yes / <35 | de-vigged sharp consensus | 6 | 0.16498 | 0.16092 | 0.51707 | 0.50785 | -0.00406 |
| NBA / player_rebounds / yes / >=95 | real Kalshi mid | 76 | 0.07658 | 0.07345 | 0.29698 | 0.28288 | -0.00314 |
| NBA / player_threes / no / 35-65 | real Kalshi mid | 91 | 0.23084 | 0.23333 | 0.65471 | 0.65943 | 0.00249 |
| NBA / player_threes / no / 65-80 | real Kalshi mid | 641 | 0.20391 | 0.19734 | 0.59962 | 0.58323 | -0.00657 |
| NBA / player_threes / no / 80-95 | real Kalshi mid | 1364 | 0.11337 | 0.11059 | 0.38482 | 0.37478 | -0.00279 |
| NBA / player_threes / no / <35 | real Kalshi mid | 1050 | 0.14355 | 0.14119 | 0.45733 | 0.45072 | -0.00236 |
| NBA / player_threes / no / >=95 | real Kalshi mid | 279 | 0.04623 | 0.04447 | 0.19969 | 0.18896 | -0.00177 |
| NBA / player_threes / yes / 35-65 | real Kalshi mid | 105 | 0.23862 | 0.23344 | 0.67580 | 0.65974 | -0.00519 |
| NBA / player_threes / yes / 35-65 | de-vigged sharp consensus | 9999 | 0.24437 | 0.24220 | 0.68183 | 0.67735 | -0.00216 |
| NBA / player_threes / yes / 65-80 | real Kalshi mid | 456 | 0.19145 | 0.18678 | 0.57267 | 0.56073 | -0.00467 |
| NBA / player_threes / yes / 65-80 | de-vigged sharp consensus | 973 | 0.24218 | 0.23647 | 0.67905 | 0.66585 | -0.00571 |
| NBA / player_threes / yes / 80-95 | real Kalshi mid | 607 | 0.10919 | 0.10862 | 0.37427 | 0.37166 | -0.00057 |
| NBA / player_threes / yes / <35 | real Kalshi mid | 2272 | 0.12761 | 0.12408 | 0.41504 | 0.40353 | -0.00353 |
| NBA / player_threes / yes / <35 | de-vigged sharp consensus | 383 | 0.17084 | 0.16605 | 0.52236 | 0.51305 | -0.00479 |
| NCAAB / moneyline / no / 35-65 | real Kalshi mid | 67 | 0.29434 | 0.24134 | 0.80214 | 0.67525 | -0.05300 |
| NCAAB / moneyline / no / 35-65 | de-vigged sharp consensus | 1860 | 0.24364 | 0.24235 | 0.68029 | 0.67765 | -0.00129 |
| NCAAB / moneyline / no / <35 | real Kalshi mid | 239 | 0.11250 | 0.10047 | 0.37963 | 0.32683 | -0.01203 |
| NCAAB / moneyline / no / <35 | de-vigged sharp consensus | 1986 | 0.14447 | 0.14414 | 0.45183 | 0.45167 | -0.00033 |
| NCAAB / moneyline / yes / 35-65 | real Kalshi mid | 58 | 0.32308 | 0.24950 | 0.86881 | 0.69197 | -0.07358 |
| NCAAB / moneyline / yes / 35-65 | de-vigged sharp consensus | 1408 | 0.24732 | 0.24593 | 0.68775 | 0.68494 | -0.00138 |
| NCAAB / moneyline / yes / 65-80 | real Kalshi mid | 81 | 0.18540 | 0.17322 | 0.57877 | 0.53009 | -0.01218 |
| NCAAB / moneyline / yes / 65-80 | de-vigged sharp consensus | 1264 | 0.21135 | 0.21057 | 0.61379 | 0.61171 | -0.00077 |
| NCAAB / moneyline / yes / 80-95 | real Kalshi mid | 90 | 0.14139 | 0.13039 | 0.47681 | 0.42827 | -0.01100 |
| NCAAB / moneyline / yes / 80-95 | de-vigged sharp consensus | 970 | 0.12595 | 0.12558 | 0.41431 | 0.41358 | -0.00038 |
| NCAAB / moneyline / yes / >=95 | real Kalshi mid | 47 | 0.01114 | 0.00139 | 0.08877 | 0.03635 | -0.00975 |
| NCAAB / moneyline / yes / >=95 | de-vigged sharp consensus | 209 | 0.01525 | 0.01628 | 0.09008 | 0.09967 | 0.00103 |
| NCAAB / spread / no / 35-65 | real Kalshi mid | 473 | 0.30307 | 0.24258 | 0.83616 | 0.67806 | -0.06049 |
| NCAAB / spread / no / 35-65 | de-vigged sharp consensus | 3893 | 0.25035 | 0.24990 | 0.69386 | 0.69294 | -0.00046 |
| NCAAB / spread / no / 65-80 | real Kalshi mid | 558 | 0.21226 | 0.19541 | 0.64576 | 0.57895 | -0.01684 |
| NCAAB / spread / no / 80-95 | real Kalshi mid | 1308 | 0.11627 | 0.11012 | 0.40838 | 0.37657 | -0.00615 |
| NCAAB / spread / no / <35 | real Kalshi mid | 535 | 0.11535 | 0.09967 | 0.38788 | 0.32492 | -0.01568 |
| NCAAB / spread / no / >=95 | real Kalshi mid | 989 | 0.04779 | 0.04408 | 0.20799 | 0.18551 | -0.00371 |
| NCAAB / spread / yes / 35-65 | real Kalshi mid | 495 | 0.30688 | 0.24638 | 0.84525 | 0.68595 | -0.06050 |
| NCAAB / spread / yes / 35-65 | de-vigged sharp consensus | 3893 | 0.25035 | 0.24990 | 0.69386 | 0.69294 | -0.00046 |
| NCAAB / spread / yes / 65-80 | real Kalshi mid | 166 | 0.22080 | 0.19829 | 0.66938 | 0.58468 | -0.02251 |
| NCAAB / spread / yes / 80-95 | real Kalshi mid | 212 | 0.11957 | 0.10540 | 0.42057 | 0.36138 | -0.01417 |
| NCAAB / spread / yes / <35 | real Kalshi mid | 3163 | 0.09945 | 0.09258 | 0.35012 | 0.31676 | -0.00687 |
| NCAAB / spread / yes / >=95 | real Kalshi mid | 132 | 0.01714 | 0.00882 | 0.10294 | 0.06643 | -0.00832 |
| NCAAB / total / no / 35-65 | real Kalshi mid | 420 | 0.25522 | 0.23295 | 0.71696 | 0.65862 | -0.02227 |
| NCAAB / total / no / 35-65 | de-vigged sharp consensus | 3893 | 0.24842 | 0.25001 | 0.68998 | 0.69317 | 0.00159 |
| NCAAB / total / no / 65-80 | real Kalshi mid | 362 | 0.17799 | 0.17601 | 0.54297 | 0.53673 | -0.00198 |
| NCAAB / total / no / 80-95 | real Kalshi mid | 1286 | 0.11028 | 0.10533 | 0.37995 | 0.36328 | -0.00495 |
| NCAAB / total / no / <35 | real Kalshi mid | 2395 | 0.12182 | 0.12036 | 0.40521 | 0.39608 | -0.00145 |
| NCAAB / total / no / >=95 | real Kalshi mid | 276 | 0.03936 | 0.03520 | 0.17854 | 0.15831 | -0.00417 |
| NCAAB / total / yes / 35-65 | real Kalshi mid | 361 | 0.25577 | 0.23243 | 0.71550 | 0.65749 | -0.02334 |
| NCAAB / total / yes / 35-65 | de-vigged sharp consensus | 3893 | 0.24842 | 0.25001 | 0.68998 | 0.69317 | 0.00159 |
| NCAAB / total / yes / 65-80 | real Kalshi mid | 716 | 0.18832 | 0.18440 | 0.57351 | 0.55556 | -0.00391 |
| NCAAB / total / yes / 80-95 | real Kalshi mid | 1402 | 0.11486 | 0.11341 | 0.39492 | 0.38396 | -0.00146 |
| NCAAB / total / yes / <35 | real Kalshi mid | 2057 | 0.11013 | 0.10615 | 0.37508 | 0.36141 | -0.00398 |
| NCAAB / total / yes / >=95 | real Kalshi mid | 292 | 0.04489 | 0.04535 | 0.18395 | 0.18941 | 0.00046 |
| NFL / player_reception_yds / no / 35-65 | de-vigged sharp consensus | 12051 | 0.24521 | 0.24940 | 0.68330 | 0.69194 | 0.00419 |
| NFL / player_reception_yds / no / 65-80 | de-vigged sharp consensus | 208 | 0.22199 | 0.21967 | 0.63528 | 0.63065 | -0.00232 |
| NFL / player_reception_yds / no / 80-95 | de-vigged sharp consensus | 162 | 0.21042 | 0.21494 | 0.61065 | 0.62316 | 0.00451 |
| NFL / player_reception_yds / no / <35 | de-vigged sharp consensus | 74 | 0.19847 | 0.20102 | 0.58766 | 0.59078 | 0.00255 |
| NFL / player_reception_yds / yes / 35-65 | de-vigged sharp consensus | 12103 | 0.24535 | 0.24939 | 0.68362 | 0.69192 | 0.00404 |
| NFL / player_reception_yds / yes / 65-80 | de-vigged sharp consensus | 93 | 0.21926 | 0.22637 | 0.63146 | 0.64563 | 0.00711 |
| NFL / player_reception_yds / yes / 80-95 | de-vigged sharp consensus | 40 | 0.17196 | 0.17345 | 0.52871 | 0.53068 | 0.00149 |
| NFL / player_reception_yds / yes / <35 | de-vigged sharp consensus | 259 | 0.20547 | 0.21058 | 0.59959 | 0.61301 | 0.00511 |
| NFL / player_receptions / no / 35-65 | de-vigged sharp consensus | 4205 | 0.23826 | 0.24421 | 0.66898 | 0.68149 | 0.00596 |
| NFL / player_receptions / no / 65-80 | de-vigged sharp consensus | 871 | 0.21102 | 0.21083 | 0.61110 | 0.61235 | -0.00019 |
| NFL / player_receptions / no / 80-95 | de-vigged sharp consensus | 116 | 0.23347 | 0.24018 | 0.66038 | 0.67858 | 0.00671 |
| NFL / player_receptions / no / <35 | de-vigged sharp consensus | 234 | 0.18401 | 0.18772 | 0.55483 | 0.56200 | 0.00371 |
| NFL / player_receptions / yes / 35-65 | de-vigged sharp consensus | 4476 | 0.23808 | 0.24271 | 0.66860 | 0.67839 | 0.00463 |
| NFL / player_receptions / yes / 65-80 | de-vigged sharp consensus | 461 | 0.19909 | 0.21098 | 0.58638 | 0.61229 | 0.01189 |
| NFL / player_receptions / yes / 80-95 | de-vigged sharp consensus | 73 | 0.18474 | 0.18431 | 0.55817 | 0.55454 | -0.00043 |
| NFL / player_receptions / yes / <35 | de-vigged sharp consensus | 416 | 0.20411 | 0.20495 | 0.59626 | 0.60092 | 0.00083 |
| NFL / player_rush_yds / no / 35-65 | de-vigged sharp consensus | 5794 | 0.24170 | 0.24980 | 0.67631 | 0.69274 | 0.00810 |
| NFL / player_rush_yds / no / 65-80 | de-vigged sharp consensus | 115 | 0.22659 | 0.22265 | 0.64921 | 0.63676 | -0.00394 |
| NFL / player_rush_yds / no / 80-95 | de-vigged sharp consensus | 79 | 0.13856 | 0.12473 | 0.45480 | 0.41858 | -0.01383 |
| NFL / player_rush_yds / no / <35 | de-vigged sharp consensus | 34 | 0.17447 | 0.17782 | 0.53608 | 0.54034 | 0.00335 |
| NFL / player_rush_yds / yes / 35-65 | de-vigged sharp consensus | 5829 | 0.24188 | 0.24971 | 0.67681 | 0.69257 | 0.00783 |
| NFL / player_rush_yds / yes / 65-80 | de-vigged sharp consensus | 40 | 0.20382 | 0.21571 | 0.59741 | 0.62174 | 0.01189 |
| NFL / player_rush_yds / yes / <35 | de-vigged sharp consensus | 140 | 0.16506 | 0.15990 | 0.51184 | 0.49859 | -0.00516 |
| NHL / player_points / no / 35-65 | real Kalshi mid | 81 | 0.25865 | 0.24427 | 0.71648 | 0.68184 | -0.01437 |
| NHL / player_points / no / 35-65 | de-vigged sharp consensus | 1947 | 0.24947 | 0.24840 | 0.69220 | 0.69001 | -0.00107 |
| NHL / player_points / no / 65-80 | real Kalshi mid | 548 | 0.21101 | 0.20459 | 0.61677 | 0.59860 | -0.00641 |
| NHL / player_points / no / 65-80 | de-vigged sharp consensus | 657 | 0.21876 | 0.21704 | 0.62927 | 0.62563 | -0.00172 |
| NHL / player_points / no / 80-95 | real Kalshi mid | 1286 | 0.10114 | 0.10101 | 0.35668 | 0.35452 | -0.00013 |
| NHL / player_points / no / 80-95 | de-vigged sharp consensus | 12 | 0.12996 | 0.13391 | 0.42453 | 0.43204 | 0.00395 |
| NHL / player_points / no / <35 | real Kalshi mid | 42 | 0.17302 | 0.15607 | 0.53329 | 0.49139 | -0.01695 |
| NHL / player_points / no / <35 | de-vigged sharp consensus | 7 | 0.21765 | 0.19852 | 0.62680 | 0.58498 | -0.01914 |
| NHL / player_points / no / >=95 | real Kalshi mid | 81 | 0.07994 | 0.07925 | 0.30186 | 0.29582 | -0.00069 |
| NHL / player_points / yes / 35-65 | real Kalshi mid | 138 | 0.26465 | 0.24846 | 0.72945 | 0.69058 | -0.01620 |
| NHL / player_points / yes / 35-65 | de-vigged sharp consensus | 2228 | 0.24237 | 0.24103 | 0.67766 | 0.67489 | -0.00133 |
| NHL / player_points / yes / 65-80 | real Kalshi mid | 36 | 0.18503 | 0.17541 | 0.55886 | 0.53661 | -0.00962 |
| NHL / player_points / yes / 65-80 | de-vigged sharp consensus | 279 | 0.25025 | 0.24854 | 0.69420 | 0.69063 | -0.00171 |
| NHL / player_points / yes / <35 | real Kalshi mid | 1859 | 0.12755 | 0.12606 | 0.41941 | 0.41353 | -0.00149 |
| NHL / player_points / yes / <35 | de-vigged sharp consensus | 116 | 0.19575 | 0.19705 | 0.57860 | 0.58135 | 0.00131 |
| NHL / player_shots_on_goal / no / 35-65 | de-vigged sharp consensus | 2350 | 0.24607 | 0.24533 | 0.68523 | 0.68374 | -0.00073 |
| NHL / player_shots_on_goal / no / 65-80 | de-vigged sharp consensus | 185 | 0.23299 | 0.23132 | 0.65865 | 0.65533 | -0.00167 |
| NHL / player_shots_on_goal / yes / 35-65 | de-vigged sharp consensus | 2321 | 0.24550 | 0.24495 | 0.68407 | 0.68297 | -0.00054 |
| NHL / player_shots_on_goal / yes / 65-80 | de-vigged sharp consensus | 214 | 0.24093 | 0.23733 | 0.67481 | 0.66758 | -0.00361 |

### Gate and stress summary

- Pooled diagnostic (sources combined only for context): 61 cells have at least 100 model-selected bets; verdicts `{"LUCK": 58, "PASS": 3}`; 10 positive cells are fragile.
- Source-specific rule counts on reportable cells: historical proxy `{"luck": 51, "passes": 4, "segments": 55, "watch": 0}`; F3 executable Kalshi `{"luck": 69, "passes": 3, "segments": 72, "watch": 0}`.
- The formula-only passes are explicit in the ranked table and JSON. F3 high-price NCAAB passes are small (`n` 6–45) and stress-fragile; the historical NFL passes use proxy asks, not live/executable Kalshi prices.

## Parlays: effective legs, dependence, and calibration

`avg_corr` in `real_bets = N / (1 + (N - 1) * avg_corr)` uses Pearson/phi correlation of binary outcomes. The Gaussian-copula all-hit estimate uses the average tetrachoric latent rho in a one-factor equicorrelation approximation; negative average latent rho is clipped at zero for that all-hit probability. It is an approximation, not a fully fitted high-dimensional copula.

The requested whole-ticket identity is `quality_of_whole = quality_of_one_signal * sqrt(n_independent_signals)`. The exports do not define a comparable scalar quality for one signal, so no numeric quality-of-whole score is asserted; `real_bets` is used as the independent-signal count proxy.

| Pair family | Pair count | Outcome phi | Latent rho |
|---|---|---|---|
| Same player, same side | 16871 | 0.1747 | 0.3248 |
| Same player, opposite sides | 16177 | -0.1207 | -0.2899 |
| Same team, different players, same side | 113783 | 0.0025 | 0.0054 |
| Same game, opposing teams, same side | 129477 | -0.0103 | -0.0221 |
| Same-game game lines, same side | 430714 | 0.1985 | 0.3387 |
| Same-game game lines, opposite sides | 382310 | -0.1077 | -0.2078 |
| Same-game mixed prop/game line | 760 | 0.0133 | 0.0322 |
| Different games, same ET slate | 176376 | 0.0194 | 0.0356 |
| NCAAB total regime, same ET slate | 88619 | 0.0077 | 0.0141 |
| Different date and game baseline | 171000 | -0.0080 | -0.0149 |
| PROT: same player, same side | 893 | 0.3117 | 0.5317 |
| PROT: same team, different players | 4441 | 0.0707 | 0.1385 |
| PROT: same game, opposing teams | 5388 | -0.0258 | -0.0576 |
| PROT: cross-game baseline | 463129 | -0.0021 | -0.0046 |
| NHL Under 9.5 cross-game | 0 | not estimable | not estimable |

### Historical Kalshi combo ticket sizes

| Leg count | Tickets | Mean legs | Mean avg_corr | Mean real_bets | Effective fraction |
|---|---|---|---|---|---|
| 2-7 | 21 | 4.6 | 0.0266 | 4.24 | 93.38% |
| 8-15 | 114 | 12.1 | 0.0163 | 10.29 | 85.07% |
| 16-49 | 335 | 30.4 | 0.0148 | 21.14 | 71.34% |
| >=50 | 98 | 68.4 | 0.0149 | 35.21 | 52.37% |

Across all complete archived tickets with every real side ask available: n=352, realized all-hit rate 1.99%; independence mean hit probability 4.25%, Brier 0.019912, LL 0.068318; Gaussian copula mean probability 5.07%, Brier 0.020584, LL 0.075921.
Recent big Kalshi tickets (>=16 legs, Dec 1–26): 266 tickets total, 176 complete with all asks; mean 41.79 legs, avg_corr 0.01478, effective legs 25.75 (65.81%). Observed all-hit rate was 0.00%; independence mean p=1.37%, copula mean p=2.23%.

Recent ticket examples (probabilities use real Kalshi side asks):

| ET date | Legs | Games | avg_corr | real_bets | p all-hit indep | p all-hit copula | Result |
|---|---|---|---|---|---|---|---|
| 2026-12-26 | 65 | 9 | 0.0213 | 27.47 | 0.000379 | 0.003558 | miss |
| 2026-12-26 | 58 | 9 | 0.0203 | 26.89 | 0.000963 | 0.005655 | miss |
| 2026-12-26 | 53 | 9 | 0.0218 | 24.84 | 0.004467 | 0.016154 | miss |
| 2026-12-26 | 46 | 9 | 0.0004 | 45.24 | 0.000914 | 0.000914 | miss |
| 2026-12-26 | 43 | 8 | 0.0165 | 25.40 | 0.001740 | 0.006087 | miss |
| 2026-12-26 | 41 | 8 | 0.0160 | 25.00 | 0.009942 | 0.021363 | miss |
| 2026-12-26 | 41 | 8 | 0.0160 | 25.00 | 0.010164 | 0.021720 | miss |
| 2026-12-26 | 39 | 9 | 0.0163 | 24.09 | 0.010155 | 0.021701 | miss |
| 2026-12-26 | 36 | 8 | 0.0164 | 22.88 | 0.003788 | 0.010062 | miss |
| 2026-12-26 | 35 | 7 | 0.0153 | 23.04 | 0.018178 | 0.032107 | miss |
| 2026-12-26 | 34 | 7 | 0.0154 | 22.56 | 0.018111 | 0.031994 | miss |
| 2026-12-26 | 32 | 9 | 0.0163 | 21.28 | 0.016151 | 0.029720 | miss |

### Dabble 16-leg slips

39 archived 16-leg slips / 624 legs: realized leg hit rate 61.49% versus mean final leg p 64.36%; mean avg_corr 0.01687, mean effective legs 12.78 (79.86%). Among 35 slips with all p_final values, mean independence all-hit p=0.92%, copula p=1.21%, realized all-hit rate 0/35.
- Archived combo data contain no NHL Under 9.5 legs (0 tickets), so the requested PROT-vs-NHL-U9.5 cross-family correlation cannot be estimated from this history. PROT-only estimates are reported above and in JSON.

### Recommended maximum average correlation

Caps below solve for at least 80% effective legs: `avg_corr <= 0.25 / (N - 1)`. This is a conservative ticket design target, not a causal guarantee.

| N legs | Max avg_corr | real_bets at cap | Effective fraction |
|---|---|---|---|
| 8 | 0.03571 | 6.4 | 80.00% |
| 16 | 0.01667 | 12.8 | 80.00% |
| 20 | 0.01316 | 16.0 | 80.00% |
| 25 | 0.01042 | 20.0 | 80.00% |
| 30 | 0.00862 | 24.0 | 80.00% |
| 40 | 0.00641 | 32.0 | 80.00% |
| 50 | 0.00510 | 40.0 | 80.00% |
| 75 | 0.00338 | 60.0 | 80.00% |
| 100 | 0.00253 | 80.0 | 80.00% |
| 150 | 0.00168 | 120.0 | 80.00% |

## Kelly stress (1,000 futures × 500 bets)

The selected pool uses `model_p > cost_eff`; it has 45,253 realized OOS rows and observed mean return -3.15%. Futures use date-cluster block bootstrap with replacement from realized outcomes. Full Kelly is `max(0, p - (1-p)*loss/win)`; quarter Kelly is 0.25× that fraction, using model p and exact offered cost.
| Sizing | P(ever bankroll <= 0.5x) | P(end <= 0.5x) | Median ending bankroll | 10th percentile ending |
|---|---|---|---|---|
| Full Kelly | 81.10% | 51.60% | 0.420 | 0.000 |
| Quarter Kelly | 32.60% | 21.70% | 1.346 | 0.212 |

Largest tested per-bet cap keeping P(ever halved) below 5%: full-Kelly schedule 0.75%, quarter-Kelly schedule 1.00%; fixed flat stake 0.75%. These are empirical stress diagnostics, not staking instructions.

## Maker adverse-selection diagnostic (no maker ROI/EDGE claim)

Ran `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet`: 9,989 rows over 10 ET dates; the 15-date coverage gate fails, so no maker ROI/EDGE conclusion is made. F3 strict future-min-ask fills: 6.46% at bid and 10.90% at bid+1c.
The cell table reports fill-conditional hit-rate differences only; positive values denote higher realized hit rate on fills than the comparison group; negative values denote adverse selection.

| Ask band / limit | Rows | Fills | Fill rate | E[y|fill] - E[y|all] pp | E[y|fill] - E[y|unfilled] pp |
|---|---|---|---|---|---|
| ALL\|bid | 9989 | 1260 | 12.61% | 2.13 | 2.44 |
| ALL\|bid1c | 9989 | 2508 | 25.11% | 0.47 | 0.63 |
| 35-65\|bid | 1714 | 350 | 20.42% | -0.13 | -0.16 |
| 35-65\|bid1c | 1714 | 518 | 30.22% | -0.93 | -1.33 |
| 65-80\|bid | 1474 | 265 | 17.98% | -0.95 | -1.16 |
| 65-80\|bid1c | 1474 | 416 | 28.22% | -0.81 | -1.13 |
| 80-95\|bid | 2355 | 245 | 10.40% | -0.24 | -0.27 |
| 80-95\|bid1c | 2355 | 597 | 25.35% | 0.09 | 0.13 |

## Noise-fit diagnostic and practical gate

F3 has 18 ET dates. Illustratively, k=10 features gives `fake_r2 = k/(n_days-1) = 0.5882`. This is a noise-fit diagnostic, not an OOS score.
- **Promotion gate:** require source-specific OOS `t >= 3` and source-specific Sharpe above `best_of(tries)`. Otherwise cap exposure. Keep historical proxy passes out of a live Kalshi pool until validated on real Kalshi asks; cap stress-fragile formula passes despite their nominal t/best-of pass.
- Quarter Kelly materially reduces but does not remove drawdown risk in the empirical simulation; the selected pool itself loses on average, so these Kelly numbers should be read as a failure-mode stress, not as evidence of edge.

## Method and source notes

- Source formula: [The Math You Need for Quant Trading](https://x.com/i/article/2135469216341852160) (X post: https://x.com/helicerat0x/status/2136886967048516048).
- `t = mean_profit_per_bet / sd_profit_per_bet * sqrt(n)`; `trades_needed = (3 * swing / avg)^2`; selected bets use unit-cost returns and include only model-positive rows.
- Other supplied identities: `fake_r2 = n_features/(n_days-1)`; `real_bets = N/(1+(N-1)*avg_corr)`; `quality_of_whole = quality_of_one_signal*sqrt(n_independent_signals)`; quarter-Kelly `f = max(0,p-(1-p)*loss/win)*0.25`.
- Historical OOS uses precomputed monthly/season OOS predictions from derived exports. F3 is a separate forward quote/results panel with ET dates. No random k-fold was used.
- Effective legs use empirical outcome phi; copula probability uses an average latent Gaussian rho as a low-dimensional approximation. Ticket predictions use real Kalshi side asks; Dabble probabilities use stored `p_final` leg estimates.
- F3 fake-R2 candidate segment count: 76; no raw SQLite/WAL/SHM was opened or modified. No API calls, bets, live wiring, or model changes were made.
- Full source-separated segment metrics, cell-level Brier/log-loss, ticket summaries, Dabble slips, calibration, correlation estimates, stress rows, and JSON provenance are in the companion JSON.
