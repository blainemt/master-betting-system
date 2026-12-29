# FBQ-310: Cross-Game Stacking of Uncorrelated Same-Player Shooting-NO Clusters (2x3=6-Leg & 3x3=9-Leg) vs Single-Game K=3 Rollovers Under Kalshi RFQ Haircuts

**Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=True)

Research only. No SQLite database was opened; no live models, recorders, daemons, ports, bets, RFQ endpoints, or credential files were touched; no raw prediction dumps were retained. All artifacts are inside `research/freebuff_runs/`.

## 1. Design
- Eligible clusters: same-player shooting-coupled FBQ-299 mid-band NO clusters (mean NO leg fair prob `0.45-0.65`): K=2 `pts+tpm`; K=3 `pts+reb+tpm`, `pts+ast+tpm`. Additional `mixed` family pools all three tuples.
- Stacks: per slate date, non-overlapping cross-game stacks of `C in {1,2,3}` clusters drawn from distinct `gid`s. C=1 uses all eligible clusters; C=2/C=3 samples up to 40 stacks per date (30 for mixed). Mixed-K stacks span 4..9 legs; homogeneous K=3 stacks are 6 or 9 legs.
- Rollover: 2-stage sequential C=1 rollover pairs a C=1 cluster on date `d` with a C=1 cluster on the next slate date; effective cost is the product of the two single-cluster fee-inclusive costs, i.e. two separate RFQ haircuts instead of one total-leg haircut.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 NBA real-ask forward panel. Nov 28-29 excluded; zero `gid` overlap asserted.
- Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`. Historical legs use injected NBA real-ask gap pool (n=7146, median 0.0035).
- RFQ haircut `H` applied to total ticket ask product: `cost = prod_ask / H + fee`. Stress grid `H_total in {0.60, 0.70, 0.7705, 0.85}`; primary `H=0.7705`.
- `h_crit` = smallest `H` where mean fee-inclusive cost <= mean hit. Lift `L = mean(prod_hit)/mean(prod_p)`. Cross-cluster independence is checked by `L_ratio = L_stack / E[prod_c L_c]` weighted by model probability.

## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, read-only)
- Usable combo records: 221 (from 1547 jsonl lines). Definition: H = product(side leg ask prices) / combo fill price; cost = prod_ask / H + fee.
- Same-player fills available: **0**. Cross-player / unknown leg-count schedule only as reference; same-player analysis sweeps the fixed stress grid.

| Leg count bin | n | n_legs median | H median | H q25 | H q75 | price median |
|---|---:|---:|---:|---:|---:|---:|
| 2-3 | 1 | 2 | 1.0011 | 1.0011 | 1.0011 | 0.7290 |
| 4-6 | 4 | 4 | 0.9529 | 0.8874 | 1.2015 | 0.0505 |
| 7-9 | 3 | 9 | 0.9499 | 0.9443 | 1.0238 | 0.2210 |
| 10-19 | 27 | 16 | 0.7660 | 0.5717 | 0.9022 | 0.0110 |
| 20-+ | 186 | 38 | 0.5782 | 0.3685 | 0.7748 | 0.0051 |

| Cluster structure | n | H median | H q25 | H q75 |
|---|---:|---:|---:|---:|
| same_player | 0 | n/a | n/a | n/a |
| cross_player | 61 | 0.6177 | 0.3146 | 0.8238 |
| unknown_player_classification | 160 | 0.6171 | 0.4465 | 0.8308 |
| single_game_cluster | 1 | 0.9973 | 0.9973 | 0.9973 |
| multi_game_cluster | 183 | 0.6438 | 0.4629 | 0.8717 |

## 3. Pass/Fail gate
- **EDGE:** cell with post-fee `H=0.7705` ROI > 0 and date- and gid-clustered 95% CI > 0 in BOTH F1 and F2, full-family BH q <= 0.05.
- **DEPLOYABLE FIX:** C=2/C=3 stack or 2-stage rollover beats the same-family C=1 baseline on post-fee ROI@H_primary in BOTH F1 and F2, both clustered 95% CIs > 0, full-family BH q <= 0.05.

## 4. F1 / F2 tested cells (H=0.7705 taker, injected ask-gap)
| family | strategy | fold | n | mean legs | ROI [date CI] [gid CI] | L [date CI] | L_ratio vs prod(Lc) | h_crit | q_bh_full |
|---|---|---|---:|---:|---|---:|---:|---:|---:|
| mixed | C1_single | F1 | 15942 | 2.7 | +16.02% [+12.33%, +19.53%] [+12.30%, +19.65%] | 1.648 [+1.596, +1.698] | 1.000 | 0.670 | 0.002 |
| mixed | C1_single | F2 | 14742 | 2.7 | +19.16% [+15.45%, +23.01%] [+15.33%, +23.54%] | 1.694 [+1.641, +1.749] | 1.000 | 0.650 | 0.002 |
| mixed | C2_stack | F1 | 4020 | 5.4 | +48.38% [+30.47%, +66.76%] [+31.44%, +67.33%] | 2.487 [+2.183, +2.798] | 0.916 | 0.490 | 0.002 |
| mixed | C2_stack | F2 | 4170 | 5.3 | +67.24% [+45.37%, +89.63%] [+47.29%, +87.86%] | 2.795 [+2.429, +3.175] | 0.976 | 0.430 | 0.002 |
| mixed | C3_stack | F1 | 2700 | 8.0 | +42.75% [+6.97%, +83.01%] [+6.29%, +81.81%] | 4.461 [+3.345, +5.726] | 0.998 | 0.400 | 0.021 |
| mixed | C3_stack | F2 | 2670 | 8.0 | +79.66% [+35.26%, +123.46%] [+36.45%, +127.04%] | 5.731 [+4.359, +7.081] | 1.183 | 0.280 | 0.002 |
| mixed | rollover_2stage | F1 | 6360 | 5.4 | +36.23% [+23.37%, +48.53%] [+23.92%, +47.44%] | 2.749 [+2.492, +2.994] | 1.011 | 0.660 | 0.002 |
| mixed | rollover_2stage | F2 | 6320 | 5.3 | +42.53% [+29.15%, +55.31%] [+29.95%, +55.11%] | 2.877 [+2.610, +3.132] | 1.004 | 0.650 | 0.002 |
| pts+ast+tpm | C1_single | F1 | 5297 | 3.0 | +18.21% [+13.04%, +23.71%] [+12.83%, +24.26%] | 1.709 [+1.635, +1.789] | 1.000 | 0.660 | 0.002 |
| pts+ast+tpm | C1_single | F2 | 4783 | 3.0 | +22.82% [+16.82%, +28.69%] [+16.60%, +28.52%] | 1.774 [+1.688, +1.858] | 1.000 | 0.630 | 0.002 |
| pts+ast+tpm | C2_stack | F1 | 5360 | 6.0 | +44.36% [+26.11%, +63.59%] [+24.61%, +63.28%] | 2.773 [+2.426, +3.149] | 0.949 | 0.480 | 0.002 |
| pts+ast+tpm | C2_stack | F2 | 5560 | 6.0 | +56.29% [+34.35%, +80.58%] [+32.98%, +80.79%] | 3.005 [+2.590, +3.475] | 0.955 | 0.430 | 0.002 |
| pts+ast+tpm | C3_stack | F1 | 3560 | 9.0 | -28.67% [-53.69%, -3.18%] [-53.25%, -2.60%] | 3.953 [+2.601, +5.395] | 0.792 | nan | 1.000 |
| pts+ast+tpm | C3_stack | F2 | 3560 | 9.0 | +0.92% [-32.94%, +39.05%] [-28.79%, +36.54%] | 5.621 [+3.716, +7.748] | 1.006 | 0.750 | 0.684 |
| pts+ast+tpm | rollover_2stage | F1 | 6360 | 6.0 | +37.96% [+22.73%, +53.87%] [+21.90%, +54.60%] | 2.884 [+2.563, +3.217] | 0.988 | 0.660 | 0.002 |
| pts+ast+tpm | rollover_2stage | F2 | 6320 | 6.0 | +54.55% [+39.66%, +72.21%] [+37.42%, +72.26%] | 3.224 [+2.907, +3.589] | 1.024 | 0.620 | 0.002 |
| pts+reb+tpm | C1_single | F1 | 5493 | 3.0 | +21.93% [+16.57%, +27.41%] [+16.90%, +27.08%] | 1.763 [+1.685, +1.844] | 1.000 | 0.640 | 0.002 |
| pts+reb+tpm | C1_single | F2 | 5146 | 3.0 | +28.29% [+22.37%, +34.31%] [+22.60%, +33.85%] | 1.856 [+1.770, +1.942] | 1.000 | 0.600 | 0.002 |
| pts+reb+tpm | C2_stack | F1 | 5360 | 6.0 | +67.54% [+45.24%, +91.67%] [+45.28%, +91.90%] | 3.236 [+2.797, +3.705] | 1.041 | 0.400 | 0.002 |
| pts+reb+tpm | C2_stack | F2 | 5560 | 6.0 | +67.47% [+48.62%, +87.21%] [+47.80%, +88.75%] | 3.246 [+2.885, +3.629] | 0.942 | 0.400 | 0.002 |
| pts+reb+tpm | C3_stack | F1 | 3560 | 9.0 | +15.13% [-18.88%, +50.54%] [-15.79%, +48.58%] | 6.381 [+4.461, +8.351] | 1.165 | 0.490 | 0.358 |
| pts+reb+tpm | C3_stack | F2 | 3560 | 9.0 | +26.42% [-9.42%, +67.19%] [-11.44%, +67.62%] | 7.146 [+5.101, +9.441] | 1.117 | 0.380 | 0.171 |
| pts+reb+tpm | rollover_2stage | F1 | 6360 | 6.0 | +57.20% [+38.41%, +75.27%] [+39.52%, +73.36%] | 3.280 [+2.884, +3.655] | 1.055 | 0.620 | 0.002 |
| pts+reb+tpm | rollover_2stage | F2 | 6320 | 6.0 | +57.26% [+38.41%, +77.07%] [+39.26%, +74.13%] | 3.291 [+2.899, +3.703] | 0.955 | 0.620 | 0.002 |
| pts+tpm | C1_single | F1 | 5152 | 2.0 | +11.58% [+8.46%, +14.75%] [+8.28%, +14.75%] | 1.556 [+1.512, +1.600] | 1.000 | 0.690 | 0.002 |
| pts+tpm | C1_single | F2 | 4813 | 2.0 | +12.26% [+8.98%, +15.51%] [+8.40%, +15.90%] | 1.567 [+1.521, +1.612] | 1.000 | 0.690 | 0.002 |
| pts+tpm | C2_stack | F1 | 5360 | 4.0 | +59.19% [+46.03%, +72.97%] [+45.80%, +73.22%] | 2.359 [+2.165, +2.564] | 0.974 | 0.480 | 0.002 |
| pts+tpm | C2_stack | F2 | 5560 | 4.0 | +67.03% [+54.31%, +79.97%] [+55.09%, +79.93%] | 2.481 [+2.292, +2.672] | 1.010 | 0.460 | 0.002 |
| pts+tpm | C3_stack | F1 | 3600 | 6.0 | +127.57% [+90.16%, +169.25%] [+92.27%, +165.99%] | 4.269 [+3.554, +5.043] | 1.133 | 0.280 | 0.002 |
| pts+tpm | C3_stack | F2 | 3560 | 6.0 | +118.80% [+82.81%, +157.00%] [+88.23%, +150.68%] | 4.143 [+3.463, +4.867] | 1.076 | 0.300 | 0.002 |
| pts+tpm | rollover_2stage | F1 | 6360 | 4.0 | +31.03% [+22.24%, +39.44%] [+22.94%, +39.74%] | 2.547 [+2.377, +2.712] | 1.052 | 0.670 | 0.002 |
| pts+tpm | rollover_2stage | F2 | 6320 | 4.0 | +27.91% [+18.47%, +37.53%] [+19.01%, +36.71%] | 2.493 [+2.311, +2.679] | 1.015 | 0.680 | 0.002 |

## 5. Cross-cluster independence check
`L_ratio ~ 1` means the stack lift equals the product of constituent single-cluster lifts (independent cross-game residuals).

| family | fold | C | n | L_stack | prod(L_c) expected | L_ratio [date CI] |
|---|---|---|---:|---:|---:|---|
| mixed | F1 | C2_stack | 4020 | 2.487 | 2.714 | 0.916 [+0.805, +1.031] |
| mixed | F1 | C3_stack | 2700 | 4.461 | 4.469 | 0.998 [+0.749, +1.278] |
| mixed | F2 | C2_stack | 4170 | 2.795 | 2.864 | 0.976 [+0.849, +1.106] |
| mixed | F2 | C3_stack | 2670 | 5.731 | 4.845 | 1.183 [+0.896, +1.467] |
| pts+ast+tpm | F1 | C2_stack | 5360 | 2.773 | 2.921 | 0.949 [+0.831, +1.078] |
| pts+ast+tpm | F1 | C3_stack | 3560 | 3.953 | 4.992 | 0.792 [+0.521, +1.081] |
| pts+ast+tpm | F2 | C2_stack | 5560 | 3.005 | 3.148 | 0.955 [+0.823, +1.104] |
| pts+ast+tpm | F2 | C3_stack | 3560 | 5.621 | 5.585 | 1.006 [+0.665, +1.387] |
| pts+reb+tpm | F1 | C2_stack | 5360 | 3.236 | 3.108 | 1.041 [+0.900, +1.192] |
| pts+reb+tpm | F1 | C3_stack | 3560 | 6.381 | 5.479 | 1.165 [+0.814, +1.524] |
| pts+reb+tpm | F2 | C2_stack | 5560 | 3.246 | 3.446 | 0.942 [+0.837, +1.053] |
| pts+reb+tpm | F2 | C3_stack | 3560 | 7.146 | 6.397 | 1.117 [+0.797, +1.476] |
| pts+tpm | F1 | C2_stack | 5360 | 2.359 | 2.421 | 0.974 [+0.894, +1.059] |
| pts+tpm | F1 | C3_stack | 3600 | 4.269 | 3.767 | 1.133 [+0.943, +1.339] |
| pts+tpm | F2 | C2_stack | 5560 | 2.481 | 2.456 | 1.010 [+0.933, +1.088] |
| pts+tpm | F2 | C3_stack | 3560 | 4.143 | 3.850 | 1.076 [+0.900, +1.264] |

## 6. Strategy comparisons vs baseline (paired cluster bootstrap)
| family | comparison | fold | nA/nB | diff ROI [date/gid CI] p | diff h_crit [date/gid CI] p | diff L p |
|---|---|---|---|---|---|---|
| mixed | C2_vs_C1 | F1 | 4020/15942 | +32.36% [+14.77%, +51.70%]/[+14.84%, +51.21%] p=0.001 | -0.180 [-0.240, -0.100]/[-0.240, -0.100] p=0.001 | 1.000 |
| mixed | C2_vs_C1 | F2 | 4170/14742 | +48.08% [+28.74%, +69.68%]/[+27.41%, +66.42%] p=0.001 | -0.220 [-0.270, -0.160]/[-0.270, -0.150] p=0.001 | 1.000 |
| mixed | C2_vs_rollover | F1 | 4020/6360 | +12.15% [-8.21%, +32.73%]/[-8.26%, +32.21%] p=0.127 | -0.170 [-0.240, -0.090]/[-0.240, -0.090] p=0.001 | 0.088 |
| mixed | C2_vs_rollover | F2 | 4170/6320 | +24.71% [+3.49%, +44.64%]/[+1.98%, +46.64%] p=0.017 | -0.220 [-0.270, -0.150]/[-0.270, -0.150] p=0.001 | 0.325 |
| mixed | C3_vs_C1 | F1 | 2700/15942 | +26.74% [-9.53%, +66.63%]/[-12.18%, +64.93%] p=0.086 | -0.270 [-0.390, +0.020]/[-0.390, +0.040] p=0.038 | 1.000 |
| mixed | C3_vs_C1 | F2 | 2670/14742 | +60.50% [+20.15%, +101.25%]/[+21.63%, +104.00%] p=0.004 | -0.370 [-0.430, -0.240]/[-0.440, -0.250] p=0.001 | 1.000 |
| mixed | rollover_vs_C1 | F1 | 6360/15942 | +20.21% [+8.64%, +32.58%]/[+9.66%, +31.13%] p=0.001 | -0.010 [-0.030, +0.030]/[-0.030, +0.030] p=0.544 | 1.000 |
| mixed | rollover_vs_C1 | F2 | 6320/14742 | +23.37% [+11.42%, +35.09%]/[+11.41%, +34.32%] p=0.001 | +0.000 [-0.030, +0.030]/[-0.030, +0.030] p=0.601 | 1.000 |
| pts+ast+tpm | C2_vs_C1 | F1 | 5360/5297 | +26.16% [+9.40%, +42.21%]/[+7.58%, +44.98%] p=0.005 | -0.180 [-0.240, -0.100]/[-0.250, -0.080] p=0.002 | 1.000 |
| pts+ast+tpm | C2_vs_C1 | F2 | 5560/4783 | +33.47% [+14.90%, +54.37%]/[+12.74%, +55.56%] p=0.001 | -0.200 [-0.250, -0.120]/[-0.260, -0.110] p=0.001 | 1.000 |
| pts+ast+tpm | C2_vs_rollover | F1 | 5360/6360 | +6.41% [-18.36%, +30.14%]/[-18.77%, +31.66%] p=0.343 | -0.180 [-0.260, -0.090]/[-0.260, -0.080] p=0.002 | 0.341 |
| pts+ast+tpm | C2_vs_rollover | F2 | 5560/6320 | +1.74% [-23.96%, +28.51%]/[-26.06%, +31.65%] p=0.480 | -0.190 [-0.260, -0.100]/[-0.270, -0.100] p=0.002 | 0.219 |
| pts+ast+tpm | C3_vs_C1 | F1 | 3560/5297 | -46.88% [-69.16%, -21.92%]/[-70.40%, -20.10%] p=1.000 | +nan [-0.023, +1.281]/[-0.070, +1.317] p=0.955 | 1.000 |
| pts+ast+tpm | C3_vs_C1 | F2 | 3560/4783 | -21.90% [-54.09%, +11.57%]/[-53.09%, +14.62%] p=0.904 | +0.120 [-0.310, +1.110]/[-0.320, +1.170] p=0.542 | 1.000 |
| pts+ast+tpm | rollover_vs_C1 | F1 | 6360/5297 | +19.75% [+4.23%, +36.93%]/[+4.45%, +35.37%] p=0.009 | +0.000 [-0.040, +0.050]/[-0.030, +0.050] p=0.687 | 1.000 |
| pts+ast+tpm | rollover_vs_C1 | F2 | 6320/4783 | +31.73% [+16.08%, +47.00%]/[+15.76%, +47.38%] p=0.001 | -0.010 [-0.040, +0.030]/[-0.040, +0.030] p=0.474 | 1.000 |
| pts+reb+tpm | C2_vs_C1 | F1 | 5360/5493 | +45.61% [+25.45%, +66.57%]/[+24.47%, +67.97%] p=0.001 | -0.240 [-0.290, -0.180]/[-0.290, -0.170] p=0.001 | 1.000 |
| pts+reb+tpm | C2_vs_C1 | F2 | 5560/5146 | +39.19% [+21.23%, +58.03%]/[+19.32%, +59.23%] p=0.001 | -0.200 [-0.250, -0.150]/[-0.260, -0.140] p=0.001 | 1.000 |
| pts+reb+tpm | C2_vs_rollover | F1 | 5360/6360 | +10.34% [-14.71%, +35.31%]/[-17.35%, +38.67%] p=0.233 | -0.220 [-0.280, -0.150]/[-0.290, -0.140] p=0.001 | 0.443 |
| pts+reb+tpm | C2_vs_rollover | F2 | 5560/6320 | +10.21% [-13.49%, +31.17%]/[-13.97%, +33.00%] p=0.206 | -0.220 [-0.270, -0.150]/[-0.270, -0.150] p=0.001 | 0.413 |
| pts+reb+tpm | C3_vs_C1 | F1 | 3560/5493 | -6.80% [-39.56%, +29.52%]/[-38.38%, +27.83%] p=0.669 | -0.150 [-0.370, +0.840]/[-0.370, +0.889] p=0.295 | 1.000 |
| pts+reb+tpm | C3_vs_C1 | F2 | 3560/5146 | -1.86% [-35.70%, +38.95%]/[-39.19%, +40.63%] p=0.567 | -0.220 [-0.390, +0.375]/[-0.390, +0.487] p=0.151 | 1.000 |
| pts+reb+tpm | rollover_vs_C1 | F1 | 6360/5493 | +35.27% [+18.79%, +53.12%]/[+19.05%, +51.74%] p=0.001 | -0.020 [-0.050, +0.020]/[-0.050, +0.020] p=0.249 | 1.000 |
| pts+reb+tpm | rollover_vs_C1 | F2 | 6320/5146 | +28.98% [+12.46%, +46.76%]/[+12.68%, +45.50%] p=0.001 | +0.020 [-0.020, +0.050]/[-0.020, +0.050] p=0.854 | 1.000 |
| pts+tpm | C2_vs_C1 | F1 | 5360/5152 | +47.60% [+35.73%, +59.80%]/[+35.09%, +60.35%] p=0.001 | -0.210 [-0.240, -0.180]/[-0.250, -0.170] p=0.001 | 1.000 |
| pts+tpm | C2_vs_C1 | F2 | 5560/4813 | +54.77% [+43.80%, +66.57%]/[+43.57%, +67.54%] p=0.001 | -0.230 [-0.250, -0.200]/[-0.260, -0.200] p=0.001 | 1.000 |
| pts+tpm | C2_vs_rollover | F1 | 5360/6360 | +28.16% [+14.69%, +43.07%]/[+13.67%, +43.09%] p=0.001 | -0.190 [-0.230, -0.150]/[-0.230, -0.150] p=0.001 | 0.057 |
| pts+tpm | C2_vs_rollover | F2 | 5560/6320 | +39.12% [+25.28%, +54.15%]/[+24.11%, +53.72%] p=0.001 | -0.220 [-0.260, -0.180]/[-0.260, -0.180] p=0.001 | 0.443 |
| pts+tpm | C3_vs_C1 | F1 | 3600/5152 | +115.98% [+79.38%, +156.98%]/[+77.58%, +152.37%] p=0.001 | -0.410 [-0.440, -0.350]/[-0.450, -0.340] p=0.001 | 1.000 |
| pts+tpm | C3_vs_C1 | F2 | 3560/4813 | +106.54% [+73.08%, +140.42%]/[+74.89%, +140.73%] p=0.001 | -0.390 [-0.430, -0.330]/[-0.440, -0.330] p=0.001 | 1.000 |
| pts+tpm | rollover_vs_C1 | F1 | 6360/5152 | +19.45% [+11.31%, +27.43%]/[+12.78%, +26.80%] p=0.001 | -0.020 [-0.040, +0.010]/[-0.040, +0.000] p=0.160 | 1.000 |
| pts+tpm | rollover_vs_C1 | F2 | 6320/4813 | +15.65% [+6.31%, +24.53%]/[+7.14%, +23.43%] p=0.002 | -0.010 [-0.030, +0.020]/[-0.030, +0.020] p=0.523 | 1.000 |

## 7. ROI at H stress grid across F1 / F2 / F3
| H | fold | cells | positive ROI | best cell |
|---|---|---:|---:|---|
| 0.6 | F1 | 16 | 7 | pts+tpm C3_stack +88.61% |
| 0.6 | F2 | 16 | 8 | pts+tpm C3_stack +81.52% |
| 0.6 | F3 | 0 | 0 | n/a |
| 0.7 | F1 | 16 | 15 | pts+tpm C3_stack +112.04% |
| 0.7 | F2 | 16 | 15 | pts+tpm C3_stack +103.95% |
| 0.7 | F3 | 0 | 0 | n/a |
| 0.7705 | F1 | 16 | 15 | pts+tpm C3_stack +127.57% |
| 0.7705 | F2 | 16 | 16 | pts+tpm C3_stack +118.80% |
| 0.7705 | F3 | 0 | 0 | n/a |
| 0.85 | F1 | 16 | 15 | pts+tpm C3_stack +144.17% |
| 0.85 | F2 | 16 | 16 | pts+tpm C3_stack +134.66% |
| 0.85 | F3 | 0 | 0 | n/a |

## 8. Gate rows (EDGE)
| family | strategy | F1 ROI q | F2 ROI q | edge both |
|---|---|---|---|---|
| mixed | C1_single | +16.02% 0.002 | +19.16% 0.002 | True |
| mixed | C2_stack | +48.38% 0.002 | +67.24% 0.002 | True |
| mixed | C3_stack | +42.75% 0.021 | +79.66% 0.002 | True |
| mixed | rollover_2stage | +36.23% 0.002 | +42.53% 0.002 | True |
| pts+ast+tpm | C1_single | +18.21% 0.002 | +22.82% 0.002 | True |
| pts+ast+tpm | C2_stack | +44.36% 0.002 | +56.29% 0.002 | True |
| pts+ast+tpm | C3_stack | -28.67% 1.000 | +0.92% 0.684 | False |
| pts+ast+tpm | rollover_2stage | +37.96% 0.002 | +54.55% 0.002 | True |
| pts+reb+tpm | C1_single | +21.93% 0.002 | +28.29% 0.002 | True |
| pts+reb+tpm | C2_stack | +67.54% 0.002 | +67.47% 0.002 | True |
| pts+reb+tpm | C3_stack | +15.13% 0.358 | +26.42% 0.171 | False |
| pts+reb+tpm | rollover_2stage | +57.20% 0.002 | +57.26% 0.002 | True |
| pts+tpm | C1_single | +11.58% 0.002 | +12.26% 0.002 | True |
| pts+tpm | C2_stack | +59.19% 0.002 | +67.03% 0.002 | True |
| pts+tpm | C3_stack | +127.57% 0.002 | +118.80% 0.002 | True |
| pts+tpm | rollover_2stage | +31.03% 0.002 | +27.91% 0.002 | True |

## 9. Deployable-fix comparisons (vs C=1 baseline)
| family | comparison | F1 dROI q | F2 dROI q | beats baseline ROI both |
|---|---|---|---|---|
| mixed | C2_vs_C1 | +32.36% 0.002 | +48.08% 0.002 | True |
| mixed | C3_vs_C1 | +26.74% 0.153 | +60.50% 0.008 | False |
| mixed | rollover_vs_C1 | +20.21% 0.002 | +23.37% 0.002 | True |
| pts+ast+tpm | C2_vs_C1 | +26.16% 0.010 | +33.47% 0.002 | True |
| pts+ast+tpm | C3_vs_C1 | -46.88% 1.000 | -21.90% 1.000 | False |
| pts+ast+tpm | rollover_vs_C1 | +19.75% 0.017 | +31.73% 0.002 | True |
| pts+reb+tpm | C2_vs_C1 | +45.61% 0.002 | +39.19% 0.002 | True |
| pts+reb+tpm | C3_vs_C1 | -6.80% 0.874 | -1.86% 0.757 | False |
| pts+reb+tpm | rollover_vs_C1 | +35.27% 0.002 | +28.98% 0.002 | True |
| pts+tpm | C2_vs_C1 | +47.60% 0.002 | +54.77% 0.002 | True |
| pts+tpm | C3_vs_C1 | +115.98% 0.002 | +106.54% 0.002 | True |
| pts+tpm | rollover_vs_C1 | +19.45% 0.002 | +15.65% 0.004 | True |

## 10. Log-wealth compounding ($1-payout integer stakes, fractional Kelly lambda=0.25, caps 5%/ticket & 50%/date, start $1000)
Probability forecast uses test-season model prob times train-fold empirical coverage lift (strictly train-only).

| fold | family | strategy | dates | bets | spend | realized ROI | total logW | logW 95% date CI | final bankroll | max DD | ruin |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| F1 | mixed | C1_single | 160 | 15696 | 2078722493.96 | +15.89% | +12.7080 | [+982.72%, +1563.34%] | 330381353.04 | 0.272 | False |
| F1 | mixed | C2_stack | 134 | 4019 | 1572250048.39 | +15.30% | +12.3909 | [+564.82%, +1923.63%] | 240602076.61 | 0.686 | False |
| F1 | mixed | C3_stack | 90 | 2248 | 87163.40 | +43.00% | +3.6503 | [+85.24%, +667.84%] | 38484.60 | 0.314 | False |
| F1 | mixed | rollover_2stage | 159 | 6348 | 1626356427.76 | +22.26% | +12.7995 | [+735.82%, +1849.62%] | 362026592.24 | 0.611 | False |
| F1 | pts+ast+tpm | C1_single | 160 | 5206 | 77339457.59 | +31.39% | +10.0973 | [+679.72%, +1345.57%] | 24276386.41 | 0.380 | False |
| F1 | pts+ast+tpm | C2_stack | 134 | 5360 | 12411330.13 | +41.52% | +8.5476 | [+391.60%, +1293.24%] | 5154449.87 | 0.445 | False |
| F1 | pts+ast+tpm | C3_stack | 89 | 944 | 573.76 | -30.11% | -0.1897 | [-48.38%, +15.60%] | 827.24 | 0.238 | False |
| F1 | pts+ast+tpm | rollover_2stage | 159 | 6349 | 4116179.53 | +105.34% | +8.3749 | [+438.81%, +1264.21%] | 4337006.47 | 0.557 | False |
| F1 | pts+reb+tpm | C1_single | 160 | 5486 | 7353390511.01 | +14.30% | +13.8656 | [+1042.94%, +1724.29%] | 1051398254.99 | 0.313 | False |
| F1 | pts+reb+tpm | C2_stack | 134 | 5360 | 115037000165.62 | +26.09% | +17.2171 | [+908.33%, +2575.21%] | 30012097601.38 | 0.694 | False |
| F1 | pts+reb+tpm | C3_stack | 89 | 2754 | 5793.22 | +22.07% | +0.8236 | [-77.45%, +231.96%] | 2278.78 | 0.303 | False |
| F1 | pts+reb+tpm | rollover_2stage | 159 | 6360 | 111534117388.60 | +69.12% | +18.1606 | [+1061.74%, +2564.32%] | 77096354985.40 | 0.645 | False |
| F1 | pts+tpm | C1_single | 160 | 5005 | 21710713.62 | +9.62% | +7.6446 | [+520.65%, +976.77%] | 2089337.38 | 0.329 | False |
| F1 | pts+tpm | C2_stack | 134 | 5360 | 5312812388058118.00 | +18.30% | +27.6030 | [+2045.86%, +3510.28%] | 972336255830800.50 | 0.695 | False |
| F1 | pts+tpm | C3_stack | 90 | 3600 | 356354403738527.81 | +60.54% | +26.0974 | [+1819.78%, +3466.27%] | 215753136756000.19 | 0.552 | False |
| F1 | pts+tpm | rollover_2stage | 159 | 6313 | 7680030163.43 | +20.01% | +14.2453 | [+931.58%, +1907.30%] | 1536858199.57 | 0.796 | False |
| F2 | mixed | C1_single | 159 | 14517 | 18595198422.71 | +16.63% | +14.9444 | [+1157.39%, +1856.29%] | 3092343338.29 | 0.375 | False |
| F2 | mixed | C2_stack | 139 | 4170 | 75921013810.21 | +42.32% | +17.2853 | [+1021.07%, +2368.26%] | 32129971512.79 | 0.564 | False |
| F2 | mixed | C3_stack | 89 | 2057 | 83679.65 | +128.21% | +4.6848 | [+211.27%, +749.85%] | 108284.35 | 0.332 | False |
| F2 | mixed | rollover_2stage | 158 | 6313 | 11697341244.52 | +24.29% | +14.8598 | [+918.97%, +2019.20%] | 2841462744.48 | 0.548 | False |
| F2 | pts+ast+tpm | C1_single | 159 | 4713 | 674928498.05 | +32.68% | +12.3040 | [+922.70%, +1540.57%] | 220582299.95 | 0.259 | False |
| F2 | pts+ast+tpm | C2_stack | 139 | 5560 | 736596100.62 | +28.65% | +12.2596 | [+730.70%, +1745.89%] | 211003217.38 | 0.476 | False |
| F2 | pts+ast+tpm | C3_stack | 89 | 926 | 763.59 | +86.36% | +0.5065 | [-16.27%, +130.13%] | 1659.41 | 0.139 | False |
| F2 | pts+ast+tpm | rollover_2stage | 158 | 6311 | 995760246.79 | +40.85% | +12.9159 | [+874.40%, +1716.87%] | 406741318.21 | 0.444 | False |
| F2 | pts+reb+tpm | C1_single | 159 | 5132 | 170867220416.54 | +17.97% | +17.2397 | [+1307.67%, +2083.47%] | 30698137576.46 | 0.298 | False |
| F2 | pts+reb+tpm | C2_stack | 139 | 5560 | 218502213513.76 | +90.43% | +19.1017 | [+1247.42%, +2586.03%] | 197591919544.24 | 0.447 | False |
| F2 | pts+reb+tpm | C3_stack | 89 | 2035 | 2778.57 | +27.69% | +0.5707 | [-44.49%, +168.88%] | 1769.43 | 0.341 | False |
| F2 | pts+reb+tpm | rollover_2stage | 158 | 6319 | 26232598911.68 | +47.60% | +16.3403 | [+1032.67%, +2245.19%] | 12488019728.32 | 0.726 | False |
| F2 | pts+tpm | C1_single | 159 | 4674 | 6337247.31 | +10.88% | +6.5376 | [+403.18%, +901.15%] | 690617.69 | 0.407 | False |
| F2 | pts+tpm | C2_stack | 139 | 5560 | 94685092674351744.00 | +87.47% | +32.0477 | [+2471.09%, +3913.17%] | 82819363232716864.00 | 0.569 | False |
| F2 | pts+tpm | C3_stack | 89 | 3560 | 9579784807192.68 | +161.65% | +23.4632 | [+1624.31%, +3158.17%] | 15485428793407.32 | 0.670 | False |
| F2 | pts+tpm | rollover_2stage | 158 | 6285 | 1009495531.78 | +31.66% | +12.6747 | [+739.33%, +1762.11%] | 319570741.22 | 0.750 | False |

## 11. Multiplicity summary
- Full family size: 128 (cell ROI tests + comparison ROI/h_crit/L tests); BH q<=0.05: 69; Holm <=0.05: 0; min BH q=0.002131202131202131; min Holm p=0.12787212787212787; min raw p=0.000999000999000999.

## 12. F3 Dec-2026 zero-refit real-ask sanity check
Evaluated F3 cells: 0; insufficient/small-n: 12.

| family | strategy | n | ROI@0.7705 | h_crit | q_bh_f3 |
|---|---|---:|---|---:|---:|
| pts+tpm | C1_single | 6 | insufficient | n/a | n/a |
| pts+tpm | C2_stack | 2 | insufficient | n/a | n/a |
| pts+tpm | C3_stack | 0 | insufficient | n/a | n/a |
| pts+reb+tpm | C1_single | 1 | insufficient | n/a | n/a |
| pts+reb+tpm | C2_stack | 0 | insufficient | n/a | n/a |
| pts+reb+tpm | C3_stack | 0 | insufficient | n/a | n/a |
| pts+ast+tpm | C1_single | 2 | insufficient | n/a | n/a |
| pts+ast+tpm | C2_stack | 0 | insufficient | n/a | n/a |
| pts+ast+tpm | C3_stack | 0 | insufficient | n/a | n/a |
| mixed | C1_single | 9 | insufficient | n/a | n/a |
| mixed | C2_stack | 5 | insufficient | n/a | n/a |
| mixed | C3_stack | 0 | insufficient | n/a | n/a |

## 13. Limitations
- fs_nba_base covers the prop-panel subset of games (~420-440/season); main lines have fair leg probabilities centered near 0.5, so mid-band NO clusters are the main historical universe.
- No same-player multi-leg fills exist in `real_kalshi_combos.jsonl`; the same-player stacked-combo haircut cannot be estimated directly and is stress-swept on {0.60, 0.70, 0.7705, 0.85}. Cross-player leg-count H medians are reference only.
- C=2/C=3 stacks are sampled (up to 40/date, 30/date mixed) instead of enumerating all combinations; anchor-gid clustering assigns each stack to its smallest gid for the gid bootstrap. Date-clustered CIs are the primary inference.
- The exact Kalshi fee has a $0.01 rounding floor per contract (`ceil`), which is large relative to low-probability multi-leg ticket prices and materially affects 6-9 leg stacks.
- F3 real-ask panel only has sparse mid-band NBA same-player legs in Dec 2026, so F3 cannot confirm or refute the F1/F2 mid-band cells.
