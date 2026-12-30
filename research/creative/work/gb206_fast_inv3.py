
import os, glob, json, sqlite3, duckdb
from collections import Counter

ROOT = "/workspace/master-betting"
os.chdir(ROOT)

print("=== 1. REAL KALSHI COMBOS EVENTS ===")
ev = Counter()
with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        r = json.loads(line)
        ev[r.get("event", r.get("type", "order"))] += 1
print("  events:", dict(ev))

print("\n=== 2. MASTER.DB FAST INDEX CHECK ===")
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
cur = con.cursor()
print("  pick_log max id:", cur.execute("SELECT MAX(id), MIN(id) FROM pick_log").fetchone())
print("  pick_log indexes:", cur.execute("PRAGMA index_list(pick_log)").fetchall())
print("  parlay_legs max id:", cur.execute("SELECT COUNT(*) FROM parlay_legs").fetchone())
con.close()

print("\n=== 3. DUCKDB LAKE ===")
if os.path.exists("data/lake/lake.duckdb"):
    dc = duckdb.connect("data/lake/lake.duckdb", read_only=True)
    tbls = dc.execute("SELECT table_schema, table_name FROM information_schema.tables ORDER BY 1, 2").fetchall()
    for sch, tb in tbls:
        n = dc.execute(f'SELECT COUNT(*) FROM "{sch}"."{tb}"').fetchone()[0]
        print(f"  {sch}.{tb}: n={n:,}")
    dc.close()

print("\n=== 4. SHADOW LOGS ===")
for p in sorted(glob.glob("research/creative/*shadow*.jsonl")):
    lines = [l for l in open(p) if l.strip()]
    print(f"  {p}: {len(lines)} lines")

print("\n=== 5. DIRS & FILES ===")
for d in ["data/paid_feeds", "data/kenpom", "data/ncaab", "data/gh029", "data/kalshi", "data/prewarm_pool", "research/freebuff_runs/gh029_work", "data/lake", "data/direct_feeds"]:
    if os.path.exists(d):
        print(f"  {d}:", sorted(os.listdir(d))[:15])
for p in sorted(glob.glob("data/*ncaab*") + glob.glob("data/*pretip*") + glob.glob("data/*gh029*") + glob.glob("data/*settled*") + glob.glob("data/*paid*")):
    print("  file:", p, os.path.getsize(p) if os.path.isfile(p) else "dir")
for p in sorted(glob.glob("research/live_snipe/*test*")):
    print("  test:", p)
