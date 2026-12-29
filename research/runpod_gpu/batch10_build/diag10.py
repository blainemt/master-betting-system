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
  tr=p[(p.date<'2026-12-18')&(p.prior_games>=3)]
  tl=legs[(legs.sport==sport)&(legs.date>='2026-12-18')&legs.pid.notna()&legs.stat.notna()]
  tp=p[p.date.isin(set(tl.date))].copy()
  preds,disp=fit_hierarchy(tr,tp,sport,True,dev,False)
  for c in preds.columns: tp[c]=preds[c].values
  sims=simulate_games(tp,None,sport,disp,3000,dev,1)
  rows=[]
  for r in tl.drop_duplicates(['date','pid','stat','thr','side']).itertuples(index=False):
    m=tp[(tp.date==r.date)&(tp.pid.astype(str)==str(r.pid))]
    if len(m)==0: continue
    t=m.iloc[0]; k=(t.game_id,str(t.pid))
    if k not in sims or r.stat not in sims[k]: continue
    s=sims[k]; pl=s['played']
    if pl.sum()<10: continue
    x=s[r.stat][pl].astype(float)
    hit_sim = (x>=r.thr) if r.side=='yes' else (x<r.thr)
    rows.append(dict(stat=r.stat, side=r.side, prot=r.protected, thr=r.thr, hit=r.hit, ask=r.ask, p=hit_sim.mean(), mean=x.mean(), sd=x.std(),
      actual=t[r.stat] if r.stat in tp.columns else np.nan, act_min=t.minutes, sim_min=s['minutes'][pl].mean(), played=t.played,
      q50=t.min_q50, q05m=t.min_q05, q95m=t.min_q95, rate=t.get('rate_pred_'+r.stat, np.nan)))
  d=pd.DataFrame(rows)
  print(sport,'disp',{k:round(v,3) for k,v in disp.items()})
  g=d.groupby(['stat','side']).agg(n=('p','size'),hit=('hit','mean'),ask=('ask','mean'),p=('p','mean'),mean=('mean','mean'),sd=('sd','mean'),actual=('actual','mean'),act_min=('act_min','mean'),sim_min=('sim_min','mean'),q50=('q50','mean'),played=('played','mean'))
  print(g.round(3).to_string())
  pp=tp[tp.played==1]
  print(sport,'played rows',len(pp),'act_min',round(pp.minutes.mean(),2),'q50',round(pp.min_q50.mean(),2),'q05',round(pp.min_q05.mean(),2),'q95',round(pp.min_q95.mean(),2),'min_mean_pred',round(pp.min_mean_pred.mean(),2), 'p_play', round(tp.p_play.mean(),3), 'played', round(tp.played.mean(),3))
