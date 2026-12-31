# FBQ-967 — NBA two-leg same-player under pairs: lift vs break-even correlation haircut
**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; confidence: moderate-high for NO executable edge claim on the product-of-asks diagnostic benchmark; moderate for the pair ranking because no real same-player combo/RFQ quote panel exists)
Generated: 2026-12-31T01:52:32.873400+00:00. Study `FBQ-967`. Preregistered primary test: `U_pts_tpm` (`pts+tpm` under, selected only on 2023-24 training lift before OOS scoring).

## 1. Strongest counterargument first
- **Same-game products of single-leg asks are not executable combo prices.** Every F3 ROI uses the product of two single-leg Kalshi asks; a real same-player pair ticket is one correlated bet whose RFQ price already embeds shared minutes/usage shocks. The combo log has no synchronized same-player UNDER pair quote panel, so no fee-adjusted real-combo ROI can pass the EDGE gate.
- **The market may already price this correlation.** The primary pair `U_pts_tpm` shows historical OOS lifts 1.566, 1.586 on real-vig implied products and F3 lift 1.331 on real Kalshi mids; its fee-adjusted break-even haircut is 1.230 on F3 (historical folds 1.304, 1.323) vs FBQ-966 realized overall median tax 1.3989037741249992. Fees and spread erode the margin further.
- **F3 is short and partial.** Box-verified canonical Design B OOS has 14 ET dates (gate needs >=15) and B1 consensus close coverage is only n=33 (no rebounds market, starts 2026-12-15). Including Dec-27 gives 15 dates but box/DNP verification is unavailable for Dec-27.
- **Multi-season player box coverage is verified** (`box_compact.parquet`, 552 dates across 2023-24..2026-27 through 2026-12-23) while the PBP cache covers only 6 ET dates (Dec 20-26 2026), so PBP feature tests are underpowered and no broad PBP extrapolation is possible.
- **The realized tax is structure-dependent.** FBQ-966 has 0 real same-player fills and only 5 same-game fills (median h 1.041); the overall cross-game-dominated median h is 1.399. If real same-player pair RFQs charged near the same-game median instead of overall tax, the best pair's diagnostic break-even could clear; this remains untested without real pair quotes.

## 2. Data, coverage and guardrails
- **Historical NBA panel:** real-vig consensus_main only, 72,425 rows after filters from 73,146; seasons {'2023-24': 24378, '2024-25': 24800, '2025-26': 23247}; 472 ET dates, 1281 games, 2023-10-24..2026-04-12; spread_proxy max 0.0500; translated_main_fair rows used=0; mean|yes_ask-fair|=0.0339, share ask_sum>1=1.000.
- **F3 Dec-2026 real Kalshi asks:** quote_time_log files=648, pregame rows=3,812,158, unique legs=85,108, ET dates=29; results.jsonl rows=38,257, finalized keys=37,711; coverage gate (15+ dates, 23k+ legs)=True; Nov28-29 rows=0. Derived leg panel rows=37,485, tickers=19,101, ET dates=20 (2026-12-03..2026-12-27); ET date == ET(game_start_utc) share=1.0000. Note: `kalshi_pregame_snapshots.parquet` is absent locally; quote_time_log (real Kalshi asks) is audited and used.
- **Box/PBP coverage:** `nba_box_player_games.parquet` rows=6,579, dates=36 (2026-11-18..2026-12-26), box date == ET from nba_games share=1.0000; dnp rows=1034. PBP cache covers 6 ET dates only (2026-12-20..26). Multi-season box features use `box_compact.parquet` (552 dates through 2026-12-23, 2023-24..2026-27).
- **B1 close:** rows=60072, dates=11 (2026-12-15..2026-12-26), markets={'player_points': 30902, 'player_threes': 14591, 'player_assists': 14579} (no player_rebounds; partial coverage documented).
- **F3 pair audits:** legs after filters main=18,141, sensitivity incl Dec27=20,217; box match main=1.0000; under no-side legs main=9066; DNP legs excluded=0; box settlement match by market (no-side)={'pts': 1.0, 'reb': 0.9984387197501952, 'ast': 1.0, 'tpm': 1.0}; Dec27 box-unverified legs=2076. Synchronized snapshot, ask [0.20,0.80], spread<=0.05, one pair per player-game, exact ceil fee, ET joins only.
- **Guardrails:** no SQLite opened; no bets/orders/APIs; no maker ROI claim; no synthetic translated_main_fair rows; F3 uses real Kalshi asks; product of single-leg asks is always labelled a diagnostic, not executable combo ROI; Nov28-29 never fit or evaluated; no raw prediction dumps retained.

## 3. Preregistration
- Selection used only 2023-24 training data: criterion `highest under-pair lift joint_mean / product(real-vig implied unders) on 2023-24, spread<=0.05, one pair per player-game, prior to OOS scoring`. Selected `U_pts_tpm` (`pts+tpm` under).

| candidate | direction | n 2023-24 | dates | joint | mean p_ind | lift | lift vs ask | h_be_fee |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| U_pts_tpm | under | 5512 | 152 | 0.398 | 0.2536 | 1.569 | 1.373 | 1.304 |
| U_pts_reb | under | 6286 | 152 | 0.322 | 0.2509 | 1.282 | 1.123 | 1.053 |
| U_reb_tpm | under | 5559 | 152 | 0.309 | 0.2550 | 1.212 | 1.061 | 0.992 |
| U_reb_ast | under | 5794 | 152 | 0.301 | 0.2527 | 1.190 | 1.042 | 0.972 |
| U_pts_ast | under | 5789 | 152 | 0.283 | 0.2517 | 1.126 | 0.986 | 0.916 |
| U_ast_tpm | under | 5135 | 152 | 0.278 | 0.2548 | 1.093 | 0.956 | 0.889 |

## 4. Historical pair lift vs product of real-vig implied unders
Real-vig consensus_main only; lift = joint under rate / mean product of implied unders; CIs are cluster bootstrap (game and ET-date).

| variant | side | n | dates | games | joint | mean p_ind | mean ask | lift | lift CI date | lift CI game | p_lift | lift vs ask | h_be_fee | ROI h=1.4 diag |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| U_pts_reb | under | 18765 | 471 | 1279 | 0.309 | 0.2521 | 0.2875 | 1.227 | [1.202, 1.252] | [1.203, 1.251] | 0.0007 | 1.076 | 1.007 | -28.09% |
| O_pts_reb | over | 18765 | 471 | 1279 | 0.271 | 0.2479 | 0.2827 | 1.095 | [1.071, 1.117] | [1.070, 1.119] | 0.0007 | 0.960 | 0.889 | -36.50% |
| U_pts_ast | under | 17459 | 471 | 1279 | 0.284 | 0.2522 | 0.2880 | 1.128 | [1.103, 1.153] | [1.103, 1.155] | 0.0007 | 0.988 | 0.919 | -34.40% |
| O_pts_ast | over | 17459 | 471 | 1279 | 0.254 | 0.2478 | 0.2829 | 1.025 | [0.999, 1.050] | [1.000, 1.051] | 0.0306 | 0.898 | 0.828 | -40.93% |
| U_pts_tpm | under | 16531 | 471 | 1280 | 0.403 | 0.2559 | 0.2919 | 1.573 | [1.546, 1.600] | [1.548, 1.600] | 0.0007 | 1.379 | 1.311 | -6.39% |
| O_pts_tpm | over | 16531 | 471 | 1280 | 0.349 | 0.2441 | 0.2786 | 1.429 | [1.403, 1.456] | [1.403, 1.455] | 0.0007 | 1.252 | 1.181 | -15.68% |
| U_reb_ast | under | 17390 | 471 | 1279 | 0.296 | 0.2544 | 0.2906 | 1.163 | [1.138, 1.188] | [1.140, 1.188] | 0.0007 | 1.019 | 0.950 | -32.16% |
| O_reb_ast | over | 17390 | 471 | 1279 | 0.258 | 0.2457 | 0.2806 | 1.049 | [1.022, 1.074] | [1.025, 1.071] | 0.0013 | 0.919 | 0.849 | -39.48% |
| U_reb_tpm | under | 16448 | 471 | 1279 | 0.300 | 0.2583 | 0.2948 | 1.163 | [1.137, 1.188] | [1.138, 1.189] | 0.0007 | 1.019 | 0.951 | -32.08% |
| O_reb_tpm | over | 16448 | 471 | 1279 | 0.238 | 0.2419 | 0.2762 | 0.985 | [0.959, 1.009] | [0.959, 1.009] | 0.8827 | 0.863 | 0.796 | -43.56% |
| U_ast_tpm | under | 15509 | 471 | 1279 | 0.288 | 0.2578 | 0.2946 | 1.116 | [1.091, 1.142] | [1.091, 1.141] | 0.0007 | 0.977 | 0.910 | -35.07% |
| O_ast_tpm | over | 15509 | 471 | 1279 | 0.235 | 0.2422 | 0.2768 | 0.970 | [0.942, 0.999] | [0.942, 0.999] | 0.9793 | 0.849 | 0.783 | -44.53% |

### Line-band view (under pairs, historical, thresholds = 2023-24 median line per stat)
| variant | band | n | dates | games | joint | mean p_ind | lift | lift CI date | lift vs ask | h_be_fee |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| U_pts_reb | hi|hi | 4318 | 471 | 1275 | 0.310 | 0.2545 | 1.218 | [1.163, 1.270] | 1.068 | 0.999 |
| U_pts_reb | hi|lo | 4612 | 471 | 1271 | 0.301 | 0.2496 | 1.206 | [1.151, 1.258] | 1.058 | 0.988 |
| U_pts_reb | lo|hi | 2520 | 465 | 1173 | 0.335 | 0.2532 | 1.323 | [1.254, 1.391] | 1.160 | 1.091 |
| U_pts_reb | lo|lo | 7315 | 470 | 1272 | 0.306 | 0.2519 | 1.214 | [1.176, 1.251] | 1.064 | 0.994 |
| U_pts_ast | hi|hi | 5554 | 471 | 1279 | 0.283 | 0.2538 | 1.116 | [1.071, 1.167] | 0.980 | 0.910 |
| U_pts_ast | hi|lo | 3194 | 467 | 1211 | 0.271 | 0.2501 | 1.084 | [1.024, 1.148] | 0.949 | 0.879 |
| U_pts_ast | lo|hi | 1657 | 445 | 964 | 0.302 | 0.2585 | 1.169 | [1.079, 1.259] | 1.026 | 0.958 |
| U_pts_ast | lo|lo | 7054 | 470 | 1259 | 0.287 | 0.2504 | 1.147 | [1.110, 1.183] | 1.003 | 0.933 |
| U_pts_tpm | hi|hi | 3864 | 469 | 1256 | 0.412 | 0.2629 | 1.566 | [1.511, 1.627] | 1.374 | 1.307 |
| U_pts_tpm | hi|lo | 4553 | 471 | 1262 | 0.381 | 0.2494 | 1.529 | [1.474, 1.592] | 1.341 | 1.270 |
| U_pts_tpm | lo|hi | 652 | 351 | 529 | 0.457 | 0.2760 | 1.656 | [1.532, 1.792] | 1.453 | 1.389 |
| U_pts_tpm | lo|lo | 7462 | 470 | 1271 | 0.406 | 0.2545 | 1.596 | [1.554, 1.636] | 1.398 | 1.329 |
| U_reb_ast | hi|hi | 2720 | 469 | 1218 | 0.291 | 0.2591 | 1.124 | [1.063, 1.184] | 0.986 | 0.918 |
| U_reb_ast | hi|lo | 3673 | 469 | 1242 | 0.289 | 0.2542 | 1.135 | [1.079, 1.188] | 0.993 | 0.924 |
| U_reb_ast | lo|hi | 4424 | 470 | 1268 | 0.303 | 0.2548 | 1.190 | [1.133, 1.252] | 1.044 | 0.975 |
| U_reb_ast | lo|lo | 6573 | 470 | 1263 | 0.297 | 0.2523 | 1.178 | [1.140, 1.217] | 1.030 | 0.961 |
| U_reb_tpm | hi|hi | 1078 | 401 | 738 | 0.324 | 0.2778 | 1.165 | [1.056, 1.267] | 1.022 | 0.959 |
| U_reb_tpm | hi|lo | 3975 | 471 | 1257 | 0.301 | 0.2618 | 1.151 | [1.091, 1.207] | 1.009 | 0.942 |
| U_reb_tpm | lo|hi | 3421 | 469 | 1238 | 0.299 | 0.2637 | 1.133 | [1.075, 1.191] | 0.993 | 0.927 |
| U_reb_tpm | lo|lo | 7974 | 470 | 1274 | 0.297 | 0.2516 | 1.182 | [1.143, 1.219] | 1.035 | 0.966 |
| U_ast_tpm | hi|hi | 2806 | 466 | 1202 | 0.283 | 0.2655 | 1.064 | [1.002, 1.125] | 0.933 | 0.867 |
| U_ast_tpm | hi|lo | 4047 | 471 | 1258 | 0.292 | 0.2562 | 1.138 | [1.085, 1.192] | 0.997 | 0.929 |
| U_ast_tpm | lo|hi | 1601 | 450 | 981 | 0.282 | 0.2710 | 1.039 | [0.965, 1.122] | 0.909 | 0.845 |
| U_ast_tpm | lo|lo | 7055 | 470 | 1269 | 0.289 | 0.2526 | 1.144 | [1.107, 1.184] | 1.000 | 0.932 |

## 5. Break-even haircut vs FBQ-966 realized tax
- FBQ-966 extracted: overall median h_gross=1.3989037741249992 (date CI [1.229831219369279, 1.6130087573837706]), same_game median h_gross=1.04093618513324 (n=5), cross_game median=1.4293168193978856 (n=336), same_player real fills n=0; overall median h_allin_rule_fee=3.7119097756226123.
- Break-even h_be_fee solves mean(y - h*ask_prod - fee_ceil(h*ask_prod)) = 0 on rows with ask_prod<=0.625; gross h = sum(y)/sum(ask_prod).

| context | n | dates | h_be_fee | clears realized overall tax | clears same_game tax | clears grid 1.0/1.2/1.4/1.6 |
|---|---:|---:|---:|---|---|---|
| hist_all_under | 16531 | 471 | 1.311 | False | True | 1/1/0/0 |
| test_2024-25 | 5682 | 160 | 1.304 | False | True | 1/1/0/0 |
| test_2025-26 | 5337 | 159 | 1.323 | False | True | 1/1/0/0 |
| f3_canonical_oos | 456 | 14 | 1.230 | False | True | 1/1/0/0 |
| f3_sensitivity_incl_dec27 | 520 | 15 | 1.211 | False | True | 1/1/0/0 |

### Fee-adjusted ROI at stated grid (product-of-asks diagnostic only)
| context | n | h=1.0 ROI (date CI) | h=1.2 ROI | h=1.4 ROI (date CI) | h=1.4 game CI | h=1.6 ROI | profit/contract h=1.4 ($) |
|---|---:|---|---|---|---|---|---:|
| U_pts_tpm hist all | 16531 | +31.06% [+28.8, +33.4] | +9.21% [+7.2, +11.2] | -6.39% [-8.0, -4.7] | [-8.1, -4.7] | -18.09% [-19.6, -16.6] | -0.026 |
| test_2024-25 hist WF | 5682 | +30.44% [+26.4, +34.4] | +8.70% [+5.5, +11.7] | -6.83% [-9.7, -4.1] | [-9.5, -4.0] | -18.48% [-21.0, -16.1] | -0.028 |
| test_2025-26 hist WF | 5337 | +32.34% [+28.1, +36.2] | +10.29% [+7.2, +13.7] | -5.47% [-8.4, -2.7] | [-8.4, -2.5] | -17.28% [-19.9, -14.8] | -0.022 |
| F3 canonical OOS | 456 | +23.56% [+15.3, +31.8] | +2.56% [-4.6, +9.9] | -12.04% [-18.0, -6.1] | [-21.9, -1.7] | -22.70% [-27.8, -17.7] | -0.047 |
| F3 sensitivity incl Dec27 | 520 | +21.60% [+13.7, +29.8] | +0.92% [-5.6, +8.0] | -13.45% [-19.0, -7.6] | [-22.8, -4.3] | -23.94% [-28.8, -19.0] | -0.052 |

## 6. Historical full-season walk-forward OOS
Expanding season splits: train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26. Model p_dep = sigmoid(logit(p_ind)+c) with c fit on train seasons only.

| variant | fold | n | dates | games | joint | mean p_ind | lift | lift CI date | lift vs ask | h_be_fee | c | Brier ind | Brier model | delta Brier | p delta | delta logloss |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| U_pts_reb | test_2024-25 | 6374 | 160 | 433 | 0.302 | 0.2522 | 1.198 | [1.157, 1.237] | 1.051 | 0.981 | 0.349 | 0.2126 | 0.2106 | 0.0020 | 0.0060 | 0.0054 |
| U_pts_reb | test_2025-26 | 6105 | 159 | 425 | 0.305 | 0.2533 | 1.202 | [1.158, 1.242] | 1.055 | 0.986 | 0.300 | 0.2133 | 0.2108 | 0.0026 | 0.0010 | 0.0065 |
| U_pts_ast | test_2024-25 | 6173 | 160 | 433 | 0.282 | 0.2525 | 1.118 | [1.076, 1.158] | 0.979 | 0.910 | 0.164 | 0.2022 | 0.2013 | 0.0009 | 0.0090 | 0.0023 |
| U_pts_ast | test_2025-26 | 5497 | 159 | 425 | 0.288 | 0.2526 | 1.140 | [1.093, 1.191] | 1.000 | 0.931 | 0.159 | 0.2044 | 0.2031 | 0.0013 | 0.0010 | 0.0032 |
| U_pts_tpm | test_2024-25 | 5682 | 160 | 434 | 0.403 | 0.2573 | 1.566 | [1.523, 1.608] | 1.373 | 1.304 | 0.673 | 0.2592 | 0.2380 | 0.0212 | 0.0010 | 0.0510 |
| U_pts_tpm | test_2025-26 | 5337 | 159 | 425 | 0.407 | 0.2567 | 1.586 | [1.540, 1.632] | 1.392 | 1.323 | 0.674 | 0.2614 | 0.2388 | 0.0226 | 0.0010 | 0.0543 |
| U_reb_ast | test_2024-25 | 6138 | 160 | 433 | 0.291 | 0.2549 | 1.144 | [1.104, 1.181] | 1.002 | 0.933 | 0.243 | 0.2057 | 0.2045 | 0.0012 | 0.0050 | 0.0031 |
| U_reb_ast | test_2025-26 | 5458 | 159 | 425 | 0.296 | 0.2557 | 1.157 | [1.111, 1.202] | 1.013 | 0.945 | 0.214 | 0.2078 | 0.2062 | 0.0016 | 0.0030 | 0.0041 |
| U_reb_tpm | test_2024-25 | 5627 | 160 | 433 | 0.294 | 0.2599 | 1.130 | [1.084, 1.175] | 0.990 | 0.923 | 0.271 | 0.2055 | 0.2048 | 0.0007 | 0.1658 | 0.0019 |
| U_reb_tpm | test_2025-26 | 5262 | 159 | 425 | 0.298 | 0.2600 | 1.148 | [1.105, 1.189] | 1.005 | 0.938 | 0.221 | 0.2080 | 0.2066 | 0.0014 | 0.0030 | 0.0037 |
| U_ast_tpm | test_2024-25 | 5490 | 160 | 433 | 0.290 | 0.2599 | 1.115 | [1.076, 1.151] | 0.976 | 0.910 | 0.123 | 0.2028 | 0.2019 | 0.0009 | 0.0020 | 0.0022 |
| U_ast_tpm | test_2025-26 | 4884 | 159 | 425 | 0.295 | 0.2586 | 1.142 | [1.098, 1.189] | 1.000 | 0.933 | 0.139 | 0.2067 | 0.2055 | 0.0012 | 0.0020 | 0.0032 |

## 7. F3 Dec-2026 canonical Design B OOS (real Kalshi asks)
RB911 Design B folds: train 12-03..06/13/19 -> test 12-07..13/14..19/21..27; main panel box-verified through 2026-12-26. Product-of-asks diagnostics only, not executable combo ROI.

| variant | n | dates | games | joint | mean p_ind | mean prod ask | lift | lift CI date | lift CI game | p_lift | lift vs ask | h_be_fee | ROI h=1.0 diag | ROI h=1.4 diag |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|
| U_pts_reb | 490 | 14 | 63 | 0.337 | 0.2812 | 0.2891 | 1.197 | [1.071, 1.315] | [1.063, 1.345] | 0.0027 | 1.165 | 1.099 | +10.15% [-2.8, +22.2] | -21.60% [-31.1, -13.0] |
| U_pts_ast | 320 | 14 | 63 | 0.309 | 0.2843 | 0.2922 | 1.088 | [0.880, 1.294] | [0.914, 1.267] | 0.2272 | 1.059 | 1.001 | +0.13% [-20.2, +20.2] | -28.85% [-43.5, -13.6] |
| U_pts_tpm | 456 | 14 | 63 | 0.366 | 0.2751 | 0.2831 | 1.331 | [1.254, 1.410] | [1.193, 1.476] | 0.0007 | 1.294 | 1.230 | +23.56% [+15.2, +31.8] | -12.04% [-17.9, -5.7] |
| U_reb_ast | 290 | 14 | 63 | 0.297 | 0.2949 | 0.3031 | 1.006 | [0.837, 1.163] | [0.805, 1.237] | 0.5037 | 0.978 | 0.933 | -6.79% [-24.4, +8.7] | -33.72% [-46.7, -21.8] |
| U_reb_tpm | 407 | 14 | 63 | 0.317 | 0.2770 | 0.2854 | 1.144 | [1.039, 1.262] | [0.998, 1.305] | 0.0266 | 1.110 | 1.039 | +3.98% [-6.7, +15.5] | -26.01% [-33.7, -17.7] |
| U_ast_tpm | 273 | 14 | 63 | 0.326 | 0.2954 | 0.3035 | 1.104 | [0.872, 1.343] | [0.928, 1.288] | 0.2199 | 1.074 | 1.027 | +2.77% [-18.7, +25.5] | -26.82% [-43.6, -10.7] |

- **F3 canonical OOS box-verified primary `U_pts_tpm`:** n=456, dates=14, games=63, joint=0.366, lift=1.331 (date CI [1.2561784002302816, 1.413767623363489], game CI [1.191346432144592, 1.4827595710543517]), lift_vs_ask=1.294, h_break_fee=1.2304469096269182; Brier mid=0.2100, model frozen=0.2046, model fold=0.2038; logloss mid=0.6207, frozen=0.5995, fold=0.5992; delta Brier frozen vs mid=0.0054 (p=0.1674), fold vs mid=0.0062 (p=0.0700); B1 subset n=33, dates=7, Brier B1=0.2567941536146905, model frozen=0.2620039145633105; fold c values=[0.407, 0.587, 0.534].
- **F3 sensitivity incl Dec-27 primary `U_pts_tpm`:** n=520, dates=15, games=73, joint=0.358, lift=1.312 (date CI [1.2345077066170047, 1.3954076824389294], game CI [1.1741799186040807, 1.4433634192674814]), lift_vs_ask=1.275, h_break_fee=1.2109065681870739; Brier mid=0.2060, model frozen=0.2023, model fold=0.2011; logloss mid=0.6112, frozen=0.5939, fold=0.5925; delta Brier frozen vs mid=0.0037 (p=0.2364), fold vs mid=0.0050 (p=0.0915); B1 subset n=0, dates=0, Brier B1=None, model frozen=None; fold c values=[0.407, 0.587, 0.534].

## 8. Price-matched placebo
| context | n | dates | lift real | lift placebo | diff lift | p diff | ROI h=1.4 real | ROI h=1.4 placebo | diff ROI | p diff |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F3 canonical OOS | 431 | 10 | 1.299 | 0.928 | 0.371 | 0.0010 | -14.29% | -39.96% | +25.67% | 0.0010 |
| Hist F2 test 2025-26 | 5095 | 139 | 1.586 | 1.072 | 0.514 | 0.0012 | -5.48% | -37.71% | +32.23% | 0.0012 |

## 9. Autonomous feature discovery (WF OOS, all candidates in BH/Holm)
| candidate | source file | verified columns | hist n | hist dates | hist delta Brier | hist p | F3 n | F3 dates | F3 delta Brier | F3 p |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| prior_min_std | fbq_fs_20261228_0809_0009_work/inputs/box_compact.parquet | pid, date_et, min | 11009 | 319 | -0.0001 | 0.9021 | 524 | 17 | -0.0008 | 0.7982 |
| prior_usage_pm | box_compact.parquet | pid, date_et, fga, fta, tov, min | 11013 | 319 | 0.0003 | 0.0779 | 524 | 17 | -0.0048 | 0.9590 |
| prior_tpm_share | box_compact.parquet | pid, date_et, tpm, fga | 11013 | 319 | 0.0005 | 0.0080 | 524 | 17 | -0.0001 | 0.5275 |
| prior_fga_share | box_compact.parquet | pid, date_et, fga, team, gid | 11013 | 319 | 0.0002 | 0.0400 | 524 | 17 | -0.0020 | 0.9990 |
| days_rest | runpod_gpu/batch19_build/data/nba_games.parquet | gid, date, home, away | 11019 | 319 | -0.0000 | 0.7912 | 524 | 17 | 0.0001 | 0.4575 |
| games_last_7d | nba_games.parquet | gid, date, home, away | 11019 | 319 | 0.0000 | 0.3846 | 524 | 17 | -0.0060 | 0.9281 |
| away_at_altitude | nba_games.parquet | gid, date, home, away | 11019 | 319 | 0.0000 | 0.2388 | 228 | 6 | -0.0001 | 0.9750 |
| pbp_q4_min_share | feature_mart/pbp/nba_player_box.parquet | player_id, slate_date_et, q4_minutes, minutes_box | NA | NA | NA | NA | 83 | 4 | 0.0031 | 0.4436 |
| pbp_stint_mean_sec | feature_mart/pbp/nba_stints.parquet | player_id, slate_date_et, duration_sec | NA | NA | NA | NA | 83 | 4 | -0.0143 | 0.9520 |
| pbp_touches_pm | feature_mart/pbp/nba_plays.parquet + nba_player_box.parquet | game_id, slate_date_et, athlete_ids, player_id, minutes_box | NA | NA | NA | NA | 83 | 4 | -0.0019 | 0.7293 |
| market_vig | feature_mart/prop_lines/sport=basketball_nba/part-0.parquet | slate_date_et, player, market, vig, is_pregame | 11019 | 319 | -0.0001 | 0.9271 | NA | NA | NA | NA |
| market_fair_disp | prop_lines parquet | slate_date_et, player, market, over_fair_novig | 10273 | 319 | -0.0000 | 0.5854 | NA | NA | NA | NA |
| market_line_move | prop_lines parquet | slate_date_et, player, market, line, snapshot_ts | 11019 | 319 | -0.0007 | 0.9890 | NA | NA | NA | NA |
| hist_prior_under_dev | fbq_fs_20261228_0809_0009_work/inputs/hist_panel.parquet | pid, player, market, date, p_market, y | 10736 | 319 | -0.0001 | 0.8492 | NA | NA | NA | NA |
| hist_line_vs_prior_z | hist_panel.parquet | pid, player, market, date, line, actual | 10485 | 319 | -0.0001 | 0.7752 | NA | NA | NA | NA |
- PBP candidates (`pbp_*`) are available only from Dec-21 onward (PBP cache 6 dates) and are underpowered; every candidate/test is in the ledger.

## 10. Multiple testing
- Global ledger rows=84; BH q<=0.05: 35; Holm<=0.05: 0; by family: {'feature_candidate': {'n': 22, 'bh_q_le_005': 1, 'holm_le_005': 0}, 'model_metric': {'n': 10, 'bh_q_le_005': 5, 'holm_le_005': 0}, 'pair_lift': {'n': 30, 'bh_q_le_005': 23, 'holm_le_005': 0}, 'placebo': {'n': 2, 'bh_q_le_005': 2, 'holm_le_005': 0}, 'roi_hist_diag': {'n': 12, 'bh_q_le_005': 1, 'holm_le_005': 0}, 'roi_primary': {'n': 8, 'bh_q_le_005': 3, 'holm_le_005': 0}}.
- Primary `U_pts_tpm`: lift BH q=0.0028, Holm p=0.0560; ROI h=1.4 diagnostic BH q=1.0000, Holm p=1.0000.

| family | panel | fold | variant | metric | n | value | p | BH q | Holm p |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| pair_lift | hist_real_vig_consensus | all | U_pts_reb | lift_vs_implied_product | 18765 | +1.2274 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | all | O_pts_reb | lift_vs_implied_product | 18765 | +1.0946 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | all | U_pts_ast | lift_vs_implied_product | 17459 | +1.1279 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | all | U_pts_tpm | lift_vs_implied_product | 16531 | +1.5733 | 0.0007 | 0.0028 | 0.0560 |
| roi_hist_diag | hist_real_vig_consensus_asks | all | U_pts_tpm | roi_h1.0_product_of_asks_diag | 16531 | +0.3106 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | all | O_pts_tpm | lift_vs_implied_product | 16531 | +1.4289 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | all | U_reb_ast | lift_vs_implied_product | 17390 | +1.1634 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | all | U_reb_tpm | lift_vs_implied_product | 16448 | +1.1628 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | all | U_ast_tpm | lift_vs_implied_product | 15509 | +1.1162 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | f3_real_kalshi_asks | designB_oos | U_pts_tpm | lift_vs_mid_product | 456 | +1.3315 | 0.0007 | 0.0028 | 0.0560 |
| pair_lift | hist_real_vig_consensus | test_2024-25 | U_pts_reb | lift_vs_implied_product_oos | 6374 | +1.1983 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2025-26 | U_pts_reb | lift_vs_implied_product_oos | 6105 | +1.2023 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2024-25 | U_pts_ast | lift_vs_implied_product_oos | 6173 | +1.1184 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2025-26 | U_pts_ast | lift_vs_implied_product_oos | 5497 | +1.1402 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2024-25 | U_pts_tpm | lift_vs_implied_product_oos | 5682 | +1.5659 | 0.0010 | 0.0028 | 0.0739 |
| roi_primary | hist_real_vig_consensus_asks | test_2024-25 | U_pts_tpm | roi_h1.0_product_of_asks_diag | 5682 | +0.3044 | 0.0010 | 0.0028 | 0.0739 |
| model_metric | hist_real_vig_consensus | test_2024-25 | U_pts_tpm | delta_brier_model_vs_ind | 5682 | +0.0212 | 0.0010 | 0.0028 | 0.0739 |
| model_metric | hist_real_vig_consensus | test_2024-25 | U_pts_tpm | delta_logloss_model_vs_ind | 5682 | +0.0510 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2025-26 | U_pts_tpm | lift_vs_implied_product_oos | 5337 | +1.5860 | 0.0010 | 0.0028 | 0.0739 |
| roi_primary | hist_real_vig_consensus_asks | test_2025-26 | U_pts_tpm | roi_h1.0_product_of_asks_diag | 5337 | +0.3234 | 0.0010 | 0.0028 | 0.0739 |
| model_metric | hist_real_vig_consensus | test_2025-26 | U_pts_tpm | delta_brier_model_vs_ind | 5337 | +0.0226 | 0.0010 | 0.0028 | 0.0739 |
| model_metric | hist_real_vig_consensus | test_2025-26 | U_pts_tpm | delta_logloss_model_vs_ind | 5337 | +0.0543 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2024-25 | U_reb_ast | lift_vs_implied_product_oos | 6138 | +1.1436 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2025-26 | U_reb_ast | lift_vs_implied_product_oos | 5458 | +1.1573 | 0.0010 | 0.0028 | 0.0739 |
| pair_lift | hist_real_vig_consensus | test_2024-25 | U_reb_tpm | lift_vs_implied_product_oos | 5627 | +1.1295 | 0.0010 | 0.0028 | 0.0739 |

## 11. Gate checks and verdict
| Gate | Observed | Pass |
|---|---|---|
| n_ge_50 | True | YES |
| dates_ge_15_main | False | NO |
| dates_ge_15_sensitivity_incl_dec27 | True | YES |
| f3_coverage_gate_15plus_full | True | YES |
| real_combo_quote_panel_available | False | NO |
| executable_combo_roi_testable | False | NO |
| roi_h14_product_diag_gt0 | False | NO |
| roi_h14_ci_date_lower_gt0 | False | NO |
| roi_h14_ci_game_lower_gt0 | False | NO |
| bh_q_le_005_lift | True | YES |
| holm_le_005_lift | False | NO |
| bh_q_le_005_roi_diag | False | NO |
| holm_le_005_roi_diag | False | NO |
| model_beats_kalshi_mid_brier_frozen | True | YES |
| model_beats_kalshi_mid_logloss_frozen | True | YES |
| model_beats_kalshi_mid_brier_fold | True | YES |
| model_beats_kalshi_mid_logloss_fold | True | YES |
| b1_coverage_ge_50 | False | NO |
| model_beats_b1_brier | False | NO |
| model_beats_b1_logloss | False | NO |
| consistent_direction_full_season_folds | True | YES |
| breaks_above_realized_tax_overall_hist_folds | False | NO |
| breaks_above_realized_tax_f3 | False | NO |
| breaks_above_same_game_tax_f3 | True | YES |
| price_matched_placebo_p_le_005 | True | YES |

- **Verdict: INCONCLUSIVE.** Executable real-combo ROI cannot be proven from available data: no synchronized real same-player under-pair combo quote panel exists and the box-verified canonical Design B F3 OOS window has 14 ET dates (<15; F3 sensitivity including Dec-27 has 15 dates but DNP unverified for Dec-27). Product-of-asks is diagnostic only. Diagnostic break-even h after fee is 1.2304469096269182 vs FBQ-966 realized overall median tax 1.3989037741249992.
- **Real logged combo scan:** {'records_total': 2861, 'records_with_legs_list': 1505, 'nba_prop_legs_scanned': 8862, 'leg_side_counts': {'yes': 5575, 'missing': 56, 'no': 3231}, 'same_player_2leg_groups_total': 629, 'same_player_2leg_groups_any_no_side': 173, 'six_pair_2leg_groups_total': 189, 'six_pair_2leg_groups_all_no_side': 121, 'six_pair_2leg_under_distinct_dates': 2, 'under_pair_quote_panel_available': False, 'note': 'data/real_kalshi_combos.jsonl read-only; logged legs mostly yes/over single-leg tickers; no synchronized same-player UNDER pair quote panel.'}
- **Named next branches:**
  1. Collect >=15 ET dates of synchronized real same-player pair combo/RFQ quotes (including UNDER-side asks) for the top preregistered pairs and directly test fee-adjusted break-even haircut against realized combo prices.
  2. Extend multi-season PBP/stint/lineup and shot-diet coverage beyond the 6 cached Dec-20..26 ET dates, then test whether the PTS+TPM lift concentrates in minutes-volatility or 3PT-shot-diet regimes and whether a market-anchored bivariate copula beats Kalshi mid on Brier/log-loss.

## 12. Files
- Report: `research/freebuff_runs/fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.md`
- Metrics: `research/freebuff_runs/fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.json`
- Script: `research/freebuff_runs/fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.py`
- Work artifacts: `research/freebuff_runs/fbq967_work/preregistration.json`, `core_results.json`, `multiple_testing_ledger.csv`, `evals/` (compact eval JSONs only; no raw prediction dumps).
- OOS predictions CSV: not retained (verdict is not EDGE or DEPLOYABLE FIX; raw prediction dumps deleted).
