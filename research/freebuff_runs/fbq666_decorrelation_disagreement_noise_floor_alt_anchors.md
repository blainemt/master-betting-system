# FBQ-666: Market-decorrelation + ensemble-disagreement haircut + player noise-floor + margin filters for 80c+ alt-leg anchors

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; generated 2026-12-26T08:48:08.866743+00:00)

Research only. Read-only derived parquet inputs; zero SQLite opened; no bets/APIs/secrets/live wiring; all outputs under `research/freebuff_runs/`; no git commit/push; no raw prediction dumps retained.

## Executive summary

- F3 coverage gate=True: quote_time_log Dec-2026 ET dates=24, unique legs=66491, results finalized binary=30425 (2026-12-03 00:00:00..2026-12-26 00:00:00).
- Formal tests=75 (BH q<=0.05=2, Holm p<=0.05=0, min BH q=0.037463).
- Universe is alt legs priced 80c+ (ask >= 0.80): historical NBA alt rungs (translated market-implied, non-executable, probability tests only), real-vig NFL/NHL/NCAAB book contracts, and Dec-2026 real Kalshi asks (F3 audit + NCAAB legs).
- Filter families clearing all OOS CI+BH gates: none.
- No executable-price ROI or EDGE claim is made from translated/synthetic rows; EDGE is set False unless F3 real-ask ROI gates pass. No maker-priced ROI/EDGE claim is made.

## Universe summary

| panel | rows | dates | hit_rate | mean ask |
|---|---|---|---|---|
| NBA_hist | 501381 | 467 | 0.9300 | 0.9392 |
| NFL_hist | 1923 | 102 | 0.7416 | 0.8400 |
| NHL_hist | 530 | 87 | 0.8604 | 0.8977 |
| NCAAB_hist | 3997 | 279 | 0.8954 | 0.9071 |
| NCAAB_F3 | 26236 | 43 | 0.8975 | 0.9180 |
| F3_audit_NBA | 7670 | 15 | 0.8789 | 0.8883 |
| F3_audit_NCAAB | 7121 | 18 | 0.9056 | 0.9133 |
| F3_audit_NHL | 1426 | 14 | 0.8899 | 0.8835 |
| F3_NBA_fbq258 | 4551 | 13 | 0.8759 | 0.8905 |



## Test 1 — Market decorrelation (gap = p_model - p_market)

Fixed gap buckets on OOS test splits; hit rate with date-clustered bootstrap 95% CI; Brier model vs market (negative diff = model better). Threshold for the formal contrast (top-40% gap vs rest) is fitted on train only.

### NBA_hist_F1_test24-25 (train n=160184, test n=174727, test dates=162; train gap q60=0.001489)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 28460 | 0.8832 | 0.8777 | 0.8888 | 0.7670 | 0.8948 | 0.1162 | -0.0115 | 0.1222 | 0.1005 | 0.0217 |
| -5..-1pp | 33050 | 0.9269 | 0.9229 | 0.9306 | 0.9111 | 0.9391 | 0.0158 | -0.0123 | 0.0649 | 0.0647 | 0.0002 |
| agree(|gap|<=1pp) | 68198 | 0.9762 | 0.9747 | 0.9778 | 0.9831 | 0.9821 | -0.0069 | -0.0058 | 0.0217 | 0.0216 | 0.0000 |
| +1..+5pp | 28028 | 0.9129 | 0.9084 | 0.9170 | 0.9491 | 0.9229 | -0.0361 | -0.0100 | 0.0783 | 0.0770 | 0.0013 |
| gap>=+5pp | 16991 | 0.8659 | 0.8586 | 0.8729 | 0.9502 | 0.8658 | -0.0843 | 0.0001 | 0.1224 | 0.1147 | 0.0076 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.021802, CI [-0.025639, -0.018408], p_improve=1.0 (nA=65721, nB=109006).

- Brier model vs market: diff=0.004522, CI [0.003885, 0.005248], p_improve=1.0 (n=174727).

### NBA_hist_F2_test25-26 (train n=334911, test n=166470, test dates=161; train gap q60=0.001149)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 26891 | 0.8846 | 0.8789 | 0.8899 | 0.7726 | 0.8939 | 0.1120 | -0.0093 | 0.1197 | 0.0995 | 0.0203 |
| -5..-1pp | 32272 | 0.9286 | 0.9251 | 0.9322 | 0.9122 | 0.9401 | 0.0165 | -0.0114 | 0.0637 | 0.0634 | 0.0003 |
| agree(|gap|<=1pp) | 64468 | 0.9752 | 0.9737 | 0.9766 | 0.9827 | 0.9817 | -0.0075 | -0.0065 | 0.0226 | 0.0225 | 0.0000 |
| +1..+5pp | 26661 | 0.9131 | 0.9087 | 0.9178 | 0.9476 | 0.9214 | -0.0345 | -0.0082 | 0.0784 | 0.0773 | 0.0011 |
| gap>=+5pp | 16178 | 0.8756 | 0.8690 | 0.8817 | 0.9494 | 0.8653 | -0.0738 | 0.0102 | 0.1136 | 0.1079 | 0.0057 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.018239, CI [-0.022318, -0.0143], p_improve=1.0 (nA=64508, nB=101962).

- Brier model vs market: diff=0.004084, CI [0.003598, 0.004564], p_improve=1.0 (n=166470).

### NFL_hist_F1_test24-25 (train n=1172, test n=741, test dates=48; train gap q60=0.043958)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 286 | 0.7378 | 0.6914 | 0.7820 | 0.5781 | 0.7665 | 0.1597 | -0.0287 | 0.2317 | 0.1911 | 0.0405 |
| -5..-1pp | 67 | 0.6567 | 0.5151 | 0.7843 | 0.7287 | 0.7559 | -0.0720 | -0.0992 | 0.2295 | 0.2345 | -0.0049 |
| agree(|gap|<=1pp) | 48 | 0.7917 | 0.7021 | 0.8919 | 0.7600 | 0.7593 | 0.0317 | 0.0324 | 0.1653 | 0.1662 | -0.0009 |
| +1..+5pp | 101 | 0.7030 | 0.6196 | 0.8001 | 0.7874 | 0.7575 | -0.0844 | -0.0545 | 0.2172 | 0.2111 | 0.0061 |
| gap>=+5pp | 239 | 0.6987 | 0.6523 | 0.7488 | 0.8932 | 0.7579 | -0.1944 | -0.0591 | 0.2541 | 0.2139 | 0.0402 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.039171, CI [-0.083279, 0.013636], p_improve=0.93007 (nA=259, nB=482).

- Brier model vs market: diff=0.028933, CI [0.019795, 0.037453], p_improve=1.0 (n=741).

### NFL_hist_F2_test25-26 (train n=1913, test n=10, test dates=10; train gap q60=0.037053)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 5 | 0.8000 | 0.3333 | 1.0000 | 0.5095 | 0.8535 | 0.2905 | -0.0535 | 0.2821 | 0.1864 | 0.0957 |
| +1..+5pp | 1 | 1.0000 | 1.0000 | 1.0000 | 0.8481 | 0.8212 | 0.1519 | 0.1788 | 0.0231 | 0.0320 | -0.0089 |
| gap>=+5pp | 4 | 1.0000 | 1.0000 | 1.0000 | 0.8876 | 0.7743 | 0.1124 | 0.2257 | 0.0136 | 0.0518 | -0.0382 |

- Formal contrast (fav top-40% gap vs rest): diff=0.166667, CI [0.0, 0.5], p_improve=0.354774 (nA=4, nB=6).

- Brier model vs market: diff=0.031684, CI [-0.144234, 0.209342], p_improve=0.654346 (n=10).

### NHL_hist_F1_test24-25 (train n=516, test n=12, test dates=6; train gap q60=0.049798)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 3 | 0.6667 | 0.0000 | 1.0000 | 0.6037 | 0.8122 | 0.0630 | -0.1455 | 0.0851 | 0.2220 | -0.1369 |
| -5..-1pp | 3 | 1.0000 | 1.0000 | 1.0000 | 0.7985 | 0.8274 | 0.2015 | 0.1726 | 0.0412 | 0.0303 | 0.0110 |
| agree(|gap|<=1pp) | 3 | 1.0000 | 1.0000 | 1.0000 | 0.7887 | 0.7905 | 0.2113 | 0.2095 | 0.0451 | 0.0445 | 0.0006 |
| gap>=+5pp | 3 | 0.3333 | 0.0000 | 1.0000 | 0.8923 | 0.8148 | -0.5590 | -0.4814 | 0.5088 | 0.4189 | 0.0898 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.555556, CI [-1.0, 0.166667], p_improve=0.943377 (nA=3, nB=9).

- Brier model vs market: diff=-0.008865, CI [-0.125089, 0.073634], p_improve=0.431568 (n=12).

### NHL_hist_F2_test25-26
_insufficient sample train=528 test=2_

### NCAAB_hist_F2_test25-26 (train n=2030, test n=1967, test dates=140; train gap q60=0.035808)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 448 | 0.9174 | 0.8780 | 0.9488 | 0.7653 | 0.8980 | 0.1521 | 0.0194 | 0.1009 | 0.0750 | 0.0259 |
| -5..-1pp | 144 | 0.9167 | 0.8742 | 0.9511 | 0.8500 | 0.8802 | 0.0667 | 0.0365 | 0.0803 | 0.0762 | 0.0041 |
| agree(|gap|<=1pp) | 139 | 0.8993 | 0.8461 | 0.9431 | 0.8729 | 0.8719 | 0.0264 | 0.0273 | 0.0886 | 0.0882 | 0.0005 |
| +1..+5pp | 525 | 0.9143 | 0.8921 | 0.9358 | 0.9176 | 0.8855 | -0.0033 | 0.0288 | 0.0737 | 0.0745 | -0.0008 |
| gap>=+5pp | 711 | 0.8523 | 0.8236 | 0.8801 | 0.9266 | 0.8436 | -0.0742 | 0.0087 | 0.1290 | 0.1214 | 0.0077 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.044806, CI [-0.071945, -0.013212], p_improve=1.0 (nA=942, nB=1025).

- Brier model vs market: diff=0.008804, CI [0.005146, 0.012724], p_improve=1.0 (n=1967).

### NCAAB_F3_testDec26 (train n=17578, test n=8658, test dates=16; train gap q60=-0.031665)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 2632 | 0.8898 | 0.8708 | 0.9078 | 0.7953 | 0.9144 | 0.0945 | -0.0246 | 0.1071 | 0.0966 | 0.0105 |
| -5..-1pp | 2684 | 0.9314 | 0.9223 | 0.9426 | 0.9121 | 0.9401 | 0.0194 | -0.0086 | 0.0620 | 0.0615 | 0.0005 |
| agree(|gap|<=1pp) | 1504 | 0.9355 | 0.9129 | 0.9553 | 0.9416 | 0.9426 | -0.0061 | -0.0071 | 0.0566 | 0.0566 | 0.0000 |
| +1..+5pp | 1242 | 0.9018 | 0.8814 | 0.9284 | 0.9276 | 0.9013 | -0.0259 | 0.0005 | 0.0868 | 0.0862 | 0.0006 |
| gap>=+5pp | 596 | 0.8037 | 0.7647 | 0.8377 | 0.9384 | 0.8586 | -0.1347 | -0.0549 | 0.1748 | 0.1571 | 0.0176 |

- Formal contrast (fav top-40% gap vs rest): diff=0.007851, CI [-0.014278, 0.031824], p_improve=0.233766 (nA=4998, nB=3660).

- Brier model vs market: diff=0.004626, CI [0.003183, 0.006078], p_improve=1.0 (n=8658).

### F3_audit_NBA_testDec26 (train n=2922, test n=4748, test dates=8; train gap q60=-0.013153)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 1222 | 0.8642 | 0.8443 | 0.8801 | 0.7836 | 0.8732 | 0.0806 | -0.0090 | 0.1204 | 0.1141 | 0.0063 |
| -5..-1pp | 1803 | 0.9090 | 0.8959 | 0.9213 | 0.8650 | 0.8932 | 0.0440 | 0.0159 | 0.0831 | 0.0811 | 0.0020 |
| agree(|gap|<=1pp) | 771 | 0.8742 | 0.8322 | 0.9048 | 0.8812 | 0.8820 | -0.0070 | -0.0078 | 0.1073 | 0.1073 | -0.0001 |
| +1..+5pp | 723 | 0.8382 | 0.7934 | 0.8699 | 0.8872 | 0.8616 | -0.0491 | -0.0235 | 0.1343 | 0.1325 | 0.0018 |
| gap>=+5pp | 229 | 0.8428 | 0.7957 | 0.8816 | 0.9033 | 0.8303 | -0.0605 | 0.0125 | 0.1368 | 0.1330 | 0.0038 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.025791, CI [-0.05642, -0.001287], p_improve=0.979021 (nA=1904, nB=2844).

- Brier model vs market: diff=0.002832, CI [0.001896, 0.003615], p_improve=1.0 (n=4748).

### F3_audit_NCAAB_testDec26 (train n=3752, test n=3369, test dates=9; train gap q60=0.004754)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 800 | 0.8925 | 0.8703 | 0.9051 | 0.8031 | 0.9051 | 0.0894 | -0.0126 | 0.1032 | 0.0942 | 0.0090 |
| -5..-1pp | 662 | 0.9245 | 0.8970 | 0.9516 | 0.8870 | 0.9139 | 0.0375 | 0.0106 | 0.0681 | 0.0668 | 0.0013 |
| agree(|gap|<=1pp) | 573 | 0.9180 | 0.8571 | 0.9490 | 0.9228 | 0.9226 | -0.0049 | -0.0047 | 0.0713 | 0.0711 | 0.0002 |
| +1..+5pp | 822 | 0.9124 | 0.8676 | 0.9423 | 0.9415 | 0.9143 | -0.0291 | -0.0019 | 0.0770 | 0.0762 | 0.0008 |
| gap>=+5pp | 512 | 0.8516 | 0.8122 | 0.9007 | 0.9394 | 0.8583 | -0.0878 | -0.0067 | 0.1354 | 0.1262 | 0.0092 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.018663, CI [-0.050781, 0.018147], p_improve=0.869131 (nA=1491, nB=1878).

- Brier model vs market: diff=0.004024, CI [0.00148, 0.005511], p_improve=0.999001 (n=3369).

### F3_audit_NHL_testDec26 (train n=729, test n=697, test dates=7; train gap q60=0.029505)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 6 | 1.0000 | 1.0000 | 1.0000 | 0.7407 | 0.8267 | 0.2593 | 0.1733 | 0.0698 | 0.0311 | 0.0387 |
| -5..-1pp | 62 | 0.8871 | 0.8181 | 0.9508 | 0.8650 | 0.8860 | 0.0221 | 0.0011 | 0.0950 | 0.0943 | 0.0007 |
| agree(|gap|<=1pp) | 134 | 0.9030 | 0.8434 | 0.9304 | 0.9062 | 0.9044 | -0.0032 | -0.0014 | 0.0860 | 0.0857 | 0.0003 |
| +1..+5pp | 342 | 0.9269 | 0.8737 | 0.9654 | 0.9049 | 0.8766 | 0.0220 | 0.0503 | 0.0687 | 0.0709 | -0.0022 |
| gap>=+5pp | 153 | 0.8562 | 0.8227 | 0.9043 | 0.9013 | 0.8311 | -0.0451 | 0.0251 | 0.1247 | 0.1233 | 0.0014 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.019167, CI [-0.058824, 0.051266], p_improve=0.727273 (nA=309, nB=388).

- Brier model vs market: diff=-0.000307, CI [-0.00188, 0.000811], p_improve=0.322677 (n=697).

### F3_NBA_fbq258_testDec26 (train n=1328, test n=3223, test dates=7; train gap q60=-0.008141)

| gap bucket | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | calib_model | calib_mkt | Brier model | Brier mkt | dBrier (m-mkt) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gap<=-5pp | 352 | 0.8892 | 0.8496 | 0.9249 | 0.8410 | 0.9083 | 0.0482 | -0.0191 | 0.0992 | 0.0960 | 0.0033 |
| -5..-1pp | 1524 | 0.8799 | 0.8550 | 0.9024 | 0.8795 | 0.9048 | 0.0004 | -0.0249 | 0.1048 | 0.1052 | -0.0005 |
| agree(|gap|<=1pp) | 759 | 0.8551 | 0.8336 | 0.8768 | 0.8768 | 0.8772 | -0.0217 | -0.0221 | 0.1220 | 0.1222 | -0.0002 |
| +1..+5pp | 531 | 0.8380 | 0.8226 | 0.8516 | 0.8906 | 0.8639 | -0.0526 | -0.0258 | 0.1368 | 0.1340 | 0.0028 |
| gap>=+5pp | 57 | 0.8596 | 0.7727 | 0.9535 | 0.8913 | 0.8330 | -0.0317 | 0.0267 | 0.1206 | 0.1198 | 0.0008 |

- Formal contrast (fav top-40% gap vs rest): diff=-0.031989, CI [-0.05797, -0.013856], p_improve=1.0 (nA=1245, nB=1978).

- Brier model vs market: diff=0.000569, CI [-0.000702, 0.002231], p_improve=0.81019 (n=3223).

## Test 2 — Ensemble/component disagreement haircut

Disagreement = range across available model component probabilities (NBA hist: empirical prior, normal Phi(z), recent-10 empirical; NCAAB F3: p + 4 calibrators; NBA F3 fbq258: sigma_ens across 4 ML families). Low vs high split uses train median and is price-bucket weighted.

### NBA_hist_F1_test24-25 (train median disagree=0.012372, test n=174727, dates=162)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean disagree | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|
| low_disagreement | 87036 | 0.9607 | 0.9587 | 0.9626 | 0.9685 | 0.9686 | 0.0029 | 0.0015 |
| high_disagreement | 87691 | 0.9012 | 0.8983 | 0.9043 | 0.8831 | 0.9094 | 0.0380 | 0.0075 |

- Price-adjusted low-minus-high disagreement: diff=0.010691, CI [0.007828, 0.013466], p_improve=0.000999 (nA=87036, nB=87691).

### NBA_hist_F2_test25-26 (train median disagree=0.012439, test n=166470, dates=161)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean disagree | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|
| low_disagreement | 82273 | 0.9604 | 0.9589 | 0.9622 | 0.9674 | 0.9679 | 0.0030 | 0.0014 |
| high_disagreement | 84197 | 0.9040 | 0.9012 | 0.9068 | 0.8860 | 0.9097 | 0.0374 | 0.0067 |

- Price-adjusted low-minus-high disagreement: diff=0.010079, CI [0.007612, 0.013178], p_improve=0.000999 (nA=82273, nB=84197).

### NFL_hist_F1_test24-25
_insufficient disagreement coverage_

### NFL_hist_F2_test25-26
_insufficient disagreement coverage_

### NHL_hist_F1_test24-25
_insufficient disagreement coverage_

### NCAAB_hist_F2_test25-26
_insufficient disagreement coverage_

### NCAAB_F3_testDec26 (train median disagree=0.0699, test n=8658, dates=16)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean disagree | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|
| low_disagreement | 6434 | 0.9182 | 0.9130 | 0.9264 | 0.9111 | 0.9283 | 0.0343 | 0.0007 |
| high_disagreement | 2224 | 0.8723 | 0.8524 | 0.8882 | 0.8125 | 0.9020 | 0.1289 | 0.0159 |

- Price-adjusted low-minus-high disagreement: diff=0.023178, CI [0.006213, 0.045894], p_improve=0.003996 (nA=6434, nB=2224).

### F3_audit_NBA_testDec26
_f3_audit has single provided model probability; no component spread_

### F3_audit_NCAAB_testDec26
_f3_audit has single provided model probability; no component spread_

### F3_audit_NHL_testDec26
_f3_audit has single provided model probability; no component spread_

### F3_NBA_fbq258_testDec26 (train median disagree=0.014004, test n=3223, dates=7)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean disagree | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|
| low_disagreement | 1700 | 0.8794 | 0.8578 | 0.8992 | 0.8927 | 0.8977 | 0.0082 | 0.0006 |
| high_disagreement | 1523 | 0.8549 | 0.8283 | 0.8864 | 0.8589 | 0.8829 | 0.0257 | 0.0005 |

- Price-adjusted low-minus-high disagreement: diff=0.01117, CI [-0.026081, 0.037944], p_improve=0.202797 (nA=1700, nB=1523).

## Test 3 — Player noise floor (TE = SD(consecutive diffs)/sqrt(2))

Recent-form jump = mean(last5 prior games) - mean(earlier prior games); noise band = 1.96*sqrt(2)*TE. Keep direction fitted on train alt80 rows; test compares kept vs dropped price-adjusted.

### NBA_hist_F1_test24-25 (train hit inside=0.928164, outside=0.91548; fitted keep=inside_noise; test n=174727)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean TE | mean |jump5| | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|---|
| inside_noise | 173467 | 0.9311 | 0.9291 | 0.9333 | 0.9257 | 0.9389 | 2.5128 | 1.1849 | 0.0044 |
| outside_noise | 1260 | 0.8929 | 0.8654 | 0.9216 | 0.9102 | 0.9407 | 2.3040 | 5.6106 | 0.0193 |

- Kept vs dropped: diff=0.039729, CI [0.011368, 0.066988], p_improve=0.002997.

### NBA_hist_F2_test25-26 (train hit inside=0.929767, outside=0.913366; fitted keep=inside_noise; test n=166470)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean TE | mean |jump5| | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|---|
| inside_noise | 165180 | 0.9319 | 0.9300 | 0.9338 | 0.9262 | 0.9385 | 2.5617 | 1.1819 | 0.0040 |
| outside_noise | 1290 | 0.9349 | 0.9208 | 0.9577 | 0.9261 | 0.9413 | 2.1908 | 6.7142 | 0.0119 |

- Kept vs dropped: diff=-0.001228, CI [-0.0246, 0.013406], p_improve=0.599401.

### NFL_hist_F1_test24-25 (train hit inside=0.75835, outside=0.74026; fitted keep=inside_noise; test n=741)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean TE | mean |jump5| | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|---|
| inside_noise | 691 | 0.7236 | 0.6863 | 0.7589 | 0.7330 | 0.7611 | 17.4390 | 9.0551 | 0.0293 |
| outside_noise | 50 | 0.6200 | 0.4615 | 0.7778 | 0.7418 | 0.7605 | 17.9541 | 12.2067 | 0.0234 |

- Kept vs dropped: diff=0.102043, CI [-0.070323, 0.277952], p_improve=0.128871.

### NFL_hist_F2_test25-26 (train hit inside=0.744295, outside=0.710784; fitted keep=inside_noise; test n=10)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean TE | mean |jump5| | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|---|
| inside_noise | 9 | 0.8889 | 0.6000 | 1.0000 | 0.6721 | 0.8277 | 6.3540 | 2.5030 | 0.0417 |
| outside_noise | 1 | 1.0000 | 1.0000 | 1.0000 | 0.8969 | 0.7368 | 2.7310 | n/a | -0.0586 |

- Kept vs dropped: diff=0.0, CI [0.0, 0.0], p_improve=1.0.

### NHL_hist_F1_test24-25 (train hit inside=0.863454, outside=0.833333; fitted keep=inside_noise; test n=12)

| group | n | hit rate | CI lo | CI hi | mean p_model | mean p_mkt | mean TE | mean |jump5| | dBrier(m-mkt) |
|---|---|---|---|---|---|---|---|---|---|
| inside_noise | 11 | 0.8182 | 0.4000 | 1.0000 | 0.8103 | 0.8144 | 0.3853 | 0.1691 | 0.0349 |
| outside_noise | 1 | 0.0000 | 0.0000 | 0.0000 | 0.3359 | 0.7763 | 0.3162 | n/a | -0.4898 |

- Kept vs dropped: diff=0.8, CI [0.0, 1.0], p_improve=0.107087.

### NCAAB_hist_F2_test25-26
_NCAAB panel is game-level contracts; no player-level game log histories_

### NCAAB_F3_testDec26
_NCAAB Kalshi legs are game-level spread/total/moneyline; no player logs_

### F3_audit_NBA_testDec26
_no player log history in f3_audit_

### F3_audit_NCAAB_testDec26
_no player log history in f3_audit_

### F3_audit_NHL_testDec26
_no player log history in f3_audit_

### F3_NBA_fbq258_testDec26
_no player log history in fbq258 panel_

## Test 4 — Margin ranking (margin = (projection - rung)/player SD)

Top-K tickets per slate ranked by margin_sd vs current anchor selection ranked by baseline model probability (ties broken by market price), equal leg counts. Hit rate only; higher hit rate can come from higher-priced legs and is not an ROI claim.

### NBA_hist_F1_test24-25

| K | eval | dates | ticket base | ticket margin | diff | CI lo | CI hi | leg base | leg margin | leg diff | leg CI lo | leg CI hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 162 | 0.9753 | 0.9938 | 0.0185 | -0.0062 | 0.0494 | 0.9969 | 0.9994 | 0.0025 | -0.0006 | 0.0062 |
| 15 | True | 162 | 0.9630 | 0.9815 | 0.0185 | -0.0123 | 0.0556 | 0.9963 | 0.9984 | 0.0021 | -0.0004 | 0.0049 |
| 20 | True | 162 | 0.9568 | 0.9753 | 0.0185 | -0.0185 | 0.0556 | 0.9969 | 0.9981 | 0.0012 | -0.0009 | 0.0037 |
| 25 | True | 162 | 0.9568 | 0.9691 | 0.0123 | -0.0247 | 0.0494 | 0.9975 | 0.9980 | 0.0005 | -0.0012 | 0.0025 |

### NBA_hist_F2_test25-26

| K | eval | dates | ticket base | ticket margin | diff | CI lo | CI hi | leg base | leg margin | leg diff | leg CI lo | leg CI hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 161 | 0.9814 | 0.9938 | 0.0124 | -0.0124 | 0.0373 | 0.9981 | 0.9988 | 0.0006 | -0.0031 | 0.0037 |
| 15 | True | 161 | 0.9752 | 0.9938 | 0.0186 | -0.0062 | 0.0497 | 0.9983 | 0.9988 | 0.0004 | -0.0029 | 0.0029 |
| 20 | True | 161 | 0.9752 | 0.9814 | 0.0062 | -0.0186 | 0.0311 | 0.9988 | 0.9984 | -0.0003 | -0.0028 | 0.0016 |
| 25 | True | 161 | 0.9627 | 0.9814 | 0.0186 | -0.0062 | 0.0497 | 0.9985 | 0.9985 | 0.0000 | -0.0015 | 0.0015 |

### NFL_hist_F1_test24-25

| K | eval | dates | ticket base | ticket margin | diff | CI lo | CI hi | leg base | leg margin | leg diff | leg CI lo | leg CI hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 18 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.6889 | 0.6889 | 0.0000 | -0.0667 | 0.0667 |
| 15 | True | 17 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.6824 | 0.7098 | 0.0275 | -0.0235 | 0.0824 |
| 20 | True | 16 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.6906 | 0.7094 | 0.0187 | -0.0187 | 0.0563 |
| 25 | True | 16 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.6875 | 0.7000 | 0.0125 | -0.0200 | 0.0500 |

### NFL_hist_F2_test25-26
_no margin/SD coverage_

### NHL_hist_F1_test24-25
_no margin/SD coverage_

### NCAAB_hist_F2_test25-26
_No player SD / projection margin column in NCAAB historical contracts_

### NCAAB_F3_testDec26
_No player SD / projection margin column in ncaab_legs_

### F3_audit_NBA_testDec26
_no projection/SD column in f3_audit_

### F3_audit_NCAAB_testDec26
_no projection/SD column in f3_audit_

### F3_audit_NHL_testDec26
_no projection/SD column in f3_audit_

### F3_NBA_fbq258_testDec26
_no projection/SD column_

## Test 5 — Combined filter 10/15/20/25-leg ladder simulation

Per slate (ET date), top-K tickets built from filtered vs unfiltered anchor pools with the same baseline ranking (p_model, ties broken by market price); thresholds fitted on train only. Ticket hit = all K legs hit. Legs removed per slate reported across all test dates.

### NBA_hist_F1_test24-25 (filters=['decorrelation', 'disagreement', 'noise', 'margin'], test n=174727, dates=162; legs removed/slate=973.376543 (90.31%), mean pool=1078.561728, kept=105.185185)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 161 | 973.3765 | 0.9031 | 0.9814 | 0.9627 | -0.0186 | -0.0559 | 0.0124 | 0.9001 | 0.9981 | 0.9963 | -0.0019 | 0.9990 | 0.9990 |
| 15 | True | 161 | 973.3765 | 0.9031 | 0.9689 | 0.9317 | -0.0373 | -0.0807 | 0.0062 | 0.9570 | 0.9979 | 0.9954 | -0.0025 | 0.9985 | 0.9985 |
| 20 | True | 160 | 973.3765 | 0.9031 | 0.9625 | 0.8688 | -0.0938 | -0.1562 | -0.0375 | 1.0000 | 0.9981 | 0.9934 | -0.0047 | 0.9980 | 0.9980 |
| 25 | True | 157 | 973.3765 | 0.9031 | 0.9618 | 0.8089 | -0.1529 | -0.2229 | -0.0828 | 1.0000 | 0.9985 | 0.9918 | -0.0066 | 0.9975 | 0.9975 |

### NBA_hist_F2_test25-26 (filters=['decorrelation', 'disagreement', 'noise', 'margin'], test n=166470, dates=161; legs removed/slate=926.093168 (89.57%), mean pool=1033.975155, kept=107.881988)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 161 | 926.0932 | 0.8957 | 0.9814 | 0.8820 | -0.0994 | -0.1553 | -0.0497 | 1.0000 | 0.9981 | 0.9882 | -0.0099 | 0.9990 | 0.9990 |
| 15 | True | 161 | 926.0932 | 0.8957 | 0.9752 | 0.8385 | -0.1366 | -0.1988 | -0.0745 | 1.0000 | 0.9983 | 0.9884 | -0.0099 | 0.9985 | 0.9985 |
| 20 | True | 161 | 926.0932 | 0.8957 | 0.9752 | 0.7888 | -0.1863 | -0.2547 | -0.1180 | 1.0000 | 0.9988 | 0.9882 | -0.0106 | 0.9980 | 0.9980 |
| 25 | True | 161 | 926.0932 | 0.8957 | 0.9627 | 0.7516 | -0.2112 | -0.2795 | -0.1366 | 1.0000 | 0.9985 | 0.9888 | -0.0097 | 0.9975 | 0.9975 |

### NFL_hist_F1_test24-25 (filters=['decorrelation', 'noise', 'margin'], test n=741, dates=48; legs removed/slate=13.083333 (84.78%), mean pool=15.4375, kept=2.354167)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | False | 1 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 15 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 20 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 25 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

### NFL_hist_F2_test25-26 (filters=['decorrelation', 'disagreement', 'noise', 'margin'], test n=10, dates=10; legs removed/slate=1.0 (100.00%), mean pool=1.0, kept=0.0)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 15 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 20 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 25 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

### NHL_hist_F1_test24-25 (filters=['decorrelation', 'noise', 'margin'], test n=12, dates=6; legs removed/slate=1.833333 (95.83%), mean pool=2.0, kept=0.166667)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 15 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 20 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| 25 | False | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

### NCAAB_hist_F2_test25-26 (filters=['decorrelation'], test n=1967, dates=140; legs removed/slate=7.321429 (47.86%), mean pool=14.05, kept=6.728571)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 36 | 7.3214 | 0.4786 | 0.3889 | 0.3056 | -0.0833 | -0.1667 | 0.0000 | 1.0000 | 0.9056 | 0.8917 | -0.0139 | 0.6352 | 0.6022 |
| 15 | True | 18 | 7.3214 | 0.4786 | 0.1667 | 0.1667 | 0.0000 | -0.1667 | 0.1667 | 0.6274 | 0.9074 | 0.9000 | -0.0074 | 0.5025 | 0.4664 |
| 20 | True | 11 | 7.3214 | 0.4786 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.8864 | 0.8773 | -0.0091 | 0.3653 | 0.3341 |
| 25 | True | 9 | 7.3214 | 0.4786 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.8933 | 0.8711 | -0.0222 | 0.2404 | 0.2047 |

### NCAAB_F3_testDec26 (filters=['decorrelation', 'disagreement'], test n=8658, dates=16; legs removed/slate=280.75 (53.02%), mean pool=541.125, kept=260.375)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 16 | 280.7500 | 0.5302 | 0.9375 | 0.9375 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9812 | 0.9812 | 0.0000 | 0.9764 | 0.9740 |
| 15 | True | 16 | 280.7500 | 0.5302 | 0.9375 | 0.9375 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9792 | 0.9792 | 0.0000 | 0.9485 | 0.9417 |
| 20 | True | 15 | 280.7500 | 0.5302 | 0.9333 | 0.9333 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9967 | 0.9967 | 0.0000 | 0.9192 | 0.9082 |
| 25 | True | 15 | 280.7500 | 0.5302 | 0.9333 | 0.7333 | -0.2000 | -0.4000 | 0.0000 | 1.0000 | 0.9973 | 0.9893 | -0.0080 | 0.8770 | 0.8590 |

### F3_audit_NBA_testDec26 (filters=['decorrelation'], test n=4748, dates=8; legs removed/slate=355.5 (58.59%), mean pool=593.5, kept=238.0)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 8 | 355.5000 | 0.5859 | 0.5000 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9125 | 0.8625 | -0.0500 | 0.5827 | 0.5716 |
| 15 | True | 8 | 355.5000 | 0.5859 | 0.3750 | 0.3750 | 0.0000 | -0.3750 | 0.3750 | 0.6384 | 0.9000 | 0.8917 | -0.0083 | 0.4367 | 0.4203 |
| 20 | True | 8 | 355.5000 | 0.5859 | 0.2500 | 0.3750 | 0.1250 | 0.0000 | 0.3750 | 0.3826 | 0.9062 | 0.9062 | 0.0000 | 0.3228 | 0.3049 |
| 25 | True | 8 | 355.5000 | 0.5859 | 0.2500 | 0.1250 | -0.1250 | -0.3750 | 0.0000 | 1.0000 | 0.9100 | 0.9050 | -0.0050 | 0.2362 | 0.2176 |

### F3_audit_NCAAB_testDec26 (filters=['decorrelation'], test n=3369, dates=9; legs removed/slate=208.666667 (54.90%), mean pool=374.333333, kept=165.666667)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 8 | 208.6667 | 0.5490 | 0.8750 | 0.8750 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9625 | 0.9625 | 0.0000 | 0.8981 | 0.8981 |
| 15 | True | 8 | 208.6667 | 0.5490 | 0.7500 | 0.7500 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9667 | 0.9667 | 0.0000 | 0.8304 | 0.8263 |
| 20 | True | 8 | 208.6667 | 0.5490 | 0.7500 | 0.7500 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9688 | 0.9688 | 0.0000 | 0.7544 | 0.7422 |
| 25 | True | 7 | 208.6667 | 0.5490 | 0.7143 | 0.7143 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.9714 | 0.9714 | 0.0000 | 0.7427 | 0.7400 |

### F3_audit_NHL_testDec26 (filters=['decorrelation'], test n=697, dates=7; legs removed/slate=55.428571 (56.46%), mean pool=99.571429, kept=44.142857)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 7 | 55.4286 | 0.5646 | 0.4286 | 0.0000 | -0.4286 | -0.7179 | -0.1429 | 1.0000 | 0.9429 | 0.8857 | -0.0571 | 0.5684 | 0.5191 |
| 15 | True | 7 | 55.4286 | 0.5646 | 0.2857 | 0.0000 | -0.2857 | -0.7143 | 0.0000 | 1.0000 | 0.9524 | 0.8952 | -0.0571 | 0.4142 | 0.3440 |
| 20 | True | 7 | 55.4286 | 0.5646 | 0.1429 | 0.0000 | -0.1429 | -0.4286 | 0.0000 | 1.0000 | 0.9429 | 0.9000 | -0.0429 | 0.2941 | 0.2134 |
| 25 | True | 5 | 55.4286 | 0.5646 | 0.2000 | 0.0000 | -0.2000 | -0.6000 | 0.0000 | 1.0000 | 0.9440 | 0.9120 | -0.0320 | 0.2208 | 0.1511 |

### F3_NBA_fbq258_testDec26 (filters=['decorrelation', 'disagreement'], test n=3223, dates=7; legs removed/slate=380.142857 (83.51%), mean pool=460.428571, kept=80.285714)

| K | eval | dates | removed/slate | removed frac | ticket unfilt | ticket filt | ticket diff | CI lo | CI hi | p_improve | leg unfilt | leg filt | leg diff | exp model unfilt | exp model filt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | True | 7 | 380.1429 | 0.8351 | 0.4286 | 0.4286 | 0.0000 | -0.4286 | 0.4286 | 0.6454 | 0.9143 | 0.9000 | -0.0143 | 0.6411 | 0.5801 |
| 15 | True | 7 | 380.1429 | 0.8351 | 0.2857 | 0.2857 | 0.0000 | -0.2857 | 0.4286 | 0.6494 | 0.9048 | 0.9143 | 0.0095 | 0.4926 | 0.4082 |
| 20 | True | 6 | 380.1429 | 0.8351 | 0.1667 | 0.0000 | -0.1667 | -0.5000 | 0.0000 | 1.0000 | 0.8667 | 0.8833 | 0.0167 | 0.3969 | 0.3021 |
| 25 | True | 5 | 380.1429 | 0.8351 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.8640 | 0.8880 | 0.0240 | 0.3351 | 0.2377 |

## F3 real-ask taker ROI diagnostics (exact ceil fee)

Diagnostic only (not EDGE-eligible; no maker claim). Historical translated rows excluded.

| panel | group | n | taker ROI | CI lo | CI hi | hit | mean cost |
|---|---|---|---|---|---|---|---|
| F3_audit_NBA_gap_filter | unfiltered | 7670 | -0.0231 | n/a | n/a | 0.8789 | 0.8883 |
| F3_audit_NBA_gap_filter | filtered | 3068 | -0.0187 | -0.0405 | 0.0006 | 0.8729 | 0.8779 |
| F3_audit_NCAAB_gap_filter | unfiltered | 7121 | -0.0200 | n/a | n/a | 0.9056 | 0.9133 |
| F3_audit_NCAAB_gap_filter | filtered | 2849 | -0.0191 | -0.0387 | 0.0029 | 0.8979 | 0.9042 |
| NCAAB_F3_FWD_combined | unfiltered | 8658 | -0.0266 | n/a | n/a | 0.9064 | 0.9215 |
| NCAAB_F3_FWD_combined | filtered | 4166 | -0.0197 | -0.0296 | -0.0090 | 0.9244 | 0.9340 |



## Formal tests and multiplicity

Total formal tests=75; BH q<=0.05=2; Holm p<=0.05=0; min BH q=0.037463.

| test | n | diff | CI lo | CI hi | p_improve | BH q | Holm |
|---|---|---|---|---|---|---|---|
| T2_DISAGREE|NBA_hist_F1_test24-25|low_vs_high_price_adjusted | 174727 | 0.0107 | 0.0078 | 0.0135 | 0.0010 | 0.0375 | 0.0749 |
| T2_DISAGREE|NBA_hist_F2_test25-26|low_vs_high_price_adjusted | 166470 | 0.0101 | 0.0076 | 0.0132 | 0.0010 | 0.0375 | 0.0749 |
| T3_NOISE|NBA_hist_F1_test24-25|train_fitted_keep_dir | 174727 | 0.0397 | 0.0114 | 0.0670 | 0.0030 | 0.0749 | 0.2188 |
| T2_DISAGREE|NCAAB_F3_testDec26|low_vs_high_price_adjusted | 8658 | 0.0232 | 0.0062 | 0.0459 | 0.0040 | 0.0749 | 0.2877 |
| T3_NOISE|NHL_hist_F1_test24-25|train_fitted_keep_dir | 12 | 0.8000 | 0.0000 | 1.0000 | 0.1071 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F1_test24-25|K10_ticket_margin_vs_baseline | 162 | 0.0185 | -0.0062 | 0.0494 | 0.1229 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F2_test25-26|K25_ticket_margin_vs_baseline | 161 | 0.0186 | -0.0062 | 0.0497 | 0.1229 | 1.0000 | 1.0000 |
| T3_NOISE|NFL_hist_F1_test24-25|train_fitted_keep_dir | 741 | 0.1020 | -0.0703 | 0.2780 | 0.1289 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F2_test25-26|K15_ticket_margin_vs_baseline | 161 | 0.0186 | -0.0062 | 0.0497 | 0.1419 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F1_test24-25|K15_ticket_margin_vs_baseline | 162 | 0.0185 | -0.0123 | 0.0556 | 0.1558 | 1.0000 | 1.0000 |
| T2_DISAGREE|F3_NBA_fbq258_testDec26|low_vs_high_price_adjusted | 3223 | 0.0112 | -0.0261 | 0.0379 | 0.2028 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F1_test24-25|K20_ticket_margin_vs_baseline | 162 | 0.0185 | -0.0185 | 0.0556 | 0.2048 | 1.0000 | 1.0000 |
| T1_DECORR|NCAAB_F3_testDec26|gap_top40_vs_rest | 8658 | 0.0079 | -0.0143 | 0.0318 | 0.2338 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F2_test25-26|K10_ticket_margin_vs_baseline | 161 | 0.0124 | -0.0124 | 0.0373 | 0.2408 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F1_test24-25|K25_ticket_margin_vs_baseline | 162 | 0.0123 | -0.0247 | 0.0494 | 0.2887 | 1.0000 | 1.0000 |
| T1_DECORR|F3_audit_NHL_testDec26|brier_model_vs_market | 697 | -0.0003 | -0.0019 | 0.0008 | 0.3227 | 1.0000 | 1.0000 |
| T1_DECORR|NFL_hist_F2_test25-26|gap_top40_vs_rest | 10 | 0.1667 | 0.0000 | 0.5000 | 0.3548 | 1.0000 | 1.0000 |
| T5_COMBINED|F3_audit_NBA_testDec26|K20_ticket_filtered_vs_unfiltered | 8 | 0.1250 | 0.0000 | 0.3750 | 0.3826 | 1.0000 | 1.0000 |
| T4_MARGIN|NBA_hist_F2_test25-26|K20_ticket_margin_vs_baseline | 161 | 0.0062 | -0.0186 | 0.0311 | 0.4086 | 1.0000 | 1.0000 |
| T1_DECORR|NHL_hist_F1_test24-25|brier_model_vs_market | 12 | -0.0089 | -0.1251 | 0.0736 | 0.4316 | 1.0000 | 1.0000 |
| T3_NOISE|NBA_hist_F2_test25-26|train_fitted_keep_dir | 166470 | -0.0012 | -0.0246 | 0.0134 | 0.5994 | 1.0000 | 1.0000 |
| T5_COMBINED|NCAAB_hist_F2_test25-26|K15_ticket_filtered_vs_unfiltered | 18 | 0.0000 | -0.1667 | 0.1667 | 0.6274 | 1.0000 | 1.0000 |
| T5_COMBINED|F3_audit_NBA_testDec26|K15_ticket_filtered_vs_unfiltered | 8 | 0.0000 | -0.3750 | 0.3750 | 0.6384 | 1.0000 | 1.0000 |
| T5_COMBINED|F3_NBA_fbq258_testDec26|K10_ticket_filtered_vs_unfiltered | 7 | 0.0000 | -0.4286 | 0.4286 | 0.6454 | 1.0000 | 1.0000 |
| T5_COMBINED|F3_NBA_fbq258_testDec26|K15_ticket_filtered_vs_unfiltered | 7 | 0.0000 | -0.2857 | 0.4286 | 0.6494 | 1.0000 | 1.0000 |
| T1_DECORR|NFL_hist_F2_test25-26|brier_model_vs_market | 10 | 0.0317 | -0.1442 | 0.2093 | 0.6543 | 1.0000 | 1.0000 |
| T1_DECORR|F3_audit_NHL_testDec26|gap_top40_vs_rest | 697 | -0.0192 | -0.0588 | 0.0513 | 0.7273 | 1.0000 | 1.0000 |
| T1_DECORR|F3_NBA_fbq258_testDec26|brier_model_vs_market | 3223 | 0.0006 | -0.0007 | 0.0022 | 0.8102 | 1.0000 | 1.0000 |
| T1_DECORR|F3_audit_NCAAB_testDec26|gap_top40_vs_rest | 3369 | -0.0187 | -0.0508 | 0.0181 | 0.8691 | 1.0000 | 1.0000 |
| T5_COMBINED|NBA_hist_F1_test24-25|K10_ticket_filtered_vs_unfiltered | 161 | -0.0186 | -0.0559 | 0.0124 | 0.9001 | 1.0000 | 1.0000 |
| T1_DECORR|NFL_hist_F1_test24-25|gap_top40_vs_rest | 741 | -0.0392 | -0.0833 | 0.0136 | 0.9301 | 1.0000 | 1.0000 |
| T1_DECORR|NHL_hist_F1_test24-25|gap_top40_vs_rest | 12 | -0.5556 | -1.0000 | 0.1667 | 0.9434 | 1.0000 | 1.0000 |
| T5_COMBINED|NBA_hist_F1_test24-25|K15_ticket_filtered_vs_unfiltered | 161 | -0.0373 | -0.0807 | 0.0062 | 0.9570 | 1.0000 | 1.0000 |
| T1_DECORR|F3_audit_NBA_testDec26|gap_top40_vs_rest | 4748 | -0.0258 | -0.0564 | -0.0013 | 0.9790 | 1.0000 | 1.0000 |
| T1_DECORR|F3_audit_NCAAB_testDec26|brier_model_vs_market | 3369 | 0.0040 | 0.0015 | 0.0055 | 0.9990 | 1.0000 | 1.0000 |
| T1_DECORR|NBA_hist_F1_test24-25|gap_top40_vs_rest | 174727 | -0.0218 | -0.0256 | -0.0184 | 1.0000 | 1.0000 | 1.0000 |
| T1_DECORR|NBA_hist_F1_test24-25|brier_model_vs_market | 174727 | 0.0045 | 0.0039 | 0.0052 | 1.0000 | 1.0000 | 1.0000 |
| T5_COMBINED|NBA_hist_F1_test24-25|K20_ticket_filtered_vs_unfiltered | 160 | -0.0938 | -0.1562 | -0.0375 | 1.0000 | 1.0000 | 1.0000 |
| T5_COMBINED|NBA_hist_F1_test24-25|K25_ticket_filtered_vs_unfiltered | 157 | -0.1529 | -0.2229 | -0.0828 | 1.0000 | 1.0000 | 1.0000 |
| T1_DECORR|NBA_hist_F2_test25-26|gap_top40_vs_rest | 166470 | -0.0182 | -0.0223 | -0.0143 | 1.0000 | 1.0000 | 1.0000 |


## Family gate summary

| family | tests | good CI+BH | all pass | panels |
|---|---|---|---|---|
| decorrelation | 22 | 0 | False | F3_NBA_fbq258_testDec26, F3_audit_NBA_testDec26, F3_audit_NCAAB_testDec26, F3_audit_NHL_testDec26, NBA_hist_F1_test24-25, NBA_hist_F2_test25-26, NCAAB_F3_testDec26, NCAAB_hist_F2_test25-26, NFL_hist_F1_test24-25, NFL_hist_F2_test25-26, NHL_hist_F1_test24-25 |
| disagreement | 4 | 2 | False | F3_NBA_fbq258_testDec26, NBA_hist_F1_test24-25, NBA_hist_F2_test25-26, NCAAB_F3_testDec26 |
| noise_floor | 5 | 0 | False | NBA_hist_F1_test24-25, NBA_hist_F2_test25-26, NFL_hist_F1_test24-25, NFL_hist_F2_test25-26, NHL_hist_F1_test24-25 |
| margin_ranking | 12 | 0 | False | NBA_hist_F1_test24-25, NBA_hist_F2_test25-26, NFL_hist_F1_test24-25 |
| combined_filter_ladder | 32 | 0 | False | F3_NBA_fbq258_testDec26, F3_audit_NBA_testDec26, F3_audit_NCAAB_testDec26, F3_audit_NHL_testDec26, NBA_hist_F1_test24-25, NBA_hist_F2_test25-26, NCAAB_F3_testDec26, NCAAB_hist_F2_test25-26 |


## Gates and limitations

- Promotion rule: OOS improvement surviving date-clustered 95% CI (lower>0) and BH q<=0.05 across folds and filters; EDGE additionally requires executable F3 real-ask ROI CI lower>0.
- EDGE=False; DEPLOYABLE_FIX=False.

- Historical NBA alt rungs use translated market-implied probabilities (fair==ask, non-executable) from fs_nba_base; no executable historical alt asks exist locally. Probability-only tests; no ROI/EDGE claim from them.
- NFL/NHL historical 80c+ alt samples are thin and season-unbalanced (NFL ask>=0.80: 1172/750/10 across 2023-24..2025-26; NHL: 522/12/2), so F2 NFL/NHL is not estimable; NFL/NHL F1 tests have wide CIs.
- NCAAB contracts are game-level (spread/total/moneyline): player noise floor and player-SD margin are not applicable.
- F3 NHL has 14 ET dates (<15 per-cell date gate) and is reported as diagnostic only.
- Player TE is computed from prior game stat histories (NBA 30-game arrays; NFL/NHL game logs capped 30); minutes/injury-history arrays are not present in the derived panels, so role-change noise uses recent-form stat jumps.
- f3_audit has a single provided model probability (no component spread); NBA F3 disagreement uses the FBQ-258 ensemble sigma_ens/va_width subset.

## Guardrails and artifacts

- universe: alt legs priced 80c+ (ask >= 0.80)
- synthetic_ask_ru: NBA historical alt rungs use translated market-implied probabilities (fair==ask, non-executable); probability/calibration tests only; zero ROI/EDGE claims from translated_main_fair rows.
- real_ask_f3: Dec-2026 F3 audit + NCAAB legs use real Kalshi asks (spread<=0.05 for f3_audit; exact ceil taker fee in ROI diagnostics).
- et_slate_date: F3 dates are ET slate dates from game_start_utc via America/New_York; Nov 28-29 excluded.
- maker_roi_claims: none made; maker_fill_simulator not invoked.
- sqlite_opened: 0

- script: `research/freebuff_runs/fbq666_decorrelation_disagreement_noise_floor_alt_anchors.py`
- json: `research/freebuff_runs/fbq666_decorrelation_disagreement_noise_floor_alt_anchors.json`
- markdown: `research/freebuff_runs/fbq666_decorrelation_disagreement_noise_floor_alt_anchors.md`
