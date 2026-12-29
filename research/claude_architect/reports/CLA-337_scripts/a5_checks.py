#!/usr/bin/env python3
"""CLA-337 pass A5: small checks behind sentences in the report. Output: res_A5_checks.json
(1) tracked NO legs at ask >= 0.90 by slate date and feature freshness; (2) cut points of the first-unit
points edge; (3) placement flags and stakes on the Dec 27 receipts (placement facts, no results);
(4) the largest team groups on Dec 1-25 tickets, printed in full.
"""
import json, os, glob, collections

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
ROOT = "/workspace/master-betting"


def rd(p):
    with open(p) as f:
        for l in f:
            l = l.strip()
            if l:
                yield json.loads(l)


out = {}
L = [r for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_legs_all.jsonl"))
     if r["src"] in ("trk_dec03_21", "ft_dec26") and r["result"] is not None and r["joined"] and r["side"] == "no"
     and r["ask"] is not None and r["ask"] >= 0.90 and r["quote_before_start"] and r["width"] is not None and round(r["width"], 3) < 0.05]
bd = collections.defaultdict(lambda: {"fresh": [0, 0], "stale": [0, 0], "ask": 0.0})
for r in L:
    k = "fresh" if r["status"] == "OK" else "stale"
    bd[r["slate_date"]][k][0] += 1
    bd[r["slate_date"]][k][1] += r["result"]
    bd[r["slate_date"]]["ask"] += r["ask"]
out["no_legs_ask90_by_date"] = [{"d": d, "fresh_n": v["fresh"][0], "fresh_hit": v["fresh"][1], "stale_n": v["stale"][0], "stale_hit": v["stale"][1],
                                 "mean_ask": round(v["ask"] / (v["fresh"][0] + v["stale"][0]), 4)} for d, v in sorted(bd.items())]
for x in out["no_legs_ask90_by_date"]:
    print(x)

# (2) first-unit points edge cut points over team-games to Dec 26
rows = [r for r in rd(os.path.join(R, "CLA-242_scripts", "shadow_all.jsonl")) if r["source"] == "replay_game"]
u = collections.defaultdict(list)
opp = {}
for r in rows:
    f = r["features"]
    opp[(r["event_id"], r["team"])] = r["opponent"]
    if r["pp_class"] == "PP1" and f and f.get("pts_pg_l10") is not None:
        u[(r["event_id"], r["team"])].append(f["pts_pg_l10"])
m = {k: sum(v) / len(v) for k, v in u.items() if len(v) >= 3}
edges = sorted(m[k] - m[(k[0], opp[k])] for k in m if (k[0], opp[k]) in m)
out["unit_points_edge_cuts"] = {"n": len(edges), "p33": round(edges[len(edges) // 3], 3), "p67": round(edges[len(edges) * 2 // 3], 3)}
print(out["unit_points_edge_cuts"])

# (3) Dec 27 receipts: placement flags and stakes
rec = []
for p in sorted(glob.glob(os.path.join(ROOT, "data/real_bets/2026-12-27_D2*.json"))):
    j = json.load(open(p))
    if not isinstance(j, dict):
        continue
    legs = j.get("legs") or []
    nhl = [l.get("ticker") for l in legs if isinstance(l, dict) and "NHL" in (l.get("ticker") or "").split("-")[0]]
    rec.append({"tag": j.get("tag") or os.path.basename(p), "placed": j.get("placed"), "live": j.get("live"), "stake": j.get("stake"),
                "target_multiple": j.get("target_multiple"), "n_legs": j.get("n_legs") or len(legs), "protected_picks": j.get("protected_picks"),
                "nhl_legs": len(nhl), "has_nyi3": any("OTTNYI-NYI3" in (t or "") for t in nhl)})
out["dec27_receipts"] = rec
pl = [x for x in rec if x["placed"] and x["live"]]
out["dec27_summary"] = {"receipts": len(rec), "placed_live": len(pl), "stake_placed_live": round(sum(x["stake"] or 0 for x in pl), 2),
                        "with_nhl": sum(1 for x in pl if x["nhl_legs"]), "nyi3_tickets": sum(1 for x in pl if x["has_nyi3"]),
                        "nyi3_stake": round(sum(x["stake"] or 0 for x in pl if x["has_nyi3"]), 2),
                        "protected_picks_true": sum(1 for x in pl if x["protected_picks"])}
print(out["dec27_summary"])
for x in rec:
    print(x)

# (4) team groups from pass A2, in full
a2 = json.load(open(os.path.join(HERE, "res_A2_real_legs.json")))
for g in a2["5_tickets"]["top_groups"]:
    print(g)
for c in a2["5b_slate_concentration"]:
    print(c)
json.dump(out, open(os.path.join(HERE, "res_A5_checks.json"), "w"), indent=1)
