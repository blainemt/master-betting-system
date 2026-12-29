# FBQ-370 - Within-Game Correlated Tail-Failure Copula & Cluster-Exposure Penalty

Pillar: correlations | Priority: P1 | Parent studies: FBQ-354, FBQ-342, FBQ-335

## Verdict

- EDGE: **NO-EDGE**
- DEPLOYABLE_FIX: **NOT-DEPLOYABLE**
- Tail dependence present (robust): False (families with lambda_U>0.05: 2, mean empirical both-miss lift: 0.944)
- Calibration improved (positive, qBH<0.05): False
- Naive mean over-confidence (pred-real): -0.0163 (negative = naive under-states hit rate)
- Gumbel mean pred/real for K>=4: 2.397 (>1 = over-optimistic)
- Concentration risk control recommended (descriptive): True
- Multiplicity family size 90, significant at qBH<0.05: 7 (positive-direction: 0, negative-direction: 7)

## Data

- Legs used: 196754 (NBA/NHL/NFL, Nov 28-29 excluded); forward legs: 5717
- Seasons: {'2024-25': 66748, '2023-24': 65158, '2025-26': 64848}; dates 2023-09-07 .. 2026-04-16
- Within-game NO pairs: 822885 over 2132 games; forward pairs 26810

## Copula parameters (continuous z, per sport x same-team)

| stratum | n_pairs | rho_Gauss | nu_t | rho_t | lambdaU_t | theta_Gumbel | lambdaU_Gumbel | theta_Clayton |
|---|---|---|---|---|---|---|---|---|
| NBA/opp | 30000 | -0.000 | 112.228 | -0.000 | 0.000 | 1.228 | 0.242 | 0.001 |
| NBA/same | 30000 | 0.052 | 62.125 | 0.052 | 0.000 | 1.257 | 0.265 | 0.040 |

## Empirical simultaneous NO-miss lift (observed / independent)

| sport | n | P(both miss) | expected | miss lift | P(both win) | expected | win lift |
|---|---|---|---|---|---|---|---|
| NBA | 510159 | 0.2282 | 0.2440 | 0.935 | 0.2753 | 0.2561 | 1.075 |
| NFL | 201030 | 0.2411 | 0.2463 | 0.979 | 0.2657 | 0.2537 | 1.047 |
| NHL | 111696 | 0.2127 | 0.2313 | 0.920 | 0.2998 | 0.2700 | 1.111 |

### Both-miss lift by miss-probability quintile (1 = lowest independent miss prob)

| sport | quintile | n | observed | expected | lift |
|---|---|---|---|---|---|
| NBA | 0 | 102032 | 0.1666 | 0.1831 | 0.910 |
| NBA | 1 | 102032 | 0.2020 | 0.2214 | 0.912 |
| NBA | 2 | 102031 | 0.2286 | 0.2438 | 0.938 |
| NBA | 3 | 102032 | 0.2516 | 0.2659 | 0.946 |
| NBA | 4 | 102032 | 0.2921 | 0.3057 | 0.956 |
| NFL | 0 | 40206 | 0.1915 | 0.1988 | 0.963 |
| NFL | 1 | 40263 | 0.2238 | 0.2360 | 0.948 |
| NFL | 2 | 40153 | 0.2353 | 0.2493 | 0.944 |
| NFL | 3 | 40255 | 0.2622 | 0.2576 | 1.018 |
| NFL | 4 | 40153 | 0.2928 | 0.2900 | 1.009 |
| NHL | 0 | 22340 | 0.1155 | 0.1294 | 0.893 |
| NHL | 1 | 22339 | 0.1773 | 0.1979 | 0.896 |
| NHL | 2 | 22341 | 0.2193 | 0.2319 | 0.946 |
| NHL | 3 | 22337 | 0.2562 | 0.2685 | 0.954 |
| NHL | 4 | 22339 | 0.2952 | 0.3289 | 0.898 |

## Ticket calibration (Brier; lower is better)

```
model         clayton  gaussian  gumbel   naive  student_t
fold sport K                                              
F1   NBA   2   0.1966    0.1965  0.1973  0.1967     0.1965
           3   0.1188    0.1188  0.1239  0.1188     0.1188
           4   0.0659    0.0659  0.0744  0.0659     0.0659
           6   0.0168    0.0169  0.0274  0.0168     0.0169
     NFL   2   0.1937    0.1937  0.1938  0.1939     0.1938
           3   0.1191    0.1188  0.1194  0.1188     0.1188
           4   0.0722    0.0719  0.0729  0.0720     0.0719
           6   0.0198    0.0195  0.0215  0.0194     0.0195
     NHL   2   0.1996    0.1995  0.1995  0.1999     0.1995
           3   0.1261    0.1259  0.1263  0.1262     0.1259
           4   0.0852    0.0851  0.0854  0.0857     0.0851
           6   0.0298    0.0296  0.0309  0.0297     0.0296
F2   NBA   2   0.1969    0.1968  0.1976  0.1970     0.1968
           3   0.1201    0.1201  0.1249  0.1202     0.1201
           4   0.0732    0.0731  0.0800  0.0733     0.0731
           6   0.0230    0.0230  0.0322  0.0230     0.0230
     NFL   2   0.2025    0.2027  0.2025  0.2034     0.2027
           3   0.1259    0.1258  0.1261  0.1262     0.1257
           4   0.0701    0.0697  0.0709  0.0697     0.0697
           6   0.0273    0.0272  0.0286  0.0273     0.0272
     NHL   2   0.2061    0.2063  0.2061  0.2071     0.2063
           3   0.1420    0.1424  0.1420  0.1437     0.1424
           4   0.0918    0.0920  0.0920  0.0932     0.0920
           6   0.0312    0.0311  0.0323  0.0314     0.0311
F3   NBA   2   0.1924    0.1925  0.1929  0.1924     0.1924
           3   0.2188    0.2189  0.2207  0.2187     0.2189
           4   0.2193    0.2197  0.2228  0.2194     0.2195
     NHL   2   0.1863    0.1863  0.1862  0.1862     0.1865
           3   0.2213    0.2215  0.2212  0.2216     0.2211
           4   0.2379    0.2374  0.2371  0.2377     0.2373
```

Realized vs predicted hit rate (means):
```
model         clayton  gaussian  gumbel   naive  student_t
fold sport K                                              
F1   NBA   2   0.2732    0.2732  0.2732  0.2732     0.2732
           3   0.1392    0.1392  0.1392  0.1392     0.1392
           4   0.0716    0.0716  0.0716  0.0716     0.0716
           6   0.0172    0.0172  0.0172  0.0172     0.0172
     NFL   2   0.2680    0.2680  0.2680  0.2680     0.2680
           3   0.1386    0.1386  0.1386  0.1386     0.1386
           4   0.0782    0.0782  0.0782  0.0782     0.0782
           6   0.0198    0.0198  0.0198  0.0198     0.0198
     NHL   2   0.2784    0.2784  0.2784  0.2784     0.2784
           3   0.1503    0.1503  0.1503  0.1503     0.1503
           4   0.0939    0.0939  0.0939  0.0939     0.0939
           6   0.0305    0.0305  0.0305  0.0305     0.0305
F2   NBA   2   0.2748    0.2748  0.2748  0.2748     0.2748
           3   0.1412    0.1412  0.1412  0.1412     0.1412
           4   0.0800    0.0800  0.0800  0.0800     0.0800
           6   0.0236    0.0236  0.0236  0.0236     0.0236
     NFL   2   0.2854    0.2854  0.2854  0.2854     0.2854
           3   0.1488    0.1488  0.1488  0.1488     0.1488
           4   0.0756    0.0756  0.0756  0.0756     0.0756
           6   0.0280    0.0280  0.0280  0.0280     0.0280
     NHL   2   0.2986    0.2986  0.2986  0.2986     0.2986
           3   0.1755    0.1755  0.1755  0.1755     0.1755
           4   0.1038    0.1038  0.1038  0.1038     0.1038
           6   0.0324    0.0324  0.0324  0.0324     0.0324
F3   NBA   2   0.6927    0.6927  0.6927  0.6927     0.6927
           3   0.5732    0.5732  0.5732  0.5732     0.5732
           4   0.4949    0.4949  0.4949  0.4949     0.4949
     NHL   2   0.7345    0.7345  0.7345  0.7345     0.7345
           3   0.6446    0.6446  0.6446  0.6446     0.6446
           4   0.5581    0.5581  0.5581  0.5581     0.5581
```

Log-loss:
```
model         clayton  gaussian  gumbel   naive  student_t
fold sport K                                              
F1   NBA   2   0.5818    0.5814  0.5833  0.5820     0.5814
           3   0.3991    0.3991  0.4167  0.3993     0.3991
           4   0.2538    0.2544  0.2929  0.2539     0.2543
           6   0.0853    0.0870  0.1612  0.0850     0.0869
     NFL   2   0.5754    0.5754  0.5755  0.5757     0.5754
           3   0.4015    0.4002  0.4027  0.4000     0.4002
           4   0.2752    0.2733  0.2790  0.2741     0.2733
           6   0.1038    0.0996  0.1200  0.0967     0.0996
     NHL   2   0.5879    0.5877  0.5876  0.5889     0.5878
           3   0.4173    0.4166  0.4181  0.4177     0.4166
           4   0.3119    0.3115  0.3126  0.3175     0.3115
           6   0.1387    0.1366  0.1488  0.1409     0.1367
F2   NBA   2   0.5821    0.5818  0.5838  0.5823     0.5818
           3   0.4024    0.4023  0.4190  0.4027     0.4023
           4   0.2760    0.2754  0.3064  0.2768     0.2754
           6   0.1102    0.1101  0.1737  0.1110     0.1101
     NFL   2   0.5943    0.5948  0.5944  0.5966     0.5948
           3   0.4176    0.4171  0.4185  0.4187     0.4170
           4   0.2691    0.2668  0.2735  0.2664     0.2668
           6   0.1293    0.1270  0.1418  0.1298     0.1270
     NHL   2   0.6023    0.6028  0.6022  0.6051     0.6028
           3   0.4550    0.4563  0.4553  0.4615     0.4564
           4   0.3266    0.3276  0.3280  0.3350     0.3276
           6   0.1414    0.1398  0.1522  0.1441     0.1398
F3   NBA   2   0.5656    0.5661  0.5663  0.5656     0.5655
           3   0.6257    0.6263  0.6294  0.6257     0.6261
           4   0.6294    0.6304  0.6363  0.6297     0.6298
     NHL   2   0.5564    0.5567  0.5563  0.5563     0.5572
           3   0.6338    0.6343  0.6336  0.6345     0.6335
           4   0.6688    0.6676  0.6670  0.6684     0.6676
```

## Constructor ROI (post-fee, selected positive-EV tickets)

```
strategy      gumbel  student_t  student_t_pen
fold sport K                                  
F1   NBA   2 -0.0383        NaN            NaN
           3 -0.3654        NaN            NaN
           4 -0.3380        NaN            NaN
           6 -0.1665        NaN            NaN
     NFL   3 -0.1025        NaN            NaN
           4 -0.4268        NaN            NaN
           6 -0.1127    -1.0000        -1.0000
     NHL   3 -0.0917        NaN            NaN
           4  0.4942        NaN            NaN
           6 -0.2438        NaN            NaN
F2   NBA   2 -0.2276        NaN            NaN
           3 -0.2353        NaN            NaN
           4  0.1091        NaN            NaN
           6  0.6997        NaN            NaN
     NFL   3 -0.4260        NaN            NaN
           4 -0.2479        NaN            NaN
           6 -0.3233    -1.0000        -1.0000
     NHL   3 -0.0925        NaN            NaN
           4 -0.0539    -0.5519        -0.5519
           6 -0.3089    -1.0000        -1.0000
F3   NBA   2 -0.0797        NaN            NaN
           3  0.0174    -1.0000        -1.0000
           4 -0.1285     1.8615         1.8615
     NHL   3 -0.0552     0.0521         0.0521
           4  0.0180     0.0752         0.0752
```

Worst-decile drawdown (sum of worst 10% per-ticket returns):
```
strategy      gumbel  student_t  student_t_pen
fold sport K                                  
F1   NBA   2   -25.0        NaN            NaN
           3   -25.0        NaN            NaN
           4   -25.0        NaN            NaN
           6   -25.0        NaN            NaN
     NFL   3   -25.0        NaN            NaN
           4   -25.0        NaN            NaN
           6   -25.0       -1.0           -1.0
     NHL   3   -25.0        NaN            NaN
           4   -25.0        NaN            NaN
           6   -25.0        NaN            NaN
F2   NBA   2   -25.0        NaN            NaN
           3   -25.0        NaN            NaN
           4   -25.0        NaN            NaN
           6   -25.0        NaN            NaN
     NFL   3   -25.0        NaN            NaN
           4   -25.0        NaN            NaN
           6   -25.0       -1.0           -1.0
     NHL   3   -25.0        NaN            NaN
           4   -25.0       -9.0           -9.0
           6   -25.0       -1.0           -1.0
F3   NBA   2   -25.0        NaN            NaN
           3   -25.0       -1.0           -1.0
           4   -25.0       -1.0           -1.0
     NHL   3   -22.0      -14.0          -14.0
           4   -25.0      -25.0          -25.0
```

## Descriptive audit - data/real_kalshi_combos.jsonl (read-only)

- n_records: 1679
- n_with_won: 642
- won_true: 19
- n_with_pnl: 626
- mean_pnl: -1.8453201277955271
- n_with_n_legs: 1037
- mean_n_legs: 34.53519768563163
- n_with_game_counts: 5
- mean_max_legs_single_game: 9.6
- max_legs_single_game: 15
- n_tickets_missed_legs_parsed: 224
- mean_n_missed: 4.540178571428571
- frac_losers_with_2plus_same_game_misses: 0.4732142857142857
- frac_losers_with_3plus_same_game_misses: 0.19196428571428573

## Interpretation

- Within-game residual correlation is small and positive for same-team NBA legs (Gaussian rho ~0.05) and ~0 across teams; Student-t MLE drives nu to the Gaussian limit, so t-copula tail dependence is ~0, while the Gumbel family implies moderate upper-tail dependence. Evidence is model-dependent, not robust.
- Because NO legs at the main line sit near p~0.5, positive dependence raises BOTH the all-win and all-miss probabilities relative to independent multiplication. Naive products therefore under-state the hit rate at K=2-3 (negative over-confidence) and match it at K=6; they are not systematically over-optimistic for same-game NO tickets in this pool.
- Equicorrelated Gaussian/t pricing is closer at K=2-3 but over-predicts at K=4-6; Gumbel over-predicts badly at K>=4 (Archimedean tail inflation in high dimension). No copula dominates naive across K.
- The real Kalshi ledger shows heavy same-game concentration (multi-leg misses in one game, game_counts up to double digits), which justifies a soft cluster-exposure penalty as risk control even though it is not a validated mean-EV edge.

## Limitations

- Exchangeable/equicorrelation copula approximation for K>2 tickets; pair-specific rho only summarised.
- Binary pair pseudo-replication inflates nominal n; cluster bootstrap used for CIs.
- Thin-book (nbooks) stratification is NBA-only (only fs_nba_base exposes nbooks_all).
- Continuous copula fits are NBA-only: fs_parlay_legs lacks f_mean/f_sd for NHL/NFL rows, so those sports rely on the binary joint-miss analysis.
- Realized ticket outcome is the product of leg hits; void/push handling is not modelled here.
- Fee model is the Kalshi taker schedule with a maker stress variant.
