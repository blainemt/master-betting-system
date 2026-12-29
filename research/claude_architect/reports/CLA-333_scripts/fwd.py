#!/usr/bin/env python3
"""CLA-333 follow-up passes: Dec 26 forward check of the three leads, breakout band, both-sides pooling,
BP-88 NBA fast-pace veto vs closing totals, and a per-date view of the placed points-YES cell.

Run:  python3 -B fwd.py > out_fwd.txt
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
    if z is None:
        return None
    return "HIGH" if z >= 1 else ("LOW" if z <= -1 else "MID")


def cell(rows, pkey="ref"):
    n = len(rows)
    if n == 0:
        return None
    by = collections.defaultdict(float)
    for r in rows:
        by[r["gid"]] += r["hit"] - r[pkey]
    hit = sum(r["hit"] for r in rows) / n
    ref = sum(r[pkey] for r in rows) / n
    se = math.sqrt(sum(v * v for v in by.values())) / n
    return {"n": n, "games": len(by), "hit": round(100 * hit, 1), "ref": round(100 * ref, 1),
            "diff_pp": round(100 * (hit - ref), 1), "se_pp": round(100 * se, 1),
            "z": round((hit - ref) / se, 2) if se > 0 else None}


def show(title, obj):
    print("\n### " + title)
    if isinstance(obj, list):
        for o in obj:
            print(json.dumps(o))
    else:
        print(json.dumps(obj, indent=1))


# ---------------------------------------------------------------- F1 Dec 26 forward day
g26 = {r["event_id"]: r for r in jl(R + "/CLA-238_scripts/shadow_crew_games_2026-12-26.jsonl") if r["sport"] == "NBA"}
f26 = [r for r in jl(R + "/CLA-236_scripts/fwd26_legs.jsonl") if r.get("m") and r.get("g") in g26 and g26[r["g"]].get("usable_prebet")]
rows = []
for r in f26:
    if r.get("ask") is None or r.get("y") not in (0, 1):
        continue
    g = g26[r["g"]]
    rows.append({"gid": r["g"], "hit": r["y"], "ref": r["ask"], "ser": r["ser"], "side": r["side"], "prot": r.get("prot"),
                 "z": g["cw_z"], "b": bucket(g["cw_z"])})
groups = (("points YES", lambda x: x["side"] == "yes" and "PTS" in x["ser"]),
          ("rebounds both sides", lambda x: "REB" in x["ser"]),
          ("assists YES", lambda x: x["side"] == "yes" and "AST" in x["ser"]),
          ("all YES", lambda x: x["side"] == "yes"),
          ("all NO", lambda x: x["side"] == "no"))
out = []
for name, fn in groups:
    for b in ("HIGH", "MID", "LOW"):
        c = cell([x for x in rows if fn(x) and x["b"] == b])
        if c:
            out.append(dict({"group": name, "bucket": b}, **c))
show("F1 Dec 26 forward day, unique real legs (ref = ask); legs %d on %d games" % (len(rows), len({x["gid"] for x in rows})), out)
show("F1b Dec 26 series present", dict(collections.Counter(x["ser"] + "|" + x["side"] for x in rows)))

# ---------------------------------------------------------------- F2 panel extras
crew = [r for r in jl(R + "/CLA-238_scripts/crew_nba.jsonl") if r.get("kind") is None]
G = {r["gid"]: r for r in crew}
legs = []
for l in jl(R + "/CLA-148_scripts/nba_legs_crew.jsonl"):
    g = G.get(l["gid"])
    if l["dt"] >= HOLDOUT_FROM or g is None or g.get("zw") is None or (g.get("nmin") or 0) < 10:
        continue
    if l.get("ask") is None or l.get("bid") is None or l["bid"] <= 0 or l["ask"] - l["bid"] >= 0.05 - 1e-9:
        continue
    legs.append({"gid": l["gid"], "dt": l["dt"], "mk": l["mk"], "side": l["side"], "hit": l["hit"],
                 "ref": (l["ask"] + l["bid"]) / 2, "b": bucket(g["zw"]), "z": g["zw"]})
out = []
for band, lo, hi in (("breakout 10-50", 0.10, 0.50),):
    for mk in ("points", "rebounds", "assists", "threes", "ALL"):
        for b in ("HIGH", "MID", "LOW"):
            c = cell([x for x in legs if lo <= x["ref"] < hi and x["side"] == "yes" and (mk == "ALL" or x["mk"] == mk) and x["b"] == b])
            if c:
                out.append(dict({"band": band, "mk": mk, "bucket": b}, **c))
show("F2a right-tail YES legs (mid 10c-50c) by crew bucket (ref = mid)", out)
out = []
for mk in ("points", "rebounds", "assists", "threes", "ALL"):
    for b in ("HIGH", "MID", "LOW"):
        c = cell([x for x in legs if x["ref"] >= 0.75 and (mk == "ALL" or x["mk"] == mk) and x["b"] == b])
        h1 = cell([x for x in legs if x["ref"] >= 0.75 and (mk == "ALL" or x["mk"] == mk) and x["b"] == b and x["dt"] < "2026-12-15"])
        h2 = cell([x for x in legs if x["ref"] >= 0.75 and (mk == "ALL" or x["mk"] == mk) and x["b"] == b and x["dt"] >= "2026-12-15"])
        out.append(dict({"mk": mk, "bucket": b}, **c, dec03_14=[h1["n"], h1["games"], h1["diff_pp"], h1["se_pp"]] if h1 else None,
                        dec15_25=[h2["n"], h2["games"], h2["diff_pp"], h2["se_pp"]] if h2 else None))
show("F2b both sides pooled, mid 75c+ (variance-channel check), with date halves", out)

# placebo for the LOW-crew rebound cell: shift crew z by one game within the date-ordered game list
gl = sorted({(x["dt"], x["gid"]) for x in legs})
gids = [g for _, g in gl]
shift = {gids[i]: G[gids[(i + 1) % len(gids)]]["zw"] for i in range(len(gids))}
pl = []
for mk in ("rebounds", "points", "assists"):
    for b in ("HIGH", "LOW"):
        c = cell([x for x in legs if x["ref"] >= 0.75 and x["mk"] == mk and bucket(shift[x["gid"]]) == b])
        if c:
            pl.append(dict({"mk": mk, "placebo_bucket": b}, **c))
show("F2c placebo (crew z taken from the next game in date order, step 1)", pl)

# ---------------------------------------------------------------- F3 BP-88 NBA fast-pace veto vs close
ou = {r["id"]: r for r in jl(R + "/CLA-078_scripts/nba_2027_ou.jsonl") if r["d"] < HOLDOUT_FROM and r.get("ou") and r.get("sc")}
sg = [r for r in jl(R + "/CLA-238_scripts/shadow_crew_games_dec2026.jsonl") if r["sport"] == "NBA"]
out = []
for label, fn in (("veto fires", lambda r: r.get("bp88_nba_fast_pace_veto") is True),
                  ("veto silent", lambda r: r.get("bp88_nba_fast_pace_veto") is False),
                  ("no production index", lambda r: r.get("bp88_nba_fast_pace_veto") is None)):
    d = [sum(ou[r["event_id"]]["sc"]) - ou[r["event_id"]]["ou"] for r in sg if fn(r) and r["event_id"] in ou]
    n = len(d)
    if n:
        mu = sum(d) / n
        sd = math.sqrt(sum((v - mu) ** 2 for v in d) / n)
        out.append({"group": label, "games_with_close": n, "games_total": sum(1 for r in sg if fn(r)),
                    "mean_total_minus_close": round(mu, 2), "se": round(sd / math.sqrt(n), 2),
                    "n_ge_plus15": sum(1 for v in d if v >= 15), "n_ge_plus20": sum(1 for v in d if v >= 20),
                    "n_le_minus15": sum(1 for v in d if v <= -15)})
show("F3 BP-88 NBA crew fast-pace veto replica on December pregame crews vs closing total", out)

# ---------------------------------------------------------------- F5 placed points YES by date and crew bucket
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


uniq = {}
live = 0
for r in jl(ROOT + "/research/loss_autopsy/legs_all.jsonl"):
    if r.get("sport") != "nba" or (r.get("slate_date") or "") >= HOLDOUT_FROM or r.get("result") not in ("hit", "miss"):
        continue
    gid = gid_from_ticker(r.get("ticker"))
    if gid is None or G[gid].get("zw") is None or (G[gid].get("nmin") or 0) < 10 or not r.get("ask"):
        continue
    if r.get("live_state_reason"):
        live += 1
    uniq[(r["ticker"], r["side"])] = {"gid": gid, "dt": r["slate_date"], "hit": 1 if r["result"] == "hit" else 0, "ref": r["ask"],
                                      "side": r["side"], "market": r.get("market") or "", "b": bucket(G[gid]["zw"]),
                                      "live": bool(r.get("live_state_reason")), "player": r.get("player")}
out = []
for b in ("HIGH", "MID", "LOW"):
    for name, fn in (("points YES, PROT series", lambda x: x["side"] == "yes" and "PTS" in x["market"] and "PROT" in x["market"]),
                     ("points YES, standard series", lambda x: x["side"] == "yes" and "PTS" in x["market"] and "PROT" not in x["market"]),
                     ("points YES, ask 90c+", lambda x: x["side"] == "yes" and "PTS" in x["market"] and x["ref"] >= 0.90),
                     ("points YES, ask under 90c", lambda x: x["side"] == "yes" and "PTS" in x["market"] and x["ref"] < 0.90),
                     ("all YES, ask 90c+", lambda x: x["side"] == "yes" and x["ref"] >= 0.90)):
        c = cell([x for x in uniq.values() if x["b"] == b and fn(x)])
        if c:
            out.append(dict({"bucket": b, "group": name}, **c))
show("F5 placed NBA legs Dec 1-25, unique (ref = ask); rows with a live-state note: %d" % live, out)
by = collections.defaultdict(lambda: [0, 0])
for x in uniq.values():
    if x["b"] == "LOW" and x["side"] == "yes" and "PTS" in x["market"]:
        by[(x["dt"], x["gid"])][0] += 1
        by[(x["dt"], x["gid"])][1] += x["hit"]
show("F5b placed points YES in LOW-crew games: date, game, legs, hits", [[k[0], k[1], v[0], v[1]] for k, v in sorted(by.items())])
