"""CLA-579 P3: attenuation audit of CLA-551's FE cells, band FE, date-cluster SE, leave-one-sport-out
transfer, walk-forward Brier arms, NHL detail, ticket-level U0 lint check. Games <= Dec 26 only."""
import math
from collections import Counter, defaultdict
from common579 import *

rows = load(OUT + "rows579.jsonl")
L = [r for r in rows if 0.80 <= r["a"] < 0.99]
for r in L:
    r["r"] = r["y"] - r["a"]
res = {}

# 1. attenuation: share of U0 legs sitting in FE groups that hold no non-U0 leg
def pure_share(v, fe):
    g = defaultdict(list)
    for x in v:
        g[fe(x)].append(x["tier"])
    u0 = [x for x in v if x["tier"] == "U0"]
    pure = sum(1 for x in u0 if all(t == "U0" for t in g[fe(x)]))
    return {"u0": len(u0), "u0_in_pure_groups": pure, "share": round(pure / max(1, len(u0)), 3)}
res["attenuation"] = {
    "all_dxsxc": pure_share(L, lambda x: x["d"] + x["sp"] + x["cls"]),
    "all_dxs": pure_share(L, lambda x: x["d"] + x["sp"]),
    "nc_dxs": pure_share([x for x in L if x["cls"] == "prop_no_ceiling"], lambda x: x["d"] + x["sp"]),
}
# CLA-551-style demeaned cell vs regression contrast, same FE, same legs
v = [dict(x) for x in L]
demean(v, lambda x: x["d"] + x["sp"] + x["cls"], "r", "e")
res["cla551_style_cell_U0"] = cell([x for x in v if x["tier"] == "U0"])
res["cla551_style_cell_U0_mixed_groups_only"] = None
g = defaultdict(set)
for x in v:
    g[x["d"] + x["sp"] + x["cls"]].add(x["tier"])
res["cla551_style_cell_U0_mixed_groups_only"] = cell([x for x in v if x["tier"] == "U0" and len(g[x["d"] + x["sp"] + x["cls"]]) > 1])

def reg(v, fe, extra=(), cl=lambda x: x["gk"]):
    names = ["U0", "T1_29"] + [e[0] for e in extra]
    X = [[x["tier"] == "U0", x["tier"] == "T1_29"] + [e[1](x) for e in extra] for x in v]
    Xd, yd = fe_demean_matrix(X, [x["r"] for x in v], [fe(x) for x in v])
    return ols_cluster(Xd, yd, [cl(x) for x in v], names)
PN = [("player_new", lambda x: x["n_pl"] == 0), ("tighter_rung", lambda x: x.get("rung_rank", 1) > 1)]
NC = [x for x in L if x["cls"] == "prop_no_ceiling"]
PR = [x for x in L if x["cls"] != "game_line"]
GL = [x for x in L if x["cls"] == "game_line"]
res["reg"] = {
    "nc_fe_dsb": reg(NC, lambda x: x["d"] + x["sp"] + x["bd"]),
    "nc_fe_dsb_controls": reg(NC, lambda x: x["d"] + x["sp"] + x["bd"], PN),
    "nc_fe_dsb_dateclust": reg(NC, lambda x: x["d"] + x["sp"] + x["bd"], (), lambda x: x["d"]),
    "props_fe_dscb": reg(PR, lambda x: x["d"] + x["sp"] + x["cls"] + x["bd"]),
    "props_fe_dscb_controls": reg(PR, lambda x: x["d"] + x["sp"] + x["cls"] + x["bd"], PN),
    "prot_fe_dsb": reg([x for x in L if x["cls"] == "prot_floor_yes"], lambda x: x["d"] + x["sp"] + x["bd"]),
    "std_yes_fe_dsb": reg([x for x in L if x["cls"] == "std_prop_yes"], lambda x: x["d"] + x["sp"] + x["bd"]),
    "game_lines_fe_dsb": reg(GL, lambda x: x["d"] + x["sp"] + x["bd"]),
    "ncaab_placebo_fe_db": reg([x for x in GL if x["sp"] == "ncaab"], lambda x: x["d"] + x["bd"]),
}
for sp in ("nba", "nhl", "nfl"):
    res["reg"][f"nc_{sp}_fe_db"] = reg([x for x in NC if x["sp"] == sp], lambda x: x["d"] + x["bd"])
    res["reg"][f"props_{sp}_fe_dcb"] = reg([x for x in PR if x["sp"] == sp], lambda x: x["d"] + x["cls"] + x["bd"])
for h, lo, hi in (("H1", "0000", "2026-12-11"), ("H2", "2026-12-11", "9999")):
    res["reg"][f"nc_{h}_fe_dsb"] = reg([x for x in NC if lo <= x["d"] < hi], lambda x: x["d"] + x["sp"] + x["bd"])

# 2. leave-one-sport-out: pooled contrast from two sports vs held-out sport
loso = {}
for hold in ("nba", "nhl", "nfl"):
    tr = [x for x in NC if x["sp"] != hold]
    te = [x for x in NC if x["sp"] == hold]
    loso[hold] = {"train_U0": reg(tr, lambda x: x["d"] + x["sp"] + x["bd"])["U0"],
                  "test_U0": reg(te, lambda x: x["d"] + x["bd"])["U0"]}
res["loso_nc"] = loso

# 3. walk-forward Brier arms on NO ceilings (Dec 1-26), offsets from earlier dates only
def wf(v, flag, K=200, loso_sport=False):
    dates = sorted({x["d"] for x in v if x["d"] >= "2026-12-01"})
    E, rows_e = [], []
    for d in dates:
        P = [x for x in v if x["d"] < d]
        for x in v:
            if x["d"] != d:
                continue
            if flag(x):
                H = [p for p in P if flag(p) and (not loso_sport or p["sp"] != x["sp"])]
                off = sum(p["r"] for p in H) / (len(H) + K)
            else:
                off = 0.0
            p = min(0.995, max(0.5, x["a"] + off))
            e = (x["y"] - p) ** 2 - (x["y"] - x["a"]) ** 2
            rows_e.append({"e": e, "gk": x["gk"], "d": x["d"], "off": off, "flag": flag(x)})
    c = cell(rows_e)
    return {"n": c["n"], "dBrier_e4": round(c["d_pp"] * 100, 3), "z": c["z"],
            "n_flagged": sum(r["flag"] for r in rows_e),
            "mean_off_flagged_pp": round(100 * sum(r["off"] for r in rows_e if r["flag"]) / max(1, sum(r["flag"] for r in rows_e)), 2)}
U0f = lambda x: x["tier"] == "U0"
res["wf_nc"] = {"U0_offset_K200": wf(NC, U0f), "U0_offset_K50": wf(NC, U0f, 50),
                "U0_offset_loso_K200": wf(NC, U0f, 200, True), "U0_offset_loso_K50": wf(NC, U0f, 50, True),
                "player_new_offset_K200": wf(NC, lambda x: x["n_pl"] == 0)}
res["wf_props"] = {"U0_offset_K200": wf(PR, U0f), "U0_offset_loso_K200": wf(PR, U0f, 200, True)}

# 4. NHL untested NO ceilings: what are they?
nhl = [x for x in NC if x["sp"] == "nhl"]
res["nhl_nc_by_series_thr_tier"] = {}
for k in sorted({(x["ser"], x["thr"]) for x in nhl}, key=str):
    for t in ("U0", "T1_29", "E30"):
        c = [x for x in nhl if (x["ser"], x["thr"]) == k and x["tier"] == t]
        if c:
            res["nhl_nc_by_series_thr_tier"][f"{k[0]}|{k[1]}|{t}"] = {
                "n": len(c), "hit": round(sum(x["y"] for x in c) / len(c), 3),
                "ask": round(sum(x["a"] for x in c) / len(c), 3), "bands": dict(Counter(x["bd"] for x in c)),
                "dates": sorted({x["d"] for x in c})[:3]}
res["nhl_u0_dates"] = dict(Counter(x["d"] for x in nhl if x["tier"] == "U0"))
res["nfl_u0_dates"] = dict(Counter(x["d"] for x in NC if x["sp"] == "nfl" and x["tier"] == "U0"))
res["nba_u0_dates"] = dict(Counter(x["d"] for x in NC if x["sp"] == "nba" and x["tier"] == "U0"))

# 5. ticket-level: real tickets (CLA-305) by number of U0 legs (any ask)
tier_of = {r["t"]: r["tier"] for r in rows}
ask_of = {r["t"]: r["a"] for r in rows}
tk = defaultdict(list)
for t in load(R + "CLA-305_scripts/ticket_legs_rung.jsonl"):
    tk[t["tk"]].append(t)
bins = defaultdict(lambda: {"tickets": 0, "legs": 0, "clean": 0, "exp_clean": 0.0, "miss": 0, "exp_miss": 0.0})
unmatched = 0
for k, legs in tk.items():
    if any(l["m"] not in tier_of or l.get("a") is None or l.get("y") is None for l in legs):
        unmatched += 1
        continue
    nu = sum(tier_of[l["m"]] == "U0" for l in legs)
    b = bins["0" if nu == 0 else ("1" if nu == 1 else ("2-3" if nu <= 3 else "4+"))]
    b["tickets"] += 1; b["legs"] += len(legs)
    b["clean"] += all(l["y"] == 1 for l in legs)
    b["exp_clean"] += math.prod(l["a"] for l in legs)
    b["miss"] += sum(1 - l["y"] for l in legs); b["exp_miss"] += sum(1 - l["a"] for l in legs)
for b in bins.values():
    b["exp_clean"] = round(b["exp_clean"], 2); b["exp_miss"] = round(b["exp_miss"], 1)
    b["miss_minus_exp_per_ticket"] = round((b["miss"] - b["exp_miss"]) / b["tickets"], 3)
res["tickets_by_u0"] = dict(bins); res["tickets_unmatched"] = unmatched
dump(res, "res_p3_robust.json")
print(json.dumps(res, indent=0)[:12000])
