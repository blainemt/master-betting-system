"""CLA-616 p2: join and parse checks."""
import json, collections
D = "/workspace/master-betting/research/claude_architect/reports/CLA-616_scripts/"
G = [json.loads(l) for l in open(D + "g616.jsonl")]
J = [json.loads(l) for l in open(D + "j616.jsonl")]
n = len(G)
ppo = [sum(g["ppo"][s]) for g in G for s in ("home", "away")]
ppg = [sum(g["tppg"][s]) for g in G for s in ("home", "away")]
tg = [sum(g["tg"][s]) for g in G for s in ("home", "away")]
print("games", n, "ppo/team-game", sum(ppo) / len(ppo), "ppg/team-game", sum(ppg) / len(ppg), "goals/team-game", sum(tg) / len(tg))
print("PP conv", sum(ppg) / sum(ppo))
print("carry>0 team-games", sum(1 for g in G for s in ("home", "away") if g["carry"][s] > 0))
# per period ppo
for i in range(3):
    print("P%d ppo/team-game" % (i + 1), sum(g["ppo"][s][i] for g in G for s in ("home", "away")) / (2 * n))
# points parse vs box
ok = bad = 0
for r in J:
    st = r.get("st")
    if not st:
        continue
    if sum(st["pts"]) == st["g"] + st["a"]:
        ok += 1
    else:
        bad += 1
print("pts parse == box g+a", ok, bad)
# mid agreement
agree = diff = 0
for r in J:
    p = r.get("path")
    if p and r["mid"] is not None:
        if abs(p["mid_last"] - r["mid"]) < 0.0051:
            agree += 1
        else:
            diff += 1
print("mid_last == shadow mid", agree, diff)
print(collections.Counter((r["src"], r["dup"], r.get("st") is not None, r.get("path") is not None) for r in J))
# result consistency: NO points rung k hits iff box pts < k
c = collections.Counter()
for r in J:
    st = r.get("st")
    if not st or r["stat"] != "points":
        continue
    tot = st["g"] + st["a"]
    exp = int(tot < r["k"]) if r["sd"] == "no" else int(tot >= r["k"])
    c[exp == r["y"]] += 1
print("result consistent with box", c)
print("dressed false", sum(1 for r in J if r.get("st") and not r["st"]["dressed"]))
