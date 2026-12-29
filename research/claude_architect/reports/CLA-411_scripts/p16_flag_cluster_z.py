"""CLA-411 p16: game-clustered hit-minus-ask for shadow flags on distinct priced legs (read-only)."""
import json, collections, math
D = "/workspace/master-betting/research/claude_architect/reports/CLA-411_scripts/"
rows = [json.loads(l) for l in open(D + "shadow_cla411.jsonl")]
dist = {}
for r in rows:
    if r["outcome"] not in ("hit", "miss") or r["ask"] is None:
        continue
    k = (r["market_ticker"], r["side"])
    d = dist.setdefault(k, dict(r, flags=set(), asks=[]))
    d["flags"].update(r["leg_flags"] + r["ticket_flags"] + ["ALL_" + r["leg_class"], r["verdict"] + "_" + r["leg_class"]])
    d["asks"].append(r["ask"])
cells = collections.defaultdict(list)
for d in dist.values():
    d["a"] = sum(d["asks"]) / len(d["asks"])
    d["y"] = 1 if d["outcome"] == "hit" else 0
    for f in d["flags"]:
        cells[f].append(d)
for f, rr in sorted(cells.items()):
    n = len(rr)
    g = collections.defaultdict(float)
    for d in rr:
        g[d["game_id"]] += d["y"] - d["a"]
    diff = sum(d["y"] - d["a"] for d in rr) / n
    var = sum(x * x for x in g.values()) * len(g) / max(len(g) - 1, 1)
    se = math.sqrt(var) / n
    br = sum((d["a"] - d["y"]) ** 2 for d in rr) / n
    print(f, "distinct priced", n, "games", len(g), "hit", round(sum(d["y"] for d in rr) / n, 3), "ask", round(sum(d["a"] for d in rr) / n, 3),
          "diff_pp", round(100 * diff, 1), "z_game", round(diff / se, 2) if se else None, "brier_ask", round(br, 4))
