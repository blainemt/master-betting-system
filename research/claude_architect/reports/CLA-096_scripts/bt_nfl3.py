"""CLA-096 re-run: robustness of the NFL wind result (bt_nfl2.py).

(a) week-clustered SE on the windy-minus-calm gap, (b) control for the level of the closing total and for cold,
(c) closing-total bands, (d) permutation of wind labels within season, (e) floors at 15+ mph.
Wind is the OBSERVED nflverse value. Read-only on data/raw/nfl_games.csv.
usage (repo root): python3 -I research/claude_architect/reports/CLA-096_scripts/bt_nfl3.py
"""
import csv
import json
import math
import random
from collections import defaultdict

PATH = "data/raw/nfl_games.csv"


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def load():
    rows = []
    for r in csv.DictReader(open(PATH)):
        tl, hs, as_ = fnum(r["total_line"]), fnum(r["home_score"]), fnum(r["away_score"])
        if tl is None or hs is None or as_ is None or r["game_type"] != "REG":
            continue
        rows.append(dict(s=int(r["season"]), wk=int(r["week"]), tl=tl, resid=hs + as_ - tl, roof=r["roof"], wind=fnum(r["wind"]), temp=fnum(r["temp"])))
    return rows


def cell(r):
    if r["roof"] in ("dome", "closed"):
        return "indoor"
    if r["wind"] is None:
        return "missing"
    return "calm" if r["wind"] < 10 else "windy"


def solve(A, b):
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(M[k][i]))
        M[i], M[p] = M[p], M[i]
        d = M[i][i]
        M[i] = [v / d for v in M[i]]
        for k in range(n):
            if k != i:
                f = M[k][i]
                M[k] = [a - f * c for a, c in zip(M[k], M[i])]
    return [M[i][n] for i in range(n)]


def inv(A):
    n = len(A)
    cols = [solve(A, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def ols_cluster(X, y, cl):
    """OLS with cluster-robust (sandwich) SE."""
    k = len(X[0])
    XtX = [[sum(x[i] * x[j] for x in X) for j in range(k)] for i in range(k)]
    Xty = [sum(x[i] * yy for x, yy in zip(X, y)) for i in range(k)]
    b = solve(XtX, Xty)
    V = inv(XtX)
    g = defaultdict(lambda: [0.0] * k)
    for x, yy, c in zip(X, y, cl):
        e = yy - sum(bi * xi for bi, xi in zip(b, x))
        v = g[c]
        for i in range(k):
            v[i] += x[i] * e
    G = len(g)
    meat = [[sum(v[i] * v[j] for v in g.values()) for j in range(k)] for i in range(k)]
    VM = [[sum(V[i][a] * meat[a][j] for a in range(k)) for j in range(k)] for i in range(k)]
    S = [[sum(VM[i][a] * V[a][j] for a in range(k)) * G / (G - 1) for j in range(k)] for i in range(k)]
    return b, [math.sqrt(S[i][i]) for i in range(k)], G


def main():
    rows = load()
    out = {}
    te = [r for r in rows if 2014 <= r["s"] <= 2025 and cell(r) != "missing"]
    out["test_window"] = "regular season 2014-2025, wind known or indoor"
    out["n"] = len(te)
    out["n_windy"] = sum(1 for r in te if cell(r) == "windy")
    for k in (10.5, 14.5, 17.5):
        y = [1.0 if r["resid"] < k else 0.0 for r in te]
        cl = [(r["s"], r["wk"]) for r in te]
        # (a) gap, week-clustered
        b, se, G = ols_cluster([[1.0, 1.0 if cell(r) == "windy" else 0.0] for r in te], y, cl)
        # (b1) + closing total level
        b1, se1, _ = ols_cluster([[1.0, 1.0 if cell(r) == "windy" else 0.0, (r["tl"] - 45.0) / 5.0] for r in te], y, cl)
        # (b2) + closing total + indoor dummy (so windy is measured against outdoor calm)
        b2, se2, _ = ols_cluster([[1.0, 1.0 if cell(r) == "windy" else 0.0, (r["tl"] - 45.0) / 5.0, 1.0 if cell(r) == "indoor" else 0.0] for r in te], y, cl)
        # (b3) outdoor games with temperature: + cold (<= 32 F)
        od = [r for r in te if cell(r) != "indoor" and r["temp"] is not None]
        b3, se3, _ = ols_cluster([[1.0, 1.0 if cell(r) == "windy" else 0.0, (r["tl"] - 45.0) / 5.0, 1.0 if r["temp"] <= 32 else 0.0] for r in od], [1.0 if r["resid"] < k else 0.0 for r in od], [(r["s"], r["wk"]) for r in od])
        out["no_over_close_plus_%s" % k] = {
            "gap_pp": round(100 * b[1], 2), "se_week_clustered_pp": round(100 * se[1], 2), "z": round(b[1] / se[1], 2), "week_clusters": G,
            "gap_ctrl_close_pp": [round(100 * b1[1], 2), round(100 * se1[1], 2), round(b1[1] / se1[1], 2)],
            "close_per_5pts_pp": [round(100 * b1[2], 2), round(100 * se1[2], 2)],
            "gap_vs_outdoor_calm_ctrl_close_pp": [round(100 * b2[1], 2), round(100 * se2[1], 2), round(b2[1] / se2[1], 2)],
            "outdoor_only_ctrl_close_cold_pp": {"n": len(od), "windy": [round(100 * b3[1], 2), round(100 * se3[1], 2), round(b3[1] / se3[1], 2)], "cold_le32": [round(100 * b3[3], 2), round(100 * se3[3], 2)]},
        }
    # (c) closing-total bands at +17.5
    bands = {}
    for name, lo, hi in (("close<41.5", 0, 41.5), ("41.5-44.5", 41.5, 45.0), ("45-48", 45.0, 48.5), ("48.5+", 48.5, 99)):
        row = {}
        for c in ("windy", "calm", "indoor"):
            s = [r for r in te if lo <= r["tl"] < hi and cell(r) == c]
            row[c] = [len(s), round(100 * sum(1 for r in s if r["resid"] < 17.5) / len(s), 1) if s else None]
        bands[name] = row
    out["bands_no_over_p17.5_n_hit"] = bands
    # (d) permutation within season: windy vs outdoor calm at +17.5 and +14.5
    random.seed(96)
    od = [r for r in te if cell(r) != "indoor"]
    for k in (14.5, 17.5):
        def gap(lab):
            w = [1.0 if r["resid"] < k else 0.0 for r, l in zip(od, lab) if l]
            c = [1.0 if r["resid"] < k else 0.0 for r, l in zip(od, lab) if not l]
            return sum(w) / len(w) - sum(c) / len(c)
        lab = [cell(r) == "windy" for r in od]
        obs = gap(lab)
        idx = defaultdict(list)
        for i, r in enumerate(od):
            idx[r["s"]].append(i)
        ge = 0
        N = 4000
        for _ in range(N):
            new = lab[:]
            for s, ii in idx.items():
                vals = [lab[i] for i in ii]
                random.shuffle(vals)
                for i, v in zip(ii, vals):
                    new[i] = v
            if gap(new) >= obs:
                ge += 1
        out["perm_within_season_p%s" % k] = {"obs_gap_vs_outdoor_calm_pp": round(100 * obs, 2), "p_one_sided": round((ge + 1) / (N + 1), 4)}
    # (e) floors: NO Under close-10.5 / -14.5, wind >= 15 vs outdoor calm, all seasons 2010-2025
    al = [r for r in rows if 2010 <= r["s"] <= 2025 and r["roof"] not in ("dome", "closed") and r["wind"] is not None]
    for k in (10.5, 14.5):
        sub = [r for r in al if r["wind"] >= 15 or r["wind"] < 10]
        b, se, G = ols_cluster([[1.0, 1.0 if r["wind"] >= 15 else 0.0] for r in sub], [1.0 if r["resid"] > -k else 0.0 for r in sub], [(r["s"], r["wk"]) for r in sub])
        out["floor_no_under_minus_%s_wind15_vs_calm" % k] = {"n_windy15": sum(1 for r in sub if r["wind"] >= 15), "n_calm": sum(1 for r in sub if r["wind"] < 10), "calm_hit_pct": round(100 * b[0], 2), "gap_pp": round(100 * b[1], 2), "se_week_clustered_pp": round(100 * se[1], 2), "z": round(b[1] / se[1], 2)}
    # (f) how often would the flag fire, and slate clustering
    wk = defaultdict(int)
    for r in te:
        if cell(r) == "windy":
            wk[(r["s"], r["wk"])] += 1
    out["windy_games_per_season_mean"] = round(out["n_windy"] / 12.0, 1)
    out["weeks_with_3plus_windy"] = sum(1 for v in wk.values() if v >= 3)
    out["weeks_with_any_windy"] = len(wk)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
