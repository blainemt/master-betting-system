# FBQ-496 — NHL Goalie GSAx & Confirmed Backup-Goalie Shock: Pre-Puck-Drop Repricing Lag on KXNHLTOTAL & KXNHLSPREAD Alt-Rungs

Generated: 2026-12-24T23:33:19-0500  |  Seed: 4962026  |  B=2000  |  Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research only. Read-only derived parquet/pkl/json + existing modules; no bets/APIs/secrets/live wiring. CoS-064 guardrails: real-vig closing anchors only on F1/F2 (zero `translated_main_fair`); F3 real Kalshi asks (spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); maker diagnostic via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (zero overlap; no maker claim).

## 1. Data & coverage

- Historical F1/F2 anchor: **3,932** real-vig closing games (['2023-24', '2024-25', '2025-26']); `translated_main_fair` rows used: **0**; goalie merge coverage=1.0.
- F3 Dec-2026 real Kalshi tickers: **1,507** tickers / **1,353** band side legs / **16** ET dates (2026-12-03..2026-12-22) / **118** games. Global `quote_time_log` audit: {'n_files': 489, 'rows': 2942652, 'unique_legs': 65197, 'unique_games': 1073, 'et_dates': 23, 'date_min': '2026-12-03 00:00:00', 'date_max': '2026-12-25 00:00:00'}; `results.jsonl` audit: {'n_rows': 30799, 'unique_settled_dates': 22, 'date_min': '2026-12-02', 'date_max': '2026-12-24'}; 15+ ET-date / 23k+ leg coverage gate = **True**.
- F3 feature coverage: {"rows": 1507, "goalie_merge_ok": 1.0, "gsax_prior_nonzero": 0.991374, "confirmed_pretip_team_rows": 44, "confirmed_pretip_games": 29, "confirmed_pretip_dates": ["2026-12-09", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22"], "confirmed_name_match_rate": 1.0, "conf_ticker_share": 0.147313, "backup_any_share": 0.642336, "date_mismatch": 0, "game_map_missing": 0}
- Settlement validation (box final scores incl. OT/SO vs Kalshi settled JSON): {"total": {"n": 1735, "agree": 1735, "rate": 1.0}, "spread": {"n": 1536, "agree": 1536, "rate": 1.0}, "panel_total": {"n": 498, "agree": 498, "rate": 1.0}, "panel_spread": {"n": 320, "agree": 320, "rate": 1.0}}
- Strict pre-puck-drop CONFIRMED starter coverage: {'n_team_rows': 44, 'n_games': 29, 'dates': ['2026-12-09', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22'], 'name_match_rate': 1.0, 'sources': ['dfo_1209_1539.html', 'near_tip'], 'note': 'strict captured_at < start_utc - 5min and status_updated_utc < start_utc - 5min; near_tip JSONs Dec 17/18/21/22 + Dec 9 DFO 15:39 PT snapshot; other dates only retrospective box-score starter identity (CTK)'}

### Pre-registered ask/fair bands — counts

| Panel | Band | n | YES | NO | games | dates | total | spread |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| HIST | 35_70 | 23,448 | 10,823 | 12,625 | 3,932 | 528 | 15,787 | 7,661 |
| HIST | 75_89 | 20,935 | 7,522 | 13,413 | 3,932 | 528 | 13,627 | 7,308 |
| F3 | 35_70 | 733 | 344 | 389 | 118 | 16 | 493 | 240 |
| F3 | 75_89 | 620 | 201 | 419 | 118 | 16 | 383 | 237 |

## 2. Method

- **B1_market_close (F1/F2):** real-vig closing total/over/ML anchors from `games_analysis.pkl`; market-anchored empirical residual distribution fit on train seasons only (OLS location on `close_tot` + `logit(close_p_over)` for total and `logit(close_p_ml)` + `close_tot` for margin; train empirical residual CDF for every alt line). `B1_cont` (Gaussian constant sigma=1.8 at closing line/ML) is reported only as a contrast and never used as a gate baseline.
- **B1_market_close (F3):** Kalshi de-vig mid fair probability (average of YES mid and 1-NO mid) with real asks for execution; band defined by real ask.
- **Features (strictly pre-tip causal):** goalie flags from `team_goalie_flags.pkl` (2024-25..2026-27) and an identical `goalie_flags.py` reconstruction from 2023-24 `team_games.pkl` (prior starts/saves/GSAA/backup/rest/start share); Moneypuck prior-season GSAx/60 (season S uses file S-1, EB-shrunk at 18,000 sec; 2023-24 has no 2022-23 file so moneypuck GSAx60=0 there and F1 learns from causal in-season GSAA/60 + SV%/backup/rest); causal team rolling window-10 pace/shots/save/shooting/PP/margin/rest/schedule; creative t2735u interactions (backup x GSAx gap, goalie x b2b, backup x opponent PP, GSAx x pace/line).
- **Models:** L2-regularized logistic offset model on `logit(B1_fair)` (λ=50), fit separately per market on ticker-level YES alt-rungs in the band-relevant probability range; `v496_core` uses only backup + GSAx/GSAA/SV/rest/line; `v496_goalie` adds full goalie flag set + line controls; `v496_full` adds team/PBP + creative interactions. Expanding WF: F1 2023-24 -> 2024-25, F2 2023-24..2024-25 -> 2025-26, F3 2023-24..2025-26 -> Dec-2026 real Kalshi asks. Zero gid overlap.
- **Arms:** ALL, YES, NO, BACKUP_ANY, BACKUP_TEAM (spread ticker team; total=any), GSAX_GAP_HIGH (|home-away GSAx60|>=0.30), and F3 CONFIRMED_PRETIP (total=both starters; spread=ticker team starter).
- **Formal tests:** paired gid- and ET-date-clustered bootstrap (B=2000) on dBrier/dLogLoss (hist + F3), F3 taker ROI (cost=ask+ceil fee), hit_minus_ask, hit_minus_b1; BH and Holm multiplicity across all formal cells; n>=20 per cell.

## 3. Historical OOS results (F1/F2) vs B1_market_close

### F1 (['2023-24'] -> ['2024-25'])

| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 35_70/spread | v496_core | ALL | 2746 | 0.2349 | 0.2366 | -0.00164 | [-0.0035, +0.0002] | [-0.0035, +0.0001] | -0.00360 | 1.0000 |
| 35_70/spread | v496_core | YES | 1092 | 0.2379 | 0.2396 | -0.00179 | [-0.0040, +0.0003] | [-0.0039, +0.0001] | -0.00390 | 1.0000 |
| 35_70/spread | v496_core | NO | 1654 | 0.2330 | 0.2346 | -0.00154 | [-0.0032, +0.0002] | [-0.0033, +0.0002] | -0.00341 | 1.0000 |
| 35_70/spread | v496_core | BACKUP_ANY | 1768 | 0.2338 | 0.2351 | -0.00131 | [-0.0039, +0.0011] | [-0.0039, +0.0012] | -0.00306 | 1.0000 |
| 35_70/spread | v496_core | BACKUP_TEAM | 955 | 0.2314 | 0.2330 | -0.00166 | [-0.0050, +0.0017] | [-0.0054, +0.0023] | -0.00352 | 1.0000 |
| 35_70/spread | v496_core | GSAX_GAP_HIGH | 993 | 0.2361 | 0.2362 | -0.00012 | [-0.0035, +0.0034] | [-0.0033, +0.0030] | -0.00077 | 1.0000 |
| 35_70/spread | v496_goalie | ALL | 2746 | 0.2349 | 0.2368 | -0.00189 | [-0.0038, +0.0001] | [-0.0038, +0.0000] | -0.00409 | 1.0000 |
| 35_70/spread | v496_goalie | YES | 1092 | 0.2379 | 0.2401 | -0.00222 | [-0.0045, +0.0000] | [-0.0044, -0.0000] | -0.00475 | 1.0000 |
| 35_70/spread | v496_goalie | NO | 1654 | 0.2330 | 0.2347 | -0.00168 | [-0.0035, +0.0003] | [-0.0036, +0.0002] | -0.00365 | 1.0000 |
| 35_70/spread | v496_goalie | BACKUP_ANY | 1768 | 0.2338 | 0.2352 | -0.00133 | [-0.0040, +0.0012] | [-0.0038, +0.0012] | -0.00300 | 1.0000 |
| 35_70/spread | v496_goalie | BACKUP_TEAM | 955 | 0.2314 | 0.2331 | -0.00173 | [-0.0053, +0.0019] | [-0.0056, +0.0024] | -0.00361 | 1.0000 |
| 35_70/spread | v496_goalie | GSAX_GAP_HIGH | 993 | 0.2361 | 0.2368 | -0.00064 | [-0.0042, +0.0029] | [-0.0038, +0.0025] | -0.00176 | 1.0000 |
| 35_70/spread | v496_full | ALL | 2746 | 0.2349 | 0.2377 | -0.00276 | [-0.0053, -0.0000] | [-0.0055, -0.0000] | -0.00619 | 1.0000 |
| 35_70/spread | v496_full | YES | 1092 | 0.2379 | 0.2409 | -0.00299 | [-0.0061, -0.0001] | [-0.0062, +0.0002] | -0.00658 | 1.0000 |
| 35_70/spread | v496_full | NO | 1654 | 0.2330 | 0.2356 | -0.00260 | [-0.0050, -0.0000] | [-0.0051, -0.0001] | -0.00594 | 1.0000 |
| 35_70/spread | v496_full | BACKUP_ANY | 1768 | 0.2338 | 0.2348 | -0.00096 | [-0.0042, +0.0022] | [-0.0046, +0.0025] | -0.00231 | 1.0000 |
| 35_70/spread | v496_full | BACKUP_TEAM | 955 | 0.2314 | 0.2320 | -0.00065 | [-0.0053, +0.0040] | [-0.0059, +0.0045] | -0.00131 | 1.0000 |
| 35_70/spread | v496_full | GSAX_GAP_HIGH | 993 | 0.2361 | 0.2376 | -0.00154 | [-0.0056, +0.0027] | [-0.0055, +0.0027] | -0.00363 | 1.0000 |
| 35_70/total | v496_core | ALL | 5254 | 0.2465 | 0.2483 | -0.00183 | [-0.0037, -0.0001] | [-0.0037, -0.0002] | -0.00380 | 1.0000 |
| 35_70/total | v496_core | YES | 2624 | 0.2462 | 0.2480 | -0.00183 | [-0.0037, -0.0001] | [-0.0036, -0.0001] | -0.00379 | 1.0000 |
| 35_70/total | v496_core | NO | 2630 | 0.2468 | 0.2486 | -0.00184 | [-0.0037, -0.0000] | [-0.0037, -0.0002] | -0.00381 | 1.0000 |
| 35_70/total | v496_core | BACKUP_ANY | 3311 | 0.2463 | 0.2490 | -0.00276 | [-0.0052, -0.0002] | [-0.0054, -0.0003] | -0.00571 | 1.0000 |
| 35_70/total | v496_core | BACKUP_TEAM | 3311 | 0.2463 | 0.2490 | -0.00276 | [-0.0052, -0.0002] | [-0.0054, -0.0003] | -0.00571 | 1.0000 |
| 35_70/total | v496_core | GSAX_GAP_HIGH | 1911 | 0.2486 | 0.2499 | -0.00129 | [-0.0043, +0.0016] | [-0.0042, +0.0015] | -0.00267 | 1.0000 |
| 35_70/total | v496_goalie | ALL | 5254 | 0.2465 | 0.2501 | -0.00362 | [-0.0062, -0.0010] | [-0.0063, -0.0011] | -0.00768 | 1.0000 |
| 35_70/total | v496_goalie | YES | 2624 | 0.2462 | 0.2498 | -0.00362 | [-0.0064, -0.0009] | [-0.0061, -0.0012] | -0.00769 | 1.0000 |
| 35_70/total | v496_goalie | NO | 2630 | 0.2468 | 0.2504 | -0.00361 | [-0.0064, -0.0008] | [-0.0062, -0.0011] | -0.00768 | 1.0000 |
| 35_70/total | v496_goalie | BACKUP_ANY | 3311 | 0.2463 | 0.2523 | -0.00606 | [-0.0096, -0.0025] | [-0.0099, -0.0023] | -0.01274 | 1.0000 |
| 35_70/total | v496_goalie | BACKUP_TEAM | 3311 | 0.2463 | 0.2523 | -0.00606 | [-0.0096, -0.0025] | [-0.0099, -0.0023] | -0.01274 | 1.0000 |
| 35_70/total | v496_goalie | GSAX_GAP_HIGH | 1911 | 0.2486 | 0.2518 | -0.00318 | [-0.0079, +0.0014] | [-0.0075, +0.0012] | -0.00715 | 1.0000 |
| 35_70/total | v496_full | ALL | 5254 | 0.2465 | 0.2512 | -0.00475 | [-0.0085, -0.0007] | [-0.0091, -0.0007] | -0.01045 | 1.0000 |
| 35_70/total | v496_full | YES | 2624 | 0.2462 | 0.2510 | -0.00477 | [-0.0087, -0.0008] | [-0.0091, -0.0009] | -0.01047 | 1.0000 |
| 35_70/total | v496_full | NO | 2630 | 0.2468 | 0.2515 | -0.00474 | [-0.0088, -0.0008] | [-0.0089, -0.0005] | -0.01042 | 1.0000 |
| 35_70/total | v496_full | BACKUP_ANY | 3311 | 0.2463 | 0.2526 | -0.00632 | [-0.0111, -0.0019] | [-0.0116, -0.0012] | -0.01356 | 1.0000 |
| 35_70/total | v496_full | BACKUP_TEAM | 3311 | 0.2463 | 0.2526 | -0.00632 | [-0.0111, -0.0019] | [-0.0116, -0.0012] | -0.01356 | 1.0000 |
| 35_70/total | v496_full | GSAX_GAP_HIGH | 1911 | 0.2486 | 0.2528 | -0.00412 | [-0.0109, +0.0024] | [-0.0106, +0.0021] | -0.00963 | 1.0000 |

- B1_cont Gaussian strawman contrast: `{"35_70__total": {"n": 5254, "brier_b1_market_close": 0.24649, "brier_b1_cont_gaussian": 0.253941, "logloss_b1_market_close": 0.686102, "logloss_b1_cont_gaussian": 0.703088}, "35_70__spread": {"n": 2746, "brier_b1_market_close": 0.23495, "brier_b1_cont_gaussian": 0.244988, "logloss_b1_market_close": 0.662631, "logloss_b1_cont_gaussian": 0.687587}, "75_89__total": {"n": 5124, "brier_b1_market_close": 0.157614, "brier_b1_cont_gaussian": 0.162662, "logloss_b1_market_close": 0.493364, "logloss_b1_cont_gaussian": 0.521787}, "75_89__spread": {"n": 2219, "brier_b1_market_close": 0.153834, "brier_b1_cont_gaussian": 0.163791, "logloss_b1_market_close": 0.484999, "logloss_b1_cont_gaussian": 0.533131}}`

### F2 (['2023-24', '2024-25'] -> ['2025-26'])

| Band/Market | Model | Arm | n | B1 Brier | Model Brier | dBrier | CI(gid) | dBrier CI(date) | dLogLoss | q_bh(gid) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---:|
| 35_70/spread | v496_core | ALL | 2504 | 0.2215 | 0.2215 | -0.00000 | [-0.0016, +0.0015] | [-0.0017, +0.0016] | -0.00008 | 1.0000 |
| 35_70/spread | v496_core | YES | 891 | 0.2256 | 0.2254 | 0.00026 | [-0.0017, +0.0022] | [-0.0019, +0.0022] | 0.00052 | 1.0000 |
| 35_70/spread | v496_core | NO | 1613 | 0.2193 | 0.2194 | -0.00015 | [-0.0017, +0.0014] | [-0.0018, +0.0015] | -0.00041 | 1.0000 |
| 35_70/spread | v496_core | BACKUP_ANY | 1688 | 0.2214 | 0.2219 | -0.00052 | [-0.0029, +0.0016] | [-0.0030, +0.0017] | -0.00121 | 1.0000 |
| 35_70/spread | v496_core | BACKUP_TEAM | 982 | 0.2244 | 0.2257 | -0.00131 | [-0.0046, +0.0017] | [-0.0049, +0.0022] | -0.00281 | 1.0000 |
| 35_70/spread | v496_core | GSAX_GAP_HIGH | 1222 | 0.2218 | 0.2229 | -0.00103 | [-0.0040, +0.0013] | [-0.0039, +0.0019] | -0.00241 | 1.0000 |
| 35_70/spread | v496_goalie | ALL | 2504 | 0.2215 | 0.2227 | -0.00119 | [-0.0031, +0.0007] | [-0.0032, +0.0009] | -0.00265 | 1.0000 |
| 35_70/spread | v496_goalie | YES | 891 | 0.2256 | 0.2264 | -0.00081 | [-0.0033, +0.0015] | [-0.0033, +0.0014] | -0.00177 | 1.0000 |
| 35_70/spread | v496_goalie | NO | 1613 | 0.2193 | 0.2207 | -0.00140 | [-0.0033, +0.0005] | [-0.0035, +0.0006] | -0.00314 | 1.0000 |
| 35_70/spread | v496_goalie | BACKUP_ANY | 1688 | 0.2214 | 0.2236 | -0.00227 | [-0.0051, +0.0003] | [-0.0053, +0.0004] | -0.00501 | 1.0000 |
| 35_70/spread | v496_goalie | BACKUP_TEAM | 982 | 0.2244 | 0.2265 | -0.00201 | [-0.0062, +0.0016] | [-0.0062, +0.0022] | -0.00432 | 1.0000 |
| 35_70/spread | v496_goalie | GSAX_GAP_HIGH | 1222 | 0.2218 | 0.2240 | -0.00212 | [-0.0055, +0.0009] | [-0.0053, +0.0012] | -0.00475 | 1.0000 |
| 35_70/spread | v496_full | ALL | 2504 | 0.2215 | 0.2222 | -0.00071 | [-0.0032, +0.0017] | [-0.0032, +0.0020] | -0.00140 | 1.0000 |
| 35_70/spread | v496_full | YES | 891 | 0.2256 | 0.2258 | -0.00015 | [-0.0033, +0.0027] | [-0.0034, +0.0030] | -0.00003 | 1.0000 |
| 35_70/spread | v496_full | NO | 1613 | 0.2193 | 0.2203 | -0.00102 | [-0.0033, +0.0013] | [-0.0036, +0.0014] | -0.00216 | 1.0000 |
| 35_70/spread | v496_full | BACKUP_ANY | 1688 | 0.2214 | 0.2238 | -0.00241 | [-0.0056, +0.0006] | [-0.0057, +0.0007] | -0.00509 | 1.0000 |
| 35_70/spread | v496_full | BACKUP_TEAM | 982 | 0.2244 | 0.2273 | -0.00287 | [-0.0075, +0.0014] | [-0.0074, +0.0014] | -0.00594 | 1.0000 |
| 35_70/spread | v496_full | GSAX_GAP_HIGH | 1222 | 0.2218 | 0.2237 | -0.00190 | [-0.0059, +0.0019] | [-0.0060, +0.0026] | -0.00403 | 1.0000 |
| 35_70/total | v496_core | ALL | 5256 | 0.2465 | 0.2483 | -0.00173 | [-0.0038, +0.0003] | [-0.0036, +0.0002] | -0.00369 | 1.0000 |
| 35_70/total | v496_core | YES | 2625 | 0.2466 | 0.2483 | -0.00172 | [-0.0038, +0.0002] | [-0.0037, +0.0002] | -0.00367 | 1.0000 |
| 35_70/total | v496_core | NO | 2631 | 0.2465 | 0.2483 | -0.00174 | [-0.0038, +0.0002] | [-0.0038, +0.0002] | -0.00372 | 1.0000 |
| 35_70/total | v496_core | BACKUP_ANY | 3528 | 0.2464 | 0.2485 | -0.00211 | [-0.0048, +0.0005] | [-0.0046, +0.0003] | -0.00453 | 1.0000 |
| 35_70/total | v496_core | BACKUP_TEAM | 3528 | 0.2464 | 0.2485 | -0.00211 | [-0.0048, +0.0005] | [-0.0046, +0.0003] | -0.00453 | 1.0000 |
| 35_70/total | v496_core | GSAX_GAP_HIGH | 2565 | 0.2460 | 0.2497 | -0.00372 | [-0.0070, -0.0006] | [-0.0073, -0.0003] | -0.00773 | 1.0000 |
| 35_70/total | v496_goalie | ALL | 5256 | 0.2465 | 0.2529 | -0.00637 | [-0.0097, -0.0030] | [-0.0097, -0.0029] | -0.01362 | 1.0000 |
| 35_70/total | v496_goalie | YES | 2625 | 0.2466 | 0.2529 | -0.00639 | [-0.0099, -0.0031] | [-0.0099, -0.0029] | -0.01366 | 1.0000 |
| 35_70/total | v496_goalie | NO | 2631 | 0.2465 | 0.2529 | -0.00634 | [-0.0098, -0.0029] | [-0.0097, -0.0031] | -0.01357 | 1.0000 |
| 35_70/total | v496_goalie | BACKUP_ANY | 3528 | 0.2464 | 0.2531 | -0.00679 | [-0.0111, -0.0026] | [-0.0112, -0.0029] | -0.01455 | 1.0000 |
| 35_70/total | v496_goalie | BACKUP_TEAM | 3528 | 0.2464 | 0.2531 | -0.00679 | [-0.0111, -0.0026] | [-0.0112, -0.0029] | -0.01455 | 1.0000 |
| 35_70/total | v496_goalie | GSAX_GAP_HIGH | 2565 | 0.2460 | 0.2613 | -0.01525 | [-0.0215, -0.0090] | [-0.0219, -0.0085] | -0.03236 | 1.0000 |
| 35_70/total | v496_full | ALL | 5256 | 0.2465 | 0.2586 | -0.01207 | [-0.0165, -0.0075] | [-0.0170, -0.0072] | -0.02656 | 1.0000 |
| 35_70/total | v496_full | YES | 2625 | 0.2466 | 0.2586 | -0.01206 | [-0.0168, -0.0075] | [-0.0169, -0.0074] | -0.02655 | 1.0000 |
| 35_70/total | v496_full | NO | 2631 | 0.2465 | 0.2586 | -0.01207 | [-0.0168, -0.0074] | [-0.0168, -0.0075] | -0.02658 | 1.0000 |
| 35_70/total | v496_full | BACKUP_ANY | 3528 | 0.2464 | 0.2567 | -0.01038 | [-0.0160, -0.0052] | [-0.0156, -0.0051] | -0.02286 | 1.0000 |
| 35_70/total | v496_full | BACKUP_TEAM | 3528 | 0.2464 | 0.2567 | -0.01038 | [-0.0160, -0.0052] | [-0.0156, -0.0051] | -0.02286 | 1.0000 |
| 35_70/total | v496_full | GSAX_GAP_HIGH | 2565 | 0.2460 | 0.2647 | -0.01870 | [-0.0264, -0.0110] | [-0.0270, -0.0103] | -0.04144 | 1.0000 |

- B1_cont Gaussian strawman contrast: `{"35_70__total": {"n": 5256, "brier_b1_market_close": 0.246535, "brier_b1_cont_gaussian": 0.252425, "logloss_b1_market_close": 0.686174, "logloss_b1_cont_gaussian": 0.699833}, "35_70__spread": {"n": 2504, "brier_b1_market_close": 0.221528, "brier_b1_cont_gaussian": 0.224916, "logloss_b1_market_close": 0.635053, "logloss_b1_cont_gaussian": 0.644502}, "75_89__total": {"n": 4982, "brier_b1_market_close": 0.147368, "brier_b1_cont_gaussian": 0.151474, "logloss_b1_market_close": 0.469448, "logloss_b1_cont_gaussian": 0.491259}, "75_89__spread": {"n": 2499, "brier_b1_market_close": 0.150876, "brier_b1_cont_gaussian": 0.159108, "logloss_b1_market_close": 0.479301, "logloss_b1_cont_gaussian": 0.5238}}`

## 4. F3 real Kalshi results (Dec-2026)

| Band/Market | Model | Arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | ROI CI(date) | B1 Brier | Model Brier | dBrier | q_bh(gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| 35_70/total | v496_core | ALL | 493 | 16 | 0.5030 | 0.5127 | -0.0557 | [-0.0733, -0.0405] | [-0.0714, -0.0408] | 0.2372 | 0.2380 | -0.00080 | 1.0000 |
| 35_70/total | v496_core | YES | 243 | 16 | 0.5514 | 0.5277 | 0.0068 | [-0.1354, +0.1535] | [-0.0941, +0.1349] | 0.2353 | 0.2361 | -0.00080 | 1.0000 |
| 35_70/total | v496_core | NO | 250 | 16 | 0.4560 | 0.4982 | -0.1200 | [-0.2731, +0.0349] | [-0.2597, -0.0080] | 0.2390 | 0.2398 | -0.00080 | 1.0000 |
| 35_70/total | v496_core | BACKUP_ANY | 318 | 16 | 0.5063 | 0.5142 | -0.0522 | [-0.0737, -0.0326] | [-0.0723, -0.0276] | 0.2401 | 0.2395 | 0.00063 | 1.0000 |
| 35_70/total | v496_core | BACKUP_TEAM | 318 | 16 | 0.5063 | 0.5142 | -0.0522 | [-0.0737, -0.0326] | [-0.0723, -0.0276] | 0.2401 | 0.2395 | 0.00063 | 1.0000 |
| 35_70/total | v496_core | GSAX_GAP_HIGH | 241 | 16 | 0.5021 | 0.5117 | -0.0558 | [-0.0791, -0.0345] | [-0.0723, -0.0371] | 0.2283 | 0.2259 | 0.00243 | 1.0000 |
| 35_70/total | v496_core | CONFIRMED_PRETIP | 61 | 5 | 0.4918 | 0.5080 | -0.0686 | [-0.1079, -0.0476] | [-0.1280, -0.0476] | 0.2458 | 0.2455 | 0.00028 | 1.0000 |
| 35_70/total | v496_goalie | ALL | 493 | 16 | 0.5030 | 0.5127 | -0.0557 | [-0.0733, -0.0405] | [-0.0714, -0.0408] | 0.2372 | 0.2391 | -0.00194 | 1.0000 |
| 35_70/total | v496_goalie | YES | 243 | 16 | 0.5514 | 0.5277 | 0.0068 | [-0.1354, +0.1535] | [-0.0941, +0.1349] | 0.2353 | 0.2370 | -0.00170 | 1.0000 |
| 35_70/total | v496_goalie | NO | 250 | 16 | 0.4560 | 0.4982 | -0.1200 | [-0.2731, +0.0349] | [-0.2597, -0.0080] | 0.2390 | 0.2411 | -0.00216 | 1.0000 |
| 35_70/total | v496_goalie | BACKUP_ANY | 318 | 16 | 0.5063 | 0.5142 | -0.0522 | [-0.0737, -0.0326] | [-0.0723, -0.0276] | 0.2401 | 0.2396 | 0.00051 | 1.0000 |
| 35_70/total | v496_goalie | BACKUP_TEAM | 318 | 16 | 0.5063 | 0.5142 | -0.0522 | [-0.0737, -0.0326] | [-0.0723, -0.0276] | 0.2401 | 0.2396 | 0.00051 | 1.0000 |
| 35_70/total | v496_goalie | GSAX_GAP_HIGH | 241 | 16 | 0.5021 | 0.5117 | -0.0558 | [-0.0791, -0.0345] | [-0.0723, -0.0371] | 0.2283 | 0.2251 | 0.00324 | 1.0000 |
| 35_70/total | v496_goalie | CONFIRMED_PRETIP | 61 | 5 | 0.4918 | 0.5080 | -0.0686 | [-0.1079, -0.0476] | [-0.1280, -0.0476] | 0.2458 | 0.2594 | -0.01354 | 1.0000 |
| 35_70/total | v496_full | ALL | 493 | 16 | 0.5030 | 0.5127 | -0.0557 | [-0.0733, -0.0405] | [-0.0714, -0.0408] | 0.2372 | 0.2407 | -0.00357 | 1.0000 |
| 35_70/total | v496_full | YES | 243 | 16 | 0.5514 | 0.5277 | 0.0068 | [-0.1354, +0.1535] | [-0.0941, +0.1349] | 0.2353 | 0.2387 | -0.00342 | 1.0000 |
| 35_70/total | v496_full | NO | 250 | 16 | 0.4560 | 0.4982 | -0.1200 | [-0.2731, +0.0349] | [-0.2597, -0.0080] | 0.2390 | 0.2427 | -0.00371 | 1.0000 |
| 35_70/total | v496_full | BACKUP_ANY | 318 | 16 | 0.5063 | 0.5142 | -0.0522 | [-0.0737, -0.0326] | [-0.0723, -0.0276] | 0.2401 | 0.2371 | 0.00300 | 1.0000 |
| 35_70/total | v496_full | BACKUP_TEAM | 318 | 16 | 0.5063 | 0.5142 | -0.0522 | [-0.0737, -0.0326] | [-0.0723, -0.0276] | 0.2401 | 0.2371 | 0.00300 | 1.0000 |
| 35_70/total | v496_full | GSAX_GAP_HIGH | 241 | 16 | 0.5021 | 0.5117 | -0.0558 | [-0.0791, -0.0345] | [-0.0723, -0.0371] | 0.2283 | 0.2279 | 0.00044 | 1.0000 |
| 35_70/total | v496_full | CONFIRMED_PRETIP | 61 | 5 | 0.4918 | 0.5080 | -0.0686 | [-0.1079, -0.0476] | [-0.1280, -0.0476] | 0.2458 | 0.2506 | -0.00473 | 1.0000 |
| 35_70/spread | v496_core | ALL | 240 | 16 | 0.5250 | 0.5337 | -0.0518 | [-0.0958, -0.0089] | [-0.0946, -0.0055] | 0.2361 | 0.2390 | -0.00281 | 1.0000 |
| 35_70/spread | v496_core | YES | 101 | 16 | 0.4356 | 0.4158 | -0.0005 | [-0.2436, +0.2357] | [-0.2542, +0.2417] | 0.2381 | 0.2414 | -0.00331 | 1.0000 |
| 35_70/spread | v496_core | NO | 139 | 16 | 0.5899 | 0.6193 | -0.0772 | [-0.2147, +0.0632] | [-0.2295, +0.1030] | 0.2347 | 0.2372 | -0.00245 | 1.0000 |
| 35_70/spread | v496_core | BACKUP_ANY | 151 | 16 | 0.5364 | 0.5346 | -0.0328 | [-0.0911, +0.0190] | [-0.0777, +0.0159] | 0.2163 | 0.2171 | -0.00085 | 1.0000 |
| 35_70/spread | v496_core | BACKUP_TEAM | 84 | 15 | 0.5357 | 0.5479 | -0.0566 | [-0.1490, +0.0274] | [-0.1321, +0.0217] | 0.2125 | 0.2163 | -0.00380 | 1.0000 |
| 35_70/spread | v496_core | GSAX_GAP_HIGH | 120 | 16 | 0.5083 | 0.5262 | -0.0694 | [-0.1297, -0.0166] | [-0.1271, -0.0059] | 0.2366 | 0.2394 | -0.00282 | 1.0000 |
| 35_70/spread | v496_core | CONFIRMED_PRETIP | 45 | 5 | 0.5333 | 0.5420 | -0.0510 | [-0.1748, +0.0514] | [-0.1071, +0.0669] | 0.2243 | 0.2253 | -0.00106 | 1.0000 |
| 35_70/spread | v496_goalie | ALL | 240 | 16 | 0.5250 | 0.5337 | -0.0518 | [-0.0958, -0.0089] | [-0.0946, -0.0055] | 0.2361 | 0.2395 | -0.00334 | 1.0000 |
| 35_70/spread | v496_goalie | YES | 101 | 16 | 0.4356 | 0.4158 | -0.0005 | [-0.2436, +0.2357] | [-0.2542, +0.2417] | 0.2381 | 0.2417 | -0.00361 | 1.0000 |
| 35_70/spread | v496_goalie | NO | 139 | 16 | 0.5899 | 0.6193 | -0.0772 | [-0.2147, +0.0632] | [-0.2295, +0.1030] | 0.2347 | 0.2379 | -0.00314 | 1.0000 |
| 35_70/spread | v496_goalie | BACKUP_ANY | 151 | 16 | 0.5364 | 0.5346 | -0.0328 | [-0.0911, +0.0190] | [-0.0777, +0.0159] | 0.2163 | 0.2176 | -0.00132 | 1.0000 |
| 35_70/spread | v496_goalie | BACKUP_TEAM | 84 | 15 | 0.5357 | 0.5479 | -0.0566 | [-0.1490, +0.0274] | [-0.1321, +0.0217] | 0.2125 | 0.2166 | -0.00417 | 1.0000 |
| 35_70/spread | v496_goalie | GSAX_GAP_HIGH | 120 | 16 | 0.5083 | 0.5262 | -0.0694 | [-0.1297, -0.0166] | [-0.1271, -0.0059] | 0.2366 | 0.2391 | -0.00249 | 1.0000 |
| 35_70/spread | v496_goalie | CONFIRMED_PRETIP | 45 | 5 | 0.5333 | 0.5420 | -0.0510 | [-0.1748, +0.0514] | [-0.1071, +0.0669] | 0.2243 | 0.2246 | -0.00035 | 1.0000 |
| 35_70/spread | v496_full | ALL | 240 | 16 | 0.5250 | 0.5337 | -0.0518 | [-0.0958, -0.0089] | [-0.0946, -0.0055] | 0.2361 | 0.2364 | -0.00031 | 1.0000 |
| 35_70/spread | v496_full | YES | 101 | 16 | 0.4356 | 0.4158 | -0.0005 | [-0.2436, +0.2357] | [-0.2542, +0.2417] | 0.2381 | 0.2388 | -0.00077 | 1.0000 |
| 35_70/spread | v496_full | NO | 139 | 16 | 0.5899 | 0.6193 | -0.0772 | [-0.2147, +0.0632] | [-0.2295, +0.1030] | 0.2347 | 0.2347 | 0.00002 | 1.0000 |
| 35_70/spread | v496_full | BACKUP_ANY | 151 | 16 | 0.5364 | 0.5346 | -0.0328 | [-0.0911, +0.0190] | [-0.0777, +0.0159] | 0.2163 | 0.2176 | -0.00131 | 1.0000 |
| 35_70/spread | v496_full | BACKUP_TEAM | 84 | 15 | 0.5357 | 0.5479 | -0.0566 | [-0.1490, +0.0274] | [-0.1321, +0.0217] | 0.2125 | 0.2154 | -0.00292 | 1.0000 |
| 35_70/spread | v496_full | GSAX_GAP_HIGH | 120 | 16 | 0.5083 | 0.5262 | -0.0694 | [-0.1297, -0.0166] | [-0.1271, -0.0059] | 0.2366 | 0.2355 | 0.00103 | 1.0000 |
| 35_70/spread | v496_full | CONFIRMED_PRETIP | 45 | 5 | 0.5333 | 0.5420 | -0.0510 | [-0.1748, +0.0514] | [-0.1071, +0.0669] | 0.2243 | 0.2249 | -0.00066 | 1.0000 |
| 75_89/total | v496_core | ALL | 383 | 16 | 0.8120 | 0.8215 | -0.0296 | [-0.0839, +0.0208] | [-0.0791, +0.0159] | 0.1509 | 0.1515 | -0.00060 | 1.0000 |
| 75_89/total | v496_core | YES | 201 | 16 | 0.8308 | 0.8332 | -0.0198 | [-0.1056, +0.0572] | [-0.0764, +0.0409] | 0.1397 | 0.1395 | 0.00020 | 1.0000 |
| 75_89/total | v496_core | NO | 182 | 16 | 0.7912 | 0.8086 | -0.0408 | [-0.1386, +0.0480] | [-0.1153, +0.0261] | 0.1633 | 0.1647 | -0.00147 | 1.0000 |
| 75_89/total | v496_core | BACKUP_ANY | 239 | 16 | 0.8201 | 0.8225 | -0.0211 | [-0.0875, +0.0430] | [-0.0766, +0.0335] | 0.1470 | 0.1472 | -0.00025 | 1.0000 |
| 75_89/total | v496_core | BACKUP_TEAM | 239 | 16 | 0.8201 | 0.8225 | -0.0211 | [-0.0875, +0.0430] | [-0.0766, +0.0335] | 0.1470 | 0.1472 | -0.00025 | 1.0000 |
| 75_89/total | v496_core | GSAX_GAP_HIGH | 186 | 16 | 0.8548 | 0.8217 | 0.0213 | [-0.0523, +0.0901] | [-0.0622, +0.0836] | 0.1246 | 0.1244 | 0.00015 | 1.0000 |
| 75_89/total | v496_core | CONFIRMED_PRETIP | 52 | 5 | 0.8462 | 0.8187 | 0.0143 | [-0.1204, +0.1359] | [-0.1191, +0.1618] | 0.1286 | 0.1277 | 0.00095 | 1.0000 |
| 75_89/total | v496_goalie | ALL | 383 | 16 | 0.8120 | 0.8215 | -0.0296 | [-0.0839, +0.0208] | [-0.0791, +0.0159] | 0.1509 | 0.1513 | -0.00040 | 1.0000 |
| 75_89/total | v496_goalie | YES | 201 | 16 | 0.8308 | 0.8332 | -0.0198 | [-0.1056, +0.0572] | [-0.0764, +0.0409] | 0.1397 | 0.1394 | 0.00026 | 1.0000 |
| 75_89/total | v496_goalie | NO | 182 | 16 | 0.7912 | 0.8086 | -0.0408 | [-0.1386, +0.0480] | [-0.1153, +0.0261] | 0.1633 | 0.1644 | -0.00112 | 1.0000 |
| 75_89/total | v496_goalie | BACKUP_ANY | 239 | 16 | 0.8201 | 0.8225 | -0.0211 | [-0.0875, +0.0430] | [-0.0766, +0.0335] | 0.1470 | 0.1464 | 0.00059 | 1.0000 |
| 75_89/total | v496_goalie | BACKUP_TEAM | 239 | 16 | 0.8201 | 0.8225 | -0.0211 | [-0.0875, +0.0430] | [-0.0766, +0.0335] | 0.1470 | 0.1464 | 0.00059 | 1.0000 |
| 75_89/total | v496_goalie | GSAX_GAP_HIGH | 186 | 16 | 0.8548 | 0.8217 | 0.0213 | [-0.0523, +0.0901] | [-0.0622, +0.0836] | 0.1246 | 0.1232 | 0.00139 | 1.0000 |
| 75_89/total | v496_goalie | CONFIRMED_PRETIP | 52 | 5 | 0.8462 | 0.8187 | 0.0143 | [-0.1204, +0.1359] | [-0.1191, +0.1618] | 0.1286 | 0.1273 | 0.00129 | 1.0000 |
| 75_89/total | v496_full | ALL | 383 | 16 | 0.8120 | 0.8215 | -0.0296 | [-0.0839, +0.0208] | [-0.0791, +0.0159] | 0.1509 | 0.1519 | -0.00103 | 1.0000 |
| 75_89/total | v496_full | YES | 201 | 16 | 0.8308 | 0.8332 | -0.0198 | [-0.1056, +0.0572] | [-0.0764, +0.0409] | 0.1397 | 0.1395 | 0.00016 | 1.0000 |
| 75_89/total | v496_full | NO | 182 | 16 | 0.7912 | 0.8086 | -0.0408 | [-0.1386, +0.0480] | [-0.1153, +0.0261] | 0.1633 | 0.1656 | -0.00235 | 1.0000 |
| 75_89/total | v496_full | BACKUP_ANY | 239 | 16 | 0.8201 | 0.8225 | -0.0211 | [-0.0875, +0.0430] | [-0.0766, +0.0335] | 0.1470 | 0.1470 | -0.00002 | 1.0000 |

## 5. Maker fill-conditional diagnostic

- `{"available": true, "source": "fbq404_work/shadow_sim.parquet", "n_rows_total": 9989, "n_rows_nhl": 564, "nhl_series_counts": {"KXNHLPTS": 564}, "panel_tickers": 1507, "overlap_rows_nhl_panel": 0, "overlap_frac_nhl": 0.0, "target_series": ["KXNHLTOTAL", "KXNHLSPREAD"], "note": "shadow_sim.parquet contains no KXNHLTOTAL/KXNHLSPREAD rows; zero overlap with this study's game-line panel. No maker-priced ROI/EDGE claim is made. maker_fill_simulator.standardize_shadow_cache was still run per guardrail 3."}`

## 6. Multiplicity, gates & verdict

- Formal cells: **681**; BH q<=0.05 (gid/date): **0/0**; Holm <=0.05 (gid/date): **0/0**.
- Gates: EDGE=False, DEPLOYABLE_FIX=False, verdict=**NO EDGE**; edge_hits=0, deployable_hits=0.

## 7. Frozen evaluator + blind recompute

- Primary row variant: `FBQ496_F3_v496_full_35_70_ALL` (733 rows, 16 dates)
- frozen_evaluator: `{"preds_rows": 733, "variant": "FBQ496_F3_v496_full_35_70_ALL", "n_dates": 16, "metrics": {"n": 733, "n_priced": 733, "hit_rate": 0.5102319236016372, "roi_pre_fee": -0.02730578619071424, "roi_post_fee": -0.06367308137916602, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.23933540149994145, "brier_market": 0.23690477489768078, "brier_skill_vs_market": -0.010259930823726338, "log_loss": 0.6714302955180194}}`
- blind_recompute: `{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 733, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 733, "claimed": 733.0, "units": "count", "recomputed": 733, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.5102319236016372, "claimed": 0.5102319236016372, "units": "fraction", "recomputed": 0.5102319236016372, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.06367308137916602, "claimed": -0.06367308137916602, "units": "fraction", "recomputed": -0.06367308137916602, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.23933540149994145, "claimed": 0.23933540149994145, "units": "fraction", "recomputed": 0.23933540149994145, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recogniz`
- Temp prediction CSV/JSON deleted after evaluation.

## 8. Guardrail audit & reproducibility

- Real-vig closing anchors only for F1/F2; `translated_main_fair` rows used = 0; no synthetic-ask ROI claim.
- F3 uses real Kalshi asks from quote_time_log + results.jsonl, ET `slate_date` from game_start_utc, spread<=0.05, exact ceil taker fees, DNP/scalar excluded, Nov 28-29 excluded; full 15+ ET dates / 23k+ legs gate checked.
- Maker diagnostic ran `maker_fill_simulator.py` standardization on `fbq404_work/shadow_sim.parquet`; zero KXNHLTOTAL/KXNHLSPREAD overlap; no maker ROI claim.
- Read-only derived files only; SQLite not opened/written; no live wiring/bets/APIs/secrets/git push.
- Strict confirmed pre-tip limitation: only a subset of F3 dates have pre-tip confirmed starter snapshots (near_tip JSONs + Dec 9 DFO rankings); other dates use retrospective box-score starter identity (CTK) as documented, and the F3 CONFIRMED_PRETIP arm isolates strictly confirmed legs.

- Script: `research/freebuff_runs/fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads.py`; metrics JSON: `fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads.json`; report: `fbq496_nhl_goalie_gsax_backup_shock_alt_totals_spreads.md`.