# FBQ-909: NCAAB Kalshi vs Sharp-Book Divergence at Fixed Minutes-to-Tip (Late-Info Venue)

Research only. Read-only derived parquets/json and quote_time_log parquet (no SQLite opened). No bets, RFQs or trading APIs. No git commit/push. Generated: 2026-12-29T01:16:53Z

## Verdict: **INCONCLUSIVE**

**Strongest counterargument first.** FBQ-848 found thin-vs-liquid divergence NO EDGE; sparse book snapshots every ~30 min and strict 5-min alignment leave only 3 ET dates / 346 rows, so stale or mis-timed book rows could not support a real edge; results confirm no sustained OOS divergence edge and no calibration win over Kalshi mid/B1 close.

**Confidence:** moderate. Fixed-split training window 2026-12-03..2026-12-10 has ZERO NCAAB book/sharp rows (book snapshots start 2026-12-14T21:55Z; sharp close alts 2026-12-15). Strict 5-min alignment leaves 3 ET dates (12-17..19), 346 graded rows and ZERO sharp_event_odds rows (min alignment distance 12.6 min), so the EDGE gate (>=50 bets over >=15 ET dates, CI lower>0, BH+Holm, beats B1_market_close and Kalshi mid on Brier/log-loss) is structurally unreachable. Sensitivity 10-min panel (7 ET dates, 4,450 rows) and 15-min sharp panel show no positive fee-adjusted ROI cell passing multiplicity and no model calibration win over Kalshi mid or B1 close.

## 1. Data audit and fixed split

- Kalshi NCAAB pregame paired rows: 600,555 rows, 24,655 tickers, 454 snapshots, ET dates 2026-12-03..2026-12-23; train-window (<=12-10) rows 276,222, events 307.
- Book snapshots NCAAB: 103,058 de-vig fair rows, 383 events, Pinnacle fair rows 23,150; UTC/ET span 2026-12-14..2026-12-23 (ET); zero rows in fixed train 12-03..12-10: True.
- Sharp close alt lines: 54,070 de-vig fair rows, books ['betmgm', 'betrivers', 'bovada', 'draftkings', 'fanduel', 'williamhill_us'], Pinnacle rows 0, n_books>=3 rows 26,612; min aligned distance to Kalshi snapshot = 12.65 min -> 0 rows within 5 or 10 min.
- Event matching: 283 Kalshi events matched to book events (8 ET dates, 12-14..12-23); book->cbb games 369/383. Grading: results.jsonl finalized yes/no primary, cbb fallback; agreement 4886/4953 (0.9865) on overlapping tickers.
- F3 audit (CoS-064): NCAAB pregame quote_time_log 1,278,036 rows / 26,915 tickers / 22 ET dates / 737 games; settled overlap (all sports) 33,724 tickers / 23 ET dates; F3 gate pass = True.
- Fixed split: train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-29; zero game overlap; no Nov 28-29 rows. Train window has zero book/sharp rows, so X could NOT be fitted on train; X grid {1,2,3,4,5}c was predeclared (X=2c primary) without fitting. Primary 5-min panel: 342 rows, ET dates ['2026-12-17', '2026-12-18', '2026-12-19']; 10-min sensitivity: 4423 rows, ET dates ['2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-22', '2026-12-23']; 15-min sharp sensitivity: 343 rows, ET dates ['2026-12-16', '2026-12-17', '2026-12-21', '2026-12-22', '2026-12-23'].

## 2. Divergence ROI grid (real Kalshi asks, exact taker fee, spread <= 0.05)

Rule: div = fair_yes - mid_yes; if |div| >= X buy YES (div>0) at yes_ask else NO at no_ask; fee = ceil(0.07*p*(1-p)*100)/100; ROI = sum(hit-ask-fee)/sum(ask); CIs cluster-bootstrap by game and ET date; p_used = max(date-cluster, game-cluster t p); price-matched placebo permutes fair_yes by game within ET-date x market blocks (200 perms); stale exclusion removes rows whose Kalshi quote equals previous snapshot and keeps tol <= half window.

| cell | n | dates | games | hit | avg ask | ROI pre | ROI post | CI game | CI date | p_used | q_BH | Holm | placebo ROI | p_perm | stale-excl n / ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| roi_primary_5min_book_cons2_x1c_all | 179 | 3 | 56 | 0.363 | 0.332 | 0.0932 | 0.0424 | [-0.2175, 0.3119] | [-0.1908, 0.4407] | 0.0303 | 0.2877 | 1.0000 | 0.0161 | 0.2886 | 15 / -0.5332 |
| roi_primary_5min_book_cons2_x1c_moneyline | 116 | 3 | 42 | 0.198 | 0.248 | -0.2006 | -0.2617 | [-0.7372, 0.1559] | [-0.3101, -0.1075] | 0.0249 | 0.2628 | 1.0000 | -0.2016 | 0.7363 | 8 / -0.6318 |
| roi_primary_5min_book_cons2_x1c_spread | 31 | 3 | 19 | 0.548 | 0.485 | 0.1303 | 0.0891 | [-0.4100, 0.5596] | [-1.0388, 0.6387] | 0.7329 | 0.9443 | 1.0000 | 0.0171 | 0.2040 | 4 / -1.0402 |
| roi_primary_5min_book_cons2_x1c_total | 32 | 3 | 25 | 0.781 | 0.489 | 0.5974 | 0.5565 | [0.2095, 0.8716] | [0.4600, 0.6599] | 0.0033 | 0.0782 | 0.3031 | 0.5494 | 0.3731 | 3 / 0.3020 |
| roi_primary_5min_book_cons2_x2c_all | 63 | 3 | 31 | 0.270 | 0.276 | -0.0224 | -0.0782 | [-0.4494, 0.3154] | [-0.2589, 0.3822] | 0.0550 | 0.3653 | 1.0000 | -0.0539 | 0.6617 | 4 / -1.0457 |
| roi_primary_5min_book_cons2_x2c_moneyline | 41 | 3 | 15 | 0.098 | 0.168 | -0.4178 | -0.4949 | [-1.1776, 0.1422] | [-1.3846, -0.3575] | 0.0436 | 0.3453 | 1.0000 | -0.4943 | 0.5721 | 2 / -1.0536 |
| roi_primary_5min_book_cons2_x2c_spread | 10 | 2 | 8 | 0.400 | 0.475 | -0.1579 | -0.2000 | [-0.8313, 0.5972] | [-1.0422, 0.6387] | 0.8516 | 0.9551 | 1.0000 | -0.1538 | 0.6169 | 1 / -1.0417 |
| roi_primary_5min_book_cons2_x2c_total | 12 | 3 | 12 | 0.750 | 0.481 | 0.5598 | 0.5182 | [-0.0017, 1.0242] | [-0.0103, 0.7063] | 0.0844 | 0.4716 | 1.0000 | 0.4792 | 0.3383 | 1 / -1.0408 |
| roi_primary_5min_book_cons2_x3c_all | 26 | 3 | 12 | 0.269 | 0.304 | -0.1150 | -0.1681 | [-0.8979, 0.3811] | [-0.2040, -0.0505] | 0.0569 | 0.3653 | 1.0000 | -0.2042 | 0.3184 | 2 / -1.0444 |
| roi_primary_5min_book_cons2_x3c_moneyline | 20 | 3 | 6 | 0.200 | 0.252 | -0.2048 | -0.2644 | [-1.2170, 0.4641] | [-2.0000, -0.2435] | 0.1129 | 0.5959 | 1.0000 | -0.3504 | 0.3731 | 1 / -1.0488 |
| roi_primary_5min_book_cons2_x3c_spread | 1 | 1 | 1 | 1.000 | 0.480 | 1.0833 | 1.0417 | [NA, NA] | [NA, NA] | NA | nan | nan | 1.0417 | 1.0000 | 0 / NA |
| roi_primary_5min_book_cons2_x3c_total | 5 | 3 | 5 | 0.400 | 0.480 | -0.1667 | -0.2083 | [-1.0422, 0.6250] | [-1.0408, 0.0105] | 0.6899 | 0.9231 | 1.0000 | -0.2083 | 1.0000 | 1 / -1.0408 |
| roi_primary_5min_book_cons2_x4c_all | 17 | 3 | 7 | 0.294 | 0.328 | -0.1023 | -0.1526 | [-1.0833, 0.4952] | [-2.0000, -0.0505] | 0.2027 | 0.7458 | 1.0000 | -0.4686 | 0.0050 | 2 / -1.0444 |
| roi_primary_5min_book_cons2_x4c_moneyline | 15 | 3 | 5 | 0.267 | 0.307 | -0.1304 | -0.1826 | [-1.3051, 0.4923] | [-2.0000, -0.1586] | 0.2378 | 0.7458 | 1.0000 | -0.6519 | 0.0050 | 1 / -1.0488 |
| roi_primary_5min_book_cons2_x4c_spread | 1 | 1 | 1 | 1.000 | 0.480 | 1.0833 | 1.0417 | [NA, NA] | [NA, NA] | NA | nan | nan | 1.0417 | 1.0000 | 0 / NA |
| roi_primary_5min_book_cons2_x4c_total | 1 | 1 | 1 | 0.000 | 0.490 | -1.0000 | -1.0408 | [NA, NA] | [NA, NA] | NA | nan | nan | -1.0408 | 1.0000 | 1 / -1.0408 |
| roi_primary_5min_book_cons2_x5c_all | 14 | 3 | 4 | 0.286 | 0.304 | -0.0610 | -0.1127 | [-2.0000, 0.5181] | [-2.0000, -0.0857] | 0.2628 | 0.7458 | 1.0000 | -0.3656 | 0.0050 | 1 / -1.0488 |
| roi_primary_5min_book_cons2_x5c_moneyline | 14 | 3 | 4 | 0.286 | 0.304 | -0.0610 | -0.1127 | [-2.0000, 0.5181] | [-2.0000, -0.0857] | 0.2628 | 0.7458 | 1.0000 | -0.3656 | 0.0050 | 1 / -1.0488 |
| roi_primary_5min_book_cons3_x2c_all | 49 | 3 | 25 | 0.265 | 0.281 | -0.0546 | -0.1091 | [-0.5709, 0.3143] | [-0.2962, 0.4069] | 0.0378 | 0.3262 | 1.0000 | -0.1526 | 0.3632 | 3 / -1.0481 |
| roi_primary_5min_book_pin_x2c_all | 12 | 1 | 3 | 0.000 | 0.233 | -1.0000 | -1.0714 | [-1.0952, -1.0541] | [NA, NA] | 0.0001 | 0.0122 | 0.0122 | -0.5300 | 1.0000 | 2 / -1.0833 |
| roi_sens_10min_book_cons2_x1c_all | 2417 | 7 | 242 | 0.282 | 0.289 | -0.0252 | -0.0810 | [-0.1881, 0.0259] | [-0.1337, 0.0003] | 0.0018 | 0.0575 | 0.1690 | -0.0638 | 0.7463 | 35 / -0.1314 |
| roi_sens_10min_book_cons2_x1c_moneyline | 1540 | 7 | 220 | 0.145 | 0.181 | -0.2004 | -0.2778 | [-0.4737, -0.0524] | [-0.3895, -0.1047] | 0.0008 | 0.0359 | 0.0711 | -0.1608 | 1.0000 | 15 / -0.5045 |
| roi_sens_10min_book_cons2_x1c_spread | 449 | 7 | 155 | 0.530 | 0.478 | 0.1094 | 0.0678 | [-0.0970, 0.2393] | [-0.0469, 0.1600] | 0.5632 | 0.8918 | 1.0000 | 0.0321 | 0.1791 | 6 / -1.0405 |
| roi_sens_10min_book_cons2_x1c_total | 428 | 7 | 162 | 0.514 | 0.479 | 0.0723 | 0.0307 | [-0.1245, 0.1863] | [-0.0480, 0.1230] | 0.7993 | 0.9551 | 1.0000 | 0.0217 | 0.3930 | 14 / 0.5627 |
| roi_sens_10min_book_cons2_x2c_all | 1049 | 7 | 196 | 0.234 | 0.247 | -0.0561 | -0.1172 | [-0.2620, 0.0214] | [-0.2701, 0.0605] | 0.0154 | 0.1828 | 1.0000 | -0.0798 | 0.8905 | 14 / -0.0545 |
| roi_sens_10min_book_cons2_x2c_moneyline | 666 | 7 | 127 | 0.083 | 0.123 | -0.3307 | -0.4317 | [-0.7126, -0.1347] | [-0.8738, -0.0874] | 0.0144 | 0.1828 | 1.0000 | -0.2110 | 1.0000 | 4 / -1.0560 |
| roi_sens_10min_book_cons2_x2c_spread | 188 | 7 | 101 | 0.527 | 0.462 | 0.1406 | 0.0979 | [-0.1180, 0.3325] | [-0.0191, 0.3158] | 0.6438 | 0.9231 | 1.0000 | 0.0747 | 0.2687 | 2 / -1.0421 |
| roi_sens_10min_book_cons2_x2c_total | 195 | 7 | 104 | 0.467 | 0.465 | 0.0047 | -0.0379 | [-0.2447, 0.1771] | [-0.2144, 0.1714] | 0.6807 | 0.9231 | 1.0000 | -0.0541 | 0.2886 | 8 / 0.5130 |
| roi_sens_10min_book_cons2_x3c_all | 357 | 7 | 111 | 0.199 | 0.252 | -0.2104 | -0.2717 | [-0.4978, -0.0385] | [-0.4487, -0.0337] | 0.5283 | 0.8703 | 1.0000 | -0.1761 | 0.9552 | 6 / -0.6535 |
| roi_sens_10min_book_cons2_x3c_moneyline | 229 | 6 | 53 | 0.079 | 0.151 | -0.4810 | -0.5689 | [-1.0053, -0.0607] | [-1.1729, -0.4489] | 0.6026 | 0.9231 | 1.0000 | -0.3116 | 1.0000 | 3 / -1.0546 |
| roi_sens_10min_book_cons2_x3c_spread | 47 | 5 | 30 | 0.511 | 0.415 | 0.2289 | 0.1838 | [-0.2283, 0.5605] | [-0.1436, 0.6165] | 0.9868 | 0.9868 | 1.0000 | 0.1390 | 0.2388 | 0 / NA |
| roi_sens_10min_book_cons2_x3c_total | 81 | 7 | 57 | 0.358 | 0.441 | -0.1879 | -0.2321 | [-0.5100, 0.0366] | [-0.5513, 0.2846] | 0.3341 | 0.7458 | 1.0000 | -0.1998 | 0.7910 | 3 / -0.3472 |
| roi_sens_10min_book_cons2_x4c_all | 178 | 6 | 49 | 0.191 | 0.232 | -0.1769 | -0.2414 | [-0.5867, 0.1662] | [-0.3365, 0.2021] | 0.9578 | 0.9854 | 1.0000 | -0.2182 | 0.6667 | 3 / -1.0484 |
| roi_sens_10min_book_cons2_x4c_moneyline | 121 | 4 | 19 | 0.116 | 0.164 | -0.2926 | -0.3744 | [-1.1415, 0.6524] | [-2.0000, 1.5802] | 0.8947 | 0.9551 | 1.0000 | -0.3521 | 0.5572 | 2 / -1.0533 |
| roi_sens_10min_book_cons2_x4c_spread | 19 | 4 | 12 | 0.210 | 0.331 | -0.3631 | -0.4140 | [-1.0435, 0.1332] | [-0.7337, 0.1337] | 0.0703 | 0.4175 | 1.0000 | -0.4343 | 0.7463 | 0 / NA |
| roi_sens_10min_book_cons2_x4c_total | 38 | 6 | 27 | 0.421 | 0.401 | 0.0499 | 0.0026 | [-0.4381, 0.5624] | [-0.3422, 0.5900] | 0.7597 | 0.9443 | 1.0000 | 0.0158 | 0.6716 | 1 / -1.0408 |
| roi_sens_10min_book_cons2_x5c_all | 146 | 5 | 26 | 0.144 | 0.202 | -0.2877 | -0.3582 | [-0.8759, 0.1769] | [-0.4365, -0.0859] | 0.9315 | 0.9724 | 1.0000 | -0.4745 | 0.1891 | 1 / -1.0488 |
| roi_sens_10min_book_cons2_x5c_moneyline | 112 | 4 | 14 | 0.125 | 0.167 | -0.2513 | -0.3316 | [-1.1450, 0.8671] | [-2.0000, 2.5833] | 0.8564 | 0.9551 | 1.0000 | -0.4534 | 0.3483 | 1 / -1.0488 |
| roi_sens_10min_book_cons2_x5c_spread | 11 | 3 | 6 | 0.091 | 0.228 | -0.6016 | -0.6653 | [-1.1148, 0.1051] | [-1.0449, -0.2174] | 0.0142 | 0.1828 | 1.0000 | -0.9398 | 0.3234 | 0 / NA |
| roi_sens_10min_book_cons2_x5c_total | 23 | 5 | 13 | 0.261 | 0.360 | -0.2745 | -0.3253 | [-0.7869, 0.4289] | [-0.7823, 0.7181] | 0.3523 | 0.7458 | 1.0000 | -0.3748 | 0.2935 | 0 / NA |
| roi_sens_10min_book_cons3_x2c_all | 858 | 7 | 176 | 0.212 | 0.221 | -0.0413 | -0.1071 | [-0.3005, 0.0581] | [-0.2568, 0.0856] | 0.0085 | 0.1609 | 0.7706 | -0.0541 | 0.9403 | 11 / 0.1865 |
| roi_sens_10min_book_pin_x2c_all | 106 | 6 | 38 | 0.236 | 0.265 | -0.1113 | -0.1717 | [-0.5645, 0.3533] | [-0.7157, 1.2133] | 0.6323 | 0.9231 | 1.0000 | 0.0095 | 1.0000 | 2 / -1.0833 |
| roi_sharp_15min_sharp_cons2_x1c_all | 167 | 5 | 16 | 0.353 | 0.333 | 0.0600 | 0.0034 | [-0.3239, 0.3207] | [-0.3015, 0.2652] | 0.9201 | 0.9712 | 1.0000 | -0.1279 | 0.0199 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x1c_spread | 92 | 5 | 16 | 0.283 | 0.304 | -0.0694 | -0.1285 | [-0.4928, 0.2509] | [-0.3959, 0.2699] | 0.7873 | 0.9551 | 1.0000 | 0.0248 | 0.9851 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x1c_total | 75 | 5 | 16 | 0.440 | 0.370 | 0.1905 | 0.1364 | [-0.3739, 0.6054] | [-0.4031, 0.4997] | 0.6310 | 0.9231 | 1.0000 | -0.2883 | 0.0050 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x2c_all | 82 | 5 | 16 | 0.268 | 0.284 | -0.0570 | -0.1192 | [-0.4994, 0.3137] | [-0.2916, 0.0582] | 0.8901 | 0.9551 | 1.0000 | -0.0415 | 0.7612 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x2c_spread | 59 | 5 | 16 | 0.254 | 0.264 | -0.0366 | -0.1002 | [-0.5787, 0.5016] | [-0.3106, 0.1424] | 0.9849 | 0.9868 | 1.0000 | -0.0001 | 0.7612 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x2c_total | 23 | 5 | 12 | 0.304 | 0.337 | -0.0979 | -0.1572 | [-0.9029, 0.5791] | [-0.6314, 0.1605] | 0.7070 | 0.9329 | 1.0000 | -0.1275 | 0.5572 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x3c_all | 32 | 4 | 14 | 0.250 | 0.215 | 0.1628 | 0.0901 | [-0.6811, 1.3331] | [-0.5056, 1.0097] | 0.5819 | 0.9062 | 1.0000 | 0.3047 | 0.9552 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x3c_spread | 28 | 4 | 14 | 0.214 | 0.208 | 0.0292 | -0.0429 | [-0.7740, 1.1519] | [-0.4921, 0.8038] | 0.6565 | 0.9231 | 1.0000 | 0.2206 | 0.9602 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x3c_total | 4 | 4 | 4 | 0.500 | 0.263 | 0.9048 | 0.8286 | [-1.0816, 2.5000] | [-1.0816, 2.5000] | 0.5329 | 0.8703 | 1.0000 | 0.8286 | 1.0000 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x4c_all | 12 | 4 | 6 | 0.083 | 0.224 | -0.6282 | -0.6952 | [-1.0761, 0.8471] | [-1.0802, 0.0256] | 0.3390 | 0.7458 | 1.0000 | -0.7171 | 0.6617 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x4c_spread | 12 | 4 | 6 | 0.083 | 0.224 | -0.6282 | -0.6952 | [-1.0761, 0.8471] | [-1.0802, 0.0256] | 0.3390 | 0.7458 | 1.0000 | -0.7171 | 0.6617 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x5c_all | 2 | 1 | 1 | 0.000 | 0.185 | -1.0000 | -1.0811 | [NA, NA] | [NA, NA] | NA | nan | nan | -1.0811 | 1.0000 | 0 / NA |
| roi_sharp_15min_sharp_cons2_x5c_spread | 2 | 1 | 1 | 0.000 | 0.185 | -1.0000 | -1.0811 | [NA, NA] | [NA, NA] | NA | nan | nan | -1.0811 | 1.0000 | 0 / NA |
| roi_sharp_15min_sharp_cons3_x2c_all | 52 | 5 | 15 | 0.308 | 0.334 | -0.0789 | -0.1387 | [-0.4938, 0.2835] | [-0.3401, -0.0060] | 0.4702 | 0.7977 | 1.0000 | -0.0891 | 0.7214 | 0 / NA |

**Predeclared primary cell** (roi_primary_5min_book_cons2_x2c_all): n=63 bets over 3 ET dates, ROI pre-fee -0.0224, ROI post-fee -0.0782, game-cluster 95% CI [-0.4493997827331238, 0.3153993271036027], date-cluster 95% CI [-0.2588996763754048, 0.38218390804597696], p_used 0.05495380291497647.

**10-min sensitivity cell** (roi_sens_10min_book_cons2_x2c_all): n=1049 bets over 7 ET dates, ROI pre-fee -0.0561, ROI post-fee -0.1172, game-cluster 95% CI [-0.26200372608852335, 0.02141227503063091], date-cluster 95% CI [-0.27013074527492686, 0.06046415217011895], p_used 0.015396647481484414.

## 3. Brier / log-loss calibration vs Kalshi mid and B1_market_close

Model = de-vigged book consensus fair (n_books>=3) and WF blend logistic(logit mid + logit fair); B1_market_close = book consensus fair at last pregame book snapshot; Kalshi close mid = last pregame Kalshi mid. Delta = model loss - baseline loss (negative = model better). BH/Holm across all cells.

| cell | n | dates | model loss | baseline loss | delta | CI game | p_used | q_BH | Holm |
|---|---|---|---|---|---|---|---|---|---|
| cal_primary_5min_cons3_fair_vs_mid_brier | 532 | 3 | 0.18709 | 0.18535 | 0.001741 | [-0.005579261368869592, 0.010267917892316136] | 0.6744160727502739 | 0.9231461865379911 | 1.0 |
| cal_primary_5min_cons3_fair_vs_mid_brier_vs_kalshi_close_mid | 532 | 3 | 0.18709 | 0.18784 | -0.000758 | [-0.009408202635264646, 0.009182662528925432] | 0.8687547186059521 | 0.9550586080956343 | 1.0 |
| cal_primary_5min_cons3_fair_vs_mid_brier_vs_B1_market_close | 532 | 3 | 0.18709 | None | -0.004055 | [-0.008253054906452334, -0.0007401370073606193] | 0.3599821235084713 | 0.7458061062037713 | 1.0 |
| cal_primary_5min_cons3_fair_vs_mid_logloss | 532 | 3 | 0.54061 | 0.53511 | 0.0055 | [-0.011722236664557968, 0.02365729003768522] | 0.5405046099111244 | 0.8703040329077426 | 1.0 |
| cal_primary_5min_cons3_fair_vs_mid_logloss_vs_kalshi_close_mid | 532 | 3 | 0.54061 | 0.54018 | 0.000433 | [-0.017558989362496565, 0.021092690316588766] | 0.9646275003462391 | 0.9853721777730399 | 1.0 |
| cal_primary_5min_cons3_fair_vs_mid_logloss_vs_B1_market_close | 532 | 3 | 0.54061 | None | -0.008271 | [-0.017682073854559204, -0.00031169711879428284] | 0.364142022883231 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_cons3_fair_vs_mid_brier | 6476 | 7 | 0.18731 | 0.18482 | 0.002499 | [3.355973905322568e-05, 0.005671624721398395] | 0.12357164566624695 | 0.6178582283312347 | 1.0 |
| cal_sens_10min_cons3_fair_vs_mid_brier_vs_kalshi_close_mid | 6476 | 7 | 0.18731 | 0.18563 | 0.001685 | [-0.0016228921859723652, 0.005341077251896368] | 0.3830825809652848 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_cons3_fair_vs_mid_brier_vs_B1_market_close | 6476 | 7 | 0.18731 | None | -0.000444 | [-0.002002688066815576, 0.0010547139273064607] | 0.6195739333681821 | 0.9231461865379911 | 1.0 |
| cal_sens_10min_cons3_fair_vs_mid_logloss | 6476 | 7 | 0.54241 | 0.53538 | 0.007029 | [0.0006999200783780191, 0.014729187472932692] | 0.057678683110389185 | 0.3652983263657982 | 1.0 |
| cal_sens_10min_cons3_fair_vs_mid_logloss_vs_kalshi_close_mid | 6476 | 7 | 0.54241 | 0.53699 | 0.005421 | [-0.0019144505876416925, 0.014118655401396608] | 0.20400744052410927 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_cons3_fair_vs_mid_logloss_vs_B1_market_close | 6476 | 7 | 0.54241 | None | -0.000736 | [-0.004169546826897504, 0.0027922308684859027] | 0.6753307808015584 | 0.9231461865379911 | 1.0 |
| cal_sharp_15min_fair_vs_mid_brier | 686 | 5 | 0.19754 | 0.19808 | -0.000535 | [-0.0036493687306452765, 0.002872407915327132] | 0.7610470655819442 | 0.944345088414871 | 1.0 |
| cal_sharp_15min_fair_vs_mid_brier_vs_kalshi_close_mid | 116 | 5 | 0.23926 | 0.23967 | -0.000412 | [-0.003966208103813522, 0.004073729930305673] | 0.8536562264650667 | 0.9550586080956343 | 1.0 |
| cal_sharp_15min_fair_vs_mid_brier_vs_B1_market_close | 116 | 5 | 0.23926 | None | -0.010223 | [-0.02097737115363531, -9.958440909563904e-05] | 0.20029775199460761 | 0.7458061062037713 | 1.0 |
| cal_sharp_15min_fair_vs_mid_logloss | 686 | 5 | 0.58023 | 0.58179 | -0.001561 | [-0.011188374023764226, 0.00870421070874022] | 0.7654165453467902 | 0.944345088414871 | 1.0 |
| cal_sharp_15min_fair_vs_mid_logloss_vs_kalshi_close_mid | 116 | 5 | 0.6714 | 0.67221 | -0.000812 | [-0.007949904024479598, 0.00825800097676309] | 0.8568986894992224 | 0.9550586080956343 | 1.0 |
| cal_sharp_15min_fair_vs_mid_logloss_vs_B1_market_close | 116 | 5 | 0.6714 | None | -0.020734 | [-0.04250436435154306, -0.00030650763066959036] | 0.20035550883332945 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_wf_blend_vs_mid_brier | 6356 | 6 | 0.18539 | 0.1849 | 0.00049 | [-0.0023643592165035784, 0.003971598530241281] | 0.7619041965630954 | 0.944345088414871 | 1.0 |
| cal_sens_10min_wf_blend_vs_fair_brier | 6356 | 6 | 0.18539 | 0.18748 | -0.002086 | [-0.005744848333265717, 0.0020290927596498753] | 0.316556836879867 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_wf_blend_vs_B1_close_fair_brier | 6356 | 6 | 0.18539 | 0.18793 | -0.002531 | [-0.00659013367781831, 0.0020104687106537004] | 0.27529704995107895 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_wf_blend_vs_kalshi_close_mid_brier | 6356 | 6 | 0.18539 | 0.18576 | -0.000368 | [-0.0036117970269266297, 0.0035315228940371677] | 0.8465749229509077 | 0.9550586080956343 | 1.0 |
| cal_sens_10min_wf_blend_vs_mid_logloss | 6356 | 6 | 0.53673 | 0.53586 | 0.000872 | [-0.007832211978594926, 0.011720323393350668] | 0.8667153403351999 | 0.9550586080956343 | 1.0 |
| cal_sens_10min_wf_blend_vs_fair_logloss | 6356 | 6 | 0.53673 | 0.543 | -0.00627 | [-0.01829562268224777, 0.0067558557498369224] | 0.368697429933503 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_wf_blend_vs_B1_close_fair_logloss | 6356 | 6 | 0.53673 | 0.54373 | -0.007001 | [-0.019230644261292486, 0.006516248734945516] | 0.3446801782534789 | 0.7458061062037713 | 1.0 |
| cal_sens_10min_wf_blend_vs_kalshi_close_mid_logloss | 6356 | 6 | 0.53673 | 0.53755 | -0.000822 | [-0.010179103072706775, 0.00963414750305757] | 0.8831938717241021 | 0.9550586080956343 | 1.0 |

## 4. New candidate features and strict walk-forward OOS test

All features are causal (only games strictly before each book event's cbb game start; quote features from same snapshot / previous snapshot) and tested on the 10-min sensitivity panel (spread<=0.05, n_books>=3) with expanding walk-forward by ET date (test dates 2026-12-18, 2026-12-19, 2026-12-21, 2026-12-22, 2026-12-23). Base = logistic(logit mid + logit fair); plus = base + standardized feature. Delta = base loss - plus loss (positive = feature improves). Placebo permutes feature across games within date.

| feature | description | metric | n | delta | CI game | p_used | q_BH | Holm | placebo delta | p_perm |
|---|---|---|---|---|---|---|---|---|---|---|
| rest_days_diff | backed team rest days minus opponent rest days (schedule/fatigue, data/cbb/games.parquet) | brier | 5808 | -0.0 | [-7.356884828185859e-16, 4.0368216648076307e-17] | 0.3934342949683119 | 0.7458061062037713 | 1.0 | -0.0 | 0.8689 |
| rest_days_diff | backed team rest days minus opponent rest days (schedule/fatigue, data/cbb/games.parquet) | logloss | 5808 | -0.0 | [-1.4063903124458533e-15, 2.2626182602773013e-16] | 0.4202855723798165 | 0.7458061062037713 | 1.0 | -0.0 | 0.8689 |
| b2b_diff | backed team back-to-back indicator minus opponent (schedule/fatigue) | brier | 5808 | -0.0 | [-6.576167909245088e-16, 3.629722679938556e-17] | 0.39718704052490195 | 0.7458061062037713 | 1.0 | -0.0 | 0.1967 |
| b2b_diff | backed team back-to-back indicator minus opponent (schedule/fatigue) | logloss | 5808 | -0.0 | [-1.2441605941084327e-15, 2.130536397729819e-16] | 0.43037325090849343 | 0.7458061062037713 | 1.0 | -0.0 | 0.0492 |
| pace5_diff | backed minus opponent trailing-5 mean possessions (schedule/tempo) | brier | 5808 | -0.0 | [-6.925292758141691e-16, 3.8636808609823496e-17] | 0.39741454134160115 | 0.7458061062037713 | 1.0 | -0.0 | 0.3443 |
| pace5_diff | backed minus opponent trailing-5 mean possessions (schedule/tempo) | logloss | 5808 | -0.0 | [-1.3116140819544195e-15, 2.234485126678067e-16] | 0.4294025371288477 | 0.7458061062037713 | 1.0 | -0.0 | 0.3607 |
| form5_diff | backed minus opponent trailing-5 mean point margin (form/opportunity quality) | brier | 5808 | -0.0 | [-6.62310846676382e-16, 3.600907997101157e-17] | 0.3937531560756397 | 0.7458061062037713 | 1.0 | -0.0 | 0.2131 |
| form5_diff | backed minus opponent trailing-5 mean point margin (form/opportunity quality) | logloss | 5808 | -0.0 | [-1.2588560729883e-15, 2.089573555455199e-16] | 0.4271869631297191 | 0.7458061062037713 | 1.0 | -0.0 | 0.1967 |
| disp_std | cross-book fair dispersion (std of de-vigged fair across books at snapshot; market microstructure) | brier | 5808 | -0.0 | [-7.284664527345265e-16, 4.2135249900140536e-17] | 0.39846152914048044 | 0.7458061062037713 | 1.0 | -0.0 | 0.6557 |
| disp_std | cross-book fair dispersion (std of de-vigged fair across books at snapshot; market microstructure) | logloss | 5808 | -0.0 | [-1.3836460280371794e-15, 2.3579749730111235e-16] | 0.42700638467136515 | 0.7458061062037713 | 1.0 | -0.0 | 0.7049 |
| overround | median book overround across books at snapshot (market microstructure) | brier | 5808 | -0.0 | [-7.102767225469321e-16, 4.093098998936086e-17] | 0.4011600322662883 | 0.7458061062037713 | 1.0 | -0.0 | 0.3934 |
| overround | median book overround across books at snapshot (market microstructure) | logloss | 5808 | -0.0 | [-1.3504163232598169e-15, 2.3679177235139406e-16] | 0.4317824825390255 | 0.7458061062037713 | 1.0 | -0.0 | 0.3934 |
| depth_imb | Kalshi YES quote size imbalance (yes_ask_size - yes_bid_size)/(sum), quote_time_log | brier | 5808 | -0.0 | [-6.849908853008521e-16, 3.760062917453002e-17] | 0.39802018270046324 | 0.7458061062037713 | 1.0 | -0.0 | 0.3443 |
| depth_imb | Kalshi YES quote size imbalance (yes_ask_size - yes_bid_size)/(sum), quote_time_log | logloss | 5808 | -0.0 | [-1.2993636931692584e-15, 2.2175119880981467e-16] | 0.4286432268583844 | 0.7458061062037713 | 1.0 | -0.0 | 0.3443 |
| kalshi_quote_stale | Kalshi quote identical to previous snapshot (market microstructure/staleness) | brier | 5808 | -0.0 | [-7.14273859390171e-16, 3.876962305271267e-17] | 0.3968489016855357 | 0.7458061062037713 | 1.0 | -0.0 | 0.5574 |
| kalshi_quote_stale | Kalshi quote identical to previous snapshot (market microstructure/staleness) | logloss | 5808 | -0.0 | [-1.36509596031066e-15, 2.2815946873069583e-16] | 0.4229334833790078 | 0.7458061062037713 | 1.0 | -0.0 | 0.6721 |
| log_volume | log1p Kalshi volume at snapshot (market microstructure/liquidity) | brier | 5808 | -0.0 | [-7.15335113355656e-16, 3.821579416012274e-17] | 0.39546906935974546 | 0.7458061062037713 | 1.0 | -0.0 | 0.541 |
| log_volume | log1p Kalshi volume at snapshot (market microstructure/liquidity) | logloss | 5808 | -0.0 | [-1.3565463561674394e-15, 2.303848169130275e-16] | 0.4258893261010889 | 0.7458061062037713 | 1.0 | -0.0 | 0.5246 |

## 5. Multiplicity ledger and gate

- Total cells in multiplicity ledger: 100 (ROI 56, calibration 26, feature 18); BH/Holm significant: 1; ROI positive+sig: 0; feature sig: 0; calibration sig: 0.
- Gate checks: {"primary_cell": "roi_primary_5min_book_cons2_x2c_all", "roi_positive": false, "ci_game_lo_positive": false, "ci_date_lo_positive": false, "n_ge_50": true, "dates_ge_15": false, "bh_q_le_05": false, "p_holm_le_05": false, "all": false, "beats_B1_market_close_brier": false, "beats_kalshi_mid_brier": false, "beats_B1_market_close_logloss": false, "beats_kalshi_mid_logloss": false}.
- EDGE gate requires: OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower > 0, BH q <= 0.05 and Holm, n >= 50 over >= 15 ET dates, and model beats both B1_market_close and Kalshi mid on Brier/log-loss. Gate not reached (see checks).
- Verdict: **INCONCLUSIVE**. Fixed-split training window 2026-12-03..2026-12-10 has ZERO NCAAB book/sharp rows (book snapshots start 2026-12-14T21:55Z; sharp close alts 2026-12-15). Strict 5-min alignment leaves 3 ET dates (12-17..19), 346 graded rows and ZERO sharp_event_odds rows (min alignment distance 12.6 min), so the EDGE gate (>=50 bets over >=15 ET dates, CI lower>0, BH+Holm, beats B1_market_close and Kalshi mid on Brier/log-loss) is structurally unreachable. Sensitivity 10-min panel (7 ET dates, 4,450 rows) and 15-min sharp panel show no positive fee-adjusted ROI cell passing multiplicity and no model calibration win over Kalshi mid or B1 close.

## 6. Verification, guardrails and next branches

- frozen_evaluator (frozen_evaluator/1.0.1): {"primary_5min": {"n": 50, "hit_rate": 0.3, "brier": 0.14062902002898406, "log_loss": 0.4117434127597192, "brier_model": 0.14062902002898406, "brier_market": 0.130062, "brier_skill_vs_market": -0.08124602135123293, "roi_pre_fee": -0.41655811260674475, "roi_post_fee": -0.4455028631502992, "roi_post_fee_boot95_cluster": [-0.7175740363827809, -0.11477282749234848], "p_value_roi_post_fee_le0": 0.9950083194675541, "cluster_col": "game_id", "n_clusters": 26}, "sens_10min": {"n": 817, "hit_rate": 0.25458996328029376, "brier": 0.15178960555861454, "log_loss": 0.44958575055731775, "brier_model": 0.15178960555861454, "brier_market": 0.1403673194614443, "brier_skill_vs_market": -0.08137425535370202, "roi_pre_fee": -0.1791384161615565, "roi_post_fee": -0.22156638306732412, "roi_post_fee_boot95_cluster": [-0.5143063202216382, 0.2275359386760562], "p_value_roi_post_fee_le0": 0.8768718801996672, "cluster_col": "game_id", "n_clusters": 175}}.
- blind_recompute: {"result": "REPRO_OK_NO_EDGE", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.08124602135123293, "n_recomputed": 50, "remarks": null, "notes": [], "blocks": [], "claimed": {"n": 50, "brier": 0.14062902002898406, "roi_post_fee": -0.4455028631502992}, "recomputed": {"n": 50, "brier": 0.14062902002898406, "log_loss": 0.4117434127597192, "roi_post_fee": -0.4455028631502992}, "sens_10min": {"result": "REPRO_OK_NO_EDGE", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.08137425535370202, "n_recomputed": 817, "remarks": null, "notes": [], "blocks": [], "claimed": {"n": 817, "brier": 0.15178960555861454, "roi_post_fee": -0.22156638306732412}, "recomputed": {"n": 817, "brier": 0.15178960555861454, "log_loss": 0.4495857505573177, "roi_post_fee": -0.22156638306732412}}}.
- Guardrails: translated_main_fair synthetic rows used = 0; exact taker fee; spread <= 0.05; no maker claim (maker_fill_simulator not applicable, no maker-priced ROI claim); ET slate dates via America/New_York; no Nov 28-29 fitting; no SQLite opened; no bets/RFQs/APIs; no git commit/push; predictions CSV NOT kept (deleted) because verdict is not EDGE/DEPLOYABLE FIX.
- Next branches (2): (1) Re-run when book snapshots reach >=15 pre-tip ET dates with >=5-min capture cadence (or a 5-min-aligned sharp alt close feed exists) so fixed-split train/test and sharp 5-min alignment are possible; (2) Test a predeposit/queue-based stale-book divergence detector using quote_time_log bid/ask size & depth only (no book book) to separate thin-quote noise from real late info before revisiting book consensus.
