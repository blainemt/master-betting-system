import pandas as pd, numpy as np, os
ROOT='/workspace/master-betting'
OUT=os.path.join(ROOT,'research/freebuff_runs/gh038_work/inputs')
os.makedirs(OUT,exist_ok=True)

fs=pd.read_parquet(os.path.join(ROOT,'research/freebuff_runs/fs_parlay_legs.parquet'),
    columns=['sport','season','date','gid','entity','player_key','market','side','line','alt_dist','ask','fair','hit','actual','price_source'])
x=fs[(fs.alt_dist==0) & (fs.sport.isin(['NBA','NFL','NHL']))].copy()
nb=pd.read_parquet(os.path.join(ROOT,'research/freebuff_runs/fs_nba_base.parquet'),
    columns=['gid','date_et','season','market','player','team','opp','line'])
mmap={'pts':'player_points','reb':'player_rebounds','ast':'player_assists','tpm':'player_threes'}
nb['market_k']=nb.market.map({v:k for k,v in mmap.items()})
nb=nb[['gid','date_et','player','market_k','line','team','opp']].drop_duplicates(['gid','player','market_k','line'])
x['_mkt']=x['market']
x=x.merge(nb, left_on=['gid','entity','_mkt','line'], right_on=['gid','player','market_k','line'], how='left')
x['date_match']=x['date']==x['date_et']
print('NBA team match', x.loc[x.sport=='NBA','team'].notna().mean(), 'date match', x.loc[x.sport=='NBA','date_match'].mean())
x['date']=x['date'].astype(str)
keep=['sport','season','date','gid','entity','player_key','market','side','line','ask','fair','hit','actual','price_source','team','opp']
x=x[keep].copy()
x['side']=x.side.str.upper()
x['hit']=x.hit.astype('int8'); x['ask']=x.ask.astype('float32'); x['fair']=x.fair.astype('float32')
x['line']=x.line.astype('float32'); x['actual']=x.actual.astype('float32')
x.to_parquet(os.path.join(OUT,'legs_main.parquet'),index=False)
print('legs_main',x.shape, x.sport.value_counts().to_dict(), 'team nonnull', x.groupby('sport').team.apply(lambda s:s.notna().mean()).to_dict())

f=pd.read_parquet(os.path.join(ROOT,'research/freebuff_runs/gh036_work/inputs/f3_audit.parquet'))
f=f[f.sport.isin(['NBA','NHL'])].copy()
parts=f.ticker.str.split('-',n=3,expand=True)
f['ticker_series']=parts[0]; f['game_code']=parts[1]; f['player_code']=parts[2]; f['line_tok']=parts[3]
f['team_code']=f.player_code.str[:3]
f['side']=f.side.str.upper(); f['slate_date']=f.slate_date.astype(str)
f['line']=f.line.astype('float32'); f['ask']=f.ask.astype('float32'); f['bid']=f.bid.astype('float32')
f['model_p']=f.model_p.astype('float32'); f['hit']=f.hit.astype('int8')
keepf=['sport','slate_date','gid','ticker','series','player_code','team_code','side','line','bid','ask','model_p','hit','minutes_to_tip','snapshot_ts_utc']
f=f[keepf].copy()
f.to_parquet(os.path.join(OUT,'f3_panel.parquet'),index=False)
print('f3_panel',f.shape,'dates',f.slate_date.nunique(),'dates/sport',f.groupby('sport').slate_date.nunique().to_dict(),'legs/sport',f.sport.value_counts().to_dict())
print(f.head(3).to_string())
