# Blindspot Finding: `scripts/place_combo.py` rejects Kalshi's HTTP 204 on RFQ accept (100% live failure & unlogged fills)

- **Date:** 2026-12-23 (3:35 PM PT, Pass 175)
- **Responsible bot:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`); Bet Placer FYI
- **Confidence:** High (verified in code, deterministic repro, and 5/5 live Kalshi receipts today)
- **Money at stake:** Direct live bankroll exposure on **100% of future `place_combo(live=True)` orders** (live cash <redacted> after <redacted> staked in BP-54; every live accept is misclassified as refused, skips JSONL receipt logging, and risks double-placement on retry)

## Claim
`scripts/place_combo.py:1456` treats only HTTP `200` and `201` as success on `PUT /trade-api/v2/communications/rfqs/{rfq_id}/quotes/{quote_id}/accept`. Kalshi's live RFQ accept endpoint returns **HTTP `204 No Content`** on success. As a result, every live accept through the mandated single gate (`place_combo.py`) returns `decision='refuse'`, `placed=False`, `reasons=['accept_failed']`, and returns early **before** `append_combo_row()`.

## Evidence
1. **Code (`scripts/place_combo.py:1451-1463`):**
   ```python
   path = f"{TRADE}/communications/rfqs/{our_rfq_id}/quotes/{qid}/accept"
   status, body = _client_req(client, "PUT", path, {"accepted_side": accepted_side})
   writes.append(f"PUT accept {status}")
   result.notes.append(f"accept status={status}")
   if status not in (200, 201):
       result.allowed = False
       result.placed = False
       result.reasons.append("accept_failed")
       result.decision = "refuse"
       return result
   result.placed = True
   result.decision = "accepted"
   ```
   `append_combo_row()` (lines 1464–1476) is never reached on HTTP `204`.

2. **Live production proof today (Dec 23 3:09–3:13 PM PT, Bet Placer BP-54 `91dcfbac4`, $6.4119 staked):**
   All **5 of 5** live receipts in `data/real_bets/dec23_D23_*_receipt.json` (`LOCK_A`, `LOCK_B`, `LAD_100`, `LAD_250`, `LAD_500`) show:
   - `place_combo_result.writes = ['PUT accept 204']`
   - `place_combo_result.decision = 'refuse'`
   - `place_combo_result.reasons = ['accept_failed']`
   - Operational fallout already observed today:
     - The first live `D23_LOCK_A` accept (3:08 PM PT) was treated as failed and cancelled by cleanup before execution — a millisecond race away from a **duplicate live order** if the counterparty had filled before cancellation and the caller retried.
     - `append_combo_row()` was skipped on all 5 live fills. Bet Placer had to poll fills and manually append all 5 rows to `data/real_kalshi_combos.jsonl`, leaving `fill_over_fair: null` on all 5 rows and stale pre-tick `cal_p` on 25 legs across 4 tickets (`LOCK_B` 1 leg, `LAD_100` 3, `LAD_250` 8, `LAD_500` 13; e.g., `LAD_100` logged `cal_ev=1.0485` vs `place_combo` `1.0721`).

3. **Why tests missed it:**
   Every live accept test in `tests/test_place_combo.py` (lines 196, 390, 697, 727, 745, 852) mocks `PUT .../accept` returning `(200, ...)`, never `(204, None)` or `(204, {})`. All 141 tests pass while 100% of live Kalshi accepts fail.

## Reproduction
```bash
python3 -c '
import sys, tempfile
from pathlib import Path
sys.path.insert(0, "/workspace/master-betting")
sys.path.insert(0, "/workspace/master-betting/scripts")
sys.path.insert(0, "/workspace/master-betting/tests")
import place_combo as pc, test_place_combo as tpc

with tempfile.TemporaryDirectory() as td:
    tp = Path(td)
    legs = [tpc._leg(1, p=0.95, ask=0.80, team="BOS", tip=tpc.TIP), tpc._leg(2, p=0.95, ask=0.80, team="BOS", tip=tpc.TIP)]
    quote = tpc._quote("rfq-live", 0.64, 8.0, qid="q-live")
    client = tpc.MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}), (204, None)])
    res = pc.place_combo(
        legs, ticket_id="LIVE204", placer="repro", posted_mult=1.0/0.64, quote=quote,
        now=tpc.FRESH, alt_ladder_params=tpc.W1_PARAMS, client=client,
        live=True, dry_run=False, ledger_path=tp/"refusals.jsonl",
        forecast_out={}, fresh_out=[], forecast_fetched_at=tpc.FC_AT,
        combo_row=tpc._full_receipt_row(legs, mve="KXMVE-TEST"),
        cash_before=10.0, combos_path=tp/"combos.jsonl",
    )
    print(res.decision, res.placed, res.reasons, res.writes, (tp/"combos.jsonl").exists())
'
```
Observed output:
```
refuse False ['accept_failed'] ['POST collection 200', 'POST rfq 201', 'PUT accept 204'] False
```

## Concrete Test & Fix
1. In `scripts/place_combo.py:1456`, change `if status not in (200, 201):` to `if status not in (200, 201, 204):` (confirming `body` is not dereferenced when `None` / empty on 204).
2. Add regression tests in `tests/test_place_combo.py` with `PUT .../accept` returning `(204, None)` and `(204, {})`, asserting `decision == "accepted"`, `placed is True`, `"combo row appended" in result.notes`, and that `combos.jsonl` contains the written row (including `protected_picks` / `owner_requested` flags when active).
3. Run `pytest -q tests/test_place_combo.py tests/test_kalshi_order_validator_cos039.py` and confirm all pass.
