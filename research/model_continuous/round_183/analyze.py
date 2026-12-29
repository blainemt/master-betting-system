#!/usr/bin/env python3
import collections, hashlib, json, math, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
prices=ROOT/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'; games=ROOT/'data/cbb/games.parquet'; summaries=ROOT/'data/cbb/summaries'
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
g=pd.read_parquet(games,columns=['game_id','season','start_utc','neutral','final','home_id','home_name','home_score','away_score'])
g['game_id']=g.game_id.astype(str); g['start']=pd.to_datetime(g.start_utc,utc=True)
g=g[(g.season==2027)&g.start.notna()].copy(); g=g[~g.game_id.duplicated(False)]
x=pd.read_parquet(prices,columns=['series','ticker','game_id','scheduled_start_utc','result','floor_strike','yes_sub_title','horizon','candle_end_utc','yes_bid','yes_ask'])
x=x[(x.series=='KXNCAAMBSPREAD')&(x.horizon=='last')].copy(); counts=collections.Counter(last_rows=len(x))
x['start']=pd.to_datetime(x.scheduled_start_utc,utc=True,errors='coerce'); x['candle']=pd.to_datetime(x.candle_end_utc,utc=True,errors='coerce'); x['game_id']=x.game_id.astype(str)
x=x[(x.start>=pd.Timestamp('2026-11-01',tz='UTC'))&(x.start<=pd.Timestamp('2026-11-28T19:00:00Z'))&(x.candle<x.start)]; counts['timed_window']=len(x)
x=x[~x.ticker.duplicated(False)]; counts['unique_ticker']=len(x)
x=x.merge(g[['game_id','start','neutral','home_id','home_name','home_score','away_score']],on='game_id',how='inner',suffixes=('','_game'),validate='many_to_one')
x=x[(x.start==x.start_game)&x.neutral.eq(False)&x.result.isin(['yes','no'])&(x.yes_bid>0)&(x.yes_bid<=x.yes_ask)&(x.yes_ask<1)&(x.floor_strike.notna())]; counts['valid_join_quote']=len(x)
def valid(r):
 try:
  k=float(r.floor_strike); return abs(k*2-round(k*2))<1e-9 and abs(k-round(k))>.49 and str(r.yes_sub_title)==f'{r.home_name} wins by over {k:g} points'
 except (ValueError,TypeError):return False
x=x[x.apply(valid,axis=1)].copy(); counts['exact_home_contract']=len(x)
x['distance']=(x.yes_ask-.5).abs(); x=x.sort_values(['game_id','distance','floor_strike','ticker']).drop_duplicates('game_id'); counts['selected_games']=len(x)
# Read only summaries for selected targets and same-season earlier home games.
needed=set(g.game_id)|set(x.game_id); cache={}; files={}
for gid in sorted(needed):
 p=summaries/(gid+'.json')
 if not p.is_file():continue
 try:
  b=p.read_bytes(); doc=json.loads(b); info=doc.get('gameInfo') or {}; venue=(info.get('venue') or {}).get('id'); att=info.get('attendance')
  cache[gid]=(str(venue) if venue is not None else None,att); files[gid]=hashlib.sha256(b).hexdigest()
 except (OSError,ValueError,TypeError): continue
history=collections.defaultdict(list)
for r in g.itertuples():
 if r.neutral != False or r.final != True: continue
 venue,att=cache.get(r.game_id,(None,None))
 if not venue or not isinstance(att,(int,float)) or isinstance(att,bool) or not math.isfinite(att) or att<=0:continue
 history[(str(r.home_id),venue)].append((r.start.date(),str(r.game_id),float(att)))
for h in history.values():h.sort(reverse=True)
rows=[]
for r in x.itertuples():
 venue,_=cache.get(r.game_id,(None,None))
 if not venue: counts['missing_target_venue']+=1;continue
 prior=[z for z in history.get((str(r.home_id),venue),[]) if z[0]<r.start.date()][:3]
 if not prior:counts['missing_prior_attendance']+=1;continue
 y=int(r.result=='yes'); margin=None
 if pd.notna(r.home_score) and pd.notna(r.away_score):
  margin=float(r.home_score)-float(r.away_score)
  if (margin>float(r.floor_strike))!=bool(y): counts['native_score_disagree']+=1
 rows.append({'game_id':r.game_id,'ticker':r.ticker,'start':r.start.isoformat(),'date':str(r.start.date()),'candle':r.candle.isoformat(),'venue':venue,'home_id':str(r.home_id),'home_name':r.home_name,'strike':float(r.floor_strike),'bid':float(r.yes_bid),'ask':float(r.yes_ask),'mid':(float(r.yes_bid)+float(r.yes_ask))/2,'y':y,'margin':margin,'attendance':sum(z[2] for z in prior)/len(prior),'prior':[[str(a),b,c] for a,b,c in prior]})
train=[r for r in rows if r['date']<='2026-11-19'];test=[r for r in rows if r['date']>='2026-11-20']; counts['eligible']=len(rows)
def fit(data,with_x):
 y=np.array([r['y'] for r in data],float); off=logit(np.array([r['mid'] for r in data])); a=np.array([[1,r['attendance']/10000] if with_x else [1] for r in data]);
 def f(b):
  z=off+a@b; return float(np.logaddexp(0,z).sum()-y@z+.5*b@b)
 def jac(b):return a.T@(expit(off+a@b)-y)+b
 opt=minimize(f,np.zeros(a.shape[1]),jac=jac,method='BFGS',tol=1e-10)
 if np.linalg.norm(jac(opt.x))>1e-6:raise RuntimeError(str(opt))
 return opt.x.tolist(),float(np.linalg.norm(jac(opt.x)))
def losses(p,y):
 q=np.clip(p,.001,.999);return (p-y)**2,-(y*np.log(q)+(1-y)*np.log1p(-q))
def metrics(data,key):
 y=np.array([r['y'] for r in data]);p=np.array([r[key] for r in data]);b,l=losses(p,y)
 return {'n':len(data),'hits':int(y.sum()),'mean':float(p.mean()),'brier':float(b.mean()),'logloss':float(l.mean())}
res={'source_sha256':{str(p.relative_to(ROOT)):digest(p) for p in (prices,games)},'summary_sha256':files,'counts':dict(counts),'train_n':len(train),'test_n':len(test),'train_dates':sorted({r['date'] for r in train}),'test_dates':sorted({r['date'] for r in test}),'train_hits':sum(r['y'] for r in train),'test_hits':sum(r['y'] for r in test)}
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train):
 b,grad=fit(train,True);b0,grad0=fit(train,False);res['fit']={'intercept':b[0],'attendance_per_10000':b[1],'intercept_only':b0[0],'gradient_norm':grad,'intercept_only_gradient_norm':grad0}
 for r in test:
  r['candidate']=float(expit(logit(r['mid'])+b[0]+b[1]*r['attendance']/10000));r['intercept_only']=float(expit(logit(r['mid'])+b0[0]))
 res['test_attendance']={k:float(v) for k,v in zip(['min','q25','median','q75','max'],np.quantile([r['attendance'] for r in test],[0,.25,.5,.75,1]))};res['metrics']={k:metrics(test,k) for k in ('candidate','intercept_only','mid','ask')}
 dates=sorted({r['date'] for r in test}); comp={}
 for base in ('intercept_only','mid','ask'):
  y=np.array([r['y'] for r in test]);cp=np.array([r['candidate'] for r in test]);bp=np.array([r[base] for r in test]); cb,cl=losses(cp,y);bb,bl=losses(bp,y);db=cb-bb;dl=cl-bl; v={'brier':float(db.mean()),'logloss':float(dl.mean())}
  if len(dates)>=10:
   groups=[np.array([i for i,r in enumerate(test) if r['date']==d]) for d in dates];rng=np.random.default_rng(183); arr=[]
   for _ in range(10000):
    idx=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);arr.append((db[idx].mean(),dl[idx].mean()))
   arr=np.array(arr);v['brier_ci95']=np.quantile(arr[:,0],[.025,.975]).tolist();v['logloss_ci95']=np.quantile(arr[:,1],[.025,.975]).tolist()
  comp[base]=v
 res['candidate_minus']=comp
else:res['fit']='insufficient eligible data'
(OUT/'cohort.json').write_text(json.dumps({'train':train,'test':test},separators=(',',':'))+'\n')
(OUT/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in res.items() if k!='summary_sha256'},indent=2))
