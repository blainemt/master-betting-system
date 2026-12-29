"""CLA-426 stage 2: failure anatomy, cause split, two-sided counterfactuals, walk-forward, Dabble, totals.

Reads only this folder's outputs of build.py. Writes analysis_out.json and prints a readable summary.
All results are on games with PT slate date <= 2026-12-26.
"""
import json, math, collections, statistics, sys

S = "/workspace/master-betting/research/claude_architect/reports/CLA-426_scripts"
OUT = {}


def load(fn):
    return [json.loads(l) for l in open(f"{S}/{fn}")]


games = load("games426.jsonl")
legs = load("legs426.jsonl")
trk = load("trk426.jsonl")
dab = load("dab426.jsonl")

# ------------------------------------------------------------ data checks
bad = 0
for g in games:
    for t, v in g["teams"].items():
        s = sum(p["pts"] for p in g["players"] if p["t"] == t)
        if abs(s - v["s"]) > 0.5:
            bad += 1
OUT["check_points_sum_mismatch_team_games"] = bad
OUT["check_max_slate"] = max(g["sd"] for g in games)
OUT["check_max_leg_slate"] = max(r.get("sd", r["ld"]) for r in legs if r.get("nba"))

PTS_SER = {"KXNBAPTS", "KXNBAPTSPROT", "KXNBAPRA", "KXNBAPRAPROT"}
PLACEBO_SER = {"KXNBAREB", "KXNBAREBPROT", "KXNBAAST", "KXNBAASTPROT", "KXNBA3PT", "KXNBA3PTPROT"}


def cs(rows, f, c="sd"):
    """mean of f with date-clustered SE."""
    n = len(rows)
    if n == 0:
        return [None, None, 0]
    m = sum(f(r) for r in rows) / n
    grp = collections.defaultdict(float)
    for r in rows:
        grp[r[c]] += f(r) - m
    C = len(grp)
    if C < 2:
        return [round(m, 4), None, n]
    se = math.sqrt(sum(v * v for v in grp.values()) * C / (C - 1)) / n
    return [round(m, 4), round(se, 4), n]


MIN_GAMES = 8  # player window games and opponent team games required before any feature is used


def ok(f):
    return bool(f) and (f.get("n") or 0) >= MIN_GAMES and (f.get("n_opp") or 0) >= MIN_GAMES


def band(x):
    """opponent free-throw allowance band; accepts a feature dict (gated) or a raw index."""
    if isinstance(x, dict) or x is None:
        if not ok(x):
            return "NA"
        x = x.get("iD")
    if x is None:
        return "NA"
    return "STINGY" if x < 0.95 else ("SOFT" if x > 1.05 else "MID")


# ------------------------------------------------------------ cause decomposition
def decompose(f, box, pra=False):
    """exact split of (value - window mean) into minutes, FT attempts, FT makes, field goals
    and, for PRA, rebounds + assists. Components sum exactly to value - mean."""
    if not f or box is None or (f.get("mu_min") or 0) <= 0 or f.get("mu_pts") is None:
        return None
    mu_pts, mu_min, mu_ftm, mu_fta = f["mu_pts"], f["mu_min"], f["mu_ftm"], f["mu_fta"]
    mu_ra = (f["mu_reb"] + f["mu_ast"]) if pra else 0.0
    q = (mu_ftm / mu_fta) if mu_fta > 0 else 0.78
    mn, pts, ftm, fta = box["min"], box["pts"], box["ftm"], box["fta"]
    ra = (box["reb"] + box["ast"]) if pra else 0.0
    MIN = (mn - mu_min) * (mu_pts + mu_ra) / mu_min
    FTA = (fta - mn * mu_fta / mu_min) * q
    FTM = ftm - fta * q
    FG = (pts - ftm) - mn * (mu_pts - mu_ftm) / mu_min
    out = {"MIN": MIN, "FTA": FTA, "FTM": FTM, "FG": FG, "tot": pts + ra - mu_pts - mu_ra}
    if pra:
        out["RA"] = ra - mn * mu_ra / mu_min
    return out


def leg_value(r):
    b = r["box"]
    if r["ser"].startswith("KXNBAPRA"):
        return b["pts"] + b["reb"] + b["ast"]
    return b["pts"]


def cause_tag(r):
    """failure cause for a missed points/PRA leg with a box line."""
    pra = r["ser"].startswith("KXNBAPRA")
    d = decompose(r.get("f"), r.get("box"), pra)
    if d is None:
        return None, None
    v = leg_value(r)
    k = r["k"]
    yes = r["s"] == "yes"
    comps = {k2: d[k2] for k2 in ("MIN", "FTA", "FTM", "FG", "RA") if k2 in d}
    if yes:
        worst = min(comps, key=lambda x: comps[x])
        gap = k - v  # points short (>0 on a miss)
        ft_dec = (v - (d["FTA"] + d["FTM"])) >= k  # would have cleared with par free throws
        fta_dec = (v - d["FTA"]) >= k
    else:
        worst = max(comps, key=lambda x: comps[x])
        gap = v - k + 1
        ft_dec = (v - (d["FTA"] + d["FTM"])) < k
        fta_dec = (v - d["FTA"]) < k
    return {"MIN": "MINUTES", "FTA": "FT_ATTEMPTS", "FTM": "FT_MAKES", "FG": "FIELD_GOALS", "RA": "REB_AST"}[worst], {
        "gap": gap, "ft_decisive": ft_dec, "fta_decisive": fta_dec, **{k2: round(v2, 2) for k2, v2 in d.items()}}


# ------------------------------------------------------------ ticket anatomy
tickets = collections.defaultdict(list)
for r in legs:
    tickets[r["tk"]].append(r)
T = {}
for tk, L in tickets.items():
    won = all(r["y"] == 1 for r in L)
    T[tk] = {"won": won, "legs": L, "stake": L[0]["stake"], "ld": L[0]["ld"],
             "misses": [r for r in L if r["y"] == 0]}

is_pts = lambda r: r.get("nba") and r.get("ser") in PTS_SER
nba_pts_tk = [tk for tk, t in T.items() if any(is_pts(r) for r in t["legs"])]
anat = {
    "tickets": len(T), "won": sum(t["won"] for t in T.values()),
    "tickets_with_pts_pra_leg": len(nba_pts_tk),
    "of_which_won": sum(T[tk]["won"] for tk in nba_pts_tk),
    "lost_all_misses_pts_pra": sum(1 for t in T.values() if not t["won"] and all(is_pts(r) for r in t["misses"])),
    "lost_single_miss_pts_pra": sum(1 for t in T.values() if len(t["misses"]) == 1 and is_pts(t["misses"][0])),
    "miss_count_distribution_pts_tickets": dict(collections.Counter(len(T[tk]["misses"]) for tk in nba_pts_tk)),
    "pts_pra_leg_instances": sum(1 for r in legs if is_pts(r)),
    "pts_pra_leg_misses_instances": sum(1 for r in legs if is_pts(r) and r["y"] == 0),
    "date_span": [min(t["ld"] for t in T.values()), max(t["ld"] for t in T.values())],
}
OUT["anatomy"] = anat

# ------------------------------------------------------------ unique leg-sides
U = {}
for r in legs:
    if not r.get("nba") or r.get("kind") != "player":
        continue
    key = r["m"] + "|" + r["s"]
    u = U.setdefault(key, {"m": r["m"], "s": r["s"], "ser": r["ser"], "sd": r["sd"], "k": r["k"], "y": r["y"],
                           "asks": [], "n_tk": 0, "stake": 0.0, "pid": r.get("pid"), "nm": r.get("nm"),
                           "f": r.get("f"), "box": r.get("box"), "prot": r["prot"], "opp": r.get("opp"),
                           "tks": []})
    if r["a"] is not None:
        u["asks"].append(r["a"])
    u["n_tk"] += 1
    u["stake"] += r["stake"]
    u["tks"].append(r["tk"])
for u in U.values():
    u["ask"] = statistics.median(u["asks"]) if u["asks"] else None
    f = u["f"] or {}
    u["band"] = band(f)
    u["dep"] = f.get("ft_share") if ok(f) else None
    u["usg"] = f.get("usg") if ok(f) else None
    if not ok(f):
        u["f"] = None  # features from fewer than MIN_GAMES games are not used anywhere
UL = list(U.values())
P = [u for u in UL if u["ser"] in PTS_SER]
PL = [u for u in UL if u["ser"] in PLACEBO_SER]
OUT["join"] = {
    "unique_player_leg_sides": len(UL), "pts_pra_unique": len(P),
    "pts_pra_with_features": sum(1 for u in P if u["f"] and u["f"].get("mu_pts") is not None),
    "pts_pra_with_box": sum(1 for u in P if u["box"]),
    "pts_pra_unresolved_player": sum(1 for u in P if not u["pid"]),
    "pts_pra_null_ask": sum(1 for u in P if u["ask"] is None),
    "band_counts_pts_pra": dict(collections.Counter(u["band"] for u in P)),
}

# usage / dependence cuts (fixed from the panel distribution, reported)
deps = sorted(u["dep"] for u in P if u["dep"] is not None)
usgs = sorted(u["usg"] for u in P if u["usg"] is not None)
OUT["dist"] = {"ft_share_terciles": [round(deps[len(deps) // 3], 3), round(deps[2 * len(deps) // 3], 3)],
               "usg_terciles": [round(usgs[len(usgs) // 3], 3), round(usgs[2 * len(usgs) // 3], 3)]}
DEP_HI = 0.20
USG_LO = 0.20


def cls(u):
    fam = "PRA" if u["ser"].startswith("KXNBAPRA") else "PTS"
    return f"{fam}{'PROT' if u['prot'] else ''}:{u['s']}"


# calibration by class x band
cal = {}
priced = [u for u in P if u["ask"] is not None]
for c in sorted({cls(u) for u in priced}):
    rows = [u for u in priced if cls(u) == c]
    cal[c] = {"all": [len(rows), round(sum(u["y"] for u in rows) / len(rows), 3), round(sum(u["ask"] for u in rows) / len(rows), 3), cs(rows, lambda u: u["y"] - u["ask"])]}
    for b in ("STINGY", "MID", "SOFT", "NA"):
        rr = [u for u in rows if u["band"] == b]
        if rr:
            cal[c][b] = [len(rr), round(sum(u["y"] for u in rr) / len(rr), 3), round(sum(u["ask"] for u in rr) / len(rr), 3), cs(rr, lambda u: u["y"] - u["ask"])]
OUT["calibration_placed_by_band"] = cal

# usage and dependence cells, YES floors (plain + PROT)
ycells = {}
yes = [u for u in priced if u["s"] == "yes" and u["f"] and u["usg"] is not None]
for name, pred in [("usg_lo(<0.20)", lambda u: u["usg"] < USG_LO), ("usg_hi(>=0.20)", lambda u: u["usg"] >= USG_LO),
                   ("dep_hi(>=0.20)", lambda u: u["dep"] >= DEP_HI), ("dep_lo(<0.20)", lambda u: u["dep"] < DEP_HI),
                   ("stingy&dep_hi", lambda u: u["band"] == "STINGY" and u["dep"] >= DEP_HI),
                   ("soft&dep_hi", lambda u: u["band"] == "SOFT" and u["dep"] >= DEP_HI)]:
    for prot in (False, True):
        rr = [u for u in yes if pred(u) and u["prot"] == prot]
        if rr:
            ycells[f"{name}|prot={prot}"] = [len(rr), round(sum(u["y"] for u in rr) / len(rr), 3), round(sum(u["ask"] for u in rr) / len(rr), 3), cs(rr, lambda u: u["y"] - u["ask"])]
OUT["yes_floor_cells"] = ycells

# ------------------------------------------------------------ failure causes (unique misses with a box)
causes = collections.Counter()
cause_by_band = collections.defaultdict(collections.Counter)
miss_rows = []
for u in P:
    if u["y"] != 0:
        continue
    if not u["box"] or not u["f"] or u["f"].get("mu_pts") is None:
        causes["NO_BOX_OR_FEATURES"] += 1
        continue
    if u["box"]["min"] <= 0:
        causes["DNP"] += 1
        continue
    c, d = cause_tag(u)
    causes[c] += 1
    cause_by_band[u["s"] + ":" + u["band"]][c] += 1
    miss_rows.append({"m": u["m"], "s": u["s"], "sd": u["sd"], "nm": u["nm"], "band": u["band"], "iD": u["f"].get("iD"),
                      "dep": u["dep"], "usg": u["usg"], "prot": u["prot"], "ask": u["ask"], "n_tk": u["n_tk"],
                      "cause": c, **d, "fta": u["box"]["fta"], "mu_fta": round(u["f"]["mu_fta"], 2),
                      "min": u["box"]["min"], "mu_min": round(u["f"]["mu_min"], 1), "pf": u["box"]["pf"]})
OUT["miss_causes"] = dict(causes)
OUT["miss_causes_by_side_band"] = {k: dict(v) for k, v in cause_by_band.items()}
ftdec = [m for m in miss_rows if m["ft_decisive"]]
ftadec = [m for m in miss_rows if m["fta_decisive"]]
OUT["ft_decisive"] = {
    "misses_with_box": len(miss_rows), "ft_decisive": len(ftdec), "fta_decisive": len(ftadec),
    "fta_decisive_by_side_band": dict(collections.Counter(m["s"] + ":" + m["band"] for m in ftadec)),
    "ft_decisive_by_side_band": dict(collections.Counter(m["s"] + ":" + m["band"] for m in ftdec)),
    "fta_decisive_tickets": sum(m["n_tk"] for m in ftadec),
}
# FT component on hits vs misses (do misses carry a larger FT shortfall?)
comp = collections.defaultdict(list)
for u in P:
    if u["box"] and u["f"] and u["f"].get("mu_pts") is not None and u["box"]["min"] > 0:
        d = decompose(u["f"], u["box"])
        comp[(u["s"], u["y"])].append(d)
OUT["components_mean"] = {f"{s}|y={y}": {k: round(sum(d[k] for d in L) / len(L), 2) for k in ("MIN", "FTA", "FTM", "FG", "tot")} | {"n": len(L)}
                          for (s, y), L in comp.items()}
# does the opponent band predict the realised FT-attempt component? (mechanism on placed players)
mech = collections.defaultdict(list)
for u in P:
    if u["box"] and u["f"] and u["f"].get("mu_pts") is not None and u["box"]["min"] > 0:
        mech[u["band"]].append(decompose(u["f"], u["box"])["FTA"])
OUT["fta_component_by_band"] = {b: [round(sum(v) / len(v), 3), round(statistics.pstdev(v) / math.sqrt(len(v)), 3), len(v)] for b, v in mech.items()}
miss_rows.sort(key=lambda m: (m["sd"], m["m"]))
with open(f"{S}/miss_causes426.jsonl", "w") as f:
    for m in miss_rows:
        f.write(json.dumps(m) + "\n")

# ------------------------------------------------------------ two-sided counterfactual rules
def fam(u):
    return u["ser"] in PTS_SER


RULES = {
    "R1_yes_vs_stingy": lambda u: fam(u) and u["s"] == "yes" and u["band"] == "STINGY",
    "R2_yes_vs_stingy_ftdep": lambda u: fam(u) and u["s"] == "yes" and u["band"] == "STINGY" and (u["dep"] or 0) >= DEP_HI,
    "R3_no_vs_soft_ftdep": lambda u: fam(u) and u["s"] == "no" and u["band"] == "SOFT" and (u["dep"] or 0) >= DEP_HI,
    "R4_yes_low_usage": lambda u: fam(u) and u["s"] == "yes" and u["usg"] is not None and u["usg"] < USG_LO,
    "R5_yes_foul_risk": lambda u: fam(u) and u["s"] == "yes" and u["f"] and (u["f"].get("pf36") or 0) >= 4.5 and (u["f"].get("iO_opp") or 0) >= 1.05,
    "R6_yes_zero_ft_prone": lambda u: fam(u) and u["s"] == "yes" and u["f"] and (u["f"].get("zero_ft_share") or 0) >= 0.25,
    "R7_prot_pts_yes_vs_stingy": lambda u: u["ser"] == "KXNBAPTSPROT" and u["band"] == "STINGY",
    "R8_xft_le_-0.3_yes": lambda u: fam(u) and u["s"] == "yes" and u["f"] and u["f"].get("xft") is not None and u["f"]["xft"] <= -0.3,
}


def ticket_mult(L):
    p = 1.0
    for r in L:
        if r["a"] is None:
            return None
        p *= r["a"]
    return 1.0 / p if p > 0 else None


cf = {}
flag_by_key = {}
for name, pred in RULES.items():
    flagged = {k for k, u in U.items() if u["ser"] in PTS_SER | PLACEBO_SER and pred(u)}
    flag_by_key[name] = flagged
    fu = [U[k] for k in flagged]
    pr = [u for u in fu if u["ask"] is not None]
    touched = rescued = won_touched = 0
    d_pnl = 0.0
    rescued_stake = 0.0
    still_lose = 0
    for tk, t in T.items():
        keys = [r["m"] + "|" + r["s"] for r in t["legs"]]
        hitf = [k for k in keys if k in flagged]
        if not hitf:
            continue
        touched += 1
        if t["won"]:
            won_touched += 1
        miss_keys = [r["m"] + "|" + r["s"] for r in t["misses"]]
        if not t["won"] and miss_keys and all(k in flagged for k in miss_keys):
            rescued += 1
            rescued_stake += t["stake"]
        elif not t["won"]:
            still_lose += 1
        # drop-leg counterfactual, payout approximated by 1 / product of asks
        keep = [r for r in t["legs"] if r["m"] + "|" + r["s"] not in flagged]
        act_mult = ticket_mult(t["legs"])
        new_mult = ticket_mult(keep) if keep else None
        if act_mult is None:
            continue  # a leg without an ask: payout cannot be approximated
        actual = t["stake"] * (act_mult - 1) if (t["won"] and act_mult) else -t["stake"]
        if keep and new_mult:
            new = t["stake"] * (new_mult - 1) if all(r["y"] == 1 for r in keep) else -t["stake"]
        else:
            new = 0.0
        d_pnl += new - actual
    cf[name] = {
        "unique_flagged": len(fu), "flagged_hits": sum(u["y"] for u in fu), "flagged_misses": sum(1 - u["y"] for u in fu),
        "flagged_priced": len(pr), "hit_vs_ask": cs(pr, lambda u: u["y"] - u["ask"]) if pr else None,
        "mean_ask": round(sum(u["ask"] for u in pr) / len(pr), 3) if pr else None,
        "tickets_touched": touched, "won_tickets_touched": won_touched, "tickets_rescued": rescued,
        "rescued_stake_usd": round(rescued_stake, 2), "touched_still_lose": still_lose,
        "drop_leg_delta_pnl_usd_approx": round(d_pnl, 2),
    }
OUT["counterfactuals_placed"] = cf

# ------------------------------------------------------------ tracked panel: same rules, calibration and walk-forward
def tband(r):
    return band(r["f"])


TP = []
for r in trk:
    if r["mk"] not in ("player_points", "pts") or r["ask"] is None:
        continue
    if r["src"] == "panel" and (r["bid"] is None or r["ask"] - r["bid"] >= 0.0501):
        continue
    f = r["f"] if ok(r["f"]) else {}
    TP.append({"sd": r["sd"], "s": r["side"], "prot": r["src"] == "prot", "ask": r["ask"], "y": r["hit"],
               "band": tband(r), "dep": f.get("ft_share"), "usg": f.get("usg"), "f": f, "cp": r.get("cp")})
OUT["tracked_points_n"] = {"all": len(TP), "by_src_side": dict(collections.Counter(("prot" if t["prot"] else "plain") + ":" + t["s"] for t in TP)),
                           "dates": [min(t["sd"] for t in TP), max(t["sd"] for t in TP)], "n_dates": len({t["sd"] for t in TP})}
TRULES = {
    "R1_yes_vs_stingy": lambda u: u["s"] == "yes" and u["band"] == "STINGY",
    "R2_yes_vs_stingy_ftdep": lambda u: u["s"] == "yes" and u["band"] == "STINGY" and (u["dep"] or 0) >= DEP_HI,
    "R3_no_vs_soft_ftdep": lambda u: u["s"] == "no" and u["band"] == "SOFT" and (u["dep"] or 0) >= DEP_HI,
    "R4_yes_low_usage": lambda u: u["s"] == "yes" and u["usg"] is not None and u["usg"] < USG_LO,
    "R5_yes_foul_risk": lambda u: u["s"] == "yes" and (u["f"].get("pf36") or 0) >= 4.5 and (u["f"].get("iO_opp") or 0) >= 1.05,
    "R6_yes_zero_ft_prone": lambda u: u["s"] == "yes" and (u["f"].get("zero_ft_share") or 0) >= 0.25,
    "R7_prot_pts_yes_vs_stingy": lambda u: u["prot"] and u["s"] == "yes" and u["band"] == "STINGY",
    "R8_xft_le_-0.3_yes": lambda u: u["s"] == "yes" and u["f"].get("xft") is not None and u["f"]["xft"] <= -0.3,
}


def brier(rows, p):
    return sum((p(r) - r["y"]) ** 2 for r in rows) / len(rows)


def walk_forward(rows, pred, base_pred, shrink=50.0, min_n=30):
    """expanding haircut: flagged legs on date d get ask + shrunk (flag - unflag) residual from earlier dates
    among legs of the same base class (base_pred)."""
    rows = [r for r in rows if base_pred(r)]
    dates = sorted({r["sd"] for r in rows})
    tested = []
    for d in dates:
        prior = [r for r in rows if r["sd"] < d]
        pf = [r for r in prior if pred(r)]
        pu = [r for r in prior if not pred(r)]
        if len(pf) < min_n or len(pu) < min_n:
            continue
        delta = (sum(r["y"] - r["ask"] for r in pf) / len(pf) - sum(r["y"] - r["ask"] for r in pu) / len(pu)) * len(pf) / (len(pf) + shrink)
        for r in rows:
            if r["sd"] == d and pred(r):
                tested.append(dict(r, padj=min(0.99, max(0.01, r["ask"] + delta))))
    if not tested:
        return None
    diff = cs(tested, lambda r: (r["padj"] - r["y"]) ** 2 - (r["ask"] - r["y"]) ** 2)
    return {"n_tested": len(tested), "dates": len({r["sd"] for r in tested}), "hit": round(sum(r["y"] for r in tested) / len(tested), 4),
            "mean_ask": round(sum(r["ask"] for r in tested) / len(tested), 4), "mean_padj": round(sum(r["padj"] for r in tested) / len(tested), 4),
            "brier_ask": round(brier(tested, lambda r: r["ask"]), 5), "brier_adj": round(brier(tested, lambda r: r["padj"]), 5),
            "brier_diff_adj_minus_ask": diff}


trk_res = {}
for name, pred in TRULES.items():
    fl = [u for u in TP if pred(u)]
    side = "no" if name.startswith("R3") else "yes"
    base = (lambda u, side=side, nm=name: u["s"] == side and (u["prot"] if nm.startswith("R7") else True))
    un = [u for u in TP if base(u) and not pred(u)]
    trk_res[name] = {"flagged": [len(fl), round(sum(u["y"] for u in fl) / len(fl), 4) if fl else None,
                                 round(sum(u["ask"] for u in fl) / len(fl), 4) if fl else None, cs(fl, lambda u: u["y"] - u["ask"]) if fl else None],
                     "unflagged_same_side": [len(un), cs(un, lambda u: u["y"] - u["ask"])],
                     "flagged_85plus": cs([u for u in fl if u["ask"] >= 0.85], lambda u: u["y"] - u["ask"]),
                     "flagged_90plus": cs([u for u in fl if u["ask"] >= 0.90], lambda u: u["y"] - u["ask"]),
                     "walk_forward": walk_forward(TP, pred, base)}
OUT["tracked_rules"] = trk_res

# continuous slope of (y - ask) on log iD, points YES / NO, plain tracked legs, date-clustered
def slope(rows, x, y, c="sd"):
    rows = [r for r in rows if x(r) is not None]
    n = len(rows)
    if n < 30:
        return None
    mx = sum(x(r) for r in rows) / n
    my = sum(y(r) for r in rows) / n
    sxx = sum((x(r) - mx) ** 2 for r in rows)
    b = sum((x(r) - mx) * (y(r) - my) for r in rows) / sxx
    g = collections.defaultdict(float)
    for r in rows:
        g[r[c]] += (x(r) - mx) * ((y(r) - my) - b * (x(r) - mx))
    C = len(g)
    se = math.sqrt(sum(v * v for v in g.values()) * C / (C - 1)) / sxx
    return [round(b, 4), round(se, 4), n, round(b / se, 2) if se else None]


lx = lambda r: math.log(r["f"]["iD"]) if r["f"].get("iD") else None
OUT["slopes_tracked"] = {
    "pts_yes_plain_logiD": slope([u for u in TP if u["s"] == "yes" and not u["prot"]], lx, lambda r: r["y"] - r["ask"]),
    "pts_no_plain_logiD": slope([u for u in TP if u["s"] == "no"], lx, lambda r: r["y"] - r["ask"]),
    "pts_yes_prot_logiD": slope([u for u in TP if u["prot"]], lx, lambda r: r["y"] - r["ask"]),
    "pts_yes_plain_xft": slope([u for u in TP if u["s"] == "yes" and not u["prot"]], lambda r: r["f"].get("xft"), lambda r: r["y"] - r["ask"]),
    "pts_yes_plain_usg": slope([u for u in TP if u["s"] == "yes" and not u["prot"]], lambda r: r["f"].get("usg"), lambda r: r["y"] - r["ask"]),
    "placed_pts_yes_logiD": slope([u for u in priced if u["s"] == "yes" and u["f"] and u["f"].get("iD")], lambda r: math.log(r["f"]["iD"]), lambda r: r["y"] - r["ask"]),
    "placed_pts_no_logiD": slope([u for u in priced if u["s"] == "no" and u["f"] and u["f"].get("iD")], lambda r: math.log(r["f"]["iD"]), lambda r: r["y"] - r["ask"]),
}
# calibration table tracked by ask bucket and band (YES plain)
tb = {}
for lo, hi in [(0.70, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0)]:
    for s in ("yes", "no"):
        for b in ("STINGY", "MID", "SOFT"):
            rr = [u for u in TP if not u["prot"] and u["s"] == s and u["band"] == b and lo <= u["ask"] < hi]
            if rr:
                tb[f"{s}|{lo:.2f}-{hi:.2f}|{b}"] = [len(rr), round(sum(u["y"] for u in rr) / len(rr), 3), round(sum(u["ask"] for u in rr) / len(rr), 3)]
OUT["tracked_calibration_buckets"] = tb

# ------------------------------------------------------------ Dabble NBA points / PRA legs
D = [r for r in dab if r["stat"] in ("points", "points_rebounds_assists") and r.get("f") and r["hit"] is not None]
dc = {}
for s in ("more", "less"):
    for b in ("STINGY", "MID", "SOFT", "NA"):
        rr = [r for r in D if r["side"] == s and band(r["f"]) == b]
        if rr:
            pp = [r for r in rr if r.get("pf") is not None]
            dc[f"{s}|{b}"] = [len(rr), round(sum(r["hit"] for r in rr) / len(rr), 3),
                              round(sum(r["pf"] for r in pp) / len(pp), 3) if pp else None]
dab_causes = collections.Counter()
for r in D:
    if r["hit"] == 0 and r.get("box") and r["box"]["min"] > 0 and r["stat"] == "points":
        u = {"f": r["f"], "box": r["box"], "ser": "KXNBAPTS", "k": math.ceil(r["line"]) if r["side"] == "more" else math.floor(r["line"]) + 1,
             "s": "yes" if r["side"] == "more" else "no"}
        c, d = cause_tag(u)
        dab_causes[c + ("|FTA_DEC" if d["fta_decisive"] else "")] += 1
OUT["dabble"] = {"n_points_pra_with_f": len(D), "cells": dc, "points_miss_causes": dict(dab_causes),
                 "all_nba_legs": len(dab), "all_nba_hit": round(sum(r["hit"] for r in dab if r["hit"] is not None) / len([r for r in dab if r["hit"] is not None]), 3)}

# ------------------------------------------------------------ totals / team totals / spreads: whistle
GL = []
for r in legs:
    if not r.get("nba") or r.get("kind") != "game" or r["ser"] not in ("KXNBATOTAL", "KXNBATEAMTOTAL", "KXNBASPREAD"):
        continue
    fa, fb = r.get("f_a") or {}, r.get("f_b") or {}
    if None in (fa.get("iO"), fa.get("iD"), fb.get("iO"), fb.get("iD")):
        continue
    if min(fa.get("n_team") or 0, fa.get("n_opp") or 0, fb.get("n_team") or 0, fb.get("n_opp") or 0) < MIN_GAMES:
        continue
    w = (fa["iO"] * fb["iD"] + fb["iO"] * fa["iD"]) / 2
    side_team = r.get("side_team")
    wt = None
    if side_team == r["ta"]:
        wt = fa["iO"] * fb["iD"]
        fte = fa["iO"] * fb["iD"] - fb["iO"] * fa["iD"]
    elif side_team == r["tb"]:
        wt = fb["iO"] * fa["iD"]
        fte = fb["iO"] * fa["iD"] - fa["iO"] * fb["iD"]
    else:
        fte = None
    GL.append({"key": r["m"] + "|" + r["s"], "ser": r["ser"], "s": r["s"], "sd": r["sd"], "a": r["a"], "y": r["y"], "tk": r["tk"],
               "w": w, "wt": wt, "fte": fte, "real_fta": (r.get("fta_a", 0) + r.get("fta_b", 0)) if r.get("fta_a") is not None else None})
GU = {}
for g in GL:
    u = GU.setdefault(g["key"], dict(g, asks=[], n_tk=0))
    if g["a"] is not None:
        u["asks"].append(g["a"])
    u["n_tk"] += 1
for u in GU.values():
    u["ask"] = statistics.median(u["asks"]) if u["asks"] else None
GUL = [u for u in GU.values() if u["ask"] is not None]
tt = {}
for ser in ("KXNBATOTAL", "KXNBATEAMTOTAL", "KXNBASPREAD"):
    for s in ("yes", "no"):
        rr = [u for u in GUL if u["ser"] == ser and u["s"] == s]
        if not rr:
            continue
        xkey = "w" if ser == "KXNBATOTAL" else ("wt" if ser == "KXNBATEAMTOTAL" else "fte")
        vals = sorted(u[xkey] for u in rr if u[xkey] is not None)
        if len(vals) < 9:
            tt[f"{ser}|{s}"] = {"n": len(rr)}
            continue
        c1, c2 = vals[len(vals) // 3], vals[2 * len(vals) // 3]
        cells = {}
        for nm, pr in [("lo", lambda u: u[xkey] is not None and u[xkey] < c1), ("mid", lambda u: u[xkey] is not None and c1 <= u[xkey] < c2), ("hi", lambda u: u[xkey] is not None and u[xkey] >= c2)]:
            q = [u for u in rr if pr(u)]
            cells[nm] = [len(q), round(sum(u["y"] for u in q) / len(q), 3), round(sum(u["ask"] for u in q) / len(q), 3), len({u["sd"] for u in q}), cs(q, lambda u: u["y"] - u["ask"])]
        tt[f"{ser}|{s}"] = {"n": len(rr), "cuts": [round(c1, 3), round(c2, 3)], "cells": cells,
                            "slope": slope(rr, lambda u: u[xkey], lambda u: u["y"] - u["ask"])}
# does the whistle feature predict real FTA at all?
wr = [g for g in GL if g["real_fta"] is not None]
seen = {}
for g in wr:
    seen[(g["sd"], round(g["w"], 6))] = g
wr = list(seen.values())
if wr:
    mx = sum(g["w"] for g in wr) / len(wr)
    my = sum(g["real_fta"] for g in wr) / len(wr)
    cov = sum((g["w"] - mx) * (g["real_fta"] - my) for g in wr)
    vx = sum((g["w"] - mx) ** 2 for g in wr)
    vy = sum((g["real_fta"] - my) ** 2 for g in wr)
    tt["whistle_vs_real_fta"] = {"games": len(wr), "r": round(cov / math.sqrt(vx * vy), 3), "slope_fta_per_0.1w": round(0.1 * cov / vx, 2)}
OUT["totals"] = tt

json.dump(OUT, open(f"{S}/analysis_out.json", "w"), indent=1)
print(json.dumps(OUT, indent=1))
