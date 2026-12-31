#!/usr/bin/env python3
"""CLA-943 stage 2: forward test of CLA-177's frozen pricing rules on Dec 27-30 fills.

Pricing only. Outcomes are read solely from CLA-884 fx.jsonl rows whose ticker
date token is before 26DEC27 (pre-holdout); later rows are used for asks only.
"""
import json, math, collections, statistics, os
import numpy as np

D = "/workspace/master-betting/research/claude_architect/reports/CLA-943_scripts"
FX = "/workspace/master-betting/research/claude_architect/reports/CLA-884_scripts/fx.jsonl"
L20, L300, L3000 = math.log(20), math.log(300), math.log(3000)
B_FROZEN = np.array([0.149, 0.284, 0.407])   # CLA-177 section 6.3 (slopes 1 / .851 / .567 / .160)
STACK = 0.058                                # CLA-177 M7, shadow
CUT = "2026-12-27"
MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}


def tokkey(tok):
    if not tok:
        return None
    return (int(tok[:2]), MON.get(tok[2:5], 0), int(tok[5:7]))


T = [json.loads(l) for l in open(os.path.join(D, "tk943.jsonl"))]
L = [json.loads(l) for l in open(os.path.join(D, "lg943.jsonl"))]
R = []
for t in T:
    if not (t["A"] and t["P"] and t["core"] and t["day"]):
        continue
    u = -math.log(t["A"])
    t.update(u=u, y=math.log(t["P"] / t["A"]), h1=max(u - L20, 0), h2=max(u - L300, 0), h3=max(u - L3000, 0),
             lpg=t["n"] / t["ng"], zone=("<20x" if u < L20 else "20-300x" if u < L300 else "300-3000x" if u < L3000 else ">3000x"),
             phase=("live" if (t["live"] or 0) > 0 else "pre"), fwd=t["day"] >= CUT)
    t["sx"] = t["h1"] * math.log(t["lpg"])
    R.append(t)
out = {"n_panel": len(R), "n_train": sum(1 for r in R if not r["fwd"]), "n_fwd": sum(1 for r in R if r["fwd"])}


def X(rows, stack=False):
    cols = [[r["h1"], r["h2"], r["h3"]] + ([r["sx"]] if stack else []) for r in rows]
    return np.array(cols, dtype=float)


def fit(rows, stack=False):
    if len(rows) < 8:
        return None
    b, *_ = np.linalg.lstsq(X(rows, stack), np.array([r["y"] for r in rows]), rcond=None)
    return b


def stats(e):
    e = np.array(e, dtype=float)
    return {"n": int(len(e)), "bias": round(float(e.mean()), 4), "mae": round(float(np.abs(e).mean()), 4),
            "rmse": round(float(np.sqrt((e ** 2).mean())), 4)} if len(e) else {"n": 0}


# ---- errors for every forward ticket under each rule ----
days = sorted({r["day"] for r in R})
for r in R:
    prior_pre = [q for q in R if q["day"] < r["day"] and q["phase"] == "pre"]
    b4 = fit(prior_pre)
    b7 = fit(prior_pre, True)
    cur = float(B_FROZEN @ np.array([r["h1"], r["h2"], r["h3"]]))
    r["e0"] = r["y"]
    r["e4"] = r["y"] - cur
    r["e7"] = r["y"] - cur - STACK * r["sx"]
    r["e4r"] = None if b4 is None else r["y"] - float(b4 @ np.array([r["h1"], r["h2"], r["h3"]]))
    r["e7r"] = None if b7 is None else r["y"] - float(b7 @ np.array([r["h1"], r["h2"], r["h3"], r["sx"]]))

F = [r for r in R if r["fwd"]]
tab = []
for ph in ("pre", "live"):
    for d in [x for x in days if x >= CUT] + ["ALL"]:
        S = [r for r in F if r["phase"] == ph and (d == "ALL" or r["day"] == d)]
        if not S:
            continue
        row = {"phase": ph, "day": d, "n": len(S), "med_posted_x": round(math.exp(statistics.median(r["u"] for r in S)), 1),
               "med_legs": statistics.median(r["n"] for r in S), "med_lpg": round(statistics.median(r["lpg"] for r in S), 2),
               "med_eff_gross": round(math.exp(-statistics.median(r["y"] for r in S)), 3)}
        for k in ("e0", "e4", "e7", "e4r", "e7r"):
            v = [r[k] for r in S if r[k] is not None]
            row[k] = stats(v)
        tab.append(row)
out["forward_by_day_phase"] = tab
ztab = []
for ph in ("pre", "live"):
    for z in ("<20x", "20-300x", "300-3000x", ">3000x"):
        for w in ("train", "fwd"):
            S = [r for r in R if r["phase"] == ph and r["zone"] == z and r["fwd"] == (w == "fwd")]
            if S:
                ztab.append({"phase": ph, "zone": z, "win": w, "n": len(S), "days": len({r["day"] for r in S}),
                             "mean_y": round(float(np.mean([r["y"] for r in S])), 3), "curve_mean": round(float(np.mean([r["y"] - r["e4"] for r in S])), 3),
                             "e0": stats([r["e0"] for r in S]), "e4": stats([r["e4"] for r in S]), "e7": stats([r["e7"] for r in S])})
out["by_zone"] = ztab
# per-day win counts frozen curve vs no rule, pregame
wins = []
for d in [x for x in days if x >= CUT]:
    S = [r for r in F if r["day"] == d and r["phase"] == "pre"]
    if S:
        wins.append({"day": d, "n": len(S), "rmse_e0": stats([r["e0"] for r in S])["rmse"], "rmse_e4": stats([r["e4"] for r in S])["rmse"],
                     "rmse_e7": stats([r["e7"] for r in S])["rmse"]})
out["pre_day_rmse"] = wins

# ---- forward refit of the curve and stack coefficient (pregame forward tickets only) ----
Fp = [r for r in F if r["phase"] == "pre"]
Tp = [r for r in R if not r["fwd"] and r["phase"] == "pre"]


def ols_se(rows, stack):
    Xm, yv = X(rows, stack), np.array([r["y"] for r in rows])
    b, *_ = np.linalg.lstsq(Xm, yv, rcond=None)
    res = yv - Xm @ b
    XtXi = np.linalg.pinv(Xm.T @ Xm)
    meat = np.zeros_like(XtXi)
    for d in {r["day"] for r in rows}:
        idx = [i for i, r in enumerate(rows) if r["day"] == d]
        g = Xm[idx].T @ res[idx]
        meat += np.outer(g, g)
    V = XtXi @ meat @ XtXi
    return [round(float(x), 3) for x in b], [round(float(math.sqrt(max(v, 0))), 3) for v in np.diag(V)]


out["refit_train_pre"] = dict(zip(("b", "se_daycluster"), ols_se(Tp, True))) if len(Tp) > 8 else None
out["refit_fwd_pre"] = dict(zip(("b", "se_daycluster"), ols_se(Fp, True))) if len(Fp) > 8 else None
# stack coefficient alone on frozen-curve residuals, forward pregame, leave-one-day-out
def stack_only(rows):
    s = np.array([r["sx"] for r in rows]); e = np.array([r["e4"] for r in rows])
    return float((s @ e) / (s @ s)) if (s @ s) > 0 else None
out["stack_on_frozen_resid_fwd_pre"] = {"coef": round(stack_only(Fp), 4), "lodo": {d: round(stack_only([r for r in Fp if r["day"] != d]), 4) for d in sorted({r["day"] for r in Fp})},
                                        "corr_u_lnlpg": round(float(np.corrcoef([r["u"] for r in Fp], [math.log(r["lpg"]) for r in Fp])[0, 1]), 3)}
# realized marginal credit slope by zone on forward pregame fills: d ln(1/P) / d u
sl = {}
for z in ("20-300x", "300-3000x", ">3000x"):
    S = [r for r in Fp if r["zone"] == z]
    if len(S) >= 6:
        uu = np.array([r["u"] for r in S]); lp = np.array([-math.log(r["P"]) for r in S])
        k = np.polyfit(uu, lp, 1)
        sl[z] = {"n": len(S), "slope": round(float(k[0]), 3), "u_range": [round(float(uu.min()), 2), round(float(uu.max()), 2)]}
out["fwd_pre_within_zone_slope"] = sl

# ---- F5 tick grid, forward ----
def tick(P):
    return 0.0001 if P < 0.00995 else 0.001
grid = {"n": 0, "on_grid": 0, "share": []}
for r in F:
    if r["psrc"] != "fills":
        continue
    P = r["P"]; tk = tick(P)
    grid["n"] += 1
    grid["on_grid"] += int(abs(P / tk - round(P / tk)) < 1e-6)
    grid["share"].append(tk / P)
sh = sorted(grid["share"])
out["tick_fwd"] = {"n": grid["n"], "on_grid": grid["on_grid"], "median_tick_share": round(statistics.median(sh), 4),
                   "share_ge_5pct": sum(1 for x in sh if x >= 0.05), "share_ge_10pct": sum(1 for x in sh if x >= 0.10),
                   "p_below_1c": sum(1 for r in F if r["P"] < 0.00995)}

# ---- R2/R3 forward flag rates (no outcomes) ----
key = lambda r: (r["tag"], r["tse"])
legs_by = collections.defaultdict(list)
for l in L:
    legs_by[(l["tag"], l["tse"])].append(l)
def slope(u):
    return 1.0 if u < L20 else 0.851 if u < L300 else 0.567 if u < L3000 else 0.160
r3 = collections.defaultdict(lambda: {"tickets": 0, "tickets_with_985": 0, "legs": 0, "legs_985": 0, "legs_97": 0, "subtick_legs": 0, "ncaab_legs": 0, "ncaab_tickets": 0,
                                      "player_no_legs": 0, "yes_prop_unprot": 0, "prot_yes": 0, "prot_yes_lt96": 0})
for r in F:
    c = r3[r["day"]]; c["tickets"] += 1
    ll = legs_by[key(r)]
    c["legs"] += len(ll); c["tickets_with_985"] += int(r["n985"] > 0); c["legs_985"] += r["n985"]; c["legs_97"] += r["n97"]
    need = math.log(1 + tick(r["P"]) / r["P"])
    c["subtick_legs"] += sum(1 for l in ll if l["a"] and -math.log(l["a"]) * slope(r["u"]) < need)
    nc = sum(1 for l in ll if l["sp"] == "NCAAB"); c["ncaab_legs"] += nc; c["ncaab_tickets"] += int(nc > 0)
    c["player_no_legs"] += sum(1 for l in ll if l["cls"] == "prop_no")
    c["yes_prop_unprot"] += sum(1 for l in ll if l["cls"] == "prop_yes")
    c["prot_yes"] += sum(1 for l in ll if l["cls"] == "prot_yes")
    c["prot_yes_lt96"] += sum(1 for l in ll if l["cls"] == "prot_yes" and l["a"] and l["a"] < 0.96)
out["compliance_fwd_by_day"] = {d: dict(v) for d, v in sorted(r3.items())}
out["protected_picks_flag_fwd"] = dict(collections.Counter(str(r["pp"]) for r in F))

# ---- R1' trim to rung, forward (net multiple = payout / stake) ----
tr = {"n_rung": 0, "over_5pct": 0, "within_5pct": 0, "under_5pct": 0, "trim_tickets": 0, "legs_trimmed": 0, "win_gain_at_ask": []}
by_phase_ratio = collections.defaultdict(list)
for r in F:
    if not (r["rung"] and r["stake"] and r["payout"]):
        continue
    net = r["payout"] / r["stake"]; ratio = net / r["rung"]
    by_phase_ratio[r["phase"]].append(ratio)
    tr["n_rung"] += 1
    tr["over_5pct"] += int(ratio >= 1.05); tr["within_5pct"] += int(0.95 <= ratio < 1.05); tr["under_5pct"] += int(ratio < 0.95)
    if ratio >= 1.05 and r["phase"] == "pre":
        room = math.log(ratio); s = slope(r["u"]); gain = 0.0; k = 0
        for l in sorted(legs_by[key(r)], key=lambda x: x["a"] or 1):
            cost = -math.log(l["a"]) * s if l["a"] else 9
            if cost <= room:
                room -= cost; gain += -math.log(l["a"]); k += 1
        if k:
            tr["trim_tickets"] += 1; tr["legs_trimmed"] += k; tr["win_gain_at_ask"].append(math.exp(gain))
tr["median_win_gain_at_ask"] = round(statistics.median(tr["win_gain_at_ask"]), 3) if tr["win_gain_at_ask"] else None
tr.pop("win_gain_at_ask")
tr["ratio_median_by_phase"] = {k: [len(v), round(statistics.median(v), 3)] for k, v in by_phase_ratio.items()}
out["trim_to_rung_fwd"] = tr

# ---- F4 maker concentration ----
mk = collections.Counter((r["maker"] or "none")[:8] for r in F)
mk0 = collections.Counter((r["maker"] or "none")[:8] for r in R if not r["fwd"])
out["maker_fwd_top"] = mk.most_common(6); out["maker_train_top"] = mk0.most_common(6)
by_m = collections.defaultdict(list)
for r in Fp:
    by_m[(r["maker"] or "none")[:8]].append(r["e4"])
out["maker_fwd_pre_resid"] = {m: {"n": len(v), "mean_e4": round(float(np.mean(v)), 3)} for m, v in by_m.items() if len(v) >= 5}
out["requote_fwd"] = {"rows_with_field": sum(1 for r in F if r["requote_improved"] is not None), "improved": sum(1 for r in F if r["requote_improved"])}

# ---- same-game structure, forward vs train ----
def struct(rows):
    return {"n": len(rows), "med_legs": statistics.median(r["n"] for r in rows), "med_games": statistics.median(r["ng"] for r in rows),
            "med_lpg": round(statistics.median(r["lpg"] for r in rows), 2), "med_maxk": statistics.median(r["maxk"] for r in rows),
            "share_lpg_gt3": round(sum(1 for r in rows if r["lpg"] > 3) / len(rows), 3)}
out["structure"] = {"train_pre": struct(Tp), "fwd_pre": struct(Fp), "fwd_live": struct([r for r in F if r["phase"] == "live"])}

# ---- pre-holdout outcome check + sealed forecast from CLA-884 fill-leg slots ----
fx = [json.loads(l) for l in open(FX)]
seal = collections.Counter()
for r in fx:
    k = tokkey(r.get("tok"))
    r["pre_holdout"] = bool(k and k < (26, 12, 27))
    seal[(r["pre_holdout"], r.get("y") is not None)] += 1
out["fx_seal_check"] = {str(k): v for k, v in seal.items()}
def seg(r):
    c = r.get("cls") or ""
    a = r.get("a") or 0
    if c.startswith("PROT") or "PROT" in c:
        return "prot_yes_lt96" if a < 0.96 else "prot_yes_96plus"
    return c
out["fx_classes"] = dict(collections.Counter(r.get("cls") for r in fx))
uniq = {}
for r in sorted(fx, key=lambda r: r.get("tse") or 0):
    if r.get("a") is None:
        continue
    uniq.setdefault((r["t"], r["s"]), r)
U = list(uniq.values())
def mid(r):
    return (r["a"] + r["b"]) / 2 if r.get("b") is not None else r["a"]
pre_tab, seal_tab = [], []
for band, lo, hi in (("90-98.5c", 0.90, 0.985), ("98.5c+", 0.985, 1.01), ("80-90c", 0.80, 0.90)):
    groups = collections.defaultdict(list)
    for r in U:
        if lo <= r["a"] < hi and r.get("sp") in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb", "NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
            groups[(seg(r), r["pre_holdout"])].append(r)
    for (sg, ph), S in sorted(groups.items()):
        if ph:
            S = [r for r in S if r.get("y") is not None]
            if len(S) < 20:
                continue
            yv = np.array([r["y"] for r in S], dtype=float); av = np.array([r["a"] for r in S]); mv = np.array([mid(r) for r in S])
            gm = collections.defaultdict(list)
            for r, e in zip(S, yv - mv):
                gm[r["g"]].append(e)
            gs = np.array([sum(v) for v in gm.values()]); G = len(gm)
            se = float(math.sqrt(G / (G - 1) * (gs ** 2).sum()) / len(S)) if G > 1 else None
            pre_tab.append({"band": band, "seg": sg, "n": len(S), "games": G, "ask": round(float(av.mean()), 4), "mid": round(float(mv.mean()), 4),
                            "hit": round(float(yv.mean()), 4), "hit_minus_mid_pp": round(float((yv - mv).mean()) * 100, 2), "se_game_pp": round(se * 100, 2) if se else None,
                            "brier_ask": round(float(((yv - av) ** 2).mean()), 5), "brier_mid": round(float(((yv - mv) ** 2).mean()), 5)})
        else:
            av = np.array([r["a"] for r in S]); mv = np.array([mid(r) for r in S])
            seal_tab.append({"band": band, "seg": sg, "n": len(S), "games": len({r["g"] for r in S}), "sum_ask": round(float(av.sum()), 2), "sum_mid": round(float(mv.sum()), 2),
                             "mean_ask": round(float(av.mean()), 4), "mean_mid": round(float(mv.mean()), 4)})
out["pre_holdout_fill_legs"] = pre_tab
out["sealed_segments_dec27_29"] = seal_tab
json.dump(out, open(os.path.join(D, "s2_results.json"), "w"), indent=1)
print(json.dumps(out, indent=None)[:200])
