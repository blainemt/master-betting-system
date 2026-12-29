import json, collections
P = "/workspace/master-betting/research/claude_architect/reports/CLA-695_scripts/pl695.jsonl"
rows = [json.loads(l) for l in open(P)]
tk = collections.defaultdict(list)
for r in rows:
    tk[r["tk"]].append(r)
print("rows", len(rows), "tickets", len(tk))
wins = []
for k, L in tk.items():
    if all(r["y"] != 0 for r in L):
        wins.append((L[0]["d"], L[0]["tag"], len(L), sum(1 for r in L if r["v"]),
                     collections.Counter((r["lc"], r["dec"]) for r in L).most_common()))
for w in sorted(wins, key=lambda x: (x[0], str(x[1]))):
    print(w)
print("dates", sorted(collections.Counter(r["d"] for r in rows).items()))
