# FBQ-847 — Pinnacle/Circa game-line moves as a lead signal for stale Kalshi game/spread/total asks

Study: `FBQ-847` (child of W3-D27) · Generated: 2026-12-27T17:32:16-08:00 · Research only.

## Verdict
- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False); confidence: **medium-low**.
- **Strongest counterargument first:** 30-minute book/Kalshi snapshot cadence means Kalshi has usually already repriced before a Pinnacle move can be acted on, and matching Kalshi alt-ladder game lines to the single Pinnacle/Circa main line is lossy (only a small fraction of Kalshi tickers have an exact book selection); both are quantified below and dominate the test result.
- Gate checks: {"beats_b1_market_close_brier": false, "beats_b1_market_close_logloss": false, "beats_kalshi_mid_brier": false, "beats_kalshi_mid_logloss": false, "bh_q_le_0.05": false, "ci_date_lower_gt_0": false, "ci_game_lower_gt_0": false, "dates_ge_15": false, "f3_coverage_gate": true, "holm_le_0.05": false, "n_ge_50": true, "oos_roi_positive": false}

## Data & coverage (read-only; verified row counts)
- Kalshi pregame snapshots: 3,028,906 rows; book_game_snapshots_dec: 1,515,041 rows (pinnacle 49,802, circasports 47,400); sharp_event_odds: 5,442,994 rows (pinnacle rows = 0); results.jsonl: 31,540 lines / 31,141 finalized tickers.
- F3 guardrail audit: quote_time_log pregame valid 68,815 tickers / 25 ET dates (2026-12-03..2026-12-27, 3,058,648 rows); joined with results.jsonl settled 30,952 tickers / 20 ET dates; gate_pass=True (need 15+ dates, 23k+ legs).
- Kalshi game-line event matching: 605/1094 events (55.4%); by sport NBA 128/132, NFL 37/39, NHL 134/144, NCAAB 307/779.
- Matching loss: 2,240 of 21,631 matched tickers have an exact Pinnacle/Circa selection (10.4%); settled side rows with real asks and spread<=0.05 = 95,943 (479 games, 23 ET dates); aligned to Pinnacle snapshot with previous snapshot = 8,970 rows (21 ET dates, 356 games).
- Fixed split: train ET 2026-12-03..2026-12-12; test ET 2026-12-13..2026-12-26; no Nov 28-29 fitting; zero game overlap; ET slate_date via America/New_York.

## Counterargument quantification
- Kalshi ask already moved in the same direction as the Pinnacle move for most aligned snapshots; fraction moved up (>0 / >=1c) and stale (<=0) by move threshold:
  - X_0.5pp_test_moves: n=295, moved_up_frac=0.420, moved_up_ge_1c_frac=0.420, stale_le_0=171 (0.580), median_ask_move=+0.000
  - X_1.0pp_test_moves: n=122, moved_up_frac=0.541, moved_up_ge_1c_frac=0.541, stale_le_0=56 (0.459), median_ask_move=+0.010
  - X_1.5pp_test_moves: n=63, moved_up_frac=0.651, moved_up_ge_1c_frac=0.651, stale_le_0=22 (0.349), median_ask_move=+0.010
  - X_2.0pp_test_moves: n=33, moved_up_frac=0.697, moved_up_ge_1c_frac=0.697, stale_le_0=10 (0.303), median_ask_move=+0.010

## Threshold selection (fit on train ET dates only)
- Rule: train n>=10 and train dates>=4; choose max flat-$1 fee-adjusted ROI; tie -> smaller X then strict lag
- Selected: X=1.0pp, lag=0.01; train n=24 over 7 ET dates, train fee-adjusted flat-$1 ROI=32.77%, hit=0.625.
- Train grid (flat-$1 fee-adjusted ROI, post fee; n / dates):
  - X=0.5 lag=0.0: n=70 dates=8 ROI=-19.00% hit=0.429
  - X=0.5 lag=0.01: n=104 dates=8 ROI=-7.42% hit=0.481
  - X=1.0 lag=0.0: n=8 dates=4 ROI=40.42% hit=0.625
  - X=1.0 lag=0.01: n=24 dates=7 ROI=32.77% hit=0.625
  - X=1.5 lag=0.0: n=5 dates=3 ROI=25.43% hit=0.400
  - X=1.5 lag=0.01: n=13 dates=5 ROI=22.16% hit=0.538
  - X=2.0 lag=0.0: n=1 dates=1 ROI=349.24% hit=1.000
  - X=2.0 lag=0.01: n=5 dates=3 ROI=62.03% hit=0.600
  - X=2.5 lag=0.0: n=0 dates=0 ROI=0.00% hit=n/a
  - X=2.5 lag=0.01: n=3 dates=3 ROI=18.85% hit=0.667
  - X=3.0 lag=0.0: n=0 dates=0 ROI=0.00% hit=n/a
  - X=3.0 lag=0.01: n=2 dates=2 ROI=-22.08% hit=0.500

## Primary OOS test result (selected threshold, real Kalshi asks, exact taker fee)
- n=87 bets over 10 ET dates / 48 games; hit=0.4483; mean ask=0.5200; mean spread=0.0102.
- Fee-adjusted flat-$1 ROI=-23.17% (pre-fee -20.18%); one-contract post-fee ROI=-16.95%; P/L post fee=$-20.94 on $90.38 capital.
- Clustered 95% CI: ET-date [-0.4183, -0.0317]; game [-0.4608, 0.0162]; date/game p=0.0620.
- Price-matched placebo (no sharp move, |delta|<X, ask within 2.5c): matched n=87, placebo ROI=16.11%, signal-minus-placebo diff=-39.03 pp, date CI [-0.6681, -0.1472], p=0.0360.
- Model vs baselines on test panel: Brier Pinnacle=0.21414 calibrated=0.21428 vs Kalshi mid=0.21411 / B1 close=0.21368 / ask=0.21415; log-loss Pinnacle=0.61294 calibrated=0.61307 vs mid=0.61237 / close=0.61173.
- Brier/logloss gating: beats_b1_close_brier=False, beats_kalshi_mid_brier=False, beats_b1_close_logloss=False, beats_kalshi_mid_logloss=False.

## Split by sport and minutes_to_tip (OOS test, selected threshold)
| sport | market | mtt_bucket | n | dates | ROI% | hit | p_used | placebo ROI% | diff pp |
|---|---|---|---|---|---|---|---|---|---|
| ALL | ALL | 0-60 | 21 | 6 | -7.38 | 0.524 | 0.806 | -1.77 | -5.58 |
| ALL | ALL | 60-180 | 28 | 8 | -29.92 | 0.429 | 0.140 | -7.70 | -21.90 |
| ALL | ALL | 180-360 | 26 | 5 | -32.51 | 0.385 | 0.241 | -7.74 | -24.47 |
| ALL | ALL | 360+ | 12 | 6 | -14.69 | 0.500 | 0.676 | 69.00 | -83.45 |
| ALL | moneyline | 0-60 | 10 | 6 | -2.33 | 0.600 | 0.963 | 1.47 | -3.47 |
| ALL | moneyline | 60-180 | 16 | 6 | -12.91 | 0.562 | 0.617 | -18.38 | 5.98 |
| ALL | moneyline | 180-360 | 16 | 5 | -37.14 | 0.375 | 0.193 | -42.24 | 5.50 |
| ALL | moneyline | 360+ | 8 | 5 | -41.91 | 0.375 | 0.354 | 59.65 | -101.14 |
| ALL | spread | 0-60 | 8 | 5 | -28.08 | 0.375 | 0.584 | 54.94 | -83.27 |
| ALL | spread | 60-180 | 9 | 6 | -36.72 | 0.333 | 0.380 | 28.24 | -64.96 |
| ALL | spread | 180-360 | 7 | 3 | 6.92 | 0.571 | 0.903 | 63.26 | -56.04 |
| ALL | spread | 360+ | 3 | 1 | 25.69 | 0.667 | 1.000 | 25.69 | 0.00 |
| ALL | total | 0-60 | 3 | 2 | 30.82 | 0.667 | 0.784 | -35.90 | 66.72 |
| ALL | total | 60-180 | 3 | 2 | -100.00 | 0.000 | 1.000 | 30.82 | -130.82 |
| ALL | total | 180-360 | 3 | 2 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
| ALL | total | 360+ | 1 | 1 | 81.42 | 1.000 | 1.000 | 81.42 | 0.00 |
| NBA | ALL | 0-60 | 8 | 3 | -0.80 | 0.625 | 0.991 | 51.66 | -52.23 |
| NBA | ALL | 60-180 | 14 | 4 | -0.05 | 0.571 | 0.996 | -73.07 | 73.19 |
| NBA | ALL | 180-360 | 4 | 1 | -100.00 | 0.000 | 1.000 | 88.54 | -188.54 |
| NBA | ALL | 360+ | 4 | 2 | 76.47 | 1.000 | 0.100 | 76.97 | -0.57 |
| NBA | moneyline | 0-60 | 4 | 3 | 4.19 | 0.750 | 0.922 | 62.79 | -58.20 |
| NBA | moneyline | 60-180 | 6 | 2 | 38.41 | 0.833 | 0.452 | -37.15 | 75.85 |
| NBA | moneyline | 180-360 | 2 | 1 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
| NBA | moneyline | 360+ | 1 | 1 | 47.10 | 1.000 | 1.000 | 49.37 | -2.26 |
| NBA | spread | 0-60 | 4 | 3 | -5.73 | 0.500 | 0.943 | 90.46 | -96.19 |
| NBA | spread | 60-180 | 6 | 3 | -5.08 | 0.500 | 0.935 | -100.00 | 94.92 |
| NBA | spread | 360+ | 2 | 1 | 88.54 | 1.000 | 1.000 | 88.54 | 0.00 |
| NBA | total | 60-180 | 2 | 1 | -100.00 | 0.000 | 1.000 | 96.23 | -196.23 |
| NBA | total | 180-360 | 2 | 1 | -100.00 | 0.000 | 1.000 | 88.54 | -188.54 |
| NBA | total | 360+ | 1 | 1 | 81.42 | 1.000 | 1.000 | 81.42 | 0.00 |
| NHL | ALL | 0-60 | 8 | 3 | -47.52 | 0.250 | 0.510 | 29.26 | -76.90 |
| NHL | ALL | 60-180 | 1 | 1 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
| NHL | ALL | 180-360 | 6 | 2 | -60.19 | 0.167 | 0.458 | 36.60 | -96.92 |
| NHL | ALL | 360+ | 2 | 2 | -100.00 | 0.000 | 1.000 | 111.85 | -211.85 |
| NHL | moneyline | 0-60 | 5 | 3 | -16.39 | 0.400 | 0.852 | -100.00 | 50.08 |
| NHL | moneyline | 60-180 | 1 | 1 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
| NHL | moneyline | 180-360 | 4 | 2 | -40.19 | 0.250 | 0.620 | 106.46 | -146.94 |
| NHL | moneyline | 360+ | 2 | 2 | -100.00 | 0.000 | 1.000 | 111.85 | -211.85 |
| NHL | spread | 0-60 | 3 | 2 | -100.00 | 0.000 | 1.000 | -6.20 | -93.80 |
| NHL | spread | 180-360 | 2 | 1 | -100.00 | 0.000 | 1.000 | 188.60 | -288.60 |
| NFL | ALL | 0-60 | 2 | 1 | 96.23 | 1.000 | 1.000 | 96.23 | 0.00 |
| NFL | ALL | 180-360 | 4 | 1 | 67.57 | 1.000 | 1.000 | 21.82 | 45.66 |
| NFL | ALL | 360+ | 1 | 1 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
| NFL | moneyline | 180-360 | 2 | 1 | 48.23 | 1.000 | 1.000 | 49.37 | -1.13 |
| NFL | spread | 180-360 | 2 | 1 | 86.72 | 1.000 | 1.000 | -7.54 | 94.27 |
| NFL | spread | 360+ | 1 | 1 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
| NFL | total | 0-60 | 2 | 1 | 96.23 | 1.000 | 1.000 | 96.23 | 0.00 |
| NCAAB | ALL | 0-60 | 3 | 1 | 12.91 | 0.667 | 1.000 | 77.11 | -64.10 |
| NCAAB | ALL | 60-180 | 13 | 4 | -56.71 | 0.308 | 0.037 | -4.99 | -51.21 |
| NCAAB | ALL | 180-360 | 12 | 2 | -29.28 | 0.417 | 0.394 | -46.73 | 17.94 |
| NCAAB | ALL | 360+ | 5 | 4 | -36.30 | 0.400 | 0.536 | -35.28 | -0.53 |
| NCAAB | moneyline | 0-60 | 1 | 1 | 42.78 | 1.000 | 1.000 | 42.78 | 0.00 |
| NCAAB | moneyline | 60-180 | 9 | 4 | -37.41 | 0.444 | 0.125 | -26.46 | -10.27 |
| NCAAB | moneyline | 180-360 | 8 | 2 | -41.03 | 0.375 | 0.453 | -20.09 | -20.23 |
| NCAAB | moneyline | 360+ | 5 | 4 | -36.30 | 0.400 | 0.536 | -35.28 | -0.53 |
| NCAAB | spread | 0-60 | 1 | 1 | 96.23 | 1.000 | 1.000 | 96.23 | 0.00 |
| NCAAB | spread | 60-180 | 3 | 3 | -100.00 | 0.000 | 1.000 | -34.59 | -65.41 |
| NCAAB | spread | 180-360 | 3 | 1 | 25.69 | 0.667 | 1.000 | -100.00 | 125.69 |
| NCAAB | total | 0-60 | 1 | 1 | -100.00 | 0.000 | 1.000 | 92.31 | -192.31 |
| NCAAB | total | 60-180 | 1 | 1 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
| NCAAB | total | 180-360 | 1 | 1 | -100.00 | 0.000 | 1.000 | -100.00 | 0.00 |
- Cells with n>0 shown; full grid (including empty cells) is in the metrics JSON ledger. Every OOS cell tested (grid, primary, robustness, feature ROI cells) was compared to a price-matched placebo (no sharp move |delta|<X, ask within 2.5c); values shown are placebo ROI% and signal-minus-placebo diff in pp.

## Robustness: Circa / consensus sharp move and strict lag
- circa: n=75 dates=9 ROI=17.70% hit=0.573 p_used=0.485 train_n=24 train_ROI=-12.07%.
- cons: n=96 dates=10 ROI=-18.71% hit=0.479 p_used=0.124 train_n=32 train_ROI=18.97%.
- strict_lag0: n=56 dates=10 ROI=-30.74% hit=0.411 p_used=0.034 train_n=n/a train_ROI=n/a%.

## Feature discovery (>=2 new candidate variables from local box/games tables)
- `f_rest_edge`: selected-team rest days minus opponent rest days from local nba/nhl/nfl games tables (schedule/fatigue/physicality); back-to-back prior excluded by using only previous game dates strictly before slate date (coverage: 4956 rows, 55.3%).
- `f_rotation_conc`: prior-3-game top-3 player points share (rotation concentration / opportunity quality) from local nba_box_player_games and nhl_box_player_games; strictly prior games (shift 1, rolling 3) (coverage: 5306 rows, 59.2%).
- WF test `f_rest_edge`: test n=5074 dates=11 delta_Brier(feat-base)=0.00003 CI [-0.00008, 0.00022] p=0.7760; delta_logloss=0.00008 p=0.7082; signal ROI high=-21.66% (n=5), low=-41.94% (n=26).
- WF test `f_rotation_conc`: test n=5074 dates=11 delta_Brier(feat-base)=-0.00005 CI [-0.00015, 0.00008] p=0.3391; delta_logloss=-0.00013 p=0.2745; signal ROI high=-38.89% (n=21), low=-57.65% (n=13).

## Multiplicity (BH and Holm across every cell tested)
- Ledger cells tested: 994 (460 non-empty); BH q<=0.05: 0; Holm<=0.05: 0; positive-ROI cells with BH q<=0.05: 0 / Holm: 0.
- Primary cell ledger row: n=87, ROI=-23.17%, BH q=1.0000, Holm=1.0000.

## Frozen evaluator / blind recompute / artifacts / hygiene
- frozen_evaluator (primary OOS test, taker, flat-$1): n=87, ROI post fee=-0.2317, ROI pre fee=-0.2018, hit=0.4483, Brier=0.21598, logloss=0.62094, Brier skill vs market=-0.00937.
- blind_recompute: rc=0, result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, brier_skill_vs_market=-0.00937, n_recomputed=87; notes=['brier_skill_vs_market -0.00936945 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable'].
- Artifacts: `research/freebuff_runs/fbq847_env_pinnacle_circa_to_kalshi_lead_lag_game_lines.md`, `research/freebuff_runs/fbq847_env_pinnacle_circa_to_kalshi_lead_lag_game_lines.json`, `research/freebuff_runs/fbq847_env_pinnacle_circa_to_kalshi_lead_lag_game_lines.py`; OOS predictions CSV kept only if EDGE/DEPLOYABLE FIX (not kept for INCONCLUSIVE).
- Guardrails: translated_main_fair used=0; real Kalshi asks only; spread<=0.05; exact ceil taker fee; ET slate_date via America/New_York; Nov 28-29 excluded; no SQLite opened/written; no maker-ROI claim; no bets/RFQs/trading API calls; no secrets; no live processes touched; no git commit/push; intermediate prediction dumps deleted.

## Limitations
- Book_game_snapshots_dec only spans Dec 1-26 2026 with sparse per-event snapshots (6-22 per event) and ~547 distinct snapshot_ts; prior-season Pinnacle/Circa game-line snapshots are absent, so prior-season F1/F2 walk-forward is N/A.
- Only exact cross-book selections match: Kalshi spread ladders are win-by-over thresholds while Pinnacle/Circa quote one main spread line; integer book lines and underdog positive spreads do not match, so 2,240 of 21,631 matched tickers have an exact book selection (and 605 of 1,094 Kalshi events match a book event).
- Pinnacle/Circa snapshots are sparse and mostly unchanged between snapshots: only 3.7% of aligned side rows show |delta| >= 1pp, so stale-signal cell counts are small (selected threshold test n=87, 10 ET dates < 15-date EDGE gate).
- No maker-ROI claim: the maker fill simulator and the fbq404 shadow_sim input were not available locally (shadow sim data absent); taker real-ask ROI only.
- No DNP issue for game lines; no SGP/RFQ pricing used; no SQLite opened.
- Kalshi game/spread/total price moves were measured with the previous Kalshi snapshot nearest the previous book snapshot; ~5-10 minute snapshot misalignment can attenuate staleness detection.

