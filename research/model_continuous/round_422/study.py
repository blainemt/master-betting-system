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
samples=['cbb_homewin_20261106_08_foulrotation_422','cbb_homewin_20261109_11_foulrotation_422']
assert all(look_ledger.look_count(s)==0 for s in samples)
paths={k:ROOT/'data/cbb'/f'{k}.parquet' for k in ('games','closing_lines','player_box_2027')}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
hashes={k:sha(p) for k,p in paths.items()}
g=pd.read_parquet(paths['games']); g=g[g.season.eq(2027)].copy(); g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); g=g.sort_values(['date','start_utc','game_id']); assert not g.game_id.duplicated().any()
p=pd.read_parquet(paths['player_box_2027']);p=p[p.season.eq(2027)].copy(); players={}
for (gid,team),part in p.groupby(['game_id','team_id'],sort=False):
 # DNP rows need not have box statistics; a DNP cannot be a designated starter.
 if part.athlete_id.isna().any() or part.athlete_id.duplicated().any() or part.starter.isna().any():continue
 active=part[part.minutes.notna() & (part.minutes>0)]
 if len(active)<5 or active.starter.sum()!=5 or part.starter.sum()!=5:continue
 if (~np.isfinite(active.minutes)).any() or (~np.isfinite(active.fouls)).any() or (active.fouls<0).any() or (active.minutes<0).any() or part.minutes.dropna().lt(0).any():continue
 total=active.minutes.sum()
 if not 190<=total<=300:continue
 b=float(active.loc[~active.starter,'minutes'].sum()/total);f=float((active.loc[active.starter,'fouls']>=4).sum()/5)
 players[(int(gid),int(team))]=(b,f)
l=pd.read_parquet(paths['closing_lines']);l=l[(l.season.eq(2027))&(l.phase=='explicit_close')].copy()
for col in ('home_ml','away_ml'):l=l[np.isfinite(l[col])&(l[col].abs()>=100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def implied(x):return np.where(x>0,100/(x+100),-x/(-x+100))
h=implied(l.home_ml.to_numpy());a=implied(l.away_ml.to_numpy());l['market']=h/(h+a);markets=l.set_index('game_id').market.to_dict()
history=collections.defaultdict(list);rows=[];exclusions=collections.Counter()
for date,day in g.groupby('date',sort=True):
 for r in day.itertuples(index=False):
  if not ('2026-11-01'<=date<='2026-11-11') or not r.final or pd.isna(r.home_score) or pd.isna(r.away_score) or r.home_score==r.away_score:continue
  if r.game_id not in markets:exclusions['missing_close']+=1;continue
  prev=[history[int(t)][-1:] for t in (r.home_id,r.away_id)]
  if any(not v for v in prev):exclusions['missing_prior']+=1;continue
  vals=[]
  for group in prev:
   v=group[0]
   if not v['valid'] or (v['id'],v['team']) not in players:break
   b,f=players[(v['id'],v['team'])];vals.append((b,f,v['id']))
  if len(vals)!=2:exclusions['invalid_prior_or_box']+=1;continue
  H,A=vals
  rows.append(dict(game_id=int(r.game_id),date=date,home_id=int(r.home_id),away_id=int(r.away_id),home_prior=H[2],away_prior=A[2],home_b=H[0],away_b=A[0],home_f=H[1],away_f=A[1],x1=H[0]-A[0],x2=H[1]-A[1],x3=H[0]*H[1]-A[0]*A[1],market=float(markets[r.game_id]),y=int(r.home_score>r.away_score)))
 for r in day.itertuples(index=False):
  valid=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score)
  for team in (r.home_id,r.away_id):history[int(team)].append(dict(id=int(r.game_id),team=int(team),valid=valid))
d=pd.DataFrame(rows);train=d[d.date.between('2026-11-01','2026-11-05')].copy();own=d[d.date.between('2026-11-06','2026-11-08')].copy();market=d[d.date.between('2026-11-09','2026-11-11')].copy()
assert len(train)>10 and len(own)>0 and len(market)>0 and train.y.nunique()==2 and set(own.game_id).isdisjoint(market.game_id), (len(train),len(own),len(market),exclusions)
def matrix(d,kind):
 one=np.ones(len(d));x=d[['x1','x2','x3']].to_numpy()
 if kind=='intercept':return one[:,None]
 if kind=='feature':return np.column_stack([one,x])
 return np.column_stack([one,logit(d.market),x])
def fit(kind):
 x=matrix(train,kind);y=train.y.to_numpy();obj=lambda b:np.logaddexp(0,x@b).sum()-y@(x@b);grad=lambda b:x.T@(expit(x@b)-y)
 fit=minimize(obj,np.zeros(x.shape[1]),jac=grad,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 assert np.isfinite(fit.x).all() and np.max(np.abs(grad(fit.x)))<1e-4,(kind,fit.message,np.max(np.abs(grad(fit.x))))
 return fit.x
coeff={k:fit(k) for k in ('intercept','feature','market_plus')}
for k in ('intercept','feature'):own[k]=expit(matrix(own,k)@coeff[k])
market['market_plus']=expit(matrix(market,'market_plus')@coeff['market_plus']);rng=np.random.default_rng(422)
def score(frame,a,b):
 y=frame.y.to_numpy();p=frame[a].to_numpy();q=frame[b].to_numpy()
 def loss(v):
  t=np.clip(v,.001,.999);return {'brier':(v-y)**2,'logloss':-(y*np.log(t)+(1-y)*np.log1p(-t))}
 aa=loss(p);bb=loss(q);groups=[np.flatnonzero(frame.date.to_numpy()==day) for day in sorted(frame.date.unique())];out={}
 for metric in ('brier','logloss'):
  delta=aa[metric]-bb[metric];draws=[]
  for _ in range(2000):
   ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draws.append(delta[ix].mean())
  out[metric]={'delta':float(delta.mean()),'ci95':list(map(float,np.quantile(draws,[.025,.975])))}
 return out
def support(f):return {'n':len(f),'dates':f.date.nunique(),'foul_affected_games':int(((f.home_f>0)|(f.away_f>0)).sum()),'x3_nonzero':int(f.x3.ne(0).sum())}
out={'hashes':hashes,'exclusions':dict(exclusions),'train':support(train),'own':support(own),'market':support(market),'coefficients':{k:list(map(float,v)) for k,v in coeff.items()},'own_scores':score(own,'feature','intercept'),'market_scores':score(market,'market_plus','market'),'bootstrap_draws':2000,'seed':422}
assert hashes=={k:sha(p) for k,p in paths.items()},'input changed during run'
train.to_csv(OUT/'training_rows.csv',index=False,float_format='%.17g');own.to_csv(OUT/'standalone_rows.csv',index=False,float_format='%.17g');market.to_csv(OUT/'market_rows.csv',index=False,float_format='%.17g');(OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for sample,key,frame in zip(samples,['own_scores','market_scores'],[own,market]):
 for metric,item in out[key].items():look_ledger.register_look(sample,422,metric,item['delta'],item['ci95'],len(frame))
print(json.dumps(out,indent=2))
