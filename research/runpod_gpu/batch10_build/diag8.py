
import sys, numpy as np, pandas as pd
sys.argv=['x']
exec(open('/root/batch10/run_gpu_batch10.py').read().split('def main(')[0])
import torch
dev=torch.device('cuda')
P=load_panels('/root/batch10/data')
panels={k:add_history_features(v) for k,v in P.items()}
raw, legs, pm, names = load_real('/root/batch10/data')
legs = map_legs_to_players(legs, panels)
for sport in ['NBA','NHL']:
  p=panels[sport]
  for fs in ['2026-12-03','2026-12-18']:
    tr=p[(p.date<fs)&(p.prior_games>=3)]
    tl=legs[(legs.sport==sport)&(legs.date>=fs)&legs.pid.notna()&legs.stat.notna()]
    tp=p[p.date.isin(set(tl.date))].copy()
    preds,disp=fit_hierarchy(tr,tp,sport,True,dev,False)
    for c in preds.columns: tp[c]=preds[c].values
    m=tl.merge(tp, left_on=['date', tl.pid.astype(str)], right_on=['date','pid'], suffixes=('','_p'))
    m=m[m.played==1]
    for st in STATS[sport]:
        d=m[m.stat==st]
        if len(d)<5 or 'rate_pred_'+st not in d: continue
        act=d[st]; e_model=d['rate_pred_'+st]*d.minutes; e_hist=d['rate_'+st]*d.minutes
        e_mean=d['mean_'+st]
        best=None
        for w in [0,0.25,0.5,0.75,1.0]:
            e=w*e_model+(1-w)*e_hist
            mae=np.nanmean(np.abs(e-act))
            if best is None or mae<best[1]: best=(w,mae)
        print(sport, fs, st, 'n', len(d), 'act', round(act.mean(),2), 'model', round(e_model.mean(),2), 'hist_rate*min', round(e_hist.mean(),2), 'mean10', round(e_mean.mean(),2), 'best_w_model', best[0], 'mae', round(best[1],3), 'mae_model', round(np.nanmean(np.abs(e_model-act)),3), 'mae_hist', round(np.nanmean(np.abs(e_hist-act)),3))
