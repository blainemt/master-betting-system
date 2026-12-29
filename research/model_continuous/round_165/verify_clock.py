#!/usr/bin/env python3
"""Independent CSV/math aggregation and direct repeated-game bootstrap."""
import collections,csv,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
root=Path('research/model_continuous/round_165')
r=json.loads((root/'clock_markets.json').read_text()); path=Path(r['source'])
assert hashlib.sha256(path.read_bytes()).hexdigest()==r['source_sha256']
bins=collections.defaultdict(list)
with gzip.open(path,'rt',newline='') as f:
 reader=csv.DictReader(f); assert 'ask' not in reader.fieldnames
 for x in reader:
  y=int(x['y']); p=float(x['p_clock']); q=float(x['p_ignore']); pc=max(.001,min(.999,p)); qc=max(.001,min(.999,q))
  bins[x['market']].append((x['gid'],x['pid'],y,p,q,(p-y)**2-(q-y)**2,-math.log(pc if y else 1-pc)+math.log(qc if y else 1-qc)))
games=sorted({x[0] for rows in bins.values() for x in rows}); idx={g:i for i,g in enumerate(games)}
draws=np.random.default_rng(165).integers(0,len(games),size=(10000,len(games)))
verified={}
for market,rows in bins.items():
 n=len(rows); s=r['markets'][market]
 fields={'n':n,'records':len({(x[0],x[1]) for x in rows}),'games':len({x[0] for x in rows}),'hits':sum(x[2] for x in rows),'mean_p_clock':math.fsum(x[3] for x in rows)/n,'mean_p_ignore':math.fsum(x[4] for x in rows)/n,'brier_clock_minus_ignore':math.fsum(x[5] for x in rows)/n,'ll_clock_minus_ignore':math.fsum(x[6] for x in rows)/n}
 for k,v in fields.items(): assert abs(v-s[k])<1e-12,(market,k,v,s[k])
 a=np.zeros((len(games),3))
 for x in rows:a[idx[x[0]]]+=[1,x[5],x[6]]
 sums=a[draws].sum(axis=1); assert (sums[:,0]>0).all()
 for i,k in [(1,'brier_ci'),(2,'ll_ci')]:
  ci=np.quantile(sums[:,i]/sums[:,0],[.025,.975]); assert np.max(np.abs(ci-np.array(s[k])))<1e-12,(market,k)
 verified[market]=fields
assert sum(x['n'] for x in verified.values())==r['n_total'] and len(games)==r['games_total']
(root/'clock_verification.json').write_text(json.dumps({'source_rows':r['n_total'],'games':len(games),'n_ask':0,'markets':verified,'bootstrap_ci_match':True,'method':'Independent CSV/math aggregation and direct repeated-game bootstrap; matched to 1e-12.'},indent=2)+'\n')
print('Independent counts, scores and bootstrap intervals match to 1e-12.')
