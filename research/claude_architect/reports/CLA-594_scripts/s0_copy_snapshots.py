"""CLA-594 stage 0: concatenate the NFL Odds API game-snapshot parquets (selected columns) into one local file.
This is the exact code run inline at the start of the session."""
import glob
import pandas as pd
import pyarrow.parquet as pq

fs = sorted(glob.glob('/workspace/master-betting/data/odds_api_historical/game_snapshots/sport=nfl/*.parquet'))
cols = ['phase', 'snapshot_ts', 'event_id', 'commence_time', 'home_team', 'away_team', 'bookmaker', 'market',
        'outcome', 'point', 'price', 'book_last_update']
df = pd.concat([pq.read_table(f, columns=cols).to_pandas() for f in fs], ignore_index=True)
df.to_parquet('/workspace/master-betting/research/claude_architect/reports/CLA-594_scripts/nfl_snap_all.parquet')
print(len(df), df.event_id.nunique())
