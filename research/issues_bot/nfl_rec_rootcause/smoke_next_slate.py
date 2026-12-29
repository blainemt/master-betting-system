"""Read-only smoke test of the live NFL v2 feature path after the input refresh.
Builds features exactly like models/v2/nfl/predict_daily.py (core.build -> enrich -> nfl_opportunity)
for every WR/TE/RB/QB who played in the latest week, against their team's next scheduled game,
then scores the frozen p0 artifacts. Writes nothing outside this folder."""
import sys, pickle, json
from pathlib import Path
import numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).parent
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'models/v2/market')); sys.path.insert(0,str(ROOT/'models/v2/nfl'))
from core import build, MARKETS
from p0 import nfl_opportunity
from v3_features import enrich
from v4_data import load_current
from models.lab.projection import apply as signal_mean
d,g=load_current()
date=sys.argv[1] if len(sys.argv)>1 else min(g.loc[g.gameday>'2026-12-08','gameday'])
games=g[g.gameday==date]
d=d[d.date<date]
last=d[d.season==2026]; last=last[last.week==last.week.max()]
fut=[]
for gm in games.itertuples():
    for team in (gm.home_team,gm.away_team):
        for r in last[last.team==team].drop_duplicates('player_id').itertuples():
            fut.append(dict(player_id=r.player_id,player_display_name=r.player_display_name,position=r.position,team=team,season=gm.season,week=gm.week,game_id=gm.game_id,date=date,future=True))
frame=build(d,g,future=fut,future_only=True); frame=frame[frame.date==date]
frame=nfl_opportunity(enrich(frame,d,g),d)
out=[]
stat={'player_receptions':'receptions','player_reception_yds':'receiving_yards','player_rush_yds':'rushing_yards','player_pass_yds':'passing_yards'}
for mk,st in stat.items():
    M=pickle.load(open(ROOT/'models/v2/nfl/artifacts/p0'/f'{mk}.pkl','rb'))
    f=frame[frame.market==mk]
    if f.empty: continue
    mu=signal_mean(M,f[M.cols],'nfl',mk,date)
    for (i,r),m in zip(f.iterrows(),mu):
        h=d[(d.player_id==r.player_id)&(d.season==2026)]
        out.append(dict(market=mk,player=r.player_display_name,team=r.team,mu=float(m),szn=float(h[st].mean()) if len(h) else np.nan,snap3=r.snap3,snap8=r.snap8,pbp=r.pbp_available))
O=pd.DataFrame(out); O['ratio']=O.mu/O.szn
O.to_csv(HERE/f'smoke_{date}.csv',index=False)
print('slate',date,'games',len(games),'rows',len(O))
print(O[O.szn>0].groupby('market').agg(n=('mu','size'),median_ratio=('ratio','median'),snap3_zero=('snap3',lambda x:(x==0).mean()),pbp=('pbp','mean')).round(3).to_string())
print(O[O.player.isin(['CeeDee Lamb','Ja\'Marr Chase','Amon-Ra St. Brown','Puka Nacua','Zay Flowers','George Kittle'])].round(2).to_string(index=False))
