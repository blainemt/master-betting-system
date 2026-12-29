#!/usr/bin/env python3
"""Fetch open Kalshi prop markets for 2026-11-27 (tickers use 26NOV27)."""
import json, urllib.request, time, urllib.parse

B = "https://api.elections.kalshi.com/trade-api/v2"

def get(u):
    err = None
    for _ in range(4):
        try:
            return json.load(urllib.request.urlopen(
                urllib.request.Request(u, headers={"Accept": "application/json"}),
                timeout=30,
            ))
        except Exception as e:
            time.sleep(2)
            err = e
    raise err

S = [
    "KXNFLPASSYDS", "KXNFLRSHYDS", "KXNFLRECYDS", "KXNFLREC",
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT",
    "KXNHLPTS", "KXNHLSOG", "KXNHLSHOTS",
]
TAGS = ("-26NOV27", "-27NOV26")  # primary is 26NOV27; keep alt typo-guard
out = []
for s in S:
    cur = None
    n = 0
    while True:
        q = dict(series_ticker=s, status="open", limit=1000)
        if cur:
            q["cursor"] = cur
        d = get(B + "/markets?" + urllib.parse.urlencode(q))
        for m in d.get("markets", []):
            et = m.get("event_ticker") or ""
            if any(x in et for x in TAGS):
                out.append(m)
                n += 1
        cur = d.get("cursor")
        if not cur or not d.get("markets"):
            break
    print(s, n, flush=True)

json.dump(out, open("markets_raw.json", "w"))
print("total", len(out))
