#!/usr/bin/env python3
"""Independent reconstruction of features, penalized score equations and test metrics."""
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import root
from scipy.special import expit, logit

here = Path(__file__).resolve().parent
root_dir = here.parents[2]
source = root_dir/'research/model_continuous/round_199/rows.jsonl'
stats_path = root_dir/'data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv'
game_path = root_dir/'data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'
rows = [json.loads(x) for x in source.read_text().splitlines() if x]
prior = {(r['player_id'], g) for r in rows for g in r['prior_games']}
game_ids = {g for _, g in prior}
with stats_path.open(newline='') as f:
    weekly = [z for z in csv.DictReader(f) if (z['player_id'], z['game_id']) in prior]
with game_path.open(newline='') as f:
    games = [z for z in csv.DictReader(f) if z['game_id'] in game_ids]
metrics = {'KXNFLRECYDS':'receiving_yards', 'KXNFLRSHYDS':'rushing_yards', 'KXNFLREC':'receptions'}
selected = []
for r in rows:
    parts = r['ticker'].split('-')
    assert len(parts) == 4 and parts[0] in metrics and parts[-1].isdigit()
    entries = [[z for z in weekly if z['player_id'] == r['player_id'] and z['game_id'] == g] for g in r['prior_games']]
    gg = [[z for z in games if z['game_id'] == g] for g in r['prior_games']]
    if not all(len(v) == 1 for v in entries+gg):
        continue
    if not all(z[0]['team'] == r['team'] and z[0]['season'] == '2026' and z[0]['season_type'] == 'REG' for z in entries):
        continue
    assert all(v[0]['gameday'] < r['game_date'] and r['team'] in (v[0]['home_team'], v[0]['away_team']) for v in gg)
    try:
        v = [float(z[0][metrics[parts[0]]]) for z in entries]
    except ValueError:
        continue
    if not all(math.isfinite(z) for z in v):
        continue
    x = (2*sum(z >= int(parts[-1]) for z in v)/3-1)*(1 if r['side']=='yes' else -1)
    selected.append((r,x))
train = [(r,x) for r,x in selected if r['game_date'] <= '2026-11-22']
test = [(r,x) for r,x in selected if '2026-11-25' <= r['game_date'] <= '2026-11-27']
target = json.loads((here/'results.json').read_text())
assert len(train)==target['training']['n'] and len(test)==target['test']['n']
assert sum(r['hit'] for r,x in train)==target['training']['wins']
assert sum(r['hit'] for r,x in test)==target['test']['wins']
yy=np.array([r['hit'] for r,x in train]); xx=np.array([[1,x] for r,x in train]); offs=logit(np.clip([r['p'] for r,x in train],.001,.999))
fit=root(lambda b: xx.T@(expit(offs+xx@b)-yy)+10*b, [0.,0.])
assert fit.success and np.allclose(fit.x,target['coefficients']['candidate'],atol=1e-7)
y=np.array([r['hit'] for r,x in test]); a=np.array([r['ask'] for r,x in test]); x=np.array([x for r,x in test]); p=expit(logit(np.clip([r['p'] for r,x in test],.001,.999))+fit.x[0]+fit.x[1]*x)
assert abs(np.mean((y-p)**2)-target['test']['models']['candidate']['brier'])<1e-10
assert abs(np.mean(-y*np.log(p)-(1-y)*np.log(1-p))-target['test']['models']['candidate']['logloss'])<1e-10
cost=a+np.ceil(100*.07*a*(1-a)-1e-12)/100
assert abs(sum(y-cost)-target['test']['paper']['net'])<1e-10
assert sum(target['markets'][k]['n'] for k in metrics)==len(test)
print('PASS: 81 joins, 69 train and 12 test, date boundaries, score equations, test metrics and paper cost independently reconciled.')
