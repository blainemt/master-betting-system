# FBQ-565 — Compounding Architecture: 2-Stage & 3-Stage Asymmetric Rollover (Profit-Skim Ratchet) vs Fractional-Kelly Under Exact Kalshi Ceil Fees

- Study: **FBQ-565**; generated: 2026-12-25T10:40:24; seed: 565; bootstrap B: 2000 (trajectory bootstrap B: 2000).
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Data & coverage

- F3 global audit: **50,294** unique real-Kalshi tickers over **20** ET dates (2026-12-03..2026-12-25); settled legs **28,906** over **20** ET dates; 15+ date / 23k+ leg gate=**True**.
- F3 T-45 nearest snapshot panel (both sides, real asks, spread<=0.05, DNP excluded, Nov 28-29 excluded): rows=**56,238**, tickers=28,119, ET dates=**18** (2026-12-03..2026-12-25), DNP excluded rows=478 (NBA pairs=1903, NHL pairs=906), model_p present rate=0.908.
- Corporate/guardrail audit: zero `translated_main_fair` rows used (available banned rows=631,421); real-vig consensus_main historical closes and real Kalshi asks only; zero SQLite files opened (all derived parquet/csv/json/jsonl/pkl); ET `slate_date` UTC->America/New_York everywhere; maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).
- Historical F1/F2 real-vig consensus close panel rows=**129,279**: NBA=73,943, NHL=14,298, NFL=41,038; fold gid overlaps=[0].
- Creative pre-tip PBP/DuckDB candidate variables (t2735u): NBA prior-10 player shot-profile rolling from `ppa001_features.parquet` (rim share, corner-3 share, PPS, assisted-3PM share, opponent-defense PPS); NHL prior-10 PBP shot/chance rolling from `fs_nhl_dataset.parquet` (goals, SOG, ICF, IFF, CF, PP share); NFL prior-5 team PBP rolling from play-by-play (pass rate, red-zone TD rate, goal-line rush share, 4th-down go rate, EPA/play) plus opponent EPA allowed. All are strictly prior-game (shifted) features.

## 2. Historical F1/F2 OOS vs B1_market_close (real-vig consensus close)

dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.

| fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid(Brier) |
|---|---|---|---|---:|---:|---|---:|---:|
| F1 | ALL | M_CLOSE | ALL | 42116 | 0.00014 | [-0.00003,0.00030] | 0.00028 | 0.277 |
| F1 | ALL | M_CLOSE | BAND_35_65 | 39322 | 0.00015 | [-0.00002,0.00032] | 0.00031 | 0.259 |
| F1 | ALL | M_CORE | ALL | 42116 | -0.00013 | [-0.00044,0.00017] | -0.00026 | 0.726 |
| F1 | ALL | M_CORE | BAND_35_65 | 39322 | -0.00012 | [-0.00045,0.00021] | -0.00025 | 0.730 |
| F1 | ALL | M_T2735U | ALL | 42116 | -0.00003 | [-0.00038,0.00031] | -0.00005 | 1.000 |
| F1 | ALL | M_T2735U | BAND_35_65 | 39322 | -0.00006 | [-0.00041,0.00030] | -0.00013 | 0.983 |
| F1 | ALL | M_T2735U_GBDT | ALL | 42116 | -0.00078 | [-0.00140,-0.00019] | -0.00164 | 0.098 |
| F1 | ALL | M_T2735U_GBDT | BAND_35_65 | 39322 | -0.00076 | [-0.00138,-0.00015] | -0.00157 | 0.098 |
| F2 | ALL | M_CLOSE | ALL | 41652 | 0.00034 | [0.00017,0.00051] | 0.00068 | 0.017 |
| F2 | ALL | M_CLOSE | BAND_35_65 | 40721 | 0.00033 | [0.00015,0.00050] | 0.00067 | 0.023 |
| F2 | ALL | M_CORE | ALL | 41652 | 0.00026 | [0.00003,0.00049] | 0.00054 | 0.144 |
| F2 | ALL | M_CORE | BAND_35_65 | 40721 | 0.00024 | [0.00001,0.00047] | 0.00050 | 0.163 |
| F2 | ALL | M_T2735U | ALL | 41652 | 0.00024 | [-0.00009,0.00058] | 0.00050 | 0.360 |
| F2 | ALL | M_T2735U | BAND_35_65 | 40721 | 0.00024 | [-0.00009,0.00056] | 0.00049 | 0.383 |
| F2 | ALL | M_T2735U_GBDT | ALL | 41652 | -0.00061 | [-0.00120,-0.00002] | -0.00125 | 0.163 |
| F2 | ALL | M_T2735U_GBDT | BAND_35_65 | 40721 | -0.00064 | [-0.00126,-0.00007] | -0.00132 | 0.146 |
| F1 | NBA | M_CLOSE | ALL | 25256 | 0.00025 | [-0.00002,0.00051] | 0.00053 | 0.212 |
| F1 | NBA | M_CLOSE | BAND_35_65 | 24623 | 0.00021 | [-0.00005,0.00049] | 0.00042 | 0.341 |
| F1 | NBA | M_CORE | ALL | 25256 | -0.00000 | [-0.00039,0.00036] | 0.00002 | 1.000 |
| F1 | NBA | M_CORE | BAND_35_65 | 24623 | -0.00005 | [-0.00044,0.00035] | -0.00010 | 1.000 |
| F1 | NBA | M_T2735U | ALL | 25256 | 0.00000 | [-0.00037,0.00037] | 0.00002 | 1.000 |
| F1 | NBA | M_T2735U | BAND_35_65 | 24623 | -0.00004 | [-0.00041,0.00037] | -0.00008 | 1.000 |
| F1 | NBA | M_T2735U_GBDT | ALL | 25256 | -0.00078 | [-0.00128,-0.00030] | -0.00170 | 0.023 |
| F1 | NBA | M_T2735U_GBDT | BAND_35_65 | 24623 | -0.00067 | [-0.00117,-0.00017] | -0.00139 | 0.087 |
| F2 | NBA | M_CLOSE | ALL | 23975 | 0.00027 | [0.00001,0.00054] | 0.00055 | 0.161 |
| F2 | NBA | M_CLOSE | BAND_35_65 | 23468 | 0.00028 | [0.00002,0.00053] | 0.00056 | 0.154 |
| F2 | NBA | M_CORE | ALL | 23975 | 0.00039 | [0.00010,0.00068] | 0.00080 | 0.076 |
| F2 | NBA | M_CORE | BAND_35_65 | 23468 | 0.00039 | [0.00010,0.00067] | 0.00079 | 0.076 |
| F2 | NBA | M_T2735U | ALL | 23975 | 0.00036 | [0.00004,0.00067] | 0.00072 | 0.154 |
| F2 | NBA | M_T2735U | BAND_35_65 | 23468 | 0.00037 | [0.00006,0.00068] | 0.00076 | 0.114 |
| F2 | NBA | M_T2735U_GBDT | ALL | 23975 | 0.00009 | [-0.00021,0.00039] | 0.00017 | 0.829 |
| F2 | NBA | M_T2735U_GBDT | BAND_35_65 | 23468 | 0.00012 | [-0.00018,0.00042] | 0.00025 | 0.730 |
| F1 | NHL | M_CLOSE | ALL | 3035 | -0.00010 | [-0.00146,0.00125] | -0.00025 | 1.000 |
| F1 | NHL | M_CLOSE | BAND_35_65 | 2862 | -0.00001 | [-0.00132,0.00130] | -0.00005 | 1.000 |
| F1 | NHL | M_CORE | ALL | 3035 | -0.00043 | [-0.00189,0.00101] | -0.00101 | 0.829 |
| F1 | NHL | M_CORE | BAND_35_65 | 2862 | -0.00023 | [-0.00162,0.00112] | -0.00050 | 0.993 |
| F1 | NHL | M_T2735U | ALL | 3035 | -0.00082 | [-0.00252,0.00088] | -0.00182 | 0.693 |
| F1 | NHL | M_T2735U | BAND_35_65 | 2862 | -0.00073 | [-0.00245,0.00102] | -0.00158 | 0.726 |
| F1 | NHL | M_T2735U_GBDT | ALL | 3035 | -0.00224 | [-0.00552,0.00093] | -0.00542 | 0.441 |
| F1 | NHL | M_T2735U_GBDT | BAND_35_65 | 2862 | -0.00178 | [-0.00503,0.00161] | -0.00400 | 0.591 |
| F2 | NHL | M_CLOSE | ALL | 3093 | 0.00103 | [0.00007,0.00198] | 0.00218 | 0.154 |
| F2 | NHL | M_CLOSE | BAND_35_65 | 2875 | 0.00087 | [-0.00008,0.00185] | 0.00182 | 0.277 |
| F2 | NHL | M_CORE | ALL | 3093 | 0.00044 | [-0.00075,0.00167] | 0.00095 | 0.744 |
| F2 | NHL | M_CORE | BAND_35_65 | 2875 | 0.00025 | [-0.00102,0.00140] | 0.00053 | 0.953 |
| F2 | NHL | M_T2735U | ALL | 3093 | -0.00011 | [-0.00151,0.00123] | -0.00021 | 1.000 |
| F2 | NHL | M_T2735U | BAND_35_65 | 2875 | -0.00028 | [-0.00176,0.00109] | -0.00062 | 0.952 |
| F2 | NHL | M_T2735U_GBDT | ALL | 3093 | -0.00190 | [-0.00435,0.00060] | -0.00421 | 0.380 |
| F2 | NHL | M_T2735U_GBDT | BAND_35_65 | 2875 | -0.00145 | [-0.00397,0.00121] | -0.00300 | 0.561 |
| F1 | NFL | M_CLOSE | ALL | 13825 | -0.00011 | [-0.00028,0.00007] | -0.00021 | 0.561 |
| F1 | NFL | M_CLOSE | BAND_35_65 | 11837 | -0.00011 | [-0.00025,0.00003] | -0.00022 | 0.341 |
| F1 | NFL | M_CORE | ALL | 13825 | 0.00002 | [-0.00044,0.00048] | 0.00002 | 1.000 |
| F1 | NFL | M_CORE | BAND_35_65 | 11837 | 0.00006 | [-0.00040,0.00055] | 0.00013 | 1.000 |
| F1 | NFL | M_T2735U | ALL | 13825 | 0.00023 | [-0.00041,0.00090] | 0.00049 | 0.793 |
| F1 | NFL | M_T2735U | BAND_35_65 | 11837 | 0.00025 | [-0.00045,0.00093] | 0.00049 | 0.778 |
| F1 | NFL | M_T2735U_GBDT | ALL | 13825 | -0.00386 | [-0.00605,-0.00170] | -0.00834 | 0.017 |
| F1 | NFL | M_T2735U_GBDT | BAND_35_65 | 11837 | -0.00404 | [-0.00651,-0.00172] | -0.00860 | 0.017 |
| F2 | NFL | M_CLOSE | ALL | 14584 | -0.00001 | [-0.00004,0.00003] | -0.00002 | 0.952 |
| F2 | NFL | M_CLOSE | BAND_35_65 | 14378 | -0.00000 | [-0.00003,0.00003] | -0.00000 | 1.000 |
| F2 | NFL | M_CORE | ALL | 14584 | -0.00231 | [-0.00377,-0.00086] | -0.00505 | 0.023 |
| F2 | NFL | M_CORE | BAND_35_65 | 14378 | -0.00230 | [-0.00382,-0.00074] | -0.00499 | 0.023 |
| F2 | NFL | M_T2735U | ALL | 14584 | -0.00412 | [-0.00612,-0.00213] | -0.01210 | 0.017 |
| F2 | NFL | M_T2735U | BAND_35_65 | 14378 | -0.00392 | [-0.00595,-0.00188] | -0.01099 | 0.017 |
| F2 | NFL | M_T2735U_GBDT | ALL | 14584 | -0.00453 | [-0.00621,-0.00283] | -0.00930 | 0.017 |
| F2 | NFL | M_T2735U_GBDT | BAND_35_65 | 14378 | -0.00459 | [-0.00634,-0.00284] | -0.00945 | 0.017 |

NFL full multi-season chronological expanding WF folds 2020/2021-2025 (descriptive only; no prop market price exists for 2020-2022):

| test_season | train_seasons | n_train | n_test | dBrier vs train mean | dLogLoss vs train mean |
|---|---|---:|---:|---:|---:|
| 2021 | 2020 | 14774 | 17569 | 0.05638 | 0.18191 |
| 2022 | 2020,2021 | 32343 | 17573 | 0.05770 | 0.18048 |
| 2023 | 2020,2021,2022 | 49916 | 17423 | 0.05718 | 0.17796 |
| 2024 | 2020,2021,2022,2023 | 67339 | 17726 | 0.05446 | 0.16650 |
| 2025 | 2020,2021,2022,2023,2024 | 85065 | 18140 | 0.05713 | 0.16914 |

## 3. F3 Dec-2026 OOS real-ask arms (expanding date WF, exact ceil fee, DNP excluded)

- Expanding date-by-date WF fits=15 (initial 2 ET dates warm-up); OOS rows=52,546 over 15 ET dates.

| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | q_gid | dBrier | dLogLoss |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| ALL | ALL | 52546 | 15 | 0.5000 | 0.5093 | -0.0447 | [-0.0451,-0.0443] | 1.000 | -0.00040 | -0.00129 |
| NBA | ALL | 25380 | 14 | 0.5000 | 0.5081 | -0.0435 | [-0.0441,-0.0429] | 1.000 | -0.00032 | -0.00087 |
| NCAAB | ALL | 23630 | 15 | 0.5000 | 0.5107 | -0.0462 | [-0.0466,-0.0458] | 1.000 | -0.00050 | -0.00182 |
| NHL | ALL | 3536 | 12 | 0.5000 | 0.5082 | -0.0435 | [-0.0446,-0.0425] | 1.000 | -0.00024 | -0.00074 |
| ALL | BAND_35_65 | 3730 | 15 | 0.4828 | 0.4938 | -0.0602 | [-0.0684,-0.0518] | 1.000 | -0.00111 | -0.00237 |
| NBA | BAND_35_65 | 1161 | 14 | 0.4694 | 0.4863 | -0.0728 | [-0.0924,-0.0526] | 1.000 | -0.00166 | -0.00359 |
| NCAAB | BAND_35_65 | 2377 | 15 | 0.4897 | 0.4983 | -0.0551 | [-0.0633,-0.0463] | 1.000 | -0.00080 | -0.00168 |
| NHL | BAND_35_65 | 192 | 12 | 0.4792 | 0.4842 | -0.0497 | [-0.0969,-0.0022] | 1.000 | -0.00163 | -0.00351 |
| ALL | BAND_80_89 | 8244 | 15 | 0.8418 | 0.8492 | -0.0230 | [-0.0322,-0.0129] | 1.000 | -0.00042 | -0.00157 |
| NBA | BAND_80_89 | 4637 | 14 | 0.8408 | 0.8482 | -0.0232 | [-0.0350,-0.0110] | 1.000 | -0.00034 | -0.00124 |
| NCAAB | BAND_80_89 | 2911 | 15 | 0.8382 | 0.8510 | -0.0290 | [-0.0462,-0.0114] | 1.000 | -0.00064 | -0.00243 |
| NHL | BAND_80_89 | 696 | 12 | 0.8635 | 0.8482 | 0.0033 | [-0.0361,0.0399] | 0.730 | 0.00005 | -0.00010 |
| ALL | MODEL_EDGE_3 | 11809 | 15 | 0.4414 | 0.4435 | -0.0384 | [-0.0629,-0.0125] | 1.000 | -0.00065 | -0.00201 |
| NBA | MODEL_EDGE_3 | 6045 | 14 | 0.3581 | 0.3607 | -0.0489 | [-0.0845,-0.0122] | 1.000 | -0.00050 | -0.00101 |
| NCAAB | MODEL_EDGE_3 | 4937 | 15 | 0.4908 | 0.4942 | -0.0364 | [-0.0770,0.0047] | 1.000 | -0.00086 | -0.00328 |
| NHL | MODEL_EDGE_3 | 827 | 12 | 0.7557 | 0.7460 | -0.0086 | [-0.0604,0.0414] | 0.895 | -0.00052 | -0.00170 |
| ALL | MODEL_EDGE_5 | 8137 | 15 | 0.4421 | 0.4441 | -0.0399 | [-0.0713,-0.0080] | 1.000 | -0.00093 | -0.00273 |
| NBA | MODEL_EDGE_5 | 3886 | 14 | 0.3644 | 0.3679 | -0.0521 | [-0.0970,-0.0039] | 1.000 | -0.00072 | -0.00137 |
| NCAAB | MODEL_EDGE_5 | 3736 | 15 | 0.4847 | 0.4854 | -0.0329 | [-0.0825,0.0179] | 1.000 | -0.00123 | -0.00446 |
| NHL | MODEL_EDGE_5 | 515 | 12 | 0.7184 | 0.7201 | -0.0262 | [-0.0892,0.0348] | 1.000 | -0.00041 | -0.00042 |
| ALL | MODEL_EDGE_8 | 4710 | 15 | 0.4437 | 0.4455 | -0.0409 | [-0.0850,0.0028] | 1.000 | -0.00128 | -0.00369 |
| NBA | MODEL_EDGE_8 | 2008 | 14 | 0.3745 | 0.3711 | -0.0360 | [-0.0991,0.0304] | 1.000 | -0.00112 | -0.00227 |
| NCAAB | MODEL_EDGE_8 | 2474 | 15 | 0.4806 | 0.4844 | -0.0410 | [-0.1019,0.0234] | 1.000 | -0.00146 | -0.00510 |
| NHL | MODEL_EDGE_8 | 228 | 12 | 0.6535 | 0.6793 | -0.0643 | [-0.1697,0.0344] | 1.000 | -0.00068 | -0.00096 |
| ALL | REGIME_2_6 | 3248 | 15 | 0.6573 | 0.6464 | -0.0056 | [-0.0285,0.0157] | 0.952 | -0.00025 | -0.00122 |
| NBA | REGIME_2_6 | 1582 | 14 | 0.5430 | 0.5383 | -0.0196 | [-0.0526,0.0139] | 1.000 | -0.00024 | -0.00050 |
| NCAAB | REGIME_2_6 | 1196 | 15 | 0.7475 | 0.7311 | 0.0036 | [-0.0297,0.0363] | 0.726 | -0.00009 | -0.00126 |
| NHL | REGIME_2_6 | 470 | 12 | 0.8128 | 0.7945 | 0.0051 | [-0.0541,0.0604] | 0.730 | -0.00070 | -0.00354 |
| ALL | CAL_REGIME_2_6 | 366 | 11 | 0.6421 | 0.6517 | -0.0388 | [-0.1225,0.0380] | 1.000 | -0.00190 | -0.00748 |
| NBA | CAL_REGIME_2_6 | 53 | 3 | 0.3396 | 0.3804 | -0.1416 | [-0.4637,0.0692] | 1.000 | -0.00067 | -0.00283 |
| NCAAB | CAL_REGIME_2_6 | 304 | 11 | 0.6842 | 0.6954 | -0.0388 | [-0.1234,0.0434] | 1.000 | -0.00266 | -0.00999 |
| ALL | BAND_35_65_EDGE3 | 1441 | 15 | 0.5704 | 0.5703 | -0.0336 | [-0.0892,0.0244] | 1.000 | -0.00088 | -0.00184 |
| NBA | BAND_35_65_EDGE3 | 457 | 14 | 0.5799 | 0.5800 | -0.0335 | [-0.1143,0.0532] | 0.999 | -0.00137 | -0.00277 |
| NCAAB | BAND_35_65_EDGE3 | 906 | 15 | 0.5607 | 0.5614 | -0.0356 | [-0.1129,0.0478] | 1.000 | -0.00055 | -0.00119 |
| NHL | BAND_35_65_EDGE3 | 78 | 12 | 0.6282 | 0.6168 | -0.0135 | [-0.1860,0.1413] | 0.834 | -0.00188 | -0.00400 |
| ALL | BAND_80_89_EDGE3 | 1646 | 15 | 0.8451 | 0.8431 | -0.0132 | [-0.0381,0.0116] | 1.000 | -0.00084 | -0.00325 |
| NBA | BAND_80_89_EDGE3 | 586 | 14 | 0.8379 | 0.8398 | -0.0183 | [-0.0566,0.0189] | 1.000 | -0.00015 | -0.00054 |
| NCAAB | BAND_80_89_EDGE3 | 696 | 15 | 0.8405 | 0.8452 | -0.0205 | [-0.0611,0.0173] | 1.000 | -0.00178 | -0.00666 |
| NHL | BAND_80_89_EDGE3 | 364 | 12 | 0.8654 | 0.8445 | 0.0092 | [-0.0459,0.0584] | 0.684 | -0.00013 | -0.00110 |

## 4. Compounding architecture trajectories (discrete $10/$25/$100 tickets, exact ceil fees, start $2000)

Strategies: FLAT_KELLY_25/50 = fractional Kelly per leg with no rollover; ROLL2/ROLL3_SKIMxx = 2-stage or 3-stage full-payout rollover ladders per ET slate date, banking (skimming) 25%/35%/50% of each winning ladder's net profit into a never-decreased floor account while the remainder stays in the working bankroll (asymmetric: loss capped at stage-1 stake; only winning ladders skim). Bootstrap resamples ET slate dates with replacement (B=2000).

### 4a. Empirical real-F3 nominal +2%..+6% net-EV regime cells (descriptive; no verified positive edge found)

| cell | n_legs | dates | hit | mean ask | legs ROI ceil | strategy | median terminal wealth | p05 terminal | bust rate | median max DD | median floor | delta vs FLAT25 CI | q_date |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | FLAT_KELLY_25 | 1794.5 | 1609.6 | 0.000 | 0.142 | 0.0 | [n/a,n/a] | n/a |
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | FLAT_KELLY_50 | 1564.9 | 1186.8 | 0.000 | 0.295 | 0.0 | [-463.5,214.9] | n/a |
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | ROLL2_SKIM25 | 1801.1 | 1653.4 | 0.000 | 0.134 | 98.5 | [-129.5,135.0] | n/a |
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | ROLL2_SKIM35 | 1808.1 | 1658.6 | 0.000 | 0.131 | 136.4 | [-117.4,140.8] | 1.000 |
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | ROLL2_SKIM50 | 1818.2 | 1667.4 | 0.000 | 0.125 | 191.9 | [-105.1,148.3] | n/a |
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | ROLL3_SKIM25 | 1748.9 | 1607.3 | 0.000 | 0.154 | 79.9 | [-255.0,174.4] | n/a |
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | ROLL3_SKIM35 | 1755.7 | 1613.8 | 0.000 | 0.152 | 111.0 | [-244.8,176.2] | 0.919 |
| 35-65|MODEL_P_EV_2_6 | 61 | 13 | 0.541 | 0.599 | -0.126 | ROLL3_SKIM50 | 1764.9 | 1622.3 | 0.000 | 0.147 | 157.5 | [-236.2,183.3] | n/a |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | FLAT_KELLY_25 | 2067.9 | 1932.2 | 0.000 | 0.058 | 0.0 | [n/a,n/a] | n/a |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | FLAT_KELLY_50 | 2239.1 | 1834.4 | 0.000 | 0.121 | 0.0 | [-131.3,514.7] | n/a |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | ROLL2_SKIM25 | 1917.7 | 1774.6 | 0.000 | 0.093 | 120.0 | [-312.3,-23.6] | n/a |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | ROLL2_SKIM35 | 1917.9 | 1775.0 | 0.000 | 0.091 | 164.5 | [-310.0,-23.5] | 0.127 |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | ROLL2_SKIM50 | 1923.5 | 1780.8 | 0.000 | 0.087 | 231.7 | [-299.3,-27.5] | n/a |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | ROLL3_SKIM25 | 2195.5 | 1845.1 | 0.000 | 0.082 | 173.9 | [-117.8,328.7] | n/a |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | ROLL3_SKIM35 | 2183.9 | 1845.1 | 0.000 | 0.079 | 241.1 | [-118.6,372.8] | 0.791 |
| 35-65|CAL_EV_2_6 | 87 | 5 | 0.586 | 0.569 | -0.004 | ROLL3_SKIM50 | 2144.3 | 1845.1 | 0.000 | 0.078 | 299.2 | [-117.3,387.3] | n/a |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | FLAT_KELLY_25 | 1202.5 | 548.4 | 0.000 | 0.539 | 0.0 | [n/a,n/a] | n/a |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | FLAT_KELLY_50 | 609.2 | 132.3 | 0.000 | 0.819 | 0.0 | [-850.5,898.7] | n/a |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | ROLL2_SKIM25 | 1503.0 | 891.9 | 0.000 | 0.399 | 730.3 | [-553.4,812.8] | n/a |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | ROLL2_SKIM35 | 1558.2 | 967.2 | 0.000 | 0.363 | 930.5 | [-562.3,878.1] | 0.658 |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | ROLL2_SKIM50 | 1618.4 | 1053.9 | 0.000 | 0.322 | 1150.0 | [-597.2,942.5] | n/a |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | ROLL3_SKIM25 | 1302.9 | 719.0 | 0.000 | 0.460 | 652.9 | [-583.0,535.7] | n/a |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | ROLL3_SKIM35 | 1366.1 | 779.8 | 0.000 | 0.424 | 828.5 | [-637.5,605.0] | 0.869 |
| 80-89|MODEL_P_EV_2_6 | 400 | 15 | 0.845 | 0.850 | -0.020 | ROLL3_SKIM50 | 1446.2 | 861.2 | 0.000 | 0.379 | 1040.5 | [-650.8,723.3] | n/a |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | FLAT_KELLY_25 | 1734.3 | 1212.8 | 0.000 | 0.236 | 0.0 | [n/a,n/a] | n/a |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | FLAT_KELLY_50 | 1573.1 | 734.8 | 0.000 | 0.384 | 0.0 | [-509.8,424.9] | n/a |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | ROLL2_SKIM25 | 1740.7 | 1316.1 | 0.000 | 0.208 | 196.8 | [-340.4,324.9] | n/a |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | ROLL2_SKIM35 | 1740.8 | 1331.1 | 0.000 | 0.203 | 269.5 | [-346.7,327.4] | 1.000 |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | ROLL2_SKIM50 | 1750.1 | 1346.4 | 0.000 | 0.197 | 373.1 | [-351.1,339.3] | n/a |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | ROLL3_SKIM25 | 1879.7 | 1533.8 | 0.000 | 0.163 | 202.0 | [-204.1,454.3] | n/a |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | ROLL3_SKIM35 | 1878.9 | 1541.4 | 0.000 | 0.160 | 277.7 | [-206.7,454.7] | 0.724 |
| 80-89|CAL_EV_2_6 | 97 | 11 | 0.804 | 0.848 | -0.065 | ROLL3_SKIM50 | 1880.1 | 1547.9 | 0.000 | 0.156 | 385.4 | [-220.2,470.9] | n/a |

### 4b. Counterfactual mechanism simulation (exact ceil fees; clearly NOT a market ROI/EDGE claim)

Asks drawn from actual F3 OOS ask distribution per band; p_true = cost*(1+EV) so the simulated leg set has a known +2/+4/+6% net-of-fee EV before outcome noise; 24 synthetic ET dates x 8 legs, B=2000 ET-date bootstrap.

| cell | n_legs | dates | mean ask | strategy | median terminal wealth | p05 terminal | bust rate | median max DD | median floor | delta vs FLAT25 CI | q_date |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|
| 35-65|EV_2pct | 192 | 24 | 0.490 | FLAT_KELLY_25 | 1980.2 | 1884.3 | 0.000 | 0.046 | 0.0 | [n/a,n/a] | n/a |
| 35-65|EV_2pct | 192 | 24 | 0.490 | FLAT_KELLY_50 | 1927.0 | 1637.9 | 0.000 | 0.116 | 0.0 | [-314.7,243.5] | n/a |
| 35-65|EV_2pct | 192 | 24 | 0.490 | ROLL2_SKIM25 | 2005.6 | 1865.3 | 0.000 | 0.050 | 83.0 | [-170.8,215.2] | n/a |
| 35-65|EV_2pct | 192 | 24 | 0.490 | ROLL2_SKIM35 | 2008.8 | 1866.9 | 0.000 | 0.048 | 114.1 | [-169.5,222.0] | n/a |
| 35-65|EV_2pct | 192 | 24 | 0.490 | ROLL2_SKIM50 | 2012.0 | 1868.3 | 0.000 | 0.046 | 160.9 | [-166.3,217.6] | n/a |
| 35-65|EV_2pct | 192 | 24 | 0.490 | ROLL3_SKIM25 | 1851.2 | 1743.3 | 0.000 | 0.086 | 32.2 | [-298.8,17.3] | n/a |
| 35-65|EV_2pct | 192 | 24 | 0.490 | ROLL3_SKIM35 | 1851.5 | 1743.2 | 0.000 | 0.086 | 44.4 | [-297.4,19.9] | n/a |
| 35-65|EV_2pct | 192 | 24 | 0.490 | ROLL3_SKIM50 | 1851.5 | 1743.6 | 0.000 | 0.085 | 61.6 | [-295.9,23.5] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | FLAT_KELLY_25 | 2209.6 | 1951.7 | 0.000 | 0.062 | 0.0 | [n/a,n/a] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | FLAT_KELLY_50 | 2537.9 | 1844.3 | 0.000 | 0.145 | 0.0 | [-187.7,1051.4] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | ROLL2_SKIM25 | 2072.4 | 1732.9 | 0.000 | 0.102 | 283.6 | [-409.6,143.0] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | ROLL2_SKIM35 | 2079.8 | 1731.5 | 0.000 | 0.099 | 391.6 | [-401.9,146.3] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | ROLL2_SKIM50 | 2087.1 | 1742.1 | 0.000 | 0.095 | 541.3 | [-400.0,160.7] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | ROLL3_SKIM25 | 1945.0 | 1510.6 | 0.000 | 0.152 | 227.8 | [-714.0,313.8] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | ROLL3_SKIM35 | 1931.0 | 1515.1 | 0.000 | 0.152 | 308.7 | [-711.9,304.0] | n/a |
| 35-65|EV_4pct | 192 | 24 | 0.496 | ROLL3_SKIM50 | 1910.7 | 1522.7 | 0.000 | 0.151 | 410.0 | [-705.2,296.5] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | FLAT_KELLY_25 | 1767.8 | 1374.4 | 0.000 | 0.207 | 0.0 | [n/a,n/a] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | FLAT_KELLY_50 | 1478.5 | 849.0 | 0.000 | 0.406 | 0.0 | [-592.5,513.7] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | ROLL2_SKIM25 | 1719.6 | 1292.4 | 0.000 | 0.242 | 290.1 | [-502.5,559.9] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | ROLL2_SKIM35 | 1728.0 | 1302.0 | 0.000 | 0.235 | 396.0 | [-487.2,564.6] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | ROLL2_SKIM50 | 1742.1 | 1331.0 | 0.000 | 0.225 | 538.5 | [-480.7,537.9] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | ROLL3_SKIM25 | 1707.8 | 1184.3 | 0.000 | 0.273 | 253.2 | [-667.4,997.8] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | ROLL3_SKIM35 | 1725.7 | 1197.9 | 0.000 | 0.264 | 350.7 | [-652.8,882.7] | n/a |
| 35-65|EV_6pct | 192 | 24 | 0.487 | ROLL3_SKIM50 | 1750.8 | 1219.2 | 0.000 | 0.253 | 487.8 | [-634.2,820.4] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | FLAT_KELLY_25 | 2114.7 | 1783.1 | 0.000 | 0.092 | 0.0 | [n/a,n/a] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | FLAT_KELLY_50 | 2209.8 | 1748.3 | 0.000 | 0.162 | 0.0 | [-151.8,564.2] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | ROLL2_SKIM25 | 2014.2 | 1705.0 | 0.000 | 0.114 | 286.2 | [-289.4,98.5] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | ROLL2_SKIM35 | 2003.4 | 1723.8 | 0.000 | 0.110 | 381.0 | [-289.9,101.3] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | ROLL2_SKIM50 | 2017.1 | 1733.3 | 0.000 | 0.103 | 511.5 | [-295.9,101.3] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | ROLL3_SKIM25 | 1941.1 | 1657.2 | 0.000 | 0.128 | 267.6 | [-388.1,79.4] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | ROLL3_SKIM35 | 1952.8 | 1665.8 | 0.000 | 0.122 | 362.5 | [-388.0,83.7] | n/a |
| 80-89|EV_2pct | 192 | 24 | 0.852 | ROLL3_SKIM50 | 1977.8 | 1677.4 | 0.000 | 0.114 | 496.0 | [-376.8,91.0] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | FLAT_KELLY_25 | 2769.0 | 1895.3 | 0.000 | 0.146 | 0.0 | [n/a,n/a] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | FLAT_KELLY_50 | 4139.4 | 1788.6 | 0.000 | 0.313 | 0.0 | [-209.9,6802.0] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | ROLL2_SKIM25 | 2511.5 | 1713.8 | 0.000 | 0.144 | 608.7 | [-769.1,153.4] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | ROLL2_SKIM35 | 2465.3 | 1736.1 | 0.000 | 0.143 | 821.9 | [-821.3,121.9] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | ROLL2_SKIM50 | 2403.3 | 1764.5 | 0.000 | 0.139 | 1093.8 | [-932.6,87.9] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | ROLL3_SKIM25 | 2542.1 | 1760.6 | 0.000 | 0.149 | 596.1 | [-797.8,233.0] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | ROLL3_SKIM35 | 2513.6 | 1778.9 | 0.000 | 0.144 | 808.6 | [-828.4,218.3] | n/a |
| 80-89|EV_4pct | 192 | 24 | 0.850 | ROLL3_SKIM50 | 2469.9 | 1802.9 | 0.000 | 0.138 | 1084.3 | [-870.5,175.2] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | FLAT_KELLY_25 | 3289.2 | 1790.2 | 0.000 | 0.230 | 0.0 | [n/a,n/a] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | FLAT_KELLY_50 | 4862.2 | 1303.3 | 0.000 | 0.487 | 0.0 | [-667.2,18509.5] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | ROLL2_SKIM25 | 2686.6 | 1543.0 | 0.000 | 0.235 | 885.3 | [-2242.9,229.6] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | ROLL2_SKIM35 | 2622.3 | 1582.1 | 0.000 | 0.220 | 1143.7 | [-2452.9,198.1] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | ROLL2_SKIM50 | 2544.9 | 1593.4 | 0.000 | 0.201 | 1437.0 | [-2797.0,177.5] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | ROLL3_SKIM25 | 2929.8 | 1655.6 | 0.000 | 0.226 | 911.9 | [-1988.4,787.8] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | ROLL3_SKIM35 | 2807.0 | 1664.0 | 0.000 | 0.211 | 1157.5 | [-2303.2,663.5] | n/a |
| 80-89|EV_6pct | 192 | 24 | 0.850 | ROLL3_SKIM50 | 2669.9 | 1688.0 | 0.000 | 0.197 | 1449.6 | [-2635.2,482.1] | n/a |

## 5. Maker fill-conditional simulation (shadow_sim.parquet; diagnostic)

- source=research/freebuff_runs/fbq404_work/shadow_sim.parquet; rows=9989; tickers=5053; dates=10 (<15 dates diagnostic only=True).

| arm | posting | n | filled | fill rate | y_all | y_fill | adverse vs all | maker ROI fill | ROI CI(gid) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| ALL | bid | 9950 | 1244 | 0.125 | 0.5052 | 0.5273 | 0.0221 | -0.0101 | [-0.0594,0.0444] |
| ALL | bid1c | 9950 | 2490 | 0.250 | 0.5052 | 0.5104 | 0.0052 | -0.0180 | [-0.0518,0.0159] |
| BAND_35_65 | bid | 1789 | 351 | 0.196 | 0.4891 | 0.4872 | -0.0019 | -0.0174 | [-0.1558,0.1112] |
| BAND_35_65 | bid1c | 1789 | 528 | 0.295 | 0.4891 | 0.4773 | -0.0118 | -0.0344 | [-0.1283,0.0588] |
| BAND_80_89 | bid | 1441 | 169 | 0.117 | 0.8494 | 0.8580 | 0.0086 | 0.0088 | [-0.0564,0.0705] |
| BAND_80_89 | bid1c | 1441 | 396 | 0.275 | 0.8494 | 0.8662 | 0.0168 | 0.0148 | [-0.0203,0.0498] |
| MODEL_EDGE_3 | bid | 2587 | 321 | 0.124 | 0.4662 | 0.5670 | 0.1008 | 0.0483 | [-0.0600,0.1523] |
| MODEL_EDGE_3 | bid1c | 2587 | 614 | 0.237 | 0.4662 | 0.5081 | 0.0420 | -0.0008 | [-0.0770,0.0789] |
| MODEL_EDGE_5 | bid | 1959 | 270 | 0.138 | 0.4655 | 0.5630 | 0.0974 | 0.0397 | [-0.0940,0.1681] |
| MODEL_EDGE_5 | bid1c | 1959 | 480 | 0.245 | 0.4655 | 0.5104 | 0.0449 | 0.0002 | [-0.0991,0.0919] |
| MODEL_EDGE_8 | bid | 1361 | 213 | 0.157 | 0.4629 | 0.5587 | 0.0958 | 0.0270 | [-0.1262,0.1820] |
| MODEL_EDGE_8 | bid1c | 1361 | 347 | 0.255 | 0.4629 | 0.4957 | 0.0328 | -0.0358 | [-0.1585,0.0810] |
| REGIME_2_6 | bid | 591 | 66 | 0.112 | 0.6785 | 0.6818 | 0.0033 | 0.0712 | [-0.0633,0.2048] |
| REGIME_2_6 | bid1c | 591 | 142 | 0.240 | 0.6785 | 0.6620 | -0.0165 | 0.0355 | [-0.0565,0.1247] |
| CAL_REGIME_2_6 | bid | 62 | 16 | 0.258 | 0.5645 | 0.6875 | 0.1230 | n/a | [n/a,n/a] |
| CAL_REGIME_2_6 | bid1c | 62 | 19 | 0.306 | 0.5645 | 0.6842 | 0.1197 | n/a | [n/a,n/a] |
| BAND_35_65_EDGE3 | bid | 721 | 150 | 0.208 | 0.5451 | 0.5733 | 0.0283 | 0.0434 | [-0.1479,0.2245] |
| BAND_35_65_EDGE3 | bid1c | 721 | 213 | 0.295 | 0.5451 | 0.5587 | 0.0136 | -0.0049 | [-0.1507,0.1423] |
| BAND_80_89_EDGE3 | bid | 259 | 21 | 0.081 | 0.8456 | 0.9524 | 0.1068 | 0.1299 | [0.0084,0.2007] |
| BAND_80_89_EDGE3 | bid1c | 259 | 61 | 0.236 | 0.8456 | 0.8852 | 0.0397 | 0.0449 | [-0.0542,0.1288] |

## 6. Multiplicity & gates

- Formal tests=283 (hist + F3 ROI/calibration + maker + trajectory mechanism), B=2000 game- and ET-date clustered bootstrap; BH<=0.05 gid=28, BH<=0.05 date=51, Holm<=0.05 gid=0.
- **EDGE gate -> FAIL**; **DEPLOYABLE FIX gate -> FAIL**.
- Verified positive-edge regime audit: F3 taker ROI pass cells (CI>0, 15+ dates, BH q<=0.05)=0; F1/F2 beat-B1_market_close cells=0. Because no edge survives vs B1_market_close, the compounding-architecture comparison in Section 4 is a mechanism study, not an EDGE claim.

## 7. Frozen evaluator + blind recompute

- Primary F3 variant `FBQ565_PRIMARY_CAL_EV2_6_BAND` rows=366 dates=11; metrics={"n": 366.0, "n_priced": 366.0, "hit_rate": 0.642077, "roi_pre_fee": -0.077745, "roi_post_fee": -0.103989, "p_value_roi_post_fee_le0": 0.962019, "brier_model": 0.168893, "brier_market": 0.167149, "brier_skill_vs_market": -0.010431, "log_loss": 0.516459}; error=None.
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 366, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-05 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 366.0, "claimed": 366.0, "units": "count", "recomputed": 366, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.642077, "claimed": 0.642077, "units": "fraction", "recomputed": 0.6420765, "diff": -5e-07, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.103989, "claimed": -0.103989, "units": "fraction", "recomputed": -0.1039886, "diff": 4e-07, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.168893, "claimed": 0.168893, "units": "fraction", "recomputed": 0.16889277, "diff": -2.3e-07, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"]}. Temporary prediction dumps were deleted after the run.

## 8. Limitations & disclosures

- Compounding strategy architecture changes staking/rollover only, not the probability model: it cannot beat B1_market_close OOS on Brier/log-loss unless the underlying signal does, so the EDGE/DEPLOYABLE gate is decided by the F1/F2 OOS model-vs-market cells and F3 real-ask ROI.
- Historical F1/F2 panels use real-vig consensus closing probabilities (fs_nba_base nv_over; fs_nhl/fs_nfl contracts_features market_p); they are consensus closes, not executable Kalshi asks, so historical ROI is not claimed. F3 Dec-2026 uses real Kalshi asks with spread<=0.05, exact ceil taker fee, DNP excluded.
- F3 expanding date-by-date WF uses the earliest two settled ET dates as warm-up (expanding train, strict chronological test by ET slate_date); no date appears in both train and test.
- F3 DNP exclusion relies on box-score player-name matching (data/raw box score JSONs converted UTC->ET); NCAAB team markets (totals/spreads/games) have no player DNP filter.
- Compounding trajectories use discrete dollar tickets drawn from $10/$25/$100 tiers (target = kappa * Kelly fraction of working bankroll quantized to nearest tier multiple), starting bankroll <redacted> exact Kalshi ceil taker fees on each stage, and skim 25%/35%/50% of winning ladder net profit into a never-decreased floor account. Ladders are formed per ET slate date from chronologically sorted selected legs; row counts > 400 per cell are chronologically subsampled to 400 legs for trajectory compute.
- Real-F3 empirical +2%..+6% net-EV regime cells are nominal (model prob vs cost) regime selections; because no model beats B1_market_close, they are mechanism inputs, not verified positive-edge regimes. Counterfactual mechanism simulations inject a known EV and are explicitly NOT market ROI/EDGE claims.
- Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet covering 10 ET dates (<15), strict min ask<=L fill rule, maker fee ceil(0.0175*p*(1-p)*100)/100, adverse selection priced; maker cells are diagnostic only and cannot satisfy the 15+ ET-date gate.
- NFL full 2020-2025 chronological expanding WF is descriptive only (no prop market price exists for 2020-2022 in allowed inputs).
- Local DuckDB/NumPy/SciPy/sklearn compute only; zero translated_main_fair rows; zero SQLite opened; zero live wiring or trading API calls.
- Zero SQLite files were opened; zero live wiring/APIs/secrets/bets; no git commit or push.

## 9. Artifacts

- Script: `research/freebuff_runs/fbq565_strat_two_stage_compound_rollover_vs_flat_kelly_ruin.py`
- Report: `research/freebuff_runs/fbq565_strat_two_stage_compound_rollover_vs_flat_kelly_ruin.md`
- Metrics: `research/freebuff_runs/fbq565_strat_two_stage_compound_rollover_vs_flat_kelly_ruin.json`
- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`
- Shared read-only inputs: `research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `research/freebuff_runs/ppa001_cache/ppa001_features.parquet`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`, `research/forward_tracker/results.jsonl`.
