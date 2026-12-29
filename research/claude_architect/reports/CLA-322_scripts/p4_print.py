"""CLA-322 p4: compact print of p3_out.json detail (pool legs, placed-ticket legs, picks, tier cells)."""
import json, collections
S = "/workspace/master-betting/research/claude_architect/reports/CLA-322_scripts/"
d = json.load(open(S + "p3_out.json"))
def line(r):
    return "%-22s %-3s %-2s %-4s %-5s bid=%-5s ask=%-5s %-12s sn=%-5s tpg=%-5s %-7s pr=%-6s pu=%-6s %-7s %s %s" % (
        r["player"][:22], r["team"], r.get("position"), r["market"], r["rung"], r.get("bid", ""), r["ask"], r["tier"], r["snsh8"], r["tpg8"], r["depth_role"],
        r["p_role"], r["p_used"], r["decision"], ",".join(r["tags"]), ",".join(x.split("=")[0] for x in r["reasons"]))
print("TIER CELLS (walk-forward test 2023-2026)")
for k, v in d["tier_cells_test_2023_2026"].items():
    print("  %-18s %s" % (k, json.dumps(v)))
print("POOL 0805")
binds = collections.Counter()
for r in d["pool_examples"]:
    print(" ", line(r))
    if r["p_role"] is not None and r["tier"] != "PART":
        mid = (r["bid"] + r["ask"]) / 2 if r.get("bid") is not None else None
        binds[("role<.90" if r["p_role"] < 0.90 else "role>=.90", "mid<.90" if (mid is not None and mid < 0.90) else "mid>=.90")] += 1
print("BINDS", dict(("%s|%s" % k, v) for k, v in binds.items()))
print("PICK 90", json.dumps(d["pick_90"]))
print("PICK 85")
for r in d["pick_85"]:
    print("  ", json.dumps(r))
print("D27 PLACED UNIQUE RC LEGS")
tot = collections.defaultdict(list)
for r in d["d27_unique_rc_legs"]["legs"]:
    r.setdefault("bid", "")
    print(" ", line(r))
    if r["p_role"] is not None:
        tot[r["tier"]].append((r["p_role"], r["ask"]))
for k, v in tot.items():
    print("  tier", k, "n", len(v), "mean p_role", round(sum(a for a, b in v) / len(v), 4), "mean ask", round(sum(b for a, b in v) / len(v), 4))
allv = [x for v in tot.values() for x in v]
print("  all matched n", len(allv), "mean p_role", round(sum(a for a, b in allv) / len(allv), 4), "mean ask", round(sum(b for a, b in allv) / len(allv), 4))
print("D27 TICKETS")
vc = collections.Counter()
for t in d["d27_tickets"]:
    print("  %-22s $%-5s legs=%-3s rc=%-2s qb=%-2s tiers=%s viol=%s" % (t["id"], t["stake"], t["n_legs"], t["rc_legs"], t["qb_legs"], json.dumps(t["tiers"]), json.dumps(t["violations"])))
    for k in t["violations"]:
        vc[k] += 1
print("  tickets with violation type:", dict(vc))
