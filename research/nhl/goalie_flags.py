"""Pregame goalie/rest flags per (team, game). All 'prior' quantities use games strictly before the game date.
Starter identity = NHL stats gamesStarted==1 (retrospective; see spec for the confirmation caveat)."""
import json,numpy as np,pandas as pd
from pathlib import Path
C=Path(__file__).parent/'goalie_features_cache'
SEASONS=('20242025','20252026','20262027')
K_SHOTS=900   # shrink: regress sv% toward league with 900 pseudo-shots (~30 starts)
def load():
    rows=[r for s in SEASONS for r in json.load(open(C/f'goalie_games_{s}.json'))]
    g=pd.DataFrame(rows)[['gameId','gameDate','playerId','goalieFullName','teamAbbrev','opponentTeamAbbrev','homeRoad','gamesStarted','shotsAgainst','saves','goalsAgainst','timeOnIce']]
    g['date']=pd.to_datetime(g.gameDate);return g.sort_values(['date','gameId','playerId']).reset_index(drop=True)
def team_flags(g=None):
    g=load() if g is None else g
    st=g[g.gamesStarted==1].copy()
    # coverage: exactly one starter per team-game
    cnt=st.groupby(['gameId','teamAbbrev']).size()
    st=st[st.set_index(['gameId','teamAbbrev']).index.map(cnt).values==1].copy()
    # league sv% to date (prior dates only)
    day=g.groupby('date')[['saves','shotsAgainst']].sum().sort_index()
    lg=(day.saves.cumsum().shift(1)/day.shotsAgainst.cumsum().shift(1)).fillna(.900)
    out=[]
    gh={}   # goalie -> list of (date,saves,shots)
    th={}   # team -> list of (date, starter id)
    tdates={}
    for d,b in g.groupby('date',sort=True):
        for _,r in st[st.date==d].iterrows():
            pid,tm=r.playerId,r.teamAbbrev;h=gh.get(pid,[]);hist_t=th.get(tm,[])
            sv=sum(x[1] for x in h);sh=sum(x[2] for x in h);L=lg.get(d,.900)
            rs=(sv+K_SHOTS*L)/(sh+K_SHOTS)
            last10=[x[1] for x in hist_t[-10:]]
            top=max(set(last10),key=last10.count) if last10 else None
            seas=[x for x in hist_t if (d-x[0]).days<200]
            share=(sum(x[1]==pid for x in seas[-82:])/len(seas[-82:])) if seas else np.nan
            glast=max([x[0] for x in h],default=None);tlast=tdates.get(tm,[None])[-1]
            out.append(dict(gameId=r.gameId,date=d,team=tm,opp=r.opponentTeamAbbrev,starter=pid,starter_name=r.goalieFullName,
              g_sv_reg=rs,g_q=rs-L,g_shots_prior=sh,g_gsaa_prior=sv-L*sh,
              backup=float(top is not None and top!=pid),start_share=share,
              g_rest=(d-glast).days if glast is not None else 30,g_b2b=float(glast is not None and (d-glast).days==1),
              team_b2b=float(tlast is not None and (d-tlast).days==1)))
        for _,r in b.iterrows():gh.setdefault(r.playerId,[]).append((d,r.saves,r.shotsAgainst))
        for _,r in st[st.date==d].iterrows():th.setdefault(r.teamAbbrev,[]).append((d,r.playerId))
        for tm in b.teamAbbrev.unique():tdates.setdefault(tm,[]).append(d)
    f=pd.DataFrame(out)
    o=f[['gameId','team','starter','g_q','g_sv_reg','backup','start_share','g_rest','g_b2b','team_b2b']].rename(columns=lambda c:c if c in('gameId',) else 'opp_'+c)
    o=o.rename(columns={'opp_team':'opp'})
    return f.merge(o,on=['gameId','opp'],how='left'),g
if __name__=='__main__':
    f,g=team_flags();f.to_pickle(C/'team_goalie_flags.pkl')
    games=g.groupby(g.gameId.astype(str).str[:4]).gameId.nunique()
    cov=f.groupby(f.gameId.astype(str).str[:4]).agg(team_games=('gameId','size'),games=('gameId','nunique'),backup=('backup','mean'),g_b2b=('g_b2b','mean'),team_b2b=('team_b2b','mean'))
    cov['games_in_api']=games;cov['starter_known_rate']=cov.team_games/(2*cov.games_in_api);print(cov.round(4).to_string())
    b=f[f.team_b2b==1];print('team B2B: backup start rate',round(b.backup.mean(),3),'n',len(b),'| non-B2B backup rate',round(f[f.team_b2b==0].backup.mean(),3))
