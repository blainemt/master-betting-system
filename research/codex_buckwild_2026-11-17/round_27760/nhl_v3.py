"""Registered one-look paper research, using only the frozen NHL historical archive."""
import collections
import csv
import datetime as dt
import importlib.util
from itertools import groupby
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BUILD = ROOT / 'research/codex_manager/builds/2026-12-04_nhl_v2'
spec = importlib.util.spec_from_file_location('nhl_v2_r27760', BUILD / 'model.py')
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)

class Workload:
    def __init__(self):
        self.team = collections.defaultdict(collections.deque)
    def features(self, game):
        date = dt.date.fromisoformat(game['date'])
        values = []
        for key in ('homeTeam', 'awayTeam'):
            entries = self.team[game[key]['id']]
            eligible = [(d, n) for d, n in entries if 1 <= (date-d).days <= 7]
            if any(d >= date for d, _ in entries):
                raise ValueError('Same-date or future state')
            values.extend([sum(n for _, n in eligible), len(eligible)])
        return values
    def update_day(self, games):
        if len({g['date'] for g in games}) != 1:
            raise ValueError('Expected one date')
        date = dt.date.fromisoformat(games[0]['date'])
        for g in games:
            for side, other in (('homeTeam', 'awayTeam'), ('awayTeam', 'homeTeam')):
                entries = self.team[g[side]['id']]
                while entries and (date - entries[0][0]).days > 7:
                    entries.popleft()
                entries.append((date, g[other]['sog']))

def rows_and_state(games):
    base, extra, rows = v2.History(), Workload(), []
    for date, group in groupby(sorted(games, key=lambda g: (g['date'],g['id'])),key=lambda g:g['date']):
        day = list(group)
        for g in day:
            rows.append({'id':g['id'],'date':date,'x':base.features(g)+extra.features(g),
                         'win':int(g['homeTeam']['score']>g['awayTeam']['score'])})
        base.update_day(day)
        extra.update_day(day)
    return rows

def main():
    if (HERE/'v3_results.json').exists():
        raise RuntimeError('Scored result exists; do not rerun')
    with (BUILD/'oos_predictions.csv').open() as f:
        old = {int(r['id']):r for r in csv.DictReader(f)}
    rows = rows_and_state(v2.v1.load_games())
    output, training = [], []
    for date, group in groupby(rows,key=lambda r:r['date']):
        day=list(group)
        if any(r['id'] in old for r in day):
            if not all(r['id'] in old for r in day):
                raise ValueError('Incomplete OOS date')
            model=v2.fit(training)
            raw=model.predict_proba([r['x'] for r in day])[:,1]
            ps=v2.calibrate(v2.calibrate_fit(output), raw)
            for r,p,q in zip(day,raw,ps):
                o=old[r['id']]
                if int(o['win'])!=r['win'] or o['date']!=date: raise ValueError('Outcome/date mismatch')
                output.append({'id':r['id'],'date':date,'win':r['win'],'raw':float(p),'v3':float(q),'v2':float(o['v2'])})
        training.extend(day)
    if len(output)!=len(old) or {r['id'] for r in output}!=set(old):
        raise ValueError('OOS IDs differ')
    y=np.array([r['win'] for r in output]); losses={}; scores={}
    for name in ('v3','v2'):
        p=np.clip(np.array([r[name] for r in output]),1e-9,1-1e-9)
        losses[name]={'log_loss':-(y*np.log(p)+(1-y)*np.log1p(-p)),'brier':(p-y)**2}
        scores[name]={k:float(np.mean(v)) for k,v in losses[name].items()}
    rng=np.random.default_rng(27760); boot_indices=rng.integers(0,len(y),size=(5000,len(y)))
    comparisons=[]
    for metric in ('log_loss','brier'):
        d=losses['v3'][metric]-losses['v2'][metric]
        estimate=float(np.mean(d)); centered=np.mean((d-estimate)[boot_indices],axis=1)
        boot=np.mean(d[boot_indices],axis=1)
        p=float((1+np.count_nonzero(np.abs(centered)>=abs(estimate)))/(len(boot)+1))
        comparisons.append({'metric':metric,'difference_v3_minus_v2':estimate,'ci95':np.quantile(boot,[.025,.975]).tolist(),'p_raw':p})
    order=sorted(range(len(comparisons)),key=lambda i:comparisons[i]['p_raw']); run=0
    for rank,i in enumerate(order):
        run=max(run,min(1,(len(order)-rank)*comparisons[i]['p_raw']));comparisons[i]['holm_p']=run
    result={'n':len(y),'dates':[output[0]['date'],output[-1]['date']],'scores':scores,'comparisons':comparisons,
            'bootstrap_replicates':5000,'seed':27760,'source_history_sha256':v2.sha(v2.V1/'games.json.gz'),
            'v2_oos_sha256':v2.sha(BUILD/'oos_predictions.csv'),'market':'unavailable','exposure':'historical sample exposed; exploratory'}
    with (HERE/'v3_results.json').open('x') as f: json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
