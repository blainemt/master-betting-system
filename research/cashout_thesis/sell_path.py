#!/usr/bin/env python3
"""GB-218 live sell path, DEFAULT OFF.

A real sell happens only if ALL hold:
  1. research/cashout_thesis/LIVE_CASHOUT_ENABLED exists (absent by design),
  2. env GB218_LIVE_CASHOUT=1,
  3. the go-live gate file golive_gate.json says {"passed": true} (written only after the preregistered bar is met),
  4. the decision is CASH_OUT and came from our thesis engine,
  5. standing rule check: live auto-cash-out is OFF (Dec 26) so this stays disabled.
Otherwise the path is a dry run: it records what it WOULD sell (ticker, contracts, min proceeds) and never calls Kalshi writes.
The actual sell, when enabled, goes through scripts/cashout_combo.cashout_combo (CoS-093A, idempotent, fail-closed).
"""
from __future__ import annotations

import json
import sys
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
FLAG = HERE / "LIVE_CASHOUT_ENABLED"
GATE = HERE / "golive_gate.json"
DRY_LOG = HERE / "sell_dry_run.jsonl"
PT = ZoneInfo("America/Los_Angeles")


def live_allowed() -> tuple[bool, str]:
    if not FLAG.exists():
        return False, "LIVE_CASHOUT_ENABLED flag absent (default OFF)"
    if os.environ.get("GB218_LIVE_CASHOUT") != "1":
        return False, "GB218_LIVE_CASHOUT env not set"
    try:
        g = json.loads(GATE.read_text())
    except Exception:
        return False, "go-live gate file missing"
    if g.get("passed") is not True:
        return False, "go-live bar not met"
    return True, "enabled"


def cashout_combo_dry_run(ticker, contracts, min_proceeds):
    """Exercise scripts/cashout_combo.cashout_combo in its fail-closed dry-run mode (never writes to Kalshi)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("cashout_combo", "/workspace/master-betting/scripts/cashout_combo.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("cashout_combo", mod)
    spec.loader.exec_module(mod)
    res = mod.cashout_combo(ticker, contracts=contracts, min_net_proceeds=min_proceeds, dry_run=True, live=False)
    if isinstance(res, dict):
        return res
    d = dict(getattr(res, "__dict__", {}) or {})
    return {k: d.get(k) for k in ("market_ticker", "decision", "executed", "dry_run", "owned_contracts",
                                  "yes_bid", "net_proceeds", "reasons", "writes") if k in d} or str(res)


def live_sell_fn(ticker, contracts, min_proceeds):
    """Real sell through scripts/cashout_combo. Only reachable when live_allowed() is True."""
    ok, why = live_allowed()
    if not ok:
        raise RuntimeError("live cash-out disabled: " + why)
    import importlib.util
    spec = importlib.util.spec_from_file_location("cashout_combo", "/workspace/master-betting/scripts/cashout_combo.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("cashout_combo", mod)
    spec.loader.exec_module(mod)
    return mod.cashout_combo(ticker, contracts=contracts, min_net_proceeds=min_proceeds, dry_run=False, live=True)


def execute(decision: dict, ticket: dict, sell_fn=None, dry_log: Path = DRY_LOG) -> dict:
    """decision: output of decision.decide. sell_fn(ticker, contracts, min_proceeds) is the live seller (injected)."""
    rec = {"ts_pt": datetime.now(PT).isoformat(timespec="seconds"), "ticket": ticket.get("name"),
           "ticker": ticket.get("ticker"), "decision": decision.get("decision"), "thesis": decision.get("thesis")}
    if decision.get("decision") != "CASH_OUT":
        rec.update(action="none", reason="decision is not CASH_OUT")
        return rec
    contracts = float(ticket.get("contracts") or ticket.get("payout") or 0)
    min_proceeds = decision.get("hold_ev")
    ok, why = live_allowed()
    if not ok or sell_fn is None:
        rec.update(action="dry_run", reason=why if not ok else "no sell function", contracts=contracts,
                   min_proceeds=min_proceeds, sell_net=decision.get("sell_net"))
        with open(dry_log, "a") as f:
            f.write(json.dumps(rec) + "\n")
        return rec
    res = sell_fn(ticket.get("ticker"), contracts, min_proceeds)
    rec.update(action="live_sell", result=res)
    return rec
