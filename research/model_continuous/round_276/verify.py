#!/usr/bin/env python3
"""Independent source, split, reliability, score and clustered-interval checks."""
import datetime as dt, gzip, hashlib, json, math
from pathlib import Path
from collections import Counter
import numpy as np
D=Path('research/model_continuous/round_276')
R=json.loads((D/'results.json').read_text())
M=json.loads((D/'source_manifest.json').read_text())
def read(name):
    data=gzip.decompress((D/(name+'.jsonl.gz')).read_bytes())
    assert hashlib.sha256(data).hexdigest()==M[name]['sha256']==R['source_sha256'][name]
    lines=data.splitlines(); assert len(lines)==M[name]['rows']==R['source_rows'][name]
    return [json.loads(v) for v in lines]
f,g=read('forecasts'),read('grades')
F={r['ticker']:r for r in f}; G={r['ticker']:r for r in g}
assert len(F)==len(f) and len(G)==len(g)
with gzip.open(D/'cohort.json.gz','rt') as h: rows=json.load(h)
prior=json.loads(gzip.decompress(Path('research/model_continuous/round_275/cohort.json.gz').read_bytes()))
keys=lambda arr:{(r['ticker'],r['side']) for r in arr}
assert len(rows)==len(keys(rows)) and keys(prior).issubset(keys(rows))
assert len(prior)==R['comparison_to_round_275']['retained']==7586
previous={(r['ticker'],r['side']):r for r in prior}
for row in rows:
    key=(row['ticker'],row['side'])
    if key in previous:
        assert all(row[k]==previous[key][k] for k in row if k!='cal')
T=lambda v:dt.datetime.fromisoformat(v.replace('Z','+00:00'))
for r in rows:
    f,g=F[r['ticker']],G[r['ticker']]; side=r['side']
    assert r['p']==f[side+'_model_p'] and r['ask']==f[side+'_ask'] and r['y']==int(g['result']==side)
    assert 0<=r['p']<=1 and 0<=r['ask']<=1
    assert g['result'] in ('yes','no') and r['game']==f['event_id']==g['event_id']
    assert r['date']==f['game_date_pt'] and T(f['issued_at'])<T(f['start_utc'])
    assert g['native_market']['status']=='finalized' and T(g['graded_at'])>T(f['start_utc']) and T(g['native_market']['settlement_ts'])>T(f['start_utc'])
    assert f['source_pages'] and max(T(x['received']) for x in f['source_pages'])<=T(f['issued_at'])
    assert r['cal'] is None
train=[r for r in rows if r['date']<='2026-11-27']; test=[r for r in rows if r['date']>='2026-11-28']
new=[r for r in test if (r['ticker'],r['side']) not in keys(prior)]
assert len({r['game'] for r in train})==17 and R['w'] is None

def loss(p,y): return -math.log(min(.999,max(.001,p)) if y else 1-min(.999,max(.001,p)))
def check(group,stats,sc=None):
    assert len(group)==stats['n'] and len({r['game'] for r in group})==stats['games'] and len({r['date'] for r in group})==stats['dates'] and sum(r['y'] for r in group)==stats['hits']
    if not group:return
    for col,key in [('p','mean_p'),('ask','mean_ask'),('y','hit_rate')]:assert math.isclose(sum(r[col] for r in group)/len(group),stats[key],abs_tol=1e-12)
    if sc is None:return
    for name,col in [('raw','p'),('ask','ask')]:
        assert math.isclose(sum((r[col]-r['y'])**2 for r in group)/len(group),sc[name]['brier'],abs_tol=1e-12)
        assert math.isclose(sum(loss(r[col],r['y']) for r in group)/len(group),sc[name]['ll'],abs_tol=1e-12)
    d=sc['raw_minus_ask']
    assert math.isclose(d['brier'],sc['raw']['brier']-sc['ask']['brier'],abs_tol=1e-12)
    assert math.isclose(d['ll'],sc['raw']['ll']-sc['ask']['ll'],abs_tol=1e-12)
    for cluster in ('game','date'):
        labels=sorted({r[cluster] for r in group})
        if len(labels)<2: assert d[cluster+'_ci'] is None; continue
        z=[[r for r in group if r[cluster]==v] for v in labels]
        sums=np.array([[sum((r['p']-r['y'])**2-(r['ask']-r['y'])**2 for r in a),sum(loss(r['p'],r['y'])-loss(r['ask'],r['y']) for r in a)] for a in z]); sizes=np.array([len(a) for a in z])
        picks=np.random.default_rng(192).integers(len(labels),size=(10000,len(labels)))
        ci=np.quantile(sums[picks].sum(axis=1)/sizes[picks].sum(axis=1)[:,None],[.025,.975],axis=0).T
        assert np.allclose(ci,d[cluster+'_ci'],atol=1e-12)
check(train,R['train']); check(test,R['test'],R['scores'])
check(new,R['comparison_to_round_275']['new_test'],R['comparison_to_round_275']['new_test_scores'])
for group,b in [(test,R['buckets']),(new,R['comparison_to_round_275']['new_test_buckets'])]:
    for name,lo,hi in [('0–10%',0,.1),('10–30%',.1,.3),('30–50%',.3,.5),('50–70%',.5,.7),('70–80%',.7,.8),('80–90%',.8,.9),('90–95%',.9,.95),('95–100%',.95,1.000001),('70–90%',.7,.9)]:check([r for r in group if lo<=r['p']<hi],b[name])
for group,markets in [(test,R['markets']),(new,R['comparison_to_round_275']['new_test_markets'])]:
    for name,v in markets.items(): check([r for r in group if r['series']==name],v['stats'],v['scores'])
print(json.dumps({'verified':True,'all_eligible_sides':len(rows),'prior_sides':len(prior),'new_exposed_sides':len(new),'new_games':len({r['game'] for r in new}),'train_games':len({r['game'] for r in train}),'test_games':len({r['game'] for r in test})},indent=2))
