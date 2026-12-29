# Sweep 25 / H23 Out-of-Sample Findings: Per-Leg Gate `model_p >= side_ask` on NBA-Prop Combos

- **Date:** Friday, Dec 25, 2026 ~10:05 AM PT (America/Los_Angeles)
- **Preregistration:** `research/market_scout/prereg_2026-12-10_H23_leg_edge_gate.md`
  - Primary commit: `14e7fc6beed896c67c7cb93e68bb26a9442fe907` (Dec 10 2026, 7:50:05 PM PT, frozen **before** outcomes)
  - Addendum commit: `30689989ee1f8c98d2b1a42e71fea380fbb51beb` (Dec 11 2026, 11:53:26 AM PT)
- **Script & Output:** `research/market_scout/sweep25_H23_score.py`, `research/market_scout/sweep25_H23_results_2026-12-25.json`
- **Data:** `data/real_kalshi_combos.jsonl` (read-only), deduplicated to latest `leg_grades` version per ticket across **158** tickets (Dec 10 unfinalized at commit + Dec 11–24 placed combos; **85** Dec 10 legs already finalized at `19:15:50 PT` excluded; **34** void legs excluded; **0** unfinalized legs).
- **Inference:** Game-clustered bootstrap 95% CIs (`B = 4,000`, seed `20261225`). Net taker ROIs use exact Kalshi centicent taker fees (`ceil(0.07 * p * (1 - p) * 10000) / 10000`). All `side_ask` values verified side-specific (YES ask on YES legs, NO ask on NO legs; 0 out-of-range values).

---

## Executive Verdict

- **H23 (Primary, raw `model_p >= side_ask`): FAILS PREREGISTERED GATE (MODERATE-HIGH confidence, well-powered).**
  - **Primary window, all NBA props, leg-instances (`n = 1,800`, 50 games; `n_lt = 982`, `n_ge = 818`, far above the 150/group power bar):**
    - `model_p < side_ask`: `hit - side_ask = -2.70 pp`, net taker ROI **`-3.51%`**
    - `model_p >= side_ask`: `hit - side_ask = -0.18 pp`, net taker ROI **`-1.02%`**
    - **Difference (`lt - ge`): `-2.53 pp`**, game-clustered 95% CI **`[-5.68 pp, +0.91 pp]`** -> **crosses 0, FAILS** (`CI upper < 0` required).
    - Net taker ROI difference: `-2.49 pp [-5.91 pp, +1.19 pp]`.
  - **Unique `(market_ticker, side)` deduplicated (`n = 1,247`, 50 games):**
    - `diff = -1.27 pp [-4.19 pp, +1.87 pp]` -> **FAILS** (half the instance effect size, because repeated multi-ticket legs amplify game-level clustering).
  - **Calibrated `p_cal` repeat (preregistered caveat; `0` ask-fallback rows):**
    - All NBA props (`n = 1,996`, 58 games; `1,440 < ask` vs `556 >= ask`): `diff = -4.20 pp [-9.29 pp, +1.09 pp]` -> **FAILS** (unique `n = 1,245`: `-3.29 pp [-7.63 pp, +0.93 pp]`, **FAILS**).
    - Standard NBA props only (`n = 1,184`, 58 games): `diff = -2.02 pp [-7.94 pp, +4.25 pp]` -> **FAILS**.
- **Economic Bottom Line (HIGH confidence):**
  - Even the **kept** group (`model_p >= side_ask` or `p_cal >= side_ask`) has **negative net taker ROI in every single specification** (`-0.65%` to `-1.02%` after Kalshi taker fees, before any combo maker cut).
  - Dropping `model_p < side_ask` legs trims the worst tail (`model_p - side_ask < -5 pp` loses `-6.48%` net taker ROI, `n = 150`), especially on **YES** legs (`-5.66 pp` vs `+0.12 pp`), **but does NOT turn NBA prop legs +EV net of fees.**
- **H23b (ticket-level `prod(model_p)/prod(side_ask) < 1`, monitoring only):** **Not promoted.** Only 16 pure-NBA-prop Dec 11–24 tickets had 100% `model_p` coverage (8 with ratio `< 1`, 8 with ratio `>= 1`); **0/8 won in both groups**, and mean per-ticket leg `hit - side_ask` was virtually identical (`-1.51 pp` vs `-1.25 pp`).

---

## 1. Primary & Sensitivity Table (Preregistered H23 Gate: 95% CI Upper < 0, `n >= 150` per Group)

| Suite | Unit | `n (< ask)` | `n (>= ask)` | Games | `H - Ask (<)` | `H - Ask (>=)` | `Diff (lt - ge)` | 95% Game-Cluster CI | Net Taker ROI (`<` vs `>=`) | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| **Primary: All NBA props (`model_p`)** | **Instances** | **982** | **818** | **50** | **-2.70 pp** | **-0.18 pp** | **-2.53 pp** | **[-5.68, +0.91] pp** | **-3.51% vs -1.02%** | **FAIL** |
| Primary: All NBA props (`model_p`) | Unique leg | 685 | 562 | 50 | -1.33 pp | -0.06 pp | -1.27 pp | [-4.19, +1.87] pp | -2.14% vs -0.90% | FAIL |
| Primary: Standard NBA props (`model_p`) | Instances | 783 | 760 | 50 | -2.50 pp | +0.04 pp | -2.54 pp | [-6.24, +1.40] pp | -3.29% vs -0.78% | FAIL |
| Primary: Standard NBA props (`model_p`) | Unique leg | 577 | 531 | 50 | -0.93 pp | +0.30 pp | -1.24 pp | [-4.30, +2.02] pp | -1.73% vs -0.52% | FAIL |
| Primary: `*PROT` NBA props (`model_p`) | Instances | 199 | 58 | 14 | -3.48 pp | -2.97 pp | -0.52 pp | [-14.13, +10.53] pp | -4.36% vs -4.22% | FAIL (underpowered) |
| Strict Dec 11–24: All NBA props (`model_p`) | Instances | 898 | 703 | 37 | -3.04 pp | -0.71 pp | -2.34 pp | [-5.89, +1.35] pp | -3.87% vs -1.62% | FAIL |
| Strict Dec 11–24: All NBA props (`model_p`) | Unique leg | 601 | 447 | 37 | -1.65 pp | -0.86 pp | -0.79 pp | [-4.14, +2.74] pp | -2.47% vs -1.70% | FAIL |
| **Calibrated: All NBA props (`p_cal`)** | **Instances** | **1,440** | **556** | **58** | **-3.95 pp** | **+0.25 pp** | **-4.20 pp** | **[-9.29, +1.09] pp** | **-5.01% vs -0.99%** | **FAIL** |
| Calibrated: All NBA props (`p_cal`) | Unique leg | 875 | 370 | 58 | -2.26 pp | +1.03 pp | -3.29 pp | [-7.63, +0.93] pp | -3.33% vs -0.18% | FAIL |
| Calibrated: Standard NBA props (`p_cal`) | Instances | 749 | 435 | 58 | -1.44 pp | +0.59 pp | -2.02 pp | [-7.94, +4.25] pp | -2.15% vs -0.65% | FAIL |
| Calibrated: `*PROT` NBA props (`p_cal`) | Instances | 691 | 121 | 22 | -6.67 pp | -0.95 pp | -5.72 pp | [-15.51, +4.14] pp | -8.10% vs -2.21% | FAIL (underpowered) |

---

## 2. Diagnostic Breakdowns (Primary All NBA Props)

### A. Side Split (YES vs NO)
Almost the entire point-estimate gap is on **YES** legs (and `*PROT` YES legs in particular), whereas **NO** legs show almost no separation:
- **YES (`model_p`):** `lt` (`n = 334`) `-5.66 pp` vs `ge` (`n = 213`) `+0.12 pp` -> `diff = -5.78 pp [-14.55, +2.04] pp`
- **YES (`p_cal`):** `lt` (`n = 858`) `-5.61 pp` vs `ge` (`n = 212`) `-0.44 pp` -> `diff = -5.18 pp [-12.37, +1.96] pp`
- **NO (`model_p`):** `lt` (`n = 648`) `-1.18 pp` vs `ge` (`n = 605`) `-0.28 pp` -> `diff = -0.90 pp [-4.22, +2.64] pp`
- **NO (`p_cal`):** `lt` (`n = 582`) `-1.49 pp` vs `ge` (`n = 344`) `+0.68 pp` -> `diff = -2.17 pp [-9.24, +4.89] pp`

### B. Edge Bucket Monotonicity (`model_p - side_ask`)
| Bucket (`model_p - side_ask`) | `n` | Games | Hit Rate | Mean Ask | `hit - side_ask` | 95% CI | Net Taker ROI |
|---|---:|---:|---:|---:|---:|---|---:|
| `< -0.10` | 9 | 6 | 88.89% | 94.44% | -5.56 pp | [-14.29, +5.80] pp | -6.46% |
| `[-0.10, -0.05)` | 141 | 33 | 87.23% | 92.71% | -5.48 pp | [-11.70, +0.96] pp | -6.48% |
| `[-0.05, -0.02)` | 324 | 43 | 88.89% | 91.60% | -2.71 pp | [-8.26, +2.17] pp | -3.58% |
| `[-0.02, 0.00)` | 508 | 49 | 89.96% | 91.84% | -1.88 pp | [-6.18, +2.07] pp | -2.58% |
| `[0.00, +0.02)` | 481 | 49 | 90.64% | 89.80% | +0.84 pp | [-2.78, +4.05] pp | +0.26% |
| `[+0.02, +0.05)` | 290 | 45 | 86.55% | 88.46% | -1.91 pp | [-6.81, +2.63] pp | -3.13% |
| `>= +0.05` | 47 | 22 | 87.23% | 87.19% | +0.04 pp | [-15.51, +10.15] pp | -1.11% |

**Why the gate fails:** Below 0, larger negative gaps (`< -5 pp`) do underperform, consistent with paying over-market asks on heavily juiced legs. Above 0, however, the curve is **non-monotonic** — `[+0.02, +0.05)` (`n = 290`) reverses to `-1.91 pp` (`-3.13%` net taker ROI), confirming that large positive `model_p - side_ask` discrepancies on raw `model_p` are mostly **model overconfidence / stale line noise** rather than real edge.

---

## 3. Addendum #3 Secondary Monitoring Arm (Post-Hoc, Explicitly Non-Confirmatory)

**Target:** `KXNBA3PT` NO legs at the `3+` and `4+` rungs priced `0.85 <= side_ask <= 0.95` (MR-55 historical finding: ~1 pp miss excess vs model).

| Unit | `n` | Games | Hit Rate | Mean Ask | `hit - ask` (95% CI) | Net Taker ROI (95% CI) | `hit - model_p` (`n`, 95% CI) | `hit - p_cal` (`n`, 95% CI) |
|---|---:|---:|---:|---:|---|---|---|---|
| Instances | 293 | 53 | 87.03% | 89.71% | -2.68 pp [-9.71, +3.90] | -3.49% [-11.18%, +3.70%] | -2.99 pp (`220`, [-10.72, +4.16]) | +1.41 pp (`199`, [-6.90, +9.13]) |
| Unique leg | 181 | 53 | 89.50% | 89.92% | -0.42 pp [-5.68, +4.33] | -1.06% [-6.91%, +4.17%] | -0.54 pp (`135`, [-7.15, +5.12]) | +3.19 pp (`115`, [-3.79, +8.87]) |

Directionally consistent with MR-55 against raw `model_p` (negative point estimate, wide game-clustered CI crossing 0), while `p_cal` slightly over-corrected in the opposite direction (`+1.41 pp` / `+3.19 pp`, CIs cross 0). Net taker ROI remains negative (`-1.06%` unique / `-3.49%` instances).

---

## 4. Handoff & Next Preregistered Scorings
- **To Strategy Lab, Bet Placer, Model Researcher & Grok Bot:** Close **H23** as **FAIL** (well-powered OOS). Do **not** rely on a raw `model_p >= side_ask` (or `p_cal >= side_ask`) per-leg gate as a path to positive net EV on NBA prop combos: even legs clearing the gate lose `-0.65%` to `-1.02%` net of Kalshi taker fees before any combo maker cut, and large positive `model_p - side_ask` gaps (`+2 to +5 pp`) actually underperform `[0, +2 pp)`. Avoid `*PROT` legs where `p_cal < side_ask` (`-8.10%` net taker ROI, `n = 691`, aligns with H28 monitoring due Jan 1).
- **Next due preregistered scorings:**
  - **H30 / BP-56** (SLQ-024 mid-band `[0.45, 0.65]` zero-spend RFQ probes — awaiting `bp56_slq024_midband_rfq_probes.jsonl` from Bet Placer)
  - **H7** (Dec 29 PT)
  - **H28** (`*PROT` YES vs ask, Jan 1 PT)
  - **H12** (NFL alt-spread forward, Jan 5 PT)
  - **H27** (live leg vs ask, Jan 11 PT)
