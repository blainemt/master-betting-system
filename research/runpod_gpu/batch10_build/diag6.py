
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
pl=te[te.played==1]
for st in ['pts','reb','ast','tpm']:
    exp=pl['rate_pred_'+st]*pl.minutes
    print(st, 'actual', pl[st].mean(), 'rate*actual_min', exp.mean(), 'ratio', pl[st].sum()/exp.sum())
print('team minutes played sum per team-game', te[te.played==1].groupby(['game_id','team']).minutes.sum().describe().to_string())
print('rows per team-game', te.groupby(['game_id','team']).size().describe().to_string())
print('p_play by played', te.groupby('played').p_play.mean().to_string())
