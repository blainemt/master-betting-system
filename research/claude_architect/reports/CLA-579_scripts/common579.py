"""CLA-579 shared helpers. Research/shadow only. Reads JSONL extracts only; never a database."""
import json, re, math
from collections import defaultdict
import numpy as np

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-579_scripts/"


def load(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def tier(n):
    return "U0" if n == 0 else ("T1_29" if n < 30 else "E30")


def parse_ticker(t):
    """SERIES-DATEGAME-PLAYERTOKEN-THR for props; game lines have 2 or 3 parts."""
    p = t.split("-")
    out = {"ser": p[0], "game": p[1] if len(p) > 1 else "", "player": None, "thr": None}
    if len(p) >= 4:
        out["player"] = p[2]
        try:
            out["thr"] = float(p[3])
        except ValueError:
            pass
    elif len(p) == 3 and re.match(r"^[A-Z]{2,4}[A-Z0-9]*\d+$", p[2]) and re.search(r"[A-Z]{3,}\d", p[2]):
        # props whose threshold is fused, e.g. KXNBA2DPROT-...-SASVWEMBANYAMA1 (no threshold)
        out["player"] = p[2]
    return out


def stat_family(ser):
    return ser.replace("PROT", "")


def player_base(tok):
    """Strip jersey digits: PHXMBRIDGES22 -> PHXMBRIDGES."""
    return re.sub(r"\d+$", "", tok or "")


def cell(rows, key="e"):
    """Mean residual (pp) and game-clustered z, matching CLA-551 README convention."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    r = np.array([x[key] for x in rows], float)
    G = defaultdict(float)
    for x in rows:
        G[x["gk"]] += x[key]
    s = math.sqrt(sum(v * v for v in G.values()))
    m = r.mean()
    z = (m / (s / n)) if s > 0 else None
    return {"n": n, "G": len(G), "D": len({x["d"] for x in rows}),
            "d_pp": round(m * 100, 2), "z": (round(z, 2) if z is not None else None)}


def demean(rows, keyf, src="r", dst="e"):
    g = defaultdict(list)
    for x in rows:
        g[keyf(x)].append(x)
    for v in g.values():
        mu = sum(x[src] for x in v) / len(v)
        for x in v:
            x[dst] = x[src] - mu
    return rows


def ols_cluster(X, y, clusters, names):
    """OLS with game-clustered (CR0) SEs. X includes all regressors already (FE via demeaning)."""
    X = np.asarray(X, float); y = np.asarray(y, float)
    XtX_inv = np.linalg.pinv(X.T @ X)
    b = XtX_inv @ X.T @ y
    u = y - X @ b
    meat = np.zeros((X.shape[1], X.shape[1]))
    idx = defaultdict(list)
    for i, c in enumerate(clusters):
        idx[c].append(i)
    for ii in idx.values():
        s = X[ii].T @ u[ii]
        meat += np.outer(s, s)
    V = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    return {nm: {"b_pp": round(100 * bb, 2), "se_pp": round(100 * ss, 2),
                 "t": (round(bb / ss, 2) if ss > 0 else None)} for nm, bb, ss in zip(names, b, se)}


def fe_demean_matrix(X, y, groups):
    X = np.asarray(X, float).copy(); y = np.asarray(y, float).copy()
    idx = defaultdict(list)
    for i, g in enumerate(groups):
        idx[g].append(i)
    for ii in idx.values():
        X[ii] -= X[ii].mean(axis=0)
        y[ii] -= y[ii].mean()
    return X, y


def dump(obj, name):
    with open(OUT + name, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
