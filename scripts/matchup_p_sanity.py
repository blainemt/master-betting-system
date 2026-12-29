"""Separate shuffled-label sanity: neither tuning nor candidate selection."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from engine.matchup.nfl_granular import offset_predict,GROUPS
from models.v2.nfl.v4_metrics import losses
rng=np.random.default_rng(10302030);report={}
for m in ('player_reception_yds','player_receptions','player_rush_yds'):
 d=pd.read_pickle(ROOT/f'data/raw/matchup_P/rows_{m}.pkl.gz');t=d[d.season<2025].copy();v=d[d.season==2025].copy();t['truth']=rng.permutation(t.truth.to_numpy());v['truth']=rng.permutation(v.truth.to_numpy());p=offset_predict(t,v,GROUPS['combined']);base=np.full(len(v),t.truth.mean());ll=float(losses(v.truth,p)[1].mean());bl=float(losses(v.truth,base)[1].mean());report[m]={'n_train':len(t),'n_test':len(v),'train_max':t.date.max(),'test_min':v.date.min(),'shuffled_logloss':ll,'train_base_rate_logloss':bl,'difference':ll-bl,'passed':abs(ll-bl)<.03}
assert all(x['passed'] for x in report.values())
(ROOT/'research/loop_runs/matchup_2026-10-30/P_SHUFFLE_SANITY.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
