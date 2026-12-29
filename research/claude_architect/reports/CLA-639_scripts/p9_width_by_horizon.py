"""CLA-639 p9: Kalshi quote width by hours before start (the spread an RFQ maker charges through).

Input CLA-182_scripts/q.jsonl (220,855 tracker quote rows Dec 3-25; a row is written on each change,
so this is change-weighted). For each leg take the row in force at each horizon (tip - h) and record the
side spread a - b. NBA and NHL player legs at ask 0.85-0.99 (the live-ticket zone); NCAAB shown apart.
"""
import json, collections, statistics, bisect

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-639_scripts/"
legs = collections.defaultdict(list)
for line in open(R + "CLA-182_scripts/q.jsonl"):
    r = json.loads(line)
    if r.get("a") is None or r.get("b") is None or r.get("tip") is None:
        continue
    legs[(r["l"], r["tip"])].append((r["t"], r["a"], r["b"], r["s"]))
H = [720, 480, 360, 240, 180, 120, 60, 30, 10]
acc = collections.defaultdict(list)
for (l, tip), rs in legs.items():
    rs.sort()
    ts = [x[0] for x in rs]
    sport = rs[0][3]
    grp = "nba_nhl" if sport in ("nba", "nhl") else sport
    for h in H:
        i = bisect.bisect_right(ts, tip - h * 60) - 1
        if i < 0:
            continue
        t, a, b, _ = rs[i]
        if not (0.85 <= a <= 0.99) or b <= 0:
            continue
        acc[(grp, h)].append(a - b)
out = {}
for (grp, h), v in sorted(acc.items()):
    v.sort()
    out.setdefault(grp, []).append({"min_before": h, "n": len(v), "median_c": round(100 * statistics.median(v), 1),
                                    "mean_c": round(100 * sum(v) / len(v), 2),
                                    "share_ge5c": round(sum(1 for x in v if x >= 0.045) / len(v), 3),
                                    "hidden_per_leg_pct": round(100 * sum(x / 2 for x in v) / len(v) / 0.93, 2)})
json.dump(out, open(OUT + "p9_out.json", "w"), indent=1)
for g, rows in out.items():
    print(g)
    for r in rows:
        print("  ", r)
