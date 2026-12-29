# CoS-095B — Causal NBA impact priors

Generated 2026-12-26 09:21 PST (PT). **Decision: do not promote. Zero live wiring.** None of the 48 out-of-sample result groups passed the predictive gate against B1_recal.

## Context and audit

- 564116669 opened CoS-095B to build and out-of-sample test NBA player-impact priors (EPM, DARKO, on/off).
- 374cdd740 issued AP-2026-12-26-0021: combine garbage-time-filtered role changes, CoS-050 physicality, CoS-058 lineup shocks, and CoS-051 favored alternate-spread cushions, while hard-excluding the MR-80 low-minute NBA YES trap. See [HANDOFF_AP0021.md](HANDOFF_AP0021.md).
- a2f82414d reiterated CoS-095B and requested daily snapshots of all five paid feeds under CLA-006 §4. The downstream contract is in [../cos100_paid_feeds/SNAPSHOT_SCHEMA.md](../cos100_paid_feeds/SNAPSHOT_SCHEMA.md).
- CLA-006 §4: availability starts at actual receipt, snapshots are append-only, and current vendor season tables cannot be applied retroactively.

## Public source audit

Reachability checked 2026-12-26 08:57 PST; details in source_audit.json.

| Source | Result |
|---| ---| 
| DARKO | 200 |
| DARKO historical as-of page | 200 |
| Dunks & Threes EPM | 403 |
| Basketball-Reference advanced 2025-26 | 200 |
| ESPN scoreboard | 200 |
| ESPN summary | 200 |
| pbpstats | 422 |
| NBA stats | timeout |
| NBA CDN | 403 |

HTTP 200 establishes reachability only. The DARKO historical as-of page was reachable, but its historical values and publication timing were not verified. Current DARKO, EPM, and Basketball-Reference season tables can include games after a historical prediction date. None of these external impact tables were used. The features below are locally constructed proxies from ESPN box scores and play-by-play; they are not DARKO, EPM, or official Basketball-Reference BPM.

## Feature build

nba_impact_priors.parquet: **89,429 rows × 37 columns**, 2023-10-24 through 2026-12-26. Season rows: 2023-24 26,309; 2024-25 26,231; 2025-26 26,565; 2026-27 10,324. The companion team table has 8,318 rows. Both tables have **0.00% null cells**. Physicality is available for every player row, including December 26.

December 26 pre-tip slice: **268 players, 8 games** (POR@WSH, CHA@ATL, IND@UTAH, NO@BKN, TOR@ORL, DET@CHI, PHX@DAL, MEM@LAC), saved as nba_impact_priors_2026-12-26.parquet.

| Season | Games with PBP | Source | Valid lineups | PBP final score matches |
|---| ---| ---| ---| ---| 
| 2023-24 | 1,231/1,231 | sportsdataverse_espn | 1,136 | 1,230 |
| 2024-25 | 1,231/1,231 | sportsdataverse_espn | 1,146 | 1,231 |
| 2025-26 | 1,231/1,231 | slim_espn | 1,133 | 1,221 |
| 2026-27 | 458/458 | full_espn | 433 | 445 |

- The builder emits all rows for an ET date before updating state with that date's games. Every recorded last_prior_date is earlier than its slate_date.
- Non-garbage play-by-play excludes fourth-quarter and overtime periods when the absolute margin is at least 20, and the final five minutes of those periods when it is at least 15. Player on/off features use only games with valid reconstructed lineups.
- Offensive and defensive box-impact proxies use fixed weights and a 20-game EWMA half-life. At a new season, prior history is halved; the season estimate shrinks toward 75% of the previous estimate plus 25% of a fixed prior, with 300 minutes of prior weight.
- Team impact is the prior-minutes-weighted composite of the top eight recent rotation players. Vacated impact records regular rotation players absent from the team's previous game. It is not a current injury report.
- Six physicality features are attached from the existing CoS-050/071 artifact and extended to the December 26 slate.
- Garbage-time filtering applies to play-by-play features. The box-impact EWMA uses full-game box scores.

## Mutation tests

Target-date and future box scores, scores, and play-by-play aggregates were corrupted, and features were rebuilt.

| Mutated from | Player rows through date | Team rows through date | Max difference | Later player rows changed? |
|---| ---| ---| ---| ---| 
| 2026-04-12 | 79,105 | 7,386 | 0.0 | yes |
| 2026-12-23 | 89,048 | 8,292 | 0.0 | yes |
| 2026-12-25 | 89,161 | 8,302 | 0.0 | no |

mutation_test_max_diff = 0.0 for all three dates. April 12 and December 23 also changed later rows, confirming the test is sensitive. December 25 did not change December 26 rows because none of the December 25 teams play on December 26. These mutation tests cover the newly built impact features; attached physicality values come from the existing physicality pipeline.

## Evaluation design

Expanding walk-forward: each test season is scored by fixed L2 logistic models trained only on earlier seasons. B1_recal recalibrates the market probability; the impact model adds impact and physicality features. F3 is scored by models trained on historical seasons.

| Test | Season | Train rows | Train end | Test rows | Test dates |
|---| ---| ---| ---| ---| ---| 
| game_ml | 2024-25 | 1,231 | 2024-04-14 | 1,231 | 2024-10-22 to 2025-04-13 |
| game_ml | 2025-26 | 2,462 | 2025-04-13 | 1,231 | 2025-10-21 to 2026-04-12 |
| game_ml | 2026-27 | 3,693 | 2026-04-12 | 458 | 2026-10-20 to 2026-12-25 |
| game_spread | 2024-25 | 1,218 | 2024-04-14 | 1,230 | 2024-10-22 to 2025-04-13 |
| game_spread | 2025-26 | 2,448 | 2025-04-13 | 1,229 | 2025-10-21 to 2026-04-12 |
| game_spread | 2026-27 | 3,677 | 2026-04-12 | 458 | 2026-10-20 to 2026-12-25 |
| game_cushion | 2024-25 | 6,145 | 2024-04-14 | 6,150 | 2024-10-22 to 2025-04-13 |
| game_cushion | 2025-26 | 12,295 | 2025-04-13 | 6,155 | 2025-10-21 to 2026-04-12 |
| game_cushion | 2026-27 | 18,450 | 2026-04-12 | 2,290 | 2026-10-20 to 2026-12-25 |
| f3_ml | 2026-27 | 3,693 | 2026-04-12 | 400 | 2026-12-03 to 2026-12-23 |
| f3_spread | 2026-27 | 3,677 | 2026-04-12 | 6,120 | 2026-12-03 to 2026-12-23 |
| props_historical | 2024-25 | 49,424 | 2024-04-14 | 50,512 | 2024-10-22 to 2025-04-13 |
| props_historical | 2025-26 | 99,936 | 2025-04-13 | 47,950 | 2025-10-21 to 2026-04-12 |
| props_f3_kalshi | 2026-27 | 147,886 | 2026-04-12 | 26,444 | 2026-12-03 to 2026-12-25 |
| props_real_combos | 2026-27 | 147,886 | 2026-04-12 | 4,058 | 2026-10-21 to 2026-12-25 |

Confidence intervals use B=1,000 paired bootstrap resamples clustered by game; results.json also stores ET-date-clustered intervals and 10-band calibration. Benjamini–Hochberg and Holm corrections cover 139 tests. Negative deltas mean the impact model is better. A predictive pass requires both Brier and log-loss delta confidence intervals to be entirely below zero and both BH q-values to be at most 0.05.

CoS-064 guardrails: ROI uses recorded asks only, with exact per-contract fee ceil(0.07*P*(1-P)*100)/100; joins use ET slate_date; no maker or fill-rate claims. A selected trade buys one contract when model probability exceeds ask plus fee. Dollar totals are hypothetical one-contract evaluations, not executed trades.

MR-80: the evaluation excludes all NBA YES props with recorded pregame projected minutes ≤18, falling back to prior minutes EWMA. This is broader than MR-80's original ≥75¢ finding (75.68% hit rate versus 84.26% ask, −8.58 percentage points).

## Test A — games

| Cohort | N | Games | Brier B1 → impact | Δ Brier [95% CI] | BH q | Δ log loss [95% CI] | BH q | ECE B1 → impact |
|---| ---| ---| ---| ---| ---| ---| ---| ---| 
| games/ml/pooled | 2,920 | 2,920 | 0.19909 → 0.19955 | +0.00046 [-0.00057, +0.00149] | 0.612 | +0.00136 [-0.00113, +0.00397] | 0.563 | 0.0156 → 0.0214 |
| games/ml/2024 | 1,231 | 1,231 | 0.19955 → 0.20044 | +0.00090 [-0.00113, +0.00290] | 0.612 | +0.00245 [-0.00214, +0.00724] | 0.563 | 0.0322 → 0.0269 |
| games/ml/2025 | 1,231 | 1,231 | 0.19491 → 0.19534 | +0.00043 [-0.00095, +0.00177] | 0.699 | +0.00135 [-0.00211, +0.00468] | 0.612 | 0.0346 → 0.0418 |
| games/ml/2026 | 458 | 458 | 0.20910 → 0.20846 | -0.00064 [-0.00236, +0.00095] | 0.635 | -0.00157 [-0.00560, +0.00199] | 0.612 | 0.0609 → 0.0515 |
| games/spread/pooled | 2,917 | 2,917 | 0.25014 → 0.25041 | +0.00027 [-0.00107, +0.00161] | 0.812 | +0.00057 [-0.00214, +0.00327] | 0.804 | 0.0195 → 0.0187 |
| games/spread/2024 | 1,230 | 1,230 | 0.25009 → 0.24942 | -0.00067 [-0.00291, +0.00130] | 0.699 | -0.00135 [-0.00587, +0.00262] | 0.699 | 0.0099 → 0.0105 |
| games/spread/2025 | 1,229 | 1,229 | 0.25023 → 0.25150 | +0.00127 [-0.00098, +0.00356] | 0.563 | +0.00260 [-0.00192, +0.00720] | 0.563 | 0.0208 → 0.0331 |
| games/spread/2026 | 458 | 458 | 0.25003 → 0.25016 | +0.00013 [-0.00208, +0.00237] | 0.938 | +0.00026 [-0.00417, +0.00474] | 0.938 | 0.0419 → 0.0409 |
| games/cushion/pooled | 14,595 | 2,919 | 0.11174 → 0.11144 | -0.00030 [-0.00078, +0.00017] | 0.530 | -0.00083 [-0.00254, +0.00083] | 0.595 | 0.0087 → 0.0075 |
| games/cushion/2024 | 6,150 | 1,230 | 0.10818 → 0.10808 | -0.00010 [-0.00080, +0.00057] | 0.867 | -0.00023 [-0.00274, +0.00203] | 0.910 | 0.0087 → 0.0067 |
| games/cushion/2025 | 6,155 | 1,231 | 0.11169 → 0.11103 | -0.00066 [-0.00136, +0.00007] | 0.278 | -0.00180 [-0.00438, +0.00090] | 0.530 | 0.0115 → 0.0118 |
| games/cushion/2026 | 2,290 | 458 | 0.12143 → 0.12155 | +0.00011 [-0.00130, +0.00142] | 0.931 | +0.00018 [-0.00455, +0.00475] | 0.947 | 0.0118 → 0.0118 |
| games/cushion/plus_5.5 | 2,919 | 2,919 | 0.15249 → 0.15211 | -0.00038 [-0.00125, +0.00042] | 0.612 | -0.00069 [-0.00308, +0.00148] | 0.699 | 0.0132 → 0.0186 |
| games/cushion/plus_7.5 | 2,919 | 2,919 | 0.13284 → 0.13251 | -0.00033 [-0.00099, +0.00032] | 0.598 | -0.00078 [-0.00294, +0.00125] | 0.636 | 0.0071 → 0.0149 |
| games/cushion/plus_9.5 | 2,919 | 2,919 | 0.11131 → 0.11087 | -0.00044 [-0.00095, +0.00005] | 0.278 | -0.00121 [-0.00319, +0.00072] | 0.541 | 0.0120 → 0.0108 |
| games/cushion/plus_11.5 | 2,919 | 2,919 | 0.09029 → 0.09007 | -0.00022 [-0.00059, +0.00017] | 0.563 | -0.00088 [-0.00257, +0.00075] | 0.563 | 0.0128 → 0.0123 |
| games/cushion/plus_13.5 | 2,919 | 2,919 | 0.07178 → 0.07163 | -0.00015 [-0.00041, +0.00014] | 0.563 | -0.00058 [-0.00208, +0.00097] | 0.635 | 0.0131 → 0.0120 |
| games/f3_kalshi_ml | 400 | 104 | 0.22712 → 0.22707 | -0.00004 [-0.00314, +0.00296] | 0.968 | -0.00015 [-0.00730, +0.00675] | 0.962 | 0.0698 → 0.0608 |
| games/f3_kalshi_spread | 6,120 | 99 | 0.25000 → 0.24914 | -0.00086 [-0.00332, +0.00139] | 0.636 | -0.00173 [-0.00666, +0.00279] | 0.636 | 0.0004 → 0.0038 |
| games/f3_kalshi_fav_cushion | 1,123 | 99 | 0.24977 → 0.25036 | +0.00060 [-0.00279, +0.00404] | 0.843 | +0.00120 [-0.00558, +0.00810] | 0.843 | 0.2868 → 0.2881 |
| games/f3_kalshi_fav_cushion/35_70 | 217 | 58 | 0.24998 → 0.24752 | -0.00247 [-0.00842, +0.00465] | 0.635 | -0.00493 [-0.01683, +0.00934] | 0.635 | 0.0203 → 0.0797 |
| games/f3_kalshi_fav_cushion/ge80 | 751 | 99 | 0.24969 → 0.25152 | +0.00183 [-0.00231, +0.00589] | 0.612 | +0.00367 [-0.00463, +0.01182] | 0.612 | 0.3824 → 0.3841 |

Historical moneyline and spread baselines use recorded game odds. Historical spread pushes are excluded. Historical CoS-051 cushions are the favorite +5.5, +7.5, +9.5, +11.5, and +13.5 points, with baseline probabilities derived from the closing spread using a Student-t distribution (df 7, SD 13.7). These are predictive evaluations only; no ROI is calculated from derived prices. Real Kalshi favored cushions are NO contracts on the underdog winning by a given margin.

## Test B — player props

Coverage: historical fs_nba_base.parquet 73,943/73,943; fbq015_legs.parquet 98,462 matched out-of-sample rows from 147,886 input rows; full F3 Kalshi panel 26,444/26,444 across 17 dates (2026-12-03 to 2026-12-25); real_kalshi_combos.jsonl 4,058/4,144 across 34 dates.

The historical prop table evaluates both YES and NO sides using no-vig probabilities. The F3 panel is the primary multi-date Kalshi test. The combo log is a selected subset and uses the recorded side ask as its baseline because midpoints are not consistently recorded.

| Cohort | N | Games | Brier B1 → impact | Δ Brier [95% CI] | BH q | Δ log loss [95% CI] | BH q | ECE B1 → impact |
|---| ---| ---| ---| ---| ---| ---| ---| ---| 
| props/historical/all/before_mr80 | 98,462 | 874 | 0.24501 → 0.24491 | -0.00010 [-0.00028, +0.00008] | 0.563 | -0.00020 [-0.00057, +0.00016] | 0.563 | 0.0024 → 0.0040 |
| props/historical/all/after_mr80 | 93,246 | 874 | 0.24503 → 0.24495 | -0.00008 [-0.00027, +0.00010] | 0.612 | -0.00016 [-0.00055, +0.00021] | 0.612 | 0.0022 → 0.0040 |
| props/historical/35_70/before_mr80 | 97,036 | 874 | 0.24580 → 0.24570 | -0.00010 [-0.00029, +0.00007] | 0.563 | -0.00021 [-0.00058, +0.00015] | 0.563 | 0.0023 → 0.0041 |
| props/historical/35_70/after_mr80 | 92,026 | 874 | 0.24574 → 0.24566 | -0.00008 [-0.00028, +0.00010] | 0.612 | -0.00016 [-0.00056, +0.00021] | 0.612 | 0.0020 → 0.0040 |
| props/historical/ge80/before_mr80 | 16 | 16 | 0.04989 → 0.04955 | -0.00034 [-0.00076, +0.00003] | 0.278 | -0.00213 [-0.00397, -0.00031] | 0.115 | 0.0839 → 0.0834 |
| props/historical/ge80/after_mr80 | 16 | 16 | 0.04989 → 0.04955 | -0.00034 [-0.00076, +0.00003] | 0.278 | -0.00213 [-0.00397, -0.00031] | 0.115 | 0.0839 → 0.0834 |
| props/historical/2024/after_mr80 | 47,682 | 439 | 0.24481 → 0.24484 | +0.00004 [-0.00024, +0.00032] | 0.867 | +0.00008 [-0.00048, +0.00066] | 0.867 | 0.0031 → 0.0061 |
| props/historical/2025/after_mr80 | 45,564 | 435 | 0.24527 → 0.24507 | -0.00020 [-0.00044, +0.00004] | 0.333 | -0.00041 [-0.00089, +0.00007] | 0.325 | 0.0015 → 0.0020 |
| props/fbq015/all/before_mr80 | 98,462 | 874 | 0.24501 → 0.24491 | -0.00010 [-0.00028, +0.00008] | 0.563 | -0.00020 [-0.00057, +0.00016] | 0.563 | 0.0024 → 0.0040 |
| props/fbq015/all/after_mr80 | 93,246 | 874 | 0.24503 → 0.24495 | -0.00008 [-0.00027, +0.00010] | 0.612 | -0.00016 [-0.00055, +0.00021] | 0.612 | 0.0022 → 0.0040 |
| props/fbq015/35_70/before_mr80 | 97,080 | 874 | 0.24578 → 0.24568 | -0.00010 [-0.00029, +0.00007] | 0.563 | -0.00020 [-0.00058, +0.00015] | 0.563 | 0.0022 → 0.0040 |
| props/fbq015/35_70/after_mr80 | 92,028 | 874 | 0.24574 → 0.24566 | -0.00008 [-0.00028, +0.00010] | 0.612 | -0.00017 [-0.00056, +0.00020] | 0.612 | 0.0019 → 0.0039 |
| props/fbq015/ge80/before_mr80 | 166 | 149 | 0.14931 → 0.14949 | +0.00018 [-0.00075, +0.00123] | 0.843 | +0.00048 [-0.00247, +0.00383] | 0.866 | 0.0296 → 0.0624 |
| props/fbq015/ge80/after_mr80 | 166 | 149 | 0.14931 → 0.14949 | +0.00018 [-0.00075, +0.00123] | 0.843 | +0.00048 [-0.00247, +0.00383] | 0.866 | 0.0296 → 0.0624 |
| props/f3_kalshi/all/before_mr80 | 26,444 | 105 | 0.15618 → 0.15613 | -0.00004 [-0.00022, +0.00014] | 0.744 | -0.00026 [-0.00074, +0.00023] | 0.563 | 0.0138 → 0.0116 |
| props/f3_kalshi/all/after_mr80 | 25,680 | 105 | 0.15636 → 0.15629 | -0.00007 [-0.00025, +0.00011] | 0.630 | -0.00031 [-0.00079, +0.00019] | 0.530 | 0.0140 → 0.0117 |
| props/f3_kalshi/35_70/before_mr80 | 8,773 | 104 | 0.23686 → 0.23689 | +0.00002 [-0.00037, +0.00043] | 0.931 | +0.00004 [-0.00077, +0.00088] | 0.931 | 0.0074 → 0.0059 |
| props/f3_kalshi/35_70/after_mr80 | 8,540 | 104 | 0.23718 → 0.23715 | -0.00003 [-0.00042, +0.00036] | 0.925 | -0.00008 [-0.00090, +0.00075] | 0.910 | 0.0097 → 0.0077 |
| props/f3_kalshi/ge80/before_mr80 | 6,554 | 105 | 0.09084 → 0.09076 | -0.00008 [-0.00019, +0.00003] | 0.414 | -0.00051 [-0.00098, -0.00002] | 0.167 | 0.0196 → 0.0173 |
| props/f3_kalshi/ge80/after_mr80 | 6,498 | 105 | 0.09000 → 0.08993 | -0.00007 [-0.00017, +0.00004] | 0.530 | -0.00046 [-0.00093, +0.00002] | 0.227 | 0.0188 → 0.0165 |
| props/real_combos/all/before_mr80 | 4,058 | 224 | 0.10771 → 0.10752 | -0.00018 [-0.00041, +0.00004] | 0.346 | -0.00124 [-0.00226, -0.00035] | 0.078 | 0.0255 → 0.0215 |
| props/real_combos/all/after_mr80 | 4,034 | 224 | 0.10790 → 0.10771 | -0.00019 [-0.00043, +0.00003] | 0.320 | -0.00128 [-0.00229, -0.00037] | 0.073 | 0.0258 → 0.0218 |
| props/real_combos/35_70/before_mr80 | 225 | 61 | 0.21959 → 0.22014 | +0.00055 [-0.00126, +0.00246] | 0.699 | +0.00123 [-0.00289, +0.00547] | 0.699 | 0.0415 → 0.0274 |
| props/real_combos/35_70/after_mr80 | 224 | 61 | 0.22001 → 0.22050 | +0.00048 [-0.00138, +0.00239] | 0.744 | +0.00108 [-0.00299, +0.00533] | 0.744 | 0.0401 → 0.0259 |
| props/real_combos/ge80/before_mr80 | 3,531 | 214 | 0.09452 → 0.09431 | -0.00021 [-0.00037, -0.00004] | 0.091 | -0.00138 [-0.00222, -0.00050] | 0.042 | 0.0258 → 0.0220 |
| props/real_combos/ge80/after_mr80 | 3,514 | 214 | 0.09474 → 0.09452 | -0.00021 [-0.00038, -0.00004] | 0.078 | -0.00142 [-0.00228, -0.00053] | 0.042 | 0.0261 → 0.0223 |

## Recorded-ask returns after fees

| Cohort | Selected contracts | Cost | Net P&L | Selected ROI [95% CI] | BH q | Holm p | B1-selected ROI | All recorded asks ROI |
|---| ---| ---| ---| ---| ---| ---| ---| ---| 
| games/f3_kalshi_ml | 9 | $5.36 | $0.64 | +11.94% [-60.95%, +64.84%] | 0.843 | 1.000 | — | -4.70% [-4.77%, -4.63%] |
| games/f3_kalshi_spread | 2,935 | $707.37 | -$7.37 | -1.04% [-12.83%, +11.73%] | 0.910 | 1.000 | -1.40% [-12.89%, +11.15%] | -4.36% [-4.42%, -4.29%] |
| games/f3_kalshi_fav_cushion | 1 | $0.55 | -$0.55 | -100.00% [-100.00%, -100.00%] | 0.010 | 0.139 | — | -8.33% [-15.71%, -1.04%] |
| games/f3_kalshi_fav_cushion/35_70 | 1 | $0.55 | -$0.55 | -100.00% [-100.00%, -100.00%] | 0.010 | 0.139 | — | -20.62% [-41.52%, -0.06%] |
| games/f3_kalshi_fav_cushion/ge80 | 0 | $0.00 | $0.00 | — | — | — | — | -5.59% [-11.23%, -0.64%] |
| props/fbq015/all/before_mr80 | 101 | $58.37 | -$6.37 | -10.91% [-31.56%, +7.10%] | 0.563 | 1.000 | — | -9.77% [-9.78%, -9.77%] |
| props/fbq015/all/after_mr80 | 101 | $58.37 | -$6.37 | -10.91% [-31.56%, +7.10%] | 0.563 | 1.000 | — | -9.51% [-9.68%, -9.34%] |
| props/fbq015/35_70/before_mr80 | 99 | $56.87 | -$6.87 | -12.08% [-33.88%, +6.40%] | 0.563 | 1.000 | — | -9.79% [-9.83%, -9.74%] |
| props/fbq015/35_70/after_mr80 | 99 | $56.87 | -$6.87 | -12.08% [-33.88%, +6.40%] | 0.563 | 1.000 | — | -9.54% [-9.70%, -9.35%] |
| props/fbq015/ge80/before_mr80 | 0 | $0.00 | $0.00 | — | — | — | — | -4.60% [-11.47%, +2.54%] |
| props/fbq015/ge80/after_mr80 | 0 | $0.00 | $0.00 | — | — | — | — | -4.60% [-11.47%, +2.54%] |
| props/f3_kalshi/all/before_mr80 | 3,681 | $3,047.23 | -$68.23 | -2.24% [-3.81%, -0.67%] | 0.025 | 0.375 | -1.64% [-2.84%, -0.45%] | -5.21% [-5.45%, -5.00%] |
| props/f3_kalshi/all/after_mr80 | 3,676 | $3,042.83 | -$67.83 | -2.23% [-3.81%, -0.65%] | 0.031 | 0.488 | -1.69% [-2.91%, -0.45%] | -5.29% [-5.61%, -4.98%] |
| props/f3_kalshi/35_70/before_mr80 | 662 | $437.92 | -$15.92 | -3.64% [-8.86%, +1.70%] | 0.492 | 1.000 | — | -5.44% [-6.00%, -4.93%] |
| props/f3_kalshi/35_70/after_mr80 | 662 | $437.92 | -$15.92 | -3.64% [-8.86%, +1.70%] | 0.492 | 1.000 | — | -5.73% [-6.44%, -5.08%] |
| props/f3_kalshi/ge80/before_mr80 | 2,441 | $2,164.40 | -$47.40 | -2.19% [-3.63%, -0.78%] | 0.025 | 0.375 | -1.75% [-2.99%, -0.38%] | -2.62% [-3.56%, -1.68%] |
| props/f3_kalshi/ge80/after_mr80 | 2,436 | $2,160.00 | -$47.00 | -2.18% [-3.61%, -0.68%] | 0.025 | 0.375 | -1.74% [-3.00%, -0.35%] | -2.52% [-3.44%, -1.56%] |
| props/real_combos/all/before_mr80 | 3,317 | $2,978.28 | -$34.28 | -1.15% [-2.51%, +0.38%] | 0.338 | 1.000 | -1.50% [-2.96%, -0.11%] | -1.36% [-2.79%, +0.16%] |
| props/real_combos/all/after_mr80 | 3,303 | $2,965.74 | -$35.74 | -1.21% [-2.60%, +0.33%] | 0.291 | 1.000 | -1.54% [-3.01%, -0.13%] | -1.41% [-2.89%, +0.11%] |
| props/real_combos/35_70/before_mr80 | 53 | $35.58 | $2.42 | +6.80% [-8.14%, +21.20%] | 0.584 | 1.000 | -0.04% [-11.58%, +10.68%] | +2.27% [-6.57%, +11.25%] |
| props/real_combos/35_70/after_mr80 | 53 | $35.58 | $2.42 | +6.80% [-8.14%, +21.20%] | 0.584 | 1.000 | -0.04% [-11.58%, +10.68%] | +2.04% [-6.84%, +10.99%] |
| props/real_combos/ge80/before_mr80 | 3,169 | $2,868.48 | -$38.48 | -1.34% [-2.79%, +0.08%] | 0.270 | 1.000 | -1.57% [-2.91%, -0.32%] | -1.59% [-2.90%, -0.39%] |
| props/real_combos/ge80/after_mr80 | 3,156 | $2,856.70 | -$39.70 | -1.39% [-2.84%, +0.05%] | 0.233 | 1.000 | -1.60% [-2.96%, -0.36%] | -1.62% [-2.94%, -0.44%] |

fbq015 contains historical offered sportsbook prices; the Kalshi fee formula is applied there as a conservative comparison. F3 and combo-log rows use recorded Kalshi asks. The combo-log ≥80¢ subset shows a small predictive improvement versus its ask-based baseline, but it does not pass both corrected predictive tests, and its selected after-fee ROI is negative.

## Limitations

- Historical player rows correspond to players appearing in completed-game records. Their feature values are prior-only, but membership in a historical player-game sample can reflect who actually played.
- 303 of 4,151 games lack valid reconstructed lineups, and 24 games have a play-by-play final-score mismatch.
- The historical prop sample has very few ≥80¢ observations; use F3 for that band.
- Paid vendor data began accumulating on December 26, 2026 and was not used in these backtests.
- This evaluation uses fixed logistic models. It does not complete the broader AP-2026-12-26-0021 hypothesis involving sharp-book steam, boosted trees, or same-game combination dependence.

## Reproduce

    cd /workspace/master-betting/research/matchup_features/cos095b_impact
    PYTHONDONTWRITEBYTECODE=1 nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 python3 build_nba_impact_priors.py
    PYTHONDONTWRITEBYTECODE=1 nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 python3 eval_cos095b_impact.py

Parquet outputs and caches are gitignored. The F3 evaluation input is retained locally in cache/f3_kalshi_panel.parquet.
