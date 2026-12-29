# FBQ-648: Block-Structured Empirical-Bayes Correlation Shrinkage (Same-Player / Same-Team / Same-Game / Cross-Game) for Multi-Leg Parlay Pricing

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; generated 2026-12-26T07:54:48Z)

## Executive summary
- F3 coverage gate=True (quote_time_log unique legs=66491, quote ET dates=24, results finalized binary=30425); F3 NBA panel legs=13400, dates=17; F3 NHL legs=2011, dates=14.
- Pair panels: NBA: 1,531,090 pairs ({'L3': 527984, 'L2': 467380, 'L4': 326102, 'L1': 209624}); NHL: 110,646 pairs ({'L3': 54534, 'L2': 49450, 'L1': 6082, 'L4': 580}); NFL: 220,538 pairs ({'L3': 87446, 'L2': 74058, 'L4': 39154, 'L1': 19880})
- Formal tests=2658 (BH<=0.05=229, Holm<=0.05=0); B=2000 game- and ET-date-clustered bootstrap.
- Probability gate counts: hist B1 pass=107, hist vs unshrunk sample pass=86, F3 Kalshi-mid pass=0, F3 vs unshrunk pass=0; F3 real-ask taker ROI pass=4.
- Edge cells=[]; deployable cells=[].

## Method
- Market marginals are fixed at real-vig market-close (B1_market_close) for F1/F2 and real Kalshi mid for F3. Only the pairwise joint dependence varies.
- Independent product: p_joint = pA*pB (B1_market_close / Kalshi-mid baseline).
- Gaussian copula: p_joint = Phi_2(Phi^-1(pA), Phi^-1(pB); rho), with rho estimated by tetrachoric inversion of the train 2x2 outcome table. GAUSS_SAMPLE_UNSHRUNK uses the raw finest-block sample correlation (fallback raw cell correlation); GAUSS_CELL_RAW uses raw cell correlation only.
- EB_HIER_BLOCK: Fisher-z hierarchical Empirical-Bayes shrinkage with four block levels: L1 same-player cross-stat (block=player x market pair x side), L2 same-team teammates (block=team x market x side), L3 opposing-team same-game (block=sorted matchup x market x side), L4 cross-game same-night (block=cell). Shrinkage tiers: pair/block -> cell (sport x level-type x market pair x side) -> block-type prior (sport x level-type x side) -> global zero prior; between-unit variance via DerSimonian-Laird method of moments.
- Expanding WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train all 2023-24..2025-26 real-vig history -> test Dec-2026 real Kalshi asks/mids. Zero gid overlap; Nov 28-29 excluded; ET slate_date joins; DNP excluded.
- t2735u creative causal variables: strictly-prior team box/PBP rolling-10 rates (pace, assist rate, 3PA rate, top-8 minutes share, TOV rate, garbage-time seconds) attached to teammate/opponent/cross-game pairs and tested via offset logistic on EB logit.
- F3 real-ask taker ROI: combo price = clip(askA*askB*1.0854) + exact ceil taker fee; B=2000 cluster bootstrap by game and ET date; BH/Holm across all formal tests.

## Historical F1/F2 head-to-head (vs B1_market_close and vs unshrunk sample corr)
| fold | sport | cell | model | n | dBrier_vs_B1 | CI_gid_dBrier | dLL_vs_B1 | dBrier_vs_UNSHRUNK |
|---|---|---|---|---|---|---|---|---|
| F2 | NFL | NFL|L1|player_reception_yds|player_receptions|NO | GAUSS_CELL_RAW | 2355 | -0.03040 | [-0.0364, -0.0242] | -0.07201 | n/a |
| F2 | NFL | NFL|L1|player_reception_yds|player_receptions|NO | GAUSS_SAMPLE_UNSHRUNK | 2355 | -0.02899 | [-0.0351, -0.0225] | -0.06891 | +0.00000 |
| F2 | NFL | NFL|L1|player_reception_yds|player_receptions|NO | EB_HIER_BLOCK | 2355 | -0.02888 | [-0.0342, -0.0237] | -0.06884 | +0.00011 |
| F1 | NFL | NFL|L1|player_reception_yds|player_receptions|NO | GAUSS_CELL_RAW | 2116 | -0.02310 | [-0.0287, -0.0174] | -0.05572 | n/a |
| F1 | NFL | NFL|L1|player_reception_yds|player_receptions|NO | EB_HIER_BLOCK | 2116 | -0.02260 | [-0.0279, -0.0176] | -0.05452 | -0.00017 |
| F1 | NFL | NFL|L1|player_reception_yds|player_receptions|NO | GAUSS_SAMPLE_UNSHRUNK | 2116 | -0.02242 | [-0.0282, -0.0164] | -0.05309 | +0.00000 |
| F2 | NBA | NBA|L1|pts|tpm|NO | GAUSS_CELL_RAW | 5476 | -0.02136 | [-0.0243, -0.0184] | -0.05143 | n/a |
| F2 | NBA | NBA|L1|pts|tpm|NO | EB_HIER_BLOCK | 5476 | -0.02119 | [-0.0238, -0.0184] | -0.05104 | -0.00015 |
| F2 | NBA | NBA|L1|pts|tpm|NO | GAUSS_SAMPLE_UNSHRUNK | 5476 | -0.02103 | [-0.0239, -0.0181] | -0.05035 | +0.00000 |
| F1 | NBA | NBA|L1|pts|tpm|NO | GAUSS_CELL_RAW | 5842 | -0.01994 | [-0.0226, -0.0175] | -0.04813 | n/a |
| F1 | NBA | NBA|L1|pts|tpm|NO | EB_HIER_BLOCK | 5842 | -0.01947 | [-0.0220, -0.0168] | -0.04701 | -0.00059 |
| F1 | NBA | NBA|L1|pts|tpm|NO | GAUSS_SAMPLE_UNSHRUNK | 5842 | -0.01888 | [-0.0218, -0.0159] | -0.04521 | +0.00000 |
| F1 | NFL | NFL|L1|player_reception_yds|player_receptions|YES | GAUSS_CELL_RAW | 2116 | -0.01875 | [-0.0253, -0.0125] | -0.04606 | n/a |
| F1 | NFL | NFL|L1|player_reception_yds|player_receptions|YES | EB_HIER_BLOCK | 2116 | -0.01832 | [-0.0235, -0.0129] | -0.04502 | -0.00248 |
| F2 | NFL | NFL|L1|player_reception_yds|player_receptions|YES | EB_HIER_BLOCK | 2355 | -0.01791 | [-0.0231, -0.0126] | -0.04420 | -0.00101 |
| F2 | NFL | NFL|L1|player_reception_yds|player_receptions|YES | GAUSS_CELL_RAW | 2355 | -0.01787 | [-0.0239, -0.0118] | -0.04411 | n/a |
| F2 | NFL | NFL|L1|player_reception_yds|player_receptions|YES | GAUSS_SAMPLE_UNSHRUNK | 2355 | -0.01689 | [-0.0224, -0.0109] | -0.04204 | +0.00000 |
| F1 | NFL | NFL|L1|player_reception_yds|player_receptions|YES | GAUSS_SAMPLE_UNSHRUNK | 2116 | -0.01584 | [-0.0217, -0.0099] | -0.03852 | +0.00000 |
| F2 | NBA | NBA|L1|pts|tpm|YES | GAUSS_CELL_RAW | 5476 | -0.01225 | [-0.0148, -0.0098] | -0.03102 | n/a |
| F2 | NBA | NBA|L1|pts|tpm|YES | EB_HIER_BLOCK | 5476 | -0.01221 | [-0.0147, -0.0097] | -0.03086 | -0.00065 |
| F2 | NBA | NBA|L1|pts|tpm|YES | GAUSS_SAMPLE_UNSHRUNK | 5476 | -0.01155 | [-0.0140, -0.0088] | -0.02837 | +0.00000 |
| F1 | NBA | NBA|L1|pts|tpm|YES | EB_HIER_BLOCK | 5842 | -0.01103 | [-0.0137, -0.0084] | -0.02754 | -0.00097 |
| F1 | NBA | NBA|L1|pts|tpm|YES | GAUSS_CELL_RAW | 5842 | -0.01092 | [-0.0135, -0.0086] | -0.02735 | n/a |
| F1 | NBA | NBA|L1|pts|tpm|YES | GAUSS_SAMPLE_UNSHRUNK | 5842 | -0.01006 | [-0.0131, -0.0073] | -0.02479 | +0.00000 |
| F2 | NHL | NHL|L2|player_points|player_points|NO | GAUSS_CELL_RAW | 5639 | -0.00369 | [-0.0058, -0.0015] | -0.00979 | n/a |
| F2 | NHL | NHL|L1|player_points|player_shots_on_goal|NO | GAUSS_CELL_RAW | 1151 | -0.00353 | [-0.0055, -0.0017] | -0.01002 | n/a |
| F2 | NHL | NHL|L2|player_points|player_points|NO | EB_HIER_BLOCK | 5639 | -0.00344 | [-0.0060, -0.0010] | -0.00900 | -0.00026 |
| F2 | NHL | NHL|L2|player_points|player_points|NO | GAUSS_SAMPLE_UNSHRUNK | 5639 | -0.00318 | [-0.0061, -0.0002] | -0.00834 | +0.00000 |
| F2 | NBA | NBA|L1|pts|reb|NO | GAUSS_CELL_RAW | 6117 | -0.00254 | [-0.0034, -0.0017] | -0.00641 | n/a |
| F1 | NBA | NBA|L1|pts|reb|NO | GAUSS_CELL_RAW | 6377 | -0.00248 | [-0.0033, -0.0016] | -0.00635 | n/a |
| F1 | NHL | NHL|L1|player_points|player_shots_on_goal|NO | GAUSS_CELL_RAW | 1147 | -0.00157 | [-0.0039, +0.0006] | -0.00445 | n/a |
| F2 | NBA | NBA|L1|ast|reb|NO | GAUSS_CELL_RAW | 5598 | -0.00152 | [-0.0021, -0.0009] | -0.00394 | n/a |
| F2 | NBA | NBA|L1|pts|reb|NO | EB_HIER_BLOCK | 6117 | -0.00144 | [-0.0025, -0.0003] | -0.00355 | -0.00105 |
| F1 | NBA | NBA|L1|ast|reb|NO | GAUSS_CELL_RAW | 6194 | -0.00129 | [-0.0018, -0.0008] | -0.00333 | n/a |
| F2 | NBA | NBA|L1|reb|tpm|NO | GAUSS_CELL_RAW | 5404 | -0.00111 | [-0.0016, -0.0007] | -0.00287 | n/a |
| F1 | NHL | NHL|L2|player_shots_on_goal|player_shots_on_goal|NO | GAUSS_SAMPLE_UNSHRUNK | 3647 | -0.00105 | [-0.0046, +0.0017] | -0.00240 | +0.00000 |
| F1 | NBA | NBA|L1|reb|tpm|NO | GAUSS_CELL_RAW | 5788 | -0.00099 | [-0.0015, -0.0005] | -0.00261 | n/a |
| F1 | NHL | NHL|L2|player_shots_on_goal|player_shots_on_goal|NO | EB_HIER_BLOCK | 3647 | -0.00099 | [-0.0029, +0.0006] | -0.00243 | +0.00006 |
| F2 | NBA | NBA|L1|ast|pts|NO | GAUSS_CELL_RAW | 5634 | -0.00095 | [-0.0014, -0.0005] | -0.00245 | n/a |
| F1 | NHL | NHL|L2|player_points|player_points|YES | GAUSS_CELL_RAW | 5158 | -0.00091 | [-0.0019, +0.0001] | -0.00249 | n/a |
_(showing up to 40 of 420 historical cell-model rows; full formal tests in JSON)_

## F3 Dec-2026 vs Kalshi mid and real-ask taker ROI
| sport | cell | n | dates | model | dBrier_vs_KalshiMid | CI_gid_dBrier | dLL_vs_KalshiMid |
|---|---|---|---|---|---|---|---|
| NBA | NBA|L1|pts|tpm|YES | 1172 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00782 | [-0.0119, -0.0039] | -0.02743 |
| NBA | NBA|L1|pts|tpm|YES | 1172 | 16 | EB_HIER_BLOCK | -0.00716 | [-0.0110, -0.0034] | -0.02571 |
| NBA | NBA|L1|pts|tpm|YES | 1172 | 16 | GAUSS_CELL_RAW | -0.00682 | [-0.0107, -0.0031] | -0.02427 |
| NBA | NBA|L1|pts|tpm|NO | 1172 | 16 | GAUSS_CELL_RAW | -0.00606 | [-0.0096, -0.0025] | -0.01840 |
| NBA | NBA|L1|pts|tpm|NO | 1172 | 16 | EB_HIER_BLOCK | -0.00557 | [-0.0090, -0.0020] | -0.01716 |
| NBA | NBA|L1|pts|tpm|NO | 1172 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00464 | [-0.0082, -0.0010] | -0.01479 |
| NBA | NBA|L1|pts|reb|NO | 1333 | 16 | GAUSS_CELL_RAW | -0.00127 | [-0.0025, -0.0002] | -0.00361 |
| NBA | NBA|L1|ast|tpm|NO | 1059 | 16 | EB_HIER_BLOCK | -0.00046 | [-0.0015, +0.0005] | -0.00140 |
| NBA | NBA|L1|ast|reb|NO | 1178 | 16 | GAUSS_CELL_RAW | -0.00043 | [-0.0012, +0.0003] | -0.00116 |
| NBA | NBA|L1|ast|pts|NO | 1184 | 16 | EB_HIER_BLOCK | -0.00042 | [-0.0013, +0.0005] | -0.00060 |
| NBA | NBA|L1|pts|reb|NO | 1333 | 16 | EB_HIER_BLOCK | -0.00041 | [-0.0021, +0.0011] | -0.00127 |
| NBA | NBA|L1|reb|tpm|NO | 1144 | 16 | GAUSS_CELL_RAW | -0.00039 | [-0.0010, +0.0002] | -0.00126 |
| NBA | NBA|L1|pts|reb|YES | 1333 | 16 | GAUSS_CELL_RAW | -0.00033 | [-0.0014, +0.0007] | -0.00144 |
| NHL | NHL|L2|player_points|player_points|YES | 7255 | 14 | GAUSS_CELL_RAW | -0.00032 | [-0.0008, +0.0002] | -0.00372 |
| NHL | NHL|L2|player_points|player_points|NO | 7255 | 14 | GAUSS_CELL_RAW | -0.00032 | [-0.0015, +0.0008] | -0.00078 |
| NHL | NHL|L2|player_points|player_points|YES | 7255 | 14 | EB_HIER_BLOCK | -0.00025 | [-0.0008, +0.0002] | -0.00350 |
| NBA | NBA|L3|pts|pts|NO | 4534 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00023 | [-0.0005, +0.0000] | -0.00059 |
| NBA | NBA|L3|ast|ast|NO | 3385 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00022 | [-0.0006, +0.0001] | -0.00052 |
| NBA | NBA|L3|tpm|tpm|NO | 3330 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00021 | [-0.0006, +0.0002] | -0.00034 |
| NHL | NHL|L2|player_points|player_points|YES | 7255 | 14 | GAUSS_SAMPLE_UNSHRUNK | -0.00021 | [-0.0008, +0.0003] | -0.00331 |
| NHL | NHL|L2|player_points|player_points|NO | 7255 | 14 | EB_HIER_BLOCK | -0.00019 | [-0.0015, +0.0010] | -0.00041 |
| NBA | NBA|L1|ast|pts|YES | 1184 | 16 | GAUSS_CELL_RAW | -0.00016 | [-0.0006, +0.0003] | -0.00000 |
| NBA | NBA|L1|reb|tpm|NO | 1144 | 16 | EB_HIER_BLOCK | -0.00016 | [-0.0016, +0.0012] | -0.00042 |
| NBA | NBA|L1|pts|reb|YES | 1333 | 16 | EB_HIER_BLOCK | -0.00014 | [-0.0015, +0.0012] | -0.00189 |
| NBA | NBA|L1|ast|pts|NO | 1184 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00014 | [-0.0016, +0.0013] | +0.00062 |
| NBA | NBA|L1|ast|tpm|YES | 1059 | 16 | GAUSS_CELL_RAW | -0.00013 | [-0.0004, +0.0002] | -0.00053 |
| NHL | NHL|L2|player_points|player_points|NO | 7255 | 14 | GAUSS_SAMPLE_UNSHRUNK | -0.00012 | [-0.0015, +0.0012] | -0.00023 |
| NBA | NBA|L1|ast|tpm|NO | 1059 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00011 | [-0.0017, +0.0015] | -0.00058 |
| NBA | NBA|L3|tpm|tpm|NO | 3330 | 16 | EB_HIER_BLOCK | -0.00011 | [-0.0002, +0.0000] | -0.00021 |
| NBA | NBA|L2|pts|pts|YES | 3949 | 16 | GAUSS_CELL_RAW | -0.00008 | [-0.0003, +0.0001] | -0.00055 |
| NBA | NBA|L2|pts|pts|YES | 3949 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00007 | [-0.0003, +0.0002] | -0.00053 |
| NBA | NBA|L2|pts|pts|YES | 3949 | 16 | EB_HIER_BLOCK | -0.00007 | [-0.0003, +0.0002] | -0.00053 |
| NBA | NBA|L3|reb|reb|NO | 4281 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00006 | [-0.0004, +0.0003] | -0.00036 |
| NBA | NBA|L2|tpm|tpm|NO | 2870 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00005 | [-0.0003, +0.0002] | -0.00013 |
| NBA | NBA|L3|reb|reb|NO | 4281 | 16 | EB_HIER_BLOCK | -0.00005 | [-0.0001, +0.0000] | -0.00018 |
| NBA | NBA|L1|ast|pts|NO | 1184 | 16 | GAUSS_CELL_RAW | -0.00004 | [-0.0006, +0.0005] | -0.00015 |
| NBA | NBA|L2|tpm|tpm|NO | 2870 | 16 | EB_HIER_BLOCK | -0.00004 | [-0.0002, +0.0001] | -0.00014 |
| NBA | NBA|L3|ast|ast|NO | 3385 | 16 | EB_HIER_BLOCK | -0.00004 | [-0.0001, +0.0000] | -0.00008 |
| NHL | NHL|L3|player_points|player_points|YES | 7523 | 14 | GAUSS_CELL_RAW | -0.00004 | [-0.0001, +0.0000] | -0.00045 |
| NBA | NBA|L2|ast|ast|YES | 2925 | 16 | GAUSS_SAMPLE_UNSHRUNK | -0.00003 | [-0.0002, +0.0001] | -0.00001 |
_(showing up to 40 of 126 F3 cell-model rows; full data in JSON)_

### F3 real-ask taker ROI arms (EB_HIER_BLOCK)
| sport | cell | arm | n | dates | ROI | CI_gid_ROI | p_raw |
|---|---|---|---|---|---|---|---|
| NBA | NBA|L1|ast|pts|YES | ALL | 1184 | 16 | -0.1294 | [-0.2236, -0.0316] | 0.999000499750125 |
| NBA | NBA|L1|ast|pts|YES | MODEL_GT_ALLIN | 154 | 16 | -0.1572 | [-0.5622, +0.3190] | 0.792103948025987 |
| NBA | NBA|L1|ast|pts|YES | MODEL_GT_ALLIN_2C | 22 | 13 | +0.4604 | [-0.6441, +1.9055] | 0.22688655672163918 |
| NBA | NBA|L1|ast|pts|YES | POS_RHO | 888 | 16 | -0.1790 | [-0.2974, -0.0634] | 1.0 |
| NBA | NBA|L1|ast|reb|YES | ALL | 1178 | 16 | -0.1533 | [-0.2507, -0.0472] | 0.999000499750125 |
| NBA | NBA|L1|ast|reb|YES | MODEL_GT_ALLIN | 221 | 16 | -0.1649 | [-0.4947, +0.2052] | 0.8670664667666167 |
| NBA | NBA|L1|ast|reb|YES | MODEL_GT_ALLIN_2C | 42 | 15 | -0.3550 | [-1.0000, +0.4452] | 0.9140429785107447 |
| NBA | NBA|L1|ast|reb|YES | POS_RHO | 975 | 16 | -0.1208 | [-0.2264, -0.0123] | 0.9955022488755623 |
| NBA | NBA|L1|ast|tpm|YES | ALL | 1059 | 16 | -0.1255 | [-0.2333, -0.0203] | 0.9995002498750625 |
| NBA | NBA|L1|ast|tpm|YES | MODEL_GT_ALLIN | 97 | 15 | -0.2827 | [-0.7857, +0.2949] | 0.8780609695152424 |
| NBA | NBA|L1|ast|tpm|YES | MODEL_GT_ALLIN_2C | 22 | 11 | -0.1330 | [-1.0000, +1.1329] | 0.6596701649175413 |
| NBA | NBA|L1|ast|tpm|YES | POS_RHO | 681 | 16 | -0.1279 | [-0.2759, +0.0082] | 0.9985007496251874 |
| NBA | NBA|L1|pts|tpm|YES | ALL | 1172 | 16 | +0.1657 | [+0.0667, +0.2699] | 0.0014992503748125937 |
| NBA | NBA|L1|pts|tpm|YES | MODEL_GT_ALLIN | 1002 | 16 | +0.2155 | [+0.0923, +0.3445] | 0.0009995002498750624 |
| NBA | NBA|L1|pts|tpm|YES | MODEL_GT_ALLIN_2C | 687 | 16 | +0.3683 | [+0.2024, +0.5317] | 0.0004997501249375312 |
| NBA | NBA|L1|pts|tpm|YES | POS_RHO | 1168 | 16 | +0.1678 | [+0.0698, +0.2726] | 0.0004997501249375312 |
| NBA | NBA|L1|pts|reb|YES | ALL | 1333 | 16 | -0.0864 | [-0.1665, +0.0004] | 0.9725137431284357 |
| NBA | NBA|L1|pts|reb|YES | MODEL_GT_ALLIN | 448 | 16 | -0.0665 | [-0.2791, +0.1714] | 0.7066466766616691 |
| NBA | NBA|L1|pts|reb|YES | MODEL_GT_ALLIN_2C | 149 | 16 | +0.0538 | [-0.3599, +0.4885] | 0.4172913543228386 |
| NBA | NBA|L1|pts|reb|YES | POS_RHO | 1193 | 16 | -0.0797 | [-0.1701, +0.0161] | 0.9475262368815592 |
| NBA | NBA|L1|reb|tpm|YES | ALL | 1144 | 16 | -0.1453 | [-0.2354, -0.0485] | 1.0 |
| NBA | NBA|L1|reb|tpm|YES | MODEL_GT_ALLIN | 164 | 16 | -0.2234 | [-0.5697, +0.1787] | 0.8820589705147426 |
| NBA | NBA|L1|reb|tpm|YES | MODEL_GT_ALLIN_2C | 49 | 14 | +0.1983 | [-0.5345, +1.0152] | 0.3538230884557721 |
| NBA | NBA|L1|reb|tpm|YES | POS_RHO | 800 | 16 | -0.1204 | [-0.2359, +0.0029] | 0.9870064967516242 |
| NBA | NBA|L2|ast|ast|YES | ALL | 2925 | 16 | -0.1939 | [-0.2951, -0.0801] | 1.0 |
| NBA | NBA|L2|tpm|tpm|YES | ALL | 2870 | 16 | -0.1626 | [-0.2611, -0.0616] | 0.9995002498750625 |
| NBA | NBA|L2|pts|pts|YES | ALL | 3949 | 16 | -0.2009 | [-0.2733, -0.1278] | 1.0 |
| NBA | NBA|L2|reb|reb|YES | ALL | 3735 | 16 | -0.1775 | [-0.2669, -0.0867] | 1.0 |
| NBA | NBA|L3|ast|ast|YES | ALL | 3385 | 16 | -0.1401 | [-0.2510, -0.0308] | 1.0 |
| NBA | NBA|L3|ast|ast|YES | POS_RHO | 162 | 5 | -0.2710 | [-0.5752, +0.1868] | 0.9440279860069966 |
| NBA | NBA|L3|tpm|tpm|YES | ALL | 3330 | 16 | -0.1466 | [-0.2477, -0.0469] | 1.0 |
| NBA | NBA|L3|tpm|tpm|YES | POS_RHO | 614 | 11 | -0.1101 | [-0.3133, +0.1238] | 0.8405797101449275 |
| NBA | NBA|L3|pts|pts|YES | ALL | 4534 | 16 | -0.2065 | [-0.2853, -0.1304] | 1.0 |
| NBA | NBA|L3|reb|reb|YES | ALL | 4281 | 16 | -0.2095 | [-0.3009, -0.1174] | 1.0 |
| NBA | NBA|L3|reb|reb|YES | POS_RHO | 342 | 5 | -0.4092 | [-0.7643, -0.1125] | 1.0 |
| NBA | NBA|L4|ast|ast|YES | ALL | 1500 | 15 | -0.1961 | [-0.3141, -0.0627] | 0.9995002498750625 |
| NBA | NBA|L4|tpm|tpm|YES | ALL | 1500 | 15 | -0.1430 | [-0.2412, -0.0387] | 0.9975012493753124 |
| NBA | NBA|L4|pts|pts|YES | ALL | 1500 | 15 | -0.1231 | [-0.2136, -0.0418] | 0.9995002498750625 |
| NBA | NBA|L4|reb|reb|YES | ALL | 1500 | 15 | -0.2142 | [-0.3519, -0.0747] | 0.9965017491254373 |
| NBA | NBA|L1|ast|pts|NO | ALL | 1184 | 16 | -0.1344 | [-0.1884, -0.0771] | 1.0 |

## Multiplicity and gates
- Formal tests=2658; BH<=0.05=229; Holm<=0.05=0.
- Historical Kalshi mid available=False; F1/F2 use real-vig B1_market_close (NBA consensus_main; NFL/NHL book_contract); zero translated_main_fair rows used.
- F3 real-ask taker ROI pass=4; maker diagnostic only (shadow dates=10 <15, fill-conditional single-leg delta=+0.0144).

## Why it missed
No cell cleared the strict dual-baseline + F3 gates: hist B1 pass=107, F3 Kalshi-mid pass=0, F3 ROI pass=4, EB-vs-unshrunk hist pass=86. Historical Kalshi mid is absent locally; F1/F2 use real-vig B1_market_close.

## Next hypothesis
Test whether hierarchical EB shrinkage adds value in larger parlay cells / slate-level covariance (beyond pairwise) or only reduces variance vs noisy unshrunk sample correlations.

## Limitations
- No historical Kalshi mid exists locally for F1/F2; F1/F2 benchmark real-vig B1_market_close (NBA consensus_main; NHL/NFL book_contract) and F3 benchmarks Kalshi mid. Zero translated_main_fair rows used.
- NFL real-vig prop lines exist only for 2023-24..2025-26 seasons (odds_hist starts Sep-2023), so NFL uses available chronological F1/F2 real-vig folds; 2020-2022 prop closes are absent locally.
- F3 NFL settled player-prop outcomes are absent in results.jsonl and quote_time_log has only NFL game markets; F3 NFL cell gate not evaluable.
- NHL F3 KXNHLPTS covers 14 ET dates (<15), below the F3 15-date per-cell gate.
- Sample correlation per block is estimated from binary outcomes via tetrachoric inversion with empirical margins; blocks with <5 pairs fall back to cell prior.
- Pair panels are main-line only (alt_dist=0 historical; is_main F3).
- Maker simulation is diagnostic only: shadow_sim.parquet has 10 ET dates (<15) and single-leg fill labels (no pair combo fill labels).
- Historical cross-game same-night L4 pairs are deterministically sampled (cap 100 per date-market-side) to keep compute bounded.

## Frozen evaluator / blind recompute
- Primary F3 cell=NBA|L1|pts|tpm|YES; model=EB_HIER_BLOCK; frozen_evaluator metrics=null
- blind_recompute result=None; preds_rows=0.

## Guardrails
- Read-only derived parquet/pickle/JSON only; zero SQLite opened; zero live wiring/bets/APIs/secrets; no git commit/push; all outputs under research/freebuff_runs/; temp prediction dumps deleted.

## Artifacts
- Script: `research/freebuff_runs/fbq648_eq_block_structured_correlation_shrinkage_multi_leg.py`
- Metrics: `research/freebuff_runs/fbq648_eq_block_structured_correlation_shrinkage_multi_leg.json`
- Report: `research/freebuff_runs/fbq648_eq_block_structured_correlation_shrinkage_multi_leg.md`
