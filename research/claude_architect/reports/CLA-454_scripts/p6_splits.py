"""P6: stability splits for CLA-454 (Dec 26 and earlier).
- PN_waste / CAP_100 / TGT effects by month (Oct-Nov vs Dec 1-15 vs Dec 16-26)
- independent TAIL boosters, core five sports, by ask band: hit vs ask, date-clustered SE
- removed-set calibration for V_TAIL_LT90_CORE5
- curve slope by region from the walk-forward betas (median across dates)
"""
import json, math, os, collections, statistics as st
D = os.path.dirname(os.path.abspath(__file__))
A4 = [json.loads(l) for l in open(os.path.join(D, "a4_tickets.jsonl"))]
A5 = [json.loads(l) for l in open(os.path.join(D, "a5_target_trim.jsonl"))]
T = {json.loads(l)["tk"]: json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))}
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]
FC = json.load(open(os.path.join(D, "a3_fills_curves.json")))
OUT = {}


def period(d):
    return "P1_to_Nov30" if d < "2026-12-01" else ("P2_Dec1_15" if d < "2026-12-16" else "P3_Dec16_26")


agg = collections.defaultdict(lambda: collections.Counter())
for r in A4:
    p = period(r["ld"])
    t = T[r["tk"]]
    for nm in ("ACTUAL", "PN_waste", "PN_low", "CAP_100", "CAP_20", "V_PROT96", "V_SGPROT"):
        x = r["rules"][nm]
        agg[(p, nm)]["n"] += 1
        agg[(p, nm)]["ew"] += x["pw"]
        agg[(p, nm)]["e$"] += t["stake"] * x["F"] * x["pw"]
        agg[(p, nm)]["stake"] += t["stake"]
        agg[(p, nm)]["win"] += int(x["win"])
OUT["by_period"] = {"%s|%s" % k: {"n": v["n"], "E_wins": round(v["ew"], 2), "E_per_$": round(v["e$"] / v["stake"], 3),
                                   "wins": v["win"]} for k, v in sorted(agg.items())}
agg = collections.defaultdict(lambda: collections.Counter())
for r in A5:
    p = period(r["ld"])
    t = T[r["tk"]]
    k = (p, "dominated" if r["dominated"] else ("over_built" if r["n1"] < r["n0"] else "on_target"))
    agg[k]["n"] += 1
    agg[k]["e0"] += t["stake"] * r["F0"] * r["pw0"]
    agg[k]["e1"] += t["stake"] * r["F1"] * r["pw1"]
    agg[k]["stake"] += t["stake"]
OUT["tgt_by_period"] = {"%s|%s" % k: {"n": v["n"], "E0_per_$": round(v["e0"] / v["stake"], 3), "E1_per_$": round(v["e1"] / v["stake"], 3)}
                        for k, v in sorted(agg.items())}


def cse(rows):
    C = collections.defaultdict(lambda: [0.0, 0])
    for r in rows:
        C[r["d"]][0] += r["y"] - r["a"]; C[r["d"]][1] += 1
    N = sum(v[1] for v in C.values())
    e = sum(v[0] for v in C.values()) / N
    Dn = len(C)
    se = math.sqrt(sum((v[0] - e * v[1]) ** 2 for v in C.values()) * Dn / (Dn - 1)) / N if Dn > 1 else None
    brier = sum((r["y"] - r["a"]) ** 2 for r in rows) / N
    return {"n": N, "dates": Dn, "ask": round(100 * sum(r["a"] for r in rows) / N, 1),
            "hit": round(100 * sum(r["y"] for r in rows) / N, 1), "diff_pp": round(100 * e, 1),
            "se_pp": round(100 * se, 1) if se else None, "brier_ask": round(brier, 4)}


uq = {}
for l in L:
    if l["y"] is None or l["a"] is None or l["cls"] != "TAIL" or l["k"] != 1 or l["sp"] == "cbb":
        continue
    uq.setdefault((l["m"], l["s"]), l)
grp = collections.defaultdict(list)
for l in uq.values():
    grp["a90+" if l["a"] >= 0.90 else ("a85-90" if l["a"] >= 0.85 else "a<85")].append(l)
OUT["ind_tail_core5_by_band"] = {k: cse(v) for k, v in sorted(grp.items())}
uq2 = {}
for l in L:
    if l["y"] is None or l["a"] is None or l["cls"] != "TAIL" or l["sp"] == "cbb":
        continue
    uq2.setdefault((l["m"], l["s"]), l)
grp = collections.defaultdict(list)
for l in uq2.values():
    grp[("a90+" if l["a"] >= 0.90 else "a<90") + ("|IND" if l["k"] == 1 else "|SG")].append(l)
OUT["tail_core5_by_band_stage"] = {k: cse(v) for k, v in sorted(grp.items())}
# PROT YES by ask band (unique) for reference, Dec 26 and earlier
uq3 = {}
for l in L:
    if l["y"] is None or l["a"] is None or l["cls"] != "PROT_YES":
        continue
    uq3.setdefault((l["m"], l["s"]), l)
grp = collections.defaultdict(list)
for l in uq3.values():
    grp["<90" if l["a"] < 0.90 else "90-93" if l["a"] < 0.93 else "93-96" if l["a"] < 0.96 else "96+"].append(l)
OUT["prot_yes_by_band"] = {k: cse(v) for k, v in sorted(grp.items())}
# walk-forward curve slopes per region (median across dates)
sl = collections.defaultdict(list)
for d, b in FC["curves"].items():
    sl["<20x"].append(b[1]); sl["20-300x"].append(b[1] + b[2]); sl["300-3kx"].append(b[1] + b[2] + b[3]); sl["3kx+"].append(b[1] + b[2] + b[3] + b[4])
OUT["wf_slopes"] = {k: {"median": round(st.median(v), 3), "min": round(min(v), 3), "max": round(max(v), 3), "n_dates": len(v)} for k, v in sl.items()}
json.dump(OUT, open(os.path.join(D, "a6_out.json"), "w"), indent=1)
print(json.dumps(OUT, indent=1))
