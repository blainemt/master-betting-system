#!/usr/bin/env python3
"""Sweep 21b: real taker prints around T-6h for Edge Scout's logged tennis legs (no book snapshots are logged).
Read-only public GET /markets/trades. Window = snapshot_target +-60 min. Fav-side buy = taker YES on the fav market or
taker NO on the other market (same payoff). Counts contracts printed at or below the logged candle ask. Outcomes not read."""
import json, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
B = "https://api.elections.kalshi.com/trade-api/v2"
LEGS = "/workspace/master-betting/research/edge_scout/new_markets/tennis_heavyfav_legs.jsonl"
def get(path, params=None):
    url = B + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for i in range(4):
        try:
            time.sleep(0.35)
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-research"}), timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(2 * (i + 1))
    return {}
def ts(s): return datetime.fromisoformat(s).timestamp()
out = []
for l in open(LEGS):
    r = json.loads(l)
    ev = get(f"/events/{r['event']}")
    tks = [m["ticker"] for m in ev.get("markets", [])]
    dog = [t for t in tks if t != r["ticker"]]
    s0 = ts(r["snapshot_target_utc"])
    lo, hi = int(s0 - 3600), int(s0 + 3600)
    prints = []
    for tk in [r["ticker"]] + dog:
        cur = None
        for _ in range(20):
            p = {"ticker": tk, "min_ts": lo, "max_ts": hi, "limit": 1000}
            if cur: p["cursor"] = cur
            d = get("/markets/trades", p)
            for t in d.get("trades", []):
                favbuy = (tk == r["ticker"] and t["taker_side"] == "yes") or (tk != r["ticker"] and t["taker_side"] == "no")
                price = float(t["yes_price_dollars"]) if tk == r["ticker"] else float(t["no_price_dollars"])  # fav-equivalent price
                if tk != r["ticker"]: price = float(t["no_price_dollars"])
                prints.append(dict(tk=tk, favbuy=favbuy, fav_price=price if favbuy else None, count=float(t["count_fp"]), t=t["created_time"]))
            cur = d.get("cursor")
            if not cur or not d.get("trades"): break
    fb = [x for x in prints if x["favbuy"]]
    out.append(dict(event=r["event"], tier=r["tier"], fav=r["ticker"], other=dog, logged_ask=r["ask"], logged_bid=r["bid"],
                    snapshot_target_utc=r["snapshot_target_utc"], n_prints_window=len(prints),
                    favbuy_contracts=round(sum(x["count"] for x in fb), 2),
                    favbuy_contracts_at_or_below_ask=round(sum(x["count"] for x in fb if x["fav_price"] <= r["ask"] + 1e-9), 2),
                    favbuy_usd_at_or_below_ask=round(sum(x["count"] * x["fav_price"] for x in fb if x["fav_price"] <= r["ask"] + 1e-9), 2),
                    favbuy_min_price=min((x["fav_price"] for x in fb), default=None), favbuy_max_price=max((x["fav_price"] for x in fb), default=None),
                    largest_single_favbuy_print=max((x["count"] for x in fb), default=0)))
json.dump(out, open(sys.argv[1], "w"), indent=1)
for o in out: print({k: o[k] for k in ("event", "logged_ask", "n_prints_window", "favbuy_contracts", "favbuy_contracts_at_or_below_ask", "favbuy_usd_at_or_below_ask", "favbuy_min_price", "favbuy_max_price", "largest_single_favbuy_print")})
