#!/usr/bin/env python3
"""CLA-333 robustness pass for the W1 cell: one points YES leg per player-game (nested rungs collapsed).

Run:  python3 -B check_w1.py > out_check_w1.txt
"""
import json
import math
import re
import sys
import collections

sys.dont_write_bytecode = True
R = "/workspace/master-betting/research/claude_architect/reports"
ROOT = "/workspace/master-betting"
HOLDOUT_FROM = "2026-12-27"


def jl(p):
    out = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def bucket(z):
    return "HIGH" if z >= 1 else ("LOW" if z <= -1 else "MID")


def cell(rows):
    n = len(rows)
    if not n:
        return None
    by = collections.defaultdict(float)
    for r in rows:
        by[r["gid"]] += r["hit"] - r["ref"]
    hit = sum(r["hit"] for r in rows) / n
    ref = sum(r["ref"] for r in rows) / n
    se = math.sqrt(sum(v * v for v in by.values())) / n
    return {"n": n, "games": len(by), "hits": sum(r["hit"] for r in rows), "hit": round(100 * hit, 1), "ref": round(100 * ref, 1),
            "diff_pp": round(100 * (hit - ref), 1), "se_pp": round(100 * se, 1), "z": round((hit - ref) / se, 2) if se else None}


crew = [r for r in jl(R + "/CLA-238_scripts/crew_nba.jsonl") if r.get("kind") is None]
G = {r["gid"]: r for r in crew}
K2E = {"NYK": "NY", "GSW": "GS", "SAS": "SA", "NOP": "NO", "UTA": "UTAH", "WAS": "WSH"}
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
teams = {r["h"] for r in crew if r["s"] == 2026} | {r["a"] for r in crew if r["s"] == 2026}
idx = {(r["d"], r["a"], r["h"]): r["gid"] for r in crew if r["s"] == 2026}


def gid_from_ticker(t):
    m = re.match(r"^[A-Z0-9]+-(\d\d)([A-Z]{3})(\d\d)([A-Z]+)-", t or "")
    if not m:
        return None
    d = "20%s-%02d-%s" % (m.group(1), MON.get(m.group(2), 0), m.group(3))
    rest = m.group(4)
    for i in range(2, len(rest) - 1):
        a, h = K2E.get(rest[:i], rest[:i]), K2E.get(rest[i:], rest[i:])
        if a in teams and h in teams and (d, a, h) in idx:
            return idx[(d, a, h)]
    return None


# placed legs: one per player-game, the safest (highest-ask) points YES rung
best = {}
for r in jl(ROOT + "/research/loss_autopsy/legs_all.jsonl"):
    if r.get("sport") != "nba" or (r.get("slate_date") or "") >= HOLDOUT_FROM or r.get("result") not in ("hit", "miss"):
        continue
    if r.get("side") != "yes" or "PTS" not in (r.get("market") or "") or not r.get("ask"):
        continue
    gid = gid_from_ticker(r.get("ticker"))
    if gid is None or G[gid].get("zw") is None or (G[gid].get("nmin") or 0) < 10:
        continue
    k = (gid, r.get("player"))
    row = {"gid": gid, "hit": 1 if r["result"] == "hit" else 0, "ref": r["ask"], "b": bucket(G[gid]["zw"])}
    if k not in best or row["ref"] > best[k]["ref"]:
        best[k] = row
print("### placed points YES, safest rung per player-game (ref = ask)")
for b in ("HIGH", "MID", "LOW"):
    print(json.dumps(dict({"bucket": b}, **(cell([x for x in best.values() if x["b"] == b]) or {}))))

# panel: one per player-game, highest mid at 75c+
pb = {}
for l in jl(R + "/CLA-148_scripts/nba_legs_crew.jsonl"):
    g = G.get(l["gid"])
    if l["dt"] >= HOLDOUT_FROM or g is None or g.get("zw") is None or (g.get("nmin") or 0) < 10:
        continue
    if l["mk"] != "points" or l["side"] != "yes" or l.get("bid") is None or l["bid"] <= 0 or l["ask"] - l["bid"] >= 0.05 - 1e-9:
        continue
    mid = (l["ask"] + l["bid"]) / 2
    if mid < 0.75:
        continue
    k = (l["gid"], l["player"])
    row = {"gid": l["gid"], "hit": l["hit"], "ref": mid, "b": bucket(g["zw"])}
    if k not in pb or mid > pb[k]["ref"]:
        pb[k] = row
print("### panel points YES 75c+, safest rung per player-game (ref = mid)")
for b in ("HIGH", "MID", "LOW"):
    print(json.dumps(dict({"bucket": b}, **(cell([x for x in pb.values() if x["b"] == b]) or {}))))
