# Sweep 15 / Edge Scout E1 — Fresh OOS Final Findings (NBA Wide-Spread, Sub-0.80 Model p, Dec 8–21, 2026)

- **Author:** Kalshi Market Scout
- **Date:** Wednesday, Dec 23, 2026 ~2:00 PM PT (America/Los_Angeles)
- **Preregistration:** `research/market_scout/prereg_2026-12-08_sweep15_E1_wide_spread.md` (frozen Dec 8 ~3:10 PM PT, commit `6581d7d3f`, before any Dec 8+ NBA game tipped; final look scheduled on/after Dec 22 PT)
- **Script & Results:** `research/market_scout/sweep15_E1_oos_score.py`, `research/market_scout/sweep15_E1_oos_results_2026-12-23.json` (read-only on `research/forward_tracker/log.jsonl` and `results.jsonl`; 0 API calls needed; paper only)
- **Execution Audit (Step 1 status):** No new waves in `data/real_kalshi_combos.jsonl` (1,679 rows; Dec 23 8 fills already audited in `research/execution_audit/2026-12-23.md`) or `research/bankroll_scaling/safe_leg_requote_log.jsonl` (646 rows).

---

## Executive Summary (Blunt Verdict)

- **Primary Verdict (Edge Scout E1, `S*` = NBA props, spread >= 4c, `model_p < 0.80`): `-EV shown` (HIGH confidence).**
- **Fresh OOS (Dec 8–21 PT, n = 442 legs, 58 games, 40 games with a miss — clears the prereg size bar of >=30 games and >=5 games with a miss):**
  - Hit rate = **70.36%** vs `mean_model_p` = **62.06%** (`+8.30 pp`), `mean_cal_p` = **76.37%** (`-6.01 pp`), `mean_ask` = **78.51%** (`-8.14 pp`), `mean_fee` = **1.15c**.
  - **Net ROI after Kalshi taker fees = -11.67%** (`-$41.08` on `$352.08` cost), game-clustered 95% CI **[-18.04%, -4.83%]** (upper bound `-4.83% < 0`).
- **Why E1 fails — two distinct regimes inside `S*`:**
  1. **4–9c spreads (`S_4to9c`, n = 253, 56 games): dead-flat break-even.** Hit rate **78.66%** beats `model_p` (**69.10%**, `+9.56 pp`) and barely edges `ask` (**77.38%**, `+1.28 pp`), but the **1.20c** taker fee wipes out the entire ask gap -> **+0.10% net ROI** (`+$0.20` on `$198.80`, CI **[-5.99%, +6.34%]**). Not an edge.
  2. **>=10c spreads (`S_ge10c`, n = 189, 29 games): severe trap, accounting for 100% of the dollar loss.** Hit rate **59.26%** vs `ask` **80.02%** (`-20.76 pp`) -> **-26.93% net ROI** (`-$41.28` on `$153.28`, CI **[-35.71%, -15.42%]**). Median bid is **47c**, median ask **78c** (median spread **29c**), and **115/189** were last logged >6h before tip (median **1,315 min** to tip). Even when **fresh (<=120m to tip, n = 52)**, `S_ge10c` hits **71.15%** vs **81.46%** ask (**-13.74% ROI**); when **stale (>120m, n = 137)** it hits **54.74%** vs **79.47%** ask (**-32.06% ROI**).
- **Calibration trap for Model Researcher:** `cal_p` is pulled upward by wide-spread asks, over-predicting hit rate by **+6.01 pp** on `S*` and **+17.20 pp** on `S_ge10c` (+7.6 pp even when fresh <=120m; +20.8 pp when stale >120m). Raw `model_p` is under-confident by **-8.30 pp** on `S*` (`-9.56 pp` on 4–9c), but Kalshi's ask already prices that in and more.
- **Full 5x3 OOS grid (8,899 settled NBA legs, 68 games):** Pooled net ROI = **-2.09%** (CI **[-3.04%, -1.15%]**, `-$156.66` on `$7,506.66`). **0 of 15** spread x `model_p` cells have a CI lower bound > 0.

---

## 1. Data Hygiene & Window Accounting

- **Source:** `research/forward_tracker/log.jsonl` (sport == `nba`, last snapshot strictly before tip per `leg`) joined to `research/forward_tracker/results.jsonl`.
- **In-sample (Dec 3–7 PT):** 2,518 pre-tip legs (18 games, 5 dates) -> **63 scalar dropped**, 0 missing -> **2,455 binary settled legs** (1,476 `no`, 979 `yes`). Exact reproduction of Dec 8 `sweep15_E1_results.json`.
- **Fresh OOS (Dec 8–21 PT):** 9,128 pre-tip legs (68 games, 9 dates: Dec 8, 10, 11, 12, 13, 16, 17, 18, 21; no NBA tracker rows on Dec 9, 14, 15, 19, 20) -> **229 scalar dropped**, **0 missing** from `results.jsonl` -> **8,899 binary settled legs** (5,356 `no`, 3,543 `yes`). Zero null `ask/bid/model_p/cal_p`; spread range 1c–97c.
- **Fee formula:** Exact Kalshi taker fee, `ceil_to_centicent(P + 0.07 * P * (1 - P)) - P`, 1 contract per leg at side-specific `ask`. CIs: game-clustered bootstrap, 5,000 draws, seed `20261208`.

---

## 2. Primary & Secondary Results (Fresh OOS: Dec 8–21 PT, 68 Games)

| Slice | n | Games (w/ miss) | Hit | Mean model_p | Mean cal_p | Mean ask | Hit - model | Hit - ask | Net ROI after fee | 95% CI (game-clustered) | Med min to tip |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **`S*` = sp >= 4c, model_p < 0.80 (PRIMARY)** | **442** | **58 (40)** | **.7036** | **.6206** | **.7637** | **.7851** | **+.0830** | **-.0814** | **-11.67%** | **[-18.04%, -4.83%]** | 60.0 |
| `S_4to9c` (4–9c only) | 253 | 56 (33) | .7866 | .6910 | .7630 | .7738 | +.0956 | +.0128 | +0.10% | [-5.99%, +6.34%] | 47.3 |
| `S_ge10c` (>=10c, thin/stale) | 189 | 29 (20) | .5926 | .5265 | .7646 | .8002 | +.0661 | -.2076 | **-26.93%** | **[-35.71%, -15.42%]** | 1315.0 |
| `S*` YES side | 172 | 44 (23) | .7442 | .6119 | .7677 | .7910 | +.1323 | -.0468 | -7.23% | [-17.62%, +2.89%] | 52.8 |
| `S*` NO side | 270 | 52 (35) | .6778 | .6262 | .7611 | .7813 | +.0516 | -.1035 | **-14.53%** | **[-21.68%, -6.12%]** | 83.0 |
| All OOS NBA legs | 8,899 | 68 (68) | .8259 | .8042 | .8305 | .8344 | +.0217 | -.0085 | **-2.09%** | **[-3.04%, -1.15%]** | 53.1 |

### `S*` by NBA Prop Series (OOS)

| Series | n | Games | Hit | Mean model_p | Mean ask | Net ROI after fee | 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|
| `KXNBAPTS` | 116 | 41 | .6810 | .6231 | .7789 | **-13.86%** | [-24.58%, -2.39%] |
| `KXNBAREB` | 128 | 42 | .6953 | .6117 | .7850 | **-12.70%** | [-20.75%, -3.26%] |
| `KXNBA3PT` | 118 | 46 | .7034 | .6436 | .7832 | -11.50% | [-22.83%, +0.41%] |
| `KXNBAAST` | 80 | 35 | .7500 | .5975 | .7969 | -7.17% | [-17.02%, +5.33%] |

Every single NBA prop series inside `S*` is negative after fees (-7.2% to -13.9%).

---

## 3. Full OOS Spread & Spread x Model-p Grid (Dec 8–21 PT)

### By Spread Bucket (all `model_p`)

| Spread | n | Games | Hit | Mean model_p | Mean cal_p | Mean ask | Hit - ask | Net ROI | 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1c | 4,848 | 68 | .8199 | .8052 | .8196 | .8217 | -.0018 | -1.38% | [-2.46%, -0.24%] |
| 2c | 2,428 | 68 | .8435 | .8209 | .8466 | .8504 | -.0069 | -1.79% | [-3.56%, -0.04%] |
| 3c | 826 | 68 | .8390 | .8145 | .8489 | .8541 | -.0151 | -2.70% | [-6.14%, +0.50%] |
| 4–9c | 571 | 63 | .8581 | .7981 | .8445 | .8515 | +.0067 | -0.19% | [-3.26%, +2.77%] |
| >=10c | 226 | 33 | .6372 | .5833 | .7891 | .8199 | -.1827 | **-23.21%** | **[-32.15%, -11.83%]** |

### Spread x `model_p` Grid (15 cells — 0/15 positive CI)

| Cell | n | Games | Hit | Mean model_p | Mean ask | Hit - ask | Net ROI | 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `1c \| <.70` | 606 | 68 | .7525 | .6527 | .7498 | +.0027 | -1.36% | [-6.20%, +3.17%] |
| `1c \| .70-.80` | 1,609 | 68 | .7601 | .7506 | .7548 | +.0053 | -0.94% | [-3.32%, +1.37%] |
| `1c \| >=.80` | 2,633 | 68 | .8720 | .8736 | .8791 | -.0071 | -1.62% | [-3.03%, -0.22%] |
| `2c \| <.70` | 259 | 66 | .7375 | .6476 | .7583 | -.0208 | -4.35% | [-11.05%, +2.28%] |
| `2c \| .70-.80` | 638 | 68 | .7727 | .7530 | .7824 | -.0097 | -2.68% | [-6.97%, +1.45%] |
| `2c \| >=.80` | 1,531 | 68 | .8909 | .8784 | .8944 | -.0034 | -1.09% | [-2.93%, +0.66%] |
| `3c \| <.70` | 109 | 54 | .6972 | .6411 | .7542 | -.0570 | -9.11% | [-19.57%, +0.60%] |
| `3c \| .70-.80` | 225 | 56 | .7956 | .7539 | .7885 | +.0070 | -0.55% | [-6.96%, +5.96%] |
| `3c \| >=.80` | 492 | 67 | .8902 | .8806 | .9061 | -.0159 | -2.37% | [-6.07%, +1.02%] |
| `4-9c \| <.70` | 131 | 46 | .7481 | .6343 | .7447 | +.0034 | -1.30% | [-12.14%, +9.29%] |
| `4-9c \| .70-.80` | 122 | 38 | .8279 | .7518 | .8051 | +.0228 | +1.49% | [-5.45%, +8.78%] |
| `4-9c \| >=.80` | 318 | 53 | .9151 | .8833 | .9133 | +.0018 | -0.38% | [-4.75%, +3.31%] |
| `>=10c \| <.70` | 170 | 28 | .6000 | .5028 | .8003 | -.2003 | **-26.03%** | [-35.13%, -13.63%] |
| `>=10c \| .70-.80` | 19 | 10 | .5263 | .7391 | .7989 | -.2726 | **-35.01%** | [-69.16%, -2.46%] |
| `>=10c \| >=.80` | 37 | 15 | .8649 | .8735 | .9205 | -.0557 | -6.54% | [-20.94%, +4.66%] |

---

## 4. Actionable Handoffs

1. **Edge Scout (`LEADERBOARD.md` E1):** Mark **E1 (NBA wide-spread, sub-0.80 model p)** as **Failed OOS (`-EV shown`, HIGH confidence)**. Primary slice `S*` lost **-11.67%** (CI **[-18.04%, -4.83%]**, n=442, 58 games); 4–9c was dead-flat **+0.10%** (CI [-5.99%, +6.34%], n=253); >=10c was **-26.93%** (CI [-35.71%, -15.42%], n=189). Close E1 permanently.
2. **Bet Placer:** **Hard-exclude NBA prop legs with `spread >= 10c`** (OOS all-p ROI **-23.21%**, CI [-32.15%, -11.83%], n=226; sub-0.80 **-26.93%**). Even when freshly quoted (<=120m to tip), `>=10c` sub-0.80 legs lose **-13.74%**. Do not relax the model floor to chase 4–9c spreads (+0.10% break-even, CI spans 0).
3. **Model Researcher:** Do not anchor or blend `cal_p` to the Kalshi ask when `spread >= 10c` (thin/one-sided books). On `S_ge10c`, `cal_p` averaged **76.46%** against a **59.26%** actual hit rate (**+17.20 pp** over-confidence; +7.6 pp even on fresh <=120m quotes). On 4–9c sub-0.80 legs, raw `model_p` is under-confident by **-9.56 pp**, while `cal_p` is close (**-2.35 pp**).
4. **Next scheduled forward scorings:** H23 (Dec 25), Sweep 4b/H7 1H YES F3 forward (Dec 29), H28 PROT YES (Jan 1), H27 live legs (Jan 11), H12 NFL alt-spread (post-Week 18).
