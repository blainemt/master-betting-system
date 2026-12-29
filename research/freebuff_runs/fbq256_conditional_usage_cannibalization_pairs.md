# FBQ-256 — Conditional High-Usage Teammate Cannibalization Pairs & 3-Leg YNN Anchors

## Verdict
**NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, DEPLOYABLE_FIX_loose_ci_gt_1=True).

## Hypothesis and design
Extrapolating FBQ-228: unconditional NBA teammate YES+NO pairs showed negative over-over phi and joint lift 1.05-1.08, too small to beat vig + RFQ haircut + fees. This study tests whether conditioning on high combined prior usage (shot/rebound budget), low-total/slow-pace, close spread (no blowout bench risk), and teammate absence amplifies lift toward >=1.12 and clears fees/haircuts. It also tests 3-leg YNN triples anchored on the three highest prior-usage teammates.

## Data and fixed walk-forward folds
- Leg panel: `fbq015_legs.parquet` NBA, 73146 wide two-sided player-games, 1284 games; Nov 28-29 excluded (1594 rows); YES/NO hit consistency mismatches=0.
- Player usage/rebound shares: `data/nba_factors/player_features.pkl` (2023-24..2025-26), strictly lagged rolling last 10 appearances (min 3), shifted one appearance and forward-filled to later team games. Shares: FGA / team FGA (points family), REB / team REB (rebounds family), plus usage units (FGA+0.44*FTA+TOV)/team. Prompt-listed `data/player_box_2023..2027.parquet` are CBB files in `data/cbb`; the NBA box panel above was used.
- Usage gid coverage=1.000, usage key coverage of legs=1.000.
- **F1:** train 2023-24 -> test 2024-25. **F2:** train 2023-24..2024-25 -> test 2025-26. Zero gid overlap verified in calibration: F1 overlap=0, F2 overlap=0.
- **F3:** Dec 2026 NBA real-ask forward legs (zero-refit; F2 Platt and F2 train usage thresholds). Team/event mapping from `corr_legs.parquet`; game total/spread from pregame ESPN/DraftKings scoreboard odds where present. F1/F2 total_proxy is pace_game (~100); F3 pregame overUnder is total points (~224). F3 total tertile labels therefore use F3 relative tertiles of available pregame totals; F2 usage-quartile thresholds and F2 Platt calibration stay fixed (zero refit).
- Empirical RFQ haircut (FBQ-228 method, n_legs<=10 median): h_emp=0.9660 (n=10); all-fill median=0.6292.
- Combo price = clip(leg ask product / H, 0.01, 0.99). Exact Kalshi fees: taker 0.07, maker 0.0175. Primary h_emp; stress H grid {0.7705, 0.85, 1.00}.

## Unconditional reproduction of FBQ-228
| Family | Fold | n | lift | lift CI gid | lift CI date | over-over phi |
|---|---|---:|---:|---|---|---:|
| `nba_pts_pts_yn` | F1 | 21663 | 1.0545 | [1.0215, 1.0900] | [1.0196, 1.0930] | -0.0419 |
| `nba_pts_pts_yn` | F2 | 20706 | 1.0827 | [1.0480, 1.1193] | [1.0446, 1.1185] | -0.0415 |
| `nba_reb_reb_yn` | F1 | 21184 | 1.0238 | [0.9920, 1.0581] | [0.9877, 1.0617] | -0.0326 |
| `nba_reb_reb_yn` | F2 | 19776 | 0.9972 | [0.9656, 1.0330] | [0.9637, 1.0329] | -0.0137 |
| `nba_pts_pts_pts_ynn` | F1 | 832 | 0.9472 | [0.7721, 1.1165] | [0.7747, 1.1260] | -0.0541 |
| `nba_pts_pts_pts_ynn` | F2 | 815 | 1.1087 | [0.9310, 1.3178] | [0.9227, 1.2930] | -0.0421 |

## Conditional OOS cells (top results by lift and positive ROI)
### `nba_pts_pts_yn`
**F1** (n_test=21663, usage_available=20420); cells evaluated=24
| Cell | n | lift | lift CI gid | lift CI date | phi | ROI taker h_emp | CI gid | CI date | ROI taker H=1.0 |
|---|---:|---:|---|---|---:|---:|---|---|---:|
| Q4_SPR_TIGHT | 1767 | 1.1599 | [1.0611, 1.2583] | [1.0571, 1.2587] | -0.1018 | -0.0798 | [-0.1581, -0.0025] | [-0.1613, -0.0014] | -0.0495 |
| Q4_TOT_LOW_SPR_TIGHT | 1007 | 1.1597 | [1.0285, 1.3070] | [1.0159, 1.3034] | -0.1005 | -0.08 | [-0.1841, 0.0367] | [-0.1935, 0.0334] | -0.0498 |
| Q4_TOT_HIGH | 648 | 1.1479 | [0.9921, 1.3191] | [0.9830, 1.3269] | -0.0839 | -0.0894 | [-0.2135, 0.0460] | [-0.2202, 0.0521] | -0.0595 |
| Q4_TOT_LOW | 2377 | 1.1400 | [1.0563, 1.2161] | [1.0561, 1.2205] | -0.0957 | -0.0954 | [-0.1624, -0.0353] | [-0.1623, -0.0318] | -0.0657 |
| Q4_TOT_LOW_SPR_TIGHT_THIN_1 | 524 | 1.1361 | [0.9411, 1.3244] | [0.9297, 1.3304] | -0.1155 | -0.0982 | [-0.2525, 0.0515] | [-0.2615, 0.0566] | -0.0685 |
| Q4_SPR_MID | 795 | 1.1326 | [0.9978, 1.2555] | [1.0078, 1.2551] | -0.0614 | -0.1013 | [-0.2086, -0.0040] | [-0.2007, -0.0038] | -0.0717 |
| Q4_THIN_0 | 2147 | 1.1317 | [1.0396, 1.2225] | [1.0387, 1.2216] | -0.0713 | -0.1023 | [-0.1753, -0.0302] | [-0.1766, -0.0311] | -0.0729 |
| Q4 | 4596 | 1.1182 | [1.0624, 1.1752] | [1.0592, 1.1767] | -0.0794 | -0.1128 | [-0.1570, -0.0676] | [-0.1593, -0.0663] | -0.0837 |
| Q4_THIN_1 | 2449 | 1.1065 | [1.0313, 1.1768] | [1.0315, 1.1732] | -0.0894 | -0.1219 | [-0.1820, -0.0660] | [-0.1812, -0.0689] | -0.0931 |
| TOP2_USAGE | 449 | 1.1062 | [0.9442, 1.2680] | [0.9540, 1.2779] | -0.0437 | -0.1222 | [-0.2503, 0.0067] | [-0.2428, 0.0142] | -0.0934 |

**F2** (n_test=20706, usage_available=19442); cells evaluated=24
| Cell | n | lift | lift CI gid | lift CI date | phi | ROI taker h_emp | CI gid | CI date | ROI taker H=1.0 |
|---|---:|---:|---|---|---:|---:|---|---|---:|
| Q4_TOT_LOW_SPR_TIGHT | 363 | 1.2302 | [0.9657, 1.4875] | [0.9354, 1.5053] | -0.0863 | -0.021 | [-0.2320, 0.1827] | [-0.2553, 0.1983] | 0.0112 |
| Q4_TOT_LOW_SPR_TIGHT_THIN_1 | 170 | 1.2151 | [0.8656, 1.5488] | [0.9074, 1.5411] | -0.1161 | -0.0323 | [-0.3105, 0.2328] | [-0.2774, 0.2276] | -0.0005 |
| Q4_TOT_LOW | 945 | 1.2120 | [1.0557, 1.3779] | [1.0492, 1.3803] | -0.1052 | -0.0358 | [-0.1604, 0.0961] | [-0.1655, 0.0980] | -0.0041 |
| SPR_WIDE | 7987 | 1.1362 | [1.0830, 1.1897] | [1.0801, 1.1923] | -0.0512 | -0.0966 | [-0.1390, -0.0542] | [-0.1412, -0.0522] | -0.0669 |
| Q4_SPR_WIDE | 1688 | 1.1198 | [1.0083, 1.2369] | [1.0109, 1.2134] | -0.0737 | -0.1094 | [-0.1981, -0.0163] | [-0.1959, -0.0351] | -0.0801 |
| Q1 | 4802 | 1.1172 | [1.0558, 1.1829] | [1.0541, 1.1770] | -0.0478 | -0.1116 | [-0.1606, -0.0594] | [-0.1614, -0.0642] | -0.0824 |
| Q4_THIN_0 | 2245 | 1.1141 | [1.0142, 1.2107] | [1.0181, 1.2129] | -0.0587 | -0.1138 | [-0.1933, -0.0372] | [-0.1905, -0.0351] | -0.0847 |
| TOT_MID | 7061 | 1.1137 | [1.0532, 1.1700] | [1.0575, 1.1766] | -0.0273 | -0.1145 | [-0.1628, -0.0698] | [-0.1592, -0.0646] | -0.0854 |
| THIN_1 | 12025 | 1.0941 | [1.0502, 1.1363] | [1.0436, 1.1414] | -0.0494 | -0.1298 | [-0.1647, -0.0965] | [-0.1700, -0.0922] | -0.1013 |
| TOT_LOW | 4168 | 1.0906 | [1.0128, 1.1623] | [1.0103, 1.1654] | -0.0474 | -0.133 | [-0.1945, -0.0762] | [-0.1963, -0.0733] | -0.1045 |
| Q4 | 4561 | 1.0833 | [1.0202, 1.1569] | [1.0167, 1.1551] | -0.0471 | -0.1384 | [-0.1884, -0.0800] | [-0.1912, -0.0814] | -0.1101 |
| Q4_THIN_1 | 2316 | 1.0533 | [0.9761, 1.1375] | [0.9670, 1.1479] | -0.0357 | -0.1623 | [-0.2238, -0.0952] | [-0.2310, -0.0870] | -0.1348 |
| TOP2_USAGE | 496 | 1.0105 | [0.8620, 1.1634] | [0.8604, 1.1705] | -0.0083 | -0.1966 | [-0.3145, -0.0753] | [-0.3162, -0.0690] | -0.1703 |

### `nba_reb_reb_yn`
**F1** (n_test=21184, usage_available=19966); cells evaluated=24
| Cell | n | lift | lift CI gid | lift CI date | phi | ROI taker h_emp | CI gid | CI date | ROI taker H=1.0 |
|---|---:|---:|---|---|---:|---:|---|---|---:|
| Q4_SPR_WIDE | 2161 | 1.1016 | [1.0137, 1.1939] | [1.0094, 1.1983] | -0.0638 | -0.126 | [-0.1954, -0.0537] | [-0.1997, -0.0484] | -0.0973 |
| Q4_TOT_LOW | 2292 | 1.0965 | [1.0039, 1.1910] | [1.0008, 1.1909] | -0.0743 | -0.1299 | [-0.2034, -0.0545] | [-0.2062, -0.0544] | -0.1013 |
| Q4_TOT_LOW_SPR_TIGHT_THIN_1 | 529 | 1.0848 | [0.9071, 1.2679] | [0.9200, 1.2570] | -0.1116 | -0.1401 | [-0.2793, 0.0052] | [-0.2697, -0.0042] | -0.1118 |
| Q1 | 5091 | 1.0712 | [1.0102, 1.1324] | [1.0098, 1.1353] | -0.0294 | -0.1519 | [-0.1999, -0.1035] | [-0.2005, -0.1007] | -0.1241 |
| SPR_MID | 3711 | 1.0689 | [0.9741, 1.1576] | [0.9903, 1.1472] | -0.0523 | -0.1532 | [-0.2284, -0.0834] | [-0.2164, -0.0917] | -0.1254 |
| TOP2_USAGE | 448 | 1.0642 | [0.9030, 1.2193] | [0.9247, 1.2097] | -0.0448 | -0.1545 | [-0.2826, -0.0312] | [-0.2658, -0.0394] | -0.1267 |
| Q4_THIN_1 | 2738 | 1.0642 | [0.9850, 1.1377] | [0.9818, 1.1493] | -0.0691 | -0.1556 | [-0.2183, -0.0971] | [-0.2208, -0.0880] | -0.1279 |
| Q4 | 4854 | 1.0500 | [0.9880, 1.1127] | [0.9922, 1.1104] | -0.0507 | -0.1667 | [-0.2159, -0.1166] | [-0.2125, -0.1184] | -0.1393 |
| Q4_TOT_LOW_SPR_TIGHT | 954 | 1.0421 | [0.9107, 1.1790] | [0.9131, 1.1642] | -0.0639 | -0.1728 | [-0.2779, -0.0643] | [-0.2757, -0.0768] | -0.1456 |
| Q4_SPR_MID | 830 | 1.0370 | [0.8810, 1.1931] | [0.8784, 1.1861] | -0.0389 | -0.1771 | [-0.3002, -0.0544] | [-0.3033, -0.0586] | -0.1501 |

**F2** (n_test=19776, usage_available=18536); cells evaluated=24
| Cell | n | lift | lift CI gid | lift CI date | phi | ROI taker h_emp | CI gid | CI date | ROI taker H=1.0 |
|---|---:|---:|---|---|---:|---:|---|---|---:|
| Q4_TOT_LOW_SPR_TIGHT | 307 | 1.1415 | [0.8971, 1.3590] | [0.8989, 1.3854] | -0.001 | -0.0923 | [-0.2857, 0.0797] | [-0.2846, 0.1014] | -0.0625 |
| Q4_TOT_LOW_SPR_TIGHT_THIN_1 | 142 | 1.1108 | [0.7686, 1.4725] | [0.7974, 1.4663] | -0.0021 | -0.117 | [-0.3869, 0.1675] | [-0.3646, 0.1638] | -0.088 |
| Q4_THIN_0 | 2025 | 1.0855 | [0.9930, 1.1816] | [0.9762, 1.1895] | -0.0254 | -0.1398 | [-0.2130, -0.0632] | [-0.2262, -0.0575] | -0.1116 |
| TOP2_USAGE | 496 | 1.0798 | [0.9232, 1.2459] | [0.9276, 1.2460] | -0.0974 | -0.1459 | [-0.2695, -0.0141] | [-0.2663, -0.0141] | -0.1179 |
| Q4_TOT_LOW | 830 | 1.0724 | [0.9316, 1.2278] | [0.9270, 1.2250] | -0.0057 | -0.1489 | [-0.2604, -0.0258] | [-0.2643, -0.0286] | -0.1209 |
| Q4_TOT_MID | 1453 | 1.0563 | [0.9571, 1.1582] | [0.9558, 1.1633] | -0.0615 | -0.1626 | [-0.2416, -0.0821] | [-0.2422, -0.0776] | -0.1351 |
| Q4_SPR_TIGHT | 1917 | 1.0400 | [0.9450, 1.1326] | [0.9548, 1.1232] | -0.0294 | -0.1749 | [-0.2499, -0.1022] | [-0.2423, -0.1095] | -0.1478 |
| TOT_LOW | 3919 | 1.0361 | [0.9579, 1.1119] | [0.9601, 1.1140] | -0.0205 | -0.1778 | [-0.2399, -0.1167] | [-0.2375, -0.1166] | -0.1508 |
| SPR_MID | 3730 | 1.0227 | [0.9487, 1.0959] | [0.9475, 1.1067] | -0.0245 | -0.1894 | [-0.2484, -0.1308] | [-0.2485, -0.1229] | -0.1628 |
| THIN_0 | 8462 | 1.0166 | [0.9614, 1.0655] | [0.9649, 1.0697] | -0.0148 | -0.1945 | [-0.2379, -0.1557] | [-0.2351, -0.1524] | -0.168 |
| Q4 | 4443 | 1.0117 | [0.9497, 1.0696] | [0.9546, 1.0672] | -0.0101 | -0.198 | [-0.2467, -0.1524] | [-0.2434, -0.1540] | -0.1717 |
| Q4_THIN_1 | 2418 | 0.9502 | [0.8725, 1.0283] | [0.8715, 1.0317] | 0.0026 | -0.2466 | [-0.3079, -0.1848] | [-0.3084, -0.1818] | -0.2219 |

### `nba_pts_pts_pts_ynn`
**F1** (n_test=832, usage_available=832); cells evaluated=21
| Cell | n | lift | lift CI gid | lift CI date | phi | ROI taker h_emp | CI gid | CI date | ROI taker H=1.0 |
|---|---:|---:|---|---|---:|---:|---|---|---:|
| Q4_TOT_MID | 55 | 1.4528 | [0.7151, 2.3442] | [0.7488, 2.2298] | -0.1054 | 0.0796 | [-0.4683, 0.7423] | [-0.4438, 0.6579] | 0.1188 |
| Q4_THIN_1 | 83 | 1.1602 | [0.5921, 1.7393] | [0.6438, 1.7913] | -0.1237 | -0.1392 | [-0.5590, 0.2897] | [-0.5213, 0.3289] | -0.1064 |
| Q4_SPR_TIGHT | 79 | 1.1317 | [0.5527, 1.7339] | [0.5686, 1.7725] | -0.1473 | -0.1596 | [-0.5896, 0.2855] | [-0.5782, 0.3179] | -0.1299 |
| Q3 | 146 | 1.1197 | [0.6815, 1.6357] | [0.6993, 1.5541] | -0.0769 | -0.17 | [-0.4945, 0.2131] | [-0.4816, 0.1507] | -0.1405 |
| TOT_MID | 298 | 1.0769 | [0.7882, 1.3980] | [0.7945, 1.4164] | -0.012 | -0.2002 | [-0.4149, 0.0380] | [-0.4095, 0.0517] | -0.1709 |
| SPR_TIGHT | 315 | 1.0762 | [0.7668, 1.3661] | [0.7955, 1.3758] | -0.0663 | -0.1997 | [-0.4292, 0.0163] | [-0.4079, 0.0218] | -0.1717 |
| THIN_1 | 548 | 1.0117 | [0.8038, 1.2232] | [0.8242, 1.2226] | -0.0493 | -0.2482 | [-0.4028, -0.0911] | [-0.3880, -0.0918] | -0.2209 |
| Q4 | 178 | 0.9944 | [0.6236, 1.3996] | [0.6346, 1.4047] | -0.1084 | -0.2608 | [-0.5368, 0.0415] | [-0.5284, 0.0434] | -0.2344 |
| SPR_MID | 146 | 0.9892 | [0.5950, 1.4354] | [0.5839, 1.4690] | -0.1331 | -0.2668 | [-0.5586, 0.0619] | [-0.5677, 0.0864] | -0.2383 |
| Q2 | 199 | 0.9691 | [0.5935, 1.3786] | [0.6082, 1.3707] | -0.0572 | -0.2793 | [-0.5595, 0.0262] | [-0.5481, 0.0197] | -0.2533 |
| Q4_TOT_LOW_SPR_TIGHT | 50 | 0.9682 | [0.3399, 1.6871] | [0.1977, 1.8178] | -0.1186 | -0.28 | [-0.7473, 0.2533] | [-0.8527, 0.3470] | -0.2545 |
| TOP2_USAGE | 262 | 0.8877 | [0.5891, 1.1972] | [0.5974, 1.1948] | -0.0905 | -0.3399 | [-0.5622, -0.1109] | [-0.5556, -0.1134] | -0.316 |

**F2** (n_test=815, usage_available=815); cells evaluated=18
| Cell | n | lift | lift CI gid | lift CI date | phi | ROI taker h_emp | CI gid | CI date | ROI taker H=1.0 |
|---|---:|---:|---|---|---:|---:|---|---|---:|
| Q4_SPR_TIGHT | 55 | 1.5954 | [0.8226, 2.4645] | [0.8372, 2.4301] | -0.1742 | 0.1928 | [-0.3848, 0.8458] | [-0.3730, 0.8217] | 0.2348 |
| Q4_THIN_0 | 77 | 1.4526 | [0.7371, 2.0925] | [0.8583, 2.1241] | -0.0143 | 0.0852 | [-0.4499, 0.5648] | [-0.3593, 0.5873] | 0.1236 |
| TOT_LOW | 148 | 1.3582 | [0.9121, 1.8583] | [0.8969, 1.8436] | -0.1068 | 0.0146 | [-0.3187, 0.3862] | [-0.3298, 0.3761] | 0.0489 |
| Q4 | 130 | 1.2968 | [0.8016, 1.7966] | [0.8359, 1.7791] | -0.0616 | -0.031 | [-0.4012, 0.3411] | [-0.3759, 0.3287] | 0.0024 |
| THIN_0 | 295 | 1.2474 | [0.9130, 1.5760] | [0.9406, 1.5758] | -0.0893 | -0.0673 | [-0.3176, 0.1792] | [-0.2972, 0.1788] | -0.0355 |
| Q2 | 226 | 1.2031 | [0.8272, 1.5905] | [0.8606, 1.5695] | -0.0546 | -0.1008 | [-0.3823, 0.1871] | [-0.3570, 0.1733] | -0.0697 |
| SPR_WIDE | 325 | 1.1800 | [0.8906, 1.4573] | [0.9268, 1.4475] | -0.0344 | -0.1179 | [-0.3341, 0.0891] | [-0.3073, 0.0814] | -0.0877 |
| TOT_HIGH | 389 | 1.1294 | [0.8761, 1.4030] | [0.8680, 1.3927] | -0.0277 | -0.1556 | [-0.3453, 0.0481] | [-0.3508, 0.0418] | -0.1266 |
| SPR_TIGHT | 330 | 1.1132 | [0.8212, 1.4014] | [0.8352, 1.4259] | -0.0237 | -0.1678 | [-0.3867, 0.0475] | [-0.3755, 0.0650] | -0.1388 |
| ALL | 815 | 1.1087 | [0.9310, 1.3178] | [0.9227, 1.2930] | -0.0421 | -0.1715 | [-0.3040, -0.0145] | [-0.3108, -0.0337] | -0.1428 |
| Q4_THIN_1 | 53 | 1.0678 | [0.4378, 1.8641] | [0.3229, 2.0157] | -0.1109 | -0.2019 | [-0.6724, 0.3941] | [-0.7585, 0.5064] | -0.1756 |
| TOP2_USAGE | 287 | 0.9763 | [0.6817, 1.3011] | [0.7007, 1.2745] | -0.0353 | -0.2699 | [-0.4897, -0.0264] | [-0.4756, -0.0456] | -0.2452 |

## F3 Dec 2026 real-ask zero-refit sanity check
- Wide player-games with both quotes: 1948 across 66 games/12 dates; unresolved player names: 3; box games for lag: 299; scoreboard-odds games: 109.
- F3 uses closest available Kalshi YES quote and closest NO quote per player-market; YES legs are frequently alternative lines (alt_dist>0), so F3 is a real-ask execution sanity check, not an identical-line replication. Total/spread conditioning uses pregame ESPN/DraftKings odds where present.
### F3 `nba_pts_pts_yn` (rows=1145, cells evaluated=20)
| Cell | n | lift | phi | ROI taker h_emp | ROI taker H=1.0 |
|---|---:|---:|---:|---:|---:|
| SPR_WIDE | 220 | 1.0250 | 0.144 | 0.0228 | 0.0576 |
| Q2 | 190 | 0.9798 | 0.0424 | -0.0221 | 0.0113 |
| TOT_MID | 327 | 0.9767 | 0.0447 | -0.0245 | 0.0085 |
| Q3 | 229 | 0.9601 | -0.1284 | -0.0419 | -0.0096 |
| THIN_1 | 483 | 0.9543 | 0.0112 | -0.0477 | -0.0153 |
| Q1 | 137 | 0.9445 | 0.1987 | -0.0587 | -0.0267 |
| ALL | 1145 | 0.9228 | -0.0249 | -0.0789 | -0.0477 |
| TOT_LOW | 315 | 0.9086 | -0.0836 | -0.0928 | -0.0619 |
| Q4_TOT_MID | 82 | 0.9071 | -0.0835 | -0.0937 | -0.0628 |
| Q4_THIN_1 | 128 | 0.9049 | -0.0135 | -0.0971 | -0.0664 |

### F3 `nba_reb_reb_yn` (rows=1664, cells evaluated=21)
| Cell | n | lift | phi | ROI taker h_emp | ROI taker H=1.0 |
|---|---:|---:|---:|---:|---:|
| Q4_TOT_LOW_SPR_TIGHT | 53 | 1.1565 | 0.0631 | 0.1534 | 0.1927 |
| Q4_TOT_LOW | 85 | 1.0263 | 0.1187 | 0.0233 | 0.058 |
| Q4_THIN_0 | 140 | 0.9955 | -0.0782 | -0.0061 | 0.0278 |
| Q2 | 290 | 0.9736 | -0.0568 | -0.0287 | 0.0041 |
| TOT_LOW | 467 | 0.9527 | 0.0192 | -0.0503 | -0.018 |
| Q4_SPR_TIGHT | 157 | 0.9487 | 0.0529 | -0.0533 | -0.021 |
| Q4 | 306 | 0.9487 | 0.0265 | -0.0536 | -0.0214 |
| THIN_0 | 995 | 0.9388 | -0.0474 | -0.0638 | -0.0321 |
| SPR_WIDE | 306 | 0.9325 | -0.0234 | -0.0702 | -0.0387 |
| ALL | 1664 | 0.9199 | -0.0224 | -0.0826 | -0.0515 |

### F3 `nba_pts_pts_pts_ynn` (rows=68, cells evaluated=5)
| Cell | n | lift | phi | ROI taker h_emp | ROI taker H=1.0 |
|---|---:|---:|---:|---:|---:|
| THIN_1 | 36 | 0.9302 | -0.0626 | -0.0543 | -0.0225 |
| ALL | 68 | 0.8282 | -0.1099 | -0.1552 | -0.1267 |
| THIN_0 | 32 | 0.7297 | -0.1589 | -0.2532 | -0.228 |
| TOP2_USAGE | 27 | 0.7078 | -0.1836 | -0.2766 | -0.2522 |
| SPR_TIGHT | 32 | 0.6417 | -0.1456 | -0.3449 | -0.3227 |

## Multiplicity and pass/fail gates
- Tests: m=1620 (lift>1 and ROI>0 across cells, folds, metrics, gid/date clusters, H variants); BH q<=0.05: 0; Holm p<=0.05: 0; min BH q=0.12449089372166296; min Holm p=1.0.
- EDGE cells: none.
- DEPLOYABLE_FIX strict cells (lift>1.12 and both CIs lower > FBQ-228 unconditional lift): none.
- DEPLOYABLE_FIX loose cells (lift>1.12 and both CIs lower > 1.0): ['nba_pts_pts_yn|Q4_TOT_LOW'].
- Gate rules: EDGE = positive OOS fee/haircut-adjusted ROI with date & gid 95% CI > 0 and BH q<=0.05 in BOTH F1 and F2, and F3 non-negative, for at least one conditional cell. DEPLOYABLE FIX = conditional lift > 1.12 and CI above unconditional FBQ-228 lift in both folds. NO EDGE otherwise.

## Mechanism, limitations, and verification
- Fixed-pie teammate cannibalization is small in the unconditional pool. Conditioning on usage/total/spread/absence reduces cell sample sizes (especially for close-spread low-total high-usage cells and 3-leg triples) and increases bootstrap uncertainty; any lift amplification must survive multiplicity and cost hurdles.
- Usage shares are strictly lagged rolling shares; no same-game box information is used for usage. Teammate-absence indicator treats a top-4 prior-usage teammate missing from the game box as pregame-known roster absence.
- Historical combo prices are leg-ask products (no executable Kalshi combo asks in F1/F2); RFQ haircut comes from 2026-27 fills. F3 uses real Kalshi leg asks but YES quotes are often alternative lines (alt_dist>0).
- No SQLite database was opened; no bets, RFQs, trading APIs, or secrets; no raw prediction dumps retained.

## Five-line summary
1. OOS metric: unconditional `nba_pts_pts_yn` lift F1=1.0545 F2=1.0827; conditional cells were evaluated across Q1-Q4 usage, low/mid/high total, tight/mid/wide spread, thin rotation, and their intersections.
2. 95% CI / multiplicity: B=1000 game- and date-clustered bootstraps; m=1620 tests, BH q<=0.05=0, Holm p<=0.05=0, min BH q=0.12449089372166296.
3. Mechanism: strongest conditional cell `nba_pts_pts_yn` Q4_TOT_LOW (top usage quartile x low total) lift F1=1.1400 CI gid [1.0563, 1.2161], F2=1.2120 CI gid [1.0557, 1.3779], over-over phi -0.0957/-0.1052; post-fee taker ROI h_emp F1=-0.0954 F2=-0.0358; F3 n=78 ROI=-0.2931465325656043; no cell clears fees/haircut with BH q<=0.05.
4. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False, loose CI>1=True); F3 zero-refit real-ask check reported above.
5. Artifacts: `fbq256_conditional_usage_cannibalization_pairs.py`, `.json`, `.md`; no raw prediction dumps; no SQLite opened; Nov 28-29 excluded; zero gid overlap.
