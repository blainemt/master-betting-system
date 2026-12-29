# FBQ-809: EE all-sport boosters T2 — NFL role-locked structural player NO ceilings for blocking tight ends, RB2s and low-aDOT receivers

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, no SQLite opened (derived parquet used), no paid feeds used, no maker-ROI claim. Generated: 2026-12-27T11:31:52.595764Z

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

## 0. Strongest counterargument first

- **The historical 85-98c NO booster band is nearly absent in the OOS test folds.** After real-vig book-contract filtering (overround <= 0.1), Nov 28-29 exclusion and dataset name join, the F1 test fold (2024-25) has **23 85-98c NO legs total (2 role-locked)** and the F2 test fold (2025-26) has **6 total (1 role-locked)**. Almost all 85-98c quotes (502 of 531) come from 2023-24, which is F1's training season. A booster claim cannot be validated on 3 role-locked test-fold legs.
- **Where the band exists (2023-24 training), role-locked NO legs did not beat the ask on average.** Pooled all-history 85-98c band: role-locked n=46 hit 0.8261 vs mean ask 0.8775, fee-adjusted taker ROI -6.92%; non-role placebo n=485 hit 0.7732 vs ask 0.8800 (ROI -13.13%). The high-probability book ceiling already embeds the role.
- **F3 Kalshi NFL player-prop coverage does not exist.** `quote_time_log` has 3,125,146 rows / 69,693 tickers / 22 ET dates globally, but NFL has only ['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL'] (game lines); no KXNFL player-prop series appears. The archived `real_kalshi_combos.jsonl` has only 21 KXNFL rows (7 unique low-cost NO singles at 0.15-0.21, none in 85-98c). Dec-2026 Odds API alternate ladders are **Over-only** (5,424 multi-book groups, 7 ET dates), so no real NO ask exists on the alternate ladder; main-line Under asks top out at 0.7059 (no 85-98c band). Per the pass/fail gate this forces INCONCLUSIVE.

## 1. Data, guardrails and coverage

- **Historical NFL NO panel:** `fs_parlay_legs.parquet` NFL total rows=82,076, translated_main_fair NFL rows=0 (used=0); NO legs in the three markets=41,038; dropped for overround>0.1: 0; Nov 28-29 dropped: 257; dataset join match rate=1.0000; final historical NO legs=40,781; median book overround=0.0676; max ask=0.9804. Dates match `nfl_games.csv` ET gameday 100%.
- **Exact fee and ROI definition:** taker fee = ceil(0.07 * p * (1-p) * 100) / 100 = ceil(7 * p * (1-p)) / 100 dollars per $1 contract; fee-adjusted ROI = sum(hit - ask - fee)/sum(ask + fee), clustered bootstrap CIs on gid and ET date; blowup = loss share = 1 - hit.
- **F3 Dec-2026 book main panel:** groups=1,099, matched outcome legs=1,075, push-excluded=0, final=1,075, games=22, ET dates=7, band 85-98c n=0, max ask=0.7059, median overround=0.0654; after strictly-prior feature match: legs=1075, games=22, dates=7.
- **F3 Dec-2026 alt Over-only panel:** multi-book groups=5,424, matched=5,332, final feature-matched groups=5332, games=22, ET dates=7, outcomes=['OVER'], high-NO-proxy groups (over implied <=0.15)=2,335. No real NO/Under ask; descriptive only.
- **Global F3 audit:** quote_time_log rows=3,125,146, tickers=69,693, snapshots=544, ET dates=22, window=2026-12-03T06:18:05+00:00..2026-12-27T05:42:55+00:00; NFL series rows=147,262, series=['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL'], player-prop series=[]. results.jsonl lines=31,540, settled=31,540, NFL tickers=0. Archived Kalshi receipts: lines=2,173, KXNFL rows=21, prefixes={'KXNFLRECYDS': 21}, unique single tickets with cost=7, side counts={'no': 15, 'None': 6}, cost range=0.15..0.21, band 85-98c=0.
- **Guardrails:** paid-feed snapshots not used; no SQLite opened; no maker-ROI claim; no same-player/naive SGP product used; all features strictly prior (lagged rollups / prior-week box-snap updates); ET slate dates via America/New_York for Odds API commence times; Nov 28-29 excluded.

## 2. Role and veto definitions (strictly prior)

- `role_TE_block`: TE, prior 5-game snap% >= 0.35, prior target share <= 0.10, prior route proxy <= 0.30, >=2 prior games.
- `role_RB2`: RB, prior snap% <= 0.50, prior carries <= 9.0, prior targets <= 3.0, >=2 prior games.
- `role_WR_lowadot`: WR, prior snap% <= 0.70, prior aDOT proxy (receiving air yards / targets) <= 9.0, prior target share <= 0.14, >=2 prior games.
- `veto_usage_jump`: prior-game snap jump >= +0.15, or (receiving) target-share jump >= +0.06 / targets_last >= 2*targets_ewm5+1, or (rush) carries_last >= 2*carries_ewm5+2 / jump >= +5.
- `veto_teammate_vacated`: a same-team, same-position higher-prior-usage teammate showed a collapsed prior-game role (snap <= 0.20, or 0 targets/carries with snap <= 0.50) in the team's previous game; computed only from strictly prior team-game rows.
- `veto_trailing`: team underdog by >= 7 points (`team_spread >= 7`).
- `role_clean`: role_locked and none of the three veto flags.

## 3. Fold coverage and formal 85-98c band

| Fold | Legs | Band 85-98c | Band games | Band dates | Band role-locked | Max ask | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| F1_train_2023-24 | 12,629 | 502 | 148 | 36 | 43 | 0.9010 | tested |
| F1_test_2024-25 | 13,568 | 23 | 16 | 11 | 2 | 0.9804 | INCONCLUSIVE |
| F2_test_2025-26 | 14,584 | 6 | 6 | 6 | 1 | 0.9615 | INCONCLUSIVE |
| F3_book_Dec2026 | 1,075 | 0 | 0 | 0 | 0 | 0.7059 | INCONCLUSIVE_COVERAGE_GATE |
| F3_kalshi_Dec2026 | 0 | 0 | 0 | 0 | 0 | NA | INCONCLUSIVE_COVERAGE_GATE |

Band counts by season/market (85-98c NO):
| Season | Market | Legs | Band n | Band role n | Band hit | Band ask |
|---|---|---:|---:|---:|---:|---:|
| 2023-24 | player_reception_yds | 6,474 | 221 | 15 | 0.7376 | 0.8791 |
| 2023-24 | player_receptions | 3,154 | 194 | 18 | 0.7938 | 0.8772 |
| 2023-24 | player_rush_yds | 3,001 | 87 | 10 | 0.7931 | 0.8777 |
| 2024-25 | player_reception_yds | 6,703 | 0 | 0 | NA | NA |
| 2024-25 | player_receptions | 3,603 | 0 | 0 | NA | NA |
| 2024-25 | player_rush_yds | 3,262 | 23 | 2 | 0.9565 | 0.9065 |
| 2025-26 | player_reception_yds | 7,824 | 2 | 1 | 1.0000 | 0.8819 |
| 2025-26 | player_receptions | 2,976 | 0 | 0 | NA | NA |
| 2025-26 | player_rush_yds | 3,784 | 4 | 0 | 0.7500 | 0.9388 |

## 4. OOS model vs real-vig B1_market_close (F1/F2) and Dec-2026 book B1 (F3 secondary)

| Fold | Variant | n | Games | Dates | Brier model | Brier B1 | dBrier | dLL | CI gid dBrier | CI date dBrier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| F1 | parent | 13,568 | 190 | 49 | 0.2428 | 0.2413 | -0.00156 | -0.00336 | [-0.0036, 0.0004] | [-0.0034, 0.0002] |
| F1 | role_model | 13,568 | 190 | 49 | 0.2443 | 0.2413 | -0.00301 | -0.00656 | [-0.0052, -0.0008] | [-0.0050, -0.0011] |
| F1 | role_plus_cand_zero_stat_rate_prior | 13,568 | 190 | 49 | 0.2445 | 0.2413 | -0.00318 | -0.00694 | [-0.0055, -0.0010] | [-0.0050, -0.0012] |
| F1 | role_plus_cand_prior_tail_prob | 13,568 | 190 | 49 | 0.2443 | 0.2413 | -0.00298 | -0.00658 | [-0.0052, -0.0006] | [-0.0050, -0.0009] |
| F1 | role_plus_cand_opportunity_product | 13,568 | 190 | 49 | 0.2442 | 0.2413 | -0.00296 | -0.00646 | [-0.0050, -0.0009] | [-0.0048, -0.0011] |
| F1 | role_plus_cand_team_route_geometry | 13,568 | 190 | 49 | 0.2443 | 0.2413 | -0.00306 | -0.00666 | [-0.0053, -0.0008] | [-0.0050, -0.0010] |
| F1 | role_plus_cand_role_short_week | 13,568 | 190 | 49 | 0.2447 | 0.2413 | -0.00343 | -0.00748 | [-0.0055, -0.0011] | [-0.0055, -0.0017] |
| F2 | parent | 14,584 | 195 | 48 | 0.2478 | 0.2477 | -0.00016 | -0.00039 | [-0.0021, 0.0016] | [-0.0027, 0.0022] |
| F2 | role_model | 14,584 | 195 | 48 | 0.2484 | 0.2477 | -0.00075 | -0.00168 | [-0.0026, 0.0012] | [-0.0033, 0.0018] |
| F2 | role_plus_cand_zero_stat_rate_prior | 14,584 | 195 | 48 | 0.2484 | 0.2477 | -0.00070 | -0.00159 | [-0.0027, 0.0012] | [-0.0033, 0.0017] |
| F2 | role_plus_cand_prior_tail_prob | 14,584 | 195 | 48 | 0.2484 | 0.2477 | -0.00073 | -0.00167 | [-0.0027, 0.0013] | [-0.0035, 0.0018] |
| F2 | role_plus_cand_opportunity_product | 14,584 | 195 | 48 | 0.2484 | 0.2477 | -0.00076 | -0.00172 | [-0.0027, 0.0013] | [-0.0036, 0.0016] |
| F2 | role_plus_cand_team_route_geometry | 14,584 | 195 | 48 | 0.2485 | 0.2477 | -0.00081 | -0.00179 | [-0.0029, 0.0011] | [-0.0033, 0.0017] |
| F2 | role_plus_cand_role_short_week | 14,584 | 195 | 48 | 0.2485 | 0.2477 | -0.00084 | -0.00188 | [-0.0028, 0.0011] | [-0.0033, 0.0015] |
| F3_book | parent | 1,075 | 22 | 7 | 0.2479 | 0.2453 | -0.00259 | -0.00522 | [-0.0079, 0.0025] | [-0.0129, 0.0014] |
| F3_book | role_model | 1,075 | 22 | 7 | 0.2493 | 0.2453 | -0.00402 | -0.00811 | [-0.0096, 0.0016] | [-0.0144, 0.0000] |
| F3_book | role_plus_cand_zero_stat_rate_prior | 1,075 | 22 | 7 | 0.2492 | 0.2453 | -0.00390 | -0.00787 | [-0.0096, 0.0008] | [-0.0151, 0.0002] |
| F3_book | role_plus_cand_prior_tail_prob | 1,075 | 22 | 7 | 0.2499 | 0.2453 | -0.00457 | -0.00926 | [-0.0107, 0.0015] | [-0.0173, 0.0004] |
| F3_book | role_plus_cand_opportunity_product | 1,075 | 22 | 7 | 0.2501 | 0.2453 | -0.00482 | -0.00985 | [-0.0108, 0.0011] | [-0.0158, -0.0009] |
| F3_book | role_plus_cand_team_route_geometry | 1,075 | 22 | 7 | 0.2492 | 0.2453 | -0.00390 | -0.00786 | [-0.0092, 0.0017] | [-0.0152, 0.0003] |
| F3_book | role_plus_cand_role_short_week | 1,075 | 22 | 7 | 0.2494 | 0.2453 | -0.00409 | -0.00825 | [-0.0093, 0.0015] | [-0.0147, 0.0000] |

- Dual-baseline note: F1/F2 compare only to real-vig book B1_market_close; F3 Kalshi mid is absent (no NFL player-prop series), so the dual-baseline gate cannot pass. F3_book rows are a zero-refit Dec-2026 book secondary check only.

## 5. Booster cell accounting (all available-price NO cells and 85-98c band cells)

Availability panel (all NO asks, test folds F1/F2/F3_book):
| Fold | Cell | n | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI | CI gid | CI date | Blowup | Stake $ | P&L $ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F1 | all_no_realvig | 13,568 | 190 | 49 | 0.5192 | 0.5481 | -0.0288 | 0.0199 | -8.58% | [-0.1122, -0.0598] | [-0.1191, -0.0502] | 0.4808 | 7705.84 | -660.84 |
| F1 | role_locked_all | 1,707 | 174 | 48 | 0.5530 | 0.5446 | 0.0084 | 0.0199 | -2.04% | [-0.0912, 0.0502] | [-0.1017, 0.0494] | 0.4470 | 963.62 | -19.62 |
| F1 | role_minus_usage | 1,454 | 167 | 47 | 0.5481 | 0.5425 | 0.0056 | 0.0199 | -2.55% | [-0.0931, 0.0506] | [-0.1118, 0.0577] | 0.4519 | 817.85 | -20.85 |
| F1 | role_minus_teammate | 1,390 | 168 | 48 | 0.5403 | 0.5453 | -0.0050 | 0.0199 | -4.41% | [-0.1194, 0.0386] | [-0.1374, 0.0332] | 0.4597 | 785.65 | -34.65 |
| F1 | role_minus_trailing | 1,509 | 167 | 47 | 0.5593 | 0.5452 | 0.0141 | 0.0199 | -1.03% | [-0.0919, 0.0678] | [-0.0927, 0.0675] | 0.4407 | 852.77 | -8.77 |
| F1 | role_locked_clean | 1,053 | 146 | 44 | 0.5347 | 0.5435 | -0.0088 | 0.0199 | -5.11% | [-0.1383, 0.0365] | [-0.1338, 0.0473] | 0.4653 | 593.30 | -30.30 |
| F1 | role_TE_block | 251 | 70 | 30 | 0.4741 | 0.5437 | -0.0696 | 0.0200 | -15.89% | [-0.3266, 0.0169] | [-0.3253, -0.0050] | 0.5259 | 141.48 | -22.48 |
| F1 | role_RB2 | 981 | 140 | 46 | 0.5800 | 0.5406 | 0.0394 | 0.0199 | 3.47% | [-0.0574, 0.1241] | [-0.0595, 0.1270] | 0.4200 | 549.92 | 19.08 |
| F1 | role_WR_lowadot | 475 | 101 | 38 | 0.5389 | 0.5532 | -0.0142 | 0.0199 | -5.96% | [-0.1982, 0.0792] | [-0.2435, 0.0952] | 0.4611 | 272.21 | -16.21 |
| F1 | role_TE_receiving | 249 | 69 | 30 | 0.4779 | 0.5438 | -0.0659 | 0.0200 | -15.23% | [-0.3304, 0.0218] | [-0.3270, 0.0128] | 0.5221 | 140.38 | -21.38 |
| F1 | role_WR_receiving | 466 | 101 | 38 | 0.5300 | 0.5507 | -0.0207 | 0.0199 | -7.12% | [-0.2133, 0.0697] | [-0.2484, 0.0699] | 0.4700 | 265.93 | -18.93 |
| F1 | role_RB_rush | 591 | 137 | 44 | 0.6091 | 0.5405 | 0.0686 | 0.0199 | 8.69% | [-0.0371, 0.2085] | [-0.0327, 0.1998] | 0.3909 | 331.21 | 28.79 |
| F1 | placebo_price_matched | 11,704 | 190 | 49 | 0.5168 | 0.5515 | -0.0347 | 0.0199 | -9.54% | [-0.1224, -0.0679] | [-0.1319, -0.0561] | 0.4832 | 6687.09 | -638.09 |
| F2 | all_no_realvig | 14,584 | 195 | 48 | 0.5249 | 0.5364 | -0.0115 | 0.0200 | -5.66% | [-0.0844, -0.0293] | [-0.0792, -0.0343] | 0.4751 | 8114.09 | -459.09 |
| F2 | role_locked_all | 2,064 | 184 | 46 | 0.5266 | 0.5402 | -0.0136 | 0.0200 | -5.99% | [-0.1179, 0.0049] | [-0.1160, -0.0069] | 0.4734 | 1156.30 | -69.30 |
| F2 | role_minus_usage | 1,726 | 179 | 45 | 0.5203 | 0.5405 | -0.0203 | 0.0200 | -7.18% | [-0.1453, 0.0027] | [-0.1351, 0.0030] | 0.4797 | 967.47 | -69.47 |
| F2 | role_minus_teammate | 1,702 | 180 | 45 | 0.5206 | 0.5406 | -0.0201 | 0.0200 | -7.15% | [-0.1449, 0.0017] | [-0.1292, -0.0175] | 0.4794 | 954.20 | -68.20 |
| F2 | role_minus_trailing | 1,781 | 169 | 45 | 0.5239 | 0.5394 | -0.0155 | 0.0200 | -6.35% | [-0.1218, -0.0015] | [-0.1250, 0.0012] | 0.4761 | 996.30 | -63.30 |
| F2 | role_locked_clean | 1,174 | 152 | 43 | 0.5102 | 0.5401 | -0.0299 | 0.0200 | -8.91% | [-0.1790, 0.0001] | [-0.1752, -0.0101] | 0.4898 | 657.57 | -58.57 |
| F2 | role_TE_block | 321 | 82 | 31 | 0.5358 | 0.5440 | -0.0082 | 0.0200 | -5.00% | [-0.2460, 0.1173] | [-0.2023, 0.0940] | 0.4642 | 181.05 | -9.05 |
| F2 | role_RB2 | 1,122 | 156 | 45 | 0.5258 | 0.5386 | -0.0127 | 0.0200 | -5.86% | [-0.1475, 0.0337] | [-0.1567, 0.0454] | 0.4742 | 626.73 | -36.73 |
| F2 | role_WR_lowadot | 621 | 110 | 37 | 0.5233 | 0.5412 | -0.0179 | 0.0200 | -6.75% | [-0.1939, 0.0596] | [-0.1774, 0.0430] | 0.4767 | 348.51 | -23.51 |
| F2 | role_TE_receiving | 321 | 82 | 31 | 0.5358 | 0.5440 | -0.0082 | 0.0200 | -5.00% | [-0.2334, 0.1425] | [-0.2068, 0.0907] | 0.4642 | 181.05 | -9.05 |
| F2 | role_WR_receiving | 598 | 110 | 37 | 0.5234 | 0.5412 | -0.0178 | 0.0200 | -6.73% | [-0.1948, 0.0534] | [-0.1716, 0.0518] | 0.4766 | 335.60 | -22.60 |
| F2 | role_RB_rush | 668 | 149 | 45 | 0.5284 | 0.5300 | -0.0016 | 0.0200 | -3.93% | [-0.1618, 0.0853] | [-0.1824, 0.1003] | 0.4716 | 367.42 | -14.42 |
| F2 | placebo_price_matched | 12,482 | 195 | 48 | 0.5244 | 0.5355 | -0.0111 | 0.0200 | -5.59% | [-0.0884, -0.0277] | [-0.0847, -0.0305] | 0.4756 | 6933.61 | -387.61 |
| F3_book | all_no_realvig | 1,075 | 22 | 7 | 0.4912 | 0.5255 | -0.0344 | 0.0200 | -9.97% | [-0.1630, -0.0232] | [-0.2268, -0.0090] | 0.5088 | 586.46 | -58.46 |
| F3_book | role_locked_all | 174 | 21 | 7 | 0.4253 | 0.5225 | -0.0972 | 0.0200 | -21.60% | [-0.3764, -0.0871] | [-0.4338, -0.0608] | 0.5747 | 94.39 | -20.39 |
| F3_book | role_minus_usage | 154 | 21 | 7 | 0.4286 | 0.5214 | -0.0928 | 0.0200 | -20.84% | [-0.3928, -0.0223] | [-0.4578, 0.0665] | 0.5714 | 83.37 | -17.37 |
| F3_book | role_minus_teammate | 142 | 21 | 7 | 0.4437 | 0.5235 | -0.0798 | 0.0200 | -18.36% | [-0.3383, -0.0288] | [-0.4505, -0.0030] | 0.5563 | 77.17 | -14.17 |
| F3_book | role_minus_trailing | 147 | 21 | 7 | 0.4286 | 0.5225 | -0.0939 | 0.0200 | -21.00% | [-0.3715, -0.0500] | [-0.5458, -0.0444] | 0.5714 | 79.75 | -16.75 |
| F3_book | role_locked_clean | 103 | 20 | 7 | 0.4369 | 0.5218 | -0.0849 | 0.0200 | -19.36% | [-0.4137, 0.0643] | [-0.5654, 0.1402] | 0.5631 | 55.80 | -10.80 |
| F3_book | role_TE_block | 39 | 13 | 6 | 0.4615 | 0.5185 | -0.0570 | 0.0200 | -14.30% | [-0.5138, 0.2861] | [-0.6327, 0.3450] | 0.5385 | 21.00 | -3.00 |
| F3_book | role_RB2 | 89 | 19 | 7 | 0.5056 | 0.5251 | -0.0194 | 0.0200 | -7.24% | [-0.2753, 0.1218] | [-0.2420, 0.0609] | 0.4944 | 48.51 | -3.51 |
| F3_book | role_WR_lowadot | 46 | 11 | 5 | 0.2391 | 0.5208 | -0.2816 | 0.0200 | -55.78% | [-0.8111, -0.2761] | [-0.7853, -0.3958] | 0.7609 | 24.88 | -13.88 |
| F3_book | role_TE_receiving | 39 | 13 | 6 | 0.4615 | 0.5185 | -0.0570 | 0.0200 | -14.30% | [-0.5152, 0.2131] | [-0.6345, 0.3073] | 0.5385 | 21.00 | -3.00 |
| F3_book | role_WR_receiving | 44 | 11 | 5 | 0.2045 | 0.5202 | -0.3157 | 0.0200 | -62.14% | [-0.8803, -0.3027] | [-0.7751, -0.4677] | 0.7955 | 23.77 | -14.77 |
| F3_book | role_RB_rush | 48 | 19 | 7 | 0.5208 | 0.5233 | -0.0025 | 0.0200 | -4.14% | [-0.2899, 0.2408] | [-0.3000, 0.2156] | 0.4792 | 26.08 | -1.08 |
| F3_book | placebo_price_matched | 889 | 22 | 7 | 0.5084 | 0.5259 | -0.0174 | 0.0200 | -6.86% | [-0.1443, 0.0130] | [-0.2072, 0.0349] | 0.4916 | 485.27 | -33.27 |

85-98c band cells (test folds plus pooled all-history descriptive; pooled includes 2023-24 training):
| Fold | Cell | n | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI | CI gid | CI date | Blowup | Stake $ | P&L $ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F1_band | all_no_realvig | 23 | 16 | 11 | 0.9565 | 0.9065 | 0.0501 | 0.0100 | 4.37% | [-0.0576, 0.1046] | [-0.0891, 0.1018] | 0.0435 | 21.08 | 0.92 |
| F1_band | role_locked_all | 2 | 2 | 1 | 1.0000 | 0.9391 | 0.0609 | 0.0100 | 5.36% | NA | NA | 0.0000 | 1.90 | 0.10 |
| F1_band | role_minus_usage | 2 | 2 | 1 | 1.0000 | 0.9391 | 0.0609 | 0.0100 | 5.36% | NA | NA | 0.0000 | 1.90 | 0.10 |
| F1_band | role_minus_teammate | 2 | 2 | 1 | 1.0000 | 0.9391 | 0.0609 | 0.0100 | 5.36% | NA | NA | 0.0000 | 1.90 | 0.10 |
| F1_band | role_minus_trailing | 2 | 2 | 1 | 1.0000 | 0.9391 | 0.0609 | 0.0100 | 5.36% | NA | NA | 0.0000 | 1.90 | 0.10 |
| F1_band | role_locked_clean | 2 | 2 | 1 | 1.0000 | 0.9391 | 0.0609 | 0.0100 | 5.36% | NA | NA | 0.0000 | 1.90 | 0.10 |
| F1_band | role_WR_lowadot | 2 | 2 | 1 | 1.0000 | 0.9391 | 0.0609 | 0.0100 | 5.36% | NA | NA | 0.0000 | 1.90 | 0.10 |
| F2_band | all_no_realvig | 6 | 6 | 6 | 0.8333 | 0.9198 | -0.0865 | 0.0100 | -10.38% | [-0.4772, 0.1080] | [-0.4713, 0.1081] | 0.1667 | 5.58 | -0.58 |
| F2_band | role_locked_all | 1 | 1 | 1 | 1.0000 | 0.8750 | 0.1250 | 0.0100 | 12.99% | NA | NA | 0.0000 | 0.89 | 0.11 |
| F2_band | role_minus_usage | 1 | 1 | 1 | 1.0000 | 0.8750 | 0.1250 | 0.0100 | 12.99% | NA | NA | 0.0000 | 0.89 | 0.11 |
| F2_band | role_minus_teammate | 1 | 1 | 1 | 1.0000 | 0.8750 | 0.1250 | 0.0100 | 12.99% | NA | NA | 0.0000 | 0.89 | 0.11 |
| F2_band | role_minus_trailing | 1 | 1 | 1 | 1.0000 | 0.8750 | 0.1250 | 0.0100 | 12.99% | NA | NA | 0.0000 | 0.89 | 0.11 |
| F2_band | role_locked_clean | 1 | 1 | 1 | 1.0000 | 0.8750 | 0.1250 | 0.0100 | 12.99% | NA | NA | 0.0000 | 0.89 | 0.11 |
| F2_band | role_RB2 | 1 | 1 | 1 | 1.0000 | 0.8750 | 0.1250 | 0.0100 | 12.99% | NA | NA | 0.0000 | 0.89 | 0.11 |
| ALL_HIST_BAND_DESCRIPTIVE | all_no_realvig | 531 | 170 | 53 | 0.7778 | 0.8798 | -0.1020 | 0.0100 | -12.59% | [-0.1694, -0.0853] | [-0.1593, -0.0953] | 0.2222 | 472.49 | -59.49 |
| ALL_HIST_BAND_DESCRIPTIVE | role_locked_all | 46 | 41 | 24 | 0.8261 | 0.8775 | -0.0514 | 0.0100 | -6.92% | [-0.2004, 0.0508] | [-0.1925, 0.0273] | 0.1739 | 40.83 | -2.83 |
| ALL_HIST_BAND_DESCRIPTIVE | role_minus_usage | 38 | 34 | 21 | 0.8158 | 0.8771 | -0.0613 | 0.0100 | -8.04% | [-0.2366, 0.0468] | [-0.2340, 0.0289] | 0.1842 | 33.71 | -2.71 |
| ALL_HIST_BAND_DESCRIPTIVE | role_minus_teammate | 42 | 38 | 24 | 0.8333 | 0.8786 | -0.0453 | 0.0100 | -6.22% | [-0.2035, 0.0505] | [-0.1942, 0.0365] | 0.1667 | 37.32 | -2.32 |
| ALL_HIST_BAND_DESCRIPTIVE | role_minus_trailing | 42 | 39 | 23 | 0.8333 | 0.8784 | -0.0451 | 0.0100 | -6.20% | [-0.1970, 0.0522] | [-0.1825, 0.0379] | 0.1667 | 37.31 | -2.31 |
| ALL_HIST_BAND_DESCRIPTIVE | role_locked_clean | 32 | 30 | 20 | 0.8125 | 0.8792 | -0.0667 | 0.0100 | -8.63% | [-0.2489, 0.0561] | [-0.2393, 0.0480] | 0.1875 | 28.45 | -2.45 |
| ALL_HIST_BAND_DESCRIPTIVE | role_TE_block | 10 | 10 | 9 | 0.8000 | 0.8739 | -0.0739 | 0.0100 | -9.49% | [-0.4377, 0.1391] | [-0.3801, 0.1372] | 0.2000 | 8.84 | -0.84 |
| ALL_HIST_BAND_DESCRIPTIVE | role_RB2 | 16 | 15 | 10 | 0.7500 | 0.8770 | -0.1270 | 0.0100 | -15.44% | [-0.4013, 0.0590] | [-0.3470, 0.0470] | 0.2500 | 14.19 | -2.19 |
| ALL_HIST_BAND_DESCRIPTIVE | role_WR_lowadot | 20 | 18 | 14 | 0.9000 | 0.8798 | 0.0202 | 0.0100 | 1.15% | [-0.1369, 0.1288] | [-0.1515, 0.1283] | 0.1000 | 17.80 | 0.20 |
| ALL_HIST_BAND_DESCRIPTIVE | role_TE_receiving | 9 | 9 | 8 | 0.7778 | 0.8718 | -0.0940 | 0.0100 | -11.79% | [-0.3772, 0.1429] | [-0.5003, 0.1422] | 0.2222 | 7.94 | -0.94 |
| ALL_HIST_BAND_DESCRIPTIVE | role_WR_receiving | 18 | 16 | 13 | 0.8889 | 0.8732 | 0.0157 | 0.0100 | 0.64% | [-0.1843, 0.1345] | [-0.1713, 0.1327] | 0.1111 | 15.90 | 0.10 |
| ALL_HIST_BAND_DESCRIPTIVE | role_RB_rush | 9 | 9 | 6 | 0.7778 | 0.8777 | -0.1000 | 0.0100 | -12.39% | [-0.3819, 0.1361] | [-0.4429, 0.1383] | 0.2222 | 7.99 | -0.99 |
| ALL_HIST_BAND_DESCRIPTIVE | placebo_price_matched | 482 | 168 | 52 | 0.7739 | 0.8799 | -0.1060 | 0.0100 | -13.04% | [-0.1794, -0.0869] | [-0.1688, -0.0961] | 0.2261 | 428.93 | -55.93 |

## 6. Veto diagnostics (unvetoed vs vetoed vs removed; blowup = loss share)

| Fold | Base cell | Veto | Unv n | Unv hit | Unv ROI | Unv blowup | Vet n | Vet hit | Vet ROI | Vet blowup | Rem n | Rem hit | Rem ROI | Rem blowup | Removed share | p blowup | p ROI two | p ROI not lower | Net ROI delta | ROI diff kept-rem | Blowup diff rem-kept |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | role_locked | usage_jump | 1707 | 0.5530 | -2.04% | 0.4470 | 1454 | 0.5481 | -2.55% | 0.4519 | 253 | 0.5810 | 0.85% | 0.4190 | 14.82% | 0.4815 | 0.6873 | 0.6793 | -0.51% | -3.39% | -0.0329 |
| F1 | role_locked | teammate_vacated | 1707 | 0.5530 | -2.04% | 0.4470 | 1390 | 0.5403 | -4.41% | 0.4597 | 317 | 0.6088 | 8.45% | 0.3912 | 18.57% | 0.2338 | 0.1878 | 0.9281 | -2.38% | -12.86% | -0.0685 |
| F1 | role_locked | trailing_script | 1707 | 0.5530 | -2.04% | 0.4470 | 1509 | 0.5593 | -1.03% | 0.4407 | 198 | 0.5051 | -9.78% | 0.4949 | 11.60% | 0.4156 | 0.4675 | 0.2338 | 1.01% | 8.75% | 0.0543 |
| F1 | role_locked | any_clean | 1707 | 0.5530 | -2.04% | 0.4470 | 1053 | 0.5347 | -5.11% | 0.4653 | 654 | 0.5826 | 2.89% | 0.4174 | 38.31% | 0.2478 | 0.3137 | 0.8941 | -3.07% | -7.99% | -0.0479 |
| F1 | role_TE_block | usage_jump | 251 | 0.4741 | -15.89% | 0.5259 | 218 | 0.4817 | -14.18% | 0.5183 | 33 | 0.4242 | -26.81% | 0.5758 | 13.15% | 0.6633 | 0.6254 | 0.3127 | 1.71% | 12.62% | 0.0574 |
| F1 | role_TE_block | teammate_vacated | 251 | 0.4741 | -15.89% | 0.5259 | 235 | 0.4596 | -18.46% | 0.5404 | 16 | 0.6875 | 21.87% | 0.3125 | 6.37% | 0.2857 | 0.2637 | 0.8871 | -2.57% | -40.34% | -0.2279 |
| F1 | role_TE_block | trailing_script | 251 | 0.4741 | -15.89% | 0.5259 | 222 | 0.4865 | -13.88% | 0.5135 | 29 | 0.3793 | -31.60% | 0.6207 | 11.55% | 0.5435 | 0.5195 | 0.2597 | 2.01% | 17.72% | 0.1072 |
| F1 | role_TE_block | any_clean | 251 | 0.4741 | -15.89% | 0.5259 | 181 | 0.4917 | -12.62% | 0.5083 | 70 | 0.4286 | -24.30% | 0.5714 | 27.89% | 0.6434 | 0.6813 | 0.3407 | 3.27% | 11.68% | 0.0631 |
| F1 | role_RB2 | usage_jump | 981 | 0.5800 | 3.47% | 0.4200 | 855 | 0.5719 | 2.32% | 0.4281 | 126 | 0.6349 | 11.12% | 0.3651 | 12.84% | 0.3896 | 0.5115 | 0.7742 | -1.15% | -8.80% | -0.0630 |
| F1 | role_RB2 | teammate_vacated | 981 | 0.5800 | 3.47% | 0.4200 | 738 | 0.5637 | 0.55% | 0.4363 | 243 | 0.6296 | 12.34% | 0.3704 | 24.77% | 0.3556 | 0.3756 | 0.9081 | -2.92% | -11.79% | -0.0659 |
| F1 | role_RB2 | trailing_script | 981 | 0.5800 | 3.47% | 0.4200 | 880 | 0.5773 | 3.06% | 0.4227 | 101 | 0.6040 | 7.02% | 0.3960 | 10.30% | 0.7952 | 0.8372 | 0.5834 | -0.41% | -3.96% | -0.0267 |
| F1 | role_RB2 | any_clean | 981 | 0.5800 | 3.47% | 0.4200 | 580 | 0.5431 | -2.63% | 0.4569 | 401 | 0.6334 | 12.19% | 0.3666 | 40.88% | 0.1598 | 0.1518 | 0.9500 | -6.10% | -14.82% | -0.0903 |
| F1 | role_WR_lowadot | usage_jump | 475 | 0.5389 | -5.96% | 0.4611 | 381 | 0.5328 | -6.70% | 0.4672 | 94 | 0.5638 | -3.01% | 0.4362 | 19.79% | 0.7832 | 0.8052 | 0.6444 | -0.74% | -3.68% | -0.0310 |
| F1 | role_WR_lowadot | teammate_vacated | 475 | 0.5389 | -5.96% | 0.4611 | 417 | 0.5444 | -5.21% | 0.4556 | 58 | 0.5000 | -11.43% | 0.5000 | 12.21% | 0.7373 | 0.7532 | 0.3766 | 0.75% | 6.22% | 0.0444 |
| F1 | role_WR_lowadot | trailing_script | 475 | 0.5389 | -5.96% | 0.4611 | 407 | 0.5602 | -2.75% | 0.4398 | 68 | 0.4118 | -25.85% | 0.5882 | 14.32% | 0.3477 | 0.4296 | 0.2148 | 3.20% | 23.10% | 0.1484 |
| F1 | role_WR_lowadot | any_clean | 475 | 0.5389 | -5.96% | 0.4611 | 292 | 0.5445 | -5.32% | 0.4555 | 183 | 0.5301 | -6.98% | 0.4699 | 38.53% | 0.8871 | 0.9471 | 0.4735 | 0.63% | 1.66% | 0.0145 |
| F2 | role_locked | usage_jump | 2064 | 0.5266 | -5.99% | 0.4734 | 1726 | 0.5203 | -7.18% | 0.4797 | 338 | 0.5592 | 0.09% | 0.4408 | 16.38% | 0.4775 | 0.4376 | 0.7882 | -1.19% | -7.27% | -0.0389 |
| F2 | role_locked | teammate_vacated | 2064 | 0.5266 | -5.99% | 0.4734 | 1702 | 0.5206 | -7.15% | 0.4794 | 362 | 0.5552 | -0.54% | 0.4448 | 17.54% | 0.4456 | 0.4675 | 0.8152 | -1.15% | -6.61% | -0.0347 |
| F2 | role_locked | trailing_script | 2064 | 0.5266 | -5.99% | 0.4734 | 1781 | 0.5239 | -6.35% | 0.4761 | 283 | 0.5442 | -3.75% | 0.4558 | 13.71% | 0.7732 | 0.7772 | 0.6154 | -0.36% | -2.61% | -0.0203 |
| F2 | role_locked | any_clean | 2064 | 0.5266 | -5.99% | 0.4734 | 1174 | 0.5102 | -8.91% | 0.4898 | 890 | 0.5483 | -2.15% | 0.4517 | 43.12% | 0.3636 | 0.3696 | 0.8242 | -2.91% | -6.75% | -0.0381 |
| F2 | role_TE_block | usage_jump | 321 | 0.5358 | -5.00% | 0.4642 | 265 | 0.5094 | -9.67% | 0.4906 | 56 | 0.6607 | 17.13% | 0.3393 | 17.45% | 0.2957 | 0.2857 | 0.8621 | -4.68% | -26.80% | -0.1513 |
| F2 | role_TE_block | teammate_vacated | 321 | 0.5358 | -5.00% | 0.4642 | 299 | 0.5418 | -4.07% | 0.4582 | 22 | 0.4545 | -17.93% | 0.5455 | 6.85% | 0.6633 | 0.6713 | 0.3357 | 0.93% | 13.86% | 0.0873 |
| F2 | role_TE_block | trailing_script | 321 | 0.5358 | -5.00% | 0.4642 | 279 | 0.5054 | -10.05% | 0.4946 | 42 | 0.7381 | 27.63% | 0.2619 | 13.08% | 0.0979 | 0.1578 | 0.9431 | -5.06% | -37.69% | -0.2327 |
| F2 | role_TE_block | any_clean | 321 | 0.5358 | -5.00% | 0.4642 | 207 | 0.4831 | -14.10% | 0.5169 | 114 | 0.6316 | 11.39% | 0.3684 | 35.51% | 0.1459 | 0.1898 | 0.9171 | -9.10% | -25.49% | -0.1485 |
| F2 | role_RB2 | usage_jump | 1122 | 0.5258 | -5.86% | 0.4742 | 989 | 0.5258 | -5.95% | 0.4742 | 133 | 0.5263 | -5.20% | 0.4737 | 11.85% | 0.9890 | 0.9670 | 0.5225 | -0.09% | -0.75% | -0.0005 |
| F2 | role_RB2 | teammate_vacated | 1122 | 0.5258 | -5.86% | 0.4742 | 871 | 0.5075 | -9.22% | 0.4925 | 251 | 0.5896 | 5.84% | 0.4104 | 22.37% | 0.1818 | 0.1618 | 0.9331 | -3.36% | -15.06% | -0.0822 |
| F2 | role_RB2 | trailing_script | 1122 | 0.5258 | -5.86% | 0.4742 | 957 | 0.5246 | -6.10% | 0.4754 | 165 | 0.5333 | -4.47% | 0.4667 | 14.71% | 0.8711 | 0.9251 | 0.5445 | -0.24% | -1.63% | -0.0088 |
| F2 | role_RB2 | any_clean | 1122 | 0.5258 | -5.86% | 0.4742 | 632 | 0.4984 | -11.02% | 0.5016 | 490 | 0.5612 | 0.84% | 0.4388 | 43.67% | 0.2218 | 0.1698 | 0.9171 | -5.16% | -11.86% | -0.0628 |
| F2 | role_WR_lowadot | usage_jump | 621 | 0.5233 | -6.75% | 0.4767 | 472 | 0.5148 | -8.34% | 0.4852 | 149 | 0.5503 | -1.68% | 0.4497 | 23.99% | 0.7373 | 0.7632 | 0.6663 | -1.59% | -6.66% | -0.0355 |
| F2 | role_WR_lowadot | teammate_vacated | 621 | 0.5233 | -6.75% | 0.4767 | 532 | 0.5301 | -5.51% | 0.4699 | 89 | 0.4831 | -14.13% | 0.5169 | 14.33% | 0.7093 | 0.6933 | 0.3467 | 1.24% | 8.62% | 0.0469 |
| F2 | role_WR_lowadot | trailing_script | 621 | 0.5233 | -6.75% | 0.4767 | 545 | 0.5321 | -4.90% | 0.4679 | 76 | 0.4605 | -19.70% | 0.5395 | 12.24% | 0.6074 | 0.4615 | 0.2308 | 1.85% | 14.81% | 0.0716 |
| F2 | role_WR_lowadot | any_clean | 621 | 0.5233 | -6.75% | 0.4767 | 335 | 0.5493 | -1.68% | 0.4507 | 286 | 0.4930 | -12.63% | 0.5070 | 46.05% | 0.4515 | 0.3816 | 0.1908 | 5.07% | 10.95% | 0.0562 |
| F3_book | role_locked | usage_jump | 174 | 0.4253 | -21.60% | 0.5747 | 154 | 0.4286 | -20.84% | 0.5714 | 20 | 0.4000 | -27.38% | 0.6000 | 11.49% | 0.8032 | 0.8372 | 0.4186 | 0.76% | 6.54% | 0.0286 |
| F3_book | role_locked | teammate_vacated | 174 | 0.4253 | -21.60% | 0.5747 | 142 | 0.4437 | -18.36% | 0.5563 | 32 | 0.3438 | -36.11% | 0.6562 | 18.39% | 0.4116 | 0.4316 | 0.2158 | 3.24% | 17.75% | 0.0999 |
| F3_book | role_locked | trailing_script | 174 | 0.4253 | -21.60% | 0.5747 | 147 | 0.4286 | -21.00% | 0.5714 | 27 | 0.4074 | -24.86% | 0.5926 | 15.52% | 0.8192 | 0.8152 | 0.4076 | 0.60% | 3.86% | 0.0212 |
| F3_book | role_locked | any_clean | 174 | 0.4253 | -21.60% | 0.5747 | 103 | 0.4369 | -19.36% | 0.5631 | 71 | 0.4085 | -24.84% | 0.5915 | 40.80% | 0.7872 | 0.8072 | 0.4036 | 2.24% | 5.48% | 0.0284 |
| F3_book | role_TE_block | usage_jump | 39 | 0.4615 | -14.30% | 0.5385 | 34 | 0.4706 | -12.44% | 0.5294 | 5 | 0.4000 | -26.72% | 0.6000 | 12.82% | 0.9850 | 0.8931 | 0.4466 | 1.86% | 14.28% | 0.0706 |
| F3_book | role_TE_block | trailing_script | 39 | 0.4615 | -14.30% | 0.5385 | 33 | 0.3636 | -32.65% | 0.6364 | 6 | 1.0000 | 88.34% | 0.0000 | 15.38% | 0.0020 | 0.0160 | 0.9970 | -18.35% | -120.99% | -0.6364 |
| F3_book | role_TE_block | any_clean | 39 | 0.4615 | -14.30% | 0.5385 | 26 | 0.3846 | -28.76% | 0.6154 | 13 | 0.6154 | 14.87% | 0.3846 | 33.33% | 0.7013 | 0.7433 | 0.7592 | -14.47% | -43.64% | -0.2308 |
| F3_book | role_RB2 | usage_jump | 89 | 0.5056 | -7.24% | 0.4944 | 82 | 0.4756 | -12.78% | 0.5244 | 7 | 0.8571 | 58.03% | 0.1429 | 7.87% | 0.5275 | 0.5455 | 0.7642 | -5.54% | -70.81% | -0.3815 |
| F3_book | role_RB2 | teammate_vacated | 89 | 0.5056 | -7.24% | 0.4944 | 73 | 0.5205 | -4.58% | 0.4795 | 16 | 0.4375 | -19.41% | 0.5625 | 17.98% | 0.8052 | 0.6873 | 0.3437 | 2.66% | 14.83% | 0.0830 |
| F3_book | role_RB2 | trailing_script | 89 | 0.5056 | -7.24% | 0.4944 | 80 | 0.5250 | -3.67% | 0.4750 | 9 | 0.3333 | -38.93% | 0.6667 | 10.11% | 0.5574 | 0.5874 | 0.2937 | 3.57% | 35.27% | 0.1917 |
| F3_book | role_RB2 | any_clean | 89 | 0.5056 | -7.24% | 0.4944 | 59 | 0.4915 | -9.95% | 0.5085 | 30 | 0.5333 | -1.89% | 0.4667 | 33.71% | 0.7912 | 0.8212 | 0.7043 | -2.71% | -8.06% | -0.0418 |
| F3_book | role_WR_lowadot | usage_jump | 46 | 0.2391 | -55.78% | 0.7609 | 38 | 0.2895 | -46.04% | 0.7105 | 8 | 0.0000 | -100.00% | 1.0000 | 17.39% | 0.2198 | 0.1998 | 0.0999 | 9.74% | 53.96% | 0.2895 |
| F3_book | role_WR_lowadot | teammate_vacated | 46 | 0.2391 | -55.78% | 0.7609 | 32 | 0.2188 | -59.75% | 0.7812 | 14 | 0.2857 | -46.54% | 0.7143 | 30.43% | 0.6613 | 0.5015 | 0.9560 | -3.97% | -13.21% | -0.0670 |
| F3_book | role_WR_lowadot | trailing_script | 46 | 0.2391 | -55.78% | 0.7609 | 34 | 0.2647 | -50.91% | 0.7353 | 12 | 0.1667 | -69.42% | 0.8333 | 26.09% | 0.5135 | 0.4835 | 0.2418 | 4.87% | 18.51% | 0.0980 |
| F3_book | role_WR_lowadot | any_clean | 46 | 0.2391 | -55.78% | 0.7609 | 18 | 0.3333 | -37.25% | 0.6667 | 28 | 0.1786 | -67.35% | 0.8214 | 60.87% | 0.3237 | 0.2897 | 0.1449 | 18.53% | 30.09% | 0.1548 |
| ALL_HIST_BAND_DESCRIPTIVE | role_locked | usage_jump | 46 | 0.8261 | -6.92% | 0.1739 | 38 | 0.8158 | -8.04% | 0.1842 | 8 | 0.8750 | -1.62% | 0.1250 | 17.39% | 0.6174 | 0.5794 | 0.7223 | -1.12% | -6.42% | -0.0592 |
| ALL_HIST_BAND_DESCRIPTIVE | role_locked | teammate_vacated | 46 | 0.8261 | -6.92% | 0.1739 | 42 | 0.8333 | -6.22% | 0.1667 | 4 | 0.7500 | -14.40% | 0.2500 | 8.70% | 0.8691 | 0.8691 | 0.4346 | 0.70% | 8.18% | 0.0833 |
| ALL_HIST_BAND_DESCRIPTIVE | role_locked | trailing_script | 46 | 0.8261 | -6.92% | 0.1739 | 42 | 0.8333 | -6.20% | 0.1667 | 4 | 0.7500 | -14.57% | 0.2500 | 8.70% | 0.8472 | 0.9111 | 0.4555 | 0.72% | 8.36% | 0.0833 |
| ALL_HIST_BAND_DESCRIPTIVE | role_locked | any_clean | 46 | 0.8261 | -6.92% | 0.1739 | 32 | 0.8125 | -8.63% | 0.1875 | 14 | 0.8571 | -3.01% | 0.1429 | 30.43% | 0.6933 | 0.6354 | 0.6963 | -1.70% | -5.62% | -0.0446 |
| ALL_HIST_BAND_DESCRIPTIVE | role_TE_block | any_clean | 10 | 0.8000 | -9.49% | 0.2000 | 7 | 0.7143 | -19.14% | 0.2857 | 3 | 1.0000 | 12.98% | 0.0000 | 30.00% | 0.2517 | 0.1798 | 0.9221 | -9.65% | -32.13% | -0.2857 |
| ALL_HIST_BAND_DESCRIPTIVE | role_RB2 | usage_jump | 16 | 0.7500 | -15.44% | 0.2500 | 12 | 0.7500 | -15.43% | 0.2500 | 4 | 0.7500 | -15.49% | 0.2500 | 25.00% | 0.9750 | 0.9211 | 0.5564 | 0.01% | 0.06% | 0.0000 |
| ALL_HIST_BAND_DESCRIPTIVE | role_RB2 | any_clean | 16 | 0.7500 | -15.44% | 0.2500 | 11 | 0.7273 | -18.11% | 0.2727 | 5 | 0.8000 | -9.54% | 0.2000 | 31.25% | 0.7073 | 0.6434 | 0.6993 | -2.67% | -8.58% | -0.0727 |
| ALL_HIST_BAND_DESCRIPTIVE | role_WR_lowadot | usage_jump | 20 | 0.9000 | 1.15% | 0.1000 | 17 | 0.8824 | -0.88% | 0.1176 | 3 | 1.0000 | 12.68% | 0.0000 | 15.00% | 0.2418 | 0.1878 | 0.9491 | -2.03% | -13.56% | -0.1176 |
| ALL_HIST_BAND_DESCRIPTIVE | role_WR_lowadot | any_clean | 20 | 0.9000 | 1.15% | 0.1000 | 14 | 0.9286 | 3.99% | 0.0714 | 6 | 0.8333 | -5.57% | 0.1667 | 30.00% | 0.8711 | 0.8152 | 0.4076 | 2.84% | 9.56% | 0.0952 |

## 7. Price-matched NFL NO placebo

| Fold | Cell | n | Games | Dates | Hit | Ask | Hit-ask | Fee | ROI | CI gid | CI date | Blowup | Stake $ | P&L $ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F1 | placebo_price_matched | 11,704 | 190 | 49 | 0.5168 | 0.5515 | -0.0347 | 0.0199 | -9.54% | [-0.1224, -0.0679] | [-0.1319, -0.0561] | 0.4832 | 6687.09 | -638.09 |
| F2 | placebo_price_matched | 12,482 | 195 | 48 | 0.5244 | 0.5355 | -0.0111 | 0.0200 | -5.59% | [-0.0884, -0.0277] | [-0.0847, -0.0305] | 0.4756 | 6933.61 | -387.61 |
| F3_book | placebo_price_matched | 889 | 22 | 7 | 0.5084 | 0.5259 | -0.0174 | 0.0200 | -6.86% | [-0.1443, 0.0130] | [-0.2072, 0.0349] | 0.4916 | 485.27 | -33.27 |
| ALL_HIST_BAND_DESCRIPTIVE | placebo_price_matched | 482 | 168 | 52 | 0.7739 | 0.8799 | -0.1060 | 0.0100 | -13.04% | [-0.1794, -0.0869] | [-0.1688, -0.0961] | 0.2261 | 428.93 | -55.93 |

Placebo tests (role_locked_clean minus price-matched non-role in same fold/market/5c ask bin):
| Test | n | Effect | p_cons | q_BH |
|---|---:|---:|---:|---:|
| PLACEBO|F1|role_clean_minus_price_matched|hit_diff | 12,757 | 0.01783 | 0.5435 | 0.9774 |
| PLACEBO|F1|role_clean_minus_price_matched|roi_diff | 12,757 | 0.04435 | 0.3357 | 0.8630 |
| PLACEBO|F2|role_clean_minus_price_matched|hit_diff | 13,656 | -0.01421 | 0.6034 | 1.0000 |
| PLACEBO|F2|role_clean_minus_price_matched|roi_diff | 13,656 | -0.03316 | 0.4975 | 0.9760 |
| PLACEBO|F3_book|role_clean_minus_price_matched|hit_diff | 992 | -0.07154 | 0.2837 | 0.7818 |
| PLACEBO|F3_book|role_clean_minus_price_matched|roi_diff | 992 | -0.12504 | 0.3377 | 0.8630 |

## 8. F3 Dec-2026 panels and archived Kalshi size

- **F3 Kalshi player-prop coverage:** 0 NFL player-prop quote rows/dates in quote_time_log; archived `real_kalshi_combos.jsonl` has 21 KXNFL rows (7 unique singles, costs 0.15-0.21, 0 in 85-98c), no outcomes. Coverage gate (15+ ET dates / 23k+ legs) fails; no F3 Kalshi ROI/EDGE claim.
- **F3 book main two-way:** 1,075 feature-matched real-ask NO legs, 7 ET dates, ask max 0.7059, 85-98c band n=0. Secondary zero-refit table in section 5; not a Kalshi dual-baseline pass.
- **F3 alt Over-only (no real NO ask; descriptive only):**
| Cell | n | Games | ET dates | Events | Under hit | Over implied (med mean) | Under hit - (1 - over implied) | Mean line |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all_proxy_band | 2,335 | 22 | 7 | 22 | 0.9662 | 0.0741 | 0.0403 | 93.5450 |
| role_locked_proxy_band | 379 | 22 | 7 | 22 | 0.9551 | 0.0737 | 0.0288 | 70.0937 |
| role_locked_clean_proxy_band | 224 | 21 | 7 | 21 | 0.9643 | 0.0740 | 0.0383 | 67.8036 |
| role_TE_block | 73 | 13 | 6 | 13 | 0.9589 | 0.0748 | 0.0337 | 68.8151 |
| role_RB2 | 220 | 20 | 7 | 20 | 0.9682 | 0.0732 | 0.0414 | 70.6136 |
| role_WR_lowadot | 86 | 11 | 5 | 11 | 0.9186 | 0.0740 | -0.0074 | 69.8488 |

## 9. New strictly-prior candidate variables (walk-forward OOS)

| Variable | Mechanism | F1 dBrier add | F2 dBrier add | F3_book dBrier add | F1 dLL add | F2 dLL add | Min BH q |
|---|---|---:|---:|---:|---:|---:|---:|
| cand_zero_stat_rate_prior | opportunity_quality_zero_floor | -0.00162 | -0.00054 | -0.00131 | -0.00358 | -0.00120 | 0.1309 |
| cand_prior_tail_prob | ceiling_geometry_prior_tail | -0.00142 | -0.00057 | -0.00199 | -0.00322 | -0.00127 | 0.2563 |
| cand_opportunity_product | role_opportunity_product | -0.00140 | -0.00060 | -0.00224 | -0.00310 | -0.00133 | 0.1309 |
| cand_team_route_geometry | scheme_shot_diet_geometry | -0.00150 | -0.00064 | -0.00131 | -0.00330 | -0.00140 | 0.1357 |
| cand_role_short_week | schedule_fatigue_role_interaction | -0.00186 | -0.00068 | -0.00151 | -0.00412 | -0.00148 | 0.1309 |

Definitions: zero-stat rate = Laplace-smoothed strictly-prior share of 0-stat games per player; prior tail probability = normal tail P(stat > line) from strictly-prior expanding mean/sd; opportunity product = snap% * target share * 10 (receiving) or snap% * carries / 10 (rush); team route geometry = team prior pass rate * prior route proxy (receiving) or * snap% (rush); role x short-week interaction.

## 10. Multiplicity and gate status

- Formal tests=249 (valid p=249); BH q<=0.05=0; Holm p<=0.05=0; families={'veto_blowup': 56, 'veto_roi': 56, 'score_vs_baseline': 42, 'cell_roi': 36, 'new_variable': 30, 'cell_roi_band_desc': 12, 'model_add_role': 6, 'placebo': 6, 'alt_proxy': 3, 'cell_roi_band': 2}.
- No formal test has BH q<=0.05.
- **Gates:** verdict=INCONCLUSIVE; EDGE=False; DEPLOYABLE_FIX=False; F3 Kalshi coverage gate=False; historical formal band test legs=29 (role 3); formal band insufficient=True; coverage insufficient=True; ROI-pass cells=[]; B1 score-pass tests=0; dual-baseline pass=False; veto blowup-pass tests=0.
- **Maker adverse-selection guardrail:** no maker-ROI claim is made; no fill-conditional maker simulation is used because this study makes no maker claim.

## 11. Artifacts, frozen evaluation and hygiene

- **OOS prediction rows evaluated:** 29,227; frozen_evaluator ran=True rc=0 variant=FBQ809_NO_ROLE_MODEL_OOS n=29,227 brier=0.246531 brier_skill_vs_market=-0.006696 log_loss=0.686257 roi_post_fee=-0.073311 hit_rate=0.5210.
- **blind_recompute:** result=REPRO_OK_NO_EDGE rc=0; reproduction_ok=True.
- **Disk hygiene:** verdict is not EDGE/DEPLOYABLE FIX, so the raw OOS prediction CSV and work intermediates were deleted after frozen evaluation/blind recompute; only compact eval JSON, this Markdown report and the script remain. Artifacts: `fbq809_ee_t2_nfl_role_locked_receiving_rushing_no_ceiling.py`, `fbq809_ee_t2_nfl_role_locked_receiving_rushing_no_ceiling.json`, `fbq809_ee_t2_nfl_role_locked_receiving_rushing_no_ceiling.md`; MASTER_FINDINGS verified 5-line summary appended; no existing report overwritten; no bets/APIs/secrets/live wiring/git push; no database writes.

