#!/usr/bin/env python3
"""Independently recompute score means and counts from the pinned grade files."""
import gzip, hashlib, json, math
from pathlib import Path
from collections import defaultdict
R=Path(__file__).resolve().parents[3]; result=json.loads((Path(__file__).parent/'results.json').read_text())
for name,sha in result['inputs_sha256'].items():
    assert hashlib.sha256((R/name).read_bytes()).hexdigest()==sha, name
rows=defaultdict(list)
for name in result['inputs_sha256']:
    if 'leg_grades_' not in name: continue
    path=R/name; date=path.parent.name; by_ticker={}
    with gzip.open(path,'rt') as f:
        for l in json.load(f):
            p=l.get('model_p'); a=l.get('ask')
            if l.get('grade') not in ('win','loss') or not isinstance(p,(int,float)) or not isinstance(a,(int,float)) or not 0<=p<=1 or not 0<a<1: continue
            if l['ticker'] not in by_ticker or p>by_ticker[l['ticker']]['model_p']: by_ticker[l['ticker']]=l
    for l in by_ticker.values():
        if l['league'] in ('nba','nhl') and str(l.get('market')).startswith('PROP'):
            rows[l['league']].append((date,l['ticker'],float(l['model_p']),float(l['ask']),int(l['grade']=='win')))
for sport,w in [('nba',.13),('nhl',.35)]:
    x=rows[sport]; reported=result['paper'][sport]
    assert len(x)==reported['n'] and len({r[0] for r in x})==reported['n_dates']
    assert len({r[1].split('-')[1] for r in x})==reported['ticker_game_keys']
    vals=[]
    for _,_,p,a,y in x:
        q=a if p>=.95 else w*p+(1-w)*a
        def ll(z):
            z=min(.999,max(.001,z)); return -y*math.log(z)-(1-y)*math.log(1-z)
        vals.append(((p-y)**2-(a-y)**2,(q-y)**2-(a-y)**2,(q-y)**2-(p-y)**2,ll(p)-ll(a),ll(q)-ll(a),ll(q)-ll(p)))
    for j,key in enumerate(['old_ask_brier','new_ask_brier','new_old_brier','old_ask_ll','new_ask_ll','new_old_ll']):
        assert math.isclose(sum(v[j] for v in vals)/len(vals),reported['score_differences'][key]['mean'],abs_tol=1e-12)
a=json.loads((R/'research/model_continuous/round_18/results_refreshed.json').read_text())['rows']; r=result['nhl_points_no_exposed']
assert len(a)==r['n'] and len({x['date'] for x in a})==r['n_dates'] and len({x['ticker'].split('-')[1] for x in a})==r['ticker_game_keys']
for j,key in enumerate(['new_old_brier','new_old_ll']):
    z=[]
    for x in a:
        p=x['p']; ask=x['ask']; y=x['hit']; q=ask if p>=.95 else .35*p+.65*ask
        if j==0: z.append((q-y)**2-(p-y)**2)
        else:
            def ll(v):
                v=max(.001,min(.999,v)); return -y*math.log(v)-(1-y)*math.log(1-v)
            z.append(ll(q)-ll(p))
    assert math.isclose(sum(z)/len(z),r['score_differences'][key]['mean'],abs_tol=1e-12)
print('Verified source hashes, cohort sizes, ticker-derived game keys, and all paired score means.')
