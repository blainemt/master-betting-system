
import os, json, duckdb, pandas as pd
from collections import Counter

ROOT = "/workspace/master-betting"
os.chdir(ROOT)
os.makedirs("research/creative/work/gb206", exist_ok=True)

# Check packages
for pkg in ["lightgbm", "xgboost", "shap", "sklearn", "scipy", "statsmodels"]:
    try:
        __import__(pkg)
        print(f"pkg {pkg}: OK")
    except ImportError:
        print(f"pkg {pkg}: MISSING")

# Check NCAAB settled_last_pretip.parquet
ncaab = pd.read_parquet("research/ncaab/capture/settled_last_pretip.parquet")
print(f"\nNCAAB settled_last_pretip: shape={ncaab.shape}, cols={list(ncaab.columns)}")
dcol = [c for c in ncaab.columns if 'date' in c.lower() or 'obs' in c.lower() or 'time' in c.lower()][:3]
for c in dcol:
    print(f"  {c}: min={ncaab[c].min()} max={ncaab[c].max()}")

# Check lake.duckdb gold table columns
dc = duckdb.connect("data/lake/lake.duckdb", read_only=True)
for tb in ["gold_nba_team_features", "gold_ncaab_team_features", "gold_nhl_team_features", "gold_nfl_team_features", "nba_player_box", "nhl_player_box", "nfl_player_box"]:
    cols = [c[0] for c in dc.execute(f"DESCRIBE main.{tb}").fetchall()]
    rng = dc.execute(f"SELECT MIN(game_date), MAX(game_date) FROM main.{tb}").fetchone() if "game_date" in cols else (
          dc.execute(f"SELECT MIN(date), MAX(date) FROM main.{tb}").fetchone() if "date" in cols else ("?","?"))
    print(f"  lake.{tb}: date={rng}, cols={cols[:16]}")
dc.close()

# Inspect real_kalshi_combos.jsonl settlements & regrades in detail
settlements = {}
regrades = {}
leg_updates = {}
orders = {}
fills = {}

with open("data/real_kalshi_combos.jsonl") as f:
    for idx, line in enumerate(f):
        if not line.strip(): continue
        r = json.loads(line)
        ev = r.get("event", r.get("type", "order"))
        if ev == "settlement":
            k = r.get("ref_id") or r.get("ticker") or f"s_{idx}"
            settlements[k] = r
        elif ev == "missed_legs_final_regrade":
            k = r.get("corrects_ref_id") or r.get("ref_id") or r.get("ticker")
            regrades[k] = r
        elif ev == "leg_grades_update":
            k = r.get("updates_ref_id") or r.get("ref_id") or r.get("ticker")
            leg_updates[k] = r
        elif ev in ("order", "combo_fill", "accept_fill"):
            k = r.get("order_id") or r.get("ticker") or r.get("id")
            if k: orders[k] = r

print(f"\nreal_kalshi_combos: settlements={len(settlements)}, regrades={len(regrades)}, leg_updates={len(leg_updates)}, orders={len(orders)}")
# Print 2 sample settlements and 2 sample regrades
for k in list(settlements.keys())[:2]:
    s = settlements[k]
    print("  SAMPLE settlement:", {kk: s.get(kk) for kk in ["slate_date","ticker","tag","won","stake","pnl","n_legs","n_hit","n_missed","missed_legs","hit_legs","legs"] if kk in s})
for k in list(regrades.keys())[:2]:
    rg = regrades[k]
    print("  SAMPLE regrade:", {kk: rg.get(kk) for kk in ["slate_date","ticker","tag","won","stake","pnl","n_legs","n_hit","n_missed_final","missed_legs_final","hit_legs_final","legs_detail"] if kk in rg})
