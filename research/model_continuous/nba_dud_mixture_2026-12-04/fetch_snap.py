"""Read-only fetch (sqlite mode=ro, per event_id via the event indexes): Kalshi NBA ladders (points/rebounds/threes) and Pinnacle two-sided
rebounds/threes anchors for the 256 holdout events. No outcomes joined. Outputs ladder.pkl, anchors_F_rt.pkl."""
import sqlite3, pandas as pd, numpy as np, os
R='/workspace/master-betting'; D=os.path.dirname(os.path.abspath(__file__))
ev=sorted(pd.read_pickle(f'{D}/anchors_F_snapshot.pkl').event_id.unique())
c=sqlite3.connect(f"file:{R}/data/snapshots.db?mode=ro",uri=True,timeout=60)
L=[];P=[]
for i,e in enumerate(ev):
    L.append(pd.read_sql("select event_id,market,player,threshold,floor_strike,yes_bid,yes_ask,fetched_at,slot from kalshi_ladder_snapshot where event_id=? and market in ('PROP:player_points','PROP:player_rebounds','PROP:player_threes')",c,params=(e,)))
    P.append(pd.read_sql("select event_id,market,player,selection,line,price,fetched_at,slot from line_snapshot where league='nba' and event_id=? and source='Pinnacle' and market in ('PROP:player_rebounds','PROP:player_threes') and slot in ('T-6h','T-2h','T-60m','T-15m','T-3m')",c,params=(e,)))
    if i%25==0: print(i,flush=True)
L=pd.concat(L);L.to_pickle(f'{D}/ladder.pkl');print('ladder',len(L),L.market.value_counts().to_dict())
P=pd.concat(P);P.to_pickle(f'{D}/pin_rt_raw.pkl');print('pin',len(P),P.market.value_counts().to_dict())
