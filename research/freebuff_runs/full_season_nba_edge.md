# Full-season NBA player-prop and alt-line edge study

Research run: 2026-12-16. All inputs read-only; all outputs in `/workspace/master-betting/research/freebuff_runs/`. No database was opened or changed. Scripts: `fs_nba_build.py`, `fs_nba_eval.py`, `fs_nba_report.py`. Data: `fs_nba_base.parquet`, `fs_nba_results.csv`, `fs_nba_forward.csv`, `fs_nba_diag.csv`, `fs_nba_forward_inventory.json`.

## 1. Scope, seasons present, and season walk-forward

- **Seasons present in the verified historical inputs:** 2023-24 (24,712 player-market rows, 423 games), 2024-25 (25,256 rows, 439 games), 2025-26 (23,975 rows, 435 games). Total 73,943 rows, 1,297 games, dates 2023-10-24..2026-04-12. Every row has a half-integer closing consensus main line, no push, plus box outcome. Stats: points (19,347), rebounds (19,146), assists (18,195), threes (17,255).
- **2026-27 to date:** `player_features.pkl` and `team_games.pkl` contain only the first 2 games on 2026-10-20 (41 player-game rows, 4 team-game rows). That is not enough for a historical 2026-27 season evaluation. The 2026-27 forward check therefore uses graded Kalshi legs from 2026-12-01..2026-12-16: 1,118 real ticket legs (51 games, actual ticket ask) and 7,822 graded Kalshi leg rows in `all_feat.json` (78 games, actual ask).
- **Not available:** 2022-23 and earlier seasons are not in the inputs. Oct 21-Nov 30 2026 legs exist in `real_bets/` (134 leg files, 2723 legs, 1007 NBA legs) and `real_kalshi_combos.jsonl` (1357 rows: 851 Dec settlement rows, 343 Oct-Nov, 163 blank/other), but no graded box outcomes for Oct-Nov are in the derived files, so those dates cannot be graded here.
- **Walk-forward design:** test 2024-25 with all thresholds, signs and model coefficients fit on 2023-24 only; test 2025-26 with all fits on 2023-24+2024-25 only. No test-season outcome enters a threshold, sign, or model fit. Season 2023-24 is the initial training season only, not an out-of-sample test season. All filter results use every historical season available, reported season by season.
- **Alt lines:** YES low-alt floor = main line minus c (c=1..6, only valid alt_line>=0.5); NO high-alt ceiling = main line plus c (c=1..8). Outcome is box actual. Prior alt miss/hit uses only games before the current game (`_hist_*`, last 30 games).
- **Prices and ROI:** main-line implied probability is the vig-free closing consensus (`nv_over` or `1-nv_over`); ROI uses consensus price and best modal-line price after a Kalshi-style fee `ceil(7*p*(1-p))/100` per contract. No historical alt ask exists in the derived data, so historical alt results use two benchmarks: (a) a translated main-line-implied fair probability (Poisson for threes, normal with the player prior SD for points/rebounds/assists), and (b) a flat 0.90 ask (cost 0.91 after 0.01 fee). Forward results use actual asks. The flat 90c benchmark is a proxy, not a traded price; deep alt legs usually trade above 90c.
- **Statistics:** n, games, hit rate, implied/ask probability, edge in percentage points (pp), 95% CIs from 400 game-clustered bootstrap replicates (cluster = game), ROI after fees with bootstrap CI. Benjamini-Hochberg (BH) q values: walk-forward `q_edge` across all 363 primary tests (main, alt, contrasts, models) pooled over both test seasons; `q_edge90` and `q_roi` across the 247 alt-line tests; forward q values across all 67 forward tests. Intervals are game-clustered; contrasts are paired game-bootstrap differences between buckets.

## 2. Main-line filters, walk-forward season by season

Direction (over/under) was selected on the earlier training seasons only; the chosen side is under for every named filter in both test seasons (the fixed `all_over` baseline is shown for reference). Format: edge vs vig-free closing probability in pp [95% CI], BH q, and ROI at the best modal-line price after fees (%).

| Filter | n24 | Edge24 [CI], q24 | ROIbest24 | n25 | Edge25 [CI], q25 | ROIbest25 |
|---|---:|---|---:|---:|---|---:|
| all_over (over) | 25256 | -1.53 [-2.11, -0.94], q=0.000 | -9.93 | 23975 | -1.62 [-2.23, -0.94], q=0.000 | -10.22 |
| all_under (under) | 25256 | 1.53 [0.94, 2.11], q=0.000 | -4.41 | 23975 | 1.62 [0.94, 2.23], q=0.000 | -4.30 |
| b2b (under) | 3854 | 2.51 [0.80, 4.14], q=0.013 | -2.59 | 3500 | 2.78 [0.97, 4.73], q=0.011 | -2.13 |
| non_b2b (under) | 21402 | 1.35 [0.74, 2.07], q=0.000 | -4.74 | 20475 | 1.42 [0.67, 2.18], q=0.001 | -4.67 |
| three_in_four (under) | 6396 | 1.39 [0.16, 2.71], q=0.079 | -4.67 | 6151 | 2.33 [0.85, 3.92], q=0.006 | -2.96 |
| rest_le1 (under) | 20468 | 1.63 [0.94, 2.31], q=0.000 | -4.23 | 18794 | 1.58 [0.71, 2.30], q=0.000 | -4.36 |
| rest_ge3 (under) | 1242 | -0.85 [-4.51, 2.37], q=0.726 | -8.82 | 1339 | 1.23 [-1.36, 4.19], q=0.520 | -5.05 |
| home (under) | 12471 | 0.97 [0.06, 1.94], q=0.079 | -5.45 | 11866 | 1.26 [0.18, 2.11], q=0.023 | -4.96 |
| away (under) | 12785 | 2.07 [1.14, 3.19], q=0.000 | -3.39 | 12109 | 1.97 [1.05, 2.98], q=0.000 | -3.66 |
| high_pace (under) | 4258 | 1.43 [-0.27, 3.14], q=0.158 | -4.58 | 11160 | 0.90 [-0.19, 1.87], q=0.141 | -5.61 |
| low_pace (under) | 12077 | 1.81 [0.98, 2.71], q=0.000 | -3.87 | 4498 | 2.48 [0.86, 4.10], q=0.006 | -2.76 |
| dvp_high (under) | 8554 | 0.94 [0.06, 1.98], q=0.094 | -5.42 | 8714 | 0.85 [-0.17, 1.84], q=0.184 | -5.69 |
| dvp_low (under) | 7160 | 2.21 [0.93, 3.32], q=0.001 | -3.26 | 6706 | 2.70 [1.61, 3.95], q=0.000 | -2.35 |
| blowout_proxy_high (under) | 8553 | 0.75 [-0.20, 1.97], q=0.260 | -5.84 | 6740 | 1.77 [0.42, 3.12], q=0.018 | -4.03 |
| blowout_proxy_low (under) | 8570 | 1.56 [0.49, 2.49], q=0.007 | -4.37 | 8858 | 1.97 [0.80, 3.17], q=0.002 | -3.68 |
| blowout_rate_high (under) | 10569 | 1.36 [0.37, 2.33], q=0.016 | -4.68 | 9556 | 1.56 [0.53, 2.53], q=0.006 | -4.41 |
| blowout_rate_low (under) | 6750 | 2.49 [1.41, 3.69], q=0.000 | -2.69 | 9607 | 1.64 [0.34, 2.80], q=0.016 | -4.25 |
| high_blowout_starter (under) | 5457 | 0.36 [-1.18, 1.86], q=0.719 | -6.13 | 4435 | 1.03 [-0.85, 2.79], q=0.384 | -5.14 |
| p_pf36_high (under) | 8396 | 1.86 [0.77, 2.94], q=0.004 | -4.11 | 8497 | 1.10 [-0.13, 2.48], q=0.143 | -5.45 |
| p_pf36_low (under) | 12373 | 1.24 [0.24, 2.26], q=0.029 | -4.66 | 9547 | 2.53 [1.37, 3.58], q=0.000 | -2.44 |
| min_risk_high (under) | 8699 | 2.53 [1.35, 3.64], q=0.000 | -3.38 | 7627 | 2.02 [0.74, 3.34], q=0.007 | -4.10 |
| min_stable (under) | 11387 | 0.58 [-0.35, 1.60], q=0.383 | -5.58 | 11020 | 1.22 [0.08, 2.36], q=0.067 | -4.69 |
| starter (under) | 16224 | 0.68 [-0.30, 1.52], q=0.195 | -5.55 | 15558 | 0.87 [-0.02, 1.88], q=0.123 | -5.43 |
| bench (under) | 9032 | 3.04 [1.99, 4.32], q=0.000 | -2.40 | 8417 | 3.00 [1.74, 4.12], q=0.000 | -2.24 |
| prior_over_high (under) | 8995 | 0.57 [-0.38, 1.72], q=0.400 | -6.19 | 9365 | 0.94 [-0.08, 1.98], q=0.126 | -5.59 |
| prior_over_low (under) | 9580 | 2.03 [1.07, 2.93], q=0.000 | -3.67 | 8087 | 2.68 [1.37, 3.86], q=0.000 | -2.56 |
| moved_up (under) | n/a | n/a | n/a | 254 | 0.35 [-5.41, 5.90], q=0.929 | -6.67 |
| moved_flat (under) | n/a | n/a | n/a | 989 | 2.46 [-0.17, 5.60], q=0.149 | -2.47 |

**Main-line reading:** The always-under lean is the dominant signal (+1.53 pp in 2024-25 and +1.62 pp in 2025-26 vs the vig-free close, q<0.001 both). Several under-side subsets hold a positive edge vs the vig-free close in both seasons after pooled BH: b2b (+2.51/+2.78), bench (+3.04/+3.00), away (+2.07/+1.97), dvp_low (+2.21/+2.70), low_pace (+1.81/+2.48), prior_over_low (+2.03/+2.68), min_risk_high (+2.53/+2.02), rest_le1 (+1.63/+1.58), blowout_rate_high (+1.36/+1.56), blowout_rate_low (+2.49/+1.64), blowout_proxy_low (+1.56/+1.97), p_pf36_low (+1.24/+2.53). **However, no main-line filter is profitable after Kalshi fees in either season:** the highest best-price ROI is -2.13% (b2b under, 2025-26); consensus-price ROI is -4% to -13%. The positive edges are smaller than vig plus fee. Filters that do not hold in both seasons: three_in_four (q 0.08 in 2024-25), home (q 0.08), high_pace (not significant), dvp_high (not significant), p_pf36_high (q 0.14 in 2025-26), blowout_proxy_high (q 0.26 in 2024-25), starter (not significant), min_stable (not significant), rest_ge3 (not significant).

## 3. Alt-line distance and season-by-season alt results

### 3.1 All stats, by cushion and side (walk-forward)

| Side | c | Season | n | Hit% [95% CI] | Implied% | Edge vs implied pp [CI], q | Edge vs 90c pp | ROI@90c% | q_roi |
|---|---:|---|---:|---|---:|---|---:|---:|---:|
| no | 1 | 2024-25 | 25195 | 68.9 [68.3, 69.5] | 68.6 | 0.23 [-0.28, 0.83], q=0.531 | -21.12 | -24.31 | 0.000 |
| no | 1 | 2025-26 | 23900 | 68.4 [67.9, 69.1] | 68.3 | 0.19 [-0.39, 0.85], q=0.672 | -21.56 | -24.79 | 0.000 |
| no | 2 | 2024-25 | 25195 | 79.5 [79.0, 80.1] | 80.5 | -0.94 [-1.42, -0.35], q=0.001 | -10.47 | -12.60 | 0.000 |
| no | 2 | 2025-26 | 23900 | 79.4 [78.9, 79.9] | 80.1 | -0.67 [-1.17, -0.14], q=0.023 | -10.62 | -12.76 | 0.000 |
| no | 3 | 2024-25 | 25195 | 86.1 [85.7, 86.5] | 87.4 | -1.27 [-1.66, -0.85], q=0.000 | -3.90 | -5.38 | 0.000 |
| no | 3 | 2025-26 | 23900 | 86.2 [85.8, 86.7] | 87.0 | -0.80 [-1.25, -0.34], q=0.002 | -3.77 | -5.24 | 0.000 |
| no | 4 | 2024-25 | 25195 | 90.5 [90.2, 90.9] | 91.4 | -0.85 [-1.20, -0.49], q=0.000 | 0.53 | -0.52 | 0.006 |
| no | 4 | 2025-26 | 23900 | 90.4 [90.0, 90.8] | 91.1 | -0.73 [-1.08, -0.35], q=0.001 | 0.38 | -0.69 | 0.002 |
| no | 5 | 2024-25 | 25195 | 93.2 [92.9, 93.4] | 93.8 | -0.68 [-0.96, -0.38], q=0.000 | 3.16 | 2.38 | 0.000 |
| no | 5 | 2025-26 | 23900 | 92.9 [92.6, 93.3] | 93.6 | -0.70 [-1.00, -0.38], q=0.000 | 2.93 | 2.12 | 0.000 |
| no | 6 | 2024-25 | 25195 | 95.0 [94.7, 95.2] | 95.5 | -0.52 [-0.76, -0.31], q=0.000 | 4.95 | 4.34 | 0.000 |
| no | 6 | 2025-26 | 23900 | 94.9 [94.6, 95.1] | 95.3 | -0.45 [-0.69, -0.19], q=0.002 | 4.85 | 4.23 | 0.000 |
| no | 7 | 2024-25 | 25195 | 96.2 [96.0, 96.4] | 96.6 | -0.40 [-0.63, -0.19], q=0.001 | 6.22 | 5.73 | 0.000 |
| no | 7 | 2025-26 | 23900 | 96.0 [95.8, 96.3] | 96.5 | -0.45 [-0.67, -0.22], q=0.000 | 6.03 | 5.53 | 0.000 |
| no | 8 | 2024-25 | 25195 | 97.2 [97.0, 97.4] | 97.5 | -0.30 [-0.50, -0.10], q=0.009 | 7.17 | 6.78 | 0.000 |
| no | 8 | 2025-26 | 23900 | 97.0 [96.8, 97.2] | 97.4 | -0.31 [-0.52, -0.12], q=0.005 | 7.04 | 6.63 | 0.000 |
| yes | 1 | 2024-25 | 23033 | 65.4 [64.8, 66.1] | 66.7 | -1.24 [-1.87, -0.57], q=0.000 | -24.56 | -28.09 | 0.000 |
| yes | 1 | 2025-26 | 22016 | 64.9 [64.3, 65.6] | 66.3 | -1.47 [-2.06, -0.81], q=0.000 | -25.13 | -28.72 | 0.000 |
| yes | 2 | 2024-25 | 17875 | 75.4 [74.7, 76.0] | 75.2 | 0.17 [-0.48, 0.83], q=0.700 | -14.64 | -17.18 | 0.000 |
| yes | 2 | 2025-26 | 17556 | 75.3 [74.7, 76.0] | 75.1 | 0.26 [-0.35, 0.94], q=0.560 | -14.66 | -17.21 | 0.000 |
| yes | 3 | 2024-25 | 14253 | 80.7 [80.0, 81.4] | 79.8 | 0.90 [0.23, 1.54], q=0.015 | -9.29 | -11.31 | 0.000 |
| yes | 3 | 2025-26 | 13912 | 80.5 [79.8, 81.2] | 79.6 | 0.88 [0.22, 1.56], q=0.025 | -9.54 | -11.58 | 0.000 |
| yes | 4 | 2024-25 | 11497 | 84.0 [83.3, 84.6] | 82.7 | 1.27 [0.64, 1.92], q=0.000 | -6.05 | -7.74 | 0.000 |
| yes | 4 | 2025-26 | 11358 | 84.1 [83.5, 84.8] | 82.6 | 1.46 [0.78, 2.18], q=0.000 | -5.89 | -7.57 | 0.000 |
| yes | 5 | 2024-25 | 9550 | 86.2 [85.5, 86.9] | 85.0 | 1.17 [0.50, 1.89], q=0.001 | -3.79 | -5.26 | 0.000 |
| yes | 5 | 2025-26 | 9321 | 86.2 [85.5, 86.9] | 84.9 | 1.28 [0.60, 1.97], q=0.002 | -3.84 | -5.32 | 0.000 |
| yes | 6 | 2024-25 | 8025 | 88.0 [87.4, 88.7] | 87.1 | 0.94 [0.28, 1.60], q=0.015 | -1.95 | -3.24 | 0.000 |
| yes | 6 | 2025-26 | 7720 | 88.5 [87.9, 89.3] | 86.8 | 1.75 [1.07, 2.44], q=0.000 | -1.46 | -2.71 | 0.000 |

**Alt-line distance reading:** At these flat-cushion cells, thinning the line raises YES hit rate and raising the ceiling raises NO hit rate, but the market-implied fair value moves with it. Against translated market-implied probability, YES c=3..6 has a small positive edge in both seasons (+0.88 to +1.75 pp, q<0.05 except YES c3 2025-26 q=0.03), while NO c=2..8 is negative vs implied in both seasons (the translated main-line distribution prices those deep NO legs slightly richer than they hit). Against the flat 90c ask, deep cushions show positive ROI simply because hit rates exceed 91%; the real forward ask is usually above 90c for those legs, so this is not a real-market profit. Points never reach 90% at c<=4 YES or c<=6 NO in either season (hit 63-84%), and NO points has a large negative 90c edge at every tested cushion.

### 3.2 Stat x cushion key cells (walk-forward)

| Side | c | Stat | Hit24% | Hit25% | Edge90 24 pp | Edge90 25 pp | ROI90 24% | ROI90 25% | q90 24 / 25 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| yes | 2 | points | 62.8 | 62.7 | -27.22 | -27.33 | -31.02 | -31.13 | 0.000 / 0.000 |
| yes | 2 | rebounds | 80.9 | 79.6 | -9.13 | -10.42 | -11.14 | -12.55 | 0.000 / 0.000 |
| yes | 2 | assists | 83.1 | 84.7 | -6.89 | -5.25 | -8.67 | -6.87 | 0.000 / 0.000 |
| yes | 2 | threes | 88.4 | 88.8 | -1.59 | -1.20 | -2.84 | -2.42 | 0.037 / 0.117 |
| yes | 3 | points | 69.6 | 69.3 | -20.40 | -20.67 | -23.51 | -23.81 | 0.000 / 0.000 |
| yes | 3 | rebounds | 89.4 | 88.3 | -0.59 | -1.66 | -1.74 | -2.92 | 0.204 / 0.001 |
| yes | 3 | assists | 90.7 | 92.0 | 0.71 | 2.00 | -0.32 | 1.10 | 0.222 / 0.001 |
| yes | 3 | threes | 93.8 | 96.0 | 3.82 | 5.96 | 3.10 | 5.45 | 0.001 / 0.000 |
| yes | 4 | points | 76.0 | 76.1 | -14.02 | -13.94 | -16.51 | -16.42 | 0.000 / 0.000 |
| yes | 4 | rebounds | 93.5 | 93.7 | 3.54 | 3.65 | 2.79 | 2.92 | 0.000 / 0.000 |
| yes | 4 | assists | 95.4 | 95.1 | 5.39 | 5.13 | 4.83 | 4.54 | 0.000 / 0.000 |
| yes | 4 | threes | 100.0 | nan | 10.00 | nan | 9.89 | nan | 0.000 / nan |
| no | 3 | points | 69.6 | 70.9 | -20.39 | -19.06 | -23.50 | -22.05 | 0.000 / 0.000 |
| no | 3 | rebounds | 87.3 | 87.6 | -2.69 | -2.35 | -4.05 | -3.68 | 0.000 / 0.000 |
| no | 3 | assists | 92.4 | 92.2 | 2.42 | 2.22 | 1.56 | 1.34 | 0.000 / 0.000 |
| no | 3 | threes | 96.3 | 96.0 | 6.29 | 5.99 | 5.81 | 5.48 | 0.000 / 0.000 |
| no | 4 | points | 75.1 | 75.6 | -14.93 | -14.40 | -17.50 | -16.93 | 0.000 / 0.000 |
| no | 4 | rebounds | 92.6 | 93.0 | 2.59 | 3.05 | 1.74 | 2.25 | 0.000 / 0.000 |
| no | 4 | assists | 96.7 | 95.9 | 6.72 | 5.87 | 6.29 | 5.36 | 0.000 / 0.000 |
| no | 4 | threes | 98.8 | 98.6 | 8.77 | 8.64 | 8.54 | 8.39 | 0.000 / 0.000 |
| no | 5 | points | 79.5 | 80.0 | -10.48 | -9.98 | -12.61 | -12.06 | 0.000 / 0.000 |
| no | 5 | rebounds | 95.8 | 95.7 | 5.83 | 5.74 | 5.31 | 5.21 | 0.000 / 0.000 |
| no | 5 | assists | 98.6 | 97.9 | 8.58 | 7.90 | 8.33 | 7.59 | 0.000 / 0.000 |
| no | 5 | threes | 99.6 | 99.4 | 9.56 | 9.43 | 9.41 | 9.26 | 0.000 / 0.000 |
| no | 6 | points | 83.4 | 84.0 | -6.56 | -5.98 | -8.31 | -7.67 | 0.000 / 0.000 |
| no | 6 | rebounds | 97.9 | 97.6 | 7.91 | 7.64 | 7.59 | 7.30 | 0.000 / 0.000 |
| no | 6 | assists | 99.3 | 99.0 | 9.25 | 8.95 | 9.07 | 8.74 | 0.000 / 0.000 |
| no | 6 | threes | 99.9 | 99.9 | 9.88 | 9.91 | 9.76 | 9.79 | 0.000 / 0.000 |

**Stat x cushion reading:** The same concrete profiles hold in both test seasons against the translated market probability and the 90c proxy: low-alt YES assists at c>=3 (hit 91-92% at c3, 95% at c4), low-alt YES rebounds at c>=3/4 (89% at c3, 94% at c4), low-alt YES threes at c=3 (94-96% at 90c, though negative vs the translated implied prob in 2024-25), high-alt NO threes at c>=3 (96% at c3, 99% at c4), high-alt NO assists at c>=4 (96-99%), high-alt NO rebounds at c>=4/5 (93-98%). Points does not clear 90c at c2-4 YES (63-76%) or c3-6 NO (70-84%) in either season. NO points c6 is 83-84% hit but implied fair value is ~84-85% and 90c ROI is -6% to -8%. Deep cells (c>=5 NO; c>=4 YES for assists/rebounds) clear 90c only because the 90c ask is below the true market ask; against actual asks in the Dec 2026 forward data, similar deep legs are roughly fair or slightly negative after fees.

### 3.3 Prior alt miss and SD cushion (walk-forward)

| Side | c | Filter | Hit24% | Hit25% | Edge_imp24 | Edge_imp25 | Edge90_24 | Edge90_25 | ROI90_24 | ROI90_25 | q90 24 / 25 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| yes | 2 | prior_miss0 | 92.7 | 92.0 | 4.49 | 4.46 | 2.67 | 1.99 | 1.84 | 1.09 | 0.052 / 0.088 |
| yes | 3 | prior_miss0 | 94.9 | 94.8 | 2.62 | 2.94 | 4.86 | 4.77 | 4.24 | 4.15 | 0.000 / 0.000 |
| yes | 4 | prior_miss0 | 97.0 | 96.8 | 2.66 | 2.76 | 6.98 | 6.83 | 6.57 | 6.40 | 0.000 / 0.000 |
| no | 2 | prior_miss0 | 92.8 | 94.4 | -2.75 | -1.30 | 2.76 | 4.40 | 1.94 | 3.74 | 0.000 / 0.000 |
| no | 3 | prior_miss0 | 95.6 | 95.6 | -2.42 | -2.52 | 5.56 | 5.64 | 5.01 | 5.10 | 0.000 / 0.000 |
| no | 4 | prior_miss0 | 97.7 | 97.8 | -1.34 | -1.36 | 7.73 | 7.75 | 7.40 | 7.42 | 0.000 / 0.000 |
| yes | 3 | prior_miss_gt15 | 73.5 | 73.0 | -0.39 | -0.38 | -16.49 | -17.04 | -19.22 | -19.82 | 0.000 / 0.000 |
| yes | 3 | prior_miss_safe | 91.0 | 90.3 | 2.76 | 2.53 | 1.01 | 0.31 | 0.01 | -0.76 | 0.016 / 0.439 |
| no | 3 | prior_miss_gt15 | 75.5 | 76.2 | 0.61 | 1.10 | -14.49 | -13.78 | -17.03 | -16.24 | 0.000 / 0.000 |
| no | 3 | prior_miss_safe | 91.8 | 92.1 | -2.28 | -1.91 | 1.76 | 2.13 | 0.83 | 1.24 | 0.000 / 0.000 |
| yes | 4 | prior_miss_gt15 | 77.3 | 76.6 | 0.37 | 0.33 | -12.74 | -13.42 | -15.10 | -15.85 | 0.000 / 0.000 |
| yes | 4 | prior_miss_safe | 91.8 | 91.8 | 2.32 | 2.61 | 1.85 | 1.75 | 0.93 | 0.83 | 0.000 / 0.000 |
| no | 4 | prior_miss_gt15 | 77.5 | 77.6 | 0.85 | 1.03 | -12.52 | -12.37 | -14.86 | -14.69 | 0.000 / 0.000 |
| no | 4 | prior_miss_safe | 94.7 | 94.8 | -1.41 | -1.35 | 4.73 | 4.80 | 4.10 | 4.18 | 0.000 / 0.000 |
| yes | 2 | z_ge1.5_miss0 | 93.0 | 91.6 | 3.04 | 3.06 | 2.98 | 1.60 | 2.18 | 0.66 | 0.091 / 0.388 |
| yes | 3 | z_ge1.5_miss0 | 95.1 | 95.9 | 1.94 | 3.08 | 5.09 | 5.85 | 4.50 | 5.33 | 0.000 / 0.000 |
| no | 3 | z_ge1.5_miss0 | 95.6 | 95.7 | -2.41 | -2.52 | 5.59 | 5.66 | 5.05 | 5.12 | 0.000 / 0.000 |
| no | 4 | z_ge1.5_miss0 | 97.8 | 97.8 | -1.32 | -1.35 | 7.76 | 7.79 | 7.42 | 7.46 | 0.000 / 0.000 |

**Prior miss reading:** `prior_miss=0` on the same alt line is the most reliable alt filter in both test seasons. YES miss0 at c3/c4 hits 95-97% and is positive vs translated implied (+2.62 to +2.94 pp, q<0.01) and vs 90c; NO miss0 at c2/c3/c4 hits 93-98% and is positive vs 90c in both seasons, but negative vs translated implied (-1.3 to -2.8 pp) because the translated main-line distribution prices those NO legs higher. The trap `prior_miss>15%` fails in both seasons: YES c3 hits 73-74% and NO c3 hits 75-76% (ROI@90c -13.8% to -19.8%, q90<0.01 both), with similar misses at c4. SD cushion z>=1.5 plus miss0 is positive vs 90c in both seasons for YES c3 and NO c3/c4, but again NO is negative vs translated implied. At c=3 with z<1 (thin cushion) NO is 75% hit in both seasons (ROI@90c -15% to -17%); thin cushion is the trap.

### 3.4 Rest, blowout, foul, matchup/pace, home/away, role and CV contrasts on thin alt legs

Contrast = raw hit-rate difference high minus low bucket (pp) with paired game-bootstrap 95% CI and pooled BH q, on low-alt YES c=2 and high-alt NO c=3. All absolute bucket legs are in `fs_nba_results.csv`; no absolute bucket clears the 90c or translated-implied test after BH in both seasons.

| Profile | Factor | Diff24 [CI], q24 | Diff25 [CI], q25 | Holds both seasons? |
|---|---|---|---|---|
| yes c=2 | b2b | -1.72 [-3.52, -0.11], q=0.079 | -1.00 [-3.03, 0.91], q=0.451 | same sign, not sig both |
| yes c=2 | three_in_four | 0.04 [-1.52, 1.52], q=0.974 | -1.46 [-3.03, -0.04], q=0.084 | no (sign flips) |
| yes c=2 | rest3plus | -1.46 [-4.02, 0.86], q=0.360 | -0.89 [-4.08, 2.00], q=0.673 | same sign, not sig both |
| yes c=2 | home | 0.50 [-0.92, 1.89], q=0.594 | 0.13 [-1.05, 1.54], q=0.888 | same sign, not sig both |
| yes c=2 | pace_high | -0.13 [-2.24, 1.90], q=0.929 | 0.19 [-1.45, 1.88], q=0.880 | no (sign flips) |
| yes c=2 | dvp_fav | 3.87 [2.22, 5.39], q=0.000 | 0.79 [-1.01, 2.54], q=0.498 | same sign, not sig both |
| yes c=2 | blowout_high | 0.02 [-1.61, 1.47], q=0.989 | 0.10 [-1.51, 1.63], q=0.929 | same sign, not sig both |
| yes c=2 | blowout_rate_high | 1.01 [-0.30, 2.32], q=0.229 | 0.41 [-1.09, 2.05], q=0.695 | same sign, not sig both |
| yes c=2 | foul_risk_high | -3.23 [-4.70, -1.82], q=0.000 | -2.24 [-3.74, -0.51], q=0.013 | yes (same sign, q<.05 both) |
| yes c=2 | min_risk_high | -3.35 [-5.11, -1.53], q=0.001 | -1.71 [-3.34, -0.07], q=0.070 | same sign, not sig both |
| yes c=2 | min_stable | 3.36 [1.46, 5.07], q=0.001 | 2.18 [0.52, 3.72], q=0.017 | yes (same sign, q<.05 both) |
| yes c=2 | starter | 2.50 [0.83, 4.31], q=0.009 | 0.95 [-0.63, 2.47], q=0.350 | same sign, not sig both |
| yes c=2 | cv_high | -2.78 [-4.49, -0.95], q=0.007 | -2.90 [-4.64, -1.17], q=0.003 | yes (same sign, q<.05 both) |
| yes c=2 | n_prior | -0.49 [-7.60, 8.53], q=0.931 | -0.54 [-6.75, 5.63], q=0.904 | same sign, not sig both |
| no c=3 | b2b | -0.39 [-1.68, 0.69], q=0.607 | -0.39 [-1.56, 0.72], q=0.629 | same sign, not sig both |
| no c=3 | three_in_four | -0.81 [-1.67, 0.11], q=0.141 | -0.15 [-1.10, 0.77], q=0.818 | same sign, not sig both |
| no c=3 | rest3plus | -0.13 [-2.22, 1.59], q=0.929 | -0.00 [-2.01, 2.31], q=0.999 | same sign, not sig both |
| no c=3 | home | 0.18 [-0.61, 1.05], q=0.759 | -0.62 [-1.55, 0.16], q=0.240 | no (sign flips) |
| no c=3 | pace_high | -0.02 [-1.14, 1.07], q=0.980 | -0.55 [-1.53, 0.55], q=0.423 | same sign, not sig both |
| no c=3 | dvp_fav | 2.38 [1.22, 3.65], q=0.000 | -1.20 [-2.32, -0.12], q=0.062 | no (sign flips) |
| no c=3 | blowout_high | -0.09 [-0.99, 0.90], q=0.897 | 0.58 [-0.41, 1.67], q=0.386 | no (sign flips) |
| no c=3 | blowout_rate_high | -0.03 [-1.04, 0.97], q=0.968 | -0.32 [-1.30, 0.74], q=0.644 | same sign, not sig both |
| no c=3 | foul_risk_high | 0.77 [-0.16, 1.68], q=0.176 | 0.36 [-0.69, 1.51], q=0.651 | same sign, not sig both |
| no c=3 | min_risk_high | 4.01 [2.97, 5.27], q=0.000 | 1.70 [0.51, 2.87], q=0.013 | yes (same sign, q<.05 both) |
| no c=3 | min_stable | -3.43 [-4.54, -2.33], q=0.000 | -1.84 [-2.99, -0.59], q=0.007 | yes (same sign, q<.05 both) |
| no c=3 | starter | -3.89 [-4.93, -2.83], q=0.000 | -2.50 [-3.58, -1.35], q=0.000 | yes (same sign, q<.05 both) |
| no c=3 | cv_high | 5.33 [4.09, 6.55], q=0.000 | 4.64 [3.59, 5.88], q=0.000 | yes (same sign, q<.05 both) |
| no c=3 | n_prior | 1.33 [-4.35, 7.13], q=0.726 | -3.92 [-6.90, -0.62], q=0.038 | no (sign flips) |

**Factor reading:** On thin low-alt YES c=2, three factors are consistent in both seasons and survive BH: high prior foul rate (p_pf36 high) lowers hit (-3.23 pp 2024-25, -2.24 pp 2025-26) and high CV lowers hit (-2.78, -2.90), while minute stability (pct_min24>=0.8) raises hit (+3.36, +2.18). Minute-risk high is negative in 2024-25 (-3.35) but q=0.07 in 2025-26. On thin high-alt NO c=3, consistent contrasts are mostly role/scale: high CV raises hit (+5.33, +4.64), starter lowers it (-3.89, -2.50), minute-risk high raises it (+4.01, +1.70), minute stability lowers it (-3.43, -1.84). Rest/B2B/3-in-4, home/away, pace high-low and pregame blowout proxy/rate contrasts are centered near zero in both seasons and do not hold. DvP favorable is inconsistent: +3.87 pp for YES c2 in 2024-25 (q<0.05) but +0.79 in 2025-26; +2.38 pp for NO c3 in 2024-25 but -1.20 in 2025-26. The consistent factor contrasts do not by themselves turn an absolute alt leg into a positive-edge leg vs 90c/actual ask; they are conditional shifts, not profitable stand-alone filters.

## 4. Walk-forward fitted models

| Model | Test season | n | Hit% | Implied% | Edge pp [CI] | q | ROI after fees % [CI] |
|---|---|---:|---:|---:|---|---:|---|
| main_logit_all | 2024-25 | 25256 | 52.9 | 51.6 | 1.32 [0.69, 1.95] | 0.000 | -7.37 [-8.48, -6.27] |
| main_logit_top25 | 2024-25 | 9043 | 54.8 | 53.0 | 1.83 [0.79, 2.77] | 0.002 | -6.43 [-8.20, -4.83] |
| alt_logit_top10 | 2024-25 | 17782 | 68.8 | 66.3 | 2.50 [1.60, 3.36] | 0.000 | -24.41 [-25.41, -23.52] |
| main_logit_all | 2025-26 | 23975 | 53.6 | 51.8 | 1.85 [1.17, 2.46] | 0.000 | -6.43 [-7.62, -5.36] |
| main_logit_top25 | 2025-26 | 5361 | 58.4 | 54.5 | 3.89 [2.18, 5.33] | 0.000 | -3.05 [-5.88, -0.64] |
| alt_logit_top10 | 2025-26 | 16959 | 68.1 | 66.3 | 1.81 [0.91, 2.60] | 0.000 | -25.19 [-26.19, -24.36] |

**Model reading:** The main-line logistic model (fit only on earlier seasons) picks the under side most of the time and adds a small edge vs the vig-free close (top-25% confidence: +1.83 pp in 2024-25, +3.89 pp in 2025-26, q<0.01 both), but ROI after fees is negative in both seasons (-6.4% and -3.05% at consensus price). The alt-line logistic model selects thin-to-medium cushions with high model-vs-implied edge (+2.50/+1.81 pp vs translated implied, q<0.01 both), but those selected legs hit only 68-69% and lose heavily at a 90c ask (-24% to -25% ROI). Neither model is a profitable leg filter.

## 5. Blowout, foul trouble, and minutes risk: actual-game diagnostics

These are post-hoc outcome buckets (actual game margin, actual fouls, actual minutes), shown only as mechanism checks; pregame filters are in Sections 2-3.

| Season | Bucket | n | Over hit% | Over-vs-close pp | YES c2 hit% | NO c3 hit% |
|---|---|---:|---:|---:|---:|---:|
| 2024-25 | actual_blowout_ge15 | 7925 | 46.1 | -3.07 | 72.8 | 87.5 |
| 2024-25 | actual_close_le5 | 6457 | 49.5 | 0.11 | 77.7 | 84.5 |
| 2024-25 | actual_foul_ge5 | 1528 | 47.8 | nan | 74.8 | 85.5 |
| 2024-25 | actual_foul_lt5 | 23728 | 47.7 | nan | 75.4 | 86.1 |
| 2024-25 | actual_min_lt20 | 4837 | 30.2 | nan | 57.0 | 95.8 |
| 2024-25 | actual_min_ge24 | 17141 | 53.4 | nan | 79.9 | 82.6 |
| 2025-26 | actual_blowout_ge15 | 8303 | 45.7 | -3.65 | 73.3 | 87.8 |
| 2025-26 | actual_close_le5 | 5734 | 49.2 | -0.02 | 76.5 | 84.8 |
| 2025-26 | actual_foul_ge5 | 1550 | 48.8 | nan | 75.2 | 85.3 |
| 2025-26 | actual_foul_lt5 | 22425 | 47.6 | nan | 75.4 | 86.3 |
| 2025-26 | actual_min_lt20 | 4620 | 30.6 | nan | 57.5 | 95.3 |
| 2025-26 | actual_min_ge24 | 15878 | 53.2 | nan | 80.0 | 82.9 |

**Diagnostics reading:** Actual blowout games (|margin|>=15) have lower over hit (46% both seasons, over-vs-close -3.1/-3.7 pp) than close games (49%, ~0 pp), and lower YES c2 hit (73% vs 77-78%) but slightly higher NO c3 (87-88% vs 85%). Pregame blowout proxy and prior team blowout rate do not give a consistent alt-line separation in both seasons (Section 3.4), and the pregame blowout-proxy main under edge is present only in 2025-26 (q=0.02) and not 2024-25 (q=0.26). Actual foul trouble (pf>=5) has almost no alt-line effect (YES c2 75% vs 75%; NO c3 85% vs 86%), consistent with pregame foul rate being only a small thin-YES shift. Actual low minutes (<20) are decisive (YES c2 57%, NO c3 95-96%) but are not known pregame; prior minute-risk proxies give weaker, mostly scale-confounded shifts.

## 6. Line movement vs closing consensus

The derived odds tape is a closing-snapshot dataset, not a full open-to-close tape: only 2,212 of 73,943 props (3.0%) have at least one book with a snapshot span >=30 min (2023-24: 0 rows; 2024-25: 799 rows; 2025-26: 1,413 rows). Among those, positive movement props are too few: in 2025-26 moved_up n=254 (under edge +0.35 pp, q=0.93), moved_flat n=989 (+2.46 pp, q=0.15); moved_down has fewer than 50 rows and was not tested; 2024-25 movement cells did not reach the n>=50 test threshold. **Line movement vs closing consensus cannot be evaluated across the full seasons with these files and shows no usable edge where data exist.**

## 7. 2026-27 forward check: graded Dec 1-16 2026 Kalshi legs

### 7.1 Real ticket legs (1,118 legs, 51 games, actual ticket ask, fee included)

| Filter | Side | n | Games | Hit% [CI] | Ask% | Edge vs ask pp [CI] | q_edge | ROI after fees% [CI] | q_roi |
|---|---|---:|---:|---|---:|---|---:|---|---:|
| all_yes | yes | 449 | 51 | 83.3 [80.2, 86.6] | 83.5 | -0.22 [-3.38, 2.64] | 0.974 | -1.78 [-5.35, 1.55] | 0.586 |
| ask_ge90_yes | yes | 171 | 48 | 89.5 [84.8, 93.2] | 91.8 | -2.33 [-7.11, 1.48] | 0.800 | -3.59 [-8.74, 0.52] | 0.297 |
| miss0_yes | yes | 55 | 30 | 87.3 [77.1, 96.9] | 89.6 | -2.36 [-12.28, 7.00] | 0.883 | -3.81 [-14.81, 6.51] | 0.730 |
| miss_gt0_yes | yes | 394 | 50 | 82.7 [79.6, 86.2] | 82.7 | 0.08 [-3.18, 2.92] | 0.974 | -1.47 [-5.13, 1.85] | 0.673 |
| zb_z_lt1_yes | yes | 156 | 39 | 71.8 [66.2, 78.9] | 73.9 | -2.13 [-9.19, 4.33] | 0.871 | -5.04 [-13.82, 3.51] | 0.492 |
| zb_z_1_1.5_yes | yes | 217 | 47 | 88.9 [85.2, 92.2] | 87.9 | 1.03 [-2.62, 4.26] | 0.871 | -0.08 [-4.17, 3.56] | 0.982 |
| zb_z_1.5_2_yes | yes | 71 | 39 | 93.0 [86.4, 98.6] | 90.6 | 2.34 [-4.34, 7.83] | 0.871 | 1.41 [-5.90, 7.40] | 0.858 |
| stat_points_yes | yes | 70 | 34 | 77.1 [67.6, 86.9] | 83.4 | -6.26 [-15.28, 3.52] | 0.640 | -8.92 [-19.54, 2.64] | 0.280 |
| stat_rebounds_yes | yes | 159 | 46 | 85.5 [79.4, 91.5] | 87.4 | -1.91 [-7.56, 4.06] | 0.871 | -3.45 [-9.83, 3.25] | 0.586 |
| stat_assists_yes | yes | 104 | 32 | 78.8 [71.7, 86.3] | 77.7 | 1.19 [-7.62, 8.19] | 0.939 | -0.39 [-11.35, 8.50] | 0.982 |
| stat_threes_yes | yes | 116 | 39 | 87.9 [82.2, 94.4] | 83.5 | 4.47 [-0.86, 9.59] | 0.548 | 3.75 [-2.57, 9.79] | 0.492 |
| z_ge1.5_miss0_yes | yes | 37 | 26 | 89.2 [75.8, 100.0] | 90.2 | -1.05 [-13.98, 9.72] | 0.974 | -2.31 [-16.59, 9.51] | 0.913 |
| all_no | no | 669 | 41 | 88.3 [85.4, 91.2] | 87.5 | 0.82 [-1.77, 3.66] | 0.871 | -0.36 [-3.37, 2.83] | 0.916 |
| ask_ge90_no | no | 306 | 39 | 93.5 [90.7, 96.1] | 92.2 | 1.26 [-1.43, 3.87] | 0.822 | 0.28 [-2.61, 3.08] | 0.921 |
| miss0_no | no | 105 | 38 | 96.2 [92.6, 99.1] | 90.3 | 5.90 [2.79, 8.77] | 0.009 | 5.32 [1.88, 8.48] | 0.020 |
| miss_gt0_no | no | 564 | 41 | 86.9 [83.7, 90.0] | 87.0 | -0.12 [-3.22, 2.90] | 0.974 | -1.45 [-4.86, 2.01] | 0.668 |
| zb_z_lt1_no | no | 133 | 36 | 76.7 [67.1, 85.9] | 79.9 | -3.22 [-13.12, 4.68] | 0.871 | -5.83 [-17.49, 3.87] | 0.556 |
| zb_z_1_1.5_no | no | 265 | 38 | 90.2 [85.9, 93.9] | 88.3 | 1.84 [-2.18, 5.59] | 0.834 | 0.87 [-3.72, 5.06] | 0.858 |
| zb_z_1.5_2_no | no | 211 | 40 | 91.9 [88.7, 95.4] | 90.1 | 1.83 [-1.43, 5.28] | 0.800 | 0.88 [-2.69, 4.67] | 0.843 |
| zb_z_ge2_no | no | 60 | 32 | 93.3 [87.5, 98.4] | 91.6 | 1.75 [-3.72, 6.41] | 0.871 | 0.79 [-5.17, 5.81] | 0.916 |
| stat_points_no | no | 220 | 40 | 86.8 [82.8, 90.8] | 87.1 | -0.28 [-4.33, 3.62] | 0.974 | -1.62 [-6.18, 2.79] | 0.724 |
| stat_rebounds_no | no | 180 | 39 | 88.9 [83.5, 93.9] | 87.5 | 1.38 [-3.49, 5.76] | 0.871 | 0.26 [-5.32, 5.21] | 0.982 |
| stat_assists_no | no | 106 | 32 | 85.8 [79.6, 93.2] | 87.3 | -1.41 [-7.49, 6.10] | 0.883 | -2.93 [-9.89, 5.61] | 0.684 |
| stat_threes_no | no | 163 | 31 | 91.4 [86.6, 95.7] | 88.3 | 3.15 [-1.77, 7.45] | 0.573 | 2.31 [-3.13, 7.11] | 0.586 |
| z_ge1.5_miss0_no | no | 100 | 38 | 96.0 [92.3, 99.1] | 90.5 | 5.55 [2.12, 8.45] | 0.019 | 4.93 [1.17, 8.14] | 0.037 |
| all | mixed | 1118 | 51 | 86.3 [84.2, 88.4] | 85.9 | 0.41 [-1.48, 2.11] | 0.883 | -0.91 [-3.10, 1.08] | 0.626 |
| ask_ge90 | mixed | 477 | 49 | 92.0 [89.7, 94.0] | 92.1 | -0.02 [-2.27, 1.95] | 0.983 | -1.10 [-3.51, 1.02] | 0.586 |

### 7.2 All graded Dec 2026 Kalshi leg rows (7,822 legs, 78 games, actual ask, fee included)

| Filter | Side | n | Games | Hit% [CI] | Ask% | Edge vs ask pp [CI] | q_edge | ROI after fees% [CI] | q_roi |
|---|---|---:|---:|---|---:|---|---:|---|---:|
| all | mixed | 7822 | 78 | 82.4 [81.5, 83.3] | 83.7 | -1.27 [-2.20, -0.29] | 0.121 | -3.13 [-4.22, -2.01] | 0.000 |
| all_yes | yes | 2804 | 78 | 81.7 [80.1, 83.3] | 82.3 | -0.56 [-2.11, 0.90] | 0.871 | -2.43 [-4.28, -0.67] | 0.052 |
| ask_ge90_yes | yes | 674 | 76 | 89.5 [86.4, 92.1] | 92.3 | -2.87 [-5.94, -0.19] | 0.359 | -4.15 [-7.43, -1.28] | 0.037 |
| emp_fail0_yes | yes | 216 | 57 | 89.4 [84.5, 93.6] | 88.7 | 0.61 [-4.22, 4.73] | 0.950 | -0.63 [-6.05, 3.97] | 0.916 |
| emp_fail_gt0_yes | yes | 2585 | 77 | 81.0 [79.5, 82.6] | 81.7 | -0.68 [-2.32, 0.91] | 0.871 | -2.62 [-4.56, -0.72] | 0.043 |
| zb_z_lt1_yes | yes | 1917 | 75 | 77.6 [75.5, 79.7] | 79.1 | -1.57 [-3.67, 0.56] | 0.573 | -3.97 [-6.53, -1.34] | 0.019 |
| zb_z_1_1.5_yes | yes | 738 | 76 | 90.5 [88.4, 92.7] | 88.8 | 1.74 [-0.47, 4.10] | 0.573 | 0.71 [-1.73, 3.32] | 0.798 |
| zb_z_1.5_2_yes | yes | 132 | 50 | 90.9 [82.7, 96.7] | 90.7 | 0.21 [-8.11, 6.04] | 0.974 | -0.95 [-10.10, 5.42] | 0.916 |
| units_u_le1_yes | yes | 721 | 60 | 74.1 [71.4, 77.2] | 75.0 | -0.97 [-3.74, 2.16] | 0.871 | -3.67 [-7.31, 0.44] | 0.215 |
| units_u_1_2_yes | yes | 764 | 68 | 82.2 [79.5, 85.1] | 82.9 | -0.74 [-3.36, 1.92] | 0.871 | -2.54 [-5.65, 0.65] | 0.280 |
| units_u_2_3_yes | yes | 514 | 69 | 86.0 [83.5, 88.7] | 86.9 | -0.92 [-3.36, 1.84] | 0.871 | -2.44 [-5.18, 0.68] | 0.280 |
| units_u_ge3_yes | yes | 802 | 72 | 85.3 [82.6, 87.7] | 85.2 | 0.13 [-2.57, 2.57] | 0.974 | -1.40 [-4.54, 1.42] | 0.586 |
| stat_points_yes | yes | 656 | 65 | 80.2 [77.2, 82.9] | 80.8 | -0.61 [-3.59, 2.11] | 0.883 | -2.64 [-6.24, 0.62] | 0.297 |
| stat_rebounds_yes | yes | 931 | 75 | 82.7 [80.3, 85.2] | 84.0 | -1.32 [-3.64, 1.26] | 0.817 | -3.17 [-5.87, -0.17] | 0.122 |
| stat_assists_yes | yes | 554 | 63 | 81.6 [78.5, 85.1] | 82.3 | -0.72 [-4.03, 2.87] | 0.883 | -2.59 [-6.57, 1.70] | 0.492 |
| stat_threes_yes | yes | 663 | 68 | 81.9 [78.8, 84.5] | 81.2 | 0.67 [-2.13, 3.17] | 0.883 | -1.01 [-4.42, 2.02] | 0.769 |
| z_ge1.5_fail0_yes | yes | 83 | 39 | 89.2 [80.3, 96.7] | 89.7 | -0.49 [-9.46, 6.87] | 0.974 | -1.82 [-11.59, 6.34] | 0.858 |
| low_alt_yes_thr_le2 | yes | 1520 | 75 | 82.4 [80.6, 84.5] | 83.3 | -0.88 [-2.75, 1.13] | 0.851 | -2.70 [-4.84, -0.32] | 0.076 |
| high_alt_yes_thr_gt2 | yes | 1284 | 74 | 80.8 [78.6, 82.9] | 81.0 | -0.19 [-2.51, 1.95] | 0.974 | -2.10 [-4.94, 0.46] | 0.297 |
| low_alt_yes_thr_le2_fail0 | yes | 152 | 55 | 90.1 [84.6, 94.5] | 89.7 | 0.41 [-4.98, 4.80] | 0.974 | -0.77 [-6.71, 4.02] | 0.916 |
| all_no | no | 5018 | 68 | 82.8 [81.3, 84.3] | 84.5 | -1.66 [-3.15, -0.22] | 0.286 | -3.52 [-5.25, -1.83] | 0.001 |
| ask_ge90_no | no | 1785 | 66 | 91.8 [89.5, 93.4] | 93.4 | -1.65 [-3.89, -0.01] | 0.538 | -2.81 [-5.18, -1.07] | 0.037 |
| emp_fail0_no | no | 559 | 66 | 93.0 [90.7, 95.3] | 92.0 | 1.03 [-1.08, 3.34] | 0.851 | -0.03 [-2.31, 2.46] | 0.983 |
| emp_fail_gt0_no | no | 4445 | 68 | 81.5 [79.9, 83.1] | 83.6 | -2.04 [-3.64, -0.44] | 0.154 | -4.05 [-5.94, -2.16] | 0.001 |
| zb_z_lt1_no | no | 1381 | 60 | 71.0 [68.0, 73.8] | 75.8 | -4.79 [-8.29, -1.39] | 0.068 | -8.50 [-12.91, -4.19] | 0.001 |
| zb_z_1_1.5_no | no | 1434 | 65 | 81.4 [79.1, 83.8] | 83.5 | -2.10 [-4.33, 0.12] | 0.527 | -4.10 [-6.71, -1.45] | 0.030 |
| zb_z_1.5_2_no | no | 1160 | 66 | 89.7 [87.4, 91.9] | 89.2 | 0.46 [-1.68, 2.57] | 0.883 | -0.70 [-3.06, 1.64] | 0.798 |
| zb_z_ge2_no | no | 1029 | 67 | 92.9 [91.5, 94.4] | 92.3 | 0.58 [-0.77, 2.01] | 0.871 | -0.49 [-1.94, 1.04] | 0.774 |
| units_u_le1_no | no | 279 | 52 | 58.1 [51.6, 65.5] | 75.4 | -17.33 [-25.69, -8.43] | 0.004 | -24.84 [-34.56, -13.66] | 0.000 |
| units_u_1_2_no | no | 1059 | 60 | 77.3 [75.4, 79.4] | 77.9 | -0.58 [-2.67, 1.59] | 0.871 | -2.85 [-5.46, -0.18] | 0.117 |
| units_u_2_3_no | no | 1322 | 67 | 84.4 [82.2, 86.4] | 86.3 | -1.88 [-3.77, 0.04] | 0.422 | -3.59 [-5.79, -1.39] | 0.019 |
| units_u_ge3_no | no | 2344 | 68 | 87.3 [85.9, 88.8] | 87.6 | -0.24 [-1.65, 1.25] | 0.929 | -1.63 [-3.20, 0.03] | 0.158 |
| stat_points_no | no | 1358 | 68 | 82.5 [80.1, 84.9] | 84.0 | -1.55 [-3.76, 0.65] | 0.573 | -3.42 [-6.05, -0.85] | 0.037 |
| stat_rebounds_no | no | 1307 | 66 | 82.4 [79.9, 84.9] | 84.0 | -1.63 [-4.16, 0.84] | 0.700 | -3.54 [-6.51, -0.65] | 0.076 |
| stat_assists_no | no | 953 | 61 | 82.8 [79.7, 85.8] | 85.1 | -2.33 [-5.37, 0.67] | 0.573 | -4.25 [-7.76, -0.77] | 0.060 |
| stat_threes_no | no | 1400 | 67 | 83.6 [81.3, 85.9] | 85.0 | -1.33 [-3.64, 0.88] | 0.712 | -3.10 [-5.78, -0.52] | 0.063 |
| z_ge1.5_fail0_no | no | 552 | 66 | 93.3 [91.0, 95.4] | 92.1 | 1.22 [-0.86, 3.42] | 0.800 | 0.18 [-2.06, 2.56] | 0.953 |
| high_alt_no_thr_ge3 | no | 4807 | 68 | 83.3 [81.9, 84.8] | 84.8 | -1.49 [-2.99, -0.08] | 0.324 | -3.30 [-5.04, -1.67] | 0.001 |
| low_alt_no_thr_lt3 | no | 211 | 46 | 72.5 [66.1, 79.2] | 77.9 | -5.38 [-13.17, 1.79] | 0.618 | -8.91 [-18.23, 0.13] | 0.186 |
| high_alt_no_thr_ge3_fail0 | no | 543 | 66 | 93.2 [90.7, 95.5] | 92.2 | 0.99 [-1.42, 3.28] | 0.871 | -0.05 [-2.64, 2.38] | 0.982 |

**Forward reading:** Overall real ticket legs are calibrated to ask (86.31% hit vs 85.91% ask, edge +0.41 pp, q=0.88; ROI after fees -0.91%, q=0.63). The broad Dec Kalshi sample is negative after fees (82.43% hit vs 83.70% ask, edge -1.27 pp, ROI -3.13%, q_roi<0.001) and beats nothing after BH. The only forward slice that survives BH is real-ticket NO with zero prior misses on the ticket line: n=105, hit 96.19% vs ask 90.29%, edge +5.90 pp [2.79, 8.77] q=0.01, ROI +5.32% [1.88, 8.48] q=0.02 (z>=1.5 plus miss0 NO: edge +5.55 pp, q=0.02, ROI +4.93%, q=0.04). That slice is not confirmed in the broader Dec all-Kalshi sample: emp_fail0 NO is +1.03 pp (q=0.85, ROI -0.03%) and z>=1.5+fail0 NO is +1.22 pp (q=0.80). Thin NO legs (<=1 unit cushion) are a severe forward trap: -17.33 pp vs ask (q<0.001), ROI -24.84% (q<0.001); NO z<1 is -4.79 pp (q=0.07, ROI -8.50%, q_roi<0.001). Low-alt YES (thr<=2) is -0.88 pp (ns, ROI -2.70%); high-alt NO (thr>=3) is -1.49 pp (ns, ROI -3.30%). Rest/blowout/matchup factors cannot be tested in Dec 2026 because team_games/player_features stop at 2026-10-20.

## 8. Concrete leg filters: what holds in every test season and what does not

**Holds in both 2024-25 and 2025-26 out-of-sample seasons after pooled BH (but not profitable after real fees where priced):**
- Main-line under side subsets vs vig-free close: always-under baseline (+1.53/+1.62 pp), b2b under (+2.51/+2.78), bench under (+3.04/+3.00), away under (+2.07/+1.97), dvp_low under (+2.21/+2.70), low_pace under (+1.81/+2.48), prior_over_low under (+2.03/+2.68), min_risk_high under (+2.53/+2.02), rest_le1 under (+1.63/+1.58), blowout_rate_high under (+1.36/+1.56), blowout_rate_low under (+2.49/+1.64), blowout_proxy_low under (+1.56/+1.97), p_pf36_low under (+1.24/+2.53). All have best-price ROI negative in both seasons (max -2.13%).
- Alt-line YES floor edges vs translated market implied and vs 90c: low-alt YES c>=3 overall (edge vs implied +0.88 to +1.75 pp); YES assists c>=3, YES rebounds c>=3/4; YES prior miss=0 at c=2/3/4 (+2.62 to +4.49 pp vs implied); YES z>=1.5 at c=3; YES z 1-1.5 and 1.5-2 at c=3. At a flat 90c ask, YES assists c4, YES rebounds c4 and YES threes c3 also hold; but actual forward asks above 90c erase the deep-leg edge.
- Alt-line NO ceiling at flat 90c (proxy only): NO c>=5, NO threes c>=3, NO assists c>=4, NO rebounds c>=4, NO prior miss=0 at c=2/3/4, NO z>=1.5 at c=3. These are **not** confirmed against translated market-implied probability (all negative -0.3 to -2.8 pp) or against broad Dec actual asks (negative after fees overall).
- Trap profiles that fail in both seasons: prior alt miss >15% (73-78% hit, ROI@90c -12% to -20%), thin cushion z<1, NO points at c<=6, YES points at c<=4. Thin NO legs (<=1 unit) are also the worst forward slice (-17.3 pp vs actual ask).

**Does not hold in every test season / fails out of sample or after correction:**
- Main-line profitability: every main filter loses after Kalshi fees in both seasons despite positive edge vs the vig-free close; the under lean is real but smaller than vig+fee.
- Rest/B2B/3-in-4 and home/away effects on alt legs: contrasts near zero in both seasons (b2b YES c2 -1.72 pp in 2024-25 but ~0 significant in 2025-26; NO c3 b2b ~-0.4 pp both; home changes sign). Rest effects appear only as a small main-line under edge, not as an alt-line edge.
- Pregame blowout proxy/prior blowout rate: no consistent alt-line separation in both seasons; main-line blowout_proxy_high under holds only in 2025-26 (q=0.26 in 2024-25). Actual blowouts lower over hit by ~3 pp and YES c2 by ~4 pp, but pregame proxies do not capture enough.
- Foul trouble: prior foul rate high lowers thin YES c2 hit in both seasons (-3.2/-2.2 pp) but does not hold for NO c3 or main line; actual foul>=5 has almost no effect.
- Matchup/pace/DvP: main-line dvp_low under and low_pace under hold in both seasons, but alt-line DvP/pace contrasts flip sign or are null across seasons (+3.87 pp YES c2 in 2024-25 vs +0.79 in 2025-26; NO c3 +2.38 vs -1.20).
- Line movement vs closing consensus: not testable over full seasons (3% coverage, 0 rows in 2023-24); no significant effect where n>=50.
- Walk-forward fitted models: main and alt logits have positive edge vs devig/translated implied in both seasons (q<0.01) but negative ROI after fees in both seasons; not usable as profitable filters.
- Forward Dec 2026: only real-ticket NO miss0 survives BH, on n=105 and without confirmation in the broader all-Kalshi Dec sample; all other forward filters fail.

## 9. Six-line summary
1. Full historical seasons available are 2023-24, 2024-25, 2025-26 (73,943 props, 1,297 games); 2026-27 historical data has only 2 games on 2026-10-20, and the 2026-27 forward check uses 1,118 real tickets and 7,822 graded Kalshi legs from Dec 1-16 2026; earlier seasons are absent.
2. Walk-forward main-line filters show a stable under-side edge vs the vig-free close (always-under +1.53/+1.62 pp; b2b, bench, away, dvp_low, low_pace, prior_over_low, min_risk_high, rest_le1, p_pf36_low and blowout-rate subsets hold in both test seasons), but every filter has negative ROI after Kalshi fees (best-price ROI at most -2.13%).
3. Alt-line distance matters but is mostly priced: low-alt YES c>=3 and stat profiles YES assists/rebounds c>=3/4, YES threes c=3 and high-alt NO threes c>=3, assists c>=4, rebounds c>=4 hold in both test seasons at the translated-implied/90c benchmarks, while points alt legs never clear 90c at c<=4 YES or c<=6 NO.
4. The strongest repeatable alt filter is prior zero misses on the same alt line combined with adequate cushion (YES c2-4 and NO c2-4 hit 93-98%, positive vs implied for YES and vs 90c for NO/YES at c3-4, mostly q<0.05 both), while prior miss>15% and thin z<1 legs are traps in both seasons (73-78% hit, ROI@90c -12% to -20%).
5. Rest/B2B/3-in-4, home/away, pace and pregame blowout proxies do not separate alt-line outcomes consistently across both seasons; pregame foul risk and CV shift thin YES legs by 2-3 pp but do not create positive-edge absolute legs, and line-movement data cover only 3% of props (none in 2023-24).
6. Forward Dec 2026 actual-ask results are negative overall (real tickets +0.41 pp vs ask, ROI -0.91%; all Kalshi legs -1.27 pp vs ask, ROI -3.13%, q_roi<0.001); only real-ticket NO miss0 survives BH (n=105, +5.90 pp, ROI +5.32%, q_edge=0.01) and is not confirmed in the broader all-Kalshi sample (+1.03 pp, q=0.85).
