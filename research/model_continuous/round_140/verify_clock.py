#!/usr/bin/env python3
"""Independent vectorized loss checks against saved group metrics and prior rounds."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous')
df=pd.read_csv(root/'round_125/live_clock_rows.csv.gz',usecols=['gid','date','current','threshold','p_clock','p_ignore','y'])
saved=json.loads((root/'round_140/clock_absolute.json').read_text())
for name, frame in [('all',df),('unresolved',df[df.current<df.threshold]),('decided',df[df.current>=df.threshold])]:
 y=frame.y.to_numpy(); pc=frame.p_clock.to_numpy(); pi=frame.p_ignore.to_numpy(); c=np.clip(pc,.001,.999); i=np.clip(pi,.001,.999)
 result={'n':len(frame),'hits':int(y.sum()),'games':frame.gid.nunique(),'hit_rate':y.mean(),'clock':pc.mean(),'ignore':pi.mean(),'clock_brier':np.mean((pc-y)**2),'ignore_brier':np.mean((pi-y)**2),'clock_ll':np.mean(-y*np.log(c)-(1-y)*np.log1p(-c)),'ignore_ll':np.mean(-y*np.log(i)-(1-y)*np.log1p(-i)),'delta_brier':np.mean((pc-pi)*(pc+pi-2*y)),'delta_ll':np.mean(y*np.log(i/c)+(1-y)*np.log((1-i)/(1-c)))}
 for k,v in result.items(): assert math.isclose(float(v),saved['groups'][name][k],abs_tol=3e-12,rel_tol=1e-11),(name,k,v,saved['groups'][name][k])
assert df.date.nunique()==saved['dates']
p125=json.loads((root/'round_125/live_clock_results.json').read_text())['overall']; p131=json.loads((root/'round_131/clock_diagnostic.json').read_text())
for old,new in [(p125,saved['groups']['all']),(p131,saved['groups']['unresolved'])]:
 for field,ref in [('brier_clock_minus_ignore','delta_brier'),('ll_clock_minus_ignore','delta_ll')]: assert math.isclose(old[field],new[ref],abs_tol=3e-12)
out={'verified':True,'method':'Independent pandas/numpy vectorization, alternate loss difference algebra; reconciled prior overall and unresolved summaries','n':len(df),'games':int(df.gid.nunique()),'dates':int(df.date.nunique()),'new_replay_rows':0,'n_ask':0}
(root/'round_140/clock_verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
