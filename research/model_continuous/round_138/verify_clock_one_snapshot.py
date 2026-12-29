#!/usr/bin/env python3
import collections,csv,gzip,hashlib,json,math
import numpy as np
from pathlib import Path
path=Path('research/model_continuous/round_138')
expected=json.loads((path/'clock_one_snapshot.json').read_text())
by_combo=collections.defaultdict(dict)
with gzip.open('research/model_continuous/round_125/live_clock_rows.csv.gz','rt') as f:
 for r in csv.DictReader(f):
  by_combo[(r['gid'],r['pid'],r['market'])][r['bucket']]=r
order=['Q1','Q2','Q3','Q4_last6']; selected=[]
for key,rows in by_combo.items():
 assert len(rows)==4 and set(rows)==set(order)
 ix=int(hashlib.sha256('|'.join(key).encode()).hexdigest()[:16],16)%4
 selected.append(rows[order[ix]])
def ll(p,y):
 p=max(.001,min(.999,float(p)))
 return -(y*math.log(p)+(1-y)*math.log1p(-p))
bs=[]; ls=[]
for row in selected:
 y=int(row['y']); a=float(row['p_clock']); b=float(row['p_ignore'])
 bs.append((a-y)**2-(b-y)**2); ls.append(ll(a,y)-ll(b,y))
out={'n':len(selected),'games':len({r['gid'] for r in selected}),'dates':len({r['date'] for r in selected}),'hits':sum(int(r['y']) for r in selected),'bucket_counts':dict(collections.Counter(r['bucket'] for r in selected)),'clock_minus_ignore_brier':math.fsum(bs)/len(bs),'clock_minus_ignore_log_loss':math.fsum(ls)/len(ls)}
for k in ('n','games','dates','hits','bucket_counts'): assert out[k]==expected[k],k
for k in ('clock_minus_ignore_brier','clock_minus_ignore_log_loss'): assert abs(out[k]-expected[k])<1e-12,k
game_values=collections.defaultdict(lambda: [[],[]])
for row,b,l in zip(selected,bs,ls):
 game_values[row['gid']][0].append(b); game_values[row['gid']][1].append(l)
mat=np.array([[len(x[0]),math.fsum(x[0]),math.fsum(x[1])] for x in game_values.values()])
rng=np.random.default_rng(138); draws=[]
for _ in range(2000):
 z=mat[rng.integers(len(mat),size=len(mat))].sum(axis=0); draws.append(z[1:]/z[0])
ci=np.percentile(draws,[2.5,97.5],axis=0)
out['brier_ci']=ci[:,0].tolist(); out['log_loss_ci']=ci[:,1].tolist()
for k in ('brier_ci','log_loss_ci'):
 assert all(abs(a-b)<1e-12 for a,b in zip(out[k],expected[k])),k
(path/'clock_independent_verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
