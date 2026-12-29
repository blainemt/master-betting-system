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
samples=['cbb_homewin_book_20260201_14_ot_short_rotation_421','cbb_homewin_book_20260215_28_ot_short_rotation_421']
assert all(look_ledger.look_count(s)==0 for s in samples)
paths={k:ROOT/'data/cbb'/f'{k}.parquet' for k in ('games','closing_lines','participation')}
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''): h.update(block)
 return h.hexdigest()
hashes={k:sha(p) for k,p in paths.items()}
g=pd.read_parquet(paths['games']); g=g[g.season.isin([2025,2026])].copy()
g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); g=g.sort_values(['season','date','start_utc','game_id']); assert not g.game_id.duplicated().any()
p=pd.read_parquet(paths['participation']); p=p[p.season.isin([2025,2026])].copy(); players={}
for (gid,team),part in p.groupby(['game_id','team_id'],sort=False):
 if part.athlete_id.isna().any() or part.minutes.isna().any() or (~np.isfinite(part.minutes)).any() or (part.minutes<0).any() or part.athlete_id.duplicated().any(): continue
 m=part.loc[part.minutes>0,'minutes'].to_numpy()
 if len(m)<5 or not 190<=sum(m)<=300: continue
 players[(int(gid),int(team))]=float(np.sort(m)[-5:].sum()/sum(m))
l=pd.read_parquet(paths['closing_lines']); l=l[(l.season.isin([2025,2026]))&(l.phase=='explicit_close')].copy()
for col in ('home_ml','away_ml'): l=l[np.isfinite(l[col])&(l[col].abs()>=100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def implied(x): return np.where(x>0,100/(x+100),-x/(-x+100))
h=implied(l.home_ml.to_numpy()); a=implied(l.away_ml.to_numpy()); l['market']=h/(h+a); markets=l.set_index('game_id').market.to_dict()
history=collections.defaultdict(list); rows=[]; exclusions=collections.Counter()
for (season,date),day in g.groupby(['season','date'],sort=True):
 for r in day.itertuples(index=False):
  selected=(season==2025 and '2025-01-01'<=date<='2025-02-28') or (season==2026 and '2026-02-01'<=date<='2026-02-28')
  if not selected or not r.final or pd.isna(r.home_score) or pd.isna(r.away_score) or r.home_score==r.away_score: continue
  if r.game_id not in markets: exclusions['missing_close']+=1; continue
  previous=[history[(season,int(t))][-1:] for t in (r.home_id,r.away_id)]
  if any(not v for v in previous): exclusions['missing_prior']+=1; continue
  vals=[]; invalid=False
  for group in previous:
   v=group[0]; duration=(r.start_utc-v['start']).total_seconds()/3600
   if not v['valid'] or (v['id'],v['team']) not in players or not np.isfinite(duration) or duration<=0: invalid=True; break
   s=int(duration<=72); c=players[(v['id'],v['team'])]; o=min(3,v['ot']); vals.append((s,c,o,duration,v['id']))
  if invalid: exclusions['invalid_prior_or_participation']+=1; continue
  H,A=vals
  rows.append(dict(game_id=int(r.game_id),date=date,season=int(season),home_id=int(r.home_id),away_id=int(r.away_id),home_prior=H[4],away_prior=A[4],home_short=H[0],away_short=A[0],home_concentration=H[1],away_concentration=A[1],home_ot=H[2],away_ot=A[2],home_hours=H[3],away_hours=A[3],x1=H[0]*H[1]-A[0]*A[1],x2=H[0]*H[2]-A[0]*A[2],x3=H[0]*H[1]*H[2]-A[0]*A[1]*A[2],market=float(markets[r.game_id]),y=int(r.home_score>r.away_score)))
 for r in day.itertuples(index=False):
  periods=r.periods; regulation=r.regulation_periods
  valid=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score and pd.notna(periods) and pd.notna(regulation) and np.isfinite(periods) and np.isfinite(regulation) and float(periods).is_integer() and float(regulation).is_integer() and regulation>0 and periods>=regulation and pd.notna(r.start_utc))
  for team in (r.home_id,r.away_id): history[(season,int(team))].append(dict(id=int(r.game_id),team=int(team),valid=valid,start=r.start_utc,ot=int(periods-regulation) if valid else None))
d=pd.DataFrame(rows); train=d[d.season.eq(2025)].copy(); own=d[d.date.between('2026-02-01','2026-02-14')].copy(); market=d[d.date.between('2026-02-15','2026-02-28')].copy()
assert len(train)>10 and len(own)>0 and len(market)>0 and train.y.nunique()==2 and set(own.game_id).isdisjoint(set(market.game_id))
def matrix(d,kind):
 one=np.ones(len(d)); x=d[['x1','x2','x3']].to_numpy()
 if kind=='intercept': return one[:,None]
 if kind=='feature': return np.column_stack([one,x])
 return np.column_stack([one,logit(d.market),x])
def fit(kind):
 x=matrix(train,kind); y=train.y.to_numpy(); obj=lambda b:np.logaddexp(0,x@b).sum()-y@(x@b); grad=lambda b:x.T@(expit(x@b)-y)
 fit=minimize(obj,np.zeros(x.shape[1]),jac=grad,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 assert np.isfinite(fit.x).all() and np.max(np.abs(grad(fit.x)))<1e-4, (kind,fit.message,np.max(np.abs(grad(fit.x))))
 return fit.x
coeff={k:fit(k) for k in ('intercept','feature','market_plus')}
for k in ('intercept','feature'): own[k]=expit(matrix(own,k)@coeff[k])
market['market_plus']=expit(matrix(market,'market_plus')@coeff['market_plus']); rng=np.random.default_rng(421)
def score(frame,a,b):
 y=frame.y.to_numpy(); p=frame[a].to_numpy(); q=frame[b].to_numpy()
 def loss(v):
  t=np.clip(v,.001,.999); return {'brier':(v-y)**2,'logloss':-(y*np.log(t)+(1-y)*np.log1p(-t))}
 aa=loss(p); bb=loss(q); groups=[np.flatnonzero(frame.date.to_numpy()==day) for day in sorted(frame.date.unique())]; out={}
 for metric in ('brier','logloss'):
  delta=aa[metric]-bb[metric]; draws=[]
  for _ in range(2000):
   ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]); draws.append(delta[ix].mean())
  out[metric]={'delta':float(delta.mean()),'ci95':list(map(float,np.quantile(draws,[.025,.975])))}
 return out
def support(f):
 return {'n':len(f),'dates':f.date.nunique(),'short_ot_games':int(((f.home_short.eq(1)&f.home_ot.gt(0))|(f.away_short.eq(1)&f.away_ot.gt(0))).sum()),'x3_nonzero':int(f.x3.ne(0).sum())}
out={'hashes':hashes,'exclusions':dict(exclusions),'train':support(train),'own':support(own),'market':support(market),'coefficients':{k:list(map(float,v)) for k,v in coeff.items()},'own_scores':score(own,'feature','intercept'),'market_scores':score(market,'market_plus','market'),'bootstrap_draws':2000,'seed':421}
assert hashes=={k:sha(p) for k,p in paths.items()},'input changed during run'
train.to_csv(OUT/'training_rows.csv',index=False,float_format='%.17g'); own.to_csv(OUT/'standalone_rows.csv',index=False,float_format='%.17g'); market.to_csv(OUT/'market_rows.csv',index=False,float_format='%.17g'); (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for sample,key,frame in zip(samples,['own_scores','market_scores'],[own,market]):
 for metric,item in out[key].items(): look_ledger.register_look(sample,421,metric,item['delta'],item['ci95'],len(frame))
print(json.dumps(out,indent=2))
