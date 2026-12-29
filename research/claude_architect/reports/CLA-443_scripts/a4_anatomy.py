"""CLA-443 a4: anatomy of placed NBA YES misses on transition-dependent scorers (minutes loss: blowout or
early exit?), pre-bet spread proxy, value ratio (hit/ask) by cell as multiplier efficiency, and the Dabble
16-leg check on CLA-254 dabble254 rows.
"""
import json, math, collections

R = "/workspace/master-betting/research/claude_architect/reports/"
O = R + "CLA-443_scripts/"
L = [json.loads(l) for l in open(O + "legs443.jsonl")]
RES = {}

SP = {}
for l in open(R + "CLA-424_scripts/legs424c.jsonl"):
    r = json.loads(l)
    SP[r["ticket"] + "|" + r["tk"] + "|" + r["sd"]] = r
MARGIN = {}
for l in open(R + "CLA-254_scripts/stage_b_asof.jsonl"):
    b = json.loads(l)
    if b["sport"] == "nba" and b.get("act"):
        MARGIN[(b["g"], b["ab"])] = b["act"]["sc"] - b["act"]["osc"]
KAL2ESPN = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}


def cell(rows):
    rows = [r for r in rows if r.get("a") is not None]
    n = len(rows)
    if not n:
        return dict(n=0)
    h = sum(r["y"] for r in rows); sa = sum(r["a"] for r in rows)
    cl = collections.defaultdict(float)
    for r in rows:
        cl[r.get("gid") or r.get("game")] += r["y"] - r["a"]
    v = sum(x * x for x in cl.values())
    return dict(n=n, hit=round(100 * h / n, 1), ask=round(100 * sa / n, 1), pp=round(100 * (h - sa) / n, 1),
                value_ratio=round(h / sa, 3), z=round((h - sa) / math.sqrt(v), 2) if v > 0 else None, g=len(cl))


g = collections.defaultdict(list)
for r in L:
    if r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and r["x"] and r["a"] is not None:
        g[r["tk"] + "|" + r["sd"]].append(r)
YES = []
for v in g.values():
    u = dict(v[0]); u["a"] = sum(x["a"] for x in v) / len(v); u["copies"] = len(v)
    s = SP.get(v[0]["ticket"] + "|" + v[0]["tk"] + "|" + v[0]["sd"], {})
    u["sp"] = s.get("sp"); u["min"] = s.get("min"); u["min20"] = s.get("min20"); u["bsrc"] = s.get("src")
    u["margin"] = MARGIN.get((u.get("gid"), u.get("team")))
    u["trdep"] = "TR_DEP_HI" in u["flags"]
    YES.append(u)

# minutes-loss legs: blowout (|margin| >= 20) vs not
ml = [u for u in YES if u["bsrc"] == "same_game" and u["min"] is not None and u["min20"] and u["min"] < 0.75 * u["min20"]]
RES["minutes_loss_anatomy"] = {str(t): dict(n=len([u for u in ml if u["trdep"] == t]),
                                            blowout=sum(1 for u in ml if u["trdep"] == t and u["margin"] is not None and abs(u["margin"]) >= 20),
                                            margin_known=sum(1 for u in ml if u["trdep"] == t and u["margin"] is not None),
                                            misses=sum(1 for u in ml if u["trdep"] == t and u["y"] == 0),
                                            rows=[(u["player"], u["d"], u["mk"], u["thr"], u["min20"], u["min"], u["margin"], u["sp"], u["y"]) for u in ml if u["trdep"] == t])
                               for t in (True, False)}
# blowout realised rate among all same-game YES legs
sg = [u for u in YES if u["margin"] is not None]
RES["blowout_rate"] = {str(t): dict(n=len([u for u in sg if u["trdep"] == t]),
                                    blowout_pct=round(100 * sum(1 for u in sg if u["trdep"] == t and abs(u["margin"]) >= 20) / max(1, len([u for u in sg if u["trdep"] == t])), 1))
                       for t in (True, False)}
# pre-bet spread proxy
def spt(s):
    return None if s is None else ("|sp|<6" if abs(s) < 6 else ("6-10" if abs(s) < 10.5 else "10.5+"))
RES["spread_tiers"] = [dict(sp=k, trdep=t, **cell([u for u in YES if spt(u["sp"]) == k and u["trdep"] == t])) for k in ("|sp|<6", "6-10", "10.5+") for t in (True, False)]
RES["spread_known"] = sum(1 for u in YES if u["sp"] is not None)

# value ratio = hit/ask, by class x band x trdep (multiplier efficiency of each leg type)
def band(a):
    return "96+" if a >= 0.96 else ("90-95" if a >= 0.90 else ("85-89" if a >= 0.85 else "<85"))
RES["value_ratio"] = [dict(cls=c, band=b, trdep=t, **cell([u for u in YES if u["cls"] == c and band(u["a"]) == b and u["trdep"] == t]))
                      for c in ("PROT_FLOOR_YES", "STD_PROP_YES") for b in ("<85", "85-89", "90-95", "96+") for t in (True, False)]

# Dabble (CLA-254 dabble254: graded NBA Dabble legs, features as of the prior slate)
D = [json.loads(l) for l in open(R + "CLA-254_scripts/dabble254.jsonl")]
Dm = [d for d in D if d.get("mt") and d.get("x") and d.get("pf") is not None and d.get("x", {}).get("trp") is not None]
out = []
for side in ("more", "less"):
    for t in (True, False):
        s = [d for d in Dm if d["side"] == side and (d["x"]["trp"] >= 0.05) == t]
        n = len(s)
        if n:
            out.append(dict(side=side, trdep=t, n=n, hit=round(100 * sum(d["y"] for d in s) / n, 1), pf=round(100 * sum(d["pf"] for d in s) / n, 1),
                            in16=sum(1 for d in s if d.get("in16")), brier_pf=round(sum((d["pf"] - d["y"]) ** 2 for d in s) / n, 4)))
RES["dabble"] = dict(rows=len(D), matched=len(Dm), cells=out)

json.dump(RES, open(O + "res_a4.json", "w"), indent=1, default=str)
for k, v in RES.items():
    print(k, json.dumps(v, default=str)[:2500])
