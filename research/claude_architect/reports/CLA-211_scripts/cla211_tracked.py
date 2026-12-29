#!/usr/bin/env python3
"""CLA-211 follow-through on CLA-178: tracked-quote panel analyses (read-only, JSONL inputs only).

Run:  python3 -I CLA-211_scripts/cla211_tracked.py   (from research/claude_architect/reports)
"""
import json, math, collections, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"


def cse(rows, val, key="d"):
    n = len(rows)
    tot = collections.defaultdict(float)
    cnt = collections.Counter()
    for r in rows:
        tot[r[key]] += val(r)
        cnt[r[key]] += 1
    e = sum(tot.values()) / n
    D = len(tot)
    se = math.sqrt(D / (D - 1) * sum((tot[c] - e * cnt[c]) ** 2 for c in tot)) / n if D > 1 else float("nan")
    return e, se, n, D


def tw(d):
    return "TW1 Dec03-10" if d <= "2026-12-10" else "TW2 Dec11-17" if d <= "2026-12-17" else "TW3 Dec18-25"


P = []
for ln in open(R + "CLA-182_scripts/panel.jsonl"):
    r = json.loads(ln)
    if r["a"] is None or not (0 < r["a"] < 1):
        continue
    b = r.get("b") or 0
    r["hasbid"] = b > 0
    r["mid"] = (r["a"] + b) / 2 if b > 0 else r["a"]
    r["w"] = r["a"] - b if b > 0 else None
    r["kap"] = math.log(r["mid"]) / math.log(r["a"]) if b > 0 else None
    tk = r["l"].split(":")[0]
    parts = tk.split("-")
    r["tk"] = tk
    r["u"] = parts[2] if len(parts) >= 4 else "T"
    try:
        r["thr"] = float(parts[3]) if len(parts) >= 4 else None
    except ValueError:
        r["thr"] = None
    r["f"] = tw(r["d"])
    P.append(r)
print("panel legs", len(P), "dates", len({r["d"] for r in P}), collections.Counter(r["s"] for r in P), collections.Counter(r["cls"] for r in P).most_common(8))
IB = [r for r in P if 0.845 <= r["a"] <= 0.995]


def status(r):
    if r["a"] >= 0.975:
        return "PAD_HIGH (ask 98c+)"
    if r["kap"] is None:
        return "NO_BID"
    if r["kap"] > 1.25:
        return "KAPPA_HIGH only"
    return "OK"


for r in IB:
    r["st"] = status(r)


def row(label, S):
    if len(S) < 5:
        print(f"{label:44s} n={len(S)}")
        return
    n = len(S)
    ea, sa, _, D = cse(S, lambda r: r["y"] - r["a"])
    em, sm, _, _ = cse(S, lambda r: r["y"] - r["mid"])
    ev, sev, _, _ = cse(S, lambda r: r["y"] / r["a"])
    ask = sum(r["a"] for r in S) / n
    mid = sum(r["mid"] for r in S) / n
    hit = sum(r["y"] for r in S) / n
    pred = math.log(mid) / math.log(ask)
    real = math.log(hit) / math.log(ask) if 0 < hit < 1 else float("nan")
    print(f"{label:44s} n={n:5d} D={D:2d} ask={ask*100:5.1f} mid={mid*100:5.1f} hit={hit*100:5.1f} hit-ask={ea*100:+5.1f}({sa*100:.1f}) "
          f"hit-mid={em*100:+5.1f}({sm*100:.1f}) EVmult={ev:.3f}({sev:.3f}) kappa pred={pred:.2f} real={real:.2f}")


print("\n== T1 cost-ratio flags on tracked in-band legs (ask 85-99c), thresholds frozen from CLA-178")
for st in ["OK", "KAPPA_HIGH only", "PAD_HIGH (ask 98c+)", "NO_BID"]:
    row(st, [r for r in IB if r["st"] == st])
    for f in ["TW1 Dec03-10", "TW2 Dec11-17", "TW3 Dec18-25"]:
        row("   " + f, [r for r in IB if r["st"] == st and r["f"] == f])
print("-- by sport / class, all dates")
for sp in ["nba", "nhl", "ncaab"]:
    for st in ["OK", "KAPPA_HIGH only", "PAD_HIGH (ask 98c+)"]:
        row(sp + " " + st, [r for r in IB if r["st"] == st and r["s"] == sp])
for c in ["floor", "ceil"]:
    for st in ["OK", "KAPPA_HIGH only", "PAD_HIGH (ask 98c+)"]:
        row(c + " " + st, [r for r in IB if r["st"] == st and r["cls"] == c])
print("-- kappa cut sensitivity (legs with a bid, ask 85-97c): EV multiple of legs above the cut, by fold")
for cut in [1.10, 1.15, 1.25, 1.40, 1.60]:
    for f in ["TW1 Dec03-10", "TW2 Dec11-17", "TW3 Dec18-25"]:
        row(f"kappa>{cut:.2f} {f}", [r for r in IB if r["kap"] is not None and r["a"] < 0.975 and r["kap"] > cut and r["f"] == f])
print("-- width alone (ask 85-97c)")
for lo, hi in [(0, 0.015), (0.015, 0.025), (0.025, 0.045), (0.045, 1)]:
    row(f"width {lo:.3f}-{hi:.3f}", [r for r in IB if r["w"] is not None and r["a"] < 0.975 and lo <= r["w"] < hi])

print("\n== T1b walk-forward Brier (test = 6th date onward): ask, mid, ask+flag offset, mid+flag offset")


def clip(p):
    return min(0.995, max(0.5, p))


cells = collections.defaultdict(lambda: [0.0, 0])
bd = collections.defaultdict(list)
for r in IB:
    bd[r["d"]].append(r)
dates = sorted(bd)
for d in dates:
    for r in bd[d]:
        ca = cells[("a", r["st"])]
        cm = cells[("m", r["st"])]
        r["pa"] = clip(r["a"] + ca[0] / (ca[1] + 200))
        r["pm"] = clip(r["mid"] + cm[0] / (cm[1] + 200))
    for r in bd[d]:
        cells[("a", r["st"])][0] += r["y"] - r["a"]
        cells[("a", r["st"])][1] += 1
        cells[("m", r["st"])][0] += r["y"] - r["mid"]
        cells[("m", r["st"])][1] += 1
TEST = [r for r in IB if r["d"] >= dates[5]]


def wf(label, S):
    if len(S) < 50:
        return
    n = len(S)
    b0 = sum((r["y"] - r["a"]) ** 2 for r in S) / n
    out = [f"{label:30s} n={n:5d} D={len({r['d'] for r in S}):2d} ask={b0:.4f}"]
    for nm, pf in [("mid", lambda r: r["mid"]), ("ask+flag", lambda r: r["pa"]), ("mid+flag", lambda r: r["pm"])]:
        e, se, _, _ = cse(S, lambda r: (r["y"] - pf(r)) ** 2 - (r["y"] - r["a"]) ** 2)
        out.append(f"{nm}={b0+e:.4f} d={e:+.5f}({se:.5f})")
    e, se, _, _ = cse(S, lambda r: (r["y"] - r["pm"]) ** 2 - (r["y"] - r["mid"]) ** 2)
    out.append(f"mid+flag vs mid d={e:+.5f}({se:.5f})")
    print("  ".join(out))


wf("in band 85-99", TEST)
wf("ask 90-99", [r for r in TEST if r["a"] >= 0.895])
wf("YES floors 90-99 (std series)", [r for r in TEST if r["a"] >= 0.895 and r["cls"] == "floor"])
wf("NO ceilings 90-99", [r for r in TEST if r["a"] >= 0.895 and r["cls"] == "ceil"])
wf("NCAAB lines 90-99", [r for r in TEST if r["a"] >= 0.895 and r["s"] == "ncaab"])
wf("NCAAB totals/spreads 85-99", [r for r in TEST if r["s"] == "ncaab" and r["m"] in ("total", "spread", "totals", "spreads")])
for st in ["OK", "KAPPA_HIGH only", "PAD_HIGH (ask 98c+)"]:
    wf(st, [r for r in TEST if r["st"] == st])
print("ncaab markets:", collections.Counter(r["m"] for r in IB if r["s"] == "ncaab"))

print("\n== T2 ask bands on tracked legs (R1 floor), by fold")
for lo, hi in [(0.795, 0.845), (0.845, 0.895), (0.895, 0.945), (0.945, 0.975), (0.975, 0.995)]:
    row(f"ask {lo+0.005:.2f}-{hi-0.005:.2f}", [r for r in P if lo <= r["a"] < hi])
    for f in ["TW1 Dec03-10", "TW2 Dec11-17", "TW3 Dec18-25"]:
        row("   " + f, [r for r in P if lo <= r["a"] < hi and r["f"] == f])
for c in ["floor", "ceil"]:
    for lo, hi in [(0.795, 0.845), (0.845, 0.895), (0.895, 0.945), (0.945, 0.995)]:
        row(f"{c} ask {lo+0.005:.2f}-{hi-0.005:.2f}", [r for r in P if lo <= r["a"] < hi and r["cls"] == c])

print("\n== T3 same-player pair structure, tracked in-band legs with a bid (residual = y - mid)")
PL = [r for r in IB if r["u"] != "T" and r["hasbid"]]
byu = collections.defaultdict(list)
for r in PL:
    byu[(r["g"], r["u"])].append(r)
pairs = collections.defaultdict(list)
for G in byu.values():
    for i in range(len(G)):
        for j in range(i + 1, len(G)):
            a, b = G[i], G[j]
            ss = a["m"] == b["m"]
            typ = ("same stat" if ss else "diff stat") + ", " + (("both " + a["sd"]) if a["sd"] == b["sd"] else "yes+no")
            if ss and a["sd"] == b["sd"]:
                exact = min(a["mid"], b["mid"])
            elif ss:
                exact = max(0.0, a["mid"] + b["mid"] - 1)
            else:
                exact = None
            pairs[typ].append({"d": a["d"], "rr": (a["y"] - a["mid"]) * (b["y"] - b["mid"]), "both": a["y"] * b["y"],
                               "pm": a["mid"] * b["mid"], "pa": a["a"] * b["a"], "ex": exact,
                               "v": ((a["y"] - a["mid"]) ** 2 + (b["y"] - b["mid"]) ** 2) / 2})
# same game, different player (sampled exactly through group sums)
byg = collections.defaultdict(list)
for r in PL:
    byg[r["g"]].append(r)
gp = []
for g, G in byg.items():
    s = sum(r["y"] - r["mid"] for r in G)
    q = sum((r["y"] - r["mid"]) ** 2 for r in G)
    us = collections.defaultdict(float)
    un = collections.Counter()
    for r in G:
        us[r["u"]] += r["y"] - r["mid"]
        un[r["u"]] += 1
    cross = (s * s - sum(v * v for v in us.values())) / 2
    npair = (len(G) ** 2 - sum(v * v for v in un.values())) / 2
    gp.append({"d": G[0]["d"], "cross": cross, "np": npair, "q": q, "n": len(G)})
tc = collections.defaultdict(lambda: [0.0, 0.0])
for x in gp:
    tc[x["d"]][0] += x["cross"]
    tc[x["d"]][1] += x["np"]
NP = sum(v[1] for v in tc.values())
cov = sum(v[0] for v in tc.values()) / NP
var = sum(x["q"] for x in gp) / sum(x["n"] for x in gp)
D = len(tc)
se = math.sqrt(D / (D - 1) * sum((v[0] - cov * v[1]) ** 2 for v in tc.values())) / NP
print(f"same game, different player    pairs={int(NP):7d} D={D} corr={cov/var:+.4f} se={se/var:.4f}")
for typ, L in sorted(pairs.items()):
    n = len(L)
    c, se, _, D = cse(L, lambda r: r["rr"])
    v = sum(r["v"] for r in L) / n
    j = sum(r["both"] for r in L) / n
    dm, sdm, _, _ = cse(L, lambda r: r["both"] - r["pm"])
    da, sda, _, _ = cse(L, lambda r: r["both"] - r["pa"])
    s = (f"{typ:26s} pairs={n:6d} D={D:2d} corr={c/v:+.3f}({se/v:.3f}) joint={j*100:5.1f} prod_mid={sum(r['pm'] for r in L)/n*100:5.1f} "
         f"joint-prod_mid={dm*100:+5.1f}({sdm*100:.1f}) prod_ask={sum(r['pa'] for r in L)/n*100:5.1f} joint-prod_ask={da*100:+5.1f}({sda*100:.1f})")
    if L[0]["ex"] is not None:
        de, sde, _, _ = cse(L, lambda r: r["both"] - r["ex"])
        b_ex = sum((r["both"] - r["ex"]) ** 2 for r in L) / n
        b_pm = sum((r["both"] - r["pm"]) ** 2 for r in L) / n
        s += f" exact={sum(r['ex'] for r in L)/n*100:5.1f} joint-exact={de*100:+5.1f}({sde*100:.1f}) brier exact={b_ex:.4f} prod={b_pm:.4f}"
    print(s)
    for f in ["TW1 Dec03-10", "TW2 Dec11-17", "TW3 Dec18-25"]:
        S = [r for r in L if tw(r["d"]) == f]
        if len(S) > 20:
            dm2, sd2, _, _ = cse(S, lambda r: r["both"] - r["pm"])
            c2, se2, _, _ = cse(S, lambda r: r["rr"])
            v2 = sum(r["v"] for r in S) / len(S)
            print(f"      {f} pairs={len(S):6d} corr={c2/v2:+.3f}({se2/v2:.3f}) joint-prod_mid={dm2*100:+5.1f}({sd2*100:.1f})")

print("\n== T4 Dec 26 NHL points holdout (tracker quotes after the CLA-178 panel ended)")
H = []
for ln in open(R + "CLA-197_scripts/nhl_dec26.jsonl"):
    r = json.loads(ln)
    if r.get("y") is None or r.get("ask") is None or not (0 < r["ask"] < 1):
        continue
    b = r.get("bid") or 0
    x = {"d": r["leg"].split("-")[1][:7] + r["leg"].split("-")[1][7:], "a": r["ask"], "y": r["y"], "mid": (r["ask"] + b) / 2 if b > 0 else r["ask"],
         "kap": (math.log((r["ask"] + b) / 2) / math.log(r["ask"]) if b > 0 else None), "sd": r["sd"]}
    x["st"] = status(x)
    H.append(x)
print("graded Dec 26 NHL legs", len(H), "games", len({x["d"] for x in H}), collections.Counter(x["sd"] for x in H))
HI = [x for x in H if 0.845 <= x["a"] <= 0.995]
for st in ["OK", "KAPPA_HIGH only", "PAD_HIGH (ask 98c+)"]:
    row("Dec26 NHL " + st, [x for x in HI if x["st"] == st])
row("Dec26 NHL in band all", HI)
row("Dec26 NHL below band", [x for x in H if x["a"] < 0.845])
row("NHL Dec3-21 panel OK", [r for r in IB if r["s"] == "nhl" and r["st"] == "OK"])
row("NHL Dec3-21 panel flagged", [r for r in IB if r["s"] == "nhl" and r["st"] in ("KAPPA_HIGH only", "PAD_HIGH (ask 98c+)")])

print("\n== T5 ticket replay with tracker mids at placement (in-band legs that have a tracker mid)")
ps = {}
for ln in open(R + "CLA-182_scripts/placed_status.jsonl"):
    r = json.loads(ln)
    if r.get("tmid") is not None and (r.get("hz_m") is None or r["hz_m"] > 0):
        ps[(r["tk"], r["sd"], r["d"])] = r["tmid"]
ps2 = {}
for (tk, sd, d), v in ps.items():
    ps2.setdefault((tk, sd), v)
CORE = {"nba", "nhl", "nfl", "cbb", "cfb", "mlb"}
by = collections.defaultdict(dict)
bad = set()
for ln in open(R + "CLA-175_scripts/tl.jsonl"):
    r = json.loads(ln)
    if r["sp"] not in CORE or r["a"] is None:
        bad.add(r["tk"])
        continue
    by[r["tk"]][(r["m"], r["s"])] = r
uniq = {}
for tk, L in by.items():
    if tk in bad:
        continue
    K = [x for x in L.values() if 0.845 <= x["a"] < 0.975 and (x["m"], x["s"]) in ps2 and 0 < ps2[(x["m"], x["s"])] < 1]
    if len(K) < 2:
        continue
    key = ",".join(sorted(x["m"] + x["s"] for x in K))
    if key in uniq:
        continue
    pa = pm = 1.0
    for x in K:
        pa *= x["a"]
        pm *= min(x["a"], ps2[(x["m"], x["s"])])
    uniq[key] = {"slate": K[0]["ld"], "n": len(K), "pa": pa, "pm": pm, "y": int(all(x["y"] == 1 for x in K)),
                 "prot": sum(1 for x in K if x["cls"] == "PROT_YES")}
U = list(uniq.values())
for lab, S in [("all", U), ("no protected leg", [r for r in U if r["prot"] == 0]), ("Dec 15+", [r for r in U if r["slate"] >= "2026-12-15"]),
               ("up to 10 legs", [r for r in U if r["n"] <= 10]), ("11+ legs", [r for r in U if r["n"] > 10])]:
    if len(S) < 5:
        continue
    n = len(S)
    ea, sa, _, D = cse(S, lambda r: r["y"] - r["pa"], "slate")
    em, sm, _, _ = cse(S, lambda r: r["y"] - r["pm"], "slate")
    eb, sb, _, _ = cse(S, lambda r: (r["y"] - r["pm"]) ** 2 - (r["y"] - r["pa"]) ** 2, "slate")
    print(f"{lab:18s} leg sets={n:3d} slates={D:2d} legs={sum(r['n'] for r in S)/n:5.1f} wins={sum(r['y'] for r in S):3d} exp_ask={sum(r['pa'] for r in S):6.1f} "
          f"exp_mid={sum(r['pm'] for r in S):6.1f} diff_ask={ea*100:+5.1f}({sa*100:.1f}) diff_mid={em*100:+5.1f}({sm*100:.1f}) "
          f"brier ask={sum((r['y']-r['pa'])**2 for r in S)/n:.4f} mid={sum((r['y']-r['pm'])**2 for r in S)/n:.4f} d={eb:+.5f}({sb:.5f})")

print("\n== T6 Dabble 16-leg slips: same-player pairs on one slip")
dp = {}
nslip = 0
for ln in open(R + "CLA-111_scripts/wf_slips.jsonl"):
    s = json.loads(ln)
    L = [l for l in s["legs"] if l.get("y") is not None and l.get("player")]
    if len(s["legs"]) != 16:
        continue
    nslip += 1
    for i in range(len(L)):
        for j in range(i + 1, len(L)):
            a, b = L[i], L[j]
            if a["player"] == b["player"] and a.get("ev") == b.get("ev"):
                k = tuple(sorted([a["k"], b["k"]]))
                pa_ = a.get("p") or a.get("pl") or a.get("pm")
                pb_ = b.get("p") or b.get("pl") or b.get("pm")
                dp[k] = {"d": s["date"], "both": a["y"] * b["y"], "pp": (pa_ * pb_) if pa_ and pb_ else None,
                         "typ": ("same stat" if a["stat"] == b["stat"] else "diff stat") + " " + ("same side" if a["side"] == b["side"] else "opp side")}
print("16-leg slips", nslip, "unique same-player pairs", len(dp))
for typ in sorted({v["typ"] for v in dp.values()}):
    S = [v for v in dp.values() if v["typ"] == typ and v["pp"] is not None]
    if S:
        e, se, n, D = cse(S, lambda r: r["both"] - r["pp"])
        print(f"  {typ:22s} pairs={n:3d} D={D:2d} joint={sum(r['both'] for r in S)/n*100:5.1f} product={sum(r['pp'] for r in S)/n*100:5.1f} diff={e*100:+5.1f}({se*100:.1f})")

print("\n== T7 accrual per date (for the promotion scoreboard)")
c = collections.Counter()
for r in IB:
    c[(r["d"], r["st"])] += 1
ds = sorted({r["d"] for r in IB})
for st in ["OK", "KAPPA_HIGH only", "PAD_HIGH (ask 98c+)"]:
    v = sorted(c[(d, st)] for d in ds)
    print(f"  tracked {st:22s} per date: median={v[len(v)//2]} min={v[0]} max={v[-1]} total={sum(v)} dates={len(ds)}")
for typ, L in sorted(pairs.items()):
    print(f"  pairs {typ:26s} per date median={sorted(collections.Counter(r['d'] for r in L).values())[len({r['d'] for r in L})//2]}")
