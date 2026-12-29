from pathlib import Path
import json, numpy as np, pandas as pd
D=Path(__file__).resolve().parent
x=pd.read_csv(D/'scored.csv.gz'); y=pd.read_csv(D.parent/'round_134/scored.csv.gz')
z=x.merge(y,on=['season','game','team'],suffixes=('_135','_134'),validate='one_to_one')
assert len(z)==len(x)==len(y)==1043
for col in ['hit','home','week','qb_attempts','passprod','rec_targets','rec_yards','share','rec_floor_rate','A','B','both','q_missing','r_missing']:
 assert np.allclose(z[col+'_135'],z[col+'_134'],atol=1e-12)
assert np.allclose(z.filtered_135,z.full_134,atol=1e-12)
d=x[x.season.isin([2024,2025])]; t=d.hit.to_numpy(); a=d.filtered.to_numpy(); b=d.full.to_numpy()
loss=lambda p:-(t*np.log(p)+(1-t)*np.log1p(-p))
gain=float(np.mean(loss(a)-loss(b))); B=lambda p:float(np.mean((t-p)**2))
r=json.loads((D/'results.json').read_text()); assert abs(gain-r['results']['validation']['gain'])<1e-14
assert all(x[c].isin([0,1]).all() for c in ['receiver_flag','qb_flag'])
report={'matched_round_134_rows':len(z),'baseline_forecasts_exact':True,'pooled_gain':gain,'pooled_brier_baseline':B(a),'pooled_brier_challenger':B(b),'receiver_flagged_evaluation_rows':int(x.receiver_flag.sum()),'qb_flagged_evaluation_rows':int(x.qb_flag.sum()),'scope':'Recomputes metrics and cross-checks retained cohort/features/old forecasts; does not independently reconstruct player identity or injury join, refit model, validate data vintage or contract settlement.'}
(D/'verification.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2))
