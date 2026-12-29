# FBQ-635: NBA Live Microstructure: Heavy 1H Minutes Load (>=21 min in 1H) + B2B Fatigue -> 2H Scoring Efficiency Drop & Alt-Total UNDER

- Study: `FBQ-635` | generated 2026-12-26T03:55:39Z | seed 6352026 | B=2000 gid/ET-date clustered bootstrap | BH/Holm across formal tests
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests=165, BH<=0.05=0, Holm<=0.05=0, coverage_gate=True

## Hypothesis & Design
- Literal live hypothesis: starters riding >=21/24 1H minutes, especially B2B/3-in-4, suffer Q3/Q4 efficiency drop -> player-PTS UNDER (alt-total analogue).
- **Arm A (formal, tradable):** causal PREgame heavy-load proxy (starter & prior min_mean>=30/32, pct_min24, prior-10 mins, lagged heavy) x fatigue (b2b|3-in-4), UNDER side, F1 (2023-24->2024-25) & F2 (->2025-26) vs B1_market_close=real-vig consensus_main nv_over (pu/po asks); F3 Dec-2026 real Kalshi T-60 asks/mids (spread<=0.05, exact ceil fees, DNP excl, ET slate_date from game_start_utc). OffsetLogit over logit(B1/Kalshi-mid).
- **Arm B (mechanism, supplementary):** PBP substitution tracking (2025-26 slim + 2026-27 raw) min_1H/min_2H & pts_1H/pts_2H; heavy1H>=21 x fatigue -> 2H pts/36 drop. No live ask exists, so Arm B cannot certify tradable EDGE (applying 1H state to pregame ask would be lookahead).
- Creative t2735u candidates WF-tested univariately on primary cell (see JSON `t2735u`). Placebo OVER cell included. H29 1.0854 RFQ cut: N/A to single-leg taker ROI (no parlay multiplier applied); no combo EDGE claimed.

## Coverage / Audit
- Hist real-vig panel rows=73,146, seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1284, range=['2023-10-24', '2026-04-12']; banned translated_main_fair available=631,421, used=0; consensus_main available=147,886.
- PBP: games=1690 {'2025-26': 1237, '2026-27': 453}, starter games=855, player rows=34,828. Player PBP only 2025-26/2026-27.
- F3: settled NBA-prop tickers Dec=13539, ET dates=17; featured rows=13400, tickers=13400, ET dates=17, games=105, range=['2026-12-03', '2026-12-25'], DNP excluded=0, unmatched_box=0, main=5064, pbp_tendency_cov=0.946, prior10_cov=1.000.
- Live quotes: zero in-game NBA prop quotes (quote_time_log pregame only; minutes_to_tip min in entry=16.71). F3 is labeled pregame-proxy.

## F1/F2 OOS vs B1_market_close (real-vig consensus_main)
| Fold | Cell | Model | n | B1Brier | ModBrier | dBrier | CIgidB | CIdateB | dLL | CIgidLL | qBH_brier |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | PTS_U_HEAVY_B2B | M_CORE | 604 | 0.2488 | 0.2519 | 0.00304 | [-0.0008, 0.0068] | [-0.0009, 0.0068] | 0.00616 | [-0.0015, 0.0137] | 1.0000 |
| F1 | PTS_U_HEAVY_B2B | M_CREATIVE | 604 | 0.2488 | 0.2544 | 0.00561 | [0.0006, 0.0108] | [0.0009, 0.0108] | 0.01152 | [0.0013, 0.0221] | 1.0000 |
| F1 | PTS_U_HEAVY32_B2B | M_CORE | 425 | 0.2488 | 0.2511 | 0.00229 | [-0.0032, 0.0078] | [-0.0030, 0.0075] | 0.00471 | [-0.0066, 0.0160] | 1.0000 |
| F1 | PTS_U_HEAVY32_B2B | M_CREATIVE | 425 | 0.2488 | 0.2551 | 0.00634 | [-0.0009, 0.0133] | [-0.0004, 0.0138] | 0.01307 | [-0.0018, 0.0275] | 1.0000 |
| F1 | PTS_U_HEAVY_ALL | M_CORE | 2098 | 0.2498 | 0.2500 | 0.00026 | [-0.0007, 0.0012] | [-0.0007, 0.0013] | 0.00052 | [-0.0014, 0.0025] | 1.0000 |
| F1 | PTS_U_HEAVY_ALL | M_CREATIVE | 2098 | 0.2498 | 0.2512 | 0.00146 | [-0.0000, 0.0030] | [-0.0000, 0.0029] | 0.00296 | [-0.0001, 0.0061] | 1.0000 |
| F1 | ALL_U_HEAVY_B2B | M_CORE | 2383 | 0.2477 | 0.2483 | 0.00069 | [-0.0004, 0.0017] | [-0.0003, 0.0017] | 0.00136 | [-0.0008, 0.0035] | 1.0000 |
| F1 | ALL_U_HEAVY_B2B | M_CREATIVE | 2383 | 0.2477 | 0.2498 | 0.00216 | [0.0002, 0.0042] | [-0.0000, 0.0044] | 0.00441 | [0.0004, 0.0086] | 1.0000 |
| F1 | PTS_U_STARTER_B2B | M_CORE | 1233 | 0.2484 | 0.2499 | 0.00154 | [-0.0009, 0.0041] | [-0.0009, 0.0041] | 0.00311 | [-0.0019, 0.0083] | 1.0000 |
| F1 | PTS_U_STARTER_B2B | M_CREATIVE | 1233 | 0.2484 | 0.2499 | 0.00157 | [-0.0013, 0.0045] | [-0.0011, 0.0044] | 0.00316 | [-0.0028, 0.0091] | 1.0000 |
| F1 | PTS_O_HEAVY_B2B_PLACEBO | M_CORE | 604 | 0.2488 | 0.2517 | 0.00290 | [-0.0009, 0.0068] | [-0.0010, 0.0068] | 0.00588 | [-0.0019, 0.0137] | 1.0000 |
| F1 | PTS_O_HEAVY_B2B_PLACEBO | M_CREATIVE | 604 | 0.2488 | 0.2543 | 0.00549 | [0.0007, 0.0102] | [0.0006, 0.0103] | 0.01128 | [0.0016, 0.0208] | 1.0000 |
| F2 | PTS_U_HEAVY_B2B | M_CORE | 529 | 0.2493 | 0.2475 | -0.00175 | [-0.0039, 0.0003] | [-0.0038, 0.0003] | -0.00351 | [-0.0079, 0.0005] | 0.8136 |
| F2 | PTS_U_HEAVY_B2B | M_CREATIVE | 529 | 0.2493 | 0.2490 | -0.00031 | [-0.0033, 0.0025] | [-0.0034, 0.0028] | -0.00062 | [-0.0067, 0.0051] | 1.0000 |
| F2 | PTS_U_HEAVY32_B2B | M_CORE | 362 | 0.2488 | 0.2474 | -0.00141 | [-0.0055, 0.0027] | [-0.0056, 0.0029] | -0.00280 | [-0.0110, 0.0055] | 1.0000 |
| F2 | PTS_U_HEAVY32_B2B | M_CREATIVE | 362 | 0.2488 | 0.2478 | -0.00101 | [-0.0061, 0.0038] | [-0.0065, 0.0041] | -0.00200 | [-0.0124, 0.0079] | 1.0000 |
| F2 | PTS_U_HEAVY_ALL | M_CORE | 1864 | 0.2497 | 0.2498 | 0.00005 | [-0.0009, 0.0010] | [-0.0009, 0.0010] | 0.00011 | [-0.0018, 0.0020] | 1.0000 |
| F2 | PTS_U_HEAVY_ALL | M_CREATIVE | 1864 | 0.2497 | 0.2504 | 0.00063 | [-0.0007, 0.0020] | [-0.0008, 0.0020] | 0.00126 | [-0.0015, 0.0040] | 1.0000 |
| F2 | ALL_U_HEAVY_B2B | M_CORE | 2083 | 0.2455 | 0.2453 | -0.00023 | [-0.0012, 0.0008] | [-0.0012, 0.0008] | -0.00044 | [-0.0025, 0.0015] | 1.0000 |
| F2 | ALL_U_HEAVY_B2B | M_CREATIVE | 2083 | 0.2455 | 0.2458 | 0.00033 | [-0.0013, 0.0019] | [-0.0013, 0.0022] | 0.00067 | [-0.0026, 0.0039] | 1.0000 |
| F2 | PTS_U_STARTER_B2B | M_CORE | 1204 | 0.2492 | 0.2492 | 0.00008 | [-0.0015, 0.0018] | [-0.0016, 0.0017] | 0.00020 | [-0.0031, 0.0037] | 1.0000 |
| F2 | PTS_U_STARTER_B2B | M_CREATIVE | 1204 | 0.2492 | 0.2498 | 0.00068 | [-0.0015, 0.0029] | [-0.0015, 0.0028] | 0.00143 | [-0.0030, 0.0059] | 1.0000 |
| F2 | PTS_O_HEAVY_B2B_PLACEBO | M_CORE | 529 | 0.2493 | 0.2475 | -0.00180 | [-0.0038, 0.0002] | [-0.0038, 0.0001] | -0.00360 | [-0.0077, 0.0005] | 0.8136 |
| F2 | PTS_O_HEAVY_B2B_PLACEBO | M_CREATIVE | 529 | 0.2493 | 0.2489 | -0.00033 | [-0.0034, 0.0028] | [-0.0034, 0.0027] | -0.00066 | [-0.0068, 0.0056] | 1.0000 |

## F3 Dec-2026 vs Kalshi Mid (real asks, T-60 pregame proxy)
| Cell | Model | n | MidBrier | ModBrier | dBrier | CIgidB | CIdateB | dLL | qBH |
|---|---|---|---|---|---|---|---|---|---|
| PTS_U_HEAVY_ALL | M_CORE | 125 | 0.2416 | 0.2460 | 0.00441 | [-0.0002, 0.0092] | [0.0003, 0.0093] | 0.01020 | 1.0000 |
| PTS_U_HEAVY_ALL | M_CREATIVE | 125 | 0.2416 | 0.2478 | 0.00622 | [0.0005, 0.0121] | [0.0011, 0.0124] | 0.01447 | 1.0000 |
| ALL_U_HEAVY_B2B | M_CORE | 47 | 0.2236 | 0.2327 | 0.00910 | [0.0034, 0.0157] | [0.0060, 0.0172] | 0.02009 | 1.0000 |
| ALL_U_HEAVY_B2B | M_CREATIVE | 47 | 0.2236 | 0.2300 | 0.00635 | [-0.0013, 0.0144] | [0.0030, 0.0136] | 0.01432 | 1.0000 |
| PTS_U_STARTER_B2B | M_CORE | 48 | 0.2392 | 0.2444 | 0.00520 | [-0.0010, 0.0108] | [0.0018, 0.0176] | 0.01080 | 1.0000 |
| PTS_U_STARTER_B2B | M_CREATIVE | 48 | 0.2392 | 0.2483 | 0.00906 | [0.0005, 0.0155] | [0.0065, 0.0167] | 0.02075 | 1.0000 |

### F3 Taker ROI (exact ceil fees, real asks)
| Cell | Arm | n | ROI | CIgid | CIdate |
|---|---|---|---|---|---|
| PTS_U_HEAVY_ALL | M_CORE|ALL | 125 | -5.06% | [-0.1742, 0.0761] | [-0.1984, 0.1014] |
| PTS_U_HEAVY_ALL | M_CORE|EDGE02 | 11 | -15.97% | [-0.5590, 0.2251] | [-0.4949, 0.1312] |
| PTS_U_HEAVY_ALL | M_CREATIVE|ALL | 125 | -5.06% | [-0.1723, 0.0763] | [-0.2056, 0.1054] |
| PTS_U_HEAVY_ALL | M_CREATIVE|EDGE02 | 17 | -19.14% | [-0.5418, 0.1418] | [-0.5708, 0.1155] |
| ALL_U_HEAVY_B2B | M_CORE|ALL | 47 | 16.92% | [-0.0359, 0.3563] | [0.0506, 0.2970] |
| ALL_U_HEAVY_B2B | M_CREATIVE|ALL | 47 | 16.92% | [-0.0356, 0.3606] | [0.0531, 0.3139] |
| PTS_U_STARTER_B2B | M_CORE|ALL | 48 | 7.42% | [-0.1741, 0.3296] | [-0.0164, 0.4891] |
| PTS_U_STARTER_B2B | M_CREATIVE|ALL | 48 | 7.42% | [-0.1722, 0.3189] | [-0.0167, 0.4944] |

## Live Mechanism Arm B (PBP 1H->2H, supplementary)
| Group | n | games | min1h | min2h | rate2h_pts36 | drop_pts36 |
|---|---|---|---|---|---|---|
| heavy1h_fatigue | 12 | 10 | 21.43 | 18.36 | 17.56 | -0.73 |
| heavy1h_nofatigue | 33 | 31 | 21.70 | 18.06 | 17.36 | 3.95 |
| light1h_fatigue | 1838 | 313 | 15.22 | 14.32 | 17.91 | 0.55 |
| light1h_nofatigue | 6367 | 783 | 15.35 | 14.65 | 18.07 | 0.36 |
- Starter player-games=8250, heavy1h>=21 share=0.005 (n=45), by_season={'2026-27': 4480, '2025-26': 3770}
| DiffTest (heavy-light) | n | heavy | light | delta | CIgid | CIdate |
|---|---|---|---|---|---|---|
| ALL|rate2h | 8088 | 17.411 | 18.035 | -0.6235 | [-3.6441, 2.3798] | [-3.5980, 2.4675] |
| ALL|drop_rate | 8250 | 2.705 | 0.399 | 2.3062 | [-1.3363, 6.0748] | [-1.2152, 6.0096] |
| ALL|min_2h | 8250 | 18.143 | 14.576 | 3.5668 | [2.4407, 4.6476] | [2.4142, 4.6698] |
| ALL|pts_2h | 8250 | 9.200 | 7.569 | 1.6314 | [-0.1202, 3.4701] | [-0.1644, 3.4956] |
| FATIGUE|rate2h | 1811 | 17.557 | 17.909 | -0.3520 | [-4.5042, 4.0717] | [-4.4059, 4.0759] |
| FATIGUE|drop_rate | 1850 | -0.732 | 0.547 | -1.2790 | [-5.0778, 3.1701] | [-5.0921, 3.0883] |
| FATIGUE|min_2h | 1850 | 18.362 | 14.321 | 4.0412 | [1.6602, 5.5815] | [1.4630, 5.6319] |
| FATIGUE|pts_2h | 1850 | 9.083 | 7.375 | 1.7085 | [-0.7958, 4.1787] | [-0.8973, 4.1374] |
| NOFATIGUE|rate2h | 6277 | 17.358 | 18.071 | -0.7128 | [-4.5815, 3.2103] | [-4.3841, 3.3577] |
| NOFATIGUE|drop_rate | 6400 | 3.955 | 0.356 | 3.5988 | [-1.2442, 7.9282] | [-1.1417, 8.0311] |
| NOFATIGUE|min_2h | 6400 | 18.063 | 14.650 | 3.4135 | [2.0577, 4.7710] | [2.0487, 4.7544] |
| NOFATIGUE|pts_2h | 6400 | 9.242 | 7.624 | 1.6180 | [-0.6149, 3.9982] | [-0.7913, 4.0870] |
- OLS rate2h coefs: heavy1h=-4.814 CI=[-8.5432, -0.7971], fatigue=-0.095, heavy_x_fatigue=1.443 CI=[-3.9117, 6.2719] (n=8088, gid-boot B=500).
- Team level: {"n_team_games": 1710, "heavy3_share": 0.0005847953216374269, "mean_pts2h_heavy3_fatigue": 48.0, "mean_pts2h_light_nofatigue": 56.07245283018868} (heavy3 share=0.00058 => heavy3_fatigue cell is ~1 team-game, not interpretable).
- Minutes validation (2025-26, computed 1H+2H vs actual): {"n": 3750, "mae_total_vs_actual": 0.4946297777777778, "corr": 0.9778435168975912, "mean_computed": 29.975552444444443, "mean_actual": 30.232} — substitution tracking is accurate (MAE<0.5min), so rare heavy1H is real, not parsing error.
- min_1H percentiles (starters): {"0.5": 15.75, "0.75": 17.297083333333333, "0.9": 18.4, "0.95": 19.033333333333335, "0.99": 20.440066666666667}; counts >=18/19/20/21/22: {"18": 1220, "19": 438, "20": 137, "21": 45, "22": 7}.
- Sensitivity thr18|ALL|rate2h: delta=3.512 CIgid=[2.7716, 4.1885] (high=21.02 vs low=17.50).
- Sensitivity thr18|ALL|drop_rate: delta=0.171 CIgid=[-0.6646, 0.9812] (high=0.56 vs low=0.39).
- Sensitivity thr18|FATIGUE|rate2h: delta=2.381 CIgid=[0.8432, 3.9021] (high=19.93 vs low=17.55).
- Sensitivity thr18|FATIGUE|drop_rate: delta=0.812 CIgid=[-1.0142, 2.7494] (high=1.23 vs low=0.42).
- Sensitivity thr20|ALL|rate2h: delta=0.946 CIgid=[-0.8298, 2.7005] (high=18.96 vs low=18.02).
- Sensitivity thr20|FATIGUE|drop_rate: delta=1.890 CIgid=[-2.2165, 6.4795] (high=2.39 vs low=0.50).
- Interpretation: heavy1H>=21 is a 0.5% tail (n=45; fatigue subset n=12) with 2H-rate/drop CIs crossing zero; at >=18min (n=1220) heavy players have HIGHER raw 2H rate (star-quality confounding) and drop-rate delta CI crosses zero; heavy_x_fatigue OLS interaction CI crosses zero. Mechanism arm does NOT validate a fatigue efficiency drop — it is underpowered at >=21 and confounded at lower thresholds.

## Maker Fill-Conditional Sim (CoS-064 G3)
- shadow_sim rows=5536, dates=['2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'], matched=5536; note=maker_fill_simulator on fbq404_work/shadow_sim.parquet; strict min ask<=L bid & bid+1c; B=2000 clustered; shadow Dec08-21 only => diagnostic, adverse selection priced.
- NBA_NO_35_70 bid: n=331, n_fill=43, fill_rate=0.130, y_fill-AS_vs_all=0.0034 CIgid=[-0.1349, 0.1473], roi_fill=1.64% CIgid=[-0.2297, 0.2874]
- NBA_NO_35_70 bid1c: n=331, n_fill=77, fill_rate=0.233, y_fill-AS_vs_all=-0.0168 CIgid=[-0.0974, 0.0703], roi_fill=-1.23% CIgid=[-0.1657, 0.1736]
- PTS_NO_ALL bid: n=740, n_fill=61, fill_rate=0.082, y_fill-AS_vs_all=0.0175 CIgid=[-0.0886, 0.1389], roi_fill=-2.57% CIgid=[-0.2340, 0.2041]
- PTS_NO_ALL bid1c: n=740, n_fill=162, fill_rate=0.219, y_fill-AS_vs_all=0.0380 CIgid=[-0.0435, 0.1185], roi_fill=-0.90% CIgid=[-0.1342, 0.1226]

## Pass/Fail Gate
- EDGE=False (requires live quotes + matched F1&F2 + F3 mid + F3 ROI); DEPLOYABLE_FIX=False (matched hist=[], F3 mid pass=[], F3 ROI pass=[], coverage=True, live_quotes=False).
- Note: F1/F2 vs B1_market_close (real-vig nv_over); F3 vs Kalshi mid (B1_live_market proxy). Zero live in-game NBA prop quotes locally (quote_time_log pregame only, capture=states only) => live-entry EDGE cannot be certified; F3 pregame proxy used for DEPLOYABLE gate. Maker shadow dates <15 => diagnostic.

## Verification
- frozen_evaluator rows=125, variant=F3_PTS_U_HEAVY_ALL_OR_HEAVY_B2B_M_CORE_fallback_largest, metrics={"n": 125, "hit_rate": 0.624, "brier": 0.2460070246113892, "log_loss": 0.6868123249316549, "brier_model": 0.2460070246113892, "brier_market": 0.24160120000000002, "brier_skill_vs_market": -0.018235938444797428, "ece_10bin": 0.07648937945789369, "roi_pre_fee": -0.011657374556512935, "roi_post_fee": -0.04200442151805457, "p_value_roi_post_fee_le0": 0.760119940029985}; blind=REPRO_OK_NO_EDGE; temp dumps deleted.
- Guardrails: translated_main_fair used=0; ET slate_date (America/New_York from game_start_utc) joins; Nov28-29 excluded; DNP excluded F3; zero gid overlap F1/F2 (season-disjoint, audited in JSON); no SQLite opened/written; no live wiring/API/bets/secrets/git push.

## Limitations
- No live in-game NBA player-prop quotes locally; literal 1H trigger is mechanism-tested only (not validated: >=21 tail n=45, CIs cross zero), formal tradable claim is pregame proxy at T-60 asks. Strongest counterargument: markets already price starter/B2B fatigue; F1 models are worse than B1, F2 gains are CI-null, and F3 heavy-B2B models are significantly worse than Kalshi mid (ALL_U_HEAVY_B2B dBrier +0.009).
- No player PBP 2023-25; F1/F2 heavy-load is prior-minutes proxy, not realized 1H minutes.
- Shadow_sim Dec08-21 (10 dates) <15 => maker diagnostic only; adverse selection priced via simulator.
- F3 prior features use expanding history strictly before slate_date (hist+2026-27 box); travel/tz set 0 in F3 (creative travel hist-only).
