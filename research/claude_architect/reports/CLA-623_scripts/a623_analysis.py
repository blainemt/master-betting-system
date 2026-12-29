#!/usr/bin/env python3
"""CLA-623: NCAAB-01 foul drawing vs opponent foul rate x steam / injury news / live halftime.

Read-only. Inputs are earlier CLA extracts (JSONL) only; no SQLite, no network.
All rows are restricted to dates before 2026-12-27 (holdout seal).
Writes JSON results to CLA-623_scripts/out_*.json and prints a compact summary.
"""
import json, math, os, sys
from collections import defaultdict
import numpy as np

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = os.path.join(R, "CLA-623_scripts")
SEAL = "2026-12-27"
NOV_CUTS = (-0.0094, 0.0381)  # CLA-344 fixed November tercile cuts of w


def jl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def ols(X, y):
    """OLS with HC1 robust SE. X includes intercept column. Returns beta, se, t, n."""
    X = np.asarray(X, float); y = np.asarray(y, float)
    n, k = X.shape
    XtX = np.linalg.inv(X.T @ X)
    b = XtX @ X.T @ y
    e = y - X @ b
    S = (X * e[:, None]).T @ (X * e[:, None])
    V = XtX @ S @ XtX * n / max(n - k, 1)
    se = np.sqrt(np.diag(V))
    return b, se, b / se, n


def cluster_mean(vals, clusters):
    """Mean and game-clustered SE of a residual."""
    g = defaultdict(list)
    for v, c in zip(vals, clusters):
        g[c].append(v)
    n = len(vals)
    if n == 0:
        return None
    m = sum(vals) / n
    G = len(g)
    s = sum((sum(v) - len(v) * m) ** 2 for v in g.values())
    se = math.sqrt(s * G / max(G - 1, 1)) / n if G > 1 else float("nan")
    return dict(n=n, games=G, mean=round(m, 4), se=round(se, 4), z=round(m / se, 2) if se and se > 0 else None)


def demean_by(vals, keys):
    g = defaultdict(list)
    for v, k in zip(vals, keys):
        g[k].append(v)
    mu = {k: sum(v) / len(v) for k, v in g.items()}
    return [v - mu[k] for v, k in zip(vals, keys)]


def prop_z(h1, n1, h0, n0):
    if n1 == 0 or n0 == 0:
        return None
    p1, p0 = h1 / n1, h0 / n0
    p = (h1 + h0) / (n1 + n0)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n0))
    return round((p1 - p0) / se, 2) if se > 0 else None


# ---------------------------------------------------------------- load
g344 = {r["id"]: r for r in jl(f"{R}/CLA-344_scripts/g344.jsonl") if r["day"] < SEAL}
dk = {r["g"]: r for r in jl(f"{R}/CLA-113_scripts/games_ncaab.jsonl") if r["d"] < SEAL}
half = {r["gid"]: r for r in jl(f"{R}/CLA-527_scripts/h_ncaab.jsonl") if r["d"] < SEAL}
pl = [r for r in jl(f"{R}/CLA-344_scripts/pl344.jsonl")]
kal = [r for r in jl(f"{R}/CLA-344_scripts/kal_ncaab_src.jsonl") if r["tip"][:10] < SEAL]


def wfeat(g):
    if g["hf"]["g"] < 3 or g["af"]["g"] < 3:
        return None
    return g["xh"] + g["xa"] - 2 * g["Lp"]


def wclass(w, cuts=NOV_CUTS):
    return "HI" if w >= cuts[1] else ("LO" if w < cuts[0] else "MID")


res = {}

# ---------------------------------------------------------------- A. steam absorption
rows = []
for gid, g in g344.items():
    w = wfeat(g)
    d = dk.get(gid)
    if w is None or d is None or d.get("to") is None or d.get("tc") is None or d.get("ft") is None:
        continue
    rows.append(dict(gid=gid, day=g["day"], w=w, to=d["to"], tc=d["tc"], ft=d["ft"],
                     so=d.get("so"), sc=d.get("sc"), hm=d.get("hm"),
                     gh=g["xh"] - g["xa"], ot=g["ot"]))
ws = np.array([r["w"] for r in rows]); wsd = ws.std()
res["A_n"] = len(rows); res["A_w_sd"] = round(float(wsd), 5)
days = [r["day"] for r in rows]
x = demean_by([r["w"] / wsd for r in rows], days)
A = {}
for name, f in [("steam_tc_minus_to", lambda r: r["tc"] - r["to"]),
                ("final_minus_close", lambda r: r["ft"] - r["tc"]),
                ("final_minus_open", lambda r: r["ft"] - r["to"])]:
    y = demean_by([f(r) for r in rows], days)
    b, se, t, n = ols(np.column_stack([np.ones(len(x)), x]), y)
    A[name] = dict(slope_per_sd=round(b[1], 3), se=round(se[1], 3), t=round(t[1], 2), n=n)
A["absorbed_share"] = round(A["steam_tc_minus_to"]["slope_per_sd"] / A["final_minus_open"]["slope_per_sd"], 3) \
    if A["final_minus_open"]["slope_per_sd"] != 0 else None
# Split halves by date for decay check
for tag, cond in [("pre_dec05", lambda r: r["day"] < "2026-12-05"), ("dec05_on", lambda r: r["day"] >= "2026-12-05")]:
    sub = [r for r in rows if cond(r)]
    xx = demean_by([r["w"] / wsd for r in sub], [r["day"] for r in sub])
    for name, f in [("steam", lambda r: r["tc"] - r["to"]), ("fmc", lambda r: r["ft"] - r["tc"])]:
        y = demean_by([f(r) for r in sub], [r["day"] for r in sub])
        b, se, t, n = ols(np.column_stack([np.ones(len(xx)), xx]), y)
        A[f"{tag}_{name}"] = dict(slope_per_sd=round(b[1], 3), t=round(t[1], 2), n=n)
# Spread: home foul-drawing advantage gh vs spread steam and cover residual
srows = [r for r in rows if r["so"] is not None and r["sc"] is not None and r["hm"] is not None]
gsd = np.std([r["gh"] for r in srows])
xs = demean_by([r["gh"] / gsd for r in srows], [r["day"] for r in srows])
for name, f in [("home_spread_steam", lambda r: -(r["sc"] - r["so"])),  # + = moved toward home
                ("home_cover_resid", lambda r: r["hm"] + r["sc"])]:
    y = demean_by([f(r) for r in srows], [r["day"] for r in srows])
    b, se, t, n = ols(np.column_stack([np.ones(len(xs)), xs]), y)
    A[name] = dict(slope_per_sd_gap=round(b[1], 3), se=round(se[1], 3), t=round(t[1], 2), n=n)
res["A"] = A

# ---------------------------------------------------------------- A2. tail cells: w class x steam direction
A2 = {}
for k in (15, 20):
    cells = defaultdict(lambda: [0, 0])
    for r in rows:
        mv = r["tc"] - r["to"]
        sdir = "UP" if mv >= 2 else ("DOWN" if mv <= -2 else "FLAT")
        hit = 1 if r["ft"] < r["tc"] + k else 0     # NO Over close+k
        for key in (f"{wclass(r['w'])}|{sdir}", f"{wclass(r['w'])}|ALL", f"ALL|{sdir}", "ALL|ALL"):
            cells[key][0] += hit; cells[key][1] += 1
    out = {}
    for key, (h, n) in sorted(cells.items()):
        out[key] = dict(n=n, hit=round(h / n, 4))
    # z of each HI cell vs the rest of the same steam bucket
    for sdir in ("UP", "FLAT", "DOWN", "ALL"):
        h1, n1 = cells[f"HI|{sdir}"]
        h0 = sum(cells[f"{c}|{sdir}"][0] for c in ("MID", "LO")); n0 = sum(cells[f"{c}|{sdir}"][1] for c in ("MID", "LO"))
        out[f"z_HI_vs_rest|{sdir}"] = prop_z(h1, n1, h0, n0)
    A2[f"no_over_close_plus_{k}"] = out
    # mirror: YES Over close-k (game total > close - k)
    cells = defaultdict(lambda: [0, 0])
    for r in rows:
        mv = r["tc"] - r["to"]
        sdir = "UP" if mv >= 2 else ("DOWN" if mv <= -2 else "FLAT")
        hit = 1 if r["ft"] > r["tc"] - k else 0
        for key in (f"{wclass(r['w'])}|{sdir}", f"{wclass(r['w'])}|ALL"):
            cells[key][0] += hit; cells[key][1] += 1
    A2[f"yes_over_close_minus_{k}"] = {key: dict(n=n, hit=round(h / n, 4)) for key, (h, n) in sorted(cells.items())}
res["A2"] = A2

# ---------------------------------------------------------------- B. live halftime: pre-game matchup prior + H1 whistle
brows = []
for gid, h in half.items():
    g = g344.get(gid)
    if g is None:
        continue
    w = wfeat(g)
    if w is None or h.get("w1") is None or h.get("s1") is None or h.get("ou") is None:
        continue
    brows.append(dict(gid=gid, day=h["d"], ou=h["ou"], w1=h["w1"], w2=h["w2"], s1=h["s1"], s2=h["s2"],
                      ot=h["ot"], wz=w / wsd))
brows.sort(key=lambda r: r["day"])
B = {"n": len(brows)}
nb = [r for r in brows if not r["ot"]]
B["n_no_ot"] = len(nb)
w1m, w1s = np.mean([r["w1"] for r in nb]), np.std([r["w1"] for r in nb])
# B1: does the pre-game matchup predict H1 and H2 whistle; does it add to w1 for w2?
X = np.column_stack([np.ones(len(nb)), [r["wz"] for r in nb]])
b, se, t, n = ols(X, [r["w1"] for r in nb]); B["w1_on_wz"] = dict(b=round(b[1], 3), t=round(t[1], 2), n=n)
b, se, t, n = ols(X, [r["w2"] for r in nb]); B["w2_on_wz"] = dict(b=round(b[1], 3), t=round(t[1], 2), n=n)
X = np.column_stack([np.ones(len(nb)), [r["w1"] for r in nb], [r["wz"] for r in nb]])
b, se, t, n = ols(X, [r["w2"] for r in nb]); B["w2_on_w1_wz"] = dict(b_w1=round(b[1], 3), t_w1=round(t[1], 2), b_wz=round(b[2], 3), t_wz=round(t[2], 2), n=n)
# B2: second-half points beyond close and H1 score
def design(rs, arm):
    cols = [np.ones(len(rs)), [r["ou"] for r in rs], [r["s1"] for r in rs]]
    if arm in ("w1", "w1wz", "surp"):
        cols.append([(r["w1"] - w1m) / w1s for r in rs])
    if arm in ("wz", "w1wz"):
        cols.append([r["wz"] for r in rs])
    return np.column_stack(cols)
for arm in ("base", "w1", "wz", "w1wz"):
    b, se, t, n = ols(design(nb, arm), [r["s2"] for r in nb])
    B[f"s2_{arm}"] = dict(coefs=[round(v, 3) for v in b], t=[round(v, 2) for v in t], n=n)
# B3: walk-forward halftime NO Over tail (p ~ 0.90 under base), 4 date folds
udays = sorted({r["day"] for r in nb})
fold_edges = [udays[int(len(udays) * q)] for q in (0.4, 0.55, 0.7, 0.85)] + ["9999"]
wf = []
for i in range(4):
    lo, hi = fold_edges[i], fold_edges[i + 1]
    tr = [r for r in nb if r["day"] < lo]; te = [r for r in nb if lo <= r["day"] < hi]
    if len(tr) < 200 or len(te) < 50:
        continue
    yt = np.array([r["s2"] for r in tr])
    bb, *_ = ols(design(tr, "base"), yt)
    sig = float(np.std(yt - design(tr, "base") @ bb))
    line = design(te, "base") @ bb + 1.2816 * sig          # in-house halftime NO line, ~90% under base
    fold = dict(lo=lo, hi=hi, n_train=len(tr), n_test=len(te), sigma=round(sig, 2))
    ys = np.array([r["s2"] for r in te]); hit = (ys < line).astype(float)
    fold["hit"] = round(float(hit.mean()), 4)
    for arm in ("base", "w1", "wz", "w1wz"):
        ba, *_ = ols(design(tr, arm), yt)
        sa = float(np.std(yt - design(tr, arm) @ ba))
        mu = design(te, arm) @ ba
        p = np.array([0.5 * (1 + math.erf((l - m) / (sa * math.sqrt(2)))) for l, m in zip(line, mu)])
        fold[f"brier_{arm}"] = round(float(np.mean((p - hit) ** 2)), 5)
        fold[f"mean_p_{arm}"] = round(float(p.mean()), 4)
        # flagged gate: arm says p < 0.85 -> veto; hit rate of kept vs vetoed
        keep = p >= 0.85
        fold[f"kept_{arm}"] = [int(keep.sum()), round(float(hit[keep].mean()), 4) if keep.any() else None,
                               int((~keep).sum()), round(float(hit[~keep].mean()), 4) if (~keep).any() else None]
    wf.append(fold)
B["walkforward"] = wf
for arm in ("w1", "wz", "w1wz"):
    d = [f["brier_base"] - f[f"brier_{arm}"] for f in wf]
    m = float(np.mean(d)); s = float(np.std(d, ddof=1)) if len(d) > 1 else float("nan")
    B[f"wf_brier_gain_{arm}"] = dict(per_fold=[round(v, 5) for v in d], mean=round(m, 5),
                                     t=round(m / (s / math.sqrt(len(d))), 2) if s and s > 0 else None)
res["B"] = B

# ---------------------------------------------------------------- C. injury-news proxy: top foul drawer missing
by_team = defaultdict(lambda: defaultdict(list))
gday = {}
for r in pl:
    by_team[r["t"]][r["id"]].append(r); gday[r["id"]] = r["dayn"]
crow = []
for t, games in by_team.items():
    order = sorted(games, key=lambda gid: gday[gid])
    for i in range(1, len(order)):
        prev, cur = order[i - 1], order[i]
        g = g344.get(cur)
        if g is None or g["day"] >= SEAL:
            continue
        cur_ids = {r["aid"] for r in games[cur]}
        missing = [r for r in games[prev] if r["aid"] not in cur_ids and r["n"] >= 5 and r["mm"] >= 20]
        drawer_out = any(r["fm"] >= 4.0 for r in missing)
        other_out = (not drawer_out) and len(missing) > 0
        home = games[cur][0]["home"]
        side = g["rh"] if home else g["ra"]
        fexp = g["fh"] if home else g["fa"]
        if side["fga"] <= 0:
            continue
        fta_resid = side["fta"] - fexp * side["fga"]
        d = dk.get(cur)
        steam = (d["tc"] - d["to"]) if d and d.get("tc") is not None and d.get("to") is not None else None
        it = games[cur][0].get("it"); tp = games[cur][0].get("tpm")
        crow.append(dict(gid=cur, cls="DRAWER_OUT" if drawer_out else ("OTHER_OUT" if other_out else "NONE"),
                         fta_resid=fta_resid, steam=steam,
                         pts_resid=(side["pts"] - it) if it is not None else None))
C = {}
for cls in ("DRAWER_OUT", "OTHER_OUT", "NONE"):
    s = [r for r in crow if r["cls"] == cls]
    C[cls] = dict(
        n=len(s),
        fta_resid=cluster_mean([r["fta_resid"] for r in s], [r["gid"] for r in s]),
        team_pts_minus_implied=cluster_mean([r["pts_resid"] for r in s if r["pts_resid"] is not None],
                                            [r["gid"] for r in s if r["pts_resid"] is not None]),
        game_total_steam=cluster_mean([r["steam"] for r in s if r["steam"] is not None],
                                      [r["gid"] for r in s if r["steam"] is not None]))
res["C"] = C

# ---------------------------------------------------------------- D. real Kalshi legs: w class x Kalshi quote move
D = {}
drows = []
for r in kal:
    g = g344.get(r["gid"])
    if g is None or r.get("lm") is None or r.get("la") is None or r.get("fm") is None or r.get("hit") is None:
        continue
    if round((r["la"] - r["lm"]) * 1000) > 25:      # CLA-344 width filter (integer mills)
        continue
    w = wfeat(g)
    if w is None:
        continue
    if r["lm"] < 0.85:
        continue
    mv = r["lm"] - r["fm"]
    sdir = "TOWARD" if mv >= 0.03 else ("AWAY" if mv <= -0.03 else "FLAT")
    fam = r["m"]
    if fam == "total":
        fam = "total_NO_over" if r["sd"] == "no" else "total_YES_over"
    drows.append(dict(gid=r["gid"], fam=fam, wc=wclass(w), sdir=sdir, res=r["hit"] - r["lm"], resa=r["hit"] - r["la"]))
for fam in sorted({r["fam"] for r in drows}) + ["ALL"]:
    for wc in ("HI", "MID", "LO", "ALL"):
        for sdir in ("TOWARD", "FLAT", "AWAY", "ALL"):
            s = [r for r in drows if (fam == "ALL" or r["fam"] == fam) and (wc == "ALL" or r["wc"] == wc) and (sdir == "ALL" or r["sdir"] == sdir)]
            if len(s) < 20:
                continue
            D[f"{fam}|{wc}|{sdir}"] = dict(vs_mid=cluster_mean([r["res"] for r in s], [r["gid"] for r in s]),
                                           vs_ask_mean=round(sum(r["resa"] for r in s) / len(s), 4))
res["D_n"] = len(drows)
res["D"] = D

json.dump(res, open(os.path.join(OUT, "out_a623.json"), "w"), indent=1)
print(json.dumps({k: res[k] for k in ("A_n", "A_w_sd", "A", "B")}, indent=0)[:6000])
print("C", json.dumps(C))
print("D_n", res["D_n"])
