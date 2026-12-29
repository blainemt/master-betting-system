#!/usr/bin/env python3
"""List NHL legs on the Dec 26 and Dec 27 ticket receipts using pre-bet fields only.

Reads data/real_bets/<date>_D2*.json. Only these leg fields are touched: ticker, side, title, start_utc,
kind, series and price fields captured before placement. Settlement and result fields are never read.
"""
import json, glob, os, sys, collections

ROOT = "/workspace/master-betting"
PRE = ("ticker", "side", "title", "start_utc", "kind", "series", "side_ask", "ask", "yes_ask", "no_ask", "yes_bid", "no_bid", "phase")
day = sys.argv[1]
seen = collections.defaultdict(list)
keys = set()
tickets = 0
for p in sorted(glob.glob(os.path.join(ROOT, "data/real_bets/%s_D2*.json" % day))):
    j = json.load(open(p))
    if not isinstance(j, dict):
        continue
    legs = j.get("legs") or []
    tag = j.get("tag") or os.path.basename(p)
    stake = j.get("stake")
    nh = []
    for l in legs:
        if not isinstance(l, dict):
            continue
        tk = l.get("ticker") or ""
        if "NHL" not in tk.split("-")[0]:
            continue
        keys |= set(l.keys())
        nh.append({k: l.get(k) for k in PRE if k in l})
    if nh:
        tickets += 1
        for x in nh:
            seen[(x["ticker"], x["side"])].append((tag, stake, x))
print("tickets with NHL legs:", tickets, "unique NHL legs:", len(seen))
print("leg keys:", sorted(keys))
for (tk, sd), v in sorted(seen.items(), key=lambda kv: -len(kv[1])):
    x = v[0][2]
    print(len(v), tk, sd, "|", x.get("title"), "|", x.get("start_utc"), "| side_ask", x.get("side_ask"), "| stake_sum", round(sum((s or 0) for _, s, _ in v), 2),
          "|", ",".join(sorted({t for t, _, _ in v}))[:150])
