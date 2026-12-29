# FBQ-571 — High-Frequency T-90m to T-5m Lineup-Lock & Scratch Repricing Latency on Kalshi Orderbooks vs Stale Pre-Tip Quotes

- Study: **FBQ-571**; generated: 2026-12-25T09:31:40; seed: 571; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Data & coverage

- F3 global audit: **50,275** unique real-Kalshi tickers over **20** ET dates (2026-12-03..2026-12-25); settled legs **28,903** over **19** ET dates; 15+ date / 23k+ leg gate=**True**.
- F3 T-90m..T-5m trajectory panel: rows=270,332, target tickers=46,733, dates=18, star jumps >=5c=297 across 76 games; cadence median=30.0 min; DNP excluded rows=830.
- F3 arm `SAME_1`: n=8,131, dates=14, games=71, tickers=6,760.
- F3 arm `OPP_1`: n=8,116, dates=14, games=70, tickers=6,761.
- F3 arm `SAME_2`: n=8,106, dates=14, games=71, tickers=6,744.
- F3 arm `OPP_2`: n=8,106, dates=14, games=70, tickers=6,757.
- F3 arm `MODEL_EDGE_3`: n=12,557, dates=17, games=725, tickers=12,557.
- F3 arm `MODEL_EDGE_5`: n=8,603, dates=17, games=679, tickers=8,603.
- F3 arm `MODEL_EDGE_8`: n=4,949, dates=17, games=595, tickers=4,949.
- Descriptive next-snapshot response after star jump: events=34, median dt=29.8 min, same-direction >1c frac=0.217, opposite >1c frac=0.135, median |same response|=0.0054. Sub-15m transient lag is NOT directly observable at the ~30-min quote_time_log cadence.
- Historical F1/F2 real-vig consensus close panel rows=129,279: NBA=73,943, NHL=14,298, NFL=41,038.
- Read-only `data/odds_hist.db` audit: rows by sport={"americanfootball_nfl": {"rows": 144692, "events": 561, "ts_min": "2023-09-08T00:10:41Z", "ts_max": "2026-01-04T21:15:37Z"}, "basketball_nba": {"rows": 480392, "events": 1298, "ts_min": "2023-10-24T23:20:42Z", "ts_max": "2026-04-12T22:00:45Z"}, "icehockey_nhl": {"rows": 64828, "events": 389, "ts_min": "2023-10-10T21:20:40Z", "ts_max": "2026-10-21T01:00:36Z"}}. Historical prop snapshots are sparse/coarse (mostly one near-tip snapshot plus occasional early snapshot), so F1/F2 latency features are pregame proxies, not minute-level trajectories.
- CoS-064 guardrails: (1) zero `translated_main_fair` rows used (available banned rows=631,421); real-vig consensus and real Kalshi asks only; (2) ET `slate_date` UTC->America/New_York everywhere; Nov 28-29 excluded; full 15+ ET-date / 23k+ leg F3 gate; (3) maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).

## 2. Historical F1/F2 OOS vs B1_market_close (real-vig consensus close)

dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.

| fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid |
|---|---|---|---|---:|---:|---|---:|---:|
| F1 | ALL | M_CLOSE | ALL | 42116 | 0.00014 | [-0.00002,0.00031] | 0.00028 | 0.264 |
| F1 | ALL | M_CLOSE | CORE_BAND | 39322 | 0.00015 | [-0.00002,0.00031] | 0.00031 | 0.236 |
| F1 | ALL | M_CLOSE | LINEUP_LOCK | 29932 | -0.00006 | [-0.00027,0.00015] | -0.00012 | 0.855 |
| F1 | ALL | M_CLOSE | LINEUP_SHOCK | 1675 | 0.00011 | [-0.00075,0.00099] | 0.00023 | 0.945 |
| F1 | ALL | M_LINEUP | ALL | 42116 | 0.00012 | [-0.00006,0.00030] | 0.00025 | 0.497 |
| F1 | ALL | M_LINEUP | CORE_BAND | 39322 | 0.00013 | [-0.00005,0.00033] | 0.00027 | 0.362 |
| F1 | ALL | M_LINEUP | LINEUP_LOCK | 29932 | -0.00006 | [-0.00030,0.00017] | -0.00012 | 0.859 |
| F1 | ALL | M_LINEUP | LINEUP_SHOCK | 1675 | 0.00039 | [-0.00100,0.00180] | 0.00079 | 0.855 |
| F1 | ALL | M_LATENCY | ALL | 42116 | 0.00015 | [-0.00003,0.00031] | 0.00030 | 0.290 |
| F1 | ALL | M_LATENCY | CORE_BAND | 39322 | 0.00015 | [-0.00003,0.00032] | 0.00031 | 0.290 |
| F1 | ALL | M_LATENCY | LINEUP_LOCK | 29932 | -0.00013 | [-0.00035,0.00007] | -0.00026 | 0.483 |
| F1 | ALL | M_LATENCY | LINEUP_SHOCK | 1675 | -0.00026 | [-0.00107,0.00047] | -0.00050 | 0.855 |
| F1 | ALL | M_FULL | ALL | 42116 | -0.00013 | [-0.00043,0.00019] | -0.00026 | 0.752 |
| F1 | ALL | M_FULL | CORE_BAND | 39322 | -0.00012 | [-0.00044,0.00019] | -0.00025 | 0.823 |
| F1 | ALL | M_FULL | LINEUP_LOCK | 29932 | -0.00048 | [-0.00088,-0.00010] | -0.00099 | 0.090 |
| F1 | ALL | M_FULL | LINEUP_SHOCK | 1675 | -0.00041 | [-0.00250,0.00179] | -0.00093 | 0.923 |
| F1 | ALL | M_T2735U | ALL | 42116 | -0.00010 | [-0.00041,0.00020] | -0.00022 | 0.823 |
| F1 | ALL | M_T2735U | CORE_BAND | 39322 | -0.00009 | [-0.00038,0.00022] | -0.00018 | 0.870 |
| F1 | ALL | M_T2735U | LINEUP_LOCK | 29932 | -0.00042 | [-0.00079,-0.00005] | -0.00086 | 0.128 |
| F1 | ALL | M_T2735U | LINEUP_SHOCK | 1675 | -0.00040 | [-0.00255,0.00177] | -0.00098 | 0.936 |
| F2 | ALL | M_CLOSE | ALL | 41652 | 0.00034 | [0.00017,0.00050] | 0.00068 | 0.021 |
| F2 | ALL | M_CLOSE | CORE_BAND | 40721 | 0.00033 | [0.00016,0.00049] | 0.00067 | 0.029 |
| F2 | ALL | M_CLOSE | LINEUP_LOCK | 29255 | 0.00028 | [0.00006,0.00049] | 0.00056 | 0.088 |
| F2 | ALL | M_CLOSE | LINEUP_SHOCK | 1532 | 0.00081 | [0.00009,0.00160] | 0.00168 | 0.123 |
| F2 | ALL | M_LINEUP | ALL | 41652 | 0.00023 | [0.00006,0.00041] | 0.00048 | 0.085 |
| F2 | ALL | M_LINEUP | CORE_BAND | 40721 | 0.00021 | [0.00003,0.00039] | 0.00044 | 0.100 |
| F2 | ALL | M_LINEUP | LINEUP_LOCK | 29255 | 0.00008 | [-0.00009,0.00025] | 0.00017 | 0.688 |
| F2 | ALL | M_LINEUP | LINEUP_SHOCK | 1532 | 0.00053 | [-0.00041,0.00158] | 0.00112 | 0.612 |
| F2 | ALL | M_LATENCY | ALL | 41652 | 0.00026 | [0.00007,0.00044] | 0.00053 | 0.085 |
| F2 | ALL | M_LATENCY | CORE_BAND | 40721 | 0.00026 | [0.00007,0.00043] | 0.00052 | 0.079 |
| F2 | ALL | M_LATENCY | LINEUP_LOCK | 29255 | 0.00012 | [-0.00013,0.00036] | 0.00024 | 0.642 |
| F2 | ALL | M_LATENCY | LINEUP_SHOCK | 1532 | 0.00069 | [0.00006,0.00132] | 0.00142 | 0.128 |
| F2 | ALL | M_FULL | ALL | 41652 | 0.00026 | [0.00003,0.00049] | 0.00054 | 0.123 |
| F2 | ALL | M_FULL | CORE_BAND | 40721 | 0.00024 | [0.00001,0.00047] | 0.00050 | 0.170 |
| F2 | ALL | M_FULL | LINEUP_LOCK | 29255 | 0.00007 | [-0.00016,0.00031] | 0.00016 | 0.855 |
| F2 | ALL | M_FULL | LINEUP_SHOCK | 1532 | 0.00116 | [0.00004,0.00232] | 0.00239 | 0.161 |
| F2 | ALL | M_T2735U | ALL | 41652 | 0.00023 | [0.00001,0.00046] | 0.00049 | 0.170 |
| F2 | ALL | M_T2735U | CORE_BAND | 40721 | 0.00022 | [-0.00001,0.00045] | 0.00045 | 0.194 |
| F2 | ALL | M_T2735U | LINEUP_LOCK | 29255 | 0.00004 | [-0.00019,0.00027] | 0.00009 | 0.945 |
| F2 | ALL | M_T2735U | LINEUP_SHOCK | 1532 | 0.00036 | [-0.00082,0.00162] | 0.00077 | 0.855 |
| F1 | NBA | M_CLOSE | ALL | 25256 | 0.00025 | [-0.00003,0.00052] | 0.00053 | 0.249 |
| F1 | NBA | M_CLOSE | CORE_BAND | 24623 | 0.00021 | [-0.00006,0.00048] | 0.00042 | 0.329 |
| F1 | NBA | M_CLOSE | LINEUP_LOCK | 16224 | -0.00006 | [-0.00042,0.00032] | -0.00009 | 0.942 |
| F1 | NBA | M_CLOSE | LINEUP_SHOCK | 542 | -0.00048 | [-0.00290,0.00196] | -0.00092 | 0.919 |
| F1 | NBA | M_LINEUP | ALL | 25256 | -0.00002 | [-0.00038,0.00032] | -0.00002 | 1.000 |
| F1 | NBA | M_LINEUP | CORE_BAND | 24623 | -0.00008 | [-0.00042,0.00027] | -0.00016 | 0.919 |
| F1 | NBA | M_LINEUP | LINEUP_LOCK | 16224 | -0.00030 | [-0.00081,0.00018] | -0.00059 | 0.523 |
| F1 | NBA | M_LINEUP | LINEUP_SHOCK | 542 | -0.00109 | [-0.00374,0.00158] | -0.00218 | 0.738 |
| F1 | NBA | M_LATENCY | ALL | 25256 | 0.00025 | [-0.00005,0.00055] | 0.00053 | 0.318 |
| F1 | NBA | M_LATENCY | CORE_BAND | 24623 | 0.00021 | [-0.00009,0.00052] | 0.00044 | 0.416 |
| F1 | NBA | M_LATENCY | LINEUP_LOCK | 16224 | -0.00019 | [-0.00061,0.00021] | -0.00036 | 0.663 |
| F1 | NBA | M_LATENCY | LINEUP_SHOCK | 542 | -0.00116 | [-0.00358,0.00111] | -0.00226 | 0.642 |
| F1 | NBA | M_FULL | ALL | 25256 | -0.00000 | [-0.00040,0.00039] | 0.00002 | 1.000 |
| F1 | NBA | M_FULL | CORE_BAND | 24623 | -0.00005 | [-0.00044,0.00035] | -0.00010 | 0.962 |
| F1 | NBA | M_FULL | LINEUP_LOCK | 16224 | -0.00046 | [-0.00101,0.00008] | -0.00090 | 0.290 |
| F1 | NBA | M_FULL | LINEUP_SHOCK | 542 | -0.00174 | [-0.00424,0.00068] | -0.00347 | 0.416 |
| F1 | NBA | M_T2735U | ALL | 25256 | -0.00002 | [-0.00044,0.00040] | -0.00002 | 1.000 |
| F1 | NBA | M_T2735U | CORE_BAND | 24623 | -0.00005 | [-0.00047,0.00038] | -0.00011 | 0.962 |
| F1 | NBA | M_T2735U | LINEUP_LOCK | 16224 | -0.00045 | [-0.00105,0.00012] | -0.00089 | 0.329 |
| F1 | NBA | M_T2735U | LINEUP_SHOCK | 542 | -0.00118 | [-0.00525,0.00273] | -0.00246 | 0.855 |
| F2 | NBA | M_CLOSE | ALL | 23975 | 0.00027 | [0.00002,0.00053] | 0.00055 | 0.162 |
| F2 | NBA | M_CLOSE | CORE_BAND | 23468 | 0.00028 | [0.00002,0.00053] | 0.00056 | 0.141 |
| F2 | NBA | M_CLOSE | LINEUP_LOCK | 15558 | 0.00003 | [-0.00033,0.00036] | 0.00005 | 1.000 |
| F2 | NBA | M_CLOSE | LINEUP_SHOCK | 291 | 0.00065 | [-0.00191,0.00310] | 0.00143 | 0.859 |
| F2 | NBA | M_LINEUP | ALL | 23975 | 0.00033 | [0.00007,0.00060] | 0.00067 | 0.097 |
| F2 | NBA | M_LINEUP | CORE_BAND | 23468 | 0.00033 | [0.00007,0.00060] | 0.00067 | 0.085 |
| F2 | NBA | M_LINEUP | LINEUP_LOCK | 15558 | 0.00005 | [-0.00027,0.00035] | 0.00010 | 0.945 |
| F2 | NBA | M_LINEUP | LINEUP_SHOCK | 291 | 0.00058 | [-0.00173,0.00282] | 0.00129 | 0.858 |
| F2 | NBA | M_LATENCY | ALL | 23975 | 0.00028 | [0.00000,0.00056] | 0.00057 | 0.161 |
| F2 | NBA | M_LATENCY | CORE_BAND | 23468 | 0.00029 | [0.00001,0.00057] | 0.00059 | 0.163 |
| F2 | NBA | M_LATENCY | LINEUP_LOCK | 15558 | 0.00000 | [-0.00040,0.00035] | -0.00001 | 1.000 |
| F2 | NBA | M_LATENCY | LINEUP_SHOCK | 291 | 0.00132 | [-0.00151,0.00369] | 0.00280 | 0.650 |
| F2 | NBA | M_FULL | ALL | 23975 | 0.00039 | [0.00011,0.00068] | 0.00080 | 0.085 |
| F2 | NBA | M_FULL | CORE_BAND | 23468 | 0.00039 | [0.00011,0.00069] | 0.00079 | 0.085 |
| F2 | NBA | M_FULL | LINEUP_LOCK | 15558 | 0.00004 | [-0.00029,0.00035] | 0.00007 | 0.962 |
| F2 | NBA | M_FULL | LINEUP_SHOCK | 291 | 0.00145 | [-0.00128,0.00367] | 0.00306 | 0.576 |
| F2 | NBA | M_T2735U | ALL | 23975 | 0.00035 | [0.00006,0.00065] | 0.00071 | 0.099 |
| F2 | NBA | M_T2735U | CORE_BAND | 23468 | 0.00036 | [0.00006,0.00068] | 0.00074 | 0.097 |
| F2 | NBA | M_T2735U | LINEUP_LOCK | 15558 | -0.00004 | [-0.00040,0.00031] | -0.00010 | 0.962 |
| F2 | NBA | M_T2735U | LINEUP_SHOCK | 291 | -0.00124 | [-0.00460,0.00280] | -0.00240 | 0.853 |

NFL full multi-season chronological expanding WF folds 2020/2021-2025 (descriptive only; no prop market price exists for 2020-2022, so not gate-eligible):

| test_season | train_seasons | n_train | n_test | dBrier vs train mean | dLogLoss vs train mean |
|---|---|---:|---:|---:|---:|
| 2021 | 2020 | 14774 | 17569 | 0.05638 | 0.18191 |
| 2022 | 2020,2021 | 32343 | 17573 | 0.05770 | 0.18048 |
| 2023 | 2020,2021,2022 | 49916 | 17423 | 0.05718 | 0.17796 |
| 2024 | 2020,2021,2022,2023 | 67339 | 17726 | 0.05446 | 0.16650 |
| 2025 | 2020,2021,2022,2023,2024 | 85065 | 18140 | 0.05713 | 0.16914 |

## 3. F3 Dec-2026 star-jump lag arms (real asks, exact fee, DNP excluded)

| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | q_gid | dBrier |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| ALL | SAME_1 | 8131 | 14 | 0.5351 | 0.5413 | -0.0374 | [-0.0553,-0.0194] | 1.000 | -0.00248 |
| NBA | SAME_1 | 7827 | 13 | 0.5349 | 0.5418 | -0.0386 | [-0.0567,-0.0209] | 1.000 | -0.00089 |
| NCAAB | SAME_1 | 304 | 9 | 0.5395 | 0.5292 | -0.0059 | [-0.1308,0.1001] | 0.855 | -0.05277 |
| ALL | OPP_1 | 8116 | 14 | 0.4646 | 0.4776 | -0.0560 | [-0.0762,-0.0368] | 1.000 | -0.00248 |
| NBA | OPP_1 | 7813 | 13 | 0.4650 | 0.4772 | -0.0547 | [-0.0759,-0.0350] | 1.000 | -0.00081 |
| NCAAB | OPP_1 | 303 | 9 | 0.4554 | 0.4868 | -0.0900 | [-0.2327,0.0366] | 1.000 | -0.04450 |
| ALL | SAME_2 | 8106 | 14 | 0.5353 | 0.5412 | -0.0369 | [-0.0539,-0.0197] | 1.000 | -0.00247 |
| NBA | SAME_2 | 7808 | 13 | 0.5348 | 0.5415 | -0.0383 | [-0.0551,-0.0203] | 1.000 | -0.00097 |
| NCAAB | SAME_2 | 298 | 9 | 0.5470 | 0.5341 | -0.0010 | [-0.1223,0.1040] | 0.853 | -0.07139 |
| ALL | OPP_2 | 8106 | 14 | 0.4647 | 0.4775 | -0.0558 | [-0.0759,-0.0365] | 1.000 | -0.00240 |
| NBA | OPP_2 | 7803 | 13 | 0.4651 | 0.4772 | -0.0545 | [-0.0761,-0.0342] | 1.000 | -0.00078 |
| NCAAB | OPP_2 | 303 | 9 | 0.4554 | 0.4868 | -0.0900 | [-0.2327,0.0366] | 1.000 | -0.04450 |
| ALL | MODEL_EDGE_3 | 12557 | 17 | 0.4441 | 0.4462 | -0.0382 | [-0.0625,-0.0138] | 1.000 | -0.00070 |
| NBA | MODEL_EDGE_3 | 6369 | 16 | 0.3578 | 0.3607 | -0.0499 | [-0.0827,-0.0170] | 1.000 | -0.00169 |
| NCAAB | MODEL_EDGE_3 | 5194 | 17 | 0.4911 | 0.4937 | -0.0348 | [-0.0774,0.0065] | 1.000 | -0.00163 |
| NHL | MODEL_EDGE_3 | 994 | 14 | 0.7515 | 0.7454 | -0.0133 | [-0.0589,0.0301] | 0.942 | -0.00619 |
| ALL | MODEL_EDGE_5 | 8603 | 17 | 0.4436 | 0.4457 | -0.0399 | [-0.0702,-0.0095] | 1.000 | -0.00119 |
| NBA | MODEL_EDGE_5 | 4072 | 16 | 0.3615 | 0.3659 | -0.0549 | [-0.1005,-0.0111] | 1.000 | -0.00110 |
| NCAAB | MODEL_EDGE_5 | 3920 | 17 | 0.4857 | 0.4858 | -0.0318 | [-0.0825,0.0153] | 1.000 | -0.00261 |
| NHL | MODEL_EDGE_5 | 611 | 14 | 0.7201 | 0.7202 | -0.0240 | [-0.0791,0.0338] | 0.955 | -0.00454 |
| ALL | MODEL_EDGE_8 | 4949 | 17 | 0.4445 | 0.4462 | -0.0405 | [-0.0823,0.0032] | 1.000 | -0.00239 |
| NBA | MODEL_EDGE_8 | 2103 | 16 | 0.3728 | 0.3695 | -0.0362 | [-0.0977,0.0253] | 0.984 | -0.00226 |
| NCAAB | MODEL_EDGE_8 | 2583 | 17 | 0.4832 | 0.4853 | -0.0376 | [-0.0979,0.0214] | 0.990 | -0.00541 |
| NHL | MODEL_EDGE_8 | 263 | 14 | 0.6388 | 0.6754 | -0.0804 | [-0.1808,0.0136] | 1.000 | -0.01274 |

## 4. Maker fill-conditional simulation (shadow_sim.parquet; diagnostic)

- source=research/freebuff_runs/fbq404_work/shadow_sim.parquet; rows=9989; tickers=5053; dates=10 (<15 dates diagnostic only=True); arm overlap={"SAME_1": 1631, "OPP_1": 1629, "SAME_2": 1626, "OPP_2": 1627, "MODEL_EDGE_3": 2585, "MODEL_EDGE_5": 1957, "MODEL_EDGE_8": 1359}.

| arm | posting | n | filled | fill rate | y_all | y_fill | adverse vs all | maker ROI fill | ROI CI(gid) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| SAME_1 | bid | 1631 | 167 | 0.102 | 0.5052 | 0.5449 | 0.0397 | 0.0354 | [-0.0603,0.1368] |
| SAME_1 | bid1c | 1631 | 409 | 0.251 | 0.5052 | 0.5037 | -0.0015 | -0.0025 | [-0.0794,0.0657] |
| OPP_1 | bid | 1629 | 235 | 0.144 | 0.4960 | 0.5234 | 0.0274 | -0.0902 | [-0.1977,0.0056] |
| OPP_1 | bid1c | 1629 | 462 | 0.284 | 0.4960 | 0.4978 | 0.0018 | -0.0790 | [-0.1697,0.0017] |
| SAME_2 | bid | 1626 | 167 | 0.103 | 0.5043 | 0.5449 | 0.0406 | 0.0354 | [-0.0603,0.1368] |
| SAME_2 | bid1c | 1626 | 407 | 0.250 | 0.5043 | 0.5012 | -0.0031 | -0.0065 | [-0.0902,0.0629] |
| OPP_2 | bid | 1627 | 235 | 0.144 | 0.4960 | 0.5234 | 0.0274 | -0.0902 | [-0.1977,0.0056] |
| OPP_2 | bid1c | 1627 | 462 | 0.284 | 0.4960 | 0.4978 | 0.0018 | -0.0790 | [-0.1697,0.0017] |
| MODEL_EDGE_3 | bid | 2585 | 320 | 0.124 | 0.4662 | 0.5687 | 0.1026 | 0.0522 | [-0.0532,0.1562] |
| MODEL_EDGE_3 | bid1c | 2585 | 613 | 0.237 | 0.4662 | 0.5090 | 0.0428 | 0.0013 | [-0.0816,0.0780] |
| MODEL_EDGE_5 | bid | 1957 | 269 | 0.137 | 0.4655 | 0.5651 | 0.0995 | 0.0444 | [-0.0805,0.1715] |
| MODEL_EDGE_5 | bid1c | 1957 | 479 | 0.245 | 0.4655 | 0.5115 | 0.0460 | 0.0029 | [-0.0928,0.0902] |
| MODEL_EDGE_8 | bid | 1359 | 212 | 0.156 | 0.4628 | 0.5613 | 0.0985 | 0.0328 | [-0.1163,0.1880] |
| MODEL_EDGE_8 | bid1c | 1359 | 346 | 0.255 | 0.4628 | 0.4971 | 0.0343 | -0.0322 | [-0.1544,0.0881] |

## 5. Multiplicity & gates

- Formal tests=406 (hist + F3 ROI/calibration + maker), B=2000 game- and ET-date-clustered bootstrap; BH<=0.05 gid=30, BH<=0.05 date=51, Holm<=0.05 gid=0.
- **EDGE gate -> FAIL**; **DEPLOYABLE FIX gate -> FAIL**.

## 6. Frozen evaluator + blind recompute

- Primary F3 variant `FBQ571_PRIMARY_STAR_JUMP_LAG` rows=6107 dates=9; metrics={"n": 6107.0, "n_priced": 6107.0, "hit_rate": 0.45849, "roi_pre_fee": -0.085691, "roi_post_fee": -0.122358, "p_value_roi_post_fee_le0": 1.0, "brier_model": 0.133314, "brier_market": 0.131734, "brier_skill_vs_market": -0.011992, "log_loss": 0.42842}; error=None.
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 6107, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-10 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 6107.0, "claimed": 6107.0, "units": "count", "recomputed": 6107, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.45849, "claimed": 0.45849, "units": "fraction", "recomputed": 0.45849026, "diff": 2.6e-07, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.122358, "claimed": -0.122358, "units": "fraction", "recomputed": -0.12235757, "diff": 4.3e-07, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.133314, "claimed": 0.133314, "units": "fraction", "recomputed": 0.13331404, "diff": 4e-08, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"]}. Temporary prediction dumps were deleted after the run.

## 7. Limitations & disclosures

- Historical T-90m..T-5m minute-scale Kalshi quote trajectories do not exist in allowed F1/F2 inputs; data/odds_hist.db prop_lines is sparse and coarse (most events have a single near-tip snapshot), so F1/F2 tests use pregame real-vig consensus close B1_market_close plus strictly-prior lineup-lock/scratch and line-movement proxies.
- No timestamped T-90 lineup/inactive feed exists for 2023-2025 seasons in allowed inputs; NBA lineup lock uses the pregame starter flag plus prior-minutes expected-starter/top-2 teammate scratch proxies, NHL uses pregame backup-goalie/prior-TOI proxies, and NFL uses prior snap/target role and return-from-absence proxies. These are proxies, not official inactive announcements.
- F3 quote_time_log snapshots are ~30 minutes apart (and stop before tip for some series), so sub-15-minute transient repricing lag cannot be directly observed; star-jump stale arms cover fewer ET dates than the global 15+ date F3 coverage gate.
- NFL formal B1_market_close folds only exist for 2023-2025 prop contracts; full 2020-2025 chronological expanding NFL audit uses fs_nfl_dataset outcome vs prior-mean baseline and is descriptive only (no prop market price for 2020-2022).
- Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet covering 10 ET dates (<15), so maker ROI/AS cells are diagnostic only and cannot satisfy the 15+ ET-date gate.
- F3 DNP exclusion depends on box-score player-name matching; unmapped names are retained (NCAAB totals/spreads/games have no DNP filter).
- DuckDB/NumPy/SciPy local compute only; zero translated_main_fair rows; zero live wiring or trading API calls.
- Read-only SQLite only on `data/odds_hist.db` (URI mode=ro); no master.db/pm.db/snapshots.db; no live wiring/APIs/secrets/bets; no git commit or push.

## 8. Artifacts

- Script: `research/freebuff_runs/fbq571_env_sub15m_lineup_lock_kalshi_repricing_latency.py`
- Report: `research/freebuff_runs/fbq571_env_sub15m_lineup_lock_kalshi_repricing_latency.md`
- Metrics: `research/freebuff_runs/fbq571_env_sub15m_lineup_lock_kalshi_repricing_latency.json`
- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`
- Shared read-only inputs: `research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`, `research/forward_tracker/results.jsonl`, `data/odds_hist.db`.
- Why it missed / next hypothesis: minute-scale historical quote trajectories and timestamped lineup-lock/inactive feeds for F1/F2 are absent in allowed inputs; F3 quote_time_log cadence is ~30 min so <15m transient lag cannot be observed directly. Next test should use a true sub-5-minute orderbook recorder with timestamped official lineup/inactive feeds.
