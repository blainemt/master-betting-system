"""CoS-093C auto-cash-out monitor: typed contracts for CoS-093A (sell helper) and CoS-093B (trigger rule).

Live Tracker owns this monitor but is READ-ONLY on bets. The real sell adapter (CoS-093A, Bet Placer)
and the real trigger rule (CoS-093B, Model Researcher) plug in through the loader hooks at the bottom
of this file; until they exist the monitor uses the safe stubs below, which never touch Kalshi and
never recommend a cash-out.

Units: probabilities are fractions in [0, 1]; money is US dollars; prices are dollars per contract
(Kalshi pays $1.00 per contract on a YES settlement, so a ticket's payout_usd == its contract count).
"""
from __future__ import annotations

import dataclasses
import importlib
import importlib.util
import math
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Protocol, runtime_checkable

HERE = os.path.dirname(os.path.abspath(__file__))

# Default drop-in locations for the plug-in modules (override with --sell-adapter / --trigger-rule
# or the CASHOUT_SELL_ADAPTER / CASHOUT_TRIGGER_RULE environment variables).
DEFAULT_SELL_ADAPTER_PATH = os.path.join(HERE, "plugins", "cos093a_sell_adapter.py")
DEFAULT_TRIGGER_RULE_PATH = os.path.join(HERE, "plugins", "cos093b_trigger_rule.py")


def _finite(x: Any) -> bool:
    try:
        return x is not None and math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


@dataclass
class TicketSnapshot:
    """One open Kalshi ticket as seen by the monitor (from latest.json + the sell adapter's quote)."""
    ticket_id: str                      # stable key: ticker (falls back to order_id / name)
    name: str
    ticker: str
    order_id: Optional[str]
    platform: str
    status: str                         # latest.json status: live / lost / won / sold / ...
    bucket: Optional[str]               # latest.json bucket when present: alive / busted / ...
    closed: bool
    combo_status: Optional[str]
    stake_usd: Optional[float]          # all-in cost
    payout_usd: Optional[float]         # $ paid if every leg hits (== contracts for Kalshi combos)
    contracts: Optional[float]          # contracts still held (contracts - sold_contracts)
    contracts_total: Optional[float]
    sold_contracts: float
    hit_prob: Optional[float]           # fraction 0..1 (latest.json hit_pct / 100)
    n_legs: Optional[int]
    legs_won: Optional[int]
    legs_lost: Optional[int]
    legs_open: Optional[int]
    unpriced_legs: int                  # latest.json "unknown" (+ unknown_legs)
    partial: bool
    snapshot_generated_at: Optional[str]
    raw: dict = field(default_factory=dict, repr=False)
    # compute.py open_legs export (Dec 26 2026): legs still open, keys ticker/series/game/side/state/live_p/title.
    # None when the row has no open_legs field (older latest.json).
    open_legs: Optional[list] = None


@dataclass
class CashoutQuote:
    """What selling the position now would return (CoS-093A fills this in)."""
    ticker: str
    contracts: float                    # contracts the quote is for
    bid_price: Optional[float]          # best executable YES bid, $/contract
    gross_proceeds_usd: Optional[float]
    fee_usd: Optional[float]
    net_proceeds_usd: Optional[float]   # gross - fees; what lands in cash
    quoted_at: Optional[str] = None     # ISO timestamp of the quote
    ask_price: Optional[float] = None   # YES ask, $/contract (for the spread guard)
    depth_contracts: Optional[float] = None  # contracts available at/above bid_price
    source: str = ""
    quote_id: Optional[str] = None
    raw: dict = field(default_factory=dict, repr=False)


@dataclass
class CashoutExecution:
    """Result of a sell attempt (CoS-093A fills this in)."""
    ticker: str
    client_order_id: str
    status: str                         # filled | partial | rejected | error | dry_run
    contracts_requested: float
    contracts_filled: float
    avg_price: Optional[float]
    gross_proceeds_usd: Optional[float]
    fee_usd: Optional[float]
    net_proceeds_usd: Optional[float]
    order_id: Optional[str] = None
    executed_at: Optional[str] = None
    dry_run: bool = True
    error: Optional[str] = None
    raw: dict = field(default_factory=dict, repr=False)


@dataclass
class TriggerDecision:
    cash_out: bool
    reason: str
    rule_name: str = ""
    metrics: dict = field(default_factory=dict)
    # Optional net-proceeds floor for the sell (CoS-093B: decision.ce_hold_usd). None -> monitor
    # falls back to the quoted net proceeds.
    min_proceeds_usd: Optional[float] = None


@runtime_checkable
class SellAdapter(Protocol):
    """CoS-093A contract (Bet Placer)."""

    def get_cashout_quote(self, ticker: str, contracts: float) -> Optional[CashoutQuote]:
        """Read-only. Return the current executable cash-out quote, or None if unavailable."""
        ...

    def execute_cashout(self, ticker: str, contracts: float, min_proceeds_usd: float,
                        client_order_id: str) -> CashoutExecution:
        """Sell up to `contracts` YES contracts, never accepting less than min_proceeds_usd net.
        Must be idempotent on client_order_id (a retry with the same id must not sell twice)."""
        ...


@runtime_checkable
class TriggerRule(Protocol):
    """CoS-093B contract (Model Researcher)."""

    def evaluate(self, ticket: TicketSnapshot, quote: CashoutQuote,
                 bankroll_usd: Optional[float]) -> TriggerDecision:
        ...


# ----------------------------------------------------------------------------------------------
# Safe defaults
# ----------------------------------------------------------------------------------------------

class DryRunSellAdapter:
    """Default sell adapter: never contacts Kalshi and never sells.

    Quotes come from an optional local JSON file ({ticker: {bid_price, fee_usd, ...}}) so a dry-run
    soak can be fed recorded quotes; with no file every quote is None and the monitor skips the
    ticket (fail-closed). execute_cashout only simulates a fill at the last quoted bid.
    """
    is_stub = True
    name = "DryRunSellAdapter"

    def __init__(self, quotes_path: Optional[str] = None):
        self.quotes_path = quotes_path
        self._quotes: dict = {}
        self._last: dict = {}
        if quotes_path:
            import json
            with open(quotes_path) as fh:
                data = json.load(fh)
            self._quotes = data.get("quotes", data) if isinstance(data, dict) else {}

    def get_cashout_quote(self, ticker: str, contracts: float) -> Optional[CashoutQuote]:
        q = self._quotes.get(ticker)
        if not isinstance(q, dict):
            return None
        bid = q.get("bid_price")
        gross = q.get("gross_proceeds_usd")
        if gross is None and _finite(bid):
            gross = float(bid) * float(contracts)
        fee = q.get("fee_usd", 0.0)
        net = q.get("net_proceeds_usd")
        if net is None and _finite(gross) and _finite(fee):
            net = float(gross) - float(fee)
        quote = CashoutQuote(
            ticker=ticker, contracts=float(contracts),
            bid_price=None if bid is None else float(bid),
            gross_proceeds_usd=None if gross is None else float(gross),
            fee_usd=None if fee is None else float(fee),
            net_proceeds_usd=None if net is None else float(net),
            quoted_at=q.get("quoted_at"),
            ask_price=None if q.get("ask_price") is None else float(q["ask_price"]),
            depth_contracts=None if q.get("depth_contracts") is None else float(q["depth_contracts"]),
            source=q.get("source", "dry_run_quotes_file"), quote_id=q.get("quote_id"), raw=dict(q),
        )
        self._last[ticker] = quote
        return quote

    def execute_cashout(self, ticker: str, contracts: float, min_proceeds_usd: float,
                        client_order_id: str) -> CashoutExecution:
        q = self._last.get(ticker)
        net = q.net_proceeds_usd if q else None
        if net is None or net < min_proceeds_usd:
            return CashoutExecution(ticker, client_order_id, "rejected", contracts, 0.0, None, None, None,
                                    None, dry_run=True, error="simulated: no quote or below min proceeds")
        return CashoutExecution(
            ticker=ticker, client_order_id=client_order_id, status="dry_run",
            contracts_requested=contracts, contracts_filled=contracts, avg_price=q.bid_price,
            gross_proceeds_usd=q.gross_proceeds_usd, fee_usd=q.fee_usd, net_proceeds_usd=net,
            order_id=None, executed_at=q.quoted_at, dry_run=True,
        )


class ConservativeStubTriggerRule:
    """Default trigger: never recommends a cash-out. Used until CoS-093B is plugged in."""
    is_stub = True
    name = "ConservativeStubTriggerRule"

    def evaluate(self, ticket: TicketSnapshot, quote: CashoutQuote,
                 bankroll_usd: Optional[float]) -> TriggerDecision:
        return TriggerDecision(False, "stub rule: CoS-093B trigger not plugged in; never cash out",
                               rule_name=self.name)


# ----------------------------------------------------------------------------------------------
# Dynamic loader hooks
# ----------------------------------------------------------------------------------------------

@dataclass
class LoadedPlugin:
    obj: Any
    source: str
    is_stub: bool


def _import_spec(spec: str):
    """spec is 'path/to/module.py' or 'path/to/module.py:factory' or 'package.module[:factory]'."""
    factory = None
    target = spec
    if ":" in spec and not spec.split(":", 1)[0].endswith(os.sep):
        head, tail = spec.rsplit(":", 1)
        if tail.isidentifier():
            target, factory = head, tail
    if target.endswith(".py") or os.sep in target:
        path = os.path.abspath(target)
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        mod_name = "cashout_plugin_" + os.path.splitext(os.path.basename(path))[0]
        mspec = importlib.util.spec_from_file_location(mod_name, path)
        mod = importlib.util.module_from_spec(mspec)
        sys.modules[mod_name] = mod
        mspec.loader.exec_module(mod)  # type: ignore[union-attr]
    else:
        mod = importlib.import_module(target)
    return mod, factory


def _build(spec: str, default_factories: tuple, expect: tuple) -> Any:
    mod, factory = _import_spec(spec)
    if factory:
        return getattr(mod, factory)()
    for fname in default_factories:
        if hasattr(mod, fname):
            return getattr(mod, fname)()
    for cname in expect:
        if hasattr(mod, cname):
            return getattr(mod, cname)()
    raise AttributeError(f"{spec}: no factory {default_factories} or class {expect}")


def load_sell_adapter(spec: Optional[str] = None, quotes_path: Optional[str] = None) -> LoadedPlugin:
    spec = spec or os.environ.get("CASHOUT_SELL_ADAPTER") or (
        DEFAULT_SELL_ADAPTER_PATH if os.path.isfile(DEFAULT_SELL_ADAPTER_PATH) else None)
    if not spec:
        return LoadedPlugin(DryRunSellAdapter(quotes_path), "stub:DryRunSellAdapter", True)
    obj = _build(spec, ("build_sell_adapter", "get_sell_adapter"), ("SellAdapter", "KalshiSellAdapter"))
    for m in ("get_cashout_quote", "execute_cashout"):
        if not callable(getattr(obj, m, None)):
            raise TypeError(f"sell adapter {spec} lacks {m}()")
    is_stub = bool(getattr(obj, "is_stub", False)) or isinstance(obj, DryRunSellAdapter)
    return LoadedPlugin(obj, spec, is_stub)


def load_trigger_rule(spec: Optional[str] = None) -> LoadedPlugin:
    spec = spec or os.environ.get("CASHOUT_TRIGGER_RULE") or (
        DEFAULT_TRIGGER_RULE_PATH if os.path.isfile(DEFAULT_TRIGGER_RULE_PATH) else None)
    if not spec:
        return LoadedPlugin(ConservativeStubTriggerRule(), "stub:ConservativeStubTriggerRule", True)
    obj = _build(spec, ("build_trigger_rule", "get_trigger_rule"), ("TriggerRule", "CashoutTriggerRule"))
    if not callable(getattr(obj, "evaluate", None)):
        raise TypeError(f"trigger rule {spec} lacks evaluate()")
    is_stub = bool(getattr(obj, "is_stub", False)) or isinstance(obj, ConservativeStubTriggerRule)
    return LoadedPlugin(obj, spec, is_stub)


def to_dict(obj: Any) -> dict:
    d = dataclasses.asdict(obj)
    d.pop("raw", None)
    return d
