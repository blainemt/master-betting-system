"""Analyze real fill-conditioned maker outcomes from public Kalshi trade prints.
Resting order posted at pre-tip snapshot time quote_ts at the side's bid (or 1c/2c behind = Avellaneda-Stoikov-style shading).
YES bid b fills when a later print has taker_side=='no' and yes_price <= b-shade (touch) / < b-shade (through).
NO bid fills when a later print has taker_side=='yes' and yes_price >= (1-b)+shade (touch) / > (through).
Windows: 'pretip' (print time <= tip, cancel at tip) and 'rest' (order rests until close, incl. in-game)."""
import json, pandas as pd, numpy as np, os, sys, datetime as dt
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); from common import *
S=pd.read_parquet(H+"/m1_fill_sample.parquet"); TR=json.load(open(H+"/m1_fill_trades.json"))
print("calls",TR["calls"],"secs",TR["secs"]); TR=TR["trades"]
def tsx(s): return dt.datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()
recs=[]
for r in S.itertuples():
    if r.ticker not in TR: continue
    tr=[(tsx(t),p,s,c) for t,p,s,c in TR[r.ticker] if tsx(t)>r.quote_ts]
    tr.sort()
    for shade in (0,0.01,0.02):
        for window in ("pretip","rest"):
            for mode in ("touch","through"):
                fill=None
                for t,p,s,c in tr:
                    if window=="pretip" and t>r.tip: break
                    if r.side=="YES":
                        lvl=r.bid_s-shade; ok=(s=="no") and (p<=lvl+1e-9 if mode=="touch" else p<lvl-1e-9)
                    else:
                        lvl=1-(r.bid_s-shade); ok=(s=="yes") and (p>=lvl-1e-9 if mode=="touch" else p>lvl+1e-9)
                    if ok: fill=(t,p,c); break
                recs.append(dict(cell=r.cell,ticker=r.ticker,gid=r.gid,date=str(r.gamedate.date()),side=r.side,price=round(r.bid_s-shade,4),hit=r.hit,shade=shade,window=window,mode=mode,
                    filled=fill is not None,fill_ts=fill[0] if fill else None,fill_print=fill[1] if fill else None,quote_ts=r.quote_ts,tip=r.tip,ask=r.ask_s,n_prints=len(tr)))
F=pd.DataFrame(recs); F.to_parquet(H+"/m1_fill_audit_rows.parquet")
rows=[]
for (cell,shade,window,mode),g in F.groupby(["cell","shade","window","mode"]):
    f=g[g.filled & (g.price>=0.01)]
    r=dict(cell=cell,shade=shade,window=window,mode=mode,n=len(g),fill_rate=g.filled.mean(),hit_all=g.hit.mean(),n_filled=len(f),
           hit_filled=f.hit.mean() if len(f) else np.nan, avg_price=f.price.mean() if len(f) else np.nan)
    if len(f)>=30:
        for rate,lab in ((0.0,"fee0"),(0.0175,"fee175")):
            m,lo,hi,p=cluster_ci(roi_rows(f.price,f.hit,rate),f.gid,B=1000); r[f"roi_{lab}"]=m; r[f"lo_{lab}"]=lo; r[f"hi_{lab}"]=hi; r[f"p_{lab}"]=p
        r["edge_pp_filled"]=100*(f.hit.mean()-f.price.mean())
    rows.append(r)
R=pd.DataFrame(rows); R.to_csv(H+"/m1_fill_audit_cells.csv",index=False)
pd.set_option("display.width",260)
print(R[(R["mode"]=="through")].round(4).to_string(index=False))
print(R[(R["mode"]=="touch")&(R.shade==0)].round(4).to_string(index=False))
# time-to-tip: hit rate of fills before tip vs in-game
g=F[(F["mode"]=="touch")&(F.shade==0)&(F.window=="rest")&F.filled]
g=g.assign(ingame=g.fill_ts>g.tip)
print(g.groupby(["cell","ingame"]).agg(n=("hit","size"),hit=("hit","mean"),price=("price","mean")).round(4).to_string())
