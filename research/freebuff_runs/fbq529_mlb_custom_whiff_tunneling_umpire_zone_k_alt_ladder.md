# FBQ-529: MLB Pitcher Whiff/CSW x Lineup Handedness K-Rate x Umpire Zone Expansion x Pitch-Count Leash -> Strikeout Alt-Ladders

Research only. Zero live wiring. Read-only derived parquets / JSON / CSV; no SQLite writes; no bets/orders/API calls; no secrets; no git commit/push. Local Python + NumPy + SciPy compute.

Generated: 2026-12-25T15:52:12.681973+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Coverage and CoS-064 guardrails

- Global Dec-2026 coverage gate=True: quote_time_log rows=2,951,200, unique legs=65,198, ET dates=23 (2026-12-03 18:00:00 .. 2026-12-25 22:30:00); results.jsonl rows=30,799 tickers=30,799; Nov 28-29 excluded.
- MLB inside Dec-2026 quote_time_log/results: rows=0/0 (no MLB games in Dec-2026). Per task clause for MLB, F1/F2/F3 use full multi-season chronological expanding WF on the 2026 MLB season real Kalshi KXMLBKS asks.
- 2026 MLB real Kalshi panel: raw mapped rows=31,815, DNP/unmatched excluded=429, valid result rows=31,386, result-vs-box inconsistencies=0, after spread<=0.05/ask filters=28,482, side rows=56,964, ET dates=184, games=2,379, pitchers=273; quote hours before tip median=0.25, p90=0.67; bands={'band35_65': 14812, 'band75_89': 9582}.
- Feature frame: rows=19,171 (starter-games 2023-2026), strictly prior-date causal features; doubleheader games share same ET date and never feed each other.
- CoS-064 Guardrail 1 (no synthetic/zero-vig): odds_hist.db MLB rows=0, fs_parlay_legs MLB rows=0, translated_main_fair used=0. All market baselines and ROIs use real Kalshi bid/ask quotes; exact ceil taker fee applied; spread<=0.05; DNP excluded.
- CoS-064 Guardrail 2 (ET joins): slate_date computed from UTC game times -> America/New_York everywhere; Nov 28-29 excluded; global Dec-2026 coverage audited above.
- CoS-064 Guardrail 3 (maker sim): shadow_sim rows=9,989, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, MLB rows=0, maker_simulator present=True; no MLB shadow rows -> maker ROI / |Delta_AS| not estimable, no maker claim made.

## 2. Features and walk-forward folds

- Feature sets: {'NB2_BASE': 30, 'NB2_MECH': 76, 'NB2_CREATIVE': 98} (BASE core prior form/context; MECH + whiff/CSW, zone/called-strike, velo, pitch-count leash, umpire expansion, lineup-handedness-adjusted K-rate, park; CREATIVE + 22 t2735u interactions).
- Creative t2735u candidates: c_whiff_x_opp_k, c_csw_x_ump_exp, c_whiff_x_ump_exp, c_krate_x_leash, c_velo_x_whiff_trend, c_contact_x_opp_k, c_platoon_x_k, c_ump_x_k, c_leash_pressure, c_oz_called_x_ump, c_xwoba_x_opp_k, c_recent_k_x_opp, c_temp_x_k, c_park_x_ump, c_whiff_x_csw, c_lu_whiff_x_pit_whiff, c_rest_x_pitches, c_lineup_k_x_platoon, c_leash_x_ump, c_csw_x_opp_k, c_k_l5_x_ump, c_xwoba_x_park.
- Model: NB2 count regression (log link, offset log expected BF), analytic-gradient L-BFGS-B with L2 penalty; survival P(K>=k) prices YES rungs, 1-P prices NO sides; feature scaler fit on train only.
- F1: window=['2026-04-01', '2026-06-15'], train_seasons=[2023, 2024], n_train=9,571, n_test_sides=3,662 (pitcher-games=1,831, games=986, ET dates=76), train_max=2024-09-29 < test_min=2026-04-01, gid_overlap=0.
- F2: window=['2026-06-16', '2026-08-15'], train_seasons=[2023, 2024, 2025], n_train=14,370, n_test_sides=2,834 (pitcher-games=1,415, games=759, ET dates=58), train_max=2025-09-28 < test_min=2026-06-16, gid_overlap=0.
- F3: window=['2026-08-16', '2026-10-31'], train_seasons=[2023, 2024, 2025], 2026_before=2026-08-16, n_train=18,035, n_test_sides=2,070 (pitcher-games=1,035, games=558, ET dates=43), train_max=2026-08-15 < test_min=2026-08-16, gid_overlap=0.

## 3. Historical multi-season outcome WF (supplemental calibration skill; no free historical MLB prop prices)

Note: S1 (train 2023 -> test 2024) is a cold-start warm-up fold because 2023 is the first season in the local window and has no 2022 prior-season history; prior-season features are near-constant in 2023 training rows. S2 and S3 have mature prior-season history.

| fold | test | n_test | variant | Brier pooled | LogLoss pooled | Brier league-prior | LogLoss league-prior | actual mean K |
|---|---|---:|---|---:|---:|---:|---:|---:|
| S1 | 2024 | 4789 | NB2_BASE | 0.1760 | 0.6357 | 0.1157 | 0.3651 | 4.836 |
| S1 | 2024 | 4789 | NB2_MECH | 0.2270 | 1.0046 | 0.1157 | 0.3651 | 4.836 |
| S1 | 2024 | 4789 | NB2_CREATIVE | 0.2117 | 0.8892 | 0.1157 | 0.3651 | 4.836 |
| S2 | 2025 | 4799 | NB2_BASE | 0.1048 | 0.3325 | 0.1150 | 0.3638 | 4.790 |
| S2 | 2025 | 4799 | NB2_MECH | 0.1040 | 0.3304 | 0.1150 | 0.3638 | 4.790 |
| S2 | 2025 | 4799 | NB2_CREATIVE | 0.1040 | 0.3304 | 0.1150 | 0.3638 | 4.790 |
| S3 | 2026 | 4801 | NB2_BASE | 0.1027 | 0.3257 | 0.1160 | 0.3660 | 4.690 |
| S3 | 2026 | 4801 | NB2_MECH | 0.1009 | 0.3202 | 0.1160 | 0.3660 | 4.690 |
| S3 | 2026 | 4801 | NB2_CREATIVE | 0.1006 | 0.3193 | 0.1160 | 0.3660 | 4.690 |

## 4. F1/F2/F3 OOS vs B1_market_close (real Kalshi mid) and real ask

Clustered 95% CI (gid + ET-date), B=2000; gain>0 = model better than baseline.

| fold | band | variant | metric | baseline | cluster | n | model | base | gain | 95% CI | q_BH |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|
| F1 | band35_65 | NB2_BASE | brier | B1_market_close_mid | gid | 189 | 0.2359 | 0.2348 | -0.0010 | [-0.0174, +0.0157] | 0.9286 |
| F1 | band35_65 | NB2_BASE | brier | B1_market_close_mid | date | 189 | 0.2359 | 0.2348 | -0.0010 | [-0.0143, +0.0136] | 0.9286 |
| F1 | band35_65 | NB2_BASE | brier | B1_real_ask | gid | 189 | 0.2359 | 0.2352 | -0.0007 | [-0.0170, +0.0161] | 0.9286 |
| F1 | band35_65 | NB2_BASE | brier | B1_real_ask | date | 189 | 0.2359 | 0.2352 | -0.0007 | [-0.0139, +0.0139] | 0.9286 |
| F1 | band35_65 | NB2_BASE | logloss | B1_market_close_mid | gid | 189 | 0.6636 | 0.6621 | -0.0014 | [-0.0360, +0.0333] | 0.9286 |
| F1 | band35_65 | NB2_BASE | logloss | B1_market_close_mid | date | 189 | 0.6636 | 0.6621 | -0.0014 | [-0.0294, +0.0299] | 0.9286 |
| F1 | band35_65 | NB2_BASE | logloss | B1_real_ask | gid | 189 | 0.6636 | 0.6630 | -0.0006 | [-0.0354, +0.0343] | 0.9286 |
| F1 | band35_65 | NB2_BASE | logloss | B1_real_ask | date | 189 | 0.6636 | 0.6630 | -0.0006 | [-0.0286, +0.0308] | 0.9286 |
| F1 | band35_65 | NB2_MECH | brier | B1_market_close_mid | gid | 189 | 0.2458 | 0.2348 | -0.0109 | [-0.0318, +0.0096] | 0.9295 |
| F1 | band35_65 | NB2_MECH | brier | B1_market_close_mid | date | 189 | 0.2458 | 0.2348 | -0.0109 | [-0.0369, +0.0114] | 0.9286 |
| F1 | band35_65 | NB2_MECH | brier | B1_real_ask | gid | 189 | 0.2458 | 0.2352 | -0.0106 | [-0.0313, +0.0098] | 0.9286 |
| F1 | band35_65 | NB2_MECH | brier | B1_real_ask | date | 189 | 0.2458 | 0.2352 | -0.0106 | [-0.0369, +0.0118] | 0.9286 |
| F1 | band35_65 | NB2_MECH | logloss | B1_market_close_mid | gid | 189 | 0.6837 | 0.6621 | -0.0216 | [-0.0640, +0.0208] | 0.9286 |
| F1 | band35_65 | NB2_MECH | logloss | B1_market_close_mid | date | 189 | 0.6837 | 0.6621 | -0.0216 | [-0.0739, +0.0243] | 0.9286 |
| F1 | band35_65 | NB2_MECH | logloss | B1_real_ask | gid | 189 | 0.6837 | 0.6630 | -0.0208 | [-0.0632, +0.0212] | 0.9286 |
| F1 | band35_65 | NB2_MECH | logloss | B1_real_ask | date | 189 | 0.6837 | 0.6630 | -0.0208 | [-0.0741, +0.0256] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | brier | B1_market_close_mid | gid | 189 | 0.2433 | 0.2348 | -0.0085 | [-0.0282, +0.0120] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | brier | B1_market_close_mid | date | 189 | 0.2433 | 0.2348 | -0.0085 | [-0.0350, +0.0135] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | brier | B1_real_ask | gid | 189 | 0.2433 | 0.2352 | -0.0081 | [-0.0279, +0.0123] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | brier | B1_real_ask | date | 189 | 0.2433 | 0.2352 | -0.0081 | [-0.0347, +0.0142] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | logloss | B1_market_close_mid | gid | 189 | 0.6793 | 0.6621 | -0.0171 | [-0.0578, +0.0253] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | logloss | B1_market_close_mid | date | 189 | 0.6793 | 0.6621 | -0.0171 | [-0.0716, +0.0279] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | logloss | B1_real_ask | gid | 189 | 0.6793 | 0.6630 | -0.0163 | [-0.0568, +0.0258] | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | logloss | B1_real_ask | date | 189 | 0.6793 | 0.6630 | -0.0163 | [-0.0715, +0.0290] | 0.9286 |
| F1 | band75_89 | NB2_BASE | brier | B1_market_close_mid | gid | 393 | 0.1395 | 0.1391 | -0.0003 | [-0.0054, +0.0048] | 0.9286 |
| F1 | band75_89 | NB2_BASE | brier | B1_market_close_mid | date | 393 | 0.1395 | 0.1391 | -0.0003 | [-0.0060, +0.0057] | 0.9286 |
| F1 | band75_89 | NB2_BASE | brier | B1_real_ask | gid | 393 | 0.1395 | 0.1397 | +0.0003 | [-0.0052, +0.0059] | 0.9286 |
| F1 | band75_89 | NB2_BASE | brier | B1_real_ask | date | 393 | 0.1395 | 0.1397 | +0.0003 | [-0.0060, +0.0068] | 0.9286 |
| F1 | band75_89 | NB2_BASE | logloss | B1_market_close_mid | gid | 393 | 0.4524 | 0.4488 | -0.0037 | [-0.0199, +0.0119] | 0.9286 |
| F1 | band75_89 | NB2_BASE | logloss | B1_market_close_mid | date | 393 | 0.4524 | 0.4488 | -0.0037 | [-0.0218, +0.0157] | 0.9286 |
| F1 | band75_89 | NB2_BASE | logloss | B1_real_ask | gid | 393 | 0.4524 | 0.4509 | -0.0016 | [-0.0187, +0.0153] | 0.9286 |
| F1 | band75_89 | NB2_BASE | logloss | B1_real_ask | date | 393 | 0.4524 | 0.4509 | -0.0016 | [-0.0214, +0.0199] | 0.9286 |
| F1 | band75_89 | NB2_MECH | brier | B1_market_close_mid | gid | 393 | 0.1489 | 0.1391 | -0.0098 | [-0.0172, -0.0022] | 0.9965 |
| F1 | band75_89 | NB2_MECH | brier | B1_market_close_mid | date | 393 | 0.1489 | 0.1391 | -0.0098 | [-0.0164, -0.0026] | 0.9965 |
| F1 | band75_89 | NB2_MECH | brier | B1_real_ask | gid | 393 | 0.1489 | 0.1397 | -0.0092 | [-0.0172, -0.0009] | 0.9965 |
| F1 | band75_89 | NB2_MECH | brier | B1_real_ask | date | 393 | 0.1489 | 0.1397 | -0.0092 | [-0.0164, -0.0011] | 0.9965 |
| F1 | band75_89 | NB2_MECH | logloss | B1_market_close_mid | gid | 393 | 0.4730 | 0.4488 | -0.0242 | [-0.0449, -0.0022] | 0.9965 |
| F1 | band75_89 | NB2_MECH | logloss | B1_market_close_mid | date | 393 | 0.4730 | 0.4488 | -0.0242 | [-0.0443, -0.0029] | 0.9965 |
| F1 | band75_89 | NB2_MECH | logloss | B1_real_ask | gid | 393 | 0.4730 | 0.4509 | -0.0221 | [-0.0451, +0.0025] | 0.9962 |
| F1 | band75_89 | NB2_MECH | logloss | B1_real_ask | date | 393 | 0.4730 | 0.4509 | -0.0221 | [-0.0445, +0.0019] | 0.9962 |
| F1 | band75_89 | NB2_CREATIVE | brier | B1_market_close_mid | gid | 393 | 0.1462 | 0.1391 | -0.0071 | [-0.0150, +0.0006] | 0.9962 |
| F1 | band75_89 | NB2_CREATIVE | brier | B1_market_close_mid | date | 393 | 0.1462 | 0.1391 | -0.0071 | [-0.0140, +0.0003] | 0.9962 |
| F1 | band75_89 | NB2_CREATIVE | brier | B1_real_ask | gid | 393 | 0.1462 | 0.1397 | -0.0065 | [-0.0151, +0.0021] | 0.9830 |
| F1 | band75_89 | NB2_CREATIVE | brier | B1_real_ask | date | 393 | 0.1462 | 0.1397 | -0.0065 | [-0.0138, +0.0019] | 0.9830 |
| F1 | band75_89 | NB2_CREATIVE | logloss | B1_market_close_mid | gid | 393 | 0.4656 | 0.4488 | -0.0169 | [-0.0385, +0.0053] | 0.9830 |
| F1 | band75_89 | NB2_CREATIVE | logloss | B1_market_close_mid | date | 393 | 0.4656 | 0.4488 | -0.0169 | [-0.0375, +0.0050] | 0.9830 |
| F1 | band75_89 | NB2_CREATIVE | logloss | B1_real_ask | gid | 393 | 0.4656 | 0.4509 | -0.0147 | [-0.0385, +0.0098] | 0.9532 |
| F1 | band75_89 | NB2_CREATIVE | logloss | B1_real_ask | date | 393 | 0.4656 | 0.4509 | -0.0147 | [-0.0375, +0.0104] | 0.9532 |
| F2 | band35_65 | NB2_BASE | brier | B1_market_close_mid | gid | 67 | 0.2645 | 0.2449 | -0.0197 | [-0.0608, +0.0198] | 0.9286 |
| F2 | band35_65 | NB2_BASE | brier | B1_market_close_mid | date | 67 | 0.2645 | 0.2449 | -0.0197 | [-0.0629, +0.0198] | 0.9286 |
| F2 | band35_65 | NB2_BASE | brier | B1_real_ask | gid | 67 | 0.2645 | 0.2451 | -0.0194 | [-0.0607, +0.0198] | 0.9286 |
| F2 | band35_65 | NB2_BASE | brier | B1_real_ask | date | 67 | 0.2645 | 0.2451 | -0.0194 | [-0.0626, +0.0207] | 0.9286 |
| F2 | band35_65 | NB2_BASE | logloss | B1_market_close_mid | gid | 67 | 0.7274 | 0.6828 | -0.0446 | [-0.1384, +0.0416] | 0.9286 |
| F2 | band35_65 | NB2_BASE | logloss | B1_market_close_mid | date | 67 | 0.7274 | 0.6828 | -0.0446 | [-0.1410, +0.0444] | 0.9286 |
| F2 | band35_65 | NB2_BASE | logloss | B1_real_ask | gid | 67 | 0.7274 | 0.6832 | -0.0441 | [-0.1379, +0.0419] | 0.9286 |
| F2 | band35_65 | NB2_BASE | logloss | B1_real_ask | date | 67 | 0.7274 | 0.6832 | -0.0441 | [-0.1403, +0.0457] | 0.9286 |
| F2 | band35_65 | NB2_MECH | brier | B1_market_close_mid | gid | 67 | 0.2478 | 0.2449 | -0.0029 | [-0.0326, +0.0237] | 0.9286 |
| F2 | band35_65 | NB2_MECH | brier | B1_market_close_mid | date | 67 | 0.2478 | 0.2449 | -0.0029 | [-0.0303, +0.0223] | 0.9286 |
| F2 | band35_65 | NB2_MECH | brier | B1_real_ask | gid | 67 | 0.2478 | 0.2451 | -0.0027 | [-0.0321, +0.0238] | 0.9286 |
| F2 | band35_65 | NB2_MECH | brier | B1_real_ask | date | 67 | 0.2478 | 0.2451 | -0.0027 | [-0.0303, +0.0230] | 0.9286 |
| F2 | band35_65 | NB2_MECH | logloss | B1_market_close_mid | gid | 67 | 0.6916 | 0.6828 | -0.0089 | [-0.0722, +0.0492] | 0.9286 |
| F2 | band35_65 | NB2_MECH | logloss | B1_market_close_mid | date | 67 | 0.6916 | 0.6828 | -0.0089 | [-0.0695, +0.0451] | 0.9286 |
| F2 | band35_65 | NB2_MECH | logloss | B1_real_ask | gid | 67 | 0.6916 | 0.6832 | -0.0084 | [-0.0715, +0.0486] | 0.9286 |
| F2 | band35_65 | NB2_MECH | logloss | B1_real_ask | date | 67 | 0.6916 | 0.6832 | -0.0084 | [-0.0690, +0.0460] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | brier | B1_market_close_mid | gid | 67 | 0.2516 | 0.2449 | -0.0067 | [-0.0346, +0.0208] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | brier | B1_market_close_mid | date | 67 | 0.2516 | 0.2449 | -0.0067 | [-0.0339, +0.0187] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | brier | B1_real_ask | gid | 67 | 0.2516 | 0.2451 | -0.0065 | [-0.0344, +0.0210] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | brier | B1_real_ask | date | 67 | 0.2516 | 0.2451 | -0.0065 | [-0.0336, +0.0189] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | logloss | B1_market_close_mid | gid | 67 | 0.6982 | 0.6828 | -0.0154 | [-0.0748, +0.0425] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | logloss | B1_market_close_mid | date | 67 | 0.6982 | 0.6828 | -0.0154 | [-0.0724, +0.0385] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | logloss | B1_real_ask | gid | 67 | 0.6982 | 0.6832 | -0.0149 | [-0.0741, +0.0423] | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | logloss | B1_real_ask | date | 67 | 0.6982 | 0.6832 | -0.0149 | [-0.0723, +0.0395] | 0.9286 |
| F2 | band75_89 | NB2_BASE | brier | B1_market_close_mid | gid | 255 | 0.1628 | 0.1611 | -0.0017 | [-0.0077, +0.0044] | 0.9286 |
| F2 | band75_89 | NB2_BASE | brier | B1_market_close_mid | date | 255 | 0.1628 | 0.1611 | -0.0017 | [-0.0065, +0.0033] | 0.9286 |
| F2 | band75_89 | NB2_BASE | brier | B1_real_ask | gid | 255 | 0.1628 | 0.1619 | -0.0009 | [-0.0070, +0.0054] | 0.9286 |
| F2 | band75_89 | NB2_BASE | brier | B1_real_ask | date | 255 | 0.1628 | 0.1619 | -0.0009 | [-0.0056, +0.0040] | 0.9286 |
| F2 | band75_89 | NB2_BASE | logloss | B1_market_close_mid | gid | 255 | 0.5057 | 0.4995 | -0.0062 | [-0.0277, +0.0149] | 0.9286 |
| F2 | band75_89 | NB2_BASE | logloss | B1_market_close_mid | date | 255 | 0.5057 | 0.4995 | -0.0062 | [-0.0229, +0.0118] | 0.9286 |
| F2 | band75_89 | NB2_BASE | logloss | B1_real_ask | gid | 255 | 0.5057 | 0.5024 | -0.0033 | [-0.0247, +0.0175] | 0.9286 |
| F2 | band75_89 | NB2_BASE | logloss | B1_real_ask | date | 255 | 0.5057 | 0.5024 | -0.0033 | [-0.0198, +0.0140] | 0.9286 |
| F2 | band75_89 | NB2_MECH | brier | B1_market_close_mid | gid | 255 | 0.1595 | 0.1611 | +0.0016 | [-0.0047, +0.0077] | 0.9286 |
| F2 | band75_89 | NB2_MECH | brier | B1_market_close_mid | date | 255 | 0.1595 | 0.1611 | +0.0016 | [-0.0038, +0.0074] | 0.9286 |
| F2 | band75_89 | NB2_MECH | brier | B1_real_ask | gid | 255 | 0.1595 | 0.1619 | +0.0024 | [-0.0042, +0.0088] | 0.9286 |
| F2 | band75_89 | NB2_MECH | brier | B1_real_ask | date | 255 | 0.1595 | 0.1619 | +0.0024 | [-0.0032, +0.0085] | 0.9286 |
| F2 | band75_89 | NB2_MECH | logloss | B1_market_close_mid | gid | 255 | 0.4938 | 0.4995 | +0.0057 | [-0.0146, +0.0250] | 0.9286 |
| F2 | band75_89 | NB2_MECH | logloss | B1_market_close_mid | date | 255 | 0.4938 | 0.4995 | +0.0057 | [-0.0114, +0.0235] | 0.9286 |
| F2 | band75_89 | NB2_MECH | logloss | B1_real_ask | gid | 255 | 0.4938 | 0.5024 | +0.0086 | [-0.0121, +0.0282] | 0.9286 |
| F2 | band75_89 | NB2_MECH | logloss | B1_real_ask | date | 255 | 0.4938 | 0.5024 | +0.0086 | [-0.0096, +0.0278] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | brier | B1_market_close_mid | gid | 255 | 0.1577 | 0.1611 | +0.0034 | [-0.0033, +0.0099] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | brier | B1_market_close_mid | date | 255 | 0.1577 | 0.1611 | +0.0034 | [-0.0026, +0.0096] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | brier | B1_real_ask | gid | 255 | 0.1577 | 0.1619 | +0.0042 | [-0.0027, +0.0110] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | brier | B1_real_ask | date | 255 | 0.1577 | 0.1619 | +0.0042 | [-0.0022, +0.0109] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | logloss | B1_market_close_mid | gid | 255 | 0.4886 | 0.4995 | +0.0109 | [-0.0101, +0.0307] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | logloss | B1_market_close_mid | date | 255 | 0.4886 | 0.4995 | +0.0109 | [-0.0073, +0.0288] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | logloss | B1_real_ask | gid | 255 | 0.4886 | 0.5024 | +0.0137 | [-0.0079, +0.0344] | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | logloss | B1_real_ask | date | 255 | 0.4886 | 0.5024 | +0.0137 | [-0.0048, +0.0328] | 0.9286 |
| F3 | band35_65 | NB2_BASE | brier | B1_market_close_mid | gid | 68 | 0.2689 | 0.2652 | -0.0037 | [-0.0322, +0.0247] | 0.9286 |
| F3 | band35_65 | NB2_BASE | brier | B1_market_close_mid | date | 68 | 0.2689 | 0.2652 | -0.0037 | [-0.0368, +0.0250] | 0.9286 |
| F3 | band35_65 | NB2_BASE | brier | B1_real_ask | gid | 68 | 0.2689 | 0.2652 | -0.0037 | [-0.0323, +0.0247] | 0.9286 |
| F3 | band35_65 | NB2_BASE | brier | B1_real_ask | date | 68 | 0.2689 | 0.2652 | -0.0037 | [-0.0369, +0.0251] | 0.9286 |
| F3 | band35_65 | NB2_BASE | logloss | B1_market_close_mid | gid | 68 | 0.7340 | 0.7245 | -0.0096 | [-0.0717, +0.0520] | 0.9286 |
| F3 | band35_65 | NB2_BASE | logloss | B1_market_close_mid | date | 68 | 0.7340 | 0.7245 | -0.0096 | [-0.0812, +0.0524] | 0.9286 |
| F3 | band35_65 | NB2_BASE | logloss | B1_real_ask | gid | 68 | 0.7340 | 0.7245 | -0.0095 | [-0.0716, +0.0518] | 0.9286 |
| F3 | band35_65 | NB2_BASE | logloss | B1_real_ask | date | 68 | 0.7340 | 0.7245 | -0.0095 | [-0.0812, +0.0525] | 0.9286 |
| F3 | band35_65 | NB2_MECH | brier | B1_market_close_mid | gid | 68 | 0.2761 | 0.2652 | -0.0109 | [-0.0373, +0.0153] | 0.9286 |
| F3 | band35_65 | NB2_MECH | brier | B1_market_close_mid | date | 68 | 0.2761 | 0.2652 | -0.0109 | [-0.0376, +0.0188] | 0.9286 |
| F3 | band35_65 | NB2_MECH | brier | B1_real_ask | gid | 68 | 0.2761 | 0.2652 | -0.0109 | [-0.0373, +0.0152] | 0.9286 |
| F3 | band35_65 | NB2_MECH | brier | B1_real_ask | date | 68 | 0.2761 | 0.2652 | -0.0109 | [-0.0376, +0.0190] | 0.9286 |
| F3 | band35_65 | NB2_MECH | logloss | B1_market_close_mid | gid | 68 | 0.7484 | 0.7245 | -0.0239 | [-0.0803, +0.0313] | 0.9286 |
| F3 | band35_65 | NB2_MECH | logloss | B1_market_close_mid | date | 68 | 0.7484 | 0.7245 | -0.0239 | [-0.0800, +0.0390] | 0.9286 |
| F3 | band35_65 | NB2_MECH | logloss | B1_real_ask | gid | 68 | 0.7484 | 0.7245 | -0.0239 | [-0.0806, +0.0314] | 0.9286 |
| F3 | band35_65 | NB2_MECH | logloss | B1_real_ask | date | 68 | 0.7484 | 0.7245 | -0.0239 | [-0.0798, +0.0393] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | brier | B1_market_close_mid | gid | 68 | 0.2691 | 0.2652 | -0.0039 | [-0.0294, +0.0226] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | brier | B1_market_close_mid | date | 68 | 0.2691 | 0.2652 | -0.0039 | [-0.0287, +0.0248] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | brier | B1_real_ask | gid | 68 | 0.2691 | 0.2652 | -0.0038 | [-0.0293, +0.0226] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | brier | B1_real_ask | date | 68 | 0.2691 | 0.2652 | -0.0038 | [-0.0286, +0.0247] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | logloss | B1_market_close_mid | gid | 68 | 0.7334 | 0.7245 | -0.0089 | [-0.0644, +0.0473] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | logloss | B1_market_close_mid | date | 68 | 0.7334 | 0.7245 | -0.0089 | [-0.0618, +0.0514] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | logloss | B1_real_ask | gid | 68 | 0.7334 | 0.7245 | -0.0089 | [-0.0645, +0.0472] | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | logloss | B1_real_ask | date | 68 | 0.7334 | 0.7245 | -0.0089 | [-0.0617, +0.0516] | 0.9286 |
| F3 | band75_89 | NB2_BASE | brier | B1_market_close_mid | gid | 252 | 0.1075 | 0.1057 | -0.0018 | [-0.0080, +0.0049] | 0.9286 |
| F3 | band75_89 | NB2_BASE | brier | B1_market_close_mid | date | 252 | 0.1075 | 0.1057 | -0.0018 | [-0.0092, +0.0057] | 0.9286 |
| F3 | band75_89 | NB2_BASE | brier | B1_real_ask | gid | 252 | 0.1075 | 0.1054 | -0.0022 | [-0.0084, +0.0047] | 0.9286 |
| F3 | band75_89 | NB2_BASE | brier | B1_real_ask | date | 252 | 0.1075 | 0.1054 | -0.0022 | [-0.0096, +0.0055] | 0.9286 |
| F3 | band75_89 | NB2_BASE | logloss | B1_market_close_mid | gid | 252 | 0.3728 | 0.3679 | -0.0049 | [-0.0259, +0.0164] | 0.9286 |
| F3 | band75_89 | NB2_BASE | logloss | B1_market_close_mid | date | 252 | 0.3728 | 0.3679 | -0.0049 | [-0.0330, +0.0208] | 0.9286 |
| F3 | band75_89 | NB2_BASE | logloss | B1_real_ask | gid | 252 | 0.3728 | 0.3665 | -0.0063 | [-0.0271, +0.0159] | 0.9286 |
| F3 | band75_89 | NB2_BASE | logloss | B1_real_ask | date | 252 | 0.3728 | 0.3665 | -0.0063 | [-0.0339, +0.0198] | 0.9286 |
| F3 | band75_89 | NB2_MECH | brier | B1_market_close_mid | gid | 252 | 0.1083 | 0.1057 | -0.0026 | [-0.0080, +0.0037] | 0.9286 |
| F3 | band75_89 | NB2_MECH | brier | B1_market_close_mid | date | 252 | 0.1083 | 0.1057 | -0.0026 | [-0.0076, +0.0032] | 0.9286 |
| F3 | band75_89 | NB2_MECH | brier | B1_real_ask | gid | 252 | 0.1083 | 0.1054 | -0.0030 | [-0.0088, +0.0036] | 0.9286 |
| F3 | band75_89 | NB2_MECH | brier | B1_real_ask | date | 252 | 0.1083 | 0.1054 | -0.0030 | [-0.0080, +0.0030] | 0.9286 |
| F3 | band75_89 | NB2_MECH | logloss | B1_market_close_mid | gid | 252 | 0.3760 | 0.3679 | -0.0081 | [-0.0245, +0.0109] | 0.9286 |
| F3 | band75_89 | NB2_MECH | logloss | B1_market_close_mid | date | 252 | 0.3760 | 0.3679 | -0.0081 | [-0.0260, +0.0101] | 0.9286 |
| F3 | band75_89 | NB2_MECH | logloss | B1_real_ask | gid | 252 | 0.3760 | 0.3665 | -0.0095 | [-0.0271, +0.0106] | 0.9286 |
| F3 | band75_89 | NB2_MECH | logloss | B1_real_ask | date | 252 | 0.3760 | 0.3665 | -0.0095 | [-0.0269, +0.0093] | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | brier | B1_market_close_mid | gid | 252 | 0.1081 | 0.1057 | -0.0023 | [-0.0075, +0.0037] | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | brier | B1_market_close_mid | date | 252 | 0.1081 | 0.1057 | -0.0023 | [-0.0070, +0.0027] | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | brier | B1_real_ask | gid | 252 | 0.1081 | 0.1054 | -0.0027 | [-0.0082, +0.0038] | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | brier | B1_real_ask | date | 252 | 0.1081 | 0.1054 | -0.0027 | [-0.0074, +0.0025] | 0.9295 |
| F3 | band75_89 | NB2_CREATIVE | logloss | B1_market_close_mid | gid | 252 | 0.3746 | 0.3679 | -0.0067 | [-0.0222, +0.0110] | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | logloss | B1_market_close_mid | date | 252 | 0.3746 | 0.3679 | -0.0067 | [-0.0222, +0.0092] | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | logloss | B1_real_ask | gid | 252 | 0.3746 | 0.3665 | -0.0081 | [-0.0247, +0.0112] | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | logloss | B1_real_ask | date | 252 | 0.3746 | 0.3665 | -0.0081 | [-0.0240, +0.0087] | 0.9286 |

### F3 band calibration summary (2026-08-16..)

| band | n | dates | hit | model_p | mid_p | ask_p | mid Brier | model Brier | mid LL | model LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| band35_65 | 68 | 21 | 0.5000 | 0.4946 | 0.4954 | 0.5015 | 0.2652 | 0.2691 | 0.7245 | 0.7334 |
| band35_65_BASE | 68 | 21 | 0.5000 | 0.4922 | 0.4954 | 0.5015 | 0.2652 | 0.2689 | 0.7245 | 0.7340 |
| band35_65_MECH | 68 | 21 | 0.5000 | 0.4934 | 0.4954 | 0.5015 | 0.2652 | 0.2761 | 0.7245 | 0.7484 |
| band75_89 | 252 | 42 | 0.8810 | 0.8118 | 0.8406 | 0.8467 | 0.1057 | 0.1081 | 0.3679 | 0.3746 |
| band75_89_BASE | 252 | 42 | 0.8810 | 0.8236 | 0.8406 | 0.8467 | 0.1057 | 0.1075 | 0.3679 | 0.3728 |
| band75_89_MECH | 252 | 42 | 0.8810 | 0.8138 | 0.8406 | 0.8467 | 0.1057 | 0.1083 | 0.3679 | 0.3760 |

## 5. Taker ROI arms (net exact ceil fee; selected by model edge over executable cost)

| fold | band | variant | arm | n | dates | hit | avg ask | ROI | CI_gid | CI_date | q_BH_gid | q_BH_date |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 | band35_65 | NB2_BASE | edge_gt_0 | 71 | 33 | 0.5634 | 0.5106 | +6.19% | [-0.1479, +0.2766] | [-0.1316, +0.2496] | 0.9286 | 0.9286 |
| F1 | band35_65 | NB2_BASE | edge_gt_2c | 61 | 29 | 0.5246 | 0.5090 | -0.84% | [-0.2455, +0.2161] | [-0.2067, +0.1847] | 0.9286 | 0.9286 |
| F1 | band35_65 | NB2_MECH | edge_gt_0 | 74 | 31 | 0.4595 | 0.4632 | -4.92% | [-0.2686, +0.1719] | [-0.3583, +0.2211] | 0.9286 | 0.9286 |
| F1 | band35_65 | NB2_MECH | edge_gt_2c | 66 | 30 | 0.4697 | 0.4617 | -2.49% | [-0.2697, +0.2218] | [-0.3519, +0.2825] | 0.9286 | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | edge_gt_0 | 69 | 29 | 0.4493 | 0.4574 | -5.89% | [-0.2975, +0.1754] | [-0.3654, +0.2413] | 0.9286 | 0.9286 |
| F1 | band35_65 | NB2_CREATIVE | edge_gt_2c | 60 | 28 | 0.4500 | 0.4478 | -3.81% | [-0.2990, +0.2087] | [-0.4020, +0.3079] | 0.9286 | 0.9286 |
| F1 | band75_89 | NB2_BASE | edge_gt_0 | 118 | 55 | 0.8390 | 0.8388 | -1.54% | [-0.0909, +0.0578] | [-0.1078, +0.0612] | 0.9286 | 0.9286 |
| F1 | band75_89 | NB2_BASE | edge_gt_2c | 78 | 46 | 0.8077 | 0.8340 | -4.72% | [-0.1562, +0.0460] | [-0.1494, +0.0423] | 0.9286 | 0.9286 |
| F1 | band75_89 | NB2_MECH | edge_gt_0 | 87 | 49 | 0.8621 | 0.8425 | +0.77% | [-0.0761, +0.0892] | [-0.1035, +0.1083] | 0.9286 | 0.9286 |
| F1 | band75_89 | NB2_MECH | edge_gt_2c | 53 | 36 | 0.9245 | 0.8391 | +8.53% | [-0.0056, +0.1562] | [-0.0259, +0.1695] | 0.9286 | 0.9286 |
| F1 | band75_89 | NB2_CREATIVE | edge_gt_0 | 74 | 43 | 0.9054 | 0.8411 | +5.96% | [-0.0222, +0.1256] | [-0.0530, +0.1461] | 0.9286 | 0.9286 |
| F1 | band75_89 | NB2_CREATIVE | edge_gt_2c | 48 | 34 | 0.9375 | 0.8375 | +10.21% | [+0.0083, +0.1756] | [-0.0177, +0.1842] | 0.9286 | 0.9286 |
| F2 | band35_65 | NB2_BASE | edge_gt_0 | 22 | 18 | 0.4545 | 0.5268 | -16.87% | [-0.5130, +0.2080] | [-0.5201, +0.1943] | 0.9286 | 0.9286 |
| F2 | band35_65 | NB2_BASE | edge_gt_2c | 18 | 16 | 0.5000 | 0.5311 | -9.27% | [-0.4939, +0.3306] | [-0.5272, +0.3296] | 0.9286 | 0.9286 |
| F2 | band35_65 | NB2_MECH | edge_gt_0 | 28 | 21 | 0.5357 | 0.4879 | +5.49% | [-0.2893, +0.4002] | [-0.2441, +0.3466] | 0.9286 | 0.9286 |
| F2 | band35_65 | NB2_MECH | edge_gt_2c | 20 | 17 | 0.5500 | 0.4875 | +8.37% | [-0.3434, +0.4970] | [-0.3178, +0.4523] | 0.9286 | 0.9286 |
| F2 | band35_65 | NB2_CREATIVE | edge_gt_0 | 27 | 18 | 0.3704 | 0.4704 | -24.47% | [-0.5780, +0.1244] | [-0.5738, +0.0753] | 0.9726 | 0.9830 |
| F2 | band35_65 | NB2_CREATIVE | edge_gt_2c | 21 | 15 | 0.4762 | 0.4752 | -3.85% | [-0.4388, +0.4006] | [-0.4192, +0.3446] | 0.9286 | 0.9286 |
| F2 | band75_89 | NB2_BASE | edge_gt_0 | 117 | 51 | 0.8376 | 0.8432 | -2.17% | [-0.0983, +0.0484] | [-0.0982, +0.0457] | 0.9286 | 0.9286 |
| F2 | band75_89 | NB2_BASE | edge_gt_2c | 73 | 44 | 0.8356 | 0.8382 | -1.87% | [-0.1199, +0.0731] | [-0.1114, +0.0693] | 0.9286 | 0.9286 |
| F2 | band75_89 | NB2_MECH | edge_gt_0 | 91 | 45 | 0.8462 | 0.8441 | -1.24% | [-0.0982, +0.0651] | [-0.0955, +0.0678] | 0.9286 | 0.9286 |
| F2 | band75_89 | NB2_MECH | edge_gt_2c | 62 | 37 | 0.8226 | 0.8419 | -3.79% | [-0.1530, +0.0652] | [-0.1621, +0.0652] | 0.9286 | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | edge_gt_0 | 78 | 45 | 0.8590 | 0.8453 | +0.12% | [-0.0884, +0.0843] | [-0.0912, +0.0796] | 0.9286 | 0.9286 |
| F2 | band75_89 | NB2_CREATIVE | edge_gt_2c | 52 | 32 | 0.8077 | 0.8408 | -5.41% | [-0.1755, +0.0602] | [-0.1963, +0.0625] | 0.9286 | 0.9286 |
| F3 | band35_65 | NB2_BASE | edge_gt_0 | 25 | 18 | 0.5600 | 0.5160 | +4.48% | [-0.3244, +0.4190] | [-0.3321, +0.4870] | 0.9286 | 0.9286 |
| F3 | band35_65 | NB2_BASE | edge_gt_2c | 18 | 15 | 0.6111 | 0.5256 | +12.02% | [-0.3204, +0.5625] | [-0.3409, +0.5889] | 0.9286 | 0.9286 |
| F3 | band35_65 | NB2_MECH | edge_gt_0 | 28 | 20 | 0.4643 | 0.4707 | -5.39% | [-0.4502, +0.3699] | [-0.4802, +0.3584] | 0.9286 | 0.9286 |
| F3 | band35_65 | NB2_MECH | edge_gt_2c | 19 | 13 | 0.4211 | 0.4811 | -15.97% | [-0.6109, +0.3448] | [-0.6361, +0.3557] | 0.9286 | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | edge_gt_0 | 25 | 18 | 0.4800 | 0.4696 | -1.96% | [-0.4211, +0.4567] | [-0.4574, +0.4418] | 0.9286 | 0.9286 |
| F3 | band35_65 | NB2_CREATIVE | edge_gt_2c | 20 | 15 | 0.5000 | 0.4755 | +0.91% | [-0.4303, +0.4882] | [-0.4676, +0.5116] | 0.9286 | 0.9286 |
| F3 | band75_89 | NB2_BASE | edge_gt_0 | 82 | 36 | 0.9024 | 0.8438 | +5.35% | [-0.0336, +0.1234] | [-0.0517, +0.1371] | 0.9286 | 0.9286 |
| F3 | band75_89 | NB2_BASE | edge_gt_2c | 46 | 27 | 0.8913 | 0.8396 | +4.57% | [-0.0691, +0.1439] | [-0.0987, +0.1542] | 0.9286 | 0.9286 |
| F3 | band75_89 | NB2_MECH | edge_gt_0 | 55 | 30 | 0.9273 | 0.8447 | +8.12% | [-0.0057, +0.1509] | [-0.0304, +0.1635] | 0.9286 | 0.9286 |
| F3 | band75_89 | NB2_MECH | edge_gt_2c | 22 | 18 | 0.8636 | 0.8482 | +0.37% | [-0.2076, +0.1622] | [-0.2444, +0.1742] | 0.9286 | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | edge_gt_0 | 49 | 27 | 0.9184 | 0.8476 | +6.79% | [-0.0291, +0.1448] | [-0.0626, +0.1617] | 0.9286 | 0.9286 |
| F3 | band75_89 | NB2_CREATIVE | edge_gt_2c | 21 | 18 | 0.9048 | 0.8452 | +5.50% | [-0.1160, +0.1791] | [-0.1345, +0.1785] | 0.9286 | 0.9286 |

## 6. Multiplicity, frozen evaluator, blind recompute

- Formal tests=216; BH q<=0.05=0; Holm q<=0.05=0; B=2000 game- and ET-date-clustered bootstrap; BH + Holm across all formal cells.
- Frozen evaluator variants: ['F3_band35_65_NB2_CREATIVE_ALLSIDES', 'F3_band75_89_NB2_CREATIVE_ALLSIDES']; pred rows evaluated=320.
- Blind recompute: {"result": "PROMOTE_OK", "preds": "/workspace/master-betting/research/freebuff_runs/fbq529_work/tmp_preds_F3_band35_65_NB2_CREATIVE_ALLSIDES.csv", "preds_sha256": "73d801e3a99e59802d46f0b6cb1086086fa48a4a0efbe631ca13e225c944ed5f", "claimed": "/workspace/master-betting/research/freebuff_runs/fbq529_work/tmp_claimed_F3_band35_65_NB2_CREATIVE_ALLSIDES.json", "tol": 0.01, "n_recomputed": 68, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-08-16 .. 2026-09-27)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 68, "claimed": 68.0, "units": "count", "recomputed": 68, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.26907

## 7. Pass/fail gate and diagnosis

- Gate: F1 beats B1=False; F2 beats B1=False; F3 15+ ET dates=True; F3 positive net-fee real-ask ROI with both-cluster CI>0 and BH q<=0.05=False (passing arms=0); maker |Delta_AS| gate not estimable (0 MLB shadow rows).
- Verdict: NO EDGE. The NB2 model did not clear the mandatory F1 & F2 Brier/log-loss beat of B1_market_close with clustered CI and multiplicity control, or F3 ROI did not clear both clusters and BH.
- Market baselines: B1_market_close = real Kalshi pre-tip bid/ask midpoint (spread<=0.05); B1_real_ask = executable side ask. No Gaussian strawman or synthetic zero-vig rows used.

## 8. Artifacts and compliance

- Script: `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.py`
- Metrics JSON: `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json`
- Report: `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.md`
- Temp prediction/claims dumps were created only for frozen_evaluator + blind_recompute and deleted after verification; no raw prediction dump kept (verdict is not an EDGE winner).
- Read-only inputs only; zero SQLite writes; no live wiring, bets, APIs, secrets, or git commit/push.
