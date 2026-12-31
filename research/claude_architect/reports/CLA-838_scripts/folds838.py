"""CLA-838 walk-forward fold checks for the proposed fixes (Dec 1-26 placed legs/tickets only)."""
import json, collections, math, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
PASS = {"A", "B", "F"}
SEALED = re.compile(r"26DEC(2[7-9]|3[01])")
rows = [json.loads(l) for l in open(os.path.join(HERE, "tl838.jsonl"))]
rows = [r for r in rows if not SEALED.search(r["leg"])]
U = {}
for r in rows:
    U.setdefault(r["leg"], r)
U = list(U.values())
FOLDS = [("F1", "2026-12-01", "2026-12-10"), ("F2", "2026-12-11", "2026-12-17"), ("F3a", "2026-12-18", "2026-12-22"),
         ("F3b", "2026-12-23", "2026-12-26")]


def st(rs):
    if not rs:
        return None
    g = collections.defaultdict(float)
    for r in rs:
        g[r["g"]] += r["y"] - r["a"]
    s = sum(g.values()); v = sum(x * x for x in g.values()); n = len(rs)
    return {"n": n, "games": len(g), "hit": round(sum(r["y"] for r in rs) / n, 3),
            "ask": round(sum(r["a"] for r in rs) / n, 3), "gap_pp": round(100 * s / n, 2),
            "z": round(s / math.sqrt(v), 2) if v else None,
            "brier": round(sum((r["y"] - r["a"]) ** 2 for r in rs) / n, 4)}


cells = {
    "pass_pre_nonSPR": lambda r: r["t2"] in PASS and not r["live"] and r["cls"] != "SPR_no",
    "pass_pre_SPRno": lambda r: r["t2"] in PASS and not r["live"] and r["cls"] == "SPR_no",
    "pass_live": lambda r: r["t2"] in PASS and r["live"],
    "pass_pre_all": lambda r: r["t2"] in PASS and not r["live"],
}
out = {"cells": {k: {"all": st([r for r in U if f(r)]),
                     **{fn: st([r for r in U if f(r) and lo <= r["d"] <= hi]) for fn, lo, hi in FOLDS}}
                 for k, f in cells.items()}}
# difference nonSPR - SPRno, game-clustered independent SE
def diff(a_sel, b_sel):
    A = [r for r in U if a_sel(r)]; B = [r for r in U if b_sel(r)]
    def m_se(rs):
        n = len(rs); m = sum(r["y"] - r["a"] for r in rs) / n
        g = collections.defaultdict(float)
        for r in rs:
            g[r["g"]] += r["y"] - r["a"] - m
        return m, math.sqrt(sum(x * x for x in g.values())) / n
    ma, sa = m_se(A); mb, sb = m_se(B)
    return {"diff_pp": round(100 * (ma - mb), 2), "z": round((ma - mb) / math.sqrt(sa * sa + sb * sb), 2)}
out["diff_nonSPR_minus_SPR"] = diff(cells["pass_pre_nonSPR"], cells["pass_pre_SPRno"])
out["diff_pre_minus_live_pass"] = diff(cells["pass_pre_all"], cells["pass_live"])

# long tickets by fold: wins vs sum prod ask, Poisson P(wins <= observed)
T = collections.defaultdict(list)
for r in rows:
    T[r["c"]].append(r)
lt = {}
for fn, lo, hi in FOLDS + [("ALL", "2026-12-01", "2026-12-26")]:
    for lab, cond in (("gt10", lambda n: n > 10), ("le10", lambda n: n <= 10)):
        S = [L for L in T.values() if lo <= L[0]["d"] <= hi and cond(len(L))]
        lam = sum(math.prod(x["a"] for x in L) for L in S)
        w = sum(all(x["y"] == 1 for x in L) for L in S)
        cdf = sum(math.exp(-lam) * lam ** k / math.factorial(k) for k in range(w + 1))
        em = sum(sum(1 - x["a"] for x in L) for L in S); rm = sum(sum(1 - x["y"] for x in L) for L in S)
        lt[f"{fn}|{lab}"] = {"tickets": len(S), "wins": w, "exp_wins_at_ask": round(lam, 3),
                             "poisson_P_le_obs": round(cdf, 4), "exp_miss": round(em, 1), "real_miss": rm}
out["ticket_length"] = lt
# miss excess per leg on long tickets vs short (leg-level, ticket-leg weighted)
for lab, cond in (("gt10", lambda n: n > 10), ("le10", lambda n: n <= 10)):
    R = [x for L in T.values() if cond(len(L)) for x in L]
    out[f"legs_on_{lab}"] = st(R)
json.dump(out, open(os.path.join(HERE, "f838_folds.json"), "w"), indent=1)
print(json.dumps(out, indent=0))
