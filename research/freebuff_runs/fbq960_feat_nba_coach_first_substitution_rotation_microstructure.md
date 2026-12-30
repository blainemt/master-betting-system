# FBQ-960: NBA Coach Rotation Microstructure (First-Substitution Timing, Staggered Star Pairings, Second-Unit Inheritance) -> NBA Player Props

- Study: `FBQ-960` | generated: 2026-12-29T22:36:14Z | seed: 9602026 | B=2000 game+ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 1185 | BH q<=0.05: 0 (beneficial 0) | Holm<=0.05: 0 (beneficial 0) | coverage gate=False
- Pre-registered primary test: `PTS_OVER_INHERIT_HI` (ROT model, rot_inherit_usage_20 >= 2023-24 p67 threshold 0.1017)
- F3 Design B test ET dates=14 (>=15 required: False); F3 test rows summed across cells=16415

## Bottom Line (strongest counterargument first)
- **Counterargument:** The prop line already embeds season minutes, starter status and team context; first-substitution timing and star-off inheritance are noisy game-to-game, coaches change rotations with fouls, matchups and blowouts, and the real-vig close plus exact taker fees plus bid-ask spread will exceed any small residual early-usage gain.
- Empirical coupling (high vs low prior rot_inherit_usage_20): pts|hi_vs_lo|resid_line: delta=-0.1495 CI_gid=[-0.3577, +0.0666] CI_date=[-0.3521, +0.0665] p_cons=0.918; pts|hi_vs_lo|resid_mkt: delta=-0.0128 CI_gid=[-0.0303, +0.0041] CI_date=[-0.0306, +0.0041] p_cons=0.932; reb|hi_vs_lo|resid_line: delta=0.0184 CI_gid=[-0.0745, +0.1118] CI_date=[-0.0762, +0.1158] p_cons=0.356; reb|hi_vs_lo|resid_mkt: delta=0.0048 CI_gid=[-0.0133, +0.0227] CI_date=[-0.0125, +0.0224] p_cons=0.307; ast|hi_vs_lo|resid_line: delta=-0.0243 CI_gid=[-0.0948, +0.0421] CI_date=[-0.0894, +0.0417] p_cons=0.770; ast|hi_vs_lo|resid_mkt: delta=0.0047 CI_gid=[-0.0124, +0.0219] CI_date=[-0.0128, +0.0220] p_cons=0.309; tpm|hi_vs_lo|resid_line: delta=-0.0229 CI_gid=[-0.0739, +0.0273] CI_date=[-0.0784, +0.0302] p_cons=0.804; tpm|hi_vs_lo|resid_mkt: delta=-0.0064 CI_gid=[-0.0241, +0.0126] CI_date=[-0.0241, +0.0115] p_cons=0.760.
- **Verdict:** **NO EDGE**; confidence: moderate-high for NO EDGE on the pregame coach first-substitution / star-inheritance ROI hypothesis; low beyond Dec-2026 and for live-only use.

## Data & Fixed Split
- Historical F1/F2 real-vig consensus_main rows=73,146 (stats pts/reb/ast/tpm, seasons {'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1284, dates=472, fair==ask=0.000000, dropped=0, po+pu vig mean=0.0685, banned translated_main_fair used=0, date range=['2023-10-24', '2026-04-12']); 2023-24 thresholds (p33/p67 of rot_inherit_usage_20): pts: (0.0322, 0.1017), reb: (0.0318, 0.1015), ast: (0.0318, 0.1012), tpm: (0.0325, 0.1026).
- Historical rotation feature coverage mean=0.995; invented coverage mean=0.995.
- PBP rotation extraction raw player-games=86,966, games=4,035, dates=539; season counts={'2025-26': 26638, '2023-24': 26420, '2024-25': 26304, '2026-27': 7604}; sources={'2023-24': {'games_parsed': 1231, 'pbp_rows_source': 'parquet'}, '2024-25': {'games_parsed': 1230, 'pbp_rows_source': 'parquet'}, '2025-26': {'files': 1237, 'games_parsed': 1230, 'pbp_rows_source': 'slim'}, '2026-27': {'files': 346, 'games_parsed': 344, 'pbp_rows_source': 'raw'}}; skipped games=2, OT games=188, bad subs=71; validation vs box: FGA exact=0.980 MAE=0.021, AST exact=0.997, PTS exact=0.963; first-sub found frac=1.000, star1 first exit found frac=0.998.
- F3 Dec-2026 real Kalshi PTS/REB/AST/3PT: quote files=613, quote rows(all sports)=3,569,610; full-Dec settled all-sport sides=1,491,898 over 23 ET dates; full-Dec settled NBA props tickers=17,087 over 20 ET dates (34,174 ticker-sides); main-line pre-box rows=5679; box-matched rows=5679, unmatched=0, DNP excluded=0, settlement-vs-box mismatches=1, ET quote-vs-box mismatches=0; B1 close matched rows=866; rotation feature coverage=1.000; stat counts={'pts': 1544, 'reb': 1496, 'ast': 1326, 'tpm': 1313}; date range=['2026-12-03', '2026-12-26'].
- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 canonical FBQ-911 Design B rolling-origin 3 folds (12-03..06 -> 12-07..13; 12-03..13 -> 12-14..19; 12-03..19 -> 12-21..26 box cap; 12-27 holdout not fitted); zero game overlap; Nov 28-29 excluded; ET slate dates via America/New_York; features strictly prior-date.
- Guardrails: no translated_main_fair rows; real-vig consensus_main historical + real Kalshi asks F3; exact ceil taker fee; spread<=0.05; DNP excluded; no maker-ROI claim; no SQLite opened; no naive independent SGP baseline.

## Pre-registered Primary Test (`PTS_OVER_INHERIT_HI`, ROT)
- Historical OOS: F1 dBrier=0.00354 dLogLoss=0.00719 (p_cons_LL=1.0000); F2 dBrier=-0.00010 dLogLoss=-0.00019 (p_cons_LL=0.4473) vs B1_market_close.
- F3 vs Kalshi mid: dBrier=0.01238 dLogLoss=0.03429 (p_cons_LL=1.0000); vs B1 close: n=128 dBrier=0.01637 dLogLoss=0.03810.
- Pooled OOS ROI (F1+F2+F3 real prices, fee-adjusted): ALL roi=-13.58% n=5360 dates=334; EDGE0 roi=-14.49% n=740 dates=228; placebo=-11.92%.
- Frozen evaluator (F3 primary): n=584 hit_rate=0.4229 brier=0.1968 vs market=0.1845 roi_post_fee=-7.85%; blind_recompute=REPRO_OK_NO_EDGE.

## Historical F1/F2 OOS vs B1_market_close (top cells, BASE vs ROT)
| fold | cell | model | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|---|
| F1 | PTS_OVER_ALL | BASE | 6499 | 161 | 0.00116 | 0.00232 | [+0.00075, +0.00395] | [+0.00061, +0.00401] | 0.9980 |
| F1 | PTS_OVER_ALL | ROT | 6499 | 161 | 0.00248 | 0.00504 | [+0.00266, +0.00719] | [+0.00262, +0.00751] | 1.0000 |
| F1 | PTS_UNDER_ALL | BASE | 6499 | 161 | 0.00116 | 0.00232 | [+0.00072, +0.00390] | [+0.00056, +0.00413] | 0.9975 |
| F1 | PTS_UNDER_ALL | ROT | 6499 | 161 | 0.00248 | 0.00504 | [+0.00278, +0.00736] | [+0.00249, +0.00757] | 1.0000 |
| F1 | PTS_OVER_INHERIT_HI | BASE | 2383 | 161 | 0.00198 | 0.00400 | [+0.00040, +0.00762] | [+0.00057, +0.00788] | 0.9865 |
| F1 | PTS_OVER_INHERIT_HI | ROT | 2383 | 161 | 0.00354 | 0.00719 | [+0.00292, +0.01141] | [+0.00301, +0.01167] | 1.0000 |
| F1 | PTS_UNDER_INHERIT_HI | BASE | 2383 | 161 | 0.00198 | 0.00400 | [+0.00069, +0.00763] | [+0.00026, +0.00776] | 0.9920 |
| F1 | PTS_UNDER_INHERIT_HI | ROT | 2383 | 161 | 0.00354 | 0.00719 | [+0.00285, +0.01160] | [+0.00280, +0.01140] | 1.0000 |
| F1 | PTS_OVER_INHERIT_LO | BASE | 1939 | 160 | 0.00120 | 0.00241 | [-0.00120, +0.00593] | [-0.00136, +0.00615] | 0.9155 |
| F1 | PTS_OVER_INHERIT_LO | ROT | 1939 | 160 | 0.00344 | 0.00700 | [+0.00225, +0.01164] | [+0.00222, +0.01195] | 1.0000 |
| F1 | PTS_UNDER_INHERIT_LO | BASE | 1939 | 160 | 0.00120 | 0.00241 | [-0.00139, +0.00601] | [-0.00118, +0.00630] | 0.9095 |
| F1 | PTS_UNDER_INHERIT_LO | ROT | 1939 | 160 | 0.00344 | 0.00700 | [+0.00218, +0.01177] | [+0.00187, +0.01185] | 0.9980 |
| F1 | REB_OVER_ALL | BASE | 6405 | 160 | 0.00001 | -0.00001 | [-0.00118, +0.00124] | [-0.00118, +0.00112] | 0.5067 |
| F1 | REB_OVER_ALL | ROT | 6405 | 160 | 0.00032 | 0.00061 | [-0.00101, +0.00223] | [-0.00100, +0.00223] | 0.7811 |
| F1 | REB_UNDER_ALL | BASE | 6405 | 160 | 0.00001 | -0.00001 | [-0.00120, +0.00113] | [-0.00114, +0.00117] | 0.4978 |
| F1 | REB_UNDER_ALL | ROT | 6405 | 160 | 0.00032 | 0.00061 | [-0.00098, +0.00216] | [-0.00107, +0.00228] | 0.7741 |
| F1 | REB_OVER_INHERIT_HI | BASE | 2368 | 160 | 0.00090 | 0.00179 | [-0.00125, +0.00479] | [-0.00150, +0.00495] | 0.8696 |
| F1 | REB_OVER_INHERIT_HI | ROT | 2368 | 160 | 0.00259 | 0.00528 | [+0.00054, +0.00994] | [+0.00024, +0.01020] | 0.9890 |
| F1 | REB_UNDER_INHERIT_HI | BASE | 2368 | 160 | 0.00090 | 0.00179 | [-0.00135, +0.00481] | [-0.00126, +0.00485] | 0.8751 |
| F1 | REB_UNDER_INHERIT_HI | ROT | 2368 | 160 | 0.00259 | 0.00528 | [+0.00039, +0.00990] | [+0.00046, +0.01060] | 0.9835 |
| F1 | REB_OVER_INHERIT_LO | BASE | 1902 | 159 | 0.00121 | 0.00245 | [-0.00053, +0.00542] | [-0.00036, +0.00538] | 0.9550 |
| F1 | REB_OVER_INHERIT_LO | ROT | 1902 | 159 | 0.00368 | 0.00751 | [+0.00274, +0.01238] | [+0.00289, +0.01224] | 0.9995 |
| F1 | REB_UNDER_INHERIT_LO | BASE | 1902 | 159 | 0.00121 | 0.00245 | [-0.00065, +0.00566] | [-0.00032, +0.00530] | 0.9570 |
| F1 | REB_UNDER_INHERIT_LO | ROT | 1902 | 159 | 0.00368 | 0.00751 | [+0.00270, +0.01251] | [+0.00256, +0.01247] | 0.9995 |
| F1 | AST_OVER_ALL | BASE | 6241 | 160 | -0.00016 | -0.00034 | [-0.00114, +0.00046] | [-0.00110, +0.00047] | 0.2024 |
| F1 | AST_OVER_ALL | ROT | 6241 | 160 | -0.00003 | -0.00008 | [-0.00143, +0.00128] | [-0.00134, +0.00116] | 0.4543 |
| F1 | AST_UNDER_ALL | BASE | 6241 | 160 | -0.00016 | -0.00034 | [-0.00114, +0.00048] | [-0.00120, +0.00050] | 0.2219 |
| F1 | AST_UNDER_ALL | ROT | 6241 | 160 | -0.00003 | -0.00008 | [-0.00142, +0.00119] | [-0.00132, +0.00116] | 0.4578 |
| F1 | AST_OVER_INHERIT_HI | BASE | 2305 | 160 | 0.00063 | 0.00126 | [-0.00148, +0.00404] | [-0.00127, +0.00390] | 0.8351 |
| F1 | AST_OVER_INHERIT_HI | ROT | 2305 | 160 | 0.00294 | 0.00618 | [+0.00106, +0.01123] | [+0.00109, +0.01115] | 0.9910 |
| F1 | AST_UNDER_INHERIT_HI | BASE | 2305 | 160 | 0.00063 | 0.00126 | [-0.00140, +0.00377] | [-0.00130, +0.00378] | 0.8181 |
| F1 | AST_UNDER_INHERIT_HI | ROT | 2305 | 160 | 0.00294 | 0.00618 | [+0.00098, +0.01155] | [+0.00085, +0.01139] | 0.9895 |
| F1 | AST_OVER_INHERIT_LO | BASE | 1851 | 159 | 0.00160 | 0.00331 | [+0.00048, +0.00649] | [+0.00019, +0.00661] | 0.9875 |
| F1 | AST_OVER_INHERIT_LO | ROT | 1851 | 159 | 0.00265 | 0.00549 | [+0.00165, +0.00945] | [+0.00194, +0.00918] | 0.9995 |
| F1 | AST_UNDER_INHERIT_LO | BASE | 1851 | 159 | 0.00160 | 0.00331 | [+0.00040, +0.00653] | [+0.00004, +0.00671] | 0.9890 |
| F1 | AST_UNDER_INHERIT_LO | ROT | 1851 | 159 | 0.00265 | 0.00549 | [+0.00181, +0.00919] | [+0.00190, +0.00941] | 0.9995 |
| F1 | 3PT_OVER_ALL | BASE | 5865 | 160 | 0.00124 | 0.00256 | [+0.00094, +0.00419] | [+0.00103, +0.00414] | 1.0000 |
| F1 | 3PT_OVER_ALL | ROT | 5865 | 160 | 0.00164 | 0.00350 | [+0.00146, +0.00560] | [+0.00155, +0.00556] | 1.0000 |
| F1 | 3PT_UNDER_ALL | BASE | 5858 | 160 | 0.00125 | 0.00257 | [+0.00098, +0.00421] | [+0.00106, +0.00426] | 0.9995 |
| F1 | 3PT_UNDER_ALL | ROT | 5858 | 160 | 0.00165 | 0.00351 | [+0.00142, +0.00563] | [+0.00143, +0.00542] | 0.9995 |
| F1 | 3PT_OVER_INHERIT_HI | BASE | 2147 | 159 | 0.00264 | 0.00539 | [+0.00094, +0.00985] | [+0.00120, +0.00957] | 0.9915 |
| F1 | 3PT_OVER_INHERIT_HI | ROT | 2147 | 159 | 0.00449 | 0.00955 | [+0.00326, +0.01552] | [+0.00331, +0.01558] | 0.9995 |
| F1 | 3PT_UNDER_INHERIT_HI | BASE | 2144 | 159 | 0.00264 | 0.00542 | [+0.00085, +0.00982] | [+0.00113, +0.00956] | 0.9920 |
| F1 | 3PT_UNDER_INHERIT_HI | ROT | 2144 | 159 | 0.00450 | 0.00957 | [+0.00335, +0.01575] | [+0.00343, +0.01563] | 0.9995 |
| F1 | 3PT_OVER_INHERIT_LO | BASE | 1761 | 159 | 0.00088 | 0.00183 | [-0.00083, +0.00459] | [-0.00113, +0.00477] | 0.9145 |
| F1 | 3PT_OVER_INHERIT_LO | ROT | 1761 | 159 | 0.00291 | 0.00610 | [+0.00146, +0.01034] | [+0.00181, +0.01071] | 0.9975 |
| F1 | 3PT_UNDER_INHERIT_LO | BASE | 1760 | 159 | 0.00089 | 0.00184 | [-0.00090, +0.00456] | [-0.00103, +0.00485] | 0.8936 |
| F1 | 3PT_UNDER_INHERIT_LO | ROT | 1760 | 159 | 0.00291 | 0.00611 | [+0.00126, +0.01072] | [+0.00188, +0.01034] | 0.9970 |
| F2 | PTS_OVER_ALL | BASE | 6286 | 159 | 0.00041 | 0.00083 | [-0.00018, +0.00183] | [-0.00015, +0.00184] | 0.9495 |
| F2 | PTS_OVER_ALL | ROT | 6286 | 159 | 0.00057 | 0.00114 | [-0.00013, +0.00241] | [-0.00005, +0.00240] | 0.9705 |
| F2 | PTS_UNDER_ALL | BASE | 6286 | 159 | 0.00041 | 0.00083 | [-0.00020, +0.00179] | [-0.00011, +0.00181] | 0.9545 |
| F2 | PTS_UNDER_ALL | ROT | 6286 | 159 | 0.00057 | 0.00114 | [-0.00010, +0.00232] | [-0.00011, +0.00240] | 0.9640 |
| F2 | PTS_OVER_INHERIT_HI | BASE | 2393 | 159 | 0.00002 | 0.00003 | [-0.00199, +0.00209] | [-0.00184, +0.00195] | 0.5142 |
| F2 | PTS_OVER_INHERIT_HI | ROT | 2393 | 159 | -0.00010 | -0.00019 | [-0.00267, +0.00236] | [-0.00283, +0.00230] | 0.4473 |
| F2 | PTS_UNDER_INHERIT_HI | BASE | 2393 | 159 | 0.00002 | 0.00003 | [-0.00209, +0.00221] | [-0.00196, +0.00195] | 0.5272 |
| F2 | PTS_UNDER_INHERIT_HI | ROT | 2393 | 159 | -0.00010 | -0.00019 | [-0.00265, +0.00232] | [-0.00289, +0.00247] | 0.4578 |
| F2 | PTS_OVER_INHERIT_LO | BASE | 1697 | 158 | 0.00115 | 0.00235 | [-0.00052, +0.00546] | [-0.00065, +0.00517] | 0.9470 |
| F2 | PTS_OVER_INHERIT_LO | ROT | 1697 | 158 | 0.00235 | 0.00478 | [+0.00090, +0.00863] | [+0.00096, +0.00858] | 0.9915 |
| F2 | PTS_UNDER_INHERIT_LO | BASE | 1697 | 158 | 0.00115 | 0.00235 | [-0.00081, +0.00523] | [-0.00058, +0.00510] | 0.9450 |
| F2 | PTS_UNDER_INHERIT_LO | ROT | 1697 | 158 | 0.00235 | 0.00478 | [+0.00089, +0.00842] | [+0.00098, +0.00882] | 0.9930 |
| F2 | REB_OVER_ALL | BASE | 6140 | 159 | 0.00008 | 0.00016 | [-0.00098, +0.00131] | [-0.00100, +0.00133] | 0.6167 |
| F2 | REB_OVER_ALL | ROT | 6140 | 159 | 0.00051 | 0.00102 | [-0.00027, +0.00239] | [-0.00024, +0.00240] | 0.9405 |
| F2 | REB_UNDER_ALL | BASE | 6140 | 159 | 0.00008 | 0.00016 | [-0.00103, +0.00129] | [-0.00099, +0.00136] | 0.6157 |
| F2 | REB_UNDER_ALL | ROT | 6140 | 159 | 0.00051 | 0.00102 | [-0.00034, +0.00235] | [-0.00029, +0.00231] | 0.9330 |
| F2 | REB_OVER_INHERIT_HI | BASE | 2355 | 159 | 0.00043 | 0.00088 | [-0.00153, +0.00338] | [-0.00168, +0.00338] | 0.7481 |
| F2 | REB_OVER_INHERIT_HI | ROT | 2355 | 159 | 0.00262 | 0.00530 | [+0.00140, +0.00947] | [+0.00147, +0.00921] | 0.9980 |
| F2 | REB_UNDER_INHERIT_HI | BASE | 2355 | 159 | 0.00043 | 0.00088 | [-0.00166, +0.00332] | [-0.00159, +0.00327] | 0.7536 |
| F2 | REB_UNDER_INHERIT_HI | ROT | 2355 | 159 | 0.00262 | 0.00530 | [+0.00140, +0.00914] | [+0.00157, +0.00880] | 0.9965 |
| F2 | REB_OVER_INHERIT_LO | BASE | 1640 | 158 | 0.00041 | 0.00083 | [-0.00196, +0.00372] | [-0.00205, +0.00390] | 0.7151 |
| F2 | REB_OVER_INHERIT_LO | ROT | 1640 | 158 | 0.00081 | 0.00163 | [-0.00176, +0.00492] | [-0.00149, +0.00508] | 0.8716 |
| F2 | REB_UNDER_INHERIT_LO | BASE | 1640 | 158 | 0.00041 | 0.00083 | [-0.00195, +0.00353] | [-0.00211, +0.00379] | 0.7121 |
| F2 | REB_UNDER_INHERIT_LO | ROT | 1640 | 158 | 0.00081 | 0.00163 | [-0.00181, +0.00482] | [-0.00156, +0.00511] | 0.8556 |
| F2 | AST_OVER_ALL | BASE | 5638 | 159 | 0.00004 | 0.00009 | [-0.00111, +0.00129] | [-0.00106, +0.00122] | 0.5662 |
| F2 | AST_OVER_ALL | ROT | 5638 | 159 | 0.00024 | 0.00050 | [-0.00099, +0.00199] | [-0.00099, +0.00193] | 0.7451 |
| F2 | AST_UNDER_ALL | BASE | 5638 | 159 | 0.00004 | 0.00009 | [-0.00113, +0.00134] | [-0.00111, +0.00128] | 0.5652 |
| F2 | AST_UNDER_ALL | ROT | 5638 | 159 | 0.00024 | 0.00050 | [-0.00107, +0.00198] | [-0.00097, +0.00205] | 0.7456 |
| F2 | AST_OVER_INHERIT_HI | BASE | 2166 | 159 | -0.00044 | -0.00087 | [-0.00343, +0.00177] | [-0.00327, +0.00144] | 0.2614 |
| F2 | AST_OVER_INHERIT_HI | ROT | 2166 | 159 | 0.00021 | 0.00046 | [-0.00333, +0.00458] | [-0.00287, +0.00375] | 0.6017 |
| F2 | AST_UNDER_INHERIT_HI | BASE | 2166 | 159 | -0.00044 | -0.00087 | [-0.00344, +0.00160] | [-0.00333, +0.00142] | 0.2419 |
| F2 | AST_UNDER_INHERIT_HI | ROT | 2166 | 159 | 0.00021 | 0.00046 | [-0.00348, +0.00427] | [-0.00296, +0.00384] | 0.6252 |

## F3 Dec-2026 OOS (Design B folds, real Kalshi asks)
| cell | model | n_test | dates | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|
| PTS_OVER_ALL | BASE | 1346 | 14 | 0.00318 | 0.00862 | [+0.00023, +0.01735] | [+0.00057, +0.01819] | 0.9830 |
| PTS_OVER_ALL | BASE|B1close | 269 |  | 0.00924 | 0.01973 | [-0.00431, +0.04767] | [+0.00480, +0.03544] | 0.9940 |
| PTS_OVER_ALL | ROT | 1346 | 14 | 0.00652 | 0.01652 | [+0.00681, +0.02713] | [+0.00884, +0.02425] | 1.0000 |
| PTS_OVER_ALL | ROT|B1close | 269 |  | 0.01411 | 0.03187 | [+0.00694, +0.05746] | [+0.01487, +0.04971] | 1.0000 |
| PTS_UNDER_ALL | BASE | 1337 | 14 | 0.00322 | 0.00874 | [-0.00055, +0.01846] | [+0.00082, +0.01903] | 0.9880 |
| PTS_UNDER_ALL | BASE|B1close | 269 |  | 0.00973 | 0.02075 | [-0.00429, +0.04939] | [+0.00595, +0.03592] | 0.9950 |
| PTS_UNDER_ALL | ROT | 1337 | 14 | 0.00656 | 0.01667 | [+0.00689, +0.02673] | [+0.00846, +0.02494] | 1.0000 |
| PTS_UNDER_ALL | ROT|B1close | 269 |  | 0.01445 | 0.03250 | [+0.00759, +0.06043] | [+0.01512, +0.04990] | 1.0000 |
| PTS_OVER_INHERIT_HI | BASE | 584 | 14 | 0.00823 | 0.02368 | [+0.00822, +0.03967] | [+0.01475, +0.03303] | 1.0000 |
| PTS_OVER_INHERIT_HI | BASE|B1close | 128 |  | 0.00739 | 0.01717 | [-0.02548, +0.06410] | [-0.00613, +0.04021] | 0.9185 |
| PTS_OVER_INHERIT_HI | ROT | 584 | 14 | 0.01238 | 0.03429 | [+0.01579, +0.05322] | [+0.01996, +0.04865] | 1.0000 |
| PTS_OVER_INHERIT_HI | ROT|B1close | 128 |  | 0.01637 | 0.03810 | [-0.00884, +0.08980] | [-0.00154, +0.07690] | 0.9675 |
| PTS_UNDER_INHERIT_HI | BASE | 579 | 14 | 0.00838 | 0.02411 | [+0.00849, +0.04041] | [+0.01535, +0.03395] | 1.0000 |
| PTS_UNDER_INHERIT_HI | BASE|B1close | 128 |  | 0.00864 | 0.02005 | [-0.02230, +0.06868] | [-0.00605, +0.04453] | 0.9385 |
| PTS_UNDER_INHERIT_HI | ROT | 579 | 14 | 0.01255 | 0.03489 | [+0.01760, +0.05475] | [+0.01952, +0.04956] | 1.0000 |
| PTS_UNDER_INHERIT_HI | ROT|B1close | 128 |  | 0.01746 | 0.04064 | [-0.00559, +0.09565] | [-0.00196, +0.08115] | 0.9640 |
| PTS_OVER_INHERIT_LO | BASE | 347 | 14 | 0.00401 | 0.00990 | [-0.00794, +0.02856] | [-0.00008, +0.02215] | 0.9740 |
| PTS_OVER_INHERIT_LO | BASE|B1close | 61 |  | 0.00108 | 0.00846 | [-0.05435, +0.07331] | [-0.03979, +0.05992] | 0.6402 |
| PTS_OVER_INHERIT_LO | ROT | 347 | 14 | 0.00675 | 0.01707 | [-0.00712, +0.04335] | [+0.00031, +0.03615] | 0.9780 |
| PTS_OVER_INHERIT_LO | ROT|B1close | 61 |  | -0.00100 | 0.00167 | [-0.07377, +0.08074] | [-0.06317, +0.07015] | 0.5212 |
| PTS_UNDER_INHERIT_LO | BASE | 347 | 14 | 0.00401 | 0.00990 | [-0.00651, +0.02831] | [-0.00036, +0.02227] | 0.9695 |
| PTS_UNDER_INHERIT_LO | BASE|B1close | 61 |  | 0.00108 | 0.00846 | [-0.05995, +0.07408] | [-0.03951, +0.05736] | 0.6562 |
| PTS_UNDER_INHERIT_LO | ROT | 347 | 14 | 0.00674 | 0.01709 | [-0.00713, +0.04155] | [+0.00034, +0.03593] | 0.9765 |
| PTS_UNDER_INHERIT_LO | ROT|B1close | 61 |  | -0.00100 | 0.00167 | [-0.07516, +0.07908] | [-0.06345, +0.07057] | 0.5292 |
| REB_OVER_ALL | BASE | 1311 | 14 | 0.00214 | 0.00514 | [-0.00247, +0.01268] | [-0.00386, +0.01185] | 0.8981 |
| REB_OVER_ALL | BASE|B1close | 250 |  | 0.00747 | 0.01646 | [-0.00651, +0.03797] | [-0.00436, +0.02988] | 0.9455 |
| REB_OVER_ALL | ROT | 1311 | 14 | 0.00605 | 0.01608 | [+0.00534, +0.02729] | [+0.00139, +0.02961] | 0.9995 |
| REB_OVER_ALL | ROT|B1close | 250 |  | 0.01308 | 0.03148 | [+0.00381, +0.05945] | [-0.00301, +0.05707] | 0.9855 |
| REB_UNDER_ALL | BASE | 1306 | 14 | 0.00209 | 0.00495 | [-0.00278, +0.01233] | [-0.00428, +0.01182] | 0.8871 |
| REB_UNDER_ALL | BASE|B1close | 250 |  | 0.00754 | 0.01662 | [-0.00446, +0.03992] | [-0.00227, +0.03062] | 0.9590 |
| REB_UNDER_ALL | ROT | 1306 | 14 | 0.00599 | 0.01583 | [+0.00496, +0.02683] | [+0.00205, +0.02826] | 0.9940 |
| REB_UNDER_ALL | ROT|B1close | 250 |  | 0.01313 | 0.03160 | [+0.00436, +0.05998] | [-0.00539, +0.05637] | 0.9855 |
| REB_OVER_INHERIT_HI | BASE | 573 | 14 | 0.00580 | 0.01368 | [+0.00209, +0.02524] | [-0.00004, +0.02619] | 0.9890 |
| REB_OVER_INHERIT_HI | BASE|B1close | 101 |  | 0.01046 | 0.01964 | [-0.01610, +0.05308] | [-0.00717, +0.04544] | 0.9230 |
| REB_OVER_INHERIT_HI | ROT | 573 | 14 | 0.00815 | 0.02078 | [+0.00083, +0.04174] | [+0.00179, +0.04214] | 0.9845 |
| REB_OVER_INHERIT_HI | ROT|B1close | 101 |  | 0.00789 | 0.01272 | [-0.04273, +0.07384] | [-0.03032, +0.07344] | 0.6397 |
| REB_UNDER_INHERIT_HI | BASE | 570 | 14 | 0.00569 | 0.01320 | [+0.00159, +0.02594] | [-0.00023, +0.02576] | 0.9860 |
| REB_UNDER_INHERIT_HI | BASE|B1close | 101 |  | 0.01046 | 0.01954 | [-0.01612, +0.05333] | [-0.00647, +0.04543] | 0.9370 |
| REB_UNDER_INHERIT_HI | ROT | 570 | 14 | 0.00785 | 0.01922 | [-0.00147, +0.03915] | [+0.00024, +0.03970] | 0.9765 |
| REB_UNDER_INHERIT_HI | ROT|B1close | 101 |  | 0.00755 | 0.01185 | [-0.04289, +0.07181] | [-0.03171, +0.07203] | 0.6297 |
| REB_OVER_INHERIT_LO | BASE | 337 | 14 | 0.01353 | 0.03198 | [+0.00731, +0.05720] | [+0.00717, +0.06303] | 1.0000 |
| REB_OVER_INHERIT_LO | BASE|B1close | 63 |  | 0.04442 | 0.09807 | [+0.02689, +0.17787] | [+0.04891, +0.14081] | 1.0000 |
| REB_OVER_INHERIT_LO | ROT | 337 | 14 | 0.02370 | 0.06241 | [+0.02948, +0.09788] | [+0.02016, +0.10342] | 1.0000 |
| REB_OVER_INHERIT_LO | ROT|B1close | 63 |  | 0.06010 | 0.13646 | [+0.04776, +0.24120] | [+0.05172, +0.20756] | 0.9990 |
| REB_UNDER_INHERIT_LO | BASE | 336 | 14 | 0.01357 | 0.03220 | [+0.00890, +0.05804] | [+0.00744, +0.06283] | 1.0000 |
| REB_UNDER_INHERIT_LO | BASE|B1close | 63 |  | 0.04424 | 0.09764 | [+0.02321, +0.17777] | [+0.04524, +0.14137] | 0.9995 |
| REB_UNDER_INHERIT_LO | ROT | 336 | 14 | 0.02387 | 0.06308 | [+0.03115, +0.09916] | [+0.02128, +0.10352] | 1.0000 |
| REB_UNDER_INHERIT_LO | ROT|B1close | 63 |  | 0.06013 | 0.13664 | [+0.05324, +0.23678] | [+0.04987, +0.20668] | 0.9995 |
| AST_OVER_ALL | BASE | 1085 | 14 | 0.00391 | 0.01202 | [+0.00552, +0.01915] | [+0.00617, +0.01735] | 1.0000 |
| AST_OVER_ALL | BASE|B1close | 148 |  | 0.00729 | 0.01591 | [-0.00337, +0.03332] | [+0.00070, +0.02980] | 0.9775 |
| AST_OVER_ALL | ROT | 1085 | 14 | 0.01062 | 0.03234 | [+0.01707, +0.05023] | [+0.02071, +0.04580] | 1.0000 |
| AST_OVER_ALL | ROT|B1close | 148 |  | 0.01950 | 0.04310 | [+0.00786, +0.08042] | [+0.01002, +0.09183] | 0.9995 |
| AST_UNDER_ALL | BASE | 1028 | 14 | 0.00456 | 0.01354 | [+0.00676, +0.02058] | [+0.00811, +0.01829] | 1.0000 |
| AST_UNDER_ALL | BASE|B1close | 148 |  | 0.00890 | 0.01953 | [+0.00171, +0.03638] | [+0.00414, +0.03475] | 0.9935 |
| AST_UNDER_ALL | ROT | 1028 | 14 | 0.01186 | 0.03564 | [+0.01925, +0.05379] | [+0.02219, +0.04983] | 1.0000 |
| AST_UNDER_ALL | ROT|B1close | 148 |  | 0.02228 | 0.05011 | [+0.01333, +0.09055] | [+0.01524, +0.10100] | 1.0000 |
| AST_OVER_INHERIT_HI | BASE | 489 | 14 | 0.00300 | 0.01015 | [-0.00594, +0.02703] | [-0.00689, +0.02509] | 0.8821 |
| AST_OVER_INHERIT_HI | BASE|B1close | 60 |  | -0.00696 | -0.01861 | [-0.06329, +0.02184] | [-0.06309, +0.01436] | 0.1934 |
| AST_OVER_INHERIT_HI | ROT | 489 | 14 | 0.01096 | 0.03026 | [+0.00444, +0.05691] | [+0.00138, +0.05902] | 0.9900 |
| AST_OVER_INHERIT_HI | ROT|B1close | 60 |  | -0.02528 | -0.06541 | [-0.12413, -0.00113] | [-0.10149, -0.01155] | 0.0235 |
| AST_UNDER_INHERIT_HI | BASE | 462 | 14 | 0.00386 | 0.01100 | [-0.00537, +0.02862] | [-0.00437, +0.02465] | 0.9225 |
| AST_UNDER_INHERIT_HI | BASE|B1close | 60 |  | 0.00026 | -0.00234 | [-0.04797, +0.04494] | [-0.05136, +0.04146] | 0.4638 |
| AST_UNDER_INHERIT_HI | ROT | 462 | 14 | 0.01442 | 0.03782 | [+0.00827, +0.06860] | [+0.00816, +0.07118] | 0.9950 |
| AST_UNDER_INHERIT_HI | ROT|B1close | 60 |  | -0.01268 | -0.03855 | [-0.10427, +0.03136] | [-0.07458, +0.00832] | 0.1419 |
| AST_OVER_INHERIT_LO | BASE | 271 | 14 | 0.00409 | 0.00803 | [-0.01090, +0.02750] | [-0.01207, +0.02724] | 0.8096 |
| AST_OVER_INHERIT_LO | BASE|B1close | 41 |  | 0.00869 | 0.01509 | [-0.05888, +0.08750] | [-0.06355, +0.07177] | 0.6837 |
| AST_OVER_INHERIT_LO | ROT | 271 | 14 | 0.00538 | 0.01100 | [-0.01140, +0.03723] | [-0.00911, +0.03026] | 0.8466 |
| AST_OVER_INHERIT_LO | ROT|B1close | 41 |  | -0.00041 | -0.00686 | [-0.09908, +0.08446] | [-0.12341, +0.08361] | 0.4553 |
| AST_UNDER_INHERIT_LO | BASE | 255 | 14 | 0.00449 | 0.00921 | [-0.01300, +0.03263] | [-0.01182, +0.03015] | 0.8056 |
| AST_UNDER_INHERIT_LO | BASE|B1close | 41 |  | 0.00532 | 0.01179 | [-0.07054, +0.09157] | [-0.05982, +0.06979] | 0.6322 |
| AST_UNDER_INHERIT_LO | ROT | 255 | 14 | 0.00575 | 0.01210 | [-0.01415, +0.03960] | [-0.00791, +0.02757] | 0.8751 |
| AST_UNDER_INHERIT_LO | ROT|B1close | 41 |  | -0.00310 | -0.01125 | [-0.10164, +0.07648] | [-0.12676, +0.06788] | 0.4053 |
| 3PT_OVER_ALL | BASE | 1141 | 14 | 0.00374 | 0.01178 | [+0.00271, +0.02056] | [+0.00639, +0.01745] | 1.0000 |
| 3PT_OVER_ALL | BASE|B1close | 199 |  | 0.01168 | 0.03039 | [+0.00654, +0.05636] | [+0.00629, +0.05335] | 0.9950 |
| 3PT_OVER_ALL | ROT | 1141 | 14 | 0.00706 | 0.02173 | [+0.00909, +0.03417] | [+0.01399, +0.03051] | 1.0000 |
| 3PT_OVER_ALL | ROT|B1close | 199 |  | 0.01333 | 0.03478 | [+0.00607, +0.06661] | [-0.00344, +0.06579] | 0.9895 |
| 3PT_UNDER_ALL | BASE | 1132 | 14 | 0.00384 | 0.01262 | [+0.00326, +0.02261] | [+0.00516, +0.02132] | 1.0000 |
| 3PT_UNDER_ALL | BASE|B1close | 199 |  | 0.01149 | 0.03076 | [+0.00666, +0.05775] | [+0.00374, +0.05285] | 0.9960 |
| 3PT_UNDER_ALL | ROT | 1132 | 14 | 0.00752 | 0.02446 | [+0.01078, +0.03832] | [+0.01460, +0.03709] | 1.0000 |
| 3PT_UNDER_ALL | ROT|B1close | 199 |  | 0.01370 | 0.03704 | [+0.00697, +0.07120] | [-0.00201, +0.06932] | 0.9900 |
| 3PT_OVER_INHERIT_HI | BASE | 504 | 14 | 0.00685 | 0.02098 | [+0.00067, +0.04150] | [+0.00238, +0.04043] | 0.9865 |
| 3PT_OVER_INHERIT_HI | BASE|B1close | 91 |  | 0.01906 | 0.04769 | [+0.00258, +0.09636] | [-0.00976, +0.11144] | 0.9820 |
| 3PT_OVER_INHERIT_HI | ROT | 504 | 14 | 0.01541 | 0.05308 | [+0.02382, +0.08530] | [+0.03269, +0.07153] | 1.0000 |
| 3PT_OVER_INHERIT_HI | ROT|B1close | 91 |  | 0.02408 | 0.06898 | [+0.00510, +0.13199] | [-0.00263, +0.16216] | 0.9820 |
| 3PT_UNDER_INHERIT_HI | BASE | 498 | 14 | 0.00702 | 0.02181 | [+0.00078, +0.04318] | [+0.00440, +0.03990] | 0.9935 |
| 3PT_UNDER_INHERIT_HI | BASE|B1close | 91 |  | 0.01881 | 0.04714 | [-0.00199, +0.09381] | [-0.00555, +0.11018] | 0.9685 |
| 3PT_UNDER_INHERIT_HI | ROT | 498 | 14 | 0.01570 | 0.05412 | [+0.02722, +0.08754] | [+0.03501, +0.07251] | 1.0000 |
| 3PT_UNDER_INHERIT_HI | ROT|B1close | 91 |  | 0.02374 | 0.06808 | [+0.01065, +0.13243] | [-0.00149, +0.15964] | 0.9890 |
| 3PT_OVER_INHERIT_LO | BASE | 289 | 14 | 0.00016 | -0.00154 | [-0.01403, +0.01114] | [-0.00855, +0.00556] | 0.4193 |
| 3PT_OVER_INHERIT_LO | BASE|B1close | 48 |  | 0.01993 | 0.04356 | [-0.00428, +0.09034] | [+0.02374, +0.07375] | 1.0000 |

## Pooled OOS Fee-Adjusted ROI (real prices, top by |roi| / primary)
| cell|model|arm | n | dates | ROI | CI_gid | CI_date | placebo_roi |
|---|---|---|---|---|---|---|
| 3PT_UNDER_INHERIT_LO|BASE|EDGE0 | 83 | 29 | +14.95% | [+1.28%, +29.83%] | [+3.33%, +31.25%] | -5.18% |
| 3PT_UNDER_INHERIT_LO|BASE|EDGE2 | 39 | 9 | +9.12% | [-12.12%, +32.43%] | [-9.81%, +38.58%] | -5.08% |
| PTS_UNDER_ALL|BASE|EDGE2 | 275 | 62 | +4.11% | [-4.19%, +12.24%] | [-4.27%, +14.02%] | -4.70% |
| REB_OVER_INHERIT_HI|BASE|EDGE2 | 189 | 46 | +3.10% | [-7.97%, +14.46%] | [-6.59%, +16.69%] | -11.43% |
| REB_UNDER_ALL|BASE|EDGE2 | 419 | 59 | +1.84% | [-5.67%, +8.38%] | [-5.17%, +9.04%] | -4.54% |
| AST_UNDER_ALL|ROT|EDGE0 | 901 | 235 | +0.91% | [-3.90%, +5.78%] | [-3.46%, +6.26%] | -6.84% |
| AST_UNDER_INHERIT_HI|ROT|EDGE2 | 572 | 208 | +0.81% | [-5.24%, +6.74%] | [-5.88%, +7.52%] | -8.53% |
| AST_UNDER_ALL|ROT|EDGE2 | 480 | 118 | +0.31% | [-5.52%, +6.63%] | [-4.81%, +8.41%] | -5.64% |
| REB_UNDER_ALL|ROT|EDGE2 | 559 | 102 | -0.93% | [-6.57%, +4.83%] | [-6.77%, +5.34%] | -3.61% |
| PTS_OVER_INHERIT_LO|ROT|EDGE2 | 293 | 155 | -1.09% | [-11.65%, +9.09%] | [-12.77%, +9.80%] | -12.42% |
| AST_OVER_INHERIT_HI|BASE|EDGE2 | 119 | 18 | -1.68% | [-14.58%, +10.87%] | [-14.39%, +9.09%] | -7.50% |
| REB_UNDER_ALL|BASE|EDGE0 | 770 | 149 | -1.76% | [-7.57%, +4.03%] | [-7.50%, +3.45%] | -5.30% |
| AST_UNDER_INHERIT_HI|BASE|EDGE0 | 377 | 122 | -1.85% | [-9.27%, +5.39%] | [-9.02%, +5.75%] | -5.68% |
| AST_UNDER_INHERIT_LO|ROT|EDGE0 | 227 | 109 | -2.20% | [-12.94%, +8.71%] | [-13.15%, +8.31%] | -8.45% |
| 3PT_UNDER_INHERIT_LO|ROT|EDGE2 | 190 | 87 | -2.45% | [-14.29%, +8.87%] | [-14.72%, +8.19%] | -6.58% |
| 3PT_UNDER_INHERIT_HI|ROT|EDGE2 | 560 | 169 | -2.53% | [-9.30%, +4.08%] | [-8.96%, +4.18%] | -5.68% |
| AST_UNDER_INHERIT_HI|ROT|EDGE0 | 793 | 255 | -2.55% | [-8.20%, +3.03%] | [-8.46%, +3.12%] | -8.43% |
| 3PT_UNDER_INHERIT_HI|ROT|EDGE0 | 853 | 236 | -2.72% | [-8.10%, +2.76%] | [-7.80%, +2.39%] | -5.52% |
| REB_UNDER_ALL|ROT|EDGE0 | 1074 | 202 | -2.83% | [-7.41%, +1.76%] | [-7.92%, +2.15%] | -4.64% |
| PTS_OVER_INHERIT_LO|BASE|EDGE2 | 149 | 59 | -3.08% | [-17.60%, +10.50%] | [-19.97%, +11.94%] | -8.73% |
| REB_UNDER_INHERIT_HI|ROT|EDGE2 | 480 | 160 | -3.58% | [-11.05%, +3.83%] | [-11.47%, +3.96%] | -7.24% |
| AST_OVER_INHERIT_LO|BASE|EDGE2 | 105 | 37 | -3.70% | [-21.78%, +13.83%] | [-20.53%, +12.37%] | -9.80% |
| PTS_UNDER_INHERIT_LO|BASE|EDGE0 | 313 | 127 | -3.78% | [-13.16%, +5.28%] | [-13.56%, +5.82%] | -5.96% |
| 3PT_OVER_ALL|ROT|EDGE2 | 523 | 103 | -3.80% | [-10.84%, +3.06%] | [-12.03%, +2.41%] | -11.34% |
| REB_OVER_ALL|BASE|EDGE2 | 259 | 22 | -4.27% | [-16.65%, +7.42%] | [-16.86%, +9.68%] | -10.46% |

## Invented Candidate Variables (autonomous PBP feature discovery, WF-tested vs BASE)
| candidate | verified local source columns | source | F1 dLL vs B1 | p_raw | q_bh |
|---|---|---|---|---|---|
| cand_rim_rate_20 | nba_plays shot_distance/type layup-dunk (FGA <=4ft share, prior 20g) | PBP nba_plays + box | 0.00401 | 0.9900 | 1.0000 |
| cand_three_rate_20 | nba_plays text 'three point' / points_attempted==3 (3PA share) | PBP nba_plays + box | 0.00417 | 0.9915 | 1.0000 |
| cand_assist_per_fga_20 | nba_plays assist athlete + FGA (AST/FGA creation ratio) | PBP nba_plays + box | 0.00441 | 0.9940 | 1.0000 |
| cand_pts_per_fga_20 | nba_plays scoring_play/score_value + FTA (points per shot attempt) | PBP nba_plays + box | 0.00554 | 0.9985 | 1.0000 |
| cand_assisted_fgm_rate_20 | nba_plays is_assisted/assist text (assisted FGM share) | PBP nba_plays + box | 0.00435 | 0.9955 | 1.0000 |
| cand_q1_min_x_b2b | PBP Q1 on-court seconds x fs_nba_base b2b (fatigue micro-context) | PBP nba_plays + box | 0.00401 | 0.9865 | 1.0000 |
| cand_second_unit_usage_20 | PBP both top-2 stars off H1 FGA/min (second-unit engine) | PBP nba_plays + box | 0.00407 | 0.9925 | 1.0000 |
| cand_q1_fga_per_min_20 | PBP Q1 FGA per on-court minute (fast-start usage) | PBP nba_plays + box | 0.00493 | 0.9965 | 1.0000 |
| cand_first6_fga_share_20 | PBP first-6-min FGA / team FGA (early script share) | PBP nba_plays + box | 0.00415 | 0.9915 | 1.0000 |
| cand_q1_fga_lift_20 | PBP Q1 FGA/min minus full-game FGA/min (early blitz tendency) | PBP nba_plays + box | 0.00416 | 0.9850 | 1.0000 |

## Multiplicity & Gates
- Tests by family: {'hist_score': {'n': 192, 'bh_le_005': 0, 'holm_le_005': 0}, 'hist_roi': {'n': 265, 'bh_le_005': 0, 'holm_le_005': 0}, 'hist_candidate': {'n': 160, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_score_mid': {'n': 96, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_score_close': {'n': 96, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_roi': {'n': 144, 'bh_le_005': 0, 'holm_le_005': 0}, 'f3_candidate': {'n': 80, 'bh_le_005': 0, 'holm_le_005': 0}, 'empirical': {'n': 8, 'bh_le_005': 0, 'holm_le_005': 0}, 'pooled_roi': {'n': 144, 'bh_le_005': 0, 'holm_le_005': 0}}
- BH q<=0.05: 0 (beneficial 0); Holm<=0.05: 0 (beneficial 0)
- ROI passing all ROI gates: []; EDGE candidates: []
- Hist ROT beats B1 close cells both metrics: []; F3 ROT beats Kalshi mid cells: []; F3 ROT beats B1 close cells: ['AST_OVER_INHERIT_HI']

## Interpretation
- **Why NO EDGE:** The prop line already embeds season minutes, starter status and team context; first-substitution timing and star-off inheritance are noisy game-to-game, coaches change rotations with fouls, matchups and blowouts, and the real-vig close plus exact taker fees plus bid-ask spread will exceed any small residual early-usage gain.
- Rotation microstructure (first-substitution timing, star-off inheritance, staggered star overlap, second-unit and ATO usage) is measured in strict prior-game state but does not clear the real-price ROI + clustered-CI + BH/Holm + market-beating gate; the minutes-only BASE control already captures most of the market-embedded signal.
- **Next branch 1:** live in-game trigger: at the first actual Q1 substitution/star exit, re-estimate the inheritor's remaining minutes and usage live, then trade live Kalshi props only with a fill-conditional maker simulation before any maker claim.
- **Next branch 2:** lineup-geometry / teammate-conditional usage with richer play-type context (PnR handler vs roll, spot-up vs cutter) and hierarchical shrinkage across multi-season coach rosters, pre-registered on a >=15-ET-date forward window.

## Artifacts
- Script: `research/freebuff_runs/fbq960_feat_nba_coach_first_substitution_rotation_microstructure.py`; metrics JSON: `fbq960_feat_nba_coach_first_substitution_rotation_microstructure.json`; report: `fbq960_feat_nba_coach_first_substitution_rotation_microstructure.md`; preds CSV kept=False; intermediate raw PBP feature cache in fbq960_work deleted after run.
