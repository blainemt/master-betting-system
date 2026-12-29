"""Offline real-contract residual evaluation; no serving writes or network calls."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import sys,json,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'models/v2/nfl'))
import numpy as np
import pandas as pd
from engine.matchup.nfl_granular import build_features,design,offset_predict,GROUPS
from models.v2.nfl.v4_metrics import evaluate
from v4_data import load_current
spec=importlib.util.spec_from_file_location('anchor',ROOT/'research/loop_runs/gap_register_2026-10-30/i_nfl_anchor.py');anchor=importlib.util.module_from_spec(spec);spec.loader.exec_module(anchor)
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';CACHE=ROOT/'data/raw/matchup_P';CACHE.mkdir(exist_ok=True)
def tiers(d,col):
 out={}
 for side in ('More','Less'):
  p=d[col] if side=='More' else 1-d[col];y=d.truth if side=='More' else 1-d.truth
  out[side]={}
  for lo,hi in ((.6,.7),(.7,.85),(.85,1.00001)):
   m=(p>=lo)&(p<hi);out[side][str(lo)]={'n':int(m.sum()),'predicted':float(p[m].mean()) if m.any() else None,'hit':float(y[m].mean()) if m.any() else None}
 return out

def main():
 raw,g=load_current();path=CACHE/'archetypes.pkl.gz'
 if path.exists():f=pd.read_pickle(path)
 else:f=build_features(raw,g);f.to_pickle(path)
 report={'promotion':False,'certified_live_incumbent':False,'limitations':['Historical quote publication timing unverified','Selected-recipe incumbent fails archived serving parity','2025 reused evidence; no untouched prospective holdout','No paired 2026 no-vig sample','No eligible new live contracts claimed'],'markets':{}}
 for market in ('player_reception_yds','player_receptions','player_rush_yds'):
  d=pd.read_pickle(ROOT/f'data/raw/nfl_v4/replay_{market}.pkl.gz');d=d[(d.kind=='real')&d.market_p.notna()&d.incumbent.notna()].drop_duplicates(['game_id','player_id','market','strike']).copy()
  d=d.merge(f,on=['game_id','player_id'],validate='many_to_one');d=design(d).sort_values(['date','game_id','player_id','strike']).reset_index(drop=True)
  assert (d.feature_date<d.date).all();assert (d.train_max_date<d.date).all()
  fits=[]
  for name,cols in GROUPS.items():
   d['candidate_'+name]=np.nan
   for (season,week),v in d.groupby(['season','week'],sort=True):
    if season<2025:continue
    t=d[d.date<v.date.min()]
    if len(t)<200 or t.game_id.nunique()<20:continue
    d.loc[v.index,'candidate_'+name]=offset_predict(t,v,cols)
    if name=='granular':fits.append({'season':int(season),'week':int(week),'train_max':t.date.max(),'test_min':v.date.min(),'n':len(t)})
  tests={}
  for name in GROUPS:
   z=d[(d.season>=2025)&d['candidate_'+name].notna()].copy()
   tests[name]={'vs_market':evaluate(z,before='market_p',after='candidate_'+name,affected=False,seed=10302030),'vs_incumbent':evaluate(z,after='candidate_'+name,affected=False,seed=10302030),'tiers_before':tiers(z,'market_p'),'tiers_incumbent':tiers(z,'incumbent'),'tiers_after':tiers(z,'candidate_'+name)}
   # Existing helper uses 'incumbent'; replace explicitly for a market-based ranking diagnostic.
   z['incumbent']=z.market_p;tests[name]['top20']=anchor.top20(z,'candidate_'+name)
   print(market,name,tests[name]['vs_market']['brier_gain'],tests[name]['vs_market']['ll_gain'],flush=True)
  d.to_pickle(CACHE/f'rows_{market}.pkl.gz');report['markets'][market]={'fits':fits,'tests':tests,'n_real_total':len(d),'season_counts':{str(k):int(v) for k,v in d.groupby('season').size().items()}}
  (OUT/'P_RESULTS.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
 print('P: eight granular residual candidates, no promotion; complete metrics P_RESULTS.json',flush=True)
if __name__=='__main__':main()
