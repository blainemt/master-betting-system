"""Preregistered exposed NHL team hits replay, no live DB or current season."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
assert x.season.between(2021,2025).all()
assert not x.duplicated(['gid','team']).any() and (x.groupby('gid').size()==2).all()
R=[]; details={}; indices=[]; rg=np.random.default_rng(780078); rd=np.random.default_rng(780079)
def bootstrap(delta, labels, rng):
 a=pd.DataFrame({'label':np.asarray(labels),'delta':delta}).groupby('label').delta.agg(['sum','count']).to_numpy()
 n=len(a); b=rng.multinomial(n,[1/n]*n,size=5000)@a
 return b[:,0]/b[:,1]
for year in (2024,2025):
 train=x[x.season<year].copy()
 modes=(train[train.side=='home'].groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team')[['team','venue']].rename(columns={'team':'arena','venue':'modal'}))
 def visiting(a):
  v=a[a.side=='away'].merge(modes,on='arena',how='left',validate='many_to_one')
  return v[v.venue==v.modal].copy()
 a=visiting(train)
 totals=a.groupby(['season','team']).hits.transform('sum'); counts=a.groupby(['season','team']).hits.transform('count')
 atotal=a.groupby(['season','team','arena']).hits.transform('sum'); acount=a.groupby(['season','team','arena']).hits.transform('count')
 good=(counts-acount>0)&a.hits.notna(); a=a[good].copy(); a['expected']=(totals[good]-atotal[good])/(counts[good]-acount[good])
 sums=a.groupby('arena')[['hits','expected']].sum(); sums=sums[sums.expected>0]
 raw=sums.hits/sums.expected-1; raw-=np.average(raw,weights=sums.expected)
 noise=1/sums.expected; signal=max(float(raw.var(ddof=1)-noise.mean()),0.)
 factors=(1+raw*signal/(signal+noise)).clip(.7,1.3)
 for arena in factors.index: indices.append({'evaluation_season':year,'arena':arena,'observed_hits':float(sums.loc[arena,'hits']),'expected_hits':float(sums.loc[arena,'expected']),'multiplier':float(factors.loc[arena]),'research_only':True})
 allaway=x[(x.season==year)&(x.side=='away')].sort_values(['game_date','gid']).copy(); valid=visiting(x[x.season==year]); eligible=set(valid.loc[valid.arena.isin(factors.index),'gid'])
 state={}; rows=[]
 for date,g in allaway.groupby('game_date',sort=True):
  for row in g.itertuples(index=False):
   if row.gid not in eligible:continue
   n,h=state.get(row.team,(0,0)); rows.append((row.gid,date,row.team,row.arena,int(row.hits),(200+h)/(10+n),float(factors.loc[row.arena])))
  for row in g.itertuples(index=False):
   n,h=state.get(row.team,(0,0));state[row.team]=(n+1,h+int(row.hits))
 d=pd.DataFrame(rows,columns=['game','date','team','arena','hits','mu','factor']); assert d.game.is_unique
 details[str(year)]={'training_games':len(a),'eval_games':len(d),'excluded_games':len(allaway)-len(d),'arenas':int(d.arena.nunique()),'dates':int(d.date.nunique()),'factor_min':float(d.factor.min()),'factor_max':float(d.factor.max()),'signal':signal}
 for k in (20,30):
  y=(d.hits.to_numpy()>=k).astype(float)
  prob=lambda mu:np.clip(poisson.sf(k-1,mu),.005,.995)
  b=prob(d.mu.to_numpy()); loss=lambda p:-(y*np.log(p)+(1-y)*np.log1p(-p))
  for direction,mu in [('positive',d.mu*d.factor),('reverse',d.mu/d.factor)]:
   c=prob(mu.to_numpy()); delta=loss(b)-loss(c); point=float(delta.mean()); gs=bootstrap(delta,d.game,rg); ds=bootstrap(delta,d.date,rd)
   R.append(dict(year=year,threshold=k,direction=direction,n=len(d),hit=float(y.mean()),baseline_mean=float(b.mean()),challenger_mean=float(c.mean()),baseline_ll=float(loss(b).mean()),challenger_ll=float(loss(c).mean()),baseline_brier=float(np.mean((b-y)**2)),challenger_brier=float(np.mean((c-y)**2)),gain=point,game_ci=np.quantile(gs,[.025,.975]).tolist(),date_ci=np.quantile(ds,[.025,.975]).tolist(),p=float((1+(np.abs(gs-point)>=abs(point)).sum())/5001)))
order=np.argsort([r['p'] for r in R]); ps=np.array([r['p'] for r in R])[order]
for name,mult in [('bh',1),('by',sum(1/i for i in range(1,9)))]:
 adj=np.minimum(1,np.minimum.accumulate((ps*8*mult/np.arange(1,9))[::-1])[::-1])
 for i,q in zip(order,adj): R[i][name]=float(q)
pd.DataFrame(indices).to_csv(P/'rink_hits_index.csv',index=False,float_format='%.8f')
(P/'results.json').write_text(json.dumps({'details':details,'comparisons':8,'family':8,'rows':R},indent=2)+'\n')
print(json.dumps({'details':details,'rows':R},indent=2))
