
import os, glob, json, sqlite3, duckdb
import pandas as pd

ROOT = "/workspace/master-betting"
os.chdir(ROOT)

print("=== GH029 PARQUETS ===")
for p in sorted(glob.glob("research/freebuff_runs/gh029_work/*.parquet")):
    df = pd.read_parquet(p)
    dcol = [c for c in df.columns if 'date' in c.lower() or 'day' in c.lower() or 'time' in c.lower()][:3]
    rng = ""
    for c in dcol[:1]:
        try: rng = f" {c}=[{df[c].min()}..{df[c].max()}]"
        except: pass
    print(f"  {os.path.basename(p)}: shape={df.shape}{rng}")
    print(f"    cols={list(df.columns)[:25]}")

print("\n=== NCAAB SETTLED / PRETIP SEARCH ===")
for p in sorted(glob.glob("research/**/*ncaab*settled*", recursive=True) + glob.glob("research/**/*ncaab*pretip*", recursive=True) + glob.glob("data/**/*ncaab*settled*", recursive=True) + glob.glob("research/creative/*ncaab*")):
    print(" ", p, os.path.getsize(p) if os.path.isfile(p) else "dir")

print("\n=== PAID FEEDS ===")
for root, dirs, files in os.walk("data/_guardian_paid_feeds"):
    for f in sorted(files)[:20]:
        fp = os.path.join(root, f)
        print(" ", fp, os.path.getsize(fp))

print("\n=== REAL KALSHI COMBOS SAMPLE RECORDS ===")
seen_ev = set()
with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        r = json.loads(line)
        ev = r.get("event", r.get("type", "order"))
        if ev in ("settlement", "missed_legs_final_regrade", "leg_grades_update", "combo_fill", "order") and ev not in seen_ev:
            seen_ev.add(ev)
            print(f"  [{ev}] keys={list(r.keys())}")
            for k in ("legs", "leg_grades", "missed_legs", "legs_detail"):
                if k in r and isinstance(r[k], list) and r[k]:
                    print(f"    {k}[0]={json.dumps(r[k][0])[:350]}")

print("\n=== PICK_LOG SAMPLE & GRADED COUNT ===")
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
cur = con.cursor()
print("  graded count:", cur.execute("SELECT result, COUNT(*) FROM pick_log WHERE result IS NOT NULL GROUP BY result").fetchall())
print("  by league:", cur.execute("SELECT league, COUNT(*), SUM(CASE WHEN actual IS NOT NULL THEN 1 ELSE 0 END) FROM pick_log WHERE result IN ('win','loss','W','L','hit','miss') GROUP BY league ORDER BY 2 DESC LIMIT 12").fetchall())
print("  date range:", cur.execute("SELECT MIN(shown_at), MAX(shown_at) FROM pick_log WHERE result IS NOT NULL").fetchone())
con.close()
