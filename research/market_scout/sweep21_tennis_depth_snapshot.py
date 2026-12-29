#!/usr/bin/env python3
"""Sweep 21: Kalshi tennis heavy-favourite order-book depth + combo eligibility (data supply for Edge Scout E14).
Read-only public GETs only (no auth, no orders, no RFQs). Throttled. Writes one snapshot JSON.
Scope: KXATPCHALLENGERMATCH, KXITFMATCH, KXITFWMATCH, KXWTAMATCH. Heavy fav = higher-mid contract with mid >= 0.90 (book top).
Two equivalent routes to "favourite wins": buy fav YES (ask = 1 - best NO bid on fav market) or buy dog NO
(ask = 1 - best YES bid on dog market). Both pay $1 if fav wins and $0.50 on a walkover (both markets settle 0.50).
Fee per contract (task formula): ceil_to_centicent(P + 0.07 P (1-P)) - P.
"""
import json, math, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
B = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = {"KXATPCHALLENGERMATCH": "ATP Challenger", "KXITFMATCH": "ITF men", "KXITFWMATCH": "ITF women", "KXWTAMATCH": "WTA"}
OUT = sys.argv[1]
SLEEP = 0.35
def get(path, params=None):
    url = B + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for i in range(4):
        try:
            time.sleep(SLEEP)
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-research"}), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(2 * (i + 1)); err = str(e)
    return {"_error": err}
def ts(s): return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None
now = time.time()
snap = {"run_started_utc": datetime.fromtimestamp(now, timezone.utc).isoformat(), "events": [], "errors": []}
for series, tier in SERIES.items():
    cur = None; evs = []
    for _ in range(10):
        p = {"series_ticker": series, "status": "open", "limit": 200, "with_nested_markets": "true"}
        if cur: p["cursor"] = cur
        d = get("/events", p)
        if "_error" in d: snap["errors"].append([series, d["_error"]]); break
        evs += d.get("events", []); cur = d.get("cursor")
        if not cur or not d.get("events"): break
    for e in evs:
        ms = [m for m in e.get("markets", [])]
        if len(ms) != 2: continue
        t0 = ts(ms[0].get("occurrence_datetime") or ms[0].get("expected_expiration_time"))
        books = {}
        for m in ms:
            ob = get(f"/markets/{m['ticker']}/orderbook", {"depth": 0})
            if "_error" in ob: snap["errors"].append([m["ticker"], ob["_error"]]); continue
            o = ob.get("orderbook_fp") or {}
            books[m["ticker"]] = {"yes_bids": [[float(a), float(b)] for a, b in (o.get("yes_dollars") or [])],
                                   "no_bids": [[float(a), float(b)] for a, b in (o.get("no_dollars") or [])],
                                   "fetched_utc": datetime.now(timezone.utc).isoformat()}
        snap["events"].append({"series": series, "tier": tier, "event": e["event_ticker"], "t_start_utc": datetime.fromtimestamp(t0, timezone.utc).isoformat() if t0 else None,
                               "markets": [{"ticker": m["ticker"], "title": m.get("title"), "status": m.get("status"), "volume_fp": m.get("volume_fp"),
                                            "open_interest_fp": m.get("open_interest_fp"), "yes_bid": m.get("yes_bid_dollars"), "yes_ask": m.get("yes_ask_dollars"),
                                            "rules_secondary": m.get("rules_secondary")} for m in ms],
                               "books": books})
snap["run_finished_utc"] = datetime.now(timezone.utc).isoformat()
json.dump(snap, open(OUT, "w"))
print(len(snap["events"]), "events;", len(snap["errors"]), "errors")
