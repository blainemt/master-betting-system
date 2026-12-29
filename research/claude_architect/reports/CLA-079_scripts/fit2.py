"""CLA-079 fit2.py : post-hoc curve refinements, feature screen, knee scatter, ticket misses,
leg-level calibration walk-forward, nested-pair marginal credit, rung mix optimiser.

Usage: python3 -I fit2.py <section> <repo_root>
Sections: knots | scatter | tmiss | legs | pairs | mix
Pure standard library; reads JSON/JSONL files only.
"""
import json
import math
import os
import sys
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
SEC = sys.argv[1]
BASE = sys.argv[2] if len(sys.argv) > 2 else "/workspace/master-betting"
sys.argv = [sys.argv[0], "none"]
sys.path.insert(0, HERE)
import fit as F  # noqa: E402  (same directory, our own file)

D, rows = F.D, F.rows
med, q, ols = F.med, F.q, F.ols


def wf(make_x, D, min_train=60, target=lambda d: d["v"]):
    days = sorted(set(d["day"] for d in D))
    out = []
    for td in days:
        tr = [d for d in D if d["day"] < td]
        te = [d for d in D if d["day"] == td]
        if len(tr) < min_train or len(set(d["day"] for d in tr)) < 4:
            continue
        beta = ols([make_x(d) for d in tr], [target(d) - d["u"] for d in tr], 1e-4)
        for d in te:
            out.append((d, d["u"] + sum(b * x for b, x in zip(beta, make_x(d)))))
    return out


def score(out):
    E = [d["v"] - p for d, p in out]
    A = [abs(e) for e in E]
    return len(E), sum(A) / len(A), med(A), sum(E) / len(E), sum(1 for a in A if a <= math.log(1.25)) / len(A)


def hinges(u, ks):
    return [max(0.0, u - math.log(k)) for k in ks]


if SEC == "knots":
    print("POST-HOC knot screen (slope fixed at 1 below the first knot; target = v - u). walk-forward by day")
    print("knots | n | MAE | med|e| | bias | within25%")
    for ks in ([25, 300, 3000], [10, 300, 3000], [15, 300, 3000], [20, 300, 3000], [20, 200, 3000], [20, 400, 3000], [20, 300, 2000], [20, 300, 1500],
               [20, 300, 1500, 3000], [15, 100, 400, 1500, 3000], [20, 1500], [20, 400, 1500]):
        out = wf(lambda d, ks=ks: hinges(d["u"], ks), D)
        print("%s | %d | %.3f | %.3f | %+.3f | %.2f" % ((ks,) + score(out)))
    print("\nstep at 25x plus hinges (level drop once posted >= 25x)")
    for ks in ([300, 3000], [300, 1500], [400, 1500], [1500]):
        out = wf(lambda d, ks=ks: [1.0 if d["u"] >= math.log(25) else 0.0] + hinges(d["u"], ks), D)
        print("step25 + %s | %d | %.3f | %.3f | %+.3f | %.2f" % ((ks,) + score(out)))
    print("\nfeature screen on top of hinges [20,300,3000] (one feature at a time; applies only above 25x posted)")
    base_ks = [20, 300, 3000]
    def above(d):
        return 1.0 if d["u"] >= math.log(25) else 0.0
    cands = {
        "none": lambda d: [],
        "games/10": lambda d: [above(d) * d["ng"] / 10.0],
        "ln(games)": lambda d: [above(d) * math.log(max(1, d["ng"]))],
        "ln(legs per game)": lambda d: [above(d) * math.log(max(1.0, d["n"] / max(1, d["ng"])))],
        "legs/10": lambda d: [above(d) * d["n"] / 10.0],
        "hi-share (>=90c) of ln posted": lambda d: [above(d) * (d["hi"] / d["u"] if d["u"] > 0 else 0)],
        "PROT share of ln posted": lambda d: [above(d) * (d["prot"] / d["u"] if d["u"] > 0 else 0)],
        "fill flag": lambda d: [above(d) * d["fill"]],
        "in-game flag": lambda d: [above(d) * d["ig"]],
        "NFL share": lambda d: [above(d) * (d["sp_NFL"] / d["u"] if d["u"] > 0 else 0)],
        "NHL share": lambda d: [above(d) * (d["sp_NHL"] / d["u"] if d["u"] > 0 else 0)],
        "college share": lambda d: [above(d) * ((d["sp_NCAAB"] + d["sp_NCAAF"]) / d["u"] if d["u"] > 0 else 0)],
        "lt80 share": lambda d: [above(d) * (d["lt80"] / d["u"] if d["u"] > 0 else 0)],
    }
    for name, fx in cands.items():
        out = wf(lambda d, fx=fx: hinges(d["u"], base_ks) + fx(d), D)
        beta = ols([hinges(d["u"], base_ks) + fx(d) for d in D], [d["v"] - d["u"] for d in D], 1e-4)
        days = sorted(set(d["day"] for d in D))
        jk = [ols([hinges(d["u"], base_ks) + fx(d) for d in D if d["day"] != td], [d["v"] - d["u"] for d in D if d["day"] != td], 1e-4) for td in days]
        se = ""
        if len(beta) > 3:
            g = len(jk)
            m = sum(b[3] for b in jk) / g
            se = "coef %+.3f (jk SE %.3f)" % (beta[3], math.sqrt((g - 1) / g * sum((b[3] - m) ** 2 for b in jk)))
        print("%32s | %d | %.3f | %.3f | %+.3f | %.2f | %s" % ((name,) + score(out) + (se,)))
    print("\nfinal recommended curve: knots [20,300,3000], full-sample coefficients and jackknife SE")
    for label, DD in (("all", D), ("fills only", [d for d in D if d["src"] == "fill"]), ("era C Dec16-26", [d for d in D if d["day"] >= "2026-12-16"]), ("excluding Nov 29", [d for d in D if d["day"] != "2026-11-29"])):
        beta = ols([hinges(d["u"], base_ks) for d in DD], [d["v"] - d["u"] for d in DD], 1e-4)
        days = sorted(set(d["day"] for d in DD))
        jk = [ols([hinges(d["u"], base_ks) for d in DD if d["day"] != td], [d["v"] - d["u"] for d in DD if d["day"] != td], 1e-4) for td in days]
        g = len(jk)
        ses = []
        for j in range(3):
            m = sum(b[j] for b in jk) / g
            ses.append(math.sqrt((g - 1) / g * sum((b[j] - m) ** 2 for b in jk)))
        E = [d["v"] - d["u"] - sum(b * x for b, x in zip(beta, hinges(d["u"], base_ks))) for d in DD]
        s1 = 1 + beta[0]
        s2 = s1 + beta[1]
        s3 = s2 + beta[2]
        print("%16s n=%d days=%d  c=%s  se=%s  slopes: <20x 1.00 | 20-300x %.3f | 300-3000x %.3f | >3000x %.3f | resid SD %.3f | resid p10/p50/p90 %.3f/%.3f/%.3f" % (
            label, len(DD), g, ["%.4f" % b for b in beta], ["%.4f" % s for s in ses], s1, s2, s3, math.sqrt(sum(e * e for e in E) / len(E)), q(E, .1), q(E, .5), q(E, .9)))
    beta = ols([hinges(d["u"], base_ks) for d in D], [d["v"] - d["u"] for d in D], 1e-4)
    print("\ncurve table (all-data coefficients): posted | quote pre-fee | all-in | keep | elasticity")
    def vhat(u, beta=beta):
        return u + sum(b * x for b, x in zip(beta, hinges(u, base_ks)))
    for post in (5, 10, 20, 25, 50, 100, 150, 200, 300, 400, 500, 750, 1000, 1500, 2000, 3000, 4500, 6500, 10000):
        u = math.log(post)
        v = vhat(u)
        print("%6d | %7.1f | %7.1f | %.3f | %.2f" % (post, math.exp(v), F.allin_mult(math.exp(-v)), math.exp(v - u), (vhat(u + 0.01) - v) / 0.01))
    print("\nposted needed per all-in rung by curve variant")
    for label, DD in (("all", D), ("fills only", [d for d in D if d["src"] == "fill"]), ("era C", [d for d in D if d["day"] >= "2026-12-16"]), ("excl Nov 29", [d for d in D if d["day"] != "2026-11-29"])):
        b2 = ols([hinges(d["u"], base_ks) for d in DD], [d["v"] - d["u"] for d in DD], 1e-4)
        res = []
        for tgt in (100, 250, 500, 1000):
            vn = math.log(tgt * 1.07)
            a, b = 0.0, 16.0
            for _ in range(80):
                m = 0.5 * (a + b)
                if vhat(m, b2) < vn:
                    a = m
                else:
                    b = m
            res.append("%dx: %s" % (tgt, ("%.0f" % math.exp(a)) if vhat(16.0, b2) >= vn else "unreachable"))
        print("  %12s  %s" % (label, " | ".join(res)))

if SEC == "scatter":
    for lo, hi in ((8, 80), (180, 520), (2200, 12000)):
        print("\nobs with posted in [%d, %d): posted | keep | legs | games | gm ask | P | src | day | tag" % (lo, hi))
        L = sorted([(1 / r["A"], r) for r in rows if lo <= 1 / r["A"] < hi], key=lambda x: x[0])
        for p, r in L:
            print("  %8.1f | %.3f | %3d | %2d | %.3f | %.4f | %s | %s | %s" % (p, r["A"] / r["P"], r["n"], r.get("n_games") or 0, r.get("gm_ask") or 0, r["P"], r["src"], r["day"], (r.get("tag") or "")[:28]))

if SEC == "tmiss":
    G = [r for r in F.OBS if r["src"] == "fill" and r.get("outcome") and r["outcome"].get("lg_complete") and r["outcome"].get("lg_n_miss") is not None and r.get("A_basis") == "legs" and r.get("all_core")]
    print("graded all-core fills with leg asks:", len(G))
    print("class | n tickets | legs | expected misses at ask | actual misses | ratio | 0-miss tickets | exp 0-miss (sum A) | 1-miss tickets | exp<=1 (indep, at ask)")
    def exp_le1(r):
        # crude: uses mean ask (legs treated as identical)
        n, a = r["n"], r["mean_ask"]
        return a ** n + n * (1 - a) * a ** (n - 1)
    for name, pred in (("all", lambda r: True), ("min ask >= 0.80", lambda r: r["min_ask"] >= 0.80), ("min ask >= 0.85", lambda r: r["min_ask"] >= 0.85), ("min ask >= 0.90", lambda r: r["min_ask"] >= 0.90),
                       ("min ask < 0.80", lambda r: r["min_ask"] < 0.80), ("all *PROT", lambda r: r.get("n_prot") == r["n"]),
                       ("min>=.80 & legs<=20", lambda r: r["min_ask"] >= 0.80 and r["n"] <= 20), ("min>=.80 & legs 21-50", lambda r: r["min_ask"] >= 0.80 and 21 <= r["n"] <= 50), ("min>=.80 & legs>50", lambda r: r["min_ask"] >= 0.80 and r["n"] > 50)):
        L = [r for r in G if pred(r)]
        if not L:
            continue
        legs = sum(r["n"] for r in L)
        em = sum(r["n"] * (1 - r["mean_ask"]) for r in L)
        am = sum(r["outcome"]["lg_n_miss"] for r in L)
        print("%22s | %3d | %5d | %7.1f | %5d | %.2f | %d | %.2f | %d | %.2f" % (name, len(L), legs, em, am, am / em if em else float("nan"),
              sum(1 for r in L if r["outcome"]["lg_n_miss"] == 0), sum(r["A"] for r in L), sum(1 for r in L if r["outcome"]["lg_n_miss"] == 1), sum(exp_le1(r) for r in L)))
    print("\nby day (min ask >= 0.80 tickets): day | tickets | legs | exp miss | actual miss")
    by = collections.defaultdict(list)
    for r in G:
        if r["min_ask"] >= 0.80:
            by[r["day"]].append(r)
    for d0 in sorted(by):
        L = by[d0]
        print("  %s | %d | %d | %.1f | %d" % (d0, len(L), sum(r["n"] for r in L), sum(r["n"] * (1 - r["mean_ask"]) for r in L), sum(r["outcome"]["lg_n_miss"] for r in L)))

if SEC == "legs":
    p = os.path.join(BASE, "research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl")
    L = [json.loads(l) for l in open(p) if l.strip()]
    print("contracts", len(L), "sports", collections.Counter(r.get("sport") for r in L).most_common(12))
    SP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB", "ncaamb": "NCAAB", "cfb": "NCAAF", "ncaaf": "NCAAF", "mlb": "MLB"}
    X = []
    for r in L:
        s = F and None
        ser = (r.get("series") or "").upper()
        sp = SP.get((r.get("sport") or "").lower())
        if sp is None:
            if ser.startswith("KXNBA"):
                sp = "NBA"
            elif ser.startswith("KXNFL"):
                sp = "NFL"
            elif ser.startswith("KXNHL"):
                sp = "NHL"
            elif ser.startswith("KXNCAAMB"):
                sp = "NCAAB"
            elif ser.startswith("KXNCAAF"):
                sp = "NCAAF"
            elif ser.startswith("KXMLB"):
                sp = "MLB"
        a = r.get("ask")
        if sp is None or a is None or r.get("y") not in (0, 1):
            continue
        X.append({"sp": sp, "a": float(a), "y": int(r["y"]), "side": r.get("side"), "prot": ser.endswith("PROT"), "day": r.get("date") or "", "ser": ser, "pcal": r.get("pcal")})
    print("core-sport priced settled contracts:", len(X), collections.Counter(x["sp"] for x in X), "dates", len(set(x["day"] for x in X)), min(x["day"] for x in X), max(x["day"] for x in X))
    def band(a):
        if a < 0.80:
            return None
        if a < 0.85:
            return "80-85"
        if a < 0.90:
            return "85-90"
        if a < 0.95:
            return "90-95"
        if a <= 0.98 + 1e-9:
            return "95-98"
        return "99+"
    for x in X:
        x["b"] = band(x["a"])
    XB = [x for x in X if x["b"]]
    def clus_se(L):
        by = collections.defaultdict(list)
        for x in L:
            by[x["day"]].append(x["y"] - x["a"])
        g = len(by)
        n = len(L)
        if g < 2:
            return float("nan")
        m = sum(sum(v) for v in by.values()) / n
        return math.sqrt(g / (g - 1) * sum((sum(v) - m * len(v)) ** 2 for v in by.values())) / n
    def line(name, L):
        if not L:
            return
        n = len(L)
        hit = sum(x["y"] for x in L) / n
        ma = sum(x["a"] for x in L) / n
        br = sum((x["a"] - x["y"]) ** 2 for x in L) / n
        kap = math.log(1 / hit) / math.log(1 / ma) if 0 < hit < 1 and ma < 1 else float("nan")
        print("%34s | %5d | %3d | %.4f | %.4f | %+.4f | %.4f | %.4f | %.2f" % (name, n, len(set(x["day"] for x in L)), ma, hit, hit - ma, clus_se(L), br, kap))
    print("\ncell | n | days | mean ask | hit rate | hit-ask | day-clustered SE | Brier(ask) | kappa = ln(1/hit)/ln(1/ask)")
    for b in ("80-85", "85-90", "90-95", "95-98", "99+"):
        line("band " + b, [x for x in XB if x["b"] == b])
    line("all 80-98", [x for x in XB if x["b"] != "99+"])
    print()
    for sp in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
        for b in ("80-85", "85-90", "90-95", "95-98"):
            line("%s %s" % (sp, b), [x for x in XB if x["b"] == b and x["sp"] == sp])
    print()
    for b in ("80-85", "85-90", "90-95", "95-98"):
        line("YES %s" % b, [x for x in XB if x["b"] == b and x["side"] == "yes"])
        line("NO %s" % b, [x for x in XB if x["b"] == b and x["side"] == "no"])
    print()
    for b in ("80-85", "85-90", "90-95", "95-98"):
        line("*PROT YES %s" % b, [x for x in XB if x["b"] == b and x["prot"]])
        line("non-PROT YES player-prop NBA/NFL %s" % b, [x for x in XB if x["b"] == b and not x["prot"] and x["side"] == "yes" and x["sp"] in ("NBA", "NFL") and any(k in x["ser"] for k in ("PTS", "REB", "AST", "3PT", "PRA", "REC", "YDS", "TD"))])
    print("\nby family (80-98c), n >= 60: sport|series-group|side")
    fam = collections.defaultdict(list)
    for x in XB:
        if x["b"] == "99+":
            continue
        fam[(x["sp"], x["ser"].replace("KX", ""), x["side"])].append(x)
    for k, v in sorted(fam.items(), key=lambda kv: -len(kv[1])):
        if len(v) >= 60:
            line("%s %s %s" % k, v)
    # walk-forward calibration
    print("\nwalk-forward leg calibration (cells = band x sport x side; offset = shrunk mean(hit-ask) on strictly earlier dates, shrink k=150)")
    days = sorted(set(x["day"] for x in XB))
    preds = []
    for td in days:
        tr = [x for x in XB if x["day"] < td and x["b"] != "99+"]
        te = [x for x in XB if x["day"] == td and x["b"] != "99+"]
        if len(tr) < 500 or not te:
            continue
        cell = collections.defaultdict(lambda: [0, 0.0])
        glob = [0, 0.0]
        for x in tr:
            c = cell[(x["b"], x["sp"], x["side"])]
            c[0] += 1
            c[1] += x["y"] - x["a"]
            glob[0] += 1
            glob[1] += x["y"] - x["a"]
        g = glob[1] / glob[0]
        for x in te:
            c = cell.get((x["b"], x["sp"], x["side"]), [0, 0.0])
            off = (c[1] + 150 * g) / (c[0] + 150)
            preds.append((x, min(0.995, max(0.5, x["a"] + off))))
    n = len(preds)
    if n:
        y = [x["y"] for x, _ in preds]
        print("test legs %d, test dates %d (%s to %s), hit rate %.4f" % (n, len(set(x["day"] for x, _ in preds)), min(x["day"] for x, _ in preds), max(x["day"] for x, _ in preds), sum(y) / n))
        b_ask = sum((x["a"] - x["y"]) ** 2 for x, _ in preds) / n
        b_wf = sum((p - x["y"]) ** 2 for x, p in preds) / n
        base = sum(y) / n
        b_base = sum((base - yy) ** 2 for yy in y) / n
        ll_ask = -sum(math.log(x["a"] if x["y"] else 1 - x["a"]) for x, _ in preds) / n
        ll_wf = -sum(math.log(p if x["y"] else 1 - p) for x, p in preds) / n
        print("Brier: ask %.5f | walk-forward offset model %.5f | constant base rate %.5f ; log loss: ask %.5f | model %.5f" % (b_ask, b_wf, b_base, ll_ask, ll_wf))
        print("mean forecast: ask %.4f | model %.4f | actual %.4f" % (sum(x["a"] for x, _ in preds) / n, sum(p for _, p in preds) / n, base))
        print("calibration of the walk-forward forecast: bin | n | mean forecast | mean ask | hit | hit - forecast")
        for lo, hi in ((0.5, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.0)):
            S = [(x, p) for x, p in preds if lo <= p < hi]
            if S:
                print("  %.2f-%.2f | %5d | %.4f | %.4f | %.4f | %+.4f" % (lo, hi, len(S), sum(p for _, p in S) / len(S), sum(x["a"] for x, _ in S) / len(S), sum(x["y"] for x, _ in S) / len(S), sum(x["y"] for x, _ in S) / len(S) - sum(p for _, p in S) / len(S)))
        print("by ask band on test legs: band | n | ask | forecast | hit | Brier ask | Brier model")
        for b in ("80-85", "85-90", "90-95", "95-98"):
            S = [(x, p) for x, p in preds if x["b"] == b]
            if S:
                m = len(S)
                print("  %s | %5d | %.4f | %.4f | %.4f | %.5f | %.5f" % (b, m, sum(x["a"] for x, _ in S) / m, sum(p for _, p in S) / m, sum(x["y"] for x, _ in S) / m, sum((x["a"] - x["y"]) ** 2 for x, _ in S) / m, sum((p - x["y"]) ** 2 for x, p in S) / m))
        # pcal where available
        S = [(x, p) for x, p in preds if x.get("pcal") is not None]
        if S:
            m = len(S)
            print("subset with a production calibrated probability (pcal): n %d | Brier pcal %.5f | Brier ask %.5f | Brier wf model %.5f | mean pcal %.4f | hit %.4f" % (
                m, sum((float(x["pcal"]) - x["y"]) ** 2 for x, _ in S) / m, sum((x["a"] - x["y"]) ** 2 for x, _ in S) / m, sum((p - x["y"]) ** 2 for x, p in S) / m, sum(float(x["pcal"]) for x, _ in S) / m, sum(x["y"] for x, _ in S) / m))

if SEC == "pairs":
    d = json.load(open(os.path.join(BASE, "research/market_scout/combo_multiplier_mechanics_2026-12-26.json")))
    P = [p for p in d["pairs_detail"] if not p.get("dup_of_quote")]
    def core(t):
        return any(t.startswith(k) for k in ("KXNBA", "KXNFL", "KXNHL", "KXNCAAMB", "KXNCAAF", "KXMLB"))
    P = [p for p in P if all(core(t) for t in p["added"]) and p.get("added_asks") and all(a is not None for a in p["added_asks"])]
    print("deduplicated nested pairs with core-sport additions and known asks:", len(P), "sessions", len(set(p["session"] for p in P)))
    def b(a):
        return "lt80" if a < 0.80 else ("80-85" if a < 0.85 else ("85-90" if a < 0.90 else ("90-95" if a < 0.95 else ("95-98" if a <= 0.98 else "99+"))))
    print("added band (all added legs in one band) x base posted | n | sessions | median retention | min | max | share >= 1 | median theoretical lift | median realized lift")
    by = collections.defaultdict(list)
    for p in P:
        bs = set(b(a) for a in p["added_asks"])
        bb = bs.pop() if len(bs) == 1 else "mixed"
        bp = p["base_posted"]
        seg = "<25x" if bp < 25 else ("25-300x" if bp < 300 else ("300-3000x" if bp < 3000 else "3000x+"))
        by[(bb, seg)].append(p)
        by[(bb, "ALL")].append(p)
    for bb in ("lt80", "80-85", "85-90", "90-95", "95-98", "99+", "mixed"):
        for seg in ("<25x", "25-300x", "300-3000x", "3000x+", "ALL"):
            L = by.get((bb, seg))
            if L:
                R = [p["retention"] for p in L]
                print("%6s | %10s | %3d | %2d | %.3f | %.3f | %.3f | %.2f | %.3f | %.3f" % (bb, seg, len(L), len(set(p["session"] for p in L)), med(R), min(R), max(R), sum(1 for x in R if x >= 1) / len(R), med([p["theo_lift"] for p in L]), med([p["real_lift"] for p in L])))
    print("\nby relation x base segment (all bands): relation | seg | n | median retention")
    by = collections.defaultdict(list)
    for p in P:
        bp = p["base_posted"]
        seg = "<25x" if bp < 25 else ("25-300x" if bp < 300 else ("300-3000x" if bp < 3000 else "3000x+"))
        by[(p["relation"], seg)].append(p["retention"])
    for k, v in sorted(by.items()):
        print("  %s | %s | %d | %.3f" % (k[0], k[1], len(v), med(v)))
    print("\nadditions that lowered the quoted multiple (real_lift < 1): n =", sum(1 for p in P if p["real_lift"] < 1))
    for p in P:
        if p["real_lift"] < 1:
            print("  %s base %.0fx +%s asks -> lift %.3f (%s)" % (p["session"], p["base_posted"], p["added_asks"], p["real_lift"], p["relation"]))

if SEC == "mix":
    base_ks = [20, 300, 3000]
    for label, DD in (("all data", D), ("era C", [d for d in D if d["day"] >= "2026-12-16"])):
        beta = ols([hinges(d["u"], base_ks) for d in DD], [d["v"] - d["u"] for d in DD], 1e-4)
        def vhat(u):
            return u + sum(b * x for b, x in zip(beta, hinges(u, base_ks)))
        print("\n== curve:", label)
        for tgt in (100, 250, 500, 1000):
            vn = math.log(tgt * 1.07)
            a, b = 0.0, 16.0
            for _ in range(80):
                m = 0.5 * (a + b)
                if vhat(m) < vn:
                    a = m
                else:
                    b = m
            ok = vhat(16.0) >= vn
            ureq = a
            print("rung %dx: posted needed %s" % (tgt, ("%.0f" % math.exp(ureq)) if ok else "unreachable on this curve"))
            if not ok:
                continue
            print("   legs needed by band (mid ask): " + " | ".join("%s: %.0f" % (nm, ureq / -math.log(am)) for nm, am in (("80-85c @0.825", 0.825), ("85-90c @0.875", 0.875), ("90-95c @0.925", 0.925), ("95-98c @0.965", 0.965))))
            print("   ticket win probability at kappa: " + " | ".join("k=%.2f: %.4f%% (1 in %.0f)" % (k, 100 * math.exp(-k * ureq), math.exp(k * ureq)) for k in (0.8, 0.9, 1.0, 1.15, 1.3, 1.5)))
            print("   EV per $1 all-in at kappa: " + " | ".join("k=%.2f: %.2f" % (k, tgt * math.exp(-k * ureq)) for k in (0.8, 0.9, 1.0, 1.15, 1.3)))
    print("\n1-miss (theory, independent legs, fair pricing): legs n at true p per leg -> P(all), P(<=1 miss), fair mult standard, fair mult 1-miss")
    for p in (0.80, 0.85, 0.90, 0.95):
        for n in (3, 5, 8):
            p0 = p ** n
            p1 = p0 + n * (1 - p) * p ** (n - 1)
            print("  p=%.2f n=%d: P0 %.3f P<=1 %.3f | std %.2fx | 1-miss %.2fx" % (p, n, p0, p1, 1 / p0, 1 / p1))
