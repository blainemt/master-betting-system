"""Reproduce refit training populations; group by pre-refit production/ask."""
import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
scope={'__file__':str(O/'analyze.py')};exec((O/'analyze.py').read_text().split('# Retrospective model replay')[0],scope);paper=scope['paper'];fit=json.loads((O/'frozen_refits.json').read_text())['fits'];cells={}
g=pd.read_parquet(O/'joined.parquet');g=g[(g.horizon==60)&g.y.isin([0,1])&(g.date<='2026-12-01')]
for (s,m),d in g.groupby(['sport','market']):
 a=d.ask.to_numpy();p=np.where(d.p.to_numpy()>=.95,a,d.p.to_numpy());f=fit[s+'|'+m];cells[s+'|'+m]=(a,a+f['w']*(p-a),d.y.to_numpy())
for s in ('nba','nfl'):
 mask=(paper.sport==s)&paper.market.str.startswith('PROP')&((paper.p>=.95) if s=='nba' else ((paper.p>=.8)&(paper.p<.9)));d=paper[mask];a=d.ask.to_numpy();f=fit[s+'|high_prop'];cells[s+'|high_prop']=(d.prob.to_numpy(),expit(f['intercept']+f['slope']*logit(np.clip(a,.001,.999))),d.y.to_numpy())
c=pd.read_parquet(R/'research/college_pregame_2026-11-28/replay_2026_rows.parquet');c=c[(c.phase=='replay_2026')&c.sport.isin(['cbb','cfb'])&c.y.isin([0,1])&(c.ask>0)&(c.ask<1)&c.model.notna()].copy();c['date']=pd.to_datetime(c.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');c=c[c.date<='2026-12-01']
for (s,m),d in c.groupby(['sport','family']):
 a=d.ask.to_numpy();raw=d.model.to_numpy();w=fit[s+'|'+m]['w'];cells[s+'|'+m]=(a,a+w*(np.where(raw>=.95,a,raw)-a),d.y.to_numpy())
out={};md=['| Cell | Before probability bucket | n | Before mean | Refit mean | Hit rate |','|---|---:|---:|---:|---:|---:|']
for k,(a,q,y) in sorted(cells.items()):
 out[k]=[]
 for lo,hi in [(0,.5),(.5,.75),(.75,.9),(.9,1.001)]:
  z=(a>=lo)&(a<hi)
  if not z.any():continue
  r={'bucket':f'{lo:.2f}–{min(hi,1):.2f}','n':int(z.sum()),'before_mean':float(np.mean(a[z])),'refit_mean':float(np.mean(q[z])),'observed':float(np.mean(y[z]))};out[k].append(r);md.append(f"| {k.replace(chr(124), chr(47))} | {r['bucket']} | {r['n']} | {r['before_mean']:.4f} | {r['refit_mean']:.4f} | {r['observed']:.4f} |")
(O/'reliability.json').write_text(json.dumps(out,indent=2)+'\n');(O/'reliability.md').write_text('\n'.join(md)+'\n');print('\n'.join(md))
