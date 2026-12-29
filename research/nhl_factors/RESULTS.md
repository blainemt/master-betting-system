# NHL factor study results

**Verdict: NO PRODUCTION SHIP.** No original situational factor or combined model qualifies. SOG research calibration improves; points calibration fails. Production probabilities and list ordering are untouched.

The unified BH family contains 69 hypotheses at q=0.10; missing hypotheses remain in the family with p=1. Research calibration survivors: R2-SOG-C1, R2-SOG-poisson. No production survivors.

## Data and validity

Cached completed games: 4084; close ML coverage: 4084. Referee-feature coverage: 0.081538. Prop modal contracts: 12508. Duplicate contracts: 0; missing paired-book median: 0; pushes: 0; projection as-of violations: 0. Mean-to-median correction changed 0 prop baselines.

| Season start | Games | ML closes | SOG contracts | Points contracts |
|---|---:|---:|---:|---:|
| 2023 | 1312 | 1312 | 1383 | 1465 |
| 2024 | 1312 | 1312 | 1392 | 1498 |
| 2025 | 1312 | 1312 | 1387 | 1537 |
| 2026 | 148 | 148 | 1668 | 2178 |

Training uses earlier seasons; selection uses season-start 2024; confirmation uses 2025 onward. These seasons were exposed in related prior studies, so this is time-split OOS, not a fresh blind holdout. Cached ESPN closes exclude live providers; prop prices are latest-book pregame closing proxies, not guaranteed executable final closes. Median probabilities use paired-book no-vig values at the exact strike. ROI uses median decimal prices, which are synthetic consensus prices.

Target-game starter, dressed lineup, and referee identities are CTK assumptions read retrospectively. They lack historical publication clocks; historical prop quotes may predate news. All associated tests are conditional research, not deployable historical availability evidence. Missing features are not silently observed zeros; combined models use training-derived imputation. Referee coverage limits that family.

Audit corrections after preliminary outputs: median versus mean market probabilities; paper factors restricted to top signed tercile. Corrections frozen before the final rerun, with no outcome-driven alternative selected. Pre-execution corrections: restore P15; empirical null-centered bootstrap tails; confirmatory primary p-values; remove shootout-only added goal for regulation modeling. `opp_ewm10` was mislabelled opponent allowance and both hypotheses are unavailable, retained at p=1. Full history is in PREREG_R2.md.

Goals prices, timestamped GSAx, confirmed same-day PP1/line promotions, and real historical alt prices are unavailable. Lagged PP share is a role proxy. Individual Corsi/Fenwick, shot-rate and line-overlap extensions remain in the separate shot-rate research scope specified by FEATURES.md; no claim those tests were run here.

## Proper scores on identical confirmatory rows

| Market | Candidate | N | Brier | Log loss | ECE |
|---|---|---:|---:|---:|---:|
| ML | p | 1460 | 0.242747 | 0.678231 | 0.026107 |
| ML | ridge | 1460 | 0.245903 | 0.684942 | 0.044675 |
| ML | gbm | 1460 | 0.246327 | 0.685933 | 0.040969 |
| TOT | p | 1460 | 0.249047 | 0.691241 | 0.008531 |
| TOT | ridge | 1460 | 0.254529 | 0.702405 | 0.051956 |
| TOT | gbm | 1460 | 0.257273 | 0.708140 | 0.068097 |
| PL | p | 1460 | 0.217060 | 0.625517 | 0.034834 |
| PL | ridge | 1460 | 0.225459 | 0.642974 | 0.081035 |
| PL | gbm | 1460 | 0.226846 | 0.645911 | 0.069356 |
| SOG | p | 3055 | 0.246455 | 0.686001 | 0.020025 |
| SOG | ridge | 3055 | 0.248358 | 0.690114 | 0.018744 |
| SOG | gbm | 3055 | 0.251116 | 0.695811 | 0.036565 |
| SOG | C1 | 3055 | 0.250866 | 0.695696 | 0.044681 |
| SOG | C2 | 3055 | 0.246070 | 0.685217 | 0.011216 |
| PTS | p | 3715 | 0.230353 | 0.652201 | 0.030958 |
| PTS | ridge | 3715 | 0.233012 | 0.657771 | 0.016542 |
| PTS | gbm | 3715 | 0.235915 | 0.663723 | 0.027105 |
| PTS | C1 | 3715 | 0.231348 | 0.654521 | 0.019651 |
| PTS | C2 | 3715 | 0.229678 | 0.650677 | 0.012728 |
| ML-standalone | p | 1460 | 0.242747 | 0.678231 | 0.026107 |
| ML-standalone | sa | 1460 | 0.246851 | 0.686797 | 0.031827 |
| TOT-standalone | p | 1460 | 0.249047 | 0.691241 | 0.008531 |
| TOT-standalone | sa | 1460 | 0.252001 | 0.697187 | 0.030181 |
| PL-standalone | p | 1460 | 0.217060 | 0.625517 | 0.034834 |
| PL-standalone | sa | 1460 | 0.220725 | 0.633555 | 0.034970 |

Smaller is better. Combined feature models fail the proper-score gates; no probability mapping is fitted or shipped from single-factor association. Selection scores and every reliability cell are in results.json.

## Factor tests and paper gates

| Test | Market | Selection corr | Confirm N | Confirm corr | p | BH q | Paper N | ROI | ROI CI | Confirm ROI | GO |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| G01 | ML | 0.053600 | 1460 | 0.015216 | 0.256372 | 1.000000 | 800 | 0.045442 | [-0.013564, 0.104543] | 0.025392 | no |
| G02 | ML | 0.047122 | 1460 | 0.013896 | 0.300850 | 1.000000 | 444 | 0.047912 | [-0.031241, 0.124714] | 0.036167 | no |
| G03 | TOT | -0.033742 | 1460 | -0.031404 | 0.894553 | 1.000000 | 734 | -0.096760 | [-0.171316, -0.027095] | -0.059960 | no |
| G04 | ML | -0.026054 | 1460 | -0.005429 | 0.584208 | 1.000000 | 40 | -0.158907 | [-0.435723, 0.127309] | -0.196856 | no |
| G05 | ML | -0.000460 | 1289 | 0.012431 | 0.338331 | 1.000000 | 655 | 0.004900 | [-0.064706, 0.072452] | 0.002882 | no |
| G06 | TOT | -0.000036 | 1289 | -0.002548 | 0.515242 | 1.000000 | 346 | -0.059615 | [-0.155348, 0.037145] | -0.045865 | no |
| G07 | ML | -0.039630 | 1455 | -0.030064 | 0.888556 | 1.000000 | 304 | -0.054654 | [-0.159488, 0.056571] | -0.050788 | no |
| G08 | ML | -0.027337 | 1455 | -0.014926 | 0.726137 | 1.000000 | 921 | -0.035364 | [-0.093668, 0.023638] | -0.069525 | no |
| G09 | ML | 0.045022 | 1460 | 0.004205 | 0.423288 | 1.000000 | 890 | -0.004407 | [-0.068897, 0.056991] | -0.057843 | no |
| G10 | ML | -0.027286 | 1460 | 0.024766 | 0.181409 | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| G11 | ML | 0.034978 | 1460 | 0.003675 | 0.442779 | 1.000000 | 418 | -0.003767 | [-0.085367, 0.079319] | -0.021826 | no |
| G12 | TOT | 0.028280 | 1460 | -0.007170 | 0.583708 | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| G13 | TOT | unavailable | 0 | unavailable | unavailable | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| G14 | TOT | -0.025182 | 1460 | 0.000426 | 0.502749 | 1.000000 | 552 | -0.105486 | [-0.179788, -0.022956] | -0.055454 | no |
| G15 | PL | 0.005998 | 1460 | 0.030812 | 0.118941 | 1.000000 | 818 | -0.032846 | [-0.117947, 0.058473] | -0.101488 | no |
| G16 | ML | -0.003883 | 1460 | -0.039517 | 0.914043 | 1.000000 | 968 | -0.030568 | [-0.085178, 0.022206] | -0.053078 | no |
| G17 | ML | 0.044916 | 1460 | 0.033141 | 0.089455 | 0.931034 | 1005 | 0.018128 | [-0.037693, 0.076315] | -0.040349 | no |
| G18 | TOT | 0.000567 | 1460 | 0.063021 | 0.005497 | 0.126437 | 744 | -0.024669 | [-0.094441, 0.043189] | 0.040328 | no |
| G19 | ML | 0.014307 | 1352 | 0.026491 | 0.176912 | 1.000000 | 842 | 0.018538 | [-0.049803, 0.085271] | -0.018634 | no |
| G20 | ML | 0.019339 | 1460 | 0.028749 | 0.143928 | 1.000000 | 868 | 0.014532 | [-0.047614, 0.075405] | -0.005457 | no |
| G21 | ML | 0.000395 | 1460 | -0.020744 | 0.789105 | 1.000000 | 862 | -0.016350 | [-0.078149, 0.046730] | -0.037298 | no |
| G22 | TOT | -0.002299 | 1460 | -0.014372 | 0.703148 | 1.000000 | 1257 | -0.042963 | [-0.095491, 0.006904] | -0.041168 | no |
| G23 | TOT | -0.078606 | 1460 | -0.012773 | 0.682159 | 1.000000 | 340 | -0.063938 | [-0.166713, 0.040986] | -0.045977 | no |
| G24 | ML | -0.016301 | 1460 | -0.023935 | 0.840080 | 1.000000 | 863 | -0.041973 | [-0.096701, 0.013220] | -0.085083 | no |
| G25 | ML | 0.003939 | 1460 | 0.016925 | 0.502249 | 1.000000 | 900 | 0.014373 | [-0.050933, 0.083257] | -0.027469 | no |
| G26 | PL | 0.028606 | 1460 | -0.015603 | 0.717141 | 1.000000 | 1018 | -0.084831 | [-0.163558, -0.000851] | -0.163598 | no |
| P01 | SOG | -0.033078 | 3040 | 0.011953 | 0.239380 | 1.000000 | 1768 | -0.090778 | [-0.139031, -0.045694] | -0.080032 | no |
| P02 | SOG | -0.000931 | 3055 | 0.006655 | 0.357821 | 1.000000 | 1572 | -0.084094 | [-0.132745, -0.036646] | -0.064333 | no |
| P03 | PTS | -0.019826 | 3715 | 0.008975 | 0.307846 | 1.000000 | 1704 | -0.115385 | [-0.170387, -0.058891] | -0.119897 | no |
| P04 | SOG | -0.012911 | 3055 | 0.004966 | 0.392304 | 1.000000 | 1101 | -0.095408 | [-0.149037, -0.040336] | -0.069938 | no |
| P05 | PTS | 0.010800 | 3715 | -0.020785 | 0.818091 | 1.000000 | 1225 | -0.064963 | [-0.140674, 0.007266] | -0.083964 | no |
| P06 | PTS | unavailable | 0 | unavailable | unavailable | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| P07 | SOG | unavailable | 0 | unavailable | unavailable | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| P08 | SOG | -0.010243 | 3055 | -0.016024 | 0.833083 | 1.000000 | 2143 | -0.095699 | [-0.134412, -0.056699] | -0.100726 | no |
| P09 | PTS | 0.013480 | 3715 | -0.012189 | 0.687156 | 1.000000 | 40 | -0.203188 | [-0.656947, 0.223734] | -0.268074 | no |
| P10 | PTS | -0.018308 | 3715 | 0.006254 | 0.398301 | 1.000000 | 1242 | -0.157686 | [-0.232310, -0.084367] | -0.180876 | no |
| P11 | SOG | -0.071228 | 3055 | 0.022609 | 0.094453 | 0.931034 | 1097 | -0.092297 | [-0.150156, -0.037567] | -0.054095 | no |
| P12 | PTS | 0.002913 | 2626 | -0.002407 | 0.557221 | 1.000000 | 1464 | -0.097238 | [-0.158405, -0.039924] | -0.136538 | no |
| P13 | SOG | -0.008835 | 1881 | 0.009073 | 0.354823 | 1.000000 | 719 | -0.114856 | [-0.181567, -0.047409] | -0.094216 | no |
| P14 | PTS | 0.018901 | 3715 | 0.043177 | 0.030485 | 0.525862 | 0 | unavailable | unavailable | unavailable | no |
| P15 | PTS | -0.056539 | 3697 | 0.002777 | 0.464768 | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| R2-SOG-TOI | SOG | 0.014157 | 3055 | 0.016365 | 0.167416 | 1.000000 | 1346 | -0.089706 | [-0.139467, -0.043043] | -0.075236 | no |
| R2-SOG-PPshare | SOG | -0.023864 | 2251 | -0.024577 | 0.918541 | 1.000000 | 1208 | -0.148062 | [-0.202635, -0.093838] | -0.144421 | no |
| R2-SOG-PPtoi | SOG | -0.014452 | 3055 | 0.002734 | 0.431284 | 1.000000 | 1329 | -0.103073 | [-0.154968, -0.053059] | -0.089149 | no |
| R2-SOG-Home | SOG | -0.041898 | 3055 | -0.002612 | 0.568216 | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| R2-SOG-OppAllowance | SOG | unavailable | 0 | unavailable | 1.000000 | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| R2-PTS-TOI | PTS | -0.048966 | 3715 | 0.025860 | 0.085957 | 0.931034 | 1576 | -0.107853 | [-0.167244, -0.052046] | -0.104947 | no |
| R2-PTS-PPshare | PTS | -0.026274 | 2697 | -0.018789 | 0.817591 | 1.000000 | 1280 | -0.151897 | [-0.214101, -0.088954] | -0.176610 | no |
| R2-PTS-PPtoi | PTS | -0.047200 | 3715 | 0.005927 | 0.368816 | 1.000000 | 1408 | -0.143135 | [-0.200217, -0.083501] | -0.126553 | no |
| R2-PTS-Home | PTS | -0.031234 | 3715 | 0.003187 | 0.461269 | 1.000000 | 0 | unavailable | unavailable | unavailable | no |
| R2-PTS-OppAllowance | PTS | unavailable | 0 | unavailable | 1.000000 | 1.000000 | 0 | unavailable | unavailable | unavailable | no |

No factor passes the original combined significance/profit gates. Positive descriptive associations are not probability adjustments. Open-to-close associations and gap buckets are in results.json.

## Combined confirmatory tests

| Test | N | Market minus model log loss | CI | Market minus model Brier | BH q |
|---|---:|---:|---|---:|---:|
| C-ML-RIDGE | 1460 | -0.006712 | [-0.014289306629562832, 0.0005950466627410797] | -0.003156 | 1.000000 |
| C-ML-GBM | 1460 | -0.007703 | [-0.015709334930232962, 0.0004133177827426058] | -0.003580 | 1.000000 |
| C-TOT-RIDGE | 1460 | -0.011164 | [-0.017047911885555298, -0.0048928766010840384] | -0.005483 | 1.000000 |
| C-TOT-GBM | 1460 | -0.016899 | [-0.02449086209359661, -0.00927665394369777] | -0.008226 | 1.000000 |
| C-PL-RIDGE | 1460 | -0.017458 | [-0.025136365262659242, -0.00947961040866415] | -0.008399 | 1.000000 |
| C-PL-GBM | 1460 | -0.020394 | [-0.02886582176164938, -0.011772193760826567] | -0.009786 | 1.000000 |
| C-SOG-RIDGE | 3055 | -0.004112 | [-0.008303966551664762, -2.1533946072311555e-05] | -0.001903 | 1.000000 |
| C-SOG-GBM | 3055 | -0.009810 | [-0.015564657596390427, -0.004196591539377989] | -0.004661 | 1.000000 |
| C-PTS-RIDGE | 3715 | -0.005569 | [-0.01028203174513198, -0.0005230299385439615] | -0.002659 | 1.000000 |
| C-PTS-GBM | 3715 | -0.011522 | [-0.01921666133062303, -0.004604949795254457] | -0.005562 | 1.000000 |

## Probability calibration

| Baseline | Fit N | Confirm N | Method | Raw Brier | Cal Brier | Raw LL | Cal LL | Raw ECE | Cal ECE | BH q | Research pass |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| R2-SOG-C1 | 2775 | 3055 | isotonic | 0.250866 | 0.247218 | 0.695696 | 0.687589 | 0.044681 | 0.010063 | 0.068966 | True |
| R2-SOG-C2 | 2775 | 3055 | logistic | 0.246070 | 0.246207 | 0.685217 | 0.685516 | 0.011216 | 0.008537 | 1.000000 | False |
| R2-SOG-poisson | 2775 | 3055 | logistic | 0.251034 | 0.247362 | 0.696180 | 0.687852 | 0.043076 | 0.014737 | 0.068966 | True |
| R2-PTS-C1 | 2963 | 3715 | logistic | 0.231348 | 0.241555 | 0.654521 | 0.676186 | 0.019651 | 0.053286 | 1.000000 | False |
| R2-PTS-C2 | 2963 | 3715 | logistic | 0.229678 | 0.232159 | 0.650677 | 0.656485 | 0.012728 | 0.040628 | 1.000000 | False |
| R2-PTS-poisson | 2963 | 3715 | logistic | 0.231532 | 0.241458 | 0.654894 | 0.675989 | 0.023463 | 0.053565 | 1.000000 | False |
| R2-SOG-served | 1385 | 1383 | logistic | 0.246148 | 0.245901 | 0.685494 | 0.684900 | 0.034977 | 0.016406 | 1.000000 | False |
| R2-PTS-served | 1498 | 1537 | logistic | 0.240437 | 0.240900 | 0.673772 | 0.674705 | 0.051613 | 0.055832 | 1.000000 | False |

C1 is cached NB research projection; C2 is cached market-anchored research projection. Neither is relabelled as the production Model %. Served replay uses retained fold-fitted v3 probability arrays at exact saved fixed strikes, joined to real modal contracts. Final-bundle distribution parameters were found to include confirmatory dates, so the preliminary mean-based replay was discarded. No interpolation or final parameters enter the reported replay. This tests the raw production family, not improvement over the current incumbent tail calibration. It covers only seasons and strikes present in those OOF arrays, narrower than the projection cache. Production also has a separate `engine.tail_runtime` calibrator; the assumption that points is necessarily raw today is unsafe. No existing tail-calibration artifact was changed.

## Alt-ladder audit

Training-only dispersion: 0.993201; cluster-bootstrap CI [0.9455757127200815, 1.0408790063743523]; supports NB: False. MA-NB is not evaluated because the training dispersion gate fails.

| Model | Period | Games | Pooled legs | Brier | LL | High-confidence N | Predicted | Realized |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| MA | selection2024 | 1312 | 36736 | 0.164653 | 0.499646 | 17050 | 0.890804 | 0.882639 |
| MA | confirmation2025plus | 1460 | 40880 | 0.161941 | 0.492184 | 18911 | 0.888052 | 0.888266 |
| SA | selection2024 | 1312 | 36736 | 0.167080 | 0.505626 | 17042 | 0.884011 | 0.877127 |
| SA | confirmation2025plus | 1460 | 40880 | 0.163728 | 0.496767 | 18846 | 0.884771 | 0.883901 |

Pooled thresholds overlap and are dependent; they are descriptive, not an independent-bet sample. Per-threshold Brier, log loss and reliability with N are in ladder_scores.json and results.json. No historical alt-price ROI or deployment claim is possible.

## Reliability: all confirmatory model probabilities

| Market | Model | Bucket | N | Mean prediction | Hit rate |
|---|---|---|---:|---:|---:|
| ML | p | 0.0–0.1 | 0 | unavailable | unavailable |
| ML | p | 0.1–0.2 | 0 | unavailable | unavailable |
| ML | p | 0.2–0.3 | 7 | 0.268923 | 0.142857 |
| ML | p | 0.3–0.4 | 96 | 0.366177 | 0.406250 |
| ML | p | 0.4–0.5 | 401 | 0.455361 | 0.468828 |
| ML | p | 0.5–0.6 | 608 | 0.549614 | 0.511513 |
| ML | p | 0.6–0.7 | 282 | 0.635239 | 0.641844 |
| ML | p | 0.7–0.8 | 66 | 0.727903 | 0.772727 |
| ML | p | 0.8–0.9 | 0 | unavailable | unavailable |
| ML | p | 0.9–1.0 | 0 | unavailable | unavailable |
| ML | ridge | 0.0–0.1 | 0 | unavailable | unavailable |
| ML | ridge | 0.1–0.2 | 0 | unavailable | unavailable |
| ML | ridge | 0.2–0.3 | 15 | 0.270510 | 0.400000 |
| ML | ridge | 0.3–0.4 | 102 | 0.362038 | 0.401961 |
| ML | ridge | 0.4–0.5 | 309 | 0.457014 | 0.478964 |
| ML | ridge | 0.5–0.6 | 504 | 0.548711 | 0.511905 |
| ML | ridge | 0.6–0.7 | 417 | 0.643876 | 0.568345 |
| ML | ridge | 0.7–0.8 | 106 | 0.733073 | 0.716981 |
| ML | ridge | 0.8–0.9 | 7 | 0.810804 | 0.714286 |
| ML | ridge | 0.9–1.0 | 0 | unavailable | unavailable |
| ML | gbm | 0.0–0.1 | 0 | unavailable | unavailable |
| ML | gbm | 0.1–0.2 | 1 | 0.172012 | 1.000000 |
| ML | gbm | 0.2–0.3 | 10 | 0.275537 | 0.400000 |
| ML | gbm | 0.3–0.4 | 111 | 0.368669 | 0.459459 |
| ML | gbm | 0.4–0.5 | 331 | 0.455426 | 0.447130 |
| ML | gbm | 0.5–0.6 | 535 | 0.549619 | 0.515888 |
| ML | gbm | 0.6–0.7 | 344 | 0.641476 | 0.569767 |
| ML | gbm | 0.7–0.8 | 108 | 0.737254 | 0.722222 |
| ML | gbm | 0.8–0.9 | 20 | 0.820990 | 0.850000 |
| ML | gbm | 0.9–1.0 | 0 | unavailable | unavailable |
| TOT | p | 0.0–0.1 | 0 | unavailable | unavailable |
| TOT | p | 0.1–0.2 | 0 | unavailable | unavailable |
| TOT | p | 0.2–0.3 | 0 | unavailable | unavailable |
| TOT | p | 0.3–0.4 | 0 | unavailable | unavailable |
| TOT | p | 0.4–0.5 | 679 | 0.470758 | 0.466863 |
| TOT | p | 0.5–0.6 | 781 | 0.531613 | 0.544174 |
| TOT | p | 0.6–0.7 | 0 | unavailable | unavailable |
| TOT | p | 0.7–0.8 | 0 | unavailable | unavailable |
| TOT | p | 0.8–0.9 | 0 | unavailable | unavailable |
| TOT | p | 0.9–1.0 | 0 | unavailable | unavailable |
| TOT | ridge | 0.0–0.1 | 0 | unavailable | unavailable |
| TOT | ridge | 0.1–0.2 | 0 | unavailable | unavailable |
| TOT | ridge | 0.2–0.3 | 4 | 0.275609 | 0.500000 |
| TOT | ridge | 0.3–0.4 | 170 | 0.374427 | 0.529412 |
| TOT | ridge | 0.4–0.5 | 733 | 0.454912 | 0.497954 |
| TOT | ridge | 0.5–0.6 | 517 | 0.537208 | 0.518375 |
| TOT | ridge | 0.6–0.7 | 33 | 0.621428 | 0.424242 |
| TOT | ridge | 0.7–0.8 | 3 | 0.727106 | 1.000000 |
| TOT | ridge | 0.8–0.9 | 0 | unavailable | unavailable |
| TOT | ridge | 0.9–1.0 | 0 | unavailable | unavailable |
| TOT | gbm | 0.0–0.1 | 0 | unavailable | unavailable |
| TOT | gbm | 0.1–0.2 | 0 | unavailable | unavailable |
| TOT | gbm | 0.2–0.3 | 1 | 0.277675 | 1.000000 |
| TOT | gbm | 0.3–0.4 | 139 | 0.375232 | 0.532374 |
| TOT | gbm | 0.4–0.5 | 718 | 0.453525 | 0.512535 |
| TOT | gbm | 0.5–0.6 | 507 | 0.537369 | 0.500986 |
| TOT | gbm | 0.6–0.7 | 87 | 0.635854 | 0.471264 |
| TOT | gbm | 0.7–0.8 | 8 | 0.715196 | 0.500000 |
| TOT | gbm | 0.8–0.9 | 0 | unavailable | unavailable |
| TOT | gbm | 0.9–1.0 | 0 | unavailable | unavailable |
| PL | p | 0.0–0.1 | 0 | unavailable | unavailable |
| PL | p | 0.1–0.2 | 0 | unavailable | unavailable |
| PL | p | 0.2–0.3 | 120 | 0.294617 | 0.225000 |
| PL | p | 0.3–0.4 | 1000 | 0.345028 | 0.306000 |
| PL | p | 0.4–0.5 | 279 | 0.432948 | 0.422939 |
| PL | p | 0.5–0.6 | 60 | 0.532227 | 0.533333 |
| PL | p | 0.6–0.7 | 1 | 0.616438 | 0.000000 |
| PL | p | 0.7–0.8 | 0 | unavailable | unavailable |
| PL | p | 0.8–0.9 | 0 | unavailable | unavailable |
| PL | p | 0.9–1.0 | 0 | unavailable | unavailable |
| PL | ridge | 0.0–0.1 | 0 | unavailable | unavailable |
| PL | ridge | 0.1–0.2 | 10 | 0.167764 | 0.000000 |
| PL | ridge | 0.2–0.3 | 175 | 0.268251 | 0.331429 |
| PL | ridge | 0.3–0.4 | 632 | 0.353042 | 0.291139 |
| PL | ridge | 0.4–0.5 | 446 | 0.440886 | 0.338565 |
| PL | ridge | 0.5–0.6 | 154 | 0.539737 | 0.448052 |
| PL | ridge | 0.6–0.7 | 43 | 0.644180 | 0.488372 |
| PL | ridge | 0.7–0.8 | 0 | unavailable | unavailable |
| PL | ridge | 0.8–0.9 | 0 | unavailable | unavailable |
| PL | ridge | 0.9–1.0 | 0 | unavailable | unavailable |
| PL | gbm | 0.0–0.1 | 0 | unavailable | unavailable |
| PL | gbm | 0.1–0.2 | 4 | 0.178351 | 0.250000 |
| PL | gbm | 0.2–0.3 | 153 | 0.275225 | 0.287582 |
| PL | gbm | 0.3–0.4 | 639 | 0.353173 | 0.320814 |
| PL | gbm | 0.4–0.5 | 495 | 0.441485 | 0.335354 |
| PL | gbm | 0.5–0.6 | 145 | 0.535643 | 0.358621 |
| PL | gbm | 0.6–0.7 | 24 | 0.633430 | 0.625000 |
| PL | gbm | 0.7–0.8 | 0 | unavailable | unavailable |
| PL | gbm | 0.8–0.9 | 0 | unavailable | unavailable |
| PL | gbm | 0.9–1.0 | 0 | unavailable | unavailable |
| SOG | p | 0.0–0.1 | 0 | unavailable | unavailable |
| SOG | p | 0.1–0.2 | 0 | unavailable | unavailable |
| SOG | p | 0.2–0.3 | 0 | unavailable | unavailable |
| SOG | p | 0.3–0.4 | 199 | 0.387116 | 0.321608 |
| SOG | p | 0.4–0.5 | 1376 | 0.451253 | 0.452762 |
| SOG | p | 0.5–0.6 | 1296 | 0.546193 | 0.512346 |
| SOG | p | 0.6–0.7 | 184 | 0.613045 | 0.625000 |
| SOG | p | 0.7–0.8 | 0 | unavailable | unavailable |
| SOG | p | 0.8–0.9 | 0 | unavailable | unavailable |
| SOG | p | 0.9–1.0 | 0 | unavailable | unavailable |
| SOG | ridge | 0.0–0.1 | 0 | unavailable | unavailable |
| SOG | ridge | 0.1–0.2 | 0 | unavailable | unavailable |
| SOG | ridge | 0.2–0.3 | 15 | 0.289669 | 0.333333 |
| SOG | ridge | 0.3–0.4 | 549 | 0.366920 | 0.435337 |
| SOG | ridge | 0.4–0.5 | 1392 | 0.451060 | 0.451149 |
| SOG | ridge | 0.5–0.6 | 956 | 0.543726 | 0.535565 |
| SOG | ridge | 0.6–0.7 | 117 | 0.621004 | 0.581197 |
| SOG | ridge | 0.7–0.8 | 14 | 0.745830 | 0.428571 |
| SOG | ridge | 0.8–0.9 | 12 | 0.835081 | 0.666667 |
| SOG | ridge | 0.9–1.0 | 0 | unavailable | unavailable |
| SOG | gbm | 0.0–0.1 | 0 | unavailable | unavailable |
| SOG | gbm | 0.1–0.2 | 0 | unavailable | unavailable |
| SOG | gbm | 0.2–0.3 | 46 | 0.266102 | 0.456522 |
| SOG | gbm | 0.3–0.4 | 400 | 0.362271 | 0.442500 |
| SOG | gbm | 0.4–0.5 | 1351 | 0.454943 | 0.462620 |
| SOG | gbm | 0.5–0.6 | 1036 | 0.542660 | 0.505792 |
| SOG | gbm | 0.6–0.7 | 211 | 0.631955 | 0.535545 |
| SOG | gbm | 0.7–0.8 | 11 | 0.722256 | 0.545455 |
| SOG | gbm | 0.8–0.9 | 0 | unavailable | unavailable |
| SOG | gbm | 0.9–1.0 | 0 | unavailable | unavailable |
| SOG | C1 | 0.0–0.1 | 0 | unavailable | unavailable |
| SOG | C1 | 0.1–0.2 | 9 | 0.174537 | 0.222222 |
| SOG | C1 | 0.2–0.3 | 202 | 0.269096 | 0.415842 |
| SOG | C1 | 0.3–0.4 | 857 | 0.354927 | 0.434072 |
| SOG | C1 | 0.4–0.5 | 1120 | 0.449068 | 0.474107 |
| SOG | C1 | 0.5–0.6 | 753 | 0.541983 | 0.547145 |
| SOG | C1 | 0.6–0.7 | 114 | 0.628699 | 0.570175 |
| SOG | C1 | 0.7–0.8 | 0 | unavailable | unavailable |
| SOG | C1 | 0.8–0.9 | 0 | unavailable | unavailable |
| SOG | C1 | 0.9–1.0 | 0 | unavailable | unavailable |
| SOG | C2 | 0.0–0.1 | 0 | unavailable | unavailable |
| SOG | C2 | 0.1–0.2 | 0 | unavailable | unavailable |
| SOG | C2 | 0.2–0.3 | 0 | unavailable | unavailable |
| SOG | C2 | 0.3–0.4 | 458 | 0.378930 | 0.386463 |
| SOG | C2 | 0.4–0.5 | 1424 | 0.450680 | 0.462781 |
| SOG | C2 | 0.5–0.6 | 1132 | 0.544591 | 0.533569 |
| SOG | C2 | 0.6–0.7 | 41 | 0.607177 | 0.634146 |
| SOG | C2 | 0.7–0.8 | 0 | unavailable | unavailable |
| SOG | C2 | 0.8–0.9 | 0 | unavailable | unavailable |
| SOG | C2 | 0.9–1.0 | 0 | unavailable | unavailable |
| PTS | p | 0.0–0.1 | 0 | unavailable | unavailable |
| PTS | p | 0.1–0.2 | 54 | 0.176512 | 0.074074 |
| PTS | p | 0.2–0.3 | 239 | 0.261703 | 0.225941 |
| PTS | p | 0.3–0.4 | 1158 | 0.355803 | 0.318653 |
| PTS | p | 0.4–0.5 | 1052 | 0.443509 | 0.428707 |
| PTS | p | 0.5–0.6 | 832 | 0.547931 | 0.510817 |
| PTS | p | 0.6–0.7 | 380 | 0.630153 | 0.600000 |
| PTS | p | 0.7–0.8 | 0 | unavailable | unavailable |
| PTS | p | 0.8–0.9 | 0 | unavailable | unavailable |
| PTS | p | 0.9–1.0 | 0 | unavailable | unavailable |
| PTS | ridge | 0.0–0.1 | 0 | unavailable | unavailable |
| PTS | ridge | 0.1–0.2 | 54 | 0.176312 | 0.092593 |
| PTS | ridge | 0.2–0.3 | 403 | 0.265085 | 0.265509 |
| PTS | ridge | 0.3–0.4 | 1148 | 0.351530 | 0.344948 |
| PTS | ridge | 0.4–0.5 | 1063 | 0.447225 | 0.444967 |
| PTS | ridge | 0.5–0.6 | 779 | 0.547299 | 0.509628 |
| PTS | ridge | 0.6–0.7 | 258 | 0.632822 | 0.569767 |
| PTS | ridge | 0.7–0.8 | 10 | 0.718970 | 0.600000 |
| PTS | ridge | 0.8–0.9 | 0 | unavailable | unavailable |
| PTS | ridge | 0.9–1.0 | 0 | unavailable | unavailable |
| PTS | gbm | 0.0–0.1 | 0 | unavailable | unavailable |
| PTS | gbm | 0.1–0.2 | 152 | 0.170460 | 0.184211 |
| PTS | gbm | 0.2–0.3 | 438 | 0.255763 | 0.271689 |
| PTS | gbm | 0.3–0.4 | 901 | 0.351540 | 0.364040 |
| PTS | gbm | 0.4–0.5 | 1114 | 0.450601 | 0.441652 |
| PTS | gbm | 0.5–0.6 | 798 | 0.542664 | 0.508772 |
| PTS | gbm | 0.6–0.7 | 288 | 0.639115 | 0.503472 |
| PTS | gbm | 0.7–0.8 | 24 | 0.720271 | 0.541667 |
| PTS | gbm | 0.8–0.9 | 0 | unavailable | unavailable |
| PTS | gbm | 0.9–1.0 | 0 | unavailable | unavailable |
| PTS | C1 | 0.0–0.1 | 3 | 0.076722 | 0.000000 |
| PTS | C1 | 0.1–0.2 | 100 | 0.169592 | 0.210000 |
| PTS | C1 | 0.2–0.3 | 503 | 0.258595 | 0.262425 |
| PTS | C1 | 0.3–0.4 | 980 | 0.353381 | 0.351020 |
| PTS | C1 | 0.4–0.5 | 895 | 0.445024 | 0.423464 |
| PTS | C1 | 0.5–0.6 | 949 | 0.549249 | 0.505796 |
| PTS | C1 | 0.6–0.7 | 284 | 0.625601 | 0.612676 |
| PTS | C1 | 0.7–0.8 | 1 | 0.709983 | 1.000000 |
| PTS | C1 | 0.8–0.9 | 0 | unavailable | unavailable |
| PTS | C1 | 0.9–1.0 | 0 | unavailable | unavailable |
| PTS | C2 | 0.0–0.1 | 0 | unavailable | unavailable |
| PTS | C2 | 0.1–0.2 | 71 | 0.171859 | 0.084507 |
| PTS | C2 | 0.2–0.3 | 375 | 0.264954 | 0.240000 |
| PTS | C2 | 0.3–0.4 | 1288 | 0.351654 | 0.344720 |
| PTS | C2 | 0.4–0.5 | 961 | 0.445247 | 0.449532 |
| PTS | C2 | 0.5–0.6 | 783 | 0.547801 | 0.524904 |
| PTS | C2 | 0.6–0.7 | 237 | 0.621316 | 0.624473 |
| PTS | C2 | 0.7–0.8 | 0 | unavailable | unavailable |
| PTS | C2 | 0.8–0.9 | 0 | unavailable | unavailable |
| PTS | C2 | 0.9–1.0 | 0 | unavailable | unavailable |
| ML-standalone | p | 0.0–0.1 | 0 | unavailable | unavailable |
| ML-standalone | p | 0.1–0.2 | 0 | unavailable | unavailable |
| ML-standalone | p | 0.2–0.3 | 7 | 0.268923 | 0.142857 |
| ML-standalone | p | 0.3–0.4 | 96 | 0.366177 | 0.406250 |
| ML-standalone | p | 0.4–0.5 | 401 | 0.455361 | 0.468828 |
| ML-standalone | p | 0.5–0.6 | 608 | 0.549614 | 0.511513 |
| ML-standalone | p | 0.6–0.7 | 282 | 0.635239 | 0.641844 |
| ML-standalone | p | 0.7–0.8 | 66 | 0.727903 | 0.772727 |
| ML-standalone | p | 0.8–0.9 | 0 | unavailable | unavailable |
| ML-standalone | p | 0.9–1.0 | 0 | unavailable | unavailable |
| ML-standalone | sa | 0.0–0.1 | 0 | unavailable | unavailable |
| ML-standalone | sa | 0.1–0.2 | 0 | unavailable | unavailable |
| ML-standalone | sa | 0.2–0.3 | 0 | unavailable | unavailable |
| ML-standalone | sa | 0.3–0.4 | 0 | unavailable | unavailable |
| ML-standalone | sa | 0.4–0.5 | 131 | 0.479108 | 0.374046 |
| ML-standalone | sa | 0.5–0.6 | 1224 | 0.550182 | 0.530229 |
| ML-standalone | sa | 0.6–0.7 | 105 | 0.616373 | 0.695238 |
| ML-standalone | sa | 0.7–0.8 | 0 | unavailable | unavailable |
| ML-standalone | sa | 0.8–0.9 | 0 | unavailable | unavailable |
| ML-standalone | sa | 0.9–1.0 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.0–0.1 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.1–0.2 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.2–0.3 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.3–0.4 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.4–0.5 | 679 | 0.470758 | 0.466863 |
| TOT-standalone | p | 0.5–0.6 | 781 | 0.531613 | 0.544174 |
| TOT-standalone | p | 0.6–0.7 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.7–0.8 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.8–0.9 | 0 | unavailable | unavailable |
| TOT-standalone | p | 0.9–1.0 | 0 | unavailable | unavailable |
| TOT-standalone | sa | 0.0–0.1 | 0 | unavailable | unavailable |
| TOT-standalone | sa | 0.1–0.2 | 0 | unavailable | unavailable |
| TOT-standalone | sa | 0.2–0.3 | 0 | unavailable | unavailable |
| TOT-standalone | sa | 0.3–0.4 | 1 | 0.318938 | 0.000000 |
| TOT-standalone | sa | 0.4–0.5 | 744 | 0.471454 | 0.498656 |
| TOT-standalone | sa | 0.5–0.6 | 710 | 0.551384 | 0.519718 |
| TOT-standalone | sa | 0.6–0.7 | 5 | 0.604916 | 0.400000 |
| TOT-standalone | sa | 0.7–0.8 | 0 | unavailable | unavailable |
| TOT-standalone | sa | 0.8–0.9 | 0 | unavailable | unavailable |
| TOT-standalone | sa | 0.9–1.0 | 0 | unavailable | unavailable |
| PL-standalone | p | 0.0–0.1 | 0 | unavailable | unavailable |
| PL-standalone | p | 0.1–0.2 | 0 | unavailable | unavailable |
| PL-standalone | p | 0.2–0.3 | 120 | 0.294617 | 0.225000 |
| PL-standalone | p | 0.3–0.4 | 1000 | 0.345028 | 0.306000 |
| PL-standalone | p | 0.4–0.5 | 279 | 0.432948 | 0.422939 |
| PL-standalone | p | 0.5–0.6 | 60 | 0.532227 | 0.533333 |
| PL-standalone | p | 0.6–0.7 | 1 | 0.616438 | 0.000000 |
| PL-standalone | p | 0.7–0.8 | 0 | unavailable | unavailable |
| PL-standalone | p | 0.8–0.9 | 0 | unavailable | unavailable |
| PL-standalone | p | 0.9–1.0 | 0 | unavailable | unavailable |
| PL-standalone | sa | 0.0–0.1 | 0 | unavailable | unavailable |
| PL-standalone | sa | 0.1–0.2 | 0 | unavailable | unavailable |
| PL-standalone | sa | 0.2–0.3 | 720 | 0.264514 | 0.309722 |
| PL-standalone | sa | 0.3–0.4 | 735 | 0.328605 | 0.352381 |
| PL-standalone | sa | 0.4–0.5 | 5 | 0.406147 | 0.200000 |
| PL-standalone | sa | 0.5–0.6 | 0 | unavailable | unavailable |
| PL-standalone | sa | 0.6–0.7 | 0 | unavailable | unavailable |
| PL-standalone | sa | 0.7–0.8 | 0 | unavailable | unavailable |
| PL-standalone | sa | 0.8–0.9 | 0 | unavailable | unavailable |
| PL-standalone | sa | 0.9–1.0 | 0 | unavailable | unavailable |

## Calibration reliability

| Baseline | Version | Bucket | N | Mean prediction | Hit rate |
|---|---|---|---:|---:|---:|
| R2-SOG-C1 | raw | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-C1 | raw | 0.1–0.2 | 9 | 0.174537 | 0.222222 |
| R2-SOG-C1 | raw | 0.2–0.3 | 202 | 0.269096 | 0.415842 |
| R2-SOG-C1 | raw | 0.3–0.4 | 857 | 0.354927 | 0.434072 |
| R2-SOG-C1 | raw | 0.4–0.5 | 1120 | 0.449068 | 0.474107 |
| R2-SOG-C1 | raw | 0.5–0.6 | 753 | 0.541983 | 0.547145 |
| R2-SOG-C1 | raw | 0.6–0.7 | 114 | 0.628699 | 0.570175 |
| R2-SOG-C1 | raw | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-SOG-C1 | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-SOG-C1 | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-SOG-C1 | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-C1 | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-SOG-C1 | calibrated | 0.2–0.3 | 0 | unavailable | unavailable |
| R2-SOG-C1 | calibrated | 0.3–0.4 | 10 | 0.309191 | 0.300000 |
| R2-SOG-C1 | calibrated | 0.4–0.5 | 2178 | 0.457871 | 0.452709 |
| R2-SOG-C1 | calibrated | 0.5–0.6 | 709 | 0.557793 | 0.543018 |
| R2-SOG-C1 | calibrated | 0.6–0.7 | 147 | 0.623573 | 0.578231 |
| R2-SOG-C1 | calibrated | 0.7–0.8 | 9 | 0.769231 | 0.555556 |
| R2-SOG-C1 | calibrated | 0.8–0.9 | 2 | 0.828546 | 1.000000 |
| R2-SOG-C1 | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-SOG-C2 | raw | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-C2 | raw | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-SOG-C2 | raw | 0.2–0.3 | 0 | unavailable | unavailable |
| R2-SOG-C2 | raw | 0.3–0.4 | 458 | 0.378930 | 0.386463 |
| R2-SOG-C2 | raw | 0.4–0.5 | 1424 | 0.450680 | 0.462781 |
| R2-SOG-C2 | raw | 0.5–0.6 | 1132 | 0.544591 | 0.533569 |
| R2-SOG-C2 | raw | 0.6–0.7 | 41 | 0.607177 | 0.634146 |
| R2-SOG-C2 | raw | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-SOG-C2 | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-SOG-C2 | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-SOG-C2 | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-C2 | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-SOG-C2 | calibrated | 0.2–0.3 | 0 | unavailable | unavailable |
| R2-SOG-C2 | calibrated | 0.3–0.4 | 45 | 0.395106 | 0.311111 |
| R2-SOG-C2 | calibrated | 0.4–0.5 | 1859 | 0.454705 | 0.447015 |
| R2-SOG-C2 | calibrated | 0.5–0.6 | 1151 | 0.532576 | 0.539531 |
| R2-SOG-C2 | calibrated | 0.6–0.7 | 0 | unavailable | unavailable |
| R2-SOG-C2 | calibrated | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-SOG-C2 | calibrated | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-SOG-C2 | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-SOG-poisson | raw | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-poisson | raw | 0.1–0.2 | 15 | 0.176420 | 0.400000 |
| R2-SOG-poisson | raw | 0.2–0.3 | 208 | 0.267736 | 0.408654 |
| R2-SOG-poisson | raw | 0.3–0.4 | 734 | 0.354155 | 0.430518 |
| R2-SOG-poisson | raw | 0.4–0.5 | 1011 | 0.448967 | 0.464886 |
| R2-SOG-poisson | raw | 0.5–0.6 | 835 | 0.545156 | 0.534132 |
| R2-SOG-poisson | raw | 0.6–0.7 | 235 | 0.631734 | 0.570213 |
| R2-SOG-poisson | raw | 0.7–0.8 | 17 | 0.713311 | 0.529412 |
| R2-SOG-poisson | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-SOG-poisson | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-SOG-poisson | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-poisson | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-SOG-poisson | calibrated | 0.2–0.3 | 0 | unavailable | unavailable |
| R2-SOG-poisson | calibrated | 0.3–0.4 | 91 | 0.381987 | 0.439560 |
| R2-SOG-poisson | calibrated | 0.4–0.5 | 1627 | 0.460589 | 0.438844 |
| R2-SOG-poisson | calibrated | 0.5–0.6 | 1317 | 0.532836 | 0.533789 |
| R2-SOG-poisson | calibrated | 0.6–0.7 | 20 | 0.607477 | 0.450000 |
| R2-SOG-poisson | calibrated | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-SOG-poisson | calibrated | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-SOG-poisson | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-C1 | raw | 0.0–0.1 | 3 | 0.076722 | 0.000000 |
| R2-PTS-C1 | raw | 0.1–0.2 | 100 | 0.169592 | 0.210000 |
| R2-PTS-C1 | raw | 0.2–0.3 | 503 | 0.258595 | 0.262425 |
| R2-PTS-C1 | raw | 0.3–0.4 | 980 | 0.353381 | 0.351020 |
| R2-PTS-C1 | raw | 0.4–0.5 | 895 | 0.445024 | 0.423464 |
| R2-PTS-C1 | raw | 0.5–0.6 | 949 | 0.549249 | 0.505796 |
| R2-PTS-C1 | raw | 0.6–0.7 | 284 | 0.625601 | 0.612676 |
| R2-PTS-C1 | raw | 0.7–0.8 | 1 | 0.709983 | 1.000000 |
| R2-PTS-C1 | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-C1 | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-C1 | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-PTS-C1 | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-PTS-C1 | calibrated | 0.2–0.3 | 0 | unavailable | unavailable |
| R2-PTS-C1 | calibrated | 0.3–0.4 | 3 | 0.393236 | 0.000000 |
| R2-PTS-C1 | calibrated | 0.4–0.5 | 3707 | 0.464064 | 0.411654 |
| R2-PTS-C1 | calibrated | 0.5–0.6 | 5 | 0.501899 | 1.000000 |
| R2-PTS-C1 | calibrated | 0.6–0.7 | 0 | unavailable | unavailable |
| R2-PTS-C1 | calibrated | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-PTS-C1 | calibrated | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-C1 | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-C2 | raw | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-PTS-C2 | raw | 0.1–0.2 | 71 | 0.171859 | 0.084507 |
| R2-PTS-C2 | raw | 0.2–0.3 | 375 | 0.264954 | 0.240000 |
| R2-PTS-C2 | raw | 0.3–0.4 | 1288 | 0.351654 | 0.344720 |
| R2-PTS-C2 | raw | 0.4–0.5 | 961 | 0.445247 | 0.449532 |
| R2-PTS-C2 | raw | 0.5–0.6 | 783 | 0.547801 | 0.524904 |
| R2-PTS-C2 | raw | 0.6–0.7 | 237 | 0.621316 | 0.624473 |
| R2-PTS-C2 | raw | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-PTS-C2 | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-C2 | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-C2 | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-PTS-C2 | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-PTS-C2 | calibrated | 0.2–0.3 | 112 | 0.266998 | 0.142857 |
| R2-PTS-C2 | calibrated | 0.3–0.4 | 925 | 0.367717 | 0.285405 |
| R2-PTS-C2 | calibrated | 0.4–0.5 | 1550 | 0.445222 | 0.416774 |
| R2-PTS-C2 | calibrated | 0.5–0.6 | 1044 | 0.546565 | 0.530651 |
| R2-PTS-C2 | calibrated | 0.6–0.7 | 84 | 0.609318 | 0.607143 |
| R2-PTS-C2 | calibrated | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-PTS-C2 | calibrated | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-C2 | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-poisson | raw | 0.0–0.1 | 3 | 0.076812 | 0.000000 |
| R2-PTS-poisson | raw | 0.1–0.2 | 100 | 0.170028 | 0.210000 |
| R2-PTS-poisson | raw | 0.2–0.3 | 494 | 0.258704 | 0.257085 |
| R2-PTS-poisson | raw | 0.3–0.4 | 966 | 0.353900 | 0.356108 |
| R2-PTS-poisson | raw | 0.4–0.5 | 891 | 0.445787 | 0.415264 |
| R2-PTS-poisson | raw | 0.5–0.6 | 929 | 0.550590 | 0.499462 |
| R2-PTS-poisson | raw | 0.6–0.7 | 329 | 0.627463 | 0.613982 |
| R2-PTS-poisson | raw | 0.7–0.8 | 3 | 0.707923 | 1.000000 |
| R2-PTS-poisson | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-poisson | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-poisson | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-PTS-poisson | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-PTS-poisson | calibrated | 0.2–0.3 | 0 | unavailable | unavailable |
| R2-PTS-poisson | calibrated | 0.3–0.4 | 3 | 0.391949 | 0.000000 |
| R2-PTS-poisson | calibrated | 0.4–0.5 | 3705 | 0.463787 | 0.411336 |
| R2-PTS-poisson | calibrated | 0.5–0.6 | 7 | 0.501950 | 1.000000 |
| R2-PTS-poisson | calibrated | 0.6–0.7 | 0 | unavailable | unavailable |
| R2-PTS-poisson | calibrated | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-PTS-poisson | calibrated | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-poisson | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-SOG-served | raw | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-served | raw | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-SOG-served | raw | 0.2–0.3 | 16 | 0.277802 | 0.437500 |
| R2-SOG-served | raw | 0.3–0.4 | 212 | 0.363335 | 0.344340 |
| R2-SOG-served | raw | 0.4–0.5 | 585 | 0.452757 | 0.478632 |
| R2-SOG-served | raw | 0.5–0.6 | 436 | 0.545496 | 0.564220 |
| R2-SOG-served | raw | 0.6–0.7 | 133 | 0.629790 | 0.496241 |
| R2-SOG-served | raw | 0.7–0.8 | 1 | 0.727858 | 0.000000 |
| R2-SOG-served | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-SOG-served | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-SOG-served | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-SOG-served | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-SOG-served | calibrated | 0.2–0.3 | 0 | unavailable | unavailable |
| R2-SOG-served | calibrated | 0.3–0.4 | 68 | 0.381653 | 0.323529 |
| R2-SOG-served | calibrated | 0.4–0.5 | 774 | 0.458746 | 0.453488 |
| R2-SOG-served | calibrated | 0.5–0.6 | 533 | 0.535103 | 0.557223 |
| R2-SOG-served | calibrated | 0.6–0.7 | 8 | 0.609767 | 0.250000 |
| R2-SOG-served | calibrated | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-SOG-served | calibrated | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-SOG-served | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-served | raw | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-PTS-served | raw | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-PTS-served | raw | 0.2–0.3 | 82 | 0.271486 | 0.353659 |
| R2-PTS-served | raw | 0.3–0.4 | 380 | 0.356932 | 0.310526 |
| R2-PTS-served | raw | 0.4–0.5 | 461 | 0.446617 | 0.420824 |
| R2-PTS-served | raw | 0.5–0.6 | 420 | 0.549104 | 0.507143 |
| R2-PTS-served | raw | 0.6–0.7 | 184 | 0.633772 | 0.500000 |
| R2-PTS-served | raw | 0.7–0.8 | 10 | 0.717063 | 0.800000 |
| R2-PTS-served | raw | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-served | raw | 0.9–1.0 | 0 | unavailable | unavailable |
| R2-PTS-served | calibrated | 0.0–0.1 | 0 | unavailable | unavailable |
| R2-PTS-served | calibrated | 0.1–0.2 | 0 | unavailable | unavailable |
| R2-PTS-served | calibrated | 0.2–0.3 | 9 | 0.288330 | 0.444444 |
| R2-PTS-served | calibrated | 0.3–0.4 | 266 | 0.366169 | 0.304511 |
| R2-PTS-served | calibrated | 0.4–0.5 | 626 | 0.448661 | 0.391374 |
| R2-PTS-served | calibrated | 0.5–0.6 | 528 | 0.546964 | 0.498106 |
| R2-PTS-served | calibrated | 0.6–0.7 | 108 | 0.623598 | 0.564815 |
| R2-PTS-served | calibrated | 0.7–0.8 | 0 | unavailable | unavailable |
| R2-PTS-served | calibrated | 0.8–0.9 | 0 | unavailable | unavailable |
| R2-PTS-served | calibrated | 0.9–1.0 | 0 | unavailable | unavailable |

## Verification and changes

........                                                                 [100%]
8 passed in 1.08s

Research code and reports only in `models/nhl_situ/` and `research/nhl_factors/`. No production wiring, shared negative-results edit, paid API calls, order requests, commits, or process restarts. The pre-existing fetch.py edit is preserved and its fetcher was never run. Reproduce with the modules `run`, `round2`, `score_audit`, `paper_audit`, `ladder_audit`, then `report`, using OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1. Input fingerprints are recorded in results.json. Negative findings are recorded here because the shared research/NEGATIVE_RESULTS.md is outside this worker’s assigned ownership.
