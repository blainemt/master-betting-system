#!/usr/bin/env python3
"""Independent reconstruction of joins, fit equations, and test totals."""
import csv, datetime, gzip, json, math, re
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from scipy.optimize import root
from scipy.special import expit, logit

out=Path(__file__).resolve().parent
base=out.parents[4]
schedule=base/'data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'
with schedule.open() as f:
    games=[g for g in csv.DictReader(f) if g['season']=='2026' and g['game_type']=='REG' and g['gameday']<='2026-11-27']
abbrev=lambda t: {'JAX':'JAC','LA':'LAR'}.get(t,t)
idx=defaultdict(list)
for g in games: idx[(g['gameday'],abbrev(g['away_team'])+abbrev(g['home_team']))].append(g)
rows=[]
for day in range(21,28):
    date=f'2026-11-{day:02}'
    p=next((base/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
    with gzip.open(p,'rt') as f: legs=json.load(f)
    for r in legs:
        if r.get('league')!='nfl' or r.get('market')!='TOTAL' or r.get('grade') not in ('win','loss'):continue
        m=re.fullmatch(r'KXNFLTOTAL-(\d{2}[A-Z]{3}\d{2})([A-Z]+)-.+',r['ticker'])
        assert m and datetime.datetime.strptime(m[1],'%y%b%d').date().isoformat()==date
        matches=idx[(date,m[2])]; assert len(matches)==1
        g=matches[0]; wins=0
        for team in (g['away_team'],g['home_team']):
            prior=sorted([h for h in games if h['gameday']<date and team in (h['away_team'],h['home_team'])],key=lambda h:h['gameday'])[-3:]
            assert len(prior)==3
            for h in prior:
                diff=float(h['away_score'])-float(h['home_score'])
                diff*=1 if team==h['away_team'] else -1
                wins+=int(diff>0)+.5*int(diff==0)
        rows.append({'date':date,'game':g['game_id'],'sign':1 if r['side']=='yes' else -1,
                     'p':float(r['model_p']),'ask':float(r['ask']),'y':int(r['grade']=='win'),
                     'rest':(float(g['home_rest'])+float(g['away_rest'])-14)/7,'form':wins/6-.5})
train=[r for r in rows if r['date']<='2026-11-24']; test=[r for r in rows if r['date']>='2026-11-25']
sizes=Counter(r['game'] for r in train)
saved=json.loads((out/'results.json').read_text())
assert len(train)==saved['train']['n'] and len(test)==saved['test']['n']
assert len(sizes)==saved['train']['games'] and len({r['game'] for r in test})==saved['test']['games']
assert sum(r['y'] for r in test)==saved['test']['wins']
max_diff=0
for name in ('intercept','rest','form'):
    X=np.array([[r['sign']]+([] if name=='intercept' else [r['sign']*r[name]]) for r in train])
    yy=np.array([r['y'] for r in train]); weight=np.array([1/sizes[r['game']] for r in train]); offsets=logit(np.clip([r['p'] for r in train],.001,.999))
    equation=lambda b:X.T@(weight*(expit(offsets+X@b)-yy))+.1*b
    solved=root(equation,np.zeros(X.shape[1])); assert solved.success
    max_diff=max(max_diff,float(np.max(np.abs(solved.x-np.array(saved['coefficients'][name])))))
    Xtest=np.array([[r['sign']]+([] if name=='intercept' else [r['sign']*r[name]]) for r in test])
    predictions=expit(logit(np.clip([r['p'] for r in test],.001,.999))+Xtest@solved.x)
    y=np.array([r['y'] for r in test]); loss=np.mean(-y*np.log(predictions)-(1-y)*np.log1p(-predictions))
    assert abs(loss-saved['test']['models'][name]['logloss'])<1e-8
y=np.array([r['y'] for r in test]); a=np.array([r['ask'] for r in test])
loss=np.mean(-y*np.log(a)-(1-y)*np.log1p(-a))
assert abs(loss-saved['test']['models']['ask']['logloss'])<1e-12
cost=np.sum(a+np.ceil(100*.07*a*(1-a)-1e-12)/100)
assert abs(cost-saved['test']['paper']['cost'])<1e-9
assert abs(y.sum()-cost-saved['test']['paper']['net'])<1e-9
assert max_diff<1e-6
result={'fit_max_abs_difference':max_diff,'train_sides':len(train),'test_sides':len(test),'test_games':len({r['game'] for r in test}),'test_dates':len({r['date'] for r in test}),'test_wins':int(y.sum()),'checks':'PASS; independent equations, game joins, log loss and paper cost'}
(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
