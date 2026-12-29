"""CLA-443 a5: re-read the transition-dependent YES gap with one weight per player-game (stacked markets on the
same player share one minutes outcome), and count how many distinct player-games carry the misses.
Also the same view on the tracked universe (CLA-254 legs254, quote under 5c), for the 'passed winners' side.
"""
import json, math, collections

R = "/workspace/master-betting/research/claude_architect/reports/"
O = R + "CLA-443_scripts/"
L = [json.loads(l) for l in open(O + "legs443.jsonl")]
RES = {}


def pg_cell(rows, pgkey, gkey):
    pg = collections.defaultdict(list)
    for r in rows:
        pg[pgkey(r)].append(r)
    items = [(k, sum(x["y"] for x in v) / len(v), sum(x["a"] for x in v) / len(v), gkey(v[0]), v[0]["d"], len(v)) for k, v in pg.items()]
    n = len(items)
    if not n:
        return dict(n=0)
    h = sum(i[1] for i in items); sa = sum(i[2] for i in items)
    cl = collections.defaultdict(float); cs = collections.defaultdict(float)
    for i in items:
        cl[i[3]] += i[1] - i[2]; cs[i[4]] += i[1] - i[2]
    v = sum(x * x for x in cl.values()); vs = sum(x * x for x in cs.values())
    any_miss = sum(1 for i in items if i[1] < 1)
    return dict(player_games=n, legs=sum(i[5] for i in items), hit=round(100 * h / n, 1), ask=round(100 * sa / n, 1), pp=round(100 * (h - sa) / n, 1),
                z_game=round((h - sa) / math.sqrt(v), 2) if v > 0 else None, z_slate=round((h - sa) / math.sqrt(vs), 2) if vs > 0 else None,
                pg_with_miss=any_miss, games=len(cl), slates=len(cs))


g = collections.defaultdict(list)
for r in L:
    if r["sport"] == "nba" and r["cls"] in ("PROT_FLOOR_YES", "STD_PROP_YES") and r["x"] and r["a"] is not None:
        g[r["tk"] + "|" + r["sd"]].append(r)
YES = []
for v in g.values():
    u = dict(v[0]); u["a"] = sum(x["a"] for x in v) / len(v)
    YES.append(u)
pgk = lambda r: (r["d"], r.get("gid"), r.get("player"))
gk = lambda r: r.get("gid") or r["game"]
for lab, sel in (("all_asks", lambda u: True), ("ask_lt96", lambda u: u["a"] < 0.96), ("ask_85_95", lambda u: 0.85 <= u["a"] < 0.96), ("ask_lt85", lambda u: u["a"] < 0.85)):
    RES["placed_" + lab] = {"trdep": pg_cell([u for u in YES if sel(u) and "TR_DEP_HI" in u["flags"]], pgk, gk),
                            "rest": pg_cell([u for u in YES if sel(u) and "TR_DEP_HI" not in u["flags"]], pgk, gk)}
# legs per player-game for flagged vs not
c = collections.Counter(pgk(u) for u in YES if "TR_DEP_HI" in u["flags"])
c2 = collections.Counter(pgk(u) for u in YES if "TR_DEP_HI" not in u["flags"])
RES["legs_per_player_game"] = dict(trdep=round(sum(c.values()) / len(c), 2), rest=round(sum(c2.values()) / len(c2), 2))
# list flagged player-games with misses
pg = collections.defaultdict(list)
for u in YES:
    if "TR_DEP_HI" in u["flags"] and u["a"] < 0.96:
        pg[pgk(u)].append(u)
RES["flagged_pg_misses"] = sorted([(k[0], k[2], len(v), sum(1 - x["y"] for x in v), round(sum(x["a"] for x in v) / len(v), 3)) for k, v in pg.items() if any(x["y"] == 0 for x in v)], key=lambda t: (-t[3], t[0]))

# tracked universe, player-game weighted
MK = {"player_points": "PTS", "player_rebounds": "REB", "player_assists": "AST", "player_threes": "3PT"}
U = []
for l in open(R + "CLA-254_scripts/legs254.jsonl"):
    r = json.loads(l)
    if not r.get("mt") or r.get("ask") is None or r.get("bid") is None or r["ask"] - r["bid"] >= 0.05 or r["side"] != "yes":
        continue
    U.append(dict(d=r["d"], gid=r["gid"], pk=r["pk"], a=r["ask"], y=r["hit"], trdep=r["x"]["trp"] >= 0.05))
upk = lambda r: (r["d"], r["gid"], r["pk"])
ugk = lambda r: r["gid"]
for lab, sel in (("ask_lt96", lambda u: u["a"] < 0.96), ("ask_85_95", lambda u: 0.85 <= u["a"] < 0.96), ("ask_lt85", lambda u: u["a"] < 0.85)):
    RES["universe_" + lab] = {"trdep": pg_cell([u for u in U if sel(u) and u["trdep"]], upk, ugk),
                              "rest": pg_cell([u for u in U if sel(u) and not u["trdep"]], upk, ugk)}

json.dump(RES, open(O + "res_a5.json", "w"), indent=1, default=str)
for k, v in RES.items():
    print(k, json.dumps(v, default=str)[:1500])
