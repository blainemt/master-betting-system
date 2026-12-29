# FBQ-715 — NBA Live Survival/Hazard: Foul-Trouble Benchings & Coach Garbage-Time Pull Margins

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Research only; no live wiring, bets, or APIs.

## 1. Hypothesis & mechanism
- Remaining-minutes/scoring hazard: starters are pulled in Q4 when the team leads by >=M (garbage time), and benched in Q1/Q2 after 2-3 fouls for coach/team-specific durations. A causal hazard model for remaining minutes x scoring rate should beat the market where the market prices these hazards flat.
- Strongest counterargument (tested head-on): the market (consensus/Kalshi mid) already impounds blowout/foul information, so hazard features add nothing OOS; and halftime-live features cannot be traded pregame. Cells HI_BLOWOUT_PROXY / FOUL_HAZ_HI and the minutes-mechanism AUC/R2 test this directly.

## 2. Data, folds & CoS-064 guardrails
- Capture inventory: 16 files, NBA games=101, ET dates=16 (2026-12-10..2026-12-26); ESPN states only, no prices.
- Hist F1/F2: rows=73,146, seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1284; Nov28-29 excl=797, DNP excl=0. Banned translated_main_fair available=631,421, **used=0**; consensus_main fair==ask rate=0.0000 (real vig).
- F3 coverage gate: True — quote_time_log NBA rows=1,380,406, distinct tickers=33,588, ET dates=21 (2026-12-03..2026-12-27); results binary=31141. Paired main rows=1447, featured ET dates=17, games=109, ET mismatch=0. ET slate_date via America/New_York from game_start_utc (no UTC slicing).
- PBP parsed rows=34,228, games=1579, seasons={'2025-26': 26619, '2026-27': 7609}. 2023-24/2024-25 PBP text unavailable locally -> F1/F2 use causal pregame hazard proxies; true live PBP hazard tested in the 2025-26 halftime aux (supplementary).
- Fees: exact `ceil(7*p*(1-p))/100` taker; spread<=0.05; DNP excluded; zero gid overlap across folds.
- Maker: shadow_sim ET dates=10 (<15) -> diagnostic only, no maker EDGE claim.

## 3. Models
- Residual logit: logit(p)=logit(p_market)+beta.X (L2), fit strictly on train folds. M_HAZ (pregame hazard proxies), M_CORE (foul/low-min/pace/blowout subset), M_TAIL_ONLY (cos065), creative t2735u: C1 foulx_lowmin, C2 pull_exposure (blowout_proxy x blowout_rate_prior), C3 pacex_foul; M_LIVE_HAZ/M_LIVE_FULL at halftime (aux); F3 M_CORE/M_HAZ_COREMAP zero-refit vs Kalshi mid.

## 4. Historical F1/F2 (vs B1_market_close, real-vig consensus_main)
- Sign convention: delta = model - market Brier/logloss, so NEGATIVE is improvement. Positive BH-significant deltas mean the hazard residual significantly WORSENS the market probability (market already prices blowout/foul hazards); near-zero F2 deltas mean no residual information.
- F1 train=['2023-24'] test=2024-25 gid_overlap=0; minutes mechanism: low-min AUC=0.8604, minutes R2 OOS=0.4596, coef={"p_pf36": -0.8099350842950093, "p_min_lt24": -2.8119892004011606, "pace_game": -0.3143251976519793, "blowout_rate_prior": 0.10614680803565349, "starter_pf": 2.983103641901753}
- F2 train=['2023-24', '2024-25'] test=2025-26 gid_overlap=0; minutes mechanism: low-min AUC=0.8500, minutes R2 OOS=0.4281, coef={"p_pf36": -0.7197382650655993, "p_min_lt24": -2.913622624019444, "pace_game": -0.24000625011455148, "blowout_rate_prior": -0.012063758089731685, "starter_pf": 3.0082334643883204}

| test | n | delta (model-mkt) | CI gid | CI date | BH q |
|---|---|---|---|---|---|
| HIST|F1|ALL|M_HAZ|brier | 25016 | 0.00047 | [0.00023,0.00072] | [0.00025,0.00070] | 0.0167 |
| HIST|F1|ALL|M_HAZ|logloss | 25016 | 0.00097 | [0.00047,0.00148] | [0.00051,0.00144] | 0.0167 |
| HIST|F1|ALL|M_HAZ|roi | 190 | -0.18151 | [-0.30873,-0.05496] | [-0.33204,-0.02749] | 0.0920 |
| HIST|F1|ALL|M_CORE|brier | 25016 | 0.00024 | [0.00007,0.00043] | [0.00006,0.00042] | 0.0460 |
| HIST|F1|ALL|M_CORE|logloss | 25016 | 0.00050 | [0.00014,0.00087] | [0.00013,0.00085] | 0.0446 |
| HIST|F1|ALL|M_TAIL_ONLY|brier | 25016 | 0.00017 | [-0.00003,0.00039] | [-0.00003,0.00037] | 0.2503 |
| HIST|F1|ALL|M_TAIL_ONLY|logloss | 25016 | 0.00035 | [-0.00006,0.00079] | [-0.00005,0.00076] | 0.2338 |
| HIST|F1|ALL|M_TAIL_ONLY|roi | 122 | -0.06110 | [-0.19386,0.07421] | [-0.19860,0.11650] | 0.6840 |
| HIST|F1|ALL|M_C1|brier | 25016 | 0.00006 | [0.00002,0.00011] | [0.00002,0.00011] | 0.0317 |
| HIST|F1|ALL|M_C1|logloss | 25016 | 0.00013 | [0.00004,0.00022] | [0.00004,0.00022] | 0.0317 |
| HIST|F1|ALL|M_C2|brier | 25016 | 0.00003 | [0.00000,0.00007] | [0.00000,0.00007] | 0.1149 |
| HIST|F1|ALL|M_C2|logloss | 25016 | 0.00007 | [0.00001,0.00014] | [0.00001,0.00014] | 0.1119 |
| HIST|F1|ALL|M_C3|brier | 25016 | 0.00002 | [0.00001,0.00004] | [0.00001,0.00004] | 0.0230 |
| HIST|F1|ALL|M_C3|logloss | 25016 | 0.00005 | [0.00002,0.00008] | [0.00002,0.00007] | 0.0230 |
| HIST|F1|ALL|M_HAZ_CRE|brier | 25016 | 0.00048 | [0.00021,0.00077] | [0.00023,0.00075] | 0.0167 |
| HIST|F1|ALL|M_HAZ_CRE|logloss | 25016 | 0.00099 | [0.00043,0.00158] | [0.00045,0.00154] | 0.0167 |
| HIST|F1|ALL|M_HAZ_CRE|roi | 342 | -0.17457 | [-0.27401,-0.07562] | [-0.27768,-0.06844] | 0.0204 |
| HIST|F1|PTS_35_70|M_HAZ|brier | 6499 | 0.00034 | [-0.00008,0.00076] | [-0.00008,0.00079] | 0.2883 |
| HIST|F1|PTS_35_70|M_HAZ|logloss | 6499 | 0.00068 | [-0.00015,0.00154] | [-0.00015,0.00159] | 0.2874 |
| HIST|F1|PTS_35_70|M_HAZ|roi | 43 | -0.29528 | [-0.61039,0.03190] | [-0.65281,0.10944] | 0.3614 |
| HIST|F1|PTS_35_70|M_CORE|brier | 6499 | 0.00011 | [-0.00018,0.00042] | [-0.00016,0.00040] | 0.6651 |
| HIST|F1|PTS_35_70|M_CORE|logloss | 6499 | 0.00023 | [-0.00035,0.00083] | [-0.00032,0.00080] | 0.6651 |
| HIST|F1|PTS_35_70|M_TAIL_ONLY|brier | 6499 | 0.00019 | [-0.00016,0.00055] | [-0.00016,0.00057] | 0.5678 |
| HIST|F1|PTS_35_70|M_TAIL_ONLY|logloss | 6499 | 0.00038 | [-0.00031,0.00110] | [-0.00033,0.00116] | 0.5678 |
| HIST|F1|PTS_35_70|M_TAIL_ONLY|roi | 32 | -0.10394 | [-0.45657,0.29951] | [-0.51323,0.34834] | 0.9144 |
| HIST|F1|PTS_35_70|M_C1|brier | 6499 | 0.00004 | [-0.00003,0.00012] | [-0.00004,0.00012] | 0.5722 |
| HIST|F1|PTS_35_70|M_C1|logloss | 6499 | 0.00008 | [-0.00006,0.00023] | [-0.00007,0.00024] | 0.5722 |
| HIST|F1|PTS_35_70|M_C2|brier | 6499 | -0.00001 | [-0.00006,0.00004] | [-0.00006,0.00004] | 0.9013 |
| HIST|F1|PTS_35_70|M_C2|logloss | 6499 | -0.00002 | [-0.00012,0.00007] | [-0.00013,0.00008] | 0.9013 |
| HIST|F1|PTS_35_70|M_C3|brier | 6499 | 0.00002 | [0.00000,0.00004] | [0.00000,0.00004] | 0.1533 |
| HIST|F1|PTS_35_70|M_C3|logloss | 6499 | 0.00004 | [0.00000,0.00008] | [0.00000,0.00009] | 0.1533 |
| HIST|F1|PTS_35_70|M_HAZ_CRE|brier | 6499 | 0.00047 | [-0.00002,0.00096] | [0.00001,0.00097] | 0.1752 |
| HIST|F1|PTS_35_70|M_HAZ_CRE|logloss | 6499 | 0.00095 | [-0.00004,0.00194] | [0.00001,0.00196] | 0.1720 |
| HIST|F1|PTS_35_70|M_HAZ_CRE|roi | 88 | -0.25958 | [-0.45354,-0.04844] | [-0.47698,-0.02450] | 0.1273 |
| HIST|F2|ALL|M_HAZ|brier | 23548 | -0.00000 | [-0.00018,0.00018] | [-0.00021,0.00020] | 0.9965 |
| HIST|F2|ALL|M_HAZ|logloss | 23548 | -0.00000 | [-0.00037,0.00037] | [-0.00042,0.00041] | 0.9965 |
| HIST|F2|ALL|M_HAZ|roi | 68 | -0.18999 | [-0.45204,0.07917] | [-0.41449,0.10968] | 0.3842 |
| HIST|F2|ALL|M_CORE|brier | 23548 | -0.00005 | [-0.00014,0.00004] | [-0.00014,0.00005] | 0.5678 |
| HIST|F2|ALL|M_CORE|logloss | 23548 | -0.00010 | [-0.00028,0.00008] | [-0.00029,0.00009] | 0.5694 |
| HIST|F2|ALL|M_TAIL_ONLY|brier | 23548 | -0.00004 | [-0.00017,0.00009] | [-0.00018,0.00010] | 0.8514 |
| HIST|F2|ALL|M_TAIL_ONLY|logloss | 23548 | -0.00009 | [-0.00034,0.00019] | [-0.00035,0.00021] | 0.8514 |
| HIST|F2|ALL|M_TAIL_ONLY|roi | 37 | -0.12435 | [-0.45875,0.26016] | [-0.45720,0.26544] | 0.8290 |
| HIST|F2|ALL|M_C1|brier | 23548 | 0.00000 | [-0.00004,0.00005] | [-0.00005,0.00006] | 0.9584 |
| HIST|F2|ALL|M_C1|logloss | 23548 | 0.00001 | [-0.00009,0.00011] | [-0.00010,0.00012] | 0.9593 |
| HIST|F2|ALL|M_C2|brier | 23548 | -0.00000 | [-0.00003,0.00003] | [-0.00003,0.00004] | 0.9965 |
| HIST|F2|ALL|M_C2|logloss | 23548 | 0.00000 | [-0.00006,0.00007] | [-0.00007,0.00008] | 0.9965 |
| HIST|F2|ALL|M_C3|brier | 23548 | -0.00000 | [-0.00002,0.00001] | [-0.00002,0.00001] | 0.9584 |
| HIST|F2|ALL|M_C3|logloss | 23548 | -0.00000 | [-0.00003,0.00003] | [-0.00003,0.00003] | 0.9584 |
| HIST|F2|ALL|M_HAZ_CRE|brier | 23548 | 0.00003 | [-0.00016,0.00025] | [-0.00019,0.00027] | 0.9419 |
| HIST|F2|ALL|M_HAZ_CRE|logloss | 23548 | 0.00006 | [-0.00033,0.00050] | [-0.00039,0.00056] | 0.9419 |
| HIST|F2|ALL|M_HAZ_CRE|roi | 90 | -0.09572 | [-0.26313,0.13913] | [-0.28059,0.18737] | 0.6651 |
| HIST|F2|PTS_35_70|M_HAZ|brier | 6278 | 0.00015 | [-0.00012,0.00046] | [-0.00014,0.00048] | 0.5722 |
| HIST|F2|PTS_35_70|M_HAZ|logloss | 6278 | 0.00030 | [-0.00025,0.00093] | [-0.00028,0.00095] | 0.5722 |
| HIST|F2|PTS_35_70|M_HAZ|roi | 20 | -0.17949 | [-0.52544,0.20792] | [-0.50079,0.24507] | 0.6358 |
| HIST|F2|PTS_35_70|M_CORE|brier | 6278 | -0.00002 | [-0.00015,0.00012] | [-0.00015,0.00013] | 0.9584 |
| HIST|F2|PTS_35_70|M_CORE|logloss | 6278 | -0.00004 | [-0.00031,0.00025] | [-0.00031,0.00026] | 0.9584 |
| HIST|F2|PTS_35_70|M_TAIL_ONLY|brier | 6278 | 0.00005 | [-0.00015,0.00026] | [-0.00016,0.00026] | 0.8514 |
| HIST|F2|PTS_35_70|M_TAIL_ONLY|logloss | 6278 | 0.00010 | [-0.00030,0.00052] | [-0.00032,0.00052] | 0.8514 |
| HIST|F2|PTS_35_70|M_TAIL_ONLY|roi | 11 | 0.15436 | [-0.34029,0.64172] | [-0.33453,0.63152] | 0.9013 |
| HIST|F2|PTS_35_70|M_C1|brier | 6278 | 0.00002 | [-0.00006,0.00010] | [-0.00006,0.00010] | 0.8514 |
| HIST|F2|PTS_35_70|M_C1|logloss | 6278 | 0.00004 | [-0.00012,0.00020] | [-0.00012,0.00020] | 0.8514 |
| HIST|F2|PTS_35_70|M_C2|brier | 6278 | 0.00001 | [-0.00004,0.00006] | [-0.00004,0.00006] | 0.9013 |
| HIST|F2|PTS_35_70|M_C2|logloss | 6278 | 0.00002 | [-0.00007,0.00012] | [-0.00008,0.00012] | 0.9013 |
| HIST|F2|PTS_35_70|M_C3|brier | 6278 | 0.00000 | [-0.00002,0.00003] | [-0.00002,0.00002] | 0.9713 |
| HIST|F2|PTS_35_70|M_C3|logloss | 6278 | 0.00000 | [-0.00004,0.00005] | [-0.00004,0.00005] | 0.9713 |
| HIST|F2|PTS_35_70|M_HAZ_CRE|brier | 6278 | 0.00015 | [-0.00014,0.00048] | [-0.00018,0.00051] | 0.6253 |
| HIST|F2|PTS_35_70|M_HAZ_CRE|logloss | 6278 | 0.00030 | [-0.00027,0.00096] | [-0.00035,0.00103] | 0.6253 |
| HIST|F2|PTS_35_70|M_HAZ_CRE|roi | 26 | -0.01864 | [-0.32063,0.29787] | [-0.32420,0.40639] | 0.9958 |

## 5. PBP halftime aux (2025-26 chronological, supplementary)
- joined=6286, train=4278, test=2008, cut=2026-02-15; mechanism={"foul_trouble_test": {"n_ft": 458, "n_no": 1550, "bench_gap_mean_ft": 2.678238719068413, "min_mean_ft": 26.421397379912662, "min_mean_no": 26.5058064516129, "over_rate_ft": 0.4672489082969432, "over_rate_no": 0.4941935483870968}, "garbage_pull_test": {"n_big": 322, "n_small": 840, "pulled_rate_big": 0.46273291925465837, "pulled_rate_small": 0.22142857142857142, "last_elapsed_big": 40.101138716356104, "last_elapsed_small": 43.25277777777777}}
- M_LIVE_HAZ: brier delta=-0.00135 CIdate=[-0.00256,-0.00008]; logloss delta=-0.00270 CIdate=[-0.00515,-0.00016]; ROI n=129 roi=-0.0859 CIgid=[-0.21891,0.04183]
- M_LIVE_FULL: brier delta=-0.03528 CIdate=[-0.04287,-0.02813]; logloss delta=-0.07299 CIdate=[-0.09024,-0.05695]; ROI n=711 roi=0.2832 CIgid=[0.22167,0.34376]
- Note: aux baseline is pregame consensus vs halftime-known features -> not tradeable pregame evidence.

## 6. F3 Dec-2026 zero-refit (vs Kalshi mid, real asks)
- M_CORE: brier delta=0.00040 CIdate=[0.00000,0.00080] q=0.2223; logloss delta=0.00085 CIdate=[-0.00019,0.00181] q=0.3394; taker ROI n=41 roi=-0.2647 CIgid=[-0.58509,0.03982] CIdate=[-0.54128,0.01354]
- M_HAZ_COREMAP: brier delta=0.00074 CIdate=[0.00022,0.00128] q=0.0754; logloss delta=0.00157 CIdate=[0.00022,0.00290] q=0.1658; taker ROI n=102 roi=-0.2885 CIgid=[-0.47493,-0.12165] CIdate=[-0.45292,-0.14513]

## 7. Maker fill-conditional diagnostic (shadow_sim)
- {"ALL": {"n": 9989, "fill_rate": 0.12613875262789068, "E_y_fill": 0.526984126984127, "E_y_all": 0.5056562218440285, "adverse_pp": 0.021327905140098524, "cell_stats_L_bid": {"point": {"n": 9989, "n_fill": 1260, "fill_rate": 0.12613875262789068, "y_all": 0.5056562218440285, "y_fill": 0.526984126984127, "y_unfilled": 0.5025776148470615, "adverse_vs_all": 0.021327905140098524, "adverse_vs_unfilled": 0.02440651213706546, "mean_ask": 0.5140915006507158, "mean_p_cal": 0.5047916813510652, "n_p_cal": 9362, "p_cal_coverage": 0.9372309540494544, "realized_hit_rate": 0.5056562218440285, "realized_minus_ask": -0.008435278806687358, "tail_bust_rate": 0.4943437781559715, "roi_uncond_ceil": -0.002454857675528264, "roi_fill_ceil": -0.009738565015733835, "roi_fill_ceil_07": -0.022767745448658536, "roi_fill_exact": 0.0031441691972662307, "roi_fill_fee0": 0.009225905491465661, "n_games": 435, "n_dates": 10,
- note: Maker diagnostic only: shadow_sim covers <15 ET dates; no maker ROI EDGE claim is made from it (CoS-064 guardrail 3 requires >=15 dates).

## 8. Multiplicity & verdict
- Formal tests=184 (BH+ Holm applied globally); hist_support=False, F3 score pass=False, F3 ROI pass=False, coverage gate=True.
- **Verdict: NO EDGE** — promotion requires F3 BH q<=0.05 vs Kalshi mid AND post-fee ROI clustered CI>0 with full >=15 ET-date coverage; fail-closed otherwise. No historical Kalshi mid exists for F1/F2, so the strict both-baseline F1/F2 gate is unverifiable and never certified.

## 9. Artifacts
- `fbq715_fbq687_c1_nba_live_survival_hazard_foul_trouble_coach_garbage_pull.py`, `fbq715_fbq687_c1_nba_live_survival_hazard_foul_trouble_coach_garbage_pull.json`, `fbq715_fbq687_c1_nba_live_survival_hazard_foul_trouble_coach_garbage_pull_preds.csv` (50,011 preds rows); runtime 46.6s.
