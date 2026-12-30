import sqlite3, json
import pandas as pd

# 1. gh029_work date range and unique tickers
df = pd.read_parquet("research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet",
                     columns=["ticker", "sport", "series", "date_et", "minutes_to_tip", "yes_ask", "no_ask", "spread", "model_p", "y"])
print("=== gh029_work ===")
print("  date_et:", df["date_et"].min(), "..", df["date_et"].max())
print("  by sport, pre vs holdout:")
df["period"] = (df["date_et"].astype(str) >= "2026-12-28").map({True: "holdout", False: "pre"})
for (sp, per), g in df.groupby(["sport", "period"]):
    print(f"    {sp:6s} {per:7s}: rows={len(g):7,d}, uniq_tickers={g['ticker'].nunique():6,d}, dates={g['date_et'].nunique()}")

# 2. Check ncaab schedule schema for conference info
import glob
ncaab_sched = sorted(glob.glob("data/lake/sport=ncaab/table=schedule/**/part.parquet", recursive=True))[-1]
s = pd.read_parquet(ncaab_sched)
print(f"\n=== {ncaab_sched} ===")
print("  cols:", list(s.columns))
print("  sample row:", s.iloc[0].to_dict())

# 3. Check nba schedule & player_box schema
nba_sched = sorted(glob.glob("data/lake/sport=nba/table=schedule/**/part.parquet", recursive=True))[-1]
ns = pd.read_parquet(nba_sched)
print(f"\n=== {nba_sched} cols ===", list(ns.columns))
nba_box = sorted(glob.glob("data/lake/sport=nba/table=player_box/**/part.parquet", recursive=True))[-1]
nb = pd.read_parquet(nba_box)
print(f"=== {nba_box} cols ===", list(nb.columns)[:20])

# 4. Check pm.db pm_prices joined to pm_markets (settled Kalshi)
con = sqlite3.connect("file:data/pm.db?mode=ro", uri=True)
print("\n=== pm.db Kalshi pm_prices joined to settled pm_markets ===")
for r in con.execute("""
    SELECT m.sport, m.kind, COUNT(*) as n_prices, COUNT(DISTINCT m.market_id) as n_mkts,
           MIN(m.game_start), MAX(m.game_start)
    FROM pm_prices p JOIN pm_markets m ON p.venue=m.venue AND p.market_id=m.market_id
    WHERE p.venue='kalshi' AND m.result IN ('yes','no','YES','NO')
    GROUP BY m.sport, m.kind ORDER BY n_mkts DESC
""").fetchall():
    print(" ", r)
con.close()
