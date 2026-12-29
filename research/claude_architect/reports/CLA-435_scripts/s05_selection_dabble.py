"""CLA-435 s05: (a) why placed legs carry a whistle slope the unplaced tracker does not;
(b) near-miss tickets; (c) Dabble legs by crew z.
"""
import json, math, collections

R = "research/claude_architect/reports/"
S = R + "CLA-435_scripts/"
T3 = 0.4307
exec(open(S + "s04_universe_wf.py").read().split("print(\"tracker legs kept\"")[0])  # reuse loaders -> rows


def b_of(z):
    return "LOW" if z < -T3 else ("HIGH" if z > T3 else "MID")


def cell(rr, key="p"):
    n = len(rr)
    if n == 0:
        return None
    h = sum(r["y"] for r in rr) / n
    pr = sum(r[key] for r in rr) / n
    d = h - pr
    G = collections.defaultdict(float)
    for r in rr:
        G[r["g"]] += r["y"] - r[key] - d
    se = math.sqrt(sum(v * v for v in G.values())) / n
    return {"n": n, "games": len(G), "hit": round(100 * h, 1), "price": round(100 * pr, 1),
            "diff": round(100 * d, 1), "se": round(100 * se, 1)}


def slope(rr, key="p"):
    rr = [r for r in rr if r["z"] is not None and r["s"] != 0]
    n = len(rr)
    if n < 30:
        return None
    xs = [r["s"] * r["z"] for r in rr]
    es = [r["y"] - r[key] for r in rr]
    mx, me = sum(xs) / n, sum(es) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (e - me) for x, e in zip(xs, es)) / sxx
    G = collections.defaultdict(float)
    for r, x, e in zip(rr, xs, es):
        G[r["g"]] += (x - mx) * (e - me - b * (x - mx))
    se = math.sqrt(sum(v * v for v in G.values())) / sxx
    return {"n": n, "games": len(G), "b": round(100 * b, 2), "se": round(100 * se, 2), "t": round(b / se, 2)}


out = {}
nba = [r for r in rows if r["sp"] == "nba" and r["s"] != 0 and r["z"] is not None]
print("== NBA tracker slope by mid band x placed")
for lo, hi in ((0.80, 0.88), (0.88, 0.93), (0.93, 1.0)):
    for pl in (False, True):
        s_ = slope([r for r in nba if lo <= r["p"] < hi and r["placed"] == pl])
        out[f"nba_band_{lo}_{hi}_placed{pl}"] = s_
        print(lo, hi, "placed" if pl else "unplaced", s_)
print("== NBA tracker slope by date x placed (dates with >=40 placed legs)")
pd = collections.Counter(r["d"] for r in nba if r["placed"])
for d, c in sorted(pd.items()):
    if c >= 40:
        a = slope([r for r in nba if r["d"] == d and r["placed"]])
        b = slope([r for r in nba if r["d"] == d and not r["placed"]])
        print(d, "placed", a, "unplaced", b)
        out[f"nba_date_{d}"] = {"placed": a, "unplaced": b}
# same-game placed vs unplaced in a game: is the placed slope a game effect?
print("== games that had placed legs only")
gp = set(r["g"] for r in nba if r["placed"])
print("unplaced legs in games with placed legs", slope([r for r in nba if not r["placed"] and r["g"] in gp]))
print("unplaced legs in games without placed legs", slope([r for r in nba if not r["placed"] and r["g"] not in gp]))
# placed vs unplaced difference test (stacked regression with interaction, game-cluster bootstrap)
import random
random.seed(7)
games = sorted(set(r["g"] for r in nba))
byg = collections.defaultdict(list)
for r in nba:
    byg[r["g"]].append(r)


def diff_of(rr):
    a = slope([r for r in rr if r["placed"]])
    b = slope([r for r in rr if not r["placed"]])
    return (a["b"] - b["b"]) if a and b else None


obs = diff_of(nba)
bs = []
for _ in range(300):
    rr = []
    for g in random.choices(games, k=len(games)):
        rr += byg[g]
    v = diff_of(rr)
    if v is not None:
        bs.append(v)
bs.sort()
print(f"placed-minus-unplaced slope {obs:.2f} pp/z; game bootstrap 95% [{bs[7]:.2f}, {bs[-8]:.2f}] P(<=0) {sum(1 for x in bs if x <= 0)/len(bs):.3f}")
out["placed_minus_unplaced"] = {"obs": obs, "ci95": [bs[7], bs[-8]], "p_le0": sum(1 for x in bs if x <= 0) / len(bs)}

# ---- (b) near-miss tickets -------------------------------------------------------------------
L0 = [json.loads(l) for l in open(S + "legs435.jsonl")]
DIR = {"PROT_FLOOR_YES": 1, "STD_PROP_YES": 1, "TOTAL_FLOOR_YES": 1, "PROP_CEILING_NO": -1, "TAIL_TOTAL_NO": -1}
TK = collections.defaultdict(list)
for r in L0:
    TK[r["ticket"]].append(r)
nm = collections.Counter()
detail = []
for t, legs in TK.items():
    m = [l for l in legs if l["y"] == 0]
    if 1 <= len(m) <= 2:
        adv = [l for l in m if l["z"] is not None and DIR.get(l["cls"], 0) * l["z"] < -T3]
        nm[(len(m), len(adv))] += 1
        detail.append({"ticket": t, "d": legs[0]["d"], "tag": legs[0]["tag"], "legs": len(legs), "misses": len(m),
                       "stake": legs[0]["stake"], "contracts": legs[0]["contracts"],
                       "miss_legs": [{"tk": l["tk"], "sd": l["sd"], "cls": l["cls"], "a": l["a"],
                                      "z": None if l["z"] is None else round(l["z"], 2)} for l in m]})
print("\n== near-miss tickets (1-2 misses): (misses, whistle-adverse misses) ->", dict(nm))
for d in detail:
    print(d["ticket"], d["d"], d["tag"], d["legs"], "legs", d["misses"], "miss", "contracts", round(d["contracts"] or 0, 1),
          [(x["tk"], x["cls"], x["a"], x["z"]) for x in d["miss_legs"]])
out["near_miss"] = {"counts": {f"{k[0]}miss_{k[1]}adv": v for k, v in nm.items()}, "tickets": detail}

# ---- (c) Dabble --------------------------------------------------------------------------------
D = [json.loads(l) for l in open(S + "dabble435.jsonl")]
dn = [json.loads(l) for l in open(R + "CLA-341_scripts/dabble_nhl_crew.jsonl")]
drows = []
for r in D:
    if r["lg"] == "nba" and r["z"] is not None and r["hit"] in (0, 1) and r["pf"] is not None:
        drows.append({"lg": "nba", "z": r["z"], "s": 1 if r["side"] == "more" else -1, "y": r["hit"], "p": r["pf"],
                      "g": str(r["ev"]), "d": r["date"], "stat": r["stat"], "slip": r["slip"]})
for r in dn:
    if r.get("z") is not None and r.get("hit") in (0, 1) and r.get("pf") is not None and r["date"] < "2026-12-27":
        drows.append({"lg": "nhl", "z": r["z"], "s": 1 if r["side"] == "more" else -1, "y": r["hit"], "p": r["pf"],
                      "g": str(r["ev"]), "d": r["date"], "stat": r["stat"], "slip": None})
print("\n== Dabble legs with crew z", collections.Counter(r["lg"] for r in drows))
for lg in ("nba", "nhl"):
    for side in (1, -1):
        for b in ("LOW", "MID", "HIGH"):
            rr = [r for r in drows if r["lg"] == lg and r["s"] == side and b_of(r["z"]) == b]
            c = cell(rr)
            if c:
                out[f"dabble_{lg}_{'more' if side == 1 else 'less'}_{b}"] = c
                print(lg, "more" if side == 1 else "less", b, c)
    s_ = slope([r for r in drows if r["lg"] == lg])
    out[f"dabble_{lg}_signed_slope"] = s_
    print(lg, "signed slope", s_)
print("Dabble date range", min(r["d"] for r in drows), max(r["d"] for r in drows))
json.dump(out, open(S + "out_s05.json", "w"), indent=1)
