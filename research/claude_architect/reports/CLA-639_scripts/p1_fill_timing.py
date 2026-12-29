"""CLA-639 p1: does the RFQ fill markup depend on timing or live state?

Inputs (read-only JSONL extracts, no databases):
  CLA-582_scripts/fx.jsonl   223 priced real combo fills, Dec 1-26 (lm = ln(fill price / product of asks))
  CLA-461_scripts/tl3.jsonl  18,336 graded ticket-legs with phase (ph) and minutes to tip at placement (mtt)
Output: CLA-639_scripts/fills639.jsonl and p1_out.json
Method: OLS with date-clustered sandwich (D/(D-1)); walk-forward fit Dec 1-16 (T), score Dec 17-26 (V).
"""
import json, math, collections
import numpy as np

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-639_scripts/"


def rows(p):
    with open(R + p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


tl = collections.defaultdict(list)
for r in rows("CLA-461_scripts/tl3.jsonl"):
    tl[r["tk"]].append(r)

fills = []
for r in rows("CLA-582_scripts/fx.jsonl"):
    legs = tl.get(r["mve"].split("-")[0], [])
    n = len(legs)
    ph = collections.Counter(x["ph"] for x in legs)
    mtts = [x["mtt"] for x in legs if x.get("mtt") is not None]
    pre_mtts = [m for m in mtts if m > 0]
    rec = dict(r)
    rec.update({
        "nl": n,
        "live_share": (ph["live"] + ph["tipping"]) / n if n else None,
        "any_live": 1 if (ph["live"] + ph["tipping"]) > 0 else 0,
        "unk_share": ph["unknown"] / n if n else None,
        "mtt_cov": len(mtts) / n if n else 0,
        "min_mtt": min(pre_mtts) if pre_mtts else None,
        "max_mtt": max(pre_mtts) if pre_mtts else None,
        "med_mtt": float(np.median(pre_mtts)) if pre_mtts else None,
    })
    rec["knee"] = max(0.0, r["lnF"] - math.log(300))
    # hours from placement to the first pre-game start on the ticket
    rec["h_first"] = rec["min_mtt"] / 60 if rec["min_mtt"] is not None else None
    rec["lh_first"] = math.log1p(rec["h_first"]) if rec["h_first"] is not None else None
    rec["span_h"] = (rec["max_mtt"] - rec["min_mtt"]) / 60 if rec["min_mtt"] is not None else None
    fills.append(rec)

with open(OUT + "fills639.jsonl", "w") as f:
    for r in fills:
        f.write(json.dumps(r) + "\n")


def ols(X, y):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b


def fit(rs, cols):
    X = np.array([[1.0] + [r[c] for c in cols] for r in rs])
    y = np.array([r["lm"] for r in rs])
    b = ols(X, y)
    e = y - X @ b
    XtXi = np.linalg.pinv(X.T @ X)
    groups = collections.defaultdict(list)
    for i, r in enumerate(rs):
        groups[r["date"]].append(i)
    D = len(groups)
    meat = np.zeros((X.shape[1], X.shape[1]))
    for idx in groups.values():
        s = X[idx].T @ e[idx]
        meat += np.outer(s, s)
    V = XtXi @ meat @ XtXi * D / (D - 1)
    se = np.sqrt(np.diag(V))
    return {"cols": ["1"] + cols, "b": b.round(4).tolist(), "se": se.round(4).tolist(),
            "t": (b / se).round(2).tolist(), "n": len(rs), "D": D}


def wf(rs, cols, base_cols):
    T = [r for r in rs if r["w"] == "T"]
    V = [r for r in rs if r["w"] == "V"]
    out = {}
    errs = {}
    for name, cc in (("base", base_cols), ("new", cols)):
        X = np.array([[1.0] + [r[c] for c in cc] for r in T])
        b = ols(X, np.array([r["lm"] for r in T]))
        Xv = np.array([[1.0] + [r[c] for c in cc] for r in V])
        e = np.array([r["lm"] for r in V]) - Xv @ b
        errs[name] = np.abs(e)
        out[name + "_mae"] = round(float(np.mean(np.abs(e))), 4)
        out[name + "_b"] = b.round(4).tolist()
    d = errs["new"] - errs["base"]
    g = collections.defaultdict(list)
    for i, r in enumerate(V):
        g[r["date"]].append(d[i])
    D = len(g)
    sums = np.array([sum(v) for v in g.values()])
    mean = d.mean()
    se = math.sqrt(D / (D - 1) * sum((s - mean * len(v)) ** 2 for s, v in zip(sums, g.values()))) / len(d)
    out.update({"dMAE": round(float(mean), 4), "se": round(se, 4), "z": round(float(mean / se), 2) if se else None,
                "nT": len(T), "nV": len(V), "days_better": int(sum(1 for v in g.values() if sum(v) < 0)), "days": D})
    return out


res = {}
full = [r for r in fills if r["live_share"] is not None]
res["n_fills"] = len(fills)
res["phase_profile"] = {
    "any_live": sum(r["any_live"] for r in fills),
    "all_unknown": sum(1 for r in fills if r["unk_share"] == 1),
    "h_first_known": sum(1 for r in fills if r["h_first"] is not None),
}
res["any_live_by_window"] = {w: [sum(1 for r in fills if r["w"] == w and r["any_live"]), sum(1 for r in fills if r["w"] == w)] for w in ("T", "V")}

base = ["lnF", "knee"]
res["K0"] = fit(full, base)
res["K1_live_share"] = fit(full, base + ["live_share"])
res["K2_any_live"] = fit(full, base + ["any_live"])
tm = [r for r in full if r["h_first"] is not None]
res["n_timed"] = len(tm)
res["K0_timed"] = fit(tm, base)
res["K3_lh_first"] = fit(tm, base + ["lh_first"])
res["K4_span"] = fit(tm, base + ["lh_first", "span_h"])
res["K5_all"] = fit(tm, base + ["lh_first", "live_share"])
res["WF_live_share"] = wf(full, base + ["live_share"], base)
res["WF_any_live"] = wf(full, base + ["any_live"], base)
res["WF_lh_first"] = wf(tm, base + ["lh_first"], base)

# descriptive: markup residual of K0 by hours-to-first-start band and by live
b0 = np.array(res["K0"]["b"])
for r in full:
    r["res0"] = r["lm"] - (b0[0] + b0[1] * r["lnF"] + b0[2] * r["knee"])
bands = [(-1e9, 0.0001, "in_play_first"), (0.0001, 1, "0-1h"), (1, 3, "1-3h"), (3, 6, "3-6h"), (6, 1e9, "6h+")]
tab = []
for lo, hi, name in bands:
    s = [r for r in full if r["h_first"] is not None and lo <= r["h_first"] < hi]
    if s:
        tab.append({"band": name, "n": len(s), "mean_res": round(float(np.mean([x["res0"] for x in s])), 4),
                    "median_F": round(float(np.median([x["F"] for x in s])), 1)})
s = [r for r in full if r["h_first"] is None]
tab.append({"band": "no_pre_mtt", "n": len(s), "mean_res": round(float(np.mean([x["res0"] for x in s])), 4) if s else None})
res["res_by_band"] = tab
for k in (0, 1):
    s = [r for r in full if r["any_live"] == k]
    res["res_any_live_%d" % k] = {"n": len(s), "mean_res": round(float(np.mean([x["res0"] for x in s])), 4),
                                  "median_F": round(float(np.median([x["F"] for x in s])), 1)}
json.dump(res, open(OUT + "p1_out.json", "w"), indent=1)
print(json.dumps(res, indent=1))
