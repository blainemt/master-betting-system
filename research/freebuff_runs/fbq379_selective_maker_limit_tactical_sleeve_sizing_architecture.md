# FBQ-379: Selective High-Conviction Maker-Limit Execution & Ticket Architecture

Generated: 2026-12-23T15:35:00. Study: FBQ-379. Verdict: **NO EDGE**

## 1. Hypothesis and pre-registered design
- Parent residual signals: FBQ-365 NBA rank-2 bilinear factorization machine and FBQ-366 NHL `nhl_full` offset logistic, both anchored on closing market logit.
- Selection bands: top 2%, 5%, 10% of |delta_logit|; thresholds from train seasons only (zero test leakage).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 real Kalshi asks (spread<=0.05, non-live, DNP excluded, exact ceil fee).
- Execution: taker = ask + ceil(0.07*p*(1-p)*100)/100; maker = min(bid+0.01, ask-0.01) + ceil(0.0175*p*(1-p)*100)/100; toxicity stress h in {0,25%,50%} with markout h*(ask-bid).
- Architectures: singles; K=2 cross-game combos within date (combo price = product of leg prices, Kalshi combo fee); 2-stage East->West wave rollover (top |delta| leg per wave, full proceeds roll).
- Multiplicity: primary ROI family (all sport x fold x band x exec x arch x cluster tests) with BH q-values and Holm p-values; secondary calibration family separately corrected.
- Exclusion: Nov 28-29 removed. No SQLite opened. No bets/APIs/secrets/live processes.

## 2. Leg inventory and selection bands
| Sport | Fold | Band | threshold |delta_logit| | n selected / total | hit rate | mean ask | mean spread | dates | games |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | F1 | top2% | 0.263 | 275 / 25016 | 0.5273 | 0.5759 | 0.0452 | 98 | 142 |
| NBA | F1 | top5% | 0.208 | 993 / 25016 | 0.5126 | 0.5717 | 0.0464 | 147 | 311 |
| NBA | F1 | top10% | 0.166 | 2327 / 25016 | 0.5165 | 0.5576 | 0.0464 | 158 | 400 |
| NBA | F2 | top2% | 0.179 | 288 / 23548 | 0.5521 | 0.5509 | 0.0455 | 129 | 199 |
| NBA | F2 | top5% | 0.145 | 969 / 23548 | 0.5583 | 0.5547 | 0.0454 | 156 | 358 |
| NBA | F2 | top10% | 0.119 | 2138 / 23548 | 0.5500 | 0.5544 | 0.0461 | 159 | 414 |
| NBA | F3 | top2% | 0.172 | 4 / 577 | 1.0000 | 0.7375 | 0.0275 | 3 | 4 |
| NBA | F3 | top5% | 0.139 | 12 / 577 | 0.9167 | 0.7717 | 0.0275 | 3 | 9 |
| NBA | F3 | top10% | 0.112 | 46 / 577 | 0.7609 | 0.7298 | 0.0285 | 4 | 19 |
| NHL | F1 | top2% | 0.320 | 62 / 3008 | 0.5484 | 0.5114 | 0.0647 | 20 | 20 |
| NHL | F1 | top5% | 0.273 | 200 / 3008 | 0.5550 | 0.5405 | 0.0652 | 48 | 48 |
| NHL | F1 | top10% | 0.239 | 362 / 3008 | 0.5055 | 0.5474 | 0.0652 | 75 | 75 |
| NHL | F2 | top2% | 0.253 | 62 / 3062 | 0.4677 | 0.5218 | 0.0671 | 23 | 23 |
| NHL | F2 | top5% | 0.204 | 169 / 3062 | 0.5266 | 0.5296 | 0.0673 | 51 | 51 |
| NHL | F2 | top10% | 0.171 | 383 / 3062 | 0.5170 | 0.5220 | 0.0669 | 81 | 81 |
| NHL | F3 | top2% | 0.318 | 11 / 58 | 1.0000 | 0.9100 | 0.0236 | 1 | 3 |
| NHL | F3 | top5% | 0.274 | 13 / 58 | 1.0000 | 0.8969 | 0.0223 | 2 | 4 |
| NHL | F3 | top10% | 0.241 | 19 / 58 | 0.8947 | 0.8105 | 0.0226 | 2 | 4 |

## 3. OOS Brier / log-loss restricted to mismatch regimes (model minus market; negative = better)
| Sport | Fold | Band | n | Brier model | Brier market | dBrier gid [CI] | dBrier date [CI] | dLogLoss gid [CI] | dLogLoss date [CI] |
|---|---|---|---:|---:|---:|---|---|---|---|
| NBA | F1 | top2% | 275 | 0.25763 | 0.24885 | 0.00878 [0.00104, 0.01695] | 0.00878 [0.00117, 0.01627] | 0.01835 [0.00159, 0.03467] | 0.01835 [0.00353, 0.03380] |
| NBA | F1 | top5% | 993 | 0.25456 | 0.24669 | 0.00786 [0.00444, 0.01159] | 0.00786 [0.00403, 0.01169] | 0.01634 [0.00882, 0.02435] | 0.01634 [0.00813, 0.02411] |
| NBA | F1 | top10% | 2327 | 0.25039 | 0.24567 | 0.00471 [0.00250, 0.00690] | 0.00471 [0.00257, 0.00681] | 0.00975 [0.00544, 0.01414] | 0.00975 [0.00524, 0.01457] |
| NBA | F2 | top2% | 288 | 0.25278 | 0.25340 | -0.00062 [-0.00691, 0.00555] | -0.00062 [-0.00639, 0.00520] | -0.00075 [-0.01322, 0.01240] | -0.00075 [-0.01325, 0.01156] |
| NBA | F2 | top5% | 969 | 0.24711 | 0.24778 | -0.00066 [-0.00346, 0.00220] | -0.00066 [-0.00337, 0.00198] | -0.00113 [-0.00752, 0.00472] | -0.00113 [-0.00647, 0.00461] |
| NBA | F2 | top10% | 2138 | 0.24533 | 0.24550 | -0.00017 [-0.00169, 0.00143] | -0.00017 [-0.00171, 0.00141] | -0.00027 [-0.00368, 0.00284] | -0.00027 [-0.00346, 0.00302] |
| NBA | F3 | top2% | 4 | 0.18113 | 0.19187 | -0.01074 [-0.02815, -0.00184] | -0.01074 [-0.01951, -0.00171] | -0.04839 [-0.11487, -0.01418] | -0.04839 [-0.08176, -0.01334] |
| NBA | F3 | top5% | 12 | 0.07521 | 0.08082 | -0.00562 [-0.01343, -0.00085] | -0.00562 [-0.00697, -0.00224] | -0.02554 [-0.05657, -0.00879] | -0.02554 [-0.03096, -0.01670] |
| NBA | F3 | top10% | 46 | 0.06240 | 0.06368 | -0.00128 [-0.00376, 0.00117] | -0.00128 [-0.00212, -0.00078] | -0.00655 [-0.01640, 0.00392] | -0.00655 [-0.00902, -0.00298] |
| NHL | F1 | top2% | 62 | 0.23364 | 0.23993 | -0.00629 [-0.03790, 0.02106] | -0.00629 [-0.03893, 0.02106] | -0.01453 [-0.08108, 0.04632] | -0.01453 [-0.07441, 0.04465] |
| NHL | F1 | top5% | 200 | 0.24563 | 0.24793 | -0.00230 [-0.01731, 0.01305] | -0.00230 [-0.01855, 0.01490] | -0.00483 [-0.03709, 0.02517] | -0.00483 [-0.03549, 0.02836] |
| NHL | F1 | top10% | 362 | 0.25369 | 0.24919 | 0.00450 [-0.00638, 0.01555] | 0.00450 [-0.00525, 0.01480] | 0.00951 [-0.01093, 0.03162] | 0.00951 [-0.01222, 0.03075] |
| NHL | F2 | top2% | 62 | 0.25565 | 0.24565 | 0.01000 [-0.00885, 0.03095] | 0.01000 [-0.00998, 0.03018] | 0.02091 [-0.01923, 0.06200] | 0.02091 [-0.01733, 0.06221] |
| NHL | F2 | top5% | 169 | 0.23430 | 0.23264 | 0.00166 [-0.00783, 0.01300] | 0.00166 [-0.00764, 0.01257] | 0.00328 [-0.01719, 0.02475] | 0.00328 [-0.01706, 0.02528] |
| NHL | F2 | top10% | 383 | 0.23772 | 0.23695 | 0.00077 [-0.00460, 0.00647] | 0.00077 [-0.00449, 0.00661] | 0.00136 [-0.00980, 0.01376] | 0.00136 [-0.01022, 0.01331] |
| NHL | F3 | top2% | 11 | 0.00511 | 0.01082 | -0.00571 [-0.00638, -0.00442] | -0.00571 [-0.00571, -0.00571] | -0.03493 [-0.03980, -0.02806] | -0.03493 [-0.03493, -0.03493] |
| NHL | F3 | top5% | 13 | 0.00764 | 0.01463 | -0.00699 [-0.01172, -0.00552] | -0.00699 [-0.02037, -0.00587] | -0.03717 [-0.04411, -0.03167] | -0.03717 [-0.06246, -0.03506] |
| NHL | F3 | top10% | 19 | 0.01007 | 0.01579 | -0.00572 [-0.01008, -0.00302] | -0.00572 [-0.01233, -0.00396] | -0.02882 [-0.03902, -0.02091] | -0.02882 [-0.04303, -0.02503] |

## 4. ROI cells (maker_h25 primary stress shown; full grid in JSON)
| Sport | Fold | Band | Arch | n | ROI | gid 95% CI | date 95% CI | BH q gid | BH q date | Holm p gid |
|---|---|---|---|---:|---:|---|---|---:|---:|---:|
| NBA | F1 | top2% | singles | 275 | -6.0124% | [-16.03%, +4.66%] | [-16.00%, +3.79%] | 1.0000 | 1.0000 | 1.0000 |
| NBA | F1 | top2% | k2_cross_game | 60 | -15.7829% | [-48.40%, +20.69%] | [-48.22%, +15.75%] | 1.0000 | 1.0000 | 1.0000 |
| NBA | F1 | top2% | rollover_east_west | 24 | -22.5616% | [-81.48%, +42.99%] | [-72.39%, +48.14%] | 0.9821 | 0.9821 | 1.0000 |
| NBA | F1 | top5% | singles | 993 | -7.8700% | [-13.55%, -1.83%] | [-13.51%, -1.69%] | 1.0000 | 1.0000 | 1.0000 |
| NBA | F1 | top5% | k2_cross_game | 316 | -1.9637% | [-17.82%, +13.01%] | [-18.24%, +13.91%] | 0.8413 | 0.8413 | 1.0000 |
| NBA | F1 | top5% | rollover_east_west | 72 | -12.3513% | [-43.38%, +24.42%] | [-45.83%, +24.50%] | 0.9821 | 0.9821 | 1.0000 |
| NBA | F1 | top10% | singles | 2327 | -4.7134% | [-9.10%, -0.93%] | [-8.71%, -0.90%] | 1.0000 | 1.0000 | 1.0000 |
| NBA | F1 | top10% | k2_cross_game | 877 | -6.3537% | [-17.21%, +3.72%] | [-18.17%, +6.72%] | 1.0000 | 1.0000 | 1.0000 |
| NBA | F1 | top10% | rollover_east_west | 98 | -20.3056% | [-46.86%, +7.71%] | [-47.49%, +8.22%] | 1.0000 | 1.0000 | 1.0000 |
| NBA | F2 | top2% | singles | 288 | +3.0637% | [-7.15%, +13.41%] | [-7.84%, +13.63%] | 0.4908 | 0.4914 | 1.0000 |
| NBA | F2 | top2% | k2_cross_game | 70 | +26.2185% | [-15.10%, +71.07%] | [-14.37%, +68.57%] | 0.2491 | 0.2362 | 1.0000 |
| NBA | F2 | top2% | rollover_east_west | 30 | +9.5105% | [-50.69%, +71.47%] | [-50.27%, +72.11%] | 0.6529 | 0.6116 | 1.0000 |
| NBA | F2 | top5% | singles | 969 | +3.5316% | [-2.29%, +9.64%] | [-2.53%, +9.65%] | 0.2595 | 0.2865 | 1.0000 |
| NBA | F2 | top5% | k2_cross_game | 331 | +3.4487% | [-14.01%, +19.96%] | [-15.68%, +22.37%] | 0.5869 | 0.6023 | 1.0000 |
| NBA | F2 | top5% | rollover_east_west | 91 | +2.1137% | [-31.58%, +35.27%] | [-32.09%, +35.79%] | 0.7018 | 0.7051 | 1.0000 |
| NBA | F2 | top10% | singles | 2138 | +2.1353% | [-1.88%, +6.31%] | [-2.37%, +5.92%] | 0.3431 | 0.3610 | 1.0000 |
| NBA | F2 | top10% | k2_cross_game | 850 | +8.2635% | [-1.85%, +17.91%] | [-2.83%, +18.93%] | 0.1402 | 0.2108 | 1.0000 |
| NBA | F2 | top10% | rollover_east_west | 113 | -0.5608% | [-29.01%, +28.75%] | [-29.52%, +28.42%] | 0.7924 | 0.7859 | 1.0000 |
| NBA | F3 | top2% | singles | 4 | +36.5120% | [+7.12%, +200.00%] | [+6.99%, +88.57%] | 0.0031 | 0.0031 | 0.3676 |
| NBA | F3 | top2% | k2_cross_game | 1 | +728.4815% | [+728.48%, +728.48%] | [+728.48%, +728.48%] | 0.0031 | 0.0031 | 0.3676 |
| NBA | F3 | top2% | rollover_east_west | 0 | NA | NA | NA | NA | NA | NA |
| NBA | F3 | top5% | singles | 12 | +19.3169% | [+5.41%, +47.77%] | [+6.99%, +26.92%] | 0.0151 | 0.0031 | 1.0000 |
| NBA | F3 | top5% | k2_cross_game | 5 | +58.9570% | [+29.10%, +171.37%] | [+28.27%, +89.28%] | 0.0031 | 0.0031 | 0.3676 |
| NBA | F3 | top5% | rollover_east_west | 2 | +23.7986% | [+22.17%, +25.43%] | [+22.17%, +25.43%] | 0.0031 | 0.0031 | 0.3676 |
| NBA | F3 | top10% | singles | 46 | +4.8775% | [-5.64%, +14.90%] | [+1.21%, +8.15%] | 0.3907 | 0.0031 | 1.0000 |
| NBA | F3 | top10% | k2_cross_game | 21 | +8.7571% | [-22.60%, +38.34%] | [-2.40%, +15.43%] | 0.4865 | 0.5086 | 1.0000 |
| NBA | F3 | top10% | rollover_east_west | 2 | +23.7986% | [+22.17%, +25.43%] | [+22.17%, +25.43%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F1 | top2% | singles | 62 | +14.0518% | [-19.66%, +53.46%] | [-21.35%, +55.70%] | 0.4576 | 0.4667 | 1.0000 |
| NHL | F1 | top2% | k2_cross_game | 0 | NA | NA | NA | NA | NA | NA |
| NHL | F1 | top2% | rollover_east_west | 1 | -100.0000% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 1.0000 | 1.0000 | 1.0000 |
| NHL | F1 | top5% | singles | 200 | +8.7581% | [-11.64%, +27.62%] | [-12.12%, +26.91%] | 0.4350 | 0.4050 | 1.0000 |
| NHL | F1 | top5% | k2_cross_game | 0 | NA | NA | NA | NA | NA | NA |
| NHL | F1 | top5% | rollover_east_west | 4 | +146.1156% | [-100.00%, +392.23%] | [-100.00%, +392.23%] | 0.1553 | 0.1362 | 1.0000 |
| NHL | F1 | top10% | singles | 362 | -2.5766% | [-16.86%, +12.16%] | [-18.05%, +12.74%] | 0.8962 | 0.9094 | 1.0000 |
| NHL | F1 | top10% | k2_cross_game | 0 | NA | NA | NA | NA | NA | NA |
| NHL | F1 | top10% | rollover_east_west | 10 | +68.2683% | [-100.00%, +236.54%] | [-57.94%, +234.60%] | 0.4634 | 0.4576 | 1.0000 |
| NHL | F2 | top2% | singles | 62 | -5.0009% | [-34.65%, +20.73%] | [-32.84%, +20.32%] | 0.9143 | 0.8667 | 1.0000 |
| NHL | F2 | top2% | k2_cross_game | 0 | NA | NA | NA | NA | NA | NA |
| NHL | F2 | top2% | rollover_east_west | 0 | NA | NA | NA | NA | NA | NA |
| NHL | F2 | top5% | singles | 169 | +5.7165% | [-11.15%, +23.00%] | [-11.85%, +21.31%] | 0.4802 | 0.4908 | 1.0000 |
| NHL | F2 | top5% | k2_cross_game | 0 | NA | NA | NA | NA | NA | NA |
| NHL | F2 | top5% | rollover_east_west | 4 | +200.6202% | [-1.03%, +312.21%] | [-1.03%, +312.21%] | 0.0842 | 0.0912 | 1.0000 |
| NHL | F2 | top10% | singles | 383 | +5.2931% | [-6.04%, +16.47%] | [-6.51%, +15.81%] | 0.3868 | 0.3927 | 1.0000 |
| NHL | F2 | top10% | k2_cross_game | 0 | NA | NA | NA | NA | NA | NA |
| NHL | F2 | top10% | rollover_east_west | 16 | +47.9286% | [-51.16%, +170.08%] | [-51.43%, +170.20%] | 0.4576 | 0.4634 | 1.0000 |
| NHL | F3 | top2% | singles | 11 | +9.7892% | [+8.76%, +11.29%] | [+9.79%, +9.79%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top2% | k2_cross_game | 5 | +22.5362% | [+22.49%, +22.60%] | [+22.54%, +22.54%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top2% | rollover_east_west | 1 | +22.4346% | [+22.43%, +22.43%] | [+22.43%, +22.43%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top5% | singles | 13 | +11.3480% | [+9.82%, +17.02%] | [+10.18%, +27.56%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top5% | k2_cross_game | 5 | +22.5362% | [+22.49%, +22.60%] | [+22.54%, +22.54%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top5% | rollover_east_west | 1 | +22.4346% | [+22.43%, +22.43%] | [+22.43%, +22.43%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top10% | singles | 19 | +10.3364% | [+5.48%, +16.34%] | [+7.83%, +19.31%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top10% | k2_cross_game | 7 | +16.4545% | [+8.38%, +22.49%] | [+16.45%, +16.45%] | 0.0031 | 0.0031 | 0.3676 |
| NHL | F3 | top10% | rollover_east_west | 2 | +28.6186% | [+22.43%, +34.80%] | [+22.43%, +34.80%] | 0.0031 | 0.0031 | 0.3676 |

## 5. Taker vs maker / stress comparison (selected headline cells, top 10% band)
| Sport | Fold | Exec | Arch | n | ROI | gid CI | date CI |
|---|---|---|---|---:|---:|---|---|
| NBA | F1 | taker | singles | 2327 | -10.5782% | [-13.96%, -6.81%] | [-14.31%, -6.79%] |
| NBA | F1 | maker_h0 | singles | 2327 | -2.5263% | [-6.24%, +1.53%] | [-6.43%, +1.26%] |
| NBA | F1 | maker_h25 | singles | 2327 | -4.7134% | [-9.10%, -0.93%] | [-8.71%, -0.90%] |
| NBA | F1 | maker_h50 | singles | 2327 | -6.9004% | [-10.88%, -2.95%] | [-11.02%, -2.66%] |
| NBA | F2 | taker | singles | 2138 | -4.2277% | [-8.03%, -0.26%] | [-7.69%, -0.67%] |
| NBA | F2 | maker_h0 | singles | 2138 | +4.3221% | [+0.34%, +8.26%] | [+0.01%, +8.79%] |
| NBA | F2 | maker_h25 | singles | 2138 | +2.1353% | [-1.88%, +6.31%] | [-2.37%, +5.92%] |
| NBA | F2 | maker_h50 | singles | 2138 | -0.0514% | [-4.03%, +3.88%] | [-4.03%, +4.06%] |
| NBA | F3 | taker | singles | 46 | +2.7598% | [-7.92%, +12.14%] | [-0.00%, +7.24%] |
| NBA | F3 | maker_h0 | singles | 46 | +5.8681% | [-5.06%, +15.17%] | [+1.52%, +8.70%] |
| NBA | F3 | maker_h25 | singles | 46 | +4.8775% | [-5.64%, +14.90%] | [+1.21%, +8.15%] |
| NBA | F3 | maker_h50 | singles | 46 | +3.8869% | [-7.25%, +13.71%] | [+0.31%, +7.61%] |
| NHL | F1 | taker | singles | 362 | -10.8979% | [-23.54%, +1.55%] | [-22.84%, +1.82%] |
| NHL | F1 | maker_h0 | singles | 362 | +0.6687% | [-13.65%, +14.53%] | [-13.48%, +15.91%] |
| NHL | F1 | maker_h25 | singles | 362 | -2.5766% | [-16.86%, +12.16%] | [-18.05%, +12.74%] |
| NHL | F1 | maker_h50 | singles | 362 | -5.8219% | [-19.15%, +7.17%] | [-19.57%, +8.77%] |
| NHL | F2 | taker | singles | 383 | -4.6220% | [-14.80%, +4.88%] | [-14.50%, +5.14%] |
| NHL | F2 | maker_h0 | singles | 383 | +8.8152% | [-2.95%, +19.59%] | [-2.42%, +19.43%] |
| NHL | F2 | maker_h25 | singles | 383 | +5.2931% | [-6.04%, +16.47%] | [-6.51%, +15.81%] |
| NHL | F2 | maker_h50 | singles | 383 | +1.7710% | [-10.91%, +12.16%] | [-10.14%, +12.75%] |
| NHL | F3 | taker | singles | 19 | +8.8348% | [+4.17%, +14.48%] | [+6.47%, +17.30%] |
| NHL | F3 | maker_h0 | singles | 19 | +11.0385% | [+6.33%, +16.84%] | [+8.60%, +19.76%] |
| NHL | F3 | maker_h25 | singles | 19 | +10.3364% | [+5.48%, +16.34%] | [+7.83%, +19.31%] |
| NHL | F3 | maker_h50 | singles | 19 | +9.6342% | [+4.63%, +17.13%] | [+7.06%, +18.86%] |

## 6. Gate assessment
- EDGE gate: **False**; edge candidates: 0.
- DEPLOYABLE FIX gate: **False**; hist-positive/F3-negative candidates: 0.
- Note: F3 Dec-2026 has only 4 NBA dates and 2 NHL dates; cells with one date have degenerate date-cluster bootstrap CIs, and n=1 combo cells are degenerate. BH hits in those cells do not support an edge; no cell passes the F1+F2 gate.
- Verdict: **NO EDGE**.

## 7. Multiplicity
- Primary ROI family: m=368, BH q<=0.05 count=128, Holm p<=0.05 count=0, min BH q=0.003064, min Holm p=0.367632.
- Secondary calibration family: m=72, BH q<=0.05 count=32, Holm p<=0.05 count=0, min BH q=0.004961.

## 8. Why it missed / limits
- Signs of residual scores are small and noisy; maker-limit execution lowers fee drag, but the toxicity haircuts and 5-10% spreads can erase the edge. In F1/F2, every maker_h25 cell either has negative point ROI or a clustered 95% CI that includes zero.
- Historical F1/F2 quotes are sportsbook-derived proxies with wider spreads than Kalshi. F3 has only four NBA and two NHL Dec-2026 slate dates; single-date cells produce degenerate date-cluster bootstrap CIs, and n=1 combo cells are degenerate.
- Cross-game combos and East/West rollover compound execution errors and reduce effective sample size.

## 9. Five-line verified summary
1. **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); selective top2/5/10% |delta_logit| tactical sleeve from FBQ-365 NBA FM + FBQ-366 NHL nhl_full, F1/F2 walk-forward, zero-refit F3 Dec-2026 real Kalshi, B=1000 game+date cluster bootstrap.
2. **Primary ROI family:** m=368, BH q<=0.05=128, Holm p<=0.05=0, min BH q=0.003064, min Holm p=0.367632 (BH hits concentrated in degenerate small-n/F3 cells; no cell passes F1+F2); secondary calibration m=72, min BH q=0.004961.
3. **Maker h=25% headline (best cell per sport/fold):** NBA F1 top5pct|k2_cross_game n=316 ROI=-1.9637% gidCI=[-17.82%, +13.01%] dateCI=[-18.24%, +13.91%] q_gid=0.8413 q_date=0.8413; NBA F2 top2pct|k2_cross_game n=70 ROI=+26.2185% gidCI=[-15.10%, +71.07%] dateCI=[-14.37%, +68.57%] q_gid=0.2491 q_date=0.2362; NBA F3 top2pct|k2_cross_game n=1 ROI=+728.4815% gidCI=[+728.48%, +728.48%] dateCI=[+728.48%, +728.48%] q_gid=0.0031 q_date=0.0031.
4. **NHL:** F1 top5pct|rollover_east_west n=4 ROI=+146.1156% gidCI=[-100.00%, +392.23%] dateCI=[-100.00%, +392.23%] q_gid=0.1553 q_date=0.1362; F2 top5pct|rollover_east_west n=4 ROI=+200.6202% gidCI=[-1.03%, +312.21%] dateCI=[-1.03%, +312.21%] q_gid=0.0842 q_date=0.0912; F3 top10pct|rollover_east_west n=2 ROI=+28.6186% gidCI=[+22.43%, +34.80%] dateCI=[+22.43%, +34.80%] q_gid=0.0031 q_date=0.0031.
5. **Artifacts:** `fbq379_selective_maker_limit_tactical_sleeve_sizing_architecture.py/.json/.md`; read-only derived inputs only (no SQLite opened), no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.

