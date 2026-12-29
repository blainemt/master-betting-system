# FBQ-916: Creative variable (t2735u-b/d) -- NHL skater shots-on-goal vs opponent shot-suppression regime and schedule density

Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate). **Dec-2026 Kalshi F3: INCONCLUSIVE** (no Kalshi NHL SOG series exists; no real Kalshi SOG ask/mid to evaluate the fixed split).

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** opponent shot-suppression and B2B fatigue are already in the line. In the strict 3-season walk-forward on real-vig consensus main lines (n=4,447 OOS legs, 284 games, 202 ET dates), the pre-registered primary model M1 (offset = logit market close + z(opponent prior-10 SOG allowed) + own B2B + opp B2B) has pooled Brier improvement vs B1 close of -0.00004 (game CI [-0.00092, +0.00082], p=0.51; date p=0.52) and log-loss improvement -0.00008 (date p=0.52). The full model M3 is worse (Brier improvement -0.00094, CI includes 0). No model beats B1 close on Brier or log-loss after global BH/Holm (0/163 tests; min BH q=0.163, min Holm p=0.163).
2. **Why it missed:** the market absorbs opponent rolling SOG allowed + B2B. All five new candidate variables fail OOS proper-score improvement after BH/Holm (pooled Brier improvements all < 0: best -0.000005, worst -0.000206). A fixed-side B2B under cell shows a +5.4pp under residual (game CI [+0.3pp, +9.9pp], p=0.020; date p=0.005) and +3.7% post-fee ROI (n=415 bets, 60 ET dates, 75 games), but the ROI 95% CI includes 0 (game [-5.5%, +13.2%]; date [-3.7%, +12.1%]), BH q=1.0, and the price-matched placebo has p=0.108. The pre-registered primary cell (low opponent-suppression tercile x B2B, under side) has under residual +4.6pp (CI includes 0, p=0.083/0.078) and post-fee ROI +2.1% (CI includes 0).
3. **Dec-2026 Kalshi fixed split is INCONCLUSIVE:** verified no `KXNHLSOG` / player SOG series in `kalshi_pregame_snapshots`, `quote_time_log`, `kalshi_combo_legs`, or `results.jsonl`; 0 SOG tickers. There is no real Kalshi SOG ask or mid to score the fixed train 2026-12-03..2026-12-10 / test 2026-12-11..latest split.
4. **Auxiliary Dec-2026 real-vig book close diagnostic:** `sharp_event_odds.parquet` main SOG close lines cover 76 games / 9 ET dates (2026-12-15..2026-12-26) and 1,414 box-matched player-games. Zero-refit historical models also lose to the market on Brier/log-loss; ROI cells are negative or tiny-n; 9 ET dates (<15) and book consensus asks (not Kalshi asks), so this is diagnostic only.
5. **Next branches:** (i) obtain a real Kalshi (or executable) NHL SOG market and a >=15 ET-date forward panel (e.g. KXNHLSOG or equivalent) to test the B2B under residual after fees and spread; (ii) test B2B x schedule-density with a pre-registered single B2B cell on a longer real-vig panel, adding goalie confirmation / line-combination / PP-TOI covariates to separate generic B2B under bias from opponent shot suppression.

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `fs_nhl_contracts_features.parquet` (SOG) | 5996 modal main-line rows used (6,726 raw SOG rows, 730 non-modal); 389 games, 305 dates; seasons 2023-24: n=1549, games=105, dates=103, 2024-25: n=1392, games=96, dates=96, 2025-26: n=1387, games=92, dates=92, 2026-27: n=1668, games=96, dates=14; Nov 28-29 excluded rows=0. |
| `data/odds_hist.db?mode=ro` SOG `prop_lines` | 41796 raw / 41796 valid / 32430 latest-per-book rows; 389 events, 542 players, 12 books, 302 UTC dates. Consensus latest per book: 7021 player-line rows (median per-book de-vig Over prob = B1 close; best executable book ask per side = min implied). Matched 5915/5996 (98.65%), nbooks>=2: 5648, cross-spread<=0.05: 3578; market_p corr vs parent=0.99987, MAE=0.00011. |
| `nhl_box_player_games.parquet` | Has `sog` column (verified); 17712 rows through 2026-12-26. Used after 2026-12-15. |
| `research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet` | 161297 skater-game rows 2023-10-10..2026-12-15 with `y_sog`/`cur_toi`; overlap with batch19 box 15372 rows, SOG agreement 99.993%. Combined box 163637 rows, 9092 team-games, missing opp SOG=0. |
| `nhl_games.parquet` | Opponent mapping for all games 2023-10-10..2026-12-26 (ET game dates). |
| `sharp_event_odds.parquet` (Dec-2026 auxiliary) | NHL main `player_shots_on_goal` close rows: 76 events, 404 players, ET dates 2026-12-15..2026-12-26 (9 dates); 1,414 box-matched player-games, 1,230 with nbooks>=2, 906 with spread<=0.05. |
| `kalshi_pregame_snapshots.parquet` / quote_time_log | NHL series: ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; SOG series: []. quote_time_log has 17 series, no SOG/shot series. |
| `kalshi_combo_legs.parquet` / results.jsonl | NHL combo series: ['KXNHLAST', 'KXNHLGAME', 'KXNHLGOAL', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; SOG series: []; results KXNH+SOG tickers: 0. |

**Guardrails:** `translated_main_fair` used = 0. No synthetic zero-vig asks; only real-vig consensus/book asks from `odds_hist.db` (read-only `mode=ro`) and deadline-respecting close snapshots (median 9.4 min before tip). Exact taker fee `ceil(7*p*(1-p))/100` per $1 contract (as in FBQ-127/884/903; $0.02 at p=0.50), spread <= 0.05, nbooks>=2 for ROI cells, DNP/void excluded. Box timestamps are ET game dates (`slate_date_et` verified 1.000 by FBQ-911); no raw UTC slicing. Strict chronological season walk-forward, zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.

## 2. Fixed walk-forward folds, models and feature discovery

| Fold | Train seasons | Test season | n train | n test | test games | test dates | opp-supp train tercile cuts | gid overlap |
|---|---|---|---:|---:|---:|---:|---|---:|
| F1 | 2023-24 | 2024-25 | 1549 | 1392 | 96 | 96 | 29.10, 31.40 | 0 |
| F2 | 2023-24, 2024-25 | 2025-26 | 2941 | 1387 | 92 | 92 | 28.20, 30.20 | 0 |
| F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 4328 | 1668 | 96 | 14 | 27.80, 30.00 | 0 |

Models (offset logistic, offset = logit(B1 close market_p), coefficients fit on training seasons only; features strictly prior shift(1) rolling):
- **M0**: offset + intercept only (market recalibration).
- **M1 (primary hypothesis)**: M0 + z(opponent prior-10 SOG allowed) + own B2B + opponent B2B.
- **M2 (controls)**: M1 + z(player prior-10 SOG/60) + z(player prior-10 TOI) + pos_D + z(team prior-10 SOG for).
- **M3 (all new)**: M2 + C1 opp_supp_trend_5v15 + C2 team_games_4d + C3 player_shot_share_prior + C4 matchup_pace + C5 b2b_x_opp_supp.

**OOS proper-score results (improvement = market loss - model loss; positive = model better; game/date clustered 95% bootstrap CI, 1,000 draws):**

| Slice | Model | n | Brier model | Brier B1 | dBrier improv | CI game | CI date | p game/date | dLL improv | CI game | p game/date |
|---|---|---:|---:|---:|---:|---|---|---|---:|---|---|
| 2024-25 | M0 | 1392 | 0.24589 | 0.24661 | +0.000721 | [-0.000670, +0.001985] | [-0.000570, +0.001944] | 0.159 / 0.149 | +0.001435 | [-0.001181, +0.003976] | 0.141 / 0.171 |
| 2024-25 | M1 | 1392 | 0.24718 | 0.24661 | -0.000567 | [-0.002379, +0.001130] | [-0.002248, +0.001080] | 0.702 / 0.730 | -0.001140 | [-0.004606, +0.002192] | 0.752 / 0.723 |
| 2024-25 | M2 | 1392 | 0.24767 | 0.24661 | -0.001058 | [-0.002956, +0.000738] | [-0.002927, +0.000858] | 0.844 / 0.874 | -0.002117 | [-0.006210, +0.001694] | 0.855 / 0.856 |
| 2024-25 | M3 | 1392 | 0.24821 | 0.24661 | -0.001592 | [-0.004522, +0.001340] | [-0.004447, +0.001137] | 0.849 / 0.863 | -0.003253 | [-0.009050, +0.002432] | 0.862 / 0.841 |
| 2025-26 | M0 | 1387 | 0.24512 | 0.24549 | +0.000375 | [-0.000992, +0.001608] | [-0.001012, +0.001623] | 0.299 / 0.287 | +0.000780 | [-0.001657, +0.003429] | 0.273 / 0.269 |
| 2025-26 | M1 | 1387 | 0.24501 | 0.24549 | +0.000481 | [-0.000924, +0.001931] | [-0.000990, +0.001924] | 0.253 / 0.280 | +0.001008 | [-0.001801, +0.004110] | 0.249 / 0.278 |
| 2025-26 | M2 | 1387 | 0.24479 | 0.24549 | +0.000701 | [-0.000802, +0.002251] | [-0.000860, +0.002350] | 0.199 / 0.187 | +0.001458 | [-0.001852, +0.004814] | 0.222 / 0.197 |
| 2025-26 | M3 | 1387 | 0.24506 | 0.24549 | +0.000427 | [-0.001564, +0.002400] | [-0.001655, +0.002298] | 0.309 / 0.332 | +0.000913 | [-0.003581, +0.004832] | 0.338 / 0.320 |
| 2026-27 | M0 | 1668 | 0.24712 | 0.24726 | +0.000132 | [-0.000939, +0.001256] | [-0.000393, +0.000635] | 0.402 / 0.301 | +0.000271 | [-0.002001, +0.002537] | 0.407 / 0.287 |
| 2026-27 | M1 | 1668 | 0.24730 | 0.24726 | -0.000041 | [-0.001199, +0.001187] | [-0.000929, +0.000697] | 0.510 / 0.547 | -0.000090 | [-0.002437, +0.002285] | 0.529 / 0.551 |
| 2026-27 | M2 | 1668 | 0.24774 | 0.24726 | -0.000483 | [-0.001804, +0.000911] | [-0.001889, +0.000561] | 0.762 / 0.779 | -0.001007 | [-0.003814, +0.001929] | 0.746 / 0.785 |
| 2026-27 | M3 | 1668 | 0.24879 | 0.24726 | -0.001531 | [-0.003236, +0.000219] | [-0.003480, -0.000113] | 0.952 / 0.984 | -0.003155 | [-0.006493, +0.000255] | 0.959 / 0.973 |
| pooled | M0 | 4447 | 0.24611 | 0.24650 | +0.000392 | [-0.000299, +0.001061] | [-0.000274, +0.001018] | 0.137 / 0.101 | +0.000794 | [-0.000697, +0.002281] | 0.141 / 0.105 |
| pooled | M1 | 4447 | 0.24655 | 0.24650 | -0.000043 | [-0.000915, +0.000818] | [-0.000892, +0.000757] | 0.508 / 0.521 | -0.000076 | [-0.001803, +0.001638] | 0.523 / 0.542 |
| pooled | M2 | 4447 | 0.24680 | 0.24650 | -0.000294 | [-0.001238, +0.000630] | [-0.001216, +0.000555] | 0.737 / 0.748 | -0.000586 | [-0.002605, +0.001388] | 0.726 / 0.750 |
| pooled | M3 | 4447 | 0.24744 | 0.24650 | -0.000939 | [-0.002260, +0.000388] | [-0.002399, +0.000222] | 0.934 / 0.937 | -0.001917 | [-0.004413, +0.000570] | 0.937 / 0.922 |

**Feature discovery (>=2 new candidate variables; each added to M2, OOS improvement = M2 loss - M2+feature loss):**

| New candidate | Slice | n | dBrier improv vs M2 | CI game | CI date | p game/date | dLL improv vs M2 | p game/date |
|---|---|---:|---:|---|---|---|---:|---|
| C1_opp_supp_trend_5v15 | pooled | 4447 | -0.000192 | [-0.000544, +0.000153] | [-0.000501, +0.000161] | 0.857 / 0.854 | -0.000405 | 0.892 / 0.864 |
| C2_team_games_4d | pooled | 4447 | -0.000150 | [-0.000418, +0.000132] | [-0.000421, +0.000117] | 0.856 / 0.868 | -0.000315 | 0.863 / 0.849 |
| C3_player_shot_share_prior | pooled | 4447 | -0.000127 | [-0.000390, +0.000126] | [-0.000393, +0.000136] | 0.824 / 0.827 | -0.000236 | 0.799 / 0.794 |
| C4_matchup_pace | pooled | 4447 | -0.000005 | [-0.000016, +0.000006] | [-0.000016, +0.000005] | 0.797 / 0.825 | -0.000010 | 0.801 / 0.790 |
| C5_b2b_x_opp_supp | pooled | 4447 | -0.000206 | [-0.000663, +0.000175] | [-0.000647, +0.000158] | 0.841 / 0.854 | -0.000436 | 0.873 / 0.870 |

Per-fold feature rows are in the JSON. The only fold-level result with a nominal p<=0.05 is C1 opp_supp_trend_5v15 in 2024-25 Brier improvement +0.0002 (game/date p=0.05), which does not replicate in later folds or pooled (BH q=1.0).

**Calibration of M3 (pooled OOS):**

| Predicted band | n | mean p_model | mean market_p | hit rate |
|---|---:|---:|---:|---:|
| <0.35 | 110 | 0.333 | 0.392 | 0.345 |
| 0.35-0.45 | 1538 | 0.408 | 0.436 | 0.433 |
| 0.45-0.55 | 1898 | 0.500 | 0.519 | 0.493 |
| 0.55-0.65 | 879 | 0.582 | 0.581 | 0.549 |
| >=0.65 | 22 | 0.672 | 0.600 | 0.455 |

**Regime residuals (pooled OOS, train-defined opponent suppression tercile 0=lowest SOG allowed):**

| Opp supp tercile | B2B | n | games | hit rate | mean market_p | mean p_M1 | mean p_M3 | hit-market | hit-M1 | hit-M3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 2295 | 216 | 0.485 | 0.497 | 0.483 | 0.481 | -0.012 | +0.002 | +0.005 |
| 0 | 1 | 385 | 42 | 0.431 | 0.502 | 0.487 | 0.500 | -0.071 | -0.056 | -0.069 |
| 1 | 0 | 770 | 87 | 0.477 | 0.505 | 0.479 | 0.479 | -0.028 | -0.002 | -0.002 |
| 1 | 1 | 192 | 25 | 0.453 | 0.506 | 0.489 | 0.489 | -0.053 | -0.035 | -0.036 |
| 2 | 0 | 690 | 76 | 0.510 | 0.501 | 0.471 | 0.475 | +0.010 | +0.039 | +0.035 |
| 2 | 1 | 115 | 15 | 0.409 | 0.500 | 0.465 | 0.457 | -0.092 | -0.056 | -0.048 |

## 3. ROI at real-vig best asks (spread <= 0.05, nbooks>=2, exact taker fee)

ROI pool: 2718 OOS legs, 284 games, 202 ET dates; mean best ask over=0.516, under=0.517, mean cross-spread=0.0330.
Model-selected edge diagnostic: M1 max best edge=0.0975 (legs edge>=0: 540, >=0.02: 178, >=0.05: 22); M3 max best edge=0.1081 (908/396/100).

**Model-selected cells (best side by fee-adjusted edge; CI game/date clustered; placebo = same side ask +/-0.02, 500 permutations):**

| Model | Cell | n | dates | games | mean ask | hit | mean edge | ROI post-fee | CI game | CI date | p game/date | placebo mean | p_perm |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---:|
| M1 | R1_all_edge0 | 540 | 112 | 145 | 0.494 | 0.522 | +0.017 | +1.66% | [-6.62%, +9.41%] | [-7.48%, +10.17%] | 0.373 / 0.373 | -2.19% | 0.180 |
| M1 | R2_all_edge02 | 178 | 48 | 65 | 0.482 | 0.528 | +0.034 | +5.24% | [-6.06%, +17.94%] | [-8.67%, +19.69%] | 0.189 / 0.220 | -1.72% | 0.158 |
| M1 | R3_all_edge05 | 22 | 12 | 14 | 0.465 | 0.455 | +0.060 | -6.19% | [-49.37%, +29.60%] | [-50.57%, +26.12%] | 0.652 / 0.637 | +1.08% | 0.621 |
| M1 | R4_over_edge02 | 5 | 5 | 5 | 0.478 | 0.400 | +0.021 | -19.72% | [-100.00%, +71.81%] | [-100.00%, +71.81%] | 0.675 / 0.679 | -9.78% | 0.515 |
| M1 | R5_under_edge02 | 173 | 45 | 62 | 0.482 | 0.532 | +0.035 | +5.96% | [-4.75%, +19.74%] | [-6.26%, +19.70%] | 0.150 / 0.171 | -0.89% | 0.176 |
| M1 | R6_lowSupp_edge02 | 67 | 22 | 32 | 0.489 | 0.522 | +0.036 | +2.70% | [-16.54%, +20.10%] | [-17.74%, +23.00%] | 0.390 / 0.385 | -1.60% | 0.357 |
| M1 | R7_b2b_edge02 | 86 | 18 | 21 | 0.487 | 0.523 | +0.036 | +3.16% | [-13.73%, +21.95%] | [-13.22%, +24.91%] | 0.356 / 0.352 | -2.53% | 0.285 |
| M1 | R8_lowSupp_edge0 | 232 | 51 | 75 | 0.501 | 0.526 | +0.016 | +0.92% | [-11.67%, +14.45%] | [-11.37%, +15.60%] | 0.434 / 0.421 | -2.20% | 0.299 |
| M3 | R1_all_edge0 | 908 | 170 | 240 | 0.501 | 0.509 | +0.022 | -2.39% | [-8.58%, +4.17%] | [-9.07%, +4.52%] | 0.749 / 0.769 | -3.07% | 0.403 |
| M3 | R2_all_edge02 | 396 | 116 | 147 | 0.495 | 0.487 | +0.040 | -5.30% | [-14.48%, +4.24%] | [-15.09%, +3.02%] | 0.860 / 0.873 | -2.80% | 0.687 |
| M3 | R3_all_edge05 | 100 | 48 | 54 | 0.486 | 0.420 | +0.065 | -16.92% | [-37.37%, +2.09%] | [-38.15%, +4.06%] | 0.954 / 0.935 | -2.47% | 0.936 |
| M3 | R4_over_edge02 | 57 | 25 | 25 | 0.515 | 0.351 | +0.043 | -34.39% | [-57.59%, -6.46%] | [-60.46%, -6.86%] | 0.993 / 0.985 | -11.83% | 0.962 |
| M3 | R5_under_edge02 | 339 | 103 | 132 | 0.491 | 0.510 | +0.040 | -0.18% | [-9.01%, +9.57%] | [-8.87%, +9.09%] | 0.525 / 0.522 | -1.18% | 0.429 |
| M3 | R6_lowSupp_edge02 | 203 | 70 | 90 | 0.501 | 0.463 | +0.040 | -11.13% | [-26.10%, +2.81%] | [-25.61%, +4.66%] | 0.942 / 0.922 | -3.62% | 0.854 |
| M3 | R7_b2b_edge02 | 140 | 33 | 38 | 0.501 | 0.529 | +0.044 | +1.51% | [-15.25%, +18.98%] | [-17.33%, +18.45%] | 0.447 / 0.432 | -4.29% | 0.230 |
| M3 | R8_lowSupp_edge0 | 484 | 117 | 172 | 0.506 | 0.496 | +0.022 | -5.65% | [-14.78%, +2.86%] | [-14.89%, +4.19%] | 0.903 / 0.861 | -3.70% | 0.665 |

**Fixed-side regime cells (pre-registered hypothesis direction: unders vs shot-suppressing opponents / B2B; same ROI pool):**

| Cell | Side | n | dates | games | hit | mean ask | ROI post-fee | CI game | CI date | p game/date | under residual | CI game | p game/date | placebo p_perm | BH q / Holm |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|---|---|---:|
| G1_under_all | under | 2718 | 202 | 284 | 0.522 | 0.517 | -2.77% | [-6.25%, +0.59%] | [-5.54%, +0.15%] | 0.946 / 0.967 | +0.0222 | [+0.0046, +0.0389] | 0.003 / 0.004 | 0.457 | 1.000 / 1.000 |
| G2_under_lowSupp | under | 1672 | 171 | 246 | 0.520 | 0.519 | -3.40% | [-7.82%, +1.03%] | [-7.05%, +1.16%] | 0.935 / 0.933 | +0.0189 | [-0.0032, +0.0425] | 0.052 / 0.035 | 0.633 | 1.000 / 1.000 |
| G3_under_b2b | under | 415 | 60 | 75 | 0.549 | 0.510 | +3.67% | [-5.54%, +13.17%] | [-3.71%, +12.05%] | 0.211 / 0.185 | +0.0538 | [+0.0032, +0.0991] | 0.020 / 0.005 | 0.108 | 1.000 / 1.000 |
| G4_under_lowSupp_b2b | under | 241 | 33 | 42 | 0.544 | 0.512 | +2.13% | [-10.15%, +13.81%] | [-9.91%, +13.73%] | 0.344 / 0.368 | +0.0459 | [-0.0199, +0.1108] | 0.083 / 0.078 | 0.228 | 1.000 / 1.000 |
| G5_under_highSupp | under | 482 | 66 | 88 | 0.510 | 0.516 | -4.75% | [-11.89%, +2.62%] | [-11.43%, +2.65%] | 0.891 / 0.890 | +0.0111 | [-0.0304, +0.0502] | 0.305 / 0.279 | 0.667 | 1.000 / 1.000 |
| G6_over_highSupp | over | 482 | 66 | 88 | 0.490 | 0.517 | -8.82% | [-15.87%, -2.28%] | [-16.25%, -1.61%] | 0.993 / 0.990 | +0.0111 | [-0.0288, +0.0493] | 0.295 / 0.264 | 0.319 | 1.000 / 1.000 |
| G7_over_lowSupp | over | 1672 | 171 | 246 | 0.480 | 0.514 | -10.24% | [-14.65%, -6.08%] | [-14.36%, -6.33%] | 1.000 / 1.000 | +0.0189 | [-0.0030, +0.0413] | 0.049 / 0.036 | 0.399 | 1.000 / 1.000 |

## 4. Dec-2026 Kalshi fixed split (INCONCLUSIVE) and auxiliary book close diagnostic

- **Kalshi fixed split**: train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET. Verified Kalshi NHL series = ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL'] and combo NHL series = ['KXNHLAST', 'KXNHLGAME', 'KXNHLGOAL', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']; no SOG/SHOT series appears in `kalshi_pregame_snapshots`, `quote_time_log`, `kalshi_combo_legs`, or `results.jsonl` (0 KXNH+SOG tickers). **F3 Kalshi status: INCONCLUSIVE** (no real Kalshi SOG ask/mid, no SOG legs).
- **Auxiliary Dec-2026 real-vig book close diagnostic** (`sharp_event_odds.parquet` main SOG close): 76 events, 76 games, 9 ET dates (2026-12-15..2026-12-26), 1414 box-matched player-games, 1230 with nbooks>=2, 906 with spread<=0.05 (ROI pool n=906). Zero-refit from all historical seasons through 2026-10-20; not Kalshi asks; <15 ET dates.

| Dec aux model | n | Brier model | Brier B1 | dBrier improv | CI game | CI date | p game/date | dLL improv | p game/date |
|---|---:|---:|---:|---:|---|---|---|---:|---|
| M0 | 1414 | 0.24564 | 0.24459 | -0.001051 | [-0.002218, +0.000103] | [-0.002004, -0.000293] | 0.958 / 0.999 | -0.002163 | 0.952 / 1.000 |
| M1 | 1414 | 0.24645 | 0.24459 | -0.001858 | [-0.003526, -0.000410] | [-0.003878, -0.000576] | 0.995 / 0.999 | -0.003830 | 0.998 / 1.000 |
| M2 | 1414 | 0.24688 | 0.24459 | -0.002288 | [-0.003860, -0.000853] | [-0.003966, -0.001023] | 0.999 / 1.000 | -0.004722 | 1.000 / 1.000 |
| M3 | 1414 | 0.24687 | 0.24459 | -0.002278 | [-0.003883, -0.000807] | [-0.003778, -0.001079] | 0.998 / 1.000 | -0.004707 | 1.000 / 1.000 |

| Dec aux ROI cell | n | dates | games | hit | mean ask | ROI post-fee | CI game | p game/date |
|---|---:|---:|---:|---:|---:|---:|---|---|
| M1:all_edge0 | 162 | 9 | 36 | 0.475 | 0.504 | -9.32% | [-21.32%, +2.96%] | 0.930 / 0.986 |
| M1:all_edge02 | 43 | 6 | 14 | 0.465 | 0.498 | -10.29% | [-34.35%, +37.80%] | 0.701 / 0.744 |
| M1:all_edge05 | 2 | 1 | 1 | 0.500 | 0.459 | +4.44% | [+4.44%, +4.44%] | 0.001 / 0.001 |
| M3:all_edge0 | 199 | 9 | 52 | 0.457 | 0.500 | -12.11% | [-25.74%, +0.36%] | 0.972 / 0.997 |
| M3:all_edge02 | 52 | 8 | 18 | 0.481 | 0.498 | -7.19% | [-33.55%, +25.78%] | 0.686 / 0.651 |
| M3:all_edge05 | 4 | 2 | 2 | 0.500 | 0.433 | +10.26% | [-27.83%, +133.56%] | 0.234 / 0.255 |

## 5. Multiplicity, placebo and gate

- Global multiplicity ledger: **163 tests** across model vs market, model vs M0, feature discovery, ROI cells, fixed-side regime cells/residuals, placebo and Dec auxiliary; conservative per-test p = max(game-clustered p, date-clustered p). **BH q<=0.05: 0; Holm<=0.05: 0**; min BH q=0.1628, min Holm p=0.1628 (the minimum comes from a 2-bet, 1-game auxiliary Dec diagnostic cell; not evidence).
- Primary hypothesis model M1 pooled Brier/logloss improvements vs B1 close: -0.000043 / -0.000076 (game/date p >=0.51). Full M3 pooled: -0.000939 / -0.001917 (p >=0.93). M0 intercept-only recalibration: +0.000392 / +0.000794 (game p=0.137, date p=0.101), not significant after BH/Holm.
- Price-matched placebo: no model-selected or fixed-side ROI cell beats its price-matched placebo at p<=0.05; best fixed-side under-B2B placebo p=0.108; model-selected M1 R2 all edge>=0.02 placebo p=0.158.
- **EDGE gate: FAIL.** Kalshi SOG series present=False; Kalshi F3=INCONCLUSIVE; no ROI cell has n>=50, >=15 ET dates, ROI>0 with both game/date CI lower>0 and BH/Holm<=0.05; no model beats B1 close and Kalshi mid on Brier/log-loss (Kalshi SOG mid is absent). Historical asks are real-vig book consensus best asks, not Kalshi asks; proxy ROI alone cannot certify EDGE.
- **DEPLOYABLE FIX: not claimed.** No calibration/process win beats B1 close robustly (pooled M1/M3 proper-score improvements are <=0 with CIs including 0).
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence moderate). The historical test is well-powered on 4,447 OOS legs / 284 games / 202 ET dates, but the Kalshi SOG forward panel does not exist; the directional B2B under residual (+5.4pp) is not significant after fees/CI/BH/placebo and does not identify opponent suppression as the driver.

## 6. Why it missed / limitations / next branches

- **Why it missed:** opponent rolling shots-against and B2B are priced into the real-vig close; the primary model's OOS proper scores are indistinguishable from (slightly worse than) the market offset, and adding player/pace/new candidate covariates only adds noise. The fixed-side under-B2B residual exists in the historical sample but is not robust to fee+spread, cluster CI, multiplicity or placebo; low-suppression x B2B is weaker than B2B alone (residual +4.6pp, CI includes 0), so opponent shot suppression is not the active ingredient.
- **Limitations:** historical panel covers 1 sampled game per date in 2023-26 (~96 games/season; only 14 dates/96 games in 2026-27 through 2026-10-20), modal main-line only; `odds_hist` snapshots average 132 min before tip (median 9.4 min); consensus best asks across books may be stale/not simultaneously executable; no Kalshi SOG market or mid; Dec-2026 auxiliary book panel has only 9 ET dates; bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.
- **Two next branches:** (i) real Kalshi/executable NHL SOG quotes on >=15 ET dates (KXNHLSOG or equivalent) to test the B2B under residual after taker fees; (ii) pre-registered single-cell B2B x schedule-density study on a longer forward real-vig panel with goalie-confirmation/line-combination covariates to separate generic B2B under bias from opponent suppression.

## 7. Five-line summary
1. OOS metric: 3-season walk-forward (4,447 legs, 284 games, 202 ET dates) primary M1 pooled Brier improvement vs real-vig B1 close -0.000043 (game CI [-0.000915,+0.000818], p=0.508) and log-loss improvement -0.000076 (p=0.521); M3 worse (-0.000939 Brier, p=0.934); no model beats market after BH/Holm.
2. 95% CI / multiplicity: 163 global tests, BH/Holm significant=0 (min BH q=0.163, min Holm p=0.163); B2B under residual +0.0538 (game CI [+0.0032,+0.0991], p=0.020; date p=0.005) but post-fee ROI +3.67% (n=415, 60 ET dates) with game CI [-5.54%,+13.17%], date CI [-3.71%,+12.05%], BH q=1.0, placebo p=0.108; low-supp x B2B residual +0.0459 CI includes 0.
3. Mechanism: opponent rolling SOG allowed + B2B is absorbed by the market close; five new box-derived candidates (opp suppression trend, 4-day schedule density, player shot share, matchup pace, B2B x suppression) all fail OOS feature tests (pooled Brier improvements <=0).
4. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False; confidence moderate); Dec-2026 Kalshi F3 is INCONCLUSIVE because no Kalshi NHL SOG series exists (0 KXNH+SOG tickers/series); auxiliary Dec book close diagnostic (76 games, 9 ET dates, 1,414 legs) also loses to market.
5. Artifacts: `research/freebuff_runs/fbq916_feat_nhl_sog_vs_opp_shot_suppression_regime.py`, `.json`, `.md`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate prediction dumps; no tracked report overwritten; read-only inputs only; no bets/APIs/secrets/live edits/git push.
