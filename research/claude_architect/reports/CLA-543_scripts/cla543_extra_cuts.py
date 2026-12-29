#!/usr/bin/env python3
"""CLA-543 extra cuts: placed *PROT floors by sport and ask band, placed-leg counts by sport,
and slate depth (games per slate) for the switch-game rule. Holdout: drops dates >= 2026-12-27."""
import json, os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
HOLDOUT = "2026-12-27"
out = {}

seen = {}
with open(os.path.join(R, "CLA-305_scripts/ticket_legs_rung.jsonl")) as f:
    for line in f:
        r = json.loads(line)
        if r["ld"] >= HOLDOUT:
            continue
        k = (r["m"], r["s"])
        if k not in seen or r["ld"] < seen[k]["ld"]:
            seen[k] = r
rows = list(seen.values())
cnt = defaultdict(int)
for r in rows:
    cnt[r["sp"]] += 1
out["unique_placed_legs_by_sport"] = dict(cnt)

cell = defaultdict(lambda: [0, 0, 0.0, set()])
stat = defaultdict(lambda: [0, 0, 0.0])
for r in rows:
    if not (r["prop"] and r["s"] == "yes" and r["prot"]) or r.get("a") is None or r.get("y") is None:
        continue
    a = r["a"]
    b = "96+" if a >= 0.96 else "90-95" if a >= 0.90 else "80-89" if a >= 0.80 else "<80"
    c = cell[r["sp"] + "|" + b]
    c[0] += 1; c[1] += r["y"]; c[2] += a; c[3].add(r["ld"])
    if a >= 0.80:
        s = stat[r["sp"] + "|" + r["m"].split("-")[0]]
        s[0] += 1; s[1] += r["y"]; s[2] += a
out["prot_by_sport_band"] = {k: dict(n=v[0], hit=v[1], rate=round(v[1] / v[0], 3), ask=round(v[2] / v[0], 3), dates=len(v[3]))
                             for k, v in sorted(cell.items())}
out["prot_by_series_80plus"] = {k: dict(n=v[0], hit=v[1], ask=round(v[2] / v[0], 3)) for k, v in sorted(stat.items())}
out["nfl_prot_dates"] = sorted({r["ld"] for r in rows if r["sp"] == "nfl" and r["prot"]})

# slate depth for the switch-game rule (games per slate, December of the current season)
depth = {}
for sp in ("nba", "ncaab", "nfl", "ncaaf", "mlb", "nhl"):
    per = defaultdict(set)
    with open(os.path.join(HERE, "legs_%s.jsonl" % sp)) as f:
        for line in f:
            r = json.loads(line)
            per[r["d"]].add(r["g"])
    dec = {d: len(g) for d, g in per.items() if d[5:7] == "12" and d[:4] == "2026"}
    use = dec if dec else {d: len(g) for d, g in per.items() if d[:4] == max(x[:4] for x in per)}
    vals = sorted(use.values())
    depth[sp] = dict(window="Dec 2026" if dec else "last season on disk", slates=len(vals),
                     median=vals[len(vals) // 2] if vals else None,
                     share_ge_4=round(sum(v >= 4 for v in vals) / len(vals), 3) if vals else None,
                     share_ge_6=round(sum(v >= 6 for v in vals) / len(vals), 3) if vals else None,
                     share_ge_8=round(sum(v >= 8 for v in vals) / len(vals), 3) if vals else None)
out["slate_depth"] = depth

fb = defaultdict(lambda: [0, 0, 0, 0.0])
for r in rows:
    if r["sp"] not in ("cfb", "mlb"):
        continue
    k = r["sp"] + "|" + r["m"].split("-")[0] + "|" + r["s"]
    c = fb[k]
    c[0] += 1
    if r.get("a") is not None and r.get("y") is not None:
        c[1] += 1; c[2] += r["y"]; c[3] += r["a"]
out["cfb_mlb_placed"] = {k: dict(n=v[0], graded_priced=v[1], hit=v[2], ask=round(v[3] / v[1], 3) if v[1] else None)
                         for k, v in sorted(fb.items())}
out["mlb_dates"] = sorted({r["ld"] for r in rows if r["sp"] == "mlb"})

with open(os.path.join(HERE, "results_extra.json"), "w") as f:
    json.dump(out, f, indent=1, sort_keys=True)
print(json.dumps(out, indent=1, sort_keys=True))
