# FBQ-068: Sharp vs retail book vig-allocation regime

## Hypothesis
Proportional de-vig may misallocate margin if books load more vig on the over (vig_asym > 0); the persistent low-count main-line over shortfall (FBQ-053 -1.74 pp) should shrink toward 0 when fair is taken from sharp books (betonlineag, bovada) or from the less-vigged side, and the remaining bias should differ by book type, stat and line-height tercile.

Mechanism tested here: if the persistent low-count main-line over shortfall (FBQ-053: hit - fair = -1.74 pp) is a proportional de-vig artifact caused by books loading more vig on the over, the shortfall should shrink toward zero under (a) sharp-book fair (betonlineag, bovada), (b) alternative de-vig methods that allocate vig asymmetrically (side-specific, additive, Shin, power, odds-ratio), and (c) it should differ by book type, stat and line-height tercile. If the shortfall survives sharp-book fair, it is a real retail over-pricing candidate, but proxy book prices cannot certify EDGE.

## Data
- Read-only SQLite `odds_hist.db` table `prop_lines`, opened as `file:/workspace/master-betting/data/odds_hist.db?mode=ro`.
- Sports: NBA (player_points/rebounds/assists/threes), NFL (player_receptions/reception_yds/rush_yds), NHL (player_points/shots_on_goal).
- Closing quote = last pre-commence snapshot per (event_id, book, market, player, line).
- Sharp books = betonlineag, bovada; retail = all other quoted books.
- De-vig methods: proportional, additive/equal margin, power, Shin, odds-ratio, side-specific (raw quote on less-vigged side, full hold assigned to higher-implied side).
- Outcome join: `fs_nba_base.parquet` (NBA), `fbq006_nfl_props_dataset.parquet` (NFL), `fs_nhl_contracts_features.parquet` (NHL) by event_id + market + normalized player + line; pushes dropped. Excluded dates 2026-11-28 and 2026-11-29.
- Sign convention: `residual = hit_over - fair_over`. Negative = over shortfall (under-side under-bias). All residual numbers below are in percentage points unless noted.
- Data inventory: {"n_raw": 689912, "n_post_commence_dropped": 5205, "n_closing_quotes": 633136, "n_outcome_rows_raw": 129279, "n_pushes_dropped": 0, "n_outcome_rows": 129279, "n_outcome_with_quotes": 128504, "n_matched_quote_rows": 542361, "matched_quote_rate": 0.856626380430113, "n_oos_events": 87400, "oos_by_season": {"2024-25": 41903, "2025-26": 41359, "2026-27": 4138}, "oos_by_sport": {"basketball_nba": 49231, "americanfootball_nfl": 27954, "icehockey_nhl": 10215}, "oos_by_stat": {"NBA_ast": 12048, "NBA_pts": 12957, "NBA_reb": 12719, "NBA_tpm": 11507, "NFL_rec_yds": 14404, "NFL_receptions": 6518, "NFL_rush_yds": 7032, "NHL_points": 5289, "NHL_sog": 4926}, "books": 13, "sharp_books": ["betonlineag", "bovada"]}

## Folds (strict season walk-forward; zero gid overlap)
| stat | test season | train seasons | n_train | n_test | train max date | test min date | gid overlap | line cut low | line cut high |
|---|---|---|---:|---:|---|---|---:|---:|---:|
| NBA_ast | 2024-25 | 2023-24 | 6147 | 6302 | 2024-04-14 | 2024-10-22 | 0 | 1.5 | 3.5 |
| NBA_ast | 2025-26 | 2023-24,2024-25 | 12449 | 5746 | 2025-04-13 | 2025-10-21 | 0 | 1.5 | 3.5 |
| NBA_pts | 2024-25 | 2023-24 | 6390 | 6560 | 2024-04-14 | 2024-10-22 | 0 | 9.5 | 14.5 |
| NBA_pts | 2025-26 | 2023-24,2024-25 | 12950 | 6397 | 2025-04-13 | 2025-10-21 | 0 | 9.5 | 14.5 |
| NBA_reb | 2024-25 | 2023-24 | 6427 | 6468 | 2024-04-14 | 2024-10-22 | 0 | 3.5 | 5.5 |
| NBA_reb | 2025-26 | 2023-24,2024-25 | 12895 | 6251 | 2025-04-13 | 2025-10-21 | 0 | 3.5 | 5.5 |
| NBA_tpm | 2024-25 | 2023-24 | 5748 | 5926 | 2024-04-14 | 2024-10-22 | 0 | 1.5 | 1.5 |
| NBA_tpm | 2025-26 | 2023-24,2024-25 | 11674 | 5581 | 2025-04-13 | 2025-10-21 | 0 | 1.5 | 1.5 |
| NFL_rec_yds | 2024-25 | 2023-24 | 6349 | 6732 | 2024-01-07 | 2024-09-05 | 0 | 21.5 | 40.5 |
| NFL_rec_yds | 2025-26 | 2023-24,2024-25 | 13081 | 7672 | 2025-01-05 | 2025-09-04 | 0 | 21.5 | 40.5 |
| NFL_receptions | 2024-25 | 2023-24 | 3101 | 3598 | 2024-01-07 | 2024-09-05 | 0 | 2.5 | 3.5 |
| NFL_receptions | 2025-26 | 2023-24,2024-25 | 6699 | 2920 | 2025-01-05 | 2025-09-04 | 0 | 2.5 | 3.5 |
| NFL_rush_yds | 2024-25 | 2023-24 | 2955 | 3300 | 2024-01-07 | 2024-09-05 | 0 | 24.5 | 49.5 |
| NFL_rush_yds | 2025-26 | 2023-24,2024-25 | 6255 | 3732 | 2025-01-05 | 2025-09-04 | 0 | 23.5 | 50.5 |
| NHL_points | 2024-25 | 2023-24 | 2234 | 1501 | 2024-04-18 | 2024-10-04 | 0 | 0.5 | 0.5 |
| NHL_points | 2025-26 | 2023-24,2024-25 | 3735 | 1551 | 2025-04-17 | 2025-10-07 | 0 | 0.5 | 0.5 |
| NHL_points | 2026-27 | 2023-24,2024-25,2025-26 | 5286 | 2237 | 2026-04-16 | 2026-10-07 | 0 | 0.5 | 0.5 |
| NHL_sog | 2024-25 | 2023-24 | 1753 | 1516 | 2024-04-18 | 2024-10-04 | 0 | 2.5 | 2.5 |
| NHL_sog | 2025-26 | 2023-24,2024-25 | 3269 | 1509 | 2025-04-17 | 2025-10-07 | 0 | 1.5 | 2.5 |
| NHL_sog | 2026-27 | 2023-24,2024-25,2025-26 | 4778 | 1901 | 2026-04-16 | 2026-10-07 | 0 | 1.5 | 2.5 |

No model parameters are fitted on outcome data. Only line-height tercile cutpoints are estimated, using the training seasons of each fold and applied to the test season. Primary evaluation is pooled OOS across all test folds and per season.

## Results — vig asymmetry by book type
`vig_asym_pp = (vig_over - vig_under)*100` under proportional de-vig; positive means more vig loaded on the over side.
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| vigasym|sharp|pooled | 84705 | -0.149 | [-0.157, -0.140] | 0.0000 | 0.0000 | [-0.163, -0.135] | 0.0000 | 0.0000 |
| vigasym|sharp|season=2024-25 | 44041 | -0.105 | [-0.114, -0.094] | 0.0000 | 0.0000 | [-0.118, -0.093] | 0.0000 | 0.0000 |
| vigasym|sharp|season=2025-26 | 35950 | -0.173 | [-0.186, -0.161] | 0.0000 | 0.0000 | [-0.191, -0.156] | 0.0000 | 0.0000 |
| vigasym|sharp|season=2026-27 | 4714 | -0.378 | [-0.415, -0.338] | 0.0000 | 0.0000 | [-0.436, -0.311] | 0.0000 | 0.0000 |
| vigasym|retail|pooled | 253108 | -0.095 | [-0.101, -0.088] | 0.0000 | 0.0000 | [-0.103, -0.086] | 0.0000 | 0.0000 |
| vigasym|retail|season=2024-25 | 114128 | -0.096 | [-0.106, -0.088] | 0.0000 | 0.0000 | [-0.107, -0.085] | 0.0000 | 0.0000 |
| vigasym|retail|season=2025-26 | 131629 | -0.080 | [-0.088, -0.072] | 0.0000 | 0.0000 | [-0.088, -0.072] | 0.0000 | 0.0000 |
| vigasym|retail|season=2026-27 | 7351 | -0.333 | [-0.389, -0.275] | 0.0000 | 0.0000 | [-0.382, -0.274] | 0.0000 | 0.0000 |

| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| hold|sharp|pooled | 84705 | 6.507 | [+6.504, +6.510] | 0.0000 | 0.0000 | [+6.500, +6.512] | 0.0000 | 0.0000 |
| hold|retail|pooled | 253108 | 6.863 | [+6.855, +6.870] | 0.0000 | 0.0000 | [+6.846, +6.881] | 0.0000 | 0.0000 |


## Results — residual (hit_over - fair_over) by de-vig method and fair source (pooled OOS)
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| resid|prop|all|pooled | 87400 | -1.57 | [-2.04, -1.11] | 0.0000 | 0.0000 | [-2.04, -1.11] | 0.0000 | 0.0000 |
| resid|prop|sharp|pooled | 61588 | -1.64 | [-2.10, -1.16] | 0.0000 | 0.0000 | [-2.13, -1.17] | 0.0000 | 0.0000 |
| resid|prop|retail|pooled | 83820 | -1.58 | [-2.05, -1.13] | 0.0000 | 0.0000 | [-2.04, -1.10] | 0.0000 | 0.0000 |
| resid|additive|all|pooled | 87400 | -1.51 | [-1.98, -1.06] | 0.0000 | 0.0000 | [-1.99, -1.05] | 0.0000 | 0.0000 |
| resid|additive|sharp|pooled | 61588 | -1.58 | [-2.11, -1.13] | 0.0000 | 0.0000 | [-2.04, -1.10] | 0.0000 | 0.0000 |
| resid|additive|retail|pooled | 83820 | -1.51 | [-1.97, -1.08] | 0.0000 | 0.0000 | [-1.96, -1.03] | 0.0000 | 0.0000 |
| resid|power|all|pooled | 87400 | -1.47 | [-1.92, -0.97] | 0.0000 | 0.0000 | [-1.95, -0.99] | 0.0000 | 0.0000 |
| resid|power|sharp|pooled | 61588 | -1.54 | [-1.99, -1.08] | 0.0000 | 0.0000 | [-1.98, -1.07] | 0.0000 | 0.0000 |
| resid|power|retail|pooled | 83820 | -1.48 | [-1.92, -1.03] | 0.0000 | 0.0000 | [-1.95, -1.02] | 0.0000 | 0.0000 |
| resid|shin|all|pooled | 87400 | -1.51 | [-1.95, -1.06] | 0.0000 | 0.0000 | [-2.00, -0.99] | 0.0000 | 0.0000 |
| resid|shin|sharp|pooled | 61588 | -1.58 | [-2.03, -1.13] | 0.0000 | 0.0000 | [-2.05, -1.10] | 0.0000 | 0.0000 |
| resid|shin|retail|pooled | 83820 | -1.51 | [-1.95, -1.07] | 0.0000 | 0.0000 | [-1.95, -1.03] | 0.0000 | 0.0000 |
| resid|odds_ratio|all|pooled | 87400 | -0.78 | [-1.24, -0.32] | 0.0010 | 0.0033 | [-1.26, -0.31] | 0.0019 | 0.0056 |
| resid|odds_ratio|sharp|pooled | 61588 | -0.70 | [-1.18, -0.22] | 0.0043 | 0.0107 | [-1.19, -0.23] | 0.0047 | 0.0114 |
| resid|odds_ratio|retail|pooled | 83820 | -0.81 | [-1.29, -0.38] | 0.0004 | 0.0015 | [-1.28, -0.30] | 0.0016 | 0.0048 |
| resid|side_specific|all|pooled | 87400 | -2.05 | [-2.50, -1.58] | 0.0000 | 0.0000 | [-2.53, -1.58] | 0.0000 | 0.0000 |
| resid|side_specific|sharp|pooled | 61588 | -2.15 | [-2.59, -1.70] | 0.0000 | 0.0000 | [-2.60, -1.67] | 0.0000 | 0.0000 |
| resid|side_specific|retail|pooled | 83820 | -2.04 | [-2.49, -1.57] | 0.0000 | 0.0000 | [-2.50, -1.54] | 0.0000 | 0.0000 |


### Per season (proportional, all / sharp / retail fair)
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| resid|prop|all|season=2024-25 | 41903 | -1.18 | [-1.78, -0.49] | 0.0002 | 0.0010 | [-1.90, -0.39] | 0.0032 | 0.0085 |
| resid|prop|all|season=2025-26 | 41359 | -1.99 | [-2.69, -1.31] | 0.0000 | 0.0000 | [-2.64, -1.35] | 0.0000 | 0.0000 |
| resid|prop|all|season=2026-27 | 4138 | -1.50 | [-3.14, +0.14] | 0.0786 | 0.1253 | [-2.84, -0.32] | 0.0213 | 0.0436 |
| resid|prop|sharp|season=2024-25 | 29664 | -1.37 | [-2.04, -0.71] | 0.0000 | 0.0002 | [-2.05, -0.67] | 0.0001 | 0.0006 |
| resid|prop|sharp|season=2025-26 | 28351 | -1.96 | [-2.71, -1.25] | 0.0000 | 0.0000 | [-2.63, -1.33] | 0.0000 | 0.0000 |
| resid|prop|sharp|season=2026-27 | 3573 | -1.39 | [-3.26, +0.43] | 0.1306 | 0.1855 | [-2.84, -0.14] | 0.0459 | 0.0824 |
| resid|prop|retail|season=2024-25 | 39919 | -1.22 | [-1.83, -0.58] | 0.0001 | 0.0003 | [-1.97, -0.51] | 0.0011 | 0.0035 |
| resid|prop|retail|season=2025-26 | 39880 | -1.95 | [-2.67, -1.26] | 0.0000 | 0.0000 | [-2.57, -1.37] | 0.0000 | 0.0000 |
| resid|prop|retail|season=2026-27 | 4021 | -1.36 | [-3.06, +0.32] | 0.1216 | 0.1751 | [-2.61, -0.20] | 0.0313 | 0.0607 |


### Per stat (proportional, all / sharp / retail fair, pooled OOS)
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| resid|prop|all|stat=NBA_ast|pooled | 12048 | -1.40 | [-2.22, -0.61] | 0.0005 | 0.0019 | [-2.24, -0.60] | 0.0009 | 0.0029 |
| resid|prop|all|stat=NBA_pts|pooled | 12957 | -1.36 | [-2.09, -0.63] | 0.0003 | 0.0013 | [-2.07, -0.63] | 0.0003 | 0.0012 |
| resid|prop|all|stat=NBA_reb|pooled | 12719 | -1.23 | [-2.02, -0.39] | 0.0028 | 0.0075 | [-2.13, -0.46] | 0.0036 | 0.0094 |
| resid|prop|all|stat=NBA_tpm|pooled | 11507 | -2.35 | [-3.26, -1.54] | 0.0000 | 0.0000 | [-3.15, -1.57] | 0.0000 | 0.0000 |
| resid|prop|all|stat=NFL_rec_yds|pooled | 14404 | -1.41 | [-2.93, +0.16] | 0.0671 | 0.1114 | [-3.19, +0.29] | 0.1061 | 0.1571 |
| resid|prop|all|stat=NFL_receptions|pooled | 6518 | -1.29 | [-2.70, +0.08] | 0.0642 | 0.1080 | [-2.93, +0.37] | 0.1191 | 0.1728 |
| resid|prop|all|stat=NFL_rush_yds|pooled | 7032 | -1.38 | [-3.49, +0.47] | 0.1750 | 0.2335 | [-3.27, +0.76] | 0.2056 | 0.2668 |
| resid|prop|all|stat=NHL_points|pooled | 5289 | -2.20 | [-3.82, -0.53] | 0.0100 | 0.0223 | [-3.97, -0.61] | 0.0112 | 0.0248 |
| resid|prop|all|stat=NHL_sog|pooled | 4926 | -2.09 | [-3.58, -0.71] | 0.0060 | 0.0144 | [-3.33, -0.77] | 0.0011 | 0.0036 |
| resid|prop|sharp|stat=NBA_ast|pooled | 7377 | -1.89 | [-2.94, -0.80] | 0.0005 | 0.0018 | [-2.99, -0.68] | 0.0009 | 0.0028 |
| resid|prop|sharp|stat=NBA_pts|pooled | 10431 | -1.51 | [-2.38, -0.61] | 0.0007 | 0.0025 | [-2.29, -0.69] | 0.0003 | 0.0012 |
| resid|prop|sharp|stat=NBA_reb|pooled | 10865 | -0.68 | [-1.58, +0.16] | 0.1192 | 0.1728 | [-1.48, +0.16] | 0.1057 | 0.1567 |
| resid|prop|sharp|stat=NBA_tpm|pooled | 10120 | -2.20 | [-3.12, -1.29] | 0.0000 | 0.0000 | [-3.03, -1.28] | 0.0000 | 0.0000 |
| resid|prop|sharp|stat=NFL_rec_yds|pooled | 6391 | -1.54 | [-3.15, -0.01] | 0.0625 | 0.1061 | [-3.29, +0.31] | 0.0930 | 0.1435 |
| resid|prop|sharp|stat=NFL_receptions|pooled | 4241 | -1.82 | [-3.23, -0.35] | 0.0152 | 0.0330 | [-3.59, -0.05] | 0.0418 | 0.0766 |
| resid|prop|sharp|stat=NFL_rush_yds|pooled | 2987 | -1.89 | [-4.09, +0.25] | 0.0886 | 0.1381 | [-4.22, +0.26] | 0.0970 | 0.1478 |
| resid|prop|sharp|stat=NHL_points|pooled | 4804 | -2.01 | [-3.85, -0.14] | 0.0277 | 0.0551 | [-3.76, -0.36] | 0.0232 | 0.0472 |
| resid|prop|sharp|stat=NHL_sog|pooled | 4372 | -2.07 | [-3.68, -0.60] | 0.0069 | 0.0163 | [-3.51, -0.79] | 0.0028 | 0.0077 |
| resid|prop|retail|stat=NBA_ast|pooled | 11801 | -1.26 | [-2.09, -0.47] | 0.0023 | 0.0064 | [-2.12, -0.41] | 0.0045 | 0.0112 |
| resid|prop|retail|stat=NBA_pts|pooled | 12741 | -1.38 | [-2.17, -0.59] | 0.0005 | 0.0018 | [-2.13, -0.64] | 0.0003 | 0.0013 |
| resid|prop|retail|stat=NBA_reb|pooled | 12458 | -1.35 | [-2.09, -0.58] | 0.0008 | 0.0025 | [-2.19, -0.52] | 0.0015 | 0.0046 |
| resid|prop|retail|stat=NBA_tpm|pooled | 11148 | -2.37 | [-3.27, -1.49] | 0.0000 | 0.0000 | [-3.26, -1.57] | 0.0000 | 0.0000 |
| resid|prop|retail|stat=NFL_rec_yds|pooled | 13012 | -1.43 | [-2.95, +0.08] | 0.0654 | 0.1096 | [-3.02, +0.10] | 0.0720 | 0.1170 |
| resid|prop|retail|stat=NFL_receptions|pooled | 6444 | -1.26 | [-2.66, +0.02] | 0.0701 | 0.1153 | [-2.86, +0.50] | 0.1234 | 0.1766 |
| resid|prop|retail|stat=NFL_rush_yds|pooled | 6227 | -1.54 | [-3.44, +0.47] | 0.1228 | 0.1764 | [-3.67, +0.65] | 0.1507 | 0.2091 |
| resid|prop|retail|stat=NHL_points|pooled | 5162 | -2.08 | [-3.85, -0.41] | 0.0177 | 0.0379 | [-3.68, -0.46] | 0.0143 | 0.0312 |
| resid|prop|retail|stat=NHL_sog|pooled | 4827 | -1.93 | [-3.30, -0.46] | 0.0083 | 0.0190 | [-3.29, -0.70] | 0.0039 | 0.0100 |


### Per line-height tercile (proportional, all / sharp / retail fair, pooled OOS)
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| resid|prop|all|tercile=low|pooled | 43561 | -1.44 | [-2.09, -0.84] | 0.0000 | 0.0000 | [-1.98, -0.89] | 0.0000 | 0.0000 |
| resid|prop|all|tercile=mid|pooled | 21164 | -1.86 | [-2.80, -0.96] | 0.0001 | 0.0003 | [-2.81, -0.92] | 0.0001 | 0.0004 |
| resid|prop|all|tercile=high|pooled | 22675 | -1.57 | [-2.53, -0.60] | 0.0017 | 0.0050 | [-2.74, -0.42] | 0.0085 | 0.0193 |
| resid|prop|sharp|tercile=low|pooled | 28912 | -1.71 | [-2.39, -1.01] | 0.0000 | 0.0000 | [-2.33, -1.09] | 0.0000 | 0.0000 |
| resid|prop|sharp|tercile=mid|pooled | 15590 | -1.58 | [-2.39, -0.79] | 0.0001 | 0.0006 | [-2.28, -0.76] | 0.0001 | 0.0004 |
| resid|prop|sharp|tercile=high|pooled | 17086 | -1.58 | [-2.43, -0.69] | 0.0004 | 0.0013 | [-2.51, -0.59] | 0.0013 | 0.0041 |
| resid|prop|retail|tercile=low|pooled | 42217 | -1.44 | [-2.03, -0.85] | 0.0000 | 0.0000 | [-1.96, -0.89] | 0.0000 | 0.0000 |
| resid|prop|retail|tercile=mid|pooled | 20172 | -1.85 | [-2.73, -0.98] | 0.0000 | 0.0001 | [-2.73, -1.07] | 0.0000 | 0.0001 |
| resid|prop|retail|tercile=high|pooled | 21431 | -1.59 | [-2.57, -0.62] | 0.0020 | 0.0058 | [-2.63, -0.57] | 0.0038 | 0.0098 |


### Full cross: book-type fair x stat x line-height tercile x season
Pooled rows (n>=50):
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| resc|prop|all|NBA_ast|low|pooled | 4648 | -0.01 | [-1.40, +1.36] | 0.9891 | 0.9912 | [-1.37, +1.50] | 0.9896 | 0.9912 |
| resc|prop|all|NBA_ast|mid|pooled | 4289 | -2.57 | [-4.13, -1.02] | 0.0010 | 0.0032 | [-4.00, -1.09] | 0.0004 | 0.0015 |
| resc|prop|all|NBA_ast|high|pooled | 3111 | -1.88 | [-3.54, -0.07] | 0.0327 | 0.0629 | [-3.53, -0.05] | 0.0275 | 0.0548 |
| resc|prop|all|NBA_pts|low|pooled | 5205 | -1.12 | [-2.63, +0.16] | 0.1138 | 0.1664 | [-2.40, +0.23] | 0.1018 | 0.1526 |
| resc|prop|all|NBA_pts|mid|pooled | 3709 | -1.66 | [-3.23, -0.09] | 0.0348 | 0.0663 | [-3.22, -0.14] | 0.0389 | 0.0723 |
| resc|prop|all|NBA_pts|high|pooled | 4043 | -1.40 | [-2.95, +0.07] | 0.0728 | 0.1180 | [-2.87, +0.10] | 0.0631 | 0.1070 |
| resc|prop|all|NBA_reb|low|pooled | 5746 | -1.74 | [-2.87, -0.56] | 0.0040 | 0.0102 | [-3.01, -0.57] | 0.0054 | 0.0130 |
| resc|prop|all|NBA_reb|mid|pooled | 3912 | -1.81 | [-3.40, -0.23] | 0.0245 | 0.0495 | [-3.36, -0.29] | 0.0202 | 0.0422 |
| resc|prop|all|NBA_reb|high|pooled | 3061 | 0.46 | [-1.30, +2.31] | 0.6192 | 0.6690 | [-1.26, +2.18] | 0.5986 | 0.6512 |
| resc|prop|all|NBA_tpm|low|pooled | 8454 | -2.70 | [-3.69, -1.72] | 0.0000 | 0.0000 | [-3.71, -1.74] | 0.0000 | 0.0000 |
| resc|prop|all|NBA_tpm|high|pooled | 3053 | -1.38 | [-3.00, +0.38] | 0.1071 | 0.1579 | [-2.95, +0.30] | 0.1009 | 0.1516 |
| resc|prop|all|NFL_rec_yds|low|pooled | 5279 | -0.53 | [-2.69, +1.73] | 0.6274 | 0.6754 | [-2.46, +1.50] | 0.5972 | 0.6502 |
| resc|prop|all|NFL_rec_yds|mid|pooled | 4596 | -0.85 | [-3.37, +1.71] | 0.5189 | 0.5792 | [-3.14, +1.80] | 0.4954 | 0.5564 |
| resc|prop|all|NFL_rec_yds|high|pooled | 4529 | -2.99 | [-5.85, -0.19] | 0.0374 | 0.0699 | [-6.18, +0.32] | 0.0737 | 0.1188 |
| resc|prop|all|NFL_receptions|low|pooled | 3271 | -0.84 | [-2.59, +0.90] | 0.3325 | 0.3969 | [-2.49, +0.86] | 0.3336 | 0.3972 |
| resc|prop|all|NFL_receptions|mid|pooled | 1345 | -1.57 | [-4.07, +0.74] | 0.2077 | 0.2682 | [-4.42, +1.15] | 0.2710 | 0.3299 |
| resc|prop|all|NFL_receptions|high|pooled | 1902 | -1.85 | [-4.36, +0.93] | 0.1610 | 0.2200 | [-4.50, +0.99] | 0.2037 | 0.2646 |
| resc|prop|all|NFL_rush_yds|low|pooled | 2590 | -1.14 | [-4.10, +1.62] | 0.4366 | 0.5000 | [-4.07, +1.88] | 0.4560 | 0.5180 |
| resc|prop|all|NFL_rush_yds|mid|pooled | 2135 | -2.42 | [-6.03, +1.18] | 0.1985 | 0.2584 | [-6.40, +1.71] | 0.2318 | 0.2926 |
| resc|prop|all|NFL_rush_yds|high|pooled | 2307 | -0.68 | [-4.46, +3.06] | 0.7316 | 0.7727 | [-4.60, +3.30] | 0.7415 | 0.7804 |
| resc|prop|all|NHL_points|low|pooled | 5017 | -2.05 | [-3.77, -0.41] | 0.0179 | 0.0381 | [-3.75, -0.51] | 0.0147 | 0.0319 |
| resc|prop|all|NHL_points|high|pooled | 272 | -4.82 | [-10.98, +1.70] | 0.1290 | 0.1835 | [-12.28, +2.36] | 0.1892 | 0.2484 |
| resc|prop|all|NHL_sog|low|pooled | 3351 | -1.55 | [-3.39, +0.25] | 0.0976 | 0.1482 | [-3.26, +0.25] | 0.0729 | 0.1180 |
| resc|prop|all|NHL_sog|mid|pooled | 1178 | -3.29 | [-5.85, -0.64] | 0.0145 | 0.0316 | [-6.35, -0.57] | 0.0271 | 0.0542 |
| resc|prop|all|NHL_sog|high|pooled | 397 | -3.08 | [-8.31, +2.32] | 0.2358 | 0.2967 | [-8.63, +2.04] | 0.2567 | 0.3153 |
| resc|prop|sharp|NBA_ast|low|pooled | 592 | -0.52 | [-4.62, +3.25] | 0.7988 | 0.8310 | [-4.34, +3.18] | 0.7890 | 0.8223 |
| resc|prop|sharp|NBA_ast|mid|pooled | 3809 | -2.14 | [-3.74, -0.55] | 0.0088 | 0.0199 | [-3.68, -0.66] | 0.0061 | 0.0146 |
| resc|prop|sharp|NBA_ast|high|pooled | 2976 | -1.83 | [-3.35, -0.00] | 0.0412 | 0.0760 | [-3.58, -0.10] | 0.0489 | 0.0863 |
| resc|prop|sharp|NBA_pts|low|pooled | 3433 | -1.47 | [-3.10, +0.30] | 0.0889 | 0.1384 | [-3.16, +0.10] | 0.0864 | 0.1354 |
| resc|prop|sharp|NBA_pts|mid|pooled | 3362 | -1.30 | [-2.87, +0.42] | 0.1186 | 0.1723 | [-2.90, +0.18] | 0.0989 | 0.1495 |
| resc|prop|sharp|NBA_pts|high|pooled | 3636 | -1.73 | [-3.31, -0.11] | 0.0373 | 0.0699 | [-3.33, -0.24] | 0.0302 | 0.0591 |
| resc|prop|sharp|NBA_reb|low|pooled | 4459 | -1.22 | [-2.64, +0.09] | 0.0898 | 0.1393 | [-2.55, +0.17] | 0.0926 | 0.1431 |
| resc|prop|sharp|NBA_reb|mid|pooled | 3532 | -1.16 | [-2.95, +0.51] | 0.1690 | 0.2277 | [-2.78, +0.69] | 0.1755 | 0.2339 |
| resc|prop|sharp|NBA_reb|high|pooled | 2874 | 0.76 | [-1.04, +2.48] | 0.4077 | 0.4706 | [-0.87, +2.46] | 0.3862 | 0.4498 |
| resc|prop|sharp|NBA_tpm|low|pooled | 7118 | -2.54 | [-3.65, -1.46] | 0.0000 | 0.0000 | [-3.57, -1.43] | 0.0000 | 0.0000 |
| resc|prop|sharp|NBA_tpm|high|pooled | 3002 | -1.39 | [-3.09, +0.34] | 0.1144 | 0.1667 | [-3.03, +0.17] | 0.0828 | 0.1308 |
| resc|prop|sharp|NFL_rec_yds|low|pooled | 2435 | -1.45 | [-3.95, +1.04] | 0.2663 | 0.3251 | [-3.99, +1.13] | 0.2720 | 0.3307 |
| resc|prop|sharp|NFL_rec_yds|mid|pooled | 2023 | -0.07 | [-3.03, +2.70] | 0.9625 | 0.9703 | [-2.66, +2.44] | 0.9599 | 0.9685 |
| resc|prop|sharp|NFL_rec_yds|high|pooled | 1933 | -3.18 | [-6.27, -0.16] | 0.0415 | 0.0763 | [-6.48, -0.02] | 0.0607 | 0.1037 |
| resc|prop|sharp|NFL_receptions|low|pooled | 2224 | -1.62 | [-3.53, +0.36] | 0.1097 | 0.1613 | [-3.69, +0.27] | 0.1229 | 0.1764 |
| resc|prop|sharp|NFL_receptions|mid|pooled | 902 | -0.87 | [-3.82, +2.25] | 0.5684 | 0.6260 | [-4.13, +2.42] | 0.5952 | 0.6494 |
| resc|prop|sharp|NFL_receptions|high|pooled | 1115 | -2.98 | [-6.08, -0.16] | 0.0537 | 0.0936 | [-6.28, +0.06] | 0.0641 | 0.1080 |
| resc|prop|sharp|NFL_rush_yds|low|pooled | 1154 | -0.94 | [-4.33, +2.42] | 0.5906 | 0.6459 | [-4.10, +2.10] | 0.5490 | 0.6091 |
| resc|prop|sharp|NFL_rush_yds|mid|pooled | 904 | -3.78 | [-7.64, +0.44] | 0.0656 | 0.1097 | [-8.03, +0.57] | 0.0846 | 0.1331 |
| resc|prop|sharp|NFL_rush_yds|high|pooled | 929 | -1.24 | [-5.28, +3.01] | 0.5526 | 0.6119 | [-5.47, +2.92] | 0.5546 | 0.6136 |
| resc|prop|sharp|NHL_points|low|pooled | 4541 | -1.85 | [-3.70, -0.08] | 0.0427 | 0.0778 | [-3.62, -0.11] | 0.0421 | 0.0771 |
| resc|prop|sharp|NHL_points|high|pooled | 263 | -4.78 | [-11.03, +1.75] | 0.1461 | 0.2041 | [-12.50, +2.61] | 0.2240 | 0.2848 |
| resc|prop|sharp|NHL_sog|low|pooled | 2956 | -1.38 | [-3.26, +0.26] | 0.1157 | 0.1683 | [-3.00, +0.25] | 0.1014 | 0.1521 |
| resc|prop|sharp|NHL_sog|mid|pooled | 1058 | -3.46 | [-6.03, -0.55] | 0.0150 | 0.0325 | [-6.59, -0.55] | 0.0209 | 0.0429 |
| resc|prop|sharp|NHL_sog|high|pooled | 358 | -3.66 | [-9.13, +1.46] | 0.1751 | 0.2335 | [-9.63, +1.68] | 0.1932 | 0.2530 |
| resc|prop|retail|NBA_ast|low|pooled | 4595 | 0.06 | [-1.34, +1.48] | 0.9320 | 0.9481 | [-1.36, +1.48] | 0.9304 | 0.9473 |
| resc|prop|retail|NBA_ast|mid|pooled | 4154 | -2.35 | [-3.82, -0.87] | 0.0016 | 0.0048 | [-3.80, -0.81] | 0.0028 | 0.0076 |
| resc|prop|retail|NBA_ast|high|pooled | 3052 | -1.77 | [-3.49, -0.02] | 0.0458 | 0.0824 | [-3.45, +0.10] | 0.0581 | 0.0998 |
| resc|prop|retail|NBA_pts|low|pooled | 5109 | -1.18 | [-2.57, +0.20] | 0.0992 | 0.1497 | [-2.55, +0.07] | 0.0719 | 0.1170 |
| resc|prop|retail|NBA_pts|mid|pooled | 3629 | -1.65 | [-3.18, -0.02] | 0.0391 | 0.0725 | [-3.21, -0.12] | 0.0337 | 0.0647 |
| resc|prop|retail|NBA_pts|high|pooled | 4003 | -1.40 | [-2.86, +0.11] | 0.0772 | 0.1234 | [-2.91, +0.04] | 0.0636 | 0.1076 |
| resc|prop|retail|NBA_reb|low|pooled | 5622 | -1.89 | [-3.24, -0.62] | 0.0037 | 0.0095 | [-3.17, -0.64] | 0.0035 | 0.0090 |
| resc|prop|retail|NBA_reb|mid|pooled | 3827 | -1.86 | [-3.43, -0.29] | 0.0206 | 0.0428 | [-3.52, -0.20] | 0.0314 | 0.0607 |
| resc|prop|retail|NBA_reb|high|pooled | 3009 | 0.29 | [-1.43, +2.16] | 0.7535 | 0.7905 | [-1.33, +2.13] | 0.7419 | 0.7804 |
| resc|prop|retail|NBA_tpm|low|pooled | 8131 | -2.73 | [-3.82, -1.69] | 0.0000 | 0.0000 | [-3.73, -1.80] | 0.0000 | 0.0000 |
| resc|prop|retail|NBA_tpm|high|pooled | 3017 | -1.40 | [-2.99, +0.33] | 0.0993 | 0.1497 | [-3.06, +0.16] | 0.0985 | 0.1492 |
| resc|prop|retail|NFL_rec_yds|low|pooled | 4924 | -0.37 | [-2.56, +1.61] | 0.7321 | 0.7727 | [-2.18, +1.51] | 0.6966 | 0.7402 |
| resc|prop|retail|NFL_rec_yds|mid|pooled | 4185 | -1.08 | [-3.40, +1.46] | 0.4079 | 0.4706 | [-3.61, +1.45] | 0.4012 | 0.4646 |
| resc|prop|retail|NFL_rec_yds|high|pooled | 3903 | -3.15 | [-6.07, -0.27] | 0.0355 | 0.0675 | [-6.21, +0.34] | 0.0535 | 0.0935 |
| resc|prop|retail|NFL_receptions|low|pooled | 3238 | -0.87 | [-2.57, +0.86] | 0.3270 | 0.3911 | [-2.65, +0.94] | 0.3452 | 0.4098 |
| resc|prop|retail|NFL_receptions|mid|pooled | 1331 | -1.40 | [-3.97, +1.14] | 0.2881 | 0.3470 | [-4.19, +1.34] | 0.3386 | 0.4026 |
| resc|prop|retail|NFL_receptions|high|pooled | 1875 | -1.83 | [-4.49, +0.67] | 0.1678 | 0.2263 | [-4.49, +1.03] | 0.1942 | 0.2536 |
| resc|prop|retail|NFL_rush_yds|low|pooled | 2387 | -1.47 | [-4.42, +1.41] | 0.3331 | 0.3969 | [-4.48, +1.58] | 0.3328 | 0.3969 |
| resc|prop|retail|NFL_rush_yds|mid|pooled | 1887 | -2.34 | [-6.04, +1.21] | 0.2143 | 0.2749 | [-6.45, +1.54] | 0.2543 | 0.3136 |
| resc|prop|retail|NFL_rush_yds|high|pooled | 1953 | -0.85 | [-4.53, +2.82] | 0.6581 | 0.7048 | [-4.71, +2.90] | 0.6617 | 0.7068 |
| resc|prop|retail|NHL_points|low|pooled | 4933 | -1.95 | [-3.69, -0.22] | 0.0343 | 0.0655 | [-3.79, -0.19] | 0.0279 | 0.0553 |
| resc|prop|retail|NHL_points|high|pooled | 229 | -5.00 | [-11.79, +1.38] | 0.1430 | 0.2002 | [-13.08, +1.86] | 0.1942 | 0.2536 |
| resc|prop|retail|NHL_sog|low|pooled | 3278 | -1.34 | [-3.11, +0.29] | 0.1256 | 0.1791 | [-2.90, +0.25] | 0.1019 | 0.1526 |
| resc|prop|retail|NHL_sog|mid|pooled | 1159 | -3.24 | [-5.80, -0.46] | 0.0198 | 0.0415 | [-6.21, -0.34] | 0.0262 | 0.0524 |
| resc|prop|retail|NHL_sog|high|pooled | 390 | -2.97 | [-7.57, +1.94] | 0.2302 | 0.2911 | [-8.13, +1.77] | 0.2482 | 0.3073 |

Per-season full cross is in the JSON `cells` (metric `residual_cross`).

## Results — own-book quote calibration by book type
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| qres|sharp|pooled | 84705 | -1.64 | [-2.09, -1.17] | 0.0000 | 0.0000 | [-2.11, -1.14] | 0.0000 | 0.0000 |
| qres|sharp|season=2024-25 | 44041 | -1.30 | [-2.02, -0.65] | 0.0001 | 0.0005 | [-2.00, -0.61] | 0.0003 | 0.0012 |
| qres|sharp|season=2025-26 | 35950 | -2.08 | [-2.89, -1.36] | 0.0000 | 0.0000 | [-2.79, -1.34] | 0.0000 | 0.0000 |
| qres|sharp|season=2026-27 | 4714 | -1.50 | [-3.35, +0.25] | 0.1071 | 0.1579 | [-2.77, -0.23] | 0.0190 | 0.0400 |
| qres|retail|pooled | 253108 | -1.45 | [-1.92, -1.03] | 0.0000 | 0.0000 | [-1.91, -0.96] | 0.0000 | 0.0000 |
| qres|retail|season=2024-25 | 114128 | -1.10 | [-1.71, -0.53] | 0.0004 | 0.0015 | [-1.81, -0.45] | 0.0019 | 0.0055 |
| qres|retail|season=2025-26 | 131629 | -1.77 | [-2.48, -1.09] | 0.0000 | 0.0000 | [-2.40, -1.10] | 0.0000 | 0.0000 |
| qres|retail|season=2026-27 | 7351 | -1.22 | [-2.91, +0.51] | 0.1710 | 0.2297 | [-2.35, +0.03] | 0.0449 | 0.0809 |


### Own-book quote residual by stat (pooled OOS)
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| qres|sharp|stat=NBA_ast|pooled | 10067 | -1.75 | [-2.87, -0.60] | 0.0018 | 0.0054 | [-2.92, -0.54] | 0.0045 | 0.0112 |
| qres|sharp|stat=NBA_pts|pooled | 13502 | -1.43 | [-2.42, -0.48] | 0.0026 | 0.0071 | [-2.33, -0.54] | 0.0017 | 0.0050 |
| qres|sharp|stat=NBA_reb|pooled | 13238 | -0.62 | [-1.52, +0.26] | 0.1820 | 0.2410 | [-1.53, +0.27] | 0.1836 | 0.2425 |
| qres|sharp|stat=NBA_tpm|pooled | 16239 | -1.90 | [-2.92, -1.00] | 0.0001 | 0.0006 | [-2.80, -0.95] | 0.0001 | 0.0004 |
| qres|sharp|stat=NFL_rec_yds|pooled | 8209 | -1.93 | [-3.45, -0.21] | 0.0216 | 0.0443 | [-3.60, -0.08] | 0.0339 | 0.0649 |
| qres|sharp|stat=NFL_receptions|pooled | 7321 | -1.90 | [-3.28, -0.43] | 0.0121 | 0.0268 | [-3.44, -0.09] | 0.0301 | 0.0589 |
| qres|sharp|stat=NFL_rush_yds|pooled | 3595 | -2.05 | [-4.13, -0.05] | 0.0465 | 0.0833 | [-4.22, -0.10] | 0.0540 | 0.0941 |
| qres|sharp|stat=NHL_points|pooled | 4804 | -2.01 | [-3.77, -0.20] | 0.0277 | 0.0551 | [-3.70, -0.40] | 0.0213 | 0.0436 |
| qres|sharp|stat=NHL_sog|pooled | 7730 | -2.09 | [-3.63, -0.61] | 0.0080 | 0.0186 | [-3.44, -0.75] | 0.0029 | 0.0078 |
| qres|retail|stat=NBA_ast|pooled | 36835 | -1.21 | [-2.06, -0.35] | 0.0068 | 0.0161 | [-2.14, -0.21] | 0.0146 | 0.0318 |
| qres|retail|stat=NBA_pts|pooled | 46163 | -1.20 | [-1.98, -0.37] | 0.0029 | 0.0079 | [-1.99, -0.39] | 0.0033 | 0.0086 |
| qres|retail|stat=NBA_reb|pooled | 47408 | -0.92 | [-1.77, -0.09] | 0.0301 | 0.0589 | [-1.84, -0.09] | 0.0370 | 0.0697 |
| qres|retail|stat=NBA_tpm|pooled | 42188 | -1.95 | [-2.92, -1.01] | 0.0001 | 0.0003 | [-2.87, -1.02] | 0.0000 | 0.0002 |
| qres|retail|stat=NFL_rec_yds|pooled | 24528 | -1.46 | [-3.03, +0.02] | 0.0640 | 0.1080 | [-3.31, +0.33] | 0.0946 | 0.1449 |
| qres|retail|stat=NFL_receptions|pooled | 20633 | -1.93 | [-3.36, -0.35] | 0.0105 | 0.0235 | [-3.51, -0.28] | 0.0205 | 0.0426 |
| qres|retail|stat=NFL_rush_yds|pooled | 10654 | -1.54 | [-3.55, +0.41] | 0.1265 | 0.1801 | [-3.35, +0.34] | 0.1055 | 0.1567 |
| qres|retail|stat=NHL_points|pooled | 10279 | -1.65 | [-3.45, +0.10] | 0.0705 | 0.1157 | [-3.59, +0.16] | 0.0790 | 0.1256 |
| qres|retail|stat=NHL_sog|pooled | 14420 | -2.22 | [-3.67, -0.79] | 0.0029 | 0.0079 | [-3.74, -0.80] | 0.0026 | 0.0071 |


### Own-book quote residual by line-height tercile (pooled OOS)
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| qres|sharp|tercile=low|pooled | 38784 | -1.60 | [-2.28, -0.90] | 0.0000 | 0.0000 | [-2.24, -0.89] | 0.0000 | 0.0000 |
| qres|sharp|tercile=mid|pooled | 21192 | -1.67 | [-2.53, -0.81] | 0.0002 | 0.0009 | [-2.51, -0.80] | 0.0001 | 0.0006 |
| qres|sharp|tercile=high|pooled | 24729 | -1.68 | [-2.58, -0.82] | 0.0002 | 0.0007 | [-2.62, -0.78] | 0.0006 | 0.0019 |
| qres|retail|tercile=low|pooled | 116328 | -1.45 | [-2.09, -0.82] | 0.0000 | 0.0000 | [-2.04, -0.88] | 0.0000 | 0.0000 |
| qres|retail|tercile=mid|pooled | 63954 | -1.49 | [-2.30, -0.64] | 0.0003 | 0.0012 | [-2.31, -0.63] | 0.0004 | 0.0013 |
| qres|retail|tercile=high|pooled | 72826 | -1.42 | [-2.32, -0.49] | 0.0022 | 0.0062 | [-2.32, -0.52] | 0.0020 | 0.0058 |


## Results — sharp minus retail fair contrasts
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| sr_diff|prop|pooled | 58008 | 0.07 | [+0.05, +0.08] | 0.0000 | 0.0000 | [+0.04, +0.09] | 0.0000 | 0.0000 |
| sr_diff|prop|season=2024-25 | 27680 | 0.04 | [+0.02, +0.06] | 0.0005 | 0.0018 | [+0.02, +0.06] | 0.0007 | 0.0025 |
| sr_diff|prop|season=2025-26 | 26872 | 0.07 | [+0.04, +0.09] | 0.0000 | 0.0000 | [+0.03, +0.11] | 0.0006 | 0.0021 |
| sr_diff|prop|season=2026-27 | 3456 | 0.31 | [+0.26, +0.36] | 0.0000 | 0.0000 | [+0.25, +0.36] | 0.0000 | 0.0000 |
| sr_diff|side_specific|pooled | 58008 | 0.10 | [+0.08, +0.12] | 0.0000 | 0.0000 | [+0.08, +0.12] | 0.0000 | 0.0000 |
| sr_diff|side_specific|season=2024-25 | 27680 | 0.06 | [+0.04, +0.08] | 0.0000 | 0.0000 | [+0.03, +0.08] | 0.0000 | 0.0000 |
| sr_diff|side_specific|season=2025-26 | 26872 | 0.11 | [+0.09, +0.14] | 0.0000 | 0.0000 | [+0.09, +0.14] | 0.0000 | 0.0000 |
| sr_diff|side_specific|season=2026-27 | 3456 | 0.34 | [+0.29, +0.40] | 0.0000 | 0.0000 | [+0.28, +0.39] | 0.0000 | 0.0000 |
| sr_diff|shin|pooled | 58008 | 0.07 | [+0.05, +0.09] | 0.0000 | 0.0000 | [+0.05, +0.09] | 0.0000 | 0.0000 |
| sr_diff|shin|season=2024-25 | 27680 | 0.04 | [+0.02, +0.06] | 0.0004 | 0.0015 | [+0.01, +0.06] | 0.0012 | 0.0038 |
| sr_diff|shin|season=2025-26 | 26872 | 0.07 | [+0.04, +0.10] | 0.0000 | 0.0000 | [+0.03, +0.11] | 0.0004 | 0.0015 |
| sr_diff|shin|season=2026-27 | 3456 | 0.32 | [+0.26, +0.37] | 0.0000 | 0.0000 | [+0.25, +0.37] | 0.0000 | 0.0000 |
| sr_diff|power|pooled | 58008 | 0.07 | [+0.05, +0.09] | 0.0000 | 0.0000 | [+0.04, +0.09] | 0.0000 | 0.0000 |
| sr_diff|power|season=2024-25 | 27680 | 0.04 | [+0.01, +0.06] | 0.0012 | 0.0038 | [+0.02, +0.06] | 0.0011 | 0.0035 |
| sr_diff|power|season=2025-26 | 26872 | 0.07 | [+0.04, +0.10] | 0.0000 | 0.0000 | [+0.03, +0.11] | 0.0010 | 0.0034 |
| sr_diff|power|season=2026-27 | 3456 | 0.32 | [+0.26, +0.38] | 0.0000 | 0.0000 | [+0.25, +0.38] | 0.0000 | 0.0000 |

| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| brier_sr|prop|pooled | 58008 | -0.000 | [-0.000, +0.000] | 0.5966 | 0.6501 | [-0.000, +0.000] | 0.6064 | 0.6579 |
| brier_sr|shin|pooled | 58008 | -0.000 | [-0.000, +0.000] | 0.7799 | 0.8148 | [-0.000, +0.000] | 0.7831 | 0.8173 |
| brier_sr|side_specific|pooled | 58008 | -0.000 | [-0.000, +0.000] | 0.0622 | 0.1058 | [-0.000, +0.000] | 0.0809 | 0.1284 |


## Book type closest to fair
Neither book type is close to fair in absolute terms: the pooled over shortfall survives sharp-book fair (proportional sharp-book residual -1.64 pp vs all-book -1.57 pp and retail -1.58 pp). Sharp books carry lower hold (6.51 pp vs 6.86 pp retail) and a slightly less negative residual on paired keys (sharp-minus-retail contrast +0.07 pp, q_date=0.0000), but the magnitude is economically tiny and Brier of sharp vs retail consensus fair is indistinguishable (delta -0.00003, q_date=0.6579). Own-book quote residuals are sharp -1.64 pp vs retail -1.45 pp. Over-side vig asymmetry is slightly negative for both book types (sharp -0.149 pp, retail -0.095 pp), rejecting the hypothesized positive over-vig loading.

## Results — under-only strategy at best book-proxy price
Buy under at best_pu (lowest book implied under probability = best under price proxy), fee = `ceil(7*a*(1-a))/100` per $1-face contract, `ROI = sum(y - a - fee)/sum(a + fee)`. These are book-implied probability proxies, not executable Kalshi asks.
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| roi|all_under_prop_all | 87400 | -0.0489 | [-0.0569, -0.0404] | 0.0000 | 0.0000 | [-0.0578, -0.0400] | 0.0000 | 0.0000 |
| roi|all_under_prop_all|season=2024-25 | 41903 | -0.0560 | [-0.0670, -0.0444] | 0.0000 | 0.0000 | [-0.0706, -0.0415] | 0.0000 | 0.0000 |
| roi|all_under_prop_all|season=2025-26 | 41359 | -0.0412 | [-0.0544, -0.0287] | 0.0000 | 0.0000 | [-0.0525, -0.0304] | 0.0000 | 0.0000 |
| roi|all_under_prop_all|season=2026-27 | 4138 | -0.0542 | [-0.0831, -0.0266] | 0.0003 | 0.0012 | [-0.0761, -0.0324] | 0.0000 | 0.0000 |
| roi|all_under_prop_sharp | 61588 | -0.0412 | [-0.0486, -0.0330] | 0.0000 | 0.0000 | [-0.0491, -0.0320] | 0.0000 | 0.0000 |
| roi|all_under_prop_sharp|season=2024-25 | 29664 | -0.0461 | [-0.0576, -0.0338] | 0.0000 | 0.0000 | [-0.0592, -0.0327] | 0.0000 | 0.0000 |
| roi|all_under_prop_sharp|season=2025-26 | 28351 | -0.0348 | [-0.0472, -0.0236] | 0.0000 | 0.0000 | [-0.0474, -0.0229] | 0.0000 | 0.0000 |
| roi|all_under_prop_sharp|season=2026-27 | 3573 | -0.0502 | [-0.0813, -0.0196] | 0.0016 | 0.0049 | [-0.0722, -0.0229] | 0.0000 | 0.0002 |
| roi|all_under_prop_retail | 83820 | -0.0484 | [-0.0567, -0.0404] | 0.0000 | 0.0000 | [-0.0571, -0.0403] | 0.0000 | 0.0000 |
| roi|all_under_side_all | 87400 | -0.0489 | [-0.0571, -0.0404] | 0.0000 | 0.0000 | [-0.0575, -0.0401] | 0.0000 | 0.0000 |
| roi|all_under_shin_all | 87400 | -0.0489 | [-0.0574, -0.0406] | 0.0000 | 0.0000 | [-0.0576, -0.0404] | 0.0000 | 0.0000 |
| roi|all_under_power_all | 87400 | -0.0489 | [-0.0576, -0.0409] | 0.0000 | 0.0000 | [-0.0574, -0.0399] | 0.0000 | 0.0000 |
| roi|sel_edge0_prop_all | 3381 | -0.0269 | [-0.0610, +0.0047] | 0.1144 | 0.1667 | [-0.0602, +0.0107] | 0.1389 | 0.1949 |
| roi|sel_edge0_prop_sharp | 6002 | -0.0253 | [-0.0525, +0.0012] | 0.0550 | 0.0955 | [-0.0512, +0.0010] | 0.0653 | 0.1096 |
| roi|sel_edge0_prop_sharp|season=2024-25 | 3123 | -0.0371 | [-0.0736, -0.0042] | 0.0374 | 0.0699 | [-0.0734, +0.0018] | 0.0548 | 0.0952 |
| roi|sel_edge0_prop_sharp|season=2025-26 | 2664 | -0.0157 | [-0.0557, +0.0228] | 0.4318 | 0.4950 | [-0.0514, +0.0233] | 0.4055 | 0.4687 |
| roi|sel_edge0_prop_sharp|season=2026-27 | 215 | 0.0266 | [-0.0957, +0.1467] | 0.6785 | 0.7235 | [-0.1133, +0.1862] | 0.7412 | 0.7804 |
| roi|sel_edge1_prop_sharp | 2440 | -0.0315 | [-0.0674, +0.0080] | 0.1042 | 0.1551 | [-0.0700, +0.0064] | 0.1144 | 0.1667 |
| roi|sel_edge0_side_all | 23931 | -0.0491 | [-0.0623, -0.0366] | 0.0000 | 0.0000 | [-0.0627, -0.0376] | 0.0000 | 0.0000 |
| roi|sel_edge0_prop_retail | 4054 | -0.0269 | [-0.0559, +0.0043] | 0.0872 | 0.1363 | [-0.0609, +0.0058] | 0.1211 | 0.1748 |
| roi|all_under_sharp_price_sharp_fair | 61588 | -0.0607 | [-0.0686, -0.0526] | 0.0000 | 0.0000 | [-0.0686, -0.0520] | 0.0000 | 0.0000 |
| roi|all_under_sharp_price_sharp_fair|season=2024-25 | 29664 | -0.0648 | [-0.0763, -0.0531] | 0.0000 | 0.0000 | [-0.0775, -0.0530] | 0.0000 | 0.0000 |
| roi|all_under_sharp_price_sharp_fair|season=2025-26 | 28351 | -0.0558 | [-0.0683, -0.0433] | 0.0000 | 0.0000 | [-0.0677, -0.0440] | 0.0000 | 0.0000 |
| roi|all_under_sharp_price_sharp_fair|season=2026-27 | 3573 | -0.0647 | [-0.0943, -0.0364] | 0.0000 | 0.0001 | [-0.0864, -0.0401] | 0.0000 | 0.0000 |
| roi|all_under_retail_price_prop_all | 83820 | -0.0519 | [-0.0601, -0.0435] | 0.0000 | 0.0000 | [-0.0609, -0.0436] | 0.0000 | 0.0000 |


## Dec 2026 forward sanity check (zero refit, real Kalshi asks)
`fs_parlay_forward_legs.parquet`, `price_source=kalshi_ask`, Dec 1-16 2026, side NO (under). In this panel `fair == ask` for >99% of rows (no independent vig-free fair), so this is an execution/under-side ROI sanity check only; odds_hist book quotes end before Dec 2026, so sharp/retail de-vig cannot be recomputed on these rows.
| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| fwd_roi|all | 13774 | -0.0275 | [-0.0409, -0.0152] | 0.0000 | 0.0001 | [-0.0411, -0.0128] | 0.0001 | 0.0005 |
| fwd_roi|NBA | 4650 | -0.0365 | [-0.0528, -0.0200] | 0.0000 | 0.0001 | [-0.0493, -0.0169] | 0.0000 | 0.0001 |
| fwd_roi|NCAAB | 8708 | -0.0225 | [-0.0419, -0.0048] | 0.0186 | 0.0393 | [-0.0480, -0.0045] | 0.0474 | 0.0843 |
| fwd_roi|NHL | 416 | -0.0264 | [-0.0789, +0.0299] | 0.3510 | 0.4154 | [-0.0671, +0.0074] | 0.1875 | 0.2464 |

| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |
|---|---:|---:|---|---:|---:|---|---:|---:|
| fwd_resid|all | 13774 | -0.84 | [-1.99, +0.25] | 0.1348 | 0.1904 | [-1.90, +0.35] | 0.1502 | 0.2089 |
| fwd_resid|NBA | 4650 | -1.74 | [-3.13, -0.40] | 0.0152 | 0.0329 | [-2.86, +0.02] | 0.0174 | 0.0372 |
| fwd_resid|NCAAB | 8708 | -0.36 | [-1.89, +1.15] | 0.6471 | 0.6942 | [-2.50, +1.11] | 0.6988 | 0.7414 |
| fwd_resid|NHL | 416 | -1.03 | [-5.83, +4.04] | 0.6798 | 0.7243 | [-4.48, +1.84] | 0.5582 | 0.6164 |


## Multiplicity, frozen evaluation and blind recompute
- Own all-tests BH/Holm table: 619 metrics, 1238 bootstrap tests recorded (game + date cluster p-values for every metric, including discarded variants and forward checks). BH q<=0.05: 613 tests; Holm q<=0.05: 264 tests.
- Frozen evaluator variants (all logged via `frozen_evaluator.py eval`, stake=contract, taker fee):

| variant | n | brier_model | brier_market | roi_post_fee | hit_rate | p_value_roi | eval json |
|---|---:|---:|---:|---:|---:|---:|---|
| headline_all_under_prop_sharp_pooled | 61588 | 0.24519 | 0.24489 | -0.0412 | 0.5264 | 1.0000 | fbq068_eval/headline_all_under_prop_sharp_pooled_metrics.json |
| all_under_prop_all_pooled | 87400 | 0.24415 | 0.24406 | -0.0489 | 0.5251 | 1.0000 | fbq068_eval/all_under_prop_all_pooled_metrics.json |
| all_under_prop_retail_pooled | 83820 | 0.24428 | 0.24414 | -0.0484 | 0.5248 | 1.0000 | fbq068_eval/all_under_prop_retail_pooled_metrics.json |
| all_under_side_specific_all_pooled | 87400 | 0.24526 | 0.24406 | -0.0489 | 0.5251 | 1.0000 | fbq068_eval/all_under_side_specific_all_pooled_metrics.json |
| all_under_shin_all_pooled | 87400 | 0.24412 | 0.24406 | -0.0489 | 0.5251 | 1.0000 | fbq068_eval/all_under_shin_all_pooled_metrics.json |
| all_under_power_all_pooled | 87400 | 0.24413 | 0.24406 | -0.0489 | 0.5251 | 1.0000 | fbq068_eval/all_under_power_all_pooled_metrics.json |
| selected_edge0_prop_sharp_pooled | 6002 | 0.24598 | 0.24576 | -0.0253 | 0.5077 | 0.9740 | fbq068_eval/selected_edge0_prop_sharp_pooled_metrics.json |
| selected_edge0_prop_all_pooled | 3381 | 0.24547 | 0.24559 | -0.0269 | 0.4865 | 0.9301 | fbq068_eval/selected_edge0_prop_all_pooled_metrics.json |
| selected_edge1_prop_sharp_pooled | 2440 | 0.24635 | 0.24568 | -0.0315 | 0.4984 | 0.9510 | fbq068_eval/selected_edge1_prop_sharp_pooled_metrics.json |
| all_under_sharp_price_sharp_fair_pooled | 61588 | 0.24519 | 0.24515 | -0.0607 | 0.5264 | 1.0000 | fbq068_eval/all_under_sharp_price_sharp_fair_pooled_metrics.json |
| all_under_retail_price_prop_all_pooled | 83820 | 0.24423 | 0.24418 | -0.0519 | 0.5248 | 1.0000 | fbq068_eval/all_under_retail_price_prop_all_pooled_metrics.json |
| all_under_prop_sharp_2024-25 | 29664 | 0.24553 | 0.24538 | -0.0461 | 0.5212 | 1.0000 | fbq068_eval/all_under_prop_sharp_2024-25_metrics.json |
| all_under_prop_sharp_2025-26 | 28351 | 0.24568 | 0.24521 | -0.0348 | 0.5286 | 1.0000 | fbq068_eval/all_under_prop_sharp_2025-26_metrics.json |
| all_under_prop_sharp_2026-27 | 3573 | 0.23843 | 0.23838 | -0.0502 | 0.5511 | 1.0000 | fbq068_eval/all_under_prop_sharp_2026-27_metrics.json |
| forward_dec2026_under_all | 13774 | 0.13864 | 0.13864 | -0.0275 | 0.8053 | 1.0000 | fbq068_eval/forward_dec2026_under_all_metrics.json |

- Blind recompute on headline slice (`all_under_prop_sharp_pooled`): PROMOTE_OK (exit 0). Output: `fbq068_blind_recompute.txt`.
- Raw prediction CSV slices were deleted after evaluation per disk hygiene; eval metric JSONs and claims remain.

## Verdict
**NO EDGE**.
Pooled OOS residual (hit_over - fair_over): proportional all-book fair -1.57 pp (game CI [-2.04, -1.11] pp, date CI [-2.04, -1.11] pp, q_date=0.0000); proportional sharp-book fair -1.64 pp (game CI [-2.10, -1.16] pp, date CI [-2.13, -1.17] pp, q_date=0.0000); proportional retail fair -1.58 pp. Sharp-minus-retail paired contrast 0.07 pp (q_date=0.0000). Side-specific de-vig residual -2.05 pp (q_date=0.0000). All-under post-fee proxy ROI -0.0412 (game CI [-0.0486, -0.0330], date CI [-0.0491, -0.0320]); selected edge>0 ROI -0.0253. No EDGE is possible on book-implied proxy prices; no variant shows a robust post-fee positive lower bound with BH q<=0.05 across game- and date-clustered CIs.

## Limitations
- Closing quotes are last pre-commence book snapshots (avg ~1.2-1.5 snapshots per event), not live executable Kalshi asks. Historical prices are book-implied probability proxies; proxy ROI alone cannot earn EDGE.
- Best_pu is the minimum book-implied under probability across matched books at the closing snapshot; it ignores limits, account restrictions, line shopping frictions and book-specific settlement rules.
- Odds_hist book quotes end 2026-04-12 (NBA), 2026-01-04 (NFL), 2026-10-21 (NHL); the Dec 1-16 2026 forward panel cannot be joined to sharp/retail book quotes, so forward check is an execution-only real-ask under ROI with fair==ask.
- Line-height terciles are train-fold cutpoints per stat; full cross book-type x stat x tercile x season cells have small n for some stat-tercile-season combinations.
- Multiple de-vig methods are correlated by construction; all game- and date-clustered bootstrap p-values are corrected together with BH and Holm across every cell and variant tested.

## Five-line summary
1. OOS metric: pooled OOS residual hit_over - fair_over = -1.57 pp for proportional all-book fair (game CI [-2.04, -1.11] pp, date CI [-2.04, -1.11] pp, n=87400, q_date=0.0000) vs -1.64 pp for sharp-book fair (game CI [-2.10, -1.16] pp, date CI [-2.13, -1.17] pp, q_date=0.0000).
2. 95% CI: sharp-minus-retail paired residual contrast 0.07 pp (game CI [0.05, 0.08] pp, date CI [0.04, 0.09] pp, q_date=0.0000); all-under post-fee proxy ROI -0.0412 (date CI [-0.0491, -0.0320]).
3. Mechanism: mean over-side vig asymmetry (vig_over - vig_under under proportional de-vig) is -0.149 pp for sharp books and -0.095 pp for retail books; side-specific de-vig residual -2.05 pp (q_date=0.0000).
4. Verdict: NO EDGE (proxy book prices cannot certify EDGE; BH/Holm over 1238 bootstrap tests).
5. Artifacts: fbq068_sharp_retail_vig_allocation_under_bias.py, fbq068_sharp_retail_vig_allocation_under_bias.md, fbq068_sharp_retail_vig_allocation_under_bias.json, fbq068_eval/ eval JSONs, fbq068_blind_recompute.txt.
