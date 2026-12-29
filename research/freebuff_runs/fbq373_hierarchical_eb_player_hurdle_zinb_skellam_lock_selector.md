# FBQ-373 Hierarchical Empirical-Bayes Player-Level Hurdle-ZINB & Skellam Distributional Prop Engine with Venn-Abers Lock Selector (35-75c)

Generated: 2026-12-23T13:59:35  |  Band: [0.35, 0.75]c  |  seed=3732026 B=1000  |  p_low thresholds: [0.65, 0.75, 0.8]  |  spread<= 0.05 (sensitivity 0.06)

## Verdict: NO EDGE

- EDGE = False (candidates passing F1+F2 replicated gate: 0, of which with non-negative Dec-2026 forward taker ROI: 0)
- DEPLOYABLE_FIX = False (checks: {'F1:d_brier_fair': False, 'F1:d_brier_coarse': True, 'F1:d_ll_fair': False, 'F1:d_ll_coarse': True, 'F2:d_brier_fair': False, 'F2:d_brier_coarse': True, 'F2:d_ll_fair': False, 'F2:d_ll_coarse': True})
- EDGE rule: player-level Hurdle-ZINB p_low selector in 35-75c: realized hit>=80% AND post-fee taker ROI>0 AND BH q<=0.05 replicated in BOTH F1 and F2, plus non-negative Dec-2026 forward taker ROI for the matched cell
- DEPLOY rule: pooled NBA+NHL: player-level Hurdle-ZINB beats BOTH market fair AND coarse FBQ-350 hurdle-ZINB on OOS Brier AND log-loss in BOTH F1 and F2 with paired date-clustered 95% CI hi<0 (8/8 checks)

## 1. Design (pre-registered)

Player-level Hurdle-ZINB distributional prop engine: empirical-Bayes shrunk zero-rate and count-mean priors (player -> usage-tercile -> league; kappa_z beta-binomial, kappa_m gamma-Poisson marginal ML), NB2 count core with analytic-skellam margin tilt theta (A=(T+m)/2, B=(T-m)/2), IRLS-logistic hurdle with logit(z_shrunk) offset, Venn-Abers OOF p_low selector over the 35-75c band (one-sided ask-fair<=0.05). Coarse comparator replicates the FBQ-350 (market,line)-keyed hurdle-ZINB. Folds: F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26, both sports, asserted zero gid/date overlap and strict chronology; Nov 28-29 excluded throughout; exact Kalshi ceil fees (taker 7%, maker 1.75%); B=1000 date- and gid-clustered bootstrap; BH+Holm over the pre-registered family.

Pre-registered family: n_planned=36 (sport x fold x regime x threshold). Primary multiplicity family: player-level Hierarchical-EB Hurdle-ZINB Venn-Abers p_low selector cells in the 35-75c band (spread<=0.05); cells with n>=MIN_TEST_N enter BH/Holm; regimes {all, zero_infl}; thresholds {0.65,0.75,0.80}; sports {NBA,NHL,POOLED}; folds {F1,F2}.

## 2. Panels and fold diagnostics

| sport | leg rows | game rows | players | seasons | date range |
|---|---|---|---|---|---|
| NBA | 770828 | 73146 | 615 | {'2024-25': 267500, '2025-26': 255624, '2023-24': 247704} | 2023-10-24..2026-04-12 |
| NHL | 20102 | 8932 | 477 | {'2023-24': 7962, '2025-26': 6124, '2024-25': 6016} | 2023-10-10..2026-04-16 |

| sport | fold | train/test legs | band | sp<=0.05 | final | zero_infl | blowout | gid/date overlap |
|---|---|---|---|---|---|---|---|---|
| NBA | F1 | 247704/267500 | 267500 | 123666 | 123666 | 0.1203 | 0.3239 | 0/0 |
| NBA | F2 | 515204/255624 | 255624 | 118674 | 118674 | 0.1208 | 0.2759 | 0/0 |
| NHL | F1 | 7962/6016 | 6016 | 5935 | 5935 | 0.4915 | 0.1751 | 0/0 |
| NHL | F2 | 13978/6124 | 6124 | 6034 | 6034 | 0.4998 | 0.0858 | 0/0 |

## 3. OOS calibration diagnostics (raw p_over vs fair)

| sport | fold | market | n | raw Brier | VA Brier | fair Brier | resid mean/sd | corr(resid, y-fair) |
|---|---|---|---|---|---|---|---|---|
| NBA | F1 | pts | 102522 | 0.2094 | 0.2379 | 0.1901 | -0.7869/0.9142 | 0.0255 |
| NBA | F1 | reb | 73223 | 0.1486 | 0.1689 | 0.1391 | -0.9975/1.2405 | 0.0425 |
| NBA | F1 | ast | 52537 | 0.1601 | 0.1987 | 0.1451 | -1.2112/1.4805 | 0.0343 |
| NBA | F1 | tpm | 39218 | 0.1596 | 0.1780 | 0.1416 | -1.2554/1.2678 | -0.0009 |
| NBA | F2 | pts | 99164 | 0.2122 | 0.2431 | 0.1890 | -0.7827/0.9510 | 0.0168 |
| NBA | F2 | reb | 70730 | 0.1477 | 0.1669 | 0.1389 | -0.9066/1.2849 | 0.0382 |
| NBA | F2 | ast | 49019 | 0.1620 | 0.1812 | 0.1445 | -1.0786/1.3617 | 0.0339 |
| NBA | F2 | tpm | 36711 | 0.1595 | 0.1762 | 0.1435 | -1.2162/1.2716 | 0.0016 |
| NHL | F1 | player_points | 2994 | 0.3076 | 0.2575 | 0.2422 | -0.0000/0.5567 | 0.0148 |
| NHL | F1 | player_shots_on_goal | 3022 | 0.2736 | 0.2490 | 0.2462 | -0.0000/0.3198 | 0.0438 |
| NHL | F2 | player_points | 3104 | 0.2777 | 0.2408 | 0.2393 | -0.0000/0.4455 | 0.0953 |
| NHL | F2 | player_shots_on_goal | 3020 | 0.2661 | 0.2497 | 0.2429 | -0.0000/0.3438 | 0.0036 |

## 4. Baselines and comparators (band, all rows)

| cell | kind | n | hit | Brier model/fair | LL model/fair | taker ROI% | BH q (ROI) |
|---|---|---|---|---|---|---|---|
| NBA_F1_all_band | baseline | 123666 | 0.5962 | 0.2498/0.2306 | 0.6938/0.6532 | -4.98 | n/a |
| NHL_F1_all_band | baseline | 5935 | 0.5011 | 0.2538/0.2450 | 0.7018/0.6831 | -9.58 | n/a |
| POOLED_F1_all_band | baseline | 129601 | 0.5918 | 0.2500/0.2312 | 0.6942/0.6546 | -5.17 | n/a |
| NBA_F2_all_band | baseline | 118674 | 0.5971 | 0.2520/0.2305 | 0.6991/0.6530 | -4.89 | n/a |
| NHL_F2_all_band | baseline | 6034 | 0.5015 | 0.2457/0.2419 | 0.6845/0.6766 | -9.70 | n/a |
| POOLED_F2_all_band | baseline | 124708 | 0.5925 | 0.2517/0.2310 | 0.6984/0.6541 | -5.10 | n/a |
| NBA_F1_coarse_zinb_band | comparator | 123666 | 0.5962 | 0.2816/0.2306 | 0.7944/0.6532 | -4.98 | n/a |
| NBA_F1_beta_cal_band | comparator | 123666 | 0.5962 | 0.2515/0.2306 | 0.6975/0.6532 | -4.98 | n/a |
| NHL_F1_coarse_zinb_band | comparator | 5935 | 0.5011 | 0.2593/0.2450 | 0.7133/0.6831 | -9.58 | n/a |
| NHL_F1_beta_cal_band | comparator | 5935 | 0.5011 | 0.2521/0.2450 | 0.6980/0.6831 | -9.58 | n/a |
| POOLED_F1_coarse_zinb_band | comparator | 129601 | 0.5918 | 0.2806/0.2312 | 0.7907/0.6546 | -5.17 | n/a |
| POOLED_F1_beta_cal_band | comparator | 129601 | 0.5918 | 0.2515/0.2312 | 0.6976/0.6546 | -5.17 | n/a |
| NBA_F2_coarse_zinb_band | comparator | 118674 | 0.5971 | 0.2813/0.2305 | 0.7910/0.6530 | -4.89 | n/a |
| NBA_F2_beta_cal_band | comparator | 118674 | 0.5971 | 0.2533/0.2305 | 0.7020/0.6530 | -4.89 | n/a |
| NHL_F2_coarse_zinb_band | comparator | 6034 | 0.5015 | 0.2513/0.2419 | 0.6968/0.6766 | -9.70 | n/a |
| NHL_F2_beta_cal_band | comparator | 6034 | 0.5015 | 0.2453/0.2419 | 0.6837/0.6766 | -9.70 | n/a |
| POOLED_F2_coarse_zinb_band | comparator | 124708 | 0.5925 | 0.2798/0.2310 | 0.7865/0.6541 | -5.10 | n/a |
| POOLED_F2_beta_cal_band | comparator | 124708 | 0.5925 | 0.2530/0.2310 | 0.7011/0.6541 | -5.10 | n/a |

## 5. Deploy deltas: player EB-ZINB vs fair vs coarse (paired, date-clustered CI primary)

| scope | fold | n | Brier p/f/c | d vs fair [CI] | d vs coarse [CI] | LL p/f/c | dLL vs fair [CI] | dLL vs coarse [CI] |
|---|---|---|---|---|---|---|---|---|
| NBA | F1 | 123666 | 0.2498/0.2306/0.2816 | 0.0192 [0.0177, 0.0207] | -0.0319 [-0.0352, -0.0284] | 0.6938/0.6532/0.7944 | 0.0406 [0.0374, 0.0438] | -0.1006 [-0.1093, -0.0917] |
| NHL | F1 | 5935 | 0.2538/0.2450/0.2593 | 0.0088 [0.0040, 0.0134] | -0.0055 [-0.0098, -0.0011] | 0.7018/0.6831/0.7133 | 0.0188 [0.0088, 0.0284] | -0.0115 [-0.0205, -0.0021] |
| POOLED | F1 | 129601 | 0.2500/0.2312/0.2806 | 0.0187 [0.0172, 0.0203] | -0.0307 [-0.0341, -0.0274] | 0.6942/0.6546/0.7907 | 0.0396 [0.0363, 0.0429] | -0.0965 [-0.1052, -0.0879] |
| NBA | F2 | 118674 | 0.2520/0.2305/0.2813 | 0.0215 [0.0198, 0.0231] | -0.0293 [-0.0331, -0.0254] | 0.6991/0.6530/0.7910 | 0.0461 [0.0422, 0.0495] | -0.0919 [-0.1019, -0.0817] |
| NHL | F2 | 6034 | 0.2457/0.2419/0.2513 | 0.0038 [0.0000, 0.0074] | -0.0056 [-0.0097, -0.0008] | 0.6845/0.6766/0.6968 | 0.0078 [0.0001, 0.0152] | -0.0123 [-0.0211, -0.0023] |
| POOLED | F2 | 124708 | 0.2517/0.2310/0.2798 | 0.0207 [0.0191, 0.0221] | -0.0281 [-0.0320, -0.0246] | 0.6984/0.6541/0.7865 | 0.0442 [0.0408, 0.0474] | -0.0881 [-0.0985, -0.0791] |

## 6. Pre-registered selector cells (player EB-ZINB, 35-75c, spread<=0.05)

| cell | n | hit | ask | model p | taker ROI% | p>0 | BH q | Holm p | edge>p0 |
|---|---|---|---|---|---|---|---|---|---|
| NBA_F1_player_eb_zinb_all_plow>=0.65 | 18662 | 0.6684 | 0.6567 | 0.7330 | -1.23 | 0.9500 | 1.0000 | 1.0000 | 0.0120 |
| NBA_F1_player_eb_zinb_all_plow>=0.75 | 5624 | 0.7109 | 0.6739 | 0.8104 | 2.45 | 0.0190 | 0.2657 | 0.5315 | 0.0010 |
| NBA_F1_player_eb_zinb_all_plow>=0.8 | 2548 | 0.7182 | 0.6800 | 0.8426 | 2.60 | 0.0519 | 0.3133 | 1.0000 | 0.0030 |
| NBA_F1_player_eb_zinb_zero_infl_plow>=0.65 | 719 | 0.6495 | 0.6818 | 0.7253 | -7.45 | 0.9970 | 1.0000 | 1.0000 | 0.9600 |
| NBA_F1_player_eb_zinb_zero_infl_plow>=0.75 | 182 | 0.7143 | 0.6957 | 0.7980 | -0.20 | 0.4575 | 0.9411 | 1.0000 | 0.2358 |
| NBA_F1_player_eb_zinb_zero_infl_plow>=0.8 | 72 | 0.7500 | 0.6995 | 0.8329 | 4.23 | 0.2697 | 0.7552 | 1.0000 | 0.1648 |
| NBA_F2_player_eb_zinb_all_plow>=0.65 | 22048 | 0.6494 | 0.6512 | 0.7354 | -3.24 | 1.0000 | 1.0000 | 1.0000 | 0.6294 |
| NBA_F2_player_eb_zinb_all_plow>=0.75 | 7349 | 0.6842 | 0.6679 | 0.8106 | -0.55 | 0.6913 | 1.0000 | 1.0000 | 0.0170 |
| NBA_F2_player_eb_zinb_all_plow>=0.8 | 3612 | 0.7096 | 0.6781 | 0.8437 | 1.64 | 0.1059 | 0.3706 | 1.0000 | 0.0010 |
| NBA_F2_player_eb_zinb_zero_infl_plow>=0.65 | 1274 | 0.6429 | 0.6716 | 0.7155 | -7.05 | 1.0000 | 1.0000 | 1.0000 | 0.9860 |
| NBA_F2_player_eb_zinb_zero_infl_plow>=0.75 | 164 | 0.7012 | 0.7007 | 0.7933 | -2.70 | 0.6793 | 1.0000 | 1.0000 | 0.4995 |
| NBA_F2_player_eb_zinb_zero_infl_plow>=0.8 | 56 | 0.8036 | 0.7109 | 0.8327 | 9.94 | 0.0849 | 0.3706 | 1.0000 | 0.0430 |
| NHL_F1_player_eb_zinb_all_plow>=0.65 | 323 | 0.5294 | 0.5899 | 0.7167 | -13.20 | 0.9960 | 1.0000 | 1.0000 | 0.9850 |
| NHL_F1_player_eb_zinb_all_plow>=0.75 | 6 | 0.8333 | 0.5999 | 0.8353 | 34.42 | 0.1568 | n/a | n/a | 0.1568 |
| NHL_F1_player_eb_zinb_all_plow>=0.8 | 6 | 0.8333 | 0.5999 | 0.8353 | 34.42 | 0.1568 | n/a | n/a | 0.1568 |
| NHL_F1_player_eb_zinb_zero_infl_plow>=0.65 | 323 | 0.5294 | 0.5899 | 0.7167 | -13.20 | 0.9960 | 1.0000 | 1.0000 | 0.9850 |
| NHL_F1_player_eb_zinb_zero_infl_plow>=0.75 | 6 | 0.8333 | 0.5999 | 0.8353 | 34.42 | 0.1568 | n/a | n/a | 0.1568 |
| NHL_F1_player_eb_zinb_zero_infl_plow>=0.8 | 6 | 0.8333 | 0.5999 | 0.8353 | 34.42 | 0.1568 | n/a | n/a | 0.1568 |
| NHL_F2_player_eb_zinb_all_plow>=0.65 | 324 | 0.6358 | 0.6094 | 0.6839 | 1.02 | 0.4366 | 0.9411 | 1.0000 | 0.2228 |
| NHL_F2_player_eb_zinb_all_plow>=0.75 | 3 | 1.0000 | 0.7027 | 0.8512 | 38.37 | n/a | n/a | n/a | n/a |
| NHL_F2_player_eb_zinb_all_plow>=0.8 | 3 | 1.0000 | 0.7027 | 0.8512 | 38.37 | n/a | n/a | n/a | n/a |
| NHL_F2_player_eb_zinb_zero_infl_plow>=0.65 | 285 | 0.6316 | 0.6081 | 0.6859 | 0.55 | 0.4705 | 0.9411 | 1.0000 | 0.2378 |
| NHL_F2_player_eb_zinb_zero_infl_plow>=0.75 | 3 | 1.0000 | 0.7027 | 0.8512 | 38.37 | n/a | n/a | n/a | n/a |
| NHL_F2_player_eb_zinb_zero_infl_plow>=0.8 | 3 | 1.0000 | 0.7027 | 0.8512 | 38.37 | n/a | n/a | n/a | n/a |
| POOLED_F1_player_eb_zinb_all_plow>=0.65 | 18985 | 0.6661 | 0.6556 | 0.7328 | -1.41 | 0.9790 | 1.0000 | 1.0000 | 0.0340 |
| POOLED_F1_player_eb_zinb_all_plow>=0.75 | 5630 | 0.7110 | 0.6738 | 0.8105 | 2.48 | 0.0190 | 0.2657 | 0.5315 | 0.0010 |
| POOLED_F1_player_eb_zinb_all_plow>=0.8 | 2554 | 0.7185 | 0.6798 | 0.8425 | 2.66 | 0.0500 | 0.3133 | 1.0000 | 0.0030 |
| POOLED_F1_player_eb_zinb_zero_infl_plow>=0.65 | 1042 | 0.6123 | 0.6533 | 0.7226 | -9.06 | 0.9990 | 1.0000 | 1.0000 | 0.9920 |
| POOLED_F1_player_eb_zinb_zero_infl_plow>=0.75 | 188 | 0.7181 | 0.6927 | 0.7992 | 0.76 | 0.4366 | 0.9411 | 1.0000 | 0.2108 |
| POOLED_F1_player_eb_zinb_zero_infl_plow>=0.8 | 78 | 0.7564 | 0.6919 | 0.8331 | 6.25 | 0.1908 | 0.5936 | 1.0000 | 0.0949 |
| POOLED_F2_player_eb_zinb_all_plow>=0.65 | 22372 | 0.6492 | 0.6506 | 0.7346 | -3.19 | 1.0000 | 1.0000 | 1.0000 | 0.6174 |
| POOLED_F2_player_eb_zinb_all_plow>=0.75 | 7352 | 0.6843 | 0.6679 | 0.8107 | -0.53 | 0.6843 | 1.0000 | 1.0000 | 0.0160 |
| POOLED_F2_player_eb_zinb_all_plow>=0.8 | 3615 | 0.7098 | 0.6781 | 0.8437 | 1.67 | 0.1009 | 0.3706 | 1.0000 | 0.0010 |
| POOLED_F2_player_eb_zinb_zero_infl_plow>=0.65 | 1559 | 0.6408 | 0.6600 | 0.7101 | -5.77 | 0.9980 | 1.0000 | 1.0000 | 0.9431 |
| POOLED_F2_player_eb_zinb_zero_infl_plow>=0.75 | 167 | 0.7066 | 0.7007 | 0.7943 | -1.96 | 0.6513 | 1.0000 | 1.0000 | 0.4426 |
| POOLED_F2_player_eb_zinb_zero_infl_plow>=0.8 | 59 | 0.8136 | 0.7105 | 0.8336 | 11.37 | 0.0559 | 0.3133 | 1.0000 | 0.0250 |

Multiplicity: family_planned=36, tested n>=10=28; min BH q (ROI)=0.2657, BH q<=0.05 count=0, min Holm p=0.5315, Holm<=0.05 count=0; min BH q (edge>p0)=0.0070, BH q<=0.05 count=7.

## 7. F3 Dec-2026 forward real-ask sanity check (zero-refit)

Window 2026-12-01..2026-12-13; band rows=1732, spread<=0.05 rows=1732, final side rows=1732, by sport={'NBA': 1659, 'NHL': 73}. Zero-refit Dec 1-23 2026 real Kalshi asks. Pipelines/VA/beta frozen on all pre-forward histories; player priors frozen at last pre-forward game; regime features (b2b/spread/pace) unavailable forward -> neutral 0. Mapped markets: NBA points/rebounds/assists/threes, NHL points.

| cell | n | hit | ask | taker ROI% | p>0 | Brier model/fair |
|---|---|---|---|---|---|---|
| FWD_Dec2026_all_band | 1732 | 0.6911 | 0.7014 | -4.20 | 1.0000 | 0.2449/0.2133 |
| FWD_NBA_all_plow>=0.65 | 294 | 0.6293 | 0.7150 | -14.38 | 1.0000 | 0.2467/0.2398 |
| FWD_NBA_all_plow>=0.75 | 53 | 0.6226 | 0.7160 | -15.41 | 0.9940 | 0.2640/0.2334 |
| FWD_NBA_all_plow>=0.8 | 22 | 0.5909 | 0.7132 | -19.40 | 0.9560 | 0.2857/0.2450 |
| FWD_NBA_zero_infl_plow>=0.65 | 130 | 0.6385 | 0.7086 | -12.37 | 0.9471 | 0.2420/0.2360 |
| FWD_NBA_zero_infl_plow>=0.75 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |
| FWD_NBA_zero_infl_plow>=0.8 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |
| FWD_NHL_all_plow>=0.65 | 49 | 0.5714 | 0.7027 | -20.93 | 0.9970 | 0.2690/0.2671 |
| FWD_NHL_all_plow>=0.75 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |
| FWD_NHL_all_plow>=0.8 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |
| FWD_NHL_zero_infl_plow>=0.65 | 49 | 0.5714 | 0.7027 | -20.93 | 0.9970 | 0.2690/0.2671 |
| FWD_NHL_zero_infl_plow>=0.75 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |
| FWD_NHL_zero_infl_plow>=0.8 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |
| FWD_POOLED_all_plow>=0.65 | 343 | 0.6210 | 0.7132 | -15.30 | 1.0000 | 0.2499/0.2437 |
| FWD_POOLED_all_plow>=0.75 | 53 | 0.6226 | 0.7160 | -15.41 | 0.9940 | 0.2640/0.2334 |
| FWD_POOLED_all_plow>=0.8 | 22 | 0.5909 | 0.7132 | -19.40 | 0.9560 | 0.2857/0.2450 |
| FWD_POOLED_zero_infl_plow>=0.65 | 179 | 0.6201 | 0.7070 | -14.70 | 0.9910 | 0.2494/0.2445 |
| FWD_POOLED_zero_infl_plow>=0.75 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |
| FWD_POOLED_zero_infl_plow>=0.8 | 0 | n/a | n/a | n/a | n/a | n/a/n/a |

## 8. Model card (fit diagnostics)

| sport | fold | market | train_g | kz | km | alpha | theta | hurdle beta | VA mode |
|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | pts | 6356 | 18.4 | 3.9 | 0.2095 | 0.0019 | [0.24044, -0.53962, 0.02002, -0.06471, -0.34967] | oof_gid_kfold |
| NBA | F1 | reb | 6393 | 16.2 | 4.5 | 0.0769 | 0.0013 | [0.45564, -0.16957, -0.31938, -0.05172, -0.65034] | oof_gid_kfold |
| NBA | F1 | ast | 6115 | 5.8 | 2.3 | 0.0997 | 0.0018 | [0.19187, -0.05817, 0.03881, -0.00509, -0.39869] | oof_gid_kfold |
| NBA | F1 | tpm | 5718 | 6.6 | 3.5 | 0.1102 | 0.0021 | [0.10415, -0.14449, 0.06441, -0.03576, -0.14678] | oof_gid_kfold |
| NBA | F2 | pts | 12855 | 18.4 | 4.5 | 0.2244 | 0.0007 | [0.2926, -0.04195, 0.00154, -0.08122, -0.61581] | oof_gid_kfold |
| NBA | F2 | reb | 12798 | 16.2 | 4.5 | 0.0798 | 0.0008 | [0.35836, 0.07717, -0.13063, -0.1056, -0.62476] | oof_gid_kfold |
| NBA | F2 | ast | 12356 | 5.8 | 2.7 | 0.1012 | 0.0010 | [0.26321, -0.07904, -0.04922, -0.011, -0.47212] | oof_gid_kfold |
| NBA | F2 | tpm | 11589 | 5.8 | 3.5 | 0.1181 | 0.0011 | [0.10929, -0.01331, 0.02719, -0.00815, -0.19771] | oof_gid_kfold |
| NHL | F1 | player_points | 1637 | 14.2 | 8.5 | 0.0200 | 0.0539 | [-0.03496, 0.35592, -0.077, -0.05413] | oof_gid_kfold |
| NHL | F1 | player_shots_on_goal | 1534 | 66.8 | 16.2 | 0.0200 | -0.0261 | [-0.0417, 0.43276, -0.10034, 0.16852] | oof_gid_kfold |
| NHL | F2 | player_points | 3122 | 23.8 | 12.5 | 0.0200 | 0.0880 | [-0.03062, 0.22745, 0.01235, -0.12867] | oof_gid_kfold |
| NHL | F2 | player_shots_on_goal | 2914 | 58.8 | 21.0 | 0.0338 | -0.0183 | [-0.05245, 0.34135, -0.03657, 0.15674] | oof_gid_kfold |
| NBA | F3_frozen | pts | 19141 | 23.8 | 4.5 | 0.2335 | 0.0007 | [0.38258, -0.07179, -0.10911, -0.05458, -0.71972] | oof_gid_kfold |
| NBA | F3_frozen | reb | 18938 | 16.2 | 4.5 | 0.0845 | 0.0011 | [0.41476, -0.0565, -0.1304, -0.04359, -0.65694] | oof_gid_kfold |
| NBA | F3_frozen | ast | 17994 | 6.6 | 2.7 | 0.1062 | 0.0010 | [0.2776, -0.0602, -0.03692, -0.01042, -0.50346] | oof_gid_kfold |
| NBA | F3_frozen | tpm | 17073 | 6.6 | 3.5 | 0.1282 | 0.0008 | [0.14542, -0.03777, 0.01843, -0.00721, -0.24279] | oof_gid_kfold |
| NHL | F3_frozen | player_points | 4645 | 27.1 | 12.5 | 0.0201 | 0.0825 | [0.00363, 0.06738, 0.01919, -0.14298] | oof_gid_kfold |
| NHL | F3_frozen | player_shots_on_goal | 4287 | 45.4 | 23.8 | 0.0477 | 0.0027 | [-0.04657, 0.3741, -0.09179, 0.05821] | oof_gid_kfold |

## 9. Limitations

- Historical asks in fs_parlay_legs are sportsbook-implied probability proxies (price_source translated_main_fair / consensus_main / book_contract), not executable Kalshi asks; only the Dec 2026 forward panel has real Kalshi asks (price_source=kalshi_ask).
- Liquidity filter replicates FBQ-350: one-sided ask-fair<=0.05 (sensitivity <=0.06 in fold_diag); forward file has fair==ask so spread is ~0.
- Role tier: position/minutes columns are absent from fs_parlay_legs; hierarchy player -> usage tercile (train-period mean stat) -> league is used instead; NBA minutes-risk enters the hurdle via prior pct_min24 feature.
- NHL player team/home is not directly joinable (fs_nhl_dataset names mostly empty); teams resolved by gid-intersection for 73.3% of rows; unresolved rows get neutral margin 0. NHL margin in goals = +/-1.5*logit(home ML) (scale absorbed by fitted Skellam theta).
- NBA game totals are unavailable in allowed files; Skellam uses league-constant T=224 with signed team margin from spread_proxy_home (= expected home margin, positive=home favored, verified corr 0.93 vs home net-rating diff).
- Nov 28-29 excluded from all fitting/evaluation; strict seasonal walk-forward with asserted zero gid and date overlap.
- Forward panel has no b2b/spread/pace/minutes features; those enter as neutral 0 and only player-prior offsets + frozen coefficients drive Dec-2026 predictions (documented zero-refit limitation).
- Venn-Abers blocks are cross-fitted by gid GroupKFold on train legs (same convention as FBQ-350); OOF features are causal expanding histories, but fold assignment is not chronological.

## 10. Artifacts

- `fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.py` - this script (read-only parquet inputs only; no SQLite opened; no bets/APIs/secrets/live processes; no raw prediction dumps retained).
- `fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.json` - full machine-readable results.
- `fbq373_hierarchical_eb_player_hurdle_zinb_skellam_lock_selector.md` - this report.

