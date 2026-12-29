# FBQ-390 — Copula Tail-Dependence Audit Across 4 Correlation Buckets vs Empirical Kalshi RFQ Pricing

**Verdict: NO EDGE**  (DEPLOYABLE FIX=False, EDGE=False)
Generated 2026-12-24T02:05:26.026073+00:00. Research only; no DB opened, no live daemons, no bets, no push.

## 1. Pre-registered design and gates
- F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; strict zero gid/date overlap asserted; Nov 28-29 excluded globally.
- Buckets: B1 same-player cross-stat (YES/YES, NO/NO, YES/NO); B2 same-team teammates (YES/YES, NO/NO, YES/NO); B3 opponent/same-game pace (YES/YES, NO/NO; NCAAB game-level cross-market same side); B4 cross-game same-date (YES/YES, NO/NO, YES/NO; subcategory same-sport vs cross-sport).
- Models anchored to closing market marginals: Independence, Gaussian, Student-t (df in {3,5,10}, chosen on train LL), Clayton, Gumbel. Triple models use composite pairwise likelihood + trivariate CDF.
- Loss-gate family: 4 buckets x 3 non-Gaussian models x 2 folds x 2 leg sizes = 48 hypotheses; composite p = max over 8 components (2 metrics x 2 baselines x 2 cluster types); B=2000; BH and Holm over this family.
- DEPLOYABLE FIX requires non-Gaussian copula strictly beating BOTH Independence and Gaussian on OOS joint log-loss AND joint Brier in >=1 bucket across BOTH F1 and F2 (game- and date-clustered 95% CI < 0, BH q <= 0.05).
- EDGE requires DEPLOYABLE FIX plus >=1 (bucket x direction) strictly positive post-fee, post-empirical-RFQ-haircut ROI in BOTH F1 and F2 (clustered 95% CI > 0, BH q <= 0.05). Trade rule: buy combo when model p_joint > RFQ price q + exact taker ceil fee, min 30 trades per fold; maker fee reported as sensitivity.

## 2. Data and RFQ haircut audit
- Historical legs raw=949971; main-line alt_dist=0 rows=264762; valid after price/hit/date filters=261868; excluded Nov28-29 rows=2894; unique gids=13466, dates=584 (2023-09-07..2026-04-16).
- By sport: {'NBA': 146292, 'NCAAB': 67332, 'NFL': 32598, 'NHL': 15646}; team missing: NBA=0, NFL=0, NHL=0, NCAAB=67332.
- Pair bucket counts: {'B1|NO/NO': 117135, 'B1|YES/NO': 234270, 'B1|YES/YES': 117135, 'B2|NO/NO': 42778, 'B2|YES/NO': 84800, 'B2|YES/YES': 42178, 'B3|NO/NO': 86620, 'B3|YES/YES': 86230, 'B4|NO/NO': 14930, 'B4|YES/NO': 29626, 'B4|YES/YES': 15070}; triple bucket counts: {'B1|MIX': 15166, 'B1|NO': 2579, 'B1|YES': 2490, 'B2|MIX': 6322, 'B2|NO': 1053, 'B2|YES': 1099, 'B3|NO': 13142, 'B3|YES': 13120, 'B4|MIX': 4397, 'B4|NO': 735, 'B4|YES': 703}.
- Overlap checks: {'F1': {'gid_overlap_train_test': 0, 'date_overlap_train_test': 0}, 'F2': {'gid_overlap_train_test': 0, 'date_overlap_train_test': 0}}.
- RFQ combos JSONL lines=1691; priced fills with >=2 legs and finite H=261; overall H median=0.6208921080117098. H = prod(leg side ask)/combo fill price; combo-level unique observation per bucket x direction (primary), q25 stress, pair-weighted count reported.

| Bucket | Direction | n unique combos | n pair-weighted | H median | H q25 | H q75 | pair-weighted median |
|---|---|---:|---:|---:|---:|---:|---:|
| B1 | YES/YES | 55 | 310 | 0.5455 | 0.2559 | 0.7546 | 0.5024 |
| B1 | NO/NO | 38 | 248 | 0.5282 | 0.2479 | 0.7028 | 0.2701 |
| B1 | YES/NO | 25 | 157 | 0.3699 | 0.1474 | 0.5088 | 0.2507 |
| B2 | YES/YES | 148 | 1981 | 0.5944 | 0.3615 | 0.8112 | 0.523 |
| B2 | NO/NO | 186 | 5082 | 0.5536 | 0.3685 | 0.7477 | 0.299 |
| B2 | YES/NO | 116 | 2266 | 0.5354 | 0.2575 | 0.7382 | 0.4989 |
| B3 | YES/YES | 163 | 3302 | 0.5955 | 0.3710 | 0.8501 | 0.5805 |
| B3 | NO/NO | 189 | 8590 | 0.5536 | 0.3699 | 0.7547 | 0.2 |
| B4 | YES/YES | 186 | 30194 | 0.6171 | 0.4216 | 0.8489 | 0.6209 |
| B4 | NO/NO | 218 | 94635 | 0.5913 | 0.4018 | 0.7977 | 0.4648 |
| B4 | YES/NO | 173 | 48099 | 0.5955 | 0.4067 | 0.8256 | 0.5024 |

## 3. OOS bucket-level loss gate results
No non-Gaussian copula passes the DEPLOYABLE FIX gate in both folds.

| Legs | Bucket | Fold | Model | n_test | ΔBrier vs Gauss | ΔLL vs Gauss | ΔBrier vs Indep | ΔLL vs Indep | beats_all_CI | p_comp | BH q | Holm q |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 2 | B1 | F1 | clayton | 162488 | 0.000943 | 0.002785 | -0.000833 | -0.002127 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B1 | F1 | gumbel | 162488 | 0.000910 | 0.002704 | -0.000867 | -0.002208 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B1 | F1 | student_t | 162488 | -0.000006 | -0.000013 | -0.001782 | -0.004926 | True | 0.00400 | 0.04798 | 0.17991 |
| 2 | B1 | F2 | clayton | 152728 | 0.001151 | 0.003343 | -0.001064 | -0.002705 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B1 | F2 | gumbel | 152728 | 0.001113 | 0.003237 | -0.001102 | -0.002810 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B1 | F2 | student_t | 152728 | -0.000002 | -0.000007 | -0.002217 | -0.006055 | False | 0.02849 | 0.27346 | 1.00000 |
| 2 | B2 | F1 | clayton | 57392 | -0.000013 | -0.000033 | 0.000003 | 0.000010 | False | 0.79560 | 1.00000 | 1.00000 |
| 2 | B2 | F1 | gumbel | 57392 | -0.000016 | -0.000041 | 0.000000 | 0.000002 | False | 0.56322 | 1.00000 | 1.00000 |
| 2 | B2 | F1 | student_t | 57392 | -0.000001 | -0.000004 | 0.000014 | 0.000039 | False | 0.96952 | 1.00000 | 1.00000 |
| 2 | B2 | F2 | clayton | 56620 | -0.000043 | -0.000108 | 0.000001 | 0.000008 | False | 0.75762 | 1.00000 | 1.00000 |
| 2 | B2 | F2 | gumbel | 56620 | -0.000043 | -0.000112 | 0.000001 | 0.000005 | False | 0.82109 | 1.00000 | 1.00000 |
| 2 | B2 | F2 | student_t | 56620 | -0.000003 | -0.000008 | 0.000041 | 0.000108 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B3 | F1 | clayton | 69522 | -0.000008 | -0.000021 | -0.000034 | -0.000082 | True | 0.00200 | 0.03198 | 0.09195 |
| 2 | B3 | F1 | gumbel | 69522 | 0.000005 | 0.000013 | -0.000021 | -0.000048 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B3 | F1 | student_t | 69522 | 0.000000 | 0.000003 | -0.000026 | -0.000058 | False | 0.72164 | 1.00000 | 1.00000 |
| 2 | B3 | F2 | clayton | 68428 | 0.000000 | -0.000002 | -0.000144 | -0.000382 | False | 0.55222 | 1.00000 | 1.00000 |
| 2 | B3 | F2 | gumbel | 68428 | -0.000000 | 0.000005 | -0.000144 | -0.000376 | False | 0.68316 | 1.00000 | 1.00000 |
| 2 | B3 | F2 | student_t | 68428 | 0.000005 | 0.000017 | -0.000139 | -0.000363 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B4 | F1 | clayton | 21910 | -0.000004 | -0.000012 | -0.000003 | 0.000001 | False | 0.51624 | 1.00000 | 1.00000 |
| 2 | B4 | F1 | gumbel | 21910 | 0.000002 | 0.000006 | 0.000002 | 0.000019 | False | 0.98001 | 1.00000 | 1.00000 |
| 2 | B4 | F1 | student_t | 21910 | 0.000003 | 0.000028 | 0.000004 | 0.000041 | False | 0.99700 | 1.00000 | 1.00000 |
| 2 | B4 | F2 | clayton | 21706 | 0.000001 | 0.000003 | 0.000024 | 0.000086 | False | 0.92804 | 1.00000 | 1.00000 |
| 2 | B4 | F2 | gumbel | 21706 | 0.000006 | 0.000019 | 0.000029 | 0.000102 | False | 1.00000 | 1.00000 | 1.00000 |
| 2 | B4 | F2 | student_t | 21706 | 0.000002 | 0.000007 | 0.000025 | 0.000090 | False | 0.94453 | 1.00000 | 1.00000 |
| 3 | B1 | F1 | clayton | 6941 | 0.000310 | 0.001844 | -0.000565 | -0.002591 | False | 0.98501 | 1.00000 | 1.00000 |
| 3 | B1 | F1 | gumbel | 6941 | 0.000284 | 0.001659 | -0.000592 | -0.002776 | False | 0.97701 | 1.00000 | 1.00000 |
| 3 | B1 | F1 | student_t | 6941 | 0.000002 | 0.000016 | -0.000874 | -0.004420 | False | 0.82159 | 1.00000 | 1.00000 |
| 3 | B1 | F2 | clayton | 6579 | 0.000169 | 0.000901 | -0.000594 | -0.002491 | False | 0.86707 | 1.00000 | 1.00000 |
| 3 | B1 | F2 | gumbel | 6579 | 0.000181 | 0.000885 | -0.000581 | -0.002508 | False | 0.87456 | 1.00000 | 1.00000 |
| 3 | B1 | F2 | student_t | 6579 | -0.000003 | -0.000008 | -0.000765 | -0.003401 | False | 0.35032 | 1.00000 | 1.00000 |
| 3 | B2 | F1 | clayton | 2860 | -0.000034 | -0.000142 | 0.000008 | 0.000013 | False | 0.62519 | 1.00000 | 1.00000 |
| 3 | B2 | F1 | gumbel | 2860 | -0.000018 | -0.000088 | 0.000023 | 0.000067 | False | 0.80260 | 1.00000 | 1.00000 |
| 3 | B2 | F1 | student_t | 2860 | 0.000009 | 0.000037 | 0.000050 | 0.000192 | False | 0.98951 | 1.00000 | 1.00000 |
| 3 | B2 | F2 | clayton | 2830 | -0.000018 | -0.000082 | -0.000004 | -0.000038 | False | 0.46077 | 1.00000 | 1.00000 |
| 3 | B2 | F2 | gumbel | 2830 | -0.000027 | -0.000120 | -0.000012 | -0.000076 | False | 0.38331 | 1.00000 | 1.00000 |
| 3 | B2 | F2 | student_t | 2830 | -0.000003 | -0.000005 | 0.000011 | 0.000039 | False | 0.66167 | 1.00000 | 1.00000 |
| 3 | B3 | F1 | clayton | 12582 | -0.000239 | -0.001004 | -0.000108 | -0.000481 | True | 0.00050 | 0.01199 | 0.02399 |
| 3 | B3 | F1 | gumbel | 12582 | -0.000165 | -0.000690 | -0.000034 | -0.000167 | True | 0.00050 | 0.01199 | 0.02399 |
| 3 | B3 | F1 | student_t | 12582 | 0.000002 | 0.000025 | 0.000133 | 0.000547 | False | 1.00000 | 1.00000 | 1.00000 |
| 3 | B3 | F2 | clayton | 12284 | 0.000028 | 0.000066 | -0.000952 | -0.004655 | False | 0.99450 | 1.00000 | 1.00000 |
| 3 | B3 | F2 | gumbel | 12284 | -0.000057 | -0.000196 | -0.001036 | -0.004917 | False | 0.09595 | 0.76762 | 1.00000 |
| 3 | B3 | F2 | student_t | 12284 | -0.000005 | 0.000001 | -0.000984 | -0.004720 | False | 0.60420 | 1.00000 | 1.00000 |
| 3 | B4 | F1 | clayton | 2316 | 0.000200 | 0.000405 | 0.000071 | 0.000293 | False | 0.97901 | 1.00000 | 1.00000 |
| 3 | B4 | F1 | gumbel | 2316 | 0.000147 | 0.000216 | 0.000019 | 0.000104 | False | 0.92304 | 1.00000 | 1.00000 |
| 3 | B4 | F1 | student_t | 2316 | -0.000007 | -0.000164 | -0.000136 | -0.000277 | False | 0.39280 | 1.00000 | 1.00000 |
| 3 | B4 | F2 | clayton | 2249 | -0.000072 | -0.000263 | 0.000004 | -0.000039 | False | 0.54573 | 1.00000 | 1.00000 |
| 3 | B4 | F2 | gumbel | 2249 | -0.000066 | -0.000259 | 0.000010 | -0.000035 | False | 0.58321 | 1.00000 | 1.00000 |
| 3 | B4 | F2 | student_t | 2249 | 0.000008 | 0.000081 | 0.000084 | 0.000305 | False | 0.99750 | 1.00000 | 1.00000 |

Best hypothesis by p_composite (with clustered CIs):
- L3|B3|clayton|F1 brier vs independence: Δ=-0.000108, CI_gid=[-0.00013,-0.00009], CI_date=[-0.00013,-0.00008], p_gid=0.00050, p_date=0.00050, pass=True
- L3|B3|clayton|F1 logloss vs independence: Δ=-0.000481, CI_gid=[-0.00057,-0.00039], CI_date=[-0.00057,-0.00039], p_gid=0.00050, p_date=0.00050, pass=True
- L3|B3|clayton|F1 brier vs gaussian: Δ=-0.000239, CI_gid=[-0.00030,-0.00018], CI_date=[-0.00030,-0.00017], p_gid=0.00050, p_date=0.00050, pass=True
- L3|B3|clayton|F1 logloss vs gaussian: Δ=-0.001004, CI_gid=[-0.00124,-0.00078], CI_date=[-0.00122,-0.00077], p_gid=0.00050, p_date=0.00050, pass=True

### Direction-level OOS empirical lifts and model loss summary
| Legs | Bucket | Direction | Fold | n | n_games | n_dates | Joint hit lift (gid CI, date CI) | Lower-tail miss lift (gid CI, date CI) | Best model | Brier | LL |
|---|---|---|---|---:|---:|---:|---|---|---|---:|---:|
| 2 | B1 | NO/NO | F1 | 40622 | 719 | 189 | 1.2250 ([1.19866,1.25182], [1.19805,1.25450]) | 1.1129 ([1.08458,1.14029], [1.08455,1.13961]) | student_t | 0.21352 | 0.61785 |
| 2 | B1 | NO/NO | F2 | 38182 | 714 | 188 | 1.2556 ([1.22521,1.28541], [1.22467,1.28726]) | 1.1157 ([1.08798,1.14484], [1.08639,1.14616]) | clayton | 0.21623 | 0.62364 |
| 2 | B1 | YES/NO | F1 | 81244 | 719 | 189 | 0.8295 ([0.81664,0.84227], [0.81670,0.84284]) | 0.8295 ([0.81664,0.84227], [0.81670,0.84284]) | student_t | 0.16173 | 0.50244 |
| 2 | B1 | YES/NO | F2 | 76364 | 714 | 188 | 0.8125 ([0.79995,0.82563], [0.79859,0.82728]) | 0.8125 ([0.79995,0.82563], [0.79859,0.82728]) | student_t | 0.15963 | 0.49787 |
| 2 | B1 | YES/YES | F1 | 40622 | 719 | 189 | 1.1129 ([1.08509,1.13872], [1.08658,1.13912]) | 1.2250 ([1.19898,1.25070], [1.19805,1.25440]) | clayton | 0.19539 | 0.57852 |
| 2 | B1 | YES/YES | F2 | 38182 | 714 | 188 | 1.1157 ([1.08792,1.14391], [1.08717,1.14683]) | 1.2556 ([1.22611,1.28389], [1.22549,1.28580]) | clayton | 0.19624 | 0.58067 |
| 2 | B2 | NO/NO | F1 | 14473 | 720 | 190 | 1.0468 ([1.00872,1.08395], [1.00929,1.08466]) | 0.9512 ([0.91495,0.98723], [0.91697,0.98836]) | clayton | 0.19408 | 0.57598 |
| 2 | B2 | NO/NO | F2 | 14312 | 713 | 188 | 1.0653 ([1.02698,1.10314], [1.03031,1.10058]) | 0.9300 ([0.89096,0.97043], [0.89175,0.96872]) | clayton | 0.19647 | 0.58114 |
| 2 | B2 | YES/NO | F1 | 28686 | 720 | 190 | 1.0058 ([0.98534,1.02648], [0.98661,1.02524]) | 0.9958 ([0.97595,1.01614], [0.97714,1.01446]) | clayton | 0.18578 | 0.55746 |
| 2 | B2 | YES/NO | F2 | 28314 | 713 | 188 | 0.9948 ([0.97416,1.01497], [0.97569,1.01355]) | 0.9873 ([0.96619,1.00787], [0.96549,1.00945]) | student_t | 0.18491 | 0.55564 |
| 2 | B2 | YES/YES | F1 | 14233 | 720 | 190 | 0.9260 ([0.88953,0.96143], [0.88731,0.96256]) | 1.0408 ([1.00400,1.07899], [1.00054,1.08391]) | student_t | 0.17296 | 0.52880 |
| 2 | B2 | YES/YES | F2 | 13994 | 713 | 188 | 0.9331 ([0.89746,0.97082], [0.89688,0.96801]) | 1.0816 ([1.04053,1.12073], [1.04225,1.12009]) | independence | 0.17300 | 0.52875 |
| 2 | B3 | NO/NO | F1 | 34783 | 6405 | 198 | 1.0637 ([1.03606,1.08937], [1.03478,1.09276]) | 1.0272 ([1.00452,1.05161], [1.00115,1.05373]) | clayton | 0.17404 | 0.52532 |
| 2 | B3 | NO/NO | F2 | 34236 | 6348 | 196 | 1.1137 ([1.08460,1.14265], [1.08577,1.14277]) | 0.9933 ([0.96929,1.01701], [0.97117,1.01647]) | gumbel | 0.17923 | 0.53732 |
| 2 | B3 | YES/YES | F1 | 34739 | 6405 | 198 | 1.0241 ([1.00050,1.04825], [0.99574,1.05176]) | 1.0645 ([1.03795,1.09130], [1.03514,1.09260]) | clayton | 0.19746 | 0.58234 |
| 2 | B3 | YES/YES | F2 | 34192 | 6348 | 196 | 0.9954 ([0.97185,1.01886], [0.97289,1.01819]) | 1.1000 ([1.07255,1.13119], [1.07133,1.12856]) | independence | 0.19422 | 0.57522 |
| 2 | B4 | NO/NO | F1 | 5481 | 1820 | 178 | 1.0179 ([0.96724,1.06904], [0.96682,1.07314]) | 0.9934 ([0.94744,1.03796], [0.94591,1.04079]) | clayton | 0.17043 | 0.51733 |
| 2 | B4 | NO/NO | F2 | 5434 | 1789 | 179 | 1.0655 ([1.01218,1.11743], [1.00680,1.12613]) | 0.9330 ([0.88924,0.97588], [0.89077,0.97437]) | clayton | 0.17554 | 0.52873 |
| 2 | B4 | YES/NO | F1 | 10879 | 2788 | 178 | 1.0527 ([1.01778,1.08551], [1.01857,1.08801]) | 0.9841 ([0.94955,1.01519], [0.95302,1.01633]) | clayton | 0.18619 | 0.55461 |
| 2 | B4 | YES/NO | F2 | 10778 | 2736 | 179 | 0.9917 ([0.95864,1.02406], [0.95728,1.02643]) | 0.9997 ([0.96485,1.03383], [0.96730,1.03293]) | independence | 0.17866 | 0.53820 |
| 2 | B4 | YES/YES | F1 | 5550 | 1878 | 178 | 0.9672 ([0.92342,1.01112], [0.91944,1.01520]) | 0.9919 ([0.94112,1.04514], [0.93824,1.04859]) | independence | 0.19017 | 0.56669 |
| 2 | B4 | YES/YES | F2 | 5494 | 1817 | 179 | 0.9497 ([0.90482,0.99652], [0.89771,0.99707]) | 1.0570 ([1.00688,1.10915], [1.00300,1.11023]) | student_t | 0.18488 | 0.55478 |
| 3 | B1 | MIX | F1 | 5180 | 618 | 180 | 0.8411 ([0.77519,0.90345], [0.77698,0.89967]) | 0.8435 ([0.77985,0.91173], [0.77822,0.91338]) | gaussian | 0.09324 | 0.33067 |
| 3 | B1 | MIX | F2 | 4925 | 619 | 179 | 0.8781 ([0.80504,0.95240], [0.80405,0.95001]) | 0.8127 ([0.74531,0.88368], [0.74932,0.88002]) | student_t | 0.09702 | 0.34231 |
| 3 | B1 | NO | F1 | 889 | 433 | 169 | 1.4745 ([1.28780,1.68507], [1.26254,1.69718]) | 1.2142 ([1.02805,1.40546], [1.01976,1.41029]) | gumbel | 0.15647 | 0.49323 |
| 3 | B1 | NO | F2 | 840 | 427 | 169 | 1.4473 ([1.24672,1.64834], [1.23990,1.65496]) | 1.4072 ([1.21030,1.61561], [1.22234,1.60069]) | student_t | 0.15147 | 0.47960 |
| 3 | B1 | YES | F1 | 872 | 428 | 168 | 1.3355 ([1.13328,1.54074], [1.13739,1.53400]) | 1.7575 ([1.56312,1.96278], [1.55782,1.95628]) | clayton | 0.13353 | 0.43587 |
| 3 | B1 | YES | F2 | 814 | 419 | 169 | 1.3647 ([1.15521,1.57915], [1.16073,1.56694]) | 1.6884 ([1.47898,1.90378], [1.48767,1.88906]) | gaussian | 0.13900 | 0.45044 |
| 3 | B2 | MIX | F1 | 2136 | 715 | 190 | 1.0192 ([0.90854,1.13612], [0.90794,1.12940]) | 1.0171 ([0.90588,1.12627], [0.91186,1.12099]) | clayton | 0.11066 | 0.37841 |
| 3 | B2 | MIX | F2 | 2106 | 711 | 188 | 0.9673 ([0.85713,1.07573], [0.85639,1.07239]) | 1.0136 ([0.90527,1.11980], [0.90383,1.12874]) | independence | 0.10554 | 0.36604 |
| 3 | B2 | NO | F1 | 356 | 298 | 152 | 1.0364 ([0.76009,1.31354], [0.77134,1.31111]) | 0.8387 ([0.59029,1.11258], [0.58674,1.12078]) | clayton | 0.11829 | 0.39833 |
| 3 | B2 | NO | F2 | 373 | 309 | 148 | 1.1974 ([0.91276,1.47843], [0.92475,1.48628]) | 0.8379 ([0.58838,1.10876], [0.59551,1.08437]) | clayton | 0.13209 | 0.43424 |
| 3 | B2 | YES | F1 | 368 | 313 | 148 | 0.9160 ([0.65978,1.19073], [0.64461,1.20372]) | 1.1001 ([0.83514,1.38158], [0.84885,1.38403]) | independence | 0.10026 | 0.35401 |
| 3 | B2 | YES | F2 | 351 | 289 | 152 | 1.2047 ([0.91026,1.52650], [0.90753,1.52173]) | 1.1173 ([0.83415,1.40206], [0.82337,1.42338]) | gumbel | 0.12369 | 0.41246 |
| 3 | B3 | NO | F1 | 6269 | 6103 | 188 | 1.3216 ([1.22874,1.41561], [1.23097,1.41202]) | 1.1919 ([1.13638,1.25465], [1.12790,1.25363]) | clayton | 0.09278 | 0.32241 |
| 3 | B3 | NO | F2 | 6164 | 5971 | 186 | 1.4975 ([1.40101,1.59482], [1.39655,1.59394]) | 1.1406 ([1.07978,1.20079], [1.07838,1.19684]) | gumbel | 0.10218 | 0.34612 |
| 3 | B3 | YES | F1 | 6313 | 6125 | 194 | 1.2009 ([1.14320,1.25991], [1.13510,1.26319]) | 1.3337 ([1.24286,1.43026], [1.24686,1.42230]) | clayton | 0.16203 | 0.50637 |
| 3 | B3 | YES | F2 | 6120 | 5949 | 193 | 1.1480 ([1.09088,1.20500], [1.08236,1.20946]) | 1.4998 ([1.40063,1.60406], [1.39357,1.59302]) | student_t | 0.15683 | 0.49255 |
| 3 | B4 | MIX | F1 | 1729 | 1101 | 174 | 0.8959 ([0.77659,1.01515], [0.77467,1.01717]) | 1.0454 ([0.92467,1.16772], [0.91865,1.17008]) | student_t | 0.09772 | 0.34295 |
| 3 | B4 | MIX | F2 | 1705 | 1098 | 173 | 1.0272 ([0.90904,1.14832], [0.89922,1.15716]) | 0.9859 ([0.86503,1.10268], [0.85871,1.11522]) | clayton | 0.10852 | 0.36721 |
| 3 | B4 | NO | F1 | 304 | 263 | 146 | 0.8514 ([0.57335,1.15612], [0.55771,1.17927]) | 1.2082 ([0.93029,1.52250], [0.92346,1.50326]) | independence | 0.07930 | 0.28679 |
| 3 | B4 | NO | F2 | 270 | 234 | 140 | 1.0638 ([0.71390,1.44661], [0.71161,1.42723]) | 1.1505 ([0.87238,1.44610], [0.88003,1.42849]) | clayton | 0.09375 | 0.32567 |
| 3 | B4 | YES | F1 | 283 | 252 | 149 | 0.9901 ([0.72656,1.26261], [0.72707,1.25355]) | 1.3204 ([0.96368,1.68600], [0.97692,1.68688]) | independence | 0.12457 | 0.41235 |
| 3 | B4 | YES | F2 | 274 | 239 | 142 | 0.9635 ([0.70022,1.24011], [0.72694,1.23165]) | 1.1071 ([0.76791,1.47738], [0.76301,1.46703]) | gumbel | 0.12589 | 0.42121 |

### Direction-level non-Gaussian loss wins (both metrics & both baselines & both clusters)
- L2|B2|NO/NO|F1 clayton: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000028 CI_gid=[-0.00005,-0.00000] CI_date=[-0.00005,-0.00000] p_max=0.01199
- L2|B2|NO/NO|F1 gumbel: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000003 CI_gid=[-0.00000,-0.00000] CI_date=[-0.00000,-0.00000] p_max=0.01149
- L2|B2|NO/NO|F2 clayton: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000041 CI_gid=[-0.00006,-0.00002] CI_date=[-0.00006,-0.00002] p_max=0.00150
- L2|B2|NO/NO|F2 gumbel: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000004 CI_gid=[-0.00001,-0.00000] CI_date=[-0.00001,-0.00000] p_max=0.00150
- L2|B3|NO/NO|F1 clayton: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000036 CI_gid=[-0.00005,-0.00002] CI_date=[-0.00005,-0.00002] p_max=0.00050
- L2|B4|NO/NO|F2 clayton: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000036 CI_gid=[-0.00006,-0.00001] CI_date=[-0.00007,-0.00000] p_max=0.01199
- L2|B4|YES/NO|F1 clayton: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000057 CI_gid=[-0.00009,-0.00002] CI_date=[-0.00010,-0.00002] p_max=0.00250
- L3|B3|NO|F1 clayton: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000086 CI_gid=[-0.00011,-0.00006] CI_date=[-0.00011,-0.00006] p_max=0.00050
- L3|B3|NO|F1 gumbel: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000053 CI_gid=[-0.00007,-0.00004] CI_date=[-0.00007,-0.00004] p_max=0.00050
- L3|B3|NO|F2 gumbel: passes all 8 clustered CIs; example ΔBrier vs independence=-0.001562 CI_gid=[-0.00197,-0.00115] CI_date=[-0.00197,-0.00115] p_max=0.00050
- L3|B3|YES|F1 clayton: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000131 CI_gid=[-0.00017,-0.00009] CI_date=[-0.00018,-0.00009] p_max=0.00050
- L3|B3|YES|F1 gumbel: passes all 8 clustered CIs; example ΔBrier vs independence=-0.000014 CI_gid=[-0.00002,-0.00001] CI_date=[-0.00002,-0.00001] p_max=0.00050

## 4. ROI vs empirical RFQ haircut
No EDGE: deployable_fix=False; edge family size=0; edge wins=0.

Descriptive direction x model ROI records passing both-fold clustered CI>0 (not gate unless listed above):
None.
Total direction x model pairs with both-fold CI>0: 0. All ROI records and descriptive BH/Holm q are in the JSON.

## 5. Zero-refit F3 Dec-2026 real Kalshi asks
- F3 audit: raw=59814, Dec2026=24064, alt_dist=0=3994, kalshi_ask=3994, valid price/hit/f_p_model=2134, spread proxy |ask-f_p_model|<=0.05=2026, supported markets=1951, gids=110, dates=13 (2026-12-01..2026-12-16).
- F3 pair counts: {'B1|NO/NO': 934, 'B1|YES/NO': 234, 'B1|YES/YES': 56, 'B2|NO/NO': 2891, 'B2|YES/NO': 723, 'B2|YES/YES': 190, 'B3|NO/NO': 2856, 'B3|YES/YES': 172, 'B4|NO/NO': 756, 'B4|YES/NO': 196, 'B4|YES/YES': 188}.
| Cell | n | n_games | n_dates | Joint hit lift | Lower-tail miss lift | Best model | Brier | LL | Best taker ROI (n) |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| F3|B1|NO/NO | 934 | 62 | 12 | 1.0088 | 1.6314 | gumbel | 0.23189 | 0.65517 | insufficient |
| F3|B1|YES/NO | 234 | 61 | 12 | 0.9353 | 0.7837 | gaussian | 0.23490 | 0.66496 | insufficient |
| F3|B1|YES/YES | 56 | 14 | 6 | 0.9250 | 2.0288 | independence | 0.25441 | 0.70534 | insufficient |
| F3|B2|NO/NO | 2891 | 91 | 12 | 0.9909 | 1.0221 | gaussian | 0.22720 | 0.64466 | insufficient |
| F3|B2|YES/NO | 723 | 63 | 12 | 0.9911 | 0.9553 | independence | 0.22985 | 0.65266 | insufficient |
| F3|B2|YES/YES | 190 | 41 | 10 | 1.1713 | 0.5812 | clayton | 0.21331 | 0.61707 | insufficient |
| F3|B3|NO/NO | 2856 | 85 | 12 | 0.9988 | 0.9983 | independence | 0.22436 | 0.63871 | insufficient |
| F3|B3|YES/YES | 172 | 34 | 10 | 0.9448 | 0.7364 | gumbel | 0.24105 | 0.67624 | insufficient |
| F3|B4|NO/NO | 756 | 90 | 11 | 1.0167 | 1.1049 | student_t | 0.21550 | 0.62067 | insufficient |
| F3|B4|YES/NO | 196 | 59 | 11 | 0.9583 | 1.0583 | gaussian | 0.23467 | 0.66325 | insufficient |
| F3|B4|YES/YES | 188 | 24 | 4 | 1.0032 | 0.6690 | clayton | 0.25547 | 0.70961 | insufficient |
- ['Forward file has no bid/spread, live, or DNP flags; used |ask-f_p_model|<=0.05 as spread proxy, kalshi_ask rows, valid hit and prices.', 'Forward F3 evaluated only on NBA/NHL supported player markets with alt_dist==0; pairs only due to sparse support.']

## 6. Multiplicity and limitations
- Loss family: 48 hypotheses, B=2000; p floor=0.00050; BH q and Holm q reported for every hypothesis. ROI EDGE family conditional on deployable model: size=0; descriptive ROI BH/Holm saved in JSON.
- RFQ H is proxied from combo-level empirical fills (mostly long tickets; overall median H=0.621). Applying long-ticket median H to 2/3-leg combos is a conservative proxy relative to short tickets; per-cell q25/q75 and pair-weighted counts are in JSON.
- Forward F3 has no bid/spread, live, or DNP flags; used kalshi_ask rows, |ask-f_p_model|<=0.05 as spread proxy, valid price/hit, and alt_dist==0 supported NBA/NHL player markets. F3 is zero-refit and does not change the F1/F2 gate verdict.
- Copula trivariate CDF uses 16-pt outer Gauss-Legendre x 16-pt inner phi2 quadrature (validated max error ~8e-5 vs scipy on test points); Student-t uses 12-node chi-square midpoint mixture; bivariate phi2 max error ~4e-5. No raw prediction dumps were written.

## Artifacts
- Script: `research/freebuff_runs/fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.py`
- JSON: `research/freebuff_runs/fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.json`
- Markdown: `research/freebuff_runs/fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.md`
