#!/usr/bin/env python3
import bisect,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.optimize import minimize
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[3]; O=Path(__file__).resolve().parent
out=json.loads((O/'results.json').read_text())
for name in ('games','closing_lines','participation'):
 assert hashlib.sha256((R/'data/cbb'/f'{name}.parquet').read_bytes()).hexdigest()==out['hashes'][name]
g=pd.read_parquet(R/'data/cbb/games.parquet'); g=g[g.season.isin([2025,2026])].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['season','date','start_utc','game_id'])
l=pd.read_parquet(R/'data/cbb/closing_lines.parquet'); l=l[l.season.isin([2025,2026]) & l.phase.eq('explicit_close') & np.isfinite(l.home_ml) & np.isfinite(l.away_ml) & l.home_ml.abs().ge(100) & l.away_ml.abs().ge(100)].sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id').set_index('game_id')
p=pd.read_parquet(R/'data/cbb/participation.parquet'); p=p[p.season.isin([2025,2026])].copy()
p['bad']=p.athlete_id.isna()|p.minutes.isna()|(~np.isfinite(p.minutes))|(p.minutes<0)|p.duplicated(['game_id','team_id','athlete_id'],keep=False)
stats=p.groupby(['game_id','team_id']).agg(bad=('bad','any'),n=('minutes',lambda v:(v>0).sum()))
valid=set(stats.index[(~stats.bad)&(stats.n>=5)])
p=p[(~p.bad)&(p.minutes>0)]
player={}
for r in p.itertuples(index=False):
 key=(int(r.game_id),int(r.team_id))
 if key in valid: player.setdefault(key,{})[int(r.athlete_id)]=float(r.minutes)
team={}
for r in g.itertuples(index=False):
 ok=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score)
 for t,s,o in ((r.home_id,r.home_score,r.away_score),(r.away_id,r.away_score,r.home_score)):
  team.setdefault((r.season,int(t)),[]).append((r.date,int(r.game_id),ok,float(s-o) if ok else None))
dates={k:[v[0] for v in a] for k,a in team.items()}
def reconstruct(r):
 if not (r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score and r.game_id in l.index): return None
 vals=[];ids=[]
 for t in (int(r.home_id),int(r.away_id)):
  k=(r.season,t); i=bisect.bisect_left(dates[k],r.date); a=team[k][max(0,i-2):i]
  if len(a)<2 or any(not x[2] or (x[1],t) not in player for x in a):return None
  old=player[(a[0][1],t)];last=player[(a[1][1],t)]
  frac=sum(last[x] for x in last.keys() & old.keys())/sum(last.values());m=max(-2,min(2,a[1][3]/20));vals.append((frac,m));ids.extend([a[0][1],a[1][1]])
 (hc,hm),(ac,am)=vals;line=l.loc[r.game_id]
 def ip(v):return 100/(v+100) if v>0 else -v/(-v+100)
 h=ip(line.home_ml);a=ip(line.away_ml)
 return [hc-ac,hm-am,hc*hm-ac*am,h/(h+a),int(r.home_score>r.away_score)],ids
train=[]; train_dates=[]
for r in g[(g.season==2025)&g.date.between('2025-01-01','2025-02-28')].itertuples(index=False):
 v=reconstruct(r)
 if v is not None:train.append(v[0]);train_dates.append(r.date)
train=np.array(train); assert len(train)==out['train_n'];y=train[:,-1]
matrices={'intercept':np.ones((len(y),1)),'feature':np.column_stack([np.ones(len(y)),train[:,:3]]),'market_plus':np.column_stack([np.ones(len(y)),logit(train[:,3]),train[:,:3]])}
maxcoef=0
for k,X in matrices.items():
 b=np.array(out['coefficients'][k]); assert np.linalg.norm(X.T@(expit(X@b)-y),ord=np.inf)<1e-4
 opt=minimize(lambda z: np.logaddexp(0,X@z).sum()-y@(X@z),b,method='BFGS',options={'gtol':1e-8});maxcoef=max(maxcoef,float(np.max(np.abs(opt.x-b))))
source={int(r.game_id):r for r in g.itertuples(index=False)};rng=np.random.default_rng(420); result={};checked=0
for filename,key,model,baseline in [('standalone_rows.csv','own_scores','feature','intercept'),('market_rows.csv','market_scores','market_plus','market')]:
 frame=pd.read_csv(O/filename);assert frame.game_id.is_unique
 for z in frame.itertuples(index=False):
  v,ids=reconstruct(source[z.game_id]);assert np.allclose(v,[z.x1,z.x2,z.x3,z.market,z.y],atol=1e-12); assert ids==[z.home_old,z.home_last,z.away_old,z.away_last]
  for name in [model]+([baseline] if baseline!='market' else []):
   x=np.array([1] if name=='intercept' else [1,z.x1,z.x2,z.x3] if name=='feature' else [1,logit(z.market),z.x1,z.x2,z.x3]);assert abs(expit(x@np.array(out['coefficients'][name]))-getattr(z,name))<1e-12
  checked+=1
 yy=frame.y.to_numpy();pp=frame[model].to_numpy();qq=frame[baseline].to_numpy();groups=[np.flatnonzero(frame.date.to_numpy()==d) for d in sorted(frame.date.unique())]
 for metric in ('brier','logloss'):
  def loss(v):
   if metric=='brier':return (v-yy)**2
   v=np.clip(v,.001,.999);return -(yy*np.log(v)+(1-yy)*np.log1p(-v))
  delta=loss(pp)-loss(qq);draw=[]
  for _ in range(2000):
   ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draw.append(delta[ix].mean())
  ci=np.quantile(draw,[.025,.975]);ref=out[key][metric];assert np.isclose(delta.mean(),ref['delta'],atol=1e-12) and np.allclose(ci,ref['ci95'],atol=1e-12)
  result[key+'_'+metric]={'delta':float(delta.mean()),'ci95':ci.tolist()}
coef_ci={}
for k in ('feature','market_plus'):
 X=matrices[k]; b=np.array(out['coefficients'][k]); pr=expit(X@b); bread=np.linalg.inv(X.T@((pr*(1-pr))[:,None]*X)); meat=np.zeros_like(bread); dd=np.array(train_dates); unique=np.unique(dd)
 for date in unique:
  m=dd==date; sc=X[m].T@(y[m]-pr[m]); meat+=np.outer(sc,sc)
 correction=len(unique)/(len(unique)-1)*(len(y)-1)/(len(y)-X.shape[1]);se=np.sqrt(np.diag(bread@meat@bread)*correction)[-1]
 coef_ci[k]={'interaction':float(b[-1]),'ci95':[float(b[-1]-1.96*se),float(b[-1]+1.96*se)]}
result.update(train_n=len(train),rows_verified=checked,max_coefficient_refit_difference=maxcoef,source_hashes_verified=True,clustered_coefficient_ci=coef_ci)
(O/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
