# FBQ-651: FBQ-625 Child #3: Exact 3-Component Discrete FFT (PTS = 3*3PM + 2*2PM + FTM) Conditioned on Shot-Diet Geometry & Ref Whistle Rate

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; generated 2026-12-26T05:22:39.356788+00:00)

## Executive summary
- F3 coverage gate=True (Dec settled ET dates=20, valid settled ticker-sides=58148, matched F3 legs=26824, dates=17, games=105).
- Formal tests=460 (BH<=0.05=136, Holm<=0.05=0); B=2000 gid/ET-date clustered bootstrap.
- Edge pairs=[]; deployable pairs=[]; hist B1 prob pass=96; F3 Kalshi-mid prob pass=0; F3 ROI pass=3.
- RFQ audit: 183 pregame priced combos; containment pair n=50; empirical pair cut OO=+1.0273, UU=+1.0335, const=1.0854.
- Feature coverage: NBA player-games=89122; zone-matched rows=82246; ref crew corr with asof=+0.754.

## Method
- Exact 3-component discrete FFT: PTS = 3*X3(3PM) + 2*X2(2PM) + X1(FTM); X3 and non3=2*X2+X1 NB2 marginals calibrated by bisection to real-vig market marginal tails, non3 PMF from discrete FFT convolution of X2 and X1; joint via t4/Gaussian copula on 3PM and FFT non3; shot-diet group-conditional dispersion/tau and ref/opponent/rim feature-tilted 2PM/FTM split (TRI_NB2_DIET).
- Compound Dirichlet-Multinomial/NB2 attempts FFT (DM_NB2_FFT): total attempts NB2 shared frailty with per-attempt 3PA/2PA/FTA shares and conversions conditioned on causal shot-diet/ref features; exact 2D FFT joint over (3PM, PTS), calibrated to both market marginals.
- Shot-diet geometry (strictly prior-10 causal): 3PA_rate/share, rim_rate (ESPN zone/summary shot coordinates), FT_rate/share, opponent 3PA/rim allowed (drop-vs-switch), referee crew prior FTA rate (shrunk per-official history).
- Benchmarks: B1_market_close (real-vig consensus_main product in F1/F2), Kalshi mid product in F3, and FBQ-625 two-component Student-t copula (COP_T4) head-to-head.

## Data and fixed split
- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA; translated_main_fair rows used=0), `fs_nba_base.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/` parquet glob, `research/forward_tracker/results.jsonl`, `data/raw/nba_v2/box`, `data/raw/nba_box`, `data/nba_factors/player_features.pkl`, `data/nba_factors/team_games.pkl`, `research/matchup_features/phase5_player_perf/cache/espn.jsonl`, `data/raw/nba_v2/summary`, `research/matchup_features/from_officials_context/ref_history/nba_games_refs.csv`, `fbq404_work/shadow_sim.parquet`.
- Expanding WF: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = Dec-2026 real Kalshi asks (16 ET slate_date); zero gid overlap; Nov 28-29 excluded; ET slate_date = UTC -> America/New_York; DNP excluded.

## RFQ multiplier audit
| subset | n | median n_legs | raw cut median | per-leg cut median | pair2 cut estimate | pair2 CI95 |
|---|---|---|---|---|---|---|
| containment_all | 50 | 43.5 | +2.044 | +1.0166 | +1.0335 | [+1.0261, +1.0444] |
| containment_YES_YES | 18 | 43.0 | +1.917 | +1.0136 | +1.0273 | [+1.0126, +1.0468] |
| containment_NO_NO | 18 | 37.5 | +1.820 | +1.0166 | +1.0335 | [+1.0214, +1.0603] |
| containment_MIXED | 14 | 52.5 | +3.463 | +1.0208 | +1.0421 | [+1.0298, +1.0713] |
| noncontainment_all | 133 | 28.0 | +1.532 | +1.0168 | +1.0339 | [+1.0247, +1.0418] |
| noncontainment_YES_YES | 11 | 15.0 | +1.214 | +1.0117 | +1.0235 | [+1.0040, +1.0806] |
| noncontainment_NO_NO | 8 | 19.5 | +1.403 | +1.0205 | +1.0415 | [+1.0032, +1.0736] |
| noncontainment_MIXED | 108 | 30.0 | +1.585 | +1.0173 | +1.0349 | [+1.0250, +1.0432] |
| all_pregame | 183 | 34.0 | +1.630 | +1.0168 | +1.0338 | [+1.0274, +1.0405] |

## NBA same_pts_tpm F1/F2 walk-forward vs B1_market_close (real-vig consensus_main product)
| fold | cell | model | n | hit | mean B1 | mean model | dBrier | CI_gid | dLL | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | FBQ625_COP_T4 | 5842 | +0.344 | +0.240 | +0.341 | -0.01102 | [-0.0132, -0.0089] | -0.02765 | +0.0025 |
| F1 | same_pts_tpm_oo | TRI_NB2_T4 | 5842 | +0.344 | +0.240 | +0.367 | -0.00929 | [-0.0124, -0.0062] | -0.01976 | +0.0025 |
| F1 | same_pts_tpm_oo | TRI_NB2_GAUSS | 5842 | +0.344 | +0.240 | +0.367 | -0.00930 | [-0.0124, -0.0062] | -0.01985 | +0.0025 |
| F1 | same_pts_tpm_oo | TRI_NB2_DIET | 5842 | +0.344 | +0.240 | +0.368 | -0.00883 | [-0.0119, -0.0056] | -0.01224 | +0.0025 |
| F1 | same_pts_tpm_oo | DM_NB2_FFT | 5842 | +0.344 | +0.240 | +0.372 | -0.01122 | [-0.0142, -0.0084] | -0.02810 | +0.0025 |
| F1 | same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 5842 | +0.344 | +0.240 | +0.377 | -0.00761 | [-0.0109, -0.0043] | -0.01024 | +0.0025 |
| F1 | same_pts_tpm_uu | FBQ625_COP_T4 | 5842 | +0.404 | +0.260 | +0.399 | -0.02074 | [-0.0237, -0.0177] | -0.04981 | +0.0025 |
| F1 | same_pts_tpm_uu | TRI_NB2_T4 | 5842 | +0.404 | +0.260 | +0.388 | -0.01936 | [-0.0228, -0.0160] | -0.03227 | +0.0025 |
| F1 | same_pts_tpm_uu | TRI_NB2_GAUSS | 5842 | +0.404 | +0.260 | +0.388 | -0.01938 | [-0.0226, -0.0163] | -0.03390 | +0.0025 |
| F1 | same_pts_tpm_uu | TRI_NB2_DIET | 5842 | +0.404 | +0.260 | +0.389 | -0.01919 | [-0.0224, -0.0159] | -0.02688 | +0.0025 |
| F1 | same_pts_tpm_uu | DM_NB2_FFT | 5842 | +0.404 | +0.260 | +0.393 | -0.02145 | [-0.0245, -0.0183] | -0.05131 | +0.0025 |
| F1 | same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 5842 | +0.404 | +0.260 | +0.366 | -0.01750 | [-0.0203, -0.0145] | -0.03449 | +0.0025 |
| F2 | same_pts_tpm_oo | FBQ625_COP_T4 | 5476 | +0.352 | +0.242 | +0.343 | -0.01221 | [-0.0143, -0.0100] | -0.03096 | +0.0025 |
| F2 | same_pts_tpm_oo | TRI_NB2_T4 | 5476 | +0.352 | +0.242 | +0.364 | -0.01053 | [-0.0137, -0.0074] | -0.02114 | +0.0025 |
| F2 | same_pts_tpm_oo | TRI_NB2_GAUSS | 5476 | +0.352 | +0.242 | +0.363 | -0.01058 | [-0.0139, -0.0073] | -0.02143 | +0.0025 |
| F2 | same_pts_tpm_oo | TRI_NB2_DIET | 5476 | +0.352 | +0.242 | +0.365 | -0.01012 | [-0.0134, -0.0068] | -0.01324 | +0.0025 |
| F2 | same_pts_tpm_oo | DM_NB2_FFT | 5476 | +0.352 | +0.242 | +0.373 | -0.01278 | [-0.0157, -0.0099] | -0.03218 | +0.0025 |
| F2 | same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 5476 | +0.352 | +0.242 | +0.368 | -0.01014 | [-0.0135, -0.0068] | -0.01417 | +0.0025 |
| F2 | same_pts_tpm_uu | FBQ625_COP_T4 | 5476 | +0.407 | +0.258 | +0.398 | -0.02228 | [-0.0258, -0.0190] | -0.05335 | +0.0025 |
| F2 | same_pts_tpm_uu | TRI_NB2_T4 | 5476 | +0.407 | +0.258 | +0.380 | -0.01846 | [-0.0219, -0.0149] | -0.00500 | +0.0025 |
| F2 | same_pts_tpm_uu | TRI_NB2_GAUSS | 5476 | +0.407 | +0.258 | +0.380 | -0.01847 | [-0.0220, -0.0151] | -0.00692 | +0.0025 |
| F2 | same_pts_tpm_uu | TRI_NB2_DIET | 5476 | +0.407 | +0.258 | +0.381 | -0.01850 | [-0.0219, -0.0148] | +0.01173 | +0.0025 |
| F2 | same_pts_tpm_uu | DM_NB2_FFT | 5476 | +0.407 | +0.258 | +0.389 | -0.02238 | [-0.0257, -0.0191] | -0.05359 | +0.0025 |
| F2 | same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 5476 | +0.407 | +0.258 | +0.380 | -0.01819 | [-0.0217, -0.0147] | -0.02487 | +0.0025 |

## Head-to-head vs FBQ-625 two-component Student-t copula (COP_T4)
| fold | cell | model | n | dBrier vs COP_T4 | CI_gid | dLL vs COP_T4 | q_BH |
|---|---|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | TRI_NB2_T4 | 5842 | +0.00173 | [+0.0001, +0.0033] | +0.00788 | +1.0000 |
| F1 | same_pts_tpm_oo | TRI_NB2_GAUSS | 5842 | +0.00172 | [+0.0002, +0.0032] | +0.00780 | +1.0000 |
| F1 | same_pts_tpm_oo | TRI_NB2_DIET | 5842 | +0.00219 | [+0.0006, +0.0039] | +0.01541 | +1.0000 |
| F1 | same_pts_tpm_oo | DM_NB2_FFT | 5842 | -0.00020 | [-0.0011, +0.0007] | -0.00046 | +0.6549 |
| F1 | same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 5842 | +0.00341 | [+0.0018, +0.0051] | +0.01741 | +1.0000 |
| F1 | same_pts_tpm_uu | TRI_NB2_T4 | 5842 | +0.00138 | [-0.0000, +0.0029] | +0.01755 | +1.0000 |
| F1 | same_pts_tpm_uu | TRI_NB2_GAUSS | 5842 | +0.00137 | [+0.0000, +0.0029] | +0.01591 | +1.0000 |
| F1 | same_pts_tpm_uu | TRI_NB2_DIET | 5842 | +0.00155 | [+0.0001, +0.0031] | +0.02294 | +1.0000 |
| F1 | same_pts_tpm_uu | DM_NB2_FFT | 5842 | -0.00071 | [-0.0014, -0.0001] | -0.00150 | +0.0608 |
| F1 | same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 5842 | +0.00324 | [+0.0016, +0.0048] | +0.01533 | +1.0000 |
| F2 | same_pts_tpm_oo | TRI_NB2_T4 | 5476 | +0.00169 | [-0.0002, +0.0036] | +0.00982 | +1.0000 |
| F2 | same_pts_tpm_oo | TRI_NB2_GAUSS | 5476 | +0.00163 | [-0.0002, +0.0036] | +0.00953 | +1.0000 |
| F2 | same_pts_tpm_oo | TRI_NB2_DIET | 5476 | +0.00209 | [+0.0001, +0.0041] | +0.01772 | +1.0000 |
| F2 | same_pts_tpm_oo | DM_NB2_FFT | 5476 | -0.00057 | [-0.0016, +0.0004] | -0.00122 | +0.2943 |
| F2 | same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 5476 | +0.00207 | [+0.0001, +0.0040] | +0.01679 | +1.0000 |
| F2 | same_pts_tpm_uu | TRI_NB2_T4 | 5476 | +0.00382 | [+0.0018, +0.0059] | +0.04835 | +1.0000 |
| F2 | same_pts_tpm_uu | TRI_NB2_GAUSS | 5476 | +0.00381 | [+0.0018, +0.0059] | +0.04644 | +1.0000 |
| F2 | same_pts_tpm_uu | TRI_NB2_DIET | 5476 | +0.00378 | [+0.0018, +0.0059] | +0.06508 | +1.0000 |
| F2 | same_pts_tpm_uu | DM_NB2_FFT | 5476 | -0.00010 | [-0.0009, +0.0007] | -0.00024 | +0.7184 |
| F2 | same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 5476 | +0.00409 | [+0.0023, +0.0059] | +0.02848 | +1.0000 |
| F3 | same_pts_tpm_oo | TRI_NB2_T4 | 1172 | +0.00145 | [-0.0021, +0.0053] | +0.00797 | +1.0000 |
| F3 | same_pts_tpm_oo | TRI_NB2_GAUSS | 1172 | +0.00162 | [-0.0020, +0.0053] | +0.00879 | +1.0000 |
| F3 | same_pts_tpm_oo | TRI_NB2_DIET | 1172 | +0.00092 | [-0.0026, +0.0046] | +0.00994 | +1.0000 |
| F3 | same_pts_tpm_oo | DM_NB2_FFT | 1172 | -0.00070 | [-0.0019, +0.0004] | -0.00123 | +0.3381 |
| F3 | same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 1172 | +0.00038 | [-0.0031, +0.0045] | +0.00845 | +0.9275 |
| F3 | same_pts_tpm_uu | TRI_NB2_T4 | 1171 | +0.00116 | [-0.0009, +0.0034] | +0.05033 | +1.0000 |
| F3 | same_pts_tpm_uu | TRI_NB2_GAUSS | 1171 | +0.00128 | [-0.0006, +0.0033] | +0.05069 | +1.0000 |
| F3 | same_pts_tpm_uu | TRI_NB2_DIET | 1171 | +0.00138 | [-0.0007, +0.0037] | +0.05174 | +1.0000 |
| F3 | same_pts_tpm_uu | DM_NB2_FFT | 1171 | -0.00048 | [-0.0012, +0.0003] | -0.00111 | +0.2668 |
| F3 | same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 1171 | +0.00128 | [-0.0010, +0.0038] | +0.01828 | +1.0000 |

## F3 Dec-2026 real Kalshi asks (main lines; 1.0854 RFQ cut; exact ceil taker fees)
| cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dLL vs mid | q_BH | dBrier vs devig |
|---|---|---|---|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | FBQ625_COP_T4 | 1172 | 16 | +0.264 | +0.188 | +0.251 | -0.00660 | [-0.0099, -0.0032] | -0.02405 | +0.0044 | -0.00660 |
| same_pts_tpm_oo | TRI_NB2_T4 | 1172 | 16 | +0.264 | +0.188 | +0.258 | -0.00515 | [-0.0104, +0.0004] | -0.01608 | +0.1440 | -0.00515 |
| same_pts_tpm_oo | TRI_NB2_GAUSS | 1172 | 16 | +0.264 | +0.188 | +0.260 | -0.00498 | [-0.0103, +0.0001] | -0.01527 | +0.1537 | -0.00498 |
| same_pts_tpm_oo | TRI_NB2_DIET | 1172 | 16 | +0.264 | +0.188 | +0.257 | -0.00568 | [-0.0111, -0.0004] | -0.01411 | +0.0945 | -0.00568 |
| same_pts_tpm_oo | DM_NB2_FFT | 1172 | 16 | +0.264 | +0.188 | +0.269 | -0.00730 | [-0.0119, -0.0029] | -0.02529 | +0.0044 | -0.00730 |
| same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 1172 | 16 | +0.264 | +0.188 | +0.263 | -0.00622 | [-0.0118, -0.0007] | -0.01561 | +0.0473 | -0.00622 |
| same_pts_tpm_uu | FBQ625_COP_T4 | 1171 | 16 | +0.392 | +0.320 | +0.408 | -0.00575 | [-0.0101, -0.0014] | -0.01767 | +0.0171 | -0.00575 |
| same_pts_tpm_uu | TRI_NB2_T4 | 1171 | 16 | +0.392 | +0.320 | +0.394 | -0.00459 | [-0.0085, -0.0004] | +0.03266 | +0.1193 | -0.00459 |
| same_pts_tpm_uu | TRI_NB2_GAUSS | 1171 | 16 | +0.392 | +0.320 | +0.397 | -0.00447 | [-0.0088, -0.0005] | +0.03301 | +0.1106 | -0.00447 |
| same_pts_tpm_uu | TRI_NB2_DIET | 1171 | 16 | +0.392 | +0.320 | +0.394 | -0.00437 | [-0.0086, -0.0002] | +0.03407 | +0.1113 | -0.00437 |
| same_pts_tpm_uu | DM_NB2_FFT | 1171 | 16 | +0.392 | +0.320 | +0.401 | -0.00623 | [-0.0100, -0.0025] | -0.01879 | +0.0044 | -0.00623 |
| same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 1171 | 16 | +0.392 | +0.320 | +0.381 | -0.00446 | [-0.0081, -0.0009] | +0.00061 | +0.0503 | -0.00446 |

### F3 Real-Ask RFQ ROI (all main pairs, exact ceil taker fee)
| cell | arm | n | dates | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | RFQ_CONST_ALL | 1172 | 16 | +16.575% | [+6.916%, +26.839%] | [+8.115%, +26.319%] | +0.0044 |
| same_pts_tpm_oo | RFQ_EMP_ALL | 1172 | 16 | +22.893% | [+12.529%, +33.704%] | [+12.882%, +33.305%] | +0.0025 |
| same_pts_tpm_uu | RFQ_CONST_ALL | 1171 | 16 | +4.635% | [-1.217%, +10.583%] | [-0.948%, +11.141%] | +0.1711 |
| same_pts_tpm_uu | RFQ_EMP_ALL | 1171 | 16 | +9.676% | [+3.638%, +15.482%] | [+3.654%, +16.574%] | +0.0044 |

## Shot-diet subgroup diagnostics (high-3PA catch-and-shoot wings vs FT-heavy drivers)
| fold | cell | group | model | n | dBrier vs B1/mid | CI_gid | dBrier vs COP_T4 |
|---|---|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | wing | TRI_NB2_T4 | 2023 | -0.01804 | [-0.0242, -0.0115] | -0.00098 |
| F1 | same_pts_tpm_oo | wing | TRI_NB2_DIET | 2023 | -0.01796 | [-0.0248, -0.0116] | -0.00090 |
| F1 | same_pts_tpm_oo | wing | DM_NB2_FFT | 2023 | -0.01807 | [-0.0239, -0.0119] | -0.00101 |
| F1 | same_pts_tpm_oo | ft_driver | TRI_NB2_T4 | 325 | +0.02906 | [+0.0164, +0.0419] | +0.02344 |
| F1 | same_pts_tpm_oo | ft_driver | TRI_NB2_DIET | 325 | +0.03678 | [+0.0221, +0.0524] | +0.03116 |
| F1 | same_pts_tpm_oo | ft_driver | DM_NB2_FFT | 325 | +0.00491 | [-0.0051, +0.0147] | -0.00071 |
| F1 | same_pts_tpm_oo | other | TRI_NB2_T4 | 3494 | -0.00780 | [-0.0118, -0.0040] | +0.00127 |
| F1 | same_pts_tpm_oo | other | TRI_NB2_DIET | 3494 | -0.00779 | [-0.0118, -0.0040] | +0.00128 |
| F1 | same_pts_tpm_oo | other | DM_NB2_FFT | 3494 | -0.00875 | [-0.0125, -0.0050] | +0.00033 |
| F1 | same_pts_tpm_uu | wing | TRI_NB2_T4 | 2023 | -0.03062 | [-0.0373, -0.0241] | -0.00110 |
| F1 | same_pts_tpm_uu | wing | TRI_NB2_DIET | 2023 | -0.03066 | [-0.0370, -0.0241] | -0.00114 |
| F1 | same_pts_tpm_uu | wing | DM_NB2_FFT | 2023 | -0.03054 | [-0.0369, -0.0243] | -0.00102 |
| F1 | same_pts_tpm_uu | ft_driver | TRI_NB2_T4 | 325 | +0.01678 | [+0.0020, +0.0320] | +0.03365 |
| F1 | same_pts_tpm_uu | ft_driver | TRI_NB2_DIET | 325 | +0.02016 | [+0.0040, +0.0376] | +0.03703 |
| F1 | same_pts_tpm_uu | ft_driver | DM_NB2_FFT | 325 | -0.01483 | [-0.0256, -0.0043] | +0.00204 |
| F1 | same_pts_tpm_uu | other | TRI_NB2_T4 | 3494 | -0.01620 | [-0.0202, -0.0120] | -0.00019 |
| F1 | same_pts_tpm_uu | other | TRI_NB2_DIET | 3494 | -0.01620 | [-0.0200, -0.0122] | -0.00019 |
| F1 | same_pts_tpm_uu | other | DM_NB2_FFT | 3494 | -0.01680 | [-0.0206, -0.0129] | -0.00079 |
| F2 | same_pts_tpm_oo | wing | TRI_NB2_T4 | 1532 | -0.01724 | [-0.0242, -0.0101] | -0.00120 |
| F2 | same_pts_tpm_oo | wing | TRI_NB2_DIET | 1532 | -0.01715 | [-0.0243, -0.0096] | -0.00111 |
| F2 | same_pts_tpm_oo | wing | DM_NB2_FFT | 1532 | -0.01736 | [-0.0244, -0.0098] | -0.00132 |
| F2 | same_pts_tpm_oo | ft_driver | TRI_NB2_T4 | 574 | +0.00857 | [-0.0021, +0.0196] | +0.01534 |
| F2 | same_pts_tpm_oo | ft_driver | TRI_NB2_DIET | 574 | +0.01215 | [+0.0008, +0.0233] | +0.01893 |
| F2 | same_pts_tpm_oo | ft_driver | DM_NB2_FFT | 574 | -0.00642 | [-0.0143, +0.0014] | +0.00036 |
| F2 | same_pts_tpm_oo | other | TRI_NB2_T4 | 3370 | -0.01073 | [-0.0150, -0.0069] | +0.00067 |
| F2 | same_pts_tpm_oo | other | TRI_NB2_DIET | 3370 | -0.01072 | [-0.0146, -0.0064] | +0.00068 |
| F2 | same_pts_tpm_oo | other | DM_NB2_FFT | 3370 | -0.01178 | [-0.0157, -0.0078] | -0.00038 |
| F2 | same_pts_tpm_uu | wing | TRI_NB2_T4 | 1532 | -0.02734 | [-0.0353, -0.0195] | -0.00069 |
| F2 | same_pts_tpm_uu | wing | TRI_NB2_DIET | 1532 | -0.02736 | [-0.0357, -0.0191] | -0.00071 |
| F2 | same_pts_tpm_uu | wing | DM_NB2_FFT | 1532 | -0.02730 | [-0.0354, -0.0193] | -0.00065 |
| F2 | same_pts_tpm_uu | ft_driver | TRI_NB2_T4 | 574 | +0.01901 | [+0.0077, +0.0307] | +0.02941 |
| F2 | same_pts_tpm_uu | ft_driver | TRI_NB2_DIET | 574 | +0.01870 | [+0.0072, +0.0299] | +0.02910 |
| F2 | same_pts_tpm_uu | ft_driver | DM_NB2_FFT | 574 | -0.01127 | [-0.0200, -0.0028] | -0.00087 |
| F2 | same_pts_tpm_uu | other | TRI_NB2_T4 | 3370 | -0.02080 | [-0.0251, -0.0165] | +0.00152 |
| F2 | same_pts_tpm_uu | other | TRI_NB2_DIET | 3370 | -0.02081 | [-0.0253, -0.0165] | +0.00151 |
| F2 | same_pts_tpm_uu | other | DM_NB2_FFT | 3370 | -0.02204 | [-0.0260, -0.0182] | +0.00028 |
| F3 | same_pts_tpm_oo | wing | TRI_NB2_T4 | 330 | -0.00792 | [-0.0170, +0.0012] | -0.00017 |
| F3 | same_pts_tpm_oo | wing | TRI_NB2_DIET | 330 | -0.00789 | [-0.0176, +0.0012] | -0.00014 |
| F3 | same_pts_tpm_oo | wing | DM_NB2_FFT | 330 | -0.00814 | [-0.0168, +0.0007] | -0.00039 |
| F3 | same_pts_tpm_oo | ft_driver | TRI_NB2_T4 | 137 | +0.01118 | [-0.0082, +0.0328] | +0.00580 |
| F3 | same_pts_tpm_oo | ft_driver | TRI_NB2_DIET | 137 | +0.00658 | [-0.0139, +0.0321] | +0.00121 |
| F3 | same_pts_tpm_oo | ft_driver | DM_NB2_FFT | 137 | +0.00594 | [-0.0023, +0.0133] | +0.00056 |
| F3 | same_pts_tpm_oo | other | TRI_NB2_T4 | 705 | -0.00703 | [-0.0127, -0.0014] | +0.00136 |
| F3 | same_pts_tpm_oo | other | TRI_NB2_DIET | 705 | -0.00703 | [-0.0131, -0.0017] | +0.00136 |
| F3 | same_pts_tpm_oo | other | DM_NB2_FFT | 705 | -0.00949 | [-0.0149, -0.0043] | -0.00110 |
| F3 | same_pts_tpm_uu | wing | TRI_NB2_T4 | 330 | -0.01646 | [-0.0267, -0.0069] | -0.00097 |
| F3 | same_pts_tpm_uu | wing | TRI_NB2_DIET | 330 | -0.01648 | [-0.0259, -0.0081] | -0.00098 |
| F3 | same_pts_tpm_uu | wing | DM_NB2_FFT | 330 | -0.01621 | [-0.0248, -0.0078] | -0.00071 |
| F3 | same_pts_tpm_uu | ft_driver | TRI_NB2_T4 | 137 | +0.00048 | [-0.0122, +0.0134] | +0.00773 |
| F3 | same_pts_tpm_uu | ft_driver | TRI_NB2_DIET | 137 | +0.00232 | [-0.0106, +0.0161] | +0.00956 |
| F3 | same_pts_tpm_uu | ft_driver | DM_NB2_FFT | 137 | -0.00678 | [-0.0167, +0.0034] | +0.00046 |
| F3 | same_pts_tpm_uu | other | TRI_NB2_T4 | 704 | -0.00001 | [-0.0055, +0.0052] | +0.00087 |
| F3 | same_pts_tpm_uu | other | TRI_NB2_DIET | 704 | +0.00001 | [-0.0056, +0.0053] | +0.00089 |
| F3 | same_pts_tpm_uu | other | DM_NB2_FFT | 704 | -0.00144 | [-0.0063, +0.0040] | -0.00056 |

## Creative causal variables (univariate offset logit vs FBQ625 COP_T4)
| cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | F3 n | F3 dBrier | F3 CI_gid |
|---|---|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | prior_tpa_share10 | 5842 | -0.00089 | 5476 | -0.00100 | [-0.0018, -0.0003] | 1172 | -0.00026 | [-0.0013, +0.0008] |
| same_pts_tpm_oo | prior_rim_rate10 | 5842 | -0.00041 | 5476 | -0.00063 | [-0.0011, -0.0001] | 1172 | -0.00010 | [-0.0009, +0.0006] |
| same_pts_tpm_oo | prior_ft_share10 | 5842 | -0.00008 | 5476 | +0.00018 | [-0.0003, +0.0007] | 1172 | -0.00006 | [-0.0005, +0.0004] |
| same_pts_tpm_oo | opp_3pa_share_allowed10 | 5842 | +0.00040 | 5476 | -0.00019 | [-0.0004, +0.0001] | 1172 | -0.00045 | [-0.0009, +0.0000] |
| same_pts_tpm_oo | opp_drop_minus_switch | 5842 | +0.00063 | 5476 | -0.00015 | [-0.0004, +0.0001] | 1172 | +0.00001 | [-0.0004, +0.0004] |
| same_pts_tpm_oo | ref_crew_fta_z | 5842 | -0.00002 | 5476 | +0.00004 | [-0.0000, +0.0001] | 1172 | +0.00003 | [-0.0000, +0.0001] |
| same_pts_tpm_oo | drop_x_wing | 5842 | -0.00003 | 5476 | -0.00020 | [-0.0005, +0.0001] | 1172 | -0.00003 | [-0.0006, +0.0005] |
| same_pts_tpm_uu | prior_tpa_share10 | 5842 | -0.00051 | 5476 | +0.00001 | [-0.0007, +0.0007] | 1171 | +0.00008 | [-0.0007, +0.0009] |
| same_pts_tpm_uu | prior_rim_rate10 | 5842 | -0.00029 | 5476 | +0.00030 | [-0.0002, +0.0008] | 1171 | -0.00027 | [-0.0009, +0.0004] |
| same_pts_tpm_uu | prior_ft_share10 | 5842 | -0.00009 | 5476 | -0.00010 | [-0.0004, +0.0002] | 1171 | -0.00007 | [-0.0005, +0.0004] |
| same_pts_tpm_uu | opp_3pa_share_allowed10 | 5842 | +0.00088 | 5476 | -0.00003 | [-0.0002, +0.0002] | 1171 | +0.00011 | [-0.0002, +0.0004] |
| same_pts_tpm_uu | opp_drop_minus_switch | 5842 | +0.00073 | 5476 | +0.00005 | [-0.0001, +0.0002] | 1171 | +0.00026 | [+0.0000, +0.0005] |
| same_pts_tpm_uu | ref_crew_fta_z | 5842 | +0.00002 | 5476 | -0.00000 | [-0.0000, +0.0000] | 1171 | +0.00002 | [-0.0000, +0.0001] |
| same_pts_tpm_uu | drop_x_wing | 5842 | +0.00046 | 5476 | +0.00011 | [-0.0001, +0.0004] | 1171 | -0.00011 | [-0.0002, +0.0000] |

## Gate checks (primary cells; new 3-component models)
| cell | model | F1 B1 | F2 B1 | F3 Kalshi mid | F3 devig | ROI emp | ROI const | head2head F1/F2/F3 | deployable | EDGE |
|---|---|---|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | TRI_NB2_T4 | True | True | False | False | True | True | False/False/False | False | False |
| same_pts_tpm_oo | TRI_NB2_GAUSS | True | True | False | False | True | True | False/False/False | False | False |
| same_pts_tpm_oo | TRI_NB2_DIET | True | True | False | False | True | True | False/False/False | False | False |
| same_pts_tpm_oo | DM_NB2_FFT | True | True | False | False | True | True | False/False/False | False | False |
| same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | False | True | False | False | True | True | False/False/False | False | False |
| same_pts_tpm_uu | TRI_NB2_T4 | True | False | False | False | True | False | False/False/False | False | False |
| same_pts_tpm_uu | TRI_NB2_GAUSS | True | False | False | False | True | False | False/False/False | False | False |
| same_pts_tpm_uu | TRI_NB2_DIET | True | False | False | False | True | False | False/False/False | False | False |
| same_pts_tpm_uu | DM_NB2_FFT | True | True | False | False | True | False | False/False/False | False | False |
| same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | True | True | False | False | True | False | False/False/False | False | False |

## Calibration and data audits
- F3 model calibration max tail errors: {"same_pts_tpm_oo": {"calibration": {"tri_global_err_pts": 0.7649939975661267, "tri_global_err_tpm": 1.2747105813670778e-06, "tri_diet_err_pts": 0.8041790209869494, "tri_diet_err_tpm": 1.2747105813670778e-06, "tri_global_scale_c_mean": 3.3675644078602818, "tri_diet_scale_c_mean": 3.1527046834166343, "dm": {"err_tpm_max": 5.896385046888497e-10, "err_pts_max": 1.6897919333069833e-05, "mean_muS": 17.422952811058877, "mean_q3e": 0.29685744562271577}}, "tau_cop_t4": 0.4225}, "same_pts_tpm_uu": {"calibration": {"tri_global_err_pts": 0.7649939975661267, "tri_global_err_tpm": 1.274710581422589e-06, "tri_diet_err_pts": 0.8041790209869494, "tri_diet_err_tpm": 1.274710581422589e-06, "tri_global_scale_c_mean": 3.369517857718236, "tri_diet_scale_c_mean": 3.154474649308369, "dm": {"err_tpm_max": 5.896384491776985e-10, "err_pts_max": 1.6897919333014322e-05, "mean_muS": 17.430271523921128, "mean_q3e": 0.2968308970603232}}, "tau_cop_t4": 0.6175}}
- Data audit: {"translated_main_fair_used": 0, "translated_main_fair_rows_banned": 631421, "consensus_main_fair_eq_ask_rate": 0.0, "b1_historical": "real-vig consensus_main product fairA*fairB", "b1_f3": "real Kalshi mid product midA*midB (two-sided devig fair evaluated separately)", "feature_meta": {"rows": 89122, "zone_player_rows_matched": 82246, "seasons": {"2023-24": 26309, "2024-25": 26231, "2025-26": 26565, "2026-27": 10017}, "ref": {"ref_league_mu_2023_24": 44.18361010179682, "ref_league_sd_2023_24": 1.2133865397952752, "ref_games": 4116, "ref_games_with_officials": 4002, "corr_with_asof_sample": 0.7543859236712007, "n_compare_asof": 3561}}, "synthetic_ask_roi_claims": 0}

## Frozen evaluator / blind recompute / maker diagnostic
{
 "frozen_evaluator": {
  "preds_rows": 1172,
  "variant": "FBQ651_PRIMARY_F3_same_pts_tpm_oo_DM_NB2_FFT",
  "panel": "same_pts_tpm_oo",
  "metrics": {
   "n": 1172,
   "hit_rate": 0.2636518771331058,
   "brier": 0.1584771047372689,
   "log_loss": 0.4916295281074984,
   "brier_model": 0.1584771047372689,
   "brier_market": 0.16369535418878198,
   "brier_skill_vs_market": 0.03187781032255277,
   "roi_post_fee": 0.2289288197872026,
   "p_value_roi_post_fee_le0": 0.0004997501249375312
  }
 },
 "blind_recompute": {
  "result": "PROMOTE_OK",
  "tol": 0.01,
  "n_recomputed": 1172,
  "split": {
   "status": "CLEAN",
   "checks": [
    "dates parseable (2026-12-03 .. 2026-12-23)"
   ]
  },
  "comparisons": [
   {
    "claim_path": "n",
    "metric": "n",
    "claimed_raw": 1172,
    "claimed": 1172.0,
    "units": "count",
    "recomputed": 1172,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "hit_rate",
    "metric": "hit_rate",
    "claimed_raw": 0.2636518771331058,
    "claimed": 0.2636518771331058,
    "units": "fraction",
    "recomputed": 0.2636518771331058,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "brier_model",
    "metric": "brier_model",
    "claimed_raw": 0.1584771047372689,
    "claimed": 0.1584771047372689,
    "units": "fraction",
    "recomputed": 0.1584771047372689,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "roi_post_fee",
    "metric": "roi_post_fee",
    "claimed_raw": 0.2289288197872026,
    "claimed": 0.2289288197872026,
    "units": "fraction",
    "recomputed": 0.2289288197872026,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "log_loss",
    "metric": "log_loss",
    "claimed_raw": 0.4916295281074984,
    "claimed": 0.4916295281074984,
    "units": "fraction",
    "recomputed": 0.4916295281074984,
    "diff": 0.0,
    "status": "MATCH"
   }
  ],
  "blocks": [],
  "notes": [
   "split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"
  ]
 }
}
Shadow maker diagnostic (diagnostic only, no maker ROI claim): {"available": true, "shadow_cache_rows": 9989, "shadow_dates": ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"], "shadow_n_dates": 10, "diagnostic_only_lt15_dates": true, "schema_columns": ["ticker", "tid", "gid", "slate_date", "series", "sport", "side", "entry_ts", "tip_ts", "minutes_to_tip", "L", "ask", "bid", "spread", "hit", "model_p", "min_side_ask_pretip", "fill_at_L", "fill_at_L_plus_1c"], "rows_where_ask_le_bid_pretip": 0, "fill_conditional_hit_rate": null, "note": "No maker ROI/EDGE claim; shadow cache has fewer than 15 ET dates and no SGP pair fill labels. Maker ROI gate not claimed.", "fill_conditional_at_L": {"n": 9989, "n_fill": 1260, "E_y_fill": 0.526984126984127, "E_y_nofill": 0.5025776148470615, "adverse_selection_delta": 0.02440651213706546}, "fill_conditional_at_L_plus_1c": {"n_fill": 6686, "E_y_fill": 0.5023930601256357, "E_y_nofill": 0.5122615803814714, "adverse_selection_delta": -0.009868520255835733}, "maker_fill_simulator_loaded": true, "maker_fee_ceil_fn": true, "maker_roi_claim": false}

## Why it missed and next hypothesis
- Why it missed: No new 3-component model cleared all gates: hist B1 prob pass=96, F3 Kalshi-mid prob pass=0, F3 ROI pass=3.
- Next hypothesis: Condition dependence on player-level 3P% / FT% shooting skill or improve non3 FFT dispersion by minutes quartile.

## Guardrails
- Research only; no SQLite opened/written; no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`.
- CoS-064: translated_main_fair banned and used=0; real-vig consensus_main and real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate.
- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (dates<15); temp prediction dumps deleted after frozen evaluator/blind recompute.

## Artifacts
- Script: `fbq651_fbq625_c3_exact_3component_pts_3pm_2pm_ftm_shot_diet_fft.py`
- Metrics JSON: `fbq651_fbq625_c3_exact_3component_pts_3pm_2pm_ftm_shot_diet_fft.json`
- Report MD: `fbq651_fbq625_c3_exact_3component_pts_3pm_2pm_ftm_shot_diet_fft.md`
