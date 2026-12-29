#!/usr/bin/env python3
"""Pillar 1 empirical check: realized maker vs taker returns on SETTLED Kalshi markets from the public trade tape.
Public keyless GETs only (/series, /markets?status=settled, /markets/trades). No auth, orders, RFQs, or DBs.
Each trade has taker_side; the maker is the other side. Per-contract returns at settlement:
  taker: 1{taker side wins} - price_taker - 0.07*p*(1-p)
  maker: 1{maker side wins} - price_maker - maker_rate*p*(1-p)  (maker_rate 0.0175 if series fee_type == quadratic_with_maker_fees else 0)
Usage: python3 maker_taker_trades.py SERIES1,SERIES2 [--per-series K] [--max-markets M]"""
import json, sys, time, urllib.request, urllib.parse, os, random, hashlib
BASE = "https://api.elections.kalshi.com/trade-api/v2"
OUT = os.path.dirname(os.path.abspath(__file__))
def get(path, params=None, tries=5):
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "edge-scout-research/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(2.5 * (i + 1))
def fl(v):
    try: return float(v)
    except Exception: return None
args = sys.argv[1:]
K, M = 150, 3000
if "--per-series" in args: i = args.index("--per-series"); K = int(args[i+1]); del args[i:i+2]
if "--max-markets" in args: i = args.index("--max-markets"); M = int(args[i+1]); del args[i:i+2]
SERIES = args[0].split(",")
rows = []; summary = {}
for s in SERIES:
    try: ft = get("/series/" + s).get("series", {}).get("fee_type")
    except Exception: ft = None
    mk, cur = [], None
    while len(mk) < M:
        p = {"series_ticker": s, "status": "settled", "limit": 1000}
        if cur: p["cursor"] = cur
        try: j = get("/markets", p)
        except Exception as e: print("ERR markets", s, e); break
        mk += j.get("markets", []); cur = j.get("cursor")
        if not cur: break
        time.sleep(0.2)
    mk = [m for m in mk if m.get("result") in ("yes", "no") and (fl(m.get("volume_fp")) or 0) > 0]
    mk.sort(key=lambda m: hashlib.md5(m["ticker"].encode()).hexdigest())
    pick = mk[:K]
    ntr = 0
    for m in pick:
        cur = None
        for _ in range(3):
            p = {"ticker": m["ticker"], "limit": 1000}
            if cur: p["cursor"] = cur
            try: j = get("/markets/trades", p)
            except Exception as e: print("ERR trades", m["ticker"], e); break
            for t in j.get("trades", []):
                yp = fl(t.get("yes_price_dollars"))
                if yp is None and t.get("yes_price") is not None: yp = float(t["yes_price"]) / 100
                cnt = fl(t.get("count_fp")) or fl(t.get("count")) or 0
                rows.append({"series": s, "fee_type": ft, "ticker": m["ticker"], "event": m.get("event_ticker"), "close_time": m.get("close_time"),
                             "result": m["result"], "ts": t.get("created_time"), "yes_price": yp, "count": cnt, "taker_side": t.get("taker_side")})
                ntr += 1
            cur = j.get("cursor")
            if not cur: break
            time.sleep(0.12)
        time.sleep(0.1)
    summary[s] = {"fee_type": ft, "settled_markets_with_volume": len(mk), "sampled_markets": len(pick), "trades": ntr,
                  "close_min": min((m.get("close_time") or "") for m in pick) if pick else None, "close_max": max((m.get("close_time") or "") for m in pick) if pick else None}
    print(s, summary[s], flush=True)
    with open(os.path.join(OUT, "maker_taker_trades_partial.jsonl"), "a") as pf:
        for r in rows:
            if r["series"] == s: pf.write(json.dumps(r) + "\n")
fn = os.path.join(OUT, "maker_taker_trades_" + time.strftime("%Y%m%d_%H%M") + ".jsonl")
with open(fn, "w") as f:
    for r in rows: f.write(json.dumps(r) + "\n")
json.dump(summary, open(fn.replace(".jsonl", "_pull.json"), "w"), indent=1)
print("WROTE", fn, len(rows))
