"""CLA-443 a6: Brier of the audit haircut (T1: -0.178 under 85c, -0.029 at 85-95c) against the ask,
on placed unique legs (in-sample by construction) and on the tracked universe (CLA-254 legs254, quote under 5c,
Dec 3-25), plus calibration by ask band for NBA YES props on both.
"""
import json, collections, math

R = "/workspace/master-betting/research/claude_architect/reports/"
O = R + "CLA-443_scripts/"
H = {"lt85": -0.178, "85to95": -0.029}


def hc(a):
    return min(0.999, max(0.001, a + (H["lt85"] if a < 0.85 else H["85to95"])))


def brier(rows, f):
    return sum((f(r) - r["y"]) ** 2 for r in rows) / len(rows)


def zdiff(rows, key):
    cl = collections.defaultdict(float)
    for r in rows:
        cl[r[key]] += (hc(r["a"]) - r["y"]) ** 2 - (r["a"] - r["y"]) ** 2
    d = sum(cl.values()) / len(rows)
    se = math.sqrt(sum(v * v for v in cl.values())) / len(rows)
    return round(d, 5), round(d / se, 2) if se else None


L = [json.loads(l) for l in open(O + "legs443.jsonl")]
g = collections.defaultdict(list)
for r in L:
    if r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and r["x"] and r["a"] is not None:
        g[r["tk"] + "|" + r["sd"]].append(r)
P = []
for v in g.values():
    u = dict(v[0]); u["a"] = sum(x["a"] for x in v) / len(v); u["k"] = u.get("gid") or u["game"]
    P.append(u)
Pt = [u for u in P if "TR_DEP_HI" in u["flags"] and u["a"] < 0.96]
U = []
for l in open(R + "CLA-254_scripts/legs254.jsonl"):
    r = json.loads(l)
    if not r.get("mt") or r.get("ask") is None or r.get("bid") is None or r["ask"] - r["bid"] >= 0.05 or r["side"] != "yes":
        continue
    U.append(dict(a=r["ask"], y=r["hit"], k=r["gid"], d=r["d"], trdep=r["x"]["trp"] >= 0.05, mid=(r["ask"] + r["bid"]) / 2))
Ut = [u for u in U if u["trdep"] and u["a"] < 0.96]
RES = dict(
    placed_t1=dict(n=len(Pt), brier_ask=round(brier(Pt, lambda r: r["a"]), 5), brier_haircut=round(brier(Pt, lambda r: hc(r["a"])), 5), d_z=zdiff(Pt, "k"), note="in-sample"),
    universe_t1=dict(n=len(Ut), brier_ask=round(brier(Ut, lambda r: r["a"]), 5), brier_mid=round(brier(Ut, lambda r: r["mid"]), 5), brier_haircut=round(brier(Ut, lambda r: hc(r["a"])), 5), d_z=zdiff(Ut, "k")),
)
def band(a):
    return "96+" if a >= 0.96 else ("90-95" if a >= 0.90 else ("85-89" if a >= 0.85 else ("80-84" if a >= 0.80 else "<80")))
cal = []
for nm, rows in (("placed", P), ("universe", U)):
    for b in ("<80", "80-84", "85-89", "90-95", "96+"):
        s = [r for r in rows if band(r["a"]) == b]
        if s:
            cal.append(dict(src=nm, band=b, n=len(s), hit=round(100 * sum(r["y"] for r in s) / len(s), 1), ask=round(100 * sum(r["a"] for r in s) / len(s), 1),
                            brier_ask=round(brier(s, lambda r: r["a"]), 4)))
RES["calibration"] = cal
json.dump(RES, open(O + "res_a6.json", "w"), indent=1)
print(json.dumps(RES, indent=0))
