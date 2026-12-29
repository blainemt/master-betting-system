# CoS-061 Track C v2 — All-Sports Joint MC + State-Space Powered by Track A/B (`71f46f881` + `075a74eaa`)

**Date:** 2026-12-23 (PT) | **Live Wiring:** **0 live wiring** (strictly offline research, read-only, no production files touched)  
**Reproducibility:** `SEED=20261223`, `B=2000` paired game-clustered AND date-clustered bootstraps, BH & Holm multiplicity adjustments, exact Kalshi taker ceil fee `ceil(7 * ask * (1 - ask)) / 100` (continuous `0.07 * ask * (1 - ask)` alongside).  
**Causality Verification:** Zero `event_id`/`gid` overlap across folds in all 3 sports; explicit target-mutation tests passed with `max_diff == 0.0` on NBA (2026-04-12), NHL (2026-10-20), and NFL (2026-01-04). NBA uses strictly prior-only `ta_nba_starter_rate10` / `ta_nba_starter_stab10` (0 post-game `starter_pf`) and strictly `pretip_*` (18 cols, 0 `oracle_*`).

---

## 1. Hard Pass Gate Verdicts & Lead Counterarguments

- **Pooled Verdict:** **`KILL` (DO NOT PROMOTE; 0 LIVE WIRING)** — **Confidence: High**
- **Per-Sport Verdicts:** **NBA: `KILL` (High)** | **NHL: `KILL` (High)** | **NFL: `KILL` (High)**
- **Multiplicity Pass Count (Primary 16-test family: 8 OOS folds x Brier/LL game-clustered vs `B1_recal`):** **0 / 16 at BH < 0.05** and **0 / 16 at Holm < 0.05**.

### Lead Counterarguments (Why Track C v2 Failed to Extract Alpha That Tabular GBDTs Missed)
1. **Stripping out B1 re-calibration confounding eliminates the apparent F2 NBA gain:** In NBA F2 (2025-26, n=23,975), B1_recal + C1C2_v2 beats raw B1 by -0.000305 [-0.000588, -0.000032] (p_game=0.014), but against strictly re-calibrated B1_recal = sigmoid(a + b_mkt * logit(B1)) the delta collapses by 85% to **-0.000045 [-0.000148, +0.000061]** (p_game=0.186, p_holm=1.0). In NBA F1 (2024-25, n=25,256), B1_recal + C1C2_v2 is **worse** than B1_recal (+0.000084 [-0.000074, +0.000241]).
2. **Adding Track A/B + 18 pretip_* shocks did NOT beat Track C v1 on NBA:** Standalone C1C2_v2 trails C1C2_v1 by +0.001501 in F1 and +0.000813 in F2, and anchored B1_recal + C1C2_v2 vs B1_recal + C1C2_v1 is statistically zero (+0.000027 in F1, -0.000024 in F2).
3. **NHL fails forward generalization and loses money on real Dec 3-21 Kalshi asks:** While NHL F1 (-0.000184 [-0.000738, +0.000371]) and F2 (-0.000312 [-0.000838, +0.000209]) are directionally negative (both game CIs cross zero), the 2026-27 PBP fold (F2b, n=4,147) worsens Brier (+0.000336 [-0.000156, +0.000812]), and zero-refit F3 Real Kalshi Dec 3-21 player_points asks (n=2,125/2,126 matched, 99 games, 14 dates) degrades Brier significantly (**+0.000711 [+0.000151, +0.001297]**, dLL +0.002254 [+0.000311, +0.004377]) with **-1.48% [-4.85%, +1.90%]** exact ceil-fee ROI at edge > 0pp (n=1,445; worse than B1_recal -0.87%) and **-5.29% [-12.15%, +1.12%]** at edge > 2pp (n=344).
4. **NFL Opportunity-Tree Compound MC fails both folds outright:** Both NFL F1 (2024, n=13,825: **+0.000655 [+0.000082, +0.001253]**, significantly worse than B1_recal) and F2 (2025, n=14,584: **+0.000139 [-0.000187, +0.000477]**) degrade Brier and LogLoss vs B1_recal.
5. **Core structural diagnosis:** Closing prop markets (B1) already price pregame spread/total game scripts, historical player role/rotation tendencies, and lagged team/opponent defensive profiles. Neither tabular residuals (Matchup Engineer: 0 / 21) nor generative MC + Kalman state-space simulators (0 / 16) beat closing B1_recal using lagged historical boxscore/PBP features alone without faster real-time pre-tip information.

---

## 2. Verified All-Sports Walk-Forward Results (B1_recal + C1C2_v2 vs B1_recal)

| Sport | Fold | Test n (Games / Dates) | dBrier vs B1_recal (Game 95% CI) | dBrier (Date 95% CI) | dLogLoss (Game 95% CI) | p_raw (Brier) | p_BH (16) | p_Holm (16) |
|---|---|---:|---|---|---|---:|---:|---:|
| NBA | `F1_2425` | 25,256 (439 / 162) | `+0.000084 [-0.000074, +0.000241]` | `+0.000084 [-0.000061, +0.000237]` | `+0.000175 [-0.000115, +0.000493]` | 0.8611 | 0.9950 | 1.0000 |
| NBA | `F2_2526` | 23,975 (435 / 161) | `-0.000045 [-0.000148, +0.000061]` | `-0.000045 [-0.000147, +0.000057]` | `-0.000095 [-0.000318, +0.000124]` | 0.1859 | 0.7436 | 1.0000 |
| NHL | `F1_2425` | 3,035 (96 / 96) | `-0.000184 [-0.000738, +0.000371]` | `-0.000184 [-0.000771, +0.000401]` | `-0.000403 [-0.001634, +0.000749]` | 0.2789 | 0.7436 | 1.0000 |
| NHL | `F2_2526` | 3,093 (92 / 92) | `-0.000312 [-0.000838, +0.000209]` | `-0.000312 [-0.000828, +0.000200]` | `-0.000682 [-0.001796, +0.000447]` | 0.1329 | 0.7436 | 1.0000 |
| NHL | `F2b_2627_early` | 4,147 (96 / 14) | `+0.000336 [-0.000156, +0.000812]` | `+0.000336 [-0.000143, +0.000797]` | `+0.000827 [-0.000298, +0.001905]` | 0.9130 | 0.9950 | 1.0000 |
| NHL | `F3_Kalshi_Dec3_21` | 2,125 (99 / 14) | `+0.000711 [+0.000151, +0.001297]` | `+0.000711 [+0.000259, +0.001140]` | `+0.002254 [+0.000311, +0.004377]` | 0.9950 | 0.9950 | 1.0000 |
| NFL | `F1_2024` | 13,825 (193 / 51) | `+0.000655 [+0.000082, +0.001253]` | `+0.000655 [+0.000106, +0.001188]` | `+0.001454 [+0.000207, +0.002745]` | 0.9860 | 0.9950 | 1.0000 |
| NFL | `F2_2025` | 14,584 (195 / 48) | `+0.000139 [-0.000187, +0.000477]` | `+0.000139 [-0.000203, +0.000464]` | `+0.000271 [-0.000395, +0.001006]` | 0.7986 | 0.9950 | 1.0000 |

### Standalone C1C2_v2 Diagnostics vs B1_raw (and NBA v2 vs v1)
- **NBA F1 (2024-25):** Standalone v2 vs v1 dBrier = `+0.001501 [+0.000716, +0.002299]`; vs B0 = `+0.002343 [-0.000254, +0.004731]`; vs B1_raw = `+0.019638 [+0.017566, +0.021630]`. Anchored B1_recal+v2 vs B1_recal+v1 = `+0.000027 [-0.000032, +0.000082]`.
- **NBA F2 (2025-26):** Standalone v2 vs v1 dBrier = `+0.000813 [+0.000033, +0.001512]`; vs B0 = `-0.000051 [-0.002373, +0.002224]`; vs B1_raw = `+0.016192 [+0.014047, +0.018302]`. Anchored B1_recal+v2 vs B1_recal+v1 = `-0.000024 [-0.000063, +0.000014]`.
- **NHL Standalone v2 vs B1_raw:** F1 `+0.002647 [-0.000412, +0.005775]`, F2 `+0.000613 [-0.002373, +0.003800]`, F2b `+0.005834 [+0.003242, +0.008479]`, F3 vs B1_mid `+0.005003 [+0.002384, +0.007727]`.
- **NFL Standalone v2 vs B1_raw:** F1 `+0.026169 [+0.021573, +0.030675]`, F2 `+0.024635 [+0.019709, +0.029789]`.

---

## 3. Zero-Refit NHL F3 Real Kalshi Asks (Dec 3-21, 2026, player_points, n=2,125 / 2,126)

Model and calibrator frozen strictly on 2023-24..2026-10-20; Kalman skater states advanced causally through Dec 21 using data/raw/nhl_box/*.json (game_date < tip_date).

| Model | Edge Filter | n Bets | Hit Rate | Mean Ask | Exact Ceil-Fee ROI (Game 95% CI) | Exact Ceil-Fee ROI (Date 95% CI) | Cont-Fee ROI (Game 95% CI) |
|---|---|---:|---:|---:|---|---|---|
| `standalone_v2` | `edge_gt_0pp` | 1,143 | 79.88% | 0.807 | `-2.83% [-6.64%, +0.85%]` | `-2.83% [-6.06%, +0.29%]` | `-2.30% [-6.12%, +1.39%]` |
| `standalone_v2` | `edge_gt_2pp` | 782 | 76.98% | 0.786 | `-3.94% [-8.53%, +0.56%]` | `-3.94% [-8.83%, +0.48%]` | `-3.39% [-8.01%, +1.13%]` |
| `standalone_v2` | `edge_gt_5pp` | 372 | 73.12% | 0.748 | `-4.49% [-11.05%, +1.89%]` | `-4.49% [-11.21%, +1.85%]` | `-3.84% [-10.46%, +2.59%]` |
| `B1_recal` | `edge_gt_0pp` | 1,248 | 82.61% | 0.820 | `-0.87% [-4.29%, +2.40%]` | `-0.87% [-4.46%, +2.98%]` | `-0.40% [-3.82%, +2.88%]` |
| `B1_recal` | `edge_gt_2pp` | 0 | -- | -- | -- | -- | -- |
| `B1_recal` | `edge_gt_5pp` | 0 | -- | -- | -- | -- | -- |
| `B1_recal_plus_v2` | `edge_gt_0pp` | 1,445 | 81.94% | 0.817 | `-1.48% [-4.84%, +1.90%]` | `-1.48% [-4.42%, +1.45%]` | `-0.97% [-4.35%, +2.45%]` |
| `B1_recal_plus_v2` | `edge_gt_2pp` | 344 | 74.13% | 0.766 | `-5.29% [-12.15%, +1.12%]` | `-5.29% [-11.05%, +0.91%]` | `-4.74% [-11.64%, +1.72%]` |
| `B1_recal_plus_v2` | `edge_gt_5pp` | 9 | 88.89% | 0.691 | `+25.00% [-11.36%, +45.63%]` | `+25.00% [+0.29%, +45.53%]` | `+25.92% [-10.72%, +46.59%]` |

---

## 4. Ops, Memory, and Causality Audit

| Sport | Script | Runtime | Peak RSS | Causality Mutation Proof (max_diff) |
|---|---|---:|---:|---|
| NBA | `run_nba_v2.py` | 239.45s | 1068.43 MB* | `0.0` (2026-04-12, n=19 pg) |
| NHL | `run_nhl_v2.py` | 31.23s | 526.84 MB | `0.0` (2026-10-20, n=288 pg) |
| NFL | `run_nfl_v2.py` | 26.04s | 332.54 MB | `0.0` (2026-01-04, n=97 pg) |

*Note: NBA ran first with CHUNK_SIZE=4000 float64 MC arrays (peaking at 1,068 MB transiently inside the process before exit); NHL and NFL were tightened to CHUNK_SIZE=1000 float32 MC arrays, staying strictly < 550 MB (515.9 MB and 332.5 MB). All 3 sports ran in separate nice -n 15 2-thread processes with zero impact on live services.
