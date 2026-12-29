# Sweep 23 / H31 Findings: Kalshi CLV Predictive Power on `clv_ledger.csv` (Full + Post-Dec-8 OOS)

- **Date:** Thursday, Dec 24, 2026 ~3:05 PM PT (America/Los_Angeles) — updated after fixing the `clv_ledger.py` frozen-row grading & `slate_date` backfill bugs discovered in the 10:00 AM PT pass.
- **Preregistration:** `research/market_scout/prereg_2026-12-24_H31_clv_ledger_predictive_power.md` (committed in `7737fa7d3` **before** inspecting any outcome joins)
- **Script / Output:** `research/market_scout/sweep23_H31_clv_score.py`, `research/market_scout/sweep23_H31_results_2026-12-24.json` (read-only over `research/line_movement/clv/clv_ledger.csv`, regenerated Dec 24 3:00 PM PT)
- **Verdict:** **NULL / NO ACTIONABLE EDGE across H31a, H31b, H31c, and H31d** — **HIGH confidence** on **both** the full graded sample (`n = 3,967` unique closed Kalshi legs, `2,259` events) **and** the post-Dec-8 OOS slice (`n = 2,017` unique closed Kalshi legs, `1,273` events).

---

## 0. `clv_ledger.py` Grading & `slate_date` Fix (Dec 24 3:00 PM PT)
Earlier today (10:00 AM PT), H31's post-Dec-8 OOS slice had only `n = 5` unique graded legs because `research/line_movement/clv/clv_ledger.py` had three bugs:
1. **Frozen-row bug:** closed Kalshi rows older than 6h were frozen forever and never received `result` updates when `missed_legs_final_regrade` rows arrived later.
2. **Incomplete grade join:** `collect_kalshi()` only read `missed_legs_final` (ignoring `event == "settlement"` with `graded_complete == True` and `missed_legs_detail`, and not propagating conflict-free market outcomes across tickets for the same Kalshi ticker).
3. **Blank `slate_date`:** correction/regrade rows with `legs` lacked `ts_pt`/`slate_date`, leaving `1,688` graded closed Kalshi rows with blank `slate_date`.

Patched `research/line_movement/clv/clv_ledger.py` (dropping the 2 Dec 2 tickers with cross-ticket conflicts) and rebuilt `clv_ledger.csv` with `--no-scan --no-books`:
- Graded closed Kalshi rows: `3,259 -> 9,118` (`hit=7,813`, `miss=1,254`, `void=51`; blank `slate_date`: `1,688 -> 0`).
- Unique graded closed Kalshi legs: full `1,988 -> 3,967`; post-Dec-8 OOS (`slate_date >= "2026-12-09"`): `5 -> 2,017`.

---

## 1. Full Graded Sample (`n = 3,967` unique closed Kalshi legs, `2,259` events)

All ROI figures are **net after Kalshi taker fees** (`fee = 0.07 * p * (1 - p)`, `cost = p + fee`, equal-dollar-risked `mean(hit/cost - 1)`), with **10,000-iteration event-clustered bootstrap 95% CIs**.

- **Overall (`n = 3,967`, `2,259` events):** hit `86.21%` vs mean ask `86.22%` (`gap = -0.01 pp [-1.46, +1.42]`), **net-after-fee ROI = `-0.91% [-2.66%, +0.87%]`**.

### H31a — Paid CLV (`clv_pts > 0` vs `<= 0`) — **FAIL / NULL (HIGH confidence)**

| Slice | n | Events | Hit rate | Mean ask | `hit - ask` (95% CI) | Net-after-fee ROI (95% CI) |
|---|---:|---:|---:|---:|---|---|
| `clv_pts > 0` | 769 | 445 | 83.75% | 85.02% | `-1.27 pp [-4.78, +2.08]` | **`-2.69% [-7.19%, +1.52%]`** |
| `clv_pts <= 0` | 3198 | 1856 | 86.80% | 86.51% | `+0.29 pp [-1.26, +1.82]` | **`-0.48% [-2.42%, +1.44%]`** |

- Difference (`clv_pts > 0` minus `<= 0`): `-1.57 pp [-5.34, +2.17]`, `p = 0.407`.
- OLS slope of `(hit - ask)` on `clv_pts`: `-0.043 [-0.211, 0.150]`, `p = 0.627`.

### H31b — Spread-Neutral CLV (`clv_mid_pts`, `n = 2,043`) — **FAIL / NULL (HIGH confidence)**

| Bucket | n | Events | `hit - ask` (95% CI) | Net-after-fee ROI (95% CI) |
|---|---:|---:|---|---|
| `<= -2 pp` | 156 | 156 | `+1.44 pp [-4.41, +6.95]` | `+1.92% [-5.29%, +8.74%]` |
| `(-2 pp, 0)` | 470 | 468 | `+0.37 pp [-2.61, +3.23]` | `-0.40% [-4.02%, +3.07%]` |
| `[0, +2 pp)` | 1225 | 1221 | `+0.25 pp [-1.58, +2.04]` | `-0.69% [-2.90%, +1.45%]` |
| `>= +2 pp` | 192 | 192 | `-1.38 pp [-6.60, +3.60]` | `-2.76% [-8.99%, +3.29%]` |

- Difference (`>= +2 pp` minus `<= -2 pp`): `-2.82 pp [-10.31, +4.69]`, `p = 0.472`.
- OLS slope on `clv_mid_pts`: `-0.121 [-0.860, 0.610]`, `p = 0.699`.

### H31c — Sport & Market-Type Subgroups (Full Sample) — **0/10 PASS GATE**
All 10 subgroup cells (NBA, NHL, NCAAB, `player_prop`, `game_line` x `clv_pts > 0` and `clv_mid_pts >= +2 pp`) have **negative point-estimate net-after-fee ROI** (range `-0.86%` to `-9.94%`; every CI crosses 0).

### H31d — Adverse-Move Veto Signal (Full Sample) — **FAIL / NULL (HIGH confidence)**
- `clv_pts <= -3 pp`: `n = 471` (`329` events), gap `+0.46 pp [-3.65, +4.32]`, net ROI `+0.33% [-4.67%, +5.16%]`.

---

## 2. Post-Dec-8 OOS Slice (`slate_date >= "2026-12-09"`, `n = 2,017`, `1,273` events) — **HIGH CONFIDENCE**

- **Overall:** hit `90.33%` vs mean ask `90.12%` (`gap = +0.21 pp [-1.52, +1.84]`), **net-after-fee ROI = `-0.46% [-2.32%, +1.35%]`**.
- **H31a (`clv_pts > 0` vs `<= 0`): FAIL / NULL (HIGH confidence)**
  - `clv_pts > 0` (`n = 326`, `211` events): hit `86.20%` vs ask `88.77%`, gap `-2.57 pp [-7.58, +2.16]`, **net ROI `-3.61% [-9.19%, +1.59%]`**.
  - `clv_pts <= 0` (`n = 1691`, `1084` events): hit `91.13%` vs ask `90.38%`, gap `+0.75 pp [-1.02, +2.38]`, net ROI `+0.15% [-1.84%, +2.05%]`.
  - Difference: `-3.32 pp [-8.54, +1.56]`, `p = 0.201`; OLS slope `-0.047`, `p = 0.584`.
- **H31b (`clv_mid_pts`, `n = 1,080`): FAIL / -EV AT `>= +2 pp` (HIGH confidence)**
  - `<= -2 pp` (`n = 33`): gap `-10.97 pp [-25.91, +1.49]`, net ROI `-13.15% [-29.81%, +0.79%]`.
  - `(-2 pp, 0)` (`n = 256`): gap `+1.06 pp`, net ROI `+0.54% [-3.26%, +4.00%]`.
  - `[0, +2 pp)` (`n = 710`): gap `+1.98 pp [+0.02, +3.79]`, net ROI `+1.58% [-0.60%, +3.66%]`.
  - `>= +2 pp` (`n = 81`): hit `81.48%` vs ask `89.09%`, gap `-7.61 pp [-16.49, +0.74]`, **net ROI `-9.09% [-19.02%, -0.13%]`** (strictly negative 95% CI).
  - Difference (`>= +2 pp` minus `<= -2 pp`): `+3.36 pp [-12.16, +20.12]`, `p = 0.721`; OLS slope: `-0.254`, `p = 0.791`.
- **H31c Subgroups:** **0/10 PASS GATE** — all 10 cells have negative point-estimate net ROI (NBA `clv > 0`: `n = 289`, `-1.97% [-7.73%, +3.25%]`; `player_prop clv > 0`: `n = 298`, `-2.37% [-8.04%, +2.88%]`).
- **H31d (`clv_pts <= -3 pp`):** `n = 227` (`199` events), gap `-3.34 pp [-9.02, +1.82]`, net ROI `-4.53% [-10.87%, +1.34%]` (not significant, CI crosses 0).

---

## 3. Takeaway
Both the full sample (`n = 3,967`) and the post-Dec-8 OOS slice (`n = 2,017`) confirm with **HIGH confidence** that **beating the Kalshi closing mid (`clv_pts > 0` or `clv_mid_pts >= +2 pp`) does NOT predict positive net-after-fee taker ROI or a hit-rate lift over ask** (in fact, post-Dec-8 `clv_mid_pts >= +2 pp` was `-9.09% [-19.02%, -0.13%]`, `n = 81`). Large pregame Kalshi mid swings in either direction reflect thin-book noise/volatility rather than sharp closing information. Do not build a Kalshi-CLV filter or veto; sharp sportsbook/Pinnacle closes remain the only valid external benchmark.
