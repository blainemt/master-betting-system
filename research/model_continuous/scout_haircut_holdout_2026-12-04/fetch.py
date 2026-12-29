"""Features only, NO outcomes joined. Read-only (sqlite mode=ro, per event_id via indexes).
NBA events = the 256 MR-31 holdout events; NHL events = master.db NHL events with start < 2026-12-04 12:00 PT.
Pulls: Pinnacle two-sided PROP:player_rebounds (NBA) / PROP:player_points (NHL), scheduled slots only; Kalshi ladder rows for the same markets."""
import sqlite3, pandas as pd, numpy as np, os
R='/workspace/master-betting'; D=os.path.dirname(os.path.abspath(__file__))
nba=sorted(pd.read_pickle(f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04/anchors_F_snapshot.pkl').event_id.unique())
m=sqlite3.connect(f"file:{R}/data/master.db?mode=ro",uri=True,timeout=30)
ev=pd.read_sql("select event_id,league,start_utc,home,away from events where league in ('nba','nhl')",m); ev['start']=pd.to_datetime(ev.start_utc,utc=True)
ev=ev[((ev.league=='nhl')&(ev.start<pd.Timestamp('2026-12-04 20:00',tz='UTC')))|((ev.league=='nba')&ev.event_id.isin(nba))]
ev.to_pickle(f'{D}/events.pkl'); print('events',ev.league.value_counts().to_dict())
c=sqlite3.connect(f"file:{R}/data/snapshots.db?mode=ro",uri=True,timeout=60)
SL="('T-6h','T-2h','T-60m','T-15m','T-3m')"; P=[];L=[];FD=[]
for i,r in enumerate(ev.itertuples()):
    mk='PROP:player_rebounds' if r.league=='nba' else 'PROP:player_points'
    P.append(pd.read_sql(f"select event_id,league,market,player,selection,line,price,fetched_at,slot,source from line_snapshot where league=? and event_id=? and market=? and source in ('Pinnacle','FanDuel','Bovada') and slot in {SL}",c,params=(r.league,r.event_id,mk)))
    L.append(pd.read_sql("select event_id,market,player,threshold,floor_strike,yes_bid,yes_ask,fetched_at,slot from kalshi_ladder_snapshot where event_id=? and market=?",c,params=(r.event_id,mk)))
    if i%40==0: print(i,flush=True)
P=pd.concat(P); P.to_pickle(f'{D}/lines_raw.pkl'); print('lines',len(P),P.groupby(['league','source']).size().to_dict())
L=pd.concat(L); L.to_pickle(f'{D}/ladder.pkl'); print('ladder',len(L),L.market.value_counts().to_dict())
