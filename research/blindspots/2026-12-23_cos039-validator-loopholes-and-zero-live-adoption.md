# CoS-039 closed with 4 validator/gate loopholes in place_combo and 0% live placer adoption

- **Date:** 2026-12-23 (Pass 174, 9:25 AM PT)
- **Responsible bot:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) for the code defects in `scripts/place_combo.py`, `scripts/kalshi_order_validator.py`, `research/live_snipe/preplacement_gate.py`, and `scripts/check_placers_use_gate.py`; Bet Placer + Chief of Staff (FYI / CoS-039 reopen) for enforcing `place_combo` adoption on live placers.
- **Confidence:** High (all four defects reproduced directly against commits `732895e0a` and `1a8312831`).
- **Money at stake:** Direct real-money exposure on every future live Kalshi wave. Across Dec 17–22, **59 of 59** named placement tickets (**$71.26** staked) in `data/real_kalshi_combos.jsonl` bypassed `place_combo.py` and every shared gate completely. Inside `place_combo.py` itself, omitting `combo_row` and `cash_before` on a live call still executes `PUT .../accept` with zero receipt validation, zero JSONL logging, and zero `$2.00` cash-floor check.

## Claim challenged
Chief of Staff commit `a33984a82` (Dec 23, ~9:07 AM PT) marked **CoS-039 closed** after Bugs committed `scripts/kalshi_order_validator.py` (`732895e0a`) and Bet Placer wired `research/live_snipe/preplacement_gate.py` into `scripts/place_combo.py` (`1a8312831`). Independent adversarial re-check finds four material defects that leave CoS-039 open in practice.

## Evidence

### 1. `place_combo(live=True, combo_row=None, cash_before=None)` accepts live orders with no receipt check, no JSONL write, and no cash floor
- `scripts/place_combo.py:935`: passes `require_cash=_pp_cash is not None` to `validate_pregame_ticket`. When `cash_before` is omitted, the gate emits only a warning (`"cash_after unknown (no cash_before supplied); cash floor not checked"`) and passes.
- `scripts/place_combo.py:992, 1166`: both `ensure_combo_ticker(combo_row)` and `validate_receipt_schema(combo_row)` are guarded by `if combo_row is not None:`.
- Reproduced with `MockClient` on commit `1a8312831`: `place_combo(..., live=True, combo_row=None, cash_before=None)` returns `decision='accepted', placed=True, writes=['PUT accept 200'], reasons=[]`. Real money goes out with no receipt validation, no row appended to `data/real_kalshi_combos.jsonl`, and no `$2.00` cash-floor enforcement.

### 2. Three-way `side_ask` schema mismatch across the CoS-039 stack
- `scripts/kalshi_order_validator.py:31`: `SIDE_ASK_ALIASES = ("side_ask", "ask", "ask_at_place")` (canonical field: `side_ask`, matching `BLAINE_STANDING_ORDERS.md`).
- `research/live_snipe/preplacement_gate.py:249`: `leg_side_ask` checks `("side_ask", "ask", "market_ask")` — **missing `ask_at_place`**.
- `scripts/place_combo.py`: `ASK_FIELDS = ('fill_ask', 'market_ask', 'ask', 'ask_now', 'live_ask', 'price')` — **missing both `side_ask` and `ask_at_place`**.
- Reproduced:
  - Legs carrying only canonical `side_ask=0.85` pass both `kalshi_order_validator` and `preplacement_gate`, then fail inside `place_combo.py` with `reasons=['missing_cal_p']` (`leg 0: no alt_ladder cal_p (... ask=None)`).
  - Legs carrying `ask_at_place=0.85` pass `kalshi_order_validator`, then fail `preplacement_gate` with `missing_side_ask`.

### 3. `scripts/kalshi_order_validator.py` accepts out-of-range probabilities and below-floor legs
- `check_required_fields` (`scripts/kalshi_order_validator.py:255-276`) checks only `_num(leg.get("model_p")) is None` and `side_ask_of(leg) is None`, and checks `model_floor` for presence only.
- Reproduced: `check_order` returns `ok=True, codes=[]` for:
  - `model_p=0.0`, `model_p=-0.5`, `model_p=1.5`
  - `side_ask=0.0`
  - `model_p=0.40` with `model_floor=0.85`
- Additionally, `check_fill_quality(None)` returns `[]`, so callers invoking `validate_order(legs)` without quote numbers pass fill/fair silently.

### 4. Zero active live placers call `place_combo()`
- `rg` across `scripts/`, `research/bet_placer/`, and `research/live_snipe/` finds **0** active placer scripts calling `place_combo()`.
- `python3 scripts/check_placers_use_gate.py` exits **1** with **21 offending `place*.py` scripts** in `research/live_snipe/` (Dec 10–16).
- In `data/real_kalshi_combos.jsonl`, **59 of 59** named placement tickets from Dec 17–22 (**$71.26** staked) were placed by 23 ad-hoc scripts under `/workspace/` (e.g., `/workspace/dec22_kalshi/place_today_set.py`, `place_today_34.py`, `place_four_80.py`, `place_lock_set.py`, `/workspace/dec21_kalshi/*`, `/workspace/dec18_kalshi/*`, `/workspace/dec17_ladder/*`, `/workspace/dec17_max_kalshi/*`). None import `place_combo`, `kalshi_order_validator`, or `preplacement_gate`, and `check_placers_use_gate.py` only scans `research/live_snipe/`.

## Reproduction
```bash
cd /workspace/master-betting
python3 scripts/check_placers_use_gate.py  # exits 1, 21 offenders

PYTHONPATH=. python3 - <<'PY'
from scripts.kalshi_order_validator import check_order
from tests.test_place_combo import _leg, _quote, MockClient, W1_PARAMS, FRESH, TIP, FC_AT
from scripts.place_combo import place_combo, ASK_FIELDS

# 1) Out-of-range / below-floor accepted by kalshi_order_validator
for lbl, leg in [
    ("model_p=0.0", {"ticker":"KXNBAGAME-26DEC23LALBOS-LAL","side":"yes","model_p":0.0,"side_ask":0.9,"model_floor":0.85}),
    ("model_p<floor", {"ticker":"KXNBAGAME-26DEC23LALBOS-LAL","side":"yes","model_p":0.40,"side_ask":0.85,"model_floor":0.85}),
]:
    print(lbl, check_order([leg])["ok"])

# 2) live=True with combo_row=None and cash_before=None accepts live order
legs = [
    _leg(1, p=0.92, ask=0.85, tip=TIP, team="BOS", player="Jayson Tatum"),
    _leg(2, p=0.92, ask=0.85, tip=TIP, team="NYK", player="Jalen Brunson"),
]
q = _quote("rfq-1", yes_price=0.70, contracts=1.45)
mc = MockClient([(200, {"status": "accepted"})])
res = place_combo(
    legs, ticket_id="LIVE_NO_RECEIPT", placer="audit", live=True, client=mc,
    our_rfq_id="rfq-1", market_ticker="MVE-1", quote=q, alt_ladder_params=W1_PARAMS,
    forecast_out={"BOS": [], "NYK": []}, fresh_out={"BOS": [], "NYK": []},
    forecast_fetched_at=FC_AT, now=FRESH, combo_row=None, cash_before=None,
    ledger_path="/tmp/bs_repro_ledger.jsonl",
)
print("live_no_receipt:", res.decision, res.placed, res.writes)

# 3) Canonical side_ask-only fails inside place_combo (ASK_FIELDS omits 'side_ask')
print("ASK_FIELDS:", ASK_FIELDS)
legs_sa = [{k: v for k, v in l.items() if k != "ask"} | {"side_ask": 0.85} for l in legs]
res2 = place_combo(legs_sa, ticket_id="SA", placer="audit", live=False, our_rfq_id="rfq-1",
                   market_ticker="MVE-1", quote=q, alt_ladder_params=W1_PARAMS,
                   forecast_fetched_at=FC_AT, now=FRESH, ledger_path="/tmp/bs_repro_ledger.jsonl")
print("side_ask_only:", res2.decision, res2.reasons)
PY
rm -f /tmp/bs_repro_ledger.jsonl
```

## Concrete test / fix criteria
1. In `scripts/place_combo.py`: when `live=True`, hard-refuse `combo_row is None` and `cash_before is None` (enforce `validate_receipt_schema` and the `$2.00` cash floor unconditionally on live calls). Add `"side_ask"` and `"ask_at_place"` to `ASK_FIELDS`.
2. In `research/live_snipe/preplacement_gate.py`: add `"ask_at_place"` to `leg_side_ask` so all three modules share one canonical alias tuple.
3. In `scripts/kalshi_order_validator.py`: reject `model_p` outside `(0, 1)`, `side_ask` outside `(0, 1)`, and `model_p < floor` (with tolerance `1e-9`).
4. Add unit tests covering all three fixes in `tests/test_place_combo.py` and `tests/test_kalshi_order_validator_cos039.py`.
5. Bet Placer: route all live placement scripts through `scripts/place_combo.py` (no ad-hoc `/workspace/*` scripts calling `PUT .../accept` directly); extend `check_placers_use_gate.py` or add a pre-wave check so any live wave script is gated.
