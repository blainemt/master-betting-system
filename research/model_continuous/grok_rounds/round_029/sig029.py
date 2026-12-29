#!/usr/bin/env python3
"""Round 029 game-level pregame blowup signals (recent GF/GA, goalie-vs-offense mismatch). Read-only inputs. Paper only."""
import sys, sqlite3, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; MB=Path('/workspace/master-betting')
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S28
GF=S28.GF.copy(); P=S28.P; r26=S28.r26; src=S28.src
c=sqlite3.connect(f'file:{MB}/data/game_lines.db?mode=ro',uri=True)
ev=pd.read_sql("select e.event_key,e.game_date,e.home,e.away,e.source_event_id gid,r.home_score hs,r.away_score as_ from game_events e join game_results r using(event_key) where e.sport='NHL'",c).dropna(subset=['hs'])
ev['gd']=pd.to_datetime(ev.game_date)
TH=pd.concat([ev.assign(team=ev.home,gf=ev.hs,ga=ev.as_),ev.assign(team=ev.away,gf=ev.as_,ga=ev.hs)])[['gd','team','gf','ga','gid']].sort_values('gd')
# goalie g1 per team per capture (latest within 3 days before tip), and per-goalie prior GA when he was g1 on a game date
g1=src[(src.grp=='g')&(src.pos=='g1')][['team','cap','pn']].drop_duplicates(['team','cap']).sort_values('cap')
g1['day']=pd.to_datetime(g1.cap.dt.tz_convert('America/New_York').dt.date)
def team_hist(tm,gd):
    return TH[(TH.team==tm)&(TH.gd<gd)]
def goalie_of(tm,tip):
    s=g1[(g1.team==tm)&(g1.cap<tip)&(g1.cap>=tip-pd.Timedelta('3D'))]; return s.pn.iloc[-1] if len(s) else None
# map: for each team game (prior), the g1 captured on that game date (earliest capture that day) -> who 'was' g1
g1d=g1.sort_values('cap').drop_duplicates(['team','day'])[['team','day','pn']].rename(columns={'day':'gd','pn':'g1'})
THg=TH.merge(g1d,on=['team','gd'],how='left')
rows=[]
for r in GF.itertuples():
    gd=r.gd; d=dict(gid=r.gid)
    for side,tm,op in (('h',r.home,r.away),('a',r.away,r.home)):
        h=team_hist(tm,gd); o=team_hist(op,gd)
        d[side+'n']=len(h)
        d[side+'gf5']=h.gf.tail(5).mean() if len(h)>=5 else np.nan; d[side+'ga5']=h.ga.tail(5).mean() if len(h)>=5 else np.nan
        d[side+'gfS']=h.gf.mean() if len(h)>=5 else np.nan; d[side+'gaS']=h.ga.mean() if len(h)>=5 else np.nan
        gname=goalie_of(tm,r.tipT); hg=THg[(THg.team==tm)&(THg.gd<gd)&(THg.g1==gname)] if gname else THg.iloc[0:0]
        d[side+'gq']=hg.ga.mean() if len(hg)>=3 else (h.ga.mean() if len(h)>=5 else np.nan)   # goalie GA proxy (higher = weaker)
        d[side+'off10']=o.gf.tail(10).mean() if len(o)>=5 else np.nan   # opponent offense facing this goalie
    rows.append(d)
X=pd.DataFrame(rows); GF=GF.merge(X,on='gid')
# BX: recent-5 expected goals proxy = (home gf5 + away ga5)/2 + (away gf5 + home ga5)/2
GF['BX']=(GF.hgf5+GF.aga5)/2+(GF.agf5+GF.hga5)/2
GF['BXS']=(GF.hgfS+GF.agaS)/2+(GF.agfS+GF.hgaS)/2
# MM: worst side mismatch = max over the two goalies of (goalie GA proxy + opposing offense GF10)
GF['MM']=np.fmax(GF.hgq+GF.hoff10,GF.agq+GF.aoff10)
GF['blow']=(GF.goals>=9).astype(float).where(GF.goals.notna())
for s in ['BX','MM']:
    q=GF[s].quantile(2/3); GF[s+'_top']=np.where(GF[s].isna(),np.nan,(GF[s]>=q).astype(float))
