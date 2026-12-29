"""Empirical same-event dependence from retained out-of-sample pseudo-line outcomes.
Binary residuals are reported distinctly from PIT: a single threshold cannot
identify a full predictive CDF, so unavailable PITs are never invented.
"""
import json
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
from models.angles.harness import ROOT

def estimate(x,y,clusters,reps=500):
 x=np.asarray(x);y=np.asarray(y);clusters=np.asarray(clusters);valid=np.isfinite(x)&np.isfinite(y);x=x[valid];y=y[valid];clusters=clusters[valid]
 if len(x)<30 or np.std(x)==0 or np.std(y)==0:return dict(value=None,n=len(x),ci_lo=None,ci_hi=None)
 # Sufficient statistics permit a clustered bootstrap without enormous pair arrays.
 d=pd.DataFrame(dict(g=clusters,n=1,x=x,y=y,xx=x*x,yy=y*y,xy=x*y)).groupby('g').sum().values
 def corr(s):
  n,x,y,xx,yy,xy=np.moveaxis(s,-1,0);return (xy-x*y/n)/np.sqrt(np.maximum((xx-x*x/n)*(yy-y*y/n),1e-20))
 rng=np.random.default_rng(71);b=corr(d[rng.integers(len(d),size=(reps,len(d)))].sum(1));lo,hi=np.quantile(b,[.025,.975]);return dict(value=float(corr(d.sum(0))),n=len(x),ci_lo=float(lo),ci_hi=float(hi))

def run():
 output={'method':'CV pseudo-line binary Pearson correlations; date-cluster bootstrap 500 replicates. Normal-score randomized PIT from recovered v3 NB distributions or earlier-season refitted NFL empirical distributions. Historical pre-angle chosen models; binary residuals y-p separately labelled. No in-sample observations.','leagues':{}}
 for lg in ['nba','nhl','nfl']:
  from models.angles.metadata import enrich
  here=ROOT/'models/v2'/lg;r=json.loads((here/'results.json').read_text());frame=enrich(pd.read_pickle(here/'artifacts/v3/features.pkl'),lg);allrows=[]
  for mk,e in r['markets'].items():
   if mk=='targets6':continue
   a=np.load(here/'artifacts/v3'/f'{mk}_cv.npz',allow_pickle=True);f=e.get('pre_angles_chosen',e['chosen']);prefix=f+'_'
   if prefix+'p' not in a:continue
   z=frame[frame.market==mk].copy() if lg=='nfl' else frame.copy();z['id']=z['game_id' if lg=='nfl' else 'gid'].astype(str)+':'+z['player_id' if lg=='nfl' else 'pid'].astype(str);z=z.set_index('id').loc[a[prefix+'id']]
   from models.angles.pit import residuals
   pit=residuals(lg,mk,f,a,z,frame)
   truth=a[prefix+'truth'][:,0];prob=a[prefix+'p'][:,0]
   for i,(rid,rr) in enumerate(z.iterrows()):
    allrows.append(dict(gid=rid.split(':')[0],pid=rid.split(':')[1],market=mk,date=str(rr.date),team=rr.get('team'),position=rr.get('position'),y=float(truth[i]),res=float(truth[i]-prob[i]),pit=float(pit[i]),own_win=rr.get('own_win',float('nan')),total_over=rr.get('total_over',float('nan'))))
  pairs={}
  for a in allrows:
   for kind,key in [('prop_total','total_over'),('prop_team_ml','own_win')]:
    if np.isfinite(a[key]):pairs.setdefault(kind,[]).append((a['y'],a[key],float('nan'),float('nan'),a['date'],float('nan'),float('nan')))
  for gid,rs in pd.DataFrame(allrows).groupby('gid'):
   for a,b in combinations(rs.to_dict('records'),2):
    kind=None
    if a['pid']==b['pid'] and a['market']!=b['market']:
     stats={a['market'],b['market']};kind='points_rebounds' if stats=={'player_points','player_rebounds'} else 'points_threes' if stats=={'player_points','player_threes'} else 'receptions_rec_yds' if stats=={'player_receptions','player_reception_yds'} else 'same_player'
    elif a['team'] and b['team']:
     if a['team']==b['team']:
      if {a['position'],b['position']}=={'QB','WR'} and {a['market'],b['market']}=={'player_pass_yds','player_reception_yds'}:kind='qb_wr'
      elif a['market']==b['market']:kind='teammates_same_stat'
     elif a['market']==b['market']:kind='opponents_same_stat'
    if kind:
     value=(a['y'],b['y'],a['res'],b['res'],a['date'],a['pit'],b['pit']);pairs.setdefault(kind,[]).append(value)
     if a['pid']==b['pid']:pairs.setdefault('same_player:'+':'.join(sorted([a['market'],b['market']])),[]).append(value)
  results={}
  for kind in sorted(set(pairs)|{'same_player','points_rebounds','points_threes','receptions_rec_yds','teammates_same_stat','qb_wr','opponents_same_stat','prop_total','prop_team_ml'}):
   vals=pairs.get(kind,[])
   if vals:
    x,y,rx,ry,dates,px,py=zip(*vals);results[kind]={'outcome':estimate(x,y,dates),'binary_residual':estimate(rx,ry,dates),'pit':estimate(px,py,dates)}
   else:results[kind]={'outcome':dict(value=None,n=0,ci_lo=None,ci_hi=None),'pit':None,'notes':'Matched team/game lines or team identity unavailable in retained CV rows; no synthetic history.'}
  output['leagues'][lg]=results
 (ROOT/'data/correlations.json').write_text(json.dumps(output,indent=2,allow_nan=False));print('Wrote empirical correlations')
if __name__=='__main__':run()
