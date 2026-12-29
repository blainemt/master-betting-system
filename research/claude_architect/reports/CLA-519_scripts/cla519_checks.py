"""CLA-519 robustness checks on the NBA and NCAAB crew -> tail-total cells (research only).

1. Expanding walk-forward by date within 2026-27 (fit logistic slope on earlier dates only, score later weeks).
2. Cyclic-shift placebo (step 1 .. 25 in date order; crew index moved to a different game).
3. Month-by-month sign.
4. NBA 2023-24 .. 2025-26: crew index vs team-adjusted total residual tails (no market close; existence check).
5. Points per SD of crew index on total minus close.
Holdout: every game dated 2026-12-27 or later is dropped.
"""
import json, math, statistics as st
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-519_scripts"
SEAL = "2026-12-27"


def rd(p):
    with open(p) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def logit_fit(xs, ys, iters=30):
    m = sum(ys) / len(ys)
    a = math.log(m / (1 - m)); b = 0.0
    for _ in range(iters):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in zip(xs, ys):
            p = 1 / (1 + math.exp(-(a + b * x)))
            w = p * (1 - p)
            ga += y - p; gb += (y - p) * x; haa += w; hab += w * x; hbb += w * x * x
        det = haa * hbb - hab * hab
        if det <= 1e-12:
            break
        a += (hbb * ga - hab * gb) / det; b += (haa * gb - hab * ga) / det
    return a, b


def lp(x, y):
    n = len(x); mx = sum(x) / n; sd = st.pstdev(x) or 1
    z = [(v - mx) / sd for v in x]; my = sum(y) / n
    b = sum(zi * (yi - my) for zi, yi in zip(z, y)) / sum(zi * zi for zi in z)
    s2 = sum((yi - my - b * zi) ** 2 for zi, yi in zip(z, y)) / (n - 2)
    return b, math.sqrt(s2 / sum(zi * zi for zi in z)), n


def wf(rows, key, f, start_frac=0.4, step_days=7):
    """rows sorted by date; train on all dates < cut, test next step_days; cut advances."""
    rows = sorted(rows, key=lambda r: r["d"])
    dates = sorted(set(r["d"] for r in rows))
    i0 = int(len(dates) * start_frac)
    cut_i = i0
    bb = bc = 0.0; n = 0; folds = better = 0; ylist = []
    while cut_i < len(dates):
        cut = dates[cut_i]
        end = dates[min(len(dates) - 1, cut_i + step_days - 1)]
        tr = [r for r in rows if r["d"] < cut]
        te = [r for r in rows if cut <= r["d"] <= end]
        cut_i += step_days
        if len(te) < 10 or len(tr) < 50:
            continue
        sd = st.pstdev([r[key] for r in tr]) or 1
        mu = sum(r[key] for r in tr) / len(tr)
        p0 = sum(f(r) for r in tr) / len(tr)
        a, b = logit_fit([(r[key] - mu) / sd for r in tr], [f(r) for r in tr])
        fb = fc = 0.0
        for r in te:
            y = f(r); pc = 1 / (1 + math.exp(-(a + b * (r[key] - mu) / sd)))
            fb += (y - p0) ** 2; fc += (y - pc) ** 2; ylist.append(y)
        bb += fb; bc += fc; n += len(te); folds += 1; better += 1 if fc < fb else 0
    if n == 0:
        return None
    diff = (bc - bb) / n
    return {"n_test": n, "folds": folds, "folds_crew_better": better, "brier_base": round(bb / n, 5),
            "brier_crew": round(bc / n, 5), "delta": round(diff, 5), "hit": round(sum(ylist) / n, 4)}


def placebo(rows, key, f, steps=25):
    rows = sorted(rows, key=lambda r: (r["d"], r["gid"]))
    xs = [r[key] for r in rows]; ys = [f(r) for r in rows]
    real = lp(xs, ys)[0]
    sh = []
    for s in range(1, steps + 1):
        sh.append(lp(xs[s:] + xs[:s], ys)[0])
    more = sum(1 for v in sh if abs(v) >= abs(real))
    return {"real": round(real, 4), "placebo_sd": round(st.pstdev(sh), 4), "placebo_abs_ge_real": more, "steps": steps}


def by_month(rows, key, f):
    out = {}
    g = defaultdict(list)
    for r in rows:
        g[r["d"][:7]].append(r)
    for m in sorted(g):
        if len(g[m]) >= 40:
            b, se, n = lp([r[key] for r in g[m]], [f(r) for r in g[m]])
            out[m] = {"slope": round(b, 4), "se": round(se, 4), "n": n}
    return out


res = {}
# ---------------- NBA 2026-27 with close
nba = [g for g in rd(R + "/CLA-148_scripts/nba_crew.jsonl") if g["d"] < SEAL]
feat = {g["id"]: g for g in rd(R + "/CLA-085_scripts/nba_feat.jsonl") if g["d"] < SEAL}
rows = []
for c in nba:
    if c["gid"] in feat and c["nmin"] >= 10:
        f_ = feat[c["gid"]]
        rows.append({"gid": c["gid"], "d": c["d"], "cw": c["cw"], "ct": c["ct"], "tot": f_["total"], "ou": f_["ou"], "tres": f_["tres"]})
cells = {
    "NO_Over_close+15": lambda r: 1 if r["tot"] < r["ou"] + 15 else 0,
    "NO_Over_close+20": lambda r: 1 if r["tot"] < r["ou"] + 20 else 0,
    "YES_Over_close-15": lambda r: 1 if r["tot"] > r["ou"] - 15 else 0,
    "YES_Over_close-20": lambda r: 1 if r["tot"] > r["ou"] - 20 else 0,
}
blk = {"n": len(rows), "date_range": [min(r["d"] for r in rows), max(r["d"] for r in rows)]}
b, se, n = lp([r["cw"] for r in rows], [r["tres"] for r in rows])
blk["points_total_minus_close_per_sd_cw"] = {"b": round(b, 3), "se": round(se, 3), "n": n}
for nm, f in cells.items():
    blk[nm] = {"walk_forward": wf(rows, "cw", f), "placebo": placebo(rows, "cw", f), "by_month": by_month(rows, "cw", f)}
res["NBA_2026"] = blk

# ---------------- NBA 2023-24 .. 2025-26 existence check on team-adjusted total residual (no close)
hist = [g for g in nba if g["d"] < "2026-09-01" and g["nmin"] >= 10]
blk = {"n": len(hist)}
q = sorted(g["et"] for g in hist)
hi = q[int(0.88 * len(q))]; lo = q[int(0.12 * len(q))]
blk["thresholds_et"] = [round(lo, 2), round(hi, 2)]
for nm, f in (("proxy_NO_Over_(et_below_88th_pct)", lambda g: 1 if g["et"] < hi else 0),
              ("proxy_YES_Over_(et_above_12th_pct)", lambda g: 1 if g["et"] > lo else 0)):
    by_season = {}
    for s in sorted(set(g["s"] for g in hist)):
        gs = [g for g in hist if g["s"] == s]
        bb, ss, nn = lp([g["cw"] for g in gs], [f(g) for g in gs])
        by_season[s] = {"slope": round(bb, 4), "se": round(ss, 4), "n": nn}
    bb, ss, nn = lp([g["cw"] for g in hist], [f(g) for g in hist])
    blk[nm] = {"pooled": {"slope": round(bb, 4), "se": round(ss, 4), "n": nn}, "by_season": by_season}
bb, ss, nn = lp([g["cw"] for g in hist], [g["et"] for g in hist])
blk["points_et_per_sd_cw"] = {"b": round(bb, 3), "se": round(ss, 3), "n": nn}
res["NBA_hist_proxy"] = blk

# ---------------- NCAAB 2026-27
nc = [g for g in rd(R + "/CLA-148_scripts/ncaab_crew.jsonl") if g["d"] < SEAL]
f61 = {g["id"]: g for g in rd(R + "/CLA-061_scripts/feat.jsonl") if g["day"] < SEAL and g.get("ou") is not None}
rows = []
for c in nc:
    if c["gid"] in f61 and c["nmin"] >= 5 and c.get("nh", 0) >= 3 and c.get("na", 0) >= 3:
        f_ = f61[c["gid"]]
        rows.append({"gid": c["gid"], "d": c["d"], "cw": c["cw"], "tot": f_["tot"], "ou": f_["ou"], "tres": f_["tres"], "ot": f_.get("ot")})
blk = {"n": len(rows), "date_range": [min(r["d"] for r in rows), max(r["d"] for r in rows)]}
b, se, n = lp([r["cw"] for r in rows], [r["tres"] for r in rows])
blk["points_total_minus_close_per_sd_cw"] = {"b": round(b, 3), "se": round(se, 3), "n": n}
for nm, f in cells.items():
    blk[nm] = {"walk_forward": wf(rows, "cw", f), "placebo": placebo(rows, "cw", f), "by_month": by_month(rows, "cw", f)}
# without overtime games (mechanism check: overtime adds points independent of whistle)
nr = [r for r in rows if not r["ot"]]
b, se, n = lp([r["cw"] for r in nr], [1 if r["tot"] > r["ou"] - 20 else 0 for r in nr])
blk["YES_Over_close-20_no_OT"] = {"slope": round(b, 4), "se": round(se, 4), "n": n}
res["NCAAB_2026"] = blk

with open(OUT + "/checks.json", "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps(res, indent=1))
