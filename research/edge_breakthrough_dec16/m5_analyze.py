import json, pandas as pd, numpy as np, os, sys
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); from common import *
j=json.load(open(H+"/kalshi_settled_scan.json")); d=pd.DataFrame(j["rows"])
d["y"]=(d.result=="yes").astype(int); d=d[(d.yes_ask-d.yes_bid<=0.10)&(d.yes_ask>0)&(d.yes_bid<1)]
print("rows",len(d),"calls",j["calls"],"secs",j["secs"]); print(d.groupby(["cat","series"]).size().to_string())
print("hours from ref to close (sports):",((d.close_ts-d.ref_ts)/3600).groupby(d.cat).describe().round(1).to_string())
legs=[]
for side in ("YES","NO"):
    x=d.copy(); x["side"]=side
    x["ask_s"]=x.yes_ask if side=="YES" else 1-x.yes_bid; x["bid_s"]=x.yes_bid if side=="YES" else 1-x.yes_ask
    x["hit"]=x.y if side=="YES" else 1-x.y; legs.append(x)
L=pd.concat(legs); L=L[(L.ask_s<=0.99)&(L.ask_s>=0.01)]
L["dec"]=pd.cut(L.ask_s,[0,.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,.95,1]).astype(str)
L["gid"]=L.event
rows=[]
for (c,s,b),g in L.groupby(["cat","side","dec"]):
    if len(g)<40: continue
    rt=roi_rows(g.ask_s,g.hit,0.07); rm=roi_rows(g.bid_s,g.hit,0.0)
    m,lo,hi,p=cluster_ci(rt,g.gid,B=1000); mm,mlo,mhi,mp=cluster_ci(rm,g.gid,B=1000)
    rows.append(dict(cat=c,side=s,band=b,n=len(g),events=g.gid.nunique(),hit=g.hit.mean(),ask=g.ask_s.mean(),mid=((g.ask_s+g.bid_s)/2).mean(),
        hit_minus_ask_pp=100*(g.hit.mean()-g.ask_s.mean()),taker_roi=m,taker_lo=lo,taker_hi=hi,taker_p=p,maker_roi_100fill=mm,maker_lo=mlo,maker_hi=mhi))
R=pd.DataFrame(rows); R["taker_q_bh"]=bh(R.taker_p.values)
R.to_csv(H+"/m5_settled_deciles.csv",index=False)
pd.set_option("display.width",250); print(R.round(3).to_string(index=False))
json.dump({"n_rows":len(d),"cells":R.round(5).to_dict("records")},open(H+"/m5_summary.json","w"),indent=1)
