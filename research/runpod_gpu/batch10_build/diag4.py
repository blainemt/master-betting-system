
import sys, numpy as np, pandas as pd
sys.argv=['x']
exec(open('/root/batch10/run_gpu_batch10.py').read().split('def main(')[0])
import torch
dev=torch.device('cuda')
P=load_panels('/root/batch10/data')
p=add_history_features(P['NBA'])
tr=p[(p.date<'2026-12-18')&(p.prior_games>=3)]
te=p[(p.date>='2026-12-18')].drop_duplicates(['game_id','pid']).copy()
preds,disp=fit_hierarchy(tr, te, 'NBA', True, dev, False)
for c in preds.columns: te[c]=preds[c].values
sims=simulate_games(te, None, 'NBA', disp, 4000, dev, 1)
rows=[]
for r in te.itertuples(index=False):
    s=sims[(r.game_id,str(r.pid))]
    pl=s['played']
    rows.append(dict(played=r.played, mins=r.minutes, sim_mins=float(s['minutes'][pl].mean()) if pl.any() else np.nan, q50=r.min_q50, mpred=r.min_mean_pred,
      pts=r.pts, sim_pts=float(s['pts'][pl].mean()) if pl.any() else np.nan, rate=r.rate_pred_pts, pplay=r.p_play, simplay=pl.mean(), src=r.src))
d=pd.DataFrame(rows)
print(d[d.played==1].describe().T[['count','mean','50%']].to_string())
print('disp', disp)
