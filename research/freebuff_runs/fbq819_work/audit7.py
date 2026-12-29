import numpy as np, pandas as pd
ROOT='/workspace/master-betting'
cols=['gid','date','season','team','opp','home','y_goals','pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against','pull_secs','en_gf','en_ga','comeback','pdo10','sh10','team_gf10','team_ga10','team_sog_f10','team_sog_a10','opp_team_gf10','opp_team_ga10','opp_team_sog_f10','opp_team_sog_a10','block_rate','hits','fo_pct','bottom_share','miss_toi_F','miss_toi_D','rest','b2b','three_in_four','travel_km','backup','goalie_b2b','g_workload','close_p_ml','close_tot']
cols=[c for c in cols if c]
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',columns=[c for c in cols if c in pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',columns=None).columns] if False else list(dict.fromkeys(cols)))
tg=fs.groupby(['gid','team']).agg(goals=('y_goals','sum'),date=('date','first'),season=('season','first'),home=('home','first')).reset_index()
team=fs.drop_duplicates(['gid','team']).copy()
print('team rows',len(team))
print('null share by season for selected cols:')
sel=['pens_drawn','opp_pens_drawn','ppg_for','ppg_against','pull_secs','en_gf','comeback','pdo10','team_gf10','team_sog_f10','block_rate','fo_pct','close_p_ml','close_tot']
print(team.groupby('season')[sel].apply(lambda x: x.isna().mean()).round(2).to_string())
print('value examples 2025-26 first game')
print(team[(team['season']=='2025-26')&(team['gid']=='2025020001')][['team','pens_drawn','opp_pens_drawn','ppg_for','ppg_against','pull_secs','en_gf','comeback','pdo10','team_gf10','team_sog_f10','close_p_ml','close_tot']].to_string())
# reconstruct rolling 10-game mean goals per team from prior games
team=team.sort_values(['team','date','gid'])
team['goals']=tg.set_index(['gid','team']).reindex(pd.MultiIndex.from_frame(team[['gid','team']])).values.flatten()
# simpler merge
team=team.drop(columns=['goals']).merge(tg[['gid','team','goals']],on=['gid','team'],how='left')
team['prior10_goals_mean']=team.groupby('team')['goals'].transform(lambda s: s.shift(1).rolling(10,min_periods=5).mean())
team['prior10_goals_sum']=team.groupby('team')['goals'].transform(lambda s: s.shift(1).rolling(10,min_periods=5).sum())
for c in ['team_gf10','team_ga10','team_sog_f10']:
    x=team[[c,'prior10_goals_mean','prior10_goals_sum']].dropna()
    print(c,'corr mean',x[c].corr(x['prior10_goals_mean']).round(3),'corr sum',x[c].corr(x['prior10_goals_sum']).round(3), 'corr current goals', team[c].corr(team['goals']).round(3))
print('team_gf10 quantiles',team['team_gf10'].describe().round(2).to_dict())
# check en_gf current game relation to score margin
team['margin']=team['goals']-team['opp'].map(team.groupby('team')['goals'].mean()) if False else np.nan
# check whether pull_secs relates to current game? distribution
print('pull_secs describe',team['pull_secs'].describe().round(1).to_dict())
print('en_gf',team['en_gf'].value_counts().head().to_dict())
# check player prior columns strictly prior by comparing to previous season player mean
pl=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',columns=['gid','season','pid','toi_prior','pp_share_prior','sog_rate60_prior','point_rate60_prior','y_points','y_sog'])
print('player prior feature null by season')
print(pl.groupby('season')[['toi_prior','pp_share_prior','sog_rate60_prior','point_rate60_prior']].apply(lambda x:x.isna().mean()).round(3).to_string())
# check 2025-26 first game player point_rate60_prior vs 2024-25 player average points/60
ss=pl[pl['season']=='2024-25'].groupby('pid').agg(pts=('y_points','sum'),gp=('gid','nunique'))
# use cur_toi not loaded; skip
