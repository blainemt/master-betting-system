#!/usr/bin/env python3
"""CLA-915 pass 4, part 3: robustness of lead L915-1 (forwards' blocked share vs Kalshi points NO
ceilings at mid >= 0.90) and an anchor/drift split of the tilt on the production SOG panel.
JSON/JSONL extracts only; rows dated 2026-12-27 or later dropped."""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "..")
SEAL = "2026-12-27"
C1, C2 = 0.185, 0.25          # fixed tercile cuts frozen by CLA-520 (forwards)
rng = np.random.default_rng(91500)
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
L = []
for l in open(os.path.join(R, "CLA-781_scripts", "g781.jsonl")):
    r = json.loads(l)
    if r.get("s") != "nhl" or r["d"] >= SEAL or r.get("m") is None or r.get("y") is None or r["side"] != "no":
        continue
    t = r["l"].split(":")[0].split("-")
    pid = tok.get(t[2]) if len(t) >= 3 else None
    f = feat.get((r["d"], int(pid))) if pid is not None else None
    if f is None or f[1] != "F":
        continue
    L.append((r["d"], int(pid), t[1], float(r["thr"]), float(r["m"]), float(r["a1"]) if r.get("a1") is not None else np.nan,
              float(r["y"]), f[0], f[3] if f[3] is not None else np.nan, f[2]))
d = np.array([x[0] for x in L]); pid = np.array([x[1] for x in L]); gk = np.array([x[2] for x in L])
thr = np.array([x[3] for x in L]); m = np.array([x[4] for x in L]); a = np.array([x[5] for x in L])
y = np.array([x[6] for x in L]); fb = np.array([x[7] for x in L]); q1 = np.array([x[8] for x in L]); ng = np.array([x[9] for x in L])
res = y - m
T = np.where(fb < C1, 0, np.where(fb < C2, 1, 2))
hi = m >= 0.90
out = {"n_F_NO": len(L), "n_F_NO_mid90": int(hi.sum()), "dates": sorted(set(d))}
print("F NO legs", len(L), "mid>=0.90", int(hi.sum()), "player-dates", len(set(zip(d, pid))), "games", len(set(gk)))


def gap(mask, cl, lo=0, hi_t=2):
    """T(hi) - T(lo) difference of mean residual with cluster-robust SE."""
    b1, b3 = mask & (T == lo), mask & (T == hi_t)
    if b1.sum() < 5 or b3.sum() < 5:
        return None
    mm = b1 | b3
    x = (T[mm] == hi_t).astype(float)
    w = res[mm] * (x / x.sum() - (1 - x) / (1 - x).sum())
    u, inv = np.unique(cl[mm], return_inverse=True)
    s = np.bincount(inv, weights=w)
    g = float(w.sum())
    se = math.sqrt(len(u) / (len(u) - 1) * float(((s - s.mean()) ** 2).sum()))
    return {"n_lo": int(b1.sum()), "n_hi": int(b3.sum()), "hit_lo": round(float(y[b1].mean()), 4), "hit_hi": round(float(y[b3].mean()), 4),
            "gap_pp": round(100 * g, 2), "se_pp": round(100 * se, 2), "t": round(g / se, 2), "clusters": len(u)}


print("\n(a) by threshold, mid>=0.90")
tab = []
for th in sorted(set(thr)):
    for j in range(3):
        b = hi & (thr == th) & (T == j)
        if b.sum():
            tab.append({"thr": th, "T": j + 1, "n": int(b.sum()), "hit": round(float(y[b].mean()), 4), "mid": round(float(m[b].mean()), 4)})
            print(tab[-1])
out["a_by_thr"] = tab

print("\n(b) dedup: one leg per player-date (lowest threshold with mid>=0.90)")
keep = np.zeros(len(L), bool)
best = {}
for i in np.where(hi)[0]:
    k = (d[i], pid[i])
    if k not in best or thr[i] < thr[best[k]]:
        best[k] = i
keep[list(best.values())] = True
ded = []
for j in range(3):
    b = keep & (T == j)
    ded.append({"T": j + 1, "n": int(b.sum()), "hits": int(y[b].sum()), "hit": round(float(y[b].mean()), 4), "mid": round(float(m[b].mean()), 4)})
    print(ded[-1])
out["b_dedup"] = {"rows": ded, "gap_date": gap(keep, d), "gap_game": gap(keep, gk)}
print("dedup gap T3-T1 by date:", out["b_dedup"]["gap_date"], "by game:", out["b_dedup"]["gap_game"])

print("\n(c) leg-level gap T3-T1, cluster by date / game / player")
out["c_gap"] = {}
for nm, mk in (("mid>=0.90", hi), ("all F NO", np.ones(len(L), bool)), ("mid 0.85-0.90", (m >= 0.85) & (m < 0.90)), ("mid<0.85", m < 0.85)):
    out["c_gap"][nm] = {"date": gap(mk, d), "game": gap(mk, gk), "player": gap(mk, pid.astype(str))}
    print(nm, json.dumps(out["c_gap"][nm]))

print("\n(d) player-level permutation within date")
udates = sorted(set(d))
pl_by_date = {}
for t in udates:
    ii = np.where(d == t)[0]
    ps = sorted(set(pid[ii]))
    pl_by_date[t] = (ii, ps, {p: fb[ii][pid[ii] == p][0] for p in ps})


def stat(Tv, mask):
    b1, b3 = mask & (Tv == 0), mask & (Tv == 2)
    if b1.sum() == 0 or b3.sum() == 0:
        return 0.0
    return float(res[b3].mean() - res[b1].mean())


obs90, obsall = stat(T, hi), stat(T, np.ones(len(L), bool))
n90, nall = [], []
for _ in range(3000):
    f2 = np.empty(len(L))
    for t in udates:
        ii, ps, mp = pl_by_date[t]
        vals = rng.permutation([mp[p] for p in ps])
        mp2 = dict(zip(ps, vals))
        f2[ii] = [mp2[p] for p in pid[ii]]
    T2 = np.where(f2 < C1, 0, np.where(f2 < C2, 1, 2))
    n90.append(stat(T2, hi)); nall.append(stat(T2, np.ones(len(L), bool)))
n90, nall = np.array(n90), np.array(nall)
out["d_perm"] = {"mid90": {"obs_pp": round(100 * obs90, 2), "null_sd_pp": round(100 * float(n90.std()), 2), "p_one": round(float((n90 <= obs90).mean()), 4),
                           "p_two": round(float((np.abs(n90 - n90.mean()) >= abs(obs90 - n90.mean())).mean()), 4)},
                 "all": {"obs_pp": round(100 * obsall, 2), "null_sd_pp": round(100 * float(nall.std()), 2), "p_one": round(float((nall <= obsall).mean()), 4),
                         "p_two": round(float((np.abs(nall - nall.mean()) >= abs(obsall - nall.mean())).mean()), 4)}}
print(json.dumps(out["d_perm"]))

print("\n(e) volume control: residual on blocked share, production P(1+ SOG), threshold (OLS, date-clustered)")


def ols_cl(X, r, cl):
    XtX = X.T @ X
    b = np.linalg.solve(XtX, X.T @ r)
    e = r - X @ b
    u, inv = np.unique(cl, return_inverse=True)
    S = np.zeros((X.shape[1], X.shape[1]))
    for c in range(len(u)):
        g = X[inv == c].T @ e[inv == c]
        S += np.outer(g, g)
    V = np.linalg.inv(XtX) @ S @ np.linalg.inv(XtX) * len(u) / (len(u) - 1)
    return b, np.sqrt(np.diag(V))


out["e_control"] = {}
for nm, mk in (("mid>=0.90", hi & ~np.isnan(q1)), ("all F NO", ~np.isnan(q1))):
    X = np.c_[np.ones(mk.sum()), fb[mk] - fb[mk].mean(), q1[mk] - q1[mk].mean(), thr[mk] - thr[mk].mean()]
    b, se = ols_cl(X, res[mk], d[mk])
    X1 = X[:, :2]; b1, se1 = ols_cl(X1, res[mk], d[mk])
    X2 = X[:, [0, 2]]; b2, se2 = ols_cl(X2, res[mk], d[mk])
    out["e_control"][nm] = {"n": int(mk.sum()), "blk_solo": [round(float(b1[1]), 3), round(float(se1[1]), 3)],
                            "q1_solo": [round(float(b2[1]), 3), round(float(se2[1]), 3)],
                            "joint_blk": [round(float(b[1]), 3), round(float(se[1]), 3)], "joint_q1": [round(float(b[2]), 3), round(float(se[2]), 3)],
                            "joint_thr": [round(float(b[3]), 3), round(float(se[3]), 3)],
                            "corr_blk_q1": round(float(np.corrcoef(fb[mk], q1[mk])[0, 1]), 3)}
    print(nm, json.dumps(out["e_control"][nm]))

print("\n(f) per-date: T3 hit vs T1+T2 hit at mid>=0.90")
pdx = []
for t in udates:
    b3 = hi & (d == t) & (T == 2); b12 = hi & (d == t) & (T < 2)
    pdx.append({"d": t, "n_T3": int(b3.sum()), "hits_T3": int(y[b3].sum()), "res_T3": round(float(res[b3].mean()), 3) if b3.sum() else None,
                "n_T12": int(b12.sum()), "hits_T12": int(y[b12].sum()), "res_T12": round(float(res[b12].mean()), 3) if b12.sum() else None})
    print(pdx[-1])
out["f_per_date"] = pdx

print("\n(g) versus the ask (ask >= 0.90)")
ga = []
for j in range(3):
    b = (a >= 0.90) & (T == j)
    ga.append({"T": j + 1, "n": int(b.sum()), "hit": round(float(y[b].mean()), 4), "ask": round(float(a[b].mean()), 4),
               "hit_minus_ask_pp": round(100 * float((y[b] - a[b]).mean()), 2)})
    print(ga[-1])
out["g_vs_ask"] = ga

print("\n(h) halves")
out["h_halves"] = {}
for nm, mk in (("Dec 7-12", d <= "2026-12-12"), ("Dec 16-21", (d >= "2026-12-16") & (d <= "2026-12-21")), ("Dec 26", d == "2026-12-26")):
    rows = []
    for j in range(3):
        b = hi & mk & (T == j)
        rows.append({"T": j + 1, "n": int(b.sum()), "hits": int(y[b].sum()), "mid": round(float(m[b].mean()), 4) if b.sum() else None})
    out["h_halves"][nm] = rows
    print(nm, rows)

print("\n(i) veto arithmetic at mid>=0.90")
b = hi
out["i_veto"] = {"pool": [int(b.sum()), int(y[b].sum())], "drop_T3": [int((b & (T < 2)).sum()), int(y[b & (T < 2)].sum())],
                 "T1_only": [int((b & (T == 0)).sum()), int(y[b & (T == 0)].sum())]}
print(out["i_veto"])

# ---------------------------------------------------------------- R2 anchor / drift on the production SOG panel
rows = [json.loads(l) for l in open(os.path.join(R, "CLA-520_scripts", "nhl_j520.jsonl"))]
rows = [r for r in rows if r["pd"] < SEAL and r.get("mt", True) and r["grp"] == "F"]
rows.sort(key=lambda r: (r["pd"], r["g"]))
anchor = {}
for r in rows:
    if r["pd"] < "2026-11-15" and r["n"] >= 8:
        anchor[r["p"]] = r["f_blk"]
te = [r for r in rows if r["pd"] >= "2026-12-01" and r["p"] in anchor]
pdv = np.array([r["pd"] for r in te])
An = np.array([anchor[r["p"]] for r in te]); Dr = np.array([r["f_blk"] for r in te]) - An
out["R2"] = {"n": len(te), "sd_anchor": round(float(An.std()), 4), "sd_drift": round(float(Dr.std()), 4),
             "corr": round(float(np.corrcoef(An, Dr)[0, 1]), 3)}
for k in (0, 1):
    r_ = np.array([r["y"][k] - r["q"][k] for r in te])
    X = np.c_[np.ones(len(te)), An - An.mean(), Dr - Dr.mean()]
    b, se = ols_cl(X, r_, pdv)
    out["R2"]["k%d" % (k + 1)] = {"anchor": [round(float(b[1]), 3), round(float(se[1]), 3), round(float(b[1] / se[1]), 2)],
                                  "drift": [round(float(b[2]), 3), round(float(se[2]), 3), round(float(b[2] / se[2]), 2)]}
print("\nR2 anchor/drift (F, Dec 1+):", json.dumps(out["R2"]))
allr = [r for r in rows if r["pd"] >= "2026-11-15"]
nb = []
for lo_, hi_ in ((0, 15), (15, 25), (25, 99)):
    s = [r for r in allr if lo_ <= r["n"] < hi_]
    if len(s) < 100:
        continue
    f = np.array([r["f_blk"] for r in s]); pv = np.array([r["pd"] for r in s])
    for k in (0, 1):
        r_ = np.array([r["y"][k] - r["q"][k] for r in s])
        b, se = ols_cl(np.c_[np.ones(len(s)), f - f.mean()], r_, pv)
        nb.append({"n_games": [lo_, hi_], "k": k + 1, "rows": len(s), "sd_fblk": round(float(f.std()), 4),
                   "slope": round(float(b[1]), 3), "se": round(float(se[1]), 3), "t": round(float(b[1] / se[1]), 2)})
        print(nb[-1])
out["R2_by_games"] = nb
json.dump(out, open(os.path.join(HERE, "res_robust915.json"), "w"), indent=1)
