#!/usr/bin/env python3
"""One-date CBB shadow input exploratory calibration, frozen for later only."""
import gzip,json,hashlib
from pathlib import Path
import numpy as np
O=Path(__file__).resolve().parent;src=O/'cbb_prereg_receipts.json.gz';rows=json.load(gzip.open(src,'rt'))['graded']['2026-12-01'];out={};buckets={}
for fam in ('spread','total','winner'):
 d=[r for r in rows if r['family']==fam];assert all(r['date']=='2026-12-03' for r in d);a=np.array([r['ask'] for r in d]);p=np.array([r['model'] for r in d]);y=np.array([r['y'] for r in d]);p=np.where((p<=.05)|(p>=.95),a,p);weights=np.linspace(0,1,101);loss=[]
 for w in weights:
  q=np.clip(a+w*(p-a),.001,.999);loss.append(float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))))
 w=float(weights[np.argmin(loss)]);q=a+w*(p-a);out['cbb|'+fam]={'w':w,'n':len(d),'games':len({r['game'] for r in d}),'dates':['2026-12-03'],'in_sample_log_loss':min(loss),'form':'q=ask+w*(served_model-ask); raw model <=.05 or >=.95 maps to ask','source':'Dec 3 unselected YES shadow observations, earliest pretip model/ask; native binary final'};buckets['cbb|'+fam]=[]
 for lo,hi in ((0,.5),(.5,.75),(.75,.9),(.9,1.001)):
  z=(a>=lo)&(a<hi)
  if z.any():buckets['cbb|'+fam].append({'bucket':f'{lo:.2f}–{min(1,hi):.2f}','n':int(z.sum()),'before_mean':float(a[z].mean()),'refit_mean':float(q[z].mean()),'observed':float(y[z].mean())})
result={'fitted_through_pt':'2026-12-03','fits':out,'training_input_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'warning':'Exploratory one-date candidate; the shadow model/ticker identity and full independent quote custody have not been audited. No production path or same-data promotion.'};(O/'frozen_cbb_refits.json').write_text(json.dumps(result,indent=2)+'\n');(O/'cbb_reliability.json').write_text(json.dumps(buckets,indent=2)+'\n');print(json.dumps(result,indent=2))
