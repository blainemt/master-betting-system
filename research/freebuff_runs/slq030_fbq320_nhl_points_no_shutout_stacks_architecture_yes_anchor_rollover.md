# SLQ-030 — FBQ-320 NHL Points-NO Stacks: Ticket Architecture, YES-Anchor Dilution, and East/West Rollover

## Strongest counterargument first
The base result is fragile. FBQ-320 found zero Holm-significant cells, and its headline ROI used a historical book-ask proxy scaled by a constant haircut, not an executable Kalshi RFQ combo ask. In F1/F2 the verified contracts contain only **one game per date**, so same-date cross-game stacking and same-night East->West rollover cannot be tested on the primary folds. Any apparent anchor improvement also has to survive the H29 `posted_mult^0.314` term, because adding a YES leg lowers the ticket probability and raises the posted multiple. The analysis below tests these failure modes directly; it does not assume the hypothesis is true.

## Bottom line
**Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True).

- Full-family multiplicity: 9516 tests; BH q<=0.05 = 480; Holm p<=0.05 = 0; min BH q = 0.0230.
- Primary-config family (lift + `H29_cut_M_no_share_a0.00` taker ROI): m=312, BH q<=0.05=150, Holm p<=0.05=0.
- DEPLOYABLE_FIX candidates (lift gate only, no ROI gate): ['line0.5_K4_all', 'line0.5_K2_OppML_YES_all', 'line0.5_K2_OppML_YES_low_total', 'line0.5_K2_OppML_YES_low_total_tight', 'line0.5_K3_OppML_YES_all', 'line0.5_K3_OppML_YES_low_total', 'line0.5_K3_OppML_YES_low_total_tight'].
- EDGE candidates (ROI gate with both-cluster CIs and full-family q<=0.05): none.
- Confidence: **HIGH** on the data/coverage audit and on the H29 cut arithmetic; **MODERATE** on the historical proxy lift results; **LOW/UNKNOWN** on any executable RFQ edge, because no live combo asks exist and F3 is too short.

## Data, folds, and validation audit
- Contract rows used (Points, lines 0.5/1.5): 7566.
- Anchor coverage: Opponent ML YES 7566/7566; Game Under YES 7566/7566.
- Anchor source: closing ML and total decimal odds in `research/nhl_factors/games_analysis.pkl`; YES anchor ask = `1/decimal`, fair = devigged close probability; outcomes use `y_ml` and `total < close_tot`.
- Nov 28-29 excluded from every fold; zero gid overlap verified in all folds.

| Fold | Train | Test | gid overlap | test games | test dates | test date range |
|---|---|---|---:|---:|---:|---|
| F1 | 2023-24 | 2024-25 | 0 | 96 | 96 | 2024-10-04..2025-04-17 |
| F2 | 2023-24, 2024-25 | 2025-26 | 0 | 92 | 92 | 2025-10-07..2026-04-16 |
| F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 0 | 96 | 14 | 2026-10-07..2026-10-20 |

**Contract game coverage by season (critical limitation):**

| Season | n dates | n gids | median gids/date | max gids/date | dates with >=2 gids | dates with >=3 gids |
|---|---:|---:|---:|---:|---:|---:|
| 2023-24 | 103 | 105 | 1.0 | 2 | 2 | 0 |
| 2024-25 | 96 | 96 | 1.0 | 1 | 0 | 0 |
| 2025-26 | 92 | 92 | 1.0 | 1 | 0 | 0 |
| 2026-27 | 14 | 96 | 4.0 | 16 | 14 | 11 |

## FBQ-320 reproduction and core stack grid (line 0.5)
`lift` is joint hit rate divided by the product of mean marginal market probabilities. `H29 ns ROI` is taker post-fee ROI at `H29 cut(M,no_share)`, alpha=0. `p_prod` uses mean marginals. BOOT CI is gid/date cluster bootstrap, B=1000.

| Cell | Fold | n | days | TOO SHORT | lift [gid CI] | H29 cut M / ns med | ROI H29 ns taker | H_crit taker | alpha_crit (H29 ns) |
|---|---|---:|---:|---|---:|---|---:|---:|---:|
| line0.5_K2_all | F1 | 576 | 96 | False | 1.2194 [1.031,1.407] | 1.000 / 1.272 | -0.1820 | 0.995 | 0.000 |
| line0.5_K2_all | F2 | 552 | 92 | False | 1.3432 [1.112,1.581] | 1.000 / 1.255 | -0.0862 | 0.894 | 0.000 |
| line0.5_K2_all | F3 | 576 | 14 | False | 1.1344 [0.980,1.292] | 1.000 / 1.183 | -0.1787 | 1.065 | 0.000 |
| line0.5_K3_all | F1 | 192 | 96 | False | 1.6112 [1.199,2.051] | 1.000 / 1.548 | -0.1822 | 0.813 | 0.000 |
| line0.5_K3_all | F2 | 184 | 92 | False | 1.9776 [1.477,2.451] | 1.000 / 1.524 | 0.0212 | 0.656 | 0.070 |
| line0.5_K3_all | F3 | 192 | 14 | False | 1.3735 [1.084,1.674] | 1.000 / 1.404 | -0.2224 | 0.964 | 0.000 |
| line0.5_K2_road_underdog | F1 | 177 | 59 | False | 1.0727 [0.748,1.449] | 1.000 / 1.224 | -0.2607 | 1.137 | 0.000 |
| line0.5_K2_road_underdog | F2 | 180 | 60 | False | 1.3095 [0.954,1.669] | 1.000 / 1.232 | -0.0849 | 0.911 | 0.000 |
| line0.5_K2_road_underdog | F3 | 201 | 14 | False | 1.2454 [0.990,1.528] | 1.000 / 1.156 | -0.0829 | 0.963 | 0.000 |
| line0.5_K3_road_underdog | F1 | 59 | 59 | False | 1.1838 [0.490,1.955] | 1.000 / 1.489 | -0.3749 | 1.119 | 0.000 |
| line0.5_K3_road_underdog | F2 | 60 | 60 | False | 1.9225 [1.148,2.693] | 1.000 / 1.478 | 0.0355 | 0.664 | 0.187 |
| line0.5_K3_road_underdog | F3 | 67 | 14 | False | 1.6513 [1.151,2.212] | 1.000 / 1.382 | -0.0411 | 0.794 | 0.000 |
| line0.5_K2_low_total | F1 | 318 | 53 | False | 1.2195 [0.980,1.494] | 1.000 / 1.278 | -0.1851 | 0.997 | 0.000 |
| line0.5_K2_low_total | F2 | 228 | 38 | False | 1.4072 [1.065,1.793] | 1.000 / 1.237 | -0.0311 | 0.852 | 0.000 |
| line0.5_K2_low_total | F3 | 198 | 10 | True | 1.2437 [1.007,1.501] | 1.000 / 1.173 | -0.1020 | 0.970 | 0.000 |
| line0.5_K3_low_total | F1 | 106 | 53 | False | 1.6656 [1.128,2.279] | 1.000 / 1.553 | -0.1601 | 0.789 | 0.000 |
| line0.5_K3_low_total | F2 | 76 | 38 | False | 1.9718 [1.266,2.732] | 1.000 / 1.490 | 0.0350 | 0.661 | 0.104 |
| line0.5_K3_low_total | F3 | 66 | 10 | True | 1.5639 [1.062,2.101] | 1.000 / 1.416 | -0.1165 | 0.847 | 0.000 |
| line0.5_K2_low_total_tight | F1 | 318 | 53 | False | 1.2195 [0.973,1.495] | 1.000 / 1.278 | -0.1851 | 0.997 | 0.000 |
| line0.5_K2_low_total_tight | F2 | 228 | 38 | False | 1.4072 [1.065,1.764] | 1.000 / 1.237 | -0.0311 | 0.852 | 0.000 |
| line0.5_K2_low_total_tight | F3 | 198 | 10 | True | 1.2437 [0.995,1.495] | 1.000 / 1.173 | -0.1020 | 0.970 | 0.000 |
| line0.5_K3_low_total_tight | F1 | 106 | 53 | False | 1.6656 [1.124,2.242] | 1.000 / 1.553 | -0.1601 | 0.789 | 0.000 |
| line0.5_K3_low_total_tight | F2 | 76 | 38 | False | 1.9718 [1.219,2.763] | 1.000 / 1.490 | 0.0350 | 0.661 | 0.117 |
| line0.5_K3_low_total_tight | F3 | 66 | 10 | True | 1.5639 [1.087,2.112] | 1.000 / 1.416 | -0.1165 | 0.847 | 0.000 |
| line0.5_K4_low_total_tight | F1 | 105 | 53 | False | 2.1917 [1.251,3.177] | 1.000 / 1.945 | -0.1541 | 0.643 | 0.000 |
| line0.5_K4_low_total_tight | F2 | 75 | 38 | False | 2.6907 [1.456,4.112] | 1.000 / 1.898 | 0.0658 | 0.512 | 0.122 |
| line0.5_K4_low_total_tight | F3 | 66 | 10 | True | 2.6800 [1.748,3.615] | 1.000 / 1.735 | 0.1568 | 0.544 | 0.257 |

## YES-anchor dilution under H29 no_share cuts (line 0.5)
`no_share` falls from 1.0 (all NO) to 0.667 (K=2 + 1 YES) or 0.75 (K=3 + 1 YES). `anchor conditional lift` is total lift divided by the same-row stack-only lift; >1 means the YES anchor is positively correlated with the NO stack. `H_crit` is the constant-H break-even haircut (alpha=0, taker fee); `alpha_crit` is the correlation-pricing break-even alpha under `H29 cut(M,no_share)`.

| Cell | Fold | n | days | no_share | lift | anchor cond. lift | supermult? | H29 ns overhead exp(.883*no_share) | H29 ns cut med | H_crit | alpha_crit H29ns | ROI H29 ns taker |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| line0.5_K3_OppML_YES_all | F1 | 192 | 96 | 0.750 | 2.5613 | 1.590 | True | 1.939 | 1.543 | 0.548 | 0.460 | 0.2463 |
| line0.5_K3_OppML_YES_all | F2 | 184 | 92 | 0.750 | 2.8016 | 1.417 | True | 1.939 | 1.506 | 0.496 | 0.571 | 0.3901 |
| line0.5_K3_OppML_YES_all | F3 | 192 | 14 | 0.750 | 2.0304 | 1.478 | True | 1.939 | 1.385 | 0.704 | 0.140 | 0.0933 |
| line0.5_K3_OppML_YES_road_underdog | F1 | 59 | 59 | 0.750 | 1.5652 | 1.322 | True | 1.939 | 1.388 | 0.894 | 0.000 | -0.1556 |
| line0.5_K3_OppML_YES_road_underdog | F2 | 60 | 60 | 0.750 | 2.3695 | 1.233 | True | 1.939 | 1.414 | 0.567 | 0.644 | 0.2930 |
| line0.5_K3_OppML_YES_road_underdog | F3 | 67 | 14 | 0.750 | 2.3921 | 1.449 | True | 1.939 | 1.278 | 0.580 | 0.675 | 0.3968 |
| line0.5_K3_OppML_YES_low_total | F1 | 106 | 53 | 0.750 | 2.5741 | 1.545 | True | 1.939 | 1.543 | 0.540 | 0.483 | 0.2493 |
| line0.5_K3_OppML_YES_low_total | F2 | 76 | 38 | 0.750 | 2.8168 | 1.429 | True | 1.939 | 1.454 | 0.492 | 0.612 | 0.4246 |
| line0.5_K3_OppML_YES_low_total | F3 | 66 | 10 | 0.750 | 2.7803 | 1.778 | True | 1.939 | 1.371 | 0.503 | 0.632 | 0.4959 |
| line0.5_K3_OppML_YES_low_total_tight | F1 | 106 | 53 | 0.750 | 2.5741 | 1.545 | True | 1.939 | 1.543 | 0.540 | 1.500 | 0.2493 |
| line0.5_K3_OppML_YES_low_total_tight | F2 | 76 | 38 | 0.750 | 2.8168 | 1.429 | True | 1.939 | 1.454 | 0.492 | 0.623 | 0.4246 |
| line0.5_K3_OppML_YES_low_total_tight | F3 | 66 | 10 | 0.750 | 2.7803 | 1.778 | True | 1.939 | 1.371 | 0.503 | 0.628 | 0.4959 |
| line0.5_K2_OppML_YES_all | F1 | 576 | 96 | 0.667 | 1.7360 | 1.424 | True | 1.802 | 1.168 | 0.746 | 0.484 | 0.1785 |
| line0.5_K2_OppML_YES_all | F2 | 552 | 92 | 0.667 | 1.8095 | 1.347 | True | 1.802 | 1.145 | 0.711 | 0.565 | 0.2434 |
| line0.5_K2_OppML_YES_all | F3 | 576 | 14 | 0.667 | 1.5384 | 1.356 | True | 1.802 | 1.090 | 0.842 | 0.213 | 0.0961 |
| line0.5_K2_OppML_YES_road_underdog | F1 | 177 | 59 | 0.667 | 1.2956 | 1.208 | True | 1.802 | 1.054 | 0.996 | 0.000 | -0.0560 |
| line0.5_K2_OppML_YES_road_underdog | F2 | 180 | 60 | 0.667 | 1.6282 | 1.243 | True | 1.802 | 1.078 | 0.778 | 0.644 | 0.1902 |
| line0.5_K2_OppML_YES_road_underdog | F3 | 201 | 14 | 0.667 | 1.7752 | 1.425 | True | 1.802 | 1.004 | 0.715 | 0.838 | 0.3311 |
| line0.5_K2_OppML_YES_low_total | F1 | 318 | 53 | 0.667 | 1.7350 | 1.423 | True | 1.802 | 1.171 | 0.743 | 0.567 | 0.1793 |
| line0.5_K2_OppML_YES_low_total | F2 | 228 | 38 | 0.667 | 1.9410 | 1.379 | True | 1.802 | 1.132 | 0.658 | 0.804 | 0.3510 |
| line0.5_K2_OppML_YES_low_total | F3 | 198 | 10 | 0.667 | 1.9059 | 1.532 | True | 1.802 | 1.083 | 0.671 | 0.695 | 0.3645 |
| line0.5_K2_OppML_YES_low_total_tight | F1 | 318 | 53 | 0.667 | 1.7350 | 1.423 | True | 1.802 | 1.171 | 0.743 | 1.201 | 0.1793 |
| line0.5_K2_OppML_YES_low_total_tight | F2 | 228 | 38 | 0.667 | 1.9410 | 1.379 | True | 1.802 | 1.132 | 0.658 | 0.796 | 0.3510 |
| line0.5_K2_OppML_YES_low_total_tight | F3 | 198 | 10 | 0.667 | 1.9059 | 1.532 | True | 1.802 | 1.083 | 0.671 | 0.671 | 0.3645 |
| line0.5_K2_Under_YES_all | F1 | 576 | 96 | 0.667 | 1.4726 | 1.208 | True | 1.802 | 1.161 | 0.872 | 0.021 | 0.0075 |
| line0.5_K2_Under_YES_all | F2 | 552 | 92 | 0.667 | 2.1194 | 1.578 | True | 1.802 | 1.150 | 0.597 | 1.108 | 0.4661 |
| line0.5_K2_Under_YES_all | F3 | 576 | 14 | 0.667 | 1.4013 | 1.235 | True | 1.802 | 1.081 | 0.919 | 0.019 | 0.0082 |
| line0.5_K2_Under_YES_road_underdog | F1 | 177 | 59 | 0.667 | 0.9116 | 0.850 | False | 1.802 | 1.129 | 1.423 | 0.000 | -0.3642 |
| line0.5_K2_Under_YES_road_underdog | F2 | 180 | 60 | 0.667 | 1.9829 | 1.514 | True | 1.802 | 1.131 | 0.637 | 1.500 | 0.4026 |
| line0.5_K2_Under_YES_road_underdog | F3 | 201 | 14 | 0.667 | 1.5182 | 1.219 | True | 1.802 | 1.062 | 0.844 | 0.380 | 0.1060 |
| line0.5_K2_Under_YES_low_total | F1 | 318 | 53 | 0.667 | 1.5147 | 1.242 | True | 1.802 | 1.185 | 0.850 | 0.051 | 0.0214 |
| line0.5_K2_Under_YES_low_total | F2 | 228 | 38 | 0.667 | 2.5146 | 1.787 | True | 1.802 | 1.146 | 0.502 | 1.380 | 0.7301 |
| line0.5_K2_Under_YES_low_total | F3 | 198 | 10 | 0.667 | 1.9964 | 1.605 | True | 1.802 | 1.103 | 0.641 | 0.658 | 0.4133 |
| line0.5_K2_Under_YES_low_total_tight | F1 | 318 | 53 | 0.667 | 1.5147 | 1.242 | True | 1.802 | 1.185 | 0.850 | 0.133 | 0.0214 |
| line0.5_K2_Under_YES_low_total_tight | F2 | 228 | 38 | 0.667 | 2.5146 | 1.787 | True | 1.802 | 1.146 | 0.502 | 1.500 | 0.7301 |
| line0.5_K2_Under_YES_low_total_tight | F3 | 198 | 10 | 0.667 | 1.9964 | 1.605 | True | 1.802 | 1.103 | 0.641 | 0.678 | 0.4133 |

## H29 haircut and correlation-pricing stress summary
For every cell and fold, the JSON stores all 30 pricing configurations = 6 cut models (`H=0.75,0.85,0.90,0.966`, `H29 cut(M)`, `H29 cut(M,no_share)`) x 5 `alpha` values, for taker and maker fees. The table below shows the headline `line0.5_K3_low_total_tight` F1/F2 across constant H and H29 models at alpha=0 and alpha=0.5.

| Cell | Fold | Config | Taker ROI | Maker ROI | H_crit taker CI (gid / date) | alpha_crit H29ns CI (gid / date) |
|---|---|---|---:|---:|---|---|
| line0.5_K3_low_total_tight | F1 | H0.75_a0.00 | -0.0479 | -0.0199 | [0.580,1.193] / [0.574,1.215] | [0.000,0.866] / [0.000,0.933] |
| line0.5_K3_low_total_tight | F1 | H0.85_a0.00 | 0.0763 | 0.1038 | [0.580,1.193] / [0.574,1.215] | [0.000,0.866] / [0.000,0.933] |
| line0.5_K3_low_total_tight | F1 | H0.90_a0.00 | 0.1380 | 0.1651 | [0.580,1.193] / [0.574,1.215] | [0.000,0.866] / [0.000,0.933] |
| line0.5_K3_low_total_tight | F1 | H0.966_a0.00 | 0.2233 | 0.2454 | [0.580,1.193] / [0.574,1.215] | [0.000,0.866] / [0.000,0.933] |
| line0.5_K3_low_total_tight | F1 | H29_cut_M_a0.00 | 0.2644 | 0.2866 | [0.580,1.193] / [0.574,1.215] | [0.000,0.866] / [0.000,0.933] |
| line0.5_K3_low_total_tight | F1 | H29_cut_M_no_share_a0.00 | -0.1601 | -0.1309 | [0.580,1.193] / [0.574,1.215] | [0.000,0.866] / [0.000,0.933] |
| line0.5_K3_low_total_tight | F1 | H29_cut_M_no_share_a0.50 | -0.2026 | -0.1741 | [0.580,1.193] / [0.574,1.215] | [0.000,0.866] / [0.000,0.933] |
| line0.5_K3_low_total_tight | F2 | H0.75_a0.00 | 0.1286 | 0.1649 | [0.474,1.048] / [0.467,1.056] | [0.000,1.181] / [0.000,1.170] |
| line0.5_K3_low_total_tight | F2 | H0.85_a0.00 | 0.2739 | 0.3129 | [0.474,1.048] / [0.467,1.056] | [0.000,1.181] / [0.000,1.170] |
| line0.5_K3_low_total_tight | F2 | H0.90_a0.00 | 0.3463 | 0.3862 | [0.474,1.048] / [0.467,1.056] | [0.000,1.181] / [0.000,1.170] |
| line0.5_K3_low_total_tight | F2 | H0.966_a0.00 | 0.4467 | 0.4824 | [0.474,1.048] / [0.467,1.056] | [0.000,1.181] / [0.000,1.170] |
| line0.5_K3_low_total_tight | F2 | H29_cut_M_a0.00 | 0.5000 | 0.5317 | [0.474,1.048] / [0.467,1.056] | [0.000,1.181] / [0.000,1.170] |
| line0.5_K3_low_total_tight | F2 | H29_cut_M_no_share_a0.00 | 0.0350 | 0.0704 | [0.474,1.048] / [0.467,1.056] | [0.000,1.181] / [0.000,1.170] |
| line0.5_K3_low_total_tight | F2 | H29_cut_M_no_share_a0.50 | -0.1060 | -0.0769 | [0.474,1.048] / [0.467,1.056] | [0.000,1.181] / [0.000,1.170] |
| line0.5_K3_OppML_YES_low_total_tight | F1 | H0.75_a0.00 | 0.3645 | 0.3766 | [0.384,0.905] / [0.379,0.924] | [0.000,1.449] / [0.000,1.458] |
| line0.5_K3_OppML_YES_low_total_tight | F1 | H0.85_a0.00 | 0.5355 | 0.5425 | [0.384,0.905] / [0.379,0.924] | [0.000,1.449] / [0.000,1.458] |
| line0.5_K3_OppML_YES_low_total_tight | F1 | H0.90_a0.00 | 0.6194 | 0.6241 | [0.384,0.905] / [0.379,0.924] | [0.000,1.449] / [0.000,1.458] |
| line0.5_K3_OppML_YES_low_total_tight | F1 | H0.966_a0.00 | 0.7286 | 0.7303 | [0.384,0.905] / [0.379,0.924] | [0.000,1.449] / [0.000,1.458] |
| line0.5_K3_OppML_YES_low_total_tight | F1 | H29_cut_M_a0.00 | 0.7811 | 0.7829 | [0.384,0.905] / [0.379,0.924] | [0.000,1.449] / [0.000,1.458] |
| line0.5_K3_OppML_YES_low_total_tight | F1 | H29_cut_M_no_share_a0.00 | 0.2493 | 0.2586 | [0.384,0.905] / [0.379,0.924] | [0.000,1.449] / [0.000,1.458] |
| line0.5_K3_OppML_YES_low_total_tight | F1 | H29_cut_M_no_share_a0.50 | 0.1882 | 0.1982 | [0.384,0.905] / [0.379,0.924] | [0.000,1.449] / [0.000,1.458] |
| line0.5_K3_OppML_YES_low_total_tight | F2 | H0.75_a0.00 | 0.5102 | 0.5255 | [0.343,0.768] / [0.342,0.784] | [0.000,1.178] / [0.000,1.227] |
| line0.5_K3_OppML_YES_low_total_tight | F2 | H0.85_a0.00 | 0.6997 | 0.7113 | [0.343,0.768] / [0.342,0.784] | [0.000,1.178] / [0.000,1.227] |
| line0.5_K3_OppML_YES_low_total_tight | F2 | H0.90_a0.00 | 0.7941 | 0.8028 | [0.343,0.768] / [0.342,0.784] | [0.000,1.178] / [0.000,1.227] |
| line0.5_K3_OppML_YES_low_total_tight | F2 | H0.966_a0.00 | 0.9147 | 0.9221 | [0.343,0.768] / [0.342,0.784] | [0.000,1.178] / [0.000,1.227] |
| line0.5_K3_OppML_YES_low_total_tight | F2 | H29_cut_M_a0.00 | 0.9776 | 0.9829 | [0.343,0.768] / [0.342,0.784] | [0.000,1.178] / [0.000,1.227] |
| line0.5_K3_OppML_YES_low_total_tight | F2 | H29_cut_M_no_share_a0.00 | 0.4246 | 0.4355 | [0.343,0.768] / [0.342,0.784] | [0.000,1.178] / [0.000,1.227] |
| line0.5_K3_OppML_YES_low_total_tight | F2 | H29_cut_M_no_share_a0.50 | 0.0712 | 0.1002 | [0.343,0.768] / [0.342,0.784] | [0.000,1.178] / [0.000,1.227] |
| line0.5_K2_OppML_YES_low_total_tight | F1 | H0.75_a0.00 | 0.0097 | 0.0373 | [0.580,0.989] / [0.587,0.985] | [0.000,1.454] / [0.000,1.457] |
| line0.5_K2_OppML_YES_low_total_tight | F1 | H0.85_a0.00 | 0.1403 | 0.1681 | [0.580,0.989] / [0.587,0.985] | [0.000,1.454] / [0.000,1.457] |
| line0.5_K2_OppML_YES_low_total_tight | F1 | H0.90_a0.00 | 0.2062 | 0.2329 | [0.580,0.989] / [0.587,0.985] | [0.000,1.454] / [0.000,1.457] |
| line0.5_K2_OppML_YES_low_total_tight | F1 | H0.966_a0.00 | 0.2922 | 0.3179 | [0.580,0.989] / [0.587,0.985] | [0.000,1.454] / [0.000,1.457] |
| line0.5_K2_OppML_YES_low_total_tight | F1 | H29_cut_M_a0.00 | 0.3363 | 0.3613 | [0.580,0.989] / [0.587,0.985] | [0.000,1.454] / [0.000,1.457] |
| line0.5_K2_OppML_YES_low_total_tight | F1 | H29_cut_M_no_share_a0.00 | 0.1793 | 0.2063 | [0.580,0.989] / [0.587,0.985] | [0.000,1.454] / [0.000,1.457] |
| line0.5_K2_OppML_YES_low_total_tight | F1 | H29_cut_M_no_share_a0.50 | 0.1025 | 0.1318 | [0.580,0.989] / [0.587,0.985] | [0.000,1.454] / [0.000,1.457] |
| line0.5_K2_OppML_YES_low_total_tight | F2 | H0.75_a0.00 | 0.1337 | 0.1686 | [0.524,0.890] / [0.531,0.879] | [0.166,1.305] / [0.081,1.259] |
| line0.5_K2_OppML_YES_low_total_tight | F2 | H0.85_a0.00 | 0.2796 | 0.3166 | [0.524,0.890] / [0.531,0.879] | [0.166,1.305] / [0.081,1.259] |
| line0.5_K2_OppML_YES_low_total_tight | F2 | H0.90_a0.00 | 0.3545 | 0.3900 | [0.524,0.890] / [0.531,0.879] | [0.166,1.305] / [0.081,1.259] |
| line0.5_K2_OppML_YES_low_total_tight | F2 | H0.966_a0.00 | 0.4495 | 0.4862 | [0.524,0.890] / [0.531,0.879] | [0.166,1.305] / [0.081,1.259] |
| line0.5_K2_OppML_YES_low_total_tight | F2 | H29_cut_M_a0.00 | 0.4997 | 0.5354 | [0.524,0.890] / [0.531,0.879] | [0.166,1.305] / [0.081,1.259] |
| line0.5_K2_OppML_YES_low_total_tight | F2 | H29_cut_M_no_share_a0.00 | 0.3510 | 0.3892 | [0.524,0.890] / [0.531,0.879] | [0.166,1.305] / [0.081,1.259] |
| line0.5_K2_OppML_YES_low_total_tight | F2 | H29_cut_M_no_share_a0.50 | 0.1256 | 0.1620 | [0.524,0.890] / [0.531,0.879] | [0.166,1.305] / [0.081,1.259] |
| line0.5_K2_Under_YES_low_total_tight | F1 | H0.75_a0.00 | -0.1146 | -0.0909 | [0.601,1.391] / [0.617,1.346] | [0.000,1.405] / [0.000,1.409] |
| line0.5_K2_Under_YES_low_total_tight | F1 | H0.85_a0.00 | 0.0003 | 0.0236 | [0.601,1.391] / [0.617,1.346] | [0.000,1.405] / [0.000,1.409] |
| line0.5_K2_Under_YES_low_total_tight | F1 | H0.90_a0.00 | 0.0595 | 0.0802 | [0.601,1.391] / [0.617,1.346] | [0.000,1.405] / [0.000,1.409] |
| line0.5_K2_Under_YES_low_total_tight | F1 | H0.966_a0.00 | 0.1341 | 0.1544 | [0.601,1.391] / [0.617,1.346] | [0.000,1.405] / [0.000,1.409] |
| line0.5_K2_Under_YES_low_total_tight | F1 | H29_cut_M_a0.00 | 0.1740 | 0.1924 | [0.601,1.391] / [0.617,1.346] | [0.000,1.405] / [0.000,1.409] |
| line0.5_K2_Under_YES_low_total_tight | F1 | H29_cut_M_no_share_a0.00 | 0.0214 | 0.0429 | [0.601,1.391] / [0.617,1.346] | [0.000,1.405] / [0.000,1.409] |
| line0.5_K2_Under_YES_low_total_tight | F1 | H29_cut_M_no_share_a0.50 | -0.0553 | -0.0314 | [0.601,1.391] / [0.617,1.346] | [0.000,1.405] / [0.000,1.409] |
| line0.5_K2_Under_YES_low_total_tight | F2 | H0.75_a0.00 | 0.4723 | 0.5163 | [0.376,0.726] / [0.376,0.726] | [0.175,1.484] / [0.173,1.492] |
| line0.5_K2_Under_YES_low_total_tight | F2 | H0.85_a0.00 | 0.6622 | 0.7079 | [0.376,0.726] / [0.376,0.726] | [0.175,1.484] / [0.173,1.492] |
| line0.5_K2_Under_YES_low_total_tight | F2 | H0.90_a0.00 | 0.7607 | 0.8028 | [0.376,0.726] / [0.376,0.726] | [0.175,1.484] / [0.173,1.492] |
| line0.5_K2_Under_YES_low_total_tight | F2 | H0.966_a0.00 | 0.8883 | 0.9271 | [0.376,0.726] / [0.376,0.726] | [0.175,1.484] / [0.173,1.492] |
| line0.5_K2_Under_YES_low_total_tight | F2 | H29_cut_M_a0.00 | 0.9545 | 0.9908 | [0.376,0.726] / [0.376,0.726] | [0.175,1.484] / [0.173,1.492] |
| line0.5_K2_Under_YES_low_total_tight | F2 | H29_cut_M_no_share_a0.00 | 0.7301 | 0.7770 | [0.376,0.726] / [0.376,0.726] | [0.175,1.484] / [0.173,1.492] |
| line0.5_K2_Under_YES_low_total_tight | F2 | H29_cut_M_no_share_a0.50 | 0.5062 | 0.5556 | [0.376,0.726] / [0.376,0.726] | [0.175,1.484] / [0.173,1.492] |

## Cross-game stacking, sub-25x cap, East/West rollover, and pure orderbook singles
Primary architecture cells: `line0.5_K3_low_total_tight` and `line0.5_K3_all`. All combo tickets are priced at `H29 cut(M,no_share=1)` alpha=0, taker fee. Pure singles pay the book NO ask with zero RFQ cut. Compounding uses discrete $1 integer contracts over 5000 date-block paths, B0 in {$10,$50,$250}.

| Cell | Fold | Architecture | n tickets | days | TOO SHORT | ticket ROI | B0=$10 median / ruin | B0=$50 median / ruin | B0=$250 median / ruin |
|---|---|---|---:|---:|---|---:|---|---|---|
| line0.5_K3_low_total_tight | F1 | C1 | 53 | 53 | False | -0.4636 | 0.09 / 1.000 | 0.12 / 1.000 | 0.08 / 1.000 |
| line0.5_K3_low_total_tight | F1 | C2_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F1 | C2_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F1 | C3_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F1 | C3_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F1 | EastWest_rollover_2stage | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F1 | pure_singles_NO (leg-level, zero RFQ) | 318 legs | 53 | False | -0.0410 | n/a | n/a | n/a |
| line0.5_K3_low_total_tight | F2 | C1 | 38 | 38 | False | 0.0498 | 0.03 / 0.998 | 0.11 / 1.000 | 0.11 / 0.999 |
| line0.5_K3_low_total_tight | F2 | C2_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F2 | C2_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F2 | C3_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F2 | C3_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F2 | EastWest_rollover_2stage | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F2 | pure_singles_NO (leg-level, zero RFQ) | 228 legs | 38 | False | 0.0138 | n/a | n/a | n/a |
| line0.5_K3_low_total_tight | F3 | C1 | 10 | 10 | True | -0.5446 | 0.34 / 1.000 | 0.23 / 1.000 | 0.19 / 1.000 |
| line0.5_K3_low_total_tight | F3 | C2_uncapped | 8 | 8 | True | -1.0000 | 0.05 / 1.000 | 0.09 / 1.000 | 0.04 / 1.000 |
| line0.5_K3_low_total_tight | F3 | C2_cap25 | 8 | 8 | True | -1.0000 | 0.05 / 1.000 | 0.09 / 1.000 | 0.04 / 1.000 |
| line0.5_K3_low_total_tight | F3 | C3_uncapped | 7 | 7 | True | -1.0000 | 0.01 / 1.000 | 0.01 / 1.000 | 0.04 / 1.000 |
| line0.5_K3_low_total_tight | F3 | C3_cap25 | 1 | 1 | True | -1.0000 | 0.01 / 0.657 | 0.04 / 0.640 | 0.08 / 0.642 |
| line0.5_K3_low_total_tight | F3 | EastWest_rollover_2stage | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_low_total_tight | F3 | pure_singles_NO (leg-level, zero RFQ) | 198 legs | 10 | True | -0.0327 | n/a | n/a | n/a |
| line0.5_K3_all | F1 | C1 | 96 | 96 | False | -0.4122 | 0.04 / 1.000 | 0.01 / 1.000 | 0.09 / 1.000 |
| line0.5_K3_all | F1 | C2_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F1 | C2_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F1 | C3_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F1 | C3_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F1 | EastWest_rollover_2stage | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F1 | pure_singles_NO (leg-level, zero RFQ) | 576 legs | 96 | False | -0.0656 | n/a | n/a | n/a |
| line0.5_K3_all | F2 | C1 | 92 | 92 | False | -0.0587 | 0.05 / 1.000 | 0.06 / 1.000 | 0.10 / 1.000 |
| line0.5_K3_all | F2 | C2_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F2 | C2_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F2 | C3_uncapped | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F2 | C3_cap25 | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F2 | EastWest_rollover_2stage | 0 | 0 | True | NA | 10.00 / 0.000 | 50.00 / 0.000 | 250.00 / 0.000 |
| line0.5_K3_all | F2 | pure_singles_NO (leg-level, zero RFQ) | 552 legs | 92 | False | -0.0297 | n/a | n/a | n/a |
| line0.5_K3_all | F3 | C1 | 14 | 14 | False | -0.1854 | 0.09 / 1.000 | 0.11 / 1.000 | 0.11 / 0.998 |
| line0.5_K3_all | F3 | C2_uncapped | 14 | 14 | False | -0.6519 | 0.05 / 1.000 | 0.01 / 1.000 | 0.01 / 1.000 |
| line0.5_K3_all | F3 | C2_cap25 | 13 | 13 | True | -0.6408 | 0.05 / 1.000 | 0.09 / 1.000 | 0.01 / 1.000 |
| line0.5_K3_all | F3 | C3_uncapped | 11 | 11 | True | -1.0000 | 0.04 / 1.000 | 0.04 / 1.000 | 0.03 / 1.000 |
| line0.5_K3_all | F3 | C3_cap25 | 4 | 4 | True | -1.0000 | 0.13 / 0.992 | 0.09 / 0.992 | 0.02 / 0.992 |
| line0.5_K3_all | F3 | EastWest_rollover_2stage | 6 | 6 | True | -0.1156 | 0.14 / 0.998 | 0.28 / 0.997 | 0.03 / 0.999 |
| line0.5_K3_all | F3 | pure_singles_NO (leg-level, zero RFQ) | 576 legs | 14 | False | -0.0633 | n/a | n/a | n/a |

## Interpretation and direct answers
- **Does YES-anchor dilution slash the H29 no_share penalty?** It reduces the explicit `exp(0.883*no_share)` overhead from ~2.42x at no_share=1.0 to ~1.80x at 0.667 or ~1.94x at 0.75. But the anchor also lowers the ticket probability and raises the posted multiple M, which increases the `M^0.314` cut. The net effect must be read from the H29 no_share ROI and `alpha_crit` columns, not from the no_share coefficient alone.
- **Does the YES anchor preserve positive correlation?** The `anchor conditional lift` column measures whether the anchor is positively correlated with the stack beyond the product of marginals. Values near 1 mean no extra correlation; values below 1 mean the anchor dilutes the stack's co-movement.
- **Sub-25x stacking vs rollover:** Cross-game C=2/C=3 stacking and same-night East->West rollover have **zero eligible dates in F1/F2** because the verified contract panel has one game per date. F3 has multiple games per date but only 14 contract dates; the `low_total_tight` stacking cells and every rollover cell are `TOO SHORT`. The only full-14-date stacking slice is `line0.5_K3_all` F3 C2_uncapped (n=14), still a single early-season slice; rollover there is eligible on only 6 dates (`TOO SHORT`). None of this supports a deployable conclusion.
- **Pure orderbook singles (zero RFQ cut):** leg-level NO singles avoid the RFQ cut entirely, but they also lose the same-team points-NO joint correlation and pay the book ask on every leg. The architecture table gives the direct ROI comparison on the same test rows.

## Verdict and confidence
- **Verdict: DEPLOYABLE FIX**.
- **High confidence:** the historical contract panel has one game per date in F1/F2, so same-date stacking and East/West rollover are unavailable there; the H29 no_share dilution arithmetic is exact; full-family BH q<=0.05 = 480 tests, while Holm p<=0.05 = 0 and no cell passes the ROI edge gate.
- **Moderate confidence:** the historical proxy lifts and ROIs are directionally reproducible from FBQ-320, but they rely on reciprocal book asks and closing anchor odds, not live Kalshi RFQ asks.
- **Low / unknown confidence:** any live executable RFQ edge. F3 is too short, no live combo asks are used, Holm p<=0.05 is 0 across the full grid, and the bootstrap p-value resolution (B=1000, minimum p=1/1001) is coarse relative to the full-family BH correction.

## Limitations
- Player NO asks are reciprocal historical sportsbook decimals (same proxy as FBQ-320), not executable Kalshi RFQ combo asks.
- Anchor markets (opponent ML YES, game Under YES) use actual closing book decimals from `games_analysis.pkl`, but these are still closing book prices, not live Kalshi RFQ quotes.
- Historical contract coverage is one game per date in F1/F2; full-slate stacking and rollover can only be evaluated on the early F3 slice.
- The H29 surface used here applies the SLQ-028 reduced `cut(M)` power law plus the full-model no_share coefficient, not the collinear 8-predictor H_M2_full equation.
- No raw prediction dumps are retained; only this report, JSON, and script are written.

Artifacts: `slq030_fbq320_nhl_points_no_shutout_stacks_architecture_yes_anchor_rollover.json`, `slq030_fbq320_nhl_points_no_shutout_stacks_architecture_yes_anchor_rollover.md`, and `slq030_fbq320_nhl_points_no_shutout_stacks_architecture_yes_anchor_rollover.py`.
