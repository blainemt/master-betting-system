#!/usr/bin/env python3
import bisect,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
from scipy.optimize import minimize
R=Path(__file__).resolve().parents[3]; O=Path(__file__).resolve().parent
out=json.loads((O/'results.json').read_text())
for n in ('games','closing_lines','participation'): assert hashlib.sha256((R/'data/cbb'/f'{n}.parquet').read_bytes()).hexdigest()==out['hashes'][n]
g=pd.read_parquet(R/'data/cbb/games.parquet');g=g[g.season.isin([2025,2026])].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['season','date','start_utc','game_id'])
l=pd.read_parquet(R/'data/cbb/closing_lines.parquet');l=l[l.season.isin([2025,2026]) & l.phase.eq('explicit_close') & np.isfinite(l.home_ml) & np.isfinite(l.away_ml) & l.home_ml.abs().ge(100) & l.away_ml.abs().ge(100)].sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id').set_index('game_id')
p=pd.read_parquet(R/'data/cbb/participation.parquet');p=p[p.season.isin([2025,2026])].copy();p['bad']=p.athlete_id.isna()|p.minutes.isna()|(~np.isfinite(p.minutes))|(p.minutes<0)|p.duplicated(['game_id','team_id','athlete_id'],keep=False)
st=p.groupby(['game_id','team_id']).agg(bad=('bad','any'),n=('minutes',lambda x:(x>0).sum()),total=('minutes','sum'))
valid=set(st.index[(~st.bad)&(st.n>=5)&st.total.between(190,300)]);p=p[(~p.bad)&(p.minutes>0)].sort_values('minutes',ascending=False);p['rank']=p.groupby(['game_id','team_id']).cumcount();tops=p[p['rank']<5].groupby(['game_id','team_id']).minutes.sum();frac={k:float(tops.loc[k]/st.loc[k,'total']) for k in valid}
history={}
for r in g.itertuples(index=False):
 a,b=r.periods,r.regulation_periods
 ok=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score and pd.notna(a) and pd.notna(b) and np.isfinite(a) and np.isfinite(b) and float(a).is_integer() and float(b).is_integer() and b>0 and a>=b and pd.notna(r.start_utc))
 for t in (r.home_id,r.away_id):history.setdefault((r.season,int(t)),[]).append((r.date,int(r.game_id),ok,r.start_utc,int(a-b) if ok else None))
dates={k:[v[0] for v in a] for k,a in history.items()}
def rebuild(r):
 if not (r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score and r.game_id in l.index):return None
 vals=[]
 for team in (int(r.home_id),int(r.away_id)):
  k=(r.season,team);i=bisect.bisect_left(dates[k],r.date)
  if i<1:return None
  v=history[k][i-1];duration=(r.start_utc-v[3]).total_seconds()/3600
  if not v[2] or (v[1],team) not in frac or not np.isfinite(duration) or duration<=0:return None
  s=int(duration<=72);c=frac[(v[1],team)];o=min(3,v[4]);vals.append((s,c,o,v[1]))
 h,a=vals;line=l.loc[r.game_id]
 def ip(x):return 100/(x+100) if x>0 else -x/(-x+100)
 ph,pa=ip(line.home_ml),ip(line.away_ml)
 return [h[0]*h[1]-a[0]*a[1],h[0]*h[2]-a[0]*a[2],h[0]*h[1]*h[2]-a[0]*a[1]*a[2],ph/(ph+pa),int(r.home_score>r.away_score)], [h[3],a[3]]
source={int(r.game_id):r for r in g.itertuples(index=False)};frames=[pd.read_csv(O/n) for n in ('training_rows.csv','standalone_rows.csv','market_rows.csv')]
for frame in frames:
 assert frame.game_id.is_unique
 for z in frame.itertuples(index=False):
  v,ids=rebuild(source[z.game_id]);assert np.allclose(v,[z.x1,z.x2,z.x3,z.market,z.y],atol=1e-12);assert ids==[z.home_prior,z.away_prior]
train,own,mkt=frames; assert len(train)==out['train']['n'] and len(own)==out['own']['n'] and len(mkt)==out['market']['n']
y=train.y.to_numpy(); x=train[['x1','x2','x3']].to_numpy();X={'intercept':np.ones((len(y),1)),'feature':np.column_stack([np.ones(len(y)),x]),'market_plus':np.column_stack([np.ones(len(y)),logit(train.market),x])}; intervals={}
for k,mat in X.items():
 b=np.array(out['coefficients'][k]);grad=mat.T@(expit(mat@b)-y);assert max(abs(grad))<1e-4
 op=minimize(lambda z:np.logaddexp(0,mat@z).sum()-y@(mat@z),b,method='BFGS');assert max(abs(op.x-b))<1e-4
 if k=='intercept':continue
 pr=expit(mat@b);bread=np.linalg.inv(mat.T@((pr*(1-pr))[:,None]*mat));meat=np.zeros_like(bread);days=train.date.to_numpy();unique=np.unique(days)
 for day in unique:
  mask=days==day;sc=mat[mask].T@(y[mask]-pr[mask]);meat+=np.outer(sc,sc)
 cor=len(unique)/(len(unique)-1)*(len(y)-1)/(len(y)-mat.shape[1]);se=np.sqrt(np.diag(bread@meat@bread)*cor)[-1];intervals[k]=[float(b[-1]-1.96*se),float(b[-1]+1.96*se)]
rng=np.random.default_rng(421);verified={}
for frame,key,model,base in [(own,'own_scores','feature','intercept'),(mkt,'market_scores','market_plus','market')]:
 for name in (model,base):
  if name=='market':continue
  xx=frame[['x1','x2','x3']].to_numpy();one=np.ones(len(frame));mat=one[:,None] if name=='intercept' else np.column_stack([one,xx]) if name=='feature' else np.column_stack([one,logit(frame.market),xx]);assert np.allclose(expit(mat@out['coefficients'][name]),frame[name],atol=1e-12)
 yy=frame.y.to_numpy();pp=frame[model].to_numpy();qq=frame[base].to_numpy();groups=[np.flatnonzero(frame.date.to_numpy()==d) for d in sorted(frame.date.unique())]
 for metric in ('brier','logloss'):
  def loss(v):
   if metric=='brier':return (v-yy)**2
   v=np.clip(v,.001,.999);return -(yy*np.log(v)+(1-yy)*np.log1p(-v))
  delta=loss(pp)-loss(qq);draw=[]
  for _ in range(2000):
   ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draw.append(delta[ix].mean())
  ci=np.quantile(draw,[.025,.975]);ref=out[key][metric];assert np.isclose(delta.mean(),ref['delta'],atol=1e-12) and np.allclose(ci,ref['ci95'],atol=1e-12)
  verified[key+'_'+metric]={'delta':float(delta.mean()),'ci95':ci.tolist()}
verified.update(rows_rebuilt=sum(map(len,frames)),source_hashes_verified=True,training_rows=len(train),interaction_ci95=intervals)
(O/'verification.json').write_text(json.dumps(verified,indent=2)+'\n');print(json.dumps(verified,indent=2))
