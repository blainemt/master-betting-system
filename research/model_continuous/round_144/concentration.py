#!/usr/bin/env python3
"""Concentration of already-scored clock replay losses; outcome-dependent diagnostic."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
out=Path('research/model_continuous/round_144')
r=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',usecols=['p_clock','p_ignore','y'])
y=r.y.to_numpy(); c=r.p_clock.to_numpy(); i=r.p_ignore.to_numpy()
bd=(c-y)**2-(i-y)**2
c=np.clip(c,.001,.999); i=np.clip(i,.001,.999)
ld=-y*np.log(c)-(1-y)*np.log1p(-c)+y*np.log(i)+(1-y)*np.log1p(-i)
order=np.argsort(-np.abs(ld),kind='stable'); n=len(y)
results={'n':n,'n_ask':0,'brier_difference':float(bd.mean()),'log_loss_difference':float(ld.mean()),'signed_brier_sum':float(bd.sum()),'signed_log_loss_sum':float(ld.sum()),'ranking':'descending absolute clipped log-loss difference; ties by original row order','top':{}}
for fraction in (.01,.05):
 k=math.ceil(n*fraction); top=order[:k]; rest=order[k:]
 results['top'][str(fraction)]={'n':k,'log_loss_signed_sum':float(ld[top].sum()),'share_of_total_signed_log_loss':float(ld[top].sum()/ld.sum()),'brier_difference_remaining':float(bd[rest].mean()),'log_loss_difference_remaining':float(ld[rest].mean()),'brier_signed_sum':float(bd[top].sum())}
old=json.loads(Path('research/model_continuous/round_125/live_clock_results.json').read_text())['overall']
assert abs(old['brier_clock_minus_ignore']-results['brier_difference'])<1e-10
assert abs(old['ll_clock_minus_ignore']-results['log_loss_difference'])<1e-10
(out/'concentration.json').write_text(json.dumps(results,indent=2)+'\n'); print(json.dumps(results,indent=2))
