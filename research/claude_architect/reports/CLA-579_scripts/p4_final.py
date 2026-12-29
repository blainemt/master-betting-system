"""CLA-579 P4: precise walk-forward Brier, band table, series-first-day, coarse borrowed status,
date-paired ticket check, MLB rows in CLA-305 tickets. Games <= Dec 26 only."""
import math
from collections import Counter, defaultdict
from common579 import *

rows = load(OUT + "rows579.jsonl")
L = [r for r in rows if 0.80 <= r["a"] < 0.99]
for r in L:
    r["r"] = r["y"] - r["a"]
NC = [x for x in L if x["cls"] == "prop_no_ceiling"]
PR = [x for x in L if x["cls"] != "game_line"]
res = {}

def reg(v, fe, extra=(), base=("U0", "T1_29")):
    names = list(base) + [e[0] for e in extra]
    X = [[x["tier"] == b for b in base] + [e[1](x) for e in extra] for x in v]
    Xd, yd = fe_demean_matrix(X, [x["r"] for x in v], [fe(x) for x in v])
    return ols_cluster(Xd, yd, [x["gk"] for x in v], names)

# 1. band table (why band FE matters)
res["nc_by_band_tier"] = {}
for b in ("80", "85", "90", "96"):
    for t in ("U0", "T1_29", "E30"):
        c = [dict(x, e=x["r"]) for x in NC if x["bd"] == b and x["tier"] == t]
        if c:
            res["nc_by_band_tier"][f"{b}|{t}"] = cell(c)
res["props_by_band"] = {b: cell([dict(x, e=x["r"]) for x in PR if x["bd"] == b]) for b in ("80", "85", "90", "96")}

# 2. series-first-day (n_ser == 0: series x side never placed before, any band)
SN = [("series_new", lambda x: x["n_ser"] == 0)]
res["series_new"] = {
    "props_raw_series_new": cell([dict(x, e=x["r"]) for x in PR if x["n_ser"] == 0]),
    "props_raw_series_old_U0": cell([dict(x, e=x["r"]) for x in PR if x["n_ser"] > 0 and x["tier"] == "U0"]),
    "props_fe_dscb_with_series_new": reg(PR, lambda x: x["d"] + x["sp"] + x["cls"] + x["bd"], SN),
    "nc_fe_dsb_with_series_new": reg(NC, lambda x: x["d"] + x["sp"] + x["bd"], SN),
}

# 3. precise walk-forward Brier
def wf(v, flag, K=200, loso_sport=False):
    dates = sorted({x["d"] for x in v if x["d"] >= "2026-12-01"})
    out = []
    for d in dates:
        P = [x for x in v if x["d"] < d]
        for x in (x for x in v if x["d"] == d):
            off = 0.0
            if flag(x):
                H = [p for p in P if flag(p) and (not loso_sport or p["sp"] != x["sp"])]
                off = sum(p["r"] for p in H) / (len(H) + K)
            p = min(0.995, max(0.5, x["a"] + off))
            out.append({"e": (x["y"] - p) ** 2 - (x["y"] - x["a"]) ** 2, "gk": x["gk"], "d": x["d"], "fl": flag(x)})
    n = len(out); m = sum(o["e"] for o in out) / n
    G = defaultdict(float)
    for o in out:
        G[o["gk"]] += o["e"]
    s = math.sqrt(sum(g * g for g in G.values()))
    fl = [o for o in out if o["fl"]]
    return {"n": n, "n_flagged": len(fl), "dBrier_e4": round(m * 1e4, 3), "z": round(m / (s / n), 2) if s else None,
            "dBrier_flagged_e4": round(1e4 * sum(o["e"] for o in fl) / max(1, len(fl)), 2)}
U0f = lambda x: x["tier"] == "U0"
res["wf"] = {"nc_U0_K200": wf(NC, U0f), "nc_U0_K50": wf(NC, U0f, 50),
             "nc_U0_loso_K200": wf(NC, U0f, 200, True), "props_U0_K200": wf(PR, U0f),
             "props_U0_loso_K200": wf(PR, U0f, 200, True), "all_U0_K200": wf(L, U0f),
             "props_series_new_K200": wf(PR, lambda x: x["n_ser"] == 0)}

# 4. coarse borrowed status: other sports, same generic series x side (any band)
gen_hist = defaultdict(list)
for r in rows:
    gen_hist[(r["gen"], r["sd"])].append(r)
for x in L:
    H = [h for h in gen_hist[(x["gen"], x["sd"])] if h["d"] < x["d"] and h["sp"] != x["sp"] and h["a"] is not None]
    x["n_xs2"] = len(H)
    x["r_xs2"] = (sum(h["y"] - h["a"] for h in H) / len(H)) if H else None
U0 = [x for x in L if x["tier"] == "U0"]
def bgrp(x):
    if x["n_xs2"] == 0: return "none"
    if x["n_xs2"] < 30: return "thin"
    return "est_pos" if x["r_xs2"] > 0 else "est_neg"
res["borrowed_coarse_U0"] = {g: cell([dict(x, e=x["r"]) for x in U0 if bgrp(x) == g]) for g in ("none", "thin", "est_pos", "est_neg")}
res["borrowed_coarse_U0_by_sport"] = {f"{sp}|{g}": cell([dict(x, e=x["r"]) for x in U0 if bgrp(x) == g and x["sp"] == sp])
                                      for sp in ("nba", "nhl", "nfl", "ncaab", "ncaaf") for g in ("none", "thin", "est_pos", "est_neg")
                                      if any(bgrp(x) == g and x["sp"] == sp for x in U0)}
E = [x for x in U0 if x["n_xs2"] >= 30]
if E:
    X = [[1.0, x["r_xs2"]] for x in E]
    res["borrowed_coarse_slope"] = ols_cluster(X, [x["r"] for x in E], [x["gk"] for x in E], ["const", "r_xs2_slope"])
    res["borrowed_coarse_slope"]["n"] = len(E)

# 5. ticket-level, date-paired: tickets with >=1 U0 leg vs none, same placement date
tier_of = {r["t"]: r["tier"] for r in rows}
tk = defaultdict(list)
for t in load(R + "CLA-305_scripts/ticket_legs_rung.jsonl"):
    tk[t["tk"]].append(t)
byd = defaultdict(lambda: {"u": [0, 0.0, 0, 0], "n": [0, 0.0, 0, 0]})  # miss, exp_miss, legs, tickets
for k, legs in tk.items():
    if any(l["m"] not in tier_of or l.get("a") is None or l.get("y") is None for l in legs):
        continue
    nu = sum(tier_of[l["m"]] == "U0" for l in legs)
    c = byd[legs[0]["ld"]]["u" if nu else "n"]
    c[0] += sum(1 - l["y"] for l in legs); c[1] += sum(1 - l["a"] for l in legs); c[2] += len(legs); c[3] += 1
diffs = []
for d, c in sorted(byd.items()):
    if c["u"][2] and c["n"][2]:
        du = (c["u"][0] - c["u"][1]) / c["u"][2]; dn = (c["n"][0] - c["n"][1]) / c["n"][2]
        diffs.append({"d": d, "u_legs": c["u"][2], "n_legs": c["n"][2], "u_tk": c["u"][3], "n_tk": c["n"][3],
                      "excess_u_pp": round(100 * du, 2), "excess_n_pp": round(100 * dn, 2), "diff_pp": round(100 * (du - dn), 2)})
mean = sum(x["diff_pp"] for x in diffs) / len(diffs)
sd = (sum((x["diff_pp"] - mean) ** 2 for x in diffs) / (len(diffs) - 1)) ** 0.5
res["ticket_date_paired"] = {"dates": len(diffs), "mean_diff_pp": round(mean, 2), "t": round(mean / (sd / len(diffs) ** 0.5), 2),
                             "dates_u_worse": sum(x["diff_pp"] > 0 for x in diffs), "rows": diffs}

# 6. MLB / other rows in CLA-305 tickets
res["cla305_sport_counts"] = dict(Counter(t["sp"] for l in tk.values() for t in l))
res["cla305_mlb_markets"] = sorted({t["m"] for l in tk.values() for t in l if t["sp"] == "mlb"})
dump(res, "res_p4_final.json")
print(json.dumps({k: v for k, v in res.items() if k != "ticket_date_paired"}, indent=0)[:8000])
print(json.dumps({k: v for k, v in res["ticket_date_paired"].items() if k != "rows"}))
