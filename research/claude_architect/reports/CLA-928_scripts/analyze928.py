#!/usr/bin/env python3
"""CLA-928 stage 2: multi-season tests on ncaab928_feat.csv (built by build928.py; sealed rows never present).
Prints tables and writes res928.json. Standard errors are clustered by game_day throughout."""
import json
import os
import numpy as np
import pandas as pd

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-928_scripts"
f = pd.read_csv(os.path.join(OUT, "ncaab928_feat.csv"))
assert f.game_day.max() < "2026-12-27"
fs = f[(f.n_h >= 4) & (f.n_a >= 4) & f.total.notna() & f.sx.notna()].copy().sort_values(["game_day", "game_id"])
fs["month"] = fs.game_day.str[5:7]
fs["ym"] = fs.game_day.str[:7]
KS = (10, 15, 20, 25)
for k in KS:
    fs[f"NO{k}"] = (fs.R <= k).astype(float)      # NO Over close+k
    fs[f"YES{k}"] = (fs.R >= -k).astype(float)    # YES Over close-k
RUNGS = [f"NO{k}" for k in KS] + [f"YES{k}" for k in KS]
RES = {}


def cl_ols(y, X, cl):
    """OLS with cluster-robust SE. X includes the intercept column."""
    X = np.asarray(X, float); y = np.asarray(y, float)
    XtX = np.linalg.inv(X.T @ X)
    b = XtX @ X.T @ y
    e = y - X @ b
    df = pd.DataFrame(X * e[:, None]); df["c"] = np.asarray(cl)
    S = df.groupby("c").sum().values
    V = XtX @ (S.T @ S) @ XtX
    return b, np.sqrt(np.diag(V))


def slope(d, x, y, controls=()):
    xs = (d[x] - d[x].mean()) / d[x].std()
    X = np.column_stack([np.ones(len(d)), xs] + [(d[c] - d[c].mean()) / d[c].std() for c in controls])
    b, se = cl_ols(d[y].values, X, d.game_day.values)
    return float(b[1]), float(b[1] / se[1])


def diff(d, flag, y):
    X = np.column_stack([np.ones(len(d)), d[flag].astype(float)])
    b, se = cl_ols(d[y].values, X, d.game_day.values)
    return float(b[1]), float(b[1] / se[1])


def cl_mean_z(v, cl):
    s = pd.DataFrame({"v": v, "c": cl}).groupby("c").v.agg(["sum", "size"])
    m = v.mean()
    se = np.sqrt(((s["sum"] - s["size"] * m) ** 2).sum()) / len(v)
    return float(m), float(m / se) if se > 0 else 0.0


# ---------- A. the frozen steal flag, season by season ----------
fs["flag_frozen"] = fs.sx >= 0.10333
# as-of top-third cut: earlier feature-set games of the same season (150+), else previous season's cut
fs["cut_asof"] = np.nan
prev_cut = np.nan
for s, d in fs.groupby("season"):
    days = d.game_day.values; sx = d.sx.values; cuts = np.full(len(d), np.nan)
    for day in pd.unique(days):
        m = days < day
        cuts[days == day] = np.quantile(sx[m], 2 / 3) if m.sum() >= 150 else prev_cut
    fs.loc[d.index, "cut_asof"] = cuts
    prev_cut = np.quantile(sx, 2 / 3)
fs["flag_asof"] = fs.sx >= fs.cut_asof
print("== A. flagged vs unflagged, hit rate (pp diff, date-clustered z) ==")
A = {}
for flag in ("flag_frozen", "flag_asof"):
    for s in (2024, 2025, 2026, 2027, "2024-26", "all"):
        d = fs if s == "all" else (fs[fs.season <= 2026] if s == "2024-26" else fs[fs.season == s])
        d = d[d.cut_asof.notna()] if flag == "flag_asof" else d
        row = {"n_flag": int(d[flag].sum()), "n_not": int((~d[flag]).sum()),
               "R_flag": round(d[d[flag]].R.mean(), 2), "R_not": round(d[~d[flag]].R.mean(), 2)}
        b, z = diff(d, flag, "R"); row["R_diff_z"] = round(z, 2)
        for r in ("YES15", "YES20", "YES25", "NO15", "NO20", "NO25"):
            b, z = diff(d, flag, r)
            row[r] = [round(100 * d[d[flag]][r].mean(), 1), round(100 * d[~d[flag]][r].mean(), 1), round(100 * b, 1), round(z, 2)]
        A[f"{flag}|{s}"] = row
        print(flag, s, json.dumps(row))
RES["A_flag"] = A

# ---------- B. continuous slopes on the signed residual, the miss size and realised pace ----------
FEATS = ["P", "mm", "ixT", "cx", "sch", "sx", "al_sum", "f_sum", "nx"]
fs["absR"] = fs.R.abs()
fs["paceres"] = fs.tempo - fs.P
fs["fav"] = fs.home_spread.abs()
print("== B. slope per SD (z): R | R with controls(total,|spread|) | absR | absR with control(total) | pace residual ==")
B = {}
for s in (2024, 2025, 2026, 2027, "all"):
    d = fs if s == "all" else fs[fs.season == s]
    d = d[d.home_spread.notna()]
    for x in FEATS:
        r1 = slope(d, x, "R"); r2 = slope(d, x, "R", ("total", "fav"))
        r3 = slope(d, x, "absR"); r4 = slope(d, x, "absR", ("total",)); r5 = slope(d, x, "paceres")
        B[f"{s}|{x}"] = [round(v, 3) for v in (*r1, *r2, *r3, *r4, *r5)]
        print(s, x, len(d), " R %.2f (%.1f) | ctl %.2f (%.1f) | abs %.2f (%.1f) | abs ctl %.2f (%.1f) | pace %.2f (%.1f)" % (*r1, *r2, *r3, *r4, *r5))
RES["B_slopes"] = B

print("== C. sx -> R by month of season, seasons pooled; and by season-month ==")
C = {}
for m, d in fs.groupby("month"):
    b, z = slope(d, "sx", "R")
    C[m] = [len(d), round(b, 2), round(z, 2)]
    print(m, len(d), "slope %.2f z %.2f" % (b, z), " by season:",
          {int(s): round(slope(dd, "sx", "R")[1], 1) for s, dd in d.groupby("season") if len(dd) > 150})
RES["C_month"] = C

# ---------- D. expanding walk-forward by calendar month ----------
def fit_logit(x, y, ridge=4.0):
    b0 = np.log(y.mean() / (1 - y.mean())); b1 = 0.0
    for _ in range(25):
        p = 1 / (1 + np.exp(-(b0 + b1 * x)))
        w = p * (1 - p)
        g0 = (y - p).sum(); g1 = ((y - p) * x).sum() - ridge * b1
        h00 = w.sum(); h01 = (w * x).sum(); h11 = (w * x * x).sum() + ridge
        det = h00 * h11 - h01 * h01
        d0 = (h11 * g0 - h01 * g1) / det; d1 = (h00 * g1 - h01 * g0) / det
        b0 += d0; b1 += d1
        if abs(d0) + abs(d1) < 1e-9:
            break
    return b0, b1


blocks = sorted(fs.ym.unique())
test_blocks = [b for b in blocks if b >= "2024-11"]       # first test block: the second season
rows = []
for tb in test_blocks:
    tr = fs[fs.ym < tb]; te = fs[fs.ym == tb]
    if len(te) == 0:
        continue
    for x in FEATS:
        mu, sd = tr[x].mean(), tr[x].std()
        xtr = ((tr[x] - mu) / sd).values; xte = ((te[x] - mu) / sd).values
        for r in RUNGS:
            ytr = tr[r].values; yte = te[r].values
            pb = ytr.mean()
            b0, b1 = fit_logit(xtr, ytr)
            pc = 1 / (1 + np.exp(-(b0 + b1 * xte)))
            rows.append(pd.DataFrame({"blk": tb, "day": te.game_day.values, "season": te.season.values, "feat": x, "rung": r,
                                      "y": yte, "pb": pb, "pc": pc, "b1": b1}))
wf = pd.concat(rows, ignore_index=True)
wf["d"] = (wf.pc - wf.y) ** 2 - (wf.pb - wf.y) ** 2
wf.to_csv(os.path.join(OUT, "wf928.csv.gz"), index=False, compression="gzip")
print("== D. walk-forward Brier change x1e5 (z); test games:", wf[(wf.feat == "P") & (wf.rung == "NO10")].shape[0],
      "blocks:", len(test_blocks), "==")
D = {}
for x in FEATS:
    w = wf[wf.feat == x]
    cells = {}
    for r in RUNGS:
        m, z = cl_mean_z(w[w.rung == r].d.values, w[w.rung == r].day.values)
        cells[r] = [round(1e5 * m, 1), round(z, 2)]
    w90 = w[w.rung.isin(["NO20", "NO25", "YES20", "YES25"])]
    m, z = cl_mean_z(w.d.values, w.day.values); cells["pooled"] = [round(1e5 * m, 1), round(z, 2)]
    m, z = cl_mean_z(w90.d.values, w90.day.values); cells["k20plus"] = [round(1e5 * m, 1), round(z, 2)]
    by = {int(s): round(1e5 * ww.d.mean(), 1) for s, ww in w90.groupby("season")}
    cells["k20plus_by_season"] = by
    cells["mean_b1_YES20"] = round(float(w[w.rung == "YES20"].groupby("blk").b1.first().mean()), 3)
    D[x] = cells
    print(x, json.dumps(cells))
base = wf[wf.feat == "P"]
RES["D_wf"] = D
RES["D_base"] = {r: [round(float(base[base.rung == r].pb.mean()), 4), round(float(base[base.rung == r].y.mean()), 4),
                     round(float(((base[base.rung == r].pb - base[base.rung == r].y) ** 2).mean()), 5)] for r in RUNGS}
print("baseline pooled prob / realised / Brier:", RES["D_base"])

print("== D2. calibration buckets, sx challenger, all rungs (walk-forward) ==")
w = wf[wf.feat == "sx"]
bins = [0, .75, .85, .90, .93, .95, 1.01]
w = w.assign(bk=pd.cut(w.pc, bins, right=False))
cal = w.groupby("bk", observed=True).agg(n=("y", "size"), chal=("pc", "mean"), base=("pb", "mean"), real=("y", "mean")).round(4)
print(cal.to_string()); RES["D2_cal_sx"] = json.loads(cal.reset_index().astype({"bk": str}).to_json(orient="records"))
# flag as-of walk-forward at YES20 by season-month
print("== D3. as-of top-third flag: YES20 flagged minus unflagged by season ==")
d = fs[fs.cut_asof.notna()]
print(d.groupby(["season", "flag_asof"]).agg(n=("YES20", "size"), YES15=("YES15", "mean"), YES20=("YES20", "mean"),
                                              YES25=("YES25", "mean"), NO15=("NO15", "mean"), NO20=("NO20", "mean"), NO25=("NO25", "mean")).round(4).to_string())

# ---------- E. dispersion: does pace or mismatch widen or narrow the tails? ----------
print("== E. tails by as-of pace tercile (cuts from earlier games in season, 150+) ==")
fs["ptile"] = np.nan
for s, d in fs.groupby("season"):
    days = d.game_day.values; v = d.tsum.values; t = np.full(len(d), np.nan)
    for day in pd.unique(days):
        m = days < day
        if m.sum() >= 150:
            q1, q2 = np.quantile(v[m], [1 / 3, 2 / 3]); sel = days == day
            t[sel] = np.where(v[sel] < q1, 0, np.where(v[sel] < q2, 1, 2))
    fs.loc[d.index, "ptile"] = t
fs["both20"] = (fs.absR <= 20).astype(float)
E = fs[fs.ptile.notna()].groupby("ptile").agg(n=("R", "size"), line=("total", "mean"), R=("R", "mean"), sd=("R", "std"),
                                              NO15=("NO15", "mean"), NO20=("NO20", "mean"), NO25=("NO25", "mean"),
                                              YES15=("YES15", "mean"), YES20=("YES20", "mean"), YES25=("YES25", "mean"),
                                              both20=("both20", "mean")).round(4)
print(E.to_string()); RES["E_pace_tercile"] = json.loads(E.reset_index().to_json(orient="records"))
d = fs[fs.ptile.notna()].copy(); d["slow"] = d.ptile == 0; d["fast"] = d.ptile == 2
for r in ("NO20", "NO25", "YES20", "YES25", "both20"):
    print(r, "slow-vs-rest pp %.1f z %.2f | fast-vs-rest pp %.1f z %.2f" % (
        100 * diff(d, "slow", r)[0], diff(d, "slow", r)[1], 100 * diff(d, "fast", r)[0], diff(d, "fast", r)[1]))
    RES.setdefault("E_tests", {})[r] = [round(100 * diff(d, "slow", r)[0], 2), round(diff(d, "slow", r)[1], 2),
                                         round(100 * diff(d, "fast", r)[0], 2), round(diff(d, "fast", r)[1], 2)]
# relative tails: distance as a share of the line (a slow game has a smaller line)
fs["relR"] = fs.R / fs.total
print("relative miss |R|/line slope on P per SD: %.4f z %.2f" % slope(fs, "P", "absR") if False else
      "abs(relR) slope on P: %.5f (z %.2f)" % slope(fs.assign(arel=fs.relR.abs()), "P", "arel"))

# ---------- F. spreads and favourites ----------
print("== F. spreads ==")
g = fs[fs.home_spread.notna()].copy()
g["M"] = g.marg + g.home_spread                 # home margin against the spread
g["absM"] = g.M.abs()
g["favM"] = np.where(g.home_spread <= 0, g.M, -g.M)   # favourite's margin against the spread
F = {}
for x in ("P", "mm", "sx", "cx"):
    F[x] = [round(v, 3) for v in (*slope(g, x, "absM"), *slope(g, x, "absM", ("fav",)), *slope(g, x, "favM"))]
    print(x, "absM %.2f (%.1f) | absM ctl fav %.2f (%.1f) | favM %.2f (%.1f)" % tuple(F[x]))
g["covm10"] = (g.favM >= -10).astype(float); g["covm15"] = (g.favM >= -15).astype(float)
g["nop10"] = (g.favM <= 10).astype(float); g["nop15"] = (g.favM <= 15).astype(float)
T = g[g.ptile.notna()].groupby("ptile").agg(n=("M", "size"), sdM=("M", "std"), fav_m10=("covm10", "mean"), fav_m15=("covm15", "mean"),
                                            dog_p10=("nop10", "mean"), dog_p15=("nop15", "mean")).round(4)
print(T.to_string()); F["tercile"] = json.loads(T.reset_index().to_json(orient="records"))
ml = g[g.home_ml.notna() & g.away_ml.notna()].copy()
imp = lambda o: np.where(o < 0, -o / (-o + 100), 100 / (o + 100))
ph = imp(ml.home_ml.values); pa = imp(ml.away_ml.values); ml["ph"] = ph / (ph + pa)
ml["pf"] = np.maximum(ml.ph, 1 - ml.ph); ml["fwin"] = np.where(ml.ph >= .5, ml.marg > 0, ml.marg < 0).astype(float)
hv = ml[(ml.pf >= .85) & ml.ptile.notna()].copy(); hv["res"] = hv.fwin - hv.pf
print("heavy favourites (no-vig 85%+):", len(hv), "won %.4f implied %.4f" % (hv.fwin.mean(), hv.pf.mean()))
print(hv.groupby("ptile").agg(n=("fwin", "size"), won=("fwin", "mean"), implied=("pf", "mean")).round(4).to_string())
print("slope of (win - implied) per SD of P: %.4f (z %.2f); of mm: %.4f (z %.2f)" % (*slope(hv, "P", "res"), *slope(hv, "mm", "res")))
F["heavy"] = {"n": len(hv), "won": round(hv.fwin.mean(), 4), "implied": round(hv.pf.mean(), 4),
              "slope_P": [round(v, 4) for v in slope(hv, "P", "res")], "slope_mm": [round(v, 4) for v in slope(hv, "mm", "res")],
              "by_tercile": json.loads(hv.groupby("ptile").agg(n=("fwin", "size"), won=("fwin", "mean"), implied=("pf", "mean")).round(4).reset_index().to_json(orient="records"))}
RES["F_spread"] = F
json.dump(RES, open(os.path.join(OUT, "res928.json"), "w"), indent=1)
print("feature-set games:", len(fs), "by season", fs.groupby("season").size().to_dict())
