#!/usr/bin/env python3
"""One-off probe: print one KXNFLSPREAD and one KXNFLTOTAL event with its markets (read-only)."""
import glob
import json

ROOT = "/workspace/master-betting/data/raw/weekend_football/20261226T1820/"
KEEP = ("ticker", "floor_strike", "yes_bid_dollars", "yes_ask_dollars", "yes_sub_title", "strike_type",
        "status", "occurrence_datetime", "expected_expiration_time", "custom_strike")
for f in sorted(glob.glob(ROOT + "*.json")):
    d = json.load(open(f))
    url = d.get("url", "")
    for s in ("KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"):
        if f"series_ticker={s}&" in url:
            ev = d["data"]["events"]
            print("=====", s, "events", len(ev), "fetched", d.get("fetched_at"))
            e = ev[0]
            print({k: v for k, v in e.items() if k != "markets"})
            for m in e["markets"][:6]:
                print({k: m.get(k) for k in KEEP})
