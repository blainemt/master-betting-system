# FBQ-815: EE all-sport boosters T3 - cross-sport live stoppage-window and stale-quote execution study

Research only. Paper only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder or live process touched, no SQLite opened or written. All new files are inside `research/freebuff_runs/`. Generated: 2026-12-27T12:57:18.046634+00:00Z

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`, `coverage_insufficient=True`).

## 0. Strongest counterargument first

- Live capture joins are sparse and quote age is structurally stale: the median live ladder quote age at snapshot time is 444.1 s over Dec 9-13, so only a small share of 85-98c cushion legs are both tight (spread<=0.06) and fresh (age<=180s); historical F1/F2 live folds have no live prices, NBA F1/F2 game-state PBP is absent, and live NFL/NHL price dates are far below the 15-date floor. Any positive pooled fee-adjusted taker ROI on repeated stale snapshot quotes is not an executable edge.
- **Fresh quotes are the minority in live capture.** Across Dec 9-13 joined_ladder snapshot attachments (NHL/NBA/NFL) the quote age is median 444.1 s, p90 3155.0 s; only 7.6% are <=60 s and 77.0% are >180 s. Cushion legs require both spread<=0.06 and age<=180 s to be executable; the executable share is 0.2312 over 105997 cushion band rows.
- **Dual-baseline and multiplicity gates fail before any ROI claim.** Live cushion ROI cells must beat Kalshi mid on Brier/log-loss and be BH-significant on both game- and date-clustered CIs. Global tests=486, BH q<=0.05 (gid/date)=79/87, Holm p<=0.05=0; live ROI pass cells=0, live-vs-mid pass=False, historical F1/F2-vs-B1 pass=True.
- **Coverage is thin where it matters.** Fixed-split live folds F1/F2 do not exist (live prices only Dec 2026); NBA F1/F2 game-state PBP is absent locally (worker reports INCONCLUSIVE); live quote ET dates by sport: {'nhl': 5, 'nba': 16, 'nfl': 1} (15-date gate: {'nhl': False, 'nba': True, 'nfl': False}). NFL live joined ladder has only 1 ET date, NHL 5, NBA 16 via candle grids.
- **Historical model-vs-B1 comparisons are pregame anchors, not live prices.** Positive dBrier at late checkpoints reflects in-game state information beating a pregame close, not an executable edge over a live quote.

## 1. Data, fixed split and guardrails

- **Live game state:** `research/live_game/capture/2026-12-*.jsonl` live_state_v1 snapshots read-only (rows=34714, by league={'nhl': 14606, 'nba': 15348, 'nfl': 4760}; ET dates={'nhl': ['2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-26'], 'nba': ['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'], 'nfl': ['2026-12-10', '2026-12-13', '2026-12-14', '2026-12-17', '2026-12-19', '2026-12-21', '2026-12-25', '2026-12-26']}). Fields used: fetched_at, start_utc, period, clock_sec, sec_remaining, scores, last_play_type, last_play_age_s, sb_situation.lastPlay.type, status/is_final. ET slate dates converted from UTC start_utc to America/New_York (never UTC slicing).
- **Joined ladder (Dec 9-13):** batches={'nhl': 653, 'nba': 560, 'nfl': 178} events={'nhl': 29, 'nba': 24, 'nfl': 12}; snapshot attachments by league={'nhl': 10281, 'nba': 8342, 'nfl': 3384}. Quote age = snapshot fetched_at minus last ladder batch_ts (join_ladder_v1 age_s, the same field whose median is ~400 s in coverage_ladder_latest.json). Batches carry yes/no bid/ask and rung lines. Unique legs=2050, cushion legs=1412.
- **NBA forward candle grids (Dec 10-26):** files=6, games=111, ET dates=15, rows by file=[('ladder_2026-12-15', 98912, 28), ('dec16_2026-12-16', 46464, 13), ('dec17_22_2026-12-22', 150260, 42), ('dec23_2026-12-23', 54814, 15), ('dec25_2026-12-25', 19006, 5), ('dec26_2026-12-26', 28582, 8)]. State at quote ts reconstructed as-of from ESPN summary PBP (`espn_summary/*.json.gz` or `data/raw/nba_v2/summary/*.json`), scoring 85-98c side rows with both YES/NO asks present; bid = 1 - opposite ask; y from grid verified against summary finals (mismatches=0). Unique legs=7266, cushion legs=4618. Forward grid quote age field is 0 by construction (1-min candles on 5-min grid; dec26_metrics candle age 97.4% zero).
- **Historical multi-season worker (Agent37 Tier 2):** fixed split F1 2023-24 -> 2024-25, F2 2023-24+2024-25 -> 2025-26, F3 frozen prior seasons -> 2026-27 YTD; Nov 28-29 excluded; zero train/test gid overlap. NBA F1/F2 INCONCLUSIVE (prior-season game-state PBP absent locally); F3 uses 2025-26 fit. Real-vig `B1_market_close` from Odds API `close_alts` (alternate_totals/alternate_spreads, two-sided de-vig, vig<=0.07, nbooks>=2, ask-p_market<=0.06).
- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p))/100`; real Kalshi asks only; spread<=0.06; age<=180 s for executable; translated_main_fair rows used=0 (audit {'rows': 949971, 'translated_main_fair_banned': 631421, 'used': 0, 'nba': 779307, 'nfl': 82076, 'nhl': 20302}); global F3 quote_time_log audit {'rows': 3125146, 'tickers': 69693, 'et_dates': 23, 'ts_min': '2026-12-03T06:18:05+00:00', 'ts_max': '2026-12-27T05:42:55+00:00'}; results.jsonl rows=31540; paid feeds unused; no maker-ROI claim (no maker ROI claim; shadow_quotes.db not opened); SQLite writes=0.

## 2. Live quote age, spread and rung depth by game state and stoppage type

Stoppage type: NBA timeout/foul_admin/period_break/dead_ball (last play age>=60s)/live_play; NHL stoppage/penalty/faceoff/period_break/dead_ball/live_play; NFL timeout/period_break/clock_stopped (same period, clock change<0.5s over >=10s gap)/live_play. One row per snapshot-market attachment (JL only; attachment n=15 stop rows).

| league | stoppage_type | n_att | games | dates | age_med_s | age_p90_s | share_age<=60 | share_age>180 | median_spread | rungs_mean | band_rungs_mean |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nba | dead_ball | 480 | 24 | 3 | 373.3 | 4093.3 | 0.087 | 0.769 | 0.0100 | 31.1 | 11.29 |
| nba | foul_admin | 2084 | 24 | 3 | 400.0 | 4314.4 | 0.080 | 0.740 | 0.0100 | 31.1 | 11.33 |
| nba | live_play | 2680 | 24 | 3 | 385.8 | 3546.4 | 0.079 | 0.741 | 0.0100 | 31.2 | 11.39 |
| nba | period_break | 1362 | 24 | 3 | 425.1 | 3315.3 | 0.074 | 0.773 | 0.0100 | 31.1 | 11.76 |
| nba | timeout | 1736 | 24 | 3 | 412.9 | 4447.8 | 0.078 | 0.781 | 0.0100 | 31.2 | 11.29 |
| nfl | clock_stopped | 586 | 12 | 1 | 682.5 | 2454.7 | 0.067 | 0.824 | 0.0100 | 21.3 | 7.27 |
| nfl | live_play | 1368 | 12 | 1 | 574.1 | 2540.9 | 0.067 | 0.787 | 0.0100 | 21.3 | 7.26 |
| nfl | period_break | 460 | 11 | 1 | 805.5 | 2002.7 | 0.035 | 0.861 | 0.0100 | 22.1 | 7.97 |
| nfl | timeout | 970 | 12 | 1 | 501.6 | 2768.5 | 0.038 | 0.813 | 0.0100 | 21.4 | 7.27 |
| nhl | dead_ball | 1878 | 29 | 5 | 441.6 | 2392.9 | 0.071 | 0.785 | 0.0100 | 8.5 | 2.87 |
| nhl | faceoff | 1881 | 29 | 5 | 433.0 | 2817.6 | 0.085 | 0.752 | 0.0100 | 8.5 | 2.93 |
| nhl | live_play | 1418 | 29 | 5 | 468.9 | 2593.4 | 0.069 | 0.789 | 0.0100 | 8.3 | 2.89 |
| nhl | penalty | 98 | 19 | 5 | 511.0 | 2030.4 | 0.112 | 0.745 | 0.0100 | 8.4 | 2.65 |
| nhl | period_break | 2595 | 28 | 5 | 392.7 | 3437.4 | 0.081 | 0.750 | 0.0100 | 8.5 | 3.13 |
| nhl | stoppage | 2411 | 29 | 5 | 501.4 | 2682.3 | 0.092 | 0.775 | 0.0100 | 8.4 | 2.95 |

| league | period | remaining_bucket | stoppage_type | n_att | age_med_s | share_age<=60 | median_spread | rungs_mean | band_rungs_mean |
|---|---|---|---|---|---|---|---|---|---|
| nba | Q1 | 0-25%_elapsed | dead_ball | 86 | 272.0 | 0.070 | 0.0100 | 31.0 | 12.47 |
| nba | Q1 | 0-25%_elapsed | foul_admin | 396 | 286.8 | 0.116 | 0.0100 | 31.0 | 12.57 |
| nba | Q1 | 0-25%_elapsed | live_play | 622 | 269.1 | 0.108 | 0.0100 | 31.0 | 12.67 |
| nba | Q1 | 0-25%_elapsed | period_break | 36 | 342.6 | 0.028 | 0.0100 | 31.0 | 12.17 |
| nba | Q1 | 0-25%_elapsed | timeout | 330 | 269.0 | 0.100 | 0.0100 | 31.0 | 12.82 |
| nba | Q1 | 25-50%_elapsed | period_break | 140 | 412.2 | 0.071 | 0.0100 | 31.0 | 12.17 |
| nba | Q2 | 25-50%_elapsed | dead_ball | 122 | 290.6 | 0.123 | 0.0100 | 31.1 | 12.08 |
| nba | Q2 | 25-50%_elapsed | foul_admin | 594 | 356.2 | 0.104 | 0.0100 | 31.0 | 12.05 |
| nba | Q2 | 25-50%_elapsed | live_play | 662 | 379.7 | 0.062 | 0.0100 | 31.0 | 12.05 |
| nba | Q2 | 25-50%_elapsed | period_break | 66 | 406.1 | 0.061 | 0.0100 | 31.0 | 12.17 |
| nba | Q2 | 25-50%_elapsed | timeout | 404 | 383.8 | 0.082 | 0.0100 | 31.0 | 12.14 |
| nba | Q2 | 50-75%_elapsed | period_break | 906 | 425.1 | 0.077 | 0.0100 | 31.1 | 11.94 |
| nba | Q3 | 50-75%_elapsed | dead_ball | 110 | 375.9 | 0.100 | 0.0100 | 31.1 | 11.42 |
| nba | Q3 | 50-75%_elapsed | foul_admin | 516 | 426.4 | 0.056 | 0.0100 | 31.1 | 11.12 |
| nba | Q3 | 50-75%_elapsed | live_play | 698 | 422.6 | 0.083 | 0.0100 | 31.1 | 11.14 |
| nba | Q3 | 50-75%_elapsed | period_break | 24 | 702.6 | 0.167 | 0.0100 | 31.4 | 10.04 |
| nba | Q3 | 50-75%_elapsed | timeout | 422 | 429.1 | 0.076 | 0.0100 | 31.1 | 11.26 |
| nba | Q3 | 75-100%_elapsed | period_break | 148 | 426.4 | 0.081 | 0.0100 | 31.3 | 10.97 |
| nba | Q4 | 75-100%_elapsed | dead_ball | 152 | 498.5 | 0.066 | 0.0100 | 31.2 | 9.92 |
| nba | Q4 | 75-100%_elapsed | foul_admin | 560 | 582.5 | 0.050 | 0.0100 | 31.4 | 9.95 |
| nba | Q4 | 75-100%_elapsed | live_play | 686 | 537.9 | 0.069 | 0.0100 | 31.5 | 9.83 |
| nba | Q4 | 75-100%_elapsed | period_break | 42 | 1989.0 | 0.000 | 0.0100 | 31.4 | 9.33 |
| nba | Q4 | 75-100%_elapsed | timeout | 564 | 625.3 | 0.066 | 0.0100 | 31.4 | 9.94 |
| nfl | OT | 75-100%_elapsed | live_play | 24 | 2426.8 | 0.000 | 0.0100 | 20.5 | 7.50 |
| nfl | Q1 | 0-25%_elapsed | live_play | 44 | 335.4 | 0.068 | 0.0100 | 22.0 | 7.50 |
| nfl | Q2 | 25-50%_elapsed | clock_stopped | 138 | 520.9 | 0.036 | 0.0100 | 22.7 | 8.09 |
| nfl | Q2 | 25-50%_elapsed | live_play | 232 | 611.5 | 0.060 | 0.0100 | 22.5 | 8.03 |
| nfl | Q2 | 25-50%_elapsed | timeout | 244 | 419.4 | 0.016 | 0.0100 | 22.6 | 8.03 |
| nfl | Q2 | 50-75%_elapsed | period_break | 368 | 855.2 | 0.033 | 0.0100 | 22.5 | 8.19 |
| nfl | Q3 | 50-75%_elapsed | clock_stopped | 138 | 351.9 | 0.130 | 0.0100 | 21.8 | 8.02 |
| nfl | Q3 | 50-75%_elapsed | live_play | 478 | 295.4 | 0.098 | 0.0100 | 21.7 | 7.98 |
| nfl | Q3 | 50-75%_elapsed | timeout | 258 | 254.2 | 0.097 | 0.0100 | 21.7 | 7.93 |
| nfl | Q3 | 75-100%_elapsed | period_break | 22 | 161.7 | 0.182 | 0.0100 | 20.6 | 7.09 |
| nfl | Q4 | 75-100%_elapsed | clock_stopped | 294 | 993.3 | 0.048 | 0.0100 | 20.3 | 6.51 |
| nfl | Q4 | 75-100%_elapsed | live_play | 590 | 1102.2 | 0.047 | 0.0100 | 20.5 | 6.34 |
| nfl | Q4 | 75-100%_elapsed | period_break | 60 | 326.4 | 0.000 | 0.0100 | 20.9 | 7.03 |
| nfl | Q4 | 75-100%_elapsed | timeout | 450 | 967.0 | 0.018 | 0.0100 | 20.5 | 6.46 |
| nhl | OT | 75-100%_elapsed | dead_ball | 36 | 216.1 | 0.111 | 0.0100 | 9.1 | 0.25 |
| nhl | OT | 75-100%_elapsed | faceoff | 28 | 212.7 | 0.143 | 0.0100 | 9.4 | 0.64 |
| nhl | OT | 75-100%_elapsed | period_break | 66 | 386.6 | 0.076 | 0.0100 | 9.1 | 0.94 |
| nhl | P1 | 0-25%_elapsed | dead_ball | 376 | 449.9 | 0.090 | 0.0100 | 7.5 | 3.01 |
| nhl | P1 | 0-25%_elapsed | faceoff | 445 | 457.5 | 0.090 | 0.0100 | 7.4 | 2.92 |
| nhl | P1 | 0-25%_elapsed | live_play | 306 | 525.1 | 0.065 | 0.0100 | 7.3 | 2.86 |
| nhl | P1 | 0-25%_elapsed | penalty | 24 | 1072.8 | 0.083 | 0.0100 | 7.2 | 2.67 |
| nhl | P1 | 0-25%_elapsed | period_break | 43 | 442.9 | 0.093 | 0.0100 | 6.6 | 2.33 |
| nhl | P1 | 0-25%_elapsed | stoppage | 501 | 573.7 | 0.098 | 0.0100 | 7.4 | 2.99 |
| nhl | P1 | 25-50%_elapsed | dead_ball | 166 | 266.5 | 0.120 | 0.0100 | 7.9 | 3.30 |
| nhl | P1 | 25-50%_elapsed | faceoff | 132 | 265.8 | 0.182 | 0.0100 | 8.2 | 3.33 |
| nhl | P1 | 25-50%_elapsed | live_play | 116 | 329.4 | 0.069 | 0.0100 | 7.8 | 3.16 |
| nhl | P1 | 25-50%_elapsed | period_break | 1008 | 284.9 | 0.097 | 0.0100 | 8.2 | 3.43 |
| nhl | P1 | 25-50%_elapsed | stoppage | 160 | 239.9 | 0.188 | 0.0100 | 8.1 | 3.42 |
| nhl | P2 | 25-50%_elapsed | dead_ball | 244 | 438.7 | 0.053 | 0.0100 | 8.5 | 3.39 |
| nhl | P2 | 25-50%_elapsed | faceoff | 294 | 395.8 | 0.088 | 0.0100 | 8.4 | 3.36 |
| nhl | P2 | 25-50%_elapsed | live_play | 268 | 431.1 | 0.075 | 0.0100 | 8.4 | 3.33 |
| nhl | P2 | 25-50%_elapsed | period_break | 150 | 257.3 | 0.133 | 0.0100 | 8.3 | 3.29 |
| nhl | P2 | 25-50%_elapsed | stoppage | 378 | 508.9 | 0.056 | 0.0100 | 8.4 | 3.38 |
| nhl | P2 | 50-75%_elapsed | dead_ball | 336 | 613.8 | 0.057 | 0.0100 | 8.7 | 3.42 |
| nhl | P2 | 50-75%_elapsed | faceoff | 338 | 604.9 | 0.056 | 0.0100 | 8.7 | 3.28 |
| nhl | P2 | 50-75%_elapsed | live_play | 220 | 398.1 | 0.073 | 0.0100 | 8.8 | 3.38 |
| nhl | P2 | 50-75%_elapsed | period_break | 1140 | 573.0 | 0.066 | 0.0100 | 8.8 | 3.09 |

## 3. Executability: spread<=0.06 and age<=180 s

| league | cushion_band_rows | executable_rows | share_executable | share_spread_le_0.06 | share_age_le_180s |
|---|---|---|---|---|---|
| ALL | 105997 | 24502 | 0.2312 | 0.9818 | 0.2356 |
| nhl | 22940 | 5380 | 0.2345 |  |  |
| nba | 65666 | 15915 | 0.2424 |  |  |
| nfl | 17391 | 3207 | 0.1844 |  |  |

## 4. Hit minus live ask: fresh (<=60 s) vs stale (>180 s) on 85-98c cushion legs

| league | agegroup | n | games | dates | hit | mean_ask | hit-ask | fee | ROI/$1 | P/L $ | stake $ | blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nhl | fresh | 1867 | 28 | 5 | 0.9314 | 0.9290 | 0.0025 | 0.0100 | -0.0081 | -14.08 | 1734.41 | 0.0686 |
| nhl | mid | 3513 | 28 | 5 | 0.9382 | 0.9299 | 0.0083 | 0.0100 | -0.0018 | -5.85 | 3266.72 | 0.0618 |
| nhl | stale | 16717 | 29 | 5 | 0.9543 | 0.9279 | 0.0264 | 0.0100 | 0.0177 | 274.82 | 15511.01 | 0.0457 |
| nhl | ALL | 22097 | 29 | 5 | 0.9498 | 0.9283 | 0.0215 | 0.0100 | 0.0124 | 254.89 | 20512.14 | 0.0502 |
| nba | fresh | 5178 | 24 | 3 | 0.9121 | 0.9316 | -0.0195 | 0.0100 | -0.0317 | -152.83 | 4824.05 | 0.0879 |
| nba | mid | 10737 | 24 | 3 | 0.9152 | 0.9317 | -0.0165 | 0.0100 | -0.0285 | -284.64 | 10003.27 | 0.0848 |
| nba | stale | 49299 | 24 | 3 | 0.9140 | 0.9313 | -0.0174 | 0.0100 | -0.0294 | -1349.55 | 45913.56 | 0.0860 |
| nba | ALL | 65214 | 24 | 3 | 0.9140 | 0.9314 | -0.0174 | 0.0100 | -0.0294 | -1787.02 | 60740.88 | 0.0860 |
| nfl | fresh | 903 | 12 | 1 | 0.9524 | 0.9339 | 0.0185 | 0.0100 | 0.0091 | 7.69 | 843.28 | 0.0476 |
| nfl | mid | 2304 | 12 | 1 | 0.9501 | 0.9336 | 0.0165 | 0.0100 | 0.0070 | 14.99 | 2150.97 | 0.0499 |
| nfl | stale | 13554 | 12 | 1 | 0.9729 | 0.9313 | 0.0416 | 0.0100 | 0.0339 | 428.54 | 12622.92 | 0.0271 |
| nfl | ALL | 16761 | 12 | 1 | 0.9687 | 0.9318 | 0.0369 | 0.0100 | 0.0289 | 451.22 | 15617.17 | 0.0313 |
| ALL | fresh | 7948 | 64 | 5 | 0.9212 | 0.9313 | -0.0100 | 0.0100 | -0.0215 | -159.22 | 7401.74 | 0.0788 |
| ALL | mid | 16554 | 64 | 5 | 0.9249 | 0.9316 | -0.0066 | 0.0100 | -0.0179 | -275.50 | 15420.96 | 0.0751 |
| ALL | stale | 79570 | 65 | 5 | 0.9325 | 0.9306 | 0.0019 | 0.0100 | -0.0087 | -646.19 | 74047.49 | 0.0675 |
| ALL | ALL | 104072 | 65 | 5 | 0.9304 | 0.9308 | -0.0004 | 0.0100 | -0.0112 | -1080.91 | 96870.19 | 0.0696 |

- Observation-level JL cushion legs with spread<=0.06; repeated snapshots per leg are clustered by gid and date in the formal tests. Fresh quotes (<=60 s) are fewer and show lower hit-ask than stale (>180 s) quotes in all three sports (for example NHL 0.0025 fresh vs 0.0264 stale), so this snapshot sample shows stale quotes doing better, not adverse selection. The NHL stale-minus-fresh dHitAsk=+0.024 passes the formal edge rule on both clusters/BH (q_gid=0.0067, q_date=0.0364) but dROI=+0.026 misses on date-clustered BH (q_date=0.0546), Holm=0 across 486 tests, and this is a diagnostic contrast, not an executable strategy. After exact fees both fresh and stale observations are near zero or negative ROI in NBA and pooled.

## 5. Booster accounting: unique cushion cells with vetoes and price-matched placebo

Unique legs = earliest quote in the 85-98c band per (game, market, ticker, side), so repeated snapshots do not multiply legs. Vetoes: unfiltered, veto_wide (spread<=0.06), veto_stale (age<=180 s), veto_base (spread<=0.06 and age<=180 s), veto_stoppage_stale (exclude stoppage-type not live_play when age>60 s). P/L and stake in dollars at 1 contract per leg; fee exact ceil per-order taker fee. Blowup = share of losing legs.

| panel | league | market | veto | n | games | dates | hit | mean_ask | hit-ask | fee | ROI/$1 | P/L $ | stake $ | blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| JL_unique | nhl | TOTAL | unfiltered | 124 | 29 | 5 | 0.9355 | 0.9085 | 0.0270 | 0.0100 | 0.0187 | 2.11 | 112.65 | 0.0645 |
| JL_unique | nhl | TOTAL | veto_wide | 113 | 29 | 5 | 0.9381 | 0.9047 | 0.0334 | 0.0100 | 0.0258 | 2.64 | 102.23 | 0.0619 |
| JL_unique | nhl | TOTAL | veto_stale | 114 | 28 | 5 | 0.9298 | 0.9078 | 0.0220 | 0.0100 | 0.0132 | 1.37 | 103.49 | 0.0702 |
| JL_unique | nhl | TOTAL | veto_base | 103 | 28 | 5 | 0.9320 | 0.9036 | 0.0284 | 0.0100 | 0.0204 | 1.90 | 93.07 | 0.0680 |
| JL_unique | nhl | TOTAL | veto_stoppage_stale | 118 | 29 | 5 | 0.9322 | 0.9078 | 0.0244 | 0.0100 | 0.0159 | 1.70 | 107.12 | 0.0678 |
| JL_unique | nhl | SPREAD | unfiltered | 170 | 29 | 5 | 0.9176 | 0.9196 | -0.0020 | 0.0100 | -0.0130 | -2.04 | 156.34 | 0.0824 |
| JL_unique | nhl | SPREAD | veto_wide | 158 | 29 | 5 | 0.9241 | 0.9182 | 0.0058 | 0.0100 | -0.0045 | -0.66 | 145.08 | 0.0759 |
| JL_unique | nhl | SPREAD | veto_stale | 159 | 28 | 5 | 0.9119 | 0.9211 | -0.0091 | 0.0100 | -0.0208 | -3.04 | 146.45 | 0.0881 |
| JL_unique | nhl | SPREAD | veto_base | 148 | 28 | 5 | 0.9189 | 0.9201 | -0.0011 | 0.0100 | -0.0121 | -1.65 | 136.17 | 0.0811 |
| JL_unique | nhl | SPREAD | veto_stoppage_stale | 159 | 29 | 5 | 0.9182 | 0.9212 | -0.0030 | 0.0100 | -0.0141 | -2.06 | 146.47 | 0.0818 |
| JL_unique | nba | TOTAL | unfiltered | 302 | 24 | 3 | 0.8874 | 0.8989 | -0.0115 | 0.0100 | -0.0239 | -6.49 | 271.47 | 0.1126 |
| JL_unique | nba | TOTAL | veto_wide | 293 | 24 | 3 | 0.8840 | 0.8992 | -0.0153 | 0.0100 | -0.0281 | -7.40 | 263.47 | 0.1160 |
| JL_unique | nba | TOTAL | veto_stale | 246 | 22 | 3 | 0.8821 | 0.8963 | -0.0142 | 0.0100 | -0.0270 | -5.96 | 220.50 | 0.1179 |
| JL_unique | nba | TOTAL | veto_base | 237 | 22 | 3 | 0.8776 | 0.8966 | -0.0190 | 0.0100 | -0.0323 | -6.87 | 212.50 | 0.1224 |
| JL_unique | nba | TOTAL | veto_stoppage_stale | 289 | 24 | 3 | 0.8824 | 0.8981 | -0.0157 | 0.0100 | -0.0286 | -7.43 | 259.54 | 0.1176 |
| JL_unique | nba | SPREAD | unfiltered | 559 | 24 | 3 | 0.8909 | 0.9142 | -0.0233 | 0.0100 | -0.0365 | -18.64 | 511.05 | 0.1091 |
| JL_unique | nba | SPREAD | veto_wide | 559 | 24 | 3 | 0.8909 | 0.9142 | -0.0233 | 0.0100 | -0.0365 | -18.64 | 511.05 | 0.1091 |
| JL_unique | nba | SPREAD | veto_stale | 396 | 23 | 3 | 0.8889 | 0.9058 | -0.0169 | 0.0100 | -0.0297 | -10.66 | 358.70 | 0.1111 |
| JL_unique | nba | SPREAD | veto_base | 396 | 23 | 3 | 0.8889 | 0.9058 | -0.0169 | 0.0100 | -0.0297 | -10.66 | 358.70 | 0.1111 |
| JL_unique | nba | SPREAD | veto_stoppage_stale | 526 | 24 | 3 | 0.8992 | 0.9135 | -0.0142 | 0.0100 | -0.0265 | -12.75 | 480.49 | 0.1008 |
| JL_unique | nfl | TOTAL | unfiltered | 74 | 12 | 1 | 0.8784 | 0.9159 | -0.0376 | 0.0100 | -0.0519 | -3.52 | 67.78 | 0.1216 |
| JL_unique | nfl | TOTAL | veto_wide | 69 | 12 | 1 | 0.8841 | 0.9138 | -0.0297 | 0.0100 | -0.0435 | -2.74 | 63.05 | 0.1159 |
| JL_unique | nfl | TOTAL | veto_stale | 74 | 12 | 1 | 0.8784 | 0.9159 | -0.0376 | 0.0100 | -0.0519 | -3.52 | 67.78 | 0.1216 |
| JL_unique | nfl | TOTAL | veto_base | 69 | 12 | 1 | 0.8841 | 0.9138 | -0.0297 | 0.0100 | -0.0435 | -2.74 | 63.05 | 0.1159 |
| JL_unique | nfl | TOTAL | veto_stoppage_stale | 51 | 11 | 1 | 0.9020 | 0.9061 | -0.0041 | 0.0100 | -0.0156 | -0.72 | 46.21 | 0.0980 |
| JL_unique | nfl | SPREAD | unfiltered | 183 | 12 | 1 | 0.9454 | 0.9183 | 0.0270 | 0.0100 | 0.0186 | 3.12 | 168.05 | 0.0546 |
| JL_unique | nfl | SPREAD | veto_wide | 170 | 12 | 1 | 0.9412 | 0.9185 | 0.0226 | 0.0100 | 0.0138 | 2.15 | 156.15 | 0.0588 |
| JL_unique | nfl | SPREAD | veto_stale | 183 | 12 | 1 | 0.9454 | 0.9183 | 0.0270 | 0.0100 | 0.0186 | 3.12 | 168.05 | 0.0546 |
| JL_unique | nfl | SPREAD | veto_base | 170 | 12 | 1 | 0.9412 | 0.9185 | 0.0226 | 0.0100 | 0.0138 | 2.15 | 156.15 | 0.0588 |
| JL_unique | nfl | SPREAD | veto_stoppage_stale | 129 | 12 | 1 | 0.9225 | 0.9120 | 0.0105 | 0.0100 | 0.0005 | 0.06 | 117.65 | 0.0775 |
| JL_unique | ALL | TOTAL | unfiltered | 500 | 65 | 5 | 0.8980 | 0.9038 | -0.0058 | 0.0100 | -0.0175 | -7.90 | 451.90 | 0.1020 |
| JL_unique | ALL | TOTAL | veto_wide | 475 | 65 | 5 | 0.8968 | 0.9026 | -0.0058 | 0.0100 | -0.0175 | -7.50 | 428.75 | 0.1032 |
| JL_unique | ALL | TOTAL | veto_stale | 434 | 62 | 5 | 0.8940 | 0.9027 | -0.0087 | 0.0100 | -0.0207 | -8.11 | 391.77 | 0.1060 |
| JL_unique | ALL | TOTAL | veto_base | 409 | 62 | 5 | 0.8924 | 0.9013 | -0.0089 | 0.0100 | -0.0209 | -7.71 | 368.62 | 0.1076 |
| JL_unique | ALL | TOTAL | veto_stoppage_stale | 458 | 64 | 5 | 0.8974 | 0.9015 | -0.0041 | 0.0100 | -0.0156 | -6.45 | 412.87 | 0.1026 |
| JL_unique | ALL | SPREAD | unfiltered | 912 | 65 | 5 | 0.9068 | 0.9161 | -0.0093 | 0.0100 | -0.0210 | -17.56 | 835.44 | 0.0932 |
| JL_unique | ALL | SPREAD | veto_wide | 887 | 65 | 5 | 0.9064 | 0.9158 | -0.0093 | 0.0100 | -0.0211 | -17.15 | 812.28 | 0.0936 |
| JL_unique | ALL | SPREAD | veto_stale | 738 | 63 | 5 | 0.9079 | 0.9122 | -0.0043 | 0.0100 | -0.0157 | -10.58 | 673.20 | 0.0921 |
| JL_unique | ALL | SPREAD | veto_base | 714 | 63 | 5 | 0.9076 | 0.9118 | -0.0042 | 0.0100 | -0.0156 | -10.16 | 651.02 | 0.0924 |
| JL_unique | ALL | SPREAD | veto_stoppage_stale | 814 | 65 | 5 | 0.9066 | 0.9148 | -0.0081 | 0.0100 | -0.0198 | -14.75 | 744.61 | 0.0934 |
| JL_unique | ALL | ALL | unfiltered | 1412 | 65 | 5 | 0.9037 | 0.9117 | -0.0080 | 0.0100 | -0.0198 | -25.46 | 1287.34 | 0.0963 |
| JL_unique | ALL | ALL | veto_wide | 1362 | 65 | 5 | 0.9031 | 0.9112 | -0.0081 | 0.0100 | -0.0199 | -24.65 | 1241.03 | 0.0969 |
| JL_unique | ALL | ALL | veto_stale | 1172 | 63 | 5 | 0.9027 | 0.9087 | -0.0059 | 0.0100 | -0.0175 | -18.69 | 1064.97 | 0.0973 |
| JL_unique | ALL | ALL | veto_base | 1123 | 63 | 5 | 0.9020 | 0.9080 | -0.0059 | 0.0100 | -0.0175 | -17.87 | 1019.64 | 0.0980 |
| JL_unique | ALL | ALL | veto_stoppage_stale | 1272 | 65 | 5 | 0.9033 | 0.9100 | -0.0067 | 0.0100 | -0.0183 | -21.20 | 1157.48 | 0.0967 |
| FWD_unique | nba | TOTAL | unfiltered | 1706 | 111 | 15 | 0.9009 | 0.8942 | 0.0067 | 0.0100 | -0.0037 | -5.63 | 1525.57 | 0.0991 |
| FWD_unique | nba | TOTAL | veto_wide | 1651 | 111 | 15 | 0.9031 | 0.8941 | 0.0090 | 0.0100 | -0.0012 | -1.71 | 1476.20 | 0.0969 |
| FWD_unique | nba | TOTAL | veto_stale | 1706 | 111 | 15 | 0.9009 | 0.8942 | 0.0067 | 0.0100 | -0.0037 | -5.63 | 1525.57 | 0.0991 |
| FWD_unique | nba | TOTAL | veto_base | 1651 | 111 | 15 | 0.9031 | 0.8941 | 0.0090 | 0.0100 | -0.0012 | -1.71 | 1476.20 | 0.0969 |
| FWD_unique | nba | TOTAL | veto_stoppage_stale | 1706 | 111 | 15 | 0.9009 | 0.8942 | 0.0067 | 0.0100 | -0.0037 | -5.63 | 1525.57 | 0.0991 |
| FWD_unique | nba | SPREAD | unfiltered | 2912 | 111 | 15 | 0.9148 | 0.9062 | 0.0087 | 0.0100 | -0.0015 | -3.84 | 2638.72 | 0.0852 |
| FWD_unique | nba | SPREAD | veto_wide | 2910 | 111 | 15 | 0.9148 | 0.9062 | 0.0086 | 0.0100 | -0.0015 | -4.04 | 2636.94 | 0.0852 |
| FWD_unique | nba | SPREAD | veto_stale | 2912 | 111 | 15 | 0.9148 | 0.9062 | 0.0087 | 0.0100 | -0.0015 | -3.84 | 2638.72 | 0.0852 |
| FWD_unique | nba | SPREAD | veto_base | 2910 | 111 | 15 | 0.9148 | 0.9062 | 0.0086 | 0.0100 | -0.0015 | -4.04 | 2636.94 | 0.0852 |
| FWD_unique | nba | SPREAD | veto_stoppage_stale | 2912 | 111 | 15 | 0.9148 | 0.9062 | 0.0087 | 0.0100 | -0.0015 | -3.84 | 2638.72 | 0.0852 |
| FWD_unique | ALL | TOTAL | unfiltered | 1706 | 111 | 15 | 0.9009 | 0.8942 | 0.0067 | 0.0100 | -0.0037 | -5.63 | 1525.57 | 0.0991 |
| FWD_unique | ALL | TOTAL | veto_wide | 1651 | 111 | 15 | 0.9031 | 0.8941 | 0.0090 | 0.0100 | -0.0012 | -1.71 | 1476.20 | 0.0969 |
| FWD_unique | ALL | TOTAL | veto_stale | 1706 | 111 | 15 | 0.9009 | 0.8942 | 0.0067 | 0.0100 | -0.0037 | -5.63 | 1525.57 | 0.0991 |
| FWD_unique | ALL | TOTAL | veto_base | 1651 | 111 | 15 | 0.9031 | 0.8941 | 0.0090 | 0.0100 | -0.0012 | -1.71 | 1476.20 | 0.0969 |
| FWD_unique | ALL | TOTAL | veto_stoppage_stale | 1706 | 111 | 15 | 0.9009 | 0.8942 | 0.0067 | 0.0100 | -0.0037 | -5.63 | 1525.57 | 0.0991 |
| FWD_unique | ALL | SPREAD | unfiltered | 2912 | 111 | 15 | 0.9148 | 0.9062 | 0.0087 | 0.0100 | -0.0015 | -3.84 | 2638.72 | 0.0852 |
| FWD_unique | ALL | SPREAD | veto_wide | 2910 | 111 | 15 | 0.9148 | 0.9062 | 0.0086 | 0.0100 | -0.0015 | -4.04 | 2636.94 | 0.0852 |
| FWD_unique | ALL | SPREAD | veto_stale | 2912 | 111 | 15 | 0.9148 | 0.9062 | 0.0087 | 0.0100 | -0.0015 | -3.84 | 2638.72 | 0.0852 |
| FWD_unique | ALL | SPREAD | veto_base | 2910 | 111 | 15 | 0.9148 | 0.9062 | 0.0086 | 0.0100 | -0.0015 | -4.04 | 2636.94 | 0.0852 |
| FWD_unique | ALL | SPREAD | veto_stoppage_stale | 2912 | 111 | 15 | 0.9148 | 0.9062 | 0.0087 | 0.0100 | -0.0015 | -3.84 | 2638.72 | 0.0852 |
| FWD_unique | ALL | ALL | unfiltered | 4618 | 111 | 15 | 0.9097 | 0.9018 | 0.0079 | 0.0100 | -0.0023 | -9.47 | 4164.29 | 0.0903 |
| FWD_unique | ALL | ALL | veto_wide | 4561 | 111 | 15 | 0.9105 | 0.9018 | 0.0087 | 0.0100 | -0.0014 | -5.75 | 4113.14 | 0.0895 |
| FWD_unique | ALL | ALL | veto_stale | 4618 | 111 | 15 | 0.9097 | 0.9018 | 0.0079 | 0.0100 | -0.0023 | -9.47 | 4164.29 | 0.0903 |
| FWD_unique | ALL | ALL | veto_base | 4561 | 111 | 15 | 0.9105 | 0.9018 | 0.0087 | 0.0100 | -0.0014 | -5.75 | 4113.14 | 0.0895 |
| FWD_unique | ALL | ALL | veto_stoppage_stale | 4618 | 111 | 15 | 0.9097 | 0.9018 | 0.0079 | 0.0100 | -0.0023 | -9.47 | 4164.29 | 0.0903 |

| panel | league | market | veto | kind | n | games | dates | hit | mean_ask | hit-ask | fee | ROI/$1 | P/L $ | stake $ | blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| JL_unique | nhl | ALL | unfiltered | placebo | 125 | 28 | 5 | 0.8560 | 0.9243 | -0.0683 | 0.0100 | -0.0847 | -9.79 | 115.54 | 0.1440 |
| JL_unique | nhl | ALL | veto_base | placebo | 102 | 27 | 5 | 0.8627 | 0.9246 | -0.0619 | 0.0100 | -0.0777 | -7.33 | 94.31 | 0.1373 |
| JL_unique | nhl | ALL | veto_stoppage_stale | placebo | 116 | 28 | 5 | 0.8621 | 0.9241 | -0.0621 | 0.0100 | -0.0780 | -8.36 | 107.20 | 0.1379 |
| JL_unique | nba | ALL | unfiltered | placebo | 393 | 24 | 3 | 0.9084 | 0.9035 | 0.0049 | 0.0100 | -0.0056 | -1.99 | 355.06 | 0.0916 |
| JL_unique | nba | ALL | veto_base | placebo | 307 | 23 | 3 | 0.9153 | 0.9006 | 0.0147 | 0.0100 | 0.0052 | 1.44 | 276.49 | 0.0847 |
| JL_unique | nba | ALL | veto_stoppage_stale | placebo | 381 | 24 | 3 | 0.9213 | 0.9035 | 0.0177 | 0.0100 | 0.0086 | 2.95 | 344.24 | 0.0787 |
| JL_unique | nfl | ALL | unfiltered | placebo | 120 | 12 | 1 | 0.9083 | 0.9137 | -0.0053 | 0.0100 | -0.0168 | -1.84 | 109.64 | 0.0917 |
| JL_unique | nfl | ALL | veto_base | placebo | 113 | 12 | 1 | 0.9204 | 0.9133 | 0.0071 | 0.0100 | -0.0032 | -0.33 | 103.20 | 0.0796 |
| JL_unique | nfl | ALL | veto_stoppage_stale | placebo | 98 | 12 | 1 | 0.8878 | 0.9093 | -0.0215 | 0.0100 | -0.0347 | -3.09 | 89.11 | 0.1122 |
| JL_unique | ALL | ALL | unfiltered | placebo | 638 | 64 | 5 | 0.8981 | 0.9095 | -0.0113 | 0.0100 | -0.0235 | -13.62 | 580.24 | 0.1019 |
| JL_unique | ALL | ALL | veto_base | placebo | 522 | 62 | 5 | 0.9061 | 0.9080 | -0.0019 | 0.0100 | -0.0131 | -6.22 | 474.00 | 0.0939 |
| JL_unique | ALL | ALL | veto_stoppage_stale | placebo | 595 | 64 | 5 | 0.9042 | 0.9085 | -0.0043 | 0.0100 | -0.0157 | -8.50 | 540.55 | 0.0958 |
| FWD_unique | nba | ALL | unfiltered | placebo | 2648 | 111 | 15 | 0.8931 | 0.8995 | -0.0064 | 0.0100 | -0.0182 | -43.39 | 2381.91 | 0.1069 |
| FWD_unique | nba | ALL | veto_base | placebo | 2565 | 111 | 15 | 0.8975 | 0.8992 | -0.0017 | 0.0100 | -0.0130 | -30.09 | 2306.44 | 0.1025 |
| FWD_unique | nba | ALL | veto_stoppage_stale | placebo | 2648 | 111 | 15 | 0.8931 | 0.8995 | -0.0064 | 0.0100 | -0.0182 | -43.39 | 2381.91 | 0.1069 |
| FWD_unique | ALL | ALL | unfiltered | placebo | 2648 | 111 | 15 | 0.8931 | 0.8995 | -0.0064 | 0.0100 | -0.0182 | -43.39 | 2381.91 | 0.1069 |
| FWD_unique | ALL | ALL | veto_base | placebo | 2565 | 111 | 15 | 0.8975 | 0.8992 | -0.0017 | 0.0100 | -0.0130 | -30.09 | 2306.44 | 0.1025 |
| FWD_unique | ALL | ALL | veto_stoppage_stale | placebo | 2648 | 111 | 15 | 0.8931 | 0.8995 | -0.0064 | 0.0100 | -0.0182 | -43.39 | 2381.91 | 0.1069 |

### Veto comparison: blowup with vs without each veto

| panel | league | veto | n_unveto | n_veto | blowup_unveto | blowup_veto | blowup_diff | ROI_unveto | ROI_veto |
|---|---|---|---|---|---|---|---|---|---|
| JL_unique | nhl | veto_wide | 294 | 271 | 0.0748 | 0.0701 | 0.0047 | 0.0003 | 0.0080 |
| JL_unique | nhl | veto_stale | 294 | 273 | 0.0748 | 0.0806 | -0.0058 | 0.0003 | -0.0067 |
| JL_unique | nhl | veto_base | 294 | 251 | 0.0748 | 0.0757 | -0.0009 | 0.0003 | 0.0011 |
| JL_unique | nhl | veto_stoppage_stale | 294 | 277 | 0.0748 | 0.0758 | -0.0010 | 0.0003 | -0.0014 |
| JL_unique | nba | veto_wide | 861 | 852 | 0.1103 | 0.1115 | -0.0012 | -0.0321 | -0.0336 |
| JL_unique | nba | veto_stale | 861 | 642 | 0.1103 | 0.1137 | -0.0034 | -0.0321 | -0.0287 |
| JL_unique | nba | veto_base | 861 | 633 | 0.1103 | 0.1153 | -0.0050 | -0.0321 | -0.0307 |
| JL_unique | nba | veto_stoppage_stale | 861 | 815 | 0.1103 | 0.1067 | 0.0036 | -0.0321 | -0.0273 |
| JL_unique | nfl | veto_wide | 257 | 239 | 0.0739 | 0.0753 | -0.0014 | -0.0017 | -0.0027 |
| JL_unique | nfl | veto_stale | 257 | 257 | 0.0739 | 0.0739 | 0.0000 | -0.0017 | -0.0017 |
| JL_unique | nfl | veto_base | 257 | 239 | 0.0739 | 0.0753 | -0.0014 | -0.0017 | -0.0027 |
| JL_unique | nfl | veto_stoppage_stale | 257 | 180 | 0.0739 | 0.0833 | -0.0094 | -0.0017 | -0.0040 |
| JL_unique | ALL | veto_wide | 1412 | 1362 | 0.0963 | 0.0969 | -0.0006 | -0.0198 | -0.0199 |
| JL_unique | ALL | veto_stale | 1412 | 1172 | 0.0963 | 0.0973 | -0.0010 | -0.0198 | -0.0175 |
| JL_unique | ALL | veto_base | 1412 | 1123 | 0.0963 | 0.0980 | -0.0016 | -0.0198 | -0.0175 |
| JL_unique | ALL | veto_stoppage_stale | 1412 | 1272 | 0.0963 | 0.0967 | -0.0004 | -0.0198 | -0.0183 |
| FWD_unique | nba | veto_wide | 4618 | 4561 | 0.0903 | 0.0895 | 0.0008 | -0.0023 | -0.0014 |
| FWD_unique | nba | veto_stale | 4618 | 4618 | 0.0903 | 0.0903 | 0.0000 | -0.0023 | -0.0023 |
| FWD_unique | nba | veto_base | 4618 | 4561 | 0.0903 | 0.0895 | 0.0008 | -0.0023 | -0.0014 |
| FWD_unique | nba | veto_stoppage_stale | 4618 | 4618 | 0.0903 | 0.0903 | 0.0000 | -0.0023 | -0.0023 |
| FWD_unique | ALL | veto_wide | 4618 | 4561 | 0.0903 | 0.0895 | 0.0008 | -0.0023 | -0.0014 |
| FWD_unique | ALL | veto_stale | 4618 | 4618 | 0.0903 | 0.0903 | 0.0000 | -0.0023 | -0.0023 |
| FWD_unique | ALL | veto_base | 4618 | 4561 | 0.0903 | 0.0895 | 0.0008 | -0.0023 | -0.0014 |
| FWD_unique | ALL | veto_stoppage_stale | 4618 | 4618 | 0.0903 | 0.0903 | 0.0000 | -0.0023 | -0.0023 |

## 6. Within-Dec chronological split (cut 2026-12-18; early <= Dec 17, late >= Dec 18)

| panel | period | slice | n | games | dates | hit | mean_ask | hit-ask | ROI/$1 | blowup |
|---|---|---|---|---|---|---|---|---|---|---|
| JL_unique | early_le_2026-12-17 | unfiltered | 1412 | 65 | 5 | 0.9037 | 0.9117 | -0.0080 | -0.0198 | 0.0963 |
| JL_unique | early_le_2026-12-17 | base | 1123 | 63 | 5 | 0.9020 | 0.9080 | -0.0059 | -0.0175 | 0.0980 |
| JL_unique | early_le_2026-12-17 | fresh | 953 | 63 | 5 | 0.9035 | 0.9047 | -0.0012 | -0.0124 | 0.0965 |
| JL_unique | early_le_2026-12-17 | stale | 0 | 0 | 0 | NA | NA | NA | NA | NA |
| FWD_unique | early_le_2026-12-17 | unfiltered | 1800 | 44 | 7 | 0.9061 | 0.9016 | 0.0045 | -0.0061 | 0.0939 |
| FWD_unique | early_le_2026-12-17 | base | 1782 | 44 | 7 | 0.9063 | 0.9017 | 0.0046 | -0.0060 | 0.0937 |
| FWD_unique | early_le_2026-12-17 | fresh | 1782 | 44 | 7 | 0.9063 | 0.9017 | 0.0046 | -0.0060 | 0.0937 |
| FWD_unique | early_le_2026-12-17 | stale | 0 | 0 | 0 | NA | NA | NA | NA | NA |
| FWD_unique | late_ge_2026-12-18 | unfiltered | 2818 | 67 | 8 | 0.9120 | 0.9018 | 0.0102 | 0.0002 | 0.0880 |
| FWD_unique | late_ge_2026-12-18 | base | 2779 | 67 | 8 | 0.9133 | 0.9019 | 0.0114 | 0.0015 | 0.0867 |
| FWD_unique | late_ge_2026-12-18 | fresh | 2779 | 67 | 8 | 0.9133 | 0.9019 | 0.0114 | 0.0015 | 0.0867 |
| FWD_unique | late_ge_2026-12-18 | stale | 0 | 0 | 0 | NA | NA | NA | NA | NA |

- Chronological split coverage: early+late live cushion legs exist for NBA (forward grid) and JL; however late-date NHL/NFL samples are thin to absent and the 15-date per-sport gate fails for NHL/NFL, so within-Dec generalization is INCONCLUSIVE for the fresh/stale execution mechanism.

## 7. Historical OOS F1/F2/F3: frozen state model vs real-vig B1_market_close

dBrier = Brier(B1) - Brier(model); positive means model beats B1. B1 is a pregame real-vig closing alternate ladder consensus, not a live price. Training folds fit ridge logistic (L2=20) on base state features; zero gid overlap; Nov 28-29 excluded.

| sport | fold | market | n_b1 | Brier_model | Brier_B1 | dBrier(B1-model) | LogLoss_model |
|---|---|---|---|---|---|---|---|
| nba | F3 | SPREAD | 4999 | 0.0350 | 0.1130 | 0.0779 | 0.1350 |
| nba | F3 | TOTAL | 948 | 0.2618 | 0.1655 | -0.0963 | 0.7167 |
| nfl | F1 | SPREAD | 6976 | 0.0807 | 0.1618 | 0.0811 | 0.2758 |
| nfl | F1 | TOTAL | 2924 | 0.2572 | 0.2098 | -0.0474 | 0.7074 |
| nfl | F2 | SPREAD | 9244 | 0.0658 | 0.1318 | 0.0660 | 0.2339 |
| nfl | F2 | TOTAL | 4685 | 0.2348 | 0.1800 | -0.0548 | 0.6563 |
| nfl | F3 | SPREAD | 6903 | 0.0713 | 0.1294 | 0.0581 | 0.2509 |
| nfl | F3 | TOTAL | 3432 | 0.2364 | 0.1744 | -0.0620 | 0.6603 |
| nhl | F1 | SPREAD | 20059 | 0.0746 | 0.1157 | 0.0410 | 0.2533 |
| nhl | F1 | TOTAL | 14875 | 0.2212 | 0.2249 | 0.0036 | 0.6256 |
| nhl | F2 | SPREAD | 20527 | 0.0638 | 0.0954 | 0.0316 | 0.2219 |
| nhl | F2 | TOTAL | 13894 | 0.2201 | 0.2069 | -0.0132 | 0.6230 |
| nhl | F3 | SPREAD | 7601 | 0.0631 | 0.0951 | 0.0320 | 0.2202 |
| nhl | F3 | TOTAL | 5040 | 0.2352 | 0.1905 | -0.0447 | 0.6582 |

- NBA F1/F2 are INCONCLUSIVE by the fixed split: prior-season game-state PBP is absent locally; NBA F3 (2025-26 fit -> 2026-27) is reported above with real-vig closes. Historical folds have no live prices, so they are an outcome-only/B1-anchor evaluation, not a live executable ROI claim.

### New candidate variables (strictly-prior PBP/box; walk-forward OOS; BH/Holm global)

| sport | variable | definition |
|---|---|---|
| nhl | pace_ratio5 | last-5-min shot-attempt pace / game-average pace |
| nhl | sog5_per_cushion | last-5-min shots on goal per goal of cushion |
| nhl | pp_against_lead_x_late | power play against cushion team x late-game indicator |
| nfl | lead_timeouts_x_late | leading team timeouts remaining x late-game indicator |
| nfl | last_play_stoppage_x_late | stoppage-type last play (timeout/quarter-end/2MIN) x late |
| nfl | play_rate_dev_x_late | plays-per-minute pacing deviation x late |
| nba | foul_tail_pressure | foul intensity + bonus + recent FTA in last 120s |
| nba | rotation_sub_rate | substitutions per 12 elapsed minutes |
| nba | turnover_pressure | turnovers per possession estimate |

| sport | fold | market | variable | n | dBrier(add-base) | CI_gid | CI_date | p_gid | BH_q_gid |
|---|---|---|---|---|---|---|---|---|---|
| nhl | F1 | TOTAL | pace_ratio5 | 31152 | 0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.10695 | 0.47251 |
| nhl | F1 | TOTAL | sog5_per_cushion | 31152 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.59320 | 1.00000 |
| nhl | F1 | TOTAL | pp_against_lead_x_late | 31152 | -0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.69815 | 1.00000 |
| nhl | F1 | SPREAD | pace_ratio5 | 35837 | -0.00002 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.95752 | 1.00000 |
| nhl | F1 | SPREAD | sog5_per_cushion | 35837 | -0.00002 | [-0.0000, +0.0000] | [-0.0001, +0.0000] | 0.89455 | 1.00000 |
| nhl | F1 | SPREAD | pp_against_lead_x_late | 35837 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.62119 | 1.00000 |
| nhl | F2 | TOTAL | pace_ratio5 | 30864 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.55222 | 1.00000 |
| nhl | F2 | TOTAL | sog5_per_cushion | 30864 | 0.00001 | [+0.0000, +0.0000] | [+0.0000, +0.0000] | 0.01599 | 0.09037 |
| nhl | F2 | TOTAL | pp_against_lead_x_late | 30864 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.69315 | 1.00000 |
| nhl | F2 | SPREAD | pace_ratio5 | 35710 | 0.00002 | [+0.0000, +0.0000] | [+0.0000, +0.0000] | 0.01649 | 0.09213 |
| nhl | F2 | SPREAD | sog5_per_cushion | 35710 | 0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.49375 | 1.00000 |
| nhl | F2 | SPREAD | pp_against_lead_x_late | 35710 | 0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.17791 | 0.73867 |
| nhl | F3 | TOTAL | pace_ratio5 | 10656 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.59870 | 1.00000 |
| nhl | F3 | TOTAL | sog5_per_cushion | 10656 | -0.00000 | [-0.0000, -0.0000] | [-0.0000, -0.0000] | 0.98251 | 1.00000 |
| nhl | F3 | TOTAL | pp_against_lead_x_late | 10656 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.50125 | 1.00000 |
| nhl | F3 | SPREAD | pace_ratio5 | 12235 | 0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.34983 | 1.00000 |
| nhl | F3 | SPREAD | sog5_per_cushion | 12235 | 0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.31734 | 0.99487 |
| nhl | F3 | SPREAD | pp_against_lead_x_late | 12235 | 0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.24288 | 0.88751 |
| nfl | F1 | TOTAL | lead_timeouts_x_late | 10116 | -0.00001 | [-0.0000, -0.0000] | [-0.0000, -0.0000] | 0.99650 | 1.00000 |
| nfl | F1 | TOTAL | last_play_stoppage_x_late | 10116 | 0.00001 | [+0.0000, +0.0000] | [-0.0000, +0.0000] | 0.02199 | 0.11491 |
| nfl | F1 | TOTAL | play_rate_dev_x_late | 10116 | 0.00000 | [+0.0000, +0.0000] | [-0.0000, +0.0000] | 0.01349 | 0.07715 |
| nfl | F1 | SPREAD | lead_timeouts_x_late | 10610 | -0.00002 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | 0.90505 | 1.00000 |
| nfl | F1 | SPREAD | last_play_stoppage_x_late | 10610 | -0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.64268 | 1.00000 |
| nfl | F1 | SPREAD | play_rate_dev_x_late | 10610 | -0.00005 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | 0.88706 | 1.00000 |
| nfl | F2 | TOTAL | lead_timeouts_x_late | 10224 | 0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.19040 | 0.74626 |
| nfl | F2 | TOTAL | last_play_stoppage_x_late | 10224 | 0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.25787 | 0.90089 |
| nfl | F2 | TOTAL | play_rate_dev_x_late | 10224 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.83158 | 1.00000 |
| nfl | F2 | SPREAD | lead_timeouts_x_late | 10730 | -0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.73313 | 1.00000 |
| nfl | F2 | SPREAD | last_play_stoppage_x_late | 10730 | 0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.11394 | 0.49889 |
| nfl | F2 | SPREAD | play_rate_dev_x_late | 10730 | -0.00002 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | 0.89355 | 1.00000 |
| nfl | F3 | TOTAL | lead_timeouts_x_late | 7704 | 0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.13993 | 0.60182 |
| nfl | F3 | TOTAL | last_play_stoppage_x_late | 7704 | 0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.19040 | 0.74626 |
| nfl | F3 | TOTAL | play_rate_dev_x_late | 7704 | -0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.94003 | 1.00000 |
| nfl | F3 | SPREAD | lead_timeouts_x_late | 8002 | -0.00002 | [-0.0000, +0.0000] | [-0.0000, -0.0000] | 0.97251 | 1.00000 |
| nfl | F3 | SPREAD | last_play_stoppage_x_late | 8002 | -0.00002 | [-0.0000, +0.0000] | [-0.0000, -0.0000] | 0.97351 | 1.00000 |
| nfl | F3 | SPREAD | play_rate_dev_x_late | 8002 | -0.00003 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | 0.92404 | 1.00000 |
| nba | F3 | TOTAL | foul_tail_pressure | 11008 | -0.00001 | [-0.0000, -0.0000] | [-0.0000, -0.0000] | 0.98251 | 1.00000 |
| nba | F3 | TOTAL | rotation_sub_rate | 11008 | -0.00002 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.89055 | 1.00000 |
| nba | F3 | TOTAL | turnover_pressure | 11008 | 0.00001 | [+0.0000, +0.0000] | [+0.0000, +0.0000] | 0.00200 | 0.01295 |
| nba | F3 | SPREAD | foul_tail_pressure | 9282 | -0.00004 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | 0.84358 | 1.00000 |
| nba | F3 | SPREAD | rotation_sub_rate | 9282 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.55372 | 1.00000 |
| nba | F3 | SPREAD | turnover_pressure | 9282 | 0.00003 | [-0.0000, +0.0001] | [-0.0000, +0.0001] | 0.07246 | 0.33540 |
| nba | WF2526 | TOTAL | foul_tail_pressure | 16352 | 0.00003 | [+0.0000, +0.0001] | [-0.0000, +0.0001] | 0.01699 | 0.09384 |
| nba | WF2526 | TOTAL | rotation_sub_rate | 16352 | 0.00003 | [+0.0000, +0.0001] | [-0.0000, +0.0001] | 0.02249 | 0.11505 |
| nba | WF2526 | TOTAL | turnover_pressure | 16352 | -0.00000 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | 0.80110 | 1.00000 |
| nba | WF2526 | SPREAD | foul_tail_pressure | 13925 | -0.00007 | [-0.0002, +0.0000] | [-0.0002, +0.0000] | 0.91404 | 1.00000 |
| nba | WF2526 | SPREAD | rotation_sub_rate | 13925 | -0.00006 | [-0.0001, +0.0000] | [-0.0002, +0.0000] | 0.94703 | 1.00000 |
| nba | WF2526 | SPREAD | turnover_pressure | 13925 | -0.00002 | [-0.0001, +0.0000] | [-0.0001, +0.0000] | 0.76962 | 1.00000 |

## 8. F3 live score vs Kalshi mid and parent model benchmark

| panel | league | market | model | n | games | dates | hit | mean_mid | mean_model | Brier_mid | Brier_model | dBrier(mid-model) | CI_gid | BH_q_gid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| JL_unique | nhl | TOTAL | p_model_frozen | 33 | 17 | 5 | 0.9394 | 0.9018 | 0.9504 | 0.05578 | 0.05615 | -0.00037 | [-0.0181, +0.0107] | NA |
| JL_unique | nhl | SPREAD | p_model_frozen | 35 | 17 | 4 | 0.9143 | 0.9164 | 0.9025 | 0.07659 | 0.08530 | -0.00871 | [-0.0170, -0.0006] | NA |
| JL_unique | nhl | ALL | p_model_frozen | 68 | 23 | 5 | 0.9265 | 0.9093 | 0.9257 | 0.06649 | 0.07115 | -0.00466 | [-0.0146, +0.0034] | NA |
| JL_unique | nba | TOTAL | p_model_frozen | 43 | 12 | 3 | 0.9302 | 0.8810 | 0.5806 | 0.06450 | 0.18691 | -0.12241 | [-0.1693, -0.0369] | NA |
| JL_unique | nba | SPREAD | p_model_frozen | 67 | 16 | 3 | 0.9552 | 0.8976 | 0.9427 | 0.04355 | 0.04584 | -0.00229 | [-0.0210, +0.0076] | NA |
| JL_unique | nba | ALL | p_model_frozen | 110 | 17 | 3 | 0.9455 | 0.8911 | 0.8012 | 0.05174 | 0.10098 | -0.04925 | [-0.0764, -0.0128] | NA |
| JL_unique | nfl | TOTAL | p_model_frozen | 46 | 10 | 1 | 0.8913 | 0.9060 | 0.9021 | 0.09778 | 0.09554 | 0.00224 | [-0.0054, +0.0105] | NA |
| JL_unique | nfl | SPREAD | p_model_frozen | 132 | 10 | 1 | 0.9848 | 0.9121 | 0.9086 | 0.02049 | 0.02439 | -0.00390 | [-0.0094, +0.0002] | NA |
| JL_unique | nfl | ALL | p_model_frozen | 178 | 10 | 1 | 0.9607 | 0.9105 | 0.9069 | 0.04046 | 0.04278 | -0.00232 | [-0.0079, +0.0026] | NA |
| JL_unique | ALL | TOTAL | p_model_frozen | 122 | 39 | 5 | 0.9180 | 0.8961 | 0.8019 | 0.07469 | 0.11709 | -0.04240 | [-0.0762, -0.0048] | NA |
| JL_unique | ALL | SPREAD | p_model_frozen | 234 | 43 | 5 | 0.9658 | 0.9086 | 0.9175 | 0.03548 | 0.03964 | -0.00416 | [-0.0109, +0.0004] | NA |
| JL_unique | ALL | ALL | p_model_frozen | 356 | 50 | 5 | 0.9494 | 0.9043 | 0.8779 | 0.04892 | 0.06618 | -0.01726 | [-0.0313, -0.0051] | NA |
| FWD_unique | nba | TOTAL | p_parent | 1651 | 111 | 15 | 0.9031 | 0.8855 | 0.7502 | 0.08730 | 0.15237 | -0.06506 | [-0.0808, -0.0478] | NA |
| FWD_unique | nba | TOTAL | p_model_frozen | 302 | 75 | 14 | 0.9040 | 0.8782 | 0.5837 | 0.08796 | 0.19033 | -0.10237 | [-0.1363, -0.0616] | NA |
| FWD_unique | nba | SPREAD | p_parent | 2910 | 111 | 15 | 0.9148 | 0.9006 | 0.9072 | 0.07702 | 0.07821 | -0.00118 | [-0.0036, +0.0015] | NA |
| FWD_unique | nba | SPREAD | p_model_frozen | 546 | 102 | 15 | 0.9267 | 0.8894 | 0.9328 | 0.06914 | 0.06474 | 0.00440 | [+0.0007, +0.0075] | NA |
| FWD_unique | nba | ALL | p_parent | 4561 | 111 | 15 | 0.9105 | 0.8951 | 0.8504 | 0.08074 | 0.10505 | -0.02431 | [-0.0313, -0.0170] | NA |
| FWD_unique | nba | ALL | p_model_frozen | 848 | 109 | 15 | 0.9186 | 0.8854 | 0.8085 | 0.07584 | 0.10946 | -0.03362 | [-0.0462, -0.0186] | NA |
| FWD_unique | ALL | TOTAL | p_parent | 1651 | 111 | 15 | 0.9031 | 0.8855 | 0.7502 | 0.08730 | 0.15237 | -0.06506 | [-0.0808, -0.0478] | NA |
| FWD_unique | ALL | TOTAL | p_model_frozen | 302 | 75 | 14 | 0.9040 | 0.8782 | 0.5837 | 0.08796 | 0.19033 | -0.10237 | [-0.1363, -0.0616] | NA |
| FWD_unique | ALL | SPREAD | p_parent | 2910 | 111 | 15 | 0.9148 | 0.9006 | 0.9072 | 0.07702 | 0.07821 | -0.00118 | [-0.0036, +0.0015] | NA |
| FWD_unique | ALL | SPREAD | p_model_frozen | 546 | 102 | 15 | 0.9267 | 0.8894 | 0.9328 | 0.06914 | 0.06474 | 0.00440 | [+0.0007, +0.0075] | NA |
| FWD_unique | ALL | ALL | p_parent | 4561 | 111 | 15 | 0.9105 | 0.8951 | 0.8504 | 0.08074 | 0.10505 | -0.02431 | [-0.0313, -0.0170] | NA |
| FWD_unique | ALL | ALL | p_model_frozen | 848 | 109 | 15 | 0.9186 | 0.8854 | 0.8085 | 0.07584 | 0.10946 | -0.03362 | [-0.0462, -0.0186] | NA |

- Parent study benchmark: FBQ-810 (NBA live cushion, KCYN total/spread 85-98c, ask 0.9387, ROI +0.0197 unfiltered pooled unique) and FBQ-812/813 (NHL/NFL live cushions) all finished INCONCLUSIVE; here the parent `clock_emp_v1` forward model (`p_parent`) is compared against Kalshi mid on the same live rows and also fails to beat mid on Brier in the 85-98c cushion band (selection is price information absent from a state-only model).

## 9. Formal tests, gates and frozen evaluator

- Global multiplicity: total tests=486 (hist=228, live=258); BH q<=0.05 gid/date=79/87; Holm p<=0.05 gid/date=0/0; edge-rule pass (est>0, both CI lower>0, BH q<=0.05 both, n>=50)=75.
| family | tests | BH_q_gid<=0.05 | BH_q_date<=0.05 | Holm_gid<=0.05 | edge_rule_pass |
|---|---|---|---|---|---|
| FBQ815_HIST_VS_B1 | 132 | 72 | 73 | 0 | 72 |
| FBQ815_FEATURE_DISCOVERY | 96 | 2 | 3 | 0 | 2 |
| FBQ815_F3_LIVE_ROI | 114 | 1 | 0 | 0 | 0 |
| FBQ815_F3_LIVE_ROI_OBS | 24 | 1 | 0 | 0 | 0 |
| FBQ815_F3_PLACEBO_DIFF | 34 | 0 | 6 | 0 | 0 |
| FBQ815_F3_FRESH_VS_STALE | 8 | 2 | 3 | 0 | 1 |
| FBQ815_VETO_BLOWUP | 54 | 2 | 2 | 0 | 0 |
| FBQ815_LIVE_VS_MID | 48 | 0 | 0 | 0 | 0 |

- Pass/Fail Gate: EDGE requires live taker ROI>0 with game- and date-clustered 95% CI lower>0 and BH q<=0.05, n>=50, AND beating both B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss. Here live_roi_pass_cells=0, live_vs_mid_pass=False, hist_vs_b1_f12_pass=True, veto_blowup_pass=0. Coverage_insufficient=True (NBA F1/F2 missing, 15-date live quote gate by sport={'nhl': False, 'nba': True, 'nfl': False}), so verdict=INCONCLUSIVE.

- Frozen evaluator: ran=True, n=4561, games=111, dates=15, returncode=0, metrics={'n': 4561, 'n_priced': 4561, 'hit_rate': 0.9105459329094496, 'roi_pre_fee': 0.01017645878477731, 'roi_post_fee': -0.0011176353925535414, 'p_value_roi_post_fee_le0': 0.5347326336831584, 'brier_model': 0.10505057748051896, 'brier_market': 0.08059508879631659, 'brier_skill_vs_market': -0.3034364630580326, 'log_loss': 0.3509915981542251, 'pnl_post_fee_usd': -5.1551714826306885, 'fees_total_usd': 51.56999999999999}; blind_recompute result=REPRO_OK_NO_EDGE rc=0, promotion_edge=FAIL.

## 10. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.py`; worker: `research/freebuff_runs/fbq815_hist_worker.py` (ran on Agent37 Tier 2, 3 jobs: nhl/nfl/nba, all succeeded).
- Metrics JSON: `research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution.json`; OOS predictions: `research/freebuff_runs/fbq815_ee_t3_cross_sport_live_stoppage_stale_quote_execution_preds.csv` (historical test-fold rows + live unique band legs with p_model/p_market_or_b1/kalshi_mid/ask/outcome/date/gid/fold).
- No existing git-tracked report was overwritten; no bets/RFQs/API calls; no secrets; no recorder/live process touched; no SQLite opened; paid feeds unused. Intermediate Agent37 staging tarballs, worker prediction gz dumps and work files are deleted after the run (non-winner disk hygiene).
