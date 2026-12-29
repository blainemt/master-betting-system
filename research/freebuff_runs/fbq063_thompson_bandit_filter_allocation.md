# FBQ-063: Thompson-sampling / successive-halving bandit allocation across candidate leg filters

Pillar: betting_strategies | Parents: FBQ-050, FBQ-038, FBQ-039 | Generated: 2026-12-17 05:07:24 PT | Runtime: 0.7 min

## Hypothesis
A Bayesian bandit that continuously re-allocates $1 stakes across FBQ-050 candidate filter cells (Thompson sampling, top-two Thompson, successive halving, epsilon-greedy; EB Beta priors from train seasons) loses fewer dollars and has lower dollar regret vs oracle-best-arm than naive 16-slate promotion, and forgoes less upside than the sealed OBF protocol, because allocation is proportional to posterior probability of positive edge instead of an all-or-nothing threshold on thin cells.

## Data
- `fs_parlay_legs.parquet`: 949971 rows after excluding Nov 28-29 2026 (0 rows). Seasons 2023-24..2025-26, proxy/book prices (`translated_main_fair`, `book_contract`, `book_game_contract`, `consensus_main`).
- `fs_parlay_forward_legs.parquet`: 59095 rows after excluding Nov 28-29 (184) and non-finite ask/fair/hit (535); 2026-27 YTD pre-Dec 35130 rows, Dec 1-16 23965 rows, price_source `kalshi_ask`.
- `fs_nba_base.parquet` is available but not used: candidate arms must reproduce the FBQ-050 filter family (sport x market x side x price band x alt_dist bin x rest/blowout context built from `fs_parlay_legs`).
- Arms: top-K (K in {50, 200}) FBQ-050 candidate cells ranked by TRAIN mean edge; context blowout thresholds from TRAIN only. Leakage guards: `actual`/`hit` are targets; `f_p_model`/`f_p_market` not used; zero gid overlap train/test.
- Allocation budget: $1 stake per unique leg across up to 2 arms chosen per test date; legs shared by multiple chosen arms are counted once (dedupe by leg row).
- Bandit prior: Beta on arm hit probability with FBQ-039-style empirical-Bayes prior from train seasons (global hit rate, between-arm tau^2, kappa clipped 5..500); zero-edge sensitivity uses prior mean = arm train mean ask, kappa=20. Policy score = posterior hit prob - arm train mean ask.

## Folds
| Fold | Train seasons | Test season | Train max date | Test min date | gid overlap | train n | test n | test dates | candidates | price |
|---|---|---|---|---|---|---|---|---|---|---|
| WF1 | 2023-24 | 2024-25 | 2024-04-18 | 2024-09-05 | 0 | 282345 | 338106 | 200 | 200 | proxy/book |
| WF2 | 2023-24,2024-25 | 2025-26 | 2025-04-17 | 2025-09-04 | 0 | 620451 | 329520 | 198 | 200 | proxy/book |
| WF3 | 2023-24,2024-25,2025-26 | 2026-27 YTD (Oct13-Nov27) | 2026-04-16 | 2026-10-28 | 0 | 949971 | 35130 | 29 | 200 | kalshi_ask |

## Results per season (test-season allocation policies)
Proxy/book prices for WF1/WF2 test seasons; kalshi_ask for WF3 YTD (forward-matchable arms only). Fee = ceil(7a(1-a))/100 per $1-face contract; date- and game-clustered bootstrap B=1000.

| Fold | K | Policy | n | Capital $ | P&L $ | ROI post-fee | ROI CI date | ROI CI game | Edge pp | Oracle arm P&L $ | Regret $ | Regret CI date | Neg-arm cap share test | Neg-arm cap share next |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WF1 | 50 | naive16 | 1281 | 1111.152204 | 16.847796 | 0.015162 | [-0.002579, 0.033285] | [-0.004503, 0.035578] | 2.508805 | 23.353837 | 6.506041 | [-34.712089, 41.764792] | 0.090668 | 0.29395 |
| WF1 | 50 | sealed_obf | 0 | 0.0 | 0.0 | None | None | None | None | 23.353837 | 23.353837 | [-6.922361, 51.331491] | None | None |
| WF1 | 50 | ts_eb | 1219 | 797.749449 | 12.250551 | 0.015356 | [-0.027306, 0.056967] | [-0.025326, 0.057331] | 2.999225 | 23.353837 | 11.103286 | [-24.524297, 46.402421] | 0.518236 | 0.520509 |
| WF1 | 50 | tts_eb | 1276 | 833.55697 | -20.55697 | -0.024662 | [-0.065998, 0.013882] | [-0.068852, 0.019129] | 0.378764 | 23.353837 | 43.910808 | [10.952397, 78.892047] | 0.526053 | 0.573932 |
| WF1 | 50 | sh_eb | 1089 | 701.057777 | -4.057777 | -0.005788 | [-0.048244, 0.036614] | [-0.052283, 0.037622] | 1.619121 | 23.353837 | 27.411615 | [-10.36803, 65.191534] | 0.470798 | 0.574521 |
| WF1 | 50 | eps_eb | 1250 | 844.621533 | 4.378467 | 0.005184 | [-0.036664, 0.043226] | [-0.034313, 0.045835] | 2.266277 | 23.353837 | 18.97537 | [-16.6262, 54.267979] | 0.396261 | 0.424195 |
| WF1 | 50 | ts_zero | 1285 | 834.48329 | -14.48329 | -0.017356 | [-0.058531, 0.025668] | [-0.061061, 0.026244] | 0.854997 | 23.353837 | 37.837127 | [0.190474, 76.84534] | 0.560827 | 0.614477 |
| WF1 | 200 | naive16 | 18962 | 15186.244736 | -31.244736 | -0.002057 | [-0.010764, 0.005687] | [-0.009937, 0.005609] | 1.477034 | 48.310538 | 79.555274 | [-35.213742, 205.489291] | 0.388079 | 0.252242 |
| WF1 | 200 | sealed_obf | 0 | 0.0 | 0.0 | None | None | None | None | 48.310538 | 48.310538 | [17.293843, 75.434201] | None | None |
| WF1 | 200 | ts_eb | 1856 | 1158.773784 | -35.773784 | -0.030872 | [-0.064573, 0.006378] | [-0.0701, 0.003892] | 0.072533 | 48.310538 | 84.084322 | [33.381406, 133.931278] | 0.778432 | 0.73424 |
| WF1 | 200 | tts_eb | 1837 | 1123.292069 | -6.292069 | -0.005601 | [-0.041832, 0.028028] | [-0.040049, 0.032872] | 1.657481 | 48.310538 | 54.602607 | [9.307773, 100.072883] | 0.732771 | 0.750742 |
| WF1 | 200 | sh_eb | 1098 | 736.058666 | -2.058666 | -0.002797 | [-0.047303, 0.038144] | [-0.045384, 0.041941] | 1.706861 | 48.310538 | 50.369205 | [6.907809, 96.281694] | 0.374871 | 0.471024 |
| WF1 | 200 | eps_eb | 1632 | 1120.489233 | -6.489233 | -0.005791 | [-0.038735, 0.021625] | [-0.039992, 0.027177] | 1.525782 | 48.310538 | 54.799771 | [9.62393, 101.677544] | 0.442312 | 0.529417 |
| WF1 | 200 | ts_zero | 2194 | 1379.414753 | -19.414753 | -0.014075 | [-0.039994, 0.015362] | [-0.044945, 0.018227] | 1.115098 | 48.310538 | 67.725291 | [19.353686, 113.781376] | 0.76086 | 0.755156 |
| WF2 | 50 | naive16 | 1290 | 1121.37754 | 28.62246 | 0.025524 | [0.001434, 0.047726] | [0.001222, 0.047255] | 3.373834 | 36.186343 | 7.563883 | [-4.037315, 19.389436] | 0.0 | None |
| WF2 | 50 | sealed_obf | 0 | 0.0 | 0.0 | None | None | None | None | 36.186343 | 36.186343 | [11.586366, 63.321074] | None | None |
| WF2 | 50 | ts_eb | 680 | 463.133914 | -6.133914 | -0.013244 | [-0.066624, 0.04355] | [-0.071609, 0.041114] | 1.052366 | 36.186343 | 42.320257 | [7.5449, 78.944502] | 0.297534 | None |
| WF2 | 50 | tts_eb | 666 | 456.658424 | -10.658424 | -0.02334 | [-0.076196, 0.031101] | [-0.079507, 0.035317] | 0.351588 | 36.186343 | 46.844767 | [13.356377, 82.67486] | 0.200721 | None |
| WF2 | 50 | sh_eb | 602 | 415.812953 | 7.187047 | 0.017284 | [-0.036366, 0.070283] | [-0.037617, 0.068561] | 3.165622 | 36.186343 | 28.999296 | [-1.8258, 58.513527] | 0.276345 | None |
| WF2 | 50 | eps_eb | 643 | 451.313712 | 13.686288 | 0.030325 | [-0.022829, 0.088513] | [-0.019535, 0.081718] | 3.952766 | 36.186343 | 22.500056 | [-10.827146, 55.616069] | 0.209496 | None |
| WF2 | 50 | ts_zero | 703 | 495.217344 | 1.782656 | 0.0036 | [-0.048185, 0.055863] | [-0.046004, 0.050401] | 2.148315 | 36.186343 | 34.403687 | [0.165184, 72.264023] | 0.259934 | None |
| WF2 | 200 | naive16 | 16626 | 13752.803912 | 101.196088 | 0.007358 | [-0.003158, 0.017297] | [-0.002038, 0.017329] | 2.217708 | 62.999458 | -38.19663 | [-167.295023, 97.689262] | 0.0 | None |
| WF2 | 200 | sealed_obf | 10552 | 9175.109417 | 4.890583 | 0.000533 | [-0.009133, 0.010362] | [-0.010309, 0.01091] | 1.496025 | 62.999458 | 58.108875 | [-22.770203, 148.146284] | 0.0 | None |
| WF2 | 200 | ts_eb | 1495 | 963.950357 | -55.950357 | -0.058043 | [-0.096792, -0.019473] | [-0.0932, -0.021615] | -1.742499 | 62.999458 | 118.949815 | [66.756393, 170.404986] | 0.704674 | None |
| WF2 | 200 | tts_eb | 1433 | 900.19738 | -28.19738 | -0.031324 | [-0.069462, 0.009077] | [-0.069837, 0.005833] | 0.032283 | 62.999458 | 91.196839 | [38.600136, 141.878286] | 0.686997 | None |
| WF2 | 200 | sh_eb | 833 | 585.861773 | -11.861773 | -0.020247 | [-0.067418, 0.028113] | [-0.069748, 0.02545] | 0.30711 | 62.999458 | 74.861231 | [32.044226, 120.256588] | 0.270576 | None |
| WF2 | 200 | eps_eb | 1036 | 725.951294 | -29.951294 | -0.041258 | [-0.0862, 0.002191] | [-0.088968, 0.00453] | -1.07638 | 62.999458 | 92.950752 | [48.197988, 136.608909] | 0.484602 | None |
| WF2 | 200 | ts_zero | 1898 | 1245.589522 | -43.589522 | -0.034995 | [-0.071382, 0.003754] | [-0.068605, -0.000811] | -0.296603 | 62.999458 | 106.58898 | [52.378984, 161.998318] | 0.701822 | None |
| WF3 | 50 | naive16 | 0 | 0.0 | 0.0 | None | None | None | None | -2.34 | -2.34 | [-5.36, 1.64025] | None | None |
| WF3 | 50 | sealed_obf | 0 | 0.0 | 0.0 | None | None | None | None | -2.34 | -2.34 | [-5.36, 1.64025] | None | None |
| WF3 | 50 | ts_eb | 15 | 7.34 | -2.34 | -0.318801 | [-0.811711, 0.226158] | [-0.730094, 0.100413] | -13.6 | -2.34 | 0.0 | [0.0, 0.0] | 1.0 | None |
| WF3 | 50 | tts_eb | 15 | 7.34 | -2.34 | -0.318801 | [-0.811711, 0.226158] | [-0.730094, 0.100413] | -13.6 | -2.34 | 0.0 | [0.0, 0.0] | 1.0 | None |
| WF3 | 50 | sh_eb | 15 | 7.34 | -2.34 | -0.318801 | [-0.811711, 0.226158] | [-0.730094, 0.100413] | -13.6 | -2.34 | 0.0 | [0.0, 0.0] | 1.0 | None |
| WF3 | 50 | eps_eb | 15 | 7.34 | -2.34 | -0.318801 | [-0.811711, 0.226158] | [-0.730094, 0.100413] | -13.6 | -2.34 | 0.0 | [0.0, 0.0] | 1.0 | None |
| WF3 | 50 | ts_zero | 15 | 7.34 | -2.34 | -0.318801 | [-0.811711, 0.226158] | [-0.730094, 0.100413] | -13.6 | -2.34 | 0.0 | [0.0, 0.0] | 1.0 | None |
| WF3 | 200 | naive16 | 0 | 0.0 | 0.0 | None | None | None | None | 2.07 | 2.07 | [1.26, 2.58] | None | None |
| WF3 | 200 | sealed_obf | 0 | 0.0 | 0.0 | None | None | None | None | 2.07 | 2.07 | [1.26, 2.58] | None | None |
| WF3 | 200 | ts_eb | 219 | 144.399999 | -4.399999 | -0.030471 | [-0.121624, 0.080908] | [-0.130994, 0.070736] | -0.255707 | 2.07 | 6.469999 | [-6.133501, 19.043499] | 0.805748 | None |
| WF3 | 200 | tts_eb | 252 | 173.95 | -24.95 | -0.143432 | [-0.311024, -0.067169] | [-0.237338, -0.059624] | -8.261905 | 2.07 | 27.02 | [13.01825, 43.732499] | 0.713826 | None |
| WF3 | 200 | sh_eb | 277 | 178.809998 | -15.809998 | -0.088418 | [-0.18079, -0.035865] | [-0.183434, 0.003344] | -3.902526 | 2.07 | 17.879998 | [7.673499, 29.139999] | 0.601532 | None |
| WF3 | 200 | eps_eb | 293 | 188.909998 | -9.909998 | -0.052459 | [-0.139799, 0.029177] | [-0.148118, 0.037675] | -1.583617 | 2.07 | 11.979998 | [-1.271251, 27.280248] | 0.685459 | None |
| WF3 | 200 | ts_zero | 256 | 167.259999 | -14.259999 | -0.085256 | [-0.196854, -0.004246] | [-0.17351, 0.007553] | -3.789062 | 2.07 | 16.329999 | [3.409248, 31.228998] | 0.852087 | None |

## Pooled full-season OOS (WF1+WF2 pooled by variant rows; proxy/book prices)
| K | Policy | n | Capital $ | P&L $ | ROI post-fee | Edge pp | Hit rate | two-sided date p |
|---|---|---|---|---|---|---|---|---|
| 50 | naive16 | 2571 | 2232.529744 | 45.470256 | 0.020367 | 2.942834 | 0.886037 | 0.010246955629537924 |
| 50 | sealed_obf | 0 | None | 0.0 | None | None | None | 1.0 |
| 50 | ts_eb | 1899 | 1260.883362 | 6.116638 | 0.004851 | 2.302087 | 0.667193 | 0.7756956447077039 |
| 50 | tts_eb | 1942 | 1290.215394 | -31.215394 | -0.024194 | 0.369444 | 0.648301 | 0.16130102126098023 |
| 50 | sh_eb | 1691 | 1116.87073 | 3.12927 | 0.002802 | 2.169679 | 0.66233 | 0.8733655435299179 |
| 50 | eps_eb | 1893 | 1295.935245 | 18.064755 | 0.01394 | 2.839131 | 0.694136 | 0.4099574663256713 |
| 50 | ts_zero | 1988 | 1329.700634 | -12.700634 | -0.009551 | 1.312342 | 0.662475 | 0.5495392961861141 |
| 200 | naive16 | 35588 | 28939.048647 | 69.951353 | 0.002417 | 1.823062 | 0.815134 | 0.45981590827451235 |
| 200 | sealed_obf | 0 | None | 0.0 | None | None | None | 1.0 |
| 200 | ts_eb | 3351 | 2122.724141 | -91.724141 | -0.043211 | -0.737217 | 0.606088 | 0.0010970358011961334 |
| 200 | tts_eb | 3270 | 2023.489449 | -34.489449 | -0.017045 | 0.945277 | 0.608257 | 0.21015199104380988 |
| 200 | sh_eb | 1931 | 1321.920439 | -13.920439 | -0.01053 | 1.103033 | 0.677369 | 0.520502272881433 |
| 200 | eps_eb | 2668 | 1846.440526 | -36.440526 | -0.019736 | 0.515348 | 0.678411 | 0.1331278521044421 |
| 200 | ts_zero | 4092 | 2625.004274 | -63.004274 | -0.024002 | 0.460306 | 0.6261 | 0.03715040648667056 |

## Regret vs oracle-best-arm (WF1/WF2, dollars)
| K | Policy | WF1 regret $ | WF1 naive regret $ | WF2 regret $ | WF2 naive regret $ | Pooled P&L > naive | Lower regret both folds |
|---|---|---|---|---|---|---|---|
| 50 | ts_eb | 11.103286 | 6.506041 | 42.320257 | 7.563883 | False | False |
| 50 | tts_eb | 43.910808 | 6.506041 | 46.844767 | 7.563883 | False | False |
| 50 | sh_eb | 27.411615 | 6.506041 | 28.999296 | 7.563883 | False | False |
| 50 | eps_eb | 18.97537 | 6.506041 | 22.500056 | 7.563883 | False | False |
| 50 | ts_zero | 37.837127 | 6.506041 | 34.403687 | 7.563883 | False | False |
| 200 | ts_eb | 84.084322 | 79.555274 | 118.949815 | -38.19663 | False | False |
| 200 | tts_eb | 54.602607 | 79.555274 | 91.196839 | -38.19663 | False | False |
| 200 | sh_eb | 50.369205 | 79.555274 | 74.861231 | -38.19663 | False | False |
| 200 | eps_eb | 54.799771 | 79.555274 | 92.950752 | -38.19663 | False | False |
| 200 | ts_zero | 67.725291 | 79.555274 | 106.58898 | -38.19663 | False | False |

## Dec 1-16 2026 kalshi_ask forward sanity check (zero-refit)
Priors frozen from full train 2023-24..2025-26; arms from full-train forward-matchable cells. Policies adapt chronologically only on Dec dates. Naive/OBF not run on Dec (16-slate rule needs 16 dates before any stake).

| K | Policy | n | Capital $ | P&L $ | ROI post-fee | ROI CI date | ROI CI game | Edge pp | Oracle arm P&L $ | Regret $ | Regret CI date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 50 | ts_eb | 66 | 48.44 | -2.44 | -0.050372 | [-0.180409, 0.084913] | [-0.197865, 0.091894] | -1.863636 | 2.41 | 4.85 | [-2.03575, 12.19125] |
| 50 | tts_eb | 69 | 51.61 | -2.61 | -0.050572 | [-0.217529, 0.096208] | [-0.193886, 0.086784] | -2.15942 | 2.41 | 5.02 | [-1.341, 10.39025] |
| 50 | sh_eb | 109 | 90.74 | 5.26 | 0.057968 | [-0.05277, 0.149432] | [-0.01853, 0.124919] | 6.229358 | 2.41 | -2.85 | [-12.153251, 7.0515] |
| 50 | eps_eb | 113 | 93.889999 | 6.110001 | 0.065076 | [-0.035537, 0.15992] | [-0.01191, 0.13792] | 6.80531 | 2.41 | -3.700001 | [-13.023001, 6.07025] |
| 50 | ts_zero | 71 | 53.66 | 3.34 | 0.062244 | [-0.005244, 0.129948] | [-0.036841, 0.159139] | 6.492958 | 2.41 | -0.93 | [-4.68025, 2.9405] |
| 50 | eq_top | 50 | 38.82 | 1.18 | 0.030397 | [-0.14306, 0.169771] | [-0.114365, 0.161059] | 4.12 | 2.41 | 1.23 | [-5.495, 8.69025] |
| 200 | ts_eb | 70 | 46.23 | 2.77 | 0.059918 | [-0.088259, 0.21604] | [-0.094182, 0.215713] | 5.828572 | 2.98 | 0.209999 | [-7.90025, 7.36025] |
| 200 | tts_eb | 86 | 61.8 | 0.2 | 0.003236 | [-0.19936, 0.169714] | [-0.129157, 0.140766] | 1.860465 | 2.98 | 2.78 | [-7.0535, 12.2905] |
| 200 | sh_eb | 69 | 53.0 | 3.0 | 0.056604 | [-0.083008, 0.198782] | [-0.060684, 0.169781] | 5.942029 | 2.98 | -0.02 | [-6.916501, 6.24275] |
| 200 | eps_eb | 126 | 96.3 | -7.3 | -0.075805 | [-0.147461, 0.02534] | [-0.184928, 0.024809] | -4.142857 | 2.98 | 10.28 | [1.697749, 17.891249] |
| 200 | ts_zero | 100 | 67.79 | 2.21 | 0.032601 | [-0.083143, 0.13955] | [-0.083567, 0.137264] | 4.1 | 2.98 | 0.77 | [-7.340751, 8.299999] |
| 200 | eq_top | 69 | 49.13 | 1.87 | 0.038062 | [-0.115899, 0.213295] | [-0.115986, 0.181509] | 4.536232 | 2.98 | 1.11 | [-6.7005, 8.21175] |

## Headline slice and blind recompute
- Headline variant: `POOL_FS_K50_ts_eb` (pooled full-season OOS WF1+WF2, Thompson sampling with EB prior, K=50, proxy/book prices).
- Headline predictions: `fbq063_thompson_bandit_filter_allocation_preds.csv` (n=1899, hit_rate=0.6671932596103213, brier=0.214877829324491, brier_market=0.2148401862847426, brier_skill_vs_market=-0.0001752141459163692, roi_pre_fee=0.03573713079316713, roi_post_fee=0.004851073226916976).
- `blind_recompute.py --preds fbq063_thompson_bandit_filter_allocation_preds.csv --claimed fbq063_thompson_bandit_filter_allocation_headline_claim.json --stake contract --bootstrap 1000`: **PROMOTE_OK**.

## Multiplicity
- All tests registered (76): 40 frozen-evaluator variants (bandit policies per fold/K, pooled FS, Dec sanity), 12 Dec-2026 sanity slices, 24 paired policy-vs-naive tests. BH and Holm applied over all; see JSON `multiplicity.tests`.
| Test type | Test id | n | p two-sided | q BH | p Holm | ROI post-fee |
|---|---|---|---|---|---|---|
| paired_vs_naive | WF1_K50_sealed_obf_vs_naive | 0 | 0.134041 | 0.407485 | 1.0 | None |
| frozen_variant | WF1_K50_ts_eb | 1219 | 0.4670075680861048 | 0.715832 | 1.0 | 0.01535638953494493 |
| paired_vs_naive | WF1_K50_ts_eb_vs_naive | 1219 | 0.818513 | 0.888671 | 1.0 | 0.015356 |
| frozen_variant | WF1_K50_tts_eb | 1276 | 0.24618446580748232 | 0.567738 | 1.0 | -0.024661746145663306 |
| paired_vs_naive | WF1_K50_tts_eb_vs_naive | 1276 | 0.086902 | 0.36692 | 1.0 | -0.024662 |
| frozen_variant | WF1_K50_sh_eb | 1089 | 0.8022299876942269 | 0.884612 | 1.0 | -0.005788078356276453 |
| paired_vs_naive | WF1_K50_sh_eb_vs_naive | 1089 | 0.294256 | 0.573422 | 1.0 | -0.005788 |
| frozen_variant | WF1_K50_eps_eb | 1250 | 0.8031342624339977 | 0.884612 | 1.0 | 0.005183939954179723 |
| paired_vs_naive | WF1_K50_eps_eb_vs_naive | 1250 | 0.547528 | 0.745803 | 1.0 | 0.005184 |
| frozen_variant | WF1_K50_ts_zero | 1285 | 0.39849996515860275 | 0.704217 | 1.0 | -0.01735599743623763 |
| paired_vs_naive | WF1_K50_ts_zero_vs_naive | 1285 | 0.11848 | 0.407485 | 1.0 | -0.017356 |
| paired_vs_naive | WF1_K200_sealed_obf_vs_naive | 0 | 0.617913 | 0.809679 | 1.0 | None |
| frozen_variant | WF1_K200_ts_eb | 1856 | 0.0919223712667907 | 0.367689 | 1.0 | -0.03087210331446438 |
| paired_vs_naive | WF1_K200_ts_eb_vs_naive | 1856 | 0.943414 | 0.955993 | 1.0 | -0.030872 |
| frozen_variant | WF1_K200_tts_eb | 1837 | 0.7571775655319151 | 0.871901 | 1.0 | -0.005601453795222702 |
| paired_vs_naive | WF1_K200_tts_eb_vs_naive | 1837 | 0.70138 | 0.846109 | 1.0 | -0.005601 |
| frozen_variant | WF1_K200_sh_eb | 1098 | 0.8967226284091843 | 0.920958 | 1.0 | -0.0027968781431792953 |
| paired_vs_naive | WF1_K200_sh_eb_vs_naive | 1098 | 0.644343 | 0.817451 | 1.0 | -0.002797 |
| frozen_variant | WF1_K200_eps_eb | 1632 | 0.7203982792530104 | 0.855473 | 1.0 | -0.005791427962373919 |
| paired_vs_naive | WF1_K200_eps_eb_vs_naive | 1632 | 0.696695 | 0.846109 | 1.0 | -0.005791 |
| frozen_variant | WF1_K200_ts_zero | 2194 | 0.3398760353318566 | 0.630014 | 1.0 | -0.01407463042258401 |
| paired_vs_naive | WF1_K200_ts_zero_vs_naive | 2194 | 0.853758 | 0.913882 | 1.0 | -0.014075 |
| paired_vs_naive | WF2_K50_sealed_obf_vs_naive | 0 | 0.041945 | 0.310805 | 1.0 | None |
| frozen_variant | WF2_K50_ts_eb | 680 | 0.6453564016463942 | 0.817451 | 1.0 | -0.01324436319921577 |
| paired_vs_naive | WF2_K50_ts_eb_vs_naive | 680 | 0.072364 | 0.366644 | 1.0 | -0.013244 |
| frozen_variant | WF2_K50_tts_eb | 666 | 0.4349752755160381 | 0.704217 | 1.0 | -0.02334003509144407 |
| paired_vs_naive | WF2_K50_tts_eb_vs_naive | 666 | 0.033521 | 0.310805 | 1.0 | -0.02334 |
| frozen_variant | WF2_K50_sh_eb | 602 | 0.5198050050569472 | 0.745803 | 1.0 | 0.017284326974655727 |
| paired_vs_naive | WF2_K50_sh_eb_vs_naive | 602 | 0.200901 | 0.515211 | 1.0 | 0.017284 |
| frozen_variant | WF2_K50_eps_eb | 643 | 0.30387731940924034 | 0.577367 | 1.0 | 0.03032544221912535 |
| paired_vs_naive | WF2_K50_eps_eb_vs_naive | 643 | 0.402229 | 0.704217 | 1.0 | 0.030325 |
| frozen_variant | WF2_K50_ts_zero | 703 | 0.8879781945788021 | 0.920958 | 1.0 | 0.0035997448155950904 |
| paired_vs_naive | WF2_K50_ts_zero_vs_naive | 703 | 0.141395 | 0.413308 | 1.0 | 0.0036 |
| paired_vs_naive | WF2_K200_sealed_obf_vs_naive | 10552 | 0.040613 | 0.310805 | 1.0 | 0.000533 |
| frozen_variant | WF2_K200_ts_eb | 1495 | 0.0029034540045442814 | 0.083639 | 0.217759 | -0.058042778018333144 |
| paired_vs_naive | WF2_K200_ts_eb_vs_naive | 1495 | 0.032844 | 0.310805 | 1.0 | -0.058043 |
| frozen_variant | WF2_K200_tts_eb | 1433 | 0.13054861997435974 | 0.407485 | 1.0 | -0.03132355298249895 |
| paired_vs_naive | WF2_K200_tts_eb_vs_naive | 1433 | 0.082876 | 0.36692 | 1.0 | -0.031324 |
| frozen_variant | WF2_K200_sh_eb | 833 | 0.4246990278519387 | 0.704217 | 1.0 | -0.020246708783717045 |
| paired_vs_naive | WF2_K200_sh_eb_vs_naive | 833 | 0.110701 | 0.407485 | 1.0 | -0.020247 |
| frozen_variant | WF2_K200_eps_eb | 1036 | 0.06328676319262883 | 0.343557 | 1.0 | -0.041257993218335835 |
| paired_vs_naive | WF2_K200_eps_eb_vs_naive | 1036 | 0.061762 | 0.343557 | 1.0 | -0.041258 |
| frozen_variant | WF2_K200_ts_zero | 1898 | 0.05310528782753354 | 0.336333 | 1.0 | -0.034995093369176916 |
| paired_vs_naive | WF2_K200_ts_zero_vs_naive | 1898 | 0.044985 | 0.310805 | 1.0 | -0.034995 |
| frozen_variant | WF3_K50_ts_eb | 15 | 0.28386880383525526 | 0.567738 | 1.0 | -0.31880109467551127 |
| frozen_variant | WF3_K50_tts_eb | 15 | 0.28386880383525526 | 0.567738 | 1.0 | -0.31880109467551127 |
| frozen_variant | WF3_K50_sh_eb | 15 | 0.28386880383525526 | 0.567738 | 1.0 | -0.31880109467551127 |
| frozen_variant | WF3_K50_eps_eb | 15 | 0.28386880383525526 | 0.567738 | 1.0 | -0.31880109467551127 |
| frozen_variant | WF3_K50_ts_zero | 15 | 0.28386880383525526 | 0.567738 | 1.0 | -0.31880109467551127 |
| frozen_variant | WF3_K200_ts_eb | 219 | 0.5301060138917024 | 0.745803 | 1.0 | -0.030470905739296093 |
| frozen_variant | WF3_K200_tts_eb | 252 | 0.003301549845066143 | 0.083639 | 0.244315 | -0.14343201919284962 |
| frozen_variant | WF3_K200_sh_eb | 277 | 0.00697355106662334 | 0.132497 | 0.509069 | -0.0884178655284441 |
| frozen_variant | WF3_K200_eps_eb | 293 | 0.16331974264457183 | 0.443296 | 1.0 | -0.052458833943934184 |
| frozen_variant | WF3_K200_ts_zero | 256 | 0.03711667347724412 | 0.310805 | 1.0 | -0.08525647885497327 |
| frozen_variant | POOL_FS_K50_ts_eb | 1899 | 0.7756956447077039 | 0.879894 | 1.0 | 0.004851073226916976 |
| frozen_variant | POOL_FS_K50_tts_eb | 1942 | 0.16130102126098023 | 0.443296 | 1.0 | -0.024193940158145247 |
| frozen_variant | POOL_FS_K50_sh_eb | 1691 | 0.8733655435299179 | 0.920958 | 1.0 | 0.0028018190528118618 |
| frozen_variant | POOL_FS_K50_eps_eb | 1893 | 0.4099574663256713 | 0.704217 | 1.0 | 0.013939550823311813 |
| frozen_variant | POOL_FS_K50_ts_zero | 1988 | 0.5495392961861141 | 0.745803 | 1.0 | -0.009551498623098013 |
| frozen_variant | POOL_FS_K200_ts_eb | 3351 | 0.0010970358011961334 | 0.083375 | 0.083375 | -0.043210579647166916 |
| frozen_variant | POOL_FS_K200_tts_eb | 3270 | 0.21015199104380988 | 0.515211 | 1.0 | -0.01704454104091572 |
| frozen_variant | POOL_FS_K200_sh_eb | 1931 | 0.520502272881433 | 0.745803 | 1.0 | -0.010530466648221281 |
| frozen_variant | POOL_FS_K200_eps_eb | 2668 | 0.1331278521044421 | 0.407485 | 1.0 | -0.01973555373278911 |
| frozen_variant | POOL_FS_K200_ts_zero | 4092 | 0.03715040648667056 | 0.310805 | 1.0 | -0.024001589280161828 |
| dec2026_sanity | DEC_K50_ts_eb | 66 | 0.46670294462060724 | 0.715832 | 1.0 | -0.05037159292961316 |
| dec2026_sanity | DEC_K50_tts_eb | 69 | 0.5010946923168635 | 0.745803 | 1.0 | -0.05057159098989061 |
| dec2026_sanity | DEC_K50_sh_eb | 109 | 0.2742149307214292 | 0.567738 | 1.0 | 0.057967825260305285 |
| dec2026_sanity | DEC_K50_eps_eb | 113 | 0.20926145496538662 | 0.515211 | 1.0 | 0.06507615900321692 |
| dec2026_sanity | DEC_K50_ts_zero | 71 | 0.08148106564223423 | 0.36692 | 1.0 | 0.062243762581280296 |
| dec2026_sanity | DEC_K50_eq_top | 50 | 0.7355156353222578 | 0.859988 | 1.0 | 0.0303967043759167 |
| dec2026_sanity | DEC_K200_ts_eb | 70 | 0.47094216476021766 | 0.715832 | 1.0 | 0.0599178135259988 |
| dec2026_sanity | DEC_K200_tts_eb | 86 | 0.9681284736988585 | 0.968128 | 1.0 | 0.0032362497283237326 |
| dec2026_sanity | DEC_K200_sh_eb | 69 | 0.4355029187181001 | 0.704217 | 1.0 | 0.05660377584262522 |
| dec2026_sanity | DEC_K200_eps_eb | 126 | 0.1135630334929989 | 0.407485 | 1.0 | -0.0758047744398023 |
| dec2026_sanity | DEC_K200_ts_zero | 100 | 0.580225025181784 | 0.773633 | 1.0 | 0.03260068210704243 |
| dec2026_sanity | DEC_K200_eq_top | 69 | 0.6732874602857366 | 0.83885 | 1.0 | 0.03806228867379336 |

## Verdict
**NO EDGE**

- Executable-price EDGE candidates (Dec 2026 kalshi_ask, n>=50, ROI>0 with date-cluster CI lower >0): none.
- Deployable-fix candidate (bandit pooled FS P&L > naive16 and lower regret than naive in both WF1 and WF2): none.
- Headline blind recompute: PROMOTE_OK.

Why it missed: proxy/book prices dominate the full-season OOS folds and cannot earn EDGE; the bandit's thin-cell arms are ranked by train edge from the same overlapping cells that FBQ-050 showed to be noisy, so adaptive allocation changes capital timing but cannot create executable edge, and the Dec real-ask window is only 16 dates.
Next hypothesis: test the same bandit allocator on real-ask executable panels with a longer forward history (or with FBQ-055/FBQ-057 model-ranked legs instead of train-edge cells) and use maker-only execution to reduce the fee drag.

## Limitations
- Historical and full-season test asks are proxy/book prices (translated_main_fair/book_contract/book_game_contract/consensus_main), not executable Kalshi asks; proxy ROI alone cannot earn EDGE.
- Forward panel has no NFL rows; pre-Dec 2026-27 YTD rows (WF3 test) contain only NCAAB and NHL rows, with zero NBA rows, and NCAAB forward alt_dist does not match historical NCAAB alt_dist=0. Dec 1-16 2026 kalshi_ask rows contain only 16 dates and are a zero-refit execution sanity check only.
- Arms are top-K cells ranked by train mean edge; they overlap heavily (same legs in many cells). All policy P&L is deduped by leg row within each date before fee-adjusted P&L.
- Attributed negative-arm capital share uses non-deduped per-arm capital and same-season test P&L sign; next-season shares require >=20 legs in the next panel and are unavailable for WF3/Dec.
- Oracle-best-arm is the ex-post best arm in the top-K on the full test season ($1 per leg); it is a hindsight benchmark, not an actionable policy, and can pick a thin high-variance arm.
- Bandit posteriors update on realized test date outcomes as they arrive chronologically; no future date information is used, but the policy is adaptive within the test season.
- Paired policy-vs-naive tests are date-level CR1 t-tests on daily profit differences; bootstrap CIs use 1000 cluster resamples.

## 5-line summary
1. OOS metric: pooled full-season WF1+WF2 Thompson-EB K=50 n=1899, P&L $6.116638, ROI 0.004851 vs naive16 n=2571, P&L $45.470256, ROI 0.020367.
2. 95% CI: headline pooled Thompson-EB K=50 ROI date-clustered None / game-clustered None; blind_recompute PROMOTE_OK (n=1899).
3. Mechanism: Thompson/top-two/SH/epsilon-greedy re-allocate $1 stakes across top-50/200 train-edge cells per date using Beta posteriors; regret vs oracle-best-arm and negative-arm capital share are reported per fold/K; Dec 2026 real-ask sanity has only 16 dates.
4. Verdict: **NO EDGE** (proxy/book prices cannot earn EDGE; executed edge candidates on Dec kalshi_ask: 0).
5. Artifacts: `fbq063_thompson_bandit_filter_allocation.py`, `fbq063_thompson_bandit_filter_allocation.json`, `fbq063_thompson_bandit_filter_allocation.md`, `fbq063_thompson_bandit_filter_allocation_preds.csv`, `fbq063_thompson_bandit_filter_allocation_headline_claim.json`, `fbq063_work/eval_WF1_K50_ts_eb.json`.
