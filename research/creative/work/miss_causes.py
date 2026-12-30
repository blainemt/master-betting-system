import sys; sys.path.insert(0,'research/creative/work')
from common import *
P=pd.read_parquet('research/creative/work/placed_distinct.parquet')
B=P[(P.price>=0.85)&(P.price<=0.95)&(P.sport=='nba')&P.mtype.str.startswith('prop')].copy()
B['mins']=pd.to_numeric(B.act_min, errors='coerce')
B['dnp_']=B.act_dnp.fillna(False).astype(bool) | (B.mins==0)
B['lowmin']=B.mins<15
B['blow']=B.blowout20.fillna(False).astype(bool) | (pd.to_numeric(B.game_margin,errors='coerce').abs()>=20)
def cause(r):
    if r.win: return 'hit'
    if r.dnp_: return 'dnp'
    if r.lowmin: return 'low_minutes(<15)'
    if r.blow: return 'blowout(margin>=20)'
    return 'normal_variance'
B['cause']=B.apply(cause,axis=1)
B['role']=np.where(B.base_l5_min.isna(),'unknown',np.where(B.base_l5_min>=28,'secure_starter(L5>=28)',np.where(B.base_l5_min>=20,'rotation(20-28)','low_role(<20)')))
B['shape']=np.where(B.side=='yes','YES','NO')
print('NBA placed props 0.85-0.95, distinct legs, miss causes by side')
t=B.groupby(['shape','cause']).size().unstack(fill_value=0)
t['total']=t.sum(axis=1)
print(t.to_string())
miss=B[~B.win]
print('\nshare of misses by cause:')
print((miss.groupby(['shape','cause']).size()/miss.groupby('shape').size()).unstack().round(3).to_string())
print('\nmiss rate by side x role:')
print(B.groupby(['shape','role']).agg(n=('win','size'),hit=('win','mean'),price=('price','mean'),lowmin_or_dnp=('lowmin','mean')).round(3).to_string())
print('\nby market x side: share of legs that ended DNP or <15 min, and hit rate among those vs others')
for (mt,sh),d in B.groupby(['mtype','shape']):
    lm=d[d.lowmin|d.dnp_]; ok=d[~(d.lowmin|d.dnp_)]
    if len(d)<20: continue
    print(f"{mt:9} {sh:3} n={len(d):4d} hit={d.win.mean():.3f} | DNP/<15min legs={len(lm):3d} ({len(lm)/len(d):.1%}) hit={lm.win.mean() if len(lm) else float('nan'):.3f} | others hit={ok.win.mean():.3f}")
# PROT
print('\nPROT vs non-PROT by side (NBA props 0.85-0.95)')
print(B.groupby(['prot','shape']).agg(n=('win','size'),hit=('win','mean'),price=('price','mean')).round(3).to_string())
# ladder universe: YES_low vs NO_high miss causes
S=load()
L=S[(S.league=='nba')&S.mtype.str.startswith('prop')&(S.price>=0.85)&(S.price<=0.95)].copy()
L['mins']=pd.to_numeric(L.minutes, errors='coerce').fillna(0)
L['shape2']=np.select([(L.side=='yes')&(L.k<L.k_main),(L.side=='no')&(L.k>L.k_main)],['YES_low','NO_high'],'other')
L=L[L.shape2!='other']
L['lowmin']=L.mins<15
def cause2(r):
    if r.win: return 'hit'
    if r.mins==0: return 'dnp'
    if r.lowmin: return 'low_minutes(<15)'
    return 'played_15+_variance'
L['cause']=L.apply(cause2,axis=1)
print('\nKalshi ladder universe NBA props 0.85-0.95:')
t=L.groupby(['shape2','cause']).size().unstack(fill_value=0); t['total']=t.sum(axis=1); print(t.to_string())
miss=L[~L.win]
print((miss.groupby(['shape2','cause']).size()/miss.groupby('shape2').size()).unstack().round(3).to_string())
print('\noutcome when player played <15 min or DNP:')
lm=L[L.lowmin]
print(lm.groupby('shape2').agg(n=('win','size'),hit=('win','mean'),price=('price','mean')).round(3).to_string())
print('outcome when player played 15+ min:')
print(L[~L.lowmin].groupby('shape2').agg(n=('win','size'),hit=('win','mean'),price=('price','mean')).round(3).to_string())
# role split in ladder universe
L['role']=np.where(L.min_l5.isna(),'unknown',np.where(L.min_l5>=28,'secure(L5>=28)',np.where(L.min_l5>=20,'rotation(20-28)','low_role(<20)')))
print('\nladder universe by role:')
print(L.groupby(['role','shape2']).agg(n=('win','size'),hit=('win','mean'),price=('price','mean'),gap=('win',lambda s: np.nan)).round(3).to_string())
for (ro,sh),d in L.groupby(['role','shape2']):
    st=cluster_stats(d); print(ro, sh, fmt(st))
L.to_parquet('research/creative/work/ladder_nba_props_band.parquet')
