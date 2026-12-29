#!/usr/bin/env python3
import gzip,json,sys
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text());data=json.load(gzip.open(O/'paper_nov28_grades.json.gz','rt'));best={}
for r in data['graded']:
 t=r['ticker']
 if t not in best or r['model_p']>best[t]['model_p']:best[t]=r
rows=list(best.values());out={};rng=np.random.default_rng(20261129)
for key in sorted({(r['league'],r['market']) for r in rows}):
 z=[r for r in rows if (r['league'],r['market'])==key];summ={}
 for r in z:
  q=cal_prob(r['model_p'],r['ask'],r['league'],r['market'],P);a=r['ask'];y=int(r['grade']=='win');qc=np.clip(q,.001,.999);ac=np.clip(a,.001,.999);b=(q-y)**2-(a-y)**2;l=-y*np.log(qc/ac)-(1-y)*np.log((1-qc)/(1-ac));v=summ.setdefault(r['game'],[0,0.,0.]);v[0]+=1;v[1]+=b;v[2]+=l
 a=np.array(list(summ.values()));t=a.sum(axis=0);ci=None
 if len(a)>1:
  bs=a[rng.integers(0,len(a),(10000,len(a)))].sum(axis=1);ci=np.quantile(bs[:,1:]/bs[:,0,None],[.025,.975],axis=0).T.tolist()
 out['|'.join(key)]={'n':len(z),'games':len(summ),'brier':float(t[1]/t[0]),'ll':float(t[2]/t[0]),'ci95_game':ci,'hits':sum(r['grade']=='win' for r in z)}
(O/'paper_grading_results.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps(out,indent=2))
