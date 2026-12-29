"""CLA-803: multiple-testing ledger for pass 3 (every z-cell and every tested version), merged count with
CLA-762 pass 1 (163 cells) and pass 2b (113 cells)."""
import json, os, math

HERE = os.path.dirname(os.path.abspath(__file__))
rows = []
for c in json.load(open(HERE + "/p3_coupling.json")):
    for k in ("SS", "SO", "OT"):
        if isinstance(c.get(k), dict) and c[k].get("z") is not None:
            rows.append({"brief": "CLA-803", "family": "coupling_perm", "cell": f"{c['cell']}|{k}",
                         "n": c[k]["pairs"], "stat": c[k]["ratio"], "z": c[k]["z"]})
for fn in ("p3_fit.json", "p3_fit_nhl_ext.json"):
    for c in json.load(open(HERE + "/" + fn)):
        if "best" in c:
            rows.append({"brief": "CLA-803", "family": "factor_fit_version", "cell": f"{fn}|{c['cell']}",
                         "versions": len(c["grid"]), "best": {k: c["best"][k] for k in ("lam", "rho_ot")}, "z": None})
        elif "lam" in c:
            for k in ("SS", "SO", "OT"):
                if isinstance(c.get(k), dict) and c[k].get("pct_rank_obs") is not None:
                    # predictive percentile ranks are logged as versions, not as z-cells
                    rows.append({"brief": "CLA-803", "family": "walk_forward_predictive", "cell": f"{fn}|{c['cell']}|{k}",
                                 "pct_rank_obs": c[k]["pct_rank_obs"], "z": None})
w = json.load(open(HERE + "/p3_waves.json"))
for k, v in w["C_dispersion"].items():
    for m in ("Vi", "Vf"):
        rows.append({"brief": "CLA-803", "family": "ticket_dispersion", "cell": f"{k}|{m}", "n": v["tickets"],
                     "z": v[f"z_wave_{m}"]})
x = json.load(open(HERE + "/p3_extra.json"))
for k, v in x["decompose_all"].items():
    if isinstance(v, dict):
        rows.append({"brief": "CLA-803", "family": "pair_residual_decomp", "cell": k, "n": v["pairs"], "z": v["z_wave"]})
for tn in ("null", "tracker_all", "placed_all", "tracker_h1", "placed_h1"):
    rows.append({"brief": "CLA-803", "family": "cap_policy_versions", "cell": tn, "versions": 9 * 3 - 2, "z": None})
rows.append({"brief": "CLA-803", "family": "dabble_slip_so", "cell": "legs_u_16leg_slips", "n": 31, "z": None})
zc = [r for r in rows if r.get("z") is not None]
total = 163 + 113 + len(zc)


def z_bonf(m, a=0.05):
    lo, hi = 0.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if math.erfc(mid / math.sqrt(2)) > a / m:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


summary = {"pass3_rows": len(rows), "pass3_z_cells": len(zc), "cum_z_cells": total,
           "bonferroni_abs_z": round(z_bonf(total), 3),
           "over_bar": [r["cell"] for r in zc if abs(r["z"]) >= z_bonf(total)]}
with open(HERE + "/p3_ledger.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
    f.write(json.dumps({"summary": summary}) + "\n")
print(json.dumps(summary))
