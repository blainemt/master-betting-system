"""Extract Kalshi ladder snapshots (read-only) into research/creative/work parquet."""
import sqlite3, pandas as pd
c=sqlite3.connect('file:data/snapshots.db?mode=ro',uri=True); c.execute('PRAGMA query_only=ON')
q="""select id, league, event_id, start_utc, series, ticker, kalshi_event, market, player, line, threshold, floor_strike,
yes_bid, yes_ask, no_bid, no_ask, fetched_at from kalshi_ladder_snapshot"""
df=pd.read_sql_query(q,c)
print(len(df))
df.to_parquet('research/creative/work/ladder_snapshots.parquet', index=False)
print(df.groupby(['league','series']).size())
