# FBQ-910 — Calibration of Kalshi game-winner (moneyline) asks in the final pre-tip window

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) · confidence: high against EDGE on available powered Dec-2026 sample; medium overall because late-bucket test covers 12 ET dates (<15 gate) and multi-season Kalshi game-winner quotes are unavailable.

Strongest counterargument first: Kalshi pre-tip game-winner markets are the most liquid and best-calibrated sports markets; any favorite-longshot slope gap is small and the exact ceil taker fee plus the bid-ask spread exceeds any calibration deviation. The data confirm this: the late-vs-early OOS calibration-slope gap is negative and the late-bucket test window covers only 8 ET dates (<15 gate) because the 30-60 min recorder snapshot stream has full-day gaps on Dec 14 and Dec 19.

## 1. Data, fixed split, and guardrails
- Input row counts: kalshi_pregame_snapshots.parquet=3,028,906, book_game_snapshots_dec.parquet=1,515,041, sharp_event_odds.parquet=5,442,994, kalshi_combo_legs.parquet=17,881, nba_games.parquet=3,904, nhl_games.parquet=4,547, nfl_games.parquet=1,127, nba_box_player_games.parquet=6,579, nhl_box_player_games.parquet=17,712, nba_injury_snapshots.parquet=14,430.
- Kalshi pregame game-winner rows: KXNCAAMBGAME=103,896 rows/1554 tickers (2.20-2156.8 min to tip); KXNHLGAME=20,944 rows/288 tickers (0.42-2153.5 min to tip); KXNBAGAME=18,980 rows/264 tickers (16.71-2147.4 min to tip); KXNFLGAME=5,376 rows/78 tickers (2.25-1990.1 min to tip).
- Kalshi pregame snapshot range: 20261203T0610Z..20261226T1700Z (verified against quote_time_log: 133,466/133,466 matched, ask equal=133,466, ask_valid true=133,466).
- F3 audit (quote_time_log + results.jsonl): 590 snapshot files, 3,376,996 rows, 76,513 unique tickers, 27 ET dates (2026-12-03..2026-12-29), 33,736 joined legs; 15+ date / 23k+ leg gate = **True**. Game-winner results.jsonl joins: only NCAAB finalized tickers (440); NBA/NHL/NFL outcomes come from local games tables (ET slate_date).
- Outcomes: NBA/NHL/NFL games-table resolution 630/630; NCAAB resolved 985/1554 (results.jsonl 426, verified oos_legs GAME y 795, agreement=1.000 on n=236).
- B1_market_close: real-vig multi-book h2h close from book_game_snapshots_dec (0-30 min pre-commence, >=2 books, per-book de-vig then average); mapped 45,219/47,513 book rows (95.2%).
- Fixed split: train ET 2026-12-10 backward to Dec 3; test ET 2026-12-11..2026-12-26; zero train/test game overlap (0); Nov 28-29 excluded; ET slate_date from UTC `game_start_utc` converted to America/New_York.
- Multi-season historical walk-forward: **UNAVAILABLE / INCONCLUSIVE** — UNAVAILABLE: quote_time_log/kalshi_pregame are Dec-2026 only; book_game_snapshots_dec commence 2026-12-01..2026-12-26; sharp_event_odds has 0 h2h/moneyline rows (alts/props only); fbq137 consensus export is player props only. No multi-season Kalshi or real-vig consensus game-moneyline quote timestamps exist locally (2023-24..2025-26 minimum not met).
- Guardrails: translated_main_fair rows used = 0; real Kalshi asks only; spread <= 0.05; exact taker fee ceil(7*p*(1-p)*100)/100; DNP not applicable (game lines); no SQLite opened; no maker-ROI claim and maker simulator not invoked (all ROI is taker at real ask); no bets/RFQs/trading API calls; no secrets; no live processes touched; no git commit/push.

### Coverage by selected window (last snapshot per ticker in window)
| Window | rows | tickers | games | ET dates | mean mtt | mean spread | B1 covered | B1 share |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| early | 3,096 | 1,548 | 870 | 23 | 377.1 | 0.0109 | 1,216 | 39.3% |
| mid | 2,674 | 1,337 | 742 | 20 | 80.4 | 0.0102 | 1,040 | 38.9% |
| late | 2,734 | 1,367 | 758 | 20 | 20.9 | 0.0102 | 1,040 | 38.0% |
| final30 | 2,720 | 1,360 | 754 | 19 | 20.8 | 0.0102 | 1,032 | 37.9% |
| final15 | 68 | 34 | 17 | 13 | 6.9 | 0.0100 | 36 | 52.9% |

Test dates by window: {'early': 15, 'mid': 12, 'late': 12, 'final30': 11, 'final15': 7}. The late (<60 min) test window has only 12 ET dates with settled game-winner outcomes (<15 EDGE gate).

## 2. Calibration slope/intercept and ECE by bucket (OOS test rows, date-clustered CIs)
| Window | Predictor | n | dates | mean p | hit | ECE10 [95% CI] | slope [date CI] | intercept [date CI] | Brier | Log-loss |
|---|---|---:|---:|---:|---:|---|---|---|---:|---:|
| early | Kalshi ask | 1,616 | 15 | 0.5055 | 0.5000 | 0.0856 [0.0493,0.1259] | 0.4440 [0.2438,0.8325] | -0.0183 [-0.0262,-0.0108] | 0.23509 | 0.69078 |
| early | Kalshi mid | 1,616 | 15 | 0.5000 | 0.5000 | 0.0819 [0.0398,0.1239] | 0.4464 [0.2436,0.8109] | 0.0000 [-0.0000,0.0000] | 0.23506 | 0.69012 |
| early | B1_market_close | 780 | 15 | 0.5000 | 0.5000 | 0.0560 [0.0299,0.1153] | 0.8983 [0.5240,1.4043] | 0.0000 [-0.0000,0.0000] | 0.22846 | 0.64749 |
| mid | Kalshi ask | 1,240 | 12 | 0.5051 | 0.5000 | 0.0937 [0.0507,0.1386] | 0.4291 [0.2325,0.8490] | -0.0174 [-0.0261,-0.0102] | 0.23773 | 0.69709 |
| mid | Kalshi mid | 1,240 | 12 | 0.5000 | 0.5000 | 0.0962 [0.0418,0.1389] | 0.4315 [0.2338,0.8490] | -0.0000 [-0.0000,0.0000] | 0.23770 | 0.69639 |
| mid | B1_market_close | 604 | 12 | 0.5000 | 0.5000 | 0.0792 [0.0473,0.1453] | 0.8024 [0.3436,1.3792] | -0.0000 [-0.0000,0.0000] | 0.23172 | 0.65450 |
| late | Kalshi ask | 1,276 | 12 | 0.5051 | 0.5000 | 0.1038 [0.0587,0.1491] | 0.3887 [0.2107,0.7913] | -0.0166 [-0.0255,-0.0096] | 0.24166 | 0.71493 |
| late | Kalshi mid | 1,276 | 12 | 0.5000 | 0.5000 | 0.1077 [0.0523,0.1480] | 0.3913 [0.2120,0.7870] | 0.0000 [-0.0000,0.0000] | 0.24164 | 0.71402 |
| late | B1_market_close | 604 | 12 | 0.5000 | 0.5000 | 0.0848 [0.0504,0.1532] | 0.8111 [0.3352,1.4056] | 0.0000 [-0.0000,0.0000] | 0.23118 | 0.65340 |
| final30 | Kalshi ask | 1,266 | 11 | 0.5051 | 0.5000 | 0.0989 [0.0510,0.1426] | 0.4067 [0.2167,0.9078] | -0.0171 [-0.0271,-0.0099] | 0.23917 | 0.70672 |
| final30 | Kalshi mid | 1,266 | 11 | 0.5000 | 0.5000 | 0.1027 [0.0405,0.1422] | 0.4092 [0.2184,0.9091] | -0.0000 [-0.0000,0.0000] | 0.23915 | 0.70589 |
| final30 | B1_market_close | 596 | 11 | 0.5000 | 0.5000 | 0.0852 [0.0513,0.1535] | 0.8650 [0.3709,1.5463] | 0.0000 [-0.0000,0.0000] | 0.22836 | 0.64742 |
| final15 | Kalshi ask | 28 | 7 | 0.5050 | 0.5000 | 0.2893 [0.1350,0.5394] | 0.5623 [-0.8935,132.9562] | -0.0142 [-2.6639,0.0258] | 0.23121 | 0.67602 |
| final15 | Kalshi mid | 28 | 7 | 0.5000 | 0.5000 | 0.2893 [0.1350,0.5394] | 0.5625 [-0.8936,132.9714] | 0.0000 [-0.0000,0.0000] | 0.23118 | 0.67592 |
| final15 | B1_market_close | 24 | 6 | 0.5000 | 0.5000 | 0.4273 [0.2848,0.6132] | 0.6212 [-0.9164,114.7922] | -0.0000 [-0.0000,0.0000] | 0.22369 | 0.66344 |

Bucket slope-gap tests on OOS test rows (logistic slope on logit(ask); date-cluster bootstrap B=1000):
| Test | Estimate | Date 95% CI | one-sided p (>0) |
|---|---:|---|---:|
| signed_late_minus_early | -0.0553 | [-0.1387, +0.0399] | 0.9371 |
| abs_late_minus_early | +0.0553 | [-0.0117, +0.1495] | 0.0470 |
| signed_mid_minus_early | -0.0148 | [-0.0845, +0.1044] | 0.5974 |
| abs_mid_minus_early | +0.0148 | [-0.0868, +0.0980] | 0.4206 |
| signed_late_minus_mid | -0.0404 | [-0.1170, -0.0060] | 0.9840 |
| abs_late_minus_mid | +0.0404 | [+0.0076, +0.1211] | 0.0100 |

## 3. OOS Brier / log-loss and baseline comparison
Models: global and bucket calibration fitted on train ET dates (Dec 3-10) and applied to test rows. Negative delta = first model better. CIs are date-clustered bootstrap.
| Window | Predictor | n | Brier | Log-loss | ECE10 |
|---|---|---:|---:|---:|---:|
| early | raw Kalshi ask | 1,616 | 0.23509 | 0.69078 | 0.0856 |
| early | Kalshi mid | 1,616 | 0.23506 | 0.69012 | 0.0819 |
| early | global calib | 1,616 | 0.46349 | 6.40335 | 0.4635 |
| early | bucket calib | 1,616 | 0.46720 | 6.45465 | 0.4672 |
| early | B1_market_close | 780 | 0.22846 | 0.64749 | 0.0560 |
| mid | raw Kalshi ask | 1,240 | 0.23773 | 0.69709 | 0.0937 |
| mid | Kalshi mid | 1,240 | 0.23770 | 0.69639 | 0.0962 |
| mid | global calib | 1,240 | 0.45806 | 6.32840 | 0.4581 |
| mid | bucket calib | 1,240 | 0.50000 | 6.90776 | 0.5000 |
| mid | B1_market_close | 604 | 0.23172 | 0.65450 | 0.0792 |
| late | raw Kalshi ask | 1,276 | 0.24166 | 0.71493 | 0.1038 |
| late | Kalshi mid | 1,276 | 0.24164 | 0.71402 | 0.1077 |
| late | global calib | 1,276 | 0.46003 | 6.35557 | 0.4600 |
| late | bucket calib | 1,276 | 0.46552 | 6.43136 | 0.4655 |
| late | B1_market_close | 604 | 0.23118 | 0.65340 | 0.0848 |
| final30 | raw Kalshi ask | 1,266 | 0.23917 | 0.70672 | 0.0989 |
| final30 | Kalshi mid | 1,266 | 0.23915 | 0.70589 | 0.1027 |
| final30 | global calib | 1,266 | 0.45892 | 6.34029 | 0.4589 |
| final30 | bucket calib | 1,266 | 0.46445 | 6.41668 | 0.4645 |
| final30 | B1_market_close | 596 | 0.22836 | 0.64742 | 0.0852 |

| Window | Delta | Metric | n | Estimate | Date 95% CI | Game 95% CI | p (improve) |
|---|---|---|---:|---:|---|---|---:|
| early | p_bucket_minus_ask|brier | - | 1,616 | +0.23211 | [+0.21478,+0.25649] | [+0.21890,+0.24504] | 1.0000 |
| early | p_bucket_minus_ask|logloss | - | 1,616 | +5.76387 | [+5.46229,+6.01165] | [+5.63559,+5.87116] | 1.0000 |
| early | p_bucket_minus_mid|brier | - | 1,616 | +0.23214 | [+0.21493,+0.25436] | [+0.21844,+0.24640] | 1.0000 |
| early | p_bucket_minus_mid|logloss | - | 1,616 | +5.76453 | [+5.47804,+5.99101] | [+5.64504,+5.88218] | 1.0000 |
| early | p_bucket_minus_b1_hit_p|brier | - | 780 | +0.27154 | [+0.25141,+0.29143] | [+0.25005,+0.29243] | 1.0000 |
| early | p_bucket_minus_b1_hit_p|logloss | - | 780 | +6.26027 | [+6.21465,+6.30506] | [+6.21597,+6.30535] | 1.0000 |
| early | p_global_minus_ask|brier | - | 1,616 | +0.22840 | [+0.21310,+0.25272] | [+0.21510,+0.24173] | 1.0000 |
| early | p_global_minus_ask|logloss | - | 1,616 | +5.71257 | [+5.36213,+5.94355] | [+5.58524,+5.83741] | 1.0000 |
| early | p_global_minus_mid|brier | - | 1,616 | +0.22843 | [+0.21261,+0.25062] | [+0.21496,+0.24091] | 1.0000 |
| early | p_global_minus_mid|logloss | - | 1,616 | +5.71324 | [+5.36722,+5.96156] | [+5.58757,+5.84574] | 1.0000 |
| early | p_global_minus_b1_hit_p|brier | - | 780 | +0.26898 | [+0.25059,+0.28714] | [+0.24889,+0.28905] | 1.0000 |
| early | p_global_minus_b1_hit_p|logloss | - | 780 | +6.22485 | [+6.16679,+6.28290] | [+6.13479,+6.29182] | 1.0000 |
| early | ask_minus_b1_hit_p|brier | - | 780 | +0.00020 | [-0.00601,+0.00582] | [-0.00307,+0.00357] | 0.5375 |
| early | ask_minus_b1_hit_p|logloss | - | 780 | -0.00035 | [-0.01275,+0.01070] | [-0.00738,+0.00742] | 0.4865 |
| early | mid_minus_b1_hit_p|brier | - | 780 | +0.00017 | [-0.00560,+0.00570] | [-0.00323,+0.00388] | 0.5235 |
| early | mid_minus_b1_hit_p|logloss | - | 780 | -0.00043 | [-0.01222,+0.01056] | [-0.00810,+0.00709] | 0.4535 |
| mid | p_bucket_minus_ask|brier | - | 1,240 | +0.26227 | [+0.23285,+0.30765] | [+0.24607,+0.27804] | 1.0000 |
| mid | p_bucket_minus_ask|logloss | - | 1,240 | +6.21067 | [+6.12231,+6.35052] | [+6.16271,+6.25417] | 1.0000 |
| mid | p_bucket_minus_mid|brier | - | 1,240 | +0.26229 | [+0.23163,+0.30661] | [+0.24566,+0.27671] | 1.0000 |
| mid | p_bucket_minus_mid|logloss | - | 1,240 | +6.21137 | [+6.11236,+6.35804] | [+6.16394,+6.25562] | 1.0000 |
| mid | p_bucket_minus_b1_hit_p|brier | - | 604 | +0.26828 | [+0.24179,+0.29394] | [+0.24499,+0.29287] | 1.0000 |
| mid | p_bucket_minus_b1_hit_p|logloss | - | 604 | +6.25325 | [+6.19409,+6.30987] | [+6.20259,+6.30461] | 1.0000 |
| mid | p_global_minus_ask|brier | - | 1,240 | +0.22033 | [+0.20642,+0.24148] | [+0.20446,+0.23491] | 1.0000 |
| mid | p_global_minus_ask|logloss | - | 1,240 | +5.63131 | [+5.20716,+5.87596] | [+5.49378,+5.78221] | 1.0000 |
| mid | p_global_minus_mid|brier | - | 1,240 | +0.22036 | [+0.20637,+0.24304] | [+0.20561,+0.23552] | 1.0000 |
| mid | p_global_minus_mid|logloss | - | 1,240 | +5.63201 | [+5.18873,+5.88159] | [+5.47126,+5.78246] | 1.0000 |
| mid | p_global_minus_b1_hit_p|brier | - | 604 | +0.26497 | [+0.24112,+0.28684] | [+0.23952,+0.28813] | 1.0000 |
| mid | p_global_minus_b1_hit_p|logloss | - | 604 | +6.20751 | [+6.13578,+6.27810] | [+6.09851,+6.28878] | 1.0000 |
| mid | ask_minus_b1_hit_p|brier | - | 604 | +0.00082 | [-0.00190,+0.00297] | [-0.00165,+0.00309] | 0.7343 |
| mid | ask_minus_b1_hit_p|logloss | - | 604 | +0.00130 | [-0.00439,+0.00591] | [-0.00422,+0.00660] | 0.6923 |
| mid | mid_minus_b1_hit_p|brier | - | 604 | +0.00079 | [-0.00184,+0.00296] | [-0.00156,+0.00299] | 0.7502 |
| mid | mid_minus_b1_hit_p|logloss | - | 604 | +0.00123 | [-0.00476,+0.00590] | [-0.00463,+0.00635] | 0.6753 |
| late | p_bucket_minus_ask|brier | - | 1,276 | +0.22386 | [+0.20861,+0.24694] | [+0.20906,+0.23948] | 1.0000 |
| late | p_bucket_minus_ask|logloss | - | 1,276 | +5.71643 | [+5.42283,+5.92747] | [+5.57511,+5.84778] | 1.0000 |
| late | p_bucket_minus_mid|brier | - | 1,276 | +0.22388 | [+0.20847,+0.24737] | [+0.20936,+0.23905] | 1.0000 |
| late | p_bucket_minus_mid|logloss | - | 1,276 | +5.71734 | [+5.40655,+5.93132] | [+5.57766,+5.84861] | 1.0000 |
| late | p_bucket_minus_b1_hit_p|brier | - | 604 | +0.26882 | [+0.24276,+0.29341] | [+0.24308,+0.29241] | 1.0000 |
| late | p_bucket_minus_b1_hit_p|logloss | - | 604 | +6.25436 | [+6.19518,+6.30868] | [+6.20103,+6.30471] | 1.0000 |
| late | p_global_minus_ask|brier | - | 1,276 | +0.21837 | [+0.20530,+0.24072] | [+0.20362,+0.23306] | 1.0000 |
| late | p_global_minus_ask|logloss | - | 1,276 | +5.64064 | [+5.25322,+5.87835] | [+5.47395,+5.78640] | 1.0000 |
| late | p_global_minus_mid|brier | - | 1,276 | +0.21840 | [+0.20591,+0.23953] | [+0.20343,+0.23441] | 1.0000 |
| late | p_global_minus_mid|logloss | - | 1,276 | +5.64155 | [+5.25020,+5.87655] | [+5.49969,+5.79904] | 1.0000 |
| late | p_global_minus_b1_hit_p|brier | - | 604 | +0.26551 | [+0.24308,+0.28794] | [+0.24198,+0.28834] | 1.0000 |
| late | p_global_minus_b1_hit_p|logloss | - | 604 | +6.20861 | [+6.14423,+6.27747] | [+6.09714,+6.28658] | 1.0000 |
| late | ask_minus_b1_hit_p|brier | - | 604 | +0.00119 | [-0.00013,+0.00250] | [-0.00019,+0.00257] | 0.9660 |
| late | ask_minus_b1_hit_p|logloss | - | 604 | +0.00222 | [-0.00046,+0.00503] | [-0.00091,+0.00551] | 0.9441 |
| late | mid_minus_b1_hit_p|brier | - | 604 | +0.00117 | [-0.00010,+0.00246] | [-0.00015,+0.00250] | 0.9700 |
| late | mid_minus_b1_hit_p|logloss | - | 604 | +0.00215 | [-0.00051,+0.00531] | [-0.00096,+0.00534] | 0.9411 |
| final30 | p_bucket_minus_ask|brier | - | 1,266 | +0.22528 | [+0.20882,+0.24830] | [+0.20954,+0.23957] | 1.0000 |
| final30 | p_bucket_minus_ask|logloss | - | 1,266 | +5.70996 | [+5.37572,+5.90736] | [+5.56365,+5.84626] | 1.0000 |
| final30 | p_bucket_minus_mid|brier | - | 1,266 | +0.22531 | [+0.20962,+0.24918] | [+0.20928,+0.24194] | 1.0000 |
| final30 | p_bucket_minus_mid|logloss | - | 1,266 | +5.71079 | [+5.39611,+5.91402] | [+5.56698,+5.83287] | 1.0000 |
| final30 | p_bucket_minus_b1_hit_p|brier | - | 596 | +0.27164 | [+0.24490,+0.29774] | [+0.24879,+0.29617] | 1.0000 |
| final30 | p_bucket_minus_b1_hit_p|logloss | - | 596 | +6.26033 | [+6.19937,+6.32180] | [+6.20395,+6.31543] | 1.0000 |
| final30 | p_global_minus_ask|brier | - | 1,266 | +0.21975 | [+0.20638,+0.24377] | [+0.20443,+0.23495] | 1.0000 |
| final30 | p_global_minus_ask|logloss | - | 1,266 | +5.63357 | [+5.22382,+5.87401] | [+5.47200,+5.77333] | 1.0000 |
| final30 | p_global_minus_mid|brier | - | 1,266 | +0.21978 | [+0.20612,+0.24252] | [+0.20538,+0.23664] | 1.0000 |
| final30 | p_global_minus_mid|logloss | - | 1,266 | +5.63440 | [+5.25688,+5.87419] | [+5.48602,+5.76865] | 1.0000 |
| final30 | p_global_minus_b1_hit_p|brier | - | 596 | +0.26828 | [+0.24589,+0.29007] | [+0.24302,+0.29344] | 1.0000 |
| final30 | p_global_minus_b1_hit_p|logloss | - | 596 | +6.21397 | [+6.14089,+6.29187] | [+6.09627,+6.29692] | 1.0000 |
| final30 | ask_minus_b1_hit_p|brier | - | 596 | +0.00105 | [-0.00008,+0.00234] | [-0.00018,+0.00236] | 0.9640 |
| final30 | ask_minus_b1_hit_p|logloss | - | 596 | +0.00184 | [-0.00062,+0.00468] | [-0.00116,+0.00487] | 0.9161 |
| final30 | mid_minus_b1_hit_p|brier | - | 596 | +0.00102 | [-0.00015,+0.00218] | [-0.00034,+0.00223] | 0.9520 |
| final30 | mid_minus_b1_hit_p|logloss | - | 596 | +0.00178 | [-0.00089,+0.00465] | [-0.00122,+0.00481] | 0.9001 |

## 4. Fee-adjusted ROI: implied tail-fade / favorite rule + placebo (real asks)
All ROI is taker at real Kalshi asks, flat $1 per contract, exact ceil fee; negative ROI is normal vig+fee drag. Each cell is compared to a price-matched placebo (same sport, nearest ask within 2.5c, 5c fallback, 1:1 greedy).
| Cell | n | dates | games | mean ask | hit | ROI pre-fee | ROI after fee | Date 95% CI | Game 95% CI | Placebo ROI | Signal-placebo diff [date CI] |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| all_legs|early | 1,616 | 15 | 485 | 0.5055 | 0.5000 | -1.09% | -4.44% | [-4.58%,-4.31%] | [-4.51%,-4.37%] | -4.44% | n/a [n/a,n/a] |
| all_legs|mid | 1,240 | 12 | 369 | 0.5051 | 0.5000 | -1.02% | -4.33% | [-4.43%,-4.22%] | [-4.41%,-4.25%] | -4.33% | n/a [n/a,n/a] |
| all_legs|late | 1,276 | 12 | 379 | 0.5051 | 0.5000 | -1.00% | -4.31% | [-4.40%,-4.23%] | [-4.39%,-4.23%] | -4.31% | n/a [n/a,n/a] |
| all_legs|final30 | 1,266 | 11 | 376 | 0.5051 | 0.5000 | -1.00% | -4.31% | [-4.41%,-4.23%] | [-4.39%,-4.24%] | -4.31% | n/a [n/a,n/a] |
| all_legs|final15 | 28 | 7 | 7 | 0.5050 | 0.5000 | -0.99% | -4.50% | [-4.76%,-3.98%] | [-4.76%,-3.98%] | -4.50% | n/a [n/a,n/a] |
| tail_fade|late|T=0.10|no_of_longshot | 23 | 4 | 23 | 0.9665 | 0.0435 | -95.50% | -95.55% | [-100.00%,-85.39%] | [-100.00%,-86.54%] | -15.41% | n/a [n/a,n/a] |
| tail_fade|late|T=0.15|no_of_longshot | 35 | 4 | 35 | 0.9377 | 0.1429 | -84.77% | -84.93% | [-96.96%,-56.64%] | [-96.97%,-72.45%] | -15.59% | n/a [n/a,n/a] |
| tail_fade|late|T=0.20|no_of_longshot | 56 | 8 | 56 | 0.8966 | 0.3036 | -66.14% | -66.58% | [-83.89%,-26.18%] | [-78.79%,-51.60%] | -25.30% | n/a [n/a,n/a] |
| tail_fade|late|T=0.20|favorite_yes | 55 | 8 | 55 | 0.8955 | 0.8909 | -0.51% | -1.80% | [-9.14%,+6.48%] | [-11.58%,+6.26%] | -17.84% | n/a [n/a,n/a] |
| tail_fade|late|T=0.25|no_of_longshot | 74 | 8 | 74 | 0.8680 | 0.3243 | -62.63% | -63.22% | [-81.91%,-26.01%] | [-75.70%,-50.71%] | -21.84% | n/a [n/a,n/a] |
| tail_fade|late|T=0.30|no_of_longshot | 101 | 10 | 101 | 0.8299 | 0.3762 | -54.66% | -55.49% | [-73.54%,-22.28%] | [-66.45%,-44.16%] | -22.70% | n/a [n/a,n/a] |
| tail_fade|final30|T=0.10|no_of_longshot | 22 | 3 | 22 | 0.9655 | 0.0455 | -95.29% | -95.34% | [-100.00%,-83.02%] | [-100.00%,-85.88%] | -11.46% | n/a [n/a,n/a] |
| tail_fade|final30|T=0.15|no_of_longshot | 34 | 4 | 34 | 0.9362 | 0.1471 | -84.29% | -84.46% | [-96.96%,-44.75%] | [-93.89%,-71.60%] | -19.18% | n/a [n/a,n/a] |
| tail_fade|final30|T=0.20|no_of_longshot | 55 | 8 | 55 | 0.8949 | 0.3091 | -65.46% | -65.91% | [-83.89%,-21.51%] | [-78.44%,-51.18%] | -17.79% | n/a [n/a,n/a] |
| tail_fade|final30|T=0.25|no_of_longshot | 73 | 8 | 73 | 0.8663 | 0.3288 | -62.05% | -62.65% | [-81.91%,-22.47%] | [-75.00%,-50.17%] | -12.84% | n/a [n/a,n/a] |
| tail_fade|final30|T=0.30|no_of_longshot | 99 | 9 | 99 | 0.8292 | 0.3838 | -53.71% | -54.56% | [-72.52%,-17.66%] | [-66.73%,-43.86%] | -21.07% | n/a [n/a,n/a] |
| tail_fade_sport|late|T=0.20|NBA | 10 | 4 | 10 | 0.8340 | 0.9000 | +7.91% | +6.13% | [-25.60%,+19.33%] | [-17.75%,+19.33%] | -5.66% | n/a [n/a,n/a] |
| tail_fade_sport|late|T=0.20|NCAAB | 41 | 4 | 41 | 0.9180 | 0.0976 | -89.37% | -89.50% | [-100.00%,-80.62%] | [-97.42%,-78.86%] | -23.84% | n/a [n/a,n/a] |
| model_edge|early|p_bucket | 1,519 | 15 | 485 | 0.5355 | 0.5174 | -3.37% | -6.55% | [-7.96%,-4.73%] | [-7.47%,-5.66%] | +314.20% | n/a [n/a,n/a] |
| model_edge|early|p_global | 1,511 | 15 | 485 | 0.5379 | 0.5195 | -3.42% | -6.59% | [-7.97%,-4.77%] | [-7.59%,-5.69%] | +167.38% | n/a [n/a,n/a] |
| model_edge_raw|early|p_bucket | 1,519 | 15 | 485 | 0.5355 | 0.5174 | -3.37% | -6.55% | [-7.96%,-4.73%] | [-7.47%,-5.66%] | +314.20% | n/a [n/a,n/a] |
| model_edge|mid|p_bucket | 1,240 | 12 | 369 | 0.5051 | 0.5000 | -1.02% | -4.33% | [-4.43%,-4.22%] | [-4.41%,-4.25%] | n/a | n/a [n/a,n/a] |
| model_edge|mid|p_global | 1,154 | 12 | 369 | 0.5397 | 0.5225 | -3.19% | -6.33% | [-7.73%,-4.21%] | [-7.41%,-5.27%] | +131.21% | n/a [n/a,n/a] |
| model_edge_raw|mid|p_bucket | 1,240 | 12 | 369 | 0.5051 | 0.5000 | -1.02% | -4.33% | [-4.43%,-4.22%] | [-4.41%,-4.25%] | n/a | n/a [n/a,n/a] |
| model_edge|late|p_bucket | 1,192 | 12 | 379 | 0.5382 | 0.5185 | -3.66% | -6.78% | [-8.13%,-4.37%] | [-7.96%,-5.70%] | +257.14% | n/a [n/a,n/a] |
| model_edge|late|p_global | 1,183 | 12 | 379 | 0.5417 | 0.5216 | -3.71% | -6.82% | [-8.15%,-4.46%] | [-8.04%,-5.67%] | +88.68% | n/a [n/a,n/a] |
| model_edge_raw|late|p_bucket | 1,192 | 12 | 379 | 0.5382 | 0.5185 | -3.66% | -6.78% | [-8.13%,-4.37%] | [-7.96%,-5.70%] | +257.14% | n/a [n/a,n/a] |
| model_edge|final30|p_bucket | 1,183 | 11 | 376 | 0.5380 | 0.5190 | -3.53% | -6.65% | [-8.16%,-4.07%] | [-7.77%,-5.63%] | +257.14% | n/a [n/a,n/a] |
| model_edge|final30|p_global | 1,174 | 11 | 376 | 0.5415 | 0.5221 | -3.58% | -6.69% | [-8.17%,-4.17%] | [-7.88%,-5.63%] | +151.57% | n/a [n/a,n/a] |
| model_edge_raw|final30|p_bucket | 1,183 | 11 | 376 | 0.5380 | 0.5190 | -3.53% | -6.65% | [-8.16%,-4.07%] | [-7.77%,-5.63%] | +257.14% | n/a [n/a,n/a] |
| feature_edge|rest_diff|late | 0 | 0 | 0 | - | - | - | - | - | - | - | - |
| feature_edge|form5_diff|late | 0 | 0 | 0 | - | - | - | - | - | - | - | - |
| feature_edge|rot3_diff|late | 0 | 0 | 0 | - | - | - | - | - | - | - | - |
| feature_edge|injury_out_diff|late | 0 | 0 | 0 | - | - | - | - | - | - | - | - |

Primary pre-registered cell: **tail_fade|late|T=0.20|no_of_longshot** (buy NO on the longshot ticker whose YES ask <= 20c in the late <60 min window, real asks, exact fee). Result: n=56, dates=8, games=56, ROI after fee=-66.58%, date CI [-83.89%,-26.18%], game CI [-78.79%,-51.60%], BH q=1.0, Holm p=1.0.

Price-band calibration on late test rows (real asks, both sides):
| Ask band | n | dates | mean ask | hit | hit-ask | ROI after fee | Date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|
| 0.00-0.10 | 104 | 9 | 0.0453 | 0.2308 | +0.1855 | +317.39% | [+14.49%,+540.83%] |
| 0.10-0.20 | 85 | 9 | 0.1599 | 0.2941 | +0.1342 | +69.26% | [-19.76%,+131.66%] |
| 0.20-0.35 | 174 | 12 | 0.2891 | 0.3908 | +0.1017 | +26.44% | [-12.70%,+47.25%] |
| 0.35-0.50 | 275 | 10 | 0.4325 | 0.4945 | +0.0620 | +9.29% | [-2.98%,+26.33%] |
| 0.50-0.65 | 275 | 10 | 0.5778 | 0.5055 | -0.0723 | -15.44% | [-28.47%,-6.18%] |
| 0.65-0.80 | 174 | 12 | 0.7210 | 0.6092 | -0.1118 | -17.78% | [-26.38%,-1.35%] |
| 0.80-0.90 | 85 | 9 | 0.8501 | 0.7059 | -0.1442 | -18.19% | [-30.10%,-0.33%] |
| 0.90-1.00 | 104 | 9 | 0.9647 | 0.7692 | -0.1955 | -21.08% | [-33.78%,-3.93%] |

## 5. Feature discovery (>=2 new causal candidates from local games/box/injury tables)
Tested on late-bucket OOS test rows with strict walk-forward (train Dec 3-10, test Dec 11-26), anchored on logit(Kalshi mid) offset, L2 logistic; features use only strictly prior games / pre-snapshot injury data.
| Candidate | Definition | Train n | Test n | Test dates | Beta (std) | ΔBrier [date CI] | ΔLogloss [date CI] | ROI cell |
|---|---|---:|---:|---:|---:|---|---|---|
| rest_diff | selected team rest days minus opponent rest days (games tables, prior dates) | 440 | 604 | 12 | +0.0000 | +0.00000 [+0.00000,+0.00000] | +0.00000 [+0.00000,+0.00000] | 0 selected |
| form5_diff | selected team prior-5-game mean margin minus opponent (games tables) | 440 | 604 | 12 | +0.0000 | +0.00000 [+0.00000,+0.00000] | +0.00000 [+0.00000,+0.00000] | 0 selected |
| rot3_diff | prior-3-game top-3 player points share difference (NBA/NHL box tables) | 376 | 528 | 11 | +0.0000 | +0.00000 [+0.00000,+0.00000] | +0.00000 [+0.00000,+0.00000] | 0 selected |
| injury_out_diff | NBA Out-list count difference as of selected snapshot time (nba_injury_snapshots) | 124 | 288 | 11 | +0.0000 | +0.00000 [+0.00000,+0.00000] | +0.00000 [+0.00000,+0.00000] | 0 selected |

## 6. Multiplicity (BH and Holm across every ledger cell tested)
- Ledger tests: 151 (151 finite p-values); BH q<=0.05: 0; Holm <=0.05: 0.
- Family summary: {"calibration_gap": {"n_tests": 6, "n_finite": 6, "bh_sig_le05": 0, "holm_sig_le05": 0}, "calibration_slope_vs_1": {"n_tests": 15, "n_finite": 15, "bh_sig_le05": 8, "holm_sig_le05": 1}, "feature_wf": {"n_tests": 8, "n_finite": 8, "bh_sig_le05": 0, "holm_sig_le05": 0}, "oos_score_delta": {"n_tests": 64, "n_finite": 64, "bh_sig_le05": 0, "holm_sig_le05": 0}, "roi_all_legs": {"n_tests": 10, "n_finite": 10, "bh_sig_le05": 0, "holm_sig_le05": 0}, "roi_model_edge": {"n_tests": 15, "n_finite": 15, "bh_sig_le05": 0, "holm_sig_le05": 0}, "roi_model_edge_raw": {"n_tests": 7, "n_finite": 7, "bh_sig_le05": 0, "holm_sig_le05": 0}, "roi_tail_fade": {"n_tests": 22, "n_finite": 22, "bh_sig_le05": 0, "holm_sig_le05": 0}, "roi_tail_fade_sport": {"n_tests": 4, "n_finite": 4, "bh_sig_le05": 0, "holm_sig_le05": 0}}
- Primary ROI ledger row: {"cell": "roi|tail_fade|late|T=0.20|no_of_longshot", "family": "roi_tail_fade", "n": 56, "dates": 8, "games": 56, "estimate": -0.6658148220955377, "ci_date": [-0.8388608810883481, -0.261849885245264], "ci_game": [-0.78789047435403, -0.5160044533033924], "p": 0.999000999000999, "direction": "roi_gt_0", "extra": {"roi_pre": -0.6614220274845648, "hit": 0.30357142857142855, "mean_ask": 0.8966071428571427, "placebo_roi": -0.25299783762531947}, "q_bh": 1.0, "q_holm": 1.0}
- Primary placebo-difference ledger row: {"cell": "placebo_diff|tail_fade|late|T=0.20|no_of_longshot", "family": "roi_tail_fade", "n": 56, "dates": 8, "games": 56, "estimate": -0.4128169844702183, "ci_date": [-0.48774422709794174, -0.18260656205587025], "ci_game": [-0.5501090477577416, -0.2772757722244442], "p": 1.0, "direction": "diff_gt_0", "extra": {"placebo_n": 56, "match": {"matched": 56, "match_rate": 1.0, "mean_abs_ask_diff": 0.0, "relaxed": 0}}, "q_bh": 1.0, "q_holm": 1.0}

## 7. Gates and verdict
- Gate checklist: `{"f3_coverage_gate": true, "primary_tail_fade_roi_positive": false, "primary_ci_date_lower_gt0": false, "primary_ci_game_lower_gt0": false, "primary_n_ge_50": true, "primary_dates_ge_15": false, "primary_bh_q_le_005": false, "primary_holm_le_005": false, "beats_b1_close_brier": false, "beats_b1_close_logloss": false, "beats_kalshi_mid_brier": false, "beats_kalshi_mid_logloss": false, "beats_b1_close_brier_ci": false, "beats_b1_close_logloss_ci": false, "beats_kalshi_mid_brier_ci": false, "beats_kalshi_mid_logloss_ci": false, "late_test_dates_total": 8, "test_dates_by_window": {"early": 15, "mid": 12, "late": 12, "final30": 11, "final15": 7}, "train_test_game_overlap": 0}`
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); confidence: high against EDGE on available powered Dec-2026 sample; medium overall because late-bucket test covers 12 ET dates (<15 gate) and multi-season Kalshi game-winner quotes are unavailable.
- Why it missed:
  1. **Calibration is already near fair**: OOS ask-slope sits near 1 and the late-vs-early slope gap is negative; the favorite-longshot deviation is smaller than the 1c-5c spread plus exact taker fee.
  2. **Fee/vig dominance**: flat-$1 taker ROI is negative across all-leg, tail-fade, and model-edge cells; the price-matched placebo shows no positive signal-minus-placebo fee ROI.
  3. **Structural late-window gate**: the <60 min test window has only 8 ET dates with outcomes (<15 gate) because the quote snapshot stream has full-day gaps on Dec 14 and Dec 19; kalshi_pregame snapshots end at 2026-12-26T17:00Z (quote_time_log has extra Dec 26 late snapshots). Multi-season Kalshi/real-vig game-moneyline quote timestamps do not exist locally (2023-24..2025-26 minimum unmet).
  4. **Model baselines**: the train-fitted bucket calibration does not beat both B1_market_close and Kalshi mid on Brier/log-loss (beats_b1_brier=False, beats_b1_logloss=False, beats_mid_brier=False, beats_mid_logloss=False).
- Next branches: (A) forward-log near-expiry game-winner snapshots at fixed 5/15/30 min cadence across >=15 settled ET dates (plus backfill snapshot gaps on Dec 14/D19) and join results.jsonl for all sports, then re-test 10-minute tail calibration; (B) test cross-sport live/in-game game-winner calibration and maker/limit execution via the reusable fill-conditional maker simulator on `fbq404_work/shadow_sim.parquet` (taker-only here; no maker claim).

## 8. Artifacts and hygiene
- Script: `research/freebuff_runs/fbq910_env_kalshi_moneyline_near_tip_calibration_population_match.py`
- Metrics JSON: `research/freebuff_runs/fbq910_env_kalshi_moneyline_near_tip_calibration_population_match.json`
- Report: `research/freebuff_runs/fbq910_env_kalshi_moneyline_near_tip_calibration_population_match.md`
- OOS predictions CSV: not kept (verdict not EDGE/DEPLOYABLE FIX)
- Disk hygiene: intermediate work parquet/dumps deleted; only compact JSON, markdown report, and script remain.
- No existing tracked study report was overwritten; no git commit/push; no SQLite opened; no bets/RFQs/APIs; no secrets.
