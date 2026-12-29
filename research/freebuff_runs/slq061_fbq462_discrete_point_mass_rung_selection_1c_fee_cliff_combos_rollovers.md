# SLQ-061 — FBQ-462 Discrete Point-Mass Monetization: Rung Selection, 1c Fee Cliff, Combos & Rollovers

**Verdict: DEPLOYABLE FIX** — EDGE=False, DEPLOYABLE_FIX=True. Generated 2026-12-25T14:40:31.719626+00:00.

- **Confidence:** High that no post-fee taker/monetization edge is demonstrated in F3 under the registered gates; moderate that CMP_GLM's point-mass calibration fix remains useful; low/unknown on live RFQ combos and cross-day rollover availability.
- **Strongest counterargument tested:** Strongest counterargument tested: warm model-vs-real-vig-market edge (CMP_GLM beating real-vig consensus_main on F1/F2) could mean any F3 taker result is noise or maker adverse selection rather than usable edge. Historical matched market tests = 0 q<=0.05 hits (market_close baseline); F3 calibration vs Gaussian hits=1. No synthetic fair/ask or translated_main_fair ROI is claimed.
- **Why:** EDGE=False: nominal significant ROI hits=0 after BH; edge hits after XRES-033/14-date gates=0. DEPLOYABLE_FIX=True because F3 CMP_GLM beats continuous-Gaussian B1_cont_GLM on calibration with q<=0.05 = 1 (model is deployable as a point-mass calibration fix, not as a proven post-fee monetization edge). Multiplicity: 191 tests, BH<=0.05=50, Holm<=0.05=0.

## Coverage / Guardrails
- Quote-time log: rows=2,951,200, unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled ET dates=22; full F3 coverage gate=True.
- F3 target low-count legs=3,749 over 17 ET dates (2026-12-03..2026-12-23); by series={'KXNBA3PT': 1995, 'KXNBAAST': 1435, 'KXNHLPTS': 319}; KXNHLSOG settled F3 rows=0 (not estimable on F3; historical only).
- Candidate rung-sides=7,498; pmf_CMP_GLM>=0.15=4,392; primary pmf>=0.15 & ask 0.35-0.90=2,315; qualifying ticket pool Q (max edge per player-game-stat, edge>=0.01)=440 over 17 dates.
- Exact fee formula: `ceil(0.07*p*(1-p)*100)/100`; at p=0.82 fee=2c, at p=0.83 fee=1c; last 2c price=0.82, first 1c price=0.83.
- No synthetic fair/ask or translated_main_fair ROI; no SQLite writes; all dates ET; Nov 28-29 excluded.

## Fee Cliff Audit
- Requested bands: `<0.70`, `0.70-0.82`, `0.82-0.90`, `>0.90`; exact cliff bands also reported: `0.80-0.82_2c` vs `0.83-0.90_1c`.
- Requested band label is 0.82-0.90, but exact ceil formula gives 2c at p=0.82 and first 1c at p=0.83; both requested bands and exact cliff bands are reported.

## RFQ Empirical Cuts
- `data/real_kalshi_combos.jsonl`: raw=1779, pregame=215, excl Nov28-29=17.
- Sub-25x (`price>0.04`, n=31): median cut=+1.1064, p25=+0.9880, p75=+1.2789; all-combo median=+1.6005; H29 prior=+1.0854.
- Primary combo cut scenario `median_sub25`; sensitivities `p25_sub25`, `p75_sub25`, `median_all`, `h29_prior` reported for every combo K.

## Historical F1/F2 OOS Counterargument Test (real-vig consensus_main only)
| Sport | Stat | Fold | n | mkt_cov | Brier CMP_GLM | Brier Gauss | Brier Mkt | dLL Gauss | dLL Mkt |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | tpm | F1 | 17,778 | 30.0% | +0.1794 | +0.1829 | +0.2376 | -0.0084 | -0.1333 |
| NBA | tpm | F2 | 16,743 | 30.9% | +0.1804 | +0.1832 | +0.2396 | -0.0067 | -0.1361 |
| NBA | ast | F1 | 12,604 | 19.2% | +0.1592 | +0.1619 | +0.2470 | -0.0069 | -0.2068 |
| NBA | ast | F2 | 11,492 | 17.7% | +0.1591 | +0.1607 | +0.2457 | -0.0041 | -0.2027 |
| NHL | points | F1 | 47,225 | 2.9% | +0.2030 | +0.2094 | +0.2451 | -0.0141 | -0.0901 |
| NHL | points | F2 | 47,231 | 3.0% | +0.2038 | +0.2109 | +0.2439 | -0.0159 | -0.0859 |
| NHL | sog | F1 | 94,450 | 1.3% | +0.1821 | +0.1844 | +0.2471 | -0.0053 | -0.1457 |
| NHL | sog | F2 | 94,462 | 1.4% | +0.1795 | +0.1818 | +0.2439 | -0.0056 | -0.1457 |
- Historical real-vig market_close q<=0.05 improvement hits=0; vs Gaussian q<=0.05 hits=32 (full grid BH).

## F3 Calibration (CMP_GLM vs continuous Gaussian / real Kalshi mid)
| Sport | Stat | n | Dates | Brier CMP_GLM | Brier Gauss_GLM | Brier Mid | hit | mean pmf CMP |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | tpm | 1,995 | 16 | +0.1526 | +0.1539 | +0.1489 | +0.5278 | +0.1990 |
| NBA | ast | 1,435 | 16 | +0.1333 | +0.1345 | +0.1294 | +0.5624 | +0.1350 |
| NHL | points | 319 | 14 | +0.2201 | +0.2233 | +0.2092 | +0.3950 | +0.2590 |

## Band EV Decomposition (F3 real asks, exact ceil fee, all sides & qualifying subsets)
| Universe | Band | n | days | mean ask | mean fee c | fee % ask | hit | breakeven | excess hit-be | ROI | CI date | 1c/2c rows |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| all_sides | <0.70 | 4,217 | 17 | +0.2617 | 1.7 | 7.9% | +0.2416 | +0.2783 | -0.0366 | -13.16% | [-16.23%, -9.93%] | 1465/2752 |
| all_sides | 0.70-0.82 | 1,448 | 17 | +0.7535 | 2.0 | 2.7% | +0.7645 | +0.7735 | -0.0090 | -1.17% | [-3.93%, +1.28%] | 0/1448 |
| all_sides | 0.82-0.90 | 1,162 | 16 | +0.8616 | 1.1 | 1.3% | +0.8623 | +0.8726 | -0.0103 | -1.18% | [-3.31%, +0.85%] | 1049/113 |
| all_sides | >0.90 | 800 | 16 | +0.9321 | 1.0 | 1.1% | +0.9163 | +0.9421 | -0.0259 | -2.75% | [-4.50%, -0.80%] | 800/0 |
| all_sides | exact_83_90_1c | 1,049 | 16 | +0.8661 | 1.0 | 1.2% | +0.8780 | +0.8761 | +0.0018 | +0.21% | [-1.70%, +2.17%] | 1049/0 |
| all_sides | exact_80_82_2c | 340 | 16 | +0.8098 | 2.0 | 2.5% | +0.7500 | +0.8298 | -0.0798 | -9.62% | [-16.77%, -4.09%] | 0/340 |
| yes_sides | <0.70 | 1,964 | 17 | +0.2579 | 1.7 | 7.8% | +0.2475 | +0.2747 | -0.0272 | -9.91% | [-15.03%, -4.37%] | 632/1332 |
| yes_sides | 0.70-0.82 | 751 | 17 | +0.7565 | 2.0 | 2.6% | +0.7723 | +0.7765 | -0.0042 | -0.54% | [-3.82%, +2.32%] | 0/751 |
| yes_sides | 0.82-0.90 | 659 | 16 | +0.8631 | 1.1 | 1.3% | +0.8741 | +0.8741 | +0.0000 | +0.00% | [-2.85%, +3.14%] | 599/60 |
| yes_sides | >0.90 | 460 | 16 | +0.9293 | 1.0 | 1.1% | +0.9130 | +0.9393 | -0.0262 | -2.79% | [-5.35%, +0.23%] | 460/0 |
| yes_sides | exact_83_90_1c | 599 | 16 | +0.8675 | 1.0 | 1.2% | +0.8932 | +0.8775 | +0.0157 | +1.79% | [-0.64%, +4.72%] | 599/0 |
| yes_sides | exact_80_82_2c | 188 | 16 | +0.8097 | 2.0 | 2.5% | +0.7447 | +0.8297 | -0.0851 | -10.25% | [-17.07%, -4.88%] | 0/188 |
| cmp_highpm15 | <0.70 | 2,603 | 17 | +0.3129 | 1.8 | 6.8% | +0.2885 | +0.3310 | -0.0425 | -12.83% | [-16.43%, -8.91%] | 491/2112 |
| cmp_highpm15 | 0.70-0.82 | 1,098 | 17 | +0.7488 | 2.0 | 2.7% | +0.7678 | +0.7688 | -0.0010 | -0.13% | [-3.03%, +2.47%] | 0/1098 |
| cmp_highpm15 | 0.82-0.90 | 545 | 16 | +0.8588 | 1.1 | 1.3% | +0.8679 | +0.8699 | -0.0020 | -0.23% | [-3.23%, +2.92%] | 483/62 |
| cmp_highpm15 | >0.90 | 205 | 16 | +0.9160 | 1.0 | 1.1% | +0.8976 | +0.9260 | -0.0284 | -3.07% | [-8.03%, +1.96%] | 205/0 |
| cmp_highpm15 | exact_83_90_1c | 483 | 16 | +0.8637 | 1.0 | 1.2% | +0.8820 | +0.8737 | +0.0083 | +0.95% | [-1.62%, +4.35%] | 483/0 |
| cmp_highpm15 | exact_80_82_2c | 197 | 16 | +0.8096 | 2.0 | 2.5% | +0.7716 | +0.8296 | -0.0580 | -6.99% | [-11.76%, -3.25%] | 0/197 |
| cmp_primary | <0.70 | 672 | 17 | +0.5451 | 2.0 | 3.9% | +0.5372 | +0.5651 | -0.0279 | -4.94% | [-7.68%, -1.79%] | 0/672 |
| cmp_primary | 0.70-0.82 | 1,098 | 17 | +0.7488 | 2.0 | 2.7% | +0.7678 | +0.7688 | -0.0010 | -0.13% | [-3.09%, +2.51%] | 0/1098 |
| cmp_primary | 0.82-0.90 | 545 | 16 | +0.8588 | 1.1 | 1.3% | +0.8679 | +0.8699 | -0.0020 | -0.23% | [-3.10%, +2.96%] | 483/62 |
| cmp_primary | >0.90 | 59 | 12 | +0.9000 | 1.0 | 1.1% | +0.9322 | +0.9100 | +0.0222 | +2.44% | [-5.59%, +9.89%] | 59/0 |
| cmp_primary | exact_83_90_1c | 483 | 16 | +0.8637 | 1.0 | 1.2% | +0.8820 | +0.8737 | +0.0083 | +0.95% | [-1.86%, +4.36%] | 483/0 |
| cmp_primary | exact_80_82_2c | 197 | 16 | +0.8096 | 2.0 | 2.5% | +0.7716 | +0.8296 | -0.0580 | -6.99% | [-11.61%, -3.38%] | 0/197 |

### Cliff contrast (0.82-0.90 vs 0.70-0.82, same-date bootstrap)
- F3_CLIFF_CONTRAST|all_sides|0.82_0.90_vs_0.70_0.82|date: diff ROI=-0.01%, CI=[-3.58%, +3.79%], p=+0.9905, q_BH=+1.0000, delta_ctrl=+2.53%, XRES033=False
- F3_CLIFF_CONTRAST|yes_sides|0.82_0.90_vs_0.70_0.82|date: diff ROI=+0.54%, CI=[-3.45%, +4.62%], p=+0.7976, q_BH=+1.0000, delta_ctrl=+3.03%, XRES033=False
- F3_CLIFF_CONTRAST|cmp_highpm15|0.82_0.90_vs_0.70_0.82|date: diff ROI=-0.10%, CI=[-4.01%, +4.30%], p=+0.9945, q_BH=+1.0000, delta_ctrl=+2.69%, XRES033=False
- F3_CLIFF_CONTRAST|cmp_primary|0.82_0.90_vs_0.70_0.82|date: diff ROI=-0.10%, CI=[-3.89%, +4.67%], p=+0.9585, q_BH=+1.0000, delta_ctrl=+2.94%, XRES033=False

## Rung Selection Policies (pmf_CMP_GLM>=0.15, ask 0.35-0.90; per player-game-stat)
| Policy | n | days | games | mean ask | fee % ask | hit | ROI | CI date | p_pos date | q_BH (date) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| HIGH_EDGE | 1,792 | 17 | 193 | +0.7513 | 2.5% | +0.7600 | -1.16% | [-3.64%, +0.68%] | +0.8726 | +1.0000 |
| HIGH_EDGE_POS | 544 | 17 | 176 | +0.6923 | 2.8% | +0.6912 | -2.81% | [-11.04%, +3.12%] | +0.7991 | +1.0000 |
| HIGH_EDGE_QUAL | 440 | 17 | 171 | +0.6785 | 2.9% | +0.6773 | -2.95% | [-12.16%, +4.33%] | +0.7731 | +1.0000 |
| LOW_FEE_DRAG | 544 | 17 | 176 | +0.6972 | 2.8% | +0.6930 | -3.20% | [-10.68%, +2.65%] | +0.8416 | +1.0000 |
| LOW_FEE_DRAG_ANY | 1,792 | 17 | 193 | +0.7682 | 2.3% | +0.7840 | -0.19% | [-2.89%, +2.05%] | +0.5582 | +0.9321 |
| GAUSS_HIGH_EDGE | 1,792 | 17 | 193 | +0.7416 | 2.5% | +0.7573 | -0.28% | [-2.00%, +0.99%] | +0.6457 | +0.9662 |
| GAUSS_HIGH_EDGE_ALL | 2,311 | 17 | 194 | +0.7671 | 2.3% | +0.7780 | -0.70% | [-2.43%, +0.93%] | +0.8166 | +1.0000 |
| FLAT_ALL | 2,315 | 17 | 193 | +0.7155 | 2.7% | +0.7244 | -1.23% | [-2.93%, -0.02%] | +0.9770 | +1.0000 |
| FLAT_ALL_YES | 1,538 | 17 | 172 | +0.7390 | 2.5% | +0.7523 | -0.50% | [-3.38%, +2.39%] | +0.6172 | +0.9606 |

### Rung policy paired same-date-bootstrap diffs (primary control GAUSS_HIGH_EDGE)
- HIGH_EDGE_vs_GAUSS_HIGH_EDGE: diff ROI=-0.88%, CI=[-2.62%, +0.61%], p=+0.2699, delta_ctrl=+1.50%, XRES033=False
- HIGH_EDGE_vs_FLAT_ALL: diff ROI=+0.08%, CI=[-1.42%, +1.55%], p=+0.8896, delta_ctrl=+1.46%, XRES033=False
- HIGH_EDGE_POS_vs_GAUSS_HIGH_EDGE: diff ROI=-2.53%, CI=[-10.20%, +3.33%], p=+0.4608, delta_ctrl=+1.50%, XRES033=False
- HIGH_EDGE_POS_vs_FLAT_ALL: diff ROI=-1.58%, CI=[-8.90%, +4.79%], p=+0.6527, delta_ctrl=+1.46%, XRES033=False
- HIGH_EDGE_QUAL_vs_GAUSS_HIGH_EDGE: diff ROI=-2.67%, CI=[-10.88%, +3.80%], p=+0.4768, delta_ctrl=+1.50%, XRES033=False
- HIGH_EDGE_QUAL_vs_FLAT_ALL: diff ROI=-1.72%, CI=[-10.88%, +5.45%], p=+0.7326, delta_ctrl=+1.46%, XRES033=False
- LOW_FEE_DRAG_vs_GAUSS_HIGH_EDGE: diff ROI=-2.92%, CI=[-10.27%, +3.02%], p=+0.3658, delta_ctrl=+1.50%, XRES033=False
- LOW_FEE_DRAG_vs_FLAT_ALL: diff ROI=-1.97%, CI=[-9.98%, +3.97%], p=+0.5807, delta_ctrl=+1.46%, XRES033=False
- FLAT_ALL_vs_GAUSS_HIGH_EDGE: diff ROI=-0.96%, CI=[-2.10%, +0.20%], p=+0.0860, delta_ctrl=+1.50%, XRES033=False

## Ticket Architectures
### T0 singles and T1/T2 ticket ROI (fixed $10 all-in ticket, exact fees, discrete $1 contracts)
- T0 rows below show cost-basis ROI (per-unit ask+fee) with date/gid CIs and $10-ticket ROI in JSON; T1/T2 rows use fixed $10 all-in ticket profit/ticket stake (floor $1 contracts, unspent returned).
| Arch | Scenario | n | days | games | win rate | mean price | mean fee | ROI | CI date | q_BH | too-short |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| T0_SINGLES_ALL | cost_basis | 440 | 17 | 171 | +0.6773 | +0.6785 | +0.0193 | -2.95% | [-12.39%, +4.36%] | +1.0000 | False |
| T0_SINGLES_TOP1 | cost_basis | 17 | 17 | 17 | +0.7059 | +0.6106 | +0.0200 | +11.94% | [-25.58%, +46.66%] | +0.5512 | False |
| T1_COMBO_K2 | median_sub25 | 2,000 | 16 | 172 | +0.4685 | +0.5112 | +0.0200 | -13.15% | [-32.74%, +5.64%] | +1.0000 | False |
| T1_COMBO_K2 | p25_sub25 | 2,000 | 16 | 172 | +0.4685 | +0.4565 | +0.0200 | -3.47% | [-23.97%, +19.45%] | +0.9606 | False |
| T1_COMBO_K2 | p75_sub25 | 2,000 | 16 | 172 | +0.4685 | +0.5909 | +0.0197 | -24.11% | [-40.83%, -7.13%] | +1.0000 | False |
| T1_COMBO_K2 | median_all | 1,926 | 16 | 171 | +0.4579 | +0.7269 | +0.0177 | -38.12% | [-51.78%, -23.59%] | +1.0000 | False |
| T1_COMBO_K2 | h29_prior | 2,000 | 16 | 172 | +0.4685 | +0.5015 | +0.0200 | -11.65% | [-30.88%, +9.09%] | +1.0000 | False |
| T1_COMBO_K3 | median_sub25 | 2,000 | 16 | 172 | +0.3135 | +0.3472 | +0.0197 | -16.01% | [-44.53%, +16.42%] | +1.0000 | False |
| T1_COMBO_K3 | p25_sub25 | 2,000 | 16 | 172 | +0.3135 | +0.3101 | +0.0194 | -6.73% | [-38.71%, +28.87%] | +0.9662 | False |
| T1_COMBO_K3 | p75_sub25 | 2,000 | 16 | 172 | +0.3135 | +0.4014 | +0.0199 | -26.56% | [-50.34%, +2.22%] | +1.0000 | False |
| T1_COMBO_K3 | median_all | 2,000 | 16 | 172 | +0.3135 | +0.5023 | +0.0199 | -40.13% | [-58.88%, -17.19%] | +1.0000 | False |
| T1_COMBO_K3 | h29_prior | 2,000 | 16 | 172 | +0.3135 | +0.3407 | +0.0196 | -14.55% | [-43.73%, +21.50%] | +1.0000 | False |
| T1_COMBO_K4 | median_sub25 | 2,000 | 15 | 169 | +0.2600 | +0.2356 | +0.0183 | +1.60% | [-38.51%, +48.87%] | +0.9321 | False |
| T1_COMBO_K4 | p25_sub25 | 2,000 | 15 | 169 | +0.2600 | +0.2104 | +0.0176 | +13.41% | [-30.05%, +64.91%] | +0.6986 | False |
| T1_COMBO_K4 | p75_sub25 | 2,000 | 15 | 169 | +0.2600 | +0.2723 | +0.0188 | -11.18% | [-47.29%, +32.73%] | +1.0000 | False |
| T1_COMBO_K4 | median_all | 2,000 | 15 | 169 | +0.2600 | +0.3407 | +0.0196 | -27.73% | [-56.76%, +6.41%] | +1.0000 | False |
| T1_COMBO_K4 | h29_prior | 2,000 | 15 | 169 | +0.2600 | +0.2311 | +0.0182 | +3.65% | [-36.55%, +54.79%] | +0.9167 | False |
| T2_ROLLOVER_K2 | median_sub25 | 1,500 | 16 | 173 | +0.4507 | - | +0.0388 | -7.87% | [-28.05%, +14.43%] | +1.0000 | False |
| T2_ROLLOVER_K3 | median_sub25 | 1,500 | 15 | 172 | +0.3200 | - | +0.0580 | -6.07% | [-31.73%, +22.06%] | +0.9662 | False |

### Ticket paired same-date-bootstrap diffs + XRES-033
- T1_COMBO_K2_median_vs_T0_SINGLES_ALL: diff ROI=-9.94%, CI=[-22.71%, +5.85%], p=+0.2189, delta_ctrl=+8.82%, XRES033=False
- T1_COMBO_K3_median_vs_T0_SINGLES_ALL: diff ROI=-12.81%, CI=[-34.53%, +14.27%], p=+0.3258, delta_ctrl=+8.69%, XRES033=False
- T1_COMBO_K4_median_vs_T0_SINGLES_ALL: diff ROI=+4.81%, CI=[-28.19%, +50.70%], p=+0.9205, delta_ctrl=+8.66%, XRES033=False
- T2_ROLLOVER_K2_vs_T0_SINGLES_ALL: diff ROI=-4.67%, CI=[-21.75%, +12.19%], p=+0.6247, delta_ctrl=+8.59%, XRES033=False
- T2_ROLLOVER_K2_vs_T1_COMBO_K2_median: diff ROI=+5.28%, CI=[-12.54%, +24.64%], p=+0.5607, delta_ctrl=+19.38%, XRES033=False
- T2_ROLLOVER_K3_vs_T0_SINGLES_ALL: diff ROI=-2.87%, CI=[-24.33%, +23.36%], p=+0.8016, delta_ctrl=+9.04%, XRES033=False
- T2_ROLLOVER_K3_vs_T1_COMBO_K3_median: diff ROI=+9.94%, CI=[-24.85%, +44.23%], p=+0.5737, delta_ctrl=+30.08%, XRES033=False

## Discrete $1 Bankroll Compounding (10% wealth/start date, zero-overlap rollover, 5-day circular block bootstrap B=2000)
| Arch | Dates present | B0 | median multiple | CI multiple | mean log growth | P(ruin ever) | P(final<1) | P(final>=2x) |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| T0_SINGLES_TOP1 | 17 | 10 | 1.179 | [0.828, 1.501] | +0.1499 | 0.000 | 0.000 | 0.000 |
| T0_SINGLES_TOP1 | 17 | 50 | 1.171 | [0.747, 1.870] | +0.1618 | 0.000 | 0.000 | 0.010 |
| T0_SINGLES_TOP1 | 17 | 250 | 1.184 | [0.719, 1.948] | +0.1692 | 0.000 | 0.000 | 0.022 |
| T0_SINGLES_ALL_first | 17 | 10 | 1.036 | [0.443, 1.624] | -0.0169 | 0.000 | 0.000 | 0.000 |
| T0_SINGLES_ALL_first | 17 | 50 | 1.029 | [0.542, 2.048] | +0.0349 | 0.000 | 0.000 | 0.028 |
| T0_SINGLES_ALL_first | 17 | 250 | 1.045 | [0.477, 2.207] | +0.0420 | 0.000 | 0.000 | 0.043 |
| T1_COMBO_K2 | 16 | 10 | 1.085 | [0.233, 1.850] | -0.0433 | 0.017 | 0.017 | 0.009 |
| T1_COMBO_K2 | 16 | 50 | 1.022 | [0.464, 2.550] | +0.0414 | 0.000 | 0.000 | 0.077 |
| T1_COMBO_K2 | 16 | 250 | 1.032 | [0.390, 2.734] | +0.0337 | 0.000 | 0.000 | 0.098 |
| T1_COMBO_K3 | 16 | 10 | 0.907 | [0.229, 1.582] | -0.2083 | 0.010 | 0.010 | 0.001 |
| T1_COMBO_K3 | 16 | 50 | 0.789 | [0.438, 1.556] | -0.2230 | 0.000 | 0.000 | 0.002 |
| T1_COMBO_K3 | 16 | 250 | 0.757 | [0.362, 1.592] | -0.2764 | 0.000 | 0.000 | 0.003 |
| T1_COMBO_K4 | 15 | 10 | 1.166 | [0.073, 2.267] | -0.1278 | 0.082 | 0.082 | 0.059 |
| T1_COMBO_K4 | 15 | 50 | 0.920 | [0.369, 2.490] | -0.0609 | 0.000 | 0.000 | 0.061 |
| T1_COMBO_K4 | 15 | 250 | 0.894 | [0.300, 2.580] | -0.1067 | 0.000 | 0.000 | 0.070 |
| T2_ROLLOVER_K2 | 16 | 10 | 0.849 | [0.609, 1.064] | -0.1756 | 0.000 | 0.000 | 0.000 |
| T2_ROLLOVER_K2 | 16 | 50 | 0.808 | [0.618, 1.034] | -0.2135 | 0.000 | 0.000 | 0.000 |
| T2_ROLLOVER_K2 | 16 | 250 | 0.772 | [0.567, 1.055] | -0.2584 | 0.000 | 0.000 | 0.000 |
| T2_ROLLOVER_K3 | 15 | 10 | 0.928 | [0.669, 1.228] | -0.0808 | 0.000 | 0.000 | 0.000 |
| T2_ROLLOVER_K3 | 15 | 50 | 0.859 | [0.617, 1.411] | -0.1245 | 0.000 | 0.000 | 0.000 |
| T2_ROLLOVER_K3 | 15 | 250 | 0.836 | [0.549, 1.460] | -0.1496 | 0.000 | 0.000 | 0.000 |

### Compounding XRES-033 vs T0_SINGLES_TOP1 (mean log growth, floor 1c)
- T0_SINGLES_ALL_first_vs_T0_SINGLES_TOP1_B0_10: diff=-0.1668, delta_ctrl=+0.2974, XRES033=False
- T1_COMBO_K2_vs_T0_SINGLES_TOP1_B0_10: diff=-0.1931, delta_ctrl=+0.2974, XRES033=False
- T1_COMBO_K3_vs_T0_SINGLES_TOP1_B0_10: diff=-0.3582, delta_ctrl=+0.2974, XRES033=False
- T1_COMBO_K4_vs_T0_SINGLES_TOP1_B0_10: diff=-0.2777, delta_ctrl=+0.2974, XRES033=False
- T2_ROLLOVER_K2_vs_T0_SINGLES_TOP1_B0_10: diff=-0.3254, delta_ctrl=+0.2974, XRES033=False
- T2_ROLLOVER_K3_vs_T0_SINGLES_TOP1_B0_10: diff=-0.2307, delta_ctrl=+0.2974, XRES033=False
- T0_SINGLES_ALL_first_vs_T0_SINGLES_TOP1_B0_50: diff=-0.1269, delta_ctrl=+0.4590, XRES033=False
- T1_COMBO_K2_vs_T0_SINGLES_TOP1_B0_50: diff=-0.1204, delta_ctrl=+0.4590, XRES033=False
- T1_COMBO_K3_vs_T0_SINGLES_TOP1_B0_50: diff=-0.3847, delta_ctrl=+0.4590, XRES033=False
- T1_COMBO_K4_vs_T0_SINGLES_TOP1_B0_50: diff=-0.2227, delta_ctrl=+0.4590, XRES033=False
- T2_ROLLOVER_K2_vs_T0_SINGLES_TOP1_B0_50: diff=-0.3753, delta_ctrl=+0.4590, XRES033=False
- T2_ROLLOVER_K3_vs_T0_SINGLES_TOP1_B0_50: diff=-0.2863, delta_ctrl=+0.4590, XRES033=False
- T0_SINGLES_ALL_first_vs_T0_SINGLES_TOP1_B0_250: diff=-0.1272, delta_ctrl=+0.4986, XRES033=False
- T1_COMBO_K2_vs_T0_SINGLES_TOP1_B0_250: diff=-0.1356, delta_ctrl=+0.4986, XRES033=False
- T1_COMBO_K3_vs_T0_SINGLES_TOP1_B0_250: diff=-0.4456, delta_ctrl=+0.4986, XRES033=False
- T1_COMBO_K4_vs_T0_SINGLES_TOP1_B0_250: diff=-0.2760, delta_ctrl=+0.4986, XRES033=False
- T2_ROLLOVER_K2_vs_T0_SINGLES_TOP1_B0_250: diff=-0.4277, delta_ctrl=+0.4986, XRES033=False
- T2_ROLLOVER_K3_vs_T0_SINGLES_TOP1_B0_250: diff=-0.3188, delta_ctrl=+0.4986, XRES033=False

## Maker Adverse-Selection Diagnostic (shadow_sim.parquet, 10 ET dates; diagnostic only)
- raw shadow rows=9,989; target low-count rows=1,893, ET dates=10, too_short(<15 dates)=True; Nov28-29 rows excluded=0.
| Band | Policy | n | fills | days | fill rate | y_all | y_fill | AS pp | ROI fill | CI date |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| <0.70 | bid | 1,087 | 113 | 10 | +0.1040 | +0.2475 | +0.2478 | +0.0003 | -28.15% | [-53.66%, -13.33%] |
| <0.70 | bid1c | 1,087 | 294 | 10 | +0.2705 | +0.2475 | +0.2415 | -0.0060 | -15.94% | [-31.40%, -6.23%] |
| 0.70-0.82 | bid | 341 | 48 | 10 | +0.1408 | +0.7859 | +0.7500 | -0.0359 | -0.47% | [-21.67%, +14.40%] |
| 0.70-0.82 | bid1c | 341 | 96 | 10 | +0.2815 | +0.7859 | +0.7708 | -0.0151 | +2.13% | [-5.35%, +9.54%] |
| 0.82-0.90 | bid | 308 | 31 | 9 | +0.1006 | +0.8571 | +0.8387 | -0.0184 | -2.69% | [-27.27%, +10.20%] |
| 0.82-0.90 | bid1c | 308 | 76 | 9 | +0.2468 | +0.8571 | +0.8553 | -0.0019 | -0.70% | [-13.32%, +5.74%] |
| >0.90 | bid | 196 | 14 | 9 | +0.0714 | +0.9184 | +0.9286 | +0.0102 | +1.80% | [-17.70%, +9.97%] |
| >0.90 | bid1c | 196 | 32 | 9 | +0.1633 | +0.9184 | +0.9062 | -0.0121 | -1.59% | [-18.61%, +8.44%] |
| exact_83_90 | bid | 278 | 29 | 9 | +0.1043 | +0.8741 | +0.8621 | -0.0120 | -0.40% | [-26.87%, +10.72%] |
| exact_83_90 | bid1c | 278 | 71 | 9 | +0.2554 | +0.8741 | +0.8732 | -0.0009 | +1.03% | [-8.42%, +6.00%] |

## Multiplicity & Verdict
- Full grid m=191 tests; BH<=0.05: 50; Holm<=0.05: 0; families={'hist_score_gauss': 32, 'hist_score_market': 32, 'f3_score_gauss': 12, 'f3_score_mid': 12, 'f3_band': 32, 'f3_cliff_contrast': 4, 'f3_rung_policy': 18, 'f3_rung_pair': 9, 'f3_ticket_singles': 6, 'f3_ticket_combos': 15, 'f3_ticket_rollovers': 2, 'f3_ticket_pair': 7, 'maker_diag': 10}.
- Nominal ROI hits (q_BH<=0.05, CI date lo>0, n_days>=14) = 0; edge hits after XRES-033/pair gates = 0.
- Calibration fix hits (F3 CMP_GLM beats Gaussian Brier/logloss, q_BH<=0.05) = 1.
- **Final verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True). EDGE=False: nominal significant ROI hits=0 after BH; edge hits after XRES-033/14-date gates=0. DEPLOYABLE_FIX=True because F3 CMP_GLM beats continuous-Gaussian B1_cont_GLM on calibration with q<=0.05 = 1 (model is deployable as a point-mass calibration fix, not as a proven post-fee monetization edge). Multiplicity: 191 tests, BH<=0.05=50, Holm<=0.05=0.
- **Next hypothesis:** If pursuing monetization: pre-register a forward shadow-fill maker test on the 1c-fee cliff/high-point-mass cells over >=20 ET dates with live quote+cache, and test cross-day rollovers only after settlement timing/availability is logged live; do not deploy taker combo/rollover tickets from this evidence.

## Limitations
- F3 is real Kalshi asks only (spread<=0.05, ask_valid, pregame, exact ceil 0.07 taker fee, DNP excluded); Nov 28-29 excluded; all dates America/New_York from game_start_utc; no translated_main_fair or synthetic fair==ask prices used.
- KXNHLSOG has no settled Dec-2026 F3 quote rows (f3_series_coverage settled_rows=0), so 2+/3+ SOG F3 ROI/ticket tests are not estimable; SOG is tested only on F1/F2 real-vig consensus_main.
- Requested fee-cliff band is 0.82-0.90, but exact ceil(0.07*p*(1-p)*100)/100 gives 2c at p=0.82 and first 1c at p=0.83; both requested bands and exact cliff bands (0.80-0.82 2c vs 0.83-0.90 1c) are reported.
- H29 RFQ combos use empirical cuts recomputed from real_kalshi_combos.jsonl (pregame, Nov excluded); sub-25x primary n is small (see rfq_cuts) and all-combo median is inflated by 30+ leg lottery tickets, so p25/p75/all/H29 prior sensitivities are reported.
- Rung selection and ticket sets are different leg samples; pairwise tests use the same cluster-bootstrap date indices (and 5-day block bootstrap for compounding) but are not matched-trade pairs. Discrete $1 contract rounding is applied; ticket ROI uses fixed $10 all-in tickets; compounding allocates 10% of current wealth per start date and enforces zero overlap for multi-day rollover chains (occupies span until final stage date).
- Maker diagnostic uses fbq404_work/shadow_sim.parquet (10 ET dates, <15 gate) and maker_fill_simulator.py; it is diagnostic only, not an EDGE/ROI claim.
- All tests are registered in one grid and BH/Holm corrected; nominal hits without q<=0.05 or XRES-033 / 14-date gates are not EDGE hits.
- Historical real-vig market consensus comes from odds_hist.db with sparse prop coverage; matched tests are on matched subsets and may have low power. F3 has no Dec-2026 odds_hist real-vig consensus and uses real Kalshi mid as quote baseline.

Artifacts: `slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers.json`, `slq061_fbq462_discrete_point_mass_rung_selection_1c_fee_cliff_combos_rollovers.md`, this script; runtime=148.7s. No SQLite writes; read-only inputs; no live/API/bets/git commit.
