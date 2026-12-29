"""Weekly selected NFL game recipe vs observed paired no-vig market. Research only."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2';os.environ['OMP_NUM_THREADS']='2'
import sys,json,pickle,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from models.v2.games import train_eval as game
from models.v2.nfl.v4_metrics import evaluate
RUN=ROOT/'research/loop_runs/nflcfb_2026-10-30';CACHE=ROOT/'data/raw/nfl_v4'

def run():
 results={};allrows=[]
 for market in ('h2h','spreads','totals'):
  with (game.ART/f'nfl_{market}.pkl').open('rb') as f:a=pickle.load(f)
  d=game.load_games('nfl',asof='2026-10-30');f=game.features(d,'nfl',a['params']);mf=game.market_data(f,market)
  # Preserve actual two-sided prices: do not evaluate synthesized -110 fair as observed.
  observed=(mf.hm.notna()&mf.am.notna()) if market=='h2h' else (mf.ho.notna()&mf.ao.notna()) if market=='spreads' else (mf.oo.notna()&mf.uo.notna())
  mf['observed_pair']=observed
  # nfldata dates join to season/week explicitly; no ISO-calendar week mixing.
  schedule=pd.read_csv(ROOT/'data/raw/nfl_games.csv').set_index('game_id');mf['week']=mf.id.map(schedule.week);rows=[]
  for (season,week),va in mf[(mf.season>=2023)&(mf.season<=2026)].groupby(['season','week']):
   tr=mf[(mf.date<va.date.min())&~mf.push]
   if len(tr)<200:continue
   chosen=a['chosen']
   if chosen=='elo':
    if market=='h2h':p=va.elo_p.to_numpy()
    else:m=copy.deepcopy(a['elo_link']).fit(tr[a['elo_cols']],tr.y);p=m.predict_proba(va[a['elo_cols']])[:,1]
   else:
    members=list(a['models'].values()) if chosen=='ensemble' else [a['models'][chosen]]
    p=np.mean([copy.deepcopy(m).fit(tr[a['cols']],tr.y).predict_proba(va[a['cols']])[:,1] for m in members],axis=0)
   v=va[['id','date','season','week','y','market','observed_pair','push']].copy().rename(columns={'id':'game_id','y':'truth','market':'incumbent'});v['model']=p;v['train_max_date']=tr.date.max();rows.append(v)
  z=pd.concat(rows,ignore_index=True);z=z[~z.push&z.observed_pair&z.incumbent.notna()];z['kind']=market;allrows.append(z)
  cohorts={name:evaluate(z[mask],after='model',affected=False) for name,mask in [('2025',z.season.eq(2025)),('2026',z.season.eq(2026)),('pooled',z.season.ge(2025)),('auxiliary2023_2024',z.season.lt(2025))]}
  results[market]=dict(chosen=a['chosen'],cohorts=cohorts,decision='NO GO unless both paired loss intervals vs observed no-vig market improve and fresh point estimates do not worsen; historical closing capture timestamps unverified')
 pd.concat(allrows,ignore_index=True).to_pickle(CACHE/'game_replay.pkl.gz')
 results['team_totals']=dict(n=0,decision='NO GO: no native team-total classifier in frozen NFL game model')
 (RUN/'N_GAME_RESULTS.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n');print('NFL game replay complete; research only')
if __name__=='__main__':run()
