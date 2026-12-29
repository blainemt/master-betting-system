# FBQ-299: Same-Player Cross-Stat NO Lift Decomposition by Stat-Pair Mechanism & Break-Even h_crit Frontier

**Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=True)

Research only. No SQLite database was opened; no live models, recoders, daemons, ports, bets, RFQ endpoints, or credential files were touched; no raw prediction dumps were retained. All artifacts are inside `research/freebuff_runs/`.

## 1. Design
- Same-player aligned K=2 pairs (6) and K=3 triples (4) over PTS/REB/AST/3PM, both NO and YES, across 3 leg-probability bands: low `<0.45`, mid `0.45-0.65`, high `>0.65` (band = mean side leg fair probability).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 NBA real-ask forward panel. Nov 28-29 excluded; zero gid overlap asserted.
- Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`. Historical legs use injected FBQ-215 NBA real-ask gap pool (n=7146, median 0.0035).
- `h_crit` = smallest RFQ haircut H where mean fee-inclusive cost `prod_ask/H + fee` <= mean hit. ROI is reported at H in {0.7705, 0.85, 0.90, 0.9660}.
- Lift `L = mean(prod_hit)/mean(prod_p)`. Minutes decomposition: `L_within_minutes` = population-weighted average of realized-minutes-decile conditional lifts (prior-date decile edges, t<d); `L_minutes_shock = L - L_within_minutes`.
- Multiplicity: BH and Holm across the FULL F1/F2 tested-cell family using `p_max = max(p_date, p_gid)` from B=1000 date- and gid-clustered bootstraps. Separate per-cluster q-values also reported.

## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, read-only)
- Usable combo records: 221 (from 1547 jsonl lines). Definition: H = product(side leg ask prices) / combo fill price; cost = prod_ask / H + fee.
- cross-player: n=61, n_legs median=37, H median=0.6177 (q25=0.3146, q75=0.8238), price median=0.0055.
- unknown-classification: n=160, n_legs median=35, H median=0.6171 (q25=0.4465, q75=0.8308), price median=0.0064.
- Same-player fills available: **0**. No same-player multi-leg fills are present in the real Kalshi fill ledger; empirical same-player haircut cannot be estimated directly from fills, so the same-player NO analysis sweeps the fixed H grid {0.7705, 0.85, 0.90, 0.9660}. Cross-player fills are reported as a reference only.

## 3. Pass/Fail gate
- **EDGE:** cell with post-fee H=0.7705 ROI > 0 and date- and gid-clustered 95% CI > 0 in BOTH F1 and F2, BH q <= 0.05 across full family.
- **DEPLOYABLE FIX:** paired OOS lift improvement over the pooled same-K/side/band baseline with both-cluster 95% CI > 0 and BH q <= 0.05 in BOTH F1 and F2.

## 4. F1 / F2 tested cells (H=0.7705, taker fee + injected NBA ask-gap)
Sorted by minimum of F1/F2 ROI. Cells are tuple x side x band. `L_within`/`L_shock` are the minutes decomposition; F1/F2 h_crit is the break-even haircut.

| K | tuple | mech | side | band | F1 n | F1 L (within/shock) | F1 ROI [date CI] [gid CI] | F1 h_crit | F1 q_bh | F2 n | F2 L (within/shock) | F2 ROI [date CI] [gid CI] | F2 h_crit | F2 q_bh |
|---|---|---|---|---|---:|---|---|---:|---:|---:|---|---|---:|---:|
| 3 | pts+reb+tpm | shooting_coupled | NO | low | 281 | 2.622 (2.632/-0.011) | +79.67% [+41.90%, +120.31%] [+38.84%, +120.53%] | 0.432 | 0.010 | 254 | 1.896 (1.904/-0.008) | +30.01% [-12.75%, +70.93%] [-6.32%, +69.52%] | 0.582 | 0.456 |
| 3 | pts+reb+tpm | shooting_coupled | NO | mid | 5493 | 1.763 (1.744/+0.019) | +21.91% [+16.93%, +27.53%] [+16.86%, +26.49%] | 0.632 | 0.010 | 5146 | 1.856 (1.845/+0.011) | +28.41% [+22.83%, +34.01%] [+22.60%, +33.95%] | 0.599 | 0.010 |
| 3 | pts+reb+ast | other_mixed | NO | low | 202 | 1.774 (1.778/-0.004) | +21.23% [-15.26%, +60.16%] [-16.65%, +60.55%] | 0.626 | 0.537 | 173 | 1.730 (1.736/-0.005) | +18.82% [-19.92%, +58.67%] [-23.59%, +64.02%] | 0.639 | 0.656 |
| 3 | pts+ast+tpm | shooting_coupled | NO | mid | 5297 | 1.709 (1.692/+0.017) | +18.12% [+12.93%, +23.16%] [+12.42%, +23.66%] | 0.652 | 0.010 | 4783 | 1.774 (1.762/+0.012) | +22.67% [+16.80%, +28.08%] [+16.68%, +28.37%] | 0.628 | 0.010 |
| 3 | pts+ast+tpm | shooting_coupled | NO | low | 376 | 1.718 (1.732/-0.013) | +17.47% [-11.16%, +48.70%] [-10.98%, +46.39%] | 0.647 | 0.505 | 328 | 2.107 (2.139/-0.032) | +43.43% [+11.33%, +76.64%] [+12.95%, +74.35%] | 0.529 | 0.025 |
| 3 | pts+ast+tpm | shooting_coupled | YES | low | 828 | 1.736 (1.695/+0.041) | +17.51% [-3.05%, +37.63%] [-3.80%, +37.88%] | 0.646 | 0.302 | 685 | 1.681 (1.666/+0.015) | +14.53% [-5.40%, +35.47%] [-7.52%, +35.61%] | 0.665 | 0.456 |
| 2 | pts+tpm | shooting_coupled | NO | mid | 5152 | 1.556 (1.548/+0.008) | +11.48% [+8.34%, +14.95%] [+8.44%, +14.74%] | 0.687 | 0.010 | 4813 | 1.567 (1.561/+0.006) | +12.46% [+9.21%, +15.63%] [+8.82%, +16.05%] | 0.681 | 0.010 |
| 3 | pts+reb+tpm | shooting_coupled | YES | mid | 5019 | 1.585 (1.587/-0.002) | +9.67% [+3.45%, +15.67%] [+3.84%, +16.04%] | 0.705 | 0.018 | 4713 | 1.574 (1.578/-0.005) | +8.96% [+2.91%, +14.72%] [+3.15%, +14.43%] | 0.708 | 0.010 |
| 2 | pts+tpm | shooting_coupled | NO | low | 656 | 1.554 (1.558/-0.004) | +8.46% [-5.15%, +22.39%] [-4.81%, +21.04%] | 0.706 | 0.489 | 652 | 1.719 (1.724/-0.005) | +20.06% [+5.30%, +35.88%] [+5.80%, +34.18%] | 0.633 | 0.030 |
| 3 | pts+reb+tpm | shooting_coupled | YES | low | 758 | 1.564 (1.528/+0.036) | +6.00% [-11.48%, +23.45%] [-12.97%, +28.68%] | 0.723 | 1.000 | 687 | 1.758 (1.739/+0.019) | +19.80% [-0.89%, +42.33%] [-2.99%, +44.07%] | 0.634 | 0.281 |
| 2 | pts+tpm | shooting_coupled | YES | mid | 4626 | 1.434 (1.438/-0.004) | +2.58% [-1.30%, +5.92%] [-0.90%, +6.13%] | 0.750 | 0.463 | 4335 | 1.444 (1.449/-0.004) | +3.19% [-0.17%, +6.71%] [-0.47%, +6.63%] | 0.745 | 0.281 |
| 3 | pts+ast+tpm | shooting_coupled | YES | mid | 4854 | 1.466 (1.472/-0.005) | +1.50% [-4.56%, +8.24%] [-4.70%, +7.70%] | 0.759 | 1.000 | 4427 | 1.499 (1.506/-0.006) | +3.86% [-3.04%, +10.90%] [-2.31%, +10.04%] | 0.742 | 0.537 |
| 2 | pts+tpm | shooting_coupled | YES | low | 1216 | 1.431 (1.409/+0.021) | -0.44% [-9.47%, +9.37%] [-11.42%, +9.28%] | 0.774 | 1.000 | 1141 | 1.526 (1.518/+0.007) | +5.94% [-3.44%, +15.52%] [-3.55%, +15.85%] | 0.724 | 0.463 |
| 3 | pts+reb+ast | other_mixed | NO | mid | 5989 | 1.417 (1.410/+0.007) | -1.99% [-6.73%, +2.71%] [-6.79%, +3.25%] | 0.786 | 1.000 | 5424 | 1.452 (1.443/+0.008) | +0.48% [-4.32%, +5.54%] [-4.54%, +5.52%] | 0.767 | 1.000 |
| 3 | reb+ast+tpm | other_mixed | NO | low | 436 | 1.403 (1.411/-0.008) | -4.24% [-28.76%, +24.29%] [-27.43%, +20.51%] | 0.808 | 1.000 | 403 | 1.426 (1.451/-0.024) | -3.01% [-27.49%, +23.88%] [-30.00%, +23.35%] | 0.797 | 1.000 |
| 3 | reb+ast+tpm | other_mixed | NO | mid | 5213 | 1.313 (1.295/+0.018) | -9.26% [-14.46%, -4.24%] [-13.94%, -4.12%] | 0.848 | 1.000 | 4688 | 1.382 (1.371/+0.011) | -4.40% [-9.92%, +1.46%] [-10.18%, +1.48%] | 0.805 | 1.000 |
| 3 | pts+reb+ast | other_mixed | YES | low | 333 | 1.799 (1.785/+0.014) | +22.67% [-8.19%, +55.40%] [-8.38%, +53.78%] | 0.618 | 0.463 | 289 | 1.319 (1.313/+0.006) | -9.54% [-37.59%, +21.26%] [-37.37%, +21.22%] | 0.860 | 1.000 |
| 2 | pts+reb | minutes_coupled | NO | low | 148 | 1.255 (1.262/-0.007) | -12.09% [-36.80%, +11.60%] [-36.87%, +11.00%] | 0.886 | 1.000 | 108 | 1.381 (1.388/-0.007) | -2.45% [-35.23%, +32.94%] [-34.80%, +30.40%] | 0.791 | 1.000 |
| 2 | pts+reb | minutes_coupled | NO | mid | 6229 | 1.197 (1.194/+0.003) | -14.49% [-17.26%, -11.67%] [-17.14%, -11.79%] | 0.910 | 1.000 | 6008 | 1.201 (1.198/+0.003) | -14.18% [-17.45%, -11.42%] [-17.20%, -11.34%] | 0.907 | 1.000 |
| 2 | reb+tpm | other_mixed | NO | low | 698 | 1.334 (1.336/-0.002) | -7.02% [-17.75%, +3.35%] [-18.63%, +4.41%] | 0.834 | 1.000 | 712 | 1.216 (1.222/-0.006) | -15.01% [-26.34%, -3.74%] [-26.80%, -4.14%] | 0.917 | 1.000 |
| 2 | reb+ast | minutes_coupled | NO | mid | 5521 | 1.144 (1.140/+0.004) | -18.14% [-20.92%, -15.31%] [-20.99%, -15.29%] | 0.953 | 1.000 | 5012 | 1.160 (1.154/+0.006) | -16.96% [-20.35%, -13.55%] [-20.07%, -13.95%] | 0.939 | 1.000 |
| 2 | reb+ast | minutes_coupled | NO | low | 673 | 1.163 (1.168/-0.005) | -19.05% [-30.24%, -7.15%] [-30.20%, -6.01%] | 0.967 | 1.000 | 586 | 1.231 (1.237/-0.006) | -14.05% [-27.10%, -0.23%] [-28.20%, +0.42%] | 0.907 | 1.000 |
| 3 | pts+reb+ast | other_mixed | YES | mid | 5858 | 1.165 (1.167/-0.002) | -19.33% [-24.66%, -14.70%] [-24.05%, -14.19%] | 0.951 | 1.000 | 5308 | 1.216 (1.218/-0.002) | -15.77% [-21.27%, -10.80%] [-21.33%, -10.29%] | 0.911 | 1.000 |
| 2 | pts+ast | usage_coupled | NO | mid | 5749 | 1.128 (1.124/+0.003) | -19.36% [-22.42%, -16.23%] [-22.52%, -16.33%] | 0.969 | 1.000 | 5288 | 1.134 (1.128/+0.006) | -18.98% [-22.19%, -15.54%] [-22.05%, -15.71%] | 0.964 | 1.000 |
| 2 | ast+tpm | other_mixed | NO | mid | 4806 | 1.124 (1.118/+0.006) | -19.42% [-22.07%, -16.72%] [-22.62%, -16.22%] | 0.969 | 1.000 | 4327 | 1.117 (1.112/+0.005) | -19.80% [-23.14%, -16.47%] [-23.24%, -16.38%] | 0.974 | 1.000 |
| 2 | reb+tpm | other_mixed | NO | mid | 5043 | 1.107 (1.098/+0.008) | -20.58% [-23.83%, -17.29%] [-23.99%, -17.50%] | 0.984 | 1.000 | 4674 | 1.142 (1.136/+0.006) | -18.08% [-21.21%, -14.89%] [-21.14%, -14.86%] | 0.952 | 1.000 |
| 2 | pts+ast | usage_coupled | YES | low | 590 | 1.123 (1.119/+0.004) | -21.68% [-33.95%, -8.50%] [-34.22%, -9.10%] | 1.001 | 1.000 | 473 | 1.160 (1.156/+0.004) | -19.08% [-32.56%, -4.74%] [-31.90%, -4.19%] | 0.968 | 1.000 |
| 2 | pts+reb | minutes_coupled | YES | mid | 6174 | 1.092 (1.092/+0.000) | -22.12% [-25.14%, -19.32%] [-25.22%, -19.13%] | 1.007 | 1.000 | 5929 | 1.101 (1.102/-0.001) | -21.52% [-24.49%, -18.58%] [-24.69%, -18.54%] | 0.998 | 1.000 |
| 2 | pts+reb | minutes_coupled | YES | low | 203 | 1.191 (1.189/+0.003) | -16.39% [-37.60%, +5.04%] [-37.73%, +3.65%] | 0.935 | 1.000 | 188 | 1.076 (1.070/+0.006) | -24.03% [-45.80%, +0.94%] [-44.96%, -1.53%] | 1.037 | 1.000 |
| 2 | reb+ast | minutes_coupled | YES | low | 965 | 1.085 (1.078/+0.007) | -24.26% [-33.50%, -14.92%] [-33.91%, -14.31%] | 1.032 | 1.000 | 885 | 1.141 (1.138/+0.003) | -20.36% [-30.76%, -10.11%] [-30.04%, -10.47%] | 0.982 | 1.000 |
| 2 | reb+ast | minutes_coupled | YES | mid | 5229 | 1.051 (1.053/-0.002) | -24.94% [-28.45%, -21.61%] [-28.12%, -21.69%] | 1.047 | 1.000 | 4713 | 1.041 (1.044/-0.003) | -25.56% [-28.63%, -22.32%] [-28.81%, -22.23%] | 1.056 | 1.000 |
| 2 | ast+tpm | other_mixed | NO | low | 805 | 1.057 (1.062/-0.005) | -26.37% [-36.64%, -14.74%] [-36.70%, -15.91%] | 1.051 | 1.000 | 767 | 1.366 (1.376/-0.010) | -4.82% [-16.96%, +7.26%] [-17.11%, +7.27%] | 0.812 | 1.000 |
| 3 | reb+ast+tpm | other_mixed | YES | mid | 4679 | 1.102 (1.105/-0.003) | -23.70% [-28.89%, -18.21%] [-29.03%, -18.31%] | 1.010 | 1.000 | 4264 | 1.050 (1.055/-0.005) | -27.29% [-32.86%, -21.21%] [-32.55%, -21.87%] | 1.062 | 1.000 |
| 2 | pts+ast | usage_coupled | YES | mid | 5637 | 0.996 (1.000/-0.004) | -28.83% [-31.81%, -25.86%] [-31.67%, -25.66%] | 1.109 | 1.000 | 5161 | 1.020 (1.022/-0.002) | -27.18% [-30.54%, -23.45%] [-30.56%, -23.82%] | 1.082 | 1.000 |
| 2 | ast+tpm | other_mixed | YES | mid | 4232 | 0.983 (0.986/-0.003) | -29.61% [-33.22%, -25.93%] [-33.46%, -26.17%] | 1.122 | 1.000 | 3849 | 0.987 (0.991/-0.004) | -29.29% [-33.26%, -25.40%] [-33.02%, -25.63%] | 1.116 | 1.000 |
| 2 | pts+ast | usage_coupled | NO | low | 477 | 1.004 (1.014/-0.010) | -29.82% [-41.35%, -18.27%] [-43.11%, -16.48%] | 1.104 | 1.000 | 343 | 1.295 (1.299/-0.004) | -9.53% [-24.87%, +7.51%] [-26.41%, +8.56%] | 0.859 | 1.000 |
| 2 | reb+tpm | other_mixed | YES | mid | 4343 | 1.013 (1.016/-0.003) | -27.60% [-30.93%, -23.88%] [-31.24%, -24.00%] | 1.088 | 1.000 | 4070 | 0.968 (0.971/-0.003) | -30.71% [-34.11%, -27.32%] [-33.98%, -27.34%] | 1.141 | 1.000 |
| 3 | reb+ast+tpm | other_mixed | YES | low | 978 | 0.976 (0.950/+0.026) | -33.72% [-47.34%, -20.14%] [-48.56%, -18.55%] | 1.225 | 1.000 | 827 | 1.166 (1.151/+0.015) | -21.09% [-38.08%, -4.61%] [-37.33%, -4.63%] | 1.002 | 1.000 |
| 2 | reb+tpm | other_mixed | YES | low | 1445 | 0.901 (0.886/+0.015) | -37.39% [-44.16%, -30.50%] [-44.31%, -30.75%] | 1.217 | 1.000 | 1334 | 0.994 (0.983/+0.011) | -30.97% [-38.79%, -23.02%] [-38.85%, -22.41%] | 1.111 | 1.000 |
| 2 | ast+tpm | other_mixed | YES | low | 1455 | 0.968 (0.949/+0.019) | -32.67% [-39.90%, -25.41%] [-40.56%, -24.55%] | 1.135 | 1.000 | 1264 | 0.855 (0.849/+0.006) | -40.61% [-48.02%, -32.95%] [-48.55%, -32.55%] | 1.284 | 1.000 |
| 2 | pts+tpm | shooting_coupled | NO | high | 34 | 1.351 (1.357/-0.006) | -2.18% [-28.96%, +25.19%] [-30.07%, +23.05%] | 0.788 | 1.000 | n/a |
| 2 | ast+tpm | other_mixed | NO | high | 77 | 1.090 (1.085/+0.005) | -19.56% [-39.14%, +1.00%] [-37.74%, -1.23%] | 0.966 | 1.000 | n/a |
| 2 | reb+tpm | other_mixed | NO | high | 47 | 1.023 (1.024/-0.001) | -25.09% [-48.10%, +0.15%] [-47.42%, -3.75%] | 1.041 | 1.000 | n/a |

## 5. ROI at H grid across F1 / F2 (all evaluated cells)
| H | fold | cells | positive ROI | best cell |
|---|---|---:|---:|---|
| 0.7705 | F1 | 43 | 13 | K=3 pts+reb+tpm NO low +79.67% |
| 0.7705 | F2 | 40 | 14 | K=3 pts+ast+tpm NO low +43.43% |
| 0.7705 | F3 | 20 | 0 | n/a |
| 0.85 | F1 | 43 | 19 | K=3 pts+reb+tpm NO low +96.53% |
| 0.85 | F2 | 40 | 18 | K=3 pts+ast+tpm NO low +56.87% |
| 0.85 | F3 | 20 | 0 | n/a |
| 0.9 | F1 | 43 | 20 | K=3 pts+reb+tpm NO low +106.99% |
| 0.9 | F2 | 40 | 20 | K=3 pts+ast+tpm NO low +65.21% |
| 0.9 | F3 | 20 | 2 | n/a |
| 0.966 | F1 | 43 | 25 | K=3 pts+reb+tpm NO low +120.63% |
| 0.966 | F2 | 40 | 27 | K=3 pts+ast+tpm NO low +76.07% |
| 0.966 | F3 | 20 | 4 | n/a |

## 6. Gate rows
| K | tuple | side | band | F1 ROI [date/gid CI] q_bh | F2 ROI [date/gid CI] q_bh | edge both | deploy both |
|---|---|---|---|---|---|---|---|
| 2 | pts+tpm | NO | low | +8.46% [-5.15%, +22.39%]/[-4.81%, +21.04%] 0.489 | +20.06% [+5.30%, +35.88%]/[+5.80%, +34.18%] 0.030 | False | True |
| 2 | pts+tpm | NO | mid | +11.48% [+8.34%, +14.95%]/[+8.44%, +14.74%] 0.010 | +12.46% [+9.21%, +15.63%]/[+8.82%, +16.05%] 0.010 | True | True |
| 2 | pts+tpm | YES | low | -0.44% [-9.47%, +9.37%]/[-11.42%, +9.28%] 1.000 | +5.94% [-3.44%, +15.52%]/[-3.55%, +15.85%] 0.463 | False | True |
| 2 | pts+tpm | YES | mid | +2.58% [-1.30%, +5.92%]/[-0.90%, +6.13%] 0.463 | +3.19% [-0.17%, +6.71%]/[-0.47%, +6.63%] 0.281 | False | True |
| 3 | pts+ast+tpm | NO | low | +17.47% [-11.16%, +48.70%]/[-10.98%, +46.39%] 0.505 | +43.43% [+11.33%, +76.64%]/[+12.95%, +74.35%] 0.025 | False | False |
| 3 | pts+ast+tpm | NO | mid | +18.12% [+12.93%, +23.16%]/[+12.42%, +23.66%] 0.010 | +22.67% [+16.80%, +28.08%]/[+16.68%, +28.37%] 0.010 | True | True |
| 3 | pts+ast+tpm | YES | low | +17.51% [-3.05%, +37.63%]/[-3.80%, +37.88%] 0.302 | +14.53% [-5.40%, +35.47%]/[-7.52%, +35.61%] 0.456 | False | False |
| 3 | pts+ast+tpm | YES | mid | +1.50% [-4.56%, +8.24%]/[-4.70%, +7.70%] 1.000 | +3.86% [-3.04%, +10.90%]/[-2.31%, +10.04%] 0.537 | False | True |
| 3 | pts+reb+ast | NO | low | +21.23% [-15.26%, +60.16%]/[-16.65%, +60.55%] 0.537 | +18.82% [-19.92%, +58.67%]/[-23.59%, +64.02%] 0.656 | False | False |
| 3 | pts+reb+tpm | NO | low | +79.67% [+41.90%, +120.31%]/[+38.84%, +120.53%] 0.010 | +30.01% [-12.75%, +70.93%]/[-6.32%, +69.52%] 0.456 | False | False |
| 3 | pts+reb+tpm | NO | mid | +21.91% [+16.93%, +27.53%]/[+16.86%, +26.49%] 0.010 | +28.41% [+22.83%, +34.01%]/[+22.60%, +33.95%] 0.010 | True | True |
| 3 | pts+reb+tpm | YES | low | +6.00% [-11.48%, +23.45%]/[-12.97%, +28.68%] 1.000 | +19.80% [-0.89%, +42.33%]/[-2.99%, +44.07%] 0.281 | False | False |
| 3 | pts+reb+tpm | YES | mid | +9.67% [+3.45%, +15.67%]/[+3.84%, +16.04%] 0.018 | +8.96% [+2.91%, +14.72%]/[+3.15%, +14.43%] 0.010 | True | True |

## 7. Mechanism summary (F1/F2 evaluated cells)
| fold | K | mechanism | cells | mean L | mean L_within | mean L_shock | mean ROI | positive ROI |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | 2 | minutes_coupled | 8 | 1.147 | 1.147 | +0.000 | -18.94% | 0 |
| F1 | 2 | other_mixed | 10 | 1.060 | 1.056 | +0.004 | -24.53% | 0 |
| F1 | 2 | shooting_coupled | 5 | 1.465 | 1.462 | +0.003 | +3.98% | 3 |
| F1 | 2 | usage_coupled | 4 | 1.063 | 1.064 | -0.002 | -24.92% | 0 |
| F1 | 3 | other_mixed | 8 | 1.369 | 1.363 | +0.006 | -6.04% | 2 |
| F1 | 3 | shooting_coupled | 8 | 1.770 | 1.760 | +0.010 | +21.48% | 8 |
| F2 | 2 | minutes_coupled | 8 | 1.166 | 1.166 | +0.000 | -17.39% | 0 |
| F2 | 2 | other_mixed | 8 | 1.081 | 1.080 | +0.001 | -23.66% | 0 |
| F2 | 2 | shooting_coupled | 4 | 1.564 | 1.563 | +0.001 | +10.41% | 4 |
| F2 | 2 | usage_coupled | 4 | 1.152 | 1.151 | +0.001 | -18.69% | 0 |
| F2 | 3 | other_mixed | 8 | 1.343 | 1.342 | +0.000 | -7.72% | 2 |
| F2 | 3 | shooting_coupled | 8 | 1.768 | 1.767 | +0.001 | +21.46% | 8 |

## 8. F3 Dec 2026 zero-refit real-ask sanity check
No minutes decomposition in F3 (no realized-minutes column). Real Kalshi asks used directly; zero refit. F3 schema covers only high-band tuple cells (20 evaluated; 18 mid-band cells have n<30), so F3 cannot confirm or refute the mid-band EDGE cells found in F1/F2. All 20 evaluated F3 cells have negative post-fee ROI at H=0.7705.

**Caveat:** the EDGE verdict is the F1/F2 gate. The F3 Dec-2026 real-ask sanity check is negative, and empirical cross-player combo fills have median H=0.618, below the passing cells h_crit (~0.63-0.71); no same-player fills exist to pin the actual same-player H.
| K | tuple | mech | side | band | n | L | ROI H=0.7705 [date/gid CI] | h_crit | q_bh_f3 |
|---|---|---|---|---|---:|---:|---|---:|---:|
| 3 | pts+ast+tpm | shooting_coupled | YES | high | 264 | 1.206 | -12.08% [-22.88%, -4.41%] [-20.93%, -3.00%] | 0.881 | 1.000 |
| 3 | pts+reb+tpm | shooting_coupled | YES | high | 346 | 1.179 | -13.73% [-19.83%, -6.99%] [-20.54%, -6.92%] | 0.898 | 1.000 |
| 2 | pts+tpm | shooting_coupled | YES | high | 376 | 1.152 | -14.17% [-20.21%, -9.95%] [-18.80%, -9.21%] | 0.906 | 1.000 |
| 2 | pts+tpm | shooting_coupled | NO | high | 604 | 1.082 | -18.56% [-20.38%, -15.49%] [-22.17%, -14.95%] | 0.958 | 1.000 |
| 3 | pts+reb+tpm | shooting_coupled | NO | high | 562 | 1.073 | -20.40% [-24.61%, -17.36%] [-25.35%, -15.58%] | 0.978 | 1.000 |
| 2 | ast+tpm | other_mixed | YES | high | 305 | 1.058 | -21.01% [-26.38%, -17.07%] [-26.92%, -15.47%] | 0.988 | 1.000 |
| 2 | pts+ast | usage_coupled | YES | high | 314 | 1.056 | -21.55% [-27.24%, -16.97%] [-27.70%, -15.83%] | 0.995 | 1.000 |
| 3 | pts+ast+tpm | shooting_coupled | NO | high | 514 | 1.050 | -21.87% [-26.95%, -17.53%] [-27.69%, -16.02%] | 0.998 | 1.000 |
| 3 | reb+ast+tpm | other_mixed | YES | high | 290 | 1.061 | -22.38% [-27.64%, -16.03%] [-29.50%, -15.43%] | 1.003 | 1.000 |
| 2 | pts+reb | minutes_coupled | YES | high | 478 | 1.028 | -23.39% [-27.51%, -18.98%] [-26.96%, -19.65%] | 1.020 | 1.000 |
| 2 | reb+tpm | other_mixed | YES | high | 413 | 1.023 | -23.42% [-27.20%, -19.50%] [-27.99%, -19.11%] | 1.021 | 1.000 |
| 3 | pts+reb+ast | other_mixed | YES | high | 300 | 1.036 | -24.46% [-29.42%, -18.64%] [-31.52%, -17.03%] | 1.031 | 1.000 |
| 2 | pts+ast | usage_coupled | NO | high | 555 | 0.994 | -25.09% [-28.94%, -20.84%] [-29.28%, -21.12%] | 1.046 | 1.000 |
| 2 | reb+ast | minutes_coupled | NO | high | 565 | 0.994 | -25.32% [-27.57%, -22.08%] [-29.75%, -20.77%] | 1.048 | 1.000 |
| 2 | reb+ast | minutes_coupled | YES | high | 367 | 0.995 | -25.71% [-30.20%, -21.15%] [-31.42%, -20.35%] | 1.055 | 1.000 |
| 3 | pts+reb+ast | other_mixed | NO | high | 558 | 1.002 | -25.75% [-27.91%, -22.76%] [-31.24%, -19.97%] | 1.051 | 1.000 |
| 2 | pts+reb | minutes_coupled | NO | high | 655 | 0.988 | -25.76% [-28.58%, -23.09%] [-29.44%, -21.78%] | 1.054 | 1.000 |
| 2 | reb+tpm | other_mixed | NO | high | 581 | 0.980 | -26.42% [-29.89%, -22.51%] [-30.09%, -22.72%] | 1.065 | 1.000 |
| 3 | reb+ast+tpm | other_mixed | NO | high | 514 | 0.989 | -26.65% [-28.83%, -24.11%] [-31.54%, -21.65%] | 1.064 | 1.000 |
| 2 | ast+tpm | other_mixed | NO | high | 525 | 0.965 | -27.23% [-29.79%, -23.86%] [-31.40%, -23.22%] | 1.078 | 1.000 |

## 9. Limitations
- fs_nba_base covers the prop-panel subset of games (~420/season), and main lines have fair leg probabilities centered near 0.5, so historical `high >0.65` bands are sparse/insufficient for many tuples; F3 asks concentrate in the high band.
- Real Kalshi combo fills contain no same-player cross-stat multi-leg tickets, so the same-player haircut is swept on the fixed H grid rather than estimated directly from fills.
- Realized-minutes decomposition uses player `min_actual` deciles; it separates common minutes-shock coupling from within-minutes stat coupling, not causal play-calling.
- F3 real-ask panel only supports high-band cells (mid-band n<30), and the empirical combo ledger has zero same-player fills; the EDGE cells are mid-band and their break-even haircut h_crit (0.63-0.71) is above cross-player empirical median H (0.618).
- Multiplicity is applied across the full F1/F2 tested-cell family using the conservative max of date- and game-clustered bootstrap p-values.
