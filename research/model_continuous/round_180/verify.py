#!/usr/bin/env python3
import collections, hashlib, json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent; root=D.parents[2]
res=json.loads((D/'results.json').read_text()); out=json.loads((D/'cohort.json').read_text())
for name,h in res['hashes'].items(): assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
p=json.loads((D.parent/'round_179/cohort.json').read_text()); tr=json.loads((D.parent/'round_178/cohort.json').read_text())['train']; tr=[x for x in tr if x['interval']]
other=np.array([r['other'] for r in tr]); component=np.array([r['component'] for r in tr]); assert len(tr)==res['training']['interval_triads']
assert len({tuple(r['key'][:2]) for r in tr})==res['training']['games'] and sorted({r['key'][0] for r in tr})==res['training']['dates']
assert {str(k):v for k,v in sorted(collections.Counter(component.tolist()).items())}==res['training']['component_counts']
assert len(out['rows'])==len(p['selected'])
def yes(x): return x['p'] if x['side']=='yes' else 1-x['p']
def kr(r):return (tuple(r['key']),r['series'],r['k'],r['m'])
actual={kr(x):x for x in out['rows']}; assert len(actual)==len(out['rows'])
side_dict={}
for prev in p['selected']:
    row=actual[kr(prev)]; assert row['y']==prev['y'] and row['ind']==prev['ind']
    nodes=[prev['low'],*prev['intermediates'],prev['high']]; thresholds=[int(x['ticker'].rsplit('-',1)[1]) for x in nodes]
    vals=np.arange(prev['k'],prev['m']+1); surv=np.interp(vals,thresholds,[yes(x) for x in nodes]); masses=-np.diff(surv)
    cond=[]; pooled=[]
    for v in vals[:-1]:
        allowed=other<=prev['m']-1-v; same=component==v; pool=allowed.mean(); pooled.append(pool);cond.append((np.sum(allowed & same)+10*pool)/(same.sum()+10))
    assert np.isclose(row['pooled'],min(prev['ind'],masses@pooled),atol=1e-12,rtol=0)
    assert np.isclose(row['conditional'],min(prev['ind'],masses@cond),atol=1e-12,rtol=0)
    for x in nodes+[prev['pra']]:
        k=(x['date'],x['ticker'],x['side']); assert k not in side_dict or side_dict[k]==x; side_dict[k]=x
assert {(x['date'],x['ticker'],x['side']):x for x in out['sides']}==side_dict
assert side_dict=={(x['date'],x['ticker'],x['side']):x for x in p['sides']}
def check(rows,field,rec):
    prob=np.array([r[field] for r in rows]);y=np.array([r['y'] for r in rows]);q=np.clip(prob,.001,.999)
    observed=[len(y),sum(y),prob.mean(),np.mean((prob-y)**2),np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))]
    assert np.allclose(observed,[rec[k] for k in ('n','hits','mean','brier','ll')],atol=1e-12,rtol=0)
for name,rec in res['joint_scores'].items():check(out['rows'],name,rec)
for name,rec in res['side_scores'].items():check(out['sides'],name,rec)
t=res['test']; rows=out['rows']
assert [len(rows),len({tuple(x['key'][:2]) for x in rows}),len({tuple(x['key']) for x in rows}),sum(x['y'] for x in rows),len(out['sides'])]==[t[k] for k in ('pairs','games','player_games','joint_hits','sides')]
assert sorted({x['key'][0] for x in rows})==t['dates'] and dict(collections.Counter(x['series'] for x in rows))==t['series']
assert sum(len(x['parts']) for x in rows)==t['parts'] and sum(x['same_n']==0 for r in rows for x in r['parts'])==t['parts_with_no_same_training']
print('PASS: hashes, source cohort, independent interpolation and conditional formula, sides, counts and scores')
(D/'verification.json').write_text(json.dumps({'hashes':'pass','cohort_and_sides':'pass','numpy_interpolation_and_conditional_formula':'pass','counts_and_scores':'pass'},indent=2)+'\n')
