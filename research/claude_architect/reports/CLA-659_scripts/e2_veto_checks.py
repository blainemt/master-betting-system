#!/usr/bin/env python3
"""CLA-659 E2: robustness of the as-of book veto (open-inverted book p <= ask - 3 pp)
and a consistent open->close book move measure. Reads e1_legs_asof.jsonl (from
asof_book_inversion.py) and CLA-285 book rows (close main lines). Research only."""
import json, math, os, collections, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asof_book_inversion import solve_mu, p_ge, our_side, sig, logit, BOOK

R = os.path.dirname(os.path.abspath(__file__))
rows = [json.loads(l) for l in open(os.path.join(R, "e1_legs_asof.jsonl"))]
fit = json.load(open(os.path.join(R, "e1_results.json")))
RFIT = {f: v["r"] for f, v in fit["dispersion_fit"].items()}
SH = fit["logit_shift_train"]


def game(t):
    return t.split("-")[1]


def uniq(z):
    seen = {}
    for x in z:
        seen.setdefault((x["t"], x["sd"]), x)
    return list(seen.values())


def diff_hit(a, b):
    """hit(a) - hit(b) with game-clustered SE (cluster bootstrap-free delta method)."""
    def agg(z):
        g = collections.defaultdict(lambda: [0, 0, 0.0])
        for x in z:
            q = g[game(x["t"])]
            q[0] += 1; q[1] += x["y"]; q[2] += x["a"]
        return g
    out = {}
    for name, z in (("a", a), ("b", b)):
        n = len(z)
        if n == 0:
            out[name] = None
            continue
        h = sum(x["y"] for x in z) / n
        ask = sum(x["a"] for x in z) / n
        g = agg(z)
        G = len(g)
        s = sum((v[1] - v[0] * h) ** 2 for v in g.values())
        se = math.sqrt(G / max(G - 1, 1) * s) / n
        r = sum(((v[1] - v[2]) - v[0] * (h - ask)) ** 2 for v in g.values())
        se_r = math.sqrt(G / max(G - 1, 1) * r) / n
        out[name] = {"n": n, "games": G, "hit": round(h, 4), "ask": round(ask, 4),
                     "hit_minus_ask": round(h - ask, 4), "se_vs_ask": round(se_r, 4), "se": round(se, 4)}
    if out["a"] and out["b"]:
        d = out["a"]["hit"] - out["b"]["hit"]
        se = math.sqrt(out["a"]["se"] ** 2 + out["b"]["se"] ** 2)
        out["diff"] = round(d, 4); out["diff_se"] = round(se, 4); out["z"] = round(d / se, 2) if se else None
    return out


res = {}
veto = lambda x: x["pinv"] <= x["a"] - 0.03

prot = uniq([x for x in rows if x["cls"] == "prot_yes" and x["src"] in ("plc", "p26") and x["a"] >= 0.90])
res["prot_veto_pooled"] = diff_hit([x for x in prot if veto(x)], [x for x in prot if not veto(x)])
res["prot_veto_by_date"] = {}
for d in sorted({x["d"] for x in prot}):
    z = [x for x in prot if x["d"] == d]
    v = [x for x in z if veto(x)]; k = [x for x in z if not veto(x)]
    res["prot_veto_by_date"][d] = {"veto": [len(v), sum(x["y"] for x in v)], "keep": [len(k), sum(x["y"] for x in k)]}
res["prot_veto_by_family"] = {}
for f in sorted({x["fam"] for x in prot}):
    z = [x for x in prot if x["fam"] == f]
    v = [x for x in z if veto(x)]; k = [x for x in z if not veto(x)]
    res["prot_veto_by_family"][f] = {"veto": [len(v), sum(x["y"] for x in v)], "keep": [len(k), sum(x["y"] for x in k)]}
for lo, hi in ((0.90, 0.93), (0.93, 0.96), (0.96, 1.01)):
    z = [x for x in prot if lo <= x["a"] < hi]
    res["prot_veto_band_%d_%d" % (lo * 100, hi * 100)] = diff_hit([x for x in z if veto(x)], [x for x in z if not veto(x)])

# threshold sensitivity (logged; only -3 pp is the pre-stated CLA-285 bucket)
res["prot_threshold_sensitivity"] = {}
for th in (0.0, 0.01, 0.02, 0.03, 0.05, 0.08):
    v = [x for x in prot if x["pinv"] <= x["a"] - th]
    k = [x for x in prot if x["pinv"] > x["a"] - th]
    res["prot_threshold_sensitivity"][str(th)] = {"veto_n": len(v), "veto_hit": round(sum(x["y"] for x in v) / max(len(v), 1), 4),
                                                  "keep_n": len(k), "keep_hit": round(sum(x["y"] for x in k) / max(len(k), 1), 4)}

# same veto on tracked tight legs (not placed), Dec 21-26 only (out of fit window)
trk = [x for x in rows if x["src"] in ("trk", "d26") and x.get("b") is not None and x["a"] - x["b"] <= 0.0501
       and x["d"] > "2026-12-20" and x["a"] >= 0.90]
for cls in ("std_yes", "no_ceiling"):
    z = [x for x in trk if x["cls"] == cls]
    res["tracked90_%s_veto" % cls] = diff_hit([x for x in z if veto(x)], [x for x in z if not veto(x)])
    v = [x for x in z if veto(x)]
    if v:
        res["tracked90_%s_veto"%cls]["veto_mid"] = round(sum(x["mid"] for x in v) / len(v), 4)

# confound check: distance of the rung from the open main line in SD units
for x in prot:
    r = RFIT[x["fam"]]; mu = x["mu"]; sd = math.sqrt(mu + mu * mu / r)
    x["zdist"] = (mu - (x["n"] - 0.5)) / sd
for lo, hi in ((-9, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 9)):
    z = [x for x in prot if lo <= x["zdist"] < hi]
    res["prot_zdist_%s_%s" % (lo, hi)] = diff_hit([x for x in z if veto(x)], [x for x in z if not veto(x)])

# consistent open->close move: invert the CLOSE main (two-way) line the same way
close = collections.defaultdict(list)
for line in open(BOOK):
    r = json.loads(line)
    if r["kind"] != "close" or r.get("pw2") is None or (r.get("nb2") or 0) < 1:
        continue
    for k in {r["k1"], r["k2"]}:
        close[r["d"] + "|" + k + "|" + r["fam"]].append((r["n"], r["pw2"], r["nb2"]))


def key(x):
    code = "".join(ch for ch in x["t"].split("-")[2] if not ch.isdigit()).lower()
    for k in (code[2:], code[3:], code[4:]):
        if (x["d"] + "|" + k + "|" + x["fam"]) in close:
            return x["d"] + "|" + k + "|" + x["fam"]
    return None


mv = []
for x in prot:
    k = key(x)
    if not k:
        continue
    n0, p0, nb = min(close[k], key=lambda z: (abs(z[1] - 0.5), -z[2]))
    r = RFIT[x["fam"]]
    mu_c = solve_mu(n0, min(max(p0, 0.02), 0.98), r)
    pc = sig(logit(our_side(p_ge(x["n"], mu_c, r), x["sd"])) + SH[x["sd"]])
    x["pinv_close"] = pc
    x["move"] = pc - x["pinv"]
    mv.append(x)
res["prot_with_close_main"] = len(mv)
res["prot_move_toward_ge2"] = diff_hit([x for x in mv if x["move"] >= 0.02], [x for x in mv if x["move"] < 0.02])
res["prot_move_away_le_m2"] = diff_hit([x for x in mv if x["move"] <= -0.02], [x for x in mv if x["move"] > -0.02])
res["prot_veto_close_main"] = diff_hit([x for x in mv if x["pinv_close"] <= x["a"] - 0.03],
                                       [x for x in mv if x["pinv_close"] > x["a"] - 0.03])
# does the open veto survive inside legs where the book did NOT move against us later?
st = [x for x in mv if x["move"] > -0.02]
res["prot_open_veto_given_no_later_move_against"] = diff_hit([x for x in st if veto(x)], [x for x in st if not veto(x)])

json.dump(res, open(os.path.join(R, "e2_results.json"), "w"), indent=1)
with open(os.path.join(R, "e2_prot_legs.jsonl"), "w") as fo:
    for x in prot:
        fo.write(json.dumps(x) + "\n")
print(json.dumps(res, indent=1))
