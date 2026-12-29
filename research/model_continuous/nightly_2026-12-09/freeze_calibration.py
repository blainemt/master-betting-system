#!/usr/bin/env python3
import json,hashlib,subprocess
from pathlib import Path
import numpy as np,pandas as pd
R=Path('/workspace/master-betting');O=Path(__file__).resolve().parent
p=O/'joined.parquet';g=pd.read_parquet(p);g=g[(g.horizon==60)&g.y.isin([0,1])&(g.date<='2026-12-08')];t=pd.read_csv(O/'health_tracker_rows.csv.gz');t=t[(t.date>='2026-12-04')&(t.date<='2026-12-08')&(t.sport=='ncaab')&(t.side=='yes')];fits={};rel={}
def fit(key,d,pcol,acol='ask'):
 d=d.dropna(subset=[pcol,acol,'y']).copy(); a=d[acol].to_numpy(float);v=d[pcol].to_numpy(float);y=d.y.to_numpy(float);v=np.where((v<=.05)|(v>=.95),a,v);ws=np.linspace(0,1,101);L=[]
 for w in ws:
  q=np.clip(a+w*(v-a),.001,.999);L.append(float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))))
 w=float(ws[np.argmin(L)]);q=a+w*(v-a);fits[key]={'w':w,'n':int(len(d)),'games':int(d.game.nunique()),'dates':sorted(d.date.unique().tolist()),'in_sample_log_loss':min(L)};rel[key]=[]
 for lo,hi in ((0,.5),(.5,.75),(.75,.9),(.9,1.001)):
  m=(a>=lo)&(a<hi)
  if m.any():rel[key].append({'band':[lo,min(hi,1.)],'n':int(m.sum()),'before_mean':float(a[m].mean()),'after_mean':float(q[m].mean()),'hit':float(y[m].mean())})
for (s,m),d in g.groupby(['sport','market']):
 if m in ('SPREAD','TOTAL'):
  d=d.copy();d['game']=d.gid.astype(str);fit(s+'|'+m,d,'p')
for m in ('spread','total'):
 d=t[t.market==m].copy()
 if len(d):fit('cbb|'+m,d,'raw')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
out={'fitted_at':subprocess.check_output(['date','-Is'],text=True).strip(),'fit_through_pt':'2026-12-08','form':'q=ask+w*(p_cap-ask), p_cap=ask when raw <=.05 or >=.95','fits':fits,'unrefrozen':{'nba|high_prop':'no new eligible raw >=.95 in selected tracker through Dec 8','nfl|high_prop':'no eligible NFL observations in checked tracker through Dec 8','cfb':'no eligible CFB observations in checked tracker through Dec 8'},'input_sha256':{'joined.parquet':sha(O/'joined.parquet'),'health_tracker_rows.csv.gz':sha(O/'health_tracker_rows.csv.gz')},'limitations':'NBA/NHL forecasts are retrospective reconstructions; CBB inputs selected tracker candidates, not unselected population. No same-data promotion; no target candidate issued pregame.'}
(O/'frozen_refits.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');(O/'reliability.json').write_text(json.dumps(rel,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
