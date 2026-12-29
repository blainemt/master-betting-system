"""CLA-079 fit3.py : rung attainment lookup, legs-per-game variant of the curve, pair-implied
elasticity, RFQs that drew no quote, and band-by-posted lookup grid.

Usage: python3 -I fit3.py <repo_root>
"""
import json
import math
import os
import sys
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = sys.argv[1] if len(sys.argv) > 1 else "/workspace/master-betting"
sys.argv = [sys.argv[0], "none"]
sys.path.insert(0, HERE)
import fit as F  # noqa: E402

D, rows = F.D, F.rows
med, q, ols = F.med, F.q, F.ols
KS = [20, 300, 3000]


def hinges(u):
    return [max(0.0, u - math.log(k)) for k in KS]


print("== 1. rung attainment by posted bucket (all usable obs; all-in multiple of the best quote or fill)")
print("posted bucket | n | days | med all-in | p10 | p90 | share >=100x | >=250x | >=500x | >=1000x")
edges = [1, 20, 50, 100, 150, 200, 300, 400, 600, 800, 1200, 1600, 2400, 3200, 4800, 6400, 1e12]
for lo, hi in zip(edges[:-1], edges[1:]):
    L = [(r, d) for r, d in zip(rows, D) if lo <= 1 / r["A"] < hi]
    if not L:
        continue
    am = [F.allin_mult(r["P"]) for r, _ in L]
    print("%6.0f-%-6s | %3d | %2d | %7.1f | %7.1f | %7.1f | %.2f | %.2f | %.2f | %.2f" % (
        lo, ("%.0f" % hi) if hi < 1e11 else "up", len(L), len(set(d["day"] for _, d in L)), med(am), q(am, .1), q(am, .9),
        sum(1 for a in am if a >= 100) / len(am), sum(1 for a in am if a >= 250) / len(am), sum(1 for a in am if a >= 500) / len(am), sum(1 for a in am if a >= 1000) / len(am)))
print("same, era C (Dec 16-26) only")
for lo, hi in zip(edges[:-1], edges[1:]):
    L = [(r, d) for r, d in zip(rows, D) if lo <= 1 / r["A"] < hi and d["day"] >= "2026-12-16"]
    if not L:
        continue
    am = [F.allin_mult(r["P"]) for r, _ in L]
    print("%6.0f-%-6s | %3d | %2d | %7.1f | %7.1f | %7.1f | %.2f | %.2f | %.2f | %.2f" % (
        lo, ("%.0f" % hi) if hi < 1e11 else "up", len(L), len(set(d["day"] for _, d in L)), med(am), q(am, .1), q(am, .9),
        sum(1 for a in am if a >= 100) / len(am), sum(1 for a in am if a >= 250) / len(am), sum(1 for a in am if a >= 500) / len(am), sum(1 for a in am if a >= 1000) / len(am)))

print("\n== 2. curve with legs-per-game term (applies above 25x posted)")


def x2(d):
    return hinges(d["u"]) + [(1.0 if d["u"] >= math.log(25) else 0.0) * math.log(max(1.0, d["n"] / max(1, d["ng"])))]


for label, DD in (("all", D), ("fills only", [d for d in D if d["src"] == "fill"]), ("era C", [d for d in D if d["day"] >= "2026-12-16"]), ("excl Nov 29", [d for d in D if d["day"] != "2026-11-29"])):
    beta = ols([x2(d) for d in DD], [d["v"] - d["u"] for d in DD], 1e-4)
    days = sorted(set(d["day"] for d in DD))
    jk = [ols([x2(d) for d in DD if d["day"] != td], [d["v"] - d["u"] for d in DD if d["day"] != td], 1e-4) for td in days]
    g = len(jk)
    ses = []
    for j in range(4):
        m = sum(b[j] for b in jk) / g
        ses.append(math.sqrt((g - 1) / g * sum((b[j] - m) ** 2 for b in jk)))
    E = [d["v"] - d["u"] - sum(b * x for b, x in zip(beta, x2(d))) for d in DD]
    print("%12s n=%d  c20 %+.4f(%.4f) c300 %+.4f(%.4f) c3000 %+.4f(%.4f) g_lpg %+.4f(%.4f) resid SD %.3f" % (label, len(DD), beta[0], ses[0], beta[1], ses[1], beta[2], ses[2], beta[3], ses[3], math.sqrt(sum(e * e for e in E) / len(E))))
print("legs per game distribution above 25x posted: p10/p50/p90 = %.1f / %.1f / %.1f" % tuple(q([d["n"] / max(1, d["ng"]) for d in D if d["u"] >= math.log(25)], p) for p in (.1, .5, .9)))
print("keep by legs-per-game class within posted class: class | lpg<=3 | 3-6 | >6  (n, median keep)")
for pc, lo, hi in (("25-300x", 25, 300), ("300-3000x", 300, 3000), ("3000x+", 3000, 1e18)):
    out = []
    for a, b in ((0, 3), (3, 6), (6, 999)):
        L = [math.exp(d["v"] - d["u"]) for d in D if lo <= math.exp(d["u"]) < hi and a < d["n"] / max(1, d["ng"]) <= b]
        out.append("n=%d med=%.3f" % (len(L), med(L)) if L else "n=0")
    print("  %10s | %s" % (pc, " | ".join(out)))

print("\n== 3. implied elasticity from nested pairs: e = ln(realized lift) / ln(theoretical lift)")
d = json.load(open(os.path.join(BASE, "research/market_scout/combo_multiplier_mechanics_2026-12-26.json")))
P = [p for p in d["pairs_detail"] if not p.get("dup_of_quote") and p.get("theo_lift", 1) > 1.005 and p.get("real_lift", 0) > 0]


def core(t):
    return any(t.startswith(k) for k in ("KXNBA", "KXNFL", "KXNHL", "KXNCAAMB", "KXNCAAF", "KXMLB"))


P = [p for p in P if all(core(t) for t in p["added"])]
for p in P:
    p["e"] = math.log(p["real_lift"]) / math.log(p["theo_lift"])
    bp = p["base_posted"]
    p["seg"] = "<20x" if bp < 20 else ("20-300x" if bp < 300 else ("300-3000x" if bp < 3000 else "3000x+"))
print("pairs", len(P))
print("base segment | n | sessions | median e | p25 | p75 | curve slope")
for seg, sl in (("<20x", 1.00), ("20-300x", 0.85), ("300-3000x", 0.57), ("3000x+", 0.16)):
    L = [p["e"] for p in P if p["seg"] == seg]
    if L:
        print("  %10s | %3d | %2d | %.2f | %.2f | %.2f | %.2f" % (seg, len(L), len(set(p["session"] for p in P if p["seg"] == seg)), med(L), q(L, .25), q(L, .75), sl))
print("by min added ask within segment: seg | band | n | median e")
for seg in ("<20x", "20-300x", "300-3000x", "3000x+"):
    for name, lo, hi in (("<80c", 0, 0.80), ("80-90c", 0.80, 0.90), ("90-98c", 0.90, 0.985)):
        L = [p["e"] for p in P if p["seg"] == seg and p.get("added_asks") and all(a is not None for a in p["added_asks"]) and lo <= min(p["added_asks"]) and max(p["added_asks"]) < hi]
        if L:
            print("  %10s | %6s | %3d | %.2f" % (seg, name, len(L), med(L)))
print("by relation within segment: seg | relation | n | median e")
by = collections.defaultdict(list)
for p in P:
    by[(p["seg"], p["relation"])].append(p["e"])
for k, v in sorted(by.items()):
    print("  %10s | %s | %d | %.2f" % (k[0], k[1], len(v), med(v)))

print("\n== 4. RFQs that drew no quote (requote log)")
L = [json.loads(l) for l in open(os.path.join(BASE, "research/bankroll_scaling/safe_leg_requote_log.jsonl")) if l.strip()]
var = {r["rfq"]: r for r in L if r.get("event") == "rfq_variant" and r.get("rfq")}
quoted = set(r.get("rfq") for r in L if r.get("best_yes") is not None)
filled = set(r.get("rfq") for r in L if r.get("event") in ("accept_fill", "accept_fill_reconstructed"))
noq = [r for k, r in var.items() if k not in quoted and k not in filled]
print("rfq_variant rows: %d, with a later quote or fill row: %d, without: %d" % (len(var), len(var) - len(noq), len(noq)))
print("  (a missing quote row is not proof of zero quotes: the logger wrote quote rows only for chosen or collected variants)")
by = collections.Counter()
for r in noq:
    pm = r.get("posted_mult") or 0
    by["<25x" if pm < 25 else ("25-300x" if pm < 300 else ("300-3000x" if pm < 3000 else "3000x+"))] += 1
print("  without-quote rows by posted:", dict(by))
allv = collections.Counter()
for r in var.values():
    pm = r.get("posted_mult") or 0
    allv["<25x" if pm < 25 else ("25-300x" if pm < 300 else ("300-3000x" if pm < 3000 else "3000x+"))] += 1
print("  all variant rows by posted:", dict(allv))
sk = [r for r in L if r.get("event") == "skip"]
print("skip events:", len(sk))
why = collections.Counter()
for r in sk:
    for b in (json.loads(r["best"]) if isinstance(r.get("best"), str) else (r.get("best") or [])):
        for w in (b.get("why") or []):
            why[w.split(" ")[0] + " " + (w.split(" ")[1] if len(w.split(" ")) > 1 else "")] += 1
    if r.get("reason"):
        why["reason: " + str(r["reason"])[:50]] += 1
print("  skip reasons (top):", why.most_common(8))
nq1 = [r for r in rows if r.get("nq") is not None]
print("obs with a quote count: %d; min %d; share with <=2 quotes by posted: " % (len(nq1), min(r["nq"] for r in nq1)) + ", ".join(
    "%s %.2f (n=%d)" % (nm, sum(1 for r in nq1 if lo <= 1 / r["A"] < hi and r["nq"] <= 2) / max(1, sum(1 for r in nq1 if lo <= 1 / r["A"] < hi)), sum(1 for r in nq1 if lo <= 1 / r["A"] < hi))
    for nm, lo, hi in (("<25x", 0, 25), ("25-300x", 25, 300), ("300-3000x", 300, 3000), ("3000x+", 3000, 1e18))))

print("\n== 5. GB-145 short tickets: best price / product of asks by added-leg band (independent additions, best maker 3bfc7aa4)")
G = [r for r in F.OBS if r["src"] == "gb145" and r.get("makers") and "3bfc7aa4" in r["makers"] and r.get("all_core")]
print("n", len(G))
by = collections.defaultdict(list)
for r in G:
    by["max_per_game=%d" % r["max_per_game"]].append(r["makers"]["3bfc7aa4"] / r["A"])
for k, v in sorted(by.items()):
    print("  %s n=%d median price/product %.4f min %.4f max %.4f" % (k, len(v), med(v), min(v), max(v)))
