#!/usr/bin/env python3
"""Idempotent Kalshi combo sell / cash-out execution helper (CoS-093A).

Empirically verified against Dec 25, 2026 live Kalshi cash-out fills:
- KXMVECROSSCATEGORY-S2026RQD2NTSH63EXVLES-MZNGRATHN (1044.88 @ $0.3760, fee $17.160780, net $375.7141)
- KXMVECROSSCATEGORY-S2026ZG2QD5MOPV5JGTL6-E2I2NMAUR ( 247.52 @ $0.4200, fee $ 4.220800, net $ 99.7376)
- KXMVECROSSCATEGORY-S2026UEQJPZ5L7HPP5Y6O-PSPHSHSCH ( 166.66 @ $0.4630, fee $ 2.900580, net $ 74.2630)

Mechanism:
  1. Verify owned YES position via GET /trade-api/v2/portfolio/positions.
  2. Create sell RFQ via POST /trade-api/v2/communications/rfqs with
     {"market_ticker": ..., "contracts_fp": "<C:.2f>", "rest_remainder": False}.
  3. Poll GET /trade-api/v2/communications/quotes?rfq_id=...&rfq_creator_user_id=...
  4. Select highest yes_bid_dollars passing min_yes_bid, min_net_proceeds, and max_quote_age_s.
  5. Accept via PUT /trade-api/v2/communications/rfqs/{rfq_id}/quotes/{quote_id}/accept
     with {"accepted_side": "yes"} (HTTP 204/200/201).
  6. Poll GET /trade-api/v2/portfolio/fills & /orders to verify actual executed fills
     (accept -> confirm -> execute takes ~3.5s on Kalshi).
  7. Always DELETE /trade-api/v2/communications/rfqs/{rfq_id} on timeout, refusal,
     partial fill, or error so no RFQ ever hangs open.

Fail-closed by default: dry_run=True and live=False. No Kalshi write is ever
sent unless BOTH live=True AND dry_run=False.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence
from zoneinfo import ZoneInfo

TRADE = "/trade-api/v2"
DEFAULT_USER_ID = "<redacted>"
DEFAULT_STATE_PATH = Path("research/execution/cashout_idempotency_state.json")
DEFAULT_LOG_PATH = Path("research/execution/cashout_audit.jsonl")
TAKER_FEE_RATE = Decimal("0.07")
CENTICENT = Decimal("0.0001")
MICRO = Decimal("0.000001")
PT_TZ = ZoneInfo("America/Los_Angeles")


class CashoutError(RuntimeError):
    """Raised when cashout_combo is misconfigured (e.g. missing client in live mode)."""


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _floor_contracts_2dp(contracts: float) -> float:
    d = Decimal(str(contracts))
    if d <= 0:
        return 0.0
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_FLOOR))


def estimate_cashout_fee(contracts: float, yes_bid: float) -> float:
    """Exact Kalshi combo sell taker fee (0.000000 residual across all 3 Dec 25 cash-outs).

    Kalshi credits net_proceeds = floor_to_centicent(C * P_yes - 0.07 * C * P_yes * (1 - P_yes))
    (equivalently debiting the synthetic NO leg ceil_to_centicent(C * P_no + raw)), so:
        fee = C * P_yes - floor_to_centicent(C * P_yes - 0.07 * C * P_yes * (1 - P_yes))
    """
    _, fee, _ = net_cashout_proceeds(contracts, yes_bid)
    return fee


def net_cashout_proceeds(contracts: float, yes_bid: float) -> tuple[float, float, float]:
    """Return exact (gross_proceeds, fee_dollars, net_proceeds) for selling YES contracts at yes_bid."""
    c_f = _to_float(contracts)
    p_f = _to_float(yes_bid)
    if c_f is None or p_f is None or c_f <= 0.0 or p_f <= 0.0:
        return (0.0, 0.0, 0.0)
    if p_f >= 1.0:
        gross_d = (Decimal(str(c_f)) * Decimal(str(p_f))).quantize(MICRO, rounding=ROUND_HALF_UP)
        g = float(gross_d)
        return (g, 0.0, g)

    c = Decimal(str(c_f))
    p = Decimal(str(p_f))
    q = Decimal("1") - p
    gross_d = c * p
    raw_fee_d = TAKER_FEE_RATE * c * p * q
    net_d = (gross_d - raw_fee_d).quantize(CENTICENT, rounding=ROUND_FLOOR)
    if net_d < Decimal("0"):
        net_d = Decimal("0.0000")
    fee_d = (gross_d - net_d).quantize(MICRO, rounding=ROUND_HALF_UP)
    return (
        float(gross_d.quantize(MICRO, rounding=ROUND_HALF_UP)),
        float(fee_d),
        float(net_d),
    )


def _parse_ts(val: Any) -> Optional[datetime]:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo is not None else val.replace(tzinfo=timezone.utc)
    if isinstance(val, (int, float)):
        return datetime.fromtimestamp(float(val), tz=timezone.utc)
    s = str(val).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _quote_yes_bid(quote: Mapping[str, Any]) -> Optional[float]:
    for key in ("yes_bid_dollars", "yes_bid"):
        v = _to_float(quote.get(key))
        if v is not None:
            # Handle legacy integer-cent field if > 1.0
            if key == "yes_bid" and v > 1.0:
                v = v / 100.0
            return v
    return None


def _quote_contracts(quote: Mapping[str, Any]) -> Optional[float]:
    for key in ("contracts_fp", "yes_contracts_fp", "contracts", "yes_contracts"):
        v = _to_float(quote.get(key))
        if v is not None and v > 0:
            return v
    return None


@dataclass
class SellQuoteEval:
    allowed: bool
    reasons: list[str] = field(default_factory=list)
    quote_id: Optional[str] = None
    rfq_id: Optional[str] = None
    yes_bid: Optional[float] = None
    contracts: float = 0.0
    gross_proceeds: Optional[float] = None
    fee_dollars: Optional[float] = None
    net_proceeds: Optional[float] = None
    quote_age_s: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reasons": list(self.reasons),
            "quote_id": self.quote_id,
            "rfq_id": self.rfq_id,
            "yes_bid": self.yes_bid,
            "contracts": self.contracts,
            "gross_proceeds": self.gross_proceeds,
            "fee_dollars": self.fee_dollars,
            "net_proceeds": self.net_proceeds,
            "quote_age_s": self.quote_age_s,
        }


def evaluate_sell_quote(
    quote: Mapping[str, Any],
    *,
    owned_contracts: float,
    min_yes_bid: Optional[float] = None,
    min_net_proceeds: Optional[float] = None,
    max_quote_age_s: float = 20.0,
    now: Optional[datetime] = None,
    our_rfq_id: Optional[str] = None,
    self_creator_prefix: Optional[str] = None,
) -> SellQuoteEval:
    """Evaluate a single maker RFQ quote for selling our YES combo position."""
    reasons: list[str] = []
    qid = quote.get("id") or quote.get("quote_id")
    rid = quote.get("rfq_id")
    owned = _floor_contracts_2dp(owned_contracts)
    if owned <= 0:
        reasons.append("no_owned_position")

    status = str(quote.get("status") or "open").lower()
    if status != "open":
        reasons.append(f"quote_not_open:{status}")

    if our_rfq_id is not None and rid is not None and str(rid) != str(our_rfq_id):
        reasons.append("rfq_id_mismatch")

    creator = str(quote.get("creator_user_id") or quote.get("creator_id") or "")
    if self_creator_prefix and creator and creator.startswith(self_creator_prefix):
        reasons.append("self_maker_quote")

    yes_bid = _quote_yes_bid(quote)
    if yes_bid is None or yes_bid <= 0.0 or yes_bid >= 1.0:
        reasons.append("invalid_yes_bid")

    now_dt = _parse_ts(now) if now is not None else datetime.now(timezone.utc)
    q_ts = _parse_ts(quote.get("updated_ts") or quote.get("created_ts"))
    quote_age_s: Optional[float] = None
    if q_ts is None:
        reasons.append("missing_quote_ts")
    else:
        quote_age_s = round((now_dt - q_ts).total_seconds(), 4)
        if quote_age_s > float(max_quote_age_s) + 1e-9:
            reasons.append("quote_stale")
        elif quote_age_s < -5.0:
            reasons.append("quote_future_ts")

    q_c = _quote_contracts(quote)
    eff_contracts = min(owned, _floor_contracts_2dp(q_c)) if (q_c is not None and owned > 0) else owned

    gross: Optional[float] = None
    fee: Optional[float] = None
    net: Optional[float] = None
    if eff_contracts > 0 and yes_bid is not None and 0.0 < yes_bid < 1.0:
        gross, fee, net = net_cashout_proceeds(eff_contracts, yes_bid)
        if min_yes_bid is not None and yes_bid < float(min_yes_bid) - 1e-12:
            reasons.append("yes_bid_below_min")
        if min_net_proceeds is not None and net < float(min_net_proceeds) - 1e-12:
            reasons.append("net_proceeds_below_min")

    return SellQuoteEval(
        allowed=(len(reasons) == 0),
        reasons=reasons,
        quote_id=str(qid) if qid is not None else None,
        rfq_id=str(rid) if rid is not None else None,
        yes_bid=yes_bid,
        contracts=eff_contracts,
        gross_proceeds=gross,
        fee_dollars=fee,
        net_proceeds=net,
        quote_age_s=quote_age_s,
    )


@dataclass
class CashoutResult:
    market_ticker: str
    decision: str
    executed: bool = False
    dry_run: bool = True
    idempotency_key: Optional[str] = None
    owned_contracts: float = 0.0
    requested_contracts: float = 0.0
    filled_contracts: float = 0.0
    remaining_contracts: float = 0.0
    yes_bid: Optional[float] = None
    gross_proceeds: float = 0.0
    fee_dollars: float = 0.0
    net_proceeds: float = 0.0
    balance_after: Optional[float] = None
    order_id: Optional[str] = None
    rfq_id: Optional[str] = None
    quote_id: Optional[str] = None
    fills: list[dict[str, Any]] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)
    # Live leg-ask snapshot at cash-out time (BP-91 / H26 sell-over-fair scoring)
    live_leg_asks_ts_pt: Optional[str] = None
    live_legs: list[dict[str, Any]] = field(default_factory=list)
    live_leg_asks_complete: bool = False
    live_fair_yes_ask: Optional[float] = None
    live_fair_yes_bid: Optional[float] = None
    sell_over_fair: Optional[float] = None
    live_leg_asks_error: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "market_ticker": self.market_ticker,
            "decision": self.decision,
            "executed": self.executed,
            "dry_run": self.dry_run,
            "idempotency_key": self.idempotency_key,
            "owned_contracts": self.owned_contracts,
            "requested_contracts": self.requested_contracts,
            "filled_contracts": self.filled_contracts,
            "remaining_contracts": self.remaining_contracts,
            "yes_bid": self.yes_bid,
            "gross_proceeds": self.gross_proceeds,
            "fee_dollars": self.fee_dollars,
            "net_proceeds": self.net_proceeds,
            "balance_after": self.balance_after,
            "order_id": self.order_id,
            "rfq_id": self.rfq_id,
            "quote_id": self.quote_id,
            "fills": list(self.fills),
            "reasons": list(self.reasons),
            "notes": list(self.notes),
            "writes": list(self.writes),
            "live_leg_asks_ts_pt": self.live_leg_asks_ts_pt,
            "live_legs": list(self.live_legs),
            "live_leg_asks_complete": self.live_leg_asks_complete,
            "live_fair_yes_ask": self.live_fair_yes_ask,
            "live_fair_yes_bid": self.live_fair_yes_bid,
            "sell_over_fair": self.sell_over_fair,
            "live_leg_asks_error": self.live_leg_asks_error,
        }


def _load_kq() -> Any:
    if "pytest" in sys.modules:
        raise CashoutError("tests must pass a mock client; refused to load /tmp/kq.py")
    spec = importlib.util.spec_from_file_location("kq", "/tmp/kq.py")
    if spec is None or spec.loader is None:
        raise CashoutError("could not load /tmp/kq.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _client_req(client: Any, method: str, path: str, body: Any = None) -> tuple[int, Any]:
    if client is None:
        raise CashoutError("a Kalshi client is required")
    fn = client.req if hasattr(client, "req") else client
    return fn(method, path, body)


def _now_pt_iso(now_dt: Optional[datetime] = None) -> str:
    dt = now_dt if now_dt is not None else datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(PT_TZ).isoformat(timespec="seconds")


def _load_state(state_path: Path) -> dict[str, Any]:
    if not state_path.exists():
        return {}
    try:
        raw = state_path.read_text(encoding="utf-8").strip()
        if not raw:
            return {}
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_state_atomic(state_path: Path, state: Mapping[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".cashout_state_", suffix=".tmp", dir=str(state_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            json.dump(dict(state), fp, indent=2, sort_keys=True)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp_name, state_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _append_audit_log(log_path: Path, row: Mapping[str, Any]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(dict(row), sort_keys=True) + "\n")
        fp.flush()


def _fetch_owned_yes_contracts(client: Any, market_ticker: str) -> tuple[float, int]:
    status, body = _client_req(client, "GET", f"{TRADE}/portfolio/positions?ticker={market_ticker}&limit=100")
    if status != 200 or not isinstance(body, Mapping):
        return (0.0, status)
    positions = body.get("market_positions") or body.get("positions") or []
    total = 0.0
    for pos in positions:
        if not isinstance(pos, Mapping):
            continue
        t = pos.get("ticker") or pos.get("market_ticker")
        if t != market_ticker:
            continue
        val = _to_float(pos.get("position_fp"))
        if val is None:
            val = _to_float(pos.get("position"))
        if val is not None and val > 0:
            total += val
    return (_floor_contracts_2dp(total), status)


def _fetch_sell_fills(client: Any, market_ticker: str) -> list[dict[str, Any]]:
    status, body = _client_req(client, "GET", f"{TRADE}/portfolio/fills?ticker={market_ticker}&limit=50")
    if status != 200 or not isinstance(body, Mapping):
        return []
    fills = body.get("fills") or []
    out: list[dict[str, Any]] = []
    for fl in fills:
        if isinstance(fl, Mapping) and str(fl.get("action") or "").lower() == "sell":
            out.append(dict(fl))
    return out


def _fetch_sell_orders(client: Any, market_ticker: str) -> list[dict[str, Any]]:
    status, body = _client_req(client, "GET", f"{TRADE}/portfolio/orders?ticker={market_ticker}&limit=20")
    if status != 200 or not isinstance(body, Mapping):
        return []
    orders = body.get("orders") or []
    out: list[dict[str, Any]] = []
    for o in orders:
        if isinstance(o, Mapping) and str(o.get("action") or "").lower() == "sell":
            out.append(dict(o))
    return out


def _fetch_balance_dollars(client: Any) -> Optional[float]:
    status, body = _client_req(client, "GET", f"{TRADE}/portfolio/balance")
    if status != 200 or not isinstance(body, Mapping):
        return None
    bd = _to_float(body.get("balance_dollars"))
    if bd is not None:
        return bd
    b = _to_float(body.get("balance"))
    return round(b / 100.0, 4) if b is not None else None


def _cancel_rfq(client: Any, rfq_id: str, writes: list[str], notes: list[str]) -> bool:
    try:
        st, _ = _client_req(client, "DELETE", f"{TRADE}/communications/rfqs/{rfq_id}")
        writes.append(f"DELETE rfq {st}")
        notes.append(f"cancelled rfq {rfq_id} status={st}")
        return st in (200, 204, 404)
    except Exception as exc:
        writes.append("DELETE rfq error")
        notes.append(f"cancel rfq {rfq_id} error: {exc}")
        return False


def _apply_leg_snapshot(res: "CashoutResult", snap: Mapping[str, Any], yes_bid: Any) -> None:
    try:
        f = _leg_snapshot_fields(snap, yes_bid)
        res.live_leg_asks_ts_pt = f["live_leg_asks_ts_pt"]
        res.live_legs = f["live_legs"]
        res.live_leg_asks_complete = f["live_leg_asks_complete"]
        res.live_fair_yes_ask = f["live_fair_yes_ask"]
        res.live_fair_yes_bid = f["live_fair_yes_bid"]
        res.sell_over_fair = f["sell_over_fair"]
        res.live_leg_asks_error = f.get("live_leg_asks_error")
    except Exception as exc:
        res.notes.append(f"leg_asks_snapshot_apply_error:{type(exc).__name__}")


def _result_leg_fields(res: "CashoutResult") -> dict[str, Any]:
    out: dict[str, Any] = {
        "live_leg_asks_ts_pt": res.live_leg_asks_ts_pt,
        "live_legs": list(res.live_legs),
        "live_leg_asks_complete": res.live_leg_asks_complete,
        "live_fair_yes_ask": res.live_fair_yes_ask,
        "live_fair_yes_bid": res.live_fair_yes_bid,
        "sell_over_fair": res.sell_over_fair,
    }
    if res.live_leg_asks_error:
        out["live_leg_asks_error"] = res.live_leg_asks_error
    return out


def cashout_combo(
    market_ticker: str,
    *,
    contracts: Optional[float] = None,
    min_yes_bid: Optional[float] = None,
    min_net_proceeds: Optional[float] = None,
    client: Any = None,
    our_user_id: str = DEFAULT_USER_ID,
    idempotency_key: Optional[str] = None,
    state_path: Optional[str | Path] = DEFAULT_STATE_PATH,
    log_path: Optional[str | Path] = DEFAULT_LOG_PATH,
    dry_run: bool = True,
    live: bool = False,
    poll_timeout_s: float = 10.0,
    poll_interval_s: float = 1.0,
    max_quote_age_s: float = 20.0,
    fill_poll_timeout_s: float = 8.0,
    fill_poll_interval_s: float = 0.5,
    now_fn: Optional[Callable[[], datetime]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> CashoutResult:
    """Sell (cash out) an owned Kalshi combo YES position via RFQ with strict safety & idempotency.

    Fail-closed: writes ONLY occur when live=True AND dry_run=False.
    """
    is_live = bool(live) and (not bool(dry_run))
    effective_dry_run = not is_live
    _now = now_fn or (lambda: datetime.now(timezone.utc))
    _sleep = sleep_fn or time.sleep

    res = CashoutResult(
        market_ticker=market_ticker,
        decision="dry_run_refuse" if effective_dry_run else "refused",
        executed=False,
        dry_run=effective_dry_run,
        idempotency_key=idempotency_key,
    )

    if not market_ticker or not str(market_ticker).strip():
        res.reasons.append("missing_market_ticker")
        return res

    # 1. Idempotency guard (checked BEFORE any Kalshi call or write)
    s_path = Path(state_path) if state_path is not None else None
    idem_compound: Optional[str] = None
    if idempotency_key is not None and s_path is not None:
        idem_compound = f"{market_ticker}::{idempotency_key}"
        state = _load_state(s_path)
        prev = state.get(idem_compound)
        if isinstance(prev, Mapping) and prev.get("status") in ("pending", "executed", "partial_fill"):
            res.decision = "duplicate_blocked"
            res.reasons.append("duplicate_idempotency_key")
            res.notes.append(f"blocked duplicate key status={prev.get('status')} rfq_id={prev.get('rfq_id')}")
            return res

    if client is None:
        client = _load_kq()

    # 2. Live position verification (read-only GET)
    owned, pos_status = _fetch_owned_yes_contracts(client, market_ticker)
    res.owned_contracts = owned
    if pos_status != 200:
        res.reasons.append(f"positions_fetch_failed:{pos_status}")
        return res
    if owned <= 0.0:
        res.reasons.append("no_owned_position")
        return res

    if contracts is not None:
        req_c = _floor_contracts_2dp(float(contracts))
        if req_c <= 0.0:
            res.reasons.append("invalid_requested_contracts")
            return res
        if req_c > owned:
            res.notes.append(f"capped requested_contracts {req_c:.2f} -> owned {owned:.2f}")
            req_c = owned
    else:
        req_c = owned
    res.requested_contracts = req_c
    res.remaining_contracts = req_c

    if effective_dry_run:
        # Read-only leg snapshot (GET only); never blocks the dry run.
        _apply_leg_snapshot(res, _safe_snapshot(client, market_ticker, _now), None)
        res.decision = "dry_run_ready"
        res.notes.append(
            f"dry_run: verified owned={owned:.2f}, would create sell RFQ for {req_c:.2f} contracts "
            f"(min_yes_bid={min_yes_bid}, min_net_proceeds={min_net_proceeds}); 0 writes sent"
        )
        return res

    # 3. Record pending idempotency lock atomically before first write
    eff_key = idempotency_key or f"auto-{uuid.uuid4().hex[:12]}"
    res.idempotency_key = eff_key
    if s_path is not None:
        idem_compound = f"{market_ticker}::{eff_key}"
        state = _load_state(s_path)
        state[idem_compound] = {
            "status": "pending",
            "market_ticker": market_ticker,
            "requested_contracts": req_c,
            "updated_ts_pt": _now_pt_iso(_now()),
        }
        _save_state_atomic(s_path, state)

    def _update_state(status_str: str, **extra: Any) -> None:
        if s_path is None or idem_compound is None:
            return
        st_map = _load_state(s_path)
        entry = dict(st_map.get(idem_compound) or {})
        entry.update({
            "status": status_str,
            "market_ticker": market_ticker,
            "rfq_id": res.rfq_id,
            "quote_id": res.quote_id,
            "order_id": res.order_id,
            "filled_contracts": res.filled_contracts,
            "remaining_contracts": res.remaining_contracts,
            "net_proceeds": res.net_proceeds,
            "updated_ts_pt": _now_pt_iso(_now()),
        })
        entry.update(extra)
        st_map[idem_compound] = entry
        _save_state_atomic(s_path, st_map)

    # Snapshot pre-existing sell fill IDs so we only attribute fills from this cash-out
    prior_fill_ids = {
        str(fl.get("fill_id") or fl.get("trade_id") or "")
        for fl in _fetch_sell_fills(client, market_ticker)
    }

    rfq_id: Optional[str] = None
    rfq_open = False
    try:
        # 4. Create sell RFQ (verified payload: contracts_fp + rest_remainder=False)
        st_rfq, body_rfq = _client_req(
            client,
            "POST",
            f"{TRADE}/communications/rfqs",
            {
                "market_ticker": market_ticker,
                "contracts_fp": f"{req_c:.2f}",
                "rest_remainder": False,
            },
        )
        res.writes.append(f"POST rfq {st_rfq}")
        if st_rfq not in (200, 201) or not isinstance(body_rfq, Mapping) or not body_rfq.get("id"):
            res.decision = "error"
            res.reasons.append(f"rfq_create_failed:{st_rfq}")
            _update_state("error", reasons=res.reasons)
            return res

        rfq_id = str(body_rfq["id"])
        rfq_open = True
        res.rfq_id = rfq_id
        _update_state("pending")

        # 5. Poll quotes until a passing quote is found or poll_timeout_s elapses
        start_dt = _now()
        deadline = start_dt + timedelta(seconds=max(0.0, float(poll_timeout_s)))
        chosen_quote: Optional[Mapping[str, Any]] = None
        chosen_eval: Optional[SellQuoteEval] = None
        last_fail_reasons: list[str] = []
        self_prefix = our_user_id[:8] if our_user_id else None

        while True:
            now_dt = _now()
            q_path = f"{TRADE}/communications/quotes?rfq_id={rfq_id}&limit=100"
            if our_user_id:
                q_path += f"&rfq_creator_user_id={our_user_id}"
            st_q, body_q = _client_req(client, "GET", q_path)
            raw_quotes = (body_q or {}).get("quotes") if (st_q == 200 and isinstance(body_q, Mapping)) else []
            passing: list[tuple[SellQuoteEval, Mapping[str, Any]]] = []
            for q in (raw_quotes or []):
                if not isinstance(q, Mapping):
                    continue
                ev = evaluate_sell_quote(
                    q,
                    owned_contracts=req_c,
                    min_yes_bid=min_yes_bid,
                    min_net_proceeds=min_net_proceeds,
                    max_quote_age_s=max_quote_age_s,
                    now=now_dt,
                    our_rfq_id=rfq_id,
                    self_creator_prefix=self_prefix,
                )
                if ev.allowed and ev.yes_bid is not None:
                    passing.append((ev, q))
                elif ev.reasons:
                    last_fail_reasons = ev.reasons

            if passing:
                passing.sort(key=lambda item: (item[0].yes_bid or 0.0, item[0].net_proceeds or 0.0), reverse=True)
                chosen_eval, chosen_quote = passing[0]
                break

            if now_dt >= deadline:
                break
            _sleep(max(0.0, float(poll_interval_s)))

        if chosen_quote is None or chosen_eval is None or not chosen_eval.quote_id:
            res.decision = "cancelled" if not last_fail_reasons else "refused"
            res.reasons.extend(last_fail_reasons or ["no_quotes_timeout"])
            _cancel_rfq(client, rfq_id, res.writes, res.notes)
            rfq_open = False
            _update_state(res.decision, reasons=res.reasons)
            return res

        # 6. Accept winning quote with accepted_side="yes" (selling YES into maker's yes_bid)
        qid = chosen_eval.quote_id
        res.quote_id = qid
        res.yes_bid = chosen_eval.yes_bid
        # Live leg asks at cash-out time (read-only, best-effort) for H26 sell/fair scoring.
        leg_snap = _safe_snapshot(client, market_ticker, _now)
        _apply_leg_snapshot(res, leg_snap, res.yes_bid)
        accept_path = f"{TRADE}/communications/rfqs/{rfq_id}/quotes/{qid}/accept"
        st_acc, _ = _client_req(client, "PUT", accept_path, {"accepted_side": "yes"})
        res.writes.append(f"PUT accept {st_acc}")
        if st_acc not in (200, 201, 204):
            res.decision = "refused"
            res.reasons.append(f"accept_failed:{st_acc}")
            _cancel_rfq(client, rfq_id, res.writes, res.notes)
            rfq_open = False
            _update_state("refused", reasons=res.reasons)
            return res

        # 7. Verify actual executed fills (real Kalshi accept->confirm->execute takes ~3.5s)
        fill_deadline = _now() + timedelta(seconds=max(0.0, float(fill_poll_timeout_s)))
        matched_fills: list[dict[str, Any]] = []
        while True:
            all_sell_fills = _fetch_sell_fills(client, market_ticker)
            matched_fills = [
                fl for fl in all_sell_fills
                if str(fl.get("fill_id") or fl.get("trade_id") or "") not in prior_fill_ids
            ]
            filled_so_far = sum(_to_float(fl.get("count_fp")) or _to_float(fl.get("count")) or 0.0 for fl in matched_fills)
            if filled_so_far >= req_c - 0.005:
                break
            if _now() >= fill_deadline:
                break
            _sleep(max(0.0, float(fill_poll_interval_s)))

        if matched_fills:
            filled_c = 0.0
            gross_total = 0.0
            fee_total = 0.0
            order_id: Optional[str] = None
            for fl in matched_fills:
                c_fl = _to_float(fl.get("count_fp")) or _to_float(fl.get("count")) or 0.0
                p_fl = _to_float(fl.get("yes_price_dollars"))
                if p_fl is None:
                    no_p = _to_float(fl.get("no_price_dollars"))
                    p_fl = (1.0 - no_p) if no_p is not None else (chosen_eval.yes_bid or 0.0)
                f_fl = _to_float(fl.get("fee_cost"))
                if f_fl is None:
                    _, f_fl, _ = net_cashout_proceeds(c_fl, p_fl)
                filled_c += c_fl
                gross_total += c_fl * p_fl
                fee_total += f_fl
                if order_id is None and fl.get("order_id"):
                    order_id = str(fl["order_id"])

            res.fills = matched_fills
            res.order_id = order_id
            res.filled_contracts = round(filled_c, 2)
            res.remaining_contracts = max(0.0, round(req_c - res.filled_contracts, 2))
            res.gross_proceeds = round(gross_total, 6)
            res.fee_dollars = round(fee_total, 6)
            res.net_proceeds = round(gross_total - fee_total, 6)
            res.executed = True

            if res.remaining_contracts > 0.005:
                res.decision = "partial_fill"
                res.notes.append(
                    f"partial fill: filled={res.filled_contracts:.2f}, remaining={res.remaining_contracts:.2f}; cancelling leftover RFQ"
                )
                _cancel_rfq(client, rfq_id, res.writes, res.notes)
                rfq_open = False
            else:
                res.decision = "executed"
                rfq_open = False

            # Also check orders if order_id missing
            if res.order_id is None:
                sell_orders = _fetch_sell_orders(client, market_ticker)
                if sell_orders and sell_orders[0].get("order_id"):
                    res.order_id = str(sell_orders[0]["order_id"])

            res.balance_after = _fetch_balance_dollars(client)
            _update_state(res.decision)

            if log_path is not None:
                _append_audit_log(
                    Path(log_path),
                    {
                        "event": "combo_cashout",
                        "ts_pt": _now_pt_iso(_now()),
                        "market_ticker": market_ticker,
                        "decision": res.decision,
                        "idempotency_key": res.idempotency_key,
                        "rfq_id": res.rfq_id,
                        "quote_id": res.quote_id,
                        "order_id": res.order_id,
                        "owned_contracts": res.owned_contracts,
                        "requested_contracts": res.requested_contracts,
                        "filled_contracts": res.filled_contracts,
                        "remaining_contracts": res.remaining_contracts,
                        "yes_bid": res.yes_bid,
                        "gross_proceeds": res.gross_proceeds,
                        "fee_dollars": res.fee_dollars,
                        "net_proceeds": res.net_proceeds,
                        "balance_after": res.balance_after,
                        "fills": res.fills,
                        **_result_leg_fields(res),
                    },
                )
        else:
            res.decision = "cancelled"
            res.reasons.append("accept_no_fill_confirmed")
            _cancel_rfq(client, rfq_id, res.writes, res.notes)
            rfq_open = False
            _update_state("cancelled", reasons=res.reasons)
        return res
    except Exception as exc:
        res.decision = "error"
        res.reasons.append(f"exception:{type(exc).__name__}")
        res.notes.append(str(exc))
        if rfq_open and rfq_id:
            _cancel_rfq(client, rfq_id, res.writes, res.notes)
            rfq_open = False
        _update_state("error", reasons=res.reasons)
        return res
    finally:
        if rfq_open and rfq_id:
            _cancel_rfq(client, rfq_id, res.writes, res.notes)



# ---------------------------------------------------------------------------------------------
# Read-only cash-out quote probe (CoS-093A -> CoS-093C Live Tracker bridge)
# ---------------------------------------------------------------------------------------------

# Per-ticker monotonic timestamp of the last opt-in RFQ probe (in-memory rate limit).
_PROBE_LAST_RFQ_MONO: dict[str, float] = {}



# ---------------------------------------------------------------------------------------------
# Live leg-ask snapshot at cash-out time (BP-91: lets H26 score sell/fair >= 0.97 cleanly)
# ---------------------------------------------------------------------------------------------

LEG_ASK_CHUNK = 50
_SETTLED_STATUSES = ("settled", "finalized", "determined")


def _leg_side_norm(side: Any) -> str:
    s = str(side or "yes").strip().lower()
    return "no" if s == "no" else "yes"


def _market_from_body(body: Any) -> Optional[Mapping[str, Any]]:
    if not isinstance(body, Mapping):
        return None
    m = body.get("market")
    if isinstance(m, Mapping):
        return m
    return body


def _leg_settled_result(market: Mapping[str, Any]) -> Optional[str]:
    """Return 'yes'/'no' if the leg market has a settled outcome, else None."""
    result = str(market.get("result") or "").strip().lower()
    if result in ("yes", "no"):
        return result
    return None


def _fetch_leg_markets(
    client: Any, tickers: Sequence[str], errors: list[str]
) -> dict[str, Mapping[str, Any]]:
    """Read-only fetch of leg markets: batched ?tickers= (chunks of 50), falling back to single GETs."""
    from urllib.parse import quote

    found: dict[str, Mapping[str, Any]] = {}
    uniq = list(dict.fromkeys(t for t in tickers if t))
    for i in range(0, len(uniq), LEG_ASK_CHUNK):
        chunk = uniq[i:i + LEG_ASK_CHUNK]
        batch_ok = False
        try:
            q = ",".join(quote(t, safe="") for t in chunk)
            st, body = _client_req(
                client, "GET", f"{TRADE}/markets?tickers={q}&limit={max(len(chunk), 1)}"
            )
            if st == 200 and isinstance(body, Mapping) and isinstance(body.get("markets"), list):
                batch_ok = True
                for m in body["markets"]:
                    if isinstance(m, Mapping) and m.get("ticker"):
                        found[str(m["ticker"])] = m
            else:
                errors.append(f"batch_markets_failed:{st}")
        except Exception as exc:
            errors.append(f"batch_markets_error:{type(exc).__name__}")
        missing = [t for t in chunk if t not in found]
        if not missing:
            continue
        if batch_ok and len(missing) == len(chunk) and len(chunk) > 1:
            # Batch answered but matched nothing: fall through to individual lookups.
            pass
        for t in missing:
            try:
                st, body = _client_req(client, "GET", f"{TRADE}/markets/{quote(t, safe='')}")
            except Exception as exc:
                errors.append(f"leg_fetch_error:{t}:{type(exc).__name__}")
                continue
            m = _market_from_body(body) if st == 200 else None
            if isinstance(m, Mapping):
                if m:
                    found[t] = m
                    continue
            errors.append(f"leg_fetch_failed:{t}:{st}")
    return found


def _build_leg_row(ticker: str, side: str, market: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    row: dict[str, Any] = {
        "ticker": ticker,
        "side": side,
        "status": None,
        "result": None,
        "yes_bid": None,
        "yes_ask": None,
        "no_bid": None,
        "no_ask": None,
        "side_bid": None,
        "side_ask": None,
        "leg_p_ask": None,
        "leg_p_bid": None,
        "settled": False,
    }
    if not isinstance(market, Mapping):
        row["error"] = "leg_market_unavailable"
        return row
    yes_bid = _market_price(market, "yes_bid_dollars", "yes_bid")
    yes_ask = _market_price(market, "yes_ask_dollars", "yes_ask")
    no_bid = _market_price(market, "no_bid_dollars", "no_bid")
    no_ask = _market_price(market, "no_ask_dollars", "no_ask")
    # Binary complement fallback when only one side of the book is quoted.
    if no_ask is None and yes_bid is not None:
        no_ask = round(1.0 - yes_bid, 6)
    if no_bid is None and yes_ask is not None:
        no_bid = round(1.0 - yes_ask, 6)
    if yes_ask is None and no_bid is not None:
        yes_ask = round(1.0 - no_bid, 6)
    if yes_bid is None and no_ask is not None:
        yes_bid = round(1.0 - no_ask, 6)
    if side == "no":
        side_bid, side_ask = no_bid, no_ask
    else:
        side_bid, side_ask = yes_bid, yes_ask
    status = market.get("status")
    result_raw = market.get("result")
    settled_res = _leg_settled_result(market)
    row.update({
        "status": status,
        "result": result_raw if result_raw not in ("",) else None,
        "yes_bid": yes_bid,
        "yes_ask": yes_ask,
        "no_bid": no_bid,
        "no_ask": no_ask,
        "side_bid": side_bid,
        "side_ask": side_ask,
    })
    if settled_res is not None:
        won = settled_res == side
        row["settled"] = True
        row["leg_p_ask"] = 1.0 if won else 0.0
        row["leg_p_bid"] = 1.0 if won else 0.0
    else:
        row["leg_p_ask"] = side_ask
        row["leg_p_bid"] = side_bid
    return row


def _empty_leg_snapshot(ts: str, error: Optional[str] = None) -> dict[str, Any]:
    snap: dict[str, Any] = {
        "live_leg_asks_ts_pt": ts,
        "live_legs": [],
        "live_leg_asks_complete": False,
        "live_fair_yes_ask": None,
        "live_fair_yes_bid": None,
    }
    if error:
        snap["live_leg_asks_error"] = error
    return snap


def snapshot_combo_leg_asks(
    client: Any,
    combo_ticker: str,
    *,
    now_fn: Optional[Callable[[], datetime]] = None,
) -> dict[str, Any]:
    """Read-only snapshot of every leg of a combo at this moment (for H26 sell/fair scoring).

    Only GETs /markets/{combo_ticker} and /markets?tickers=... (or /markets/{leg}). Never writes,
    never raises: any failure is recorded in `live_leg_asks_error`.
    """
    _now = now_fn or (lambda: datetime.now(timezone.utc))
    try:
        ts = _now_pt_iso(_now())
    except Exception:
        ts = _now_pt_iso()
    errors: list[str] = []
    try:
        combo_ticker = str(combo_ticker or "").strip()
        if not combo_ticker:
            return _empty_leg_snapshot(ts, "missing_combo_ticker")
        if client is None:
            return _empty_leg_snapshot(ts, "no_client")
        from urllib.parse import quote

        try:
            st, body = _client_req(client, "GET", f"{TRADE}/markets/{quote(combo_ticker, safe='')}")
        except Exception as exc:
            return _empty_leg_snapshot(ts, f"combo_fetch_error:{type(exc).__name__}")
        combo = _market_from_body(body) if st == 200 else None
        if not isinstance(combo, Mapping):
            return _empty_leg_snapshot(ts, f"combo_fetch_failed:{st}")
        raw_legs = combo.get("mve_selected_legs")
        if not isinstance(raw_legs, list) or not raw_legs:
            return _empty_leg_snapshot(ts, "no_mve_selected_legs")
        legs: list[tuple[str, str]] = []
        for lg in raw_legs:
            if isinstance(lg, Mapping):
                lt = str(lg.get("market_ticker") or lg.get("ticker") or "").strip()
                if lt:
                    legs.append((lt, _leg_side_norm(lg.get("side"))))
            elif isinstance(lg, str) and lg.strip():
                legs.append((lg.strip(), "yes"))
        if not legs:
            return _empty_leg_snapshot(ts, "no_parsable_legs")

        markets = _fetch_leg_markets(client, [t for t, _ in legs], errors)
        rows = [_build_leg_row(t, sd, markets.get(t)) for t, sd in legs]

        complete = all(
            r["settled"] or r["side_ask"] is not None for r in rows
        ) and all(r["leg_p_ask"] is not None for r in rows)
        fair_ask: Optional[float] = None
        if complete:
            prod = 1.0
            for r in rows:
                prod *= float(r["leg_p_ask"])
            fair_ask = round(prod, 10)
        fair_bid: Optional[float] = None
        if all(r["leg_p_bid"] is not None for r in rows):
            prod = 1.0
            for r in rows:
                prod *= float(r["leg_p_bid"])
            fair_bid = round(prod, 10)
        missing = [r["ticker"] for r in rows if not r["settled"] and r["side_ask"] is None]
        if missing:
            errors.append("missing_side_ask:" + ",".join(missing))
        snap = {
            "live_leg_asks_ts_pt": ts,
            "live_legs": rows,
            "live_leg_asks_complete": bool(complete),
            "live_fair_yes_ask": fair_ask,
            "live_fair_yes_bid": fair_bid,
        }
        if errors:
            snap["live_leg_asks_error"] = ";".join(errors)
        return snap
    except Exception as exc:  # never let logging break a cash-out
        return _empty_leg_snapshot(ts, f"snapshot_exception:{type(exc).__name__}:{exc}")


def _sell_over_fair(yes_bid: Any, fair_ask: Any) -> Optional[float]:
    yb = _to_float(yes_bid)
    fa = _to_float(fair_ask)
    if yb is None or fa is None or fa <= 0.0:
        return None
    return round(yb / fa, 6)


def _leg_snapshot_fields(snap: Optional[Mapping[str, Any]], yes_bid: Any) -> dict[str, Any]:
    snap = snap or {}
    out = {
        "live_leg_asks_ts_pt": snap.get("live_leg_asks_ts_pt"),
        "live_legs": list(snap.get("live_legs") or []),
        "live_leg_asks_complete": bool(snap.get("live_leg_asks_complete", False)),
        "live_fair_yes_ask": snap.get("live_fair_yes_ask"),
        "live_fair_yes_bid": snap.get("live_fair_yes_bid"),
        "sell_over_fair": _sell_over_fair(yes_bid, snap.get("live_fair_yes_ask")),
    }
    if snap.get("live_leg_asks_error"):
        out["live_leg_asks_error"] = snap.get("live_leg_asks_error")
    return out


def _safe_snapshot(client: Any, combo_ticker: str, now_fn: Callable[[], datetime]) -> dict[str, Any]:
    try:
        return snapshot_combo_leg_asks(client, combo_ticker, now_fn=now_fn)
    except Exception as exc:
        try:
            ts = _now_pt_iso(now_fn())
        except Exception:
            ts = _now_pt_iso()
        return _empty_leg_snapshot(ts, f"snapshot_exception:{type(exc).__name__}")


def reset_probe_rate_limit() -> None:
    """Clear the in-memory per-ticker RFQ-probe rate-limit table (tests / process restart)."""
    _PROBE_LAST_RFQ_MONO.clear()


def _market_price(market: Mapping[str, Any], dollars_key: str, cents_key: str) -> Optional[float]:
    v = _to_float(market.get(dollars_key))
    if v is not None:
        return v
    c = _to_float(market.get(cents_key))
    if c is None:
        return None
    return c / 100.0


def _probe_result(
    *,
    ticker: str,
    contracts: float,
    source: str,
    quoted_at: str,
    available: bool = False,
    bid_price: float = 0.0,
    gross: float = 0.0,
    fee: float = 0.0,
    net: float = 0.0,
    spread: Optional[float] = None,
    ask_price: Optional[float] = None,
    depth_contracts: Optional[float] = None,
    rfq_available: bool = False,
    n_quotes: int = 0,
    rfq_id: Optional[str] = None,
    rfq_canceled: Optional[bool] = None,
    quote_id: Optional[str] = None,
    reason: Optional[str] = None,
    writes: Optional[list[str]] = None,
) -> dict[str, Any]:
    return {
        "available": bool(available),
        "ticker": ticker,
        "contracts": float(contracts),
        "bid_price": float(bid_price),
        "ask_price": ask_price,
        "gross_proceeds_usd": float(gross),
        "fee_usd": float(fee),
        "net_proceeds_usd": float(net),
        "quoted_at": quoted_at,
        "spread": spread,
        "depth_contracts": depth_contracts,
        "source": source,
        "rfq_available": bool(rfq_available),
        "n_quotes": int(n_quotes),
        "rfq_id": rfq_id,
        "rfq_canceled": rfq_canceled,
        "quote_id": quote_id,
        "reason": reason,
        "writes": list(writes or []),
    }


def _probe_market_book(
    ticker: str,
    contracts: float,
    client: Any,
    quoted_at: str,
) -> dict[str, Any]:
    """Strictly read-only: GET /markets/{ticker} only. Never writes."""
    try:
        status, body = _client_req(client, "GET", f"{TRADE}/markets/{ticker}")
    except Exception as exc:
        return _probe_result(
            ticker=ticker, contracts=contracts, source="market_book", quoted_at=quoted_at,
            rfq_canceled=None, reason=f"market_fetch_error:{type(exc).__name__}",
        )
    if status != 200 or not isinstance(body, Mapping):
        return _probe_result(
            ticker=ticker, contracts=contracts, source="market_book", quoted_at=quoted_at,
            reason=f"market_fetch_failed:{status}",
        )
    market = body.get("market") if isinstance(body.get("market"), Mapping) else body
    yes_bid = _market_price(market, "yes_bid_dollars", "yes_bid")
    yes_ask = _market_price(market, "yes_ask_dollars", "yes_ask")
    spread: Optional[float] = None
    if yes_bid is not None and yes_ask is not None and yes_bid > 0.0 and yes_ask > 0.0:
        spread = round(yes_ask - yes_bid, 6)
    depth = None
    for key in ("yes_bid_size_fp", "yes_bid_size"):
        d = _to_float(market.get(key))
        if d is not None and d >= 0:
            depth = d
            break
    ask_out = yes_ask if (yes_ask is not None and yes_ask > 0.0) else None

    if yes_bid is None or yes_bid <= 0.0 or yes_bid > 1.0 or contracts <= 0.0:
        reason = "no_market_bid" if (yes_bid is None or yes_bid <= 0.0) else (
            "invalid_contracts" if contracts <= 0.0 else "invalid_market_bid"
        )
        return _probe_result(
            ticker=ticker, contracts=contracts, source="market_book", quoted_at=quoted_at,
            spread=spread, ask_price=ask_out, depth_contracts=depth, reason=reason,
        )
    gross, fee, net = net_cashout_proceeds(contracts, yes_bid)
    return _probe_result(
        ticker=ticker, contracts=contracts, source="market_book", quoted_at=quoted_at,
        available=True, bid_price=yes_bid, gross=gross, fee=fee, net=net,
        spread=spread, ask_price=ask_out, depth_contracts=depth,
    )


def _probe_quote_valid(quote: Mapping[str, Any], rfq_id: str) -> Optional[float]:
    status = str(quote.get("status") or "open").lower()
    if status != "open":
        return None
    rid = quote.get("rfq_id")
    if rid is not None and str(rid) != str(rfq_id):
        return None
    bid = _quote_yes_bid(quote)
    if bid is None or bid <= 0.0 or bid >= 1.0:
        return None
    return bid


def _probe_rfq_quote(
    ticker: str,
    contracts: float,
    client: Any,
    *,
    our_user_id: str,
    poll_seconds: float,
    poll_interval: float,
    min_probe_interval_sec: float,
    now_fn: Callable[[], datetime],
    sleep_fn: Callable[[float], None],
    monotonic_fn: Callable[[], float],
) -> dict[str, Any]:
    """Opt-in quote-only RFQ probe. Creates an RFQ, reads quotes, ALWAYS cancels. NEVER accepts."""
    quoted_at = _now_pt_iso(now_fn())
    writes: list[str] = []

    last = _PROBE_LAST_RFQ_MONO.get(ticker)
    now_mono = monotonic_fn()
    if last is not None and (now_mono - last) < float(min_probe_interval_sec) - 1e-9:
        return _probe_result(
            ticker=ticker, contracts=contracts, source="rfq_probe", quoted_at=quoted_at,
            rfq_canceled=False, reason="rate_limited",
        )
    if contracts <= 0.0:
        return _probe_result(
            ticker=ticker, contracts=contracts, source="rfq_probe", quoted_at=quoted_at,
            rfq_canceled=False, reason="invalid_contracts",
        )
    _PROBE_LAST_RFQ_MONO[ticker] = now_mono

    req_c = _floor_contracts_2dp(contracts)
    rfq_id: Optional[str] = None
    rfq_created = False
    rfq_canceled: Optional[bool] = False
    valid: dict[str, tuple[float, Mapping[str, Any]]] = {}
    anon = 0
    reason: Optional[str] = None
    try:
        st, body = _client_req(
            client,
            "POST",
            f"{TRADE}/communications/rfqs",
            {"market_ticker": ticker, "contracts_fp": f"{req_c:.2f}", "rest_remainder": False},
        )
        writes.append(f"POST rfq {st}")
        if isinstance(body, Mapping):
            rid = body.get("id")
            if not rid and isinstance(body.get("rfq"), Mapping):
                rid = body["rfq"].get("id")
            if rid:
                rfq_id = str(rid)
                rfq_created = True
        if st not in (200, 201) or not rfq_id:
            reason = f"rfq_create_failed:{st}"
        else:
            deadline = now_fn() + timedelta(seconds=max(0.0, float(poll_seconds)))
            while True:
                q_path = f"{TRADE}/communications/quotes?rfq_id={rfq_id}&limit=100"
                if our_user_id:
                    q_path += f"&rfq_creator_user_id={our_user_id}"
                st_q, body_q = _client_req(client, "GET", q_path)
                raw = (body_q or {}).get("quotes") if (st_q == 200 and isinstance(body_q, Mapping)) else []
                for q in raw or []:
                    if not isinstance(q, Mapping):
                        continue
                    bid = _probe_quote_valid(q, rfq_id)
                    if bid is None:
                        continue
                    qid = q.get("id") or q.get("quote_id")
                    if qid is None:
                        anon += 1
                        key = f"anon-{anon}"
                    else:
                        key = str(qid)
                    valid[key] = (bid, q)
                if valid:
                    break
                if now_fn() >= deadline:
                    break
                sleep_fn(max(0.0, float(poll_interval)))
    except Exception as exc:
        reason = f"exception:{type(exc).__name__}"
    finally:
        if rfq_created and rfq_id:
            # Quote-only probe: cancel no matter what. This function never calls /accept.
            try:
                st_d, _ = _client_req(client, "DELETE", f"{TRADE}/communications/rfqs/{rfq_id}")
                writes.append(f"DELETE rfq {st_d}")
                rfq_canceled = st_d in (200, 204, 404)
            except Exception:
                writes.append("DELETE rfq error")
                rfq_canceled = False

    quoted_at = _now_pt_iso(now_fn())
    n_quotes = len(valid)
    if not valid:
        return _probe_result(
            ticker=ticker, contracts=req_c if req_c > 0 else contracts, source="rfq_probe",
            quoted_at=quoted_at, rfq_available=False, n_quotes=0, rfq_id=rfq_id,
            rfq_canceled=rfq_canceled if rfq_created else False,
            reason=reason or "no_quotes", writes=writes,
        )
    best_key, (best_bid, best_q) = max(valid.items(), key=lambda kv: kv[1][0])
    q_c = _quote_contracts(best_q)
    eff_c = min(req_c, _floor_contracts_2dp(q_c)) if q_c is not None else req_c
    gross, fee, net = net_cashout_proceeds(eff_c, best_bid)
    return _probe_result(
        ticker=ticker, contracts=eff_c, source="rfq_probe", quoted_at=quoted_at,
        available=True, bid_price=best_bid, gross=gross, fee=fee, net=net,
        depth_contracts=q_c, rfq_available=True, n_quotes=n_quotes, rfq_id=rfq_id,
        rfq_canceled=rfq_canceled, quote_id=None if best_key.startswith("anon-") else best_key,
        reason=reason, writes=writes,
    )


def probe_cashout_quote(
    ticker: str,
    contracts: float,
    *,
    allow_rfq_probe: bool = False,
    client: Any = None,
    poll_seconds: float = 4.0,
    poll_interval: float = 0.5,
    min_probe_interval_sec: float = 15.0,
    our_user_id: str = DEFAULT_USER_ID,
    now_fn: Optional[Callable[[], datetime]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
    monotonic_fn: Optional[Callable[[], float]] = None,
    include_leg_asks: bool = False,
) -> dict[str, Any]:
    """Quote what selling `contracts` YES of `ticker` would return, without ever selling.

    Default (`allow_rfq_probe=False`): strictly read-only. Only GET /markets/{ticker}.
    Opt-in (`allow_rfq_probe=True`): quote-only RFQ that is ALWAYS cancelled and NEVER accepted,
    rate-limited per ticker by `min_probe_interval_sec`.

    Returns a dict shaped for CoS-093C `CashoutQuote` (see research/execution/cos093a_cashout_api_spec.md).
    """
    _now = now_fn or (lambda: datetime.now(timezone.utc))
    _sleep = sleep_fn or time.sleep
    _mono = monotonic_fn or time.monotonic
    ticker = str(ticker or "").strip()
    c = _to_float(contracts) or 0.0

    if not ticker:
        return _probe_result(
            ticker=ticker, contracts=c, source="market_book" if not allow_rfq_probe else "rfq_probe",
            quoted_at=_now_pt_iso(_now()), reason="missing_ticker",
            rfq_canceled=None if not allow_rfq_probe else False,
        )
    if client is None:
        client = _load_kq()

    if not allow_rfq_probe:
        out = _probe_market_book(ticker, c, client, _now_pt_iso(_now()))
    else:
        out = _probe_rfq_quote(
        ticker,
        c,
        client,
        our_user_id=our_user_id,
        poll_seconds=poll_seconds,
        poll_interval=poll_interval,
        min_probe_interval_sec=min_probe_interval_sec,
        now_fn=_now,
        sleep_fn=_sleep,
        monotonic_fn=_mono,
        )
    if include_leg_asks:
        try:
            snap = _safe_snapshot(client, ticker, _now)
            out.update(_leg_snapshot_fields(snap, out.get("bid_price") if out.get("available") else None))
        except Exception as exc:
            out["live_leg_asks_error"] = f"snapshot_exception:{type(exc).__name__}"
    return out


def _cli(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Idempotent Kalshi combo cash-out helper (CoS-093A).")
    parser.add_argument("--ticker", required=True, help="Kalshi combo market_ticker to cash out")
    parser.add_argument("--contracts", type=float, default=None, help="Contracts to sell (default: full owned YES position)")
    parser.add_argument("--min-yes-bid", type=float, default=None, help="Minimum maker yes_bid_dollars to accept")
    parser.add_argument("--min-net-proceeds", type=float, default=None, help="Minimum net cash-out proceeds in dollars")
    parser.add_argument("--idempotency-key", type=str, default=None, help="Idempotency key to prevent duplicate sells")
    parser.add_argument("--poll-timeout-s", type=float, default=10.0)
    parser.add_argument("--max-quote-age-s", type=float, default=20.0)
    parser.add_argument("--live", action="store_true", help="Enable live writes (must also pass --no-dry-run)")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", default=True, help="Dry-run mode (default: True)")
    parser.add_argument("--no-dry-run", dest="dry_run", action="store_false", help="Disable dry-run (requires --live)")
    args = parser.parse_args(argv)

    result = cashout_combo(
        args.ticker,
        contracts=args.contracts,
        min_yes_bid=args.min_yes_bid,
        min_net_proceeds=args.min_net_proceeds,
        idempotency_key=args.idempotency_key,
        poll_timeout_s=args.poll_timeout_s,
        max_quote_age_s=args.max_quote_age_s,
        dry_run=args.dry_run,
        live=args.live,
    )
    print(json.dumps(result.to_dict(), indent=2))
    return 0 if result.decision in ("executed", "partial_fill", "dry_run_ready") else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
