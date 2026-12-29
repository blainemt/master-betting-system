#!/usr/bin/env python3
import csv,gzip,hashlib,json,math,subprocess
from pathlib import Path
import numpy as np
root=Path('/workspace/master-betting'); out=Path(__file__).resolve().parent
res=json.loads((out/'results.json').read_text()); src=out.parent/'round_15/discovery_slice.csv.gz'
assert hashlib.sha256(src.read_bytes()).hexdigest()==res['source_sha256']
reg=(out/'PREREG.md').relative_to(root)
assert subprocess.check_output(['git','-C',str(root),'show',res['prereg_commit']+':'+str(reg)])==(out/'PREREG.md').read_bytes()
allowed={'2026-11-06','2026-11-10','2026-11-11','2026-11-12','2026-11-13','2026-11-14'}
rows=[]
with gzip.open(src,'rt') as f:
 for r in csv.DictReader(f):
  if r['date_pt'] not in allowed or not r['ticker'].startswith('KXNBA3PT-') or r['ticker'].split('-')[-1] not in ('1','2'): continue
  rows.append(r)
assert len(rows)==1550 and len({x['ticker'] for x in rows})==775
checks=0
for cell in res['cells']:
 a=[r for r in rows if int(r['ticker'].split('-')[-1])==cell['rung'] and r['side']==cell['side']]
 y=np.array([int(x['y']) for x in a]); p=np.array([float(x['ask']) for x in a]); mid=np.array([float(x['mid']) if cell['side']=='yes' else 1-float(x['mid']) for x in a]); fee=np.ceil(100*.07*p*(1-p)-1e-12)/100
 stress=p+.01; mask=stress<1; sf=np.ceil(100*.07*stress[mask]*(1-stress[mask])-1e-12)/100
 values={'n':len(a),'games':len({x['eid'] for x in a}),'dates':len({x['date_pt'] for x in a}),'hit':y.mean(),'ask':p.mean(),'mid':mid.mean(),'fee_roi':np.sum(y-p-fee)/np.sum(p+fee),'stress_roi':np.sum(y[mask]-stress[mask]-sf)/np.sum(stress[mask]+sf),'ask_ll':np.mean(-y*np.log(p)-(1-y)*np.log1p(-p)),'ask_brier':np.mean((y-p)**2)}
 for k,v in values.items(): assert math.isclose(cell[k],float(v),rel_tol=1e-11,abs_tol=1e-12),(cell['rung'],cell['side'],k); checks+=1
 for x in res['endpoints']:
  if x['name']==f"rung{cell['rung']}_yes_mid_residual" and cell['side']=='yes': assert math.isclose(x['estimate'],float(np.mean(y-mid)),abs_tol=1e-12); checks+=1
  if x['name']==f"rung{cell['rung']}_no_net" and cell['side']=='no': assert math.isclose(x['estimate'],float(np.mean(y-p-fee)),abs_tol=1e-12); checks+=1
p=[x['p'] for x in res['endpoints']]; m=len(p); order=sorted(range(m),key=lambda i:p[i]); fac=sum(1/i for i in range(1,m+1))
for factor,name in [(1,'bh_q'),(fac,'by_q')]:
 vals=[min(1,min(p[order[j]]*m*factor/(j+1) for j in range(rank,m))) for rank in range(m)]
 for rank,i in enumerate(order): assert math.isclose(res['endpoints'][i][name],vals[rank],abs_tol=1e-12); checks+=1
report={'pass':True,'checks':checks,'scope':'independently recomputed source counts, cells, fees, point estimates, and BH/BY; did not independently rerun bootstrap or authenticate quote, settlement, game IDs or contract semantics'}
(out/'verification.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report))
