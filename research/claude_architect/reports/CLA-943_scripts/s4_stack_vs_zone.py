#!/usr/bin/env python3
"""CLA-943 stage 4: is CLA-177's zone decay a posted-multiple effect or a legs-per-game effect?

Pricing only (placement-time asks, bids, fill price). No outcomes are read.
"""
import json, math, collections, statistics, os
import numpy as np

D = os.path.dirname(os.path.abspath(__file__))
L20, L300, L3000 = math.log(20), math.log(300), math.log(3000)
B_FROZEN = np.array([0.149, 0.284, 0.407])
CUT = "2026-12-27"
T = [json.loads(l) for l in open(os.path.join(D, "tk943.jsonl"))]
LG = collections.defaultdict(list)
for l in open(os.path.join(D, "lg943.jsonl")):
    l = json.loads(l)
    LG[(l["tag"], l["tse"])].append(l)


def tick(P):
    return 0.0001 if P < 0.00995 else 0.001


R = []
for t in T:
    if not (t["A"] and t["P"] and t["core"] and t["day"]):
        continue
    legs = LG[(t["tag"], t["tse"])]
    mids = [((l["a"] + l["b"]) / 2 if l["b"] is not None else l["a"]) for l in legs]
    um = -sum(math.log(max(m, 1e-4)) for m in mids)
    u = -math.log(t["A"])
    cc = collections.Counter(l["cls"] for l in legs)
    sc = collections.Counter(l["sp"] for l in legs)
    # legs that share a game with another leg; same-player repeats
    pk = collections.Counter((l["g"], l["pl"]) for l in legs if l["pl"])
    t.update(u=u, um=um, y=math.log(t["P"] / t["A"]), ym=math.log(t["P"]) + um, h1=max(u - L20, 0), h2=max(u - L300, 0), h3=max(u - L3000, 0),
             lpg=t["n"] / t["ng"], phase=("live" if (t["live"] or 0) > 0 else "pre"), fwd=t["day"] >= CUT,
             zone=("<20x" if u < L20 else "20-300x" if u < L300 else "300-3000x" if u < L3000 else ">3000x"),
             w=float(np.mean([l["a"] - m for l, m in zip(legs, mids)])), cls=dict(cc), sps=dict(sc),
             prot_share=cc.get("prot_yes", 0) / len(legs), ncaab_share=sc.get("NCAAB", 0) / len(legs),
             same_player_legs=sum(v for v in pk.values() if v > 1))
    t["sx"] = t["h1"] * math.log(t["lpg"])
    t["lb"] = "1.0-1.5" if t["lpg"] <= 1.5 else "1.5-3" if t["lpg"] <= 3 else "3-6" if t["lpg"] <= 6 else "6+"
    t["curve"] = float(B_FROZEN @ np.array([t["h1"], t["h2"], t["h3"]]))
    R.append(t)
out = {}
pre = [r for r in R if r["phase"] == "pre"]
Fp = [r for r in pre if r["fwd"]]
Tp = [r for r in pre if not r["fwd"]]

# (a) lpg bucket x zone, pregame, train and forward
tab = []
for w, S0 in (("train", Tp), ("fwd", Fp)):
    for z in ("20-300x", "300-3000x", ">3000x"):
        for lb in ("1.0-1.5", "1.5-3", "3-6", "6+"):
            S = [r for r in S0 if r["zone"] == z and r["lb"] == lb]
            if S:
                tab.append({"win": w, "zone": z, "lpg": lb, "n": len(S), "days": sorted({r["day"][5:] for r in S}),
                            "med_posted_x": round(math.exp(statistics.median(r["u"] for r in S))), "mean_y": round(float(np.mean([r["y"] for r in S])), 3),
                            "mean_y_mid": round(float(np.mean([r["ym"] for r in S])), 3), "frozen_curve": round(float(np.mean([r["curve"] for r in S])), 3),
                            "eff_gross": round(float(np.exp(-np.mean([r["y"] for r in S]))), 3), "prot_share": round(float(np.mean([r["prot_share"] for r in S])), 2),
                            "ncaab_share": round(float(np.mean([r["ncaab_share"] for r in S])), 2), "half_spread_c": round(float(np.mean([r["w"] for r in S])) * 100, 2)})
out["lpg_by_zone_pre"] = tab

# (b) composition per day
comp = []
for d in sorted({r["day"] for r in R}):
    for ph in ("pre", "live"):
        S = [r for r in R if r["day"] == d and r["phase"] == ph]
        if not S:
            continue
        cc = collections.Counter(); sc = collections.Counter()
        for r in S:
            cc.update(r["cls"]); sc.update(r["sps"])
        comp.append({"day": d, "phase": ph, "n": len(S), "lpg_min_med_max": [round(min(r["lpg"] for r in S), 2), round(statistics.median(r["lpg"] for r in S), 2), round(max(r["lpg"] for r in S), 2)],
                     "legs_med": statistics.median(r["n"] for r in S), "cls": dict(cc), "sports": dict(sc)})
out["composition"] = comp

# (c) models. Features on ask basis.
def feats(r, kind):
    if kind == "zone":
        return [r["h1"], r["h2"], r["h3"]]
    if kind == "stack":
        return [r["h1"] * math.log(r["lpg"]), r["h3"]]
    if kind == "stack1":
        return [r["h1"] * math.log(r["lpg"])]
    if kind == "zone+stack":
        return [r["h1"], r["h2"], r["h3"], r["h1"] * math.log(r["lpg"])]
    if kind == "h1+stack":
        return [r["h1"], r["h1"] * math.log(r["lpg"])]
    raise ValueError(kind)


def fit(rows, kind, ridge=1e-6):
    Xm = np.array([feats(r, kind) for r in rows]); yv = np.array([r["y"] for r in rows])
    return np.linalg.solve(Xm.T @ Xm + ridge * np.eye(Xm.shape[1]), Xm.T @ yv)


def rm(e):
    e = np.array(e); return [round(float(e.mean()), 3), round(float(np.sqrt((e ** 2).mean())), 3), round(float(np.median(np.abs(e))), 3)]


kinds = ("zone", "stack1", "stack", "h1+stack", "zone+stack")
frozen_fit = {k: fit(Tp, k) for k in kinds}
out["coef_train_pre_le_dec26"] = {k: [round(float(x), 3) for x in v] for k, v in frozen_fit.items()}
out["coef_fwd_pre"] = {k: [round(float(x), 3) for x in fit(Fp, k)] for k in kinds}
days = sorted({r["day"] for r in Fp})
res = []
for d in days + ["ALL"]:
    S = [r for r in Fp if d == "ALL" or r["day"] == d]
    row = {"day": d, "n": len(S), "no_rule": rm([r["y"] for r in S]), "cla177_frozen_curve": rm([r["y"] - r["curve"] for r in S]),
           "cla177_curve_plus_stack": rm([r["y"] - r["curve"] - 0.058 * r["sx"] for r in S])}
    for k in kinds:
        b = frozen_fit[k]
        row["train_fit_" + k] = rm([r["y"] - float(b @ np.array(feats(r, k))) for r in S])
    # expanding refit (all pregame fills before the day)
    for k in ("zone", "h1+stack"):
        e = []
        for r in S:
            b = fit([q for q in pre if q["day"] < r["day"]], k)
            e.append(r["y"] - float(b @ np.array(feats(r, k))))
        row["expanding_" + k] = rm(e)
    res.append(row)
out["forward_model_errors_pre(bias,rmse,medabs)"] = res
# exclude >3000x and Dec 30 short tickets: 20-3000x only
S = [r for r in Fp if r["zone"] in ("20-300x", "300-3000x")]
out["fwd_20_3000x_only"] = {"n": len(S), "no_rule": rm([r["y"] for r in S]), "cla177_frozen_curve": rm([r["y"] - r["curve"] for r in S]),
                            "train_fit_h1+stack": rm([r["y"] - float(frozen_fit["h1+stack"] @ np.array(feats(r, "h1+stack"))) for r in S]),
                            "train_fit_stack1": rm([r["y"] - float(frozen_fit["stack1"] @ np.array(feats(r, "stack1"))) for r in S])}

# (d) day fixed-effect regression, forward + train pregame, 20-3000x: y ~ day FE + a*h1 + b*h1*ln(lpg) + c*prot_share + d*ncaab_share
def fe_reg(rows, extra):
    ds = sorted({r["day"] for r in rows})
    Xm = np.array([[1.0 if r["day"] == d else 0.0 for d in ds] + [r["h1"], r["h1"] * math.log(r["lpg"])] + [r[k] for k in extra] for r in rows])
    yv = np.array([r["y"] for r in rows])
    b, *_ = np.linalg.lstsq(Xm, yv, rcond=None)
    resid = yv - Xm @ b
    XtXi = np.linalg.pinv(Xm.T @ Xm)
    V = XtXi @ (Xm.T @ np.diag(resid ** 2) @ Xm) @ XtXi
    names = ["h1", "h1*ln(lpg)"] + list(extra)
    k0 = len(ds)
    return {"n": len(rows), "days": len(ds), "coef": {n: [round(float(b[k0 + i]), 3), round(float(math.sqrt(max(V[k0 + i, k0 + i], 0))), 3)] for i, n in enumerate(names)}}
mid_zone = [r for r in pre if r["zone"] in ("20-300x", "300-3000x")]
out["day_fe_reg_all_pre_20_3000x"] = fe_reg(mid_zone, [])
out["day_fe_reg_all_pre_20_3000x_controls"] = fe_reg(mid_zone, ["prot_share", "ncaab_share", "w"])
out["day_fe_reg_fwd_pre_20_3000x"] = fe_reg([r for r in mid_zone if r["fwd"]], [])
out["within_day_lpg_spread"] = {d: [round(min(r["lpg"] for r in mid_zone if r["day"] == d), 2), round(max(r["lpg"] for r in mid_zone if r["day"] == d), 2), sum(1 for r in mid_zone if r["day"] == d)] for d in sorted({r["day"] for r in mid_zone})}

# (e) trim to rung, pregame forward only
rat = [(r["payout"] / r["stake"]) / r["rung"] for r in Fp if r["rung"] and r["stake"] and r["payout"]]
out["rung_ratio_fwd_pre"] = {"n": len(rat), "ge_1.05": sum(1 for x in rat if x >= 1.05), "within": sum(1 for x in rat if 0.95 <= x < 1.05), "lt_0.95": sum(1 for x in rat if x < 0.95),
                             "quartiles": [round(float(q), 3) for q in np.quantile(rat, [0.1, 0.25, 0.5, 0.75, 0.9])]}
by_rung = collections.defaultdict(list)
for r in Fp:
    if r["rung"] and r["stake"] and r["payout"]:
        by_rung[int(r["rung"])].append((r["payout"] / r["stake"]) / r["rung"])
out["rung_ratio_by_rung_fwd_pre"] = {k: [len(v), round(statistics.median(v), 3)] for k, v in sorted(by_rung.items())}

# (f) 98.5c+ legs by phase and whether they move the price one tick under the best-case slope 1.0
c985 = collections.Counter()
for r in R:
    if not r["fwd"]:
        continue
    need = math.log(1 + tick(r["P"]) / r["P"])
    for l in LG[(r["tag"], r["tse"])]:
        if l["a"] and l["a"] >= 0.985:
            c985[(r["phase"], l["cls"], "subtick_even_at_full_credit" if -math.log(l["a"]) < need else "moves_tick")] += 1
out["legs_985_fwd"] = {" | ".join(k): v for k, v in sorted(c985.items())}
# residual difference: tickets with 98.5c+ legs vs without, forward pregame, within day (h1+stack train fit residual)
b = frozen_fit["h1+stack"]
dd = []
for d in days:
    S = [r for r in Fp if r["day"] == d and r["zone"] != "<20x"]
    a1 = [r["y"] - float(b @ np.array(feats(r, "h1+stack"))) for r in S if r["n985"] > 0]
    a0 = [r["y"] - float(b @ np.array(feats(r, "h1+stack"))) for r in S if r["n985"] == 0]
    if a1 and a0:
        dd.append({"day": d, "n_with": len(a1), "n_without": len(a0), "resid_with": round(float(np.mean(a1)), 3), "resid_without": round(float(np.mean(a0)), 3)})
out["f3_resid_with_vs_without_985"] = dd

# (g) protected picks flag False rows; (h) quote key union
pp = collections.Counter((r["day"], r["phase"], str(r["pp"]), str(r["coll"])[:40]) for r in R if r["fwd"])
out["protected_picks_fwd"] = {" | ".join(k): v for k, v in sorted(pp.items())}
out["pp_false_tags"] = sorted({str(r["tag"])[:28] for r in R if r["fwd"] and r["pp"] is False})[:20]
out["same_player_legs_fwd_pre"] = {d: [sum(r["same_player_legs"] for r in Fp if r["day"] == d), sum(r["n"] for r in Fp if r["day"] == d)] for d in days}
json.dump(out, open(os.path.join(D, "s4_results.json"), "w"), indent=1)
for k, v in out.items():
    if isinstance(v, list):
        print(k)
        for x in v:
            print("  ", json.dumps(x))
    else:
        print(k, json.dumps(v))
