# FBQ-330 — Cross-Player Teammate-Spillover Substitutes for FBQ-308/310 Shooting-NO Clusters vs Kalshi RFQ Cross-Player Haircut

## Verdict

**NO EDGE / NO DEPLOYABLE FIX** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

There is a strong nominal signal in the coupled two-wing families: `B4_T3` (two distinct high-3PM-share wings, each `PTS NO + 3PM NO`, K=4) returns **+15.86%** in F1 and **+7.58%** in F2, and `C_ext5_T3` (same two wings plus primary-playmaker `AST NO`, K=5) returns **+23.35%** in F1 and **+17.73%** in F2. Both have much lower break-even haircut (`h_crit` 0.488–0.574) than the observed cross-player haircut reference (~0.618). However:

1. F2 clustered 95% ROI intervals include zero for every primary cell, including `B4_T3` `[-5.45%, +20.90%]` (date) / `[-5.34%, +22.28%]` (gid) and `C_ext5_T3` `[-5.20%, +42.87%]` / `[-4.65%, +41.19%]`.
2. Across the pre-specified full family of **48 tests** (32 cell ROI tests + 16 comparison tests), no cell passes full-family BH `q <= 0.05`; best full-family BH `q` for a cell is **0.144** (`B4_T3` F1, `C_ext5_T3` F1, `B4_T3_stackC2` F1). Only 3 comparison/cell tests have BH `q <= 0.05`.
3. No structural comparison beats its baseline on ROI in both folds with both clustered CIs positive and BH `q <= 0.05`. The closest is `B4_T3` vs `B4_T1` (same construction using low-share wings): F1 delta ROI **+43.30%** (significant, q=0.024) but F2 delta ROI **+14.54%** CI includes zero (q=0.352).

The antithesis of the parent FBQ-308/310 result is confirmed directionally: cross-player high-3PM-share wings produce strong positive joint dependence (`L_ratio` 2.45–3.15 vs independence) and low `h_crit`, but the edge is not statistically robust across both walk-forward folds at the observed cross-player RFQ haircut under full-family correction.

## Design

- **Universe:** NBA main-line NO legs (`alt_dist==0`, `side=='NO'`) from read-only `fs_parlay_legs.parquet` for markets `pts`, `reb`, `ast`, `tpm`; Nov 28–29 excluded. 73,146 leg rows / 17,073 player-games remain after exclusions. Team/opponent/pace/dvp joined from read-only `fs_nba_base.parquet` with 100% historical match on `gid` + lowercase player.
- **Causal features (prior dates only, train-only cutpoints):**
  - 3PM share = `3 * sum_prior_tpm / max(sum_prior_pts, 1)`; require >=5 prior games.
  - Primary playmaker per team-game = player with an `ast` leg and highest trailing AST/game (>=5 prior games), deterministic player tie-break.
  - F1 tercile edges on 2023-24: `(0.2553, 0.4180)`; F2 on 2023-24+2024-25: `(0.2700, 0.4257)`. `T3_high` = share > e2; `T1_low` = share <= e1.
  - Eligible wings in `T3_high` are same-team, distinct-player, with `PTS NO` and/or `3PM NO`.
- **Cross-player rule:** every ticket uses strictly distinct players (same-team teammates); no same-player tickets.
- **Folds:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; zero train/test `gid` and date overlap asserted for both.
- **Tickets:** `A_pts_T3`, `A_tpm_T3` (one T3 wing + PG AST, K=2), `A_cpl_T3` (one T3 wing PTS+TPM + PG AST, K=3), `B_pts_T3`, `B_tpm_T3` (two T3 wings, one stat each, K=2), `B4_T3` (two T3 wings, both PTS+TPM, K=4), `C_pts3_T3`, `C_tpm3_T3` (two T3 wings + PG AST, K=3), `C_ext5_T3` (two T3 wings both PTS+TPM + PG AST, K=5). Conditioned B4: `lowpace` (train q33 pace), `tough3` (mean wing `dvp_posg_tpm` <= train q33; lower dvp is the "tough" side), and union. Stacked synthetic cross-game combos C=2/C=3 sampled deterministically by date for `A_cpl_T3` and `B4_T3`.
- **Haircut/accounting:** cost = `prod_ask / H + fee`, with exact taker fee `ceil(0.07*p*(1-p)*100)/100` and maker stress `ceil(0.0175*p*(1-p)*100)/100`; primary H = **0.618**. `h_crit` = smallest H for which mean cost <= mean hit (taker fee). Profitable for H >= h_crit.
- **Inference:** B=1000 paired cluster bootstrap over dates and over gids; exact one-sided p from bootstrap; BH and Holm over the full 48-test family. EDGE requires a cell with positive ROI, both date and gid 95% CIs > 0 in **both** folds, and full-family BH q <= 0.05. DEPLOYABLE_FIX requires a structural comparison to beat its baseline on ROI in both folds with both CIs > 0 and BH q <= 0.05.

## RFQ haircut calibration (read-only)

Source: `data/real_kalshi_combos.jsonl` (1679 lines, 221 unique usable records after parsing referenced legs files). `H = product(side leg ask) / combo fill price`.

| Class | n | Median legs | H median | H q25–q75 |
|---|---:|---:|---:|---:|
| Cross-player (all known) | 61 | 37 | **0.6177** | 0.3146–0.8238 |
| Cross-player same-game | 1 | 4 | 0.9973 | — |
| Cross-player cross-game | 53 | 39 | 0.6177 | 0.2990–0.8389 |
| Cross-player game unknown | 7 | 37 | 0.5946 | 0.4593–0.7759 |
| Unknown player classification | 160 | 35 | 0.6171 | 0.4465–0.8308 |
| All single-game | 1 | 4 | 0.9973 | — |
| All cross-game | 183 | 33 | 0.6438 | 0.4629–0.8717 |
| Same-player fills | 0 | — | — | — |

Limitation: there are **no same-player fills** and only **one cross-player same-game fill** in the real ledger; the empirical reference H~0.618 comes almost entirely from cross-game multi-leg fills (usually ~35–40 legs), so it is an imperfect proxy for the same-game cross-player substitution tested here at K=2–5.

## Primary F1/F2 results (post-fee taker, H=0.618)

CI shown as `[date lower, date upper] [gid lower, gid upper]`; q is full-family BH from the 48-test family. `h_crit` is taker break-even haircut.

| Family | K | F1 n | F1 ROI [date CI] [gid CI] | F1 h_crit | F1 q | F2 n | F2 ROI [date CI] [gid CI] | F2 h_crit | F2 q |
|---|---:|---:|---|---:|---:|---:|---|---:|---:|
| A_pts_T3 | 2 | 1972 | -41.39% [-46.38%, -35.96%] [-46.62%, -36.21%] | 1.087 | 1.000 | 1778 | -42.22% [-47.42%, -37.21%] [-47.34%, -36.64%] | 1.104 | 1.000 |
| A_tpm_T3 | 2 | 1988 | -43.81% [-48.35%, -38.58%] [-48.79%, -38.75%] | 1.136 | 1.000 | 1783 | -41.52% [-47.19%, -36.13%] [-47.47%, -35.37%] | 1.089 | 1.000 |
| A_cpl_T3 | 3 | 1972 | -14.19% [-21.91%, -5.64%] [-22.40%, -6.27%] | 0.725 | 1.000 | 1778 | -13.60% [-21.73%, -5.99%] [-22.68%, -4.80%] | 0.720 | 1.000 |
| B_pts_T3 | 2 | 2330 | -45.35% [-50.73%, -39.69%] [-50.49%, -39.73%] | 1.173 | 1.000 | 2025 | -49.94% [-55.31%, -44.33%] [-55.14%, -44.16%] | 1.290 | 1.000 |
| B_tpm_T3 | 2 | 2369 | -48.06% [-53.24%, -43.40%] [-53.63%, -42.61%] | 1.232 | 1.000 | 2037 | -47.36% [-52.84%, -41.70%] [-52.04%, -41.83%] | 1.215 | 1.000 |
| **B4_T3** | 4 | 2330 | **+15.86%** [+1.24%, +31.14%] [+1.37%, +29.30%] | 0.534 | 0.144 | 2025 | **+7.58%** [-5.45%, +20.90%] [-5.34%, +22.28%] | 0.574 | 0.366 |
| C_pts3_T3 | 3 | 1863 | -43.99% [-53.00%, -34.49%] [-53.29%, -34.29%] | 1.096 | 1.000 | 1583 | -47.91% [-56.23%, -39.80%] [-56.32%, -38.26%] | 1.183 | 1.000 |
| C_tpm3_T3 | 3 | 1898 | -47.09% [-54.70%, -39.63%] [-55.99%, -37.66%] | 1.179 | 1.000 | 1594 | -43.81% [-52.63%, -35.20%] [-52.83%, -33.53%] | 1.111 | 1.000 |
| **C_ext5_T3** | 5 | 1863 | **+23.35%** [+1.64%, +46.13%] [+1.74%, +48.06%] | 0.488 | 0.144 | 1583 | **+17.73%** [-5.20%, +42.87%] [-4.65%, +41.19%] | 0.514 | 0.312 |
| B4_T3_lowpace | 4 | 1261 | +20.53% [-0.70%, +41.17%] [+1.05%, +41.12%] | 0.513 | 0.204 | 450 | +19.54% [-13.93%, +50.49%] [-12.08%, +50.34%] | 0.518 | 0.366 |
| B4_T3_tough3 | 4 | 341 | +18.71% [-13.92%, +60.74%] [-18.47%, +57.62%] | 0.520 | 0.379 | 440 | +18.93% [-11.51%, +50.26%] [-8.37%, +50.18%] | 0.519 | 0.366 |
| B4_T3_union | 4 | 1338 | +18.90% [-0.75%, +39.62%] [+0.26%, +38.05%] | 0.520 | 0.204 | 781 | +17.61% [-7.11%, +42.67%] [-6.18%, +41.11%] | 0.525 | 0.344 |
| A_cpl_T3_stackC2 | 6 | 4432 | +1.27% [-22.38%, +25.84%] [-21.76%, +24.70%] | 0.608 | 0.824 | 4200 | +0.27% [-21.11%, +25.43%] [-20.87%, +22.65%] | 0.616 | 0.861 |
| A_cpl_T3_stackC3 | 9 | 3432 | -32.16% [-66.00%, +8.11%] [-65.54%, +7.54%] | >10 | 1.000 | 3253 | -45.22% [-75.30%, -8.39%] [-74.85%, -7.87%] | >10 | 1.000 |
| **B4_T3_stackC2** | 8 | 4279 | **+48.36%** [+4.57%, +98.01%] [+7.07%, +92.80%] | 0.326 | 0.144 | 3765 | **+23.55%** [-9.16%, +59.76%] [-9.44%, +58.38%] | 0.429 | 0.344 |
| B4_T3_stackC3 | 12 | 3145 | -68.17% [-91.30%, -36.96%] [-91.39%, -37.01%] | >10 | 1.000 | 2623 | -96.53% [-100.00%, -89.21%] [-100.00%, -89.30%] | >10 | 1.000 |

Mechanism / L-ratio (actual joint hit / independence product probability): `B4_T3` F1 P_joint 0.171 vs baseline 0.0647 (`L=2.65`), F2 0.159 vs 0.0647 (`L=2.45`); `C_ext5_T3` F1 0.103 vs 0.0327 (`L=3.15`), F2 0.098 vs 0.0326 (`L=3.00`); `B4_T3_stackC2` F1 0.0323 vs 0.00428 (`L=7.54`), F2 0.0266 vs 0.00422 (`L=6.30`). This confirms strong positive teammate co-hit dependence, but market/prop asks already largely price it relative to the assumed cross-player H.

## Structural comparisons

| Comparison | F1 delta ROI [date CI] [gid CI] | F1 q | F2 delta ROI [date CI] [gid CI] | F2 q | Beats both folds |
|---|---|---:|---|---:|---|
| B4_T3 vs B4_T1 (high- vs low-share wings) | +43.30% [+22.32%, +64.44%] [+22.52%, +64.57%] | 0.024 | +14.54% [-7.13%, +34.23%] [-8.36%, +38.10%] | 0.352 | No |
| B4_lowpace vs B4 | +4.67% [-7.77%, +17.90%] [-7.87%, +17.59%] | 0.503 | +11.96% [-14.25%, +38.05%] [-14.28%, +42.06%] | 0.442 | No |
| B4_tough3 vs B4 | +2.85% [-32.53%, +37.42%] [-30.68%, +40.85%] | 0.824 | +11.35% [-14.77%, +38.37%] [-14.50%, +35.34%] | 0.418 | No |
| B4_union vs B4 | +3.03% [-10.00%, +15.74%] [-9.23%, +14.25%] | 0.681 | +10.03% [-6.51%, +27.55%] [-7.23%, +27.62%] | 0.366 | No |
| B4_stackC2 vs B4 | +32.49% [-1.54%, +69.29%] [-5.07%, +75.06%] | 0.277 | +15.97% [-11.39%, +42.60%] [-13.92%, +49.40%] | 0.379 | No |
| B4_stackC3 vs B4 | -84.04% [-108.09%, -54.33%] [-110.63%, -47.65%] | 1.000 | -104.11% [-118.57%, -89.21%] [-119.27%, -89.69%] | 1.000 | No |

`B4_T3` vs `B4_T1` also favored high-share wings on `h_crit` in F1 but not robustly in F2 (F1 delta h_crit -0.325, F2 -0.091; both-CI/`q` gate not met). No conditioned or stacked variant passes the deployable-fix gate.

## Multiplicity and fee stress

- Full family size: **48** (32 cell tests + 16 comparison-metric tests).
- BH `q <= 0.05`: **3** tests; Holm `q <= 0.05`: **2**; min BH q = **0.0240**; min Holm q = **0.0480**; min raw p = **0.000999**.
- Cell-only BH best q = **0.144** (`B4_T3` F1, `C_ext5_T3` F1, `B4_T3_stackC2` F1). No cell has cell-only BH q <= 0.05 in F2.
- Maker fee stress and ROI at H grids `{0.55, 0.618, 0.70, 0.7705, 0.85, 1.00}` are in the JSON for both taker and maker. At H=0.618 maker ROI improves modestly but does not change inference because CI/q gates fail; at H=0.7705 the taker cells approach/enter positive territory per `h_crit` but this is stress, not the primary benchmark.

## Forward F3 (Dec-2026, zero refit)

Forward file has 7,280 NBA rows, 1,463 `alt_dist==0` NO rows after filters; team assigned for 1,057, causal share finite for 1,340. With F2 train edges zero-refit, only low-K single-wing families are evaluable: `A_pts_T3` n=49 ROI -41.17%, h_crit 1.079, q=1.0; `A_tpm_T3` n=56 ROI -43.14%, h_crit 1.119, q=1.0. Coupled families are too small: `A_cpl_T3` n=22, `B4_T3` n=2, `C_ext5_T3` n=1 (all insufficient). F3 provides no confirmation; it is reported for completeness only.

## Caveats / limits

- The real RFQ ledger contains **no same-player fills** and only **one cross-player same-game fill**; observed same-game cross-player H could differ materially from the ~0.618 cross-game/cross-player reference. The edge gate here is anchored to that reference, as pre-specified.
- `dvp_posg_tpm` is a weak proxy for opponent 3PT defense: correlation with same-season actual 3PM is +0.056 (2023-24), +0.032 (2024-25), -0.022 (2025-26), pooled +0.023. `tough3` cells should be read as a low-dvp split, not a validated causal defensive matchup effect.
- `B4_T3_stackC3` and `A_cpl_T3_stackC3` include 12-leg/9-leg combos whose product ask hits the 1-cent fee floor; their very negative ROI is consistent with minimum-fee drag on deep longshots, not a bug.
- Pace conditioning drift is visible: train q33 pace is 100.17 (F1) and 99.91 (F2), while test seasons average 100.23 (2024-25) and 100.92 (2025-26), so `B4_lowpace` coverage shifts from n=1261 in F1 to n=450 in F2.
- Read-only inputs only; no SQLite opened; no live models/recorders/daemons/APIs/secrets/bets; no raw prediction dumps retained; no commit/push.

## Artifacts

- `research/freebuff_runs/fbq330_shooting_no_cross_player_rfq_substitutes.py`
- `research/freebuff_runs/fbq330_shooting_no_cross_player_rfq_substitutes.json`
- `research/freebuff_runs/fbq330_shooting_no_cross_player_rfq_substitutes.md`
- Read-only inputs: `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `fs_parlay_forward_legs.parquet`, `data/real_kalshi_combos.jsonl` (+ referenced legs files).
