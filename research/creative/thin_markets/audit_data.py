import sqlite3, os, glob, json

for name in ["data/snapshots.db", "data/master.db", "data/game_lines.db"]:
    if not os.path.exists(name):
        print(f"MISSING: {name}")
        continue
    sz = os.path.getsize(name) / (1024 * 1024)
    print(f"\n=== {name} ({sz:.1f} MB) ===")
    con = sqlite3.connect(f"file:{name}?mode=ro", uri=True)
    tables = con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    for (t,) in tables:
        try:
            cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")').fetchall()]
            # fast approximate count or exact for small tables
            cnt = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            print(f"  {t}: {cnt:,} rows | cols: {', '.join(cols[:18])}{'...' if len(cols) > 18 else ''}")
        except Exception as e:
            print(f"  {t}: err {e}")
    con.close()

p = "data/real_kalshi_combos.jsonl"
if os.path.exists(p):
    with open(p) as f:
        lines = [l for l in f if l.strip()]
    print(f"\n=== {p}: {len(lines)} lines ===")
    if lines:
        d = json.loads(lines[-1])
        print("  sample keys:", list(d.keys()))
        if "legs" in d and d["legs"]:
            print("  sample leg keys:", list(d["legs"][0].keys()))

lake_dirs = sorted(glob.glob("data/lake/sport=*/table=*"))
print(f"\n=== data/lake ({len(lake_dirs)} sport/table dirs) ===")
for ld in lake_dirs:
    parts = glob.glob(os.path.join(ld, "**", "*.parquet"), recursive=True)
    print(f"  {ld}: {len(parts)} parquet files")
