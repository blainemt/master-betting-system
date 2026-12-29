"""CLA-411 p08: near-miss tickets (0-2 misses) with NFL legs: every missed leg, any sport (read-only)."""
import json, collections
ROOT = "/workspace/master-betting/"
D = ROOT + "research/claude_architect/reports/CLA-411_scripts/"
legs = [json.loads(l) for l in open(D + "nfl_legs.jsonl")]
tix = {}
for r in legs:
    tix.setdefault(r["ticket"], r)
want = {k: v for k, v in tix.items() if v["t_unf"] == 0 and v["t_miss"] <= 2}
nfl_by = collections.defaultdict(list)
for r in legs:
    if r["ticket"] in want:
        nfl_by[r["ticket"]].append(r)
graded = {}
for line in open(ROOT + "data/real_kalshi_combos.jsonl"):
    try:
        x = json.loads(line)
    except Exception:
        continue
    tk = x.get("ticker")
    if x.get("row_type") == "leg_grades" and tk in want:
        if tk not in graded or str(x.get("graded_at")) >= str(graded[tk].get("graded_at")):
            graded[tk] = x
out = []
for tk, t in sorted(want.items(), key=lambda kv: (kv[1]["t_miss"], kv[1]["date"])):
    g = graded[tk]
    miss = [(l.get("market_ticker"), l.get("side"), l.get("side_ask")) for l in g["legs"] if isinstance(l, dict) and l.get("outcome") == "miss"]
    nfl = nfl_by[tk]
    cls = collections.Counter(r["base"] + ("|" + r["pos"] if r.get("pos") else "") for r in nfl)
    qb_link = [(r.get("player"), r["base"][6:], r["side"], r.get("line"), r.get("ask"), r["outcome"], r.get("own_sbk"), r.get("opp_def_man_z") and round(r["opp_def_man_z"], 2)) for r in nfl if r.get("pos") == "QB"]
    rec = dict(ticket=tk[-9:], tag=t["tag"], date=t["date"], legs=t["t_legs"], nfl_legs=t["n_nfl"], misses=t["t_miss"], voids=t["t_void"], missed=miss, qb_legs=qb_link)
    out.append(rec)
    print(json.dumps(rec))
json.dump(out, open(D + "res_near_miss.json", "w"), indent=1)
