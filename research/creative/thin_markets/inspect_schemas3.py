import sqlite3, json
import pandas as pd

# 1. pm.db by venue, sport, kind, date range
con = sqlite3.connect("file:data/pm.db?mode=ro", uri=True)
print("=== pm.db pm_markets by venue, sport ===")
for r in con.execute("""
    SELECT venue, sport, COUNT(*) as n,
           SUM(CASE WHEN result IN ('yes','no','YES','NO','1','0') THEN 1 ELSE 0 END) as settled,
           MIN(game_start), MAX(game_start)
    FROM pm_markets GROUP BY venue, sport ORDER BY n DESC LIMIT 30
""").fetchall():
    print(" ", r)

print("\n=== pm.db pm_markets Kalshi by sport, kind ===")
for r in con.execute("""
    SELECT sport, kind, COUNT(*) as n,
           SUM(CASE WHEN result IN ('yes','no','YES','NO','1','0') THEN 1 ELSE 0 END) as settled,
           MIN(game_start), MAX(game_start)
    FROM pm_markets WHERE LOWER(venue) LIKE '%kalshi%'
    GROUP BY sport, kind ORDER BY n DESC LIMIT 30
""").fetchall():
    print(" ", r)

print("\n=== pm.db pm_prices by venue ===")
for r in con.execute("""
    SELECT venue, COUNT(*) as n, COUNT(DISTINCT market_id) as nm,
           SUM(CASE WHEN volume IS NOT NULL AND volume > 0 THEN 1 ELSE 0 END) as has_vol,
           SUM(CASE WHEN open_interest IS NOT NULL AND open_interest > 0 THEN 1 ELSE 0 END) as has_oi,
           SUM(CASE WHEN yes_bid IS NOT NULL AND yes_ask IS NOT NULL THEN 1 ELSE 0 END) as has_ba
    FROM pm_prices GROUP BY venue
""").fetchall():
    print(" ", r)
con.close()

# 2. research/ncaab/capture/settled_last_pretip.parquet
df_ncaab = pd.read_parquet("research/ncaab/capture/settled_last_pretip.parquet")
print("\n=== ncaab settled_last_pretip.parquet ===")
print("  shape:", df_ncaab.shape)
print("  cols:", list(df_ncaab.columns))
for c in ["game_date", "start_utc", "close_time", "fetched_at", "ts"]:
    if c in df_ncaab.columns:
        print(f"  {c}: {df_ncaab[c].min()} .. {df_ncaab[c].max()}")
if "series" in df_ncaab.columns:
    print("  series:", df_ncaab["series"].value_counts().head(10).to_dict())
if "market_type" in df_ncaab.columns:
    print("  market_type:", df_ncaab["market_type"].value_counts().head(10).to_dict())

# 3. Check master.pick_log Kalshi unique legs vs rows, and what fields are populated
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
print("\n=== master.pick_log Kalshi unique leg_key (pre vs holdout) ===")
for r in con.execute("""
    SELECT league,
           CASE WHEN substr(COALESCE(start_utc, shown_at),1,10) >= '2026-12-28' THEN 'holdout' ELSE 'pre' END as period,
           COUNT(*) as rows,
           COUNT(DISTINCT leg_key) as uniq_legs,
           SUM(CASE WHEN venue_implied >= 0.80 THEN 1 ELSE 0 END) as rows_80,
           SUM(CASE WHEN model_prob IS NOT NULL THEN 1 ELSE 0 END) as has_model,
           SUM(CASE WHEN fair_prob IS NOT NULL THEN 1 ELSE 0 END) as has_fair,
           SUM(CASE WHEN n_books > 0 THEN 1 ELSE 0 END) as has_books
    FROM pick_log
    WHERE venue='Kalshi' AND result IN ('win','loss')
    GROUP BY league, period ORDER BY league, period
""").fetchall():
    print(" ", r)

# Check what entry_snapshot_json looks like for Kalshi in pick_log
rows = con.execute("""
    SELECT entry_snapshot_json FROM pick_log
    WHERE venue='Kalshi' AND entry_snapshot_json IS NOT NULL AND entry_snapshot_json != ''
    LIMIT 3
""").fetchall()
print("  entry_snapshot_json non-empty samples:", len(rows))
for (js,) in rows:
    print("   ", js[:300])
con.close()
