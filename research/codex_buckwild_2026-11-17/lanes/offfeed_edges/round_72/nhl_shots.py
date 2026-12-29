"""Historical visitor shot thresholds; fixed in prereg before outcome scoring."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson

here=Path(__file__).resolve().parent
src=here.parent/'round_4'/'nhl_2021_2025_slice.csv.gz'
x=pd.read_csv(src)
assert x.season.between(2021,2025).all()
assert not x.duplicated(['gid','team']).any() and (x.groupby('gid').size()==2).all()
B=5000
rng=np.random.default_rng(20261128)
all_results=[]
for year in [2024,2025]:
    train=x[x.season<year].copy()
    modes=(train[train.side=='home'].groupby(['team','venue']).size().reset_index(name='n')
           .sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team')
           [['team','venue']].rename(columns={'team':'arena','venue':'modal'}))
    def visiting(df):
        v=df[df.side=='away'].merge(modes,on='arena',how='left',validate='many_to_one')
        return v[v.venue==v.modal].copy()
    a=visiting(train); v=visiting(x[x.season==year]).sort_values(['game_date','gid']).copy()
    # Same team-season leave-target-venue-out method as the earlier rink index.
    tt=a.groupby(['season','team'])[['sog','attempts']].transform('sum')
    aa=a.groupby(['season','team','arena'])[['sog','attempts']].transform('sum')
    denom=tt['attempts']-aa['attempts']; numer=tt['sog']-aa['sog']
    valid=(denom>0)&(a.attempts>0)
    a=a.loc[valid].copy(); a['expected']=a.attempts*numer[valid]/denom[valid]
    agg=a.groupby('arena')[['sog','expected']].sum(); agg=agg[agg.expected>0]
    raw=agg.sog/agg.expected-1; raw-=np.average(raw,weights=agg.expected)
    noise=1/agg.expected; signal=max(float(raw.var(ddof=1)-noise.mean()),0.)
    factors=raw*signal/(signal+noise) if signal>0 else raw*0
    eligible=set(v.loc[v.arena.isin(factors.index),'gid'])
    all_away=x[(x.season==year)&(x.side=='away')].sort_values(['game_date','gid']).copy()
    # Strict prior dates: group all games by date before changing state.
    seen={}; rows=[]
    for date,g in all_away.groupby('game_date',sort=True):
        for row in g.itertuples(index=False):
            if row.gid not in eligible: continue
            count,total=seen.get(row.team,(0,0))
            mu=(300+total)/(10+count); adjusted=mu*(1+factors.loc[row.arena])
            rows.append((str(row.gid),date,row.team,row.arena,int(row.sog),float(mu),float(adjusted)))
        for row in g.itertuples(index=False):
            count,total=seen.get(row.team,(0,0));seen[row.team]=(count+1,total+int(row.sog))
    d=pd.DataFrame(rows,columns=['gid','date','team','arena','sog','mu','mu_adj'])
    for threshold in (30,35):
        y=(d.sog.to_numpy()>=threshold).astype(int)
        p=np.clip(poisson.sf(threshold-1,d.mu.to_numpy()),.005,.995)
        q=np.clip(poisson.sf(threshold-1,d.mu_adj.to_numpy()),.005,.995)
        loss=lambda z: -(y*np.log(z)+(1-y)*np.log1p(-z))
        dif=loss(p)-loss(q); point=float(np.mean(dif)); sims=np.empty(B)
        for k in range(B): sims[k]=dif[rng.integers(0,len(dif),len(dif))].mean()
        pv=float((1+(np.abs(sims-point)>=abs(point)).sum())/(B+1))
        all_results.append(dict(year=year,threshold=threshold,n=len(d),train_games=len(a),gain=point,ci95=np.quantile(sims,[.025,.975]).tolist(),p=pv,baseline_ll=float(loss(p).mean()),challenger_ll=float(loss(q).mean()),baseline_brier=float(((p-y)**2).mean()),challenger_brier=float(((q-y)**2).mean()),baseline_mean=float(p.mean()),challenger_mean=float(q.mean()),hit=float(y.mean()),arenas=int(d.arena.nunique()),excluded_target_games=int(len(all_away)-len(d)),shrink_signal=signal))
for year in [2024,2025]:
    vals=[a for a in all_results if a['year']==year]; order=np.argsort([a['p'] for a in vals]); p=np.array([a['p'] for a in vals])[order];
    for name,mult in [('bh',1),('by',1.5)]:
        adj=np.minimum(1,np.minimum.accumulate((p*2*mult/np.arange(1,3))[::-1])[::-1])
        for i,q in zip(order,adj):vals[i][name]=float(q)
out={'seed':20261128,'replicates':B,'family_per_year':2,'rows':all_results}
(here/'nhl_shots_results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
