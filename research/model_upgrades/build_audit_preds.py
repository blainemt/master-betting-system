import pandas as pd, numpy as np, glob, os
OUT='/workspace/audit_loop_dec16/preds'
man=[]
for f in sorted(glob.glob('fbq002_oos_*.parquet')):
    d=pd.read_parquet(f); tag=os.path.basename(f)[10:-8]
    base=pd.DataFrame({'date':d.date,'gid':d.gid,'season':d.season,'outcome':d.hit.astype(int),'p_market':d.p_market,'p_model':1-d.pred_logistic})
    base.to_csv(f'{OUT}/FBQ-002_{tag}_all.csv',index=False); man.append((f'FBQ-002_{tag}_all',len(base)))
    for c in [10,20,30]:
        k=base[d[f'kept_mono_lgb_{c}']==1]; k.to_csv(f'{OUT}/FBQ-002_{tag}_kept{c}.csv',index=False); man.append((f'FBQ-002_{tag}_kept{c}',len(k)))
# FBQ-004 NCAAB forward Kalshi legs with saved calibrators
l=pd.read_parquet('ncaab_legs.parquet')
l=l[(l.a_ok==True)&l.a.notna()&l.y.notna()]
for col in ['p','cal_platt','cal_beta','cal_iso','cal_anchor']:
    o=pd.DataFrame({'date':l.date,'gid':l.game_id,'outcome':l.y.astype(int),'p_market':l.a,'p_model':l[col]})
    o.to_csv(f'{OUT}/FBQ-004_fwd_{col}.csv',index=False); man.append((f'FBQ-004_fwd_{col}',len(o)))
h=l[l.a>=0.90]
o=pd.DataFrame({'date':h.date,'gid':h.game_id,'outcome':h.y.astype(int),'p_market':h.a,'p_model':h.cal_anchor})
o.to_csv(f'{OUT}/FBQ-004_fwd_ask90plus.csv',index=False); man.append(('FBQ-004_fwd_ask90plus',len(o)))
# FBQ-014 injury usage cascade OOS selected
d=pd.read_parquet('fbq014_oos_selected.parquet')
for sport in sorted(d.sport.unique()):
    s=d[d.sport==sport]
    over=s.side_over.astype(bool)
    ask=np.where(over,s.best_over,s.best_under)
    o=pd.DataFrame({'date':s.date,'gid':s.gid,'outcome':np.where(over,s.y,1-s.y).astype(int),'p_market':ask,'p_model':np.where(over,s.p_hat,1-s.p_hat),'depleted':s.depleted})
    o=o[o.p_market.notna()]
    o.to_csv(f'{OUT}/FBQ-014_{sport}_selected.csv',index=False); man.append((f'FBQ-014_{sport}_selected',len(o)))
    dep=o[o.depleted==1]; dep.to_csv(f'{OUT}/FBQ-014_{sport}_selected_depleted.csv',index=False); man.append((f'FBQ-014_{sport}_selected_depleted',len(dep)))
# FBQ-015 pace/blowout legs: bet each side at ask
d=pd.read_parquet('fbq015_legs.parquet')
for (sp,side),s in d.groupby(['sport','side']):
    o=pd.DataFrame({'date':s.date,'gid':s.gid,'outcome':s.hit.astype(int),'p_market':s.ask,'p_model':s.fair}).dropna(subset=['p_market','outcome'])
    o.to_csv(f'{OUT}/FBQ-015_{sp}_{side}_all.csv',index=False); man.append((f'FBQ-015_{sp}_{side}_all',len(o)))
for m in man: print(*m)
