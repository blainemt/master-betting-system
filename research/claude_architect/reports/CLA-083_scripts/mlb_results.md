# CLA-083 MLB results (fork output, written 2026-12-26 19:47 PT)

All numbers below were computed with inline single-line `jq` on JSON and JSONL files. No SQLite, parquet or network source was opened. Standard errors marked "bucket" are binomial on the bucket count; rungs of one start (or one batter-game) are correlated, so the real error is larger. Errors marked "date-clustered" use the CLA-068 sandwich form on game date.

## 0. What could and could not be read

| Item | Status |
|---|---|
| Per-start strikeout counts | **Not readable.** `research/mlb_specialist/data/box_pit`, `box_bat`, `games`, `features`, `parks`, `weather`, `sc_agg` are empty folders on this box (the parquet tables are on Drive; see the manifest list in section 7). The cached Stats API schedules (`research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json`) carry line score runs, hits, errors and left on base per team, probable pitchers and a weather string; they carry no pitcher strikeouts, no decisions, no officials and no lineups. |
| Directive item 2 (pitcher strikeout walk-forward from a start table) | **Not computed.** No readable file holds strikeouts per start. |
| Player-game batter table | **Not readable.** Batter evidence is the specialist's saved calibration buckets (section 3) plus a team-hits table built here (section 4). |
| Specialist walk-forward results | Readable: `research/mlb_specialist/backtests/k_outs_results_raw_{full,v2nolu,v2}.json` (strikeouts; the `raw_v3` file holds outs only), `batter_results_{v1,proj}.json`, and the flattened `CLA-070_scripts/wf_buckets.jsonl`. |
| Team-hits logistic walk-forward (shape arm against context arm) | **Breakout region computed (section 4.2); floor region not computed.** The runner stopped the job at its background time cap after the breakout region had been written. `mlb_tg_oof.jsonl` ends in one cut-off line: read it with `head -n 27567`. It holds 27,563 of the 27,576 breakout rows (13 rows of the last test date are missing) and no floor rows. |

## 1. Feature sets in the specialist walk-forward

Setup (from `backtests/REPORT.md`): one row per start, LightGBM multiclass, raw probabilities, train 2019..T-1, test seasons 2024, 2025, 2026 separately (4,944 / 4,954 / 4,938 starts). All features use dates strictly before the game date.

| Set | Contents | Lineup | Park | Weather | Umpire |
|---|---|---|---|---|---|
| `full` (v1, 35 features) | shrunk career and season K per batter faced, last 3/5/10 starts, rest, last-start pitches, opponent team K rate, home, month, day/night, postseason | no | `park_kbf_rel` (prior seasons) | `wx_temp_f` | `ump_kbf_rel` |
| `v2nolu` (v1 + 52 minus lineup) | adds Statcast whiff, CSW, zone, chase, pitch-group mix, velocity level and trend, leash | no | same | adds `temp_eff`, `wind_out`, `wind_cross`, `roof`, `precip` | adds `ump_called_rel`, `ump_k_x_temp`, `ump_called_x_temp`, `ump_k_x_wind` |
| `v2` | `v2nolu` plus the confirmed opposing nine (K rate, whiff, xwOBA against the starter's hand weighted by slot, platoon count, rookies) | confirmed | same | same | same |
| batter `v1` (68 features) | per-PA rates, last-15 form, Statcast quality, platoon, confirmed slot and expected PA, opposing starter (K%, xwOBA, HR%, barrel%, hits allowed, expected batters faced), bullpen, closing total and win probability | confirmed | Savant index, 3-year window ending the previous season (`index_hits`, `index_hr`, `index_2b`, `index_runs`, `index_woba`) | `temp_eff`, `wind_out`, `wind_cross`, `roof`, `precip` | none |
| batter `proj` | same minus confirmed slot and closing line; projected slot and opening line; every batter who appeared | projected | same | same | none |

Exact definitions (read from `research/mlb_specialist/features/`):

- `ump_kbf_rel = ((ump_K + 2000 * lg_k_prev) / (ump_BF + 2000)) / lg_k_prev`, with `ump_K`, `ump_BF` cumulative over the plate umpire's earlier dates (`starter_features.py:76-80`).
- `park_kbf_rel = ((park_K + 5000 * lg_k_prev) / (park_BF + 5000)) / lg_k_prev`, prior seasons only (`starter_features.py:81-85`).
- `ump_called_rel` = called strikes over takes for the umpire as of the day before, shrunk with 3,000 league-rate takes, divided by the league rate (`starter_features_v2.py:80-85`).
- `temp_eff = 72 if roof else temperature (72 when missing)`; `ump_k_x_temp = ump_kbf_rel * (temp_eff - 72) / 10`; `ump_k_x_wind = ump_kbf_rel * wind_out` (`starter_features_v2.py:86-88`).

The files allow bundle-level differences only. Park, weather and umpire cannot be separated from the rest of their bundle with what is on disk.

## 2. Pitcher strikeouts

### 2.1 Brier by rung, season and feature set (source: `k_outs_results_raw_*.json`, `per_threshold`)

| Rung | Season | Base rate | League baseline | Pitcher baseline | `full` | `v2nolu` | `v2` |
|---|---|---:|---:|---:|---:|---:|---:|
| 5+ | 2024 | 0.5241 | 0.2495 | 0.2297 | 0.2186 | 0.2170 | 0.2132 |
| 5+ | 2025 | 0.5168 | 0.2497 | 0.2279 | 0.2184 | 0.2184 | 0.2160 |
| 5+ | 2026 | 0.4949 | 0.2505 | 0.2217 | 0.2126 | 0.2115 | 0.2096 |
| 6+ | 2024 | 0.3780 | 0.2352 | 0.2147 | 0.2052 | 0.2037 | 0.1998 |
| 6+ | 2025 | 0.3605 | 0.2307 | 0.2094 | 0.2011 | 0.1998 | 0.1981 |
| 6+ | 2026 | 0.3495 | 0.2278 | 0.2026 | 0.1955 | 0.1947 | 0.1931 |
| 7+ | 2024 | 0.2419 | 0.1834 | 0.1707 | 0.1644 | 0.1628 | 0.1608 |
| 7+ | 2025 | 0.2307 | 0.1777 | 0.1628 | 0.1573 | 0.1562 | 0.1552 |
| 7+ | 2026 | 0.2276 | 0.1761 | 0.1575 | 0.1531 | 0.1521 | 0.1506 |
| 8+ | 2024 | 0.1452 | 0.1242 | 0.1167 | 0.1129 | 0.1125 | 0.1114 |
| 8+ | 2025 | 0.1437 | 0.1231 | 0.1136 | 0.1110 | 0.1101 | 0.1092 |
| 8+ | 2026 | 0.1320 | 0.1149 | 0.1058 | 0.1024 | 0.1012 | 0.1009 |
| 9+ | 2024 | 0.0779 | 0.0719 | 0.0690 | 0.0670 | 0.0672 | 0.0666 |
| 9+ | 2025 | 0.0781 | 0.0721 | 0.0680 | 0.0674 | 0.0673 | 0.0666 |
| 9+ | 2026 | 0.0800 | 0.0736 | 0.0690 | 0.0679 | 0.0674 | 0.0673 |
| 10+ | 2024 | 0.0378 | 0.0365 | 0.0362 | 0.0353 | 0.0354 | 0.0351 |
| 10+ | 2025 | 0.0404 | 0.0388 | 0.0374 | 0.0371 | 0.0371 | 0.0367 |
| 10+ | 2026 | 0.0387 | 0.0372 | 0.0356 | 0.0351 | 0.0351 | 0.0349 |

Reading: the model beats both baselines at every rung and season. The Statcast plus umpire-weather bundle (`full` to `v2nolu`) moves 8+ Brier by -0.0004, -0.0009, -0.0012; the confirmed lineup (`v2nolu` to `v2`) by -0.0011, -0.0009, -0.0003. At 9+ and 10+ every step is 0.0008 or smaller. The files hold no paired per-start differences, so no standard error is available for these steps.

Against Kalshi 2026 (quoted from `REPORT.md`, phase 3): strikeout model minus mid Brier +0.0019 (SE 0.0012, n 2,462) at first pitch and +0.0007 (SE 0.0013, n 2,392) at 3-6 hours; the blend never beat the mid. Kalshi YES ask against hit rate: 0.07 to 0.08, 0.18 to 0.16, 0.39 to 0.42, 0.60 to 0.58, 0.81 to 0.79, 0.93 to 0.92.

### 2.2 Low-probability YES buckets, rungs 5+ (source: `CLA-070_scripts/wf_buckets.jsonl`, folded buckets unfolded to YES probability)

All rungs 5-10 with predicted YES under 0.25:

| Set | Season | n rung-starts | Predicted YES | Observed YES | Gap (pp) | Bucket SE (pp) |
|---|---|---:|---:|---:|---:|---:|
| `full` | 2024 | 18,462 | 8.53% | 9.24% | +0.71 | 0.21 |
| `full` | 2025 | 18,612 | 8.55% | 9.14% | +0.59 | 0.21 |
| `full` | 2026 | 19,354 | 8.91% | 8.65% | -0.26 | 0.20 |
| `v2nolu` | 2024 | 18,654 | 8.41% | 9.27% | +0.86 | 0.21 |
| `v2nolu` | 2025 | 18,627 | 8.49% | 9.01% | +0.52 | 0.21 |
| `v2nolu` | 2026 | 19,321 | 8.89% | 8.45% | -0.44 | 0.20 |
| `v2` | 2024 | 18,464 | 8.39% | 8.86% | +0.47 | 0.21 |
| `v2` | 2025 | 18,527 | 8.41% | 8.83% | +0.42 | 0.21 |
| `v2` | 2026 | 19,431 | 8.77% | 8.46% | -0.31 | 0.20 |

By rung and YES band, `v2`, three seasons pooled:

| Rung | 0-5%: n, pred, obs | 5-10%: n, pred, obs | 10-15%: n, pred, obs | 15-20%: n, pred, obs | 20-25%: n, pred, obs |
|---|---|---|---|---|---|
| 7+ | 913, 3.07, 1.86 | 2,097, 7.59, 8.54 | 2,265, 12.46, 11.08 | 2,021, 17.46, 17.91 | 1,756, 22.45, 23.01 |
| 8+ | 3,661, 3.05, 3.20 | 3,744, 7.34, 7.35 | 2,365, 12.35, 12.18 | 1,621, 17.28, 19.74 | 1,119, 22.37, 21.81 |
| 9+ | 7,821, 2.34, 2.52 | 3,145, 7.17, 8.30 | 1,627, 12.28, 13.28 | 941, 17.26, 15.31 | 582, 22.29, 23.02 |
| 10+ | 11,782, 1.70, 2.00 | 1,824, 7.00, 8.06 | 656, 12.20, 13.72 | 311, 17.31, 15.11 | 148, 22.49, 21.62 |

The one pattern that repeats in all three feature sets is the 5-10% band at 9+: observed 7.97% (`full`, gap +0.82, SE 0.46), 8.45% (`v2nolu`, +1.32, SE 0.47), 8.30% (`v2`, +1.13, SE 0.49). The 0-5% band at 10+ runs +0.30 to +0.44 (SE 0.13-0.14). Breakouts happen slightly more often than the model says in its lowest bands in 2024-2025; 2026 has the opposite sign.

### 2.3 NO-ceiling buckets (predicted YES under 0.10), three seasons pooled

| Set | Rung | n | Predicted NO | Observed NO | Gap (pp) | Bucket SE (pp) |
|---|---|---:|---:|---:|---:|---:|
| `full` | 7+ | 2,931 | 93.80% | 92.90% | -0.90 | 0.47 |
| `full` | 8+ | 7,118 | 94.69% | 94.49% | -0.20 | 0.27 |
| `full` | 9+ | 10,909 | 96.09% | 95.76% | -0.33 | 0.19 |
| `full` | 10+ | 13,630 | 97.44% | 97.07% | -0.37 | 0.14 |
| `v2nolu` | 7+ | 2,839 | 93.77% | 93.38% | -0.39 | 0.47 |
| `v2nolu` | 8+ | 7,312 | 94.64% | 94.41% | -0.23 | 0.27 |
| `v2nolu` | 9+ | 11,138 | 96.14% | 95.58% | -0.56 | 0.19 |
| `v2nolu` | 10+ | 13,726 | 97.50% | 97.04% | -0.46 | 0.14 |
| `v2` | 7+ | 3,010 | 93.78% | 93.49% | -0.29 | 0.45 |
| `v2` | 8+ | 7,405 | 94.78% | 94.71% | -0.07 | 0.26 |
| `v2` | 9+ | 10,966 | 96.28% | 95.82% | -0.46 | 0.19 |
| `v2` | 10+ | 13,606 | 97.59% | 97.19% | -0.40 | 0.14 |

By season, rungs 8-10 pooled, gap in pp: `full` -0.40, -0.50, -0.05; `v2nolu` -0.63, -0.57, -0.12; `v2` -0.52, -0.38, -0.14 (n about 10,500 to 10,800 per cell, bucket SE 0.18-0.19). CLA-070's lock-zone file (`r_lockzone_clean.jsonl`, rungs 7-10 at 90%+): `full` 34,588 legs, predicted 96.14%, hit 95.77%; `v2` 34,987, 96.26%, 95.92%; `v2nolu` 35,015, 96.17%, 95.73%; its cluster-adjusted SE is 0.21-0.22 pp. The NO-ceiling is over-stated by about 0.3 to 0.5 points at 9+ and 10+. No split by lineup-known or hook-risk context exists in the readable files beyond the `v2` against `v2nolu` rows above.

### 2.4 Floor buckets (predicted YES 0.85+)

`v2`, three seasons pooled (n, predicted, observed, gap pp, bucket SE pp):

| Rung | 85-90 | 90-95 | 95-100 |
|---|---|---|---|
| 2+ | 1,974, 87.92, 88.45, +0.53, 0.72 | 4,746, 92.82, 92.69, -0.13, 0.38 | 6,481, 97.17, 96.83, -0.34, 0.22 |
| 3+ | 2,878, 87.57, 87.56, -0.01, 0.62 | 3,077, 92.48, 91.48, -1.00, 0.50 | 1,432, 96.43, 96.16, -0.27, 0.51 |
| 4+ | 1,526, 87.46, 87.22, -0.24, 0.85 | 965, 92.20, 93.06, +0.86, 0.82 | 141, 95.79, 97.16, +1.37, 1.40 |
| 5+ | 277, 87.17, 88.45, +1.28, 1.92 | 128, 92.32, 91.41, -0.91, 2.48 | 115, 96.63, 99.13, +2.50, 0.87 |

Rungs 2-4 at 0.85+ by season, predicted to observed: `full` 92.74 to 92.60, 92.56 to 92.48, 92.61 to 92.80; `v2nolu` 92.75 to 92.62, 92.57 to 92.38, 92.69 to 92.83; `v2` 92.91 to 92.68, 92.66 to 92.26, 92.78 to 92.82 (n 7,287 to 7,870 per cell, bucket SE about 0.30). Floors are calibrated to within half a point. The 3+ rung in the 90-95 band is the one soft spot (-1.0 pp in `v2` and `v2nolu`, -0.28 in `full`).

## 3. Batters: hits and total bases (source: `batter_results_v1.json`, `batter_results_proj.json`)

About 44,500 starting-batter games per season in `v1` (133,000 rows pooled) and 51,000-52,000 in `proj` (155,000 pooled).

### 3.1 Brier by rung and season (2024 / 2025 / 2026)

| Set | Leg | Base rate | Model | Slot baseline | Batter Poisson baseline |
|---|---|---|---|---|---|
| `v1` | hits 2+ | 0.2162 / 0.2190 / 0.2143 | 0.1667 / 0.1679 / 0.1654 | 0.1680 / 0.1696 / 0.1670 | 0.1676 / 0.1691 / 0.1666 |
| `v1` | hits 3+ | 0.0454 / 0.0483 / 0.0458 | 0.0430 / 0.0456 / 0.0434 | 0.0432 / 0.0458 / 0.0436 | 0.0437 / 0.0462 / 0.0441 |
| `v1` | TB 2+ | 0.3527 / 0.3556 / 0.3491 | 0.2244 / 0.2251 / 0.2234 | 0.2260 / 0.2270 / 0.2251 | 0.2361 / 0.2370 / 0.2355 |
| `v1` | TB 3+ | 0.2034 / 0.2071 / 0.2034 | 0.1593 / 0.1612 / 0.1594 | 0.1606 / 0.1626 / 0.1607 | 0.1603 / 0.1622 / 0.1604 |
| `v1` | TB 4+ | 0.1432 / 0.1462 / 0.1423 | 0.1205 / 0.1225 / 0.1198 | 0.1219 / 0.1237 / 0.1211 | 0.1258 / 0.1278 / 0.1252 |
| `v1` | TB 5+ | 0.0688 / 0.0706 / 0.0672 | 0.0632 / 0.0648 / 0.0620 | 0.0637 / 0.0652 / 0.0624 | 0.0655 / 0.0672 / 0.0642 |
| `proj` | hits 2+ | 0.1888 / 0.1910 / 0.1843 | 0.1486 / 0.1494 / 0.1456 | 0.1512 / 0.1522 / 0.1482 | 0.1526 / 0.1535 / 0.1499 |
| `proj` | hits 3+ | 0.0394 / 0.0418 / 0.0390 | 0.0374 / 0.0397 / 0.0371 | 0.0376 / 0.0398 / 0.0373 | 0.0384 / 0.0405 / 0.0380 |
| `proj` | TB 2+ | 0.3148 / 0.3156 / 0.3079 | 0.2080 / 0.2075 / 0.2049 | 0.2122 / 0.2117 / 0.2092 | 0.2290 / 0.2286 / 0.2268 |
| `proj` | TB 3+ | 0.1799 / 0.1827 / 0.1782 | 0.1434 / 0.1448 / 0.1423 | 0.1457 / 0.1469 / 0.1446 | 0.1455 / 0.1467 / 0.1444 |
| `proj` | TB 4+ | 0.1270 / 0.1292 / 0.1253 | 0.1081 / 0.1094 / 0.1068 | 0.1099 / 0.1110 / 0.1084 | 0.1120 / 0.1135 / 0.1109 |
| `proj` | TB 5+ | 0.0598 / 0.0614 / 0.0577 | 0.0552 / 0.0567 / 0.0536 | 0.0559 / 0.0572 / 0.0540 | 0.0570 / 0.0585 / 0.0552 |

The model beats the slot baseline in every cell by 0.0002 to 0.0042. At the right-tail rungs (hits 3+, TB 5+) the gain is 0.0002 to 0.0007.

### 3.2 Calibration by decile of the YES probability, three seasons pooled

`v1` (confirmed lineup, closing line); n, predicted, observed, gap pp (bucket SE pp):

| Leg | 0-10 | 10-20 | 20-30 | 30-40 | 40-50 |
|---|---|---|---|---|---|
| hits 2+ | 1,398, 8.14, 9.80, +1.66 (0.80) | 49,501, 16.36, 16.17, -0.19 (0.17) | 69,252, 24.42, 23.93, -0.49 (0.16) | 12,827, 32.85, 31.06, -1.79 (0.41) | 487, 42.05, 40.25, -1.80 (2.22) |
| hits 3+ | 129,829, 4.53, 4.52, -0.01 (0.06) | 3,630, 11.66, 9.53, -2.13 (0.49) | none | none | none |
| TB 2+ | none | 1,367, 17.29, 18.51, +1.22 (1.05) | 24,907, 26.66, 26.55, -0.11 (0.28) | 68,636, 35.21, 34.54, -0.67 (0.18) | 35,465, 43.56, 42.08, -1.48 (0.26) |
| TB 3+ | 3,048, 8.37, 9.55, +1.18 (0.53) | 57,227, 16.16, 15.89, -0.27 (0.15) | 63,460, 24.08, 23.57, -0.51 (0.17) | 9,376, 32.97, 30.29, -2.68 (0.47) | 357, 42.11, 36.70, -5.41 (2.55) |
| TB 4+ | 25,117, 7.79, 7.98, +0.19 (0.17) | 86,507, 14.70, 14.28, -0.42 (0.12) | 20,635, 23.11, 21.87, -1.24 (0.29) | 1,205, 32.40, 27.39, -5.01 (1.28) | none |
| TB 5+ | 108,970, 6.00, 5.90, -0.10 (0.07) | 24,175, 12.39, 11.20, -1.19 (0.20) | 324, 21.76, 17.90, -3.86 (2.13) | none | none |

`proj` shows the same shape: hits 2+ 30-40 band 32.87 to 30.68 (n 10,737, -2.19, SE 0.45); hits 3+ 10-20 band 11.59 to 9.81 (n 2,967); TB 3+ 30-40 band 32.91 to 30.28 (n 8,600, -2.63, SE 0.50); TB 4+ 30-40 band 32.57 to 28.11 (n 1,085, -4.46, SE 1.36); TB 5+ 10-20 band 12.42 to 10.96 (n 21,917, -1.46, SE 0.21) and 20-30 band 21.87 to 14.28 (n 364, -7.59, SE 1.83).

Reading: **the batter model's top band at every right-tail rung is over-confident.** When it says a breakout is most likely, the breakout arrives 1.2 to 7.6 points less often than predicted. A batter breakout flag built from this model's upper band must be shrunk before use; the size of the shrink grows with the rung.

### 3.3 Batter floors and NO-ceilings

- **Hits 1+ floor:** no bucket reaches 0.85 in either set (`r_batter_baseline.jsonl` `n90` = 0 for every batter leg). The best band, 70-80%, is over-confident: `v1` 72.57 predicted, 70.29 observed (n 14,923, -2.28, SE 0.37); `proj` 72.60 to 70.43 (n 10,448). The 80-100 band has 124 rows in `v1` (81.17 to 83.07). A batter YES floor at the 87%+ level does not exist in this model.
- **NO-ceilings** (`r_batter_no_legs.jsonl`, predicted YES under 0.10, pooled; predicted NO, observed NO, gap pp, SE pp):

| Set | Leg | n | Predicted NO | Observed NO | Gap | SE |
|---|---|---:|---:|---:|---:|---:|
| `proj` | hits 2+ NO | 16,741 | 92.65% | 93.14% | +0.49 | 0.20 |
| `proj` | hits 3+ NO | 152,442 | 96.03% | 96.11% | +0.08 | 0.05 |
| `proj` | TB 3+ NO | 17,858 | 92.52% | 92.66% | +0.14 | 0.20 |
| `proj` | TB 4+ NO | 50,613 | 93.02% | 93.03% | +0.01 | 0.11 |
| `proj` | TB 5+ NO | 133,130 | 94.78% | 94.88% | +0.10 | 0.06 |
| `v1` | hits 2+ NO | 1,398 | 91.86% | 90.20% | -1.66 | 0.80 |
| `v1` | hits 3+ NO | 129,829 | 95.47% | 95.48% | +0.01 | 0.06 |
| `v1` | TB 3+ NO | 3,048 | 91.63% | 90.45% | -1.18 | 0.53 |
| `v1` | TB 4+ NO | 25,117 | 92.21% | 92.02% | -0.19 | 0.17 |
| `v1` | TB 5+ NO | 108,970 | 94.00% | 94.10% | +0.10 | 0.07 |

Hits 3+ NO, TB 4+ NO and TB 5+ NO are calibrated to 0.2 points on large samples. The low rungs (hits 2+ NO, TB 3+ NO) miss by more than a point when restricted to confirmed starters.

### 3.4 What drives the batter model (2026 gain shares, `top_features_2026`)

Hits: `exp_pa` 0.262, `l15_pa_pg` 0.148, `r_hits_c` 0.089, `team_implied` 0.071, `sp_k` 0.064, `p_team` 0.058, `slot` 0.055, `sp_hits` 0.055. Total bases: `exp_pa` 0.175, `l15_pa_pg` 0.117, `team_implied` 0.086, `r_homeRuns_s` 0.078, `sp_hits` 0.071, `sp_k` 0.071, `hr_h` 0.070. No park, weather or umpire feature is in the top twelve of either list. Plate appearances, the market total and the opposing starter carry the model.

## 4. Team hits by park, weather and opposing starter (built here)

Files: `mlb_games_hits.jsonl` (7,303 regular-season rows 2023-2025 from the cached schedules; 7,289 unique games) and `mlb_tg.jsonl` (9,118 team-games of 2024-2025 with at least 10 earlier same-season games). This is a team-level stand-in for batter hits; it is not a player backtest.

Strictly prior features:

- `th` = the team's mean hits over its previous 30 games of the season on earlier dates (minimum 10).
- `sp` = mean hits by the batting side in the opposing probable starter's previous 10 probable starts on earlier dates, any season (minimum 5). It includes hits off the bullpen.
- `pf` = previous season, the home club's (hits per game by both sides at home) over (hits per game by both sides on the road); null when the venue differs from the club's modal venue of the previous season.
- `T` = box-score temperature, `wo` = wind speed signed positive for "Out", negative for "In", zero otherwise and under a roof.

The temperature and wind are the values recorded for the game, not a forecast; a live build needs forecast-vintage weather.

Rates with date-clustered SE (in pp):

| Cell | n | Mean `th` | Mean hits | 12+ hits | SE | 14+ hits | SE | 5+ hits (floor) | SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 9,118 | 8.24 | 8.24 | 15.83% | 0.40 | 7.16% | 0.29 | 87.46% | 0.37 |
| Roof | 1,518 | 8.32 | 8.22 | 15.81% | 0.95 | 6.85% | 0.63 | 86.43% | 0.93 |
| T under 55 | 292 | 7.87 | 7.70 | 10.62% | 1.96 | 3.08% | 1.24 | 85.62% | 2.20 |
| T 55-64 | 988 | 8.08 | 8.01 | 12.65% | 1.02 | 5.67% | 0.71 | 87.15% | 1.14 |
| T 65-74 | 2,183 | 8.24 | 8.12 | 14.84% | 0.79 | 7.01% | 0.58 | 86.99% | 0.75 |
| T 75-84 | 2,889 | 8.26 | 8.30 | 16.82% | 0.74 | 7.41% | 0.46 | 87.57% | 0.62 |
| T 85-91 | 1,036 | 8.28 | 8.47 | 18.15% | 1.28 | 8.11% | 0.89 | 89.29% | 1.03 |
| T 92+ | 212 | 8.47 | 9.60 | 23.11% | 2.83 | 15.57% | 2.36 | 93.40% | 1.32 |
| Wind in 10+ | 387 | 8.14 | 7.97 | 14.21% | 1.74 | 5.43% | 1.18 | 84.75% | 1.91 |
| Wind in 1-9 | 1,430 | 8.23 | 8.26 | 15.03% | 1.09 | 7.48% | 0.75 | 87.34% | 0.88 |
| Cross or calm | 2,727 | 8.25 | 8.22 | 16.39% | 0.72 | 7.37% | 0.52 | 87.35% | 0.67 |
| Wind out 1-9 | 2,049 | 8.24 | 8.23 | 15.18% | 0.82 | 6.93% | 0.56 | 88.29% | 0.75 |
| Wind out 10-14 | 752 | 8.19 | 8.46 | 18.22% | 1.41 | 8.51% | 1.00 | 88.83% | 1.17 |
| Wind out 15+ | 255 | 8.03 | 8.34 | 14.90% | 2.15 | 5.49% | 1.45 | 89.02% | 1.77 |
| Park factor under 0.95 | 1,947 | 8.23 | 7.79 | 11.25% | 0.71 | 5.14% | 0.49 | 85.16% | 0.85 |
| Park factor 0.95-1.00 | 2,423 | 8.29 | 8.22 | 15.77% | 0.71 | 6.85% | 0.49 | 87.49% | 0.68 |
| Park factor 1.00-1.05 | 2,295 | 8.17 | 8.29 | 16.99% | 0.80 | 7.71% | 0.58 | 87.89% | 0.75 |
| Park factor 1.05-1.10 | 1,221 | 8.18 | 8.25 | 16.13% | 1.13 | 7.45% | 0.80 | 86.73% | 0.99 |
| Park factor 1.10+ | 912 | 8.34 | 8.96 | 21.82% | 1.43 | 9.98% | 1.01 | 90.79% | 1.00 |
| Park factor null | 320 | 8.34 | 8.78 | 17.50% | 1.93 | 8.75% | 1.48 | 91.56% | 1.43 |
| Starter prior under 7.0 | 1,287 | 8.27 | 7.74 | 12.67% | 0.96 | 5.28% | 0.63 | 83.53% | 1.07 |
| Starter prior 7.0-7.8 | 1,842 | 8.24 | 8.01 | 13.03% | 0.74 | 5.48% | 0.54 | 87.13% | 0.81 |
| Starter prior 7.8-8.6 | 2,092 | 8.25 | 8.23 | 15.25% | 0.84 | 7.22% | 0.56 | 87.43% | 0.78 |
| Starter prior 8.6-9.4 | 1,628 | 8.22 | 8.40 | 17.32% | 0.95 | 7.74% | 0.67 | 88.39% | 0.81 |
| Starter prior 9.4-10.2 | 805 | 8.24 | 8.49 | 18.88% | 1.45 | 9.19% | 1.03 | 88.94% | 1.07 |
| Starter prior 10.2+ | 565 | 8.22 | 9.11 | 24.25% | 1.81 | 12.57% | 1.35 | 91.33% | 1.16 |
| Starter under 5 prior starts | 899 | 8.23 | 8.41 | 16.69% | 1.17 | 6.90% | 0.85 | 88.43% | 1.02 |
| Team form under 7.5 | 1,395 | 7.09 | 8.00 | 13.48% | 0.85 | 6.02% | 0.63 | 85.88% | 0.92 |
| Team form 7.5-8.2 | 2,925 | 7.86 | 8.12 | 15.69% | 0.71 | 6.77% | 0.50 | 87.18% | 0.62 |
| Team form 8.2-8.9 | 3,130 | 8.52 | 8.34 | 15.88% | 0.69 | 7.60% | 0.47 | 87.44% | 0.60 |
| Team form 8.9-9.6 | 1,298 | 9.16 | 8.40 | 17.33% | 1.06 | 7.32% | 0.70 | 88.67% | 0.93 |
| Team form 9.6+ | 370 | 9.98 | 8.69 | 20.00% | 2.20 | 10.27% | 1.59 | 91.62% | 1.45 |
| Home | 4,557 | 8.24 | 8.09 | 13.96% | 0.52 | 5.95% | 0.36 | 87.40% | 0.51 |
| Away | 4,561 | 8.24 | 8.40 | 17.69% | 0.58 | 8.38% | 0.42 | 87.52% | 0.50 |
| 2024 | 4,558 | 8.21 | 8.20 | 15.71% | 0.54 | 7.11% | 0.41 | 87.01% | 0.52 |
| 2025 | 4,560 | 8.27 | 8.29 | 15.94% | 0.58 | 7.21% | 0.40 | 87.92% | 0.52 |

Reading (single-factor cell rates; no model control; bands fixed before looking):

- **Opposing starter** is the widest lever: 12+ hits runs 12.7% against the stingiest starters and 24.3% against the most hittable (difference 11.6 pp, about 5.6 combined SE), with a monotone path across six bands and flat team form across them.
- **Park**: 11.3% in the lowest prior-season band against 21.8% in the top band (10.6 pp, about 6.6 combined SE). The middle three bands are flat (15.8 to 17.0%), so the signal lives in the two extremes.
- **Temperature**: monotone from 10.6% under 55°F to 23.1% at 92°F and above; 14+ hits goes from 3.1% to 15.6%. The 92+ cell has 212 team-games.
- **Wind** is not monotone: out 10-14 mph 18.2%, out 15+ mph 14.9% (n 255). No wind flag is supported at the team-hits level.
- **Away teams** reach 12+ more often than home teams (17.7% against 14.0%) because a leading home side does not bat in the ninth. Batter rungs inherit this through plate appearances.
- **Floors**: 5+ team hits moves only from 83.5% to 91.3% across the starter bands and 85.2% to 90.8% across park bands. Context moves the right tail about twice as much, in relative terms, as it moves the floor.

### 4.2 Walk-forward on the team-hits right tail (rungs 11+, 12+, 13+, 14+)

Four expanding folds, test blocks 2024-07-01 to season end, 2025 to May 31, June-July 2025, August 2025 on; each trained on every earlier row (8,896 / 18,232 / 23,984 / 30,112 rung rows). Arms: `pb` training base rate; `p0` shape on `z = (k - 0.5 - th) / sqrt(th)` and `z^2` (ridge 0.5); `p1` shape plus six context terms (ridge 2). 27,563 out-of-fold rung rows, 3,450 games, 261 dates, base rate 14.56%. Standard errors are clustered on date.

| Arm | Brier (SE) | Log loss (SE) |
|---|---:|---:|
| `pb` base rate | 0.1245 (0.0027) | 0.4156 (0.0068) |
| `p0` shape (team form only) | 0.1216 (0.0026) | 0.4041 (0.0067) |
| `p1` shape + starter, park, temperature, wind, roof, home | 0.1199 (0.0025) | 0.3979 (0.0065) |

Paired differences: `p1 - p0` Brier -0.0018 (SE 0.0004), log loss -0.0062 (SE 0.0013); `p0 - pb` Brier -0.0029 (SE 0.0003). By rung, `p1 - p0` Brier: 11+ -0.0034 (0.0006, base 23.54%), 12+ -0.0020 (0.0005, base 16.25%), 13+ -0.0012 (0.0004, base 11.03%), 14+ -0.0005 (0.0003, base 7.42%); n 6,891 per rung (6,890 at 14+).

Calibration of `p1` (band, n, predicted, observed): 0-5% 1,244, 3.83, 4.98; 5-10% 6,654, 7.78, 8.04; 10-15% 8,135, 12.43, 12.51; 15-20% 5,998, 17.32, 16.81; 20-25% 3,255, 22.19, 22.43; 25-30% 1,468, 27.09, 26.29; 30%+ 809, 34.42, 33.87.

Fold-4 context weights (per unit of the scaled feature): starter `(sp - 8.2) / 1.2` +0.184, park `10 * ln(pf)` +0.226, temperature `(temp_eff - 72) / 10` +0.135, wind out `wo / 10` +0.120, roof +0.070, home -0.318. The starter, park, temperature, wind and home signs are the same in all four folds; the roof weight fell from +0.251 to +0.070.

Flag cells on the out-of-fold rows (rungs pooled). "Left by shape" is observed minus `p0`; "left by context" is observed minus `p1`:

| Flag | n rung rows | Observed | Mean `p0` | Mean `p1` | Left by shape, pp (SE) | Left by context, pp (SE) |
|---|---:|---:|---:|---:|---:|---:|
| WEAK_SP (starter prior 9.4+) | 4,308 | 20.22% | 14.18% | 18.55% | +6.04 (1.06) | +1.67 (1.08) |
| Starter prior 8.6-9.4 | 4,948 | 15.18% | 14.21% | 15.57% | +0.97 (0.86) | -0.39 (0.85) |
| Starter prior under 7.0 | 3,856 | 11.28% | 14.41% | 11.45% | -3.13 (0.91) | -0.17 (0.90) |
| HIT_PARK (park factor 1.10+) | 2,708 | 19.53% | 14.49% | 20.63% | +5.05 (1.39) | -1.10 (1.38) |
| Park factor 1.05-1.10 | 4,084 | 15.08% | 13.99% | 16.75% | +1.10 (1.03) | -1.67 (1.02) |
| Park factor under 0.95 | 5,996 | 10.51% | 14.34% | 10.95% | -3.83 (0.66) | -0.44 (0.65) |
| HOT (outdoor, 85°F+) | 4,195 | 17.40% | 14.44% | 18.19% | +2.96 (1.09) | -0.79 (1.08) |
| Outdoor 75-84°F | 9,432 | 15.08% | 14.29% | 15.09% | +0.78 (0.67) | -0.01 (0.67) |
| COLD (outdoor, under 60°F) | 1,320 | 9.77% | 12.59% | 8.58% | -2.82 (1.43) | +1.19 (1.38) |
| WIND_OUT (10+ mph out) | 2,676 | 16.44% | 13.84% | 15.14% | +2.60 (1.10) | +1.30 (1.11) |
| Away | 13,780 | 16.32% | 14.24% | 16.65% | +2.08 (0.52) | -0.33 (0.52) |
| WEAK_SP and park factor 1.05+ | 1,404 | 24.43% | 14.38% | 23.59% | +10.05 (1.99) | +0.84 (1.98) |

Reading: the weak-starter, hitter-park and heat flags each mark a right tail that team form alone under-states by 3 to 6 points, and by 10 points when a weak starter meets a hitter park. Once the six context terms are in the model, every flag residual is inside two standard errors, so the flags add nothing on top of the context arm; they are a readable summary of it. The band next to each cut (starter 8.6-9.4, park 1.05-1.10, 75-84°F) shows about +1 point, so the effect sits in the extremes. This is a team-level result without the market total as a control; the specialist batter model already holds the closing total, the opposing starter and a park index, so these numbers are an upper bound on what the flags could add there.

### 4.3 Context against the market

These cells are correlated with each other (hot parks, weak starters), and the closing total already carries most of the weather effect: CLA-032 section 3.2 measured +0.34 runs per 10°F and +0.28 runs per 10 mph out within park, with the closing line moving +0.23 and +0.20.

## 5. Umpire

- `CLA-070_scripts/r_umpire.json` (one day, 15 games): 2,267 takes, 723 called strikes; 769 takes (33.9%) within 3 inches of a zone edge, 314 of them called (40.8%); 411 well inside, 405 called (98.5%); 1,087 well outside, 4 called (0.4%). Two thirds of the all-takes denominator used by `ump_called_rel` carries no umpire information (CLA-070 report lines 184-186).
- Statcast's `umpire` column is empty in all 4,424 sample rows. The specialist takes `hp_ump_id` from its games table, which the manifest describes as "probables, final lineups, umpires, weather text, line score". That is the umpire who worked the game. **No file records when the assignment became public**, and the readable schedule files have no officials block. Whether the umpire is known before first pitch is not established by the data on this box.
- No readable file isolates the umpire effect on strikeouts. It sits inside the `full` bundle (`ump_kbf_rel`) and the `v2nolu` bundle (`ump_called_rel` and interactions). CLA-070 found the `v2nolu` bundle changed 90%+ leg accuracy by nothing measurable (floor misses 5.43% to 5.63%, ceiling misses 4.23% to 4.27%).

## 6. Caveats

- Strikeout buckets in `wf_buckets.jsonl` are folded onto the favoured side; section 2 unfolds them. A YES band of 0-5% is the NO side's 95-100 band.
- Bucket rows are rungs of the same start or batter-game. Bucket SEs understate the error; CLA-070's cluster adjustment roughly doubles them for strikeouts.
- The local MLB line cache has in-game prices in about 3% of games (CLA-046). Nothing here uses it.
- The 2026 strikeout gaps have the opposite sign from 2024-2025 in the low bands. One season's sign flip is inside the noise once clustering is allowed for.
- Section 4 is team-level, unconditioned on the market total, and uses realised game-time weather.
- Not computed: any pitcher walk-forward from start-level data, any player-level batter table, the floor region of the team-hits walk-forward, any umpire effect, any price comparison beyond the quotes from `REPORT.md`.

## 7. Tables a Python run needs (from `git show HEAD:research/mlb_specialist/data/MANIFEST.md`)

`data/box_pit/2018..2026.parquet` (pitcher box lines: pitches, batters faced, outs, strikeouts, appearance order; about 21,000 rows a season), `data/box_bat/2018..2026.parquet` (batter box lines; about 51,000 to 55,000 rows a season), `data/games/2018..2026.parquet` (probables, final lineups, umpires, weather text, line score), `data/features/starters.parquet` and `starters_v2.parquet` (41,412 rows), `data/features/batters.parquet` (372,247 rows), `data/features/k_outs_oos_preds_raw_{full,v2}.parquet` (29,672 rows), `data/features/batter_oos_preds_v1.parquet` (533,876 rows), `data/kalshi/KXMLB{KS,HIT,TB}_settled.parquet` and `candles_*.jsonl`, plus `data/parks` and `data/weather`. With the out-of-sample prediction parquets, the breakout and floor regions and each flag can be scored per start and per batter-game with date clustering in one pass.

## 8. Programs

Run from the repo root; `S=research/claude_architect/reports/CLA-083_scripts`.

1. Game extract (`mlb_games_hits.jsonl`):

```
cat research/freebuff_runs/fbq530_work/raw/sched_2023.json research/freebuff_runs/fbq530_work/raw/sched_2024.json research/freebuff_runs/fbq530_work/raw/sched_2025.json | jq -c '.dates[].games[] | select(.gameType == "R" and (.status.detailedState == "Final" or .status.detailedState == "Completed Early") and .teams.home.score != null and .linescore.teams.home.hits != null) | {pk: .gamePk, y: (.season | tonumber), d: .officialDate, t: .gameDate, gn: .gameNumber, dn: .dayNight, v: .venue.id, hid: .teams.home.team.id, aid: .teams.away.team.id, hp: (.teams.home.probablePitcher.id // null), ap: (.teams.away.probablePitcher.id // null), hs: .teams.home.score, as: .teams.away.score, hh: .linescore.teams.home.hits, ah: .linescore.teams.away.hits, inn: (.linescore.innings | length), cond: (.weather.condition // null), temp: (.weather.temp // null), wind: (.weather.wind // null)}' > $S/mlb_games_hits.jsonl
```

2. Team-game features (`mlb_tg.jsonl`):

```
jq -s -c 'def mean: if length == 0 then null else (add / length) end; (unique_by(.pk) | sort_by(.d, .t)) as $G | ($G | group_by([.y, .hid]) | map({key: "\(.[0].y)|\(.[0].hid)", value: {hn: length, hh: (map(.hh + .ah) | add), v: (group_by(.v) | max_by(length) | .[0].v)}}) | from_entries) as $HM | ($G | group_by([.y, .aid]) | map({key: "\(.[0].y)|\(.[0].aid)", value: {rn: length, rh: (map(.hh + .ah) | add)}}) | from_entries) as $RD | [$G[] | (if .cond == "Dome" or .cond == "Roof Closed" then 1 else 0 end) as $roof | (if .temp == null then null else (.temp | tonumber) end) as $T | (if .wind == null then 0 else ((.wind | capture("^(?<s>[0-9]+) mph") | .s | tonumber) // 0) end) as $ws | (if .wind == null then "" else (.wind | sub("^[0-9]+ mph,? *"; "")) end) as $wd | (if $roof == 1 then 0 elif ($wd | startswith("Out")) then $ws elif ($wd | startswith("In")) then (0 - $ws) else 0 end) as $wo | ($HM["\(.y - 1)|\(.hid)"]) as $h | ($RD["\(.y - 1)|\(.hid)"]) as $r | (if $h == null or $r == null or $h.v != .v then null else (($h.hh / $h.hn) / ($r.rh / $r.rn)) end) as $pf | {pk, y, d, t, v, roof: $roof, T: $T, wo: $wo, pf: $pf} as $b | ($b + {tm: .hid, opp: .aid, home: 1, H: .hh, osp: .ap}), ($b + {tm: .aid, opp: .hid, home: 0, H: .ah, osp: .hp})] as $R | ($R | group_by([.y, .tm]) | map(sort_by(.d, .t) | . as $a | range(0; length) as $i | $a[$i] as $c | ($a[0:$i] | map(select(.d < $c.d)) | .[-30:]) as $w | {key: "\($c.pk)|\($c.tm)", value: (if ($w | length) < 10 then null else ($w | map(.H) | mean) end)}) | from_entries) as $TH | ($R | map(select(.osp != null)) | group_by(.osp) | map(sort_by(.d, .t) | . as $a | range(0; length) as $i | $a[$i] as $c | ($a[0:$i] | map(select(.d < $c.d)) | .[-10:]) as $w | {key: "\($c.pk)|\($c.tm)", value: (if ($w | length) < 5 then null else ($w | map(.H) | mean) end)}) | from_entries) as $SP | $R[] | . + {th: $TH["\(.pk)|\(.tm)"], sp: $SP["\(.pk)|\(.tm)"]} | select(.y >= 2024 and .th != null)' $S/mlb_games_hits.jsonl > $S/mlb_tg.jsonl
```

3. Cell table (section 4): `jq -s` over `mlb_tg.jsonl` with `def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];` applied to `if .H >= 12 then 1 else 0 end`, `.H >= 14` and `.H >= 5` inside each `select` cell named in the table. Outdoor cells require `.roof == 0 and .T != null`.

4. Strikeout buckets (sections 2.2 to 2.4): `jq -s` over `CLA-070_scripts/wf_buckets.jsonl`, `select(.stat == "k")`, YES probability `py = if .side == "yes" then .pred else 1 - .pred end`, YES outcome `hy` likewise, YES band `[100 - hi, 100 - lo]` for the NO side, then `group_by` on set, rung and band (or season) with n-weighted means.

5. Strikeout Brier (section 2.1): `jq -c '.k | to_entries[] | .value.per_threshold[] | [.k, .base_rate, .model_raw_brier, .base_pitcher_brier, .base_league_brier]'` on each `k_outs_results_raw_*.json`.

6. Batter tables (section 3): `jq` on `batter_results_{v1,proj}.json`, `.hit` and `.tb`, seasons `"2024","2025","2026"`, `per_k[]` fields `base_rate, model_brier, slot_brier, batter_brier` and `model_buckets[]` pooled by rung and band with n-weighted means.

7. The walk-forward (section 4.2) used rungs 11-14 (up) and 4-6 (floor), `z = (k - 0.5 - th) / sqrt(th)`, shape arm `[1, z, z^2]` (ridge 0.5), context arm adding `(sp - 8.2) / 1.2` (0 when null), `10 * ln(pf)` (0 when null), `(temp_eff - 72) / 10`, `wo / 10`, `roof`, `home` (ridge 2), four expanding folds cut at 2024-07-01, 2025-01-01, 2025-06-01 and 2025-08-01, seven Newton steps from the base-rate intercept, with the `fit`, `solve` and `dot` functions copied from `CLA-082_scripts/README.md` section 2. It took over ten minutes for the up region alone and was stopped before the floor region; rerun the floor region separately (`"fl" as $RG`) with a longer background timeout. Scoring pass: `head -n 27567 $S/mlb_tg_oof.jsonl | jq -s` with `cs(f)` from item 3 on `(.y - .p1) * (.y - .p1) - (.y - .p0) * (.y - .p0)`, the log-loss analogue, `.y - .p0` and `.y - .p1` inside each flag `select` on `.raw`. The first four lines of the file are the fold weight rows (`w0`, `w1`).
