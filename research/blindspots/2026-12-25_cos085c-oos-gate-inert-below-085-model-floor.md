# CoS-085C Guardrail 3 (validate_oos_tier_gate) Is Completely Inert When model_floor < 0.85 — Passed 9 HARD-DENY NFL 0.85–0.99 YES Legs on D25W3/D25W3L

- **Date:** 2026-12-25 (Pass 179, 3:35 PM PT)
- **Responsible bot:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) & Model Researcher; Bet Placer FYI
- **Confidence:** High
- **Money at stake:** Direct live-bankroll exposure (**$7.3518** across all 6 Dec 25 Wave 3 / Wave 3L tickets, plus every future mixed-floor ticket). Allows the exact `nba|PROT|yes` (`84.12%`, MIA@BOS -$16.4519 killer) and `nfl|STD|yes` (`72.73%–79.49%`) `HARD DENY` legs to bypass Guardrail 3 simply by including one leg below `0.85`.

## Claim

`CoS-085C` Guardrail 3 (`validate_oos_tier_gate` in `research/live_snipe/preplacement_gate.py:722-770, 1054-1160`, shipped in `ee0e5e7d3`) only activates when ticket-level `claimed_oos_tier()` returns `0.85` or `0.90`. On **any** ticket whose `model_floor < 0.85` (e.g., `0.65–0.80`), `claimed_oos_tier()` returns `None` and `validate_oos_tier_gate()` short-circuits to `allowed=True` without inspecting a single leg — even for legs inside that ticket priced at `side_ask >= 0.85`, even for `*PROT` YES legs with 5c spreads, and even for `HARD DENY` NFL `0.85–0.99` YES legs.

## Evidence

1. **Already happened live on 6 of 6 Wave 3 / Wave 3L tickets ($7.3518, placed 34–46 minutes after `ee0e5e7d3`):**
   - `D25W3_100` (`model_floor=0.6685`), `D25W3_250` (`0.6848`), `D25W3_500` (`0.6848`), `D25W3L_250` (`0.65`), `D25W3L_500` (`0.68`), `D25W3_1000` (`0.65`): `claimed_oos_tier()` returned `None` on **6 of 6**, so Guardrail 3 passed **6 of 6** with 0 checks.
   - Across those 6 tickets were **44 legs with `side_ask >= 0.85`**, of which **9 legs** belong to `HARD DENY` cells in `empirical_oos_gate_table.json` (`c36961d3a`):
     - `nfl|STD|yes|0.85-0.90`: **3 legs** (empirical OOS hit rate **79.49%**, `-7.36 pp` vs ask)
     - `nfl|STD|yes|0.90-0.95`: **5 legs** (empirical OOS hit rate **72.73%**, `-19.00 pp` vs ask)
     - `nfl|STD|yes|0.95-0.99`: **1 leg** (unverified / fails `gate_85_pass`)
2. **Exact MIA@BOS `*PROT` YES killer bypasses Guardrail 3 with one `0.70` leg:**
   - Constructing a ticket with `model_floor=0.70` containing the exact Dec 25 MIA@BOS blowout killer (`KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8` YES, `bid=0.85, ask=0.90`, 5c spread) + `KXNFLRECYDS` YES at `ask=0.92` + one `0.70` NBA leg returns:
     - `model_floor=0.70` -> `allowed=True, claimed_tier=None, reasons=[]`
     - `model_floor=0.85` -> `allowed=False, claimed_tier=0.85, 18 reasons` (including `oos_prot_yes_hard_denied`, `oos_spread_exceeds_4c`, `oos_calibration_insufficient_dates`)

## Reproduction

```bash
python3 -c '
from research.live_snipe.preplacement_gate import validate_oos_tier_gate
ticket = {
    "ticket_id": "REPRO_PROT_BYPASS",
    "model_floor": 0.70,
    "legs": [
        {"ticker": "KXNBAREBPROT-26DEC25MIABOS-MILGANTETOKOUNMPO34-8", "sport": "nba", "series": "KXNBAREBPROT", "side": "yes", "side_bid": 0.85, "side_ask": 0.90, "model_p": 0.91, "p_cal": 0.91},
        {"ticker": "KXNFLRECYDS-26DEC25LARSEA-SEARSHAHEED22-10", "sport": "nfl", "series": "KXNFLRECYDS", "side": "yes", "side_bid": 0.88, "side_ask": 0.92, "model_p": 0.93, "p_cal": 0.93},
        {"ticker": "KXNBAPTS-26DEC25OKCMIN-OKCSGILGEOUS2-25", "sport": "nba", "series": "KXNBAPTS", "side": "yes", "side_bid": 0.69, "side_ask": 0.70, "model_p": 0.72, "p_cal": 0.72},
    ],
}
for fl in (0.70, 0.85):
    r = validate_oos_tier_gate({**ticket, "model_floor": fl}, legs=ticket["legs"], model_floor=fl)
    print(f"model_floor={fl} -> allowed={r.allowed} tier={r.metrics.get("claimed_oos_tier")} n_reasons={len(r.reasons)}")
'
```

## Concrete Test & Fix

1. **Per-leg enforcement on `side_ask >= 0.85` (and unconditional `*PROT` YES hard-deny):** In `validate_oos_tier_gate` (`preplacement_gate.py:1054+`), evaluate the empirical OOS table **per leg** for every leg with `side_ask >= 0.85` (using `gate_90_pass` when `side_ask >= 0.90` and `gate_85_pass` when `0.85 <= side_ask < 0.90`) **regardless of ticket-level `model_floor`**, and enforce `nba|PROT|yes` hard-deny + 4c spread cap on every `ask >= 0.85` leg regardless of `model_floor`.
2. **Pytest regression:** Add the exact `REPRO_PROT_BYPASS` test above (`model_floor=0.70` containing `KXNBAREBPROT` YES at `0.90` and `KXNFLRECYDS` YES at `0.92`) and assert `allowed is False`.
