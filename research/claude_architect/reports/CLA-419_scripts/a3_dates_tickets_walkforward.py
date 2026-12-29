"""CLA-419 analysis 3: same-date series comparison, assists-only losing tickets, walk-forward haircut Brier,
ticket-size arithmetic, switch-player replacement pool, and the quote-panel 'passed winner' (cold-conversion) test."""
import json, os, collections, math
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
R = "/workspace/master-betting/research/claude_architect/reports/"
L = [json.loads(l) for l in open(OUT + "ast_legs_flagged.jsonl")]
T = {json.loads(l)["combo"]: json.loads(l) for l in open(OUT + "tickets.jsonl")}
F = json.load(open(OUT + "fills_slim.json"))


def gap(rows, key=lambda r: r["gdate"]):
    g = [r for r in rows if r["o"] in ("hit", "miss") and r["ask"] is not None]
    n = len(g)
    if not n:
        return "n=0"
    e = [(r["o"] == "hit") - r["ask"] for r in g]
    m = sum(e) / n
    cl = collections.defaultdict(float)
    for r, x in zip(g, e):
        cl[key(r)] += x - m
    G = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * G / max(G - 1, 1)) / n
    return f"n={n:4d} hit={sum(r['o']=='hit' for r in g)/n:.3f} ask={sum(r['ask'] for r in g)/n:.3f} gap={100*m:+.1f}±{100*se:.1f} G={G}"


uniq = {}
for r in L:
    uniq.setdefault(r["t"] + "|" + r["s"], r)
U = list(uniq.values())
pdates = sorted({r["gdate"] for r in U if r["prot"]})
print("PROT dates", pdates)
print("== same dates: unique YES by series and ask band")
for nm, f in [("PROT", lambda r: r["prot"]), ("std", lambda r: not r["prot"])]:
    for lo, hi in ((0, .9), (.9, .96), (.96, 1.01)):
        rows = [r for r in U if r["s"] == "yes" and f(r) and r["gdate"] in pdates and r["ask"] is not None and lo <= r["ask"] < hi]
        print(f"{nm:5s} ask {lo}-{hi}", gap(rows))
print("== same dates: unique YES rung 2 by series")
for nm, f in [("PROT", lambda r: r["prot"]), ("std", lambda r: not r["prot"])]:
    print(nm, "rung2", gap([r for r in U if r["s"] == "yes" and f(r) and r["gdate"] in pdates and r["rung"] == 2]))
    print(nm, "rung4+", gap([r for r in U if r["s"] == "yes" and f(r) and r["gdate"] in pdates and (r["rung"] or 0) >= 4]))
print("== by date, unique YES (all series)")
for d in sorted({r["gdate"] for r in U if r["gdate"] >= "2026-12-01"}):
    print(d, gap([r for r in U if r["s"] == "yes" and r["gdate"] == d]))

# ---------- assists-only losing tickets ----------
byc = collections.defaultdict(list)
for r in L:
    byc[r["combo"]].append(r)
print("== tickets lost only to assists misses")
tot_st = tot_pay = 0
for c, legs in byc.items():
    t = T[c]
    am = [r for r in legs if r["o"] == "miss"]
    if t["nmiss"] > 0 and len(am) == t["nmiss"]:
        f = F.get(c, {})
        st = f.get("stake") or t.get("stake") or t.get("stake_from_pnl")
        mu = f.get("mult")
        print(t["maxd"], c[-12:], "legs", t["n"], "misses", t["nmiss"], "stake", st, "mult", mu and round(mu, 2), "tag", t.get("tag"),
              [(r["t"].split("-")[-2] + "-" + r["t"].split("-")[-1], r["s"], r["ask"], r["cls"], r.get("r_ast", r.get("actual"))) for r in am])
        if st and mu:
            tot_st += st; tot_pay += st * mu
print("assists-only losers: stake with known mult", round(tot_st, 2), "gross payout if all assists legs had hit", round(tot_pay, 2))
print("== one-miss tickets where the miss was an assists leg")
for c, legs in byc.items():
    t = T[c]
    am = [r for r in legs if r["o"] == "miss"]
    if t["nmiss"] == 1 and len(am) == 1:
        r = am[0]; f = F.get(c, {})
        print(t["maxd"], c[-12:], "legs", t["n"], "stake", f.get("stake"), "mult", f.get("mult") and round(f["mult"], 2),
              r["t"], r["s"], r["ask"], r["cls"], "fl", [k for k, v in r["fl"].items() if v], "real", r.get("r_ast", r.get("actual")), r.get("mech"))

# ---------- ticket size arithmetic ----------
print("== ticket size vs joint ask")
rows = []
for c, t in T.items():
    if not t["has_ast"]:
        continue
    asks = [x["ask"] for x in t["legs"] if x["ask"]]
    if len(asks) < t["n"] * 0.9:
        continue
    pj = 1.0
    for a in asks:
        pj *= a
    rows.append((t["n"], pj, t["nmiss"] == 0))
for lo, hi in ((1, 8), (8, 16), (16, 30), (30, 60), (60, 999)):
    rr = [x for x in rows if lo <= x[0] < hi]
    if rr:
        print(f"legs {lo}-{hi-1}: tickets {len(rr)} mean joint ask {sum(x[1] for x in rr)/len(rr):.4f} expected wins {sum(x[1] for x in rr):.2f} actual wins {sum(x[2] for x in rr)}")

# ---------- walk-forward haircut on unique legs ----------
print("== walk-forward: Brier of ask vs ask + flag haircut learned on earlier dates (shrink n/(n+40))")
G = sorted([r for r in U if r["o"] in ("hit", "miss") and r["ask"] is not None], key=lambda r: r["gdate"])
dates = sorted({r["gdate"] for r in G})
for fl in ["PROT_U96", "WEAK_CUSH", "PA_THIN", "LOW_A2P", "LOST_TGT", "WIN_RATE", "STD_YES"]:
    b0 = b1 = 0.0; n = 0; nf = 0
    cal = []
    for d in dates:
        past = [r for r in G if r["gdate"] < d and r["fl"][fl]]
        hc = 0.0
        if past:
            g = sum((r["o"] == "hit") - r["ask"] for r in past) / len(past)
            hc = g * len(past) / (len(past) + 40)
        for r in G:
            if r["gdate"] != d:
                continue
            y = 1.0 if r["o"] == "hit" else 0.0
            p0 = r["ask"]
            p1 = min(0.995, max(0.005, p0 + hc)) if r["fl"][fl] else p0
            b0 += (y - p0) ** 2; b1 += (y - p1) ** 2; n += 1
            nf += r["fl"][fl]
    print(f"{fl:10s} n={n} flagged={nf} Brier ask={b0/n:.4f} adj={b1/n:.4f} diff={1e4*(b1-b0)/n:+.1f}e-4")

# calibration of the ask on unique placed legs
print("== calibration of the ask (unique placed assists legs)")
for lo, hi in ((0, .8), (.8, .85), (.85, .9), (.9, .93), (.93, .96), (.96, 1.01)):
    rr = [r for r in G if lo <= r["ask"] < hi]
    if rr:
        y = sum(r["o"] == "hit" for r in rr) / len(rr); a = sum(r["ask"] for r in rr) / len(rr)
        b = sum(((r["o"] == "hit") - r["ask"]) ** 2 for r in rr) / len(rr)
        print(f"ask {lo}-{hi}: n={len(rr)} hit={y:.3f} ask={a:.3f} brier={b:.4f}")

# ---------- replacement pool: CORE/THIN YES quotes 0.90+ tight, from the CLA-140 quote panel ----------
print("== switch-player pool on quote panel (legs140, Dec 3-25): YES 0.90+ under 5c wide, by class")
Q = [json.loads(l) for l in open(R + "CLA-140_scripts/legs140.jsonl")]


def qcls(q):
    m, k = q.get("m20"), q["k"]
    if m is None:
        return "UNVERIFIED"
    if (k == 2 and m >= 5) or (k == 4 and m >= 7.5):
        return "CORE"
    if (k == 2 and 4 <= m < 5) or (k == 4 and 6 <= m < 7.5) or (k == 6 and m >= 9):
        return "THIN"
    return "BARE"


for c in ("CORE", "THIN", "BARE", "UNVERIFIED"):
    for half, f in (("Dec3-15", lambda q: q["sd"] <= "2026-12-15"), ("Dec16-25", lambda q: q["sd"] > "2026-12-15")):
        rr = [q for q in Q if q["side"] == "yes" and q["ask"] >= 0.90 and q.get("bid") is not None and q["ask"] - q["bid"] < 0.05 and qcls(q) == c and f(q)]
        if rr:
            y = sum(q["hit"] for q in rr) / len(rr); a = sum(q["ask"] for q in rr) / len(rr)
            print(f"{c:10s} {half}: n={len(rr)} hit={y:.3f} ask={a:.3f} gap={100*(y-a):+.1f}")
# passed winners: cold conversion (luck20 <= -0.5) YES floors vs rest on the quote panel
print("== quote panel: YES floors by 20-game conversion luck (CLA-140 luck20), all asks, tight")
for nm, f in (("cold<=-0.5", lambda q: q.get("luck20") is not None and q["luck20"] <= -0.5), ("mid", lambda q: q.get("luck20") is not None and -0.5 < q["luck20"] < 0.5), ("hot>=0.5", lambda q: q.get("luck20") is not None and q["luck20"] >= 0.5)):
    for lo, hi in ((0, 0.9), (0.9, 1.01)):
        rr = [q for q in Q if q["side"] == "yes" and q.get("bid") is not None and q["ask"] - q["bid"] < 0.05 and lo <= q["ask"] < hi and f(q)]
        if rr:
            y = sum(q["hit"] for q in rr) / len(rr); a = sum((q["ask"] + q["bid"]) / 2 for q in rr) / len(rr)
            print(f"{nm:10s} ask {lo}-{hi}: n={len(rr)} hit={y:.3f} mid={a:.3f} gap={100*(y-a):+.1f}")
