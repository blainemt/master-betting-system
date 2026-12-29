#!/usr/bin/env python3
import collections, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
R=Path(__file__).resolve().parents[3]; O=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'research/model_continuous'))
import look_ledger
samples=['cbb_homewin_book_20250201_14','cbb_homewin_book_20250215_28']
assert all(look_ledger.look_count(x)<3 for x in samples)
paths={n:R/'data/cbb'/f'{n}.parquet' for n in ('games','closing_lines','schedule_2024','schedule_2025')}
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
hashes={k:sha(v) for k,v in paths.items()}
g=pd.read_parquet(paths['games']);g=g[g.season.isin([2024,2025])].copy();g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['season','date','start_utc','game_id']);assert g.game_id.is_unique
s=pd.concat([pd.read_parquet(paths[f'schedule_{n}'],columns=['game_id','venue_id']) for n in (2024,2025)]);assert s.game_id.is_unique
v=s.set_index('game_id').venue_id.to_dict()
l=pd.read_parquet(paths['closing_lines']);l=l[l.season.isin([2024,2025])&l.phase.eq('explicit_close')].copy()
for c in ('home_ml','away_ml'):l=l[np.isfinite(l[c])&l[c].abs().ge(100)]
l=l.sort_values(['game_id','priority','provider_id','book'],kind='mergesort').drop_duplicates('game_id')
def imp(x):return np.where(x>0,100/(x+100),-x/(-x+100))
h=imp(l.home_ml.to_numpy());a=imp(l.away_ml.to_numpy());l['market']=h/(h+a);market=l.set_index('game_id').market.to_dict()
history=collections.defaultdict(list);rows=[];excluded=collections.Counter()
def good_venue(x):return pd.notna(x) and np.isfinite(x) and x>0
for (season,date),day in g.groupby(['season','date'],sort=True):
 for r in day.itertuples(index=False):
  selected=(season==2024 and '2024-01-01'<=date<='2024-02-29') or (season==2025 and '2025-02-01'<=date<='2025-02-28')
  if not selected or not r.final or pd.isna(r.home_score) or pd.isna(r.away_score) or r.home_score==r.away_score:continue
  if r.game_id not in market:excluded['missing_close']+=1;continue
  venue=v.get(r.game_id)
  if not good_venue(venue):excluded['missing_target_venue']+=1;continue
  pair=[]
  for team in (r.home_id,r.away_id):
   past=history[(season,int(team))]
   if not past:break
   prior=past[-1];hours=(r.start_utc-prior['start']).total_seconds()/3600
   if not prior['valid'] or not good_venue(prior['venue']) or not np.isfinite(hours) or hours<=0:break
   pair.append((prior['id'],int(prior['venue']!=venue),int(hours<=48),hours,int(prior['venue'])))
  if len(pair)<2:excluded['missing_or_invalid_previous']+=1;continue
  H,A=pair
  rows.append(dict(game_id=int(r.game_id),date=date,season=int(season),home_id=int(r.home_id),away_id=int(r.away_id),venue=int(venue),home_prev=H[0],away_prev=A[0],home_prev_venue=H[4],away_prev_venue=A[4],home_hours=H[3],away_hours=A[3],home_change=H[1],away_change=A[1],home_short=H[2],away_short=A[2],x1=H[1]-A[1],x2=H[2]-A[2],x3=H[1]*H[2]-A[1]*A[2],market=float(market[r.game_id]),y=int(r.home_score>r.away_score)))
 for r in day.itertuples(index=False):
  valid=bool(r.final and pd.notna(r.home_score) and pd.notna(r.away_score) and r.home_score!=r.away_score and pd.notna(r.start_utc))
  for team in (r.home_id,r.away_id):history[(season,int(team))].append(dict(id=int(r.game_id),valid=valid,start=r.start_utc,venue=v.get(r.game_id)))
d=pd.DataFrame(rows); train=d[d.season.eq(2024)].copy();own=d[d.date.between('2025-02-01','2025-02-14')].copy();test=d[d.date.between('2025-02-15','2025-02-28')].copy()
assert len(train)>10 and len(own)>0 and len(test)>0 and train.y.nunique()==2

def matrix(f,k):
 one=np.ones(len(f));x=f[['x1','x2','x3']].to_numpy()
 if k=='intercept':return one[:,None]
 if k=='feature':return np.column_stack([one,x])
 return np.column_stack([one,logit(f.market),x])
def fit(k):
 x=matrix(train,k);y=train.y.to_numpy();obj=lambda b:np.logaddexp(0,x@b).sum()-y@(x@b);grad=lambda b:x.T@(expit(x@b)-y)
 f=minimize(obj,np.zeros(x.shape[1]),jac=grad,method='BFGS',options={'gtol':1e-8,'maxiter':2000});assert np.isfinite(f.x).all() and np.max(np.abs(grad(f.x)))<1e-4,(k,f.message)
 return f.x
co={k:fit(k) for k in ('intercept','feature','market_plus')}
for k in ('intercept','feature'):own[k]=expit(matrix(own,k)@co[k])
test['market_plus']=expit(matrix(test,'market_plus')@co['market_plus']);rng=np.random.default_rng(430)
def score(f,a,b):
 y=f.y.to_numpy();p=f[a].to_numpy();q=f[b].to_numpy();groups=[np.flatnonzero(f.date.to_numpy()==d) for d in sorted(f.date.unique())];out={}
 for metric in ('brier','logloss'):
  def loss(x):
   if metric=='brier':return (x-y)**2
   x=np.clip(x,.001,.999);return -(y*np.log(x)+(1-y)*np.log1p(-x))
  delta=loss(p)-loss(q);draw=[]
  for _ in range(2000):draw.append(delta[np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))])].mean())
  out[metric]={'delta':float(delta.mean()),'ci95':np.quantile(draw,[.025,.975]).tolist()}
 return out
def support(f):return {'n':len(f),'dates':int(f.date.nunique()),'venue_change_sides':int(f.home_change.sum()+f.away_change.sum()),'short_sides':int(f.home_short.sum()+f.away_short.sum()),'short_changed_sides':int((f.home_change*f.home_short).sum()+(f.away_change*f.away_short).sum()),'interaction_nonzero_games':int(f.x3.ne(0).sum())}
out={'hashes':hashes,'exclusions':dict(excluded),'train':support(train),'own':support(own),'market':support(test),'coefficients':{k:list(map(float,v)) for k,v in co.items()},'own_scores':score(own,'feature','intercept'),'market_scores':score(test,'market_plus','market'),'bootstrap_draws':2000,'seed':430}
assert hashes=={k:sha(p) for k,p in paths.items()},'inputs changed'
for name,f in [('training',train),('standalone',own),('market',test)]:f.to_csv(O/(name+'_rows.csv'),index=False,float_format='%.17g')
(O/'results.json').write_text(json.dumps(out,indent=2)+'\n')
for sample,key,f in zip(samples,['own_scores','market_scores'],[own,test]):
 for metric,item in out[key].items():look_ledger.register_look(sample,430,metric,item['delta'],item['ci95'],len(f))
print(json.dumps(out,indent=2))
