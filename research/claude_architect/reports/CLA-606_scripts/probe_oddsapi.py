"""CLA-606 probe: schema and coverage of the NBA Odds API event_odds parquet (read-only)."""
import glob, os, sys
import pyarrow.parquet as pq
import pandas as pd

BASE = "/workspace/master-betting/data/odds_api_historical/event_odds/sport=nba"
for kind in ("open", "close", "close_alts"):
    files = sorted(glob.glob(os.path.join(BASE, f"kind={kind}", "*.parquet")))
    print("==", kind, len(files))
    if not files:
        continue
    t = pq.read_table(files[0])
    print(t.schema)
    df = t.to_pandas()
    print(df.head(3).T)
    if "market_key" in df.columns:
        print(df["market_key"].value_counts().head(20))
