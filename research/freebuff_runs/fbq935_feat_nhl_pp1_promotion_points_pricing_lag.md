# FBQ-935: Creative variable (t2735u-a/e) -- NHL power-play unit promotion (PP TOI share jump) and player points pricing lag

Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git commits/pushes. All new files are inside `research/freebuff_runs/`.

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate).

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** PP deployment is public and priced within one game. The data agree: in the strict 3-season walk-forward on real-vig consensus main lines (n=5142 OOS legs, 284 games, 202 ET dates), skaters with a promotion active in the last 5 games hit their points overs **below** the market close: residual hit-minus-close -3.26pp (game CI [-6.49%, -0.18%], p=0.979; date p=0.987). The fixed-side promotion-over ROI at real-vig best asks is **-9.80%** post-fee (n=459, 100 ET dates, 172 games; game CI [-18.86%, -0.11%], date CI [-17.89%, -1.71%]) and the model M1_primary adds only +0.00009 Brier over close (CI includes 0, p=0.433/0.423).
2. **Hypothesis result:** promotion-active overs are already over-priced, not under-priced. In the pooled OOS event study, the promotion over residual is negative at every window (5-game -3.26pp, 3-game -3.60pp, threshold +0.05 -2.04pp, threshold +0.15 -2.81pp), and the by-age residuals are negative at ages 0-4 (age 1 worst -6.13pp). No promotion cell has a positive ROI proof.
3. **Feature discovery:** all five new candidates over M2 fail to improve OOS proper scores (pooled Brier improvement vs M2: C1 +0.000009, C2 +0.000052, C3 -0.000001, C4 -0.000720, C5 +0.000015; all p>=0.31); C4 (PP unit share) and M2 controls significantly worsen Brier/log-loss. No test survives global BH/Holm (0/191 at q<=0.05; min BH q=0.191, min Holm p=0.572).
4. **Dec-2026 Kalshi fixed split:** full multi-date `quote_time_log` KXNHLPTS covers 19 ET dates, 6623 tickers, 197850 quote rows; box-graded main-line panel has 2444 rows / 128 games / 17 ET dates (train 2026-12-03..12-10, 1156 rows; test 2026-12-11..12-26, 1288 rows, 9 ET dates < 15 gate). Only 25 test legs are promotion-active; test promotion residual is +5.14pp (game p=0.294; 25 rows) and model-selected ROI is -14.99% (CI includes 0). No model beats Kalshi mid on Brier/log-loss (M1_primary -0.00096 Brier, p=0.93/0.96); a zero-refit historical feature model has tiny positive point estimates vs mid (+0.00021, p=0.41/0.43) but is not significant and is not a pre-registered primary model. B1 close subset (6 ET dates, 867 rows) also gives no significant dual-baseline beat.
5. **Why it missed and next branches:** the market already reprices PP promotion immediately (if anything over-reprices it); the event sample is small and noisy. Next branches: (i) forward-test the opposite direction (fade promotion overs) on >=15 settled ET dates with real asks and a pre-registered single cell; (ii) test promotion spillover to PP linemates / PP-unit partners with full multi-season shift/PBP data (nhl_plays/nhl_shifts have only 21 games locally).

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `nhl_box_player_games.parquet` | 17712 rows, 492 games, dates 2026-10-16..2026-12-26; columns = sport, game_id, date, team, pid, player, jersey, position, minutes, goals, ast, pts, sog, team_score, opp_score. **PP TOI columns present: False** (no PP TOI/share columns; `box_pp_cols` = []). |
| `ext007_work/nhl_outcomes.parquet` | 163241 skater-game rows, 4535 games, dates 2023-10-10..2026-12-22, seasons {'2023-24': 47221, '2024-25': 47225, '2025-26': 47231, '2026-27': 21564}; `cur_pp_toi` non-null 98.71%. Overlap with batch19 box: 17316 rows, points agreement 1.0000, TOI corr 1.0000000, TOI MAE 0.00019. Batch19 box rows not covered by outcomes: 396 (2026-12-26). **PP share derived from verified existing derived `cur_pp_toi`** (`cur_pp_toi/cur_toi`, clip 0..1); no INCONCLUSIVE flag on PP data. |
| `nhl_games.parquet` | 4547 games, dates 2023-10-10..2026-12-26; 493 rows have `start_utc`, and ET conversion matches `date` on 100.0% of those rows (box dates are ET game dates; no raw UTC slicing). Missing game IDs in batch19 box within box date range: ['2026020449']. |
| `fs_nhl_contracts_features.parquet` (points, modal) | 6870 modal rows of 7572 points rows; 389 games, 305 dates, 2023-10-10..2026-10-20; seasons {'2023-24': 1657, '2024-25': 1498, '2025-26': 1537, '2026-27': 2178} (games {'2023-24': 105, '2024-25': 96, '2025-26': 92, '2026-27': 96}, dates {'2023-24': 103, '2024-25': 96, '2025-26': 92, '2026-27': 14}); Nov 28-29 rows=0. |
| `data/odds_hist.db?mode=ro` player_points | 23032 raw / 23032 valid / 23032 latest-per-book rows; 7892 consensus rows, 10 books, 7107 with nbooks>=2, 2205 spread<=0.05. Matched 98.36% of modal points rows; market_p corr vs parent=0.99998, MAE=0.00006. |
| `kalshi_pregame_snapshots` / `quote_time_log` KXNHLPTS | Full multi-date quote_time_log: 197850 rows, 386 snapshots, 6623 tickers, 19 ET dates (2026-12-03..2026-12-28); latest pregame valid snapshot per ticker+side = 13241 rows / 6623 tickers. Main line per player-game (closest-to-even pregame mid): 2815 tickers, lines {'0.5': 2684, '1.5': 131}. |
| `research/forward_tracker/results.jsonl` + box | KXNHLPTS results: 2611 tickers (475 yes / 2104 no / 32 void-or-other) over 16 ticker dates. All-sport Dec-2026 F3: 34399 tickers over 24 dates (>=15 dates / 23k+ legs gate pass). Box-graded KXNHLPTS main-line panel: 2444 rows / 128 games / 17 ET dates; box match 86.89% of main tickers (unmatched 369: 309 on 12-27/28 without box, 21 in missing box game 2026020449 NJD@OTT 12-03, remainder DNP/not in box -> DNP excluded). Outcome agreement box vs results = 1.0 (n=424). |
| `sharp_event_odds.parquet` (Dec aux B1 close) | NHL `player_points` close: 1638 player-date-line consensus keys over 9 ET dates (2026-12-15, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-19, 2026-12-20, 2026-12-21, 2026-12-22, 2026-12-26); F3 rows with B1 close=867. |

**Guardrails:** `translated_main_fair` used = 0. No synthetic zero-vig asks; only real-vig consensus/book asks from `odds_hist.db` (read-only `mode=ro`) and real Kalshi KXNHLPTS asks/mid. Exact taker fee `ceil(7*p*(1-p)*100)/100` per $1 contract. Spread <= 0.05, nbooks>=2 for historical ROI cells; DNP excluded. All Kalshi timestamps converted to America/New_York ET slate date before joining; no raw UTC slicing. Strict chronological season walk-forward, zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.

## 2. Features, folds and models

**PP promotion definition (pre-registered):** PP time share = `cur_pp_toi / cur_toi` (strictly prior). Promotion event at a game when `pp_share_jump = mean(pp_share last 2 games) - mean(pp_share prior 10 games before those)` >= 0.1 and `last2_pp_share` >= 0.1. `promo5` is active for the event game and next 4 player-games (age 0-4); `promo3` is age 0-2. Features are attached by strict-date `merge_asof` (only games strictly before the target date).

| Feature | Definition |
|---|---|
| `C1_pp_jump_1g` | pp_share(last game) - mean pp_share(prior 10 before last game) |
| `C2_promo_x_finish` | promo5 x prior-10 points per 60 |
| `C3_shot_diet_jump` | last-2 SOG/60 - prior-10 SOG/60 |
| `C4_pp_unit_share_last2` | last-2 player PP TOI / team last-2 skater PP TOI |
| `C5_opp_ga10` | opponent prior-10 goals against |
| `pp_share` | cur_pp_toi / cur_toi (clip 0..1), strictly prior via shift/merge_asof |

**Historical walk-forward folds:**

| Fold | Train seasons | Test season | n_train | n_test | test games | test ET dates | gid overlap | promo5 test rows |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 1615 | 1484 | 96 | 96 | 0 | 297 |
| F2 | 2023-24, 2024-25 | 2025-26 | 3099 | 1518 | 92 | 92 | 0 | 364 |
| F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 4617 | 2140 | 96 | 14 | 0 | 550 |

Models are offset logits with `logit(B1 market close)` offset; M0 is intercept-only recalibration; M1_primary adds `promo5`; M1b adds continuous `pp_jump`; M1c adds `promo3`; M2 adds controls (prior-10 points/60, prior-10 TOI, position D, team B2B, team games in prior 4 days, home). Feature discovery adds each C1-C5 over M2.

## 3. Historical walk-forward proper scores and event study

| Model (pooled OOS) | n | games | ET dates | Brier model | Brier B1 | dBrier improv | CI game | CI date | p game/date | dLL improv | p game/date |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|
| M0 | 5142 | 284 | 202 | 0.23371 | 0.23391 | +0.000199 | [-0.000584, +0.000938] | [-0.000582, +0.001007] | 0.305 / 0.332 | +0.000507 | 0.284 / 0.262 |
| M1_primary | 5142 | 284 | 202 | 0.23382 | 0.23391 | +0.000092 | [-0.000865, +0.001033] | [-0.000675, +0.000962] | 0.433 / 0.423 | +0.000260 | 0.410 / 0.388 |
| M1b_jump | 5142 | 284 | 202 | 0.23372 | 0.23391 | +0.000187 | [-0.000720, +0.000984] | [-0.000565, +0.000991] | 0.321 / 0.352 | +0.000485 | 0.300 / 0.286 |
| M1c_3g | 5142 | 284 | 202 | 0.23383 | 0.23391 | +0.000086 | [-0.000865, +0.001087] | [-0.000734, +0.000882] | 0.416 / 0.420 | +0.000257 | 0.367 / 0.367 |
| M2 | 5142 | 284 | 202 | 0.23586 | 0.23391 | -0.001947 | [-0.003615, -0.000254] | [-0.003586, -0.000476] | 0.988 / 0.994 | -0.004157 | 0.991 / 0.992 |

**Feature discovery over M2 (pooled OOS):**

| Feature | n | dBrier vs M2 | CI game | CI date | p game/date | dLL vs M2 | p game/date |
|---|---:|---:|---|---|---|---:|---|
| C1_pp_jump_1g | 5142 | +0.000009 | [-0.000128, +0.000149] | [-0.000116, +0.000128] | 0.471 / 0.436 | +0.000022 | 0.449 / 0.434 |
| C2_promo_x_finish | 5142 | +0.000052 | [-0.000150, +0.000280] | [-0.000156, +0.000269] | 0.319 / 0.312 | +0.000113 | 0.316 / 0.332 |
| C3_shot_diet_jump | 5142 | -0.000001 | [-0.000061, +0.000058] | [-0.000057, +0.000056] | 0.525 / 0.534 | -0.000002 | 0.505 / 0.540 |
| C4_pp_unit_share_last2 | 5142 | -0.000720 | [-0.001480, +0.000064] | [-0.001548, +0.000033] | 0.967 / 0.967 | -0.001604 | 0.986 / 0.977 |
| C5_opp_ga10 | 5142 | +0.000015 | [-0.000356, +0.000396] | [-0.000289, +0.000365] | 0.472 / 0.454 | +0.000010 | 0.500 / 0.469 |

**Event-study residual (pooled OOS, hit rate minus B1 market close for points overs):**

| Cell | n | games | ET dates | hit | mean market_p | over residual | CI game | CI date | p game/date |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| promo5_over | 1211 | 249 | 169 | 0.452 | 0.484 | -0.0326 | [-0.0649, -0.0018] | [-0.0641, -0.0057] | 0.979 / 0.987 |
| promo3_over | 748 | 210 | 137 | 0.447 | 0.482 | -0.0360 | [-0.0752, +0.0017] | [-0.0740, -0.0023] | 0.967 / 0.982 |
| promo5_thr05_over | 2704 | 283 | 201 | 0.462 | 0.482 | -0.0204 | [-0.0432, +0.0017] | [-0.0429, -0.0016] | 0.965 / 0.984 |
| promo5_thr15_over | 370 | 157 | 100 | 0.459 | 0.488 | -0.0281 | [-0.0850, +0.0224] | [-0.0919, +0.0248] | 0.844 / 0.856 |
| promo_age0_over | 275 | 116 | 77 | 0.469 | 0.484 | -0.0153 | [-0.0829, +0.0482] | [-0.0786, +0.0363] | 0.679 / 0.727 |
| promo_age1_over | 258 | 105 | 72 | 0.422 | 0.484 | -0.0613 | [-0.1297, +0.0159] | [-0.1217, +0.0100] | 0.938 / 0.950 |
| promo_age2_over | 215 | 99 | 64 | 0.447 | 0.479 | -0.0320 | [-0.0957, +0.0263] | [-0.0999, +0.0258] | 0.861 / 0.862 |
| promo_age3_over | 265 | 118 | 80 | 0.453 | 0.492 | -0.0388 | [-0.1100, +0.0385] | [-0.0961, +0.0241] | 0.854 / 0.910 |
| promo_age4_over | 198 | 103 | 63 | 0.470 | 0.481 | -0.0114 | [-0.0792, +0.0613] | [-0.0903, +0.0565] | 0.599 / 0.621 |
| nonpromo5_over | 3931 | 284 | 202 | 0.425 | 0.443 | -0.0183 | [-0.0374, -0.0001] | [-0.0395, +0.0008] | 0.976 / 0.969 |

**Calibration of M1_primary (pooled OOS):**

| Predicted band | n | mean p_model | mean market_p | hit rate |
|---|---:|---:|---:|---:|
| <0.35 | 1309 | 0.299 | 0.321 | 0.280 |
| 0.35-0.45 | 1787 | 0.397 | 0.423 | 0.427 |
| 0.45-0.55 | 1259 | 0.500 | 0.529 | 0.496 |
| 0.55-0.65 | 769 | 0.592 | 0.616 | 0.588 |
| >=0.65 | 18 | 0.655 | 0.669 | 0.556 |

## 4. Historical ROI at real-vig best asks (spread <= 0.05, nbooks>=2, exact taker fee)

ROI pool: 1721 OOS legs, 262 games, 180 ET dates; mean best ask over=0.487, under=0.550, mean cross-spread=0.0367; translated_main_fair rows used=0.

**Fixed-side promotion cells (pre-registered direction over; CI game/date clustered; placebo = same-side ask +/-0.02, 500 permutations; BH/Holm global ledger):**

| Cell | Side | n | dates | games | mean ask | hit | ROI post-fee | CI game | CI date | p game/date | placebo mean | p_perm | BH q / Holm |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---:|---|---|
| promo5_over | over | 459 | 100 | 172 | 0.511 | 0.479 | -9.80% | [-18.86%, -0.11%] | [-17.89%, -1.71%] | 0.978 / 0.987 | -9.96% | 0.485 | 1.000 / 1.000 |
| promo3_over | over | 285 | 80 | 135 | 0.514 | 0.488 | -8.60% | [-18.86%, +2.16%] | [-18.34%, +0.87%] | 0.943 / 0.963 | -8.42% | 0.521 | 1.000 / 1.000 |
| promo5_under | under | 459 | 100 | 172 | 0.526 | 0.521 | -4.57% | [-13.29%, +4.37%] | [-12.33%, +3.83%] | 0.837 / 0.877 | -4.00% | 0.571 | 1.000 / 1.000 |
| promo5_thr05_over | over | 1000 | 152 | 232 | 0.506 | 0.489 | -7.07% | [-12.91%, -0.53%] | [-13.31%, -1.74%] | 0.983 / 0.995 | -7.12% | 0.479 | 1.000 / 1.000 |
| promo5_thr15_over | over | 148 | 45 | 89 | 0.521 | 0.514 | -5.06% | [-18.55%, +8.32%] | [-17.79%, +9.72%] | 0.748 / 0.753 | -4.98% | 0.509 | 1.000 / 1.000 |
| nonpromo5_over | over | 1262 | 170 | 251 | 0.478 | 0.448 | -9.92% | [-15.61%, -3.80%] | [-15.60%, -3.75%] | 0.999 / 1.000 | -9.77% | 0.509 | 1.000 / 1.000 |

**Model-selected ROI cells (best side by fee-adjusted edge; pooled OOS):**

| Model | Cell | n | dates | games | mean ask | hit | mean edge | ROI post-fee | CI game | CI date | p game/date | placebo p_perm | BH q / Holm |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|
| M1_primary | all_edge0 | 467 | 84 | 155 | 0.505 | 0.503 | +0.016 | -4.20% | [-13.70%, +4.67%] | [-11.71%, +4.88%] | 0.815 / 0.847 | 0.297 | 1.000 / 1.000 |
| M1_primary | all_edge02 | 152 | 37 | 83 | 0.478 | 0.447 | +0.029 | -10.16% | [-27.65%, +7.81%] | [-25.55%, +11.80%] | 0.864 / 0.834 | 0.707 | 1.000 / 1.000 |
| M1_primary | promo_all_edge0 | 369 | 73 | 143 | 0.515 | 0.509 | +0.019 | -4.76% | [-14.22%, +4.41%] | [-12.54%, +4.17%] | 0.819 / 0.857 | 0.423 | 1.000 / 1.000 |
| M1_primary | promo_all_edge02 | 148 | 37 | 83 | 0.479 | 0.446 | +0.029 | -10.55% | [-27.51%, +6.73%] | [-27.66%, +12.79%] | 0.870 / 0.827 | 0.565 | 1.000 / 1.000 |
| M1b_jump | all_edge0 | 296 | 62 | 132 | 0.479 | 0.446 | +0.008 | -10.67% | [-22.11%, +1.44%] | [-21.66%, +2.02%] | 0.954 / 0.951 | 0.709 | 1.000 / 1.000 |
| M1b_jump | all_edge02 | 14 | 6 | 11 | 0.461 | 0.429 | +0.025 | -10.87% | [-52.40%, +41.07%] | [-34.84%, +39.36%] | 0.653 / 0.692 | 0.445 | 1.000 / 1.000 |
| M1b_jump | promo_all_edge0 | 112 | 33 | 71 | 0.478 | 0.393 | +0.008 | -21.17% | [-41.12%, +0.93%] | [-41.36%, +3.73%] | 0.968 / 0.952 | 0.934 | 1.000 / 1.000 |
| M1b_jump | promo_all_edge02 | 3 | 3 | 3 | 0.496 | 0.667 | +0.021 | +29.23% | [-100.00%, +89.61%] | [-100.00%, +89.61%] | 0.255 / 0.271 | n/a | 1.000 / 1.000 |
| M2 | all_edge0 | 678 | 129 | 205 | 0.479 | 0.448 | +0.029 | -10.21% | [-18.10%, -1.30%] | [-18.13%, -2.16%] | 0.984 / 0.994 | 0.745 | 1.000 / 1.000 |
| M2 | all_edge02 | 349 | 97 | 144 | 0.479 | 0.458 | +0.047 | -8.16% | [-21.26%, +4.84%] | [-19.22%, +3.32%] | 0.893 / 0.905 | 0.581 | 1.000 / 1.000 |
| M2 | promo_all_edge0 | 276 | 66 | 129 | 0.498 | 0.475 | +0.031 | -8.37% | [-20.57%, +3.89%] | [-21.11%, +5.47%] | 0.898 / 0.884 | 0.595 | 1.000 / 1.000 |
| M2 | promo_all_edge02 | 164 | 54 | 93 | 0.486 | 0.445 | +0.046 | -12.06% | [-28.34%, +4.76%] | [-26.15%, +5.61%] | 0.924 / 0.925 | 0.697 | 1.000 / 1.000 |

## 5. Dec-2026 Kalshi fixed split (KXNHLPTS)

- **Coverage/split:** quote_time_log KXNHLPTS 19 ET dates / 6623 tickers / 197850 rows (full multi-date panel pass); box-graded main-line panel 2444 rows / 128 games / 17 ET dates. Train 2026-12-03..2026-12-10: 1156 rows, 61 games, 8 dates, promo5=38. Test 2026-12-11..2026-12-26: 1288 rows, 67 games, 9 ET dates (FAIL <15 gate), promo5=25; game overlap=0; Nov 28-29 rows=0.
- **DNP/outcome handling:** only box-matched played player-games are scored; unmatched 369 main tickers excluded (late dates without box 309, missing box game 2026020449 21, remainder not in box/DNP). Box vs results outcome agreement 1.0 (n=424).
- **Dual baseline:** primary Kalshi mid (`yes_mid`), plus real-vig B1 close from `sharp_event_odds` on the matched subset (867 rows, 9 ET dates overall; test subset n=867 / 6 ET dates).

| F3 model (test) | n | ET dates | Brier model | Brier Kalshi mid | dBrier vs mid | CI game/date | p game/date | dLL vs mid | p game/date | B1 subset n / dates | dBrier vs B1 | dBrier p game/date | dLL vs B1 |
|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---:|---|---:|
| M0 | 1288 | 9 | 0.23236 | 0.23236 | +0.000000 | [+0.000000, +0.000000] / [+0.000000, +0.000000] | 1.000 / 1.000 | +0.000000 | 1.000 / 1.000 | 867 / 6 | 0.00080 | 0.046 / 0.073 | 0.00179 |
| M1_primary | 1288 | 9 | 0.23332 | 0.23236 | -0.000963 | [-0.002210, +0.000353] / [-0.001937, +0.000175] | 0.934 / 0.964 | -0.001986 | 0.934 / 0.947 | 867 / 6 | 0.00077 | 0.155 / 0.145 | 0.00163 |
| M1b_jump | 1288 | 9 | 0.23332 | 0.23236 | -0.000966 | [-0.004321, +0.002524] / [-0.003658, +0.003045] | 0.719 / 0.662 | -0.001991 | 0.741 / 0.658 | 867 / 6 | 0.00012 | 0.522 / 0.490 | 0.00029 |
| M1c_3g | 1288 | 9 | 0.23321 | 0.23236 | -0.000852 | [-0.001936, +0.000322] / [-0.001501, +0.000089] | 0.926 / 0.961 | -0.001750 | 0.932 / 0.964 | 867 / 6 | 0.00035 | 0.304 / 0.361 | 0.00079 |
| M2 | 1288 | 9 | 0.23523 | 0.23236 | -0.002878 | [-0.006358, +0.000242] / [-0.006122, +0.001080] | 0.968 / 0.912 | -0.005991 | 0.961 / 0.912 | 867 / 6 | -0.00131 | 0.753 / 0.662 | -0.00256 |
| hist_M1_primary | 1288 | 9 | 0.23231 | 0.23236 | +0.000049 | [-0.001527, +0.001627] / [-0.001173, +0.000944] | 0.483 / 0.440 | +0.000045 | 0.490 / 0.432 | 867 / 6 | 0.00059 | 0.275 / 0.191 | 0.00138 |
| hist_M2 | 1288 | 9 | 0.23215 | 0.23236 | +0.000206 | [-0.001746, +0.002123] / [-0.001704, +0.002067] | 0.410 / 0.427 | +0.000395 | 0.446 / 0.412 | 867 / 6 | 0.00067 | 0.293 / 0.289 | 0.00160 |

**F3 event-study residual (test, yes hit minus Kalshi mid):**

| Cell | n | games | ET dates | hit | mean Kalshi mid | residual yes | CI game | CI date | p game/date |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| f3_promo5_over | 25 | 22 | 9 | 0.560 | 0.509 | +0.0514 | [-0.1301, +0.2495] | [-0.2106, +0.2116] | 0.294 / 0.322 |
| f3_promo3_over | 11 | 10 | 5 | 0.727 | 0.518 | +0.2095 | [-0.1035, +0.4683] | [+0.0656, +0.3544] | 0.093 / 0.001 |
| f3_promo5_thr05_over | 64 | 43 | 9 | 0.547 | 0.508 | +0.0387 | [-0.0871, +0.1678] | [-0.0037, +0.0910] | 0.255 / 0.044 |
| f3_nonpromo5_over | 1263 | 67 | 9 | 0.437 | 0.450 | -0.0129 | [-0.0486, +0.0263] | [-0.0357, +0.0158] | 0.747 / 0.838 |

**F3 ROI pool:** 1279 eligible test rows, 67 games, 9 ET dates, mean spread=0.0139, mean yes ask=0.459, mean no ask=0.555.

| F3 ROI cell | Model | n | dates | games | mean ask | hit | ROI post-fee | CI game | CI date | p game/date | placebo p_perm | BH q / Holm |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|
| f3_edge0 | M1_primary | 25 | 9 | 22 | 0.498 | 0.440 | -14.99% | [-53.92%, +22.96%] | [-48.50%, +33.02%] | 0.779 / 0.763 | 0.675 | 1.000 / 1.000 |
| f3_edge02 | M1_primary | 25 | 9 | 22 | 0.498 | 0.440 | -14.99% | [-50.25%, +22.39%] | [-46.54%, +35.95%] | 0.786 / 0.779 | 0.685 | 1.000 / 1.000 |
| f3_edge0 | M1b_jump | 452 | 9 | 56 | 0.497 | 0.491 | -5.06% | [-16.61%, +6.92%] | [-12.34%, +12.80%] | 0.792 / 0.776 | 0.375 | 1.000 / 1.000 |
| f3_edge02 | M1b_jump | 305 | 6 | 34 | 0.506 | 0.518 | -1.50% | [-15.87%, +12.02%] | [-15.62%, +19.68%] | 0.600 / 0.601 | 0.186 | 1.000 / 1.000 |
| f3_edge0 | M2 | 756 | 9 | 66 | 0.493 | 0.481 | -6.08% | [-15.06%, +2.24%] | [-14.20%, +3.91%] | 0.923 / 0.892 | 0.471 | 1.000 / 1.000 |
| f3_edge02 | M2 | 431 | 9 | 63 | 0.488 | 0.469 | -7.81% | [-18.12%, +1.86%] | [-15.45%, +3.06%] | 0.931 / 0.930 | 0.605 | 1.000 / 1.000 |
| f3_promo5_over | f3_regime_fixed | 25 | 9 | 22 | 0.515 | 0.560 | +4.71% | [-34.36%, +43.37%] | [-44.61%, +34.60%] | 0.410 / 0.406 | 0.533 | 1.000 / 1.000 |
| f3_promo5_under | f3_regime_fixed | 25 | 9 | 22 | 0.498 | 0.440 | -14.99% | [-54.85%, +25.30%] | [-49.30%, +34.98%] | 0.769 / 0.748 | 0.469 | 1.000 / 1.000 |
| f3_promo3_over | f3_regime_fixed | 11 | 5 | 10 | 0.525 | 0.727 | +33.56% | [-24.54%, +80.94%] | [+8.50%, +59.82%] | 0.116 / 0.008 | 0.511 | 1.000 / 1.000 |

**F3 calibration (test):**

| Model | Predicted band | n | mean p_model | mean Kalshi mid | hit rate |
|---|---|---:|---:|---:|---:|
| M1_primary | <0.25 | 21 | 0.210 | 0.198 | 0.333 |
| M1_primary | 0.25-0.40 | 388 | 0.345 | 0.330 | 0.294 |
| M1_primary | 0.40-0.60 | 689 | 0.495 | 0.479 | 0.475 |
| M1_primary | 0.60-0.80 | 190 | 0.641 | 0.624 | 0.621 |
| M2 | <0.25 | 32 | 0.219 | 0.229 | 0.281 |
| M2 | 0.25-0.40 | 395 | 0.341 | 0.344 | 0.319 |
| M2 | 0.40-0.60 | 646 | 0.492 | 0.475 | 0.469 |
| M2 | 0.60-0.80 | 215 | 0.651 | 0.609 | 0.595 |

## 6. Multiplicity, placebo, gate and verdict

- **Global multiplicity ledger:** 191 tests (models vs B1 close, feature discovery vs M2, residuals, model-selected and fixed-side ROI cells, F3 dual-baseline and ROI cells, placebos). Conservative per-test p = max(game-clustered p, ET-date-clustered p). **BH q<=0.05: 0; Holm<=0.05: 0**; min BH q=0.1908, min Holm p=0.5724.
- **Price-matched placebo:** no promotion or model-selected cell beats its price-matched placebo at p<=0.05; best F3 model ROI cell placebo p values are in the table (none significant after BH/Holm).
- **Gate:** {"edge_roi_cell_pass": false, "hist_model_beats_b1_close_brier_logloss": false, "f3_model_beats_both_kalshi_mid_and_b1_close": false, "f3_full_panel_et_dates_ge_15": true, "f3_test_et_dates": 9, "f3_test_et_dates_ge_15": false, "n_roi_cells": 18, "n_tests": 191}
- **Verdict:** **NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate).
- **Why it missed:** the promotion signal is public and already priced (over-priced) at the real-vig close; the primary promotion-over residual is negative and the fixed-side promotion-over ROI is significantly negative before/after fees; no model or new feature improves OOS proper scores robustly; the Dec-2026 Kalshi test split has only 9 box-graded ET dates (<15 gate) and 25 promotion-active legs.
- **Next branches:** Forward-test KXNHLPTS PP-promotion residuals on a >=15-ET-date settled test window with a pre-registered single promotion cell and real Kalshi asks (current Dec-2026 test split has only 9 box-graded ET dates). Test a promotion-partner / PP-unit spillover design: when a skater is promoted, quantify whether his PP linemates' points lines lag the same deployment change, using full PBP shift data (nhl_plays/nhl_shifts have only 21 games locally; obtain multi-season shift/PBP first).
- **Limitations:** historical panel covers 1 sampled game/date in 2023-26 (~96 games/season; only 14 dates/96 games in 2026-27 through 2026-10-20), modal main-line only; odds_hist snapshots average well before tip and consensus best asks across books may not be simultaneously executable; KXNHLPTS box-graded panel excludes 12-27/28 (no box) and missing box game 2026020449, and Dec test has 9 ET dates <15; promotion events are rare (25 test legs); bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim; `nhl_plays`/`nhl_shifts` PBP only 21 games so not usable for WF.

## 7. Artifacts

- Report: `research/freebuff_runs/fbq935_feat_nhl_pp1_promotion_points_pricing_lag.md`
- Metrics: `research/freebuff_runs/fbq935_feat_nhl_pp1_promotion_points_pricing_lag.json`
- Script: `research/freebuff_runs/fbq935_feat_nhl_pp1_promotion_points_pricing_lag.py`
- OOS predictions CSV kept: False (only kept for EDGE or DEPLOYABLE FIX).
