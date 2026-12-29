#!/usr/bin/env python3
"""Selected pre-tip tracker health, same-side real ask and native binary results."""
import json,collections
from pathlib import Path
import numpy as np,pandas as pd,os
LAST=os.environ.get('LAST')=='1'
R=Path('/workspace/master-betting');O=Path('/workspace/overnight_dec11')
results={};source=collections.Counter()
for l in (R/'research/forward_tracker/results.jsonl').open():
 try:
  z=json.loads(l)
  if z.get('result') in ('yes','no') and z.get('status') in ('settled','finalized','determined'):results[z['ticker']]=z['result']
 except (ValueError,KeyError):pass
ntracker=len(results);latest={}
for l in (R/'data/real_kalshi_combos.jsonl').open():
 try:
  z=json.loads(l)
  if z.get('row_type')=='leg_grades':latest[z['ticker']]=z
 except (ValueError,KeyError):pass
for z in latest.values():
 for a in z.get('legs',[]):
  if a.get('result') in ('yes','no') and a.get('market_status') in ('settled','finalized','determined'):
   t=a['market_ticker'];v=a['result']
   if t in results and results[t]!=v:source['conflicting_results']+=1;continue
   if t not in results:source['leg_grade_additions']+=1
   results[t]=v
refresh=json.loads((O/'native_results_refresh.json').read_text())
for ticker,z in refresh['markets'].items():
 if z.get('status') in ('settled','finalized','determined') and z.get('result') in ('yes','no'):
  if ticker in results and results[ticker]!=z['result']: source['refresh_conflict']+=1; continue
  if ticker not in results:source['refresh_additions']+=1
  results[ticker]=z['result']
rows={};skip=collections.Counter()
for l in (R/'research/forward_tracker/log.jsonl').open():
 try:
  r=json.loads(l);tip=pd.Timestamp(r['tip']);t=pd.Timestamp(r['logged_at']);date=tip.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d');p=r.get('cal_p');ask=r.get('ask');side=r.get('side');tick=r['ticker'];sport=r.get('sport');market=r.get('market');gid=str(r.get('game_id'))
  if not ('2026-11-01'<=date<='2026-12-10') or t>=tip or side not in ('yes','no') or tick not in results:continue
  if not isinstance(p,(int,float)) or not 0<=p<=1 or not isinstance(ask,(int,float)) or not 0<ask<1 or not gid or gid=='None':continue
  if r.get('src')!='live':skip['non_live_source']+=1;continue
  # One earliest quote per ticker-side. These are selected tracker rows, not all potential markets.
  key=(tick,side);item=dict(date=date,sport=sport,market=market,game=gid,ticker=tick,side=side,p=float(p),raw=r.get('model_p'),ask=float(ask),y=int(results[tick]==side),logged_at=str(t),tip=str(tip),model_version=r.get('model_version'))
  if key not in rows or (t>pd.Timestamp(rows[key]['logged_at']) if LAST else t<pd.Timestamp(rows[key]['logged_at'])):rows[key]=item
 except (ValueError,TypeError,KeyError):skip['invalid']+=1
D=pd.DataFrame(rows.values());D.to_csv(O/('health_rows_last.csv.gz' if LAST else 'health_rows_first.csv.gz'),index=False,compression='gzip')
def ll(y,p):
 p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(d,col,seed=20261210):
 z=d.groupby('date')[col].agg(['sum','count']);s=z['sum'].to_numpy();n=z['count'].to_numpy();point=float(s.sum()/n.sum())
 if len(n)<2:return {'value':point,'ci95':None,'p':None,'dates':len(n)}
 rng=np.random.default_rng(seed);idx=rng.integers(0,len(n),(10000,len(n)));b=s[idx].sum(1)/n[idx].sum(1)
 return {'value':point,'ci95':np.quantile(b,[.025,.975]).tolist(),'p':min(1.,float((2*min((b<=0).sum(),(b>=0).sum())+1)/10001)),'dates':len(n)}
def change(a,b,col):
 if a.date.nunique()<2 or b.date.nunique()<2:return None
 def arr(d):
  z=d.groupby('date')[col].agg(['sum','count']);return z['sum'].to_numpy(),z['count'].to_numpy()
 s,n=arr(a);t,m=arr(b);rng=np.random.default_rng(20261210);i=rng.integers(0,len(n),(10000,len(n)));j=rng.integers(0,len(m),(10000,len(m)));x=s[i].sum(1)/n[i].sum(1)-t[j].sum(1)/m[j].sum(1);return {'value':float(s.sum()/n.sum()-t.sum()/m.sum()),'ci95':np.quantile(x,[.025,.975]).tolist(),'p':min(1.,float((2*min((x<=0).sum(),(x>=0).sum())+1)/10001))}
def group(d):
 dates=sorted(d.date.unique());out={}
 for label,days in [('latest',dates[-7:]),('prior',dates[-14:-7])]:
  z=d[d.date.isin(days)].copy()
  if not len(z):out[label]=None;continue
  z['bdelta']=(z.p-z.y)**2-(z.ask-z.y)**2;z['ldelta']=ll(z.y,z.p)-ll(z.y,z.ask)
  out[label]={'n':len(z),'games':int(z.game.nunique()),'days':days,'model_brier':float(((z.p-z.y)**2).mean()),'ask_brier':float(((z.ask-z.y)**2).mean()),'model_log_loss':float(ll(z.y,z.p).mean()),'ask_log_loss':float(ll(z.y,z.ask).mean()),'brier_delta':boot(z,'bdelta'),'log_loss_delta':boot(z,'ldelta')}
 if out['prior']:
  x=d[d.date.isin(dates[-7:])].copy();y=d[d.date.isin(dates[-14:-7])].copy()
  for z in (x,y):z['bdelta']=(z.p-z.y)**2-(z.ask-z.y)**2;z['ldelta']=ll(z.y,z.p)-ll(z.y,z.ask)
  out['change_latest_minus_prior']={k:change(x,y,k) for k in ('bdelta','ldelta')}
 return out
out={'tracker_status':'selected pre-tip tracker probabilities, not a new walk-forward fitting exercise; no claim of independent prospective candidate issuance','results_tracker_tickers':ntracker,'result_additions':dict(source),'skip':dict(skip),'segments':{}}
for (sport,market),d in D.groupby(['sport','market']):out['segments'][sport+'|'+market]=group(d)
# Holm across all reported available two-sided latest-vs-ask and latest-vs-prior endpoint tests; missing = 1.
tests=[]
for key,x in out['segments'].items():
 for metric in ('brier_delta','log_loss_delta'):
  z=x['latest'][metric];tests.append((key+'|latest|'+metric,z['p'] if z['p'] is not None else 1.))
 for metric in ('bdelta','ldelta'):
  z=x.get('change_latest_minus_prior',{}).get(metric);tests.append((key+'|change|'+metric,z['p'] if z and z['p'] is not None else 1.))
order=sorted(range(len(tests)),key=lambda i:tests[i][1]);run=0;adj={}
for rank,i in enumerate(order):run=max(run,(len(tests)-rank)*tests[i][1]);adj[tests[i][0]]=min(1.,run)
out['holm_p']=adj;out['holm_family_size']=len(tests)
(O/('health_last.json' if LAST else 'health_first.json')).write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print('rows',len(D),'segments',len(out['segments']),'source',dict(source));
for k,v in out['segments'].items():
 t=v['latest']; print(k,'n',t['n'],'games',t['games'],'dates',t['days'],'bdelta',t['brier_delta'],'ldelta',t['log_loss_delta'],'prior',v['prior']['n'] if v['prior'] else 0)
