"""List ledger cells with |t| >= 2, split by whether the cell has at least 30 games. Usage: python3 -I bigcells.py <out_dir>"""
import json
import sys
from collections import Counter

d = json.load(open(sys.argv[1] + "/ledger.json"))
tally = Counter()
for r in d["rows"]:
    if r["split"] == "oos" or not r.get("n") or r.get("t") is None or r["t"] != r["t"]:
        continue
    big = r.get("n_games", 0) >= 30
    tally[(r["split"], r["kind"], "games>=30" if big else "games<30", "cells")] += 1
    if abs(r["t"]) >= 2:
        tally[(r["split"], r["kind"], "games>=30" if big else "games<30", "|t|>=2")] += 1
        if big and not r["variant"].startswith("B-"):
            ns = "%d/%d" % (r.get("na", 0), r.get("nb", 0)) if r["kind"] == "diff" else str(r["n"])
            print("%-8s %-34s n=%-9s games=%-4d dates=%-3d mean=%+.4f se=%.4f t=%+.2f" % (
                r["split"], r["variant"], ns, r["n_games"], r["n_dates"], r["mean"], r["se"], r["t"]))
for k in sorted(tally):
    print(k, tally[k])
