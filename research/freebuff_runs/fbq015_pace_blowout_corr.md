# FBQ-015 — Pace, Game-Total, and Blowout-Margin Correlation Regimes (NBA/NHL/NFL)

**Date:** 2026-12-16  
**Verdict:** **NO EDGE**  
**Report artifacts:** `fbq015_pace_blowout_corr.py`, `fbq015_pace_blowout_corr.json`, `fbq015_pair_stats.csv`, `fbq015_stack_stats.csv`, `fbq015_walkforward.csv`, `fbq015_multiplicity.csv`, `fbq015_legs.parquet`

## 1. Question and verdict

The parent studies found small unconditional teammate/opponent correlations and a blowout/minutes risk screen on low-altitude YES legs. This study tested whether **pregame** blowout/tight/total regimes create conditional prop correlation or mispricing in NBA, NFL, and NHL player props.

**Verdict: NO EDGE.** No tested regime-conditioned correlation or 2/3-leg stack strategy clears break-even after best available pregame prices and Kalshi fees with a positive game-clustered 95% lower bound in the chronological walk-forward, and no test survives Holm correction across the 504 primary tests. The few BH-significant results are either negative-ROI stack results, broad (not blowout-specific) NHL pair correlations, or walk-forward models that are **worse** than the fair baseline.

What did show up:

- **NBA and NFL do not show the requested positive same-team favorite-starter NO correlation in blowout-risk games.** Blowout same-team starter NO+NO residual correlation is 0.0054 (NBA, p=0.30) and -0.0190 (NFL, p=0.10). The apparent calibration lift vs fair is carried by marginal NO/under hit rates, not pair dependence.
- **NHL has a mild positive same-team NO residual correlation**, including blowout games (+0.0604, BH q=0.035), but it is present at almost the same size in tight, high-total, and low-total games (+0.0517 to +0.0676), and the blowout-minus-tight contrast is +0.0087 (95% CI -0.0305 to +0.0453, p=0.66). It is not a blowout-regime edge.
- **Tight high-total cross-team YES stacks are underpowered and ROI-negative**, especially NHL (-26.5% to -32.3%).
- **Walk-forward regime-multiplier calibration is not stable.** NHL same-team NO improves Brier/log-loss OOS in both fitted seasons, but none of those improvements survives BH; all 8 BH-significant walk-forward tests are **NFL models that worsen** Brier/log-loss.

## 2. Data sources and constraints

All inputs were read-only and all new files were written under `research/freebuff_runs/`.

- `data/odds_hist.db` opened with SQLite URI `file:/workspace/master-betting/data/odds_hist.db?mode=ro` only. Its `prop_lines` table contains **player props only**; it does **not** contain game spread/total markets.
- Derived inputs: `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, `fs_nfl_contracts_features.parquet`, `fs_nfl_dataset.parquet`.
- `corr_legs.parquet` was checked: it covers only partial 2026-27 (Oct–Dec 2026) and has no pregame spread/total columns, so it was not used for regime bucketing.
- No other database, `-wal`/`-shm`, recorder, live daemon, live price endpoint, or betting API was touched. No bets were placed.

### Regime definitions and limitations

| Sport | Blowout | Tight | High/low total | Source limitation |
|---|---|---|---|---|
| NBA | `|spread_proxy_home| >= 10` | `<= 3` | Top/bottom decile of `pace_game` (pregame prior pace) by season | No market game spread/total in allowed source; spread is a strictly-prior team-rating proxy and total is a pregame pace proxy. |
| NFL | Actual pregame `|spread_line| >= 7` | `<= 3` | Top/bottom decile of actual pregame `total_line` by season | Actual pregame lines from `fs_nfl_contracts_features.parquet`. |
| NHL | Favorite closing moneyline strength `max(close_p_ml, 1-close_p_ml) >= 0.62` | `<= 0.55` | Top/bottom decile of `close_tot` by season | No puck-line spread in allowed sources; moneyline strength is a proxy. `close_tot` is discrete (5.5/6.0/6.5), so deciles collapse into 6.5/5.5 tiers. |

Because the NBA and NHL regime buckets are proxies, the results should be read as tests of those proxies, not literally of `-12.5` NBA spreads or `-1.5` NHL puck lines.

| Sport | Games | Seasons (2023-24 / 2024-25 / 2025-26) | Blowout | Tight | High total | Low total | Tight & high total |
|---|---:|---|---:|---:|---:|---:|---:|
| NBA | 1,297 | 423 / 439 / 435 | 435 | 302 | 131 | 131 | 25 |
| NFL | 561 | 173 / 193 / 195 | 145 | 221 | 72 | 61 | 21 |
| NHL | 293 | 105 / 96 / 92 | 78 | 92 | 148 | 107 | 46 |

Per-season decile rules and ties make high/low-total shares uneven, especially for NHL discrete totals. `tight_hightotal` is the intersection of tight spread and high total; it is very small for NBA (25 games) and NFL (21 games).

## 3. Methods

### 3.1 Leg construction

- **NBA:** main lines from `fs_nba_base.parquet`; starters are `starter_pf == 1`; prices are `best_po`/`best_pu`.
- **NFL:** modal main lines from `fs_nfl_contracts_features.parquet`; starters are skill positions (QB/RB/WR/TE) with prior `snap_pct_ewm5 >= 0.50`; best prices from pregame `odds_hist` snapshots (latest per book, minimum implied probability across books), fallback to contract book price. `odds_hist` match rate: 99.0%.
- **NHL:** main lines from `fs_nhl_contracts_features.parquet`; starters are top-6 forwards / top-4 defensemen per team-game by strictly prior TOI; best prices from `odds_hist` (latest per book, minimum implied probability across books), fallback to contract book price. `odds_hist` match rate: 99.1%.
- A leg is `hit` (1/0), pregame `fair` probability (de-vigged two-way from the contract/book price), `ask` probability (from the contract price), and `best` probability (best available price across books).
- Total leg rows: 196,476 (NBA 147,886; NFL 32,792; NHL 15,798).

### 3.2 Pair correlations

For each game, unordered distinct-player pairs are formed within team and across teams:

- `same_team_starter`: two starters on the same team.
- `same_team_starter_fav` / `same_team_starter_dog`: same-team starter pairs restricted to the favorite or underdog team.
- `opponent_starter`: one starter from each team.
- Side combinations: `no_no`, `yes_yes`, and `mixed`.

Pair metrics:

- `joint`: empirical probability both legs hit.
- `fair_joint`: product of the two pregame fair probabilities.
- `lift_vs_fair = joint / fair_joint`.
- `resid_corr`: correlation across pairs of the within-pair residual outcomes `(hit_i - fair_i)`; this is the direct test of dependence beyond pregame fair probabilities.
- All 95% CIs and p-values use a **game-clustered** bootstrap (B=400 pair draws; p-values are two-sided bootstrap sign tests). Because of the finite bootstrap draws, the smallest possible p-value is 0.005 for pair tests.

Pair counts are large because each game contributes many player/leg pairs; the effective independent sample is the number of games, which is why game-clustered bootstrap intervals are essential.

### 3.3 Stacks, fees, and ROI

Primary exact stacks:

- **`same_team_NO` in blowout games:** all distinct-player 2-leg and 3-leg combinations of starter NO props on the same team, enumerated exactly.
- **`cross_team_YES` in tight high-total games:** all distinct-player 2-leg and 3-leg combinations of starter YES props across the two teams, enumerated exactly.

Pricing and fees:

- `fair_prod` = product of leg fair probabilities.
- `best_price` = product of best leg prices across books.
- `fee_round` = sum over legs of `ceil(7 * p * (1 - p)) / 100` per $1 contract, using the leg price probability `p = best`; used for the exact primary stacks.
- `profit_best = hit_stack - best_price - fee`; `ROI = profit_best / best_price`.
- For elementary control stacks (aggregating all games and other regimes via symmetric-polynomial moments), the continuous fee `0.07 * p * (1 - p)` per leg is used. This is documented as a control approximation; primary exact stacks use the rounded-up Kalshi fee.

ROI CIs and p-values are also game-clustered bootstraps (B=800 stack draws; two-sided sign test on mean profit).

### 3.4 Walk-forward and multiplicity

- Regime definitions, starter definitions, pair families, and stack families are fixed chronologically.
- Seasons: 2023-24 -> 2024-25 -> 2025-26.
- The conditional calibration model fits a single **regime lift multiplier** on prior season(s) only: `m = clip(sum(hit) / sum(fair_prod), 0.25, 4.0)`, then predicts `clip(fair_prod * m)`. The first season is evaluated as the fair baseline only; 2024-25 is fitted on 2023-24; 2025-26 is fitted on 2023-24+2024-25.
- Walk-forward evaluation uses Brier and log-loss, paired by game with a game-clustered bootstrap.
- Multiplicity: Benjamini-Hochberg and Holm applied across **all 504 primary tests**: 180 pair calibration, 180 pair residual correlation, 48 primary stack calibration, 48 primary stack ROI, 24 walk-forward Brier, and 24 walk-forward log-loss tests.

## 4. Pair correlations by regime

### 4.1 Same-team starter NO+NO pairs (pooled seasons)

| Sport | Regime | Pairs / games | Joint | Fair joint | Lift vs fair [95% CI] | Residual corr [95% CI] | p (corr) |
|---|---|---|---:|---:|---|---|---:|
| NBA | Blowout | 116,944 / 435 | 0.2687 | 0.2555 | 1.052 [1.013, 1.088] | 0.0054 [-0.0040, 0.0144] | 0.299 |
| NBA | Tight | 83,915 / 302 | 0.2613 | 0.2546 | 1.026 [0.984, 1.072] | 0.0041 [-0.0070, 0.0156] | 0.494 |
| NBA | High total | 36,432 / 131 | 0.2708 | 0.2563 | 1.057 [0.984, 1.133] | 0.0139 [-0.0015, 0.0308] | 0.095 |
| NBA | Low total | 34,794 / 131 | 0.2744 | 0.2535 | 1.082 [1.010, 1.156] | 0.0037 [-0.0094, 0.0171] | 0.623 |
| NBA | Tight & high total | 6,713 / 25 | 0.2614 | 0.2568 | 1.018 [0.871, 1.172] | 0.0072 [-0.0240, 0.0397] | 0.783 |
| NFL | Blowout | 13,719 / 145 | 0.2612 | 0.2533 | 1.031 [0.937, 1.127] | -0.0190 [-0.0394, 0.0029] | 0.100 |
| NFL | Tight | 20,452 / 220 | 0.2633 | 0.2526 | 1.042 [0.960, 1.129] | 0.0035 [-0.0185, 0.0243] | 0.788 |
| NFL | High total | 7,069 / 72 | 0.2413 | 0.2522 | 0.957 [0.845, 1.066] | -0.0199 [-0.0451, 0.0068] | 0.175 |
| NFL | Low total | 5,057 / 60 | 0.2444 | 0.2520 | 0.970 [0.825, 1.089] | -0.0275 [-0.0630, 0.0025] | 0.080 |
| NFL | Tight & high total | 2,216 / 21 | 0.2103 | 0.2507 | 0.839 [0.705, 0.986] | -0.0693 [-0.1039, -0.0340] | 0.005 |
| NHL | Blowout | 8,334 / 78 | 0.3131 | 0.2572 | 1.217 [1.055, 1.364] | 0.0604 [0.0303, 0.0882] | 0.005 |
| NHL | Tight | 11,488 / 92 | 0.2958 | 0.2580 | 1.147 [1.041, 1.250] | 0.0517 [0.0232, 0.0778] | 0.005 |
| NHL | High total | 18,323 / 148 | 0.3006 | 0.2557 | 1.176 [1.101, 1.273] | 0.0520 [0.0318, 0.0756] | 0.005 |
| NHL | Low total | 14,102 / 107 | 0.3062 | 0.2592 | 1.181 [1.071, 1.295] | 0.0676 [0.0458, 0.0909] | 0.005 |
| NHL | Tight & high total | 5,726 / 46 | 0.2946 | 0.2550 | 1.155 [0.983, 1.299] | 0.0544 [0.0133, 0.0915] | 0.015 |

Key reads:

- **NBA:** Blowout residual correlation is indistinguishable from zero. The favorite-team split is also zero (-0.0036, 95% CI [-0.0146, 0.0069], p=0.41); the underdog split is +0.0156 [0.0007, 0.0307], p=0.045. The blowout-minus-tight residual contrast is +0.0013 [-0.0119, +0.0158], p=0.89.
- **NFL:** Blowout residual correlation is slightly negative and insignificant; the favorite split is -0.0060 [-0.0459, 0.0275], p=0.66, while the underdog split is -0.0376 [-0.0599, -0.0114], p=0.010. The blowout-minus-tight contrast is -0.0225 [-0.0540, +0.0035], p=0.14. There is no positive favorite-starter blowout dependence.
- **NHL:** Blowout residual correlation is positive (+0.0604, BH q=0.035, Holm q=1.0), and stronger on the favorite team (+0.0810 [0.0329, 0.1279]). But tight, high-total, and low-total games are all similarly positive; the blowout-minus-tight contrast is +0.0087 [-0.0305, +0.0453], p=0.66. This is a general NHL teammate NO correlation, not a blowout regime effect.
- **Opponent pairs** are not positively correlated in blowout games: NBA `opponent_starter` NO+NO residual +0.0038 [-0.0032, 0.0126], p=0.35; NFL +0.0082 [-0.0105, 0.0266], p=0.40; NHL -0.0064 [-0.0373, 0.0246], p=0.64.

### 4.2 Cross-team YES in tight high-total games

| Sport | Opponent YES+YES pairs / games | Joint | Fair joint | Lift vs fair [95% CI] | Residual corr [95% CI] | p (corr) |
|---|---:|---:|---:|---|---|---:|
| NBA | 8,359 / 25 | 0.2370 | 0.2432 | 0.974 [0.817, 1.152] | -0.0072 [-0.0414, 0.0257] | 0.723 |
| NFL | 2,630 / 21 | 0.2810 | 0.2494 | 1.127 [0.936, 1.344] | 0.0052 [-0.0250, 0.0432] | 0.853 |
| NHL | 6,510 / 46 | 0.2195 | 0.2479 | 0.886 [0.742, 1.056] | -0.0176 [-0.0606, 0.0178] | 0.424 |

Tight high-total cross-team YES cells are small and do not show a stable positive residual correlation; NFL is the only positive point estimate and its CI is wide.

## 5. Conditional calibration and best-price / fee-adjusted ROI

### 5.1 Primary exact stacks, pooled

`roi_best` CIs below are percentages. `BH q` is from the 504-test family. Negative ROI q-values are all BH-significant; no positive-ROI test is BH-significant.

| Sport | Family | k | Stacks / games | Observed | Fair | Best price | Calibration edge vs fair (pp) [95% CI] | ROI at best price [95% CI] | p (ROI) | BH q (ROI) |
|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| NBA | same-team NO, blowout | 2 | 116,944 / 435 | 0.2687 | 0.2555 | 0.2741 | +1.32 [0.30, 2.27] | -9.25% [-13.00%, -5.78%] | 0.0025 | 0.035 |
| NBA | same-team NO, blowout | 3 | 431,923 / 433 | 0.1399 | 0.1291 | 0.1435 | +1.07 [0.22, 1.96] | -10.59% [-16.57%, -4.36%] | 0.0025 | 0.035 |
| NFL | same-team NO, blowout | 2 | 13,719 / 145 | 0.2612 | 0.2533 | 0.2740 | +0.79 [-1.74, 3.28] | -11.99% [-21.21%, -2.91%] | 0.0050 | 0.035 |
| NFL | same-team NO, blowout | 3 | 34,404 / 145 | 0.1289 | 0.1278 | 0.1439 | +0.10 [-2.09, 2.82] | -18.00% [-33.31%, +0.70%] | 0.0624 | 0.190 |
| NHL | same-team NO, blowout | 2 | 8,334 / 78 | 0.3131 | 0.2572 | 0.2820 | +5.59 [2.23, 9.37] | +4.04% [-7.65%, +17.18%] | 0.5393 | 0.704 |
| NHL | same-team NO, blowout | 3 | 24,113 / 78 | 0.1976 | 0.1313 | 0.1509 | +6.63 [2.80, 10.42] | +22.45% [-2.46%, +47.33%] | 0.0924 | 0.246 |
| NBA | cross-team YES, tight & high total | 2 | 8,359 / 25 | 0.2370 | 0.2432 | 0.2590 | -0.62 [-4.37, 3.60] | -16.10% [-30.55%, +0.33%] | 0.0549 | 0.173 |
| NBA | cross-team YES, tight & high total | 3 | 123,627 / 25 | 0.1133 | 0.1201 | 0.1320 | -0.68 [-3.36, 2.57] | -22.42% [-42.64%, +2.47%] | 0.0724 | 0.222 |
| NFL | cross-team YES, tight & high total | 2 | 2,630 / 21 | 0.2810 | 0.2494 | 0.2697 | +3.16 [-1.61, 8.74] | -3.23% [-20.99%, +17.93%] | 0.6916 | 0.820 |
| NFL | cross-team YES, tight & high total | 3 | 24,886 / 21 | 0.1428 | 0.1249 | 0.1405 | +1.79 [-2.02, 6.48] | -5.83% [-33.39%, +28.05%] | 0.6816 | 0.848 |
| NHL | cross-team YES, tight & high total | 2 | 6,510 / 46 | 0.2195 | 0.2479 | 0.2723 | -2.83 [-6.68, 0.87] | -26.53% [-40.60%, -12.98%] | 0.0025 | 0.035 |
| NHL | cross-team YES, tight & high total | 3 | 70,399 / 46 | 0.1075 | 0.1222 | 0.1408 | -1.47 [-4.02, 1.49] | -32.33% [-50.18%, -11.63%] | 0.0025 | 0.035 |

Observations:

- **NBA same-team NO blowout stacks:** calibration vs fair is positive and BH-significant for k=2/k=3 at the raw test level (p=0.015/0.0175), but the best price is higher than the fair product by the vig, so ROI is reliably **negative** (-9.25% to -10.59%, both BH q=0.035). The positive calibration is a marginal NO/under effect, not pair dependence.
- **NFL:** calibration is not significant (p=0.51/0.98), and ROI is negative for both k (k=2 BH q=0.035, k=3 q=0.190). There is no same-team favorite-starter blowout edge.
- **NHL:** calibration is large and positive (+5.59 pp / +6.63 pp, BH q=0.048/0.035). Best-price ROI is positive at +4.04% (k=2) and +22.45% (k=3), but both 95% CIs include negative values (p=0.54 and p=0.092; BH q=0.704 and 0.246). The estimates rest on only 78 blowout games and are not stable enough to claim an edge.
- **Tight high-total cross-team YES:** all three sports have negative point-estimate ROI at k=2; NHL is significantly negative (BH q=0.035) and NFL/NBA are noisy with wide CIs. The apparent NFL calibration edge (+3.16 pp) is insignificant and disappears at the best price.

### 5.2 Season-by-season primary stack ROI

Season ROI is the best-price, Kalshi-fee ROI; brackets are 95% game-clustered bootstrap CIs.

| Sport | Family | k | 2023-24 ROI [95% CI] | 2024-25 ROI [95% CI] | 2025-26 ROI [95% CI] |
|---|---|---:|---|---|---|
| NBA | same-team NO blowout | 2 | -5.88% [-12.43%, +0.80%] | -12.57% [-17.93%, -7.01%] | -9.52% [-16.26%, -3.40%] |
| NBA | same-team NO blowout | 3 | -3.83% [-14.66%, +7.29%] | -16.97% [-25.32%, -7.76%] | -11.91% [-21.43%, -1.87%] |
| NFL | same-team NO blowout | 2 | -25.25% [-38.05%, -10.14%] | -23.92% [-34.26%, -13.10%] | +7.31% [-7.29%, +22.93%] |
| NFL | same-team NO blowout | 3 | -40.30% [-60.50%, -11.50%] | -40.87% [-54.86%, -25.18%] | +16.88% [-13.13%, +47.93%] |
| NHL | same-team NO blowout | 2 | -8.41% [-27.44%, +10.95%] | +5.98% [-13.44%, +25.86%] | +21.80% [-7.39%, +50.59%] |
| NHL | same-team NO blowout | 3 | -0.50% [-41.34%, +43.04%] | +26.65% [-9.85%, +62.61%] | +44.28% [-11.05%, +104.17%] |

- NBA ROI is negative in every season for both k; NFL is negative in two seasons and has a noisy positive 2025-26 (57 games); NHL turns positive in 2024-25/2025-26 but those seasons have only 28 and 12 blowout games, with CIs spanning large negative to large positive.

### 5.3 Controls: is any result regime-specific?

Elementary-symmetric control stacks (all games and other regimes; continuous fee) for `same_team_NO`:

| Sport | k | All-games observed / fair | All-games calibration edge | All-games ROI | All-games p (ROI) |
|---|---:|---|---:|---:|---:|
| NBA | 2 | 0.2693 / 0.2550 | +1.42 pp | -6.61% | 0.0025 |
| NBA | 3 | 0.1408 / 0.1287 | +1.21 pp | -7.50% | 0.0025 |
| NFL | 2 | 0.2593 / 0.2530 | +0.63 pp | -10.41% | 0.0025 |
| NFL | 3 | 0.1343 / 0.1275 | +0.68 pp | -12.54% | 0.0075 |
| NHL | 2 | 0.3014 / 0.2570 | +4.44 pp | +1.70% | 0.549 |
| NHL | 3 | 0.1809 / 0.1312 | +4.97 pp | +13.53% | 0.0275 |

- The positive NBA/NFL calibration-vs-fair pattern exists in **all games**, not only blowouts, and ROI remains negative after vig.
- NHL's positive NO-stack ROI also exists in all games, tight games, high-total games, and low-total games (e.g., all-games k=3 +13.53%, tight k=3 +9.33%, high-total k=3 +11.97%, low-total k=3 +17.09%). The blowout point estimate (+22.45%) is not isolated to blowouts.
- These controls were not included in the 504-test primary family; they are descriptive and should not be used to claim an edge.

## 6. Walk-forward calibration

Chronological OOS results for the regime-multiplier model vs the fair baseline. Negative Brier/log-loss differences favor the model; positive differences mean the model is worse than fair.

Key fitted-season results:

| Sport | Family | k | Test season | Fitted multiplier | Observed / fair | Brier diff [95% CI] | Log-loss diff [95% CI] | Brier p | Log-loss p |
|---|---|---:|---|---:|---|---|---|---:|---:|
| NBA | same-team NO | 2 | 2024-25 | 1.092 | 0.2584 / 0.2554 | +0.0004 [-0.0004, +0.0011] | +0.0010 [-0.0009, +0.0029] | 0.350 | 0.310 |
| NBA | same-team NO | 2 | 2025-26 | 1.053 | 0.2700 / 0.2574 | -0.0002 [-0.0007, +0.0003] | -0.0005 [-0.0017, +0.0007] | 0.422 | 0.514 |
| NBA | same-team NO | 3 | 2024-25 | 1.166 | 0.1299 / 0.1292 | +0.0004 [-0.0002, +0.0009] | +0.0017 [-0.0007, +0.0039] | 0.207 | 0.145 |
| NBA | same-team NO | 3 | 2025-26 | 1.089 | 0.1394 / 0.1304 | -0.0001 [-0.0004, +0.0002] | -0.0003 [-0.0017, +0.0010] | 0.527 | 0.609 |
| NFL | same-team NO | 2 | 2024-25 | 0.884 | 0.2303 / 0.2551 | -0.0006 [-0.0023, +0.0013] | -0.0016 [-0.0062, +0.0035] | 0.542 | 0.544 |
| NFL | same-team NO | 2 | 2025-26 | 0.896 | 0.3136 / 0.2526 | **+0.0042 [+0.0019, +0.0063]** | **+0.0110 [+0.0049, +0.0168]** | 0.0025 | 0.0025 |
| NFL | same-team NO | 3 | 2024-25 | 0.751 | 0.0971 / 0.1291 | -0.0011 [-0.0024, +0.0005] | -0.0050 [-0.0116, +0.0026] | 0.182 | 0.182 |
| NFL | same-team NO | 3 | 2025-26 | 0.752 | 0.1788 / 0.1273 | **+0.0046 [+0.0017, +0.0080]** | **+0.0221 [+0.0080, +0.0385]** | 0.0050 | 0.0050 |
| NHL | same-team NO | 2 | 2024-25 | 1.081 | 0.3232 / 0.2615 | -0.0019 [-0.0041, +0.0005] | -0.0053 [-0.0110, +0.0008] | 0.127 | 0.097 |
| NHL | same-team NO | 2 | 2025-26 | 1.167 | 0.3632 / 0.2559 | -0.0066 [-0.0142, +0.0004] | -0.0180 [-0.0375, +0.0002] | 0.070 | 0.057 |
| NHL | same-team NO | 3 | 2024-25 | 1.238 | 0.2091 / 0.1350 | -0.0032 [-0.0069, +0.0002] | -0.0144 [-0.0291, -0.0008] | 0.080 | 0.038 |
| NHL | same-team NO | 3 | 2025-26 | 1.428 | 0.2293 / 0.1295 | -0.0072 [-0.0170, +0.0023] | -0.0305 [-0.0697, +0.0059] | 0.155 | 0.117 |

- **NBA:** the regime multiplier has negligible OOS effect; CIs cross zero.
- **NFL:** the model is unstable because 2023-24 and 2024-25 had observed hits below fair (multiplier <1), while 2025-26 jumped above fair. The fitted multiplier therefore **worsens** 2025-26 Brier and log-loss significantly; these are 4 of the 8 BH-significant walk-forward tests (all model-worse).
- **NHL:** the multiplier >1 improves Brier/log-loss in both 2024-25 and 2025-26, especially k=3 (2024-25 log-loss -0.0144, p=0.038; 2025-26 Brier -0.0072, p=0.155). None of these improvements survives BH/Holm; the NHL test seasons have only 12–28 blowout games.
- **Cross-team YES:** the fitted model is noisy. NFL tight high-total k=2 and k=3 in 2024-25 are significantly **worse** than fair (Brier +0.0073 and +0.0054; q≈0.035–0.048), while 2025-26 is slightly better/insignificant. No stable cross-team YES calibration improvement is shown.

## 7. Multiplicity

| Test type | Tests | BH q<=0.05 | Holm q<=0.05 | Notes |
|---|---:|---:|---:|---|
| Pair calibration vs fair | 180 | 16 | 0 | Includes many NHL pair cells; none are positive-ROI stack evidence. |
| Pair residual correlation | 180 | 35 | 0 | 23 positive, 12 negative; dominated by NHL same-team pairs across all regimes and a few NFL cells. |
| Primary stack calibration vs fair | 48 | 3 | 0 | NHL same-team NO k2/k3 and one additional cell. |
| Primary stack ROI | 48 | 16 | 0 | **All 16 are negative**; every positive-ROI stack test has BH q>=0.246. |
| Walk-forward Brier | 24 | 4 | 0 | **All 4 are positive differences (model worse than fair), all NFL.** |
| Walk-forward log-loss | 24 | 4 | 0 | **All 4 are positive differences (model worse than fair), all NFL.** |
| **Total** | **504** | **78** | **0** | No test survives Holm. |

The strongest positive-ROI point estimate, NHL blowout same-team NO k=3 (+22.45%), has p=0.092 and BH q=0.246. Its k=2 version has ROI +4.04% with p=0.539 and BH q=0.704. The result is not multiplicity-robust.

## 8. Caveats and limitations

1. **No market game lines in `odds_hist.db`.** The allowed database has player props only. NBA spread is a strictly-prior rating proxy, NBA total is a pregame pace proxy, and NHL spread is a closing-moneyline strength proxy. The literal requested thresholds for NBA `-12.5`-type spreads and NHL `-1.5` puck lines cannot be reconstructed from the allowed data. NFL uses actual pregame lines.
2. **NHL totals are discrete**, so top/bottom decile rules collapse into 6.5/5.5 total tiers rather than exact 10% buckets.
3. **Best-price ROI is a cross-book theoretical price**, not a single Kalshi order book or realized RFQ fill. NBA uses `fs_nba_base` best prices; NFL/NHL use pregame `odds_hist` best implied probabilities across books. Line-shopping limits, stale quotes, and book availability are not modeled.
4. **Exact stacks are enumerated combinations of player legs, not realized multi-leg settlements.** They can be dominated by combinatorial overlap within one game; all inference clusters by game, but this does not eliminate within-game correlation among overlapping stacks.
5. **Small regime samples:** tight high-total games are only 25 (NBA), 21 (NFL), and 46 (NHL); NHL blowout games are 78 total (38/28/12 by season). CIs are correspondingly wide.
6. **Fees:** primary exact stacks use the requested rounded-up Kalshi fee `ceil(7*p*(1-p))/100` per $1 contract; elementary controls use the continuous approximation `0.07*p*(1-p)`. No live fee/spread data were queried.
7. **No live trading:** no bets, RFQs, order endpoints, recorders, or production processes were touched.

## 9. Verdict and recommendations

**NO EDGE.** The hypothesis that blowout-risk games create positive same-team starter NO correlation that can be monetized in 2/3-leg stacks is not supported in NBA or NFL. NHL shows a general positive same-team NO correlation and positive point-estimate ROI, but it is not blowout-specific, has wide CIs, small game counts, and does not survive multiplicity after accounting for all tests. Central-tight high-total cross-team YES stacks are not a positive edge.

No deployable fix is claimed. The only useful takeaways are risk/negative findings:

- Do not add a blowout-specific correlation credit for NBA/NFL same-team starter NO stacks; the apparent edge is marginal NO/under calibration that is smaller than the available price vig.
- For NHL, any same-team NO correlation credit should be treated as a general league/regime-wide effect, not a blowout filter, and must be validated on real executable Kalshi asks/fills before sizing.
- Avoid tight high-total cross-team YES stacks based on the current evidence; NHL is significantly negative after fees.

**Next extrapolation hooks:**

1. Re-run the regime cuts on a source that actually contains pregame NBA/NHL game spreads and totals (if a read-only derived snapshot is added later), so the literal `-12.5` / `-1.5` thresholds can be tested without proxies.
2. Forward-test the NHL same-team NO result on real Kalshi asks/RFQ fills with frozen thresholds and enough blowout games, and compare against all-game and tight-game controls in the same sample.
3. Collect enough tight high-total games (especially NBA/NFL) to estimate cross-team YES correlation and calibration with usable power before drawing conclusions about that regime.

## 10. Reproducibility

- Script: `fbq015_pace_blowout_corr.py` (read-only DB URI; deterministic seed hash via `zlib.crc32`; bootstrap B=400 pair / B=800 stack; seed 20261216).
- Run: `python3 fbq015_pace_blowout_corr.py > fbq015_run.log 2>&1` (exit 0; ~85 s).
- Detailed outputs: `fbq015_pair_stats.csv` (864 rows), `fbq015_stack_stats.csv` (288 rows), `fbq015_walkforward.csv` (36 rows), `fbq015_multiplicity.csv` (504 rows), JSON metrics `fbq015_pace_blowout_corr.json`.
