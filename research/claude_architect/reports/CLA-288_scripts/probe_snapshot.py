#!/usr/bin/env python3
"""One-off probe: print the shape of the Dec 26 weekend-football Kalshi snapshot files (read-only)."""
import glob
import json
import collections
import re

ROOT = "/workspace/master-betting/data/raw/weekend_football/20261226T1820/"
cnt = collections.Counter()
example = {}
for f in sorted(glob.glob(ROOT + "*.json")):
    d = json.load(open(f))
    url = d.get("url", "")
    host = re.sub(r"https?://([^/]+)/.*", r"\1", url)
    m = re.search(r"series_ticker=([A-Z0-9]+)", url)
    key = (host, m.group(1) if m else None)
    cnt[key] += 1
    if key not in example:
        example[key] = (url, d)
for k, v in cnt.most_common():
    print(v, k)
for k, (url, d) in example.items():
    if "kalshi" not in k[0]:
        continue
    print("=====", k, url[:200])
    data = d["data"]
    print(type(data), list(data.keys()) if isinstance(data, dict) else len(data))
    mk = data.get("markets") if isinstance(data, dict) else None
    if mk:
        print(len(mk))
        m0 = mk[0]
        print({kk: m0[kk] for kk in m0 if kk in ("ticker", "event_ticker", "floor_strike", "yes_bid_dollars", "yes_ask_dollars",
                                                "no_bid_dollars", "no_ask_dollars", "title", "yes_sub_title", "subtitle",
                                                "strike_type", "status", "close_time", "expected_expiration_time",
                                                "occurrence_datetime", "last_price_dollars", "volume", "open_interest")})
