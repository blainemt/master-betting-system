"""CLA-639 p2: robustness of the live-share fill markup (leave-one-date-out, per-date view)."""
import json, math, collections
import numpy as np

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-639_scripts/"
F = [json.loads(l) for l in open(OUT + "fills639.jsonl")]
cols = ["lnF", "knee", "live_share"]


def b_of(rs):
    X = np.array([[1.0] + [r[c] for c in cols] for r in rs])
    y = np.array([r["lm"] for r in rs])
    return np.linalg.lstsq(X, y, rcond=None)[0]

dates = sorted(set(r["date"] for r in F))
bs = []
out = {"loo": []}
for d in dates:
    b = b_of([r for r in F if r["date"] != d])
    bs.append(b[3])
    out["loo"].append([d, round(float(b[3]), 3)])
bs = np.array(bs)
n = len(bs)
out["jack_se"] = round(float(math.sqrt((n - 1) / n * ((bs - bs.mean()) ** 2).sum())), 3)
out["b_full"] = round(float(b_of(F)[3]), 3)
out["live_by_date"] = []
for d in dates:
    s = [r for r in F if r["date"] == d and r["any_live"]]
    if s:
        out["live_by_date"].append({"d": d, "n": len(s), "mean_live_share": round(float(np.mean([r["live_share"] for r in s])), 2),
                                    "median_F": round(float(np.median([r["F"] for r in s])), 0),
                                    "mean_lm": round(float(np.mean([r["lm"] for r in s])), 3),
                                    "mean_prot": round(float(np.mean([r["prot"] for r in s])), 2)})
# within-date contrast: live vs not-live tickets on the same date, residual of base curve
X = np.array([[1.0, r["lnF"], r["knee"]] for r in F])
b0 = np.linalg.lstsq(X, np.array([r["lm"] for r in F]), rcond=None)[0]
for r in F:
    r["res"] = r["lm"] - (b0[0] + b0[1] * r["lnF"] + b0[2] * r["knee"])
wd = []
for d in dates:
    a = [r["res"] for r in F if r["date"] == d and r["any_live"]]
    c = [r["res"] for r in F if r["date"] == d and not r["any_live"]]
    if a and c:
        wd.append([d, len(a), len(c), round(float(np.mean(a) - np.mean(c)), 3)])
out["within_date_live_minus_pre"] = wd
diffs = np.array([w[3] for w in wd])
out["within_date_mean"] = round(float(diffs.mean()), 3) if len(diffs) else None
out["within_date_se"] = round(float(diffs.std(ddof=1) / math.sqrt(len(diffs))), 3) if len(diffs) > 1 else None
# controlling for Protected share, which is window-confounded (CLA-582)
cols2 = ["lnF", "knee", "live_share", "prot"]
X2 = np.array([[1.0] + [r[c] for c in cols2] for r in F])
out["with_prot_b"] = np.linalg.lstsq(X2, np.array([r["lm"] for r in F]), rcond=None)[0].round(3).tolist()
json.dump(out, open(OUT + "p2_out.json", "w"), indent=1)
print(json.dumps(out, indent=1))
