# FBQ-316 — Monotonic-Constrained GBDT vs Distributional Quantile-GBDT Residual-over-Market-Logit & 5-Way Calibrator Shootout

Generated: 2026-12-23T15:47:13.285755+00:00 | Seed: 3162026 | Bootstrap B=1000

## Verdict
- **EDGE + DEPLOYABLE FIX**
- EDGE gate: `True` (cells: 24) | DEPLOYABLE FIX gate: `True` (cells: 36)

## Data & Split
- Historical rows used (NBA/NHL/NFL, 2023-24..2025-26): 872489; Nov 28-29 excluded; zero gid overlap asserted.
- Features: 75 full (base market/price features + f_* pregame features, excluding f_p_model/f_p_market); 11 common features for F3.
- F3 Dec-2026 forward real-ask rows: 7671 across sports ['NBA', 'NHL'].
- Training caps per fold split: fit=40000, val=12000, cal=25000 (chronological even subsample).
- SQLite opened: False. Prediction dumps written: False.

## Method
- M1: unconstrained LightGBM with exact logit(p_market) offset (init_score); tuned L2 in {10, 100} on an inner chronological validation split.
- M2: same backbone with LightGBM `monotone_constraints` (+1) on `logit_fair`, `f_z`, `alt_dist` (raw f_z available only in full-feature folds; F3 common features constrain logit_fair and alt_dist).
- M3: distributional quantile-GBDT: 7 LightGBM quantile models (alpha=0.05,0.10,0.25,0.50,0.75,0.90,0.95) predict the conditional stat distribution (`actual`); quantiles are interpolated into a CDF and mapped to P(X>=line) per side.
- All 3 models are wrapped in 5 strictly out-of-fold chronological calibrators fit only on the last 15% of train dates: Temperature, Platt, Beta, Isotonic, Inductive Venn-Abers.
- Bands: pooled (`all`) and predicted-probability bands `p>=0.80`, `p<=0.20`, `0.40-0.60`; metrics are OOS log-loss, Brier, ECE; ROI uses trade rule p_model > ask + exact fee.
- Fees: taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100.
- Paired date- and gid-clustered 95% percentile bootstrap (B=1000) for score deltas vs market on the same rows and for ROI; BH + Holm over the full family of score and ROI hypotheses.
- EDGE gate: positive post-fee ROI in both F1 & F2 with selected_n>=50, date- and gid-clustered 95% CI > 0, and BH q<=0.05. DEPLOYABLE FIX gate: significant OOS improvement over market baseline on full test universe in both folds (estimate<0, CI hi<0, BH q<=0.05) for both metrics and both clusters.

## NBA / F1 (train rows=247703, test n=267498, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 267498 | 0.160184 | 0.485434 | 0.006910 | 0.7519 | 0.7492 |
| market | market | p>=0.80 | 119629 | 0.085248 | 0.303935 | 0.009653 | 0.9120 | 0.9023 |
| market | market | p<=0.20 | 16 | 0.051104 | 0.201257 | 0.044386 | 0.1069 | 0.0625 |
| market | market | 0.40-0.60 | 60302 | 0.246746 | 0.686611 | 0.003102 | 0.5181 | 0.5186 |
| m1_unconstrained_lgbm | temperature | all | 267498 | 0.159928 | 0.483445 | 0.009791 | 0.7395 | 0.7492 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 114883 | 0.080932 | 0.289819 | 0.009300 | 0.8985 | 0.9078 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 39 | 0.090357 | 0.319541 | 0.055163 | 0.1577 | 0.1026 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 63028 | 0.246661 | 0.686440 | 0.006405 | 0.5183 | 0.5247 |
| m1_unconstrained_lgbm | platt | all | 267498 | 0.159900 | 0.483415 | 0.007953 | 0.7425 | 0.7492 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 115432 | 0.081306 | 0.290888 | 0.009919 | 0.8974 | 0.9073 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 19 | 0.050089 | 0.209206 | 0.072051 | 0.1247 | 0.0526 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 61494 | 0.246783 | 0.686686 | 0.001914 | 0.5218 | 0.5199 |
| m1_unconstrained_lgbm | beta | all | 267498 | 0.161630 | 0.491619 | 0.028448 | 0.7432 | 0.7492 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 138302 | 0.097330 | 0.340370 | 0.021963 | 0.8654 | 0.8874 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 871 | 0.213141 | 0.642116 | 0.126979 | 0.1486 | 0.2755 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 42909 | 0.249030 | 0.691217 | 0.017413 | 0.5127 | 0.5229 |
| m1_unconstrained_lgbm | isotonic | all | 267498 | 0.160075 | 0.485094 | 0.007883 | 0.7426 | 0.7492 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 113288 | 0.079986 | 0.288198 | 0.010533 | 0.8987 | 0.9092 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 130 | 0.177216 | 2.446542 | 0.177449 | 0.0021 | 0.1769 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 58676 | 0.247368 | 0.687870 | 0.007196 | 0.5160 | 0.5178 |
| m1_unconstrained_lgbm | venn_abers | all | 267498 | 0.160392 | 0.485184 | 0.019516 | 0.7297 | 0.7492 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 111745 | 0.079248 | 0.286852 | 0.020928 | 0.8896 | 0.9106 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 67 | 0.125672 | 0.417135 | 0.065672 | 0.1731 | 0.1493 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 55498 | 0.246319 | 0.685743 | 0.015613 | 0.5315 | 0.5471 |
| m2_monotonic_lgbm | temperature | all | 267498 | 0.159922 | 0.483394 | 0.009693 | 0.7396 | 0.7492 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 115379 | 0.081238 | 0.290572 | 0.009101 | 0.8982 | 0.9073 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 41 | 0.102717 | 0.349352 | 0.036773 | 0.1587 | 0.1220 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 63638 | 0.246549 | 0.686214 | 0.006548 | 0.5184 | 0.5250 |
| m2_monotonic_lgbm | platt | all | 267498 | 0.159896 | 0.483367 | 0.007842 | 0.7425 | 0.7492 |
| m2_monotonic_lgbm | platt | p>=0.80 | 115838 | 0.081580 | 0.291545 | 0.009659 | 0.8972 | 0.9069 |
| m2_monotonic_lgbm | platt | p<=0.20 | 22 | 0.048746 | 0.211386 | 0.089473 | 0.1349 | 0.0455 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 62054 | 0.246741 | 0.686601 | 0.001556 | 0.5220 | 0.5205 |
| m2_monotonic_lgbm | beta | all | 267498 | 0.161591 | 0.491485 | 0.027726 | 0.7432 | 0.7492 |
| m2_monotonic_lgbm | beta | p>=0.80 | 138624 | 0.097511 | 0.340751 | 0.021398 | 0.8657 | 0.8871 |
| m2_monotonic_lgbm | beta | p<=0.20 | 783 | 0.211216 | 0.639149 | 0.126858 | 0.1452 | 0.2720 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 43522 | 0.249021 | 0.691198 | 0.017227 | 0.5129 | 0.5229 |
| m2_monotonic_lgbm | isotonic | all | 267498 | 0.160016 | 0.485054 | 0.006678 | 0.7426 | 0.7492 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 113829 | 0.080252 | 0.289059 | 0.010722 | 0.8981 | 0.9088 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 142 | 0.182503 | 2.384439 | 0.176078 | 0.0089 | 0.1831 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 66696 | 0.246243 | 0.685598 | 0.002836 | 0.5255 | 0.5284 |
| m2_monotonic_lgbm | venn_abers | all | 267498 | 0.160242 | 0.485098 | 0.016434 | 0.7328 | 0.7492 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 111500 | 0.079058 | 0.286904 | 0.022469 | 0.8885 | 0.9109 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 132 | 0.147405 | 0.469528 | 0.007786 | 0.1835 | 0.1818 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 62944 | 0.246472 | 0.686058 | 0.008033 | 0.5268 | 0.5348 |
| m3_quantile_gbdt | temperature | all | 267498 | 0.166519 | 0.519046 | 0.057928 | 0.6974 | 0.7492 |
| m3_quantile_gbdt | temperature | p>=0.80 | 68530 | 0.058721 | 0.297828 | 0.057410 | 0.9071 | 0.9408 |
| m3_quantile_gbdt | temperature | p<=0.20 | 3 | 0.030645 | 0.191909 | 0.174499 | 0.1745 | 0.0000 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 80448 | 0.244924 | 0.682938 | 0.029304 | 0.5224 | 0.5517 |
| m3_quantile_gbdt | platt | all | 267498 | 0.168340 | 0.512743 | 0.066385 | 0.7433 | 0.7492 |
| m3_quantile_gbdt | platt | p>=0.80 | 61077 | 0.056123 | 0.252129 | 0.070211 | 0.9017 | 0.9469 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 10224 | 0.264509 | 0.722530 | 0.130661 | 0.5816 | 0.4509 |
| m3_quantile_gbdt | beta | all | 267498 | 0.164628 | 0.499148 | 0.034379 | 0.7450 | 0.7492 |
| m3_quantile_gbdt | beta | p>=0.80 | 131333 | 0.097076 | 0.340482 | 0.028310 | 0.8599 | 0.8882 |
| m3_quantile_gbdt | beta | p<=0.20 | 483 | 0.322949 | 0.939651 | 0.281961 | 0.1342 | 0.4161 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 38589 | 0.249476 | 0.692117 | 0.020678 | 0.5157 | 0.5187 |
| m3_quantile_gbdt | isotonic | all | 267498 | 0.162743 | 0.491337 | 0.010436 | 0.7437 | 0.7492 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 109150 | 0.081402 | 0.293184 | 0.010842 | 0.8969 | 0.9078 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 58905 | 0.247806 | 0.688750 | 0.009677 | 0.5183 | 0.5203 |
| m3_quantile_gbdt | venn_abers | all | 267498 | 0.162929 | 0.491974 | 0.015089 | 0.7343 | 0.7492 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 103589 | 0.078172 | 0.284843 | 0.018967 | 0.8934 | 0.9123 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 59386 | 0.247729 | 0.688595 | 0.008413 | 0.5191 | 0.5269 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.000256 | [-0.000367, -0.000142] | [-0.000369, -0.000137] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.001989 | [-0.002525, -0.001492] | [-0.002515, -0.001450] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | brier | -0.000284 | [-0.000387, -0.000175] | [-0.000391, -0.000171] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | log_loss | -0.002019 | [-0.002553, -0.001519] | [-0.002564, -0.001487] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | brier | 0.001446 | [0.001290, 0.001611] | [0.001276, 0.001617] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | log_loss | 0.006185 | [0.005513, 0.006825] | [0.005372, 0.007006] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | brier | -0.000109 | [-0.000215, 0.000003] | [-0.000216, 0.000005] | 0.1125 | 0.1340 |
| m1_unconstrained_lgbm | isotonic | log_loss | -0.000340 | [-0.000963, 0.000298] | [-0.000974, 0.000351] | 0.4848 | 0.5293 |
| m1_unconstrained_lgbm | venn_abers | brier | 0.000208 | [0.000072, 0.000349] | [0.000066, 0.000352] | 0.0184 | 0.0140 |
| m1_unconstrained_lgbm | venn_abers | log_loss | -0.000250 | [-0.000940, 0.000398] | [-0.000918, 0.000449] | 0.6715 | 0.6876 |
| m2_monotonic_lgbm | temperature | brier | -0.000262 | [-0.000377, -0.000144] | [-0.000376, -0.000142] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | log_loss | -0.002040 | [-0.002589, -0.001536] | [-0.002567, -0.001515] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | brier | -0.000288 | [-0.000396, -0.000180] | [-0.000397, -0.000173] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | log_loss | -0.002067 | [-0.002612, -0.001563] | [-0.002604, -0.001538] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | brier | 0.001408 | [0.001248, 0.001564] | [0.001243, 0.001575] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | log_loss | 0.006052 | [0.005363, 0.006687] | [0.005243, 0.006857] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | brier | -0.000168 | [-0.000279, -0.000062] | [-0.000282, -0.000053] | 0.0095 | 0.0095 |
| m2_monotonic_lgbm | isotonic | log_loss | -0.000380 | [-0.001030, 0.000253] | [-0.001042, 0.000346] | 0.4017 | 0.4900 |
| m2_monotonic_lgbm | venn_abers | brier | 0.000058 | [-0.000082, 0.000194] | [-0.000077, 0.000202] | 0.6520 | 0.6584 |
| m2_monotonic_lgbm | venn_abers | log_loss | -0.000336 | [-0.001053, 0.000322] | [-0.001025, 0.000386] | 0.5238 | 0.5390 |
| m3_quantile_gbdt | temperature | brier | 0.006335 | [0.005792, 0.006865] | [0.005787, 0.006951] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | log_loss | 0.033612 | [0.031488, 0.035925] | [0.031334, 0.035887] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | brier | 0.008156 | [0.007776, 0.008541] | [0.007765, 0.008543] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | log_loss | 0.027309 | [0.025873, 0.028757] | [0.025830, 0.028781] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | brier | 0.004444 | [0.003926, 0.005052] | [0.003854, 0.005049] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | log_loss | 0.013715 | [0.012253, 0.015200] | [0.012128, 0.015246] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | brier | 0.002559 | [0.002119, 0.003047] | [0.002061, 0.003101] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | log_loss | 0.005903 | [0.004587, 0.007169] | [0.004513, 0.007338] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | brier | 0.002745 | [0.002281, 0.003237] | [0.002235, 0.003292] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | log_loss | 0.006540 | [0.005179, 0.007823] | [0.005130, 0.008046] | 0.0052 | 0.0052 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 15810 | 0.0375 | [0.0247, 0.0509] | [0.0236, 0.0534] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 7536 | 0.0417 | [0.0317, 0.0513] | [0.0319, 0.0524] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 1247 | -0.0133 | [-0.0579, 0.0310] | [-0.0601, 0.0364] | 0.9399 | 0.9365 |
| m1_unconstrained_lgbm | platt | all | 17783 | 0.0348 | [0.0227, 0.0478] | [0.0211, 0.0500] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 7192 | 0.0420 | [0.0318, 0.0517] | [0.0317, 0.0533] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 1969 | -0.0107 | [-0.0485, 0.0268] | [-0.0496, 0.0311] | 0.9442 | 0.9148 |
| m1_unconstrained_lgbm | beta | all | 89512 | -0.0121 | [-0.0179, -0.0067] | [-0.0175, -0.0069] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 28046 | 0.0007 | [-0.0069, 0.0070] | [-0.0065, 0.0072] | 0.6594 | 0.5942 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 2492 | -0.0354 | [-0.0679, -0.0021] | [-0.0626, -0.0056] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | all | 26594 | 0.0211 | [0.0118, 0.0306] | [0.0112, 0.0312] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 9067 | 0.0386 | [0.0304, 0.0469] | [0.0296, 0.0478] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 2677 | -0.0249 | [-0.0538, 0.0029] | [-0.0510, 0.0025] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | all | 12904 | 0.0363 | [0.0221, 0.0509] | [0.0214, 0.0525] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 3582 | 0.0631 | [0.0500, 0.0761] | [0.0505, 0.0764] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 13 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 1810 | -0.0087 | [-0.0423, 0.0270] | [-0.0427, 0.0270] | 0.9005 | 0.8930 |
| m2_monotonic_lgbm | temperature | all | 17893 | 0.0349 | [0.0231, 0.0468] | [0.0222, 0.0486] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 9195 | 0.0388 | [0.0295, 0.0476] | [0.0299, 0.0483] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 1349 | -0.0014 | [-0.0444, 0.0477] | [-0.0468, 0.0478] | 0.7428 | 0.7225 |
| m2_monotonic_lgbm | platt | all | 19950 | 0.0325 | [0.0214, 0.0440] | [0.0196, 0.0463] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | p>=0.80 | 8895 | 0.0387 | [0.0291, 0.0479] | [0.0296, 0.0485] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 1984 | -0.0132 | [-0.0495, 0.0251] | [-0.0517, 0.0260] | 0.9976 | 0.9538 |
| m2_monotonic_lgbm | beta | all | 88250 | -0.0111 | [-0.0169, -0.0059] | [-0.0163, -0.0063] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | p>=0.80 | 28781 | 0.0016 | [-0.0062, 0.0078] | [-0.0059, 0.0083] | 0.5581 | 0.5005 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 2280 | -0.0274 | [-0.0556, 0.0012] | [-0.0580, 0.0033] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | all | 26587 | 0.0248 | [0.0157, 0.0332] | [0.0149, 0.0348] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 8822 | 0.0422 | [0.0334, 0.0508] | [0.0333, 0.0517] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 3550 | -0.0280 | [-0.0546, -0.0009] | [-0.0528, -0.0016] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | all | 15421 | 0.0345 | [0.0225, 0.0464] | [0.0207, 0.0487] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 4904 | 0.0570 | [0.0451, 0.0684] | [0.0453, 0.0696] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 13 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 2561 | -0.0184 | [-0.0469, 0.0106] | [-0.0467, 0.0111] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | all | 41587 | -0.0110 | [-0.0179, -0.0044] | [-0.0183, -0.0035] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | p>=0.80 | 22357 | 0.0024 | [-0.0018, 0.0059] | [-0.0012, 0.0063] | 0.2525 | 0.1797 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 9919 | -0.0913 | [-0.1141, -0.0697] | [-0.1144, -0.0692] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | all | 104137 | -0.0413 | [-0.0449, -0.0378] | [-0.0448, -0.0380] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | p>=0.80 | 18840 | 0.0014 | [-0.0026, 0.0049] | [-0.0023, 0.0051] | 0.4062 | 0.3559 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 8816 | -0.1146 | [-0.1382, -0.0908] | [-0.1390, -0.0910] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | all | 89359 | -0.0205 | [-0.0282, -0.0134] | [-0.0280, -0.0135] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | p>=0.80 | 27236 | 0.0134 | [0.0036, 0.0215] | [0.0045, 0.0221] | 0.0163 | 0.0052 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 8997 | -0.0974 | [-0.1154, -0.0796] | [-0.1171, -0.0792] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | all | 71882 | -0.0146 | [-0.0232, -0.0069] | [-0.0231, -0.0064] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 24152 | 0.0210 | [0.0113, 0.0288] | [0.0127, 0.0287] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 13186 | -0.0937 | [-0.1100, -0.0777] | [-0.1101, -0.0766] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 59886 | -0.0131 | [-0.0221, -0.0048] | [-0.0229, -0.0036] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 18742 | 0.0268 | [0.0166, 0.0357] | [0.0178, 0.0351] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 12046 | -0.0945 | [-0.1111, -0.0771] | [-0.1136, -0.0755] | 1.0000 | 1.0000 |

## NBA / F2 (train rows=515201, test n=255624, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 255624 | 0.160050 | 0.485168 | 0.006377 | 0.7516 | 0.7499 |
| market | market | p>=0.80 | 113633 | 0.083943 | 0.300916 | 0.008701 | 0.9118 | 0.9043 |
| market | market | 0.40-0.60 | 57589 | 0.246335 | 0.685781 | 0.004886 | 0.5187 | 0.5198 |
| m1_unconstrained_lgbm | temperature | all | 255624 | 0.159705 | 0.482876 | 0.002918 | 0.7489 | 0.7499 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 114643 | 0.083579 | 0.297036 | 0.002160 | 0.9064 | 0.9043 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 29 | 0.185376 | 0.559165 | 0.066272 | 0.1751 | 0.2414 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 56310 | 0.246646 | 0.686408 | 0.004777 | 0.5186 | 0.5234 |
| m1_unconstrained_lgbm | platt | all | 255624 | 0.159707 | 0.482853 | 0.002899 | 0.7528 | 0.7499 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 115396 | 0.083986 | 0.298099 | 0.001246 | 0.9050 | 0.9037 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 22 | 0.175182 | 0.534076 | 0.044443 | 0.1828 | 0.2273 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 54421 | 0.246975 | 0.687072 | 0.006635 | 0.5226 | 0.5160 |
| m1_unconstrained_lgbm | beta | all | 255624 | 0.161662 | 0.490997 | 0.032848 | 0.7534 | 0.7499 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 137611 | 0.099989 | 0.345647 | 0.022716 | 0.8732 | 0.8829 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 728 | 0.249523 | 0.737173 | 0.172665 | 0.1529 | 0.3255 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 37349 | 0.249611 | 0.692387 | 0.024111 | 0.5147 | 0.5173 |
| m1_unconstrained_lgbm | isotonic | all | 255624 | 0.160017 | 0.483698 | 0.007597 | 0.7530 | 0.7499 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 128485 | 0.092577 | 0.320844 | 0.001525 | 0.8934 | 0.8918 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 321 | 0.239940 | 0.722125 | 0.150046 | 0.1739 | 0.3240 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 57933 | 0.246995 | 0.687116 | 0.013843 | 0.5220 | 0.5211 |
| m1_unconstrained_lgbm | venn_abers | all | 255624 | 0.160075 | 0.484237 | 0.009997 | 0.7411 | 0.7499 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 125836 | 0.090978 | 0.317560 | 0.010144 | 0.8841 | 0.8943 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 320 | 0.242341 | 0.700285 | 0.155335 | 0.1665 | 0.3219 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 57943 | 0.247047 | 0.687223 | 0.012955 | 0.5107 | 0.5211 |
| m2_monotonic_lgbm | temperature | all | 255624 | 0.159700 | 0.482876 | 0.002603 | 0.7488 | 0.7499 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 114591 | 0.083524 | 0.296929 | 0.001696 | 0.9060 | 0.9043 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 27 | 0.172834 | 0.529387 | 0.040606 | 0.1816 | 0.2222 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 56307 | 0.246659 | 0.686434 | 0.004289 | 0.5187 | 0.5230 |
| m2_monotonic_lgbm | platt | all | 255624 | 0.159703 | 0.482859 | 0.002639 | 0.7525 | 0.7499 |
| m2_monotonic_lgbm | platt | p>=0.80 | 115307 | 0.083900 | 0.297913 | 0.000803 | 0.9047 | 0.9038 |
| m2_monotonic_lgbm | platt | p<=0.20 | 15 | 0.158449 | 0.495205 | 0.015358 | 0.1846 | 0.2000 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 54506 | 0.247026 | 0.687174 | 0.007291 | 0.5225 | 0.5152 |
| m2_monotonic_lgbm | beta | all | 255624 | 0.161629 | 0.490887 | 0.032419 | 0.7532 | 0.7499 |
| m2_monotonic_lgbm | beta | p>=0.80 | 137404 | 0.099721 | 0.344981 | 0.022216 | 0.8733 | 0.8834 |
| m2_monotonic_lgbm | beta | p<=0.20 | 674 | 0.248252 | 0.731903 | 0.169624 | 0.1553 | 0.3249 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 37473 | 0.249515 | 0.692193 | 0.022671 | 0.5143 | 0.5187 |
| m2_monotonic_lgbm | isotonic | all | 255624 | 0.159983 | 0.483623 | 0.007091 | 0.7528 | 0.7499 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 125988 | 0.091035 | 0.316811 | 0.000887 | 0.8949 | 0.8940 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 505 | 0.234835 | 0.697506 | 0.134857 | 0.1840 | 0.3188 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 57353 | 0.246967 | 0.687059 | 0.011915 | 0.5215 | 0.5209 |
| m2_monotonic_lgbm | venn_abers | all | 255624 | 0.160015 | 0.483912 | 0.009644 | 0.7409 | 0.7499 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 114880 | 0.083867 | 0.298469 | 0.011495 | 0.8926 | 0.9041 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 238 | 0.235055 | 0.682716 | 0.144389 | 0.1665 | 0.3109 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 57340 | 0.246987 | 0.687098 | 0.009952 | 0.5114 | 0.5209 |
| m3_quantile_gbdt | temperature | all | 255624 | 0.163622 | 0.517027 | 0.035116 | 0.7185 | 0.7499 |
| m3_quantile_gbdt | temperature | p>=0.80 | 83029 | 0.067954 | 0.327766 | 0.032644 | 0.9060 | 0.9271 |
| m3_quantile_gbdt | temperature | p<=0.20 | 6 | 0.654149 | 1.823911 | 0.706399 | 0.1269 | 0.8333 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 66736 | 0.246022 | 0.685149 | 0.018895 | 0.5225 | 0.5414 |
| m3_quantile_gbdt | platt | all | 255624 | 0.164900 | 0.510606 | 0.047904 | 0.7517 | 0.7499 |
| m3_quantile_gbdt | platt | p>=0.80 | 81485 | 0.068095 | 0.300774 | 0.052606 | 0.8959 | 0.9285 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 25252 | 0.257192 | 0.707695 | 0.091964 | 0.5652 | 0.4732 |
| m3_quantile_gbdt | beta | all | 255624 | 0.164195 | 0.497365 | 0.029499 | 0.7522 | 0.7499 |
| m3_quantile_gbdt | beta | p>=0.80 | 134342 | 0.101450 | 0.349657 | 0.012973 | 0.8681 | 0.8811 |
| m3_quantile_gbdt | beta | p<=0.20 | 601 | 0.343258 | 1.017017 | 0.299906 | 0.1510 | 0.4509 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 34955 | 0.250326 | 0.693834 | 0.028636 | 0.5171 | 0.5198 |
| m3_quantile_gbdt | isotonic | all | 255624 | 0.162238 | 0.491119 | 0.004300 | 0.7515 | 0.7499 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 112519 | 0.086032 | 0.305120 | 0.001128 | 0.9018 | 0.9014 |
| m3_quantile_gbdt | isotonic | p<=0.20 | 41 | 0.679867 | 9.165464 | 0.678987 | 0.0039 | 0.6829 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 57952 | 0.247555 | 0.688246 | 0.007508 | 0.5267 | 0.5253 |
| m3_quantile_gbdt | venn_abers | all | 255624 | 0.162266 | 0.490014 | 0.008006 | 0.7419 | 0.7499 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 103105 | 0.079720 | 0.288369 | 0.005931 | 0.9040 | 0.9099 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 63063 | 0.246809 | 0.686742 | 0.011385 | 0.5210 | 0.5324 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.000345 | [-0.000416, -0.000274] | [-0.000420, -0.000272] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.002292 | [-0.002603, -0.001980] | [-0.002612, -0.001967] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | brier | -0.000344 | [-0.000416, -0.000273] | [-0.000419, -0.000268] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | log_loss | -0.002315 | [-0.002633, -0.001998] | [-0.002644, -0.001972] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | brier | 0.001612 | [0.001408, 0.001806] | [0.001417, 0.001819] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | log_loss | 0.005830 | [0.005076, 0.006616] | [0.005034, 0.006601] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | brier | -0.000033 | [-0.000126, 0.000062] | [-0.000133, 0.000066] | 0.7231 | 0.7298 |
| m1_unconstrained_lgbm | isotonic | log_loss | -0.001469 | [-0.001861, -0.001089] | [-0.001853, -0.001082] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | brier | 0.000025 | [-0.000070, 0.000128] | [-0.000074, 0.000124] | 0.8402 | 0.8303 |
| m1_unconstrained_lgbm | venn_abers | log_loss | -0.000931 | [-0.001430, -0.000425] | [-0.001486, -0.000420] | 0.0095 | 0.0052 |
| m2_monotonic_lgbm | temperature | brier | -0.000351 | [-0.000418, -0.000284] | [-0.000423, -0.000282] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | log_loss | -0.002292 | [-0.002592, -0.002001] | [-0.002608, -0.001970] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | brier | -0.000347 | [-0.000416, -0.000280] | [-0.000420, -0.000272] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | log_loss | -0.002309 | [-0.002621, -0.002009] | [-0.002639, -0.001973] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | brier | 0.001579 | [0.001380, 0.001769] | [0.001388, 0.001782] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | log_loss | 0.005719 | [0.004969, 0.006502] | [0.004944, 0.006472] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | brier | -0.000067 | [-0.000156, 0.000030] | [-0.000172, 0.000036] | 0.2870 | 0.3389 |
| m2_monotonic_lgbm | isotonic | log_loss | -0.001544 | [-0.001916, -0.001173] | [-0.001926, -0.001171] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | brier | -0.000035 | [-0.000122, 0.000062] | [-0.000133, 0.000060] | 0.6800 | 0.6971 |
| m2_monotonic_lgbm | venn_abers | log_loss | -0.001256 | [-0.001726, -0.000794] | [-0.001739, -0.000771] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | brier | 0.003571 | [0.003132, 0.004011] | [0.003096, 0.004096] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | log_loss | 0.031859 | [0.029633, 0.033852] | [0.029676, 0.034278] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | brier | 0.004849 | [0.004508, 0.005167] | [0.004485, 0.005244] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | log_loss | 0.025438 | [0.023857, 0.026775] | [0.023938, 0.027146] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | brier | 0.004145 | [0.003613, 0.004660] | [0.003615, 0.004701] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | log_loss | 0.012198 | [0.010737, 0.013569] | [0.010779, 0.013780] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | brier | 0.002188 | [0.001724, 0.002596] | [0.001728, 0.002677] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | log_loss | 0.005952 | [0.004438, 0.007472] | [0.004562, 0.007581] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | brier | 0.002216 | [0.001757, 0.002617] | [0.001748, 0.002716] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | log_loss | 0.004846 | [0.003613, 0.005970] | [0.003597, 0.006194] | 0.0052 | 0.0052 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 21109 | 0.0329 | [0.0249, 0.0413] | [0.0248, 0.0418] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 11495 | 0.0364 | [0.0291, 0.0438] | [0.0299, 0.0433] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 1086 | 0.0141 | [-0.0213, 0.0530] | [-0.0279, 0.0589] | 0.3587 | 0.4321 |
| m1_unconstrained_lgbm | platt | all | 29258 | 0.0262 | [0.0175, 0.0351] | [0.0166, 0.0346] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 11080 | 0.0380 | [0.0300, 0.0462] | [0.0313, 0.0453] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 2942 | -0.0258 | [-0.0517, -0.0015] | [-0.0504, -0.0027] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | all | 112371 | -0.0151 | [-0.0193, -0.0104] | [-0.0200, -0.0100] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 48054 | -0.0074 | [-0.0125, -0.0023] | [-0.0126, -0.0018] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 3901 | -0.0520 | [-0.0730, -0.0301] | [-0.0747, -0.0294] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | all | 52250 | 0.0014 | [-0.0043, 0.0071] | [-0.0049, 0.0076] | 0.4443 | 0.5090 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 20063 | 0.0178 | [0.0112, 0.0245] | [0.0118, 0.0239] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 6895 | -0.0204 | [-0.0343, -0.0059] | [-0.0367, -0.0047] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | all | 29123 | 0.0112 | [0.0034, 0.0191] | [0.0032, 0.0194] | 0.0119 | 0.0075 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 11817 | 0.0310 | [0.0221, 0.0406] | [0.0226, 0.0395] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 3835 | -0.0242 | [-0.0463, -0.0000] | [-0.0472, -0.0019] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | temperature | all | 20277 | 0.0326 | [0.0232, 0.0416] | [0.0228, 0.0425] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 10369 | 0.0404 | [0.0323, 0.0485] | [0.0330, 0.0474] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 1293 | -0.0162 | [-0.0448, 0.0098] | [-0.0508, 0.0174] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | platt | all | 26590 | 0.0319 | [0.0224, 0.0406] | [0.0230, 0.0412] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | p>=0.80 | 10106 | 0.0409 | [0.0326, 0.0495] | [0.0333, 0.0481] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 2743 | -0.0026 | [-0.0301, 0.0237] | [-0.0286, 0.0235] | 0.8095 | 0.8004 |
| m2_monotonic_lgbm | beta | all | 112476 | -0.0150 | [-0.0194, -0.0102] | [-0.0200, -0.0098] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | p>=0.80 | 47669 | -0.0068 | [-0.0120, -0.0017] | [-0.0120, -0.0011] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 3880 | -0.0359 | [-0.0586, -0.0133] | [-0.0605, -0.0118] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | all | 52392 | 0.0024 | [-0.0037, 0.0083] | [-0.0045, 0.0090] | 0.3545 | 0.3989 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 17468 | 0.0199 | [0.0123, 0.0277] | [0.0133, 0.0266] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 6369 | -0.0324 | [-0.0474, -0.0182] | [-0.0497, -0.0150] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | all | 22463 | 0.0217 | [0.0115, 0.0317] | [0.0123, 0.0320] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 5559 | 0.0533 | [0.0407, 0.0663] | [0.0412, 0.0641] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 3177 | -0.0239 | [-0.0516, 0.0015] | [-0.0507, 0.0020] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | all | 47811 | -0.0108 | [-0.0173, -0.0038] | [-0.0176, -0.0037] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | p>=0.80 | 25339 | 0.0034 | [-0.0001, 0.0075] | [-0.0006, 0.0076] | 0.0676 | 0.1162 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 8865 | -0.0763 | [-0.0974, -0.0544] | [-0.0998, -0.0530] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | all | 101427 | -0.0354 | [-0.0395, -0.0311] | [-0.0396, -0.0311] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | p>=0.80 | 23249 | 0.0026 | [-0.0011, 0.0066] | [-0.0015, 0.0068] | 0.1585 | 0.1987 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 18387 | -0.1233 | [-0.1382, -0.1092] | [-0.1382, -0.1083] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | all | 95731 | -0.0174 | [-0.0237, -0.0108] | [-0.0237, -0.0108] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | p>=0.80 | 37121 | 0.0042 | [-0.0032, 0.0115] | [-0.0025, 0.0112] | 0.2096 | 0.2049 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 7934 | -0.0815 | [-0.1012, -0.0613] | [-0.1016, -0.0609] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | all | 78698 | -0.0138 | [-0.0206, -0.0063] | [-0.0207, -0.0068] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 32417 | 0.0118 | [0.0057, 0.0186] | [0.0058, 0.0179] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 13758 | -0.0888 | [-0.1038, -0.0716] | [-0.1064, -0.0703] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 64014 | -0.0105 | [-0.0182, -0.0029] | [-0.0180, -0.0024] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 25421 | 0.0173 | [0.0110, 0.0242] | [0.0111, 0.0234] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 10792 | -0.0844 | [-0.1023, -0.0654] | [-0.1055, -0.0641] | 1.0000 | 1.0000 |

## NFL / F1 (train rows=25258, test n=27136, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 27136 | 0.241271 | 0.675121 | 0.009246 | 0.5000 | 0.5000 |
| market | market | p>=0.80 | 24 | 0.050492 | 0.226685 | 0.106215 | 0.8521 | 0.9583 |
| market | market | p<=0.20 | 24 | 0.050492 | 0.226685 | 0.106215 | 0.1479 | 0.0417 |
| market | market | 0.40-0.60 | 21888 | 0.249204 | 0.691555 | 0.007907 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | temperature | all | 27136 | 0.239647 | 0.671868 | 0.025937 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 10 | 0.028653 | 0.184131 | 0.167894 | 0.8321 | 1.0000 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 9 | 0.029136 | 0.185961 | 0.169438 | 0.1694 | 0.0000 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 22566 | 0.246988 | 0.687100 | 0.020406 | 0.4998 | 0.4998 |
| m1_unconstrained_lgbm | platt | all | 27136 | 0.239646 | 0.671867 | 0.025819 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 10 | 0.028643 | 0.184095 | 0.167865 | 0.8321 | 1.0000 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 9 | 0.029123 | 0.185917 | 0.169401 | 0.1694 | 0.0000 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 22565 | 0.246983 | 0.687089 | 0.020297 | 0.4998 | 0.4998 |
| m1_unconstrained_lgbm | beta | all | 27136 | 0.240025 | 0.672678 | 0.029763 | 0.4999 | 0.5000 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 28 | 0.049100 | 0.226062 | 0.123978 | 0.1597 | 0.0357 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 22748 | 0.246972 | 0.687068 | 0.023653 | 0.5058 | 0.5011 |
| m1_unconstrained_lgbm | isotonic | all | 27136 | 0.240165 | 0.691406 | 0.018788 | 0.5005 | 0.5000 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 159 | 0.194968 | 2.693591 | 0.194968 | 1.0000 | 0.8050 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 230 | 0.185576 | 1.272690 | 0.139330 | 0.0781 | 0.2174 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 22906 | 0.247225 | 0.687581 | 0.014704 | 0.5009 | 0.4993 |
| m1_unconstrained_lgbm | venn_abers | all | 27136 | 0.239967 | 0.672492 | 0.016987 | 0.4837 | 0.5000 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 112 | 0.117996 | 0.400935 | 0.054762 | 0.8113 | 0.8661 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 86 | 0.093450 | 0.344451 | 0.097463 | 0.1905 | 0.0930 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 20884 | 0.247814 | 0.688765 | 0.011829 | 0.4981 | 0.5099 |
| m2_monotonic_lgbm | temperature | all | 27136 | 0.239089 | 0.670705 | 0.024471 | 0.5002 | 0.5000 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 9 | 0.025700 | 0.173131 | 0.158661 | 0.8413 | 1.0000 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 8 | 0.026665 | 0.177027 | 0.161991 | 0.1620 | 0.0000 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 22450 | 0.246696 | 0.686509 | 0.017868 | 0.5001 | 0.5003 |
| m2_monotonic_lgbm | platt | all | 27136 | 0.239089 | 0.670705 | 0.024910 | 0.5004 | 0.5000 |
| m2_monotonic_lgbm | platt | p>=0.80 | 9 | 0.025672 | 0.173030 | 0.158576 | 0.8414 | 1.0000 |
| m2_monotonic_lgbm | platt | p<=0.20 | 8 | 0.026692 | 0.177126 | 0.162073 | 0.1621 | 0.0000 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 22450 | 0.246696 | 0.686509 | 0.018398 | 0.5002 | 0.5002 |
| m2_monotonic_lgbm | beta | all | 27136 | 0.239481 | 0.671545 | 0.029855 | 0.5004 | 0.5000 |
| m2_monotonic_lgbm | beta | p<=0.20 | 58 | 0.072094 | 0.284790 | 0.094703 | 0.1637 | 0.0690 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 22653 | 0.246647 | 0.686410 | 0.023215 | 0.5064 | 0.5016 |
| m2_monotonic_lgbm | isotonic | all | 27136 | 0.239710 | 0.693782 | 0.020353 | 0.5005 | 0.5000 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 178 | 0.174160 | 2.406215 | 0.174016 | 0.9999 | 0.8258 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 143 | 0.168013 | 2.320371 | 0.169416 | 0.0016 | 0.1678 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 22479 | 0.247355 | 0.687845 | 0.016642 | 0.5010 | 0.5001 |
| m2_monotonic_lgbm | venn_abers | all | 27136 | 0.239871 | 0.672245 | 0.023427 | 0.4780 | 0.5000 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 143 | 0.139992 | 0.452851 | 0.046337 | 0.8785 | 0.8322 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 106 | 0.118989 | 0.398995 | 0.071249 | 0.1637 | 0.1415 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 22758 | 0.247346 | 0.687826 | 0.020892 | 0.4810 | 0.5018 |
| m3_quantile_gbdt | temperature | all | 27136 | 0.243772 | 0.680672 | 0.009633 | 0.5001 | 0.5000 |
| m3_quantile_gbdt | temperature | p>=0.80 | 5 | 0.199357 | 1.287086 | 0.198386 | 0.9984 | 0.8000 |
| m3_quantile_gbdt | temperature | p<=0.20 | 5 | 0.199357 | 1.287086 | 0.198386 | 0.0016 | 0.2000 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 23934 | 0.247826 | 0.688775 | 0.004495 | 0.5000 | 0.4997 |
| m3_quantile_gbdt | platt | all | 27136 | 0.243772 | 0.680671 | 0.009774 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | platt | p>=0.80 | 5 | 0.199357 | 1.287122 | 0.198386 | 0.9984 | 0.8000 |
| m3_quantile_gbdt | platt | p<=0.20 | 5 | 0.199357 | 1.287210 | 0.198387 | 0.0016 | 0.2000 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 23933 | 0.247821 | 0.688766 | 0.004681 | 0.4999 | 0.4997 |
| m3_quantile_gbdt | beta | all | 27136 | 0.244122 | 0.681481 | 0.007207 | 0.4989 | 0.5000 |
| m3_quantile_gbdt | beta | p<=0.20 | 110 | 0.121630 | 0.487809 | 0.051778 | 0.1700 | 0.1364 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 24643 | 0.247514 | 0.688148 | 0.001525 | 0.5073 | 0.5064 |
| m3_quantile_gbdt | isotonic | all | 27136 | 0.243963 | 0.687860 | 0.006333 | 0.5003 | 0.5000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 88 | 0.126452 | 1.511653 | 0.140985 | 0.9747 | 0.8750 |
| m3_quantile_gbdt | isotonic | p<=0.20 | 88 | 0.127003 | 1.526611 | 0.141113 | 0.0236 | 0.1250 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 23971 | 0.248065 | 0.689257 | 0.002929 | 0.5007 | 0.5001 |
| m3_quantile_gbdt | venn_abers | all | 27136 | 0.243893 | 0.680642 | 0.012193 | 0.4882 | 0.5000 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 23180 | 0.248422 | 0.689981 | 0.009146 | 0.4953 | 0.5044 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.001624 | [-0.002220, -0.000955] | [-0.002365, -0.000921] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.003253 | [-0.004574, -0.001787] | [-0.004889, -0.001702] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | brier | -0.001624 | [-0.002220, -0.000955] | [-0.002366, -0.000922] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | log_loss | -0.003254 | [-0.004576, -0.001789] | [-0.004891, -0.001703] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | brier | -0.001246 | [-0.001856, -0.000572] | [-0.001986, -0.000531] | 0.0052 | 0.0095 |
| m1_unconstrained_lgbm | beta | log_loss | -0.002443 | [-0.003789, -0.000976] | [-0.004067, -0.000909] | 0.0095 | 0.0095 |
| m1_unconstrained_lgbm | isotonic | brier | -0.001106 | [-0.001804, -0.000380] | [-0.001915, -0.000353] | 0.0052 | 0.0226 |
| m1_unconstrained_lgbm | isotonic | log_loss | 0.016286 | [0.006828, 0.026203] | [0.008370, 0.024223] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | brier | -0.001304 | [-0.001888, -0.000693] | [-0.002092, -0.000596] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | log_loss | -0.002629 | [-0.003909, -0.001290] | [-0.004321, -0.001098] | 0.0052 | 0.0095 |
| m2_monotonic_lgbm | temperature | brier | -0.002182 | [-0.002961, -0.001377] | [-0.003089, -0.001352] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | log_loss | -0.004416 | [-0.006064, -0.002686] | [-0.006310, -0.002583] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | brier | -0.002182 | [-0.002961, -0.001377] | [-0.003089, -0.001352] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | log_loss | -0.004416 | [-0.006064, -0.002686] | [-0.006310, -0.002583] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | brier | -0.001789 | [-0.002558, -0.000992] | [-0.002684, -0.000929] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | log_loss | -0.003576 | [-0.005228, -0.001847] | [-0.005474, -0.001708] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | brier | -0.001561 | [-0.002369, -0.000762] | [-0.002440, -0.000727] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | log_loss | 0.018661 | [0.007737, 0.028754] | [0.009976, 0.027880] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | brier | -0.001399 | [-0.002186, -0.000569] | [-0.002324, -0.000484] | 0.0052 | 0.0184 |
| m2_monotonic_lgbm | venn_abers | log_loss | -0.002876 | [-0.004567, -0.001000] | [-0.004908, -0.000935] | 0.0052 | 0.0226 |
| m3_quantile_gbdt | temperature | brier | 0.002502 | [0.000447, 0.004666] | [0.000417, 0.004606] | 0.0715 | 0.0636 |
| m3_quantile_gbdt | temperature | log_loss | 0.005551 | [0.000953, 0.010390] | [0.001028, 0.010150] | 0.0598 | 0.0559 |
| m3_quantile_gbdt | platt | brier | 0.002502 | [0.000447, 0.004666] | [0.000417, 0.004606] | 0.0715 | 0.0636 |
| m3_quantile_gbdt | platt | log_loss | 0.005551 | [0.000953, 0.010390] | [0.001028, 0.010149] | 0.0598 | 0.0559 |
| m3_quantile_gbdt | beta | brier | 0.002851 | [0.000908, 0.004864] | [0.000810, 0.004870] | 0.0140 | 0.0226 |
| m3_quantile_gbdt | beta | log_loss | 0.006360 | [0.002075, 0.010949] | [0.001934, 0.010847] | 0.0095 | 0.0095 |
| m3_quantile_gbdt | isotonic | brier | 0.002693 | [0.000031, 0.005336] | [0.000366, 0.004988] | 0.1055 | 0.0559 |
| m3_quantile_gbdt | isotonic | log_loss | 0.012739 | [0.004189, 0.022046] | [0.005339, 0.019700] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | brier | 0.002623 | [0.000240, 0.004931] | [0.000424, 0.004743] | 0.0754 | 0.0436 |
| m3_quantile_gbdt | venn_abers | log_loss | 0.005521 | [0.000405, 0.010491] | [0.000890, 0.010000] | 0.0754 | 0.0518 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 1499 | 0.0085 | [-0.0778, 0.0743] | [-0.0753, 0.0913] | 0.6542 | 0.6025 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 9 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 275 | 0.1842 | [0.0390, 0.3073] | [0.0424, 0.3238] | 0.0184 | 0.0206 |
| m1_unconstrained_lgbm | platt | all | 1497 | 0.0100 | [-0.0771, 0.0765] | [-0.0741, 0.0927] | 0.6426 | 0.5893 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 9 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 275 | 0.1842 | [0.0390, 0.3073] | [0.0424, 0.3238] | 0.0184 | 0.0206 |
| m1_unconstrained_lgbm | beta | all | 903 | 0.1212 | [0.0275, 0.2110] | [0.0153, 0.2217] | 0.0163 | 0.0292 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 6 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 298 | 0.1684 | [0.0357, 0.2867] | [0.0255, 0.3062] | 0.0184 | 0.0163 |
| m1_unconstrained_lgbm | isotonic | all | 1933 | 0.0613 | [0.0095, 0.1071] | [0.0050, 0.1208] | 0.0248 | 0.0436 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 159 | -0.0451 | [-0.1448, 0.0459] | [-0.1229, 0.0252] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 1015 | 0.0823 | [0.0266, 0.1406] | [0.0154, 0.1505] | 0.0075 | 0.0184 |
| m1_unconstrained_lgbm | venn_abers | all | 266 | 0.0672 | [-0.0649, 0.2046] | [-0.0904, 0.2183] | 0.2887 | 0.3559 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 12 | -0.0733 | [-0.4472, 0.2377] | [-0.4403, 0.2291] | 0.8812 | 0.8880 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 14 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 72 | 0.3051 | [0.0501, 0.5164] | [0.0788, 0.5241] | 0.0226 | 0.0140 |
| m2_monotonic_lgbm | temperature | all | 1902 | 0.1502 | [0.0804, 0.2176] | [0.0772, 0.2258] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 7 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 731 | 0.2875 | [0.1855, 0.3882] | [0.1867, 0.3853] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | all | 1915 | 0.1450 | [0.0740, 0.2123] | [0.0709, 0.2221] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | p<=0.20 | 7 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 735 | 0.2794 | [0.1757, 0.3811] | [0.1755, 0.3786] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | all | 1491 | 0.2174 | [0.1305, 0.3012] | [0.1382, 0.3039] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | p<=0.20 | 7 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 872 | 0.2821 | [0.1756, 0.3799] | [0.1858, 0.3764] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | all | 2007 | 0.0981 | [0.0438, 0.1534] | [0.0397, 0.1559] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 178 | -0.0119 | [-0.0952, 0.0676] | [-0.0839, 0.0516] | 0.7955 | 0.8453 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 986 | 0.1145 | [0.0335, 0.1999] | [0.0401, 0.1883] | 0.0075 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | all | 574 | 0.1310 | [0.0550, 0.2054] | [0.0414, 0.2210] | 0.0075 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 116 | -0.0183 | [-0.1205, 0.0765] | [-0.1138, 0.0735] | 0.8421 | 0.8748 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 8 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 136 | 0.4272 | [0.2493, 0.6036] | [0.2370, 0.6100] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | all | 5369 | -0.0034 | [-0.0485, 0.0420] | [-0.0477, 0.0399] | 0.7894 | 0.7803 |
| m3_quantile_gbdt | temperature | p>=0.80 | 5 | 0.1817 | [-0.5236, 0.6309] | [-1.0000, 0.6513] | 0.4540 | 0.4710 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 4056 | -0.0597 | [-0.1049, -0.0158] | [-0.1064, -0.0167] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | all | 5365 | -0.0033 | [-0.0489, 0.0423] | [-0.0477, 0.0397] | 0.7894 | 0.7844 |
| m3_quantile_gbdt | platt | p>=0.80 | 5 | 0.1817 | [-0.5236, 0.6309] | [-1.0000, 0.6513] | 0.4540 | 0.4710 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 4051 | -0.0596 | [-0.1047, -0.0159] | [-0.1063, -0.0168] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | all | 5257 | -0.0072 | [-0.0505, 0.0345] | [-0.0523, 0.0346] | 0.8750 | 0.8402 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 4419 | -0.0457 | [-0.0921, -0.0004] | [-0.0903, -0.0026] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | all | 5446 | -0.0054 | [-0.0520, 0.0402] | [-0.0472, 0.0339] | 0.8389 | 0.8095 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 88 | 0.2785 | [0.0856, 0.4237] | [0.1252, 0.4123] | 0.0184 | 0.0052 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 4218 | -0.0597 | [-0.1046, -0.0151] | [-0.1033, -0.0189] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 4477 | 0.0028 | [-0.0509, 0.0518] | [-0.0480, 0.0492] | 0.7067 | 0.6725 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 3153 | -0.0745 | [-0.1287, -0.0229] | [-0.1245, -0.0272] | 1.0000 | 1.0000 |

## NFL / F2 (train rows=52394, test n=29168, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 29168 | 0.247672 | 0.688439 | 0.009916 | 0.5000 | 0.5000 |
| market | market | p>=0.80 | 6 | 0.155247 | 0.524030 | 0.273973 | 0.8606 | 0.8333 |
| market | market | p<=0.20 | 6 | 0.155247 | 0.524030 | 0.273973 | 0.1394 | 0.1667 |
| market | market | 0.40-0.60 | 27620 | 0.248906 | 0.690954 | 0.009478 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | temperature | all | 29168 | 0.246451 | 0.685965 | 0.008572 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 7 | 0.137726 | 0.484208 | 0.224767 | 0.8664 | 0.8571 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 7 | 0.137040 | 0.477457 | 0.254725 | 0.1380 | 0.1429 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 27112 | 0.248020 | 0.689176 | 0.008519 | 0.4997 | 0.4997 |
| m1_unconstrained_lgbm | platt | all | 29168 | 0.246451 | 0.685965 | 0.008460 | 0.5001 | 0.5000 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 7 | 0.137722 | 0.484230 | 0.224726 | 0.8664 | 0.8571 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 7 | 0.137042 | 0.477471 | 0.254724 | 0.1380 | 0.1429 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 27111 | 0.248023 | 0.689183 | 0.008386 | 0.4998 | 0.4997 |
| m1_unconstrained_lgbm | beta | all | 29168 | 0.246549 | 0.686175 | 0.007017 | 0.5050 | 0.5000 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 13 | 0.090958 | 0.383985 | 0.186606 | 0.1323 | 0.0769 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 27364 | 0.248064 | 0.689264 | 0.006015 | 0.5062 | 0.5001 |
| m1_unconstrained_lgbm | isotonic | all | 29168 | 0.246563 | 0.686912 | 0.007757 | 0.5001 | 0.5000 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 25 | 0.136009 | 0.852891 | 0.042353 | 0.8824 | 0.8400 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 14 | 0.134286 | 1.197415 | 0.099999 | 0.1000 | 0.1429 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 27723 | 0.247831 | 0.688798 | 0.006481 | 0.4997 | 0.4995 |
| m1_unconstrained_lgbm | venn_abers | all | 29168 | 0.246606 | 0.686278 | 0.010288 | 0.4901 | 0.5000 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 10 | 0.098159 | 0.363937 | 0.206484 | 0.8753 | 0.9000 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 10 | 0.097085 | 0.352557 | 0.074365 | 0.1744 | 0.1000 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 28038 | 0.247752 | 0.688638 | 0.009394 | 0.4915 | 0.5009 |
| m2_monotonic_lgbm | temperature | all | 29168 | 0.246632 | 0.686330 | 0.004890 | 0.5005 | 0.5000 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 7 | 0.138161 | 0.482028 | 0.258998 | 0.8577 | 0.8571 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 8 | 0.124803 | 0.445941 | 0.246972 | 0.1445 | 0.1250 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 27218 | 0.248156 | 0.689450 | 0.004438 | 0.5004 | 0.5000 |
| m2_monotonic_lgbm | platt | all | 29168 | 0.246631 | 0.686330 | 0.004780 | 0.5004 | 0.5000 |
| m2_monotonic_lgbm | platt | p>=0.80 | 7 | 0.138164 | 0.482052 | 0.258993 | 0.8577 | 0.8571 |
| m2_monotonic_lgbm | platt | p<=0.20 | 8 | 0.124791 | 0.445944 | 0.246875 | 0.1444 | 0.1250 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 27215 | 0.248144 | 0.689425 | 0.004390 | 0.5003 | 0.4999 |
| m2_monotonic_lgbm | beta | all | 29168 | 0.246724 | 0.686530 | 0.006937 | 0.5052 | 0.5000 |
| m2_monotonic_lgbm | beta | p<=0.20 | 13 | 0.137283 | 0.492718 | 0.093331 | 0.1301 | 0.1538 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 27454 | 0.248167 | 0.689471 | 0.006005 | 0.5065 | 0.5005 |
| m2_monotonic_lgbm | isotonic | all | 29168 | 0.246822 | 0.687443 | 0.005066 | 0.5007 | 0.5000 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 8 | 0.125000 | 1.726940 | 0.124999 | 1.0000 | 0.8750 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 10 | 0.102000 | 1.402624 | 0.119999 | 0.0200 | 0.1000 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 27905 | 0.247935 | 0.689003 | 0.003956 | 0.5007 | 0.4996 |
| m2_monotonic_lgbm | venn_abers | all | 29168 | 0.246943 | 0.686973 | 0.011486 | 0.4887 | 0.5000 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 8 | 0.117885 | 0.413569 | 0.017150 | 0.8578 | 0.8750 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 23 | 0.142368 | 0.458699 | 0.008862 | 0.1651 | 0.1739 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 26265 | 0.248378 | 0.689895 | 0.010655 | 0.4951 | 0.5057 |
| m3_quantile_gbdt | temperature | all | 29168 | 0.243117 | 0.679396 | 0.011825 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | temperature | p>=0.80 | 44 | 0.111014 | 0.540213 | 0.091059 | 0.8408 | 0.8864 |
| m3_quantile_gbdt | temperature | p<=0.20 | 44 | 0.111014 | 0.540214 | 0.091066 | 0.1593 | 0.1136 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 25198 | 0.248553 | 0.690238 | 0.008210 | 0.5000 | 0.4999 |
| m3_quantile_gbdt | platt | all | 29168 | 0.243117 | 0.679396 | 0.011887 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | platt | p>=0.80 | 44 | 0.111017 | 0.540222 | 0.091079 | 0.8407 | 0.8864 |
| m3_quantile_gbdt | platt | p<=0.20 | 44 | 0.111010 | 0.540207 | 0.091041 | 0.1592 | 0.1136 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 25197 | 0.248556 | 0.690245 | 0.008266 | 0.5000 | 0.4999 |
| m3_quantile_gbdt | beta | all | 29168 | 0.243433 | 0.680029 | 0.012003 | 0.5023 | 0.5000 |
| m3_quantile_gbdt | beta | p<=0.20 | 129 | 0.158766 | 0.584918 | 0.043465 | 0.1503 | 0.1938 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 25611 | 0.248408 | 0.689947 | 0.006829 | 0.5082 | 0.5013 |
| m3_quantile_gbdt | isotonic | all | 29168 | 0.243063 | 0.678826 | 0.006034 | 0.5001 | 0.5000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 233 | 0.165278 | 0.514586 | 0.043410 | 0.8374 | 0.7940 |
| m3_quantile_gbdt | isotonic | p<=0.20 | 230 | 0.163887 | 0.510976 | 0.038401 | 0.1659 | 0.2043 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 23287 | 0.249540 | 0.692226 | 0.003323 | 0.4999 | 0.5001 |
| m3_quantile_gbdt | venn_abers | all | 29168 | 0.243397 | 0.679488 | 0.019144 | 0.4821 | 0.5000 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 125 | 0.160820 | 0.503280 | 0.018441 | 0.8184 | 0.8000 |
| m3_quantile_gbdt | venn_abers | p<=0.20 | 151 | 0.157334 | 0.497159 | 0.028005 | 0.1640 | 0.1921 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 24880 | 0.249048 | 0.691236 | 0.018277 | 0.4895 | 0.5078 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.001221 | [-0.001644, -0.000802] | [-0.001623, -0.000757] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.002474 | [-0.003339, -0.001624] | [-0.003296, -0.001525] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | brier | -0.001221 | [-0.001644, -0.000802] | [-0.001623, -0.000757] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | log_loss | -0.002475 | [-0.003340, -0.001624] | [-0.003297, -0.001525] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | brier | -0.001123 | [-0.001520, -0.000729] | [-0.001491, -0.000703] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | log_loss | -0.002264 | [-0.003056, -0.001476] | [-0.003009, -0.001418] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | brier | -0.001108 | [-0.001595, -0.000582] | [-0.001565, -0.000568] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | log_loss | -0.001528 | [-0.003076, 0.000455] | [-0.003092, 0.000618] | 0.2177 | 0.2551 |
| m1_unconstrained_lgbm | venn_abers | brier | -0.001066 | [-0.001583, -0.000533] | [-0.001524, -0.000545] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | log_loss | -0.002161 | [-0.003202, -0.001093] | [-0.003089, -0.001100] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | brier | -0.001040 | [-0.001403, -0.000657] | [-0.001397, -0.000622] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | log_loss | -0.002109 | [-0.002840, -0.001337] | [-0.002834, -0.001262] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | brier | -0.001040 | [-0.001403, -0.000657] | [-0.001397, -0.000622] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | log_loss | -0.002110 | [-0.002841, -0.001337] | [-0.002835, -0.001262] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | brier | -0.000948 | [-0.001301, -0.000583] | [-0.001276, -0.000569] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | log_loss | -0.001910 | [-0.002618, -0.001177] | [-0.002571, -0.001129] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | brier | -0.000850 | [-0.001247, -0.000393] | [-0.001254, -0.000352] | 0.0095 | 0.0095 |
| m2_monotonic_lgbm | isotonic | log_loss | -0.000997 | [-0.002466, 0.000970] | [-0.002440, 0.001046] | 0.4689 | 0.4744 |
| m2_monotonic_lgbm | venn_abers | brier | -0.000728 | [-0.001183, -0.000215] | [-0.001156, -0.000223] | 0.0140 | 0.0184 |
| m2_monotonic_lgbm | venn_abers | log_loss | -0.001467 | [-0.002386, -0.000427] | [-0.002348, -0.000435] | 0.0140 | 0.0226 |
| m3_quantile_gbdt | temperature | brier | -0.004555 | [-0.006354, -0.002920] | [-0.006522, -0.002648] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | log_loss | -0.009043 | [-0.013017, -0.005485] | [-0.013136, -0.005092] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | brier | -0.004555 | [-0.006354, -0.002920] | [-0.006522, -0.002648] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | log_loss | -0.009043 | [-0.013017, -0.005485] | [-0.013136, -0.005092] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | brier | -0.004239 | [-0.005938, -0.002701] | [-0.006103, -0.002435] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | log_loss | -0.008411 | [-0.012106, -0.005176] | [-0.012270, -0.004662] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | brier | -0.004609 | [-0.006681, -0.002765] | [-0.006759, -0.002375] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | log_loss | -0.009614 | [-0.014045, -0.005664] | [-0.014208, -0.004808] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | brier | -0.004274 | [-0.006217, -0.002568] | [-0.006285, -0.002220] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | log_loss | -0.008951 | [-0.013071, -0.005315] | [-0.013160, -0.004546] | 0.0052 | 0.0052 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 60 | 0.1296 | [-0.0424, 0.3001] | [-0.1291, 0.3437] | 0.1306 | 0.2303 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 60 | 0.1296 | [-0.0424, 0.3001] | [-0.1291, 0.3437] | 0.1306 | 0.2303 |
| m1_unconstrained_lgbm | platt | all | 61 | 0.1403 | [-0.0308, 0.3144] | [-0.1169, 0.3508] | 0.1125 | 0.2066 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 61 | 0.1403 | [-0.0308, 0.3144] | [-0.1169, 0.3508] | 0.1125 | 0.2066 |
| m1_unconstrained_lgbm | beta | all | 47 | 0.1144 | [-0.1450, 0.3732] | [-0.1282, 0.3316] | 0.2709 | 0.3175 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 47 | 0.1144 | [-0.1450, 0.3732] | [-0.1282, 0.3316] | 0.2709 | 0.3175 |
| m1_unconstrained_lgbm | isotonic | all | 413 | 0.0611 | [-0.0297, 0.1552] | [-0.0396, 0.1544] | 0.1751 | 0.1987 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 21 | 0.0267 | [-0.1957, 0.1982] | [-0.1744, 0.1988] | 0.5379 | 0.5676 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 272 | 0.0983 | [-0.0362, 0.2421] | [-0.0390, 0.2257] | 0.1503 | 0.1456 |
| m1_unconstrained_lgbm | venn_abers | all | 20 | 0.1633 | [-0.1928, 0.5340] | [-0.1987, 0.5345] | 0.3262 | 0.3175 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 5 | 0.1995 | [0.1299, 0.2535] | [0.1487, 0.2420] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 3 | 1.7435 | [-1.0000, 7.8838] | [-1.0000, 7.8838] | 0.4848 | 0.5253 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 12 | 0.0539 | [-0.4579, 0.5298] | [-0.4836, 0.5640] | 0.6436 | 0.6218 |
| m2_monotonic_lgbm | temperature | all | 42 | 0.1586 | [-0.0545, 0.3497] | [-0.1109, 0.4030] | 0.1325 | 0.2276 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 41 | 0.1463 | [-0.0682, 0.3361] | [-0.1290, 0.4007] | 0.1685 | 0.2580 |
| m2_monotonic_lgbm | platt | all | 41 | 0.1868 | [-0.0061, 0.3536] | [-0.0786, 0.4151] | 0.0636 | 0.1633 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 40 | 0.1751 | [-0.0245, 0.3412] | [-0.0959, 0.4109] | 0.0853 | 0.2003 |
| m2_monotonic_lgbm | beta | all | 31 | 0.1803 | [-0.1294, 0.4660] | [-0.1305, 0.4641] | 0.2193 | 0.2292 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 31 | 0.1803 | [-0.1294, 0.4660] | [-0.1305, 0.4641] | 0.2193 | 0.2292 |
| m2_monotonic_lgbm | isotonic | all | 485 | 0.0985 | [0.0420, 0.1604] | [0.0162, 0.1792] | 0.0052 | 0.0248 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 8 | -0.0338 | [-0.3948, 0.1555] | [-0.3789, 0.1557] | 0.7580 | 0.7549 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 315 | 0.1763 | [0.0825, 0.2842] | [0.0727, 0.2784] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | all | 60 | 0.0746 | [-0.0759, 0.2423] | [-0.1154, 0.2511] | 0.3204 | 0.3886 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 1 | 0.2354 | [0.2354, 0.2354] | [0.2354, 0.2354] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 23 | 0.3267 | [-0.0550, 0.6295] | [-0.0555, 0.6136] | 0.1162 | 0.1073 |
| m3_quantile_gbdt | temperature | all | 5043 | 0.0775 | [0.0433, 0.1123] | [0.0363, 0.1181] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | p>=0.80 | 44 | 0.5067 | [0.2797, 0.6724] | [0.2953, 0.6834] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 3322 | -0.0127 | [-0.0544, 0.0301] | [-0.0557, 0.0327] | 0.9246 | 0.9160 |
| m3_quantile_gbdt | platt | all | 5040 | 0.0771 | [0.0427, 0.1121] | [0.0359, 0.1176] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | p>=0.80 | 44 | 0.5067 | [0.2797, 0.6724] | [0.2953, 0.6834] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 3321 | -0.0130 | [-0.0549, 0.0297] | [-0.0554, 0.0326] | 0.9309 | 0.9168 |
| m3_quantile_gbdt | beta | all | 5291 | 0.0656 | [0.0294, 0.1030] | [0.0274, 0.1054] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 4033 | -0.0140 | [-0.0525, 0.0265] | [-0.0533, 0.0308] | 0.9519 | 0.9409 |
| m3_quantile_gbdt | isotonic | all | 4209 | 0.1085 | [0.0721, 0.1471] | [0.0638, 0.1456] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 233 | 0.3367 | [0.2080, 0.4603] | [0.1983, 0.4483] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 1528 | -0.0653 | [-0.1219, -0.0075] | [-0.1187, -0.0083] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 3444 | 0.1402 | [0.1008, 0.1800] | [0.0897, 0.1839] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 125 | 0.3482 | [0.1958, 0.5020] | [0.1647, 0.4935] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 2211 | 0.0586 | [0.0123, 0.1041] | [0.0017, 0.1133] | 0.0226 | 0.0477 |

## NHL / F1 (train rows=7962, test n=6016, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 6016 | 0.244220 | 0.681386 | 0.014634 | 0.5000 | 0.5000 |
| market | market | p>=0.80 | 6 | 0.127835 | 0.409901 | 0.012332 | 0.8457 | 0.8333 |
| market | market | p<=0.20 | 6 | 0.127835 | 0.409901 | 0.012332 | 0.1543 | 0.1667 |
| market | market | 0.40-0.60 | 4234 | 0.248144 | 0.689426 | 0.014636 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | temperature | all | 6016 | 0.243771 | 0.680488 | 0.007206 | 0.4999 | 0.5000 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 6 | 0.129920 | 0.418978 | 0.001960 | 0.8314 | 0.8333 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 6 | 0.130571 | 0.421190 | 0.003511 | 0.1702 | 0.1667 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 4531 | 0.247479 | 0.688091 | 0.008148 | 0.4999 | 0.4997 |
| m1_unconstrained_lgbm | platt | all | 6016 | 0.243771 | 0.680488 | 0.007041 | 0.5001 | 0.5000 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 6 | 0.129924 | 0.418976 | 0.001855 | 0.8315 | 0.8333 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 6 | 0.130568 | 0.421192 | 0.003614 | 0.1703 | 0.1667 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 4530 | 0.247542 | 0.688220 | 0.008239 | 0.4998 | 0.4996 |
| m1_unconstrained_lgbm | beta | all | 6016 | 0.243833 | 0.680634 | 0.012353 | 0.5035 | 0.5000 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 7 | 0.116812 | 0.382411 | 0.066776 | 0.1214 | 0.1429 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 4730 | 0.247613 | 0.688364 | 0.011604 | 0.5074 | 0.4994 |
| m1_unconstrained_lgbm | isotonic | all | 6016 | 0.244790 | 0.682670 | 0.024228 | 0.5003 | 0.5000 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 4 | 0.027778 | 0.182322 | 0.166667 | 0.8333 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 4 | 0.027778 | 0.182322 | 0.166667 | 0.1667 | 0.0000 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 2935 | 0.249692 | 0.692536 | 0.002788 | 0.4992 | 0.5012 |
| m1_unconstrained_lgbm | venn_abers | all | 6016 | 0.244812 | 0.682732 | 0.026739 | 0.4735 | 0.5000 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 4 | 0.030246 | 0.191055 | 0.173913 | 0.1739 | 0.0000 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 4077 | 0.248218 | 0.689578 | 0.019136 | 0.5053 | 0.5244 |
| m2_monotonic_lgbm | temperature | all | 6016 | 0.244009 | 0.680963 | 0.013316 | 0.4997 | 0.5000 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 6 | 0.128648 | 0.413947 | 0.004239 | 0.8376 | 0.8333 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 6 | 0.128357 | 0.413005 | 0.004217 | 0.1624 | 0.1667 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 4384 | 0.247948 | 0.689035 | 0.015667 | 0.4999 | 0.4995 |
| m2_monotonic_lgbm | platt | all | 6016 | 0.244009 | 0.680963 | 0.013485 | 0.4999 | 0.5000 |
| m2_monotonic_lgbm | platt | p>=0.80 | 6 | 0.128656 | 0.413950 | 0.004397 | 0.8377 | 0.8333 |
| m2_monotonic_lgbm | platt | p<=0.20 | 6 | 0.128349 | 0.412998 | 0.004092 | 0.1626 | 0.1667 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 4386 | 0.247954 | 0.689047 | 0.015935 | 0.4999 | 0.5000 |
| m2_monotonic_lgbm | beta | all | 6016 | 0.244045 | 0.681058 | 0.009658 | 0.5033 | 0.5000 |
| m2_monotonic_lgbm | beta | p<=0.20 | 11 | 0.142381 | 0.445537 | 0.064188 | 0.1445 | 0.1818 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 4547 | 0.247704 | 0.688542 | 0.009961 | 0.5072 | 0.5001 |
| m2_monotonic_lgbm | isotonic | all | 6016 | 0.245339 | 0.684012 | 0.035715 | 0.5000 | 0.5000 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 4 | 0.025935 | 0.175279 | 0.160714 | 0.8393 | 1.0000 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 4 | 0.025935 | 0.175279 | 0.160714 | 0.1607 | 0.0000 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 2958 | 0.249941 | 0.693035 | 0.024230 | 0.5015 | 0.5027 |
| m2_monotonic_lgbm | venn_abers | all | 6016 | 0.245270 | 0.683781 | 0.027786 | 0.4760 | 0.5000 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 1 | 0.027778 | 0.182322 | 0.166667 | 0.1667 | 0.0000 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 4112 | 0.248162 | 0.689461 | 0.018120 | 0.5108 | 0.5255 |
| m3_quantile_gbdt | temperature | all | 6016 | 0.246104 | 0.685296 | 0.004553 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 5466 | 0.246846 | 0.686809 | 0.001720 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | platt | all | 6016 | 0.246104 | 0.685296 | 0.004552 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 5466 | 0.246846 | 0.686809 | 0.001719 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | beta | all | 6016 | 0.246138 | 0.685373 | 0.007978 | 0.5038 | 0.5000 |
| m3_quantile_gbdt | beta | p<=0.20 | 1 | 0.027846 | 0.182567 | 0.166871 | 0.1669 | 0.0000 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 5612 | 0.246924 | 0.686969 | 0.006262 | 0.5068 | 0.5005 |
| m3_quantile_gbdt | isotonic | all | 6016 | 0.246106 | 0.685324 | 0.006959 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 1 | 0.035156 | 0.207639 | 0.187500 | 0.8125 | 1.0000 |
| m3_quantile_gbdt | isotonic | p<=0.20 | 1 | 0.035156 | 0.207639 | 0.187500 | 0.1875 | 0.0000 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 5542 | 0.246806 | 0.686730 | 0.002796 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | venn_abers | all | 6016 | 0.246075 | 0.685242 | 0.014991 | 0.4853 | 0.5000 |
| m3_quantile_gbdt | venn_abers | p<=0.20 | 1 | 0.036281 | 0.211309 | 0.190476 | 0.1905 | 0.0000 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 5654 | 0.246845 | 0.686806 | 0.013226 | 0.4882 | 0.5014 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.000449 | [-0.000929, 0.000072] | [-0.001004, 0.000063] | 0.1922 | 0.1855 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.000898 | [-0.001889, 0.000167] | [-0.002042, 0.000164] | 0.2079 | 0.1987 |
| m1_unconstrained_lgbm | platt | brier | -0.000449 | [-0.000929, 0.000072] | [-0.001004, 0.000063] | 0.1922 | 0.1855 |
| m1_unconstrained_lgbm | platt | log_loss | -0.000898 | [-0.001889, 0.000167] | [-0.002042, 0.000164] | 0.2079 | 0.1987 |
| m1_unconstrained_lgbm | beta | brier | -0.000388 | [-0.000931, 0.000176] | [-0.001022, 0.000196] | 0.3776 | 0.3631 |
| m1_unconstrained_lgbm | beta | log_loss | -0.000752 | [-0.001880, 0.000425] | [-0.002056, 0.000448] | 0.4017 | 0.4124 |
| m1_unconstrained_lgbm | isotonic | brier | 0.000570 | [-0.000520, 0.001655] | [-0.000549, 0.001716] | 0.5076 | 0.4900 |
| m1_unconstrained_lgbm | isotonic | log_loss | 0.001284 | [-0.001045, 0.003595] | [-0.001126, 0.003709] | 0.4540 | 0.4461 |
| m1_unconstrained_lgbm | venn_abers | brier | 0.000592 | [-0.000143, 0.001384] | [-0.000137, 0.001363] | 0.2049 | 0.2333 |
| m1_unconstrained_lgbm | venn_abers | log_loss | 0.001346 | [-0.000231, 0.003044] | [-0.000261, 0.003024] | 0.1797 | 0.2016 |
| m2_monotonic_lgbm | temperature | brier | -0.000212 | [-0.000457, 0.000058] | [-0.000482, 0.000045] | 0.1987 | 0.2333 |
| m2_monotonic_lgbm | temperature | log_loss | -0.000423 | [-0.000921, 0.000139] | [-0.000989, 0.000118] | 0.2243 | 0.2551 |
| m2_monotonic_lgbm | platt | brier | -0.000212 | [-0.000457, 0.000058] | [-0.000482, 0.000045] | 0.1987 | 0.2333 |
| m2_monotonic_lgbm | platt | log_loss | -0.000423 | [-0.000921, 0.000139] | [-0.000989, 0.000118] | 0.2243 | 0.2551 |
| m2_monotonic_lgbm | beta | brier | -0.000175 | [-0.000485, 0.000159] | [-0.000542, 0.000178] | 0.5339 | 0.5430 |
| m2_monotonic_lgbm | beta | log_loss | -0.000329 | [-0.000971, 0.000371] | [-0.001102, 0.000387] | 0.6012 | 0.6103 |
| m2_monotonic_lgbm | isotonic | brier | 0.001119 | [0.000100, 0.002068] | [0.000132, 0.002126] | 0.0832 | 0.0394 |
| m2_monotonic_lgbm | isotonic | log_loss | 0.002626 | [0.000311, 0.004776] | [0.000481, 0.004867] | 0.0559 | 0.0352 |
| m2_monotonic_lgbm | venn_abers | brier | 0.001050 | [0.000360, 0.001753] | [0.000385, 0.001735] | 0.0052 | 0.0095 |
| m2_monotonic_lgbm | venn_abers | log_loss | 0.002395 | [0.000881, 0.003900] | [0.000945, 0.003938] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | brier | 0.001884 | [-0.000735, 0.004428] | [-0.000850, 0.004698] | 0.2611 | 0.2897 |
| m3_quantile_gbdt | temperature | log_loss | 0.003910 | [-0.001498, 0.009162] | [-0.001718, 0.009663] | 0.2551 | 0.2927 |
| m3_quantile_gbdt | platt | brier | 0.001884 | [-0.000735, 0.004428] | [-0.000850, 0.004698] | 0.2611 | 0.2897 |
| m3_quantile_gbdt | platt | log_loss | 0.003910 | [-0.001498, 0.009162] | [-0.001718, 0.009663] | 0.2551 | 0.2927 |
| m3_quantile_gbdt | beta | brier | 0.001917 | [-0.000696, 0.004435] | [-0.000759, 0.004705] | 0.2525 | 0.2740 |
| m3_quantile_gbdt | beta | log_loss | 0.003987 | [-0.001437, 0.009154] | [-0.001508, 0.009672] | 0.2400 | 0.2678 |
| m3_quantile_gbdt | isotonic | brier | 0.001886 | [-0.000886, 0.004696] | [-0.001108, 0.004943] | 0.3189 | 0.3301 |
| m3_quantile_gbdt | isotonic | log_loss | 0.003938 | [-0.001816, 0.009766] | [-0.002347, 0.010234] | 0.3081 | 0.3328 |
| m3_quantile_gbdt | venn_abers | brier | 0.001855 | [-0.000854, 0.004441] | [-0.000936, 0.004741] | 0.3107 | 0.3107 |
| m3_quantile_gbdt | venn_abers | log_loss | 0.003856 | [-0.001813, 0.009308] | [-0.001979, 0.009742] | 0.3107 | 0.3162 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | isotonic | all | 300 | -0.0650 | [-0.1536, 0.0204] | [-0.1439, 0.0174] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 2 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 6 | 0.7629 | [0.2580, 1.1989] | [0.2790, 1.1989] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | all | 11 | 0.2352 | [-1.0000, 2.8766] | [-1.0000, 2.7782] | 0.5999 | 0.5661 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 3 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | all | 322 | -0.0843 | [-0.1490, -0.0218] | [-0.1535, -0.0245] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 2 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | all | 11 | -0.1448 | [-1.0000, 2.0241] | [-1.0000, 2.0797] | 0.8307 | 0.8075 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 1 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | all | 1452 | -0.0279 | [-0.0838, 0.0296] | [-0.0905, 0.0281] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 1334 | -0.0356 | [-0.0949, 0.0262] | [-0.0979, 0.0206] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | all | 1452 | -0.0279 | [-0.0838, 0.0296] | [-0.0905, 0.0281] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 1334 | -0.0356 | [-0.0949, 0.0262] | [-0.0979, 0.0206] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | all | 1577 | -0.0463 | [-0.1004, 0.0081] | [-0.1054, 0.0072] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 1520 | -0.0511 | [-0.1070, 0.0045] | [-0.1081, 0.0051] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | all | 1529 | -0.0278 | [-0.0823, 0.0276] | [-0.0833, 0.0245] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 1 | 0.5871 | [0.5871, 0.5871] | [0.5871, 0.5871] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 1385 | -0.0394 | [-0.0967, 0.0183] | [-0.0984, 0.0159] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 1148 | -0.0060 | [-0.0756, 0.0582] | [-0.0805, 0.0584] | 0.7822 | 0.7803 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 1096 | -0.0086 | [-0.0765, 0.0568] | [-0.0808, 0.0543] | 0.8037 | 0.8095 |

## NHL / F2 (train rows=13978, test n=6124, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 6124 | 0.241062 | 0.674947 | 0.023776 | 0.5000 | 0.5000 |
| market | market | 0.40-0.60 | 4092 | 0.248925 | 0.691001 | 0.023071 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | temperature | all | 6124 | 0.240865 | 0.674577 | 0.017832 | 0.4999 | 0.5000 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 4649 | 0.246584 | 0.686271 | 0.011419 | 0.4998 | 0.5001 |
| m1_unconstrained_lgbm | platt | all | 6124 | 0.240864 | 0.674576 | 0.017834 | 0.5000 | 0.5000 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 4649 | 0.246584 | 0.686271 | 0.011429 | 0.4997 | 0.4997 |
| m1_unconstrained_lgbm | beta | all | 6124 | 0.241011 | 0.674887 | 0.010784 | 0.4999 | 0.5000 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 1 | 0.032808 | 0.199831 | 0.181131 | 0.1811 | 0.0000 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 4863 | 0.245861 | 0.684812 | 0.003323 | 0.5081 | 0.5065 |
| m1_unconstrained_lgbm | isotonic | all | 6124 | 0.240781 | 0.674373 | 0.007908 | 0.5001 | 0.5000 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 4746 | 0.246407 | 0.685923 | 0.004532 | 0.4968 | 0.4960 |
| m1_unconstrained_lgbm | venn_abers | all | 6124 | 0.241278 | 0.675520 | 0.019819 | 0.4803 | 0.5000 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 5220 | 0.245512 | 0.684117 | 0.016698 | 0.4917 | 0.5084 |
| m2_monotonic_lgbm | temperature | all | 6124 | 0.240858 | 0.674567 | 0.011768 | 0.5003 | 0.5000 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 4687 | 0.246310 | 0.685721 | 0.004330 | 0.5000 | 0.4999 |
| m2_monotonic_lgbm | platt | all | 6124 | 0.240858 | 0.674567 | 0.011474 | 0.5001 | 0.5000 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 4683 | 0.246298 | 0.685698 | 0.004035 | 0.5000 | 0.5001 |
| m2_monotonic_lgbm | beta | all | 6124 | 0.241010 | 0.674888 | 0.010668 | 0.5000 | 0.5000 |
| m2_monotonic_lgbm | beta | p<=0.20 | 1 | 0.035247 | 0.207937 | 0.187742 | 0.1877 | 0.0000 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 4889 | 0.245939 | 0.684975 | 0.002433 | 0.5076 | 0.5052 |
| m2_monotonic_lgbm | isotonic | all | 6124 | 0.240536 | 0.673803 | 0.002995 | 0.5002 | 0.5000 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 5548 | 0.244876 | 0.682830 | 0.001634 | 0.4995 | 0.4998 |
| m2_monotonic_lgbm | venn_abers | all | 6124 | 0.241585 | 0.676098 | 0.029306 | 0.4707 | 0.5000 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 4291 | 0.247065 | 0.687252 | 0.023417 | 0.5068 | 0.5302 |
| m3_quantile_gbdt | temperature | all | 6124 | 0.246280 | 0.685569 | 0.018070 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 5792 | 0.247967 | 0.689099 | 0.016943 | 0.5001 | 0.4998 |
| m3_quantile_gbdt | platt | all | 6124 | 0.246280 | 0.685569 | 0.018076 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 5791 | 0.247982 | 0.689130 | 0.017021 | 0.5000 | 0.4999 |
| m3_quantile_gbdt | beta | all | 6124 | 0.246312 | 0.685667 | 0.017311 | 0.4991 | 0.5000 |
| m3_quantile_gbdt | beta | p<=0.20 | 26 | 0.133421 | 0.440377 | 0.033342 | 0.1872 | 0.1538 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 5820 | 0.247927 | 0.689015 | 0.015965 | 0.5022 | 0.5012 |
| m3_quantile_gbdt | isotonic | all | 6124 | 0.247612 | 0.717651 | 0.031797 | 0.5000 | 0.5000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 42 | 0.235626 | 2.798802 | 0.239008 | 0.9883 | 0.7619 |
| m3_quantile_gbdt | isotonic | p<=0.20 | 42 | 0.235626 | 2.798802 | 0.239008 | 0.0117 | 0.2381 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 5927 | 0.248290 | 0.689753 | 0.028794 | 0.5000 | 0.4999 |
| m3_quantile_gbdt | venn_abers | all | 6124 | 0.247100 | 0.687241 | 0.028791 | 0.4863 | 0.5000 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 26 | 0.132308 | 0.436420 | 0.046154 | 0.8000 | 0.8462 |
| m3_quantile_gbdt | venn_abers | p<=0.20 | 26 | 0.132308 | 0.436420 | 0.046154 | 0.2000 | 0.1538 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 4689 | 0.248172 | 0.689497 | 0.019745 | 0.5150 | 0.5157 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.000197 | [-0.000653, 0.000268] | [-0.000664, 0.000315] | 0.6234 | 0.5914 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.000370 | [-0.001307, 0.000591] | [-0.001329, 0.000693] | 0.6757 | 0.6351 |
| m1_unconstrained_lgbm | platt | brier | -0.000198 | [-0.000653, 0.000267] | [-0.000664, 0.000314] | 0.6234 | 0.5914 |
| m1_unconstrained_lgbm | platt | log_loss | -0.000371 | [-0.001307, 0.000590] | [-0.001331, 0.000691] | 0.6732 | 0.6351 |
| m1_unconstrained_lgbm | beta | brier | -0.000050 | [-0.000545, 0.000455] | [-0.000544, 0.000502] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | log_loss | -0.000061 | [-0.001089, 0.000981] | [-0.001086, 0.001084] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | brier | -0.000281 | [-0.000974, 0.000435] | [-0.000964, 0.000397] | 0.5856 | 0.6115 |
| m1_unconstrained_lgbm | isotonic | log_loss | -0.000574 | [-0.002073, 0.000974] | [-0.001973, 0.000897] | 0.6115 | 0.6441 |
| m1_unconstrained_lgbm | venn_abers | brier | 0.000216 | [-0.000480, 0.000880] | [-0.000429, 0.000897] | 0.7405 | 0.7213 |
| m1_unconstrained_lgbm | venn_abers | log_loss | 0.000573 | [-0.000940, 0.002015] | [-0.000824, 0.002072] | 0.6732 | 0.6218 |
| m2_monotonic_lgbm | temperature | brier | -0.000204 | [-0.000757, 0.000350] | [-0.000750, 0.000384] | 0.6994 | 0.6441 |
| m2_monotonic_lgbm | temperature | log_loss | -0.000380 | [-0.001515, 0.000766] | [-0.001523, 0.000838] | 0.7375 | 0.6917 |
| m2_monotonic_lgbm | platt | brier | -0.000204 | [-0.000757, 0.000350] | [-0.000750, 0.000384] | 0.6994 | 0.6441 |
| m2_monotonic_lgbm | platt | log_loss | -0.000380 | [-0.001515, 0.000766] | [-0.001523, 0.000838] | 0.7375 | 0.6917 |
| m2_monotonic_lgbm | beta | brier | -0.000052 | [-0.000622, 0.000529] | [-0.000643, 0.000585] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | log_loss | -0.000059 | [-0.001246, 0.001125] | [-0.001288, 0.001274] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | brier | -0.000526 | [-0.001323, 0.000319] | [-0.001336, 0.000308] | 0.3776 | 0.3806 |
| m2_monotonic_lgbm | isotonic | log_loss | -0.001144 | [-0.002851, 0.000648] | [-0.002875, 0.000636] | 0.3571 | 0.3720 |
| m2_monotonic_lgbm | venn_abers | brier | 0.000523 | [-0.000280, 0.001390] | [-0.000252, 0.001329] | 0.3389 | 0.3448 |
| m2_monotonic_lgbm | venn_abers | log_loss | 0.001151 | [-0.000563, 0.003000] | [-0.000570, 0.002916] | 0.3389 | 0.3301 |
| m3_quantile_gbdt | temperature | brier | 0.005218 | [0.002913, 0.007726] | [0.002647, 0.007658] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | log_loss | 0.010622 | [0.005961, 0.015866] | [0.005271, 0.015618] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | brier | 0.005218 | [0.002913, 0.007727] | [0.002647, 0.007659] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | log_loss | 0.010622 | [0.005961, 0.015866] | [0.005271, 0.015619] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | brier | 0.005251 | [0.003019, 0.007719] | [0.002675, 0.007647] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | log_loss | 0.010720 | [0.006109, 0.015839] | [0.005468, 0.015624] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | brier | 0.006550 | [0.004004, 0.009643] | [0.003655, 0.009579] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | log_loss | 0.042704 | [0.022307, 0.067550] | [0.022480, 0.067699] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | brier | 0.006038 | [0.003620, 0.008852] | [0.003281, 0.008592] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | log_loss | 0.012294 | [0.007343, 0.018064] | [0.006594, 0.017621] | 0.0052 | 0.0052 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | isotonic | all | 50 | 0.0142 | [-0.1818, 0.1996] | [-0.1889, 0.2197] | 0.6483 | 0.6276 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 9 | 0.0215 | [-0.7080, 0.9379] | [-0.7329, 0.9423] | 0.6935 | 0.7128 |
| m2_monotonic_lgbm | temperature | all | 1 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | platt | all | 1 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | all | 169 | 0.1192 | [0.0004, 0.2239] | [0.0102, 0.2184] | 0.0539 | 0.0333 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 54 | 0.2439 | [-0.0986, 0.5695] | [-0.0958, 0.5589] | 0.1651 | 0.1422 |
| m3_quantile_gbdt | temperature | all | 1405 | -0.1181 | [-0.1791, -0.0630] | [-0.1755, -0.0583] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 1323 | -0.1257 | [-0.1907, -0.0669] | [-0.1865, -0.0633] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | all | 1404 | -0.1186 | [-0.1791, -0.0634] | [-0.1758, -0.0587] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 1323 | -0.1257 | [-0.1907, -0.0669] | [-0.1865, -0.0633] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | all | 1388 | -0.1266 | [-0.1874, -0.0693] | [-0.1843, -0.0675] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 1357 | -0.1251 | [-0.1853, -0.0661] | [-0.1795, -0.0657] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | all | 1480 | -0.0870 | [-0.1470, -0.0369] | [-0.1396, -0.0319] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 42 | 0.0503 | [-0.1246, 0.2117] | [-0.1179, 0.2081] | 0.4461 | 0.4656 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 1417 | -0.0901 | [-0.1500, -0.0367] | [-0.1433, -0.0332] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 1104 | -0.1054 | [-0.1684, -0.0477] | [-0.1672, -0.0420] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 25 | 0.1496 | [-0.0633, 0.3165] | [-0.0845, 0.3147] | 0.1783 | 0.1685 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 969 | -0.1198 | [-0.1851, -0.0620] | [-0.1811, -0.0509] | 1.0000 | 1.0000 |

## POOLED / F1 (train rows=280923, test n=300650, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 300650 | 0.169184 | 0.506476 | 0.006534 | 0.7242 | 0.7218 |
| market | market | p>=0.80 | 119659 | 0.085244 | 0.303925 | 0.009630 | 0.9120 | 0.9023 |
| market | market | p<=0.20 | 46 | 0.060793 | 0.241738 | 0.069247 | 0.1345 | 0.0652 |
| market | market | 0.40-0.60 | 86424 | 0.247437 | 0.688001 | 0.003450 | 0.5127 | 0.5129 |
| m1_unconstrained_lgbm | temperature | all | 300650 | 0.168991 | 0.504882 | 0.008238 | 0.7143 | 0.7218 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 114330 | 0.080692 | 0.289332 | 0.010442 | 0.8978 | 0.9082 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 85 | 0.093509 | 0.330775 | 0.054555 | 0.1604 | 0.1059 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 85204 | 0.247397 | 0.687921 | 0.001326 | 0.5169 | 0.5156 |
| m1_unconstrained_lgbm | platt | all | 300650 | 0.168989 | 0.504893 | 0.008781 | 0.7165 | 0.7218 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 114634 | 0.080916 | 0.289974 | 0.010802 | 0.8971 | 0.9079 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 67 | 0.072921 | 0.280507 | 0.081721 | 0.1563 | 0.0746 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 83742 | 0.247507 | 0.688141 | 0.006115 | 0.5197 | 0.5136 |
| m1_unconstrained_lgbm | beta | all | 300650 | 0.171092 | 0.514108 | 0.033414 | 0.7159 | 0.7218 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 135509 | 0.096160 | 0.338244 | 0.027579 | 0.8619 | 0.8895 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 3290 | 0.230868 | 0.690953 | 0.158189 | 0.1369 | 0.2951 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 60741 | 0.249576 | 0.692313 | 0.018481 | 0.5115 | 0.5093 |
| m1_unconstrained_lgbm | isotonic | all | 300650 | 0.169180 | 0.505552 | 0.008076 | 0.7157 | 0.7218 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 115822 | 0.081728 | 0.292735 | 0.009651 | 0.8972 | 0.9069 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 100 | 0.113373 | 0.387545 | 0.020360 | 0.1504 | 0.1300 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 92705 | 0.246772 | 0.686657 | 0.006379 | 0.5270 | 0.5268 |
| m1_unconstrained_lgbm | venn_abers | all | 300650 | 0.169492 | 0.506838 | 0.019125 | 0.7026 | 0.7218 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 102687 | 0.073684 | 0.272287 | 0.022361 | 0.8956 | 0.9180 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 92 | 0.113866 | 0.389012 | 0.021080 | 0.1515 | 0.1304 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 93006 | 0.246778 | 0.686671 | 0.009789 | 0.5165 | 0.5263 |
| m2_monotonic_lgbm | temperature | all | 300650 | 0.169027 | 0.504996 | 0.008209 | 0.7142 | 0.7218 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 114163 | 0.080760 | 0.289528 | 0.010073 | 0.8981 | 0.9081 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 90 | 0.104013 | 0.356245 | 0.039687 | 0.1619 | 0.1222 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 85612 | 0.247355 | 0.687835 | 0.001791 | 0.5163 | 0.5159 |
| m2_monotonic_lgbm | platt | all | 300650 | 0.169025 | 0.505008 | 0.008631 | 0.7168 | 0.7218 |
| m2_monotonic_lgbm | platt | p>=0.80 | 114524 | 0.080912 | 0.290023 | 0.010681 | 0.8973 | 0.9080 |
| m2_monotonic_lgbm | platt | p<=0.20 | 67 | 0.082077 | 0.302214 | 0.067299 | 0.1569 | 0.0896 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 83893 | 0.247620 | 0.688369 | 0.006395 | 0.5197 | 0.5133 |
| m2_monotonic_lgbm | beta | all | 300650 | 0.171097 | 0.514106 | 0.033273 | 0.7161 | 0.7218 |
| m2_monotonic_lgbm | beta | p>=0.80 | 135764 | 0.096415 | 0.338823 | 0.026896 | 0.8622 | 0.8891 |
| m2_monotonic_lgbm | beta | p<=0.20 | 3081 | 0.226775 | 0.684976 | 0.153980 | 0.1329 | 0.2869 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 61051 | 0.249724 | 0.692610 | 0.020004 | 0.5112 | 0.5102 |
| m2_monotonic_lgbm | isotonic | all | 300650 | 0.169151 | 0.505538 | 0.007714 | 0.7161 | 0.7218 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 115619 | 0.081709 | 0.292752 | 0.009762 | 0.8972 | 0.9069 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 101 | 0.113085 | 0.387543 | 0.027225 | 0.1559 | 0.1287 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 95483 | 0.246278 | 0.685660 | 0.005790 | 0.5275 | 0.5268 |
| m2_monotonic_lgbm | venn_abers | all | 300650 | 0.169368 | 0.506427 | 0.016962 | 0.7048 | 0.7218 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 114095 | 0.080995 | 0.291720 | 0.019314 | 0.8889 | 0.9082 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 92 | 0.114088 | 0.389864 | 0.025815 | 0.1562 | 0.1304 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 95194 | 0.246436 | 0.685983 | 0.011514 | 0.5157 | 0.5272 |
| m3_quantile_gbdt | temperature | all | 300650 | 0.177177 | 0.542150 | 0.056461 | 0.6713 | 0.7218 |
| m3_quantile_gbdt | temperature | p>=0.80 | 65983 | 0.058685 | 0.301094 | 0.058458 | 0.9099 | 0.9410 |
| m3_quantile_gbdt | temperature | p<=0.20 | 61 | 0.205137 | 0.593668 | 0.116075 | 0.1626 | 0.2787 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 111142 | 0.245718 | 0.684536 | 0.025359 | 0.5199 | 0.5452 |
| m3_quantile_gbdt | platt | all | 300650 | 0.179497 | 0.537396 | 0.070640 | 0.7257 | 0.7218 |
| m3_quantile_gbdt | platt | p>=0.80 | 57798 | 0.055817 | 0.250577 | 0.067645 | 0.9080 | 0.9468 |
| m3_quantile_gbdt | platt | p<=0.20 | 6 | 0.000047 | 0.006852 | 0.006828 | 0.0068 | 0.0000 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 19266 | 0.263006 | 0.719467 | 0.123459 | 0.5752 | 0.4518 |
| m3_quantile_gbdt | beta | all | 300650 | 0.176032 | 0.526202 | 0.041406 | 0.7198 | 0.7218 |
| m3_quantile_gbdt | beta | p>=0.80 | 124655 | 0.095287 | 0.336563 | 0.032663 | 0.8584 | 0.8911 |
| m3_quantile_gbdt | beta | p<=0.20 | 1643 | 0.357615 | 1.091561 | 0.326412 | 0.1185 | 0.4449 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 53685 | 0.250180 | 0.693536 | 0.027082 | 0.5163 | 0.5125 |
| m3_quantile_gbdt | isotonic | all | 300650 | 0.173461 | 0.519143 | 0.009762 | 0.7190 | 0.7218 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 106068 | 0.080851 | 0.291717 | 0.009323 | 0.8992 | 0.9085 |
| m3_quantile_gbdt | isotonic | p<=0.20 | 163 | 0.466260 | 6.386514 | 0.464538 | 0.0017 | 0.4663 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 81721 | 0.248515 | 0.690178 | 0.012523 | 0.5126 | 0.5110 |
| m3_quantile_gbdt | venn_abers | all | 300650 | 0.173564 | 0.516897 | 0.014521 | 0.7094 | 0.7218 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 104803 | 0.080381 | 0.291128 | 0.019819 | 0.8897 | 0.9095 |
| m3_quantile_gbdt | venn_abers | p<=0.20 | 100 | 0.287259 | 0.846983 | 0.243603 | 0.1164 | 0.3600 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 85099 | 0.248249 | 0.689641 | 0.011073 | 0.5122 | 0.5158 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.000193 | [-0.000289, -0.000098] | [-0.000293, -0.000100] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.001594 | [-0.002044, -0.001171] | [-0.002056, -0.001150] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | brier | -0.000195 | [-0.000286, -0.000106] | [-0.000293, -0.000104] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | log_loss | -0.001583 | [-0.002029, -0.001154] | [-0.002040, -0.001131] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | brier | 0.001908 | [0.001746, 0.002063] | [0.001726, 0.002088] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | log_loss | 0.007633 | [0.006909, 0.008343] | [0.006871, 0.008403] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | brier | -0.000004 | [-0.000112, 0.000101] | [-0.000121, 0.000099] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | log_loss | -0.000923 | [-0.001417, -0.000483] | [-0.001372, -0.000449] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | brier | 0.000308 | [0.000167, 0.000439] | [0.000176, 0.000439] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | log_loss | 0.000363 | [-0.000293, 0.000956] | [-0.000211, 0.000971] | 0.4308 | 0.3631 |
| m2_monotonic_lgbm | temperature | brier | -0.000157 | [-0.000246, -0.000070] | [-0.000246, -0.000068] | 0.0095 | 0.0052 |
| m2_monotonic_lgbm | temperature | log_loss | -0.001480 | [-0.001931, -0.001057] | [-0.001933, -0.001035] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | brier | -0.000159 | [-0.000245, -0.000074] | [-0.000243, -0.000074] | 0.0095 | 0.0052 |
| m2_monotonic_lgbm | platt | log_loss | -0.001467 | [-0.001927, -0.001044] | [-0.001921, -0.001024] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | brier | 0.001913 | [0.001753, 0.002067] | [0.001740, 0.002086] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | log_loss | 0.007631 | [0.006893, 0.008328] | [0.006877, 0.008392] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | brier | -0.000033 | [-0.000129, 0.000063] | [-0.000132, 0.000065] | 0.6971 | 0.7046 |
| m2_monotonic_lgbm | isotonic | log_loss | -0.000938 | [-0.001403, -0.000504] | [-0.001361, -0.000472] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | brier | 0.000184 | [0.000066, 0.000300] | [0.000066, 0.000302] | 0.0095 | 0.0095 |
| m2_monotonic_lgbm | venn_abers | log_loss | -0.000049 | [-0.000657, 0.000524] | [-0.000572, 0.000518] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | brier | 0.007993 | [0.007442, 0.008550] | [0.007411, 0.008566] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | log_loss | 0.035675 | [0.033421, 0.037819] | [0.033571, 0.037753] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | brier | 0.010313 | [0.009771, 0.010864] | [0.009857, 0.010758] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | log_loss | 0.030920 | [0.029560, 0.032264] | [0.029504, 0.032304] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | brier | 0.006848 | [0.006087, 0.007654] | [0.006184, 0.007521] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | log_loss | 0.019726 | [0.017948, 0.021734] | [0.018016, 0.021481] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | brier | 0.004277 | [0.003720, 0.004832] | [0.003721, 0.004823] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | log_loss | 0.012668 | [0.010620, 0.014899] | [0.010895, 0.014442] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | brier | 0.004379 | [0.003836, 0.004934] | [0.003839, 0.004925] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | log_loss | 0.010421 | [0.009091, 0.011832] | [0.008975, 0.011830] | 0.0052 | 0.0052 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 13565 | 0.0185 | [-0.0017, 0.0416] | [-0.0031, 0.0395] | 0.0869 | 0.0908 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 2930 | 0.0189 | [0.0003, 0.0397] | [-0.0025, 0.0383] | 0.0539 | 0.0908 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 1957 | -0.0089 | [-0.0494, 0.0359] | [-0.0479, 0.0283] | 0.8789 | 0.8920 |
| m1_unconstrained_lgbm | platt | all | 15074 | 0.0136 | [-0.0059, 0.0345] | [-0.0061, 0.0337] | 0.1633 | 0.1568 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 2934 | 0.0189 | [-0.0004, 0.0398] | [-0.0033, 0.0397] | 0.0636 | 0.0945 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 2407 | -0.0173 | [-0.0494, 0.0194] | [-0.0500, 0.0167] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | all | 91602 | -0.0162 | [-0.0212, -0.0109] | [-0.0214, -0.0110] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 17306 | 0.0063 | [-0.0029, 0.0157] | [-0.0025, 0.0146] | 0.1718 | 0.1585 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 3577 | -0.0243 | [-0.0504, 0.0036] | [-0.0476, 0.0019] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | all | 23621 | 0.0130 | [0.0025, 0.0241] | [0.0015, 0.0247] | 0.0163 | 0.0352 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 5555 | 0.0327 | [0.0213, 0.0441] | [0.0199, 0.0443] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 23 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 3230 | -0.0137 | [-0.0386, 0.0123] | [-0.0400, 0.0120] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | all | 8208 | 0.0133 | [-0.0074, 0.0353] | [-0.0068, 0.0345] | 0.2096 | 0.1955 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 611 | 0.0297 | [-0.0004, 0.0573] | [-0.0017, 0.0572] | 0.0580 | 0.0618 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 23 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 1536 | 0.0006 | [-0.0389, 0.0443] | [-0.0415, 0.0415] | 0.6968 | 0.6928 |
| m2_monotonic_lgbm | temperature | all | 10676 | 0.0112 | [-0.0129, 0.0374] | [-0.0125, 0.0354] | 0.3095 | 0.3095 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 1634 | 0.0133 | [-0.0124, 0.0395] | [-0.0153, 0.0389] | 0.2525 | 0.3095 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 1782 | 0.0004 | [-0.0419, 0.0425] | [-0.0355, 0.0384] | 0.6917 | 0.7058 |
| m2_monotonic_lgbm | platt | all | 12376 | 0.0064 | [-0.0152, 0.0294] | [-0.0140, 0.0276] | 0.4474 | 0.4253 |
| m2_monotonic_lgbm | platt | p>=0.80 | 1664 | 0.0132 | [-0.0122, 0.0393] | [-0.0153, 0.0383] | 0.2514 | 0.3153 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 2233 | -0.0163 | [-0.0472, 0.0158] | [-0.0451, 0.0149] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | all | 91528 | -0.0170 | [-0.0221, -0.0114] | [-0.0222, -0.0118] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | p>=0.80 | 17396 | 0.0026 | [-0.0069, 0.0123] | [-0.0063, 0.0110] | 0.4689 | 0.4682 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 3307 | -0.0272 | [-0.0536, 0.0009] | [-0.0544, -0.0025] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | all | 20156 | 0.0122 | [-0.0004, 0.0258] | [-0.0016, 0.0251] | 0.0618 | 0.0676 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 4210 | 0.0258 | [0.0120, 0.0398] | [0.0120, 0.0386] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 23 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 2905 | -0.0137 | [-0.0399, 0.0146] | [-0.0385, 0.0109] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | all | 8321 | 0.0191 | [-0.0028, 0.0424] | [-0.0010, 0.0399] | 0.0869 | 0.0697 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 1115 | 0.0322 | [0.0111, 0.0547] | [0.0074, 0.0557] | 0.0075 | 0.0119 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 23 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 1141 | 0.0230 | [-0.0284, 0.0786] | [-0.0218, 0.0677] | 0.3232 | 0.2857 |
| m3_quantile_gbdt | temperature | all | 50857 | -0.0189 | [-0.0259, -0.0120] | [-0.0263, -0.0115] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | p>=0.80 | 23969 | 0.0024 | [-0.0016, 0.0063] | [-0.0010, 0.0063] | 0.1939 | 0.1568 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 16541 | -0.0933 | [-0.1108, -0.0768] | [-0.1135, -0.0751] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | all | 129264 | -0.0517 | [-0.0554, -0.0477] | [-0.0551, -0.0483] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | p>=0.80 | 20044 | 0.0028 | [-0.0009, 0.0067] | [-0.0008, 0.0065] | 0.1359 | 0.1125 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 16062 | -0.1156 | [-0.1341, -0.0966] | [-0.1354, -0.0941] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | all | 103325 | -0.0317 | [-0.0382, -0.0254] | [-0.0388, -0.0244] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | p>=0.80 | 22562 | 0.0127 | [0.0023, 0.0235] | [0.0027, 0.0216] | 0.0226 | 0.0163 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 14722 | -0.1101 | [-0.1281, -0.0928] | [-0.1257, -0.0941] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | all | 86135 | -0.0278 | [-0.0357, -0.0201] | [-0.0361, -0.0201] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 23816 | 0.0203 | [0.0121, 0.0284] | [0.0125, 0.0278] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 21241 | -0.1075 | [-0.1243, -0.0925] | [-0.1222, -0.0932] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 72385 | -0.0256 | [-0.0339, -0.0169] | [-0.0347, -0.0165] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 18773 | 0.0265 | [0.0175, 0.0357] | [0.0177, 0.0351] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 19224 | -0.1032 | [-0.1194, -0.0876] | [-0.1191, -0.0876] | 1.0000 | 1.0000 |

## POOLED / F2 (train rows=581573, test n=290916, gid_overlap=0)

Metrics by model x calibrator x band (OOS):
| model | cal | band | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| market | market | all | 290916 | 0.170541 | 0.509543 | 0.006419 | 0.7211 | 0.7196 |
| market | market | p>=0.80 | 113639 | 0.083947 | 0.300928 | 0.008715 | 0.9118 | 0.9043 |
| market | market | p<=0.20 | 6 | 0.155247 | 0.524030 | 0.273973 | 0.1394 | 0.1667 |
| market | market | 0.40-0.60 | 89301 | 0.247249 | 0.687620 | 0.005025 | 0.5121 | 0.5128 |
| m1_unconstrained_lgbm | temperature | all | 290916 | 0.170272 | 0.507671 | 0.001437 | 0.7196 | 0.7196 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 115636 | 0.084446 | 0.299425 | 0.001037 | 0.9021 | 0.9031 |
| m1_unconstrained_lgbm | temperature | p<=0.20 | 22 | 0.152293 | 0.491956 | 0.075757 | 0.1750 | 0.1818 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 86189 | 0.247720 | 0.688570 | 0.002468 | 0.5159 | 0.5136 |
| m1_unconstrained_lgbm | platt | all | 290916 | 0.170295 | 0.507723 | 0.003869 | 0.7223 | 0.7196 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 116041 | 0.084816 | 0.300387 | 0.001537 | 0.9012 | 0.9026 |
| m1_unconstrained_lgbm | platt | p<=0.20 | 16 | 0.119811 | 0.419689 | 0.162350 | 0.1745 | 0.1250 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 85145 | 0.247928 | 0.688989 | 0.008617 | 0.5189 | 0.5102 |
| m1_unconstrained_lgbm | beta | all | 290916 | 0.172272 | 0.515814 | 0.028886 | 0.7214 | 0.7196 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 136344 | 0.099319 | 0.344889 | 0.015433 | 0.8689 | 0.8843 |
| m1_unconstrained_lgbm | beta | p<=0.20 | 1059 | 0.224193 | 0.666882 | 0.132056 | 0.1588 | 0.2908 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 64105 | 0.249711 | 0.692580 | 0.018515 | 0.5123 | 0.5091 |
| m1_unconstrained_lgbm | isotonic | all | 290916 | 0.170433 | 0.508238 | 0.004930 | 0.7219 | 0.7196 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 123295 | 0.089356 | 0.312648 | 0.001611 | 0.8959 | 0.8964 |
| m1_unconstrained_lgbm | isotonic | p<=0.20 | 19 | 0.159409 | 2.191181 | 0.166822 | 0.0089 | 0.1579 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 90294 | 0.247503 | 0.688131 | 0.007614 | 0.5223 | 0.5164 |
| m1_unconstrained_lgbm | venn_abers | all | 290916 | 0.170537 | 0.508774 | 0.010530 | 0.7105 | 0.7196 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 106043 | 0.078299 | 0.284208 | 0.015850 | 0.8959 | 0.9118 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 172 | 0.189842 | 0.569204 | 0.055442 | 0.1985 | 0.2500 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 90949 | 0.247381 | 0.687886 | 0.006395 | 0.5162 | 0.5184 |
| m2_monotonic_lgbm | temperature | all | 290916 | 0.170287 | 0.507692 | 0.001440 | 0.7196 | 0.7196 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 115651 | 0.084371 | 0.299228 | 0.001057 | 0.9022 | 0.9032 |
| m2_monotonic_lgbm | temperature | p<=0.20 | 18 | 0.176998 | 0.550340 | 0.051485 | 0.1731 | 0.2222 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 86597 | 0.247713 | 0.688555 | 0.002294 | 0.5161 | 0.5138 |
| m2_monotonic_lgbm | platt | all | 290916 | 0.170309 | 0.507744 | 0.003842 | 0.7223 | 0.7196 |
| m2_monotonic_lgbm | platt | p>=0.80 | 116023 | 0.084650 | 0.299972 | 0.001453 | 0.9014 | 0.9028 |
| m2_monotonic_lgbm | platt | p<=0.20 | 12 | 0.096515 | 0.369232 | 0.235523 | 0.1688 | 0.0833 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 85449 | 0.247847 | 0.688825 | 0.008434 | 0.5190 | 0.5106 |
| m2_monotonic_lgbm | beta | all | 290916 | 0.172239 | 0.515693 | 0.028512 | 0.7212 | 0.7196 |
| m2_monotonic_lgbm | beta | p>=0.80 | 136219 | 0.099281 | 0.344727 | 0.015066 | 0.8693 | 0.8843 |
| m2_monotonic_lgbm | beta | p<=0.20 | 945 | 0.229573 | 0.679055 | 0.142218 | 0.1583 | 0.3005 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 64568 | 0.249641 | 0.692439 | 0.019006 | 0.5121 | 0.5098 |
| m2_monotonic_lgbm | isotonic | all | 290916 | 0.170412 | 0.508129 | 0.004720 | 0.7220 | 0.7196 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 122845 | 0.089090 | 0.311879 | 0.001348 | 0.8957 | 0.8968 |
| m2_monotonic_lgbm | isotonic | p<=0.20 | 15 | 0.133734 | 1.847452 | 0.128161 | 0.0052 | 0.1333 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 89592 | 0.247549 | 0.688225 | 0.007870 | 0.5235 | 0.5169 |
| m2_monotonic_lgbm | venn_abers | all | 290916 | 0.170566 | 0.508948 | 0.011121 | 0.7085 | 0.7196 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 107285 | 0.079160 | 0.286777 | 0.018585 | 0.8922 | 0.9108 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 169 | 0.189651 | 0.569353 | 0.055877 | 0.1926 | 0.2485 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 84483 | 0.247687 | 0.688501 | 0.002068 | 0.5206 | 0.5226 |
| m3_quantile_gbdt | temperature | all | 290916 | 0.174994 | 0.542786 | 0.042201 | 0.6840 | 0.7196 |
| m3_quantile_gbdt | temperature | p>=0.80 | 74448 | 0.063445 | 0.329772 | 0.049254 | 0.9105 | 0.9340 |
| m3_quantile_gbdt | temperature | p<=0.20 | 51 | 0.266327 | 0.759554 | 0.189808 | 0.1631 | 0.3529 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 105488 | 0.245229 | 0.683552 | 0.014405 | 0.5218 | 0.5362 |
| m3_quantile_gbdt | platt | all | 290916 | 0.178512 | 0.538477 | 0.065975 | 0.7329 | 0.7196 |
| m3_quantile_gbdt | platt | p>=0.80 | 68542 | 0.061985 | 0.282194 | 0.064699 | 0.9021 | 0.9383 |
| m3_quantile_gbdt | platt | p<=0.20 | 2 | 0.000007 | 0.002604 | 0.002601 | 0.0026 | 0.0000 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 20165 | 0.265339 | 0.724165 | 0.146678 | 0.5738 | 0.4271 |
| m3_quantile_gbdt | beta | all | 290916 | 0.174461 | 0.521503 | 0.028259 | 0.7212 | 0.7196 |
| m3_quantile_gbdt | beta | p>=0.80 | 129172 | 0.099725 | 0.345131 | 0.013664 | 0.8697 | 0.8834 |
| m3_quantile_gbdt | beta | p<=0.20 | 1566 | 0.279597 | 0.895087 | 0.224398 | 0.1243 | 0.3487 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 56828 | 0.249721 | 0.692610 | 0.022083 | 0.5158 | 0.5115 |
| m3_quantile_gbdt | isotonic | all | 290916 | 0.172797 | 0.518063 | 0.005957 | 0.7225 | 0.7196 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 112266 | 0.086985 | 0.307649 | 0.001540 | 0.8989 | 0.8999 |
| m3_quantile_gbdt | isotonic | p<=0.20 | 255 | 0.360967 | 4.735463 | 0.357930 | 0.0068 | 0.3647 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 78895 | 0.247946 | 0.689027 | 0.007834 | 0.5274 | 0.5196 |
| m3_quantile_gbdt | venn_abers | all | 290916 | 0.172778 | 0.514833 | 0.006071 | 0.7135 | 0.7196 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 97001 | 0.076246 | 0.279421 | 0.010972 | 0.9037 | 0.9147 |
| m3_quantile_gbdt | venn_abers | p<=0.20 | 14 | 0.297143 | 0.817270 | 0.228571 | 0.2000 | 0.4286 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 85859 | 0.247059 | 0.687240 | 0.000979 | 0.5261 | 0.5271 |

Paired score comparisons vs market (negative = better; all band, date cluster):
| model | cal | metric | delta | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | brier | -0.000269 | [-0.000327, -0.000208] | [-0.000335, -0.000205] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | log_loss | -0.001872 | [-0.002217, -0.001575] | [-0.002209, -0.001539] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | brier | -0.000246 | [-0.000306, -0.000185] | [-0.000314, -0.000181] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | log_loss | -0.001820 | [-0.002177, -0.001518] | [-0.002160, -0.001481] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | brier | 0.001731 | [0.001555, 0.001895] | [0.001554, 0.001916] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | beta | log_loss | 0.006271 | [0.005551, 0.006930] | [0.005517, 0.006947] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | brier | -0.000108 | [-0.000182, -0.000034] | [-0.000186, -0.000040] | 0.0095 | 0.0184 |
| m1_unconstrained_lgbm | isotonic | log_loss | -0.001305 | [-0.001694, -0.000972] | [-0.001704, -0.000935] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | brier | -0.000004 | [-0.000082, 0.000076] | [-0.000090, 0.000082] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | log_loss | -0.000769 | [-0.001285, -0.000307] | [-0.001263, -0.000301] | 0.0052 | 0.0140 |
| m2_monotonic_lgbm | temperature | brier | -0.000254 | [-0.000310, -0.000198] | [-0.000317, -0.000191] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | log_loss | -0.001851 | [-0.002198, -0.001554] | [-0.002184, -0.001519] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | brier | -0.000231 | [-0.000289, -0.000174] | [-0.000296, -0.000170] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | log_loss | -0.001799 | [-0.002147, -0.001501] | [-0.002130, -0.001461] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | brier | 0.001699 | [0.001526, 0.001862] | [0.001526, 0.001884] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | beta | log_loss | 0.006150 | [0.005436, 0.006800] | [0.005404, 0.006831] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | brier | -0.000128 | [-0.000196, -0.000059] | [-0.000203, -0.000063] | 0.0052 | 0.0095 |
| m2_monotonic_lgbm | isotonic | log_loss | -0.001414 | [-0.001816, -0.001094] | [-0.001794, -0.001056] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | brier | 0.000025 | [-0.000055, 0.000100] | [-0.000068, 0.000115] | 0.7443 | 0.8303 |
| m2_monotonic_lgbm | venn_abers | log_loss | -0.000596 | [-0.001145, -0.000095] | [-0.001136, -0.000121] | 0.0394 | 0.0477 |
| m3_quantile_gbdt | temperature | brier | 0.004453 | [0.003866, 0.005008] | [0.003924, 0.004918] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | temperature | log_loss | 0.033242 | [0.030625, 0.035751] | [0.030883, 0.035391] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | brier | 0.007972 | [0.007628, 0.008339] | [0.007624, 0.008321] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | platt | log_loss | 0.028934 | [0.027601, 0.030339] | [0.027461, 0.030193] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | brier | 0.003920 | [0.003329, 0.004502] | [0.003355, 0.004474] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | beta | log_loss | 0.011960 | [0.010388, 0.013462] | [0.010374, 0.013357] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | brier | 0.002257 | [0.001768, 0.002751] | [0.001800, 0.002702] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | log_loss | 0.008520 | [0.007058, 0.010089] | [0.006975, 0.010185] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | brier | 0.002237 | [0.001712, 0.002754] | [0.001764, 0.002680] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | log_loss | 0.005290 | [0.003879, 0.006598] | [0.004014, 0.006488] | 0.0052 | 0.0052 |

Post-fee ROI cells (taker primary; maker stress in JSON):
| model | cal | band | n sel | ROI | date 95% CI | gid 95% CI | date BH q | gid BH q |
|---|---|---|---:|---:|---|---|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 27844 | 0.0216 | [0.0126, 0.0301] | [0.0130, 0.0302] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 13171 | 0.0261 | [0.0189, 0.0331] | [0.0184, 0.0334] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 1110 | 0.0042 | [-0.0402, 0.0505] | [-0.0417, 0.0518] | 0.5811 | 0.6230 |
| m1_unconstrained_lgbm | platt | all | 33185 | 0.0164 | [0.0079, 0.0247] | [0.0083, 0.0246] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | p>=0.80 | 12982 | 0.0256 | [0.0178, 0.0327] | [0.0177, 0.0328] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 2504 | -0.0370 | [-0.0669, -0.0065] | [-0.0668, -0.0069] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | all | 111368 | -0.0171 | [-0.0219, -0.0125] | [-0.0221, -0.0126] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | p>=0.80 | 41144 | -0.0057 | [-0.0107, -0.0008] | [-0.0115, -0.0004] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 5583 | -0.0536 | [-0.0718, -0.0340] | [-0.0729, -0.0350] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | isotonic | all | 47827 | 0.0021 | [-0.0042, 0.0083] | [-0.0041, 0.0082] | 0.4321 | 0.4203 |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 21887 | 0.0126 | [0.0063, 0.0185] | [0.0063, 0.0184] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 4439 | -0.0409 | [-0.0617, -0.0198] | [-0.0636, -0.0176] | 1.0000 | 1.0000 |
| m1_unconstrained_lgbm | venn_abers | all | 16729 | 0.0176 | [0.0073, 0.0287] | [0.0073, 0.0279] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 3433 | 0.0525 | [0.0417, 0.0636] | [0.0403, 0.0635] | 0.0052 | 0.0052 |
| m1_unconstrained_lgbm | venn_abers | p<=0.20 | 3 | 1.7435 | [-1.0000, 7.8838] | [-1.0000, 7.8838] | 0.4837 | 0.5418 |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 1711 | -0.0555 | [-0.0913, -0.0213] | [-0.0952, -0.0153] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | temperature | all | 26642 | 0.0190 | [0.0102, 0.0280] | [0.0103, 0.0281] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | p>=0.80 | 13460 | 0.0259 | [0.0189, 0.0331] | [0.0186, 0.0332] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 1042 | -0.0115 | [-0.0576, 0.0365] | [-0.0582, 0.0350] | 0.8657 | 0.9015 |
| m2_monotonic_lgbm | platt | all | 31292 | 0.0161 | [0.0079, 0.0249] | [0.0080, 0.0242] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | p>=0.80 | 13246 | 0.0268 | [0.0192, 0.0342] | [0.0193, 0.0341] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 2211 | -0.0115 | [-0.0396, 0.0157] | [-0.0444, 0.0226] | 1.0000 | 0.9585 |
| m2_monotonic_lgbm | beta | all | 112138 | -0.0181 | [-0.0228, -0.0136] | [-0.0230, -0.0136] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | p>=0.80 | 41603 | -0.0070 | [-0.0120, -0.0021] | [-0.0127, -0.0017] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 5786 | -0.0553 | [-0.0706, -0.0375] | [-0.0723, -0.0386] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | isotonic | all | 45784 | 0.0055 | [-0.0006, 0.0119] | [-0.0011, 0.0117] | 0.0814 | 0.1089 |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 19725 | 0.0179 | [0.0115, 0.0242] | [0.0118, 0.0239] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 4284 | -0.0322 | [-0.0501, -0.0128] | [-0.0535, -0.0115] | 1.0000 | 1.0000 |
| m2_monotonic_lgbm | venn_abers | all | 13184 | 0.0189 | [0.0080, 0.0310] | [0.0071, 0.0310] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 2092 | 0.0478 | [0.0321, 0.0629] | [0.0321, 0.0637] | 0.0052 | 0.0052 |
| m2_monotonic_lgbm | venn_abers | p<=0.20 | 3 | 1.7435 | [-1.0000, 7.8838] | [-1.0000, 7.8838] | 0.4837 | 0.5418 |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 895 | -0.0092 | [-0.0677, 0.0474] | [-0.0683, 0.0432] | 0.8540 | 0.8402 |
| m3_quantile_gbdt | temperature | all | 51413 | -0.0096 | [-0.0166, -0.0029] | [-0.0163, -0.0030] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | temperature | p>=0.80 | 25389 | 0.0010 | [-0.0027, 0.0046] | [-0.0029, 0.0049] | 0.4540 | 0.4788 |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 14547 | -0.0551 | [-0.0771, -0.0364] | [-0.0745, -0.0367] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | all | 136068 | -0.0493 | [-0.0531, -0.0454] | [-0.0526, -0.0462] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | platt | p>=0.80 | 22541 | 0.0008 | [-0.0027, 0.0041] | [-0.0032, 0.0042] | 0.5005 | 0.5417 |
| m3_quantile_gbdt | platt | 0.40-0.60 | 17541 | -0.1547 | [-0.1744, -0.1356] | [-0.1732, -0.1364] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | all | 104524 | -0.0193 | [-0.0252, -0.0137] | [-0.0254, -0.0130] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | beta | p>=0.80 | 34994 | 0.0026 | [-0.0043, 0.0090] | [-0.0051, 0.0100] | 0.3646 | 0.4203 |
| m3_quantile_gbdt | beta | 0.40-0.60 | 13425 | -0.0743 | [-0.0909, -0.0565] | [-0.0916, -0.0570] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | all | 88879 | -0.0167 | [-0.0233, -0.0100] | [-0.0238, -0.0104] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | isotonic | p>=0.80 | 30744 | 0.0113 | [0.0052, 0.0175] | [0.0046, 0.0179] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 18278 | -0.0808 | [-0.0951, -0.0669] | [-0.0977, -0.0646] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | all | 73362 | -0.0125 | [-0.0200, -0.0051] | [-0.0202, -0.0053] | 1.0000 | 1.0000 |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 20244 | 0.0233 | [0.0165, 0.0299] | [0.0160, 0.0309] | 0.0052 | 0.0052 |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 16608 | -0.0686 | [-0.0853, -0.0530] | [-0.0877, -0.0508] | 1.0000 | 1.0000 |

## Multiplicity
- Full-family tests: 4084 (score=2312, ROI=1772); BH q<=0.05: 1881; min BH q=0.005200; min Holm p=1.000000.

## F3 Dec-2026 zero-refit real-ask sanity check
### NBA / F3 (n=7230)
| model | cal | band | n | Brier | log-loss | ECE10 |
|---|---|---|---:|---:|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 7230 | 0.140075 | 0.449112 | 0.018771 |
| m1_unconstrained_lgbm | platt | all | 7230 | 0.140077 | 0.449193 | 0.019414 |
| m1_unconstrained_lgbm | beta | all | 7230 | 0.141194 | 0.449954 | 0.021135 |
| m1_unconstrained_lgbm | isotonic | all | 7230 | 0.140242 | 0.451040 | 0.022940 |
| m1_unconstrained_lgbm | venn_abers | all | 7230 | 0.140058 | 0.448079 | 0.019692 |
| m2_monotonic_lgbm | temperature | all | 7230 | 0.140106 | 0.449242 | 0.019891 |
| m2_monotonic_lgbm | platt | all | 7230 | 0.140108 | 0.449322 | 0.019152 |
| m2_monotonic_lgbm | beta | all | 7230 | 0.141206 | 0.450007 | 0.020303 |
| m2_monotonic_lgbm | isotonic | all | 7230 | 0.140155 | 0.450759 | 0.020561 |
| m2_monotonic_lgbm | venn_abers | all | 7230 | 0.140001 | 0.447718 | 0.018350 |
| m3_quantile_gbdt | temperature | all | 7230 | 0.441005 | 3.609145 | 0.450572 |
| m3_quantile_gbdt | platt | all | 7230 | 0.394502 | 1.994110 | 0.396924 |
| m3_quantile_gbdt | beta | all | 7230 | 0.480508 | 4.474577 | 0.458468 |
| m3_quantile_gbdt | isotonic | all | 7230 | 0.279205 | 0.788408 | 0.319116 |
| m3_quantile_gbdt | venn_abers | all | 7230 | 0.317538 | 0.880581 | 0.355872 |

Post-fee ROI (taker, date cluster):
| model | cal | band | n sel | ROI | date 95% CI |
|---|---|---|---:|---:|---|
| m1_unconstrained_lgbm | temperature | all | 507 | -0.0088 | [-0.0548, 0.0254] |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 342 | 0.0237 | [-0.0046, 0.0505] |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 6 | -0.3789 | [-1.0000, 0.4495] |
| m1_unconstrained_lgbm | platt | all | 503 | -0.0046 | [-0.0462, 0.0277] |
| m1_unconstrained_lgbm | platt | p>=0.80 | 360 | 0.0269 | [-0.0008, 0.0534] |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 5 | -0.6377 | [-1.0000, 0.1561] |
| m1_unconstrained_lgbm | beta | all | 3453 | -0.0415 | [-0.0603, -0.0221] |
| m1_unconstrained_lgbm | beta | p>=0.80 | 1897 | -0.0520 | [-0.0782, -0.0192] |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 3 | -0.4220 | [-1.0000, -0.1228] |
| m1_unconstrained_lgbm | isotonic | all | 2427 | -0.0293 | [-0.0447, -0.0148] |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 1794 | -0.0316 | [-0.0477, -0.0131] |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 8 | -0.5349 | [-1.0000, 0.0121] |
| m1_unconstrained_lgbm | venn_abers | all | 488 | -0.0214 | [-0.0704, 0.0093] |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 367 | -0.0229 | [-0.0654, 0.0039] |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 3 | -0.3671 | [-1.0000, -0.0476] |
| m2_monotonic_lgbm | temperature | all | 657 | -0.0221 | [-0.0742, 0.0174] |
| m2_monotonic_lgbm | temperature | p>=0.80 | 444 | -0.0008 | [-0.0349, 0.0283] |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 6 | -0.3789 | [-1.0000, 0.4495] |
| m2_monotonic_lgbm | platt | all | 667 | -0.0221 | [-0.0669, 0.0114] |
| m2_monotonic_lgbm | platt | p>=0.80 | 470 | -0.0026 | [-0.0301, 0.0219] |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 6 | -0.3789 | [-1.0000, 0.4495] |
| m2_monotonic_lgbm | beta | all | 3367 | -0.0419 | [-0.0597, -0.0218] |
| m2_monotonic_lgbm | beta | p>=0.80 | 1820 | -0.0540 | [-0.0800, -0.0189] |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 4 | -0.1379 | [-1.0000, 0.6949] |
| m2_monotonic_lgbm | isotonic | all | 2382 | -0.0225 | [-0.0375, -0.0089] |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 1765 | -0.0254 | [-0.0427, -0.0068] |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 17 | -0.2716 | [-0.6654, 0.1026] |
| m2_monotonic_lgbm | venn_abers | all | 748 | -0.0262 | [-0.0516, 0.0032] |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 558 | -0.0272 | [-0.0537, 0.0022] |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 1 | -1.0000 | [-1.0000, -1.0000] |
| m3_quantile_gbdt | temperature | all | 2304 | -0.0276 | [-0.0536, -0.0048] |
| m3_quantile_gbdt | temperature | p>=0.80 | 2202 | -0.0234 | [-0.0480, -0.0016] |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 2 | 1.2222 | [1.2222, 1.2222] |
| m3_quantile_gbdt | platt | all | 2262 | -0.0274 | [-0.0519, -0.0061] |
| m3_quantile_gbdt | platt | p>=0.80 | 2126 | -0.0257 | [-0.0474, -0.0059] |
| m3_quantile_gbdt | platt | 0.40-0.60 | 1 | 0.7241 | [0.7241, 0.7241] |
| m3_quantile_gbdt | beta | all | 2121 | -0.0257 | [-0.0610, 0.0014] |
| m3_quantile_gbdt | beta | p>=0.80 | 2078 | -0.0244 | [-0.0584, 0.0031] |
| m3_quantile_gbdt | beta | 0.40-0.60 | 2 | 1.2222 | [1.2222, 1.2222] |
| m3_quantile_gbdt | isotonic | all | 2478 | -0.0269 | [-0.0577, -0.0023] |
| m3_quantile_gbdt | isotonic | p>=0.80 | 2421 | -0.0272 | [-0.0555, -0.0032] |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 2 | 1.2222 | [1.2222, 1.2222] |
| m3_quantile_gbdt | venn_abers | all | 2430 | -0.0274 | [-0.0580, -0.0031] |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 2381 | -0.0281 | [-0.0570, -0.0041] |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 2 | 1.2222 | [1.2222, 1.2222] |

### NHL / F3 (n=441)
| model | cal | band | n | Brier | log-loss | ECE10 |
|---|---|---|---:|---:|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 441 | 0.132022 | 0.428679 | 0.040041 |
| m1_unconstrained_lgbm | platt | all | 441 | 0.132022 | 0.428679 | 0.040038 |
| m1_unconstrained_lgbm | beta | all | 441 | 0.146222 | 0.471257 | 0.124935 |
| m1_unconstrained_lgbm | isotonic | all | 441 | 0.147971 | 1.611597 | 0.134513 |
| m1_unconstrained_lgbm | venn_abers | all | 441 | 0.132895 | 0.429999 | 0.037831 |
| m2_monotonic_lgbm | temperature | all | 441 | 0.132030 | 0.428668 | 0.043150 |
| m2_monotonic_lgbm | platt | all | 441 | 0.132024 | 0.428653 | 0.043099 |
| m2_monotonic_lgbm | beta | all | 441 | 0.146104 | 0.470931 | 0.124569 |
| m2_monotonic_lgbm | isotonic | all | 441 | 0.148236 | 1.612029 | 0.136778 |
| m2_monotonic_lgbm | venn_abers | all | 441 | 0.132805 | 0.429720 | 0.031523 |
| m3_quantile_gbdt | temperature | all | 441 | 0.314848 | 0.886242 | 0.399361 |
| m3_quantile_gbdt | platt | all | 441 | 0.315013 | 0.886601 | 0.399559 |
| m3_quantile_gbdt | beta | all | 441 | 0.325702 | 0.919037 | 0.407625 |
| m3_quantile_gbdt | isotonic | all | 441 | 0.357911 | 1.658730 | 0.423051 |
| m3_quantile_gbdt | venn_abers | all | 441 | 0.337626 | 0.900566 | 0.411882 |

Post-fee ROI (taker, date cluster):
| model | cal | band | n sel | ROI | date 95% CI |
|---|---|---|---:|---:|---|
| m1_unconstrained_lgbm | temperature | all | 4 | -0.0991 | [-0.0991, -0.0991] |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 4 | -0.0991 | [-0.0991, -0.0991] |
| m1_unconstrained_lgbm | platt | all | 4 | -0.0991 | [-0.0991, -0.0991] |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 4 | -0.0991 | [-0.0991, -0.0991] |
| m1_unconstrained_lgbm | beta | all | 4 | -0.0991 | [-0.0991, -0.0991] |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 4 | -0.0991 | [-0.0991, -0.0991] |
| m1_unconstrained_lgbm | isotonic | all | 404 | -0.0237 | [-0.0558, 0.0043] |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 383 | -0.0163 | [-0.0419, 0.0151] |
| m1_unconstrained_lgbm | venn_abers | all | 186 | 0.0132 | [-0.0906, 0.0666] |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 182 | 0.0118 | [-0.0917, 0.0625] |
| m2_monotonic_lgbm | temperature | all | 5 | -0.0798 | [-0.3671, 0.1905] |
| m2_monotonic_lgbm | temperature | p>=0.80 | 1 | 0.1905 | [0.1905, 0.1905] |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 3 | 0.1905 | [0.1905, 0.1905] |
| m2_monotonic_lgbm | platt | all | 6 | -0.2105 | [-0.3671, -0.0991] |
| m2_monotonic_lgbm | platt | p>=0.80 | 1 | 0.1905 | [0.1905, 0.1905] |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 4 | -0.0991 | [-0.0991, -0.0991] |
| m2_monotonic_lgbm | beta | all | 3 | -0.3902 | [-0.3902, -0.3902] |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 3 | -0.3902 | [-0.3902, -0.3902] |
| m2_monotonic_lgbm | isotonic | all | 404 | -0.0237 | [-0.0558, 0.0043] |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 383 | -0.0163 | [-0.0419, 0.0151] |
| m2_monotonic_lgbm | venn_abers | all | 185 | 0.0171 | [-0.0783, 0.0666] |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 183 | 0.0134 | [-0.0870, 0.0625] |
| m3_quantile_gbdt | temperature | all | 36 | -0.0033 | [-0.0773, 0.0856] |
| m3_quantile_gbdt | temperature | p>=0.80 | 26 | -0.0624 | [-0.1076, 0.0347] |
| m3_quantile_gbdt | temperature | 0.40-0.60 | 1 | 0.8868 | [0.8868, 0.8868] |
| m3_quantile_gbdt | platt | all | 36 | -0.0033 | [-0.0773, 0.0856] |
| m3_quantile_gbdt | platt | p>=0.80 | 26 | -0.0624 | [-0.1076, 0.0347] |
| m3_quantile_gbdt | platt | 0.40-0.60 | 1 | 0.8868 | [0.8868, 0.8868] |
| m3_quantile_gbdt | beta | all | 16 | 0.0846 | [-0.0291, 0.1765] |
| m3_quantile_gbdt | beta | 0.40-0.60 | 1 | 0.8868 | [0.8868, 0.8868] |
| m3_quantile_gbdt | isotonic | all | 31 | 0.0368 | [-0.0225, 0.1532] |
| m3_quantile_gbdt | isotonic | p>=0.80 | 22 | 0.0685 | [-0.0190, 0.1532] |
| m3_quantile_gbdt | isotonic | 0.40-0.60 | 1 | 0.8868 | [0.8868, 0.8868] |
| m3_quantile_gbdt | venn_abers | all | 28 | 0.0554 | [-0.0015, 0.1605] |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 21 | 0.0660 | [-0.0190, 0.1605] |
| m3_quantile_gbdt | venn_abers | 0.40-0.60 | 1 | 0.8868 | [0.8868, 0.8868] |

### POOLED / F3 (n=7671)
| model | cal | band | n | Brier | log-loss | ECE10 |
|---|---|---|---:|---:|---:|---:|
| m1_unconstrained_lgbm | temperature | all | 7671 | 0.139533 | 0.447235 | 0.014950 |
| m1_unconstrained_lgbm | platt | all | 7671 | 0.139528 | 0.447151 | 0.014717 |
| m1_unconstrained_lgbm | beta | all | 7671 | 0.140715 | 0.448795 | 0.016842 |
| m1_unconstrained_lgbm | isotonic | all | 7671 | 0.139507 | 0.447585 | 0.014217 |
| m1_unconstrained_lgbm | venn_abers | all | 7671 | 0.139651 | 0.446513 | 0.015200 |
| m2_monotonic_lgbm | temperature | all | 7671 | 0.139588 | 0.447379 | 0.016652 |
| m2_monotonic_lgbm | platt | all | 7671 | 0.139583 | 0.447289 | 0.015497 |
| m2_monotonic_lgbm | beta | all | 7671 | 0.140782 | 0.448985 | 0.016422 |
| m2_monotonic_lgbm | isotonic | all | 7671 | 0.139654 | 0.454939 | 0.013715 |
| m2_monotonic_lgbm | venn_abers | all | 7671 | 0.139596 | 0.446758 | 0.013410 |
| m3_quantile_gbdt | temperature | all | 7671 | 0.413956 | 2.638535 | 0.425149 |
| m3_quantile_gbdt | platt | all | 7671 | 0.345219 | 1.686242 | 0.351528 |
| m3_quantile_gbdt | beta | all | 7671 | 0.480341 | 3.510415 | 0.458376 |
| m3_quantile_gbdt | isotonic | all | 7671 | 0.420093 | 4.025459 | 0.422486 |
| m3_quantile_gbdt | venn_abers | all | 7671 | 0.325168 | 0.887093 | 0.356748 |

Post-fee ROI (taker, date cluster):
| model | cal | band | n sel | ROI | date 95% CI |
|---|---|---|---:|---:|---|
| m1_unconstrained_lgbm | temperature | all | 213 | 0.0047 | [-0.0457, 0.0618] |
| m1_unconstrained_lgbm | temperature | p>=0.80 | 138 | 0.0377 | [-0.0137, 0.0816] |
| m1_unconstrained_lgbm | temperature | 0.40-0.60 | 2 | -0.1150 | [-1.0000, 0.7857] |
| m1_unconstrained_lgbm | platt | all | 227 | 0.0070 | [-0.0556, 0.0539] |
| m1_unconstrained_lgbm | platt | p>=0.80 | 132 | 0.0452 | [-0.0049, 0.0863] |
| m1_unconstrained_lgbm | platt | 0.40-0.60 | 6 | -0.0354 | [-1.0000, 1.1739] |
| m1_unconstrained_lgbm | beta | all | 3229 | -0.0406 | [-0.0562, -0.0262] |
| m1_unconstrained_lgbm | beta | p>=0.80 | 1533 | -0.0429 | [-0.0659, -0.0169] |
| m1_unconstrained_lgbm | beta | 0.40-0.60 | 9 | -0.4208 | [-1.0000, -0.2282] |
| m1_unconstrained_lgbm | isotonic | all | 993 | -0.0115 | [-0.0359, 0.0213] |
| m1_unconstrained_lgbm | isotonic | p>=0.80 | 757 | 0.0038 | [-0.0238, 0.0410] |
| m1_unconstrained_lgbm | isotonic | 0.40-0.60 | 13 | -0.2978 | [-1.0000, 0.1629] |
| m1_unconstrained_lgbm | venn_abers | all | 94 | 0.0249 | [-0.1058, 0.1336] |
| m1_unconstrained_lgbm | venn_abers | p>=0.80 | 48 | 0.0390 | [-0.0480, 0.1079] |
| m1_unconstrained_lgbm | venn_abers | 0.40-0.60 | 5 | -0.2509 | [-1.0000, 0.2346] |
| m2_monotonic_lgbm | temperature | all | 209 | 0.0011 | [-0.0602, 0.0629] |
| m2_monotonic_lgbm | temperature | p>=0.80 | 123 | 0.0623 | [0.0024, 0.1154] |
| m2_monotonic_lgbm | temperature | 0.40-0.60 | 6 | -0.3631 | [-1.0000, 1.0392] |
| m2_monotonic_lgbm | platt | all | 237 | -0.0002 | [-0.0457, 0.0459] |
| m2_monotonic_lgbm | platt | p>=0.80 | 108 | 0.0535 | [-0.0140, 0.1141] |
| m2_monotonic_lgbm | platt | 0.40-0.60 | 12 | 0.0937 | [-0.3443, 0.6949] |
| m2_monotonic_lgbm | beta | all | 3248 | -0.0403 | [-0.0556, -0.0263] |
| m2_monotonic_lgbm | beta | p>=0.80 | 1558 | -0.0415 | [-0.0648, -0.0130] |
| m2_monotonic_lgbm | beta | 0.40-0.60 | 12 | -0.2604 | [-1.0000, 0.1527] |
| m2_monotonic_lgbm | isotonic | all | 1145 | -0.0173 | [-0.0422, 0.0100] |
| m2_monotonic_lgbm | isotonic | p>=0.80 | 915 | -0.0135 | [-0.0449, 0.0185] |
| m2_monotonic_lgbm | isotonic | 0.40-0.60 | 23 | -0.0566 | [-0.3281, 0.1334] |
| m2_monotonic_lgbm | venn_abers | all | 153 | 0.0431 | [-0.0281, 0.1288] |
| m2_monotonic_lgbm | venn_abers | p>=0.80 | 88 | 0.0743 | [0.0303, 0.1143] |
| m2_monotonic_lgbm | venn_abers | 0.40-0.60 | 6 | -0.3590 | [-1.0000, 0.6758] |
| m3_quantile_gbdt | temperature | all | 1956 | -0.0229 | [-0.0423, -0.0016] |
| m3_quantile_gbdt | temperature | p>=0.80 | 1843 | -0.0211 | [-0.0448, 0.0035] |
| m3_quantile_gbdt | platt | all | 1886 | -0.0225 | [-0.0442, -0.0037] |
| m3_quantile_gbdt | platt | p>=0.80 | 1715 | -0.0195 | [-0.0445, 0.0025] |
| m3_quantile_gbdt | beta | all | 1927 | -0.0228 | [-0.0482, -0.0001] |
| m3_quantile_gbdt | beta | p>=0.80 | 1854 | -0.0206 | [-0.0464, 0.0072] |
| m3_quantile_gbdt | isotonic | all | 2228 | -0.0240 | [-0.0428, -0.0043] |
| m3_quantile_gbdt | isotonic | p>=0.80 | 2133 | -0.0220 | [-0.0417, -0.0011] |
| m3_quantile_gbdt | venn_abers | all | 2141 | -0.0193 | [-0.0404, 0.0028] |
| m3_quantile_gbdt | venn_abers | p>=0.80 | 2038 | -0.0180 | [-0.0401, 0.0060] |

## Gates
- EDGE cells: 24
  - NBA m1_unconstrained_lgbm temperature all taker
  - NBA m1_unconstrained_lgbm temperature p>=0.80 taker
  - NBA m1_unconstrained_lgbm platt all taker
  - NBA m1_unconstrained_lgbm platt p>=0.80 taker
  - NBA m1_unconstrained_lgbm isotonic p>=0.80 taker
  - NBA m1_unconstrained_lgbm venn_abers all taker
  - NBA m1_unconstrained_lgbm venn_abers p>=0.80 taker
  - NBA m2_monotonic_lgbm temperature all taker
  - NBA m2_monotonic_lgbm temperature p>=0.80 taker
  - NBA m2_monotonic_lgbm platt all taker
- DEPLOYABLE FIX cells: 36
  - NBA m1_unconstrained_lgbm temperature brier
  - NBA m1_unconstrained_lgbm temperature log_loss
  - NBA m1_unconstrained_lgbm platt brier
  - NBA m1_unconstrained_lgbm platt log_loss
  - NBA m2_monotonic_lgbm temperature brier
  - NBA m2_monotonic_lgbm temperature log_loss
  - NBA m2_monotonic_lgbm platt brier
  - NBA m2_monotonic_lgbm platt log_loss
  - NFL m1_unconstrained_lgbm temperature brier
  - NFL m1_unconstrained_lgbm temperature log_loss
  - NFL m1_unconstrained_lgbm platt brier
  - NFL m1_unconstrained_lgbm platt log_loss
  - NFL m1_unconstrained_lgbm beta brier
  - NFL m1_unconstrained_lgbm beta log_loss
  - NFL m1_unconstrained_lgbm isotonic brier
  - NFL m1_unconstrained_lgbm venn_abers brier
  - NFL m1_unconstrained_lgbm venn_abers log_loss
  - NFL m2_monotonic_lgbm temperature brier
  - NFL m2_monotonic_lgbm temperature log_loss
  - NFL m2_monotonic_lgbm platt brier

## Hygiene
- Read-only derived parquet inputs only; SQLite not opened; no bets/APIs/secrets; no raw prediction dumps created or retained; no git push.
