# Form and matchup: Look 1

Paper only. The two families below are separate questions. All intervals are 90% game-clustered bootstrap intervals with 2,000 resamples; BH-FDR 0.10 is applied independently within each pool and family. Dates are 2026-10-01 through 2026-11-27 inclusive. The pre-cutoff Gaussian scales and all 69 coefficients were frozen before holdout outcomes were opened.

## Question 1: is it real?

Official results include unpriced games. ΔLL is mean Gaussian log-likelihood improvement per row against the season-rate baseline; higher is better. Slopes are of actual minus baseline on z. Training estimates are descriptive. Team rows are paired game margin and total observations. Pool-level prop slopes combine markets measured in different stat units and should be interpreted cautiously.

| Pool | Coefficient | Status | Rows / games / days | OOS ΔLL [90% CI] | OOS slope [90% CI] | Train ΔLL | Train slope [90% CI] |
|---|---|---|---:|---:|---:|---:|---:|
| P1 | F-EQ-3 | real | 28200 / 281 / 37 | 0.0006 [0.0005, 0.0008] | 0.9885 [0.7933, 1.2337] | 0.0004 | 0.4183 [0.3565, 0.4975] |
| P1 | F-EQ-5 | real | 28200 / 281 / 37 | 0.0008 [0.0007, 0.0010] | 0.9302 [0.7603, 1.1620] | 0.0005 | 0.3892 [0.3365, 0.4512] |
| P1 | F-EQ-10 | real | 28160 / 281 / 37 | 0.0011 [0.0009, 0.0013] | 0.9461 [0.7772, 1.2188] | 0.0006 | 0.3737 [0.3261, 0.4329] |
| P1 | F-EQ-20 | real | 28005 / 281 / 37 | 0.0010 [0.0009, 0.0012] | 1.0638 [0.8669, 1.4069] | 0.0005 | 0.4281 [0.3649, 0.5109] |
| P1 | F-MW-3 | real | 28200 / 281 / 37 | 0.0010 [0.0008, 0.0012] | 1.6245 [1.4089, 1.8478] | 0.0007 | 1.1440 [1.0666, 1.2231] |
| P1 | F-MW-5 | real | 28200 / 281 / 37 | 0.0014 [0.0011, 0.0017] | 1.5884 [1.3540, 1.8553] | 0.0009 | 1.0901 [1.0150, 1.1733] |
| P1 | F-MW-10 | real | 28160 / 281 / 37 | 0.0019 [0.0015, 0.0022] | 1.4233 [1.2079, 1.7312] | 0.0012 | 0.9703 [0.8764, 1.0691] |
| P1 | F-MW-20 | real | 28005 / 281 / 37 | 0.0016 [0.0013, 0.0019] | 1.3532 [1.1505, 1.6726] | 0.0010 | 0.9601 [0.8542, 1.0761] |
| P1 | M-DVP | not real | 28200 / 281 / 37 | 0.0003 [-0.0000, 0.0006] | 2.3033 [1.4560, 3.1361] | 0.0004 | 1.9489 [1.6897, 2.1977] |
| P1 | M-PACE | not real | 28200 / 281 / 37 | -0.0006 [-0.0011, -0.0001] | 4.6052 [-0.2049, 9.3397] | 0.0004 | 10.1689 [8.2585, 12.0761] |
| P1 | M-RATE | not real | 28200 / 281 / 37 | 0.0003 [-0.0000, 0.0006] | 2.3033 [1.4560, 3.1361] | 0.0004 | 1.9489 [1.6897, 2.1977] |
| P1 | X-PRIM | not real | 28160 / 281 / 37 | 0.0000 [-0.0000, 0.0001] | 2.8564 [1.3123, 4.1932] | 0.0000 | 0.8162 [0.6628, 0.9737] |
| P2 | F-EQ-3 | not real | 14059 / 406 / 56 | 0.0002 [-0.0000, 0.0004] | 0.0241 [0.0121, 0.0374] | 0.0002 | 0.0255 [0.0196, 0.0313] |
| P2 | F-EQ-5 | real | 14059 / 406 / 56 | 0.0003 [0.0000, 0.0005] | 0.0259 [0.0153, 0.0368] | 0.0002 | 0.0262 [0.0208, 0.0316] |
| P2 | F-EQ-10 | real | 14006 / 406 / 56 | 0.0004 [0.0002, 0.0007] | 0.0344 [0.0220, 0.0479] | 0.0003 | 0.0272 [0.0223, 0.0323] |
| P2 | F-EQ-20 | real | 13897 / 406 / 56 | 0.0005 [0.0002, 0.0007] | 0.0504 [0.0326, 0.0713] | 0.0002 | 0.0275 [0.0221, 0.0335] |
| P2 | F-MW-3 | real | 14059 / 406 / 56 | 0.0002 [0.0000, 0.0004] | 0.0354 [0.0170, 0.0547] | 0.0002 | 0.0308 [0.0233, 0.0381] |
| P2 | F-MW-5 | real | 14059 / 406 / 56 | 0.0003 [0.0001, 0.0006] | 0.0383 [0.0232, 0.0540] | 0.0003 | 0.0318 [0.0255, 0.0381] |
| P2 | F-MW-10 | real | 14006 / 406 / 56 | 0.0005 [0.0002, 0.0008] | 0.0440 [0.0286, 0.0609] | 0.0004 | 0.0323 [0.0268, 0.0380] |
| P2 | F-MW-20 | real | 13897 / 406 / 56 | 0.0005 [0.0003, 0.0008] | 0.0600 [0.0391, 0.0834] | 0.0003 | 0.0342 [0.0279, 0.0413] |
| P2 | M-DVP | real | 14066 / 406 / 56 | 0.0016 [0.0008, 0.0024] | 0.3381 [0.2220, 0.4572] | 0.0007 | 0.2154 [0.1716, 0.2611] |
| P2 | M-PACE | non-evidence | 14066 / 406 / 56 | 0.0007 [0.0001, 0.0013] | -0.5135 [-0.7622, -0.2576] | 0.0002 | -0.2927 [-0.3957, -0.1980] |
| P2 | M-RATE | real | 14066 / 406 / 56 | 0.0016 [0.0008, 0.0024] | 0.3381 [0.2220, 0.4572] | 0.0007 | 0.2154 [0.1716, 0.2611] |
| P2 | X-PRIM | real | 14006 / 406 / 56 | 0.0001 [0.0000, 0.0001] | 0.1647 [0.0376, 0.3316] | 0.0000 | 0.0443 [-0.0040, 0.0983] |
| P3 | F-EQ-3 | not real | 5941 / 114 / 23 | -0.0010 [-0.0029, 0.0005] | 0.3498 [0.1788, 0.8131] | 0.0010 | 0.3413 [0.0960, 0.5877] |
| P3 | F-EQ-5 | not real | 5941 / 114 / 23 | -0.0000 [-0.0017, 0.0014] | 0.5614 [0.3224, 1.1891] | 0.0014 | 0.5018 [0.2698, 0.7307] |
| P3 | F-EQ-10 | not real | 5861 / 114 / 23 | 0.0003 [-0.0013, 0.0017] | 0.7329 [0.4394, 1.3715] | 0.0019 | 0.8161 [0.5849, 1.0333] |
| P3 | F-EQ-20 | not real | 5649 / 114 / 23 | 0.0010 [-0.0003, 0.0020] | 1.1410 [0.7084, 1.9500] | 0.0017 | 0.9385 [0.7474, 1.1491] |
| P3 | F-MW-3 | real | 5941 / 114 / 23 | 0.0016 [0.0011, 0.0022] | 1.0549 [0.3699, 1.9044] | 0.0020 | 0.2332 [-0.1700, 0.6580] |
| P3 | F-MW-5 | real | 5941 / 114 / 23 | 0.0028 [0.0021, 0.0036] | 1.7893 [1.0357, 2.7613] | 0.0028 | 0.7323 [0.2977, 1.2082] |
| P3 | F-MW-10 | real | 5861 / 114 / 23 | 0.0034 [0.0027, 0.0041] | 2.3572 [1.5627, 3.3816] | 0.0034 | 1.6474 [1.2330, 2.0473] |
| P3 | F-MW-20 | real | 5649 / 114 / 23 | 0.0042 [0.0034, 0.0050] | 3.2433 [2.4108, 4.1944] | 0.0031 | 2.1622 [1.8551, 2.5247] |
| P3 | M-DVP | not real | 5953 / 114 / 23 | 0.0004 [-0.0003, 0.0010] | 0.7481 [-1.2090, 2.6874] | 0.0006 | 2.3548 [1.9836, 2.7735] |
| P3 | M-PACE | not real | 5953 / 114 / 23 | 0.0001 [-0.0003, 0.0005] | 12.4431 [-11.7688, 36.3579] | 0.0001 | -1.2944 [-8.5189, 6.2364] |
| P3 | M-RATE | not real | 5953 / 114 / 23 | 0.0004 [-0.0003, 0.0010] | 0.7481 [-1.2090, 2.6874] | 0.0006 | 2.3548 [1.9836, 2.7735] |
| P3 | X-PRIM | real | 5861 / 114 / 23 | 0.0000 [0.0000, 0.0000] | 0.2774 [-0.7792, 1.4494] | 0.0000 | -0.4515 [-1.1227, 0.0827] |
| P4 | TF-EQ-3 | real | 562 / 281 / 37 | 0.0152 [0.0056, 0.0251] | 0.9651 [0.6312, 1.3131] | 0.0146 | 0.8785 [0.7585, 0.9996] |
| P4 | TF-EQ-5 | real | 562 / 281 / 37 | 0.0156 [0.0048, 0.0265] | 0.8903 [0.5769, 1.2131] | 0.0160 | 0.8908 [0.7756, 1.0122] |
| P4 | TF-EQ-10 | real | 562 / 281 / 37 | 0.0187 [0.0067, 0.0311] | 0.8768 [0.6018, 1.1649] | 0.0171 | 0.8969 [0.7846, 1.0129] |
| P4 | TF-EQ-20 | real | 562 / 281 / 37 | 0.0204 [0.0076, 0.0328] | 0.8001 [0.5668, 1.0366] | 0.0154 | 0.8515 [0.7402, 0.9622] |
| P4 | TF-MW-3 | real | 562 / 281 / 37 | 0.0149 [0.0053, 0.0248] | 0.9561 [0.6189, 1.3117] | 0.0145 | 0.8750 [0.7548, 0.9972] |
| P4 | TF-MW-5 | real | 562 / 281 / 37 | 0.0154 [0.0047, 0.0264] | 0.8836 [0.5706, 1.2054] | 0.0159 | 0.8886 [0.7734, 1.0109] |
| P4 | TF-MW-10 | real | 562 / 281 / 37 | 0.0184 [0.0063, 0.0308] | 0.8690 [0.5959, 1.1566] | 0.0170 | 0.8962 [0.7850, 1.0124] |
| P4 | TF-MW-20 | real | 562 / 281 / 37 | 0.0199 [0.0069, 0.0324] | 0.7886 [0.5534, 1.0246] | 0.0154 | 0.8538 [0.7419, 0.9651] |
| P4 | TM-DEF | real | 562 / 281 / 37 | 0.0418 [0.0209, 0.0624] | 236.2313 [181.8260, 289.7978] | 0.0377 | 256.9393 [234.0592, 280.1064] |
| P4 | TM-PACE | not real | 562 / 281 / 37 | 0.0040 [-0.0119, 0.0205] | 201.9660 [113.0694, 290.0342] | 0.0233 | 307.1265 [272.4235, 340.2712] |
| P4 | TX-PRIM | real | 562 / 281 / 37 | 0.0119 [0.0025, 0.0219] | -28.9122 [-40.9046, -17.7452] | 0.0102 | -30.0023 [-34.8080, -25.2519] |
| P5 | TF-EQ-3 | non-evidence | 812 / 406 / 56 | 0.0005 [-0.0004, 0.0013] | 0.0511 [-0.0199, 0.1188] | 0.0001 | 0.0179 [-0.0118, 0.0454] |
| P5 | TF-EQ-5 | non-evidence | 812 / 406 / 56 | 0.0009 [-0.0002, 0.0021] | 0.0638 [0.0022, 0.1300] | 0.0002 | 0.0241 [-0.0038, 0.0512] |
| P5 | TF-EQ-10 | non-evidence | 812 / 406 / 56 | 0.0002 [-0.0002, 0.0006] | 0.0449 [-0.0202, 0.1084] | 0.0000 | 0.0074 [-0.0217, 0.0346] |
| P5 | TF-EQ-20 | non-evidence | 812 / 406 / 56 | 0.0006 [-0.0005, 0.0017] | 0.0444 [-0.0191, 0.1073] | 0.0001 | 0.0197 [-0.0110, 0.0478] |
| P5 | TF-MW-3 | non-evidence | 812 / 406 / 56 | 0.0005 [-0.0003, 0.0012] | 0.0574 [-0.0150, 0.1275] | 0.0001 | 0.0157 [-0.0148, 0.0441] |
| P5 | TF-MW-5 | non-evidence | 812 / 406 / 56 | 0.0010 [-0.0002, 0.0022] | 0.0673 [0.0028, 0.1351] | 0.0002 | 0.0249 [-0.0040, 0.0535] |
| P5 | TF-MW-10 | non-evidence | 812 / 406 / 56 | 0.0002 [-0.0002, 0.0006] | 0.0459 [-0.0215, 0.1125] | 0.0000 | 0.0079 [-0.0221, 0.0361] |
| P5 | TF-MW-20 | non-evidence | 812 / 406 / 56 | 0.0006 [-0.0005, 0.0017] | 0.0462 [-0.0191, 0.1125] | 0.0001 | 0.0214 [-0.0089, 0.0500] |
| P5 | TM-DEF | non-evidence | 812 / 406 / 56 | 0.0104 [0.0045, 0.0158] | 3.9904 [2.4356, 5.3748] | 0.0036 | 2.3808 [1.6475, 3.0792] |
| P5 | TM-PACE | non-evidence | 812 / 406 / 56 | -0.0009 [-0.0024, 0.0005] | 0.2970 [-5.2289, 5.8088] | 0.0003 | 5.0014 [2.9668, 7.0714] |
| P5 | TX-PRIM | non-evidence | 812 / 406 / 56 | 0.0001 [-0.0000, 0.0002] | -0.6202 [-1.3320, 0.0671] | 0.0000 | -0.0291 [-0.3298, 0.2658] |
| P6 | TF-EQ-3 | not real | 240 / 120 / 27 | 0.0033 [0.0002, 0.0064] | 0.6234 [0.1103, 1.1204] | 0.0008 | 0.1994 [0.0495, 0.3669] |
| P6 | TF-EQ-5 | real | 240 / 120 / 27 | 0.0074 [0.0022, 0.0124] | 0.8575 [0.3785, 1.3033] | 0.0022 | 0.3225 [0.1721, 0.4886] |
| P6 | TF-EQ-10 | real | 240 / 120 / 27 | 0.0178 [0.0101, 0.0259] | 1.1186 [0.7415, 1.5147] | 0.0033 | 0.3840 [0.2308, 0.5472] |
| P6 | TF-EQ-20 | real | 240 / 120 / 27 | 0.0148 [0.0068, 0.0229] | 0.8696 [0.5026, 1.2077] | 0.0022 | 0.3129 [0.1664, 0.4729] |
| P6 | TF-MW-3 | non-evidence | 240 / 120 / 27 | 0.0029 [-0.0000, 0.0059] | 0.5971 [0.0822, 1.0940] | 0.0007 | 0.1916 [0.0410, 0.3616] |
| P6 | TF-MW-5 | non-evidence | 240 / 120 / 27 | 0.0068 [0.0019, 0.0116] | 0.8405 [0.3531, 1.2909] | 0.0021 | 0.3161 [0.1645, 0.4820] |
| P6 | TF-MW-10 | non-evidence | 240 / 120 / 27 | 0.0168 [0.0095, 0.0245] | 1.1282 [0.7432, 1.5331] | 0.0032 | 0.3801 [0.2235, 0.5458] |
| P6 | TF-MW-20 | non-evidence | 240 / 120 / 27 | 0.0143 [0.0066, 0.0221] | 0.8915 [0.5151, 1.2416] | 0.0021 | 0.3119 [0.1610, 0.4741] |
| P6 | TM-DEF | real | 240 / 120 / 27 | 0.0303 [0.0136, 0.0475] | 54.0362 [33.2380, 74.4728] | 0.0092 | 30.9459 [24.3195, 37.8539] |
| P6 | TM-PACE | not real | 240 / 120 / 27 | -0.0034 [-0.0090, 0.0022] | -21.8131 [-142.6396, 104.0972] | 0.0011 | 67.1424 [27.5391, 107.2567] |
| P6 | TX-PRIM | real | 240 / 120 / 27 | 0.0039 [0.0008, 0.0071] | -7.2128 [-12.9268, -2.0775] | 0.0006 | -1.8395 [-3.5957, -0.0997] |

## Question 2: is it priced in?

Only joined pre-start Kalshi asks are evidence here. Positive Brier difference means the adjusted baseline beats the ask. The market-residual slope is (y − ask) on the side-oriented z. P3 is non-evidence by the locked rule; P6 is subject to the same 15-game / 14-day floor after union. R_prod uses the locked weights and falls back to ask when model probability is absent or at least 0.95.

| Pool | Coefficient | Status | n_ask / games / days | Brier ask − adjusted [90% CI] | Market slope [90% CI] | Brier R_prod − adjusted |
|---|---|---|---:|---:|---:|---:|
| P1 | F-EQ-3 | failed | 37614 / 116 / 16 | -0.0140 [-0.0168, -0.0113] | -0.0834 [-0.1779, 0.0163] | -0.0141 |
| P1 | F-EQ-5 | failed | 37614 / 116 / 16 | -0.0139 [-0.0167, -0.0113] | -0.1165 [-0.2040, -0.0289] | -0.0141 |
| P1 | F-EQ-10 | failed | 37614 / 116 / 16 | -0.0139 [-0.0166, -0.0112] | -0.0930 [-0.1639, -0.0199] | -0.0140 |
| P1 | F-EQ-20 | failed | 37614 / 116 / 16 | -0.0138 [-0.0166, -0.0112] | -0.0926 [-0.1610, -0.0202] | -0.0140 |
| P1 | F-MW-3 | failed | 37614 / 116 / 16 | -0.0138 [-0.0165, -0.0111] | -0.0734 [-0.1604, 0.0154] | -0.0139 |
| P1 | F-MW-5 | failed | 37614 / 116 / 16 | -0.0137 [-0.0164, -0.0110] | -0.0954 [-0.1766, -0.0152] | -0.0138 |
| P1 | F-MW-10 | failed | 37614 / 116 / 16 | -0.0135 [-0.0162, -0.0109] | -0.0772 [-0.1448, -0.0073] | -0.0136 |
| P1 | F-MW-20 | failed | 37614 / 116 / 16 | -0.0135 [-0.0162, -0.0109] | -0.0795 [-0.1481, -0.0070] | -0.0136 |
| P1 | M-DVP | failed | 37614 / 116 / 16 | -0.0140 [-0.0167, -0.0113] | -0.0007 [-0.1310, 0.1328] | -0.0141 |
| P1 | M-PACE | failed | 37614 / 116 / 16 | -0.0139 [-0.0167, -0.0113] | 0.0052 [-0.5392, 0.5737] | -0.0141 |
| P1 | M-RATE | failed | 37614 / 116 / 16 | -0.0140 [-0.0167, -0.0113] | -0.0007 [-0.1310, 0.1328] | -0.0141 |
| P1 | X-PRIM | failed | 37614 / 116 / 16 | -0.0141 [-0.0169, -0.0114] | -0.3138 [-0.9347, 0.3152] | -0.0142 |
| P2 | F-EQ-3 | failed | 8229 / 119 / 15 | -0.0109 [-0.0137, -0.0081] | 0.0774 [-0.0031, 0.1603] | -0.0112 |
| P2 | F-EQ-5 | failed | 8229 / 119 / 15 | -0.0109 [-0.0137, -0.0081] | 0.0441 [-0.0001, 0.1337] | -0.0112 |
| P2 | F-EQ-10 | failed | 8229 / 119 / 15 | -0.0110 [-0.0137, -0.0082] | -0.0031 [-0.0392, 0.0720] | -0.0112 |
| P2 | F-EQ-20 | failed | 8229 / 119 / 15 | -0.0110 [-0.0137, -0.0082] | -0.0288 [-0.1520, -0.0029] | -0.0112 |
| P2 | F-MW-3 | failed | 8229 / 119 / 15 | -0.0109 [-0.0137, -0.0081] | 0.0747 [0.0016, 0.1479] | -0.0111 |
| P2 | F-MW-5 | failed | 8229 / 119 / 15 | -0.0109 [-0.0137, -0.0081] | 0.0629 [0.0074, 0.1239] | -0.0111 |
| P2 | F-MW-10 | failed | 8229 / 119 / 15 | -0.0110 [-0.0137, -0.0082] | 0.0031 [-0.0427, 0.0702] | -0.0112 |
| P2 | F-MW-20 | failed | 8229 / 119 / 15 | -0.0110 [-0.0137, -0.0082] | -0.0458 [-0.1542, 0.0006] | -0.0112 |
| P2 | M-DVP | failed | 8229 / 119 / 15 | -0.0109 [-0.0136, -0.0081] | 0.0652 [-0.0607, 0.1919] | -0.0111 |
| P2 | M-PACE | non-evidence | 8229 / 119 / 15 | -0.0111 [-0.0138, -0.0082] | -0.0633 [-0.3476, 0.2148] | -0.0113 |
| P2 | M-RATE | failed | 8229 / 119 / 15 | -0.0109 [-0.0136, -0.0081] | 0.0652 [-0.0607, 0.1919] | -0.0111 |
| P2 | X-PRIM | failed | 8229 / 119 / 15 | -0.0110 [-0.0137, -0.0082] | 0.2953 [-0.1243, 0.7504] | -0.0112 |
| P3 | F-EQ-3 | non-evidence | 2558 / 9 / 3 | -0.0435 [-0.0692, -0.0215] | 0.1180 [-0.3661, 0.2025] | -0.0435 |
| P3 | F-EQ-5 | non-evidence | 2558 / 9 / 3 | -0.0429 [-0.0687, -0.0209] | 0.0615 [-0.0849, 0.1854] | -0.0429 |
| P3 | F-EQ-10 | non-evidence | 2558 / 9 / 3 | -0.0425 [-0.0681, -0.0208] | 0.0494 [-0.0846, 0.1135] | -0.0425 |
| P3 | F-EQ-20 | non-evidence | 2490 / 9 / 3 | -0.0416 [-0.0674, -0.0198] | 0.0681 [-0.0891, 0.2045] | -0.0416 |
| P3 | F-MW-3 | non-evidence | 2558 / 9 / 3 | -0.0421 [-0.0676, -0.0204] | 0.1132 [-0.3173, 0.3174] | -0.0421 |
| P3 | F-MW-5 | non-evidence | 2558 / 9 / 3 | -0.0417 [-0.0673, -0.0197] | 0.0796 [-0.0994, 0.2463] | -0.0417 |
| P3 | F-MW-10 | non-evidence | 2558 / 9 / 3 | -0.0419 [-0.0672, -0.0204] | 0.0466 [-0.2174, 0.1001] | -0.0419 |
| P3 | F-MW-20 | non-evidence | 2490 / 9 / 3 | -0.0410 [-0.0662, -0.0195] | 0.0666 [-0.1876, 0.1750] | -0.0410 |
| P3 | M-DVP | non-evidence | 2558 / 9 / 3 | -0.0437 [-0.0677, -0.0227] | 0.7382 [-0.2514, 1.7169] | -0.0437 |
| P3 | M-PACE | non-evidence | 2558 / 9 / 3 | -0.0442 [-0.0693, -0.0226] | 0.5763 [-0.3441, 1.8609] | -0.0442 |
| P3 | M-RATE | non-evidence | 2558 / 9 / 3 | -0.0437 [-0.0677, -0.0227] | 0.7382 [-0.2514, 1.7169] | -0.0437 |
| P3 | X-PRIM | non-evidence | 2558 / 9 / 3 | -0.0452 [-0.0708, -0.0230] | -0.4002 [-2.6257, 3.9599] | -0.0452 |
| P4 | TF-EQ-3 | failed | 9600 / 121 / 21 | -0.0670 [-0.0863, -0.0479] | 0.0050 [-0.0065, 0.0171] | -0.0670 |
| P4 | TF-EQ-5 | failed | 9600 / 121 / 21 | -0.0679 [-0.0874, -0.0481] | 0.0062 [-0.0044, 0.0176] | -0.0679 |
| P4 | TF-EQ-10 | failed | 9600 / 121 / 21 | -0.0748 [-0.0962, -0.0523] | 0.0065 [-0.0030, 0.0172] | -0.0748 |
| P4 | TF-EQ-20 | failed | 9600 / 121 / 21 | -0.0780 [-0.1010, -0.0535] | 0.0044 [-0.0034, 0.0129] | -0.0780 |
| P4 | TF-MW-3 | failed | 9600 / 121 / 21 | -0.0673 [-0.0870, -0.0481] | 0.0047 [-0.0070, 0.0169] | -0.0673 |
| P4 | TF-MW-5 | failed | 9600 / 121 / 21 | -0.0683 [-0.0879, -0.0482] | 0.0060 [-0.0046, 0.0175] | -0.0683 |
| P4 | TF-MW-10 | failed | 9600 / 121 / 21 | -0.0748 [-0.0962, -0.0525] | 0.0065 [-0.0032, 0.0172] | -0.0748 |
| P4 | TF-MW-20 | failed | 9600 / 121 / 21 | -0.0782 [-0.1008, -0.0538] | 0.0044 [-0.0034, 0.0129] | -0.0782 |
| P4 | TM-DEF | failed | 9600 / 121 / 21 | -0.1897 [-0.2237, -0.1535] | 0.4484 [-1.3515, 2.3006] | -0.1897 |
| P4 | TM-PACE | failed | 9600 / 121 / 21 | -0.1891 [-0.2166, -0.1606] | -0.9212 [-3.1380, 1.3761] | -0.1891 |
| P4 | TX-PRIM | failed | 9600 / 121 / 21 | -0.0672 [-0.0873, -0.0473] | 0.0753 [-0.3781, 0.4899] | -0.0672 |
| P5 | TF-EQ-3 | non-evidence | 1373 / 77 / 19 | -0.0068 [-0.0131, -0.0007] | 0.0074 [-0.0201, 0.0351] | -0.0068 |
| P5 | TF-EQ-5 | non-evidence | 1373 / 77 / 19 | -0.0066 [-0.0129, -0.0005] | 0.0112 [-0.0132, 0.0352] | -0.0066 |
| P5 | TF-EQ-10 | non-evidence | 1373 / 77 / 19 | -0.0069 [-0.0132, -0.0009] | 0.0059 [-0.0167, 0.0285] | -0.0069 |
| P5 | TF-EQ-20 | non-evidence | 1373 / 77 / 19 | -0.0066 [-0.0130, -0.0004] | 0.0088 [-0.0128, 0.0313] | -0.0066 |
| P5 | TF-MW-3 | non-evidence | 1373 / 77 / 19 | -0.0069 [-0.0131, -0.0008] | 0.0065 [-0.0211, 0.0348] | -0.0069 |
| P5 | TF-MW-5 | non-evidence | 1373 / 77 / 19 | -0.0066 [-0.0129, -0.0005] | 0.0095 [-0.0157, 0.0342] | -0.0066 |
| P5 | TF-MW-10 | non-evidence | 1373 / 77 / 19 | -0.0069 [-0.0132, -0.0008] | 0.0058 [-0.0172, 0.0289] | -0.0069 |
| P5 | TF-MW-20 | non-evidence | 1373 / 77 / 19 | -0.0066 [-0.0129, -0.0004] | 0.0089 [-0.0132, 0.0319] | -0.0066 |
| P5 | TM-DEF | non-evidence | 1373 / 77 / 19 | -0.0041 [-0.0099, 0.0015] | 0.1783 [-0.2299, 0.5751] | -0.0041 |
| P5 | TM-PACE | non-evidence | 1373 / 77 / 19 | -0.0077 [-0.0138, -0.0015] | -0.5143 [-1.8481, 0.6944] | -0.0077 |
| P5 | TX-PRIM | non-evidence | 1373 / 77 / 19 | -0.0071 [-0.0133, -0.0010] | -0.1103 [-0.3315, 0.0839] | -0.0071 |
| P6 | TF-EQ-3 | failed | 3068 / 38 / 14 | -0.0461 [-0.0620, -0.0307] | 0.0058 [-0.0141, 0.0273] | -0.0461 |
| P6 | TF-EQ-5 | failed | 3068 / 38 / 14 | -0.0479 [-0.0645, -0.0315] | 0.0060 [-0.0124, 0.0259] | -0.0479 |
| P6 | TF-EQ-10 | failed | 3068 / 38 / 14 | -0.0459 [-0.0659, -0.0263] | 0.0105 [-0.0073, 0.0279] | -0.0459 |
| P6 | TF-EQ-20 | failed | 3068 / 38 / 14 | -0.0436 [-0.0638, -0.0243] | 0.0072 [-0.0074, 0.0236] | -0.0436 |
| P6 | TF-MW-3 | non-evidence | 3068 / 38 / 14 | -0.0464 [-0.0623, -0.0309] | 0.0052 [-0.0150, 0.0271] | -0.0464 |
| P6 | TF-MW-5 | non-evidence | 3068 / 38 / 14 | -0.0480 [-0.0644, -0.0317] | 0.0055 [-0.0137, 0.0254] | -0.0480 |
| P6 | TF-MW-10 | non-evidence | 3068 / 38 / 14 | -0.0457 [-0.0649, -0.0265] | 0.0103 [-0.0082, 0.0285] | -0.0457 |
| P6 | TF-MW-20 | non-evidence | 3068 / 38 / 14 | -0.0431 [-0.0631, -0.0243] | 0.0075 [-0.0077, 0.0243] | -0.0431 |
| P6 | TM-DEF | failed | 3068 / 38 / 14 | -0.0709 [-0.1079, -0.0349] | 0.9306 [0.1666, 1.6373] | -0.0709 |
| P6 | TM-PACE | failed | 3068 / 38 / 14 | -0.0779 [-0.1036, -0.0534] | -2.2782 [-6.2455, 1.3473] | -0.0779 |
| P6 | TX-PRIM | failed | 3068 / 38 / 14 | -0.0458 [-0.0686, -0.0259] | -0.1089 [-0.3261, 0.0554] | -0.0458 |

## Join of the questions

| Pool | Coefficient | Label |
|---|---|---|
| P1 | F-EQ-3 | real-and-priced-in |
| P1 | F-EQ-5 | real |
| P1 | F-EQ-10 | real |
| P1 | F-EQ-20 | real |
| P1 | F-MW-3 | real-and-priced-in |
| P1 | F-MW-5 | real |
| P1 | F-MW-10 | real |
| P1 | F-MW-20 | real |
| P1 | M-DVP | not real |
| P1 | M-PACE | not real |
| P1 | M-RATE | not real |
| P1 | X-PRIM | not real |
| P2 | F-EQ-3 | not real |
| P2 | F-EQ-5 | real-and-priced-in |
| P2 | F-EQ-10 | real-and-priced-in |
| P2 | F-EQ-20 | real |
| P2 | F-MW-3 | real |
| P2 | F-MW-5 | real |
| P2 | F-MW-10 | real-and-priced-in |
| P2 | F-MW-20 | real-and-priced-in |
| P2 | M-DVP | real-and-priced-in |
| P2 | M-PACE | non-evidence |
| P2 | M-RATE | real-and-priced-in |
| P2 | X-PRIM | real-and-priced-in |
| P3 | F-EQ-3 | not real |
| P3 | F-EQ-5 | not real |
| P3 | F-EQ-10 | not real |
| P3 | F-EQ-20 | not real |
| P3 | F-MW-3 | real |
| P3 | F-MW-5 | real |
| P3 | F-MW-10 | real |
| P3 | F-MW-20 | real |
| P3 | M-DVP | not real |
| P3 | M-PACE | not real |
| P3 | M-RATE | not real |
| P3 | X-PRIM | real |
| P4 | TF-EQ-3 | real-and-priced-in |
| P4 | TF-EQ-5 | real-and-priced-in |
| P4 | TF-EQ-10 | real-and-priced-in |
| P4 | TF-EQ-20 | real-and-priced-in |
| P4 | TF-MW-3 | real-and-priced-in |
| P4 | TF-MW-5 | real-and-priced-in |
| P4 | TF-MW-10 | real-and-priced-in |
| P4 | TF-MW-20 | real-and-priced-in |
| P4 | TM-DEF | real-and-priced-in |
| P4 | TM-PACE | not real |
| P4 | TX-PRIM | real-and-priced-in |
| P5 | TF-EQ-3 | non-evidence |
| P5 | TF-EQ-5 | non-evidence |
| P5 | TF-EQ-10 | non-evidence |
| P5 | TF-EQ-20 | non-evidence |
| P5 | TF-MW-3 | non-evidence |
| P5 | TF-MW-5 | non-evidence |
| P5 | TF-MW-10 | non-evidence |
| P5 | TF-MW-20 | non-evidence |
| P5 | TM-DEF | non-evidence |
| P5 | TM-PACE | non-evidence |
| P5 | TX-PRIM | non-evidence |
| P6 | TF-EQ-3 | not real |
| P6 | TF-EQ-5 | real-and-priced-in |
| P6 | TF-EQ-10 | real-and-priced-in |
| P6 | TF-EQ-20 | real-and-priced-in |
| P6 | TF-MW-3 | non-evidence |
| P6 | TF-MW-5 | non-evidence |
| P6 | TF-MW-10 | non-evidence |
| P6 | TF-MW-20 | non-evidence |
| P6 | TM-DEF | real |
| P6 | TM-PACE | not real |
| P6 | TX-PRIM | real-and-priced-in |

M-DEF and SQ-3PM are **blocked-no-data** in P1–P3 and excluded from both test counts. “Real-and-priced-in” records failure to find residual evidence under the locked gate; it does not prove the market fully incorporates the effect. “Real” alone means priced evidence was unavailable or too short.

Full metrics, bootstrap intervals, effective sample sizes, p-values, model-availability counts, and per-band hit-minus-ask are in `family_a.csv`, `family_b.csv`, and `ask_bands.csv`; the registered priced-subset official-result sensitivity is in `family_a_priced_sensitivity.csv`. Training ΔLL and all frozen scales and coefficients are in `betas.json`. Missing model probabilities make that portion of the R_prod comparison identical to ask and non-evidence about a distinct blend. The 0.90–0.99 exp43 slice is blocked: its source script specifies a two-hour snapshot while the locked description specifies the final 60 minutes, so the timing cannot be reconciled here.

The separate incremental model-probability test is blocked: a matching pre-cutoff model-probability training panel was not constructed, so no train-only gamma was frozen. It is not part of either primary FDR family.

Join diagnostics: {"joined_games_by_pool": {"P1": 116, "P2": 119, "P3": 9, "P4": 121, "P5": 77, "P6": 38}, "joined_rows_by_pool": {"P1": 37614, "P2": 8229, "P3": 2558, "P4": 9600, "P5": 1373, "P6": 3068}, "prop_outcome_mismatches": 32, "prop_team_mismatches_dropped": 35}. Blank or ambiguous player identities and team mismatches are excluded without using outcomes. Source grades disagree with official-box threshold outcomes on the indicated rows; they are retained using the custodied grade, so that disagreement remains a limitation. The two matchup allowed-rate series are identical here, so M-DVP and M-RATE are dependent. NBA possessions are estimated from boxes. Entire dates are held back before feature-state updates.

**Definition limitation:** The inherited panel uses shots on goal as NHL pace and as the team-form weight, and NFL team MW uses plays rather than possessions or minutes. Those are not the locked definitions. P2 M-PACE, all P5 coefficients, and P6 TF-MW coefficients are therefore non-evidence despite the numerical diagnostics. The mismatch was detected after the freeze and outcome look; correcting the training panels and refitting now would violate the locked no-refit rule. NFL weekly player files also omit snap-only appearances with no recorded player stat, which limits coverage of its form history.

**Recommendation:** No production change and no R_prod edit. This is paper evidence only; a Family B survivor would still require independent validation before any production recommendation.

**Confidence: low.** Coverage, source timing, pooled mixed-unit outcomes, and proxy pace definitions limit the strength of the conclusions.
