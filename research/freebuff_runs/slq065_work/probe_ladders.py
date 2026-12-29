import duckdb, json, glob, pandas as pd, numpy as np
G='research/model_continuous/quote_time_log/log/snap_*.parquet'
con=duckdb.connect()
con.execute("SET threads=4"); con.execute("SET memory_limit='2GB'")
q=f"""
WITH cand AS (
  SELECT ticker, series, sport, market_type, game_key, game_id, line, player, team,
         bid, ask, yes_bid, yes_ask, no_bid, no_ask, snapshot_id, snapshot_ts_utc,
         game_start_utc, minutes_to_tip,
         CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
         ABS(minutes_to_tip - 30.0) AS dev
  FROM read_parquet('{G}', union_by_name=true)
  WHERE pregame AND ask_valid AND bid > 0 AND ask > 0 AND ask < 1
    AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
    AND minutes_to_tip >= 15 AND minutes_to_tip <= 60
    AND game_start_utc IS NOT NULL AND side = 'yes'
    AND series IN ('KXNBA3PT','KXNHLPTS','KXNBAAST')
    AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
        NOT IN (DATE '2026-11-28', DATE '2026-11-29')
), ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY dev, snapshot_ts_utc) AS rn
  FROM cand
)
SELECT * FROM ranked WHERE rn=1
"""
df=con.execute(q).fetchdf(); con.close()
df['sd']=pd.to_datetime(df['sd']).dt.strftime('%Y-%m-%d')
df['rung']=pd.to_numeric(df['line'],errors='coerce')+0.5
print('ladder rows',len(df),'unique tickers',df.ticker.nunique(),'dates',df.sd.nunique())
print(df.groupby(['series','sd']).size().unstack(0).to_string())
print('rung dist',df.groupby(['series','rung']).size().to_string())
# pairs
for step in (1,2):
 a=df[['series','game_key','player','rung','ticker','sd','yes_bid','yes_ask','no_bid','no_ask','ask','bid']].copy()
 b=a[['series','game_key','player','rung','ticker','yes_bid','yes_ask','no_bid','no_ask','ask','bid']].copy()
 b['rung']=b['rung']-step
 m=a.merge(b,on=['series','game_key','player','rung'],suffixes=('_lo','_hi'))
 print('step',step,'pairs',len(m),'dates',m.sd.nunique(), 'by series',m.series.value_counts().to_dict())
 if step==1:
  cost=(m.yes_ask_lo+np.ceil(0.07*m.yes_ask_lo*(1-m.yes_ask_lo)*100-1e-12)/100+
        m.no_ask_hi+np.ceil(0.07*m.no_ask_hi*(1-m.no_ask_hi)*100-1e-12)/100)
  print(' corridor cost mean',cost.mean(),'min',cost.min(),'pct<1',(cost<1).mean(),'pct<1.02',(cost<1.02).mean())
  p_mid=(m.yes_bid_lo+m.yes_ask_lo)/2-(m.yes_bid_hi+m.yes_ask_hi)/2
  print(' implied P(X=k) mean',p_mid.mean(),'q',np.percentile(p_mid,[10,50,90]))
