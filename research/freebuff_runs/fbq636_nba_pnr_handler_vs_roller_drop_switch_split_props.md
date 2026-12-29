# FBQ-636: NBA Scheme Geometry (t2735u-b): Opponent Drop vs Switch Coverage -> PnR Ball-Handler Pull-Up 3PM vs Roll-Man PTS/REB Split
Generated: 2026-12-26T04:21:23.097836+00:00 | Seed: 6362026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Drop defenses concede pull-up 3s/floaters to PnR ball-handlers while suppressing roll/lob bigs; switch defenses suppress pull-up 3s while creating big-man mismatch/glass edges. Test causal opponent pull-up-3-allowed and paint-roller-allowed proxies on handler 3PM vs roll-man PTS/REB props against B1_market_close and Kalshi mid.
- Counter-hypothesis: scheme effects are already in the real-vig close / Kalshi mid and do not survive clustered uncertainty, exact fees, and multiplicity control; NO EDGE.

## Data & Fixed Split
- Historical F1/F2 real-vig `consensus_main` ONLY: total legs=949,971; banned translated_main_fair rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; featured YES rows=54,210; by_season={'2023-24': 17582, '2024-25': 18754, '2025-26': 17874}; by_market={'pts': 18826, 'reb': 18612, 'tpm': 16772}; base join match=1.0000; hit/actual agreement=1.0000; gid overlap 2023-24 vs 2024-25=0.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=517, quote rows=3,005,612; settled ET Dec dates=20; valid settled ticker-sides Dec=57,458; NBA prop tickers=10,914 across 17 ET dates; entry ticker-sides=21,613; box matched=21,613; DNP excluded=0; unmatched=0; featured rows=21,612 over 17 ET dates and 105 games; main-line YES=3,881 {'KXNBA3PT': 1174, 'KXNBAPTS': 1373, 'KXNBAREB': 1334}.
- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ featured dates): True; Nov 28-29 excluded; ET slate-date joins; exact ceil taker fees; H29 RFQ 1.0854 applied to combo diagnostic only.
- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 zero-refit model trained on 2023-24..2025-26 (PBP arm trained on 2025-26 PBP-covered rows). Zero gid overlap; strict chronology.
- Pre-registered F1-train thresholds (q=0.6, n=17,582): quantile=0.6000, handler_drop3=2.4800, opp_drop_3pa=0.4000, roller_paint=0.1325, opp_paint_rim=0.3691, roller_glass=1.5064.

## Feature Engineering (Strictly Prior-Causal)
- Box rolling prior-10 player profile (pts/reb/tpm/tpa/min/usg) and team opponent-defense rates (3PA/2PA share allowed, 3P%, FTA, AST/FGM, block, opponent OREB allowed).
- PBP shot-zone aggregate proxies (ESPN phase5 cache 2023-24..2025-26; raw ESPN summaries 2026-27): opponent 3PA share allowed (drop concession) and opponent rim share/FG allowed (paint-roller/switch paint proxy), prior-10 rolling.
- PBP text play-type parse (2025-26 slim + 2026-27 raw summaries): opponent pull-up-3 allowed/share and opponent roll-man/rim allowed proxies; player pull-up-3 and roll/rim shot shares; prior-10 rolling.
- Creative t2735u candidates WF-tested: handler_drop3_index/rate, handler_switch3_index, roller_paint_index, roller_rimrate_x_paint, roller_reb_x_glass, roller_reb_x_rimallow, pace/blowout/AST interactions, opp_switch_glass_x_big, PBP pullup/roll interactions, PMF interactions. Exact discrete PMF tails: Poisson for 3PM; discretized Normal for PTS/REB.

## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main fair; clustered gid/date CIs; q_BH across all formal cells)
| Fold | Cell | n | Model | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH |
|---|---|---:|---|---:|---:|---:|---|---|---:|---|---:|
| F1 | TPM_ALL | 5848 | SCHEME_LOGIT | 0.2388 | 0.2441 | +0.00532 | [0.00299, 0.00808] | [0.00248, 0.00964] | +0.02987 | [0.01209, 0.05309] | 1.0 |
| F1 | TPM_ALL | 5848 | CREATIVE_LOGIT | 0.2388 | 0.2442 | +0.00533 | [0.00302, 0.00840] | [0.00243, 0.00950] | +0.03104 | [0.01227, 0.05638] | 1.0 |
| F1 | TPM_DROP_TOP | 2962 | SCHEME_LOGIT | 0.2438 | 0.2485 | +0.00471 | [0.00143, 0.00898] | [0.00168, 0.00908] | +0.02830 | [0.00606, 0.05883] | 1.0 |
| F1 | TPM_DROP_TOP | 2962 | CREATIVE_LOGIT | 0.2438 | 0.2490 | +0.00517 | [0.00180, 0.00956] | [0.00208, 0.00926] | +0.03031 | [0.00703, 0.06494] | 1.0 |
| F1 | TPM_OPP_DROP_TOP | 4368 | SCHEME_LOGIT | 0.2392 | 0.2450 | +0.00575 | [0.00303, 0.00914] | [0.00318, 0.00899] | +0.02800 | [0.00843, 0.05492] | 1.0 |
| F1 | TPM_OPP_DROP_TOP | 4368 | CREATIVE_LOGIT | 0.2392 | 0.2449 | +0.00570 | [0.00304, 0.00908] | [0.00314, 0.00901] | +0.02890 | [0.00858, 0.05738] | 1.0 |
| F1 | TPM_SWITCH_LOW3 | 1480 | SCHEME_LOGIT | 0.2376 | 0.2416 | +0.00404 | [-0.00011, 0.00910] | [-0.00046, 0.01182] | +0.03540 | [-0.00017, 0.08597] | 1.0 |
| F1 | TPM_SWITCH_LOW3 | 1480 | CREATIVE_LOGIT | 0.2376 | 0.2418 | +0.00421 | [-0.00007, 0.00998] | [-0.00062, 0.01220] | +0.03735 | [-0.00015, 0.09393] | 1.0 |
| F1 | PTS_ALL | 6492 | SCHEME_LOGIT | 0.2491 | 0.2509 | +0.00184 | [0.00042, 0.00346] | [0.00026, 0.00391] | +0.00440 | [0.00099, 0.00837] | 1.0 |
| F1 | PTS_ALL | 6492 | CREATIVE_LOGIT | 0.2491 | 0.2521 | +0.00305 | [0.00114, 0.00526] | [0.00059, 0.00663] | +0.00987 | [0.00334, 0.01761] | 1.0 |
| F1 | PTS_PAINT_TOP | 2374 | SCHEME_LOGIT | 0.2483 | 0.2495 | +0.00119 | [-0.00036, 0.00268] | [-0.00038, 0.00272] | +0.00280 | [-0.00043, 0.00589] | 1.0 |
| F1 | PTS_PAINT_TOP | 2374 | CREATIVE_LOGIT | 0.2483 | 0.2509 | +0.00259 | [0.00060, 0.00449] | [0.00063, 0.00474] | +0.00760 | [0.00275, 0.01284] | 1.0 |
| F1 | PTS_OPP_PAINT_TOP | 1650 | SCHEME_LOGIT | 0.2495 | 0.2493 | -0.00018 | [-0.00219, 0.00218] | [-0.00215, 0.00210] | +0.00010 | [-0.00454, 0.00588] | 1.0 |
| F1 | PTS_OPP_PAINT_TOP | 1650 | CREATIVE_LOGIT | 0.2495 | 0.2502 | +0.00064 | [-0.00205, 0.00396] | [-0.00204, 0.00417] | +0.00407 | [-0.00429, 0.01714] | 1.0 |
| F1 | REB_ALL | 6398 | SCHEME_LOGIT | 0.2463 | 0.2470 | +0.00069 | [-0.00052, 0.00207] | [-0.00061, 0.00255] | +0.00175 | [-0.00107, 0.00499] | 1.0 |
| F1 | REB_ALL | 6398 | CREATIVE_LOGIT | 0.2463 | 0.2486 | +0.00227 | [-0.00001, 0.00515] | [-0.00065, 0.00740] | +0.04142 | [0.00940, 0.08054] | 1.0 |
| F1 | REB_PAINT_TOP | 2355 | SCHEME_LOGIT | 0.2479 | 0.2498 | +0.00194 | [0.00068, 0.00313] | [0.00087, 0.00301] | +0.00410 | [0.00148, 0.00666] | 1.0 |
| F1 | REB_PAINT_TOP | 2355 | CREATIVE_LOGIT | 0.2479 | 0.2505 | +0.00264 | [0.00070, 0.00497] | [0.00036, 0.00564] | +0.03641 | [0.00903, 0.07439] | 1.0 |
| F1 | REB_OPP_PAINT_TOP | 1630 | SCHEME_LOGIT | 0.2472 | 0.2480 | +0.00086 | [-0.00104, 0.00323] | [-0.00106, 0.00322] | +0.00224 | [-0.00227, 0.00841] | 1.0 |
| F1 | REB_OPP_PAINT_TOP | 1630 | CREATIVE_LOGIT | 0.2472 | 0.2483 | +0.00114 | [-0.00243, 0.00648] | [-0.00274, 0.00655] | +0.03558 | [-0.00510, 0.11419] | 1.0 |
| F1 | REB_GLASS_TOP | 3030 | SCHEME_LOGIT | 0.2481 | 0.2480 | -0.00015 | [-0.00154, 0.00131] | [-0.00146, 0.00119] | -0.00034 | [-0.00329, 0.00278] | 1.0 |
| F1 | REB_GLASS_TOP | 3030 | CREATIVE_LOGIT | 0.2481 | 0.2493 | +0.00117 | [-0.00089, 0.00345] | [-0.00116, 0.00463] | +0.02619 | [0.00320, 0.05839] | 1.0 |
| F2 | TPM_ALL | 5472 | SCHEME_LOGIT | 0.2402 | 0.2400 | -0.00022 | [-0.00090, 0.00043] | [-0.00091, 0.00047] | -0.00041 | [-0.00183, 0.00095] | 1.0 |
| F2 | TPM_ALL | 5472 | CREATIVE_LOGIT | 0.2402 | 0.2399 | -0.00033 | [-0.00103, 0.00041] | [-0.00107, 0.00038] | -0.00062 | [-0.00213, 0.00093] | 1.0 |
| F2 | TPM_DROP_TOP | 2830 | SCHEME_LOGIT | 0.2444 | 0.2449 | +0.00052 | [-0.00035, 0.00142] | [-0.00034, 0.00146] | +0.00106 | [-0.00071, 0.00291] | 1.0 |
| F2 | TPM_DROP_TOP | 2830 | CREATIVE_LOGIT | 0.2444 | 0.2449 | +0.00054 | [-0.00047, 0.00151] | [-0.00045, 0.00153] | +0.00110 | [-0.00098, 0.00312] | 1.0 |
| F2 | TPM_OPP_DROP_TOP | 3915 | SCHEME_LOGIT | 0.2398 | 0.2403 | +0.00045 | [-0.00030, 0.00117] | [-0.00027, 0.00118] | +0.00094 | [-0.00058, 0.00247] | 1.0 |
| F2 | TPM_OPP_DROP_TOP | 3915 | CREATIVE_LOGIT | 0.2398 | 0.2401 | +0.00030 | [-0.00050, 0.00112] | [-0.00049, 0.00110] | +0.00066 | [-0.00102, 0.00238] | 1.0 |
| F2 | TPM_SWITCH_LOW3 | 1557 | SCHEME_LOGIT | 0.2411 | 0.2392 | -0.00189 | [-0.00329, -0.00039] | [-0.00330, -0.00048] | -0.00380 | [-0.00679, -0.00062] | 0.6630775521330244 |
| F2 | TPM_SWITCH_LOW3 | 1557 | CREATIVE_LOGIT | 0.2411 | 0.2392 | -0.00190 | [-0.00349, -0.00040] | [-0.00346, -0.00028] | -0.00384 | [-0.00720, -0.00061] | 0.6630775521330244 |
| F2 | PTS_ALL | 6274 | SCHEME_LOGIT | 0.2495 | 0.2490 | -0.00056 | [-0.00148, 0.00028] | [-0.00148, 0.00032] | -0.00142 | [-0.00335, 0.00034] | 1.0 |
| F2 | PTS_ALL | 6274 | CREATIVE_LOGIT | 0.2495 | 0.2491 | -0.00046 | [-0.00136, 0.00043] | [-0.00138, 0.00054] | -0.00120 | [-0.00309, 0.00065] | 1.0 |
| F2 | PTS_PAINT_TOP | 2293 | SCHEME_LOGIT | 0.2500 | 0.2503 | +0.00037 | [-0.00087, 0.00160] | [-0.00081, 0.00169] | +0.00074 | [-0.00176, 0.00322] | 1.0 |
| F2 | PTS_PAINT_TOP | 2293 | CREATIVE_LOGIT | 0.2500 | 0.2507 | +0.00077 | [-0.00062, 0.00212] | [-0.00059, 0.00215] | +0.00157 | [-0.00122, 0.00427] | 1.0 |
| F2 | PTS_OPP_PAINT_TOP | 1701 | SCHEME_LOGIT | 0.2493 | 0.2496 | +0.00034 | [-0.00132, 0.00197] | [-0.00133, 0.00200] | +0.00034 | [-0.00309, 0.00370] | 1.0 |
| F2 | PTS_OPP_PAINT_TOP | 1701 | CREATIVE_LOGIT | 0.2493 | 0.2497 | +0.00039 | [-0.00136, 0.00217] | [-0.00136, 0.00207] | +0.00044 | [-0.00320, 0.00411] | 1.0 |
| F2 | REB_ALL | 6128 | SCHEME_LOGIT | 0.2466 | 0.2462 | -0.00032 | [-0.00110, 0.00045] | [-0.00108, 0.00044] | -0.00072 | [-0.00230, 0.00085] | 1.0 |
| F2 | REB_ALL | 6128 | CREATIVE_LOGIT | 0.2466 | 0.2462 | -0.00034 | [-0.00130, 0.00062] | [-0.00137, 0.00064] | -0.00077 | [-0.00275, 0.00122] | 1.0 |
| F2 | REB_PAINT_TOP | 2276 | SCHEME_LOGIT | 0.2489 | 0.2484 | -0.00043 | [-0.00161, 0.00075] | [-0.00174, 0.00083] | -0.00086 | [-0.00324, 0.00150] | 1.0 |
| F2 | REB_PAINT_TOP | 2276 | CREATIVE_LOGIT | 0.2489 | 0.2486 | -0.00030 | [-0.00180, 0.00125] | [-0.00191, 0.00139] | -0.00056 | [-0.00361, 0.00258] | 1.0 |
| F2 | REB_OPP_PAINT_TOP | 1664 | SCHEME_LOGIT | 0.2459 | 0.2460 | +0.00017 | [-0.00121, 0.00163] | [-0.00119, 0.00160] | +0.00026 | [-0.00252, 0.00324] | 1.0 |
| F2 | REB_OPP_PAINT_TOP | 1664 | CREATIVE_LOGIT | 0.2459 | 0.2467 | +0.00085 | [-0.00090, 0.00258] | [-0.00087, 0.00266] | +0.00165 | [-0.00194, 0.00524] | 1.0 |
| F2 | REB_GLASS_TOP | 3130 | SCHEME_LOGIT | 0.2481 | 0.2477 | -0.00039 | [-0.00154, 0.00072] | [-0.00160, 0.00080] | -0.00088 | [-0.00320, 0.00139] | 1.0 |
| F2 | REB_GLASS_TOP | 3130 | CREATIVE_LOGIT | 0.2481 | 0.2474 | -0.00069 | [-0.00208, 0.00073] | [-0.00204, 0.00073] | -0.00153 | [-0.00442, 0.00141] | 1.0 |

## F3 Dec-2026 Real Kalshi Asks vs Kalshi Mid (main-line YES; real asks, spread<=0.05, DNP excluded)
| Cell | n | Dates | Model | Kalshi Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH |
|---|---:|---:|---|---:|---:|---:|---|---|---:|---|---:|
| TPM_ALL | 984 | 16 | SCHEME_LOGIT | 0.1969 | 0.1973 | +0.00046 | [-0.00103, 0.00203] | [-0.00179, 0.00259] | +0.00101 | [-0.00262, 0.00468] | 1.0 |
| TPM_ALL | 984 | 16 | CREATIVE_LOGIT | 0.1969 | 0.1982 | +0.00131 | [-0.00060, 0.00336] | [-0.00113, 0.00428] | +0.00292 | [-0.00189, 0.00797] | 1.0 |
| TPM_ALL | 984 | 16 | PMF_ONLY | 0.1969 | 0.2054 | +0.00856 | [0.00264, 0.01449] | [0.00108, 0.01708] | +0.02555 | [0.00936, 0.04228] | 1.0 |
| TPM_ALL | 824 | 16 | PBP_LOGIT | 0.1971 | 0.1975 | +0.00039 | [-0.00154, 0.00237] | [-0.00125, 0.00175] | +0.00134 | [-0.00342, 0.00637] | 1.0 |
| TPM_DROP_TOP | 550 | 14 | SCHEME_LOGIT | 0.1953 | 0.1945 | -0.00073 | [-0.00221, 0.00084] | [-0.00240, 0.00066] | -0.00183 | [-0.00547, 0.00202] | 1.0 |
| TPM_DROP_TOP | 550 | 14 | CREATIVE_LOGIT | 0.1953 | 0.1944 | -0.00087 | [-0.00274, 0.00109] | [-0.00250, 0.00066] | -0.00208 | [-0.00714, 0.00324] | 1.0 |
| TPM_DROP_TOP | 550 | 14 | PMF_ONLY | 0.1953 | 0.2040 | +0.00877 | [0.00088, 0.01641] | [-0.00396, 0.02038] | +0.02385 | [0.00312, 0.04460] | 1.0 |
| TPM_DROP_TOP | 549 | 14 | PBP_LOGIT | 0.1946 | 0.1956 | +0.00092 | [-0.00129, 0.00308] | [-0.00112, 0.00272] | +0.00254 | [-0.00304, 0.00821] | 1.0 |
| TPM_OPP_DROP_TOP | 778 | 14 | SCHEME_LOGIT | 0.1976 | 0.1971 | -0.00057 | [-0.00210, 0.00086] | [-0.00216, 0.00094] | -0.00147 | [-0.00516, 0.00192] | 1.0 |
| TPM_OPP_DROP_TOP | 778 | 14 | CREATIVE_LOGIT | 0.1976 | 0.1973 | -0.00033 | [-0.00215, 0.00147] | [-0.00190, 0.00134] | -0.00092 | [-0.00565, 0.00369] | 1.0 |
| TPM_OPP_DROP_TOP | 778 | 14 | PMF_ONLY | 0.1976 | 0.2075 | +0.00986 | [0.00352, 0.01640] | [0.00069, 0.02002] | +0.02713 | [0.01030, 0.04443] | 1.0 |
| TPM_OPP_DROP_TOP | 776 | 14 | PBP_LOGIT | 0.1974 | 0.1971 | -0.00035 | [-0.00253, 0.00176] | [-0.00218, 0.00106] | -0.00062 | [-0.00594, 0.00444] | 1.0 |
| TPM_SWITCH_LOW3 | 49 | 7 | SCHEME_LOGIT | 0.1983 | 0.1999 | +0.00165 | [-0.00539, 0.00910] | [-0.00414, 0.00683] | +0.00503 | [-0.01171, 0.02397] | 1.0 |
| TPM_SWITCH_LOW3 | 49 | 7 | CREATIVE_LOGIT | 0.1983 | 0.2002 | +0.00191 | [-0.00533, 0.01006] | [-0.00394, 0.00770] | +0.00585 | [-0.01289, 0.02733] | 1.0 |
| TPM_SWITCH_LOW3 | 49 | 7 | PMF_ONLY | 0.1983 | 0.2037 | +0.00544 | [-0.01656, 0.02901] | [-0.01240, 0.02489] | +0.01182 | [-0.04320, 0.06806] | 1.0 |
| TPM_SWITCH_LOW3 | 48 | 7 | PBP_LOGIT | 0.1929 | 0.2052 | +0.01229 | [0.00397, 0.02247] | [0.00446, 0.02030] | +0.03295 | [0.01065, 0.06037] | 1.0 |
| PTS_ALL | 1096 | 16 | SCHEME_LOGIT | 0.1977 | 0.2117 | +0.01398 | [0.00708, 0.02214] | [-0.00141, 0.03558] | +0.03674 | [0.01833, 0.05842] | 1.0 |
| PTS_ALL | 1096 | 16 | CREATIVE_LOGIT | 0.1977 | 0.2121 | +0.01443 | [0.00708, 0.02256] | [-0.00143, 0.03774] | +0.03863 | [0.01912, 0.06007] | 1.0 |
| PTS_ALL | 1096 | 16 | PMF_ONLY | 0.1977 | 0.2093 | +0.01163 | [0.00516, 0.01761] | [0.00729, 0.01675] | +0.03329 | [0.01515, 0.05106] | 1.0 |
| PTS_ALL | 911 | 16 | PBP_LOGIT | 0.1973 | 0.1992 | +0.00187 | [0.00057, 0.00318] | [0.00076, 0.00308] | +0.00421 | [0.00110, 0.00740] | 1.0 |
| PTS_PAINT_TOP | 101 | 13 | SCHEME_LOGIT | 0.1900 | 0.1892 | -0.00074 | [-0.00458, 0.00327] | [-0.00577, 0.00712] | -0.00204 | [-0.01163, 0.00791] | 1.0 |
| PTS_PAINT_TOP | 101 | 13 | CREATIVE_LOGIT | 0.1900 | 0.1890 | -0.00095 | [-0.00474, 0.00311] | [-0.00627, 0.00721] | -0.00264 | [-0.01211, 0.00726] | 1.0 |
| PTS_PAINT_TOP | 101 | 13 | PMF_ONLY | 0.1900 | 0.1880 | -0.00192 | [-0.01941, 0.01653] | [-0.01800, 0.01639] | -0.00390 | [-0.05235, 0.04890] | 1.0 |
| PTS_PAINT_TOP | 101 | 13 | PBP_LOGIT | 0.1900 | 0.1961 | +0.00618 | [0.00169, 0.01068] | [0.00267, 0.01002] | +0.01359 | [0.00279, 0.02429] | 1.0 |
| REB_ALL | 1059 | 16 | SCHEME_LOGIT | 0.2008 | 0.2028 | +0.00203 | [-0.00028, 0.00428] | [-0.00106, 0.00481] | +0.00556 | [-0.00008, 0.01098] | 1.0 |
| REB_ALL | 1059 | 16 | CREATIVE_LOGIT | 0.2008 | 0.2068 | +0.00603 | [0.00072, 0.01165] | [-0.00100, 0.01525] | +0.01931 | [0.00472, 0.03534] | 1.0 |
| REB_ALL | 1059 | 16 | PMF_ONLY | 0.2008 | 0.2165 | +0.01577 | [0.00949, 0.02224] | [0.01096, 0.01950] | +0.04544 | [0.02777, 0.06439] | 1.0 |
| REB_ALL | 872 | 16 | PBP_LOGIT | 0.1954 | 0.1965 | +0.00111 | [-0.00018, 0.00246] | [-0.00016, 0.00223] | +0.00262 | [-0.00061, 0.00585] | 1.0 |
| REB_PAINT_TOP | 127 | 14 | SCHEME_LOGIT | 0.2175 | 0.2231 | +0.00564 | [-0.00022, 0.01231] | [-0.00250, 0.01276] | +0.01445 | [0.00005, 0.03054] | 1.0 |
| REB_PAINT_TOP | 127 | 14 | CREATIVE_LOGIT | 0.2175 | 0.2217 | +0.00420 | [-0.00220, 0.01063] | [-0.00449, 0.01184] | +0.01099 | [-0.00505, 0.02686] | 1.0 |
| REB_PAINT_TOP | 127 | 14 | PMF_ONLY | 0.2175 | 0.2501 | +0.03259 | [0.00841, 0.05640] | [0.00180, 0.05872] | +0.08771 | [0.02422, 0.15366] | 1.0 |
| REB_PAINT_TOP | 127 | 14 | PBP_LOGIT | 0.2175 | 0.2156 | -0.00194 | [-0.00699, 0.00313] | [-0.00792, 0.00274] | -0.00416 | [-0.01669, 0.00878] | 1.0 |
| REB_GLASS_TOP | 639 | 16 | SCHEME_LOGIT | 0.2063 | 0.2090 | +0.00271 | [-0.00015, 0.00563] | [-0.00196, 0.00651] | +0.00731 | [0.00029, 0.01427] | 1.0 |
| REB_GLASS_TOP | 639 | 16 | CREATIVE_LOGIT | 0.2063 | 0.2108 | +0.00452 | [-0.00214, 0.01177] | [-0.00148, 0.01052] | +0.01250 | [-0.00488, 0.03104] | 1.0 |
| REB_GLASS_TOP | 639 | 16 | PMF_ONLY | 0.2063 | 0.2280 | +0.02167 | [0.01206, 0.03091] | [0.01211, 0.02976] | +0.06272 | [0.03590, 0.09050] | 1.0 |
| REB_GLASS_TOP | 529 | 16 | PBP_LOGIT | 0.2063 | 0.2064 | +0.00013 | [-0.00164, 0.00194] | [-0.00200, 0.00197] | +0.00021 | [-0.00405, 0.00475] | 1.0 |

## F3 Real-Ask Taker ROI (exact ceil 0.07 fee; both YES+NO main-line sides; clustered gid/ET-date bootstrap)
| Cell | Model | Arm | n | Dates | Hit | Mean ask | ROI | CI_gid ROI | CI_date ROI | q_BH |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|
| TPM_ALL_MAIN | SCHEME_LOGIT | ALL | 2347 | 16 | 0.500 | 0.508 | -0.0511 | [-0.0520, -0.0503] | [-0.0522, -0.0499] | 1.0 |
| TPM_ALL_MAIN | SCHEME_LOGIT | EDGE | 326 | 16 | 0.479 | 0.473 | -0.0269 | [-0.1236, 0.0667] | [-0.0975, 0.0969] | 1.0 |
| TPM_ALL_MAIN | SCHEME_LOGIT | EDGE_MID | 128 | 16 | 0.586 | 0.603 | -0.0599 | [-0.2046, 0.0775] | [-0.1895, 0.0989] | 1.0 |
| TPM_ALL_MAIN | CREATIVE_LOGIT | ALL | 2347 | 16 | 0.500 | 0.508 | -0.0511 | [-0.0520, -0.0503] | [-0.0521, -0.0499] | 1.0 |
| TPM_ALL_MAIN | CREATIVE_LOGIT | EDGE | 432 | 16 | 0.623 | 0.627 | -0.0359 | [-0.0984, 0.0272] | [-0.0953, 0.0327] | 1.0 |
| TPM_ALL_MAIN | CREATIVE_LOGIT | EDGE_MID | 213 | 16 | 0.667 | 0.671 | -0.0357 | [-0.1252, 0.0505] | [-0.1076, 0.0395] | 1.0 |
| TPM_ALL_MAIN | PBP_LOGIT | ALL | 1949 | 14 | 0.500 | 0.508 | -0.0509 | [-0.0518, -0.0501] | [-0.0522, -0.0497] | 1.0 |
| TPM_ALL_MAIN | PBP_LOGIT | EDGE | 367 | 14 | 0.460 | 0.472 | -0.0624 | [-0.1515, 0.0202] | [-0.1266, 0.0261] | 1.0 |
| TPM_ALL_MAIN | PBP_LOGIT | EDGE_MID | 136 | 14 | 0.640 | 0.621 | -0.0022 | [-0.1426, 0.1434] | [-0.1312, 0.1659] | 1.0 |
| TPM_DROP_TOP | SCHEME_LOGIT | ALL | 1242 | 14 | 0.500 | 0.508 | -0.0512 | [-0.0520, -0.0504] | [-0.0520, -0.0501] | 1.0 |
| TPM_DROP_TOP | SCHEME_LOGIT | EDGE | 128 | 14 | 0.492 | 0.472 | +0.0006 | [-0.1592, 0.1516] | [-0.0734, 0.0818] | 1.0 |
| TPM_DROP_TOP | SCHEME_LOGIT | EDGE_MID | 53 | 11 | 0.623 | 0.598 | +0.0073 | [-0.1814, 0.1849] | [-0.1514, 0.1707] | 1.0 |
| TPM_DROP_TOP | CREATIVE_LOGIT | ALL | 1242 | 14 | 0.500 | 0.508 | -0.0512 | [-0.0520, -0.0504] | [-0.0520, -0.0502] | 1.0 |
| TPM_DROP_TOP | CREATIVE_LOGIT | EDGE | 194 | 14 | 0.737 | 0.689 | +0.0414 | [-0.0441, 0.1213] | [-0.0277, 0.1088] | 1.0 |
| TPM_DROP_TOP | CREATIVE_LOGIT | EDGE_MID | 110 | 14 | 0.736 | 0.680 | +0.0526 | [-0.0683, 0.1564] | [-0.0170, 0.1253] | 1.0 |
| TPM_DROP_TOP | PBP_LOGIT | ALL | 1240 | 14 | 0.500 | 0.508 | -0.0512 | [-0.0520, -0.0504] | [-0.0520, -0.0501] | 1.0 |
| TPM_DROP_TOP | PBP_LOGIT | EDGE | 256 | 14 | 0.445 | 0.455 | -0.0605 | [-0.1670, 0.0344] | [-0.1275, 0.0137] | 1.0 |
| TPM_DROP_TOP | PBP_LOGIT | EDGE_MID | 86 | 14 | 0.651 | 0.628 | +0.0041 | [-0.1591, 0.1585] | [-0.1195, 0.1303] | 1.0 |
| TPM_OPP_DROP_TOP | SCHEME_LOGIT | ALL | 1845 | 14 | 0.500 | 0.508 | -0.0508 | [-0.0517, -0.0500] | [-0.0519, -0.0496] | 1.0 |
| TPM_OPP_DROP_TOP | SCHEME_LOGIT | EDGE | 199 | 14 | 0.492 | 0.463 | +0.0201 | [-0.1173, 0.1540] | [-0.0698, 0.1345] | 1.0 |
| TPM_OPP_DROP_TOP | SCHEME_LOGIT | EDGE_MID | 91 | 14 | 0.626 | 0.597 | +0.0151 | [-0.1506, 0.1666] | [-0.1555, 0.1910] | 1.0 |
| TPM_OPP_DROP_TOP | CREATIVE_LOGIT | ALL | 1845 | 14 | 0.500 | 0.508 | -0.0508 | [-0.0517, -0.0499] | [-0.0519, -0.0496] | 1.0 |
| TPM_OPP_DROP_TOP | CREATIVE_LOGIT | EDGE | 291 | 14 | 0.694 | 0.674 | +0.0018 | [-0.0720, 0.0725] | [-0.0772, 0.0838] | 1.0 |
| TPM_OPP_DROP_TOP | CREATIVE_LOGIT | EDGE_MID | 171 | 14 | 0.702 | 0.677 | +0.0073 | [-0.0940, 0.0976] | [-0.0910, 0.0983] | 1.0 |
| TPM_OPP_DROP_TOP | PBP_LOGIT | ALL | 1841 | 14 | 0.500 | 0.508 | -0.0508 | [-0.0517, -0.0499] | [-0.0520, -0.0496] | 1.0 |
| TPM_OPP_DROP_TOP | PBP_LOGIT | EDGE | 342 | 14 | 0.474 | 0.467 | -0.0264 | [-0.1193, 0.0662] | [-0.0882, 0.0576] | 1.0 |
| TPM_OPP_DROP_TOP | PBP_LOGIT | EDGE_MID | 128 | 14 | 0.648 | 0.619 | +0.0143 | [-0.1333, 0.1603] | [-0.1108, 0.1721] | 1.0 |
| PTS_ALL_MAIN | SCHEME_LOGIT | ALL | 2745 | 16 | 0.500 | 0.507 | -0.0498 | [-0.0505, -0.0492] | [-0.0508, -0.0488] | 1.0 |
| PTS_ALL_MAIN | SCHEME_LOGIT | EDGE | 490 | 16 | 0.518 | 0.533 | -0.0612 | [-0.1219, -0.0015] | [-0.2027, 0.0235] | 1.0 |
| PTS_ALL_MAIN | SCHEME_LOGIT | EDGE_MID | 211 | 16 | 0.573 | 0.608 | -0.0872 | [-0.1994, 0.0161] | [-0.2567, 0.0379] | 1.0 |
| PTS_ALL_MAIN | CREATIVE_LOGIT | ALL | 2745 | 16 | 0.500 | 0.507 | -0.0498 | [-0.0504, -0.0492] | [-0.0507, -0.0487] | 1.0 |
| PTS_ALL_MAIN | CREATIVE_LOGIT | EDGE | 532 | 16 | 0.602 | 0.603 | -0.0324 | [-0.0850, 0.0207] | [-0.1339, 0.0343] | 1.0 |
| PTS_ALL_MAIN | CREATIVE_LOGIT | EDGE_MID | 240 | 16 | 0.608 | 0.638 | -0.0760 | [-0.1793, 0.0259] | [-0.2113, 0.0185] | 1.0 |
| PTS_ALL_MAIN | PBP_LOGIT | ALL | 2267 | 14 | 0.500 | 0.507 | -0.0494 | [-0.0500, -0.0488] | [-0.0501, -0.0485] | 1.0 |
| PTS_ALL_MAIN | PBP_LOGIT | EDGE | 241 | 14 | 0.444 | 0.498 | -0.1405 | [-0.2603, -0.0267] | [-0.2866, -0.0291] | 1.0 |
| PTS_ALL_MAIN | PBP_LOGIT | EDGE_MID | 101 | 13 | 0.535 | 0.608 | -0.1488 | [-0.2869, -0.0156] | [-0.2676, -0.0697] | 1.0 |
| PTS_PAINT_TOP | SCHEME_LOGIT | ALL | 272 | 14 | 0.500 | 0.507 | -0.0485 | [-0.0499, -0.0472] | [-0.0498, -0.0470] | 1.0 |
| PTS_PAINT_TOP | SCHEME_LOGIT | EDGE | 33 | 10 | 0.606 | 0.563 | +0.0395 | [-0.1991, 0.2703] | [-0.3646, 0.2832] | 1.0 |
| PTS_PAINT_TOP | SCHEME_LOGIT | EDGE_MID | 20 | 9 | 0.650 | 0.611 | +0.0309 | [-0.3056, 0.3057] | [-0.5323, 0.3786] | 1.0 |
| PTS_PAINT_TOP | CREATIVE_LOGIT | ALL | 272 | 14 | 0.500 | 0.507 | -0.0485 | [-0.0500, -0.0472] | [-0.0497, -0.0469] | 1.0 |
| PTS_PAINT_TOP | CREATIVE_LOGIT | EDGE | 39 | 10 | 0.769 | 0.689 | +0.0862 | [-0.0754, 0.2301] | [-0.1855, 0.2389] | 1.0 |
| PTS_PAINT_TOP | CREATIVE_LOGIT | EDGE_MID | 27 | 9 | 0.741 | 0.658 | +0.0923 | [-0.1559, 0.3201] | [-0.3818, 0.3831] | 1.0 |
| PTS_PAINT_TOP | PBP_LOGIT | ALL | 272 | 14 | 0.500 | 0.507 | -0.0485 | [-0.0499, -0.0471] | [-0.0497, -0.0470] | 1.0 |
| PTS_PAINT_TOP | PBP_LOGIT | EDGE | 36 | 12 | 0.361 | 0.472 | -0.2635 | [-0.5506, 0.0315] | [-0.5130, -0.0769] | 1.0 |
| PTS_PAINT_TOP | PBP_LOGIT | EDGE_MID | 16 | 9 | 0.375 | 0.591 | -0.3859 | [-0.7727, -0.0584] | [-0.7494, -0.0846] | 1.0 |
| REB_ALL_MAIN | SCHEME_LOGIT | ALL | 2668 | 17 | 0.500 | 0.508 | -0.0506 | [-0.0513, -0.0499] | [-0.0521, -0.0492] | 1.0 |
| REB_ALL_MAIN | SCHEME_LOGIT | EDGE | 459 | 16 | 0.466 | 0.489 | -0.0823 | [-0.1649, -0.0016] | [-0.1345, -0.0112] | 1.0 |
| REB_ALL_MAIN | SCHEME_LOGIT | EDGE_MID | 182 | 16 | 0.566 | 0.612 | -0.1039 | [-0.2100, 0.0007] | [-0.1763, 0.0197] | 1.0 |
| REB_ALL_MAIN | CREATIVE_LOGIT | ALL | 2668 | 17 | 0.500 | 0.508 | -0.0506 | [-0.0513, -0.0499] | [-0.0520, -0.0491] | 1.0 |
| REB_ALL_MAIN | CREATIVE_LOGIT | EDGE | 692 | 17 | 0.640 | 0.640 | -0.0288 | [-0.0747, 0.0165] | [-0.0470, -0.0068] | 1.0 |
| REB_ALL_MAIN | CREATIVE_LOGIT | EDGE_MID | 332 | 16 | 0.660 | 0.665 | -0.0366 | [-0.1073, 0.0345] | [-0.0961, 0.0358] | 1.0 |
| REB_ALL_MAIN | PBP_LOGIT | ALL | 2202 | 14 | 0.500 | 0.507 | -0.0498 | [-0.0505, -0.0492] | [-0.0509, -0.0488] | 1.0 |
| REB_ALL_MAIN | PBP_LOGIT | EDGE | 335 | 14 | 0.463 | 0.477 | -0.0658 | [-0.1569, 0.0200] | [-0.1468, 0.0210] | 1.0 |
| REB_ALL_MAIN | PBP_LOGIT | EDGE_MID | 114 | 14 | 0.640 | 0.616 | +0.0063 | [-0.1288, 0.1274] | [-0.1429, 0.1212] | 1.0 |
| REB_PAINT_TOP | SCHEME_LOGIT | ALL | 272 | 14 | 0.500 | 0.506 | -0.0495 | [-0.0507, -0.0484] | [-0.0505, -0.0484] | 1.0 |
| REB_PAINT_TOP | SCHEME_LOGIT | EDGE | 58 | 13 | 0.448 | 0.547 | -0.2085 | [-0.3806, -0.0311] | [-0.4580, 0.0018] | 1.0 |
| REB_PAINT_TOP | SCHEME_LOGIT | EDGE_MID | 30 | 12 | 0.533 | 0.656 | -0.2114 | [-0.4458, 0.0053] | [-0.5986, 0.0537] | 1.0 |
| REB_PAINT_TOP | CREATIVE_LOGIT | ALL | 272 | 14 | 0.500 | 0.506 | -0.0495 | [-0.0507, -0.0484] | [-0.0505, -0.0483] | 1.0 |
| REB_PAINT_TOP | CREATIVE_LOGIT | EDGE | 71 | 14 | 0.648 | 0.659 | -0.0450 | [-0.2193, 0.1013] | [-0.2013, 0.1242] | 1.0 |
| REB_PAINT_TOP | CREATIVE_LOGIT | EDGE_MID | 48 | 12 | 0.667 | 0.657 | -0.0151 | [-0.2129, 0.1667] | [-0.2588, 0.2137] | 1.0 |
| REB_PAINT_TOP | PBP_LOGIT | ALL | 272 | 14 | 0.500 | 0.506 | -0.0495 | [-0.0507, -0.0485] | [-0.0505, -0.0484] | 1.0 |
| REB_PAINT_TOP | PBP_LOGIT | EDGE | 51 | 13 | 0.529 | 0.478 | +0.0630 | [-0.1932, 0.3244] | [-0.2135, 0.2919] | 1.0 |
| REB_PAINT_TOP | PBP_LOGIT | EDGE_MID | 24 | 11 | 0.625 | 0.550 | +0.0957 | [-0.2430, 0.4035] | [-0.2211, 0.3387] | 1.0 |
| REB_GLASS_TOP | SCHEME_LOGIT | ALL | 1444 | 17 | 0.500 | 0.507 | -0.0509 | [-0.0517, -0.0501] | [-0.0525, -0.0495] | 1.0 |
| REB_GLASS_TOP | SCHEME_LOGIT | EDGE | 285 | 16 | 0.463 | 0.485 | -0.0819 | [-0.1747, 0.0031] | [-0.1632, 0.0340] | 1.0 |
| REB_GLASS_TOP | SCHEME_LOGIT | EDGE_MID | 131 | 16 | 0.588 | 0.614 | -0.0731 | [-0.1850, 0.0406] | [-0.1662, 0.0539] | 1.0 |
| REB_GLASS_TOP | CREATIVE_LOGIT | ALL | 1444 | 17 | 0.500 | 0.507 | -0.0509 | [-0.0517, -0.0501] | [-0.0526, -0.0495] | 1.0 |
| REB_GLASS_TOP | CREATIVE_LOGIT | EDGE | 394 | 17 | 0.655 | 0.636 | -0.0007 | [-0.0690, 0.0698] | [-0.0505, 0.0487] | 1.0 |
| REB_GLASS_TOP | CREATIVE_LOGIT | EDGE_MID | 237 | 16 | 0.662 | 0.659 | -0.0244 | [-0.1145, 0.0638] | [-0.0973, 0.0582] | 1.0 |
| REB_GLASS_TOP | PBP_LOGIT | ALL | 1194 | 14 | 0.500 | 0.507 | -0.0500 | [-0.0507, -0.0493] | [-0.0507, -0.0492] | 1.0 |
| REB_GLASS_TOP | PBP_LOGIT | EDGE | 164 | 14 | 0.500 | 0.473 | +0.0157 | [-0.0998, 0.1312] | [-0.1282, 0.1465] | 1.0 |
| REB_GLASS_TOP | PBP_LOGIT | EDGE_MID | 69 | 14 | 0.638 | 0.610 | +0.0127 | [-0.1624, 0.1931] | [-0.1940, 0.1714] | 1.0 |

## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: NBA prop rows=4,556, ET dates=9 (['2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); diagnostic only (<15 dates) so cannot qualify EDGE/DEPLOYABLE gate.

| Cell | n | n_fill | Fill rate | y_all | y_fill=E[y|ask_crosses_bid] | Adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| SH_TPM_MAIN | 460 | 56 | 0.12173913043478261 | 0.5 | 0.44642857142857145 | -0.05357142857142855 | -0.07885040530582169 | [-0.3330, 0.1450] | [-0.3821, 0.1386] |
| SH_TPM_DROP_TOP | 284 | 36 | 0.1267605633802817 | 0.5 | 0.3611111111111111 | -0.1388888888888889 | -0.21686746987951816 | [-0.5518, 0.0666] | [-0.6186, 0.0433] |
| SH_TPM_OPP_DROP_TOP | 438 | 56 | 0.1278538812785388 | 0.5 | 0.44642857142857145 | -0.05357142857142855 | -0.07885040530582169 | [-0.3447, 0.1519] | [-0.4065, 0.1388] |
| SH_PTS_MAIN | 638 | 127 | 0.19905956112852666 | 0.5 | 0.4881889763779528 | -0.011811023622047223 | -0.11098365357040438 | [-0.2881, 0.0382] | [-0.3889, 0.0664] |
| SH_PTS_PAINT_TOP | 62 | 9 | 0.14516129032258066 | 0.5 | 0.4444444444444444 | -0.05555555555555558 | -0.16142557651991615 | [-0.7436, 0.4747] | [-0.6078, 0.2953] |
| SH_REB_MAIN | 550 | 89 | 0.1618181818181818 | 0.5 | 0.449438202247191 | -0.050561797752809 | -0.0888382687927107 | [-0.3025, 0.0953] | [-0.3231, 0.1407] |
| SH_REB_PAINT_TOP | 70 | 9 | 0.12857142857142856 | 0.5 | 0.3333333333333333 | -0.16666666666666669 | -0.3478260869565216 | [-1.0000, 0.1258] | [-0.7613, 0.2245] |
| SH_REB_GLASS_TOP | 326 | 58 | 0.17791411042944785 | 0.5 | 0.4827586206896552 | -0.017241379310344807 | -0.09238249594813616 | [-0.3464, 0.1476] | [-0.3915, 0.2223] |

## Combo Diagnostic (same-team PnR handler 3PM x roller PTS/REB; independent product vs Gaussian copula; H29 RFQ cut 1.0854)
- tpm_pts: n=208, dates=16, dates_games=104, rho=0.07312571456832306, mean_combo_ask=0.22589574403846152, hit=0.24519230769230768, brier_mkt_ind=0.17062144679086538
  - INDEP_PROD: Brier=0.1777 vs mkt_ind=0.1706, dBrier=+0.00705 CI_gid=[-0.00237, 0.01853] CI_date=[-0.00273, 0.02032], dLL=+0.02542
  - GAUSS_COPULA: Brier=0.1768 vs mkt_ind=0.1706, dBrier=+0.00619 CI_gid=[-0.00297, 0.01736] CI_date=[-0.00367, 0.01933], dLL=+0.02163
- tpm_reb: n=208, dates=16, dates_games=104, rho=0.007679349732611417, mean_combo_ask=0.23974868336538463, hit=0.24519230769230768, brier_mkt_ind=0.16851699180588944
  - INDEP_PROD: Brier=0.1677 vs mkt_ind=0.1685, dBrier=-0.00081 CI_gid=[-0.00494, 0.00304] CI_date=[-0.00304, 0.00202], dLL=+0.00066
  - GAUSS_COPULA: Brier=0.1677 vs mkt_ind=0.1685, dBrier=-0.00085 CI_gid=[-0.00518, 0.00300] CI_date=[-0.00315, 0.00211], dLL=+0.00054

## Gates & Verdict
- Verdict: **NO EDGE**; coverage gate=True; EDGE=False; DEPLOYABLE_FIX=False.
- Formal cells=417; BH q<=0.05=0; Holm q<=0.05=0; deploy_cells=[]; edge_cells=[].
- Reason: No model/cell strictly beat B1_market_close on both F1 and F2 Brier and log-loss with gid+date clustered CI and BH q<=0.05.
- Maker cache covers <15 ET dates; maker results are diagnostic and cannot qualify the EDGE gate.
- Creative t2735u ranking (best first; mean d_brier across folds/cells): roller_paint_index d=-0.00013283431622196148; roller_pace_x_rim d=-0.00010734219431507799; roller_blowout_x_rim d=-8.28566649159197e-05; roller_pmf_x_paint d=-5.787193893442487e-05; handler_drop3_rate d=-3.6712915931161025e-05; handler_drop3_index d=-3.404307848361131e-05; handler_drop_x_min30 d=-2.897376916633095e-05; handler_switch3_index d=-2.37156271253851e-05.

## Verification Artifacts
- frozen_evaluator: variant=FBQ636_PRIMARY_F3_SINGLELEG_REAL_ASK, n=3881, metrics={"brier": 0.19031744308009957, "brier_market": 0.18565681525380057, "brier_model": 0.19031744308009957, "brier_skill_vs_market": -0.025103456718934547, "hit_rate": 0.4318474619943314, "log_loss": 0.5681668273282877, "n": 3881, "p_value_roi_post_fee_le0": 1.0, "roi_post_fee": -0.06797239507738168}; blind_recompute={"blocks": [], "comparisons": [{"claim_path": "n", "claimed": 3881.0, "claimed_raw": 3881, "diff": 0.0, "metric": "n", "recomputed": 3881, "status": "MATCH", "units": "count"}, {"claim_path": "hit_rate", "claimed": 0.4318474619943314, "claimed_raw": 0.4318474619943314, "diff": 0.0, "metric": "hit_rate", "recomputed": 0.4318474619943314, "status": "MATCH", "units": "fraction"}, {"claim_path": "brier_model", "claimed": 0.19031744308009957, "claimed_raw": 0.19031744308009957, "diff": 0.0, "metric": "brier_model", "recomputed": 0.19031744308009957, "status": "MATCH", "units": "fraction"}, {"claim_path": "roi_post_fee", "claimed": -0.06797239507738168, "claimed_raw": -0.06797239507738168, "diff": 0.0, "metric": "roi_post_fee", "recomputed": -0.06797239507738168, "status": "MATCH", "units": "fraction"}, {"claim_path": "log_loss", "claimed": 0.5681668273282877, "claimed_raw": 0.5681668273282877, "diff": 0.0, "metric": "log_loss", "recomputed": 0.5681668273282877, "status": "MATCH", "units": "fraction"}], "n_recomputed": 3881, "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"], "result": "REPRO_OK_NO_EDGE", "split": {"checks": ["dates parseable (2026-12-03 .. 2026-12-25)"], "status": "CLEAN"}, "tol": 0.01} (primary F3 panel = main-line YES real-ask rows across tpm/pts/reb, 17 ET dates); temp prediction dumps deleted.
- Hard guardrails: translated_main_fair used=0; real-vig consensus_main only; ET slate_date joins; Nov 28-29 excluded; real asks spread<=0.05; exact ceil taker fees; DNP excluded; H29 RFQ cut 1.0854 combo diagnostic; B=2000 gid/date bootstrap; BH+Holm; zero SQLite; zero live wiring/API/secrets/bets.
- Script/JSON/MD: `fbq636_nba_pnr_handler_vs_roller_drop_switch_split_props.py`, `fbq636_nba_pnr_handler_vs_roller_drop_switch_split_props.json`, `fbq636_nba_pnr_handler_vs_roller_drop_switch_split_props.md`.
