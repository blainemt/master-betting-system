# FBQ-732: FBQ-667 Artifact Hygiene Re-Run — FBQ-623 OOS Panel, RFQ Cut Frontier & Slippage Stress

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- **Hygiene fix:** the FBQ-623 row-level OOS panel was missing; it was regenerated deterministically in the `fbq732_work/` sandbox from the upstream FBQ-623 script and persisted at `research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula_preds.parquet` (rows=179142).
- **Reproduction of FBQ-623 within 1e-4 (deterministic, original 16-date window <= 2026-12-23):** True (RFQ_ALL_YY n=938 ROI=0.178675 vs ref 0.178675; RFQ_MODEL_EDGE_YY n=835 ROI=0.239910 vs ref 0.239910; frozen roi_post_fee=0.178675 vs ref 0.178675; blind=PROMOTE_OK).
- **Full current panel drift (upstream data growth, not a code change):** current panel n=983 over 17 ET dates (2026-12-03..2026-12-25); ROI ALL=0.162814 vs ref 0.178675; cause: new settled legs after FBQ-623: 45 rows after 2026-12-23 on dates ['2026-12-25']. Frontier below uses the full current regenerated panel.
- **F3 coverage gate:** True (panel 983 legs, 17 ET dates, 109 games, 2026-12-03..2026-12-25; independent quote_time_log+results.jsonl gate: 20 ET dates, 58867 valid ticker-sides, 29550 unique tickers).

## 1. Data integrity and guardrails
- Read-only inputs only. `data/odds_hist.db` opened `?mode=ro` for table listing only ({'tables': ['events', 'prop_lines', 'ledger', 'runs'], 'has_rfq_table': False}); no SQLite writes; `shadow_quotes.db` not opened (0-byte/offloaded placeholder; using `fbq404_work/shadow_sim.parquet`).
- No `translated_main_fair`/zero-vig synthetic rows in any ROI/EDGE claim. Ask authenticity on the 983 F3 legs: mean askA=0.4641, mean askB=0.4303, 100% of asks > own mid=1.000/1.000, A_pid==B_pid=1.000.
- Exact Kalshi ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; `spread <= 0.05`; Nov 28-29 excluded; ET `slate_date` joins; DNP/scalar-void excluded by upstream FBQ-623 pipeline. Zero nth-root RFQ smearing; zero naive `pA*pB` model baseline.

## 2. Exact row-level RFQ cut frontier (F3, same_pts_tpm_oo, real Kalshi leg asks)
Cut % = premium over real leg ask product (`combo = clip(askA*askB*(1+cut), .01, .98)` + exact ceil fee). B=2000 clustered bootstrap by game (`gid`) and ET `date`.

| Arm | Cut % | n | ROI | Game CI | Date CI | p_le0 | BH q | Holm q |
|---|---:|---:|---:|---|---|---:|---:|---:|
| RFQ_ALL_YY | 0 | 983 | 0.2580 | [0.1357, 0.3709] | [0.1260, 0.3950] | 0.0005 | 0.0035 | 0.0740 |
| RFQ_MODEL_EDGE_YY | 0 | 974 | 0.2624 | [0.1458, 0.3878] | [0.1221, 0.4041] | 0.0005 | 0.0035 | 0.0740 |
| RFQ_ALL_YY | 1 | 983 | 0.2459 | [0.1248, 0.3696] | [0.1121, 0.3830] | 0.0005 | 0.0035 | 0.0740 |
| RFQ_MODEL_EDGE_YY | 1 | 970 | 0.2507 | [0.1290, 0.3758] | [0.1082, 0.3847] | 0.0005 | 0.0035 | 0.0740 |
| RFQ_ALL_YY | 2 | 983 | 0.2340 | [0.1102, 0.3568] | [0.1014, 0.3680] | 0.0010 | 0.0051 | 0.1269 |
| RFQ_MODEL_EDGE_YY | 2 | 964 | 0.2326 | [0.1032, 0.3580] | [0.0872, 0.3737] | 0.0005 | 0.0035 | 0.0740 |
| RFQ_ALL_YY | 3 | 983 | 0.2226 | [0.1049, 0.3397] | [0.0868, 0.3428] | 0.0005 | 0.0035 | 0.0740 |
| RFQ_MODEL_EDGE_YY | 3 | 955 | 0.2258 | [0.1017, 0.3443] | [0.0765, 0.3694] | 0.0020 | 0.0080 | 0.2299 |
| RFQ_ALL_YY | 4 | 983 | 0.2116 | [0.1022, 0.3336] | [0.0821, 0.3425] | 0.0015 | 0.0067 | 0.1784 |
| RFQ_MODEL_EDGE_YY | 4 | 945 | 0.2188 | [0.0903, 0.3379] | [0.0766, 0.3643] | 0.0005 | 0.0035 | 0.0740 |
| RFQ_ALL_YY | 5 | 983 | 0.2006 | [0.0866, 0.3231] | [0.0743, 0.3303] | 0.0010 | 0.0051 | 0.1269 |
| RFQ_MODEL_EDGE_YY | 5 | 929 | 0.2136 | [0.0854, 0.3396] | [0.0618, 0.3527] | 0.0010 | 0.0051 | 0.1269 |
| RFQ_ALL_YY | 7.5 | 983 | 0.1739 | [0.0601, 0.2860] | [0.0473, 0.2972] | 0.0055 | 0.0131 | 0.4783 |
| RFQ_MODEL_EDGE_YY | 7.5 | 892 | 0.2026 | [0.0711, 0.3321] | [0.0459, 0.3443] | 0.0060 | 0.0134 | 0.5157 |
| RFQ_ALL_YY | 8.54 | 983 | 0.1628 | [0.0541, 0.2793] | [0.0438, 0.2914] | 0.0045 | 0.0115 | 0.4228 |
| RFQ_MODEL_EDGE_YY | 8.54 | 873 | 0.2219 | [0.0909, 0.3498] | [0.0667, 0.3597] | 0.0035 | 0.0104 | 0.3603 |
| RFQ_ALL_YY | 10 | 983 | 0.1483 | [0.0354, 0.2545] | [0.0283, 0.2698] | 0.0100 | 0.0172 | 0.6697 |
| RFQ_MODEL_EDGE_YY | 10 | 848 | 0.2144 | [0.0768, 0.3564] | [0.0578, 0.3461] | 0.0075 | 0.0142 | 0.5547 |

### Exact break-even cut (point and clustered 95% CI, grid 1.00–4.00)
| Arm | Haircut | Point break-even | Game CI | Date CI |
|---|---|---:|---|---|
| RFQ_ALL_YY | -0.00pp | 1.271432 | [1.1399, 1.4044] | [1.1244, 1.4215] |
| RFQ_ALL_YY | -0.81pp | 1.231815 | [1.1105, 1.3602] | [1.0960, 1.3785] |
| RFQ_ALL_YY | -2.19pp | 1.164291 | [1.0441, 1.2905] | [1.0244, 1.3113] |
| RFQ_MODEL_EDGE_YY | -0.00pp | 1.877858 | [1.2083, 2.4650] | [1.1717, 2.3200] |
| RFQ_MODEL_EDGE_YY | -0.81pp | 1.844871 | [1.1564, 2.3500] | [1.0716, 2.0750] |
| RFQ_MODEL_EDGE_YY | -2.19pp | 1.282341 | [1.0263, 2.0000] | [1.0109, 1.9300] |

### Slippage and adverse-selection stress (ROI + game-cluster CI)
Stress: hit-rate reduction `-0.81pp/-2.19pp` (historical fill-conditional adverse-selection stress) and per-leg ask slippage `+1c/+2c` on both real Kalshi leg asks.

| Arm | Cut % | Stress | ROI | Game CI | Date CI |
|---|---:|---|---:|---|---|
| RFQ_ALL_YY | 0 | haircut_0.00pp | 0.2580 | [0.1351, 0.3809] | [0.1265, 0.3991] |
| RFQ_ALL_YY | 0 | haircut_0.81pp | 0.2204 | [0.1004, 0.3503] | [0.0865, 0.3469] |
| RFQ_ALL_YY | 0 | haircut_2.19pp | 0.1562 | [0.0364, 0.2713] | [0.0270, 0.2957] |
| RFQ_ALL_YY | 0 | leg_slip_1c_each | 0.2057 | [0.0956, 0.3233] | [0.0813, 0.3436] |
| RFQ_ALL_YY | 0 | leg_slip_2c_each | 0.1567 | [0.0419, 0.2724] | [0.0319, 0.2801] |
| RFQ_MODEL_EDGE_YY | 0 | haircut_0.00pp | 0.2624 | [0.1396, 0.3856] | [0.1200, 0.3970] |
| RFQ_MODEL_EDGE_YY | 0 | haircut_0.81pp | 0.2245 | [0.0967, 0.3528] | [0.0853, 0.3690] |
| RFQ_MODEL_EDGE_YY | 0 | haircut_2.19pp | 0.1600 | [0.0359, 0.2906] | [0.0221, 0.2999] |
| RFQ_MODEL_EDGE_YY | 0 | leg_slip_1c_each | 0.2177 | [0.0909, 0.3472] | [0.0705, 0.3555] |
| RFQ_MODEL_EDGE_YY | 0 | leg_slip_2c_each | 0.1907 | [0.0578, 0.3204] | [0.0357, 0.3371] |
| RFQ_ALL_YY | 1 | haircut_0.00pp | 0.2459 | [0.1290, 0.3664] | [0.1085, 0.3822] |
| RFQ_ALL_YY | 1 | haircut_0.81pp | 0.2086 | [0.0848, 0.3360] | [0.0822, 0.3403] |
| RFQ_ALL_YY | 1 | haircut_2.19pp | 0.1450 | [0.0272, 0.2685] | [0.0207, 0.2751] |
| RFQ_ALL_YY | 1 | leg_slip_1c_each | 0.1942 | [0.0855, 0.3107] | [0.0653, 0.3201] |
| RFQ_ALL_YY | 1 | leg_slip_2c_each | 0.1457 | [0.0382, 0.2595] | [0.0267, 0.2683] |
| RFQ_MODEL_EDGE_YY | 1 | haircut_0.00pp | 0.2507 | [0.1269, 0.3748] | [0.1056, 0.3973] |
| RFQ_MODEL_EDGE_YY | 1 | haircut_0.81pp | 0.2131 | [0.0943, 0.3409] | [0.0689, 0.3451] |
| RFQ_MODEL_EDGE_YY | 1 | haircut_2.19pp | 0.1489 | [0.0298, 0.2768] | [0.0039, 0.2940] |
| RFQ_MODEL_EDGE_YY | 1 | leg_slip_1c_each | 0.2156 | [0.0916, 0.3432] | [0.0743, 0.3474] |
| RFQ_MODEL_EDGE_YY | 1 | leg_slip_2c_each | 0.1792 | [0.0439, 0.3078] | [0.0155, 0.3224] |
| RFQ_ALL_YY | 2 | haircut_0.00pp | 0.2340 | [0.1131, 0.3515] | [0.1035, 0.3670] |
| RFQ_ALL_YY | 2 | haircut_0.81pp | 0.1971 | [0.0719, 0.3178] | [0.0663, 0.3248] |
| RFQ_ALL_YY | 2 | haircut_2.19pp | 0.1341 | [0.0110, 0.2540] | [0.0087, 0.2601] |
| RFQ_ALL_YY | 2 | leg_slip_1c_each | 0.1828 | [0.0727, 0.2990] | [0.0504, 0.3095] |
| RFQ_ALL_YY | 2 | leg_slip_2c_each | 0.1350 | [0.0224, 0.2433] | [0.0193, 0.2514] |
| RFQ_MODEL_EDGE_YY | 2 | haircut_0.00pp | 0.2326 | [0.1107, 0.3621] | [0.0815, 0.3721] |
| RFQ_MODEL_EDGE_YY | 2 | haircut_0.81pp | 0.1951 | [0.0708, 0.3146] | [0.0440, 0.3356] |
| RFQ_MODEL_EDGE_YY | 2 | haircut_2.19pp | 0.1313 | [0.0075, 0.2617] | [-0.0141, 0.2769] |
| RFQ_MODEL_EDGE_YY | 2 | leg_slip_1c_each | 0.2076 | [0.0840, 0.3354] | [0.0507, 0.3451] |
| RFQ_MODEL_EDGE_YY | 2 | leg_slip_2c_each | 0.1552 | [0.0270, 0.2880] | [-0.0170, 0.3047] |
| RFQ_ALL_YY | 3 | haircut_0.00pp | 0.2226 | [0.1023, 0.3383] | [0.0911, 0.3559] |
| RFQ_ALL_YY | 3 | haircut_0.81pp | 0.1860 | [0.0743, 0.3028] | [0.0549, 0.3200] |
| RFQ_ALL_YY | 3 | haircut_2.19pp | 0.1237 | [0.0103, 0.2454] | [-0.0033, 0.2535] |
| RFQ_ALL_YY | 3 | leg_slip_1c_each | 0.1719 | [0.0585, 0.2861] | [0.0462, 0.2980] |
| RFQ_ALL_YY | 3 | leg_slip_2c_each | 0.1247 | [0.0162, 0.2332] | [0.0073, 0.2448] |
| RFQ_MODEL_EDGE_YY | 3 | haircut_0.00pp | 0.2258 | [0.1009, 0.3496] | [0.0706, 0.3620] |
| RFQ_MODEL_EDGE_YY | 3 | haircut_0.81pp | 0.1885 | [0.0600, 0.3124] | [0.0373, 0.3252] |
| RFQ_MODEL_EDGE_YY | 3 | haircut_2.19pp | 0.1249 | [-0.0009, 0.2474] | [-0.0112, 0.2686] |
| RFQ_MODEL_EDGE_YY | 3 | leg_slip_1c_each | 0.2064 | [0.0801, 0.3356] | [0.0553, 0.3446] |
| RFQ_MODEL_EDGE_YY | 3 | leg_slip_2c_each | 0.1817 | [0.0501, 0.3141] | [0.0182, 0.3271] |
| RFQ_ALL_YY | 4 | haircut_0.00pp | 0.2116 | [0.0932, 0.3314] | [0.0786, 0.3401] |
| RFQ_ALL_YY | 4 | haircut_0.81pp | 0.1753 | [0.0608, 0.2989] | [0.0544, 0.3134] |
| RFQ_ALL_YY | 4 | haircut_2.19pp | 0.1136 | [-0.0025, 0.2339] | [-0.0091, 0.2473] |
| RFQ_ALL_YY | 4 | leg_slip_1c_each | 0.1612 | [0.0544, 0.2722] | [0.0315, 0.2866] |
| RFQ_ALL_YY | 4 | leg_slip_2c_each | 0.1144 | [0.0076, 0.2235] | [-0.0030, 0.2390] |
| RFQ_MODEL_EDGE_YY | 4 | haircut_0.00pp | 0.2188 | [0.0916, 0.3418] | [0.0665, 0.3643] |
| RFQ_MODEL_EDGE_YY | 4 | haircut_0.81pp | 0.1815 | [0.0520, 0.3054] | [0.0378, 0.3162] |
| RFQ_MODEL_EDGE_YY | 4 | haircut_2.19pp | 0.1179 | [-0.0108, 0.2394] | [-0.0230, 0.2581] |
| RFQ_MODEL_EDGE_YY | 4 | leg_slip_1c_each | 0.1987 | [0.0692, 0.3269] | [0.0440, 0.3366] |
| RFQ_MODEL_EDGE_YY | 4 | leg_slip_2c_each | 0.1974 | [0.0574, 0.3369] | [0.0356, 0.3355] |
| RFQ_ALL_YY | 5 | haircut_0.00pp | 0.2006 | [0.0900, 0.3175] | [0.0702, 0.3281] |
| RFQ_ALL_YY | 5 | haircut_0.81pp | 0.1647 | [0.0541, 0.2795] | [0.0395, 0.3002] |
| RFQ_ALL_YY | 5 | haircut_2.19pp | 0.1034 | [-0.0180, 0.2193] | [-0.0149, 0.2297] |
| RFQ_ALL_YY | 5 | leg_slip_1c_each | 0.1507 | [0.0415, 0.2616] | [0.0286, 0.2750] |
| RFQ_ALL_YY | 5 | leg_slip_2c_each | 0.1042 | [-0.0036, 0.2106] | [-0.0128, 0.2228] |
| RFQ_MODEL_EDGE_YY | 5 | haircut_0.00pp | 0.2136 | [0.0914, 0.3435] | [0.0641, 0.3541] |
| RFQ_MODEL_EDGE_YY | 5 | haircut_0.81pp | 0.1757 | [0.0517, 0.3056] | [0.0267, 0.3185] |
| RFQ_MODEL_EDGE_YY | 5 | haircut_2.19pp | 0.1111 | [-0.0135, 0.2391] | [-0.0337, 0.2533] |
| RFQ_MODEL_EDGE_YY | 5 | leg_slip_1c_each | 0.1810 | [0.0435, 0.3172] | [0.0197, 0.3234] |
| RFQ_MODEL_EDGE_YY | 5 | leg_slip_2c_each | 0.1926 | [0.0496, 0.3358] | [0.0253, 0.3311] |
| RFQ_ALL_YY | 7.5 | haircut_0.00pp | 0.1739 | [0.0602, 0.2823] | [0.0478, 0.3014] |
| RFQ_ALL_YY | 7.5 | haircut_0.81pp | 0.1388 | [0.0207, 0.2579] | [0.0114, 0.2669] |
| RFQ_ALL_YY | 7.5 | haircut_2.19pp | 0.0789 | [-0.0359, 0.2021] | [-0.0417, 0.2114] |
| RFQ_ALL_YY | 7.5 | leg_slip_1c_each | 0.1252 | [0.0195, 0.2377] | [0.0044, 0.2498] |
| RFQ_ALL_YY | 7.5 | leg_slip_2c_each | 0.0796 | [-0.0220, 0.1767] | [-0.0327, 0.2026] |
| RFQ_MODEL_EDGE_YY | 7.5 | haircut_0.00pp | 0.2026 | [0.0721, 0.3381] | [0.0347, 0.3406] |
| RFQ_MODEL_EDGE_YY | 7.5 | haircut_0.81pp | 0.1638 | [0.0330, 0.2971] | [0.0023, 0.3067] |
| RFQ_MODEL_EDGE_YY | 7.5 | haircut_2.19pp | 0.0977 | [-0.0268, 0.2337] | [-0.0568, 0.2399] |
| RFQ_MODEL_EDGE_YY | 7.5 | leg_slip_1c_each | 0.1906 | [0.0541, 0.3270] | [0.0229, 0.3338] |
| RFQ_MODEL_EDGE_YY | 7.5 | leg_slip_2c_each | 0.2421 | [0.0841, 0.4034] | [0.0453, 0.4056] |
| RFQ_ALL_YY | 8.54 | haircut_0.00pp | 0.1628 | [0.0524, 0.2819] | [0.0391, 0.2919] |
| RFQ_ALL_YY | 8.54 | haircut_0.81pp | 0.1280 | [0.0155, 0.2350] | [0.0052, 0.2555] |
| RFQ_ALL_YY | 8.54 | haircut_2.19pp | 0.0687 | [-0.0473, 0.1815] | [-0.0471, 0.1947] |
| RFQ_ALL_YY | 8.54 | leg_slip_1c_each | 0.1150 | [0.0088, 0.2236] | [0.0012, 0.2406] |
| RFQ_ALL_YY | 8.54 | leg_slip_2c_each | 0.0697 | [-0.0353, 0.1733] | [-0.0430, 0.1890] |
| RFQ_MODEL_EDGE_YY | 8.54 | haircut_0.00pp | 0.2219 | [0.0992, 0.3530] | [0.0730, 0.3543] |
| RFQ_MODEL_EDGE_YY | 8.54 | haircut_0.81pp | 0.1824 | [0.0494, 0.3231] | [0.0216, 0.3121] |
| RFQ_MODEL_EDGE_YY | 8.54 | haircut_2.19pp | 0.1152 | [-0.0168, 0.2473] | [-0.0447, 0.2518] |
| RFQ_MODEL_EDGE_YY | 8.54 | leg_slip_1c_each | 0.1958 | [0.0500, 0.3457] | [0.0254, 0.3467] |
| RFQ_MODEL_EDGE_YY | 8.54 | leg_slip_2c_each | 0.2163 | [0.0524, 0.3910] | [0.0188, 0.3664] |
| RFQ_ALL_YY | 10 | haircut_0.00pp | 0.1483 | [0.0386, 0.2635] | [0.0251, 0.2746] |
| RFQ_ALL_YY | 10 | haircut_0.81pp | 0.1139 | [-0.0011, 0.2220] | [-0.0077, 0.2412] |
| RFQ_ALL_YY | 10 | haircut_2.19pp | 0.0553 | [-0.0517, 0.1714] | [-0.0728, 0.1789] |
| RFQ_ALL_YY | 10 | leg_slip_1c_each | 0.1010 | [-0.0031, 0.2039] | [-0.0113, 0.2206] |
| RFQ_ALL_YY | 10 | leg_slip_2c_each | 0.0560 | [-0.0476, 0.1580] | [-0.0581, 0.1652] |
| RFQ_MODEL_EDGE_YY | 10 | haircut_0.00pp | 0.2144 | [0.0807, 0.3494] | [0.0597, 0.3508] |
| RFQ_MODEL_EDGE_YY | 10 | haircut_0.81pp | 0.1741 | [0.0396, 0.3166] | [0.0159, 0.3015] |
| RFQ_MODEL_EDGE_YY | 10 | haircut_2.19pp | 0.1055 | [-0.0291, 0.2461] | [-0.0534, 0.2360] |
| RFQ_MODEL_EDGE_YY | 10 | leg_slip_1c_each | 0.2383 | [0.0962, 0.3865] | [0.0689, 0.3828] |
| RFQ_MODEL_EDGE_YY | 10 | leg_slip_2c_each | 0.2559 | [0.0674, 0.4548] | [0.0606, 0.4192] |

## 3. Dual-baseline probability benchmark (B1_market_close F1/F2; Kalshi mid/ask F3)
Delta = model loss minus baseline loss (negative = model better). B=2000 game/ET-date clustered.

| Fold | Arm | Baseline | Metric | n | Delta | Game CI | Date CI | p_improve |
|---|---|---|---|---:|---:|---|---|---:|
| F1 | YY | B1_market_close | brier | 4021 | -0.01116 | [-0.01488, -0.00743] | [-0.01490, -0.00757] | 0.0005 |
| F1 | YY | B1_market_close | logloss | 4021 | -0.02812 | [-0.03701, -0.01895] | [-0.03677, -0.01932] | 0.0005 |
| F1 | NN | B1_market_close | brier | 4021 | -0.02048 | [-0.02431, -0.01638] | [-0.02437, -0.01664] | 0.0005 |
| F1 | NN | B1_market_close | logloss | 4021 | -0.04882 | [-0.05824, -0.03927] | [-0.05788, -0.03957] | 0.0005 |
| F2 | YY | B1_market_close | brier | 3879 | -0.01139 | [-0.01488, -0.00783] | [-0.01526, -0.00762] | 0.0005 |
| F2 | YY | B1_market_close | logloss | 3879 | -0.02843 | [-0.03702, -0.02008] | [-0.03795, -0.02012] | 0.0005 |
| F2 | NN | B1_market_close | brier | 3879 | -0.02074 | [-0.02529, -0.01649] | [-0.02497, -0.01635] | 0.0005 |
| F2 | NN | B1_market_close | logloss | 3879 | -0.04898 | [-0.05890, -0.03940] | [-0.05874, -0.03931] | 0.0005 |
| F3 | YY | KALSHI_MID | brier | 983 | -0.00683 | [-0.01152, -0.00224] | [-0.01168, -0.00175] | 0.0075 |
| F3 | YY | KALSHI_MID | logloss | 983 | -0.02253 | [-0.03989, -0.00548] | [-0.03698, -0.00516] | 0.0060 |
| F3 | NN | KALSHI_MID | brier | 983 | -0.00406 | [-0.00849, 0.00010] | [-0.00957, 0.00011] | 0.0300 |
| F3 | NN | KALSHI_MID | logloss | 983 | -0.01581 | [-0.02964, -0.00314] | [-0.03158, -0.00129] | 0.0165 |
| F3 | YY | KALSHI_MID_dump | brier | 983 | -0.00683 | [-0.01157, -0.00188] | [-0.01154, -0.00183] | 0.0040 |
| F3 | YY | KALSHI_MID_dump | logloss | 983 | -0.02253 | [-0.04013, -0.00599] | [-0.03622, -0.00658] | 0.0035 |
| F3 | YY | REAL_ASK_PRODUCT | brier | 983 | -0.00567 | [-0.01026, -0.00125] | [-0.01012, -0.00087] | 0.0120 |
| F3 | YY | REAL_ASK_PRODUCT | logloss | 983 | -0.01856 | [-0.03429, -0.00246] | [-0.03225, -0.00315] | 0.0105 |

## 4. Creative candidate variables (chronological expanding walk-forward OOS, F3, cut 1.0854)
- Coverage: {'cv_3pt_dep_share40': 1.0, 'cv_3pa_rate_trend': 1.0, 'cv_opp_3pa_allowed10': 1.0}
- Baseline on test window ['2026-12-10', '2026-12-25']: n=800, ROI=0.1688, game CI=[0.0432, 0.3014].

| Candidate | OOS n | Games | ROI | Game CI | Date CI | Paired diff CI vs baseline | p_le0 | Side choices |
|---|---:|---:|---:|---|---|---|---:|---|
| cv_3pt_dep_share40 | 409 | 89 | 0.0801 | [-0.0886, 0.2540] | [-0.0774, 0.2453] | [-0.2115, 0.0242] | 0.1839 | {'hi': 1, 'lo': 10} |
| cv_3pa_rate_trend | 374 | 89 | 0.0963 | [-0.0839, 0.2814] | [-0.0765, 0.2496] | [-0.2034, 0.0602] | 0.1519 | {'hi': 10, 'lo': 1} |
| cv_opp_3pa_allowed10 | 394 | 64 | 0.1572 | [-0.0645, 0.3669] | [-0.0379, 0.3553] | [-0.1560, 0.1356] | 0.0800 | {'hi': 6, 'lo': 5} |

Descriptive OOS bucket split (causal expanding median threshold):

| Candidate | Bucket | n | ROI | Game CI | Date CI |
|---|---|---:|---:|---|---|
| cv_3pt_dep_share40 | low | 408 | 0.1007 | [-0.0704, 0.2855] | [-0.0420, 0.2474] |
| cv_3pt_dep_share40 | high | 392 | 0.2281 | [0.0650, 0.3876] | [0.0063, 0.4128] |
| cv_3pa_rate_trend | low | 432 | 0.1978 | [0.0319, 0.3772] | [0.0025, 0.4170] |
| cv_3pa_rate_trend | high | 368 | 0.1355 | [-0.0526, 0.3263] | [-0.0173, 0.2870] |
| cv_opp_3pa_allowed10 | low | 399 | 0.1067 | [-0.0617, 0.2791] | [-0.0839, 0.2817] |
| cv_opp_3pa_allowed10 | high | 401 | 0.2325 | [0.0352, 0.4421] | [0.0779, 0.4260] |

## 5. CoS-064 Guardrail 3: fill-conditional maker simulation (diagnostic only)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9989, ET dates=10 (2026-12-08..2026-12-21); 15-date gate passed=False; maker claim allowed=False.

| Limit | Filled/N | Fill rate | y_fill - y_all | Adverse CI | Maker ROI (fill) | Game CI | ROI @7% taker |
|---|---:|---:|---:|---|---:|---|---:|
| L_bid | 1260/9989 | 0.1261 | 2.133pp | [-0.0145, 0.0560] | -0.0097 | [-0.0607, 0.0413] | -0.0228 |
| L_1c | 2508/9989 | 0.2511 | 0.471pp | [-0.0179, 0.0268] | -0.0178 | [-0.0502, 0.0147] | -0.0289 |

## 6. True 2-leg/3-leg RFQ quotes and head-on counterargument
- True 2/3-leg RFQ quote sample (derived FBQ-683 audit, zero nth-root smearing): unique quotes all=6, Dec not-excluded=4, by leg count={'2': 1, '3': 3}, same-game=0, cross-game={'same_game': 0, 'cross_game': 4}. Primary `data/real_kalshi_combos.jsonl` recount: {'file': '/workspace/master-betting/data/real_kalshi_combos.jsonl', 'exists': True, 'rows': 1911, 'n_legs_2_with_posted_mult': 1, 'n_legs_3_with_posted_mult': 0, 'note': 'raw rows; FBQ-683 validates legs/schema and dedupes to unique leg-sets'}.
- **Counterargument tested head-on:** the positive frontier ROI is computed from real Kalshi leg asks times a proxy RFQ multiplier (`askA*askB*cut`). No observed same-game `same_pts_tpm_oo` 2-leg or 3-leg RFQ quote/fill exists (`odds_hist.db` has no RFQ table; the true 2/3-leg quote sample is 6 cross-game quotes total, 0 same-game). Under the `-2.19pp` stress and per-leg ask slippage the canonical-cut CIs include zero, and after global BH/Holm correction across all tested arms and slices there are 108 BH and 0 Holm improving passes. The verdict is therefore fail-closed NO EDGE; FBQ-623's baseline is not rewritten.

## 7. Multiplicity, gates and verdict
- Formal tests=148; BH q<=0.05 improving=108; Holm q<=0.05 improving=0 (all signs: BH=124, Holm=0). one-sided bootstrap min p=1/(B+1)=0.00049975; Holm first threshold 0.05/148=0.000337838; strict Holm pass is structurally impossible with B=2000 at this family size.
- Reproduction within 1e-4=True; coverage gate=True; forward CI-positive cut band (point basis)=[0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 7.5, 8.54, 10.0]; any frontier CI crossing zero=True; true same-game 2/3-leg RFQ quote exists=False.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Fail-closed NO EDGE: no real same-game 2/3-leg RFQ quote/fill exists for same_pts_tpm_oo (combo price is a proxy askA*askB*cut); stress CIs cross 0 and Holm correction yields zero improving passes across all tested arms/slices. Reproduction of FBQ-623 within 1e-4 is reported separately.

## 8. Artifacts, reproducibility and limitations
- Script: `research/freebuff_runs/fbq732_fbq667_hygiene_rerun_fbq623_rfq_cut_frontier_and_oos_panel_retention.py`; JSON: `research/freebuff_runs/fbq732_fbq667_hygiene_rerun_fbq623_rfq_cut_frontier_and_oos_panel_retention.json`; report: `research/freebuff_runs/fbq732_fbq667_hygiene_rerun_fbq623_rfq_cut_frontier_and_oos_panel_retention.md`; per-row OOS panel: `research/freebuff_runs/fbq732_fbq667_hygiene_rerun_fbq623_rfq_cut_frontier_and_oos_panel_retention_preds.csv` (983 rows); regenerated upstream panel: `research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula_preds.parquet`.
- Sandbox regeneration log: `research/freebuff_runs/fbq732_work/run623_fbq732.log`. Intermediate row-level dump (`f3_eval_dump.parquet`) and sandbox temp panel were deleted after the run per disk-hygiene rules; no shared input parquet or tracked study report was modified.
- Limitations: 17 ET dates (original FBQ-623 window 16), one family, one season; RFQ combo price is a proxy built on authenticated real leg asks; true same-game 2/3-leg RFQ quotes are absent; maker shadow cache is 10 ET dates (<15 gate) and single-leg; fill stress haircuts are historical shadow-maker values, not measured on same-player RFQ fills.
- No tracked file touched; no DB writes; no live model/recorder/API/bets; no git commit or push.
