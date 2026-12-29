"""CLA-411 p14: summary counts for the report: miss shares by class, ticket construction stats, z for two raw cells (read-only)."""
import json, collections, math
D = "/workspace/master-betting/research/claude_architect/reports/CLA-411_scripts/"
legs = [json.loads(l) for l in open(D + "nfl_legs.jsonl")]
tix = {}
for r in legs:
    tix.setdefault(r["ticket"], r)
done = [t for t in tix.values() if t["t_unf"] == 0]
print("graded complete tickets", len(done), "all-sport ticket-legs", sum(t["t_legs"] for t in done), "all-sport misses", sum(t["t_miss"] for t in done))
print("median legs", sorted(t["t_legs"] for t in done)[len(done) // 2], "median misses", sorted(t["t_miss"] for t in done)[len(done) // 2])
nfl_miss = collections.Counter()
for r in legs:
    if r["outcome"] == "miss" and tix[r["ticket"]]["t_unf"] == 0:
        b, pos = r["base"], r.get("pos")
        k = "QB_RUSH" if (b == "KXNFLRSHYDS" and pos == "QB") else ("QB_PASS" if pos == "QB" and b.startswith("KXNFLPASS") else ("QB_TD" if pos == "QB" and b == "KXNFLTD" else b))
        nfl_miss[k] += 1
print("NFL ticket-leg misses by class", nfl_miss.most_common(), "total", sum(nfl_miss.values()))
# tickets by month and legs
bym = collections.defaultdict(lambda: [0, 0, 0])
for t in done:
    m = t["date"][:7]
    bym[m][0] += 1
    bym[m][1] += t["t_miss"] == 0
    bym[m][2] += t["t_legs"]
print("by month: tickets, settled wins, mean legs", dict((k, (v[0], v[1], round(v[2] / v[0], 1))) for k, v in sorted(bym.items())))


def z2(p1, n1, p2, n2):
    se = math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    return round((p1 - p2) / se, 2)


print("high bucket P25 man vs zone z", z2(0.533, 45, 0.322, 59), "all P25 man vs zone z", z2(0.28, 157, 0.225, 173), "P50 man vs zone z", z2(0.083, 157, 0.052, 173))
print("ladder floor T0.8 man 0.875/24 vs zone 0.6/25 z", z2(0.875, 24, 0.6, 25))
