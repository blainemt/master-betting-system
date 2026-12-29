#!/usr/bin/env python3
import collections,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
result=json.loads((D/'results.json').read_text()); out=json.loads((D/'cohort.json').read_text()); prior=json.loads((D.parent/'round_178/cohort.json').read_text())
for path,digest in result['sha256'].items(): assert hashlib.sha256((D.parents[2]/path).read_bytes()).hexdigest()==digest
raw=json.load(gzip.open(D.parent/'round_25/cohort.json.gz','rt'))['legs']
def valid(x):
 t=x['ticker'].split('-')
 return x['date']<'2026-11-29' and x['series'] in {'KXNBAPTS','KXNBAREB','KXNBAAST','KXNBAPRA'} and len(t)==4 and t[0]==x['series'] and t[-1].isdigit() and int(t[-1])>0 and x['side'] in {'yes','no'} and x['y'] in (0,1) and all(isinstance(x[k],(int,float)) and math.isfinite(x[k]) and 0<x[k]<1 for k in ('p','ask'))
raw=[x for x in raw if valid(x)]; ct=collections.Counter((x['date'],x['ticker']) for x in raw); raw=[x for x in raw if ct[(x['date'],x['ticker'])]==1]
def yp(x):return x['p'] if x['side']=='yes' else 1-x['p']
def key(r):return tuple(r['key'])+(r['series'],r['k'],r['m'])
selected={key(r):r for r in out['selected']}; assert len(selected)==len(out['selected']); counts=collections.Counter(); expected_legs={}
other=np.array([r['other'] for r in prior['train'] if r['interval']]); assert len(other)==result['training_interval_count']
for p in prior['test']:
 mids=sorted([x for x in raw if (x['date'],x['game'],x['player'],x['series'])==tuple(p['key'])+(p['series'],) and p['k']<int(x['ticker'].split('-')[-1])<p['m']],key=lambda x:int(x['ticker'].split('-')[-1]))
 if not mids: counts['no_intermediate']+=1; assert key(p) not in selected;continue
 nodes=[p['low']]+mids+[p['high']]; probs=np.array([yp(x) for x in nodes]); ks=[int(x['ticker'].split('-')[-1]) for x in nodes]
 if np.any(np.diff(probs)>0):counts['nonmonotone']+=1;assert key(p) not in selected;continue
 counts['included']+=1; r=selected[key(p)];assert r['intermediates']==mids
 survival=np.interp(np.arange(p['k'],p['m']+1),ks,probs); mass=-np.diff(survival); cdf=np.array([(other<=p['m']-1-v).mean() for v in range(p['k'],p['m'])]); expected=min(p['ind'],float(mass@cdf))
 assert abs(expected-r['rung'])<1e-12
 uniform=min(p['ind'],p['gap']*cdf.mean());assert abs(uniform-r['allowance'])<1e-12
 for x in nodes+[p['pra']]:
  k=(x['date'],x['ticker'],x['side']); assert k not in expected_legs or expected_legs[k]==x;expected_legs[k]=x
assert all(counts[k]==v for k,v in result['counts'].items()) and sum(counts.values())==len(prior['test'])
assert { (x['date'],x['ticker'],x['side']):x for x in out['sides']}==expected_legs
def check(rows,field,rec):
 p=np.array([r[field] for r in rows]); y=np.array([r['y'] for r in rows]); q=np.clip(p,.001,.999)
 assert np.allclose([len(p),sum(y),p.mean(),np.mean((p-y)**2),np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))],[rec[k] for k in ('n','hits','mean','brier','ll')],rtol=0,atol=1e-12)
for field,rec in result['joint_scores'].items():check(out['selected'],field,rec)
for field,rec in result['side_scores'].items():check(out['sides'],field,rec)
t=result['test']; rows=out['selected']
assert [len(rows),len(out['sides']),sum(len(x['intermediates']) for x in rows),len({(z['date'],z['ticker'],z['side']) for x in rows for z in x['intermediates']}),len({tuple(x['key'][:2]) for x in rows}),len({tuple(x['key']) for x in rows}),sum(x['y'] for x in rows)]==[t[k] for k in ('pairs','legs','intermediate_occurrences','distinct_intermediates','games','player_games','joint_hits')]
assert sorted({x['key'][0] for x in rows})==t['dates'] and dict(collections.Counter(x['series'] for x in rows))==t['series']
print('PASS: hashes, source rejoin and selection, interpolated probabilities, sides, counts, Brier and log loss')
(D/'verification.json').write_text(json.dumps({'source_hashes':'pass','independent_source_rejoin_and_selection':'pass','numpy_interpolation_and_uniform_formulas':'pass','unique_sides_and_counts':'pass','scores':'pass'},indent=2)+'\n')
