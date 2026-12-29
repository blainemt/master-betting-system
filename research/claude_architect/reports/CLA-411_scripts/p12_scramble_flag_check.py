"""CLA-411 p12: sanity check of the 2026 qb_scramble flag against QB carries and play descriptions (read-only)."""
import csv, gzip, collections, json
B = "/workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/"
qbs = set()
for r in csv.DictReader(open(B + "roster_weekly_2026.csv")):
    if r["position"] == "QB":
        qbs.add(r["gsis_id"])
kind = collections.Counter()
by_qb = collections.defaultdict(collections.Counter)
names = {}
ex = collections.defaultdict(list)
with gzip.open(B + "play_by_play_2026.csv.gz", "rt") as f:
    for p in csv.DictReader(f):
        rid = p["rusher_id"]
        if rid not in qbs or p["play_type"] not in ("run", "pass"):
            continue
        k = "scramble" if p["qb_scramble"] == "1" else ("kneel" if p.get("qb_kneel") == "1" else ("dropback_run" if p["qb_dropback"] == "1" else "designed"))
        kind[k] += 1
        names[rid] = p["rusher_player_name"]
        by_qb[rid][k] += 1
        by_qb[rid][k + "_yds"] += float(p["rushing_yards"] or 0)
        if len(ex[k]) < 3:
            ex[k].append(p["desc"][:140])
print(kind)
for k, v in ex.items():
    print(k, v)
top = sorted(by_qb.items(), key=lambda kv: -(kv[1]["designed_yds"] + kv[1]["scramble_yds"]))[:12]
for rid, c in top:
    print(names[rid], dict(c))
