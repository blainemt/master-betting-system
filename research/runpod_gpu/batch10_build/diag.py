
import sys, numpy as np, pandas as pd
sys.argv=['x']
exec(open('/root/batch10/run_gpu_batch10.py').read().split('def main(')[0])
import torch
dev=torch.device('cuda')
P=load_panels('/root/batch10/data')
p=add_history_features(P['NBA'])
tr=p[(p.date<'2026-12-18')&(p.prior_games>=3)&(p.played==1)]
te=p[(p.date>='2026-12-18')&(p.played==1)]
for ep in [15, 60, 150]:
    qm=TorchMLP(dev, len(TAUS), epochs=ep, loss='quantile'); qm.taus=TAUS
    qm.fit(tr[FEATS].astype(np.float32).values, tr.minutes.values.astype(float))
    Q=np.sort(qm.predict(te[FEATS].astype(np.float32).values),axis=1)
    print(ep, 'q50 mean', Q[:,5].mean(), 'actual', te.minutes.mean(), 'mae', np.abs(Q[:,5]-te.minutes).mean(), 'cov80', ((te.minutes.values>=Q[:,1])&(te.minutes.values<=Q[:,9])).mean(), 'prior mae', np.abs(te.min_mean10-te.minutes).mean())
