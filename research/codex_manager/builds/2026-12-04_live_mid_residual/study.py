#!/usr/bin/env python3
"""Historical paper diagnostic. Read-only SQLite; no external calls."""
import bisect,collections,gzip,json,math,sqlite3,sys
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,logit
ROOT=Path('/workspace/master-betting'); OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'research/live_game'))
import clock_model as cm
train_clock=json.loads((ROOT/'research/live_game/results/clock_emp_v1_train.json').read_text())
cut=cm.parse_iso('2026-12-04T08:00:00Z'); skips=collections.Counter(); rows=[]
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.execute('PRAGMA query_only=ON');c.row_factory=sqlite3.Row
events=[dict(r) for r in c.execute("SELECT * FROM events WHERE league='nba' AND completed=1 AND start_utc IS NOT NULL") if cm.parse_iso(r['start_utc']) < cut]
for e in sorted(events,key=lambda e:e['start_utc']):
 s=cm.load_summary(e['event_id'])
 if not s: skips['missing_summary']+=1;continue
 try:
  if not s['header']['competitions'][0]['status']['type']['completed']: skips['not_final']+=1;continue
 except (KeyError,IndexError,TypeError):skips['no_final_status']+=1;continue
 plays=list(cm.iter_plays(s)); scores=cm.final_scores(s,plays)
 if not plays or scores!=(e['home_score'],e['away_score']) or scores[0]==scores[1]:skips['no_plays_or_final_mismatch']+=1;continue
 plays.sort(key=lambda p:cm.parse_iso(p['wallclock'])); pts=[cm.parse_iso(p['wallclock']).timestamp() for p in plays]
 qs=[dict(q) for q in c.execute("SELECT id,selection,line,ask,fetched_at FROM quotes WHERE event_id=? AND league='nba' AND book='Kalshi' AND market='ML' AND selection IN ('home','away')",(e['event_id'],))]
 times=collections.defaultdict(lambda:collections.defaultdict(list))
 for q in qs:
  try:t=cm.parse_iso(q['fetched_at']); a=float(q['ask'])
  except (ValueError,TypeError):continue
  if not 0<a<1 or not cm.parse_iso(e['start_utc'])<=t<cut:continue
  times[q['fetched_at']][q['selection']].append(a)
 for ts,pair in times.items():
  if len(pair['home'])!=1 or len(pair['away'])!=1:skips['missing_or_ambiguous_opposite_ask']+=1;continue
  ah,aa=pair['home'][0],pair['away'][0]
  if ah+aa<1-1e-9:skips['crossed']+=1;continue
  t=cm.parse_iso(ts).timestamp(); idx=bisect.bisect_right(pts,t)-1
  if idx<0 or t>=pts[-1]:skips['no_nonanticipating_in_game_state']+=1;continue
  age=t-pts[idx]
  if age>120:skips['state_older_120s']+=1;continue
  pl=plays[idx]
  if pl['in_ot']:skips['overtime']+=1;continue
  earlier=bisect.bisect_right(pts,t-300)-1
  if earlier<0:skips['no_prior_300s_state']+=1;continue
  run=pl['margin']-plays[earlier]['margin']; mid=(ah+1-aa)/2
  v=cm.predict(train_clock,pl['sec_rem'],False,pl['margin'],pl['total'],'ML','home',None)
  if v is None:continue
  rows.append(dict(event_id=e['event_id'],start=e['start_utc'],date_pt=cm.parse_iso(e['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat(),timestamp=ts,play_wallclock=pl['wallclock'],state_age_sec=age,period=pl['period'],sec_rem=pl['sec_rem'],margin=pl['margin'],run_300s=run,home_ask=ah,away_ask=aa,mid=mid,clock=v,y=int(scores[0]>scores[1])))
c.close();rows.sort(key=lambda r:(r['start'],r['event_id'],r['timestamp']))
if not rows:raise SystemExit('No eligible matched rows')
games=collections.defaultdict(list)
for r in rows:games[r['event_id']].append(r)
dates=collections.Counter(g[0]['date_pt'] for g in games.values()); ordered=sorted(dates); n=len(games)
cumulative=0; candidates=[]
for d in ordered[:-1]:
 cumulative+=dates[d];candidates.append((abs(cumulative/n-.7),d,cumulative))
_,boundary,ntrain=min(candidates); tr=[r for r in rows if r['date_pt']<=boundary];te=[r for r in rows if r['date_pt']>boundary]
def design(rs):
 mid=np.clip(np.array([r['mid'] for r in rs]),.001,.999)
 x=np.array([[1,logit(np.clip(r['clock'],.001,.999))-logit(np.clip(r['mid'],.001,.999)),r['margin']/15,r['sec_rem']/2880,r['run_300s']/10] for r in rs])
 return mid,x,np.array([r['y'] for r in rs])
mid,x,y=design(tr); counts=collections.Counter(r['event_id'] for r in tr);weights=np.array([1/counts[r['event_id']] for r in tr]);offset=logit(mid)
def obj(b):
 z=offset+x@b
 return np.sum(weights*(np.logaddexp(0,z)-y*z))+10*np.dot(b[1:],b[1:])
def grad(b):
 g=x.T@(weights*(expit(offset+x@b)-y));g[1:]+=20*b[1:];return g
fit=minimize(obj,np.zeros(5),jac=grad,method='BFGS',options={'gtol':1e-8,'maxiter':1000})
if not fit.success and np.linalg.norm(grad(fit.x))>1e-5:raise RuntimeError(f'Fit failed {fit.message}')
gradient_norm=float(np.linalg.norm(grad(fit.x)))
mid,x,y=design(te);pred=np.clip(expit(logit(mid)+x@fit.x),.001,.999)
for r,p in zip(te,pred):r['model']=float(p)
def loss(p,y):return -y*np.log(p)-(1-y)*np.log1p(-p)
def metric(rs):
 p=np.array([r['model'] for r in rs]);m=np.clip(np.array([r['mid'] for r in rs]),.001,.999);y=np.array([r['y'] for r in rs]);return dict(model_logloss=float(loss(p,y).mean()),mid_logloss=float(loss(m,y).mean()),model_brier=float(np.mean((p-y)**2)),mid_brier=float(np.mean((m-y)**2)))
testgames=sorted(set(r['event_id'] for r in te)); gix={g:i for i,g in enumerate(testgames)}; by=[[] for _ in testgames]
for r in te:by[gix[r['event_id']]].append(r)
G=len(by);rng=np.random.default_rng(20261204); B=5000; samples=rng.integers(G,size=(B,G)); countsboot=np.array([np.bincount(s,minlength=G) for s in samples])
agg=np.zeros((G,3)); trade={str(t):np.zeros((G,4)) for t in [.03,.05,.10]}
for i,group in enumerate(by):
 p=np.array([r['model'] for r in group]);m=np.clip(np.array([r['mid'] for r in group]),.001,.999);ys=np.array([r['y'] for r in group]);agg[i]=[len(group),sum(loss(p,ys)-loss(m,ys)),sum((p-ys)**2-(m-ys)**2)]
 for r in group:
  edges=[r['model']-r['home_ask'],1-r['model']-r['away_ask']];side=int(edges[1]>edges[0]);ask=[r['home_ask'],r['away_ask']][side];win=[r['y'],1-r['y']][side];fee=math.ceil(100*.07*ask*(1-ask)-1e-12)/100;cost=ask+fee;profit=win-cost
  for threshold in [.03,.05,.10]:
   if edges[side]>threshold:
    a=trade[str(threshold)][i];a += [1,cost,profit,1 if win else 0]
boot=countsboot@agg
ci={name:[float(z) for z in np.quantile(boot[:,j]/boot[:,0],[.025,.975])] for j,name in [(1,'logloss_diff'),(2,'brier_diff')]}
result_trade={}; ps=[]
for threshold in [.03,.05,.10]:
 a=trade[str(threshold)];nrows,cost,profit,wins=a.sum(axis=0);touched=int((a[:,0]>0).sum());bs=countsboot@a
 if nrows and touched>=5 and np.std(bs[:,2]-profit/nrows*bs[:,0])>1e-12:
  null=bs[:,2]-profit/nrows*bs[:,0];pval=float((1+np.sum(null>=profit))/(B+1))
 else:pval=None
 p_use=1 if pval is None else pval;ps.append(p_use)
 valid=bs[:,1]>0; roi_ci=[float(v) for v in np.quantile(bs[valid,2]/bs[valid,1],[.025,.975])] if valid.sum()>=B*.95 else None
 result_trade[str(threshold)]=dict(entries=int(nrows),games=touched,wins=int(wins),cost=float(cost),net_profit=float(profit),roi=float(profit/cost) if cost else None,roi_ci=roi_ci,p=pval)
order=np.argsort(ps);adjusted=[0]*3;v=0
for rank,i in enumerate(order):v=max(v,min(1.,(3-rank)*ps[i]));adjusted[i]=v
for k,padj in zip(result_trade,adjusted):result_trade[k]['holm_p']=float(padj) if result_trade[k]['p'] is not None else None
metadata=dict(eligible_games=n,eligible_snapshots=len(rows),start_min=min(r['start'] for r in rows),start_max=max(r['start'] for r in rows),train_games=ntrain,train_rows=len(tr),train_through_date_pt=boundary,test_games=G,test_rows=len(te),test_from_date_pt=min(r['date_pt'] for r in te),test_through_date_pt=max(r['date_pt'] for r in te),skips=dict(skips),coefficients=fit.x.tolist(),fit_success=bool(fit.success),gradient_norm=gradient_norm,metrics=metric(te),ci_95=ci,trades=result_trade,bootstrap_seed=20261204,bootstrap_draws=B)
(OUT/'metrics.json').write_text(json.dumps(metadata,indent=2)+'\n')
with gzip.open(OUT/'dataset.jsonl.gz','wt') as f:
 for r in rows:f.write(json.dumps(r,sort_keys=True)+'\n')
print(json.dumps(metadata,indent=2))
