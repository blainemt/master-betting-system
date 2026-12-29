import pandas as pd, numpy as np, json
d=pd.read_pickle('/workspace/master-betting/research/nhl_factors/games_analysis.pkl')
d=d[d.gf_h_fin.notna()&d.close_p_ml.notna()].copy()
d['ph']=d.close_p_ml.astype(float)
# close_p_ml assumed home win prob; verify vs y_ml
print('corr close_p_ml vs y_ml', np.corrcoef(d.ph, d.y_ml)[0,1], 'home win rate', d.y_ml.mean(), 'mean ph', d.ph.mean())
d['fav_home']=d.ph>=0.5
d['pfav']=np.where(d.fav_home,d.ph,1-d.ph)
d['m_fav']=np.where(d.fav_home, d.gf_h_fin-d.ga_h_fin, d.ga_h_fin-d.gf_h_fin)
d['ot']=d.ot.astype(bool)
print('OT margins', d[d.ot].m_fav.abs().value_counts().to_dict())
def summ(x):
    n=len(x)
    return dict(n=n, fav_win=(x.m_fav>0).mean().round(4), fav_plus15=(x.m_fav>=-1).mean().round(4),
      fav_lose_by1=(x.m_fav==-1).mean().round(4), fav_lose_by2plus=(x.m_fav<=-2).mean().round(4),
      dog_plus15=(x.m_fav<=1).mean().round(4), dog_win=(x.m_fav<0).mean().round(4),
      fav_win_by1=(x.m_fav==1).mean().round(4), fav_win_by2plus=(x.m_fav>=2).mean().round(4),
      ot_rate=x.ot.mean().round(4), mean_pfav=x.pfav.mean().round(4))
out={}
out['all']=summ(d)
for lo,hi in [(0.5,0.55),(0.55,0.6),(0.6,0.65),(0.65,0.7),(0.7,0.8),(0.8,1.01)]:
    out[f'pfav_{lo}-{hi}']=summ(d[(d.pfav>=lo)&(d.pfav<hi)])
for s,x in d.groupby('season'): out[f'season_{s}']=summ(x)
# favorite losses: share that are by exactly 1 vs 2+
L=d[d.m_fav<0]; DL=d[d.m_fav>0]
out['fav_losses']=dict(n=len(L), by1=(L.m_fav==-1).mean().round(4), by2=(L.m_fav==-2).mean().round(4), by3plus=(L.m_fav<=-3).mean().round(4), ot_share=L.ot.mean().round(4))
out['dog_losses_i.e._fav_wins']=dict(n=len(DL), by1=(DL.m_fav==1).mean().round(4), by2=(DL.m_fav==2).mean().round(4), by3plus=(DL.m_fav>=3).mean().round(4), ot_share=DL.ot.mean().round(4))
# regulation-only losses by 1 vs 2 (exclude OT) -> ENG converts some 1-goal deficits to 2
Lr=L[~L.ot]; out['fav_reg_losses']=dict(n=len(Lr), by1=(Lr.m_fav==-1).mean().round(4), by2=(Lr.m_fav==-2).mean().round(4))
Dr=DL[~DL.ot]; out['dog_reg_losses']=dict(n=len(Dr), by1=(Dr.m_fav==1).mean().round(4), by2=(Dr.m_fav==2).mean().round(4))
json.dump(out,open('margins_hist_2023_2026.json','w'),indent=1,default=float)
for k,v in out.items(): print(k,v)
