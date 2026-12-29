# Memory-lean per-season PBP aggregation -> player-game & team-game tail features (REG only)
import pandas as pd, numpy as np
USE=['game_id','play_id','season_type','week','posteam','defteam','home_team','away_team','qtr','game_seconds_remaining',
 'score_differential','play_type','yards_gained','pass_attempt','rush_attempt','complete_pass','sack','receiver_player_id',
 'receiving_yards','rusher_player_id','rushing_yards','passer_player_id','air_yards','touchdown','td_player_id','pass_touchdown','rush_touchdown','two_point_attempt']
for yr in [2023,2024,2025,2026]:
    parts=[]
    for ch in pd.read_csv(f'/workspace/nfl_cos050_051/raw/play_by_play_{yr}.csv.gz',usecols=USE,chunksize=20000,low_memory=False):
        parts.append(ch[ch.season_type=='REG'])
    P=pd.concat(parts,ignore_index=True); del parts
    P=P[(P.two_point_attempt.fillna(0)==0)]
    # posteam score diff at snap: score_differential is posteam - defteam
    P['gb_q4']=(P.qtr>=4)
    rec=P[(P.pass_attempt==1)&P.receiver_player_id.notna()].copy()
    comp=rec[rec.complete_pass==1]
    g=rec.groupby(['game_id','receiver_player_id'])
    R=pd.DataFrame({'tgt':g.size(),'air_sum':g.air_yards.sum(),'deep_tgt':g.air_yards.apply(lambda s:(s>=15).sum()),
                    'tgt_q4_trail14':g.apply(lambda x:((x.gb_q4)&(x.score_differential<=-14)).sum()),
                    'tgt_q4_lead17':g.apply(lambda x:((x.gb_q4)&(x.score_differential>=17)).sum())})
    gc=comp.groupby(['game_id','receiver_player_id'])
    R['max_rec']=gc.receiving_yards.max(); R['rec25']=gc.receiving_yards.apply(lambda s:(s>=25).sum()); R['rec40']=gc.receiving_yards.apply(lambda s:(s>=40).sum())
    R['recyds_q4_trail14']=gc.apply(lambda x:x.receiving_yards[(x.gb_q4)&(x.score_differential<=-14)].sum())
    R=R.reset_index().rename(columns={'receiver_player_id':'player_id'}); R['season']=yr
    R.to_pickle(f'/tmp/cos065_pbp_rec_{yr}.pkl')
    ru=P[(P.rush_attempt==1)&P.rusher_player_id.notna()].copy()
    g=ru.groupby(['game_id','rusher_player_id'])
    U=pd.DataFrame({'att':g.size(),'max_rush':g.rushing_yards.max(),'run20':g.rushing_yards.apply(lambda s:(s>=20).sum()),
                    'rushyds_q4_trail14':g.apply(lambda x:x.rushing_yards[(x.gb_q4)&(x.score_differential<=-14)].sum()),
                    'att_q4_trail14':g.apply(lambda x:((x.gb_q4)&(x.score_differential<=-14)).sum()),
                    'att_q4_lead17':g.apply(lambda x:((x.gb_q4)&(x.score_differential>=17)).sum())}).reset_index().rename(columns={'rusher_player_id':'player_id'})
    U['season']=yr; U.to_pickle(f'/tmp/cos065_pbp_rush_{yr}.pkl')
    # team-game: QB dropbacks/attempts by quarter & score state
    pa=P[(P.pass_attempt==1)&(P.sack.fillna(0)==0)]
    T=pa.groupby(['game_id','posteam']).agg(team_att=('play_id','size')).reset_index()
    T['team_att_q4_lead17']=pa[(pa.gb_q4)&(pa.score_differential>=17)].groupby(['game_id','posteam']).size().reindex(pd.MultiIndex.from_frame(T[['game_id','posteam']])).fillna(0).values
    # lead at start of Q4
    q4=P[P.qtr==4].sort_values(['game_id','play_id']).groupby(['game_id','posteam']).score_differential.first()
    # max lead by posteam in Q4
    mx=P[P.qtr>=4].groupby(['game_id','posteam']).score_differential.max().rename('max_lead_q4')
    mn=P[P.qtr>=4].groupby(['game_id','posteam']).score_differential.min().rename('min_lead_q4')
    T=T.merge(mx.reset_index(),how='left').merge(mn.reset_index(),how='left')
    T['season']=yr; T.to_pickle(f'/tmp/cos065_pbp_team_{yr}.pkl')
    td=P[(P.touchdown==1)&P.td_player_id.notna()].groupby(['game_id','td_player_id']).size().rename('tds').reset_index().rename(columns={'td_player_id':'player_id'})
    td.to_pickle(f'/tmp/cos065_pbp_td_{yr}.pkl')
    print(yr,len(P),len(R),len(U),len(T),len(td),flush=True)
