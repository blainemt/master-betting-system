"""Strict earlier-date NFL feature construction and distribution models."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
import sys,pickle,math,json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson,nbinom,norm
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge,PoissonRegressor
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
ROOT=Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT))
from models.harness import norm_name
from models.nfl import wr6_prob
HERE=Path(__file__).parent
MARKETS={'targets6':('targets',['WR'],5.5),'player_receptions':('receptions',['WR','TE'],3.5),'player_reception_yds':('receiving_yards',['WR','TE'],49.5),'player_pass_yds':('passing_yards',['QB'],224.5),'player_rush_yds':('rushing_yards',['RB'],49.5)}
STATS=['targets','receptions','receiving_yards','attempts','passing_yards','carries','rushing_yards','target_share','air_yards_share','wopr','receiving_air_yards','snap']
def _abbr(full):
 parts=str(full).replace('.',' ').split()
 return (parts[0][0]+'.'+' '.join(parts[1:])).lower() if len(parts)>1 else str(full).lower()
def _snap_abbrev_fallback(d,snaps_raw):
 """Fill snap for rows the full-name join missed, matching game_id+team+'F.Last' (nflverse player_name) when unique."""
 g=snaps_raw.assign(abbr=snaps_raw.player.map(_abbr)).groupby(['game_id','team','namekey'],as_index=False).agg(snap_fb=('offense_pct','max'),abbr=('abbr','first'))
 used=d.loc[d.snap.notna(),['game_id','team','namekey']].drop_duplicates()
 g=g.merge(used,on=['game_id','team','namekey'],how='left',indicator=True);g=g[g._merge=='left_only']
 g=g[~g.duplicated(['game_id','team','abbr'],keep=False)][['game_id','team','abbr','snap_fb']]
 d=d.copy();d['_abbr']=d.player_name.astype(str).str.replace(' ','').str.lower()
 d=d.merge(g.rename(columns={'abbr':'_abbr'}),on=['game_id','team','_abbr'],how='left')
 d['snap']=d.snap.fillna(d.snap_fb)
 return d.drop(columns=['_abbr','snap_fb'])
def load():
 games=pd.read_csv(ROOT/'data/raw/nfl_games.csv').set_index('game_id',drop=False)
 d=pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_week_{s}.csv',low_memory=False) for s in range(2020,2027)],ignore_index=True)
 d=d[d.position.isin(['WR','TE','QB','RB']) & d.player_id.notna()].copy()
 d['date']=d.game_id.map(games.gameday); d=d[d.date.notna()]
 d['namekey']=d.player_display_name.map(norm_name)
 snaps=pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_v2/snap_counts_{s}.csv') for s in range(2020,2027)])
 snaps['namekey']=snaps.player.map(norm_name); snaps_raw=snaps
 snaps=snaps.groupby(['game_id','team','namekey'],as_index=False).offense_pct.max().rename(columns={'offense_pct':'snap'})
 d=d.merge(snaps,on=['game_id','team','namekey'],how='left')
 d=_snap_abbrev_fallback(d,snaps_raw)  # Bugs Dec 9: Kenny/Kenneth Gainwell, Bam/Zonovan Knight never matched -> snap 0
 for c in STATS:d[c]=pd.to_numeric(d[c],errors='coerce').fillna(0)
 return d.sort_values(['date','game_id','player_id']),games

def build(d,games,future=None,future_only=False):
 """Batch date updates prohibit even same-day earlier games entering history."""
 histories={};teamhist={};defhist={};out=[]
 records=d.to_dict('records')
 if future:records+=future
 records.sort(key=lambda r:r['date'])
 from itertools import groupby
 for date,batch in groupby(records,key=lambda r:r['date']):
  batch=list(batch)
  for r in batch:
   # Serving needs future rows only; all actual rows still update the exact
   # same player/team/defense histories below. Avoid a full training panel.
   if future_only and not r.get('future'):continue
   h=histories.get(r['player_id'],[]);spell=[]
   for x in reversed(h):
    if x['team']!=r['team']:break
    if (pd.Timestamp(date)-pd.Timestamp(x['date'])).days<=365:spell.append(x)
   spell=spell[::-1]
   if len(spell)<3:continue
   a=spell[-8:];g=games.loc[r['game_id']];home=r['team']==g.home_team;opp=g.away_team if home else g.home_team
   f={}
   for c in STATS:
    for n in (3,8):f[f'{c}{n}']=float(np.mean([x[c] for x in spell[-n:]]))
    if c in ['target_share','air_yards_share','snap']:f[c+'_ewma']=float(pd.Series([x[c] for x in a]).ewm(alpha=.35,adjust=False).mean().iloc[-1])
   f['history_n']=len(a);f['home']=int(home);f['rest']=min(30,(pd.Timestamp(date)-pd.Timestamp(a[-1]['date'])).days)
   f['is_te']=int(r['position']=='TE');f['week']=r['week']
   total=g.total_line if pd.notna(g.total_line) else 44.;spread=g.spread_line if pd.notna(g.spread_line) else 0.
   f['total_line']=float(total);f['implied_total']=float(total/2+(spread/2 if home else -spread/2))
   f['line_missing']=int(pd.isna(g.total_line) or pd.isna(g.spread_line));f['dome']=int(g.roof in ('dome','closed'))
   th=teamhist.get(r['team'],[])[-8:]
   f['team_attempts']=float(np.mean([x[1] for x in th])) if th else 34.
   f['team_pass_rate']=float(np.mean([x[1]/max(x[1]+x[2],1) for x in th])) if th else .57
   f['routes_proxy']=f['snap_ewma']*f['team_attempts']
   dh=defhist.get((opp,r['position']),[])[-8:]
   for i,c in enumerate(['targets_allowed','yards_allowed']):f['opp_'+c]=float(np.mean([x[i+1] for x in dh])) if dh else (15. if i==0 else 150.)
   weather=[x for x in teamhist.get(r['team'],[]) if x[3] is not None][-8:]
   f['prior_temp']=float(np.mean([x[3] for x in weather])) if weather else 60.
   wind=[x[4] for x in teamhist.get(r['team'],[])[-8:] if x[4] is not None]
   f['prior_wind']=float(np.mean(wind)) if wind else 5.
   sources=[a[-1]['date']]+([th[-1][0]] if th else [])+([dh[-1][0]] if dh else [])
   z={k:r.get(k) for k in ['player_id','player_display_name','position','team','season','week','game_id','date']}
   z.update(f);z['features_asof']=max(sources)
   for market,(target,positions,fixed) in MARKETS.items():
    if r['position'] not in positions:continue
    if market=='player_pass_yds' and f['attempts3']<10:continue
    z2=z.copy();z2.update(market=market,y=r.get(target,np.nan),line=math.floor(np.mean([x[target] for x in spell[-10:]]))+.5,fixed_line=fixed)
    out.append(z2)
  actual=[r for r in batch if not r.get('future')]
  for r in actual:histories.setdefault(r['player_id'],[]).append(r)
  for (gid,team),b in pd.DataFrame(actual).groupby(['game_id','team']) if actual else []:
   g=games.loc[gid];teamhist.setdefault(team,[]).append((date,float(b.attempts.sum()),float(b.carries.sum()),float(g.temp) if pd.notna(g.temp) else None,float(g.wind) if pd.notna(g.wind) else None))
   opp=g.away_team if team==g.home_team else g.home_team
   for pos,c in b.groupby('position'):defhist.setdefault((opp,pos),[]).append((date,float(c.targets.sum()),float(c.receiving_yards.sum())))
 return pd.DataFrame(out)
META=['player_id','player_display_name','position','team','season','game_id','date','features_asof','market','y','line','fixed_line']
def features(frame):return [c for c in frame.columns if c not in META]
def baseline_cols(m):
 if m=='player_pass_yds':return ['attempts8','attempts3','passing_yards8','passing_yards3']
 if m=='player_rush_yds':return ['carries8','carries3','rushing_yards8','rushing_yards3']
 return ['targets8','targets3','receptions8','receptions3','receiving_yards8','receiving_yards3']
class Model:
 def __init__(self,family,market,cols):self.family=family;self.market=market;self.cols=cols;self.count=market in ('targets6','player_receptions')
 def fit(self,d):
  self.use=baseline_cols(self.market) if self.family=='v1' else self.cols
  X=d[self.use].values;y=d.y.values
  if self.family=='ensemble':
   self.members=[Model(f,self.market,self.cols).fit(d) for f in ('glm','xgboost','lightgbm')];self.est=None
  else:
   if self.family=='v1': est=make_pipeline(StandardScaler(),Ridge(alpha=5))
   elif self.family=='glm':est=make_pipeline(StandardScaler(),PoissonRegressor(alpha=.1,max_iter=300)) if self.count else make_pipeline(StandardScaler(),Ridge(alpha=100))
   elif self.family=='xgboost':est=XGBRegressor(n_estimators=130,max_depth=2,learning_rate=.035,min_child_weight=35,subsample=.85,colsample_bytree=.85,reg_lambda=20,objective='count:poisson' if self.count else 'reg:tweedie',tweedie_variance_power=1.3,n_jobs=2,random_state=71)
   else:est=LGBMRegressor(n_estimators=130,num_leaves=7,learning_rate=.035,min_child_samples=90,reg_lambda=20,objective='poisson' if self.count else 'tweedie',tweedie_variance_power=1.3,n_jobs=2,verbosity=-1,random_state=71)
   est.fit(X,np.maximum(y,0) if self.family in ('xgboost','lightgbm') else y);self.est=est
  mu=self.mean(d)
  self.disp=max(0,float(np.sum((y-mu)**2-y)/max(np.sum(mu**2),1))) if self.count else 0
  # v1 receptions uses its specified Poisson distribution.
  if self.family=='v1':self.disp=0
  self.res=np.quantile((y-mu)/self.scale(mu),np.linspace(.001,.999,999))
  self.band=max(.08,float(np.std(self.res)*len(y)**(-.2)*.5))
  return self
 def mean(self,d):
  if self.family=='ensemble':return np.mean([m.mean(d) for m in self.members],axis=0)
  return np.maximum(.05,self.est.predict(d[self.use].values))
 def scale(self,mu):return np.sqrt(np.maximum(mu,1)) if self.market!='player_pass_yds' else np.ones_like(mu)
 def prob(self,d,line):
  mu=self.mean(d);line=np.broadcast_to(np.asarray(line),mu.shape)
  if self.count:
   p=nbinom.sf(np.floor(line),1/self.disp,(1/self.disp)/(1/self.disp+mu)) if self.disp>1e-5 else poisson.sf(np.floor(line),mu)
   if self.family=='v1' and self.market=='targets6':
    p=p.copy();ix=np.isclose(line,5.5)
    p[ix]=[wr6_prob({'p8':a,'p3':b}) for a,b in d.loc[ix,['targets8','targets3']].values]
   return np.clip(p,1e-6,1-1e-6)
  t=(line-mu)/self.scale(mu)
  return np.clip(np.mean(norm.sf((t[:,None]-self.res[None,:])/self.band),axis=1),1e-6,1-1e-6)
 def logscore(self,d):
  mu=self.mean(d);y=d.y.values
  if self.count:
   lp=nbinom.logpmf(y,1/self.disp,(1/self.disp)/(1/self.disp+mu)) if self.disp>1e-5 else poisson.logpmf(y,mu)
   if self.family=='v1' and self.market=='targets6':
    p=self.prob(d,5.5);old=poisson.sf(5,mu);lp+=np.where(y>=6,np.log(p/np.maximum(old,1e-12)),np.log((1-p)/np.maximum(1-old,1e-12)))
   return -lp
  # Discrete integer-yard probability from smoothed empirical residual CDF.
  return -np.log(np.maximum(self.prob(d,y-.5)-self.prob(d,y+.5),1e-12))
 def export(self,d):
  mu=float(self.mean(d)[0])
  if self.count:
   k=np.arange(int(max(100,mu+20*math.sqrt(mu+self.disp*mu*mu))))
   p=nbinom.pmf(k,1/self.disp,(1/self.disp)/(1/self.disp+mu)) if self.disp>1e-5 else poisson.pmf(k,mu)
   if self.family=='v1' and self.market=='targets6':
    target=float(self.prob(d,5.5)[0]);p[k>=6]*=target/max(p[k>=6].sum(),1e-12);p[k<6]*=(1-target)/max(p[k<6].sum(),1e-12)
   return {'mean':float(np.dot(k,p)), 'pmf':p.tolist()}
  q=mu+float(self.scale(np.array([mu]))[0])*np.quantile(self.res,np.arange(1,100)/100)
  return {'mean':mu,'quantiles':q.tolist()}
