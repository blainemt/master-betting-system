#!/usr/bin/env python3
"""Recompute exposed expanding-window paper blends, matched to saved ask."""
import os,json,gzip,sys
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
rows=[]
for day in sorted((R/'data/paper_trial_2026-11-06_to_2026-12-05/days').glob('2026-*')):
 if day.name>='2026-11-28':continue
 f=sorted(day.glob('leg_grades_*.json.gz'))
 if not f:continue
 best={}
 for r in json.load(gzip.open(f[-1],'rt')):
  p,a=r.get('model_p'),r.get('ask');t=r.get('ticker','')
  if r.get('grade') not in ('win','loss') or not isinstance(p,(int,float)) or not isinstance(a,(int,float)) or not 0<=p<=1 or not 0<a<1 or not t:continue
  x={'date':day.name,'sport':r['league'],'fam':'prop' if str(r['market']).startswith('PROP') else 'game','p':p,'a':a,'y':int(r['grade']=='win')}
  if t not in best or p>best[t]['p']:best[t]=x
 rows.extend(best.values())
p=R/'research/nightly_deep_2026-11-29/paper_nov28_grades.json.gz';best={}
for r in json.load(gzip.open(p,'rt'))['graded']:
 x={'date':'2026-11-28','sport':r['league'],'fam':'prop' if str(r['market']).startswith('PROP') else 'game','p':r['model_p'],'a':r['ask'],'y':int(r['grade']=='win')};t=r['ticker']
 if t not in best or x['p']>best[t]['p']:best[t]=x
rows.extend(best.values())
p=R/'research/nightly_deep_2026-11-30/paper_nov29_grades.json.gz';best={}
for r in json.load(gzip.open(p,'rt'))['graded']:
 x={'date':'2026-11-29','sport':r['league'],'fam':'prop' if str(r['market']).startswith('PROP') else 'game','p':r['model_p'],'a':r['ask'],'y':int(r['grade']=='win')};t=r['ticker']
 if t not in best or x['p']>best[t]['p']:best[t]=x
rows.extend(best.values())
def fit(rs):
 p=np.array([r['p'] for r in rs]);a=np.array([r['a'] for r in rs]);y=np.array([r['y'] for r in rs]);p=np.where(p>=.95,a,p);best=(float('inf'),0.)
 for w in np.linspace(0,1,101):
  q=np.clip(a+w*(p-a),.001,.999);v=float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q)))
  if v<best[0]:best=(v,float(w))
 return best[1]
def summ(rs):
 if not rs:return None
 dates=sorted({r['date'] for r in rs});v=[]
 for d in dates:
  z=[r for r in rs if r['date']==d];s=[0.,0.]
  for r in z:
   a=max(.001,min(.999,r['a']));q=max(.001,min(.999,r['q']));y=r['y'];s[0]+=(q-y)**2-(a-y)**2;s[1]+=-y*np.log(q/a)-(1-y)*np.log((1-q)/(1-a))
  v.append([len(z),*s])
 v=np.array(v);tot=v.sum(axis=0);out={'n':len(rs),'dates':dates,'brier':float(tot[1]/tot[0]),'ll':float(tot[2]/tot[0]),'ci95':None}
 if len(v)>1:
  rng=np.random.default_rng(20261129);z=v[rng.integers(0,len(v),(3000,len(v)))].sum(axis=1);out['ci95']=np.quantile(z[:,1:]/z[:,0,None],[.025,.975],axis=0).T.tolist()
 return out
out={}
for s in ('nba','nhl','nfl'):
 for fam in ('prop','game'):
  rr=[r for r in rows if r['sport']==s and r['fam']==fam];dates=sorted({r['date'] for r in rr}); scored=[];weights={}
  for i,date in enumerate(dates):
   if i<5:continue
   train=[r for r in rr if r['date']<date];w=fit(train);weights[date]=w
   for r in rr:
    if r['date']!=date:continue
    x=dict(r);p=x['p'] if x['p']<.95 else x['a'];x['q']=w*p+(1-w)*x['a'];scored.append(x)
  dates2=sorted({r['date'] for r in scored});out[s+'|'+fam]={'all':summ(scored),'latest':summ([r for r in scored if r['date'] in dates2[-7:]]),'prior':summ([r for r in scored if r['date'] in dates2[-14:-7]]),'weights':weights,'training_dates':dates}
(O/'walkforward_results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2))
