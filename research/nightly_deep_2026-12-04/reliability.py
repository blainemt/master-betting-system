"""Reproduce refit training populations; group by pre-refit production/ask."""
import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
scope={'__file__':str(O/'analyze.py')};exec((O/'analyze.py').read_text().split('# Retrospective model replay')[0],scope);paper=scope['paper'];fit=json.loads((O/'frozen_refits.json').read_text())['fits'];cells={}
g=pd.read_parquet(O/'joined.parquet');g=g[(g.horizon==60)&g.y.isin([0,1])&(g.date<='2026-12-03')]
for (s,m),d in g.groupby(['sport','market']):
 a=d.ask.to_numpy();p=np.where((d.p.to_numpy()>=.95)|(d.p.to_numpy()<=.05),a,d.p.to_numpy());f=fit[s+'|'+m];cells[s+'|'+m]=(a,a+f['w']*(p-a),d.y.to_numpy())
out={};md=['| Cell | Before probability bucket | n | Before mean | Refit mean | Hit rate |','|---|---:|---:|---:|---:|---:|']
for k,(a,q,y) in sorted(cells.items()):
 out[k]=[]
 for lo,hi in [(0,.5),(.5,.75),(.75,.9),(.9,1.001)]:
  z=(a>=lo)&(a<hi)
  if not z.any():continue
  r={'bucket':f'{lo:.2f}–{min(hi,1):.2f}','n':int(z.sum()),'before_mean':float(np.mean(a[z])),'refit_mean':float(np.mean(q[z])),'observed':float(np.mean(y[z]))};out[k].append(r);md.append(f"| {k.replace(chr(124), chr(47))} | {r['bucket']} | {r['n']} | {r['before_mean']:.4f} | {r['refit_mean']:.4f} | {r['observed']:.4f} |")
(O/'reliability.json').write_text(json.dumps(out,indent=2)+'\n');(O/'reliability.md').write_text('\n'.join(md)+'\n');print('\n'.join(md))
