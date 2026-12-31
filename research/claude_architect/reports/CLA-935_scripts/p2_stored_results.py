"""CLA-935 pass 2: month-level walk-forward of the decliner veto, season
replication by price band, NO-ceiling halves, direction picks, power and
price-efficiency arithmetic. Inputs: stored JSON results of CLA-259/307/354/633.
Read-only on inputs; writes res_p2.json beside this script.
"""
import json
import math

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-935_scripts/res_p2.json"


def rd(p):
    with open(p) as fh:
        return json.load(fh)


def sig(x):
    return 1 / (1 + math.exp(-x))


def lo(p):
    return math.log(p / (1 - p))


res = {}

# ---- a. month-level walk-forward of the veto (85c+ YES floors, real 2026 quotes)
p5 = rd(R + "/CLA-354_scripts/res_p5_rule_forward.json")
bm = p5["by_month"]
rows = []
cum = {"nx": 0, "xg": 0.0, "ne": 0, "eg": 0.0}
tot = {"all_n": 0, "all_h": 0.0, "all_a": 0.0, "wf_n": 0, "wf_h": 0.0, "wf_a": 0.0,
       "always_n": 0, "always_h": 0.0, "always_a": 0.0}
for m in bm:
    ne, nx = m["n_el"], m["n_x"]
    eh = m["el_hit"] or 0.0
    ea = m["el_ask"] or 0.0
    xh, xa = m["x_hit"], m["x_ask"]
    prior_gap = None
    adopt = False
    if cum["nx"] > 0 and cum["ne"] > 0:
        prior_gap = cum["xg"] / cum["nx"] - cum["eg"] / cum["ne"]
        adopt = prior_gap < 0
    month_gap = (xh - xa) - (eh - ea) if ne else None
    rows.append({"m": m["m"], "n_el": ne, "n_x": nx,
                 "el_hit_minus_ask": round(eh - ea, 4) if ne else None,
                 "x_hit_minus_ask": round(xh - xa, 4),
                 "month_gap_x_minus_el": round(month_gap, 4) if month_gap is not None else None,
                 "prior_cum_gap": round(prior_gap, 4) if prior_gap is not None else None,
                 "wf_adopt_veto": adopt})
    tot["all_n"] += ne + nx
    tot["all_h"] += ne * eh + nx * xh
    tot["all_a"] += ne * ea + nx * xa
    tot["always_n"] += ne
    tot["always_h"] += ne * eh
    tot["always_a"] += ne * ea
    if adopt:
        tot["wf_n"] += ne
        tot["wf_h"] += ne * eh
        tot["wf_a"] += ne * ea
    else:
        tot["wf_n"] += ne + nx
        tot["wf_h"] += ne * eh + nx * xh
        tot["wf_a"] += ne * ea + nx * xa
    cum["nx"] += nx
    cum["xg"] += nx * (xh - xa)
    cum["ne"] += ne
    cum["eg"] += ne * (eh - ea)


def summ(pre):
    n = tot[pre + "_n"]
    h = tot[pre + "_h"] / n
    a = tot[pre + "_a"] / n
    return {"n": n, "hit": round(h, 4), "ask": round(a, 4), "hit_minus_ask_pp": round(100 * (h - a), 2),
            "se_pp_binomial": round(100 * math.sqrt(h * (1 - h) / n), 2), "eff_hit_over_ask": round(h / a, 4)}


neg = [r for r in rows if r["month_gap_x_minus_el"] is not None]
res["a_month_wf_veto_yes85"] = {"months": rows, "no_veto": summ("all"), "wf_veto": summ("wf"),
                                "always_veto": summ("always"),
                                "months_x_worse": sum(1 for r in neg if r["month_gap_x_minus_el"] < 0),
                                "months_with_both": len(neg)}

# ---- b. season replication of the outcome floor split by baseline band
ob = rd(R + "/CLA-307_scripts/res_outcome_floor_buckets.json")
rep = {}
for band in ("floors85_all_rungs", "k2_floor", "k3_floor", "base85_90", "base90_95", "base95p"):
    a, b = ob["p2325"][band], ob["p2026"][band]
    row = {}
    for c in ("dn_minus_flat", "up_minus_flat", "dn_minus_up"):
        z1, z2 = a[c]["z"], b[c]["z"]
        row[c] = {"train_2023_25_pp": round(100 * a[c]["diff"], 2), "z_train": round(z1, 2),
                  "test_2026_pp": round(100 * b[c]["diff"], 2), "z_test": round(z2, 2),
                  "same_sign": (a[c]["diff"] > 0) == (b[c]["diff"] > 0)}
    for per, src in (("train", a), ("test", b)):
        row[per + "_cells"] = {k: [src[k]["n"], round(100 * src[k]["hit"], 2), round(100 * src[k]["exp"], 2)]
                               for k in ("dn05", "flat", "up05")}
    rep[band] = row
res["b_season_replication_outcome_floors"] = rep

# real 2026 quotes by ask band and class (CLA-354 P4)
p4 = rd(R + "/CLA-354_scripts/res_p4_real_quotes.json")
fb = {r["k"]: r for r in p4["floors_band"]}
qb = {}
for band in ("85-90", "90-95", "95+"):
    fl = fb[band + "|FL"]
    row = {"cells": {c: [fb[band + "|" + c]["n"], round(100 * fb[band + "|" + c]["hit"], 2),
                         round(100 * fb[band + "|" + c]["cost"], 2), round(100 * fb[band + "|" + c]["hmc"], 2)]
                     for c in ("DN", "FL", "UP", "MISS")}}
    for c in ("DN", "UP"):
        x = fb[band + "|" + c]
        d = x["hmc"] - fl["hmc"]
        se = math.sqrt(x["se"] ** 2 + fl["se"] ** 2)
        row[c + "_minus_FL_pp"] = [round(100 * d, 2), round(100 * se, 2), round(d / se, 2)]
    qb[band] = row
res["b_quotes_by_band"] = qb

# ---- c. NO ceilings by class and half (CLA-633)
r2 = rd(R + "/CLA-633_scripts/results2.json")
hv = r2["5_lockzone_halves"]
res["c_lock_halves"] = {k: {"n": v["vs_ask"]["n"], "hit": v["vs_ask"]["hit"], "ask": v["vs_ask"]["price"],
                            "gap_ask_pp": v["vs_ask"]["gap_pp"], "se_pp": v["vs_ask"]["se_pp"],
                            "gap_mid_pp": v["vs_mid"]["gap_pp"]} for k, v in hv.items()}
con = {}
for cl in ("no_ceiling_gainer", "no_ceiling_decliner", "yes_floor_decliner", "yes_floor_gainer"):
    for h in ("H1_AprJun", "H2_JulSep"):
        side = cl.split("_")[0] + "_" + cl.split("_")[1]
        k, ks = cl + "|" + h, side + "_steady|" + h
        if k in hv and ks in hv:
            d = hv[k]["vs_ask"]["gap_pp"] - hv[ks]["vs_ask"]["gap_pp"]
            se = math.sqrt(hv[k]["vs_ask"]["se_pp"] ** 2 + hv[ks]["vs_ask"]["se_pp"] ** 2)
            con[k] = [round(d, 2), round(se, 2), round(d / se, 2)]
res["c_class_minus_steady_by_half"] = con
res["c_keys"] = sorted(hv.keys())

# ---- d. direction picks on the nearest-50c rung (CLA-307)
dr = rd(R + "/CLA-307_scripts/res_direction.json")
dd = {}
for k in ("rule_05", "h1_rule_05", "h2_rule_05", "rule_10", "rule_flag", "rule_05_dn", "rule_05_up"):
    if k in dr:
        v = dr[k]
        dd[k] = {"n": v["n"], "hit": v["hit"], "mid": v["implied_mid"], "cost": v["cost"],
                 "edge_vs_mid_pp": round(100 * v["hit_minus_mid_p"]["m"], 2),
                 "z_pitcher": round(v["hit_minus_mid_p"]["m"] / v["hit_minus_mid_p"]["se"], 2),
                 "z_vs_cost": round(v["hit_minus_cost_p"]["m"] / v["hit_minus_cost_p"]["se"], 2)}
res["d_direction"] = dd
res["d_slip16"] = {str(p): round(p ** 16, 5) for p in (0.50, 0.5525, 0.60, 0.85, 0.866, 0.898, 0.90, 0.92, 0.96)}

# ---- e. what the frozen tilt implies in probability points, by price
tl = {}
for b in (0.16, 0.27):
    for p in (0.50, 0.85, 0.90, 0.96):
        tl["b%.2f_p%.2f" % (b, p)] = {str(d): round(100 * (sig(lo(p) + b * d) - p), 2) for d in (-1.5, -0.9, 0.9, 1.5)}
res["e_tilt_points"] = tl

# ---- f. legs needed for a forward t of 3 on a class contrast
def need(p, diff_pp, share):
    # two groups: flagged share s and the rest; total legs N so that diff / se = 3
    d = diff_pp / 100
    return int(round(9 * p * (1 - p) * (1 / share + 1 / (1 - share)) / d ** 2))


res["f_legs_needed_t3"] = {
    "floor_96c_tilt_implied_0p6pp": need(0.96, 0.6, 0.18),
    "floor_96c_observed_2p75pp": need(0.96, 2.75, 0.18),
    "floor_90c_decliner_3p2pp": need(0.90, 3.2, 0.165),
    "floor_90c_tilt_implied_1p4pp": need(0.90, 1.4, 0.165),
    "legs_per_season_seen_2026": {"yes_ask_85plus": 3566, "yes_ask_95plus": 396, "no_ask_85plus": 7721},
}

with open(OUT, "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps(res, separators=(",", ":")))
