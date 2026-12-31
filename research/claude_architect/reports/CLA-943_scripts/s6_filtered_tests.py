#!/usr/bin/env python3
"""CLA-943 stage 6: forward tests restricted to tickets whose legs all carry a bid (verifiable asks).

Pricing only; no outcome is read.
"""
import json, math, collections, os, statistics, re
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
R = []
for t in T:
    if not (t["A"] and t["P"] and t["core"] and t["day"]):
        continue
    legs = LG[(t["tag"], t["tse"])]
    u = -math.log(t["A"])
    cc = collections.Counter(l["cls"] for l in legs); sc = collections.Counter(l["sp"] for l in legs)
    fam = re.sub(r"(_TOPUP\d*|_\d+X)", "", str(t["tag"]))
    t.update(u=u, y=math.log(t["P"] / t["A"]), h1=max(u - L20, 0), h2=max(u - L300, 0), h3=max(u - L3000, 0), lpg=t["n"] / t["ng"],
             phase=("live" if (t["live"] or 0) > 0 else "pre"), fwd=t["day"] >= CUT, nobid=any(l["b"] is None for l in legs), fam=fam,
             prot=cc.get("prot_yes", 0) / len(legs), pno=(cc.get("prot_no", 0) + cc.get("prop_no", 0)) / len(legs), ncaab=sc.get("NCAAB", 0) / len(legs),
             team=sum(v for k, v in cc.items() if k in ("spread", "game_total", "team_total", "moneyline")) / len(legs), cls=dict(cc),
             zone=("<20x" if u < L20 else "20-300x" if u < L300 else "300-3000x" if u < L3000 else ">3000x"))
    t["sx"] = t["h1"] * math.log(t["lpg"]); t["curve"] = float(B_FROZEN @ np.array([t["h1"], t["h2"], t["h3"]]))
    R.append(t)
out = {"nobid_counts": {" | ".join(k): v for k, v in sorted(collections.Counter((r["day"], r["phase"], "nobid" if r["nobid"] else "bid") for r in R).items())}}
pre = [r for r in R if r["phase"] == "pre" and not r["nobid"]]
Fp = [r for r in pre if r["fwd"]]; Tp = [r for r in pre if not r["fwd"]]
out["n_train_pre_bid"] = len(Tp); out["n_fwd_pre_bid"] = len(Fp)


def feats(r, k):
    return {"zone": [r["h1"], r["h2"], r["h3"]], "stack1": [r["sx"]], "stack": [r["sx"], r["h3"]], "h1+stack": [r["h1"], r["sx"]],
            "zone+stack": [r["h1"], r["h2"], r["h3"], r["sx"]]}[k]


def fit(rows, k):
    Xm = np.array([feats(r, k) for r in rows]); yv = np.array([r["y"] for r in rows])
    return np.linalg.solve(Xm.T @ Xm + 1e-6 * np.eye(Xm.shape[1]), Xm.T @ yv)


def rm(e):
    e = np.array(e); return [round(float(e.mean()), 3), round(float(np.sqrt((e ** 2).mean())), 3), round(float(np.median(np.abs(e))), 3)]


kinds = ("zone", "stack1", "stack", "h1+stack", "zone+stack")
B = {k: fit(Tp, k) for k in kinds}
out["coef_train"] = {k: [round(float(x), 3) for x in v] for k, v in B.items()}
res = []
for d in sorted({r["day"] for r in Fp}) + ["ALL", "ALL_20_3000x"]:
    S = [r for r in Fp if d == "ALL" or r["day"] == d or (d == "ALL_20_3000x" and r["zone"] in ("20-300x", "300-3000x"))]
    row = {"day": d, "n": len(S), "no_rule": rm([r["y"] for r in S]), "cla177_curve": rm([r["y"] - r["curve"] for r in S]),
           "cla177_curve+stack": rm([r["y"] - r["curve"] - 0.058 * r["sx"] for r in S])}
    for k in kinds:
        row["trainfit_" + k] = rm([r["y"] - float(B[k] @ np.array(feats(r, k))) for r in S])
    res.append(row)
out["forward_errors(bias,rmse,medabs)"] = res

# day-FE regression with wave-family cluster SE
def fe(rows, extra, drop_day=None):
    rows = [r for r in rows if r["day"] != drop_day]
    ds = sorted({r["day"] for r in rows})
    Xm = np.array([[1.0 if r["day"] == d else 0.0 for d in ds] + [r["h1"], r["sx"]] + [r[k] for k in extra] for r in rows]); yv = np.array([r["y"] for r in rows])
    b, *_ = np.linalg.lstsq(Xm, yv, rcond=None); e = yv - Xm @ b
    XtXi = np.linalg.pinv(Xm.T @ Xm); meat = np.zeros_like(XtXi)
    cl = collections.defaultdict(list)
    for i, r in enumerate(rows):
        cl[(r["day"], r["fam"])].append(i)
    for idx in cl.values():
        g = Xm[idx].T @ e[idx]; meat += np.outer(g, g)
    G = len(cl); V = XtXi @ meat @ XtXi * (G / (G - 1))
    k0 = len(ds); names = ["h1", "h1*ln(lpg)"] + list(extra)
    return {"n": len(rows), "days": len(ds), "clusters": G, "coef_se": {n: [round(float(b[k0 + i]), 3), round(float(math.sqrt(max(V[k0 + i, k0 + i], 0))), 3)] for i, n in enumerate(names)}}
mz = [r for r in pre if r["zone"] in ("20-300x", "300-3000x")]
out["fe_all"] = fe(mz, [])
out["fe_all_controls"] = fe(mz, ["prot", "pno", "ncaab"])
out["fe_fwd"] = fe([r for r in mz if r["fwd"]], [])
out["fe_fwd_controls"] = fe([r for r in mz if r["fwd"]], ["prot", "pno", "ncaab"])
out["fe_train"] = fe([r for r in mz if not r["fwd"]], [])
out["fe_all_lodo_stack_coef"] = {d: fe(mz, [], d)["coef_se"]["h1*ln(lpg)"] for d in sorted({r["day"] for r in mz})}
out["fe_all_controls_lodo_stack_coef"] = {d: fe(mz, ["prot", "pno", "ncaab"], d)["coef_se"]["h1*ln(lpg)"] for d in sorted({r["day"] for r in mz})}

# robustness: same day-FE regression with the markup measured against the product of leg mids
for r in mz:
    legs = LG[(r["tag"], r["tse"])]
    r["y_ask"] = r["y"]
    r["y_midbasis"] = math.log(r["P"]) - sum(math.log((l["a"] + l["b"]) / 2) for l in legs)
    r["sumw"] = sum(math.log(l["a"] / ((l["a"] + l["b"]) / 2)) for l in legs)
for r in mz:
    r["y"] = r["y_midbasis"]
out["fe_all_midbasis"] = fe(mz, [])
out["fe_all_midbasis_controls"] = fe(mz, ["prot", "pno", "ncaab"])
out["fe_fwd_midbasis"] = fe([r for r in mz if r["fwd"]], [])
for r in mz:
    r["y"] = r["y_ask"]
out["fe_all_ask_with_width_control"] = fe(mz, ["sumw"])
out["date_note"] = "mid basis = ln(P) - sum ln(mid); sumw = sum ln(ask/mid) per ticket"

# Dec 29 family table (all pregame, bid and no-bid)
fam = collections.defaultdict(list)
for r in R:
    if r["day"] == "2026-12-29" and r["phase"] == "pre":
        fam[r["fam"]].append(r)
ft = []
for k, S in sorted(fam.items()):
    cc = collections.Counter()
    for r in S:
        cc.update(r["cls"])
    ft.append({"family": k, "tickets": len(S), "nobid": any(r["nobid"] for r in S), "legs_med": statistics.median(r["n"] for r in S), "lpg": [round(min(r["lpg"] for r in S), 2), round(max(r["lpg"] for r in S), 2)],
               "postx": [round(math.exp(min(r["u"] for r in S))), round(math.exp(max(r["u"] for r in S)))], "mean_y": round(float(np.mean([r["y"] for r in S])), 3),
               "eff_gross": round(float(np.exp(-np.mean([r["y"] for r in S]))), 3), "frozen_curve_mean": round(float(np.mean([r["curve"] for r in S])), 3),
               "ncaab": round(float(np.mean([r["ncaab"] for r in S])), 2), "cls": dict(cc)})
out["dec29_families"] = ft
# one-leg-per-game credit slope: ln(1/P) on u, has-bid pregame lpg<=1.5, posted 20x..3000x
S = [r for r in pre if r["lpg"] <= 1.5 and L20 <= r["u"] < L3000]
if len(S) >= 5:
    uu = np.array([r["u"] for r in S]); lp = np.array([-math.log(r["P"]) for r in S]); k = np.polyfit(uu, lp, 1)
    out["one_per_game_credit"] = {"n": len(S), "days": sorted({r["day"] for r in S}), "slope": round(float(k[0]), 3), "mean_y": round(float(np.mean([r["y"] for r in S])), 3),
                                  "postx_range": [round(math.exp(uu.min())), round(math.exp(uu.max()))]}
S = [r for r in pre if r["lpg"] > 3 and L20 <= r["u"] < L3000]
uu = np.array([r["u"] for r in S]); lp = np.array([-math.log(r["P"]) for r in S]); k = np.polyfit(uu, lp, 1)
out["stacked_credit_lpg_gt3"] = {"n": len(S), "slope": round(float(k[0]), 3), "mean_y": round(float(np.mean([r["y"] for r in S])), 3)}
# sample tickers for the prot_no class (ticker strings only)
seen = []
for (tag, tse), legs in LG.items():
    for l in legs:
        if l["cls"] == "prot_no" and l["day"] >= CUT:
            ser = l["t"].split("-")[0]
            if ser not in [s.split("-")[0] for s in seen]:
                seen.append(l["t"])
out["prot_no_series_examples"] = seen[:12]
out["prot_no_slots_by_day"] = dict(collections.Counter(l["day"] for legs in LG.values() for l in legs if l["cls"] == "prot_no" and l["day"] >= CUT))
json.dump(out, open(os.path.join(D, "s6_results.json"), "w"), indent=1)
for k, v in out.items():
    if isinstance(v, list):
        print(k)
        for x in v:
            print("  ", json.dumps(x))
    else:
        print(k, json.dumps(v))
