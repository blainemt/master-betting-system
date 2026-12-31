#!/usr/bin/env python3
"""GB-218: observed Kalshi cash-out quotes for our combo tickets, read-only.

Combo order books are empty; a cash-out price only exists as RFQ quotes. The read-only Kalshi listener
(scripts/kalshi_readonly_listener.py) records quote_created events for RFQs OUR account created, in
data/lake/layer=bronze/source=kalshi_listener/stream=rfq/. This module reads those files (never writes,
never sends an RFQ) and returns the best YES bid per RFQ, i.e. the best cash-out offer seen at that moment.
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

LAKE = Path("/workspace/master-betting/data/lake/layer=bronze/source=kalshi_listener/stream=rfq")
CACHE = Path(__file__).resolve().parent / "cache" / "rfq_quotes"
MIN_BID = 0.01


def _extract(fp: str) -> list[dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    st = os.stat(fp)
    cp = CACHE / (Path(fp).name + f".{st.st_size}.json")
    if cp.exists():
        try:
            return json.loads(cp.read_text())
        except Exception:
            pass
    out = []
    try:
        p = subprocess.run(["zstd", "-dcq", fp], capture_output=True, timeout=120)
        text = p.stdout.decode("utf-8", "replace")
    except Exception:
        return out
    for line in text.splitlines():
        if '"quote_created"' not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        out.append({k: d.get(k) for k in ("recv_ms", "rfq_id", "market_ticker", "yes_bid", "yes_contracts_offered", "created_ts")})
    # only cache files that are no longer being written (older than 3 minutes)
    if (datetime.now().timestamp() - st.st_mtime) > 180:
        try:
            cp.write_text(json.dumps(out))
        except Exception:
            pass
    return out


def load_quotes(tickers: set[str] | None = None, since_ms: float | None = None, max_files: int | None = None) -> list[dict]:
    files = sorted(glob.glob(str(LAKE / "date=*" / "hour=*" / "*.zst")))
    if max_files:
        files = files[-max_files:]
    rows = []
    for fp in files:
        for q in _extract(fp):
            if tickers is not None and q.get("market_ticker") not in tickers:
                continue
            if since_ms is not None and (q.get("recv_ms") or 0) < since_ms:
                continue
            rows.append(q)
    return rows


def best_per_rfq(quotes: list[dict], contracts: float | None = None) -> list[dict]:
    """One row per RFQ: best YES bid offered with enough size for our contracts."""
    by: dict = {}
    for q in quotes:
        bid = q.get("yes_bid") or 0.0
        if bid < MIN_BID:
            continue
        size = q.get("yes_contracts_offered")
        if contracts and size is not None and float(size) + 1e-9 < 0.99 * float(contracts):
            continue
        k = q.get("rfq_id")
        cur = by.get(k)
        if cur is None or bid > cur["bid"]:
            by[k] = {"rfq_id": k, "ticker": q.get("market_ticker"), "bid": float(bid),
                     "ts_ms": q.get("recv_ms"), "size": size, "n_quotes": (cur or {}).get("n_quotes", 0)}
        by[k]["n_quotes"] = by[k].get("n_quotes", 0) + 1
    return sorted(by.values(), key=lambda r: r["ts_ms"] or 0)


def latest_quote(ticker: str, contracts: float, max_age_s: float = 600.0, now_ms: float | None = None) -> dict | None:
    now_ms = now_ms or datetime.now(timezone.utc).timestamp() * 1000
    qs = load_quotes({ticker}, since_ms=now_ms - max_age_s * 1000, max_files=4)
    best = best_per_rfq(qs, contracts)
    if not best:
        return None
    b = best[-1]
    b["age_s"] = round((now_ms - b["ts_ms"]) / 1000, 1)
    return b
