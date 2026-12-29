import json, sys
p = "/workspace/master-betting/research/claude_architect/reports/CLA-454_scripts/"
t = [json.loads(l) for l in open(p + "tickets454.jsonl")]
print(len(t)); print(sorted(t[0].keys()))
l = open(p + "legs454.jsonl").readline(); print(sorted(json.loads(l).keys()))
a = [json.loads(l) for l in open(p + "a4_tickets.jsonl")]
print(len(a)); print(sorted(a[0].keys()))
