"""P2 offline NFL residual evaluation. Cached data only; no live artifact writes."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import sys,json,hashlib,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'models/v2/nfl'))
import numpy as np
import pandas as pd
from engine.matchup.nfl_P2_situations import PBP_COLS,aggregate_plays,build_features,GROUPS,applicable
from engine.matchup.nfl_granular import offset_predict
from models.v2.nfl.v4_metrics import evaluate,losses
from v4_data import load_current
from scripts.matchup_p_eval import tiers,anchor
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';CACHE=ROOT/'data/raw/matchup_P2';CACHE.mkdir(exist_ok=True)

def sources():
 out=[]
 for p in (ROOT/'data/raw/nfl_v2/sources').glob('*.json'):
  meta=json.loads(p.read_text());url=meta.get('url','')
  if '/pbp/play_by_play_' in url:
   path=p.with_suffix('.csv.gz');out.append((url,path))
 return sorted(out)

def load_observations():
 op=CACHE/'P2_observations.pkl.gz';tp=CACHE/'P2_teams.pkl.gz'
 if op.exists():return pd.read_pickle(op),pd.read_pickle(tp)
 obs=[];teams=[];manifest=[]
 for url,p in sources():
  cols=pd.read_csv(p,nrows=0).columns;assert set(PBP_COLS)<=set(cols)
  for chunk in pd.read_csv(p,usecols=PBP_COLS,chunksize=25000,low_memory=False):
   o,t=aggregate_plays(chunk);obs.append(o);teams.append(t)
  manifest.append({'path':str(p.relative_to(ROOT)),'url':url,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
  print('P2 aggregated',url,flush=True)
 o=pd.concat(obs).groupby(['game_id','team','opp','player_id']).sum().reset_index();t=pd.concat(teams).groupby(['game_id','team']).sum().reset_index()
 o.to_pickle(op);t.to_pickle(tp);(OUT/'P2_SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
 return o,t

def main():
 raw,g=load_current();o,t=load_observations();fp=CACHE/'P2_features.pkl.gz'
 if fp.exists():f=pd.read_pickle(fp)
 else:f=build_features(raw,g,o,t);f.to_pickle(fp)
 assert (f.P2_feature_date<f.game_id.map(g.gameday)).all()
 report={'promotion':False,'certified_live_incumbent':False,'prereg':'P2_PREREG.md','bootstrap_draws':5000,'seed':10302031,'limitations':['2025 reused exploratory chronological evaluation','Historical quote publication unverified','Incumbent current-recipe counterfactual uncertified','No paired 2026 market sample','PBP revisions not first-publication archive','Routes and tackling are not observed'],'markets':{}}
 sanity={}
 for market in ('player_reception_yds','player_receptions','player_rush_yds'):
  d=pd.read_pickle(ROOT/f'data/raw/matchup_P/rows_{market}.pkl.gz');d=d.merge(f,on=['game_id','player_id'],validate='many_to_one').sort_values(['date','game_id','player_id','strike']).reset_index(drop=True)
  assert (d.P2_feature_date<d.date).all();assert (d.train_max_date<d.date).all()
  tests={}
  names=[name for name in list(GROUPS)+['combined'] if applicable(market,name)]
  for name in names:
   cols=GROUPS[name] if name!='combined' else list(dict.fromkeys(c for n in GROUPS if applicable(market,n) for c in GROUPS[n]))
   # QB run-type hypothesis has a fixed QB affected cohort.
   eligible=d.position.eq('QB') if name=='qb_run_type' else pd.Series(True,index=d.index)
   d['P2_'+name]=np.nan;folds=[]
   for (season,week),v in d[eligible].groupby(['season','week'],sort=True):
    if season<2025:continue
    train=d[eligible & (d.date<v.date.min())]
    if len(train)<200 or train.game_id.nunique()<20:continue
    assert train.date.max()<v.date.min()
    d.loc[v.index,'P2_'+name]=offset_predict(train,v,cols)
    folds.append(dict(season=int(season),week=int(week),n=len(train),train_max=train.date.max(),test_min=v.date.min()))
   z=d[d['P2_'+name].notna()].copy()
   if not len(z):tests[name]={'blocked':'Insufficient earlier training sample','n':0};continue
   col='P2_'+name
   x=evaluate(z,before='market_p',after=col,affected=True,seed=10302031)
   y=evaluate(z,after=col,affected=True,seed=10302031)
   tests[name]={'columns':cols,'folds':folds,'vs_market':x,'vs_incumbent_counterfactual':y,'full_vs_market':evaluate(z,before='market_p',after=col,affected=False,seed=10302031),'tiers_before':tiers(z,'market_p'),'tiers_incumbent':tiers(z,'incumbent'),'tiers_after':tiers(z,col),'decision':'NO PROMOTION: uncertified incumbent/quote timing and reused holdout; '+('diagnostic score pass' if x['loss_gate'] else 'loss gate fails')}
   z['incumbent']=z.market_p;tests[name]['top20']=anchor.top20(z,col)
   print(market,name,x['n'],x['brier_gain'],x['brier_ci'],x['ll_gain'],x['ll_ci'],flush=True)
  # One fixed combined-family shuffled-label sanity, chronological fits unchanged.
  cols=tests['combined']['columns'];rng=np.random.default_rng(10302031);pred=[];truth=[];prior=[]
  for (season,week),v in d.groupby(['season','week'],sort=True):
   if season<2025:continue
   tr=d[d.date<v.date.min()].copy()
   if len(tr)<200:continue
   tr['truth']=rng.permutation(tr.truth.to_numpy());pred.extend(offset_predict(tr,v,cols));truth.extend(v.truth);prior.extend([float(tr.truth.mean())]*len(v))
  sanity[market]={'n':len(truth),'shuffled_ll':float(losses(truth,pred)[1].mean()),'train_base_ll':float(losses(truth,prior)[1].mean()),'note':'Market offset remains informative; shuffle applies training labels, not market probabilities'}
  d.to_pickle(CACHE/f'P2_rows_{market}.pkl.gz');report['markets'][market]={'tests':tests}
  (OUT/'P2_RESULTS.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
 (OUT/'P2_SHUFFLE_SANITY.json').write_text(json.dumps(sanity,indent=2)+'\n')
 print('P2 complete: diagnostic residuals only; no promotion; all flags defaultOFF',flush=True)
if __name__=='__main__':main()
