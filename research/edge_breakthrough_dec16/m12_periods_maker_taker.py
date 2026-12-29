"""Mission 1+2 on REAL Kalshi period-market books (pre-tip bid/ask snapshot, Dec 2026, settled results).
Strategies: taker YES@ask, taker NO@(1-bid); maker YES@bid, maker NO@(1-ask) with fee 0 (standard) or 0.0175 (maker-fee series),
adverse-selection stress k: winners fill with prob (1-k), losers always fill (weights)."""
import pandas as pd, numpy as np, json, os, sys
sys.path.insert(0,os.path.dirname(__file__)); from common import *
H=os.path.dirname(__file__)
d=pd.read_parquet(H+"/periods_dataset.parquet")
d=d[(d.ask-d.bid)<=0.10].copy()
d["gid"]=d.event.str.split("-").str[1]
legs=[]
for side in ("YES","NO"):
    x=d.copy(); x["side"]=side
    if side=="YES": x["ask_s"]=x.ask; x["bid_s"]=x.bid; x["hit"]=x.y
    else: x["ask_s"]=1-x.bid; x["bid_s"]=1-x.ask; x["hit"]=1-x.y
    legs.append(x)
L=pd.concat(legs); L=L[(L.bid_s>=0.01)&(L.ask_s<=0.99)]
bands=[0,.1,.2,.4,.6,.8,.9,1.0]
L["band"]=pd.cut(L.ask_s,bands).astype(str)
L.to_parquet(H+"/periods_legs.parquet")
out=[]
def ev(g,price,rate,k,label):
    w=np.where(g.hit==1,1-k,1.0)
    r=roi_rows(price,g.hit,rate)
    m,lo,hi,p=cluster_ci(r,g.gid,weights=w,B=1000)
    return dict(n=len(g),games=g.gid.nunique(),dates=g.gamedate.nunique(),hit=float(g.hit.mean()),avg_price=float(np.mean(price)),roi=m,lo=lo,hi=hi,p=p,variant=label)
for keys,g in L.groupby(["sport","mtype","side","band"]):
    if len(g)<100: continue
    base=dict(zip(["sport","mtype","side","band"],keys))
    out.append({**base,**ev(g,g.ask_s,0.07,0,"taker_ask")})
    for k in (0,.25,.5):
        out.append({**base,**ev(g,g.bid_s,0.0,k,f"maker_bid_fee0_as{int(k*100)}")})
        out.append({**base,**ev(g,g.bid_s,0.0175,k,f"maker_bid_fee1.75_as{int(k*100)}")})
R=pd.DataFrame(out); R["q_bh"]=bh(R.p.values)
R.to_csv(H+"/m12_periods_cells.csv",index=False)
# period vs full-game style comparison: calibration of mid by family
L["mid"]=(L.ask_s+L.bid_s)/2
cal=L.groupby(["sport","period","mtype","side"]).apply(lambda g: pd.Series(dict(n=len(g),hit=g.hit.mean(),mid=g.mid.mean(),ask=g.ask_s.mean(),
      taker_roi=roi_rows(g.ask_s,g.hit).mean(), maker0_roi=roi_rows(g.bid_s,g.hit,0.0).mean()))).reset_index()
cal.to_csv(H+"/m2_period_family_calibration.csv",index=False)
pd.set_option("display.width",250)
for v in ["taker_ask","maker_bid_fee0_as0","maker_bid_fee0_as25","maker_bid_fee0_as50"]:
    s=R[R.variant==v].sort_values("lo",ascending=False).head(8)
    print("==",v); print(s[["sport","mtype","side","band","n","games","dates","hit","avg_price","roi","lo","hi","q_bh"]].round(4).to_string(index=False))
print("cells with lo>0 by variant:",R[R.lo>0].groupby("variant").size().to_dict())
print("pooled: ")
for v,price,rate in [("taker",L.ask_s,0.07),("maker0",L.bid_s,0.0)]:
    print(v, [round(x,4) for x in cluster_ci(roi_rows(price,L.hit,rate),L.gid,B=500)[:3]])
