#!/usr/bin/env python3
import collections, csv, hashlib, json, math
from pathlib import Path
import numpy as np

base = Path('research/model_continuous')
rdir = base/'round_200'
games_file = Path('data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv')
with games_file.open() as f:
    games = [g for g in csv.DictReader(f) if g['season']=='2026' and g['game_type']=='REG']
orig = [json.loads(s) for s in (base/'round_199/rows.jsonl').open()]
rows = [json.loads(s) for s in (rdir/'rows.jsonl').open()]
result = json.loads((rdir/'results.json').read_text())
assert len(orig)==len(rows)==result['input_sides']==result['included_sides']
assert result['hashes']['rows']==hashlib.sha256((base/'round_199/rows.jsonl').read_bytes()).hexdigest()
assert result['hashes']['games']==hashlib.sha256(games_file.read_bytes()).hexdigest()
assert result['hashes']['prereg']==hashlib.sha256((rdir/'PREREG.md').read_bytes()).hexdigest()
keys=set()
for old,r in zip(orig,rows):
    for k,v in old.items():
        if k not in ('interaction','additive','candidate'): assert r[k]==v
    key=(r['ticket_date_pt'],r['ticker'],r['side']); assert key not in keys; keys.add(key)
    assert '-26NOV29' not in r['ticker'] and r['hit'] in (0,1)
    prior=sorted((g for g in games if r['team'] in (g['home_team'],g['away_team']) and g['gameday'] < r['game_date']), key=lambda g:g['gameday'])
    assert prior and prior[-1]['game_id']==r['prior_games'][-1]
    assert prior[-1]['home_score'] and prior[-1]['away_score'] and prior[-1]['overtime'] in ('0','1')
    assert int(prior[-1]['overtime'])==r['previous_ot']
    assert abs(r['interaction']-(r['share']-.2)*r['previous_ot'])<1e-15
assert not any(r['previous_ot'] for r in rows)
assert result['previous_ot_sides']==result['previous_ot_games']==result['scored_sides']==0
assert result['skipped_folds']=={'constant_interaction':len(rows)}
def losses(p,y):
    q=min(.999,max(.001,p)); return ((p-y)**2,-y*math.log(q)-(1-y)*math.log1p(-q))
y=[r['hit'] for r in rows]; n=len(rows)
scores={k:[losses(r[k],r['hit']) for r in rows] for k in ('p','ask')}
summary={'sides':n,'games':len({r['event'] for r in rows}),'dates':len({r['game_date'] for r in rows}),
         'hits':sum(y),'p_mean':sum(r['p'] for r in rows)/n,'ask_mean':sum(r['ask'] for r in rows)/n,
         'by_market':dict(collections.Counter(r['ticker'].split('-')[0] for r in rows)),
         'brier':{k:sum(v[0] for v in z)/n for k,z in scores.items()},
         'log_loss':{k:sum(v[1] for v in z)/n for k,z in scores.items()}}
events=sorted({r['event'] for r in rows})
idx=[[i for i,r in enumerate(rows) if r['event']==e] for e in events]
samples=np.random.default_rng(200).integers(0,len(events),size=(5000,len(events)))
for m,j in [('brier',0),('log_loss',1)]:
    diff=np.array([scores['p'][i][j]-scores['ask'][i][j] for i in range(n)])
    summary[m+'_model_minus_ask']=float(diff.mean())
    summary[m+'_game_bootstrap_95']=[float(x) for x in np.quantile([np.mean(diff[np.concatenate([idx[i] for i in a])]) for a in samples],[.025,.975])]
(rdir/'verification.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
print(json.dumps(summary,indent=2,sort_keys=True))
