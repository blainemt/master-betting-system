"""CLA-368 extras, all computed from ./out/date_level.jsonl and the ledger (no new sampling):

1. SAFEST minus RANDOM paired by date (date-clustered t).
2. Date-weight sensitivity: weight each date by its number of distinct sampled tickets
   (the 'where possible' reading: a date with only 4 possible tickets should not count as 2,000).
3. Break-even payout multiple per rule and split.
4. Sampled vs closed-form for RANDOM.
5. Per-leg ratio reconciliation (ticket multiple vs leg ratio to the power k).
6. Share of dates with a losing ticket book, best and worst date.
"""
import collections
import json
import math
import os

import numpy as np

import cla368_lib as L

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
rows = [json.loads(l) for l in open(os.path.join(OUT, "date_level.jsonl"))]
exact = {(d["pool"], d["size"], d["date"]): d
         for d in (json.loads(l) for l in open(os.path.join(OUT, "exact_random.jsonl")))}
by = collections.defaultdict(dict)
for d in rows:
    by[(d["pool"], d["size"], d["sel"])][d["date"]] = d
res = {}


def mt(v):
    v = np.asarray(v, dtype=float)
    if len(v) < 2:
        return (float(v.mean()) if len(v) else float("nan")), float("nan"), len(v)
    m = float(v.mean())
    se = float(v.std(ddof=1) / math.sqrt(len(v)))
    return m, (m / se if se > 0 else float("nan")), len(v)


# 1. SAFEST minus RANDOM, paired by date, headline cell (per-leg fee, haircut 1.00) and no fee
contr = []
for pool in L.POOLS:
    for size in L.SIZES:
        a, b = by[(pool, size, "SAFEST")], by[(pool, size, "RANDOM")]
        for split in L.SPLITS + ("all",):
            ds = [d for d in a if d in b and (split == "all" or L.split_of(d) == split)]
            if not ds:
                continue
            for key in ("x_leg", "x_nofee"):
                diff = [a[d][key] / a[d]["n"] - b[d][key] / b[d]["n"] for d in ds]
                m, t, n = mt(diff)
                contr.append({"pool": pool, "size": size, "split": split, "cell": key, "dates": n,
                              "safest_minus_random": m, "t": t})
res["safest_minus_random"] = contr

# 2. date-weight sensitivity (weights = distinct sampled tickets), headline cell
sens = []
for (pool, size, sel), dd in by.items():
    for split in L.SPLITS + ("all",):
        ds = [d for d in dd if split == "all" or L.split_of(d) == split]
        if not ds:
            continue
        w = {d: float(dd[d]["n_distinct"]) for d in ds}
        s = {d: dd[d]["x_leg"] / dd[d]["n"] * w[d] for d in ds}
        m, se, G, N = L.date_cluster_from_sums(s, w)
        sens.append({"pool": pool, "size": size, "selection": sel, "split": split, "dates": G,
                     "distinct_tickets": N, "mean": m - 1.0, "se": se, "t": L.tstat(m - 1.0, se),
                     "share_dates_all_2000_distinct": float(np.mean([dd[d]["n_distinct"] >= 1990 for d in ds])),
                     "median_distinct": float(np.median([dd[d]["n_distinct"] for d in ds]))})
res["dedup_weight"] = sens

# 3. break-even payout multiple, 4. sampled vs exact, 6. date dispersion
be = []
for (pool, size, sel), dd in by.items():
    for split in L.SPLITS + ("all",):
        ds = [d for d in dd if split == "all" or L.split_of(d) == split]
        if not ds:
            continue
        xl = np.array([dd[d]["x_leg"] / dd[d]["n"] for d in ds])
        xn = np.array([dd[d]["x_nofee"] / dd[d]["n"] for d in ds])
        row = {"pool": pool, "size": size, "selection": sel, "split": split, "dates": len(ds),
               "gross_nofee": float(xn.mean()), "gross_legfee": float(xl.mean()),
               "breakeven_haircut_nofee": float(1.0 / xn.mean()) if xn.mean() > 0 else float("nan"),
               "breakeven_haircut_legfee": float(1.0 / xl.mean()) if xl.mean() > 0 else float("nan"),
               "share_dates_losing_legfee": float((xl < 1.0).mean()),
               "worst_date_legfee": float(xl.min() - 1.0), "best_date_legfee": float(xl.max() - 1.0),
               "sd_date_legfee": float(xl.std(ddof=1)) if len(xl) > 1 else float("nan"),
               "win_rate": float(np.mean([dd[d]["win"] / dd[d]["n"] for d in ds])),
               "fair_prob": float(np.mean([dd[d]["pa"] / dd[d]["n"] for d in ds])),
               "payout_multiple": float(np.mean([dd[d]["mult"] / dd[d]["n"] for d in ds]))}
        if sel == "RANDOM":
            row["exact_nofee"] = float(np.mean([exact[(pool, size, d)]["exact_nofee"] for d in ds]))
            row["exact_legfee"] = float(np.mean([exact[(pool, size, d)]["exact_leg"] for d in ds]))
        be.append(row)
res["rule_summary"] = be

# 5. per-leg ratio reconciliation from leg calibration
lt = json.load(open(os.path.join(OUT, "leg_calibration.json")))
rec = []
for d in lt:
    if d["group"] == "pool":
        r = 1.0 + d["ratio_m1"]
        rec.append({"pool": d["key"], "split": d["split"], "leg_ratio": r, "leg_ratio_t": d["ratio_t"],
                    "r3": r ** 3 - 1, "r5": r ** 5 - 1, "r8": r ** 8 - 1})
res["leg_ratio"] = rec

with open(os.path.join(OUT, "extras.json"), "w") as f:
    json.dump(res, f, indent=0)

P = lambda x, p=3: "nan" if (isinstance(x, float) and math.isnan(x)) else ("%+." + str(p) + "f") % x
print("== SAFEST minus RANDOM (per-leg fee cell), main pools")
for c in contr:
    if c["cell"] == "x_leg" and c["pool"] in ("ALL", "TIGHT5", "TIGHT2", "ML_T5", "PLAYER", "NO_NCAAB_T5"):
        print(c["pool"], c["size"], c["split"], c["dates"], P(c["safest_minus_random"]), P(c["t"], 2))
ts = [c["t"] for c in contr if c["cell"] == "x_leg" and not math.isnan(c["t"])]
print("contrast cells", len(ts), "t>=2:", sum(t >= 2 for t in ts), "t<=-2:", sum(t <= -2 for t in ts), "max", max(ts), "min", min(ts))
print("== dedup-weight sensitivity, headline cell")
for s in sens:
    if s["pool"] in ("ALL", "TIGHT5") and s["selection"] != "RANDOM_LEGW":
        print(s["pool"], s["size"], s["selection"], s["split"], s["dates"], s["distinct_tickets"], P(s["mean"]), P(s["t"], 2),
              "share full %.2f med distinct %.0f" % (s["share_dates_all_2000_distinct"], s["median_distinct"]))
ts = [s for s in sens if not math.isnan(s["t"])]
print("dedup cells", len(ts), "mean>0:", sum(s["mean"] > 0 for s in ts), "t>=2:", sum(s["t"] >= 2 for s in ts), "max t %.2f" % max(s["t"] for s in ts))
for sp in L.SPLITS:
    q = [s for s in ts if s["split"] == sp]
    print("  ", sp, len(q), "mean>0:", sum(s["mean"] > 0 for s in q), "t>=2:", sum(s["t"] >= 2 for s in q), "max t %.2f" % max(s["t"] for s in q))
print("== rule summary, main pools")
for b in be:
    if b["pool"] in ("ALL", "TIGHT5") and b["selection"] != "RANDOM_LEGW":
        print(b["pool"], b["size"], b["selection"], b["split"], b["dates"], "win %.3f fair %.3f mult %.2f gross nofee %.3f legfee %.3f BE nofee %.3f legfee %.3f losing-date share %.2f worst %s best %s" % (
            b["win_rate"], b["fair_prob"], b["payout_multiple"], b["gross_nofee"], b["gross_legfee"], b["breakeven_haircut_nofee"],
            b["breakeven_haircut_legfee"], b["share_dates_losing_legfee"], P(b["worst_date_legfee"], 2), P(b["best_date_legfee"], 2)),
            ("exact nofee %.3f legfee %.3f" % (b["exact_nofee"], b["exact_legfee"])) if "exact_nofee" in b else "")
print("== leg ratio")
for r in rec:
    if r["pool"] in ("ALL", "TIGHT5", "TIGHT2", "ML_T5", "PLAYER", "PL_YES", "NO_NCAAB_T5"):
        print(r["pool"], r["split"], "ratio %.4f t %s r3 %s r5 %s r8 %s" % (r["leg_ratio"], P(r["leg_ratio_t"], 2), P(r["r3"]), P(r["r5"]), P(r["r8"])))
