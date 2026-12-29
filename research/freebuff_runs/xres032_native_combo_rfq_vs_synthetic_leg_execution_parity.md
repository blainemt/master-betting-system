# XRES-032 — Kalshi Native Combo/RFQ vs Synthetic Single-Leg Execution Parity Audit

**Verdict: NO EDGE** | `EDGE=False`, `DEPLOYABLE_FIX=False`

## 1. Hypothesis and data

Question: does a deterministic routing boundary by `(leg_count, same_game, min_leg_depth, price_band)` separate native Kalshi combo/RFQ execution (Route A), synthetic single-leg taker execution (Route B), and hybrid maker/taker execution (Route C) after exact Kalshi fees?

| Input | Coverage |
|---|---|
| `data/real_kalshi_combos.jsonl` (read-only) | 456 tickets with legs+price+time; 409 retained after excluding Nov 28-29 and skew>60s; 60 ET dates (2026-09-26..2026-12-22) |
| `quote_time_log` + `results.jsonl` F3 panel | 19 ET slate dates (2026-12-03..2026-12-23), 30232 legs, 1293166 ticker-side rows; full coverage guardrail=True |
| Sanctioned `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` | 9989 strict-bid panel rows, 1260 fills (2508 bid+1c fills) |
| Observed subsets | ask-complete 180, bid-complete 168, depth-complete 41 |
| Observed leg-count bins | {'4+': 403, '3': 3, '2': 3} |
| Observed same-game split | {False: 403, True: 6} |
| Observed depth bands | {'unknown': 368, '<$50': 41} |

### Timestamp alignment

- Explicit leg quote skew >60s excluded tickets: **8**; retained max explicit leg skew **50.0s**.
- Strict `quote_time_log` cross-check: **6 / 409** observed tickets have all legs matched within 60s; leg-match fraction within 60s **2.4%**; matched max feed clock skew **52.0s** (median **24.72929s**).

The quote_time_log feed is 10-30 minutes cadence, so strict 60s matching identifies only a handful of observed combo tickets; observed legs primarily use the same-record top-of-book snapshot (side ask/bid + ask_size depth) and the 60s rule is enforced on explicit leg timestamps.

## 2. Routes, fees, and sanctioned maker adverse selection

Fee curve: taker `ceil(0.07*P*(1-P)*100)/100`, maker `ceil(0.0175*P*(1-P)*100)/100` per $1-payout contract. Route B is sequential single-leg taker cost product over `(ask_i + fee_i)`; same-game tickets apply the train-estimated correlation lift. Route C posts passive maker at bid on legs with spread >3c, prices the regime-specific fill-conditional adverse selection haircut from the sanctioned simulator (clipped to the documented 0.81-2.19pp guardrail band), takes legs <=3c, and multiplies wide-leg fill rates for all-or-none activation.

### Sanctioned maker AS audit (FBQ-400 simulator on `shadow_sim.parquet`)

| Band | Spread | Variant | n | Fills | Fill rate | AS vs all (pp) | AS vs unfilled (pp) | Fill ROI |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 15-40 | all_spread | bid | 2657 | 347 | 0.131 | 1.20 | 1.38 | -0.0685 |
| 15-40 | all_spread | bid1c | 2657 | 707 | 0.266 | 0.31 | 0.42 | -0.0738 |
| 15-40 | tight_le2c | bid | 1867 | 300 | 0.161 | 2.37 | 2.82 | -0.0590 |
| 15-40 | tight_le2c | bid1c | 1867 | 463 | 0.248 | -1.05 | -1.40 | -0.1315 |
| 15-40 | wide_gt3c | bid | 235 | 15 | 0.064 | -12.20 | -13.03 | -0.4751 |
| 15-40 | wide_gt3c | bid1c | 235 | 48 | 0.204 | -4.70 | -5.91 | -0.1776 |
| 40-70 | all_spread | bid | 1763 | 347 | 0.197 | -0.84 | -1.04 | 0.0017 |
| 40-70 | all_spread | bid1c | 1763 | 497 | 0.282 | -1.78 | -2.48 | -0.0259 |
| 40-70 | tight_le2c | bid | 1421 | 317 | 0.223 | -0.00 | -0.01 | 0.0251 |
| 40-70 | tight_le2c | bid1c | 1421 | 347 | 0.244 | 0.10 | 0.13 | 0.0277 |
| 40-70 | wide_gt3c | bid | 75 | 5 | 0.067 | -13.33 | -14.29 | -0.3174 |
| 40-70 | wide_gt3c | bid1c | 75 | 14 | 0.187 | -10.48 | -12.88 | -0.2424 |
| <15 | all_spread | bid | 1695 | 103 | 0.061 | 2.12 | 2.26 | 0.0358 |
| <15 | all_spread | bid1c | 1695 | 333 | 0.196 | 1.05 | 1.31 | -0.0585 |
| <15 | tight_le2c | bid | 901 | 95 | 0.105 | 4.03 | 4.51 | 0.1213 |
| <15 | tight_le2c | bid1c | 901 | 165 | 0.183 | 0.33 | 0.41 | -0.2206 |
| <15 | wide_gt3c | bid | 190 | 0 | 0.000 | n/a | n/a | n/a |
| <15 | wide_gt3c | bid1c | 190 | 8 | 0.042 | 4.08 | 4.26 | 0.2987 |
| >70 | all_spread | bid | 3874 | 463 | 0.120 | -3.69 | -4.19 | -0.0020 |
| >70 | all_spread | bid1c | 3874 | 971 | 0.251 | -1.58 | -2.11 | -0.0005 |
| >70 | tight_le2c | bid | 1983 | 358 | 0.181 | -0.80 | -0.97 | 0.0245 |
| >70 | tight_le2c | bid1c | 1983 | 418 | 0.211 | -1.06 | -1.35 | 0.0123 |
| >70 | wide_gt3c | bid | 705 | 23 | 0.033 | -37.71 | -38.98 | -0.3989 |
| >70 | wide_gt3c | bid1c | 705 | 105 | 0.149 | -10.29 | -12.10 | -0.0897 |
| ALL | all_spread | bid | 9989 | 1260 | 0.126 | 2.13 | 2.44 | -0.0097 |
| ALL | all_spread | bid1c | 9989 | 2508 | 0.251 | 0.47 | 0.63 | -0.0178 |
| ALL | tight_le2c | bid | 6172 | 1070 | 0.173 | 4.59 | 5.56 | 0.0141 |
| ALL | tight_le2c | bid1c | 6172 | 1393 | 0.226 | -0.86 | -1.11 | -0.0148 |
| ALL | wide_gt3c | bid | 1205 | 43 | 0.036 | -24.78 | -25.70 | -0.4010 |
| ALL | wide_gt3c | bid1c | 1205 | 175 | 0.145 | -4.81 | -5.63 | -0.1081 |

## 3. Walk-forward splits and routing results

### Primary observed native-combo panel

- Train: **175** tickets / **36** ET dates (2026-09-26..2026-11-15). OOS: **234** tickets / **24** ET dates (2026-11-20..2026-12-22).
- Train global best route: **C**.

| Route / policy | OOS n | OOS mean net EV per $1 payout | 95% date-block CI | OOS mean |
|---|---:|---:|---|---:|
| Fixed A | 234 | -0.01817 | [-0.04511, 0.01931] | -0.01817 |
| Fixed B | 176 | -0.02623 | [-0.04375, -0.01319] | -0.02623 |
| Fixed C | 167 | -0.01065 | [-0.01939, -0.00328] | -0.01065 |
| Fixed SKIP | 234 | 0.00000 | [0.00000, 0.00000] | 0.00000 |
| Train-selected executable routing policy | 234 | -0.00760 | [-0.01412, -0.00214] | p_pos=1.0000 |
| Train-selected skip-if-negative policy | 234 | 0.00000 | [0.00000, 0.00000] | p_pos=1.0000 |
| 1.5x fee stress | 234 | -0.00823 | [-0.01508, -0.00241] | p_pos=1.0000 |
| +1c slippage stress | 234 | -0.00908 | [-0.01629, -0.00265] | p_pos=1.0000 |
| maker bid+1c sensitivity | 234 | -0.00781 | [-0.01435, -0.00235] | p_pos=1.0000 |

Multiplicity: 3 tested stratum cells, Holm p<=0.05 survivors **0**, BH q<=0.05 survivors **0**, min Holm p **1.0000**.

#### Per-stratum routing table (train-chosen route; OOS CIs from 1000x date-block bootstrap)

| Legs | SameGame | Price band | Depth band | Train n | OOS n | Chosen | SkipPolicy | Basis | OOS net A | OOS net B | OOS net C | OOS net SKIP | Chosen OOS net [95% CI] |
|---|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---|
| 2 | False | <15% | unknown | 1 | 0 | C | SKIP | fallback_global | n/a | n/a | n/a | n/a | n/a [n/a, n/a] |
| 2 | False | >70% | <$50 | 0 | 1 | C | SKIP | fallback_global | -0.7490 | -0.7560 | -0.7560 | 0.0000 | -0.7560 [-0.7560, -0.7560] |
| 2 | True | 40-70% | unknown | 1 | 0 | C | SKIP | fallback_global | n/a | n/a | n/a | n/a | n/a [n/a, n/a] |
| 3 | False | 40-70% | unknown | 1 | 0 | C | SKIP | fallback_global | n/a | n/a | n/a | n/a | n/a [n/a, n/a] |
| 3 | True | <15% | unknown | 0 | 2 | C | SKIP | fallback_global | -0.0270 | n/a | n/a | 0.0000 | n/a [n/a, n/a] |
| 4+ | False | 15-40% | unknown | 7 | 9 | C | SKIP | fallback_leg_same | 0.0852 | 0.0721 | -0.0576 | 0.0000 | -0.0576 [-0.0829, -0.0070] |
| 4+ | False | 40-70% | unknown | 0 | 4 | C | SKIP | fallback_leg_same | -0.3528 | -0.3865 | -0.0006 | 0.0000 | -0.0006 [-0.0006, -0.0006] |
| 4+ | False | <15% | <$50 | 0 | 40 | C | SKIP | fallback_leg_same | -0.0215 | -0.0107 | -0.0078 | 0.0000 | -0.0078 [-0.0088, -0.0075] |
| 4+ | False | <15% | unknown | 165 | 175 | C | SKIP | cell | -0.0143 | -0.0164 | -0.0044 | 0.0000 | -0.0044 [-0.0077, -0.0018] |
| 4+ | True | 15-40% | unknown | 0 | 1 | C | SKIP | fallback_global | -0.3610 | n/a | n/a | 0.0000 | n/a [n/a, n/a] |
| 4+ | True | <15% | unknown | 0 | 2 | C | SKIP | fallback_global | 0.4644 | n/a | n/a | 0.0000 | n/a [n/a, n/a] |

### Secondary F3 synthetic single-leg panel (Route A proxy)

- Train: **14462** tickets / **11** ET dates (2026-12-03..2026-12-13). OOS: **10515** tickets / **8** ET dates (2026-12-14..2026-12-23).
- Train global best route: **C**.

| Route / policy | OOS n | OOS mean net EV per $1 payout | 95% date-block CI | OOS mean |
|---|---:|---:|---|---:|
| Fixed A | 10515 | -0.00420 | [-0.01896, 0.01062] | -0.00420 |
| Fixed B | 10515 | 0.00063 | [-0.01452, 0.01567] | 0.00063 |
| Fixed C | 10515 | 0.00072 | [-0.00594, 0.00665] | 0.00072 |
| Fixed SKIP | 10515 | 0.00000 | [0.00000, 0.00000] | 0.00000 |
| Train-selected executable routing policy | 10515 | 0.00164 | [-0.00620, 0.00849] | p_pos=0.3177 |
| Train-selected skip-if-negative policy | 10515 | 0.00013 | [-0.00442, 0.00405] | p_pos=0.4655 |
| 1.5x fee stress | 10515 | 0.00011 | [-0.00787, 0.00703] | p_pos=0.4585 |
| +1c slippage stress | 10515 | -0.00174 | [-0.01027, 0.00531] | p_pos=0.6523 |
| maker bid+1c sensitivity | 10515 | 0.00208 | [-0.00600, 0.00920] | p_pos=0.2877 |

Multiplicity: 54 tested stratum cells, Holm p<=0.05 survivors **0**, BH q<=0.05 survivors **4**, min Holm p **0.0539**.

#### Per-stratum routing table (train-chosen route; OOS CIs from 1000x date-block bootstrap)

| Legs | SameGame | Price band | Depth band | Train n | OOS n | Chosen | SkipPolicy | Basis | OOS net A | OOS net B | OOS net C | OOS net SKIP | Chosen OOS net [95% CI] |
|---|---|---|---|---:|---:|---|---|---|---:|---:|---:|---:|---|
| 2 | False | 15-40% | $50-$250 | 89 | 51 | C | C | cell | -0.0389 | -0.0412 | 0.0026 | 0.0000 | 0.0026 [-0.0705, 0.0813] |
| 2 | False | 15-40% | <$50 | 215 | 209 | C | SKIP | cell | -0.0543 | -0.0567 | -0.0154 | 0.0000 | -0.0154 [-0.0514, 0.0204] |
| 2 | False | 15-40% | >$250 | 73 | 22 | C | SKIP | cell | 0.0840 | 0.0816 | 0.0522 | 0.0000 | 0.0522 [-0.1348, 0.1789] |
| 2 | False | 40-70% | $50-$250 | 15 | 24 | C | C | cell | -0.0834 | -0.0896 | -0.0749 | 0.0000 | -0.0749 [-0.2010, 0.0621] |
| 2 | False | 40-70% | <$50 | 75 | 111 | C | SKIP | cell | -0.0099 | -0.0160 | 0.0068 | 0.0000 | 0.0068 [-0.0694, 0.0681] |
| 2 | False | 40-70% | >$250 | 53 | 29 | C | C | cell | -0.0861 | -0.0913 | -0.0913 | 0.0000 | -0.0913 [-0.3391, 0.1054] |
| 2 | False | <15% | $50-$250 | 237 | 163 | C | SKIP | cell | 0.0033 | 0.0051 | 0.0071 | 0.0000 | 0.0071 [-0.0226, 0.0435] |
| 2 | False | <15% | <$50 | 1510 | 988 | C | SKIP | cell | -0.0096 | -0.0068 | -0.0014 | 0.0000 | -0.0014 [-0.0100, 0.0057] |
| 2 | False | <15% | >$250 | 37 | 37 | A | A | cell | 0.0347 | 0.0344 | 0.0277 | 0.0000 | 0.0347 [-0.0419, 0.1698] |
| 2 | False | >70% | $50-$250 | 11 | 11 | C | SKIP | fallback_leg_same | -0.1709 | -0.1785 | -0.1336 | 0.0000 | -0.1336 [-0.4822, 0.1085] |
| 2 | False | >70% | <$50 | 79 | 86 | C | C | cell | 0.0579 | 0.0518 | 0.0166 | 0.0000 | 0.0166 [-0.0328, 0.0632] |
| 2 | False | >70% | >$250 | 25 | 28 | C | C | cell | 0.0088 | 0.0030 | 0.0071 | 0.0000 | 0.0071 [-0.0536, 0.0793] |
| 2 | True | 15-40% | $50-$250 | 61 | 40 | C | SKIP | cell | 0.0157 | 0.0259 | -0.0081 | 0.0000 | -0.0081 [-0.1087, 0.1271] |
| 2 | True | 15-40% | <$50 | 177 | 152 | C | SKIP | cell | -0.0211 | -0.0103 | -0.0107 | 0.0000 | -0.0107 [-0.0604, 0.0371] |
| 2 | True | 15-40% | >$250 | 85 | 35 | C | C | cell | -0.0854 | -0.0729 | -0.0427 | 0.0000 | -0.0427 [-0.1573, 0.1088] |
| 2 | True | 40-70% | $50-$250 | 22 | 27 | B | SKIP | cell | 0.2185 | 0.2423 | 0.1907 | 0.0000 | 0.2423 [0.1081, 0.3377] |
| 2 | True | 40-70% | <$50 | 89 | 119 | C | C | cell | 0.0318 | 0.0560 | 0.0210 | 0.0000 | 0.0210 [-0.0188, 0.0578] |
| 2 | True | 40-70% | >$250 | 81 | 32 | B | B | cell | 0.1411 | 0.1645 | 0.0808 | 0.0000 | 0.1645 [0.0418, 0.2757] |
| 2 | True | <15% | $50-$250 | 223 | 185 | C | SKIP | cell | -0.0029 | 0.0028 | 0.0098 | 0.0000 | 0.0098 [-0.0104, 0.0329] |
| 2 | True | <15% | <$50 | 1478 | 972 | C | C | cell | 0.0033 | 0.0092 | 0.0045 | 0.0000 | 0.0045 [-0.0104, 0.0221] |
| 2 | True | <15% | >$250 | 34 | 51 | C | C | cell | -0.0368 | -0.0315 | -0.0281 | 0.0000 | -0.0281 [-0.0552, 0.0105] |
| 2 | True | >70% | $50-$250 | 9 | 19 | C | C | fallback_leg_same | -0.2273 | -0.1908 | -0.2006 | 0.0000 | -0.2006 [-0.4193, 0.0472] |
| 2 | True | >70% | <$50 | 77 | 74 | C | SKIP | cell | 0.0501 | 0.0872 | 0.0527 | 0.0000 | 0.0527 [0.0253, 0.0844] |
| 2 | True | >70% | >$250 | 39 | 24 | B | B | cell | 0.0317 | 0.0697 | 0.0402 | 0.0000 | 0.0697 [-0.0645, 0.2461] |
| 3 | False | 15-40% | $50-$250 | 26 | 17 | A | A | cell | 0.0428 | 0.0386 | 0.0337 | 0.0000 | 0.0428 [-0.1485, 0.2907] |
| 3 | False | 15-40% | <$50 | 103 | 128 | C | C | cell | -0.0766 | -0.0814 | -0.0456 | 0.0000 | -0.0456 [-0.0916, -0.0158] |
| 3 | False | 15-40% | >$250 | 19 | 5 | C | SKIP | cell | 0.1368 | 0.1281 | 0.1612 | 0.0000 | 0.1612 [-0.0941, 0.4406] |
| 3 | False | 40-70% | $50-$250 | 10 | 3 | C | C | fallback_leg_same | -0.6028 | -0.6131 | -0.1840 | 0.0000 | -0.1840 [-0.5158, -0.0182] |
| 3 | False | 40-70% | <$50 | 35 | 50 | C | SKIP | cell | -0.0050 | -0.0154 | 0.0537 | 0.0000 | 0.0537 [0.0092, 0.0945] |
| 3 | False | 40-70% | >$250 | 10 | 4 | C | C | fallback_leg_same | 0.1927 | 0.1807 | 0.2059 | 0.0000 | 0.2059 [-0.0086, 0.4126] |
| 3 | False | <15% | $50-$250 | 171 | 138 | C | SKIP | cell | 0.0039 | 0.0080 | -0.0020 | 0.0000 | -0.0020 [-0.0232, 0.0455] |
| 3 | False | <15% | <$50 | 2000 | 1364 | C | C | cell | -0.0193 | -0.0139 | -0.0046 | 0.0000 | -0.0046 [-0.0092, 0.0005] |
| 3 | False | <15% | >$250 | 26 | 29 | C | C | cell | -0.0356 | -0.0341 | -0.0271 | 0.0000 | -0.0271 [-0.0693, 0.0773] |
| 3 | False | >70% | $50-$250 | 1 | 2 | C | C | fallback_leg_same | -0.2482 | -0.2573 | 0.1306 | 0.0000 | 0.1306 [-0.0000, 0.2613] |
| 3 | False | >70% | <$50 | 17 | 19 | C | C | cell | -0.0996 | -0.1086 | -0.0839 | 0.0000 | -0.0839 [-0.1932, 0.0192] |
| 3 | False | >70% | >$250 | 2 | 1 | C | C | fallback_leg_same | 0.0968 | 0.0787 | 0.0046 | 0.0000 | 0.0046 [0.0046, 0.0046] |
| 3 | True | 15-40% | $50-$250 | 20 | 13 | B | B | cell | -0.1784 | -0.1756 | -0.1923 | 0.0000 | -0.1756 [-0.2670, 0.0169] |
| 3 | True | 15-40% | <$50 | 98 | 103 | C | SKIP | cell | -0.0238 | -0.0231 | -0.0316 | 0.0000 | -0.0316 [-0.0766, 0.0124] |
| 3 | True | 15-40% | >$250 | 36 | 15 | C | C | cell | 0.2502 | 0.2535 | 0.2687 | 0.0000 | 0.2687 [-0.0652, 0.5768] |
| 3 | True | 40-70% | $50-$250 | 7 | 11 | C | C | fallback_leg_same | 0.0229 | 0.0244 | -0.0951 | 0.0000 | -0.0951 [-0.2168, 0.0005] |
| 3 | True | 40-70% | <$50 | 47 | 67 | C | C | cell | 0.0786 | 0.0807 | 0.0105 | 0.0000 | 0.0105 [-0.0533, 0.0790] |
| 3 | True | 40-70% | >$250 | 26 | 9 | B | B | cell | 0.3132 | 0.3165 | 0.1738 | 0.0000 | 0.3165 [0.0618, 0.4672] |
| 3 | True | <15% | $50-$250 | 175 | 131 | B | SKIP | cell | 0.0077 | 0.0137 | 0.0187 | 0.0000 | 0.0137 [-0.0157, 0.0530] |
| 3 | True | <15% | <$50 | 1928 | 1342 | C | SKIP | cell | -0.0015 | 0.0048 | 0.0044 | 0.0000 | 0.0044 [-0.0018, 0.0105] |
| 3 | True | <15% | >$250 | 30 | 29 | C | C | cell | 0.0192 | 0.0246 | 0.0344 | 0.0000 | 0.0344 [-0.0387, 0.3112] |
| 3 | True | >70% | $50-$250 | 3 | 4 | C | C | fallback_leg_same | -0.0359 | -0.0256 | -0.1251 | 0.0000 | -0.1251 [-0.5937, 0.2172] |
| 3 | True | >70% | <$50 | 35 | 23 | C | SKIP | cell | 0.0883 | 0.0949 | 0.0316 | 0.0000 | 0.0316 [-0.0716, 0.1229] |
| 3 | True | >70% | >$250 | 5 | 2 | C | C | fallback_leg_same | 0.2023 | 0.2103 | 0.0003 | 0.0000 | 0.0003 [0.0000, 0.0005] |
| 4+ | False | 15-40% | $50-$250 | 2 | 8 | C | C | fallback_leg_same | -0.1464 | -0.1521 | -0.1139 | 0.0000 | -0.1139 [-0.2200, -0.0988] |
| 4+ | False | 15-40% | <$50 | 44 | 56 | A | A | cell | -0.0171 | -0.0232 | 0.0197 | 0.0000 | -0.0171 [-0.1171, 0.1104] |
| 4+ | False | 15-40% | >$250 | 7 | 4 | C | C | fallback_leg_same | -0.2957 | -0.3016 | -0.1370 | 0.0000 | -0.1370 [-0.2935, -0.0061] |
| 4+ | False | 40-70% | $50-$250 | 2 | 2 | C | C | fallback_leg_same | 0.4846 | 0.4698 | 0.0082 | 0.0000 | 0.0082 [0.0000, 0.0164] |
| 4+ | False | 40-70% | <$50 | 14 | 23 | C | C | fallback_leg_same | -0.0477 | -0.0616 | -0.0538 | 0.0000 | -0.0538 [-0.2288, 0.0492] |
| 4+ | False | 40-70% | >$250 | 1 | 1 | C | C | fallback_leg_same | 0.5651 | 0.5561 | 0.0595 | 0.0000 | 0.0595 [0.0595, 0.0595] |
| 4+ | False | <15% | $50-$250 | 112 | 84 | C | SKIP | cell | -0.0166 | -0.0098 | -0.0161 | 0.0000 | -0.0161 [-0.0234, -0.0084] |
| 4+ | False | <15% | <$50 | 2227 | 1569 | C | C | cell | -0.0128 | -0.0056 | -0.0026 | 0.0000 | -0.0026 [-0.0051, -0.0003] |
| 4+ | False | <15% | >$250 | 9 | 10 | C | C | fallback_leg_same | 0.0592 | 0.0647 | -0.0204 | 0.0000 | -0.0204 [-0.0634, -0.0123] |
| 4+ | False | >70% | <$50 | 1 | 3 | C | C | fallback_leg_same | -0.0939 | -0.1064 | -0.2420 | 0.0000 | -0.2420 [-0.7364, 0.0104] |
| 4+ | False | >70% | >$250 | 1 | 0 | C | C | fallback_leg_same | n/a | n/a | n/a | n/a | n/a [n/a, n/a] |
| 4+ | True | 15-40% | $50-$250 | 3 | 3 | C | C | fallback_leg_same | 0.0552 | 0.0223 | 0.1113 | 0.0000 | 0.1113 [-0.1931, 0.5354] |
| 4+ | True | 15-40% | <$50 | 39 | 77 | C | SKIP | cell | 0.1599 | 0.1300 | 0.0205 | 0.0000 | 0.0205 [-0.0310, 0.0785] |
| 4+ | True | 15-40% | >$250 | 18 | 3 | A | A | cell | 0.0639 | 0.0358 | -0.0716 | 0.0000 | 0.0639 [-0.1955, 0.1936] |
| 4+ | True | 40-70% | $50-$250 | 2 | 3 | C | C | fallback_leg_same | 0.1106 | 0.0505 | 0.0505 | 0.0000 | 0.0505 [-0.1803, 0.5121] |
| 4+ | True | 40-70% | <$50 | 21 | 32 | C | C | cell | 0.1550 | 0.0951 | -0.0096 | 0.0000 | -0.0096 [-0.0834, 0.0566] |
| 4+ | True | 40-70% | >$250 | 4 | 2 | C | C | fallback_leg_same | 0.4991 | 0.4451 | 0.0000 | 0.0000 | 0.0000 [0.0000, 0.0000] |
| 4+ | True | <15% | $50-$250 | 145 | 91 | C | C | cell | 0.0052 | 0.0107 | 0.0176 | 0.0000 | 0.0176 [-0.0046, 0.0364] |
| 4+ | True | <15% | <$50 | 2167 | 1521 | B | B | cell | 0.0006 | 0.0068 | 0.0033 | 0.0000 | 0.0068 [-0.0002, 0.0155] |
| 4+ | True | <15% | >$250 | 11 | 17 | C | C | fallback_leg_same | 0.0138 | 0.0146 | 0.0151 | 0.0000 | 0.0151 [-0.0496, 0.5390] |
| 4+ | True | >70% | <$50 | 8 | 7 | C | C | fallback_leg_same | 0.0620 | -0.0224 | 0.0000 | 0.0000 | 0.0000 [0.0000, 0.0000] |
| 4+ | True | >70% | >$250 | 0 | 1 | C | C | fallback_leg_same | 0.2486 | 0.1754 | 0.1754 | 0.0000 | 0.1754 [0.1754, 0.1754] |

## 4. Observed Route C / depth subsets

- Bid-complete observed subset (n=168, Route C evaluable=168): mean Route A cost **0.0352**, Route B **0.0272**, Route C **0.0246**; share with zero wide legs **0.339** (those tickets have fill probability 1); among tickets with >=1 wide leg, Route C all-or-none mean fill probability **0.0081** (median **0.0000**).
- Depth-complete observed subset (n=41): mean costs A **0.0393**, B **0.0289**, C **0.0288**.

## 5. Findings and verdict

- **EDGE=False, DEPLOYABLE_FIX=False.** Gate details: {"primary_obs_executable_oos_positive_lower_ci": false, "primary_obs_skip_policy_positive_lower_ci": false, "primary_obs_holm_survivors": 0, "fee15_stress_positive_lower_ci": false, "slip1c_stress_positive_lower_ci": false, "maker_bid1c_stress_positive_lower_ci": false, "up_to_60s_alignment_logged": true, "full_f3_coverage": true, "sanctioned_maker_as_priced": true, "no_synthetic_ask_claims": true, "synthetic_f3_proxy_used_for_edge": false}.
- Primary observed executable-routing OOS net EV = **-0.00760** (95% date-block CI [-0.01412, -0.00214]); 1.5x fee stress = **-0.00823**; +1c slippage stress = **-0.00908**; skip-if-negative policy = **0.00000**.
- Synthetic F3 proxy panel OOS executable-routing net EV = **0.00164** (95% CI [-0.00620, 0.00849]); its Route A is a train-fitted clipped proxy and is not EDGE evidence.
- Why: observed native-RFQ sample is dominated by K>=4 cross-game longshot tickets (only 3 K=2, 3 K=3, 6 same-game tickets), full depth/bid quotes exist for only 41/168 tickets, and strict 60s quote_time_log alignment matches only 6/409 observed tickets because the feed is 10-30 minutes cadence. Route C's wide-spread maker legs have low fill rates and large fill-conditional adverse selection, so all-or-none multi-leg activation collapses on tickets with wide legs; Route B vs Route A cost differences do not produce a positive OOS net-EV lower CI after fees and stress. No deterministic routing boundary is certified.

## 6. Five-line summary

1. Matched 409 observed combo tickets across 60 ET dates and 30232 F3 single-leg tickers across 19 ET dates; strict qlog 60s matches 6/409, explicit skew >60s excluded 8.
2. Primary observed OOS routed policy net EV -0.00760 with 95% date-block CI [-0.01412, -0.00214]; 1.5x fee and +1c slippage stress also fail.
3. Sanctioned maker simulator prices fill-conditional adverse selection; wide-spread maker legs show negative AS up to the guardrail cap and low fill rates, collapsing Route C all-or-none activation on wide legs (mean fill prob given >=1 wide leg 0.0081, median 0.0000; zero-wide share 0.339).
4. Route A on the F3 synthetic panel is a proxy only; no observed native combo quotes exist for K=2/K=3/same-game cells, so the full routing boundary is not identified.
5. **EDGE=False, DEPLOYABLE_FIX=False**; NO live changes or deployable fix certified. Artifacts: script, JSON, MD in `research/freebuff_runs/`.

## Limitations

- Observed combo fills are sparse in small leg counts: only 3 K=2, 3 K=3, and 403 K>=4 retained tickets; only 6 same-game tickets; only 41 tickets have full ask_size depth, 168 full bid quotes, and 180 full ask quotes.
- Observed leg quotes are embedded/per-record top-of-book snapshots; explicit leg timestamp skew >60s excluded, but independent feed timestamps are absent for most rows (same-record skew=0 by construction).
- Strict cross-check against quote_time_log within 60s matches only 6/409 observed tickets because snapshots are 10-30 minutes apart; qlog is used as the full F3 leg panel and alignment log, not as the sole observed quote source.
- Route A on F3 synthetic tickets is a train-fitted proxy clipped to H in [1.0, 2.5], not an observed native combo quote, and cannot certify EDGE.
- Route C assumes all-or-none execution across legs and no leg-risk for partial maker fills; wide-leg simulator fill rates are low so multi-leg activation is near zero.
- December only: NBA/NHL/NCAAB; no MLB data in season window. No live orders, RFQs, bets, SQLite writes, or commits.
