"""Merge pass-2b z-cells (analysis + both clustering passes) into one ledger with the Bonferroni bar
for pass 1 + pass 2b combined."""
import json, os
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
cells = [json.loads(l) for l in open(HERE + "/p2b_ledger.jsonl")]
for c in json.load(open(HERE + "/p2b_cluster.json")):
    if c.get("z_same_vs_random") is not None:
        cells.append({"cell": "cluster1_" + c["cell"], "games": c["games"], "z": c["z_same_vs_random"],
                      "ratio": c["ratio_same"]})
for c in json.load(open(HERE + "/p2b_cluster2.json")):
    for k in ("SS", "SO", "OT"):
        if isinstance(c.get(k), dict) and c[k].get("z") is not None:
            cells.append({"cell": f"cluster2_{c['cell']}_{k}", "games": c["games"], "z": c[k]["z"], "ratio": c[k]["ratio"]})
    if "drop_one_game" in c:
        for g, v in c["drop_one_game"].items():
            cells.append({"cell": f"cluster2_nfl_prot_loo_{g}", "z": v["z"]})
pass1 = sum(1 for _ in open(HERE + "/multiple_testing_ledger.jsonl"))
total = pass1 + len(cells)
bar = NormalDist().inv_cdf(1 - 0.025 / total)
with open(HERE + "/p2b_ledger_all.jsonl", "w") as fh:
    for c in cells:
        c["pass"] = "2b"
        fh.write(json.dumps(c) + "\n")
surv = sorted([c for c in cells if abs(c["z"]) >= bar], key=lambda c: -abs(c["z"]))
print(json.dumps({"pass1_cells": pass1, "pass2b_cells": len(cells), "total": total, "bonferroni_abs_z": round(bar, 3),
                  "survivors": surv}, indent=1))
