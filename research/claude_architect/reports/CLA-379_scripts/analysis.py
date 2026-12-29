"""CLA-379 walk-forward analysis: pricing, devigging and execution as leg-selection rules.

Reads only jq/JSONL extracts written by earlier briefs (no databases, nothing from Dec 27+).
Writes results.json beside this file and prints a compact summary.

Splits (chronological): TRAIN Dec 3-16, TEST Dec 17-25, HOLD Dec 26 (Kalshi tracker legs).
"""
import json, math, collections, statistics, os

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-379_scripts/results.json"


def load(path):
    rows = []
    with open(R + path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def window(d):
    if d <= "2026-12-16":
        return "train"
    if d <= "2026-12-25":
        return "test"
    if d == "2026-12-26":
        return "hold"
    return "sealed"


def stats(rows, pkey="p", cluster="d"):
    """hit, mean p, gap (pp), cluster SE of gap (pp), Brier, n, clusters."""
    n = len(rows)
    if n == 0:
        return None
    h = sum(r["y"] for r in rows) / n
    pm = sum(r[pkey] for r in rows) / n
    br = sum((r[pkey] - r["y"]) ** 2 for r in rows) / n
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r[cluster]].append(r)
    res = [sum(r["y"] - r[pkey] for r in g) - len(g) * (h - pm) for g in groups.values()]
    se = math.sqrt(sum(x * x for x in res)) / n if len(groups) >= 2 else None
    bse = math.sqrt(max(pm * (1 - pm), 1e-9) / n)
    return {
        "n": n, "clusters": len(groups), "hit": round(100 * h, 2), "p": round(100 * pm, 2),
        "gap_pp": round(100 * (h - pm), 2),
        "se_pp": None if se is None else round(100 * max(se, bse), 2),
        "brier": round(br, 5),
    }


def paired_brier(rows, k1, k2, cluster="d"):
    """mean Brier(k1) - Brier(k2) with cluster SE; negative means k1 better."""
    n = len(rows)
    diffs = [((r[k1] - r["y"]) ** 2 - (r[k2] - r["y"]) ** 2) for r in rows]
    mu = sum(diffs) / n
    groups = collections.defaultdict(float)
    cnt = collections.defaultdict(int)
    for r, dlt in zip(rows, diffs):
        groups[r[cluster]] += dlt
        cnt[r[cluster]] += 1
    se = math.sqrt(sum((groups[c] - cnt[c] * mu) ** 2 for c in groups)) / n
    return {"n": n, "d_brier_e4": round(1e4 * mu, 3), "se_e4": round(1e4 * se, 3),
            "z": None if se == 0 else round(mu / se, 2)}


def power_devig(a, b):
    """Two-sided power devig of own-side ask a against the other side's ask 1-b."""
    o = 1 - b
    if a <= 0 or o <= 0 or a + o <= 1:
        return a / (a + o) if a + o > 0 else a
    lo, hi = 1.0, 20.0
    for _ in range(80):
        k = (lo + hi) / 2
        if a ** k + o ** k > 1:
            lo = k
        else:
            hi = k
    return a ** ((lo + hi) / 2)


def band(p):
    if p >= 0.98:
        return "98+"
    if p >= 0.95:
        return "95-98"
    if p >= 0.90:
        return "90-95"
    if p >= 0.85:
        return "85-90"
    return "lt85"


res = {}

# ---------------------------------------------------------------- A. Kalshi anchor arms
trk = load("CLA-274_scripts/panel_trk26.jsonl")
L = []
for r in trk:
    a, b = r["a"], r["b"]
    if a is None or b is None or not (0 < b <= a <= 0.99):
        continue
    w = round((a - b) * 100)
    x = dict(r)
    x["w"] = window(r["d"])
    x["wc"] = w
    x["p_ask"] = a
    x["p_mid"] = (a + b) / 2
    x["p_bid"] = b
    x["p_prop"] = a / (a + 1 - b)
    x["p_pow"] = power_devig(a, b)
    L.append(x)

# fit lambda (p = b + lam * (a-b)) on train, tight legs mid >= 0.85
def lam_fit(rows):
    best = None
    for i in range(0, 101):
        lam = i / 100
        br = sum(((r["b"] + lam * (r["a"] - r["b"])) - r["y"]) ** 2 for r in rows)
        if best is None or br < best[1]:
            best = (lam, br)
    return best[0]

base = [x for x in L if x["p_mid"] >= 0.85 and x["wc"] <= 5]
lam = lam_fit([x for x in base if x["w"] == "train"])
for x in L:
    x["p_lam"] = x["b"] + lam * (x["a"] - x["b"])
res["A_lambda_train"] = lam

arms = ["p_ask", "p_mid", "p_bid", "p_prop", "p_pow", "p_lam"]
A = {}
for wname in ["train", "test", "hold"]:
    S = [x for x in base if x["w"] == wname]
    A[wname] = {"n": len(S)}
    for k in arms:
        for bd in ["85-90", "90-95", "95-98", "98+"]:
            sub = [x for x in S if band(x[k]) == bd]
            st = stats(sub, k)
            if st:
                A[wname][k + "|" + bd] = st
    for k in ["p_ask", "p_bid", "p_prop", "p_pow", "p_lam"]:
        A[wname]["brier_mid_minus_" + k] = paired_brier(S, "p_mid", k)
    A[wname]["brier_mid_minus_cal"] = paired_brier([x for x in S if x.get("c") is not None], "p_mid", "c") if any(x.get("c") is not None for x in S) else None
res["A_anchor"] = A

# by sport x side x band on mid, test + hold
AS = {}
for x in base:
    pass
grp = collections.defaultdict(list)
for x in base:
    if x["w"] in ("test", "hold"):
        grp[(x["sp"], x["sd"], band(x["p_mid"]))].append(x)
for k, v in sorted(grp.items()):
    st = stats(v, "p_mid")
    if st and st["n"] >= 60:
        AS["|".join(k)] = st
res["A_sport_side_mid_testhold"] = AS

# ---------------------------------------------------------------- B. width rule
B = {}
for wname in ["train", "test", "hold"]:
    S = [x for x in L if x["w"] == wname and x["p_ask"] >= 0.85]
    for lo, hi, lab in [(0, 1, "1c"), (2, 2, "2c"), (3, 3, "3c"), (4, 5, "4-5c"), (6, 7, "6-7c"), (8, 99, "8c+")]:
        sub = [x for x in S if lo <= x["wc"] <= hi]
        if sub:
            sm = stats(sub, "p_mid")
            sa = stats(sub, "p_ask")
            B[wname + "|" + lab] = {"n": sm["n"], "hit": sm["hit"], "mid": sm["p"], "ask": sa["p"],
                                    "gap_mid": sm["gap_pp"], "gap_ask": sa["gap_pp"], "se": sm["se_pp"]}
res["B_width"] = B

# ---------------------------------------------------------------- C. tail-total / spread boosters
C = {}
for sp in ["nhl", "nba", "ncaab", "nfl", "ncaaf", "mlb"]:
    T = load("CLA-281_scripts/out/tail_%s.jsonl" % sp)
    T = [t for t in T if t.get("pt") is not None and t.get("pn") is not None]
    for t in T:
        t["pmin"] = min(t["pn"], t["pt"])
    dates = sorted(set(t["d"] for t in T))
    cut = dates[len(dates) // 2] if dates else None
    for fam in sorted(set(t["fam"] for t in T)):
        F = [t for t in T if t["fam"] == fam]
        for half in ["early", "late"]:
            H = [t for t in F if (t["d"] < cut) == (half == "early")]
            for thr in [0.90, 0.92, 0.95]:
                for k in ["pn", "pt", "pmin"]:
                    sub = [t for t in H if t[k] >= thr]
                    st = stats(sub, k, cluster="d")
                    if st and st["n"] >= 30:
                        C["%s|%s|%s|%.2f|%s" % (sp, fam, half, thr, k)] = st
            common = [t for t in H if t["pmin"] >= 0.90]
            if len(common) >= 30:
                C["%s|%s|%s|brier_pt_minus_pn_on_pmin90" % (sp, fam, half)] = paired_brier(common, "pt", "pn")
    if sp == "nhl":
        for t9 in [8.5, 9.5, 10.5]:
            sub = [t for t in T if t["fam"] == "T_CEIL" and t["thr"] == t9]
            if sub:
                C["nhl_no_over_%.1f" % t9] = {"n": len(sub), "hit": round(100 * sum(t["y"] for t in sub) / len(sub), 2),
                                              "pn": round(100 * sum(t["pn"] for t in sub) / len(sub), 2),
                                              "pt": round(100 * sum(t["pt"] for t in sub) / len(sub), 2),
                                              "line_mean": round(sum(t["L"] for t in sub) / len(sub), 2)}
        for o in sorted(set(t["o"] for t in T)):
            sub = [t for t in T if t["fam"] == "T_CEIL" and t["o"] == o]
            if sub:
                C["nhl_ceil_offset_%s" % o] = {"n": len(sub), "hit": round(100 * sum(t["y"] for t in sub) / len(sub), 2),
                                               "pn": round(100 * sum(t["pn"] for t in sub) / len(sub), 2),
                                               "pt": round(100 * sum(t["pt"] for t in sub) / len(sub), 2)}
res["C_tails"] = C

# ---------------------------------------------------------------- D. MLB median-vs-mean (item 5)
M = load("CLA-191_scripts/mlb_nb_wf3.jsonl")
for m in M:
    m["pmin_ac"] = min(m["pa"], m["pc"])
D = {}
for fam in ["c", "f"]:
    for s in ["2022", "2023", "2024", "2025", "all"]:
        S = [m for m in M if m["ty"].startswith(fam) and (s == "all" or m["s"] == s)]
        for k in ["pa", "pc", "pg", "ph", "pmin_ac"]:
            sub = [m for m in S if m[k] >= 0.90]
            st = stats(sub, k, cluster="d")
            if st:
                D["%s|%s|%s" % (fam, s, k)] = st
res["D_mlb_median_mean"] = D

# ---------------------------------------------------------------- E. placed legs: PROT YES and classes
P = load("CLA-359_scripts/placed_legs_d26.jsonl")
E = {}
def pcls(r):
    s = r["series"] or ""
    if "PROT" in s:
        return "PROT_" + r["side"]
    if any(z in s for z in ["TOTAL", "SPREAD", "GAME"]):
        return "GAME_" + r["side"]
    return "PROP_" + r["side"]
def pband(a):
    if a >= 0.96:
        return "96+"
    if a >= 0.90:
        return "90-95"
    if a >= 0.85:
        return "85-89"
    return "lt85"
PP = [r for r in P if r["date"] >= "2026-12-01" and r["ask"] is not None and r["y"] is not None and r["ask"] <= 0.99]
for r in PP:
    r["p_ask"] = r["ask"]
    r["d"] = r["date"]
g = collections.defaultdict(list)
for r in PP:
    win = "Dec1-21" if r["date"] <= "2026-12-21" else "Dec22-26"
    g[(pcls(r), pband(r["ask"]), win)].append(r)
for k, v in sorted(g.items()):
    st = stats(v, "p_ask")
    if st and st["n"] >= 15:
        h = st["hit"] / 100
        a = st["p"] / 100
        st["drag_r"] = round(math.log(h / a) / math.log(a), 2) if 0 < h < 1 else None
        E["|".join(k)] = st
res["E_placed"] = E

# ---------------------------------------------------------------- F. execution: RFQ posted vs fair (walk-forward)
FS = load("CLA-181_scripts/fills_sp.jsonl")
FS = [f for f in FS if f.get("F") and f.get("P") and f["P"] > 0]
def fb(F):
    for lo, lab in [(2000, "2000+"), (1000, "1000-2000"), (400, "400-1000"), (100, "100-400"), (25, "25-100")]:
        if F >= lo:
            return lab
    return "lt25"
Fx = {}
for wname, sel in [("fit_to_Dec16", lambda f: f["date"] <= "2026-12-16"), ("test_Dec17_26", lambda f: "2026-12-17" <= f["date"] <= "2026-12-26")]:
    S = [f for f in FS if sel(f)]
    gg = collections.defaultdict(list)
    for f in S:
        gg[fb(f["F"])].append(f)
    for k, v in gg.items():
        ratios = sorted((1 / f["P"]) / f["F"] for f in v)
        Fx[wname + "|" + k] = {"n": len(v), "median_posted_over_fair": round(statistics.median(ratios), 3),
                              "median_fair": round(statistics.median(f["F"] for f in v)),
                              "median_posted": round(statistics.median(1 / f["P"] for f in v)),
                              "wins": sum(1 for f in v if f["won"])}
res["F_rfq"] = Fx

TK = load("CLA-361_scripts/tickets.jsonl")
TKr = collections.defaultdict(list)
for t in TK:
    try:
        t["target"] = float(str(t.get("target")).rstrip("xX"))
    except (TypeError, ValueError):
        t["target"] = 0
    tb = "1000" if t["target"] >= 1000 else "500" if t["target"] >= 500 else "250" if t["target"] >= 250 else "100" if t["target"] >= 100 else "lt100"
    em = sum(1 - l["a"] for l in t["legs"] if l.get("a") is not None)
    TKr[tb].append((t, em))
res["F_tickets"] = {k: {"tickets": len(v), "mean_legs": round(sum(t["n"] for t, _ in v) / len(v), 1),
                        "exp_miss_ask": round(sum(e for _, e in v) / len(v), 2),
                        "real_miss": round(sum(t["nm"] for t, _ in v) / len(v), 2),
                        "wins": sum(1 for t, _ in v if t["won"]),
                        "stake_usd": round(sum(t["stake"] for t, _ in v), 2)} for k, v in TKr.items()}

# ---------------------------------------------------------------- G. Dabble no-vig ranking
DB = load("CLA-274_scripts/dabble_gap_legs_graded.jsonl")
DBp = [r for r in DB if r.get("p_anchor") is not None and r.get("y") is not None]
G = {}
for r in DBp:
    r["d"] = r["slate"]
for half, sel in [("to_Dec05", lambda r: r["slate"] <= "2026-12-05"), ("after_Dec05", lambda r: r["slate"] > "2026-12-05")]:
    S = [r for r in DBp if sel(r)]
    for lo, hi, lab in [(0.9, 1.01, "90+"), (0.8, 0.9, "80-90"), (0.7, 0.8, "70-80"), (0, 0.7, "lt70")]:
        sub = [r for r in S if lo <= r["p_anchor"] < hi]
        st = stats(sub, "p_anchor")
        if st:
            G[half + "|" + lab] = st
slips = []
by = collections.defaultdict(list)
for r in DBp:
    by[r["slate"]].append(r)
for s, v in sorted(by.items()):
    if len(v) < 16:
        continue
    # D1-style: one leg per player, <=2 per game, rank by no-vig
    v2 = sorted(v, key=lambda r: (-r["p_anchor"], r["leg"]))
    pick, pl, gm = [], set(), collections.Counter()
    for r in v2:
        if r["player"] in pl or gm[r["game_id"]] >= 2:
            continue
        pick.append(r); pl.add(r["player"]); gm[r["game_id"]] += 1
        if len(pick) == 16:
            break
    top = v2[:16]
    slips.append({"slate": s, "pool": len(v), "capped_k": len(pick),
                  "top_hits": sum(r["y"] for r in top), "top_exp": round(sum(r["p_anchor"] for r in top), 2),
                  "top_p16": round(math.prod(r["p_anchor"] for r in top), 4),
                  "cap_hits": sum(r["y"] for r in pick) if len(pick) == 16 else None,
                  "cap_exp": round(sum(r["p_anchor"] for r in pick), 2) if len(pick) == 16 else None})
G["slips"] = slips
G["totals"] = {"slates": len(slips), "top_hits": sum(s["top_hits"] for s in slips),
               "top_exp": round(sum(s["top_exp"] for s in slips), 2),
               "top_16of16": sum(1 for s in slips if s["top_hits"] == 16),
               "exp_16of16": round(sum(s["top_p16"] for s in slips), 2),
               "cap_full": sum(1 for s in slips if s["cap_hits"] is not None),
               "cap_hits": sum(s["cap_hits"] for s in slips if s["cap_hits"] is not None),
               "cap_exp": round(sum(s["cap_exp"] for s in slips if s["cap_hits"] is not None), 2)}
res["G_dabble"] = G

with open(OUT, "w") as fh:
    json.dump(res, fh, indent=1)
print("wrote", OUT)
