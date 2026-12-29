#!/usr/bin/env python3
import bisect, hashlib, json
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
R=Path(__file__).resolve().parents[3]; O=Path(__file__).resolve().parent
out=json.loads((O/'results.json').read_text())
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for x in iter(lambda:f.read(1048576),b''):h.update(x)
 return h.hexdigest()
for n,v in out['hashes'].items():assert sha(R/'data/cbb'/f'{n}.parquet')==v
g=pd.read_parquet(R/'data/cbb/games.parquet');g=g[g.season.eq(2027)].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['date','start_utc','game_id'])
b=pd.read_parquet(R/'data/cbb/player_box_2027.parquet'); b=b[b.season.eq(2027)]
l=pd.read_parquet(R/'data/cbb/closing_lines.parquet');l=l[(l.season.eq(2027))&(l.phase=='explicit_close')&(l.home_ml.abs()>=100)&(l.away_ml.abs()>=100)&np.isfinite(l.home_ml)&np.isfinite(l.away_ml)].sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id').set_index('game_id')
source={int(r.game_id):r for r in g.itertuples(index=False)}; hist={}
for r in g.itertuples(index=False):
 for team in (r.home_id,r.away_id):hist.setdefault(int(team),[]).append((r.date,int(r.game_id)))
frames=[pd.read_csv(O/n) for n in ('training_rows.csv','standalone_rows.csv','market_rows.csv')]
for frame in frames:
 assert frame.game_id.is_unique
 for z in frame.itertuples(index=False):
  game=source[z.game_id]; assert game.final and int(game.home_score>game.away_score)==z.y
  vals=[]
  for team,prior in ((z.home_id,z.home_prior),(z.away_id,z.away_prior)):
   history=hist[team];i=bisect.bisect_left(history,(z.date,-1));assert i>0 and history[i-1][1]==prior
   old=source[prior];assert old.final and old.home_score!=old.away_score
   part=b[(b.game_id==prior)&(b.team_id==team)];assert not part.athlete_id.duplicated().any() and part.starter.notna().all() and part.starter.sum()==5
   active=part[part.minutes.notna() & (part.minutes>0)];assert len(active)>=5 and active.starter.sum()==5 and np.isfinite(active.fouls).all() and active.fouls.ge(0).all()
   total=active.minutes.sum();assert 190<=total<=300
   vals.append((active.loc[~active.starter,'minutes'].sum()/total, (active.loc[active.starter,'fouls']>=4).sum()/5))
  (hb,hf),(ab,af)=vals;assert np.allclose([hb,ab,hf,af,hb-ab,hf-af,hb*hf-ab*af],[z.home_b,z.away_b,z.home_f,z.away_f,z.x1,z.x2,z.x3],atol=1e-12)
  line=l.loc[z.game_id]
  def imp(v):return 100/(v+100) if v>0 else -v/(100-v)
  ph,pa=imp(line.home_ml),imp(line.away_ml);assert abs(ph/(ph+pa)-z.market)<1e-12
train,own,market=frames
assert [len(f) for f in frames]==[out[k]['n'] for k in ('train','own','market')]
x=train[['x1','x2','x3']].to_numpy();y=train.y.to_numpy();one=np.ones(len(train)); matrices={'intercept':one[:,None], 'feature':np.column_stack([one,x]),'market_plus':np.column_stack([one,logit(train.market),x])};intervals={}
for k,X in matrices.items():
 coef=np.array(out['coefficients'][k]);assert np.max(np.abs(X.T@(expit(X@coef)-y)))<1e-4
 fit=minimize(lambda q: np.logaddexp(0,X@q).sum()-y@(X@q),coef,method='BFGS');assert np.max(np.abs(fit.x-coef))<1e-4
 if k=='intercept':continue
 # With only two independent training dates, the asymptotic cluster interval is unreliable.
 # Record that limitation rather than present a false precise CI.
 intervals[k]='unavailable: two training date clusters'
rng=np.random.default_rng(422);scores={}
for frame,key,model,base in [(own,'own_scores','feature','intercept'),(market,'market_scores','market_plus','market')]:
 xx=frame[['x1','x2','x3']].to_numpy();ones=np.ones(len(frame))
 for name in (model,base):
  if name=='market':continue
  X=ones[:,None] if name=='intercept' else np.column_stack([ones,xx]) if name=='feature' else np.column_stack([ones,logit(frame.market),xx])
  assert np.allclose(expit(X@out['coefficients'][name]),frame[name],atol=1e-12)
 yy=frame.y.to_numpy();p=frame[model].to_numpy();q=frame[base].to_numpy();groups=[np.flatnonzero(frame.date.to_numpy()==d) for d in sorted(frame.date.unique())]
 for metric in ('brier','logloss'):
  def loss(v):
   if metric=='brier':return (v-yy)**2
   v=np.clip(v,.001,.999);return -(yy*np.log(v)+(1-yy)*np.log1p(-v))
  delta=loss(p)-loss(q);draw=[]
  for _ in range(2000):
   ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draw.append(delta[ix].mean())
  ci=np.quantile(draw,[.025,.975]);ref=out[key][metric];assert np.isclose(delta.mean(),ref['delta'],atol=1e-12) and np.allclose(ci,ref['ci95'],atol=1e-12)
  scores[key+'_'+metric]={'delta':float(delta.mean()),'ci95':ci.tolist()}
scores.update(rows_rebuilt=sum(map(len,frames)),source_hashes_verified=True,training_interaction_intervals=intervals)
(O/'verification.json').write_text(json.dumps(scores,indent=2)+'\n');print(json.dumps(scores,indent=2))
