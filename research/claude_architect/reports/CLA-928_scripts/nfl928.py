#!/usr/bin/env python3
"""CLA-928 stage 4: F533-1 (NFL pace widens the total miss) as an expanding per-season walk-forward,
with the closing total as a competing scale. Input: CLA-533_scripts/nfl_pace533.jsonl, games before 2026-12-27."""
import json
import math
import os
import numpy as np
import pandas as pd

R = "/workspace/master-betting/research/claude_architect/reports"
d = pd.read_json(os.path.join(R, "CLA-533_scripts/nfl_pace533.jsonl"), lines=True)
d = d[(d.d.astype(str) < "2026-12-27")]
d = d[d[["hO", "hD", "aO", "aD", "tl", "tot"]].notna().all(axis=1) & (d.hn >= 3) & (d.an >= 3)].copy()
d["pace"] = d.hO + d.hD + d.aO + d.aD
d["Rr"] = d.tot - d.tl
d["absR"] = d.Rr.abs()
d["wk"] = d.s.astype(str) + "_" + d.w.astype(str)
print("games", len(d), d.groupby("s").size().to_dict())
print("r(pace,absR)=%.3f r(line,absR)=%.3f r(pace,line)=%.3f r(pace,R)=%.3f" % (
    d.pace.corr(d.absR), d.tl.corr(d.absR), d.pace.corr(d.tl), d.pace.corr(d.Rr)))
print("r(pace,absR) by season:", {int(s): round(x.pace.corr(x.absR), 3) for s, x in d.groupby("s")})


def Phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def clz(v, cl):
    s = pd.DataFrame({"v": v, "c": cl}).groupby("c").v.agg(["sum", "size"])
    m = v.mean()
    return m, m / (np.sqrt(((s["sum"] - s["size"] * m) ** 2).sum()) / len(v))


rows = []
c = math.sqrt(math.pi / 2)
for S in range(2022, 2027):
    tr = d[d.s < S]
    te = d[d.s == S]
    s0 = c * tr.absR.mean()
    m0 = tr.Rr.mean()
    for name, x in (("pace", "pace"), ("line", "tl")):
        b = np.polyfit(tr[x], tr.absR, 1)
        sg = np.clip(c * np.polyval(b, te[x]), 0.6 * s0, 1.6 * s0)
        for k in (10, 14):
            for side in ("NO", "YES"):
                y = (te.Rr <= k).values if side == "NO" else (te.Rr >= -k).values
                p0 = Phi((k - m0) / s0) if side == "NO" else Phi((k + m0) / s0)
                p1 = np.array([Phi((k - m0) / s) if side == "NO" else Phi((k + m0) / s) for s in sg])
                rows.append(pd.DataFrame({"S": S, "wk": te.wk.values, "arm": name, "rung": side + str(k),
                                          "y": y.astype(float), "p0": p0, "p1": p1, "b": b[0]}))
w = pd.concat(rows)
out = {}
for arm in ("pace", "line"):
    for rung in ("NO10", "YES10", "NO14", "YES14", "k14", "all"):
        x = w[w.arm == arm]
        x = x if rung == "all" else (x[x.rung.isin(["NO14", "YES14"])] if rung == "k14" else x[x.rung == rung])
        m, z = clz(((x.p1 - x.y) ** 2 - (x.p0 - x.y) ** 2).values, x.wk.values)
        out[arm + "|" + rung] = [len(x), round(1e5 * m, 1), round(z, 2), round(x.y.mean(), 4), round(x.p0.mean(), 4), round(x.p1.mean(), 4)]
        print(arm, rung, out[arm + "|" + rung])
    x = w[(w.arm == arm) & w.rung.isin(["NO14", "YES14"])]
    print(arm, "k14 by season x1e5:", {int(s): round(1e5 * (((q.p1 - q.y) ** 2 - (q.p0 - q.y) ** 2).mean()), 1) for s, q in x.groupby("S")},
          "slope by fold:", [round(float(v), 4) for v in x.groupby("S").b.first()])
# ---- second design: empirical baseline + one-feature logistic (ridge 4), pace centred as-of within the season ----
# The normal-sigma arm above mixes two things: sorting games by pace and a shift in the average sigma between
# training and test seasons. Centring pace on the season's earlier weeks removes the level shift.
d = d.sort_values(["s", "w", "g"]).reset_index(drop=True)
prev = {}
rel = np.full(len(d), np.nan)
for S, x in d.groupby("s"):
    for wk_, y in x.groupby("w"):
        e = x[x.w < wk_]
        base = e.pace.mean() if len(e) >= 30 else prev.get(S - 1, np.nan)
        rel[y.index] = y.pace.values - base
    prev[S] = x.pace.mean()
d["pace_rel"] = rel


def fit_logit(x, y, ridge=4.0):
    b0 = math.log(y.mean() / (1 - y.mean())); b1 = 0.0
    for _ in range(30):
        p = 1 / (1 + np.exp(-(b0 + b1 * x))); wt = p * (1 - p)
        g0 = (y - p).sum(); g1 = ((y - p) * x).sum() - ridge * b1
        h00 = wt.sum(); h01 = (wt * x).sum(); h11 = (wt * x * x).sum() + ridge
        det = h00 * h11 - h01 * h01
        b0 += (h11 * g0 - h01 * g1) / det; b1 += (h00 * g1 - h01 * g0) / det
    return b0, b1


rows = []
dd = d[d.pace_rel.notna()]
for S in range(2022, 2027):
    tr = dd[dd.s < S]; te_ = dd[dd.s == S]
    for arm in ("pace", "pace_rel", "tl"):
        mu, sd = tr[arm].mean(), tr[arm].std()
        for k in (10, 14):
            for side in ("NO", "YES"):
                ytr = ((tr.Rr <= k) if side == "NO" else (tr.Rr >= -k)).values.astype(float)
                yte = ((te_.Rr <= k) if side == "NO" else (te_.Rr >= -k)).values.astype(float)
                b0, b1 = fit_logit(((tr[arm] - mu) / sd).values, ytr)
                p1 = 1 / (1 + np.exp(-(b0 + b1 * ((te_[arm] - mu) / sd).values)))
                rows.append(pd.DataFrame({"S": S, "wk": te_.wk.values, "arm": arm, "rung": side + str(k), "y": yte, "p0": ytr.mean(), "p1": p1, "b": b1}))
w2 = pd.concat(rows)
out2 = {}
print("== logistic design: Brier change x1e5 vs pooled training rate (z, week-clustered) ==")
for arm in ("pace", "pace_rel", "tl"):
    for rung in ("NO10", "YES10", "NO14", "YES14", "k14", "all"):
        x = w2[w2.arm == arm]
        x = x if rung == "all" else (x[x.rung.isin(["NO14", "YES14"])] if rung == "k14" else x[x.rung == rung])
        m, z = clz(((x.p1 - x.y) ** 2 - (x.p0 - x.y) ** 2).values, x.wk.values)
        out2[arm + "|" + rung] = [len(x), round(1e5 * m, 1), round(z, 2), round(x.y.mean(), 4), round(x.p0.mean(), 4), round(x.p1.mean(), 4)]
        print(arm, rung, out2[arm + "|" + rung])
    x = w2[(w2.arm == arm) & (w2.rung == "NO14")]
    print(arm, "NO14 by season x1e5:", {int(s): round(1e5 * (((q.p1 - q.y) ** 2 - (q.p0 - q.y) ** 2).mean()), 1) for s, q in x.groupby("S")},
          "coef by fold:", [round(float(v), 3) for v in x.groupby("S").b.first()])
# frozen-cut flag: fastest third by the training seasons' pace_rel cut
fl = []
for S in range(2022, 2027):
    tr = dd[dd.s < S]; te_ = dd[dd.s == S].copy()
    te_["fast"] = te_.pace_rel >= tr.pace_rel.quantile(2 / 3)
    fl.append(te_)
fl = pd.concat(fl); fl["NO14"] = (fl.Rr <= 14).astype(float); fl["YES14"] = (fl.Rr >= -14).astype(float); fl["NO10"] = (fl.Rr <= 10).astype(float)
print(fl.groupby("fast").agg(n=("NO14", "size"), NO10=("NO10", "mean"), NO14=("NO14", "mean"), YES14=("YES14", "mean"), sd=("Rr", "std"), line=("tl", "mean")).round(4).to_string())
print(fl.groupby(["s", "fast"]).agg(n=("NO14", "size"), NO14=("NO14", "mean")).round(3).unstack().to_string())
for r in ("NO10", "NO14", "YES14"):
    a = fl[fl.fast][r]; b_ = fl[~fl.fast][r]
    X = np.column_stack([np.ones(len(fl)), fl.fast.astype(float)]); y = fl[r].values
    bb = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ bb
    Sx = pd.DataFrame(X * e[:, None]).assign(c=fl.wk.values).groupby("c").sum().values
    XtX = np.linalg.inv(X.T @ X); V = XtX @ (Sx.T @ Sx) @ XtX
    print(r, "fast minus rest pp %.1f, week-clustered z %.2f" % (100 * bb[1], bb[1] / math.sqrt(V[1, 1])))
    out2["flag|" + r] = [int(fl.fast.sum()), int((~fl.fast).sum()), round(100 * a.mean(), 1), round(100 * b_.mean(), 1), round(bb[1] / math.sqrt(V[1, 1]), 2)]
out["logit"] = out2

te = d[d.s >= 2022].copy()
te["p3"] = te.groupby("s").pace.transform(lambda v: pd.qcut(v, 3, labels=False))
t = te.groupby("p3").agg(n=("Rr", "size"), pace=("pace", "mean"), line=("tl", "mean"), sd=("Rr", "std"),
                         NO14=("Rr", lambda v: (v <= 14).mean()), YES14=("Rr", lambda v: (v >= -14).mean())).round(4)
print(t.to_string())
json.dump({"wf": out, "tercile": json.loads(t.reset_index().to_json(orient="records"))},
          open(os.path.join(R, "CLA-928_scripts/res928_nfl.json"), "w"), indent=1)
