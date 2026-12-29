#!/usr/bin/env python3
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
from pathlib import Path
import json, subprocess
import numpy as np
import pandas as pd
p=Path(__file__).resolve().parent; root=p.parents[4]
r=json.loads((p/'results.json').read_text()); x=pd.read_csv(p/'predictions.csv.gz',dtype={'gid':str}); assert set(x.season)=={'2024-25','2025-26'} and len(x)==r['split']['validation_rows']
reg=str((p/'PREREG.md').relative_to(root)); assert subprocess.check_output(['git','show',r['prereg_commit']+':'+reg],cwd=root)==(p/'PREREG.md').read_bytes()
assert x.gid.nunique()==r['split']['validation_games'] and x.vacated_fga.ge(0).all() and x.persistent_fga.ge(0).all()
def l(y,p):
 p=np.clip(p,1e-8,1-1e-8); return np.where(y==1,-np.log(p),-np.log1p(-p))
checks={}
for key,y,b,c,seed in [('appearance',1-x.missing.to_numpy(),x.p_appearance_base.to_numpy(),x.p_appearance_challenger.to_numpy(),136901),('score20',(x.target.to_numpy()>=20).astype(int),x.p_20_base.to_numpy(),x.p_20_challenger.to_numpy(),136902)]:
 z=r['outcomes'][key]; g=l(y,b)-l(y,c); bg=(y-b)**2-(y-c)**2
 for a,v in [('base_ll',l(y,b).mean()),('challenger_ll',l(y,c).mean()),('ll_gain',g.mean()),('brier_gain',bg.mean())]: assert abs(z[a]-v)<1e-12,(key,a)
 groups=x.assign(gain=g).groupby('gid').gain.sum().to_numpy(); rng=np.random.default_rng(seed); signs=rng.choice([-1,1],(20000,len(groups))); pval=(1+(np.abs(signs@groups)>=abs(groups.sum())-1e-12).sum())/20001
 assert abs(z['p']-pval)<.025
 for season in ('2024-25','2025-26'):
  m=x.season.to_numpy()==season; assert abs(z['seasons'][season]['ll_gain']-g[m].mean())<1e-12
 checks[key]={'ll_gain':float(g.mean()),'brier_gain':float(bg.mean()),'independent_sign_flip_p':float(pval),'reported_p':z['p']}
ps=sorted(z['p'] for z in r['outcomes'].values()); assert all(0<=z['by_q']<=1 and z['by_q']>=z['bh_q'] for z in r['outcomes'].values())
(p/'verification.json').write_text(json.dumps({'prereg_custody_verified':True,'rows':len(x),'games':int(x.gid.nunique()),'checks':checks,'limits':'Independent score/sign-flip recomputation only; not source rebuild, refit, bootstrap or quote authentication.'},indent=2)+'\n')
print((p/'verification.json').read_text())
