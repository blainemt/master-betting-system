"""Ticket-level numbers excluding the 3 tickets that also hold sealed Dec 27+ legs (per CLA-842),
whose remaining legs in tl838 are only a partial ticket."""
import json, collections, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
DROP = ("XKABV3R2D", "CB3VL4OFU", "4Y2WL4CGT")
rows = [json.loads(l) for l in open(os.path.join(HERE, "tl838.jsonl"))]
T = collections.defaultdict(list)
for r in rows:
    T[r["c"]].append(r)
hit = {c: L for c, L in T.items() if any(c.endswith(d) or d in c for d in DROP)}
print("matched", [(c[-12:], L[0]["tag"], len(L)) for c, L in hit.items()])
K = {c: L for c, L in T.items() if c not in hit}
out = {"tickets": len(K)}
for lab, cond in (("all", lambda n: True), ("gt10", lambda n: n > 10), ("le10", lambda n: n <= 10)):
    S = [L for L in K.values() if cond(len(L))]
    lam = sum(math.prod(x["a"] for x in L) for L in S)
    w = sum(all(x["y"] == 1 for x in L) for L in S)
    out[lab] = {"tickets": len(S), "wins": w, "exp": round(lam, 3),
                "poisson_P_le": round(sum(math.exp(-lam) * lam ** k / math.factorial(k) for k in range(w + 1)), 4),
                "exp_miss": round(sum(sum(1 - x["a"] for x in L) for L in S), 1),
                "real_miss": sum(sum(1 - x["y"] for x in L) for L in S)}
PASS = {"A", "B", "F"}
los = [L for L in K.values() if not all(x["y"] == 1 for x in L)]
out["losers"] = len(los)
out["losers_all_misses_blocked"] = sum(all(x["t2"] not in PASS for x in L if x["y"] == 0) for L in los)
out["ticketlegs"] = sum(len(L) for L in K.values())
print(json.dumps(out))
json.dump(out, open(os.path.join(HERE, "sealed_fix838.json"), "w"), indent=1)
