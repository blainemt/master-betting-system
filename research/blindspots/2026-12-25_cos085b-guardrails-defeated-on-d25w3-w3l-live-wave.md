# CoS-085B Guardrails 1 & 2 Defeated on First Live Deployment (D25W3 + D25W3L, $7.35 = 70% of Bankroll)

- **Date:** 2026-12-25 (Pass 179, 3:35 PM PT)
- **Responsible bot:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`); Bet Placer FYI
- **Confidence:** High
- **Money at stake:** Direct live-bankroll exposure. **$7.3518** across 6 open Dec 25 tickets (`D25W3_100`, `D25W3_250`, `D25W3_500`, `D25W3L_250`, `D25W3L_500`, `D25W3_1000`), representing **69.8%** of Blaine's remaining **$10.5386** cash balance — placed within 45 minutes of closing P0 `CoS-085` (`ef253a986`). Six single legs each carry **$4.86–$4.95** (46–47% of remaining bankroll) across 4 open tickets.

## Claim

Within 45 minutes of closing P0 `CoS-085` (`3a41638ee`, `ee0e5e7d3`, `ef253a986`), three concrete pipeline/code defects allowed the very next live deployment (`D25W3` + `D25W3L`, commits `b3fc743c1` and `124658e51`) to defeat `CoS-085B` Guardrails 1 & 2 and bypass `scripts/place_combo.py` / `preplacement_gate.py`:

1. **Guardrail 1 (`validate_wave_exposure`) is scoped to `wave_id` instead of slate/open-ticket exposure, so wave-ID splitting (`D25W3` -> `D25W3L`, 10 minutes apart on the same 3 pregame games) resets the `<= 2/leg` cap to zero.**
2. **Guardrail 2 (`validate_negative_edge_legs`) uses strict `<` (`mp + EPS < ask`) and `model_cap_ask_fallback_leg` only fires at `ask >= 0.95`, letting 16 of 18 completely unmodeled live legs pass cleanly by stamping `model_p = p_cal = side_ask`.**
3. **`bp68/live_mix` (`D25W3L_250`, `D25W3L_500`, `D25W3_1000`, $4.3835) bypassed `scripts/place_combo.py` and `preplacement_gate.py` completely** (all 3 fail `validate_pregame_ticket`), and `scripts/place_combo.py:1712` misclassifies live-mix tickets as `live=False` via `all(... l.get("is_live"))`.

*(Note: Blaine explicitly requested the 3:16 PM PT `D25W3L` live-mix fills at $1.50 via `t2894u/t2897u`. This finding is strictly about the code/pipeline bypass and gate loopholes, not about Blaine's override or the closed percent-of-posted floor.)*

## Evidence

### 1. Wave-ID splitting defeated Guardrail 1 (`<= 2/leg`) across 49 legs
- `research/live_snipe/preplacement_gate.py:479-507` (`load_wave_history_tickets`) filters `if row_wave != target_wave: continue`.
- `D25W3` (3:04–3:06 PM PT, 3 tickets, $2.9683, `wave_id="D25W3"`) and `D25W3L` (3:16 PM PT, 3 tickets, $4.3835, `wave_id="D25W3L"`) both draw their pregame legs from the exact same 3 games (`26DEC25OKCMIN`, `26DEC25DENGSW`, `26DEC25LARSEA`).
- Within `D25W3` alone: max leg exposure = 2 (`we_same_wave_allowed=True`). Within `D25W3L` alone: max leg exposure = 2 (`we_same_wave_allowed=True`).
- **Combined across the 6 open tickets ($7.3518):** unique leg distribution is `{1: 19, 2: 2, 3: 43, 4: 6}` — **49 legs appear on 3–4 open tickets**, triggering **55 Guardrail-1 violations** (`19` on `D25W3L_250`, `8` on `D25W3L_500`, `28` on `D25W3_1000`).
- Six legs sit on **4 of 6 open tickets** ($4.86–$4.95 at risk on a single leg):
  - `KXNBAPTS-26DEC25OKCMIN-MINLBALL1-30|no`: 4 tickets ($4.9471)
  - `KXNBAPRA-26DEC25OKCMIN-OKCKWILLIAMSSF-10|yes`: 4 tickets ($4.8758)
  - `KXNBAREB-26DEC25OKCMIN-MINLBALL1-8|no`: 4 tickets ($4.8758)
  - `KXNBA3PT-26DEC25DENGSW-GSWBPODZIEMSKI2-2|yes`: 4 tickets ($4.8630)
  - `KXNBAPTS-26DEC25DENGSW-GSWCBASSEY28-5|yes`: 4 tickets ($4.8630)
  - `KXNBA3PT-26DEC25OKCMIN-OKCKWILLIAMSSF-1|yes`: 4 tickets ($4.8630)

### 2. Unmodeled live legs pass Guardrail 2 via `model_p = p_cal = side_ask`
- Across `D25W3L_250` (5 live legs), `D25W3L_500` (6 live legs), and `D25W3_1000` (7 live legs): **18 of 18 live legs** (`PHI@LAL` and `BUF@DEN`) have `model_p == p_cal == side_ask` (zero model; e.g., `KXNFLGAME-26DEC25BUFDEN-BUF` `0.74/0.74/0.74`, `KXNBAPTS-26DEC25PHILAL-PHILJAMES23-20` `0.88/0.88/0.88`).
- `validate_negative_edge_legs` (`preplacement_gate.py:663-695`) only fails `mp + EPS < ask` or `pc + EPS < ask`, so all **18/18** pass Guardrail 2 (`neg_allowed=True`).
- `model_cap_ask_fallback_leg` only catches `ask >= 0.95` (**2 of 18**: `DENBNIX10-225` and `LAL100`), silently passing the remaining **16 of 18** unmodeled live legs (`ask = 0.74..0.94`).

### 3. `bp68/live_mix` bypassed `place_combo.py` & `preplacement_gate.py`, plus `place_combo.py:1712` live-mix bug
- `data/real_bets/D25W3L_250.json`, `D25W3L_500.json`, and `D25W3_1000.json` (`placer: "bp68/live_mix"`) omit `place_combo.py` fields (`writes`, `quote_ev`, `ev_min`, `receipt_schema_valid`).
- Passing those 3 JSONL rows directly to `preplacement_gate.validate_pregame_ticket(..., live=True)` **refuses 3 of 3**:
  - `D25W3L_250`: `model_cap_ask_fallback_leg` (`leg[21] DENBNIX10-225`) + `live_combo_over_10_legs_needs_fill_to_fair>=0.75 (legs=33, fill_to_fair=0.2193)`
  - `D25W3L_500`: `live_combo_over_10_legs_needs_fill_to_fair>=0.75 (legs=33, fill_to_fair=0.3793)`
  - `D25W3_1000`: `model_cap_ask_fallback_leg` (`leg[30] LAL100`) + `live_combo_over_10_legs_needs_fill_to_fair>=0.75 (legs=36, fill_to_fair=0.1208)`
- In `scripts/place_combo.py:1712`, when `ticket_live` is `None`, live mode is inferred via `all(isinstance(l, Mapping) and l.get("is_live") for l in enriched)`. That evaluates to `False` on **every** live-mix combo (both because only some legs are live and because `bp68` tags legs with `"live": true`, not `"is_live"`).

## Reproduction

```bash
python3 -c '
import json
from research.live_snipe.preplacement_gate import validate_wave_exposure, validate_pregame_ticket, validate_negative_edge_legs
rows = [json.loads(l) for l in open("data/real_kalshi_combos.jsonl") if l.strip()]
w3 = [r for r in rows if r.get("event") == "combo_fill" and r.get("slate_date") == "2026-12-25" and str(r.get("tag","")).startswith("D25W3")]
for r in w3:
    prior_all = [x for x in w3 if x is not r and str(x.get("ts_pt","")) < str(r.get("ts_pt",""))]
    we = validate_wave_exposure(r["legs"], prior_wave_tickets=prior_all, wave_id="ALL", slate_date="2026-12-25")
    pg = validate_pregame_ticket(r, slate_date="2026-12-25", wave_id=r.get("wave_id"), cash_before=r.get("balance_before"), max_stake=1.50, blaine_request_id=r.get("blaine_request_id"), live=bool(r.get("live_legs")))
    print(r["tag"], "neg_ok=", validate_negative_edge_legs(r["legs"]).allowed, "slate_wave_ok=", we.allowed, "slate_viol=", len(we.reasons), "pg_ok=", pg.allowed, "pg_reasons=", pg.reasons)
'
```

## Concrete Test & Fix

1. **Slate/unsettled-level exposure cap in `validate_wave_exposure`:** Default `load_wave_history_tickets` to aggregate across **all unsettled `combo_fill` tickets on `slate_date`** (ignoring `wave_id`, or enforcing both `<= 2/leg` per `wave_id` AND `<= 2/leg` across all open tickets on the same `slate_date`). Add a pytest regression where `wave_id="W3"` and `wave_id="W3L"` share a leg across 3 tickets on the same `slate_date` -> must FAIL CLOSED.
2. **Close the `model_p == p_cal == side_ask` unmodeled-leg loophole:** Reject any leg where `abs(model_p - side_ask) <= 1e-6 and abs(p_cal - side_ask) <= 1e-6` unless it carries an explicit, non-fallback `model_source` (never raw ask copy), at ALL ask levels — not just `ask >= 0.95`.
3. **Fix `scripts/place_combo.py:1712`:** Change `all(... l.get("is_live"))` to `any(isinstance(l, Mapping) and (l.get("is_live") or l.get("live")) for l in enriched)` and route live-mix placements through `scripts/place_combo.py` instead of ad-hoc `bp68/live_mix` scripts.
