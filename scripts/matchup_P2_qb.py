"""Recover real posted QB rush cohort omitted by incumbent RB-only eligibility."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'models/v2/nfl'))
import pandas as pd
import numpy as np
from v4_data import load_current
from engine.matchup.nfl_P2_situations import GROUPS
from engine.matchup.nfl_granular import offset_predict
from models.v2.nfl.v4_metrics import evaluate
from scripts.matchup_p_eval import tiers,anchor
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';CACHE=ROOT/'data/raw/matchup_P2'
def main():
 raw,g=load_current();q=raw[raw.position.eq('QB')][['game_id','player_id','date','season','week','rushing_yards']].drop_duplicates(['game_id','player_id'])
 c=pd.read_pickle(ROOT/'data/projection_cache/nfl_contracts.pkl').rename(columns={'gid':'game_id','pid':'player_id','line':'strike','date':'quote_date'})
 c=c[c.market.eq('player_rush_yds')&c.market_p.notna()];c=c[np.isclose(c.strike%1,.5)].drop_duplicates(['game_id','player_id','market','strike'])
 d=c.merge(q,on=['game_id','player_id'],validate='many_to_one');assert np.allclose(d.actual,d.rushing_yards)
 d=d.merge(pd.read_pickle(CACHE/'P2_features.pkl.gz'),on=['game_id','player_id'],validate='many_to_one').sort_values(['date','game_id','player_id','strike']).reset_index(drop=True)
 assert (d.P2_feature_date<d.date).all();d['truth']=(d.actual>d.strike).astype(int);d['candidate']=np.nan;folds=[]
 for (season,week),v in d.groupby(['season','week'],sort=True):
  if season<2025:continue
  t=d[d.date<v.date.min()]
  if len(t)<200 or t.game_id.nunique()<20:continue
  d.loc[v.index,'candidate']=offset_predict(t,v,GROUPS['qb_run_type']);folds.append(dict(season=int(season),week=int(week),train_max=t.date.max(),test_min=v.date.min(),n=len(t)))
 z=d[d.candidate.notna()].copy();result={'promotion':False,'no_current_live_QB_rush_incumbent':True,'cohort':'Recovered P upstream exact-strike paired-price QB contracts; reused2025 outcomes','n_contracts_by_season':{str(k):int(v) for k,v in d.groupby('season').size().items()},'folds':folds}
 if len(z):
  result.update(vs_market=evaluate(z,before='market_p',after='candidate',seed=10302031),full_vs_market=evaluate(z,before='market_p',after='candidate',affected=False,seed=10302031),tiers_before=tiers(z,'market_p'),tiers_after=tiers(z,'candidate'))
  z['incumbent']=z.market_p;result['top20']=anchor.top20(z,'candidate')
 d.to_pickle(CACHE/'P2_QB_rows.pkl.gz');(OUT/'P2_QB_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n');print('P2 QB:',result.get('vs_market',{}),flush=True)
if __name__=='__main__':main()
