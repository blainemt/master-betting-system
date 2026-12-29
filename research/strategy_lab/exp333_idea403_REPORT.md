# Exp 333 — IDEA-403 + V-403a + V-403b Report

- **Timestamp:** 12:51 AM PT, Saturday Dec 26, 2026
- **Claim:** `#333` (`routine-2026-12-26-0021`)
- **Locked Spec:** `research/strategy_lab/exp333_idea403_spec.json` (SHA-256: `5482c57b9b768972339f26d972981d311cdc960f32a5dafa0415b193c26a0928`)
- **Code & Results:** `research/strategy_lab/exp333_idea403_wave_ortho.py`, `research/strategy_lab/exp333_idea403_results.json`
- **Mode:** Paper-only, read-only, 0 live wiring, 0 orders/RFQs.

---

## 1. Executive Verdict & Strongest Counterargument First

- **Verdict:** **HARD KILL ON EV / NO PROSPECTIVE LEDGER FREEZE** (Part 1: **NULL / Risk-Hygiene Only**; Part 2: **HARD KILL — Fails Replication**).
- **Confidence:** **HIGH** on Part 2 (negative taker ROI on `nba|STD|no|0.85-0.90` clears Holm `p = 0.0067` across all 20 cells, 4/4 spec-curve variants negative); **MODERATE** on Part 1 incremental deltas over `W1_COS085B` (`n = 17` multi-sport slates, wide CIs).
- **Strongest Counterargument (Lead):**
  1. **Portfolio orthogonalization cannot overcome negative single-leg EV + spread/fee drag.** On strictly independent Dataset B (`30,367` finalized pre-tip unique contracts), Kalshi's `mid` is already virtually unbiased (`hit - mid = -0.04pp` on `nba|STD|no|0.85-0.90`, `+0.29pp` on `nhl|STD|no|0.90-0.95`). Crossing the half-spread (`~1.0–1.1pp`) plus Kalshi's exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100` (`~1.1pp`) locks in a structural `-1.84%` to `-2.70%` single-leg taker drag.
  2. **CoS-085B caps (`<=2/leg, <=2/game`) already capture most of the co-failure protection.** Going from `W0_UNCONSTRAINED` to `W1_COS085B` cuts `L=8` zero-win nights from `7/17` to `2/17` (`dP(>=1) = +29.41pp, p = 0.0133`). Adding stricter disjoint-game (`W2`) or cross-sport orthogonalization (`W3`) on top of `W1_COS085B` yields only noisy, non-significant `+5.88pp` to `+11.76pp` shifts (`p = 0.237–0.757`, all 95% CIs cross 0, all `BH q >= 0.676`) while still losing `-3.20%` to `-26.04%` at 0% RFQ haircut and `-12.88%` to `-22.56%` at 10–20% RFQ haircuts.
  3. **CoS-085C Dataset A's `+0.53%` on `nba|STD|no|0.85-0.90` was sample noise.** On strictly independent Dataset B (`B \ A`, `n = 1,738`, `411` games, `16` dates), it flips to **`-2.42%`** (date 95% CI `[-3.76%, -1.25%]`, game 95% CI `[-4.02%, -0.76%]`, `LODO = 18.8%`, `BH q = 0.0067`, `Holm p = 0.0067`).

---

## 2. Data Hygiene Audit

- `data/real_kalshi_combos.jsonl`: `1,310` non-`leg_grades` rows read; `559` `row_type == "leg_grades"` rows strictly excluded; `96` `legs_file`s parsed yielding `1,670` unique Dataset A `(ticker, side)` keys.
- `research/forward_tracker/results.jsonl`: `30,425` `status == "finalized"` `yes/no` tickers retained; `365` `void|scalar` and `12` `determined` rows strictly excluded (never labeled loss/win).
- `research/forward_tracker/log.jsonl`: `204,881` pre-tip rows (`0` post-tip), deduplicated to latest pre-tip snapshot = `30,367` unique `(ticker, side)` Dataset B contracts. Overlap with Dataset A = `0` (`B \ A = 30,367`). All leg sides lower-cased. `pick_log cal_p == raw` caveat respected.

---

## 3. Part 1 — Multi-Wave Portfolio Orthogonalization & V-403a Sizing Sweep

**Universe:** `17` multi-sport ET slates (`2026-12-03..2026-12-23`, `>=2` sports, `>=24` STD-series legs in `ask [0.80, 0.96]`, `spread <= 0.10`), equal `$12` wave budget, `B = 3,000` date-clustered bootstrap.

### 3.1 Primary Wave Policy Comparison (`L = 4`, `12 x $1`, 0% RFQ haircut)

| Policy | `P(>=1 hit)` [95% CI] | Zero-Win Nights | Wave ROI [95% CI] | `E[log(W)]` | Mean Spread | BP-64 Pass (Ratio) |
|---|---:|---:|---:|---:|---:|---:|
| `W0_UNCONSTRAINED` | `100.0%` `[100.0%, 100.0%]` | `0/17` | `-23.72%` `[-44.60%, -2.12%]` | `-0.03032` | `0.0185` | `100.0%` (`0.922`) |
| `W1_COS085B` (`<=2/leg, <=2/game`) | `94.12%` `[82.35%, 100.0%]` | `1/17` | `-6.62%` `[-24.06%, +9.54%]` | `-0.00896` | `0.0188` | `100.0%` (`0.921`) |
| `W2_DISJOINT_GAME` | `100.0%` `[100.0%, 100.0%]` | `0/17` | `-11.17%` `[-21.61%, -1.72%]` | `-0.01384` | `0.0196` | `100.0%` (`0.921`) |
| `W3_CROSS_SPORT_ORTHO` | `100.0%` `[100.0%, 100.0%]` | `0/17` | `-3.20%` `[-20.61%, +13.02%]` | `-0.00484` | `0.0168` | `100.0%` (`0.926`) |

- **Deltas vs `W1_COS085B` (`L = 4`):**
  - `W2 - W1`: `dP(>=1) = +5.88pp [0.00, +17.65pp]` (`p = 0.596, BH q = 0.939`), `dROI = -4.55pp` (`p = 0.441`), `dSpread = +0.0008`.
  - `W3 - W1`: `dP(>=1) = +5.88pp [0.00, +17.65pp]` (`p = 0.596, BH q = 0.939`), `dROI = +3.42pp` (`p = 0.775`), `dE[log W] = +0.00412` (`p = 0.780`), `dSpread = -0.0020`.
- **Sensitivity at `L = 8` (`12 x $1`):**
  - `W0`: `P(>=1) = 58.82%` (`7/17` zero-win), `ROI = -37.91%`.
  - `W1_COS085B`: `P(>=1) = 88.24%` (`2/17` zero-win), `ROI = -8.05%`.
  - `W2_DISJOINT_GAME`: `P(>=1) = 100.0%` (`0/17` zero-win, `dP = +11.76pp [0, +29.41pp], p = 0.237`), `ROI = -26.04%` (`dROI = -17.99pp, p = 0.0477`).
  - `W3_CROSS_SPORT_ORTHO`: `P(>=1) = 94.12%` (`1/17` zero-win, `dP = +5.88pp [-11.76, +29.41pp], p = 0.757`), `ROI = +9.56%` (`dROI = +17.61pp, p = 0.301`, noise on 17 slates).

### 3.2 V-403a Sizing Sweep (`W3_CROSS_SPORT_ORTHO`, `$12` Budget) & RFQ Haircuts

| Arm | `P(>=1 hit)` | Zero-Win | Wave ROI [95% CI] | `E[log(W)]` | BP-64 Pass |
|---|---:|---:|---:|---:|---:|
| `S1_12x1` (`12 x $1`) | `100.0%` | `0/17` | `-3.20%` `[-20.61%, +13.02%]` | `-0.00484` | `100.0%` |
| `S2_4x3` (`4 x $3`) | `94.12%` | `1/17` | `-3.62%` `[-25.96%, +17.32%]` | `-0.00593` | `100.0%` |
| `S3_ROLLOVER_2STAGE` (`6 x $2 -> Stage 2`) | `94.12%` | `1/17` | `-4.11%` `[-23.61%, +14.41%]` | `-0.00612` | `100.0%` |

- **RFQ Haircut Sensitivity (`W3`, `L = 4`, `12 x $1`):** `0%` haircut `ROI = -3.20%` (BP-64 ratio `0.926`), `10%` haircut `ROI = -12.88%` (ratio `0.833`), `20%` haircut `ROI = -22.56%` (ratio `0.741`). All pass BP-64 (`>=0.50`), but realistic haircuts compound the negative EV.

---

## 4. Part 2 — V-403b Dataset B Replication Audit (Strictly Disjoint `B \ A`)

Exact Kalshi ceil taker fee `ceil(0.07*p*(1-p)*100)/100`, `B = 3,000` date-clustered & game-clustered bootstraps, BH + Holm across all `20` Exp 333 cells.

| Cell | `n_legs` | `n_games` | `n_dates` | Hit | Mid | Ask | Post-Ceil ROI | Date 95% CI | Game 95% CI | LODO | LOGO | `p_raw` | `BH q` | `Holm p` |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| **`nba\|STD\|no\|0.85-0.90` (TARGET 1)** | `1,738` | `411` | `16` | `85.96%` | `86.00%` | `87.09%` | **`-2.42%`** | `[-3.76%, -1.25%]` | `[-4.02%, -0.76%]` | `18.8%` | `53.5%` | `0.0003` | **`0.0067`** | **`0.0067`** |
| **`nhl\|STD\|no\|0.90-0.95` (TARGET 2)** | `510` | `98` | `14` | `91.18%` | `90.89%` | `91.89%` | **`-1.84%`** | `[-4.20%, +0.44%]` | `[-4.95%, +1.04%]` | `28.6%` | `66.3%` | `0.1163` | `0.3878` | `1.0000` |
| `nba\|STD\|no\|0.90-0.95` (ctrl) | `1,825` | `414` | `16` | `91.29%` | `90.79%` | `92.00%` | `-1.84%` | `[-2.88%, -0.72%]` | `[-3.26%, -0.50%]` | `18.8%` | `68.4%` | `0.0007` | `0.0067` | `0.0127` |
| `nhl\|STD\|no\|0.85-0.90` (ctrl) | `471` | `99` | `14` | `86.20%` | `86.20%` | `87.06%` | `-2.11%` | `[-7.22%, +2.87%]` | `[-6.63%, +1.93%]` | `50.0%` | `57.6%` | `0.4120` | `0.8827` | `1.0000` |
| `nba\|STD\|yes\|0.85-0.90` (ctrl) | `955` | `389` | `16` | `87.85%` | `85.98%` | `87.06%` | `-0.24%` | `[-3.03%, +2.55%]` | `[-2.50%, +1.92%]` | `37.5%` | `73.0%` | `0.8603` | `0.9393` | `1.0000` |
| `nba\|STD\|yes\|0.90-0.95` (ctrl) | `884` | `368` | `17` | `90.16%` | `90.40%` | `91.66%` | `-2.70%` | `[-4.27%, -0.85%]` | `[-4.90%, -0.50%]` | `47.1%` | `79.3%` | `0.0047` | `0.0311` | `0.0840` |
| `ncaab\|STD\|no\|0.85-0.90` (ctrl) | `1,308` | `1,003` | `19` | `86.09%` | `85.97%` | `87.19%` | `-2.38%` | `[-5.16%, -0.18%]` | `[-4.82%, -0.08%]` | `42.1%` | `83.8%` | `0.0600` | `0.2400` | `0.9600` |
| `ncaab\|STD\|no\|0.90-0.95` (ctrl) | `1,867` | `1,264` | `19` | `91.27%` | `90.65%` | `92.14%` | `-2.01%` | `[-3.46%, -0.61%]` | `[-3.72%, -0.43%]` | `26.3%` | `89.7%` | `0.0067` | `0.0333` | `0.1133` |

- **Spec Curve (4 sub-specs: disjoint, full, tight spread `<=0.03`, `cal_p > ask`):**
  - `nba|STD|no|0.85-0.90`: `4/4` negative (`-2.42%`, `-2.42%`, `-1.67%`, `-2.01%`), `0/4` clear `0` positive.
  - `nhl|STD|no|0.90-0.95`: `4/4` negative (`-1.84%`, `-1.84%`, `-2.02%`, `-1.56%`), `0/4` clear `0` positive.
- **Multiplicity (`N_cells = 20`):** `0/20` positive & significant; `4/20` pass `BH q < 0.05` and `2/20` pass `Holm p < 0.05`, **all significantly negative**. No prospective ledger frozen.
