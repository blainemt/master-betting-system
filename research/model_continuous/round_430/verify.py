#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[3];O=Path(__file__).resolve().parent
res=json.loads((O/'results.json').read_text())
for name,h in res['hashes'].items():
 with (R/'data/cbb'/f'{name}.parquet').open('rb') as f:
  assert hashlib.file_digest(f,'sha256').hexdigest()==h
g=pd.read_parquet(R/'data/cbb/games.parquet');g=g[g.season.isin([2024,2025])].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['season','date','start_utc','game_id']);by=g.set_index('game_id')
s=pd.concat([pd.read_parquet(R/'data/cbb'/f'schedule_{yr}.parquet',columns=['game_id','venue_id']) for yr in [2024,2025]]).set_index('game_id');assert s.index.is_unique
l=pd.read_parquet(R/'data/cbb/closing_lines.parquet');l=l[l.phase.eq('explicit_close')&np.isfinite(l.home_ml)&np.isfinite(l.away_ml)&l.home_ml.abs().ge(100)&l.away_ml.abs().ge(100)].sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id').set_index('game_id')
team={}
for r in g.itertuples():
 for t in [r.home_id,r.away_id]:team.setdefault((r.season,t),[]).append((r.date,r.game_id))
def ip(a):return 100/(a+100) if a>0 else -a/(-a+100)
def check(z):
 game=by.loc[z.game_id];assert game.final and pd.notna(game.home_score) and pd.notna(game.away_score) and game.home_score!=game.away_score and z.y==int(game.home_score>game.away_score)
 assert z.venue==s.loc[z.game_id].venue_id and z.venue>0
 H=[]
 for t in [game.home_id,game.away_id]:
  q=team[(game.season,t)];ix=np.searchsorted([a[0] for a in q],z.date,side='left');assert ix>0
  prior=by.loc[q[ix-1][1]];assert prior.final and pd.notna(prior.home_score) and pd.notna(prior.away_score) and prior.home_score!=prior.away_score
  prev=int(prior.name);v=s.loc[prev].venue_id;hours=(game.start_utc-prior.start_utc).total_seconds()/3600;assert v>0 and hours>0
  H.append((prev,v,hours,int(v!=z.venue),int(hours<=48)))
 a,b=H
 assert (a[0],b[0],a[1],b[1])==(z.home_prev,z.away_prev,z.home_prev_venue,z.away_prev_venue)
 assert np.allclose([a[2],b[2]],[z.home_hours,z.away_hours],atol=1e-10)
 assert (a[3],b[3],a[4],b[4])==(z.home_change,z.away_change,z.home_short,z.away_short)
 assert (a[3]-b[3],a[4]-b[4],a[3]*a[4]-b[3]*b[4])==(z.x1,z.x2,z.x3)
 q=l.loc[z.game_id];h=ip(q.home_ml);away=ip(q.away_ml);assert abs(h/(h+away)-z.market)<1e-12
frames={n:pd.read_csv(O/(n+'_rows.csv')) for n in ('training','standalone','market')}
for name,frame in frames.items():
 assert frame.game_id.is_unique
 for z in frame.itertuples():check(z)
 key={'training':'train','standalone':'own','market':'market'}[name];sp=res[key]
 assert len(frame)==sp['n'] and frame.date.nunique()==sp['dates']
 assert (frame.home_change.sum()+frame.away_change.sum())==sp['venue_change_sides']
 assert (frame.home_short.sum()+frame.away_short.sum())==sp['short_sides']
 assert ((frame.home_short*frame.home_change).sum()+(frame.away_short*frame.away_change).sum())==sp['short_changed_sides']
 assert frame.x3.ne(0).sum()==sp['interaction_nonzero_games']
train=frames['training'];y=train.y.to_numpy()
def matrix(f,k):
 x=f[['x1','x2','x3']].to_numpy();one=np.ones(len(f))
 return one[:,None] if k=='intercept' else np.column_stack([one,x]) if k=='feature' else np.column_stack([one,logit(f.market),x])
for name in ('intercept','feature','market_plus'):
 x=matrix(train,name);assert np.max(np.abs(x.T@(expit(x@np.array(res['coefficients'][name]))-y)))<1e-4
rng=np.random.default_rng(430);scores={}
for fname,key,model,base in [('standalone','own_scores','feature','intercept'),('market','market_scores','market_plus','market')]:
 f=frames[fname];assert np.allclose(expit(matrix(f,model)@np.array(res['coefficients'][model])),f[model],atol=1e-12)
 if base=='intercept':assert np.allclose(expit(res['coefficients'][base][0]),f[base],atol=1e-12)
 y=f.y.to_numpy();p=f[model].to_numpy();q=f[base].to_numpy();groups=[np.flatnonzero(f.date.to_numpy()==d) for d in sorted(f.date.unique())]
 for metric in ('brier','logloss'):
  def loss(v):
   if metric=='brier':return (v-y)**2
   v=np.clip(v,.001,.999);return -(y*np.log(v)+(1-y)*np.log1p(-v))
  delta=loss(p)-loss(q);draw=[]
  for _ in range(2000):draw.append(delta[np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))])].mean())
  ci=np.quantile(draw,[.025,.975]);ref=res[key][metric];assert np.isclose(delta.mean(),ref['delta'],atol=1e-12) and np.allclose(ci,ref['ci95'],atol=1e-12)
  scores[key+'_'+metric]={'delta':float(delta.mean()),'ci95':ci.tolist()}
out={'source_hashes_verified':True,'rows_rebuilt':sum(len(f) for f in frames.values()),'scores':scores};(O/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
