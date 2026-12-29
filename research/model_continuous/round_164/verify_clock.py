#!/usr/bin/env python3
"""Independently reproduce summary and bootstrap via CSV and per-game arrays."""
import collections, csv, gzip, json, math
from pathlib import Path
import numpy as np
root=Path('research/model_continuous/round_164')
expected=json.loads((root/'clock_reliability.json').read_text())
bins=collections.defaultdict(list)
with gzip.open(expected['source'],'rt',newline='') as f:
 for r in csv.DictReader(f):
  y=int(r['y']); p=float(r['p_clock']); q=float(r['p_ignore']);
  pc=max(.001,min(.999,p)); qc=max(.001,min(.999,q))
  item=(r['gid'],y,p,q,(p-y)**2-(q-y)**2,-math.log(pc if y else 1-pc)+math.log(qc if y else 1-qc))
  bins[r['bucket']].append(item)
  if int(r['current'])==0 and q>=.8:bins['fox_style'].append(item)
games=sorted({r[0] for group in bins.values() for r in group}); gameidx={g:i for i,g in enumerate(games)}
draws=np.random.default_rng(164).integers(0,len(games),size=(10000,len(games)))
verification={}
for name,rows in bins.items():
 n=len(rows); s=expected['groups'][name]
 fields={'n':n,'games':len({r[0] for r in rows}),'hits':sum(r[1] for r in rows),'mean_p_clock':math.fsum(r[2] for r in rows)/n,'mean_p_ignore':math.fsum(r[3] for r in rows)/n,'brier_clock_minus_ignore':math.fsum(r[4] for r in rows)/n,'ll_clock_minus_ignore':math.fsum(r[5] for r in rows)/n}
 for k,v in fields.items():assert abs(v-s[k])<1e-12,(name,k,v,s[k])
 a=np.zeros((len(games),3))
 for r in rows:a[gameidx[r[0]]]+=[1,r[4],r[5]]
 sums=a[draws].sum(axis=1)
 assert (sums[:,0]>0).all()
 for i,k in [(1,'brier_ci'),(2,'ll_ci')]:
  ci=np.quantile(sums[:,i]/sums[:,0],[.025,.975])
  assert np.max(np.abs(ci-np.array(s[k])))<1e-12,(name,k,ci,s[k])
 verification[name]=fields
assert sum(len(bins[k]) for k in ('Q1','Q2','Q3','Q4_last6'))==expected['n_total']
(root/'clock_reliability_verification.json').write_text(json.dumps({'source_rows':expected['n_total'],'n_ask':expected['n_ask'],'groups':verification,'bootstrap_ci_match':True,'method':'Independent csv/math per-row aggregation, direct repeated-game bootstrap and all point-estimate and interval checks to 1e-12.'},indent=2)+'\n')
print('Independent point estimates and bootstrap intervals match within 1e-12 for all five cells.')
