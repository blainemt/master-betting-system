# FBQ-618: Asymmetric Tail-Miss & Direct Fee-Adjusted EV Calibration on High-Probability (p>=0.80) Locks

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; read-only derived inputs; zero bets/API/secrets/live wiring. seed=6182026, B=2000 gid+ET-date clustered bootstrap, runtime=31.3s.

## 1. Data, fixed split & CoS-064 guardrails
- Panel: F1 2024-25 real-vig rows=117072 (198 dates); F2 2025-26 real-vig rows=115812 (196 dates); F3 Dec-2026 real Kalshi rows=53206 (18 ET dates, 906 games, sports={'NCAAB': 25843, 'NBA': 23122, 'NHL': 4241}).
- Historical real-vig price sources: {'consensus_main': 97128, 'book_contract': 68424, 'book_game_contract': 67332}; translated_main_fair rows available=0, used=0; Nov 28-29 excluded rows: hist=0, F3=0; hist |ask-fair|>0.08 guard excluded=0.
- F3 quote_time_log + results.jsonl Dec-2026 coverage (ET slate_date, TIMESTAMPTZ->America/New_York): legs=57456, target-series legs=57456, games=933, ET dates=20 (2026-12-03 00:00:00..2026-12-25 00:00:00); gate(15+ dates & 23k+ legs)=True; Nov28-29 excluded legs=0; single-date real_kalshi_combos not used.
- F3 snapshot join: matched=53206/53206 (100.00%), dropped unmatched=0, ET date mismatches=0, spread<=0.05 fraction=1.0000, mean(fair-mid)=0.0000; results binary=30437, scalar/DNP excluded=365.
- Definitions: `p_model = slq037 p_cal` (cross-sport FBQ-399 Venn-Abers point model probability); `p_market = fair` (B1_market_close real-vig for F1/F2; devigged Kalshi fair for F3; F3 also scored vs raw Kalshi mid); `VA_LOW = p_low`. Fit calibrators on all training rows; evaluate OOS on the fixed high-probability lock universe raw p_model>=0.80. No maker-priced claim; maker sim not invoked.
- Baseline identity note on F3: slq037 `fair` equals raw Kalshi mid (bid/ask midpoint; max|fair-mid|<1e-12=True, mean|fair-mid|=3.06e-19), so B1_MARKET_CLOSE and KALSHI_MID coincide on F3; both label series are still scored and both are required by the strict dual-baseline gate. F2 has only B1_MARKET_CLOSE (no Kalshi mid).

## 2. Calibrator comparison: OOS Brier / LogLoss / ECE / ROI (pooled)
### F2 OOS (fit on F1) — POOLED ALL80 lock universe (n=1338, games=1338, dates=134)
| arm | n | mean_p | hit | gap | Brier | LL | ECE_eq5 | ROI_post_80+ |
|---|---|---|---|---|---|---|---|---|
| RAW | 1338 | 0.9371 | 0.9297 | 0.0073 | 0.06432 | 0.24494 | 0.0133 | -2.17% |
| VA_LOW | 1338 | 0.9281 | 0.9297 | -0.0016 | 0.06418 | 0.24263 | 0.0141 | -2.17% |
| PLATT | 1338 | 0.9438 | 0.9297 | 0.0141 | 0.06443 | 0.24704 | 0.0158 | -2.69% |
| TEMP | 1338 | 0.9450 | 0.9297 | 0.0152 | 0.06445 | 0.24745 | 0.0161 | -2.49% |
| BETA | 1338 | 0.9364 | 0.9297 | 0.0067 | 0.06427 | 0.24442 | 0.0122 | -2.17% |
| MKTSHRINK | 1338 | 0.9331 | 0.9297 | 0.0033 | 0.06390 | 0.24144 | 0.0109 | -2.53% |
| ASYMTM | 1338 | 0.8440 | 0.9297 | -0.0858 | 0.07248 | 0.27745 | 0.0858 | -2.09% |
| DIRECTEV | 1338 | 0.0235 | 0.9297 | -0.9063 | 0.88649 | 3.49150 | 0.9063 | NA |
| B1_MARKET_CLOSE | 1338 | 0.9062 | 0.9297 | -0.0235 | 0.06432 | 0.24506 | 0.0235 | NA |
**BAND80_90** (rows by raw p_model band, n=236)
| arm | n | mean_p | hit | gap | Brier | LL | ECE_eq5 |
|---|---|---|---|---|---|---|---|
| RAW | 236 | 0.8541 | 0.8686 | -0.0145 | 0.11617 | 0.39741 | 0.0484 |
| VA_LOW | 236 | 0.8356 | 0.8686 | -0.0330 | 0.11608 | 0.39629 | 0.0411 |
| PLATT | 236 | 0.8649 | 0.8686 | -0.0037 | 0.11594 | 0.39716 | 0.0459 |
| TEMP | 236 | 0.8671 | 0.8686 | -0.0016 | 0.11591 | 0.39717 | 0.0452 |
| BETA | 236 | 0.8555 | 0.8686 | -0.0132 | 0.11606 | 0.39701 | 0.0474 |
| MKTSHRINK | 236 | 0.8685 | 0.8686 | -0.0001 | 0.11491 | 0.39261 | 0.0549 |
| ASYMTM | 236 | 0.7365 | 0.8686 | -0.1322 | 0.13329 | 0.44490 | 0.1322 |
| DIRECTEV | 236 | 0.0205 | 0.8686 | -0.8481 | 0.83341 | 3.37863 | 0.8481 |
| B1_MARKET_CLOSE | 236 | 0.8461 | 0.8686 | -0.0225 | 0.11502 | 0.39255 | 0.0549 |
**BAND90_99** (rows by raw p_model band, n=944)
| arm | n | mean_p | hit | gap | Brier | LL | ECE_eq5 |
|---|---|---|---|---|---|---|---|
| RAW | 944 | 0.9485 | 0.9343 | 0.0141 | 0.06107 | 0.24152 | 0.0141 |
| VA_LOW | 944 | 0.9415 | 0.9343 | 0.0072 | 0.06088 | 0.23811 | 0.0102 |
| PLATT | 944 | 0.9550 | 0.9343 | 0.0207 | 0.06128 | 0.24455 | 0.0207 |
| TEMP | 944 | 0.9561 | 0.9343 | 0.0217 | 0.06132 | 0.24513 | 0.0217 |
| BETA | 944 | 0.9473 | 0.9343 | 0.0130 | 0.06103 | 0.24086 | 0.0130 |
| MKTSHRINK | 944 | 0.9402 | 0.9343 | 0.0058 | 0.06079 | 0.23753 | 0.0070 |
| ASYMTM | 944 | 0.8532 | 0.9343 | -0.0811 | 0.06803 | 0.27034 | 0.0811 |
| DIRECTEV | 944 | 0.0234 | 0.9343 | -0.9109 | 0.89109 | 3.51098 | 0.9109 |
| B1_MARKET_CLOSE | 944 | 0.9106 | 0.9343 | -0.0237 | 0.06127 | 0.24067 | 0.0237 |

### F3 OOS (fit on F1+F2) — POOLED ALL80 lock universe (n=19847, games=895, dates=18)
| arm | n | mean_p | hit | gap | Brier | LL | ECE_eq5 | ROI_post_80+ |
|---|---|---|---|---|---|---|---|---|
| RAW | 19847 | 0.9183 | 0.8842 | 0.0341 | 0.10053 | 0.35316 | 0.0341 | -2.07% |
| VA_LOW | 19847 | 0.9136 | 0.8842 | 0.0294 | 0.10025 | 0.34962 | 0.0294 | -2.07% |
| PLATT | 19847 | 0.9210 | 0.8842 | 0.0368 | 0.10073 | 0.35498 | 0.0368 | -2.07% |
| TEMP | 19847 | 0.9225 | 0.8842 | 0.0383 | 0.10084 | 0.35590 | 0.0383 | -2.07% |
| BETA | 19847 | 0.9150 | 0.8842 | 0.0308 | 0.10030 | 0.35086 | 0.0308 | -2.07% |
| MKTSHRINK | 19847 | 0.9105 | 0.8842 | 0.0263 | 0.09982 | 0.34643 | 0.0263 | -2.10% |
| ASYMTM | 19847 | 0.8120 | 0.8842 | -0.0722 | 0.10488 | 0.36249 | 0.0722 | -2.02% |
| DIRECTEV | 19847 | 0.0237 | 0.8842 | -0.8605 | 0.84254 | 3.31118 | 0.8605 | NA |
| B1_MARKET_CLOSE | 19847 | 0.8813 | 0.8842 | -0.0029 | 0.09902 | 0.34069 | 0.0031 | NA |
| KALSHI_MID | 19847 | 0.8813 | 0.8842 | -0.0029 | 0.09902 | 0.34069 | 0.0031 | NA |
**BAND80_90** (rows by raw p_model band, n=5771)
| arm | n | mean_p | hit | gap | Brier | LL | ECE_eq5 |
|---|---|---|---|---|---|---|---|
| RAW | 5771 | 0.8357 | 0.8116 | 0.0241 | 0.15309 | 0.48500 | 0.0241 |
| VA_LOW | 5771 | 0.8317 | 0.8116 | 0.0200 | 0.15292 | 0.48423 | 0.0200 |
| PLATT | 5771 | 0.8394 | 0.8116 | 0.0277 | 0.15328 | 0.48576 | 0.0277 |
| TEMP | 5771 | 0.8417 | 0.8116 | 0.0301 | 0.15342 | 0.48629 | 0.0301 |
| BETA | 5771 | 0.8326 | 0.8116 | 0.0210 | 0.15295 | 0.48440 | 0.0210 |
| MKTSHRINK | 5771 | 0.8333 | 0.8116 | 0.0217 | 0.15288 | 0.48403 | 0.0217 |
| ASYMTM | 5771 | 0.7128 | 0.8116 | -0.0988 | 0.16226 | 0.50845 | 0.0988 |
| DIRECTEV | 5771 | 0.0205 | 0.8116 | -0.7911 | 0.77874 | 3.15805 | 0.7911 |
| B1_MARKET_CLOSE | 5771 | 0.8047 | 0.8116 | -0.0069 | 0.15247 | 0.48247 | 0.0109 |
| KALSHI_MID | 5771 | 0.8047 | 0.8116 | -0.0069 | 0.15247 | 0.48247 | 0.0109 |
**BAND90_99** (rows by raw p_model band, n=12910)
| arm | n | mean_p | hit | gap | Brier | LL | ECE_eq5 |
|---|---|---|---|---|---|---|---|
| RAW | 12910 | 0.9485 | 0.9084 | 0.0401 | 0.08390 | 0.31446 | 0.0401 |
| VA_LOW | 12910 | 0.9438 | 0.9084 | 0.0354 | 0.08356 | 0.31025 | 0.0354 |
| PLATT | 12910 | 0.9510 | 0.9084 | 0.0426 | 0.08411 | 0.31676 | 0.0426 |
| TEMP | 12910 | 0.9521 | 0.9084 | 0.0437 | 0.08422 | 0.31788 | 0.0437 |
| BETA | 12910 | 0.9449 | 0.9084 | 0.0365 | 0.08361 | 0.31147 | 0.0365 |
| MKTSHRINK | 12910 | 0.9379 | 0.9084 | 0.0294 | 0.08291 | 0.30522 | 0.0294 |
| ASYMTM | 12910 | 0.8445 | 0.9084 | -0.0640 | 0.08641 | 0.31839 | 0.0640 |
| DIRECTEV | 12910 | 0.0245 | 0.9084 | -0.8840 | 0.86446 | 3.37269 | 0.8840 |
| B1_MARKET_CLOSE | 12910 | 0.9069 | 0.9084 | -0.0015 | 0.08188 | 0.29774 | 0.0038 |
| KALSHI_MID | 12910 | 0.9069 | 0.9084 | -0.0015 | 0.08188 | 0.29774 | 0.0043 |

## 3. Per-sport OOS calibration cells (raw p_model>=0.80)
| fold | sport | n_lock | dates | Brier_MKTSHRINK | Brier_RAW | Brier_market | LL_MKTSHRINK |
|---|---|---|---|---|---|---|---|
| F2 | NCAAB | 1334 | 132 | 0.06337 | 0.06381 | 0.06386 | 0.23959 |
| F2 | NBA | - | 0 | insufficient | - | - | - |
| F2 | NHL | - | 0 | insufficient | - | - | - |
| F2 | NFL | - | 4 | insufficient | - | - | - |
| F3 | NCAAB | 9700 | 18 | 0.08839 | 0.08914 | 0.08789 | 0.31217 |
| F3 | NBA | 8579 | 15 | 0.11175 | 0.11221 | 0.11039 | 0.38120 |
| F3 | NHL | 1568 | 14 | 0.10640 | 0.10714 | 0.10566 | 0.37141 |
| F3 | NFL | - | 0 | insufficient | - | - | - |

Notes: F2 per-sport NBA/NHL/NFL lock cells have <30 rows (raw p_cal is capped/compressed in 2024-25/2025-26 for non-NCAAB sports; real-vig high-probability locks are overwhelmingly NCAAB), so F2 per-sport fits are marked insufficient; F3 has all three sports (NBA/NCAAB/NHL) and no NFL Kalshi prop rows.

## 4. Multiplicity, score tests & verdict evidence
- Formal tests=1184 (score=984, roi=120, creative=80); BH q<=0.05=120, Holm q<=0.05=0, passing=120 (score=88, roi=0, creative=32).
- F2 OOS beats B1_market_close (both Brier+LL, clustered CI<0, BH q<=0.05) candidates: []
- F3 OOS beats Kalshi mid (both Brier+LL) candidates: []
- F3 OOS beats both Kalshi mid & B1 candidates: []
- Matched F2+F3 dual-baseline deployable keys: []
- F3 real-ask taker ROI passing arms: []

Best score cells (ALL80, delta = arm loss - baseline loss; negative = better):
### F2 vs B1_market_close (brier)
| group | arm | n | dBrier | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|
| NCAAB | MKTSHRINK | 1334 | -0.00050 | [-0.00140, 0.00038] | [-0.00139, 0.00045] | 0.9516 |
| POOLED | MKTSHRINK | 1338 | -0.00042 | [-0.00120, 0.00038] | [-0.00126, 0.00043] | 1.0000 |
| POOLED | BETA | 1338 | -0.00005 | [-0.00094, 0.00089] | [-0.00098, 0.00094] | 1.0000 |
| NCAAB | BETA | 1334 | 0.00010 | [-0.00109, 0.00136] | [-0.00119, 0.00138] | 1.0000 |
| POOLED | PLATT | 1338 | 0.00011 | [-0.00102, 0.00132] | [-0.00109, 0.00132] | 1.0000 |
| POOLED | TEMP | 1338 | 0.00013 | [-0.00101, 0.00132] | [-0.00109, 0.00131] | 1.0000 |
### F3 vs Kalshi mid (brier)
| group | arm | n | dBrier | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|
| NCAAB | MKTSHRINK | 9700 | 0.00050 | [0.00005, 0.00097] | [0.00011, 0.00087] | 1.0000 |
| NHL | MKTSHRINK | 1568 | 0.00074 | [-0.00053, 0.00210] | [-0.00044, 0.00217] | 1.0000 |
| NHL | ASYMTM | 1568 | 0.00078 | [-0.00034, 0.00201] | [-0.00022, 0.00206] | 1.0000 |
| POOLED | MKTSHRINK | 19847 | 0.00080 | [0.00041, 0.00117] | [0.00048, 0.00107] | 1.0000 |
| NBA | ASYMTM | 8579 | 0.00080 | [0.00035, 0.00126] | [0.00038, 0.00141] | 1.0000 |
| NHL | BETA | 1568 | 0.00083 | [-0.00053, 0.00224] | [-0.00046, 0.00238] | 1.0000 |
### F3 vs B1_market_close (brier)
| group | arm | n | dBrier | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|
| NCAAB | MKTSHRINK | 9700 | 0.00050 | [0.00004, 0.00100] | [0.00010, 0.00088] | 1.0000 |
| NHL | MKTSHRINK | 1568 | 0.00074 | [-0.00057, 0.00200] | [-0.00054, 0.00213] | 1.0000 |
| NHL | ASYMTM | 1568 | 0.00078 | [-0.00034, 0.00204] | [-0.00025, 0.00207] | 1.0000 |
| POOLED | MKTSHRINK | 19847 | 0.00080 | [0.00043, 0.00118] | [0.00049, 0.00108] | 1.0000 |
| NBA | ASYMTM | 8579 | 0.00080 | [0.00035, 0.00127] | [0.00037, 0.00139] | 1.0000 |
| NHL | BETA | 1568 | 0.00083 | [-0.00047, 0.00226] | [-0.00046, 0.00234] | 1.0000 |

### F3 post-fee taker ROI (real Kalshi ask, exact ceil fee, gid+ET-date clustered)
| group | arm | selection | n | ROI_post_fee | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---|---|---|---|
| NHL | PLATT | LOCK80_ALL_ASKLE99 | 1385 | -0.47% | [-2.87%, 1.87%] | [-2.93%, 1.82%] | 1.0000 | False |
| NHL | TEMP | LOCK80_ALL_ASKLE99 | 1385 | -0.47% | [-2.95%, 1.89%] | [-2.88%, 1.83%] | 1.0000 | False |
| NHL | BETA | LOCK80_ALL_ASKLE99 | 1385 | -0.47% | [-3.02%, 1.95%] | [-2.89%, 1.74%] | 1.0000 | False |
| NHL | MKTSHRINK | LOCK80_ALL_ASKLE99 | 1385 | -0.47% | [-2.96%, 2.01%] | [-2.81%, 1.93%] | 1.0000 | False |
| NHL | ASYMTM | LOCK80_ALL_ASKLE99 | 1385 | -0.47% | [-2.95%, 1.80%] | [-2.90%, 1.95%] | 1.0000 | False |
| NHL | PLATT | LOCK80_80_99 | 1384 | -0.47% | [-2.93%, 1.80%] | [-3.01%, 1.83%] | 1.0000 | False |
| NHL | TEMP | LOCK80_80_99 | 1384 | -0.47% | [-2.92%, 1.80%] | [-2.85%, 1.71%] | 1.0000 | False |
| NHL | BETA | LOCK80_80_99 | 1384 | -0.47% | [-2.95%, 1.90%] | [-2.89%, 1.78%] | 1.0000 | False |

## 5. Interaction of shrinkage w_m with liquidity / stat type / edge gap
**F2 POOLED liquidity** (liq source: ask_minus_fair)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 429 | 0.9138 | 0.9284 | 0.8926 | 0.25 | -0.00020 | -0.00061 | [-0.0029745144780322095, 0.36568296347870716, 0.729179401285298] | -0.00026 | [-0.00191, 0.00145] |
| low | 448 | 0.9754 | 0.9790 | 0.9488 | 0.75 | -0.00058 | -0.00788 | [-0.0029745144780322095, 0.36568296347870716, 0.729179401285298] | -0.00067 | [-0.00134, 0.00009] |
| mid | 461 | 0.9002 | 0.9045 | 0.8776 | 0.25 | -0.00019 | -0.00151 | [-0.0029745144780322095, 0.36568296347870716, 0.729179401285298] | -0.00033 | [-0.00184, 0.00118] |
**F2 POOLED stat_type** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| low_count_discrete | 1334 | 0.9303 | 0.9371 | 0.9063 | 0.5 | -0.00033 | -0.00337 | [-0.0029745144780322095, 0.36568296347870716, 0.729179401285298] | -0.00045 | [-0.00117, 0.00031] |
**F2 POOLED edge_gap** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 425 | 0.9200 | 0.9444 | 0.8981 | 0.25 | -0.00035 | -0.00149 | [-0.0029745144780322095, 0.36568296347870716, 0.729179401285298] | -0.00032 | [-0.00204, 0.00149] |
| low | 475 | 0.9179 | 0.9068 | 0.8936 | 0.25 | -0.00004 | -0.00180 | [-0.0029745144780322095, 0.36568296347870716, 0.729179401285298] | -0.00038 | [-0.00141, 0.00080] |
| mid | 438 | 0.9521 | 0.9628 | 0.9278 | 0.5 | -0.00058 | -0.00600 | [-0.0029745144780322095, 0.36568296347870716, 0.729179401285298] | -0.00056 | [-0.00167, 0.00063] |
**F2 NCAAB liquidity** (liq source: ask_minus_fair)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 425 | 0.9153 | 0.9285 | 0.8927 | 0.25 | -0.00025 | -0.00097 | [-0.0025167558618925394, 0.15195582145188444, 1.0050851936890752] | -0.00046 | [-0.00221, 0.00136] |
| low | 448 | 0.9754 | 0.9790 | 0.9488 | 0.75 | -0.00058 | -0.00788 | [-0.0025167558618925394, 0.15195582145188444, 1.0050851936890752] | -0.00070 | [-0.00138, 0.00011] |
| mid | 461 | 0.9002 | 0.9045 | 0.8776 | 0.25 | -0.00019 | -0.00151 | [-0.0025167558618925394, 0.15195582145188444, 1.0050851936890752] | -0.00033 | [-0.00206, 0.00152] |
**F2 NCAAB stat_type** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| low_count_discrete | 1334 | 0.9303 | 0.9371 | 0.9063 | 0.5 | -0.00033 | -0.00337 | [-0.0025167558618925394, 0.15195582145188444, 1.0050851936890752] | -0.00050 | [-0.00136, 0.00039] |
**F2 NCAAB edge_gap** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 423 | 0.9220 | 0.9446 | 0.8983 | 0.5 | -0.00045 | -0.00126 | [-0.0025167558618925394, 0.15195582145188444, 1.0050851936890752] | -0.00052 | [-0.00216, 0.00127] |
| low | 474 | 0.9177 | 0.9068 | 0.8936 | 0.25 | -0.00004 | -0.00179 | [-0.0025167558618925394, 0.15195582145188444, 1.0050851936890752] | -0.00045 | [-0.00197, 0.00115] |
| mid | 437 | 0.9519 | 0.9629 | 0.9279 | 0.5 | -0.00057 | -0.00597 | [-0.0025167558618925394, 0.15195582145188444, 1.0050851936890752] | -0.00052 | [-0.00167, 0.00071] |
**F3 POOLED liquidity** (liq source: exact_spread)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| 1c | 591 | 0.8629 | 0.9021 | 0.8692 | 0.0 | 0.00000 | 0.00000 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00097 | [-0.00048, 0.00243] |
| 2c | 7806 | 0.8718 | 0.9099 | 0.8712 | 0.0 | 0.00000 | 0.00000 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00102 | [0.00048, 0.00153] |
| 3-5c | 11450 | 0.8938 | 0.9248 | 0.8888 | 0.0 | 0.00000 | 0.00000 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00064 | [0.00019, 0.00111] |
**F3 POOLED stat_type** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| continuous | 11639 | 0.8911 | 0.9240 | 0.8897 | 0.0 | 0.00000 | 0.00000 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00079 | [0.00032, 0.00132] |
| low_count_discrete | 8208 | 0.8744 | 0.9102 | 0.8694 | 0.0 | 0.00000 | 0.00000 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00082 | [0.00025, 0.00140] |
**F3 POOLED edge_gap** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 6576 | 0.8659 | 0.9194 | 0.8617 | 0.0 | 0.00000 | -0.00000 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00140 | [0.00063, 0.00215] |
| low | 6681 | 0.9041 | 0.9184 | 0.9007 | 0.25 | -0.00001 | 0.00002 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00025 | [-0.00011, 0.00059] |
| mid | 6590 | 0.8824 | 0.9171 | 0.8812 | 0.0 | 0.00000 | 0.00000 | [-0.0033408447517894956, 0.4340784577876538, 0.6401045367767048] | 0.00076 | [0.00025, 0.00126] |
**F3 NCAAB liquidity** (liq source: exact_spread)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| 1c | 258 | 0.8566 | 0.9026 | 0.8731 | 0.0 | -0.00000 | 0.00000 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00125 | [-0.00099, 0.00342] |
| 2c | 3424 | 0.8881 | 0.9190 | 0.8856 | 0.0 | 0.00000 | 0.00000 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00045 | [-0.00018, 0.00114] |
| 3-5c | 6018 | 0.9063 | 0.9365 | 0.9041 | 0.0 | 0.00000 | 0.00000 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00050 | [-0.00009, 0.00106] |
**F3 NCAAB stat_type** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| continuous | 9461 | 0.8982 | 0.9294 | 0.8964 | 0.0 | 0.00000 | 0.00000 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00050 | [0.00002, 0.00101] |
| low_count_discrete | 239 | 0.9121 | 0.9286 | 0.9118 | 0.25 | -0.00007 | -0.00054 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00051 | [-0.00112, 0.00226] |
**F3 NCAAB edge_gap** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 3171 | 0.8817 | 0.9291 | 0.8760 | 0.0 | 0.00000 | 0.00000 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00052 | [-0.00037, 0.00136] |
| low | 3413 | 0.9279 | 0.9366 | 0.9220 | 0.25 | -0.00004 | -0.00020 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00012 | [-0.00026, 0.00053] |
| mid | 3116 | 0.8835 | 0.9219 | 0.8903 | 0.0 | 0.00000 | 0.00000 | [-0.0021503127961628953, 0.15414339471927183, 0.9583928264950095] | 0.00089 | [0.00023, 0.00157] |
**F3 NBA liquidity** (liq source: exact_spread)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| 1c | 268 | 0.8657 | 0.9012 | 0.8665 | 0.0 | -0.00000 | 0.00000 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00124 | [-0.00133, 0.00386] |
| 2c | 3716 | 0.8560 | 0.9016 | 0.8595 | 0.0 | 0.00000 | 0.00000 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00194 | [0.00102, 0.00295] |
| 3-5c | 4595 | 0.8797 | 0.9118 | 0.8727 | 0.25 | -0.00001 | 0.00006 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00089 | [0.00013, 0.00170] |
**F3 NBA stat_type** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| continuous | 2178 | 0.8604 | 0.9004 | 0.8605 | 0.0 | 0.00000 | 0.00000 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00150 | [0.00046, 0.00254] |
| low_count_discrete | 6401 | 0.8719 | 0.9093 | 0.8689 | 0.0 | 0.00000 | 0.00000 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00131 | [0.00064, 0.00204] |
**F3 NBA edge_gap** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 2772 | 0.8618 | 0.9206 | 0.8595 | 0.0 | 0.00000 | 0.00000 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00253 | [0.00129, 0.00389] |
| low | 2927 | 0.8681 | 0.8883 | 0.8668 | 0.0 | 0.00000 | -0.00000 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00055 | [-0.00024, 0.00142] |
| mid | 2880 | 0.8767 | 0.9130 | 0.8737 | 0.0 | 0.00000 | 0.00000 | [-0.003700376109155484, 0.5788218145520051, 0.49644321124368895] | 0.00105 | [0.00022, 0.00190] |
**F3 NHL liquidity** (liq source: exact_spread)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| 1c | 65 | 0.8769 | 0.9043 | 0.8648 | 0.0 | 0.00000 | 0.00000 | [-0.0033387756668939138, 0.8341354483702975, 0.07412291300018164] | 0.00105 | [-0.00206, 0.00472] |
| 2c | 666 | 0.8754 | 0.9099 | 0.8627 | 0.0 | 0.00000 | 0.00000 | [-0.0033387756668939138, 0.8341354483702975, 0.07412291300018164] | 0.00110 | [-0.00069, 0.00306] |
| 3-5c | 837 | 0.8817 | 0.9127 | 0.8673 | 0.25 | -0.00011 | -0.00028 | [-0.0033387756668939138, 0.8341354483702975, 0.07412291300018164] | 0.00042 | [-0.00102, 0.00199] |
**F3 NHL stat_type** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| low_count_discrete | 1568 | 0.8788 | 0.9112 | 0.8653 | 0.25 | -0.00000 | 0.00080 | [-0.0033387756668939138, 0.8341354483702975, 0.07412291300018164] | 0.00074 | [-0.00057, 0.00201] |
**F3 NHL edge_gap** (liq source: -)
| bin | n | hit | p_model | p_market | best_w_m | dBrier | dLL | fitted_theta | fit_dBrier | fit_CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| high | 497 | 0.8652 | 0.9207 | 0.8556 | 0.0 | 0.00000 | -0.00000 | [-0.0033387756668939138, 0.8341354483702975, 0.07412291300018164] | 0.00111 | [-0.00191, 0.00453] |
| low | 568 | 0.9049 | 0.8923 | 0.8624 | 1.0 | -0.00164 | -0.00577 | [-0.0033387756668939138, 0.8341354483702975, 0.07412291300018164] | -0.00049 | [-0.00101, 0.00002] |
| mid | 503 | 0.8628 | 0.9231 | 0.8781 | 0.0 | 0.00000 | -0.00000 | [-0.0033387756668939138, 0.8341354483702975, 0.07412291300018164] | 0.00176 | [-0.00015, 0.00385] |

## 6. Creative calibration-uncertainty features (WF-tested)
Definitions: `va_halfwidth`: p_cal - p_low (Venn-Abers calibration-uncertainty width; all folds); `va_rel_width`: (p_cal - p_low) / max(p_cal, 1e-3); `edge_gap_abs`: |p_model - p_market| (model vs market disagreement magnitude); `edge_gap_logit_abs`: |logit(p_model) - logit(p_market)|; `tail_disagree_veto`: 1 if p_market>=0.80 and p_model < p_market - 0.02 (extreme-tail model/punt veto); `disp_to_line`: prior dispersion-to-line ratio sd/line reconstructed from z_line and var_mean (PBP-derived); `sport_overconf_offset`: causal sport mean(p_model - hit) on p_model>=0.80 in training folds only; `sport_cal_slope`: causal sport OLS slope of hit on logit(p_model) in training folds only
| feature | tests | pass | best_fold | best_group | metric | best_delta | CI_gid | q_BH |
|---|---|---|---|---|---|---|---|---|
| va_halfwidth | 12 | 6 | F3 | NBA | logloss | -0.00176 | [-0.00230, -0.00125] | 0.0064 |
| va_rel_width | 12 | 6 | F3 | NBA | logloss | -0.00156 | [-0.00200, -0.00112] | 0.0064 |
| edge_gap_abs | 12 | 4 | F3 | NBA | logloss | -0.00062 | [-0.00079, -0.00045] | 0.0064 |
| edge_gap_logit_abs | 12 | 6 | F3 | POOLED | logloss | -0.00212 | [-0.00261, -0.00168] | 0.0064 |
| tail_disagree_veto | 12 | 6 | F3 | POOLED | logloss | -0.00005 | [-0.00007, -0.00004] | 0.0064 |
| disp_to_line | 12 | 4 | F3 | NHL | logloss | -0.00005 | [-0.00012, 0.00001] | 0.4377 |
| sport_overconf_offset | 4 | 0 | F2 | POOLED | logloss | -0.00000 | [-0.00003, 0.00003] | 1.0000 |
| sport_cal_slope | 4 | 0 | F2 | POOLED | logloss | -0.00000 | [-0.00003, 0.00002] | 1.0000 |

## 7. Tail-fit sensitivity & NCAAB raw-model supplement
- Tail-fit sensitivity (fit calibrators only on train p_model>=0.80) is in JSON `tail_fit_sensitivity`; MKTSHRINK remains best among calibrators but does not beat F3 Kalshi mid/fair (pooled Brier 0.0996 vs 0.0990).
- NCAAB legs NOV raw model p>=0.90: n=6760, games=1146, dates=27, mean_p=0.9414, hit=0.9189, gap=0.0225 CI_gid=[0.0125, 0.0335], Brier_p=0.07481 vs ask=0.07128, fee return=-3.127c/share (GH-024 parent: -2.14pp / -2.333c).
NCAAB legs FWD p>=0.80 OOS (fit NOV raw p; ask-proxy market; selectable arms apply arm-specific q>=0.80, EXIST arms scored on all p>=0.80):
| arm | n | mean_p | hit | Brier | LL | ROI_post_fee |
|---|---|---|---|---|---|---|
| PLATT | 6689 | 0.8946 | 0.8898 | 0.10047 | 0.34973 | -2.60% |
| TEMP | 6690 | 0.8965 | 0.8898 | 0.10050 | 0.35018 | -2.60% |
| BETA | 6949 | 0.8885 | 0.8875 | 0.10035 | 0.34830 | -2.46% |
| MKTSHRINK | 5884 | 0.9068 | 0.9193 | 0.09401 | 0.32239 | -2.19% |
| ASYMTM | 0 | 0.6034 | 0.8842 | 0.17488 | 0.53893 | NA |
| DIRECTEV | 0 | 0.0237 | 0.8842 | 0.84293 | 3.31352 | NA |
| RAW | 7208 | 0.9026 | 0.8844 | 0.10073 | 0.35297 | -2.37% |
| EXIST_CAL_PLATT | 7210 | 0.8876 | 0.8842 | 0.10068 | 0.35099 | NA |
| EXIST_CAL_BETA | 7210 | 0.8870 | 0.8842 | 0.10061 | 0.35089 | NA |
| EXIST_CAL_ISO | 7210 | 0.8893 | 0.8842 | 0.10061 | 0.35089 | NA |
| EXIST_CAL_ANCHOR | 7210 | 0.8755 | 0.8842 | 0.09443 | 0.32361 | NA |
- Supplementary note: Supplementary NCAAB raw-model diagnostic (NOV->FWD, 2026-27); not part of primary F1/F2/F3 verdict; p_market uses vig-inclusive ask a.

## 8. Frozen evaluator + blind recompute
- frozen_evaluator variant=F3_LOCK80_MKTSHRINK_POOLED rows=19278 metrics={"n": 19278, "brier": 0.09757894172975325, "brier_model": 0.09757894172975325, "brier_market": 0.09684657640834111, "brier_skill_vs_market": -0.007562118854095745, "log_loss": 0.3408291906929545, "log_loss_market": 0.33572916333449054, "ece_10bin": 0.026389088801497304, "roi_pre_fee": -0.008505423774981032, "roi_post_fee": -0.02101768913313472, "roi_one_contract_post_fee": -0.021332872667449952, "hit_rate": 0.8874883286647992, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute result=PROMOTE_OK
- Per-row OOS lock predictions artifact: research/freebuff_runs/fbq618_asymmetric_tail_calibration_preds.parquet rows=21185 (OOS F2+F3 raw lock universe p_model>=0.80; pooled OOS calibrated probs); all temporary/variant prediction dumps deleted.

## 9. Why missed / limitations
- Why missed: No matched arm passed the strict dual-baseline score gate (F2 OOS beats B1_market_close AND F3 OOS beats Kalshi mid+B1 on both Brier and log-loss with gid+ET-date clustered 95% CI<0 and BH q<=0.05), and/or no F3 real-ask taker lock arm had positive post-fee ROI with both-cluster 95% CI>0 at BH q<=0.05. On F3 the raw Venn-Abers model is overconfident in the high-probability tail while Kalshi mid/fair is already well calibrated; asymmetric tail-miss over-shrinks, direct EV collapses probabilities, and market-anchored shrinkage stays between model and market (still above market Brier/LL).
- Model/market: `p_cal` in F1/F2 real-vig is near 0.5 for NBA/NHL/NFL with high-probability locks mostly NCAAB; F3 has NBA/NCAAB/NHL but F3 Kalshi mid is already well calibrated (pooled lock Brier ~0.0991 vs p_cal 0.1005). Market-anchored shrinkage cannot strictly beat the market it anchors to; asymmetric tail-miss over-shrinks (mean p ~0.81 vs hit ~0.884) and direct EV objective collapses to q->0 because post-fee EV at ask is negative on average.
- No SQLite opened; no master.db/pm.db/snapshots.db/WAL/SHM access; no live wiring/API/secrets/bets; no maker-priced claim; no git push.

## 10. Artifacts
- `fbq618_asymmetric_tail_calibration.py`, `fbq618_asymmetric_tail_calibration.json`, `fbq618_asymmetric_tail_calibration.md`, `fbq618_asymmetric_tail_calibration_preds.parquet`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
