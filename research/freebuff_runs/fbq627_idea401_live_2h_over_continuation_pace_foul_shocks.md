# FBQ-627 (IDEA-401): Inverting FBQ-589 - Live 2H Over-Continuation on Extreme 1H Pace/FTA/Foul Shocks (Separating Pace/Whistle from 3PT Luck)

**Verdict: NO EDGE**

## 0. Bottom line

- The inverted live 2H Over-continuation hypothesis was tested on NCAAB F1/F2 (19,032 games) and the NBA live Q3 F3 real-ask panel (89 events, 15 ET dates). Primary historical model `NC627_PACEFOUL` at `thr12`: F1 pass=False (4/8), F2 pass=False (4/8) vs BOTH B1 baseline and live-market baseline.
- Decomposition mechanism (OOS F2, extreme shock >=+12): see regime table below. The F1/F2 model must beat BOTH baselines on Brier/log-loss with clustered CIs and BH q<=0.05 to support continuation; `hist_both_folds_pass=False`.
- F3 NBA live real-ask panel: score pass vs BOTH Kalshi mid and B1_LIVE_MARKET=False; taker ROI (main-line OVER 0.50-0.65 and alt-OVER 0.80-0.92) pass=True; passing arms=2. Because the historical F1/F2 gate against both baselines fails, the final verdict is NO EDGE regardless of F3 ROI arms.
- Maker simulation ran via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` but the cache has only 10 ET dates (<15) and no KXNBATOTAL rows, so it is diagnostic only and cannot certify a maker arm.

## 1. Data, split, and guardrails

- F3 quote_time_log coverage: 3,003,686 rows, 66,105 unique legs, 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl=30,802 rows/23 dates; full gate=True.
- ET `slate_date` joins everywhere; Nov 28-29 excluded; **translated_main_fair rows used = 0** (banned zero-vig rows available in fs_parlay_legs = 631421). F3 real asks use spread<=0.05, exact ceil taker fees, DNP excluded; H29 RFQ cut=1.0854 applied in the combo study only (single-leg taker asks use the exact ask + ceil fee, no RFQ cut).
- Read-only local derived parquet/JSON only; SQLite not opened; zero live wiring/API/secrets/bets; all new files inside research/freebuff_runs/.
- NCAAB panel: 19,032 games with 1H scores; F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), zero gid overlap.
- NBA: training 2025-26 n=1225; F1/F2 2023-25 1H data missing locally, so N1/N2 within-2025-26 is supplementary only (not the gate).
- NFL: available full PBP 2023-2025, n=816; 2020-2022 1H score data are missing locally (only team-level EPA), so advancing supplemental folds only. Live NFL ladder coverage: 12 events on ['2026-12-13'] (<15 dates).
- F3 NBA live panel: 89 events, 15 ET dates, 2031 lines, 4062 legs; rule=earliest period==3 timestamp per event (start of 2H, 1H box complete).
- F3 NCAAB mapping (pregame quotes only, not used in live gate): legs=6522, games=624, dates=17. No local live in-game NCAAB totals exist.

## 2. Mechanism: extreme 1H shocks and pace/whistle vs 3PT luck decomposition

| fold | thr | n | mean_shock | live_delta | Over_rate | Over_CI_gid | mean(y-live) | B1_close_pOver | model_pOver |
|---|---|---|---|---|---|---|---|---|---|
| F2 | 8 | 635 | 13.297 | 20.357 | 0.4898 | [0.452, 0.5291] | 0.311 | 0.1079 | 0.4821 |
| F2 | 12 | 321 | 16.699 | 24.173 | 0.4953 | [0.4455, 0.5514] | 0.9 | 0.0728 | 0.488 |
| F2 | 15 | 172 | 19.541 | 27.361 | 0.4767 | [0.4012, 0.5465] | 0.621 | 0.0522 | 0.4916 |
| F2 | 18 | 94 | 22.144 | 30.281 | 0.4574 | [0.3617, 0.5532] | -0.153 | 0.0383 | 0.4921 |

Decomposition split at OOS F2 extreme shock >=+12 (train-median regimes; pw = pace/whistle prior shock, luck = in-half residual proxy):

| regime | n | Over_rate | Over_CI_gid | mean(y-live) | mean_pw_shock | mean_luck_proxy | p_PACEFOUL | p_LUCK |
|---|---|---|---|---|---|---|---|---|
| pw_hi | 86 | 0.5581 | [0.4419, 0.6628] | 2.829 | -2.109 | 18.396 | 0.4649 | 0.457 |
| pw_lo | 235 | 0.4723 | [0.4085, 0.5404] | 0.195 | -7.941 | 23.154 | 0.4964 | 0.504 |
| luck_hi | 321 | 0.4953 | [0.4393, 0.5514] | 0.9 | -6.378 | 21.879 | 0.488 | 0.4914 |
| whistle_hi | 198 | 0.4646 | [0.3939, 0.5354] | 0.344 | -6.638 | 21.608 | 0.4886 | 0.4993 |
| pace_hi | 172 | 0.4767 | [0.407, 0.5465] | 1.189 | -6.525 | 22.128 | 0.4979 | 0.4816 |

`Over_rate` is P(final_total > live efficient line `L_pre + a + b*h1_shock`). The decomposition asks whether pace/whistle-driven shocks persist Over while 3PT-luck residuals revert Under; the OOS regime rows show the split directly.

## 3. NCAAB F1/F2 OOS score vs BOTH baselines

| fold | n_train | n_test | live_beta | live_sigma | close_sigma |
|---|---|---|---|---|---|
| F1 | 5443 | 5761 | 1.1402 | 10.4703 | 14.4577 |
| F2 | 11204 | 5703 | 1.1218 | 10.3644 | 14.3171 |

Primary model `NC627_PACEFOUL` conditional cells (delta<0 = better; CI clustered; BH q across all formal cells):

| fold | cell | baseline | n | base_brier | model_brier | delta | CI_gid | q_BH |
|---|---|---|---|---|---|---|---|---|
| F1 | thr12 | B1_MARKET_CLOSE | 303 | 0.394438 | 0.262128 | -0.13231 | [-0.17314, -0.088557] | 0.003748 |
| F1 | thr12 | B1_LIVE_MARKET | 303 | 0.25 | 0.262128 | 0.012128 | [0.002096, 0.02133] | 0.049726 |
| F1 | thr15 | B1_MARKET_CLOSE | 146 | 0.427248 | 0.267208 | -0.160039 | [-0.220168, -0.098468] | 0.003748 |
| F1 | thr15 | B1_LIVE_MARKET | 146 | 0.25 | 0.267208 | 0.017208 | [0.001059, 0.033004] | 0.092121 |
| F1 | thr18 | B1_MARKET_CLOSE | 59 | 0.407729 | 0.263951 | -0.143778 | [-0.250149, -0.037787] | 0.013267 |
| F1 | thr18 | B1_LIVE_MARKET | 59 | 0.25 | 0.263951 | 0.013951 | [-0.00808, 0.036047] | 0.375264 |
| F1 | structhi | B1_MARKET_CLOSE | 131 | 0.308587 | 0.255547 | -0.05304 | [-0.125305, 0.01543] | 0.247597 |
| F1 | structhi | B1_LIVE_MARKET | 131 | 0.25 | 0.255547 | 0.005547 | [-0.003685, 0.014878] | 0.404248 |
| F1 | luckhi | B1_MARKET_CLOSE | 303 | 0.394438 | 0.262128 | -0.13231 | [-0.17608, -0.09078] | 0.003748 |
| F1 | luckhi | B1_LIVE_MARKET | 303 | 0.25 | 0.262128 | 0.012128 | [0.002753, 0.021783] | 0.029255 |
| F1 | whistlehi | B1_MARKET_CLOSE | 159 | 0.39923 | 0.26242 | -0.136811 | [-0.199471, -0.075833] | 0.003748 |
| F1 | whistlehi | B1_LIVE_MARKET | 159 | 0.25 | 0.26242 | 0.01242 | [0.000102, 0.025356] | 0.117588 |
| F2 | thr12 | B1_MARKET_CLOSE | 321 | 0.428146 | 0.253071 | -0.175075 | [-0.221902, -0.131341] | 0.003748 |
| F2 | thr12 | B1_LIVE_MARKET | 321 | 0.25 | 0.253071 | 0.003071 | [-0.002021, 0.008265] | 0.392922 |
| F2 | thr15 | B1_MARKET_CLOSE | 172 | 0.43037 | 0.253717 | -0.176653 | [-0.24263, -0.112672] | 0.003748 |
| F2 | thr15 | B1_LIVE_MARKET | 172 | 0.25 | 0.253717 | 0.003717 | [-0.00417, 0.011876] | 0.513665 |
| F2 | thr18 | B1_MARKET_CLOSE | 94 | 0.425426 | 0.249866 | -0.17556 | [-0.265622, -0.087581] | 0.003748 |
| F2 | thr18 | B1_LIVE_MARKET | 94 | 0.25 | 0.249866 | -0.000134 | [-0.011859, 0.01199] | 0.9995 |
| F2 | structhi | B1_MARKET_CLOSE | 86 | 0.479328 | 0.251555 | -0.227773 | [-0.310495, -0.145268] | 0.003748 |
| F2 | structhi | B1_LIVE_MARKET | 86 | 0.25 | 0.251555 | 0.001555 | [-0.010539, 0.013435] | 0.891911 |
| F2 | luckhi | B1_MARKET_CLOSE | 321 | 0.428146 | 0.253071 | -0.175075 | [-0.218543, -0.128411] | 0.003748 |
| F2 | luckhi | B1_LIVE_MARKET | 321 | 0.25 | 0.253071 | 0.003071 | [-0.002087, 0.008194] | 0.405532 |
| F2 | whistlehi | B1_MARKET_CLOSE | 198 | 0.398843 | 0.251836 | -0.147007 | [-0.206557, -0.089561] | 0.003748 |
| F2 | whistlehi | B1_LIVE_MARKET | 198 | 0.25 | 0.251836 | 0.001836 | [-0.004015, 0.0078] | 0.693891 |

All-model F1/F2 conditional pass summary (beats BOTH baselines on brier/logloss both clusters, delta<0 & CI upper<0 & BH q<=0.05):

| fold | spec | cell | n_pass | n_total | pass_all |
|---|---|---|---|---|---|
| F1 | NC627_BASIC | thr12 | 4 | 8 | False |
| F1 | NC627_BASIC | thr15 | 4 | 8 | False |
| F1 | NC627_BASIC | thr18 | 4 | 8 | False |
| F1 | NC627_BASIC | structhi | 6 | 8 | False |
| F1 | NC627_BASIC | luckhi | 4 | 8 | False |
| F1 | NC627_BASIC | whistlehi | 4 | 8 | False |
| F1 | NC627_DECOMP | thr12 | 4 | 8 | False |
| F1 | NC627_DECOMP | thr15 | 4 | 8 | False |
| F1 | NC627_DECOMP | thr18 | 4 | 8 | False |
| F1 | NC627_DECOMP | structhi | 2 | 8 | False |
| F1 | NC627_DECOMP | luckhi | 4 | 8 | False |
| F1 | NC627_DECOMP | whistlehi | 4 | 8 | False |
| F1 | NC627_PACEFOUL | thr12 | 4 | 8 | False |
| F1 | NC627_PACEFOUL | thr15 | 4 | 8 | False |
| F1 | NC627_PACEFOUL | thr18 | 4 | 8 | False |
| F1 | NC627_PACEFOUL | structhi | 2 | 8 | False |
| F1 | NC627_PACEFOUL | luckhi | 4 | 8 | False |
| F1 | NC627_PACEFOUL | whistlehi | 4 | 8 | False |
| F1 | NC627_LUCK | thr12 | 4 | 8 | False |
| F1 | NC627_LUCK | thr15 | 4 | 8 | False |
| F1 | NC627_LUCK | thr18 | 4 | 8 | False |
| F1 | NC627_LUCK | structhi | 2 | 8 | False |
| F1 | NC627_LUCK | luckhi | 4 | 8 | False |
| F1 | NC627_LUCK | whistlehi | 4 | 8 | False |
| F1 | NC627_CRE | thr12 | 4 | 8 | False |
| F1 | NC627_CRE | thr15 | 4 | 8 | False |
| F1 | NC627_CRE | thr18 | 4 | 8 | False |
| F1 | NC627_CRE | structhi | 2 | 8 | False |
| F1 | NC627_CRE | luckhi | 4 | 8 | False |
| F1 | NC627_CRE | whistlehi | 4 | 8 | False |
| F2 | NC627_BASIC | thr12 | 4 | 8 | False |
| F2 | NC627_BASIC | thr15 | 4 | 8 | False |
| F2 | NC627_BASIC | thr18 | 4 | 8 | False |
| F2 | NC627_BASIC | structhi | 4 | 8 | False |
| F2 | NC627_BASIC | luckhi | 4 | 8 | False |
| F2 | NC627_BASIC | whistlehi | 4 | 8 | False |
| F2 | NC627_DECOMP | thr12 | 4 | 8 | False |
| F2 | NC627_DECOMP | thr15 | 4 | 8 | False |
| F2 | NC627_DECOMP | thr18 | 4 | 8 | False |
| F2 | NC627_DECOMP | structhi | 4 | 8 | False |
| F2 | NC627_DECOMP | luckhi | 4 | 8 | False |
| F2 | NC627_DECOMP | whistlehi | 4 | 8 | False |
| F2 | NC627_PACEFOUL | thr12 | 4 | 8 | False |
| F2 | NC627_PACEFOUL | thr15 | 4 | 8 | False |
| F2 | NC627_PACEFOUL | thr18 | 4 | 8 | False |
| F2 | NC627_PACEFOUL | structhi | 4 | 8 | False |
| F2 | NC627_PACEFOUL | luckhi | 4 | 8 | False |
| F2 | NC627_PACEFOUL | whistlehi | 4 | 8 | False |
| F2 | NC627_LUCK | thr12 | 4 | 8 | False |
| F2 | NC627_LUCK | thr15 | 4 | 8 | False |
| F2 | NC627_LUCK | thr18 | 4 | 8 | False |
| F2 | NC627_LUCK | structhi | 4 | 8 | False |
| F2 | NC627_LUCK | luckhi | 4 | 8 | False |
| F2 | NC627_LUCK | whistlehi | 4 | 8 | False |
| F2 | NC627_CRE | thr12 | 4 | 8 | False |
| F2 | NC627_CRE | thr15 | 4 | 8 | False |
| F2 | NC627_CRE | thr18 | 4 | 8 | False |
| F2 | NC627_CRE | structhi | 4 | 8 | False |
| F2 | NC627_CRE | luckhi | 4 | 8 | False |
| F2 | NC627_CRE | whistlehi | 4 | 8 | False |

Historical primary gate (both folds, 8/8 tests per fold vs both baselines): F1=False (4/8); F2=False (4/8); both folds=False.

## 4. F3 NBA live panel: score vs Kalshi mid and B1_LIVE_MARKET

| cell | spec | n | dates | actual_Over | Kalshi_mid_Over | model_Over | Brier_mid | Brier_model | LL_mid | LL_model |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | NBA627_PACEFOUL | 89 | 15 | 0.4831 | 0.4993 | 0.4944 | 0.245204 | 0.269662 | 0.681795 | 0.734004 |
| ALL | NBA627_CRE | 89 | 15 | 0.4831 | 0.4993 | 0.4953 | 0.245204 | 0.270452 | 0.681795 | 0.735887 |
| thr12 | NBA627_PACEFOUL | 12 | 6 | 0.5 | 0.5088 | 0.4471 | 0.24184 | 0.283029 | 0.6769 | 0.762205 |
| thr12 | NBA627_CRE | 12 | 6 | 0.5 | 0.5088 | 0.4506 | 0.24184 | 0.283931 | 0.6769 | 0.763965 |
| thr15 | NBA627_PACEFOUL | 6 | 4 | 0.5 | 0.5158 | 0.4149 | 0.239554 | 0.300563 | 0.672414 | 0.801396 |
| thr15 | NBA627_CRE | 6 | 4 | 0.5 | 0.5158 | 0.4099 | 0.239554 | 0.299067 | 0.672414 | 0.797478 |

Alt-OVER band (side YES, alt line, ask 0.80-0.92) score rows:

| cell | spec | n | dates | avg_ask | actual_hit | Kalshi_mid | model_p | Brier_mid | Brier_model |
|---|---|---|---|---|---|---|---|---|---|
| alt80_92_ALL | NBA627_PACEFOUL | 266 | 14 | 0.8655 | 0.8233 | 0.858 | 0.7994 | 0.143693 | 0.152685 |
| alt80_92_ALL | NBA627_CRE | 266 | 14 | 0.8655 | 0.8233 | 0.858 | 0.8004 | 0.143693 | 0.153004 |
| alt80_92_thr12 | NBA627_PACEFOUL | 41 | 6 | 0.8654 | 0.9512 | 0.8594 | 0.7685 | 0.05482 | 0.081233 |
| alt80_92_thr12 | NBA627_CRE | 41 | 6 | 0.8654 | 0.9512 | 0.8594 | 0.7721 | 0.05482 | 0.080412 |

F3 score pass vs BOTH Kalshi mid and B1_LIVE_MARKET: False (Kalshi-mid-only pass=False).

## 5. F3 NBA live real-ask taker ROI arms (net of exact ceil fee)

| type | model | band | thr | tau | n | dates | avg_ask | hit | ROI | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| threshold | none | main_over_50_65 | 0 | 0.0 | 67 | 14 | 0.5224 | 0.5075 | -0.06439 | [-0.28394, 0.16023] | [-0.20725, 0.06932] |
| threshold | none | main_over_50_65 | 8 | 0.0 | 15 | 8 | 0.538 | 0.6667 | 0.19474 | [-0.28401, 0.59514] | [-0.11895, 0.57621] |
| threshold | none | main_over_50_65 | 12 | 0.0 | 7 | 4 | 0.5471 | 0.7143 | 0.25945 | [-0.28234, 0.80424] | [-0.13043, 0.79641] |
| threshold | none | alt_over_80_92 | 0 | 0.0 | 266 | 14 | 0.8655 | 0.8233 | -0.06178 | [-0.15421, 0.01842] | [-0.13054, -0.00144] |
| threshold | none | alt_over_80_92 | 8 | 0.0 | 79 | 9 | 0.8659 | 0.9114 | 0.03821 | [-0.0948, 0.12634] | [-0.07812, 0.12827] |
| threshold | none | alt_over_80_92 | 12 | 0.0 | 41 | 6 | 0.8654 | 0.9512 | 0.08363 | [-0.00484, 0.14226] | [0.00948, 0.14604] |
| model_edge | NBA627_PACEFOUL | main_over_50_65 | 0 | 0.03 | 22 | 12 | 0.5223 | 0.5 | -0.07795 | [-0.49111, 0.32242] | [-0.48931, 0.23131] |
| model_edge | NBA627_PACEFOUL | alt_over_80_92 | 0 | 0.03 | 14 | 5 | 0.8443 | 0.8571 | -0.00083 | [-0.38232, 0.18026] | [-0.35897, 0.17773] |
| model_edge | NBA627_CRE | main_over_50_65 | 0 | 0.03 | 22 | 12 | 0.5223 | 0.5 | -0.07795 | [-0.49154, 0.27037] | [-0.48719, 0.23242] |
| model_edge | NBA627_CRE | alt_over_80_92 | 0 | 0.03 | 14 | 5 | 0.8443 | 0.8571 | -0.00083 | [-0.36479, 0.17879] | [-0.33333, 0.1782] |

Regime-conditioned ROI arms (pace/whistle vs 3PT-luck decomposition splits):

| regime | band | thr | n | dates | hit | ROI | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|
| pw_hi | main_over_50_65 | 0 | 34 | 11 | 0.5882 | 0.07875 | [-0.24571, 0.35648] | [-0.14006, 0.2832] |
| pw_hi | main_over_50_65 | 8 | 12 | 8 | 0.6667 | 0.18694 | [-0.2722, 0.65165] | [-0.11894, 0.63934] |
| pw_lo | main_over_50_65 | 0 | 33 | 11 | 0.4242 | -0.21348 | [-0.49695, 0.11052] | [-0.46273, 0.00714] |
| luck3_hi | main_over_50_65 | 0 | 31 | 9 | 0.4194 | -0.22342 | [-0.52522, 0.08568] | [-0.47881, 0.03628] |
| luck3_hi | main_over_50_65 | 8 | 11 | 6 | 0.5455 | -0.01478 | [-0.52077, 0.51007] | [-0.56013, 0.51007] |
| luck3_lo | main_over_50_65 | 0 | 36 | 12 | 0.5833 | 0.07143 | [-0.23197, 0.37546] | [-0.11661, 0.25] |
| pw_hi | alt_over_80_92 | 0 | 168 | 12 | 0.869 | -0.01044 | [-0.1153, 0.07713] | [-0.10065, 0.06747] |
| pw_hi | alt_over_80_92 | 8 | 62 | 9 | 0.9516 | 0.08376 | [0.0107, 0.14009] | [0.02985, 0.14328] |
| pw_lo | alt_over_80_92 | 0 | 98 | 11 | 0.7449 | -0.14998 | [-0.31359, -0.00352] | [-0.27367, -0.06671] |
| pw_lo | alt_over_80_92 | 8 | 17 | 5 | 0.7647 | -0.1281 | [-0.61954, 0.14286] | [-0.61953, 0.14247] |
| luck3_hi | alt_over_80_92 | 0 | 126 | 10 | 0.8095 | -0.07826 | [-0.21918, 0.04394] | [-0.2278, 0.05428] |
| luck3_hi | alt_over_80_92 | 8 | 56 | 7 | 0.875 | -0.00447 | [-0.18596, 0.11857] | [-0.19224, 0.11952] |
| luck3_lo | alt_over_80_92 | 0 | 140 | 14 | 0.8357 | -0.04692 | [-0.16792, 0.05669] | [-0.17058, 0.03881] |
| luck3_lo | alt_over_80_92 | 8 | 23 | 6 | 1.0 | 0.14257 | [0.13578, 0.14888] | [0.13813, 0.1488] |

Net-of-fee real-ask taker ROI pass (both gid/date clustered CI>0, BH q<=0.05): True; passing arms=[{"arm": "REG_pw_hi_alt_over_80_92_thr8", "n": 62, "n_dates": 9, "roi": 0.08376, "q_bh": 0.041149, "ci": [0.0107, 0.14009]}, {"arm": "REG_luck3_lo_alt_over_80_92_thr8", "n": 23, "n_dates": 6, "roi": 0.14257, "q_bh": 0.003748, "ci": [0.13578, 0.14888]}].

Combo study (F3 alt-OVER same-date event pairs; independent product vs Gaussian copula rho_train=-0.01762, H29 RFQ cut=1.0854):

| joint_model | Brier | LogLoss |
|---|---|---|
| independent_product | 0.198949 | 0.58757 |
| gaussian_copula | 0.199235 | 0.588177 |
| kalshi_mid_product | 0.186038 | 0.560218 |
| independent_product_h29cut | 0.21117 | 0.613712 |

Combo pairs n=319 on 12 ET dates, joint hit rate=0.7555. No combo ROI/EDGE claim is made.

## 6. Maker fill-conditional simulation (diagnostic only)

| cell|policy | n | n_fill | dates | fill_rate | y_all | y_fill | adverse_vs_all |
|---|---|---|---|---|---|---|---|
| ALL|bid | 9989 | 1260 | 10 | 0.12614 | 0.50566 | 0.52698 | 0.02133 |
| ALL|bid1c | 9989 | 2508 | 10 | 0.25108 | 0.50566 | 0.51037 | 0.00471 |
| NCAAB_TOTAL|bid | 1758 | 206 | 10 | 0.11718 | 0.51024 | 0.47573 | -0.03451 |
| NCAAB_TOTAL|bid1c | 1758 | 380 | 10 | 0.21615 | 0.51024 | 0.46053 | -0.04971 |
| NCAAB_TOTAL_YES|bid | 871 | 94 | 10 | 0.10792 | 0.47532 | 0.59574 | 0.12043 |
| NCAAB_TOTAL_YES|bid1c | 871 | 161 | 10 | 0.18485 | 0.47532 | 0.53416 | 0.05885 |
| NCAAB_TOTAL_YES_50_65|bid | 229 | 48 | 10 | 0.20961 | 0.62009 | 0.64583 | 0.02575 |
| NCAAB_TOTAL_YES_50_65|bid1c | 229 | 62 | 10 | 0.27074 | 0.62009 | 0.62903 | 0.00894 |
| NCAAB_TOTAL_YES_80_92|bid | 76 | 1 | 8 | 0.01316 | 0.77632 | 1.0 | 0.22368 |
| NCAAB_TOTAL_YES_80_92|bid1c | 76 | 8 | 8 | 0.10526 | 0.77632 | 0.875 | 0.09868 |
| NBA_ALL|bid | 5536 | 677 | 9 | 0.12229 | 0.50036 | 0.53619 | 0.03583 |
| NBA_ALL|bid1c | 5536 | 1476 | 9 | 0.26662 | 0.50036 | 0.51558 | 0.01522 |
| NBA_TOTAL | 0 | - | - | - | - | - | - |

Shadow cache: 9989 rows, 10 ET dates, KXNBATOTAL present=False; gate-eligible 15+ dates=False. No maker ROI/EDGE claim is made.

## 7. NFL supplemental

NFL available PBP 2023-2025 rows=816; results in JSON (`fbq627_idea401_live_2h_over_continuation_pace_foul_shocks.json`). 2020-2022 1H scores are unavailable locally, so supplemental only.

## 8. Gates and verdict

- F1 pass=False (4/8); F2 pass=False (4/8).
- F3 score pass=False; F3 taker ROI pass=True; maker pass=False; AS reduction pass=False.
- **EDGE=False; DEPLOYABLE_FIX=False; VERDICT=NO EDGE.**
- Verdict follows strictly from the gates: historical continuation must beat BOTH B1_market_close and live-market baselines OOS on F1/F2; F3 must deliver positive net-of-fee real-ask ROI (or F3 score/AS reduction) with clustered CI and BH q<=0.05.

## 9. Verification and artifacts

- Formal cells: 1042; BH q<=0.05: 377; Holm q<=0.05: 0.
- frozen_evaluator: status=ok, variant=F3_LIVE_MAIN_OVER_0.50_0.65_NBA627_PACEFOUL, preds_rows=67, metrics={"n": 67, "hit_rate": 0.5074626865671642, "brier": 0.2715768930928504, "log_loss": 0.7381331068390736, "brier_model": 0.2715768930928504, "brier_market": 0.24834029850746267, "brier_skill_vs_market": -0.09356755518552884, "ece_10bin": 0.12799714554407637, "roi_pre_fee": -0.0285714285714286, "roi_post_fee": -0.06439185470555867, "roi_one_contract_post_fee": -0.06439185470555867, "p_value_roi_post_fee_le0": 0.7396301849075462}.
- blind_recompute: result=REPRO_OK_NO_EDGE, exit=0, promotion_edge=FAIL.
- Temp prediction dumps deleted after eval; no raw prediction CSV/parquet remains.
- Artifacts: `fbq627_idea401_live_2h_over_continuation_pace_foul_shocks.py`, `fbq627_idea401_live_2h_over_continuation_pace_foul_shocks.json`, `fbq627_idea401_live_2h_over_continuation_pace_foul_shocks.md`; shared inputs untouched.
