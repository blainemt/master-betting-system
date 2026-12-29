# FBQ-668: FBQ-623 Extension — Discrete Structural Decomposition PMF+Copula on NBA `same_pts_ast_oo` & `same_pts_reb_oo`

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); formal tests=130, BH<=0.05=42, Holm<=0.05=0, CI+BH pass=42; B=2000 game/ET-date clustered bootstrap.

## Hypothesis & Method
- **Structural decomposition tested:** for `same_pts_ast_oo`, discrete team scoring budget `T ~ Poisson/NB2(mu_T * H_T)` with player points from binomial thinning `PTS | T ~ Binomial(T, s_i)` where `s_i` is the market-calibrated usage allocation share, paired with team assist budget `A ~ Poisson/NB2(mu_A * H_A)` and player assists from assist-share thinning `AST | A ~ Binomial(A, a_i)`. For `same_pts_reb_oo`, the same points budget is paired with an FGA-miss/rebound Poisson/NB budget `R ~ Poisson/NB2(mu_R * H_R)` (team prior rebounds blended with opponent missed-FGA rate and pace) and rebound-share thinning `REB | R ~ Binomial(R, r_i * h_min)` with a minutes-hazard factor `h_min` from prior minutes and minutes volatility.
- **Marginal calibration:** each leg's Gamma-Poisson (NB2/ZINB) team-budget frailty marginal tail is calibrated by bisection on its structural share `s_i in (0,1)` to the closing market tail at the leg line (real-vig `consensus_main` historical; real Kalshi mid F3). This enforces the exact discrete constraints `PTS_i <= T`, `AST_i <= A`, `REB_i <= R` while matching market marginal tails exactly.
- **Dependence & copula:** Gamma-frailty latent budget variables are coupled by a copula (`gauss`, `t4`, `t8`, `gumbel`) with dependence parameter from training-season box-score residual Spearman `tau_family`; the copula kind is selected per family on training-season Brier (YY+NN). The joint tail integrates `P(Poisson(lambda_A) >= m) * P(Poisson(lambda_B) >= k)` over the copula grid.
- **Baselines:** `INDEP` = product of closing market marginals (`pA*pB`; F3 = Kalshi mid product); `GAUSS_COPULA` = Gaussian copula on the binary closing-market tails with training `tau_family`; `GUMBEL_COPULA` = Gumbel binary copula. Walk-forward folds: F1 train 2023-24 test 2024-25; F2 train 2023-24+2024-25 test 2025-26; F3 train 2023-24+2024-25+2025-26 test Dec-2026 F3.
- **F3 real asks:** Kalshi main + alt lines, spread<=0.05, nearest T-60m, ET slate_date from `game_start_utc` -> America/New_York, Nov 28-29 excluded, DNP excluded via raw 2026-27 boxes; real YES/NO asks, combo ask=`askA*askB*1.0854` + exact ceil taker fee; break-even cut frontier over cuts 1.00-1.12 with game-cluster bootstrap 95% CI.

## Coverage & Dispersion
- Dec-2026 global coverage: settled ET dates=20, valid settled ticker-sides=57450, F3 main legs=5066 over 17 ET dates / 105 games; entry rows matched=13412 (main=5070, alt=8342, entry dates=17); F3 same-player pairs main=2006 over 16 ET dates / 104 games (2026-12-03..2026-12-23); alt pairs=9148 over 16 dates; coverage gate=True.
- Historical real-vig `consensus_main` YES legs featured=71895 (1266 games, 466 dates); banned `translated_main_fair` rows=631421; consensus fair==ask rate=0.000000.
- F1 dispersion: r_pts=11.24 (pi0=0.030), r_ast=19.89, r_reb=21.39; tau_tpm_non3=NA, tau_pts_ast=0.204, tau_pts_reb=0.338.
- F1 structural variance: log team/share var pts=0.0154/1.3794, ast=0.0407/0.9035, reb=0.0254/0.7928; rho_budget pts-ast=0.634 pts-reb=0.227; rho_share pts-ast=0.514 pts-reb=0.573; minutes corr pts/ast/reb=0.472/0.320/0.430.
- F2 dispersion: r_pts=10.87 (pi0=0.030), r_ast=21.88, r_reb=19.75; tau_tpm_non3=NA, tau_pts_ast=0.208, tau_pts_reb=0.330.
- F2 structural variance: log team/share var pts=0.0146/1.3635, ast=0.0412/0.8861, reb=0.0250/0.7903; rho_budget pts-ast=0.627 pts-reb=0.189; rho_share pts-ast=0.510 pts-reb=0.560; minutes corr pts/ast/reb=0.474/0.322/0.435.
- F3 dispersion: r_pts=10.93 (pi0=0.030), r_ast=21.85, r_reb=18.66; tau_tpm_non3=NA, tau_pts_ast=0.213, tau_pts_reb=0.327.
- F3 structural variance: log team/share var pts=0.0144/1.3422, ast=0.0413/0.8756, reb=0.0257/0.7789; rho_budget pts-ast=0.633 pts-reb=0.190; rho_share pts-ast=0.505 pts-reb=0.553; minutes corr pts/ast/reb=0.482/0.328/0.441.
- F1 same_pts_ast_oo calibration audit (gauss): max|tail-mkt| A/B=4.064863445840672e-10/4.092923222565048e-10; analytic NB2 max|tail-mkt| A/B=0.000268/0.000391; calibrated share med A/B=0.131/0.117 (prior med 0.125/0.117).
- F1 same_pts_reb_oo calibration audit (gauss): max|tail-mkt| A/B=4.064863445840672e-10/2.1165680319512603e-10; analytic NB2 max|tail-mkt| A/B=0.000268/0.000356; calibrated share med A/B=0.130/0.189 (prior med 0.124/0.107).
- F2 same_pts_ast_oo calibration audit (gauss): max|tail-mkt| A/B=5.246504342082403e-10/3.535498005469151e-10; analytic NB2 max|tail-mkt| A/B=0.000360/0.000518; calibrated share med A/B=0.138/0.124 (prior med 0.132/0.123).
- F2 same_pts_reb_oo calibration audit (gauss): max|tail-mkt| A/B=5.246504342082403e-10/2.2541235544792926e-10; analytic NB2 max|tail-mkt| A/B=0.000412/0.000608; calibrated share med A/B=0.135/0.197 (prior med 0.130/0.110).
- F3 same_pts_ast_oo calibration audit (gauss): max|tail-mkt| A/B=2.993409964346938e-10/2.501203133498109e-10; analytic NB2 max|tail-mkt| A/B=0.001454/0.001104; calibrated share med A/B=0.132/0.120 (prior med 0.130/0.124).
- F3 same_pts_reb_oo calibration audit (gauss): max|tail-mkt| A/B=3.535636228235717e-10/3.140373516785644e-10; analytic NB2 max|tail-mkt| A/B=0.001686/0.001115; calibrated share med A/B=0.128/0.105 (prior med 0.127/0.105).

## OOS Joint Probability Results (selected structural copula; delta<0 = model better)
| Fold | Family | Arm | n | Dates | Sel | Model Brier | Market Brier | dBrier vs INDEP | CI_gid | CI_date | dBrier vs GAUSS | CI_gid | dBrier vs GUMBEL | LL model |
|---|---|---|---:|---:|---|---:|---:|---:|---|---:|---:|---|---:|---:|
| F1 | same_pts_ast_oo | YY | 4239 | 160 | gauss | 0.1859 | 0.1853 | 0.0006 | [0.0000, 0.0011] | [-0.0000, 0.0011] | -0.0020 | [-0.0027, -0.0012] | -0.0019 | 0.5587 |
| F1 | same_pts_ast_oo | NN | 4239 | 160 | gauss | 0.1976 | 0.1980 | -0.0004 | [-0.0010, 0.0002] | [-0.0010, 0.0002] | -0.0008 | [-0.0016, 0.0000] | -0.0007 | 0.5839 |
| F1 | same_pts_reb_oo | YY | 4272 | 160 | gauss | 0.1959 | 0.1962 | -0.0003 | [-0.0012, 0.0006] | [-0.0012, 0.0006] | -0.0037 | [-0.0050, -0.0025] | -0.0037 | 0.5803 |
| F1 | same_pts_reb_oo | NN | 4272 | 160 | gauss | 0.2059 | 0.2074 | -0.0015 | [-0.0025, -0.0006] | [-0.0025, -0.0006] | -0.0019 | [-0.0031, -0.0007] | -0.0019 | 0.6019 |
| F2 | same_pts_ast_oo | YY | 4031 | 159 | gauss | 0.1897 | 0.1896 | 0.0001 | [-0.0005, 0.0007] | [-0.0005, 0.0008] | -0.0016 | [-0.0024, -0.0007] | -0.0015 | 0.5668 |
| F2 | same_pts_ast_oo | NN | 4031 | 159 | gauss | 0.2008 | 0.2015 | -0.0007 | [-0.0013, -0.0001] | [-0.0013, -0.0001] | -0.0003 | [-0.0012, 0.0006] | -0.0003 | 0.5907 |
| F2 | same_pts_reb_oo | YY | 4188 | 159 | gauss | 0.1938 | 0.1938 | 0.0000 | [-0.0009, 0.0010] | [-0.0009, 0.0010] | -0.0039 | [-0.0050, -0.0027] | -0.0038 | 0.5758 |
| F2 | same_pts_reb_oo | NN | 4188 | 159 | gauss | 0.2076 | 0.2092 | -0.0017 | [-0.0028, -0.0006] | [-0.0027, -0.0006] | -0.0013 | [-0.0025, -0.0001] | -0.0012 | 0.6055 |
| F3 | same_pts_ast_oo | YY | 980 | 16 | gauss | 0.1123 | 0.1124 | -0.0001 | [-0.0007, 0.0005] | [-0.0005, 0.0003] | -0.0004 | [-0.0012, 0.0004] | -0.0008 | 0.3651 |
| F3 | same_pts_ast_oo | NN | 980 | 16 | gauss | 0.1865 | 0.1866 | -0.0001 | [-0.0009, 0.0007] | [-0.0009, 0.0006] | -0.0007 | [-0.0017, 0.0004] | -0.0010 | 0.5521 |
| F3 | same_pts_reb_oo | YY | 1026 | 16 | gauss | 0.1430 | 0.1429 | 0.0001 | [-0.0011, 0.0012] | [-0.0013, 0.0012] | -0.0015 | [-0.0028, -0.0002] | -0.0016 | 0.4487 |
| F3 | same_pts_reb_oo | NN | 1026 | 16 | gauss | 0.1904 | 0.1920 | -0.0016 | [-0.0030, -0.0003] | [-0.0026, -0.0004] | 0.0001 | [-0.0012, 0.0015] | -0.0001 | 0.5613 |

## F3 Structural Copula Variant Brier (main pairs, YY/NN)
| Family | Kind | YY Brier | YY LL | YY mean_p | NN Brier | NN LL | NN mean_p |
|---|---|---:|---:|---:|---:|---:|---:|
| same_pts_ast_oo | gauss | 0.1123 | 0.3651 | 0.1818 | 0.1865 | 0.5521 | 0.3545 |
| same_pts_ast_oo | t4 | 0.1123 | 0.3646 | 0.1772 | 0.1865 | 0.5520 | 0.3499 |
| same_pts_ast_oo | t8 | 0.1123 | 0.3646 | 0.1773 | 0.1865 | 0.5520 | 0.3501 |
| same_pts_ast_oo | gumbel | 0.1123 | 0.3648 | 0.1776 | 0.1865 | 0.5521 | 0.3503 |
| same_pts_reb_oo | gauss | 0.1430 | 0.4487 | 0.2284 | 0.1904 | 0.5613 | 0.3230 |
| same_pts_reb_oo | t4 | 0.1428 | 0.4481 | 0.2208 | 0.1908 | 0.5624 | 0.3153 |
| same_pts_reb_oo | t8 | 0.1429 | 0.4481 | 0.2210 | 0.1908 | 0.5623 | 0.3156 |
| same_pts_reb_oo | gumbel | 0.1428 | 0.4481 | 0.2214 | 0.1908 | 0.5623 | 0.3159 |

## F3 Real-Ask RFQ ROI at canonical cut 1.0854 (main lines, exact ceil taker fee)
| Family | Arm | n | dates | ROI | CI_gid | CI_date | p_le0_cons | mean_cost | hit_rate |
|---|---|---:|---:|---:|---|---|---:|---:|---:|
| same_pts_ast_oo | RFQ_ALL_YY | 980 | 16 | -0.1396 | [-0.2335, -0.0346] | [-0.2104, -0.0670] | 1.00000 | 0.2040 | 0.1755 |
| same_pts_ast_oo | RFQ_MODEL_EDGE_YY | 45 | 13 | -0.5806 | [-1.0000, 0.0033] | [-1.0000, -0.0595] | 0.98451 | 0.1060 | 0.0444 |
| same_pts_ast_oo | RFQ_ALL_NN | 980 | 16 | -0.1443 | [-0.2123, -0.0688] | [-0.1919, -0.0866] | 1.00000 | 0.3983 | 0.1755 |
| same_pts_reb_oo | RFQ_ALL_YY | 1026 | 16 | -0.1267 | [-0.2184, -0.0295] | [-0.2083, -0.0239] | 0.99400 | 0.2444 | 0.2135 |
| same_pts_reb_oo | RFQ_MODEL_EDGE_YY | 351 | 16 | -0.0297 | [-0.3416, 0.2880] | [-0.3196, 0.3559] | 0.58571 | 0.0998 | 0.0969 |
| same_pts_reb_oo | RFQ_ALL_NN | 1026 | 16 | -0.0271 | [-0.0959, 0.0384] | [-0.0909, 0.0275] | 0.82659 | 0.3506 | 0.2135 |
| same_pts_reb_oo | RFQ_MODEL_EDGE_NN | 71 | 16 | 0.2288 | [-0.4779, 1.0155] | [-0.5951, 1.1036] | 0.29985 | 0.1032 | 0.4648 |
| ALL | RFQ_ALL_YY | 2006 | 16 | -0.1324 | [-0.2090, -0.0503] | [-0.1870, -0.0604] | 0.99950 | 0.2247 | 0.1949 |
| ALL | RFQ_MODEL_EDGE_YY | 396 | 16 | -0.0957 | [-0.3714, 0.1897] | [-0.3521, 0.2323] | 0.76162 | 0.1005 | 0.0909 |
| ALL | RFQ_ALL_NN | 2006 | 16 | -0.0881 | [-0.1433, -0.0283] | [-0.1341, -0.0412] | 0.99900 | 0.3739 | 0.1949 |
| ALL | RFQ_MODEL_EDGE_NN | 76 | 16 | 0.1506 | [-0.5646, 0.9482] | [-0.6165, 0.9514] | 0.35732 | 0.1029 | 0.4605 |

## Break-Even Cut Frontier (main lines, game-cluster bootstrap 95% CI)
| Family | Arm | BE cut | BE CI_gid | ROI@1.00 | ROI@1.04 | ROI@1.06 | ROI@1.08 | ROI@1.0854 | ROI@1.10 | ROI@1.12 |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| same_pts_ast_oo | RFQ_ALL_YY | - | [1.0013, 1.0698] | -0.0691 | -0.1034 | -0.1198 | -0.1355 | -0.1396 | -0.1504 | -0.1647 |
| same_pts_ast_oo | RFQ_MODEL_EDGE_YY | - | [1.0013, 1.1007] | -0.1155 | -0.1908 | -0.2656 | -0.6983 | -0.5806 | -0.6799 | - |
| same_pts_ast_oo | RFQ_ALL_NN | - | [1.0006, 1.0398] | -0.0743 | -0.1084 | -0.1246 | -0.1402 | -0.1443 | -0.1552 | -0.1695 |
| same_pts_ast_oo | RFQ_MODEL_EDGE_NN | 1.0051 | [1.0005, 1.0251] | 0.0218 | - | - | - | - | - | - |
| same_pts_reb_oo | RFQ_ALL_YY | - | [1.0013, 1.0847] | -0.0555 | -0.0904 | -0.1067 | -0.1226 | -0.1267 | -0.1378 | -0.1524 |
| same_pts_reb_oo | RFQ_MODEL_EDGE_YY | 1.0080 | [1.0004, 1.0978] | -0.0040 | -0.0354 | -0.0315 | -0.0457 | -0.0297 | -0.0863 | -0.0432 |
| same_pts_reb_oo | RFQ_ALL_NN | 1.0551 | [1.0062, 1.1122] | 0.0530 | 0.0140 | -0.0045 | -0.0223 | -0.0271 | -0.0395 | -0.0559 |
| same_pts_reb_oo | RFQ_MODEL_EDGE_NN | - | [1.0010, 1.0785] | 0.0865 | 0.1073 | 0.0569 | 0.0374 | 0.2288 | 0.4308 | 0.6181 |
| ALL | RFQ_ALL_YY | - | [1.0005, 1.0566] | -0.0615 | -0.0961 | -0.1125 | -0.1283 | -0.1324 | -0.1434 | -0.1579 |
| ALL | RFQ_MODEL_EDGE_YY | - | [1.0012, 1.1171] | -0.0294 | -0.0735 | -0.0824 | -0.1481 | -0.0957 | -0.1364 | -0.0510 |
| ALL | RFQ_ALL_NN | - | [1.0012, 1.0622] | -0.0132 | -0.0497 | -0.0670 | -0.0837 | -0.0881 | -0.0997 | -0.1150 |
| ALL | RFQ_MODEL_EDGE_NN | 1.0535 | [1.0010, 1.0995] | 0.0820 | 0.0691 | 0.0383 | -0.0186 | 0.1506 | 0.3836 | 0.6181 |
- Full cut grid (1.00 to 1.12 step 0.005 plus 1.0854) per-row ROI/CI is in the study JSON under `folds.F3.roi_frontier`.

## F3 Alt-Ladder Results (real asks, at least one alt line)
- Alt coverage: {'n': 9148, 'dates': 16, 'games': 104, 'by_family': {'same_pts_reb_oo': 5385, 'same_pts_ast_oo': 3763}}
- ALT same_pts_ast_oo YY: n=3763, dates=16, dBrier vs INDEP=-0.0002 CI_gid=[-0.0005, 0.0001], vs GAUSS=-0.0000 CI_gid=[-0.0004, 0.0004].
- ALT same_pts_ast_oo NN: n=3763, dates=16, dBrier vs INDEP=-0.0001 CI_gid=[-0.0005, 0.0003], vs GAUSS=-0.0001 CI_gid=[-0.0006, 0.0004].
- ALT ROI same_pts_ast_oo RFQ_ALL_YY: n=3763, ROI=-0.1178, CI_gid=[-0.1917, -0.0518], CI_date=[-0.1780, -0.0650], p_le0_cons=1.00000.
- ALT ROI same_pts_ast_oo RFQ_ALL_NN: n=3763, ROI=-0.1139, CI_gid=[-0.1616, -0.0663], CI_date=[-0.1568, -0.0807], p_le0_cons=1.00000.
- ALT ROI same_pts_ast_oo RFQ_MODEL_EDGE_YY: n=68, ROI=0.1446, CI_gid=[-0.7780, 1.2423], CI_date=[-0.7629, 1.2641], p_le0_cons=0.41779.
- ALT same_pts_reb_oo YY: n=5385, dates=16, dBrier vs INDEP=0.0002 CI_gid=[-0.0002, 0.0005], vs GAUSS=-0.0007 CI_gid=[-0.0011, -0.0004].
- ALT same_pts_reb_oo NN: n=5385, dates=16, dBrier vs INDEP=-0.0006 CI_gid=[-0.0010, -0.0001], vs GAUSS=0.0002 CI_gid=[-0.0003, 0.0007].
- ALT ROI same_pts_reb_oo RFQ_ALL_YY: n=5385, ROI=-0.1497, CI_gid=[-0.1916, -0.1077], CI_date=[-0.1845, -0.0934], p_le0_cons=1.00000.
- ALT ROI same_pts_reb_oo RFQ_ALL_NN: n=5385, ROI=-0.0810, CI_gid=[-0.1177, -0.0452], CI_date=[-0.1127, -0.0568], p_le0_cons=1.00000.
- ALT ROI same_pts_reb_oo RFQ_MODEL_EDGE_YY: n=878, ROI=-0.2903, CI_gid=[-0.5536, -0.0244], CI_date=[-0.4956, -0.0305], p_le0_cons=0.98351.
- ALT ROI same_pts_reb_oo RFQ_MODEL_EDGE_NN: n=235, ROI=0.3192, CI_gid=[-0.1436, 0.8755], CI_date=[-0.2977, 1.0866], p_le0_cons=0.18041.
- ALT ALL YY: n=9148, dates=16, dBrier vs INDEP=0.0000 CI_gid=[-0.0003, 0.0003], vs GAUSS=-0.0005 CI_gid=[-0.0010, -0.0001].
- ALT ALL NN: n=9148, dates=16, dBrier vs INDEP=-0.0004 CI_gid=[-0.0007, 0.0000], vs GAUSS=-0.0001 CI_gid=[-0.0007, 0.0005].
- ALT ROI ALL RFQ_ALL_YY: n=9148, ROI=-0.1368, CI_gid=[-0.1808, -0.0925], CI_date=[-0.1677, -0.0955], p_le0_cons=1.00000.
- ALT ROI ALL RFQ_ALL_NN: n=9148, ROI=-0.0949, CI_gid=[-0.1296, -0.0592], CI_date=[-0.1270, -0.0730], p_le0_cons=1.00000.
- ALT ROI ALL RFQ_MODEL_EDGE_YY: n=946, ROI=-0.2515, CI_gid=[-0.4988, 0.0031], CI_date=[-0.4593, 0.0175], p_le0_cons=0.97351.
- ALT ROI ALL RFQ_MODEL_EDGE_NN: n=239, ROI=0.2928, CI_gid=[-0.1881, 0.8230], CI_date=[-0.3145, 1.0483], p_le0_cons=0.20190.

## Gates, Frozen Evaluator / Blind Recompute & Shadow Maker Diagnostic
- Primary F3 panel: F3_REAL_ASK_PAIR:same_pts_reb_oo n=1026 selection=largest_family_fallback; frozen metrics: {'n': 1026, 'hit_rate': 0.2134502923976608, 'brier': 0.14301828419995324, 'log_loss': 0.44873090155262946, 'brier_model': 0.14301828419995324, 'brier_market': 0.14359897040122785, 'brier_skill_vs_market': 0.004043804768600445, 'roi_post_fee': -0.12670594640757507, 'p_value_roi_post_fee_le0': 0.9945027486256871}; blind_recompute: PROMOTE_OK.
- Gates: F1/F2/F3 pass vs INDEP both metrics: ['same_pts_reb_oo'] / ['same_pts_reb_oo'] / ['same_pts_reb_oo']; vs GAUSS_COPULA: ['same_pts_ast_oo', 'same_pts_reb_oo'] / ['same_pts_ast_oo', 'same_pts_reb_oo'] / []; vs GUMBEL_COPULA: ['same_pts_ast_oo', 'same_pts_reb_oo'] / ['same_pts_ast_oo', 'same_pts_reb_oo'] / []; alt vs INDEP/GAUSS: ['same_pts_reb_oo'] / ['ALL', 'same_pts_reb_oo']; matched INDEP=['same_pts_reb_oo'], matched GAUSS=[], matched INDEP&GAUSS=[]; matched EDGE YY=[], NN=[].
- Shadow maker diagnostic (CoS-064 Guardrail 3): maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; cache_rows=9989, NBA_rows=5536, dates=9 (['2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); bid fill_rate=0.1223, adverse_vs_all=0.0358, ROI_fill=-0.0361; bid+1c fill_rate=0.2666, adverse_vs_all=0.0152, ROI_fill=-0.0292. Shadow coverage <15 ET dates -> diagnostic only; no maker-ROI/EDGE claim.
- Verdict rule: EDGE = DEPLOYABLE_FIX AND matched family (beats INDEP and GAUSSIAN-copula baselines on BOTH Brier & log-loss in F1, F2 and F3 with gid+date clustered CI and BH q<=0.05) also has positive post-fee F3 real-ask RFQ ROI (CI>0, 15+ ET dates); DEPLOYABLE FIX = coverage gate AND matched probability family beating BOTH independent and Gaussian-copula baselines in all folds; else NO EDGE.

## Guardrails & Artifacts
- Strictly read-only derived parquet/quote archive; zero SQLite writes; zero `translated_main_fair`/synthetic-ask ROI rows; real-vig `consensus_main` historical marginals and real Kalshi YES/NO asks only; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; RFQ cut 1.0854 plus break-even cut frontier with game-cluster bootstrap 95% CI. No live wiring, API calls, secrets, bets, or git commit/push. Frozen-evaluator temp prediction dumps deleted; intermediate raw prediction dumps not retained.
- Artifacts: script `fbq668_fbq623_decomposition_extension_pts_ast_and_pts_reb_oo.py`, JSON `fbq668_fbq623_decomposition_extension_pts_ast_and_pts_reb_oo.json`, report `fbq668_fbq623_decomposition_extension_pts_ast_and_pts_reb_oo.md`.
