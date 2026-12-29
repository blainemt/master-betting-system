#!/usr/bin/env python3
"""Mission 5: public unauthenticated Kalshi settled-market scan (read-only, no auth, bounded).
Reference price = hourly candle yes_bid/yes_ask close at a pre-resolution reference time (no lookahead):
  weather: close_time - 18h (approx 6am local day-of); sports game: open+? -> occurrence_datetime - 1h if present else close-6h.
"""
import json, time, urllib.request, urllib.parse, datetime as dt, sys
B="https://api.elections.kalshi.com/trade-api/v2"
T0=time.time(); BUDGET=float(sys.argv[1]) if len(sys.argv)>1 else 90
calls=0
def get(path, params):
    global calls
    if time.time()-T0>BUDGET: raise TimeoutError
    calls+=1
    u=B+path+"?"+urllib.parse.urlencode(params)
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research-readonly"}),timeout=20) as r:
                return json.loads(r.read())
        except Exception as e:
            time.sleep(1+k)
    return {}
def ts(s): return int(dt.datetime.fromisoformat(s.replace("Z","+00:00")).timestamp())
SERIES={"weather":["KXHIGHNY","KXHIGHCHI","KXHIGHMIA","KXHIGHAUS","KXHIGHLAX","KXHIGHDEN","KXHIGHPHIL","KXLOWNY","KXLOWCHI","KXLOWMIA","KXLOWAUS","KXLOWLAX","KXLOWDEN","KXLOWPHIL"],
        "sports":["KXNBAGAME","KXNHLGAME","KXNFLGAME","KXNBASPREAD","KXNHLTOTAL","KXNCAAMBGAME","KXNBATOTAL"]}
min_close=int(time.time())-21*86400
rows=[]
for cat,ss in SERIES.items():
    for s in ss:
        try:
            cur=None; mk=[]
            while True:
                p={"series_ticker":s,"status":"settled","limit":1000,"min_close_ts":min_close}
                if cur: p["cursor"]=cur
                j=get("/markets",p); mk+=j.get("markets",[]); cur=j.get("cursor")
                if not cur or not j.get("markets"): break
            mk=[m for m in mk if m.get("result") in ("yes","no")]
            # reference time
            for m in mk:
                c=ts(m["close_time"])
                if cat=="weather": m["_ref"]=c-18*3600
                else:
                    o=m.get("occurrence_datetime") or m.get("expected_expiration_time")
                    m["_ref"]=ts(o)-(5 if s=="KXNFLGAME" else 4)*3600  # occurrence_datetime = expected END of game; -4h/-5h = pre-tip
            for i in range(0,len(mk),50):
                chunk=mk[i:i+50]
                st=min(m["_ref"] for m in chunk)-7200; en=max(m["_ref"] for m in chunk)
                j=get("/markets/candlesticks",{"market_tickers":",".join(m["ticker"] for m in chunk),"start_ts":st,"end_ts":en,"period_interval":60})
                cmap={x.get("market_ticker",x.get("ticker")):x.get("candlesticks",[]) for x in j.get("markets",[])}
                if not cmap and j.get("markets"):
                    cmap={m["ticker"]:x.get("candlesticks",[]) for m,x in zip(chunk,j["markets"])}
                for m in chunk:
                    cs=[k for k in cmap.get(m["ticker"],[]) if k["end_period_ts"]<=m["_ref"]]
                    if not cs: continue
                    k=cs[-1]
                    try:
                        yb=float(k["yes_bid"]["close_dollars"]); ya=float(k["yes_ask"]["close_dollars"])
                    except Exception: continue
                    rows.append({"cat":cat,"series":s,"ticker":m["ticker"],"event":m["event_ticker"],"ref_ts":m["_ref"],"candle_ts":k["end_period_ts"],
                                 "close_ts":ts(m["close_time"]),"yes_bid":yb,"yes_ask":ya,"vol":float(k.get("volume_fp") or 0),"result":m["result"]})
            print(s,len(mk),len(rows),calls,round(time.time()-T0,1),flush=True)
        except TimeoutError:
            print("budget hit",s); break
json.dump({"generated":dt.datetime.now().isoformat(),"calls":calls,"secs":round(time.time()-T0,1),"rows":rows},open(sys.path[0]+"/kalshi_settled_scan.json","w"))
print("done",len(rows),calls)
