#!/usr/bin/env python3
"""Edge Scout structural scan (Dec 16 2026). Public, keyless Kalshi market-data GETs only
(/series, /markets, /events). No auth, no orders, no RFQs, no DBs.
Usage: python3 kalshi_live_scan.py SERIES1,SERIES2,...  [--events-pages N]
Writes kalshi_live_scan_<stamp>.json next to this file."""
import json, sys, time, urllib.request, urllib.parse, os
BASE = "https://api.elections.kalshi.com/trade-api/v2"
OUT = os.path.dirname(os.path.abspath(__file__))
def get(path, params=None, tries=4):
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "edge-scout-research/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception:
            if i == tries - 1: raise
            time.sleep(2.0 * (i + 1))
def f(m, k):
    v = m.get(k)
    try: return None if v in (None, "") else float(v)
    except Exception: return None
def row(m):
    cs = m.get("custom_strike") or {}
    return {"ticker": m.get("ticker"), "event_ticker": m.get("event_ticker"), "floor_strike": m.get("floor_strike"),
            "strike_type": m.get("strike_type"), "close_time": m.get("close_time"), "occ": m.get("occurrence_datetime"),
            "participant": cs.get("basketball_player") or cs.get("hockey_player") or cs.get("football_player") or json.dumps(cs, sort_keys=True),
            "yes_sub_title": m.get("yes_sub_title"),
            "yes_bid": f(m, "yes_bid_dollars"), "yes_ask": f(m, "yes_ask_dollars"), "no_bid": f(m, "no_bid_dollars"), "no_ask": f(m, "no_ask_dollars"),
            "yes_bid_size": f(m, "yes_bid_size_fp"), "yes_ask_size": f(m, "yes_ask_size_fp"),
            "volume": f(m, "volume_fp"), "volume_24h": f(m, "volume_24h_fp"), "oi": f(m, "open_interest_fp"), "last": f(m, "last_price_dollars")}
def series_markets(s):
    out, cur = [], None
    for _ in range(30):
        p = {"series_ticker": s, "status": "open", "limit": 1000}
        if cur: p["cursor"] = cur
        j = get("/markets", p); out += j.get("markets", []); cur = j.get("cursor")
        if not cur: break
        time.sleep(0.2)
    return out
args = sys.argv[1:]
pages = 0
if "--events-pages" in args:
    i = args.index("--events-pages"); pages = int(args[i + 1]); del args[i:i + 2]
SERIES = args[0].split(",") if args else []
snap = {"pulled_pt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "series": {}, "events_sample": []}
meta_cache = {}
def meta(s):
    if s not in meta_cache:
        try:
            m = get("/series/" + s).get("series", {})
            meta_cache[s] = {k: m.get(k) for k in ["ticker", "category", "fee_type", "fee_multiplier", "title"]}
        except Exception as e:
            meta_cache[s] = {"ticker": s, "error": str(e)}
        time.sleep(0.15)
    return meta_cache[s]
for s in SERIES:
    try: mk = series_markets(s)
    except Exception as e: mk = []; print("ERR", s, e)
    snap["series"][s] = {"meta": meta(s), "markets": [row(m) for m in mk]}
    print(s, len(mk), meta(s).get("fee_type"), flush=True)
    time.sleep(0.2)
cur = None
for pg in range(pages):
    p = {"status": "open", "limit": 200, "with_nested_markets": "true"}
    if cur: p["cursor"] = cur
    j = get("/events", p)
    for e in j.get("events", []):
        snap["events_sample"].append({"event_ticker": e.get("event_ticker"), "series_ticker": e.get("series_ticker"), "category": e.get("category"),
                                      "markets": [row(m) for m in e.get("markets", [])]})
    cur = j.get("cursor")
    if not cur: break
    time.sleep(0.25)
# fee metadata for event-sample series
for s in sorted({e["series_ticker"] for e in snap["events_sample"] if e["series_ticker"]}):
    meta(s)
snap["series_meta"] = meta_cache
fn = os.path.join(OUT, "kalshi_live_scan_" + time.strftime("%Y%m%d_%H%M") + ".json")
json.dump(snap, open(fn, "w"))
print("WROTE", fn, "events", len(snap["events_sample"]), "series_meta", len(meta_cache))
