import sqlite3, json
from collections import Counter

# 1. snapshots.db: kalshi_ladder_snapshot
con = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True)
cols = [r[1] for r in con.execute('PRAGMA table_info("kalshi_ladder_snapshot")').fetchall()]
print("=== kalshi_ladder_snapshot cols ===")
print(cols)
rows = con.execute("""
    SELECT league, COUNT(*) as n, COUNT(DISTINCT ticker) as n_tickers,
           MIN(start_utc), MAX(start_utc), MIN(fetched_at), MAX(fetched_at)
    FROM kalshi_ladder_snapshot GROUP BY league ORDER BY n DESC
""").fetchall()
print("=== kalshi_ladder_snapshot by league ===")
for r in rows:
    print(" ", r)
sample = con.execute("SELECT * FROM kalshi_ladder_snapshot LIMIT 1").fetchone()
print("  sample:", dict(zip(cols, sample)) if sample else None)
# Check series
srows = con.execute("""
    SELECT league, series, COUNT(*) as n, COUNT(DISTINCT ticker) as nt
    FROM kalshi_ladder_snapshot GROUP BY league, series ORDER BY n DESC LIMIT 40
""").fetchall()
print("=== kalshi_ladder_snapshot top series ===")
for r in srows:
    print(" ", r)
con.close()

# 2. master.db: pick_log, pick_settlement, forecasts, events
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
for t in ["pick_log", "forecasts", "events"]:
    c = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")').fetchall()]
    print(f"\n=== master.{t} cols ===")
    print(c)

print("\n=== master.pick_log by venue, league ===")
for r in con.execute("""
    SELECT venue, league, COUNT(*) as n, MIN(shown_at), MAX(shown_at)
    FROM pick_log GROUP BY venue, league ORDER BY n DESC LIMIT 30
""").fetchall():
    print(" ", r)

print("\n=== master.forecasts by league (graded) ===")
for r in con.execute("""
    SELECT league, COUNT(*) as n, SUM(CASE WHEN y IS NOT NULL THEN 1 ELSE 0 END) as graded,
           MIN(start_utc), MAX(start_utc)
    FROM forecasts GROUP BY league ORDER BY n DESC
""").fetchall():
    print(" ", r)

print("\n=== master.events by league ===")
for r in con.execute("""
    SELECT league, COUNT(*) as n, SUM(CASE WHEN completed=1 THEN 1 ELSE 0 END) as comp,
           MIN(start_utc), MAX(start_utc)
    FROM events GROUP BY league ORDER BY n DESC
""").fetchall():
    print(" ", r)

ps_sample = con.execute("SELECT pick_id, payload FROM pick_settlement LIMIT 2").fetchall()
print("\n=== pick_settlement sample ===")
for pid, pl in ps_sample:
    print(" ", pid, pl[:250])
con.close()

# 3. real_kalshi_combos.jsonl
ev_types = Counter()
leg_count = 0
graded_legs = 0
leagues = Counter()
dates = []
with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        d = json.loads(line)
        ev_types[d.get("event", d.get("type", "unknown"))] += 1
        sd = d.get("slate_date") or d.get("date")
        if sd: dates.append(sd)
        for lg in (d.get("legs") or []):
            leg_count += 1
            leagues[lg.get("league") or lg.get("sport") or "?"] += 1
            if lg.get("result") is not None or lg.get("hit") is not None or lg.get("status") in ("won", "lost", "hit", "miss"):
                graded_legs += 1
print("\n=== real_kalshi_combos.jsonl ===")
print("  event types:", ev_types)
print("  date range:", (min(dates), max(dates)) if dates else None)
print("  total legs in records:", leg_count, "graded:", graded_legs, "leagues:", leagues.most_common(10))

# 4. game_lines.db summary
con = sqlite3.connect("file:data/game_lines.db?mode=ro", uri=True)
print("\n=== game_lines.db game_events by sport ===")
for r in con.execute("""
    SELECT sport, COUNT(*) as n, MIN(game_date), MAX(game_date), COUNT(DISTINCT season) as n_seasons
    FROM game_events GROUP BY sport ORDER BY n DESC
""").fetchall():
    print(" ", r)
con.close()
