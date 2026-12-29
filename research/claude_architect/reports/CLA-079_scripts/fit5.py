"""CLA-079 fit5.py : side composition (YES vs NO) and same-game stacking as drivers of the quote.

POST-HOC: this screen was added after inspecting the Dec 10-12 all-NO tickets that filled near
the full posted multiple. Treat every number here as exploratory.

Usage: python3 -I fit5.py
"""
import math
import os
import sys
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], "none"]
sys.path.insert(0, HERE)
import fit as F  # noqa: E402

D, rows = F.D, F.rows
med, q, ols = F.med, F.q, F.ols
KS = [20, 300, 3000]


def hinges(u):
    return [max(0.0, u - math.log(k)) for k in KS]


def above(d):
    return 1.0 if d["u"] >= math.log(25) else 0.0


def sh(d, k):
    return d[k] / d["u"] if d["u"] > 0 else 0.0


print("keep by YES share of ln(posted) within posted class: class | all-NO (0) | 0-0.5 | 0.5-<1 | all-YES (1)   [n, median keep, median legs/game]")
for pc, lo, hi in (("<25x", 0, 25), ("25-100x", 25, 100), ("100-300x", 100, 300), ("300-1000x", 300, 1000), ("1000-3000x", 1000, 3000), ("3000x+", 3000, 1e18)):
    out = []
    for nm, a, b in (("NO", -1, 0.001), ("mostly NO", 0.001, 0.5), ("mostly YES", 0.5, 0.999), ("YES", 0.999, 2)):
        L = [d for d in D if lo <= math.exp(d["u"]) < hi and a < sh(d, "yes") <= b]
        out.append("n=%d med=%.3f lpg=%.1f" % (len(L), med([math.exp(d["v"] - d["u"]) for d in L]), med([d["n"] / max(1, d["ng"]) for d in L])) if L else "n=0")
    print("  %10s | %s" % (pc, " | ".join(out)))
print("\nsame, by day cluster count: all-NO tickets above 100x posted come from days:", sorted(collections.Counter(d["day"] for d in D if math.exp(d["u"]) >= 100 and sh(d, "yes") <= 0.001).items()))
print("all-YES tickets above 100x posted come from days:", sorted(collections.Counter(d["day"] for d in D if math.exp(d["u"]) >= 100 and sh(d, "yes") >= 0.999).items()))


def wf(make_x):
    days = sorted(set(d["day"] for d in D))
    out = []
    for td in days:
        tr = [d for d in D if d["day"] < td]
        te = [d for d in D if d["day"] == td]
        if len(tr) < 60 or len(set(d["day"] for d in tr)) < 4:
            continue
        beta = ols([make_x(d) for d in tr], [d["v"] - d["u"] for d in tr], 1e-4)
        for d in te:
            out.append((d, d["u"] + sum(b * x for b, x in zip(beta, make_x(d)))))
    return out


def score(out):
    E = [d["v"] - p for d, p in out]
    A = [abs(e) for e in E]
    return len(E), sum(A) / len(A), med(A), sum(E) / len(E), sum(1 for a in A if a <= math.log(1.25)) / len(A)


def jk(make_x, k):
    days = sorted(set(d["day"] for d in D))
    beta = ols([make_x(d) for d in D], [d["v"] - d["u"] for d in D], 1e-4)
    B = [ols([make_x(d) for d in D if d["day"] != td], [d["v"] - d["u"] for d in D if d["day"] != td], 1e-4) for td in days]
    g = len(B)
    out = []
    for j in range(3, 3 + k):
        m = sum(b[j] for b in B) / g
        out.append("%+.3f(%.3f)" % (beta[j], math.sqrt((g - 1) / g * sum((b[j] - m) ** 2 for b in B))))
    E = [d["v"] - d["u"] - sum(b * x for b, x in zip(beta, make_x(d))) for d in D]
    return out, math.sqrt(sum(e * e for e in E) / len(E)), beta


print("\nwalk-forward feature screen on hinges [20,300,3000]; features apply above 25x posted")
print("features | n | MAE | med|e| | bias | within25% | coefficients (jackknife SE) | in-sample resid SD")
cands = collections.OrderedDict()
cands["none"] = lambda d: []
cands["YES share"] = lambda d: [above(d) * sh(d, "yes")]
cands["YES ln-posted (slope on YES part)"] = lambda d: [above(d) * d["yes"]]
cands["stacked share (legs sharing a game)"] = lambda d: [above(d) * sh(d, "stack")]
cands["stacked-YES share"] = lambda d: [above(d) * sh(d, "stack_yes")]
cands["stacked-YES ln-posted"] = lambda d: [above(d) * d["stack_yes"]]
cands["ln(legs/game)"] = lambda d: [above(d) * math.log(max(1.0, d["n"] / max(1, d["ng"])))]
cands["YES share + ln(legs/game)"] = lambda d: [above(d) * sh(d, "yes"), above(d) * math.log(max(1.0, d["n"] / max(1, d["ng"])))]
cands["YES share x ln(legs/game)"] = lambda d: [above(d) * sh(d, "yes") * math.log(max(1.0, d["n"] / max(1, d["ng"])))]
cands["stacked-YES ln-posted + ln(legs/game)"] = lambda d: [above(d) * d["stack_yes"], above(d) * math.log(max(1.0, d["n"] / max(1, d["ng"])))]
for name, fx in cands.items():
    mk = lambda d, fx=fx: hinges(d["u"]) + fx(d)
    k = len(fx(D[0]))
    co, sd, _ = jk(mk, k) if k else ([], jk(mk, 0)[1], None)
    print("%38s | %d | %.3f | %.3f | %+.3f | %.2f | %s | %.3f" % ((name,) + score(wf(mk)) + (" ".join(co), sd)))

print("\nseparate curves for mostly-NO (YES share < 0.5) and mostly-YES tickets, knots [20,300,3000]")
for nm, pred in (("mostly NO", lambda d: sh(d, "yes") < 0.5), ("mostly YES", lambda d: sh(d, "yes") >= 0.5)):
    DD = [d for d in D if pred(d)]
    beta = ols([hinges(d["u"]) for d in DD], [d["v"] - d["u"] for d in DD], 1e-4)
    s1 = 1 + beta[0]
    s2 = s1 + beta[1]
    s3 = s2 + beta[2]
    E = [d["v"] - d["u"] - sum(b * x for b, x in zip(beta, hinges(d["u"]))) for d in DD]
    print("  %10s n=%d days=%d | slopes 20-300x %.3f | 300-3000x %.3f | >3000x %.3f | resid SD %.3f" % (nm, len(DD), len(set(d["day"] for d in DD)), s1, s2, s3, math.sqrt(sum(e * e for e in E) / len(E))))

    def vhat(u, beta=beta):
        return u + sum(b * x for b, x in zip(beta, hinges(u)))
    res = []
    for tgt in (100, 250, 500, 1000):
        vn = math.log(tgt * 1.07)
        a, b = 0.0, 16.0
        for _ in range(80):
            m = 0.5 * (a + b)
            if vhat(m) < vn:
                a = m
            else:
                b = m
        res.append("%dx: %s" % (tgt, ("%.0f" % math.exp(a)) if vhat(16.0) >= vn else "unreachable"))
    print("      posted needed per all-in rung: " + " | ".join(res))
    print("      keep at posted 100/300/1000/3000: " + " / ".join("%.3f" % math.exp(vhat(math.log(p)) - math.log(p)) for p in (100, 300, 1000, 3000)))

print("\nall-NO or mostly-NO long tickets (posted >= 300x): posted | keep | legs | games | day | src | tag")
for r, d in sorted(zip(rows, D), key=lambda x: x[1]["u"]):
    if math.exp(d["u"]) >= 300 and sh(d, "yes") < 0.5:
        print("  %7.0f | %.3f | %3d | %2d | yes-share %.2f | %s | %s | %s" % (math.exp(d["u"]), math.exp(d["v"] - d["u"]), d["n"], d["ng"], sh(d, "yes"), d["day"], d["src"], (r.get("tag") or "")[:26]))
