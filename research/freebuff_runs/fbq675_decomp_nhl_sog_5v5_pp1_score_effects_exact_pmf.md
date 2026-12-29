# FBQ-675 — Exact NHL SOG & Points Decomposition (SOG=SOG_5v5+SOG_PP1; PTS=G+A1+A2) via Hurdle-Poisson FFT Convolution

- Study: **FBQ-675**; generated: 2026-12-26 03:55:27.944539-05:00; seed: 6752026; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Method
- Exact discrete decomposition: latent Hurdle-Poisson components (SOG = SOG_5v5 + SOG_PP1; PTS = G + A1 + A2 with A1:A2 = 60:40 split) convolved by exact discrete FFT (`P_total = IFFT(FFT(P_comp1)*FFT(P_comp2)[*FFT(P_comp3)])`, Kmax=60, NFFT=256). Component intensities conditioned on strictly-prior usage (5v5 vs PP TOI), team PP1 TOI share (`pp_share_prior`), expected opponent minor penalties (`opp_pens_prior10`), opponent PP opportunities, trailing-script score effects (`trail_script` from prior trail2/lead2 rates and underdog status), and team close-game/PP conversion rates.
- Calibration: Hurdle-Poisson FFT MLE fitted on strictly prior-season player-games (F1 train 2023-24, F2 train 2023-24..2024-25, F3 train 2023-24..2025-26); exact PMF evaluated directly (`EXACT_PMF`) and with residual logistic arms over the market logit (`M_CORE`, `M_DECOMP_RESID`, `M_SCORE_PP`, `M_T2735U`, `M_FULL`) vs **B1_market_close** (real-vig `consensus_main`/sportsbook fair in `fs_nhl_contracts_features`) on F1/F2 and vs **Kalshi mid** on F3.
- Data limitation disclosed: raw `data/raw/nhl_pbp` and `data/raw/nhl_shifts` are archived/offloaded by Backup Bot; `fs_nhl_base.parquet` is absent. Per-player 5v5/PP1 component counts are therefore latent (not directly observed) and the decomposition is identified from observable usage + total SOG/PTS outcomes; the local 2026-27 clean PBP file provides an event-level league PP-shot-share audit only.

## 2. Data & coverage
- Historical F1/F2 real-vig YES contracts (2023-24..2025-26): **9,444** rows after filters; bands: {'35_65': 7971, 'other': 1473}; by season/stat: `{"2023-24|points": {"n": 2184, "35_65": 1404}, "2023-24|sog": {"n": 1644, "35_65": 1520}, "2024-25|points": {"n": 1416, "35_65": 1239}, "2024-25|sog": {"n": 1329, "35_65": 1257}, "2025-26|points": {"n": 1470, "35_65": 1262}, "2025-26|sog": {"n": 1401, "35_65": 1289}}`.
- Historical filters: Nov 28-29 excluded=100, books<2 excluded=600, ask/vig/fair excluded=5; `translated_main_fair` rows used = **0**; ask is real-vig book decimal odds (1/over_decimal), fair is de-vigged `market_p`.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows=1,304,023, ticker-sides=60,463, ET dates=20 (2026-12-03..2026-12-25); results Dec rows=30,437, Dec tickers=30,437, Dec ET dates=23. **Global F3 coverage gate (15+ dates, 23k+ ticker-sides) = True**.
- **KXNHLSOG has zero quote/results in the Dec-2026 F3 store** (series audit `{"KXNHLPTS": {"rows": 65236, "tickers": 2123}}`; NHL quote series `{"KXNHLPTS": {"rows": 161574, "tickers": 5356}, "KXNHLTOTAL": {"rows": 93654, "tickers": 1296}, "KXNHLSPREAD": {"rows": 41624, "tickers": 576}, "KXNHLGAME": {"rows": 20812, "tickers": 288}}`); F3 SOG is structurally unavailable and F3 is **KXNHLPTS-only**.
- F3 KXNHLPTS YES legs: paired tickers=2120, box-matched=2060, DNP/unmatched excluded=60, box-vs-result agreement=0.9995, legs after ask/spread=2,060 over **14 ET dates**; bands={'other': 1921, '35_65': 139}. KXNHLPTS has **14 ET dates (<15)**; per-cell EDGE gate requires >=15 dates.
- F3 DNP/unmatched excluded: 60; spread<=0.05 both sides; exact ceil taker fee on F3 ROI. `fbq404_work/shadow_sim.parquet` used for maker sim (raw `shadow_quotes.db` offloaded, not opened).
- League PBP PP-shot-share audit (2026-27 clean PBP Oct 7-Nov 30): `{"path": "research/ideas/data_dig/clean/nhl_pbp_2026-10-07_2026-11-30.parquet", "available": true, "shot_on_goal_events": 18732, "five_v_five_events": 14540, "pp_events": 3144, "other_events": 1048, "five_v_five_share": 0.7762, "pp_share": 0.1678}`.
- `data/odds_hist.db` opened strictly read-only (`?mode=ro`) for audit only: `{"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0, "available": true, "nhl_prop_rows": 64828, "nhl_books": 12, "nhl_min_commence_utc": "2023-10-10T21:38:00Z", "nhl_max_commence_utc": "2026-10-21T01:10:00Z", "nhl_markets": {"player_shots_on_goal": 41796, "player_points": 23032}}`.

## 3. Decomposition model audit
- **F1|points**: n_train=6000.0, nll=0.8446, opt_ok=1.0, components=['pts_g', 'pts_a1', 'pts_a2'], component_mean={'pts_g': 0.227392, 'pts_a1': 0.184196, 'pts_a2': 0.119626}, total_mean=0.5312, implied_pp_share=-, implied_assist_share=0.5719, hurdle_pi_mean={'pts_g': 0.86128, 'pts_a1': 0.855962, 'pts_a2': 0.861228}, empirical_zero=0.6582, model_zero=0.6466.
- **F1|sog**: n_train=6000.0, nll=1.6031, opt_ok=1.0, components=['sog_5v5', 'sog_pp1'], component_mean={'sog_5v5': 1.408074, 'sog_pp1': 0.341127}, total_mean=1.7492, implied_pp_share=0.1950, implied_assist_share=-, hurdle_pi_mean={'sog_5v5': 0.396049, 'sog_pp1': 0.594422}, empirical_zero=0.2402, model_zero=0.2424.
- **F2|points**: n_train=6000.0, nll=0.8429, opt_ok=1.0, components=['pts_g', 'pts_a1', 'pts_a2'], component_mean={'pts_g': 0.162175, 'pts_a1': 0.204607, 'pts_a2': 0.134724}, total_mean=0.5015, implied_pp_share=-, implied_assist_share=0.6766, hurdle_pi_mean={'pts_g': 0.863612, 'pts_a1': 0.867816, 'pts_a2': 0.847407}, empirical_zero=0.6585, model_zero=0.6457.
- **F2|sog**: n_train=6000.0, nll=1.5747, opt_ok=1.0, components=['sog_5v5', 'sog_pp1'], component_mean={'sog_5v5': 1.377789, 'sog_pp1': 0.261446}, total_mean=1.6392, implied_pp_share=0.1595, implied_assist_share=-, hurdle_pi_mean={'sog_5v5': 0.422735, 'sog_pp1': 0.579879}, empirical_zero=0.2573, model_zero=0.2572.
- **F3|points**: n_train=6000.0, nll=0.8419, opt_ok=1.0, components=['pts_g', 'pts_a1', 'pts_a2'], component_mean={'pts_g': 0.213492, 'pts_a1': 0.209332, 'pts_a2': 0.114621}, total_mean=0.5374, implied_pp_share=-, implied_assist_share=0.6028, hurdle_pi_mean={'pts_g': 0.856913, 'pts_a1': 0.869042, 'pts_a2': 0.855651}, empirical_zero=0.6612, model_zero=0.6480.

## 3b. Autonomous t2735u creative candidate variables (WF-tested)
- 20 new interaction variables derived from local PBP/box/team panels (`pp1_x_opp_pen`, `pp1_x_pp_opps`, `pp1_x_trail_script`, `sog_x_trail_script`, `goal_x_pp_share`, `assist_x_pp_share`, `point_x_pp_share`, `pp_share_x_close`, `toi_x_close`, `opp_pen_x_trail`, `pp_unit_x_opp_pen`, `pp_share_mom`, `pp_toi_frac`, `score_effect_index`, `pp_pace_composite`, `team_pp_conv_x_pp`, `trail_x_toi`, `opp_pen_x_pp_toi`, `ev_trail_surge`, `pp_opp_x_close`) were evaluated in univariate walk-forward logistic residual models on F1/F2 (80 cell-tests; 160 formal creative tests including both metrics).
- Best univariate WF creative cell: F2|sog|35_65 `opp_pen_x_pp_toi` dBrier=-0.00158 (CI_gid=[-0.00399, 0.00100], p=0.886), dLogLoss=-0.00330; none beat B1_market_close with BH q<=0.05, and the learned creative block (`M_T2735U`) also failed dual-metric B1 passes.

## 4. F1/F2 OOS probability results (vs B1_market_close; delta>0 = model beats B1)
### F1
| Stat | Band | Model | n | Model Brier | Market Brier | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| ALL | ALL | EXACT_PMF | 2,745 | 0.2482 | 0.2445 | -0.00369 | [-0.0070, -0.0004] | -0.00828 | [-0.0152, -0.0013] |
| ALL | ALL | M_CORE | 2,745 | 0.2519 | 0.2445 | -0.00747 | [-0.0113, -0.0037] | -0.01591 | [-0.0242, -0.0079] |
| ALL | ALL | M_DECOMP_RESID | 2,745 | 0.2501 | 0.2445 | -0.00562 | [-0.0090, -0.0021] | -0.01193 | [-0.0191, -0.0047] |
| ALL | ALL | M_FULL | 2,745 | 0.2535 | 0.2445 | -0.00901 | [-0.0134, -0.0046] | -0.01951 | [-0.0289, -0.0100] |
| ALL | 35_65 | EXACT_PMF | 2,496 | 0.2490 | 0.2453 | -0.00376 | [-0.0071, -0.0006] | -0.00844 | [-0.0155, -0.0020] |
| ALL | 35_65 | M_CORE | 2,496 | 0.2526 | 0.2453 | -0.00730 | [-0.0114, -0.0035] | -0.01528 | [-0.0238, -0.0074] |
| ALL | 35_65 | M_DECOMP_RESID | 2,496 | 0.2507 | 0.2453 | -0.00544 | [-0.0089, -0.0021] | -0.01140 | [-0.0183, -0.0043] |
| ALL | 35_65 | M_FULL | 2,496 | 0.2540 | 0.2453 | -0.00873 | [-0.0136, -0.0041] | -0.01863 | [-0.0281, -0.0087] |
| points | ALL | EXACT_PMF | 1,416 | 0.2459 | 0.2438 | -0.00210 | [-0.0061, 0.0023] | -0.00504 | [-0.0138, 0.0034] |
| points | ALL | M_CORE | 1,416 | 0.2526 | 0.2438 | -0.00886 | [-0.0148, -0.0025] | -0.01931 | [-0.0331, -0.0068] |
| points | ALL | M_DECOMP_RESID | 1,416 | 0.2515 | 0.2438 | -0.00775 | [-0.0138, -0.0023] | -0.01655 | [-0.0284, -0.0051] |
| points | ALL | M_FULL | 1,416 | 0.2516 | 0.2438 | -0.00776 | [-0.0137, -0.0022] | -0.01699 | [-0.0297, -0.0044] |
| points | 35_65 | EXACT_PMF | 1,239 | 0.2474 | 0.2453 | -0.00214 | [-0.0066, 0.0024] | -0.00515 | [-0.0144, 0.0046] |
| points | 35_65 | M_CORE | 1,239 | 0.2542 | 0.2453 | -0.00889 | [-0.0156, -0.0027] | -0.01895 | [-0.0328, -0.0063] |
| points | 35_65 | M_DECOMP_RESID | 1,239 | 0.2529 | 0.2453 | -0.00760 | [-0.0138, -0.0017] | -0.01598 | [-0.0288, -0.0039] |
| points | 35_65 | M_FULL | 1,239 | 0.2531 | 0.2453 | -0.00785 | [-0.0140, -0.0021] | -0.01688 | [-0.0300, -0.0049] |
| sog | ALL | EXACT_PMF | 1,329 | 0.2506 | 0.2452 | -0.00538 | [-0.0098, -0.0011] | -0.01174 | [-0.0211, -0.0018] |
| sog | ALL | M_CORE | 1,329 | 0.2512 | 0.2452 | -0.00599 | [-0.0090, -0.0030] | -0.01229 | [-0.0184, -0.0061] |
| sog | ALL | M_DECOMP_RESID | 1,329 | 0.2485 | 0.2452 | -0.00334 | [-0.0057, -0.0011] | -0.00700 | [-0.0118, -0.0022] |
| sog | ALL | M_FULL | 1,329 | 0.2555 | 0.2452 | -0.01033 | [-0.0160, -0.0051] | -0.02220 | [-0.0347, -0.0106] |
| sog | 35_65 | EXACT_PMF | 1,257 | 0.2506 | 0.2453 | -0.00535 | [-0.0098, -0.0007] | -0.01168 | [-0.0218, -0.0025] |
| sog | 35_65 | M_CORE | 1,257 | 0.2510 | 0.2453 | -0.00572 | [-0.0087, -0.0026] | -0.01168 | [-0.0182, -0.0052] |
| sog | 35_65 | M_DECOMP_RESID | 1,257 | 0.2486 | 0.2453 | -0.00331 | [-0.0055, -0.0010] | -0.00690 | [-0.0118, -0.0023] |
| sog | 35_65 | M_FULL | 1,257 | 0.2549 | 0.2453 | -0.00959 | [-0.0154, -0.0041] | -0.02036 | [-0.0320, -0.0083] |

### F2
| Stat | Band | Model | n | Model Brier | Market Brier | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| ALL | ALL | EXACT_PMF | 2,871 | 0.2496 | 0.2433 | -0.00623 | [-0.0090, -0.0036] | -0.01308 | [-0.0190, -0.0070] |
| ALL | ALL | M_CORE | 2,871 | 0.2463 | 0.2433 | -0.00292 | [-0.0049, -0.0010] | -0.00609 | [-0.0101, -0.0020] |
| ALL | ALL | M_DECOMP_RESID | 2,871 | 0.2454 | 0.2433 | -0.00210 | [-0.0038, -0.0004] | -0.00436 | [-0.0077, -0.0011] |
| ALL | ALL | M_FULL | 2,871 | 0.2487 | 0.2433 | -0.00537 | [-0.0087, -0.0020] | -0.01131 | [-0.0187, -0.0040] |
| ALL | 35_65 | EXACT_PMF | 2,551 | 0.2487 | 0.2424 | -0.00629 | [-0.0092, -0.0034] | -0.01312 | [-0.0197, -0.0073] |
| ALL | 35_65 | M_CORE | 2,551 | 0.2451 | 0.2424 | -0.00269 | [-0.0046, -0.0008] | -0.00554 | [-0.0095, -0.0014] |
| ALL | 35_65 | M_DECOMP_RESID | 2,551 | 0.2444 | 0.2424 | -0.00195 | [-0.0037, -0.0003] | -0.00402 | [-0.0076, -0.0005] |
| ALL | 35_65 | M_FULL | 2,551 | 0.2475 | 0.2424 | -0.00507 | [-0.0085, -0.0016] | -0.01055 | [-0.0177, -0.0034] |
| points | ALL | EXACT_PMF | 1,470 | 0.2464 | 0.2419 | -0.00441 | [-0.0084, -0.0006] | -0.00915 | [-0.0176, -0.0014] |
| points | ALL | M_CORE | 1,470 | 0.2461 | 0.2419 | -0.00413 | [-0.0071, -0.0011] | -0.00862 | [-0.0149, -0.0027] |
| points | ALL | M_DECOMP_RESID | 1,470 | 0.2463 | 0.2419 | -0.00438 | [-0.0072, -0.0017] | -0.00907 | [-0.0148, -0.0034] |
| points | ALL | M_FULL | 1,470 | 0.2494 | 0.2419 | -0.00749 | [-0.0126, -0.0025] | -0.01581 | [-0.0263, -0.0052] |
| points | 35_65 | EXACT_PMF | 1,262 | 0.2450 | 0.2397 | -0.00537 | [-0.0095, -0.0011] | -0.01115 | [-0.0199, -0.0024] |
| points | 35_65 | M_CORE | 1,262 | 0.2432 | 0.2397 | -0.00354 | [-0.0066, -0.0004] | -0.00726 | [-0.0133, -0.0003] |
| points | 35_65 | M_DECOMP_RESID | 1,262 | 0.2440 | 0.2397 | -0.00436 | [-0.0072, -0.0013] | -0.00895 | [-0.0146, -0.0030] |
| points | 35_65 | M_FULL | 1,262 | 0.2467 | 0.2397 | -0.00709 | [-0.0122, -0.0021] | -0.01465 | [-0.0256, -0.0046] |
| sog | ALL | EXACT_PMF | 1,401 | 0.2530 | 0.2448 | -0.00814 | [-0.0125, -0.0038] | -0.01722 | [-0.0261, -0.0082] |
| sog | ALL | M_CORE | 1,401 | 0.2465 | 0.2448 | -0.00166 | [-0.0041, 0.0005] | -0.00344 | [-0.0083, 0.0013] |
| sog | ALL | M_DECOMP_RESID | 1,401 | 0.2445 | 0.2448 | 0.00029 | [-0.0015, 0.0020] | 0.00059 | [-0.0030, 0.0042] |
| sog | ALL | M_FULL | 1,401 | 0.2480 | 0.2448 | -0.00314 | [-0.0071, 0.0007] | -0.00658 | [-0.0147, 0.0011] |
| sog | 35_65 | EXACT_PMF | 1,289 | 0.2523 | 0.2452 | -0.00719 | [-0.0115, -0.0027] | -0.01505 | [-0.0239, -0.0059] |
| sog | 35_65 | M_CORE | 1,289 | 0.2470 | 0.2452 | -0.00186 | [-0.0042, 0.0004] | -0.00386 | [-0.0085, 0.0011] |
| sog | 35_65 | M_DECOMP_RESID | 1,289 | 0.2447 | 0.2452 | 0.00041 | [-0.0015, 0.0022] | 0.00081 | [-0.0031, 0.0044] |
| sog | 35_65 | M_FULL | 1,289 | 0.2482 | 0.2452 | -0.00309 | [-0.0071, 0.0009] | -0.00653 | [-0.0152, 0.0019] |

## 5. F3 Dec-2026 real Kalshi KXNHLPTS YES (vs Kalshi mid + real-ask taker ROI)
| Model | Band | Arm | n | n_dates | hit | mean_ask | mean_model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier vs mid | dLL vs mid |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| EXACT_PMF | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1881 | -0.1346 | [-0.2453, -0.0153] | [-0.2298, -0.0322] | -0.00784 | -0.02602 |
| EXACT_PMF | ALL | POS_EDGE | 638 | 14 | 0.1614 | 0.1900 | 0.2660 | -0.2118 | [-0.3966, -0.0254] | [-0.3534, -0.0471] | -0.01411 | -0.03923 |
| EXACT_PMF | ALL | RULE_PP1_OPP_PEN | 597 | 14 | 0.1910 | 0.2141 | 0.2543 | -0.1686 | [-0.3677, 0.0470] | [-0.3458, 0.0370] | -0.01162 | -0.03080 |
| EXACT_PMF | ALL | RULE_TRAIL_SURGE | 240 | 14 | 0.1500 | 0.2057 | 0.2323 | -0.3223 | [-0.5385, -0.0745] | [-0.5190, -0.1174] | -0.00920 | -0.02573 |
| EXACT_PMF | 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3306 | 0.0361 | [-0.1546, 0.2324] | [-0.2211, 0.2880] | -0.01695 | -0.04012 |
| EXACT_PMF | 35_65 | POS_EDGE | 35 | 12 | 0.3714 | 0.3809 | 0.4590 | -0.0734 | [-0.4190, 0.3315] | [-0.5112, 0.2870] | -0.00580 | -0.01080 |
| EXACT_PMF | 35_65 | RULE_PP1_OPP_PEN | 33 | 12 | 0.3636 | 0.3888 | 0.4150 | -0.1105 | [-0.5903, 0.4410] | [-0.6391, 0.4156] | -0.01032 | -0.02164 |
| EXACT_PMF | 35_65 | RULE_TRAIL_SURGE | 10 | 7 | 0.3000 | 0.3830 | 0.4191 | -0.2556 | [-0.8325, 0.5152] | [-1.0000, 0.3890] | 0.00709 | 0.01484 |
| M_CORE | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1503 | -0.1346 | [-0.2473, -0.0181] | [-0.2292, -0.0314] | -0.00247 | -0.01100 |
| M_CORE | ALL | POS_EDGE | 49 | 13 | 0.4286 | 0.3484 | 0.3828 | 0.1634 | [-0.2396, 0.5607] | [-0.1502, 0.5090] | 0.00425 | 0.00950 |
| M_CORE | ALL | RULE_PP1_OPP_PEN | 597 | 14 | 0.1910 | 0.2141 | 0.1476 | -0.1686 | [-0.3678, 0.0309] | [-0.3342, 0.0167] | -0.00412 | -0.02024 |
| M_CORE | ALL | RULE_TRAIL_SURGE | 240 | 14 | 0.1500 | 0.2057 | 0.1360 | -0.3223 | [-0.5469, -0.0722] | [-0.5160, -0.1123] | 0.00205 | 0.00568 |
| M_CORE | 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3438 | 0.0361 | [-0.1567, 0.2390] | [-0.2275, 0.2860] | -0.00627 | -0.01576 |
| M_CORE | 35_65 | POS_EDGE | 20 | 11 | 0.4500 | 0.3795 | 0.4157 | 0.1264 | [-0.4631, 0.7128] | [-0.6938, 0.6653] | 0.00056 | 0.00151 |
| M_CORE | 35_65 | RULE_PP1_OPP_PEN | 33 | 12 | 0.3636 | 0.3888 | 0.2913 | -0.1105 | [-0.5708, 0.4015] | [-0.6120, 0.4303] | -0.01239 | -0.03395 |
| M_CORE | 35_65 | RULE_TRAIL_SURGE | 10 | 7 | 0.3000 | 0.3830 | 0.2880 | -0.2556 | [-0.8047, 0.4536] | [-1.0000, 0.4196] | 0.03004 | 0.07163 |
| M_DECOMP_RESID | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1507 | -0.1346 | [-0.2431, -0.0151] | [-0.2298, -0.0325] | -0.00214 | -0.00955 |
| M_DECOMP_RESID | ALL | POS_EDGE | 12 | 7 | 0.4167 | 0.2892 | 0.3165 | 0.3477 | [-0.3604, 1.5092] | [-0.2687, 1.3366] | 0.00615 | 0.01282 |
| M_DECOMP_RESID | ALL | RULE_PP1_OPP_PEN | 597 | 14 | 0.1910 | 0.2141 | 0.1525 | -0.1686 | [-0.3664, 0.0282] | [-0.3489, 0.0132] | -0.00222 | -0.01230 |
| M_DECOMP_RESID | ALL | RULE_TRAIL_SURGE | 240 | 14 | 0.1500 | 0.2057 | 0.1426 | -0.3223 | [-0.5280, -0.0849] | [-0.5237, -0.1166] | 0.00266 | 0.00927 |
| M_DECOMP_RESID | 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3327 | 0.0361 | [-0.1562, 0.2274] | [-0.2225, 0.2864] | -0.00639 | -0.01574 |
| M_DECOMP_RESID | 35_65 | POS_EDGE | 1 | 1 | 1.0000 | 0.3500 | 0.3795 | 1.7027 | - | - | 0.05060 | 0.10994 |
| M_DECOMP_RESID | 35_65 | RULE_PP1_OPP_PEN | 33 | 12 | 0.3636 | 0.3888 | 0.2921 | -0.1105 | [-0.5988, 0.4298] | [-0.6629, 0.3942] | -0.00660 | -0.01769 |
| M_DECOMP_RESID | 35_65 | RULE_TRAIL_SURGE | 10 | 7 | 0.3000 | 0.3830 | 0.2768 | -0.2556 | [-1.0000, 0.4639] | [-1.0000, 0.4199] | 0.01983 | 0.04552 |
| M_SCORE_PP | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1332 | -0.1346 | [-0.2463, -0.0140] | [-0.2276, -0.0271] | -0.00284 | -0.01369 |
| M_SCORE_PP | ALL | POS_EDGE | 35 | 9 | 0.4000 | 0.3511 | 0.3965 | 0.0778 | [-0.3539, 0.5905] | [-0.2383, 0.4742] | 0.00425 | 0.01033 |
| M_SCORE_PP | ALL | RULE_PP1_OPP_PEN | 597 | 14 | 0.1910 | 0.2141 | 0.1272 | -0.1686 | [-0.3737, 0.0439] | [-0.3339, 0.0297] | -0.00442 | -0.02217 |
| M_SCORE_PP | ALL | RULE_TRAIL_SURGE | 240 | 14 | 0.1500 | 0.2057 | 0.1095 | -0.3223 | [-0.5412, -0.0718] | [-0.5330, -0.1255] | 0.00092 | -0.00080 |
| M_SCORE_PP | 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3152 | 0.0361 | [-0.1637, 0.2325] | [-0.2314, 0.2745] | -0.00650 | -0.01653 |
| M_SCORE_PP | 35_65 | POS_EDGE | 19 | 8 | 0.3684 | 0.3805 | 0.4304 | -0.0802 | [-0.5879, 0.4617] | [-0.6483, 0.7178] | -0.00476 | -0.00896 |
| M_SCORE_PP | 35_65 | RULE_PP1_OPP_PEN | 33 | 12 | 0.3636 | 0.3888 | 0.2621 | -0.1105 | [-0.6082, 0.4151] | [-0.6484, 0.4190] | -0.01513 | -0.04417 |
| M_SCORE_PP | 35_65 | RULE_TRAIL_SURGE | 10 | 7 | 0.3000 | 0.3830 | 0.2335 | -0.2556 | [-0.8169, 0.4165] | [-1.0000, 0.3862] | 0.03019 | 0.07360 |
| M_T2735U | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1407 | -0.1346 | [-0.2418, -0.0162] | [-0.2347, -0.0301] | -0.00333 | -0.01456 |
| M_T2735U | ALL | POS_EDGE | 57 | 14 | 0.3684 | 0.3253 | 0.3687 | 0.0682 | [-0.2839, 0.4795] | [-0.3280, 0.3911] | 0.00016 | 0.00053 |
| M_T2735U | ALL | RULE_PP1_OPP_PEN | 597 | 14 | 0.1910 | 0.2141 | 0.1327 | -0.1686 | [-0.3739, 0.0306] | [-0.3397, 0.0231] | -0.00483 | -0.02270 |
| M_T2735U | ALL | RULE_TRAIL_SURGE | 240 | 14 | 0.1500 | 0.2057 | 0.1232 | -0.3223 | [-0.5479, -0.0855] | [-0.5320, -0.1279] | 0.00119 | 0.00276 |
| M_T2735U | 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3228 | 0.0361 | [-0.1632, 0.2260] | [-0.2094, 0.2743] | -0.00934 | -0.02321 |
| M_T2735U | 35_65 | POS_EDGE | 21 | 9 | 0.3810 | 0.3757 | 0.4159 | -0.0373 | [-0.5193, 0.4816] | [-0.7773, 0.5534] | -0.00305 | -0.00533 |
| M_T2735U | 35_65 | RULE_PP1_OPP_PEN | 33 | 12 | 0.3636 | 0.3888 | 0.2642 | -0.1105 | [-0.6114, 0.4102] | [-0.6467, 0.4192] | -0.01192 | -0.03369 |
| M_T2735U | 35_65 | RULE_TRAIL_SURGE | 10 | 7 | 0.3000 | 0.3830 | 0.2494 | -0.2556 | [-0.8055, 0.4355] | [-1.0000, 0.3861] | 0.02507 | 0.06157 |
| M_FULL | ALL | ALL_YES | 2,060 | 14 | 0.1864 | 0.2006 | 0.1339 | -0.1346 | [-0.2443, -0.0186] | [-0.2267, -0.0280] | -0.00421 | -0.01763 |
| M_FULL | ALL | POS_EDGE | 71 | 11 | 0.3803 | 0.3183 | 0.3751 | 0.1241 | [-0.2232, 0.5056] | [-0.1418, 0.4368] | 0.00119 | 0.00348 |
| M_FULL | ALL | RULE_PP1_OPP_PEN | 597 | 14 | 0.1910 | 0.2141 | 0.1304 | -0.1686 | [-0.3644, 0.0444] | [-0.3392, 0.0193] | -0.00553 | -0.02382 |
| M_FULL | ALL | RULE_TRAIL_SURGE | 240 | 14 | 0.1500 | 0.2057 | 0.1158 | -0.3223 | [-0.5437, -0.0863] | [-0.5185, -0.1085] | 0.00063 | 0.00198 |
| M_FULL | 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3090 | 0.0361 | [-0.1623, 0.2490] | [-0.2160, 0.2741] | -0.01172 | -0.02858 |
| M_FULL | 35_65 | POS_EDGE | 19 | 6 | 0.4211 | 0.3711 | 0.4301 | 0.0767 | [-0.4299, 0.6820] | [-0.5266, 0.8315] | 0.00134 | 0.00398 |
| M_FULL | 35_65 | RULE_PP1_OPP_PEN | 33 | 12 | 0.3636 | 0.3888 | 0.2566 | -0.1105 | [-0.5868, 0.4320] | [-0.6410, 0.4407] | -0.01971 | -0.05543 |
| M_FULL | 35_65 | RULE_TRAIL_SURGE | 10 | 7 | 0.3000 | 0.3830 | 0.2392 | -0.2556 | [-0.7862, 0.4287] | [-1.0000, 0.4228] | 0.03511 | 0.08629 |

## 6. Multiplicity, gates, and verdict
- Formal tests=405; BH q<=0.05 gid=0, date=0; Holm gid=0; by-family: `{"FBQ675_F3_MAKER_AS": {"n": 6, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ675_F3_MAKER_ROI": {"n": 9, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ675_F3_MID": {"n": 24, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ675_F3_TAKER_ROI": {"n": 62, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ675_HIST_CREATIVE": {"n": 160, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ675_HIST_DBRIER": {"n": 72, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}, "FBQ675_HIST_DLL": {"n": 72, "q_bh_gid_le05": 0, "q_bh_date_le05": 0}}`.
- Historical B1 dual-metric pass cells=0: `[]`; F3 Kalshi-mid pass cells=0: `[]`; F3 ROI 15+ date pass=0; maker AS reduction pass=0.
- Gate rule: EDGE requires both B1 F1/F2 dual-metric passes AND F3 Kalshi-mid pass AND positive F3 taker/maker ROI with 15+ ET dates (clustered CI>0, BH q<=0.05); DEPLOYABLE FIX requires B1 F1/F2 pass and F3 Kalshi-mid pass or maker |Delta_AS| cut. `F3 KXNHLPTS covers 14 ET dates (<15) and KXNHLSOG has zero F3 quotes/results; EDGE requires n_dates>=15 plus both Kalshi-mid and B1 historical dual-metric passes. Historical Kalshi mid is absent locally, so F1/F2 use B1_market_close (real-vig consensus) and F3 uses Kalshi mid; 0/4 vs Kalshi mid is NO EDGE.`
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 7. Maker adverse-selection simulation
- Source: `fbq404_work/shadow_sim.parquet`; rows=282, tickers=282, gids=33, ET dates=6 (<15 => diagnostic only, no maker-ROI claim), `raw_shadow_quotes_db_used=False`.
- ALL bid ALL_YES: n=282, n_fill=59, fill_rate=0.2092, y_all=0.2305, y_fill=0.1017, adverse_vs_all=-0.1288, maker_roi_fill=-0.5448, CI_gid=[-0.8328, -0.1504], CI_date=[-0.7831, -0.2771].
- 35_65 bid ALL_YES: n=33, n_fill=4, fill_rate=0.1212, y_all=0.4545, y_fill=0.0000, adverse_vs_all=-0.4545, maker_roi_fill=-, CI_gid=-, CI_date=-.

## 8. Frozen evaluator / blind recompute
- Primary F3 rows=139, variant=FBQ675_PRIMARY_F3_OOS_35_65, n_dates=14, frozen metrics: `{"n": 139, "n_priced": 139, "hit_rate": 0.417266, "roi_pre_fee": 0.099717, "roi_post_fee": 0.048355, "p_value_roi_post_fee_le0": 0.328336, "brier_model": 0.258374, "brier_market": 0.24597, "brier_skill_vs_market": -0.050429, "log_loss": 0.715505}`; blind_recompute result=REPRO_OK_NO_EDGE. Temp prediction dumps deleted.

## 9. Guardrails
- Read-only derived parquet/JSONL and read-only SQLite audit only (`?mode=ro`); zero writes to DBs; zero `translated_main_fair`/synthetic-ask rows; real-vig `consensus_main`/sportsbook fair + real Kalshi YES/NO asks only; ET slate_date joins; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; B=2000 gid/date clustered bootstrap; BH+Holm multiplicity; zero live wiring/bets/APIs/secrets/git commit/push.
- Artifacts: script `fbq675_decomp_nhl_sog_5v5_pp1_score_effects_exact_pmf.py`, JSON `fbq675_decomp_nhl_sog_5v5_pp1_score_effects_exact_pmf.json`, report `fbq675_decomp_nhl_sog_5v5_pp1_score_effects_exact_pmf.md`, 5-line summary appended to `MASTER_FINDINGS.md`.
