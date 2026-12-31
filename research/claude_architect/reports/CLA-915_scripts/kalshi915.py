#!/usr/bin/env python3
"""CLA-915 pass 4, part 2.
(a) Kalshi NHL points legs (CLA-781 tracker universe, pre-tip mid) joined to the as-of blocked share:
    does f_blk add anything to the mid on 90%+ legs, YES floors and NO ceilings?
(b) Player-level permutation placebo for the forwards tilt (between-player component shuffled).
Inputs are JSON/JSONL extracts only. Rows dated 2026-12-27 or later are dropped.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "..")
SEAL = "2026-12-27"
rng = np.random.default_rng(9150)
tok = json.load(open(os.path.join(R, "CLA-436_scripts", "boxtok.json")))
feat = {}
for l in open(os.path.join(R, "CLA-520_scripts", "nhl_j520.jsonl")):
    r = json.loads(l)
    if r["pd"] < SEAL:
        feat[(r["pd"], int(r["p"]))] = (r["f_blk"], r["grp"], r["n"], r["q"][0], r["q"][1])
for l in open(os.path.join(R, "CLA-520_scripts", "nhl_d26.jsonl")):
    r = json.loads(l)
    if r["d"] < SEAL and r.get("fb") is not None:
        feat[(r["d"], int(r["p"]))] = (r["fb"], r["grp"], r["n"], r.get("q1"), r.get("q2"))

legs, miss_tok, miss_feat, tot = [], 0, 0, 0
for l in open(os.path.join(R, "CLA-781_scripts", "g781.jsonl")):
    r = json.loads(l)
    if r.get("s") != "nhl" or r["d"] >= SEAL or r.get("m") is None or r.get("y") is None:
        continue
    tot += 1
    t = r["l"].split(":")[0].split("-")
    pid = tok.get(t[2]) if len(t) >= 3 else None
    if pid is None:
        miss_tok += 1
        continue
    f = feat.get((r["d"], int(pid)))
    if f is None:
        miss_feat += 1
        continue
    legs.append({"d": r["d"], "pid": int(pid), "side": r["side"], "thr": r["thr"], "m": r["m"], "a": r.get("a1"),
                 "y": r["y"], "cls": r.get("cls"), "fb": f[0], "grp": f[1], "n": f[2], "V": r.get("V")})
print("nhl legs", tot, "no token", miss_tok, "no feature", miss_feat, "joined", len(legs))
out = {"n_nhl_legs": tot, "no_token": miss_tok, "no_feature": miss_feat, "joined": len(legs)}
d = np.array([x["d"] for x in legs]); m = np.array([x["m"] for x in legs], float)
y = np.array([x["y"] for x in legs], float); fbv = np.array([x["fb"] for x in legs], float)
side = np.array([x["side"] for x in legs]); grp = np.array([x["grp"] for x in legs])
thr = np.array([x["thr"] for x in legs], float)
sgn = np.where(side == "yes", 1.0, -1.0)
print("dates", sorted(set(d))[0], sorted(set(d))[-1], len(set(d)), "sides", {s: int((side == s).sum()) for s in set(side)})
out["dates"] = [sorted(set(d))[0], sorted(set(d))[-1], len(set(d))]


def cl_slope(mask):
    if mask.sum() < 30:
        return None
    x = (fbv[mask] - fbv[mask].mean()) * sgn[mask]
    r = y[mask] - m[mask]
    B = float((x * r).sum() / (x * x).sum())
    u, inv = np.unique(d[mask], return_inverse=True)
    s = np.bincount(inv, weights=x * (r - r.mean()))
    se = math.sqrt(len(u) / (len(u) - 1) * float((s ** 2).sum())) / float((x * x).sum())
    return {"n": int(mask.sum()), "dates": len(u), "hit": round(float(y[mask].mean()), 4),
            "mean_mid": round(float(m[mask].mean()), 4), "gap_pp": round(100 * float(r.mean()), 2),
            "brier_mid": round(float(((m[mask] - y[mask]) ** 2).mean()), 5),
            "slope_signed": round(B, 3), "se": round(se, 3), "t": round(B / se, 2) if se else None}


def terc(mask):
    o = {}
    for nm, b in (("T1_lo_blk", fbv < 0.185), ("T2", (fbv >= 0.185) & (fbv < 0.25)), ("T3_hi_blk", fbv >= 0.25)):
        mm = mask & b
        o[nm] = {"n": int(mm.sum()), "hit": round(float(y[mm].mean()), 4) if mm.sum() else None,
                 "mean_mid": round(float(m[mm].mean()), 4) if mm.sum() else None}
    return o


res = {}
F = grp == "F"
for nm, mk in (("ALL legs", np.ones(len(legs), bool)), ("F legs", F), ("D legs", ~F),
               ("F YES", F & (side == "yes")), ("F NO", F & (side == "no")),
               ("ALL mid>=0.90", m >= 0.90), ("F mid>=0.90", F & (m >= 0.90)),
               ("F NO mid>=0.90", F & (side == "no") & (m >= 0.90)), ("F YES mid>=0.90", F & (side == "yes") & (m >= 0.90)),
               ("D NO mid>=0.90", (~F) & (side == "no") & (m >= 0.90)),
               ("F NO mid 0.85-0.90", F & (side == "no") & (m >= 0.85) & (m < 0.90)),
               ("F mid>=0.96", F & (m >= 0.96))):
    s = cl_slope(mk)
    res[nm] = {"stat": s, "terciles_fixed_cuts": terc(mk)}
    print(nm, json.dumps(s), json.dumps(terc(mk)))
out["kalshi_points"] = res

# expanding walk-forward, mid as offset, signed blocked share as the single added feature (forwards)
def sig(z):
    return 1 / (1 + np.exp(-z))


def fit1(x, yy, off):
    b = np.zeros(2)
    X = np.c_[np.ones(len(x)), x]
    for _ in range(30):
        mu = sig(X @ b + off)
        W = mu * (1 - mu) + 1e-9
        H = X.T @ (X * W[:, None]) + 1e-6 * np.eye(2)
        st = np.linalg.solve(H, X.T @ (yy - mu))
        b += st
    return b


lm = np.log(np.clip(m, 1e-4, 1 - 1e-4) / (1 - np.clip(m, 1e-4, 1 - 1e-4)))
ds = sorted(set(d))
wf = {}
for nm, base in (("F", F), ("ALL", np.ones(len(legs), bool))):
    pm = np.full(len(legs), np.nan)
    cs = []
    for i, t in enumerate(ds):
        if i < 4:
            continue
        tr = base & (d < t); te = base & (d == t)
        if te.sum() == 0 or tr.sum() < 200:
            continue
        mu0 = fbv[tr].mean()
        b = fit1((fbv[tr] - mu0) * sgn[tr], y[tr], lm[tr])
        pm[te] = sig(b[0] + b[1] * (fbv[te] - mu0) * sgn[te] + lm[te])
        cs.append(float(b[1]))
    ok = ~np.isnan(pm)
    for lab, sl in (("all", ok), ("mid>=0.90", ok & (m >= 0.90)), ("NO mid>=0.90", ok & (m >= 0.90) & (side == "no"))):
        if sl.sum() < 20:
            continue
        dd = (pm[sl] - y[sl]) ** 2 - (m[sl] - y[sl]) ** 2
        u, inv = np.unique(d[sl], return_inverse=True)
        s = np.bincount(inv, weights=dd - dd.mean())
        se = math.sqrt(len(u) / (len(u) - 1) * float((s ** 2).sum())) / len(dd)
        wf["%s|%s" % (nm, lab)] = {"n": int(sl.sum()), "dates": len(u), "brier_mid": round(float(((m[sl] - y[sl]) ** 2).mean()), 5),
                                   "brier_model": round(float(((pm[sl] - y[sl]) ** 2).mean()), 5),
                                   "dB_e5": round(float(dd.mean()) * 1e5, 1), "se_e5": round(se * 1e5, 1),
                                   "t": round(float(dd.mean()) / se, 2) if se else None,
                                   "coef_min": round(min(cs), 3), "coef_max": round(max(cs), 3)}
out["kalshi_wf_mid_offset"] = wf
print("\nmid-offset WF:", json.dumps(wf, indent=1))

# (b) player-level permutation placebo on the production panel (forwards)
rows = [json.loads(l) for l in open(os.path.join(R, "CLA-520_scripts", "nhl_j520.jsonl"))]
rows = [r for r in rows if r["pd"] < SEAL and r.get("mt", True) and r["grp"] == "F"]
rows.sort(key=lambda r: (r["pd"], r["g"], r["p"]))
pdv = np.array([r["pd"] for r in rows]); pidv = np.array([r["p"] for r in rows])
Y = np.array([r["y"][:2] for r in rows], float); Q = np.array([r["q"][:2] for r in rows], float)
fb0 = np.array([r["f_blk"] for r in rows], float)
tdates = [t for t in sorted(set(pdv)) if t >= "2026-11-15"]
up, pinv = np.unique(pidv, return_inverse=True)
pbar = np.bincount(pinv, weights=fb0) / np.bincount(pinv)
within = fb0 - pbar[pinv]


def wf(fvec, k, h=0.5):
    tot, n = 0.0, 0
    for t in tdates:
        tr = pdv < t; te = pdv == t
        if te.sum() == 0:
            continue
        mu0 = fvec[tr].mean(); x = fvec[tr] - mu0
        B = (x * (Y[tr, k] - Q[tr, k])).sum() / (x * x).sum()
        pt = np.clip(Q[te, k] + h * B * (fvec[te] - mu0), 0.005, 0.995)
        tot += float(((pt - Y[te, k]) ** 2 - (Q[te, k] - Y[te, k]) ** 2).sum()); n += int(te.sum())
    return tot / n


perm = {}
for k in (0, 1):
    obs = wf(fb0, k)
    obs_between = wf(pbar[pinv], k)
    obs_within = wf(within, k)
    null = np.array([wf(pbar[rng.permutation(len(up))][pinv] + within, k) for _ in range(300)])
    perm["k%d" % (k + 1)] = {"obs_e5": round(obs * 1e5, 2), "obs_between_only_e5": round(obs_between * 1e5, 2),
                             "obs_within_only_e5": round(obs_within * 1e5, 2),
                             "null_mean_e5": round(float(null.mean()) * 1e5, 2), "null_sd_e5": round(float(null.std()) * 1e5, 2),
                             "p_one_sided": round(float((null <= obs).mean()), 4), "nperm": 300, "players": len(up)}
out["player_perm"] = perm
print("\nplayer-level permutation:", json.dumps(perm))
json.dump(out, open(os.path.join(HERE, "res_kalshi915.json"), "w"), indent=1)
