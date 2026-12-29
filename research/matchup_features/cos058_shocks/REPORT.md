# CoS-058 Part 2B: Shock & Redistribution "Model Lock" Features (0.35–0.70 & 0.40–0.60 Market Lines)

**Author:** Matchup Engineer | **Generated:** 2026-12-23 09:11 PST | **Data:** Multi-season expanding walk-forward (NBA 2023–26, NHL 2023–27, NFL 2023–25), `fbq015_legs.parquet` real offered asks (130,729 OOS legs in `0.35–0.70`), and `data/real_kalshi_combos.jsonl` (492 finalized Kalshi legs in `0.35–0.70`).

## Executive Answer to Blaine's Core Question

**Can ANY leak-free shock or role-redistribution feature turn a 40–60¢ (`0.40–0.60`) or `0.35–0.70` closing market line into an 80–95%+ true-probability lock?**

**NO.** Across **84,154 OOS prop rows** and **130,729 OOS real-offered-ask legs** in `0.35–0.70`:
1. **Zero** of 12 multi-season walk-forward shock models (`pretip_linear`, `pretip_gbdt`, `oracle_linear`, `oracle_gbdt` × NBA, NHL, NFL) beat the recalibrated market baseline (`B1`) in either `0.35–0.70` or `0.40–0.60` (`p_holm = 1.0`, `p_bh >= 0.90` in every sport).
2. **Even the ORACLE UPPER BOUND** (giving LightGBM 100% perfect same-game knowledge of every teammate DNP, starter promotion, actual NHL backup goalie, NFL RB1/WR1 out, and ex-post game-time wind) **produces `n = 0` legs at `p >= 0.75, 0.80, 0.85, 0.90`** inside `0.35–0.70` across all three sports.
3. **Why:** Closing book/market lines have **already repriced** injury/lineup shocks — and in NBA/NHL, closing lines slightly *over-inflate* hyped backup/teammate-out overs (every NBA/NHL over trigger rule hits `42–49%` vs `50%` market, `−7% to −22%` ROI).
4. **The Only Path to 80–95%+ Locks on 40–60¢ Asks:** Because even an oracle cannot beat a *repriced* 40–60¢ closing line by 30+ percentage points, genuine `80–95%+` locks on `40–60¢` asks can **only** come from **pre-repricing / stale-ladder execution** (capturing a stale 40–60¢ Kalshi ask in the minutes immediately after a breaking RB1-out / starting-C-out / confirmed-lineup shock *before* market makers reprice it to 85–95¢ — owned by Strategy Lab Part 2C). On repriced lines, `85–95%+` locks only exist on high-ask (`80–93¢`) alt-line rungs.

---

## Zero-Leakage & Causality Verification

All strictly pre-tip features (`pretip_*`) were verified with end-of-sample causality mutation tests (mutating all target-date box/minute/starter/usage stats to 0 or 999):
- **NBA (`build_nba_shocks.py`)**: `pretip_mutation_max_diff = 0.0` across all 20 `pretip_*` features (`79,105` player-games, 2023–26). `vacated_min` / `starter` same-game features strictly isolated in `oracle_*` per NBA Specialist (`cad54f6e3`).
- **NFL (`build_nfl_shocks.py`)**: `causality_mut_diff = 0.0` across all `pretip_*` features (`8,134` player-games, 2023–25). Per NFL Specialist (`ce64566d0`), timestamped `depth_charts_2025.csv` enforces `dt < game_date 00:00 UTC <= kickoff - 5m`, while untimestamped weekly `injuries_2025.csv` and observed game-time `wind`/`temp` are strictly isolated in `oracle_*` / `oracle_expost`.
- **NHL (`eval_cos058_shocks.py`)**: Per NHL Specialist (`d2f7f1f78`), post-game actual starter flags (`opp_backup`, `opp_goalie_b2b`) and same-game `miss_toi_F/D` are strictly isolated in `oracle_*`; `pretip_*` uses only prior-only `shift(1)` PP1/TOI role jumps and goalie-pull environment.
- **Housekeeping Fix**: `research/matchup_features/physicality/build_nba_physicality.py` fixed to compute `opp_pos_wt_prior` on the full `(gid, team, date, season) x posg` grid + `min=0` mutation test (**`mutation_test_max_diff = 0.0`**, commit `f61694b2a`).

---

## 1. Multi-Season Expanding Walk-Forward vs B1 (0.35–0.70 & 0.40–0.60)

Game-clustered bootstrap 95% CIs (`B = 1000`), Holm & BH adjusted p-values within each sport/slice. Negative `dBrier` / `dLL` = improvement over recalibrated market baseline `B1`.

### NBA (Train 2023-24 → Test 2024-25; Train 2023-25 → Test 2025-26)
| Slice | Model | n (games) | Folds Pass | dBrier vs B1 [95% CI] | dLL vs B1 [95% CI] | p_raw | p_bh | p_holm |
|---|---|---:|---:|---|---|---:|---:|---:|
| `0.35–0.70` | `pretip_linear` | 48,378 (874) | 0/2 | +0.000262 [+0.000104, +0.000407] | +0.000534 [+0.000206, +0.000832] | 1.000 | 1.000 | 1.000 |
| `0.35–0.70` | `pretip_gbdt` | 48,378 (874) | 1/2 | +0.000070 [−0.000050, +0.000179] | +0.000146 [−0.000098, +0.000364] | 0.853 | 1.000 | 1.000 |
| `0.35–0.70` | `oracle_linear` | 48,378 (874) | 0/2 | +0.000296 [+0.000114, +0.000468] | +0.000604 [+0.000233, +0.000956] | 0.998 | 1.000 | 1.000 |
| `0.35–0.70` | `oracle_gbdt` | 48,378 (874) | 1/2 | +0.000003 [−0.000124, +0.000103] | +0.000009 [−0.000249, +0.000217] | 0.489 | 1.000 | 1.000 |
| `0.40–0.60` | `pretip_gbdt` | 43,570 (874) | 1/2 | +0.000066 [−0.000057, +0.000184] | +0.000136 [−0.000114, +0.000376] | 0.825 | 1.000 | 1.000 |
| `0.40–0.60` | `oracle_gbdt` | 43,570 (874) | 1/2 | −0.000019 [−0.000151, +0.000086] | −0.000038 [−0.000305, +0.000176] | 0.357 | 1.000 | 1.000 |

### NHL (Expanding Test Folds: 2024-25, 2025-26, 2026-27)
| Slice | Model | n (games) | Folds Pass | dBrier vs B1 [95% CI] | dLL vs B1 [95% CI] | p_raw | p_bh | p_holm |
|---|---|---:|---:|---|---|---:|---:|---:|
| `0.35–0.70` | `pretip_linear` | 9,316 (284) | 0/3 | +0.000996 [+0.000168, +0.001832] | +0.002089 [+0.000370, +0.003816] | 0.992 | 0.992 | 1.000 |
| `0.35–0.70` | `pretip_gbdt` | 9,316 (284) | 0/3 | +0.000602 [+0.000003, +0.001223] | +0.001237 [−0.000011, +0.002527] | 0.975 | 0.992 | 1.000 |
| `0.35–0.70` | `oracle_linear` | 9,316 (284) | 1/3 | +0.000656 [−0.000191, +0.001571] | +0.001380 [−0.000372, +0.003299] | 0.931 | 0.992 | 1.000 |
| `0.35–0.70` | `oracle_gbdt` | 9,316 (284) | 1/3 | +0.000252 [−0.000354, +0.000896] | +0.000528 [−0.000725, +0.001848] | 0.785 | 0.992 | 1.000 |
| `0.40–0.60` | `pretip_gbdt` | 6,814 (284) | 0/3 | +0.000751 [+0.000051, +0.001471] | +0.001534 [+0.000105, +0.003001] | 0.987 | 0.987 | 1.000 |
| `0.40–0.60` | `oracle_gbdt` | 6,814 (284) | 0/3 | +0.000249 [−0.000437, +0.000956] | +0.000526 [−0.000881, +0.001966] | 0.751 | 0.987 | 1.000 |

### NFL (Expanding Test Folds: 2024, 2025)
| Slice | Model | n (games) | Folds Pass | dBrier vs B1 [95% CI] | dLL vs B1 [95% CI] | p_raw | p_bh | p_holm |
|---|---|---:|---:|---|---|---:|---:|---:|
| `0.35–0.70` | `pretip_linear` | 26,460 (388) | 0/2 | +0.000478 [−0.000248, +0.001211] | +0.000963 [−0.000495, +0.002442] | 0.897 | 0.913 | 1.000 |
| `0.35–0.70` | `pretip_gbdt` | 26,460 (388) | 1/2 | +0.000271 [−0.000341, +0.000822] | +0.000551 [−0.000691, +0.001659] | 0.798 | 0.913 | 1.000 |
| `0.35–0.70` | `oracle_linear` | 26,460 (388) | 0/2 | +0.000616 [−0.000242, +0.001457] | +0.001260 [−0.000479, +0.002961] | 0.913 | 0.913 | 1.000 |
| `0.35–0.70` | `oracle_gbdt` | 26,460 (388) | 0/2 | +0.000190 [−0.000502, +0.000795] | +0.000382 [−0.001017, +0.001600] | 0.689 | 0.913 | 1.000 |
| `0.40–0.60` | `pretip_gbdt` | 24,980 (388) | 1/2 | +0.000228 [−0.000369, +0.000782] | +0.000458 [−0.000744, +0.001574] | 0.750 | 0.904 | 1.000 |
| `0.40–0.60` | `oracle_gbdt` | 24,980 (388) | 0/2 | +0.000176 [−0.000522, +0.000804] | +0.000354 [−0.001049, +0.001610] | 0.672 | 0.904 | 1.000 |

**GBDT vs Linear Takeaway:** Depth-limited residual LightGBM (`max_depth=3, reg_lambda=25`) strictly outperformed L2-logistic in all 3 sports (lower Brier & LL overfitting penalty) because it shrinks noisy shock features toward zero, yet still could not beat `B1`.

---

## 2. The "Model Lock" Calibration Table (Real Offered Asks, `fbq015_legs.parquet`)

OOS predictions evaluated directly against real offered asks in `0.35–0.70` (`n=130,729`) and `0.40–0.60` (`n=109,228`).

| Sport | Model | Band | Bucket | n Legs (Games) | OOS Hit Rate [95% CI] | Mean Ask | Real-Ask ROI [95% CI] |
|---|---|---|---|---:|---|---:|---|
| NBA | `pretip_gbdt` | `0.35–0.70` | `p >= 0.60` | 7,932 (872) | 61.9% [60.9%, 62.9%] | 64.6¢ | −4.2% [−5.7%, −2.7%] |
| NBA | `pretip_gbdt` | `0.35–0.70` | `p >= 0.65` | 1,627 (729) | 65.7% [63.5%, 68.0%] | 67.7¢ | −2.9% [−6.3%, +0.5%] |
| NBA | `pretip_gbdt` | `0.35–0.70` | `p >= 0.70` | 24 (24) | 75.0% [58.3%, 91.7%] | 69.3¢ | +8.2% [−16.0%, +32.3%] |
| NBA | `pretip_gbdt` | `0.35–0.70` | `p >= 0.75..0.90` | **0** | — | — | — |
| NBA | `pretip_gbdt` | `0.40–0.60` | `p >= 0.60` | 177 (140) | 55.4% [48.5%, 62.3%] | 59.4¢ | −6.9% [−18.6%, +4.7%] |
| NBA | `oracle_gbdt` | `0.35–0.70` | `p >= 0.70` | 28 (28) | 78.6% [64.2%, 92.9%] | 69.3¢ | +13.2% [−7.7%, +33.8%] |
| NBA | `oracle_gbdt` | `0.40–0.60` | `p >= 0.60` | 179 (141) | 62.0% [55.5%, 69.0%] | 59.3¢ | +4.5% [−6.5%, +16.3%] |
| NHL | `pretip_gbdt` | `0.35–0.70` | `p >= 0.65` | 363 (156) | 64.7% [60.5%, 69.0%] | 67.1¢ | −3.7% [−10.3%, +2.6%] |
| NHL | `pretip_gbdt` | `0.35–0.70` | `p >= 0.70` | 18 (16) | 77.8% [58.8%, 94.4%] | 68.6¢ | +13.5% [−14.5%, +38.1%] |
| NHL | `pretip_gbdt` | `0.40–0.60` | `p >= 0.60` | 105 (60) | 51.4% [40.7%, 61.4%] | 58.6¢ | −12.2% [−30.2%, +4.7%] |
| NHL | `oracle_gbdt` | `0.35–0.70` | `p >= 0.70` | 19 (15) | 78.9% [61.9%, 94.4%] | 68.7¢ | +15.2% [−9.8%, +37.6%] |
| NFL | `pretip_gbdt` | `0.35–0.70` | `p >= 0.65` | 54 (52) | 64.8% [51.9%, 77.4%] | 67.1¢ | −3.5% [−22.3%, +15.5%] |
| NFL | `pretip_gbdt` | `0.40–0.60` | `p >= 0.60` | 41 (34) | 63.4% [47.5%, 79.5%] | 57.0¢ | +11.0% [−17.4%, +39.6%] |
| NFL | `oracle_gbdt` | `0.35–0.70` | `p >= 0.65` | 56 (53) | 67.9% [55.4%, 79.2%] | 66.6¢ | +2.1% [−16.2%, +19.1%] |
| **ALL 3** | **All Models** | **`0.35–0.70`** | **`p >= 0.75..0.90`** | **0** | — | — | — |

### Real-Ask Edge-Filtered ROI Summary (`fbq015_legs.parquet`, `0.35–0.70`)
- **NBA:** `pretip_gbdt` ROI when `p - ask > 0`: **−3.01%** (`n=4,025`); `oracle_gbdt`: **−2.36%** (`n=4,258`).
- **NHL:** `pretip_gbdt` ROI when `p - ask > 0`: **−2.88%** (`n=1,811`); `oracle_gbdt`: **−0.04%** (`n=1,794`, `+3.36%` at `edge >= 2%`, `n=740`).
- **NFL:** `pretip_gbdt` ROI when `p - ask > 0`: **−3.87%** (`n=2,106`); `oracle_gbdt`: **−3.79%** (`n=2,850`).

---

## 3. Shock-Feature Trigger Rules on `0.40–0.60` Market Lines

| Sport | Tag | Trigger Rule (Side) | n (games) | OOS Hit Rate [95% CI] | Mkt | Real-Ask ROI [95% CI] | p_raw | p_bh | p_holm |
|---|---|---|---:|---|---:|---|---:|---:|---:|
| NBA | `pretip` | `vac_min>=35 & min_jump>=4` (Over) | 3,812 (511) | 46.9% [45.2%, 48.6%] | 49.6% | −11.8% [−15.0%, −8.5%] | 1.000 | 1.000 | 1.000 |
| NBA | `pretip` | `backup_C & vac_pos>=20 & REB` (Over) | 105 (97) | 48.6% [38.7%, 59.8%] | 49.6% | −8.2% [−26.6%, +12.0%] | 0.565 | 1.000 | 1.000 |
| NBA | `oracle` | `starter_promo & vac_pos>=25` (Over) | 2,159 (432) | 48.6% [46.4%, 51.1%] | 49.7% | −8.6% [−12.9%, −3.8%] | 0.803 | 1.000 | 1.000 |
| NBA | `oracle` | `backup_C_promo (min>=12) & REB` (Over) | 74 (72) | 47.3% [36.4%, 60.3%] | 50.2% | −12.0% [−32.4%, +11.8%] | 0.677 | 1.000 | 1.000 |
| NBA | `oracle` | `backup_G_promo (min>=12) & AST/PTS` (Over) | 640 (279) | 48.0% [43.9%, 51.8%] | 49.6% | −9.4% [−17.0%, −2.1%] | 0.800 | 1.000 | 1.000 |
| NHL | `pretip` | `fav>=0.58 & opp_pull>=40s` (Over) | 247 (16) | 46.2% [40.1%, 51.5%] | 49.2% | −12.4% [−23.8%, −2.2%] | 0.862 | 1.000 | 1.000 |
| NHL | `oracle` | `opp_backup & points` (Over) | 734 (132) | 45.8% [41.3%, 50.1%] | 49.1% | −12.1% [−20.6%, −3.8%] | 0.937 | 1.000 | 1.000 |
| NHL | `oracle` | `miss_toi_F>=20 & pp_share>=0.40` (Over) | 599 (76) | 46.4% [42.0%, 50.7%] | 50.8% | −14.0% [−22.2%, −6.1%] | 0.979 | 1.000 | 1.000 |
| NFL | `pretip` | `snap_jump>=0.15 & tgt_jump>=0.05` (Over) | 995 (157) | 45.0% [37.8%, 52.1%] | 50.2% | −15.7% [−29.3%, −2.6%] | 0.932 | 0.982 | 1.000 |
| NFL | `pretip` | `2025_dc_promo_to_1` (Over) | 667 (103) | 41.1% [32.7%, 49.3%] | 49.9% | −22.7% [−38.2%, −6.9%] | 0.982 | 0.982 | 1.000 |
| NFL | `oracle_expost` | `RB1_out & dc_rb2 & rush_mkt (2025)` (Over) | 101 (26) | **68.3% [48.3%, 85.0%]** | 50.1% | **+28.6% [−9.2%, +60.0%]** | 0.034 | 0.153 | 0.272 |
| NFL | `oracle_expost` | `wind>=18_out & rec_mkt` (Under) | 344 (8) | **61.0% [50.4%, 72.5%]** | 50.2% | **+14.4% [−6.1%, +36.7%]** | 0.025 | 0.153 | 0.225 |
| NFL | `oracle_expost` | `RB1_out & rush_mkt (no RB2 guard)` (Over) | 650 (75) | 43.5% [36.2%, 50.4%] | 50.2% | −18.4% [−32.2%, −5.5%] | 0.971 | 0.982 | 1.000 |

---

## 4. Live Kalshi Combos Check (`data/real_kalshi_combos.jsonl`)

- **`0.35–0.70` ask band (ALL 3 sports, `n=492, g=181`, mean ask `61.4¢`):** hit rate `64.0%`, ROI `+4.6% [−1.7%, +11.5%]`. Existing model `p >= 0.75` (`n=34, g=24`, mean ask `67.1¢`) hit `82.4% [71.4%, 93.3%]` (ROI `+21.6%`), driven by `66–68¢` alt-line asks rather than `40–60¢` lines.
- **`0.40–0.60` ask band (ALL 3 sports, `n=203, g=95`, mean ask `54.8¢`):** hit rate `59.6%`, ROI `+9.0% [−3.6%, +21.4%]`. Existing model `p >= 0.65` (`n=15, g=11`, mean ask `55.9¢`) hit only **`53.3% [25.0%, 72.7%]`** (ROI `−2.0%`).

## Recommendation
Do **not** promote any shock feature as a closing-line model lock. Redirect lock-hunting on `40–60¢` asks exclusively to **Strategy Lab's pre-repricing stale-ladder capture** (specifically monitoring NFL RB1-out → depth-chart RB2 and NBA starting-C/G-out → rotation backup promotions *within minutes of official news before Kalshi reprices*).
