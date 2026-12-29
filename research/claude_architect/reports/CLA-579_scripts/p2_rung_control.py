"""CLA-579 P2: does the CLA-551 S551-2 lead (untested NO ceilings) survive rung, player and cushion controls?"""
from collections import Counter, defaultdict
from common579 import *

rows = load(OUT + "rows579.jsonl")
L = [r for r in rows if 0.80 <= r["a"] < 0.99]
print("80-99c legs", len(L), "U0", sum(r["tier"] == "U0" for r in L))
for r in L:
    r["r"] = r["y"] - r["a"]
res = {"n_legs_80_99": len(L), "u0_80_99": sum(r["tier"] == "U0" for r in L)}

NC = [r for r in L if r["cls"] == "prop_no_ceiling"]
res["nc_n"] = len(NC)

# 1. composition of U0 vs E30 NO ceilings on the candidate confounders
def comp(v):
    n = len(v)
    return {"n": n,
            "tighter_rung_share": round(sum(x.get("rung_rank", 1) > 1 for x in v) / n, 3),
            "tighter305_share": round(sum(bool(x["tighter305"]) for x in v) / n, 3),
            "player_new_share": round(sum(x["n_pl"] == 0 for x in v) / n, 3),
            "thr_new_share": round(sum(x["n_thr"] == 0 for x in v) / n, 3),
            "mean_ask": round(sum(x["a"] for x in v) / n, 4),
            "by_sport": dict(Counter(x["sp"] for x in v)),
            "zc_n": sum(x["zc"] is not None for x in v),
            "zc_mean": (round(sum(x["zc"] for x in v if x["zc"] is not None) / max(1, sum(x["zc"] is not None for x in v)), 3))}
res["composition"] = {t: comp([x for x in NC if x["tier"] == t]) for t in ("U0", "T1_29", "E30")}

# 2. raw and FE cells by tier x confounder strata
def strata(v, f):
    out = {}
    for t in ("U0", "T1_29", "E30"):
        for s in sorted({f(x) for x in v}, key=str):
            c = [dict(x, e=x["r"]) for x in v if x["tier"] == t and f(x) == s]
            if c:
                out[f"{t}|{s}"] = cell(c)
    return out
res["nc_raw_by_rung"] = strata(NC, lambda x: "safest" if x.get("rung_rank", 1) == 1 else "tighter")
res["nc_raw_by_player_new"] = strata(NC, lambda x: "pl_new" if x["n_pl"] == 0 else ("pl_thin" if x["n_pl"] < 10 else "pl_known"))
res["nc_raw_by_sport"] = strata(NC, lambda x: x["sp"])

# 3. regression on all NO ceilings, FE date x sport (and date x sport x series), clustered by game
def reg(v, fe, extra=()):
    names = ["U0", "T1_29"] + [e[0] for e in extra]
    X = [[x["tier"] == "U0", x["tier"] == "T1_29"] + [e[1](x) for e in extra] for x in v]
    y = [x["r"] for x in v]
    Xd, yd = fe_demean_matrix(X, y, [fe(x) for x in v])
    return ols_cluster(Xd, yd, [x["gk"] for x in v], names)
EXTRA = [("tighter_rung", lambda x: x.get("rung_rank", 1) > 1),
         ("player_new", lambda x: x["n_pl"] == 0),
         ("thr_new", lambda x: x["n_thr"] == 0)]
res["reg_nc"] = {
    "fe_ds_tier_only": reg(NC, lambda x: x["d"] + x["sp"]),
    "fe_ds_controls": reg(NC, lambda x: x["d"] + x["sp"], EXTRA),
    "fe_ds_series_tier_only": reg(NC, lambda x: x["d"] + x["ser"]),
    "fe_ds_series_controls": reg(NC, lambda x: x["d"] + x["ser"], EXTRA),
    "fe_game_series_controls": reg(NC, lambda x: x["gk"] + x["ser"], EXTRA),
}
for sp in ("nba", "nhl", "nfl"):
    v = [x for x in NC if x["sp"] == sp]
    res["reg_nc"][f"{sp}_fe_ds_controls"] = reg(v, lambda x: x["d"], EXTRA)
# halves
for h, lo, hi in (("H1", "0000", "2026-12-11"), ("H2", "2026-12-11", "9999")):
    v = [x for x in NC if lo <= x["d"] < hi]
    res["reg_nc"][f"{h}_fe_ds_controls"] = reg(v, lambda x: x["d"] + x["sp"], EXTRA)

# 4. NBA points/threes NO ceilings with SD headroom control
Z = [x for x in NC if x["zc"] is not None]
def zb(z):
    return "<0.5" if z < 0.5 else ("0.5-1" if z < 1.0 else ("1-1.5" if z < 1.5 else ">=1.5"))
res["nba_zc_n"] = len(Z)
res["nba_zc_bins_raw"] = strata(Z, lambda x: zb(x["zc"]))
res["nba_zc_hit_by_bin"] = {}
for b in ("<0.5", "0.5-1", "1-1.5", ">=1.5"):
    v = [x for x in Z if zb(x["zc"]) == b]
    if v:
        res["nba_zc_hit_by_bin"][b] = {"n": len(v), "hit": round(sum(x["y"] for x in v) / len(v), 4),
                                       "ask": round(sum(x["a"] for x in v) / len(v), 4)}
ZEX = EXTRA + [("zc_lt_1", lambda x: x["zc"] < 1.0), ("zc", lambda x: x["zc"])]
res["reg_nba_zc"] = {"fe_d_tier_only": reg(Z, lambda x: x["d"]),
                     "fe_d_controls_zc": reg(Z, lambda x: x["d"], ZEX)}

# 5. Same controls on all classes (does anything of S551-1 remain?)
ALL = [x for x in L if x["pbase"]]
EX2 = EXTRA
res["reg_props_all"] = {"fe_dsc_tier_only": reg(ALL, lambda x: x["d"] + x["sp"] + x["cls"]),
                        "fe_dsc_controls": reg(ALL, lambda x: x["d"] + x["sp"] + x["cls"], EX2)}
GL = [x for x in L if x["cls"] == "game_line"]
res["reg_game_lines"] = {"fe_ds_tier_only": reg(GL, lambda x: x["d"] + x["sp"])}
dump(res, "res_p2_rung_control.json")
print(json.dumps(res, indent=1)[:9000])
