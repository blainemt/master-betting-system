"""Frozen offset-logistic angle probes on retained v3 walk-forward predictions.
No downloads. New probes learn only from earlier out-of-fold dates. Existing
model features are probed for remaining nonlinear miscalibration, not rebranded
as new information. Holdout is never opened until global BH selection freezes.
"""
import json, sqlite3, os
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
from scipy.optimize import minimize
ROOT=Path(__file__).resolve().parents[2]
ANGLES=['rest_days','back_to_back','three_in_four','travel_distance','eastward_crossing','altitude','pace_up_down','opponent_position_defense','teammate_out','starting_goalie_quality','opponent_goalie_b2b','weather_wind','weather_temp','dome','home_away','primetime','divisional','recent_hot_cold','line_movement','referee_crews','minutes_recent_level','target_share','routes','snap_share_level','book_consensus','goalie_confirmation','last5_last10_hits','revenge_contract_year','minutes_role_change','target_air_share','snap_share_trend']
from models.angles.storage import SCHEMA

def bh(p,q=.10):
 order=np.argsort(p);passed=np.zeros(len(p),bool);k=[i for i,j in enumerate(order,1) if p[j]<=q*i/len(p)]
 if k:passed[order[:max(k)]]=True
 return passed

def bootstrap(values,dates,seed=19,reps=2000):
 d=pd.DataFrame({'v':values,'date':dates}).groupby('date').v.agg(['sum','count']);rng=np.random.default_rng(seed);ix=rng.integers(len(d),size=(reps,len(d)));b=d['sum'].values[ix].sum(1)/d['count'].values[ix].sum(1);effect=float(np.mean(values));lo,hi=np.quantile(b,[.025,.975]);center=b-effect;p=(1+sum(abs(center)>=abs(effect)))/(reps+1)
 return effect,float(lo),float(hi),float(p)

def feature(d,angle,lg,mk):
 stat={'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_shots_on_goal':'sog'}.get(mk,'receptions')
 mapping={'rest_days':['rest_days','team_rest','rest'],'back_to_back':['back_to_back','team_b2b'],'three_in_four':['three_in_four'],'travel_distance':['travel_km'],'eastward_crossing':['east_zones'],'home_away':['home'],'dome':['dome'],'altitude':['altitude'],'primetime':['primetime'],'divisional':['divisional'],'opponent_position_defense':[stat+'_opp_position','opp_role_yards_per_target'],'minutes_recent_level':['min_mean3','toi_3'],'target_share':['target_share_ewma'],'snap_share_level':['snap3']}
 if angle=='pace_up_down' and 'opponent_pace' in d:return (d.opponent_pace-d.team_pace).values
 if angle=='recent_hot_cold':
  if lg=='nba' and stat+'_hot_cold' in d:return d[stat+'_hot_cold'].fillna(0).values
  if lg=='nfl' and 'hot_cold' in d:return d.hot_cold.fillna(0).values
  a,b=(stat+'_3',stat+'_season') if lg=='nhl' else (( 'min_mean3','min_mean25') if lg=='nba' else ('receptions3','receptions8'))
  if a in d and b in d:return (d[a]-d[b]).values
 for c in mapping.get(angle,[]):
  if c in d:return d[c].values.astype(float)
 return None

def loss(p,y):
 p=np.clip(p,1e-6,1-1e-6);return -(y*np.log(p)+(1-y)*np.log1p(-p))
def fit_offset(p,y,x):
 o=np.log(p/(1-p));X=np.column_stack([np.ones(len(x)),x])
 def obj(b):
  z=o+X@b;return np.mean(np.logaddexp(0,z)-y*z)+.01*np.sum(b*b)
 return minimize(obj,np.zeros(2),method='BFGS').x

def probe(p,y,x,dates,folds):
 out=np.full(len(p),np.nan);control=np.full(len(p),np.nan)
 for fold in sorted(set(folds)):
  va=folds==fold;tr=dates<min(dates[va])
  if tr.sum()<200:continue
  scale=max(float(np.std(x[tr])),1e-6);mean=float(np.mean(x[tr]));b=fit_offset(p[tr],y[tr],(x[tr]-mean)/scale);z=np.log(p[va]/(1-p[va]))+b[0]+b[1]*(x[va]-mean)/scale;out[va]=1/(1+np.exp(-np.clip(z,-30,30)))
  b0=fit_offset(p[tr],y[tr],np.zeros(tr.sum()))[0];control[va]=1/(1+np.exp(-(np.log(p[va]/(1-p[va]))+b0)))
 ok=np.isfinite(out);return ok,out,control

def run():
 if (ROOT/'models/angles/artifacts/holdout_started.json').exists():raise SystemExit('Frozen angle experiment already opened holdout; use retained results. New search requires a new prospective holdout.')
 stamp=datetime.now(timezone.utc).isoformat();rows=[]
 for lg in ['nba','nhl','nfl']:
  here=ROOT/'models/v2'/lg;df=pd.read_pickle(here/'artifacts/v3/features.pkl');from models.angles.metadata import enrich
  df=enrich(df,lg);r=json.loads((here/'results.json').read_text())
  for mk,e in r['markets'].items():
   a=np.load(here/'artifacts/v3'/f'{mk}_cv.npz',allow_pickle=True);f=e['chosen'];prefix=f+'_';available=prefix+'p' in a
   d=df[df.market==mk].copy() if lg=='nfl' else df.copy();d['id']=d['game_id' if lg=='nfl' else 'gid'].astype(str)+':'+d['player_id' if lg=='nfl' else 'pid'].astype(str);d=d.set_index('id')
   if available:
    ids=a[prefix+'id'];z=d.loc[ids];p=np.clip(a[prefix+'p'][:,0],1e-6,1-1e-6);y=a[prefix+'truth'][:,0];dates=a[prefix+'date'].astype(str);folds=dates.astype('U7') if lg!='nfl' else z.season.values
    if mk=='targets6':
     mask=z.season.values==2024;z=z.iloc[np.flatnonzero(mask)];p=p[mask];y=y[mask];dates=dates[mask];folds=folds[mask]
   for angle in ANGLES:
    x=feature(z,angle,lg,mk) if available else None
    for test in ['incremental','residual']:
     row=dict(tested_at=stamp,league=lg,market=mk,angle=angle+':'+test,n=0,effect=None,delta_logloss=None,ci_lo=None,ci_hi=None,p_value=None,bh_pass=False,holdout_confirmed=False,verdict='untestable',notes='Missing timestamp-safe input or retained chosen-model predictions; no fabricated proxy.')
     if x is not None and np.isfinite(x).all() and np.std(x)>1e-8:
      if test=='incremental':
       ok,p2,control=probe(p,y,x,dates,np.asarray(folds));v=loss(control[ok],y[ok])-loss(p2[ok],y[ok]);dd=dates[ok]
      else:
       # Continuous raw angle vs model residual; center using prior dates only.
       v=(x-x.mean())/max(x.std(),1e-6)*(y-p);dd=dates
      if len(v)>=200:
       eff,lo,hi,pv=bootstrap(v,dd);row.update(n=len(v),effect=eff,delta_logloss=eff if test=='incremental' else None,ci_lo=lo,ci_hi=hi,p_value=pv,verdict='rejected',notes='Pseudo-line only; angle correction versus intercept-only calibration; offset correction refit using earlier retained OOF folds. Residual is standardized-angle covariance with outcome minus model probability; exploratory two-sided test. Existing feature, not new data.')
     rows.append(row)
 tested=[r for r in rows if r['p_value'] is not None]
 for r,passed in zip(tested,bh([r['p_value'] for r in tested])):
  r['bh_pass']=bool(passed)
  if passed:r['notes']+=' BH discovery only: final season already examined in v2/v3; no fresh blind confirmation. No v4 shipped.';r['verdict']='unconfirmed'
 result={'generated':stamp,'q':.10,'tests':len(tested),'holdout_policy':'Prior holdout already examined; no new blind confirmation claimed. No holdout opened by this run.','rows':rows}
 (ROOT/'models/angles/angles_results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
 with sqlite3.connect(ROOT/'data/master.db') as c:
  c.execute(SCHEMA)
  for r in rows:
   exists=c.execute('SELECT 1 FROM angles WHERE league=? AND market=? AND angle=?',(r['league'],r['market'],r['angle'])).fetchone()
   if not exists:
    keys=list(r);c.execute(f"INSERT INTO angles({','.join(keys)}) VALUES({','.join('?' for _ in keys)})",[r[k] for k in keys])
 path=ROOT/'research/NEGATIVE_RESULTS.md';text=path.read_text()
 for r in rows:
  tag=f"{r['league']} {r['market']} {r['angle']}"
  if tag not in text:text+=f"| {stamp[:10]} | {r['league']} {r['market']} | {tag} | n={r['n']}; p={r['p_value']}; BH={r['bh_pass']}; {r['notes']} | {r['verdict']} |\n"
 path.write_text(text)
 (ROOT/'research/KEPT_ANGLES.md').write_text('# Kept angles\n\n| Date | League / market | Angle | Evidence |\n|---|---|---|---|\n\nNone confirmed. Previously examined holdouts cannot supply fresh blind confirmation.\n')
 print('Angle tests:',len(tested),'BH discoveries:',sum(r['bh_pass'] for r in rows),'kept: 0')
if __name__=='__main__':run()
