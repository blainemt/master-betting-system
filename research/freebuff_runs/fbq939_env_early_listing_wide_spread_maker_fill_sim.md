# FBQ-939: Maker quoting inside wide first-hour Kalshi spreads (fill-conditional sim)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)  
**Confidence:** HIGH for the maker-ROI rejection (primary cell clustered CI lower bounds are below zero and the shadow anchor is negative too); MODERATE overall because B1_market_close coverage is partial (2,039/30,636 test tickers) and the shadow anchor spans 10 ET dates.

Child of FBQ-902. Research only: no bets, no APIs, no live edits, no git commit/push. All new artifacts live in `research/freebuff_runs/`.

## 1. Strongest counterargument first

**Fills are adversely selected and E[y|fill] erases the spread.** This is confirmed:
- Primary cell `test|L_bid|wide_3-5c|ALL|ALL`: n_fill=2,064 over 15 ET dates (fill rate 18.30%); filled outcomes y=0.5213 vs mean filled limit L=0.5206 -> gross edge +0.07pp before fees; filled rows sit -1.73pp vs entry mid.
- After the FBQ-400 maker ceil fee schedule (rate 0.0175), ROI is -1.75% (game-clustered CI [-5.77%, +1.95%], ET-date-clustered CI [-5.82%, +2.63%]); exact unrounded-fee ROI -0.42%, zero-fee ROI 0.13%. Filled quotes are selected on adverse moves; the quoted spread does not compensate.

## 2. Data and fixed split (verified counts)

- First-hour panel: quote_time_log Dec-2026 compact 3,351,038 rows / 76,329 tickers -> entry rows 146,962 -> settled tickers 46,075 (92,150 ticker-side rows) across 24 ET dates (2026-12-03..2026-12-27).
- Fixed split: train 2026-12-03..2026-12-10 (8 ET dates, 15,439 yes tickers) -> test 2026-12-11..2026-12-27 (16 ET dates, 30,636 yes tickers); games ET mismatch = 0; Nov 28-29 rows = 0; DNP excluded = 0 among settled.
- **F3 coverage: PASS** (full quote_time_log x results.jsonl: 25 ET dates 12-03..12-28, 30,636 yes tickers >= 15 dates / >=23k legs; no single-date real_kalshi_combos alone).
- Outcomes: results_jsonl_ncaab 14,575, games_table 12,362, results_jsonl+box_verified 10,714, results_jsonl 8,424; left-censored tickers 1,052 excluded.
- B1_market_close coverage: AVAILABLE_PARTIAL (2039/30636 test rows) -> dual-baseline gate cannot be fully satisfied.

## 3. Maker fill-conditional results

### 3a. Shadow anchor (FBQ-400 simulator on `fbq404_work/shadow_sim.parquet`)

Source rows 9,989 / 10 ET dates / 435 games; fill_bid 12.61%, fill_1c 25.11%.

| variant | n_fill | y_fill | mean_L | adverse | ROI maker | CI gid | CI date | ROI exact | ROI fee0 | taker stress |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| L_bid | 1,260 | 0.5270 | 0.4969 | +2.13pp | -0.97% | [-5.83%, +4.20%] | [-4.96%, +3.22%] | 0.31% | 0.92% | -2.28% |
| L_1c | 2,508 | 0.5104 | 0.5016 | +0.47pp | -1.78% | [-5.19%, +1.51%] | [-4.66%, +1.14%] | -0.42% | 0.15% | -2.89% |

Shadow overall is also negative on the maker schedule (L_bid -0.97%, L_1c -1.78%); zero-fee and exact-unrounded are near zero/small positive, so adverse selection plus fee schedule leaves no margin.

### 3b. First-hour panel, test split, ALL/ALL (spread buckets)

| variant | bucket | n | n_fill | dates | fill% | y_fill | mean_L | y-L | adv vs mid | ROI maker | CI gid | CI date | ROI exact | ROI fee0 | placebo ROI (p) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|
| L_bid | 1c | 13,898 | 6,309 | 16 | 45.4% | 0.4524 | 0.4695 | -1.71pp | -2.21pp | -5.66% | [-8.89%, -2.10%] | [-8.64%, -2.45%] | -4.24% | -3.65% | -6.46% (p=0.222) | 1.000 |
| L_bid | 2c | 9,334 | 2,662 | 16 | 28.5% | 0.4474 | 0.4679 | -2.05pp | -3.05pp | -6.38% | [-10.81%, -1.93%] | [-11.06%, -2.01%] | -4.98% | -4.38% | -4.01% (p=0.938) | 1.000 |
| L_bid | wide_3-5c | 11,280 | 2,064 | 15 | 18.3% | 0.5213 | 0.5206 | +0.07pp | -1.73pp | -1.75% | [-5.77%, +1.95%] | [-5.82%, +2.63%] | -0.42% | 0.13% | -4.03% (p=0.096) | 1.000 |
| L_bid | all_le5c | 34,512 | 11,035 | 16 | 32.0% | 0.4641 | 0.4787 | -1.46pp | -2.33pp | -5.04% | [-7.81%, -2.34%] | [-7.54%, -1.88%] | -3.64% | -3.05% | -8.98% (p=0.002) | 1.000 |
| L_bid | very_wide_gt5c | 26,210 | 1,132 | 15 | 4.3% | 0.4108 | 0.4505 | -3.97pp | -9.40pp | -10.79% | [-19.14%, -1.86%] | [-16.40%, -4.73%] | -9.44% | -8.81% | -6.72% (p=0.946) | 1.000 |
| L_1c | 1c | 13,898 | 6,309 | 16 | 45.4% | 0.4524 | 0.4695 | -1.71pp | -2.21pp | -5.66% | [-9.17%, -2.36%] | [-8.41%, -2.99%] | -4.24% | -3.65% | -6.15% (p=0.335) | 1.000 |
| L_1c | 2c | 9,334 | 5,978 | 16 | 64.0% | 0.4711 | 0.4823 | -1.12pp | -1.12pp | -4.31% | [-6.23%, -2.41%] | [-6.17%, -2.25%] | -2.85% | -2.33% | -3.94% (p=0.645) | 1.000 |
| L_1c | wide_3-5c | 11,280 | 4,197 | 15 | 37.2% | 0.5161 | 0.5211 | -0.50pp | -1.28pp | -2.83% | [-5.04%, -0.57%] | [-4.58%, -1.19%] | -1.45% | -0.97% | -3.82% (p=0.188) | 1.000 |
| L_1c | all_le5c | 34,512 | 16,484 | 16 | 47.8% | 0.4754 | 0.4873 | -1.19pp | -1.58pp | -4.41% | [-6.33%, -2.68%] | [-5.65%, -2.95%] | -2.98% | -2.44% | -9.44% (p=0.002) | 1.000 |
| L_1c | very_wide_gt5c | 26,210 | 1,978 | 15 | 7.5% | 0.3711 | 0.4043 | -3.33pp | -8.27pp | -10.44% | [-17.66%, -2.85%] | [-15.55%, -5.77%] | -8.84% | -8.23% | -7.06% (p=0.940) | 1.000 |

Price-matched placebo = filled rows in other spread buckets, stratified by series x floor(L/0.05); p = fraction of 500 placebo resamples with ROI >= observed.

### 3c. Gate-eligible cells by sport/market/side (test split, wide_3-5c unless noted)

| cell | n_fill | dates | ROI maker | CI gid | CI date | placebo ROI | placebo p | BH q | Holm |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| test|L_bid|wide_3-5c|NFL|ALL | 5 | 3 | 8.99% | [+6.38%, +9.89%] | [+7.53%, +9.89%] | -0.45% | 0.469 | 0.032 | 1.000 |
| test|L_bid|wide_3-5c|NBA|game | 421 | 13 | 2.75% | [-10.47%, +18.19%] | [-7.31%, +23.86%] | -11.19% | 0.004 | 1.000 | 0.443 |
| test|L_bid|all_le5c|NHL|game | 638 | 12 | 2.58% | [-5.63%, +11.48%] | [-7.84%, +14.52%] | 3.24% | 0.695 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NHL|game | 1,118 | 12 | 1.84% | [-4.41%, +7.24%] | [-5.74%, +7.97%] | 7.11% | 1.000 | 1.000 | 1.000 |
| test|L_1c|wide_3-5c|NHL|game | 467 | 10 | -0.34% | [-8.37%, +8.23%] | [-9.54%, +7.01%] | 4.58% | 0.914 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NHL|ALL | 1,877 | 13 | -0.35% | [-4.12%, +3.19%] | [-6.10%, +4.32%] | 4.03% | 1.000 | 1.000 | 1.000 |
| test|L_bid|all_le5c|NHL|ALL | 1,016 | 13 | -0.60% | [-5.72%, +5.18%] | [-8.61%, +7.44%] | 3.65% | 0.998 | 1.000 | 1.000 |
| test|L_1c|wide_3-5c|NBA|game | 683 | 13 | -0.60% | [-8.28%, +8.40%] | [-5.98%, +11.77%] | -7.15% | 0.014 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|NBA|ALL | 1,551 | 14 | -0.70% | [-5.21%, +3.46%] | [-6.10%, +4.04%] | -5.08% | 0.006 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|ALL|game | 865 | 14 | -1.03% | [-8.21%, +7.32%] | [-7.70%, +6.76%] | -5.88% | 0.050 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|ALL|ALL|side_no | 1,182 | 15 | -1.16% | [-5.50%, +3.03%] | [-5.82%, +3.39%] | -2.10% | 0.309 | 1.000 | 1.000 |
| test|L_1c|wide_3-5c|NBA|ALL | 2,987 | 14 | -1.65% | [-3.92%, +0.81%] | [-3.83%, +0.24%] | -4.56% | 0.016 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|NBA|prop | 1,130 | 12 | -1.88% | [-6.25%, +2.39%] | [-7.08%, +3.40%] | -2.91% | 0.311 | 1.000 | 0.443 |
| test|L_1c|wide_3-5c|NBA|prop | 2,304 | 12 | -1.93% | [-4.09%, +0.42%] | [-4.65%, +0.35%] | -3.80% | 0.094 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|ALL|prop | 1,199 | 12 | -2.23% | [-6.45%, +1.90%] | [-8.19%, +2.99%] | -2.96% | 0.369 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|NHL|game | 194 | 10 | -2.58% | [-13.84%, +8.00%] | [-13.07%, +6.49%] | 6.76% | 0.968 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NHL|prop | 759 | 8 | -2.94% | [-7.46%, +1.57%] | [-8.69%, +1.02%] | -0.13% | 0.996 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|ALL|ALL|side_yes | 882 | 15 | -2.94% | [-10.41%, +5.01%] | [-9.30%, +3.83%] | -6.64% | 0.114 | 1.000 | 1.000 |
| test|L_1c|wide_3-5c|NHL|ALL | 723 | 13 | -3.18% | [-10.18%, +3.32%] | [-11.25%, +2.61%] | 2.71% | 0.992 | 1.000 | 1.000 |
| test|L_bid|all_le5c|NBA|prop | 5,905 | 12 | -3.44% | [-5.58%, -1.25%] | [-6.00%, -0.24%] | -7.28% | 0.002 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NBA|prop | 8,929 | 12 | -3.53% | [-4.93%, -2.07%] | [-5.01%, -2.14%] | -8.81% | 0.002 | 1.000 | 1.000 |
| test|L_bid|all_le5c|ALL|prop | 6,283 | 12 | -3.58% | [-5.70%, -1.43%] | [-6.16%, -0.90%] | -7.10% | 0.002 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|NHL|ALL | 263 | 13 | -3.90% | [-13.31%, +4.98%] | [-16.58%, +4.47%] | 3.59% | 0.964 | 1.000 | 0.443 |
| test|L_1c|all_le5c|NBA|ALL | 12,529 | 14 | -3.95% | [-5.87%, -1.80%] | [-5.36%, -2.13%] | -9.65% | 0.002 | 1.000 | 1.000 |
| test|L_bid|all_le5c|NBA|ALL | 8,698 | 14 | -4.62% | [-7.78%, -1.25%] | [-7.54%, -1.10%] | -8.97% | 0.002 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NBA|game | 3,600 | 13 | -4.98% | [-11.29%, +1.91%] | [-8.98%, +0.51%] | -11.99% | 0.002 | 1.000 | 1.000 |
| test|L_bid|all_le5c|ALL|ALL | 11,035 | 16 | -5.04% | [-7.81%, -2.34%] | [-7.54%, -1.88%] | -8.98% | 0.002 | 1.000 | 1.000 |
| test|L_bid|all_le5c|NHL|prop | 378 | 8 | -5.38% | [-13.65%, +1.74%] | [-17.00%, +1.98%] | 4.42% | 1.000 | 1.000 | 1.000 |
| test|L_bid|1c|ALL|ALL | 6,309 | 16 | -5.66% | [-8.89%, -2.10%] | [-8.64%, -2.45%] | -6.46% | 0.222 | 1.000 | 1.000 |
| test|L_bid|2c|ALL|ALL | 2,662 | 16 | -6.38% | [-10.81%, -1.93%] | [-11.06%, -2.01%] | -4.01% | 0.938 | 1.000 | 1.000 |
| test|L_bid|all_le5c|NCAAB|ALL | 557 | 11 | -6.52% | [-15.10%, +1.47%] | [-16.83%, +3.55%] | -10.44% | 0.130 | 1.000 | 1.000 |
| test|L_bid|all_le5c|NCAAB|game | 557 | 11 | -6.52% | [-15.23%, +1.50%] | [-16.57%, +3.42%] | -10.30% | 0.144 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|NCAAB|ALL | 245 | 11 | -6.62% | [-18.40%, +6.87%] | [-18.31%, +17.30%] | -7.40% | 0.423 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|NCAAB|game | 245 | 11 | -6.62% | [-18.64%, +6.06%] | [-17.62%, +17.63%] | -7.53% | 0.457 | 1.000 | 0.443 |
| test|L_1c|wide_3-5c|NHL|prop | 256 | 8 | -6.63% | [-14.62%, +1.15%] | [-15.53%, -0.59%] | 0.44% | 0.988 | 1.000 | 1.000 |
| test|L_bid|wide_3-5c|NHL|prop | 69 | 8 | -6.80% | [-26.39%, +11.04%] | [-25.28%, +10.10%] | -2.48% | 0.756 | 1.000 | 1.000 |
| test|L_bid|all_le5c|ALL|game | 4,752 | 15 | -6.92% | [-12.76%, -0.63%] | [-11.74%, -0.94%] | -11.59% | 0.002 | 1.000 | 1.000 |
| test|L_bid|all_le5c|NBA|game | 2,793 | 13 | -7.07% | [-16.28%, +3.45%] | [-12.65%, +0.67%] | -12.25% | 0.002 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NCAAB|ALL | 1,089 | 11 | -9.86% | [-15.72%, -3.41%] | [-15.52%, -4.40%] | -13.42% | 0.092 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NCAAB|game | 1,089 | 11 | -9.86% | [-15.78%, -3.80%] | [-15.43%, -3.88%] | -13.24% | 0.102 | 1.000 | 1.000 |
| test|L_1c|wide_3-5c|NCAAB|ALL | 477 | 11 | -10.78% | [-19.65%, -2.65%] | [-17.17%, +0.32%] | -10.35% | 0.515 | 1.000 | 1.000 |
| test|L_1c|wide_3-5c|NCAAB|game | 477 | 11 | -10.78% | [-19.59%, -2.11%] | [-17.21%, +0.18%] | -10.50% | 0.535 | 1.000 | 1.000 |
| test|L_1c|all_le5c|NFL|ALL | 989 | 8 | -12.38% | [-21.86%, -1.95%] | [-19.37%, +1.13%] | NA | NA | 1.000 | 1.000 |
| test|L_1c|all_le5c|NFL|game | 989 | 8 | -12.38% | [-21.58%, -2.64%] | [-19.56%, +0.20%] | NA | NA | 1.000 | 1.000 |
| test|L_bid|all_le5c|NFL|ALL | 764 | 8 | -14.37% | [-27.65%, -0.42%] | [-22.03%, +4.18%] | NA | NA | 1.000 | 1.000 |
| test|L_bid|all_le5c|NFL|game | 764 | 8 | -14.37% | [-27.02%, -1.93%] | [-21.15%, +2.85%] | NA | NA | 1.000 | 1.000 |
| test|L_1c|wide_3-5c|NFL|ALL | 10 | 3 | -22.24% | [-48.72%, +2.04%] | [-46.81%, +2.04%] | -5.81% | 0.836 | 1.000 | 1.000 |

Gate-eligible cells are test-split spread<=0.05 buckets; `very_wide_gt5c` is diagnostic only.

## 4. Model and feature discovery

Fixed Dec-2026 split (spread<=0.05, non-left-censored): train 5,167 rows (8 dates) -> test 17,393 rows (16 dates); game overlap=0, ticker overlap=0. RESID_FIRST = series dummies + entry spread offset on logit(entry mid), ridge lam=25; RESID_FULL adds all 9 new candidates.

### 4a. Model vs baselines on test split (Brier / log-loss; lower is better)

| model | baseline | n | Brier model | Brier base | logloss model | logloss base | model better? |
|---|---|---:|---:|---:|---:|---:|---|
| RESID_FIRST | kalshi_entry_mid | 17,393 | 0.13910 | 0.13816 | 0.43790 | 0.43479 | no |
| RESID_FIRST | kalshi_close_mid | 17,393 | 0.13910 | 0.13708 | 0.43790 | 0.43170 | no |
| RESID_FIRST | B1_market_close | 1,696 | 0.22999 | 0.22667 | 0.65217 | 0.64487 | no |
| RESID_FULL | kalshi_entry_mid | 17,393 | 0.13964 | 0.13816 | 0.43998 | 0.43479 | no |
| RESID_FULL | kalshi_close_mid | 17,393 | 0.13964 | 0.13708 | 0.43998 | 0.43170 | no |
| RESID_FULL | B1_market_close | 1,696 | 0.23171 | 0.22667 | 0.65619 | 0.64487 | no |

Univariate test metrics: entry mid Brier 0.13816 / logloss 0.43479; close mid Brier 0.13708 / logloss 0.43170; RESID_FIRST Brier 0.13910 / logloss 0.43790.

### 4b. New candidate sweeps (Dec-2026 + historical WF NBA props)

| family | candidate | fold | metric | gain (base-model loss) | CI gid | p gid | CI date | p date | BH q (sweep family) | Holm |
|---|---|---|---|---:|---|---:|---|---:|---:|---:|
| feature_discovery | new_ask_size_share | test | brier | 0.000056 | [-0.000059, +0.000157] | 0.167 | [-0.000057, +0.000203] | 0.197 | 0.918 | 1.000 |
| feature_discovery | new_ask_size_share | test | logloss | 0.000202 | [-0.000089, +0.000498] | 0.093 | [-0.000086, +0.000509] | 0.089 | 0.860 | 1.000 |
| feature_discovery | new_fh_spread_widen_c | test | brier | -0.000026 | [-0.000062, +0.000007] | 0.939 | [-0.000059, +0.000011] | 0.922 | 1.000 | 1.000 |
| feature_discovery | new_fh_spread_widen_c | test | logloss | -0.000088 | [-0.000170, -0.000000] | 0.975 | [-0.000168, +0.000001] | 0.973 | 1.000 | 1.000 |
| feature_discovery | new_fh_n_snaps | test | brier | -0.000375 | [-0.000730, -0.000020] | 0.983 | [-0.000700, -0.000065] | 0.991 | 1.000 | 1.000 |
| feature_discovery | new_fh_n_snaps | test | logloss | -0.001168 | [-0.002261, -0.000164] | 0.987 | [-0.001938, -0.000424] | 0.997 | 1.000 | 1.000 |
| feature_discovery | new_team_out_count | test | brier | -0.000013 | [-0.000137, +0.000112] | 0.580 | [-0.000094, +0.000075] | 0.605 | 1.000 | 1.000 |
| feature_discovery | new_team_out_count | test | logloss | -0.000011 | [-0.000400, +0.000370] | 0.529 | [-0.000287, +0.000314] | 0.542 | 1.000 | 1.000 |
| feature_discovery | new_player_min5 | test | brier | -0.000017 | [-0.000107, +0.000071] | 0.638 | [-0.000110, +0.000091] | 0.625 | 1.000 | 1.000 |
| feature_discovery | new_player_min5 | test | logloss | -0.000072 | [-0.000338, +0.000181] | 0.725 | [-0.000335, +0.000236] | 0.708 | 1.000 | 1.000 |
| feature_discovery | new_player_stat_gap5 | test | brier | -0.000210 | [-0.000430, -0.000003] | 0.977 | [-0.000405, -0.000052] | 0.998 | 1.000 | 1.000 |
| feature_discovery | new_player_stat_gap5 | test | logloss | -0.000969 | [-0.001894, -0.000122] | 0.990 | [-0.001719, -0.000434] | 1.000 | 1.000 | 1.000 |
| feature_discovery | new_player_stat_std5 | test | brier | -0.000023 | [-0.000081, +0.000037] | 0.791 | [-0.000082, +0.000038] | 0.765 | 1.000 | 1.000 |
| feature_discovery | new_player_stat_std5 | test | logloss | -0.000042 | [-0.000238, +0.000134] | 0.661 | [-0.000216, +0.000093] | 0.715 | 1.000 | 1.000 |
| feature_discovery | new_team_3pt_share5 | test | brier | 0.000037 | [-0.000164, +0.000273] | 0.390 | [-0.000130, +0.000218] | 0.322 | 1.000 | 1.000 |
| feature_discovery | new_team_3pt_share5 | test | logloss | 0.000050 | [-0.000444, +0.000578] | 0.434 | [-0.000336, +0.000516] | 0.411 | 1.000 | 1.000 |
| feature_discovery | new_sched_3in4 | test | brier | 0.000031 | [-0.000141, +0.000200] | 0.355 | [-0.000089, +0.000184] | 0.330 | 1.000 | 1.000 |
| feature_discovery | new_sched_3in4 | test | logloss | 0.000117 | [-0.000341, +0.000539] | 0.282 | [-0.000168, +0.000501] | 0.249 | 1.000 | 1.000 |
| feature_discovery_hist | hist|hist_player_stat_gap5 | hist_2025-26 | brier | 0.000268 | [+0.000027, +0.000531] | 0.016 | [+0.000031, +0.000514] | 0.014 | 0.266 | 1.000 |
| feature_discovery_hist | hist|hist_player_stat_gap5 | hist_2025-26 | logloss | 0.000549 | [+0.000053, +0.001091] | 0.019 | [+0.000043, +0.001069] | 0.016 | 0.266 | 1.000 |
| feature_discovery_hist | hist|hist_player_stat_std5 | hist_2025-26 | brier | 0.000394 | [-0.000396, +0.001210] | 0.169 | [-0.000426, +0.001148] | 0.150 | 0.860 | 1.000 |
| feature_discovery_hist | hist|hist_player_stat_std5 | hist_2025-26 | logloss | 0.000858 | [-0.000806, +0.002561] | 0.159 | [-0.000846, +0.002433] | 0.137 | 0.860 | 1.000 |
| feature_discovery_hist | hist|hist_player_min5 | hist_2025-26 | brier | -0.000079 | [-0.000821, +0.000712] | 0.571 | [-0.000860, +0.000718] | 0.583 | 1.000 | 1.000 |
| feature_discovery_hist | hist|hist_player_min5 | hist_2025-26 | logloss | -0.000151 | [-0.001690, +0.001500] | 0.570 | [-0.001767, +0.001523] | 0.576 | 1.000 | 1.000 |
| feature_discovery_hist | hist|hist_team_3pt_share5 | hist_2025-26 | brier | -0.000504 | [-0.001228, +0.000277] | 0.907 | [-0.001205, +0.000253] | 0.910 | 1.000 | 1.000 |
| feature_discovery_hist | hist|hist_team_3pt_share5 | hist_2025-26 | logloss | -0.001064 | [-0.002572, +0.000615] | 0.909 | [-0.002560, +0.000524] | 0.914 | 1.000 | 1.000 |
| feature_discovery_hist | hist|hist_sched_3in4 | hist_2025-26 | brier | -0.000494 | [-0.001396, +0.000332] | 0.868 | [-0.001366, +0.000364] | 0.883 | 1.000 | 1.000 |
| feature_discovery_hist | hist|hist_sched_3in4 | hist_2025-26 | logloss | -0.001038 | [-0.002900, +0.000652] | 0.867 | [-0.002828, +0.000723] | 0.890 | 1.000 | 0.879 |

**Historical analog (read-only odds_hist.db real-vig consensus open h>=6h vs close h<=0.5, NBA props, outcomes from box_compact):** status AVAILABLE; 3,005 same-line open/close pairs -> 2,655 outcome-matched; train 2024-25 871 -> test 2025-26 1,784 (markets {'player_points': 1620, 'player_threes': 1035}). 2023-24 has zero h>=6h open snapshots, so the historical season WF can only train on 2024-25 and test on 2025-26 (NBA props); 2026-27 has no settled outcomes.

Hist test: base offset-model Brier 0.24007 vs open mid 0.24031 vs close mid 0.23677; candidate models:

| candidate | Brier model | logloss model | coverage |
|---|---:|---:|---:|
| hist_player_stat_gap5 | 0.23980 | 0.67236 | 99.608% |
| hist_player_stat_std5 | 0.23968 | 0.67205 | 99.383% |
| hist_player_min5 | 0.24015 | 0.67306 | 99.608% |
| hist_team_3pt_share5 | 0.24057 | 0.67398 | 100.000% |
| hist_sched_3in4 | 0.24056 | 0.67395 | 100.000% |

Only `hist_player_stat_gap5` shows a positive date-clustered Brier gain (+0.000268, p=0.014) but it fails BH/Holm across the sweep/global families and does not beat the close mid; the Dec-2026 panel does not confirm it (gain -0.000210). No candidate is promoted.

### 4c. Calibration: close vs entry mid (test split)

- brier: close-mid gain over entry-mid = 0.001082 (CI [+0.0028%, +0.2079%], p=0.022, n=17,393).
- logloss: close-mid gain over entry-mid = 0.003089 (CI [+0.0201%, +0.5838%], p=0.019, n=17,393).

## 5. Multiplicity and pass/fail gate

- Global BH/Holm across every test cell: 224 tests (224 finite p), min p=0.0010, BH<=0.05 = 14, Holm<=0.05 = 0, min BH=0.032. The 14 global BH-significant tests are: 2 = tiny NFL wide_3-5c L_bid cell (n_fill=5, 3 dates, +8.99% ROI, fails n>=50/>=15 dates and Holm) and 12 = maker-minus-placebo comparisons for all_le5c (observed maker ROI still negative, -5.04%/-4.41%, just less negative than price-matched placebo); none is a positive-ROI gate-qualifying cell.
- Feature-sweep family: 56 tests, min p=0.0140, BH<=0.05 = 0, Holm<=0.05 = 0.

| gate criterion | result |
|---|---|
| F3 coverage (15+ ET dates, 23k+ legs, quote_time_log x results.jsonl) | PASS |
| B1_market_close full coverage | AVAILABLE_PARTIAL (2,039/30,636) -> FAIL full dual-baseline |
| Maker OOS fee-adjusted ROI > 0 (gate-eligible cell with n_fill>=50 & >=15 dates) | FAIL |
| Game- and ET-date-clustered 95% CI lower > 0 (same cells) | FAIL |
| n_fill >= 50 over >= 15 ET dates | PASS |
| BH q <= 0.05 and Holm <= 0.05 (same cell) | FAIL |
| Model beats Kalshi mid on Brier and log-loss | FAIL |
| Model beats B1_market_close on Brier and log-loss | FAIL |
| **All EDGE criteria met** | **FAIL** |

Gate-eligible maker cells tested: 60 (test split, spread<=0.05); those meeting n_fill>=50 and >=15 dates: 14; primary wide 3-5c ALL ALL L_bid ROI -1.75% (gid CI [-5.77%, +1.95%], date CI [-5.82%, +2.63%]); best qualifying-n cell by ROI: `test|L_bid|wide_3-5c|ALL|ALL|side_no` at -1.16% (CI gid [-5.50%, +3.03%], CI date [-5.82%, +3.39%]); qualifying EDGE cells: 0. Among all 60 gate-eligible cells, 5 have positive ROI point estimates: tiny NFL wide_3-5c L_bid (n_fill=5, 3 dates, the only one with both CI lower bounds > 0), NBA game wide_3-5c L_bid (+2.75%, n_fill=421, 13 dates, CI crosses 0), and NHL all_le5c game (+2.58% L_bid / +1.84% L_1c, 12 dates, CI crosses 0); none meets n_fill>=50 & >=15 dates together with CI lower >0 and BH/Holm.

## 6. Why it missed (exact reasons)

1. **Adverse selection absorbs the spread.** In the primary wide 3-5c L_bid cell, filled quotes earn E[y|fill]-L = +0.07pp before fees and fill -1.73pp vs entry mid; fills occur on adverse price moves, so the wide quoted spread is compensation for informed flow, not edge.
2. **Fees turn gross-zero into negative.** Maker ceil fee (0.0175 rate) is typically $0.01/contract (~1.9% of a ~0.52 stake), giving ROI -1.75% (game CI [-5.77%, +1.95%], date CI [-5.82%, +2.63%]); zero-fee ROI is only 0.13%. L_1c is -2.83%, and 1c/2c/all_le5c are also negative.
3. **Even wider is worse, not better.** Diagnostic `very_wide_gt5c` L_bid ROI -10.79%; extra spread width marks uncertainty/adverse selection.
4. **Side split does not rescue it:** `test|L_1c|wide_3-5c|ALL|ALL|side_no` n_fill=2,417, ROI -2.19% (gid CI [-5.17%, +0.79%]); `test|L_1c|wide_3-5c|ALL|ALL|side_yes` n_fill=1,780, ROI -4.24% (gid CI [-9.67%, +0.50%]); `test|L_bid|wide_3-5c|ALL|ALL|side_no` n_fill=1,182, ROI -1.16% (gid CI [-5.50%, +3.03%]); `test|L_bid|wide_3-5c|ALL|ALL|side_yes` n_fill=882, ROI -2.94% (gid CI [-10.41%, +5.01%]).
5. **No model/feature rescue.** RESID_FIRST loses to Kalshi entry mid (Brier 0.13910 vs 0.13816), close mid (0.13708) and B1 (0.22999 vs 0.22667); global BH<=0.05=14/224 (12 maker-minus-placebo comparisons + tiny n=5 NFL cell; none is a positive-ROI qualifying cell), Holm<=0.05=0, feature-sweep family BH/Holm=0.

## 7. Confidence and next branches

**Confidence:** HIGH for the maker-ROI rejection (primary cell clustered CI lower bounds are below zero and the shadow anchor is negative too); MODERATE overall because B1_market_close coverage is partial (2,039/30,636 test tickers) and the shadow anchor spans 10 ET dates.

**Next branches (if NO EDGE):**
1. Queue- and depth-aware multi-level passive quoting: only post inside wide spreads when ask-side depth share / spread-widening microstructure indicates low informed flow, with cancel-before-adverse-move rules; requires >=30s forward quote capture over >=15 settled ET dates and the FBQ-400 strict min-ask<=L fill simulator (new_ask_size_share was the only positive Dec feature, p=0.197, so test its interaction with fill selection).
2. Abandon first-hour wide-spread maker quoting and test close-time relative value / inventory hedging: close_mid beats entry_mid on test Brier (0.13708 vs 0.13816) and logloss (0.43170 vs 0.43479), and historical close beats open Brier (0.23677 vs 0.24031), so evaluate close-time taker entries at real asks (FBQ-902) or hedge maker inventory with correlated same-game/cross-market legs.

## 8. Guardrails, caveats, artifacts

- CoS-064: real Kalshi asks only (no `translated_main_fair` synthetic rows); spread<=0.05 primary gate; DNP excluded; exact taker fee reference `ceil(7*p*(1-p)*100)/100`; maker ROI from FBQ-400 `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (shadow anchor) and the first-hour panel standardized with `standardize_shadow_cache`; strict min-ask<=L at bid and bid+1c; maker schedule `ceil(0.0175*p*(1-p)*100)/100` plus exact unrounded, zero-fee and taker-stress variants.
- ET slate dates (UTC->America/New_York) before joins; games ET mismatch = 0; Nov 28-29 rows = 0; SQLite `odds_hist.db` opened only with `file:...?mode=ro` + `PRAGMA query_only=ON`; no other DBs opened; no recursive grep over data/; no bets/APIs/secrets/live edits; no git commit/push; no tracked report overwritten (MASTER_FINDINGS append only).
- B=500 bootstrap (fast research setting) with game- and ET-date-clustered CIs; BH and Holm across all tests (224) and feature-sweep family (56).
- Caveats: B1_market_close is AVAILABLE_PARTIAL (2,039/30,636 test tickers; no NCAAB B1); shadow anchor covers 10 ET dates; historical analog has no 2023-24 open snapshots (only 2024-25 -> 2025-26 NBA props, 2,655 matched); Dec player features cover NBA 91%, NHL 92%, NBA injury 71%, NBA team 3pt 95%, schedule 65% (median-filled for missing rows); first-hour snapshot is the first valid pregame quote, not a continuous quote stream.
- Artifacts: `research/freebuff_runs/fbq939_env_early_listing_wide_spread_maker_fill_sim.py`, `.json`, `.md`; `preds_csv_kept=False` (verdict NO EDGE); intermediate `fbq939_work/` deleted after report; full cell/test metrics are in the JSON.
