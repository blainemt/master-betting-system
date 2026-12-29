"""P3: CLA-454 analyses on tickets454/legs454 (Dec 26 and earlier only).

A. Fill-price sanity and walk-forward credit curve  ln(F_net) ~ piecewise ln(posted)
B. Leg classes tied to the RFQ experiments: hit vs ask (unique legs, date-clustered SE),
   loss-per-log-multiple efficiency, excess misses, sole-miss counts
C. Quote selection: best quote taken? quote count vs price
D. Expected and realized wins by posted bucket (ask, walk-forward calibrated p, maker price)
Writes a3_*.json beside the script.
"""
import json, math, os, collections, statistics as st
D = os.path.dirname(os.path.abspath(__file__))
T = [json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))]
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]
byT = collections.defaultdict(list)
for l in L:
    byT[l["tk"]].append(l)
OUT = {}

# ---------- A. fill sanity + credit curve ----------
fills = []
for t in T:
    if t["P"] and t["A"] and t["stake"] and t["contracts"] and t["contracts"] > 0 and not t["cashed"]:
        net = t["contracts"] / t["stake"]
        gross = 1 / t["P"]
        fills.append({"ld": t["ld"], "M": 1 / t["A"], "Fg": gross, "Fn": net, "ratio_fee": gross / net,
                      "psrc": t["psrc"], "n": t["n"], "tk": t["tk"]})
rf = [f["ratio_fee"] for f in fills]
OUT["fill_sanity"] = {"n": len(fills), "gross_over_net_median": st.median(rf),
                      "share_within_0.9_1.2": sum(0.9 <= r <= 1.2 for r in rf) / len(rf)}
KN = [math.log(20), math.log(300), math.log(3000)]


def feats(M):
    u = math.log(M)
    return [1.0, u] + [max(0.0, u - k) for k in KN]


def ols(X, y, lam=1e-6):
    p = len(X[0])
    A = [[sum(X[r][i] * X[r][j] for r in range(len(X))) + (lam if i == j else 0) for j in range(p)] for i in range(p)]
    b = [sum(X[r][i] * y[r] for r in range(len(X))) for i in range(p)]
    # Gauss-Jordan
    M = [A[i] + [b[i]] for i in range(p)]
    for c in range(p):
        piv = max(range(c, p), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        pv = M[c][c]
        if abs(pv) < 1e-12:
            continue
        M[c] = [v / pv for v in M[c]]
        for r in range(p):
            if r != c:
                fac = M[r][c]
                M[r] = [M[r][j] - fac * M[c][j] for j in range(p + 1)]
    return [M[i][p] for i in range(p)]


def fit_curve(rows):
    X = [feats(r["M"]) for r in rows]
    y = [math.log(r["Fn"]) for r in rows]
    return ols(X, y, lam=1e-3)


def pred(beta, M):
    return math.exp(sum(b * x for b, x in zip(beta, feats(M))))


dates = sorted(set(f["ld"] for f in fills))
wf_err = []
curves = {}
for d in dates:
    tr = [f for f in fills if f["ld"] < d]
    if len(tr) < 40:
        continue
    beta = fit_curve(tr)
    curves[d] = beta
    for f in fills:
        if f["ld"] == d:
            wf_err.append({"ld": d, "M": f["M"], "err": math.log(pred(beta, f["M"]) / f["Fn"])})
full_beta = fit_curve(fills)
OUT["curve_full_beta"] = full_beta
OUT["curve_full_points"] = {str(M): round(pred(full_beta, M), 2) for M in (2, 5, 10, 20, 50, 100, 300, 1000, 3000, 10000, 30000)}
OUT["curve_wf_mae"] = {"n": len(wf_err), "mae": st.mean(abs(e["err"]) for e in wf_err),
                       "bias": st.mean(e["err"] for e in wf_err)}
# naive product-of-asks error (net of fee) for comparison
OUT["product_wf_mae"] = st.mean(abs(math.log(f["M"] / (1.07 if f["M"] < 3 else 1.07) / f["Fn"])) for f in fills
                                if f["ld"] in set(e["ld"] for e in wf_err))
by = collections.defaultdict(list)
for f in fills:
    b = "<20" if f["M"] < 20 else "<300" if f["M"] < 300 else "<3k" if f["M"] < 3000 else "3k+"
    by[b].append(f["Fn"] / f["M"])
OUT["net_credit_by_region"] = {k: {"n": len(v), "median": round(st.median(v), 3)} for k, v in by.items()}
json.dump({"fills": fills, "curves": curves}, open(os.path.join(D, "a3_fills_curves.json"), "w"))


def curve_for(d):
    ks = [k for k in curves if k <= d]
    return curves[max(ks)] if ks else None


# ---------- B. leg classes ----------
def stage(l):
    if l["k"] == 1:
        return "IND"
    return "SG_first" if l["rg"] == 1 else "SG_added"


def band(a):
    if a is None:
        return "na"
    return "<85" if a < 0.85 else "85-90" if a < 0.90 else "90-94" if a < 0.94 else "94-97" if a < 0.97 else "97-98.5" if a < 0.985 else "98.5+"


def cse(rows):
    C = collections.defaultdict(lambda: [0.0, 0])
    for r in rows:
        C[r["d"]][0] += r["y"] - r["a"]
        C[r["d"]][1] += 1
    N = sum(v[1] for v in C.values())
    if N == 0:
        return None
    e = sum(v[0] for v in C.values()) / N
    Dn = len(C)
    se = math.sqrt(sum((v[0] - e * v[1]) ** 2 for v in C.values()) * Dn / (Dn - 1)) / N if Dn > 1 else None
    return {"n": N, "dates": Dn, "ask": round(100 * sum(r["a"] for r in rows) / N, 1),
            "hit": round(100 * sum(r["y"] for r in rows) / N, 1), "diff_pp": round(100 * e, 1),
            "se_pp": round(100 * se, 1) if se else None,
            # efficiency: realized loss rate per unit of log multiple bought
            "loss_per_logmult": round(sum(1 - r["y"] for r in rows) / max(1e-9, sum(-math.log(r["a"]) for r in rows)), 3),
            "excess_misses": round(sum(r["a"] - r["y"] for r in rows), 1)}


G = [l for l in L if l["y"] is not None and l["a"] is not None and 0.5 <= l["a"] < 0.995]
# unique legs per (market, side, stage)
seen = {}
for l in G:
    key = (l["m"], l["s"], stage(l))
    if key not in seen:
        seen[key] = dict(l, st=stage(l), b=band(l["a"]))
U = list(seen.values())
OUT["unique_legs"] = len(U)
tab = {}
for k in ("st", "cls", "b"):
    grp = collections.defaultdict(list)
    for r in U:
        grp[r[k]].append(r)
    tab[k] = {g: cse(v) for g, v in sorted(grp.items())}
grp = collections.defaultdict(list)
for r in U:
    grp[(r["cls"], r["st"])].append(r)
tab["cls_x_stage"] = {"|".join(g): cse(v) for g, v in sorted(grp.items()) if len(v) >= 40}
grp = collections.defaultdict(list)
for r in U:
    grp[(r["sp"] if r["sp"] in ("cbb",) else "core5", r["st"])].append(r)
tab["ncaab_split_stage"] = {"|".join(g): cse(v) for g, v in sorted(grp.items())}
grp = collections.defaultdict(list)
for r in U:
    if r["a"] >= 0.97:
        grp[(r["cls"], r["b"])].append(r)
tab["near_certain"] = {"|".join(g): cse(v) for g, v in sorted(grp.items())}
grp = collections.defaultdict(list)
for r in U:
    if r["cls"] == "TAIL" and r["st"] == "IND":
        grp[(r["sp"], r["s"])].append(r)
tab["ind_tail_by_sport_side"] = {"|".join(g): cse(v) for g, v in sorted(grp.items())}
OUT["leg_tables"] = tab

# walk-forward Brier: ask vs ask + class x stage offset (shrunk, n+200), test Dec 1+
U.sort(key=lambda r: r["d"])
cells = collections.defaultdict(lambda: [0.0, 0])
acc = collections.defaultdict(lambda: [0, 0.0, 0.0])
for d in sorted(set(r["d"] for r in U)):
    day = [r for r in U if r["d"] == d]
    if d >= "2026-12-01":
        for r in day:
            c = cells[(r["cls"], r["st"])]
            p1 = min(0.995, max(0.5, r["a"] + c[0] / (c[1] + 200)))
            for seg in ("ALL", r["st"]):
                a_ = acc[seg]
                a_[0] += 1
                a_[1] += (r["y"] - r["a"]) ** 2
                a_[2] += (r["y"] - p1) ** 2
    for r in day:
        c = cells[(r["cls"], r["st"])]
        c[0] += r["y"] - r["a"]
        c[1] += 1
OUT["wf_brier_ask_vs_cell"] = {k: {"n": v[0], "brier_ask": round(v[1] / v[0], 5), "brier_cell": round(v[2] / v[0], 5)} for k, v in acc.items()}

# sole-miss and two-miss attribution by stage x band (ticket-leg rows)
sm = collections.Counter(); tm = collections.Counter()
for t in T:
    ms = [l for l in byT[t["tk"]] if l["y"] == 0]
    if len(ms) == 1:
        sm[(stage(ms[0]), ms[0]["cls"], band(ms[0]["a"]))] += 1
    if len(ms) == 2:
        for l in ms:
            tm[(stage(l), l["cls"])] += 0.5
OUT["sole_miss"] = {"|".join(k): v for k, v in sm.most_common()}
OUT["two_miss_halfweighted"] = {"|".join(k): v for k, v in tm.most_common()}

# ---------- C. quotes ----------
qq = []
for t in T:
    if t["q_sorted"] and t["P"] and t["nq"] >= 2:
        best = t["q_sorted"][0]
        qq.append({"nq": t["nq"], "took_best": abs(t["P"] - best) < 1e-6, "second_gap": t["q_sorted"][1] / best - 1,
                   "M": t["posted"]})
OUT["quotes"] = {"n_multi_quote": len(qq), "took_best": sum(q["took_best"] for q in qq),
                 "median_second_gap": st.median([q["second_gap"] for q in qq]) if qq else None}

# ---------- D. expected vs realized by posted bucket ----------
def pb(M):
    return "<20" if M < 20 else "20-100" if M < 100 else "100-300" if M < 300 else "300-1k" if M < 1000 else "1k-3k" if M < 3000 else "3k+"


E = collections.defaultdict(lambda: {"n": 0, "w": 0, "e_ask": 0.0, "e_maker": 0.0, "stake": 0.0, "ret": 0.0, "e_ret_ask": 0.0})
for t in T:
    if not t["A"]:
        continue
    b = pb(1 / t["A"])
    e = E[b]
    e["n"] += 1
    e["w"] += int(t["won_legs"])
    e["e_ask"] += t["A"]
    if t["P"]:
        e["e_maker"] += t["P"]
    if t["stake"]:
        e["stake"] += t["stake"]
        if t["contracts"]:
            e["e_ret_ask"] += t["A"] * t["contracts"]
            if t["won_legs"]:
                e["ret"] += t["contracts"]
OUT["exp_vs_real_by_posted"] = {k: {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in sorted(E.items())}
json.dump(OUT, open(os.path.join(D, "a3_out.json"), "w"), indent=1)
print(json.dumps({k: OUT[k] for k in OUT if k != "leg_tables"}, indent=1))
print(json.dumps(OUT["leg_tables"], indent=0)[:9000])
