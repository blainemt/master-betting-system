
import os, glob, json, sqlite3
import duckdb

ROOT = "/workspace/master-betting"
os.chdir(ROOT)

print("=== 1. REAL KALSHI COMBOS & REGRADES ===")
for p in sorted(glob.glob("data/*combo*") + glob.glob("data/*regrade*") + glob.glob("research/**/*regrade*", recursive=True)):
    if os.path.isfile(p):
        sz = os.path.getsize(p)
        print(f"  {p} ({sz:,} bytes)")
        if p.endswith(".jsonl"):
            with open(p) as f:
                lines = [l for l in f if l.strip()]
            print(f"    lines={len(lines)}")
            if lines:
                r = json.loads(lines[0])
                print(f"    sample keys={list(r.keys())[:15]}")
                if 'legs' in r and r['legs']:
                    print(f"    leg keys={list(r['legs'][0].keys())[:15]}")

print("\n=== 2. MASTER.DB (READ-ONLY) TABLES & PICK_LOG ===")
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
cur = con.cursor()
tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
print("  tables:", [t[0] for t in tables])
for t in ["pick_log", "kalshi_markets", "kalshi_quotes", "kalshi_settled", "ncaab_pretip", "game_lines", "player_props"]:
    if (t,) in tables:
        n = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
        print(f"  {t}: n={n:,}, cols={cols[:20]}")
for (t,) in tables:
    if any(k in t.lower() for k in ["pick", "combo", "grade", "settl", "quote", "ncaab", "prop", "bet", "kalshi"]):
        if t not in ["pick_log", "kalshi_markets", "kalshi_quotes", "kalshi_settled", "ncaab_pretip", "game_lines", "player_props"]:
            try:
                n = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})").fetchall()]
                print(f"  {t}: n={n:,}, cols={cols[:12]}")
            except Exception as e:
                print(f"  {t}: err {e}")
con.close()

print("\n=== 3. DUCKDB DATA LAKE ===")
if os.path.exists("data/lake/lake.duckdb"):
    dc = duckdb.connect("data/lake/lake.duckdb", read_only=True)
    tbls = dc.execute("SELECT table_schema, table_name FROM information_schema.tables ORDER BY 1, 2").fetchall()
    for sch, tb in tbls:
        try:
            n = dc.execute(f'SELECT COUNT(*) FROM "{sch}"."{tb}"').fetchone()[0]
            cols = [c[0] for c in dc.execute(f'DESCRIBE "{sch}"."{tb}"').fetchall()]
            print(f"  {sch}.{tb}: n={n:,}, cols={cols[:12]}")
        except Exception as e:
            print(f"  {sch}.{tb}: err {e}")
    dc.close()

print("\n=== 4. SHADOW LOGS ===")
for p in sorted(glob.glob("research/creative/*shadow*")):
    if os.path.isfile(p):
        print(f"  {p} ({os.path.getsize(p):,} bytes)")
        if p.endswith(".jsonl"):
            lines = [l for l in open(p) if l.strip()]
            print(f"    lines={len(lines)}")
            if lines:
                r = json.loads(lines[-1])
                print(f"    last keys={list(r.keys())}")

print("\n=== 5. GH029 & NCAAB PRETIP & PAID FEEDS ===")
for pat in ["*gh029*", "*pretip*", "*settled*", "*kenpom*", "*ctg*", "*cleaning*", "*bball_index*", "*evolving*", "*pff*", "*paid*"]:
    hits = glob.glob(f"data/**/{pat}", recursive=True)[:15]
    if hits:
        print(f"  data/{pat}: {hits[:8]}")
for p in sorted(glob.glob("research/live_snipe/*test*")):
    print(f"  live_snipe test: {p}")
