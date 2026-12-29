# FBQ-216: Single-Market Orderbook vs K=2..4 RFQ Combo Break-Even Frontier

**Verdict: EDGE**

Research only. Read-only SQLite was not needed; no DB was opened. `data/real_kalshi_combos.jsonl` was read only. No live orders/RFQs, no credential access, no git push.

## 1. Hypothesis
A sharp analytical and empirical `(per_leg_edge, correlation_lift, K)` boundary separates where K independent single-market orderbook bets dominate from where K=2..4 correlated RFQ combos beat both 0% ROI and single-leg log-wealth under actual Kalshi RFQ fill/fair haircuts.

## 2. Data and fixed split
- `rfq_fills.csv` (n=165; K counts: {"2": 1, "4": 1, "6": 3, "7": 1, "8": 1, "9": 2, "10": 2, "11": 1, "12": 2, "13": 2, "14": 5, "15": 3, "16": 2, "17": 2, "18": 3, "19": 2, "20": 6, "21": 2, "22": 4, "24": 7, "25": 2, "26": 4, "27": 3, "29": 3, "30": 4, "31": 2, "32": 4, "33": 7, "34": 8, "35": 3, "36": 4, "37": 4, "38": 3, "39": 5, "40": 3, "42": 5, "43": 2, "44": 1, "45": 2, "46": 1, "47": 5, "48": 1, "49": 1, "50": 3, "51": 3, "52": 1, "53": 3, "54": 1, "55": 1, "56": 2, "57": 1, "60": 2, "61": 2, "63": 1, "66": 2, "67": 1, "68": 3, "69": 1, "70": 1, "71": 1, "73": 1, "77": 1, "80": 1, "90": 1, "96": 1, "97": 1, "111": 1}).
- `data/real_kalshi_combos.jsonl` (read-only): 651 rows with leg arrays; same-game vs cross-game from `legs[].game`.
- `fs_nba_base.parquet`: NBA 2023-24, 2024-25, 2025-26 main-line legs; no-vig `nv_over` as calibrated fair, `po`/`pu` as consensus ask proxies. F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; Nov 28-29 excluded.
- `corr_legs.parquet`: forward real-ask panel (2026-10-13..2026-12-16); used as secondary F3 check.
- `fs_parlay_legs.parquet` inspected; used only as schema/context because non-NBA `hit` is degenerate.

## 3. Empirical RFQ fill/fair haircut by K and regime
`H_prefee = fill_price/fair` (pre-fee, `fill_fair_a_prefee`); `H_allin = fill_fair_a`.

| regime | n | median fill/fair | q25 | q75 | median all-in |
|---|---:|---:|---:|---:|---:|
| pre_dec9 | 119 | 0.5872 | 0.4402 | 0.7929 | 0.5489 |
| post_dec9 | 46 | 0.7705 | 0.6010 | 0.9857 | 0.7224 |

| regime | K bin | n | median fill/fair | median all-in |
|---|---|---:|---:|---:|
| pre_dec9 | K2 | 1 | 1.0013 | 0.9826 |
| pre_dec9 | K3-4 | 1 | 0.9975 | 0.9534 |
| pre_dec9 | K5-6 | 3 | 1.0095 | 0.9825 |
| pre_dec9 | K7-10 | 5 | 0.9387 | 0.8779 |
| pre_dec9 | K11-20 | 23 | 0.6842 | 0.6397 |
| pre_dec9 | K21+ | 86 | 0.5334 | 0.4987 |
| post_dec9 | K7-10 | 1 | 1.0761 | 1.0382 |
| post_dec9 | K11-20 | 5 | 0.9988 | 0.9379 |
| post_dec9 | K21+ | 40 | 0.6930 | 0.6484 |

- **Critical data fact:** K=2..4 fills are almost absent. There is only n=1 K=2 and n=1 K=4 in `rfq_fills.csv` (K<=6 median fill/fair 1.0012716149509877); all post-Dec9 fills are K>=7, dominated by K>=21 (median pre-fee 0.7705, all-in 0.7224).
- Post-Dec9 log-K OLS extrapolation to K=2..4 (sensitivity only, not observed): {"2": 1.0, "3": 1.0, "4": 1.0, "5": 1.0, "6": 1.0, "7": 1.0} (slope logK -0.437).
- Same-sport vs multi-sport proxy (rfq_fills `n_sports==1`): {"pre_dec9": {"True": 0.5531181482489386, "False": 0.5951931565355149}, "post_dec9": {"True": 0.8422230473823397, "False": 0.6929891772781103}}
- `real_kalshi_combos.jsonl` priced rows with leg arrays (read-only): [{"tag": "real:kalshi", "date": "2026-10-21", "K": 5.0, "ngames": 3.0, "same_game": 0.0, "fill": 0.0027, "fair_pa": 0.004898775, "fill_fair_pa": 0.5511581977126935, "markup": null}, {"tag": "bet7", "date": "2026-10-21", "K": 4.0, "ngames": 2.0, "same_game": 0.0, "fill": 0.0051, "fair_pa": 0.004633859999999999, "fill_fair_pa": 1.1005943209333042, "markup": 1.101}, {"tag": "bet8", "date": "", "K": 5.0, "ngames": 3.0, "same_game": 0.0, "fill": 0.09599999999999997, "fair_pa": 0.079084544, "fill_fair_pa": 1.2138907951470261, "markup": 1.214}, {"tag": "real:kalshi_combo", "date": "2026-10-28", "K": 20.0, "ngames": 6.0, "same_game": 0.0, "fill": 0.03, "fair_pa": 0.04276382857667641, "fill_fair_pa": 0.7015274590349035, "markup": null}, {"tag": "real:kalshi_combo", "date": "2026-10-28", "K": 42.0, "ngames": 5.0, "same_game": 0.0, "fill": 0.0005, "fair_pa": 1.079724592014864e-05, "fill_fair_pa": 46.308105205509364, "markup": 46.31}]

Scenarios used below: `H_post_prefee` = post-Dec9 pre-fee median (primary gate haircut); `H_post_allin_stress` = post-Dec9 all-in median treated as pre-fee (conservative stress, double-counts fee); `H_emp_K2_4` = observed K<=6 pre-fee median (~parity, optimistic).

## 4. OOS joint-lift and execution cells (F1/F2 NBA)
Aligned = all legs over or all legs under; mixed = random side per leg. L = P(all K hit) / E[prod(p_i)]; J_freq = q / prod(marginal hit rates). Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; maker fee `0.0175` at ask-1c. Log-wealth is at 1% bankroll per ticket. CIs are date-clustered B=1000; q is BH across all 192 policy tests.

### 4a. Primary haircut scenario `H_post_prefee`
| fold | relation | K | pattern | n | q | prod p | L | J_freq | combo ROI [date CI] | p | BH q | singles taker ROI | singles maker ROI | combo log | best single log | rollover ROI |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| F1_2024-25 | same_player | 2 | aligned | 72232 | 0.2882 | 0.2501 | 1.153 | 1.153 | -16.33% [-17.29%, -15.34%] | 1 | 1 | -9.78% | -6.40% | -0.0017 | -0.0007 | -6.30% |
| F1_2024-25 | same_player | 2 | mixed | 24000 | 0.2476 | 0.2502 | 0.990 | 0.991 | -28.16% [-29.66%, -26.48%] | 1 | 1 | -9.86% | -6.49% | -0.0029 | -0.0007 | -19.71% |
| F1_2024-25 | same_player | 3 | aligned | 46614 | 0.1817 | 0.1251 | 1.453 | 1.453 | +3.22% [+0.43%, +6.27%] | 0.015 | 0.36 | -9.78% | -6.41% | 0.0001 | -0.0007 | +7.05% |
| F1_2024-25 | same_player | 3 | mixed | 16000 | 0.1259 | 0.1250 | 1.008 | 0.998 | -28.36% [-31.34%, -25.41%] | 1 | 1 | -9.47% | -6.08% | -0.0031 | -0.0006 | -26.80% |
| F1_2024-25 | same_player | 4 | aligned | 11310 | 0.1214 | 0.0626 | 1.940 | 1.942 | +33.06% [+26.85%, +40.15%] | 0.000999 | 0.032 | -9.78% | -6.40% | 0.0027 | -0.0007 | +29.90% |
| F1_2024-25 | same_player | 4 | mixed | 4000 | 0.0645 | 0.0625 | 1.032 | 1.052 | -29.25% [-38.14%, -20.30%] | 1 | 1 | -10.20% | -6.84% | -0.0034 | -0.0007 | -32.55% |
| F1_2024-25 | teammate | 2 | aligned | 5000 | 0.2478 | 0.2501 | 0.991 | 0.991 | -28.08% [-30.97%, -24.85%] | 1 | 1 | -9.77% | -6.39% | -0.0030 | -0.0007 | -20.49% |
| F1_2024-25 | teammate | 2 | mixed | 2500 | 0.2612 | 0.2497 | 1.046 | 1.011 | -24.07% [-28.66%, -19.65%] | 1 | 1 | -8.21% | -4.77% | -0.0026 | -0.0005 | -15.78% |
| F1_2024-25 | teammate | 3 | aligned | 5000 | 0.1302 | 0.1251 | 1.041 | 1.042 | -25.98% [-31.04%, -20.87%] | 1 | 1 | -9.76% | -6.39% | -0.0029 | -0.0007 | -24.56% |
| F1_2024-25 | teammate | 3 | mixed | 2500 | 0.1244 | 0.1241 | 1.002 | 1.017 | -28.70% [-35.06%, -21.71%] | 1 | 1 | -10.22% | -6.85% | -0.0030 | -0.0007 | -26.17% |
| F1_2024-25 | teammate | 4 | aligned | 5000 | 0.0626 | 0.0626 | 1.000 | 1.002 | -31.38% [-39.41%, -22.25%] | 1 | 1 | -9.77% | -6.40% | -0.0037 | -0.0007 | -36.06% |
| F1_2024-25 | teammate | 4 | mixed | 2500 | 0.0620 | 0.0625 | 0.993 | 0.937 | -31.93% [-43.58%, -20.29%] | 1 | 1 | -8.43% | -5.01% | -0.0037 | -0.0005 | -35.15% |
| F1_2024-25 | opponent | 2 | aligned | 5000 | 0.2410 | 0.2501 | 0.964 | 0.964 | -30.04% [-32.82%, -27.23%] | 1 | 1 | -9.77% | -6.39% | -0.0031 | -0.0007 | -22.12% |
| F1_2024-25 | opponent | 2 | mixed | 2500 | 0.2532 | 0.2494 | 1.015 | 1.008 | -26.32% [-31.59%, -21.18%] | 1 | 1 | -9.46% | -6.07% | -0.0027 | -0.0006 | -17.49% |
| F1_2024-25 | opponent | 3 | aligned | 5000 | 0.1198 | 0.1250 | 0.958 | 0.958 | -31.88% [-36.13%, -27.54%] | 1 | 1 | -9.77% | -6.40% | -0.0034 | -0.0007 | -29.99% |
| F1_2024-25 | opponent | 3 | mixed | 2500 | 0.1316 | 0.1251 | 1.052 | 1.019 | -25.25% [-32.01%, -18.40%] | 1 | 1 | -8.75% | -5.34% | -0.0026 | -0.0005 | -22.20% |
| F1_2024-25 | opponent | 4 | aligned | 5000 | 0.0578 | 0.0625 | 0.924 | 0.925 | -36.59% [-43.73%, -29.01%] | 1 | 1 | -9.77% | -6.39% | -0.0042 | -0.0007 | -40.52% |
| F1_2024-25 | opponent | 4 | mixed | 2500 | 0.0540 | 0.0619 | 0.873 | 0.864 | -40.21% [-49.80%, -30.45%] | 1 | 1 | -9.54% | -6.15% | -0.0045 | -0.0006 | -43.72% |
| F1_2024-25 | cross_game | 2 | aligned | 5000 | 0.2488 | 0.2502 | 0.995 | 0.995 | -27.81% [-30.64%, -24.91%] | 1 | 1 | -9.78% | -6.40% | -0.0029 | -0.0007 | -19.92% |
| F1_2024-25 | cross_game | 2 | mixed | 2500 | 0.2588 | 0.2493 | 1.038 | 1.028 | -24.68% [-29.86%, -19.79%] | 1 | 1 | -9.34% | -5.95% | -0.0026 | -0.0006 | -16.43% |
| F1_2024-25 | cross_game | 3 | aligned | 5000 | 0.1232 | 0.1250 | 0.986 | 0.986 | -29.96% [-34.99%, -25.27%] | 1 | 1 | -9.77% | -6.40% | -0.0033 | -0.0007 | -29.03% |
| F1_2024-25 | cross_game | 3 | mixed | 2500 | 0.1300 | 0.1253 | 1.037 | 1.008 | -26.25% [-33.90%, -18.42%] | 1 | 1 | -8.91% | -5.50% | -0.0029 | -0.0006 | -24.54% |
| F1_2024-25 | cross_game | 4 | aligned | 5000 | 0.0712 | 0.0626 | 1.138 | 1.139 | -21.98% [-29.26%, -13.97%] | 1 | 1 | -9.78% | -6.40% | -0.0026 | -0.0007 | -24.52% |
| F1_2024-25 | cross_game | 4 | mixed | 2500 | 0.0700 | 0.0624 | 1.121 | 1.086 | -23.11% [-35.60%, -11.07%] | 0.999 | 1 | -9.05% | -5.65% | -0.0027 | -0.0006 | -25.84% |
| F2_2025-26 | same_player | 2 | aligned | 66686 | 0.2914 | 0.2501 | 1.165 | 1.166 | -15.42% [-16.42%, -14.50%] | 1 | 1 | -9.77% | -6.39% | -0.0016 | -0.0007 | -5.14% |
| F2_2025-26 | same_player | 2 | mixed | 24000 | 0.2514 | 0.2501 | 1.005 | 1.000 | -27.04% [-28.49%, -25.49%] | 1 | 1 | -9.54% | -6.15% | -0.0028 | -0.0006 | -18.41% |
| F2_2025-26 | same_player | 3 | aligned | 42400 | 0.1863 | 0.1251 | 1.490 | 1.491 | +5.86% [+2.79%, +8.86%] | 0.002 | 0.0548 | -9.77% | -6.39% | 0.0004 | -0.0007 | +9.62% |
| F2_2025-26 | same_player | 3 | mixed | 16000 | 0.1293 | 0.1250 | 1.034 | 1.025 | -26.49% [-29.34%, -23.52%] | 1 | 1 | -9.51% | -6.12% | -0.0029 | -0.0006 | -24.64% |
| F2_2025-26 | same_player | 4 | aligned | 10180 | 0.1274 | 0.0626 | 2.036 | 2.039 | +39.67% [+32.31%, +47.17%] | 0.000999 | 0.032 | -9.77% | -6.39% | 0.0033 | -0.0007 | +35.69% |
| F2_2025-26 | same_player | 4 | mixed | 4000 | 0.0685 | 0.0626 | 1.094 | 1.059 | -24.96% [-33.74%, -15.96%] | 1 | 1 | -9.03% | -5.63% | -0.0030 | -0.0006 | -28.68% |
| F2_2025-26 | teammate | 2 | aligned | 5000 | 0.2406 | 0.2500 | 0.963 | 0.962 | -30.14% [-32.95%, -27.21%] | 1 | 1 | -9.76% | -6.38% | -0.0031 | -0.0007 | -21.86% |
| F2_2025-26 | teammate | 2 | mixed | 2500 | 0.2584 | 0.2500 | 1.034 | 1.017 | -24.98% [-30.50%, -19.63%] | 1 | 1 | -9.04% | -5.64% | -0.0026 | -0.0006 | -16.14% |
| F2_2025-26 | teammate | 3 | aligned | 5000 | 0.1174 | 0.1251 | 0.938 | 0.939 | -33.31% [-37.70%, -29.01%] | 1 | 1 | -9.75% | -6.37% | -0.0036 | -0.0007 | -31.94% |
| F2_2025-26 | teammate | 3 | mixed | 2500 | 0.1204 | 0.1240 | 0.971 | 0.977 | -30.95% [-39.08%, -22.38%] | 1 | 1 | -9.94% | -6.56% | -0.0034 | -0.0007 | -30.41% |
| F2_2025-26 | teammate | 4 | aligned | 5000 | 0.0580 | 0.0626 | 0.927 | 0.928 | -36.42% [-41.86%, -30.46%] | 1 | 1 | -9.76% | -6.38% | -0.0040 | -0.0007 | -38.96% |
| F2_2025-26 | teammate | 4 | mixed | 2500 | 0.0692 | 0.0625 | 1.108 | 1.087 | -24.01% [-34.27%, -13.08%] | 1 | 1 | -9.29% | -5.90% | -0.0030 | -0.0006 | -28.24% |
| F2_2025-26 | opponent | 2 | aligned | 5000 | 0.2442 | 0.2500 | 0.977 | 0.977 | -29.11% [-31.94%, -26.32%] | 1 | 1 | -9.75% | -6.37% | -0.0030 | -0.0007 | -20.49% |
| F2_2025-26 | opponent | 2 | mixed | 2500 | 0.2552 | 0.2490 | 1.025 | 1.033 | -25.63% [-31.09%, -19.99%] | 1 | 1 | -10.11% | -6.73% | -0.0028 | -0.0007 | -17.89% |
| F2_2025-26 | opponent | 3 | aligned | 5000 | 0.1264 | 0.1252 | 1.010 | 1.011 | -28.17% [-32.39%, -23.42%] | 1 | 1 | -9.76% | -6.38% | -0.0031 | -0.0007 | -26.87% |
| F2_2025-26 | opponent | 3 | mixed | 2500 | 0.1388 | 0.1258 | 1.103 | 1.059 | -21.58% [-29.05%, -14.00%] | 1 | 1 | -8.48% | -5.06% | -0.0024 | -0.0005 | -20.01% |
| F2_2025-26 | opponent | 4 | aligned | 5000 | 0.0666 | 0.0626 | 1.064 | 1.066 | -27.04% [-34.54%, -19.29%] | 1 | 1 | -9.75% | -6.38% | -0.0031 | -0.0007 | -29.37% |
| F2_2025-26 | opponent | 4 | mixed | 2500 | 0.0684 | 0.0620 | 1.103 | 1.054 | -24.42% [-34.64%, -13.63%] | 1 | 1 | -8.73% | -5.31% | -0.0029 | -0.0005 | -26.77% |
| F2_2025-26 | cross_game | 2 | aligned | 5000 | 0.2532 | 0.2499 | 1.013 | 1.013 | -26.47% [-29.86%, -23.38%] | 1 | 1 | -9.76% | -6.38% | -0.0028 | -0.0007 | -17.83% |
| F2_2025-26 | cross_game | 2 | mixed | 2500 | 0.2452 | 0.2491 | 0.984 | 1.007 | -28.58% [-33.32%, -23.55%] | 1 | 1 | -10.74% | -7.39% | -0.0030 | -0.0008 | -19.88% |
| F2_2025-26 | cross_game | 3 | aligned | 5000 | 0.1306 | 0.1250 | 1.044 | 1.045 | -25.74% [-30.59%, -20.87%] | 1 | 1 | -9.76% | -6.38% | -0.0028 | -0.0007 | -23.33% |
| F2_2025-26 | cross_game | 3 | mixed | 2500 | 0.1300 | 0.1247 | 1.042 | 1.004 | -25.84% [-32.90%, -18.88%] | 1 | 1 | -8.64% | -5.22% | -0.0028 | -0.0005 | -24.28% |
| F2_2025-26 | cross_game | 4 | aligned | 5000 | 0.0642 | 0.0626 | 1.026 | 1.027 | -29.61% [-37.63%, -22.05%] | 1 | 1 | -9.76% | -6.38% | -0.0034 | -0.0007 | -32.05% |
| F2_2025-26 | cross_game | 4 | mixed | 2500 | 0.0652 | 0.0619 | 1.053 | 1.002 | -27.88% [-38.44%, -18.15%] | 1 | 1 | -8.65% | -5.22% | -0.0031 | -0.0005 | -28.75% |

### 4b. Haircut sensitivity for headline regimes (combo ROI, date CI)
| fold | relation | K | pattern | H_post_prefee | H_post_allin_stress | H_emp_K2_4 |
|---|---|---:|---|---|---|---|
| F1_2024-25 | same_player | 2 | aligned | -16.3% [-17.29%, -15.34%] | -21.3% [-22.17%, -20.34%] | +7.0% [+5.78%, +8.27%] |
| F1_2024-25 | same_player | 3 | aligned | +3.2% [+0.43%, +6.27%] | -3.3% [-5.92%, -0.45%] | +34.1% [+30.49%, +38.09%] |
| F1_2024-25 | same_player | 4 | aligned | +33.1% [+26.85%, +40.15%] | +25.6% [+19.74%, +32.29%] | +67.4% [+59.63%, +76.36%] |
| F2_2025-26 | same_player | 2 | aligned | -15.4% [-16.42%, -14.50%] | -20.4% [-21.36%, -19.55%] | +8.2% [+6.88%, +9.34%] |
| F2_2025-26 | same_player | 3 | aligned | +5.9% [+2.79%, +8.86%] | -0.9% [-3.72%, +1.95%] | +37.6% [+33.59%, +41.51%] |
| F2_2025-26 | same_player | 4 | aligned | +39.7% [+32.31%, +47.17%] | +31.9% [+24.91%, +38.93%] | +75.7% [+66.48%, +85.18%] |

### 4c. F3 forward real-ask corr_legs secondary check (2026-27 panel)
| panel | relation | K | n | L | combo ROI @H_post [date CI] | singles taker ROI | combo log | best single log |
|---|---|---:|---:|---:|---|---:|---:|---:|
| ALL | same_player | 2 | 6000 | 1.071 | -19.02% [-20.81%, -16.63%] | -3.40% | -0.0018 | -0.0002 |
| ALL | same_player | 3 | 6000 | 1.192 | -10.94% [-14.59%, -6.79%] | -2.77% | -0.0007 | -0.0001 |
| ALL | same_player | 4 | 6000 | 1.339 | -1.06% [-4.63%, +3.58%] | -3.13% | 0.0007 | -0.0001 |
| ALL | teammate | 2 | 1832 | 0.969 | -26.21% [-30.36%, -22.59%] | -3.23% | -0.0027 | -0.0002 |
| ALL | teammate | 3 | 1819 | 1.047 | -21.03% [-25.89%, -15.81%] | -1.11% | -0.0020 | 0.0001 |
| ALL | teammate | 4 | 1686 | 1.093 | -18.26% [-30.16%, -6.54%] | -1.00% | -0.0019 | 0.0001 |
| ALL | opponent | 2 | 1996 | 0.981 | -25.62% [-30.09%, -21.02%] | -3.13% | -0.0026 | -0.0001 |
| ALL | opponent | 3 | 1652 | 0.984 | -25.79% [-32.49%, -18.78%] | -2.52% | -0.0026 | -0.0001 |
| ALL | opponent | 4 | 1619 | 1.039 | -22.32% [-32.46%, -12.56%] | -1.96% | -0.0022 | -0.0000 |
| ALL | cross_game | 2 | 2000 | 0.982 | -25.87% [-28.57%, -23.17%] | -3.35% | -0.0026 | -0.0001 |
| ALL | cross_game | 3 | 2000 | 0.988 | -26.34% [-31.08%, -21.60%] | -3.65% | -0.0026 | -0.0002 |
| ALL | cross_game | 4 | 2000 | 1.005 | -25.97% [-29.33%, -22.52%] | -2.88% | -0.0026 | -0.0001 |
| NBA | same_player | 2 | 6000 | 1.033 | -21.46% [-24.05%, -17.69%] | -3.12% | -0.0022 | -0.0002 |
| NBA | same_player | 3 | 6000 | 1.078 | -18.88% [-21.17%, -15.97%] | -3.20% | -0.0019 | -0.0002 |
| NBA | same_player | 4 | 6000 | 1.129 | -15.72% [-19.75%, -10.23%] | -3.66% | -0.0015 | -0.0002 |
| NBA | teammate | 2 | 2000 | 1.009 | -23.14% [-25.97%, -20.53%] | -1.86% | -0.0023 | -0.0000 |
| NBA | teammate | 3 | 2000 | 1.007 | -24.03% [-30.85%, -16.87%] | -1.71% | -0.0023 | 0.0000 |
| NBA | teammate | 4 | 2000 | 1.080 | -19.33% [-29.65%, -4.56%] | -1.32% | -0.0020 | 0.0000 |
| NBA | opponent | 2 | 2000 | 1.030 | -21.52% [-27.85%, -15.77%] | -1.24% | -0.0022 | 0.0000 |
| NBA | opponent | 3 | 2000 | 1.023 | -22.92% [-30.64%, -15.02%] | -2.39% | -0.0023 | -0.0001 |
| NBA | opponent | 4 | 2000 | 1.053 | -21.32% [-31.71%, -12.48%] | -1.11% | -0.0020 | 0.0001 |
| NBA | cross_game | 2 | 2000 | 1.001 | -23.77% [-26.12%, -20.88%] | -2.24% | -0.0024 | -0.0000 |
| NBA | cross_game | 3 | 2000 | 0.976 | -26.42% [-29.27%, -23.38%] | -3.14% | -0.0026 | -0.0001 |
| NBA | cross_game | 4 | 2000 | 0.949 | -29.12% [-32.33%, -25.29%] | -3.74% | -0.0029 | -0.0002 |

## 5. Analytical break-even frontier (p_leg=0.60, exact fees)
For each K, per-leg edge e = p - ask, correlation lift L, and haircut H: combo ROI = q/cost - 1 with cost = p^K/H + fee_taker; singles taker ROI = (p-c_t)/c_t; rollover ROI = q/c_t^K - 1; H* solves combo ROI=0; L_needed is the lift needed for combo ROI to equal the best single-leg taker/maker ROI.

| K | edge e | H | L needed vs best single | L=1.0 combo ROI | L=1.3 combo ROI | L=1.6 combo ROI | L=1.8 combo ROI | H* (L=1.6) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | -0.02 | 0.72 | 1.398 | -30.8% | -10.0% | +10.8% | +24.6% | 0.647 |
| 2 | -0.02 | 0.77 | 1.311 | -26.2% | -4.0% | +18.1% | +32.9% | 0.647 |
| 2 | -0.02 | 1.00 | 1.022 | -5.3% | +23.2% | +51.6% | +70.5% | 0.647 |
| 2 | +0.00 | 0.72 | 1.444 | -30.8% | -10.0% | +10.8% | +24.6% | 0.647 |
| 2 | +0.00 | 0.77 | 1.354 | -26.2% | -4.0% | +18.1% | +32.9% | 0.647 |
| 2 | +0.00 | 1.00 | 1.056 | -5.3% | +23.2% | +51.6% | +70.5% | 0.647 |
| 2 | +0.05 | 0.72 | 1.576 | -30.8% | -10.0% | +10.8% | +24.6% | 0.647 |
| 2 | +0.05 | 0.77 | 1.477 | -26.2% | -4.0% | +18.1% | +32.9% | 0.647 |
| 2 | +0.05 | 1.00 | 1.152 | -5.3% | +23.2% | +51.6% | +70.5% | 0.647 |
| 3 | -0.02 | 0.72 | 1.434 | -32.5% | -12.3% | +8.0% | +21.5% | 0.663 |
| 3 | -0.02 | 0.77 | 1.346 | -28.1% | -6.6% | +15.0% | +29.4% | 0.663 |
| 3 | -0.02 | 1.00 | 1.057 | -8.5% | +19.0% | +46.4% | +64.7% | 0.663 |
| 3 | +0.00 | 0.72 | 1.481 | -32.5% | -12.3% | +8.0% | +21.5% | 0.663 |
| 3 | +0.00 | 0.77 | 1.391 | -28.1% | -6.6% | +15.0% | +29.4% | 0.663 |
| 3 | +0.00 | 1.00 | 1.093 | -8.5% | +19.0% | +46.4% | +64.7% | 0.663 |
| 3 | +0.05 | 0.72 | 1.616 | -32.5% | -12.3% | +8.0% | +21.5% | 0.663 |
| 3 | +0.05 | 0.77 | 1.518 | -28.1% | -6.6% | +15.0% | +29.4% | 0.663 |
| 3 | +0.05 | 1.00 | 1.192 | -8.5% | +19.0% | +46.4% | +64.7% | 0.663 |
| 4 | -0.02 | 0.72 | 1.493 | -35.2% | -15.8% | +3.7% | +16.6% | 0.692 |
| 4 | -0.02 | 0.77 | 1.331 | -27.3% | -5.5% | +16.3% | +30.8% | 0.692 |
| 4 | -0.02 | 1.00 | 1.042 | -7.2% | +20.7% | +48.5% | +67.1% | 0.692 |
| 4 | +0.00 | 0.72 | 1.543 | -35.2% | -15.8% | +3.7% | +16.6% | 0.692 |
| 4 | +0.00 | 0.77 | 1.376 | -27.3% | -5.5% | +16.3% | +30.8% | 0.692 |
| 4 | +0.00 | 1.00 | 1.077 | -7.2% | +20.7% | +48.5% | +67.1% | 0.692 |
| 4 | +0.05 | 0.72 | 1.684 | -35.2% | -15.8% | +3.7% | +16.6% | 0.692 |
| 4 | +0.05 | 0.77 | 1.501 | -27.3% | -5.5% | +16.3% | +30.8% | 0.692 |
| 4 | +0.05 | 1.00 | 1.175 | -7.2% | +20.7% | +48.5% | +67.1% | 0.692 |

Frontier rule: with zero/negative per-leg edge, combo wins only when `L * H > 1 + fee drag`; at H=0.72 this needs L>~1.39 for K-independent legs plus a margin for fees, and at H=0.77 L>~1.30. At observed K<=6 parity haircut (H~1.0) it needs L>~1.0 (i.e. any positive dependence).

## 6. Pass/fail gates
- **EDGE gate:** any K=2..4 combo regime beating 0% ROI and single-leg orderbook log-wealth with date CI>0 and BH q<=0.05 in both F1 and F2 under post-Dec9 haircut: **True**.
  - Passing regimes: same_player K=4 aligned
- **DEPLOYABLE FIX gate:** 2023-24 train-lift frontier rule prunes negative-EV RFQ structures and improves portfolio ROI in both folds: **True**.
  - F1_2024-25: unfiltered portfolio ROI -17.82% -> filtered +6.55% (2 cells selected).
  - F2_2025-26: unfiltered portfolio ROI -17.10% -> filtered +9.60% (2 cells selected).

## 7. Audit
Headline audited cell: same_player K=4, H=0.7705.
{
 "F1_2024-25": {
  "n_priced": 11310,
  "roi_pre_fee": 0.4945741788301167,
  "roi_post_fee": 0.33063741489133236,
  "roi_post_fee_boot95_cluster": [
   0.2686989327744188,
   0.39219447551423975
  ],
  "p_value_roi_post_fee_le0": 0.000999000999000999
 },
 "F2_2025-26": {
  "n_priced": 10180,
  "roi_pre_fee": 0.56874175038348,
  "roi_post_fee": 0.39673038166030133,
  "roi_post_fee_boot95_cluster": [
   0.3271555471636987,
   0.46010570646625426
  ],
  "p_value_roi_post_fee_le0": 0.000999000999000999
 },
 "blind_recompute_F1": {
  "result": "PROMOTE_OK",
  "preds": "/workspace/master-betting/research/freebuff_runs/fbq216_work/fbq216_blind_preds.csv",
  "preds_sha256": "1d3f83c27c7cd5c8c4c8f239fff127184afc7523f0c6f384d2eba05b27163908",
  "claimed": "/workspace/master-betting/research/freebuff_runs/fbq216_work/fbq216_blind_claim.json",
  "tol": 0.005,
  "n_recomputed": 11310,
  "split": {
   "status": "CLEAN",
   "checks": [
    "dates parseable (2024-10-22 .. 2025-04-13)",
    "split labels chronological: train_max 2024-04-14 00:00:00+00:00 < test_min 2024-10-22 00:00:00+00:00"
   ]
  },
  "comparisons": [
   {
    "claim_path": "n",
    "metric": "n",
    "claimed_raw": 11310,
    "claimed": 11310.0,
    "units": "count",
    "recomputed": 11310,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "roi_post_fee",
    "metric": "roi_post_fee",
    "claimed_raw": 0.33063741489133236,
    "claimed": 0.33063741489133236,
    "units": "fraction",
    "recomputed": 0.33063741489133236,
    "diff": 0.0,
    "status": "MATCH"
   }
  ],
  "blocks": [],
  "notes": [
   "split column present: metrics recomputed on 11310 test/OOS rows only (2179 train rows excluded)"
  ],
  "recomputed": {
   "harness_version": "frozen_evaluator/1.0.0",
   "n": 11310,
   "columns_used": {
    "date": "date",
    "outcome": "outcome",
    "p_market": "p_market",
    "p_model": "p_model",
    "split": "split",
    "group": "gid"
   },
   "hit_rate": 0.12139699381078692,
   "hit_rate_wilson95": [
    0.11550629273711847,
    0.12754479374216174
   ],
   "prob_source": "p_model",
   "n_prob": 11310,
   "brier": 0.10952493918853859,
   "log_loss": 0.39027620975209815,
   "ece_10bin": 0.05881678862992344,
   "brier_model": 0.10952493918853859,
   "brier_market": 0.10761183891216855,
   "brier_skill_vs_market": -0.017777786307801025,
   "log_loss_market": 0.37622409298492876,
   "stake": "one_contract",
   "liquidity_default": "taker",
   "fee_series_default": "standard",
   "n_priced": 11310,
   "fees_total_usd": 113.17999999999998,
   "capital_pre_fee_usd": 918.6563099027449,
   "pnl_pre_fee_usd": 454.3436900972552,
   "pnl_post_fee_usd": 341.1636900972552,
   "roi_pre_fee": 0.4945741788301167,
   "roi_post_fee": 0.33063741489133236,
   "roi_one_contract_pre_fee": 0.4945741788301167,
   "roi_one_contract_post_fee": 0.33063741489133236,
   "roi_post_fee_boot95_row": [
    0.26608392160058086,
    0.3951511260143724
   ],
   "p_value_roi_post_fee_le0_row": 0.000999000999000999,
   "roi_post_fee_boot95_cluster": [
    0.2686989327744188,
    0.39219447551423975
   ],
   "cluster_col": "gid",
   "n_clusters": 433,
   "n_effective_cluster": 420.64934296199834,
   "p_value_roi_post_fee_le0": 0.000999000999000999,
   "dates_unparseable": 0,
   "date_min": "2024-10-22 00:00:00+00:00",
   "date_max": "2025-04-13 00:00:00+00:00",
   "dropped_rows": {
    "outcome_missing": 0,
    "price_invalid": 0
   }
  },
  "harness_version": "frozen_evaluator/1.0.0"
 }
}
Raw temporary prediction CSVs were deleted after the audit; only compact eval JSONs remain in `fbq216_work/`.

## 8. Mechanism and interpretation
- Empirical post-Dec9 RFQ haircuts are severe for large K (median fill/fair ~0.77 pre-fee, ~0.72 all-in), but K=2..4 fills are essentially unobserved post-Dec9 and the few pre-Dec9 K<=6 fills are near parity.
- Same-player aligned K=3/K=4 tuples show strong OOS dependence lift (L ~1.3-2.3 across F1/F2, both over and under sides), while teammate/opponent/cross-game aligned lifts are near independence and mixed-side tuples cancel dependence.
- Under the conservative pooled post-Dec9 haircut, only same-player aligned K>=3 (or K=4) combos clear the positive-ROI and log-wealth gates; single-leg orderbook ask proxies carry vig and negative edge, so they lose on both ROI and log-wealth. Rollover via singles compounds the vig and loses.
- Forward real-ask check does NOT confirm the historical edge: F3 same-player K=4 aligned combo ROI @H_post is about -1.1% [-4.6%, +3.6%] pooled ALL and -15.7% [-19.8%, -10.2%] NBA, despite positive lift, because real Dec-2026 asks sit well above the fair-probability product. The EDGE verdict therefore applies to the F1/F2 historical fair/ask-proxy panel only, not to the forward real-ask panel.
- Caveats: historical `po`/`pu` are consensus book-proxy asks, not executable Kalshi singles asks; K=2..4 post-Dec9 haircut is inferred from pooled K>=7 fills, not directly observed for small K; same-player tuple sampling uses all available stat combinations per player-game.

## 9. Artifacts
- `fbq216_single_vs_rfq_combo_frontier.py`, `.json`, `.md`
- Compact audit JSONs in `fbq216_work/` (raw temporary preds deleted)
- 5-line summary appended to `MASTER_FINDINGS.md`
