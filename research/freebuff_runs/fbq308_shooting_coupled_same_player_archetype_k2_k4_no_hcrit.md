# FBQ-308: Shooting-Coupled Same-Player Archetype Stratification (3PA-Share & Usage Terciles) for K=2..4 PTS+3PM+REB/AST NO Bundles & Break-Even h_crit Frontier

**Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=True)

Research only. No SQLite database was opened; no live models, recorders, daemons, ports, bets, RFQ endpoints, or credential files were touched; no raw prediction dumps were retained. All artifacts are inside `research/freebuff_runs/`.

## 1. Design
- Same-player aligned NO bundles: K=2 `pts+tpm`; K=3 `pts+reb+tpm`, `pts+ast+tpm`; K=4 `pts+reb+ast+tpm`. Band = mean NO leg fair probability: mid `0.45-0.65`, high `0.65-0.85`.
- Archetype: causal player rolling 3PM-share of points `3 * sum_prior_tpm / max(sum_prior_pts, 1)` strictly from prior dates `t < d` (min 5 prior games). Tercile edges (`q33`, `q67`) fit on train seasons only: F1 train 2023-24 edges 0.2571/0.4130; F2 train 2023-24..2024-25 edges 0.2727/0.4250.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 NBA real-ask forward panel. Nov 28-29 excluded; zero gid overlap asserted.
- Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`. Historical legs use injected NBA real-ask gap pool (n=7146, median 0.0035).
- `h_crit` = smallest RFQ haircut H where mean fee-inclusive cost `prod_ask/H + fee` <= mean hit. ROI reported at H in {0.65, 0.70, 0.7705, 0.85}. Lift `L = mean(prod_hit)/mean(prod_p)`.
- Multiplicity: BH and Holm across the FULL family of 48 tests (24 F1/F2 cell ROI tests + 3 metrics x 8 top-vs-bottom comparisons), `p_max = max(p_date, p_gid)` from B=1000 date- and gid-clustered bootstraps.

## 2. Empirical RFQ haircut calibration (`real_kalshi_combos.jsonl`, read-only)
- Usable combo records: 221 (from 1547 jsonl lines). Definition: H = product(side leg ask prices) / combo fill price; cost = prod_ask / H + fee.
- cross-player: n=61, n_legs median=37, H median=0.6177 (q25=0.3146, q75=0.8238), price median=0.0055.
- unknown-classification: n=160, n_legs median=35, H median=0.6171 (q25=0.4465, q75=0.8308), price median=0.0064.
- Same-player fills available: **0**. No same-player multi-leg fills are present in the real Kalshi fill ledger; empirical same-player haircut cannot be estimated directly from fills, so the same-player NO analysis sweeps the fixed H grid {0.65, 0.70, 0.7705, 0.85}. Cross-player fills are reported as a reference only.

## 3. Pass/Fail gate
- **EDGE:** cell with post-fee H=0.7705 ROI > 0 and date- and gid-clustered 95% CI > 0 in BOTH F1 and F2, full-family BH q <= 0.05.
- **DEPLOYABLE FIX:** top-tercile strictly beats bottom-tercile on post-fee ROI in BOTH F1 and F2, both-cluster 95% CI > 0, full-family BH q <= 0.05.

## 4. F1 / F2 tested cells (H=0.7705 taker, injected ask-gap)
Cell = tuple x band x tercile. Insufficient n<30 cells are listed in JSON.

| K | tuple | band | tercile | F1 n | F1 ROI [date CI] [gid CI] | F1 h_crit | F1 q_bh | F2 n | F2 ROI [date CI] [gid CI] | F2 h_crit | F2 q_bh |
|---|---|---|---|---:|---|---:|---:|---:|---|---:|---:|
| 2 | pts+tpm | mid | T1_low | 1010 | +0.19% [-7.27%, +7.14%] [-6.65%, +7.23%] | 0.769 | 0.586 | 1247 | +6.31% [-0.57%, +12.95%] [-1.43%, +13.70%] | 0.722 | 0.066 |
| 2 | pts+tpm | mid | T2_mid | 1804 | +9.36% [+3.00%, +15.21%] [+3.34%, +15.53%] | 0.701 | 0.005 | 1509 | +10.13% [+4.05%, +16.22%] [+3.83%, +16.96%] | 0.696 | 0.008 |
| 2 | pts+tpm | mid | T3_high | 2072 | +19.22% [+13.99%, +24.93%] [+13.54%, +25.66%] | 0.640 | 0.003 | 1856 | +16.03% [+10.33%, +21.58%] [+10.45%, +21.63%] | 0.659 | 0.003 |
| 3 | pts+ast+tpm | mid | T1_low | 1074 | +1.16% [-10.32%, +12.62%] [-10.66%, +13.09%] | 0.762 | 0.542 | 1297 | +21.04% [+10.08%, +32.55%] [+9.07%, +33.68%] | 0.636 | 0.003 |
| 3 | pts+ast+tpm | mid | T2_mid | 1895 | +11.08% [+2.53%, +20.10%] [+1.94%, +20.72%] | 0.694 | 0.019 | 1525 | +19.07% [+9.49%, +30.06%] [+7.72%, +29.21%] | 0.647 | 0.005 |
| 3 | pts+ast+tpm | mid | T3_high | 2068 | +30.74% [+22.10%, +40.02%] [+21.33%, +40.23%] | 0.588 | 0.003 | 1763 | +24.59% [+14.58%, +34.17%] [+14.24%, +34.55%] | 0.619 | 0.003 |
| 3 | pts+reb+tpm | mid | T1_low | 1102 | +12.73% [+1.49%, +23.99%] [+1.61%, +24.44%] | 0.683 | 0.020 | 1369 | +14.75% [+3.28%, +26.58%] [+3.24%, +27.02%] | 0.671 | 0.017 |
| 3 | pts+reb+tpm | mid | T2_mid | 1952 | +15.36% [+6.41%, +25.16%] [+5.75%, +24.54%] | 0.669 | 0.008 | 1631 | +28.65% [+19.73%, +38.38%] [+19.10%, +38.59%] | 0.598 | 0.003 |
| 3 | pts+reb+tpm | mid | T3_high | 2173 | +32.60% [+23.82%, +42.09%] [+23.94%, +41.24%] | 0.580 | 0.003 | 1923 | +34.17% [+24.59%, +43.32%] [+23.80%, +44.42%] | 0.572 | 0.003 |
| 4 | pts+reb+ast+tpm | mid | T1_low | 1108 | +23.87% [+6.77%, +41.24%] [+6.91%, +42.13%] | 0.613 | 0.010 | 1341 | +42.67% [+24.36%, +62.53%] [+22.97%, +62.81%] | 0.528 | 0.003 |
| 4 | pts+reb+ast+tpm | mid | T2_mid | 1959 | +30.96% [+16.18%, +45.89%] [+14.71%, +47.50%] | 0.575 | 0.003 | 1574 | +54.98% [+37.71%, +72.89%] [+37.39%, +71.94%] | 0.485 | 0.003 |
| 4 | pts+reb+ast+tpm | mid | T3_high | 2144 | +57.81% [+42.85%, +72.78%] [+44.22%, +74.50%] | 0.476 | 0.003 | 1799 | +56.67% [+41.00%, +72.14%] [+41.60%, +73.06%] | 0.479 | 0.003 |

## 5. Top-vs-bottom tercile comparisons (T3_high minus T1_low)
Paired date- and gid-clustered bootstrap; one-sided "top beats bottom" p in full family. Lower h_crit is better, so a negative diff_hcrit means top tercile survives a harsher RFQ haircut.

| K | tuple | band | fold | n_top/n_bot | diff ROI [date/gid CI] p | diff h_crit [date/gid CI] p | diff L p |
|---|---|---|---|---|---|---|---|
| 2 | pts+tpm | mid | F1 | 2072/1010 | +19.02% [+9.69%, +27.34%]/[+10.31%, +28.11%] p=0.001 | -0.129 [-20.00%, -6.00%]/[-20.00%, -6.00%] p=0.001 | 1.000 |
| 2 | pts+tpm | mid | F2 | 1856/1247 | +9.72% [+1.21%, +18.75%]/[+0.91%, +18.47%] p=0.018 | -0.064 [-12.00%, +0.00%]/[-12.00%, +0.00%] p=0.040 | 0.990 |
| 3 | pts+ast+tpm | mid | F1 | 2068/1074 | +29.58% [+16.13%, +42.92%]/[+14.63%, +45.06%] p=0.001 | -0.173 [-26.00%, -8.00%]/[-28.00%, -8.00%] p=0.002 | 1.000 |
| 3 | pts+ast+tpm | mid | F2 | 1763/1297 | +3.55% [-12.49%, +20.72%]/[-11.75%, +19.81%] p=0.337 | -0.017 [-10.00%, +6.00%]/[-10.00%, +6.00%] p=0.441 | 0.690 |
| 3 | pts+reb+tpm | mid | F1 | 2173/1102 | +19.87% [+5.24%, +33.65%]/[+3.85%, +34.20%] p=0.007 | -0.103 [-18.00%, -2.00%]/[-20.00%, -2.00%] p=0.019 | 0.998 |
| 3 | pts+reb+tpm | mid | F2 | 1923/1369 | +19.42% [+2.26%, +36.45%]/[+4.21%, +36.36%] p=0.011 | -0.099 [-20.00%, +0.00%]/[-18.00%, -2.00%] p=0.027 | 0.991 |
| 4 | pts+reb+ast+tpm | mid | F1 | 2144/1108 | +33.94% [+12.99%, +55.73%]/[+12.46%, +56.08%] p=0.002 | -0.137 [-24.00%, -4.00%]/[-26.00%, -4.00%] p=0.003 | 0.999 |
| 4 | pts+reb+ast+tpm | mid | F2 | 1799/1341 | +14.00% [-9.40%, +40.18%]/[-12.36%, +39.61%] p=0.152 | -0.049 [-14.00%, +4.00%]/[-14.00%, +4.00%] p=0.210 | 0.867 |

## 6. ROI at H grid across F1 / F2 / F3
| H | fold | cells | positive ROI | best cell |
|---|---|---:|---:|---|
| 0.65 | F1 | 12 | 6 | K=4 pts+reb+ast+tpm T3_high mid +35.10% |
| 0.65 | F2 | 12 | 8 | K=4 pts+reb+ast+tpm T3_high mid +34.18% |
| 0.65 | F3 | 12 | 0 | n/a |
| 0.7 | F1 | 12 | 9 | K=4 pts+reb+ast+tpm T3_high mid +44.67% |
| 0.7 | F2 | 12 | 11 | K=4 pts+reb+ast+tpm T3_high mid +43.62% |
| 0.7 | F3 | 12 | 0 | n/a |
| 0.7705 | F1 | 12 | 12 | K=4 pts+reb+ast+tpm T3_high mid +57.81% |
| 0.7705 | F2 | 12 | 12 | K=4 pts+reb+ast+tpm T3_high mid +56.67% |
| 0.7705 | F3 | 12 | 0 | n/a |
| 0.85 | F1 | 12 | 12 | K=4 pts+reb+ast+tpm T3_high mid +72.30% |
| 0.85 | F2 | 12 | 12 | K=4 pts+reb+ast+tpm T3_high mid +71.08% |
| 0.85 | F3 | 12 | 1 | n/a |

## 7. Gate rows
| K | tuple | band | tercile | F1 ROI q | F2 ROI q | edge both |
|---|---|---|---|---|---|---|
| 2 | pts+tpm | mid | T1_low | +0.19% 0.586 | +6.31% 0.066 | False |
| 2 | pts+tpm | mid | T2_mid | +9.36% 0.005 | +10.13% 0.008 | True |
| 2 | pts+tpm | mid | T3_high | +19.22% 0.003 | +16.03% 0.003 | True |
| 3 | pts+ast+tpm | mid | T1_low | +1.16% 0.542 | +21.04% 0.003 | False |
| 3 | pts+ast+tpm | mid | T2_mid | +11.08% 0.019 | +19.07% 0.005 | True |
| 3 | pts+ast+tpm | mid | T3_high | +30.74% 0.003 | +24.59% 0.003 | True |
| 3 | pts+reb+tpm | mid | T1_low | +12.73% 0.020 | +14.75% 0.017 | True |
| 3 | pts+reb+tpm | mid | T2_mid | +15.36% 0.008 | +28.65% 0.003 | True |
| 3 | pts+reb+tpm | mid | T3_high | +32.60% 0.003 | +34.17% 0.003 | True |
| 4 | pts+reb+ast+tpm | mid | T1_low | +23.87% 0.010 | +42.67% 0.003 | True |
| 4 | pts+reb+ast+tpm | mid | T2_mid | +30.96% 0.003 | +54.98% 0.003 | True |
| 4 | pts+reb+ast+tpm | mid | T3_high | +57.81% 0.003 | +56.67% 0.003 | True |

## 8. Multiplicity summary
- Full family size: 48; BH q<=0.05: 32; Holm <=0.05: 16; min BH q=0.002997002997002997; min Holm p=0.04795204795204795; min raw p=0.000999000999000999.

## 9. F3 Dec 2026 zero-refit real-ask sanity check
Terciles assigned via F2-train tercile edges + last causal player share from fs_nba_base.

| K | tuple | band | tercile | n | ROI@0.7705 | h_crit | q_bh_f3 |
|---|---|---|---|---:|---|---:|---:|
| 2 | pts+tpm | mid | T1_low | 2 | insufficient | n/a | n/a |
| 2 | pts+tpm | mid | T2_mid | 3 | insufficient | n/a | n/a |
| 2 | pts+tpm | mid | T3_high | 1 | insufficient | n/a | n/a |
| 2 | pts+tpm | high | T1_low | 88 | -22.58% | 1.008 | 1.000 |
| 2 | pts+tpm | high | T2_mid | 126 | -18.23% | 0.953 | 1.000 |
| 2 | pts+tpm | high | T3_high | 148 | -16.06% | 0.927 | 1.000 |
| 3 | pts+reb+tpm | mid | T2_mid | 1 | insufficient | n/a | n/a |
| 3 | pts+reb+tpm | high | T1_low | 118 | -26.88% | 1.066 | 1.000 |
| 3 | pts+reb+tpm | high | T2_mid | 140 | -5.87% | 0.820 | 1.000 |
| 3 | pts+reb+tpm | high | T3_high | 148 | -16.47% | 0.928 | 1.000 |
| 3 | pts+ast+tpm | mid | T2_mid | 1 | insufficient | n/a | n/a |
| 3 | pts+ast+tpm | mid | T3_high | 1 | insufficient | n/a | n/a |
| 3 | pts+ast+tpm | high | T1_low | 99 | -23.83% | 1.022 | 1.000 |
| 3 | pts+ast+tpm | high | T2_mid | 121 | -24.26% | 1.028 | 1.000 |
| 3 | pts+ast+tpm | high | T3_high | 120 | -17.61% | 0.942 | 1.000 |
| 4 | pts+reb+ast+tpm | high | T1_low | 120 | -25.73% | 1.052 | 1.000 |
| 4 | pts+reb+ast+tpm | high | T2_mid | 131 | -9.95% | 0.859 | 1.000 |
| 4 | pts+reb+ast+tpm | high | T3_high | 127 | -14.52% | 0.907 | 1.000 |

