import sys; sys.path.insert(0,'research/creative/work')
from common import *
L=pd.read_parquet('research/creative/work/ladder_nba_props_band.parquet')
L=L.drop_duplicates(['ticker','side']).copy()
L['mins']=pd.to_numeric(L.minutes, errors='coerce').fillna(0)
L['collapse']=L.mins<15
# fragility features (pregame)
L['role_risk']=np.where(L.min_l5.isna(), 0.1, np.clip((28-L.min_l5)/28, 0, 1))
L['vol_risk']=np.clip(L.min_sd.fillna(L.min_sd.median())/12, 0, 1)
L['bench_risk']=1-L.start_rate.fillna(0.5)
L['missed_risk']=(L.team_games_since.fillna(0)>=2).astype(float)
# blowout risk: pregame spread magnitude not stored; use nothing
L['yes_low']=(L.shape2=='YES_low').astype(float)
# empirical collapse probability by role
print('collapse rate (<15 min or DNP) by role, per player-game:')
pg=L.drop_duplicates(['event_id','pn'])
pg=pg.assign(role=np.where(pg.min_l5.isna(),'unknown',np.where(pg.min_l5>=28,'secure',np.where(pg.min_l5>=20,'rotation','low_role'))))
print(pg.groupby('role').agg(n=('collapse','size'), collapse=('collapse','mean'), missed2=('missed_risk','mean')).round(3).to_string())
print('collapse rate by start_rate bin:')
pg['sr']=pd.cut(pg.start_rate,[-0.01,0.2,0.8,1.01])
print(pg.groupby('sr', observed=True).agg(n=('collapse','size'), collapse=('collapse','mean')).round(3).to_string())
print('collapse by missed games before:')
print(pg.groupby(pg.team_games_since.clip(upper=3)).agg(n=('collapse','size'), collapse=('collapse','mean')).round(3).to_string())
# simple fragility score
L['fragility']=0.5*L.role_risk+0.2*L.vol_risk+0.2*L.bench_risk+0.1*L.missed_risk
# exposure: YES-low suffers from collapse, NO-high benefits
L['frag_exposure']=np.where(L.shape2=='YES_low', L.fragility, -L.fragility)
L['fb']=pd.qcut(L.fragility, 3, labels=['low_frag','mid_frag','high_frag'], duplicates='drop')
print('\nband 0.85-0.95 by fragility tercile x shape:')
for (sh,fb),d in L.groupby(['shape2','fb'], observed=True):
    print(sh, fb, fmt(cluster_stats(d)))
# ranking test: within each slate, among candidates in band, compare selection rules, one leg per player-market group max
print('\nSelection rules on NBA prop candidates (0.85-0.95), top-K per slate by rule:')
L['score_price']=L.price
L['score_lowfrag']=-L.frag_exposure
L['score_combo']= (L.price-0.85)/0.10 - 1.0*L.frag_exposure
L['model_edge']=np.nan
rows=[]
for K in [3,5,10]:
  for rule in ['score_price','score_lowfrag','score_combo']:
    picks=[]
    for slate,d in L.groupby('slate'):
        d=d.sort_values(rule, ascending=False)
        # one per player
        d=d.drop_duplicates(['event_id','pn'])
        picks.append(d.head(K))
    Pk=pd.concat(picks)
    st=cluster_stats(Pk)
    print(f'K={K:2d} {rule:14}', fmt(st), 'YES_low share', round((Pk.shape2=="YES_low").mean(),2))
# also compare all YES_low low-frag vs high-frag already printed
L.to_parquet('research/creative/work/fragility_nba.parquet')
