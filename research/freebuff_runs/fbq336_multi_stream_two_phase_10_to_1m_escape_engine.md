# FBQ-336 — Multi-Stream 1-Year & 3-Year Integer-Contract Escape Engine ($10 -> $100 -> $1M)

**Verdict: EDGE + DEPLOYABLE FIX** — EDGE=True, DEPLOYABLE_FIX=True. Generated 2026-12-23T17:19:43Z. Smoke=False, N_paths=2000, B_boot=1000.

## 1. Design
- Exact $1 minimum/integer-contract, cent-rounded Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, per-ticket liquidity cap, dynamic bankroll ledger.
- Streams (strict chronological OOS; F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26; Nov 28-29 excluded; zero gid overlap asserted):
  - **S1** FBQ-311/313 NFL <1h conformal-abstain stream; empirical gap grid `0c / +3.95c` (primary +3.95c).
  - **S2** FBQ-316 M2_monotonic_lgbm + Temperature/Beta NBA/NHL daily stream; real-ask markup grid `+0c / +2c / +3c` (primary +2c).
  - **S3** FBQ-308 verified-EDGE shooting-NO same-player clusters; RFQ haircut grid `H in {0.618, 0.70, 0.7705, 0.85}` (primary 0.7705; optional disable when H<0.65).
- Combined multi-stream portfolio: equal 1/3 sizing share per active stream, top-1 edge opportunity per stream/day; compared against each single stream on identical paired paths.
- Policy grid: `B0 in {10,20,30,50,100,500}` x caps `{250,1000,5000}` x `B_switch in {25,50,100,250}` x Kelly `{0.15,0.25,0.35,0.50}` x drawdown governor `{off,on}` (half size at >=25% drawdown, pause at >=50%).
- Phase 1 (B < B_switch): flat $1 top tickets; Phase 2: fractional Kelly with $1 minimum contract floor and cap; N=2000 paired date-block-bootstrap paths (block=5) over 200 active days (1-year snapshot) and 600 active days (3-year horizon).

## 2. Stream reconstruction & OOS audit
| Stream | Fold | n | ROI (primary stress, base rows) | Notes |
|---|---|---:|---:|---|
| S1 | F1 | 811 | +10.79% | n_opp_1h=12150, hit=0.6374845869297164 |
| S1 | F2 | 838 | +15.30% | n_opp_1h=13992, hit=0.6467780429594272 |
| S3 | F1 | 18277 | NA | dates=160, gids=434, gate_cells=10 |
| S3 | F2 | 16290 | NA | dates=159, gids=427, gate_cells=10 |
| S2 | F1 | 16852 | +2.84% | selected base-eligible (p_model>ask+fee); temp_sel=16852, beta_sel=14880 |
| S2 | F2 | 35542 | +2.20% | selected base-eligible (p_model>ask+fee); temp_sel=35542, beta_sel=29539 |

### Stream ROI tests (date- and gid-clustered B=1000 bootstrap CIs; full-family BH/Holm)
| Stream | Stress | Fold | n | ROI | date CI95 | date q_BH | gid CI95 | gid q_BH |
|---|---|---|---:|---:|---|---:|---|---:|
| S1 | baseline_markup | F1 | 811 | +10.79% | [+2.69%, +19.92%] | 0.01298 | [+2.19%, +18.36%] | 0.01556 |
| S1 | baseline_markup | F2 | 838 | +15.30% | [+6.49%, +23.17%] | 0.002603 | [+6.03%, +23.84%] | 0.002603 |
| S1 | gap_q90_replace_3.95c | F1 | 751 | +9.44% | [+1.03%, +17.79%] | 0.04052 | [+1.57%, +17.57%] | 0.02838 |
| S1 | gap_q90_replace_3.95c | F2 | 689 | +16.05% | [+6.83%, +25.76%] | 0.00779 | [+4.88%, +25.43%] | 0.01298 |
| S2 | markup=0.00 | F1 | 16852 | +2.84% | [+1.11%, +4.41%] | 0.002603 | [+1.23%, +4.41%] | 0.002603 |
| S2 | markup=0.00 | F2 | 35542 | +2.20% | [+1.37%, +3.04%] | 0.002603 | [+1.33%, +2.97%] | 0.002603 |
| S2 | markup=0.02 | F1 | 3797 | -1.15% | [-5.52%, +3.22%] | 1 | [-5.16%, +3.38%] | 1 |
| S2 | markup=0.02 | F2 | 3265 | +5.26% | [+2.04%, +7.98%] | 0.002603 | [+2.48%, +8.18%] | 0.002603 |
| S2 | markup=0.03 | F1 | 1408 | -6.43% | [-13.42%, +0.27%] | 1 | [-13.47%, +0.81%] | 1 |
| S2 | markup=0.03 | F2 | 562 | +4.63% | [-4.08%, +12.61%] | 0.325 | [-3.07%, +11.31%] | 0.3102 |
| S3 | H=0.6180 | F1 | 10950 | +5.46% | [+0.29%, +10.44%] | 0.05571 | [+0.14%, +10.40%] | 0.05823 |
| S3 | H=0.6180 | F2 | 8712 | +11.57% | [+6.59%, +16.93%] | 0.002603 | [+5.42%, +17.66%] | 0.002603 |
| S3 | H=0.7000 | F1 | 16261 | +12.62% | [+7.97%, +17.25%] | 0.002603 | [+7.98%, +16.94%] | 0.002603 |
| S3 | H=0.7000 | F2 | 14767 | +15.43% | [+11.32%, +19.73%] | 0.002603 | [+10.48%, +20.12%] | 0.002603 |
| S3 | H=0.7705 | F1 | 18107 | +22.06% | [+17.34%, +26.67%] | 0.002603 | [+17.22%, +26.58%] | 0.002603 |
| S3 | H=0.7705 | F2 | 16130 | +24.95% | [+20.62%, +29.50%] | 0.002603 | [+20.08%, +30.09%] | 0.002603 |
| S3 | H=0.8500 | F1 | 18255 | +33.87% | [+28.99%, +38.79%] | 0.002603 | [+28.68%, +39.01%] | 0.002603 |
| S3 | H=0.8500 | F2 | 16276 | +36.99% | [+32.38%, +41.98%] | 0.002603 | [+31.29%, +42.58%] | 0.002603 |

## 3. Headline simulation (cap=$1000, B_switch=$100, kelly=0.25x, governor=off)
Rows: B0 x fold x streamset x horizon. P(ruin) = any wealth <$1; P($100)/P($10k)/P($1M); median terminal; mean log-wealth (ln, floor 0.01); median days to target.
| Fold | Stream | B0 | Hz | P(ruin) | P($100) | P($10k) | P($1M) | Median W | Mean lnW | Days $100 | Days $1M |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | S1 | $10 | 200d | 0.0285 | 0.0000 | 0.0000 | 0.0000 | $18.63 | 2.676 | NA | NA |
| F1 | S1 | $20 | 200d | 0.0005 | 0.0000 | 0.0000 | 0.0000 | $28.64 | 3.327 | NA | NA |
| F1 | S1 | $50 | 200d | 0.0000 | 0.0000 | 0.0000 | 0.0000 | $58.64 | 4.069 | NA | NA |
| F1 | S1 | $100 | 200d | 0.0000 | 0.9925 | 0.0000 | 0.0000 | $179.13 | 5.154 | 1 | NA |
| F1 | S1 | $500 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $993.97 | 6.915 | 1 | NA |
| F1 | S1 | $10 | 600d | 0.0485 | 0.0000 | 0.0000 | 0.0000 | $37.09 | 3.179 | NA | NA |
| F1 | S1 | $20 | 600d | 0.0015 | 0.0000 | 0.0000 | 0.0000 | $47.16 | 3.794 | NA | NA |
| F1 | S1 | $50 | 600d | 0.0000 | 0.0420 | 0.0000 | 0.0000 | $77.16 | 4.335 | 545 | NA |
| F1 | S1 | $100 | 600d | 0.0000 | 0.9995 | 0.0000 | 0.0000 | $693.69 | 6.467 | 1 | NA |
| F1 | S1 | $500 | 600d | 0.0000 | 1.0000 | 0.0495 | 0.0000 | $4,063.62 | 8.312 | 1 | NA |
| F1 | S2 | $10 | 200d | 0.3530 | 0.0000 | 0.0000 | 0.0000 | $12.57 | 0.233 | NA | NA |
| F1 | S2 | $20 | 200d | 0.0815 | 0.0000 | 0.0000 | 0.0000 | $24.39 | 2.506 | NA | NA |
| F1 | S2 | $50 | 200d | 0.0000 | 0.0000 | 0.0000 | 0.0000 | $54.40 | 3.959 | NA | NA |
| F1 | S2 | $100 | 200d | 0.0000 | 0.9630 | 0.0000 | 0.0000 | $96.62 | 4.592 | 1 | NA |
| F1 | S2 | $500 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $467.38 | 6.139 | 1 | NA |
| F1 | S2 | $10 | 600d | 0.5075 | 0.0005 | 0.0000 | 0.0000 | $0.00 | -0.632 | 586 | NA |
| F1 | S2 | $20 | 600d | 0.2110 | 0.0025 | 0.0000 | 0.0000 | $31.97 | 1.837 | 560 | NA |
| F1 | S2 | $50 | 600d | 0.0065 | 0.0805 | 0.0000 | 0.0000 | $63.09 | 4.023 | 483 | NA |
| F1 | S2 | $100 | 600d | 0.0000 | 0.9860 | 0.0000 | 0.0000 | $95.67 | 4.589 | 1 | NA |
| F1 | S2 | $500 | 600d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $402.63 | 6.007 | 1 | NA |
| F1 | S3 | $10 | 200d | 0.5525 | 0.0010 | 0.0000 | 0.0000 | $0.00 | -0.956 | 186 | NA |
| F1 | S3 | $20 | 200d | 0.2510 | 0.0045 | 0.0000 | 0.0000 | $32.97 | 1.560 | 171 | NA |
| F1 | S3 | $50 | 200d | 0.0125 | 0.1145 | 0.0000 | 0.0000 | $64.63 | 3.969 | 157 | NA |
| F1 | S3 | $100 | 200d | 0.0000 | 0.9590 | 0.0000 | 0.0000 | $93.20 | 4.689 | 4 | NA |
| F1 | S3 | $500 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $611.21 | 6.395 | 1 | NA |
| F1 | S3 | $10 | 600d | 0.6300 | 0.1270 | 0.0000 | 0.0000 | $0.00 | -1.341 | 444 | NA |
| F1 | S3 | $20 | 600d | 0.3650 | 0.2350 | 0.0000 | 0.0000 | $49.75 | 1.009 | 430 | NA |
| F1 | S3 | $50 | 600d | 0.0630 | 0.5600 | 0.0000 | 0.0000 | $82.86 | 3.879 | 313 | NA |
| F1 | S3 | $100 | 600d | 0.0035 | 0.9895 | 0.0005 | 0.0000 | $94.17 | 4.885 | 4 | NA |
| F1 | S3 | $500 | 600d | 0.0000 | 1.0000 | 0.0735 | 0.0000 | $817.14 | 6.713 | 1 | NA |
| F1 | COMBINED | $10 | 200d | 0.3905 | 0.0040 | 0.0000 | 0.0000 | $28.32 | 0.496 | 176 | NA |
| F1 | COMBINED | $20 | 200d | 0.1420 | 0.0180 | 0.0000 | 0.0000 | $47.13 | 2.656 | 186 | NA |
| F1 | COMBINED | $50 | 200d | 0.0025 | 0.2510 | 0.0000 | 0.0000 | $77.49 | 4.272 | 151 | NA |
| F1 | COMBINED | $100 | 200d | 0.0000 | 0.9990 | 0.0000 | 0.0000 | $145.32 | 4.961 | 1 | NA |
| F1 | COMBINED | $500 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $725.56 | 6.581 | 1 | NA |
| F1 | COMBINED | $10 | 600d | 0.4155 | 0.3770 | 0.0000 | 0.0000 | $66.53 | 0.805 | 414 | NA |
| F1 | COMBINED | $20 | 600d | 0.1765 | 0.5720 | 0.0000 | 0.0000 | $99.63 | 3.079 | 397 | NA |
| F1 | COMBINED | $50 | 600d | 0.0110 | 0.8690 | 0.0000 | 0.0000 | $156.42 | 4.924 | 276 | NA |
| F1 | COMBINED | $100 | 600d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $298.78 | 5.688 | 1 | NA |
| F1 | COMBINED | $500 | 600d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $1,516.75 | 7.318 | 1 | NA |
| F2 | S1 | $10 | 200d | 0.0000 | 0.0000 | 0.0000 | 0.0000 | $28.09 | 3.306 | NA | NA |
| F2 | S1 | $20 | 200d | 0.0000 | 0.0000 | 0.0000 | 0.0000 | $38.09 | 3.624 | NA | NA |
| F2 | S1 | $50 | 200d | 0.0000 | 0.0000 | 0.0000 | 0.0000 | $68.09 | 4.215 | NA | NA |
| F2 | S1 | $100 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $575.85 | 6.352 | 1 | NA |
| F2 | S1 | $500 | 200d | 0.0000 | 1.0000 | 0.0095 | 0.0000 | $3,151.97 | 8.069 | 1 | NA |
| F2 | S1 | $10 | 600d | 0.0000 | 0.0000 | 0.0000 | 0.0000 | $63.69 | 4.139 | NA | NA |
| F2 | S1 | $20 | 600d | 0.0000 | 0.0070 | 0.0000 | 0.0000 | $73.69 | 4.290 | 576 | NA |
| F2 | S1 | $50 | 600d | 0.0000 | 0.6565 | 0.0000 | 0.0000 | $137.94 | 5.168 | 503 | NA |
| F2 | S1 | $100 | 600d | 0.0000 | 1.0000 | 0.8315 | 0.0000 | $17,021.05 | 9.643 | 1 | NA |
| F2 | S1 | $500 | 600d | 0.0000 | 1.0000 | 1.0000 | 0.0000 | $32,298.76 | 10.358 | 1 | NA |
| F2 | S2 | $10 | 200d | 0.0080 | 0.0000 | 0.0000 | 0.0000 | $44.52 | 3.699 | NA | NA |
| F2 | S2 | $20 | 200d | 0.0000 | 0.0000 | 0.0000 | 0.0000 | $54.52 | 3.977 | NA | NA |
| F2 | S2 | $50 | 200d | 0.0000 | 0.0850 | 0.0000 | 0.0000 | $84.52 | 4.430 | 183 | NA |
| F2 | S2 | $100 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $192.32 | 5.256 | 1 | NA |
| F2 | S2 | $500 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $1,060.32 | 6.965 | 1 | NA |
| F2 | S2 | $10 | 600d | 0.0080 | 0.7915 | 0.0000 | 0.0000 | $128.82 | 4.797 | 491 | NA |
| F2 | S2 | $20 | 600d | 0.0000 | 0.9200 | 0.0000 | 0.0000 | $157.15 | 5.053 | 447 | NA |
| F2 | S2 | $50 | 600d | 0.0000 | 0.9990 | 0.0000 | 0.0000 | $289.43 | 5.655 | 284 | NA |
| F2 | S2 | $100 | 600d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $840.01 | 6.726 | 1 | NA |
| F2 | S2 | $500 | 600d | 0.0000 | 1.0000 | 0.0185 | 0.0000 | $4,978.18 | 8.498 | 1 | NA |
| F2 | S3 | $10 | 200d | 0.2190 | 0.1570 | 0.0000 | 0.0000 | $63.68 | 2.310 | 172 | NA |
| F2 | S3 | $20 | 200d | 0.0465 | 0.2725 | 0.0000 | 0.0000 | $77.92 | 3.935 | 165 | NA |
| F2 | S3 | $50 | 200d | 0.0000 | 0.6775 | 0.0000 | 0.0000 | $97.85 | 4.829 | 127 | NA |
| F2 | S3 | $100 | 200d | 0.0000 | 0.9945 | 0.0030 | 0.0000 | $369.84 | 5.941 | 3 | NA |
| F2 | S3 | $500 | 200d | 0.0000 | 1.0000 | 0.1055 | 0.0000 | $2,469.92 | 7.811 | 1 | NA |
| F2 | S3 | $10 | 600d | 0.2220 | 0.7650 | 0.0725 | 0.0000 | $458.44 | 4.297 | 277 | NA |
| F2 | S3 | $20 | 600d | 0.0495 | 0.9340 | 0.1000 | 0.0000 | $870.66 | 6.396 | 253 | NA |
| F2 | S3 | $50 | 600d | 0.0000 | 0.9960 | 0.2290 | 0.0000 | $2,190.30 | 7.667 | 157 | NA |
| F2 | S3 | $100 | 600d | 0.0000 | 1.0000 | 0.5185 | 0.0000 | $8,682.75 | 8.978 | 3 | NA |
| F2 | S3 | $500 | 600d | 0.0000 | 1.0000 | 0.8910 | 0.0000 | $56,021.79 | 10.540 | 1 | NA |
| F2 | COMBINED | $10 | 200d | 0.0790 | 0.7345 | 0.0000 | 0.0000 | $127.83 | 4.137 | 144 | NA |
| F2 | COMBINED | $20 | 200d | 0.0065 | 0.8705 | 0.0000 | 0.0000 | $149.19 | 4.933 | 133 | NA |
| F2 | COMBINED | $50 | 200d | 0.0000 | 0.9865 | 0.0000 | 0.0000 | $217.44 | 5.378 | 86 | NA |
| F2 | COMBINED | $100 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $417.78 | 6.038 | 1 | NA |
| F2 | COMBINED | $500 | 200d | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $2,257.16 | 7.720 | 1 | NA |
| F2 | COMBINED | $10 | 600d | 0.0790 | 0.9210 | 0.0190 | 0.0000 | $2,382.39 | 6.857 | 155 | NA |
| F2 | COMBINED | $20 | 600d | 0.0065 | 0.9935 | 0.0270 | 0.0000 | $2,865.09 | 7.878 | 140 | NA |
| F2 | COMBINED | $50 | 600d | 0.0000 | 1.0000 | 0.1000 | 0.0000 | $4,338.15 | 8.372 | 86 | NA |
| F2 | COMBINED | $100 | 600d | 0.0000 | 1.0000 | 0.4270 | 0.0000 | $8,721.85 | 9.066 | 1 | NA |
| F2 | COMBINED | $500 | 600d | 0.0000 | 1.0000 | 0.9935 | 0.0000 | $44,390.80 | 10.671 | 1 | NA |

## 4. Stress sensitivity at baseline policy (switch=$100, kelly=0.25x, gov=off)
Baseline policy extra stresses are in JSON `simulation.stress_baseline_policy`; key 3-year B0=$50, cap=$1000 cells:
| Fold | Stream | Stress | P(ruin) | P($100) | P($10k) | P($1M) | Median W | Mean lnW |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | S1 | baseline_markup | 0.0000 | 0.0315 | 0.0000 | 0.0000 | $70.04 | 4.217 |
| F1 | S2 | markup=0.02 | 0.0805 | 0.0065 | 0.0000 | 0.0000 | $37.46 | 2.918 |
| F1 | S2 | markup=0.03 | 0.1440 | 0.0005 | 0.0000 | 0.0000 | $27.22 | 2.179 |
| F1 | S3 | H=0.6180 | 0.0050 | 0.9865 | 0.0030 | 0.0000 | $442.55 | 6.091 |
| F1 | S3 | H=0.7000 | 0.0085 | 0.9555 | 0.0010 | 0.0000 | $196.65 | 5.402 |
| F1 | S3 | H=0.8500 | 0.0005 | 0.9990 | 0.4230 | 0.0000 | $5,307.60 | 8.490 |
| F1 | COMBINED | optimistic | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $1,080.67 | 6.990 |
| F1 | COMBINED | harsh | 0.0030 | 0.9745 | 0.0000 | 0.0000 | $253.83 | 5.492 |
| F1 | COMBINED | severe | 0.0280 | 0.0530 | 0.0000 | 0.0000 | $53.94 | 3.681 |
| F2 | S1 | baseline_markup | 0.0000 | 0.7805 | 0.0000 | 0.0000 | $202.44 | 5.455 |
| F2 | S2 | markup=0.02 | 0.0000 | 0.9990 | 0.0000 | 0.0000 | $154.81 | 5.039 |
| F2 | S2 | markup=0.03 | 0.0000 | 0.2165 | 0.0000 | 0.0000 | $88.46 | 4.472 |
| F2 | S3 | H=0.6180 | 0.0100 | 0.9790 | 0.0000 | 0.0000 | $336.11 | 5.783 |
| F2 | S3 | H=0.7000 | 0.0075 | 0.9680 | 0.0035 | 0.0000 | $272.82 | 5.687 |
| F2 | S3 | H=0.8500 | 0.0000 | 1.0000 | 0.9475 | 0.0000 | $79,335.45 | 10.999 |
| F2 | COMBINED | optimistic | 0.0000 | 1.0000 | 0.9295 | 0.0000 | $28,206.72 | 10.194 |
| F2 | COMBINED | harsh | 0.0000 | 1.0000 | 0.0000 | 0.0000 | $1,304.91 | 7.189 |
| F2 | COMBINED | severe | 0.0000 | 0.9970 | 0.0000 | 0.0000 | $259.16 | 5.538 |

## 5. Multiplicity, gates and verdict
- Full family: **13860** tests (36 stream-ROI + 13824 paired dominance); BH q<=0.05: **5467**; Holm<=0.05: **5236**; min BH q=2.748e-300, min raw p=1e-300.
- **EDGE gate:** **True** (3 stream cells passing both folds, both clusters, CI>0 and BH q<=0.05).
- **DEPLOYABLE_FIX gate:** **True** (90 policy cells where COMBINED dominates all three singles on paired 3-year mean log-wealth in both folds with CI>0 and BH q<=0.05).
- **Verdict: EDGE + DEPLOYABLE FIX**.

## 6. F3 Dec-2026 zero-refit sanity check
- S1: FBQ-311/313: odds_hist.db has no NFL prop snapshots after 2026-01-04; fs_parlay_forward_legs.parquet has no NFL rows.
- S2: FBQ-316 F3 Dec-2026 zero-refit NBA/NHL forward real-ask sanity reported in parent JSON (M2 temperature collated-selected ROI negative/near zero).
  - NBA|F3 temperature: ROI=-0.02206343, n=657, CI=[-0.07416988, 0.01736277], q_BH=1.0
  - NBA|F3 beta: ROI=-0.04189008, n=3367, CI=[-0.05968792, -0.02179934], q_BH=1.0
  - NHL|F3 temperature: ROI=-0.07975461, n=5, CI=[-0.36708861, 0.19047619], q_BH=0.83807071
  - NHL|F3 beta: ROI=-0.3902439, n=3, CI=[-0.3902439, -0.3902439], q_BH=1.0
  - POOLED|F3 temperature: ROI=0.00113902, n=209, CI=[-0.06017512, 0.06290694], q_BH=0.66400409
  - POOLED|F3 beta: ROI=-0.04033702, n=3248, CI=[-0.05558996, -0.02628629], q_BH=1.0
- S3: FBQ-308 F3 Dec-2026 NBA real-ask same-player NO cells: mid-band insufficient, high-band ROI negative at H=0.7705; no EDGE claim.

## 7. Limitations
- Date-block bootstrap resamples each fold's active test-season dates in circular blocks of 5; 600-day paths are horizon stress paths repeating the same season distribution, not new seasons.
- Combined portfolio allocates equal 1/3 sizing share per active stream per day and uses top-1 highest-edge opportunity per stream per day (max 3 tickets/day).
- $1 minimum stake enforced by minimum contracts ceil(1/cost) when desired stake>0 (fractional Kelly overbet friction at small bankrolls).
- Historical asks are proxy/consensus plus recorded markup; real executable order-book quotes are not available historically. Stress grids cover ask-gap/markup/RFQ haircut risk.
- F3 Dec-2026 zero-refit is descriptive only where data exists (S2/S3 parent artifacts); S1 Dec-2026 NFL <1h unavailable in read-only data.
- Read-only inputs only; no SQLite writes; no bets/RFQ/trading APIs; no secrets; no live processes touched; no raw prediction dumps retained.
- Artifacts: `fbq336_multi_stream_two_phase_10_to_1m_escape_engine.py/.json/.md`.
