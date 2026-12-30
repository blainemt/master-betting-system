import sqlite3, json, os, glob
from collections import Counter

# 1. real_kalshi_combos.jsonl
ev_types = Counter()
dates = []
sample_by_ev = {}
with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        d = json.loads(line)
        ev = d.get("event", d.get("type", "unknown"))
        ev_types[ev] += 1
        if ev not in sample_by_ev:
            sample_by_ev[ev] = d
        sd = d.get("slate_date") or d.get("date")
        if sd: dates.append(sd)

print("=== real_kalshi_combos.jsonl ===")
print("  event types:", ev_types)
print("  date range:", (min(dates), max(dates)) if dates else None)
for ev, s in sample_by_ev.items():
    print(f"  sample[{ev}] keys:", list(s.keys()))
    if "legs" in s and s["legs"]:
        print(f"    legs[0] type={type(s['legs'][0]).__name__}:", str(s["legs"][0])[:250])

# 2. pm.db tables
if os.path.exists("data/pm.db"):
    con = sqlite3.connect("file:data/pm.db?mode=ro", uri=True)
    print("\n=== data/pm.db ===")
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")').fetchall()]
        cnt = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        print(f"  {t}: {cnt:,} rows | cols: {', '.join(cols[:15])}")
    con.close()

# 3. game_lines.db summary
con = sqlite3.connect("file:data/game_lines.db?mode=ro", uri=True)
print("\n=== game_lines.db game_events by sport ===")
for r in con.execute("""
    SELECT sport, COUNT(*) as n, MIN(game_date), MAX(game_date), COUNT(DISTINCT season) as n_seasons
    FROM game_events GROUP BY sport ORDER BY n DESC
""").fetchall():
    print(" ", r)
print("=== game_lines.db top sources by sport ===")
for r in con.execute("""
    SELECT sport, book_or_source, COUNT(*) as n, MIN(game_date), MAX(game_date)
    FROM game_lines GROUP BY sport, book_or_source ORDER BY n DESC LIMIT 25
""").fetchall():
    print(" ", r)
con.close()

# 4. Check master.pick_log Kalshi graded counts and date ranges (pre-holdout vs holdout)
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
print("\n=== master.pick_log Kalshi graded by league (pre-Dec28 vs Dec28+) ===")
for r in con.execute("""
    SELECT league,
           CASE WHEN substr(COALESCE(start_utc, shown_at),1,10) >= '2026-12-28' THEN 'holdout' ELSE 'pre' END as period,
           COUNT(*) as n,
           SUM(CASE WHEN result IN ('win','loss','won','lost','hit','miss') THEN 1 ELSE 0 END) as graded,
           SUM(CASE WHEN venue_implied >= 0.80 AND result IN ('win','loss','won','lost','hit','miss') THEN 1 ELSE 0 END) as graded_80
    FROM pick_log WHERE venue='Kalshi'
    GROUP BY league, period ORDER BY league, period
""").fetchall():
    print(" ", r)
# Check entry_snapshot_json sample for Kalshi pick_log
row = con.execute("SELECT league, market, selection, line, venue_price, venue_implied, n_books, fair_prob, model_prob, result, entry_snapshot_json FROM pick_log WHERE venue='Kalshi' AND result IN ('win','loss') AND venue_implied >= 0.80 LIMIT 1").fetchone()
print("  Kalshi pick_log sample:", row[:-1] if row else None)
if row and row[-1]:
    print("  entry_snapshot_json:", str(row[-1])[:350])
con.close()

# 5. Check research/ncaab/ files for NCAAB Kalshi data
ncaab_files = sorted(glob.glob("research/ncaab/**/*", recursive=True))
print(f"\n=== research/ncaab/ ({len(ncaab_files)} files, showing db/parquet/jsonl/csv) ===")
for f in ncaab_files:
    if any(f.endswith(ext) for ext in (".db", ".sqlite", ".sqlite3", ".parquet", ".jsonl", ".csv")):
        sz = os.path.getsize(f) / (1024*1024)
        if sz >= 0.05:
            print(f"  {f} ({sz:.2f} MB)")
