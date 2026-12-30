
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
    print(f"    cols={list(df.columns)}")

print("\n=== PAID FEEDS ===")
for root, dirs, files in os.walk("data/_guardian_paid_feeds"):
    for f in sorted(files)[:25]:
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
            for k in ("legs", "leg_grades", "missed_legs", "legs_detail", "legs_espn"):
                if k in r and isinstance(r[k], list) and r[k]:
                    print(f"    {k}[0]={json.dumps(r[k][0])[:350]}")
