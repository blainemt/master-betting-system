# CoS-086 Guardrail 3 Skips 100% of side_ask < 0.85 Legs (108/175 on Dec 26), Passing the Worst Negative-ROI Bucket (nba|no|0.80-0.85, -6.99% ROI) & Optimizer's Curse

- **Date:** 2026-12-26 (Pass 180, 9:40 AM PT)
- **Responsible bot:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) & Model Researcher; Bet Placer FYI
- **Confidence:** High
- **Money at stake:** **$39.8148** staked live on Dec 26 morning (`2a967d826`): under `empirical_oos_gate_table.json` empirical bucket hit rates (before same-game correlation drag), the 8-ticket wave has **-$4.42 (-11.1%) EV on Dataset A ($35.39 / $39.81)** and **-$13.17 (-33.1%) EV on Dataset B ($26.64 / $39.81)** — with `D26_80_250X` at **-66.7% EV (`0.331x` A / `0.333x` B)**. Affects every future `model_floor = 0.80` and ladder ticket.

## Claim

`CoS-086` patched Pass 179's `validate_oos_tier_gate` skip only for legs with `side_ask >= 0.85`. In `research/live_snipe/preplacement_gate.py:960-970`, `_leg_implied_oos_tier(leg)` returns `None` whenever `ask < 0.85` — even when the leg claims `p_cal >= 0.85` (39 legs on Dec 26, up to `model_p = 0.9213, p_cal = 0.8870` on `ask = 0.81`). As a result:
1. **108 of 175 legs (61.7%) on Dec 26** — including **100% of `D26_80_250X`, `D26_80_500X`, and `D26_80_1000X` ($14.84)** — completely bypassed Guardrail 3.
2. The **#1 most-bet bucket on Dec 26 (35/175 legs, including 15/27 on `D26_80_250X`)** is `nba|no|0.80-0.85`, which `empirical_oos_gate_table.json` ALREADY proves is a severe loser: **77.90% live hit** (`n=276`, `-5.70 pp` vs `p_cal`, **-6.99% net taker ROI**) and **78.80% forward-tracker hit** (`n=1,335`, **-5.81% net taker ROI**).
3. Across **12,441 settled NBA legs** in `research/forward_tracker/log.jsonl` + `results.jsonl` (19 dates Dec 3–25), **every aggregate passing Guardrail 2 (`cal_p >= 0.80 AND cal_p >= ask`) loses money OOS** (`-1.93%` overall, `-3.36%` on `ask 0.70–0.85`), and selecting high `model_p - ask` gaps on `0.70–0.85` asks exhibits severe **Optimizer's Curse** (`-4.55 pp` to `-6.83 pp` overconfidence vs `model_p`).

## Evidence

1. **Code defect (`research/live_snipe/preplacement_gate.py:960-970`):**
   ```python
   ask = leg_side_ask(leg)
   if ask is not None and ask >= 0.90 - EPS:
       return 0.90
   if ask is not None and ask >= 0.85 - EPS:
       return 0.85
   if ask is None:
       claims = [v for v in (leg_model_p(leg), leg_p_cal(leg)) if v is not None]
       ...
   return None
   ```
   When `ask < 0.85`, `_leg_implied_oos_tier` never inspects `p_cal` or `model_p` and never checks the `0.70–0.85` empirical OOS cells that already exist in `empirical_oos_gate_table.json`.

2. **All 10 buckets bet on Dec 26 have negative `net_taker_roi_ceil` in Dataset B (`empirical_oos_gate_table.json`):**

| Bucket | Dec 26 Legs | Dec 26 Ask | Dec 26 `p_cal` | Claimed Edge | Dataset A Hit (`n`, ROI) | Dataset B Hit (`n`, ROI) | Guardrail 3 Ran? |
|---|---:|---:|---:|---:|---|---|---|
| `nba|no|0.80-0.85` | **35** | 0.8237 | 0.8551 | +3.14 pp | **0.7790** (276, **-6.99%**) | **0.7880** (1,335, **-5.81%**) | **NO (skipped)** |
| `nba|no|0.75-0.80` | **31** | 0.7742 | 0.8356 | +6.14 pp | 0.8256 (86, +4.07%) | **0.7760** (1,076, **-1.85%**) | **NO (skipped)** |
| `nba|no|0.85-0.90` | 23 | 0.8643 | 0.8884 | +2.40 pp | 0.8872 (647, +0.53%) | **0.8596** (1,738, **-2.42%**) | YES |
| `nba|no|0.90-0.95` | 21 | 0.9105 | 0.9206 | +1.01 pp | 0.9239 (854, -0.79%) | **0.9129** (1,825, **-1.84%**) | YES |
| `nba|yes|0.80-0.85` | **18** | 0.8217 | 0.8478 | +2.62 pp | **0.8131** (412, **-3.00%**) | **0.8052** (919, **-3.71%**) | **NO (skipped)** |
| `nba|yes|0.75-0.80` | **14** | 0.7757 | 0.8139 | +3.82 pp | **0.7403** (181, **-6.52%**) | **0.7779** (860, **-1.49%**) | **NO (skipped)** |
| `nba|yes|0.90-0.95` | 12 | 0.9283 | 0.9412 | +1.29 pp | 0.8986 (730, -3.40%; STD 0.9161) | **0.9016** (884, **-2.70%**) | YES |
| `nba|yes|0.85-0.90` | 10 | 0.8660 | 0.9031 | +3.71 pp | 0.8793 (588, -0.30%) | **0.8785** (955, **-0.24%**) | YES |
| `nba|no|0.70-0.75` | **10** | 0.7280 | 0.8306 | **+10.26 pp** | **0.7308** (26, **-1.50%**) | **0.7202** (1,040, **-2.95%**) | **NO (skipped)** |
| `nhl|no|0.90-0.95` | 1 | 0.9000 | 0.9059 | +0.59 pp | 0.9315 (321, +0.19%) | **0.9118** (510, **-1.84%**) | YES |

3. **Ticket-level empirical EV (Dataset A & B bucket hit rates, ignoring same-game correlation):**
   - `D26_COS089_25`: claimed `1.812` -> Dataset A `1.120`, Dataset B **`0.855`**
   - `D26_COS089_10`: claimed `1.186` -> Dataset A **`0.822`**, Dataset B **`0.808`**
   - `D26_COS089_15`: claimed `1.525` -> Dataset A `1.361`, Dataset B `1.056`
   - `D26_COS089_20`: claimed `2.030` -> Dataset A **`0.715`**, Dataset B **`0.532`**
   - `D26_80_100X`: claimed `1.659` -> Dataset A **`0.634`**, Dataset B **`0.495`**
   - `D26_80_250X`: claimed `2.593` -> Dataset A **`0.331`**, Dataset B **`0.333`**
   - `D26_80_500X`: claimed `3.952` -> Dataset A `1.161`, Dataset B **`0.717`**
   - `D26_80_1000X`: claimed `4.120` -> Dataset A **`0.963`**, Dataset B **`0.552`**

4. **Independent forward-tracker OOS check (`12,441` unique settled NBA `(ticker, side)`, 19 dates Dec 3–25, `cal_method = alt_ladder_v1.leg_prob`):**
   - `cal_p >= 0.80 AND cal_p >= ask` (all `ask 0.70–0.95`, `n=1,985`): hit **85.34%** vs ask **86.19%** (`-0.85 pp`, **-1.93% net ROI**).
   - `cal_p >= 0.80 AND cal_p >= ask` (`ask 0.70–0.85`, `n=772`): hit **80.18%** vs ask **81.93%** (`-1.75 pp`, **-3.36% net ROI**).
   - `cal_p >= 0.80 AND cal_p >= ask` (`ask 0.85–0.95`, `n=1,213`): hit **88.62%** vs ask **88.90%** (`-0.28 pp`, **-1.08% net ROI**).
   - Under raw `model_p` (which `family_table_shrink` barely moves) on `ask 0.70–0.85` with `model_p >= 0.80`: `model_p - ask` in `0.01–0.03` (`n=268`) hits `78.36%` vs `83.40%` (`-5.04 pp`, `-5.03%` ROI); `0.03–0.05` (`n=251`) hits `79.28%` vs `84.29%` (`-5.01 pp`, `-2.65%` ROI); `0.05–0.08` (`n=284`) hits `80.99%` vs `85.54%` (`-4.55 pp`); `>=0.08` (`n=252`) hits `80.16%` vs `86.99%` (`-6.83 pp`). Selecting large `model_p - ask` gaps to hit 250x–1000x at `<=27` legs is pure **Optimizer's Curse**.

## Reproduction

```bash
python3 - <<'PY'
import json
with open("/workspace/master-betting/data/real_kalshi_combos.jsonl") as f:
    tickets = [json.loads(l) for l in f if l.strip()][-8:]
with open("/workspace/master-betting/research/model_researcher/cos085c_downside_cal_gate_2026-12-25/empirical_oos_gate_table.json") as f:
    oos = json.load(f)
dsA = oos["dataset_a_live_combos"]["by_sport_side_ask"]
dsB = oos["dataset_b_forward_tracker"]["by_sport_side_ask"]
def band(a):
    for lo, hi in [(0.70,0.75),(0.75,0.80),(0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,1.00)]:
        if lo <= a < hi: return f"{lo:.2f}-{hi:.2f}"
    return "<0.70"
tot_s = tot_a = tot_b = 0.0
for t in tickets:
    pa = pb = 1.0
    for leg in t["legs"]:
        k = f"{leg['sport'].lower()}|{leg['side'].lower()}|{band(float(leg['side_ask']))}"
        pa *= dsA[k]["empirical_hit_rate"]; pb *= dsB[k]["empirical_hit_rate"]
    tot_s += t["stake"]; tot_a += t["stake"]*pa*t["fill_multiple"]; tot_b += t["stake"]*pb*t["fill_multiple"]
    print(t["ticket_id"], f"A_ev={pa*t['fill_multiple']:.3f}", f"B_ev={pb*t['fill_multiple']:.3f}")
print(f"Wave A: {tot_a:.2f}/{tot_s:.2f} ({(tot_a/tot_s-1)*100:+.1f}%), Wave B: {tot_b:.2f}/{tot_s:.2f} ({(tot_b/tot_s-1)*100:+.1f}%)")
PY
```

## Concrete Test

1. In `research/live_snipe/preplacement_gate.py:960-970`, change `_leg_implied_oos_tier(leg)` to evaluate `max(ask, p_cal)` (not `ask` alone) so legs claiming `p_cal >= 0.85` on `ask < 0.85` cannot dodge the 85% gate.
2. Add an `0.80` empirical OOS gate tier in `validate_oos_tier_gate` + `empirical_oos_gate_table.json` (`min_hit >= 0.80`, `cal_error_vs_pcal >= -0.025`, `cal_error_vs_ask >= -0.02`) so proven negative-ROI buckets like `nba|no|0.80-0.85` (`77.9% / -6.99%` ROI) and `nba|yes|0.75-0.80` (`74.0% / -6.52%` ROI) are hard-denied on `model_floor = 0.80` tickets.
3. Replay all 8 Dec 26 tickets and verify `D26_COS089_20` and `D26_80_100X/250X/500X/1000X` are rejected.
