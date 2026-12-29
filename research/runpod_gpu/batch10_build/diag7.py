
import sys, numpy as np, pandas as pd
sys.argv=['x']
exec(open('/root/batch10/run_gpu_batch10.py').read().split('def main(')[0])
import torch
dev=torch.device('cuda')
P=load_panels('/root/batch10/data')
panels={k:add_history_features(v) for k,v in P.items()}
raw, legs, pm, names = load_real('/root/batch10/data')
legs = map_legs_to_players(legs, panels)
p=panels['NBA']
tr=p[(p.date<'2026-12-18')&(p.prior_games>=3)]
tl=legs[(legs.sport=='NBA')&(legs.date>='2026-12-18')&legs.pid.notna()&legs.stat.notna()]
tp=p[p.date.isin(set(tl.date))].copy()
preds,disp=fit_hierarchy(tr,tp,'NBA',True,dev,False)
for c in preds.columns: tp[c]=preds[c].values
tp['key']=list(zip(tp.date, tp.pid.astype(str)))
m=tl.merge(tp, left_on=['date', tl.pid.astype(str)], right_on=['date','pid'], suffixes=('','_p'))
for st in ['pts','reb','ast','tpm','pra']:
    d=m[(m.stat==st)&(m.played==1)]
    if not len(d): continue
    act = d.pts+d.reb+d.ast if st=='pra' else d[st]
    pr = d['rate_pred_pts']+d['rate_pred_reb']+d['rate_pred_ast'] if st=='pra' else d['rate_pred_'+st]
    print(st, 'prot share', d.protected.mean().round(2), 'n', len(d), 'actual', round(act.mean(),2), 'pred_rate*act_min', round((pr*d.minutes).mean(),2), 'prior_mean10', round(d['mean_'+st].mean(),2) if st!='pra' else '')
