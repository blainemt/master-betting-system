# FBQ-301: 3-Leg Offensive-Collapse Game-Script Bundles

- Generated: 2026-12-23T04:47:54-0800 | seed=3012026 | B=1000
- Read-only sources: `fs_nba_base.parquet`, `fbq189_games_clean.csv`, `corr_legs.parquet`, `rfq_fills.csv`. No SQLite opened.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 prop-pair zero-refit sanity only. Nov 28-29 excluded.
- Observed Kalshi RFQ haircut h_emp (n_legs<=10) = 0.9660 (tax 1.0351x); combo price = ask_prod / h.
- Roles from lagged t<game_date rolling stats (W=10, min=3 apps): playmaker=max lag AST, scorer=max lag PTS (distinct).
- Game-total/ATS legs: -110/-110 ask proxy; fair = train-fold logistic on total line T / underdog spread; pushes removed.
- Stratification: total terciles (train q33/q67) and spread regimes (moderate 3.5<|spread|<10, blowout |spread|>=10 per FBQ-270).

## Primary F1/F2 results

| Family | Stratum | Fold | n | games | obs q | exp L3 | L3 | super ratio | taker ROI | taker CI gid / date | maker ROI | h_crit taker |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| collapse_no | all | F1 | 864 | 433 | 0.1863 | 0.1252 | 1.4880 | 1.1097 | 0.1143 | [-0.054,0.274] / [-0.041,0.284] | 0.1237 | 0.8770 |
| collapse_no | all | F2 | 847 | 427 | 0.1712 | 0.1233 | 1.3889 | 1.1152 | 0.0270 | [-0.146,0.198] / [-0.144,0.198] | 0.0344 | 0.9446 |
| collapse_no | tercile_low | F1 | 351 | 176 | 0.1966 | 0.1195 | 1.6449 | 1.0915 | 0.1762 | [-0.074,0.442] / [-0.091,0.484] | 0.1868 | 0.8340 |
| collapse_no | tercile_low | F2 | 171 | 87 | 0.1871 | 0.1228 | 1.5238 | 1.1427 | 0.1029 | [-0.274,0.478] / [-0.250,0.504] | 0.1167 | 0.8845 |
| collapse_no | tercile_mid | F1 | 293 | 147 | 0.1877 | 0.1261 | 1.4886 | 1.1822 | 0.1262 | [-0.147,0.434] / [-0.191,0.468] | 0.1357 | 0.8680 |
| collapse_no | tercile_mid | F2 | 283 | 142 | 0.1555 | 0.1232 | 1.2621 | 1.1499 | -0.0698 | [-0.326,0.201] / [-0.316,0.217] | -0.0633 | 1.0363 |
| collapse_no | tercile_high | F1 | 220 | 110 | 0.1682 | 0.1332 | 1.2627 | 1.0503 | 0.0004 | [-0.301,0.351] / [-0.315,0.331] | 0.0080 | 0.9659 |
| collapse_no | tercile_high | F2 | 393 | 198 | 0.1756 | 0.1235 | 1.4217 | 1.0834 | 0.0635 | [-0.182,0.301] / [-0.198,0.338] | 0.0688 | 0.9161 |
| collapse_no | moderate | F1 | 432 | 217 | 0.1597 | 0.1249 | 1.2787 | 1.0601 | -0.0431 | [-0.267,0.184] / [-0.261,0.182] | -0.0358 | 1.0071 |
| collapse_no | moderate | F2 | 366 | 183 | 0.1503 | 0.1233 | 1.2184 | 1.0880 | -0.0996 | [-0.329,0.148] / [-0.337,0.150] | -0.0928 | 1.0719 |
| collapse_no | blowout | F1 | 216 | 108 | 0.2176 | 0.1265 | 1.7202 | 1.1388 | 0.2938 | [-0.013,0.655] / [-0.008,0.611] | 0.3071 | 0.7602 |
| collapse_no | blowout | F2 | 199 | 103 | 0.1809 | 0.1231 | 1.4696 | 1.1518 | 0.0842 | [-0.258,0.477] / [-0.231,0.426] | 0.0931 | 0.8990 |
| shootout_yes | all | F1 | 864 | 433 | 0.1389 | 0.1248 | 1.1133 | 1.1409 | -0.1534 | [-0.301,0.002] / [-0.310,0.001] | -0.1477 | 1.1464 |
| shootout_yes | all | F2 | 847 | 427 | 0.1464 | 0.1267 | 1.1558 | 1.1183 | -0.1092 | [-0.261,0.054] / [-0.252,0.033] | -0.1040 | 1.0864 |
| shootout_yes | tercile_low | F1 | 351 | 176 | 0.1311 | 0.1303 | 1.0055 | 1.1686 | -0.2027 | [-0.431,0.023] / [-0.422,0.034] | -0.1962 | 1.2214 |
| shootout_yes | tercile_low | F2 | 171 | 87 | 0.1287 | 0.1270 | 1.0128 | 1.0715 | -0.2082 | [-0.497,0.118] / [-0.494,0.142] | -0.2033 | 1.2333 |
| shootout_yes | tercile_mid | F1 | 293 | 147 | 0.1331 | 0.1239 | 1.0746 | 1.0442 | -0.1917 | [-0.419,0.045] / [-0.448,0.053] | -0.1861 | 1.2049 |
| shootout_yes | tercile_mid | F2 | 283 | 142 | 0.1484 | 0.1267 | 1.1714 | 1.0614 | -0.0936 | [-0.357,0.213] / [-0.347,0.202] | -0.0886 | 1.0668 |
| shootout_yes | tercile_high | F1 | 220 | 110 | 0.1591 | 0.1171 | 1.3591 | 1.2323 | -0.0223 | [-0.351,0.334] / [-0.366,0.344] | -0.0179 | 0.9869 |
| shootout_yes | tercile_high | F2 | 393 | 198 | 0.1527 | 0.1265 | 1.2070 | 1.1896 | -0.0781 | [-0.289,0.176] / [-0.298,0.173] | -0.0725 | 1.0469 |
| shootout_yes | moderate | F1 | 432 | 217 | 0.1319 | 0.1250 | 1.0554 | 1.0953 | -0.1949 | [-0.391,0.024] / [-0.386,0.021] | -0.1908 | 1.2125 |
| shootout_yes | moderate | F2 | 366 | 183 | 0.1612 | 0.1265 | 1.2742 | 1.1427 | -0.0180 | [-0.242,0.236] / [-0.249,0.219] | -0.0122 | 0.9818 |
| shootout_yes | blowout | F1 | 216 | 108 | 0.1389 | 0.1235 | 1.1246 | 1.1887 | -0.1526 | [-0.460,0.201] / [-0.458,0.150] | -0.1451 | 1.1428 |
| shootout_yes | blowout | F2 | 199 | 103 | 0.1457 | 0.1269 | 1.1482 | 1.1040 | -0.1146 | [-0.452,0.236] / [-0.424,0.229] | -0.1083 | 1.0921 |
| blowout_dog_collapse | all | F1 | 432 | 432 | 0.1898 | 0.1269 | 1.4955 | 1.1165 | 0.1351 | [-0.076,0.361] / [-0.083,0.347] | 0.1444 | 0.8633 |
| blowout_dog_collapse | all | F2 | 420 | 420 | 0.1786 | 0.1266 | 1.4102 | 1.1509 | 0.0711 | [-0.136,0.302] / [-0.131,0.288] | 0.0789 | 0.9095 |
| blowout_dog_collapse | tercile_low | F1 | 176 | 176 | 0.2045 | 0.1266 | 1.6157 | 1.1034 | 0.2266 | [-0.115,0.598] / [-0.104,0.578] | 0.2363 | 0.8016 |
| blowout_dog_collapse | tercile_low | F2 | 84 | 84 | 0.1786 | 0.1283 | 1.3918 | 1.0645 | 0.0529 | [-0.428,0.548] / [-0.424,0.545] | 0.0687 | 0.9204 |
| blowout_dog_collapse | tercile_mid | F1 | 146 | 146 | 0.1712 | 0.1270 | 1.3487 | 1.1984 | 0.0223 | [-0.345,0.388] / [-0.321,0.402] | 0.0320 | 0.9459 |
| blowout_dog_collapse | tercile_mid | F2 | 141 | 141 | 0.1844 | 0.1272 | 1.4496 | 1.1060 | 0.1044 | [-0.277,0.496] / [-0.242,0.443] | 0.1125 | 0.8840 |
| blowout_dog_collapse | tercile_high | F1 | 110 | 110 | 0.1909 | 0.1274 | 1.4986 | 1.0926 | 0.1388 | [-0.287,0.566] / [-0.263,0.594] | 0.1469 | 0.8632 |
| blowout_dog_collapse | tercile_high | F2 | 195 | 195 | 0.1744 | 0.1255 | 1.3893 | 1.2432 | 0.0548 | [-0.223,0.408] / [-0.260,0.364] | 0.0590 | 0.9230 |
| blowout_dog_collapse | moderate | F1 | 216 | 216 | 0.1759 | 0.1272 | 1.3831 | 1.1207 | 0.0512 | [-0.255,0.332] / [-0.237,0.333] | 0.0591 | 0.9256 |
| blowout_dog_collapse | moderate | F2 | 183 | 183 | 0.1366 | 0.1271 | 1.0746 | 0.9803 | -0.1853 | [-0.479,0.145] / [-0.462,0.104] | -0.1783 | 1.1922 |
| blowout_dog_collapse | blowout | F1 | 108 | 108 | 0.2130 | 0.1261 | 1.6892 | 1.1852 | 0.2728 | [-0.172,0.759] / [-0.179,0.714] | 0.2878 | 0.7701 |
| blowout_dog_collapse | blowout | F2 | 96 | 96 | 0.2396 | 0.1324 | 1.8096 | 1.2266 | 0.4375 | [-0.013,0.940] / [-0.039,0.922] | 0.4484 | 0.6834 |

## F3 Dec-2026 real-ask sanity (zero-refit, secondary)

- No NBA game-total leg exists in `corr_legs.parquet` Dec-2026 (NBA props only), so the 3-leg bundle cannot be scored in F3. Prop-pair `PG AST x Scorer PTS` sanity:
- side=no: n=105, games=55, lift=0.9560, taker ROI=-0.0548
- side=yes: n=90, games=52, lift=1.0835, taker ROI=0.0424

## Multiplicity and gate

- Tests: 288; BH q<=0.05: 44; Holm p<=0.05: 0; min BH q=0.0221; min Holm p=0.2877.
- Passing cells (EDGE gate): none.
- Verdict: **NO EDGE** (EDGE=False).

## Notes
- EDGE gate: positive post-fee taker ROI in both F1 and F2, both gid- and date-clustered 95% CI > 0, and BH q<=0.05 on the full test family.
- Super-linearity ratio: L3 / sqrt(L12*L13*L23); >1 indicates positive 3-way interaction.
- No prediction dumps were written; only this JSON/MD report and script.
- No SQLite opened, no live endpoints, no bets, no credentials, no git push.
