"""Features only, no outcomes. Read-only sqlite (mode=ro). Pinnacle two-sided player_assists + Kalshi ladder player_assists for the 256 NBA holdout events."""
import sqlite3, pandas as pd, os
R='/workspace/master-betting'; D=os.path.dirname(os.path.abspath(__file__))
ev=sorted(pd.read_pickle(f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04/anchors_F_snapshot.pkl').event_id.unique())
c=sqlite3.connect(f"file:{R}/data/snapshots.db?mode=ro",uri=True,timeout=60)
L=[];P=[]
for i,e in enumerate(ev):
    L.append(pd.read_sql("select event_id,market,player,threshold,floor_strike,yes_bid,yes_ask,fetched_at,slot from kalshi_ladder_snapshot where event_id=? and market='PROP:player_assists'",c,params=(e,)))
    P.append(pd.read_sql("select event_id,league,market,player,selection,line,price,fetched_at,slot,source from line_snapshot where league='nba' and event_id=? and source='Pinnacle' and market='PROP:player_assists' and slot in ('T-6h','T-2h','T-60m','T-15m','T-3m')",c,params=(e,)))
    if i%25==0: print(i,flush=True)
L=pd.concat(L);L.to_pickle(f'{D}/ladder_ast.pkl');print('ladder',len(L))
P=pd.concat(P);P.to_pickle(f'{D}/pin_ast_raw.pkl');print('pin',len(P),P.slot.value_counts().to_dict())
