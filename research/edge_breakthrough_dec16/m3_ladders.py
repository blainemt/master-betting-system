"""Mission 3: Breeden-Litzenberger style ladder scan on REAL Kalshi bid/ask (period totals/spreads/team totals, Dec 2026)
+ Kalshi player-prop ladders in fs_parlay_forward_legs (asks only).
(a) monotonicity / negative-bin arbitrage from bids+asks (never mids), after exact taker fees.
(b) leave-one-strike-out smooth ladder fair (logistic in strike fitted to other strikes' mids, same timestamp => no lookahead);
    trade strikes where fair beats the executable price by > fee + margin."""
import pandas as pd, numpy as np, os, sys, json, re
from scipy.optimize import least_squares
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); from common import *
d=pd.read_parquet(H+"/periods_dataset.parquet")
d=d[d.mtype.isin(["TOTAL","SPREAD","TEAMTOTAL"])&d.strike.notna()].copy()
d["team"]=np.where(d.mtype=="TOTAL","",d.suffix.str.extract(r"^([A-Z]+)")[0].fillna(""))
d["ladder"]=d.event+"|"+d.team
d["gid"]=d.event.str.split("-").str[1]
arbs=[]; trades=[]
for lid,g in d.groupby("ladder"):
    g=g.sort_values("strike")
    if len(g)<3: continue
    b=g.bid.values; a=g.ask.values; k=g.strike.values; y=g.y.values
    # (a) arbitrage pairs: k_i<k_j, bid_j > ask_i  -> buy YES_i @ask_i, NO_j @(1-bid_j)
    for i in range(len(g)):
        for jx in range(i+1,len(g)):
            if b[jx]>a[i]:
                cost=a[i]+(1-b[jx]); f=float(fee(a[i])+fee(1-b[jx]))
                pay=y[i]+(1-y[jx])
                arbs.append(dict(ladder=lid,k_lo=k[i],k_hi=k[jx],ask_lo=a[i],bid_hi=b[jx],gross=1-cost,net_taker=1-cost-f,realized=pay-cost-f))
    # (b) LOO smooth fair
    mid=(a+b)/2; wts=1/np.maximum(a-b,0.01)
    good=(a-b)<=0.10
    for i in range(len(g)):
        m=good.copy(); m[i]=False
        if m.sum()<3: continue
        kk=k[m]; mm=np.clip(mid[m],0.005,0.995); ww=wts[m]
        def res(p): return ww*(1/(1+np.exp(-(p[0]-kk)/max(abs(p[1]),0.3)))-mm)
        p0=[np.interp(0.5,mm[::-1],kk[::-1]) if mm.max()>0.5>mm.min() else kk.mean(), max(np.std(kk)/2,1.0)]
        try: sol=least_squares(res,p0)
        except Exception: continue
        fair=1/(1+np.exp(-(sol.x[0]-k[i])/max(abs(sol.x[1]),0.3)))
        trades.append(dict(ladder=lid,gid=g.gid.iloc[0],date=g.gamedate.iloc[0],mtype=g.mtype.iloc[0],period=g.period.iloc[0],sport=g.sport.iloc[0],
            strike=k[i],bid=b[i],ask=a[i],y=y[i],fair=fair,n_strikes=int(m.sum())))
A=pd.DataFrame(arbs); T=pd.DataFrame(trades)
A.to_csv(H+"/m3_arb_pairs.csv",index=False); T.to_parquet(H+"/m3_loo_fair.parquet")
print("ladders",d.ladder.nunique(),"arb pairs (bid_hi>ask_lo):",len(A), "net>0 after taker fees:",int((A.net_taker>0).sum()) if len(A) else 0)
if len(A): print(A.sort_values("net_taker",ascending=False).head(10).round(3).to_string(index=False)); print("realized sum net",A.realized.sum().round(3))
# trading rule on LOO fair
out=[]
for side in ("YES","NO"):
    x=T.copy()
    if side=="YES": x["price"]=x.ask; x["p_model"]=x.fair; x["hit"]=x.y; x["bidp"]=x.bid
    else: x["price"]=1-x.bid; x["p_model"]=1-x.fair; x["hit"]=1-x.y; x["bidp"]=1-x.ask
    x["side"]=side; out.append(x)
X=pd.concat(out); X=X[(X.price>0.02)&(X.price<0.98)]
X["edge_taker"]=X.p_model-X.price-fee(X.price)
X["edge_maker"]=X.p_model-X.bidp
X.to_parquet(H+"/m3_loo_legs.parquet")
res=[]
for thr in (0.0,0.02,0.04):
    for liq in ("taker","maker"):
        s=X[X["edge_"+liq]>thr]
        if len(s)<50: continue
        pr=s.price if liq=="taker" else s.bidp
        for k_as in ((0,) if liq=="taker" else (0,.25,.5)):
            w=np.where(s.hit==1,1-k_as,1.0)
            m,lo,hi,p=cluster_ci(roi_rows(pr,s.hit,0.07 if liq=="taker" else 0.0),s.gid,weights=w,B=1000)
            res.append(dict(thr=thr,liq=liq,adverse=k_as,n=len(s),games=s.gid.nunique(),hit=s.hit.mean(),p_model=s.p_model.mean(),price=pr.mean(),roi=m,lo=lo,hi=hi,p=p))
R=pd.DataFrame(res); print(R.round(4).to_string(index=False)); R.to_csv(H+"/m3_loo_results.csv",index=False)
print("Brier LOO fair vs mid (YES side):", np.mean((T.fair-T.y)**2).round(5), np.mean(((T.ask+T.bid)/2-T.y)**2).round(5))
# props ladders (forward legs, asks only): arb if YES_ask(k_lo)+NO_ask(k_hi)<1
f=pd.read_parquet("/workspace/master-betting/research/freebuff_runs/fs_parlay_forward_legs.parquet")
f=f[f.sport=="NBA"]
pa=[]
for key,g in f.groupby(["gid","player_key","market"]):
    ys=g[g.side=="YES"].set_index("line").ask; ns=g[g.side=="NO"].set_index("line").ask
    for klo,ya in ys.items():
        for khi,na in ns.items():
            if khi>=klo and ya+na<1: pa.append(dict(gid=key[0],player=key[1],market=key[2],k_lo=klo,k_hi=khi,yes_ask=ya,no_ask=na,net=1-ya-na-float(fee(ya)+fee(na))))
    # monotonic violations within side
    for side,s in (("YES",ys),("NO",ns)):
        s=s.sort_index()
pa=pd.DataFrame(pa); print("prop ladder cross-side arbs:",len(pa), "net>0:",int((pa.net>0).sum()) if len(pa) else 0)
mono=0; tot=0
for key,g in f.groupby(["gid","player_key","market","side"]):
    s=g.sort_values("line"); 
    if len(s)<2: continue
    dif=np.diff(s.ask.values); tot+=len(dif)
    mono+= int((dif>0).sum()) if key[3]=="YES" else int((dif<0).sum())
print("prop same-side monotonicity violations (ask ordering):",mono,"of",tot)
json.dump(dict(period_ladders=int(d.ladder.nunique()),arb_pairs=len(A),arb_net_pos=int((A.net_taker>0).sum()) if len(A) else 0,
   loo=R.round(5).to_dict("records"),prop_cross_arbs=len(pa),prop_mono_viol=mono,prop_pairs=tot),open(H+"/m3_summary.json","w"),indent=1)
