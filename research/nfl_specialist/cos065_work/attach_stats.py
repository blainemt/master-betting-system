import pandas as pd, numpy as np, re
D=pd.read_pickle("/tmp/cos065_combo3.pkl"); D["dt"]=pd.to_datetime(D.date,format="%y%b%d",errors="coerce")
G=pd.read_csv('data/raw/nfl_games.csv'); G=G[G.season==2026].copy(); G['gd']=pd.to_datetime(G.gameday)
ALIAS={'LAR':'LA','JAC':'JAX','WSH':'WAS'}
def game(r):
    c=G[(G['gd']-r['dt']).abs()<=pd.Timedelta(days=1)]
    gm=r.game or ''
    for g in c.itertuples():
        a=g.away_team; h=g.home_team
        for aa in {a, {'LA':'LAR','JAX':'JAC'}.get(a,a)}:
            for hh in {h, {'LA':'LAR','JAX':'JAC'}.get(h,h)}:
                if gm in (aa+hh, hh+aa): return pd.Series(dict(game_id=g.game_id,week=g.week,home=h,away=a,hs=g.home_score,as_=g.away_score,spread_line=g.spread_line,total_line=g.total_line,roof=g.roof,wind=g.wind))
    return pd.Series(dict(game_id=None))
D=pd.concat([D,D.apply(game,axis=1)],axis=1)
print('game matched',D.game_id.notna().sum(),len(D)); print(D[D.game_id.isna()][['ticker','game','dt']].head(10))
cols=['player_id','season','week','season_type','game_id','team','opponent_team','position','receptions','targets','receiving_yards','receiving_tds','carries','rushing_yards','rushing_tds','attempts','passing_yards','passing_tds','receiving_air_yards']
S=pd.read_csv('data/raw/nfl_week_2026.csv',usecols=cols,low_memory=False); S=S[S.season_type=='REG']
D=D.merge(S.drop(columns=['season','season_type','week']).rename(columns={'player_id':'gsis'}),on=['gsis','game_id'],how='left',indicator=True)
prop=D.gsis.notna()
print('weekly stat row found',(D[prop]._merge=='both').sum(),'of mapped',prop.sum())
# players in game? check snaps
D.to_pickle('/tmp/cos065_combo4.pkl')
print(D[prop & (D._merge!='both')][['ticker','pname','game_id','outcome','expiration_value']].head(30).to_string())
