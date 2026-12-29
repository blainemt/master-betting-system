"""CLA-681 scratch: tabulate markets/sides in paths681.jsonl and ESPN event types in CLA-114 ev.jsonl."""
import json, collections
R = "/workspace/master-betting/research/claude_architect/reports/"
c = collections.Counter(); p = collections.Counter()
for l in open(R + "CLA-681_scripts/paths681.jsonl"):
    r = json.loads(l); c[(r["s"], r["mk"], r["sd"])] += 1
    if r["s"] == "nba": p[r["pl"] is None] += 1
for k, v in sorted(c.items()): print(k, v)
print("nba player missing:", p)
c = collections.Counter()
for l in open(R + "CLA-114_scripts/ev.jsonl"):
    r = json.loads(l); c[(r["ty"], r["to"])] += 1
print(c.most_common(20))
