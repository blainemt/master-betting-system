#!/usr/bin/env python3
"""CLA-915 pass 4: per-date expanding walk-forward of NHL shot-conversion features
against the production SOG pmf. Read-only on inputs; writes res_*.json beside itself.
Inputs (JSONL extracts built by CLA-520, no database):
  ../CLA-520_scripts/nhl_j520.jsonl  (production q1/q2 joined to as-of f_blk/f_acc/f_hi)
  ../CLA-520_scripts/nhl_d26.jsonl   (Dec 26 frozen forward rows)
Holdout: rows with pd >= 2026-12-27 are dropped (none expected).
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "CLA-520_scripts", "nhl_j520.jsonl")
D26 = os.path.join(HERE, "..", "CLA-520_scripts", "nhl_d26.jsonl")
TEST_START = "2026-11-15"
SEAL = "2026-12-27"
rng = np.random.default_rng(915)


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-z))


def fit_logit(X, y, off=None, iters=25):
    n, p = X.shape
    b = np.zeros(p)
    off = np.zeros(n) if off is None else off
    for _ in range(iters):
        mu = sig(X @ b + off)
        W = mu * (1 - mu) + 1e-9
        H = X.T @ (X * W[:, None]) + 1e-6 * np.eye(p)
        g = X.T @ (y - mu)
        step = np.linalg.solve(H, g)
        b += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return b


def cl_se(d, cl):
    """mean of d and cluster-robust SE (centred)."""
    N = len(d)
    if N == 0:
        return (float("nan"), float("nan"), 0)
    m = d.mean()
    u, inv = np.unique(cl, return_inverse=True)
    s = np.bincount(inv, weights=d - m)
    C = len(u)
    se = math.sqrt(C / max(C - 1, 1) * float((s ** 2).sum())) / N
    return (float(m), float(se), int(C))


rows = []
drop = {"sealed": 0, "late_gen": 0, "noq": 0}
for line in open(SRC):
    r = json.loads(line)
    if r["pd"] >= SEAL:
        drop["sealed"] += 1
        continue
    if not r.get("mt", True):
        drop["not_mt"] = drop.get("not_mt", 0) + 1
        continue
    if r.get("q") is None or r["q"][0] is None:
        drop["noq"] += 1
        continue
    if r.get("gen") and r.get("st") and r["gen"][:19] >= r["st"][:19]:
        drop["late_gen"] += 1
        continue
    rows.append(r)
rows.sort(key=lambda r: (r["pd"], r["g"], r["p"]))
print("rows", len(rows), "dropped", drop)

pd_ = np.array([r["pd"] for r in rows])
grp = np.array([r["grp"] for r in rows])
pid = np.array([r["p"] for r in rows])
gid = np.array([r["g"] for r in rows])
Y = np.array([r["y"] for r in rows], float)          # 1+,2+,3+,4+
Q = np.array([r["q"][:2] for r in rows], float)       # production P(1+), P(2+)
fb = np.array([r["f_blk"] for r in rows], float)
fa = np.array([r["f_acc"] for r in rows], float)
fh = np.array([r["f_hi"] if r.get("f_hi") is not None else 0.0 for r in rows], float)
ng = np.array([r["n"] for r in rows], float)
dates = sorted(set(pd_))
tdates = [d for d in dates if d >= TEST_START]
print("dates", len(dates), dates[0], dates[-1], "test dates", len(tdates))
out = {"n_rows": len(rows), "dropped": drop, "n_dates": len(dates), "n_test_dates": len(tdates),
       "first": dates[0], "last": dates[-1]}

# ---------------------------------------------------------------- T1 walk-forward arms
ARMS = ["A0_prod", "A1_recal", "A2_recal_blk", "A3_recal_acc", "A4_recal_blk_acc",
        "A5_offset_blk", "A6_ols_half", "A7_ols_full", "A8_recal_hi"]
pred = {a: np.full((len(rows), 2), np.nan) for a in ARMS}
coef_log = []
for G in ("F", "D"):
    gm = grp == G
    for t in tdates:
        tr = gm & (pd_ < t)
        te = gm & (pd_ == t)
        if te.sum() == 0 or tr.sum() < 300:
            continue
        mb, ma, mh = fb[tr].mean(), fa[tr].mean(), fh[tr].mean()
        for k in (0, 1):
            ytr, lq_tr, lq_te = Y[tr, k], logit(Q[tr, k]), logit(Q[te, k])
            one_tr, one_te = np.ones(tr.sum()), np.ones(te.sum())
            pred["A0_prod"][te, k] = Q[te, k]
            b = fit_logit(np.c_[one_tr, lq_tr], ytr)
            pred["A1_recal"][te, k] = sig(np.c_[one_te, lq_te] @ b)
            b2 = fit_logit(np.c_[one_tr, lq_tr, fb[tr] - mb], ytr)
            pred["A2_recal_blk"][te, k] = sig(np.c_[one_te, lq_te, fb[te] - mb] @ b2)
            b3 = fit_logit(np.c_[one_tr, lq_tr, fa[tr] - ma], ytr)
            pred["A3_recal_acc"][te, k] = sig(np.c_[one_te, lq_te, fa[te] - ma] @ b3)
            b4 = fit_logit(np.c_[one_tr, lq_tr, fb[tr] - mb, fa[tr] - ma], ytr)
            pred["A4_recal_blk_acc"][te, k] = sig(np.c_[one_te, lq_te, fb[te] - mb, fa[te] - ma] @ b4)
            b5 = fit_logit(np.c_[one_tr, fb[tr] - mb], ytr, off=lq_tr)
            pred["A5_offset_blk"][te, k] = sig(np.c_[one_te, fb[te] - mb] @ b5 + lq_te)
            x = fb[tr] - mb
            B = float((x * (ytr - Q[tr, k])).sum() / (x * x).sum())
            pred["A6_ols_half"][te, k] = np.clip(Q[te, k] + 0.5 * B * (fb[te] - mb), 0.005, 0.995)
            pred["A7_ols_full"][te, k] = np.clip(Q[te, k] + B * (fb[te] - mb), 0.005, 0.995)
            b8 = fit_logit(np.c_[one_tr, lq_tr, fh[tr] - mh], ytr)
            pred["A8_recal_hi"][te, k] = sig(np.c_[one_te, lq_te, fh[te] - mh] @ b8)
            coef_log.append({"g": G, "t": t, "k": k + 1, "n_tr": int(tr.sum()), "n_te": int(te.sum()),
                             "c_blk_logit": float(b2[2]), "c_blk_offset": float(b5[1]), "B_ols": B,
                             "recal_a": float(b[0]), "recal_b": float(b[1]), "mb": float(mb)})

have = ~np.isnan(pred["A0_prod"][:, 0])
res_T1 = []
for G in ("F", "D", "ALL"):
    m = have & ((grp == G) if G != "ALL" else True)
    for k in (0, 1):
        y = Y[m, k]
        base = (pred["A0_prod"][m, k] - y) ** 2
        rec = (pred["A1_recal"][m, k] - y) ** 2
        for a in ARMS:
            p = np.clip(pred[a][m, k], 1e-6, 1 - 1e-6)
            br = (p - y) ** 2
            ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
            d0 = cl_se(br - base, pd_[m])
            d0p = cl_se(br - base, pid[m])
            d1 = cl_se(br - rec, pd_[m])
            res_T1.append({"g": G, "k": k + 1, "arm": a, "n": int(m.sum()), "brier": float(br.mean()),
                           "logloss": float(ll.mean()), "dB_vs_prod_e5": round(d0[0] * 1e5, 2),
                           "se_date_e5": round(d0[1] * 1e5, 2), "t_date": round(d0[0] / d0[1], 2) if d0[1] else None,
                           "se_player_e5": round(d0p[1] * 1e5, 2),
                           "t_player": round(d0p[0] / d0p[1], 2) if d0p[1] else None,
                           "dB_vs_recal_e5": round(d1[0] * 1e5, 2),
                           "t_vs_recal_date": round(d1[0] / d1[1], 2) if d1[1] else None,
                           "n_dates": d0[2]})
print("\nT1 walk-forward (test dates >= %s, daily refit)" % TEST_START)
for r in res_T1:
    print(r["g"], r["k"], "%-18s" % r["arm"], r["n"], "B %.5f" % r["brier"], "LL %.5f" % r["logloss"],
          "dB", r["dB_vs_prod_e5"], "+-", r["se_date_e5"], "t_d", r["t_date"], "t_p", r["t_player"],
          "| vs recal", r["dB_vs_recal_e5"], "t", r["t_vs_recal_date"])
out["T1"] = res_T1
# coefficient path summary
cs = {}
for c in coef_log:
    key = "%s_k%d" % (c["g"], c["k"])
    cs.setdefault(key, []).append(c)
out["T1_coef"] = {k: {"n_folds": len(v), "c_blk_logit_min": min(x["c_blk_logit"] for x in v),
                      "c_blk_logit_max": max(x["c_blk_logit"] for x in v),
                      "c_blk_logit_first": v[0]["c_blk_logit"], "c_blk_logit_last": v[-1]["c_blk_logit"],
                      "B_ols_first": v[0]["B_ols"], "B_ols_last": v[-1]["B_ols"],
                      "recal_b_last": v[-1]["recal_b"], "recal_a_last": v[-1]["recal_a"],
                      "share_positive": float(np.mean([x["c_blk_logit"] > 0 for x in v]))} for k, v in cs.items()}
print("\ncoef paths", json.dumps(out["T1_coef"], indent=None)[:1800])

# ---------------------------------------------------------------- T2 bucket tables, 90%+ slices
def bucket_table(mask, p, y, edges):
    t = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        b = mask & (p >= lo) & (p < hi)
        if b.sum() == 0:
            continue
        t.append({"lo": lo, "hi": hi, "n": int(b.sum()), "mean_p": round(float(p[b].mean()), 4),
                  "hit": round(float(y[b].mean()), 4),
                  "gap_pp": round(100 * float(y[b].mean() - p[b].mean()), 2),
                  "brier": round(float(((p[b] - y[b]) ** 2).mean()), 5)})
    return t


EDGES = [0.0, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0001]
res_T2 = {}
for G in ("F", "D"):
    m = have & (grp == G)
    for nm, p, y in (("YES_1plus", None, Y[:, 0]), ("NO_2plus", None, 1 - Y[:, 1]), ("YES_2plus", None, Y[:, 1])):
        for a in ("A0_prod", "A1_recal", "A2_recal_blk", "A6_ols_half"):
            if nm == "YES_1plus":
                pp = pred[a][:, 0]
            elif nm == "NO_2plus":
                pp = 1 - pred[a][:, 1]
            else:
                pp = pred[a][:, 1]
            res_T2["%s|%s|%s" % (G, nm, a)] = bucket_table(m, np.nan_to_num(pp, nan=-1), y, EDGES)
out["T2_buckets"] = res_T2
print("\nT2 buckets (test window)")
for key in res_T2:
    if key.endswith("A0_prod") or key.endswith("A6_ols_half") or key.endswith("A2_recal_blk"):
        print(key)
        for b in res_T2[key]:
            if b["lo"] >= 0.8:
                print("   ", b)

# 90%+ slice by walk-forward blocked-share tercile (cuts from prior dates only)
terc = np.full(len(rows), -1)
for G in ("F", "D"):
    gm = grp == G
    for t in tdates:
        tr = gm & (pd_ < t)
        te = gm & (pd_ == t)
        if te.sum() == 0 or tr.sum() < 300:
            continue
        c1, c2 = np.quantile(fb[tr], [1 / 3, 2 / 3])
        terc[te] = np.where(fb[te] <= c1, 0, np.where(fb[te] <= c2, 1, 2))


def slice_terc(mask, p, y, label):
    o = {"label": label, "n": int(mask.sum())}
    if mask.sum() == 0:
        return o
    o["hit"] = round(float(y[mask].mean()), 4)
    o["mean_p"] = round(float(p[mask].mean()), 4)
    r = y - p
    for j in range(3):
        b = mask & (terc == j)
        o["T%d" % (j + 1)] = {"n": int(b.sum()), "hit": round(float(y[b].mean()), 4) if b.sum() else None,
                              "mean_p": round(float(p[b].mean()), 4) if b.sum() else None}
    b1, b3 = mask & (terc == 0), mask & (terc == 2)
    if b1.sum() > 5 and b3.sum() > 5:
        mm = b1 | b3
        x = np.where(terc[mm] == 2, 1.0, 0.0)
        rr = r[mm]
        # date-clustered difference of mean residuals via per-date sums
        d = rr * (x / x.sum() - (1 - x) / (1 - x).sum())
        u, inv = np.unique(pd_[mm], return_inverse=True)
        s = np.bincount(inv, weights=d)
        gap = float(d.sum())
        se = math.sqrt(len(u) / (len(u) - 1) * float(((s - s.mean()) ** 2).sum()))
        o["T3_minus_T1_resid_pp"] = round(100 * gap, 2)
        o["se_pp"] = round(100 * se, 2)
        o["t"] = round(gap / se, 2) if se else None
    return o


res_T2b = []
p1, p2n, p2y = Q[:, 0], 1 - Q[:, 1], Q[:, 1]
for G in ("F", "D"):
    m = have & (grp == G)
    res_T2b.append(slice_terc(m & (p1 >= 0.90), p1, Y[:, 0], G + " YES 1+ q>=0.90"))
    res_T2b.append(slice_terc(m & (p1 >= 0.85) & (p1 < 0.90), p1, Y[:, 0], G + " YES 1+ 0.85-0.90"))
    res_T2b.append(slice_terc(m & (p1 >= 0.85), p1, Y[:, 0], G + " YES 1+ q>=0.85"))
    res_T2b.append(slice_terc(m, p1, Y[:, 0], G + " YES 1+ all"))
    res_T2b.append(slice_terc(m & (p2n >= 0.90), p2n, 1 - Y[:, 1], G + " NO 2+ p>=0.90"))
    res_T2b.append(slice_terc(m & (p2n >= 0.85), p2n, 1 - Y[:, 1], G + " NO 2+ p>=0.85"))
    res_T2b.append(slice_terc(m & (p2n >= 0.75), p2n, 1 - Y[:, 1], G + " NO 2+ p>=0.75"))
    res_T2b.append(slice_terc(m & (p2y >= 0.75), p2y, Y[:, 1], G + " YES 2+ q>=0.75"))
    res_T2b.append(slice_terc(m, p2y, Y[:, 1], G + " YES 2+ all"))
out["T2_terciles"] = res_T2b
print("\nT2b 90%+ slices by walk-forward blocked-share tercile")
for r in res_T2b:
    print(json.dumps(r))

# reclassification across the 0.90 line by the half-strength tilt (forwards)
m = have & (grp == "F")
a6 = pred["A6_ols_half"][:, 0]
up = m & (p1 < 0.90) & (a6 >= 0.90)
dn = m & (p1 >= 0.90) & (a6 < 0.90)
stay = m & (p1 >= 0.90) & (a6 >= 0.90)
out["T2_reclass_090"] = {k: {"n": int(v.sum()), "hit": round(float(Y[v, 0].mean()), 4) if v.sum() else None,
                             "mean_prod": round(float(p1[v].mean()), 4) if v.sum() else None,
                             "mean_tilt": round(float(a6[v].mean()), 4) if v.sum() else None}
                         for k, v in (("promoted", up), ("demoted", dn), ("stay", stay))}
print("\nreclass 0.90 (F, 1+):", json.dumps(out["T2_reclass_090"]))

# ---------------------------------------------------------------- T3 permutation null (forwards)
def ols_wf(fvec, G, k, h):
    """walk-forward OLS tilt total Brier change on test dates for group G."""
    gm = grp == G
    tot, n = 0.0, 0
    for t in tdates:
        tr = gm & (pd_ < t)
        te = gm & (pd_ == t)
        if te.sum() == 0 or tr.sum() < 300:
            continue
        mbt = fvec[tr].mean()
        x = fvec[tr] - mbt
        B = (x * (Y[tr, k] - Q[tr, k])).sum() / (x * x).sum()
        pt = np.clip(Q[te, k] + h * B * (fvec[te] - mbt), 0.005, 0.995)
        tot += float((((pt - Y[te, k]) ** 2) - ((Q[te, k] - Y[te, k]) ** 2)).sum())
        n += int(te.sum())
    return tot / n


NPERM = 400
res_T3 = {}
idx_by = {}
for G in ("F", "D"):
    for d in dates:
        ii = np.where((grp == G) & (pd_ == d))[0]
        if len(ii):
            idx_by[(G, d)] = ii
for G in ("F",):
    for k in (0, 1):
        obs = ols_wf(fb, G, k, 0.5)
        null = []
        for _ in range(NPERM):
            f2 = fb.copy()
            for (g2, d), ii in idx_by.items():
                if g2 == G:
                    f2[ii] = fb[rng.permutation(ii)]
            null.append(ols_wf(f2, G, k, 0.5))
        null = np.array(null)
        res_T3["%s_k%d" % (G, k + 1)] = {"obs_dB_e5": round(obs * 1e5, 2), "null_mean_e5": round(float(null.mean()) * 1e5, 2),
                                         "null_sd_e5": round(float(null.std()) * 1e5, 2),
                                         "p_one_sided": float((null <= obs).mean()),
                                         "z_vs_null": round(float((obs - null.mean()) / null.std()), 2), "nperm": NPERM}
out["T3_perm"] = res_T3
print("\nT3 permutation (shuffle f_blk within date, forwards):", json.dumps(res_T3))

# ---------------------------------------------------------------- T4 16-leg slip selection proxy
res_T4 = {"dates": 0}
acc = {"prod": [], "tilt": []}
swap_in, swap_out = [], []
perfect = {"prod": 0, "tilt": 0}
a6_1 = np.where(grp == "F", pred["A6_ols_half"][:, 0], Q[:, 0])
a6_2 = np.where(grp == "F", pred["A6_ols_half"][:, 1], Q[:, 1])
for t in tdates:
    ii = np.where(have & (pd_ == t))[0]
    if len(ii) < 40:
        continue
    res_T4["dates"] += 1
    sel = {}
    for nm, q1v, q2v in (("prod", Q[:, 0], Q[:, 1]), ("tilt", a6_1, a6_2)):
        cand = []
        for i in ii:
            yes, no = q1v[i], 1 - q2v[i]
            if yes >= no:
                cand.append((yes, i, "Y1", Y[i, 0]))
            else:
                cand.append((no, i, "N2", 1 - Y[i, 1]))
        cand.sort(key=lambda c: -c[0])
        top = cand[:16]
        hits = sum(c[3] for c in top)
        acc[nm].append(hits)
        perfect[nm] += int(hits == 16)
        sel[nm] = {(c[1], c[2]): c[3] for c in top}
    for kk, v in sel["tilt"].items():
        if kk not in sel["prod"]:
            swap_in.append(v)
    for kk, v in sel["prod"].items():
        if kk not in sel["tilt"]:
            swap_out.append(v)
dd = np.array(acc["tilt"]) - np.array(acc["prod"])
res_T4.update({"prod_hits_per16": round(float(np.mean(acc["prod"])), 3), "tilt_hits_per16": round(float(np.mean(acc["tilt"])), 3),
               "prod_leg_acc": round(float(np.sum(acc["prod"]) / (16 * len(acc["prod"]))), 4),
               "tilt_leg_acc": round(float(np.sum(acc["tilt"]) / (16 * len(acc["tilt"]))), 4),
               "perfect_prod": perfect["prod"], "perfect_tilt": perfect["tilt"],
               "diff_mean": round(float(dd.mean()), 3), "diff_se": round(float(dd.std(ddof=1) / math.sqrt(len(dd))), 3),
               "swapped_in_n": len(swap_in), "swapped_in_hit": round(float(np.mean(swap_in)), 4) if swap_in else None,
               "swapped_out_n": len(swap_out), "swapped_out_hit": round(float(np.mean(swap_out)), 4) if swap_out else None})
out["T4_slip16"] = res_T4
print("\nT4 16-leg proxy:", json.dumps(res_T4))

# ---------------------------------------------------------------- T5 sub-period stability (forwards, residual slope)
res_T5 = []
for G in ("F", "D"):
    for lo, hi in (("2026-10-21", "2026-11-15"), ("2026-11-15", "2026-12-01"), ("2026-12-01", "2026-12-13"),
                   ("2026-12-13", "2026-12-27")):
        m = (grp == G) & (pd_ >= lo) & (pd_ < hi)
        if m.sum() < 50:
            continue
        for k in (0, 1):
            x = fb[m] - fb[m].mean()
            r = Y[m, k] - Q[m, k]
            B = float((x * r).sum() / (x * x).sum())
            u, inv = np.unique(pd_[m], return_inverse=True)
            s = np.bincount(inv, weights=x * (r - r.mean()))
            seB = math.sqrt(len(u) / (len(u) - 1) * float((s ** 2).sum())) / float((x * x).sum())
            res_T5.append({"g": G, "from": lo, "to": hi, "k": k + 1, "n": int(m.sum()), "dates": len(u),
                           "resid_mean_pp": round(100 * float(r.mean()), 2), "slope": round(B, 3),
                           "se": round(seB, 3), "t": round(B / seB, 2)})
out["T5_subperiods"] = res_T5
print("\nT5 sub-period residual slope on f_blk")
for r in res_T5:
    print(json.dumps(r))

# ---------------------------------------------------------------- T6 Dec 26 frozen rows (from CLA-520 extract)
d26 = [json.loads(l) for l in open(D26)]
d26 = [r for r in d26 if r["d"] < SEAL and r.get("q1") is not None]
res_T6 = {}
for G in ("F", "D"):
    rr = [r for r in d26 if r["grp"] == G and r["n"] >= 5]
    if not rr:
        continue
    y1 = np.array([1.0 if r["y"] >= 1 else 0.0 for r in rr])
    y2 = np.array([1.0 if r["y"] >= 2 else 0.0 for r in rr])
    q1 = np.array([r["q1"] for r in rr]); q2 = np.array([r["q2"] for r in rr])
    f = np.array([r["fb"] for r in rr])
    t1 = np.clip(q1 + 0.5 * rr[0]["s1"] * (f - rr[0]["mb"]), 0.005, 0.995)
    t2 = np.clip(q2 + 0.5 * rr[0]["s2"] * (f - rr[0]["mb"]), 0.005, 0.995)
    hi = q1 >= 0.90
    res_T6[G] = {"n": len(rr), "dB1_half_e5": round(float((((t1 - y1) ** 2) - ((q1 - y1) ** 2)).mean()) * 1e5, 1),
                 "dB2_half_e5": round(float((((t2 - y2) ** 2) - ((q2 - y2) ** 2)).mean()) * 1e5, 1),
                 "hit1": round(float(y1.mean()), 4), "mean_q1": round(float(q1.mean()), 4),
                 "n_q1_ge_090": int(hi.sum()), "hit_q1_ge_090": round(float(y1[hi].mean()), 4) if hi.sum() else None,
                 "n_no2_ge_090": int(((1 - q2) >= 0.9).sum()),
                 "hit_no2_ge_090": round(float((1 - y2)[(1 - q2) >= 0.9].mean()), 4) if ((1 - q2) >= 0.9).sum() else None}
out["T6_dec26"] = res_T6
print("\nT6 Dec 26:", json.dumps(res_T6))

# ---------------------------------------------------------------- T7 power
pw = {}
for G in ("F",):
    m = have & (grp == G)
    for k in (0, 1):
        d = ((pred["A6_ols_half"][m, k] - Y[m, k]) ** 2) - ((Q[m, k] - Y[m, k]) ** 2)
        u, inv = np.unique(pd_[m], return_inverse=True)
        s = np.bincount(inv, weights=d)
        mean_d, sd_d = float(s.mean()), float(s.std(ddof=1))
        t_now = mean_d / (sd_d / math.sqrt(len(u)))
        need = (3.0 * sd_d / abs(mean_d)) ** 2 if mean_d != 0 else None
        pw["%s_k%d" % (G, k + 1)] = {"dates": len(u), "per_date_sum_mean": mean_d, "per_date_sum_sd": sd_d,
                                     "t_now": round(t_now, 2), "dates_needed_t3": round(need, 0) if need else None}
out["T7_power"] = pw
print("\nT7 power:", json.dumps(pw))

json.dump(out, open(os.path.join(HERE, "res_wf915.json"), "w"), indent=1)
json.dump(coef_log, open(os.path.join(HERE, "res_wf915_coef_path.json"), "w"))
print("\nwrote res_wf915.json")
