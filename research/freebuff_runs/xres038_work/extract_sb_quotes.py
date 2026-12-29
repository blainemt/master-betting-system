#!/usr/bin/env python3
"""Extract Dec-2026 sportsbook quotes from master.db (STRICT READ-ONLY URI mode=ro)."""
import sqlite3, pandas as pd, time, sys
OUT='/workspace/master-betting/research/freebuff_runs/xres038_work/sb_quotes_dec2026.parquet'
con=sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True)
con.text_factory=str
START=11938835
END=18155576
chunk=250000
frames=[]
t0=time.time()
id_lo=START
while id_lo<=END:
    id_hi=id_lo+chunk-1
    q="""SELECT id, event_id, league, book, market, selection, player, line, price, ask, fetched_at, pregame
         FROM quotes WHERE id>=? AND id<=? AND book!='Kalshi' AND pregame=1
         AND league IN ('nba','nfl','nhl')"""
    rows=con.execute(q,(id_lo,id_hi)).fetchall()
    if rows:
        df=pd.DataFrame(rows, columns=['id','event_id','league','book','market','selection','player','line','price','ask','fetched_at','pregame'])
        frames.append(df)
    print(f'chunk {id_lo}-{id_hi}: {len(rows)} rows, total {sum(len(x) for x in frames)}, {time.time()-t0:.1f}s', flush=True)
    id_lo=id_hi+1
con.close()
all_df=pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
print('total rows', len(all_df), flush=True)
# only dates Dec 1-27 2026
if len(all_df):
    all_df['dt']=pd.to_datetime(all_df['fetched_at'], utc=True, errors='coerce')
    all_df=all_df[(all_df['dt']>='2026-12-01') & (all_df['dt']<'2026-12-27')]
    all_df.to_parquet(OUT, index=False)
    print('saved', OUT, len(all_df), flush=True)
    print(all_df.groupby(['league','market']).size().sort_values(ascending=False).head(30), flush=True)
