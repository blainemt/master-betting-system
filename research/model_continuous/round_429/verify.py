#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[3];O=Path(__file__).resolve().parent
res=json.loads((O/'results.json').read_text())
for k,h in res['hashes'].items():assert hashlib.sha256((R/'data/cbb'/f'{k}.parquet').read_bytes()).hexdigest()==h
g=pd.read_parquet(R/'data/cbb/games.parquet');g=g[g.season.isin([2024,2025])].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['season','date','start_utc','game_id']);by_id=g.set_index('game_id')
l=pd.read_parquet(R/'data/cbb/closing_lines.parquet');l=l[l.phase.eq('explicit_close')&np.isfinite(l.home_ml)&np.isfinite(l.away_ml)&l.home_ml.abs().ge(100)&l.away_ml.abs().ge(100)].sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id').set_index('game_id')
p=pd.concat([pd.read_parquet(R/'data/cbb'/f'player_box_{yr}.parquet',columns=['game_id','team_id','athlete_id','minutes','starter','fouls','free_throws_attempted']) for yr in [2024,2025]],ignore_index=True);groups=p.groupby(['game_id','team_id']).indices
team={}
for r in g.itertuples():
 for t in [r.home_id,r.away_id]:team.setdefault((r.season,t),[]).append((r.date,r.game_id))
def bench(gid,tid):
 if (gid,tid) not in groups:return None
 a=p.iloc[groups[(gid,tid)]]
 if a.athlete_id.isna().any() or a.athlete_id.duplicated().any() or a.starter.isna().any():return None
 m=a.minutes.fillna(0);s=a.starter.astype(bool)
 if (~np.isfinite(m)).any() or (m<0).any() or (m>0).sum()<5 or (s&(m>0)).sum()!=5 or (s&(m<=0)).any() or not 190<=m.sum()<=300:return None
 pos=m>0
 foul=a.fouls;fta=a.free_throws_attempted
 if any(v[pos].isna().any() or (~np.isfinite(v[pos])).any() or (v[pos]<0).any() for v in (foul,fta)):return None
 return float(40*foul[pos&s].sum()/m[pos&s].sum()),float(200*fta[pos].sum()/m.sum())
def check(z):
 game=by_id.loc[z.game_id]; assert game.final and game.home_score!=game.away_score and z.y==int(game.home_score>game.away_score)
 pairs=[]
 for t in [game.home_id,game.away_id]:
  h=team[(game.season,t)]; ix=np.searchsorted([v[0] for v in h],z.date,side='left'); prev=h[max(ix-1,0):ix];assert len(prev)==1
  old=by_id.loc[prev[0][1]];assert old.final and pd.notna(old.home_score) and pd.notna(old.away_score) and old.home_score!=old.away_score
  workload=bench(prev[0][1],t);assert workload is not None
  hours=(game.start_utc-old.start_utc).total_seconds()/3600;assert hours>0
  pairs.append((workload[0],workload[1],hours,prev[0][1]))
 H,A=pairs
 assert [H[3],A[3]]==[z.home_prev,z.away_prev]
 assert np.allclose([H[0],A[0],H[1],A[1],H[2],A[2],H[0]-A[0],H[1]-A[1],H[0]*A[1]-A[0]*H[1]],[z.home_b,z.away_b,z.home_t,z.away_t,z.home_hours,z.away_hours,z.x1,z.x2,z.x3],atol=1e-12)
 def ip(a):return 100/(a+100) if a>0 else -a/(-a+100)
 line=l.loc[z.game_id];h=ip(line.home_ml);a=ip(line.away_ml);assert abs(h/(h+a)-z.market)<1e-12
frames={name:pd.read_csv(O/(name+'_rows.csv')) for name in ('training','standalone','market')}
for name,frame in frames.items():
 assert frame.game_id.is_unique
 for z in frame.itertuples():check(z)
train=frames['training'];y=train.y.to_numpy()
for name in ('intercept','feature','market_plus'):
 x=np.ones((len(train),1)) if name=='intercept' else np.column_stack([np.ones(len(train)),train[['x1','x2','x3']]]) if name=='feature' else np.column_stack([np.ones(len(train)),logit(train.market),train[['x1','x2','x3']]])
 assert np.max(np.abs(x.T@(expit(x@np.array(res['coefficients'][name]))-y)))<1e-4
rng=np.random.default_rng(429);scores={}
for fname,key,model,base in [('standalone','own_scores','feature','intercept'),('market','market_scores','market_plus','market')]:
 f=frames[fname];assert len(f)==res['own' if fname=='standalone' else 'market']['n'];x=f[['x1','x2','x3']].to_numpy();modelx=np.column_stack([np.ones(len(f)),x]) if model=='feature' else np.column_stack([np.ones(len(f)),logit(f.market),x]);assert np.allclose(expit(modelx@np.array(res['coefficients'][model])),f[model],atol=1e-12)
 if base=='intercept':assert np.allclose(expit(res['coefficients'][base][0]),f[base],atol=1e-12)
 y=f.y.to_numpy();p=f[model].to_numpy();q=f[base].to_numpy();dates=[np.flatnonzero(f.date.to_numpy()==d) for d in sorted(f.date.unique())]
 for metric in ('brier','logloss'):
  def loss(v):
   if metric=='brier':return (v-y)**2
   v=np.clip(v,.001,.999);return -(y*np.log(v)+(1-y)*np.log1p(-v))
  delta=loss(p)-loss(q);draw=[]
  for _ in range(2000):draw.append(delta[np.concatenate([dates[i] for i in rng.integers(0,len(dates),len(dates))])].mean())
  ci=np.quantile(draw,[.025,.975]);ref=res[key][metric];assert np.isclose(delta.mean(),ref['delta'],atol=1e-12) and np.allclose(ci,ref['ci95'],atol=1e-12)
  scores[key+'_'+metric]={'delta':float(delta.mean()),'ci95':ci.tolist()}
assert len(train)==res['train']['n']
out={'source_hashes_verified':True,'rows_rebuilt':sum(len(f) for f in frames.values()),'scores':scores};(O/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
# Independent sandwich reconstruction from observation scores aggregated by date.
u=json.loads((O/'coefficient_uncertainty.json').read_text())
for name in ('feature','market_plus'):
 x=np.column_stack([np.ones(len(train)),train[['x1','x2','x3']]]) if name=='feature' else np.column_stack([np.ones(len(train)),logit(train.market),train[['x1','x2','x3']]])
 b=np.array(res['coefficients'][name]);pred=expit(x@b);H=x.T@((pred*(1-pred))[:,None]*x);V=np.linalg.inv(H)
 score=x*(train.y.to_numpy()-pred)[:,None];groups=pd.DataFrame(score).groupby(train.date).sum().to_numpy();G=len(groups);N=len(train);v=V@(groups.T@groups)@V*G/(G-1)*(N-1)/(N-len(b));se=np.sqrt(v[-1,-1]);assert np.isclose(se,u[name]['cluster_se'],rtol=1e-10)
