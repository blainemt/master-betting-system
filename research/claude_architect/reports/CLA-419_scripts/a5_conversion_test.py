"""CLA-419 analysis 5: the one topic-specific lead — assists per potential assist (conversion) terciles.

Feature: conv = r36 / pa36 (= assists / potential-assist twin over the last 20 games on disk; strictly prior).
Low conv = high PA/AST = many potential assists that teammates missed.
Cut points are fixed on the Dec 3-15 quote half and applied unchanged to Dec 16-25 and to placed legs.
Tests: quote panel YES 0.90+ and NO 0.90+ (tight, gap vs mid, SE clustered by date), halves, placed unique legs,
logistic-free walk-forward haircut Brier. Also blowout context of Dec 21 PROT misses and Dabble by date.
"""
import json, os, collections, math
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
R = "/workspace/master-betting/research/claude_architect/reports/"
Q = [json.loads(l) for l in open(R + "CLA-140_scripts/legs140.jsonl")]
Q = [q for q in Q if q.get("bid") is not None and q["ask"] - q["bid"] < 0.05 and q.get("pa36") and q.get("r36")]
for q in Q:
    q["conv"] = q["r36"] / q["pa36"]
    q["mid"] = (q["ask"] + q["bid"]) / 2


def g(rows, y="hit", p="mid", key="sd"):
    n = len(rows)
    if n == 0:
        return "n=0"
    e = [r[y] - r[p] for r in rows]
    m = sum(e) / n
    cl = collections.defaultdict(float)
    for r, x in zip(rows, e):
        cl[r[key]] += x - m
    G = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * G / max(G - 1, 1)) / n
    return f"n={n:4d} hit={sum(r[y] for r in rows)/n:.3f} p={sum(r[p] for r in rows)/n:.3f} gap={100*m:+.1f}±{100*se:.1f} G={G}"


fit = sorted(q["conv"] for q in Q if q["sd"] <= "2026-12-15")
c1, c2 = fit[len(fit) // 3], fit[2 * len(fit) // 3]
print("conv cut points (Dec 3-15 quotes, all sides/asks):", round(c1, 4), round(c2, 4))
terc = lambda c: "low" if c <= c1 else ("mid" if c <= c2 else "high")
for side in ("yes", "no"):
    for half, f in (("Dec3-15", lambda q: q["sd"] <= "2026-12-15"), ("Dec16-25", lambda q: q["sd"] > "2026-12-15"), ("all", lambda q: True)):
        for t in ("low", "mid", "high"):
            rr = [q for q in Q if q["side"] == side and q["ask"] >= 0.90 and f(q) and terc(q["conv"]) == t]
            print(f"{side:3s} 0.90+ {half:8s} conv {t:4s}", g(rr))
# also all asks YES floors (rung <= m20-1)
print("-- YES all asks, rung <= m20 - 1 (floors)")
for t in ("low", "mid", "high"):
    rr = [q for q in Q if q["side"] == "yes" and q.get("m20") and q["k"] <= q["m20"] - 1 and terc(q["conv"]) == t]
    print(f"conv {t}", g(rr))
# player-level dependence: how many players in the YES 0.90+ low tercile
rr = [q for q in Q if q["side"] == "yes" and q["ask"] >= 0.90 and terc(q["conv"]) == "low"]
print("low-conv YES 0.90+ players", len({q["player"] for q in rr}), "by-player clustered:", g(rr, key="player"))

# placed unique legs with own twin conv20
L = [json.loads(l) for l in open(OUT + "ast_legs_flagged.jsonl")]
u = {}
for r in L:
    u.setdefault(r["t"] + "|" + r["s"], r)
P = []
for r in u.values():
    if r["o"] in ("hit", "miss") and r["ask"] is not None and r.get("f_conv20"):
        P.append({"hit": 1.0 if r["o"] == "hit" else 0.0, "ask": r["ask"], "sd": r["gdate"], "conv": r["f_conv20"], "s": r["s"], "prot": r["prot"]})
print("-- placed unique legs (own conv20 from the same twin definition), gap vs ask")
for side in ("yes", "no"):
    for t in ("low", "mid", "high"):
        rr = [p for p in P if p["s"] == side and p["ask"] >= 0.90 and terc(p["conv"]) == t]
        print(f"placed {side} 0.90+ conv {t}", g(rr, p="ask"))
for t in ("low", "mid", "high"):
    rr = [p for p in P if p["s"] == "yes" and p["prot"] and terc(p["conv"]) == t]
    print(f"placed PROT YES all asks conv {t}", g(rr, p="ask"))
# check own conv20 vs CLA-140 conv on matched rows (definition agreement)
both = [(r["f_conv20"], r["t_conv20"]) for r in u.values() if r.get("f_conv20") and r.get("t_conv20")]
if both:
    import statistics
    mx = statistics.mean(a for a, _ in both); my = statistics.mean(b for _, b in both)
    cov = sum((a - mx) * (b - my) for a, b in both); va = sum((a - mx) ** 2 for a, _ in both); vb = sum((b - my) ** 2 for _, b in both)
    print("own conv20 vs CLA-140 conv20: n", len(both), "r", round(cov / math.sqrt(va * vb), 3))

# walk-forward haircut on quote panel YES 0.90+: haircut for low tercile learned on earlier dates
QY = sorted([q for q in Q if q["side"] == "yes" and q["ask"] >= 0.90], key=lambda q: q["sd"])
dates = sorted({q["sd"] for q in QY})
b0 = b1 = 0; n = 0
for d in dates:
    past = [q for q in QY if q["sd"] < d and terc(q["conv"]) == "low"]
    hc = 0
    if past:
        hc = (sum(q["hit"] - q["mid"] for q in past) / len(past)) * len(past) / (len(past) + 40)
    for q in QY:
        if q["sd"] != d:
            continue
        p0 = q["mid"]; p1 = min(0.995, max(0.005, p0 + hc)) if terc(q["conv"]) == "low" else p0
        b0 += (q["hit"] - p0) ** 2; b1 += (q["hit"] - p1) ** 2; n += 1
print(f"walk-forward low-conv haircut, quote YES 0.90+: n={n} Brier mid={b0/n:.4f} adj={b1/n:.4f} diff={1e4*(b1-b0)/n:+.1f}e-4")
b0 = b1 = 0; n = 0
for d in dates:
    past = [q for q in QY if q["sd"] < d and terc(q["conv"]) == "high"]
    hc = (sum(q["hit"] - q["mid"] for q in past) / len(past)) * len(past) / (len(past) + 40) if past else 0
    for q in QY:
        if q["sd"] != d:
            continue
        p0 = q["mid"]; p1 = min(0.995, max(0.005, p0 + hc)) if terc(q["conv"]) == "high" else p0
        b0 += (q["hit"] - p0) ** 2; b1 += (q["hit"] - p1) ** 2; n += 1
print(f"walk-forward high-conv bonus, quote YES 0.90+: n={n} Brier mid={b0/n:.4f} adj={b1/n:.4f} diff={1e4*(b1-b0)/n:+.1f}e-4")

# Dec 21 / PROT misses: blowout margin from ledger
print("-- game margin (ledger) for PROT YES unique legs by outcome")
for o in ("hit", "miss"):
    ms = [r["margin_abs"] for r in u.values() if r["s"] == "yes" and r["prot"] and r["o"] == o and r.get("margin_abs") is not None]
    if ms:
        print(o, "n", len(ms), "mean |margin|", round(sum(ms) / len(ms), 1), "share >=15", round(sum(m >= 15 for m in ms) / len(ms), 2))
# Dabble assists by date clusters
D = [json.loads(l) for l in open(R + "CLA-088_scripts/legs_u.jsonl")]
A = [d for d in D if d.get("lg") == "nba" and (d.get("stat") or "") == "assists" and d.get("hit") is not None and d.get("pf") is not None]
for side in ("less", "more"):
    rr = [{"hit": float(d["hit"]), "p": d["pf"], "sd": d["date"]} for d in A if d["side"] == side]
    print("Dabble assists", side, g(rr, p="p"))
    rr2 = [x for x in rr if x["sd"] >= "2026-11-07"]
    print("Dabble assists", side, "from Nov 7", g(rr2, p="p"))
