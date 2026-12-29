# FBQ-501 — CoS-058 Hidden Locks (35-70c): Kalshi Automated Alt-Ladder Divergence vs Sharp Consensus Implied Curve

- Study: **FBQ-501**; generated: 2026-12-24T21:09:03; seed: 501; bootstrap B: 2000.
- Verdict: **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True).

## 1. Data & coverage

- F3 global audit: **50,254** unique binary tickers across **20** ET dates (2026-12-03..2026-12-25); settled legs **28,903** over **19** ET dates; 15+ date/23k+ leg gate=**True**.
- F3 nearest-30-min snapshot panel: tickers=45,495, settled=27,506, dates=17 (2026-12-03..2026-12-23); band 35-70 side legs=**5,460**; series settled counts={'KXNCAAMBTOTAL': 6547, 'KXNCAAMBSPREAD': 5511, 'KXNBAREB': 3629, 'KXNBAPTS': 3435, 'KXNBA3PT': 3368, 'KXNBAAST': 2540, 'KXNHLPTS': 2104, 'KXNCAAMBGAME': 372}.
- DNP exclusion: NBA rows excluded=91 (box match 1.000); NHL rows excluded=0 (box match 0.960); NCAAB totals/spreads/games have no DNP prop filter.
- Historical rows (real-vig, zero translated_main_fair): NBA alt=39,652, NFL alt=24,642, NHL alt=1,131; NCAAB historical alt-ladder B1 comparison NOT estimable (no real alt book quotes) -> CBB closing lines used to fit residual scale/df, NCAAB evaluated on F3 real Kalshi asks.
- CoS-064 guardrails: (1) zero `translated_main_fair` rows; real-vig consensus / real Kalshi asks only; ask-band 35-70c; spread<=0.05; exact ceil taker fee; DNP excluded. (2) ET `slate_date` from UTC timestamps; Nov 28-29 excluded; no UTC `[:10]` joins. (3) maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).

## 2. Models & feature groups

- `M_STU`: per-stat Student-t residual scale/df fitted on train main-line residuals, anchored at sharp/Kalshi main-line probability.
- `M_HET` (primary, t2735u creative): heteroscedastic Student-t scale exp(a+Xb), with NBA player prior sd/mean/minutes/sd-minutes/pct-minutes, NFL rolling ewm targets/carries/receiving/rushing/snap/route features, NHL prior TOI/PP/rate60 features, NCAAB rolling team_box pace/total-sd & closing spread/total.
- `M_CMP`: NB2 count survival translation anchored at main-line probability (NBA pts/reb/ast/tpm, NFL receptions, NHL points/SOG).
- `M_PLATT`: logistic blend of real-vig market probability and `M_HET` fitted on train alt rows band 35-70 (NBA/NFL/NHL).
- B1_market_close: F1/F2 = real-vig multi-book alt-line consensus `p_mkt` (fair close); F3 = real Kalshi mid side for calibration and real ask side for taker ROI.

## 3. F1/F2 OOS results vs B1_market_close (band 35-70c)

dBrier / dLogLoss > 0 means model beats B1. Full formal cells in metrics JSON.

### F1
- NBA M_STU DIV_2: n=15,094 dBrier=-0.00194 [-0.00345, -0.00037], dLogLoss=-0.00450 [-0.00780, -0.00113], hit=0.511
- NBA M_HET DIV_2: n=13,379 dBrier=0.00060 [-0.00068, 0.00195], dLogLoss=0.00119 [-0.00154, 0.00403], hit=0.508
- NBA M_CMP DIV_2: n=9,969 dBrier=0.00082 [-0.00055, 0.00233], dLogLoss=0.00169 [-0.00122, 0.00484], hit=0.517
- NBA M_PLATT DIV_2: n=4,780 dBrier=0.00205 [0.00063, 0.00345], dLogLoss=0.00417 [0.00123, 0.00708], hit=0.519
- NFL M_STU DIV_2: n=7,892 dBrier=-0.00197 [-0.00379, -0.00011], dLogLoss=-0.00412 [-0.00790, -0.00026], hit=0.509
- NFL M_HET DIV_2: n=7,006 dBrier=-0.00082 [-0.00223, 0.00074], dLogLoss=-0.00164 [-0.00451, 0.00150], hit=0.506
- NFL M_CMP DIV_2: n=538 dBrier=-0.00174 [-0.00581, 0.00280], dLogLoss=-0.00366 [-0.01232, 0.00600], hit=0.550
- NFL M_PLATT DIV_2: n=1,195 dBrier=-0.00036 [-0.00267, 0.00175], dLogLoss=-0.00069 [-0.00539, 0.00359], hit=0.515
- NHL M_STU DIV_2: n=158 dBrier=-0.00715 [-0.02301, 0.00851], dLogLoss=-0.01490 [-0.05110, 0.01940], hit=0.525
- NHL M_HET DIV_2: n=189 dBrier=-0.00495 [-0.01515, 0.00529], dLogLoss=-0.01064 [-0.03306, 0.01174], hit=0.513
- NHL M_CMP DIV_2: n=117 dBrier=-0.00444 [-0.01405, 0.00495], dLogLoss=-0.00958 [-0.03014, 0.01081], hit=0.530
- NHL M_PLATT DIV_2: n=278 dBrier=-0.00425 [-0.01271, 0.00461], dLogLoss=-0.00919 [-0.02744, 0.01036], hit=0.514
- ALL M_STU DIV_2: n=23,144 dBrier=-0.00198 [-0.00316, -0.00083], dLogLoss=-0.00444 [-0.00698, -0.00198], hit=0.510
- ALL M_HET DIV_2: n=20,574 dBrier=0.00006 [-0.00086, 0.00106], dLogLoss=0.00012 [-0.00183, 0.00218], hit=0.508
- ALL M_CMP DIV_2: n=10,624 dBrier=0.00063 [-0.00063, 0.00199], dLogLoss=0.00130 [-0.00136, 0.00414], hit=0.519
- ALL M_PLATT DIV_2: n=6,253 dBrier=0.00131 [0.00006, 0.00248], dLogLoss=0.00265 [0.00002, 0.00508], hit=0.518

### F2
- NBA M_STU DIV_2: n=21,715 dBrier=-0.00167 [-0.00298, -0.00036], dLogLoss=-0.00405 [-0.00700, -0.00111], hit=0.553
- NBA M_HET DIV_2: n=18,488 dBrier=0.00087 [-0.00007, 0.00181], dLogLoss=0.00190 [-0.00010, 0.00397], hit=0.550
- NBA M_CMP DIV_2: n=12,824 dBrier=0.00015 [-0.00087, 0.00116], dLogLoss=0.00025 [-0.00193, 0.00241], hit=0.560
- NBA M_PLATT DIV_2: n=6,545 dBrier=0.00178 [0.00058, 0.00298], dLogLoss=0.00381 [0.00131, 0.00631], hit=0.538
- NFL M_STU DIV_2: n=9,762 dBrier=-0.00095 [-0.00243, 0.00046], dLogLoss=-0.00201 [-0.00504, 0.00085], hit=0.501
- NFL M_HET DIV_2: n=8,882 dBrier=-0.00010 [-0.00149, 0.00118], dLogLoss=-0.00018 [-0.00304, 0.00248], hit=0.502
- NFL M_CMP DIV_2: n=486 dBrier=-0.00540 [-0.01120, 0.00002], dLogLoss=-0.01090 [-0.02373, 0.00105], hit=0.523
- NFL M_PLATT DIV_2: n=858 dBrier=0.00214 [-0.00044, 0.00466], dLogLoss=0.00441 [-0.00089, 0.00960], hit=0.507
- NHL M_STU DIV_2: n=218 dBrier=0.00727 [-0.00261, 0.01702], dLogLoss=0.01629 [-0.00645, 0.03836], hit=0.532
- NHL M_HET DIV_2: n=228 dBrier=0.01280 [0.00654, 0.01913], dLogLoss=0.02852 [0.01432, 0.04259], hit=0.531
- NHL M_CMP DIV_2: n=105 dBrier=0.01404 [0.00758, 0.02030], dLogLoss=0.02983 [0.01608, 0.04312], hit=0.505
- NHL M_PLATT DIV_2: n=187 dBrier=0.01115 [0.00674, 0.01543], dLogLoss=0.02412 [0.01438, 0.03339], hit=0.540
- ALL M_STU DIV_2: n=31,695 dBrier=-0.00139 [-0.00236, -0.00037], dLogLoss=-0.00329 [-0.00542, -0.00108], hit=0.537
- ALL M_HET DIV_2: n=27,598 dBrier=0.00066 [-0.00012, 0.00142], dLogLoss=0.00145 [-0.00019, 0.00307], hit=0.535
- ALL M_CMP DIV_2: n=13,415 dBrier=0.00005 [-0.00097, 0.00108], dLogLoss=0.00007 [-0.00211, 0.00225], hit=0.558
- ALL M_PLATT DIV_2: n=7,590 dBrier=0.00205 [0.00102, 0.00316], dLogLoss=0.00438 [0.00222, 0.00671], hit=0.534

Passing F1/F2 cells (both Brier and log-loss, clustered 95% CI > 0, BH q<=0.05):
- M_PLATT | NBA | BAND_ALL | F1_dBrier: est=0.000629, q_gid=0.0429, n=19551
- M_PLATT | NBA | BAND_ALL | F1_dLogLoss: est=0.001286, q_gid=0.0429, n=19551
- M_PLATT | NBA | BAND_ALL | F2_dBrier: est=0.000539, q_gid=0.0429, n=28923
- M_PLATT | NBA | BAND_ALL | F2_dLogLoss: est=0.001151, q_gid=0.0429, n=28923

## 4. F3 Dec-2026 real Kalshi asks (15+ ET dates)

| Model | Group | Arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | dBrier vs B1 mid | dBrier CI(gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|
| M_STU | ALL | EDGE_2 | 697 | 17 | 0.631 | 0.653 | -0.0617 | [-0.1152, -0.0075] | -0.00495 | [-0.01053, 0.00009] |
| M_STU | NBA | EDGE_2 | 439 | 16 | 0.674 | 0.678 | -0.0341 | [-0.0943, 0.0263] | -0.00413 | [-0.01177, 0.00275] |
| M_STU | NCAAB | EDGE_2 | 229 | 17 | 0.550 | 0.599 | -0.1115 | [-0.2292, -0.0017] | -0.00321 | [-0.00887, 0.00227] |
| M_STU | NHL | EDGE_2 | 29 | 12 | 0.621 | 0.693 | -0.1292 | [-0.3714, 0.1127] | -0.03118 | [-0.07672, 0.01249] |
| M_HET | ALL | EDGE_2 | 522 | 17 | 0.602 | 0.644 | -0.0935 | [-0.1627, -0.0238] | -0.00470 | [-0.00928, -0.00038] |
| M_HET | ALL | EDGE_5 | 93 | 16 | 0.624 | 0.666 | -0.0903 | [-0.2339, 0.0619] | -0.01122 | [-0.02808, 0.00576] |
| M_HET | ALL | DIV_2 | 745 | 17 | 0.601 | 0.631 | -0.0758 | [-0.1356, -0.0181] | -0.00334 | [-0.00675, -0.00013] |
| M_HET | ALL | DIV_5 | 148 | 17 | 0.689 | 0.664 | 0.0072 | [-0.1207, 0.1249] | -0.00250 | [-0.01459, 0.00883] |
| M_HET | ALL | BAND_ALL | 5,460 | 17 | 0.541 | 0.546 | -0.0446 | [-0.0543, -0.0348] | -0.00060 | [-0.00141, 0.00014] |
| M_HET | NBA | EDGE_2 | 295 | 16 | 0.651 | 0.679 | -0.0687 | [-0.1582, 0.0114] | -0.00486 | [-0.01165, 0.00123] |
| M_HET | NBA | EDGE_5 | 72 | 15 | 0.611 | 0.683 | -0.1303 | [-0.2891, 0.0242] | -0.01675 | [-0.03545, 0.00202] |
| M_HET | NBA | DIV_2 | 376 | 16 | 0.652 | 0.675 | -0.0627 | [-0.1390, 0.0056] | -0.00389 | [-0.00884, 0.00117] |
| M_HET | NBA | DIV_5 | 112 | 15 | 0.696 | 0.681 | -0.0060 | [-0.1423, 0.1317] | -0.00517 | [-0.01844, 0.00909] |
| M_HET | NBA | BAND_ALL | 1,982 | 16 | 0.553 | 0.562 | -0.0495 | [-0.0687, -0.0311] | -0.00064 | [-0.00197, 0.00065] |
| M_HET | NCAAB | EDGE_2 | 215 | 17 | 0.526 | 0.592 | -0.1418 | [-0.2723, -0.0173] | -0.00455 | [-0.01060, 0.00151] |
| M_HET | NCAAB | EDGE_5 | 17 | 11 | 0.647 | 0.588 | 0.0638 | [-0.3379, 0.4894] | 0.01436 | [-0.02241, 0.04917] |
| M_HET | NCAAB | DIV_2 | 356 | 17 | 0.542 | 0.581 | -0.0985 | [-0.1998, 0.0072] | -0.00281 | [-0.00724, 0.00155] |
| M_HET | NCAAB | DIV_5 | 31 | 14 | 0.645 | 0.601 | 0.0384 | [-0.2738, 0.3355] | 0.00845 | [-0.01629, 0.03047] |
| M_HET | NCAAB | BAND_ALL | 3,075 | 17 | 0.531 | 0.533 | -0.0399 | [-0.0513, -0.0279] | -0.00073 | [-0.00180, 0.00036] |
| M_HET | NHL | EDGE_2 | 12 | 9 | 0.750 | 0.691 | 0.0551 | [-0.2966, 0.3970] | -0.00327 | [-0.05591, 0.03534] |
| M_HET | NHL | EDGE_5 | 4 | 4 | 0.750 | 0.688 | 0.0601 | - | -0.02056 | [-0.17495, 0.06727] |
| M_HET | NHL | DIV_2 | 13 | 10 | 0.769 | 0.692 | 0.0811 | [-0.2424, 0.3030] | -0.00179 | [-0.05561, 0.03317] |
| M_HET | NHL | DIV_5 | 5 | 5 | 0.800 | 0.688 | 0.1299 | [-0.4351, 0.4205] | -0.01050 | [-0.13401, 0.06157] |
| M_HET | NHL | BAND_ALL | 403 | 14 | 0.553 | 0.565 | -0.0548 | [-0.0991, -0.0142] | 0.00055 | [-0.00140, 0.00205] |
| M_CMP | ALL | EDGE_2 | 81 | 15 | 0.407 | 0.427 | -0.0884 | [-0.3223, 0.1701] | -0.00320 | [-0.01557, 0.00981] |
| M_CMP | NBA | EDGE_2 | 81 | 15 | 0.407 | 0.427 | -0.0884 | [-0.3223, 0.1701] | -0.00320 | [-0.01557, 0.00981] |
| M_PLATT | ALL | EDGE_2 | 190 | 16 | 0.700 | 0.682 | -0.0023 | [-0.0942, 0.0847] | -0.00104 | [-0.00710, 0.00449] |
| M_PLATT | NBA | EDGE_2 | 141 | 16 | 0.681 | 0.678 | -0.0251 | [-0.1333, 0.0725] | -0.00213 | [-0.00852, 0.00397] |
| M_PLATT | NHL | EDGE_2 | 49 | 12 | 0.755 | 0.691 | 0.0620 | [-0.0999, 0.2066] | 0.00209 | [-0.01224, 0.01336] |

F3 taker ROI top formal cells (no cell passes clustered CI>0 and BH q<=0.05):
- M_STU|F3|35_70|NBA_AST|EDGE_2|taker_roi_ceil: n=60, est=0.1151, CI_gid=[-0.037018, 0.2531], CI_date=[-0.0172, 0.248779], q_bh_gid=0.4180, q_bh_date=0.3640
- M_STU|F3|35_70|NBA_AST|DIV_2|taker_roi_ceil: n=60, est=0.1151, CI_gid=[-0.037018, 0.2531], CI_date=[-0.0172, 0.248779], q_bh_gid=0.4180, q_bh_date=0.3640
- M_STU|F3|35_70|NBA_AST|EDGE_3|taker_roi_ceil: n=60, est=0.1151, CI_gid=[-0.037018, 0.2531], CI_date=[-0.0172, 0.248779], q_bh_gid=0.4180, q_bh_date=0.3640
- M_STU|F3|35_70|NBA_AST|DIV_3|taker_roi_ceil: n=60, est=0.1151, CI_gid=[-0.037018, 0.2531], CI_date=[-0.0172, 0.248779], q_bh_gid=0.4180, q_bh_date=0.3640
- M_STU|F3|35_70|NBA_AST|EDGE_4|taker_roi_ceil: n=60, est=0.1151, CI_gid=[-0.037018, 0.2531], CI_date=[-0.0172, 0.248779], q_bh_gid=0.4180, q_bh_date=0.3640

## 5. Fill-conditional maker simulation (shadow_sim.parquet — diagnostic)

- Source `fbq404_work/shadow_sim.parquet`; rows=9989; dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21); too_short_15d=**True**; band rows=2246.
- Fill rule: strict `min_side_ask_pretip <= L`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; fill-conditional E[y|fill] and adverse selection priced. Maker ROI/AS claims on <15 dates are diagnostic only.

| Model | Group | Arm | Posting | n | n_fill | fill rate | y_all | y_fill | AS vs all | maker ROI fill | ROI CI(gid) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| M_HET | ALL | EDGE_2 | bid | 195 | 23 | 0.118 | 0.605 | 0.696 | 0.0905 | 0.0760 | [-0.2265, 0.3298] |
| M_HET | ALL | EDGE_2 | bid1c | 195 | 34 | 0.174 | 0.605 | 0.676 | 0.0713 | 0.0398 | [-0.2212, 0.2587] |
| M_HET | ALL | EDGE_5 | bid | 29 | 2 | 0.069 | 0.655 | 1.000 | 0.3448 | 0.4388 | - |
| M_HET | ALL | EDGE_5 | bid1c | 29 | 4 | 0.138 | 0.655 | 0.500 | -0.1552 | -0.2537 | - |
| M_HET | ALL | DIV_2 | bid | 285 | 29 | 0.102 | 0.582 | 0.690 | 0.1072 | 0.0870 | [-0.1865, 0.3423] |
| M_HET | ALL | DIV_2 | bid1c | 285 | 54 | 0.189 | 0.582 | 0.648 | 0.0657 | 0.0349 | [-0.1859, 0.2504] |
| M_HET | ALL | DIV_5 | bid | 49 | 2 | 0.041 | 0.714 | 1.000 | 0.2857 | 0.4388 | - |
| M_HET | ALL | DIV_5 | bid1c | 49 | 7 | 0.143 | 0.714 | 0.714 | 0.0000 | 0.0799 | [-0.3802, 0.5217] |
| M_HET | NBA | EDGE_2 | bid | 78 | 12 | 0.154 | 0.667 | 0.833 | 0.1667 | 0.2285 | [-0.1085, 0.4870] |
| M_HET | NBA | EDGE_2 | bid1c | 78 | 18 | 0.231 | 0.667 | 0.833 | 0.1667 | 0.2245 | [-0.0310, 0.4679] |
| M_HET | NBA | EDGE_5 | bid | 21 | 2 | 0.095 | 0.619 | 1.000 | 0.3810 | 0.4388 | - |
| M_HET | NBA | EDGE_5 | bid1c | 21 | 3 | 0.143 | 0.619 | 0.667 | 0.0476 | -0.0385 | - |
| M_HET | NBA | DIV_2 | bid | 99 | 14 | 0.141 | 0.646 | 0.714 | 0.0678 | 0.0582 | [-0.3188, 0.3683] |
| M_HET | NBA | DIV_2 | bid1c | 99 | 24 | 0.242 | 0.646 | 0.708 | 0.0619 | 0.0436 | [-0.2313, 0.3001] |
| M_HET | NBA | DIV_5 | bid | 31 | 2 | 0.065 | 0.742 | 1.000 | 0.2581 | 0.4388 | - |
| M_HET | NBA | DIV_5 | bid1c | 31 | 5 | 0.161 | 0.742 | 0.800 | 0.0581 | 0.1561 | [-0.4203, 0.4536] |
| M_HET | NCAAB | EDGE_2 | bid | 112 | 9 | 0.080 | 0.562 | 0.556 | -0.0069 | -0.0654 | [-0.6024, 0.4236] |
| M_HET | NCAAB | EDGE_2 | bid1c | 112 | 14 | 0.125 | 0.562 | 0.500 | -0.0625 | -0.1755 | [-0.5931, 0.2691] |
| M_HET | NCAAB | EDGE_5 | bid | 8 | 0 | 0.000 | 0.750 | - | - | - | - |
| M_HET | NCAAB | EDGE_5 | bid1c | 8 | 1 | 0.125 | 0.750 | 0.000 | -0.7500 | -1.0000 | - |
| M_HET | NCAAB | DIV_2 | bid | 181 | 13 | 0.072 | 0.547 | 0.692 | 0.1453 | 0.1889 | [-0.2827, 0.5982] |
| M_HET | NCAAB | DIV_2 | bid1c | 181 | 28 | 0.155 | 0.547 | 0.607 | 0.0602 | 0.0526 | [-0.2885, 0.4022] |
| M_HET | NCAAB | DIV_5 | bid | 17 | 0 | 0.000 | 0.647 | - | - | - | - |
| M_HET | NCAAB | DIV_5 | bid1c | 17 | 2 | 0.118 | 0.647 | 0.500 | -0.1471 | -0.1453 | - |
| M_HET | NHL | EDGE_2 | bid | 5 | 2 | 0.400 | 0.600 | 0.500 | -0.1000 | -0.2754 | - |
| M_HET | NHL | EDGE_2 | bid1c | 5 | 2 | 0.400 | 0.600 | 0.500 | -0.1000 | -0.2754 | - |
| M_HET | NHL | DIV_2 | bid | 5 | 2 | 0.400 | 0.600 | 0.500 | -0.1000 | -0.2754 | - |
| M_HET | NHL | DIV_2 | bid1c | 5 | 2 | 0.400 | 0.600 | 0.500 | -0.1000 | -0.2754 | - |
| M_HET | NHL | DIV_5 | bid | 1 | 0 | 0.000 | 1.000 | - | - | - | - |
| M_HET | NHL | DIV_5 | bid1c | 1 | 0 | 0.000 | 1.000 | - | - | - | - |
| M_STU | ALL | EDGE_2 | bid | 245 | 31 | 0.127 | 0.620 | 0.645 | 0.0248 | -0.0258 | [-0.2990, 0.2487] |
| M_STU | ALL | EDGE_2 | bid1c | 245 | 48 | 0.196 | 0.620 | 0.667 | 0.0463 | 0.0066 | [-0.2107, 0.1984] |
| M_STU | ALL | EDGE_5 | bid | 98 | 18 | 0.184 | 0.663 | 0.722 | 0.0590 | 0.0664 | [-0.2593, 0.3373] |
| M_STU | ALL | EDGE_5 | bid1c | 98 | 27 | 0.276 | 0.663 | 0.741 | 0.0775 | 0.0983 | [-0.1485, 0.3158] |
| M_STU | ALL | DIV_2 | bid | 310 | 37 | 0.119 | 0.577 | 0.649 | 0.0712 | 0.0067 | [-0.2688, 0.2597] |
| M_STU | ALL | DIV_2 | bid1c | 310 | 63 | 0.203 | 0.577 | 0.635 | 0.0575 | -0.0022 | [-0.2061, 0.2057] |
| M_STU | ALL | DIV_5 | bid | 124 | 23 | 0.185 | 0.661 | 0.696 | 0.0344 | 0.0256 | [-0.2933, 0.3023] |
| M_STU | ALL | DIV_5 | bid1c | 124 | 35 | 0.282 | 0.661 | 0.714 | 0.0530 | 0.0625 | [-0.1654, 0.2827] |
| M_STU | NBA | EDGE_2 | bid | 120 | 23 | 0.192 | 0.667 | 0.652 | -0.0145 | -0.0341 | [-0.3499, 0.2830] |
| M_STU | NBA | EDGE_2 | bid1c | 120 | 34 | 0.283 | 0.667 | 0.706 | 0.0392 | 0.0430 | [-0.1850, 0.2693] |
| M_STU | NBA | EDGE_5 | bid | 79 | 15 | 0.190 | 0.671 | 0.733 | 0.0624 | 0.0880 | [-0.2608, 0.4032] |
| M_STU | NBA | EDGE_5 | bid1c | 79 | 23 | 0.291 | 0.671 | 0.783 | 0.1117 | 0.1590 | [-0.0770, 0.3847] |
| M_STU | NBA | DIV_2 | bid | 126 | 23 | 0.183 | 0.651 | 0.652 | 0.0014 | -0.0341 | [-0.3499, 0.2830] |
| M_STU | NBA | DIV_2 | bid1c | 126 | 37 | 0.294 | 0.651 | 0.676 | 0.0249 | -0.0032 | [-0.2460, 0.2280] |
| M_STU | NBA | DIV_5 | bid | 98 | 20 | 0.204 | 0.673 | 0.700 | 0.0265 | 0.0355 | [-0.3017, 0.3488] |
| M_STU | NBA | DIV_5 | bid1c | 98 | 30 | 0.306 | 0.673 | 0.733 | 0.0599 | 0.0848 | [-0.1788, 0.3185] |
| M_STU | NCAAB | EDGE_2 | bid | 115 | 5 | 0.043 | 0.574 | 0.600 | 0.0261 | 0.0274 | [-0.6516, 0.5974] |
| M_STU | NCAAB | EDGE_2 | bid1c | 115 | 11 | 0.096 | 0.574 | 0.545 | -0.0285 | -0.1045 | [-0.5575, 0.3256] |
| M_STU | NCAAB | EDGE_5 | bid | 9 | 0 | 0.000 | 0.667 | - | - | - | - |
| M_STU | NCAAB | EDGE_5 | bid1c | 9 | 1 | 0.111 | 0.667 | 0.000 | -0.6667 | -1.0000 | - |
| M_STU | NCAAB | DIV_2 | bid | 174 | 11 | 0.063 | 0.523 | 0.636 | 0.1134 | 0.1236 | [-0.3711, 0.6188] |
| M_STU | NCAAB | DIV_2 | bid1c | 174 | 23 | 0.132 | 0.523 | 0.565 | 0.0422 | 0.0054 | [-0.3916, 0.4243] |
| M_STU | NCAAB | DIV_5 | bid | 16 | 0 | 0.000 | 0.625 | - | - | - | - |
| M_STU | NCAAB | DIV_5 | bid1c | 16 | 2 | 0.125 | 0.625 | 0.500 | -0.1250 | -0.1453 | - |
| M_STU | NHL | EDGE_2 | bid | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |
| M_STU | NHL | EDGE_2 | bid1c | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |
| M_STU | NHL | EDGE_5 | bid | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |
| M_STU | NHL | EDGE_5 | bid1c | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |
| M_STU | NHL | DIV_2 | bid | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |
| M_STU | NHL | DIV_2 | bid1c | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |
| M_STU | NHL | DIV_5 | bid | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |
| M_STU | NHL | DIV_5 | bid1c | 10 | 3 | 0.300 | 0.600 | 0.667 | 0.0667 | -0.0385 | - |

## 6. Formal multiplicity & gates

- Formal tests: **1222** cells; BH and Holm applied across all formal cells (gid and ET-date clusters, B=2000).
- Hist F1/F2 cells beating B1 on both Brier and log-loss after BH q<=0.05: **1**.
- F3 taker ROI cells passing (clustered 95% CI >0, BH q<=0.05, 15+ dates): **0**.
- Maker AS reduction hits diagnostic (<15 ET dates): **0**; 15+ date hits: **0**.
- **EDGE gate -> FAIL**: needs F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3; edge_hits=0; F3 coverage gate=True.
- **DEPLOYABLE FIX gate -> PASS**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss (or fill-conditional AS reduction) with BH q<=0.05; deployable_hits=1.

## 7. Frozen evaluator + blind recompute (primary F3 rows)

- Frozen evaluator: rows=5460, dates=17; metrics={'n': 5460.0, 'n_priced': 5460.0, 'hit_rate': 0.540842, 'roi_pre_fee': -0.013032, 'roi_post_fee': -0.048791, 'p_value_roi_post_fee_le0': 1.0, 'brier_model': 0.232548, 'brier_market': 0.231957, 'brier_skill_vs_market': -0.002547, 'log_loss': 0.657754}; error=None.
- Blind recompute: {'result': 'PROMOTE_OK', 'tol': 0.01, 'n_recomputed': 5460, 'split': {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-23)']}, 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 5460.0, 'claimed': 5460.0, 'units': 'count', 'recomputed': 5460, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'hit_rate', 'metric': 'hit_rate', 'claimed_raw': 0.540842, 'claimed': 0.540842, 'units': 'fraction', 'recomputed': 0.5408424908424908, 'diff': 4.908424907634767e-07, 'status': 'MATCH'}, {'claim_path': 'roi_post_fee', 'metric': 'roi_post_fee', 'claimed_raw': -0.048791, 'claimed': -0.048791, 'units': 'fraction', 'recomputed': -0.048791312435149184, 'diff': -3.1243514918288806e-07, 'status': 'MATCH'}, {'claim_path': 'brier_model', 'metric': 'brier_model', 'claimed_raw': 0.232548, 'claimed': 0.232548, 'units': 'fraction', 'recomputed': 0.2325482838805464, 'diff': 2.838805464033811e-07, 'status': 'MATCH'}], 'blocks': [], 'notes': ["split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"]}.

## 8. Limitations & disclosures

- NCAAB F1/F2 historical alt-ladder B1_market_close comparison is not estimable: `ncaab_legs.parquet` has only Nov (NOV) and synthetic `oos_synthetic_alts`, and no real alt book quotes. CBB closing lines (DraftKings priority close, only available book) fit residual scale; NCAAB is tested on F3 real Kalshi asks with CBB closing sharp anchor where matched (fallback Kalshi main rung disclosed).
- F3 sharp NBA/NHL consensus is absent from `odds_hist.db` after Apr/Oct 2026 (NFL ends Jan 2026); NBA/NHL props are anchored to the Kalshi main rung (mid closest 0.5) as a disclosed proxy. NCAAB total/spread/game use CBB closing lines when matched/available, otherwise fallback Kalshi main-rung anchor (disclosed in anchor_type).
- F3 results coverage exists only for 8 series (NBA props, NCAAB total/spread/game, NHL points); no NFL settled results and no NBA/NHL totals/spreads/game results -> not fabricated.
- Maker simulation uses `fbq404_work/shadow_sim.parquet` covering 10 ET dates (<15), so maker ROI/AS claims are diagnostic only; F3 taker ROI uses the full 17 ET-date Dec-2026 panel.
- `translated_main_fair` rows used: 0; raw `shadow_quotes.db` not opened; only read-only `odds_hist.db` URI; no live wiring/bets/APIs/secrets.
