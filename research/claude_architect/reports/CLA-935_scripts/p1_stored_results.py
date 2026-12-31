"""CLA-935 pass 1: chronological tests that can still be run after the velocity
inputs were archived. Inputs are stored result files of CLA-259/307/354/448/633
(JSON only). Read-only on every input; writes res_p1.json beside this script.
"""
import glob
import json
import math
import os
from statistics import NormalDist

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-935_scripts/res_p1.json"
ND = NormalDist()


def rd(p):
    with open(p) as fh:
        return json.load(fh)


def rdl(p):
    with open(p) as fh:
        return [json.loads(x) for x in fh if x.strip()]


res = {}
r633 = rd(R + "/CLA-633_scripts/results.json")
r633b = rd(R + "/CLA-633_scripts/results2.json")
res["keys_633"] = list(r633.keys())
res["keys_633b"] = list(r633b.keys())

# ---- A. month-by-month sequential read of the frozen 0.16 tilt (2026 quotes)
bm = r633["C_frozen_forward"]["by_m"]
months = sorted(bm.keys())
K = len(months)
OBF_C = {4: 2.024, 5: 2.040, 6: 2.053}.get(K, 2.053)
seq = []
N = 0.0
S = 0.0
V = 0.0
wsum = 0.0
wb = 0.0
for i, m in enumerate(months, 1):
    c = bm[m]["p16"]
    sl = bm[m]["slope"]
    N += c["n"]
    S += c["n"] * c["d_brier"]
    V += (c["n"] * c["se"]) ** 2
    b = sl["coef"]["dv"]
    sb = sl["se"]["dv"]
    wsum += 1 / sb ** 2
    wb += b / sb ** 2
    seq.append({
        "month": m, "n": c["n"], "d_brier_month": c["d_brier"], "z_month": c["z"],
        "slope_month": b, "slope_se": sb,
        "cum_n": int(N), "cum_d_brier": round(S / N, 6),
        "cum_z": round((S / N) / (math.sqrt(V) / N), 2),
        "cum_slope": round(wb / wsum, 4), "cum_slope_z": round((wb / wsum) * math.sqrt(wsum), 2),
        "obf_bound_z": round(OBF_C * math.sqrt(K / i), 2),
    })
res["A_sequential_frozen_tilt_all_legs"] = seq
bbar = wb / wsum
Q = sum(((bm[m]["slope"]["coef"]["dv"] - bbar) / bm[m]["slope"]["se"]["dv"]) ** 2 for m in months)
res["A_slope_heterogeneity"] = {"pooled_slope": round(bbar, 4), "Q": round(Q, 2), "df": K - 1,
                                "slopes": {m: bm[m]["slope"]["coef"]["dv"] for m in months}}
# one-step-ahead: slope fitted on months before m (inverse-variance), compared with month m
osa = []
for i in range(1, K):
    w = [1 / bm[m]["slope"]["se"]["dv"] ** 2 for m in months[:i]]
    bb = sum(wi * bm[m]["slope"]["coef"]["dv"] for wi, m in zip(w, months[:i])) / sum(w)
    cur = bm[months[i]]["slope"]
    osa.append({"test_month": months[i], "prior_slope": round(bb, 4),
                "test_slope": cur["coef"]["dv"], "test_se": cur["se"]["dv"],
                "z_diff": round((cur["coef"]["dv"] - bb) / math.sqrt(cur["se"]["dv"] ** 2 + 1 / sum(w)), 2)})
res["A_one_step_ahead_slope"] = osa

# ---- B. class table from stored cells (frozen 0.16 tilt, 2026)
cf = r633["C_frozen_forward"]
cls = {}
for k in ("all_p16", "zone_yes_ask_85plus", "zone_no_ask_85plus", "zone_mid_ladder_10_90"):
    c = cf[k]["p16"] if "p16" in cf[k] else cf[k]
    cls[k] = c
f307 = rd(R + "/CLA-307_scripts/res_frozen.json")["res"]
for k, v in f307.items():
    cls["c307_" + k] = {"n": v["n"], "brier_mid": v["brier_mid"],
                        "d_brier": v["lin"]["db_p"]["m"], "z": v["lin"]["db_p"]["z"]}
for k, c in cls.items():
    z = c.get("z")
    if z:
        c["seasons_to_t3_if_effect_persists"] = round((3.0 / abs(z)) ** 2, 1)
        se = abs(c["d_brier"] / z) if z else None
        c["best_case_d_brier_95"] = round(c["d_brier"] - 1.96 * se, 6)
res["B_classes_frozen_tilt"] = cls

# ---- C. lock-zone cells by velocity class (hit vs ask, vs mid)
D = r633["D_lockzone_cells"]
res["C_lock_cells"] = {k: v for k, v in D.items() if k.endswith("|ALL")}
res["C_keys_sample"] = sorted(D.keys())[:60]

# ---- D. multiplicity ledger: count stored z statistics across the family
def count_z(o):
    n = 0
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "z" or k.startswith("z_"):
                n += len(v) if isinstance(v, dict) else 1
            else:
                n += count_z(v)
    elif isinstance(o, list):
        for v in o:
            n += count_z(v)
    return n


led = {}
for fam in ("CLA-259", "CLA-307", "CLA-354", "CLA-448", "CLA-633"):
    tot = 0
    for p in sorted(glob.glob(R + "/" + fam + "_scripts/*.json")) + sorted(glob.glob(R + "/" + fam + "_scripts/*.jsonl")):
        if "fixture" in p or "golden" in p or "check" in p or "example" in p or "params" in p:
            continue
        try:
            o = rd(p) if p.endswith(".json") else rdl(p)
        except Exception:
            continue
        c = count_z(o)
        if p.endswith("res_tickets.jsonl"):
            c = len(o) * 3
        tot += c
    led[fam] = tot
ntests = sum(led.values())
led["total"] = ntests
led["bonferroni_z_two_sided_05"] = round(ND.inv_cdf(1 - 0.025 / max(ntests, 1)), 2)
for label, z in (("mid_ladder_frozen_tilt", 3.46), ("lock85_frozen_tilt", 2.2), ("yes85_decliner_vs_rest", 1.9),
                 ("no_ceiling_gainer", 2.1), ("outcome_floor_2023_25", 2.8)):
    p = 2 * (1 - ND.cdf(z))
    led["adj_p_" + label] = round(min(1.0, p * ntests), 4)
res["D_multiplicity"] = led

# ---- E. ticket-level adopt rule: decide on H1, score on H2 (CLA-448 replays)
tk = rdl(R + "/CLA-448_scripts/res_tickets.jsonl")
by = {}
for r in tk:
    by.setdefault((r["pool"], r["N"]), {})[r["h"]] = r
rows = []
agg = {"velo": [0, 0, 0], "placebo": [0, 0, 0]}
for (pool, n), d in sorted(by.items()):
    if "H1" not in d or "H2" not in d:
        continue
    row = {"pool": pool, "N": n, "days_h1": d["H1"]["days"], "days_h2": d["H2"]["days"]}
    for arm in ("velo", "placebo"):
        d1 = d["H1"][arm]["won"] - d["H1"]["base"]["won"]
        d2 = d["H2"][arm]["won"] - d["H2"]["base"]["won"]
        row[arm + "_h1"] = d1
        row[arm + "_h2"] = d2
        row[arm + "_adopt"] = d1 > 0
        agg[arm][0] += 1
        if d1 > 0:
            agg[arm][1] += 1
            agg[arm][2] += d2
    row["base_won_h2"] = d["H2"]["base"]["won"]
    row["velo_swap_h2"] = [d["H2"]["velo"]["vs_base"]["rm_n"], d["H2"]["velo"]["vs_base"]["rm_hit"],
                           d["H2"]["velo"]["vs_base"]["ad_hit"]]
    rows.append(row)
res["E_ticket_adopt_rule"] = {"configs": rows,
                              "summary": {a: {"configs": v[0], "adopted_on_h1": v[1], "h2_delta_won_when_adopted": v[2]}
                                          for a, v in agg.items()},
                              "always_velo_h2_delta": sum(r["velo_h2"] for r in rows),
                              "always_placebo_h2_delta": sum(r["placebo_h2"] for r in rows)}

# ---- F. expanding-fold coefficients stored by CLA-307
lk = rd(R + "/CLA-307_scripts/res_lock_robust.json")
res["F_wf_folds_307"] = {k: {"b_by_fold": lk[k]["b_by_fold"],
                             "lock85": lk[k]["lock85"]["d_pitcher"], "yes85": lk[k]["yes85"]["d_pitcher"],
                             "no85": lk[k]["no85"]["d_pitcher"],
                             "n": [lk[k]["lock85"]["n"], lk[k]["yes85"]["n"], lk[k]["no85"]["n"]]}
                         for k in ("wf_coef_from_all_legs", "wf_coef_from_lock_legs")}

with open(OUT, "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps({k: res[k] for k in ("A_sequential_frozen_tilt_all_legs", "A_slope_heterogeneity",
                                      "A_one_step_ahead_slope", "D_multiplicity", "F_wf_folds_307")}, indent=None))
print("CLASSES", json.dumps(res["B_classes_frozen_tilt"]))
print("TICKETS", json.dumps(res["E_ticket_adopt_rule"]))
print("KEYS633b", res["keys_633b"])
print("LOCK", json.dumps(res["C_lock_cells"]))
