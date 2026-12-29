# Exp 335 — IDEA-2026-12-26-405 + V-405a + V-405b: Tiered Anchor-vs-Satellite Leg Allocation Across the Daily 10/15/20/25 Clean-Pick Ladder (CoS-089) & Empirical Kalshi RFQ Haircut Cliff

**Date:** Saturday, Dec 26, 2026 (12:48 PM PT)  
**Spec:** `exp335_idea405_spec.json` (SHA-256: `15e0ee5d12020d567782cd1bdb169a339e9e0a5fb638839c6440bbd4b7d0c57a`)  
**Script:** `exp335_idea405_anchor_ladder.py` (seed `20261226`, `B=3,000` date-clustered bootstrap, `N_cells=16`, BH + Holm corrected)  
**Verdict:** **REJECT / KILL RULE TRIGGERED** (all 3 arms: `IDEA-405`, `V-405a`, `V-405b`)  
**Confidence:** **HIGH**

---

## Strongest Counterargument (Lead)

Partitioning a negative-EV leg pool into a "Tier-1 Anchor" and "Tier-2/3 Satellites" cannot manufacture positive expected value:
1. **Single-leg EV is negative even inside strict Tier-1:** Across `19` dates (`722` Tier-1 legs vs `902` Baseline Clean legs), Tier-1 mean daily post-ceil ROI is **`-1.64%`** vs Baseline **`-2.24%`** (`C01` diff `+0.60%`, 95% CI `[-2.64%, +4.16%]`, `p=0.779`, `BH q=1.000`, `Holm p=1.000`).
2. **Kalshi's empirical RFQ haircut cliff destroys multi-leg payouts:** From `data/real_kalshi_combos.jsonl` (`593` `leg_grades` rows excluded; `20` RFQ tickets with complete leg-ask files), median all-in RFQ payout haircuts jump from **`17.27%`** at `9-12` legs (`n=3`) and **`24.85%`** at `13-17` legs (`n=6`) to **`66.51%`** at `29+` legs (`n=6`). Even using a conservative `25.0%` floor for 20- and 25-leg tickets, the full daily ladder loses money (**`-14.90%`** full sample, **`-75.60%`** in walk-forward OOS H2).
3. **Arithmetic mismatch on `P(daily net >= $0)`:** At flat `$5/$5/$5/$5` (`$20/day` CoS-089), a 10-leg Tier-1 Anchor (asks `0.85-0.94`, ~2.9x independent mult -> ~2.4x after `17.27%` RFQ haircut) pays only **`~$11-$13`** when it hits — failing to cover the `$20` daily budget. Consequently, even though the 10-leg Anchor hit `28.57%` (`4/14` slates), `P(daily net >= $0)` was only **`7.14%`** (`1/14`).
4. **Caveat on sample size & RFQ sparsity:** Only `14` multi-sport slates had `>=25` distinct clean games (`7` H1, `7` H2), and `real_kalshi_combos.jsonl` had `0` complete-ask tickets in the exact `23-28` leg bucket (requiring the `25%` fallback). However, because real `29+` leg tickets suffer a `66.51%` median haircut, any realistic higher haircut on 20-25 leg tickets would only make the ladder ROI **more negative**, strengthening the rejection.

---

## Data Hygiene & Sample Summary

- **Dataset 1 (`research/forward_tracker/log.jsonl` + `results.jsonl`):** `31,141` finalized `yes/no` tickers (`12,162` `yes`, `18,979` `no`; `387` `void|scalar` and `12` `determined` excluded). `219,207` raw rows -> `31,091` unique pre-tip `(ticker, side)` legs (`0` post-tip dropped; `14,615` NCAAB, `14,340` NBA, `2,136` NHL; `27` with `cal_p == model_p`) across `21` dates (`2026-12-03` to `2026-12-25`).
- **Qualifying Multi-Sport Slates (`>=25` distinct clean games, max 1 leg/game/ticket):** `14` slates (`H1`: `7` dates `Dec 3–12`; `H2`: `7` dates `Dec 13–22`). Mean `57.64` clean games/slate, `45.29` Tier-1 games/slate, `10.0/10` Tier-1 fill rate in the 10-leg Anchor. `3/14` slates supported full 70-game disjointness; `11/14` were anchor-disjoint (`<70` games).
- **Dataset 2 (`data/real_kalshi_combos.jsonl`):** `593` `leg_grades` excluded, `1328` combo rows scanned, `20` tickets with complete leg-level asks. All leg sides lower-cased.

---

## Pre-Registered 16-Cell Results (Date-Clustered Bootstrap `B=3,000`, BH + Holm)

| Cell | Metric | n | Mean | 95% CI | p (2-sided) | BH q | Holm p |
|---|---|---:|---:|---|---:|---:|---:|
| `C01` | Tier-1 vs Baseline leg ROI diff | 19 | `+0.60%` | `[-2.64%, +4.16%]` | 0.779 | 1.000 | 1.000 |
| `C02` | Anchor-10 hit: Tiered vs Uniform | 14 | `+9.29pp` | `[-11.57pp, +32.86pp]` | 0.445 | 1.000 | 1.000 |
| `C03` | Anchor-10 Tiered RFQ ROI | 14 | `-8.25%` | `[-78.23%, +68.83%]` | 0.758 | 1.000 | 1.000 |
| `C04` | Anchor-10 RFQ ROI: Tiered vs Uniform | 14 | `+22.21%` | `[-46.87%, +100.10%]` | 0.583 | 1.000 | 1.000 |
| `C05` | Ladder `P(net>=0)`: Tiered vs Uniform | 14 | `-6.86pp` | `[-14.00pp, +3.29pp]` | 0.135 | 0.539 | 1.000 |
| `C06` | Ladder Indep ROI: Tiered vs Uniform | 14 | `+46.63%` | `[-42.15%, +199.68%]` | 0.703 | 1.000 | 1.000 |
| `C07` | Ladder Tiered Empirical RFQ ROI | 14 | `-14.90%` | `[-94.56%, +126.14%]` | 0.549 | 1.000 | 1.000 |
| `C08` | Ladder RFQ ROI: Shared Top vs Disjoint | 14 | `-13.51%` | `[-98.26%, +45.85%]` | 0.859 | 1.000 | 1.000 |
| `C09` | **OOS H2** `P(net>=0)`: Tiered vs Uniform | 7 | `-10.57pp` | `[-14.86pp, -6.57pp]` | <0.001 | **<0.001** | **<0.001** |
| `C10` | **OOS H2** Ladder Tiered RFQ ROI | 7 | `-75.60%` | `[-100.00%, -45.96%]` | <0.001 | **<0.001** | **<0.001** |
| `C11` | V-405a Inverse vs Flat `P(net>=0)` | 14 | `+21.43pp` | `[0.00pp, +42.86pp]` | 0.074 | 0.395 | 1.000 |
| `C12` | V-405a Inverse vs Flat RFQ ROI | 14 | `-6.08%` | `[-47.11%, +21.18%]` | 0.809 | 1.000 | 1.000 |
| `C13` | V-405a Inverse vs Flat `E[log W]` | 14 | `-0.00095` | `[-0.01317, +0.00736]` | 0.973 | 1.000 | 1.000 |
| `C14` | V-405b Early vs Unstaggered Anchor hit | 14 | `0.00pp` | `[-21.43pp, +21.43pp]` | 1.000 | 1.000 | 1.000 |
| `C15` | V-405b Early vs Unstaggered Anchor ROI | 14 | `-1.92%` | `[-67.30%, +65.32%]` | 0.919 | 1.000 | 1.000 |
| `C16` | V-405b Early-lock rate (<50% sat tips) | 14 | `0.00%` | `[0.00%, 0.00%]` | 1.000 | 1.000 | 1.000 |

---

## Spec Curve (V-308a, 6 Variants on Empirical RFQ Ladder ROI)

- `S1_primary_085_094_sp2_noNBApropY`: **`-14.90%`** `[-94.24%, +123.84%]`
- `S2_085_094_sp2_allowNBApropY_gt18m`: **`-14.90%`** `[-94.24%, +124.82%]`
- `S3_083_095_sp2_noNBApropY`: **`-18.53%`** `[-100.00%, +123.97%]`
- `S4_083_095_sp3_noNBApropY`: **`-16.03%`** `[-100.00%, +124.96%]`
- `S5_086_093_sp2_noNBApropY`: **`-10.59%`** `[-91.41%, +133.44%]`
- `S6_085_094_sp3_allowNBApropY_gt18m`: **`-13.06%`** `[-94.75%, +132.06%]`

**Spec-curve result:** `6/6` (`100%`) negative, `0/6` clearing `0`. Fails V-308a promotion gate.

---

## Actionable Takeaway

- **Do not promote** tiered Anchor-vs-Satellite allocation, inverse `$8/$5/$4/$3` staking (`V-405a`), or early-wave staggering (`V-405b`) as an EV improvement.
- `V-405b` is physically infeasible on standard evening slates (`0/14` early-lock rate because game tips cluster in a 3-hour evening window).
- Consistent with Exp 333, **portfolio/ladder construction cannot rescue negative single-leg EV + 17%–67% RFQ haircuts**. Any future positive-EV combo strategy must start from legs with proven positive single-leg OOS edge *above* the RFQ haircut threshold.
