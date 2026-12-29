import pandas as pd,numpy as np,json,math
df=pd.read_csv('kalshi_nhl_spread_2026_study.csv')
def fee1(p): return math.ceil(0.07*p*(1-p)*100-1e-9)/100   # 1-contract taker fee rounded up to cent
def summarize(x,askcol,hitcol):
    a=x[askcol]; h=x[hitcol]
    cost=a+a.map(fee1)
    pnl=h-cost
    return dict(n=int(len(x)),hit=round(h.mean(),4),mean_ask=round(a.mean(),4),mean_cost_incl_fee=round(cost.mean(),4),
                roi_per_dollar=round((pnl/cost).mean(),4), pnl_per_contract=round(pnl.mean(),4),
                implied_mid=round(((x.fav_plus15_no_ask+x.fav_plus15_no_bid)/2).mean(),4) if askcol=='fav_plus15_no_ask' else None)
out={}
out['all']=summarize(df,'fav_plus15_no_ask','fav_plus15_hit')
df['dog_plus15_hit']=(df.fav_margin<=1).astype(int)
for lo,hi in [(0.70,0.75),(0.75,0.80),(0.80,0.85),(0.85,0.88),(0.88,0.93)]:
    x=df[(df.fav_plus15_no_ask>=lo)&(df.fav_plus15_no_ask<hi)]
    if len(x): out[f'ask_{lo}-{hi}']=summarize(x,'fav_plus15_no_ask','fav_plus15_hit')
for lo,hi in [(0.5,0.55),(0.55,0.6),(0.6,0.65),(0.65,0.7),(0.7,1.0)]:
    x=df[(df.p_fav_ml_mid>=lo)&(df.p_fav_ml_mid<hi)]
    if len(x): out[f'pfav_{lo}-{hi}']=summarize(x,'fav_plus15_no_ask','fav_plus15_hit')
for m,x in df.groupby(df.date.str[:7]): out[f'month_{m}']=summarize(x,'fav_plus15_no_ask','fav_plus15_hit')
# favorite losses breakdown
L=df[df.fav_margin<0]
out['fav_losses']=dict(n=len(L),by1=round((L.fav_margin==-1).mean(),4),by2=round((L.fav_margin==-2).mean(),4),by3plus=round((L.fav_margin<=-3).mean(),4),ot_so=round(L.last_period.isin(['OT','SO']).mean(),4))
Lr=L[~L.last_period.isin(['OT','SO'])]
out['fav_reg_losses']=dict(n=len(Lr),by1=round((Lr.fav_margin==-1).mean(),4),by2=round((Lr.fav_margin==-2).mean(),4),by3plus=round((Lr.fav_margin<=-3).mean(),4))
D=df[df.fav_margin>0]; Dr=D[~D.last_period.isin(['OT','SO'])]
out['dog_losses']=dict(n=len(D),by1=round((D.fav_margin==1).mean(),4),by2=round((D.fav_margin==2).mean(),4),by3plus=round((D.fav_margin>=3).mean(),4),ot_so=round(D.last_period.isin(['OT','SO']).mean(),4))
out['dog_reg_losses']=dict(n=len(Dr),by1=round((Dr.fav_margin==1).mean(),4),by2=round((Dr.fav_margin==2).mean(),4),by3plus=round((Dr.fav_margin>=3).mean(),4))
out['ot_so_share']=round(df.last_period.isin(['OT','SO']).mean(),4)
out['fav_lost_in_ot_so']=int(((df.fav_margin==-1)&df.last_period.isin(['OT','SO'])).sum())
# bootstrap CI on hit minus cost
rng=np.random.default_rng(7)
a=df.fav_plus15_no_ask; cost=(a+a.map(fee1)).values; h=df.fav_plus15_hit.values
bs=[ (h[i]-cost[i]).mean() for i in (rng.integers(0,len(h),len(h)) for _ in range(4000))]
out['pnl_per_contract_ci95']=[round(float(np.percentile(bs,2.5)),4),round(float(np.percentile(bs,97.5)),4)]
bh=[h[i].mean() for i in (rng.integers(0,len(h),len(h)) for _ in range(4000))]
out['hit_ci95']=[round(float(np.percentile(bh,2.5)),4),round(float(np.percentile(bh,97.5)),4)]
json.dump(out,open('kalshi_nhl_spread_2026_summary.json','w'),indent=1)
for k,v in out.items(): print(k,v)
