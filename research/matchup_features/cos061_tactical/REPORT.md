# CoS-061 Tracks A & B — Game-Script/Rotation & Tactical Defender-Matchup Evaluation

**Author:** Matchup Engineer | **Date:** 2026-12-23 12:00 PST | **Live wiring:** 0 (HOLD / DO NOT PROMOTE)

## Executive Verdict
- **Strict zero-leakage parquets built & verified (`mutation_test_max_diff == 0.0` on all 3 sports):**
  - NBA: `nba_tactical_features.parquet` (79,105 rows x 60 cols: 28 Track A, 25 Track B, 0.00% nulls)
  - NHL: `nhl_tactical_features.parquet` (147,005 rows x 53 cols: 19 Track A, 25 Track B, incl. 600 streamed 2026-27 PBP games, 0.00% nulls)
  - NFL: `nfl_tactical_features.parquet` (8,134 unique player-games x 51 cols: 18 Track A, 25 Track B, incl. FTN charting + NGS `week > 0` + nflverse PBP, 0.00% nulls)
- **Hard Pass Gate (Multi-season expanding WF vs recalibrated closing `B1`, per-market L2-logistic `l2=300` & depth-limited LightGBM residual, `B=1000` game-clustered 95% CIs, full-family BH + Holm across 21 tests):**
  - **0 / 21 models pass** (`p_bh = 1.0`, `p_holm = 1.0` across all 3 sports and all tracks: Track A, Track B main, Track B full, Track A+B).
  - **Track B Interactions vs Main-Effects Gate:** explicit tactical interaction products did **not** beat main effects alone on any sport (NBA `dBrier = +0.000063 [+0.000002, +0.000119]`, NHL `+0.000076 [-0.000050, +0.000205]`, NFL `+0.000433 [+0.000141, +0.000726]`).
- **Real Kalshi Ceil-Fee Ask ROI (`ceil(0.07 * P * (1 - P) * 100) / 100`, Decimal `ROUND_CEILING`):**
  - On `fbq015_legs.parquet` (132,602 OOS legs joined across NBA 98,462, NHL 11,000, NFL 23,140): no model achieves statistically positive net ceil-fee ROI.
  - On live finalized Kalshi asks (`data/real_kalshi_combos.jsonl`, n=5,874): overall gross ROI `+0.33%`, net ceil-fee ROI `-1.28% [-2.77%, +0.07%]` (`40-60c` n=203: net `+5.17% [-6.94%, +17.30%]`; `85-95c` n=3,480: net `-0.46% [-1.82%, +0.77%]`).
- **Takeaway for Track C (Model Researcher):** Pre-tip tabular marginal residuals over sharp closing market `B1` do not extract standalone edge from game-script or tactical matchup features. All three leak-free parquets are handed off in `HANDOFF_TRACK_C.md` for generative/joint-distribution/sequence simulation testing.

---

## 1. Multi-Season Expanding Walk-Forward OOS Results (All Rows vs `B1`)

| Sport | OOS Rows (Folds) | Model | Folds Pass | dBrier vs B1 [95% CI] | dLL vs B1 | p_BH | p_Holm |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | 49,231 (24-25, 25-26) | TrackA_lin | 0/2 | +0.000429 [+0.000262, +0.000601] | +0.000876 | 1.0000 | 1.0000 |
| NBA | 49,231 (24-25, 25-26) | TrackA_gbdt | 0/2 | +0.000124 [+0.000036, +0.000220] | +0.000251 | 1.0000 | 1.0000 |
| NBA | 49,231 (24-25, 25-26) | TrackB_main_lin | 0/2 | +0.000419 [+0.000198, +0.000624] | +0.000864 | 1.0000 | 1.0000 |
| NBA | 49,231 (24-25, 25-26) | TrackB_lin | 0/2 | +0.000483 [+0.000245, +0.000693] | +0.000993 | 1.0000 | 1.0000 |
| NBA | 49,231 (24-25, 25-26) | TrackB_gbdt | 1/2 | +0.000093 [-0.000024, +0.000209] | +0.000191 | 1.0000 | 1.0000 |
| NBA | 49,231 (24-25, 25-26) | TrackAB_lin | 0/2 | +0.000924 [+0.000640, +0.001195] | +0.001901 | 1.0000 | 1.0000 |
| NBA | 49,231 (24-25, 25-26) | TrackAB_gbdt | 0/2 | +0.000095 [-0.000012, +0.000200] | +0.000195 | 1.0000 | 1.0000 |
| NHL | 10,275 (24-25..26-27) | TrackA_lin | 1/3 | +0.000972 [+0.000301, +0.001601] | +0.002091 | 1.0000 | 1.0000 |
| NHL | 10,275 (24-25..26-27) | TrackA_gbdt | 0/3 | +0.000470 [+0.000138, +0.000857] | +0.000976 | 1.0000 | 1.0000 |
| NHL | 10,275 (24-25..26-27) | TrackB_main_lin | 0/3 | +0.000598 [-0.000058, +0.001258] | +0.001241 | 1.0000 | 1.0000 |
| NHL | 10,275 (24-25..26-27) | TrackB_lin | 0/3 | +0.000674 [-0.000013, +0.001386] | +0.001411 | 1.0000 | 1.0000 |
| NHL | 10,275 (24-25..26-27) | TrackB_gbdt | 1/3 | +0.000032 [-0.000446, +0.000539] | +0.000094 | 1.0000 | 1.0000 |
| NHL | 10,275 (24-25..26-27) | TrackAB_lin | 0/3 | +0.001641 [+0.000707, +0.002627] | +0.003496 | 1.0000 | 1.0000 |
| NHL | 10,275 (24-25..26-27) | TrackAB_gbdt | 1/3 | +0.000163 [-0.000315, +0.000616] | +0.000357 | 1.0000 | 1.0000 |
| NFL | 28,409 (2024, 2025) | TrackA_lin | 0/2 | +0.001157 [+0.000261, +0.002131] | +0.002394 | 1.0000 | 1.0000 |
| NFL | 28,409 (2024, 2025) | TrackA_gbdt | 1/2 | +0.000189 [-0.000235, +0.000641] | +0.000391 | 1.0000 | 1.0000 |
| NFL | 28,409 (2024, 2025) | TrackB_main_lin | 0/2 | +0.000821 [+0.000064, +0.001566] | +0.001683 | 1.0000 | 1.0000 |
| NFL | 28,409 (2024, 2025) | TrackB_lin | 0/2 | +0.001255 [+0.000441, +0.002044] | +0.002610 | 1.0000 | 1.0000 |
| NFL | 28,409 (2024, 2025) | TrackB_gbdt | 0/2 | +0.000227 [-0.000208, +0.000669] | +0.000480 | 1.0000 | 1.0000 |
| NFL | 28,409 (2024, 2025) | TrackAB_lin | 0/2 | +0.002348 [+0.001222, +0.003453] | +0.004909 | 1.0000 | 1.0000 |
| NFL | 28,409 (2024, 2025) | TrackAB_gbdt | 1/2 | +0.000036 [-0.000409, +0.000451] | +0.000089 | 1.0000 | 1.0000 |

Per-market `TrackAB_gbdt` diagnostics (all null, CIs cross 0):
- NBA: `player_assists` `-0.000079 [-0.000308, +0.000151]` (`p=0.260`), `player_rebounds` `+0.000101`, `player_threes` `+0.000129`, `player_points` `+0.000220`.
- NHL: `player_points` `-0.000074 [-0.000771, +0.000660]` (`p=0.426`), `player_shots_on_goal` `+0.000418`.
- NFL: `player_rush_yds` `-0.000442 [-0.001324, +0.000493]` (`p=0.174`), `player_receptions` `+0.000191`, `player_reception_yds` `+0.000197`.

---

## 2. Real Offered-Ask & Live Kalshi Ceil-Fee ROI

Exact Kalshi taker fee: `fee(p) = ceil(0.07 * p * (1 - p) * 100) / 100` (`Decimal ROUND_CEILING`).

### 2a. `fbq015_legs.parquet` (OOS legs with positive net EV: `p_model > ask + fee(ask)`)

| Sport | Model | Joined Legs | Selected (`ev_net > 0`) | Gross ROI | Net Ceil-Fee ROI [95% CI] | 40-60c Net ROI (n) |
|---|---|---:|---:|---:|---:|---:|
| NBA | TrackA_lin | 98,462 | 2,129 | -3.67% | -7.03% [-10.78%, -3.31%] | -6.69% (1,685) |
| NBA | TrackB_lin | 98,462 | 2,746 | -2.65% | -6.10% [-9.64%, -3.00%] | -6.53% (2,247) |
| NBA | TrackAB_lin | 98,462 | 5,502 | -4.95% | -8.33% [-10.38%, -6.03%] | -8.93% (4,442) |
| NBA | TrackAB_gbdt | 98,462 | 568 | -9.43% | -12.63% [-19.13%, -6.12%] | -14.39% (453) |
| NHL | TrackA_lin | 11,000 | 852 | +4.52% | +0.49% [-6.48%, +7.15%] | +2.10% (662) |
| NHL | TrackB_lin | 11,000 | 813 | +1.74% | -2.08% [-9.57%, +4.88%] | -0.54% (593) |
| NHL | TrackAB_lin | 11,000 | 1,372 | -0.76% | -4.53% [-9.98%, +1.05%] | -2.62% (1,011) |
| NHL | TrackAB_gbdt | 11,000 | 220 | +8.31% | +4.09% [-9.98%, +18.38%] | +6.16% (198) |
| NFL | TrackA_lin | 23,140 | 2,538 | -3.85% | -7.42% [-11.42%, -3.74%] | -5.67% (2,322) |
| NFL | TrackB_lin | 23,140 | 1,856 | -5.90% | -9.36% [-13.76%, -4.89%] | -8.35% (1,745) |
| NFL | TrackAB_lin | 23,140 | 3,536 | -4.01% | -7.55% [-10.63%, -4.45%] | -6.93% (3,259) |
| NFL | TrackAB_gbdt | 23,140 | 463 | -2.89% | -6.44% [-16.42%, +3.79%] | -4.50% (429) |

### 2b. Live Finalized Kalshi Asks (`data/real_kalshi_combos.jsonl`)

| Band | Legs | Hit Rate | Mean Ask | Mean Ceil Fee | Gross ROI | Net Ceil-Fee ROI [95% CI] |
|---|---:|---:|---:|---:|---:|---:|
| All | 5,874 | 84.78% | 84.64c | 1.29c | +0.33% | -1.28% [-2.77%, +0.07%] |
| 40-60c | 203 | 59.61% | 54.84c | 2.00c | +9.04% | +5.17% [-6.94%, +17.30%] |
| 85-95c | 3,480 | 90.63% | 90.05c | 1.00c | +0.65% | -0.46% [-1.82%, +0.77%] |

Full band-by-band and per-fold breakdowns are saved in `research/matchup_features/cos061_tactical/results.json`.
