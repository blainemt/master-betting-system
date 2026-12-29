"""CLA-419 analysis 4: missed PROT YES legs in detail, PROT-only class contrast, December dollar view,
luck terciles on the quote panel, and Dabble assists legs."""
import json, os, collections, math
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
R = "/workspace/master-betting/research/claude_architect/reports/"
L = [json.loads(l) for l in open(OUT + "ast_legs_flagged.jsonl")]
T = {json.loads(l)["combo"]: json.loads(l) for l in open(OUT + "tickets.jsonl")}
F = json.load(open(OUT + "fills_slim.json"))
UL = {json.loads(l)["t"] + "|" + json.loads(l)["s"]: json.loads(l) for l in open(OUT + "unique_legs.jsonl")}
cnt = collections.Counter(r["t"] + "|" + r["s"] for r in L)
uniq = {}
for r in L:
    uniq.setdefault(r["t"] + "|" + r["s"], r)
U = list(uniq.values())
for r in U:
    r["nslots"] = cnt[r["t"] + "|" + r["s"]]
    r["mech"] = UL[r["t"] + "|" + r["s"]].get("mech")


def gap(rows, key=lambda r: r["gdate"]):
    g = [r for r in rows if r["o"] in ("hit", "miss") and r["ask"] is not None]
    n = len(g)
    if not n:
        return (0, 0, 0, 0, 0)
    e = [(r["o"] == "hit") - r["ask"] for r in g]
    m = sum(e) / n
    cl = collections.defaultdict(float)
    for r, x in zip(g, e):
        cl[key(r)] += x - m
    G = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * G / max(G - 1, 1)) / n
    return (n, sum(r["o"] == "hit" for r in g) / n, sum(r["ask"] for r in g) / n, 100 * m, 100 * se)


def pr(nm, g):
    print(f"{nm:44s} n={g[0]:3d} hit={g[1]:.3f} ask={g[2]:.3f} gap={g[3]:+.1f}±{g[4]:.1f}")


print("== missed PROT YES unique legs")
for r in sorted([r for r in U if r["s"] == "yes" and r["prot"] and r["o"] == "miss"], key=lambda r: (r["gdate"], -r["nslots"])):
    f = lambda x: None if x is None else round(x, 2)
    print(r["gdate"], r["t"].split("-")[2], "rung", r["rung"], "ask", r["ask"], "slots", r["nslots"], "cls", r["cls"], "m20", f(r.get("f_m20")),
          "n20", r.get("f_n20"), "min20", f(r.get("f_min20")), "pa20", f(r.get("f_pa20")), "a2p", f(r.get("f_a2p_box")), "tos", f(r.get("t_tos")),
          "win", f(sum(a >= (r["rung"] or 0) for a in r.get("f_w_ast") or [0]) / max(1, len(r.get("f_w_ast") or []))),
          "real", r.get("r_ast", r.get("actual")), "min", r.get("r_min", r.get("minutes")), "mech", r["mech"])
print("== PROT YES: weak vs strong cushion")
P = [r for r in U if r["s"] == "yes" and r["prot"]]
pr("PROT CORE+THIN", gap([r for r in P if r["cls"] in ("CORE", "THIN")]))
pr("PROT BARE+UNVERIFIED", gap([r for r in P if r["cls"] in ("BARE", "UNVERIFIED")]))
pr("PROT CORE+THIN ask>=0.90", gap([r for r in P if r["cls"] in ("CORE", "THIN") and r["ask"] and r["ask"] >= 0.9]))
pr("PROT BARE+UNV ask>=0.90", gap([r for r in P if r["cls"] in ("BARE", "UNVERIFIED") and r["ask"] and r["ask"] >= 0.9]))
pr("PROT weak ask>=0.90 Dec26 only", gap([r for r in P if r["cls"] in ("BARE", "UNVERIFIED") and r["ask"] and r["ask"] >= 0.9 and r["gdate"] == "2026-12-26"]))
pr("PROT strong ask>=0.90 Dec26 only", gap([r for r in P if r["cls"] in ("CORE", "THIN") and r["ask"] and r["ask"] >= 0.9 and r["gdate"] == "2026-12-26"]))
pr("PROT ask>=0.96", gap([r for r in P if r["ask"] and r["ask"] >= 0.96]))
pr("PROT ask 0.90-0.96 CORE+THIN", gap([r for r in P if r["cls"] in ("CORE", "THIN") and r["ask"] and 0.9 <= r["ask"] < 0.96]))
pr("PROT ask 0.90-0.96 weak", gap([r for r in P if r["cls"] in ("BARE", "UNVERIFIED") and r["ask"] and 0.9 <= r["ask"] < 0.96]))
# slot-weighted version
PS = [r for r in L if r["s"] == "yes" and r["prot"]]
pr("SLOTS PROT CORE+THIN", gap([r for r in PS if r["cls"] in ("CORE", "THIN")]))
pr("SLOTS PROT weak", gap([r for r in PS if r["cls"] in ("BARE", "UNVERIFIED")]))
pr("SLOTS PROT ask>=0.96", gap([r for r in PS if r["ask"] and r["ask"] >= 0.96]))
pr("SLOTS PROT CORE+THIN 0.90-0.96", gap([r for r in PS if r["cls"] in ("CORE", "THIN") and r["ask"] and 0.9 <= r["ask"] < 0.96]))

print("== December fill-recorded tickets with an assists leg")
byc = collections.defaultdict(list)
for r in L:
    byc[r["combo"]].append(r)
rows = []
for c, legs in byc.items():
    t = T[c]
    if c not in F:
        continue
    am = sum(r["o"] == "miss" for r in legs)
    rows.append({"c": c, "d": t["maxd"], "n": t["n"], "nm": t["nmiss"], "am": am, "st": F[c]["stake"] or 0, "mu": F[c]["mult"], "won": t["nmiss"] == 0,
                 "nast": len(legs)})
print("tickets", len(rows), "stake", round(sum(x["st"] for x in rows), 2), "won", sum(x["won"] for x in rows))
print("with an assists miss", sum(x["am"] > 0 for x in rows), "stake", round(sum(x["st"] for x in rows if x["am"] > 0), 2))
print("assists misses / all misses", sum(x["am"] for x in rows), "/", sum(x["nm"] for x in rows))
print("non-assists misses == 0 (assists alone sank it)", sum(1 for x in rows if x["nm"] > 0 and x["nm"] == x["am"]))
print("non-assists misses <= 1", sum(1 for x in rows if x["nm"] - x["am"] <= 1 and x["am"] > 0))
for x in sorted(rows, key=lambda x: x["nm"] - x["am"])[:12]:
    print(x["d"], x["c"][-10:], "legs", x["n"], "ast legs", x["nast"], "misses", x["nm"], "assists misses", x["am"], "stake", round(x["st"], 2), "mult", x["mu"] and round(x["mu"], 1))

print("== quote panel luck terciles (legs140 YES, tight)")
Q = [json.loads(l) for l in open(R + "CLA-140_scripts/legs140.jsonl")]
Y = [q for q in Q if q["side"] == "yes" and q.get("bid") is not None and q["ask"] - q["bid"] < 0.05 and q.get("luck20") is not None]
v = sorted(q["luck20"] for q in Y)
c1, c2 = v[len(v) // 3], v[2 * len(v) // 3]
print("tercile cuts", round(c1, 3), round(c2, 3))
for nm, f in (("cold", lambda q: q["luck20"] <= c1), ("mid", lambda q: c1 < q["luck20"] <= c2), ("hot", lambda q: q["luck20"] > c2)):
    for lo, hi in ((0, 0.9), (0.9, 1.01)):
        rr = [q for q in Y if lo <= q["ask"] < hi and f(q)]
        e = [q["hit"] - (q["ask"] + q["bid"]) / 2 for q in rr]
        cl = collections.defaultdict(float); m = sum(e) / len(e)
        for q, x in zip(rr, e):
            cl[q["sd"]] += x - m
        se = math.sqrt(sum(z * z for z in cl.values())) / len(e)
        print(f"{nm:5s} ask {lo}-{hi}: n={len(rr)} hit={sum(q['hit'] for q in rr)/len(rr):.3f} gap_vs_mid={100*m:+.1f}±{100*se:.1f}")
print("== quote panel potential-assist twin terciles (pa36 relative to r36) YES tight 0.90+")
Y9 = [q for q in Y if q["ask"] >= 0.9 and q.get("pa36") and q.get("r36")]
v = sorted(q["pa36"] / q["r36"] for q in Y9)
c1, c2 = v[len(v) // 3], v[2 * len(v) // 3]
for nm, f in (("low PA/AST", lambda q: q["pa36"] / q["r36"] <= c1), ("mid", lambda q: c1 < q["pa36"] / q["r36"] <= c2), ("high PA/AST", lambda q: q["pa36"] / q["r36"] > c2)):
    rr = [q for q in Y9 if f(q)]
    m = sum(q["hit"] - (q["ask"] + q["bid"]) / 2 for q in rr) / len(rr)
    print(f"{nm:12s} n={len(rr)} hit={sum(q['hit'] for q in rr)/len(rr):.3f} gap_vs_mid={100*m:+.1f}")

print("== Dabble assists legs (CLA-088 legs_u)")
D = [json.loads(l) for l in open(R + "CLA-088_scripts/legs_u.jsonl")]
A = [d for d in D if d.get("lg") == "nba" and "ast" in (d.get("stat") or "").lower() or (d.get("stat") or "").lower() in ("assists",)]
print("stats seen", collections.Counter(d.get("stat") for d in D if d.get("lg") == "nba").most_common(12))
A = [d for d in D if d.get("lg") == "nba" and (d.get("stat") or "").lower() in ("assists", "ast")]
print("assists-only legs", len(A), "dates", min((d["date"] for d in A), default=None), max((d["date"] for d in A), default=None))
for side in ("more", "less"):
    rr = [d for d in A if d.get("side") == side and d.get("hit") is not None and d["date"] <= "2026-12-26"]
    if rr:
        ps = [d["pf"] for d in rr if d.get("pf") is not None]
        print(side, "n", len(rr), "hit", round(sum(d["hit"] for d in rr) / len(rr), 3), "mean p", round(sum(ps) / len(ps), 3) if ps else None,
              "lines", collections.Counter(d["line"] for d in rr).most_common(6))
for d in A:
    if d.get("hit") == 0 and d["date"] <= "2026-12-26":
        print("  miss", d["date"], d["player"], d["side"], d["line"], "actual", d.get("actual"), "p", d.get("pf") and round(d["pf"], 3), "in16", d.get("in16"))
