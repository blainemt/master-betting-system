# FBQ-623: Exact Discrete Decomposition PMF (PTS = 3*3PM + non3_PTS) + Copula vs 10k-Sim

**Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=True); formal tests=442, BH<=0.05=129, Holm<=0.05=0, CI+BH pass=129; B=2000 gid/ET-date clustered bootstrap.

## Method
- **Exact discrete decomposition:** for `same_pts_tpm_oo`, calibrate NB2/ZINB marginal `P(3PM>=k)` to closing market tail, calibrate `non3_PTS=pts-3*3PM` ZINB marginal so the independent convolution matches market `P(PTS>=m)`, and compute `P(PTS>=m, 3PM>=k)=sum_{j>=k} P(3PM=j, non3_PTS>=m-3j)` with Gaussian / Student-t(df=4,8) / Gumbel copulas on residual minutes/usage dependence. Same decomposition gives exact YES+YES, NO+NO, and mixed arms.
- **Other families:** NB2/ZINB marginals calibrated to each leg's closing market ask/mid with the same copula families and family-specific residual dependence from training seasons.
- **Residual dependence & dispersion:** expanding-window prior-season empirical NB2 dispersion and ZINB zero inflation, plus box-score residual Spearman dependence per family; no test-season leakage.
- **F3 real asks:** Kalshi main + alt lines, spread<=0.05, nearest T-60m, ET slate_date from `game_start_utc` -> America/New_York, Nov 28-29 excluded, DNP excluded via raw 2026-27 boxes; real YES/NO asks, combo ask=`askA*askB*1.0854` + exact ceil taker fee.

## Coverage & Dispersion
- Dec-2026 global coverage: settled ET dates=20, valid settled ticker-sides=57450, F3 main legs=5064 over 16 ET dates / 104 games; entry rows matched=13409 (main=5068, alt=8341, alt dates=16); coverage gate=True.
- Real-vig `consensus_main` historical YES legs featured=71857 (1265 games, 465 dates); banned `translated_main_fair` rows=631421; consensus fair==ask rate=0.000000.
- F1 dispersion: r_pts=11.25, r_tpm=18.61, r_non3=10.94, r_reb=22.64, r_ast=19.85; tau_tpm_non3=0.102, tau_pts_reb=0.338, tau_pts_ast=0.204.
- F2 dispersion: r_pts=10.90, r_tpm=23.11, r_non3=10.81, r_reb=20.65, r_ast=21.85; tau_tpm_non3=0.112, tau_pts_reb=0.330, tau_pts_ast=0.208.
- F3 dispersion: r_pts=10.96, r_tpm=23.20, r_non3=10.85, r_reb=19.28, r_ast=21.89; tau_tpm_non3=0.111, tau_pts_reb=0.327, tau_pts_ast=0.213.
- F1 marginal calibration audit: unique legs=12000, max |tail-mkt|=5.518635548540374e-10, mean=6.446107464475048e-11.
- F2 marginal calibration audit: unique legs=12000, max |tail-mkt|=6.12154327228609e-10, mean=6.648006981024857e-11.
- F3 marginal calibration audit: unique legs=1263, max |tail-mkt|=6.647748740373771e-10, mean=5.876760637627596e-11.

## OOS Probability Results (selected copula; delta<0 = model better)
| Fold | Family | Arm | n | Model Brier | Market Brier | dBrier vs B1/Mid | CI_gid dBrier | dBrier vs SIM_RAW | dBrier vs SIMRESID | LL model |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | tm_pts_oo | YY | 5189 | 0.1690 | 0.1689 | 0.0000 | [0.0000, 0.0000] | -0.0114 | 0.0017 | 0.5215 |
| F1 | tm_pts_oo | NN | 5189 | 0.1899 | 0.1899 | -0.0000 | [-0.0000, 0.0000] | -0.0222 | -0.0008 | 0.5674 |
| F1 | tm_reb_oo | YY | 2583 | 0.1790 | 0.1789 | 0.0001 | [-0.0000, 0.0002] | -0.0564 | -0.0006 | 0.5429 |
| F1 | tm_reb_oo | NN | 2583 | 0.1810 | 0.1809 | 0.0001 | [-0.0000, 0.0002] | -0.5792 | 0.0000 | 0.5477 |
| F1 | tm_ast_oo | YY | 2581 | 0.1675 | 0.1676 | -0.0001 | [-0.0002, -0.0000] | -0.0065 | 0.0005 | 0.5171 |
| F1 | tm_ast_oo | NN | 2581 | 0.1881 | 0.1881 | 0.0000 | [-0.0001, 0.0001] | -0.0139 | -0.0016 | 0.5624 |
| F1 | tm_tpm_oo | YY | 2587 | 0.1653 | 0.1653 | 0.0001 | [0.0000, 0.0001] | -0.0081 | 0.0009 | 0.5114 |
| F1 | tm_tpm_oo | NN | 2587 | 0.1894 | 0.1894 | -0.0000 | [-0.0001, 0.0000] | -0.0110 | -0.0002 | 0.5650 |
| F1 | same_pts_reb_oo | YY | 4272 | 0.1996 | 0.1962 | 0.0034 | [0.0014, 0.0055] | -0.0693 | 0.0037 | 0.5892 |
| F1 | same_pts_reb_oo | NN | 4272 | 0.2077 | 0.2074 | 0.0003 | [-0.0019, 0.0023] | -0.1070 | 0.0017 | 0.6062 |
| F1 | same_pts_ast_oo | YY | 4239 | 0.1878 | 0.1853 | 0.0025 | [0.0011, 0.0038] | -0.0106 | 0.0025 | 0.5633 |
| F1 | same_pts_ast_oo | NN | 4239 | 0.1983 | 0.1980 | 0.0004 | [-0.0010, 0.0017] | -0.0250 | -0.0006 | 0.5857 |
| F1 | same_pts_tpm_oo | YY | 4021 | 0.2237 | 0.2349 | -0.0112 | [-0.0148, -0.0075] | -0.0330 | -0.0008 | 0.6390 |
| F1 | same_pts_tpm_oo | NN | 4021 | 0.2360 | 0.2565 | -0.0205 | [-0.0244, -0.0165] | -0.0244 | -0.0031 | 0.6647 |
| F1 | opp_pts_oo | YY | 1740 | 0.1807 | 0.1798 | 0.0009 | [-0.0001, 0.0018] | -0.0135 | 0.0015 | 0.5476 |
| F1 | opp_pts_oo | NN | 1740 | 0.1978 | 0.1983 | -0.0005 | [-0.0016, 0.0005] | -0.0229 | -0.0001 | 0.5845 |
| F2 | tm_pts_oo | YY | 5068 | 0.1763 | 0.1763 | -0.0000 | [-0.0000, -0.0000] | -0.0145 | 0.0003 | 0.5375 |
| F2 | tm_pts_oo | NN | 5068 | 0.1865 | 0.1865 | -0.0000 | [-0.0000, 0.0000] | -0.0287 | -0.0003 | 0.5601 |
| F2 | tm_reb_oo | YY | 2541 | 0.1717 | 0.1715 | 0.0002 | [0.0000, 0.0004] | -0.0471 | 0.0005 | 0.5273 |
| F2 | tm_reb_oo | NN | 2541 | 0.2001 | 0.2003 | -0.0001 | [-0.0003, 0.0000] | -0.5211 | -0.0028 | 0.5900 |
| F2 | tm_ast_oo | YY | 2531 | 0.1747 | 0.1748 | -0.0000 | [-0.0001, 0.0000] | -0.0088 | 0.0002 | 0.5331 |
| F2 | tm_ast_oo | NN | 2531 | 0.1842 | 0.1843 | -0.0000 | [-0.0000, 0.0000] | -0.0184 | -0.0007 | 0.5542 |
| F2 | tm_tpm_oo | YY | 2528 | 0.1624 | 0.1623 | 0.0001 | [0.0000, 0.0001] | -0.0047 | 0.0012 | 0.5040 |
| F2 | tm_tpm_oo | NN | 2528 | 0.1971 | 0.1971 | -0.0000 | [-0.0001, 0.0000] | -0.0073 | -0.0012 | 0.5823 |
| F2 | same_pts_reb_oo | YY | 4188 | 0.1976 | 0.1938 | 0.0039 | [0.0017, 0.0060] | -0.0659 | 0.0039 | 0.5849 |
| F2 | same_pts_reb_oo | NN | 4188 | 0.2088 | 0.2092 | -0.0004 | [-0.0026, 0.0018] | -0.1184 | 0.0007 | 0.6084 |
| F2 | same_pts_ast_oo | YY | 4031 | 0.1913 | 0.1896 | 0.0016 | [0.0002, 0.0031] | -0.0121 | 0.0016 | 0.5706 |
| F2 | same_pts_ast_oo | NN | 4031 | 0.2011 | 0.2015 | -0.0004 | [-0.0019, 0.0011] | -0.0226 | -0.0010 | 0.5914 |
| F2 | same_pts_tpm_oo | YY | 3879 | 0.2241 | 0.2355 | -0.0114 | [-0.0150, -0.0078] | -0.0344 | 0.0000 | 0.6399 |
| F2 | same_pts_tpm_oo | NN | 3879 | 0.2353 | 0.2560 | -0.0207 | [-0.0252, -0.0165] | -0.0262 | -0.0020 | 0.6630 |
| F2 | opp_pts_oo | YY | 1692 | 0.1899 | 0.1898 | 0.0001 | [-0.0008, 0.0009] | -0.0161 | -0.0001 | 0.5674 |
| F2 | opp_pts_oo | NN | 1692 | 0.1983 | 0.1988 | -0.0005 | [-0.0013, 0.0004] | -0.0269 | -0.0004 | 0.5859 |
| F3 | tm_pts_oo | YY | 1245 | 0.1336 | 0.1337 | -0.0000 | [-0.0003, 0.0002] | -0.0035 | -0.0003 | 0.4236 |
| F3 | tm_pts_oo | NN | 1245 | 0.1747 | 0.1746 | 0.0001 | [-0.0002, 0.0003] | -0.0155 | -0.0012 | 0.5229 |
| F3 | tm_reb_oo | YY | 624 | 0.1442 | 0.1439 | 0.0004 | [0.0001, 0.0006] | -0.0085 | -0.0027 | 0.4473 |
| F3 | tm_reb_oo | NN | 624 | 0.1812 | 0.1812 | -0.0000 | [-0.0003, 0.0003] | -0.0153 | -0.0075 | 0.5377 |
| F3 | tm_ast_oo | YY | 622 | 0.1275 | 0.1275 | 0.0000 | [-0.0000, 0.0001] | -0.0051 | 0.0001 | 0.4107 |
| F3 | tm_ast_oo | NN | 622 | 0.1595 | 0.1595 | -0.0000 | [-0.0001, 0.0000] | -0.0104 | 0.0003 | 0.4862 |
| F3 | tm_tpm_oo | YY | 624 | 0.1402 | 0.1402 | -0.0000 | [-0.0000, 0.0000] | -0.0053 | -0.0022 | 0.4360 |
| F3 | tm_tpm_oo | NN | 624 | 0.1645 | 0.1645 | 0.0000 | [-0.0000, 0.0000] | -0.0115 | 0.0005 | 0.5015 |
| F3 | same_pts_reb_oo | YY | 1026 | 0.1446 | 0.1429 | 0.0017 | [-0.0007, 0.0040] | -0.0068 | -0.0006 | 0.4552 |
| F3 | same_pts_reb_oo | NN | 1026 | 0.1905 | 0.1920 | -0.0015 | [-0.0045, 0.0013] | -0.0079 | -0.0033 | 0.5618 |
| F3 | same_pts_ast_oo | YY | 980 | 0.1130 | 0.1124 | 0.0006 | [-0.0007, 0.0019] | -0.0053 | 0.0009 | 0.3708 |
| F3 | same_pts_ast_oo | NN | 980 | 0.1875 | 0.1866 | 0.0009 | [-0.0012, 0.0030] | -0.0111 | -0.0023 | 0.5544 |
| F3 | same_pts_tpm_oo | YY | 938 | 0.1640 | 0.1716 | -0.0076 | [-0.0124, -0.0030] | -0.0151 | -0.0009 | 0.5042 |
| F3 | same_pts_tpm_oo | NN | 938 | 0.1981 | 0.2021 | -0.0040 | [-0.0086, 0.0006] | -0.0102 | -0.0059 | 0.5827 |
| F3 | opp_pts_oo | YY | 416 | 0.1461 | 0.1460 | 0.0001 | [-0.0011, 0.0012] | -0.0081 | -0.0016 | 0.4554 |
| F3 | opp_pts_oo | NN | 416 | 0.1711 | 0.1714 | -0.0003 | [-0.0019, 0.0011] | -0.0084 | 0.0010 | 0.5176 |

## Paired Delta vs FBQ-587 10k-Sim (key cells, dBrier; negative beats sim)
| Fold|Family|Arm|Baseline|n|dBrier|CI_gid dBrier|dLL|
|---|---|---|---|---:|---:|---|---:|
| F1 | same_pts_tpm_oo | YY | FBQ587_SIM_RAW | 4021 | -0.0330 | [-0.0390, -0.0268] | -0.1239 |
| F1 | same_pts_tpm_oo | NN | FBQ587_SIM_RAW | 4021 | -0.0244 | [-0.0294, -0.0193] | -0.0676 |
| F2 | same_pts_tpm_oo | YY | FBQ587_SIM_RAW | 3879 | -0.0344 | [-0.0407, -0.0283] | -0.1367 |
| F2 | same_pts_tpm_oo | NN | FBQ587_SIM_RAW | 3879 | -0.0262 | [-0.0309, -0.0213] | -0.0664 |
| F3 | same_pts_tpm_oo | YY | FBQ587_SIM_RAW | 938 | -0.0151 | [-0.0217, -0.0084] | -0.0786 |
| F3 | same_pts_tpm_oo | NN | FBQ587_SIM_RAW | 938 | -0.0102 | [-0.0194, -0.0014] | -0.0427 |
- dBrier<=-0.002 vs FBQ-587 raw sim checks: {'F1|same_pts_tpm_oo|YY|FBQ587_SIM_RAW': True, 'F2|same_pts_tpm_oo|YY|FBQ587_SIM_RAW': True, 'F3|same_pts_tpm_oo|YY|FBQ587_SIM_RAW': True}.

## Copula Variant Brier (same_pts_tpm_oo, F3 main YY) and Creative Feature WF Tests
- Copula indep: Brier=0.1638, LL=0.5035, mean_p=0.2676.
- Copula gauss: Brier=0.1639, LL=0.5040, mean_p=0.2777.
- Copula t4: Brier=0.1638, LL=0.5037, mean_p=0.2747.
- Copula t8: Brier=0.1638, LL=0.5038, mean_p=0.2762.
- Copula gumbel: Brier=0.1640, LL=0.5042, mean_p=0.2756.

| Creative candidate | Fold | Arm | dBrier vs selected | CI_gid dBrier | dLL vs selected |
|---|---|---|---:|---|---:|
| foul_trouble_vol | F1 | YY | 0.0000 | [-0.0001, 0.0002] | 0.0001 |
| foul_trouble_vol | F1 | NN | 0.0001 | [0.0000, 0.0003] | 0.0003 |
| foul_trouble_vol | F2 | YY | 0.0000 | [-0.0000, 0.0001] | 0.0000 |
| foul_trouble_vol | F2 | NN | -0.0000 | [-0.0001, 0.0001] | -0.0000 |
| foul_trouble_vol | F3 | YY | -0.0001 | [-0.0001, -0.0000] | -0.0002 |
| foul_trouble_vol | F3 | NN | -0.0001 | [-0.0003, 0.0001] | -0.0002 |
| foul_pf36 | F1 | YY | -0.0000 | [-0.0004, 0.0003] | -0.0001 |
| foul_pf36 | F1 | NN | 0.0001 | [-0.0002, 0.0005] | 0.0003 |
| foul_pf36 | F2 | YY | 0.0002 | [-0.0001, 0.0005] | 0.0004 |
| foul_pf36 | F2 | NN | -0.0000 | [-0.0002, 0.0001] | -0.0001 |
| foul_pf36 | F3 | YY | -0.0000 | [-0.0003, 0.0002] | -0.0001 |
| foul_pf36 | F3 | NN | 0.0001 | [-0.0002, 0.0003] | 0.0001 |
| ot_tight | F1 | YY | -0.0000 | [-0.0001, 0.0000] | -0.0001 |
| ot_tight | F1 | NN | -0.0001 | [-0.0002, 0.0001] | -0.0002 |
| ot_tight | F2 | YY | -0.0000 | [-0.0001, 0.0000] | -0.0001 |
| ot_tight | F2 | NN | -0.0000 | [-0.0002, 0.0002] | -0.0001 |
| ot_tight | F3 | YY | 0.0000 | [-0.0002, 0.0003] | 0.0001 |
| ot_tight | F3 | NN | 0.0002 | [-0.0002, 0.0005] | 0.0005 |
| opp3pa | F1 | YY | 0.0008 | [0.0003, 0.0013] | 0.0018 |
| opp3pa | F1 | NN | 0.0005 | [0.0001, 0.0010] | 0.0011 |
| opp3pa | F2 | YY | 0.0001 | [-0.0002, 0.0003] | 0.0002 |
| opp3pa | F2 | NN | -0.0000 | [-0.0001, 0.0001] | -0.0000 |
| opp3pa | F3 | YY | -0.0003 | [-0.0007, 0.0001] | -0.0005 |
| opp3pa | F3 | NN | 0.0000 | [-0.0002, 0.0002] | 0.0000 |
| min_vol | F1 | YY | 0.0000 | [-0.0001, 0.0001] | 0.0000 |
| min_vol | F1 | NN | -0.0000 | [-0.0001, 0.0001] | -0.0000 |
| min_vol | F2 | YY | 0.0000 | [-0.0000, 0.0000] | 0.0000 |
| min_vol | F2 | NN | -0.0000 | [-0.0001, 0.0000] | -0.0001 |
| min_vol | F3 | YY | 0.0000 | [-0.0000, 0.0000] | 0.0000 |
| min_vol | F3 | NN | 0.0000 | [-0.0004, 0.0004] | 0.0001 |
| pace3pa | F1 | YY | 0.0008 | [0.0003, 0.0013] | 0.0017 |
| pace3pa | F1 | NN | 0.0003 | [-0.0001, 0.0006] | 0.0006 |
| pace3pa | F2 | YY | 0.0000 | [-0.0003, 0.0003] | 0.0001 |
| pace3pa | F2 | NN | -0.0000 | [-0.0001, 0.0001] | -0.0000 |
| pace3pa | F3 | YY | -0.0003 | [-0.0007, 0.0001] | -0.0005 |
| pace3pa | F3 | NN | 0.0000 | [-0.0001, 0.0002] | 0.0001 |

## F3 Real-Ask RFQ ROI (main lines, exact ceil taker fee, RFQ cut 1.0854)
| Family | Arm | n | dates | ROI | CI_gid | CI_date | p_le0_cons |
|---|---|---:|---:|---:|---|---|---:|
| tm_pts_oo | RFQ_ALL_YY | 1245 | 16 | -0.1852 | [-0.2862, -0.0806] | [-0.2552, -0.1033] | 1.00000 |
| tm_pts_oo | RFQ_ALL_NN | 1245 | 16 | -0.1526 | [-0.2480, -0.0584] | [-0.2337, -0.0654] | 1.00000 |
| tm_reb_oo | RFQ_ALL_YY | 624 | 16 | -0.1519 | [-0.3102, 0.0069] | [-0.2881, 0.0632] | 0.96702 |
| tm_reb_oo | RFQ_ALL_NN | 624 | 16 | -0.0916 | [-0.2218, 0.0539] | [-0.2388, 0.0130] | 0.95352 |
| tm_ast_oo | RFQ_ALL_YY | 622 | 16 | -0.1031 | [-0.2539, 0.0577] | [-0.2285, 0.0411] | 0.90905 |
| tm_ast_oo | RFQ_ALL_NN | 622 | 16 | -0.1856 | [-0.2964, -0.0744] | [-0.2431, -0.0988] | 1.00000 |
| tm_tpm_oo | RFQ_ALL_YY | 624 | 16 | -0.0984 | [-0.2519, 0.0516] | [-0.2860, 0.0988] | 0.89705 |
| tm_tpm_oo | RFQ_ALL_NN | 624 | 16 | -0.2070 | [-0.3106, -0.0966] | [-0.3207, -0.0933] | 1.00000 |
| same_pts_reb_oo | RFQ_ALL_YY | 1026 | 16 | -0.1267 | [-0.2227, -0.0284] | [-0.2077, -0.0235] | 0.99450 |
| same_pts_reb_oo | RFQ_MODEL_EDGE_YY | 628 | 16 | -0.1322 | [-0.2924, 0.0296] | [-0.2666, 0.0185] | 0.95702 |
| same_pts_reb_oo | RFQ_ALL_NN | 1026 | 16 | -0.0271 | [-0.0951, 0.0452] | [-0.0879, 0.0259] | 0.83958 |
| same_pts_reb_oo | RFQ_MODEL_EDGE_NN | 560 | 16 | 0.0190 | [-0.1207, 0.1510] | [-0.1076, 0.1709] | 0.40930 |
| same_pts_ast_oo | RFQ_ALL_YY | 980 | 16 | -0.1396 | [-0.2372, -0.0379] | [-0.2165, -0.0676] | 1.00000 |
| same_pts_ast_oo | RFQ_MODEL_EDGE_YY | 463 | 16 | -0.2610 | [-0.4877, -0.0197] | [-0.5243, -0.0239] | 0.98851 |
| same_pts_ast_oo | RFQ_ALL_NN | 980 | 16 | -0.1443 | [-0.2126, -0.0729] | [-0.1907, -0.0852] | 1.00000 |
| same_pts_ast_oo | RFQ_MODEL_EDGE_NN | 149 | 16 | -0.0846 | [-0.4520, 0.3202] | [-0.6432, 0.3611] | 0.67266 |
| same_pts_tpm_oo | RFQ_ALL_YY | 938 | 16 | 0.1787 | [0.0636, 0.2935] | [0.0509, 0.3170] | 0.00250 |
| same_pts_tpm_oo | RFQ_MODEL_EDGE_YY | 835 | 16 | 0.2399 | [0.1078, 0.3746] | [0.0876, 0.3747] | 0.00300 |
| same_pts_tpm_oo | RFQ_ALL_NN | 938 | 16 | 0.0249 | [-0.0427, 0.0947] | [-0.0500, 0.1057] | 0.27736 |
| same_pts_tpm_oo | RFQ_MODEL_EDGE_NN | 789 | 16 | 0.0620 | [-0.0149, 0.1441] | [-0.0118, 0.1480] | 0.06097 |
| opp_pts_oo | RFQ_ALL_YY | 416 | 16 | -0.1566 | [-0.3575, 0.0476] | [-0.3406, 0.0450] | 0.93703 |
| opp_pts_oo | RFQ_ALL_NN | 416 | 16 | -0.0980 | [-0.2552, 0.0482] | [-0.2070, 0.0242] | 0.95002 |
| ALL | RFQ_ALL_YY | 6475 | 16 | -0.0959 | [-0.1683, -0.0203] | [-0.1678, -0.0049] | 0.99650 |
| ALL | RFQ_MODEL_EDGE_YY | 1926 | 16 | 0.0603 | [-0.0523, 0.1752] | [-0.0594, 0.1787] | 0.16292 |
| ALL | RFQ_ALL_NN | 6475 | 16 | -0.1059 | [-0.1625, -0.0483] | [-0.1568, -0.0543] | 1.00000 |
| ALL | RFQ_MODEL_EDGE_NN | 1498 | 16 | 0.0420 | [-0.0369, 0.1215] | [-0.0247, 0.1087] | 0.15342 |

## F3 Alt-Ladder Results (real asks, at least one alt line)
- Alt coverage: {'n': 13843, 'dates': 16, 'games': 104, 'by_family': {'same_pts_reb_oo': 5385, 'same_pts_tpm_oo': 4695, 'same_pts_ast_oo': 3763}}
- ALT same_pts_tpm_oo YY: n=4695, dBrier vs mid=-0.0032, CI_gid=[-0.0051, -0.0014], CI_date=[-0.0051, -0.0016].
- ALT same_pts_tpm_oo NN: n=4695, dBrier vs mid=-0.0025, CI_gid=[-0.0048, -0.0000], CI_date=[-0.0045, -0.0006].
- ALT ROI same_pts_tpm_oo RFQ_ALL_YY: n=4695, ROI=0.0678, CI_gid=[-0.0018, 0.1432], CI_date=[0.0083, 0.1329].
- ALT ROI same_pts_tpm_oo RFQ_ALL_NN: n=4695, ROI=-0.0259, CI_gid=[-0.0693, 0.0170], CI_date=[-0.0566, 0.0089].
- ALT ROI same_pts_tpm_oo RFQ_MODEL_EDGE_YY: n=3167, ROI=0.2264, CI_gid=[0.0852, 0.3650], CI_date=[0.0940, 0.3835].
- ALT ROI same_pts_tpm_oo RFQ_MODEL_EDGE_NN: n=2218, ROI=0.1006, CI_gid=[0.0068, 0.1967], CI_date=[0.0234, 0.1831].
- ALT same_pts_reb_oo YY: n=5385, dBrier vs mid=0.0010, CI_gid=[0.0003, 0.0017], CI_date=[0.0002, 0.0016].
- ALT same_pts_reb_oo NN: n=5385, dBrier vs mid=-0.0007, CI_gid=[-0.0018, 0.0004], CI_date=[-0.0014, 0.0002].
- ALT ROI same_pts_reb_oo RFQ_ALL_YY: n=5385, ROI=-0.1497, CI_gid=[-0.1916, -0.1063], CI_date=[-0.1849, -0.0977].
- ALT ROI same_pts_reb_oo RFQ_ALL_NN: n=5385, ROI=-0.0810, CI_gid=[-0.1156, -0.0447], CI_date=[-0.1122, -0.0569].
- ALT ROI same_pts_reb_oo RFQ_MODEL_EDGE_YY: n=2357, ROI=-0.2093, CI_gid=[-0.3571, -0.0542], CI_date=[-0.3500, -0.0232].
- ALT ROI same_pts_reb_oo RFQ_MODEL_EDGE_NN: n=1306, ROI=0.0958, CI_gid=[-0.0923, 0.2858], CI_date=[-0.0640, 0.2523].
- ALT same_pts_ast_oo YY: n=3763, dBrier vs mid=-0.0000, CI_gid=[-0.0007, 0.0006], CI_date=[-0.0004, 0.0005].
- ALT same_pts_ast_oo NN: n=3763, dBrier vs mid=0.0002, CI_gid=[-0.0008, 0.0012], CI_date=[-0.0005, 0.0011].
- ALT ROI same_pts_ast_oo RFQ_ALL_YY: n=3763, ROI=-0.1178, CI_gid=[-0.1850, -0.0465], CI_date=[-0.1804, -0.0675].
- ALT ROI same_pts_ast_oo RFQ_ALL_NN: n=3763, ROI=-0.1139, CI_gid=[-0.1590, -0.0694], CI_date=[-0.1570, -0.0819].
- ALT ROI same_pts_ast_oo RFQ_MODEL_EDGE_YY: n=1360, ROI=-0.1137, CI_gid=[-0.3450, 0.1254], CI_date=[-0.2843, 0.0906].
- ALT ROI same_pts_ast_oo RFQ_MODEL_EDGE_NN: n=424, ROI=-0.0226, CI_gid=[-0.4341, 0.3817], CI_date=[-0.5232, 0.3597].
- ALT ALL YY: n=13843, dBrier vs mid=-0.0007, CI_gid=[-0.0015, 0.0001], CI_date=[-0.0016, -0.0000].
- ALT ALL NN: n=13843, dBrier vs mid=-0.0011, CI_gid=[-0.0023, 0.0002], CI_date=[-0.0020, -0.0001].
- ALT ROI ALL RFQ_ALL_YY: n=13843, ROI=-0.0705, CI_gid=[-0.1152, -0.0226], CI_date=[-0.1068, -0.0267].
- ALT ROI ALL RFQ_ALL_NN: n=13843, ROI=-0.0706, CI_gid=[-0.1035, -0.0380], CI_date=[-0.0971, -0.0485].
- ALT ROI ALL RFQ_MODEL_EDGE_YY: n=6884, ROI=0.0711, CI_gid=[-0.0406, 0.1879], CI_date=[-0.0418, 0.2206].
- ALT ROI ALL RFQ_MODEL_EDGE_NN: n=3948, ROI=0.0942, CI_gid=[-0.0100, 0.1949], CI_date=[0.0136, 0.1694].

## Frozen Evaluator / Blind Recompute & Gates
- Primary F3 panel: F3_REAL_ASK_PAIR:same_pts_tpm_oo n=938 selection=positive_rfq_roi_ci15d; frozen metrics: {'n': 938, 'hit_rate': 0.27398720682302774, 'brier': 0.1639912709126422, 'log_loss': 0.5042324514066566, 'brier_model': 0.1639912709126422, 'brier_market': 0.16763990248510058, 'brier_skill_vs_market': 0.021764696342403633, 'roi_post_fee': 0.17867504909884216, 'p_value_roi_post_fee_le0': 0.0014992503748125937}; blind_recompute: PROMOTE_OK.
- Gates: F1 B1 pass=['same_pts_tpm_oo', 'tm_ast_oo']; F2 B1 pass=['same_pts_tpm_oo']; F3 Kalshi-mid pass=['same_pts_tpm_oo']; F3 alt Kalshi-mid pass=['same_pts_tpm_oo']; F3 sim-raw pass=['same_pts_ast_oo', 'same_pts_reb_oo', 'same_pts_tpm_oo', 'tm_pts_oo', 'tm_reb_oo', 'tm_tpm_oo']; F3 sim-resid pass=['same_pts_reb_oo', 'same_pts_tpm_oo']; F3 ROI YY pass=['same_pts_tpm_oo']; F3 ROI NN pass=[]; matched prob=['same_pts_tpm_oo']; matched EDGE YY=['same_pts_tpm_oo']; matched EDGE NN=[].
- Shadow maker diagnostic (CoS-064 Guardrail 3): maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; rows=9989, matched=2081, dates=9 (<15 diagnostic only; no maker-ROI claim).
- Verdict rule: EDGE = matched family beats B1_market_close (F1&F2) AND Kalshi mid (F3) on Brier & log-loss (gid+date clustered CI, BH q<=0.05) AND positive post-fee F3 real-ask ROI (CI>0, 15+ ET dates); DEPLOYABLE FIX = matched B1+Kalshi-mid probability pass; else NO EDGE.

## Guardrails
- Strictly read-only derived parquet/quote archive; zero SQLite writes; zero `translated_main_fair`/synthetic-ask ROI rows; real-vig `consensus_main` and real Kalshi YES/NO asks only; ET slate_date joins; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; RFQ cut 1.0854. No live wiring, API calls, secrets, bets, git commit/push. Frozen-evaluator temp prediction dumps deleted; intermediate work dumps removed after run.
- Artifacts: script `fbq623_discrete_decomposition_pmf_copula.py`, JSON `fbq623_discrete_decomposition_pmf_copula.json`, report `fbq623_discrete_decomposition_pmf_copula.md`, per-row OOS predictions `fbq623_discrete_decomposition_pmf_copula_preds.parquet`, 5-line summary appended to MASTER_FINDINGS.md.
