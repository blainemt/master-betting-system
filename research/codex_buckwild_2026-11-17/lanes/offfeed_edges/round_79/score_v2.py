"""Round 79 frozen blocked-shot replay; reads only 2021–25 slice."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
assert x.season.between(2021,2025).all()
assert not x.duplicated(['gid','team']).any() and (x.groupby('gid').size()==2).all()
assert x.neutral_site_verified.isin([0,1]).all()
x=x[(x.neutral_site_verified==0)&x.blocks.notna()&x.opp_attempts.notna()&x.attempts.notna()&(x.opp_attempts>0)&(x.attempts>0)].copy()
assert (x.groupby('gid').size()==2).all()
rows=[]; indexes=[]; details={}
rg=np.random.default_rng(790079); rd=np.random.default_rng(790080)
def boot(delta,labels,rng):
 a=pd.DataFrame({'label':np.asarray(labels),'delta':delta}).groupby('label').delta.agg(['sum','count']).to_numpy()
 n=len(a); b=rng.multinomial(n,[1/n]*n,size=5000)@a
 return b[:,0]/b[:,1]
for year in (2024,2025):
 train=x[x.season<year].copy()
 modes=(train[train.side=='home'].groupby(['team','venue']).size().reset_index(name='n').sort_values(['team','n','venue'],ascending=[True,False,True]).drop_duplicates('team')[['team','venue']].rename(columns={'team':'arena','venue':'modal'}))
 def visiting(frame):
  v=frame[frame.side=='away'].merge(modes,on='arena',how='left',validate='many_to_one')
  return v[v.venue==v.modal].copy()
 a=visiting(train)
 g=a.groupby(['season','team']); h=a.groupby(['season','team','arena'])
 block=g.blocks.transform('sum')-h.blocks.transform('sum'); opp=g.opp_attempts.transform('sum')-h.opp_attempts.transform('sum')
 a=a[opp>0].copy(); a['expected']=a.opp_attempts*(block[opp>0]/opp[opp>0])
 sums=a.groupby('arena')[['blocks','expected']].sum(); sums=sums[sums.expected>0]
 raw=sums.blocks/sums.expected-1; raw-=np.average(raw,weights=sums.expected)
 noise=1/sums.expected; signal=max(float(raw.var(ddof=1)-noise.mean()),0.)
 factor=(1+raw*signal/(signal+noise)).clip(.7,1.3)
 for arena in factor.index: indexes.append({'evaluation_season':year,'arena':arena,'observed_blocks':float(sums.loc[arena,'blocks']),'expected_blocks':float(sums.loc[arena,'expected']),'factor':float(factor.loc[arena])})
 ev=x[x.season==year].sort_values(['game_date','gid','side']); valid=visiting(ev); eligible=set(valid.loc[valid.arena.isin(factor.index),'gid']); state={}; out=[]
 for date, day in ev.groupby('game_date',sort=True):
  for row in day[day.side=='away'].itertuples(index=False):
   if row.gid not in eligible: continue
   n,b,o,t=state.get(row.team,(0,0,0,0)); hn,hb,ho,ht=state.get(row.arena,(0,0,0,0))
   mu=(150+b)/(550+o)*(550+ht)/(10+hn)
   out.append((row.gid,date,row.team,row.arena,int(row.blocks),mu,float(factor.loc[row.arena])))
  for row in day.itertuples(index=False):
   n,b,o,t=state.get(row.team,(0,0,0,0)); state[row.team]=(n+1,b+row.blocks,o+row.opp_attempts,t+row.attempts)
 d=pd.DataFrame(out,columns=['game','date','team','arena','blocks','mu','factor']); assert d.game.is_unique
 details[str(year)]={'training_games':len(a),'evaluation_games':len(d),'excluded_evaluation_games':int((ev.side=='away').sum()-len(d)),'arenas':int(d.arena.nunique()),'dates':int(d.date.nunique()),'factor_min':float(factor.min()),'factor_max':float(factor.max()),'signal':signal}
 for k in (10,20):
  y=(d.blocks.to_numpy()>=k).astype(float)
  prob=lambda mu:np.clip(poisson.sf(k-1,mu),.005,.995)
  base=prob(d.mu.to_numpy()); loss=lambda p:-(y*np.log(p)+(1-y)*np.log1p(-p))
  for direction,mu in [('positive',d.mu*d.factor),('reverse',d.mu/d.factor)]:
   c=prob(mu.to_numpy()); delta=loss(base)-loss(c); point=float(delta.mean()); gs=boot(delta,d.game,rg); ds=boot(delta,d.date,rd)
   rows.append(dict(year=year,threshold=k,direction=direction,n=len(d),hit=float(y.mean()),baseline_mean=float(base.mean()),challenger_mean=float(c.mean()),baseline_ll=float(loss(base).mean()),challenger_ll=float(loss(c).mean()),baseline_brier=float(np.mean((base-y)**2)),challenger_brier=float(np.mean((c-y)**2)),gain=point,game_ci=np.quantile(gs,[.025,.975]).tolist(),date_ci=np.quantile(ds,[.025,.975]).tolist(),p=float((1+(np.abs(gs-point)>=abs(point)).sum())/5001)))
order=np.argsort([r['p'] for r in rows]); ps=np.array([r['p'] for r in rows])[order]
for name,mult in [('bh',1),('by',sum(1/i for i in range(1,9)))]:
 adj=np.minimum(1,np.minimum.accumulate((ps*8*mult/np.arange(1,9))[::-1])[::-1])
 for i,q in zip(order,adj): rows[i][name]=float(q)
pd.DataFrame(indexes).to_csv(P/'rink_blocks_index_v2.csv',index=False,float_format='%.8f')
(P/'results_v2.json').write_text(json.dumps({'details':details,'comparisons':8,'family':8,'rows':rows},indent=2)+'\n')
print(json.dumps({'details':details,'rows':rows},indent=2))
