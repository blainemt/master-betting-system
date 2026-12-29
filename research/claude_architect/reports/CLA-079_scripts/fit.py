"""CLA-079 fit.py : descriptive tables, curve fits and chronological walk-forward on obs.jsonl.

Usage: python3 -I fit.py <section>
Sections: desc | qvf | wf | coef | lookup | makers | knee
Pure standard library. Reads only obs.jsonl / ladder.jsonl beside this script.
"""
import json
import math
import os
import sys
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
SEC = sys.argv[1] if len(sys.argv) > 1 else "desc"
OBS = [json.loads(l) for l in open(os.path.join(HERE, "obs.jsonl")) if l.strip()]
BANDS = ["lt80", "b80_85", "b85_90", "b90_95", "b95_98", "gt98"]
FEE = 0.07


def allin_mult(P):
    return 1.0 / (P * (1 + FEE * (1 - P)))


def med(xs):
    xs = sorted(xs)
    n = len(xs)
    if n == 0:
        return float("nan")
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def q(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = p * (len(xs) - 1)
    lo = int(math.floor(i))
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def solve(A, b, ridge=1e-6):
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        M[i][i] += ridge
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        if abs(M[c][c]) < 1e-12:
            continue
        d = M[c][c]
        M[c] = [x / d for x in M[c]]
        for r in range(n):
            if r != c and M[r][c] != 0:
                f = M[r][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [M[i][n] for i in range(n)]


def ols(X, y, ridge=1e-6):
    k = len(X[0])
    XtX = [[sum(r[i] * r[j] for r in X) for j in range(k)] for i in range(k)]
    Xty = [sum(r[i] * yy for r, yy in zip(X, y)) for i in range(k)]
    return solve(XtX, Xty, ridge)


def usable(r, need_legs=True, core=True):
    if r.get("A") is None or not r.get("P"):
        return False
    if need_legs and r.get("A_basis") != "legs":
        return False
    if core and not r.get("all_core"):
        return False
    if r["A"] <= 0 or r["A"] > 1.0000001:
        return False
    return True


def feats(r):
    u = -math.log(r["A"])
    v = -math.log(r["P"])
    bl = r.get("band_ln") or {}
    sl = r.get("sport_ln") or {}
    d = {"u": u, "v": v, "n": r.get("n") or 0, "ng": r.get("n_games") or 0,
         "prot": r.get("prot_ln") or 0.0, "fill": 1.0 if r["src"] == "fill" else 0.0,
         "ig": 1.0 if r.get("in_game") else 0.0, "day": r.get("day") or "", "src": r["src"],
         "yes": r.get("yes_ln") or 0.0, "stack": r.get("stack_ln") or 0.0, "stack_yes": r.get("stack_yes_ln") or 0.0}
    for b in BANDS:
        d[b] = bl.get(b, 0.0)
    for s in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
        d["sp_" + s] = sl.get(s, 0.0)
    d["hi"] = d["b90_95"] + d["b95_98"] + d["gt98"]
    d["lo"] = d["lt80"] + d["b80_85"] + d["b85_90"]
    return d


KNOTS = [math.log(25), math.log(300), math.log(3000)]


def hinge(u):
    return [max(0.0, u - k) for k in KNOTS]


MODELS = {
    "M0_product": lambda d: None,
    "M1_perleg": lambda d: [d["n"]],
    "M2_power": lambda d: [1.0, d["u"]],
    "M3_hinge": lambda d: [d["u"]] + hinge(d["u"]),
    "M4_hinge_band": lambda d: [d[b] for b in BANDS] + hinge(d["u"]),
    "M5_hinge_lohi": lambda d: [d["lo"], d["hi"]] + hinge(d["u"]),
    "M6_hinge_ctx": lambda d: [d["u"]] + hinge(d["u"]) + [d["n"] / 10.0, d["ng"] / 10.0, d["prot"], d["fill"], d["ig"], d["sp_NFL"], d["sp_NHL"], d["sp_NCAAB"] + d["sp_NCAAF"]],
}


def fit_model(name, D):
    f = MODELS[name]
    if name == "M0_product":
        return []
    if name == "M1_perleg":
        X = [f(d) for d in D]
        y = [d["u"] - d["v"] for d in D]
        return ols(X, y)
    X = [f(d) for d in D]
    y = [d["v"] for d in D]
    return ols(X, y, 1e-4)


def predict(name, beta, d):
    if name == "M0_product":
        return d["u"]
    if name == "M1_perleg":
        return d["u"] - beta[0] * d["n"]
    x = MODELS[name](d)
    return sum(b * xi for b, xi in zip(beta, x))


def bucket(post):
    edges = [5, 10, 25, 50, 100, 200, 400, 800, 1600, 3200, 6400]
    lo = 1
    for e in edges:
        if post < e:
            return "%d-%d" % (lo, e)
        lo = e
    return "6400+"


BORDER = ["1-5", "5-10", "10-25", "25-50", "50-100", "100-200", "200-400", "400-800", "800-1600", "1600-3200", "3200-6400", "6400+"]

rows = [r for r in OBS if usable(r)]
D = [feats(r) for r in rows]

if SEC == "desc":
    print("usable all-core with leg asks:", len(rows), collections.Counter(r["src"] for r in rows))
    print("days:", len(set(d["day"] for d in D)), min(d["day"] for d in D), max(d["day"] for d in D))
    print("\nkeep = quoted multiple / posted multiple (pre-fee) = A / P")
    for src in ("all", "fill", "quote", "gb145"):
        print("\nsource", src)
        print("bucket | n | days | med keep | p25 | p75 | med legs | med games | med gm ask | med allin mult")
        by = collections.defaultdict(list)
        for r, d in zip(rows, D):
            if src != "all" and r["src"] != src:
                continue
            by[bucket(1 / r["A"])].append((r, d))
        for b in BORDER:
            L = by.get(b)
            if not L:
                continue
            keep = [math.exp(d["v"] - d["u"]) for _, d in L]
            print("%9s | %3d | %2d | %.3f | %.3f | %.3f | %5.1f | %4.1f | %.3f | %7.1f" % (
                b, len(L), len(set(d["day"] for _, d in L)), med(keep), q(keep, .25), q(keep, .75),
                med([d["n"] for _, d in L]), med([d["ng"] for _, d in L]),
                med([r.get("gm_ask") or 0 for r, _ in L]), med([allin_mult(r["P"]) for r, _ in L])))
    print("\nBy leg count within posted class (all sources)")
    print("posted class | legs | n | med keep")
    for pc, lo, hi in (("<25x", 0, 25), ("25-300x", 25, 300), ("300-3000x", 300, 3000), ("3000x+", 3000, 1e18)):
        for lc, a, b in (("<=10", 0, 10), ("11-20", 11, 20), ("21-40", 21, 40), ("41-70", 41, 70), (">70", 71, 999)):
            L = [math.exp(d["v"] - d["u"]) for r, d in zip(rows, D) if lo <= 1 / r["A"] < hi and a <= d["n"] <= b]
            if L:
                print("%10s | %5s | %3d | %.3f" % (pc, lc, len(L), med(L)))
    print("\nBy band class within posted class. hi-share = share of ln(posted) from legs priced >= 0.90")
    print("posted class | hi-share | n | med keep | med legs")
    for pc, lo, hi in (("<25x", 0, 25), ("25-100x", 25, 100), ("100-300x", 100, 300), ("300-1000x", 300, 1000), ("1000-3000x", 1000, 3000), ("3000x+", 3000, 1e18)):
        for bc, a, b in (("0-1/3", -1, 1 / 3), ("1/3-2/3", 1 / 3, 2 / 3), ("2/3-1", 2 / 3, 1.01)):
            L = [(math.exp(d["v"] - d["u"]), d["n"]) for r, d in zip(rows, D) if lo <= 1 / r["A"] < hi and d["u"] > 0 and a < d["hi"] / d["u"] <= b]
            if L:
                print("%10s | %7s | %3d | %.3f | %5.1f" % (pc, bc, len(L), med([x[0] for x in L]), med([x[1] for x in L])))
    print("\nBy dominant sport within posted class (share of ln posted >= 0.6)")
    for pc, lo, hi in (("<25x", 0, 25), ("25-300x", 25, 300), ("300-3000x", 300, 3000), ("3000x+", 3000, 1e18)):
        by = collections.defaultdict(list)
        for r, d in zip(rows, D):
            if not (lo <= 1 / r["A"] < hi) or d["u"] <= 0:
                continue
            dom = "MIX"
            for s in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
                if d["sp_" + s] / d["u"] >= 0.6:
                    dom = s
            by[dom].append(math.exp(d["v"] - d["u"]))
        print(pc, " ".join("%s n=%d med=%.3f" % (k, len(v), med(v)) for k, v in sorted(by.items())))
    print("\nBy *PROT share of ln posted within posted class")
    for pc, lo, hi in (("<25x", 0, 25), ("25-300x", 25, 300), ("300-3000x", 300, 3000), ("3000x+", 3000, 1e18)):
        by = collections.defaultdict(list)
        for r, d in zip(rows, D):
            if not (lo <= 1 / r["A"] < hi) or d["u"] <= 0:
                continue
            s = d["prot"] / d["u"]
            k = "none" if s == 0 else ("<50%" if s < 0.5 else ("50-99%" if s < 0.999 else "all"))
            by[k].append(math.exp(d["v"] - d["u"]))
        print(pc, " ".join("%s n=%d med=%.3f" % (k, len(v), med(v)) for k, v in sorted(by.items())))
    print("\nBy era within posted class")
    for pc, lo, hi in (("<25x", 0, 25), ("25-300x", 25, 300), ("300-3000x", 300, 3000), ("3000x+", 3000, 1e18)):
        by = collections.defaultdict(list)
        for r, d in zip(rows, D):
            if not (lo <= 1 / r["A"] < hi):
                continue
            e = "A_to_Nov30" if d["day"] <= "2026-11-30" else ("B_Dec01-12" if d["day"] <= "2026-12-12" else "C_Dec16-26")
            by[e].append(math.exp(d["v"] - d["u"]))
        print(pc, " ".join("%s n=%d med=%.3f" % (k, len(v), med(v)) for k, v in sorted(by.items())))
    print("\nPrice floor: distribution of P for posted >= 3000x")
    c = collections.Counter(round(r["P"], 4) for r in rows if 1 / r["A"] >= 3000)
    print(sorted(c.items()))
    print("lowest P overall:", sorted(set(round(r["P"], 4) for r in rows))[:6])
    print("\nposted-only rows (no leg asks; sport mix unknown):")
    po = [r for r in OBS if r.get("A_basis") == "posted_logged" and r.get("P")]
    by = collections.defaultdict(list)
    for r in po:
        by[bucket(1 / r["A"])].append(r["A"] / r["P"])
    for b in BORDER:
        if by.get(b):
            print("%9s n=%d med keep=%.3f" % (b, len(by[b]), med(by[b])))

if SEC == "qvf":
    F = [r for r in OBS if r["src"] == "fill" and r.get("Pq")]
    same = sum(1 for r in F if abs(r["Pq"] - r["P"]) < 5e-7)
    print("fills with a recorded accepted quote:", len(F), "fill price == quote price:", same)
    for r in F:
        if abs(r["Pq"] - r["P"]) >= 5e-7:
            print("  diff", r.get("tag"), r.get("day"), "quote", r["Pq"], "fill", r["P"])
    FQ = [r for r in OBS if r["src"] == "fill" and r.get("quotes") and len(r["quotes"]) >= 2]
    print("fills with >=2 listed quote prices:", len(FQ))
    took_best = sum(1 for r in FQ if r["P"] <= min(r["quotes"]) + 5e-7)
    print("accepted the best listed quote:", took_best)
    gaps = [r["quotes"][1] / r["quotes"][0] - 1 for r in FQ]
    print("second-best price / best price - 1: median %.3f p25 %.3f p75 %.3f" % (med(gaps), q(gaps, .25), q(gaps, .75)))
    for r in FQ:
        if r["P"] > min(r["quotes"]) + 5e-7:
            print("  not-best", r.get("tag"), r.get("day"), "fill", r["P"], "best listed", min(r["quotes"]))
    FB = [r for r in OBS if r["src"] == "fill" and r.get("P_best_quote_logged")]
    print("fills also in the requote log:", len(FB), "fill == best logged quote:", sum(1 for r in FB if abs(r["P"] - r["P_best_quote_logged"]) < 5e-7),
          "fill worse:", sum(1 for r in FB if r["P"] > r["P_best_quote_logged"] + 5e-7), "fill better:", sum(1 for r in FB if r["P"] < r["P_best_quote_logged"] - 5e-7))
    d = [r["P"] / r["P_best_quote_logged"] for r in FB]
    print("fill / best logged quote: median %.4f max %.4f" % (med(d), max(d)))
    print("\nfee check: fee / (P*contracts) vs 0.07*(1-P)")
    ch = []
    for r in OBS:
        if r["src"] == "fill" and r.get("fee") and r.get("contracts") and r.get("P"):
            prem = r["P"] * r["contracts"]
            ch.append(r["fee"] / prem - FEE * (1 - r["P"]))
    print("n", len(ch), "median diff %.5f p05 %.5f p95 %.5f" % (med(ch), q(ch, .05), q(ch, .95)))
    print("\nsettled tickets by all-in rung (all fills with outcome; legs not required)")
    S = [r for r in OBS if r["src"] == "fill" and r.get("outcome") and (r["outcome"].get("result") in ("yes", "no") or r["outcome"].get("lg_result") in ("yes", "no"))]
    print("settled fills:", len(S))
    print("rung | n | won | sum P (wins expected at fill price) | sum A (legs-known subset: n, sumA, won) | med legs | 0-miss | 1-miss | graded")
    for name, lo, hi in (("<10x", 0, 10), ("10-50x", 10, 50), ("50-150x (100x rung)", 50, 150), ("150-375x (250x rung)", 150, 375), ("375-750x (500x rung)", 375, 750), ("750x+ (1000x rung)", 750, 1e9)):
        L = [r for r in S if lo <= allin_mult(r["P"]) < hi]
        if not L:
            continue
        won = sum(1 for r in L if (r["outcome"].get("result") or r["outcome"].get("lg_result")) == "yes")
        LA = [r for r in L if r.get("A_basis") == "legs"]
        wonA = sum(1 for r in LA if (r["outcome"].get("result") or r["outcome"].get("lg_result")) == "yes")
        G = [r for r in L if r["outcome"].get("lg_n_miss") is not None and r["outcome"].get("lg_complete")]
        print("%22s | %3d | %2d | %.3f | n=%d sumA=%.3f won=%d | %4.1f | %d | %d | %d" % (
            name, len(L), won, sum(r["P"] for r in L), len(LA), sum(r["A"] for r in LA), wonA,
            med([r.get("n") or 0 for r in L]), sum(1 for r in G if r["outcome"]["lg_n_miss"] == 0),
            sum(1 for r in G if r["outcome"]["lg_n_miss"] == 1), len(G)))
    print("\nticket-level Brier (settled, legs known, all-core): forecast = product of asks vs forecast = fill price")
    LA = [r for r in S if r.get("A_basis") == "legs" and r.get("all_core")]
    y = [1.0 if (r["outcome"].get("result") or r["outcome"].get("lg_result")) == "yes" else 0.0 for r in LA]
    print("n", len(LA), "wins", sum(y), "Brier(A) %.5f Brier(P) %.5f sumA %.3f sumP %.3f" % (
        sum((r["A"] - yy) ** 2 for r, yy in zip(LA, y)) / max(1, len(LA)), sum((r["P"] - yy) ** 2 for r, yy in zip(LA, y)) / max(1, len(LA)),
        sum(r["A"] for r in LA), sum(r["P"] for r in LA)))
    print("\nmisses per graded ticket by leg count (complete leg grades only)")
    G = [r for r in OBS if r["src"] == "fill" and r.get("outcome") and r["outcome"].get("lg_complete") and r["outcome"].get("lg_n_miss") is not None]
    print("legs | n | 0 miss | 1 miss | 2 miss | 3+ | mean miss")
    for name, lo, hi in (("<=8", 0, 8), ("9-16", 9, 16), ("17-30", 17, 30), ("31-50", 31, 50), ("51-80", 51, 80), (">80", 81, 999)):
        L = [r["outcome"]["lg_n_miss"] for r in G if lo <= (r["outcome"].get("lg_n_legs") or r.get("n") or 0) <= hi]
        if L:
            print("%5s | %3d | %3d | %3d | %3d | %3d | %.2f" % (name, len(L), L.count(0), L.count(1), L.count(2), sum(1 for x in L if x >= 3), sum(L) / len(L)))

if SEC in ("wf", "coef"):
    days = sorted(set(d["day"] for d in D))
    if SEC == "wf":
        preds = collections.defaultdict(list)
        for td in days:
            tr = [d for d in D if d["day"] < td]
            te = [d for d in D if d["day"] == td]
            if len(tr) < 60 or len(set(d["day"] for d in tr)) < 4:
                continue
            for name in MODELS:
                beta = fit_model(name, tr)
                for d in te:
                    preds[name].append((d, predict(name, beta, d)))
        n_te = len(preds["M0_product"])
        print("walk-forward: expanding window by day; test obs", n_te, "test days", len(set(d["day"] for d, _ in preds["M0_product"])))
        print("error e = ln(actual quoted multiple) - ln(predicted); positive = quote paid more than predicted")
        print("model | MAE | median |e| | RMSE | bias | within 10% | within 25%")
        for name in MODELS:
            E = [d["v"] - p for d, p in preds[name]]
            A = [abs(e) for e in E]
            print("%14s | %.3f | %.3f | %.3f | %+.3f | %.2f | %.2f" % (name, sum(A) / len(A), med(A), math.sqrt(sum(e * e for e in E) / len(E)), sum(E) / len(E),
                                                                      sum(1 for a in A if a <= math.log(1.10)) / len(A), sum(1 for a in A if a <= math.log(1.25)) / len(A)))
        for name in ("M0_product", "M2_power", "M3_hinge", "M4_hinge_band", "M6_hinge_ctx"):
            print("\n%s by posted class: n | MAE | bias" % name)
            for pc, lo, hi in (("<25x", 0, 25), ("25-300x", 25, 300), ("300-3000x", 300, 3000), ("3000x+", 3000, 1e18)):
                E = [d["v"] - p for d, p in preds[name] if lo <= math.exp(d["u"]) < hi]
                if E:
                    print("  %10s | %3d | %.3f | %+.3f" % (pc, len(E), sum(abs(e) for e in E) / len(E), sum(E) / len(E)))
        print("\nM3_hinge by test era: n | MAE | bias")
        for e0, lo, hi in (("Dec01-12", "2026-12-01", "2026-12-12"), ("Dec16-23", "2026-12-16", "2026-12-23"), ("Dec25-26", "2026-12-25", "2026-12-26")):
            E = [d["v"] - p for d, p in preds["M3_hinge"] if lo <= d["day"] <= hi]
            if E:
                print("  %s | %3d | %.3f | %+.3f" % (e0, len(E), sum(abs(e) for e in E) / len(E), sum(E) / len(E)))
        print("\nM3_hinge by source: n | MAE | bias")
        for s in ("fill", "quote", "gb145"):
            E = [d["v"] - p for d, p in preds["M3_hinge"] if d["src"] == s]
            if E:
                print("  %s | %3d | %.3f | %+.3f" % (s, len(E), sum(abs(e) for e in E) / len(E), sum(E) / len(E)))
        print("\nrung classification (walk-forward, M3_hinge): predicted all-in rung vs actual")
        def rung(v):
            m = math.exp(v) / 1.07
            return "<100" if m < 100 else ("100-250" if m < 250 else ("250-500" if m < 500 else ("500-1000" if m < 1000 else "1000+")))
        cm = collections.Counter((rung(p), rung(d["v"])) for d, p in preds["M3_hinge"])
        R = ["<100", "100-250", "250-500", "500-1000", "1000+"]
        print("pred\\actual | " + " | ".join(R))
        for a in R:
            print("%9s | " % a + " | ".join("%3d" % cm[(a, b)] for b in R))
        print("exact rung agreement: %.3f" % (sum(v for (a, b), v in cm.items() if a == b) / sum(cm.values())))
    else:
        print("in-sample coefficients on all usable obs (n=%d, days=%d); SE = leave-one-day-out jackknife" % (len(D), len(days)))
        for name in ("M1_perleg", "M2_power", "M3_hinge", "M4_hinge_band", "M5_hinge_lohi", "M6_hinge_ctx"):
            beta = fit_model(name, D)
            jk = []
            for td in days:
                tr = [d for d in D if d["day"] != td]
                jk.append(fit_model(name, tr))
            g = len(jk)
            se = []
            for j in range(len(beta)):
                m = sum(b[j] for b in jk) / g
                se.append(math.sqrt((g - 1) / g * sum((b[j] - m) ** 2 for b in jk)))
            E = [d["v"] - predict(name, beta, d) for d in D]
            sst = sum((d["v"] - sum(x["v"] for x in D) / len(D)) ** 2 for d in D)
            print("\n%s  resid SD %.3f  R2(ln mult) %.3f" % (name, math.sqrt(sum(e * e for e in E) / len(E)), 1 - sum(e * e for e in E) / sst))
            print("  beta: " + ", ".join("%+.4f(%.4f)" % (b, s) for b, s in zip(beta, se)))
        print("\nM3 slopes by segment (elasticity of quoted multiple to posted multiple):")
        beta = fit_model("M3_hinge", D)
        s = beta[0]
        print("  posted < 25x: %.3f" % s)
        for k, c in zip(KNOTS, beta[1:]):
            s += c
            print("  posted > %.0fx: %.3f" % (math.exp(k), s))
        print("\nrestricted to era C (Dec 16-26):")
        DC = [d for d in D if d["day"] >= "2026-12-16"]
        beta = fit_model("M3_hinge", DC)
        s = beta[0]
        print("  n=%d  posted < 25x: %.3f" % (len(DC), s))
        for k, c in zip(KNOTS, beta[1:]):
            s += c
            print("  posted > %.0fx: %.3f" % (math.exp(k), s))
        print("\nrestricted to fills only:")
        DF = [d for d in D if d["src"] == "fill"]
        beta = fit_model("M3_hinge", DF)
        s = beta[0]
        print("  n=%d  posted < 25x: %.3f" % (len(DF), s))
        for k, c in zip(KNOTS, beta[1:]):
            s += c
            print("  posted > %.0fx: %.3f" % (math.exp(k), s))

if SEC == "knee":
    beta = fit_model("M3_hinge", D)
    print("M3 beta", ["%.4f" % b for b in beta])
    def vhat(u):
        return sum(b * x for b, x in zip(beta, [u] + hinge(u)))
    print("\nposted | predicted quote (pre-fee) | all-in | keep | local elasticity")
    for post in (5, 10, 25, 50, 100, 150, 200, 300, 400, 600, 800, 1000, 1500, 2000, 3000, 4000, 6000, 10000):
        u = math.log(post)
        v = vhat(u)
        el = (vhat(u + 0.01) - vhat(u)) / 0.01
        print("%6d | %8.1f | %8.1f | %.3f | %.2f" % (post, math.exp(v), allin_mult(math.exp(-v)), math.exp(v - u), el))
    print("\nrung targets (all-in): required price, pre-fee multiple, posted needed by M3, and empirical posted among obs that quoted within the rung")
    for tgt in (100, 250, 500, 1000):
        lo_, hi_ = 1e-6, 0.5
        for _ in range(80):
            mid = 0.5 * (lo_ + hi_)
            if allin_mult(mid) > tgt:
                lo_ = mid
            else:
                hi_ = mid
        Pn = lo_
        vn = -math.log(Pn)
        a, b = 0.0, 14.0
        for _ in range(80):
            m = 0.5 * (a + b)
            if vhat(m) < vn:
                a = m
            else:
                b = m
        reach = vhat(14.0) >= vn
        emp = [(1 / r["A"], d["n"], r["P"]) for r, d in zip(rows, D) if tgt * 0.85 <= allin_mult(r["P"]) <= tgt * 1.25]
        empC = [(1 / r["A"], d["n"], r["P"]) for r, d in zip(rows, D) if tgt * 0.85 <= allin_mult(r["P"]) <= tgt * 1.25 and d["day"] >= "2026-12-16"]
        print("rung %dx: price <= %.5f (pre-fee %.1fx); M3 posted needed %s; empirical n=%d posted p25/med/p75 = %.0f / %.0f / %.0f, legs med %.0f; era C n=%d posted med %.0f legs med %.0f" % (
            tgt, Pn, 1 / Pn, ("%.0f" % math.exp(a)) if reach else "not reached", len(emp), q([e[0] for e in emp], .25), med([e[0] for e in emp]), q([e[0] for e in emp], .75),
            med([e[1] for e in emp]), len(empC), med([e[0] for e in empC]) if empC else float("nan"), med([e[1] for e in empC]) if empC else float("nan")))
    print("\nbinned empirical curve (equal-count bins of ln posted, all usable obs): med posted | med quoted mult | keep | slope vs previous bin")
    S = sorted(D, key=lambda d: d["u"])
    nb = 12
    prev = None
    for i in range(nb):
        L = S[i * len(S) // nb:(i + 1) * len(S) // nb]
        mu, mv = med([d["u"] for d in L]), med([d["v"] for d in L])
        sl = (mv - prev[1]) / (mu - prev[0]) if prev and mu > prev[0] else float("nan")
        print("  n=%d | %8.1f | %8.1f | %.3f | %.2f" % (len(L), math.exp(mu), math.exp(mv), math.exp(mv - mu), sl))
        prev = (mu, mv)
    print("\nsame, era C only (Dec 16-26)")
    S = sorted([d for d in D if d["day"] >= "2026-12-16"], key=lambda d: d["u"])
    nb = 8
    prev = None
    for i in range(nb):
        L = S[i * len(S) // nb:(i + 1) * len(S) // nb]
        mu, mv = med([d["u"] for d in L]), med([d["v"] for d in L])
        sl = (mv - prev[1]) / (mu - prev[0]) if prev and mu > prev[0] else float("nan")
        print("  n=%d | %8.1f | %8.1f | %.3f | %.2f" % (len(L), math.exp(mu), math.exp(mv), math.exp(mv - mu), sl))
        prev = (mu, mv)
    print("\nladder (Dec 1 controlled RFQs): band | n legs | games | posted | quoted | keep | nq")
    for l in open(os.path.join(HERE, "ladder.jsonl")):
        r = json.loads(l)
        if r["A"] < 1e-8:
            continue
        print("  %5s | %2d | %2d | %8.1f | %8.1f | %.3f | %d  (%s)" % (r["band"], r["n"], r["games"], 1 / r["A"], 1 / r["P"], r["A"] / r["P"], r["nq"], r["variant"]))

if SEC == "makers":
    print("number of quotes received vs posted class (obs with nq)")
    for pc, lo, hi in (("<25x", 0, 25), ("25-100x", 25, 100), ("100-300x", 100, 300), ("300-1000x", 300, 1000), ("1000-3000x", 1000, 3000), ("3000x+", 3000, 1e18)):
        L = [r for r in rows if r.get("nq") and lo <= 1 / r["A"] < hi]
        if L:
            gaps = [r["quotes"][1] / r["quotes"][0] - 1 for r in L if r.get("quotes") and len(r["quotes"]) >= 2]
            print("%10s | n=%3d | med nq %.1f | min nq %d | best-to-second price gap med %s (n=%d)" % (pc, len(L), med([r["nq"] for r in L]), min(r["nq"] for r in L), ("%.3f" % med(gaps)) if gaps else "na", len(gaps)))
    print("\naccepted maker by posted class (fills with creator id)")
    by = collections.defaultdict(collections.Counter)
    for r in rows:
        if r["src"] == "fill" and r.get("maker"):
            p = 1 / r["A"]
            pc = "<25x" if p < 25 else ("25-300x" if p < 300 else ("300-3000x" if p < 3000 else "3000x+"))
            by[pc][r["maker"]] += 1
    for pc in ("<25x", "25-300x", "300-3000x", "3000x+"):
        print(pc, dict(by[pc]))
    print("\nkeep by accepted maker (fills with creator id): maker | n | med posted | med keep | med legs")
    bm = collections.defaultdict(list)
    for r in rows:
        if r["src"] == "fill" and r.get("maker"):
            bm[r["maker"]].append(r)
    for m, L in sorted(bm.items(), key=lambda x: -len(x[1])):
        print("  %s | %d | %.0f | %.3f | %.0f" % (m, len(L), med([1 / r["A"] for r in L]), med([r["A"] / r["P"] for r in L]), med([r["n"] for r in L])))
    print("\nlong-ticket quote lists (rfq_attempts etc.), posted >= 300x with >= 3 listed prices: tag | posted | legs | prices")
    for r in rows:
        if r.get("quotes") and len(r["quotes"]) >= 3 and 1 / r["A"] >= 300 and r["day"] >= "2026-12-16":
            print("  %s | %.0f | %d | %s" % (r.get("tag"), 1 / r["A"], r["n"], r["quotes"][:8]))
