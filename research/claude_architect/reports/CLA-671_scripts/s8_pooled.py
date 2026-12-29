"""CLA-671 s8: pooled Dec 1-26 in-play cells (CLA-641 convention: unique legs, earliest placement, non-NCAAB)."""
import json, math, collections

S = "/workspace/master-betting/research/claude_architect/reports/CLA-671_scripts/"
rows = [json.loads(l) for l in open(S + "panel671.jsonl")]
best = {}
for x in rows:
    if x["lead"] is None or x["sp"] == "cbb":
        continue
    k = (x["src"], x["m"], x["s"])
    if k not in best or x["lead"] > best[k]["lead"]:
        best[k] = x
U = list(best.values())


def st(L, pk="a"):
    L = [x for x in L if x["hit"] is not None and x.get(pk) is not None]
    n = len(L)
    r = sum(x["hit"] - x[pk] for x in L) / n
    g = collections.defaultdict(float); d = collections.defaultdict(float)
    for x in L:
        g[x["g"]] += x["hit"] - x[pk] - r
        d[x["d"]] += x["hit"] - x[pk] - r
    se = math.sqrt(sum(v * v for v in g.values())) / n
    sed = math.sqrt(sum(v * v for v in d.values())) / n
    return {"n": n, "games": len(g), "days": len(d), "ask": round(sum(x[pk] for x in L) / n, 4), "hit": round(sum(x["hit"] for x in L) / n, 4),
            "res": round(r, 4), "se_game": round(se, 4), "t_game": round(r / se, 2), "se_day": round(sed, 4), "t_day": round(r / sed, 2),
            "brier": round(sum((x["hit"] - x[pk]) ** 2 for x in L) / n, 4)}


o = {"inplay_all": st([x for x in U if x["lead"] < 0]), "pregame_all": st([x for x in U if x["lead"] >= 0]),
     "first20": st([x for x in U if x["lead"] < 0 and -x["lead"] < 20]),
     "ge20": st([x for x in U if x["lead"] < 0 and -x["lead"] >= 20])}
print(json.dumps(o, indent=1))
json.dump(o, open(S + "s8_pooled.json", "w"), indent=1)
