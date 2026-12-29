# FBQ-650: FBQ-625 Child #2 -- same_pts_tpm_oo Containment SGP Log-Wealth Compounding ($10 -> $1M) Under RFQ Rejection Rates, Liquidity Caps & Singles Barbell

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; generated 2026-12-26T04:58:05.285367+00:00)

**CoS-088 retraction note:** FBQ-625's `EDGE` was retracted by the independent CoS-088 triage. 0 of 56 contained-pair RFQ rows on disk are 2-leg SGP quotes (median 43.5 legs, min 18); the inherited `1.0285` pair2 cut is an nth-root smear. FBQ-650 therefore reports the inherited cut for continuity (flagged invalid) beside H29 `1.0854`, realized break-even, and fair-correlation `M_train=1.4320` / `+5% vig`. The valid-execution gate uses the fair-correlation price.

## Executive summary
- F3 coverage gate=True (Dec settled ET dates=20, valid ticker-sides=58148, matched F3 legs=26824, dates=17, games=105); primary `same_pts_tpm_oo` panel n=1172 dates=16 games=104.
- Formal tests=178 (BH<=0.05=131, Holm<=0.05=0); B=2000 gid/ET-date clustered bootstrap.
- Probability: `COP_T4` beats B1_market_close on F1/F2 (F1 dBrier=-0.0110 , F2 dBrier=-0.0122) and beats the independent Kalshi-mid product on F3 (dBrier=-0.0066); it does NOT beat the OOS constant-correlation baseline on F3 (dBrier=-0.0010, CI=[-0.0047, +0.0025]) and does not beat the historical constant-correlation baseline F1/F2.
- F3 real-ask ROI: inherited invalid pair2 smear `1.0285` = +22.747% (legacy FBQ-625 gate reproduced=True, flagged invalid); H29 `1.0854` = +16.575%; realized break-even cut `1.2755`; fair-correlation M_train `1.4320` = -10.360% ([-17.713%, -3.008%]); M_train+5% = -14.357%.
- Real 2-leg containment RFQ quotes on disk=0 (containment pregame rows in recount n=167 n_legs min/median/max=10/43.0/150; priced containment subset n=56); valid-execution taker ROI gate=False.
- Compounding (50,000 block-bootstrapped paths, T=300 slates, $10->$1M): under the invalid inherited cut alpha=0.25/fill=1.0 B0=$10 median E[logW]/slate=+0.0881, P(ruin)=+0.036, P(10x)=+0.964, P(100x)=+0.964, P($1M)=+0.964; under the fair-correlation cut the same policy has median E[logW]/slate=+0.0191 (P(ruin)=+0.131) with clustered CI including 0, while all-rows fair-correlation ROI is -10.360%.
- Architecture: strictly dominating pure 2-leg arms=[]; disjoint-singles barbell and 4-leg double-containment fail strict dominance; $1 min-ticket rounding and 30%/50%/70% RFQ fill friction cut growth.
- Maker diagnostic: shadow_sim rows=9989, ET dates=10 (<15 => diagnostic only, maker ROI claim=False); ask_crosses_bid_pretip rows=0.

## Data and fixed split
- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA; `translated_main_fair` rows used=0), `fs_nba_base.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/maker_fill_simulator.py`.
- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = Dec-2026 real Kalshi asks over full 15+ ET slate dates. Nov 28-29 excluded; zero gid overlap; ET slate_date = UTC -> America/New_York; DNP/scalar excluded.
- Historical Kalshi mid is absent locally; F1/F2 mid baseline is reported as the real-vig consensus_main independent-product proxy (== B1). F3 uses real Kalshi mid and two-sided devig fair product separately.

## Probability OOS: F1/F2 vs B1_market_close / Kalshi-mid proxy and F3 vs Kalshi mid / devig / constant-correlation
| fold | cell | model | n | hit | mean B1 | mean model | dBrier vs B1 | CI_gid | dLL vs B1 | dBrier vs CONST | CI_gid CONST |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | COP_GAUSS | 5842 | +0.344 | +0.240 | +0.341 | -0.01100 | [-0.0132, -0.0087] | -0.02760 | -0.00018 | [-0.0006, +0.0002] |
| F1 | same_pts_tpm_oo | COP_T4 | 5842 | +0.344 | +0.240 | +0.341 | -0.01102 | [-0.0132, -0.0087] | -0.02765 | -0.00020 | [-0.0006, +0.0002] |
| F1 | same_pts_tpm_oo | COP_T8 | 5842 | +0.344 | +0.240 | +0.341 | -0.01101 | [-0.0134, -0.0088] | -0.02762 | -0.00019 | [-0.0006, +0.0002] |
| F1 | same_pts_tpm_uu | COP_GAUSS | 5842 | +0.404 | +0.260 | +0.400 | -0.02075 | [-0.0240, -0.0176] | -0.04983 | -0.00050 | [-0.0013, +0.0003] |
| F1 | same_pts_tpm_uu | COP_T4 | 5842 | +0.404 | +0.260 | +0.399 | -0.02074 | [-0.0238, -0.0179] | -0.04982 | -0.00049 | [-0.0014, +0.0004] |
| F1 | same_pts_tpm_uu | COP_T8 | 5842 | +0.404 | +0.260 | +0.400 | -0.02075 | [-0.0239, -0.0178] | -0.04983 | -0.00050 | [-0.0013, +0.0003] |
| F2 | same_pts_tpm_oo | COP_GAUSS | 5476 | +0.352 | +0.242 | +0.344 | -0.01221 | [-0.0143, -0.0101] | -0.03096 | -0.00023 | [-0.0007, +0.0002] |
| F2 | same_pts_tpm_oo | COP_T4 | 5476 | +0.352 | +0.242 | +0.344 | -0.01222 | [-0.0144, -0.0100] | -0.03097 | -0.00023 | [-0.0007, +0.0002] |
| F2 | same_pts_tpm_oo | COP_T8 | 5476 | +0.352 | +0.242 | +0.344 | -0.01222 | [-0.0144, -0.0100] | -0.03096 | -0.00023 | [-0.0007, +0.0003] |
| F2 | same_pts_tpm_uu | COP_GAUSS | 5476 | +0.407 | +0.258 | +0.398 | -0.02230 | [-0.0257, -0.0187] | -0.05339 | -0.00038 | [-0.0010, +0.0004] |
| F2 | same_pts_tpm_uu | COP_T4 | 5476 | +0.407 | +0.258 | +0.398 | -0.02229 | [-0.0257, -0.0190] | -0.05336 | -0.00036 | [-0.0011, +0.0004] |
| F2 | same_pts_tpm_uu | COP_T8 | 5476 | +0.407 | +0.258 | +0.398 | -0.02229 | [-0.0256, -0.0189] | -0.05338 | -0.00037 | [-0.0011, +0.0004] |

| F3 cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dBrier vs devig | dBrier vs const-corr | CI_gid const |
|---|---|---|---|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | COP_GAUSS | 1172 | 16 | +0.264 | +0.188 | +0.253 | -0.00655 | [-0.0100, -0.0034] | -0.00655 | -0.00096 | [-0.0046, +0.0027] |
| same_pts_tpm_oo | COP_T4 | 1172 | 16 | +0.264 | +0.188 | +0.252 | -0.00661 | [-0.0100, -0.0034] | -0.00661 | -0.00102 | [-0.0047, +0.0025] |
| same_pts_tpm_oo | COP_T8 | 1172 | 16 | +0.264 | +0.188 | +0.252 | -0.00659 | [-0.0100, -0.0035] | -0.00659 | -0.00100 | [-0.0046, +0.0025] |
| same_pts_tpm_uu | COP_GAUSS | 1171 | 16 | +0.392 | +0.320 | +0.409 | -0.00574 | [-0.0098, -0.0016] | -0.00574 | -0.02163 | [-0.0278, -0.0156] |
| same_pts_tpm_uu | COP_T4 | 1171 | 16 | +0.392 | +0.320 | +0.408 | -0.00574 | [-0.0098, -0.0017] | -0.00574 | -0.02163 | [-0.0283, -0.0154] |
| same_pts_tpm_uu | COP_T8 | 1171 | 16 | +0.392 | +0.320 | +0.409 | -0.00574 | [-0.0098, -0.0016] | -0.00574 | -0.02163 | [-0.0277, -0.0154] |

## F3 real-ask ROI across RFQ cut scenarios (`same_pts_tpm_oo`, exact ceil taker fees)
| cut label | cut | n | dates | hit | mean all-in | realized ROI | CI_gid | CI_date | model-implied ROI | valid 2-leg RFQ price? |
|---|---|---|---|---|---|---|---|---|---|---|
| INHERITED_EMP_PAIR2_SMEAR_BANNED | 1.0285 | 1172 | 16 | +0.264 | +0.2148 | +22.747% | [+11.996%, +33.669%] | [+12.646%, +33.165%] | +17.141% | False |
| H29_CROSS_GAME_CONST | 1.0854 | 1172 | 16 | +0.264 | +0.2262 | +16.575% | [+6.264%, +26.351%] | [+7.731%, +26.337%] | +11.251% | False |
| MTRAIN_FAIR_CORR | 1.4320 | 1172 | 16 | +0.264 | +0.2941 | -10.360% | [-18.358%, -2.172%] | [-17.713%, -3.008%] | -14.454% | True |
| MTRAIN_FAIR_PLUS5PCT | 1.5036 | 1172 | 16 | +0.264 | +0.3078 | -14.357% | [-22.002%, -7.311%] | [-21.308%, -7.448%] | -18.268% | True |
| BREAKEVEN_REALIZED | 1.2755 | 1172 | 16 | +0.264 | +0.2637 | -0.000% | [-9.115%, +9.257%] | [-8.051%, +8.404%] | -4.567% | True |

- Realized break-even cut (`same_pts_tpm_oo`) = 1.2755; gid CI [+1.2079, +1.3470]; ET-date CI [+1.2074, +1.3421]; historical fair-correlation M_train=1.4320.

## Compounding simulation ($10 -> $1M, 50,000 block-bootstrapped multi-slate paths)
- Settings: B=50000 paths, horizon T=300 slates, circular ET-date blocks=4, fractional Kelly alpha grid [0.1, 0.2, 0.25, 0.3, 0.4, 0.5], $1 minimum ticket rounding, per-slate risk cap grid [0.1, 0.25, 0.5], max positions per slate [5, 10, 20], RFQ fill rates [0.3, 0.5, 0.7, 1.0], ruin = bankroll < $1.
- `E[logW]/slate` is the mean/median across paths of (log W_T - log W_0)/T; P(10x)/P(100x)/P($1M) are first-passage probabilities within horizon; times are median slates among paths that reach.

### Cut scenarios at alpha=0.25, fill=1.0, cap=0.25, maxpos=10
| cut label | cut | B0 | E[logW]/slate mean | median | CI_date | CI_gid | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| INHERITED_EMP_PAIR2_SMEAR_BANNED | 1.0285 | 10 | +0.0828 | +0.0881 | [-0.0890, +0.1826] | [-0.0602, +0.0374] | +0.036 | +0.964 | +0.964 | +0.964 | +34.0 | +63.0 | +3016652858699.27 |
| INHERITED_EMP_PAIR2_SMEAR_BANNED | 1.0285 | 250 | +0.0932 | +0.0931 | [+0.0224, +0.1378] | [+0.0040, +0.0343] | +0.000 | +1.000 | +1.000 | +1.000 | +26.0 | +51.0 | +341585510738897.44 |
| H29_CROSS_GAME_CONST | 1.0854 | 10 | +0.0268 | +0.0811 | [-0.1508, +0.2577] | [-0.0554, +0.0855] | +0.443 | +0.557 | +0.557 | +0.557 | +19.0 | +49.0 | +363196263490.90 |
| H29_CROSS_GAME_CONST | 1.0854 | 250 | +0.0902 | +0.0902 | [+0.0273, +0.1331] | [+0.0029, +0.0345] | +0.000 | +1.000 | +1.000 | +1.000 | +27.0 | +52.0 | +141689709900941.19 |
| MTRAIN_FAIR_CORR | 1.4320 | 10 | +0.0107 | +0.0191 | [-0.0809, +0.3233] | [-0.0474, +0.0933] | +0.131 | +0.871 | +0.718 | +0.002 | +41.0 | +190.0 | +3077.59 |
| MTRAIN_FAIR_CORR | 1.4320 | 250 | +0.0172 | +0.0173 | [-0.0194, +0.0447] | [-0.0041, +0.0098] | +0.000 | +0.957 | +0.663 | +0.054 | +131.0 | +224.0 | +44228.91 |
| MTRAIN_FAIR_PLUS5PCT | 1.5036 | 10 | -0.0121 | +0.0132 | [-0.1406, +0.1724] | [-0.0930, +0.0574] | +0.436 | +0.573 | +0.470 | +0.000 | +37.0 | +192.0 | +523.44 |
| MTRAIN_FAIR_PLUS5PCT | 1.5036 | 250 | +0.0165 | +0.0166 | [-0.0220, +0.0561] | [-0.0041, +0.0112] | +0.000 | +0.952 | +0.630 | +0.030 | +137.0 | +231.0 | +36497.20 |
| BREAKEVEN_REALIZED | 1.2755 | 10 | +0.0025 | +0.0367 | [-0.1124, +0.2795] | [-0.0466, +0.0929] | +0.418 | +0.582 | +0.582 | +0.463 | +25.0 | +97.0 | +597806.18 |
| BREAKEVEN_REALIZED | 1.2755 | 250 | +0.0404 | +0.0404 | [+0.0012, +0.0802] | [-0.0014, +0.0199] | +0.000 | +1.000 | +1.000 | +0.990 | +59.0 | +116.0 | +45553645.85 |

### Bankroll grid (cut=inherited 1.0285, alpha=0.25, fill=0.50, cap=0.25)
| B0 | E[logW]/slate mean | median | CI_date | CI_gid | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | +0.0347 | +0.0456 | [-0.0400, +0.1131] | [-0.0122, +0.0460] | +0.119 | +0.881 | +0.881 | +0.798 | +39.0 | +96.0 | +8742808.60 |
| 50 | +0.0450 | +0.0450 | [+0.0134, +0.0827] | [+0.0017, +0.0205] | +0.000 | +1.000 | +1.000 | +0.978 | +58.0 | +108.0 | +36666877.20 |
| 250 | +0.0462 | +0.0461 | [+0.0136, +0.0716] | [+0.0012, +0.0168] | +0.000 | +1.000 | +1.000 | +0.999 | +51.0 | +101.0 | +255585863.22 |
| 1000 | +0.0465 | +0.0465 | [+0.0133, +0.0775] | [+0.0023, +0.0198] | +0.000 | +1.000 | +1.000 | +1.000 | +49.0 | +99.0 | +1127527541.57 |

### Fractional Kelly alpha grid (cut=1.0285, B0=$10, fill=0.50, cap=0.25)
| alpha | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T |
|---|---|---|---|---|---|---|---|---|---|
| 0.1 | +0.0145 | +0.0232 | +0.119 | +0.881 | +0.880 | +0.000 | +40.0 | +173.0 | +10636.70 |
| 0.2 | +0.0285 | +0.0384 | +0.116 | +0.884 | +0.884 | +0.510 | +40.0 | +111.0 | +993384.03 |
| 0.25 | +0.0347 | +0.0456 | +0.119 | +0.881 | +0.881 | +0.800 | +40.0 | +96.0 | +8761764.47 |
| 0.3 | +0.0401 | +0.0512 | +0.117 | +0.883 | +0.883 | +0.859 | +39.0 | +88.0 | +47352045.47 |
| 0.4 | +0.0408 | +0.0521 | +0.116 | +0.884 | +0.884 | +0.862 | +39.0 | +87.0 | +60597215.26 |
| 0.5 | +0.0411 | +0.0526 | +0.119 | +0.881 | +0.881 | +0.861 | +39.0 | +86.0 | +70706887.94 |

### RFQ fill/rejection grid (cut=1.0285, B0=$10, alpha=0.25, cap=0.25)
| fill_rate | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | P($1M) | med t10x | med t100x | median W_T | tickets/slate |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.3 | +0.0172 | +0.0281 | +0.146 | +0.854 | +0.853 | +0.034 | +55.0 | +148.0 | +45970.16 | +2.53 |
| 0.5 | +0.0347 | +0.0456 | +0.119 | +0.881 | +0.881 | +0.798 | +39.0 | +96.0 | +8742808.60 | +4.27 |
| 0.7 | +0.0543 | +0.0627 | +0.076 | +0.924 | +0.924 | +0.921 | +35.0 | +76.0 | +1491264481.97 | +6.16 |
| 1.0 | +0.0828 | +0.0881 | +0.036 | +0.964 | +0.964 | +0.964 | +34.0 | +63.0 | +3016652858699.27 | +8.99 |

### Per-slate liquidity cap and max-position grid (cut=1.0285, B0=$10, alpha=0.25, fill=0.50)
| cap | max_pos | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | P($1M) | median W_T |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 10 | +0.0183 | +0.0238 | +0.073 | +0.926 | +0.898 | +0.000 | +12551.71 |
| 0.25 | 10 | +0.0347 | +0.0456 | +0.119 | +0.881 | +0.881 | +0.801 | +8756748.23 |
| 0.5 | 10 | +0.0351 | +0.0470 | +0.129 | +0.871 | +0.871 | +0.830 | +13334709.66 |
| 0.25 | 5 | -0.0041 | +0.0092 | +0.227 | +0.740 | +0.064 | +0.000 | +156.86 |
| 0.25 | 10 | +0.0347 | +0.0456 | +0.119 | +0.881 | +0.881 | +0.801 | +8756748.23 |
| 0.25 | 20 | +0.0349 | +0.0465 | +0.124 | +0.876 | +0.876 | +0.827 | +11368336.99 |

## Architecture: pure 2-leg vs disjoint-singles barbell, 4-leg double-containment, singles and M1 control
| B0 | arm | cut | E[logW]/slate mean | median | CI_date | CI_gid | P(ruin) | P(10x) | P(100x) | P($1M) | delta vs pure | CI_gid delta | CI_date delta |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 250 | PURE_2LEG | 1.0285 | +0.0932 | +0.0931 | [+0.0224, +0.1378] | [+0.0040, +0.0343] | +0.000 | +1.000 | +1.000 | +1.000 | n/a | n/a | n/a |
| 250 | PURE_2LEG_VALID_MTRAIN | 1.4320 | +0.0172 | +0.0173 | [-0.0194, +0.0447] | [-0.0041, +0.0098] | +0.000 | +0.957 | +0.663 | +0.054 | -0.07596 | [-0.0234, -0.0010] | [-0.1340, -0.0076] |
| 250 | BARBELL_75_25 | 1.0285 | +0.0708 | +0.0707 | [+0.0267, +0.1070] | [+0.0031, +0.0217] | +0.000 | +1.000 | +1.000 | +1.000 | -0.02243 | [-0.0096, +0.0023] | [-0.0536, +0.0095] |
| 250 | BARBELL_50_50 | 1.0285 | +0.0454 | +0.0454 | [+0.0128, +0.0625] | [+0.0011, +0.0129] | +0.000 | +1.000 | +1.000 | +1.000 | -0.04782 | [-0.0165, -0.0004] | [-0.0914, -0.0047] |
| 250 | DOUBLE_CONTAINMENT_CUT_ONCE | 1.0285 | +0.0977 | +0.0978 | [-0.0109, +0.2020] | [+0.0052, +0.0556] | +0.000 | +1.000 | +1.000 | +1.000 | +0.00445 | [-0.0180, +0.0201] | [-0.1034, +0.1208] |
| 250 | DOUBLE_CONTAINMENT_CUT_SQ | 1.0285 | +0.1002 | +0.1003 | [+0.0094, +0.1889] | [+0.0080, +0.0597] | +0.000 | +1.000 | +1.000 | +1.000 | +0.00700 | [-0.0169, +0.0189] | [-0.0839, +0.1041] |
| 250 | SINGLES_ONLY | 1.0000 | -0.0048 | -0.0047 | [-0.0252, +0.0117] | [-0.0063, +0.0031] | +0.000 | +0.000 | +0.000 | +0.000 | -0.09803 | [-0.0304, -0.0024] | [-0.1507, -0.0267] |
| 10 | PURE_2LEG | 1.0285 | +0.0347 | +0.0456 | [-0.0400, +0.1131] | [-0.0122, +0.0460] | +0.119 | +0.881 | +0.881 | +0.798 | n/a | n/a | n/a |
| 10 | PURE_2LEG_VALID_MTRAIN | 1.4320 | -0.0092 | +0.0098 | [-0.0594, +0.1858] | [-0.0383, +0.0344] | +0.325 | +0.675 | +0.137 | +0.000 | -0.04393 | [-0.0418, +0.0180] | [-0.1303, +0.1831] |
| 10 | BARBELL_75_25 | 1.0285 | +0.0224 | +0.0322 | [-0.0331, +0.1103] | [-0.0066, +0.0374] | +0.122 | +0.878 | +0.877 | +0.137 | -0.01228 | [-0.0057, +0.0106] | [-0.0050, +0.0119] |
| 10 | BARBELL_50_50 | 1.0285 | +0.0126 | +0.0213 | [-0.0472, +0.1050] | [-0.0088, +0.0356] | +0.122 | +0.878 | +0.835 | +0.000 | -0.02211 | [-0.0073, +0.0085] | [-0.0091, +0.0028] |
| 10 | DOUBLE_CONTAINMENT_CUT_ONCE | 1.0285 | +0.0411 | +0.0476 | [-0.0486, +0.1734] | [-0.0020, +0.1049] | +0.068 | +0.932 | +0.932 | +0.854 | +0.00641 | [-0.0154, +0.0544] | [-0.0529, +0.1027] |
| 10 | DOUBLE_CONTAINMENT_CUT_SQ | 1.0285 | +0.0399 | +0.0489 | [-0.0595, +0.1847] | [+0.0040, +0.1142] | +0.095 | +0.905 | +0.905 | +0.866 | +0.00519 | [-0.0117, +0.0564] | [-0.0557, +0.1068] |
| 10 | SINGLES_ONLY | 1.0000 | -0.0170 | -0.0015 | [-0.0204, +0.0110] | [-0.0095, +0.0054] | +0.307 | +0.000 | +0.000 | +0.000 | -0.05169 | [-0.0379, +0.0101] | [-0.1120, +0.0371] |

- M1 turnover-matched control (B0=$250, cut=1.0285, same tickets/stakes/date sequence/fills as PURE_2LEG, outcomes drawn from Kalshi mid product): E[logW]/slate=-0.0635, P(ruin)=+0.982, P(10x)=+0.000, median W_T=+0.00; this counterfactual shows the invalid-cut strategy profit comes from model-vs-mid probability displacement, not turnover alone.

## F1/F2 OOS compounding on real-vig consensus_main panels (historical fair proxy, not executable ask)
| fold | cost arm | B0 | E[logW]/slate mean | median | P(ruin) | P(10x) | P(100x) | median W_T |
|---|---|---|---|---|---|---|---|---|
| F1 | NAIVE_INDEP_B1_FAIR | 10 | +0.0663 | +0.0688 | +0.021 | +0.979 | +0.979 | +9290642509.44 |
| F1 | NAIVE_INDEP_B1_FAIR | 250 | +0.0703 | +0.0703 | +0.000 | +1.000 | +1.000 | +358895654589.13 |
| F1 | CORR_ADJ_FAIR_MTRAIN | 10 | -0.0537 | -0.0537 | +1.000 | +0.000 | +0.000 | +0.00 |
| F1 | CORR_ADJ_FAIR_MTRAIN | 250 | -0.0644 | -0.0645 | +0.999 | +0.000 | +0.000 | +0.00 |
| F2 | NAIVE_INDEP_B1_FAIR | 10 | +0.0583 | +0.0597 | +0.013 | +0.987 | +0.987 | +602657629.74 |
| F2 | NAIVE_INDEP_B1_FAIR | 250 | +0.0604 | +0.0603 | +0.000 | +1.000 | +1.000 | +18203011771.58 |
| F2 | CORR_ADJ_FAIR_MTRAIN | 10 | -0.0533 | -0.0537 | +0.991 | +0.000 | +0.000 | +0.00 |
| F2 | CORR_ADJ_FAIR_MTRAIN | 250 | -0.0633 | -0.0645 | +0.978 | +0.000 | +0.000 | +0.00 |

## Creative causal variables (t2735u) univariate WF residual logit vs B1
| cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | weight(F2) |
|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | prior_tpa_share | 5842 | -0.01192 | 5476 | -0.01314 | [-0.0156, -0.0109] | +0.137 |
| same_pts_tpm_oo | prior_3p_pct | 5842 | -0.01096 | 5476 | -0.01206 | [-0.0142, -0.0098] | -0.023 |
| same_pts_tpm_oo | prior_tpm_mean | 5842 | -0.01099 | 5476 | -0.01227 | [-0.0145, -0.0101] | +0.023 |
| same_pts_tpm_oo | prior_tpa_share_sd | 5842 | -0.01106 | 5476 | -0.01234 | [-0.0146, -0.0100] | +0.040 |
| same_pts_tpm_oo | prior_fta_rate | 5842 | -0.01112 | 5476 | -0.01211 | [-0.0144, -0.0099] | -0.094 |
| same_pts_tpm_oo | team_pace10 | 5842 | -0.01096 | 5476 | -0.01217 | [-0.0145, -0.0100] | +0.007 |
| same_pts_tpm_oo | opp_pace10 | 5842 | -0.01082 | 5476 | -0.01216 | [-0.0143, -0.0100] | -0.008 |
| same_pts_tpm_oo | opp_corner3_share | 5842 | -0.01061 | 5476 | -0.01234 | [-0.0146, -0.0101] | +0.052 |
| same_pts_tpm_oo | teammate_abs_shock | 5842 | -0.01099 | 5476 | -0.01213 | [-0.0143, -0.0100] | +0.023 |
| same_pts_tpm_uu | prior_tpa_share | 5842 | -0.02150 | 5476 | -0.02263 | [-0.0262, -0.0189] | +0.114 |
| same_pts_tpm_uu | prior_3p_pct | 5842 | -0.02092 | 5476 | -0.02243 | [-0.0259, -0.0188] | +0.049 |
| same_pts_tpm_uu | prior_tpm_mean | 5842 | -0.02095 | 5476 | -0.02215 | [-0.0259, -0.0186] | +0.058 |
| same_pts_tpm_uu | prior_tpa_share_sd | 5842 | -0.02088 | 5476 | -0.02224 | [-0.0258, -0.0185] | +0.059 |
| same_pts_tpm_uu | prior_fta_rate | 5842 | -0.02084 | 5476 | -0.02263 | [-0.0262, -0.0191] | -0.059 |
| same_pts_tpm_uu | team_pace10 | 5842 | -0.02063 | 5476 | -0.02232 | [-0.0259, -0.0189] | +0.000 |
| same_pts_tpm_uu | opp_pace10 | 5842 | -0.02074 | 5476 | -0.02231 | [-0.0258, -0.0188] | -0.012 |
| same_pts_tpm_uu | opp_corner3_share | 5842 | -0.01987 | 5476 | -0.02235 | [-0.0258, -0.0188] | -0.038 |
| same_pts_tpm_uu | teammate_abs_shock | 5842 | -0.02082 | 5476 | -0.02228 | [-0.0258, -0.0188] | -0.039 |

## Shadow maker fill-conditional diagnostic (diagnostic only, no maker ROI/EDGE claim)
{
 "available": true,
 "maker_roi_claim": false,
 "shadow_cache_rows": 9989,
 "shadow_dates": [
  "2026-12-08",
  "2026-12-09",
  "2026-12-10",
  "2026-12-11",
  "2026-12-12",
  "2026-12-13",
  "2026-12-16",
  "2026-12-17",
  "2026-12-18",
  "2026-12-21"
 ],
 "shadow_n_dates": 10,
 "diagnostic_only_lt15_dates": true,
 "rows_where_ask_le_bid_pretip": 0,
 "ask_crosses_bid_pretip_rule": "ask <= bid + 1e-9 pre-tip",
 "E_y_given_ask_crosses_bid_pretip": null,
 "maker_fill_simulator_loaded": true,
 "maker_fee_ceil_fn": true,
 "all_rows": {
  "n": 9989,
  "n_games": 435,
  "n_dates": 10,
  "at_bid_L": {
   "point": {
    "n": 9989,
    "n_fill": 1260,
    "fill_rate": 0.12613875262789068,
    "y_all": 0.5056562218440285,
    "y_fill": 0.526984126984127,
    "y_unfilled": 0.5025776148470615,
    "adverse_vs_all": 0.021327905140098524,
    "adverse_vs_unfilled": 0.02440651213706546,
    "mean_ask": 0.5140915006507158,
    "mean_p_cal": 0.5047916813510652,
    "n_p_cal": 9362,
    "p_cal_coverage": 0.9372309540494544,
    "realized_hit_rate": 0.5056562218440285,
    "realized_minus_ask": -0.008435278806687358,
    "tail_bust_rate": 0.4943437781559715,
    "roi_uncond_ceil": -0.002454857675528264,
    "roi_fill_ceil": -0.009738565015733835,
    "roi_fill_ceil_07": -0.022767745448658536,
    "roi_fill_exact": 0.0031441691972662307,
    "roi_fill_fee0": 0.009225905491465661,
    "n_games": 435,
    "n_dates": 10,
    "close_price": 0.4969005906497147,
    "edge_cents_fill": 0.020083536334412296
   },
   "ci_gid": {
    "n_clusters": 435,
    "fill_rate": [
     0.11539047075684589,
     0.1372202166882203
    ],
    "y_fill": [
     0.4912544198263056,
     0.5604651647690906
    ],
    "y_all": [
     0.5042620858700608,
     0.5072972602933895
    ],
    "adverse_vs_all": [
     -0.014632036663935059,
     0.05491245775956597
    ],
    "adverse_vs_unfilled": [
     -0.01652005520654728,
     0.0629834557512101
    ],
    "realized_minus_ask": [
     -0.008784966373648404,
     -0.008093302460842201
    ],
    "tail_bust_rate": [
     0.4927027397066105,
     0.4957379141299392
    ],
    "roi_fill_ceil": [
     -0.061379002177446705,
     0.041585339865096285
    ],
    "roi_uncond_ceil": [
     -0.0031207344196908715,
     -0.0017883640978818922
    ],
    "p_roi_fill_pos": 0.6666666666666666,
    "p_rma_two": 0.0009995002498750624
   },
   "ci_date": {
    "n_clusters": 10,
    "fill_rate": [
     0.11321969999860133,
     0.14768793807474165
    ],
    "y_fill": [
     0.500997787241149,
     0.5553375255161194
    ],
    "y_all": [
     0.5024170053499478,
     0.510245951115208
    ],
    "adverse_vs_all": [
     -0.005399669535923716,
     0.050552697137149515
    ],
    "adverse_vs_unfilled": [
     -0.006104693421315995,
     0.05870575891640018
    ],
    "realized_minus_ask": [
     -0.009103963267488344,
     -0.007843938368786359
    ],
    "tail_bust_rate": [
     0.48975404888479207,
     0.4975829946500521
    ],
    "roi_fill_ceil": [
     -0.04945288844721615,
     0.03334151323997959
    ],
    "roi_uncond_ceil": [
     -0.003505516702138031,
     -0.0015615749932977134
    ],
    "p_roi_fill_pos": 0.7081459270364817,
    "p_rma_two": 0.0009995002498750624
   }
  },
  "at_bid_plus_1c": {
   "point": {
    "n": 9989,
    "n_fill": 2508,
    "fill_rate": 0.2510761838021824,
    "y_all": 0.5056562218440285,
    "y_fill": 0.5103668261562998,
    "y_unfilled": 0.5040769950541372,
    "adverse_vs_all": 0.004710604312271327,
    "adverse_vs_unfilled": 0.006289831102162635,
    "mean_ask": 0.5140915006507158,
    "mean_p_cal": 0.5047916813510652,
    "n_p_cal": 9362,
    "p_cal_coverage": 0.9372309540494544,
    "realized_hit_rate": 0.5056562218440285,
    "realized_minus_ask": -0.008435278806687358,
    "tail_bust_rate": 0.4943437781559715,
    "roi_uncond_ceil": -0.011569199940510212,
    "roi_fill_ceil": -0.017817406117155973,
    "roi_fill_ceil_07": -0.028942077912225486,
    "roi_fill_exact": -0.0041686492284680726,
    "roi_fill_fee0": 0.0014552396451093055,
    "n_games": 435,
    "n_dates": 10,
    "close_price": 0.5015747322054259,
    "edge_cents_fill": -0.0012079060491261197
   },
   "ci_gid": {
    "n_clusters": 435,
    "fill_rate": [
     0.23748192539833995,
     0.26365649071762665
    ],
    "y_fill": [
     0.4863248532749978,
     0.5330486595274531
    ],
    "y_all": [
     0.5041553243906062,
     0.5073467994629189
    ],
    "adverse_vs_all": [
     -0.019533632752780476,
     0.027308135295360365
    ],
    "adverse_vs_unfilled": [
     -0.025929877457853964,
     0.036468795719002654
    ],
    "realized_minus_ask": [
     -0.00876735662726458,
     -0.008108887768781112
    ],
    "tail_bust_rate": [
     0.4926532005370811,
     0.4958446756093939
    ],
    "roi_fill_ceil": [
     -0.052498632511144776,
     0.01613231172547072
    ],
    "roi_uncond_ceil": [
     -0.011934327150952294,
     -0.01124540368462513
    ],
    "p_roi_fill_pos": 0.8575712143928036,
    "p_rma_two": 0.0009995002498750624
   },
   "ci_date": {
    "n_clusters": 10,
    "fill_rate": [
     0.23631467612047571,
     0.2734469001296552
    ],
    "y_fill": [
     0.4857109754303369,
     0.5327360582142003
    ],
    "y_all": [
     0.5024160747276059,
     0.510026944064664
    ],
    "adverse_vs_all": [
     -0.019645326968819144,
     0.02750496422327715
    ],
    "adverse_vs_unfilled": [
     -0.02592128173316035,
     0.037512049325876665
    ],
    "realized_minus_ask": [
     -0.009089324927318294,
     -0.00787404849269316
    ],
    "tail_bust_rate": [
     0.4899730559353361,
     0.4975839252723941
    ],
    "roi_fill_ceil": [
     -0.046785233690871224,
     0.010380700725897892
    ],
    "roi_uncond_ceil": [
     -0.012053653676685936,
     -0.011038109265904794
    ],
    "p_roi_fill_pos": 0.8900549725137431,
    "p_rma_two": 0.0009995002498750624
   }
  }
 },
 "nba_props": {
  "n": 5536,
  "n_games": 64,
  "n_dates": 9,
  "at_bid_L": {
   "point": {
    "n": 5536,
    "n_fill": 677,
    "fill_rate": 0.12229046242774566,
    "y_all": 0.5003612716763006,
    "y_fill": 0.5361890694239291,
    "y_unfilled": 0.49536941757563285,
    "adverse_vs_all": 0.035827797747628454,
    "adverse_vs_unfilled": 0.04081965184829622,
    "mean_ask": 0.5094598988439306,
    "mean_p_cal": 0.5003194741626202,
    "n_p_cal": 5536,
    "p_cal_coverage": 1.0,
    "realized_hit_rate": 0.5003612716763006,
    "realized_minus_ask": -0.00909862716763006,
    "tail_bust_rate": 0.4996387283236994,
    "roi_uncond_ceil": -0.0016003229480544012,
    "roi_fill_ceil": -0.03613818008018907,
    "roi_fill_ceil_07": -0.046968941164115645,
    "roi_fill_exact": -0.023675752722931334,
    "roi_fill_fee0": -0.018494484101232972,
    "n_games": 64,
    "n_dates": 9,
    "close_price": 0.49116329479768783,
    "edge_cents_fill": 0.03502577462624124
   },
   "ci_gid": {
    "n_clusters": 64,
    "fill_rate": [
     0.10633220440363413,
     0.1382387885633751
    ],
    "y_fill": [
     0.49026083368450624,
     0.5784630157144399
    ],
    "y_all": [
     0.5000881329110832,
     0.5007069823536784
    ],
    "adverse_vs_all": [
     -0.010126949266507975,
     0.07789976214492714
    ],
    "adverse_vs_unfilled": [
     -0.011378161506229164,
     0.08931623597028991
    ],
    "realized_minus_ask": [
     -0.009585211874640792,
     -0.008644734572667052
    ],
    "tail_bust_rate": [
     0.4992930176463216,
     0.4999118670889168
    ],
    "roi_fill_ceil": [
     -0.09091301323654774,
     0.017069489297849755
    ],
    "roi_uncond_ceil": [
     -0.0025537841772965485,
     -0.0006127571977621045
    ],
    "p_roi_fill_pos": 0.9090454772613693,
    "p_rma_two": 0.0009995002498750624
   },
   "ci_date": {
    "n_clusters": 9,
    "fill_rate": [
     0.10441805198576404,
     0.15535341858197493
    ],
    "y_fill": [
     0.48404799370574353,
     0.5821585371148231
    ],
    "y_all": [
     0.5001213209762935,
     0.5006318516439685
    ],
    "adverse_vs_all": [
     -0.0164134475306043,
     0.08159923361459204
    ],
    "adverse_vs_unfilled": [
     -0.018628412880478406,
     0.09579936294543012
    ],
    "realized_minus_ask": [
     -0.009899627134153372,
     -0.008213903512307013
    ],
    "tail_bust_rate": [
     0.49936814835603144,
     0.4998786790237065
    ],
    "roi_fill_ceil": [
     -0.10225617542927733,
     0.026176810374456707
    ],
    "roi_uncond_ceil": [
     -0.003363232355447697,
     2.167363835365303e-05
    ],
    "p_roi_fill_pos": 0.8765617191404298,
    "p_rma_two": 0.0009995002498750624
   }
  },
  "at_bid_plus_1c": {
   "point": {
    "n": 5536,
    "n_fill": 1476,
    "fill_rate": 0.2666184971098266,
    "y_all": 0.5003612716763006,
    "y_fill": 0.5155826558265583,
    "y_unfilled": 0.49482758620689654,
    "adverse_vs_all": 0.015221384150257644,
    "adverse_vs_unfilled": 0.020755069619661726,
    "mean_ask": 0.5094598988439306,
    "mean_p_cal": 0.5003194741626202,
    "n_p_cal": 5536,
    "p_cal_coverage": 1.0,
    "realized_hit_rate": 0.5003612716763006,
    "realized_minus_ask": -0.00909862716763006,
    "tail_bust_rate": 0.4996387283236994,
    "roi_uncond_ceil": -0.011875332198951956,
    "roi_fill_ceil": -0.02921290980992474,
    "roi_fill_ceil_07": -0.03866803097484874,
    "roi_fill_exact": -0.015602935369596978,
    "roi_fill_fee0": -0.010583248823361154,
    "n_games": 64,
    "n_dates": 9,
    "close_price": 0.49637463872832377,
    "edge_cents_fill": 0.009208017098234498
   },
   "ci_gid": {
    "n_clusters": 64,
    "fill_rate": [
     0.247473426090695,
     0.28475002238644803
    ],
    "y_fill": [
     0.48561941163302125,
     0.5461902423076214
    ],
    "y_all": [
     0.5000855673662883,
     0.500734090494339
    ],
    "adverse_vs_all": [
     -0.014745092157795042,
     0.04581713162187187
    ],
    "adverse_vs_unfilled": [
     -0.01996381024036408,
     0.062237498515943734
    ],
    "realized_minus_ask": [
     -0.00955712405673393,
     -0.008621811535202212
    ],
    "tail_bust_rate": [
     0.49926590950566097,
     0.49991443263371166
    ],
    "roi_fill_ceil": [
     -0.06783879579341034,
     0.010776809815730811
    ],
    "roi_uncond_ceil": [
     -0.012153949645149318,
     -0.011583231940285038
    ],
    "p_roi_fill_pos": 0.9230384807596201,
    "p_rma_two": 0.0009995002498750624
   },
   "ci_date": {
    "n_clusters": 9,
    "fill_rate": [
     0.24582242755752645,
     0.3024721901048161
    ],
    "y_fill": [
     0.4909961821698332,
     0.5397408269752815
    ],
    "y_all": [
     0.5001085752772334,
     0.5006408202499198
    ],
    "adverse_vs_all": [
     -0.009277223884394241,
     0.03925271349200721
    ],
    "adverse_vs_unfilled": [
     -0.012455459614317347,
     0.05450523435999834
    ],
    "realized_minus_ask": [
     -0.009904924490195748,
     -0.0082419474627112
    ],
    "tail_bust_rate": [
     0.49935917975008015,
     0.49989142472276654
    ],
    "roi_fill_ceil": [
     -0.06654720034437085,
     0.007957681765735636
    ],
    "roi_uncond_ceil": [
     -0.012061194823486315,
     -0.011544170830758873
    ],
    "p_roi_fill_pos": 0.936031984007996,
    "p_rma_two": 0.0009995002498750624
   }
  }
 },
 "note": "Diagnostic only: shadow cache has <15 ET dates and no SGP pair fill labels. No maker ROI/EDGE claim. Uses fbq404_work/shadow_sim.parquet + maker_fill_simulator.py."
}

## Frozen evaluator / blind recompute
{
 "frozen_evaluator": {
  "preds_rows": 1172,
  "variant": "FBQ650_PRIMARY_F3_OOS",
  "panel": "same_pts_tpm_oo",
  "metrics": {
   "n": 1172,
   "hit_rate": 0.2636518771331058,
   "brier": 0.15917382430222707,
   "log_loss": 0.49285111301938583,
   "brier_model": 0.15917382430222707,
   "brier_market": 0.16365662818669352,
   "brier_skill_vs_market": 0.02739152049101634,
   "roi_post_fee": 0.22746503760494566,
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
    "claimed_raw": 0.15917382430222707,
    "claimed": 0.15917382430222707,
    "units": "fraction",
    "recomputed": 0.15917382430222707,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "roi_post_fee",
    "metric": "roi_post_fee",
    "claimed_raw": 0.22746503760494566,
    "claimed": 0.22746503760494566,
    "units": "fraction",
    "recomputed": 0.22746503760494566,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "log_loss",
    "metric": "log_loss",
    "claimed_raw": 0.49285111301938583,
    "claimed": 0.49285111301938583,
    "units": "fraction",
    "recomputed": 0.49285111301938583,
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

## Gate checks
{
 "coverage_gate": true,
 "F1_B1_prob_pass": true,
 "F2_B1_prob_pass": true,
 "F1_CONST_CORR_prob_pass": false,
 "F2_CONST_CORR_prob_pass": false,
 "F3_KALSHI_MID_prob_pass": true,
 "F3_DEVIG_prob_pass": true,
 "F3_CONST_CORR_prob_pass": false,
 "hist_kalshi_mid_available": false,
 "hist_mid_proxy_equals_B1": true,
 "legacy_fbq625_gate_reproduces_on_invalid_cut": true,
 "legacy_fbq625_gate_reproduces": true,
 "legacy_cut_valid_for_2leg_sgp": false,
 "roi_inherited_emp_pass": true,
 "roi_h29_const_pass": true,
 "valid_execution_roi_pass": false,
 "roi_mtrain_pass": false,
 "roi_mtrain_plus5_pass": false,
 "strictly_dominates_pure_2leg_arms": [],
 "maker_claim_allowed": false,
 "EDGE": false,
 "DEPLOYABLE_FIX": false
}

- Why it missed: Under CoS-088, FBQ-625's +22.75% F3 ROI is a synthetic RFQ-price artifact: 0 real 2-leg containment RFQ quotes exist on disk and the inherited 1.0285 cut is an nth-root smear of 18-150-leg cross-game parlays. At the fair historical correlation M_train=1.4320 the F3 real-ask ROI is negative and the COP_T4 model does not beat the OOS constant-correlation baseline; compounding under the invalid cut is therefore not a deployable edge.
- Next hypothesis: Run a zero-fill, read-only real Kalshi 2-leg same-player KXNBAPTS+KXNBA3PT RFQ quote log over >=15 ET dates / >=300 pairs and test whether combo_ask/(askA*askB) is below the break-even cut 1.2755 after fees; do not scale compounding until real RFQ quotes clear it.

## Guardrails
- Research only; no SQLite opened/written; no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`; no git commit/push.
- CoS-064: translated_main_fair rows used=0; real-vig consensus_main / real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate reported.
- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (dates<15). Temp prediction dumps deleted after frozen evaluator/blind recompute; no raw prediction dumps retained.

## Artifacts
- Script: `fbq650_fbq625_c2_containment_sgp_logwealth_compounding_rfq_rejection.py`
- Metrics JSON: `fbq650_fbq625_c2_containment_sgp_logwealth_compounding_rfq_rejection.json`
- Report MD: `fbq650_fbq625_c2_containment_sgp_logwealth_compounding_rfq_rejection.md`
