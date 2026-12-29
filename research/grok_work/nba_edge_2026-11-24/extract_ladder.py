"""Read-only: extract NBA Kalshi ladder snapshots (no raw_json) from snapshots.db -> ladder_nba.parquet"""
import sqlite3, pandas as pd, time
t=time.time()
c=sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro',uri=True,timeout=60)
q="""select id,event_id,start_utc,series,ticker,kalshi_event,market,player_norm,line,floor_strike,yes_bid,yes_ask,no_bid,no_ask,
yes_ask_size,no_ask_size,last_price,fetched_at from kalshi_ladder_snapshot where league='nba'"""
d=pd.read_sql(q,c)
d.to_parquet('ladder_nba.parquet',index=False)
print(len(d), d.kalshi_event.nunique(), d.ticker.nunique(), d.fetched_at.min(), d.fetched_at.max(), d.series.value_counts().to_dict(), time.time()-t)
