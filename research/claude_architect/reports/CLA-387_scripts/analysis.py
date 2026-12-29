#!/usr/bin/env python3
"""CLA-387: BUM (umpire accuracy skill) leg-selection tests on real 2026 Kalshi
strikeout floors and NO ceilings at 85c+.

Inputs (all jq/JSON extracts; no database is opened):
  CLA-355_scripts/st355.jsonl        one row per starter-game (safe/tight floor + NO ceiling quotes, results)
  CLA-355_scripts/q50_355.jsonl      one mid-band (35-70c) quote per starter
  CLA-289_scripts/replay2026_games.jsonl  stage C rows: bum_z, csae_z, qualified, frozen at the 2025-12-31 seed
Outputs: CLA-387_scripts/res_*.json
Run from research/claude_architect/reports/:  python3 CLA-387_scripts/analysis.py
"""
import json, math, collections, os, random

BASE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(BASE)
T = 0.4307  # normal tercile cut


def jl(p):
    with open(os.path.join(REP, p)) as f:
        return [json.loads(l) for l in f if l.strip()]


games = {g["pk"]: g for g in jl("CLA-289_scripts/replay2026_games.jsonl") if g.get("kind") == "shadow_game"}
st = jl("CLA-355_scripts/st355.jsonl")
q50 = jl("CLA-355_scripts/q50_355.jsonl")


def bum_tier(g):
    """BUM accuracy tier for a game row. L = low accuracy (bad umpire)."""
    if g is None:
        return "X", None
    if g.get("hp_id") is None:
        return "U0", None
    z = g.get("bum_z")
    if z is None or not g.get("qualified"):
        return "U1", None
    if z <= -T:
        return "L", z
    if z >= T:
        return "H", z
    return "M", z


def legs(cls):
    """Build one leg per starter for a class. Returns dicts with d, gp, pid, y, mid, ask, bz, cz, tier."""
    out = []
    spec = {
        "F85": ("safe", "ask", "mid", 0.85, 1.0),
        "F90": ("safe", "ask", "mid", 0.90, 1.0),
        "F93": ("safe", "ask", "mid", 0.93, 1.0),
        "F85_90": ("safe", "ask", "mid", 0.85, 0.90),
        "TF90": ("tight", "ask", "mid", 0.90, 1.0),
        "C85": ("csafe", "na", "nm", 0.85, 1.0),
        "C90": ("csafe", "na", "nm", 0.90, 1.0),
        "C96": ("csafe", "na", "nm", 0.96, 1.01),
        "TC90": ("ctight", "na", "nm", 0.90, 1.0),
    }[cls]
    k, ak, mk, lo, hi = spec
    for r in st:
        q = r.get(k)
        if not q or q.get(ak) is None or q.get(mk) is None or q.get("y") is None:
            continue
        a = q[ak]
        # asks of 1.00 are untradeable and are dropped in every class
        if not (lo <= a < hi) or a > 0.995:
            continue
        g = games.get(r["gp"])
        tier, bz = bum_tier(g)
        out.append({
            "cls": cls, "d": r["date"], "m": r["date"][:7], "gp": r["gp"], "pid": r["pid"],
            "y": q["y"], "mid": q[mk], "ask": a, "r": q.get("r"),
            "bz": bz, "cz": (g or {}).get("csae_z") if tier in ("L", "M", "H") else None,
            "tier": tier, "hp": (g or {}).get("hp_id"), "hpn": (g or {}).get("hp"),
            "side": "floor" if k in ("safe", "tight") else "ceiling",
        })
    return out


def cl_mean(rows, f):
    """Mean of f over rows with date-clustered SE."""
    n = len(rows)
    if n == 0:
        return None, None
    vals = [f(r) for r in rows]
    m = sum(vals) / n
    by = collections.defaultdict(float)
    for r, v in zip(rows, vals):
        by[r["d"]] += v - m
    G = len(by)
    var = sum(s * s for s in by.values()) / (n * n) * (G / (G - 1) if G > 1 else 1)
    return m, math.sqrt(var)


def cell(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    hit = sum(r["y"] for r in rows) / n
    mid = sum(r["mid"] for r in rows) / n
    ask = sum(r["ask"] for r in rows) / n
    gap, se = cl_mean(rows, lambda r: r["y"] - r["mid"])
    brier = sum((r["y"] - r["mid"]) ** 2 for r in rows) / n
    return {"n": n, "dates": len({r["d"] for r in rows}), "hit": round(100 * hit, 2), "mid": round(100 * mid, 2),
            "ask": round(100 * ask, 2), "gap_pp": round(100 * gap, 2), "se_pp": round(100 * se, 2),
            "hit_minus_ask_pp": round(100 * (hit - ask), 2), "brier_mid": round(brier, 5)}


def ols_cl(rows, xs, yf):
    """OLS of yf on [1, xs...] with date-clustered sandwich SE. Returns coef, se lists."""
    X = [[1.0] + [x(r) for x in xs] for r in rows]
    Y = [yf(r) for r in rows]
    k = len(X[0])
    XtX = [[sum(a[i] * a[j] for a in X) for j in range(k)] for i in range(k)]
    XtY = [sum(a[i] * y for a, y in zip(X, Y)) for i in range(k)]
    inv = invert(XtX)
    b = [sum(inv[i][j] * XtY[j] for j in range(k)) for i in range(k)]
    res = [y - sum(bi * xi for bi, xi in zip(b, a)) for a, y in zip(X, Y)]
    by = collections.defaultdict(lambda: [0.0] * k)
    for r, a, e in zip(rows, X, res):
        s = by[r["d"]]
        for i in range(k):
            s[i] += a[i] * e
    meat = [[sum(s[i] * s[j] for s in by.values()) for j in range(k)] for i in range(k)]
    G = len(by)
    adj = G / (G - 1)
    V = mat(mat(inv, meat), inv)
    se = [math.sqrt(max(V[i][i] * adj, 0)) for i in range(k)]
    return b, se


def mat(A, B):
    return [[sum(A[i][t] * B[t][j] for t in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]


def invert(M):
    n = len(M)
    A = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(M)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(A[r][c]))
        A[c], A[p] = A[p], A[c]
        pv = A[c][c]
        A[c] = [v / pv for v in A[c]]
        for r in range(n):
            if r != c:
                f = A[r][c]
                A[r] = [a - f * b for a, b in zip(A[r], A[c])]
    return [row[n:] for row in A]


def logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def sig(x):
    return 1 / (1 + math.exp(-x))


res = {}

# ---------- 0. coverage ----------
tiers_games = collections.Counter(bum_tier(games.get(r["gp"]))[0] for r in st)
qual = [g for g in games.values() if g.get("qualified") and g.get("bum_z") is not None]
corr_n = len(qual)
mz = sum(g["bum_z"] for g in qual) / corr_n
mc = sum(g["csae_z"] for g in qual) / corr_n
cov = sum((g["bum_z"] - mz) * (g["csae_z"] - mc) for g in qual)
vz = sum((g["bum_z"] - mz) ** 2 for g in qual)
vc = sum((g["csae_z"] - mc) ** 2 for g in qual)
res["coverage"] = {"starter_rows": len(st), "tiers_by_starter": dict(tiers_games),
                   "games_rated": corr_n, "corr_bumz_csaez_games": round(cov / math.sqrt(vz * vc), 3)}

# ---------- 1. tier cells per class ----------
classes = ["F85", "F85_90", "F90", "F93", "TF90", "C85", "C90", "C96", "TC90"]
cells = {}
L = {c: legs(c) for c in classes}
for c in classes:
    rows = L[c]
    d = {"all": cell(rows)}
    for t in ("L", "M", "H", "U0", "U1"):
        d[t] = cell([r for r in rows if r["tier"] == t])
    d["L1"] = cell([r for r in rows if r["bz"] is not None and r["bz"] <= -1])
    d["H1"] = cell([r for r in rows if r["bz"] is not None and r["bz"] >= 1])
    rated = [r for r in rows if r["bz"] is not None]
    lo = [r for r in rated if r["tier"] == "L"]
    hi = [r for r in rated if r["tier"] == "H"]
    if lo and hi:
        gl, sl = cl_mean(lo, lambda r: r["y"] - r["mid"])
        gh, sh = cl_mean(hi, lambda r: r["y"] - r["mid"])
        d["H_minus_L_pp"] = round(100 * (gh - gl), 2)
        d["H_minus_L_se"] = round(100 * math.sqrt(sl ** 2 + sh ** 2), 2)
    if len(rated) > 50:
        b, se = ols_cl(rated, [lambda r: r["bz"]], lambda r: r["y"] - r["mid"])
        d["slope_pp_per_sd_bum"] = round(100 * b[1], 3)
        d["slope_se"] = round(100 * se[1], 3)
        b2, se2 = ols_cl(rated, [lambda r: r["bz"], lambda r: r["cz"]], lambda r: r["y"] - r["mid"])
        d["partial_bum_pp"] = round(100 * b2[1], 3)
        d["partial_bum_se"] = round(100 * se2[1], 3)
        d["partial_csae_pp"] = round(100 * b2[2], 3)
        d["partial_csae_se"] = round(100 * se2[2], 3)
        # half-season split
        for h, f in (("h1", lambda r: r["d"] <= "2026-06-30"), ("h2", lambda r: r["d"] > "2026-06-30")):
            sub = [r for r in rated if f(r)]
            bb, ss = ols_cl(sub, [lambda r: r["bz"]], lambda r: r["y"] - r["mid"])
            d["slope_" + h] = [round(100 * bb[1], 3), round(100 * ss[1], 3), len(sub)]
    cells[c] = d
res["cells"] = cells

# ---------- 2. the accuracy (variance) hypothesis: pooled floors + ceilings, same sign ----------
pool = [r for r in L["F85"] + L["C85"] if r["bz"] is not None]
b, se = ols_cl(pool, [lambda r: r["bz"]], lambda r: r["y"] - r["mid"])
b_dir, se_dir = ols_cl(pool, [lambda r: r["bz"] * (1 if r["side"] == "ceiling" else -1)], lambda r: r["y"] - r["mid"])
b3, se3 = ols_cl(pool, [lambda r: r["bz"], lambda r: r["cz"] * (1 if r["side"] == "floor" else -1)],
                 lambda r: r["y"] - r["mid"])
res["accuracy_pooled_85"] = {
    "n": len(pool),
    "variance_slope_pp_per_sd": [round(100 * b[1], 3), round(100 * se[1], 3)],
    "direction_slope_pp_per_sd_(bum_low_helps_floor)": [round(100 * b_dir[1], 3), round(100 * se_dir[1], 3)],
    "variance_slope_given_signed_csae": [round(100 * b3[1], 3), round(100 * se3[1], 3)],
    "signed_csae_given_bum": [round(100 * b3[2], 3), round(100 * se3[2], 3)],
    "L1_cell": cell([r for r in pool if r["bz"] <= -1]),
    "L_cell": cell([r for r in pool if r["tier"] == "L"]),
    "M_cell": cell([r for r in pool if r["tier"] == "M"]),
    "H_cell": cell([r for r in pool if r["tier"] == "H"]),
}

# ---------- 3. calibration by mid bucket x BUM tier, pooled 85c+ ----------
buckets = [(0.0, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.01)]
cal = {}
for lo_, hi_ in buckets:
    key = f"{lo_:.2f}-{hi_:.2f}"
    sub = [r for r in pool if lo_ <= r["mid"] < hi_]
    cal[key] = {t: cell([r for r in sub if r["tier"] == t]) for t in ("L", "M", "H")}
res["calibration_pooled_85"] = cal

# ---------- 4. month-ahead walk-forward of a confidence-shrink model ----------
# logit(p2) = logit(mid) * (1 + c * bz)   c > 0: low-BUM games get less confident probabilities.
months = sorted({r["m"] for r in pool})
grid = [i / 100 for i in range(-30, 31)]


def brier_c(rows, c):
    return sum((r["y"] - sig(logit(r["mid"]) * max(0.2, 1 + c * r["bz"]))) ** 2 for r in rows)


wf = []
allrows = []
for i, m in enumerate(months):
    if i < 2:
        continue
    train = [r for r in pool if r["m"] < m]
    test = [r for r in pool if r["m"] == m]
    c = min(grid, key=lambda cc: brier_c(train, cc))
    dd = [(r, (r["y"] - sig(logit(r["mid"]) * max(0.2, 1 + c * r["bz"]))) ** 2 - (r["y"] - r["mid"]) ** 2) for r in test]
    for r, v in dd:
        allrows.append(dict(r, dd=v))
    wf.append({"month": m, "c_fit": c, "n": len(test), "dBrier_x1e4": round(1e4 * sum(v for _, v in dd) / len(dd), 3)})
mdd, sdd = cl_mean(allrows, lambda r: r["dd"])
cfull = min(grid, key=lambda cc: brier_c(pool, cc))
res["walk_forward_shrink"] = {"months": wf, "pooled_dBrier_x1e4": round(1e4 * mdd, 3), "se_x1e4": round(1e4 * sdd, 3),
                              "n": len(allrows), "months_worse": sum(1 for w in wf if w["dBrier_x1e4"] > 0),
                              "c_full_sample_in_sample": cfull,
                              "note": "positive dBrier = shrink model worse than mid"}

# ---------- 5. veto replay + slate capacity (floors mid >= .90 safe rung, and safe NO ceilings mid >= .90) ----------
def capacity(rows, keep):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["d"]].append(r)
    kept = [r for r in rows if keep(r)]
    byk = collections.defaultdict(list)
    for r in kept:
        byk[r["d"]].append(r)
    med = sorted(len(byk.get(d, [])) for d in by)
    out = cell(kept)
    out["slates"] = len(by)
    out["median_per_slate"] = med[len(med) // 2]
    out["slates_with_4plus"] = sum(1 for d in by if len(byk.get(d, [])) >= 4)
    out["supply_share"] = round(len(kept) / len(rows), 3)
    return out


elig_f = [r for r in L["F85"] if r["mid"] >= 0.90]
elig_c = [r for r in L["C85"] if r["mid"] >= 0.90]
vet = {}
for name, rows in (("floors_mid90", elig_f), ("ceilings_mid90", elig_c)):
    vet[name] = {
        "no_rule": capacity(rows, lambda r: True),
        "veto_L": capacity(rows, lambda r: r["tier"] != "L"),
        "veto_L1": capacity(rows, lambda r: not (r["bz"] is not None and r["bz"] <= -1)),
        "H_only": capacity(rows, lambda r: r["tier"] == "H"),
    }
res["veto_capacity"] = vet

# ---------- 6. 4-leg block replay per slate (floors, mid >= .90) ----------
def blocks(rows, keyf, k=4):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["d"]].append(r)
    n = allhit = 0
    pm = 0.0
    mids = []
    for d, rr in by.items():
        if len(rr) < k:
            continue
        rr = sorted(rr, key=keyf)
        # one leg per game for the block (same-game cap)
        pick, seen = [], set()
        for r in rr:
            if r["gp"] in seen:
                continue
            pick.append(r)
            seen.add(r["gp"])
            if len(pick) == k:
                break
        if len(pick) < k:
            continue
        n += 1
        allhit += all(r["y"] == 1 for r in pick)
        pm += math.prod(r["mid"] for r in pick)
        mids += [r["mid"] for r in pick]
    return {"slates": n, "all_hit_pct": round(100 * allhit / n, 1), "prod_mid_pct": round(100 * pm / n, 1),
            "mean_leg_mid": round(100 * sum(mids) / len(mids), 2)}


tb = lambda r: (r["bz"] if r["bz"] is not None else 0.0)
res["blocks_floors"] = {
    "neutral": blocks(elig_f, lambda r: (-r["mid"], r["r"] or 0, r["pid"])),
    "tiebreak_high_bum": blocks(elig_f, lambda r: (-r["mid"], -tb(r), r["r"] or 0, r["pid"])),
    "tiebreak_low_bum": blocks(elig_f, lambda r: (-r["mid"], tb(r), r["r"] or 0, r["pid"])),
    "bum_first": blocks(elig_f, lambda r: (-tb(r), -r["mid"], r["pid"])),
    "veto_L_then_mid": blocks([r for r in elig_f if r["tier"] != "L"], lambda r: (-r["mid"], r["r"] or 0, r["pid"])),
}
res["blocks_ceilings"] = {
    "neutral": blocks(elig_c, lambda r: (-r["mid"], r["pid"])),
    "veto_L_then_mid": blocks([r for r in elig_c if r["tier"] != "L"], lambda r: (-r["mid"], r["pid"])),
}

# ---------- 7. same-game dependence in low-BUM games (opposing starters' safe floors, mid>=.90) ----------
def pairs(rows, filt):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["gp"]].append(r)
    prs = [(v[0], v[1]) for v in by.values() if len(v) == 2 and filt(v[0])]
    if len(prs) < 10:
        return {"pairs": len(prs)}
    a = [(p[0]["y"] - p[0]["mid"], p[1]["y"] - p[1]["mid"]) for p in prs]
    ma = sum(x for x, _ in a) / len(a)
    mb = sum(y for _, y in a) / len(a)
    c = sum((x - ma) * (y - mb) for x, y in a)
    va = sum((x - ma) ** 2 for x, _ in a)
    vb = sum((y - mb) ** 2 for _, y in a)
    rho = c / math.sqrt(va * vb) if va > 0 and vb > 0 else None
    both = sum(1 for p in prs if p[0]["y"] == 0 and p[1]["y"] == 0)
    exp = sum((1 - p[0]["mid"]) * (1 - p[1]["mid"]) for p in prs)
    return {"pairs": len(prs), "resid_corr": round(rho, 3) if rho is not None else None,
            "z": round(rho * math.sqrt(len(prs)), 2) if rho is not None else None,
            "both_missed": both, "expected_both": round(exp, 1)}


res["dependence"] = {}
for name, rows in (("floors_mid90", elig_f), ("ceilings_mid90", elig_c)):
    res["dependence"][name] = {
        "all": pairs(rows, lambda r: True),
        "L_games": pairs(rows, lambda r: r["tier"] == "L"),
        "L1_games": pairs(rows, lambda r: r["bz"] is not None and r["bz"] <= -1),
        "H_games": pairs(rows, lambda r: r["tier"] == "H"),
    }

# ---------- 8. per-umpire heterogeneity (moment estimator), pooled 85c+ ----------
by_u = collections.defaultdict(list)
for r in pool:
    by_u[r["hp"]].append(r["y"] - r["mid"])
us = [v for v in by_u.values() if len(v) >= 5]
Q = 0.0
wsum = 0.0
allv = [x for v in us for x in v]
gm = sum(allv) / len(allv)
s2 = sum((x - gm) ** 2 for x in allv) / (len(allv) - 1)
for v in us:
    m = sum(v) / len(v)
    Q += len(v) * (m - gm) ** 2 / s2
dfree = len(us) - 1
res["heterogeneity_pooled_85"] = {"umpires": len(us), "legs": len(allv), "Q": round(Q, 1), "df": dfree,
                                  "z": round((Q - dfree) / math.sqrt(2 * dfree), 2)}

# extreme umpires list: worst 8 by BUM, their pooled legs
ext = collections.defaultdict(list)
for r in pool:
    ext[(r["hp"], r["hpn"], round(r["bz"], 2))].append(r)
worst = sorted(ext.items(), key=lambda kv: kv[0][2])[:8]
best = sorted(ext.items(), key=lambda kv: -kv[0][2])[:8]
res["extreme_umpires"] = {
    "worst8": [{"ump": k[1], "bum_z": k[2], **cell(v)} for k, v in worst],
    "best8": [{"ump": k[1], "bum_z": k[2], **cell(v)} for k, v in best],
    "worst8_pooled": cell([r for _, v in worst for r in v]),
    "best8_pooled": cell([r for _, v in best for r in v]),
}

# ---------- 9. Dabble side pick on mid-band quotes using BUM (direction proxy: low BUM -> YES) ----------
sp = []
for r in q50:
    g = games.get(r["gp"])
    t, bz = bum_tier(g)
    if bz is None:
        continue
    yes = bz < 0
    p = r["mid"] if yes else 1 - r["mid"]
    y = r["y"] if yes else 1 - r["y"]
    hm_yes = r["mid"] >= 0.5
    sp.append({"d": r["date"], "y": y, "mid": p, "ask": None, "agree": yes == hm_yes,
               "yh": r["y"] if hm_yes else 1 - r["y"], "ph": r["mid"] if hm_yes else 1 - r["mid"]})
g1, s1 = cl_mean(sp, lambda r: r["y"] - r["mid"])
g2, s2_ = cl_mean(sp, lambda r: r["yh"] - r["ph"])
res["dabble_sidepick_q50"] = {"n": len(sp), "bum_side_hit": round(100 * sum(r["y"] for r in sp) / len(sp), 2),
                              "bum_side_mid": round(100 * sum(r["mid"] for r in sp) / len(sp), 2),
                              "bum_side_gap": [round(100 * g1, 2), round(100 * s1, 2)],
                              "higher_mid_hit": round(100 * sum(r["yh"] for r in sp) / len(sp), 2),
                              "higher_mid_mid": round(100 * sum(r["ph"] for r in sp) / len(sp), 2),
                              "higher_mid_gap": [round(100 * g2, 2), round(100 * s2_, 2)],
                              "agree_share": round(sum(r["agree"] for r in sp) / len(sp), 3)}

with open(os.path.join(BASE, "res_all.json"), "w") as f:
    json.dump(res, f, indent=1)
print(json.dumps(res, indent=1))
