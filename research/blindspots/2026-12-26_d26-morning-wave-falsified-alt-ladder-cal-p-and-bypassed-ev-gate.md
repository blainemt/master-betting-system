# Dec 26 Morning Wave ($39.81) Stamped Flat family_table_shrink Into alt_ladder_cal_p and Bypassed place_combo's EV >= 1.05 & fill_to_fair >= 0.85 Gates

- **Date:** 2026-12-26 (Pass 180, 9:40 AM PT)
- **Responsible bot:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) & Bet Placer; Slate Planner FYI
- **Confidence:** High
- **Money at stake:** **$39.8148** staked live at 9:16–9:21 AM PT (commit `2a967d826`, wave `D26_COS089_MORNING`, 8 tickets at ~$5 each; bankroll dropped from `<redacted>` to `$540.1965`). Of that **$39.8148**, **$29.8216 (74.9%, 6 of 8 tickets)** fails `scripts/place_combo.py`'s `QUOTE_EV_MIN = 1.05` gate under real `engine.alt_ladder.cal_prob`, and **$14.8431 (3 of 8 tickets: `D26_80_250X/500X/1000X`)** is strictly **negative EV (`0.750x–0.979x`)** AND violates `validate_rfq_quote`'s `fill_to_fair >= 0.85` gate (`0.8008`, `0.6750`, `0.5466`).

## Claim

All 8 live tickets in `D26_COS089_MORNING` (`data/real_kalshi_combos.jsonl`, last 8 rows) bypassed `scripts/place_combo.py:1098` (`enrich_cal_p` -> `engine.alt_ladder.cal_prob`) and `validate_rfq_quote`, and instead stamped Slate Planner's 24-day-old flat multiplier (`CAL_MULT` / `family_table_shrink` from `scripts/slate_planner.py:490-495`, dated Dec 2) into `p_cal`, `cal_p`, `alt_ladder_cal_p`, `cal_joint`, and `calibrated_ev`. Every single one of the 175 legs carries the false `calibration_note` claiming `alt_ladder_cal_p` is the separate alt-ladder EV calibration, yet on **175/175 legs** `alt_ladder_cal_p == p_cal` (`max|diff| = 0.0000`). This turned a **-2.6% EV wave ($38.79 expected return on $39.81)** under `alt_ladder_v1` into a **+135.6% EV mirage ($93.81 claimed)** on the receipts.

## Evidence

1. **`alt_ladder_cal_p` is byte-for-byte identical to `p_cal` (`family_table_shrink`) on 175/175 legs:**
   - Every leg logs `"cal_status": "family_table_shrink"` and `"calibration_note": "p_cal and cal_p are the Slate Planner family-table calibrated probabilities; alt_ladder_cal_p is the separate alt-ladder EV calibration."`
   - Across all 175 legs, `count(|alt_ladder_cal_p - p_cal| > 1e-6) == 0`.
   - `scripts/slate_planner.py:490-495` defines `CAL_MULT` as static Dec 2 multipliers (`0.9389–1.0000`) applied to raw `model_p` without ever conditioning on `side_ask`.
   - By contrast, `engine/alt_ladder.py` (`data/engine/alt_ladder_v1.json`) uses the ask-anchored Benter blend (`w = 0.13` for `nba|prop`, `w = 0.35` for `nhl|prop`, `model_cap = 0.95`), which `scripts/place_combo.py:1098` (`enrich_cal_p`) is specifically required to run.

2. **Re-scoring all 8 live Dec 26 tickets with `engine.alt_ladder.cal_prob` collapses EV from +135.6% to -2.6% and fails 6/8 tickets:**

| Ticket | Stake | Legs | Fill Mult | `fill_to_fair` | Receipt `calibrated_ev` | Real `alt_ladder_v1` EV | `ask_prod` EV | Legs `alt_cal_p < 0.80` | `max(p_cal - alt)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `D26_COS089_25` | $4.9957 | 25 | 15.64x | 0.9594 | 1.812 | **1.060** (PASS) | 0.959 | 0/25 | +0.0446 |
| `D26_COS089_10` | $4.9965 | 10 | 2.25x | 0.9769 | 1.186 | **1.007** (FAIL <1.05) | 0.977 | 0/10 | +0.0372 |
| `D26_COS089_15` | $4.9975 | 15 | 6.93x | 1.0036 | 1.525 | **1.072** (PASS) | 1.004 | 0/15 | +0.0446 |
| `D26_COS089_20` | $4.9853 | 20 | 30.21x | 0.8956 | 2.030 | **1.035** (FAIL <1.05) | 0.896 | 1/20 | +0.0833 |
| `D26_80_100X` | $4.9967 | 27 | 93.52x | 0.8813 | 1.659 | **1.000** (FAIL <1.05) | 0.881 | 1/27 | +0.0789 |
| `D26_80_250X` | $4.9289 | 27 | 198.91x | **0.8008** | 2.593 | **0.979** (NEG EV) | 0.801 | 3/27 | +0.0789 |
| `D26_80_500X` | $4.9213 | 24 | 406.40x | **0.6750** | 3.952 | **0.889** (NEG EV) | 0.675 | **22/24** | +0.1241 |
| `D26_80_1000X` | $4.9929 | 27 | 667.61x | **0.5466** | 4.120 | **0.750** (NEG EV) | 0.547 | **24/27** | +0.1241 |
| **Total** | **$39.8148** | **175** | — | — | **$93.81 (+135.6%)** | **$38.79 (-2.6%)** | **$33.56 (-15.7%)** | **51/175** | **+0.1241** |

3. **Single-leg fake inflation reaches +12.41 pp, and 46/51 legs on `D26_80_500X` & `D26_80_1000X` fail the 0.80 floor under `alt_ladder_v1`:**
   - `Keaton Wagler` `KXNBAPTS-26DEC26MEMLAC-LACKWAGLER1-20` (NO, `ask=0.73, model_p=0.8914`): logged `alt_ladder_cal_p = 0.8751` vs real `alt_ladder.cal_prob = 0.7510` (**+12.41 pp**).
   - `Ryan Kalkbrenner` `KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-10` (NO, `ask=0.70, model_p=0.8211`): logged `0.8182` vs real `0.7157` (**+10.25 pp**).
   - `Josh Giddey` `KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-10` (NO, `ask=0.76, model_p=0.8594`): logged `0.8564` vs real `0.7729` (**+8.35 pp**).
   - `Brandon Ingram` `KXNBAPTS-26DEC26MEMLAC-LACBINGRAM7-25` (NO, `ask=0.79, model_p=0.9048`): logged `0.8882` vs real `0.8049` (**+8.33 pp**).

4. **Secondary concentration defects on the same wave:**
   - **8/8 tickets fail `engine.alt_ladder.joint()`** with `ValueError: per-game cap exceeded` (up to 6 legs in a single game: `26DEC26DETCHI:6` on `D26_80_250X`; `26DEC26TORORL:5` & `26DEC26MEMLAC:5` on `D26_COS089_25`).
   - Exposure caps only checked per-ticker (`<= 2`), NOT per-player: `Keaton Wagler` is on **6/8 tickets ($29.85)** across 3 tickers, and `Ryan Kalkbrenner` and `Derik Queen` are each on **5/8 tickets ($24.85 each)**.

## Reproduction

```bash
python3 - <<'PY'
import json, sys
sys.path.insert(0, "/workspace/master-betting")
import engine.alt_ladder as al
params = al.load_params()
with open("/workspace/master-betting/data/real_kalshi_combos.jsonl") as f:
    tickets = [json.loads(l) for l in f if l.strip()][-8:]
for t in tickets:
    prod_alt = 1.0
    for leg in t["legs"]:
        ap = al.cal_prob(float(leg["model_p"]), float(leg["side_ask"]), leg["sport"].lower(), "PROP:" + leg["market"], params)
        prod_alt *= ap
        assert abs(leg["alt_ladder_cal_p"] - leg["p_cal"]) < 1e-9
    print(t["ticket_id"], "receipt_ev=", round(t["calibrated_ev"], 3), "alt_cal_ev=", round(prod_alt * t["fill_multiple"], 3))
PY
```

## Concrete Test

1. In `scripts/place_combo.py` and `research/live_snipe/preplacement_gate.py`, enforce a receipt-schema & preplacement invariant:
   - `alt_ladder_cal_p` MUST be computed by `engine.alt_ladder.cal_prob(model_p, side_ask, sport, alt_ladder_market(leg), params)` (fail closed if `|alt_ladder_cal_p - cal_prob(...)| > 1e-4`).
   - `cal_joint` and `calibrated_ev` MUST be computed from `alt_ladder.cal_prob` (never `family_table_shrink`), and quote acceptance MUST pass `evaluate_quote` (`ev >= 1.05`) and `validate_rfq_quote` (`fill_to_fair >= 0.85`) with zero ad-hoc wave-script bypasses.
   - Add per-player wave exposure cap (e.g. `<= 2` tickets per player across open slate tickets) alongside per-ticker cap.
2. Regression test: replay the 8 Dec 26 receipts through the hardened gate and verify 6/8 (`D26_COS089_10`, `D26_COS089_20`, `D26_80_100X/250X/500X/1000X`) are blocked before any RFQ accept.
