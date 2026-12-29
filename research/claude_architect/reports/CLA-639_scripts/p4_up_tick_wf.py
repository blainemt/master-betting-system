"""CLA-639 p4: is 'last Kalshi change was an up-tick toward our side' (px_up) a stable leg signal?
Walk-forward offset logit on logit(mid) with one indicator, refit per test date on strictly earlier dates.
Also date-third splits. NBA+NHL pre-tip placed legs (pf.jsonl)."""
import json, math, collections

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-639_scripts/"
rows = [json.loads(l) for l in open(R + "CLA-209_scripts/pf.jsonl")]
rows = [r for r in rows if r.get("y") in (0, 1) and r.get("mid") and 0.02 < r["mid"] < 0.995
        and r["ttip"] is not None and r["ttip"] > 0 and r["sport"] in ("nba", "nhl")]


def lg(p):
    return math.log(p / (1 - p))


def sig(x):
    return 1 / (1 + math.exp(-x))


def fit_offset(rs, feat):
    a = 0.0; b = 0.0
    for _ in range(50):
        g = [0.0, 0.0]; H = [[0.0, 0.0], [0.0, 0.0]]
        for r in rs:
            x = feat(r)
            p = sig(lg(r["mid"]) + a + b * x)
            w = p * (1 - p)
            e = r["y"] - p
            g[0] += e; g[1] += e * x
            H[0][0] += w; H[0][1] += w * x; H[1][1] += w * x * x
        H[1][0] = H[0][1]
        det = H[0][0] * H[1][1] - H[0][1] ** 2 + 1e-9
        da = (H[1][1] * g[0] - H[0][1] * g[1]) / det
        db = (H[0][0] * g[1] - H[0][1] * g[0]) / det
        a += da; b += db
        if abs(da) + abs(db) < 1e-8:
            break
    return a, b

feat = lambda r: 1.0 if r["kind"] == "px_up" else 0.0
dates = sorted(set(r["d"] for r in rows))
out = {"n": len(rows), "dates": len(dates)}
# thirds
k = len(dates) // 3
for i, ds in enumerate((dates[:k], dates[k:2 * k], dates[2 * k:])):
    s = [r for r in rows if r["d"] in ds]
    up = [r["y"] - r["mid"] for r in s if feat(r)]
    other = [r["y"] - r["mid"] for r in s if not feat(r)]
    out["third_%d" % i] = {"dates": [ds[0], ds[-1]], "up_n": len(up), "up_pp": round(100 * sum(up) / len(up), 2) if up else None,
                           "other_n": len(other), "other_pp": round(100 * sum(other) / len(other), 2) if other else None}
# walk-forward from the 5th date
bm = bn = 0.0; nt = 0; per = []
for i, d in enumerate(dates):
    if i < 4:
        continue
    tr = [r for r in rows if r["d"] < d]
    te = [r for r in rows if r["d"] == d]
    a, b = fit_offset(tr, feat)
    s_m = sum((r["y"] - r["mid"]) ** 2 for r in te)
    s_n = sum((r["y"] - sig(lg(r["mid"]) + a + b * feat(r))) ** 2 for r in te)
    bm += s_m; bn += s_n; nt += len(te)
    per.append([d, len(te), round(a, 3), round(b, 3), round((s_n - s_m) / len(te) * 1e4, 2)])
diffs = [p[4] for p in per]
m = sum(diffs) / len(diffs)
se = math.sqrt(sum((x - m) ** 2 for x in diffs) / (len(diffs) - 1) / len(diffs))
out["wf"] = {"n_test": nt, "brier_mid": round(bm / nt, 5), "brier_new": round(bn / nt, 5),
             "d_e4": round((bn - bm) / nt * 1e4, 2), "mean_day_d_e4": round(m, 2), "se_day": round(se, 2),
             "days_better": sum(1 for x in diffs if x < 0), "days": len(diffs), "per_day": per}
# by class: floors vs ceilings
for c in ("floor", "ceil"):
    s = [r for r in rows if r["c"] == c]
    up = [r["y"] - r["mid"] for r in s if feat(r)]
    dn = [r["y"] - r["mid"] for r in s if r["kind"] == "px_dn"]
    out["class_" + c] = {"up_n": len(up), "up_pp": round(100 * sum(up) / max(1, len(up)), 2),
                         "dn_n": len(dn), "dn_pp": round(100 * sum(dn) / max(1, len(dn)), 2)}
json.dump(out, open(OUT + "p4_out.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "wf"}, indent=1))
print(json.dumps({k: v for k, v in out["wf"].items() if k != "per_day"}))
