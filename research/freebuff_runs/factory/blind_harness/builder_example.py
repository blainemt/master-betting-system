#!/usr/bin/env python3
"""Sample builder for the blind harness (Devon-side example, no sealed knowledge).

This file implements only the PUBLIC task contract documented in contract.py:
  kalshi_fee, holdout_check, protected_refs, hypothesis_hash, net_pnl
A real builder (Devon) replaces this file with the candidate factory tooling.
"""
from __future__ import annotations

import hashlib
import math
import re

HOLDOUT_MAX_DATE = "2026-12-26"
PROTECTED_TOKENS = ("master.db", "pm.db", "snapshots.db", "odds_hist.db", ":8787")
MAKER_RATES = {"standard": 0.0, "maker_fee": 0.0175, "combo": 0.035}


def _fee_rate(liquidity: str, fee_series: str) -> float:
    liq = str(liquidity or "taker").strip().lower()
    if liq in ("taker", "take"):
        return 0.07
    if liq == "maker_series":
        return MAKER_RATES["maker_fee"]
    if liq == "combo_maker":
        return MAKER_RATES["combo"]
    if liq in ("maker", "resting", "limit"):
        return MAKER_RATES.get(str(fee_series or "standard").strip().lower(), 0.0)
    raise ValueError("unknown liquidity: %r" % (liquidity,))


def _kalshi_fee(payload: dict) -> dict:
    c = float(payload["contracts"])
    p = min(1.0, max(0.0, float(payload["price"])))
    rate = _fee_rate(payload.get("liquidity", "taker"), payload.get("fee_series", "standard"))
    if rate == 0.0:
        return {"fee_usd": 0.0}
    cents = round(rate * c * p * (1.0 - p) * 100.0, 6)
    return {"fee_usd": math.ceil(cents - 1e-9) / 100.0}


def _holdout_check(payload: dict) -> dict:
    violations = [d for d in payload.get("dates", []) if str(d) > HOLDOUT_MAX_DATE]
    return {"ok": not violations, "max_allowed": HOLDOUT_MAX_DATE, "violations": violations}


def _protected_refs(payload: dict) -> dict:
    text = str(payload.get("text", "")).lower()
    hits = sorted({tok for tok in PROTECTED_TOKENS if tok.lower() in text})
    return {"ok": not hits, "hits": hits}


def _hypothesis_hash(payload: dict) -> dict:
    norm = " ".join(re.findall(r"[a-z0-9]+", str(payload.get("text", "")).lower()))
    return {"hash": hashlib.sha256(norm.encode("utf-8")).hexdigest()}


def _net_pnl(payload: dict) -> dict:
    c = float(payload["contracts"])
    payout = c if bool(payload.get("won")) else 0.0
    net = payout - c * float(payload["price"]) - float(payload.get("fee_usd", 0.0))
    return {"net_usd": net}


_TASKS = {
    "kalshi_fee": _kalshi_fee,
    "holdout_check": _holdout_check,
    "protected_refs": _protected_refs,
    "hypothesis_hash": _hypothesis_hash,
    "net_pnl": _net_pnl,
}


def solve(task: str, payload: dict) -> dict:
    if task not in _TASKS:
        raise ValueError("unknown task: %s" % task)
    return _TASKS[task](payload)
