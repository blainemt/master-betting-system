import numpy as np, pandas as pd, duckdb, json, glob, re, unicodedata
ROOT='/workspace/master-betting'
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s)
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',
    columns=['gid','date','season','start_dt','pid','team','opp','pos','home','y_goals','y_points','y_sog','cur_toi','cur_pp_toi','pp_share','pp_share_prior','toi_prior','sog_rate60_prior','point_rate60_prior','pp_unit_prior','close_p_ml'])
# season summaries
sk=fs[fs['pos']!='G'].copy()
ss=sk.groupby(['season','pid']).agg(gp=('gid','nunique'),pts=('y_points','sum'),sog=('y_sog','sum'),toi=('cur_toi','sum')).reset_index()
ss['ppg']=ss['pts']/ss['gp']; ss['spg']=ss['sog']/ss['gp']
seasons=['2023-24','2024-25','2025-26','2026-27']
prev={'2024-25':'2023-24','2025-26':'2024-25','2026-27':'2025-26'}
rate_prev={}
for s,p in prev.items():
    x=ss[(ss['season']==p)&(ss['gp']>=20)].set_index('pid')
    rate_prev[s]=x['ppg'].to_dict()
# 2023-24 expanding prior
exp={}
s23=sk[sk['season']=='2023-24'].sort_values(['pid','date','gid'])
s23['cum_gp']=s23.groupby('pid').cumcount()
s23['cum_pts']=s23.groupby('pid')['y_points'].cumsum().shift(1)
s23['cum_sog']=s23.groupby('pid')['y_sog'].cumsum().shift(1)
s23['eq']=s23['y_points'].shift(0) if False else 0
# proper prior cumulative
s23['prev_pts']=s23.groupby('pid')['y_points'].cumsum()-s23['y_points']
s23['prev_sog']=s23.groupby('pid')['y_sog'].cumsum()-s23['y_sog']
s23['ppg_exp']=np.where(s23['cum_gp']>=5, s23['prev_pts']/s23['cum_gp'], np.nan)
exp=dict(zip(s23['gid']+'|'+s23['pid'], s23['ppg_exp']))
# map player game prior rate
fs['prior_ppg']=np.nan
for s in seasons:
    mask=fs['season']==s
    if s=='2023-24':
        fs.loc[mask,'prior_ppg']=(fs.loc[mask,'gid']+'|'+fs.loc[mask,'pid']).map(exp)
    else:
        fs.loc[mask,'prior_ppg']=fs.loc[mask,'pid'].map(rate_prev[s])
# rank within gid/team
fs['star_top3F']=0; fs['star_top6F']=0; fs['star_top1D']=0; fs['star_top2D']=0
for (gid,team),idx in fs.groupby(['gid','team']).groups.items():
    x=fs.loc[idx]
    f=x[x['pos']=='F'].sort_values('prior_ppg',ascending=False)
    d=x[x['pos']=='D'].sort_values('prior_ppg',ascending=False)
    for k in range(min(3,len(f))):
        if pd.notna(f['prior_ppg'].iloc[k]): fs.loc[f.index[k],'star_top3F']=1
    for k in range(min(6,len(f))):
        if pd.notna(f['prior_ppg'].iloc[k]): fs.loc[f.index[k],'star_top6F']=1
    for k in range(min(1,len(d))):
        if pd.notna(d['prior_ppg'].iloc[k]): fs.loc[d.index[k],'star_top1D']=1
    for k in range(min(2,len(d))):
        if pd.notna(d['prior_ppg'].iloc[k]): fs.loc[d.index[k],'star_top2D']=1
fs['star']=((fs['star_top3F']==1)|(fs['star_top1D']==1)).astype(int)
fs['core']=((fs['star_top6F']==1)|(fs['star_top2D']==1)).astype(int)
print('star share by season', fs.groupby('season')[['star','core']].mean().round(3).to_string())
print('prior_ppg null by season', fs.groupby('season')['prior_ppg'].apply(lambda x:x.isna().mean()).round(3).to_string())

# contracts features join
cf=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_contracts_features.parquet')
print('cf seasons', cf['season'].value_counts().to_dict(), 'cols', len(cf.columns))
cf=cf.merge(fs[['gid','pid','team','opp','home','pos','star','core','cur_toi','prior_ppg']],on=['gid','pid'],how='left')
cf['no_ask']=1/cf['under_decimal']; cf['no_fair']=1-cf['market_p']
cf['no_hit']=1-cf['y']
cf['band_boost']=(cf['no_ask']>=0.85)&(cf['no_ask']<=0.98)
cf['band_hl']=(cf['no_ask']>=0.35)&(cf['no_ask']<=0.70)
# favorite from team close_p_ml
fs_g=fs[fs['home']==1].drop_duplicates('gid')[['gid','team','close_p_ml']].rename(columns={'team':'home_team'})
fs_ga=fs[fs['home']==0].drop_duplicates('gid')[['gid','team','close_p_ml']].rename(columns={'team':'away_team','close_p_ml':'away_p'})
g=fs_g.merge(fs_ga,on='gid')
g['favorite']=np.where(g['close_p_ml']>=g['away_p'],g['home_team'],g['away_team'])
cf=cf.merge(g[['gid','favorite']],on='gid',how='left')
cf['role']=np.where(cf['team']==cf['favorite'],'lead','trail')
print('cf total',len(cf),'join star rate',cf['star'].notna().mean())
print(cf.groupby(['season','stat'])['band_boost'].sum().to_string())
print('band boost by fold/stat/star/core/side:')
print(cf[cf['band_boost']].groupby(['season','stat','star','core','role']).size().to_string())
print('hidden lock counts by fold stat star role:')
print(cf[cf['band_hl']].groupby(['season','stat','star','role']).size().unstack(fill_value=0).to_string())
print('star counts all rows by fold stat role:')
print(cf.groupby(['season','stat','star','role']).size().unstack(fill_value=0).to_string())
print('cf no_ask spread approx for band rows', (1/cf['over_decimal']+1/cf['under_decimal']-1).describe().round(3).to_dict())
