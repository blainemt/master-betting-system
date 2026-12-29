#!/usr/bin/env python3
"""Independently reconstruct prior play features, estimating equations and scores."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import root
from scipy.special import expit, logit

D=Path('research/codex_buckwild_2026-11-17/round_1211')
rows=[json.loads(x) for x in Path('research/model_continuous/round_201/rows.jsonl').read_text().splitlines() if x]
base=[json.loads(x) for x in Path('research/model_continuous/round_199/rows.jsonl').read_text().splitlines() if x]
keys=lambda r:(r['ticket_date_pt'],r['ticker'],r['side'])
b={keys(r):r for r in base}
assert len(b)==len(rows)==94
for r in rows:
    assert all(r[k]==b[keys(r)][k] for k in ('p','ask','hit','game_date','event','team'))
cols=['game_id','play_id','game_date','season_type','posteam','down','yardline_100','play_type','penalty','play_deleted']
plays=pd.concat([pd.read_parquet(f'research/ideas/data_dig/clean/nfl_play_by_play_{y}.parquet',columns=cols) for y in (2025,2026)],ignore_index=True)
plays=plays.loc[(plays.season_type=='REG')&(plays.down==4)&plays.yardline_100.isin([34,35])&plays.play_type.isin(['run','pass','field_goal','punt'])&(plays.penalty==0)&(plays.play_deleted==0)].dropna(subset=['game_id','play_id','game_date','posteam']).drop_duplicates()
sizes=plays.groupby(['game_id','play_id']).size()
assert (sizes<=1).all()
for r in rows:
    history=plays.loc[(plays.posteam==r['team'])&(plays.game_date<r['game_date'])]
    assert len(history)==r['prior_decisions']
    assert int(history.play_type.isin(['run','pass']).sum())==r['prior_aggressive']
    assert set(r['decision_keys'])=={f'{z.game_id}:{int(z.play_id)}' for z in history.itertuples()}
train=[r for r in rows if r['game_date']<='2026-11-22']
test=[r for r in rows if '2026-11-25'<=r['game_date']<='2026-11-27']
def fit(candidate):
    x=np.array([[1, r['tendency']-.5] if candidate else [1] for r in train]); y=np.array([r['hit'] for r in train]); offset=logit(np.clip([r['p'] for r in train],.001,.999))
    def score(v): return x.T@(expit(offset+x@v)-y)+10*v
    v=root(score,np.zeros(x.shape[1]),tol=1e-12)
    assert np.max(np.abs(score(v.x)))<1e-8
    return v.x
out=json.loads((D/'results.json').read_text())
beta=fit(True); ctrl=fit(False)
assert np.allclose(beta,out['coefficients']['candidate'],atol=1e-8)
assert np.allclose(ctrl,out['coefficients']['control'],atol=1e-8)
y=np.array([r['hit'] for r in test]); x=np.array([r['tendency']-.5 for r in test]); off=logit(np.clip([r['p'] for r in test],.001,.999)); candidate=expit(off+beta[0]+beta[1]*x)
for name,vals in [('candidate',candidate),('control',expit(off+ctrl[0])),('raw',np.array([r['p'] for r in test])),('ask',np.array([r['ask'] for r in test]))]:
    q=np.clip(vals,.001,.999); brier=np.mean((q-y)**2); ll=np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))
    z=out['test']['models'][name]
    assert abs(brier-z['brier'])<1e-8 and abs(ll-z['logloss'])<1e-8, (name,brier-z['brier'],ll-z['logloss'])
fee=lambda q:math.ceil(100*.07*q*(1-q)-1e-12)/100
cost=sum(r['ask']+fee(r['ask']) for r in test)
assert abs(cost-out['test']['paper']['cost'])<1e-9
assert abs(sum(y)-cost-out['test']['paper']['net'])<1e-9
print('Verified 94 source joins and prior-decision histories, independent coefficient roots, four score pairs, and paper dollars.')
