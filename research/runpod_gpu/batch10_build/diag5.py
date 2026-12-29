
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
keys=set(zip(tl.date, tl.pid.astype(str)))
need={r.game_id for r in tp.itertuples(index=False) if (r.date,str(r.pid)) in keys}
tp=tp[tp.game_id.isin(need)].drop_duplicates(['game_id','pid'])
preds,disp=fit_hierarchy(tr,tp,'NBA',True,dev,False)
for c in preds.columns: tp[c]=preds[c].values
sims=simulate_games(tp,None,'NBA',disp,4000,dev,1)
lk={(r.date,str(r.pid)):(r.game_id,str(r.pid)) for r in tp.itertuples(index=False)}
rows=[]
for r in tl.itertuples(index=False):
    k=lk.get((r.date,str(r.pid)))
    if k is None or r.stat not in sims[k]: continue
    s=sims[k]; pl=s['played']
    yes=s[r.stat]>=r.thr
    hv=yes if r.side=='yes' else ~yes
    tpr=tp[(tp.game_id==k[0])&(tp.pid.astype(str)==k[1])].iloc[0]
    act=getattr(tpr, r.stat) if r.stat!='pra' else tpr.pts+tpr.reb+tpr.ast
    rows.append(dict(prot=r.protected, side=r.side, stat=r.stat, thr=r.thr, hit=r.hit, p=hv[pl].mean(), ask=r.ask, simstat=s[r.stat][pl].mean(), actual=act,
      simmin=s['minutes'][pl].mean(), mins=tpr.minutes, q50=tpr.min_q50, rate=tpr.get('rate_pred_'+r.stat, np.nan), nteam=(tp.game_id==k[0]).sum()))
d=pd.DataFrame(rows)
print(d.groupby(['prot','side']).agg(n=('hit','size'),hit=('hit','mean'),p=('p','mean'),ask=('ask','mean'),simstat=('simstat','mean'),actual=('actual','mean'),simmin=('simmin','mean'),mins=('mins','mean'),q50=('q50','mean'),thr=('thr','median')).to_string())
print(d.groupby(['prot','stat']).agg(n=('hit','size'),simstat=('simstat','mean'),actual=('actual','mean'),rate=('rate','mean')).to_string())
print(tp.groupby('game_id').size().describe())
