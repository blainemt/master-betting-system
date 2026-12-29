# FBQ-853 — Pooled RFQ haircut regression on correlation class, leg price mix and quote staleness

Generated: 2026-12-28T02:34:43.530767+00:00 (UTC). Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite, no git commit/push.

## Verdict: **INCONCLUSIVE**

- **EDGE = False. DEPLOYABLE_FIX = False.**
- **Strongest counterargument first:** Only 3 quote-matched 2-8 leg fills pass any staleness gate (0 at <=10 min), the fixed Dec-13..26 test window is 4 ET dates/38 fills, and matched fills are selected long-shot combos with 0/66 settled hits; the N=98 regression is observational on a selected fill sample, so coefficient CIs can be significant in-sample/LODO without validating a tradable haircut or small-K curve.
- **Confidence:** high that no EDGE and no deployable fix is supported; moderate for the signs of log_n_legs/log price/cross-sport-share drivers; low for same-game-share magnitude and staleness because of small test window and 2-8 leg sparsity
- **What the data show:** In the 98 quote-matched Dec-2026 RFQ fills (10 ET dates), the pooled log-ratio haircut is positively associated with log leg count and cross-sport pair share, negatively associated with mean leg price, and **not** associated with quote staleness; same-game share is positive but fragile and small-K (2-8) remains 3 fills. All 66 settled matched fills lost (0 hits; fee-adjusted realized ROI -100% on that selected subset), and no feature or class cell passes the EDGE gate (n>=50, >=15 ET dates, CI>0, BH/Holm).
- **F3 guardrail:** PASS (quote_time_log 565 files / 3259282 rows / 73028 unique tickers / 26 ET dates 2026-12-03..2026-12-28; results.jsonl 31540 rows / 31540 unique tickers; joined quote+results tickers 31336).

## 1. Data audit and guardrails

Inputs verified read-only (row counts / columns):

| source | rows | key columns |
|---|---:|---|
| kalshi_pregame_snapshots.parquet | 3028906 | snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip ... |
| book_game_snapshots_dec.parquet | 1515041 | sport, snapshot_ts, event_id, commence_time, home_team, away_team ... |
| sharp_event_odds.parquet | 5442994 | sport, kind, snapshot_ts, commence_time, event_id, home_team ... |
| nba_games.parquet | 3904 | sport, gid, date, start_utc, away, home ... |
| nhl_games.parquet | 4547 | sport, gid, date, start_utc, away, home ... |
| nfl_games.parquet | 1127 | game_id, gameday, away_team, home_team, away_score, home_score ... |
| nba_box_player_games.parquet | 6579 | sport, game_id, date, team, pid, player ... |
| nhl_box_player_games.parquet | 17712 | sport, game_id, date, team, pid, player ... |
| nba_injury_snapshots.parquet | 14430 | snap_ts, team, player, pid, status, item_date ... |
| kalshi_combo_legs.parquet | 17881 | ticker, leg_idx, market_ticker, sport, side, series ... |
| results.jsonl | 31540 | fetched_at, result, settled, status, ticker |
| real_kalshi_combos.jsonl | 2229 lines | - |

- Fills parsed from `data/real_kalshi_combos.jsonl` (read-only): 478 fill tickets after extraction; drops `{"nov2829_excluded": 39}`; 24 fills have 2-8 legs.
- Quote log scan: 565 files, 3259282 rows, 73028 unique tickers, 26 ET dates (2026-12-03..2026-12-28), gate pass=True; joined results tickers=31336. F3 gate requires >=15 ET dates and >=23k legs -> **PASS**.
- Guardrails: `translated_main_fair_used=0`; real Kalshi asks only; exact taker fee `frozen_evaluator.taker_fee = ceil(0.07*p*(1-p)*100)/100`; Nov 28-29 excluded; ET slate dates via UTC->America/New_York; no SQLite opened; no maker-ROI claim; no naive independent-product SGP baseline and no nth-root smear of RFQ prices.
- Fixed split: train 2026-12-03..2026-12-12 (n=60, 6 dates); test 2026-12-13..2026-12-26 (n=38, 4 dates); train/test game overlap=0, test tickets sharing a train game=0.

## 2. Quote-matched panel and match rates

| max snapshot age | all fills matched | 2-8 legs matched | n ET dates (all) | date_min | date_max |
|---|---:|---:|---:|---|---|
| <=2 min | 9 | 0 | 5 | 2026-12-03 | 2026-12-26 |
| <=5 min | 20 | 0 | 7 | 2026-12-03 | 2026-12-26 |
| <=10 min | 28 | 0 | 7 | 2026-12-03 | 2026-12-26 |
| <=30 min | 97 | 3 | 10 | 2026-12-03 | 2026-12-26 |
| <=60 min | 98 | 3 | 10 | 2026-12-03 | 2026-12-26 |

- Primary panel = all 98 fills matched to nearest valid pre-fill snapshot within the 2h pre-fill scan window (max age 0-34.4 min), with maximum snapshot age treated continuously as the staleness covariate; staleness-threshold sensitivities <=10 min (n=28, 7 dates) and <=30 min (n=97) are reported below.
- Matched by split: {'train': 60, 'test': 38, 'other': 0}; matched by primary class: {'cross_game': 66, 'cross_sport': 31, 'same_game': 1}; anchor games=60.
- Unmatched fail reasons: `{"missing": 380}`.
- Matched leg outcomes coverage: 2578/3202 matched legs have results.jsonl result (80.5%); conditional leg hit rate 0.842.

### All quote-matched 2-8 leg fills (n=3; 10-min gate n=0)

| ticket | K | fill ET date | p_fill | prod ask | mean leg ask | max age min | y | <=10 / <=30 / <=60 min |
|---|---:|---|---:|---:|---:|---:|---:|---|
| KXMVECROSSCATEGORY-S2026KMZ2JKG2G3275DN4-KIVSNQIMD | 2 | 2026-12-03 | 0.7290 | 0.747000 | 0.8650 | 14.28 | -0.0244 | N / Y / Y |
| KXMVECROSSCATEGORY-S2026CIKNXQW24SW57SAF-HRLV5F5D7 | 7 | 2026-12-09 | 0.4790 | 0.514728 | 0.9100 | 18.74 | -0.0719 | N / Y / Y |
| KXMVECROSSCATEGORY-S2026Q4YEAVWZLCCJNAY2-NDZJIZTZN | 5 | 2026-12-25 | 0.3310 | 0.331094 | 0.8020 | 14.78 | -0.0003 | N / Y / Y |

## 3. Pooled regression (date-clustered robust SEs)

Target `y = log(p_fill / prod(real leg asks))`; positive y = fill price above product of leg asks (haircut/drag). `log_n_legs=log(n_legs)`, `modal_game_share=max legs in one game / K`, `same_game_pair_share=share of leg pairs in the same game`, `p_cross_sport=share of leg pairs in different sports`, `mean_leg_ask=mean real leg ask`, `max_age_min=max snapshot age`. Date-cluster sandwich SEs with t(df=G-1); wild cluster bootstrap = exact Rademacher 2^G enumeration.

### Primary M1 and extended M4 (n=98, 10 ET dates)

| spec | covariate | beta | date-cluster SE | t | p cluster t | p wild bootstrap | bootstrap 95% CI (date) |
|---|---|---:|---:|---:|---:|---:|---|
| M1_primary | log_n_legs | +0.3570 | 0.0760 | +4.70 | 0.0011 | 0.0137 | [0.1414, 0.5062] |
| M1_primary | modal_game_share | +0.8500 | 0.3713 | +2.29 | 0.0478 | 0.0205 | [0.1505, 2.0253] |
| M1_primary | mean_leg_ask | -4.1002 | 0.5195 | -7.89 | 0.0000 | 0.0010 | [-5.3655, -2.4568] |
| M1_primary | max_age_min | -0.0011 | 0.0059 | -0.18 | 0.8581 | 0.8663 | [-0.0159, 0.0077] |
| M4_cross_sport_share | log_n_legs | +0.2580 | 0.0666 | +3.87 | 0.0038 | 0.0215 | [0.1078, 0.3882] |
| M4_cross_sport_share | p_cross_sport | +0.9235 | 0.1951 | +4.73 | 0.0011 | 0.0176 | [0.1649, 1.246] |
| M4_cross_sport_share | mean_leg_ask | -1.9403 | 0.4665 | -4.16 | 0.0024 | 0.0293 | [-3.1678, -1.1556] |
| M4_cross_sport_share | max_age_min | +0.0018 | 0.0039 | +0.45 | 0.6644 | 0.7210 | [-0.0078, 0.0074] |

M1 R2=0.260; M4 R2=0.450. M1 coef signs across 10 LODO fits: log_n_legs positive 10/10, modal_game_share positive 10/10, mean_leg_ask negative 0/10, max_age positive 3/10. M4: p_cross_sport positive 10/10, mean_leg_ask negative 0/10, max_age mixed.

Sensitivity specs (point estimates; full p-values in JSON ledger):

| spec | n | dates | R2 | log_n_legs / n_legs | modal or pair same-game | p_cross_sport | mean_leg_ask | max_age_min |
|---|---:|---:|---:|---|---|---|---|---|
| M1_raw_n_legs | 98 | 10 | 0.267 | +0.015 (p=0.002) | +0.940 (p=0.036) | - | -4.716 (p=0.000) | -0.003 (p=0.682) |
| M2_same_game_pair_share | 98 | 10 | 0.227 | +0.285 (p=0.002) | +0.423 (p=0.421) | - | -3.751 (p=0.000) | +0.000 (p=0.980) |
| M3_full_class_shares | 98 | 10 | 0.475 | +0.341 (p=0.005) | +1.068 (p=0.132) | +0.895 (p=0.003) | -2.312 (p=0.008) | +0.000 (p=0.979) |
| M1_le10min | 28 | 7 | 0.363 | +0.671 (p=0.115) | +1.510 (p=0.278) | - | -5.601 (p=0.050) | -0.018 (p=0.449) |
| M4_le10min | 28 | 7 | 0.473 | +0.465 (p=0.051) | - | +1.042 (p=0.010) | -2.412 (p=0.067) | -0.027 (p=0.189) |
| M1_le30min | 97 | 10 | 0.263 | +0.348 (p=0.001) | +0.808 (p=0.050) | - | -4.111 (p=0.000) | +0.000 (p=0.961) |
| M4_le30min | 97 | 10 | 0.448 | +0.256 (p=0.004) | - | +0.913 (p=0.001) | -1.972 (p=0.002) | +0.002 (p=0.571) |
| M1_train_dec03_12 | 60 | 6 | 0.240 | +0.379 (p=0.023) | +1.421 (p=0.095) | - | -4.482 (p=0.004) | -0.006 (p=0.526) |
| M1_test_dec13_26 | 38 | 4 | 0.628 | +0.302 (p=0.091) | +0.215 (p=0.387) | - | -2.865 (p=0.009) | +0.003 (p=0.248) |
| M4_train_dec03_12 | 60 | 6 | 0.454 | +0.169 (p=0.028) | - | +1.240 (p=0.000) | -1.321 (p=0.046) | +0.003 (p=0.597) |
| M4_test_dec13_26 | 38 | 4 | 0.660 | +0.316 (p=0.054) | - | +0.273 (p=0.025) | -2.510 (p=0.002) | +0.002 (p=0.204) |

- **Staleness:** max_age_min is null in M1 (beta=-0.0011, p=0.8581; wild p=0.8663), M4 (p=0.6644), <=10 min, <=30 min, train and test subsets; mean_age_min gives the same null. Quote staleness does not explain haircut in this sample.
- **Same-game share:** modal_game_share is positive in M1 (p=0.0478 cluster t, wild p=0.0205; LODO sign 10/10) but attenuates in the fixed test window (beta=+0.215, p=0.387) and pairwise same_game_pair_share is weaker (M2 p=0.421); same-player pair share is too sparse (11/98 fills have any same-player pair) for stable inference.
- **Correlation class:** p_cross_sport is strongly positive in M4 (beta=+0.923, p=0.0011 cluster t, wild p=0.0176; R2 0.450) and price/n_legs-matched permutation placebo p=0.0020; 3-sport/cross-sport fills have a much larger fill-price premium over the ask product than cross-game fills.

## 4. LODO and fixed-split validation

LODO = leave-one-ET-date-out (10 folds), predicted y converted to haircut `h_hat = 1 - exp(-y_hat)`; constant baseline = training-date mean. Metrics are pooled OOS over 98 fills.

| model | target | model MAE | constant MAE | model RMSE | constant RMSE | model R2 | constant R2 | model corr | p MAE diff (cluster t) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M1_primary | y | 0.3101 | 0.3677 | 0.4407 | 0.4994 | 0.015 | -0.265 | 0.263 | 0.1163 |
| M1_primary | h | 0.2120 | 0.2460 | 0.2606 | 0.2875 | -0.091 | -0.328 | 0.315 | 0.8521 |
| M4_cross_sport_share | y | 0.2461 | 0.3677 | 0.3795 | 0.4994 | 0.270 | -0.265 | 0.538 | 0.0414 |
| M4_cross_sport_share | h | 0.1678 | 0.2460 | 0.2216 | 0.2875 | 0.211 | -0.328 | 0.559 | 0.5021 |
| Konly_baseline | y | 0.3742 | 0.3677 | 0.5032 | 0.4994 | -0.285 | -0.265 | -0.453 | 0.6645 |
| Konly_baseline | h | 0.2570 | 0.2460 | 0.3007 | 0.2875 | -0.452 | -0.328 | -0.505 | 0.5491 |

Fixed split OOS (train Dec 3-12 n=60 -> test Dec 13-26 n=38, 4 ET dates):

| model | test y MAE | test y RMSE | test y R2 vs test mean | test y corr | train-mean baseline MAE/RMSE | test-mean baseline MAE/RMSE | test h MAE / RMSE |
|---|---:|---:|---:|---:|---|---|---|
| M1_primary | 0.2457 | 0.2771 | -0.425 | 0.664 | 0.2691 / 0.3104 | 0.2077 / 0.2322 | 0.1807 / 0.2054 |
| M4_cross_sport_share | 0.1924 | 0.2574 | -0.229 | 0.514 | 0.2691 / 0.3104 | 0.2077 / 0.2322 | 0.1593 / 0.2108 |
| Konly_baseline | 0.2605 | 0.3019 | -0.691 | 0.263 | 0.2691 / 0.3104 | 0.2077 / 0.2322 | 0.2032 / 0.2416 |

- LODO and fixed-split results are mixed: M4 improves LODO y MAE (0.246 vs 0.368 constant, cluster-t p=0.041 unadjusted) and h R2 is +0.211 vs -0.328 for constant, but the fixed Dec 13-26 test window has only 4 ET dates; M1/M4 test RMSE (0.277/0.257) is worse than the test-mean baseline (0.232), while M4 test MAE (0.192) is slightly better than test-mean MAE (0.208). Expanding-date WF over 9 dates gives negative R2 for both specs. This does not meet a deployable calibration/process win threshold.
- Expanding-date WF (predict each date from prior dates, n=68 over 9 dates): M1 MAE/RMSE/R2 = 0.350/0.413/-0.928; M4 = 0.236/0.311/-0.094.

## 5. Breakeven leg edge by class

Definitions: `c = p_fill + taker_fee(p_fill)` (all-in cost per $1 contract); `y = log(p_fill/prod_ask)`; `h = 1 - prod_ask/p_fill`; `y_req = log(c/prod_ask)`; `r_req = (c/prod_ask)^(1/K) - 1` is the equal-relative uniform per-leg threshold that would make the ask product equal all-in cost, decomposed as `r_fee = (c/p_fill)^(1/K)-1` and `r_markup = (p_fill/prod_ask)^(1/K)-1`. **This is a mechanical sensitivity threshold, not a fair-value/SGP probability, not an nth-root fair-price claim, and never asserts true all-hit probability equals the ask product.** Exact fees are $0.01 on 94 fills and $0.02 on 4 fills (mean 0.0104, 27.6% of mean p_fill 0.0377), so the fee, not the measured markup, dominates r_req.

Overall (n=98): mean p_fill=0.0377, mean prod_ask=0.035626, mean y=0.340, mean y_req=1.310, mean r_req=4.406% (median 3.513%; fee-only 3.177%, markup-only 1.173%).

| cell | n | ET dates | anchor games | mean fill | mean fee | mean prod ask | mean y | mean y_req | r_req mean | fee / markup | y_req date CI95 | p markup (date cluster) | price-matched placebo mean / p | settled n / hits | too short? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|---|
| primary_class=cross_game | 66 | 9 | 44 | 0.0419 | 0.0105 | 0.041787 | 0.190 | 1.236 | 3.875% | 3.198% / 0.638% | [0.805, 1.532] | 0.0220 | 0.675 / 1.000 | 35 / 0 | no |
| primary_class=cross_sport | 31 | 4 | 20 | 0.0268 | 0.0103 | 0.021477 | 0.660 | 1.494 | 5.635% | 3.225% / 2.315% | [0.279, 1.370] | 0.1732 | 0.196 / 0.002 | 30 / 0 | no |
| primary_class=same_game | 1 | 1 | 1 | 0.0960 | 0.0100 | 0.067612 | 0.351 | 0.450 | 1.331% | 0.292% / 1.036% | [n/a, n/a] | n/a | 0.331 / 0.359 | 1 / 0 | YES |
| has_same_game=False | 3 | 3 | 3 | 0.5130 | 0.0200 | 0.530941 | -0.032 | 0.010 | 0.289% | 1.043% / -0.747% | [-0.031, 0.058] | 0.2657 | 0.266 / 0.994 | 3 / 0 | YES |
| has_same_game=True | 95 | 8 | 57 | 0.0227 | 0.0101 | 0.019984 | 0.352 | 1.351 | 4.536% | 3.244% / 1.233% | [1.174, 1.623] | 0.0156 | 0.491 / 1.000 | 63 / 0 | no |
| has_cross_sport=False | 27 | 8 | 22 | 0.0806 | 0.0111 | 0.081984 | 0.094 | 1.130 | 3.008% | 2.861% / 0.135% | [0.441, 1.421] | 0.7012 | 0.365 / 1.000 | 15 / 0 | no |
| has_cross_sport=True | 71 | 8 | 43 | 0.0214 | 0.0101 | 0.017997 | 0.434 | 1.378 | 4.938% | 3.297% / 1.567% | [0.813, 1.606] | 0.0162 | 0.102 / 0.002 | 51 / 0 | no |
| n_legs=2-8 | 3 | 3 | 3 | 0.5130 | 0.0200 | 0.530941 | -0.032 | 0.010 | 0.289% | 1.043% / -0.747% | [-0.031, 0.058] | 0.2657 | 0.270 / 0.992 | 3 / 0 | YES |
| n_legs=9-12 | 2 | 2 | 2 | 0.2320 | 0.0150 | 0.230396 | 0.151 | 0.293 | 2.526% | 1.236% / 1.263% | [0.030, 0.557] | n/a | 0.297 / 0.846 | 1 / 0 | YES |
| n_legs=13-17 | 9 | 5 | 8 | 0.0289 | 0.0100 | 0.027447 | 0.343 | 1.145 | 7.415% | 5.080% / 2.174% | [0.198, 1.392] | 0.1999 | 0.324 / 0.423 | 8 / 0 | YES |
| n_legs=18-28 | 29 | 6 | 20 | 0.0224 | 0.0100 | 0.021286 | 0.289 | 1.161 | 5.322% | 3.916% / 1.330% | [0.635, 2.123] | 0.0937 | 0.509 / 0.990 | 18 / 0 | no |
| n_legs=29+ | 55 | 7 | 37 | 0.0142 | 0.0100 | 0.010425 | 0.394 | 1.523 | 3.723% | 2.663% / 1.027% | [1.260, 1.774] | 0.0555 | 0.248 / 0.002 | 36 / 0 | no |
| mean_ask_q=(0.662, 0.797] | 25 | 5 | 17 | 0.0077 | 0.0100 | 0.005164 | 0.522 | 1.712 | 8.504% | 5.813% / 2.533% | [1.074, 2.079] | 0.0329 | 0.368 / 0.114 | 23 / 0 | no |
| mean_ask_q=(0.797, 0.864] | 24 | 7 | 17 | 0.0224 | 0.0104 | 0.021154 | 0.451 | 1.694 | 5.055% | 3.683% / 1.317% | [0.706, 2.124] | 0.0520 | 0.314 / 0.060 | 14 / 0 | no |
| mean_ask_q=(0.864, 0.894] | 24 | 6 | 20 | 0.0557 | 0.0104 | 0.053874 | 0.141 | 0.843 | 2.119% | 1.763% / 0.352% | [0.534, 1.455] | 0.3815 | 0.426 / 0.998 | 13 / 0 | no |
| mean_ask_q=(0.894, 0.939] | 25 | 7 | 20 | 0.0652 | 0.0108 | 0.062461 | 0.243 | 0.985 | 1.881% | 1.412% / 0.462% | [0.376, 1.139] | 0.2979 | 0.284 / 0.677 | 16 / 0 | no |
| staleness=<=5 | 20 | 7 | 19 | 0.0249 | 0.0100 | 0.020762 | 0.371 | 1.232 | 4.300% | 2.903% / 1.345% | [0.794, 1.735] | 0.0219 | 0.297 / 0.178 | 16 / 0 | no |
| staleness=5-10 | 8 | 5 | 7 | 0.0067 | 0.0100 | 0.005873 | 0.314 | 1.421 | 5.430% | 4.071% / 1.270% | [0.923, 2.232] | 0.1217 | 0.335 / 0.505 | 7 / 0 | YES |
| staleness=10-20 | 46 | 9 | 30 | 0.0626 | 0.0109 | 0.061325 | 0.311 | 1.247 | 4.037% | 3.018% / 0.969% | [0.583, 1.578] | 0.0491 | 0.377 / 0.836 | 25 / 0 | no |
| staleness=>20 | 24 | 7 | 22 | 0.0110 | 0.0100 | 0.008673 | 0.379 | 1.458 | 4.860% | 3.412% / 1.386% | [0.800, 1.554] | 0.0865 | 0.330 / 0.256 | 18 / 0 | no |

- Every cell has a price/leg-count-matched donor placebo; cross_sport=True, primary_class=cross_sport, n_legs=29+ and has_cross_sport=True show cell markup above their price-matched donors (p=0.002), but all have 0 realized hits in settled subset and no cell has an executable positive fee-adjusted ROI. Realized matched outcomes: 66/98 settled, 0 hits, fee-adjusted ROI -100.0%; raw kalshi_combo_legs context 9/451 settled combos hit (451).
- **Small-K cell (2-8 legs):** n=3 across 3 dates, mean y=-0.032, mean r_req=0.289%; p=0.266, placebo p=0.992; flagged TOO SHORT. This is the strongest counterargument confirmed by data: the 2-8 frontier is not measured by this panel.

## 6. New candidate features (local box/game/injury tables) and WF OOS

Strictly prior-game features, ET game dates, built from local `nba_games/nhl_games/nfl_games`, `nba/nhl_box_player_games`, `nba_injury_snapshots`. Expanding-by-ET-date WF OOS starts after the first date (9 prediction dates; feature-available subset), compared to the same base model on identical rows; delta = base error minus feature error (positive = feature improves). Fixed-split delta is feature minus base error (negative = feature improves).

| candidate | coverage (n) | source | corr(y / M1 resid) | M1 base WF n | dMSE (CI95) | p dMSE | dMAE | p dMAE | fixed dMSE / dMAE | passes all gates |
|---|---:|---|---:|---:|---|---:|---:|---:|---|---|
| f_b2b_share | 92 (93.9%) | share of schedule-matched legs whose game has either team on a back-to-back (games tables; team rest days<=1) | 0.25 / 0.24 | 63 | -0.3528 [-1.7305, 0.0192] | 0.350 | -0.1145 | 0.371 | -0.0120 / -0.0218 | No |
| f_rest_days_mean | 92 (93.9%) | mean days of rest for schedule-matched leg teams (games tables) | -0.47 / -0.38 | 63 | -0.0496 [-0.3297, 0.0328] | 0.288 | +0.0063 | 0.468 | -0.0264 / -0.0458 | No |
| f_prop_min_trend3 | 92 (93.9%) | mean player prior-3-game minutes minus trailing-10-game minutes over box-matched prop legs (nba/nhl_box_player_games, strictly prior games) | 0.24 / 0.25 | 63 | +0.0064 [-0.0573, 0.1046] | 0.696 | -0.0031 | 0.662 | +0.0375 / +0.0496 | No |
| f_prop_min_std5 | 92 (93.9%) | mean prior-5-game minutes std over box-matched prop legs (nba/nhl_box_player_games) | -0.29 / -0.22 | 63 | -0.0073 [-0.0785, 0.0210] | 0.589 | +0.0143 | 0.798 | -0.0118 / -0.0240 | No |
| f_prop_starter_rate5 | 74 (75.5%) | mean prior-5-game NBA starter rate over box-matched NBA prop legs (nba_box_player_games) | -0.08 / 0.07 | 51 | -0.0602 [-0.1477, 0.0279] | 0.369 | -0.0638 | 0.434 | +0.3212 / +0.2239 | No |
| f_inj_any_share | 74 (75.5%) | share of NBA prop legs whose player appears in latest nba_injury_snapshots <= fill_ts (any status) | 0.11 / 0.22 | 51 | +0.0069 [-0.0403, 0.1397] | 0.393 | -0.0333 | 0.935 | +0.0895 / +0.1023 | No |
| f_inj_out_share | 74 (75.5%) | share of NBA prop legs whose player is Out/Suspension in latest nba_injury_snapshots <= fill_ts | 0.12 / 0.30 | 51 | +0.0323 [-0.1773, 0.2774] | 0.788 | -0.0066 | 0.988 | +0.2588 / +0.1675 | No |

- No candidate feature improves WF OOS MSE and MAE with date-cluster CI excluding zero and passes BH/Holm; expanding-WF and fixed-split signs conflict for most candidates (e.g., f_prop_min_trend3 expands slightly better but fixed-test MSE worsens by 0.038; f_b2b_share fixed-test improves but expanding-WF does not). All 14 feature WF cells are in the global multiplicity ledger; 0 pass.

## 7. Multiplicity, verdict and confidence

- Global test ledger: **159 tests** (regression cluster-t/wild, feature WF, breakeven cells + placebos, LODO validation, regression permutation placebo). Global **BH q<=0.05: 24**; **Holm q<=0.05: 5**. Families: `{"regression_wild_cluster_bootstrap": {"n": 32, "bh_sig": 1, "holm_sig": 0}, "regression_coefficients": {"n": 54, "bh_sig": 19, "holm_sig": 5}, "regression_permutation_placebo": {"n": 1, "bh_sig": 1, "holm_sig": 0}, "lodo_validation": {"n": 6, "bh_sig": 0, "holm_sig": 0}, "breakeven_cell_markup": {"n": 18, "bh_sig": 0, "holm_sig": 0}, "breakeven_cell_placebo": {"n": 20, "bh_sig": 3, "holm_sig": 0}, "feature_wf": {"n": 28, "bh_sig": 0, "holm_sig": 0}}`.
- Top p-values (global q shown; full ledger in JSON):
  - regression_coefficients / M4_train_dec03_12:p_cross_sport [beta_two_sided]: p=0.00000, q_BH=0.0003, q_Holm=0.0003 (fixed split train)
  - regression_coefficients / M1_primary:mean_leg_ask [beta_two_sided]: p=0.00002, q_BH=0.0013, q_Holm=0.0039 (primary: log_n_legs, modal_game_share, mean_leg_ask, max_age_min)
  - regression_coefficients / M1_le30min:mean_leg_ask [beta_two_sided]: p=0.00003, q_BH=0.0013, q_Holm=0.0046 (sensitivity staleness <=30 min)
  - regression_coefficients / M2_same_game_pair_share:mean_leg_ask [beta_two_sided]: p=0.00004, q_BH=0.0013, q_Holm=0.0061 (sensitivity: pairwise same-game share)
  - regression_coefficients / M1_raw_n_legs:mean_leg_ask [beta_two_sided]: p=0.00004, q_BH=0.0013, q_Holm=0.0065 (sensitivity: raw n_legs)
  - regression_coefficients / M1_le30min:log_n_legs [beta_two_sided]: p=0.00083, q_BH=0.0185, q_Holm=0.1280 (sensitivity staleness <=30 min)
  - regression_wild_cluster_bootstrap / M1_primary:mean_leg_ask [beta_two_sided]: p=0.00098, q_BH=0.0185, q_Holm=0.1493 (restricted wild cluster bootstrap, Rademacher)
  - regression_coefficients / M4_cross_sport_share:p_cross_sport [beta_two_sided]: p=0.00107, q_BH=0.0185, q_Holm=0.1625 (extended correlation-class: log_n_legs, p_cross_sport, mean_leg_ask, max_age_min)
  - regression_coefficients / M1_primary:log_n_legs [beta_two_sided]: p=0.00112, q_BH=0.0185, q_Holm=0.1692 (primary: log_n_legs, modal_game_share, mean_leg_ask, max_age_min)
  - regression_coefficients / M4_le30min:p_cross_sport [beta_two_sided]: p=0.00116, q_BH=0.0185, q_Holm=0.1746 (sensitivity staleness <=30 min)

- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; confidence high against EDGE/deploy, moderate for driver signs, low for same-game magnitude and staleness).
  1. Fixed test window has only 4 ET dates and 38 matched fills, below the EDGE gate (n>=50 bets over >=15 ET dates); no strategy/ROI rule tested.
  2. Only 3 quote-matched 2-8 leg fills (K=2,5,7), all with 14-18 min stale snapshots; none at <=10 min, so the small-leg regime remains TOO SHORT.
  3. Pooled M1 coefficients are date-cluster significant for log_n_legs (+), mean_leg_ask (-) and marginal for modal_game_share (+); staleness max_age_min is null (p=0.86 cluster t, wild p=0.87).
  4. M4 adds p_cross_sport (+) and improves R2 to 0.45 and LODO y R2 to 0.27, but fixed-test RMSE does not beat the test mean baseline, and all 66 settled matched fills lost (0 hits, -100% realized ROI).
  5. Pooled sample is Blaine-selected RFQ fills mostly of 15-70 legs; coefficient magnitudes are selected-sample associations, not causal pricing rules.
- No cell passes the EDGE gate: n<50 bets / test 4 ET dates (<15), settled matched fills 0/66 hits (-100% fee-adjusted ROI), no positive OOS ROI CI, no Brier/log-loss beat of B1_market_close or Kalshi mid (not a classification model), and BH/Holm do not support any actionable cell. Calibration/process win is not claimed because fixed-split RMSE fails to beat the test-mean baseline and 2-8 leg coverage is TOO SHORT.

## 8. Artifacts and hygiene

- Script/JSON/MD: `fbq853_corr_rfq_haircut_regression_correlation_class.py`, `.json`, `.md`. No `_preds.csv` kept (verdict not EDGE/DEPLOYABLE_FIX).
- No existing git-tracked report overwritten; no git commit/push; no raw prediction/parquet dumps left behind; read-only inputs only; no SQLite opened; no secrets/credentials read/printed; no recorders/live processes/trading APIs touched.
- Runtime 333.0s; memory lightweight (quote scan 565 parquet files, small panel, 2k bootstrap draws).
