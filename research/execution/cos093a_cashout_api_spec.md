# CoS-093A: Kalshi Combo Cash-Out API Contract & Execution Helper

**Owner:** Bet Placer (`CoS-093A`)  
**Consumers:** Live Tracker (`CoS-093C` local Python zero-AI-credit monitor), Model Researcher (`CoS-093B` trigger calibration)  
**Helper Module:** `scripts/cashout_combo.py`  
**Regression Tests:** `tests/test_cashout_combo.py`  
**Verified Date:** Dec 25, 2026 (read-only forensic audit against 3 live Kalshi cash-out fills)

---

## 1. Empirical Verification (Dec 25, 2026 Live Cash-Outs)

All 3 Dec 25 combo cash-outs executed via the **Kalshi Communications RFQ** flow (NOT direct order-book market/limit orders).

| Ticket | Full Ticker | Executed (PT) | RFQ ID | Quote ID | Contracts (`count_fp`) | `yes_bid` | `no_price` | Gross (`C*P_yes`) | Actual Fee | Formula Fee | Residual | Net Cash-Out |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `D25W4_45_PROT` | `KXMVECROSSCATEGORY-S2026RQD2NTSH63EXVLES-MZNGRATHN` | 8:50:01 PM PT | `d8cb67c3-...` | `046404c9-...` | 1044.88 | $0.3760 | $0.6240 | $392.874880 | $17.160780 | $17.160780 | **$0.000000** | **$375.7141** |
| `D25W5_90PLUS` | `KXMVECROSSCATEGORY-S2026UEQJPZ5L7HPP5Y6O-PSPHSHSCH` | 8:55:07 PM PT | `e14925de-...` | `afca8912-...` | 166.66 | $0.4630 | $0.5370 | $77.163580 | $2.900580 | $2.900580 | **$0.000000** | **$74.2630** |
| `D25W4_45` | `KXMVECROSSCATEGORY-S2026ZG2QD5MOPV5JGTL6-E2I2NMAUR` | 8:55:21 PM PT | `9a26fc81-...` | `46ffc905-...` | 247.52 | $0.4200 | $0.5800 | $103.958400 | $4.220800 | $4.220800 | **$0.000000** | **$99.7376** |

**Total verified net proceeds:** `$375.7141 + $74.2630 + $99.7376 = $549.7147`.

### Verified API Endpoints & Payloads

1. **Check owned YES position (read-only):**
   - `GET /trade-api/v2/portfolio/positions?ticker={market_ticker}&limit=100`
   - Read `position_fp` (fractional string, e.g. `"1044.88"`) or fallback `position`. Must be `> 0`.
2. **Create sell RFQ:**
   - `POST /trade-api/v2/communications/rfqs`
   - Payload: `{"market_ticker": market_ticker, "contracts_fp": f"{contracts:.2f}", "rest_remainder": False}`
   - Note: Use `contracts_fp` (NOT `target_cost_centi_cents`), and ALWAYS `rest_remainder: False`.
3. **Poll maker quotes:**
   - `GET /trade-api/v2/communications/quotes?rfq_id={rfq_id}&rfq_creator_user_id={our_user_id}&limit=100`
   - Maker quotes arrive in ~11–13ms when liquidity is present; 18/21 Dec 25 cash-out RFQs received 0 quotes and were cancelled.
4. **Accept winning quote (SELL YES into maker's `yes_bid_dollars`):**
   - `PUT /trade-api/v2/communications/rfqs/{rfq_id}/quotes/{quote_id}/accept`
   - Payload: `{"accepted_side": "yes"}` (opposite of buy RFQs which pass `"no"`!).
   - Returns **HTTP 204 No Content** (also accept 200/201).
   - **Observed latency:** `accepted_ts -> confirmed_ts` takes **~2.51s**; `confirmed_ts -> executed_ts` takes **~1.05s** (**~3.55s total**). Poll `/portfolio/fills` for up to ~8s after accept.
5. **Cancel open / leftover RFQ:**
   - `DELETE /trade-api/v2/communications/rfqs/{rfq_id}` (HTTP 200/204).
   - ALWAYS cancel on timeout, quote refusal, partial fill, or exception so no RFQ hangs open.

### Critical Kalshi Order/Fill Quirks (Observed on All 3 Fills)

- **Order record (`/portfolio/orders`):** `action: "sell"`, `side: "yes"`, `book_side: "ask"`, `outcome_side: "no"`, `type: "limit"`, `self_trade_prevention_type: "maker"`.
  - **WARNING:** `taker_fill_cost_dollars` is `C * no_price_dollars` (synthetic NO debit, e.g. `$652.005120` on `MZNGRATHN`), **NOT** cash-out proceeds! Always compute gross proceeds as `C * yes_price_dollars`.
- **Fill record (`/portfolio/fills`):** `action: "sell"`, `side: "no"`, `is_taker: true`, `count_fp`, `yes_price_dollars`, `no_price_dollars`, `fee_cost`.
  - **WARNING:** Do **not** filter cash-out fills by `side == "yes"`; filter by `action == "sell"` and exclude pre-existing `fill_id`s.

---

## 2. Exact Taker Fee Formula (0.000000 Max Residual)

When selling `C` YES contracts at `P_yes` (`0 < P_yes < 1`), Kalshi floors the net credit to `$0.0001` (centicent) — equivalently ceiling the synthetic NO debit `C * (1 - P_yes) + raw_fee` to `$0.0001`:

```python
raw_fee = 0.07 * C * P_yes * (1 - P_yes)
net_proceeds = floor_to_centicent(C * P_yes - raw_fee)   # quantize(Decimal("0.0001"), ROUND_FLOOR)
fee_dollars  = C * P_yes - net_proceeds
```

Note: `ceil_to_centicent(C * P_yes + raw_fee) - C * P_yes` is **wrong** for sells by up to `$0.00004` (`MZNGRATHN` & `PSPHSHSCH`). Model Researcher (`CoS-093B`) should import `estimate_cashout_fee` / `net_cashout_proceeds` directly from `scripts/cashout_combo.py`.

---

## 3. Public Python API (`scripts/cashout_combo.py`)

```python
from scripts.cashout_combo import (
    estimate_cashout_fee,   # (contracts: float, yes_bid: float) -> float
    net_cashout_proceeds,   # (contracts: float, yes_bid: float) -> tuple[gross, fee, net]
    evaluate_sell_quote,    # (quote, *, owned_contracts, min_yes_bid=None, min_net_proceeds=None, max_quote_age_s=20.0, now=None) -> SellQuoteEval
    cashout_combo,          # (market_ticker, *, contracts=None, min_yes_bid=None, min_net_proceeds=None, ..., dry_run=True, live=False) -> CashoutResult
    SellQuoteEval,
    CashoutResult,
)
```

### Fail-Closed & Safety Guarantees

1. **Fail-closed default:** `dry_run=True, live=False`. Zero writes occur unless **both** `live=True` AND `dry_run=False`.
2. **Idempotency lock (`state_path`, atomic temp-file + `os.replace`):** Keyed by `"{market_ticker}::{idempotency_key}"`. Transitions `pending -> executed | partial_fill | refused | cancelled | error`. Any retry with a key in `pending`, `executed`, or `partial_fill` immediately returns `decision="duplicate_blocked"` with **0 writes**.
3. **Position verification & cap:** Confirms `owned_contracts > 0` via `/portfolio/positions`; caps sell size to `floor_2dp(min(requested_contracts, owned_contracts))` so a naked short is impossible.
4. **Partial-fill & expiry handling:** Polls `/portfolio/fills` for new `action=="sell"` fills; if `remaining_contracts > 0.005`, returns `decision="partial_fill"`, reports exact `filled_contracts` and `remaining_contracts`, and calls `DELETE /communications/rfqs/{rfq_id}`. Any timeout, refusal, or exception also cancels the RFQ in `finally`.
5. **Structured audit log (`log_path` JSONL):** On `executed` or `partial_fill`, appends `{"event": "combo_cashout", "ts_pt": "...-08:00", "market_ticker": ..., "order_id": ..., "fills": [...], "gross_proceeds": ..., "fee_dollars": ..., "net_proceeds": ..., "balance_after": ...}`.

### `CashoutResult` Decisions

- `"dry_run_ready"` / `"dry_run_refuse"`: No writes sent.
- `"executed"`: Full fill verified via `/portfolio/fills`.
- `"partial_fill"`: Partial fill verified; leftover RFQ cancelled; caller may retry remaining contracts with a **new** `idempotency_key`.
- `"refused"` / `"cancelled"`: No passing quote (below `min_yes_bid`, below `min_net_proceeds`, stale quote, or timeout); RFQ cancelled.
- `"duplicate_blocked"`: Idempotency guard stopped duplicate sell (0 writes).
- `"error"`: RFQ creation failed or unexpected exception; open RFQ cancelled if created.

---

## 4. Zero-AI-Credit Monitor Usage Example (`CoS-093C`)

```python
from scripts.cashout_combo import cashout_combo, net_cashout_proceeds

# 1. Monitor decides trigger is met for ticker (from CoS-093B model rule):
res = cashout_combo(
    market_ticker="KXMVECROSSCATEGORY-S2026...",
    min_yes_bid=0.40,
    min_net_proceeds=100.00,
    idempotency_key="2026-12-26-trigger-v1",
    dry_run=False,
    live=True,           # flip to dry_run=True during paper/shadow runs
    poll_timeout_s=10.0,
    max_quote_age_s=20.0,
)
if res.executed:
    # Alert Main Grok Bot with res.filled_contracts, res.net_proceeds, res.balance_after
    ...
```


---

## 5. `probe_cashout_quote` — cash-out quote for the `CoS-093C` monitor

```python
from scripts.cashout_combo import probe_cashout_quote

q = probe_cashout_quote(
    ticker, contracts,
    *,
    allow_rfq_probe=False,        # strict read-only default
    client=None,                  # tests MUST pass a mock; None loads /tmp/kq.py (refused under pytest)
    poll_seconds=4.0,
    poll_interval=0.5,
    min_probe_interval_sec=15.0,  # per-ticker in-memory RFQ rate limit (opt-in path only)
    our_user_id=DEFAULT_USER_ID,
    now_fn=None, sleep_fn=None, monotonic_fn=None,
) -> dict
```

**Read-only default (`allow_rfq_probe=False`):** only `GET /trade-api/v2/markets/{ticker}`. Never POSTs an RFQ or calls any write endpoint. Reads `yes_bid_dollars` (legacy `yes_bid` cents fallback) and `yes_ask_dollars`. `spread = yes_ask - yes_bid` when both are > 0, else `None`. If `yes_bid > 0`, proceeds use the exact §2 `net_cashout_proceeds` formula and `available=True`. If `yes_bid <= 0` (usual for custom `KXMVECROSSCATEGORY-*` combos), `available=False` with zero proceeds. `source="market_book"`, `rfq_available=False`, `n_quotes=0`, `rfq_canceled=None`.

**Opt-in quote-only RFQ (`allow_rfq_probe=True`):** per-ticker rate limit (`min_probe_interval_sec`, default 15s); a call inside the window returns `available=False, reason="rate_limited"` with 0 writes. Otherwise `POST /communications/rfqs` with `{"market_ticker", "contracts_fp": "<C:.2f>", "rest_remainder": False}`, then polls `GET /communications/quotes?rfq_id=...&rfq_creator_user_id=...` until a valid open quote arrives or `poll_seconds` elapse. The RFQ is **always** cancelled with `DELETE /communications/rfqs/{rfq_id}` in a `finally` block, including when polling raises. **`/accept` is never called.** Valid quotes are `status` open (or absent), matching `rfq_id`, and `0 < yes_bid < 1`; the highest `yes_bid_dollars` wins. `source="rfq_probe"`, `rfq_available=(n_quotes > 0)`, `rfq_canceled` is the DELETE outcome.

**Return shape (always a dict, never `None`):**

| Field | Type | Notes |
|---|---|---|
| `available` | bool | True when an executable bid was found |
| `ticker` | str | |
| `contracts` | float | contracts the quote is for (RFQ path: min of requested and quoted size, floored to 0.01) |
| `bid_price` | float | best YES bid, $/contract; 0.0 if unavailable |
| `ask_price` | float \| None | market YES ask (book path) |
| `gross_proceeds_usd`, `fee_usd`, `net_proceeds_usd` | float | exact §2 fee math; 0.0 if unavailable |
| `quoted_at` | str | ISO-8601 Pacific, `-08:00` in PST |
| `spread` | float \| None | book path only |
| `depth_contracts` | float \| None | `yes_bid_size_fp` (book) or quoted contracts (RFQ) when reported |
| `source` | str | `"market_book"` or `"rfq_probe"` |
| `rfq_available` | bool | |
| `n_quotes` | int | valid open RFQ quotes |
| `rfq_id` | str \| None | set when an RFQ was created |
| `rfq_canceled` | bool \| None | None on the read-only path |
| `quote_id` | str \| None | winning RFQ quote |
| `reason` | str \| None | e.g. `no_market_bid`, `no_quotes`, `rate_limited`, `exception:...` |
| `writes` | list[str] | write calls this probe made (always empty when read-only) |

Bridge mapping (`cos093a_bridge.py` / `CashoutQuote`): build `CashoutQuote` from these keys directly; treat `available=False` as no quote (`None`) so the monitor skips the ticket. Live Tracker keeps `allow_rfq_probe=False` until live RFQ probing is greenlit.

