# Exp 316 — IDEA-379 + V-379a: Cross-League Primetime / Standalone Marquee High-Total Alt-OVER Veto
- **Spec SHA-256:** 5884ef61f1fb2e64d8a1459c185212ee0b640d8f15803585ce543bafaefc2737
- **NBA:** 5312 games (2021-10-19..2026-12-21, 745 dates, seasons {'2021-22': 1322, '2023-24': 1216, '2024-25': 1220, '2025-26': 1212, '2026-27': 342}; 2022-23 gap noted). Baseline actual > line - 12.5 = 75.19% (all) / 73.97% (>=230).
- **NHL:** 5480 games (2021-10-12..2026-10-20, 781 dates, seasons {'2021-22': 1400, '2023-24': 1308, '2024-25': 1312, '2025-26': 1312, '2026-27': 148}; 2022-23 gap noted). Baseline >=6.5 actual >= 4.5 = 81.14% (>=3.5 = 88.58%).

## Formal Family (16 cells, date-clustered 95% CI, BH + Holm)
| Cell | Label | n_a / n_b | Days_a / Days_b | Mean_a vs Mean_b | Diff | Date 95% CI | Seasons | p | BH q | Holm p |
|---|---|---:|---:|---|---:|---|---|---:|---:|---:|
| M01 | NBA >=230 total resid (<=3 vs >=7 games/date) | 72/1475 | 50/387 | -1.264 vs -0.047 | -1.216 | [-6.153, +3.785] | 3/5 neg | 0.62 | 0.99429 | 1.0 |
| M02 | NBA >=230 alt-OVER line-12.5 (<=3 vs >=7 games/date) | 72/1475 | 50/387 | 72.22% vs 73.29% | -1.07pp | [-12.34pp, +9.40pp] | 3/5 neg | 0.87 | 0.99429 | 1.0 |
| M03 | NBA >=230 fav team-total resid (<=3 vs >=7 games/date) | 72/1475 | 50/387 | -1.118 vs +0.027 | -1.145 | [-4.077, +1.712] | 3/5 neg | 0.426 | 0.99429 | 1.0 |
| M04 | NBA >=230 dog team-total resid (<=3 vs >=7 games/date) | 72/1475 | 50/387 | -0.146 vs -0.074 | -0.072 | [-2.913, +2.777] | 3/5 neg | 1.0 | 1.0 | 1.0 |
| M05 | NBA ALL alt-OVER line-12.5 (<=3 vs >=7 games/date) | 252/4031 | 119/427 | 71.83% vs 75.32% | -3.49pp | [-8.87pp, +1.44pp] | 3/5 neg | 0.177 | 0.944 | 1.0 |
| M06 | V-379a NBA Xmas Day vs non-Xmas total resid (all) | 20/5292 | 4/741 | +3.200 vs +0.321 | +2.879 | [-3.136, +6.488] | 1/4 neg | 0.16658 | 0.944 | 1.0 |
| M07 | V-379a NBA Xmas Day vs non-Xmas alt-OVER line-12.5 (all) | 20/5292 | 4/741 | 75.00% vs 75.19% | -0.19pp | [-15.62pp, +24.21pp] | 2/4 neg | 0.99234 | 1.0 | 1.0 |
| M08 | V-379a NBA Xmas Day >=230 vs non-Xmas >=230 alt-OVER line-12.5 | 10/1915 | 3/595 | 70.00% vs 74.00% | -4.00pp | [-74.72pp, +26.68pp] | 2/3 neg | 0.75039 | 0.99429 | 1.0 |
| M09 | V-379a NBA 2026-27 single-win (<=2 tips) vs crowded 7PM ET alt-OVER (all) | 224/67 | 47/16 | 71.88% vs 70.15% | +1.73pp | [-12.34pp, +15.67pp] | 0/1 neg | 0.851 | 0.99429 | 1.0 |
| M10 | V-379a NBA 2026-27 single-win (<=2 tips) vs crowded 7PM ET alt-OVER (>=230) | 69/20 | 34/10 | 63.77% vs 75.00% | -11.23pp | [-39.73pp, +19.76pp] | 1/1 neg | 0.467 | 0.99429 | 1.0 |
| M11 | NHL >=6.5 total resid (<=3 vs >=7 games/date) | 187/1779 | 125/357 | -0.195 vs -0.091 | -0.104 | [-0.486, +0.261] | 2/5 neg | 0.572 | 0.99429 | 1.0 |
| M12 | NHL >=6.5 alt-OVER >=4.5 goals (<=3 vs >=7 games/date) | 187/1779 | 125/357 | 81.82% vs 81.11% | +0.70pp | [-5.29pp, +6.16pp] | 2/5 neg | 0.808 | 0.99429 | 1.0 |
| M13 | NHL >=6.5 single-win (<=2 tips) vs crowded (>=5 tips) total resid | 1223/456 | 491/140 | -0.196 vs -0.166 | -0.031 | [-0.264, +0.205] | 2/4 neg | 0.791 | 0.99429 | 1.0 |
| M14 | NHL >=6.5 single-win (<=2 tips) vs crowded (>=5 tips) alt-OVER >=4.5 | 1223/456 | 491/140 | 81.03% vs 80.70% | +0.33pp | [-3.61pp, +4.25pp] | 2/4 neg | 0.83 | 0.99429 | 1.0 |
| M15 | NHL >=6.5 fav team-total resid (<=3 vs >=7, WF implied) | 147/1543 | 92/281 | -0.404 vs -0.153 | -0.251 | [-0.515, +0.004] | 2/4 neg | 0.057 | 0.912 | 0.912 |
| M16 | NHL >=6.5 dog team-total resid (<=3 vs >=7, WF implied) | 147/1543 | 92/281 | +0.058 vs +0.014 | +0.043 | [-0.252, +0.373] | 1/4 neg | 0.808 | 0.99429 | 1.0 |
