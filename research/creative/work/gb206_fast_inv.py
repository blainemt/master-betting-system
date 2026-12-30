
import os, glob, json, sqlite3, duckdb

ROOT = "/workspace/master-betting"
os.chdir(ROOT)

print("=== 1. REAL KALSHI COMBOS & REGRADES ===")
for p in sorted(glob.glob("data/*combo*") + glob.glob("data/*regrade*") + glob.glob("research/creative/*regrade*") + glob.glob("research/live_snipe/*regrade*")):
    if os.path.isfile(p):
        sz = os.path.getsize(p)
        print(f"  {p} ({sz:,} bytes)")
        if p.endswith(".jsonl"):
            lines = [l for l in open(p) if l.strip()]
            print(f"    lines={len(lines)}")
            if lines:
                r = json.loads(lines[-1])
                print(f"    keys={list(r.keys())[:18]}")
                if 'legs' in r and r['legs']:
                    print(f"    leg keys={list(r['legs'][0].keys())[:18]}")

print("\n=== 2. MASTER.DB (READ-ONLY) TABLES ===")
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
cur = con.cursor()
tables = [t[0] for t in cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
print("  all tables:", tables)
for t in ["pick_log", "kalshi_settled", "kalshi_markets", "ncaab_pretip_contracts", "ncaab_pretip"]:
    if t in tables:
        cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
        print(f"  {t} cols={cols}")
if "pick_log" in tables:
    n = cur.execute("SELECT COUNT(*), MIN(created_at), MAX(created_at) FROM pick_log").fetchone()
    print("  pick_log stats:", n)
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

print("\n=== 5. PAID FEEDS & NCAAB PRETIP & GH029 ===")
for d in ["data/paid_feeds", "data/kenpom", "data/ncaab", "data/gh029", "data/kalshi", "data/prewarm_pool", "research/freebuff_runs/gh029_work"]:
    if os.path.exists(d):
        print(f"  {d}:", sorted(os.listdir(d))[:15])
for p in sorted(glob.glob("data/*ncaab*") + glob.glob("data/*pretip*") + glob.glob("data/*gh029*") + glob.glob("data/*settled*")):
    print("  file:", p, os.path.getsize(p) if os.path.isfile(p) else "dir")
for p in sorted(glob.glob("research/live_snipe/*test*")):
    print("  test:", p)
