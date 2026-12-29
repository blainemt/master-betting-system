# FBQ-346: Hidden Lock Detector #3 — Confirmed Goalie, Starting Lineup & Late Rest-Status Shocks in 35-65c Legs

**Generated:** 2026-12-23T22:02:02+00:00 UTC  
**Band:** 0.35–0.65 ask  
**Spread filter:** primary `bid_ask_spread <= 0.05`; sensitivity `<= 0.06`  
**Fees:** taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`  
**Bootstrap:** B=1000, game- and date-clustered 95% CIs; BH + Holm over full cell family

## Verdict

**NO EDGE** — `EDGE=False`, `DEPLOYABLE_FIX=False`.

- No mechanism met the EDGE gate (positive post-fee OOS ROI with date-clustered 95% CI > 0 in BOTH F1 and F2, BH q ≤ 0.05, and non-negative Dec-2026 real-ask ROI).
- No mechanism met the DEPLOYABLE FIX gate (replicated OOS Brier/CLV improvement on confirmed shock games across F1 and F2).
- NFL surprise-inactive mechanism: **BLOCKED_DATA** (no pregame inactive feed in allowed sources).
- Historical asks are sportsbook implied-probability proxies; only Dec-2026 forward rows are real Kalshi asks with a bid/ask spread.
- Nominal but non-replicated / non-significant cells: `HIST_NHL_F3_trig_opp_backup_weak` realized−ask=+1.0pp p=0.001 BH q=0.067.

## Data & Guardrail Audit

| Item | Value |
|---|---|
| `data/lineups.db` mtime (UTC) | 2026-12-16T04:27:18+00:00 |
| `data/lineups.db` opened? | False — NOT opened (hard limit: only data/odds_hist.db may be opened, mode=ro). |
| Data Guardian FRESHNESS mtime (UTC) | 2026-12-23T14:16:06+00:00 |
| Data Guardian mentions dfo_lines/goalie feed repair | False |
| Prior hidden-lock audit M4 (recorded) | {"dfo_lines_dec2026_rows": 592, "dfo_lines_max_day": "2026-12-11", "nhl_games_with_pretip_dfo_goalie": 11, "nhl_games_with_only_posttip_dfo_goalie": 44, "goalie_data_gap_note": "data/lineups.db dfo_lines stopped capturing after 2026-12-11 and captures at 02:00-04:04 UTC next day (post-puck-drop for East Coast games); no live pre-tip confirmed starter goalie timestamp feed exists on disk for Dec 12-23."} |
| Strict pre-tip guard | captured_at (snapshot_pt) < game_start_utc - 5min AND DFO status_updated_utc < game_start_utc - 5min |
| Verified pre-tip goalie-confirmation rows | **44** (team-goalie rows) |
| Verified pre-tip goalie-confirmation games | **29** |
| Guard threshold | >= 30 rows → pass=True |
| Verified sources | dfo_1209_1539.html, nhl_near_tip_2026-12-17.json, nhl_near_tip_2026-12-18.json, nhl_near_tip_2026-12-21.json, nhl_near_tip_2026-12-22.json, sidecar_nhl_near_tip_2026-12-17_1157.json |

Guard note: Rows counted at team-goalie confirmation level (one row per confirmed goalie per game); distinct games = 29 (<30 if counted at game level). dfo_lines feed was NOT repaired; only derived near-tip sidecar + Dec 9 archived DFO snapshot rows pass the strict guard.

**Forward coverage:**
- NHL confirmed goalie: {"verified_rows": 44, "verified_matched_games": 29, "backup_rows": 17, "late_flip_games": 2, "forward_legs": 1541, "leg_counts": {"('close', 'confirmed_backup')": 341, "('close', 'confirmed_starter')": 225, "('close', 'lateflip')": 18, "('early', 'confirmed_backup')": 243, "('early', 'confirmed_starter')": 164, "('early', 'lateflip')": 18, "('post', 'confirmed_backup')": 334, "('post', 'confirmed_starter')": 180, "('post', 'lateflip')": 18}}
- NBA late scratch: {"events": 45, "games": 26, "forward_legs": 9680, "scratch_players": 45, "leg_counts": {"('close', False)": 2453, "('close', True)": 890, "('early', False)": 2453, "('early', True)": 890, "('post', False)": 2210, "('post', True)": 784}}
- NFL: {"status": "BLOCKED_DATA", "reason": "No NFL inactive-list / injury-status feed exists in the allowed sources (injury_official_events.csv is NBA-only; injury_espn_events.csv covers nba/nhl; fs_nfl_dataset.parquet has no pregame inactive status)."}

## Historical Fold Coverage

| Fold | Train | Test | gid overlap | Band side rows | Games | Dates | Mean ask | Mean model p | Hit rate | Realized−ask | Realized−model | Early/close match |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NHL_F1 | 2023-24 | 2024-25 | 0 | 5230 | 95 | 95 | 0.515 | 0.490 | 0.485 | -3.0pp | -0.5pp | 0.96 |
| NHL_F2 | 2023-24,2024-25 | 2025-26 | 0 | 5237 | 91 | 91 | 0.514 | 0.490 | 0.479 | -3.5pp | -1.1pp | 0.94 |
| NHL_F3 | 2023-24,2024-25,2025-26 | 2026-27 | 0 | 6450 | 96 | 14 | 0.515 | 0.489 | 0.479 | -3.6pp | -1.0pp | 0.91 |
| NBA_F1 | 2023-24 | 2024-25 | 0 | 47419 | 435 | 161 | 0.528 | 0.500 | 0.493 | -3.5pp | -0.6pp | 0.79 |
| NBA_F2 | 2023-24,2024-25 | 2025-26 | 0 | 44836 | 428 | 159 | 0.528 | 0.500 | 0.494 | -3.4pp | -0.6pp | 0.85 |
| NFL_F1 | 2023 | 2024 | 0 | 22994 | 190 | 49 | 0.527 | 0.500 | 0.493 | -3.4pp | -0.7pp | 0.61 |
| NFL_F2 | 2023,2024 | 2025 | 0 | 28454 | 195 | 48 | 0.530 | 0.500 | 0.497 | -3.3pp | -0.3pp | 0.49 |

Nov 28–29 excluded; zero `gid` overlap asserted per fold; one row per (line, side) in 35–65c band.

## Historical Multi-Season Walk-Forward Cells (closing sportsbook ask proxy)

Cells select 35–65c ask-proxy band sides where the shock/rest trigger is true. Historical Robinhood-style ask proxies include vig; `fair_over_side` (devigged) is the B1 baseline for dBrier. Pre-reprice vs closing quote columns (`mean_early_ask`, `mean_clv_pp`) are computed from odds_hist betonlineag+fanduel snapshots where matched.

| Cell | n | games | dates | mean ask | mean model p | hit rate | realized−ask | realized−model | legs/day | ROI taker | ROI taker date 95% CI | ROI maker | dBrier vs fair | Brier fair date CI | BH q ROI | BH q edge |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---:|
| HIST_NHL_F1_trig_opp_backup | 1545 | 45 | 45 | 0.513 | 0.489 | 0.481 | -3.2pp | -0.8pp | 34.3 | -9.7% | [-11.3%, -8.0%] | -8.0% | +0.00483 | [-0.0028, +0.0131] | 1.0 | 1.0 |
| HIST_NHL_F1_trig_own_backup | 1468 | 45 | 45 | 0.512 | 0.489 | 0.483 | -2.9pp | -0.6pp | 32.6 | -9.3% | [-11.0%, -7.4%] | -7.5% | +0.00431 | [-0.0038, +0.0127] | 1.0 | 1.0 |
| HIST_NHL_F1_trig_opp_backup_weak | 373 | 12 | 12 | 0.512 | 0.491 | 0.485 | -2.6pp | -0.6pp | 31.1 | -8.7% | [-11.0%, -6.4%] | -7.0% | +0.01008 | [-0.0037, +0.0229] | 1.0 | 1.0 |
| HIST_NHL_F1_trig_opp_goalie_b2b | 17 | 1 | 1 | 0.510 | 0.491 | 0.529 | +1.9pp | +3.8pp | 17.0 | -0.1% | [-0.1%, -0.1%] | +1.8% | +0.00278 | [+0.0028, +0.0028] | 1.0 | 1.0 |
| HIST_NHL_F1_trig_any_goalie | 2480 | 45 | 45 | 0.513 | 0.489 | 0.482 | -3.1pp | -0.7pp | 55.1 | -9.6% | [-10.9%, -8.3%] | -7.9% | +0.00473 | [-0.0015, +0.0110] | 1.0 | 1.0 |
| HIST_NHL_F2_trig_opp_backup | 1644 | 51 | 51 | 0.511 | 0.490 | 0.474 | -3.7pp | -1.6pp | 32.2 | -10.8% | [-12.6%, -9.0%] | -9.1% | +0.00551 | [-0.0021, +0.0123] | 1.0 | 1.0 |
| HIST_NHL_F2_trig_own_backup | 1606 | 51 | 51 | 0.515 | 0.490 | 0.479 | -3.5pp | -1.1pp | 31.5 | -10.3% | [-11.8%, -9.0%] | -8.6% | +0.00213 | [-0.0042, +0.0082] | 1.0 | 1.0 |
| HIST_NHL_F2_trig_opp_backup_weak | 403 | 13 | 13 | 0.508 | 0.488 | 0.479 | -2.9pp | -0.9pp | 31.0 | -9.3% | [-13.5%, -4.8%] | -7.5% | +0.00633 | [-0.0065, +0.0196] | 1.0 | 1.0 |
| HIST_NHL_F2_trig_opp_goalie_b2b | 84 | 3 | 3 | 0.516 | 0.498 | 0.452 | -6.3pp | -4.6pp | 28.0 | -15.5% | [-19.8%, -7.8%] | -13.9% | +0.01341 | [-0.0063, +0.0236] | 1.0 | 1.0 |
| HIST_NHL_F2_trig_any_goalie | 2938 | 51 | 51 | 0.513 | 0.490 | 0.476 | -3.7pp | -1.4pp | 57.6 | -10.7% | [-11.8%, -9.5%] | -9.0% | +0.00369 | [-0.0016, +0.0086] | 1.0 | 1.0 |
| HIST_NHL_F3_trig_opp_backup | 1299 | 34 | 10 | 0.513 | 0.488 | 0.480 | -3.3pp | -0.7pp | 129.9 | -10.0% | [-12.2%, -7.8%] | -8.2% | +0.00555 | [+0.0020, +0.0108] | 1.0 | 1.0 |
| HIST_NHL_F3_trig_own_backup | 1243 | 34 | 10 | 0.514 | 0.487 | 0.474 | -4.0pp | -1.4pp | 124.3 | -11.2% | [-13.0%, -9.2%] | -9.5% | +0.00455 | [+0.0013, +0.0083] | 1.0 | 1.0 |
| HIST_NHL_F3_trig_opp_backup_weak | 107 | 3 | 2 | 0.513 | 0.486 | 0.523 | +1.0pp | +3.7pp | 53.5 | -1.9% | [-3.3%, +0.6%] | +0.0% | -0.00223 | [-0.0174, +0.0242] | 1.0 | 0.06693306693306693 |
| HIST_NHL_F3_trig_opp_goalie_b2b | 0 | 0 | 0 | nan | nan | nan | n/a | n/a | nan | n/a | n/a | n/a | None | n/a | n/a | n/a |
| HIST_NHL_F3_trig_any_goalie | 2280 | 34 | 10 | 0.513 | 0.487 | 0.475 | -3.8pp | -1.2pp | 228.0 | -10.9% | [-12.1%, -9.3%] | -9.2% | +0.00498 | [+0.0019, +0.0096] | 1.0 | 1.0 |
| HIST_NBA_F1_trig_b2b | 7326 | 117 | 74 | 0.528 | 0.500 | 0.494 | -3.4pp | -0.5pp | 99.0 | -9.9% | [-10.4%, -9.5%] | -8.2% | +0.00270 | [+0.0007, +0.0046] | 1.0 | 1.0 |
| HIST_NBA_F1_trig_three_in_four | 12055 | 178 | 103 | 0.528 | 0.500 | 0.494 | -3.4pp | -0.6pp | 117.0 | -9.9% | [-10.2%, -9.5%] | -8.2% | +0.00354 | [+0.0022, +0.0051] | 1.0 | 1.0 |
| HIST_NBA_F1_trig_rest_adv_ge2 | 1615 | 29 | 29 | 0.528 | 0.500 | 0.492 | -3.6pp | -0.7pp | 55.7 | -10.2% | [-11.1%, -9.4%] | -8.5% | +0.00674 | [+0.0031, +0.0107] | 1.0 | 1.0 |
| HIST_NBA_F1_trig_opp_b2b | 7502 | 117 | 74 | 0.528 | 0.500 | 0.493 | -3.5pp | -0.6pp | 101.4 | -10.0% | [-10.4%, -9.5%] | -8.3% | +0.00311 | [+0.0017, +0.0048] | 1.0 | 1.0 |
| HIST_NBA_F2_trig_b2b | 6496 | 111 | 75 | 0.528 | 0.500 | 0.493 | -3.5pp | -0.7pp | 86.6 | -10.1% | [-10.5%, -9.7%] | -8.4% | +0.00336 | [+0.0012, +0.0052] | 1.0 | 1.0 |
| HIST_NBA_F2_trig_three_in_four | 11605 | 184 | 100 | 0.528 | 0.500 | 0.493 | -3.4pp | -0.6pp | 116.0 | -9.9% | [-10.3%, -9.6%] | -8.3% | +0.00401 | [+0.0026, +0.0053] | 1.0 | 1.0 |
| HIST_NBA_F2_trig_rest_adv_ge2 | 1211 | 22 | 20 | 0.526 | 0.500 | 0.493 | -3.3pp | -0.7pp | 60.5 | -9.7% | [-11.0%, -8.2%] | -8.0% | +0.00308 | [-0.0008, +0.0073] | 1.0 | 1.0 |
| HIST_NBA_F2_trig_opp_b2b | 6615 | 111 | 75 | 0.528 | 0.500 | 0.493 | -3.6pp | -0.7pp | 88.2 | -10.1% | [-10.6%, -9.7%] | -8.5% | +0.00324 | [+0.0013, +0.0052] | 1.0 | 1.0 |
| HIST_NFL_F1_trig_short_week | 1501 | 11 | 11 | 0.527 | 0.500 | 0.493 | -3.4pp | -0.7pp | 136.5 | -9.8% | [-10.7%, -9.0%] | -8.2% | +0.00167 | [-0.0038, +0.0080] | 1.0 | 1.0 |
| HIST_NFL_F1_trig_long_rest | 4896 | 126 | 40 | 0.527 | 0.500 | 0.494 | -3.4pp | -0.6pp | 122.4 | -9.8% | [-10.2%, -9.5%] | -8.1% | +0.00201 | [-0.0007, +0.0056] | 1.0 | 1.0 |
| HIST_NFL_F2_trig_short_week | 1528 | 11 | 9 | 0.530 | 0.500 | 0.495 | -3.5pp | -0.5pp | 169.8 | -10.1% | [-10.7%, -9.4%] | -8.4% | +0.00287 | [-0.0010, +0.0076] | 1.0 | 1.0 |
| HIST_NFL_F2_trig_long_rest | 6206 | 135 | 44 | 0.530 | 0.500 | 0.497 | -3.3pp | -0.3pp | 141.0 | -9.7% | [-10.1%, -9.3%] | -8.0% | +0.00224 | [-0.0007, +0.0057] | 1.0 | 1.0 |
| HIST_NHL_POOLED_F1F2_trig_opp_backup | 3189 | 96 | 96 | 0.512 | 0.489 | 0.477 | -3.5pp | -1.2pp | 33.2 | -10.3% | [-11.5%, -9.0%] | -8.6% | +0.00518 | [+0.0001, +0.0104] | 1.0 | 1.0 |
| HIST_NHL_POOLED_F1F2_trig_own_backup | 3074 | 96 | 96 | 0.514 | 0.490 | 0.481 | -3.2pp | -0.8pp | 32.0 | -9.8% | [-10.9%, -8.7%] | -8.1% | +0.00317 | [-0.0019, +0.0081] | 1.0 | 1.0 |
| HIST_NHL_POOLED_F1F2_trig_opp_backup_weak | 776 | 25 | 25 | 0.510 | 0.490 | 0.482 | -2.8pp | -0.8pp | 31.0 | -9.0% | [-11.3%, -6.5%] | -7.3% | +0.00813 | [-0.0017, +0.0167] | 1.0 | 1.0 |
| HIST_NHL_POOLED_F1F2_trig_opp_goalie_b2b | 101 | 4 | 4 | 0.515 | 0.497 | 0.465 | -4.9pp | -3.2pp | 25.2 | -13.0% | [-19.0%, -2.8%] | -11.3% | +0.01162 | [-0.0027, +0.0223] | 1.0 | 1.0 |
| HIST_NHL_POOLED_F1F2_trig_any_goalie | 5418 | 96 | 96 | 0.513 | 0.489 | 0.479 | -3.4pp | -1.1pp | 56.4 | -10.2% | [-11.0%, -9.3%] | -8.5% | +0.00416 | [+0.0001, +0.0079] | 1.0 | 1.0 |
| HIST_NBA_POOLED_F1F2_trig_b2b | 13822 | 228 | 149 | 0.528 | 0.500 | 0.493 | -3.5pp | -0.6pp | 92.8 | -10.0% | [-10.3%, -9.7%] | -8.3% | +0.00301 | [+0.0017, +0.0043] | 1.0 | 1.0 |
| HIST_NBA_POOLED_F1F2_trig_three_in_four | 23660 | 362 | 203 | 0.528 | 0.500 | 0.494 | -3.4pp | -0.6pp | 116.6 | -9.9% | [-10.1%, -9.7%] | -8.2% | +0.00377 | [+0.0028, +0.0048] | 1.0 | 1.0 |
| HIST_NBA_POOLED_F1F2_trig_rest_adv_ge2 | 2826 | 51 | 49 | 0.527 | 0.500 | 0.493 | -3.5pp | -0.7pp | 57.7 | -10.0% | [-10.7%, -9.3%] | -8.3% | +0.00517 | [+0.0025, +0.0083] | 1.0 | 1.0 |
| HIST_NBA_POOLED_F1F2_trig_opp_b2b | 14117 | 228 | 149 | 0.528 | 0.500 | 0.493 | -3.5pp | -0.7pp | 94.7 | -10.0% | [-10.3%, -9.7%] | -8.4% | +0.00317 | [+0.0020, +0.0043] | 1.0 | 1.0 |
| HIST_NFL_POOLED_F1F2_trig_short_week | 3029 | 22 | 20 | 0.528 | 0.500 | 0.494 | -3.5pp | -0.6pp | 151.4 | -9.9% | [-10.4%, -9.4%] | -8.3% | +0.00227 | [-0.0012, +0.0061] | 1.0 | 1.0 |
| HIST_NFL_POOLED_F1F2_trig_long_rest | 11102 | 261 | 84 | 0.529 | 0.500 | 0.496 | -3.3pp | -0.4pp | 132.2 | -9.7% | [-10.0%, -9.5%] | -8.1% | +0.00214 | [+0.0001, +0.0043] | 1.0 | 1.0 |

## Dec-2026 Real-Ask Forward Check (quote_time_log, spread filter <=0.05)

Early = earliest pre-tip band snapshot; post = first pre-tip band snapshot at/after shock confirmation; close = latest pre-tip band snapshot. All rows enforce ask in 35–65c, bid-ask spread <=0.05 (primary), ask_valid, pregame, and snapshot < tip − 5min. DNP players excluded from player props.

| Cell | n | games | dates | mean ask | mean model p | hit rate | realized−ask | realized−model | legs/day | ROI taker | ROI taker date 95% CI | ROI maker | dBrier vs fair | Brier fair date CI | BH q ROI | BH q edge |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---:|
| FWD_NHL_confirmed_backup_all_early | 243 | 11 | 5 | 0.502 | 0.493 | 0.494 | -0.8pp | +0.1pp | 48.6 | -5.4% | [-6.0%, -3.2%] | -3.5% | +0.00021 | [+0.0001, +0.0003] | 1.0 | 1.0 |
| FWD_NHL_confirmed_backup_gameline_early | 95 | 11 | 5 | 0.506 | 0.493 | 0.495 | -1.2pp | +0.1pp | 19.0 | -6.0% | [-7.0%, -4.9%] | -4.2% | +0.00015 | [+0.0001, +0.0002] | 1.0 | 1.0 |
| FWD_NHL_confirmed_backup_prop_early | 148 | 6 | 3 | 0.499 | 0.492 | 0.493 | -0.6pp | +0.1pp | 49.3 | -5.0% | [-5.6%, +49.3%] | -3.1% | +0.00025 | [+0.0001, +0.0065] | 1.0 | 1.0 |
| FWD_NHL_confirmed_starter_all_early | 164 | 12 | 5 | 0.504 | 0.495 | 0.500 | -0.4pp | +0.5pp | 32.8 | -4.6% | [-7.3%, -1.3%] | -2.7% | -0.00000 | [-0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NHL_confirmed_starter_gameline_early | 104 | 12 | 5 | 0.506 | 0.496 | 0.490 | -1.6pp | -0.5pp | 20.8 | -6.8% | [-7.3%, -5.3%] | -5.0% | -0.00000 | [-0.0000, -0.0000] | 1.0 | 1.0 |
| FWD_NHL_confirmed_starter_prop_early | 60 | 2 | 2 | 0.500 | 0.495 | 0.517 | +1.7pp | +2.2pp | 30.0 | -0.6% | [-4.9%, +3.2%] | +1.3% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NHL_lateflip_all_early | 18 | 2 | 2 | 0.507 | 0.496 | 0.500 | -0.7pp | +0.4pp | 9.0 | -5.1% | [-5.1%, -5.0%] | -3.2% | +0.00010 | [+0.0001, +0.0001] | 1.0 | 1.0 |
| FWD_NHL_lateflip_gameline_early | 18 | 2 | 2 | 0.507 | 0.496 | 0.500 | -0.7pp | +0.4pp | 9.0 | -5.1% | [-5.1%, -5.0%] | -3.2% | +0.00010 | [+0.0001, +0.0001] | 1.0 | 1.0 |
| FWD_NHL_lateflip_prop_early | 0 | 0 | 0 | nan | nan | nan | n/a | n/a | nan | n/a | n/a | n/a | None | n/a | n/a | n/a |
| FWD_NHL_confirmed_backup_all_post | 334 | 11 | 5 | 0.501 | 0.494 | 0.494 | -0.7pp | +0.0pp | 66.8 | -5.2% | [-5.7%, -4.6%] | -3.3% | +0.00011 | [+0.0001, +0.0001] | 1.0 | 1.0 |
| FWD_NHL_confirmed_starter_all_post | 180 | 11 | 5 | 0.500 | 0.495 | 0.500 | -0.0pp | +0.5pp | 36.0 | -3.9% | [-5.0%, -2.6%] | -2.0% | +0.00000 | [-0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NHL_lateflip_all_post | 18 | 2 | 2 | 0.506 | 0.497 | 0.500 | -0.6pp | +0.3pp | 9.0 | -4.9% | [-5.0%, -4.8%] | -3.0% | +0.00009 | [+0.0001, +0.0001] | 1.0 | 1.0 |
| FWD_NHL_confirmed_backup_all_close | 341 | 11 | 5 | 0.500 | 0.492 | 0.493 | -0.7pp | +0.0pp | 68.2 | -5.2% | [-5.8%, -4.6%] | -3.3% | +0.00018 | [+0.0001, +0.0002] | 1.0 | 1.0 |
| FWD_NHL_confirmed_backup_gameline_close | 95 | 11 | 5 | 0.503 | 0.494 | 0.495 | -0.9pp | +0.1pp | 19.0 | -5.5% | [-6.3%, -4.8%] | -3.6% | +0.00016 | [+0.0001, +0.0002] | 1.0 | 1.0 |
| FWD_NHL_confirmed_backup_prop_close | 246 | 8 | 3 | 0.498 | 0.492 | 0.492 | -0.6pp | +0.0pp | 82.0 | -5.1% | [-5.6%, -4.5%] | -3.2% | +0.00019 | [+0.0001, +0.0002] | 1.0 | 1.0 |
| FWD_NHL_confirmed_starter_all_close | 225 | 12 | 5 | 0.501 | 0.495 | 0.498 | -0.3pp | +0.3pp | 45.0 | -4.4% | [-6.0%, -1.8%] | -2.5% | +0.00000 | [-0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NHL_confirmed_starter_gameline_close | 104 | 12 | 5 | 0.502 | 0.496 | 0.490 | -1.1pp | -0.6pp | 20.8 | -6.0% | [-6.5%, -4.6%] | -4.2% | -0.00000 | [-0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NHL_confirmed_starter_prop_close | 121 | 4 | 4 | 0.500 | 0.493 | 0.504 | +0.4pp | +1.1pp | 30.2 | -3.0% | [-5.4%, +1.0%] | -1.1% | +0.00000 | [-0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NHL_lateflip_all_close | 18 | 2 | 2 | 0.505 | 0.497 | 0.500 | -0.5pp | +0.3pp | 9.0 | -4.8% | [-4.8%, -4.8%] | -2.9% | +0.00009 | [+0.0001, +0.0001] | 1.0 | 1.0 |
| FWD_NHL_lateflip_gameline_close | 18 | 2 | 2 | 0.505 | 0.497 | 0.500 | -0.5pp | +0.3pp | 9.0 | -4.8% | [-4.8%, -4.8%] | -2.9% | +0.00009 | [+0.0001, +0.0001] | 1.0 | 1.0 |
| FWD_NHL_lateflip_prop_close | 0 | 0 | 0 | nan | nan | nan | n/a | n/a | nan | n/a | n/a | n/a | None | n/a | n/a | n/a |
| FWD_NHL_confirmed_backup_all_close_sp06 | 359 | 13 | 5 | 0.500 | 0.494 | 0.493 | -0.7pp | -0.1pp | 71.8 | -5.2% | [-5.7%, -4.6%] | -3.3% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_all_early | 2309 | 22 | 4 | 0.502 | 0.489 | 0.488 | -1.4pp | -0.0pp | 577.2 | -6.5% | [-7.3%, -5.7%] | -4.6% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_gameline_early | 890 | 22 | 4 | 0.502 | 0.488 | 0.490 | -1.2pp | +0.2pp | 222.5 | -6.1% | [-7.8%, -4.7%] | -4.3% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_teamprop_early | 1419 | 22 | 4 | 0.502 | 0.489 | 0.487 | -1.5pp | -0.2pp | 354.8 | -6.7% | [-7.2%, -5.9%] | -4.9% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_all_post | 2058 | 22 | 4 | 0.498 | 0.491 | 0.489 | -0.9pp | -0.3pp | 514.5 | -5.7% | [-6.5%, -4.7%] | -3.8% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_gameline_post | 784 | 22 | 4 | 0.499 | 0.492 | 0.492 | -0.7pp | +0.0pp | 196.0 | -5.1% | [-6.4%, -4.5%] | -3.3% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_teamprop_post | 1274 | 22 | 4 | 0.498 | 0.491 | 0.487 | -1.1pp | -0.5pp | 318.5 | -6.0% | [-6.8%, -4.9%] | -4.2% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_all_close | 2309 | 22 | 4 | 0.496 | 0.489 | 0.488 | -0.8pp | -0.1pp | 577.2 | -5.5% | [-6.0%, -4.3%] | -3.6% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_gameline_close | 890 | 22 | 4 | 0.496 | 0.488 | 0.490 | -0.6pp | +0.2pp | 222.5 | -5.0% | [-6.5%, -3.3%] | -3.1% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_teamprop_close | 1419 | 22 | 4 | 0.497 | 0.489 | 0.487 | -1.0pp | -0.2pp | 354.8 | -5.8% | [-6.4%, -4.3%] | -3.9% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |
| FWD_NBA_late_scratch_all_close_sp06 | 2326 | 22 | 4 | 0.496 | 0.488 | 0.487 | -0.9pp | -0.2pp | 581.5 | -5.7% | [-6.3%, -4.9%] | -3.8% | +0.00000 | [+0.0000, +0.0000] | 1.0 | 1.0 |

### Historical Pre-Reprice vs Closing Quote (odds_hist early/close, betonlineag+fanduel)

| Cell | n | mean close ask | mean early ask | realized−ask (close) | realized−early ask | mean CLV (close−early, pp) |
|---|---:|---:|---:|---:|---:|---:|
| HIST_NHL_F1_trig_opp_backup | 1545 | 0.513 | 0.513 | -3.2pp | -3.2pp | -0.01 |
| HIST_NHL_F1_trig_own_backup | 1468 | 0.512 | 0.513 | -2.9pp | -3.0pp | -0.01 |
| HIST_NHL_F1_trig_opp_backup_weak | 373 | 0.512 | 0.512 | -2.6pp | -2.6pp | -0.01 |
| HIST_NHL_F1_trig_opp_goalie_b2b | 17 | 0.510 | 0.509 | +1.9pp | +2.0pp | +0.00 |
| HIST_NHL_F1_trig_any_goalie | 2480 | 0.513 | 0.513 | -3.1pp | -3.2pp | -0.01 |
| HIST_NHL_F2_trig_opp_backup | 1644 | 0.511 | 0.513 | -3.7pp | -3.9pp | -0.02 |
| HIST_NHL_F2_trig_own_backup | 1606 | 0.515 | 0.515 | -3.5pp | -3.6pp | -0.01 |
| HIST_NHL_F2_trig_opp_backup_weak | 403 | 0.508 | 0.510 | -2.9pp | -3.1pp | -0.03 |
| HIST_NHL_F2_trig_opp_goalie_b2b | 84 | 0.516 | 0.512 | -6.3pp | -5.9pp | +0.00 |
| HIST_NHL_F2_trig_any_goalie | 2938 | 0.513 | 0.514 | -3.7pp | -3.8pp | -0.01 |
| HIST_NHL_F3_trig_opp_backup | 1299 | 0.513 | 0.515 | -3.3pp | -3.5pp | -0.01 |
| HIST_NHL_F3_trig_own_backup | 1243 | 0.514 | 0.515 | -4.0pp | -4.1pp | -0.01 |
| HIST_NHL_F3_trig_opp_backup_weak | 107 | 0.513 | 0.521 | +1.0pp | +0.2pp | -0.02 |
| HIST_NHL_F3_trig_any_goalie | 2280 | 0.513 | 0.515 | -3.8pp | -3.9pp | -0.01 |
| HIST_NBA_F1_trig_b2b | 7326 | 0.528 | 0.526 | -3.4pp | -3.2pp | +0.00 |
| HIST_NBA_F1_trig_three_in_four | 12055 | 0.528 | 0.526 | -3.4pp | -3.2pp | -0.00 |
| HIST_NBA_F1_trig_rest_adv_ge2 | 1615 | 0.528 | 0.526 | -3.6pp | -3.4pp | +0.00 |
| HIST_NBA_F1_trig_opp_b2b | 7502 | 0.528 | 0.526 | -3.5pp | -3.3pp | -0.00 |
| HIST_NBA_F2_trig_b2b | 6496 | 0.528 | 0.527 | -3.5pp | -3.4pp | -0.00 |
| HIST_NBA_F2_trig_three_in_four | 11605 | 0.528 | 0.527 | -3.4pp | -3.3pp | +0.00 |
| HIST_NBA_F2_trig_rest_adv_ge2 | 1211 | 0.526 | 0.526 | -3.3pp | -3.3pp | -0.00 |
| HIST_NBA_F2_trig_opp_b2b | 6615 | 0.528 | 0.527 | -3.6pp | -3.5pp | -0.00 |
| HIST_NFL_F1_trig_short_week | 1501 | 0.527 | 0.527 | -3.4pp | -3.4pp | +0.00 |
| HIST_NFL_F1_trig_long_rest | 4896 | 0.527 | 0.527 | -3.4pp | -3.4pp | -0.00 |
| HIST_NFL_F2_trig_short_week | 1528 | 0.530 | 0.530 | -3.5pp | -3.5pp | -0.01 |
| HIST_NFL_F2_trig_long_rest | 6206 | 0.530 | 0.530 | -3.3pp | -3.3pp | -0.00 |
| HIST_NHL_POOLED_F1F2_trig_opp_backup | 3189 | 0.512 | 0.513 | -3.5pp | -3.6pp | -0.02 |
| HIST_NHL_POOLED_F1F2_trig_own_backup | 3074 | 0.514 | 0.514 | -3.2pp | -3.3pp | -0.01 |
| HIST_NHL_POOLED_F1F2_trig_opp_backup_weak | 776 | 0.510 | 0.511 | -2.8pp | -2.9pp | -0.02 |
| HIST_NHL_POOLED_F1F2_trig_opp_goalie_b2b | 101 | 0.515 | 0.511 | -4.9pp | -4.6pp | +0.00 |
| HIST_NHL_POOLED_F1F2_trig_any_goalie | 5418 | 0.513 | 0.514 | -3.4pp | -3.5pp | -0.01 |
| HIST_NBA_POOLED_F1F2_trig_b2b | 13822 | 0.528 | 0.527 | -3.5pp | -3.3pp | +0.00 |
| HIST_NBA_POOLED_F1F2_trig_three_in_four | 23660 | 0.528 | 0.526 | -3.4pp | -3.3pp | +0.00 |
| HIST_NBA_POOLED_F1F2_trig_rest_adv_ge2 | 2826 | 0.527 | 0.526 | -3.5pp | -3.3pp | +0.00 |
| HIST_NBA_POOLED_F1F2_trig_opp_b2b | 14117 | 0.528 | 0.527 | -3.5pp | -3.4pp | -0.00 |
| HIST_NFL_POOLED_F1F2_trig_short_week | 3029 | 0.528 | 0.528 | -3.5pp | -3.4pp | -0.00 |
| HIST_NFL_POOLED_F1F2_trig_long_rest | 11102 | 0.529 | 0.529 | -3.3pp | -3.3pp | -0.00 |

### Forward Volume / Day

| Cell | n | mean Kalshi volume | volume sum/day | legs/day |
|---|---:|---:|---:|---:|
| FWD_NHL_confirmed_backup_all_early | 243 | 896.4 | 43564.2 | 48.6 |
| FWD_NHL_confirmed_backup_gameline_early | 95 | 2216.9 | 42121.4 | 19.0 |
| FWD_NHL_confirmed_backup_prop_early | 148 | 48.7 | 2404.7 | 49.3 |
| FWD_NHL_confirmed_starter_all_early | 164 | 1490.3 | 48882.1 | 32.8 |
| FWD_NHL_confirmed_starter_gameline_early | 104 | 2327.9 | 48419.7 | 20.8 |
| FWD_NHL_confirmed_starter_prop_early | 60 | 38.5 | 1155.9 | 30.0 |
| FWD_NHL_lateflip_all_early | 18 | 265.5 | 2389.5 | 9.0 |
| FWD_NHL_lateflip_gameline_early | 18 | 265.5 | 2389.5 | 9.0 |
| FWD_NHL_confirmed_backup_all_post | 334 | 7277.0 | 486106.6 | 66.8 |
| FWD_NHL_confirmed_starter_all_post | 180 | 17002.9 | 612104.8 | 36.0 |
| FWD_NHL_lateflip_all_post | 18 | 17722.5 | 159502.8 | 9.0 |
| FWD_NHL_confirmed_backup_all_close | 341 | 10296.6 | 702227.5 | 68.2 |
| FWD_NHL_confirmed_backup_gameline_close | 95 | 36027.7 | 684526.7 | 19.0 |
| FWD_NHL_confirmed_backup_prop_close | 246 | 359.8 | 29501.3 | 82.0 |
| FWD_NHL_confirmed_starter_all_close | 225 | 16200.2 | 729010.3 | 45.0 |
| FWD_NHL_confirmed_starter_gameline_close | 104 | 34689.1 | 721534.1 | 20.8 |
| FWD_NHL_confirmed_starter_prop_close | 121 | 308.9 | 9345.2 | 30.2 |
| FWD_NHL_lateflip_all_close | 18 | 25305.8 | 227752.3 | 9.0 |
| FWD_NHL_lateflip_gameline_close | 18 | 25305.8 | 227752.3 | 9.0 |
| FWD_NHL_confirmed_backup_all_close_sp06 | 359 | 11049.1 | 793328.4 | 71.8 |
| FWD_NBA_late_scratch_all_early | 2309 | 684.1 | 394878.2 | 577.2 |
| FWD_NBA_late_scratch_gameline_early | 890 | 1589.5 | 353674.2 | 222.5 |
| FWD_NBA_late_scratch_teamprop_early | 1419 | 116.1 | 41204.0 | 354.8 |
| FWD_NBA_late_scratch_all_post | 2058 | 14942.3 | 7687816.9 | 514.5 |
| FWD_NBA_late_scratch_gameline_post | 784 | 36568.0 | 7167327.0 | 196.0 |
| FWD_NBA_late_scratch_teamprop_post | 1274 | 1634.2 | 520489.9 | 318.5 |
| FWD_NBA_late_scratch_all_close | 2309 | 16050.7 | 9265293.1 | 577.2 |
| FWD_NBA_late_scratch_gameline_close | 890 | 38301.2 | 8522006.9 | 222.5 |
| FWD_NBA_late_scratch_teamprop_close | 1419 | 2095.2 | 743286.2 | 354.8 |
| FWD_NBA_late_scratch_all_close_sp06 | 2326 | 15946.7 | 9272988.7 | 581.5 |

## Multiplicity & Gate Audit

- Family: all cells with n>0 (historical folds + pooled + forward real-ask); tested cells (n>0): **67**; cells with n≥5: 67.
- ROI taker (date-clustered one-sided bootstrap p): BH q≤0.05 count = **0**; Holm p≤0.05 count = **0**; min BH q = 1.0; min Holm p = 1.0.
- Realized−ask (date-clustered): BH q≤0.05 count = **0**; Holm p≤0.05 count = **0**; min BH q = 0.06693306693306693; min Holm p = 0.06693306693306693.
- EDGE candidates: 0; DEPLOYABLE FIX candidates: 0.

## Method & Caveats

- Historical prices in fs_*_contracts_features are sportsbook implied probabilities (ask proxies), not Kalshi asks; only the Dec-2026 quote_time_log forward panel has real Kalshi asks with bid/ask spread.
- NHL backup flags in fs_nhl_* use the actual starting goalie identity (gamesStarted=1) and prior-10 starts; no historical pre-tip goalie-confirmation timestamps exist, so historical backup cells assume the starter was known before the price bet (explicit causality caveat). Negative results are therefore conservative only if confirmation happened pre-tip.
- NHL forward confirmed-goalie rows pass captured_at (snapshot_pt) < game_start_utc - 5min AND DFO status_updated_utc < game_start_utc - 5min. dfo_lines in lineups.db was NOT opened and was not repaired (stale Dec 11); only derived near-tip sidecar + Dec 9 archived DFO snapshot rows are used.
- NBA late-scratch rows use official injury report transitions + ESPN newly-listed-Out transitions with lead <90min and pre-tip timestamps; DNP players are excluded from prop scoring (scalar settlement).
- NFL surprise-inactive mechanism is BLOCKED_DATA: no pregame inactive/injury feed in the allowed sources.
- Forward model_p for NBA late scratch is the devigged Kalshi mid (no historical timestamped late-scratch beta exists to fit zero-refit); NHL forward model_p applies frozen F2 historical shock log-odds coefficients to the Kalshi mid.
- Historical odds_hist early/close CLV uses betonlineag+fanduel snapshots only (sharp-ish books; DraftKings excluded from triggers).
- Historical model: L2-regularized logistic regression anchored on devigged market logit plus shock/rest and role features, fit strictly on earlier seasons and applied to the test season (no `gid` overlap).
- Forward model: zero-refit; NHL applies frozen F2 shock log-odds coefficients to the Kalshi mid; NBA uses the devigged Kalshi mid as model_p because no historical timestamped late-scratch feed exists.
- `volume/day` for historical proxies is legs/day (parquet has no Kalshi volume); forward uses the Kalshi `volume` field.
- Post-fee ROI uses the exact Kalshi ceil-cent fee formula on ask (taker 7%, maker stress 1.75%).
- No bets, no trading APIs, no credential files, no writes outside `research/freebuff_runs/`, no git push.

## Artifacts

- `research/freebuff_runs/fbq346_hidden_lock_goalie_lineup_shocks.py`
- `research/freebuff_runs/fbq346_hidden_lock_goalie_lineup_shocks.json`
- `research/freebuff_runs/fbq346_hidden_lock_goalie_lineup_shocks.md`