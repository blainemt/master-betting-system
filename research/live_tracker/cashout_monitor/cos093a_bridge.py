"""Bridge from the CoS-093C SellAdapter contract to Bet Placer's CoS-093A helper (scripts/cashout_combo.py).

Opt-in only (never auto-discovered). Use explicitly:
  python3 monitor.py --dry-run --once --sell-adapter research/live_tracker/cashout_monitor/cos093a_bridge.py

Quotes: get_cashout_quote() calls CoS-093A probe_cashout_quote(ticker, contracts, allow_rfq_probe=...).
- allow_rfq_probe=False (default): strictly read-only GET /markets/{ticker}; zero writes.
- allow_rfq_probe=True: opt-in quote-only RFQ (POST + DELETE, never /accept). This is a Kalshi write,
  so it stays off unless the bridge is built with allow_rfq_probe=True.
Every probe result is logged to quote_probe_log.jsonl (for Model Researcher v2 calibration).

Execution: execute_cashout() maps cashout_combo() results onto CashoutExecution. It only runs live
when the bridge was built with allow_live=True, which the monitor never does on its own.
The bridge reports is_stub = True while allow_live is False, so the live guard keeps refusing --live.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import importlib.util
import json
import math
import os
import sys
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HELPER = os.path.join(ROOT, "scripts", "cashout_combo.py")
PT = ZoneInfo("America/Los_Angeles")

from interfaces import CashoutExecution, CashoutQuote  # noqa: E402

PROBE_LOG_FIELDS = ("available", "source", "rfq_available", "n_quotes", "reason", "writes",
                    "quoted_at", "ticker", "contracts", "bid_price", "ask_price", "spread",
                    "depth_contracts", "gross_proceeds_usd", "fee_usd", "net_proceeds_usd",
                    "rfq_id", "rfq_canceled", "quote_id")


def _load_helper():
    spec = importlib.util.spec_from_file_location("cos093a_cashout_combo", HELPER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _f(x: Any) -> Optional[float]:
    try:
        if x is None or isinstance(x, bool):
            return None
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _append_jsonl(path: str, obj: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.write(json.dumps(obj, sort_keys=True) + "\n")
            fh.flush()
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


class CoS093ABridge:
    name = "CoS093ABridge"

    def __init__(self, quote_provider: Optional[Callable[[str, float], Optional[CashoutQuote]]] = None,
                 allow_live: bool = False, allow_rfq_probe: bool = False,
                 helper: Any = None, client: Any = None,
                 state_path: Optional[str] = None, log_path: Optional[str] = None,
                 probe_log_path: Optional[str] = None):
        self.quote_provider = quote_provider
        self.allow_live = bool(allow_live)
        self.allow_rfq_probe = bool(allow_rfq_probe)
        self.helper = helper
        self.client = client
        # Keep CoS-093A's own idempotency/audit files inside this monitor dir unless told otherwise.
        self.state_path = state_path or os.path.join(HERE, "cos093a_idempotency_state.json")
        self.log_path = log_path or os.path.join(HERE, "cos093a_audit.jsonl")
        self.probe_log_path = probe_log_path or os.path.join(HERE, "quote_probe_log.jsonl")

    @property
    def is_stub(self) -> bool:
        # Not live-capable unless explicitly built with allow_live=True.
        return not self.allow_live

    def _h(self):
        if self.helper is None:
            self.helper = _load_helper()
        return self.helper

    def _log_probe(self, ticker: str, contracts: float, res: Any, mapped: Optional[str],
                   error: Optional[str] = None) -> None:
        rec = {"logged_at": dt.datetime.now(PT).isoformat(timespec="seconds"),
               "requested_ticker": ticker, "requested_contracts": contracts,
               "allow_rfq_probe": self.allow_rfq_probe, "mapped": mapped}
        if isinstance(res, dict):
            for k in PROBE_LOG_FIELDS:
                rec[k] = res.get(k)
        if error:
            rec["error"] = error
        try:
            _append_jsonl(self.probe_log_path, rec)
        except OSError:
            pass  # logging must never break quoting; a missing quote still fails closed

    def get_cashout_quote(self, ticker: str, contracts: float) -> Optional[CashoutQuote]:
        if self.quote_provider is not None:
            return self.quote_provider(ticker, contracts)
        try:
            res = self._h().probe_cashout_quote(
                ticker, contracts, allow_rfq_probe=self.allow_rfq_probe, client=self.client)
        except Exception as e:
            self._log_probe(ticker, contracts, None, "error", error=type(e).__name__)
            return None
        if not isinstance(res, dict) or res.get("available") is not True:
            self._log_probe(ticker, contracts, res, "unavailable")
            return None
        bid = _f(res.get("bid_price"))
        ask = _f(res.get("ask_price"))
        # RFQ quotes have no ask; keep ask None so the monitor's spread guard is skipped, not failed.
        if ask is not None and ask <= 0.0:
            ask = None
        q_contracts = _f(res.get("contracts"))
        quote = CashoutQuote(
            ticker=str(res.get("ticker") or ticker),
            contracts=q_contracts if q_contracts is not None else float(contracts),
            bid_price=bid,
            gross_proceeds_usd=_f(res.get("gross_proceeds_usd")),
            fee_usd=_f(res.get("fee_usd")),
            net_proceeds_usd=_f(res.get("net_proceeds_usd")),
            quoted_at=res.get("quoted_at"),
            ask_price=ask,
            depth_contracts=_f(res.get("depth_contracts")),
            source=str(res.get("source") or ""),
            quote_id=res.get("quote_id"),
            raw=dict(res),
        )
        self._log_probe(ticker, contracts, res, "quoted")
        return quote

    def execute_cashout(self, ticker: str, contracts: float, min_proceeds_usd: float,
                        client_order_id: str) -> CashoutExecution:
        live = self.allow_live
        res = self._h().cashout_combo(
            ticker, contracts=contracts, min_net_proceeds=min_proceeds_usd,
            client=self.client, idempotency_key=client_order_id,
            state_path=self.state_path, log_path=self.log_path,
            dry_run=not live, live=live,
        )
        decision = str(getattr(res, "decision", "error"))
        filled = float(getattr(res, "filled_contracts", 0.0) or 0.0)
        status = {
            "executed": "filled", "partial_fill": "partial",
            "refused": "rejected", "cancelled": "rejected", "duplicate_blocked": "rejected",
            "dry_run_ready": "dry_run", "dry_run_refuse": "rejected",
        }.get(decision, "error")
        if status == "dry_run":
            filled = 0.0  # dry-run of the helper sends nothing and returns no price
        return CashoutExecution(
            ticker=ticker, client_order_id=client_order_id, status=status,
            contracts_requested=float(contracts), contracts_filled=filled,
            avg_price=getattr(res, "yes_bid", None),
            gross_proceeds_usd=getattr(res, "gross_proceeds", None),
            fee_usd=getattr(res, "fee_dollars", None),
            net_proceeds_usd=getattr(res, "net_proceeds", None),
            order_id=getattr(res, "order_id", None), dry_run=not live,
            error=None if status in ("filled", "partial") else ";".join(getattr(res, "reasons", []) or [decision]),
            raw=res.to_dict() if hasattr(res, "to_dict") else {},
        )


def build_sell_adapter():
    return CoS093ABridge()
