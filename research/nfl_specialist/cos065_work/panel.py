import pandas as pd, numpy as np, re, unicodedata
cols=['player_id','player_display_name','position','season','week','season_type','game_id','team','opponent_team','receptions','targets','receiving_yards','receiving_tds','carries','rushing_yards','rushing_tds','attempts','passing_yards','passing_tds','receiving_air_yards']
W=[]
for yr in [2023,2024,2025,2026]:
    s=pd.read_csv(f'data/raw/nfl_week_{yr}.csv',usecols=cols,low_memory=False); W.append(s[s.season_type=='REG'])
W=pd.concat(W,ignore_index=True)
R=[]
for yr in [2023,2024,2025,2026]:
    s=pd.read_csv(f'data/raw/nfl_v2/snap_counts_{yr}.csv'); R.append(s[s.game_type=='REG'])
R=pd.concat(R,ignore_index=True)
PL=pd.read_csv('/workspace/nfl_cos050_051/raw/players.csv',usecols=['gsis_id','pfr_id'],low_memory=False).dropna(subset=['pfr_id'])
R=R.merge(PL,left_on='pfr_player_id',right_on='pfr_id',how='left').dropna(subset=['gsis_id']).drop_duplicates(['game_id','gsis_id'])
S=R[['game_id','gsis_id','season','week','team','opponent','position','offense_snaps','offense_pct']].rename(columns={'gsis_id':'player_id','opponent':'opponent_team'})
P=S.merge(W.drop(columns=['season','week','team','opponent_team','position']),on=['game_id','player_id'],how='outer',indicator=True)
print(P._merge.value_counts().to_dict())
stat=['receptions','targets','receiving_yards','receiving_tds','carries','rushing_yards','rushing_tds','attempts','passing_yards','passing_tds','receiving_air_yards']
for c in stat: P[c]=P[c].fillna(0)
P['season']=P.season.fillna(P.game_id.str[:4].astype(int)).astype(int)
P['week']=P.week.fillna(P.game_id.str[5:7].astype(int)).astype(int)
rec=pd.concat([pd.read_pickle(f'/tmp/cos065_pbp_rec_{y}.pkl') for y in [2023,2024,2025,2026]]).drop(columns='season')
ru=pd.concat([pd.read_pickle(f'/tmp/cos065_pbp_rush_{y}.pkl') for y in [2023,2024,2025,2026]]).drop(columns='season')
td=pd.concat([pd.read_pickle(f'/tmp/cos065_pbp_td_{y}.pkl') for y in [2023,2024,2025,2026]])
P=P.merge(rec,on=['game_id','player_id'],how='left').merge(ru,on=['game_id','player_id'],how='left').merge(td,on=['game_id','player_id'],how='left')
for c in ['tgt','max_rec','rec25','rec40','deep_tgt','air_sum','att','max_rush','run20','tds','tgt_q4_trail14','rushyds_q4_trail14','recyds_q4_trail14','att_q4_trail14']:
    P[c]=P[c].fillna(0)
tc=P.groupby(['game_id','team']).carries.sum().rename('team_carries').reset_index()
P=P.merge(tc,on=['game_id','team'],how='left')
P['carry_share']=P.carries/P.team_carries.replace(0,np.nan)
TT=pd.concat([pd.read_pickle(f'/tmp/cos065_pbp_team_{y}.pkl') for y in [2023,2024,2025,2026]]).drop(columns='season').rename(columns={'posteam':'team'})
P=P.merge(TT,on=['game_id','team'],how='left')
Gm=pd.read_csv('data/raw/nfl_games.csv',usecols=['game_id','spread_line','total_line','roof','wind','home_team','away_team','home_score','away_score'])
P=P.merge(Gm,on='game_id',how='left')
P['team_spread']=np.where(P.team==P.home_team,P.spread_line,-P.spread_line)
P['margin']=np.where(P.team==P.home_team,P.home_score-P.away_score,P.away_score-P.home_score)
P=P.sort_values(['player_id','season','week'])
P.to_pickle('/tmp/cos065_panel.pkl')
print(len(P)); print(P.groupby('season').size().to_dict())
print(P.position.value_counts().head(12).to_dict())
