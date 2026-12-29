# FBQ-284 — Asymmetric Tail-Miss Loss & Direct Fee-Adjusted EV Objective Across 4 Diverse ML Families

Generated: 2026-12-23T11:45:53.956955+00:00  |  Seed: 2842026  |  Bootstrap B=1000  |  Tail threshold p>=0.85

## Verdict
- **NO EDGE**
- EDGE gate: `False`  |  DEPLOYABLE FIX gate: `False`

## Data & Split
- Historical rows used: 939821 (fs_parlay_legs.parquet; Nov 28-29 excluded; zero gid overlap).
- Features: 75 full (common base + f_* pregame); 11 common features for F3.
- F3 Dec-2026 forward real-ask rows: 23049 across 16 dates.
- Libraries: lightgbm 4.7.0, catboost 1.2.10, sklearn 1.9.1, torch 2.16.0+cpu.
- SQLite opened: False. No prediction dumps written.

## Model design
- 4 families: CatBoost, LightGBM, scikit-learn HistGradientBoostingClassifier (monotonic +1 on ask/fair), monotonic PyTorch MLP.
- 3 objectives: (A) BCE log-loss; (B) exact payoff-asymmetric tail-miss weighted log-loss, false-positive weight = p_ask/(1-p_ask) clipped to [1,50]; (C) direct fee-adjusted EV surrogate -p*(y - ask - fee) (HistGBDT uses payoff-sensitivity weighted surrogate because its loss hook is fixed).
- Calibration: nested chronological OOF (A->B, A+B->C, final full train -> test), then Beta calibration and exact inductive Venn-Abers on the OOF calibration scores; VA is primary.
- Ensembles: logit average across 4 families per objective (`ens_bce`, `ens_tailmiss`, `ens_ev`) and all 12 (`ens_all`); disagreement veto keeps rows with 4-family std <= OOF q80.

## Fold sizes & overlap
- F1: train ['2023-24'] rows=90000 -> test 2024-25 rows=334550, gid_overlap=0.
- F2: train ['2023-24', '2024-25'] rows=90000 -> test 2025-26 rows=324348, gid_overlap=0.
- F3: train all historical rows=90000 -> test Dec-2026 rows=23049, gid_overlap=0 (Reduced common-feature models (ask, fair, line, alt_dist, side, sport, market and derivations only) trained on all historical seasons; zero refit; Dec 2026 real-ask secondary sanity check.).

## Pairwise prediction-error correlations (VA calibrated; 4 families)
- F1 bce: mean off-diagonal error corr = 0.9840
- F1 tailmiss: mean off-diagonal error corr = 0.9587
- F1 ev: mean off-diagonal error corr = 0.9578
- F2 bce: mean off-diagonal error corr = 0.9768
- F2 tailmiss: mean off-diagonal error corr = 0.9849
- F2 ev: mean off-diagonal error corr = 0.9440

## F1/F2 OOS results (Venn-Abers calibrated)
### F1 (test 2024-25)
| variant | cal | logloss | tail_brier | tail_ece | ROI | ROI CI date | ROI CI gid | Sharpe |
|---|---|---|---|---|---|---|---|---|
| catboost_bce | va | 0.5201 | 0.0619 | 0.0142 | -0.00793 | [-0.0173,0.0018] | [-0.0170,0.0005] | -9.7245 |
| catboost_ev | va | 0.6217 | n/a | n/a | -0.06832 | [-0.0713,-0.0651] | [-0.0708,-0.0657] | -35.6989 |
| catboost_tailmiss | va | 0.6026 | 0.0334 | 0.0612 | -0.06954 | [-0.0726,-0.0662] | [-0.0722,-0.0669] | -34.6895 |
| ens_all_veto | va | 0.6068 | n/a | n/a | -0.05455 | [-0.0586,-0.0503] | [-0.0585,-0.0509] | -25.6473 |
| ens_all | va | 0.6041 | n/a | n/a | -0.06390 | [-0.0673,-0.0603] | [-0.0668,-0.0611] | -34.7402 |
| ens_bce_veto | va | 0.4831 | 0.0614 | 0.0152 | 0.01929 | [0.0106,0.0293] | [0.0096,0.0284] | 4.9065 |
| ens_bce | va | 0.5225 | 0.0628 | 0.0143 | -0.02620 | [-0.0373,-0.0140] | [-0.0334,-0.0186] | -11.1988 |
| ens_ev_veto | va | 0.5962 | n/a | n/a | -0.05186 | [-0.0560,-0.0473] | [-0.0561,-0.0481] | -24.0154 |
| ens_ev | va | 0.6085 | n/a | n/a | -0.06474 | [-0.0680,-0.0612] | [-0.0677,-0.0619] | -34.9284 |
| ens_tailmiss_veto | va | 0.6116 | 0.0903 | 0.0175 | -0.05641 | [-0.0598,-0.0526] | [-0.0597,-0.0530] | -27.9225 |
| ens_tailmiss | va | 0.5904 | 0.0559 | 0.0420 | -0.05754 | [-0.0610,-0.0533] | [-0.0609,-0.0539] | -29.3935 |
| histgbdt_bce | va | 0.5217 | 0.0589 | 0.0165 | -0.00932 | [-0.0158,-0.0020] | [-0.0163,-0.0033] | -9.5347 |
| histgbdt_ev | va | 0.5253 | 0.0584 | 0.0259 | -0.01950 | [-0.0261,-0.0120] | [-0.0263,-0.0132] | -13.3094 |
| histgbdt_tailmiss | va | 0.5882 | 0.0406 | 0.0456 | -0.06368 | [-0.0671,-0.0595] | [-0.0666,-0.0606] | -33.2784 |
| lightgbm_bce | va | 0.5205 | 0.0590 | 0.0153 | 0.00548 | [-0.0027,0.0145] | [-0.0032,0.0138] | -7.0972 |
| lightgbm_ev | va | 0.6039 | n/a | n/a | -0.06385 | [-0.0672,-0.0603] | [-0.0668,-0.0609] | -34.7447 |
| lightgbm_tailmiss | va | 0.5850 | 0.0353 | 0.0386 | -0.06494 | [-0.0682,-0.0613] | [-0.0678,-0.0623] | -33.1465 |
| monotonic_mlp_bce | va | 0.5546 | 0.0983 | 0.0294 | -0.04072 | [-0.0490,-0.0313] | [-0.0470,-0.0344] | -18.6458 |
| monotonic_mlp_ev | va | 0.6079 | 0.0600 | 0.0016 | -0.05482 | [-0.0584,-0.0508] | [-0.0583,-0.0515] | -30.7729 |
| monotonic_mlp_tailmiss | va | 0.6307 | 0.0188 | 0.1371 | -0.05651 | [-0.0598,-0.0528] | [-0.0598,-0.0534] | -29.8672 |

### F2 (test 2025-26)
| variant | cal | logloss | tail_brier | tail_ece | ROI | ROI CI date | ROI CI gid | Sharpe |
|---|---|---|---|---|---|---|---|---|
| catboost_bce | va | 0.5222 | 0.0608 | 0.0045 | -0.00316 | [-0.0104,0.0036] | [-0.0098,0.0037] | -2.2055 |
| catboost_ev | va | 0.6666 | n/a | n/a | -0.06660 | [-0.0699,-0.0631] | [-0.0694,-0.0640] | -34.9093 |
| catboost_tailmiss | va | 0.5944 | 0.0330 | 0.0245 | -0.06252 | [-0.0658,-0.0587] | [-0.0653,-0.0595] | -33.5954 |
| ens_all_veto | va | 0.6134 | n/a | n/a | -0.05439 | [-0.0590,-0.0495] | [-0.0585,-0.0504] | -26.5580 |
| ens_all | va | 0.6128 | n/a | n/a | -0.06251 | [-0.0658,-0.0591] | [-0.0655,-0.0595] | -34.3012 |
| ens_bce_veto | va | 0.4848 | 0.0700 | 0.0077 | -0.00247 | [-0.0086,0.0036] | [-0.0086,0.0042] | -1.5903 |
| ens_bce | va | 0.5288 | 0.0745 | 0.0038 | -0.03542 | [-0.0420,-0.0281] | [-0.0403,-0.0307] | -19.2486 |
| ens_ev_veto | va | 0.5686 | n/a | n/a | -0.04075 | [-0.0457,-0.0360] | [-0.0454,-0.0356] | -17.2372 |
| ens_ev | va | 0.6158 | n/a | n/a | -0.06343 | [-0.0667,-0.0599] | [-0.0663,-0.0605] | -34.3055 |
| ens_tailmiss_veto | va | 0.6108 | 0.0844 | 0.0022 | -0.05374 | [-0.0578,-0.0498] | [-0.0572,-0.0503] | -27.9088 |
| ens_tailmiss | va | 0.5858 | 0.0523 | 0.0152 | -0.05728 | [-0.0609,-0.0535] | [-0.0602,-0.0542] | -32.5896 |
| histgbdt_bce | va | 0.5226 | 0.0666 | 0.0095 | -0.00174 | [-0.0086,0.0047] | [-0.0083,0.0053] | -4.4079 |
| histgbdt_ev | va | 0.5263 | 0.0647 | 0.0197 | -0.01881 | [-0.0246,-0.0133] | [-0.0242,-0.0133] | -12.7530 |
| histgbdt_tailmiss | va | 0.5788 | 0.0615 | 0.0336 | -0.05949 | [-0.0629,-0.0558] | [-0.0626,-0.0565] | -32.5240 |
| lightgbm_bce | va | 0.5227 | 0.0645 | 0.0063 | -0.00282 | [-0.0097,0.0038] | [-0.0093,0.0046] | -4.9719 |
| lightgbm_ev | va | 0.6133 | n/a | n/a | -0.06619 | [-0.0694,-0.0627] | [-0.0690,-0.0634] | -34.6330 |
| lightgbm_tailmiss | va | 0.5783 | 0.0440 | 0.0274 | -0.06336 | [-0.0666,-0.0599] | [-0.0662,-0.0603] | -32.9123 |
| monotonic_mlp_bce | va | 0.5922 | 0.1486 | 0.0932 | -0.03383 | [-0.0401,-0.0271] | [-0.0385,-0.0293] | -21.1341 |
| monotonic_mlp_ev | va | 0.6139 | 0.3106 | 0.2685 | -0.05410 | [-0.0572,-0.0507] | [-0.0575,-0.0508] | -30.1450 |
| monotonic_mlp_tailmiss | va | 0.6126 | 0.2458 | 0.1714 | -0.06419 | [-0.0682,-0.0602] | [-0.0675,-0.0608] | -34.5380 |

Note: ROI CI date column shows date-clustered 95% CI; gid-clustered CI is in JSON and used in gates. Full Beta-calibration metrics and all difference CIs are in the JSON.

## F3 Dec-2026 zero-refit real-ask check (Venn-Abers, reduced common features)
| variant | logloss | tail_brier | tail_ece | ROI | roi_ci_date | roi_ci_gid |
|---|---|---|---|---|---|---|
| catboost_bce | 0.4656 | 0.0823 | 0.0014 | -0.01816 | [-0.042822, 0.00031] | [-0.041106, 0.003956] |
| catboost_ev | 0.5473 | 0.3793 | 0.3596 | -0.03614 | [-0.079747, -0.001594] | [-0.069521, -0.005489] |
| catboost_tailmiss | 0.5483 | 0.1643 | 0.0911 | -0.02929 | [-0.04666, -0.014399] | [-0.047207, -0.012126] |
| ens_all_veto | 0.6003 | n/a | n/a | -0.02642 | [-0.068534, 0.006045] | [-0.059351, 0.004913] |
| ens_all | 0.5388 | n/a | n/a | -0.02483 | [-0.05479, -0.000129] | [-0.049667, -0.001898] |
| ens_bce_veto | 0.4416 | 0.0864 | 0.0250 | -0.01766 | [-0.027326, -0.008685] | [-0.030763, -0.003555] |
| ens_bce | 0.4697 | 0.0907 | 0.0308 | -0.02329 | [-0.031204, -0.01586] | [-0.035655, -0.010752] |
| ens_ev_veto | 0.5683 | n/a | n/a | -0.02584 | [-0.05615, 0.000304] | [-0.053185, -0.001338] |
| ens_ev | 0.5365 | n/a | n/a | -0.02417 | [-0.054786, 0.00153] | [-0.050261, -0.000344] |
| ens_tailmiss_veto | 0.6524 | 0.2345 | 0.1790 | -0.03013 | [-0.061092, -0.005308] | [-0.052106, -0.00767] |
| ens_tailmiss | 0.5626 | 0.1581 | 0.1040 | -0.02644 | [-0.03919, -0.014204] | [-0.043188, -0.010262] |
| histgbdt_bce | 0.4700 | 0.0982 | 0.0249 | -0.02758 | [-0.045198, -0.010619] | [-0.043111, -0.013698] |
| histgbdt_ev | 0.5086 | 0.1303 | 0.0755 | -0.02629 | [-0.037613, -0.015949] | [-0.040097, -0.013362] |
| histgbdt_tailmiss | 0.5504 | 0.1581 | 0.1070 | -0.02679 | [-0.048338, -0.008259] | [-0.04696, -0.007944] |
| lightgbm_bce | 0.4698 | 0.0975 | 0.0199 | -0.02604 | [-0.040962, -0.010937] | [-0.039637, -0.012174] |
| lightgbm_ev | 0.5360 | n/a | n/a | -0.03072 | [-0.067261, -0.000762] | [-0.058462, -0.004493] |
| lightgbm_tailmiss | 0.5641 | 0.1825 | 0.1200 | -0.03062 | [-0.054346, -0.010533] | [-0.050535, -0.011529] |
| monotonic_mlp_bce | 0.4753 | 0.0983 | 0.0315 | -0.01987 | [-0.03435, -0.00706] | [-0.033618, -0.005987] |
| monotonic_mlp_ev | 0.5951 | 0.1814 | 0.1422 | -0.02777 | [-0.042545, -0.013535] | [-0.043855, -0.012884] |
| monotonic_mlp_tailmiss | 0.6180 | 0.1757 | 0.1450 | -0.02629 | [-0.040316, -0.013062] | [-0.04172, -0.011275] |

## Multiplicity
- Tests: 720; BH q<=0.05: 380; min BH q=0.004098; min Holm p=0.719281.

## Gate details
- EDGE candidates passing all conditions: 0
- Deployable F1 tail_ece: ens_tailmiss=0.0420 vs lgb_bce=0.0153, diff=0.0268, diff_CI_date=[0.01148, 0.038427], diff_CI_gid=[0.017574, 0.035262], BH q=0.004098, beats=False
- Deployable F1 tail_brier: ens_tailmiss=0.0559 vs lgb_bce=0.0590, diff=-0.0031, diff_CI_date=[-0.011416, 0.007688], diff_CI_gid=[-0.009134, 0.003491], BH q=0.846213, beats=False
- Deployable F2 tail_ece: ens_tailmiss=0.0152 vs lgb_bce=0.0063, diff=0.0089, diff_CI_date=[0.005415, 0.013049], diff_CI_gid=[0.005078, 0.012544], BH q=0.004098, beats=False
- Deployable F2 tail_brier: ens_tailmiss=0.0523 vs lgb_bce=0.0645, diff=-0.0121, diff_CI_date=[-0.015505, -0.0092], diff_CI_gid=[-0.015268, -0.009034], BH q=0.004098, beats=True

## Hygiene
- Read-only derived parquet inputs only; SQLite not opened; no bets/APIs/secrets; no prediction CSV/parquet dumps created or retained.
