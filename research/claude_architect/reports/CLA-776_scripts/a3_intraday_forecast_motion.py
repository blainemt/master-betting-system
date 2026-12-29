"""CLA-776 a3: does the production NBA forecast move within a slate day?
Reads data/predictions/nba_2026-12-DD*.json for DD <= 26 (forecast snapshots, no outcomes).
Writes a3_out.json."""
import json, collections, glob, os

ROOT = "/workspace/master-betting"
OUT = f"{ROOT}/research/claude_architect/reports/CLA-776_scripts/a3_out.json"
by = collections.defaultdict(list)
for p in glob.glob(f"{ROOT}/data/predictions/nba_2026-12-*.json"):
    b = os.path.basename(p); d = b[4:14]
    if d > "2026-12-26" or "provenance" in b:
        continue
    by[d].append(p)
MK = ("player_points", "player_rebounds", "player_assists", "player_threes")
res = {"days": []}
tot = collections.Counter()
for d in sorted(by):
    if len(by[d]) < 2:
        continue
    vals = collections.defaultdict(lambda: collections.defaultdict(set))
    built = set()
    for p in by[d]:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        for k, v in j["players"].items():
            for mk in MK:
                m = v.get("markets", {}).get(mk)
                if m:
                    vals[k][mk].add(round(m["mean"], 3))
            vals[k]["inj"].add(v.get("injury_effective_status"))
            vals[k]["min"].add(round(v.get("projected_minutes_adjusted") or v.get("projected_minutes") or -1, 1))
            built.add((v.get("forecast_built_at") or "")[:16])
    n = len(vals)
    moved = sum(1 for k in vals if any(len(vals[k][mk]) > 1 for mk in MK))
    inj = sum(1 for k in vals if len(vals[k]["inj"]) > 1)
    mn = sum(1 for k in vals if len(vals[k]["min"]) > 1)
    row = {"d": d, "snapshots": len(by[d]), "distinct_forecast_built_at": len(built), "players": n,
           "mean_moved": moved, "injury_status_changed": inj, "proj_minutes_changed": mn}
    res["days"].append(row)
    for k in ("players", "mean_moved", "injury_status_changed", "proj_minutes_changed"):
        tot[k] += row[k]
    tot["days"] += 1
res["total"] = dict(tot)
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps(res, indent=0))
