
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
tl=legs[(legs.sport=='NBA')&(legs.date>='2026-12-18')&legs.pid.notna()&(legs.stat=='pts')&(legs.side=='yes')]
tp=p[p.date.isin(set(tl.date))].copy()
preds,disp=fit_hierarchy(tr,tp,'NBA',True,dev,False)
for c in preds.columns: tp[c]=preds[c].values
sims=simulate_games(tp,None,'NBA',disp,4000,dev,1)
lk={(r.date,str(r.pid)):(r.game_id,str(r.pid)) for r in tp.itertuples(index=False)}
rows=[]
for r in tl.drop_duplicates(['date','pid','thr']).itertuples(index=False):
    k=lk.get((r.date,str(r.pid)))
    if k is None: continue
    s=sims[k]; pl=s['played']; x=s['pts'][pl]
    tpr=tp[(tp.game_id==k[0])&(tp.pid.astype(str)==k[1])].iloc[0]
    rows.append(dict(prot=r.protected, thr=r.thr, hit=r.hit, p=(x>=r.thr).mean(), mean=x.mean(), sd=x.std(), q05=np.quantile(x,.05), q25=np.quantile(x,.25), actual=tpr.pts, m=tpr.minutes, sm=s['minutes'][pl].mean(), sdm=s['minutes'][pl].std(), zero=(x==0).mean(), rate=tpr.rate_pred_pts))
d=pd.DataFrame(rows)
print(d.groupby('prot').mean().round(3).T.to_string())
print(d.sort_values('thr').head(8).round(2).to_string())
