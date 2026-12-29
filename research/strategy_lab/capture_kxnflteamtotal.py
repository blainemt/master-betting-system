#!/usr/bin/env python3
"""
Read-only pre-tip public quote capture for Kalshi KXNFLTEAMTOTAL (IDEA-379 / C15 verification).
- Public GET only (no auth, no orders, no RFQs, no live DB/daemon touches).
- Append-only JSONL output to research/strategy_lab/kxnflteamtotal_snapshots.jsonl.
"""
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ROOT = "/workspace/master-betting"
OUT_PATH = os.path.join(ROOT, "research/strategy_lab/kxnflteamtotal_snapshots.jsonl")
BASE_URL = "https://api.elections.kalshi.com/trade-api/v2/markets"


def fetch_open_markets(series_ticker="KXNFLTEAMTOTAL", max_pages=10):
    markets = []
    cursor = None
    for _ in range(max_pages):
        params = {"series_ticker": series_ticker, "status": "open", "limit": "200"}
        if cursor:
            params["cursor"] = cursor
        url = BASE_URL + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "strategy-lab-ro/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        batch = data.get("markets") or []
        markets.extend(batch)
        cursor = data.get("cursor")
        if not cursor or not batch:
            break
        time.sleep(0.3)
    return markets


def main():
    ts_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
    markets = fetch_open_markets("KXNFLTEAMTOTAL")
    rows = []
    events = set()
    n_two_sided = 0
    for m in markets:
        ev = m.get("event_ticker")
        if ev:
            events.add(ev)
        yb = m.get("yes_bid_dollars")
        ya = m.get("yes_ask_dollars")
        nb = m.get("no_bid_dollars")
        na = m.get("no_ask_dollars")
        try:
            ybf = float(yb) if yb is not None else None
            yaf = float(ya) if ya is not None else None
            nbf = float(nb) if nb is not None else None
            naf = float(na) if na is not None else None
        except Exception:
            ybf = yaf = nbf = naf = None
        if ybf is not None and yaf is not None and ybf > 0 and yaf < 1:
            n_two_sided += 1
        rows.append({
            "ticker": m.get("ticker"),
            "event_ticker": ev,
            "title": m.get("title"),
            "subtitle": m.get("subtitle") or m.get("yes_sub_title"),
            "floor_strike": m.get("floor_strike"),
            "close_time": m.get("close_time"),
            "expected_expiration_time": m.get("expected_expiration_time"),
            "yes_bid": ybf,
            "yes_ask": yaf,
            "no_bid": nbf,
            "no_ask": naf,
            "last_price": m.get("last_price_dollars"),
            "volume": m.get("volume_fp") or m.get("volume"),
            "open_interest": m.get("open_interest_fp") or m.get("open_interest"),
        })
    rec = {
        "captured_at_utc": ts_utc,
        "series_ticker": "KXNFLTEAMTOTAL",
        "n_markets": len(rows),
        "n_events": len(events),
        "events": sorted(events),
        "n_two_sided_yes": n_two_sided,
        "markets": rows,
    }
    with open(OUT_PATH, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"Captured {len(rows)} open KXNFLTEAMTOTAL markets across {len(events)} events ({n_two_sided} two-sided) -> {OUT_PATH}")
    print("Events:", sorted(events)[:15])


if __name__ == "__main__":
    main()
