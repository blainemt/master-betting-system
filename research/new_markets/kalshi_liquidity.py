#!/usr/bin/env python3
"""Snapshot liquidity of open markets per Kalshi series (public read-only API)."""
import json, sys, time, urllib.request, urllib.parse, statistics as st
B = "https://api.elections.kalshi.com/trade-api/v2"
def get(path, p):
    for i in range(5):
        try:
            with urllib.request.urlopen(B + path + "?" + urllib.parse.urlencode(p), timeout=30) as r: return json.load(r)
        except Exception: time.sleep(3 * (i + 1))
    return {}
print("series|open_mkts|events|med_spread_c|share_spread<=2c|med_vol|sum_vol|sum_oi|sum_vol24h")
for s in sys.argv[1:]:
    mk = []; cur = None
    while True:
        p = {"series_ticker": s, "status": "open", "limit": 1000}
        if cur: p["cursor"] = cur
        d = get("/markets", p); mk += d.get("markets", []); cur = d.get("cursor")
        if not cur or not d.get("markets"): break
    f = lambda m, k: float(m.get(k) or 0)
    sp = [round(100 * (f(m, "yes_ask_dollars") - f(m, "yes_bid_dollars"))) for m in mk if 0 < f(m, "yes_bid_dollars") and f(m, "yes_ask_dollars") < 1]
    vol = [f(m, "volume_fp") for m in mk]
    print(f"{s}|{len(mk)}|{len({m['event_ticker'] for m in mk})}|{st.median(sp) if sp else 'na'}|{(sum(x<=2 for x in sp)/len(sp)) if sp else 0:.2f}|{st.median(vol) if vol else 0:.0f}|{sum(vol):.0f}|{sum(f(m,'open_interest_fp') for m in mk):.0f}|{sum(f(m,'volume_24h_fp') for m in mk):.0f}", flush=True)
    time.sleep(0.2)
