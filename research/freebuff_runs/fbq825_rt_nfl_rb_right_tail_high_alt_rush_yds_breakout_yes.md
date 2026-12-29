# FBQ-825: Right-tail ceiling YES T1 -- NFL RB right-tail skew and high-alt rushing breakouts (80+/100+)

Research only. Zero live wiring, no bets/RFQs/API calls, no SQLite writes.
Generated: 2026-12-27T02:12:57.067135+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Strongest counterargument first: FBQ-519 (same rushing YES panel with causal O-line stuff/light-box/script features) was NO EDGE against real-vig closes; books already price star-RB ceilings and longshot YES rungs carry heavy vig, while the historical high-alt sample is small (291 alt-high rows at 79.5+, 46 at 99.5+). Right-tail skew may already be embedded in the ladder slope.
- Kalshi-mid OOS gate: INCONCLUSIVE / forward-shadow pending (<15 ET dates); F3 Dec-2026 real-ask check is descriptive only, never a deployable edge from book prices alone.

## 1. Coverage and guardrails
- `quote_time_log`: 3110272 rows / 69463 legs / 25 ET dates; KXNFLRSHYDS rows=0; NFL prop series=[].
- `results.jsonl`: 31540 rows, KXNFL=0.
- RB book panel 2023-2025: base valid=6757, tight spread<=0.05 & Nov28-29 excl=6588 rows / 1957 player-games / 556 games / 143 ET dates; by season rows={'2023': 1899, '2024': 2133, '2025': 2556}; pg={'2023': 569, '2024': 666, '2025': 722}.
- Rung families (rows): {'FAM_MAIN': 1956, 'FAM_MOD_ALT': 319, 'FAM_HIGH_ALT': 538, 'FAM_HIGH_ALT_ALT': 291, 'FAM_EXT_ALT': 56, 'FAM_LONGSHOT': 2}; player-games={'FAM_MAIN': 1956, 'FAM_MOD_ALT': 313, 'FAM_HIGH_ALT': 225, 'FAM_EXT_ALT': 36}; mean overround=0.0660, mean spread=0.0323; translated_main_fair used=0.
- High-alt (>=79.5) realized YES=0.4219 vs market=0.4476; extreme (>=99.5) realized=0.4286 vs market=0.3824.
- CoS-064 Guardrail 1: only real-vig book consensus closes/ladders (F1/F2) and real Kalshi YES asks (F3) used for ROI; exact ceil taker fee ceil(7*p*(1-p))/100; spread<=0.05; DNP excluded; zero synthetic zero-vig translated_main_fair rows.
- CoS-064 Guardrail 2: ET dates from start_utc -> America/New_York for Dec-2026 Kalshi; Nov 28-29 excluded from fitting and scoring; full quote_time_log + results.jsonl coverage audited above.
- CoS-064 Guardrail 3: no maker-ROI claim (maker diagnostic below); no shadow fill-conditional NFL panel.
- Paid-feed snapshots unused; all features from strictly prior local PBP/weekly/clean-parquet rows; 2026 has no PBP participation file (box-dependent priors unavailable).

## 2. Tail shape and right-tail accounting
- Empirical rushing-yard skew=1.102 (mean=47.1, sd=36.8) vs market-ladder-implied skew=1.518 (implied mean=54.2, sd=43.2) over 1957 player-games (1826 local ladder fits, logit-linear-in-log-yards local ladder fit).
- Extrapolated tail exceedance >80: empirical=0.1696 vs market=0.2091, ratio=0.811; >100: empirical=0.0925 vs market=0.1415, ratio=0.653. Market ladder implies a fatter right tail than realized overall; exact non-extrapolated rung accounting is in the table below.

| fold | model | family | n | pg | games | dates | hit | mean ask | hit-ask | fee | ROI all | n sel | ROI sel [gid CI] | dBrier [gid CI] | qBH | dLogLoss [gid CI] | qBH | tail slope |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---|---:|
| F1 | M_MIX | ALL | 2133 | 666 | 189 | 49 | 0.4777 | 0.5178 | -0.0401 | 0.0200 | -11.18% | 280 | -25.24% [-42.99%,-7.48%] | +0.00642 [+0.00169,+0.01091] | 1.000 | +0.01329 [+0.00435,+0.02320] | 1.000 | -1.592 |
| F1 | M_MIX | FAM_MAIN | 666 | 666 | 189 | 49 | 0.4805 | 0.5351 | -0.0547 | 0.0200 | -13.45% | 54 | -32.42% [-57.39%,-5.17%] | +0.00364 [-0.00113,+0.00814] | 1.000 | +0.00736 [-0.00113,+0.01700] | 1.000 | -2.575 |
| F1 | M_MIX | FAM_MOD_ALT | 168 | 166 | 111 | 34 | 0.3214 | 0.3544 | -0.0330 | 0.0200 | -14.15% | 129 | -22.62% [-43.39%,+0.94%] | +0.02160 [+0.00503,+0.03742] | 1.000 | +0.04783 [+0.00946,+0.08266] | 1.000 | 0.562 |
| F1 | M_MIX | FAM_HIGH_ALT | 226 | 97 | 90 | 35 | 0.5885 | 0.4732 | +0.1153 | 0.0200 | +19.32% | 55 | +4.25% [-32.34%,+43.57%] | +0.02360 [+0.00595,+0.03907] | 1.000 | +0.04741 [+0.01243,+0.08043] | 1.000 | 20.935 |
| F1 | M_MIX | FAM_HIGH_ALT_ALT | 139 | 96 | 89 | 35 | 0.5108 | 0.4309 | +0.0799 | 0.0200 | +13.27% | 55 | +4.25% [-32.34%,+43.57%] | +0.01311 [-0.00438,+0.02908] | 1.000 | +0.02618 [-0.01119,+0.05824] | 1.000 | 25.029 |
| F1 | M_MIX | FAM_EXT_ALT | 39 | 22 | 22 | 16 | 0.6154 | 0.4417 | +0.1737 | 0.0200 | +33.28% | 13 | +43.05% [-31.53%,+122.74%] | +0.01231 [-0.03212,+0.04704] | 1.000 | +0.02346 [-0.06340,+0.10409] | 1.000 | nan |
| F1 | M_ANCHOR | ALL | 2133 | 666 | 189 | 49 | 0.4777 | 0.5178 | -0.0401 | 0.0200 | -11.18% | 213 | -17.57% [-35.14%,+1.84%] | +0.00546 [+0.00136,+0.00967] | 1.000 | +0.01121 [+0.00307,+0.01959] | 1.000 | -0.491 |
| F1 | M_ANCHOR | FAM_MAIN | 666 | 666 | 189 | 49 | 0.4805 | 0.5351 | -0.0547 | 0.0200 | -13.45% | 63 | -33.65% [-55.14%,-10.11%] | +0.00505 [+0.00122,+0.00887] | 1.000 | +0.01025 [+0.00249,+0.01787] | 1.000 | -3.641 |
| F1 | M_ANCHOR | FAM_MOD_ALT | 168 | 166 | 111 | 34 | 0.3214 | 0.3544 | -0.0330 | 0.0200 | -14.15% | 16 | -9.30% [-65.33%,+56.93%] | +0.00480 [-0.00283,+0.01308] | 1.000 | +0.01078 [-0.00743,+0.02720] | 1.000 | -5.508 |
| F1 | M_ANCHOR | FAM_HIGH_ALT | 226 | 97 | 90 | 35 | 0.5885 | 0.4732 | +0.1153 | 0.0200 | +19.32% | 38 | +21.44% [-22.99%,+65.09%] | +0.00410 [-0.00738,+0.01568] | 1.000 | +0.00917 [-0.01539,+0.03293] | 1.000 | 0.715 |
| F1 | M_ANCHOR | FAM_HIGH_ALT_ALT | 139 | 96 | 89 | 35 | 0.5108 | 0.4309 | +0.0799 | 0.0200 | +13.27% | 9 | +10.96% [-57.20%,+95.08%] | +0.01025 [-0.00016,+0.02059] | 1.000 | +0.02216 [-0.00015,+0.04518] | 1.000 | -2.027 |
| F1 | M_ANCHOR | FAM_EXT_ALT | 39 | 22 | 22 | 16 | 0.6154 | 0.4417 | +0.1737 | 0.0200 | +33.28% | 8 | +15.78% [-100.00%,+142.63%] | -0.00091 [-0.02789,+0.02644] | 1.000 | +0.00127 [-0.05354,+0.06072] | 1.000 | nan |
| F1 | M_GBDT | ALL | 2133 | 666 | 189 | 49 | 0.4777 | 0.5178 | -0.0401 | 0.0200 | -11.18% | 564 | -14.94% [-27.66%,-2.35%] | +0.01768 [+0.00648,+0.02891] | 1.000 | +0.03885 [+0.01508,+0.06634] | 1.000 | 0.972 |
| F1 | M_GBDT | FAM_MAIN | 666 | 666 | 189 | 49 | 0.4805 | 0.5351 | -0.0547 | 0.0200 | -13.45% | 152 | -25.11% [-38.98%,-12.03%] | +0.01856 [+0.00777,+0.02895] | 1.000 | +0.04072 [+0.01908,+0.06585] | 1.000 | 1.112 |
| F1 | M_GBDT | FAM_MOD_ALT | 168 | 166 | 111 | 34 | 0.3214 | 0.3544 | -0.0330 | 0.0200 | -14.15% | 73 | -9.59% [-40.26%,+24.22%] | +0.01379 [-0.00590,+0.03378] | 1.000 | +0.02934 [-0.01659,+0.08004] | 1.000 | 0.287 |
| F1 | M_GBDT | FAM_HIGH_ALT | 226 | 97 | 90 | 35 | 0.5885 | 0.4732 | +0.1153 | 0.0200 | +19.32% | 54 | +42.44% [+0.74%,+74.53%] | +0.04079 [+0.00024,+0.08257] | 1.000 | +0.09123 [+0.00473,+0.17418] | 1.000 | -1.333 |
| F1 | M_GBDT | FAM_HIGH_ALT_ALT | 139 | 96 | 89 | 35 | 0.5108 | 0.4309 | +0.0799 | 0.0200 | +13.27% | 36 | +45.57% [+3.02%,+82.33%] | +0.02583 [-0.01059,+0.06674] | 1.000 | +0.05956 [-0.02326,+0.14238] | 1.000 | 1.484 |
| F1 | M_GBDT | FAM_EXT_ALT | 39 | 22 | 22 | 16 | 0.6154 | 0.4417 | +0.1737 | 0.0200 | +33.28% | 15 | +48.36% [-45.15%,+115.42%] | +0.02025 [-0.06015,+0.10552] | 1.000 | +0.05152 [-0.12714,+0.24355] | 1.000 | nan |
| F2 | M_MIX | ALL | 2556 | 722 | 194 | 48 | 0.4769 | 0.5351 | -0.0582 | 0.0200 | -14.08% | 212 | -11.36% [-29.36%,+6.18%] | +0.00005 [-0.00361,+0.00401] | 1.000 | +0.00024 [-0.00796,+0.00814] | 1.000 | 0.277 |
| F2 | M_MIX | FAM_MAIN | 722 | 722 | 194 | 48 | 0.4737 | 0.5332 | -0.0595 | 0.0200 | -14.37% | 92 | -19.47% [-37.33%,-2.07%] | +0.00248 [-0.00156,+0.00666] | 1.000 | +0.00513 [-0.00341,+0.01408] | 1.000 | -0.650 |
| F2 | M_MIX | FAM_MOD_ALT | 21 | 20 | 18 | 12 | 0.4762 | 0.4960 | -0.0198 | 0.0200 | -7.72% | 2 | +3.89% [-100.00%,+96.93%] | -0.00031 [-0.02259,+0.01938] | 1.000 | +0.00017 [-0.04461,+0.04240] | 1.000 | nan |
| F2 | M_MIX | FAM_HIGH_ALT | 220 | 56 | 56 | 23 | 0.2909 | 0.5361 | -0.2452 | 0.0200 | -47.69% | 0 | n/a | -0.02443 [-0.03712,-0.01068] | 0.022 | -0.04919 [-0.07551,-0.02225] | 0.022 | -14.787 |
| F2 | M_MIX | FAM_HIGH_ALT_ALT | 76 | 47 | 47 | 20 | 0.3158 | 0.5306 | -0.2148 | 0.0200 | -42.64% | 0 | n/a | -0.02080 [-0.03576,-0.00541] | 0.101 | -0.04195 [-0.07370,-0.00944] | 0.101 | -2.122 |
| F2 | M_MIX | FAM_EXT_ALT | 6 | 3 | 3 | 3 | 0.0000 | 0.5360 | -0.5360 | 0.0200 | -100.00% | 0 | n/a | -0.05479 [-0.05829,-0.04870] | 0.022 | -0.10997 [-0.11702,-0.09774] | 0.022 | nan |
| F2 | M_ANCHOR | ALL | 2556 | 722 | 194 | 48 | 0.4769 | 0.5351 | -0.0582 | 0.0200 | -14.08% | 718 | -18.47% [-30.44%,-6.09%] | +0.00565 [+0.00011,+0.01155] | 1.000 | +0.01192 [-0.00012,+0.02320] | 1.000 | 0.265 |
| F2 | M_ANCHOR | FAM_MAIN | 722 | 722 | 194 | 48 | 0.4737 | 0.5332 | -0.0595 | 0.0200 | -14.37% | 181 | -18.07% [-30.91%,-5.44%] | +0.00557 [+0.00022,+0.01101] | 1.000 | +0.01183 [+0.00071,+0.02308] | 1.000 | -0.314 |
| F2 | M_ANCHOR | FAM_MOD_ALT | 21 | 20 | 18 | 12 | 0.4762 | 0.4960 | -0.0198 | 0.0200 | -7.72% | 5 | -62.38% [-100.00%,+10.74%] | +0.00650 [-0.01979,+0.03145] | 1.000 | +0.01477 [-0.04031,+0.06462] | 1.000 | nan |
| F2 | M_ANCHOR | FAM_HIGH_ALT | 220 | 56 | 56 | 23 | 0.2909 | 0.5361 | -0.2452 | 0.0200 | -47.69% | 182 | -42.67% [-65.67%,-18.51%] | +0.04317 [+0.01629,+0.06910] | 1.000 | +0.08856 [+0.03129,+0.14086] | 1.000 | -8.380 |
| F2 | M_ANCHOR | FAM_HIGH_ALT_ALT | 76 | 47 | 47 | 20 | 0.3158 | 0.5306 | -0.2148 | 0.0200 | -42.64% | 56 | -41.54% [-68.67%,-11.36%] | +0.03029 [+0.00284,+0.05726] | 1.000 | +0.06167 [+0.00415,+0.11740] | 1.000 | -28.726 |
| F2 | M_ANCHOR | FAM_EXT_ALT | 6 | 3 | 3 | 3 | 0.0000 | 0.5360 | -0.5360 | 0.0200 | -100.00% | 6 | -100.00% [-100.00%,-100.00%] | +0.14340 [+0.11194,+0.16126] | 1.000 | +0.29454 [+0.22720,+0.33312] | 1.000 | nan |
| F2 | M_GBDT | ALL | 2556 | 722 | 194 | 48 | 0.4769 | 0.5351 | -0.0582 | 0.0200 | -14.08% | 707 | +0.65% [-11.70%,+12.77%] | +0.00528 [-0.00340,+0.01468] | 1.000 | +0.01332 [-0.00835,+0.03516] | 1.000 | -0.258 |
| F2 | M_GBDT | FAM_MAIN | 722 | 722 | 194 | 48 | 0.4737 | 0.5332 | -0.0595 | 0.0200 | -14.37% | 181 | -1.17% [-12.99%,+11.22%] | +0.00647 [-0.00217,+0.01538] | 1.000 | +0.01541 [-0.00434,+0.03464] | 1.000 | -0.410 |
| F2 | M_GBDT | FAM_MOD_ALT | 21 | 20 | 18 | 12 | 0.4762 | 0.4960 | -0.0198 | 0.0200 | -7.72% | 9 | +7.33% [-62.24%,+78.82%] | -0.03744 [-0.08680,+0.01198] | 0.996 | -0.07897 [-0.18505,+0.01988] | 0.990 | nan |
| F2 | M_GBDT | FAM_HIGH_ALT | 220 | 56 | 56 | 23 | 0.2909 | 0.5361 | -0.2452 | 0.0200 | -47.69% | 142 | -36.61% [-61.87%,-9.08%] | +0.06156 [+0.00852,+0.11790] | 1.000 | +0.14787 [+0.03115,+0.27214] | 1.000 | -6.204 |
| F2 | M_GBDT | FAM_HIGH_ALT_ALT | 76 | 47 | 47 | 20 | 0.3158 | 0.5306 | -0.2148 | 0.0200 | -42.64% | 51 | -32.23% [-66.55%,+2.55%] | +0.06577 [+0.00289,+0.13561] | 1.000 | +0.15920 [+0.01261,+0.31052] | 1.000 | -8.477 |
| F2 | M_GBDT | FAM_EXT_ALT | 6 | 3 | 3 | 3 | 0.0000 | 0.5360 | -0.5360 | 0.0200 | -100.00% | 4 | -100.00% [-100.00%,-100.00%] | +0.22857 [-0.08491,+0.47783] | 1.000 | +0.59699 [-0.17160,+1.23554] | 1.000 | nan |

### Explosive-rate terciles on high-alt (line >= 79.5) rungs and price-matched placebos

| fold | family | n | hit | mean ask | ROI all | dBrier [gid CI] | dLogLoss [gid CI] | tail calib ratio |
|---|---|---:|---:|---:|---:|---|---|---:|
| F1 | HIGH_ALT_x_T1_low | 25 | 0.4400 | 0.4317 | -2.59% | +0.00132 [-0.01271,+0.01765] | -0.00311 | 1.091 |
| F1 | HIGH_ALT_x_T2_mid | 52 | 0.4423 | 0.4486 | -5.60% | +0.00964 [-0.00911,+0.02914] | +0.02156 | 1.030 |
| F1 | HIGH_ALT_x_T3_high | 149 | 0.6644 | 0.4888 | +30.59% | +0.00263 [-0.01319,+0.01961] | +0.00691 | 1.438 |
| F2 | HIGH_ALT_x_T1_low | 15 | 0.3333 | 0.5310 | -39.51% | +0.02263 [-0.06613,+0.09281] | +0.04561 | 0.563 |
| F2 | HIGH_ALT_x_T2_mid | 78 | 0.4487 | 0.5372 | -19.46% | +0.00345 [-0.04145,+0.04750] | +0.00685 | 0.757 |
| F2 | HIGH_ALT_x_T3_high | 127 | 0.1890 | 0.5360 | -66.01% | +0.06998 [+0.03499,+0.10113] | +0.14381 | 0.315 |

| fold | family | placebo n | placebo dBrier | placebo dLogLoss | placebo ROI all |
|---|---|---:|---:|---:|---:|
| F1 | FAM_MAIN | 666 | +0.00698 | +0.01416 | -10.67% |
| F1 | FAM_MOD_ALT | 130 | +0.01901 | +0.04799 | -5.89% |
| F1 | FAM_HIGH_ALT | 226 | +0.00453 | +0.00899 | -20.96% |
| F1 | FAM_HIGH_ALT_ALT | 139 | +0.00101 | +0.00158 | -26.84% |
| F1 | FAM_EXT_ALT | 39 | +0.01454 | +0.02560 | -16.25% |
| F2 | FAM_MAIN | 722 | +0.00417 | +0.00858 | -13.29% |
| F2 | FAM_MOD_ALT | 21 | -0.00637 | -0.01315 | -35.85% |
| F2 | FAM_HIGH_ALT | 220 | -0.00634 | -0.01285 | -8.54% |
| F2 | FAM_HIGH_ALT_ALT | 76 | +0.00108 | +0.00304 | -7.28% |

## 3. Feature discovery (walk-forward univariate anchored candidates)

| candidate | fold | coef | dBrier [gid CI] | q_BH | q_Holm | dLogLoss [gid CI] |
|---|---|---:|---|---:|---:|---|
| tail_capacity | F1 | -0.0022 | +0.00038 [-0.00160,+0.00225] | 1.000 | 1.000 | +0.00075 [-0.00352,+0.00476] |
| light_chunk | F1 | +0.0000 | +0.00036 [-0.00160,+0.00225] | 1.000 | 1.000 | +0.00073 [-0.00354,+0.00474] |
| soft_rundef | F1 | +0.0735 | -0.00056 [-0.00258,+0.00134] | 1.000 | 1.000 | -0.00116 [-0.00528,+0.00249] |
| boom_bust | F1 | +0.0415 | -0.00020 [-0.00232,+0.00176] | 1.000 | 1.000 | -0.00039 [-0.00488,+0.00363] |
| script_carry | F1 | +0.0000 | +0.00036 [-0.00160,+0.00225] | 1.000 | 1.000 | +0.00073 [-0.00354,+0.00474] |
| vacuum_x_exp15 | F1 | +0.1723 | +0.00262 [-0.00092,+0.00620] | 1.000 | 1.000 | +0.00536 [-0.00196,+0.01236] |
| skew_exp15 | F1 | -0.0022 | +0.00038 [-0.00160,+0.00225] | 1.000 | 1.000 | +0.00075 [-0.00352,+0.00476] |
| wk_boom80_rate_prior | F1 | -0.0086 | +0.00068 [-0.00131,+0.00262] | 1.000 | 1.000 | +0.00136 [-0.00302,+0.00565] |
| tail_capacity | F2 | +0.0239 | -0.00057 [-0.00208,+0.00084] | 1.000 | 1.000 | -0.00114 [-0.00395,+0.00182] |
| light_chunk | F2 | +0.0000 | -0.00051 [-0.00193,+0.00088] | 1.000 | 1.000 | -0.00100 [-0.00372,+0.00171] |
| soft_rundef | F2 | +0.1033 | -0.00032 [-0.00214,+0.00164] | 1.000 | 1.000 | -0.00064 [-0.00459,+0.00303] |
| boom_bust | F2 | +0.0830 | +0.00099 [-0.00109,+0.00301] | 1.000 | 1.000 | +0.00199 [-0.00228,+0.00659] |
| script_carry | F2 | +0.0000 | -0.00051 [-0.00193,+0.00088] | 1.000 | 1.000 | -0.00100 [-0.00372,+0.00171] |
| vacuum_x_exp15 | F2 | +0.0635 | -0.00051 [-0.00229,+0.00126] | 1.000 | 1.000 | -0.00102 [-0.00456,+0.00262] |
| skew_exp15 | F2 | +0.0239 | -0.00057 [-0.00208,+0.00084] | 1.000 | 1.000 | -0.00114 [-0.00395,+0.00182] |
| wk_boom80_rate_prior | F2 | +0.1254 | +0.00149 [-0.00134,+0.00408] | 1.000 | 1.000 | +0.00301 [-0.00276,+0.00878] |

## 4. Dec-2026 Kalshi zero-refit secondary forward shadow

- Settled non-DNP rows=126, player-games=15, games=4, ET dates=2, list=['2026-12-24', '2026-12-25']; Kalshi-mid OOS gate=INCONCLUSIVE (<15 ET dates).
- ALL: n=126, hit=0.3413, ask=0.3863, ROI all=-15.22%, dBrier=+0.02245, dLogLoss=+0.05872.
- FAM_HIGH_ALT: n=42, hit=0.0476, ask=0.1945, ROI all=-77.25%, dBrier=+0.01326, dLogLoss=+0.03439.
- FAM_EXT_ALT: n=26, hit=0.0385, ask=0.1469, ROI all=-75.96%, dBrier=+0.01052, dLogLoss=+0.02962.

### BH-significant calibration cells (direction and folded consistency)
- F2 M_MIX FAM_HIGH_ALT dBrier: -0.02443 [-0.03712,-0.01068], q_BH=0.0216, q_Holm=0.0866 (better than B1).
- F2 M_MIX FAM_HIGH_ALT dLogLoss: -0.04919 [-0.07551,-0.02225], q_BH=0.0216, q_Holm=0.0866 (better than B1).
- F2 M_MIX FAM_EXT_ALT dBrier: -0.05479 [-0.05829,-0.04870], q_BH=0.0216, q_Holm=0.0866 (better than B1).
- F2 M_MIX FAM_EXT_ALT dLogLoss: -0.10997 [-0.11702,-0.09774], q_BH=0.0216, q_Holm=0.0866 (better than B1).

## 5. Multiplicity, maker diagnostic and verdict

- Formal tests=104; BH q<=0.05=4; Holm q<=0.05=0; game- and ET-date-clustered bootstrap B=1200.
- Key asymmetry: the skew-aware mixture (M_MIX) improves F2 high-alt/extreme-alt calibration significantly (BH q<=0.05) but degrades F1 high-alt calibration (+0.02360 dBrier) and the Dec-2026 Kalshi shadow (+0.01326 dBrier); the primary market-anchored candidate M_ANCHOR misses high-alt calibration in both F1 and F2. High-explosive tercile YES hit reversed from 0.6644 (F1, ask 0.4888) to 0.1890 (F2, ask 0.5360), so the breakout mechanism is not stable out of sample.
- No candidate achieves positive fee-adjusted taker ROI with a game- and date-clustered 95% CI lower bound > 0 across every cell, and the Kalshi-mid OOS gate cannot be evaluated locally (0 quote_time_log KXNFLRSHYDS rows, 0 results.jsonl KXNFL rows, 2 settled ET dates in Dec-2026 Kalshi clean-parquet snapshot).
- Maker diagnostic: {'ok': True, 'shadow_rows': 9989, 'nfl_rows': 0, 'maker_roi_claim': False}; no maker-ROI claim.
- Deterministic split checks: {'F1': {'train_rows': 1899, 'test_rows': 2133, 'gid_overlap': 0, 'train_max': '2024-01-07 00:00:00', 'test_min': '2024-09-05 00:00:00'}, 'F2': {'train_rows': 4032, 'test_rows': 2556, 'gid_overlap': 0, 'train_max': '2025-01-05 00:00:00', 'test_min': '2025-09-04 00:00:00'}}
- Mixture parameters: {"F1": {"d_body": -0.14878759834583746, "sd_body": 0.6347330706529746, "d_tail": 0.1, "sd_tail": 2.5835426734671736, "w_intercept": -2.319141289767218, "w_skew_exp15": 0.04865775544578757, "platt": [0.2071731500181588], "platt_intercept": -0.13586415949490066, "anchor_coefs": [0.35429753575616596, 0.5551881217615255, 0.20089058600536064, -0.2735715665925433, 0.10632818775189712, 0.009607182799748053, 0.026433445914511734, 0.11269369727579136, -0.31790821740194747, 0.3187977543101274, -0.03822597888238348, 0.0, 0.07806411193795207, -0.010042653026330136, 0.001695259222124508]}, "F2": {"d_body": -0.15373648368157303, "sd_body": 0.6593952815090367, "d_tail": 0.1, "sd_tail": 2.482347480010212, "w_intercept": -2.153958602325941, "w_skew_exp15": 0.023933389316865904, "platt": [0.27503230191926975], "platt_intercept": -0.07412394583030342, "anchor_coefs": [0.7802522838501994, 1.1157695436229673, 0.33551725977276925, -0.14136274035384558, 0.1993885298554766, 0.15283008790126074, -0.013851308770820603, 0.019550860506327903, 0.20119324612716996, -0.2568009610671238, -0.09132714036816261, 0.0, -0.002016881977470865, 0.049771569083474805, -0.0707528895191568]}}

## 6. Artifacts and compliance
- Script: `research/freebuff_runs/fbq825_rt_nfl_rb_right_tail_high_alt_rush_yds_breakout_yes.py`; metrics: `research/freebuff_runs/fbq825_rt_nfl_rb_right_tail_high_alt_rush_yds_breakout_yes.json`; report: `research/freebuff_runs/fbq825_rt_nfl_rb_right_tail_high_alt_rush_yds_breakout_yes.md`; OOS preds: `research/freebuff_runs/fbq825_rt_nfl_rb_right_tail_high_alt_rush_yds_breakout_yes_preds.csv`.
- No git commit/push; no secrets; no database writes; no live models/recorders/port 8787 touched.
- FBQ-667: compact OOS prediction panel retained at `_preds.csv`.
