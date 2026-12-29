"""CLA-435 s01b: coverage of crew z by sport and date in legs435.jsonl."""
import json, collections

P = "research/claude_architect/reports/CLA-435_scripts/legs435.jsonl"
rows = [json.loads(l) for l in open(P)]
c = collections.defaultdict(collections.Counter)
for r in rows:
    if r["sport"] in ("nba", "nhl", "ncaab"):
        c[(r["sport"], r["d"])][("gid" if r["gid"] else "nogid") + "/" + str(r["zsrc"])] += 1
for k in sorted(c):
    print(k, dict(c[k]))
miss = collections.Counter(r["game"] for r in rows if r["sport"] == "nba" and not r["gid"])
print(list(miss.items())[:15])
