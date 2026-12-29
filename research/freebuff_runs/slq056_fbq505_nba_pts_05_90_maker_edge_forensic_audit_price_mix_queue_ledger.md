# SLQ-056 — Forensic Audit: FBQ-505 NBA_PTS 05_90 Maker EDGE

Generated: 2026-12-25T08:35:30Z | seed=56056 B=2000

## Strongest counterargument tested first

**Counterargument (primary):** The +10.06% (bid) / +6.69% (bid1c) maker ROI is a wide-band price-mix / queue-survivorship mirage, not a deployable EB_FULL execution edge. FBQ-505 pooled 05-90c into one bucket; high-probability 70-90c favorites can fill more often and win more often, making `y_fill-y_all` positive even with zero model skill. EB_FULL has worse F3 Brier than market mid in every domain, so a blind passive resting bid on the same NBA_PTS alt universe should match or beat it. With only 69/111 fills over 15/16 dates and 30-min snapshot cadence, a handful of trade-through/touch outcomes or queue losses can erase the edge.

## Verdict

**Recommendation: REJECT (confidence: low)**

- no narrow price band has date/gid CI>0 with >=10 fills (wide-band mix)
- XRES-033 noise floor fails for bid
- FBQ-505 F3 Brier worse than market mid in all domains (no model lift)
- shadow_sim diagnostic only (10 dates) insufficient for promotion

## Reproduction (must match FBQ-505 within 0.05pp)

| Policy | n_entries | n_fills | fill_dates | ROI | y_fill | y_all | AS(y_fill-y_all) |
|---|---:|---:|---:|---:|---:|---:|---:|
| bid | 1053 | 69 | 15 | +10.06% | 0.8261 | 0.6116 | +21.4501% |
| bid1c | 1053 | 111 | 16 | +6.69% | 0.7568 | 0.6116 | +14.5171% |

FBQ-505 reference: bid ROI +10.06%, 69 fills, 15 fill dates, AS +21.45pp; bid1c ROI +6.69%, 111 fills, 16 fill dates, AS +14.52pp. Repro match=True.

## Coverage / gates

- ET slate dates only (game_start_utc -> America/New_York). Nov 28-29 excluded: True
- Maker frontier: 4095 alt rows, 16 ET dates (2026-12-03..2026-12-23), horizon=60min (T-45..T-75 nearest snapshot per FBQ-505).
- F3 T30 alt rows: 4263 over 16 dates.
- Historical model: train seasons ['2023-24', '2024-25', '2025-26'] (all-history fit for F3 model), real-vig only; translated_main_fair used = 0.
- Shadow sim: 9 dates (TOO SHORT <15) — diagnostic only, not an EDGE gate.

## 1) Fill-level forensic ledger

### bid
- fills=69 traded_through=13 (+18.84%) touched_only=56
- mean spread=0.0113 mean entry mtt=51.8m mean gap-to-fill=31.5m median gap=31.9m mean fill mtt=20.4m
- unique games=49 unique dates=15

| date | fills | games | ROI | profit | capital |
|---|---:|---:|---:|---:|---:|
| 2026-12-03 | 3 | 2 | +24.48% | 0.590 | 2.410 |
| 2026-12-04 | 1 | 1 | +28.21% | 0.220 | 0.780 |
| 2026-12-06 | 4 | 4 | -25.65% | -0.690 | 2.690 |
| 2026-12-07 | 8 | 3 | -34.32% | -2.090 | 6.090 |
| 2026-12-08 | 2 | 1 | +20.48% | 0.340 | 1.660 |
| 2026-12-10 | 8 | 6 | +27.04% | 1.490 | 5.510 |
| 2026-12-11 | 2 | 1 | +16.96% | 0.290 | 1.710 |
| 2026-12-12 | 6 | 4 | +19.33% | 0.810 | 4.190 |
| 2026-12-13 | 7 | 5 | +1.83% | 0.090 | 4.910 |
| 2026-12-16 | 4 | 4 | +11.52% | 0.310 | 2.690 |
| 2026-12-17 | 4 | 3 | +13.21% | 0.350 | 2.650 |
| 2026-12-18 | 6 | 5 | +18.11% | 0.920 | 5.080 |
| 2026-12-21 | 3 | 3 | +25.00% | 0.600 | 2.400 |
| 2026-12-22 | 1 | 1 | +33.33% | 0.250 | 0.750 |
| 2026-12-23 | 10 | 6 | +20.92% | 1.730 | 8.270 |

### bid1c
- fills=111 traded_through=17 (+15.32%) touched_only=94
- mean spread=0.0148 mean entry mtt=52.0m mean gap-to-fill=30.5m median gap=31.0m mean fill mtt=21.4m
- unique games=72 unique dates=16

| date | fills | games | ROI | profit | capital |
|---|---:|---:|---:|---:|---:|
| 2026-12-03 | 8 | 3 | +7.30% | 0.340 | 4.660 |
| 2026-12-04 | 2 | 1 | +21.95% | 0.360 | 1.640 |
| 2026-12-05 | 2 | 1 | +6.38% | 0.060 | 0.940 |
| 2026-12-06 | 5 | 4 | -13.29% | -0.460 | 3.460 |
| 2026-12-07 | 9 | 3 | -41.86% | -2.880 | 6.880 |
| 2026-12-08 | 4 | 2 | -10.45% | -0.350 | 3.350 |
| 2026-12-10 | 13 | 8 | +22.32% | 2.190 | 9.810 |
| 2026-12-11 | 2 | 1 | +16.28% | 0.280 | 1.720 |
| 2026-12-12 | 9 | 6 | +14.07% | 0.740 | 5.260 |
| 2026-12-13 | 7 | 5 | +1.83% | 0.090 | 4.910 |
| 2026-12-16 | 13 | 10 | +13.64% | 1.200 | 8.800 |
| 2026-12-17 | 4 | 3 | +12.78% | 0.340 | 2.660 |
| 2026-12-18 | 11 | 8 | +13.92% | 1.100 | 7.900 |
| 2026-12-21 | 4 | 4 | +27.80% | 0.870 | 3.130 |
| 2026-12-22 | 2 | 2 | +11.11% | 0.100 | 0.900 |
| 2026-12-23 | 16 | 11 | +10.15% | 1.290 | 12.710 |

## 2) CA1 — Price-band / YES-NO / line-distance decomposition

EB_FULL-selected entries only. Ask-band strata are the decision-relevant view (what price the bot would post/rest near).

### bid
| stratum | n_entries | n_fills | fill_dates | y_all | y_fill | AS | ROI_fill | ROI CI gid | ROI CI date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| bid|askband|05_35 | 302 | 7 | 7 | 0.1159 | 0.2857 | +16.9820% | +108.33% | [-35.59%, +216.56%] | [-37.90%, +219.02%] |
| bid|askband|35_70 | 9 | 2 | 2 | 0.7778 | 1.0000 | +22.2222% | +51.52% | [+51.52%, +51.52%] | [+51.52%, +51.52%] |
| bid|askband|70_90 | 742 | 60 | 15 | 0.8113 | 0.8833 | +7.2013% | +7.05% | [+0.51%, +14.40%] | [-2.44%, +15.88%] |
| bid|side|yes | 574 | 41 | 14 | 0.5314 | 0.8049 | +27.3519% | +11.30% | [+5.50%, +17.36%] | [+2.69%, +19.15%] |
| bid|side|no | 479 | 28 | 11 | 0.7077 | 0.8571 | +14.9418% | +8.40% | [-1.35%, +19.91%] | [-2.13%, +17.74%] |
| bid|yes|05_35 | 234 | 6 | 6 | 0.1197 | 0.1667 | +4.7009% | +23.46% | [-92.12%, +107.12%] | [-100.00%, +109.91%] |
| bid|yes|35_70 | 3 | 0 | 0 | 1.0000 | NA | NA | NA | NA | NA |
| bid|yes|70_90 | 337 | 35 | 14 | 0.8131 | 0.9143 | +10.1229% | +10.96% | [+3.25%, +19.26%] | [-1.37%, +21.52%] |
| bid|no|05_35 | 68 | 1 | 1 | 0.1029 | 1.0000 | +89.7059% | +566.67% | [+566.67%, +566.67%] | [+566.67%, +566.67%] |
| bid|no|35_70 | 6 | 2 | 2 | 0.6667 | 1.0000 | +33.3333% | +51.52% | [+51.52%, +51.52%] | [+51.52%, +51.52%] |
| bid|no|70_90 | 405 | 25 | 10 | 0.8099 | 0.8400 | +3.0123% | +1.60% | [-8.70%, +11.92%] | [-11.81%, +12.40%] |

### bid1c
| stratum | n_entries | n_fills | fill_dates | y_all | y_fill | AS | ROI_fill | ROI CI gid | ROI CI date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| bid1c|askband|05_35 | 302 | 19 | 12 | 0.1159 | 0.1053 | -1.0631% | -17.36% | [-78.31%, +40.24%] | [-83.79%, +50.88%] |
| bid1c|askband|35_70 | 9 | 2 | 2 | 0.7778 | 1.0000 | +22.2222% | +51.52% | [+51.52%, +51.52%] | [+51.52%, +51.52%] |
| bid1c|askband|70_90 | 742 | 90 | 16 | 0.8113 | 0.8889 | +7.7568% | +6.68% | [+1.40%, +11.84%] | [-1.31%, +13.45%] |
| bid1c|side|yes | 574 | 69 | 15 | 0.5314 | 0.7391 | +20.7772% | +10.37% | [+6.50%, +14.44%] | [+4.58%, +15.24%] |
| bid1c|side|no | 479 | 42 | 15 | 0.7077 | 0.7857 | +7.7990% | +1.48% | [-6.91%, +10.71%] | [-7.74%, +9.64%] |
| bid1c|yes|05_35 | 234 | 16 | 9 | 0.1197 | 0.0625 | -5.7158% | -48.72% | [-97.84%, +0.95%] | [-100.00%, +12.85%] |
| bid1c|yes|35_70 | 3 | 0 | 0 | 1.0000 | NA | NA | NA | NA | NA |
| bid1c|yes|70_90 | 337 | 53 | 14 | 0.8131 | 0.9434 | +13.0340% | +12.97% | [+7.67%, +18.28%] | [+4.87%, +19.78%] |
| bid1c|no|05_35 | 68 | 3 | 3 | 0.1029 | 0.3333 | +23.0392% | +112.77% | [-90.88%, +377.45%] | [-100.00%, +383.87%] |
| bid1c|no|35_70 | 6 | 2 | 2 | 0.6667 | 1.0000 | +33.3333% | +51.52% | [+51.52%, +51.52%] | [+51.52%, +51.52%] |
| bid1c|no|70_90 | 405 | 37 | 15 | 0.8099 | 0.8108 | +0.0934% | -2.38% | [-10.98%, +6.26%] | [-13.03%, +6.76%] |

**Reading:** if positive ROI concentrates in 70-90c favorites while 05-35/35-70 are weak/negative, the pooled 05_90 edge is price-mix composition, not model alpha.

## 3) CA2 — EB_FULL vs blind / unconditional / anti-selection controls

### bid
| arm | n_entries | n_fills | fill_rate | y_all | y_fill | AS | ROI_fill | CI gid | CI date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| M0_BLIND_ALL | 3378 | 307 | +9.09% | 0.4171 | 0.3713 | -4.5775% | +0.51% | [-6.05%, +6.94%] | [-6.07%, +7.16%] |
| M1_BLIND_MATCHED_ASK | 1053 | 77 | +7.31% | 0.5983 | 0.6623 | +6.4047% | +6.21% | [-0.29%, +12.60%] | [-1.70%, +13.33%] |
| M1b_BLIND_MATCHED_L | 994 | 73 | +7.34% | 0.6288 | 0.6438 | +1.5063% | +4.49% | [-3.92%, +12.98%] | [-5.18%, +14.18%] |
| M2_EB_FULL | 1053 | 69 | +6.55% | 0.6116 | 0.8261 | +21.4501% | +10.06% | [+3.93%, +16.49%] | [+2.27%, +17.55%] |
| M3_EB_ANTI | 2325 | 238 | +10.24% | 0.3290 | 0.2395 | -8.9536% | -7.51% | [-17.68%, +2.41%] | [-18.44%, +3.56%] |

Paired ROI diffs (cluster bootstrap):
| diff | point | CI | p_one_sided(A<=B) | n_clusters |
|---|---:|---|---:|---:|
| M2_minus_M0|gid | +9.55% | [+3.22%, +15.87%] | 0.0015 | 104 |
| M2_minus_M0|slate_date | +9.55% | [+2.05%, +17.54%] | 0.0100 | 16 |
| M2_minus_M1ask|gid | +3.85% | [-2.07%, +10.20%] | 0.1239 | 104 |
| M2_minus_M1ask|slate_date | +3.85% | [-2.21%, +10.21%] | 0.1074 | 16 |
| M2_minus_M1L|gid | +5.57% | [+0.19%, +10.84%] | 0.0215 | 104 |
| M2_minus_M1L|slate_date | +5.57% | [-1.35%, +12.25%] | 0.0535 | 16 |
| M2_minus_M3|gid | +17.57% | [+6.09%, +28.61%] | 0.0005 | 104 |
| M2_minus_M3|slate_date | +17.57% | [+1.94%, +31.52%] | 0.0115 | 16 |

### bid1c
| arm | n_entries | n_fills | fill_rate | y_all | y_fill | AS | ROI_fill | CI gid | CI date |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| M0_BLIND_ALL | 3378 | 511 | +15.13% | 0.4171 | 0.3757 | -4.1377% | -3.30% | [-8.26%, +1.67%] | [-7.68%, +0.56%] |
| M1_BLIND_MATCHED_ASK | 1053 | 131 | +12.44% | 0.5983 | 0.6336 | +3.5297% | -0.23% | [-6.32%, +5.81%] | [-6.97%, +6.35%] |
| M1b_BLIND_MATCHED_L | 980 | 136 | +13.88% | 0.6449 | 0.6029 | -4.1957% | -3.44% | [-8.99%, +2.13%] | [-9.96%, +1.90%] |
| M2_EB_FULL | 1053 | 111 | +10.54% | 0.6116 | 0.7568 | +14.5171% | +6.69% | [+1.96%, +11.45%] | [-0.11%, +12.46%] |
| M3_EB_ANTI | 2325 | 400 | +17.20% | 0.3290 | 0.2700 | -5.9032% | -9.87% | [-17.62%, -2.01%] | [-15.19%, -4.55%] |

Paired ROI diffs (cluster bootstrap):
| diff | point | CI | p_one_sided(A<=B) | n_clusters |
|---|---:|---|---:|---:|
| M2_minus_M0|gid | +10.00% | [+4.84%, +14.97%] | 0.0010 | 104 |
| M2_minus_M0|slate_date | +10.00% | [+5.04%, +14.75%] | 0.0005 | 16 |
| M2_minus_M1ask|gid | +6.92% | [+1.91%, +11.90%] | 0.0030 | 104 |
| M2_minus_M1ask|slate_date | +6.92% | [+2.63%, +10.65%] | 0.0010 | 16 |
| M2_minus_M1L|gid | +10.13% | [+5.23%, +15.18%] | 0.0005 | 104 |
| M2_minus_M1L|slate_date | +10.13% | [+6.91%, +13.93%] | 0.0005 | 16 |
| M2_minus_M3|gid | +16.57% | [+8.23%, +25.22%] | 0.0005 | 104 |
| M2_minus_M3|slate_date | +16.57% | [+8.34%, +23.61%] | 0.0005 | 16 |

## 4) CA3 — LODO/LOGO/cadence/horizon sensitivity

### bid
- LOGO games with fills=104 ROI range when dropping one game: [+8.44%, +13.50%]
- LODO min/max ROI: [+8.00%, +15.97%]

| dropped date | dropped fills | remaining ROI | remaining fills | CI date |
|---|---:|---:|---:|---|
| 2026-12-23 | 10 | +8.00% | 59 | [-0.53%, +16.96%] |
| 2026-12-10 | 8 | +8.04% | 61 | [-0.28%, +16.71%] |
| 2026-12-18 | 6 | +9.18% | 63 | [+0.62%, +17.65%] |
| 2026-12-12 | 6 | +9.24% | 63 | [+0.71%, +17.24%] |
| 2026-12-21 | 3 | +9.33% | 66 | [+0.94%, +16.99%] |
| 2026-12-03 | 3 | +9.36% | 66 | [+0.73%, +16.99%] |
| 2026-12-08 | 2 | +9.71% | 67 | [+1.44%, +17.33%] |
| 2026-12-22 | 1 | +9.72% | 68 | [+1.25%, +17.56%] |
| 2026-12-04 | 1 | +9.78% | 68 | [+1.44%, +17.62%] |
| 2026-12-11 | 2 | +9.82% | 67 | [+1.88%, +17.76%] |
| 2026-12-17 | 4 | +9.89% | 65 | [+1.89%, +17.95%] |
| 2026-12-16 | 4 | +9.98% | 65 | [+1.79%, +18.06%] |
| 2026-12-05 | 0 | +10.06% | 69 | [+2.28%, +18.04%] |
| 2026-12-13 | 7 | +10.92% | 62 | [+2.11%, +19.40%] |
| 2026-12-06 | 4 | +12.02% | 65 | [+3.96%, +19.61%] |
| 2026-12-07 | 8 | +15.97% | 61 | [+11.53%, +20.00%] |

Top fill-profit concentration by date:
| date | fills | games | ROI | profit | capital |
|---|---:|---:|---:|---:|---:|
| 2026-12-23 | 10 |  | +20.92% | 1.730 | 8.270 |
| 2026-12-10 | 8 |  | +27.04% | 1.490 | 5.510 |
| 2026-12-18 | 6 |  | +18.11% | 0.920 | 5.080 |
| 2026-12-12 | 6 |  | +19.33% | 0.810 | 4.190 |
| 2026-12-21 | 3 |  | +25.00% | 0.600 | 2.400 |
| 2026-12-03 | 3 |  | +24.48% | 0.590 | 2.410 |
| 2026-12-17 | 4 |  | +13.21% | 0.350 | 2.650 |
| 2026-12-08 | 2 |  | +20.48% | 0.340 | 1.660 |

### bid1c
- LOGO games with fills=104 ROI range when dropping one game: [+5.62%, +8.82%]
- LODO min/max ROI: [+4.47%, +11.34%]

| dropped date | dropped fills | remaining ROI | remaining fills | CI date |
|---|---:|---:|---:|---|
| 2026-12-10 | 13 | +4.47% | 98 | [-2.18%, +10.60%] |
| 2026-12-16 | 13 | +5.82% | 98 | [-1.97%, +12.36%] |
| 2026-12-21 | 4 | +5.82% | 107 | [-1.04%, +11.89%] |
| 2026-12-18 | 11 | +5.89% | 100 | [-1.30%, +12.54%] |
| 2026-12-23 | 16 | +6.03% | 95 | [-1.70%, +12.92%] |
| 2026-12-12 | 9 | +6.17% | 102 | [-1.07%, +12.32%] |
| 2026-12-04 | 2 | +6.37% | 109 | [-0.44%, +12.40%] |
| 2026-12-11 | 2 | +6.48% | 109 | [+0.01%, +12.51%] |
| 2026-12-17 | 4 | +6.48% | 107 | [-0.66%, +12.42%] |
| 2026-12-22 | 2 | +6.64% | 109 | [-0.15%, +12.58%] |
| 2026-12-03 | 8 | +6.66% | 103 | [-0.36%, +12.76%] |
| 2026-12-05 | 2 | +6.70% | 109 | [-0.39%, +12.46%] |
| 2026-12-13 | 7 | +7.02% | 104 | [-0.35%, +13.26%] |
| 2026-12-08 | 4 | +7.46% | 107 | [+0.73%, +13.48%] |
| 2026-12-06 | 5 | +7.61% | 106 | [+1.08%, +13.37%] |
| 2026-12-07 | 9 | +11.34% | 102 | [+8.22%, +14.24%] |

Top fill-profit concentration by date:
| date | fills | games | ROI | profit | capital |
|---|---:|---:|---:|---:|---:|
| 2026-12-10 | 13 |  | +22.32% | 2.190 | 9.810 |
| 2026-12-23 | 16 |  | +10.15% | 1.290 | 12.710 |
| 2026-12-16 | 13 |  | +13.64% | 1.200 | 8.800 |
| 2026-12-18 | 11 |  | +13.92% | 1.100 | 7.900 |
| 2026-12-21 | 4 |  | +27.80% | 0.870 | 3.130 |
| 2026-12-12 | 9 |  | +14.07% | 0.740 | 5.260 |
| 2026-12-04 | 2 |  | +21.95% | 0.360 | 1.640 |
| 2026-12-03 | 8 |  | +7.30% | 0.340 | 4.660 |

### Horizon sensitivity

| horizon/policy | n_entries | n_fills | fill_dates | ROI_fill | CI gid | CI date |
|---|---:|---:|---:|---:|---|---|
| T120_bid | 0 | 0 | 0 | NA | NA | NA |
| T120_bid1c | 0 | 0 | 0 | NA | NA | NA |
| T15_bid | 0 | 0 | 0 | NA | NA | NA |
| T15_bid1c | 0 | 0 | 0 | NA | NA | NA |
| T30_bid | 0 | 0 | 0 | NA | NA | NA |
| T30_bid1c | 0 | 0 | 0 | NA | NA | NA |
| T60_bid | 1053 | 69 | 15 | +10.06% | [+4.02%, +16.72%] | [+2.39%, +17.70%] |
| T60_bid1c | 1053 | 111 | 16 | +6.69% | [+2.24%, +11.51%] | [+0.17%, +12.39%] |
| T90_bid | 1082 | 114 | 16 | +4.51% | [-1.50%, +9.82%] | [-2.88%, +11.32%] |
| T90_bid1c | 1082 | 188 | 16 | +1.54% | [-2.75%, +5.67%] | [-4.75%, +6.83%] |

### Fill gap-to-fill (cadence proxy)

**bid**
| gap bucket | n_fills | n_dates | ROI | hit | mean_L |
|---|---:|---:|---:|---:|---:|
| 0_30min | 23 | 9 | +14.68% | 0.8696 | 0.7483 |
| 30_90min | 46 | 13 | +7.71% | 0.8043 | 0.7367 |
| 90_180min | 0 |  | NA | NA | NA |
| 180plus | 0 |  | NA | NA | NA |

**bid1c**
| gap bucket | n_fills | n_dates | ROI | hit | mean_L |
|---|---:|---:|---:|---:|---:|
| 0_30min | 47 | 11 | +9.56% | 0.7660 | 0.6891 |
| 30_90min | 64 | 14 | +4.64% | 0.7500 | 0.7067 |
| 90_180min | 0 |  | NA | NA | NA |
| 180plus | 0 |  | NA | NA | NA |

## 5) CA4 — Queue-priority haircuts & discrete $1 ledger

### bid (traded_through=5, touched_only=56, fills=69)
| scenario | n_fills | ROI | CI gid | CI date | total_profit | total_capital |
|---|---:|---:|---|---|---:|---:|
| Q0_STRICT_TOUCH | 69 | +10.06% | [+3.88%, +16.63%] | [+2.24%, +17.37%] | 5.210 | 51.790 |
| Q1_TRADETHROUGH_ONLY | 13 | +2.42% | [-13.45%, +16.93%] | [-13.77%, +18.14%] | 0.260 | 10.740 |
| Q2_ADVERSE_QUEUE_50 | 41 | +2.64% | [-6.64%, +12.43%] | [-9.87%, +16.21%] | 0.850 | 32.150 |
| Q3_UNFILLED_TAKER_FALLBACK | 69 | -2.64% | [-4.76%, -0.55%] | [-4.15%, -0.98%] | -17.430 | 661.430 |

Discrete $1 compounding (chronological fills):
| config | final bankroll | busted | n_bets | n_contracts | min_bankroll | max_dd |
|---|---:|---:|---:|---:|---:|---:|
| B10_flat1 | 15.21 | False | 69 | 69 | 7.20 | -3.79 |
| B10_flat2 | 20.42 | False | 69 | 138 | 4.40 | -7.58 |
| B10_kelly10 | 10.00 | False | 0 | 0 | 10.00 | 0.00 |
| B10_kelly25 | 11.51 | False | 17 | 18 | 8.83 | -1.60 |
| B10_kelly50 | 22.23 | False | 55 | 102 | 6.77 | -4.52 |
| B25_flat1 | 30.21 | False | 69 | 69 | 22.20 | -3.79 |
| B25_flat2 | 35.42 | False | 69 | 138 | 19.40 | -7.58 |
| B25_kelly10 | 27.35 | False | 18 | 22 | 23.83 | -1.60 |
| B25_kelly25 | 40.69 | False | 64 | 134 | 21.22 | -5.46 |
| B25_kelly50 | 79.53 | False | 69 | 410 | 17.77 | -11.19 |
| B50_flat1 | 55.21 | False | 69 | 69 | 47.20 | -3.79 |
| B50_flat2 | 60.42 | False | 69 | 138 | 44.40 | -7.58 |
| B50_kelly10 | 61.43 | False | 53 | 89 | 47.37 | -3.89 |
| B50_kelly25 | 85.64 | False | 69 | 310 | 41.62 | -12.13 |
| B50_kelly50 | 144.49 | False | 69 | 776 | 32.51 | -25.84 |
| B100_flat1 | 105.21 | False | 69 | 69 | 97.20 | -3.79 |
| B100_flat2 | 110.42 | False | 69 | 138 | 94.40 | -7.58 |
| B100_kelly10 | 122.88 | False | 69 | 211 | 92.89 | -10.03 |
| B100_kelly25 | 174.92 | False | 69 | 655 | 81.69 | -26.45 |
| B100_kelly50 | 301.27 | False | 69 | 1627 | 65.15 | -52.33 |
| B250_flat1 | 255.21 | False | 69 | 69 | 247.20 | -3.79 |
| B250_flat2 | 260.42 | False | 69 | 138 | 244.40 | -7.58 |
| B250_kelly10 | 316.08 | False | 69 | 590 | 232.26 | -25.66 |
| B250_kelly25 | 446.70 | False | 69 | 1707 | 203.87 | -67.17 |
| B250_kelly50 | 756.13 | False | 69 | 4122 | 160.01 | -134.54 |

### bid1c (traded_through=1, touched_only=94, fills=111)
| scenario | n_fills | ROI | CI gid | CI date | total_profit | total_capital |
|---|---:|---:|---|---|---:|---:|
| Q0_STRICT_TOUCH | 111 | +6.69% | [+2.01%, +11.37%] | [+0.26%, +12.55%] | 5.270 | 78.730 |
| Q1_TRADETHROUGH_ONLY | 17 | -7.74% | [-22.92%, +7.60%] | [-25.75%, +10.72%] | -1.090 | 14.090 |
| Q2_ADVERSE_QUEUE_50 | 64 | +10.49% | [+5.16%, +16.48%] | [+3.61%, +16.90%] | 5.220 | 49.780 |
| Q3_UNFILLED_TAKER_FALLBACK | 111 | -2.57% | [-4.66%, -0.44%] | [-4.12%, -0.86%] | -16.980 | 660.980 |

Discrete $1 compounding (chronological fills):
| config | final bankroll | busted | n_bets | n_contracts | min_bankroll | max_dd |
|---|---:|---:|---:|---:|---:|---:|
| B10_flat1 | 15.27 | False | 111 | 111 | 6.73 | -4.44 |
| B10_flat2 | 20.54 | False | 111 | 222 | 3.46 | -8.88 |
| B10_kelly10 | 10.00 | False | 0 | 0 | 10.00 | 0.00 |
| B10_kelly25 | 9.28 | False | 18 | 18 | 7.46 | -3.19 |
| B10_kelly50 | 17.09 | False | 76 | 123 | 5.58 | -6.25 |
| B25_flat1 | 30.27 | False | 111 | 111 | 21.73 | -4.44 |
| B25_flat2 | 35.54 | False | 111 | 222 | 18.46 | -8.88 |
| B25_kelly10 | 24.67 | False | 24 | 24 | 22.46 | -3.19 |
| B25_kelly25 | 36.38 | False | 92 | 172 | 18.67 | -8.62 |
| B25_kelly50 | 54.04 | False | 110 | 450 | 12.91 | -17.63 |
| B50_flat1 | 55.27 | False | 111 | 111 | 46.73 | -4.44 |
| B50_flat2 | 60.54 | False | 111 | 222 | 43.46 | -8.88 |
| B50_kelly10 | 58.04 | False | 82 | 125 | 45.52 | -6.25 |
| B50_kelly25 | 77.81 | False | 111 | 421 | 37.81 | -17.50 |
| B50_kelly50 | 109.25 | False | 111 | 949 | 24.57 | -37.37 |
| B100_flat1 | 105.27 | False | 111 | 111 | 96.73 | -4.44 |
| B100_flat2 | 110.54 | False | 111 | 222 | 93.46 | -8.88 |
| B100_kelly10 | 117.04 | False | 110 | 306 | 87.78 | -16.22 |
| B100_kelly25 | 153.51 | False | 111 | 883 | 71.76 | -39.61 |
| B100_kelly50 | 221.48 | False | 111 | 1959 | 47.78 | -76.95 |
| B250_flat1 | 255.27 | False | 111 | 111 | 246.73 | -4.44 |
| B250_flat2 | 260.54 | False | 111 | 222 | 243.46 | -8.88 |
| B250_kelly10 | 300.18 | False | 111 | 840 | 220.78 | -40.22 |
| B250_kelly25 | 389.16 | False | 111 | 2300 | 176.78 | -102.72 |
| B250_kelly50 | 551.40 | False | 111 | 4945 | 117.10 | -194.91 |

## 6) Shadow sim cross-check (diagnostic only, <15 dates)

- shadow_sim KXNBAPTS rows=1480 dates=9 (TOO SHORT (<15 dates) diagnostic only; no EB model_p/main_line in shadow cache so EB_FULL-vs-blind not reproducible here; reporting blind-all and observed fill stats only.)
- base_05_90 entries=1354 arm_ev>0=None arm_dates=9
- bid EB_FULL: fills=None fill_dates=None ROI=NA CI_date=NA
- bid BLIND_ALL base: fills=227 fill_dates=9 ROI=-6.03% CI_date=[-16.24%, +1.43%]
- bid1c EB_FULL: fills=None fill_dates=None ROI=NA CI_date=NA
- bid1c BLIND_ALL base: fills=401 fill_dates=9 ROI=-4.10% CI_date=[-11.73%, +0.71%]

## 7) Multiplicity / XRES-033

- Formal tests: 52; BH pass (ci>0 & q_bh<=0.05): 21; Holm pass: 15.
- XRES-033 bid: ROI(M2_EB_FULL)=+10.06% ROI(M0_BLIND_ALL)=+0.51% diff=+9.55% delta_control_noise=+6.61% pass=False
- XRES-033 bid1c: ROI(M2_EB_FULL)=+6.69% ROI(M0_BLIND_ALL)=-3.30% diff=+10.00% delta_control_noise=+4.12% pass=True

## 8) Recommendation (deployable spec gate)

**REJECT** (confidence low).

Rationale:
- no narrow price band has date/gid CI>0 with >=10 fills (wide-band mix)
- XRES-033 noise floor fails for bid
- FBQ-505 F3 Brier worse than market mid in all domains (no model lift)
- shadow_sim diagnostic only (10 dates) insufficient for promotion

Deployable spec gate: do NOT promote NBA_PTS 05_90 maker to Bet Placer / live routing. If revisited, require (a) narrow-band positive date-CI after BH/Holm across the full grid, (b) EB_FULL > blind-all by >=2x noise floor out of sample, (c) trade-through-only ROI positive, (d) 30+ fill dates with shadow/production-cadence confirmation, (e) no Brier-worse-than-market model as the selection gate.

## Limitations

- This is a forensic audit of FBQ-505 artifacts; no new model training except reproducing FBQ-505 EB model on same historical panel.
- Maker fill simulation uses quote_time_log min-ask touch within 30-min snapshots (FBQ-505/FBQ-400 convention), not real order-book queue position.
- Shadow sim is 10 ET dates only (TOO SHORT) per CoS-064; used as diagnostic cross-check only.
- No live orders/bets placed; no DB writes; no secrets accessed.
- Small fill counts (69/111) => bootstrap CIs are wide and game/date concentration matters.
