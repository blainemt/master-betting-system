"""Mission 1 fill audit: pull PUBLIC Kalshi trade prints (unauthenticated, read-only) for a stratified sample of
period-market tickers, to test whether resting maker orders at the pre-tip snapshot bid would actually fill and
what the fill-conditioned hit rate is (true adverse selection, no assumptions)."""
import json, time, urllib.request, urllib.parse, pandas as pd, os, sys
H=os.path.dirname(os.path.abspath(__file__)); B="https://api.elections.kalshi.com/trade-api/v2"
BUDGET=float(sys.argv[1]) if len(sys.argv)>1 else 300; T0=time.time()
L=pd.read_parquet(H+"/periods_legs.parquet")
cells=[("NBA","SPREAD","YES","(0.0, 0.1]"),("NBA","WINNER","YES","(0.0, 0.1]"),("NBA","TOTAL","NO","(0.0, 0.1]"),
       ("NBA","SPREAD","YES","(0.1, 0.2]"),("NHL","SPREAD","YES","(0.1, 0.2]"),("NBA","TOTAL","NO","(0.9, 1.0]"),("NBA","SPREAD","NO","(0.9, 1.0]"),
       ("NBA","TOTAL","YES","(0.4, 0.6]")]
samp=[]
for c in cells:
    g=L[(L.sport==c[0])&(L.mtype==c[1])&(L.side==c[2])&(L.band==c[3])]
    samp.append(g.sample(min(150,len(g)),random_state=17).assign(cell="|".join(c)))
S=pd.concat(samp)
import random; tickers=sorted(S.ticker.unique()); random.Random(5).shuffle(tickers); out={}; calls=0
def get(p):
    global calls; calls+=1
    u=B+"/markets/trades?"+urllib.parse.urlencode(p)
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research-readonly"}),timeout=20) as r: return json.loads(r.read())
        except Exception: time.sleep(1+k)
    return {}
for i,t in enumerate(tickers):
    if time.time()-T0>BUDGET: print("budget hit at",i); break
    tr=[]; cur=None
    for _ in range(6):
        p={"ticker":t,"limit":1000}
        if cur: p["cursor"]=cur
        j=get(p); tr+=[(x["created_time"],float(x["yes_price_dollars"]),x["taker_side"],float(x["count_fp"])) for x in j.get("trades",[])]
        cur=j.get("cursor")
        if not cur: break
        time.sleep(0.05)
    out[t]=tr; time.sleep(0.08)
    if i%100==0: print(i,calls,round(time.time()-T0),flush=True)
S.to_parquet(H+"/m1_fill_sample.parquet")
json.dump({"calls":calls,"secs":round(time.time()-T0),"trades":out},open(H+"/m1_fill_trades.json","w"))
print("done",len(out),calls)
