#!/usr/bin/env python3
import collections, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'research/model_continuous'))
import look_ledger
samples=['cbb_homewin_book_20260101_15_continuity_margin_420','cbb_homewin_book_20260116_31_continuity_margin_420']
assert all(look_ledger.look_count(s)==0 for s in samples)
paths={k:ROOT/'data/cbb'/f'{k}.parquet' for k in ('games','closing_lines','participation')}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''): h.update(b)
 return h.hexdigest()
hashes={k:sha(p) for k,p in paths.items()}
g=pd.read_parquet(paths['games']); g=g[g.season.isin([2025,2026])].copy(); g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); g=g.sort_values(['season','date','start_utc','game_id']); assert not g.game_id.duplicated().any()
p=pd.read_parquet(paths['participation']); p=p[p.season.isin([2025,2026])].copy()
# Reject any malformed team-game rather than dropping bad observations.
players={}
for (gid,team),part in p.groupby(['game_id','team_id'],sort=False):
 if part.athlete_id.isna().any() or part.minutes.isna().any() or (~np.isfinite(part.minutes)).any() or (part.minutes<0).any() or part.athlete_id.duplicated().any(): continue
 part=part[part.minutes>0]
 if len(part)<5 or part.minutes.sum()<=0: continue
 players[(int(gid),int(team))]={int(i):float(m) for i,m in zip(part.athlete_id,part.minutes)}
l=pd.read_parquet(paths['closing_lines']); l=l[(l.season.isin([2025,2026]))&(l.phase=='explicit_close')].copy()
for c in ('home_ml','away_ml'): l=l[np.isfinite(l[c])&(l[c].abs()>=100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def implied(x): return np.where(x>0,100/(x+100),-x/(-x+100))
h=implied(l.home_ml.to_numpy()); a=implied(l.away_ml.to_numpy()); l['market']=h/(h+a); market=l.set_index('game_id').market.to_dict()
history=collections.defaultdict(list); rows=[]; exclusions=collections.Counter()
for (season,date),day in g.groupby(['season','date'],sort=True):
 for r in day.itertuples(index=False):
  selected=(season==2025 and '2025-01-01'<=date<='2025-02-28') or (season==2026 and '2026-01-01'<=date<='2026-01-31')
  if not selected or not r.final or pd.isna(r.home_score) or pd.isna(r.away_score) or r.home_score==r.away_score: continue
  prior=[history[(season,int(t))][-2:] for t in (r.home_id,r.away_id)]
  if r.game_id not in market: exclusions['missing_close']+=1; continue
  if any(len(v)<2 for v in prior): exclusions['missing_two_prior_games']+=1; continue
  if any(any(not v['valid'] or (v['id'],v['team']) not in players for v in ps) for ps in prior): exclusions['invalid_prior_or_participation']+=1; continue
  continuity=[]; margins=[]
  for ps in prior:
   old=players[(ps[0]['id'],ps[0]['team'])]; last=players[(ps[1]['id'],ps[1]['team'])]
   continuity.append(sum(m for k,m in last.items() if k in old)/sum(last.values()))
   margins.append(float(np.clip(ps[1]['margin']/20,-2,2)))
  rows.append({'game_id':int(r.game_id),'date':date,'season':int(season),'home_id':int(r.home_id),'away_id':int(r.away_id),'home_old':prior[0][0]['id'],'home_last':prior[0][1]['id'],'away_old':prior[1][0]['id'],'away_last':prior[1][1]['id'],'home_continuity':continuity[0],'away_continuity':continuity[1],'home_margin':margins[0],'away_margin':margins[1],'x1':continuity[0]-continuity[1],'x2':margins[0]-margins[1],'x3':continuity[0]*margins[0]-continuity[1]*margins[1],'market':float(market[r.game_id]),'y':int(r.home_score>r.away_score)})
 for r in day.itertuples(index=False):
  valid=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score)
  for team,score,opp in ((r.home_id,r.home_score,r.away_score),(r.away_id,r.away_score,r.home_score)):
   history[(season,int(team))].append({'id':int(r.game_id),'team':int(team),'valid':valid,'margin':float(score-opp) if valid else None})
d=pd.DataFrame(rows); train=d[d.season.eq(2025)].copy(); own=d[d.date.between('2026-01-01','2026-01-15')].copy(); mkt=d[d.date.between('2026-01-16','2026-01-31')].copy()
assert len(train)>10 and len(own)>0 and len(mkt)>0 and train.y.nunique()==2
assert set(own.game_id).isdisjoint(set(mkt.game_id))
def matrix(d,kind):
 o=np.ones(len(d)); x=d[['x1','x2','x3']].to_numpy()
 if kind=='intercept': return o[:,None]
 if kind=='feature': return np.column_stack([o,x])
 return np.column_stack([o,logit(d.market),x])
def fit(kind):
 x=matrix(train,kind); y=train.y.to_numpy(); f=lambda b:np.logaddexp(0,x@b).sum()-y@(x@b); jac=lambda b:x.T@(expit(x@b)-y)
 r=minimize(f,np.zeros(x.shape[1]),jac=jac,method='BFGS',options={'gtol':1e-8,'maxiter':2000}); assert np.isfinite(r.x).all() and np.max(np.abs(jac(r.x)))<1e-4
 return r.x
coef={k:fit(k) for k in ('intercept','feature','market_plus')}
for k in ('intercept','feature'): own[k]=expit(matrix(own,k)@coef[k])
mkt['market_plus']=expit(matrix(mkt,'market_plus')@coef['market_plus'])
rng=np.random.default_rng(420)
def score(frame,a,b):
 y=frame.y.to_numpy(); p=frame[a].to_numpy(); q=frame[b].to_numpy()
 def losses(p):
  t=np.clip(p,.001,.999); return {'brier':(p-y)**2,'logloss':-(y*np.log(t)+(1-y)*np.log1p(-t))}
 A=losses(p); B=losses(q); ids=[np.flatnonzero(frame.date.to_numpy()==day) for day in sorted(frame.date.unique())]; result={}
 for metric in ('brier','logloss'):
  x=A[metric]-B[metric]; draws=[]
  for _ in range(2000):
   ix=np.concatenate([ids[i] for i in rng.integers(0,len(ids),len(ids))]); draws.append(x[ix].mean())
  result[metric]={'delta':float(x.mean()),'ci95':list(map(float,np.quantile(draws,[.025,.975])))}
 return result
out={'hashes':hashes,'exclusions':dict(exclusions),'train_n':len(train),'train_dates':train.date.nunique(),'coefficients':{k:list(map(float,v)) for k,v in coef.items()},'own_n':len(own),'own_dates':own.date.nunique(),'own_scores':score(own,'feature','intercept'),'market_n':len(mkt),'market_dates':mkt.date.nunique(),'market_scores':score(mkt,'market_plus','market'),'bootstrap_draws':2000,'seed':420}
assert hashes=={k:sha(p) for k,p in paths.items()},'input changed during run'
own.to_csv(OUT/'standalone_rows.csv',index=False,float_format='%.17g'); mkt.to_csv(OUT/'market_rows.csv',index=False,float_format='%.17g'); (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for sample,key,n in zip(samples,['own_scores','market_scores'],[len(own),len(mkt)]):
 for metric,item in out[key].items(): look_ledger.register_look(sample,420,metric,item['delta'],item['ci95'],n)
print(json.dumps(out,indent=2))
