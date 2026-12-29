# FBQ-359: NBA b2b_0day Fatigue, Road-Travel & Altitude Regime Under Real Kalshi Ask-Gap Stress

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, STRESS_ROBUST=False)
- **Timestamp:** 2026-12-23T20:03:58.554333+00:00
- **Seeds:** seed=20261223, bootstrap B=1000
- **Data:** read-only parquets fs_parlay_legs/fs_parlay_forward_legs/fs_nba_base; read-only odds_hist URI; F1/F2 walk-forward, Nov 28-29 excluded, zero gid/date overlap; B=1000 date+gid clustered bootstrap; exact Kalshi taker/maker fees; full-family BH+Holm.

## 1. Regime universe and stratification

- Regime universe: `b2b_0day | three_in_four | road_b2B | altitude_visitor==1`.
- Strata: side (YES/NO), stat (PTS/3PM/REB/AST), b2b (road_b2B/home_b2B/not_b2B), min group (hi_min min>=32 / lo_min), opp rest group (opp_rested_not_b2b / opp_rested_alsob2b / opp_not_rested_not_b2b / opp_not_rested_alsob2b).
- Real Kalshi gap stress: ask := fair + gap at gap in {0c, 2.0c, 3.40c, 3.68c, 4.01c}; mode=replace keeps the historical trade set, add_extra recomputes it.

## 2. F1/F2 cell results (historical consensus asks, taker + maker stress)

### F1

| cell | n_opp | n_traded | ROI | CI date | CI gid | BH q date/gid |
|---|---|---|---|---|---|---|
| F1|NO|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 43 | 7 | -56.10% | [-1.0000, -0.0382] | [-1.0000, +0.0460] | 1/1 |
| F1|NO|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 50 | 3 | +8.09% | [-1.0000, +0.6547] | [-1.0000, +0.6547] | 0.7001/0.7007 |
| F1|NO|3PM|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|3PM|home_b2b|hi_min|opp_rested_not_b2b | 21 | 6 | +1.92% | [-0.6162, +0.5201] | [-0.6162, +0.5201] | 0.9535/0.961 |
| F1|NO|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 55 | 3 | +3.06% | [-1.0000, +0.6410] | [-1.0000, +0.6410] | 0.6998/0.6935 |
| F1|NO|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 101 | 7 | +31.71% | [-0.3658, +0.5758] | [-0.3685, +0.5758] | 0.521/0.4947 |
| F1|NO|3PM|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|3PM|home_b2b|lo_min|opp_rested_not_b2b | 27 | 0 | NA | NA | NA | NA/NA |
| F1|NO|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 45 | 5 | -37.63% | [-1.0000, +0.2621] | [-1.0000, +0.2680] | 1/1 |
| F1|NO|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 172 | 27 | -9.53% | [-0.3509, +0.1599] | [-0.3242, +0.1951] | 1/1 |
| F1|NO|3PM|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|3PM|not_b2b|hi_min|opp_rested_not_b2b | 21 | 3 | +54.61% | [+0.4988, +0.5996] | [+0.4988, +0.5996] | 0.004665/0.004665 |
| F1|NO|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 81 | 4 | -22.51% | [-1.0000, +0.6105] | [-1.0000, +0.5633] | 1/1 |
| F1|NO|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 219 | 21 | +11.33% | [-0.1877, +0.3925] | [-0.1560, +0.3818] | 0.6182/0.5876 |
| F1|NO|3PM|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|3PM|not_b2b|lo_min|opp_rested_not_b2b | 43 | 4 | +20.03% | [-0.5937, +0.6696] | [-0.5937, +0.6687] | 0.7001/0.7001 |
| F1|NO|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 33 | 2 | -20.91% | [-1.0000, +0.5877] | [-1.0000, +0.5877] | 1/1 |
| F1|NO|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 89 | 7 | -9.40% | [-0.6005, +0.3514] | [-0.5447, +0.3514] | 1/1 |
| F1|NO|3PM|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|3PM|road_b2b|hi_min|opp_rested_not_b2b | 14 | 2 | +51.93% | [+0.4487, +0.5972] | [+0.4487, +0.5972] | 0.004665/0.004665 |
| F1|NO|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 54 | 2 | -18.97% | [-1.0000, +0.5615] | [-1.0000, +0.5615] | 1/1 |
| F1|NO|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 126 | 10 | +25.01% | [-0.1107, +0.5399] | [-0.1170, +0.5482] | 0.2966/0.2901 |
| F1|NO|3PM|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|3PM|road_b2b|lo_min|opp_rested_not_b2b | 21 | 4 | +54.28% | [+0.3670, +0.6156] | [+0.3670, +0.6156] | 0.004665/0.004665 |
| F1|NO|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 34 | 3 | +60.85% | [+0.5562, +0.6905] | [+0.5562, +0.6905] | 0.004665/0.004665 |
| F1|NO|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 45 | 7 | +40.00% | [-0.1633, +0.6719] | [-0.1610, +0.6616] | 0.2474/0.2198 |
| F1|NO|AST|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|AST|home_b2b|hi_min|opp_rested_not_b2b | 19 | 5 | -33.31% | [-1.0000, -0.1695] | [-1.0000, -0.1695] | 1/1 |
| F1|NO|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 61 | 5 | +25.69% | [-0.6115, +0.6374] | [-0.6115, +0.6374] | 0.6935/0.6963 |
| F1|NO|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 82 | 10 | +15.01% | [-0.4563, +0.5117] | [-0.2863, +0.5908] | 0.8124/0.7061 |
| F1|NO|AST|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|AST|home_b2b|lo_min|opp_rested_not_b2b | 22 | 2 | +60.55% | [+0.6025, +0.6085] | [+0.6025, +0.6085] | 0.004665/0.004665 |
| F1|NO|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 35 | 5 | -35.12% | [-1.0000, +0.6969] | [-1.0000, +0.6964] | 1/1 |
| F1|NO|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 165 | 39 | -7.97% | [-0.3410, +0.1780] | [-0.3785, +0.1711] | 1/1 |
| F1|NO|AST|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|AST|not_b2b|hi_min|opp_rested_not_b2b | 18 | 3 | -47.06% | [-1.0000, +0.6511] | [-1.0000, +0.6511] | 1/1 |
| F1|NO|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 81 | 10 | +15.10% | [-0.3944, +0.6393] | [-0.3327, +0.5899] | 0.7533/0.7616 |
| F1|NO|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 194 | 19 | +37.83% | [+0.0249, +0.6532] | [+0.0082, +0.6533] | 0.0713/0.08668 |
| F1|NO|AST|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|AST|not_b2b|lo_min|opp_rested_not_b2b | 43 | 3 | +68.08% | [+0.6029, +0.8618] | [+0.6029, +0.8618] | 0.004665/0.004665 |
| F1|NO|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 36 | 7 | -7.34% | [-0.7338, +0.4358] | [-0.7344, +0.4297] | 1/1 |
| F1|NO|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 86 | 16 | +0.41% | [-0.2597, +0.3232] | [-0.2400, +0.3003] | 1/1 |
| F1|NO|AST|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|AST|road_b2b|hi_min|opp_rested_not_b2b | 21 | 3 | +62.64% | [+0.6065, +0.6679] | [+0.6065, +0.6679] | 0.004665/0.004665 |
| F1|NO|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 46 | 3 | +61.35% | [+0.5720, +0.6518] | [+0.5720, +0.6518] | 0.004665/0.004665 |
| F1|NO|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 112 | 16 | +34.30% | [-0.0470, +0.6403] | [-0.0670, +0.6394] | 0.1727/0.1868 |
| F1|NO|AST|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|AST|road_b2b|lo_min|opp_rested_not_b2b | 17 | 1 | +65.21% | [+0.6521, +0.6521] | [+0.6521, +0.6521] | 0.004665/0.004665 |
| F1|NO|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 51 | 14 | -27.08% | [-0.6724, +0.0588] | [-0.6612, +0.0485] | 1/1 |
| F1|NO|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 79 | 32 | -27.09% | [-0.5423, +0.0886] | [-0.5550, +0.1094] | 1/1 |
| F1|NO|PTS|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|PTS|home_b2b|hi_min|opp_rested_not_b2b | 31 | 12 | +1.32% | [-0.5613, +0.4556] | [-0.5773, +0.4629] | 0.9955/0.9791 |
| F1|NO|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 103 | 37 | +48.93% | [+0.2567, +0.6745] | [+0.2192, +0.6889] | 0.009194/0.004665 |
| F1|NO|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 166 | 47 | +13.69% | [-0.0456, +0.3352] | [-0.0950, +0.3915] | 0.2257/0.4169 |
| F1|NO|PTS|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|PTS|home_b2b|lo_min|opp_rested_not_b2b | 40 | 11 | +22.40% | [-0.3474, +0.6544] | [-0.3422, +0.6541] | 0.6417/0.6417 |
| F1|NO|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 74 | 26 | -32.54% | [-0.6932, +0.0383] | [-0.6918, +0.0276] | 1/1 |
| F1|NO|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 265 | 107 | -19.43% | [-0.3789, -0.0096] | [-0.3841, -0.0203] | 1/1 |
| F1|NO|PTS|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|PTS|not_b2b|hi_min|opp_rested_not_b2b | 37 | 17 | -4.72% | [-0.4470, +0.3667] | [-0.4888, +0.4052] | 1/1 |
| F1|NO|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 127 | 38 | -10.48% | [-0.3617, +0.1603] | [-0.4054, +0.1482] | 1/1 |
| F1|NO|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 301 | 88 | +3.29% | [-0.1308, +0.2073] | [-0.1406, +0.2047] | 0.824/0.8655 |
| F1|NO|PTS|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|PTS|not_b2b|lo_min|opp_rested_not_b2b | 62 | 12 | +26.38% | [+0.0288, +0.5992] | [+0.0073, +0.5843] | 0.079/0.08668 |
| F1|NO|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 57 | 26 | -10.97% | [-0.5571, +0.2069] | [-0.5314, +0.2384] | 1/1 |
| F1|NO|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 143 | 60 | -33.54% | [-0.5536, -0.0779] | [-0.5815, -0.0765] | 1/1 |
| F1|NO|PTS|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|PTS|road_b2b|hi_min|opp_rested_not_b2b | 32 | 16 | -3.84% | [-0.4579, +0.1579] | [-0.4334, +0.1578] | 1/1 |
| F1|NO|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 69 | 16 | +33.91% | [-0.0484, +0.6554] | [-0.0521, +0.6571] | 0.1868/0.1934 |
| F1|NO|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 193 | 43 | +18.85% | [-0.0470, +0.4108] | [-0.0194, +0.3926] | 0.223/0.1623 |
| F1|NO|PTS|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|PTS|road_b2b|lo_min|opp_rested_not_b2b | 33 | 14 | +53.02% | [+0.1550, +0.8179] | [+0.1276, +0.8152] | 0.03485/0.03485 |
| F1|NO|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 49 | 10 | +28.22% | [-0.1747, +0.5835] | [-0.0988, +0.5903] | 0.3059/0.2623 |
| F1|NO|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 56 | 9 | -7.87% | [-0.6017, +0.4544] | [-0.5881, +0.4476] | 1/1 |
| F1|NO|REB|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|REB|home_b2b|hi_min|opp_rested_not_b2b | 20 | 3 | +8.01% | [-1.0000, +0.6892] | [-1.0000, +0.6892] | 0.6998/0.6963 |
| F1|NO|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 70 | 13 | +17.14% | [-0.3250, +0.5753] | [-0.2859, +0.5620] | 0.659/0.6251 |
| F1|NO|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 126 | 19 | +5.79% | [-0.3688, +0.4155] | [-0.3739, +0.4314] | 0.8673/0.8747 |
| F1|NO|REB|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|REB|home_b2b|lo_min|opp_rested_not_b2b | 37 | 6 | -16.72% | [-1.0000, +0.2756] | [-1.0000, +0.2756] | 1/1 |
| F1|NO|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 50 | 12 | -17.80% | [-0.5378, +0.3317] | [-0.5824, +0.3420] | 1/1 |
| F1|NO|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 202 | 58 | -5.07% | [-0.2461, +0.1426] | [-0.2432, +0.1446] | 1/1 |
| F1|NO|REB|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|REB|not_b2b|hi_min|opp_rested_not_b2b | 29 | 9 | -10.80% | [-0.6410, +0.4190] | [-0.6411, +0.3989] | 1/1 |
| F1|NO|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 119 | 20 | +8.40% | [-0.2026, +0.3897] | [-0.2416, +0.3918] | 0.7305/0.7689 |
| F1|NO|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 247 | 37 | +21.38% | [+0.0091, +0.4478] | [-0.0456, +0.4613] | 0.09844/0.1967 |
| F1|NO|REB|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|REB|not_b2b|lo_min|opp_rested_not_b2b | 59 | 13 | -0.66% | [-0.2731, +0.3678] | [-0.3252, +0.3896] | 1/1 |
| F1|NO|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 43 | 10 | -18.89% | [-0.8138, +0.3437] | [-0.7903, +0.3951] | 1/1 |
| F1|NO|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 88 | 18 | -0.66% | [-0.3161, +0.3157] | [-0.2959, +0.3258] | 0.9915/1 |
| F1|NO|REB|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|REB|road_b2b|hi_min|opp_rested_not_b2b | 20 | 3 | -44.74% | [-1.0000, +0.5954] | [-1.0000, +0.5954] | 1/1 |
| F1|NO|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 61 | 6 | +38.06% | [+0.0361, +0.6988] | [+0.0439, +0.6994] | 0.03485/0.02225 |
| F1|NO|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 160 | 27 | +33.95% | [+0.1153, +0.5725] | [+0.1024, +0.5367] | 0.01361/0.01361 |
| F1|NO|REB|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|NO|REB|road_b2b|lo_min|opp_rested_not_b2b | 24 | 3 | +64.56% | [+0.5459, +0.7948] | [+0.5459, +0.7948] | 0.004665/0.004665 |
| F1|YES|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 18 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 30 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|3PM|home_b2b|hi_min|opp_rested_not_b2b | 14 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 51 | 3 | +6.14% | [-1.0000, +0.5727] | [-1.0000, +0.5727] | 0.6973/0.6998 |
| F1|YES|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 61 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|3PM|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|3PM|home_b2b|lo_min|opp_rested_not_b2b | 23 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 24 | 1 | +55.04% | [+0.5504, +0.5504] | [+0.5504, +0.5504] | 0.004665/0.004665 |
| F1|YES|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 130 | 6 | +3.64% | [-0.5107, +0.6203] | [-0.5128, +0.6215] | 0.786/0.8136 |
| F1|YES|3PM|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|3PM|not_b2b|hi_min|opp_rested_not_b2b | 24 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 52 | 1 | +45.63% | [+0.4563, +0.4563] | [+0.4563, +0.4563] | 0.004665/0.004665 |
| F1|YES|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 200 | 4 | -21.83% | [-1.0000, +0.5333] | [-1.0000, +0.5333] | 1/1 |
| F1|YES|3PM|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|3PM|not_b2b|lo_min|opp_rested_not_b2b | 31 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 31 | 1 | +65.87% | [+0.6587, +0.6587] | [+0.6587, +0.6587] | 0.004665/0.004665 |
| F1|YES|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 71 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|3PM|road_b2b|hi_min|opp_rested_not_b2b | 22 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 40 | 0 | NA | NA | NA | NA/NA |
| F1|YES|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 92 | 2 | +57.99% | [+0.5741, +0.5857] | [+0.5741, +0.5857] | 0.004665/0.004665 |
| F1|YES|3PM|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|3PM|road_b2b|lo_min|opp_rested_not_b2b | 14 | 0 | NA | NA | NA | NA/NA |
| F1|YES|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 36 | 0 | NA | NA | NA | NA/NA |
| F1|YES|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 46 | 0 | NA | NA | NA | NA/NA |
| F1|YES|AST|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|AST|home_b2b|hi_min|opp_rested_not_b2b | 21 | 0 | NA | NA | NA | NA/NA |
| F1|YES|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 57 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 91 | 2 | -15.18% | [-1.0000, +0.7411] | [-1.0000, +0.7411] | 1/1 |
| F1|YES|AST|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|AST|home_b2b|lo_min|opp_rested_not_b2b | 29 | 1 | +66.79% | [+0.6679, +0.6679] | [+0.6679, +0.6679] | 0.004665/0.004665 |
| F1|YES|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 40 | 0 | NA | NA | NA | NA/NA |
| F1|YES|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 190 | 3 | -45.21% | [-1.0000, +0.5720] | [-1.0000, +0.5720] | 1/1 |
| F1|YES|AST|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|AST|not_b2b|hi_min|opp_rested_not_b2b | 29 | 1 | +57.41% | [+0.5741, +0.5741] | [+0.5741, +0.5741] | 0.004665/0.004665 |
| F1|YES|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 79 | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 235 | 2 | -10.95% | [-1.0000, +0.8947] | [-1.0000, +0.8947] | 1/1 |
| F1|YES|AST|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|AST|not_b2b|lo_min|opp_rested_not_b2b | 57 | 2 | -10.20% | [-1.0000, +0.8932] | [-1.0000, +0.8932] | 1/1 |
| F1|YES|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 47 | 2 | +77.53% | [+0.6802, +0.8819] | [+0.6802, +0.8819] | 0.004665/0.004665 |
| F1|YES|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 94 | 3 | -46.17% | [-1.0000, +0.5936] | [-1.0000, +0.5936] | 1/1 |
| F1|YES|AST|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|AST|road_b2b|hi_min|opp_rested_not_b2b | 25 | 0 | NA | NA | NA | NA/NA |
| F1|YES|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 62 | 0 | NA | NA | NA | NA/NA |
| F1|YES|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 132 | 2 | -14.01% | [-1.0000, +0.6961] | [-1.0000, +0.6961] | 1/1 |
| F1|YES|AST|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|AST|road_b2b|lo_min|opp_rested_not_b2b | 18 | 0 | NA | NA | NA | NA/NA |
| F1|YES|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 50 | 1 | +78.32% | [+0.7832, +0.7832] | [+0.7832, +0.7832] | 0.004665/0.004665 |
| F1|YES|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 59 | 2 | +88.64% | [+0.8864, +0.8864] | [+0.8864, +0.8864] | 0.004665/0.004665 |
| F1|YES|PTS|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|PTS|home_b2b|hi_min|opp_rested_not_b2b | 26 | 0 | NA | NA | NA | NA/NA |
| F1|YES|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 103 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 128 | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|PTS|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|PTS|home_b2b|lo_min|opp_rested_not_b2b | 50 | 3 | +17.56% | [-1.0000, +0.7947] | [-1.0000, +0.7947] | 0.6963/0.6959 |
| F1|YES|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 62 | 5 | +13.66% | [-1.0000, +0.9841] | [-1.0000, +0.9841] | 0.7137/0.6998 |
| F1|YES|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 271 | 9 | +22.17% | [-0.3009, +0.6433] | [-0.1875, +0.7349] | 0.5159/0.4728 |
| F1|YES|PTS|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|PTS|not_b2b|hi_min|opp_rested_not_b2b | 44 | 1 | +43.94% | [+0.4394, +0.4394] | [+0.4394, +0.4394] | 0.004665/0.004665 |
| F1|YES|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 108 | 6 | -17.52% | [-0.7475, +0.5502] | [-0.7470, +0.5381] | 1/1 |
| F1|YES|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 384 | 8 | +15.04% | [-0.5288, +0.7810] | [-0.5264, +0.6188] | 0.7933/0.7924 |
| F1|YES|PTS|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|PTS|not_b2b|lo_min|opp_rested_not_b2b | 72 | 3 | -39.38% | [-1.0000, +0.6485] | [-1.0000, +0.6485] | 1/1 |
| F1|YES|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 56 | 2 | -10.87% | [-1.0000, +0.7773] | [-1.0000, +0.7773] | 1/1 |
| F1|YES|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 129 | 4 | +32.46% | [-0.5501, +0.9423] | [-0.5501, +0.9423] | 0.7001/0.6959 |
| F1|YES|PTS|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|PTS|road_b2b|hi_min|opp_rested_not_b2b | 35 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 99 | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 181 | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|PTS|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|PTS|road_b2b|lo_min|opp_rested_not_b2b | 34 | 2 | -8.95% | [-0.0895, -0.0895] | [-0.0895, -0.0895] | 1/1 |
| F1|YES|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 34 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 48 | 3 | +19.06% | [-0.0658, +0.6410] | [-0.0658, +0.6410] | 0.6959/0.6998 |
| F1|YES|REB|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|REB|home_b2b|hi_min|opp_rested_not_b2b | 22 | 1 | +69.43% | [+0.6943, +0.6943] | [+0.6943, +0.6943] | 0.004665/0.004665 |
| F1|YES|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 72 | 2 | -22.39% | [-1.0000, +0.4827] | [-1.0000, +0.4827] | 1/1 |
| F1|YES|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 101 | 3 | +14.03% | [-1.0000, +0.6915] | [-1.0000, +0.6915] | 0.7058/0.7001 |
| F1|YES|REB|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|REB|home_b2b|lo_min|opp_rested_not_b2b | 37 | 2 | -14.36% | [-1.0000, +0.7573] | [-1.0000, +0.7573] | 1/1 |
| F1|YES|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 34 | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F1|YES|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 200 | 6 | +11.32% | [-0.6914, +0.6391] | [-0.4447, +0.6487] | 0.7956/0.7322 |
| F1|YES|REB|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|REB|not_b2b|hi_min|opp_rested_not_b2b | 36 | 2 | -13.91% | [-1.0000, +0.7121] | [-1.0000, +0.7121] | 1/1 |
| F1|YES|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 94 | 4 | -13.64% | [-1.0000, +0.7526] | [-1.0000, +0.7526] | 1/1 |
| F1|YES|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 285 | 7 | -29.71% | [-1.0000, +0.2318] | [-0.7720, +0.2622] | 1/1 |
| F1|YES|REB|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|REB|not_b2b|lo_min|opp_rested_not_b2b | 49 | 1 | +58.48% | [+0.5848, +0.5848] | [+0.5848, +0.5848] | 0.004665/0.004665 |
| F1|YES|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 46 | 0 | NA | NA | NA | NA/NA |
| F1|YES|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 109 | 3 | +59.06% | [+0.5668, +0.6027] | [+0.5668, +0.6027] | 0.004665/0.004665 |
| F1|YES|REB|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|REB|road_b2b|hi_min|opp_rested_not_b2b | 29 | 1 | +58.38% | [+0.5838, +0.5838] | [+0.5838, +0.5838] | 0.004665/0.004665 |
| F1|YES|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 63 | 1 | +63.40% | [+0.6340, +0.6340] | [+0.6340, +0.6340] | 0.004665/0.004665 |
| F1|YES|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 140 | 4 | +26.79% | [-1.0000, +0.7205] | [-1.0000, +0.7205] | 0.6998/0.6998 |
| F1|YES|REB|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F1|YES|REB|road_b2b|lo_min|opp_rested_not_b2b | 28 | 0 | NA | NA | NA | NA/NA |

### F2

| cell | n_opp | n_traded | ROI | CI date | CI gid | BH q date/gid |
|---|---|---|---|---|---|---|
| F2|NO|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 32 | 5 | -11.84% | [-1.0000, +0.5504] | [-1.0000, +0.5504] | 1/1 |
| F2|NO|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 69 | 8 | -2.61% | [-0.6182, +0.5958] | [-0.5846, +0.5933] | 1/1 |
| F2|NO|3PM|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|3PM|home_b2b|hi_min|opp_rested_not_b2b | 3 | 0 | NA | NA | NA | NA/NA |
| F2|NO|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 67 | 7 | +28.60% | [-0.3891, +0.5232] | [-0.3891, +0.5232] | 0.521/0.5498 |
| F2|NO|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 121 | 13 | -7.31% | [-0.5054, +0.2979] | [-0.5002, +0.2886] | 1/1 |
| F2|NO|3PM|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|3PM|home_b2b|lo_min|opp_rested_not_b2b | 14 | 1 | +53.06% | [+0.5306, +0.5306] | [+0.5306, +0.5306] | 0.004665/0.004665 |
| F2|NO|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 35 | 6 | -26.30% | [-1.0000, +0.2958] | [-1.0000, +0.2958] | 1/1 |
| F2|NO|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 204 | 27 | +12.06% | [-0.1495, +0.3595] | [-0.1478, +0.3462] | 0.5604/0.583 |
| F2|NO|3PM|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|3PM|not_b2b|hi_min|opp_rested_not_b2b | 33 | 2 | +65.19% | [+0.6469, +0.6570] | [+0.6469, +0.6570] | 0.004665/0.004665 |
| F2|NO|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 76 | 10 | -12.53% | [-0.5189, +0.2841] | [-0.5550, +0.2866] | 1/1 |
| F2|NO|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 305 | 30 | -5.06% | [-0.3733, +0.2021] | [-0.3520, +0.2064] | 1/1 |
| F2|NO|3PM|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|3PM|not_b2b|lo_min|opp_rested_not_b2b | 38 | 3 | +41.15% | [+0.3938, +0.4480] | [+0.3938, +0.4480] | 0.004665/0.004665 |
| F2|NO|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 31 | 4 | +53.64% | [+0.4423, +0.6165] | [+0.4423, +0.6165] | 0.004665/0.004665 |
| F2|NO|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 55 | 5 | -11.93% | [-0.6265, +0.4384] | [-0.6265, +0.4618] | 1/1 |
| F2|NO|3PM|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|3PM|road_b2b|hi_min|opp_rested_not_b2b | 16 | 0 | NA | NA | NA | NA/NA |
| F2|NO|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 57 | 4 | +9.85% | [-1.0000, +0.4350] | [-1.0000, +0.4350] | 0.828/0.8572 |
| F2|NO|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 145 | 12 | +10.49% | [-0.1715, +0.4612] | [-0.2054, +0.3715] | 0.6107/0.6954 |
| F2|NO|3PM|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|3PM|road_b2b|lo_min|opp_rested_not_b2b | 20 | 4 | +9.72% | [-1.0000, +0.5137] | [-1.0000, +0.5137] | 0.8571/0.8571 |
| F2|NO|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 37 | 11 | +16.00% | [-0.2728, +0.5832] | [-0.2899, +0.5711] | 0.6959/0.6998 |
| F2|NO|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 81 | 13 | +19.74% | [-0.2881, +0.6034] | [-0.2383, +0.6014] | 0.5807/0.5876 |
| F2|NO|AST|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|AST|home_b2b|hi_min|opp_rested_not_b2b | 5 | 1 | +45.91% | [+0.4591, +0.4591] | [+0.4591, +0.4591] | 0.004665/0.004665 |
| F2|NO|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 79 | 12 | +17.87% | [-0.1653, +0.4669] | [-0.1502, +0.4636] | 0.4905/0.4286 |
| F2|NO|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 128 | 15 | +11.24% | [-0.3439, +0.4299] | [-0.3701, +0.4249] | 0.7093/0.7093 |
| F2|NO|AST|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|AST|home_b2b|lo_min|opp_rested_not_b2b | 17 | 3 | +59.54% | [+0.5306, +0.6607] | [+0.5306, +0.6607] | 0.004665/0.004665 |
| F2|NO|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 30 | 4 | +12.24% | [-0.6244, +0.5388] | [-0.6244, +0.5388] | 0.6998/0.6881 |
| F2|NO|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 233 | 52 | -16.56% | [-0.3705, +0.0362] | [-0.3601, +0.0363] | 1/1 |
| F2|NO|AST|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|AST|not_b2b|hi_min|opp_rested_not_b2b | 37 | 8 | +18.02% | [-0.2252, +0.5533] | [-0.3124, +0.5437] | 0.6227/0.6493 |
| F2|NO|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 83 | 13 | +31.00% | [+0.0176, +0.5453] | [+0.0353, +0.5374] | 0.0713/0.0713 |
| F2|NO|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 335 | 47 | +14.37% | [-0.0439, +0.3441] | [-0.0767, +0.3502] | 0.2712/0.3393 |
| F2|NO|AST|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|AST|not_b2b|lo_min|opp_rested_not_b2b | 45 | 5 | +17.37% | [-0.4103, +0.5514] | [-0.4194, +0.5514] | 0.6998/0.6998 |
| F2|NO|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 38 | 6 | +28.85% | [-0.0469, +0.6341] | [-0.0424, +0.6257] | 0.2134/0.1934 |
| F2|NO|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 60 | 14 | -34.24% | [-0.7643, +0.1414] | [-0.7100, +0.1143] | 1/1 |
| F2|NO|AST|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|AST|road_b2b|hi_min|opp_rested_not_b2b | 21 | 4 | +47.58% | [+0.4044, +0.6229] | [+0.4044, +0.6229] | 0.004665/0.004665 |
| F2|NO|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 59 | 3 | +3.27% | [-1.0000, +0.6724] | [-1.0000, +0.6724] | 0.7058/0.6998 |
| F2|NO|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 157 | 16 | +34.51% | [+0.0833, +0.5346] | [+0.1063, +0.5367] | 0.03485/0.02225 |
| F2|NO|AST|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|AST|road_b2b|lo_min|opp_rested_not_b2b | 13 | 2 | +61.03% | [+0.5459, +0.6802] | [+0.5459, +0.6802] | 0.004665/0.004665 |
| F2|NO|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 66 | 29 | +7.76% | [-0.3319, +0.4138] | [-0.3629, +0.3927] | 0.8153/0.7949 |
| F2|NO|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 129 | 50 | -18.68% | [-0.4346, +0.0501] | [-0.4469, +0.0411] | 1/1 |
| F2|NO|PTS|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|PTS|home_b2b|hi_min|opp_rested_not_b2b | 9 | 6 | +52.47% | [+0.4195, +0.5833] | [+0.4195, +0.5833] | 0.004665/0.004665 |
| F2|NO|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 152 | 55 | +0.86% | [-0.3202, +0.3185] | [-0.3330, +0.3277] | 1/0.9535 |
| F2|NO|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 302 | 85 | +9.15% | [-0.0525, +0.2379] | [-0.0435, +0.2289] | 0.3309/0.3452 |
| F2|NO|PTS|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|PTS|home_b2b|lo_min|opp_rested_not_b2b | 25 | 8 | +14.20% | [-1.0000, +0.4044] | [-1.0000, +0.4044] | 0.817/0.8502 |
| F2|NO|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 71 | 35 | -27.81% | [-0.5310, +0.0267] | [-0.5589, +0.0349] | 1/1 |
| F2|NO|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 401 | 195 | -21.33% | [-0.3365, -0.0734] | [-0.3389, -0.0927] | 1/1 |
| F2|NO|PTS|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|PTS|not_b2b|hi_min|opp_rested_not_b2b | 74 | 40 | -7.40% | [-0.2476, +0.1955] | [-0.2609, +0.1696] | 1/1 |
| F2|NO|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 166 | 45 | +24.17% | [+0.0260, +0.4303] | [+0.0168, +0.4385] | 0.06332/0.06332 |
| F2|NO|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 640 | 179 | +10.17% | [-0.0327, +0.2219] | [-0.0206, +0.2177] | 0.1934/0.2001 |
| F2|NO|PTS|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|PTS|not_b2b|lo_min|opp_rested_not_b2b | 88 | 37 | +17.38% | [-0.0872, +0.4825] | [-0.0727, +0.4618] | 0.3718/0.3477 |
| F2|NO|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 63 | 32 | -13.67% | [-0.3945, +0.1746] | [-0.3798, +0.1675] | 1/1 |
| F2|NO|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 97 | 51 | -37.25% | [-0.5962, -0.1065] | [-0.5921, -0.1355] | 1/1 |
| F2|NO|PTS|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|PTS|road_b2b|hi_min|opp_rested_not_b2b | 44 | 27 | -0.35% | [-0.5555, +0.5041] | [-0.5460, +0.4901] | 0.9826/1 |
| F2|NO|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 124 | 26 | +7.52% | [-0.2051, +0.4216] | [-0.2204, +0.4095] | 0.7949/0.773 |
| F2|NO|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 287 | 76 | +31.50% | [+0.1224, +0.4707] | [+0.1330, +0.4832] | 0.004665/0.004665 |
| F2|NO|PTS|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|PTS|road_b2b|lo_min|opp_rested_not_b2b | 42 | 14 | +32.05% | [-0.2572, +0.5564] | [-0.1282, +0.5630] | 0.303/0.2533 |
| F2|NO|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 46 | 7 | +8.28% | [-0.4228, +0.5091] | [-0.4832, +0.5101] | 0.8199/0.7924 |
| F2|NO|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 88 | 21 | +21.56% | [-0.1155, +0.5876] | [-0.1373, +0.5635] | 0.3568/0.3746 |
| F2|NO|REB|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|REB|home_b2b|hi_min|opp_rested_not_b2b | 5 | 2 | -17.12% | [-1.0000, +0.7315] | [-1.0000, +0.7315] | 1/1 |
| F2|NO|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 106 | 16 | -20.81% | [-0.7015, +0.1746] | [-0.7291, +0.1681] | 1/1 |
| F2|NO|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 201 | 35 | +17.54% | [-0.0961, +0.3698] | [-0.1135, +0.3929] | 0.351/0.3217 |
| F2|NO|REB|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|REB|home_b2b|lo_min|opp_rested_not_b2b | 19 | 3 | +53.60% | [+0.5122, +0.5481] | [+0.5122, +0.5481] | 0.004665/0.004665 |
| F2|NO|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 39 | 5 | -40.06% | [-1.0000, +0.1005] | [-1.0000, +0.1005] | 1/1 |
| F2|NO|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 304 | 63 | -11.36% | [-0.2892, +0.0680] | [-0.3008, +0.0719] | 1/1 |
| F2|NO|REB|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|REB|not_b2b|hi_min|opp_rested_not_b2b | 53 | 11 | +38.92% | [+0.0399, +0.5350] | [+0.0279, +0.5363] | 0.05929/0.07505 |
| F2|NO|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 111 | 12 | -12.74% | [-0.5105, +0.1634] | [-0.5105, +0.1647] | 1/1 |
| F2|NO|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 449 | 82 | +27.46% | [+0.1569, +0.3949] | [+0.1418, +0.3976] | 0.004665/0.004665 |
| F2|NO|REB|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|REB|not_b2b|lo_min|opp_rested_not_b2b | 67 | 15 | -19.21% | [-0.4683, +0.1514] | [-0.4446, +0.1655] | 1/1 |
| F2|NO|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 36 | 7 | +29.13% | [-0.0650, +0.5283] | [-0.0650, +0.5283] | 0.268/0.3092 |
| F2|NO|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 66 | 11 | -28.14% | [-0.6721, +0.0816] | [-0.6696, +0.0919] | 1/1 |
| F2|NO|REB|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|REB|road_b2b|hi_min|opp_rested_not_b2b | 28 | 5 | -36.32% | [-1.0000, +0.3394] | [-1.0000, +0.3394] | 1/1 |
| F2|NO|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 91 | 14 | +2.95% | [-0.5136, +0.4364] | [-0.4728, +0.4391] | 0.9143/0.9759 |
| F2|NO|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 217 | 26 | +21.81% | [-0.0871, +0.4606] | [-0.1165, +0.4518] | 0.2593/0.2998 |
| F2|NO|REB|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|NO|REB|road_b2b|lo_min|opp_rested_not_b2b | 37 | 6 | -18.89% | [-0.7249, +0.3289] | [-0.7252, +0.3289] | 1/1 |
| F2|YES|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 20 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 40 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|3PM|home_b2b|hi_min|opp_rested_not_b2b | 3 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 43 | 2 | +53.33% | [+0.4736, +0.5981] | [+0.4736, +0.5981] | 0.004665/0.004665 |
| F2|YES|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 95 | 2 | -21.96% | [-1.0000, +0.6284] | [-1.0000, +0.6284] | 1/1 |
| F2|YES|3PM|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|3PM|home_b2b|lo_min|opp_rested_not_b2b | 11 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 12 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 126 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|3PM|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|3PM|not_b2b|hi_min|opp_rested_not_b2b | 19 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 53 | 2 | +50.06% | [+0.4988, +0.5025] | [+0.4988, +0.5025] | 0.004665/0.004665 |
| F2|YES|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 239 | 13 | +21.15% | [-0.1352, +0.4649] | [-0.0944, +0.4641] | 0.3365/0.3393 |
| F2|YES|3PM|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|3PM|not_b2b|lo_min|opp_rested_not_b2b | 36 | 2 | +53.41% | [+0.5341, +0.5341] | [+0.5341, +0.5341] | 0.004665/0.004665 |
| F2|YES|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 20 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 26 | 2 | +59.36% | [+0.5768, +0.6108] | [+0.5768, +0.6108] | 0.004665/0.004665 |
| F2|YES|3PM|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|3PM|road_b2b|hi_min|opp_rested_not_b2b | 9 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 40 | 0 | NA | NA | NA | NA/NA |
| F2|YES|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 98 | 4 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|3PM|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|3PM|road_b2b|lo_min|opp_rested_not_b2b | 20 | 1 | +49.39% | [+0.4939, +0.4939] | [+0.4939, +0.4939] | 0.004665/0.004665 |
| F2|YES|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 24 | 1 | +65.70% | [+0.6570, +0.6570] | [+0.6570, +0.6570] | 0.004665/0.004665 |
| F2|YES|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 58 | 3 | +12.64% | [-1.0000, +0.6870] | [-1.0000, +0.6870] | 0.6984/0.6998 |
| F2|YES|AST|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|AST|home_b2b|hi_min|opp_rested_not_b2b | 6 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 58 | 4 | +23.85% | [-0.5982, +0.7374] | [-0.5982, +0.7374] | 0.6998/0.7061 |
| F2|YES|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 118 | 4 | -15.69% | [-1.0000, +0.6615] | [-1.0000, +0.6615] | 1/1 |
| F2|YES|AST|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|AST|home_b2b|lo_min|opp_rested_not_b2b | 16 | 0 | NA | NA | NA | NA/NA |
| F2|YES|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 27 | 3 | +63.64% | [+0.6025, +0.6539] | [+0.6025, +0.6539] | 0.004665/0.004665 |
| F2|YES|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 178 | 7 | -2.84% | [-0.5127, +0.4232] | [-0.5107, +0.4199] | 1/1 |
| F2|YES|AST|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|AST|not_b2b|hi_min|opp_rested_not_b2b | 36 | 2 | -14.02% | [-1.0000, +0.7315] | [-1.0000, +0.7315] | 1/1 |
| F2|YES|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 77 | 3 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 294 | 11 | -39.01% | [-0.8466, +0.1679] | [-0.8470, +0.1726] | 1/1 |
| F2|YES|AST|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|AST|not_b2b|lo_min|opp_rested_not_b2b | 37 | 0 | NA | NA | NA | NA/NA |
| F2|YES|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 25 | 1 | +73.86% | [+0.7386, +0.7386] | [+0.7386, +0.7386] | 0.004665/0.004665 |
| F2|YES|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 44 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|AST|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|AST|road_b2b|hi_min|opp_rested_not_b2b | 16 | 0 | NA | NA | NA | NA/NA |
| F2|YES|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 48 | 1 | +68.02% | [+0.6802, +0.6802] | [+0.6802, +0.6802] | 0.004665/0.004665 |
| F2|YES|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 129 | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|AST|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|AST|road_b2b|lo_min|opp_rested_not_b2b | 22 | 0 | NA | NA | NA | NA/NA |
| F2|YES|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 33 | 1 | +66.00% | [+0.6600, +0.6600] | [+0.6600, +0.6600] | 0.004665/0.004665 |
| F2|YES|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 66 | 2 | +77.52% | [+0.7315, +0.8211] | [+0.7315, +0.8211] | 0.004665/0.004665 |
| F2|YES|PTS|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|PTS|home_b2b|hi_min|opp_rested_not_b2b | 8 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 80 | 11 | +32.64% | [-0.0921, +0.6680] | [-0.0945, +0.6605] | 0.2257/0.2561 |
| F2|YES|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 163 | 8 | +14.10% | [-0.5497, +0.6339] | [-0.7373, +0.6385] | 0.8005/0.8056 |
| F2|YES|PTS|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|PTS|home_b2b|lo_min|opp_rested_not_b2b | 24 | 1 | +68.64% | [+0.6864, +0.6864] | [+0.6864, +0.6864] | 0.004665/0.004665 |
| F2|YES|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 35 | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 223 | 8 | +10.74% | [-0.4929, +0.5986] | [-0.5467, +0.5700] | 0.7878/0.8069 |
| F2|YES|PTS|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|PTS|not_b2b|hi_min|opp_rested_not_b2b | 42 | 5 | +49.24% | [+0.0873, +0.8801] | [+0.0873, +0.8801] | 0.02652/0.03076 |
| F2|YES|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 117 | 4 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 456 | 31 | -19.21% | [-0.5364, +0.1174] | [-0.5156, +0.1515] | 1/1 |
| F2|YES|PTS|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|PTS|not_b2b|lo_min|opp_rested_not_b2b | 70 | 7 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 35 | 1 | +83.62% | [+0.8362, +0.8362] | [+0.8362, +0.8362] | 0.004665/0.004665 |
| F2|YES|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 49 | 2 | +78.18% | [+0.7083, +0.8619] | [+0.7083, +0.8619] | 0.004665/0.004665 |
| F2|YES|PTS|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|PTS|road_b2b|hi_min|opp_rested_not_b2b | 27 | 0 | NA | NA | NA | NA/NA |
| F2|YES|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 75 | 3 | +17.60% | [-1.0000, +0.8864] | [-1.0000, +0.8864] | 0.7007/0.7001 |
| F2|YES|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 181 | 6 | -8.96% | [-0.6920, +0.5063] | [-0.6978, +0.5248] | 1/1 |
| F2|YES|PTS|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|PTS|road_b2b|lo_min|opp_rested_not_b2b | 42 | 4 | -10.53% | [-1.0000, +0.4444] | [-1.0000, +0.7868] | 1/1 |
| F2|YES|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 29 | 1 | +65.87% | [+0.6587, +0.6587] | [+0.6587, +0.6587] | 0.004665/0.004665 |
| F2|YES|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 65 | 5 | +73.37% | [+0.7097, +0.7530] | [+0.7097, +0.7530] | 0.004665/0.004665 |
| F2|YES|REB|home_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|REB|home_b2b|hi_min|opp_rested_not_b2b | 7 | 1 | +72.88% | [+0.7288, +0.7288] | [+0.7288, +0.7288] | 0.004665/0.004665 |
| F2|YES|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 56 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 129 | 3 | -42.23% | [-1.0000, +0.7947] | [-1.0000, +0.7947] | 1/1 |
| F2|YES|REB|home_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|REB|home_b2b|lo_min|opp_rested_not_b2b | 16 | 4 | -59.01% | [-1.0000, -0.1848] | [-1.0000, -0.1848] | 1/1 |
| F2|YES|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 28 | 0 | NA | NA | NA | NA/NA |
| F2|YES|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 197 | 11 | -6.21% | [-0.5730, +0.5335] | [-0.5730, +0.5332] | 1/1 |
| F2|YES|REB|not_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|REB|not_b2b|hi_min|opp_rested_not_b2b | 28 | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1/1 |
| F2|YES|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 89 | 0 | NA | NA | NA | NA/NA |
| F2|YES|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 341 | 14 | -25.98% | [-0.6598, +0.1799] | [-0.7398, +0.2012] | 1/1 |
| F2|YES|REB|not_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|REB|not_b2b|lo_min|opp_rested_not_b2b | 54 | 1 | +73.15% | [+0.7315, +0.7315] | [+0.7315, +0.7315] | 0.004665/0.004665 |
| F2|YES|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 30 | 1 | +70.50% | [+0.7050, +0.7050] | [+0.7050, +0.7050] | 0.004665/0.004665 |
| F2|YES|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 53 | 3 | +71.52% | [+0.6888, +0.7287] | [+0.6888, +0.7287] | 0.004665/0.004665 |
| F2|YES|REB|road_b2b|hi_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|REB|road_b2b|hi_min|opp_rested_not_b2b | 22 | 1 | +73.15% | [+0.7315, +0.7315] | [+0.7315, +0.7315] | 0.004665/0.004665 |
| F2|YES|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 63 | 5 | -27.67% | [-1.0000, +0.6443] | [-1.0000, +0.6443] | 1/1 |
| F2|YES|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 137 | 4 | -57.08% | [-1.0000, +0.7224] | [-1.0000, +0.2914] | 1/1 |
| F2|YES|REB|road_b2b|lo_min|opp_rested_alsob2b | 0 | 0 | NA | NA | NA | NA |
| F2|YES|REB|road_b2b|lo_min|opp_rested_not_b2b | 26 | 0 | NA | NA | NA | NA/NA |

## 3. Gap stress (real Kalshi ask-gap) for q50 replace taker, F1/F2

| cell | gap | mode | n_traded | ROI | CI date | CI gid |
|---|---|---|---|---|---|---|
| F1|NO|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 7 | -60.83% | [-1.0000, -0.1540] | [-1.0000, -0.0349] |
| F1|NO|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | -0.36% | [-1.0000, +0.6621] | [-1.0000, +0.6621] |
| F1|NO|3PM|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 6 | -5.89% | [-0.6477, +0.3798] | [-0.6477, +0.3792] |
| F1|NO|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | -8.61% | [-1.0000, +0.4756] | [-1.0000, +0.4756] |
| F1|NO|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 7 | +17.37% | [-0.4336, +0.4672] | [-0.4336, +0.4902] |
| F1|NO|3PM|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|NO|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 5 | -41.57% | [-1.0000, +0.2474] | [-1.0000, +0.2186] |
| F1|NO|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 27 | -17.42% | [-0.3855, +0.0658] | [-0.3948, +0.0650] |
| F1|NO|3PM|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 3 | +40.16% | [+0.3775, +0.4384] | [+0.3775, +0.4384] |
| F1|NO|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 4 | -31.94% | [-1.0000, +0.3774] | [-1.0000, +0.3774] |
| F1|NO|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 21 | -2.21% | [-0.2812, +0.2142] | [-0.2953, +0.2279] |
| F1|NO|3PM|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 4 | +7.72% | [-0.6080, +0.3999] | [-0.6080, +0.3999] |
| F1|NO|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -20.32% | [-1.0000, +0.5981] | [-1.0000, +0.5981] |
| F1|NO|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 7 | -13.53% | [-0.6111, +0.2709] | [-0.5582, +0.2907] |
| F1|NO|3PM|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 2 | +37.79% | [+0.3231, +0.4375] | [+0.3231, +0.4375] |
| F1|NO|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -30.43% | [-1.0000, +0.3687] | [-1.0000, +0.3687] |
| F1|NO|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 10 | +11.34% | [-0.1864, +0.3908] | [-0.2169, +0.3896] |
| F1|NO|3PM|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 4 | +36.31% | [+0.2797, +0.3994] | [+0.2797, +0.4085] |
| F1|NO|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | +44.05% | [+0.2723, +0.5969] | [+0.2723, +0.5969] |
| F1|NO|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 7 | +29.52% | [-0.2453, +0.5472] | [-0.2453, +0.5468] |
| F1|NO|AST|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 5 | -42.02% | [-1.0000, -0.2506] | [-1.0000, -0.2506] |
| F1|NO|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 5 | +18.33% | [-0.6563, +0.5864] | [-0.6563, +0.6006] |
| F1|NO|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 10 | +4.43% | [-0.4536, +0.4819] | [-0.4156, +0.4035] |
| F1|NO|AST|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 2 | +44.85% | [+0.4452, +0.4519] | [+0.4452, +0.4519] |
| F1|NO|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 5 | -38.40% | [-1.0000, +0.5975] | [-1.0000, +0.5975] |
| F1|NO|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 39 | -17.14% | [-0.4225, +0.0765] | [-0.4205, +0.0412] |
| F1|NO|AST|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 3 | -47.96% | [-1.0000, +0.6582] | [-1.0000, +0.6582] |
| F1|NO|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 10 | +1.12% | [-0.4823, +0.4890] | [-0.4323, +0.4403] |
| F1|NO|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 19 | +26.01% | [-0.0619, +0.5014] | [-0.0391, +0.4937] |
| F1|NO|AST|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 3 | +49.96% | [+0.4831, +0.5080] | [+0.4831, +0.5080] |
| F1|NO|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 7 | -12.35% | [-0.7546, +0.3904] | [-0.7512, +0.3967] |
| F1|NO|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 16 | -5.94% | [-0.2882, +0.2225] | [-0.3063, +0.2305] |
| F1|NO|AST|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 3 | +57.55% | [+0.5006, +0.6158] | [+0.5006, +0.6158] |
| F1|NO|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | +56.14% | [+0.4185, +0.6612] | [+0.4185, +0.6612] |
| F1|NO|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 16 | +21.58% | [-0.1219, +0.4901] | [-0.1555, +0.4874] |
| F1|NO|AST|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 1 | +65.75% | [+0.6575, +0.6575] | [+0.6575, +0.6575] |
| F1|NO|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 14 | -33.29% | [-0.6618, -0.0414] | [-0.7058, -0.0412] |
| F1|NO|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 32 | -33.64% | [-0.5743, +0.0088] | [-0.6044, -0.0065] |
| F1|NO|PTS|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 12 | -7.42% | [-0.6012, +0.3606] | [-0.6121, +0.3517] |
| F1|NO|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 37 | +34.78% | [+0.1175, +0.5178] | [+0.0855, +0.5315] |
| F1|NO|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 47 | +2.59% | [-0.1300, +0.1953] | [-0.1737, +0.2591] |
| F1|NO|PTS|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 11 | +9.46% | [-0.4168, +0.4902] | [-0.4192, +0.4885] |
| F1|NO|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 26 | -38.79% | [-0.7239, -0.0608] | [-0.7422, -0.0865] |
| F1|NO|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 107 | -25.88% | [-0.4471, -0.0794] | [-0.4334, -0.0935] |
| F1|NO|PTS|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 17 | -14.13% | [-0.4971, +0.2103] | [-0.5610, +0.2644] |
| F1|NO|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 38 | -20.02% | [-0.4512, +0.0475] | [-0.4582, +0.0161] |
| F1|NO|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 88 | -7.34% | [-0.2218, +0.0783] | [-0.2336, +0.0693] |
| F1|NO|PTS|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 12 | +12.81% | [-0.1004, +0.4028] | [-0.0811, +0.4424] |
| F1|NO|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 26 | -19.27% | [-0.5836, +0.0916] | [-0.5854, +0.1366] |
| F1|NO|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 60 | -38.90% | [-0.5934, -0.1651] | [-0.6050, -0.1437] |
| F1|NO|PTS|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 16 | -11.01% | [-0.4492, +0.0802] | [-0.4596, +0.0837] |
| F1|NO|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 16 | +22.23% | [-0.1285, +0.5133] | [-0.1327, +0.5065] |
| F1|NO|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 43 | +7.04% | [-0.1483, +0.2567] | [-0.1480, +0.2517] |
| F1|NO|PTS|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 14 | +40.22% | [+0.0391, +0.6506] | [+0.0744, +0.6560] |
| F1|NO|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 10 | +17.76% | [-0.2147, +0.4587] | [-0.1560, +0.4607] |
| F1|NO|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 9 | -16.17% | [-0.6235, +0.3443] | [-0.6224, +0.3498] |
| F1|NO|REB|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 3 | +3.17% | [-1.0000, +0.5546] | [-1.0000, +0.6097] |
| F1|NO|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 13 | +6.06% | [-0.3663, +0.4071] | [-0.3011, +0.4269] |
| F1|NO|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 19 | -6.01% | [-0.4531, +0.2548] | [-0.4281, +0.2767] |
| F1|NO|REB|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 6 | -28.31% | [-1.0000, +0.0987] | [-1.0000, +0.0987] |
| F1|NO|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 12 | -27.75% | [-0.6306, +0.1679] | [-0.5883, +0.1885] |
| F1|NO|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 58 | -15.33% | [-0.3205, +0.0302] | [-0.3264, +0.0185] |
| F1|NO|REB|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 9 | -20.65% | [-0.6825, +0.2436] | [-0.6793, +0.2390] |
| F1|NO|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 20 | -3.31% | [-0.3061, +0.2436] | [-0.2999, +0.2564] |
| F1|NO|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 37 | +8.02% | [-0.1060, +0.2724] | [-0.1496, +0.2921] |
| F1|NO|REB|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 13 | -6.41% | [-0.3310, +0.2679] | [-0.3853, +0.2941] |
| F1|NO|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 10 | -25.52% | [-0.8478, +0.2521] | [-0.8134, +0.2469] |
| F1|NO|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 18 | -7.78% | [-0.3735, +0.2026] | [-0.3680, +0.2271] |
| F1|NO|REB|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 3 | -48.95% | [-1.0000, +0.3839] | [-1.0000, -0.0263] |
| F1|NO|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 6 | +25.44% | [-0.0605, +0.5226] | [-0.0590, +0.5213] |
| F1|NO|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 27 | +20.64% | [+0.0144, +0.4216] | [-0.0010, +0.3842] |
| F1|NO|REB|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 3 | +48.48% | [+0.4546, +0.5458] | [+0.4546, +0.5458] |
| F1|YES|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | -9.23% | [-1.0000, +0.3665] | [-1.0000, +0.3665] |
| F1|YES|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|3PM|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +30.26% | [+0.3026, +0.3026] | [+0.3026, +0.3026] |
| F1|YES|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 6 | -9.39% | [-0.5763, +0.4077] | [-0.5652, +0.4079] |
| F1|YES|3PM|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +29.34% | [+0.2934, +0.2934] | [+0.2934, +0.2934] |
| F1|YES|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 4 | -32.69% | [-1.0000, +0.3304] | [-1.0000, +0.3304] |
| F1|YES|3PM|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +40.40% | [+0.4040, +0.4040] | [+0.4040, +0.4040] |
| F1|YES|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | +40.06% | [+0.3686, +0.4341] | [+0.3686, +0.4341] |
| F1|YES|3PM|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|AST|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | -26.58% | [-1.0000, +0.5228] | [-1.0000, +0.5228] |
| F1|YES|AST|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 1 | +32.56% | [+0.3256, +0.3256] | [+0.3256, +0.3256] |
| F1|YES|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | -51.50% | [-1.0000, +0.4254] | [-1.0000, +0.4254] |
| F1|YES|AST|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | +28.46% | [+0.2846, +0.2846] | [+0.2846, +0.2846] |
| F1|YES|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | -29.41% | [-1.0000, +0.3771] | [-1.0000, +0.3771] |
| F1|YES|AST|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 2 | -27.79% | [-1.0000, +0.4665] | [-1.0000, +0.4665] |
| F1|YES|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | +37.77% | [+0.3056, +0.4581] | [+0.3056, +0.4581] |
| F1|YES|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | -54.75% | [-1.0000, +0.4070] | [-1.0000, +0.4070] |
| F1|YES|AST|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | -27.02% | [-1.0000, +0.4176] | [-1.0000, +0.4176] |
| F1|YES|AST|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +40.99% | [+0.4099, +0.4099] | [+0.4099, +0.4099] |
| F1|YES|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | +58.44% | [+0.5844, +0.5844] | [+0.5844, +0.5844] |
| F1|YES|PTS|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|PTS|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 3 | +3.55% | [-1.0000, +0.5013] | [-1.0000, +0.5013] |
| F1|YES|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 5 | -9.74% | [-1.0000, +0.5673] | [-1.0000, +0.2202] |
| F1|YES|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 9 | +3.99% | [-0.3589, +0.3829] | [-0.3981, +0.3719] |
| F1|YES|PTS|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | +18.54% | [+0.1854, +0.1854] | [+0.1854, +0.1854] |
| F1|YES|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 6 | -29.64% | [-0.7832, +0.2907] | [-0.7858, +0.3669] |
| F1|YES|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 8 | -1.18% | [-0.6034, +0.5584] | [-0.6011, +0.5610] |
| F1|YES|PTS|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 3 | -48.31% | [-1.0000, +0.4571] | [-1.0000, +0.4571] |
| F1|YES|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -22.38% | [-1.0000, +0.5534] | [-1.0000, +0.5534] |
| F1|YES|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 4 | +8.73% | [-0.6239, +0.5330] | [-0.6239, +0.5330] |
| F1|YES|PTS|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|PTS|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 2 | -21.35% | [-0.2135, -0.2135] | [-0.2135, -0.2135] |
| F1|YES|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | -3.93% | [-0.2720, +0.4123] | [-0.2720, +0.4123] |
| F1|YES|REB|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | +44.28% | [+0.4428, +0.4428] | [+0.4428, +0.4428] |
| F1|YES|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -32.87% | [-1.0000, +0.3244] | [-1.0000, +0.3244] |
| F1|YES|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | -4.03% | [-1.0000, +0.4686] | [-1.0000, +0.4686] |
| F1|YES|REB|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 2 | -26.30% | [-1.0000, +0.4910] | [-1.0000, +0.4910] |
| F1|YES|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F1|YES|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 6 | -6.55% | [-0.5431, +0.3913] | [-0.5431, +0.3979] |
| F1|YES|REB|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 2 | -26.26% | [-1.0000, +0.4814] | [-1.0000, +0.4814] |
| F1|YES|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 4 | -25.49% | [-1.0000, +0.5063] | [-1.0000, +0.5063] |
| F1|YES|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 7 | -40.67% | [-0.8108, +0.0330] | [-0.8108, +0.0330] |
| F1|YES|REB|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 1 | +36.29% | [+0.3629, +0.3629] | [+0.3629, +0.3629] |
| F1|YES|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F1|YES|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | +36.78% | [+0.3480, +0.4091] | [+0.3480, +0.4091] |
| F1|YES|REB|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | +46.65% | [+0.4665, +0.4665] | [+0.4665, +0.4665] |
| F1|YES|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +44.98% | [+0.4498, +0.4498] | [+0.4498, +0.4498] |
| F1|YES|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 4 | +8.07% | [-1.0000, +0.4438] | [-1.0000, +0.4338] |
| F1|YES|REB|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|NO|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 5 | -20.57% | [-1.0000, +0.3795] | [-1.0000, +0.3795] |
| F2|NO|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 8 | -14.23% | [-0.7004, +0.4102] | [-0.6406, +0.4113] |
| F2|NO|3PM|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|NO|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 7 | +11.56% | [-0.4626, +0.3294] | [-0.4626, +0.3294] |
| F2|NO|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 13 | -17.85% | [-0.5584, +0.1483] | [-0.5272, +0.1491] |
| F2|NO|3PM|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 1 | +35.96% | [+0.3596, +0.3596] | [+0.3596, +0.3596] |
| F2|NO|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 6 | -33.48% | [-1.0000, +0.1836] | [-1.0000, +0.1751] |
| F2|NO|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 27 | +0.45% | [-0.2509, +0.2142] | [-0.2523, +0.2197] |
| F2|NO|3PM|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 2 | +43.89% | [+0.4294, +0.4486] | [+0.4294, +0.4486] |
| F2|NO|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 10 | -21.58% | [-0.5687, +0.1537] | [-0.6004, +0.1541] |
| F2|NO|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 30 | -15.90% | [-0.4287, +0.0682] | [-0.4194, +0.0529] |
| F2|NO|3PM|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 3 | +30.17% | [+0.2620, +0.3325] | [+0.2620, +0.3325] |
| F2|NO|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 4 | +37.15% | [+0.3058, +0.4150] | [+0.3058, +0.4150] |
| F2|NO|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 5 | -21.07% | [-0.6618, +0.3013] | [-0.6618, +0.3013] |
| F2|NO|3PM|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|NO|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 4 | -2.28% | [-1.0000, +0.2855] | [-1.0000, +0.2855] |
| F2|NO|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 12 | -3.00% | [-0.2900, +0.1800] | [-0.2846, +0.1864] |
| F2|NO|3PM|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 4 | -2.63% | [-1.0000, +0.3652] | [-0.5678, +0.3652] |
| F2|NO|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 11 | +2.82% | [-0.3635, +0.4247] | [-0.3903, +0.4275] |
| F2|NO|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 13 | +6.23% | [-0.3220, +0.4165] | [-0.3251, +0.4203] |
| F2|NO|AST|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | +29.58% | [+0.2958, +0.2958] | [+0.2958, +0.2958] |
| F2|NO|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 12 | +5.35% | [-0.2601, +0.3214] | [-0.2593, +0.3346] |
| F2|NO|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 15 | -3.38% | [-0.4567, +0.2508] | [-0.4542, +0.2614] |
| F2|NO|AST|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 3 | +39.92% | [+0.2958, +0.4637] | [+0.2958, +0.4637] |
| F2|NO|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 4 | -1.85% | [-0.6656, +0.3584] | [-0.6654, +0.3584] |
| F2|NO|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 52 | -26.01% | [-0.4251, -0.0957] | [-0.4141, -0.0962] |
| F2|NO|AST|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 8 | +4.61% | [-0.2944, +0.3635] | [-0.3721, +0.3787] |
| F2|NO|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 13 | +13.37% | [-0.1091, +0.3349] | [-0.0952, +0.3398] |
| F2|NO|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 47 | +1.33% | [-0.1582, +0.1796] | [-0.1972, +0.1853] |
| F2|NO|AST|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 5 | +5.16% | [-0.4730, +0.3617] | [-0.4758, +0.3617] |
| F2|NO|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 6 | +11.04% | [-0.2007, +0.4466] | [-0.2007, +0.4590] |
| F2|NO|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 14 | -41.88% | [-0.8019, -0.0063] | [-0.7434, +0.0095] |
| F2|NO|AST|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 4 | +31.05% | [+0.2667, +0.4242] | [+0.2667, +0.4242] |
| F2|NO|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | -9.03% | [-1.0000, +0.4006] | [-1.0000, +0.4006] |
| F2|NO|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 16 | +19.68% | [-0.0464, +0.3718] | [-0.0178, +0.3693] |
| F2|NO|AST|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 2 | +43.78% | [+0.3650, +0.5189] | [+0.3650, +0.5189] |
| F2|NO|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 29 | -1.38% | [-0.3927, +0.2989] | [-0.3668, +0.2998] |
| F2|NO|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 50 | -25.08% | [-0.4693, -0.0261] | [-0.4578, -0.0293] |
| F2|NO|PTS|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 6 | +37.17% | [+0.2799, +0.4228] | [+0.2799, +0.4228] |
| F2|NO|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 55 | -8.79% | [-0.3685, +0.1762] | [-0.3683, +0.1685] |
| F2|NO|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 85 | -0.90% | [-0.1315, +0.1205] | [-0.1249, +0.1079] |
| F2|NO|PTS|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 8 | +4.05% | [-1.0000, +0.3894] | [-1.0000, +0.3894] |
| F2|NO|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 35 | -33.40% | [-0.5589, -0.0727] | [-0.5801, -0.0461] |
| F2|NO|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 195 | -27.06% | [-0.3962, -0.1395] | [-0.3785, -0.1586] |
| F2|NO|PTS|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 40 | -14.16% | [-0.3062, +0.1114] | [-0.3052, +0.0636] |
| F2|NO|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 45 | +13.71% | [-0.0629, +0.3357] | [-0.0481, +0.3174] |
| F2|NO|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 179 | +0.96% | [-0.1089, +0.1194] | [-0.1072, +0.1111] |
| F2|NO|PTS|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 37 | +7.78% | [-0.1716, +0.3531] | [-0.1495, +0.3559] |
| F2|NO|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 32 | -20.25% | [-0.4537, +0.0862] | [-0.4191, +0.0868] |
| F2|NO|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 51 | -41.82% | [-0.6099, -0.1904] | [-0.6169, -0.2066] |
| F2|NO|PTS|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 27 | -9.07% | [-0.6210, +0.3569] | [-0.5998, +0.3687] |
| F2|NO|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 26 | -2.67% | [-0.3272, +0.2995] | [-0.3282, +0.2924] |
| F2|NO|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 76 | +20.51% | [+0.0423, +0.3558] | [+0.0359, +0.3542] |
| F2|NO|PTS|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 14 | +20.73% | [-0.3106, +0.4109] | [-0.3310, +0.4320] |
| F2|NO|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 7 | -2.90% | [-0.5003, +0.3761] | [-0.5011, +0.3945] |
| F2|NO|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 21 | +8.21% | [-0.2473, +0.4008] | [-0.2141, +0.4038] |
| F2|NO|REB|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 2 | -28.77% | [-1.0000, +0.4098] | [-1.0000, +0.4098] |
| F2|NO|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 16 | -30.69% | [-0.7348, +0.0028] | [-0.6946, +0.0270] |
| F2|NO|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 35 | +4.02% | [-0.1992, +0.2121] | [-0.1850, +0.2313] |
| F2|NO|REB|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 3 | +46.36% | [+0.4294, +0.5371] | [+0.4294, +0.5371] |
| F2|NO|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 5 | -46.13% | [-1.0000, +0.0311] | [-1.0000, +0.0311] |
| F2|NO|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 63 | -20.99% | [-0.3771, -0.0435] | [-0.3759, -0.0455] |
| F2|NO|REB|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 11 | +21.95% | [-0.1027, +0.3487] | [-0.0635, +0.3518] |
| F2|NO|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 12 | -22.28% | [-0.5575, +0.0262] | [-0.6004, +0.0262] |
| F2|NO|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 82 | +12.92% | [+0.0221, +0.2350] | [+0.0038, +0.2278] |
| F2|NO|REB|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 15 | -28.62% | [-0.4900, -0.0067] | [-0.5167, -0.0039] |
| F2|NO|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 7 | +15.84% | [-0.1723, +0.4214] | [-0.1723, +0.4213] |
| F2|NO|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 11 | -36.43% | [-0.7182, -0.0359] | [-0.7063, -0.0213] |
| F2|NO|REB|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 5 | -43.98% | [-1.0000, +0.1712] | [-1.0000, +0.1718] |
| F2|NO|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 14 | -9.29% | [-0.5362, +0.2795] | [-0.5427, +0.2565] |
| F2|NO|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 26 | +7.51% | [-0.1863, +0.2745] | [-0.1740, +0.2893] |
| F2|NO|REB|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 6 | -27.15% | [-0.7565, +0.1967] | [-0.7565, +0.2109] |
| F2|YES|3PM|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | +32.54% | [+0.2639, +0.3933] | [+0.2639, +0.3933] |
| F2|YES|3PM|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | -34.55% | [-1.0000, +0.3323] | [-1.0000, +0.3323] |
| F2|YES|3PM|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|3PM|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | +30.61% | [+0.3036, +0.3086] | [+0.3036, +0.3086] |
| F2|YES|3PM|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 13 | +5.60% | [-0.2580, +0.3461] | [-0.2148, +0.2880] |
| F2|YES|3PM|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 2 | +37.04% | [+0.3704, +0.3704] | [+0.3704, +0.3704] |
| F2|YES|3PM|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | +40.63% | [+0.4044, +0.4081] | [+0.4044, +0.4081] |
| F2|YES|3PM|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|3PM|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 4 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|3PM|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 1 | +30.34% | [+0.3034, +0.3034] | [+0.3034, +0.3034] |
| F2|YES|AST|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +39.85% | [+0.3985, +0.3985] | [+0.3985, +0.3985] |
| F2|YES|AST|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | -2.74% | [-1.0000, +0.4557] | [-1.0000, +0.4557] |
| F2|YES|AST|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|AST|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 4 | +1.14% | [-0.6830, +0.4714] | [-0.6830, +0.4714] |
| F2|YES|AST|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 4 | -27.40% | [-1.0000, +0.4101] | [-1.0000, +0.4101] |
| F2|YES|AST|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|AST|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | +33.71% | [+0.2695, +0.3737] | [+0.2695, +0.3737] |
| F2|YES|AST|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 7 | -18.41% | [-0.6058, +0.2894] | [-0.6043, +0.2385] |
| F2|YES|AST|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 2 | -28.34% | [-1.0000, +0.3907] | [-1.0000, +0.3907] |
| F2|YES|AST|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|AST|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 11 | -47.27% | [-0.8669, +0.0084] | [-0.8674, +0.0049] |
| F2|YES|AST|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|AST|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +54.06% | [+0.5406, +0.5406] | [+0.5406, +0.5406] |
| F2|YES|AST|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|AST|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|AST|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +44.28% | [+0.4428, +0.4428] | [+0.4428, +0.4428] |
| F2|YES|AST|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|AST|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|PTS|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +55.19% | [+0.5519, +0.5519] | [+0.5519, +0.5519] |
| F2|YES|PTS|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | +54.19% | [+0.5197, +0.5648] | [+0.5197, +0.5648] |
| F2|YES|PTS|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|PTS|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 11 | +14.08% | [-0.2102, +0.4088] | [-0.2086, +0.4088] |
| F2|YES|PTS|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 8 | +1.07% | [-0.6010, +0.6245] | [-0.7687, +0.4606] |
| F2|YES|PTS|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 1 | +47.85% | [+0.4785, +0.4785] | [+0.4785, +0.4785] |
| F2|YES|PTS|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 2 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|PTS|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 8 | -1.11% | [-0.6037, +0.5187] | [-0.5601, +0.4062] |
| F2|YES|PTS|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 5 | +30.58% | [-0.0545, +0.6410] | [-0.0545, +0.6410] |
| F2|YES|PTS|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 4 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|PTS|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 31 | -29.48% | [-0.5929, -0.0001] | [-0.5694, +0.0011] |
| F2|YES|PTS|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 7 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|PTS|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +56.43% | [+0.5643, +0.5643] | [+0.5643, +0.5643] |
| F2|YES|PTS|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 2 | +66.72% | [+0.5803, +0.7642] | [+0.5803, +0.7642] |
| F2|YES|PTS|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|PTS|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 3 | -1.66% | [-1.0000, +0.5443] | [-1.0000, +0.5443] |
| F2|YES|PTS|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 6 | -21.81% | [-0.7368, +0.3405] | [-0.7514, +0.3629] |
| F2|YES|PTS|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 4 | -21.46% | [-1.0000, +0.5319] | [-1.0000, +0.5319] |
| F2|YES|REB|home_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +47.02% | [+0.4702, +0.4702] | [+0.4702, +0.4702] |
| F2|YES|REB|home_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 5 | +50.22% | [+0.4773, +0.5572] | [+0.4773, +0.5572] |
| F2|YES|REB|home_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | +50.69% | [+0.5069, +0.5069] | [+0.5069, +0.5069] |
| F2|YES|REB|home_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|REB|home_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | -52.01% | [-1.0000, +0.3886] | [-1.0000, -0.0511] |
| F2|YES|REB|home_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 4 | -64.34% | [-1.0000, -0.3014] | [-1.0000, -0.3014] |
| F2|YES|REB|not_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|REB|not_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 11 | -19.42% | [-0.6340, +0.2401] | [-0.6052, +0.3166] |
| F2|YES|REB|not_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | -100.00% | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| F2|YES|REB|not_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 0 | NA | NA | NA |
| F2|YES|REB|not_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 14 | -37.01% | [-0.7066, -0.0350] | [-0.6893, -0.0028] |
| F2|YES|REB|not_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 1 | +47.35% | [+0.4735, +0.4735] | [+0.4735, +0.4735] |
| F2|YES|REB|road_b2b|hi_min|opp_not_rested_alsob2b | 3.40c | replace | 1 | +52.98% | [+0.5298, +0.5298] | [+0.5298, +0.5298] |
| F2|YES|REB|road_b2b|hi_min|opp_not_rested_not_b2b | 3.40c | replace | 3 | +48.92% | [+0.3910, +0.5437] | [+0.3910, +0.5437] |
| F2|YES|REB|road_b2b|hi_min|opp_rested_not_b2b | 3.40c | replace | 1 | +44.22% | [+0.4422, +0.4422] | [+0.4422, +0.4422] |
| F2|YES|REB|road_b2b|lo_min|opp_not_rested_alsob2b | 3.40c | replace | 5 | -40.18% | [-1.0000, +0.2354] | [-1.0000, +0.2356] |
| F2|YES|REB|road_b2b|lo_min|opp_not_rested_not_b2b | 3.40c | replace | 4 | -63.60% | [-1.0000, +0.5330] | [-1.0000, +0.1294] |
| F2|YES|REB|road_b2b|lo_min|opp_rested_not_b2b | 3.40c | replace | 0 | NA | NA | NA |

## 4. Gates

- **EDGE gate:** FAIL; cells=0
- **DEPLOYABLE_FIX gate:** FAIL; cells=0
- **STRESS-ROBUST (q90 replace) gate:** FAIL; cells=0
- Full multiplicity family=9148, BH q<=0.05=2127, Holm q<=0.05=0

## 5. Limitations
- Historical entry asks are consensus no-vig snapshot probabilities plus recorded Kalshi ask-over-fair markup (window attach), not executable Kalshi order-book asks.
- Gap stress replaces the ask with fair + gap at gap in {0,2.0,3.40,3.68,4.01}c; mode=replace keeps the historical trade set, add_extra recomputes the trade set under the stressed ask.
- F1/F2 use the strict chronological walk-forward (train/test season split) with zero gid/date overlap; Nov 28-29 excluded from fitting and evaluation.
- F3 Dec-2026 is a zero-refit sanity check (model fit on all pre-2026 legs, predicted on the forward parquet); base-only strat dims (min, home, b2b, opp rest) are unavailable in the forward file.
- Exact Kalshi fees are used; no liquidity/depth haircut is applied.
- BH and Holm are applied over the full family of all registered p-values (cells, historical taker/maker, gap scenarios).
